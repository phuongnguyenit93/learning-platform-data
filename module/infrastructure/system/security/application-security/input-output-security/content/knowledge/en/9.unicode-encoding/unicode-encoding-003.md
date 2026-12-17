# Null Bytes, Control Characters, and Bidi Marks

Null bytes, control characters, and bidirectional control characters (commonly called bidi marks) can cause a value to be interpreted differently from how a user, a validator, or another layer perceives it. They appear in Unicode strings, decoded requests, filenames, headers, logs, terminals, and source code. A single invisible byte or code point can cause string truncation, spoofed records, altered display order, or disagreements between two systems over the value being processed.

Applications must control these characters according to context. One should not strip all control characters from every text field: newlines, tabs, combining marks, and certain formatting characters may be needed for valid content. Identify the field type, parser, and point of use; reject, preserve, or represent characters under that field's specific policy.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish null bytes, control character groups, and Unicode bidirectional controls.
- Identify risks when data is decoded or passed through native APIs, filesystems, headers, logs, or terminals.
- Design per-field handling rules instead of stripping characters generically.
- Detect cases where NUL causes string truncation or makes layers validate one value while using another.
- Prevent CR/LF log injection, header injection, and unintended terminal control.
- Display and review bidi controls safely to reduce filename, log, and source code spoofing risks.
- Write tests for inputs containing invisible characters, invalid encodings, and cross-layer interactions.

## 1. Identifying the Three Character Groups

### Null Byte

A null byte is a byte with value 0x00. In Unicode, it corresponds to code point U+0000, commonly called NUL. When a string is UTF-8 encoded, U+0000 is represented as a single byte 0x00.

Some modern APIs and libraries track string length explicitly and can hold embedded NULs. However, many C-style native APIs use NUL-terminated strings to mark the end of a string. If a string containing an embedded NUL is passed to such an API, everything after the NUL may be ignored.

Illustrative example:

~~~text
Application value: report.pdf<NUL>.exe
C API may see: report.pdf
~~~

If a validator checks the full string and sees a trailing `.exe` extension, while a storage layer or another library only sees `report.pdf` before the NUL, the two layers can reach different decisions. Conversely, a filter that only checks up to the NUL may miss the suffix used by another layer.

Not every environment handles strings like C. Risks arise at boundaries between string representations, libraries, runtimes, or operating systems; therefore, inspect how data is actually passed to downstream APIs.

### Control Characters

Control characters are characters that perform control functions rather than rendering as ordinary text. The C0 group covers U+0000 through U+001F; the C1 group covers U+007F through U+009F. Common examples include:

| Character | Code point | Common impact |
|---|---|---|
| NUL | U+0000 | Terminates strings in C APIs; forbidden in filenames or certain APIs |
| TAB | U+0009 | Inserts tab spacing; can misalign columns in logs or tabular data |
| LF | U+000A | Line feed; can forge additional log entries |
| CR | U+000D | Carriage return; can overwrite or spoof displayed lines |
| ESC | U+001B | Begins terminal control escape sequences |
| DEL | U+007F | Delete control character |
| NEL | U+0085 | Next Line under some text conventions |

CR and LF carry special significance in HTTP headers and line-oriented logs. ESC can initiate ANSI escape sequences that control a terminal—changing colors, moving the cursor, or triggering terminal-supported behaviors. TAB can distort display columns. The fact that a character is invisible does not mean it is harmless.

### Bidirectional Controls and Bidi Marks

The Unicode Bidirectional Algorithm enables mixing left-to-right (LTR) and right-to-left (RTL) scripts, such as Vietnamese or English alongside Arabic and Hebrew. Certain code points set directionality or isolate text segments so they render properly. Directional formatting characters typically have no visible glyph.

Code points to recognize include:

