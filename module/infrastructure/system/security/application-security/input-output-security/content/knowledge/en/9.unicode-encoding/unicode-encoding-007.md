# Testing Locales and Normalization Forms

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **Unicode and Encoding** chapter. It focuses on testing locale-dependent behavior and Unicode normalization forms across ingestion, comparison, storage, and output boundaries. These tests uncover bugs in identifier validation, string comparison, allowlist checks, search, path handling, and text rendering when identical content can be represented in multiple ways.

Locale and normalization address two distinct concerns. Locale governs language- or region-specific rules such as number/date formatting, collation, and certain case transformations. Normalization brings equivalent Unicode strings into a canonical representation under one of the defined forms. Neither technique automatically makes data safe: validation, authorization, context-appropriate output encoding, and clear identifier policies remain necessary.

## 1. Why Test Locale and Unicode?

An application may receive the same value via a web form, API, CSV file, database, or another service. These components may use different default locales, Unicode libraries, collations, or data versions. As a result, a string accepted in one layer may be rejected, compared differently, or rendered incorrectly in another.

Typical bugs include:

- An account name is registered in precomposed Unicode form, while login queries use a base character plus combining mark, leading to inconsistent comparisons.
- Allowlist checks run before normalization, whereas the storage layer or a downstream library normalizes differently.
- An application runs on a machine whose default locale differs from production, altering case-conversion or sorting results.
- Display names are compared using an accent-insensitive collation, causing two business-distinct strings to be treated as identical.
- A domain name, filename, or identifier contains visually similar characters with different code points, making it hard for operators to distinguish.
- A numeric or date field is entered in a local format, while the backend parses under different rules and misinterprets the value.
- Databases, caches, and services use different normalization rules, leading to duplicate accounts, bypassed uniqueness checks, or broken access controls.

These bugs affect security when strings serve as identifier keys, resource names, paths, allowlist policies, cache keys, or authorization conditions. They also impact correctness and user experience during display, search, and sorting.

## 2. Distinguishing Locale, Encoding, Normalization, and Collation

These concepts are related but not interchangeable:

| Concept | Role | Testing example |
|---|---|---|
| **Character encoding** | Maps bytes to characters, e.g., UTF-8. | Valid byte sequences, malformed encodings, characters split across chunks. |
| **Locale** | Defines language/region rules for formatting, sorting, and certain letter transformations. | `tr-TR` and `en-US` handle the letter I or sorting differently. |
| **Normalization** | Standardizes Unicode representations under NFC, NFD, NFKC, or NFKD. | Precomposed accented letters vs. base letters plus combining marks. |
| **Case mapping / case folding** | Converts uppercase/lowercase or generates case-insensitive comparison forms under Unicode rules. | Turkish letter I, Greek sigma, multi-code-point conversions. |
| **Collation** | Compares and sorts strings under language or application rules. | Ordering of accented names, case or accent sensitivity. |
| **Grapheme segmentation** | Identifies character clusters typically perceived by users as one displayed character. | Emoji with modifiers, ZWJ sequences, or letters with multiple combining marks. |

UTF-8 only solves byte encoding. Two valid UTF-8 strings can still represent the same Unicode content using different code points. Normalization handles specific Unicode equivalences; it does not replace proper UTF-8 decoding.

Locale does not determine normalization form. NFC and NFD follow universal Unicode rules; they do not vary across `vi-VN`, `tr-TR`, or `en-US`. Locale affects operations like collation, formatting, and certain case mappings. Test both dimensions independently to avoid misdiagnosing defects.

## 3. Specifying Locale Explicitly

Security outcomes must never depend implicitly on the host machine's default locale. The same code may execute on a developer laptop, container, worker, or database with different locale configurations.

Locales are commonly represented as BCP 47 language tags, for example:

- `vi-VN`: Vietnamese in Vietnam.
- `en-US`: English in the United States.
- `tr-TR`: Turkish in Turkey.
- `de-DE`: German in Germany.
- `el-GR`: Greek in Greece.

