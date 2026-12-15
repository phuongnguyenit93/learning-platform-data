# Encoding validation

## 1. Why is encoding part of security requirements?

Encoding validation verifies that incoming data conforms to representation rules accepted by the protocol and application. It answers concrete questions: with which character set are bytes interpreted, is the string decoded intact, which layer do escapes belong to, is the Unicode representation valid, and which value actually reaches business checks.

If components interpret the same input differently, security controls may inspect one value while business logic uses another. Even without an attack, guessing charsets or silently replacing malformed bytes can corrupt personal names, identifiers, and signed or reconciled content.

For example, an HTTP endpoint announces it accepts JSON in UTF-8. The requirement "read body into a String" does not specify how to handle a malformed UTF-8 byte sequence. If the decoder silently substitutes invalid bytes with replacement characters, the system may keep processing data the sender never validly represented.

A clearer requirement is:

> The endpoint accepts only UTF-8 encoded JSON bodies. Invalid byte sequences must cause the request to be rejected before business parsing. Do not guess another charset and do not replace invalid bytes with a replacement character to continue processing.

In security requirements design, this requirement must be tied to the enforcing component, resource limits, processing order, failure behavior, and test evidence. "Uses UTF-8" does not prove all of those are satisfied.

## 2. Distinguishing representation layers

### 2.1. Byte encoding, escapes, and normalization

| Mechanism | Role | Example | Questions to specify |
| --- | --- | --- | --- |
| Character encoding | Maps bytes and characters | UTF-8 | Which charsets are accepted, how are bad bytes handled? |
| Percent-encoding | Represents bytes in URL components | `%20` | Which component decodes, under which protocol? |
| JSON escapes | Represents characters inside JSON strings | `\u00E9` | How does the parser handle escapes and surrogates? |
| Base64 | Represents binary data using a character alphabet | A field holding attachment data | Which alphabet, padding, and post-decode data limit apply? |
| Unicode normalization | Maps certain equivalent Unicode representations to a chosen form | NFC | Which fields normalize, before or after which checks? |
| Output encoding | Keeps data in a data role in output contexts | Encode when rendering HTML | Encode at which exit point and for which context? |

These mechanisms do not replace each other. A valid UTF-8 string is not necessarily valid JSON. Valid JSON does not necessarily satisfy the schema. NFC-normalized data is not necessarily allowed in an account ID. Input encoding validation also does not replace output encoding when data is rendered.

`Content-Encoding`, such as a supported HTTP compression scheme, is yet another layer distinct from charset. If the system decompresses bodies, both decompressed size and cost must be controlled before proceeding to character decoding and parsing.

### 2.2. Equivalent forms do not always share the same policy

In a JSON string, the character `é` can appear directly in UTF-8 text or via the escape `\u00E9`. If the parser handles both properly, the two forms yield the same character value at the application layer.

Conversely, a sequence of `e` followed by a combining acute accent is a different Unicode representation from the precomposed code point `é`. They can be brought to the same form when the application selects NFC, yet decoding UTF-8 alone does not perform normalization.

For certain data such as byte-level signatures, file hashes, or protocol-specific tokens, altering bytes or characters can change meaning. Normalization policies must be chosen per data type; do not apply a single "decode and clean" function to every field.

## 3. Risks from inconsistent interpretation

### 3.1. Accepting malformed bytes via replacement

A decoder can be configured to report errors, ignore malformed data, or substitute another character. For inputs requiring preservation, those choices lead to distinct behaviors.

If multiple distinct byte sequences get rewritten into one character string, the application can lose the ability to distinguish original inputs. This is especially noteworthy for identifiers, reconciliation, duplicate detection, and data used in security decisions.

Do not detect decode errors by scanning for `U+FFFD` after decoding. The replacement character itself can also be validly represented in UTF-8 by the sender. To know whether bytes were valid, rely on decoder status and error mode at the byte boundary.

### 3.2. Guessing charsets or using environment defaults

If one component reads UTF-8 while another uses the OS default encoding, the same bytes can become different strings. Trying charsets sequentially until text looks "readable" also does not prove the sender's intent was recovered.

Requirements should pin the charset from the protocol contract. If an ingestion channel genuinely supports multiple charsets, define explicit declaration and selection rules, limit accepted charsets, and specify handling for conflicting declarations. Do not silently widen scope for an endpoint meant to support UTF-8 only.

### 3.3. Repeated decoding or decoding the wrong component

