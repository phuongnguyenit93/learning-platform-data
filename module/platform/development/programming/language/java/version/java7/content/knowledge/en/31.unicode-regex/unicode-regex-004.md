# Script-Based and Unicode Property Character Classes in Java Regex

## 1. Objective and Scope

When processing person names, multilingual text, or searching and validating strings, ASCII ranges such as `[A-Za-z]` only match unaccented English letters. Java provides **Unicode property-based character classes** in `java.util.regex.Pattern`, making it clearer to express "a letter in the Latin script", "any letter", "a decimal digit", or "a character in a Unicode block".

After this lesson, you will be able to:
- Distinguish **script**, **block**, **general category**, and **binary property**, and choose the right property for a requirement.
- Write and combine `\p{...}`, `\P{...}`, character classes, and intersection/subtraction operations in Java regex.
- Apply these classes via `Pattern`/`Matcher`, and understand the effect of Unicode flags and how Vietnamese diacritics are represented.
- Recognize limitations of Unicode regex when handling combining marks, supplementary characters outside the BMP, and security-sensitive inputs.

These core syntaxes have existed since Java 7 and **remain supported in modern JDKs**. The examples below are written for Java 17+; exact character set membership depends on the Unicode data version bundled with the running JDK.

## 2. Four Ways to Classify Unicode Characters

A single Unicode character can carry multiple properties simultaneously. For example, `é` is a **lowercase letter** (general category `Ll`), belongs to the **Latin script**, and resides in a specific **block**. These are orthogonal classification dimensions, not interchangeable substitutes.

| Property | Meaning | Java Regex Syntax | When to Use |
| --- | --- | --- | --- |
| **Script** | Writing system assigned to the code point, e.g., Latin, Han, Cyrillic, Hiragana | `\p{sc=Latin}`, `\p{IsHan}` | Filtering/identifying writing systems |
| **Block** | Contiguous named range of code points in the Unicode table | `\p{InGreek}`, `\p{blk=Basic_Latin}` | Targeting a specific code range |
| **General category** | Character type: letter, mark, number, punctuation, symbol... | `\p{L}`, `\p{gc=Lu}`, `\p{Nd}` | Checking character type regardless of language |
| **Binary property** | Boolean character property: Alphabetic, White_Space, Uppercase... | `\p{IsAlphabetic}`, `\p{IsWhite_Space}` | Checking a specific Unicode trait |

**The unit evaluated** is a *Unicode code point*, not necessarily a complete visible character. An accented letter may consist of one precomposed code point (e.g., `é`) or two code points (`e` followed by combining acute accent U+0301). They may look identical yet be classified differently by regex.

### 2.1. Script: `\p{sc=...}` and `\p{Is...}`

Script describes a writing system. Java `Pattern` resolves script names via `Character.UnicodeScript`; the following forms are equivalent:

~~~regex
\p{sc=Latin}
\p{script=Latin}
\p{IsLatin}
~~~

Useful examples:
- `\p{sc=Latin}`: Latin-script letters such as `A`, `é`, `ắ` (in precomposed code point form).
- `\p{sc=Han}` or `\p{IsHan}`: Han (CJK ideograph) characters.
- `\p{sc=Hiragana}`: Hiragana characters; `\p{sc=Katakana}`: Katakana.
- `\p{sc=Arabic}`, `\p{sc=Cyrillic}`, `\p{sc=Greek}`: the respective writing systems.
- `\p{sc=Common}`: characters shared across scripts; `\p{sc=Inherited}`: many combining marks whose script is inherited from context.

Do not assume "everything appearing in a Vietnamese word has script Latin": standalone combining marks may belong to `Inherited`; digits and many punctuation marks belong to `Common`. Thus `\p{sc=Latin}+` is suited for finding **contiguous runs of Latin code points**, but may not match an entire word in decomposed Unicode form.

Script is a property of a code point, **not a language detector**: Vietnamese, English, and many other languages all use the Latin script; conversely, some languages mix multiple scripts.

