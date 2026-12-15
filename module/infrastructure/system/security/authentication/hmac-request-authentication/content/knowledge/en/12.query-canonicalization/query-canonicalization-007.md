# Delimiters

In an HTTP URL, **delimiters** define the boundaries between **path** and **query**, between **query parameters**, and between **parameter name** and **value**. Small characters like `?`, `&`, and `=` directly affect the meaning of a request. When signing HTTP requests with HMAC, client and server must agree not only on the parameter list, but also on **how boundaries are recognized and how canonical query bytes are built**.

Compare two requests:

~~~http
GET /v1/orders?status=open&limit=10 HTTP/1.1
GET /v1/orders?status=open%26limit%3D10 HTTP/1.1
~~~

Never assume they are equivalent. The first request can contain **two parameters**, while the second can contain **one parameter value** holding percent-encoded characters, if the protocol allows and decodes them properly. If the signer and verifier split the query differently from the router, a valid signature can protect **one interpretation** while the business handler executes **another interpretation**.

This lesson belongs to the **Query canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using a shared secret and HMAC over a canonical request containing the method, URI, headers, or body per a signing contract; therefore, query delimiter rules must be combined with timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating authentication from authorization.

> **Core principle:** The query parser and canonicalizer must agree with each other and with the handler on **how many parameters exist, what each parameter's name/value is, and which parameters affect the operation**. It is not enough for both sides to use the same HMAC algorithm if they split the query on different delimiters.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `?`, `&`, `=`, `;`, `#`, and percent escapes like `%26` and `%3D` in URLs/queries.
2. Describe how a parser identifies path, query, name, and value without losing original bytes before canonicalization.
3. Explain **missing equals signs, empty values, extra delimiters, duplicate parameters, and empty queries** along with their security implications.
4. Design a **StrictQueryV1** contract with explicit delimiter policies, parameter ordering, encoding, and resource bounds.
5. Write Java 17 code to produce a deterministic canonical query, feed it into a canonical HMAC request, and validate test cases.
6. Identify **HTTP parameter pollution**, double decoding, and parsing discrepancies across client, proxy, verifier, and framework/router.
7. Separate canonicalization from anti-replay, key rotation, and authorization.

## 2. URL/Query Structure and Delimiters

Example:

~~~text
https://api.example.test/v1/orders?status=open&limit=10
\_________________________/\________/\__________________/
         authority            path          query
~~~

The first `?` **according to parsed URI structure** separates the path component from the query component. Inside the query, many APIs use `&` to separate parameter pairs and `=` to separate name from value.

| Character | Common role | Decision required in contract |
| --- | --- | --- |
| `?` | Separates path from query | Are an absent query and a present-but-empty query treated identically? |
| `&` | Separates pairs in common key/value style | Are leading/trailing `&` or `&&` allowed, or must `&` inside values be escaped? |
| `=` | Separates name and value | If multiple `=` appear, split on the first or reject? Is an empty value valid? |
| `;` | Used as a separator by some frameworks/legacy parsers | Treat `;` as data or as a delimiter? Both sides must agree |
| `+` | Often represents space in `application/x-www-form-urlencoded` | In other URI queries, may be literal plus; must be specified |
| `%HH` | Percent-encoding for an encoded byte | Decode before or after splitting? Are encoded delimiters data or structure? |
| `#` | Starts a URI reference fragment | Fragments are not normally sent to HTTP servers; abnormal raw `#` in request-target must be handled explicitly |
| `/` | Used in paths; may also appear in queries | Must not be treated as a parameter delimiter merely because it appears in a query |

**Standards note:** RFC 3986 defines the URI query component, yet **does not require applications to represent queries as `&`-separated `name=value` pairs**. Interpreting `name=value` and `&` is **a protocol/framework convention**, so the HMAC contract must state the exact usage.

### 2.1. Splitting Path and Query at the Exact Boundary

~~~text
Request-target: /v1/orders?status=open&limit=10

Path:  /v1/orders
Query: status=open&limit=10
~~~

Before doing anything else, the HTTP adapter must separate these two components. If the verifier signs `/v1/orders` while the handler uses `status=open&limit=10` to filter permissions or data, then **the query must also be bound into the signature**.

Do not use an ad-hoc call like `split("?")` on a URL string that has undergone multiple transformations, because it can drop empty-query information, mishandle absolute-form targets, or diverge from how the real HTTP parser reads the request-target.

### 2.2. Where Does the Equals Sign Split?

Consider:

~~~text
a=1
a=
a
a=1=2
=a
~~~

Conventions can vary:

- `a=1`: typically name `a`, value `1`.
- `a=`: value is the empty string.
- `a`: some frameworks treat the value as empty or null; others treat it as a flag.
- `a=1=2`: many parsers split at **the first `=`**, leaving `1=2` as the value; strict parsers may reject.
- `=a`: empty name, sometimes accepted; most APIs should reject.

If the client signs `a` as `a=` while the handler distinguishes the two, the verifier may validate a message that does not match the business meaning. The signing contract must explicitly govern **pairs without an equals sign** and **empty values**.

### 2.3. Empty Ampersands and Empty Parameters

~~~text
a=1&b=2
&a=1
a=1&
a=1&&b=2
&
~~~

Some libraries ignore empty segments while others keep them in the parameter list. When the canonicalizer silently drops empty segments while the router attaches meaning to them, two requests may be considered equivalent by HMAC yet mean different things to the application.

