# Missing Segments, Invalid Base64url, and Malformed JSON Tokens

A JWT is structured data following a specific serialization format. A token missing a segment, containing invalid Base64url characters, decoding into invalid UTF-8, or having syntactically invalid JSON payloads must be rejected before being used for authentication or authorization. Overly permissive parsers can cause the API gateway, JWT library, and resource server to interpret the same string differently, creating parser differentials and security control bypass paths.

This lesson belongs to the **Security Testing** chapter of the **Security – JSON Web Token (JWT)** module. It covers identifying JWS/JWE Compact Serialization structure, segment validation, strict Base64url decoding, safe UTF-8/JSON parsing, resource limits, and building malformed-token test suites. These principles apply across all languages, runtimes, libraries, and platforms.

## 1. JWTs Have Specific Serialization Structures

Before testing malformed tokens, identify which serialization format the token uses. A JWT may be protected with JWS (signed or MACed) or JWE (encrypted). Their compact forms have different segment counts.

### 1.1. JWS Compact Serialization Has Three Segments

JWS Compact Serialization has the form:

~~~text
BASE64URL(Protected Header)
.
BASE64URL(Payload)
.
BASE64URL(Signature)
~~~

Written on one line:

~~~text
header.payload.signature
~~~

The three segments are separated by exactly two dots:

| Segment | Content | Role |
| --- | --- | --- |
| Segment 1 | Base64url-encoded JOSE Protected Header | Indicates algorithm and protection parameters |
| Segment 2 | Base64url-encoded Payload | For JWT Claims Set, contains JSON claims |
| Segment 3 | Base64url-encoded Signature or MAC | Protects integrity and origin per algorithm |

Structural illustration example:

~~~text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJkZW1vLXVzZXItMDEiLCJhdWQiOiJodHRwczovL2FwaS5leGFtcGxlIn0.SYNTHETIC_SIGNATURE
~~~

This is an illustrative string only, not a validly signed token.

### 1.2. JWE Compact Serialization Has Five Segments

JWE Compact Serialization has the form:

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

Written on one line:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

| Segment | Content |
| --- | --- |
| Segment 1 | Protected JOSE Header |
| Segment 2 | Encrypted Key; may be empty in certain key management modes |
| Segment 3 | Initialization Vector; rules depend on algorithm |
| Segment 4 | Ciphertext |
| Segment 5 | Authentication Tag |

Never apply a rule that "every JWT has exactly three parts." The parser must know the profile/token format supported by the endpoint. If an endpoint accepts only JWS-signed JWTs, five-part JWEs must be rejected; if an endpoint accepts JWEs, it must verify the five-part structure and decrypt using allowed algorithms.

### 1.3. Nested JWT

A JWT may be nested inside another JWE or JWS. In that case, the outer compact format determines the outer segment count; the payload after decryption or verification can be another JWT.

Do not guess nested JWTs by counting dots in an arbitrary string. The profile must explicitly specify the accepted token types, outer protection layer, and whether nested JWTs are allowed.

### 1.4. Do Not Confuse Any Three-Part String with a JWT

A string with two dots is not automatically a valid JWT. Likewise, a five-part string is not automatically a valid JWE. You must verify:

- Exact compact serialization permitted by the endpoint.
- Segment count and segment positions.
- Valid Base64url in segments required to be encoded.
- JOSE Header is a valid JSON object.
- Payload has a structure matching the token profile.
- Signature/MAC or authentication tag is verified.
- Issuer, audience, lifetime, token type, and policy are satisfied.

## 2. Tokens with Missing or Extra Segments

Segment validation is the first structural check. If a parser silently drops extra dots, joins segments, or ignores trailing parts, it may verify a different string than an upstream component processed.

### 2.1. Malformed JWS Examples

| Illustrative String | Issue |
| --- | --- |
| header.payload | Missing signature segment |
| header | No separators |
| .payload.signature | Empty protected header |
| header..signature | Empty payload; unsuitable for standard JWT Claims Sets |
| header.payload. | Empty signature; unacceptable in access token profiles requiring signature verification |
| header.payload.signature.extra | Extra segment |
| header.payload.signature. | Trailing separator and extra segment |
| header..signature..extra | Multiple empty segments and wrong count |

The words header, payload, and signature in this table are placeholders, not valid Base64url.

