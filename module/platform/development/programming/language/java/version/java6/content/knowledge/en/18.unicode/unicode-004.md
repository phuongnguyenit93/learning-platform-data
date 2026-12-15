# Unicode in Java: Precomposed Characters, Combining Characters, and Vietnamese Text

## Learning Objectives

A Vietnamese text snippet can **look identical** yet contain **different sequences of Unicode codes**. For example, the letter **ắ** can be a precomposed character **U+1EAF**, or a sequence of **a (U+0061) + breve (U+0306) + acute accent (U+0301)**. These two representations are equivalent under the Unicode Standard, but when compared directly using **String.equals(...)** in Java, they are not equal because the code units stored in the strings differ.

This lesson explains the mechanics and current handling of Unicode in Java 17+, focusing on accented Vietnamese and common scenarios in APIs, databases, search, text processing, and testing.

After this lesson, you will be able to:

1. Distinguish a **precomposed character** from a **base character + combining marks** sequence.
2. Understand how **code point**, **UTF-16 code unit (char)**, and **extended grapheme cluster** differ; never equate visible character count with **String.length()**.
3. Read and represent Vietnamese tone marks (**sắc, huyền, hỏi, ngã, nặng**) along with vowel-shaping marks (**ă, â, ê, ô, ơ, ư**) in Unicode.
4. Use **java.text.Normalizer**, especially **NFC** and **NFD**, to compare/store canonically equivalent strings.
5. Avoid treating **NFKC/NFKD** as a “harmless” conversion when the application must preserve compatibility distinctions; understand why stripping accents for search is a **lossy** policy, not pure normalization.
6. Write and run a Java 17+ program that prints **code points**, **UTF-16** length, code point count, **grapheme cluster** count, and UTF-8 byte count for two Vietnamese representations.
7. Design consistent normalization rules at data boundaries, without arbitrarily altering passwords, digital signatures, or byte-contracted identifiers.

**Scope:** Uses only Unicode knowledge and Java APIs still applicable in modern JDKs. Self-contained examples have been verified on **OpenJDK 24.0.2** with the **--release 17** option.

## 1. Why Can One Vietnamese Letter Have Multiple Representations?

Consider **ắ** — the letter *a with breve and acute accent*. It has two canonically equivalent Unicode representations:

~~~text
Form 1 — precomposed:
    ắ
    U+1EAF                         (one code point)

Form 2 — decomposed:
    a       + ◌̆       + ◌́
    U+0061  + U+0306   + U+0301   (three code points)

Both are usually rendered nearly as the same letter: ắ.
~~~

The **◌** symbol before a mark is a dotted circle used when illustrating a standalone **combining mark**; it is not part of the actual data.

- **Precomposed**: Unicode defines a dedicated code point for the letter + mark combination, such as **U+1EAF LATIN SMALL LETTER A WITH BREVE AND ACUTE**.
- **Decomposed**: Unicode represents the same content with a **base character** and one or more **combining code points**.
- **Canonical equivalence**: two strings considered by Unicode to be equivalent representations under canonical rules, even though their code point and byte sequences differ.
- **Rendering**: the display system requires an appropriate font, shaping, and environment to position combining marks properly. Rendering properly does not mean the underlying bytes are equal.

This is neither a Java bug nor a Vietnamese typing bug. Different operating systems, input methods, editors, databases, and import sources can use different yet equally valid Unicode forms.

### 1.1. One Visible Letter Is Not Always One Code Point

A user may view **ắ** as a single writing unit. However:

| Counting Unit | Precomposed **ắ** | Decomposed **a + ◌̆ + ◌́** |
| --- | ---: | ---: |
| Number of **UTF-16 code units** in Java String | 1 | 3 |
| Number of Unicode **code points** | 1 | 3 |
| Number of **extended grapheme clusters** | 1 | 1 |
| Number of bytes when encoded as **UTF-8** | 3 | 5 |

These numbers are verified in the Java example later in this lesson. The difference lies strictly in representation; both can produce the same letter when rendered.

**Do not use String.length() to answer “how many characters does the user see?”**. length() returns the number of UTF-16 code units, not grapheme clusters.

### 1.2. A Simpler Single-Mark Example

The letter **á** can be:

~~~text
Precomposed:  á        U+00E1
Decomposed:   a + ◌́    U+0061 U+0301
~~~

With **ắ**, the NFD string has more marks because both **breve** and **acute** can be combining code points. This is why Vietnamese clearly demonstrates the differences among Unicode normalization, code point length, and display length.

## 2. Three Layers to Distinguish: Code Unit, Code Point, Grapheme Cluster

### 2.1. Java String Uses UTF-16

In Java, **String.length()** reports the number of **UTF-16 code units**. The primitive type **char** represents a 16-bit code unit, not always a full Unicode character.

