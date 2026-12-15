# Recovery token parsing

## 1. Parsing is a syntax gate, not a recovery decision

**Recovery token parsing** is the process of extracting a token from a designated location in a request, checking its structure, and converting it into a representation that the verification layer can process consistently.

A safe parser needs to answer narrow questions:

- Does the request have exactly one token in the right location?
- Does the token have the allowed size and character alphabet?
- Do the components have the right count and format?
- Does decoding produce the exact data specified by the protocol?
- Is the received string in the accepted canonical representation?

The parser does not yet answer whether the token was issued by the system, is unexpired, is unused, or has authority to change MFA.

For example, a string built purely from valid characters can pass the parser even though the system never issued it. This is normal syntax-layer behavior. A security flaw arises when the program uses a successful parse result to grant reset authority.

```text
Untrusted request
    ↓
Extract a single token value per transport contract
    ↓
Check syntax and representation
    ↓
Verify secret or signature
    ↓
Check account, purpose, expiration, and state
    ↓
Consume under control when executing the allowed action
```

In an account recovery module, this boundary is especially critical because tokens can lead to password resets, setting up new MFA, or registering a passkey after device loss.

## 2. Define the token contract before writing the parser

Do not write a function that "tries to read every token." The system needs to specify the issued format and the formats each endpoint is allowed to accept.

A minimal contract should specify:

| Component | What to specify |
| --- | --- |
| Reception location | Query parameter, JSON body, or another specific location |
| Field name | Exact name, handling of duplicate fields and unknown fields |
| Data type | String; do not coerce arrays, numbers, or objects into strings |
| Version | Accepted versions and corresponding handling paths |
| Length | Bounds enforced before expensive operations |
| Character alphabet | E.g. ASCII Base64url and specific delimiters |
| Padding | Whether `=` is allowed or unpadded form is required |
| Decoding | Which layer URL-decodes, which layer Base64url-decodes |
| Canonical form | Whether non-canonical representations are rejected |
| Output | Parsed data, not an "authenticated" object |

This lesson uses an **illustrative** format, not a universal token standard:

```text
rt1.<selector>.<secret>
```

Where:

- `rt1` is the format version.
- `selector` is 16 bytes encoded as unpadded Base64url, 22 characters long.
- `secret` is 32 bytes encoded as unpadded Base64url, 43 characters long.
- The entire canonical string is `4 + 22 + 1 + 43 = 70` ASCII characters long.
- `selector` helps locate the record; knowing the selector is not enough to prove recovery authority.
- `secret` is the secret data used at the verification layer.

These sizes belong to the illustrative design. Randomness quality is guaranteed at token generation, not inferred merely from the string being 70 characters long.

If a service uses only a single random opaque token, the parser can be simpler and does not need to split a selector. Do not add components or metadata merely because a multi-part token looks more secure.

## 3. Extracting the token value without creating ambiguity

### 3.1. Each endpoint accepts tokens via only one clear contract

A common mistake is trying to read a token sequentially from query, body, header, then cookie. If multiple different values are present, different layers may pick different ones.

For example:

```text
Query: token=TOKEN_A
JSON:  {"token": "TOKEN_B"}
```

If the rate-limiting layer inspects A while the authorization layer uses B, controls no longer protect the same input.

A clear design might use:

- A recovery page-open endpoint receiving the token from query.
- An action-confirmation endpoint receiving the token or recovery session via a dedicated POST contract.
- Each endpoint rejecting unspecified credential sources or ambiguous presence of multiple sources.

This is an architectural choice, not a requirement that every step use the same HTTP method.

### 3.2. Reject duplicate parameters

The following request has two values for the same name:

```text
/recovery?token=TOKEN_A&token=TOKEN_B
```

One library may return the first value, another the last, or a list. Do not rely on layers "probably picking the same one."

Occurrence count must be preserved before converting to a single-value structure. In the illustrative design, `token` must appear exactly once, even if duplicate values are identical.

Parameter names after transport decoding must also be handled consistently. Do not let a percent-encoded spelling of a field name slip past duplicate checks and become the same name at a downstream layer.

With JSON, configure or use a reader capable of detecting duplicate keys if the contract requires rejecting them. Do not assume every JSON parser errors on:

```json
{"token": "TOKEN_A", "token": "TOKEN_B"}
```

### 3.3. Do not coerce types and do not take partial input

The following inputs are not valid token strings under the contract:

```json
{"token": null}
{"token": 12345}
{"token": ["TOKEN_A", "TOKEN_B"]}
{"token": {"value": "TOKEN_A"}}
```