### 2.2. Block: `\p{In...}` and `\p{blk=...}`

A block is a contiguous region of Unicode code points. Syntax:

~~~regex
\p{InBasic_Latin}
\p{block=Basic_Latin}
\p{blk=Basic_Latin}
\p{InGreek}
~~~

**Script is not block.** The character `7` belongs to the `Basic_Latin` block (the ASCII range) but does not belong to the `Latin` script. Conversely, many accented Latin letters reside in blocks outside `Basic_Latin`. Similarly, filtering Greek letters with the `Greek` block can miss Greek characters located in other blocks such as `Greek_Extended`.

If the requirement is "letters of the Latin writing system", choose script; only choose block when the requirement genuinely targets a Unicode code range. A block is not a complete definition of a language.

### 2.3. General Category: `\p{L}`, `\p{Nd}`, `\p{gc=...}`

General category classifies **each code point** by function, independent of writing system.

| Category | Meaning | Example Use Case |
| --- | --- | --- |
| `L` | All letters (`Lu`, `Ll`, `Lt`, `Lm`, `Lo`) | Names containing letters across scripts |
| `Lu`, `Ll` | Uppercase letter, lowercase letter | Checking letter casing |
| `Lo` | "Other letter" category | Letters without uppercase/lowercase pairs |
| `M` | Combining marks (`Mn`, `Mc`, `Me`) | Supporting decomposed Unicode text |
| `Nd` | Decimal digits across scripts | Matching `0–9` and Unicode decimal digits |
| `N` | All Unicode numeric characters, broader than `Nd` | Numeric classification, not necessarily for numeric input parsing |
| `P` | Punctuation | Separating punctuation |
| `Zs` | Space separator characters | Certain Unicode space characters |
| `Sc` | Currency symbol | Matching currency signs |

For example, `\p{L}+` matches sequences of letters across scripts, while `\p{Lu}+` matches uppercase letters; `\p{gc=Lu}` and `\p{general_category=Lu}` are equivalent forms. **`\p{Sc}` (with an uppercase S)** is the *currency symbol* category, not the `sc=` shorthand for the script property.

To validate Unicode decimal digits, use `\p{Nd}`; if an interface, protocol, or identifier requires strictly ASCII digits, use `[0-9]`. Never assume `\p{N}` means "only digits `0–9`".

### 2.4. Binary Property: `\p{Is...}`

Boolean properties supported by `Pattern` include:

~~~regex
\p{IsAlphabetic}
\p{IsUppercase}
\p{IsWhite_Space}
\p{IsDigit}
\p{IsIdeographic}
~~~

`\p{IsAlphabetic}` is not strictly synonymous with `\p{L}`: the *Alphabetic* property includes some code points outside the Letter general category. Likewise, `\p{IsWhite_Space}` must not be confused with only the ASCII space character `' '`.

Only use property names **supported by `java.util.regex.Pattern` on your target JDK**. Syntaxes from JavaScript, Python, ICU, or PCRE can differ; for example, `\p{scx=Latin}` (`Script_Extensions`) is not a documented syntax in Java 17/21 `Pattern`, so do not copy patterns verbatim from other engines.

## 3. Grouping Syntax and Character Class Operations

| Regex | Meaning |
| --- | --- |
| `\p{sc=Latin}` | One code point with script Latin |
| `\P{sc=Latin}` | One code point **without** script Latin |
| `\p{L}+` | One or more code points in category Letter |
| `[\p{sc=Latin}\p{M}]` | One code point that is Latin **or** Mark |
| `[\p{sc=Latin}&&[\p{L}]]` | One code point that is **both** script Latin **and** Letter |
| `[\p{L}&&[^\p{Lu}]]` | One Letter **excluding** characters with category Lu |
| `(?:\p{sc=Latin}\p{M}*)+` | Multiple clusters of "Latin code point followed by 0+ Marks" |

Note that `\P{sc=Latin}` also matches digits, whitespace, emoji, punctuation, etc.; it does not mean "letters of a non-Latin script". To match **letters** that are not Latin, you can use the intersection `[\p{L}&&[^\p{sc=Latin}]]`.