Applications must specify where locale selection comes from: account settings, tenant configuration, route parameters, or the `Accept-Language` header. Client-sent headers are untrusted data. Parse them with proper syntax rules, canonicalize language tags, match against the product's supported locales list, and apply deterministic fallback. Do not pass arbitrary raw request strings directly into every locale API.

JavaScript example illustrating language tag canonicalization and selecting only supported locales:

~~~js
const supportedLocales = new Set(["vi-VN", "en-US", "tr-TR"]);

function resolveLocale(rawTag) {
  try {
    const [canonicalTag] = Intl.getCanonicalLocales(rawTag);

    if (canonicalTag && supportedLocales.has(canonicalTag)) {
      return canonicalTag;
    }
  } catch {
    // Invalid tag: use product fallback.
  }

  return "vi-VN";
}
~~~

This example handles a single tag. When parsing `Accept-Language`, use a parser that understands language lists and `q` weights, then select a supported locale according to fallback policy. Never assume the header contains only one tag or is always valid.

Locale tests should cover:

- Valid tags with varying casing and their canonicalization results.
- Syntactically invalid tags, unsupported tags, and headers with multiple choices.
- Locales containing language, script, or region subtags.
- Fallback behavior when a locale is missing or a service lacks data for that locale.
- Account locale differing from the locale requested in HTTP headers.
- OS/container default locale differing from the request's configured locale.
- Consistency for the same request across web servers, workers, and background jobs.

Locale should affect only features intended by the product. Protocol tokens, JSON field names, API enums, status codes, and technical syntax must follow stable specifications and never be interpreted using the user's UI locale.

## 4. Testing Locale-Dependent Behavior

### Case Conversion

Some case transformations are language-dependent. A well-known example is the letter I in Turkish: dotless `I` and dotted `İ` are distinct characters, and their lowercase mappings differ from English rules. Greek has final-sigma rules; some transformations depend on word position. Some Unicode case conversions also expand into multiple code points rather than a single character.

Therefore, never use the machine's default locale case conversion to normalize usernames, authorization keys, or identifiers. Define identifier comparison policy explicitly: whether it is case-sensitive, uses Unicode case folding, or restricts to an ASCII subset, and which Unicode library version is used.

JavaScript provides `toLocaleLowerCase` and `toLocaleUpperCase`, which perform locale-sensitive case mapping rather than full Unicode case folding. Do not use `toLowerCase` or `toLocaleLowerCase` as a universal identifier normalizer. When business logic requires case-insensitive Unicode comparison, use a library implementing Unicode case folding per defined policy.

Example testing locale-dependent display behavior:

~~~js
const englishLower = "I".toLocaleLowerCase("en-US");
const turkishLower = "I".toLocaleLowerCase("tr-TR");

console.log(englishLower);
console.log(turkishLower);
~~~

Tests must verify results against the deployed runtime and Unicode/ICU data. Do not turn this example into an account-key generation rule across languages. Maintain specific test cases for every product-supported locale and run them in a production-like environment.

### String Sorting and Comparison

`Intl.Collator` provides locale-aware comparison and sorting. Options such as `sensitivity`, `numeric`, and `caseFirst` change sort order or whether two strings are treated as equivalent for sorting.

~~~js
const collator = new Intl.Collator("vi-VN", {
  usage: "sort",
  sensitivity: "base",
  numeric: true
});

const sortedNames = names.toSorted((a, b) => collator.compare(a, b));
~~~

Collation serves display and language-aware search. When `sensitivity` ignores accent or case differences, two strings may compare equal for sorting despite having different code points. Never treat `collator.compare` returning `0` as proof that two accounts, paths, or ownership records represent the same identifier.

Tests should cover:

- Strings with and without accents.
- Uppercase and lowercase differences.
- Strings containing numbers, such as `file2` and `file10`, with `numeric` enabled/disabled.
- Pairs of strings that sort differently across locales.
- Different `sensitivity` levels.
- Result stability across identically configured workers.