### 2.2. Malformed JWE Examples

| Illustrative String | Issue |
| --- | --- |
| h.ek.iv.ciphertext | Missing authentication tag |
| h.ek.iv.ciphertext.tag.extra | Extra segment |
| h.ek.iv | Missing ciphertext and tag |
| h.ek.iv.ciphertext.tag | Correct part count; each segment and algorithm must still be verified |
| h..iv.ciphertext.tag | Empty Encrypted Key; may be valid in certain key management modes |

Key point: not all empty segments have the same meaning. The parser must apply rules according to the configured serialization and algorithm. For instance, the encrypted-key segment of certain JWE key management modes can be empty, whereas an empty protected header cannot supply a valid JOSE Header.

### 2.3. Splitting Must Preserve Empty Segments

A common implementation bug is using a split function that drops empty elements. When that happens:

~~~text
header..signature
~~~

can become two elements instead of three segments. The parser may then misinterpret segment positions.

Rules:

- Split on dots while preserving empty elements.
- Do not trim the string before checking.
- Do not strip leading/trailing dots.
- Do not automatically join extra segments.
- Check the exact segment count for the chosen serialization.
- Reject if the token structure is unsupported by the profile.

### 2.4. Detached Payload and Unsecured JWS

JWS has special usage forms, such as detached payloads or unsecured JWS. These forms should not be automatically accepted as regular access JWTs.

- Detached payloads require external data and dedicated verification rules; standard JWT Claims Sets should not be treated as empty payloads.
- JWS with alg set to none provides no signature to verify. Secure access-token profiles must reject this unsecured form.
- The unencoded payload option with b64=false from RFC 7797 is disallowed for JWTs; do not accept this interpretation in a JWT parser.
- If the system does not intentionally support special forms, reject them rather than trying to repair the token.

## 3. Base64url Is Mandatory for Compact Segments

JWS/JWE Compact Serialization uses Base64url encoding for the specified parts. Base64url differs from standard Base64 in its alphabet and padding rules.

### 3.1. The Base64url Alphabet

Base64url uses:

~~~text
A-Z
a-z
0-9
-
_
~~~

Differences from standard Base64:

| Standard Base64 | Base64url |
| --- | --- |
| + | - |
| / | _ |
| May use = padding | Compact JWT omits trailing padding |

The following characters do not belong to the compact Base64url alphabet:

~~~text
+
/
=
space
tab
CR
LF
~~~

A lenient decoder might accept them or silently fix the string. That behavior creates discrepancies across parsers.

### 3.2. Length Checks

For Base64/Base64url, encoded lengths have structural constraints. A length modulo 4 equal to 1 is invalid because it cannot represent a valid byte sequence under standard encoding.

For example:

| Encoded Length Modulo 4 | Notes |
| --- | --- |
| 0 | Potentially valid |
| 2 | Potentially valid; corresponds to trailing partial byte |
| 3 | Potentially valid; corresponds to trailing partial byte |
| 1 | Invalid |

The modulo check is only one step. The string must still use the right alphabet, have valid structure, and decode into properly formatted data.

### 3.3. Never Silently Accept Standard Base64

Strings containing +, /, or = may be accepted by standard Base64 decoders, yet they are not valid compact Base64url.

Do not:

- Silently replace + with - and / with _.
- Skip invalid characters and continue decoding.
- Automatically strip whitespace.
- Accept arbitrary padding.
- Use a MIME decoder that ignores CR/LF.
- Use a tolerant decoder without validating the input first.

If an endpoint supports another format, declare a separate profile. Do not relax the compact JWT parser to accommodate malformed inputs.

### 3.4. Padding Must Conform to Serialization

Base64url encoding in compact serialization omits trailing padding characters. Some general-purpose decoders add padding internally to decode; adding padding internally can be a valid implementation step, provided the input is still validated to be unpadded compact form.

Distinguish:

- **Input:** check alphabet and no-padding rules per serialization.
- **Internal decoder:** may append necessary padding in memory for decoding.
- **Validation output:** never store a "repaired" token and treat it as the original token.

Do not transform a malformed string into another token without an explicit protocol rule.

## 4. Strict Base64url Validation

A safe decoding workflow:

1. Identify the segment being decoded and the expected data type.
2. Verify the segment contains no characters outside the allowed Base64url alphabet.
3. Verify length modulo 4 is not equal to 1.
4. Verify the compact serialization no-padding rule.
5. Decode using a strict decoder.
6. If the profile requires canonical representation, re-encode and compare against the input.
7. Verify the decoded byte size.
8. Pass bytes to the next stage only if all checks pass.

### 4.1. Canonical Encoding and Multiple Representations

Some decoders accept distinct strings that produce the same bytes by ignoring trailing unused bits or non-standard padding. If a gateway and a resource server follow different rules, a single token can have multiple textual representations.

To reduce parser differentials:

- Use a strict Base64url decoder.
- Reject substitute characters or out-of-profile padding.
- Require canonical encoding by re-encoding and comparing if the library/profile supports it cleanly.
- Apply the same rules across all token-processing components.

Canonical checks do not replace signature verification; they only enforce consistent segment representation.

### 4.2. Do Not Arbitrarily URL-Decode Tokens

Compact JWTs are typically carried in the Authorization header. If a token is arbitrarily percent-encoded or URL-decoded, the string can change before verification.

- Do not URL-decode the Authorization header out of query-string habits.
- Do not convert -/_ into +//.
- Do not trim whitespace and treat the result as the original token.
- If a token arrives via another transport, define that transport's encoding and decode exactly once at the boundary.

## 5. Invalid UTF-8 After Decoding

Base64url only converts bytes into transmission-safe text. Once decoded, the JOSE Header and JWT Claims Set are represented as UTF-8 encoded JSON text per the relevant standards.

A decoder may return valid Base64url bytes that do not form valid UTF-8.

### 5.1. UTF-8 Error Cases

- Byte sequence truncated mid-way through a multi-byte character.
- Continuation byte in an invalid position.
- Overlong encoding.
- Invalid surrogate encoding.
- Code points exceeding the Unicode range.
- Payload containing random bytes from segment corruption.

If the runtime replaces invalid bytes with a replacement character, two parsers may receive different content. For headers and JWT claims JSON, use a strict UTF-8 decoder and reject invalid sequences.

### 5.2. Never Use the Machine Default Charset

Do not convert bytes to text using the OS or process default charset. Default charsets vary across developer machines, containers, and production environments.

Rules:

- Decode JSON bytes explicitly as UTF-8.
- Reject invalid UTF-8 sequences.
- Never silently convert Latin-1, Windows-1252, or other charsets to UTF-8.
- Never normalize payloads according to locale.
- Never replace invalid characters with question marks or replacement characters and continue verification.

### 5.3. BOM and JSON Text

JSON exchanged between systems uses UTF-8. RFC 8259 states generators must not add a BOM to JSON text; parsers may ignore BOM for compatibility. In security profiles, harmonize BOM policy across components and prefer rejecting BOM when the profile requires BOM-free UTF-8 JSON to prevent differing parser interpretations.

## 6. JSON Header and Claims Set Must Be Well-Structured

After Base64url decoding and UTF-8 decoding, the JOSE Header and JWT Claims Set must be parsed as JSON per profile.

### 6.1. Header Must Be a JSON Object

Example structurally valid header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "test-key-01"
}
~~~

The following are not valid JOSE Header objects:

~~~json
["RS256", "JWT"]
~~~

~~~json
"RS256"
~~~

~~~json
null
~~~