Percent-encoding belongs to specific URL components and rules. If the framework already decoded a value, the application should not decode again merely because `%` still appears in the string.

For instance, `%25` represents `%`. After one decode pass, the resulting string can look like another escape. Decoding again alters the value relative to what was checked or what the caller contracted.

Similarly, `+` is treated as space in form data under form rules, yet does not carry that meaning in all URL components. Do not use a form-decoding utility arbitrarily across whole URLs or paths.

### 3.4. Validating before a transformation that alters the value

A filter might accept a string before decoding, while the query or router uses the string after decoding. Normalization occurring after an allowlist check can likewise produce a value different from the validated representation.

The principle to protect is: relevant checks must apply to the representation business logic will use. Meanwhile, resource limits must be enforced at earlier steps; never wait until the final representation to start bounding size.

## 4. Writing encoding contracts at each trust boundary

An encoding requirement can start with these attributes:

1. Input channel and data component: HTTP body, path, query, file import, or message.
2. Supported byte or text forms and authoritative charset source.
3. Size limits before and after decoding or decompression.
4. Error mode when encountering invalid bytes, escapes, or structures.
5. Single component responsible for each decoding layer.
6. Internal representation used for schema and business checks.
7. Unicode and normalization policy per field.
8. Response behavior, observability, and permitted effects on rejection.

Example specification for a JSON endpoint:

```text
ID: SEC-ENC-JSON-01
Source: HTTP body of the display profile creation endpoint.
Media type: application/json; charset if declared must be UTF-8 only.
Charset when undeclared: UTF-8 per endpoint contract.
Body limit: 16,384 actual bytes received; do not rely solely on Content-Length.
HTTP content coding: this endpoint supports uncompressed data only.
UTF-8 error policy: reject invalid byte sequences; do not replace or ignore.
BOM policy: this endpoint rejects a UTF-8 BOM at the start of the body.
JSON escapes: processed exactly once by the JSON parser.
String policy: reject unpaired surrogates after parsing.
Normalization: apply only to fields designated in the business schema.
Failure effect: do not create or modify profiles when any mandatory step fails.
```

The 16,384-byte limit and BOM rejection are illustrative choices for this endpoint, not mandatory rules for every application. A system choosing different behavior must document and implement it consistently.

Media type requirements must be checked using a proper header parser. Parameter names, charset values, and header syntax follow protocol rules; do not replace header parsing by comparing the whole header string against one literal.

## 5. Valid UTF-8 and valid Unicode

### 5.1. Byte sequence examples

| Data | UTF-8 bytes or bytes under test | What to understand |
| --- | --- | --- |
| `A` | `41` | Valid UTF-8 for an ASCII character |
| Precomposed `é` | `C3 A9` | Valid UTF-8 |
| `e` + combining acute accent | `65 CC 81` | Valid UTF-8, different representation pre-normalization |
| Emoji `U+1F600` | `F0 9F 98 80` | Valid UTF-8 for non-BMP code point |
| Sequence with invalid continuation byte | `C3 28` | Invalid UTF-8 |
| Truncated sequence | `F0 9F 98` | Invalid UTF-8 at end of input |
| Overlong encoding | `C0 AF` | Not valid UTF-8 |
| Bytes encoding surrogate range | `ED A0 80` | Not valid UTF-8 |
| Value beyond Unicode range | `F4 90 80 80` | Not valid UTF-8 |

You do not need to hand-write a decoder from these byte conditions. They are examples for test criteria and policy understanding. In implementation, use a decoder with explicit error reporting and ensure earlier layers do not silently alter data before that decoder runs.

### 5.2. JSON escapes can create issues after the UTF-8 step

A body containing the ASCII characters of escape `\uD800` can be completely valid at the UTF-8 layer. The issue arises when the JSON parser converts the escape into string content: it is a high surrogate with no paired low surrogate.

Some environments can hold such a string in UTF-16 representation. Hence, if the contract requires strings containing valid Unicode scalar values only, check the post-parse string or configure the parser to enforce the equivalent rule. Checking UTF-8 bytes alone does not cover this layer.

A valid surrogate pair in UTF-16 represents a non-BMP code point; a valid pair itself is not an error. Do not reject all surrogate code units while ignoring pairing structure, as that would reject valid non-BMP characters.

### 5.3. Valid encoding does not mean valid per field policy

NUL, many control characters, and display-affecting characters can all be validly encoded. Whether a field allows them is an application policy needing separate specification.

