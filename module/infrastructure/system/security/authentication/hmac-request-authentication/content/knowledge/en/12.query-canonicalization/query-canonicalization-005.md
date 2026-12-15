# Repeated Parameters in Query Canonicalization: Preserving Semantics When Signing with HMAC

> **Chapter:** Query canonicalization  
> **Lesson:** Repeated parameters  
> **Scope:** HTTP request authentication using HMAC and a shared secret. Client and server build a canonical request from the method, URI, signed headers, and/or body according to a signing contract. This lesson covers **query parameters appearing multiple times**, multivalue representations, parser mismatch risks, safe normalization policies, Java 17+ examples, proxy/gateway testing, replay, key rotation, and separating authentication from authorization.

## 1. What Is a Repeated Parameter?

A URL query can contain **the same parameter name multiple times**:

```http
GET /v1/products?tag=java&tag=security HTTP/1.1
Host: api.example.test
```

Here there are two name–value pairs:

```text
("tag", "java")
("tag", "security")
```

This is a **repeated parameter** (*repeated/duplicate query parameter*). Never automatically assume the last value overwrites the first, the two values merge into a list, or the request must always be rejected. The actual semantics are determined by **the API contract, parser, framework, and business layer**.

In HMAC authentication, the design question is not simply "how do we sort the query?", but rather:

> **Does a signed canonical query accurately and completely represent the query that the backend will ultimately execute?**

If the verifier signs a representation that dropped repeated parameters while the backend uses the dropped parameter, **a signature can be valid for a different action than the one executed**.

### Two Common Examples

**Example A — Valid meaningful repeated values:**

```text
GET /v1/products?tag=java&tag=security
```

If the API defines `tag` as a filter list, both `java` and `security` are meaningful.

**Example B — Ambiguous repeated parameter:**

```text
POST /v1/transfers?to=alice&to=bob
```

If `to` must identify **a single unique recipient**, the query above is ambiguous. Letting different layers pick the first or last value is dangerous; **rejecting the request** is the clearest choice.

## 2. Why Are Repeated Parameters a Security Issue for HMAC?

Suppose a legitimate client signs the request:

```http
POST /v1/transfers?to=alice HTTP/1.1
X-Key-Id: client-a-k2
X-Timestamp: 1795800000
X-Nonce: 13bcd5f418fd494b94b040041249ab61
X-Signature: v1=<VALID_TAG>
```

A design flaw can occur if:

1. The verifier reads the query into a `Map<String, String>` and keeps only **the first value** of each key.
2. The backend instead takes **the last value** or processes a list under different rules.
3. A request arrives at the server containing `?to=alice&to=bob`, yet the verifier still constructs canonical query `to=alice`.
4. The old signature can still match the canonical request built by the verifier, while the backend executes the operation with `to=bob`.

This is a form of **HTTP Parameter Pollution (HPP) / parser differential**. The flaw is not in the HMAC-SHA256 algorithm: it lies in **two layers interpreting the signed data differently**.

```mermaid
flowchart TD
    A["HTTP query: to=alice&to=bob"] --> B["Verifier parses: takes first value"]
    A --> C["Backend parses: takes last value"]
    B --> D["Canonical query: to=alice"]
    D --> E["HMAC may match tag signed for to=alice"]
    C --> F["Business logic processes to=bob"]
    E --> G["Trust boundary violation"]
    F --> G
```

**Security goal:** If two requests produce **the same canonical query**, they must not lead to two security-relevant actions that differ in the backend. When you cannot prove that invariant, **reject ambiguity** instead of guessing.

## 3. A Query String Does Not Define a Standard Multimap Data Type

Under generic URI syntax (RFC 3986), the **query** is a component of the URI. Interpreting it as `name=value` and using `&` to separate pairs is **an application/protocol convention**, not a universal rule enforceable on all URIs.

Example:

```text
?tag=java&tag=security
```

Different parsers might transform this into:

| Parser model | Illustrative result | Risk |
| --- | --- | --- |
| **First value wins** | `tag = "java"` | Drops `security` if another layer uses it. |
| **Last value wins** | `tag = "security"` | Drops `java` if another layer uses it. |
| **List/multimap** | `tag = ["java", "security"]` | Must know whether **order and multiplicity** are meaningful. |
| **Comma join** | `tag = "java,security"` | Can be confused with a single literal value containing a comma. |
| **Reject duplicate** | HTTP 400/4xx | Suitable for parameters allowing only a single value. |
| **Set** | `tag = {"java", "security"}` | May lose order or count of identical values. |

Never assume a Java, JavaScript, or Go framework or a proxy always follows the same row in this table. API calls, library versions, and parser configurations can all yield different outcomes.

Specifically:

- `Map<String, String>` **does not hold enough information** to represent repeated parameters.
- `Map<String, List<String>>` preserves multiple values if no earlier parser discarded data.
- An **ordered list of pairs** `List<(name, value)>` is required to represent ordering across **different keys** when the API needs it.
- A `Set` can make `tag=a&tag=a` indistinguishable from `tag=a`. That is a **semantic change** if multiplicity matters.

**Principle:** Never convert a query into a lossy data structure **before** checking the repeated-parameter policy and building the signing input.

## 4. Three Canonicalization Policies for Repeated Parameters

No single approach fits every endpoint. The signing contract must choose and **bind exactly one policy**.

