# Empty Parameters in Query Canonicalization for HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **an absent query parameter**, **a parameter with an empty value**, **a parameter without `=`**, **an empty parameter name**, and **an empty query string**.
- Explain why these cases must have **explicit semantics and byte-level representation** when including the query in a canonical request.
- Recognize differences across HTTP clients, reverse proxies, API gateways, URL parsers, and backends when handling `?tag`, `?tag=`, `?tag=&limit=20`, `?=value`, duplicate values, or percent-encoding.
- Design an HMAC-SHA256 signing contract that intentionally permits **empty values** while rejecting ambiguous syntax.
- Write Java code that inspects the raw request-target, parses queries strictly, preserves the **absent vs. present-empty** distinction, and includes the query in `javax.crypto.Mac` signing.
- Test cases where a query is stripped, an `=` is added, ordering changes, duplicate parameters are injected, or a proxy normalizes after the client signs.
- Combine query canonicalization with timestamp/nonce replay protection, key rotation management, and authorization against the actual resource/business conditions.

**Context:** This lesson belongs to the **Query canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module builds HTTP request authentication using HMAC with a shared secret and a canonical request containing the method, URI, headers, or body per a signing contract. The focus of this lesson is **empty parameters**, a detail that can break signatures or create divergence between the request verified and the request the backend actually processes.

## 1. What Are Empty Parameters, and Why Are They Easily Confused?

Consider an endpoint listing items:

```http
GET /v1/items?tag=&limit=20 HTTP/1.1
Host: api.example.test
```

Here `tag` **is present** in the query with an empty string value (`""`), while `limit` has value `20`. The backend might define `tag=` as "filter by empty tag" or "disable tag filtering," yet that is **an API business rule**, not an automatic meaning shared across all frameworks.

At least five distinct forms must be distinguished:

| Request-target | Observation at raw query level | Interpretation to decide |
|---|---|---|
| `/v1/items` | No `?` character | No query; `tag` is **absent** |
| `/v1/items?tag=` | Has `tag`, has `=`, 0-byte value | `tag` is **present-empty** |
| `/v1/items?tag` | Has `tag` but **no `=`** | `tag` is a bare/flag parameter; parsers may interpret it as empty or null |
| `/v1/items?` | Has `?` but 0-byte query | Empty query string; clients/proxies may strip the `?` |
| `/v1/items?=value` | 0-byte parameter name | Empty name; APIs may reject or handle specially |

In HMAC request authentication, **never implicitly treat all of these cases as identical**. The signature input must use a representation agreed upon by both sides, and the backend must execute semantics **matching the verified representation**.

### Common Value Confusions

- `""`: empty string; present with length 0.
- `null`: "no data" in a programming API; HTTP queries do not natively carry a null type.
- **Absent**: the parameter name does not appear in the query.
- `"null"`: four ASCII characters `n-u-l-l`, **not null**.
- `" "`: a single space; if encoded in a URL, it is **not an empty value**.
- `"0"` or `"false"`: non-empty strings; never convert them to empty during canonicalization.

For example, in Java, if a `Map<String,String>` contains `tag → ""`, `map.containsKey("tag")` is `true`, whereas when `tag` is absent, `containsKey("tag")` is `false`. Calling only `get("tag")` and handling all cases alike can erase the distinction if a parser allows null values.

## 2. Why Is This a Security Issue in HMAC?

Suppose the client signs the request:

```text
GET /v1/items?tag=&limit=20
```

Yet a gateway or client library normalizes it to:

```text
GET /v1/items?limit=20
```

If the **raw request-target** is what is signed, the HMACs of these two strings differ. This typically causes authentication failures even when two business layers consider them equivalent.

More dangerously, the verifier might **drop empty parameters before signing**, while the backend **still uses them**. An attacker can then modify, add, or delete `tag=` without changing the message re-signed by the verifier, while altering backend logic.

```mermaid
flowchart LR
    C["Client / attacker<br/>?tag=&limit=20"] --> V["Verifier<br/>drops all empty values<br/>signs only limit=20"]
    V --> B["Backend<br/>sees tag is present<br/>takes a different business branch"]
    V -.-> D["Gap: executed data<br/>is not bound by HMAC"]
```

