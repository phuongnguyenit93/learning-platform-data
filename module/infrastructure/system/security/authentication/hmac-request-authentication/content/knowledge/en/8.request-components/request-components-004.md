# Query String

## 1. Where Does the Query String Sit in an HMAC Request?

In the URL `/v1/transfers?currency=VND&dryRun=false`, the **query string** is the part after `?`: `currency=VND&dryRun=false`. It typically carries filters, pagination, format options, or parameters that directly affect business operations. In an HTTP request authentication system using HMAC, if a client signs the method and body but **omits the query string**, someone able to alter the request in transit or at a proxy can modify behavior while the signature remains unchanged.

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module uses a shared secret and a **canonical request** to protect agreed components: method, URI, headers, and/or body. This lesson dives into the **query string**: where to read it from, how to represent it as signed bytes, how to handle discrepancies between client/gateway/backend views, and how to test parameter integrity.

After this lesson, learners should be able to:

- Distinguish path, query, fragment, raw query, parsed parameters, and canonical query.
- Identify risks when a query affects business behavior but is excluded from the HMAC signature input.
- Select a testable **canonicalization contract**, especially regarding parameter order, duplicate parameter names, percent-encoding (`%XX`), plus signs (`+`), empty values, and empty queries.
- Construct signature input containing a query in Java 17 and verify HMAC-SHA256 over the exact bytes.
- Detect discrepancies caused by proxy/gateway rewrites, URL decoding/re-encoding, and differences between the verification parser and business parser.
- Combine HMAC with timestamp/nonce, key rotation, and authorization; understand why each mechanism addresses a different risk.

## 2. URL Structure and Query Forms

A typical HTTP request-target form:

```http
POST /v1/transfers?currency=VND&dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"transferId":"tr-101","amount":250000}
```

| Component | Illustrative Value | Signing Notes |
| --- | --- | --- |
| HTTP method | `POST` | Must be signed if changing the method changes behavior |
| Path | `/v1/transfers` | Part before `?`; must specify raw vs. normalized form |
| **Raw query** | `currency=VND&dryRun=false` | Part after `?`, excluding the `?` in the example contract |
| Parsed query | `currency → VND`, `dryRun → false` | Decoded and parsed by frameworks; may lose ordering, encoding, and duplicate values |
| Fragment | `#section1` in a browser URL | Not sent in a normal HTTP request-target; not data for the server to sign |
| Authority/Host | `api.example.test` | If it determines tenant/routing, it must be bound or controlled separately |

In HTTP/1.1, the gateway typically receives a request-target containing path and query; in HTTP/2 and HTTP/3, the `:path` pseudo-header represents path and query. The verifier must take data from the **HTTP adapter at the agreed verification boundary**, not guess the query by reassembling a parameter map.

### Distinguishing three easily conflated states

```text
GET /v1/orders          -> no query: null in illustrative adapter
GET /v1/orders?         -> has ?, but empty query: ""
GET /v1/orders?x=       -> raw query = "x="; parameter x has empty value
GET /v1/orders?x        -> raw query = "x"; no "=" sign
```

APIs may treat some of the above forms as equivalent in business logic, yet they are **not the same request-target**. If the signing contract needs to distinguish an absent query from an empty query, it must represent that clearly. If intentionally treating them as equivalent, both client and server must agree on the rule and ensure routers, caches, and ACLs share the same interpretation.

### A query is a byte string on the wire, not automatically a map

`&` and `=` are commonly used to separate name–value pairs, but encoding and parsing rules depend on the protocol/application. For example:

```text
?tag=java&tag=security
?name=Mai%20Anh
?name=Mai+Anh
?redirect=%2Faccount%3Fview%3Dfull
?enabled
?enabled=
```

- `tag` appears **twice**: a framework may return the first item, the last item, or the entire list.
- `%20` is one way to encode a space; `+` is typically interpreted as a space by `application/x-www-form-urlencoded` parsers, whereas in general URI interpretation `+` is a literal plus character.
- `%2F` is a percent-encoded slash `/`; the server should not decode and re-encode it when building a signature over a raw query.
- `enabled` and `enabled=` may be turned into the same value by a framework, even though their byte strings differ.