### 4.1. Policy A: Reject Repeated Parameters

For example, a payment API accepts each parameter `orderId`, `currency`, `amount` **only once**:

```text
Accept:
  ?currency=VND&orderId=42

Reject:
  ?currency=VND&currency=USD&orderId=42
  ?orderId=42&orderId=42
```

Steps:

1. Extract the **raw query** at the defined verification point.
2. Parse pairs **without dropping duplicates**.
3. Decode/canonicalize parameter names per policy.
4. If two pairs have the same logical name after canonicalization → **reject**.
5. Only then sort parameter names (if the contract states order does not matter) to construct the canonical query.

**Strength:** eliminates a large class of parser mismatches and is easy to test. **Limitation:** cannot be used for APIs intentionally accepting a list of multiple values with the same name.

### 4.2. Policy B: Allow Repetition and **Preserve Pair Order**

For example, an API defines an ordered list of operations:

```text
?step=validate&step=charge&step=notify
```

The canonical query preserves **all pairs in exact order**:

```text
step=validate&step=charge&step=notify
```

```text
?step=notify&step=charge&step=validate
```

is **a different signing input**. The backend must consume the exact verified pair list preserving order; never convert it into a `Map` or re-sort after verification.

**Suitable when:** repeated lists have business-significant order, or ordering across different keys also matters.

### 4.3. Policy C: Allow Repetition as an **Order-Independent Multiset**

For example, a search API declares `tag` to be a filter set where arrival order does not affect results:

```text
?tag=security&tag=java
?tag=java&tag=security
```

Both can be defined to canonicalize to:

```text
tag=java&tag=security
```

The rule sorts by **encoded name**, then **encoded value**, while preserving **every occurrence**:

```text
?tag=a&tag=a
  -> tag=a&tag=a      // Twice, does not collapse to tag=a.
```

However, if the backend treats the tag list as an **ordered list** or a parser overwrites duplicates, sorting causes the verifier and business logic to diverge. Choose multiset only when the API contract itself confirms **order has zero meaning** and the backend is tested to comply.

**Distinguishing set vs. multiset:** a *set* drops identical values; a *multiset* keeps the **multiplicity** of each value. When signing HMAC, never convert a multiset into a set unless that exact semantics is proven and explicitly specified.

### Selection Table

| Question | Reject duplicates | Preserve order | Sort multiset |
| --- | --- | --- | --- |
| Does the API allow the same key to repeat? | No | Yes | Yes |
| Does pair order matter? | No, once confirmed | **Yes** | **No** |
| Preserves count of identical occurrences? | No duplicates | **Yes** | **Yes** |
| Requires matching parser/verifier/backend? | Yes | Yes | Yes |
| Risk if misconfigured | Rejects valid requests | MAC fails if proxy reorders | Signature may protect wrong meaning if backend relies on order |
| Suitable use cases | Orders, payments, `tenantId` | Ordered operation sequences | Order-insensitive tags/filters |

**Starting recommendation:** if the API has no genuine need for repeated parameters, **reject duplicates**. If repetition is needed, **prefer preserving order** unless multiset semantics are justified and verified by tests.

## 5. "Same Parameter" Must Be Determined **After Canonicalization**

Comparing only raw `name` strings can miss aliases.

Example:

```text
?role=user&%72ole=admin
```

`%72` is the ASCII byte `r`, so `role` and `%72ole` can be decoded by a parser into **the same name `role`**. If the verifier checks only raw keys, it thinks there are two distinct keys; the backend may merge them into one.

Similarly:

```text
?name=a+b
?name=a%20b
?name=a%2Bb
```

Can be interpreted differently depending on the parser:

- In some **form-urlencoded** parsers, `+` denotes a space.
- In generic URI queries, `+` does not implicitly mean space.
- `%2B` represents the literal plus byte `+`.

Therefore, a signing contract must specify **exactly** how to handle:

1. Splitting the raw query by the **unencoded `&` delimiter**, if the contract defines `&` as separator.
2. For each pair, splitting at **the first literal `=`**; or rejecting any additional literal `=` under a strict policy.
3. Decoding percent-triplets with strict UTF-8 **once**; never decoding the entire query before splitting.
4. Deciding whether literal `+` is accepted; never applying a form decoder to queries unless the contract specifies it.
5. Normalizing hex representation (`%2B` vs. `%2b`), unreserved characters, and Unicode consistently.
6. Detecting duplicates by **logical name after decoding/canonicalization**, not just raw spelling.
7. Preserving **multiplicity and order** if the contract allows duplicates.

### Split Delimiters **Before** Percent-Decoding

Example:

```text
?note=red%26blue&mode=fast
```

Must be parsed into two pairs:

```text
("note", "red&blue")
("mode", "fast")
```

If decoded whole first:

```text
note=red&blue&mode=fast
```

and then split on `&`, the system could hallucinate an extra `blue` parameter. Likewise, `%3D` represents an `=` inside a value; decoding whole before splitting pairs can corrupt structure too.

**Invariant:** delimiter characters appearing **after decoding** are solely data inside a parsed component and must never become new delimiters at a subsequent layer.

## 6. Ambiguous Cases the Contract Must Resolve