**Core invariant:** every parameter the backend uses to choose a resource, tenant, permission, filter, or action must be **signed under one consistent interpretation** or controlled by an equivalent trusted source.

A valid HMAC over data missing a critical parameter **does not guarantee** the executed request is the one the signer intended. Likewise, a request with a valid HMAC does not automatically grant access to another tenant: the backend must still enforce **authorization**.

## 3. Empty and Ambiguous Query Cases to Decide Upfront

| Input | Characteristic | Risk under ambiguous canonicalization | Example policy |
|---|---|---|---|
| `?tag=` | Name has empty value after `=` | Treated as absent | **Allow**, preserve `tag=` |
| `?tag` | Name has no `=` | One parser returns `""`, another returns null/flag | **Reject** |
| `?tag=&limit=20` | Empty value among pairs | Empty pair gets filtered out | **Allow**, preserve verbatim |
| `?tag=&` | Trailing `&` creates an empty segment | Parser may ignore segment | **Reject** |
| `?&tag=` | Leading empty segment | Parser may drop it | **Reject** |
| `?tag=&&limit=20` | Middle empty segment | Differences across parsers | **Reject** |
| `?=value` | Empty parameter name | Backend might permit blank names | **Reject** |
| `?=` | Empty name and empty value | May be viewed as a query with no pairs | **Reject** |
| `?tag=&tag=red` | Duplicate name | Backend picks first/last/all | **Reject** in profiles without duplicate support |
| `?tag==` | Two `=` characters | Splitting on first differs from splitting all | **Reject** in narrow profiles |
| `?tag=%20` | Percent-encoded space | `" "` differs from `""`; trimming can alter meaning | **Reject** in this lesson's ASCII-unreserved profile |
| `?tag=+` | `+` can be literal plus or form space | Two parsers can yield two results | **Reject** in this profile |
| `?tag=%00` | Percent-encoded NUL byte | Truncation/logic bugs across layers | **Reject** in this profile |
| `?` | Empty query with question mark | May be conflated with absent query | **Reject**; use URL without `?` |
| No `?` | Absent query | Easily treated as present-empty query | **Allow**, preserve absent state |

The last column is **the concrete policy used throughout this lesson**, not a standard imposed on every HTTP API. Other APIs may support bare parameters, empty names, `;` separators, or duplicate names, provided **grammar, canonicalization, and semantics** are consistent across client, verifier, gateway, and backend.

### Do Not Apply "Drop Empty Parameters" as a Cleanup Step

Anti-pattern:

```text
queryPairs = parse(rawQuery)
queryPairs = queryPairs.filter(pair -> pair.value is not empty)
canonicalQuery = serialize(queryPairs)
```

This causes:

```text
?tag=&limit=20      -> ?limit=20
?limit=20           -> ?limit=20
```

Two distinct requests produce **the exact same message to sign**. If the backend distinguishes "tag present but empty" from "tag absent," authentication policy diverges from business logic.

## 4. Percent-Encoding, `+`, and Whitespace: Empty Is Not Space

Some URL parsers apply `application/x-www-form-urlencoded` rules to queries: `+` is decoded as a space. However, **generic URL query syntax** and other URL parsers are not required to interpret `+` that way. These cases can have multiple interpretations:

```text
?tag=        -> tag is empty
?tag=%20     -> tag contains one space after percent-decoding
?tag=+       -> literal "+" or space depending on parser
?tag=%2B     -> literal "+" after percent-decoding
?tag=%2520   -> string "%20" after one decode; space if decoded twice
```

If a client uses Java's `URLEncoder` for queries, remember it targets **HTML form encoding** (`space → +`), and is not automatically an RFC 3986 canonicalizer for every signing protocol. Similarly, `URI.getQuery()` and `URI.getRawQuery()` do not return the same representation when percent-encoding is present.

There are two principled strategies:

1. **Sign a grammar-constrained raw query:** choose allowed characters, require a single spelling, preserve exact bytes and order, and reject out-of-grammar representations. This is the approach used in the hands-on exercise.
2. **Sign a canonicalized query per a full contract:** parse and decode **exactly once**, define Unicode/UTF-8, space/plus representation, percent-escape hex casing, empty vs. absent, duplicates, sorting, and re-encoding via one concrete algorithm. Client and verifier must use the same algorithm, and the backend must apply identical semantics.

