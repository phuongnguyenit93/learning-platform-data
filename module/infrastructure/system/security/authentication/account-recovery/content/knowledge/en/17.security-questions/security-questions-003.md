# Risks When Normalizing Security Answers

## Objectives and Context

In the **Security Questions** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, answer normalization directly determines whom the system accepts in password recovery, MFA, passkey, or authentication device flows. An operation that seems purely for "easier typing," such as stripping diacritics or removing spaces, can change the set of accepted answers.

This lesson focuses on four questions:

- Which transformations only unify representation, and which ones lose information?
- Why can two different answers pass the same verifier without breaking the hash function?
- How do we keep rules consistent across registration, verification, services, and versions?
- What should be done with legacy hashes when changing normalization policies?

Data examples, probabilities, and input limits in this lesson serve purely to illustrate design. No normalization rule turns biographical facts into evidence strong enough to allow changing MFA or registering a new passkey on its own.

OWASP warns against using security questions in new secure software; its handling guidance applies to legacy systems. Therefore, the techniques in this lesson help understand and control risks when maintaining or retiring legacy mechanisms, not a recommendation to add security questions to new products. See [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html).

## 1. Normalization Changes the "Correct Answer" Condition

Suppose a user registers answer s. The service applies normalization function f, encodes the result into bytes, and stores a verifier using a password key derivation function, abbreviated as KDF.

~~~text
At registration:
    canonical = f(s)
    verifier  = KDF(UTF8(canonical), salt, parameters)

At verification of answer x:
    candidate = f(x)
    verify UTF8(candidate) against stored verifier
~~~

After this step, the system no longer checks "x is verbatim identical to s." It checks according to the equivalence relation induced by f.

~~~text
x is accepted when:
    f(x) = f(s)

Set of answers equivalent to s:
    E_f(s) = { x | f(x) = f(s) }
~~~

If f only lowercases, "LAN", "Lan", and "lan" can fall into the same set. If f also strips diacritics, "Hoa", "Hòa", "Hóa", and "Họa" can be merged further.

This is a **normalization collision**, not a cryptographic collision. Two inputs became the same byte sequence before entering the KDF. Increasing hashing cost or changing the salt cannot re-separate information that has already been discarded.

Therefore, the normalization function is part of the authentication policy. Modifying that function can change who the system accepts even without modifying the hashing algorithm.

## 2. Distinguishing Operations Often Lumped Together as Normalization

| Operation group | Examples | Impact to recognize |
| --- | --- | --- |
| Unicode normalization | NFC, NFD, NFKC, NFKD | Unifies equivalences defined by Unicode |
| Case conversion | Convert everything to lowercase | Merges values differing in uppercase and lowercase |
| Whitespace handling | Trim ends, collapse multiple spaces | Changes which whitespace positions or types are distinguished |
| Transliteration | Convert "đ" to "d" | Applies language rules that may lose information |
| Stripping marks or symbols | Remove tone marks, hyphens, apostrophes | Merges names or strings users may wish to distinguish |
| Approximate matching | Tolerate one character typo | Expands acceptance condition by distance or score |
| Truncation | Keep only first n characters or n bytes | Drops the entire tail of the secret |

These operations do not serve the same purpose and should not be lumped into a single generic function named "cleanString".

Normalization must also be separated from output protection. Normalizing answers does not replace parameterized queries to prevent SQL injection or output encoding to prevent XSS. Conversely, storing an HTML-escaped string as input to the KDF can cause the same answer to be processed differently across interfaces.

## 3. Unicode: Identical Visual Characters Do Not Mean Identical Code Sequences

### 3.1. Canonical Equivalence

Some characters can be represented by a single precomposed code point or by a base character with a combining mark.

~~~text
Form 1: H + ò + a
        U+0048 U+00F2 U+0061

Form 2: H + o + combining grave accent + a
        U+0048 U+006F U+0300 U+0061
~~~

Both forms represent the same word "Hòa". If strings are compared or hashed directly without appropriate rules, differences in input method can cause legitimate users to be rejected.

