# Canonical representation before signing

In token security, **a digital signature applies to a deterministic sequence of bytes**, not directly to the "meaning" of a JSON object. Two JSON texts can represent the exact same data while differing in property order, whitespace, or character representation. When fed to a signing function, they usually produce **different signing messages**. Therefore, issuer and verifier must agree on **the exact bytes that are signed and verified**.

**Canonical representation** is a way of defining rules to turn data into a single, deterministic representation for signing, hashing, comparing, or transmitting across multiple programming languages. However, there is a decisive distinction in JWT security: **JWS/JWT already defines its signing input in terms of the bytes carried inside the token; the JWS specification does not require JSON to be canonicalized**. Canonical JSON is an additional mechanism used when systems genuinely require JSON documents with identical content to yield identical bytes.

This lesson belongs to the **Token format** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Across the module overall, learners must understand the lifecycle and trust model of JWTs, opaque tokens, access/refresh tokens, and authentication/authorization in OAuth 2.0/OIDC—while properly validating claims, scopes, audiences, storage, revocation, and preventing stolen-token reuse or replay. Here we dive into **the boundary from structured data to signed message**.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish a **semantic JSON object**, a **serialized JSON string**, **UTF-8 bytes**, **base64url**, and **JWS signing input**.
2. Explain why reordering keys or changing whitespace alters signatures even when applications parse identical claims.
3. State the JWS Compact Serialization rule accurately: sign the **original base64url segments** of protected header and payload separated by a dot; **do not re-canonicalize JWTs during verification**.
4. Know when canonical JSON is needed, and describe the key constraints of **JSON Canonicalization Scheme (JCS, RFC 8785)**.
5. Identify pitfalls involving Unicode, numeric types, duplicate keys, timestamps, encoding, and cross-library/language discrepancies.
6. Design token issuance pipelines and Java interoperability tests against other clients/resource servers.
7. Separate format/signature errors from authorization failures at the issuer, audience, scope, and resource levels.

## 2. Why can "the same JSON" produce different bytes?

Consider two payloads representing the same two fields, with properties appearing in opposite order:

```json
{"sub":"user-42","aud":"orders-api"}
```

```json
{"aud":"orders-api","sub":"user-42"}
```

Once parsed into a typical key-value structure, an application may consider both payloads equivalent in content. Yet **their UTF-8 byte arrays differ** because the positions of `"sub"` and `"aud"` differ. A signature generated for the first string is not a signature for the second.

Whitespace also changes bytes:

```json
{"sub":"user-42","aud":"orders-api"}
```

```json
{
  "sub": "user-42",
  "aud": "orders-api"
}
```

Additional differences:

| Difference | Can two representations yield the same parsed value? | Can pre-signing bytes differ? |
| --- | --- | --- |
| JSON property order | Yes, for objects without duplicate keys | Yes |
| Whitespace, newlines, indentation | Yes | Yes |
| Strings `"A"` and `"\u0041"` | Yes, after JSON unescaping | Yes |
| Strings `"é"` and `"\u00e9"` | Yes, when representing the same code point | Yes |
| Numbers `1` and `1.0` | May be treated as numerically equivalent, depending on layer | Yes |
| Separators, non-UTF-8 encoding | May be interpreted differently or rejected | Yes |
| Duplicate keys, e.g., `{"role":"user","role":"admin"}` | **No single safe meaning across parsers** | Yes |

For tokens, separating **bytes** from **meaning** has two consequences:

- The signer must define the exact byte sequence passed into the signature algorithm.
- The verifier must check **the exact message defined by the signature format**, and only then trust claims and enforce policy.

**Canonicalization is not a cryptographic algorithm.** It only dictates how data is represented. Authenticity and integrity must still come from standardized signing/MAC mechanisms, protected keys, and proper verification workflows.

## 3. Distinguishing four data layers

A typical processing chain:

```mermaid
flowchart TD
    A[Internal claims object] --> B[Serialize JSON per chosen rules]
    B --> C[UTF-8 bytes of JSON]
    C --> D[Unpadded Base64URL]
    H[Protected header JSON] --> I[UTF-8 bytes of header]
    I --> J[Unpadded Base64URL]
    D --> K[Join header.payload into signing input]
    J --> K
    K --> L[Sign with valid algorithm and key]
    L --> M[JWS Compact: header.payload.signature]
```

Specifically:

1. **Internal object**: map, record, DTO, or claims model. Programming languages may not specify wire bytes at this stage.
2. **JSON serialization**: chooses field order, escaping, numbers, whitespace, and concrete formatting rules to build a JSON string.
3. **UTF-8**: converts the JSON string into bytes. In JWT/JWS, the protected header follows JOSE rules rather than arbitrary encodings.
4. **Base64url and signing**: signs a message strictly defined by JWS, then joins segments into a compact token.

If a system signs a JSON object outside JOSE, a canonicalization convention must be added to the **protocol contract**. When using standard JWS/JWT libraries, **let the library construct signing input per JWS**.

## 4. Core rule: JWS does not require canonical JSON

### 4.1. Signing input of JWS Compact Serialization

For standard compact JWS with a base64url-encoded payload (which is how JWT works), the JWS Signing Input is:

```text
ASCII(
    BASE64URL(UTF8(JWS Protected Header))
    + "."
    + BASE64URL(JWS Payload bytes)
)
```

In typical signed JWTs, the payload is the UTF-8 bytes of the JSON claims. The three compact parts are:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

**The JWS verifier takes the first two segments of the token verbatim as received** (subject to format checks), joins them with a dot, and verifies the signature over that signing input. Never parse the payload into a map and re-serialize it with another JSON library to verify the signature.

Hypothetical example:

```text
Issuer signs UTF-8 of JSON A:
    {"sub":"user-42","aud":"orders-api"}

API parses into a map and serializes JSON B:
    {"aud":"orders-api","sub":"user-42"}

JSON A and B have equivalent meaning but different bytes.
If the API checks the signature against JSON B => mismatch with original JWS Signing Input.
```

In reality, the API never needs to reconstruct any JSON. It must **preserve the received compact segments**, verify directly via a JOSE library, and interpret the payload only after verification succeeds.

### 4.2. Issuers may serialize JSON in many ways

JWS permits headers and payloads to use different valid JSON serializations, provided the signature covers the exact issued bytes. For example:

- Issuer A emits compact JSON with keys ordered `iss`, `sub`, `aud`.
- Issuer B emits JSON with whitespace or different key order.
- Both can produce **valid JWS tokens**, provided signatures are correct and the recipient trusts the issuer.

Claiming "JWT mandates alphabetical JSON key canonicalization before signing" is **incorrect for JWS/JWT in general**. An application may enforce deterministic serialization as an **internal issuance convention**, yet must not impose non-profile requirements on incoming JWTs or alter signing inputs during verification.

### 4.3. Where is canonical representation actually used?

It is valuable when the requirement is for **multiple parties to generate the identical signed message from the same abstract data**. For example:

- Two services in different languages co-sign a "JSON document" under a custom protocol.
- Computing a stable digest of a JSON object after persistence/reloading.
- Comparing signatures over a data structure constructed in heterogeneous environments.
- A standardized protocol **explicitly mandates** a specific canonical form.

**Do not inject a canonical JSON step into existing JWT verification.** Keep application canonicalization rules separate from standardized JWS algorithms.

> Advanced note: JWS includes an **unencoded payload** option under RFC 7797. It changes how signing input is built for certain general JWS use cases, yet is not used by standard JWT compact access tokens. If a protocol uses this option, follow the exact profile rather than modifying the JWT formula above.

## 5. JSON Canonicalization Scheme (JCS — RFC 8785)

When canonical JSON is **genuinely needed** in a JSON-structured protocol, **JCS (RFC 8785)** is an established standard choice. JCS specifies how to convert valid JSON data into **a deterministic UTF-8 byte sequence**, grounded in ECMAScript serialization rules and strict property ordering.

### 5.1. Key rules of JCS to remember

1. **Input obeys I-JSON constraints**: avoid duplicate property names, invalid Unicode sequences, and numeric values that cannot be preserved accurately by the processing model.
2. **No superfluous whitespace** between JSON tokens.
3. **Object properties are sorted recursively** by comparing property names as **UTF-16 code units**, not arbitrarily by locale, ASCII, or UTF-8 bytes.
4. **Strings are serialized consistently** per JCS/ECMAScript escaping rules. **JCS does not perform Unicode normalization** such as NFC/NFD.
5. **Numbers serialize per ECMAScript number formatting (IEEE 754 double)**. Values like `NaN` and `Infinity` are invalid JSON numbers; integers exceeding the safe integer range or requiring exact precision need a separate data design, typically strings.
6. **Array element order is preserved**. Arbitrarily sorting arrays alters semantics.
7. **The final output is encoded as UTF-8 bytes** for hashing or signing per the designated protocol.