- A code point in the **Basic Multilingual Plane (BMP)** normally fits in one UTF-16 code unit.
- A code point outside the BMP requires **two UTF-16 code units**, called a **surrogate pair**.
- Combining marks are separate code points, so total code units can grow even when the screen displays a single character cluster.

Illustrative example:

~~~java
// Snippet runnable inside a main method; not a standalone file.
String composed = "\u1EAF";         // ắ
String decomposed = "a\u0306\u0301"; // a + breve + acute

System.out.println(composed.length());   // 1
System.out.println(decomposed.length()); // 3
~~~

**\uXXXX** in Java source is program Unicode escape syntax; it does not mean all text received from networks/databases arrives in escaped form. In real files, you can also write Unicode literals directly if the source and compiler are properly configured for UTF-8.

### 2.2. What Is a Code Point?

A **Unicode code point** is a numeric value used by Unicode to identify a character or symbol according to the standard. Java provides these APIs:

- **String.codePoints()**: stream of code points in the string.
- **String.codePointCount(beginIndex, endIndex)**: counts code points within an index range in UTF-16 code units.
- **String.codePointAt(index)**: reads the code point starting at a UTF-16 index.
- **Character.charCount(codePoint)**: number of UTF-16 units needed for that code point.
- **String.offsetByCodePoints(...)**: advances position by code points rather than moving arbitrarily by char indices.

With combining marks, **each combining mark is still a code point**. Therefore counting code points is not equivalent to counting characters recognized by users.

**Do not slice a String at an arbitrary index if the index could fall inside a surrogate pair or between components of a grapheme cluster.** If building an editor, character selection/deletion must respect appropriate boundaries.

### 2.3. What Is an Extended Grapheme Cluster?

An **extended grapheme cluster** is a text segmentation unit under Unicode rules, usually close to a “user-perceived character”. A cluster may consist of a base character plus multiple combining marks; in emojis and other scripts it also has complex joining rules.

Java regex supports:

~~~java
// Illustrative snippet; not a standalone file.
Pattern grapheme = Pattern.compile("\\X");
Matcher matcher = grapheme.matcher(text);
int count = 0;
while (matcher.find()) {
    count++;
}
~~~

In **java.util.regex.Pattern**, **\\X** inside a Java string creates the regex pattern **\X**, meaning **one Unicode extended grapheme cluster**. For both representations of **ắ**, this counting snippet outputs **1**.

**A grapheme cluster is not synonymous with a “Vietnamese letter” under all linguistic rules or with one UI column.** Display width also depends on font, terminal, emoji, and shaping. Use an appropriate segmentation algorithm for cursor/backspace handling; do not slice a String using length().

## 3. Vietnamese Marks in Unicode

Vietnamese uses letters with vowel-shaping marks and tone marks. When canonically decomposed via **NFD**, many marks are represented as separate combining marks.

### 3.1. The Five Common Tone Marks

| Tone Mark | Unicode Name of Combining Mark | Code Point |
| --- | --- | --- |
| Huyền (grave) | COMBINING GRAVE ACCENT | **U+0300** |
| Sắc (acute) | COMBINING ACUTE ACCENT | **U+0301** |
| Ngã (tilde) | COMBINING TILDE | **U+0303** |
| Hỏi (hook above) | COMBINING HOOK ABOVE | **U+0309** |
| Nặng (dot below) | COMBINING DOT BELOW | **U+0323** |

The level tone (ngang, unmarked) requires no additional combining code point. When handling Vietnamese, do not pick characters with similar names and assume they are the right tone marks. Unicode recommends the combining marks listed above for Vietnamese.

### 3.2. Vowel-Shaping Marks

Several Vietnamese letter forms can decompose into a base letter and combining marks:

| Letter Form | Typical NFD Form | Notation |
| --- | --- | --- |
| **ă** | a + COMBINING BREVE | **U+0061 + U+0306** |
| **â** | a + COMBINING CIRCUMFLEX ACCENT | **U+0061 + U+0302** |
| **ê** | e + COMBINING CIRCUMFLEX ACCENT | **U+0065 + U+0302** |
| **ô** | o + COMBINING CIRCUMFLEX ACCENT | **U+006F + U+0302** |
| **ơ** | o + COMBINING HORN | **U+006F + U+031B** |
| **ư** | u + COMBINING HORN | **U+0075 + U+031B** |

For characters having both a vowel-shaping mark and a tone mark, the NFD form has **two combining marks or multiple components**. For example, **ắ** is **a + ◌̆ + ◌́**.

### 3.3. Special Case: đ Is Not d + Combining Mark

The letter **đ** is a distinct letter in Unicode (**U+0111**, uppercase **Đ** is **U+0110**). **NFD does not turn đ into d**. If an application wants an accent-insensitive search key that treats đ as equivalent to d, that is a **product-specific processing rule**, not a standard outcome of Unicode normalization.