**Principle:** choose and document **a single syntax/canonicalization rule**. HMAC verifies the signed bytes; HMAC does not by itself guarantee that the business handler and the verifier **derive the same meaning** from those bytes.

## 3. Why Must the Query String Be Protected?

Suppose a legitimate partner sends:

```http
POST /v1/transfers?currency=VND&dryRun=true HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-42
X-Key-Id: k-2026-11
X-Timestamp: <unix-seconds>
X-Nonce: <random-nonce>
X-Signature: <hmac-signature>
Content-Type: application/json

{"transferId":"tr-101","amount":250000}
```

If the signature **covers only method, path, timestamp, and body hash**, an attacker could try changing `dryRun=true` to `dryRun=false` or `currency=VND` to `currency=USD` while keeping the signature valid — **if** the gateway/backend allows an actor to modify the query before processing and no other control blocks it. This is a flaw of **omitting a signed component**, not a flaw in HMAC-SHA256.

Protecting the query provides:

1. **Integrity of business choices:** values such as currency, transaction type, resource ID, search scope, pagination, or execution flags cannot be altered while preserving the old signature.
2. **Binding context to the call:** the signature on `GET /v1/orders?owner=42` differs from `GET /v1/orders?owner=73` when the query is signed.
3. **Detecting in-transit modifications:** if a gateway inadvertently changes ordering or encoding, the signature mismatch exposes inconsistencies between parties.
4. **Preventing silent proxy alterations:** when the client signs the raw query pre-rewrite and the gateway verifies right at ingress, unauthenticated requests cannot deliberately alter signed queries and still pass verification.

However, **a signed query is not access permission**. A client with a valid HMAC for `owner=73` must still be blocked if it is not authorized to view owner 73's data. Post-authentication checks must still verify principal, scope, resource, and business rules.

## 4. Two Query String Canonicalization Strategies

There are two common approaches; **never mix them arbitrarily** between client and server.

| Strategy | What Is in the Signature Input? | Pros | Limits, Risks |
| --- | --- | --- | --- |
| **Sign raw query** | Exact string as received at signing point, e.g., `a=1&b=2` | Simple, preserves ordering and percent-encoding; no need to reassemble parameters | `a=1&b=2` differs from `b=2&a=1`; proxy/client changing encoding causes mismatches; must still block parse ambiguity |
| **Sign canonical parsed query** | Decode under a defined rule, validate, normalize/encode, and sort by a fixed algorithm | Can unify equivalent representations and work across multi-language clients | Easy to get wrong with duplicate keys, Unicode, encoding, `+`, null/empty; must stay synchronized with router and authorization |

### 4.1. Raw-query signing strategy

```text
/v1/orders?status=pending&limit=20
   rawQuery = "status=pending&limit=20"

/v1/orders?limit=20&status=pending
   rawQuery = "limit=20&status=pending"
```

The two strings are **different**, even though the handler may return the same result list. Therefore, when signing the raw query, the client must preserve the exact signed request target up to the verifier. Do not call `request.getParameterMap()` and join it back into a query string, because maps typically do not preserve ordering, percent-encoding representation, or the absent/empty distinction.

**We choose this approach for the lesson's illustrative contract** because it makes clear which bytes HMAC protects. However, you must accept that "byte differences" can cause a request to be rejected even when logical values are equivalent.

### 4.2. Parsed/canonical-query signing strategy

A contract may define step by step:

1. Parse the query using a fixed encoding standard; percent-decode once with **strict** UTF-8.
2. Explicitly specify whether `+` is a literal plus, a space, or forbidden. Do not arbitrarily use Java's form-encoding parser if clients use different URI rules.
3. Specify duplicate parameter handling: reject, keep all in order, or sort `(name, value)` pairs. **Never** silently take the "first value" in the verifier while taking the "last value" in the handler.
4. Normalize Unicode if required by the contract, then percent-encode each name/value using a fixed algorithm, unreserved character set, and consistent hex casing.
5. Sort by concrete criteria, such as encoded UTF-8 bytes of name then value, and join with `&`/`=` strictly per contract.

This approach is safe only when all layers **actually execute the request with the same meaning**. For example, signing `amount=100&amount=200` where the business handler takes the last value `200` while the verifier checks the first value `100` creates an unguarded mismatch.

### 4.3. Comparing bytes and semantics

