# Testing Bypasses via Unicode, Case, and Normalization

Allowlists and blocklists only work when every component of an application interprets input under the same rules. An attacker can submit a value that looks like a permitted string yet is represented using different Unicode code points, different casing, invisible characters, or alternate encodings. If the validation layer compares one representation while the consuming layer normalizes or interprets a different representation, input can bypass the filter and trigger unintended behavior.

This lesson explains how to test bypasses across Unicode, case, and normalization; how to design consistent canonicalization; and how to build allowlists suited to each data type. The focus is on detecting discrepancies between received data, normalized data, and data actually used in APIs, filesystems, databases, shells, or UIs.

## 1. Why can string checks be bypassed?

A string visible on screen does not necessarily have a unique representation. Unicode allows:

- A single character to be represented by one code point or a sequence of combining code points.
- Characters with nearly identical appearance belonging to different scripts.
- Compatibility characters that can be normalized into another form.
- Strings with case differences governed by language rules.
- Control characters, text-direction characters, or characters that occupy no visible space.

Beyond Unicode, URLs and protocols introduce encoding layers such as percent-encoding, JSON escapes, UTF-8 decoding, and OS normalization rules. A value can pass through proxies, web servers, frameworks, validators, and business libraries; each layer may decode or normalize differently.

For example, a filter searching only for the ASCII string `../` may miss fullwidth dots or fullwidth separators. If a downstream layer applies compatibility normalization and turns them into ASCII dots and slashes, the post-normalization string can carry a different path meaning than the string the filter inspected.

Common causes of bypasses include:

1. The validator inspects raw data while the processing layer normalizes data afterward.
2. The validator and the consuming layer apply different normalization forms.
3. One layer decodes percent-encoding, and a downstream layer decodes a second time.
4. A filter compares lowercase using ASCII rules while the target system applies Unicode case folding.
5. An allowlist compares exact code points while business logic treats multiple representations as the same identifier.
6. A blocklist bans only a few specific strings or characters while many equivalent representations or lookalike characters exist.

Therefore, testing must trace the full data path, from input bytes to the final value queried, opened as a file, routed, executed, or rendered.

## 2. Distinguishing code points, display characters, and byte sequences

Unicode identifies characters by code points, typically written as U+XXXX. What a user perceives as a single display character may consist of multiple code points. For example, the letter é can be represented as:

- U+00E9: LATIN SMALL LETTER E WITH ACUTE.
- U+0065 U+0301: the letter e followed by COMBINING ACUTE ACCENT.

The two strings above may look identical visually, yet their underlying code point sequences differ. In UTF-8, they also have different byte sequences.

Byte counts, code point counts, UTF-16 code unit counts, or visible character counts must not be used interchangeably:

- Request and storage size limits typically need to be measured in bytes.
- Grammar checks usually operate on decoded strings.
- Limits on user-visible characters may need to be measured in grapheme clusters.
- APIs or programming languages may measure string length in UTF-16 code units.

For example, in JavaScript, the `length` property counts UTF-16 code units, not visible characters. For byte limits, a UTF-8 encoder can be used; for code point limits, you can iterate over code points; if a limit on user-perceived characters is required, a grapheme cluster library is needed.

~~~javascript
const byteLength = new TextEncoder().encode(value).length;
const codePointCount = Array.from(value).length;
~~~

These two measurements serve two different purposes. Neither determines the number of grapheme clusters. Choose the measurement according to the field's data contract and enforce bounds before performing resource-intensive operations.

## 3. Unicode normalization forms

Normalization transforms equivalent strings under a Unicode rule into a canonical representation. The four common forms are NFC, NFD, NFKC, and NFKD.

| Form | Processing behavior | Typical considerations |
|---|---|---|
| NFC | Canonical decomposition followed by canonical composition where possible | Unicode identifiers needing stable comparison while keeping compatibility distinctions |
| NFD | Canonical decomposition into constituent parts | Text processing or analysis requiring decomposed forms |
| NFKC | Compatibility decomposition followed by canonical composition | Identifier fields with an explicit policy to merge compatibility forms |
| NFKD | Both canonical and compatibility decomposition | Specialized text processing requiring compatibility-decomposed forms |