**Simple policy:** If the API has no requirement to support empty pairs, reject them rather than silently deleting them.

## 3. Percent-Encoded Delimiters

Percent-encoding represents bytes via `%HH`, for example:

| Escape | Decoded byte | Typically displayed character |
| --- | --- | --- |
| `%26` | `0x26` | `&` |
| `%3D` | `0x3D` | `=` |
| `%3F` | `0x3F` | `?` |
| `%3B` | `0x3B` | `;` |
| `%2B` | `0x2B` | `+` |
| `%20` | `0x20` | Space |
| `%25` | `0x25` | `%` |

A query:

~~~text
filter=red%26blue&mode=strict
~~~

if parsed on literal `&` first, produces two pairs:

~~~text
filter = "red%26blue"  --decode once--> "red&blue"
mode   = "strict"
~~~

If a layer instead **decodes the entire query first and then splits on `&`**, it can turn into:

~~~text
filter=red&blue&mode=strict
~~~

causing a downstream parser to see three segments. This is a classic example of a **decode–split order mismatch**.

### 3.1. Critical Rule: Splitting and Decoding Must Follow a Defined Order

If the protocol allows percent-encoding, specify an explicit processing order, such as:

1. Read the **raw query** at the trust boundary.
2. Split pairs by **literal `&`**, before decoding escapes.
3. For each pair, locate the `=` boundary per protocol rules.
4. Validate escapes and decode **once** within the scope of each name/value.
5. Normalize UTF-8/Unicode/percent-encoding per contract version.
6. Compare, sort, and serialize in canonical form.
7. Ensure the handler uses **the exact same verified name/value set** or a proven equivalent interpretation.

Because handling percent escapes adds complexity, this lesson constructs a **`StrictQueryV1` that does not support percent-encoding**. When delimiter escaping inside values is needed, use a properly designed V2 contract rather than loosening the V1 parser ad hoc.

### 3.2. Plus Signs and Spaces

~~~text
q=a+b
q=a%20b
q=a%2Bb
~~~

A form-style decoder may interpret `+` as a space, whereas another URI query parser treats `+` as a literal plus sign. Therefore, never call `URLDecoder` arbitrarily assuming the output is a canonical query for every protocol.

If an API needs to support both spaces and plus signs in query values, the contract must specify **form encoding vs. URI encoding**, how `+` is escaped, and which form is canonical. If client and gateway cannot agree, consider moving complex data into a JSON body and protecting the raw body hash with HMAC.

### 3.3. `?` and `#` Characters Inside the Query

Per URI grammar, `?` **can appear inside a query**; it does not start a new query. For instance, a system might pass `next=/page?tab=1` as query data, though naive manual parsers can mishandle it.

`#` begins a fragment in a URI reference; fragments are not sent in normal HTTP request-targets. A request containing a raw `#` must be handled by the protocol/wire parser rather than silently assuming everything after `#` is query data.

`StrictQueryV1` in this lesson **rejects both `?` and `#` inside the raw query** as a restrictive choice to avoid ambiguity, not as a universal claim that URI queries forbid `?`.

## 4. Duplicate Parameters and HTTP Parameter Pollution

Consider:

~~~http
GET /v1/reports?role=user&role=admin HTTP/1.1
~~~

Some parsers keep **the first value** (`role=user`), while others keep **the last value** (`role=admin`) or return a two-element list. If the verifier canonicalizes by keeping one value while the business handler picks the other, the request is signed under one meaning and executed under another.

This is a form of **HTTP parameter pollution**.

### 4.1. Selectable Policies

| Policy | `tag=a&tag=b` | Safety condition |
| --- | --- | --- |
| Reject duplicate names | Rejected | Easy to enforce for single-valued APIs |
| Allow ordered multivalue | Keeps both values in order | Sign order and router processes the same list |
| Allow unordered multivalue | Canonicalizes value multiset | Must prove order has no semantic impact |
| First wins / last wins | Picks one value | Avoid if other components might pick the opposite |

This lesson chooses **rejecting duplicate keys** in V1. For APIs needing multiple tags or lists, repeated keys can be used under a **versioned multivalue contract**, rather than silently switching from `Map<String,String>` to `Map<String,List<String>>` without updating signing rules.

### 4.2. Parameters Affecting Permissions and Business Processing

Suppose a handler reads `tenantId` from the query:

~~~http
DELETE /v1/orders/42?tenantId=A&tenantId=B HTTP/1.1
~~~

If the verifier signs tenant A while the handler uses tenant B, the discrepancy can be severe. Beyond rejecting duplicates, **authorization must never derive access rights from a self-declared query**, even when the query is HMAC-signed with client A's key. Actual permissions must rely on the principal and server-side policy.

## 5. Is Parameter Order a Semantic Delimiter?

Two queries:

~~~text
a=1&b=2
b=2&a=1
~~~

can have the same meaning if the API defines the query as an **unordered map of `name → single value`**. However, if the API depends on order or has repeated keys, the two queries can carry different meanings.

Two common choices:

- **Preserve order:** sign the exact raw query or parsed pair list in order, suitable when order carries meaning.
- **Canonical sort:** sort names/values by a deterministic byte rule, suitable when order has no business impact.

In this lesson's V1, the query is treated as an **unordered map with unique keys**. Thus client and verifier canonicalize by sorting keys in ASCII order. This is **safe only if the router/handler likewise has no dependence on raw query order**.