| Code point | Name | Role |
|---|---|---|
| U+061C | ARABIC LETTER MARK (ALM) | Arabic directional mark |
| U+200E | LEFT-TO-RIGHT MARK (LRM) | Left-to-right directional mark |
| U+200F | RIGHT-TO-LEFT MARK (RLM) | Right-to-left directional mark |
| U+202A | LEFT-TO-RIGHT EMBEDDING (LRE) | Starts an LTR embedding region |
| U+202B | RIGHT-TO-LEFT EMBEDDING (RLE) | Starts an RTL embedding region |
| U+202C | POP DIRECTIONAL FORMATTING (PDF) | Ends an embedding/override region |
| U+202D | LEFT-TO-RIGHT OVERRIDE (LRO) | Forces LTR display direction |
| U+202E | RIGHT-TO-LEFT OVERRIDE (RLO) | Forces RTL display direction |
| U+2066 | LEFT-TO-RIGHT ISOLATE (LRI) | Isolates an LTR segment |
| U+2067 | RIGHT-TO-LEFT ISOLATE (RLI) | Isolates an RTL segment |
| U+2068 | FIRST STRONG ISOLATE (FSI) | Selects direction based on first strong character |
| U+2069 | POP DIRECTIONAL ISOLATE (PDI) | Ends an isolate region |

Embedding and override characters like RLO can make the visual display order differ from the underlying code point order. Attackers can exploit this to make filenames, extensions, or code snippets look different from the actual string. This is a form of visual spoofing via directional control, sometimes referred to as Trojan Source when applied to source code.

Not every character in the Unicode format category is a bidi control. Zero Width Joiner (ZWJ), Zero Width Non-Joiner (ZWNJ), and certain other formatting characters serve legitimate roles in writing systems, emoji, or character shaping. Do not equate every invisible character with a malicious character.

## 2. Why Invisible Characters Skew Controls

A pipeline typically spans multiple components: proxy, router, framework, parser, validator, business logic, database, native libraries, and OS. Each component may use its own representation and processing rules.

Typical scenarios:

- A validator checks a string containing NUL, while a native API truncates it at the NUL.
- A gateway rejects CR/LF in headers, yet an application layer builds headers by concatenating unvalidated data.
- Logs write a string containing CR/LF as multiple lines, making a forged event look like a real log entry.
- A terminal interprets an ESC sequence inside a username or error message.
- A reviewer views a filename containing a bidi override and misreads its extension.
- A filter strips ASCII control characters while missing functionally equivalent Unicode code points.
- One layer replaces invalid encodings with U+FFFD while another rejects them; the two layers compare different values.

Therefore, enforce controls after format-specific parsing and decoding, and identify how each sink consumes the value. Never allow a layer to silently alter a string after validation.

## 3. NUL and String Truncation Bugs

### Where Can NUL Enter?

NUL can arrive through many paths:

- JSON strings using Unicode escapes such as `\u0000`. Raw control bytes inside JSON strings are invalid syntax, but a valid escape can produce U+0000 after parsing.
- URL-encoded forms containing `%00`; a form parser may decode it to a NUL byte or U+0000 depending on charset handling.
- Multipart fields or file metadata containing NUL bytes in the payload.
- Queue messages, imported files, or legacy integrations carrying NUL.
- Data converted from binary to string without explicit rules.

Do not merely search for literal backslash-and-zero text. Inspect the value after the parser decodes it, because the wire representation differs from the in-memory value.

### Risks at API Boundaries

Suppose an application receives a filename, validates the entire name, and then calls a native library to open the file. If the native library uses C strings, a NUL can truncate the name. Similarly, an API checking a username and an API storing it may not treat string length the same way.

Handling principles:

1. Identify which fields may contain NUL under the contract.
2. For identifiers, filenames, paths, headers, and fields passed as system parameters, generally reject NUL immediately after parsing/decoding.
3. For binary content, keep data in an explicit-length byte buffer; do not convert it to C strings or text strings unnecessarily.
4. When calling native APIs, use length-aware APIs or verified wrappers; do not rely on strings that may be truncated.
5. Verify that the value actually used to open a file, query, or route is the exact value that was validated.

Do not strip NUL and continue as if the original request were normal. Stripping can collapse two distinct IDs into the same ID or make the validated value differ from what the sender supplied. For sensitive fields, rejecting and recording an appropriate event is usually safer.

### Example NUL Check

~~~text
decodedName = parseAndDecodeFilename(part)

if containsCodePoint(decodedName, U+0000):
    reject("invalid_filename")

validatedName = validateFilenamePolicy(decodedName)
storageKey = generateServerSideStorageKey()
storeFile(storageKey, stream)
~~~