Example:

```json
{
  "z": 10,
  "name": "Linh",
  "a": { "two": 2, "one": 1 }
}
```

Corresponding JCS canonical representation:

```json
{"a":{"one":1,"two":2},"name":"Linh","z":10}
```

Here JCS sorts keys in both the outer object and nested objects while stripping unnecessary whitespace.

**Practical warning:** calling a key-sorting helper plus `JSON.stringify` or flipping a single Jackson sorting flag **is insufficient to claim JCS compliance**. Subtle rules for numbers, escapes, Unicode, nested structures, and UTF-16 ordering must match the spec. Use a vetted canonicalization library and official RFC test vectors.

### 5.2. Unicode: visually identical may still differ in bytes

For example, the letter `é` can be represented as:

- One precomposed code point: `U+00E9`.
- Two code points: `U+0065` (`e`) + `U+0301` (combining acute accent).

Users see identical glyphs, yet they **do not share the same code point sequence**; JCS **does not** normalize them into one form. If a business domain treats them as equivalent, publish an explicit domain normalization rule and apply it **before** canonicalization where appropriate. Never silently normalize a signed claim and assume the signature still covers the altered data.

Specifically, JSON property names containing Unicode characters can sort differently under **UTF-16 code unit** comparison versus **UTF-8 byte** comparison. When multiple languages sign an object, use the exact JCS algorithm rather than default locale sorting.

### 5.3. Numbers: distinguish business semantics from JSON numbers

Consider these representations:

```text
1
1.0
1e0
```

They may be numerically equal, yet their text bytes differ. JCS specifies ECMAScript serialization to map representable numeric values onto a single deterministic form.