Never use locale-sensitive sorting or case-insensitive comparisons. `A` and `a` are **two distinct names** in V1, and sort order must be defined uniformly.

## 6. Contract `StrictQueryV1`: Deterministic Delimiters

To provide a concrete example suitable for Java implementation and testing, we define an API whose query contains **unordered single-valued parameters** using only ASCII unreserved characters for names and values.

### 6.1. V1 Specification

1. The HTTP adapter splits **path and raw query** once from the request-target. The canonicalizer accepts **only the raw query**, never including `?`.
2. **Absent query** is represented by `null` in the Java API, and its canonical query is **the empty string**.
3. **Present `?` with an empty query** (raw query = `""`) is **rejected**. Thus `/orders` is permitted, whereas `/orders?` is not silently treated as equivalent.
4. A query has one or more pairs separated by **literal `&`**. No leading `&`, trailing `&`, or repeated `&&`.
5. Every pair must have **exactly one literal `=`**.
6. Parameter name must be **non-empty**; value **may be empty**. `flag=` is valid, while `flag` is invalid.
7. Names and values contain only `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, `~`. Spaces, `+`, `;`, `?`, `#`, `%`, slashes, and Unicode are disallowed in V1.
8. Parameter names are **case-sensitive**. No two pairs may share **the exact same name**.
9. Pair order in the raw query has no semantic meaning. The canonical query consists of pairs **sorted in ascending ASCII name order** and joined by `&`.
10. Example limits: max **4,096 ASCII bytes**, max **50 pairs**. Check before expensive operations.
11. Never trim, lowercase, percent-decode, drop empty pairs, collapse delimiters, or insert `=`. Out-of-contract inputs must be rejected.
12. The HMAC signature binds **V1 canonical query** into a canonical request carrying its own protocol version.

**This is an illustrative contract**, not a rule imposed by RFC 3986 on all HTTP APIs. For data like emails, `+` phone numbers, nested URLs, or Unicode strings, define a V2 supporting escaping or move data into a signed body.

### 6.2. Canonicalization Examples

| Raw query (without `?`) | V1 result | Explanation |
| --- | --- | --- |
| `null` (absent) | `""` | No query |
| `a=1` | `a=1` | One valid pair |
| `b=2&a=1` | `a=1&b=2` | Sorted by name |
| `a=1&b=2` | `a=1&b=2` | Already sorted |
| `flag=` | `flag=` | Empty value permitted |
| `A=1&a=2` | `A=1&a=2` | Different casing, distinct |
| `a=1&empty=` | `a=1&empty=` | Two pairs, empty value |
| `""` (present but empty query) | **Reject** | `/path?` outside contract |
| `a` | Reject | Missing `=` |
| `=1` | Reject | Empty name |
| `a=1=2` | Reject | Multiple `=` |
| `a=1&` | Reject | Trailing `&` |
| `&a=1` | Reject | Leading `&` |
| `a=1&&b=2` | Reject | Empty pair in middle |
| `a=1&a=2` | Reject | Duplicate name |
| `a=1;b=2` | Reject | `;` disallowed |
| `q=a+b` | Reject | `+` disallowed |
| `q=a%20b` | Reject | Percent-encoding outside V1 |
| `q=a%26b` | Reject | Encoded delimiter outside V1 |
| `url=https://a` | Reject | `:` and slash outside V1 |
| `q=đơn` | Reject | Unicode outside V1 |
| `a=1?b=2` | Reject | `?` inside query outside V1 |
| `a=1#x` | Reject | Raw `#` outside V1 |

### 6.3. Why Reject `a=1=2` Instead of Taking Everything After the First `=`?

Some parsers treat `a=1=2` as name `a`, value `1=2`. That rule is viable if **specified by the contract and followed consistently by every layer**.

`StrictQueryV1` picks **exactly one equals sign** to make unambiguous parsing easy to prove. If values must contain `=`, move to a V2 with `%3D` and strict parse/decode rules.

### 6.4. Why Not Simply Strip Extra `&` Characters?

If the canonicalizer turns `a=1&&b=2` into `a=1&b=2` while the handler keeps empty pairs or treats `&` differently, the verifier has normalized away part of the request data. A "reject invalid input" policy catches client incompatibilities early.

### 6.5. V1 Sorts the Query Without Modifying the HTTP Request

V1 lets the signer transmit raw query `b=2&a=1` and sign canonical query `a=1&b=2`. This is safe **only under the assumption** that the application treats the query as an unordered map with unique keys. If the business handler relies on **raw query order** for business decisions, V1 is unsuitable; choose a preserve-order contract or change the business API so order carries no meaning.

## 7. Java 17: `StrictQueryV1` Canonicalizer

The example below is a simple, independently testable implementation. It performs **no percent-decoding** and needs no `URLDecoder`. Because V1 accepts only ASCII unreserved characters, `String.compareTo` produces exact ASCII byte lexicographical order across allowed names.

~~~java
import java.util.SortedMap;
import java.util.StringJoiner;
import java.util.TreeMap;
import java.util.regex.Pattern;

public final class StrictQueryV1 {
    private static final Pattern NAME =
            Pattern.compile("[A-Za-z0-9._~-]+");
    private static final Pattern VALUE =
            Pattern.compile("[A-Za-z0-9._~-]*");