Example:

~~~text
"Đặng" --NFD--> keeps Đ; ặ decomposes into components
      --strip marks--> "Đang" (depending on actual data)
      --map Đ→D--> "Dang"
      --lowercase--> "dang"
~~~

This mapping rule is useful for certain accent-insensitive searches, but it is **lossy**. Words with different accents can turn into the same key.

### 3.4. Correct Tone Placement Is a Linguistic Rule, Not Just Unicode

Normalizer knows Unicode composition/decomposition rules and canonical ordering of combining marks. It **does not automatically fix spelling errors or tone placement rules within a Vietnamese syllable**.

If a user puts a tone mark on the wrong letter, omits a mark, picks the wrong mark, or makes a typing mistake, NFC will not turn wrong content into the right word. Do not use **Normalizer.normalize(...)** as a Vietnamese spell-checker.

## 4. Unicode Normalization: NFC, NFD, NFKC, NFKD

Java provides **java.text.Normalizer** and the **Normalizer.Form** enum. The four forms remain Unicode's current classification:

| Form | Effect | Commonly Used When |
| --- | --- | --- |
| **NFD** | Canonical decomposition | Analyzing combining marks, controlled internal manipulation |
| **NFC** | Canonical decomposition then canonical composition | General text normalization, consistent comparison and storage |
| **NFKD** | Compatibility decomposition | Pipelines needing deliberate compatibility transformation |
| **NFKC** | Compatibility decomposition then composition | Special identifier/normalization rules defined by the system |

**NFC and NFD preserve canonical equivalence**. **NFKC and NFKD** can fold characters that carry **compatibility** distinctions such as presentation forms or symbols, so do not replace NFC with them by default for Vietnamese content whose meaning must be preserved.

### 4.1. NFC: Common Choice for General Text

~~~java
// Illustrative snippet, not a standalone program.
String canonical = Normalizer.normalize(input, Normalizer.Form.NFC);
~~~

NFC converts canonically equivalent strings to their corresponding canonical form. In the **ắ** example, both precomposed and decomposed representations resolve to **U+1EAF**.

NFC is a common practical choice for many text storage and comparison systems, but it must be a **convention applied uniformly** across data entry points, database writes, index updates, and queries.

**There is no guarantee every grapheme becomes a single code point after NFC.** Valid sequences exist with no precomposed character for the entire combination; NFC only composes when Unicode defines it according to the rules.

### 4.2. NFD: Useful When Inspecting Individual Components

~~~java
String decomposed = Normalizer.normalize(input, Normalizer.Form.NFD);
~~~

NFD decomposes characters that have canonical decomposition mappings and orders combining marks according to normalization rules. For **ắ**, the output has code points **U+0061 U+0306 U+0301**.

NFD does not mean “strip accents”. Accents remain present, simply as **separate code points**. If you delete combining marks after NFD, you are performing **diacritic stripping** — a transformation that loses linguistic information.

### 4.3. NFKC/NFKD: Differ in Compatibility

For instance, symbols with compatibility decompositions can change to ordinary letters/digits under NFKC/NFKD. Depending on the domain, this can be convenient for identifier matching or search, yet it can also erase distinctions the application needs to retain.

For ordinary Vietnamese text, use **NFC** when you want a consistent canonical storage form. Only use compatibility normalization when you have a **clear policy** regarding lossy transformations.

### 4.4. Checking Normalization Status

~~~java
// Illustrative snippet: is it already NFC-normalized?
boolean normalized = Normalizer.isNormalized(
        text, Normalizer.Form.NFC);
~~~

**isNormalized(...)** checks whether text is already in that form; it does not modify the text. If input is not NFC, call **normalize(...)** to produce the resulting String. Avoid calling normalize repeatedly without need on data that already has a clear storage contract.

## 5. Comparing Two Vietnamese Strings at the Semantic Level

### 5.1. String.equals Compares Code Units

Java **String.equals(...)** compares char sequence contents at the UTF-16 code unit level. It **does not automatically consider two canonically equivalent strings equal**.

~~~java
String precomposed = "\u1EAF";
String combining = "a\u0306\u0301";

System.out.println(precomposed.equals(combining)); // false
~~~

Both strings usually render identically, yet their code unit sequences differ. **String.compareTo(...)**, many map/set keys, and uniqueness checks relying on String equality are also affected if inputs do not share the same form.

### 5.2. Comparing After NFC

~~~java
String left = Normalizer.normalize(precomposed, Normalizer.Form.NFC);
String right = Normalizer.normalize(combining, Normalizer.Form.NFC);

System.out.println(left.equals(right)); // true
~~~

This is **canonical equivalence comparison**. If your goal is to check whether two strings have the same canonical Unicode content, normalize both to **the same form** before comparing.