| Raw query | Two possible interpretations | Clear handling approach |
| --- | --- | --- |
| `?x=1&x=2` | Pick first/last value or a list. | Reject or preserve both pairs per endpoint. |
| `?x=1&x=1` | Two occurrences or one value. | Do not silently deduplicate. |
| `?x=1&%78=2` | Two different raw keys, same logical key `x`. | Canonical-decode before duplicate check; strict contracts may reject `%78`. |
| `?x` | Flag without `=`. | Distinguish from `x=` or reject per grammar. |
| `?x=` | Key with empty value. | Acceptable if endpoint supports empty values. |
| `?x=1&&y=2` | Empty pair in the middle. | Reject instead of silently skipping. |
| `?x=1&` | Empty trailing pair. | Reject per illustrative grammar. |
| `?=value` | Empty name. | Reject on APIs not supporting empty keys. |
| `?x=a=b` | Equals sign inside value. | Allow only if grammar defines it; strict examples require `a%3Db`. |
| `?x=a%26y%3D1` | Value contains encoded `&` and `=`. | Parse raw first; if backend uses parsed values, never re-parse as a fresh query. |
| `?x=a+b` vs. `?x=a%20b` | Plus may be literal or space. | Pick one rule; never mix URI and form semantics. |
| `?x=%2526admin%3Dtrue` | Double decoding turns `%26` into `&`. | Decode once; strict contracts may reject literal `%` after decode. |
| `?tag=%C3%A9` vs. `?tag=e%CC%81` | Composed/decomposed Unicode. | Enforce NFC or preserve byte distinction consistently. |
| `?x=%C0%AF` | Overlong/malformed UTF-8. | Reject invalid UTF-8. |
| `?x=%0Aadmin` | Control character after decode. | Reject or strictly restrict; block CR/LF injection. |
| `?x=1;y=2` | Legacy parsers may treat `;` as separator. | If unsupported, reject `;` to avoid parser differentials. |

**Do not "fix the bug" by signing the last value.** If the backend uses the first value, the bug simply flips direction. The fix is **choosing a single contract and testing end-to-end**.

## 7. Designing the Illustrative `QUERY-V1` Contract for HMAC

This lesson uses an illustrative contract **stricter than general URIs**. It is not a mandatory standard for all APIs:

1. The query is taken as a **raw query excluding `?`** from a **trusted** request target at the verification point.
2. Absent and empty queries share canonical value `""` **only when the API treats both forms identically**. If the backend distinguishes `/path` from `/path?`, reject or sign the difference explicitly.
3. At most **50 pairs**, raw query up to **4096 ASCII characters**, encoded name up to 128 characters, encoded value up to 2048 characters; production also needs full-request and URL bounds at ingress.
4. Every pair has the form `name=value`; requires **exactly one literal `=`** as separator; `name` is non-empty, `value` may be empty.
5. Accept only literal `&` as pair separator. Empty pairs, trailing `&`, or empty names are rejected.
6. Names are ASCII **unreserved** (`A–Z a–z 0–9 - . _ ~`), avoiding `[ ]` or extra separators; real endpoints should enforce a name allowlist.
7. Values are percent-encoded from **UTF-8**. Only ASCII unreserved characters appear literally; other bytes become **uppercase** hex `%HH`. Spaces must be `%20`, and literal plus signs must become `%2B`.
8. Percent-encoding is decoded **once**; reject invalid `%` syntax, malformed UTF-8, control characters, and non-NFC Unicode. The illustrative contract also rejects decoded `%` and `;` to curb downstream double-decoding/legacy-separator risks.
9. Under `REJECT_DUPLICATES`: detect duplicates by **decoded name** and reject; then sort by encoded name (since the endpoint declares order across distinct keys irrelevant).
10. Under `PRESERVE_ORDER`: allow repeated names, **keeping every pair and original order**; the business layer must consume the validated list.
11. Every query after validation must **match its exact canonical encoded form**; do not silently accept `%61` instead of `a` or `%2b` instead of `%2B`.
12. Never silently fall back from `REJECT_DUPLICATES` to `PRESERVE_ORDER` just because the server/framework received repeated parameters.

Reason for rule 8: this API is intentionally narrow. If business logic truly requires values containing `%` or `;`, relax the contract **deliberately**, align backend/gateway parsers, and add tests. Do not infer that all percent-encoded values are unsafe under RFC 3986.

### Canonical Query Examples Under `QUERY-V1`

| Input (raw query, without `?`) | `REJECT_DUPLICATES` | `PRESERVE_ORDER` |
| --- | --- | --- |
| `z=9&a=1` | `a=1&z=9` | `z=9&a=1` |
| `a=1&z=9` | `a=1&z=9` | `a=1&z=9` |
| `tag=java&tag=security` | Reject duplicate | `tag=java&tag=security` |
| `tag=security&tag=java` | Reject duplicate | `tag=security&tag=java` |
| `tag=java&tag=java` | Reject duplicate | `tag=java&tag=java` |
| `q=h%E1%BB%93%20s%C6%A1` | Keep valid form | Keep valid form |
| `q=a+b` | Reject raw `+` | Reject raw `+` |
| `q=a%2Bb` | Accept | Accept |
| `role=user&%72ole=admin` | Reject noncanonical `%72` | Reject noncanonical `%72` |
| `x=1&&y=2` | Reject empty pair | Reject empty pair |