This example illustrates rejecting NUL in filenames and not using client-supplied names as storage paths. The file is stored under a server-generated storage key. If an application has a text field that legitimately requires preserving NUL as data, the format and every API must support it end-to-end.

## 4. Control Characters in Headers, Logs, and Terminals

### HTTP Headers and Response Metadata

HTTP field values restrict allowed characters. CR and LF in client-controlled data can enable response splitting or header injection if an application concatenates strings directly into headers. NUL and other control characters may also be handled differently across servers, proxies, or libraries.

Do not construct headers via string concatenation:

~~~text
responseHeader = "Content-Disposition: attachment; filename=" + userFilename
~~~

Use dedicated framework/API helpers to build `Content-Disposition` and encode filenames according to standards. If a header value originates from user input, apply a field-specific allowlist and reject CR, LF, NUL, and forbidden characters. Do not assume HTML escaping protects HTTP headers.

Routing headers, cookies, `Location`, filenames, and security metadata must be constructed from validated values. Redirect URLs still require scheme/host validation under policy; header encoding does not prevent open redirects.

### Log Injection

Text-based logs typically use newlines to delimit records. If a user can supply CR or LF, they can split one event across multiple lines or inject text resembling authentic system logs.

Example:

~~~text
username = "alice"
log("login failed for " + username)
~~~

If `username` contains a newline followed by a forged entry, line-oriented logs can be corrupted structurally. Better practices:

- Use structured logging, passing `username` as a data field rather than concatenating it into the log message.
- Ensure the log sink encoder serializes strings properly according to JSON or the structured format in use.
- If plain-text logging is unavoidable, escape or represent control characters visibly, such as `U+000A` or `\n`.
- Never log tokens, passwords, cookies, authorization headers, or full payloads.
- Keep request IDs and trusted metadata separate from client-supplied content.

Structured logging reduces line-forging risk, but still requires a compliant serializer and a safe log viewer. A log viewer may render control or bidi characters misleadingly; when reviewing raw data, code point visibility is necessary.

### Terminals and Consoles

ESC can initiate ANSI sequences. If a username, filename, or error message is printed directly to a terminal, control sequences can change colors, move the cursor, clear content, or trigger terminal actions depending on the environment.

Do not print untrusted data directly to terminals in admin tools or CI pipelines. Use a logger/terminal library that escapes control sequences, or convert control characters to a visible form. Do not filter only ESC; account for the entire set of control characters and formatting characters hazardous to the viewer.

## 5. Bidi Marks and Directional Spoofing

### Storage Order vs. Display Order

Unicode stores strings in code point order. The bidi algorithm determines how RTL and LTR segments are rendered. A string can be stored with exact bytes yet render in a misleading order if it contains override or embedding controls.

Illustrative example of a filename that may contain RLO:

~~~text
report[U+202E]fdp.exe
~~~

When a renderer processes RLO, the characters following it can be displayed in reverse order, making the extension appear different from its actual sequence. This example uses `[U+202E]` notation to represent the code point without inserting an actual control character into the document.

Attackers can apply similar techniques to uploaded filenames, package names, branch names, commit messages, logs, or source code. A reviewer may see an apparently benign string while the real extension or operator order differs.

### Not All RTL Text Is Malicious

A multilingual application may need to render Arabic or Hebrew text alongside numbers, URLs, or Latin names. LRM, RLM, and isolates can be necessary to preserve sensible visual ordering. Stripping all bidi controls from all text can break legitimate content or distort rendering.

Classify by field type:

| Field type | Usually appropriate policy |
|---|---|
| IDs, key usernames, order codes, package names | Usually reject bidi overrides/embeddings; allow only characters required by contract |
| Filenames or extensions | Strictly restrict bidi controls; display safe names and verified extensions separately |
| Source code, variable names, policy configs | Forbid or require special review for bidi controls; display code points in review tools |
| Multilingual free-form text | May need certain marks/isolates; apply Unicode profile rules and provide formatting-character inspection |
| Logs and audit records | Do not render hidden controls; escape and provide code point representation during investigations |

For identifiers and names used in policies, bidi controls should generally be rejected to keep representations easy to compare. For free-form content, a necessary subset may be permitted, provided the renderer displays them accurately, isolates text spans, and offers a way to detect formatting characters.