Do not take the first element of an array, call `toString()` on an object, or slice a long string down to 70 characters to keep trying. Inputs violating the contract must be rejected.

Request size limits, parameter counts, and field length bounds must be applied starting at the request-ingestion layer. Checks inside the parse function cannot prevent all cost already incurred by the web server to read an oversized request.

## 4. Separate transport decoding from token decoding

### 4.1. URL-decode exactly once at the designated layer

If the framework has already decoded query parameters, the token parser receives the post-decode value. It must not run a URL decoder again "just to be sure."

Example of double encoding:

```text
Incoming data:          %252E
After 1st URL-decode:   %2E
After 2nd URL-decode:   .
```

If one layer sees `%2E` while another sees a dot, component splitting and syntax checks can diverge.

In the illustrative `rt1` format, any `%` remaining in the value passed to the parser is outside the allowed alphabet and is rejected. The parser does not attempt further decoding.

A dot validly represented via percent-encoding at the URL layer may become a dot after exactly one decode. Accepting that transport representation must be consistent across layers; do not confuse it with repeatedly decoding until input "looks readable."

### 4.2. Base64url differs from standard Base64

Base64url uses `-` and `_` instead of `+` and `/`. Do not use a MIME decoder that ignores out-of-alphabet characters for a token with a strict contract.

With certain form decoding schemes, `+` can be interpreted as a space. Choosing Base64url avoids that problem in appropriate designs, though it does not replace a transport contract.

Do not silently rewrite `+` to `-`, `/` to `_`, or strip unknown characters to rescue a malformed token. If an older format must be supported, provide a separate parser path per permitted version.

### 4.3. Do not normalize tokens like human names

Opaque tokens are typically case-sensitive. Do not automatically:

- Call `trim()` to accept out-of-contract whitespace.
- Convert everything to lowercase.
- Normalize Unicode or substitute lookalike characters.
- Strip newlines inserted inside the token.
- Truncate delimiters or extra segments.

A manual-entry code designed to accept spaces is a different protocol. Its rules do not automatically apply to opaque URL tokens.

## 5. Checking canonical Base64url representation

**Canonical encoding** means choosing a single standard representation for the same binary data.