| Query A | Query B | Under Raw-Query Contract | What to Check |
| --- | --- | --- | --- |
| `a=1&b=2` | `b=2&a=1` | **Different** signature input | Parameter order may be altered by proxies |
| `q=hello%20world` | `q=hello+world` | **Different** | `+` parsers may convert it to a space |
| `q=%2F` | `q=/` | **Different** | Percent-encoding of slash |
| `q=%2f` | `q=%2F` | **Different** | Lowercase/uppercase hex in raw query |
| `x` | `x=` | **Different** | Do not silently equate absent value and empty value |
| `x=1&x=2` | `x=2` | **Different** | Reject duplicates if they affect authorization/business logic |
| No `?` | Has `?` but empty | **Different** in example contract | Must preserve null/empty distinction |

Frameworks can change representations when building URLs: URL builders may sort keys, drop empty parameters, default to encoding spaces as `+`, or append a trailing `?`. Therefore, **sign the exact final data to be sent** or normalize using a shared library with an independently tested contract.

## 5. Example Contract: HTTP-HMAC-QUERY-V1

The following contract is designed specifically for this lesson, **not a default JCA format or mandatory standard for all APIs**.

**Assumptions:**

- HMAC-SHA256 with a dedicated secret per `clientId/keyId`, retrieved from the server-side credential store.
- The verifier at ingress receives method, raw path, raw query, authority, headers, and **body bytes** before middleware modifies them.
- For raw query, preserve ordering and `%XX` casing; **do not** decode and re-encode in the signature input.
- The two states `rawQuery == null` (no `?`) and `rawQuery.equals("")` (has `?` but empty) are signed **differently**.
- The v1 contract restricts raw query to printable ASCII and valid percent triplets; **raw `+` and raw `#` are disallowed** to reduce parser ambiguity. Use `%2B` for plus and `%20` for space.
- The adapter/router rejects duplicate parameter names after strict decoding if they carry business or security significance; v1 treats this as mandatory policy for transfer endpoints.
- Signed headers must be single-valued, checked against CR/LF, with consistent whitespace rules; authority must belong to the allowed host set.
- Use UTF-8 to encode the canonical text; the illustrative text fields here use ASCII only.
- The body portion signed is lowercase hex `SHA-256` of **the exact body bytes** after HTTP transfer framing is removed, without parsing/re-serializing JSON before hashing.

### 5.1. HTTP request example

```http
POST /v1/transfers?currency=VND&dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: k-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <random-unique-nonce>
X-Signature: <base64url-hmac-sha256>

{"transferId":"tr-101","amount":250000}
```

### 5.2. Exact canonical input

Join **11 lines**, separated by LF (`\n`), with no trailing LF:

| Line | Value or Source |
| --- | --- |
| 1 | `HTTP-HMAC-QUERY-V1` — domain/version |
| 2 | Uppercase method: `POST` |
| 3 | Raw path: `/v1/transfers` |
| 4 | `query-present:currency=VND&dryRun=false` if `?` is present; or `query-absent:` if absent |
| 5 | `authority:api.example.test` |
| 6 | `content-type:application/json` |
| 7 | `x-client-id:merchant-42` |
| 8 | `x-key-id:k-2026-11` |
| 9 | `x-timestamp:<unix-epoch-seconds>` |
| 10 | `x-nonce:<random-unique-nonce>` |
| 11 | `<lowercase-64-hex-SHA256-of-exact-body-bytes>` |

For a query with `?` and no value, line 4 is **`query-present:`** (distinct from **`query-absent:`**). Lines must be in exact order; the body hash is a 64-character hex string, not the raw body.

```text
HTTP-HMAC-QUERY-V1
POST
/v1/transfers
query-present:currency=VND&dryRun=false
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:k-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<random-unique-nonce>
<64-hex-characters-of-SHA256(body)>
```

Angle brackets indicate **documentation placeholders**. When generating a real signature, replace timestamp/nonce with valid values and the final line with the computed digest.

### 5.3. Why distinguish absent query from empty query?

Consider two requests:

```text
POST /v1/transfers
POST /v1/transfers?
```

Some frameworks treat them as the same endpoint; some caches/logs/routers preserve the difference. This contract chooses to **distinguish** them so the signature reflects the sent request target without guessing. Another system may choose to treat them as equivalent, but must specify this clearly across client, gateway, parser, and verifier.