Unicode defines NFC/NFD according to canonical equivalence; NFKC/NFKD also handle compatibility equivalence. NFC favors composed forms, while NFD favors decomposed forms. See [Unicode UAX #15](https://www.unicode.org/reports/tr15/).

### 3.2. Compatibility Equivalence Is Broader

| Illustrative input | NFC | NFKC |
| --- | --- | --- |
| Precomposed ò and o with combining grave accent | Produces same canonical form | Produces same canonical form |
| Fullwidth Latin A U+FF21 | Kept distinct from regular A | Mapped to A |
| Circled digit one U+2460 | Kept distinct from digit 1 | Mapped to digit 1 |

Merging compatibility variants can be useful for certain data types, but for authentication secrets one must specify clearly which distinctions are permitted to be lost.

### 3.3. What Unicode Normalization Does Not Do Automatically

- NFC does not automatically turn "Hòa" into "Hoa".
- NFC does not automatically turn "Đào" into "Dao".
- NFC does not automatically strip whitespace or convert to lowercase.
- Applying NFD and then removing combining marks is an additional lossy transformation.

This lesson's policy uses NFC as an example of narrowly scoped representation unification. This is not a claim that NFC is sufficient to ensure security for the entire security question mechanism.

In Java, the corresponding API is `java.text.Normalizer` and `Normalizer.Form` values. See [Java Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html).

## 4. Stripping Diacritics and Transliteration Can Merge Many Secrets

Consider a hypothetical policy: lowercase, Unicode decomposition, and remove combining marks.

| Original answer | Result of hypothetical policy |
| --- | --- |
| Hoa | hoa |
| Hòa | hoa |
| Hóa | hoa |
| Họa | hoa |

If a user registers "Họa", someone who only knows or guesses "Hoa" can also pass that verifier.

This is not merely a spelling detail. It changes guessing probabilities. In the following illustrative distribution:

~~~text
P(Hoa) = 10%
P(Hòa) = 15%
P(Hóa) =  5%
P(Họa) = 20%
Other answers = 50%
~~~

Before merging, a single candidate among the four values above has a maximum probability of 20%. After merging, the "hoa" class accounts for 50%. One guess can cover all four cases.

For a deterministic transformation f and the same input distribution:

~~~text
P(f(A) = z) = sum of P(A = a) over all a satisfying f(a) = z
~~~

Merging classes adds no uncertainty to a secret. The actual reduction depends on the data; remaining bits cannot be inferred solely from the length of the normalized answer.

Another implementation error is assuming that removing combining marks converts all Vietnamese text to ASCII. The character "đ" does not automatically become "d" under that operation. If custom mappings are added, the newly merged value classes must be evaluated as well.

Rules that assist searching people's names and rules for verifying a secret have different purposes. Do not reuse a search feature's transliterator for recovery answers.

## 5. Uppercase, Lowercase, and Locale

### 5.1. Default Locale Can Make Results Server-Dependent

In Java, `toLowerCase()` uses the default locale. With a Turkish locale, uppercase I can become dotless ı; another locale may yield i.

If the registration node and verification node have different default locales, the same input can yield two different strings. A locale must be specified explicitly when policy intentionally lowercases; `Locale.ROOT` avoids default-locale dependence, though it does not eliminate the loss of case distinction. See [Java String: toLowerCase](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#toLowerCase()).

### 5.2. Lowercasing Is Not the Whole Case-Insensitive Matching Problem

Do not assume the following methods always define the same set of values:

~~~text
Convert to lowercase then compare
Convert to uppercase then compare
Use equalsIgnoreCase
Use Unicode case folding
Use a language-specific Collator
~~~

For instance, string uppercasing rules can convert ß into two characters SS. Representation changes can also alter length. Therefore, a policy name like "case-insensitive" is insufficient for consistent implementation; the exact transformation and corresponding version must be specified.

If a legacy system promised case-insensitivity, preserve that record's exact contract during migration. Do not silently switch to another matching method just because an API has a similar name.

## 6. Whitespace, Invisible Characters, and Transformation Order

### 6.1. "Strip Whitespace" Is an Underspecified Description

At minimum, specify:

- Strip at the ends only or also internally?
- Handle only ASCII space U+0020 or multiple whitespace types?
- Keep one space between words or remove all?
- How to handle tabs, newlines, non-breaking spaces, and zero-width characters?
- Are whitespace-only strings rejected before or after transformation?

In Java, `trim()` handles boundary characters with code values up to U+0020. `strip()` relies on Java's whitespace rules. The two methods are not equivalent. See [Java String: trim and strip](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#strip()).

Specifically, `Character.isWhitespace` does not treat U+00A0 as whitespace, even though it is a non-breaking space. See [Java Character.isWhitespace](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Character.html#isWhitespace(int)).

### 6.2. Same Transformations in Different Order Can Yield Different Results

Consider a string consisting of U+00A0, "Lan", then U+00A0. In an example using Java `strip()`:

~~~text
NFKC then strip:
    U+00A0 Lan U+00A0
    -> U+0020 Lan U+0020
    -> Lan

strip then NFKC:
    U+00A0 Lan U+00A0
    -> U+00A0 Lan U+00A0
    -> U+0020 Lan U+0020
~~~

The final results differ. Saying "both services use NFKC and strip" does not prove they share the same policy.

Similarly, adding case conversion, diacritic removal, or truncation to the pipeline requires re-specifying the order. Transformations must not be treated as freely commutative.

### 6.3. Do Not Automatically Remove All Invisible Characters

Some formatting characters can affect rendering or letter joining. Deleting all of them without a documented policy can both merge inputs and corrupt valid text in certain languages.

If a character category is unsupported, a clearer approach is to reject that input according to a versioned policy and guide the user appropriately. Rejection must also consider accessibility and language support; an example blocklist cannot be assumed suitable for every system.

## 7. Lookalike Characters Are Not Necessarily Unicode Equivalent

Latin letter a (U+0061) and Cyrillic letter а (U+0430) can look nearly identical yet are two distinct characters. NFC does not make them the same character.

Unicode provides confusable character analysis in UTS #39. That mechanism helps identify risk; one should not take a confusable-detection skeleton and use it by default as the secret value for verification. See [Unicode UTS #39](https://www.unicode.org/reports/tr39/).

Risk arises if a UI layer replaces "lookalike" characters while the server keeps them intact; or if a support tool displays strings without recognizing the difference.

Handling must remain consistent with the registered policy. For unsupported input, provide an appropriate message; do not silently map to another letter to force an answer match.

## 8. Bytes, Length, and Encoding Errors Are Also Part of Policy

### 8.1. String Length Has Multiple Units

A limit of "256 characters" needs to state clearly whether it means:

- 256 Java UTF-16 code units.
- 256 Unicode code points.
- 256 grapheme clusters.
- Or 256 bytes after UTF-8 encoding.

These units are not interchangeable. A supplementary character can take two UTF-16 code units; a displayed character can contain multiple code points. Slicing with `substring` can also split a surrogate pair in half.

Resource limits are needed right at the request ingestion layer and checked again after normalization, because the pipeline can change length. If limits are exceeded, reject per contract; do not truncate the tail to make input fit the KDF.

Some KDFs or libraries have byte-based input limits. For example, OWASP notes the 72-byte limit of most bcrypt implementations. Actual library behavior must be checked, especially with UTF-8; do not let the tail of an answer be silently ignored. See [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#input-limits-of-bcrypt).

### 8.2. Replacing Malformed Data Can Erase Distinctions

If a decoder replaces malformed UTF-8 bytes with a replacement character instead of reporting an error, different byte sequences can map to the same character string.

Java `CharsetDecoder` allows choosing to report errors, ignore, or replace. For authentication data, the decoding contract must be clearly defined from the start of data ingestion. See [Java CharsetDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetDecoder.html).

In the reverse direction, encoding strings containing lone surrogates must also be handled. Invalid input should not automatically become replacement byte sequences before the KDF.

A UTF-8 encoder configured with `REPORT` can reject such data. An encoder cannot recover original bytes if an earlier layer already replaced them. See [Java CharsetEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetEncoder.html).

### 8.3. Decode Only According to the Protocol Contract

Do not repeatedly call URL decode or HTML decode on answers "just to be sure." For example, a percent-encoded sequence might be literal user-entered data, not a request for extra decoding.

Request decoding, text normalization, and UTF-8 encoding for the KDF must be separately documented steps. Each layer modifying the string on its own makes overall behavior unpredictable.

## 9. Java Example: A Narrowly Scoped NFC Policy

The example below illustrates a **hypothetical policy version for a legacy component**:

- Preserves diacritics, case, and leading/trailing whitespace.
- Unifies canonical equivalence only via NFC.
- Rejects empty strings, whitespace-only strings, malformed UTF-16, and certain unsupported character categories.
- Encodes UTF-8 in error-reporting mode, without truncating input.

The limits serve to illustrate resource controls, not secret strength requirements. This policy intentionally rejects characters in the `FORMAT` category; that choice may exclude valid input in some languages. Supported scope must be designed before real deployment and must not be retroactively applied to legacy hashes.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public final class AnswerCanonicalizerV2 {
    public static final String VERSION = "ANSWER_NFC_V2";

    private static final int MAX_RAW_CODE_UNITS = 1024;
    private static final int MAX_CANONICAL_CODE_POINTS = 256;
    private static final int MAX_UTF8_BYTES = 1024;

    private AnswerCanonicalizerV2() {
    }

    public static byte[] canonicalBytes(String raw) {
        if (raw == null || raw.isEmpty()) {
            throw new IllegalArgumentException("ANSWER_REQUIRED");
        }
        if (raw.length() > MAX_RAW_CODE_UNITS) {
            throw new IllegalArgumentException("ANSWER_TOO_LONG");
        }

        requireWellFormedUtf16(raw);
        String canonical = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        int codePoints = canonical.codePointCount(
                0, canonical.length());
        if (codePoints == 0
                || codePoints > MAX_CANONICAL_CODE_POINTS) {
            throw new IllegalArgumentException("ANSWER_LENGTH");
        }

        boolean unsupported = canonical.codePoints().anyMatch(cp ->
                Character.isISOControl(cp)
                || Character.getType(cp) == Character.FORMAT
                || cp == 0xFFFD);
        if (unsupported) {
            throw new IllegalArgumentException("ANSWER_UNSUPPORTED");
        }

        boolean onlySpaces = canonical.codePoints().allMatch(cp ->
                Character.isWhitespace(cp)
                || Character.isSpaceChar(cp));
        if (onlySpaces) {
            throw new IllegalArgumentException("ANSWER_REQUIRED");
        }

        try {
            ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(canonical));

            if (encoded.remaining() > MAX_UTF8_BYTES) {
                throw new IllegalArgumentException("ANSWER_BYTES");
            }

            byte[] bytes = new byte[encoded.remaining()];
            encoded.get(bytes);
            return bytes;
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("ANSWER_ENCODING");
        }
    }

    private static void requireWellFormedUtf16(String value) {
        for (int i = 0; i < value.length(); i++) {
            char current = value.charAt(i);

            if (Character.isHighSurrogate(current)) {
                if (i + 1 >= value.length()
                        || !Character.isLowSurrogate(
                                value.charAt(i + 1))) {
                    throw new IllegalArgumentException("ANSWER_ENCODING");
                }
                i++;
            } else if (Character.isLowSurrogate(current)) {
                throw new IllegalArgumentException("ANSWER_ENCODING");
            }
        }
    }
}
~~~

The function returns bytes so the KDF layer uses the prescribed encoding. It does not hash, verify hashes, or decide whether the requester is allowed to recover.

The error codes in the example are internal signals. Public APIs must map them in context to avoid revealing account existence or verifier details. Never place raw strings, canonical strings, or byte arrays into error messages, logs, or traces.

For records with a different version, the server must select the handler matching that version. Naming something V2 does not mean all legacy rules may be replaced by the function above.

## 10. Registration and Verification Must Share the Same Contract

A complete pipeline needs to define both which steps occur and which steps must not be implicitly added.

~~~mermaid
flowchart TD
    A["Size-bounded request"] --> B["Decode and parse per protocol"]
    B --> C["Select record in correct account and tenant"]
    C --> D["Read normalization version from server data"]
    D --> E{"Version supported?"}
    E -- "No" --> F["Do not verify with a guessed policy"]
    E -- "Yes" --> G["Validate input and normalize per exact version"]
    G --> H["Encode bytes per contract"]
    H --> I["Invoke KDF verify API"]
    I --> J["Legacy component match result"]
    J --> K["Recovery policy evaluates independent evidence"]
~~~

Verifier records need to carry or link to the following information:

| Information | Role |
| --- | --- |
| Tenant, account, question ID | Avoid accidentally using another person's or scope's verifier |
| Normalization policy version | Identify the exact pipeline that produced the KDF input |
| Encoding rule | Unify input byte sequence |
| KDF algorithm, parameters, salt, and hash | Support verification with the appropriate library |
| Active or retired status | Stop accepting verifiers that have been superseded |

This is the data model of the illustrative service, not the metadata structure of this lesson.

Versions must be server-controlled. Do not allow requests to send "use an easier version," and do not default to the newest version when a record lacks metadata. Unknown cases must route to a designed handling workflow, not guess by trying a barrage of rules.

Frontend can assist input entry, but backend is where the authoritative contract is enforced. If frontend silently strips diacritics before sending, backend receives lossy input and cannot re-verify the original intent.

In multi-service systems, share versioned specifications and test vectors. Simply calling something "lowercase" does not guarantee Java, JavaScript, and a database collation share the same matching conditions.

## 11. Changing Policy and Handling Legacy Hashes

### 11.1. Migration Cannot Be Done by Only Updating Version Labels

Suppose the current verifier was created from:

~~~text
V1:
    lowercase + strip diacritics + remove whitespace
~~~

Later the development team decides to use NFC and preserve all remaining distinctions.

If only metadata is changed from V1 to V2, the input fed into the KDF at verification time no longer matches the hash creation process. Legitimate users may be rejected.

More importantly, the hash of a diacritic-stripped value does not reveal whether the original was "Hoa", "Hòa", or "Họa". That information cannot be recovered from the hash to create a new diacritic-sensitive verifier.

### 11.2. Do Not Try Every Rule Until Something Matches

A quick fix often looks like:

~~~text
Try raw
If wrong, try trim
If wrong, try lowercase
If wrong, try stripping diacritics
If wrong, try legacy rule
Accept if any method matches
~~~

This turns the acceptance condition into the union of multiple input sets. It can also turn one request into multiple candidate checks and multiple resource-intensive KDF calls.

That a verifier only matches after a fallback branch does not prove that branch is safe. Each record needs a deterministic policy rather than a speculative list of fallbacks.

### 11.3. Raising KDF Cost and Changing Normalization Are Separate Tasks

After verifying under the exact legacy rule, the system may have sufficient input to upgrade KDF cost while preserving the old equivalence relation. That does not restore distinctions that were already stripped.

If you want to change the equivalence relation or enroll a new recovery option, you need a process with sufficiently trusted independent evidence. Do not rely solely on a legacy answer to let a requester redefine secrets, disable MFA, or change recovery channels.

An appropriate migration path typically is:

1. Identify which versions actually exist.
2. Stop adding new users to the security question mechanism.
3. Maintain the legacy verifier under controlled conditions during the transition period.
4. When the user can authenticate with an appropriate method, guide them to set up an alternative recovery option.
5. Revoke legacy verifiers after migration and handle data per retention policy.

### 11.4. Runtime Upgrades Also Need Review

Do not claim every Unicode upgrade alters NFC results for all strings; Unicode maintains stability guarantees. Nevertheless, the overall pipeline still depends on case mappings, character classification, libraries, newly supported scripts, and application code.

Document the execution environment matching the specification and run compatibility cases when upgrading the JDK or replacing libraries. Do not handle discrepancies by automatically adding a more permissive normalization branch.

## 12. Illustrative Test Cases for the V2 Policy

The table below describes results strictly according to the example function, not a recommendation to apply retroactively to existing data. Strings with `\u` notation are written as Unicode escapes to show code points clearly.

| Input A | Input B or condition | Result under V2 |
| --- | --- | --- |
| `H\u00F2a` | `Ho\u0300a` | Same NFC form, same UTF-8 bytes |
| `Hoa` | `Hòa` | Different |
| `LAN` | `Lan` | Different |
| `" Lan "` | `"Lan"` | Different because leading/trailing spaces are preserved |
| `Lan\u00A0` | `Lan\u0020` | Different because NFC does not merge those two spaces |
| `\uFF21` | `A` | Different |
| `\u2460` | `1` | Different |
| Latin `a` U+0061 | Cyrillic `а` U+0430 | Different |
| `Lan\u200B` | Contains ZERO WIDTH SPACE in FORMAT category | Rejected per the example's choice |
| Lone high surrogate `\uD800` | Invalid UTF-16 | Rejected |
| String with only U+0020 and U+00A0 | No non-whitespace content | Rejected |
| String exceeding raw limit | Even if normalization could shorten it | Rejected before deep processing |

Beyond specific values, verify the following invariants in design:

- Same version and same valid input yield the same output across processing nodes.
- Registration and verification use the same step order, encoding, and limits.
- Repeated NFC normalization does not alter an already-normalized result; this property does not prove other lossy steps are safe.
- Unsupported versions do not silently fall back to another policy.
- Requesters cannot bypass attempt budgets by changing case, diacritics, or sessions.
- Exceeding limits leads to rejection, not truncation.
- Do not log raw answers, normalized answers, or hashes usable to probe answers.
- A match result does not automatically grant a session or permission to change authentication methods.

This is a set of requirements for building tests for an implementation; this lesson does not report having executed program tests.

## 13. Permissive Matching Makes Abuse Control Harder

Stripping diacritics, auto-correcting typos, or accepting edit distances can help some users recall approximate answers. At the same time, those approaches expand the acceptance region around each value.

If multiple variants are also tested for a single request, a limit of "five requests" no longer means five candidates tested. Budgets must consider actual work and processing paths, while avoiding widening matching conditions in the first place.

Attempt limit keys should bind to the account or case on the server side, combined with source and service-wide controls. Do not use the verbatim answer as the sole key: changing one space could create a new key. Also do not log answers or fast hashes of them into telemetry to distinguish attempts; a small answer space can allow reverse probing.

Feedback like "matched after stripping diacritics," "off by one character," or "second question matched" also helps requesters adjust step by step. Unverified recovery APIs should not become approximate personal-fact testing tools.

Conversely, rejecting unsupported input must not automatically lead to locking the entire account. Users still need to be able to sign in with other valid methods and reach an appropriate support workflow.

## 14. Design Example: Supporting Vietnamese While Holding Recovery Boundaries

Suppose a legacy system stores a relative's name as an answer. The user entered "Hòa", while another keyboard sends a combining-diacritic form. Meanwhile, an attacker only guesses "Hoa".

There are two hypothetical fixes:

| Approach | Legitimate user with combining-diacritic form | Attacker guessing only "Hoa" | Consequence |
| --- | --- | --- | --- |
| Strip all diacritics before verification | May be accepted | May be accepted | Expands answer class to unaccented names |
| Normalize to NFC per established contract | Can unify "Hòa" representation | Remains distinct from "Hòa" | Narrowly solves representation differences |

However, the second approach only works properly for verifiers created under the same contract. If legacy hashes were created directly from unnormalized strings, one cannot arbitrarily switch the verifier to NFC and assume the data migrated itself.

Even when an answer matches, the system still lacks independent evidence sufficient to disable MFA or add a passkey. Recovery must rely on remaining controlled methods, valid recovery codes, or another designed verification workflow.

When evidence satisfies policy, the issued recovery grant must be bound to the account, case, action, and expiration; and consumed once upon completion. After a suspected compromise incident, the system must also handle sessions, refresh tokens, old grants, and notifications according to the risk scope. A normalization bug must not become a reason to skip those steps.

## 15. Application Boundaries in the Account Recovery Module

Do not use the same answer normalization pipeline for every input type:

| Input | Processing boundary |
| --- | --- |
| Legacy security answers | According to the versioned policy attached to the verifier |
| Passwords | According to a separate password contract; never inherit answer diacritic-stripping rules |
| Tokens or recovery codes | According to the format and matching rules designed for that code type |
| Account identifiers | According to identifier policy, separated from secret handling |
| Passkey data and signatures | According to cryptographic protocols and libraries; never pass through answer text cleaners |
| Display and search data | For display or search purposes, never deciding which secret matches |

A seemingly convenient change in a string-handling library can affect multiple recovery branches if these boundaries are unclear. In particular, do not lowercase or strip characters in tokens just because that rule was used for answers.

When reviewing a design, determine precisely **which set of inputs is treated as the same answer, under which version that set was created, and which permissions a match is allowed to affect**. Clarifying these three points avoids both rejecting legitimate users and widening recovery authority to someone who only knows an easily guessed variant.