### Number, Date, and Currency Formatting

Locale affects decimal separators, grouping separators, day/month/year order, month names, and currency display. For instance, `1,234` can be interpreted or rendered differently depending on locale and product conventions. A date like `03/04/2026` can be ambiguous between April 3 and March 4.

Do not use UI-formatted number or date strings as wire interchange formats or security inputs. APIs should use stable types and wire formats, such as JSON numbers where appropriate or contract-defined timestamps/ISO dates. When accepting localized user input, parse under the selected locale and validate value ranges; never guess locale from punctuation.

Use `Intl.NumberFormat` and `Intl.DateTimeFormat` for display, and do not parse their output backward by naively stripping commas or dots. Parsing must use a parser with explicit locale rules and strict validation.

## 5. Four Normalization Forms to Distinguish

Unicode defines four standard normalization forms:

| Form | Meaning | Main effect |
|---|---|---|
| **NFC** | Canonical Composition | Decomposes canonically, then recomposes into standard composed form where possible. |
| **NFD** | Canonical Decomposition | Decomposes characters into canonically equivalent sequences. |
| **NFKC** | Compatibility Composition | Applies compatibility decomposition, then recomposes. |
| **NFKD** | Compatibility Decomposition | Decomposes both canonical and compatibility equivalents. |

### Canonical Equivalence: NFC and NFD

An accented character can be represented as a precomposed code point or as a base character plus combining marks. For instance, `é` can be U+00E9 or the sequence U+0065 U+0301. Both forms look identical and are canonically equivalent, yet their UTF-8 bytes and code point sequences differ.

NFC converts canonically equivalent forms into composed form where possible. NFD converts them into decomposed form. NFC is typically convenient for storing and comparing text, though the essential requirement is enforcing one consistent policy system-wide.

Example:

~~~js
const composed = "\u00E9";
const decomposed = "e\u0301";

console.log(composed === decomposed); // false
console.log(composed.normalize("NFC") === decomposed.normalize("NFC")); // true
console.log(composed.normalize("NFD") === decomposed.normalize("NFD")); // true
~~~

Tests must compare raw strings, code points, UTF-8 bytes, and post-normalization outputs. Visually inspecting two strings on screen is insufficient to confirm identical representations.

### Compatibility Equivalence: NFKC and NFKD

NFKC and NFKD also transform compatibility equivalents. For instance, full-width characters or certain ligatures can be mapped to ordinary compatible character sequences. This can help in certain identifier or search scenarios, yet can also erase meaningful distinctions in text.

For example, a full-width `A` and an ASCII `A` become equal under compatibility normalization:

~~~js
const fullWidthA = "\uFF21";
const asciiA = "A";

console.log(fullWidthA.normalize("NFKC") === asciiA.normalize("NFKC"));
~~~

Do not default to NFKC for all content. For free-form text, display names, legal content, or data where typography carries meaning, compatibility normalization can alter the representation users intended. Choose the policy per field based on business requirements.

Normalization also fails to eliminate all confusable characters. Characters from different scripts can look alike without being Unicode-equivalent. Bidi controls, zero-width characters, and default-ignorable characters likewise require separate policies; NFC/NFKC is not a universal filter for these groups.

## 6. Choosing Normalization Policies by Data Type

Never apply a single transformation across all fields. Classify data before selecting a form:

| Data type | Usually appropriate approach | Notes |
|---|---|---|
| Ordinary display text | May preserve original content; normalize to NFC if uniform representation is desired. | Preserve user-intended spelling. |
| Usernames/identifiers | Define normalization, case policy, and uniqueness key explicitly; typically consider NFC combined with specified comparison rules. | Compute uniqueness after canonicalization; store display value separately if needed. |
| Passwords | Do not normalize arbitrarily. | Modifying input can prevent existing passwords from matching; any policy must be published and applied consistently from the start. |
| Tokens, API keys, signatures, hash inputs, and binary data | Keep exact bytes per specification. | Never normalize or transcode outside the defined verification process. |
| Filenames and paths | Account for filesystem, platform, and storage behavior; canonicalize paths with dedicated APIs. | Unicode normalization does not replace path traversal or symlink protections. |
| URLs/domains | Parse using URL/IDNA rules of an appropriate library. | Do not normalize components generically; hostnames require dedicated IDNA rules. |
| CSV/import contents | Select normalization per column per schema. | Do not transform the whole file before the parser interprets structure and quoting. |