### 5.4. Security boundaries

If there are sensitive business parameters such as `accountId` or `currency`, validate **data type, value domain, and permissions** after decoding the query. A signature input containing the raw query **does not automatically** block requests with two names having the same meaning after decoding, path traversal, or query parameter pollution. The verifier and business handler must agree on permitted parsing rules.

If host/authority determines the tenant or target service, obtain and normalize the authority from a trusted HTTP source at ingress; **do not** read client-supplied `X-Forwarded-Host` as a signed component. If HTTP/2 `:authority` and HTTP/1.1 `Host` differ after proxy conversion, agree on the policy beforehand.

## 6. Java 17: Building Signature Input Containing Raw Query

The example below illustrates the **canonicalization and HMAC steps**. The HTTP adapter remains responsible for supplying the exact raw request target, rejecting duplicate signed headers, validating decoded parameter semantics, and decoding the body. In production, never trust a `rawQuery` sent by the client in an arbitrary header.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class QuerySignatureV1 {
    private static final String VERSION = "HTTP-HMAC-QUERY-V1";
    private static final String ALGORITHM = "HmacSHA256";

    // null rawQuery: URL has no "?".
    // "" rawQuery: URL has "?" but empty query.
    public record RequestParts(
        String method,
        String rawPath,
        String rawQuery,
        String authority,
        String contentType,
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        byte[] body
    ) {}

    private QuerySignatureV1() {}

    private static void asciiLine(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Missing signed field");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                throw new IllegalArgumentException(
                    "Signed field must be printable ASCII without spaces");
            }
        }
    }

    private static boolean hex(char c) {
        return (c >= '0' && c <= '9')
            || (c >= 'A' && c <= 'F')
            || (c >= 'a' && c <= 'f');
    }

    private static void validateRawQuery(String query) {
        if (query == null) return; // absence has distinct meaning
        if (query.length() > 4096) {
            throw new IllegalArgumentException("Query too long");
        }
        // This contract forbids raw '+' and '#'.
        if (query.indexOf('+') >= 0 || query.indexOf('#') >= 0) {
            throw new IllegalArgumentException("Ambiguous raw query");
        }
        for (int i = 0; i < query.length(); i++) {
            char c = query.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                throw new IllegalArgumentException("Invalid raw query byte");
            }
            if (c == '%') {
                if (i + 2 >= query.length()
                        || !hex(query.charAt(i + 1))
                        || !hex(query.charAt(i + 2))) {
                    throw new IllegalArgumentException("Invalid percent escape");
                }
                i += 2;
            }
        }
        // Adapter must also strictly decode UTF-8 and check
        // duplicate decoded parameter names and '&'/'=' structure.
    }

    public static byte[] canonicalBytes(RequestParts p)
            throws GeneralSecurityException {
        if (p == null || p.body() == null) {
            throw new IllegalArgumentException("Missing request/body");
        }
        asciiLine(p.method());
        asciiLine(p.rawPath());
        asciiLine(p.authority());
        asciiLine(p.contentType());
        asciiLine(p.clientId());
        asciiLine(p.keyId());
        asciiLine(p.timestamp());
        asciiLine(p.nonce());
        if (!p.method().equals(p.method().toUpperCase(java.util.Locale.ROOT))
                || !p.rawPath().startsWith("/")
                || p.rawPath().indexOf('?') >= 0
                || p.rawPath().indexOf('#') >= 0) {
            throw new IllegalArgumentException("Method or raw path invalid");
        }
        validateRawQuery(p.rawQuery());

        String signedQuery = p.rawQuery() == null
                ? "query-absent:"
                : "query-present:" + p.rawQuery();

        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(p.body())
        );

        String canonical = String.join("\n",
            VERSION,
            p.method(),
            p.rawPath(),
            signedQuery,
            "authority:" + p.authority(),
            "content-type:" + p.contentType(),
            "x-client-id:" + p.clientId(),
            "x-key-id:" + p.keyId(),
            "x-timestamp:" + p.timestamp(),
            "x-nonce:" + p.nonce(),
            bodyHash
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Missing/short HMAC secret");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(input);
    }

    public static String sign(RequestParts p, byte[] secret)
            throws GeneralSecurityException {
        byte[] mac = computeMac(secret, canonicalBytes(p));
        return Base64.getUrlEncoder().withoutPadding().encodeToString(mac);
    }

    public static boolean verify(
            RequestParts p, byte[] secret, String supplied)
            throws GeneralSecurityException {
        // 32-byte HMAC-SHA256 -> 43 unpadded Base64url characters.
        if (supplied == null
                || !supplied.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32) return false;
        String normalized = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(received);
        if (!normalized.equals(supplied)) return false;

        byte[] expected = computeMac(secret, canonicalBytes(p));
        return MessageDigest.isEqual(expected, received);
    }
}
```

**Boundaries of the example:** `asciiLine` and `validateRawQuery` only illustrate a few byte-level rules. They **do not yet** verify the semantics of decoded name–value pairs; the HTTP adapter must check percent-encoding into valid UTF-8, duplicate names after decoding, parameter schemas, allowed authority, and consistency with the router. `body` must be the exact bytes received per contract, not JSON parsed and reconstructed by the application.

### Testing with a request

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;

byte[] secret = new byte[32];
new SecureRandom().nextBytes(secret); // Use test secret only

QuerySignatureV1.RequestParts request =
    new QuerySignatureV1.RequestParts(
        "POST",
        "/v1/transfers",
        "currency=VND&dryRun=false",
        "api.example.test",
        "application/json",
        "merchant-42",
        "k-2026-11",
        "1790000000", // illustrative only; may be expired
        "mJ2r4K0pW7zA9fN6",
        "{\"transferId\":\"tr-101\",\"amount\":250000}"
            .getBytes(StandardCharsets.UTF_8)
    );

String signature = QuerySignatureV1.sign(request, secret);
boolean signatureValid =
    QuerySignatureV1.verify(request, secret, signature);
// cryptographically true; must still check timestamp, nonce, key, and permissions.
```