In a large application, it is usually best to pick the form at the **data boundary** and store that exact form, rather than having each layer normalize differently. For example: validate input → NFC → persist → index/query all using NFC. Consistency with existing data is also needed, because changing rules midstream can expose previously unseen unique key conflicts.

### 5.3. Canonical Equality Differs from Case/Accent-Insensitive Comparison

Three distinct requirements:

1. **Equality by code units**: String.equals; distinguishes any bit-level difference in UTF-16.
2. **Equality by Unicode canonical equivalence**: normalize both sides to the same NFC/NFD then use equals.
3. **Accent-insensitive and/or case-insensitive search**: requires a separate **search policy**, potentially using NFD + removing combining marks + mapping đ/Đ + case handling.

The words **ma**, **má**, **mà**, **mã**, **mạ**, **mả** differ in meaning. Collapsing them into **ma** is an **approximate search** decision, not canonical equality.

**Do not use “accent stripping” for comparing security identifiers or data requiring preserved distinctions.** It can make different inputs turn into the same key.

## 6. Runnable Java 17+ Example: Printing Code Points and Length Types

Create a single file **VietnameseUnicodeDemo.java**. The program:

- Creates **ắ** in two ways: precomposed U+1EAF and decomposed **a + U+0306 + U+0301**.
- Prints code point sequences via **String.codePoints()**.
- Compares raw equality, NFC equality, and NFD equality.
- Counts UTF-16 units, code points, and grapheme clusters using regex **\\X**.
- Compares byte lengths under UTF-8.
- Tests with the phrase **Tiếng Việt**.
- Demonstrates building a **searchKey** that intentionally drops accents and maps đ → d, without confusing it with NFC.

### 6.1. Complete Code

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public final class VietnameseUnicodeDemo {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    private static String codePoints(String text) {
        return text.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    private static int graphemeCount(String text) {
        Matcher matcher = GRAPHEME.matcher(text);
        int count = 0;
        while (matcher.find()) {
            count++;
        }
        return count;
    }

    private static String searchKey(String text) {
        String decomposed = Normalizer.normalize(text, Normalizer.Form.NFD);
        String withoutMarks = decomposed.replaceAll("\\p{M}+", "");
        return withoutMarks.replace('đ', 'd')
                .replace('Đ', 'D')
                .toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        String composed = "\u1EAF";
        String decomposed = "a\u0306\u0301";

        System.out.println("composed=" + codePoints(composed));
        System.out.println("decomposed=" + codePoints(decomposed));
        System.out.println("rawEqual=" + composed.equals(decomposed));
        System.out.println("nfcEqual="
                + Normalizer.normalize(composed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC)));
        System.out.println("nfdEqual="
                + Normalizer.normalize(composed, Normalizer.Form.NFD)
                .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFD)));
        System.out.println("utf16Units=" + composed.length() + "/"
                + decomposed.length());
        System.out.println("codePoints=" + composed.codePointCount(0, composed.length())
                + "/" + decomposed.codePointCount(0, decomposed.length()));
        System.out.println("graphemes=" + graphemeCount(composed)
                + "/" + graphemeCount(decomposed));
        System.out.println("utf8Bytes="
                + composed.getBytes(StandardCharsets.UTF_8).length + "/"
                + decomposed.getBytes(StandardCharsets.UTF_8).length);
        System.out.println("nfdOfComposed="
                + codePoints(Normalizer.normalize(composed, Normalizer.Form.NFD)));
        String phrase = "Tiếng Việt";
        String alternate = Normalizer.normalize(phrase, Normalizer.Form.NFD);
        System.out.println("phraseRawEqual=" + phrase.equals(alternate));
        System.out.println("phraseNfcEqual="
                + Normalizer.normalize(phrase, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(alternate, Normalizer.Form.NFC)));
        System.out.println("searchKey=" + searchKey("Đặng"));
        System.out.println("nfcCheck=" + Normalizer.isNormalized(composed,
                Normalizer.Form.NFC));
    }
}
~~~

**This is a standalone Java program requiring no dependencies outside the JDK.** Using **Unicode escapes** for precomposed characters and combining marks ensures tests do not depend on how an editor saves the letter **ắ** when copying the file.

### 6.2. Compile and Run

In the directory containing **VietnameseUnicodeDemo.java**, requiring **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 --release 17 VietnameseUnicodeDemo.java
java VietnameseUnicodeDemo
~~~

On PowerShell, the two commands have the same form:

~~~powershell
javac -encoding UTF-8 --release 17 VietnameseUnicodeDemo.java
java VietnameseUnicodeDemo
~~~

**Exact stdout verified on OpenJDK 24.0.2:**

~~~text
composed=U+1EAF
decomposed=U+0061 U+0306 U+0301
rawEqual=false
nfcEqual=true
nfdEqual=true
utf16Units=1/3
codePoints=1/3
graphemes=1/1
utf8Bytes=3/5
nfdOfComposed=U+0061 U+0306 U+0301
phraseRawEqual=false
phraseNfcEqual=true
searchKey=dang
nfcCheck=true
~~~