For usernames, distinguish display values from identifier keys. You can store the original name for display alongside a canonical key for lookup and duplicate detection. The canonical key must be derived under a fixed policy and used consistently across registration, login, renaming, search, and uniqueness checks.

Pseudocode example:

~~~js
function makeUsernameKey(input) {
  const normalized = input.normalize("NFC");

  // Pseudocode: use the chosen Unicode case folding library.
  const folded = unicodeCaseFold(normalized);

  return folded;
}
~~~

`unicodeCaseFold` here is a hypothetical function from a chosen library, not a built-in JavaScript API. The product must define whether Unicode is allowed in usernames, whether comparisons are case-sensitive, and how unsupported characters are handled. The database needs a unique constraint on the canonical key so concurrent registration requests cannot create two accounts with the same key.

Never apply case folding to passwords or tokens. If password policy treats distinct strings as distinct, every input byte/character must be handled consistently during hash verification. Do not change normalization policies for existing accounts without a migration and compatibility plan.

## 7. Processing Order: Decode, Normalize, Validate, and Use

Transformation order must align with the protocol and data type. A general workflow for text fields might be:

1. Receive bytes and decode using the specified encoding, typically UTF-8 for web protocols.
2. Reject invalid byte sequences when the contract requires valid UTF-8 text; never silently substitute replacement characters in identifiers.
3. Parse protocol structure before processing inner values—such as parsing JSON or CSV with a format-specific parser.
4. Apply the normalization required by the field's policy.
5. Validate type, length, characters, and allowlists on the normalized form if policy dictates canonical comparisons.
6. Check uniqueness and authorization using a consistent identifier key.
7. Store either the original or canonical form per design; document which form is the source of truth.
8. On output, encode for the exact target context: HTML, JavaScript, URL, JSON, or destination format.

Do not normalize an entire raw request before parsing. Doing so can alter delimiters or syntax that the parser relies on per specification. Do not re-decode a value merely because it still contains percent signs or escapes. Each protocol gets the exact number of decodes defined by spec, after which parsed values are canonicalized.

Normalization does not replace validation. A string after NFC can still contain control characters, non-allowlisted characters, or business-invalid content. Nor does normalization replace output encoding: normalized text must still be encoded when placed into HTML or other contexts.

## 8. Normalization Form Test Suite

A thorough test suite requires test vectors covering canonical and compatibility forms, while verifying algorithmic properties.

### Required Pairs and Input Groups

- Precomposed characters vs. base letters plus combining marks.
- Sequences with multiple combining marks in differing canonical orders.
- Accented characters across all product-supported languages.
- Precomposed Hangul syllables vs. equivalent Jamo sequences.
- Full-width Latin/digits vs. ASCII equivalents.
- Ligatures and compatibility characters where business logic uses NFKC/NFKD.
- Strings containing emoji, variation selectors, skin-tone modifiers, and ZWJ sequences to confirm normalization is not confused with grapheme segmentation.
- Visually similar characters from multiple scripts to test confusable detection policies.
- Bidi controls, zero-width, and default-ignorable characters to verify policies for special character groups.

### Properties to Verify

**Idempotence:** normalizing a string twice with the same form must yield the same result as normalizing once.

~~~js
function assertIdempotent(value, form) {
  const once = value.normalize(form);
  const twice = once.normalize(form);

  if (once !== twice) {
    throw new Error("NORMALIZATION_NOT_IDEMPOTENT");
  }
}
~~~