If the client changes the order from `currency=VND&dryRun=false` to `dryRun=false&currency=VND` **and re-signs** with the right secret, the server can still verify it because it uses the new raw query. However, if the query is altered **after signing** while keeping the old signature, HMAC must fail.

**Do not only test signing and verifying with the same class:** both could share the same bug in the rules. Interoperability test suites should include expected canonical bytes and MACs computed **independently** of the client/server implementation. Use dedicated test secrets; never put production secrets into test vectors.

## 7. Proxies/Gateways and Query Semantic Mismatches

Common request path diagram:

```mermaid
flowchart LR
    C["Client signs raw query"] -->|"HTTPS + HMAC"| G["Gateway / TLS termination"]
    G -->|"Rewrite/normalize?"| S["Backend HTTP adapter"]
    S --> V["HMAC verifier"]
    V --> B["Business handler"]
```

Where mismatches can happen:

- **Gateway reorders query:** client signs `a=1&b=2`, gateway sends `b=2&a=1`; raw query differs so HMAC fails.
- **Decode/re-encode:** `q=A%2FB` becomes `q=A/B` or `q=hello%20world` becomes `q=hello+world`; bytes differ, and `+` may also carry a different meaning.
- **Duplicate parameters:** verifier reads the first value, business logic reads the last value; a validly signed raw request can still create disagreement on resource/permission.
- **Empty query dropped:** `/v1/orders?` turns into `/v1/orders`; in this contract `query-present:` differs from `query-absent:`.
- **Authority header:** host may change behind a proxy; a backend verifier must use an agreed, protected authority value, not trust client-sent forwarded hosts.
- **Body transforms:** JSON is formatted, content coding changes, or gzip is decompressed before hashing; signature input includes the body hash so HMAC may differ even if the query did not change.

There are two sound architectural options:

1. **Verify at the gateway before rewriting:** the gateway receives the raw request from the client, builds canonical input, and checks HMAC + replay; it then attaches the verified principal and forwards to the backend over a trusted internal channel. The gateway must strip caller-supplied headers like `X-Verified-Client` before setting its own value.
2. **Verify at the service:** the gateway must preserve the raw request target or provide a trusted representation whose origin is authenticated under a specific contract. Do not use client-declared `X-Original-URI` or `X-Forwarded-*` headers unless strictly controlled by the proxy.

Do not adopt a workaround that "tries raw query, then sorted query, then decoded query until one signature matches," because that creates multiple valid interpretations for a single request and complicates auditing. Each contract version should have **one** way to build signature input.