NFC and NFD handle strings related by canonical equivalence. NFKC and NFKD also merge certain compatibility distinctions. For instance, fullwidth Latin characters, certain compatibility spaces, and ligatures can be converted into standard forms under NFKC. That can be useful for some identifiers, yet it can also erase distinctions a business field needs to preserve.

No single normalization form fits every field:

- Usernames or Unicode identifiers may require NFC or a clearly defined identifier profile.
- Product codes, roles, permissions, command names, and internal keys should generally use a restricted ASCII set if Unicode is unnecessary.
- Free-form content, display names, and legal text may need to preserve original spelling.
- Passwords must not be arbitrarily trimmed, lowercased, or compatibility-normalized; follow the authentication protocol and published policy strictly.
- File paths and URLs must follow actual parser, filesystem, and routing rules; do not blindly apply NFKC to entire URLs assuming every other layer will do the same.

Normalization does not eliminate all forms of visual spoofing. For instance, Latin a and Cyrillic а are two distinct code points. They can look nearly identical yet never become the same character through NFC or NFKC alone.

## 4. Bypasses via casing and case folding

Converting a string to lowercase is a transformation, not a universal comparison rule. You must determine whether the data field is case-sensitive and which rules the target system uses.

Several examples illustrate why simple lowercasing is insufficient:

- In Unicode, the letter ß has a full case folding mapping corresponding to ss.
- Greek sigma has different lowercase forms depending on position; Unicode case folding handles sigma variants for case-insensitive comparison.
- Turkish I has dotted and dotless forms; locale-dependent case conversions can produce different results.
- URL domains and schemes are case-insensitive by protocol rules, whereas paths on some web servers or filesystems may be case-sensitive.

Accordingly, distinguish between:

- **ASCII lowercase/uppercase:** suitable for identifiers strictly restricted to ASCII.
- **Unicode lowercase:** converts to lowercase per Unicode rules, potentially with locale variations.
- **Unicode case folding:** intended for Unicode case-insensitive comparison; can alter string length and merge certain letter forms.

Do not use `toLocaleLowerCase()` with the server's default locale as a standard rule for identifiers. Two servers configured with different locales can yield different outputs. Nor should you assume `toLowerCase()` in any programming language is equivalent to Unicode full case folding.

For ASCII identifiers such as role codes or action names, the simplest and most controllable approach is to reject non-ASCII characters and apply ASCII case conversion under a fixed rule. For Unicode identifiers, use a library supporting Unicode case folding with a well-managed Unicode data version. The exact same policy must be applied during registration, login, lookup, allowlist checking, and uniqueness enforcement.

## 5. Lookalike, invisible, and text-control characters

### Homoglyphs and mixed-script

Homoglyphs are characters from different scripts that have identical or nearly identical shapes. Examples:

| Character | Code point | Script |
|---|---|---|
| a | U+0061 | Latin |
| а | U+0430 | Cyrillic |
| ο | U+03BF | Greek |
| o | U+006F | Latin |

An account name or hostname can look like a legitimate name yet contain characters from another script. NFC/NFKC does not necessarily merge these characters. Testing must detect mixed-script strings, confusable characters, and misleading identifiers.

For sensitive accounts, domains, or identifiers, consider:

- Restricting the permitted character set or scripts.
- Having a clear policy on mixed-script strings.
- Using confusable detection mechanisms per Unicode Technical Standard #39 where appropriate.
- Displaying punycode forms or supplementary indicators in domain administration contexts.
- Not automatically treating two confusable strings as the same identity without safe business rules.

Confusable detection supports alerts and registration controls; it does not replace authentication or authorization.

### Invisible and control characters

Some characters do not render visibly in the UI yet still participate in string comparisons, text processing, or display. Examples:

- Zero-width space (U+200B).
- Zero-width joiner (U+200D) and zero-width non-joiner (U+200C).
- Byte order mark (U+FEFF) when appearing inside content.
- Non-breaking space (U+00A0).
- Directional text characters such as RIGHT-TO-LEFT OVERRIDE (U+202E).
- C0/C1 control characters and newline characters.

Do not mechanically strip all invisible characters. Joiners may be required for proper orthography in some languages; directional characters may be needed in multilingual text content. However, fields like usernames, roles, filenames, command codes, or configuration keys can typically forbid control characters, bidi overrides, and default-ignorable characters according to a defined profile.

Inspect and display code points in admin tools or security logs so operators can spot hidden characters. When displaying untrusted data, escape or mark control and bidi characters to prevent visual spoofing of rendered content.

## 6. Compatibility characters and dangerous paths

Some compatibility characters are converted into ASCII forms by NFKC. This can allow a string to pass pre-normalization checks yet become special syntax after normalization.

Illustrative examples:

| Input | Code point | After NFKC | Risk to test |
|---|---|---|---|
| Fullwidth full stop | U+FF0E | . | Can become a dot in paths |
| Fullwidth solidus | U+FF0F | / | Can become a path separator |
| Fullwidth reverse solidus | U+FF3C | \ | Can become a separator on backslash-using platforms |
| Fullwidth Latin letters | E.g. U+FF21 | A | Can become ASCII letters in identifiers |
| No-break space | U+00A0 | Space | Can alter token splitting or comparison |

For example, if an application inspects raw strings for `../` and performs NFKC normalization afterward, fullwidth characters can turn into ASCII dots and separators. This is why validation must run on the canonical representation that the consuming layer will actually consume.

However, not every character that looks like a dot or slash converts to ASCII under NFKC. Characters such as division slash or fraction slash have distinct code points and different normalization behaviors. Verify using actual Unicode libraries and test with explicit code points rather than relying on visual appearance.

For file paths, it is safer to accept server-issued file IDs, look up internal paths, and verify the resolved path remains inside the permitted root directory. Never rely solely on stripping `../`, dots, or slashes from input strings.

## 7. Percent-encoding, UTF-8, and repeated decoding

URLs can represent characters using percent-encoding. If multiple layers decode, the data inspected can differ from the data used.

For example, the string `%252e%252e` becomes `%2e%2e` after one percent-decode pass; if another layer decodes again, it becomes two ASCII dots (`..`). A filter checking only after the first decode can miss a sequence that a later layer interprets as traversal.

Principles to enforce:

1. Use standard URL and framework parsers to extract path segments or query values.
2. Clearly specify which layer is responsible for percent-decoding each component.
3. Decode once per protocol contract; do not re-decode a value already decoded by the framework.
4. Decode UTF-8 in strict mode; reject invalid byte sequences instead of silently replacing them with replacement characters.
5. Align handling of encoded separators across reverse proxies, web servers, routers, and the application.
6. Validate and use the exact same parsed/canonicalized value; do not check one variable and then open a file or call an API with another raw variable.

Invalid UTF-8, overlong byte sequences, or malformed encodings must be rejected by standard parsers per specification. Never implement a custom decoder by slicing bytes or casting individual bytes to characters. For form data, remember decoding rules can differ across query strings, path segments, and bodies; do not apply one generic decode function everywhere.

## 8. Designing canonicalization before allowlists

Canonicalization brings data into a canonical representation according to the field's policy. For allowlists to behave reliably, define an explicit pipeline:

1. Bound input size in bytes.
2. Parse the protocol and decode once at the designated layer.
3. Reject malformed encoding sequences or invalid code points.
4. Apply normalization suited to the field type, such as NFC or a carefully evaluated NFKC profile.
5. Apply case folding only when the identifier has a case-insensitive policy.
6. Check characters, grammar, length, and value domain on the canonical form.
7. Check uniqueness, allowlist, and authorization on that same canonical identifier.
8. Pass that exact canonical value to the consuming layer without re-normalizing under another rule.