~~~json
{
  "alg": "RS256",
~~~

The parser must never coerce arrays/strings/null into objects or ignore truncated JSON.

### 6.2. JWT Claims Set Must Be a JSON Object

The payload of a JWT Claims Set is a JSON object containing claim names and values. Example:

~~~json
{
  "iss": "https://identity.example",
  "sub": "demo-user-01",
  "aud": "https://api.example",
  "exp": 2000000300
}
~~~

The following payloads must be rejected as a JWT Claims Set:

~~~json
["user-01", "admin"]
~~~

~~~json
"demo-user-01"
~~~

~~~json
42
~~~

~~~json
null
~~~

Never wrap arrays/strings into objects or synthesize default claims.

### 6.3. JSON Disallows Comments and Trailing Commas

Standard JSON disallows JavaScript-style comments, trailing commas, or parser-specific syntax extensions.

Invalid example:

~~~json
{
  "sub": "demo-user-01", // invalid comment
  "aud": "https://api.example",
}
~~~

A permissive parser may accept this while another rejects it. Tokens must be produced with a standard JSON serializer and parsed in strict mode.

### 6.4. Reject Trailing Data

A valid JSON document must not be followed by another JSON fragment or arbitrary characters that a parser silently ignores.

Example:

~~~text
{"sub":"demo-user-01"} {"role":"admin"}
~~~

If one parser reads only the first object and ignores the rest, another component might read the second object or error out. Require the entire byte sequence to be exactly one JSON document with no trailing non-whitespace data outside JSON rules.

## 7. Duplicate Member Names and Ambiguous JSON

RFC 8259 recommends that member names in an object be unique; RFC 7519 requires Claim Names in a JWT Claims Set to be unique. JOSE Headers carry a similar uniqueness requirement under JWS/JWE.

Example:

~~~json
{
  "alg": "RS256",
  "alg": "none"
}
~~~

Or claims:

~~~json
{
  "sub": "demo-user-01",
  "role": "user",
  "role": "admin"
}
~~~

Parsers may keep the first value, keep the last value, or reject. A safe policy should reject duplicate member names after decoding JSON escapes at every object level.

Do not merely scan raw text for repeated names. Two different textual representations can decode into the same JSON string. Duplicate detection must compare member names after JSON string escapes are decoded.

## 8. JSON Numbers and Unusual Data Types

A JSON number is not synonymous with any string convertible to a number. JWT claims have dedicated schemas and semantics.

Examples of wrong types:

~~~json
{
  "exp": "2000000300",
  "nbf": true,
  "iat": null
}
~~~

If the profile requires NumericDate, exp/nbf/iat must be valid JSON numbers. Do not automatically coerce strings to numbers or booleans to 0/1.

Values like NaN and Infinity are not valid JSON numbers per RFC 8259. Parsers must reject them instead of accepting runtime extensions.

Additionally, test:

- Numeric range accurately representable by the runtime.
- Overflow/underflow.
- Very large or very small numbers.
- Precision of fractional NumericDate values.
- Values outside reasonable profile bounds.

Do not let one parser round a number while another keeps it exact.

## 9. JWE Requires a Different Verification Order Than JWS

For JWS, the payload may be Base64url-decoded prior to signature verification to prepare processing, but claims must not be trusted until the signature/MAC is valid.

For JWE, the payload is ciphertext. You cannot parse a JWT Claims Set before decrypting and verifying the authentication tag.

### 9.1. JWS Processing Flow

1. Verify compact serialization has exactly three segments per profile.
2. Validate Base64url and decode the protected header.
3. Strictly parse the header as a JSON object; treat all values as untrusted.
4. Select algorithm/key from trust configuration, not arbitrary token directives.
5. Verify signature/MAC.
6. Only after verification succeeds, accept the payload as trusted claims.
7. Decode payload with strict UTF-8 and strictly parse the JSON Claims Set.
8. Validate issuer, audience, lifetime, token type, and authorization policy.

### 9.2. JWE Processing Flow

1. Verify compact serialization has exactly five segments per profile.
2. Decode and strictly parse the protected header.
3. Verify key management and content encryption algorithms are in the allowlist.
4. Select the decryption key from trusted configuration.
5. Decrypt and verify the authentication tag successfully.
6. Only after authenticated decryption succeeds, use the plaintext.
7. If plaintext is a nested JWT, verify the inner JWT layer per profile.
8. If plaintext is a JWT Claims Set, decode/parse JSON strictly and validate claims.

Never parse or use JWE plaintext before the authentication tag is verified. Never return distinct detailed errors that leak information about keys, padding, or decryption stages externally.

## 10. Resource Limits When Parsing Tokens

A malformed token can be used to exhaust CPU, memory, or network connections even when ultimately rejected.

### 10.1. Compact Token Limits

- Total token length.
- Individual segment length.
- Number of segments.
- Decoded header and payload sizes.
- Concurrent verification request count.
- Maximum time allowed for parse/verify.

### 10.2. JSON Limits

- Nesting depth.
- Number of object members.
- Number of array elements.
- String length.
- Number size/length.
- Total nodes in the document.

### 10.3. JWE and Compression Limits

If the profile supports compression:

- Limit plaintext size after decompression.
- Limit decompression ratio.
- Protect against decompression bombs.
- Support only permitted compression algorithms.
- Never decompress before authenticated decryption finishes.
- Reject inputs exceeding limits instead of allocating unbounded memory.

If the application does not need compression, reject that extension per profile.

### 10.4. Network and Key Lookup Limits

Malformed headers must not trigger fetching arbitrary URLs. When fetching JWKS:

- Issuer must be looked up in an allowlist.
- JWKS endpoint must come from the trust profile.
- Unknown kid refreshes must be rate-limited and protected against request storms.
- Enforce timeouts, response-size limits, and redirect policies.
- Never allow every malformed token to trigger unbounded network requests.

## 11. Safe Parsing and Verification Workflow

~~~mermaid
flowchart TD
    A["Receive compact token"] --> B["Limit input size and characters"]
    B --> C["Identify permitted JWS/JWE profile"]
    C --> D["Validate segment count and positions"]
    D --> E{"Valid segments?"}
    E -- "No" --> X["Reject"]
    E -- "Yes" --> F["Strict Base64url decode"]
    F --> G{"Valid decode?"}
    G -- "No" --> X
    G -- "Yes" --> H["Strict UTF-8 and strict JSON for header"]
    H --> I{"Header is valid object?"}
    I -- "No" --> X
    I -- "Yes" --> J["Verify JWS or authenticated decrypt JWE"]
    J --> K{"Cryptography valid?"}
    K -- "No" --> X
    K -- "Yes" --> L["Strict JSON parse claims"]
    L --> M{"Valid Claims Set?"}
    M -- "No" --> X
    M -- "Yes" --> N["Validate issuer, audience, time, and profile"]
    N --> O["Authorization on resource"]
~~~

### 11.1. Language-Neutral Pseudocode

~~~text
function parse_and_validate_compact_jwt(token, profile):
    require(token is text)
    require(byte_length(token) <= profile.max_token_bytes)
    require(no_outer_whitespace_or_control_chars(token))

    parts = split_preserving_empty_segments(token, ".")

    if profile.serialization == "JWS_COMPACT":
        require(length(parts) == 3)
    else if profile.serialization == "JWE_COMPACT":
        require(length(parts) == 5)
    else:
        reject("unsupported_serialization")

    validate_segment_positions_and_empty_rules(parts, profile)

    header_bytes = strict_base64url_decode(parts[0])
    require(byte_length(header_bytes) <= profile.max_header_bytes)
    header_text = strict_utf8_decode(header_bytes)
    header = strict_json_parse_object(header_text)
    reject_duplicate_members(header)

    validate_header_against_profile(header, profile)

    if profile.serialization == "JWS_COMPACT":
        payload_bytes = strict_base64url_decode(parts[1])
        require(verify_jws(token, trusted_key_for(profile, header)))
    else:
        plaintext = authenticated_decrypt_jwe(
            token,
            trusted_key_for(profile, header)
        )
        require(authentication_tag_verified)
        payload_bytes = plaintext

    require(byte_length(payload_bytes) <= profile.max_payload_bytes)
    payload_text = strict_utf8_decode(payload_bytes)
    claims = strict_json_parse_object(payload_text)
    reject_duplicate_members_recursively(claims)

    validate_claim_schema(claims, profile)
    validate_issuer_audience_time_and_type(claims, header, profile)
    return authorize_using_verified_claims(claims)
~~~

This pseudocode illustrates the core steps. Actual libraries may combine parsing and verification according to their own APIs. What is mandatory is never using unverified claims for authorization, never relaxing the parser, and never skipping JWE authentication tag verification.

## 12. Distinguishing Malformed Tokens from Syntactically Valid but Insecure Tokens

Not every JWT failure is a structural failure.

| Error Class | Example | Processing Layer |
| --- | --- | --- |
| Compact syntax | Missing/extra segment, invalid dots | Compact parser |
| Base64url | Invalid characters, invalid padding, length modulo 4 equals 1 | Strict decoder |
| Text encoding | Invalid UTF-8 | UTF-8 decoder |
| JSON syntax | Missing braces, trailing comma, comments, trailing data | JSON parser |
| JSON semantics | Root not an object, duplicate members | Schema/strict parser |
| JOSE header policy | Disallowed alg, unsupported crit | JOSE validation |
| Cryptographic | Invalid signature, invalid tag, incompatible key | JWS/JWE verification |
| JWT claims | Wrong iss/aud, expired, missing required claim | JWT profile validation |
| Authorization | Missing scope or no permission on resource | Authorization policy |

Error classification helps engineering teams pinpoint root causes without leaking sensitive details in responses.

### 12.1. External Responses Should Be Uniform

To untrusted clients, do not disclose excessive details such as:

- At which byte the header JSON failed.
- At which character Base64url failed.
- Which Key ID exists or does not exist.
- Which key caused the signature failure.
- At which step the authentication tag failed.
- Which internal issuers are configured.

Return 401 with a generic error code for invalid credentials. Internal logs should record only normalized failure codes, request ID, and stage; never log raw tokens.

## 13. Malformed Token Test Suite

A good test suite checks each layer and yields consistent results across every token-processing component.

### 13.1. Segment Count Tests

| Test Case | Input | Expected Result |
| --- | --- | --- |
| JWS missing signature | Two segments | Reject |
| JWS missing header | Empty first segment | Reject |
| JWS missing payload | Empty middle segment | Reject for standard JWT Claims Sets |
| JWS extra segment | Four segments | Reject |
| JWE missing tag | Four segments | Reject |
| JWE extra segment | Six segments | Reject |
| JWE empty encrypted key | Five segments | Accept only if allowed by key management profile |
| JWS empty signature | Three segments | Reject in access-token profiles requiring signatures |
| Token with trailing dot | Extra/empty segment | Reject by segment count |
| Token with multiple dots | Invalid compact structure | Reject |

### 13.2. Base64url Tests

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Character + | Standard Base64 alphabet | Reject |
| Character / | Standard Base64 alphabet | Reject |
| = padding in compact segment | Non-conforming padding | Reject |
| Whitespace | Space/tab/CR/LF in segment | Reject |
| Length modulo 4 equals 1 | Impossible encoded string | Reject |
| Non-ASCII Unicode characters | Wrong segment alphabet | Reject |
| Truncated encoded string | Incomplete decode | Reject |
| Non-canonical trailing bits | Non-canonical representation | Reject if profile requires canonical |
| Extremely long segment | Exceeds limit | Reject before decoding |

### 13.3. UTF-8 and JSON Tests

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Truncated UTF-8 sequence | Invalid bytes | Reject |
| Overlong UTF-8 | Invalid encoding | Reject |
| JSON header is array | Root is not an object | Reject |
| Claims payload is string | Root is not an object | Reject |
| Missing braces | Malformed JSON | Reject |
| Contains comments | JSON extension | Reject |
| Contains trailing comma | Malformed JSON | Reject |
| Contains two JSON documents | Trailing data | Reject |
| Duplicate alg | Repeated header member | Reject |
| Duplicate sub | Repeated claim name | Reject |
| Duplicate after Unicode escape | Repeated name after decode | Reject |
| NaN/Infinity | Invalid JSON numbers | Reject |
| Deeply nested JSON | Exceeds parser limit | Reject |

### 13.4. JWE and Resource Tests

| Test Case | Input | Expected Result |
| --- | --- | --- |
| Invalid authentication tag | Modified ciphertext | Reject; never use plaintext |
| Key management algorithm outside allowlist | Disallowed header | Reject |
| Compression exceeds limit | Decompressed plaintext too large | Reject |
| Abnormal decompression ratio | Potential decompression bomb | Reject |
| Header contains arbitrary jku | Token-specified URL | Do not fetch URL |
| Repeated unknown kid | Many requests with random kids | Rate-limited JWKS refresh |
| Parser timeout | Resource-intensive token | Abort on timeout |
| Token exceeds max bytes | Oversized input | Reject before parsing |

## 14. Fuzzing and Differential Testing

Malformed tokens have many combined variants. Hand-written test cases are necessary but insufficient to uncover all parser bugs.

### 14.1. Fuzzing

Fuzzing can generate random inputs or mutate valid tokens:

- Delete a character or a segment.
- Insert dots at arbitrary positions.
- Substitute similar-looking characters into the Base64url alphabet.
- Add padding or whitespace.
- Truncate in the middle of a UTF-8 multi-byte sequence.
- Alter braces or commas in JSON.
- Repeat member names.
- Increase object/array depth.
- Generate huge numbers or fractional values.
- Modify ciphertext or authentication tags.

Invariants to preserve:

- The parser never crashes or hangs.
- Inputs exceeding limits are rejected fast.
- No malformed token creates a security context.
- No data is used prior to cryptographic verification.
- Parse errors never leak raw tokens.
- Memory and CPU remain within defined budgets.

### 14.2. Differential Testing Across Components

If the gateway, service mesh, and resource server use different parsers:

1. Prepare a corpus of valid and malformed tokens.
2. Send the same corpus through each parser.
3. Compare accept/reject results and error classifications.
4. Any token rejected in one place yet accepted in another is a discrepancy requiring investigation.
5. Test JWS, JWE, and nested tokens if supported.
6. Re-run the corpus whenever upgrading libraries, runtimes, or configurations.

The goal is for all components to enforce identical acceptance boundaries. If sharing a parser is not possible, establish an explicit serialization/profile contract and shared test corpus.

### 14.3. Property-Based Tests

Properties you can assert:

- Any token with a segment count not matching the profile is rejected.
- Modifying one byte of signed content causes JWS verification to fail.
- Modifying ciphertext or tag causes authenticated decryption to fail.
- Decoding and re-encoding a canonical Base64url segment preserves its exact representation.
- JSON containing duplicate members is rejected.
- Appending trailing non-whitespace data is rejected.
- Increasing size/depth beyond limits is rejected without exceeding resource budgets.

## 15. Rules for Safe Parser Operations

- Use maintained JOSE/JWT libraries supporting strict parsing.
- Do not reimplement entire Base64url, JSON, or cryptographic parsers without specialized justification.
- Configure limits on size, depth, duration, and request rate.
- Never auto-repair malformed tokens and proceed with verification.
- Never fall back from JWS to JWE or vice versa merely because parsing failed.
- Never fall back to a tolerant parser after a strict parser rejects.
- Never parse the same token through two code paths with differing rules.
- Never log tokens inside parse error messages.
- Update libraries following compatibility and security testing workflows.
- Maintain a malformed regression corpus to prevent bugs from reappearing.

## 16. Real-World Scenarios

### Scenario A — Gateway Drops Empty Segments

A gateway uses a split function that drops empty strings. A token with an empty payload alters its segment count; a downstream service uses a parser that preserves segments and interprets it differently.

**Lesson:** splitting must preserve empty segments and check exact counts before processing.

### Scenario B — Decoder Accepts Standard Base64

The gateway accepts + and / characters, while the resource server accepts only - and _. Both layers may interpret the same string differently.

**Lesson:** enforce the Base64url alphabet strictly and align decoders.

### Scenario C — JSON Parser Ignores Trailing Data

One parser reads only the first object and ignores the remainder. Another parser rejects the entire payload.

**Lesson:** require exactly one JSON document with no trailing non-whitespace data.

### Scenario D — Duplicate Claim Keeps the Last Value

The payload contains two role claims. The gateway keeps the first value, the service keeps the last value, leading to divergent authorization decisions.

**Lesson:** reject duplicate member names after decoding JSON escapes.

### Scenario E — Invalid UTF-8 Replaced with Replacement Character

One runtime replaces invalid bytes with a replacement character and continues parsing. Another runtime rejects the payload.

**Lesson:** use a strict UTF-8 decoder and never silently fix invalid bytes.

### Scenario F — JWE Plaintext Parsed Before Tag Verification

A pipeline partially decrypts and reads plaintext before the authentication tag is verified. Unauthenticated data is consumed.

**Lesson:** use plaintext only after authenticated decryption succeeds.

### Scenario G — Oversized Token Exhausts Resources

An endpoint receives a token tens of MBs in size, decodes it, and parses deep JSON before checking size limits.

**Lesson:** limit total bytes and segments before decoding; limit JSON depth, node count, and parse duration.

## 17. Malformed Token Testing Checklist

### Compact Serialization

- [ ] Endpoint explicitly defines acceptance of JWS, JWE, or nested JWT.
- [ ] JWS Compact has exactly three segments.
- [ ] JWE Compact has exactly five segments.
- [ ] Split preserves empty segments.
- [ ] No trimming, joining, or dropping of invalid segments.
- [ ] Empty segments are evaluated per exact position and profile.
- [ ] Unsecured JWTs are rejected if the profile requires signature verification.

### Base64url and Text Encoding

- [ ] Only the Base64url alphabet is accepted.
- [ ] Reject +, /, padding, and whitespace disallowed by serialization.
- [ ] Reject encoded length modulo 4 equal to 1.
- [ ] Decoder does not skip invalid characters or auto-repair input.
- [ ] Canonical encoding checked if required by profile.
- [ ] JSON bytes decoded with strict UTF-8.
- [ ] No default charset or replacement characters used.

### JSON and JOSE

- [ ] Header is a JSON object.
- [ ] JWT Claims Set is a JSON object.
- [ ] Reject comments, trailing commas, and trailing data.
- [ ] Reject duplicate member names after decoding escapes.
- [ ] Reject invalid JSON numbers such as NaN/Infinity.
- [ ] Validate numeric types and ranges per schema.
- [ ] For JWE, use plaintext only after the authentication tag is valid.

### Resource Limits and Operations

- [ ] Enforce max token bytes and max segment bytes.
- [ ] Enforce JSON depth/member/string limits.
- [ ] Enforce timeouts and concurrency limits.
- [ ] Enforce decompression limits if compression is supported.
- [ ] Never fetch arbitrary URLs from headers/tokens.
- [ ] External errors do not leak parser/crypto details.
- [ ] Never log raw tokens.
- [ ] Maintain fuzzing, differential, and regression corpora.

## 18. Self-Check

| Question | Answer |
| --- | --- |
| How many segments does JWS Compact Serialization have? | **Three**: protected header, payload, and signature. |
| How many segments does JWE Compact Serialization have? | **Five**: protected header, encrypted key, IV, ciphertext, and authentication tag. |
| Must every JWE segment be non-empty? | **No.** Some key management modes allow an empty encrypted-key segment; follow the profile/algorithm. |
| Should you use a split that drops empty elements? | **No.** It can alter segment positions and counts. |
| Does compact Base64url use +, /, and = padding? | **No.** It uses -, _ and omits trailing padding. |
| Is an encoded length modulo 4 equal to 1 valid? | **No.** It cannot represent a valid byte sequence under standard Base64url. |
| Can invalid Base64url characters be stripped before decoding? | **No.** Malformed inputs must be rejected. |
| Can a JWS payload be parsed into trusted claims before verifying the signature? | **No.** It may be parsed for preparation, but must never be trusted or used for authorization before verification succeeds. |
| Can JWE plaintext be parsed before verifying the authentication tag? | **No.** Use plaintext only after authenticated decryption succeeds. |
| Can a JSON array replace the JWT Claims Set object? | **No.** The Claims Set must be a JSON object. |
| Should a parser ignore duplicate claims or trailing JSON data? | **No.** Reject them to prevent parser differentials. |
| What is a good way to test parsers? | Combine hand-written test cases, fuzzing, property-based tests, and differential testing across components. |

## 19. Takeaways

- Identify the exact serialization: JWS Compact has three segments; JWE Compact has five segments.
- Do not infer token validity merely from dot counts; check the exact profile and segment positions.
- Splitting must preserve empty segments; never trim, join, drop, or repair malformed token parts.
- Compact Base64url uses the URL-safe alphabet without padding; reject invalid characters, whitespace, and length modulo 4 equal to 1.
- After decoding, use strict UTF-8 and strict JSON; header and JWT Claims Set must be JSON objects.
- Reject duplicate members, trailing data, comments, trailing commas, NaN/Infinity, and wrong data types.
- For JWS, never trust claims before the signature/MAC is valid; for JWE, never use plaintext before the authentication tag is verified.
- Limit token size, segment size, JSON depth, node count, parse duration, and decompression.
- Use test corpora, fuzzing, property-based testing, and differential testing to uncover parser inconsistencies.
- Never log raw tokens and never auto-repair malformed tokens to continue processing.

### Standards and References

- [RFC 7515 – JSON Web Signature (JWS), Compact Serialization](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 – JSON Web Encryption (JWE), Compact Serialization](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 4648 – Base-N Encodings, Base64url](https://www.rfc-editor.org/rfc/rfc4648)
- [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [RFC 7797 – JSON Web Signature (JWS) Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