    private static final int MAX_QUERY_BYTES = 4096;
    private static final int MAX_PAIRS = 50;

    private StrictQueryV1() {}

    /**
     * rawQuery: null if the URL has no '?';
     *           "" if the URL has '?' with an empty query part;
     *           otherwise the exact raw query excluding leading '?'.
     *
     * Contract: unordered unique-key map, each pair has exactly one '='.
     */
    public static String canonicalize(String rawQuery) {
        if (rawQuery == null) {
            return "";
        }

        if (rawQuery.isEmpty() ||
                rawQuery.length() > MAX_QUERY_BYTES) {
            throw new IllegalArgumentException("Invalid query");
        }

        // Pattern permits ASCII only, so length == valid UTF-8 byte count.
        String[] pairs = rawQuery.split("&", -1);
        if (pairs.length == 0 || pairs.length > MAX_PAIRS) {
            throw new IllegalArgumentException("Invalid query");
        }

        SortedMap<String, String> sorted = new TreeMap<>();
        for (String pair : pairs) {
            int equalsIndex = pair.indexOf('=');

            // Exactly one '=', and name is non-empty.
            if (equalsIndex <= 0 ||
                    equalsIndex != pair.lastIndexOf('=')) {
                throw new IllegalArgumentException("Invalid query");
            }

            String name = pair.substring(0, equalsIndex);
            String value = pair.substring(equalsIndex + 1);

            if (!NAME.matcher(name).matches() ||
                    !VALUE.matcher(value).matches()) {
                throw new IllegalArgumentException("Invalid query");
            }

            // Value may be ""; duplicate keys are forbidden.
            if (sorted.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException("Duplicate query key");
            }
        }

        StringJoiner out = new StringJoiner("&");
        for (var entry : sorted.entrySet()) {
            out.add(entry.getKey() + "=" + entry.getValue());
        }
        return out.toString();
    }
}
~~~

Characteristics of this function:

- **Absent query** returns an empty string. **Present empty query** throws an exception.
- `b=2&a=1` canonicalizes to `a=1&b=2`.
- Empty values are preserved (`flag=`), never silently converted to "absent parameter."
- Duplicate parameter names are rejected before computing a signature.
- Characters `;`, `+`, `%`, `?`, `#`, `/`, Unicode, and spaces are all rejected by regex.
- Because there is no decoding, `%26` and `%3D` are not interpreted as valid delimiters or valid data in V1.
- Length and parameter counts are bounded; production also needs request-target limits at the HTTP server/gateway.

### 7.1. Usage Example

~~~java
assert StrictQueryV1.canonicalize(null).equals("");
assert StrictQueryV1.canonicalize("a=1").equals("a=1");
assert StrictQueryV1.canonicalize("b=2&a=1").equals("a=1&b=2");
assert StrictQueryV1.canonicalize("flag=").equals("flag=");
assert StrictQueryV1.canonicalize("A=1&a=2").equals("A=1&a=2");

// Inputs that must throw IllegalArgumentException:
// "", "a", "=1", "a=1=2", "a=1&", "&a=1",
// "a=1&&b=2", "a=1&a=2", "a=1;b=2",
// "q=a+b", "q=a%20b", "q=đơn".
~~~

To turn these into meaningful unit tests, write `assertThrows` for each input rather than leaving them as comments.

### 7.2. When to Use `Map`, and When Not To

`TreeMap<String,String>` is suitable here **because the contract forbids duplicate keys and declares the query unordered**. Do not reuse this code for:

~~~text
tag=java&tag=security
range=2026&range=2027
steps=one&steps=two
~~~

if the API requires multivalues. Dropping a value or merging keys can alter the meaning executed by the handler. A V2 must explicitly define pair lists, name/value sorting, and their relationship to processing order.

## 8. Including the Canonical Query in the HMAC Request Signature

An illustrative HMAC contract uses:

- Algorithm: HMAC-SHA256.
- Canonical path: validated separately under a path contract.
- Canonical query: `StrictQueryV1.canonicalize(rawQuery)`.
- Timestamp: Unix seconds, bound into HMAC.
- Nonce: strong random value, bound into HMAC.
- Key ID: selects the valid server-managed shared secret.
- Body digest: SHA-256 of raw body bytes.
- Audience: trusted service ID such as `orders-api`.
- Canonical text: UTF-8, lines joined by LF with **no trailing LF**.

### 8.1. Example HTTP Request

~~~http
GET /v1/orders?status=open&limit=10 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-hmac-sha256>
~~~

Raw query: `status=open&limit=10`.

Canonical query V1: `limit=10&status=open`.

If the body is an empty byte array, illustrative canonical request:

~~~text
HMAC-REQUEST-V1
GET
/v1/orders
limit=10&status=open
audience:orders-api
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<sha256-of-empty-body-hex>
~~~

`<sha256-of-empty-body-hex>` is a placeholder for the hex SHA-256 of zero bytes. The protocol must specify **the exact** signed lines, rules for present/absent headers, and raw body handling.

The signature is computed as:

~~~text
canonicalBytes = UTF8(canonicalRequest)
signatureBytes = HMAC-SHA256(K_mac, canonicalBytes)
X-Signature     = Base64URLWithoutPadding(signatureBytes)
~~~

