# Unicode: Limitations of Normalization for Name Security and Confusable Characters

## Learning Objectives

Usernames, account names, domain names, organization identifiers, and display names can contain Unicode. When two names **look alike** yet have different character sequences, it creates risks such as impersonation, registering lookalike brand names, UI confusion, or data key collisions after transformation.

After this lesson, you will be able to:

- Distinguish **canonical equivalence**, **compatibility equivalence**, and **visual confusability**. They are not the same problem.
- Explain the limitations of `java.text.Normalizer.normalize(...)` and `isNormalized(...)`: **NFC/NFKC are neither detectors for all confusing names nor a complete security defense**.
- Recognize Latin–Cyrillic homographs, fullwidth characters, ligatures, characters that can vanish visually, invisible format characters, and cross-script differences.
- Design an **identifier profile** (allowed character set, length, case, normalization form, forbidden characters, uniqueness rules), addressing Unicode risks by context rather than applying a single generic trick.
- Understand how **Unicode Technical Standard #39 (UTS #39)** provides confusable detection, mixed-script checks, and restriction levels; recognize that skeletons are for **internal comparison**, not for display names or automatically renaming accounts.
- Write a runnable Java 17+ example testing **Unicode equivalence**, **lookalike yet non-equivalent characters**, **normalizations that alter characters**, **checking raw input before transformation**, and a strictly scoped ASCII login profile.
- Build a test checklist for name data, migration/collision policies, and UI protections while **not arbitrarily excluding valid languages** when the product needs Unicode support.

**Context:** *Unicode* topic. This lesson uses **current** APIs and standards, including `java.text.Normalizer` in Java SE 26, Unicode Standard Annex #15, Unicode Standard Annex #31, and Unicode Technical Standard #39 for Unicode 18.0. It does not apply solutions unsuitable for modern Java/Unicode.

## 1. Why Is Unicode Normalization Alone Insufficient to Protect Names?

A system that only calls:

```java
String key = Normalizer.normalize(input, Normalizer.Form.NFC);
```

solves **one important part**: *canonically equivalent* character sequences converge to the same NFC form. Yet it **cannot** answer:

- Did the user enter a **Cyrillic а** (`U+0430`) that closely resembles **Latin a** (`U+0061`)?
- Does the string contain **ZERO WIDTH JOINER** (`U+200D`) or hard-to-spot control/format characters?
- Does the string mix two scripts unusually, or create a name very similar to an existing account?
- Does the name conform to specific rules for **username**, **display name**, **domain name**, or **password**?
- Does normalization collapse two distinct accounts into **one unique key**, causing a collision?
- Do two strings look identical when rendered with the active font, browser, and bidirectional (bidi) ordering?

```text
Unicode Input
    |
    +--> Normalization (UAX #15)
    |       canonical / compatibility equivalence
    |
    +--> Identifier profile (UAX #31 / application policy)
    |       character set, length, case, marks, exclusion rules
    |
    +--> Unicode security checks (UTS #39)
    |       confusables, restriction levels, script mixing...
    |
    +--> Business/security checks
            uniqueness, protected names, impersonation warnings,
            UI display, conflict-resolution workflows
```

**Never replace the entire diagram with a single `normalize` call.** Normalization is only a Unicode transformation; name security is deciding **which names are accepted, assigned to whom, and how they are displayed/compared**.

## 2. Three Easily Confused Concepts: Canonical, Compatibility, and Confusable

### 2.1. Canonical Equivalence

An accented letter can be represented by a precomposed character or by base letter + combining mark:

```text
U+00E9        "é"
U+0065 U+0301 "e" + COMBINING ACUTE ACCENT
```

These two forms are **canonically equivalent**. Example:

```java
String one = "caf\u00E9";
String two = "cafe\u0301";

System.out.println(one.equals(two)); // false

boolean sameNfc =
        Normalizer.normalize(one, Normalizer.Form.NFC)
            .equals(Normalizer.normalize(two, Normalizer.Form.NFC));
// sameNfc == true
```

This is an illustrative snippet inside a method, not a standalone `main` program. `String.equals` compares code unit contents; it **does not normalize automatically**.

Canonical normalization must also handle the ordering of combining marks per Unicode. Never “strip accents then re-add” to mimic NFC/NFD.

### 2.2. Compatibility Equivalence

Some characters are not canonically equivalent yet are declared by Unicode as **equivalent for compatibility purposes**. Examples:

- `U+FF21 FULLWIDTH LATIN CAPITAL LETTER A` (Ａ) and `U+0041 LATIN CAPITAL LETTER A` (A).
- `U+FB03 LATIN SMALL LIGATURE FFI` (ﬃ) and the sequence `ffi`.

```java
String fullwidthA = "\uFF21";
String asciiA = "A";

boolean sameNfc =
        Normalizer.normalize(fullwidthA, Normalizer.Form.NFC)
            .equals(asciiA); // false

boolean sameNfkc =
        Normalizer.normalize(fullwidthA, Normalizer.Form.NFKC)
            .equals(asciiA); // true
```

**NFKC/NFKD can lose distinctions** that NFC/NFD preserve. For a system wanting to fold fullwidth/ASCII when building search keys, this can be useful. For legal names, data requiring preservation, or namespaces with specific semantics, folding may be an unwanted change.

All four forms remain supported by Java:

| Form | Equivalence Handled | Result |
| --- | --- | --- |
| `NFC` | Canonical | Decomposes then canonically composes when possible |
| `NFD` | Canonical | Canonically decomposes and normalizes mark order |
| `NFKC` | Compatibility (including canonical) | Compatibility-decomposes then canonically composes |
| `NFKD` | Compatibility (including canonical) | Compatibility-decomposes |

No single form guarantees suitability for **all identifier types**. Unicode UAX #15 and UAX #31 present choices by purpose.

### 2.3. Visual Confusability / Homoglyphs

The name `paypal` (all Latin) and `p\u0430ypal` (second character **U+0430 CYRILLIC SMALL LETTER A**) can look nearly identical in many fonts. Yet Latin `a` and Cyrillic `а` are **different characters**, neither canonically nor compatibility equivalent in this example.

