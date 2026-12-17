# UTF-8 and Handling Invalid Byte Sequences

## Objectives and Scope

UTF-8 is a way of encoding Unicode values into byte sequences. Data passing through HTTP, files, message queues, databases, or logs is typically transmitted as bytes; the application must decode them using the right encoding before processing text. A byte sequence that is invalid under UTF-8 does not represent valid UTF-8 text. If components in a system interpret or alter that byte sequence in different ways, input validation, authorization, routing, and logging can become inconsistent.

This lesson belongs to the **Unicode and Encoding** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain focuses on designing controls for untrusted data entering and leaving the application; distinguishing input validation, canonicalization, sanitization, and output encoding by context such as HTML, JavaScript, URL, or JSON. Handling UTF-8 properly is a foundational step to avoid discrepancies during string inspection, reduce injection/XSS risks, and prevent data leakage or spoofing across APIs, files, and logs.

In this lesson, you need to grasp three main points:

- UTF-8 encodes a Unicode scalar value into one to four bytes according to defined patterns.
- Malformed, truncated byte sequences or sequences representing forbidden code points must be detected; they must not be silently treated as valid text.
- The application must choose an explicit policy: reject invalid data at the trust boundary, or use a replacement character only in controlled display/recovery scenarios. Replacement must never alter identities, permissions, paths, or data used in security decisions.

## 1. Bytes, Characters, and Unicode

Computers store and transmit data as bytes. Text is a sequence of characters according to a character set; to convert text into bytes and vice versa, both sides must agree on an encoding. Unicode assigns code points to characters across many writing systems. UTF-8 is a Unicode encoding in which each Unicode scalar value is encoded into one to four bytes.

Three concepts need to be distinguished:

- **Byte**: an 8-bit unit of data with values from `0x00` to `0xFF`.
- **Unicode code point**: a code value from `U+0000` to `U+10FFFF`. Within this range lies the surrogate range `U+D800` to `U+DFFF`, which are not Unicode scalar values and cannot be directly encoded into valid UTF-8.
- **Unicode scalar value**: a code point outside the surrogate range. These are the values that UTF-8 encodes.

A character visible to a user may consist of multiple code points, such as a base letter and a combining mark. A single code point may also occupy multiple UTF-8 bytes. Therefore, the number of bytes, the number of code points, and the number of grapheme clusters (the unit closest to a user-perceived character) are not necessarily equal.

Examples:

| Character/value | Code point | UTF-8 bytes (hex) | Byte count |
| --- | --- | --- | --- |
| `A` | `U+0041` | `41` | 1 |
| Precomposed `é` | `U+00E9` | `C3 A9` | 2 |
| `€` | `U+20AC` | `E2 82 AC` | 3 |
| `😀` | `U+1F600` | `F0 9F 98 80` | 4 |

The letter `é` can also be represented by `U+0065` (`e`) followed by `U+0301` (combining acute accent). These two strings look similar but have different code points and bytes. This is a Unicode normalization issue, distinct from whether a byte sequence is valid UTF-8.

## 2. Valid UTF-8 Structure

UTF-8 uses leading bits to indicate the length of a sequence. Subsequent bytes in a multi-byte sequence must be continuation bytes, having the binary form `10xxxxxx` (hex from `80` to `BF`). Valid patterns are constrained as follows:

| Length | First byte | Second byte | Remaining bytes |
| --- | --- | --- | --- |
| 1 byte | `00`–`7F` | — | — |
| 2 bytes | `C2`–`DF` | `80`–`BF` | — |
| 3 bytes | `E0` | `A0`–`BF` | third byte `80`–`BF` |
| 3 bytes | `E1`–`EC`, `EE`–`EF` | `80`–`BF` | third byte `80`–`BF` |
| 3 bytes | `ED` | `80`–`9F` | third byte `80`–`BF` |
| 4 bytes | `F0` | `90`–`BF` | third and fourth bytes `80`–`BF` |
| 4 bytes | `F1`–`F3` | `80`–`BF` | third and fourth bytes `80`–`BF` |
| 4 bytes | `F4` | `80`–`8F` | third and fourth bytes `80`–`BF` |

Special restrictions prevent certain invalid representations:

- Leading bytes `C0` and `C1` are disallowed. They could create overlong representations for ASCII characters if accepted by a decoder.
- For a sequence starting with `E0`, the second byte must be `A0` or higher to exclude overlong representations of code points that can be encoded with fewer bytes.
- For a sequence starting with `ED`, the second byte must not exceed `9F`, in order to exclude the surrogate range `U+D800`–`U+DFFF`.
- For a sequence starting with `F0`, the second byte must be `90` or higher to exclude overlong representations.
- For a sequence starting with `F4`, the second byte must not exceed `8F`, so that the code point does not exceed `U+10FFFF`.
- Leading bytes from `F5` to `FF` are invalid in UTF-8.