**An internal network is not automatically an authentication boundary.** If the gateway verifies and the backend skips HMAC, the backend must verify the principal came from a trusted gateway (mTLS, security context, or verified internal assertion). A caller-set header is not authentication evidence.

## 8. Signed Queries Still Need Replay Protection and Authorization

```mermaid
flowchart TD
    A["HTTP request with raw query"] --> B["Strict parse, size limits"]
    B --> C["Look up secret by client ID + key ID and state"]
    C --> D["Build canonical request with raw query + headers + body hash"]
    D --> E{"HMAC valid?"}
    E -- "No" --> R["Reject authentication"]
    E -- "Yes" --> F{"Signed timestamp still valid?"}
    F -- "No" --> R
    F -- "Yes" --> G{"Signed nonce unused and claimed atomically?"}
    G -- "No" --> R
    G -- "Yes" --> H["Attach verified principal from credential"]
    H --> I{"Authorization by action, query, resource?"}
    I -- "No" --> X["403 Forbidden"]
    I -- "Yes" --> J["Idempotency and business execution"]
```

**Timestamp:** included in signature input and checked against server Unix seconds within the allowed window, e.g., ±300 seconds. Timestamp alone does not prevent replay within that window.

**Nonce:** a signed value, unique within the client and window scope. The server uses an atomic claim operation in a store shared across instances; duplicate requests are rejected. Claim the nonce **only after HMAC is valid** so callers without the secret cannot consume a client's nonces with forged requests.

**Key rotation:** the client sends a signed key ID; the server looks up the matching secret and checks its state. Scheduled rotation may have a defined transition window. If a secret is compromised, revoke the old key across **all verifiers**; do not keep accepting signatures simply because timestamp/nonce are still within window.

**Authorization:** a query like `accountId=someoneElse` or `scope=admin` can be validly signed by a legitimate client. The signature only authenticates the holder of the shared secret; it **does not grant permission** for that account or scope. The server must derive the principal from the verified credential and check resource/action permissions at the business layer; never trust the query as a source of roles.

**Idempotency:** for transfers or order creation, use `transferId`/`Idempotency-Key` and state constraints to block duplicate processing when clients retry. It complements the nonce and does not replace HMAC or authorization.

## 9. Query String Test Suite in HMAC Requests

Create a valid request and a dedicated test secret, then mutate **one component at a time**. For "invalid HMAC" cases, keep the old signature after modifying the query. For "ambiguous semantics" cases, reject during validation before creating a principal.

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| T1 | `currency=VND&dryRun=false` as signed | HMAC passes, followed by freshness/authorization |
| T2 | Change `currency=VND` to `currency=USD`, keep signature | Invalid HMAC |
| T3 | Change `dryRun=true` to `dryRun=false`, keep signature | Invalid HMAC |
| T4 | Reorder `a=1&b=2` to `b=2&a=1`, keep signature | Invalid HMAC under raw-query contract |
| T5 | Change `%2F` to `/`, keep signature | Invalid HMAC |
| T6 | Change `%2f` to `%2F`, keep signature | Invalid HMAC due to different raw bytes |
| T7 | Send `q=hello+world` | Rejected under v1 contract forbidding raw `+` |
| T8 | Send `q=hello%20world` | Proceeds if percent-encoding/UTF-8 and schema are valid |
| T9 | Send `x=1&x=2` on endpoint forbidding duplicates | Rejected due to ambiguous parameter |
| T10 | Send `%78=1&x=2`, same decoded key `x` | Rejected due to duplicate after decoding |
| T11 | Send `q=%ZZ` or `q=%2` | Rejected due to invalid percent escape |
| T12 | Send percent bytes that do not form valid UTF-8 after decoding | Rejected by strict adapter/parser |
| T13 | Change `/orders` to `/orders?` after signing | Invalid HMAC per query-absent/query-present |
| T14 | Send `/orders?x=` and `/orders?x` | Different signature inputs; schema decides acceptance |
| T15 | Gateway sorts query automatically before verifier runs | Mismatch detected; verify at proper boundary |
| T16 | Gateway alters host/port affecting tenant | Invalid HMAC or rejected per authority policy |
| T17 | Middleware parses and re-serializes JSON body | Body digest may differ; do not hash modified body |
| T18 | Replay exact valid request twice | HMAC may match, duplicate blocked by nonce |
| T19 | Send same nonce to two instances concurrently | At most one nonce claim succeeds |
| T20 | Use revoked key ID with valid HMAC under old key | Authentication rejected |
| T21 | Client has valid HMAC but unauthorized `accountId` | Authn passes, authz denies (`403`) |
| T22 | Query contains raw `#` or raw space | Rejected under v1 contract |
| T23 | Query exceeds 4096 characters | Rejected before HMAC |
| T24 | Client injects `X-Original-URI` to "alter" signed query | Do not trust external forwarded/original headers |