This sequence is a conceptual model; protocol parsers may need to split a URL before decoding individual components. The core point is that the order must be specified, consistent, and tested across layers. Do not apply NFKC or case folding globally to data whose meaning depends on original spelling.

For an ASCII action code, a simple policy works: reject any character outside the defined ASCII set, normalize ASCII casing under a fixed rule, and check the allowlist.

~~~javascript
function canonicalAction(raw) {
  if (typeof raw !== "string") {
    throw new BadRequestError("Action must be a string");
  }

  // Action codes allow ASCII only; reject homoglyphs or invisible characters.
  if (!/^[A-Za-z][A-Za-z0-9_-]{0,31}$/.test(raw)) {
    throw new BadRequestError("Invalid action");
  }

  return raw.toUpperCase();
}

const action = canonicalAction(requestedAction);
const allowedActions = new Set(["READ", "UPDATE", "EXPORT"]);

if (!allowedActions.has(action)) {
  throw new ForbiddenError("Action is not allowed");
}

dispatch(action);
~~~

For a Unicode identifier field intentionally supporting compatibility forms, the policy may differ:

~~~javascript
function canonicalUnicodeId(raw) {
  if (typeof raw !== "string") {
    throw new BadRequestError("Identifier must be a string");
  }

  // This is a policy choice for this identifier field, not a universal rule.
  const normalized = raw.normalize("NFC");

  if (Array.from(normalized).length < 3 ||
      Array.from(normalized).length > 40) {
    throw new BadRequestError("Invalid identifier length");
  }

  if (containsDisallowedControlsOrBidi(normalized)) {
    throw new BadRequestError("Identifier contains disallowed characters");
  }

  return unicodeCaseFold(normalized).normalize("NFC");
}
~~~

Here `unicodeCaseFold` and `containsDisallowedControlsOrBidi` represent the Unicode library and profile chosen by the application. JavaScript does not natively provide a built-in API for Unicode full case folding; do not substitute locale-based lowercasing without evaluating equivalence. If field policy requires NFKC instead of NFC, make that change deliberately and test compatibility characters before deployment.

Note: if you intend to accept compatible input forms, canonicalize first and then check the allowlist. If policy requires accepting only the published canonical form, compare input against its canonical form and reject non-canonical forms. Both choices can be valid; never let the validator and consuming layer pick two different choices.

## 9. Allowlists, blocklists, and field-type policies

An allowlist defines the exact permitted values or characters. It fits fields with finite data domains or narrow grammars such as roles, actions, status codes, product codes, internal header names, and file types.

A blocklist rejects a set of known dangerous characters or patterns. It can be useful as a supplementary detection layer, yet is typically weak as a primary mechanism because attackers can alter casing, use compatibility Unicode, apply encodings, vary separators, or craft equivalent structures.

| Data type | Recommended policy | What to test |
|---|---|---|
| Roles, permissions, actions | Fixed enum allowlist; usually ASCII only | Case, fullwidth, homoglyphs, extra characters |
| Internal identifiers | ASCII grammar if possible; if Unicode is supported, an explicit profile | NFC/NFKC, case folding, uniqueness, invisible characters |
| Display usernames | Restricted Unicode policy, mixed-script/confusable checks | Canonical equivalence, case, bidi, zero-width |
| Hostnames/domains | Consistent IDNA library; compare ASCII A-label forms per policy | Punycode, Unicode labels, case, trailing dot, and IDNA version |
| Paths/filenames | Prefer file IDs; if accepting names, use filesystem APIs and containment | Unicode separators, compatibility forms, traversal, filesystem case sensitivity |
| Passwords | Follow protocol strictly; do not arbitrarily trim/lowercase/normalize outside auth policy | Unicode encoding, round-trip, no silent truncation or mutation |
| Free-form content | Preserve content per requirements; enforce resource limits and encode on output | Control/bidi on display, XSS, log injection |
| MIME/extensions | Allowlist supported types and verify actual content | Extension casing, multiple dots, Unicode extensions, spoofed MIME |