**Do not equate `QUERY-V1` with the canonical query of AWS SigV4, OAuth 1.0, or RFC 9421.** Each protocol defines its own signing byte layout and covered component rules. When adopting a standard, follow that standard instead of mixing rules that merely "look reasonable."

## 8. Java 17+: Canonicalizing Queries Without Losing Repeated Parameters

The following code implements **the two `QUERY-V1` illustrative policies**: rejecting duplicates or preserving order. It accepts **a raw query string captured accurately at the trust boundary**, never a pre-parsed `Map<String, String>` that dropped duplicates.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class HmacQueryParametersV1 {
    public enum Policy {
        REJECT_DUPLICATES,
        PRESERVE_ORDER
    }

    public record Parameter(String name, String value) {}
    public record CanonicalQuery(String encoded, List<Parameter> parameters) {}

    private record Entry(
            String encodedName, String encodedValue, Parameter value) {}

    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private HmacQueryParametersV1() {}

    private static boolean unreserved(int b) {
        return (b >= 'A' && b <= 'Z')
                || (b >= 'a' && b <= 'z')
                || (b >= '0' && b <= '9')
                || b == '-' || b == '.' || b == '_' || b == '~';
    }

    private static int hex(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    }

    private static String encodeCanonical(String decoded) {
        byte[] bytes = decoded.getBytes(StandardCharsets.UTF_8);
        StringBuilder out = new StringBuilder();
        for (byte value : bytes) {
            int b = value & 0xFF;
            if (unreserved(b)) {
                out.append((char) b);
            } else {
                out.append('%')
                        .append(HEX[b >>> 4])
                        .append(HEX[b & 0x0F]);
            }
        }
        return out.toString();
    }

    private static String decodeCanonical(String raw)
            throws CharacterCodingException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        for (int i = 0; i < raw.length();) {
            char ch = raw.charAt(i);
            if (ch == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Truncated %HH");
                }
                int high = hex(raw.charAt(i + 1));
                int low = hex(raw.charAt(i + 2));
                if (high < 0 || low < 0) {
                    throw new IllegalArgumentException("Invalid %HH");
                }
                bytes.write((high << 4) | low);
                i += 3;
            } else {
                // Reject '+', '&', '=', ';', literal non-ASCII, etc.
                if (ch > 0x7F || !unreserved(ch)) {
                    throw new IllegalArgumentException(
                            "Noncanonical literal query byte");
                }
                bytes.write(ch);
                i++;
            }
        }

        String decoded = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes.toByteArray()))
                .toString();

        if (!Normalizer.isNormalized(decoded, Normalizer.Form.NFC)) {
            throw new IllegalArgumentException("Non-NFC query component");
        }
        boolean forbidden = decoded.codePoints().anyMatch(
                cp -> Character.isISOControl(cp) || cp == '%'
                        || cp == ';');
        if (forbidden) {
            throw new IllegalArgumentException(
                    "Forbidden decoded query character");
        }

        // Canonical form: direct unreserved, uppercase %HH for other bytes.
        if (!encodeCanonical(decoded).equals(raw)) {
            throw new IllegalArgumentException(
                    "Query component is not in canonical encoding");
        }
        return decoded;
    }

    public static CanonicalQuery canonicalize(
            String rawQuery, Policy policy)
            throws CharacterCodingException {

        Objects.requireNonNull(policy);
        // Example contract treats absent query and empty query as equivalent.
        if (rawQuery == null || rawQuery.isEmpty()) {
            return new CanonicalQuery("", List.of());
        }
        if (rawQuery.length() > 4096 || rawQuery.startsWith("?")) {
            throw new IllegalArgumentException("Invalid raw query input");
        }

        String[] fields = rawQuery.split("&", -1);
        if (fields.length > 50) {
            throw new IllegalArgumentException("Too many query pairs");
        }

        List<Entry> entries = new ArrayList<>();
        Set<String> seenNames = new HashSet<>();
        for (String field : fields) {
            int equal = field.indexOf('=');
            if (equal <= 0) {
                // Missing '=', empty name, or empty pair.
                throw new IllegalArgumentException("Expected name=value");
            }
            String encodedName = field.substring(0, equal);
            String encodedValue = field.substring(equal + 1);
            if (encodedName.length() > 128 || encodedValue.length() > 2048) {
                throw new IllegalArgumentException("Query component too long");
            }

            String name = decodeCanonical(encodedName);
            String value = decodeCanonical(encodedValue);
            if (!name.matches("[A-Za-z0-9._~-]+")) {
                throw new IllegalArgumentException("Invalid query key");
            }
            if (policy == Policy.REJECT_DUPLICATES
                    && !seenNames.add(name)) {
                throw new IllegalArgumentException(
                        "Repeated query parameter: " + name);
            }

            entries.add(new Entry(
                    encodedName, encodedValue, new Parameter(name, value)));
        }

        List<Entry> forSignature = new ArrayList<>(entries);
        if (policy == Policy.REJECT_DUPLICATES) {
            // Contract: ordering across distinct keys does not affect business logic.
            forSignature.sort(Comparator
                    .comparing(Entry::encodedName)
                    .thenComparing(Entry::encodedValue));
        } // PRESERVE_ORDER retains all pairs and original order.

        List<String> canonicalPairs = new ArrayList<>();
        for (Entry e : forSignature) {
            canonicalPairs.add(e.encodedName() + "=" + e.encodedValue());
        }

        // Preserve validated list in request order so backend can use it
        // directly; DO NOT re-parse with a parser that has different semantics.
        List<Parameter> parameters = new ArrayList<>();
        for (Entry e : entries) {
            parameters.add(e.value());
        }
        return new CanonicalQuery(
                String.join("&", canonicalPairs),
                List.copyOf(parameters));
    }

    private static void expectRejected(String raw, Policy policy)
            throws Exception {
        try {
            canonicalize(raw, policy);
            throw new AssertionError("Must reject: " + raw);
        } catch (IllegalArgumentException
                 | CharacterCodingException expected) {
            // Only intentionally invalid test inputs reach here.
        }
    }

    public static void main(String[] args) throws Exception {
        CanonicalQuery unique = canonicalize(
                "z=9&a=1", Policy.REJECT_DUPLICATES);
        if (!unique.encoded().equals("a=1&z=9")) {
            throw new AssertionError("Unexpected sorting");
        }

        CanonicalQuery ordered = canonicalize(
                "tag=java&tag=security", Policy.PRESERVE_ORDER);
        if (!ordered.encoded().equals("tag=java&tag=security")
                || ordered.parameters().size() != 2) {
            throw new AssertionError("Lost duplicate values/order");
        }

        expectRejected("amount=100&amount=999",
                Policy.REJECT_DUPLICATES);
        expectRejected("role=user&%72ole=admin",
                Policy.REJECT_DUPLICATES);
        expectRejected("x=1&&y=2", Policy.PRESERVE_ORDER);
        expectRejected("q=a+b", Policy.REJECT_DUPLICATES);
        expectRejected("q=%C0%AF", Policy.REJECT_DUPLICATES);
        expectRejected("x=%2526admin%3Dtrue", Policy.REJECT_DUPLICATES);

        CanonicalQuery utf8 = canonicalize(
                "q=h%E1%BB%93%20s%C6%A1", Policy.REJECT_DUPLICATES);
        if (!utf8.parameters().get(0).value().equals("hồ sơ")) {
            throw new AssertionError("Invalid UTF-8 decoding");
        }

        System.out.println("PASS: repeated query parameter policies");
        System.out.println("Canonical unique: " + unique.encoded());
        System.out.println("Canonical ordered: " + ordered.encoded());
    }
}
```

### Design Analysis of the Example

- `canonicalize(...)` does **not** read the HTTP request; the adapter must supply the **raw query at the exact verification point** before any parser drops duplicates.
- `REJECT_DUPLICATES` detects repeated names by logical name, then sorts by **encoded name**; sorting is valid only if the backend ignores ordering across different keys.
- `PRESERVE_ORDER` keeps pair count and order intact; `tag=java&tag=security` signs differently from `tag=security&tag=java`.
- `CanonicalQuery.parameters` stores the decoded/validated value list; the business layer should **consume this exact validated representation**, rather than re-parsing the query with another parser.
- The code accepts `x=` as an empty value but rejects `x` without `=`. This is **a contract choice**, not a general URI rule.
- The code rejects `%61` when it is an alternate encoding for `a`, and rejects `%2b` when the contract mandates uppercase hex. This ensures a request has **one unique valid representation**.
- Decoded values containing `%` or `;` are rejected **intentionally strictly**; applications needing those characters must design a different policy and control downstream decoding.
- `Normalizer.Form.NFC` requires consistent Unicode across **both verifier and business parser**. If the API does not need Unicode query keys, restricting keys to ASCII as in the example reduces ambiguity.
- `CharacterCodingException` and `IllegalArgumentException` on invalid requests should map to **4xx client errors**, without leaking sensitive details.
- HMAC key lookup, replay store, HTTP request limits, routing, proxies, and authorization are not yet integrated; they belong in the surrounding authentication layer.

**Note on Java methods:** `java.net.URLDecoder` uses `application/x-www-form-urlencoded` semantics and converts `+` into a space. Never use it casually to decode generic URI queries when `QUERY-V1` requires literal `+` to be rejected and spaces to use `%20`. Likewise, `URI.getRawQuery()` does not prove you are seeing the original raw request **if a gateway or framework altered it earlier**.

## 9. Integrating the Canonical Query into HMAC Request Authentication

Suppose an API uses `REJECT_DUPLICATES` and a client sends:

```http
POST /v1/payments?orderId=42&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: 0d3792b31f624c59a5e7f8dba6c95102
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"amount":100000}
```

**Illustrative convention** `HMAC-SHA256/v1`:

```text
canonicalQuery =
    QUERY-V1(rawQuery, REJECT_DUPLICATES)
    = "currency=VND&orderId=42"