These constraints give every Unicode scalar value a single valid UTF-8 encoding. A strict decoder must not accept sequences that look roughly right but violate the restrictions above.

## 3. Types of Invalid Byte Sequences

A decoder must detect at least the following error categories:

| Error category | Byte example (hex) | Why it is invalid |
| --- | --- | --- |
| Standalone continuation byte | `80` or `BF` | No leading byte to start a multi-byte sequence. |
| Forbidden leading byte | `C0`, `C1`, `F5`, `FF` | Cannot start a valid UTF-8 sequence. |
| Missing continuation byte | `E2 82` at end of input | Three-byte sequence is missing its third byte. |
| Invalid subsequent byte | `E2 28 A1` | `28` is not in `80`–`BF`. |
| Overlong encoding | `C0 AF` or `E0 80 AF` | A value is represented using more bytes than the minimum or violates special bounds. |
| Surrogate encoding | `ED A0 80` | Sequence attempts to represent a code point in the surrogate range. |
| Beyond Unicode limit | `F4 90 80 80` | Decoded value would be greater than `U+10FFFF`. |
| Undefined leading byte | `F8 88 80 80 80` | Leading byte pattern does not belong to modern UTF-8. |

For example, `E2 82` is incomplete if the data stream still continues. If it is at the end of a body or file, it is a truncated sequence and must be handled as an error according to policy. This distinction is critical when reading streams: network chunk boundaries are not necessarily character boundaries.

### 3.1. Overlong Encoding

Overlong encoding is encoding a code point with more bytes than the minimum required. UTF-8 forbids this. For example, `/` has code point `U+002F` and its correct encoding is the byte `2F`; a multi-byte representation such as `C0 AF` must be rejected.

If one layer accepts overlong encodings while another only accepts standard UTF-8, the two layers can view the same byte sequence as different data. This is especially dangerous when one layer inspects paths, separators, or resource names while a downstream layer decodes according to different rules.

### 3.2. Surrogates and Out-of-Range Code Points

UTF-16 uses surrogate pairs to represent certain code points outside the Basic Multilingual Plane. Standalone surrogate code units are not Unicode scalar values. UTF-8 encodes scalar values directly, not standalone surrogates. Therefore, byte sequences corresponding to `U+D800` or `U+DFFF` are not valid UTF-8.

The upper bound of Unicode is `U+10FFFF`. A four-byte sequence may structurally resemble UTF-8, but if it decodes to a value above this limit it must be rejected. Never accept an out-of-range value and then truncate or wrap it into another code point.

### 3.3. NUL Byte and Control Characters

The byte `00` is valid UTF-8 for `U+0000` (NUL). Many other control characters also have valid UTF-8 encodings. Therefore, **valid UTF-8 does not mean application-acceptable data**.

If a filename, username, header, or log field disallows NUL/newline/control characters, reject them via field-semantic validation after decoding. Do not label them as invalid UTF-8 byte sequences. Separating encoding errors from validation errors keeps policies accurate and prevents missing dangerous characters that are valid in terms of encoding.

## 4. How a Decoder Should Handle Errors

A decoder can operate under two common policies:

- **Strict/fatal decoding**: when encountering an invalid byte sequence or a truncated sequence at the end of input, raise an error and do not return decoded text as if the entire input were valid.
- **Replacement decoding**: replace a portion of malformed data with the Unicode Replacement Character `U+FFFD` (`�`) and continue decoding the remainder.

Replacement is useful for log viewers, diagnostic pages, or UIs that need to display corrupted data without crashing. However, it loses original byte information and can cause multiple distinct byte sequences to turn into the same string containing `�`. Never use replacement decoding before checking identities, permissions, signatures, paths, lookup keys, or business decisions.

For input affecting security or officially persisted data, the default should be strict decoding and rejecting invalid requests/files/messages. If the product requires data recovery, clearly define where replacement is permitted, record the error state, and retain original bytes in quarantine when needed for investigation. Do not silently replace and continue processing as clean data.

### 4.1. Strict Decoding Example in JavaScript

`TextDecoder` by default may replace invalid bytes with `U+FFFD`. Set `fatal: true` so the decoder throws an error instead of silently replacing:

```ts
function decodeUtf8Strict(bytes: Uint8Array): string {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  try {
    return decoder.decode(bytes);
  } catch {
    throw validationError("invalid_utf8");
  }
}
```