A single-line display name field may forbid specific control groups. A multi-line content field may need newlines. A machine code may accept ASCII only. Never call characters forbidden by business policy "invalid UTF-8."

Likewise, do not infer that any unusual-looking code point is invalid Unicode. Policies on scripts, combining marks, or renderability must be evaluated against the data type and users the product supports.

## 6. Length limits must be tied to units

"Name max 80 characters" can mean UTF-8 bytes, UTF-16 code units, Unicode code points, or visible character clusters. These counts are not always equal.

| Content | UTF-8 bytes | UTF-16 code units | Unicode code points |
| --- | ---: | ---: | ---: |
| `A` | 1 | 1 | 1 |
| Precomposed `é` | 2 | 1 | 1 |
| `e` + combining mark | 3 | 2 | 2 |
| Emoji `U+1F600` | 4 | 2 | 1 |

The table considers string content only, excluding quotes, escapes, or the rest of JSON. Code point count also does not always equal perceived characters, since one display cluster can comprise multiple code points.

A design can apply multiple limits simultaneously: body limits in bytes to control resources, pre-normalization field limits to cap cost, and post-normalization limits in the chosen product unit. Storage and output layers must support the accepted domain.

Do not wait until reading an entire unbounded stream before measuring string length. With streaming processing, maintain decoder state across chunks; a valid UTF-8 sequence can split across a chunk boundary. Only when the stream ends with an incomplete sequence should it be rejected as truncated.

## 7. Per-field normalization

Normalization is not mandatory for all data. If a field chooses NFC, the requirement must state before which business check normalization occurs, which value is stored, and which is used for search or duplicate detection.

For instance, display names can be NFC-normalized to avoid storing equivalent variants per product policy. An ASCII identifier does not need normalization to widen input beyond ASCII. Tokens or signature-verified content must follow their protocol rather than normalizing prior to verification.

Different normalization forms serve different purposes. Never switch NFC to compatibility normalization just to "clean harder": doing so can merge characters the contract intentionally distinguished.

Normalization also does not resolve all lookalike characters across scripts, grant permission to use an identifier, or replace unique-name policies. If identifiers affect security or cause identity confusion, those are separate requirements needing explicit design.

## 8. Java illustration: strict decoding and post-parse string checks

The example illustrates two distinct responsibilities:

- Decoding a UTF-8 body captured within bounds.
- Validating `displayName` after the JSON parser produces a String.