**Never mix the two strategies:** signing the raw query on the client while decoding and re-serializing with `URLEncoder` on the verifier is a recipe for mismatches. Nor is a "sort names and join `key=value`" scheme sufficient without defining duplicate names, empty values, and delimiters inside values.

## 5. The `query-empty-v1` Contract: Allowing Empty Values Without Ambiguity

To create a byte-for-byte testable problem, we select a **narrow profile** for the endpoint:

```text
GET /v1/items
GET /v1/items?tag=
GET /v1/items?tag=&limit=20
GET /v1/items?limit=20&tag=
```

The API has only two optional parameters:

- `tag`: may be **absent** or present with an **empty/non-empty value** per grammar. The backend may define "`tag` present but empty" as a different filter from absent.
- `limit`: if present, must be a decimal integer from **1 to 100** with no leading zeros. `limit=` is **semantically invalid**, even if a generic parser accepts `name=` syntax.

### 5.1. Concrete Grammar

| Component | `query-empty-v1` rule |
|---|---|
| Path | Exact `/v1/items` |
| Absent query | Accept `/v1/items` |
| Query with `?` | Must contain at least one `name=value` with no empty segments |
| Parameter names | Only `tag` or `limit`, lowercase and case-sensitive |
| Assignment sign | Each pair has **exactly one** `=`; `?tag` is rejected |
| Empty value | Accept `tag=`; `limit=` is rejected by schema |
| Value characters | ASCII unreserved `A-Z a-z 0-9 . _ ~ -`, length 0 to 64 characters |
| Separator | Single `&` between two pairs |
| Duplicates | Reject duplicate names, even if values match |
| Percent-encoding, `+`, space, `;` | Unsupported and rejected in this version |
| Pair ordering | **Preserve wire order**, do not sort |
| Bare empty query | `/v1/items?` is rejected |
| HTTP method | Exact `GET`, no method override |
| Body | No body; canonicalizes the SHA-256 hash of **0 bytes** |
| Total raw query limit | Example: max 512 ASCII characters; ingress may enforce tighter limits |

This profile intentionally permits an empty value while excluding cases requiring extra decisions. It is unsuitable if an endpoint needs Unicode search, spaces, or multiple values per name; in that case, publish **another profile with full encoding and duplicate rules**.

### 5.2. Keeping Absent and Present-Empty Distinct

```text
/v1/items
   -> tagPresent = false, tagValue = none

/v1/items?tag=
   -> tagPresent = true,  tagValue = ""

/v1/items?tag=&limit=20
   -> tagPresent = true,  tagValue = "", limit = 20
```

If the backend needs to know "whether the parameter was supplied," use a structure carrying a **presence flag** or `Map.containsKey` instead of altering semantics by defaulting `tag=""` for absent cases. Even if an endpoint **intentionally** assigns both cases the same meaning, that equivalence must be an explicitly documented decision in both the contract and canonicalization.

### 5.3. Preserving Order Is a Choice, Not a Universal Truth

Two requests:

```text
/v1/items?tag=&limit=20
/v1/items?limit=20&tag=
```

are **parsed** into the same value set for this two-parameter profile, yet have **different raw request-targets**, producing different HMACs. That is valid: the signature binds each wire representation rather than collapsing semantically equivalent requests.

If a product requires query order **not to affect signatures**, it can specify sorting by name/value over a set of **canonically decoded** pairs, provided empty values, duplicates, and re-encoding are all precisely defined. Never turn on sorting at the gateway without migrating the client and verifier in lockstep.

## 6. Canonical Request Contract Binding Empty Queries with HMAC

Suppose client `catalog-client` has been provisioned an HMAC-SHA256 key with `keyId=k2`. Signing contract `hmac-query-empty-v1` specifies these lines:

| Line | Value in canonical string |
|---|---|
| 1 | `GET` |
| 2 | **Valid raw request-target**, e.g., `/v1/items?tag=&limit=20` |
| 3 | `host:api.example.test` |
| 4 | `x-client-id:catalog-client` |
| 5 | `x-key-id:k2` |
| 6 | `x-timestamp:<unix-seconds>` |
| 7 | `x-nonce:<random-nonce>` |
| 8 | `body-sha256:<base64url-sha256-of-empty-body>` |

Lines are joined by **LF** (byte `0x0a`), **with no trailing LF**, encoded as **UTF-8**, and computed as:

```text
tagBytes = HMAC-SHA256(secretK, UTF8(canonicalString))
signatureText = Base64URL_NoPadding(tagBytes)
```

Full HMAC-SHA256 is **32 bytes**, encoded as **43 ASCII characters** in unpadded Base64URL. The `X-Signature` header is excluded from the signed string. `clientId`, `keyId`, timestamp, and nonce are all signed so metadata cannot be swapped while reusing an old tag.

Sample request:

```http
GET /v1/items?tag=&limit=20 HTTP/1.1
Host: api.example.test
X-Client-Id: catalog-client
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <random-nonce>
X-Signature: <base64url-hmac-tag>

```

Items in `<...>` are **placeholders** to be replaced with valid data. The body in the sample request is **0 bytes**, not an empty newline or the JSON string `null`.

Canonical string (illustrative):

```text
GET
/v1/items?tag=&limit=20
host:api.example.test
x-client-id:catalog-client
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<random-nonce>
body-sha256:<base64url-sha256-of-empty-byte-array>
```

If an attacker removes `tag=` from the target while keeping the signature, line 2 changes and **the HMAC fails to match**. This is the primary reason for including the **raw request-target with empty parameters** in the signing contract.

## 7. Java 17+ Code: Strict Parsing and Signing Queries with Empty Values