**Canonical equivalence:** strings defined as canonically equivalent must produce identical results under NFC or NFD.

**Compatibility behavior:** only fields permitted by policy use NFKC/NFKD; tests must verify meaningful distinctions are not merged unexpectedly.

**Storage round-trip:** values persisted to the database and sent through APIs, caches, and message queues must preserve the chosen form or reproducibly yield identical canonical keys.

**Length bounds:** verify bytes, code points, and grapheme clusters per each limit's definition. Normalization can alter code point or byte counts; validation must run at the policy-defined stage, with resource bounds enforced both before and after transformation when needed.

**Opaque data preservation:** tokens, passwords, and signatures must remain untouched per contract; tests confirm the pipeline never accidentally normalizes or transforms them.

## 9. Locale Test Suite

Locale testing should form a matrix across languages, operations, runtime configurations, and inputs.

| Test group | Data or scenario | What to verify |
|---|---|---|
| Locale selection | `vi-VN`, `en-US`, `tr-TR`, invalid tags, unsupported locales. | Consistent canonicalization, locale allowlisting, and fallback. |
| Case mapping | Dotted/dotless `I`, sigma, multi-code-point expansions. | Explicit locale behavior; default mappings not used as identifier keys. |
| Collation | Accented, unaccented, mixed-case, and alphanumeric names. | Ordering matches configured locale and collator options. |
| Number/date formatting | Decimal separators, grouping, ambiguous dates, time zones. | Correct locale display; input parsed under defined contract. |
| Fallback | User locale differs from tenant locale or system default locale. | Precedence and fallback do not depend on the host machine. |
| Runtime consistency | Web servers, workers, containers, and databases in different environments. | Identical policies and locale/Unicode data deployed. |
| Locale spoofing/input | Headers with unusual tags, multiple tags, or malformed values. | Safe parsing, header size limits, and only supported locales selected. |

Test the locales the product actually supports, while adding a few locales with edge-case rules to expose hidden dependencies. Even if a system only supports Vietnamese and English, testing the runtime under a locale like `tr-TR` helps ensure security code does not accidentally rely on the default locale. Such tests verify logic independence; they do not mean the product must enable that locale for users.

## 10. Databases, Caches, and Distributed Systems: Enforcing One Policy

Normalization bugs frequently appear when components apply different rules. For instance, an API builds keys with NFC, the database uses its own collation, a cache keys on raw bytes, and the login service lowercases using the system default locale. The same username may be treated as one account in one place and two distinct values elsewhere.

Designate a single authoritative component or library responsible for producing canonical keys. Creation, lookup, renaming, and duplicate checks must all use that identical policy. Do not rely on implicit database collations without knowing the exact Unicode rules and version in use.

Controls to have in place:

- Store the display value and canonical key separately if the product preserves exact user-entered formatting.
- Enforce a unique constraint on the canonical key rather than checking duplicates solely in application code.
- Use the exact same key-derivation function across registration, login, renaming, and related services.
- Ensure cache keys and message keys use the defined identifier representation.
- When upgrading libraries or Unicode/ICU versions, check whether case folding or collation outputs change.
- Plan migrations whenever a new policy causes previously distinct keys to collide, or vice versa.
- Avoid having Service A normalize with NFC while Service B applies NFKC without a shared contract.

A migration check can surface key collisions before applying a new unique constraint. Never automatically merge accounts or resources merely because new canonical keys collide; establish an ownership verification and business resolution process.

## 11. Security Testing with Unicode Confusables and Special Characters

Normalization does not solve every issue involving lookalike characters. For example, Latin and Cyrillic letters can appear nearly identical while having distinct code points. An attacker can register a display name or hostname that misleads viewers into mistaking it for a legitimate identifier.

Additional tests may cover:

- **Mixed-script:** identifiers mixing multiple scripts unnecessarily under product policy.
- **Confusables:** visually similar characters that are not canonically equivalent.
- **Bidi controls:** directional controls that alter visual order in logs or UIs.
- **Default-ignorable/zero-width:** inconspicuous characters that can affect comparisons or rendering.
- **Combining marks:** abnormal combining marks or excessively stacked marks increasing rendering complexity.
- **Length expansion:** strings whose code point, byte, or grapheme counts change before and after normalization/case folding.

If the product needs confusable detection, use a dedicated Unicode library or dataset and define actions such as warning, restricting scripts, requiring verification, or rendering domains safely. Never strip all non-ASCII characters blindly: that rejects legitimate names and does not substitute for an identifier policy.

When rendering untrusted content in logs or admin consoles, surface control characters and text direction safely. Normalized data can still contain bidi controls or misleading characters; output encoding and display controls remain essential.

## 12. Integration Test Example

Suppose an application supports Unicode usernames stored in a database for login. Product policy dictates that usernames are NFC-normalized and compared case-insensitively using a chosen Unicode case folding implementation. Display names are preserved as entered. Passwords are never normalized.

An integration test suite can verify:

1. Register a username in precomposed form.
2. Attempt to register the same username in canonically equivalent decomposed form.
3. Verify the canonical keys match and the unique constraint rejects the duplicate record.
4. Log in with both input forms; confirm both pass through the same key-derivation function.
5. Change browser locale and worker default locale; verify the canonical key does not change.
6. Update the display name with accents and Unicode characters; confirm display data is preserved per policy.
7. Confirm passwords are not normalized or case-folded.
8. Run the same suite across database, cache, and authentication service to expose discrepancies.

Pseudocode for testing two canonically equivalent forms:

~~~js
const formA = "\u00E9";
const formB = "e\u0301";

const keyA = makeUsernameKey(formA);
const keyB = makeUsernameKey(formB);

if (keyA !== keyB) {
  throw new Error("CANONICAL_USERNAME_KEY_MISMATCH");
}
~~~

The test suite should also cover cases where the product intentionally treats two strings as distinct, particularly when evaluating NFKC or case folding. The goal is to verify the chosen policy, not force every lookalike string into the same identifier.

## 13. Testing and Deployment Checklist

- [ ] Encoding, locale, normalization, case mapping, collation, and grapheme segmentation are clearly distinguished.
- [ ] Locales are selected from controlled sources, parsed per BCP 47, and matched against a supported list.
- [ ] Locale fallback is deterministic and independent of machine default locale.
- [ ] Case conversions and sorting are tested against edge-case locales and explicit configurations.
- [ ] Number/date formats display per locale while APIs use stable wire formats.
- [ ] Normalization forms are selected per field type; NFKC/NFKD are not applied indiscriminately.
- [ ] Tests cover NFC/NFD for canonical equivalence and NFKC/NFKD for compatibility behavior.
- [ ] Idempotence, byte/code point/grapheme lengths, and malformed encodings are verified.
- [ ] Passwords, tokens, signatures, and opaque data are never transformed outside specification.
- [ ] Usernames/identifiers maintain consistent canonical keys, case policies, and unique constraints.
- [ ] Databases, caches, APIs, queues, and workers share the same normalization policy.
- [ ] Tests cover mixed-script, confusables, bidi controls, zero-width, and default-ignorable characters where relevant.
- [ ] Collision review and migration plans exist for Unicode/ICU upgrades or policy changes.
- [ ] Output encoding and safe log rendering still apply after normalization.

## 14. Conclusion

Testing locales and normalization forms ensures identical data is interpreted, compared, and persisted consistently across components. Specify locales explicitly, restrict supported locales, decouple presentation behavior from security logic, choose NFC/NFD/NFKC/NFKD according to each field's meaning, and test equivalent string pairs. For identifiers, enforce uniform canonical keys and uniqueness rules across databases, caches, and services; for passwords, tokens, and opaque data, preserve inputs unchanged per contract. Finally, test confusables and control characters as well, because normalization does not eliminate all Unicode risks.