```java
String genuine = "paypal";
String lookalike = "p\u0430ypal";

boolean sameNfc =
        Normalizer.normalize(genuine, Normalizer.Form.NFC)
            .equals(Normalizer.normalize(lookalike, Normalizer.Form.NFC));
// false

boolean sameNfkc =
        Normalizer.normalize(genuine, Normalizer.Form.NFKC)
            .equals(Normalizer.normalize(lookalike, Normalizer.Form.NFKC));
// false
```

That is a **visual confusable** risk that simply calling `normalize` does not detect. In UTS #39, confusable detection is a separate mechanism; do not assume “if NFKC didn't catch it, there is no risk”.

**Why do they remain distinct?** A Cyrillic letter serves its own linguistic role, not as a broken copy of a Latin letter. Just because shapes can look similar does not mean Unicode should merge them into the same code point. Name protection must **avoid breaking multilingual content**.

### 2.4. Quick Comparison

| Pair / Phenomenon | Does `NFC` fold? | Does `NFKC` fold? | Additional Security Policy Needed? |
| --- | --- | --- | --- |
| `é` and `e + U+0301` | Yes | Yes | Still need naming/uniqueness rules |
| `Ａ` and `A` | No | Yes | Yes, because it can cause collisions |
| `ﬃ` and `ffi` | No | Yes | Yes, because compatibility distinction is lost |
| Latin `a` and Cyrillic `а` | No | No | Yes, needs confusable/mixed-script policy |
| String with invisible `U+200D` | Not removed | Not removed | Yes, according to script context |
| Names differing in case | Does not case-fold | Does not replace full case-fold | Yes, if names are designed case-insensitive |

**NFKC is not “confusable detection”**. Even when some characters fold, others remain distinct code points yet are easily misread by users.

## 3. Limitations of `java.text.Normalizer`

`java.text.Normalizer` is the current standard API in `java.base`, with two key methods:

```java
Normalizer.isNormalized(text, Normalizer.Form.NFC);
Normalizer.normalize(text, Normalizer.Form.NFC);
```

- `isNormalized(...)` checks whether a string is already in a specific normal form; it does not verify the string is **safe** as a username.
- `normalize(...)` transforms the character sequence per form; it does not check permitted names, scripts, ownership history, or protected-name lists.
- `String` is immutable: normalize returns an output string and **does not mutate the input**.
- Text can be properly Unicode-normalized yet **still contain dangerous or misleading characters in a specific context**.
- Normalization is not complete case folding, spell checking, Vietnamese transliteration, HTML/SQL filtering, or bidi handling.
- Already-normalized data can change after concatenation with another Unicode segment; if rules require a normal form, re-normalize **the full value** when needed.

Example string with `ZERO WIDTH JOINER`:

```java
String invisible = "us\u200Der";
String nfc = Normalizer.normalize(invisible, Normalizer.Form.NFC);

boolean remains =
        nfc.contains("\u200D"); // true
```

`U+200D` does not disappear here. **Do not automatically strip all invisible format characters in every language**: joiners serve legitimate roles in certain scripts and emoji sequences. Policy must depend on input field type and supported user base.

### `isNormalized == true` Is Not a Security Condition

A nickname containing Cyrillic letters resembling Latin can be completely NFC while still posing an impersonation risk. Therefore:

```java
if (Normalizer.isNormalized(input, Normalizer.Form.NFC)) {
    // Only know input is already NFC.
    // DO NOT infer input is safe or non-confusable.
}
```

This illustrates the logic flow. Do not conflate “is NFC” and “safe to issue as a username” into the same boolean.

## 4. Why Consider Normalization *Before and After* Validation?

A subtle trap: **even NFC can convert certain non-ASCII characters into ASCII** via canonical mapping. For example, **`U+212A KELVIN SIGN` (K)** has a canonical decomposition to the letter **K** (`U+004B`).

```java
String raw = "\u212Aen";
String afterNfc = Normalizer.normalize(raw, Normalizer.Form.NFC);

// afterNfc.equals("Ken") == true
```

Suppose the security goal is **accepting only inputs typed from the ASCII character set**. If the application normalizes first and then validates:

```java
String key = Normalizer.normalize(input, Normalizer.Form.NFC);

if (key.matches("[A-Za-z0-9_]{3,20}")) {
    // SKIPPED checking whether the original input was truly ASCII.
}
```

then `"\u212Aen"` passes the check because it became `"Ken"`. That is the **difference between “allowing only ASCII characters in the canonical output” and “allowing only ASCII in raw input”**.

**Both choices can be valid depending on the product**, yet the contract must state which one applies:

- **Profile A — raw ASCII-only:** reject non-ASCII input **before** any transformation that might narrow characters. Suitable for certain machine/admin usernames, though restrictive for multilingual users.
- **Profile B — canonical-key ASCII:** may accept certain Unicode characters mapping to ASCII, if the policy is documented and collisions are handled. Must not be called “raw ASCII-only”.
- **Profile C — Unicode usernames:** select an allowed Unicode subset, normalization/case handling, confusable checks, and existing-name conflict procedures. Cannot be built properly with an ASCII regex alone.

When applying multi-step validation, consider **both the raw representation and the canonical representation**, because a transformation can reveal or mask conditions that another validation step relies on.

## 5. Identify Protected Entities and Namespaces Before Choosing Rules

The same string can be valid in one field and invalid in another:

| String Type | Goal | Recommended Policy |
| --- | --- | --- |
| **Username/login handle** | Distinguish accounts, prevent impersonation, uniqueness | Clear identifier profile; consistent normalization and case policy; protected names, collision/confusable warnings |
| **Display name** | Show user's name in their actual language | Broader Unicode support; preserve valid spellings; handle control/display characters; flag spoofing of official labels |
| **Organization / verified label** | Prevent impersonating trusted entities | Authorization workflow, verified badges, reserved names, and confusable alerts |
| **Domain/hostname** | Identify network target per domain standards | Use IDNA/UTS #46 per protocol with suitable libraries; do not call NFKC and treat as a safe domain |
| **Email address** | Identify exact mailbox | Distinguish local part and domain; do not apply one global lowercase/normalize rule across the whole address |
| **Password/secret/token** | Verify exact credentials | Follow secret protocol/standards; do not normalize or casefold away distinctions without a contract |
| **Filename/path** | Access the right filesystem resource | Account for target filesystem matching; handle path traversal/permissions separately; do not rely on NFC/NFKC against traversal |

In particular, **Unicode display names should not be forced into ASCII** merely because an example illustrates a strict security profile. Vietnamese users need accented names; users of other scripts have the same need. A product can pair a **narrow technical username** with a **broad Unicode display name** guarded by appropriate UI protections.

### Lesson on “Do No Harm to Legitimate Users”

- A Cyrillic name is **completely valid** in languages using Cyrillic.
- Mixing Latin and Han/Kana can be normal writing in certain languages.
- A joiner can be required in certain scripts; banning it unconditionally blocks users from typing valid names.
- Visually similar names do not automatically mean the same account or malicious intent.

Confusable flags are **risk signals**, not automatic proof of bad intent. Responses (warnings, asking for another name, extra verification, restricting official badges) should match the service type and false-positive cost.

## 6. Complete Java 17+ Example: Normalization and an ASCII Username Profile

The following standalone example uses only **Java SE**, with no ICU4J or external libraries. It demonstrates:

1. Canonical equivalents differ in raw bytes yet match after NFC.
2. Latin/Cyrillic confusables **remain distinct** after both NFC and NFKC.
3. NFKC converts fullwidth A and ligatures via compatibility mappings.
4. NFC can convert Kelvin sign into K.
5. A **strict raw ASCII profile** rejects characters outside the allowed set **before** normalizing and lowercasing.
6. Zero width joiner is not removed by NFC.
7. A narrow English username policy does not mean an accented Vietnamese Unicode name is “unsafe”; it is simply **outside the deliberately chosen profile**.