### 6.3. Output Analysis

- **composed=U+1EAF**: precomposed form of **ắ** has only one code point.
- **decomposed=U+0061 U+0306 U+0301**: the same letter has a base code point and two combining marks.
- **rawEqual=false**: Java String.equals does not apply canonical equivalence automatically.
- **nfcEqual=true** and **nfdEqual=true**: both strings under the same Unicode normalization form have equal content.
- **utf16Units=1/3**: String.length returns UTF-16 code unit count. For the characters in this example, every code point is in the BMP so code units equal code points.
- **codePoints=1/3**: code point count still differs between composed and decomposed.
- **graphemes=1/1**: regex **\X** treats both representations as one extended grapheme cluster.
- **utf8Bytes=3/5**: UTF-8 serialization produces different byte counts if unnormalized; the charset does not apply NFC automatically.
- **nfdOfComposed=...**: shows Normalizer's canonical decomposition.
- **phraseRawEqual=false / phraseNfcEqual=true**: the issue is not limited to a single character, and appears in real **Tiếng Việt** text.
- **searchKey=dang**: optional example stripping marks and mapping **Đ** to **D**, then lowercasing. This is a lossy transformation, not canonical normalization.
- **nfcCheck=true**: the precomposed representation in the example is already in NFC form.

If you change the input or switch the Unicode version supported by the JDK, results for other cases may need re-testing. In particular, do not extrapolate from these **13 lines of output** to claim all strings or scripts share the same code point or grapheme counts.

## 7. Why Doesn't UTF-8 Automatically Fix Unicode Differences?

**UTF-8** is an **encoding** converting Unicode code points into a byte sequence. **Unicode normalization** is a rule for picking a canonical representation among canonically/compatibility equivalent strings. These are two different things.

~~~text
"ắ" in NFC: U+1EAF
      │ UTF-8 encoding
      ▼
     3 bytes

"a" + U+0306 + U+0301
      │ UTF-8 encoding
      ▼
     5 bytes

Visual display looks nearly identical; bytes differ.
~~~

**new String(bytes, StandardCharsets.UTF_8)** decodes bytes; it **has no contract to automatically NFC-normalize**. Likewise, **getBytes(StandardCharsets.UTF_8)** encodes existing code points rather than automatically merging combining marks.

If an application receives content over HTTP, files, message queues, or databases, it should:

1. **Decode with the right encoding** to obtain a valid Java String.
2. **Deliberately normalize** per an agreed rule (e.g., NFC for Vietnamese content).
3. **Validate** per product requirements; do not let normalization replace input validation rules.
4. **Store and index** the same form if that is the contract.
5. **Normalize queries** with the same rule when exact matching is needed.
6. **Encode back to UTF-8** when transmitting over network/files, with an explicit charset.

If data was already decoded with the wrong charset and produced corrupted characters, Normalizer cannot know the original bytes or restore valid Vietnamese.

## 8. Comparison, Search, and Sorting Are Three Separate Problems

### 8.1. Exact Matching

When an identifier is user text and the contract accepts canonical equivalence, you can do:

~~~java
// Illustrative snippet.
static String canonicalText(String raw) {
    return Normalizer.normalize(raw, Normalizer.Form.NFC);
}

// After normalizing both sides:
boolean equal = canonicalText(left).equals(canonicalText(right));
~~~

Important: this is not advice to normalize every system ID or secret. For **opaque tokens**, **hashes**, **digital signature inputs**, **passwords**, and data with byte-level contracts, preserve the rules defined by the protocol/authentication policy. Adding normalization unilaterally on one side can invalidate signatures, alter matching keys, or create data-merging vulnerabilities.

### 8.2. Accent-Insensitive Vietnamese Search

Some products want **Đặng** and **dang** to return the same search results. A separate search key can use:

~~~java
// Illustrative snippet excerpted from the runnable example.
private static String searchKey(String text) {
    String nfd = Normalizer.normalize(text, Normalizer.Form.NFD);
    String noMarks = nfd.replaceAll("\\p{M}+", "");
    return noMarks.replace('đ', 'd')
            .replace('Đ', 'D')
            .toLowerCase(Locale.ROOT);
}
~~~

**\\p{M}** in a Java string is the regex Unicode category **Mark** (including nonspacing marks and other mark subcategories). Removing marks after NFD not only removes the five Vietnamese tone marks, but can also remove vowel-shaping marks and marks from many other languages.

This technique is useful in an **approximate search index**, with these limitations:

- **ma**, **má**, **mà**, **mả**, **mã**, **mạ** can all become **ma**.
- **đ** does not turn into d via NFD; the example maps it separately to match search goals.
- **Locale.ROOT** handling is generic case mapping, not a complete Vietnamese search algorithm covering all linguistic rules.
- NFKC/NFKD or diacritic stripping can affect multilingual text in unintended ways.
- Search keys should be stored in a **secondary column/index**, never overwriting the original Vietnamese text users expect to see.
- For complex search, consider an appropriate tokenizer, analyzer, or Unicode/collation library and test with real data.

### 8.3. Sorting According to Vietnamese Rules

**Sorting** is not the same as **equals**. Java **String.compareTo** compares strings by code units; it is not a Vietnamese dictionary sorter.

Java provides **java.text.Collator**:

~~~java
// Illustrative snippet: requires importing java.text.Collator, java.util.Locale.
Collator collator = Collator.getInstance(Locale.forLanguageTag("vi-VN"));
words.sort(collator::compare);
~~~

**Collator** is a locale/collation comparison mechanism, though exact ordering, strength choices, and localization data depend on the JDK/provider. Test with a representative set of Vietnamese words for your product (đ/d, tone marks, uppercase, accented vowels). **Collator does not replace Normalizer as a storage convention**.

Do not rely on a fixed output order across every JDK/vendor when a problem requires strict reproducibility; if needed, select an explicit policy and collation version.

## 9. Applications in Databases and APIs

### 9.1. Visually Identical Duplicate Keys

Suppose a database stores two records with display name **"ắ"**. One came from an IME producing NFC, the other from a document in NFD. If the uniqueness column or comparison mechanism is byte/code-unit based and not configured for canonical equivalence, two records can slip past duplicate checks or behave inconsistently between Java and the database.

A clear strategy:

~~~text
HTTP/file input
      │
      ▼
UTF-8 decode
      │
      ▼
validate text policy
      │
      ▼
Normalizer.normalize(..., NFC)
      │
      ├── persist canonical value
      ├── derive canonical unique key
      └── index/query canonical value
~~~

**Do not claim every database always compares differently**: database collation, encoding, and normalization behavior depend on the product and configuration. The system must align behavior across **Java layer + persistence layer + search index**, and test real composed/decomposed cases.

### 9.2. Migrating Existing Data

If you decide to store new data in NFC while legacy data contains both NFC and NFD:

1. Identify the current contract and impact on business keys.
2. Run statistics within permitted scope to find keys that become canonically equivalent after normalization.
3. Define **how collisions will be resolved**; never merge two records by default just because canonical text matches.
4. Perform migration with rollback capability and backups; protect related foreign key or unique constraints.
5. Update write paths, search, validation, and API clients.
6. Test with Vietnamese names, multilingual data, and non-BMP text.

Do not normalize an entire production database directly without impact analysis: normalization can change byte representations and trigger collisions on unique indexes.

### 9.3. API Boundaries Need Clear Policies

An API accepting a **displayName** field may suit an NFC contract. Yet an **opaqueId** or **signaturePayload** field usually has a different contract. Do not write an interceptor that “normalizes every String field” regardless of data type.

Explicitly state in the API contract: which fields are normalized, when, how they are compared, and whether the application preserves original user text for display.

## 10. Slicing, Counting, and Editing Strings Without Breaking Accents

### 10.1. Do Not Slice Based on String.length for Display

For example, **ắ** in NFD has length 3. If you slice with **substring(0, 1)**, you only keep **a**, losing the accents. Slicing in the middle of marks can leave a leading combining mark, causing broken rendering when concatenated with subsequent text.

For characters outside the BMP, slicing at a UTF-16 index can also split a surrogate pair. Pick the algorithm by the right unit:

| Goal | Appropriate Unit |
| --- | --- |
| Limiting UTF-16 code units per a specific protocol | **String.length()** |
| Iterating Unicode scalars/code points | **codePoints()**, **offsetByCodePoints(...)** |
| Moving cursor / deleting one user-visible character cluster | **Extended grapheme clusters** |
| Limiting byte size of UTF-8 data | **getBytes(UTF_8).length** or suitable streaming encoder |
| Limiting terminal/UI display width | Environment-specific layout/font/width mechanism, not just length or grapheme count |

Some interfaces specify a “name length” limit in grapheme clusters. If you only count code points, strings with multiple combining marks may be treated unfairly.

### 10.2. Grapheme Rules Do Not Solve All UI Issues Either

**Pattern.compile("\\X")** enables extended grapheme cluster segmentation. However:

- A cluster can be a letter with multiple marks, an emoji sequence, or a complex script cluster.
- Pixel width depends on font/rendering and cannot be inferred from cluster count.
- Word selection, punctuation detection, and word/sentence cursor positioning require additional segmentation rules.
- Unicode/JDK versions affect which rules libraries implement over time; test with the types of text you support.

Do not use NFC normalization as a way to “shrink length to fit the UI”. Valid NFD can have more code units while representing the same grapheme.

