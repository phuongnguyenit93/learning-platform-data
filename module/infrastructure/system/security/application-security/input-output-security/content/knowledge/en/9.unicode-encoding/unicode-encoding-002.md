# Confusable Characters and Mixed-Script Input

## Objectives

Unicode allows representing text from many languages and writing systems. However, some characters from different scripts look similar or are nearly indistinguishable to the naked eye. Attackers can use these characters to craft account names, domain names, filenames, or content that mimics a trusted identifier. Input mixing multiple scripts (mixed-script input) can also be a sign of spoofing, though it is sometimes completely valid in proper names or multilingual text.

After this lesson, you will be able to:

- Explain confusable characters, mixed-script input, and identifier spoofing risks.
- Distinguish Unicode normalization from confusable character detection.
- Design script policies suited to each type of data field.
- Detect collisions between visually similar identifiers without altering original data.
- Handle internationalized domain names, UI display, and logs in ways that help users recognize suspicious content.

## 1. What Are Confusable Characters?

Confusable characters are characters that have identical or nearly identical visual appearances, even though they belong to different scripts or have different Unicode code points. Some common examples:

| Visible character | Code point | Confusable character | Code point | Difference |
| --- | --- | --- | --- | --- |
| `a` | U+0061 | `а` | U+0430 | Latin small letter a vs. Cyrillic small letter a |
| `o` | U+006F | `ο` | U+03BF | Latin small letter o vs. Greek small letter omicron |
| `p` | U+0070 | `р` | U+0440 | Latin small letter p vs. Cyrillic small letter er |
| `c` | U+0063 | `с` | U+0441 | Latin small letter c vs. Cyrillic small letter es |

Two characters may look identical in one font while appearing more distinct in another. Some characters only look alike at small sizes or when combined into a word. Therefore, visual string comparison by eye is insufficient to determine whether two identifiers are the same.

For example, the display name `paypal` uses all Latin letters. A string with the Cyrillic letter `а` in the second position can look nearly identical, yet it is actually a different string. If a system relies on display names for users to recognize accounts or links, this difference can be exploited to impersonate a brand or acquaintance.

Unicode Technical Standard #39 (Unicode Security Mechanisms) describes how to identify confusable characters and related risks. Common concepts include:

- **Single-script confusable:** two characters or strings within the same script that can be visually confused.
- **Mixed-script confusable:** a string using characters from multiple scripts that can appear similar to a string in another script.
- **Whole-script confusable:** a string in one script that can look like a corresponding string in a different script.

These categories help analyze risk. One should not conclude that every multi-script string is malicious.

## 2. Mixed-Script Input and Why Context-Based Analysis Matters

Mixed-script input is text containing characters from multiple scripts. For example, a name may combine Latin and Cyrillic; some languages like Japanese commonly combine Han, Hiragana, and Katakana within a single word or sentence. Proper names, organization names, and quoted content may also legitimately contain multiple scripts.

Therefore, policy must depend on the data type:

| Field type | Suitable policy approach |
| --- | --- |
| Login username identifier | Restrict allowed scripts or enforce a strict identifier profile; check for confusable collisions |
| Personal display name | Allow necessary languages; warn on spoofing indicators instead of rejecting all mixed-script strings |
| Post/chat content | Support multilingual text; handle display and moderation by context |
| Domain name or hostname | Use an IDNA library and an internationalized domain display policy |
| Technical identifiers, slugs, product codes | Prefer restricted alphabets and documented canonicalization rules |
| Filenames | Check scripts and characters per policy; still use server-generated storage names |

A username used for login has different stability and uniqueness requirements than a free-form display name. Applying a "single-script only" rule to all content could reject valid names of multilingual users. Conversely, allowing arbitrary characters in a high-privilege identifier without controls can let users be deceived by lookalike names.

## 3. Unicode Normalization Does Not Solve Confusables

Normalization converts canonically equivalent Unicode strings into a consistent representation according to a standard rule. For example, `é` can be represented by a single precomposed code point or by `e` plus a combining acute accent. NFC brings equivalent representations into a single standard form.

Normalization is useful for comparing and storing identifiers, but it does not turn distinct Unicode characters into the same character merely because they look alike. Latin `a` and Cyrillic `а` remain different after NFC. NFKC also performs compatibility mappings, yet it is still not a general solution for all confusables.

Distinguish these three mechanisms:

| Mechanism | Purpose | What not to assume |
| --- | --- | --- |
| NFC/NFD | Normalize canonically equivalent representations | Does not detect all visually confusable characters |
| NFKC/NFKD | Also normalize compatibility equivalents | May lose meaningful distinctions; do not apply blindly to all text |
| UTS #39 confusable skeleton | Generate a comparison form to detect visually confusing strings | Not a canonical form for display or replacing original identifiers |

A confusable skeleton is built using mapping rules intended for confusion detection. Two strings having the same skeleton may need review as a potential collision, but that does not prove they represent the same identity or owner. Never use a skeleton as a login key, overwrite original content with a skeleton, or display a skeleton as a user's name.