In Java regex, `&&` performs **class intersection**; a negated class inside `[...]` using `[^...]` performs subtraction. Properties can be used inside or outside square brackets `[...]`. The `+` quantifier repeats the preceding class or group; it does not turn a property into a condition on the whole string by itself.

## 4. Writing Correctly in Java and Choosing a Matching Mode

In **regex syntax**, you write `\p{sc=Latin}+` (one backslash). When writing the regex as a **Java string literal**, the backslash must be escaped:

~~~java
Pattern latin = Pattern.compile("\\p{sc=Latin}+");
boolean whole = latin.matcher("Café").matches();
Matcher matcher = latin.matcher("Java, 漢字, Café");
while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

The code above is an **illustrative snippet** requiring imports for `Pattern` and `Matcher`; the complete runnable program is in Section 5.

- `matches()` requires the regex to match the **entire string**. Suitable for input format validation.
- `find()` locates successive **subsequences** matching the expression. Suitable for searching or highlighting text.
- When writing anchored regexes, `\A` and `\z` mark absolute start/end of input; `^`/`$` are affected by line-terminator rules and the `MULTILINE` flag.
- Call `Pattern.compile(...)` once and reuse the `Pattern` when processing many strings; create a separate `Matcher` for each match operation.

## 5. Runnable Example on Java 17+

Save as **`UnicodeRegexDemo.java`** (UTF-8 source encoding). The program demonstrates scripts, blocks, categories, Unicode decimal digits, normalization, and extracted text runs.