This illustrative snippet should be called before parsing content into business data. For JSON, pass the strictly decoded string to the JSON parser; do not decode bytes using a different encoding when the request declares UTF-8.

### 4.2. Reading UTF-8 as a Stream

A UTF-8 sequence can be split across two chunks. For example, the three bytes `E2 82 AC` represent `€`, yet the first chunk may end after `E2 82` while the next chunk contains `AC`. Do not conclude the first chunk is invalid merely because it ends with an incomplete sequence.

A streaming decoder retains the incomplete trailing bytes for the next chunk. When the stream ends, the decoder must be flushed; if incomplete bytes remain, a strict decoder must report an error.

```ts
async function consumeUtf8(chunks: AsyncIterable<Uint8Array>) {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  try {
    for await (const chunk of chunks) {
      const textPart = decoder.decode(chunk, { stream: true });
      await consumeTextPart(textPart);
    }

    // End of stream: detect truncated sequence at the end.
    const finalPart = decoder.decode();
    if (finalPart.length > 0) await consumeTextPart(finalPart);
  } catch {
    throw validationError("invalid_or_truncated_utf8");
  }
}
```

`consumeTextPart` is a function that processes data chunk by chunk. If business logic requires the full text to parse a structure, add size limits and bounded buffering. Streaming avoids assembling the entire payload in RAM, but it does not eliminate the requirement to check sequences at stream end.

### 4.3. Avoiding Different Decoders Across Layers

Do not let the gateway, framework, business library, and database decode the same byte sequence independently under different policies. One layer may reject it, another may replace it with `U+FFFD`, and another may fall back to the OS default encoding. As a result, validation may inspect one value while the final operation uses another.

Establish a single clear decoding point at the ingestion boundary, use the declared encoding, perform strict decoding, and pass the decoded string through subsequent layers. Do not re-decode an already decoded string, do not try multiple encodings until the text looks "readable", and do not switch back and forth between UTF-8/Latin-1/Windows-1252 depending on the environment.

## 5. Choosing the Right Encoding at the Data Boundary

Before decoding, determine the encoding required by the protocol or format:

- For JSON exchanged between systems, use UTF-8 as specified by JSON. Do not guess encoding from content when the request is declared as JSON.
- For HTTP text or HTML, follow the charset defined by the media type and application configuration; producer and consumer configurations must agree.
- For file imports, specify the supported encoding in the upload contract or file format. If only UTF-8 is supported, reject files with invalid bytes instead of falling back to the system encoding.
- For message queues, the schema/contract must specify whether the payload is UTF-8 text, UTF-8 JSON, or binary data; do not assume every message is a string.
- For binary data such as images or PDFs, do not decode the entire payload as UTF-8. Use a format-specific parser and decode only text fields according to the encoding defined by the format.

Do not trust a client-supplied `charset` header if the endpoint only supports one fixed encoding. Match the charset against the endpoint's allowlist, reject unsupported charsets, and apply the appropriate parser. If the system supports multiple charsets for file imports, each option must be explicitly declared and validated; do not use arbitrary heuristics to guess.

The UTF-8 Byte Order Mark (BOM) is the sequence `EF BB BF` that may appear at the start of some files. The format and protocol must specify whether BOM is accepted and whether the decoder treats it as an encoding signature or content character. Do not strip BOM-like bytes in the middle of data or alter content without a rule.

## 6. UTF-8, Canonicalization, and Validation

UTF-8 decoding and Unicode normalization are two separate steps:

1. **Decode**: turn a valid UTF-8 byte sequence into a Unicode string.
2. **Canonicalization/normalization**: when business logic requires it, convert equivalent representations into a uniform form, such as Unicode NFC.
3. **Validation**: check length, character set, grammar, value range, and business rules on the determined representation.
4. **Authorization**: verify whether the actor is permitted to use the value on the specific resource.
5. **Output encoding**: when outputting data, encode according to the target context such as HTML, URL, or JSON.

Do not normalize raw bytes before decoding. Nor should normalization be used in place of UTF-8 validation: a string cannot be normalized properly unless the input byte sequence has been decoded under a deterministic rule.

### 6.1. Unicode Normalization

Unicode allows certain characters to be represented either as a precomposed code point or as a base character plus combining marks. NFC generally converts combinable sequences into precomposed form; NFD decomposes them into base characters and marks. Two strings may be canonically equivalent yet have different UTF-8 bytes.

If usernames, lookup keys, or resource names require consistent comparison, specify a normalization form and apply it before uniqueness checks, lookups, and storage. Apply the same rule across every service. Do not normalize passwords or data where exact bytes are part of the meaning unless the protocol requires it.