The illustrative contract for `displayName` is: at most 256 code points before normalization, NFC-normalized, then 1 to 80 code points, not whitespace-only per `String.isBlank()`, and no C0 or C1 control characters. Do not auto-trim or change case.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public final class Utf8InputPolicy {
    private static final int MAX_BODY_BYTES = 16_384;
    private static final int MAX_RAW_NAME_CODE_POINTS = 256;
    private static final int MAX_RAW_NAME_UTF16_UNITS = 512;
    private static final int MAX_NORMALIZED_NAME_CODE_POINTS = 80;

    private Utf8InputPolicy() {
    }

    public static String decodeBody(byte[] body) {
        if (body == null || body.length == 0) {
            throw new InvalidInput("EMPTY_BODY");
        }
        if (body.length > MAX_BODY_BYTES) {
            throw new InvalidInput("BODY_TOO_LARGE");
        }
        if (hasUtf8Bom(body)) {
            throw new InvalidInput("UTF8_BOM_NOT_ALLOWED");
        }

        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(body))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new InvalidInput("INVALID_UTF8");
        }
    }

    public static String validateDisplayName(String value) {
        if (value == null) {
            throw new InvalidInput("DISPLAY_NAME_REQUIRED");
        }
        if (value.length() > MAX_RAW_NAME_UTF16_UNITS) {
            throw new InvalidInput("DISPLAY_NAME_TOO_LARGE");
        }

        requireUnicodeScalars(value);

        int rawCount = value.codePointCount(0, value.length());
        if (rawCount > MAX_RAW_NAME_CODE_POINTS) {
            throw new InvalidInput("DISPLAY_NAME_TOO_LARGE");
        }

        String normalized = Normalizer.normalize(
                value, Normalizer.Form.NFC);

        int count = normalized.codePointCount(0, normalized.length());
        if (count < 1
                || count > MAX_NORMALIZED_NAME_CODE_POINTS
                || normalized.isBlank()) {
            throw new InvalidInput("DISPLAY_NAME_INVALID");
        }

        boolean hasControl = normalized.codePoints()
                .anyMatch(cp -> (cp >= 0x0000 && cp <= 0x001F)
                        || (cp >= 0x007F && cp <= 0x009F));
        if (hasControl) {
            throw new InvalidInput("DISPLAY_NAME_CONTROL_NOT_ALLOWED");
        }

        return normalized;
    }

    private static void requireUnicodeScalars(String value) {
        for (int index = 0; index < value.length(); index++) {
            char current = value.charAt(index);

            if (Character.isHighSurrogate(current)) {
                if (index + 1 >= value.length()
                        || !Character.isLowSurrogate(value.charAt(index + 1))) {
                    throw new InvalidInput("INVALID_UNICODE_STRING");
                }
                index++;
            } else if (Character.isLowSurrogate(current)) {
                throw new InvalidInput("INVALID_UNICODE_STRING");
            }
        }
    }

    private static boolean hasUtf8Bom(byte[] body) {
        return body.length >= 3
                && (body[0] & 0xFF) == 0xEF
                && (body[1] & 0xFF) == 0xBB
                && (body[2] & 0xFF) == 0xBF;
    }

    public static final class InvalidInput extends RuntimeException {
        public InvalidInput(String code) {
            super(code);
        }
    }
}
```

Key points when applying this illustration:

1. `decodeBody()` runs on the raw bytes of the body layer supported by the endpoint. If the framework already converted the body into a String using replacement mode, calling this on bytes re-encoded from that String cannot recover evidence of the original bytes.
2. Checking `byte[].length` does not itself bound body-ingestion cost. The HTTP adapter must still cap actual bytes read before allocating excessive memory.
3. The JSON parser sits between the two methods. It must handle structure, escapes, field types, and published schema rules; never pass the whole JSON text into the name validator.
4. Surrogate checks occur after parsing to cover strings produced by escapes.
5. The 512 UTF-16 code-unit limit is an early cap on the raw field. With at most 256 valid code points, each code point takes at most two code units; the final business limit is still computed separately after NFC.
6. The system uses the String returned from `validateDisplayName()` for subsequent checks and storage. Do not validate the normalized result and then persist the raw value in the same business role.

This illustrative policy does not claim the name is safe in every rendering context, does not solve all cross-script confusables, and does not determine profile edit permissions. Those responsibilities require separate controls.

## 9. Encoding validation for other channels

### 9.1. Query parameters and paths

Identify which components the gateway, HTTP server, and framework parse, decode, and forward. When the application receives an already-decoded value, validate it against the schema rather than performing another round of URL decoding.

Policies for invalid escapes, bad encoding, and duplicate parameters must stay consistent across layers. If a proxy accepts a form that the backend interprets differently, blocking at one layer alone may fail to protect the resource actually accessed.

For paths, distinguish path structure from data inside a segment. Do not decode the entire URI in a way that alters component boundaries and assume the result still points to the same resource. For resource identifiers, mapping an ID with a clear contract is usually easier to control than letting users supply arbitrary paths.

### 9.2. File imports

A CSV or text file requires a separate contract for charset, BOM, delimiters, and parse errors. Do not treat every uploaded file as UTF-8 or rely solely on file extensions to decide how to read it.

If the product supports multiple charsets for imports, the declaration source, selection mechanism, and fallback limits must be explicit. Import results must report where errors occurred without leaking out-of-scope data, along with a policy for partial writes versus full rollback.

Binary files should not be passed through a character decoder as a "cleaning" step. They need format validation, size limits, and handling appropriate to the file type.

### 9.3. Base64 fields

Base64 fields must specify alphabet variant, padding, whether whitespace is accepted, and post-decode byte limits. Accepting every variant a library happens to read may be broader than the API contract.

Successfully decoding Base64 proves only that data meets the corresponding encoding rules. If the payload is declared as an image or document, it still needs format validation and policies for that data type.

### 9.4. Messages and internal data

Consumers must know the message schema and encoding; do not use the process's default charset. Data coming through legacy systems or another ingestion path may still fail the current contract.

However, do not re-decode an internal String merely to "check UTF-8." Raw bytes and the character layer are two different boundaries. If the application needs to guarantee a String has no lone surrogates or satisfies a field policy, verify that invariant directly at the right boundary.

## 10. Designing test criteria

This section describes the evidence required by the requirement; it is not an internal QA run or execution of the project's test suite.

### 10.1. Representation matrix

| Scenario | Outcome per illustrative endpoint contract |
| --- | --- |
| UTF-8 JSON with valid Vietnamese name | Parses and passes field checks if other conditions pass |
| Same value via direct characters and valid JSON escape | Identical application value post-parse |
| Malformed UTF-8 bytes or truncated sequence at end of body | Reject with `INVALID_UTF8`; no profile created |
| Body with UTF-8 BOM | Reject per endpoint BOM policy |
| Declared charset other than UTF-8 | Reject at adapter per media type contract |
| Valid UTF-8 body with invalid JSON syntax | Reject as JSON error, do not mislabel as UTF-8 error |
| JSON escape producing lone surrogate | Reject at parser or corresponding String check |
| Valid surrogate pair representing non-BMP code point | Treated as valid representation, then checked against field policy |
| Two canonically equivalent names pre-NFC | Normalized to the same NFC form per display name policy |
| `U+FFFD` sent in valid UTF-8 | Do not treat as decode failure solely from this code point |
| NUL or C0/C1 controls in name | Reject per name policy, even though encoding is valid |

Passing encoding does not mean the entire request is accepted. A valid UTF-8 name can still exceed length bounds or the caller may lack permission to edit the profile.

### 10.2. Size and stream-boundary tests

Include cases right at and over the body byte limit, and field right at and over limits before or after normalization. ASCII, multi-byte characters, and non-BMP code points help detect wrong counting units.

For chunked reading, split a multi-byte sequence at every byte boundary to prove the decoder maintains state. A chunk ending mid-sequence is not yet a final error; only an entire stream ending mid-sequence must be rejected per contract.

If a channel supports decompression, test post-decompression limits separately. For the illustrative endpoint without compression support, verify the adapter rejects out-of-scope content codings before treating the body as ordinary JSON.

### 10.3. Cross-component consistency tests

Test real flows through gateway and backend to ensure no intermediate step substitutes bad bytes, decodes again, or switches charsets automatically. Testing a Java method with raw bytes alone does not prove the production HTTP path uses the same policy.

Integration tests must prove rejected requests create no records, emit no business messages, and are not retried under a fallback charset. Error codes and rejection points must reflect the failing layer accurately.

For stored data, test round-trip behavior across supported domains: the normalized value is persisted, read back, and rendered through appropriate output mechanisms without corrupting into error strings. Round-trip tests verify integrity; they do not replace authorization or output-safety tests.

## 11. Errors, logging, and contract governance

An encoding error can occur before a valid String exists. The system should not attempt decoding under another charset just to echo that entire data into error responses or logs.

Observability metadata may include error code, route, bounded bytes read, correlation ID, and rejection layer. Never log raw credentials, sensitive bodies, or unbounded binary data. If byte samples are needed for investigation, enforce a separate policy on access permissions, size caps, and retention.

Client responses should use stable error codes. The HTTP adapter defines status mappings for media type errors, oversized bodies, bad encoding, and invalid field data. Do not let decoder exceptions or stack traces become default public responses.

Encoding contracts must be managed alongside each entry path's schema. Moving from "auto-fix bad bytes" to "reject" may expose legacy clients sending malformed data; that warrants rollout planning and monitoring, not continuing to treat altered data as intact.

If the same data is used for duplicate checks, signing, hashing, or identity linking, specify precisely which operations use raw bytes and which use post-parse or normalized values. Those decisions belong to the protocol and data model, not inferred from a shared String helper.

## 12. Requirements to avoid

| Vague requirement | Verifiable phrasing |
| --- | --- |
| "The system uses UTF-8" | Specify each byte boundary, accepted charsets, decoder, and error policy |
| "Decode until the string is clean" | Each representation layer has an owner and protocol-defined pass count |
| "Seeing a replacement char means bad bytes" | Decoder reports errors on raw bytes; field policy for `U+FFFD` is evaluated separately |
| "All names max 80 characters" | Specify unit and counting timing before or after normalization |
| "Valid UTF-8 means safe data" | Separate encoding, parsing, schema, business rules, authorization, and point-of-use controls |
| "Normalize all data before use" | Select per-field policies; respect signature and token protocols |
| "The framework handles everything" | Verify actual settings and flows neither substitute bad bytes nor double-decode |

Encoding validation protects consistency between received data, validated data, and used data. A sound specification explicitly defines every representation layer, error policy, and enforcement point so downstream security controls can rely on a uniformly understood value.