~~~java
import java.text.Normalizer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeRegexDemo {
    static void check(String label, String regex, String input) {
        System.out.println(label + ": " + Pattern.matches(regex, input));
    }

    public static void main(String[] args) {
        check("Latin Café", "\\p{sc=Latin}+", "Café");
        check("Latin abc123", "\\p{sc=Latin}+", "abc123");
        check("Han 漢字", "\\p{IsHan}+", "漢字");
        check("Letters Việt", "\\p{L}+", "Việt");
        check("ASCII digit ٣", "[0-9]+", "٣");
        check("Unicode digit ٣", "\\p{Nd}+", "٣");

        String decomposed = "Cafe\u0301"; // e + combining acute accent
        check("NFD Latin", "\\p{sc=Latin}+", decomposed);
        check("NFC Latin", "\\p{sc=Latin}+",
              Normalizer.normalize(decomposed, Normalizer.Form.NFC));

        check("Block includes 7", "\\p{InBasic_Latin}+", "7");
        check("Latin script excludes 7", "\\p{sc=Latin}+", "7");

        String deseret = new String(Character.toChars(0x10400));
        check("Deseret", "\\p{sc=Deseret}+", deseret);
        System.out.println("Deseret UTF-16 length: " + deseret.length());
        System.out.println("Deseret code points: "
                + deseret.codePointCount(0, deseret.length()));

        Matcher matcher = Pattern.compile("\\p{sc=Latin}+")
                                 .matcher("Java, 漢字, Café");
        while (matcher.find()) {
            System.out.println("Run: " + matcher.group());
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 UnicodeRegexDemo.java
java -Dfile.encoding=UTF-8 UnicodeRegexDemo
~~~

Output (in a UTF-8 capable terminal):

~~~text
Latin Café: true
Latin abc123: false
Han 漢字: true
Letters Việt: true
ASCII digit ٣: false
Unicode digit ٣: true
NFD Latin: false
NFC Latin: true
Block includes 7: true
Latin script excludes 7: false
Deseret: true
Deseret UTF-16 length: 2
Deseret code points: 1
Run: Java
Run: Café
~~~

Explanation:
1. `Café` contains precomposed Latin letters; `abc123` contains digits so it does not match `\p{sc=Latin}+`.
2. `漢字` has script Han; `Việt` consists of Letters so `\p{L}+` matches.
3. The Arabic-Indic digit `٣` belongs to `Nd` but not to `[0-9]`.
4. `Cafe\u0301` contains a separate combining mark (commonly script `Inherited`); after `Normalizer.Form.NFC`, it composes into `Café`, making the Latin script check in the example return true.
5. `7` is in the `Basic_Latin` block, not the `Latin` script.
6. Deseret U+10400 lies outside the BMP: Java `String.length()` counts **two UTF-16 code units**, while `codePointCount` counts **one code point**. `Pattern` still matches the script property for this code point.
7. `find()` returns the two Latin runs `Java` and `Café`, skipping punctuation, whitespace, and Han characters.

## 6. Unicode Mode, Case Folding, and Normalization

### 6.1. `UNICODE_CHARACTER_CLASS` / `(?U)`

In default mode, predefined classes such as `\w`, `\d`, `\s`, and several POSIX classes are ASCII-scoped according to the `Pattern` specification. Enable `Pattern.UNICODE_CHARACTER_CLASS` or the inline flag `(?U)` to use their Unicode definitions:

~~~java
Pattern word = Pattern.compile("(?U)\\w+");
boolean ok = word.matcher("Việt").matches(); // true
~~~

The `(?U)` flag also implies `UNICODE_CASE`. However, **`\w` in Unicode mode is not equivalent to `\p{sc=Latin}`**: it accepts Letters, Marks, Digits, connector characters, and more depending on the definition; moreover, `\p{sc=Latin}` is already a Unicode property even without `(?U)`.

When a requirement calls for a specific character set, write `\p{L}`, `\p{Nd}`, `\p{sc=Latin}`, or an intersection/subtraction directly instead of relying on `\w` matching your policy.

### 6.2. Case-Insensitive Matching

~~~java
Pattern p = Pattern.compile(
        "\\p{sc=Latin}+",
        Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
~~~

`CASE_INSENSITIVE` enables case-insensitive matching; add `UNICODE_CASE` when Unicode-aware case folding is needed. This is **not** language validation, confusable detection, or Unicode normalization. You do not need these flags just for `\p{sc=Latin}` to match both `A` and `a`; both already belong to the same script.

### 6.3. Accented Characters and Combining Marks

Two visually identical strings can have different representations:
- **NFC / composed:** `é` is typically one code point `U+00E9`.
- **NFD / decomposed:** `e` (`U+0065`) + `◌́` (`U+0301`), where the second code point has category `Mn`.

Because `\p{sc=Latin}` evaluates each code point individually, it does not automatically absorb combining marks. There are two approaches depending on requirements:

1. **Unify representations before matching:** `Normalizer.normalize(input, Normalizer.Form.NFC)`. This is usually the most predictable approach when comparing or validating text against a canonical form.
2. **Explicitly allow marks:** `(?:\p{sc=Latin}\p{M}*)+`. This may accept unwanted marks from other scripts because `\p{M}` is a broad category. Define your policy, normalize as needed, and test against real data.

Java provides `Pattern.CANON_EQ` for canonical equivalence matching, but it incurs high cost and resource risk with many combining marks; prefer explicit input normalization when the problem allows it.

## 7. Applying to Real-World Scenarios

**Finding Latin-script runs in mixed text:** `Pattern.compile("\\p{sc=Latin}+")` combined with `matcher.find()`. This finds runs of Latin **code points** for highlighting or counting; it is not a word tokenizer or language detector.

**Validating that a string contains only letters of any script:** use `\p{L}+` with `matches()`, bearing in mind that decomposed strings may contain category `M`. Specify explicitly whether combining marks, spaces, hyphens, or multi-word names are allowed, and design the regex accordingly.

**Validating numeric fields:** `\p{Nd}+` accepts Unicode decimal digits from many writing systems; `[0-9]+` accepts only ASCII digits, which is better suited to protocol formats requiring `0`–`9`. For business-critical inputs, also validate numeric range and parsing rules separately.

**Identifiers or security-sensitive inputs:** allowing a script is not the same as preventing Unicode spoofing. Visually similar characters (confusables), invisible characters, mixed scripts, normalization, and domain-specific rules must be handled at the validation/business layer. Do not rely **solely** on `\p{sc=...}` to judge whether an identifier is safe.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Using `[A-Za-z]` for "all Latin letters" | Misses accented letters and non-ASCII Latin letters | Use `\p{sc=Latin}` according to policy |
| Using `\p{InBasic_Latin}` instead of `\p{sc=Latin}` | The block includes digits and punctuation; Latin script spans multiple blocks | Distinguish script vs. block goals |
| Treating `\p{L}` and `\p{IsAlphabetic}` as identical | The two Unicode properties define different character sets | Pick the one matching the exact requirement |
| Treating `\p{Nd}` as `[0-9]` | `Nd` includes decimal digits from multiple scripts | Use ASCII `[0-9]` when the data contract requires it |
| Using `\p{sc=Latin}+` on arbitrary NFD input | Combining marks may not belong to script Latin | Normalize to NFC or handle `\p{M}` intentionally |
| Forgetting to escape `\\` in Java strings | `"\p{L}"` is not a valid Java string literal | Write `"\\p{L}"` in Java |
| Assuming `(?U)` is required to use `\p{...}` | Unicode properties work independently of this flag | Enable `(?U)` only when Unicode predefined classes are needed |
| Using `find()` to validate an entire input | `find()` succeeds on a partial match | Use `matches()` for whole-string checks |
| Treating `String.length()` as Unicode character count | `length()` counts UTF-16 code units | Use `codePointCount` when counting code points |
| Copying property syntax from another engine | Engines do not support all the same names/aliases | Verify against Java `Pattern` on your target JDK |
| Assuming properties are frozen across all versions | Unicode data and property support evolve | Test with your deployment JDK and data set |

## 9. Self-Check Exercises

1. Using `\p{sc=Latin}+` with `matches()`, predict the result for `"Việt"`, `"Việt7"`, and `"Cafe\u0301"`. Then try NFC normalization on the last case.
2. Write a regex matching **only letters** in the Latin script using the intersection of two properties. Hint: `[\p{sc=Latin}&&[\p{L}]]+`.
3. Compare `\p{InBasic_Latin}+` with `\p{sc=Latin}+` on `"42"` and `"Café"`. Explain why a block cannot replace a script.
4. If a transaction code format permits only ASCII digits, choose `\p{Nd}+` or `[0-9]+`? Why?
5. Use `Matcher.find()` with `\p{sc=Han}+` on `"Java 和 漢字"` to locate Han runs; explain why `matches()` on the whole sentence returns `false`.

**Suggested answers:** (1) `true`, `false`, `false`; after NFC, `true`. (2) Intersect Latin script with category `L`. (3) `"42"` is in `Basic_Latin` but has no Latin script letters; `"Café"` is in Latin script but not entirely within the `Basic_Latin` block. (4) `[0-9]+` because the specification requires ASCII. (5) The Han runs are `和` and `漢字`; the full sentence also contains Latin script, spaces, and punctuation.

## 10. Current Reference Documentation

- [Java SE 26 — `java.util.regex.Pattern`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html): script/block/category/binary property syntax, `UNICODE_CHARACTER_CLASS` flag, character classes, and limitations.
- [Java SE 26 — `Character.UnicodeScript`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.UnicodeScript.html): script names and methods to determine the script of a code point.
- [Java SE 26 — `java.text.Normalizer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD normalization forms.
- [Unicode Standard Annex #24 — Unicode Script Property](https://www.unicode.org/reports/tr24/): meaning of Script and Script_Extensions.
- [Unicode Standard Annex #29 — Text Segmentation](https://www.unicode.org/reports/tr29/): how visible characters (grapheme clusters) differ from code points.

**Key takeaway:** choose **script** to ask "which writing system does it belong to", **block** to ask "which code range does it fall in", **category** to ask "what kind of character is it", and **binary property** to ask "does it have this Unicode trait". Regex is one validation layer; data policy, normalization, and testing on the actual JDK determine correct results.