Create **`SecureNamesDemo.java`** with the full content below:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public final class SecureNamesDemo {
    private static final Pattern ASCII_INPUT =
            Pattern.compile("[A-Za-z0-9_]{3,20}");

    private static String strictAsciiKey(String candidate) {
        Objects.requireNonNull(candidate, "candidate");
        if (!ASCII_INPUT.matcher(candidate).matches()) {
            throw new IllegalArgumentException("Outside ASCII username profile");
        }
        String normalized = Normalizer.normalize(candidate, Form.NFC);
        return normalized.toLowerCase(Locale.ROOT);
    }

    private static boolean accepted(String text) {
        try {
            strictAsciiKey(text);
            return true;
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) {
        String composed = "caf\u00E9";
        String decomposed = "cafe\u0301";
        check("canonicalRawDifferent", !composed.equals(decomposed));
        check("canonicalEqualAfterNfc",
                Normalizer.normalize(composed, Form.NFC).equals(
                Normalizer.normalize(decomposed, Form.NFC)));

        String genuine = "paypal";
        String lookalike = "p\u0430ypal";
        check("confusableStillDifferentNfc",
                !Normalizer.normalize(genuine, Form.NFC).equals(
                 Normalizer.normalize(lookalike, Form.NFC)));
        check("confusableStillDifferentNfkc",
                !Normalizer.normalize(genuine, Form.NFKC).equals(
                 Normalizer.normalize(lookalike, Form.NFKC)));
        check("lookalikeContainsCyrillic",
                lookalike.codePoints().anyMatch(cp ->
                  Character.UnicodeScript.of(cp) == Character.UnicodeScript.CYRILLIC));

        String fullwidth = "\uFF21lice";
        check("fullwidthStillDifferentNfc",
                !Normalizer.normalize(fullwidth, Form.NFC).equals("Alice"));
        check("fullwidthEqualAfterNfkc",
                Normalizer.normalize(fullwidth, Form.NFKC).equals("Alice"));
        check("ligatureChangedNfkc",
                Normalizer.normalize("\uFB03", Form.NFKC).equals("ffi"));

        String kelvin = "\u212Aen";
        check("kelvinMapsAfterNfc",
                Normalizer.normalize(kelvin, Form.NFC).equals("Ken"));

        check("asciiKeyCasePolicy",
                strictAsciiKey("ALICE_7").equals("alice_7"));
        check("asciiNameAllowed", accepted("Alice_7"));
        check("mixedScriptDeniedByProfile", !accepted(lookalike));
        check("fullwidthDeniedByProfile", !accepted(fullwidth));
        check("kelvinDeniedByRawProfile", !accepted(kelvin));
        String invisible = "us\u200Der";
        check("zwjPreservedByNfc",
                Normalizer.normalize(invisible, Form.NFC).contains("\u200D"));
        check("invisibleDeniedByProfile", !accepted(invisible));
        check("unicodeWordDeniedByAsciiPolicy", !accepted("Nguy\u1EC5n"));
        check("normalizedKeyStable",
                strictAsciiKey(strictAsciiKey("ALICE_7")).equals("alice_7"));
    }
}
```

### 6.1. How to Run

From the directory containing `SecureNamesDemo.java`, using **JDK 17 or higher**:

```bash
javac --release 17 SecureNamesDemo.java
java SecureNamesDemo
```

The filename must be `SecureNamesDemo.java` because the public class is named `SecureNamesDemo`. The code uses only built-in `java.text`, `java.util`, `java.util.regex`, and `java.lang` classes, with no dependency configuration needed.

### 6.2. Verified Actual Output on OpenJDK 24

```text
canonicalRawDifferent=true
canonicalEqualAfterNfc=true
confusableStillDifferentNfc=true
confusableStillDifferentNfkc=true
lookalikeContainsCyrillic=true
fullwidthStillDifferentNfc=true
fullwidthEqualAfterNfkc=true
ligatureChangedNfkc=true
kelvinMapsAfterNfc=true
asciiKeyCasePolicy=true
asciiNameAllowed=true
mixedScriptDeniedByProfile=true
fullwidthDeniedByProfile=true
kelvinDeniedByRawProfile=true
zwjPreservedByNfc=true
invisibleDeniedByProfile=true
unicodeWordDeniedByAsciiPolicy=true
normalizedKeyStable=true
```

These are **18 checks** from the program compiled with `javac --release 17` and run on JDK 24. `check(...)` throws `AssertionError` if any condition fails, so every `...=true` line represents a genuinely verified check rather than hard-coded output. The program avoids printing lookalike characters to the console; display-sensitive samples are expressed with Unicode escapes in Java source.

### 6.3. Interpreting the Output

| Output | Meaning |
| --- | --- |
| `canonicalRawDifferent`, `canonicalEqualAfterNfc` | Two encodings of é differ initially, match after NFC. |
| `confusableStillDifferentNfc/Nfkc` | Cyrillic а is not converted into Latin a by NFC/NFKC in the example. |
| `lookalikeContainsCyrillic` | Code point `U+0430` can be inspected as Unicode script CYRILLIC. |
| `fullwidthStillDifferentNfc` | NFC does not fold fullwidth A with ASCII A. |
| `fullwidthEqualAfterNfkc` | NFKC folds fullwidth A with ASCII A via compatibility mapping. |
| `ligatureChangedNfkc` | Ligature `ﬃ` is converted to `ffi` by NFKC. |
| `kelvinMapsAfterNfc` | Even NFC has canonical mapping `K` → `K`. |
| `asciiKeyCasePolicy` | Selected username profile converts uppercase ASCII letters to lowercase. |
| `mixedScriptDeniedByProfile` | Strict raw ASCII policy rejects names containing Cyrillic а. |
| `fullwidthDeniedByProfile` | Raw ASCII policy rejects fullwidth directly at input. |
| `kelvinDeniedByRawProfile` | Even though it could become ASCII after NFC, `K` is rejected before transformation. |
| `zwjPreservedByNfc` | NFC does not automatically remove `U+200D`. |
| `invisibleDeniedByProfile` | Strict ASCII profile rejects names containing joiners. |
| `unicodeWordDeniedByAsciiPolicy` | Accented names fall outside the **chosen ASCII profile**, not because they are malicious. |
| `normalizedKeyStable` | A username canonicalized under the policy produces the same key when processed again. |

**Intentional demo limitation:** `strictAsciiKey` is an **illustrative ASCII username profile**, not a general Unicode homoglyph detection system. It allows only `[A-Za-z0-9_]`, 3–20 UTF-16 code units long (which equals 3–20 characters since it is ASCII-only), and defines case-insensitive names via ASCII lowercase. A real policy also needs uniqueness, reserved names, ownership, and concurrency handling on registration.

## 7. Analyzing the Processing Order in `strictAsciiKey`

```java
private static String strictAsciiKey(String candidate) {
    Objects.requireNonNull(candidate, "candidate");
    if (!ASCII_INPUT.matcher(candidate).matches()) {
        throw new IllegalArgumentException("Outside ASCII username profile");
    }
    String normalized = Normalizer.normalize(candidate, Form.NFC);
    return normalized.toLowerCase(Locale.ROOT);
}
```

### Step 1 — Enforce Input Policy on Raw Value

Regex `[A-Za-z0-9_]{3,20}` requires the **initial input** to contain only ASCII letters, digits, and underscores. It rejects fullwidth A, Cyrillic а, Kelvin sign, combining marks, or emojis.

**Important:** this regex intentionally suits only a narrow namespace. It is not an evaluation of whether another script is valid or safe. An internationalized app should not copy this rule onto user display names.

### Step 2 — NFC Normalization

Because all permitted characters belong to the plain ASCII set, `Normalizer.normalize(candidate, NFC)` **does not alter the value** in this profile. Calling it here clarifies the pipeline/contract; in ASCII-only production code, this step can be elided once proven the policy genuinely blocks any character with affected mappings.

Do not view the presence of `normalize` as the impersonation defense: **the primary protection in this example is the input allowlist** and namespace rules.

### Step 3 — Generate a Case-Insensitive Key

`toLowerCase(Locale.ROOT)` turns ASCII uppercase letters into lowercase in this case; `"ALICE_7"` becomes `"alice_7"`. Because input is restricted to ASCII, output is predictable without needing full Unicode case folding.

For broad Unicode names, **`String.toLowerCase(Locale.ROOT)` is not synonymous with full Unicode case folding or NFKC_Casefold**. Never replace a standard identifier protocol by stitching `NFKC` and `toLowerCase` together if the protocol specifies another algorithm.

### Step 4 — Uniqueness Must Rely on the Unified Key

Registering `ALICE_7` and then `alice_7` must be treated as duplicate in this profile if the system enforces case-insensitive unique usernames. Enforce with an **atomic storage constraint**, not merely:

```text
SELECT whether name exists
  |
  +--> if absent: INSERT
```

Two requests can concurrently observe absence and both insert. A unique constraint on the normalized key (under the same policy), transactions, and duplicate-registration error handling are essential.

### Changing Order Can Change Access Behavior

If you validate **only after** NFC, `"\u212Aen"` can become `"Ken"` and pass the ASCII regex. If you NFKC-normalize before validating, even fullwidth `Ａlice` becomes `Alice` and gets accepted. That is not automatically a “vulnerability” in every system, yet it **violates** a contract requiring raw ASCII-only input.

Never build authentication/identity layers with **different transform orders** across frontend, backend, database, and login sessions.

## 8. UTS #39: Current Mechanism for Detecting Confusables

**Unicode Technical Standard #39 — Unicode Security Mechanisms** provides mechanisms for Unicode security problems. Unicode **18.0.0, revision 34 (2026-08-27)** is the current specification at the time of writing; see [UTS #39](https://www.unicode.org/reports/tr39/).

In UTS #39, distinguish:

- **Confusable detection:** checks whether strings can be visually confused, based on Unicode mapping data.
- **Mixed-script detection:** analyzes how characters from different scripts are used in an identifier.
- **Restriction levels:** classifies script restriction levels of identifiers (ASCII-Only, Single Script, Highly Restrictive, etc.).
- **Identifier profile:** defines the character set usable in identifiers per standard/protocol rules and application customization.
- **Invisible/mixed-number/bidi-related concerns:** additional issues handled per display policy and threat model.

### 8.1. Skeleton Is for Comparison, Not a “Normalized Name”

UTS #39 constructs an intermediate processing form called a **skeleton** (and in the current definition includes a mechanism accounting for bidi display direction) to assess confusability. A pair whose skeletons match under the standard's mechanism can be flagged as confusable.

**However, a skeleton is not Normalizer NFC/NFKC.** It is not data users should see, nor a normalization to use as an official username.

Current UTS #39 notes:

- Skeletons are for **internal comparison**.
- The output is **unsuitable for display** to users.
- Data and skeletons can change across Unicode versions; if a system stores/caches confusable evaluation results, it needs a process to recompute across versions.
- Two strings flagged as similar are not absolute proof that two users are the same person or have malicious intent.

Never build a “confusable skeleton” by replacing Cyrillic lookalikes with Latin in a small manual lookup table. That misses cases and corrupts valid linguistic text. Use updated Unicode standards and data if the product truly needs anti-spoofing.

### 8.2. Distinguishing Types of Confusables

UTS #39 distinguishes cases such as:

| Category | Idea |
| --- | --- |
| **Single-script confusable** | Two strings visually confused while belonging to related script scopes per the standard. |
| **Mixed-script confusable** | Strings visually confused across scripts or script combinations lacking a common resolved script set. |
| **Whole-script confusable** | Special case: each string is single-script, yet the two strings belong to different scripts and look alike. |

An all-Cyrillic name can still be a whole-script confusable with an all-Latin name. Thus **merely banning mixed-script within a single string does not eliminate all impersonation**.

### 8.3. Restriction Levels Do Not Equal “Absolute Safety”

UTS #39 describes levels such as:

1. **ASCII-Only** — all characters are in the ASCII range.
2. **Single Script** — one script per resolved script set rules.
3. **Highly Restrictive** — permits specific script combinations designed by the standard for multi-script languages.
4. **Moderately Restrictive** — permits additional combinations.
5. **Minimally Restrictive** — lower restrictions.
6. **Unrestricted** — cases not meeting the restrictive profiles above.

Do not simply enforce “single script only” globally and treat multilingual usernames as invalid. Languages like Japanese legitimately combine Han, Hiragana, and Katakana together. Selecting a restriction level should reflect product goals and the real user base.

## 9. Java `Character.UnicodeScript.of(...)` Is Helpful but Insufficient

Java has the standard API:

```java
Character.UnicodeScript script =
        Character.UnicodeScript.of(codePoint);
```

and to iterate over all code points in a `String`, use:

```java
boolean hasCyrillic = input.codePoints()
        .anyMatch(cp -> Character.UnicodeScript.of(cp)
                == Character.UnicodeScript.CYRILLIC);
```

This is an **illustrative snippet**, requiring `input` to be defined. The full runnable program in section 6 uses this exact pattern to confirm a Cyrillic character in the spoofed string.

**Do not call `UnicodeScript.of` and claim you implemented UTS #39.** Proper standard mixed-script detection involves additional concerns:

- The Unicode **Script_Extensions** property can list multiple scripts, differing from a naive single-Script lookup.
- `Common` and `Inherited` characters, combining marks, and multi-script rules require proper handling.
- Unicode data evolves across versions; a regex or script enum does not encompass all confusable algorithms and data.
- Same-script characters can also be confusable; script restrictions address only one slice.
- UI display can be altered by bidirectional text, control/format characters, and fonts.

Therefore `UnicodeScript.of` is **useful for inspection or preliminary diagnostics**, but should not be presented as a complete Unicode spoofing solution.

## 10. Using Dedicated Confusable-Checking Tools When Supporting Unicode Names

If a product allows Unicode usernames and needs practical visual spoofing detection, consider a maintained Unicode library such as **ICU4J** with `com.ibm.icu.text.SpoofChecker`.

ICU4J provides current checking facilities such as:

- `failsChecks(text)` against a configured set of checks.
- `areConfusable(s1, s2)` to compare a pair of strings.
- Checks covering **mixed-script**, **restriction level**, **invisible characters**, or **mixed-number systems** depending on API version.
- Allowed-characters / restriction-level policies via checker configuration.

**Note:** This is an external library outside Java SE; it **is not included in `java.base`**. This lesson does not misattribute `SpoofChecker` to `java.text.Normalizer` and does not place an ICU-dependent example in the standalone Java SE demo. If using ICU4J in production, pick a maintained release, read the exact version's Javadoc, and test configuration against real user names.

Skeleton/confusable mechanisms still have **false positives and detection boundaries**. A flagged result can suggest choosing another name, check against protected names, prompt extra verification, or enter a review queue. **Automatically merging accounts** or renaming users based on confusable skeletons is a dangerous design.

Further reading: [ICU4J SpoofChecker — Current API](https://unicode-org.github.io/icu-docs/apidoc/released/icu4j/com/ibm/icu/text/SpoofChecker.html).

## 11. Invisibility, Bidi, and Untrusted Rendering

Not every visual spoofing problem is “Latin a looking like Cyrillic а”.

### 11.1. Format Characters, Zero-Width, and Combining Marks

Code points without clear visible glyphs, such as certain **format controls**, combining marks, or joiners, can obscure parts of a name. The program in section 6 proves `U+200D ZERO WIDTH JOINER` survives NFC intact.

**Do not conclude:** “Simply deleting all `Cf` characters is safe.” Scripts and emoji sequences rely on standard format characters. Instead of stripping blindly, define a **profile** per name type; if supporting languages using joiners, apply appropriate context rules.

### 11.2. Bidirectional (Bidi) Display

Unicode supports both left-to-right and right-to-left text. Certain combinations of directional characters/controls can make the UI render in a different order than stored, or confuse the visual boundaries of segments.

Consequently, display names adjacent to emails, URLs, admin roles, or security labels require **bidi isolation**, careful UI string composition, and proper rendering rules. Normalizer does not guarantee “identical visual ordering” or “unspoofable names” in every bidi context.

### 11.3. Helping Users Identify Genuine Accounts

Alongside server-side checks, UIs can apply:

- **Stable, immutable account IDs** during sensitive operations; display name is merely a presentation attribute.
- **Verified badges** or verified-organization notices when business requires them; prevent user-chosen names from using fonts/colors mimicking verification marks.
- **Displaying additional attributes** (handle, verified domain, verified avatar, ID) when transferring funds, granting permissions, or confirming recipients.
- **Warning on names visually close to protected names** during registration or renaming, with a fair resolution path for legitimate users with similar names.
- **Never relying on whitespace/zero-width characters or a single glyph nuance** for users to distinguish two accounts with different access rights.

Normalizer can form one part of comparison keys, yet protecting **users making decisions in the UI** is equally vital.

## 12. Name Registration Policy: A Testable Pipeline

A system supporting Unicode usernames can organize its pipeline as follows, provided order and algorithms are **defined as a contract** before going live:

```text
Receive raw name + context (username/display-name/domain...)
             |
             v
Check input limits & encoding
             |
             v
Apply mandatory RAW rules
(e.g., reject raw non-ASCII if raw ASCII-only profile)
             |
             v
Policy-based canonicalization:
NFC or NFKC / case handling / protocol profile...
             |
             v
Validate canonical form:
length, characters, structure, forbidden strings
             |
             v
Compute unique key and check duplicates
(transaction + unique index)
             |
             v
As needed: UTS #39 confusable/restriction checks,
protected names, verification labels, review
             |
             v
Persist raw/display value (if needed),
canonical key, and corresponding policy version
```

### Never Erase Distinctions Business Policy Requires Keeping

If you apply NFKC and `toLowerCase(Locale.ROOT)` to every name regardless of field, two previously distinct values can collide. If that name serves as an account key, changing rules can also break login and account recovery.

A **sensible schema** in some systems might contain:

| Conceptual Column | Role |
| --- | --- |
| `account_id` | Internal key **independent of display name**. |
| `display_name_raw` | Name the user wants displayed in their language. |
| `username_key` | Canonical key for policy-based uniqueness/login. |
| `username_policy_version` | Tracks which rule/Unicode version computed the key for migrations. |
| `confusable_review_status` | Internal review or alert status; does not replace real accounts. |

This is a **conceptual schema**, not a requirement to use those exact column names. A small system with ASCII-only usernames can be simpler; a multilingual Unicode system with multiple security domains may need additional metadata.

### Protecting Uniqueness Under Concurrency

Even if normalization, validation, and duplicate checks are all correct, two requests can **simultaneously** request the same key. Never do only:

```text
if (findByKey(key) == null) {
    insertAccount(key);
}
```

and assume uniqueness is guaranteed. Checking then inserting is not atomic. You need a **unique constraint/index** on the key computed under the same policy, combined with transactions and duplicate-registration error handling.

### Why Version Confusable Checks?

Unicode UTS #39 data can be updated. **Do not store skeletons as public permanent names** or assume results stay invariant across Unicode versions. If using skeleton data for review or alerts, record the version, maintain a recomputation workflow, and test collisions/migrations when upgrading libraries/data.

## 13. Risks When Tightening Normalization Policy on Existing Data

Suppose a legacy system stored raw usernames without normalization. Existing data might contain:

- `"caf\u00E9"` and `"cafe\u0301"` under two distinct account IDs.
- `"\uFF21lice"` and `"Alice"`, previously distinct before adopting NFKC.
- `"ALICE_7"` and `"alice_7"` if names were formerly case-sensitive.
- Two names flagged by UTS #39 as confusable yet legitimately owned by different users.

Enabling a **new canonical rule** without migration can cause:

1. Two legacy usernames to **collide on the unique key**.
2. User A to log in using a name that now maps to User B's key.
3. Account rename or recovery features to pick the **wrong account** if they rely on name rather than immutable account ID.
4. Legitimate names to be wrongly locked when updating confusables data.
5. Frontend and backend running different policy versions to disagree on acceptance.

**Safer workflow:** dry-run new key computation on a **data snapshot**, report all collisions, triage and resolve each case per business policy, test login/recovery/rename flows, and then roll out with controlled deployment. Never auto-merge, reassign ownership, or overwrite accounts just because two names share a normal form or skeleton.

### Never Arbitrarily Alter Secrets

For passwords, passphrases, or cryptographic secrets, normalization can **change bytes**. Unless the authentication protocol specifies that processing step, adding `NFKC` or lowercasing can change secret meaning or prevent existing credentials from verifying.

Do not apply a single shared `normalizeAndLowercase(...)` helper to every user string out of convenience. Clearly separate **identity strings**, **display strings**, and **secrets**.

## 14. Domain Names, URLs, and Confusables

Internationalized Domain Names (IDNs) and URLs have their own requirements:

- Domain names must be processed per **IDNA and related standards/protocols** using appropriate libraries. Calling `Normalizer.normalize(domain, NFKC)` alone does not make everything valid.
- Rendering a domain in Unicode vs. ASCII-compatible encoding affects user perception. Clients/browsers have their own display policies and restrictions; not all browsers behave identically in every scenario.
- URLs also have schemes, hosts, paths, queries, percent-encoding, and parsing rules. Plain text normalization does not solve parsing or phishing issues.
- Emails have local and domain parts with differing rules; never blindly lowercase/normalize the whole address into one key without a contract.

For an anti-phishing UI, clearly distinguish **the true authority** (host properly parsed by a compliant URL/IDNA library, authenticated sender identity) from what is merely a string **displayed** to the user.

Scripts supporting Unicode are a vital feature, not a security flaw. The issue arises **when two different identifiers can be mistaken for each other during a sensitive action**.

## 15. Properly Classifying Suspicious Signals

### 15.1. Normalized Result Differs from Input

`!Normalizer.isNormalized(name, Form.NFC)` **does not prove an attack**. A Vietnamese IME can produce valid combining sequences that are not yet NFC. Normal workflows can normalize per policy or ask users to confirm changes; do not label them malicious by default.

### 15.2. Mixed-Script Name

A mixed Latin/Cyrillic name can be a notable signal in a security-sensitive namespace; yet legitimate multilingual phrases, names, and organizations exist. Whether to reject, warn, or review depends on **restriction level, context, protected-name lists, and internationalization policy**.

### 15.3. Two Names Have Matching Confusable Skeletons

This is a **confusion signal**, not proof the two names are canonically equal in Unicode, not proof two accounts belong to the same owner, and not a reason to auto-merge or delete accounts.

### 15.4. Invisible Characters Present

Not every `Default_Ignorable_Code_Point` or joiner is malicious. Some serve valid writing and presentation. Follow profile rules and protocol requirements; UIs can highlight or warn in sensitive contexts.

### 15.5. String Is Already NFC/NFKC

This is merely a **normal form** state. Continue checking name rules, issuance permissions, uniqueness, display behavior, and system-specific policies.

## 16. Common Java Programming Mistakes

| Mistake | Consequence | Right Alternative |
| --- | --- | --- |
| `normalize(name, NFC)` and assuming homograph defense | Misses Cyrillic/Latin lookalikes | Use identifier policy, UTS #39 checks, and protected-name checks |
| `normalize(name, NFKC)` on all data | Folds fullwidth/ligatures, risking collisions or lost distinctions | Choose NFKC per domain/protocol; test mappings |
| Validating raw ASCII **after** NFC thinking it checked raw | `U+212A` can map to ASCII K | Validate raw input before transform when policy requires raw ASCII |
| Stripping all `U+200D`/format characters | Breaks valid names, emojis, and scripts | Contextual rules and appropriate profile |
| Only banning mixed-script within a string | Misses whole-script confusables | Use UTS #39 analysis/rules if required |
| Hand-rolling a small Cyrillic → Latin table | Incomplete, high false positives, breaks linguistic data | Use maintained confusables data and implementations |
| Comparing unnormalized `String`s when domain needs canonical equality | Two encodings of the same letter appear different | Normalize **both** under the same policy |
| Calling locale-less `String.toLowerCase()` on all identifiers | Depends on default locale, lacks case policy | Use protocol case algorithm; ASCII profiles can use `Locale.ROOT` |
| Treating `toLowerCase(Locale.ROOT)` as full Unicode casefold | Certain mappings diverge from identifier contracts | Use appropriate Unicode case folding / identifier profile rules |
| Using `Character.UnicodeScript.of` and claiming UTS #39 compliance | Misses Script_Extensions, confusable data, and other checks | Use UTS #39/ICU4J when real anti-spoofing is needed |
| Using skeleton as the official username | Corrupts names, depends on Unicode version, causes collisions | Use skeleton **strictly for confusable evaluation** |
| Using display name as authorization key | Names can change, confuse, or look alike | Use immutable account ID; display name is an attribute |
| Checking uniqueness only by query then insert | Race condition | Unique constraint/transaction on canonical key |
| Upgrading Unicode/normalization policy without checking legacy data | Name collisions and broken login paths | Migration plan, collision report, and tests |
| Arbitrarily applying NFKC/lowercase to passwords | Alters secret bytes, breaking authentication | Follow defined authentication protocol |

## 17. Testing Strategy for Namespaces and Security

Beyond the 18 checks in the sample program, a real system needs a policy-driven **test matrix**.

| Test Type | Suggested Fixture | Assertion to Verify |
| --- | --- | --- |
| Canonical equivalence | `"caf\u00E9"` and `"cafe\u0301"` | Keys match **if** policy uses NFC/NFD |
| Compatibility mapping | `"\uFF21lice"` and `"Alice"` | Differ or collide **strictly per** NFC/NFKC policy |
| Canonical singleton | `"\u212Aen"` and `"Ken"` | Raw ASCII rule is not bypassed |
| Cross-script lookalike | `"paypal"` and `"p\u0430ypal"` | Normalization does not merge; separate spoof policy checks |
| Whole-script confusable | Similar-looking Latin name and Cyrillic name | Do not rely solely on mixed-script detection |
| Invisible characters | `"us\u200Der"` | Identifier rules handle properly; UI avoids confusion |
| Valid accented letters | Precomposed and decomposed Vietnamese names | Unicode display policy accepts and preserves accents |
| Case policy | `"ALICE_7"` and `"alice_7"` | Consistent username key / proper uniqueness |
| Valid multiscript | Names using scripts permitted for supported languages | Do not block legitimate users contrary to profile |
| Bidi display | Permitted mixed RTL/LTR strings | UI clearly presents identity in sensitive screens |
| Idempotence | Key after applying policy 1st/2nd time | Output unchanged if policy is defined idempotent |
| Database collision | Two distinct raw values yielding same canonical key | Detected and handled properly without account takeover |
| Concurrency | Two requests registering the same canonical key | Only one transaction succeeds |
| Version migration | Unicode/ICU version update | Does not silently reassign ownership or delete names |
| Limits | Very long strings, repeated combining marks, abnormal surrogates | Resource limits and validation at proper boundaries |

### Tests Should Distinguish Three Result Types

1. **Equality:** two canonical key values are genuinely equal under the contract.
2. **Confusability:** two values can be visually confused under a separate checking mechanism.
3. **Authorization:** who is permitted to use a name or holds privileges for an account ID.

Those three questions can have different answers. Two confusable strings are not necessarily equal; two users sharing a display name can still be independent accounts; a user with a name resembling a verified organization does not automatically receive a verification badge.

### Also Test “No Risk Detected” Cases

Do not build a test suite containing only attack names. Include valid accented names, permitted multi-script combinations, emojis/display names where the product allows them, and international scripts. If filters trigger excessive false positives, real users cannot register or are forced to alter their names unnaturally.

## 18. Self-Check Questions

**1. Why is `Normalizer.normalize(name, Form.NFKC)` not enough to prevent “paypal” spoofing?**

Because Cyrillic `а` (`U+0430`) can look like Latin `a` without being folded by NFC/NFKC into the same code point. Dedicated confusable detection / identifier policies are required.

**2. Why can `"caf\u00E9"` and `"cafe\u0301"` be treated as the same name after NFC?**

They are canonically equivalent; normalizing to NFC produces the same Unicode sequence in the example. Initial raw `String.equals` is still `false`.

**3. How do NFKC and NFC differ for name security?**

NFKC applies compatibility mappings that also make strings like fullwidth A / ASCII A or ligatures / letters match; NFC handles only canonical equivalence. Using NFKC can be helpful or cause collisions depending on the contract.

**4. What pitfall does `U+212A KELVIN SIGN` demonstrate?**

Even NFC can turn a non-ASCII character into ASCII K. If the requirement is raw ASCII-only, validate raw input before normalizing rather than only checking the transformed result.

**5. Is a name with `isNormalized(name, NFC) == true` guaranteed safe?**

No. NFC only confirms normal form; it does not check confusables, uniqueness, ownership, or UI display.

**6. Should all accented names, Cyrillic characters, or joiners be banned from every application?**

No. Many valid names and scripts require those characters. Rules must fit the product and supported languages, using appropriate checks rather than unconditionally blocking Unicode.

**7. Should a UTS #39 skeleton be displayed as a normalized username?**

No. It is an intermediate form for confusable comparison, not a username; it is not guaranteed displayable and can change across Unicode data versions.

**8. Is `Character.UnicodeScript.of(cp)` a complete implementation of UTS #39?**

No. It only gives the script property of a single code point; UTS #39 also uses Script_Extensions, confusable data, restriction levels, and other mechanisms.

**9. Why is a unique index required for the canonical username key?**

Because two requests can register the same key simultaneously. Querying for existence before inserting is not atomic; storage must enforce uniqueness.

**10. What must be done first before switching from raw-name equality to NFKC + lowercase?**

Dry-run the rule across all existing data, identify collisions, test login/rename/recovery, unify the contract across all layers, and then deploy a migration with dispute handling. Never auto-merge accounts.

**11. The demo rejects an accented Vietnamese name. Does that prove the name is unsafe?**

No. The demo uses a **strict ASCII input profile** to illustrate a narrow policy. A system supporting Unicode display names or usernames needs its own multilingual profile.

**12. Should passwords be normalized or lowercased before hashing just because Java supports Normalizer?**

No. Secrets must follow the published authentication policy/protocol. Arbitrary transformations can change bytes and break verification.

## 19. Secure Implementation Checklist

1. **Classify strings**: username, display name, domain, email, filename, or secret.
2. **Document threat model**: impersonation of verified labels, protected brands, recipient confusion, uniqueness, or simple canonical comparison.
3. **Choose identifier profile**: allowed character set, length, script/context rules, and internationalization scope.
4. **Define normalization form**: NFC/NFKC or protocol-specified form; do not let layers pick different ones.
5. **Choose case handling separately**: case-sensitive, ASCII lowercase, or a specified Unicode identifier folding; do not confuse with normalization.
6. **Specify raw vs. canonical checks**: if raw ASCII-only is required, validate raw before transform; check final output for post-transform conditions.
7. **Use a proper Unicode security library** if confusable/restriction checks are needed, with explicit data version and tests.
8. **Never use skeletons as display names** or login keys; they are strictly internal comparison signals.
9. **Protect verified names** and control rendering in sensitive flows, including bidi/invisible controls.
10. **Separate account ID from display name**; avoid using a display string as authorization identity.
11. **Use unique indexes + transactions** on canonical keys and test race conditions.
12. **Prepare migration/collision plans** when upgrading Unicode, ICU versions, normalization/case policies, or namespace rules.
13. **Test multilingual inputs** with both legitimate names and confusable names; treat false positives as real product bugs.
14. **Never arbitrarily normalize secrets**; check byte/protocol/case-mapping rules per data type.
15. **Enforce resource limits**: string length, combining mark count, and confusable-processing cost on large requests.
16. **Monitor outcomes**: log with personal-data protection, detect name collisions, and refine rules from real test results.

## Current Official Documentation

- [Oracle Java SE 26 — `java.text.Normalizer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, and the four `Normalizer.Form` values.
- [Unicode UAX #15 — Unicode Normalization Forms, Unicode 18.0](https://www.unicode.org/reports/tr15/): canonical/compatibility concepts and normalization stability.
- [Unicode UTS #39 — Unicode Security Mechanisms, Unicode 18.0](https://www.unicode.org/reports/tr39/): confusable detection, skeletons, mixed-script/restriction levels, and security limits.
- [Unicode UAX #31 — Unicode Identifiers and Syntax, Unicode 18.0](https://www.unicode.org/reports/tr31/): designing identifier profiles, normalization, and case handling.
- [ICU4J — `SpoofChecker` Javadoc](https://unicode-org.github.io/icu-docs/apidoc/released/icu4j/com/ibm/icu/text/SpoofChecker.html): a specialized API for certain Unicode spoof checks; external to Java SE.
- [Oracle Java SE 26 — `Character.UnicodeScript`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.UnicodeScript.html): basic script property in Java, not a standalone replacement for UTS #39.

**Key takeaway:** **Normalization does not equal name security.** NFC/NFD resolve canonical equivalence; NFKC/NFKD also handle compatibility mappings yet still do not detect Latin–Cyrillic homoglyphs, hard-to-see characters, bidi spoofing, or impersonation names. Protecting identifiers requires **explicit input/canonical-form policies, Unicode security testing, consistent uniqueness, protection of important names, and non-misleading UI**. At the same time, preserve the ability of multilingual users to use valid names.