### Isolates vs. Embeddings/Overrides

The isolates U+2066 through U+2069 were designed to isolate a text span from the directional influence of surrounding text. They are generally preferable to older embeddings/overrides when mixing RTL and LTR. However, applications should not arbitrarily inject isolates into stored data; let the renderer or an appropriate bidi library handle them by context.

RLO/LRO and embedding controls can alter visual ordering more broadly. For source code, identifiers, and filenames, inspect and generally reject these controls. Many code review tools provide warnings for invisible bidi characters; enable and use them in review workflows.

## 6. Safe Unicode Decoding and Validation

### Choose Explicit Encoding

For text APIs, UTF-8 is the common choice. Declare the charset explicitly when required by the protocol and use a strict decoder. Never guess encoding from content and silently convert.

Invalid UTF-8 can include:

- Truncated byte sequences.
- Misplaced continuation bytes.
- Overlong encodings of code points.
- Encodings of surrogate code points.
- Values exceeding U+10FFFF.

A strict decoder should reject invalid sequences. If the system must display malformed external content, the replacement character U+FFFD may be used under a clear policy, but replaced strings must not be used as IDs, account names, paths, or policy inputs because multiple byte inputs can converge to the same replaced string.

For UTF-16, handle surrogate pairs properly and reject unpaired surrogates when the contract requires valid Unicode scalar values. Do not assume code unit count equals code point count or user-perceived character count.

### Distinguish Bytes, Code Points, and Grapheme Clusters

A UTF-8 string may use multiple bytes for one code point. A visible character may consist of multiple code points, such as a base letter plus combining marks or a ZWJ-joined emoji. Therefore:

- Enforce byte limits to bound transmission and storage resources.
- Enforce code point or grapheme cluster limits for UX and business purposes.
- Never truncate strings arbitrarily in the middle of a UTF-8 sequence or surrogate pair.
- Never treat byte count as visible character count.
- Never treat the fact that a string is a single grapheme as proof that it is safe.

### Unicode Categories and Properties

Unicode properties can be used to detect control and format characters, provided the policy is understood:

- General Category `Cc` comprises control characters.
- General Category `Cf` comprises format characters, including many bidi controls as well as legitimate characters like ZWJ and ZWNJ.
- `Bidi_Class` and other bidi properties help identify directional roles.
- `Default_Ignorable_Code_Point` may cover characters invisible in some contexts, though not every such character should be stripped.

Do not use a blanket regex like "strip all non-printable characters" across every field. Use the Unicode database or an up-to-date library, and apply per-field allowlists/blocklists.

## 7. Policies by Data Type

A sound handling policy starts from field semantics and sinks:

| Field | NUL | Control characters | Bidi controls |
|---|---|---|---|
| UUID/integer ID | Reject | Reject | Reject |
| Username/account key | Reject | Reject | Usually reject; define explicit Unicode profile |
| Stored filename | Reject; do not use as path | Reject characters forbidden by filesystem/headers | Usually reject or display warning/code point representation |
| HTTP header value | Reject | Reject CR/LF and all protocol-forbidden characters | Omit from headers unless required by protocol |
| Log field | Escape/safe representation or reject per schema | Escape controls and structure per serializer | Escape or show code points in viewer |
| Free-form text | Allow only if format and all sinks explicitly support it | Allow necessary set such as tab/newline per policy | May allow necessary marks; control overrides and display |
| Source code/policy config | Reject | Reject outside permitted syntax | Warn strongly or reject invisible bidi controls |

This table is a starting point, not a universal rule for every product. A free-form text field needs newlines; an account name generally does not. Policies should specify allowed code points or Unicode properties and be re-verified when upgrading Unicode versions.

### Reject, Preserve, or Safe Representation

There are three distinct strategies:

1. **Reject:** Reject the request when a sensitive field contains forbidden characters. Suitable for IDs, usernames, filenames, or headers with strict contracts.
2. **Preserve:** Retain characters as-is when content fidelity is required and every parser/sink supports them. Suitable for multilingual text with well-defined rules.
3. **Escape for display:** Keep original data while rendering special characters visibly, such as `[U+000A LF]` or `[U+202E RIGHT-TO-LEFT OVERRIDE]`. Suitable for logs, audits, review screens, and admin tools.