bodyHash = lowercaseHex(SHA256(rawBodyBytes))

canonicalRequest =
    METHOD + "\n"
    + CANONICAL_AUTHORITY + "\n"
    + CANONICAL_PATH + "\n"
    + canonicalQuery + "\n"
    + CANONICAL_SIGNED_HEADERS + "\n"
    + SIGNED_HEADER_NAMES + "\n"
    + bodyHash

bytesToSign = UTF8("HMAC-SHA256/v1\n" + canonicalRequest)
signatureTag = HMAC-SHA256(sharedSecretBytes, bytesToSign)
```

The canonical query line inside the signing input is:

```text
currency=VND&orderId=42
```

If an attacker appends `&currency=USD`, `QUERY-V1` catches the repeated `currency` and **rejects before invoking HMAC**; there is no scenario where the verifier signs one value while the backend executes another.

If `PRESERVE_ORDER` is used on a list-query endpoint, raw `tag=blue&tag=red` must be kept intact in the canonical request. Reordering it to `tag=red&tag=blue` alters the signing bytes and tag even if the client holds the same secret.

### Java: Placing the Canonical Query into the Signing Input

```java
// HTTP adapter must extract raw query from a trusted request target.
String rawQuery = "orderId=42&currency=VND";

HmacQueryParametersV1.CanonicalQuery query =
        HmacQueryParametersV1.canonicalize(
                rawQuery,
                HmacQueryParametersV1.Policy.REJECT_DUPLICATES);