## 11. Regex and Combining Characters

### 11.1. Why Letter-Checking Regexes Can Fail

A regex based on **[A-Za-z]** only matches ASCII letters. It does not match precomposed Vietnamese letters or combining marks. A regex using **\p{L}** matches letter code points, but a **combining mark** belongs to Unicode category **Mark**, not Letter.

Example:

~~~java
// Illustrative snippet; not complete validation for Vietnamese names.
String regex = "[\\p{L}\\p{M}]+";
boolean matching = Pattern.matches(regex, text);
~~~

This permits code points in category L or M, yet **does not** guarantee a valid personal name: a string containing only combining marks could match, and real names may include spaces, apostrophes, or hyphens depending on policy. Product validation must be explicitly defined and tested with NFC/NFD text.

### 11.2. Pattern.CANON_EQ and Pre-Normalization Strategy

Java regex has the **Pattern.CANON_EQ** flag to consider canonical equivalence during matching. However, if the system requires stable canonical text across the pipeline, **normalizing data to the same form first and matching with standard regex** is usually easier to control and keeps storage/indexing consistent.

Do not use CANON_EQ as a substitute for input contract design. Understand its limitations, overhead, and suitable regex cases; avoid applying it by default to untrusted text or overly complex patterns.

## 12. Normalization and Security: Do Not Arbitrarily Transform All Data

**Unicode canonical equivalence** does not mean any two visually similar strings are safe to treat as one. For instance, lookalike characters (homoglyphs/confusables) can belong to different scripts or code points that **NFC does not unify**.

Essential principles:

1. **NFC is not a confusable or phishing detector.** For public identifiers, usernames, or domains, you also need script checks, confusable checks, mixed-script rules, and corresponding policies.
2. **NFKC discards some compatibility distinctions.** Use only when the domain has a clear contract; do not silently apply to all text or keys.
3. **Do not arbitrarily normalize passwords/passphrases.** If an authentication system has an explicit normalization policy, both registration and verification must apply it uniformly; adding normalization on one side can break logins or introduce unintended aliasing.
4. **Do not modify text before verifying digital signatures/hashes if the protocol signs raw bytes.** Changing normalization can change bytes even when the text looks identical.
5. **Do not use accent-insensitive keys as default unique identities.** Different Vietnamese words can collide once accents are stripped.
6. **Normalization does not fix encoding-corrupted data.** Keep decoding, validation, normalization, and domain-specific matching separate.
7. **Test multilingual text.** A rule that works for Vietnamese might break personal names or content in other languages.

In user-friendly search problems, you can store an **accent-stripped search key** as a secondary index while keeping properly accented **display text**.

## 13. Common Errors and How to Fix Them

| Symptom | Typical Cause | How to Fix |
| --- | --- | --- |
| Two strings display as **ắ** yet equals returns false | One string is NFC, one is NFD | Print code points; normalize both to the same NFC/NFD before comparing |
| Accented Vietnamese name has surprisingly large length | Combining marks are separate code points | Use **Pattern \\X** if counting grapheme clusters |
| Slicing one character drops the accent | substring split between base and combining mark | Slice at grapheme boundaries, not arbitrarily by code units |
| Saved UTF-8 and read back, rawEqual still false | Encoding does not normalize automatically | Choose NFC/NFD at the boundary before serializing |
| Accent-insensitive search misses **Đặng** when typing dang | NFD does not map đ→d automatically | Define search policy mapping đ/Đ if business requires it |
| Stripping accents causes multiple words to collide | Diacritic stripping is lossy | Do not use as identity/unique key; preserve original text |
| \p{L} fails to match detached accents | Combining marks belong to category M | Add mark-handling rules and validate per context |
| Used equalsIgnoreCase thinking it normalized | Case-insensitive matching differs from canonical equivalence | Normalize separately; define clear case policy |
| Regex only matches ASCII | [A-Za-z] does not cover Unicode | Use Unicode properties and test NFC/NFD |
| Sorting Vietnamese via String.compareTo gives odd order | UTF-16 comparison is not Vietnamese collation | Consider Collator with appropriate locale |
| Vietnamese accents display wrong despite valid code points | Font/shaping/terminal unsupported or wrong marks | Inspect code points, font, and rendering; do not immediately blame Normalizer |
| Database has duplicate keys that look identical | Unique constraint/collation and normal form inconsistent | Design canonical key and migration plan |
| Normalized, then signature became invalid | Signed byte sequence changed | Respect signature contract and verify bytes per protocol |
| NFKC turns distinct symbols into one form | Compatibility transformation intentionally drops distinctions | Only use NFKC under explicit rules |
| Mojibake/font-corrupted data not fixed | Normalizer cannot re-decode wrong bytes | Fix encoding/decoding at the source |
| Grapheme count changes across JDK versions | Unicode segmentation rules evolve across supported versions | Test with the chosen toolchain and product rules |