## 4. Detecting Scripts and Suspicious Characters

### 4.1. Use Unicode Properties Instead of Guessing from Code Ranges

Every code point has Unicode properties, including `Script` and in some cases `Script_Extensions`. These properties help determine which script a character normally belongs to or may be used within.

Do not write a simplistic list of code point ranges and treat it as a complete classifier. Unicode encompasses many scripts, combining marks, punctuation, and shared characters. Use a maintained Unicode library updated with an appropriate Unicode data version.

Some characters have `Common` or `Inherited` script properties, such as punctuation, ASCII digits, or combining marks. They should not automatically be treated as evidence of mixed-script input. Handle them according to `Script_Extensions` and the rules of the active profile.

### 4.2. Define Allowed Script Sets per Field

For strict identifiers, a policy may specify:

- Accept only one primary script, plus valid `Common`/`Inherited` characters.
- Allow a predefined set of scripts, such as a language profile requiring multiple scripts together.
- Reject script combinations known to facilitate confusables as defined in policy.
- Require additional review if a name's skeleton collides with protected accounts, brands, or system names.

Some languages require combining multiple scripts. For example, Japanese commonly uses Han, Hiragana, and Katakana; Korean may combine Hangul and Han. A single-script-only allowlist can block valid names. Use language- or use-case-based profiles, and test against real data from the target user base.

### 4.3. Do Not Rely on Mixed-Script as the Sole Signal

A mixed-script string can be legitimate, while a single-script string can still contain hard-to-distinguish characters or misleading special characters. Combine multiple signals:

- `Script` and `Script_Extensions` of characters.
- Confusable skeletons and collisions with registered identifiers.
- Invisible characters, directional control characters, or characters disallowed by the profile.
- Field context, account privileges, and registration/rename behavior.
- How the name renders in actual fonts and UIs.

Detection should return a risk level or concrete reasons so policy can decide whether to accept, warn, require verification, or reject.

## 5. Policies for Usernames and Unique Identifiers

Usernames, slugs, organization codes, or group names may be used for search, login, sharing URLs, and determining ownership. For these fields, design a consistent workflow:

1. **Define grammar:** specify length, allowed characters, separators, scripts, and case rules.
2. **Normalize:** apply the chosen normalization—typically NFC if canonical equivalence is needed—and define whitespace and case handling explicitly.
3. **Check scripts:** analyze `Script`/`Script_Extensions` against the field's profile.
4. **Check confusables:** compute a skeleton using a UTS #39–compatible library and look up collisions requiring review.
5. **Check uniqueness:** verify the normalized identifier key in the database and enforce a unique constraint to prevent concurrent registration races.
6. **Store and display:** retain the original or policy-normalized form for display, store the comparison key separately, and apply context-appropriate output encoding when rendering to the UI.

Pseudocode example:

```text
candidate = parseUsername(request.username)
if candidate is invalid:
    reject("invalid_username")

normalized = normalizeAccordingToUsernamePolicy(candidate)
if not allowedByScriptProfile(normalized):
    reject("unsupported_script_combination")

skeleton = unicodeConfusableSkeleton(normalized)
if collidesWithProtectedOrExistingName(skeleton):
    requireReviewOrRejectAccordingToPolicy()

if normalizedIdentifierAlreadyExists(normalized):
    reject("username_unavailable")

save(originalOrPolicyNormalizedName, normalized, skeleton)
```

This pseudocode illustrates the steps, not a specific library API. Use a maintained Unicode implementation, pin the Unicode/UTS #39 data version in policy, and plan reviews when upgrading versions. A database unique constraint remains necessary because two concurrent requests can pass the pre-write check at the same time.

Do not rely on display names to grant privileges or identify accounts. Use an immutable internal ID. When a user changes their username, re-run the entire policy check and retain history/aliases per product requirements to prevent takeover of newly released names.

## 6. Internationalized Domain Names and URLs

Internationalized Domain Names (IDNs) allow Unicode characters in domain names. A domain rendered in Unicode may contain characters from another script that resemble Latin letters. This creates homograph risks: a user sees a hostname that looks like a familiar domain, while it actually resolves to a different domain.

When handling hostnames:

- Use an IDNA library matching the standard profile and version supported by the system; do not write conversion algorithms yourself.
- Parse URLs using a standard parser to separate scheme, hostname, port, path, and other components.
- Compare hostnames in their IDNA-processed ASCII A-label/Punycode form, and apply allowlist/denylist policies at exact domain boundaries.
- Do not validate hosts via simple substring matching; for instance, `trusted.example.attacker.invalid` is not the hostname `trusted.example`.
- When displaying suspicious Unicode domain names, consider showing the ASCII/Punycode form or clearly warning about the actual hostname.

Punycode is an ASCII representation for internationalized domain labels; it does not prove a domain is trustworthy. IDNA conversion, hostname validation, and TLS verification are distinct steps. A hostname with a valid TLS certificate can still be a lookalike domain impersonating a brand.