The example below implements `query-empty-v1` accurately. The code takes a **raw request-target** like `/v1/items?tag=&limit=20` rather than a parser that dropped empty parameters. In production, the server must obtain this value from the **actually received** HTTP request at the verification point and guard against proxy rewrites.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedEmptyQueryV1 {
    private static final String PATH = "/v1/items";
    private static final String HOST = "api.example.test";
    private static final Pattern NAME =
            Pattern.compile("[A-Za-z][A-Za-z0-9_-]{0,31}");
    private static final Pattern VALUE =
            Pattern.compile("[A-Za-z0-9._~-]{0,64}");
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,63}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private SignedEmptyQueryV1() {}

    public record QueryValues(
            boolean tagPresent, String tagValue, Integer limitValue) {}

    public record RequestParts(
            String method, String rawTarget, String publicHost,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody) {}

    // Narrow-profile parser: always keeps "tag=" distinct from "absent tag".
    public static QueryValues parseTarget(String rawTarget) {
        if (PATH.equals(rawTarget)) {
            return new QueryValues(false, null, null);
        }
        if (rawTarget == null || !rawTarget.startsWith(PATH + "?")) {
            throw new IllegalArgumentException("Unsupported request-target");
        }
        String query = rawTarget.substring(PATH.length() + 1);

        // Reject bare '?', oversized queries, empty segments, and inputs
        // that another URL parser might silently discard.
        if (query.isEmpty() || query.length() > 512) {
            throw new IllegalArgumentException("Invalid query length");
        }

        Map<String, String> pairs = new LinkedHashMap<>();
        for (String pair : query.split("&", -1)) {
            int equal = pair.indexOf('=');
            if (pair.isEmpty() || equal <= 0 ||
                    pair.indexOf('=', equal + 1) >= 0) {
                throw new IllegalArgumentException("Invalid query pair");
            }

            String name = pair.substring(0, equal);
            String value = pair.substring(equal + 1);
            if (!NAME.matcher(name).matches() ||
                    !VALUE.matcher(value).matches() ||
                    (!"tag".equals(name) && !"limit".equals(name))) {
                throw new IllegalArgumentException("Unsupported query field");
            }

            // Check duplicates before inserting into map.
            if (pairs.containsKey(name)) {
                throw new IllegalArgumentException("Duplicate query field");
            }
            pairs.put(name, value);
        }

        Integer limit = null;
        if (pairs.containsKey("limit")) {
            String rawLimit = pairs.get("limit");
            // Only 1..100, no leading zeros, reject "limit=".
            if (!rawLimit.matches("(?:[1-9]|[1-9][0-9]|100)")) {
                throw new IllegalArgumentException("Invalid limit");
            }
            limit = Integer.parseInt(rawLimit);
        }

        return new QueryValues(
                pairs.containsKey("tag"), pairs.get("tag"), limit);
    }

    public static String canonical(RequestParts p)
            throws GeneralSecurityException {
        if (p == null || !"GET".equals(p.method()) ||
                !HOST.equals(p.publicHost()) ||
                p.rawBody() == null || p.rawBody().length != 0 ||
                p.clientId() == null || !ID.matcher(p.clientId()).matches() ||
                p.keyId() == null || !ID.matcher(p.keyId()).matches() ||
                p.timestamp() == null ||
                !p.timestamp().matches("(?:0|[1-9][0-9]{0,11})") ||
                p.nonce() == null ||
                !p.nonce().matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        parseTarget(p.rawTarget()); // Reject ambiguous query syntax.
        byte[] emptyBodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(p.rawBody());

        return String.join("\n",
                "GET",
                p.rawTarget(), // Sign validated raw target verbatim.
                "host:" + p.publicHost(),
                "x-client-id:" + p.clientId(),
                "x-key-id:" + p.keyId(),
                "x-timestamp:" + p.timestamp(),
                "x-nonce:" + p.nonce(),
                "body-sha256:" + B64.encodeToString(emptyBodyDigest));
    }

    private static byte[] mac(byte[] secret, RequestParts p)
            throws GeneralSecurityException {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(secret, "HmacSHA256"));
        return m.doFinal(canonical(p).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, RequestParts p)
            throws GeneralSecurityException {
        return B64.encodeToString(mac(secret, p));
    }

    public static boolean verify(
            byte[] secret, RequestParts p, String signature)
            throws GeneralSecurityException {
        if (signature == null ||
                !SIGNATURE.matcher(signature).matches()) {
            return false;
        }
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }
        if (received.length != 32 ||
                !B64.encodeToString(received).equals(signature)) {
            return false;
        }
        return MessageDigest.isEqual(mac(secret, p), received);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        // CSPRNG only simulates provisioning; never regenerate
        // a shared secret at the verifier for each HTTP request.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = B64.encodeToString(nonceBytes);

        RequestParts withEmptyTag = new RequestParts(
                "GET", "/v1/items?tag=&limit=20", HOST,
                "catalog-client", "k2",
                Long.toString(Instant.now().getEpochSecond()),
                nonce, new byte[0]);

        String signature = sign(secret, withEmptyTag);
        if (!verify(secret, withEmptyTag, signature)) {
            throw new AssertionError("Valid query rejected");
        }
        if (!parseTarget(withEmptyTag.rawTarget()).tagPresent() ||
                !parseTarget(withEmptyTag.rawTarget()).tagValue().isEmpty()) {
            throw new AssertionError("Empty value was lost");
        }

        RequestParts withoutTag = new RequestParts(
                withEmptyTag.method(), "/v1/items?limit=20", HOST,
                withEmptyTag.clientId(), withEmptyTag.keyId(),
                withEmptyTag.timestamp(), withEmptyTag.nonce(), new byte[0]);

        if (verify(secret, withoutTag, signature)) {
            throw new AssertionError("Removed empty field was accepted");
        }
        if (parseTarget(withoutTag.rawTarget()).tagPresent()) {
            throw new AssertionError("Absent value was changed");
        }

        try {
            parseTarget("/v1/items?tag&limit=20");
            throw new AssertionError("Bare parameter was accepted");
        } catch (IllegalArgumentException expected) {
            // PASS: contract requires '='.
        }

        System.out.println("Empty-query HMAC checks: PASS");
    }
}
```

### Explaining Decisions in the Code

1. `PATH + "?"` is a required prefix; `/v1/items` (no query) is distinguished from `/v1/items?` (empty query, rejected).
2. `split("&", -1)` preserves trailing or middle empty segments. It never skips `&&` or leading/trailing `&`.
3. Every pair must have **exactly one** `=`. Hence `tag=` is valid while `tag`, `=value`, and `tag==` are rejected.
4. `Map.containsKey("tag")` preserves **present-empty** versus **absent**, never collapsing both into `""`.
5. `VALUE` accepts only ASCII unreserved characters per profile, so `%`, `+`, `;`, spaces, CR/LF, and Unicode are rejected. Extra `=` signs and delimiters are checked separately.
6. The code **preserves pair order in the raw target** without sorting or re-encoding.
7. `canonical()` puts the **exact validated raw target** into HMAC; changing `?tag=&limit=20` to `?limit=20` alters the signature.
8. `verify()` validates unpadded Base64URL, decodes 32 bytes, re-encodes canonically, and compares the HMAC tag with `MessageDigest.isEqual`.
9. `main` is a simulation example; it intentionally reuses the same timestamp/nonce in a **signature unit test** to compare modified queries, which is not a permitted retry flow in production.

**Limitations:** This code is not a full HTTP filter. It does not check `timestamp` freshness against server time, decode/check actual nonce entropy, record nonces in a store, look up secrets by client/key ID, check key state, handle duplicate HTTP headers, enforce authorization, or rate-limit. Those steps belong in the surrounding security pipeline. `publicHost` is fixed as a constant in the example to avoid ambiguity; multi-host products need a clear trusted host policy.

## 8. Parsing Identically from Verifier to Backend

An often-overlooked step: even if the verifier signs the raw target accurately, if the backend uses a different parser to resolve `tag`, **the two layers can still diverge semantically**.

### Safe Processing Pattern

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / reverse proxy
    participant V as HMAC verifier
    participant K as Key store
    participant N as Shared nonce store
    participant B as Backend
    C->>C: Build rawTarget with tag= and sign canonical request
    C->>G: HTTPS GET /v1/items?tag=&limit=20
    G->>V: Preserve target or pass trusted original info
    V->>V: Validate raw query and parse tagPresent/tagValue
    V->>K: Lookup(clientId, keyId, environment)
    K-->>V: Shared secret and key status
    V->>V: Rebuild canonical bytes, HMAC, and verify signature
    alt Invalid signature or key
        V-->>C: Reject authentication
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Duplicate nonce or store error
            V-->>C: Reject replay / fail closed
        else Fresh nonce
            N-->>V: Inserted
            V->>B: Principal + verified parsed query
            B->>B: Authorization and tag filter logic
            B-->>C: Response
        end
    end
```