### Scenario A — Omitting query from HMAC

An API signs method, path, timestamp, and body, while query `dryRun=true` stays outside signature input. A valid request has its query changed to `dryRun=false` at an intermediary.

**Analysis:** HMAC can still match because the query bytes are unprotected. Include the query in the signing contract, verify before transforms, or protect the exact representation through the gateway.

### Scenario B — Using `getParameterMap()` to rebuild the query

A client signs `?q=A%2FB&sort=asc`; the backend uses a Java framework to parse into a map and URL-encode back into `q=A%2fB&sort=asc` or `sort=asc&q=A%2FB`.

**Analysis:** The raw query bytes changed, so HMAC fails. Under a raw-signing strategy, the verifier must receive the **raw query**, while business parsing reads only after validation. If a canonical parsed-query approach is desired, use a shared algorithm defining percent-encoding, ordering, and duplicate handling.

### Scenario C — Duplicate parameter pollution

A request contains `?limit=10&limit=10000`. The verifier uses the first value to check quotas, while the handler uses the last value to execute.

**Analysis:** Signing the raw query **does not by itself** prevent two layers from interpreting it differently. Reject decoded duplicate parameters or strictly unify parsing/policy across the entire processing path.

### Scenario D — Valid HMAC accessing the wrong resource

A client with a valid secret signs `GET /v1/accounts?owner=other-tenant`, with valid HMAC and timestamp/nonce.

**Analysis:** Successful authentication only confirms the registered client identity. The backend must still check permissions against the verified principal and owner/resource; a self-declared query never escalates privileges.

## 10. Checklist Before Taking Query Strings to Production

- [ ] Signing contract states whether query is signed in **raw** or **canonical parsed** form; includes version and independent byte-level test vectors.
- [ ] Specifies `?` handling, absent/empty query cases, parameter ordering, duplicate keys, encoding, `+`, `%XX`, and Unicode.
- [ ] Authorization/business-relevant fields (resource IDs, operation flags, sensitive pagination, currency, etc.) are in the signature input or equivalently bound.
- [ ] Verifier obtains the query from the **actual request at the authentication boundary**, not from self-declared parameters or arbitrary map reconstruction.
- [ ] Router/business logic uses identical parsing semantics; rejects ambiguous inputs or duplicates that can alter behavior.
- [ ] Raw query is checked for size and syntax; queries with invalid percent escapes, CR/LF, or inconsistent encoding are rejected.
- [ ] Contract also signs method, path, authority if needed, selected headers, timestamp, nonce, and body/body hash in explicit order and encoding.
- [ ] Gateway/proxy is tested against query reordering, path rewrites, percent decode/encode, Host forwarding, and body transforms.
- [ ] Uses HTTPS/TLS, sufficient-entropy HMAC secrets, and client-bound key IDs; supports rotation/revocation and never logs secrets.
- [ ] Prevents replay using signed timestamp + atomic nonce claim; maintains idempotency for business operations.
- [ ] Creates verified principal only after successful verification, then enforces authorization by scope, action, and resource.
- [ ] Defines failure outcomes: malformed/invalid signatures fail authentication; authenticated callers lacking permission receive `403`; cryptographic provider/nonce store failures are never bypassed.

**Core takeaway:** The query string is a component **capable of changing the meaning of an HTTP request**. In HMAC request authentication, bind the query to the signature via a precise canonicalization contract and ensure client, gateway, verifier, and router interpret that data identically. Either signing exact raw bytes or signing canonical parsed form can work if the contract is explicit and consistent; timestamp/nonce, key rotation, and authorization must still be implemented independently.