Do not inspect only the raw URL string prior to parsing. Parse the URL with a library, extract the exact hostname, and then apply policy. If a URL is rendered in HTML, still apply attribute-appropriate output encoding and validate the scheme/destination. URL encoding neither detects homographs nor replaces hostname verification.

## 7. Safe Display and User Support

Users often identify accounts or links by how they appear visually. Interfaces should help them understand which identifier is actually in use:

- For account names, display additional stable distinguishing details such as a verified avatar, organization, short ID, or verification status.
- For risky domain names, display the ASCII hostname or an explicit warning rather than rendering potentially misleading Unicode alone.
- In admin consoles, provide a code point/escaped view for suspicious names so operators can distinguish lookalike characters.
- When a skeleton collision is detected, surface the reason and the visually colliding name to support review workflows.
- Do not silently alter usernames on display; any transformation must be defined and consistent.

Example of what an admin console might show:

| Field | Value |
| --- | --- |
| Display name | `pаypal-support` |
| Notable code point | Second character is U+0430 CYRILLIC SMALL LETTER A |
| Detected scripts | Latin + Cyrillic |
| Confusable check | Skeleton matches a protected identifier |
| Action | Require review before allowing as an official representative name |

This illustrates how detection findings can be presented. Having mixed scripts or a skeleton collision should be evaluated under policy; one should not automatically assume malicious intent on the user's part.

When displaying any user-submitted content, still apply output encoding appropriate for HTML, attribute, JavaScript, or URL contexts. Confusable detection does not replace XSS protection. Do not use fonts or decorative symbols to "fix" strings prior to storage, as that can obscure actual data.

## 8. Logging, Search, and Existing Data Handling

Logs and internal search tools can also hide differences between characters. When investigating a spoofed account, operators need to inspect both the displayed string and its code point representation. You can record detected scripts, confusable check results, Unicode data version, and policy decisions, without logging unnecessary sensitive data.

For search, distinguish among:

- Searching display text, which may use appropriate normalization so users can find names with equivalent input.
- Exact identifier lookup, which must use the contract-defined normalized identifier key.
- Detecting confusing names, using the confusable skeleton as a separate review signal.

Do not collapse all three purposes into a single transformation. Using a skeleton as a search key or uniqueness key without assessing impact can cause false positives and prevent legitimate users from registering names.

When adding a new policy to a system with existing data, scan and generate reports for mixed-script cases, skeleton collisions, and disallowed characters. Prioritize by risk—such as high-privilege accounts, brand names, hostnames, and identifiers used in links. Notification, renaming, or verification workflows may be required; do not automatically mass-rename accounts without evaluating impact and rollback capability.

## 9. Testing Unicode Policies

A thorough test suite should cover both legitimate and suspicious cases:

| Category | Test case | Expected result |
| --- | --- | --- |
| Canonical equivalence | Precomposed character vs. equivalent combining sequence | Normalized and compared consistently per policy |
| Cross-script confusable | Latin `a` vs. Cyrillic `а` | Detect distinct code points and confusable potential |
| Mixed script | Name mixing Latin and Cyrillic in the same token | Apply field profile, warn, or reject per policy |
| Valid multi-script | Japanese name combining Han, Hiragana, and Katakana | Accepted if permitted by language profile |
| Common/Inherited | Valid punctuation, digits, and combining marks | Not flagged as mixed-script solely due to shared characters |
| Whole-script confusable | Two strings from different scripts that look nearly identical | Detected via appropriate confusable mechanism |
| IDN | Unicode hostname and corresponding ASCII/Punycode form | Parsed/compared via IDNA library and displayed per policy |
| Collision | Registering two names with colliding skeletons | Triggers defined warning/review workflow |
| Concurrency | Two concurrent requests registering the same normalized identifier | Unique constraint ensures only one record succeeds |
| Display/log | Strings with confusable characters in UI and logs | Ability to inspect actual code points/hostname when needed |

Test across actual fonts and UIs, because visual confusability depends on rendering. Also test across supported Unicode library versions to prevent inconsistent behavior between registration, login, admin, and search services.

## 10. Implementation Review Checklist

- Are data fields classified as free-form content, identifiers, hostnames, or technical codes?
- Is the normalization policy clearly defined and consistently applied?
- Are Unicode `Script`/`Script_Extensions` properties sourced from a maintained library?
- Are legitimate language-specific script combinations permitted?
- Is the confusable skeleton used as a detection signal rather than replacing the original identifier?
- Are collisions checked against protected accounts, brands, and system names?
- Do usernames have a normalized key, a unique constraint, and an immutable internal ID?
- Are hostnames parsed and validated using an IDNA library rather than manual string comparisons?
- Can UIs and logs surface exact code points or hostnames when warnings occur?
- Is there a review process for existing data and Unicode version updates?
- Are output encoding and authorization still enforced independently everywhere the data is used?

Confusable characters and mixed-script input must be handled according to context and explicit identifier policies. Combining purpose-appropriate normalization, script analysis, confusable detection, uniqueness controls, and transparent display reduces spoofing risks while continuing to support users writing in many languages.