RFC 4648 describes the Base64url alphabet and the issue of unused pad bits carrying no data meaning. A decoder that accepts non-canonical encodings can decode multiple different strings into the same byte sequence. [RFC 4648 — Canonical Encoding and Base64url](https://www.rfc-editor.org/rfc/rfc4648.html#section-3.5)

Therefore, checking a regex and calling a decoder does not necessarily satisfy a canonical-form contract.

One check approach in this design:

```text
Check length and character alphabet
        ↓
Decode with Base64url decoder
        ↓
Verify exact byte count
        ↓
Re-encode with unpadded Base64url
        ↓
Require re-encoded string to equal original input
```

The re-encode step only compares two representations of the same input data. It does not compare the submitted secret with the stored secret or verification value.

System components must also agree on the representation used as state keys. If the token store uses decoded bytes while replay protection or rate limiting uses the raw received string, non-canonical representations can cause inconsistent behavior.

Canonical output reduces that discrepancy. Still, replay-protection keys should rely on the token's authoritative identifier and state rather than relying solely on the caller-supplied string.

## 6. Java parser example for the illustrative format

The snippet below accepts **the string value after designated transport processing**. It only validates the `rt1` format; it does not issue tokens, query accounts, or decide recovery authority.

Java provides a Base64 decoder capable of reading unpadded input; therefore, the application's "accept unpadded form only" rule must be enforced explicitly. [Java SE 21 — Base64.Decoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Base64.Decoder.html)

```java
import java.util.Base64;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class RecoveryTokenParser {
    private static final int TOKEN_LENGTH = 70;

    private static final Pattern STRUCTURE = Pattern.compile(
            "rt1\\.([A-Za-z0-9_-]{22})\\.([A-Za-z0-9_-]{43})"
    );

    private static final Base64.Decoder URL_DECODER =
            Base64.getUrlDecoder();

    private static final Base64.Encoder URL_ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private RecoveryTokenParser() {
    }

    public static ParsedToken parse(String token) {
        if (token == null || token.length() != TOKEN_LENGTH) {
            throw invalidToken();
        }

        Matcher matcher = STRUCTURE.matcher(token);
        if (!matcher.matches()) {
            throw invalidToken();
        }

        byte[] selector = decodeCanonical(matcher.group(1), 16);
        byte[] secret = decodeCanonical(matcher.group(2), 32);

        return new ParsedToken(selector, secret);
    }

    private static byte[] decodeCanonical(
            String encoded,
            int expectedBytes
    ) {
        final byte[] decoded;

        try {
            decoded = URL_DECODER.decode(encoded);
        } catch (IllegalArgumentException exception) {
            throw invalidToken();
        }

        if (decoded.length != expectedBytes) {
            throw invalidToken();
        }

        if (!URL_ENCODER.encodeToString(decoded).equals(encoded)) {
            throw invalidToken();
        }

        return decoded;
    }

    private static IllegalArgumentException invalidToken() {
        return new IllegalArgumentException("Invalid recovery token");
    }

    public static final class ParsedToken {
        private final byte[] selector;
        private final byte[] secret;

        private ParsedToken(byte[] selector, byte[] secret) {
            this.selector = selector;
            this.secret = secret;
        }

        public byte[] selectorBytes() {
            return selector.clone();
        }

        public byte[] secretBytes() {
            return secret.clone();
        }

        @Override
        public String toString() {
            return "ParsedToken[redacted]";
        }
    }
}
```

Key takeaways from the example:

1. Check length before regex and decoding.
2. The regex accepts only the specified ASCII alphabet, exact dots, and exact version.
3. `matches()` requires the entire string to match, rather than finding a sub-token inside garbage text.
4. Both decoded length and re-encoded representation are checked.
5. Exception messages do not contain the token or secret components.
6. The output object is named `ParsedToken`, avoiding names that imply verification.
7. Getters return clones so callers cannot mutate internal arrays directly.

The `equals` call in the canonical check is not a credential comparison against stored data. The verification layer must use a comparison method suitable for fixed-length secrets or verification values.

A redacted `toString()` does not make the object non-sensitive. Do not pass it through serializers, request-body logs, or error local-variable collectors. The input string and byte copies still need to stay strictly scoped.

The snippet does not handle duplicate parameters or URL-decoding: those belong to the request adapter and must finish before calling `parse`.

## 7. Illustrative inputs that must be distinguished

The table below describes behavior under the lesson's `rt1` contract. Here `S` and `V` stand for valid selector and secret symbols, not real tokens.

| Input or situation | Handling layer | Outcome per contract |
| --- | --- | --- |
| Missing token field | Request adapter | Reject, do not call verifier |
| Two `token` fields | Request adapter | Reject due to ambiguity |
| Value is array or object | Request adapter | Reject data type |
| `rt1.S.V` with real sizes and canonical form | Parser | May parse successfully |
| `RT1.S.V` | Parser | Reject version mismatch |
| Leading or trailing whitespace | Parser | Reject, do not trim |
| Contains `=` padding | Parser | Reject in this unpadded format |
| Contains `+`, `/`, or out-of-alphabet Unicode | Parser | Reject |
| Has a fourth segment after a dot | Parser | Reject structure |
| Remaining `%` after transport handling | Parser | Reject, do not decode further |
| Valid alphabet but re-encoding differs from input | Parser | Reject non-canonical form |
| Syntactically valid string never issued | Verifier | Not eligible for authorization |
| Token with valid secret but already used | State & consumption layer | Reject reuse |

A useful boundary example is a string built as:

```text
"rt1." + 22 "A" characters + "." + 43 "A" characters
```

Both Base64url segments represent all-zero bytes and can satisfy the example's syntax. The parser cannot look at a string and conclude it was randomly generated or issued to an account.

The verification layer must reject it if no matching record and valid secret value exist. Do not add a special rule just to recognize this one example string and treat the problem as solved.

## 8. After parsing: verify and bind to the right action

In a selector-and-secret model, the server-side flow can be:

```text
ParsedToken
    ↓
Locate record by selector within the right service scope
    ↓
Compute and verify secret value per issuance scheme
    ↓
Check accountRef, caseRef, purpose, and version
    ↓
Check expiration, revocation, and used state
    ↓
Conditionally update to consume and execute the action
```

The authoritative record determines the account and purpose. Do not take a browser-supplied `userId` and apply a verified token from another account to it.

Verification-value computation at issuance and at verification must use the same representation. If the system chooses decoded bytes, no other layer may switch to hashing a trimmed or lowercased string.

Fixed-size components make byte concatenation less ambiguous, though the verification scheme still needs to specify version and usage scope. Do not invent concatenation schemes or swap algorithms inside the parser.

Even if secret verification succeeds, the token must still be rejected if it:

- Is meant for password reset but used to bypass MFA.
- Belongs to a canceled case or an account that is no longer eligible.
- Has expired according to the authoritative clock.
- Was revoked or superseded by policy.
- Was already consumed in another request.

Being able to parse a token grants no authority; verifying the secret also does not replace all business conditions.

## 9. If the token is a JWT, decoding the payload is still not enough

Do not pick a parser by counting dots and trying JWT first then opaque token until one returns a result. The illustrative `rt1` format also has three parts, yet it is not a JWT.

An endpoint must know which token types it is permitted to accept. When using JWTs, use a proper JOSE library and configure verification according to the application contract.

Boundaries to maintain:

- Header and payload read before verification remain untrusted data.
- Accepted algorithms must be specified by the server, not decided by the `alg` field.
- Keys must come from a trusted source; do not use token fields like arbitrary paths or URLs to fetch keys.
- Claims such as issuer, audience, purpose, and timestamps must be validated per the recovery token type's requirements.
- Data types and time units must be explicit; do not coerce mistyped values to fit a schema.
- Login-flow tokens must not automatically be accepted as recovery tokens.

RFC 8725 describes checks for algorithms, issuer, audience, and distinguishing JWT types with different purposes. Those checks come after or alongside structural handling; Base64url-decoding the payload does not replace them. [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3)

A JWT with a valid signature and unexpired lifetime is also not inherently single-use. If the flow requires replay protection, the system needs authoritative consumption state or an equivalent mechanism.

Do not add a JWT branch to an opaque parser merely to support more formats when the service does not need it.

## 10. Parsing errors must be safe and resource-bounded

### 10.1. Do not let errors become a token leak source

Do not write logs like:

```text
Invalid recovery token: <raw user-submitted token>
```

Logs can traverse proxies, monitoring tools, support systems, and analytics stores accessible to many people. An active token can be used as a bearer credential if exposed.

You can log internal error codes such as `TOKEN_FORMAT_INVALID`, a system-generated request ID, and minimized required context. Never reflect the raw token into HTML or error messages.

Debugging also does not need slicing part of the secret into logs. If event correlation is needed, prefer an internal identifier designed for that purpose.

### 10.2. Distinguish data errors from internal operational failures

A malformed token can be rejected before querying the data store. However, an unreachable token store is an operational failure, not a reason to treat any token as verified.

Do not catch all exceptions and return "valid so users are not blocked." Conversely, do not expose data-store details, keys, or account status through external messages.

A generic message like "This link is invalid or no longer active" can be appropriate. There is no need to disclose whether the selector exists, which account it belongs to, or when the token was used.

### 10.3. Do not use parsing for unnecessary work

Avoid decompression, recursive decoding, or nested structure processing if the token contract has no such features.

Bound inputs before memory allocations. Regular expressions need simple structures and clear bounds; do not use a complex regex to search for all token forms inside an arbitrary string.

A token is data only. Never use its components in concatenated SQL queries, file paths, class names, or network target addresses.

## 11. URLs, browsers, and token consumption

If a token is sent via a link, parsing occurs in a context with exposure risks through browser history, logs, and referrers.

OWASP recommends using HTTPS, controlling reset URLs from trusted domains, and applying an appropriate referrer policy to reduce token leakage. Reset tokens also need expiration and single-use enforcement. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens)