In this example, raw query order can change from `status=open&limit=10` to `limit=10&status=open` while the canonical query **remains identical**. That is intentional because the contract defines the query as an **unordered unique-key map**. Conversely, modifying `limit=10` to `limit=100` alters the canonical query and invalidates the old MAC.

### 8.2. Empty Queries Need Consistent Representation

Request without a query:

~~~http
GET /v1/orders HTTP/1.1
~~~

Canonical query V1 is **the empty string**. In the canonical text, the line reserved for the query still exists as **an empty line**:

~~~text
HMAC-REQUEST-V1
GET
/v1/orders

audience:orders-api
...
~~~

Requests containing `?` with no parameters (`GET /v1/orders?`) are **rejected** by V1 rather than silently generating the same canonical text. This removes ambiguity between "absent query" and "present-empty query."

### 8.3. Do Not Confuse Canonical Request Delimiters with Query Delimiters

In the canonical text, major sections may be separated by **LF**, while inside the query pairs are separated by **`&`** and key/value by **`=`**.

Never conflate these two delimiter layers. Before joining the canonical text, every field—method, path, key ID, timestamp, nonce, and canonical query—must be validated against containing CR/LF or bytes that could break the format. A stricter design can use length-prefixed fields, whereas this example uses a fixed LF-line contract with bounded inputs.

## 9. Java 17: Signing and Verifying HMAC with a Canonical Query