Never substitute an escaped string for the original data in business logic. Separate raw value, parsed value, validated value, and safe display representation where needed. Escaping for logs or UI is a presentation transformation; it must not alter an ID used for lookups.

## 8. Output Encoding Remains Essential

Rejecting NUL or bidi controls at input does not replace output encoding. Other valid characters can still carry syntactic meaning at sinks.

- **HTML:** Use auto-escaping templates or `textContent` for text content. Never pass untrusted strings to `innerHTML`.
- **JavaScript:** Avoid concatenating data into code. Pass data via JSON APIs and use DOM APIs; if embedding is unavoidable, use a serializer dedicated to the HTML/script context.
- **URL:** Parse the URL, validate scheme/host/path under policy, and encode URL components using standard APIs. Do not merely strip control characters and trust the URL.
- **JSON:** Use a standard serializer. The serializer encodes control characters per JSON syntax, yet the parsed value still requires an appropriate policy.
- **SQL:** Use parameterized queries. Do not concatenate control-character-filtered strings into SQL.
- **Shell:** Avoid shell command strings; pass arguments separately and validate against an allowlist.
- **HTTP headers:** Use header-building APIs; reject CR/LF and protocol-forbidden characters.
- **Log/terminal:** Use structured logging and control-sequence escaping; never print untrusted data directly to a terminal.

For example, a JSON serializer turns U+000A into a JSON escape, but once another system parses that JSON, it becomes a newline again. Thus, the serializer keeps JSON valid; it does not replace the receiving system's log or header policy.

## 9. Implementation Examples by Sink

### Username

Suppose a username serves as a login key and is compared case-insensitively under a chosen Unicode profile:

~~~text
decoded = decodeUtf8Strict(request.username)

if containsNul(decoded) or containsForbiddenControls(decoded):
    reject("invalid_username")

if containsBidiOverrideOrEmbedding(decoded):
    reject("unsupported_direction_control")

canonicalKey = canonicalizeUsernameAccordingToPolicy(decoded)
validateUsernameLengthAndSyntax(canonicalKey)
lookupAccountByCanonicalKey(canonicalKey)
~~~

In multilingual systems, specify which marks/isolates are accepted and how confusables are handled. Do not use the machine's locale-dependent lowercase as an identifier rule. Store the display form separately if preserving user-supplied casing/spelling is needed.

### Uploaded Filename

~~~text
originalName = parseMultipartFilename(part)

if containsNul(originalName) or containsForbiddenControls(originalName):
    reject("invalid_filename")

if containsBidiOverrideOrEmbedding(originalName):
    rejectOrRequireReview("ambiguous_filename")

verifiedType = inspectFileContent(part.stream)
storageKey = generateRandomStorageKey()
storeOutsideWebRoot(storageKey, part.stream)

saveMetadata(
    storageKey = storageKey,
    originalName = originalName,
    verifiedType = verifiedType
)
~~~

When displaying `originalName`, use text encoding and consider surfacing code points for bidi controls if policy permits retaining them. Never use `originalName` directly as a filesystem path or `Content-Disposition` value; use safe header APIs.

### Login Event Log

~~~text
logger.warn(
    event = "login_failed",
    requestId = requestId,
    username = safeLogField(username),
    reason = "invalid_credentials"
)
~~~

`safeLogField` should be implemented by a serializer or helper designed for the specific log format. It can escape CR/LF, NUL, ESC, and bidi controls so viewers cannot misread the record. Do not write a naive replace helper covering a few characters and reuse it across all log formats.

## 10. Testing and Observability

Tests must cover both wire values and post-parse/post-decode values. A test that only sends printable characters will miss NUL or bidi controls.

### Minimum Test Matrix