A design needs to determine:

1. Does the link-opening page load third-party resources that leak information?
2. Are queries containing tokens redacted in relevant log layers?
3. Does the token remain in the URL after transitioning to the next step?
4. Does the action endpoint have appropriate request protections and context bindings?
5. How are permissions and lifetime bounded when exchanging a token for a recovery session?

Do not consume a token merely because a GET opens the link. Email security scanners or preview features can fetch the URL automatically. The consumption point should be tied to an explicit confirmation or action step.

If exchanging a token for a restricted recovery session, the exchange must be protected and single-use controlled; it must not become a way to mint multiple sessions from the same token.

Expired or already-used tokens must not be revived by retries. Replacing authentication factors, handling old sessions, and sending security-change notifications still require separate policies once eligibility is established.

## 12. Keeping parsing contracts consistent across versions

During upgrades, multiple unexpired token versions may coexist. The system must explicitly specify which versions are issued and which versions are still accepted.

A safe version router selects only from parsers configured for that endpoint. Seeing `rt9` does not mean falling back to the `rt1` parser after stripping the prefix.

When changing libraries or decoding rules, inspect differences in:

- Padding and out-of-alphabet characters.
- Canonical representations.
- Duplicate parameters or keys.
- URL-decoding and type coercion.
- Maximum length and error reporting.

Do not use a broad fallback mechanism to keep all legacy tokens "still working." If compatibility is required, keep the legacy version's contract explicit and bound its lifetime by policy.

A good parser narrows the input surface: exactly one value, exact structure, exact alphabet, and one consistent representation. Recovery authority arises only after cryptographic or secret verification, context checks, and an authoritative consumption step.