To prevent **parser differentials**, pass **the query parsed under the exact profile** from the verification layer to the handler over a trusted internal context (instead of letting each layer re-parse the raw URI with different rules). Protect the verifier→backend channel and block client-supplied headers like `X-Verified-Tag` or `X-Authenticated-Principal` from spoofing the context.

If the backend must re-parse the URI, use **the exact same parser/contract** and verify via tests that **the exact same value set and presence flags** are returned at every hop. Do not just verify the tag matches; verify the backend actually receives `tagPresent=true, tagValue=""` when the client signed `tag=`.

## 9. Reverse Proxies, URL Libraries, and Disappearing `?` Characters

Some components can:

- Strip trailing `?` on empty queries, turning `/v1/items?` into `/v1/items`.
- Drop `tag=` assuming empty parameters have no effect.
- Convert `?tag` into `?tag=`, or turn `?tag=+` into a space.
- Decode `%20`, `%2B`, `%26` and re-encode differently.
- Sort query parameters, merge duplicates, or apply `;` as a separator.
- Rewrite path/host before the verifier reads the request-target.

### Two Verifier Placement Approaches

**Verify at the edge before rewrites:** the verifier inspects the public request-target and enforces grammar and HMAC before forwarding to the backend. The gateway can forward the parsed result and principal over a protected internal channel; the backend must not expose a direct path bypassing verification.

**Verify behind a proxy:** the proxy must preserve the original request-target or an equivalent canonical form via a **trusted** source. Client-supplied headers like `X-Original-URI` or `X-Forwarded-*` carry no inherent security value; an authorized proxy must strip/overwrite them and protect the internal link.

**Test on the actual infrastructure.** Java `URI`, framework routers, HTTP clients, and reverse proxies can have differing normalization rules. Parser unit tests may pass while `?tag=` is still dropped before reaching the verifier.