Normalization does not solve every case of visually similar characters. Confusable characters from different scripts can still have distinct code points after NFC. For sensitive identifiers, a dedicated script/confusable policy may be needed; do not alter characters automatically in free-form content.

### 6.2. Post-Decode Checks

After strict decoding, apply field-specific validation:

- Filenames: enforce length limits, reject NUL and disallowed control characters, canonicalize the path using OS APIs, and verify it resides within the allowed root directory.
- Usernames: normalize according to the identifier policy, check grammar, uniqueness, and permissions; never use replacement-decoded strings as keys.
- Headers: reject disallowed control characters and use response header APIs rather than string concatenation.
- HTML content: if rich text is allowed, use an allowlist-based HTML sanitizer; when rendering, still encode for the exact context.
- Logs: escape newlines/control characters, use structured fields, and redact sensitive data.

Valid UTF-8 does not make a string safe for HTML, JavaScript, URL, SQL, or shell. Context-appropriate output encoding and safe APIs must still be applied at the point of use.

## 7. Security Risks of Inconsistent UTF-8 Handling

### 7.1. Interpretation Discrepancies Between Proxy and Application

If a proxy, web server, and application have different decoding policies, a string can pass checks at an earlier layer and be interpreted differently at a later layer. For paths, queries, or resource names, this discrepancy can affect routing, access control, or cache keys.

Mitigations:

- Support only protocol-allowed encodings and configure charsets explicitly.
- Reject invalid byte sequences at the boundary before making routing or authorization decisions based on the value.
- Decode exactly once; do not let downstream layers re-decode percent-encoding or byte sequences.
- Use the same canonical representation for validation, authorization, cache keys, and data queries.
- Test malformed sequences along the full path from gateway to application and storage.

### 7.2. Overlong Encoding and Separators

Overlong encoding has historically caused discrepancies between lenient and strict decoders. One component might fail to recognize a separator in the byte sequence, whereas another decodes it into that character. Modern UTF-8 must reject overlong sequences; do not implement custom decoders that permit them.

Do not use byte replacement or simple string filtering to handle this case. Use a standard, up-to-date, strict decoder and test against known malformed byte sequences.

### 7.3. Replacement Characters Altering Keys

If a decoder replaces invalid bytes with `U+FFFD`, two different byte inputs can produce the same string after replacement. This can cause collisions when that string is used as a username, cache key, filename, or lookup key. Therefore, replacement decoding is only suitable for controlled display/recovery; identity data and permission-decision data must be rejected when encoding is invalid.

### 7.4. Log Forging and Data Leakage

Malformed byte sequences or control characters may be rendered differently by log tools. A value containing a newline can masquerade as a new log entry; a Unicode string may display content that looks different from its actual bytes. Logs must preserve field boundaries using a structured logger, escape control characters, and omit tokens, cookies, passwords, or sensitive payloads.

If original bytes must be preserved to investigate encoding errors, store them in quarantine with explicit access controls, retention periods, and size limits. Do not write raw bytes directly to terminals/logs because they may contain control sequences or sensitive data.

## 8. Safe UTF-8 Request Handling Example

An endpoint receiving UTF-8 JSON can follow this flow:

```text
1. Gateway limits body size and accepts only supported media types/charsets.
2. Application reads bytes with an overall limit, without relying solely on Content-Length.
3. Strict UTF-8 decoder validates the entire byte sequence.
4. JSON parser parses the decoded string; schema validator checks types and allowed fields.
5. Canonicalization is applied according to each field's policy.
6. Authorization checks the actor and target resource.
7. Data is persisted via appropriate APIs/parameterized queries.
8. Response is serialized as UTF-8 JSON; logs use structured fields and redaction.
```

Node.js/TypeScript example where the body has already been size-limited at the read layer:

```ts
async function parseJsonUtf8(bytes: Uint8Array) {
  let text: string;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw httpError(400, "invalid_utf8");
  }

  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    throw httpError(400, "invalid_json");
  }

  return validateRequestSchema(value);
}
```

`httpError` and `validateRequestSchema` are illustrative functions. The body must be size-limited before converting to `Uint8Array`; if the framework already decodes the request, verify the framework's decoder policy and configure strict mode accordingly. Do not read an unbounded body only to validate UTF-8 afterward.

## 9. Testing Byte Sequences and Decoders

Tests should run against actual byte arrays, not just strings constructed in source code, because the runtime may automatically encode strings into valid UTF-8 before the test runs. A minimum test suite includes:

- Valid one-, two-, three-, and four-byte UTF-8; check minimum and maximum boundary values of each form.
- Standalone continuation bytes and forbidden leading bytes.
- Sequences missing the second, third, or fourth byte.
- Misplaced continuation bytes or an ASCII byte appearing in the middle of a multi-byte sequence.
- Overlong encodings, surrogate sequences, and code points greater than `U+10FFFF`.
- Valid sequences split across two chunks; verify the streaming decoder preserves state and decodes accurately.
- Sequences truncated at the end of a stream; verify the strict decoder's flush step reports an error.
- UTF-8-valid NUL bytes, newlines, and control characters; verify field validation handles them under its own policy.
- BOM at the beginning of a file and BOM appearing in other positions; verify behavior matches the contract.
- Multilingual data, emoji, NFC/NFD, and combining characters; verify length limits and normalization.

Example byte test cases (hex):

| Input | Strict decoder expectation |
| --- | --- |
| `41` | Accept, result `A`. |
| `C3 A9` | Accept, result `é`. |
| `E2 82 AC` | Accept, result `€`. |
| `F0 9F 98 80` | Accept, result `😀`. |
| `80` | Reject standalone continuation byte. |
| `C0 AF` | Reject forbidden leading byte/overlong. |
| `E2 82` at end of stream | Reject truncated sequence. |
| `E2 28 A1` | Reject invalid continuation byte. |
| `ED A0 80` | Reject surrogate encoding. |
| `F4 90 80 80` | Reject out-of-range code point. |

Integration tests must verify that the same payload receives one consistent interpretation across the gateway, framework, and application. Specifically test routes, cache keys, filenames, authorization, and logs—not just that the decoder throws the expected exception.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using default decoder that replaces invalid bytes | Identifier data or keys can be silently altered. | Use strict decoding for business and security inputs. |
| Relying on OS default encoding | Results differ across deployment environments. | Explicitly specify UTF-8 or the protocol-allowed encoding. |
| Writing a custom decoder or allowing overlong sequences | May interpret differently from proxies, frameworks, and standard libraries. | Use a standard, up-to-date, strict decoder. |
| Checking each chunk independently | Valid sequences split across chunks are falsely rejected or mishandled. | Use a stateful streaming decoder and flush at the end. |
| Failing to flush decoder at end of stream | Truncated sequences at the end go undetected. | Call the finalization/flush step and handle errors. |
| Decoding or normalizing multiple times | Validated value differs from the value actually used. | Establish one decoding point and a uniform canonical representation. |
| Confusing valid UTF-8 with valid input | NUL/control characters can still cause issues at fields or sinks. | Perform semantic validation after decoding. |
| Using replacement for username/path/authorization | Multiple byte sequences can collapse into the same value. | Reject invalid encoding for identity data and security decisions. |
| Logging raw bytes or malformed content | Can cause log/terminal injection and data leakage. | Escape, structure logs, redact, and quarantine original bytes. |

## 11. Review Checklist

- [ ] The protocol or file format explicitly defines supported UTF-8/charset.
- [ ] Request bodies and files are size-limited before reading/decoding.
- [ ] A standard decoder is used at one clear boundary; business inputs use strict/fatal mode.
- [ ] The decoder rejects standalone continuation bytes, forbidden leading bytes, invalid sequences, overlong encodings, surrogates, and out-of-range code points.
- [ ] Streaming decoders preserve sequences across chunk boundaries and flush to detect trailing truncation.
- [ ] No automatic fallback to system encoding or trial decoding across multiple encodings until text looks readable.
- [ ] Decoding happens once; normalization is applied separately per field policy.
- [ ] Validation distinguishes UTF-8 errors from control characters or business-invalid values.
- [ ] Identity data, paths, keys, and authorization inputs are rejected on invalid encoding; never replaced with `U+FFFD`.
- [ ] Outputs are encoded per context; logs escape control characters and redact secrets.
- [ ] Byte-level tests exist for valid, invalid, truncated, chunk-boundary, BOM, NUL, and Unicode normalization cases.
- [ ] Gateway, framework, and application layers interpret the same payload under a single policy.

## Conclusion

UTF-8 is valid only when byte sequences follow the structure and bounds of Unicode scalar values. Decoders must detect invalid continuation bytes, incomplete sequences, overlong encodings, surrogates, and values exceeding `U+10FFFF`. For business data, identities, or security decisions, strict decoding and rejecting malformed inputs is the safe choice; the replacement character should only be used for controlled display or recovery. Even after decoding, separate canonicalization, validation, authorization, and context-specific output encoding remain necessary. A consistent UTF-8 policy from gateway through application, storage, and logs avoids interpretation mismatches and reduces the risk of injection, spoofing, or data leakage.