For internationalized domain names, use the same IDNA library and processing mode across registration, verification, storage, and lookup layers. Never write custom punycode conversion. For paths, casing may be treated differently by filesystems or servers; do not use a case-insensitive application policy if the storage layer is case-sensitive, or vice versa.

A blocklist can detect disallowed control characters, bidi overrides, or separators, but the profile must be defined per field. Do not strip every suspected character and proceed with the mutated value. Explicit rejection is generally safer and easier to audit than silently altering an identifier.

## 10. Distinguishing normalization from sanitization and output encoding

Normalization makes equivalent representations consistent according to a rule. It does not prove content is safe.

Sanitization removes or transforms disallowed structures when the application intentionally accepts structured content such as rich HTML text. Use a parser and an element/attribute allowlist; do not substitute Unicode normalization or regex for an HTML sanitizer.

Output encoding represents data safely for the target context:

- HTML text/attributes: use template engine auto-escaping.
- JavaScript: avoid concatenating data into code; pass data through safe mechanisms.
- URLs: encode each component and validate target scheme/host.
- JSON: serialize with a standard library.
- SQL: prepared statements or parameterized APIs.
- Shell: pass executable and argument list separately; avoid command string concatenation.
- Logs: structured loggers, escaping control characters and redacting sensitive data.

A string that passed an allowlist can still cause XSS if placed into unencoded HTML. A Unicode-valid filename can still point outside the permitted directory if path containment is not checked after resolution. A valid action still does not prove the caller is authorized to run it. Validation, authorization, and sink-level defenses are distinct control layers.

## 11. Test suite for Unicode, case, and normalization bypasses

Tests must use inputs with explicit code points rather than just copying visually rendered characters. For each test case, record the raw input, post-decode string, post-normalization string, case-folding result, allowlist decision, and the value actually passed to the consuming layer.

| Category | Test case | What to verify |
|---|---|---|
| Canonical equivalence | U+00E9 vs. U+0065 U+0301 | Whether both forms follow the same NFC/NFD policy |
| Compatibility | Fullwidth Latin letters vs. ASCII | Whether NFKC is applied before the allowlist if the field merges compatibility forms |
| Case folding | ß and ss in case-insensitive fields | Whether Unicode case folding rules are applied consistently |
| Locale | Dotted and dotless I variants | Whether results change depending on server locale |
| Greek sigma | Uppercase sigma and lowercase sigma variants | Whether case-insensitive comparison follows the same Unicode profile |
| Homoglyphs | Latin a and Cyrillic а | Whether the system detects mixed-script/confusables in sensitive fields |
| Whitespace | Space, no-break space, and compatibility spaces | Whether trim/normalize rules are clear and avoid unintended changes |
| Invisible | Zero-width space/joiner, BOM | Whether identifier fields reject or handle per defined profile |
| Bidi | RIGHT-TO-LEFT OVERRIDE in display names | Whether admin UIs and logs display safely |
| Path separators | Fullwidth dot, solidus, and reverse solidus | Whether path checks run on the form the filesystem actually uses |
| Double decode | %252e%252e and nested percent-encoded forms | Whether layers decode exactly once and interpret identically |
| Invalid UTF-8 | Invalid byte sequences | Whether parsers reject instead of silently substituting |
| Case-sensitive storage | Two names differing only in case | Whether application and filesystem share the same uniqueness policy |
| Unicode version | Same data across different library versions | Whether normalization/case-folding outputs are managed and compatible |

In addition to isolated cases, test combinations: fullwidth + case, combining marks + invisible characters, percent-encoding + Unicode, mixed-script + normalization, and bidi data in logs. Combined cases frequently uncover faulty assumptions between layers.

### Property and differential testing

You can add test properties such as:

- **Idempotence:** normalizing twice yields the same result under a fixed profile: N(N(x)) = N(x).
- **Consistency:** the same input produces the same canonical form across registration, login, lookup, validator, and storage layers.
- **Uniqueness:** two values considered the same identifier by policy cannot create two independent records.
- **No post-validation mutation:** consuming layers must not silently decode or normalize under another rule after the allowlist accepts the value.
- **Strict decoding:** invalid UTF-8 inputs must be rejected consistently.
- **Resource bounds:** long strings, excessive combining marks, or complex structures do not cause parsers to exceed resource limits.

Differential testing compares outcomes across reverse proxies, web servers, frameworks, Unicode libraries, filesystems, and the application. If one layer treats two values as distinct while another treats them as identical, fix the pipeline or reject ambiguous representations. Do not test only the validator unit function; test requests end-to-end through the final operation.

## 12. Observability, logging, and incident handling

When suspiciously encoded input is detected, logs should help identify the representation without leaking sensitive data or enabling log injection.

Structured logs should include:

- Event code and endpoint.
- Controlled field type or parameter name.
- Rejection reason code, such as DISALLOWED_CODE_POINT, NON_CANONICAL_INPUT, MIXED_SCRIPT, or INVALID_ENCODING.
- Unicode/library version and active normalization profile if needed for investigation.
- Correlation ID and minimized identifying information.

Never log raw tokens, cookies, passwords, or entire payloads. If input samples must be stored for analysis, restrict access permissions, retention duration, and length, and redact secrets. Escape CR/LF, bidi, and control characters in logs or admin UIs so data cannot forge log structure or deceive viewers.

Messages returned to clients should be concise and stable, such as “Value is not in a supported format”. Never return internal code points, stack traces, or policy details that aid probing sensitive configuration. Necessary technical details belong in controlled security logs.

## 13. Implementation workflow and checklist

An implementation workflow can follow these steps:

1. Classify data fields: ASCII identifier, Unicode identifier, hostname, path, password, or free-form content.
2. Define grammar, length in bytes/code points/graphemes as appropriate, allowed scripts, case policy, and normalization profile.
3. Parse the protocol and decode once using standard libraries; reject invalid encodings.
4. Canonicalize according to the field's profile before allowlist or uniqueness checks.
5. Reject control, bidi, invisible, or mixed-script characters per field policy.
6. Check the allowlist on the canonical value; use blocklists only as supplementary signals.
7. Check uniqueness, state, and authorization on that same canonical identifier.
8. Pass the same canonical value to the consuming layer; do not re-decode or re-normalize without a contract.
9. Encode output per context and log safely.
10. Run unit, integration, differential, and regression tests across supported library/infrastructure versions.

Checklist:

- [ ] Each field type has its own Unicode, case, and normalization policy.
- [ ] Sensitive identifiers use ASCII allowlists if the business does not require Unicode.
- [ ] Where Unicode is supported, normalization form and library version are explicitly specified.
- [ ] Lowercasing is not confused with Unicode full case folding.
- [ ] Mixed-script, homoglyphs, bidi, and invisible characters are controlled per profile.
- [ ] Percent-encoding and UTF-8 are decoded strictly once at the designated layer.
- [ ] Allowlists are checked on the canonical form that the consuming layer receives.
- [ ] Character blocklists are never used as the sole protective mechanism.
- [ ] File paths are resolved and checked for containment via filesystem APIs.
- [ ] Internationalized hostnames are processed using a consistent IDNA library.
- [ ] Passwords are not arbitrarily trimmed, lowercased, or normalized outside the authentication contract.
- [ ] Logs escape control/bidi characters, enforce length limits, and avoid recording secrets.
- [ ] Tests include explicit code points, combined cases, differential tests, and regression tests.

Testing bypasses via Unicode, case, and normalization requires checking discrepancies between input representations and the values the system actually uses. When each field has a clear profile, canonicalization runs consistently before allowlists, and every downstream layer uses the exact validated value, applications significantly reduce the risks of filter bypass, identity spoofing, and inconsistent data interpretation.