The code below shows integrating canonical query V1 into a canonical request and computing HMAC with JCA. It assumes method/path/key ID/nonce were validated at their respective layers.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedQueryRequest {
    private SignedQueryRequest() {}

    public static byte[] canonicalBytes(
            String method,
            String canonicalPath,
            String rawQuery,
            String keyId,
            long timestampSeconds,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        String canonicalQuery = StrictQueryV1.canonicalize(rawQuery);
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        String bodyHex = HexFormat.of().formatHex(bodyHash);

        // All non-query parameters must be validated separately:
        // forbid CR/LF; path/query must come from the exact trust boundary.
        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                method,
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                "body-sha256:" + bodyHex);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static String sign(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(canonicalBytes));
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes, String signature)
            throws GeneralSecurityException {

        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

**Scope limitations:** This is a cryptographic and canonical-query helper, **not a complete HTTP authentication filter**. Never accept secrets from the request, never trust key IDs before verification, and never skip timestamp/nonce or authorization.

Additionally:

- `canonicalPath` must be normalized/validated under a separate path contract.
- `method`, `keyId`, `nonce`, timestamp, and other signed headers must be format-checked and free of control characters.
- `rawBody` must be the exact body bytes at the signing boundary; avoid parsing and re-serializing JSON.
- Unpadded Base64URL of a full 32-byte HMAC-SHA256 tag is **43 characters**.
- Production systems need body size limits, request timeouts, secret management, generic auth errors, and safe logging.

### 9.1. Extracting the Raw Query from an HTTP Adapter

With the Servlet API:

~~~java
String requestUri = request.getRequestURI();
String rawQuery = request.getQueryString();

// requestUri is processed per a separate canonical path contract.
// rawQuery == null means the URL has no query.
// rawQuery.equals("") means a query is present but empty,
// which StrictQueryV1 will reject.
String canonicalQuery = StrictQueryV1.canonicalize(rawQuery);
~~~

`getQueryString()` generally retains the undecoded query per the Servlet API, though a proxy/container may already have rewritten the request. Test against the real gateway/framework rather than assuming values read are untouched from the internet client.

Never use `request.getParameterMap()` directly to construct the canonical query unless proven it keeps all required fidelity: it may have decoded, merged duplicate keys, or treated `+`/`;` under different settings. `StrictQueryV1` should parse the raw query first, then pass **the accepted parameter set** to the business layer or ensure the handler parser matches.

## 10. Options Beyond `StrictQueryV1`

`StrictQueryV1` is trivial to verify yet too restrictive for APIs carrying emails, phone numbers with `+`, nested URLs, or Unicode. Those require a V2 protocol with explicit delimiter and escaping rules.

### 10.1. Supporting Delimiters Inside Values

For example, to pass the literal value `red&blue`, a request might use:

~~~text
color=red%26blue
~~~

V2 must specify:

- Literal `&` separates pairs.
- `%26` decoded inside a **value** is literal `&` data, never starting a new pair.
- `%3D` decoded inside a value is a literal equals sign.
- The canonicalizer uses a standard percent-encoded representation and the router does not decode again.
- Decoded names/values must be valid UTF-8, length-bounded, and incapable of breaking signed field framing.

**Never decode the whole query before splitting `&`.**

### 10.2. Accepting Semicolons or Not?

Some legacy systems or frameworks accept `;` as a delimiter. If one layer reads `a=1;b=2` as two pairs while another reads it as one pair `a → 1;b=2`, you have a parser differential.

To support semicolons, explicitly specify whether they are delimiters, how `%3B` is escaped, and canonicalization order—and **never allow the gateway and backend to have different rules**. For greenfield designs, allowing only `&` per contract is usually simpler.

### 10.3. Duplicate Pairs and Ordered Parameters

An API like `tag=java&tag=security` may need a multi-value list. V2 must choose:

- Preserve pair arrival order or sort by name/value?
- Is `tag=java&tag=security` equivalent to `tag=security&tag=java`?
- Are repeated names interpreted as a list, or can certain parameters appear only once?
- Does the router/framework enforce the exact same model?

HMAC does not decide these semantics on its own. Signed query design must follow **the query data model the real handler uses**.

### 10.4. Values Containing `+` or Spaces

Under `application/x-www-form-urlencoded`, `+` usually represents space; under generic URI queries, plus may be literal. V2 must publish an unambiguous model and verify that JS/Java/Python libraries match on test vectors:

~~~text
q=a+b
q=a%20b
q=a%2Bb
~~~

Never blindly equate these three forms. Depending on the parser, they can represent distinct values.

### 10.5. Parameters Containing Nested URLs or Queries

~~~text
next=https%3A%2F%2Fexample.test%2Fpay%3Fa%3D1%26b%3D2
~~~

If nested URLs are needed, V2 must encode them as **a single value**, ensuring inner `?` or `&` characters do not inject outer parameters. The canonicalizer and redirect handler must also enforce separate open-redirect/SSRF checks; a valid HMAC does not prove a target URL is safe or authorized.

## 11. Proxies/Gateways and Query Parser Differentials

Typical flow:

~~~mermaid
flowchart LR
    C[Client] --> G[WAF / API Gateway]
    G --> V[HMAC verifier]
    V --> R[Router / Framework query parser]
    R --> H[Business handler]
~~~

A gateway may:

- Sort or reorder query parameters.
- Decode percent escapes or convert `+` into space.
- Collapse duplicate names via "first wins"/"last wins."
- Strip empty pairs or trailing `&`.
- Parse and re-serialize the URI, altering escaping or order.
- Alter path prefixes or authority, affecting the overall canonical request.
- Retry a request across another instance whose replay store is not synchronized.

### 11.1. Two Verification Locations

**Verifier at the gateway:** The gateway sees the request at the edge, parses and signs per contract prior to rewrites. The backend receives only the principal/structured request context from the gateway over a trusted channel, while ensuring the query data **used by the handler** is the verified data or contract-equivalent.

**Verifier at the backend:** The gateway must preserve the signed bytes/fields or provide a defined transformation mapping allowing client and backend to reconstruct identical canonical requests. Never trust internet-supplied `X-Original-Query` headers; if using proxy metadata, the proxy must strip client inputs and protect the internal channel.

### 11.2. Parser Differential Example

~~~http
GET /v1/orders?tenant=A;tenant=B HTTP/1.1
X-Key-Id: partner-a-k3
X-Signature: <illustrative-tag>
~~~

- The verifier may treat the whole `tenant=A;tenant=B` as one pair.
- A legacy parser may split on `;` into two pairs.
- The handler may select the last value `tenant=B`, differing from what the verifier believed it signed.

**Under `StrictQueryV1`, this request must be rejected at query validation.** Under a V2 supporting semicolons, test that every layer parses identically; a valid signature cannot repair an ambiguous parsing contract.

### 11.3. Real End-to-End Testing

A unit test of `StrictQueryV1.canonicalize()` alone is insufficient. Send requests through:

~~~text
Client -> Load balancer/WAF -> Gateway -> Verifier -> Framework -> Handler
~~~

In a test environment, capture the raw query at the edge, the signed canonical query, the parameter set delivered by the framework, and the final action/resource. Use test secrets and avoid logging replayable full signed production requests.

## 12. Delimiters Do Not Solve Replay, Key Rotation, or Authorization

### 12.1. Timestamp and Nonce Replay Protection

A spotless canonical query does not stop an attacker from **replaying an entire signed request** within the time window. The contract needs HMAC protection over `X-Timestamp` and `X-Nonce`.

Server:

1. Verify the timestamp is within the allowed skew.
2. Look up the secret by key ID and recompute HMAC over the canonical request.
3. Only **after the MAC is valid**, record the nonce using an atomic `putIfAbsent` in a shared store.
4. Reject previously used nonces; TTL must cover the entire window the request remains acceptable.
5. For sensitive operations, consider failing closed on store errors; idempotency handles business duplicates from fresh retries.

### 12.2. Key Rotation

~~~text
client: partner-a
keyId: partner-a-k2 -> secret v2, RETIRING
keyId: partner-a-k3 -> secret v3, ACTIVE
~~~

The verifier must use the exact signed `keyId` to look up the key record, verifying audience, state, algorithm, and matching secret. When migrating a canonical query contract, version the protocol and test across client/gateway/server. Never loop over multiple delimiter parsing rules and secrets trying to find a matching tag.

### 12.3. Authentication Differs from Authorization

A client with a valid HMAC can intentionally sign:

~~~http
DELETE /v1/orders/42?tenant=B HTTP/1.1
X-Key-Id: tenant-A-client-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag>
~~~

Canonical query `tenant=B` may satisfy V1, timestamp/nonce may be fresh, and the HMAC may match tenant A's secret. **That does not mean client A is allowed to delete tenant B's order.** Post-authentication, authorization must compare principal, action, resource, and tenant against server-side policy.

Never derive authorized tenants from a caller-asserted query. The signature proves only that the caller signed **that request**.

## 13. Query Delimiter Test Matrix

| Test | Raw query / scenario | Expectation under `StrictQueryV1` |
| --- | --- | --- |
| Absent query | `null` | Empty canonical query |
| Present-but-empty query | `""` | Reject |
| Single pair | `a=1` | Preserve `a=1` |
| Two ordered pairs | `a=1&b=2` | Preserve verbatim |
| Two reversed pairs | `b=2&a=1` | Canonicalizes to `a=1&b=2` |
| Empty value | `flag=` | Accept |
| Name only | `flag` | Reject |
| Empty name | `=1` | Reject |
| Two equals signs | `a=1=2` | Reject |
| Leading `&` | `&a=1` | Reject |
| Trailing `&` | `a=1&` | Reject |
| Consecutive `&` | `a=1&&b=2` | Reject |
| Only `&` | `&` | Reject |
| Duplicate name | `a=1&a=2` | Reject |
| Different-case names | `A=1&a=2` | Accept, keep distinct |
| Semicolon | `a=1;b=2` | Reject |
| Plus sign | `q=a+b` | Reject |
| Encoded ampersand | `q=a%26b` | Reject |
| Encoded equals | `q=a%3Db` | Reject |
| Encoded space | `q=a%20b` | Reject |
| Encoded percent | `q=a%2526b` | Reject |
| Question mark inside query | `a=1?b=2` | Reject per V1 |
| Raw fragment marker | `a=1#frag` | Reject per V1 |
| `/` inside value | `p=a/b` | Reject per V1 |
| Unicode | `q=đơn` | Reject per V1 |
| Exceeds length limit | Raw query > 4,096 bytes | Reject early |
| Too many parameters | Over 50 pairs | Reject early |
| Modify value after signing | `limit=10` → `limit=100` | Old HMAC fails |
| Reorder valid pairs | `a=1&b=2` → `b=2&a=1` | Same canonical query per V1 |
| Modify method/path after signing | Keep query/tag, alter signed method/path | HMAC fails |
| Modify body | Alter body bytes while keeping tag | HMAC fails when body digest is signed |
| Revoked key | Valid tag under old secret | Reject per credential status |
| Stale timestamp | Valid tag but expired | Reject freshness |
| Repeated nonce | Replay signed request | Reject replay |
| Concurrent replay | Two nodes receive same nonce | At most one request passes replay gate |
| Gateway sort/rewrite | Proxy changes query bytes or semantics | Must adhere to contract and preserve handler meaning |
| Parameter pollution | `tenant=A&tenant=B` | Reject duplicate keys |
| Authenticated, wrong tenant | Client A signs `tenant=B` | Authentication may pass; authorization denies |

### 13.1. Differential Tests Between Strings

Compare pairs:

~~~text
a=1&b=2       vs b=2&a=1
a=1           vs a=1&
a=1&b=2       vs a=1&&b=2
a=1           vs a
a=            vs a
q=a+b         vs q=a%20b
q=a%26b       vs q=a&b
role=user     vs role=user&role=admin
A=1&a=2       vs a=2&A=1
~~~

V1 must make a deterministic decision for each pair: only **valid** V1 strings with identical key/value maps may canonicalize identically. Every out-of-contract variant must be rejected rather than silently stripping data.

### 13.2. Test with Raw HTTP, Not Just Object Maps

During testing, compare:

- Raw request-target at the gateway.
- Raw query at the verifier.
- Canonical query bytes signed by client/verifier.
- Query map/list provided to the handler by the framework.
- Route, resource ID, principal, and authorization decision.

The most important tests are cases where **the verifier and handler could interpret things differently**; these cannot be uncovered merely by having two HMAC functions produce the same tag on an arbitrary string.

## 14. Real-World Scenario: Order-Update Webhook

A partner signs requests to query and update order status:

~~~http
GET /v1/orders?status=pending&limit=10 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <hmac-tag>
~~~

The client uses raw query `status=pending&limit=10`, while HMAC signs canonical query `limit=10&status=pending`. The gateway preserves query semantics, the verifier selects the key ID's secret, reconstructs the canonical string, and verifies the tag. After freshness and nonce checks, the handler filters orders belonging to **the verified principal's tenant**.

**Scenario A — Reordering:** The client sends `limit=10&status=pending`. Under V1, the canonical query matches so the signature can verify if all other signed fields are unchanged. However, a reused nonce must still be rejected as a replay.

**Scenario B — Extra `&`:** The client sends `status=pending&&limit=10`. V1 rejects because an empty pair appears. Never strip extra `&` characters before signing.

**Scenario C — Semicolon:** The client sends `status=pending;limit=10`. If the gateway treats `;` as a delimiter while the backend does not, meaning diverges. V1 rejects to avoid depending on legacy parsers.

**Scenario D — Value containing `&`:** The client wants to pass `q=red&blue` as **a single value**. V1 does not support this. Use a V2 contract supporting `%26` in values with strict split/decode rules, or pass complex data in a signed body.

**Scenario E — Duplicate names:** The client attempts `tenant=A&tenant=B`. V1 rejects to block parameter pollution. Even if the query contains only `tenant=B` with a valid HMAC under secret A, authorization must still check the actual tenant.

## 15. Common Implementation Mistakes

### 15.1. Decoding Before Splitting the Query

`%26` can turn into a literal `&` and create a new parameter downstream. When supporting percent-encoding, split on literal delimiters first, decode each name/value per contract, and block double decoding.

### 15.2. Treating Semicolon as `&` at One Layer

A gateway splitting on `;` while the backend does not creates a parser differential. Align the contract or reject semicolons.

### 15.3. Dropping Empty Pairs and Extra `&`

Silently rewriting `a=1&&b=2` into `a=1&b=2` can discard data and sign a different meaning from the original request. `StrictQueryV1` chooses to reject.

### 15.4. Collapsing Duplicate Parameters into a Map Before Verification

If the handler takes the last value while the canonicalizer keeps the first, the signature protects an unexecuted value. Use `Map<String,String>` only after guaranteeing **duplicate keys do not exist**.

### 15.5. Using `URLDecoder` Regardless of Query Encoding

`URLDecoder` applies form-encoding semantics to `+`. Never apply it blindly to every URI query. Standardize encoding and test across clients.

### 15.6. Sorting All Parameters When Order Matters

If a handler processes `step=first&step=second` in sequence, sorting erases the original meaning. Use a preserve-order protocol or an appropriate structured body.

### 15.7. Trusting a Signed Query as Proof of Permission

A client holding a real secret can still sign `tenant=B`. HMAC does not prove permission for B. The server must check authorization from the authenticated principal.

### 15.8. Excluding the Query from the Canonical Request

If the query affects filtering, target objects, or actions, altering the query without changing the HMAC leaves authentication under-scoped. Sign the canonical query alongside method, path, metadata, and necessary body digests.

## 16. Hands-On Exercises

1. **Delimiter classification:** Under V1, determine the outcomes of `a=1&b=2`, `b=2&a=1`, `a=`, `a`, `a=1=2`, `a=1&&b=2`, and `a=1;b=2`.
2. **Write Java unit tests:** Using JUnit, test `StrictQueryV1.canonicalize()` on valid and invalid cases. Specifically test absent query (`null`) vs. present-empty query (`""`).
3. **Write a golden test:** Build request `GET /v1/orders?b=2&a=1`, determine the canonical query, empty-byte body SHA-256, canonical bytes, and Base64URL HMAC.
4. **Parameter pollution:** Implement two mock parsers—"first wins" and "last wins"—for `tenant=A&tenant=B`. Demonstrate the differing outputs, then apply a duplicate-rejection policy at the pre-HMAC boundary.
5. **Gateway testing:** Send real requests through a reverse proxy containing `%26`, `+`, `;`, `&&`, reversed query order, and duplicate names. Compare raw query, canonical query, and parameters seen in the handler.
6. **Replay and authorization:** Client A sends a fresh request with valid HMAC and query `tenant=B`. Explain why a fresh nonce is insufficient and which authorization step must deny it.

## 17. Implementation Checklist

- [ ] Contract clearly separates path, query, and delimiters `?`, `&`, `=`.
- [ ] Explicit decisions exist for absent queries, empty queries, flags missing `=`, and empty values.
- [ ] Rules cover literal pair separators, extra `&`, `&&`, repeated `=`, and duplicate names.
- [ ] Explicitly specifies whether semicolon delimiters, percent-encoding, and form-encoded pluses are supported.
- [ ] If percent-decoding is used, split literal delimiters first and decode names/values once per the chosen standard.
- [ ] Canonicalizer and framework handler share the same query data model, avoiding first/last-wins mismatches.
- [ ] Ordering (preserve or sort) and repeated-key semantics are specified; never sort blindly.
- [ ] Enforce bounds on query length, pair count, encoding, and control characters.
- [ ] Canonical query is HMAC-signed alongside method, path, audience, and critical signed headers/body.
- [ ] Key ID maps to an active secret with matching audience/algorithm; rotation and revocation follow controlled procedures.
- [ ] Timestamp/nonce are signed; server uses a shared atomic nonce store with sufficient TTL against replays.
- [ ] HTTPS/TLS protects connections; gateways neither transform queries outside the contract nor introduce parser differentials.
- [ ] Authorization checks principal, action, resource, and tenant independently of caller-supplied queries.
- [ ] Positive, negative, and end-to-end tests traverse the real HTTP client, gateway, verifier, and router.

## 18. Self-Check Questions

1. **What is `?` used for?** Separating the path from the query in a URI, not delimiting between query pairs.
2. **Is `&` mandated as the separator by all URI RFCs?** No. It is a key/value convention adopted by this lesson's HMAC contract.
3. **Are `a=` and `a` identical in V1?** No. `a=` is valid with an empty value; `a` is rejected for missing `=`.
4. **Why is `a=1&&b=2` rejected?** Because an empty pair appears between the two `&` delimiters.
5. **Why not decode `%26` before splitting?** Because it can turn value data into a structural delimiter.
6. **Do `a=1&b=2` and `b=2&a=1` share the same V1 canonical query?** Yes, because V1 defines an unordered unique-key map sorted by ASCII name.
7. **Why is `role=user&role=admin` rejected?** Because duplicate names can cause first/last-wins mismatches and parameter pollution.
8. **Does `+` always mean space in HTTP queries?** No; that depends on form-encoding rules and the parser.
9. **Does query canonicalization prevent replays by itself?** No. Signed timestamps, nonces, and an atomic nonce store are required.
10. **Does a query with a valid HMAC for tenant B authorize client A?** No. Authorization must check the principal and resource against server policy.

**Conclusion:** Query delimiters define **the boundaries of HMAC-protected data**. A secure design must publish exact rules for splitting `?`, `&`, `=` and handling `;`, `+`, percent escapes, duplicate parameters, and empty parameters, then ensure the signer, verifier, gateway, and handler share identical semantics. An HMAC signature protects only the canonicalized bytes; replay protection, key management, and authorization remain independent control layers.