String canonicalQuery = query.encoded(); // currency=VND&orderId=42

// Remaining parts are produced by their respective canonicalizers per contract:
// method, authority, canonicalPath, signedHeaders, bodyHash.
// Never include the output signature header in the signing input.
String canonicalRequest = String.join("\n",
        "POST",
        "api.example.test",
        "/v1/payments",
        canonicalQuery,
        signedHeaders,
        signedHeaderNames,
        bodySha256Hex);

String signingInput = "HMAC-SHA256/v1\n" + canonicalRequest;
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] tag = mac.doFinal(
        signingInput.getBytes(StandardCharsets.UTF_8));
```

The variables `signedHeaders`, `signedHeaderNames`, `bodySha256Hex`, and `secretBytes` are provided by earlier validated application stages. This snippet shows only **how to embed the canonical query in the signing input**, not a complete HTTP verifier.

HMAC-SHA256 produces a 32-byte tag. It can be transported unpadded Base64URL in a header; the server must decode strictly, check length, and compare tag bytes using `MessageDigest.isEqual(expected, received)`. **Never transmit the shared secret over HTTP.**

### The Signing Contract Must Cover More Than the Query

If only the query is signed **without signing method, path, or body**, an attacker can alter those fields and the tag will still be accepted. For a payment operation, evaluate at least:

- Method (e.g., exact `POST`).
- Authority/host if used to route tenant or service.
- Canonical path/endpoint and canonical query.
- Influential signed headers, e.g., `content-type`, `x-key-id`, `x-timestamp`, `x-nonce`.
- SHA-256 of **raw body bytes** (subsequently covered by HMAC), or the body under an explicit signing rule.
- Signing contract version to prevent confusion/downgrades.

**HMAC verifies signed content, not access rights.** After the signature verifies, the server identifies the principal from the credential registry and must authorize the actual resource and action.

## 10. Proxies and Gateways: Avoiding Query Parser Differentials

A request may pass through multiple hops:

```mermaid
sequenceDiagram
    participant C as HMAC-signing client
    participant G as API gateway
    participant V as HMAC verifier
    participant A as Application / router
    C->>G: /v1/payments?orderId=42&currency=VND + tag
    G->>V: Request target via proxy
    V->>V: Parse raw query into pair list
    V->>V: Apply duplicate policy, canonicalize
    V->>V: Rebuild signing input, verify HMAC
    V->>A: Principal + validated query
    A->>A: Authorization and business logic on same query semantics