### 13.1. Workflow for Investigating a Vietnamese Unicode Bug

When receiving a report “two identical names cannot be found”:

1. Obtain both strings in a test or authorized check environment; avoid logging sensitive personal data in production logs.
2. Print **code point sequences** in U+XXXX format in test/dev to spot precomposed vs. combining forms.
3. Check **Normalizer.isNormalized(text, NFC)** and compare **Normalizer.normalize(..., NFC)** results.
4. Verify the charset at input and serialization; do not treat UTF-8 as normalization.
5. Check whether database collation/unique constraints and search index mappings share the same policy.
6. Separate exact matching, case-insensitive matching, and accent-insensitive search.
7. Test **đ/Đ** as well, because NFD does not remove its stroke.
8. If the bug involves cursor, substring, or length, compare code units, code points, and grapheme clusters.
9. If it involves security identifiers, digital signatures, or passwords, verify the protocol before changing normalization.

## 14. Checklist for Java Applications Handling Vietnamese

- [ ] Prepare test fixtures covering both NFC and NFD, especially letters like **ắ, ộ, ơ, ư**.
- [ ] Distinguish the layers **UTF-16 units / Unicode code points / grapheme clusters**.
- [ ] Choose **NFC** or another form per contract; never assume all inputs arrive in the same form.
- [ ] Normalize consistently across ingestion, storage, indexing, and queries when canonical text is needed.
- [ ] Do not rely on String.equals for canonical equivalence without normalizing first.
- [ ] Do not remove combining marks in display data when accents must be kept.
- [ ] If supporting accent-insensitive search, store a separate search key and explicitly define rules for **đ/Đ**.
- [ ] Do not treat accent-stripped forms as identical in meaning or identity.
- [ ] Truncate/count visible characters with proper segmentation, not just String.length().
- [ ] Use UTF-8 explicitly at byte boundaries while remembering encoding does not normalize.
- [ ] Test database unique constraints, JDK versions, and product collation.
- [ ] Do not alter passwords, signature bytes, or opaque identifiers outside protocol.
- [ ] Preserve original Vietnamese data for accurate display to users.

## 15. Practice Exercises

1. Create two **á** strings using U+00E1 and U+0061 U+0301. Print code points, length, and UTF-8 byte length; explain why raw equals differs from post-NFC equals.
2. Create a String containing **ắ, ộ, ơ, ư** and convert it to NFD. Use **codePoints()** to list the resulting combining marks.
3. Write a **sameCanonicalText(a, b)** function that normalizes both inputs to NFC and compares. Test with **Tiếng Việt** in NFC and NFD.
4. Update the **searchKey** function to handle multi-word user strings while preserving the accented original. Test **ma, má, mã, mạ** and evaluate collisions.
5. Write a test for **Đặng**: confirm NFD plus mark removal alone does **not** turn Đ into D; then apply explicit mapping to obtain the desired result.
6. Create a String containing a non-BMP emoji; compare **length**, **codePointCount**, and **\\X**. Why can the counts differ?
7. Implement a function truncating a name to at most **5 extended grapheme clusters** without splitting combining marks. Write tests for both NFC and NFD.
8. Sort a list of Vietnamese names using **String.compareTo** and **Collator** with locale **vi-VN**; observe the differences and check output on your JDK.
9. Suppose the backend needs to add a unique index on displayName values stored for years. Draft a migration plan for when NFC causes two legacy keys to collapse into one.
10. Inspect a pipeline using digital signatures: if bytes were signed in NFD and the receiver silently converts to NFC, what can happen? Redesign the contract to avoid altering signed bytes.

## Conclusion

**A character the user sees is not necessarily one code point, and one code point is not equivalent to one Java char in all cases.** In Vietnamese, tone and vowel-shaping marks can be stored as **precomposed characters** or **base letter + combining marks**, two forms that are canonically equivalent yet differ in code unit and byte sequences.

In Java, **java.text.Normalizer** is the standard tool to bring text into NFC or NFD; **String.codePoints()** lets you inspect Unicode codes, while regex **\\X** helps count extended grapheme clusters. Use NFC under a unified policy for many exact-text tasks, and separate **accent-stripped search**, **collation**, **UI segmentation**, and **security-sensitive byte matching**. Never confuse Unicode normalization with encoding or Vietnamese spell checking.

**Current official references:**

- [Unicode Standard Annex #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/)
- [Unicode Standard, Chapter on Latin and Vietnamese](https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-7/)
- [Unicode FAQ: Normalization](https://unicode.org/faq/normalization.html)
- [Java SE 25: java.text.Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [Java SE 25: Normalizer.Form](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.Form.html)
- [Java SE 25: java.util.regex.Pattern and \\X](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE 25: java.lang.String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Java SE 25: java.text.Collator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Collator.html)