| Category | Test input | Expectation |
|---|---|---|
| Direct NUL | U+0000 in post-parse string | Rejected in disallowed fields; not truncated in downstream APIs |
| Encoded NUL | `%00` in form or `\u0000` in JSON | Detected per policy after decoding |
| Truncation | Valid prefix + NUL + suffix | Layers must not operate on two different values |
| CR/LF | CR, LF, and CRLF in username or log field | Cannot forge headers or log records |
| TAB | TAB in identifier field | Rejected if disallowed by schema; does not misalign logs |
| ESC | ANSI escape sequence in name or message | Viewer/terminal displays safely without executing control sequences |
| Bidi override | U+202E or U+202D in filename | Rejected, warned, or rendered as code points per policy |
| Bidi isolate | U+2066 to U+2069 in RTL text | Handled under multilingual policy; no blind blocklist |
| Valid Unicode | Combining marks, ZWJ in emoji or required scripts | Not falsely stripped by generic filters |
| Malformed encoding | Truncated, overlong, or surrogate UTF-8 | Strict decoder rejects in identity/policy fields |
| Long strings | Many control characters or huge Unicode strings | Resource-bounded before deep processing |

### Cross-Layer Verification

- Send the same request through gateway, framework, and endpoint to compare values after each parse step.
- Verify that the validator and native libraries receive the same length and exact string.
- Verify that loggers and log viewers escape control characters and bidi controls.
- Verify that browsers, admin pages, and review tools display filenames containing bidi characters recognizably.
- Test archives/file uploads whose entry names contain NUL, separators, or bidi controls.
- Re-run regression suites when upgrading runtimes or Unicode databases.

You may emit metrics counting rejected requests by character category, while avoiding logging raw payloads containing secrets or malicious strings. Use request ID, field type, code point category, and policy outcome to aid investigations.

## 11. Common Mistakes

| Anti-pattern | Why it is dangerous | Proper handling |
|---|---|---|
| Checking only byte 0x00 before decoding | NUL can appear after a parser decodes escapes | Check code points after parsing/decoding |
| Stripping NUL and continuing | Can merge two distinct values or alter IDs | Reject sensitive fields; preserve only when contract supports it |
| Assuming all string APIs are NUL-terminated | Modern runtimes may hold internal NULs, while native APIs truncate | Define semantics explicitly and use length-aware APIs |
| Stripping all non-printable characters | Breaks valid text, languages, and emoji | Apply per-field policies using Unicode properties |
| Filtering CR without LF or vice versa | Parsers and sinks may recognize either newline style | Use format-appropriate serializers and reject forbidden characters |
| Printing raw data to terminals | ESC can control the terminal | Escape control sequences |
| Treating all bidi marks as malicious | Can corrupt legitimate RTL text | Distinguish marks, embeddings, overrides, and isolates; apply per-field policy |
| Checking only the visually displayed extension | Bidi controls can make reviewers misread the real name | Surface code points and inspect the actual extension |
| Using output encoding instead of validation | Business-invalid values can still be accepted | Keep validation, authorization, and encoding independent |

## 12. Design and Code Review Checklist

- [ ] Endpoints declare explicit encoding and parsers; UTF-8 is decoded strictly for sensitive fields.
- [ ] NUL is checked after parsing/decoding, not only on raw bytes.
- [ ] ID, username, path, filename, and header fields have explicit control-character policies.
- [ ] NUL cannot cause one layer to truncate a string while another validates the full value.
- [ ] Binary data is kept in byte buffers and not arbitrarily converted to strings.
- [ ] CR/LF cannot forge headers or log records.
- [ ] ESC and control sequences are escaped before terminal output.
- [ ] Bidi controls are categorized; overrides/embeddings in identifiers, filenames, and source code are handled per policy.
- [ ] Legitimate RTL text and necessary ZWJ/ZWNJ characters are not blindly stripped.
- [ ] Review/log tools can display invisible code points visibly.
- [ ] Output is still encoded per context for HTML, JavaScript, URL, JSON, SQL, shell, headers, or logs.
- [ ] Regression tests cover encoded NUL, CR/LF, ESC, bidi overrides, isolates, and malformed encodings.

## Conclusion

Null bytes, control characters, and bidi controls can alter how layers parse, store, display, or use the same value. Decode under the declared encoding, inspect characters after parsing, establish field-specific policies, and ensure downstream APIs observe the exact validated value. Reject NUL and control characters in identifiers or headers when the contract forbids them; escape data when writing to logs or terminals; handle bidi controls according to multilingual needs and surface code points in review tools. No single generic filter can replace per-sink validation, authorization, and output encoding.