```

### Intermediate Hop Changes and Consequences

| Gateway/proxy behavior | Impact on repeated parameters | Testing/remediation needed |
| --- | --- | --- |
| Preserves raw query | Verifier gets full opportunity to detect duplicates. | Clearly specify the byte stream and corresponding parser. |
| Parses query into single-value map | Can lose every repetition except one value. | Never use a lossy map as signing input. |
| Re-sorts query params | Alters ordering, potentially breaking `PRESERVE_ORDER` contracts. | Disable rewrite, or verify prior to rewrite / specify contract clearly. |
| Decodes/re-encodes `%HH` | Can alter `%2B`, `+`, `%20`, or alias names. | Apply identical canonical encoding and test real URIs through the gateway. |
| Normalizes `;` as a separator | Can generate extra pairs compared to the client. | Strict contract rejects or strictly governs the specific parser. |
| Merges/drops duplicates | Can turn an ambiguous request into a single-key request. | Reject early before duplicate data is lost. |
| Rewrites path/host | Alters other signed fields even when query is kept. | Standardize verification point and trusted request-target source. |
| Adds client-supplied `X-Original-URI` | Can forge a fake "raw query" if the backend trusts that header. | Gateway strips client header and writes trusted values only over a protected internal channel. |
| HTTP/1.1 to HTTP/2 | `:path` may hold path+query differently than a request-line. | Extract query per contract without relying on arbitrary serialization. |

**Notable vulnerability:** If the gateway verifies the HMAC, yet the backend receives the raw query and **re-parses it with different semantics**, the gateway may accept one meaning while the backend executes another. The verifier's output should be **the validated parameter structure bound to the principal**, or the entire internal path must apply the same verified parser/contract.

### Verify at Gateway Before or After Rewrites?

- **Verify at the gateway:** can check duplicates/encoding before the proxy mutates data. The gateway must strip caller-supplied identity headers, emit a trusted principal, and block direct backend bypass.
- **Verify at the service:** safe only when the service receives the exact raw query or a **trusted** canonical/logical query that the backend interprets identically. Never use `X-Forwarded-*`/`X-Original-URI` uncontrolled by the gateway.

Never "fix" mismatches by **dropping the query from the signing input** when the query determines the resource, tenant, permissions, or business outcome.

## 11. Replay, Key Rotation, and Authorization Must Remain Separate

Canonicalization only guarantees **identical signed byte strings for queries treated as equivalent by the contract**. It does not prevent replays or replace credential policies.

### 11.1. Replay Protection

An attacker can copy an entire request with a valid canonical query and HMAC tag. The verifier will still compute a matching HMAC. To prevent replays:

1. The client includes a **timestamp** and a **single-use random nonce**, both **signed**.
2. The server verifies the timestamp lies within the freshness window, e.g., `abs(now - timestamp) <= 300` seconds.
3. The server builds the canonical request from the received request and **verifies the HMAC**.
4. Only after the tag is valid does it **atomically claim `(keyId, nonce)`** in a store shared across instances.
5. Reject used nonces. The nonce TTL must cover the full period the timestamp stays valid; a symmetric ±300-second window may require retaining nonces for nearly 600 seconds from earliest receipt.
6. When the replay store fails on sensitive endpoints, **fail closed** per policy.

An `Idempotency-Key` for POST requests prevents **duplicate business side effects** during legitimate retries with fresh nonces; it does not replace nonce/replay controls.

### 11.2. Key Rotation

A key ID like `merchant-42-k2` is a **credential identifier for secret lookup**, not proof of authentication. During rotation:

- The server resolves the exact `keyId → secretRef, principal, state, expiration` from a trusted registry.
- Old credentials in `REVOKED`/`EXPIRED` state must be rejected even if an HMAC under the old key still matches.
- Clients sign new requests with the new key's secret; never iterate through all secrets to see which tag matches.
- Java's `Mac.reset()` **does not change the key**; when switching credentials, call `Mac.init(newKey)` or use a fresh `Mac` instance.
- Query contract `QUERY-V1` and signature version `v1` can remain unchanged when rotating only credentials.

### 11.3. Authorization

Once the HMAC verifies, the verifier establishes the principal from the verified credential. Suppose client A signs a valid request carrying `tenantId=B`:

```text
POST /v1/orders?tenantId=B
Authenticated principal: tenant-A
```

Even though `tenantId=B` is covered in the canonical query, that **grants no permission** for A to access B's resources. Authorization must check the principal, actual tenant/resource, and action. In particular, the authorization layer must use **the exact verified query values**—never re-parse and accept a duplicate skipped by the verifier.

## 12. Repeated-Parameter Test Suite for HMAC Requests

Maintain both direct verifier tests and tests through the real gateway/load balancer in an authorized environment. Hold a valid HMAC request fixed, then mutate **one factor** at a time to isolate failures.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | `?currency=VND&orderId=42` (`REJECT_DUPLICATES`). | Canonicalizes to `currency=VND&orderId=42`; signature valid if all other fields match. |
| 2 | `?orderId=42&currency=VND` (`REJECT_DUPLICATES`). | Same canonical as case 1 if backend treats the two keys' order as irrelevant. |
| 3 | `?orderId=42&orderId=99`. | Reject duplicate; do not pick first or last. |
| 4 | `?orderId=42&orderId=42`. | Still reject duplicate even when both values match. |
| 5 | `?role=user&%72ole=admin`. | Reject noncanonical name alias; never overlook logical duplicate. |
| 6 | `?tag=java&tag=security` (`PRESERVE_ORDER`). | Keep both pairs and exact order. |
| 7 | Reorder `tag=security&tag=java`, keeping old HMAC tag. | HMAC mismatch when order is part of what is signed. |
| 8 | `?tag=java&tag=java`. | Keep **both occurrences** if duplicate policy allows; do not use a `Set`. |
| 9 | `?flag` vs. `?flag=`. | `flag` rejected per contract; `flag=` valid if endpoint allows empty values. |
| 10 | `?x=1&&y=2` or `?x=1&`. | Reject empty pairs. |
| 11 | `?=v` or `?x=a=b`. | Reject syntax outside `QUERY-V1` grammar. |
| 12 | `?note=a%26b`. | Single pair with value `a&b`; do not split into a new pair after decode. |
| 13 | `?note=a%3Db`. | Single pair with value `a=b`; do not create a new key. |
| 14 | `?q=a+b` and `?q=a%20b`. | Raw `+` rejected; encoded space `%20` allowed. |
| 15 | `?q=a%2Bb` and `?q=a%2bb`. | Only uppercase hex accepted per contract. |
| 16 | `?q=%61` vs. `?q=a`. | `%61` rejected because encoded unreserved is noncanonical. |
| 17 | `?q=%C0%AF` or `?q=%FF`. | Reject malformed/overlong UTF-8. |
| 18 | `?q=%0Aadmin`. | Reject control character; never pass LF into parser/logs. |
| 19 | `?q=%2526admin%3Dtrue`. | Reject literal percent after decode under strict contract. |
| 20 | `?q=caf%C3%A9` vs. `?q=cafe%CC%81`. | Only NFC data allowed; never silently merge two Unicode representations. |
| 21 | `?x=1;y=2` or `?x=1%3By%3D2`. | Reject semicolon per contract; never switch separators via legacy parser. |
| 22 | Query exceeds length/pair bounds. | Reject 4xx; never hash/parse unbounded oversized input. |
| 23 | Gateway turns query into map and drops duplicates. | Must not be silently accepted; fix ingress/config or verify pre-transform. |
| 24 | Proxy re-sorts `tag=a&tag=b`. | `PRESERVE_ORDER` contract detects alteration; do not ignore. |
| 25 | Change method, path, or body while keeping canonical query and signature. | HMAC mismatch if those fields are signed. |
| 26 | Change timestamp or nonce while keeping signature. | HMAC mismatch because metadata is signed. |
| 27 | Replay exact request and nonce. | Atomic nonce store rejects replay despite valid HMAC. |
| 28 | Key ID of A with tag computed using B's secret. | Authentication fails; never assign principal A. |
| 29 | Use key revoked after rotation. | Reject even though mathematical signature matches old key. |
| 30 | Client A validly signs `?tenantId=B`. | Authentication may succeed; authorization must deny if A lacks permission. |

### Production Readiness Checklist

- **API contract:** can a query key repeat? If yes, do **order and multiplicity** matter?
- **Signing input:** is the raw query with **all pairs intact** available before a framework/gateway converts it to a map?
- **Encoding:** explicitly define percent-encoding, UTF-8, `+`, `=`, empty values, NFC, and parser policy.
- **Canonicalization:** identical reject/ordered/multiset policy across client, gateway, verifier, and backend; no accidental deduplication.
- **Invariant:** the verified request and the executed request must share **identical query semantics**.
- **HMAC:** the query is part of the signing input alongside method, URI, signed headers, body digest, version, and appropriate metadata.
- **Replay:** timestamp/nonce are signed; nonces are claimed atomically with a sufficient TTL.
- **Credentials:** select the right secret by key ID; support revocation/rotation.
- **Authorization:** check permissions by principal and the exact verified resource, not merely "HMAC tag matched."

## 13. Self-Check Questions

**Question 1.** Is the query `?role=user&role=admin` one parameter or two parameters?

*Answer:* Under the `name=value` convention separated by `&`, it is **two pairs** sharing the name `role`. The API must specify whether repetition is permitted, order-preserved, or rejected; never assume first/last value.

**Question 2.** Why can using `Map<String, String>` before HMAC verification be dangerous?

*Answer:* Because a single-value map cannot retain every occurrence of a key. If the verifier signs one value while the backend executes another, HMAC fails to protect the actual request.

**Question 3.** In a payment API allowing only one `amount`, what should be done with `?amount=100&amount=900`?

*Answer:* **Reject repeated parameters** rather than picking one value to sign. Duplicates must be detected after parameter-name canonicalization rules.

**Question 4.** If the order of `tag=java&tag=security` is meaningful, can we sort by value to keep it tidy?

*Answer:* No. You must preserve order when constructing the canonical query and during business execution; sorting can make two semantically different requests share the same signing input.

**Question 5.** If an API treats `tag` as an order-independent multiset, can the second `tag=a` in `tag=a&tag=a` be dropped?

*Answer:* No, if **multiset** semantics were chosen. A multiset preserves occurrence counts; dropping duplicates turns it into a set and alters the signed content.

**Question 6.** Why must `role` and `%72ole` be processed before duplicate checking?

*Answer:* Because `%72` represents byte `r`. After percent-decoding, both can have the same logical name. A strict contract may also reject `%72` since unreserved characters need not be encoded.

**Question 7.** Why must the raw query be split before percent-decoding `%26`?

*Answer:* Because `%26` is an `&` **inside a component**. Decoding the whole string before splitting can create a new separator and corrupt the query parameter list.

**Question 8.** The server signs queries under `PRESERVE_ORDER`, but the gateway re-sorts parameters. How should this be fixed?

*Answer:* Preserve the raw query/order through the gateway or verify at a point holding trustworthy original data; do not drop the query from signing input or switch to sorting if the backend is order-sensitive.

**Question 9.** Does a valid canonical query and HMAC automatically prevent replay?

*Answer:* No. Signed timestamp and nonce, freshness checks, and an atomic nonce store are required; POST idempotency is a separate business responsibility.

**Question 10.** If client A has a valid HMAC on `?tenantId=B`, does A have permission to access tenant B?

*Answer:* Not by default. HMAC only authenticates that the client can use the secret and signed the request; **authorization** must check permissions on the actual tenant/resource per server policy.

---

## References

- [RFC 3986 – Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI query component, percent-encoding, and unreserved/reserved characters.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request target, HTTP methods, and representation boundaries.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard rules for covered components and signature base when implementing HTTP Message Signatures instead of custom HMAC.
- [Oracle Java SE 17 – `java.net.URI`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URI.html): `getRawQuery` and URI components.
- [Oracle Java SE 17 – `java.net.URLDecoder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLDecoder.html): how form-urlencoding differs from generic URI decoding.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC tags over signing input bytes.

**Key takeaway:** Repeated parameters are a **semantics and trust-boundary issue**, not just a query-sorting exercise. Before HMAC signing, preserve all `name=value` pairs, explicitly choose **reject duplicates / preserve order / sort multiset**, apply percent-encoding and UTF-8 consistently, and ensure the verifier and backend understand **the exact same request**. The signature must also bind method, URI, signed headers/body, timestamp/nonce, and credentials; key rotation, gateway/proxy testing, and **authorization** remain separate responsibilities.