An integer like `9007199254740993` (exceeding IEEE 754 double's safe integer limit) **must not** round-trip through a `double` if exact precision matters. Transaction IDs, account numbers, high-precision monetary amounts, or large integers should usually be represented as **strings with explicit rules**, or via an exact-representation protocol agreed upon by both sides.

In JWT, `exp`, `iat`, and `nbf` are **NumericDate** values representing seconds since epoch. Agree on units and fractional-second policy if a profile specifies one; never accidentally pass milliseconds where seconds are expected. Canonicalization cannot repair wrong time units.

### 5.4. Duplicate JSON keys are a security issue, not merely formatting

The following payload is dangerous:

```json
{"role":"viewer","role":"admin"}
```

Different parsers may:

- Keep the first value.
- Keep the last value.
- Raise an error.

If the signer, gateway, and API interpret it differently, an object gets "approved" under conflicting assumptions. In secure token contracts, **reject JSON containing duplicate keys** and test both headers and payloads. RFC 7519 requires claim names to be unique while permitting certain parser behaviors for duplicate claims; the safest, least-surprising system policy is **reject**.

When using JCS, input containing duplicate property names violates validity preconditions; never resolve duplicates by arbitrarily picking one value.

## 6. Choosing the right signing mechanism for the context

| Scenario | Signing input must follow | Is canonical JSON used? |
| --- | --- | --- |
| **JWT access token as JWS** | JWS rules: encoded protected header and payload segments joined by a dot | **Not required**; issuer may pick a stable serializer |
| **OIDC ID token as JWS** | JWS rules and OIDC verification profile | **Not required** |
| **JWT encrypted with JWE** | JWE encryption, AAD, and integrity rules | Do not self-canonicalize in place of JWE processing |
| **Custom signed JSON message** | Protocol-agreed signing input rules | **Should be explicitly defined**, e.g., using JCS |
| **HTTP message signature** | Signature base per HTTP Message Signatures standard if used | Follow that protocol's spec; do not assume JCS across HTTP |
| **Lookup-based opaque token** | No client-verifiable JSON/JWS payload | Canonical JSON is normally irrelevant at the resource server |

**Never transfer one protocol's verification procedure onto another.** In particular, never parse a JWT and convert it to JCS to "verify more strictly": doing so changes the signed target away from the original JWS.

## 7. Proper JWT issuance pipeline

A secure pipeline in OAuth 2.0/OIDC:

1. **Authorization decision**: the authorization server (AS) authenticates/authorizes per valid grant and selects the right client, audience, and approved scopes.
2. **Build minimal claims**: `iss`, `sub`, `aud`, `iat`, `exp`, `jti`/`scope` as required by profile. Never copy passwords, password hashes, refresh tokens, or full user entities.
3. **Specify token profile**: JWT access token for which API, ID token for which OIDC client; set `typ`/claims per profile.
4. **Serialize with a trusted JOSE/JWT library**: the library builds the protected header, JSON payload, UTF-8 bytes, and Base64url segments per spec.
5. **Sign the signing input** using a key matching the configured algorithm. Private signing keys stay strictly within the issuing authority.
6. **Issue over TLS** to the intended client, logging metadata for audit without logging raw tokens.
7. **Resource server verifies the raw JWS** before consuming claims for authorization.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Request token per OAuth 2.0/OIDC
    AS->>AS: Authenticate, scope audience/scopes
    AS->>AS: Serialize claims and protected header
    AS->>AS: Construct JWS signing input and sign
    AS-->>C: Compact JWT access token
    C->>API: Authorization: Bearer <JWT>
    API->>API: Verify exact signing input, signature, claims
    API->>API: Check scope, owner, and tenant
    API-->>C: Response per actual permissions
```

Never hand-roll signing inputs or signature algorithms in production when standard JOSE libraries exist. If a workflow requires **canonical business input** before wrapping into a JWT, document its purpose separately and keep it distinct from the JWS step.

### 7.1. Java example using a JWT library

The example below uses **Nimbus JOSE + JWT** to issue a compact JWS. Variables like `privateKey` and `keyId` come from a controlled key store. This illustrates the issuing component; production systems must choose appropriate algorithms/keys, profile settings, lifetimes, and key lifecycles.

```java
// Illustration: privateKey is a securely managed RSAPrivateKey.
JWTClaimsSet claims = new JWTClaimsSet.Builder()
    .issuer("https://auth.example.test")
    .subject("user-42")
    .audience("orders-api")
    .issueTime(new Date())
    .expirationTime(Date.from(Instant.now().plusSeconds(600)))
    .claim("scope", "orders:read")
    .jwtID(UUID.randomUUID().toString())
    .build();

JWSHeader header = new JWSHeader.Builder(JWSAlgorithm.RS256)
    .type(new JOSEObjectType("at+jwt"))
    .keyID(keyId)
    .build();

SignedJWT jwt = new SignedJWT(header, claims);
jwt.sign(new RSASSASigner(privateKey));
String compact = jwt.serialize();
```

Here the library performs serialization and computes the JWS signing input. **Never** do the following after signing:

```text
1. Decode token
2. Parse JSON into a map
3. Sort keys or pretty-print payload
4. Re-encode payload while keeping old signature
   => Signature no longer matches the modified bytes.
```

Each issuance can contain fresh `iat`, `exp`, or `jti` values; thus even with canonical JSON, full tokens **need not be identical across issuances**. Moreover, some signature algorithms introduce randomness during signing, so identical signature strings must never be used as a test of canonicalization.

### 7.2. Java demonstration of byte differences without custom signing

The Java snippet below uses SHA-256 digests **solely to observe byte differences**; digests **never substitute for digital signatures** or MACs:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;

class SerializationDemo {
    static String sha256Hex(String text) throws Exception {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes)
        );
    }

    public static void main(String[] args) throws Exception {
        String a = "{\"sub\":\"user-42\",\"aud\":\"orders-api\"}";
        String b = "{\"aud\":\"orders-api\",\"sub\":\"user-42\"}";

        byte[] aBytes = a.getBytes(StandardCharsets.UTF_8);
        byte[] bBytes = b.getBytes(StandardCharsets.UTF_8);

        System.out.println(Arrays.equals(aBytes, bBytes)); // false
        System.out.println(sha256Hex(a));
        System.out.println(sha256Hex(b)); // Differs from digest of a
    }
}
```

The goal is proving **the bytes are not identical**. Both JSON strings parse to the same logical object, yet that never makes their JWS signing inputs equivalent.

## 8. Verifying JWTs: do not re-canonicalize before verification

An API protecting resources should proceed in this order:

1. Receive token from allowed locations, typically `Authorization: Bearer ...`, bounding size and never logging raw tokens.
2. Use a JWT/JWS verifier configured with **trusted issuer and JWKS** plus an allowlist of permitted signing algorithms.
3. Verify the signature against the signing input from **the exact received compact token**; never parse/sort/re-serialize the payload.
4. After signature verification, check `iss`, `aud`, `exp`, `nbf`, token type, `client_id`/`azp`, and mandatory profile claims where applicable.
5. Verify granted `scope` covers the action, then verify actual permissions against resource ID/owner/tenant in the authoritative data source.
6. Check revocation/session state if required by the architecture; reject tokens lacking permissions or whose validity cannot be established per policy.

#### Why must the header still be read before verification?

The library may need to read `alg` or `kid` to know how to verify the signature. Those values are **untrusted** at parse time, so they may only operate within configured bounds:

- `alg` must belong to the valid algorithm allowlist for the issuer/profile; never let the token select `none` or swap symmetric/asymmetric algorithms.
- `kid` only selects **a key within the trusted JWKS/key set**; never allow `jku` or `x5u` to point to arbitrary servers.
- The parser should **reject duplicate header parameters** and duplicate claim names under strict policy to prevent parser differentials.

Canonicalization cannot replace any of these verification layers.

### 8.1. Resource server pseudocode

```text
handleApiRequest(request):
    raw = extractAccessToken(request.Authorization)
    if raw is missing:
        return 401

    # Verifier library processes exact compact JWS signing input.
    result = trustedVerifier.verifyCompactJws(
        rawToken = raw,
        issuer = configuredIssuer,
        jwks = configuredTrustedJwks,
        algorithms = approvedAlgorithms,
        tokenProfile = expectedAccessTokenProfile
    )
    if result invalid:
        return 401

    claims = result.verifiedClaims
    require claims.aud includes configuredResourceServerAudience
    require claims.exp and claims.nbf valid by bounded clock policy

    if !hasApprovedScope(claims, request.operation):
        return 403
    if !resourcePolicyAllows(claims, request.resourceId):
        return 403

    return performAuthorizedOperation()
```

This illustrates control flow, not a hand-written verify function. For opaque access tokens, the API uses trusted introspection/lookup rather than expecting a JSON/JWS string to canonicalize.

## 9. Canonical JSON in custom protocols: how to get it right?

If a business requirement genuinely calls for signing a JSON document outside JWS/JWT, both issuer and recipient must agree **before implementation**:

| Contract element | What must be specified |
| --- | --- |
| **Signed object** | Exact fields, data types, and whether metadata/version is included |
| **Schema and numeric types** | Distinguish integers, decimals, strings, booleans; never round monetary amounts or IDs |
| **Canonicalization** | Standard name and version, e.g., RFC 8785 JCS |
| **Encoding** | UTF-8; no BOM; handling rules for invalid JSON/Unicode |
| **Signature input** | Sign canonical bytes directly or prepend context/domain separation |
| **Algorithm and key management** | Approved algorithms, keys, key ID, lifetime/rotation |
| **Verifier** | Verify canonical input and signature per exact contract before trusting data |
| **Replay protection** | Message ID/nonce/timestamp and stateful tracking when required |
| **Authorization** | Authority to use the document once signature validates |

Hypothetical custom protocol declaration:

```text
canonicalBytes = UTF8(JCS(document))
signature = approvedSigner.sign(canonicalBytes)
transmit(document, signature, algorithmId, keyId)
```

The verifier must parse strictly, validate schema, derive canonical bytes under **the exact same standard**, verify the signature using a trusted key, and check metadata/replay/policy. If the protocol binds signatures to a specific document kind, include **domain separation** or a signed purpose/version field to stop valid signatures from being replayed across different business contexts.

**Never apply this formula as a replacement for JWS verification**. With JWT, JWS Compact defines its own signing input, so verifiers must verify the exact bytes transmitted per JOSE.

### 9.1. Example: "simply sorting keys" is not RFC 8785

In Java, serializer flags such as:

```java
ObjectMapper mapper = new ObjectMapper()
    .configure(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY, true)
    .configure(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS, true);
```

can yield stable serialization **within a specific configuration scope**, yet **must not be assumed to implement JCS**. Key sorting alone does not resolve Unicode, number formatting, escaping, or nested serialization rules under RFC 8785. If a protocol requires JCS, use a compliant implementation and test against official vectors.

### 9.2. Boundary between canonicalization and business data

For instance, `scope` in OAuth 2.0 is normally a space-delimited list of scope tokens represented as a string. **Never arbitrarily sort the scope string** or change letter case just for canonical JSON. JCS governs **JSON formatting**, not business equivalence of string contents.

Similarly:

- `aud` may be a string or list per profile rules; never coerce types or reorder arrays without a contract.
- `iss` and `sub` are identifiers requiring exact matching rules; canonical JSON does not prove a trusted issuer.
- `exp`, `iat`, `nbf` require accurate timestamp interpretation; canonical JSON does not extend token lifetime.
- Array element order can carry meaning, so never sort arrays unless the schema explicitly specifies it.

## 10. Common implementation pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Signing compact payload then pretty-printing JSON afterward | Token carries bytes differing from signing input → bad signature | Never alter JWS segments after signing |
| Verifying by parsing JSON and re-serializing | Valid tokens get rejected; violates JWS contract | Pass original compact token to JOSE library |
| Assuming JWT must sort keys alphabetically | Rejects valid JWS tokens from other issuers | Separate issuer serializer choices from JWS requirements |
| Two services use different JSON serializers for custom signed JSON | Incompatible signatures | Define shared canonicalization (e.g., JCS) and test vectors |
| Sorting keys by locale or UTF-8 instead of JCS UTF-16 | Wrong canonical output on Unicode characters | Use a standard RFC 8785 library |
| Silently normalizing Unicode after signing | Token bytes and meaning may change | Define normalization policy before signing; never rewrite signed tokens |
| Passing large integers through double | Precision loss on IDs/amounts | Use schema-appropriate types/strings and standard canonicalization |
| Accepting duplicate claims/header fields | Parsers across tiers interpret differently | Reject duplicate-key inputs and test explicitly |
| Treating a valid signature as full authorization | Token may have wrong audience, missing scope, wrong owner | Verify issuer/audience/type/lifetime and resource policy |
| Trusting `alg` or key URL from unverified header | Algorithm/key confusion | Algorithm allowlists and issuer-bound JWKS |
| Using canonical JSON to "hide" data | Claims remain exposed in JWS payloads | Never embed secrets; use standard encryption when confidentiality is needed |
| Valid token whose permissions were revoked | Stale claims remain usable | Short TTL, permission/revocation checks, or suitable denylist |

## 11. Testing bytes, signatures, and semantics

Each layer requires its own kind of test:

### 11.1. Serialization tests

| Test case | What to assert |
| --- | --- |
| Semantically equal JSON with reordered keys | Source bytes differ; JCS produces identical canonical bytes if both inputs are valid |
| JSON with differing whitespace or newlines | JCS strips non-essential formatting differences |
| JSON with nested objects | All nested objects sort per JCS |
| JSON with arrays | Array order is preserved |
| Escaped vs. literal Unicode for the same code point | JCS outputs consistent canonical form |
| Composed vs. decomposed Unicode | Not equated automatically if code points differ |
| Numbers `1`, `1.0`, `1e0` | If treated as the same JSON Number per JCS, output serialization matches |
| Integers beyond safe bounds | No precision loss; apply schema/string rules |
| Duplicate keys | Reject under strict rules |
| `NaN`, `Infinity`, invalid surrogates | Reject; never emit arbitrary canonical bytes |

### 11.2. JWT/JWS signing input tests

1. Issue a test token with a JOSE library; verify with the same library and a properly configured independent library.
2. Issue two JWTs carrying identical semantic claims with different JSON serializations; **both must pass if each carries a valid signature** and profile-compliant claims.
3. Flip one byte in the compact payload **while keeping the original signature**; verification must fail.
4. Re-issue a token with a modified payload signed using a valid test key; signature may verify, **yet** the API must still enforce issuer, audience, token type, and scope.
5. Submit tokens with disallowed `alg`, unknown `kid`, duplicate keys, wrong `iss`, wrong `aud`, expired `exp`, or an ID token instead of an access token; reject for the right reason.
6. Use `orders:read` scope to access another user's order; must be blocked by resource authorization even with a valid token.
7. Simulate revoked tokens and JWKS caching/key rotation to verify real enforcement bounds.

In particular, test #2 catches **verifiers that re-canonicalize JSON**. If two validly signed JWS tokens with equivalent semantics fail simply because of key order, check whether the verifier is mutating the signing input prior to verification.

### 11.3. Cross-language golden vectors

For custom-protocol canonical JSON, maintain a test vector suite containing:

- Verbatim input JSON.
- Expected canonical JSON (explicit UTF-8 bytes or hex/base64url).
- SHA-256 digest of canonical bytes as a **serialization** check, not a security signature.
- Test signature with deterministic test key, algorithm, and key ID if applicable.
- Verification results across Java, JavaScript, and other client languages.

Whenever changing serializers or library versions, rerun the vector suite. Never place production tokens or keys in public test vectors.

## 12. Real-world scenario: a bug appearing only across two languages

An authorization server written in Java issues JWTs. A resource server written in JavaScript intermittently reports "invalid signature". Developers discover this code in the JavaScript layer:

```text
decodedPayload = JSON.parse(base64urlDecode(token.payload))
normalizedPayload = JSON.stringify(decodedPayload)
verifySignature(base64urlEncode(normalizedPayload))
```

The bug here is **not** "Java signed JSON wrong", but that the JavaScript verifier replaced the original payload with a fresh serialization. Whenever property order, whitespace, or number formatting differs, the signed message changes.

**Proper fix:** pass **the original compact JWT** into a standard JWS verification library; verify the signature over the token's own signing input, and only then use verified claims. There is no need to force Java and JavaScript to share an identical JSON serializer just to verify JWS.

Conversely, if two services are co-signing **a custom non-JWS JSON document**, they must agree on signed bytes; in that case, **RFC 8785 JCS** and cross-language golden vectors may be warranted.

## 13. Relation to revocation, storage, and replay defense

Canonical representation addresses byte determinism only; it **does not** decide whether a token is authorized for use.

- **JWT access tokens** verify locally yet still require audience/scope/policy checks. For opaque access tokens, APIs typically introspect for state and metadata.
- **Refresh tokens** go to the token endpoint to mint new access tokens; never embed refresh tokens inside access/ID token payloads and never send them to business APIs.
- **OIDC ID tokens** are usually JWTs; the OIDC client itself verifies them for authentication results. Business APIs must not accept ID tokens as access tokens.
- **Revocation:** self-contained JWTs can remain accepted until `exp` without a denylist, session lookup, or equivalent control. Canonical JSON does not auto-refresh permissions.
- **Theft/replay:** for bearer tokens, anyone holding the token can replay it within its lifetime and scope. `jti` and canonicalization alone do not stop replay; consider sender-constrained tokens like DPoP/mTLS where suitable.
- **Storage:** use TLS, avoid putting tokens in URLs, avoid logging raw tokens, and protect tokens per BFF, web, mobile, or backend architecture. Signing/JCS does not encrypt payloads.

A system can have spotless signing inputs and still suffer broken authorization if it accepts wrong-audience tokens or exposes cross-tenant resources.

## 14. Hands-on exercises

### Exercise A — Bytes and semantics

Given three JSON snippets:

```json
{"sub":"u-7","aud":"inventory-api"}
```

```json
{ "aud": "inventory-api", "sub": "u-7" }
```

```json
{"aud":"inventory-api","sub":"u-8"}
```

Explain:

1. Which pair can be JSON-semantically equivalent?
2. Which pairs have different raw UTF-8 bytes?
3. If the first two JSONs are signed as **two separate JWS tokens**, should the API reject one solely because its serialization differs?
4. If using JCS for a **custom JSON signature**, will the canonical outputs of the first two JSONs match?

**Hint:** the first two JSONs share object semantics while differing in bytes; under JCS they yield identical canonical bytes. A JWS verifier must check **each token's exact signing input**, never assuming a single JSON serialization.

### Exercise B — Identify the pipeline bug

A system has this pipeline:

```text
1. AS creates JWT from JSON payload.
2. AS signs token and sends to client.
3. Gateway decodes JWT, sorts keys alphabetically, re-encodes.
4. Gateway forwards modified JWT with original signature to API.
5. API verifies signature and rejects.
```

Fix the flow so the gateway performs inspection/auditing **without modifying any segment** of the signed JWT. If the gateway must add internal context, pass it via a protected server-side channel rather than mutating the payload while keeping the old signature.

**Pass criteria:** gateway never re-serializes the JWT; API verifies the original token; gateway-added metadata has its own trust boundary and cannot be spoofed by clients.

### Exercise C — Design custom JSON signing

You must sign an approval record:

```json
{
  "documentId": "inv-9007199254740993",
  "amountMinorUnits": "12345678901234567890",
  "approved": true,
  "parties": ["A", "B"]
}
```

Define: schema, JCS rules, required fields, large-number handling, signed bytes, algorithm and key ID, message ID for replay protection, approval authorization, and cross-language test suite.

**Pass criteria:** large IDs and monetary amounts suffer no rounding; `parties` order is preserved; duplicate keys are rejected; keys are never chosen from unverified input.

### Exercise D — JWT type and permission confusion

A client sends a validly signed OIDC ID token to `orders-api`. The token has `sub` and an unexpired timestamp, yet `aud` is the client ID rather than `orders-api`. State the rejection steps and why canonicalization does not solve this issue.

**Pass criteria:** distinguish a valid signature from the right **token type and audience**; reject ID tokens as access tokens; continue enforcing scope and resource permissions once a valid access token is presented.

## 15. Checklist for developers and reviewers

- [ ] Identified the **signing protocol**: JWS/JWT, JWE, or custom JSON signature; never mix signing-input rules.
- [ ] For JWT/JWS, used a JOSE library to create and verify **the original compact token**; never decode/re-serialize before verification.
- [ ] If custom JSON signatures need canonicalization, specified an explicit standard such as **RFC 8785 JCS** and test vectors.
- [ ] Verified handling of duplicate keys, valid Unicode, size limits, large numbers, and input data types.
- [ ] Avoided treating "sort keys + JSON.stringify" or a single Jackson flag as full JCS compliance.
- [ ] Protected signing keys; verifier trusts only preconfigured issuer/JWKS and algorithms, never token-supplied key URLs.
- [ ] JWT claims satisfy `iss`, `aud`, `exp`, token type, scope, and profile rules; excluded unnecessary passwords/secrets.
- [ ] API checks resource/tenant policy after signature verification; **never treated a valid signature as full authorization**.
- [ ] Transmitted tokens over TLS, prevented gateways from mutating payloads, and kept raw tokens out of logs and URLs.
- [ ] Tested single-byte payload tampering, differing valid serializations, wrong issuer/audience, duplicate JSON keys, expiry, and token type confusion.
- [ ] Defined revocation, refresh, lifetime, key rotation, and replay mitigation policies independently of canonicalization.

## 16. Quick review questions

**1. Will the same JSON content with different key ordering always produce the same JWS signature?** No. Signing input comes from each serialized payload's bytes. Even when JSON carries identical meaning, bytes can differ; furthermore, signature output can depend on signing algorithm properties.

**2. Does JWT require applying RFC 8785 before signing?** No. JWS/JWT defines its own signing input rules and does not mandate canonical JSON.

**3. Should a resource server sort keys before verifying a JWT?** No. The resource server must verify the signature over the exact transmitted JWS signing input.

**4. Why is canonical JSON useful for custom-designed JSON signatures?** Because it lets parties generating messages from identical valid data arrive at identical signed bytes under an agreed rule.

**5. Does JCS automatically convert Unicode strings from NFD to NFC?** No. JCS preserves Unicode data verbatim and only specifies serialization; business normalization must be designed separately.

**6. Is alphabetical key sorting in Jackson sufficient for RFC 8785 compliance?** No. JCS also specifies escaping, numbers, Unicode, nested objects, and UTF-16 code unit ordering.

**7. What if a token has a valid signature yet `aud` is not the current API?** Reject it; a valid signing input does not prove the token was issued for this API.

**8. Does canonicalization prevent JWTs from being copied and replayed?** No. Short TTLs, audience/scope restrictions, revocation mechanisms, and sender constraints (where suitable) are required.

## 17. Related standards

- **RFC 7515 — JSON Web Signature (JWS):** defines JWS structure and signing input.
- **RFC 7519 — JSON Web Token (JWT):** claims, NumericDate, and how JWT uses JOSE.
- **RFC 8785 — JSON Canonicalization Scheme (JCS):** canonical JSON representation for hashing/signing when chosen by a protocol.
- **RFC 7797 — JWS Unencoded Payload Option:** specialized general-JWS option, distinct from standard compact JWTs.
- **RFC 8725 — JWT Best Current Practices:** preventing algorithm/key confusion, token substitution, and context errors.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile for OAuth 2.0.
- **OpenID Connect Core 1.0:** client-side ID token validation and authentication claims.

**Core principle:** before signing, define **exactly which bytes are signed**. For **JWT/JWS**, obey JOSE's signing input and preserve tokens untouched during verification. For **custom-protocol signed JSON**, define standardized canonicalization and test interoperability. Once the signature validates, still verify **issuer, audience, expiration, token type, scope, and permissions on concrete resources**.