## 10. How Do Replay, Key Rotation, and Authorization Relate?

### Timestamp and Nonce

HMAC over a query—even with empty parameters—**does not automatically prevent replays**. An attacker can resend the exact request with its valid signature. You must:

- Sign `timestamp` (e.g., Unix seconds) and `nonce` in the canonical request.
- Bound the timestamp to a server-defined window (e.g., ±300 seconds).
- Only **after the HMAC matches**, record `(clientId, nonce)` in a shared store via an **atomic insert-if-absent** operation; never use `GET` followed by `SET` and never store nonces in per-replica RAM.
- Set nonce TTL long enough to cover until the corresponding timestamp is no longer accepted.
- When the nonce store fails, sensitive endpoints should **fail closed**.

In production, every new request requires a fresh nonce. A retry with a fresh nonce may be treated as a new request; side-effecting operations require a separate **idempotency** mechanism where appropriate.

### Key ID and Rotation

`keyId=k2` only identifies the secret version, not the secret itself. The verifier looks up the exact `(environment, clientId, keyId)` and checks whether it is authorized to verify; during rotation, both `k1` and `k2` may be temporarily accepted, after which `k1` is revoked. Never try every key of every tenant to find one that matches. Revoked keys must be rejected even if a replica holds stale cache.

If a shared secret leaks, an attacker can **sign a fresh raw query with or without `tag=`** using a new timestamp/nonce. A replay store cannot save you; revoke the secret, rotate keys, and constrain permissions.

### Authentication Is Not Authorization

The verifier only proves the request was signed with a key belonging to the identified principal. If a query contains `tenant=other`, `scope=admin`, or parameter names influencing resources (in another API allowing them), the backend **must verify permissions** before acting. Never use a `query parameter` to self-grant tenant/role access for a principal with a valid HMAC.

In this lesson's illustrative endpoint supporting only `tag`/`limit`, the backend must still enforce catalog access rights and quotas for the principal; `tag=` controls only the filter per contract and must never become "bypass all permissions."

## 11. Empty-Parameter Test Matrix

| Test | Input/action | Expected outcome in `query-empty-v1` |
|---|---|---|
| No query | `/v1/items` | Valid; `tagPresent=false` |
| Present-empty tag | `/v1/items?tag=` | Valid; `tagPresent=true`, `tagValue=""` |
| Present-empty tag with limit | `/v1/items?tag=&limit=20` | Valid; tag still present and empty |
| Reversed order | `/v1/items?limit=20&tag=` | Valid, but **different canonical bytes** requiring re-signing |
| Remove empty param after signing | Sign `?tag=&limit=20`, send `?limit=20` | HMAC mismatch |
| Add empty param after signing | Sign `?limit=20`, send `?tag=&limit=20` | HMAC mismatch |
| Bare param | `/v1/items?tag` | Reject |
| Empty query | `/v1/items?` | Reject |
| Empty param name | `/v1/items?=value` or `?=` | Reject |
| Empty segment | `?tag=&`, `?&tag=`, `?tag=&&limit=20` | Reject |
| Duplicate name | `?tag=&tag=red` or `?tag=&tag=` | Reject |
| Multiple `=` | `?tag==` | Reject |
| Empty limit value | `?limit=` | Reject; numeric schema |
| Limit with leading zero | `?limit=020` | Reject |
| Percent/encoded space | `?tag=%20`, `?tag=%2B` | Reject in narrow ASCII profile |
| Literal plus sign | `?tag=+` | Reject |
| Undeclared parameter | `?debug=` | Reject |
| Invalid encoding | `?tag=%ZZ`, control chars | Reject |
| Query stripped by proxy | Client sends `?tag=` but verifier sees only path | Must not be accepted as valid for original signature |
| Valid signature with revoked key | Key state DISABLED | Reject |
| Replayed nonce | Re-send request/tag a second time, across replicas | At most one request passes replay gate |
| Valid signature, unauthorized | Client signs query for another tenant (different API) | Authn may pass; authz denies |

**The single most important test** is not merely "can `?tag=` be parsed," but **client signs `?tag=`, verifier observes `?tag=`, and backend processes `tagPresent=true`**. That confirms alignment across wire representation, canonical signature, and semantics.

## 12. Common Design Mistakes

1. **Treating empty values as absent:** writing `if (value.isBlank()) skip` before signing. If the backend distinguishes field presence, the signature no longer covers the full request.
2. **Treating bare parameters as empty without a contract:** `?tag` may be normalized to `?tag=` by a parser; either agree on equivalence or reject.
3. **Using `Map.get` to check presence:** can lose the distinction between null and absent, especially if the parser assigns null to bare parameters. Use `containsKey` or a record with a presence flag.
4. **Accidentally dropping empty segments:** Java's default `split("&")` drops trailing empty segments, turning `?tag=&` into a valid pair. Use `split("&", -1)` and reject.
5. **Using `URLEncoder` on one side and raw query on the other:** `+` and percent-encoding can be interpreted differently.
6. **Sorting queries on the verifier but not the client:** identical semantics produce different signatures, or critical duplicates get dropped.
7. **Permitting duplicates while picking one value arbitrarily:** verifier uses first while backend uses last, causing divergence in resource/tenant selection.
8. **Omitting query from the canonical request:** an attacker alters empty/non-empty queries while keeping a valid HMAC if the backend uses the query to decide actions.
9. **Running only unit tests without proxies:** ingress may strip `?`, drop empty params, or alter host/path.
10. **Treating a valid HMAC as implicit authorization:** a signed query grants no permission over other resources; the backend must still authorize.
11. **Using timestamps without a nonce store:** requests with valid tags can still be replayed within the time window.
12. **Rotating secrets while keeping stale key IDs/caches unclear:** key rotation requires versioned keys, explicit states, and consistent revocation.

## 13. Hands-On Exercise: Empty Query Parameters Through a Gateway

The `catalog-api` system exposes:

```text
GET /v1/items?tag=&limit=20
```

The client uses HMAC-SHA256 with `clientId=catalog-client`, `keyId=k2`. The API runs behind a reverse proxy, the verifier has two replicas, and nonces are stored in Redis/a database supporting atomic operations.

Implement the following:

1. **Specify semantics:** clarify whether absent `tag`, `tag=`, `tag` without `=`, and `tag=%20` are accepted, and if so, what each means. Do not assume they are identical.
2. **Define grammar:** rules for name/value, `=`, duplicates, empty segments, query order, encoding, and maximum length; document exact rejection conditions.
3. **Write a Java client:** finalize the raw request-target and headers, generate timestamp/nonce, compute HMAC over canonical bytes via `javax.crypto.Mac`, and send **the exact signed request**.
4. **Write a verifier:** extract a trusted raw target, parse `tagPresent`/`tagValue`, look up the right key by `(env, clientId, keyId)`, and verify the HMAC tag, timestamp, and nonce.
5. **Align the backend:** consume the verified parsed query from the verifier or a shared parser, proving `tag=` is never dropped during routing.
6. **Run negative tests:** `?tag`, `?tag=&`, `?=value`, `?tag=&tag=red`, `?tag=+`, `?limit=`, and modifying/removing `tag=` after signing.
7. **Test the proxy:** configure a gateway to strip empty queries, reorder parameters, or decode percent-encoding in a test environment; observe signature failures and enforce rejection when the contract breaks.
8. **Secure the full flow:** describe replay across two replicas, rotation from `k1` to `k2`, and a case where a client has a valid HMAC but lacks permission to read a tenant's data.

**Completion criteria:** You demonstrate **absent ≠ present-empty** across parser, canonical request, and backend; every out-of-contract mutation is rejected or fails signature verification; the verifier never drops empty parameters; and replay and authorization are enforced independently.

---

## Remember

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **empty parameters** are not "harmless" details you can strip when signing. `?tag=`, `?tag`, absent queries, empty queries, and empty parameter names can carry **distinct representations or semantics**. Design **query canonicalization with a byte-level contract**, preserve the distinction between **absent** and **present-empty**, test consistently through proxies/gateways, and then compute HMAC-SHA256. A valid signature still requires **timestamp/nonce replay protection**, **key rotation**, and **authorization** at the business processing layer.
