# Java 7 — Locale and Unicode: Script Detection and Code-Point Text Iteration

## 1. Lesson Objectives and Scope

Java stores `String` as a sequence of **UTF-16 code units**, whereas Unicode processing often requires working with **code points** and **script** classification. Consequently, iterating with `charAt(i)` over `char` values can misparse characters outside the Basic Multilingual Plane, such as emoji. This lesson directly addresses **"Script Detection and Code-Point Text Iteration"** under the **"Locale and Unicode"** topic.

Core APIs introduced in Java 7, such as `Character.UnicodeScript` and `Character.codePointAt`, remain useful in Java 17+. This lesson also uses modern APIs including `String.codePoints()`, Java Stream `toList()`, `Locale.forLanguageTag`, `Normalizer`, and Java 17 Unicode-aware regular expressions, avoiding outdated encoding practices.

Expected outcomes:
1. Distinguish UTF-16 `char`, Unicode code point, Unicode scalar value, grapheme cluster, and rendered glyph.
2. Iterate `String` forward/backward accurately using `codePointAt`/`codePointBefore` with `Character.charCount`.
3. Use `String.codePoints()` and understand how it differs from `String.chars()`.
4. Classify code points via `Character.UnicodeScript.of(cp)`.
5. Understand `COMMON`, `INHERITED`, `UNKNOWN`, and limitations of the script property.
6. Use `UnicodeScript.forName` for script names and supported ISO 15924 aliases.
7. Distinguish a code point's script from `Locale.getScript()` and `UnicodeBlock`.
8. Avoid confusing code points with user-perceived characters; know `\X` and grapheme segmentation needs.
9. Use `String.offsetByCodePoints`, `String.codePointCount`, `Character.toChars`, and `StringBuilder.appendCodePoint`.
10. Detect UTF-16 **unpaired surrogates** and avoid treating them as valid scalar values.
11. Recognize normalization, combining marks, and locale-sensitive case mapping.
12. Assess mixed-script/visual spoofing risks without making overstated security claims.
13. Apply supported Java 17 APIs across 18 runnable standalone examples with verified output.

## 2. Five Distinct Layers of Unicode Text

```text
Raw bytes (UTF-8, UTF-16BE, ...)
        |
 Decode using correct Charset
        |
Java String: UTF-16 code units (char)
        |
Code-point iteration: int from String.codePoints()
        |
Unicode properties: Script, Category, Normalization
        |
Grapheme segmentation / text layout
        |
Glyphs rendered by font and shaping engine
```

Never conflate these layers:

| Concept | Description | Example |
| --- | --- | --- |
| Byte | Unit in encoding/storage | UTF-8 uses variable numbers of bytes |
| `char` / UTF-16 code unit | Unsigned 16-bit value in Java | A supplementary emoji uses two `char`s |
| Code point | Value in U+0000..U+10FFFF Unicode coding space | `U+1F600` |
| Unicode scalar value | Code point **excluding** surrogate range U+D800..U+DFFF | U+1F600 is a scalar; U+D83D is not |
| Grapheme cluster | Visual/editing character unit per Unicode segmentation | `e` + combining acute accent |
| Glyph | Visual shape determined by font/shaping | One cluster can map to multiple glyphs or one ligature |

**This lesson directly covers code points and scripts**, without claiming to solve all grapheme segmentation or rendering problems.

### 2.1. Why Is `String.length()` Not the Count of "Unicode Characters"?

`String.length()` counts **UTF-16 code units**. Emoji `U+1F600` encodes as two `char`s (a high and a low surrogate) because its code point exceeds U+FFFF. In `"A"` + U+1F600 + `"漢"`, `length() == 4`, yet there are **3 code points**.

### 2.2. When Is `char` Still Useful?

When processing UTF-16-unit-based protocols/formats, working with `char[]`, or handling validated ASCII/BMP-only data, `char` can be appropriate. The mistake is assuming **every `char` is a complete Unicode character**.

## 3. UTF-16: What Is a Surrogate Pair?

Code points in the BMP (U+0000..U+FFFF, excluding surrogates) occupy **one `char`**. Scalar values from U+10000 to U+10FFFF occupy **two `char`s**:

- High surrogate: U+D800..U+DBFF.
- Low surrogate: U+DC00..U+DFFF.
- A high surrogate followed by a low surrogate encodes **one supplementary code point**.

Example of `U+1F600` in Java:

```java
String emoji = "\uD83D\uDE00";
System.out.println(emoji.length());                  // 2 UTF-16 units
System.out.println(emoji.codePoints().count());      // 1 code point
System.out.println(emoji.codePointAt(0)==0x1F600);   // true
```

This is a **Java fragment**, not a standalone `main` class. The escape sequences `\uD83D\uDE00` represent the surrogate pair in Java source. The Java compiler processes Unicode escapes early; in these examples the pair forms a valid string with one supplementary code point.

### 3.1. A Code Point Is an `int`, Not a `char`

Java returns code points as `int` to cover the full U+0000..U+10FFFF range. Never cast `int cp` to `char` to store an emoji; casting keeps only the low 16 bits and loses data.

### 3.2. Do Not Increment the Index by 1

A code-point loop must advance index `i` by `Character.charCount(cp)` (1 or 2 for normal UTF-16 code points), rather than unconditionally doing `i++`.

## 4. Character.UnicodeScript: Detecting a Code Point's Script

`Character.UnicodeScript` is an `enum` listing script names from the JDK's Unicode data. Usage:

```java
Character.UnicodeScript script =
    Character.UnicodeScript.of(0x0416);
System.out.println(script);  // CYRILLIC
```

This is an illustrative fragment. `of(int codePoint)` throws `IllegalArgumentException` if the input lies outside the valid code-point range.

Common classification examples:

| Code point | Description | `UnicodeScript.of` |
| --- | --- | --- |
| U+0041 | Latin capital A | `LATIN` |
| U+0416 | Cyrillic capital Zhe | `CYRILLIC` |
| U+6F22 | CJK Unified Ideograph | `HAN` |
| U+0915 | Devanagari letter Ka | `DEVANAGARI` |
| U+0628 | Arabic letter Beh | `ARABIC` |
| U+1F600 | Grinning face emoji | `COMMON` |
| U+0301 | Combining acute accent | `INHERITED` |
| U+0035 | Digit 5 | `COMMON` |

**Never infer** from `LATIN` that text is English, from `HAN` that text is Chinese, or from `ARABIC` that every character belongs to the Arabic language. **Script is a code-point property; language is a different property/context.**

## 5. Program 1 — ScriptPropertyDemo.java

```java
import java.util.Locale;

public final class ScriptPropertyDemo {
 public static void main(String[] args) {
   int[] cps={
       'A',0x0416,0x6F22,0x0915,0x0628,
       0x1F600,0x0301,'5'
   };
   for(int cp:cps) {
     System.out.println(String.format(
         Locale.ROOT,"U+%04X=%s",cp,
         Character.UnicodeScript.of(cp)));
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ScriptPropertyDemo.java
java ScriptPropertyDemo
```

**Verified stdout:**

```text
U+0041=LATIN
U+0416=CYRILLIC
U+6F22=HAN
U+0915=DEVANAGARI
U+0628=ARABIC
U+1F600=COMMON
U+0301=INHERITED
U+0035=COMMON
```

`String.format(Locale.ROOT,...)` pins the locale when formatting demo output; it does not affect `UnicodeScript.of`. Script enum constants and coverage may expand as the JDK updates its Unicode version; test on your target JDK rather than hardcoding assumptions that the Unicode database never changes.

## 6. COMMON, INHERITED, and UNKNOWN Do Not Mean "Broken"

Understand these three values accurately:

- **`COMMON`**: code points not tied to a single writing system, such as many digits, punctuation marks, and emoji.
- **`INHERITED`**: code points such as combining marks, whose script inherits from surrounding context.
- **`UNKNOWN`**: code points not yet assigned a script in the JDK's Unicode version or lacking a specific script, such as unassigned code points.

Do not ignore `INHERITED` marks when normalizing text; they can affect rendering, matching, diacritics, and security. Also avoid blindly assigning every `COMMON` character to the preceding character's script: Unicode defines **Script_Extensions** and more nuanced segmentation rules.

### 6.1. Script_Extensions Differ from Script

`UnicodeScript.of(cp)` returns the basic **Script** property, not the full `Script_Extensions` set for each character. A punctuation mark or combining mark can be valid across multiple script contexts. Building a full mixed-script/identifier analyzer per Unicode TR39 requires the full algorithm, not just an `EnumSet` and `of`.

## 7. Forward Code-Point Iteration with codePointAt

Standard pattern for `String`:

```java
for (int i=0; i<text.length();) {
    int cp=text.codePointAt(i);
    // Process this Unicode code point.
    i+=Character.charCount(cp);
}
```

This is an **illustrative fragment** using `String text`. `i` is always a **UTF-16 offset**. `cp` is an `int` code point. For a valid surrogate pair, `charCount(cp) == 2`, advancing past both high and low surrogates.

### 7.1. Use String.codePointAt or Character.codePointAt?

Several overloads exist:
- `String.codePointAt(int index)`.
- `Character.codePointAt(CharSequence seq,int index)`.
- `Character.codePointAt(char[] a,int index)` and range-bounded overloads.

For `String`, the instance method is concise. For APIs accepting an arbitrary `CharSequence`, `Character.codePointAt(sequence,index)` fits well. Beware mutable `CharSequence`s: concurrent mutation during iteration breaks offset logic. Use immutable `String` or take a snapshot if needed.

## 8. Program 2 — ForwardCodePointDemo.java

```java
import java.util.Locale;

public final class ForwardCodePointDemo {
 public static void main(String[] args) {
   String s="A\uD83D\uDE00\u6F22";

   System.out.println("utf16Length="+s.length());
   System.out.println("codePointCount="+
       s.codePointCount(0,s.length()));

   for(int index=0;index<s.length();) {
     int cp=s.codePointAt(index);
     System.out.println("index="+index+" cp="+
         String.format(Locale.ROOT,"U+%04X",cp));
     index+=Character.charCount(cp);
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ForwardCodePointDemo.java
java ForwardCodePointDemo
```

**Verified stdout:**

```text
utf16Length=4
codePointCount=3
index=0 cp=U+0041
index=1 cp=U+1F600
index=3 cp=U+6F22
```

**Explanation:** index 1 holds the emoji's high surrogate. `codePointAt(1)` combines the pair and returns `0x1F600`; `Character.charCount` returns 2 so the next index is 3, skipping the low surrogate at index 2. The final Han character uses one UTF-16 code unit.

## 9. Backward Iteration with codePointBefore

To scan a string right-to-left by code points:

```java
for(int i=text.length();i>0;) {
    int cp=text.codePointBefore(i);
    i-=Character.charCount(cp);
    // Process cp; i points to its UTF-16 starting position.
}
```

This is an **illustrative fragment** requiring `String text`. `codePointBefore(i)` reads the code point **immediately before** index `i`. Starting at `length()`, subtract the UTF-16 unit count of the code point just read.

**Never** just do `i--` and inspect `charAt(i)`, as that splits a surrogate pair into invalid halves.

## 10. Program 3 — BackwardCodePointDemo.java

```java
import java.util.Locale;

public final class BackwardCodePointDemo {
 public static void main(String[] args) {
   String s="A\uD83D\uDCA1\u4E2D";

   for(int index=s.length();index>0;) {
     int cp=s.codePointBefore(index);
     index-=Character.charCount(cp);
     System.out.println("index="+index+" cp="+
         String.format(Locale.ROOT,"U+%04X",cp));
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BackwardCodePointDemo.java
java BackwardCodePointDemo
```

**Verified stdout:**

```text
index=3 cp=U+4E2D
index=1 cp=U+1F4A1
index=0 cp=U+0041
```

`U+1F4A1` is a supplementary code point occupying two units. Stepping backward from index 3, `codePointBefore` pairs offsets 1 and 2 properly and reduces the index by 2.

## 11. String.chars() vs. String.codePoints()

Java has two easily confused streams:

| API | Returned data | Surrogate pair |
| --- | --- | --- |
| `String.chars()` | `IntStream` of **UTF-16 char values** | Two ints corresponding to high and low |
| `String.codePoints()` | `IntStream` of **Unicode code points** | One int for a valid pair |
| `String.length()` | Number of UTF-16 code units | Counts as 2 |
| `String.codePointCount(0,length())` | Number of code points in UTF-16 range | Counts as 1 for a valid pair |

**Crucial note:** `String.codePoints()` does not guarantee that the input is well-formed UTF-16. If an unpaired surrogate is present, the stream emits that surrogate code unit value (`int`) instead of throwing an error. The next section addresses this limitation.

### 11.1. When to Use Streams?

`s.codePoints().forEach(cp -> {...})` is convenient for statistics, property checks, or stateless transforms. When you need **UTF-16 offsets for substrings**, a manual loop or `offsetByCodePoints` fits better. Never assume streams are automatically faster; choose based on readability, allocations, and actual benchmarks.

## 12. Program 4 — CharsVsCodePointsDemo.java

```java
import java.util.Arrays;

public final class CharsVsCodePointsDemo {
 public static void main(String[] args) {
   String s="A\uD83D\uDE00\u0301";

   System.out.println("charUnits="+s.chars().count());
   System.out.println("logicalCodePoints="+
       s.codePoints().count());
   System.out.println("utf16Units="+
       Arrays.toString(s.chars().toArray()));
   System.out.println("codePoints="+
       Arrays.toString(s.codePoints().toArray()));
   System.out.println("scriptsByCodePoint="+
       s.codePoints()
        .mapToObj(cp->Character.UnicodeScript.of(cp).name())
        .toList());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CharsVsCodePointsDemo.java
java CharsVsCodePointsDemo
```

**Verified stdout:**

```text
charUnits=4
logicalCodePoints=3
utf16Units=[65, 55357, 56832, 769]
codePoints=[65, 128512, 769]
scriptsByCodePoint=[LATIN, COMMON, INHERITED]
```

`55357` and `56832` are the two surrogate code units of the emoji; `128512` is the combined code point. `769` (U+0301) is the combining acute accent, `INHERITED`.

## 13. Unpaired Surrogates: A Limitation You Cannot Ignore

A Java `String` can hold an isolated high surrogate or isolated low surrogate. That is **ill-formed UTF-16** for a sequence of Unicode scalar values. `String.codePoints()` still emits an `int` representing that surrogate code unit, without replacing it with `U+FFFD`.

Distinguish carefully:

- `Character.isValidCodePoint(0xD83D)` returns **true**, because U+D83D falls within the Unicode code point range U+0000..U+10FFFF.
- However, U+D83D is a **surrogate**, not a **Unicode scalar value**.
- A code point value in the surrogate range **must not** be used as a standalone scalar.
- `String.codePoints()` can emit `0xD83D` on ill-formed input.
- When text must be well-formed UTF-16, check explicitly for **unpaired surrogates**, not merely `isValidCodePoint`.

### 13.1. Checking That a String Contains Only Scalar Values

```java
boolean allScalars=text.codePoints()
    .allMatch(cp -> cp < 0xD800 || cp > 0xDFFF);
```

This is an **illustrative fragment** using `String text`. Because ints from `String.codePoints()` always lie in the UTF-16/code-point range, excluding the surrogate block suffices to verify no unpaired surrogates exist; properly paired surrogates decode to supplementary code points outside D800..DFFF.

Note that `Normalizer` and encoding steps may replace or handle malformed inputs differently; if policy requires **rejecting** malformed text, validate at the boundary instead of silently replacing and masking the cause.

## 14. Program 5 — SurrogateValidationDemo.java

```java
public final class SurrogateValidationDemo {
 public static void main(String[] args) {
   String unpaired="\uD83D";
   String paired="\uD83D\uDE00";

   System.out.println("unpairedLength="+unpaired.length());
   System.out.println("unpairedCodePoints="+
       unpaired.codePoints().count());
   System.out.println("unpairedStreamHasSurrogate="+
       unpaired.codePoints().anyMatch(
           cp->cp>=0xD800 && cp<=0xDFFF));
   System.out.println("isValidCodePointSurrogateValue="+
       Character.isValidCodePoint(0xD83D));

   System.out.println("pairedUtf16Length="+
       paired.length());
   System.out.println("pairedCodePoints="+
       paired.codePoints().count());
   System.out.println("pairedAllUnicodeScalars="+
       paired.codePoints().allMatch(
           cp->cp<0xD800 || cp>0xDFFF));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SurrogateValidationDemo.java
java SurrogateValidationDemo
```

**Verified stdout:**

```text
unpairedLength=1
unpairedCodePoints=1
unpairedStreamHasSurrogate=true
isValidCodePointSurrogateValue=true
pairedUtf16Length=2
pairedCodePoints=1
pairedAllUnicodeScalars=true
```

**Intentional surprise:** `Character.isValidCodePoint` checks **code point range**, not **scalar value**. When security or serialization requires well-formed text, additional validation is needed.

## 15. Code-Point Offsets vs. UTF-16 Offsets

`String.substring(start,end)`, `charAt(index)`, and `String.length()` use **UTF-16 offsets**. To step to the Nth code point, use:

- `String.offsetByCodePoints(index,offset)`.
- `String.codePointCount(beginIndex,endIndex)`.

Never call `substring(0,n)` when `n` is a **code-point count**, as it can slice through the middle of a surrogate pair.

```text
String: A + U+1F600 + B
UTF-16 indices:
  A:   [0]
  emoji high: [1]
  emoji low:  [2]
  B:   [3]
  end: [4]

Code-point indices: 0=A, 1=emoji, 2=B, end=3
offsetByCodePoints(0,2) => UTF-16 index 3
```

## 16. Program 6 — OffsetByCodePointsDemo.java

```java
public final class OffsetByCodePointsDemo {
 public static void main(String[] args) {
   String s="A\uD83D\uDE00B";
   int afterSecond=s.offsetByCodePoints(0,2);

   System.out.println("lengthUtf16="+s.length());
   System.out.println("codePointCount="+
       s.codePointCount(0,s.length()));
   System.out.println("afterTwoCodePointsIndex="+
       afterSecond);
   System.out.println("firstTwoUtf16Length="+
       s.substring(0,afterSecond).length());
   System.out.println("codePointAtSecondIsEmoji="+
       (s.codePointAt(1)==0x1F600));
   System.out.println("lastCodePointStartsAt="+
       s.offsetByCodePoints(s.length(),-1));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OffsetByCodePointsDemo.java
java OffsetByCodePointsDemo
```

**Verified stdout:**

```text
lengthUtf16=4
codePointCount=3
afterTwoCodePointsIndex=3
firstTwoUtf16Length=3
codePointAtSecondIsEmoji=true
lastCodePointStartsAt=3
```

`substring(0,3)` keeps `A` + emoji as **3 UTF-16 units = 2 code points**. When truncating by user-perceived characters, `offsetByCodePoints` may still be insufficient if grapheme clusters contain multiple code points.

## 17. UnicodeScript.forName: Reading Names or Aliases

`Character.UnicodeScript.forName(String)` returns the enum constant matching a script name or a supported Unicode/ISO 15924 alias, such as `Latn`, `Cyrl`, or `Hani`.

Never assume **every** input string is a valid script name:
- Unrecognized aliases throw `IllegalArgumentException`.
- Validate/handle errors when input comes from configuration or users.
- Do not use `UnicodeScript.valueOf("Latn")` to look up ISO aliases; `valueOf` expects exact enum constant names, whereas `forName` handles aliases.
- When persisting cross-platform config, use canonical identifiers and test on supported JDKs.

## 18. Program 7 — ScriptAliasDemo.java

```java
public final class ScriptAliasDemo {
 public static void main(String[] args) {
   System.out.println("Latn="+
       Character.UnicodeScript.forName("Latn"));
   System.out.println("Latin="+
       Character.UnicodeScript.forName("LATIN"));
   System.out.println("Hani="+
       Character.UnicodeScript.forName("Hani"));
   System.out.println("Cyrl="+
       Character.UnicodeScript.forName("Cyrl"));

   boolean invalid=false;
   try {
     Character.UnicodeScript.forName("NotAScript");
   }catch(IllegalArgumentException ex){
     invalid=true;
   }
   System.out.println("invalidAliasRejected="+invalid);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ScriptAliasDemo.java
java ScriptAliasDemo
```

**Verified stdout:**

```text
Latn=LATIN
Latin=LATIN
Hani=HAN
Cyrl=CYRILLIC
invalidAliasRejected=true
```

## 19. UnicodeScript Differs from Locale.getScript()

A `Locale` describes conventions tied to **language, region, and script subtags**. For example in BCP 47:
- `en-Latn-US`: English with script subtag `Latn`.
- `sr-Cyrl-RS`: Serbian with script subtag `Cyrl`.
- `ja-JP`: no explicit script subtag; `Locale.getScript()` is an empty string.

By contrast, `Character.UnicodeScript.of('A')` inspects the **property of a specific character**; it **does not take a Locale**.

Distinguish clearly:

| Question | API |
| --- | --- |
| Which script does this code point belong to per the Unicode database? | `UnicodeScript.of(cp)` |
| Which script subtag is declared on this Locale? | `locale.getScript()` |
| What natural language is the text written in? | Neither API alone answers this |
| Need upper/lower casing rules for a language? | `toLowerCase(locale)`/`toUpperCase(locale)` with the right locale |
| Need real tokenization/word breaking? | Depends on segmentation/language rules, not script alone |

### 19.1. One Script Can Serve Many Languages

Latin script is used by many languages, not just English. Han characters appear in multiple East Asian writing systems and contexts. Script detection is **one signal**, not language identification.

## 20. Program 8 — ScriptVsLocaleDemo.java

```java
import java.util.Locale;

public final class ScriptVsLocaleDemo {
 public static void main(String[] args) {
   Locale en=Locale.forLanguageTag("en-Latn-US");
   Locale sr=Locale.forLanguageTag("sr-Cyrl-RS");
   Locale ja=Locale.forLanguageTag("ja-JP");

   System.out.println("localeEnglishScript="+
       en.getScript());
   System.out.println("localeSerbianScript="+
       sr.getScript());
   System.out.println("localeJapaneseScriptBlank="+
       ja.getScript().isEmpty());
   System.out.println("characterAScript="+
       Character.UnicodeScript.of('A'));
   System.out.println("characterCyrillicScript="+
       Character.UnicodeScript.of(0x0416));
   System.out.println(
       "localeScriptIsMetadataNotDetection=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ScriptVsLocaleDemo.java
java ScriptVsLocaleDemo
```

**Verified stdout:**

```text
localeEnglishScript=Latn
localeSerbianScript=Cyrl
localeJapaneseScriptBlank=true
characterAScript=LATIN
characterCyrillicScript=CYRILLIC
localeScriptIsMetadataNotDetection=true
```

**Never** assume `locale.getScript().isEmpty()` means `UNKNOWN` script: it merely indicates that the Locale **did not declare a script subtag**.

## 21. Combining Marks and Unicode Normalization

Two `String`s that **look identical** can differ in code-point count:

- `"\u00E9"` is U+00E9 (precomposed Latin small e with acute).
- `"e\u0301"` is U+0065 + U+0301 (Latin e + combining acute accent).

They usually look identical when rendered, yet:
- Composed: 1 code point.
- Decomposed: 2 code points.
- U+0065 has `UnicodeScript.LATIN`.
- U+0301 has `UnicodeScript.INHERITED`.
- Java's `String.equals` does not automatically treat canonically equivalent strings as equal.

`java.text.Normalizer` provides `NFC`, `NFD`, `NFKC`, and `NFKD`. When canonical equivalence matters, enforce a consistent normalization policy at system boundaries, such as NFC for many use cases. **Never** choose compatibility normalization/NFKC arbitrarily on sensitive data: it applies broader transformations that can alter representation or meaning.

### 21.1. A Combining Mark's Script Cannot Be Judged Visually Alone

Because combining marks are classified as `INHERITED`, a "Latin letters only" check requiring **every** code point to be `LATIN` will reject many valid accented Latin strings. Conversely, ignoring all marks opens confusable/spoofing gaps unless governed by a complete policy.

## 22. Program 9 — CombiningNormalizationDemo.java

```java
import java.text.Normalizer;

public final class CombiningNormalizationDemo {
 public static void main(String[] args) {
   String decomposed="e\u0301";
   String composed="\u00E9";

   System.out.println("decomposedCodePoints="+
       decomposed.codePoints().count());
   System.out.println("composedCodePoints="+
       composed.codePoints().count());
   System.out.println("decomposedScripts="+
       decomposed.codePoints()
           .mapToObj(cp->
               Character.UnicodeScript.of(cp).name())
           .toList());
   System.out.println("nfcEqualsComposed="+
       Normalizer.normalize(
           decomposed,Normalizer.Form.NFC)
           .equals(composed));
   System.out.println("nfdEqualsDecomposed="+
       Normalizer.normalize(
           composed,Normalizer.Form.NFD)
           .equals(decomposed));
   System.out.println("markTypeNonSpacing="+
       (Character.getType(0x0301)==
           Character.NON_SPACING_MARK));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CombiningNormalizationDemo.java
java CombiningNormalizationDemo
```

**Verified stdout:**

```text
decomposedCodePoints=2
composedCodePoints=1
decomposedScripts=[LATIN, INHERITED]
nfcEqualsComposed=true
nfdEqualsDecomposed=true
markTypeNonSpacing=true
```

Accurate interpretation: NFC/NFD yield equivalence for this example pair. Do not assume all visual confusables are canonical equivalents; many lookalike characters still **differ in code points, scripts, and normalization results**.

## 23. Code Points Are Not Grapheme Clusters

Grapheme clusters aim to model a character unit as a user perceives it when moving a cursor, pressing backspace, or reading text:

- `e` + U+0301: 2 code points, normally 1 grapheme cluster.
- Emoji with skin-tone modifiers or variation selectors can comprise multiple code points.
- Emoji ZWJ sequences and regional-indicator flags comprise multiple code points.
- Text shaping can also involve ligatures, fonts, and context.

Java 17 `java.util.regex.Pattern` supports `\X` for Unicode extended grapheme cluster matching. Use `Matcher` to count clusters in examples, remembering that **Unicode segmentation implementations and data versions** can vary across JDKs. If an application requires full up-to-date Unicode UAX #29 algorithms—especially for emoji sequences and text editing—check JDK/Unicode versions and consider specialized libraries like ICU4J (where permitted).

### 23.1. When to Use Code Points vs. Graphemes?

| Requirement | Unit |
| --- | --- |
| Reading `UnicodeScript` or `Character` category | Code point |
| Computing UTF-16 offsets for Java indexing | `char` / UTF-16 offset |
| Processing every Unicode scalar in an analyzer | Code point + validation |
| Counting/truncating by user-perceived characters | Grapheme cluster |
| Rendering, line breaking, font fallback | Text layout/shaping engine |
| Byte limits for network/database | Encoded byte length per Charset |

Never implement "username max 20 characters" solely with `String.length()` without defining the unit. Nor should you assume `codePointCount` matches "20 user characters" across every script.

## 24. Program 10 — GraphemeClusterDemo.java

```java
import java.util.regex.*;

public final class GraphemeClusterDemo {
 public static void main(String[] args) {
   String s="e\u0301X";
   Matcher m=Pattern.compile("\\X").matcher(s);
   int graphemes=0;
   while(m.find())graphemes++;

   System.out.println("utf16Units="+s.length());
   System.out.println("codePoints="+
       s.codePoints().count());
   System.out.println("graphemeClusters="+graphemes);
   System.out.println(
       "codePointsNotUserCharacters=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 GraphemeClusterDemo.java
java GraphemeClusterDemo
```

**Verified stdout:**

```text
utf16Units=3
codePoints=3
graphemeClusters=2
codePointsNotUserCharacters=true
```

Even though `s.length() == 3` and `codePoints().count() == 3`, regex `\X` groups `e` + combining acute into **one** cluster, and `X` is the second cluster. This does not contradict U+0301 having script `INHERITED`.

## 25. Mixed-Script: A Warning Signal, Not a Complete Security Solution

Some characters **look very similar** while belonging to different scripts:
- Latin `a`: U+0061, `LATIN`.
- Cyrillic small a: U+0430, `CYRILLIC`.

For instance, a username or brand name mixing Latin and Cyrillic can look identical to pure Latin. A simple heuristic iterates code points and collects scripts other than `COMMON`/`INHERITED`/`UNKNOWN`. If more than one script appears, it can trigger review or stricter validation.

However, **there are major limitations**:
- Many legitimate identifiers use multiple scripts.
- Confusables exist **within the same script**.
- `COMMON`/`INHERITED` characters can still participate in joiner/mark tricks.
- Unicode `Script_Extensions` and `TR39` define far more sophisticated restriction and confusability models.
- Script checking alone misses many spoofing, directionality/bidi, and normalization issues.
- Avoid using a simple heuristic to label users "malicious" or blindly block all multi-script names.

To protect real domain names or identifiers, adopt an explicit **identifier policy**, appropriate standards (UTS #39, IDNA as applicable), and tested implementations rather than treating `UnicodeScript.of` as a complete validator.

## 26. Program 11 — MixedScriptPolicyDemo.java

```java
import java.util.*;

public final class MixedScriptPolicyDemo {
 static boolean mixed(String s) {
   Set<Character.UnicodeScript> scripts=
       EnumSet.noneOf(Character.UnicodeScript.class);

   s.codePoints().forEach(cp->{
     Character.UnicodeScript sc=
         Character.UnicodeScript.of(cp);
     if(sc!=Character.UnicodeScript.COMMON
         &&sc!=Character.UnicodeScript.INHERITED
         &&sc!=Character.UnicodeScript.UNKNOWN)
       scripts.add(sc);
   });
   return scripts.size()>1;
 }

 public static void main(String[] args) {
   System.out.println("asciiOnlySingleScript="+
       (!mixed("paypal")));
   System.out.println(
       "lookalikeLatinCyrillicMixed="+
       mixed("p\u0430ypal"));
   System.out.println(
       "mixedNotCompleteSpoofDetection=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MixedScriptPolicyDemo.java
java MixedScriptPolicyDemo
```

**Verified stdout:**

```text
asciiOnlySingleScript=true
lookalikeLatinCyrillicMixed=true
mixedNotCompleteSpoofDetection=true
```

`"p\u0430ypal"` contains Cyrillic U+0430 in the first `a` position. **The result is merely a mixed-script signal**, not a verdict on authorization or overall string safety. The example intentionally avoids logging raw user identifiers.

## 27. Locale-Sensitive Case Mapping Can Change Code-Point Count

Case conversion is not always one-to-one:
- A single character can expand into two code points after full case mapping.
- Results can depend on `Locale`.
- `Character.toLowerCase(int)` is a simple code-point mapping and does not substitute for `String.toLowerCase(Locale)` in all cases.

Example U+0130 (LATIN CAPITAL LETTER I WITH DOT ABOVE):
- `toLowerCase(Locale.ROOT)` can produce `i` + U+0307.
- `toLowerCase(Locale.forLanguageTag("tr-TR"))` produces `i`.

### 27.1. Why Does This Relate to Script?

After case mapping, code-point counts and combining marks can change. Analyzing scripts only before or after under a rule lacking normalization/context can skew validation or search. Establish a consistent order for Unicode processing and locale-sensitive case mapping.

## 28. Program 12 — LocaleCaseMappingDemo.java

```java
import java.util.Locale;

public final class LocaleCaseMappingDemo {
 public static void main(String[] args) {
   String upperDottedI="\u0130";
   String root=upperDottedI.toLowerCase(
       Locale.ROOT);
   String turkish=upperDottedI.toLowerCase(
       Locale.forLanguageTag("tr-TR"));

   System.out.println("sourceCodePoints="+
       upperDottedI.codePoints().count());
   System.out.println("rootLowerCodePoints="+
       root.codePoints().count());
   System.out.println("turkishLowerCodePoints="+
       turkish.codePoints().count());
   System.out.println("rootHasCombiningDot="+
       root.codePoints().anyMatch(cp->cp==0x0307));
   System.out.println("turkishIsAsciiI="+
       turkish.equals("i"));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LocaleCaseMappingDemo.java
java LocaleCaseMappingDemo
```

**Verified stdout:**

```text
sourceCodePoints=1
rootLowerCodePoints=2
turkishLowerCodePoints=1
rootHasCombiningDot=true
turkishIsAsciiI=true
```

This example only illustrates locale-dependent differences; do **not** conclude full Unicode case folding can be done properly by a single `toLowerCase` call. Case-insensitive matching for security/identifiers requires stricter policies.

## 29. UnicodeScript Differs from UnicodeBlock

`Character.UnicodeBlock.of(cp)` tells which **Unicode code-point allocation block** a code point lies in, such as `BASIC_LATIN`, `COMBINING_DIACRITICAL_MARKS`, or `EMOTICONS`.

`Character.UnicodeScript.of(cp)` tells the **writing system** per the Script property. These are two distinct properties:

```text
U+0041:
    UnicodeBlock = BASIC_LATIN
    UnicodeScript = LATIN

U+0301:
    UnicodeBlock = COMBINING_DIACRITICAL_MARKS
    UnicodeScript = INHERITED

U+1F600:
    UnicodeBlock = EMOTICONS
    UnicodeScript = COMMON
```

**Do not** use `UnicodeBlock` as a direct replacement for `UnicodeScript` when classifying languages or scripts. A single block can span multiple scripts, and a single script can be scattered across multiple blocks.

## 30. Program 13 — BlockVsScriptDemo.java

```java
public final class BlockVsScriptDemo {
 public static void main(String[] args) {
   System.out.println("latinBlock="+
       Character.UnicodeBlock.of('A'));
   System.out.println("latinScript="+
       Character.UnicodeScript.of('A'));
   System.out.println("combiningBlock="+
       Character.UnicodeBlock.of(0x0301));
   System.out.println("combiningScript="+
       Character.UnicodeScript.of(0x0301));
   System.out.println("emojiBlock="+
       Character.UnicodeBlock.of(0x1F600));
   System.out.println("emojiScript="+
       Character.UnicodeScript.of(0x1F600));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BlockVsScriptDemo.java
java BlockVsScriptDemo
```

**Verified stdout:**

```text
latinBlock=BASIC_LATIN
latinScript=LATIN
combiningBlock=COMBINING_DIACRITICAL_MARKS
combiningScript=INHERITED
emojiBlock=EMOTICONS
emojiScript=COMMON
```

## 31. UNKNOWN and Out-of-Range Code Points

`UnicodeScript.of(cp)` requires `cp` to be in the code-point range U+0000..U+10FFFF. If `cp` is negative or greater than U+10FFFF, the method throws `IllegalArgumentException`.

An **unassigned** code point such as U+0378 in the Unicode data used by Java 17 has `Character.getType(cp) == Character.UNASSIGNED` and `UnicodeScript.of(cp) == UNKNOWN`.

Be careful:
- `UNKNOWN` differs from `IllegalArgumentException`.
- A numerically valid code point is not guaranteed to be an assigned Unicode character.
- The surrogate range U+D800..U+DFFF lies inside the code-point range yet is not Unicode scalar values.
- Do not assume text is "corrupted" merely because `UNKNOWN` appears, especially across JDKs with different Unicode versions; define an explicit policy.

## 32. Program 14 — UnknownScriptDemo.java

```java
public final class UnknownScriptDemo {
 public static void main(String[] args) {
   int unassigned=0x0378;

   System.out.println("unassignedCharacter="+
       (Character.getType(unassigned)==
           Character.UNASSIGNED));
   System.out.println("unassignedScript="+
       Character.UnicodeScript.of(unassigned));

   boolean negativeRejected=false;
   boolean tooLargeRejected=false;
   try {
     Character.UnicodeScript.of(-1);
   }catch(IllegalArgumentException e){
     negativeRejected=true;
   }
   try {
     Character.UnicodeScript.of(0x110000);
   }catch(IllegalArgumentException e){
     tooLargeRejected=true;
   }

   System.out.println("negativeRejected="+
       negativeRejected);
   System.out.println("tooLargeRejected="+
       tooLargeRejected);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 UnknownScriptDemo.java
java UnknownScriptDemo
```

**Verified stdout:**

```text
unassignedCharacter=true
unassignedScript=UNKNOWN
negativeRejected=true
tooLargeRejected=true
```

Do not call `Character.UnicodeScript.of` on unchecked integers when external input may contain arbitrary numbers. With values from `String.codePoints()`, integers stay within range, though unpaired surrogates can still occur as explained earlier.

## 33. Counting Code Points per Script

When gathering script distribution in text, combine `String.codePoints()` with `EnumMap<UnicodeScript,Integer>`:

```text
"Hi "  -> Latin 2, Common 1
U+0416 -> Cyrillic 1
U+6F22 -> Han 1
U+1F600 -> Common 1

Total 6 code points
LATIN 2, CYRILLIC 1, HAN 1, COMMON 2
```

A statistics map supports reporting or policy checks, yet **does not automatically detect language or identifier safety**. Unicode scripts share marks/punctuation, and a multi-script token can be legitimate.

## 34. Program 15 — ScriptCountsDemo.java

```java
import java.util.*;

public final class ScriptCountsDemo {
 public static void main(String[] args) {
   String s="Hi \u0416\u6F22\uD83D\uDE00";
   Map<Character.UnicodeScript,Integer> count=
       new EnumMap<>(Character.UnicodeScript.class);

   s.codePoints().forEach(cp->
       count.merge(
           Character.UnicodeScript.of(cp),1,
           Integer::sum));

   System.out.println("codePoints="+
       s.codePoints().count());
   System.out.println("LATIN="+count.getOrDefault(
       Character.UnicodeScript.LATIN,0));
   System.out.println("CYRILLIC="+count.getOrDefault(
       Character.UnicodeScript.CYRILLIC,0));
   System.out.println("HAN="+count.getOrDefault(
       Character.UnicodeScript.HAN,0));
   System.out.println("COMMON="+count.getOrDefault(
       Character.UnicodeScript.COMMON,0));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ScriptCountsDemo.java
java ScriptCountsDemo
```

**Verified stdout:**

```text
codePoints=6
LATIN=2
CYRILLIC=1
HAN=1
COMMON=2
```

`EnumMap` fits well because keys are enum values. In production, when profiling large texts, bound input length and consider memory, lazy streams, and privacy; avoid logging raw identifiers containing personal data.

## 35. Safely Building Strings from Code Points

When you have an `int` scalar value and want to append it to a String:

- `Character.toChars(cp)` returns a `char[]` of 1 or 2 units.
- `StringBuilder.appendCodePoint(cp)` appends the proper UTF-16 representation.
- `Character.charCount(cp)` gives the number of code units.
- `Character.isSupplementaryCodePoint(cp)` checks whether a code point is supplementary.

**Never** write `(char)cp` for U+1F600; that truncates the upper bits. When input comes as an external integer, validate range and **exclude surrogate scalars** before inserting if well-formed Unicode text is required.

## 36. Program 16 — AppendCodePointDemo.java

```java
public final class AppendCodePointDemo {
 public static void main(String[] args) {
   int emoji=0x1F600;
   char[] units=Character.toChars(emoji);
   StringBuilder sb=new StringBuilder();
   sb.appendCodePoint('A').appendCodePoint(emoji);

   System.out.println("emojiUtf16Units="+
       units.length);
   System.out.println("builderLengthUtf16="+
       sb.length());
   System.out.println("builderCodePoints="+
       sb.codePoints().count());
   System.out.println("lastCodePointCorrect="+
       (sb.codePointBefore(sb.length())==emoji));
   System.out.println("isSupplementary="+
       Character.isSupplementaryCodePoint(emoji));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AppendCodePointDemo.java
java AppendCodePointDemo
```

**Verified stdout:**

```text
emojiUtf16Units=2
builderLengthUtf16=3
builderCodePoints=2
lastCodePointCorrect=true
isSupplementary=true
```

**Key takeaway:** StringBuilder holds one `char` for `A` and two `char`s for the emoji; code-point count is two.

## 37. Regex Script Properties for Filtering Text

Java 17 `java.util.regex.Pattern` supports script properties in regexes such as:
- `\p{sc=Latin}` — matches Unicode Script Latin.
- `\p{IsHan}` — matches Unicode Script Han.
- `\X` — extended grapheme cluster matching (distinct from script property).

Remember to **escape backslashes** in Java strings: regex `\p{sc=Latin}+` is written in Java source as `"\\p{sc=Latin}+"`.

**Do not** treat a regex script match as an English detector, Chinese detector, or complete homograph detector. When policies require Unicode `Script_Extensions`, identifier restriction levels, and confusables, simple `Pattern` script properties are insufficient.

## 38. Program 17 — RegexScriptPropertyDemo.java

```java
import java.util.regex.Pattern;

public final class RegexScriptPropertyDemo {
 public static void main(String[] args) {
   Pattern latin=Pattern.compile(
       "\\p{sc=Latin}+");
   Pattern han=Pattern.compile(
       "\\p{IsHan}+");

   System.out.println("latinWord="+
       latin.matcher("Java").matches());
   System.out.println("latinRejectsCyrillic="+
       (!latin.matcher("\u0416").matches()));
   System.out.println("hanCharacter="+
       han.matcher("\u6F22").matches());
   System.out.println(
       "regexScriptIsNotLanguage=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RegexScriptPropertyDemo.java
java RegexScriptPropertyDemo
```

**Verified stdout:**

```text
latinWord=true
latinRejectsCyrillic=true
hanCharacter=true
regexScriptIsNotLanguage=true
```

Regex `\p{sc=Latin}+` matches the whole string `Java` while rejecting Cyrillic U+0416; `\p{IsHan}+` matches a Han code point. `Matcher.matches()` evaluates the entire string.

## 39. Pitfall: Classifying Script with charAt

Given a string containing only supplementary emoji U+1F600:
- `length() == 2`.
- `charAt(0)` is the high surrogate; `charAt(1)` is the low surrogate.
- `UnicodeScript.of(s.charAt(0))` inspects the 16-bit surrogate value and returns `UNKNOWN`.
- `UnicodeScript.of(s.codePointAt(0))` inspects U+1F600 properly and returns `COMMON`.

Thus, **looping over `char` and calling `UnicodeScript.of(char)`** produces a false `"UNKNOWN script"` result for emojis, when the actual code point is `COMMON`.

## 40. Program 18 — CharLoopPitfallDemo.java

```java
public final class CharLoopPitfallDemo {
 public static void main(String[] args) {
   String s="\uD83D\uDE00";

   System.out.println("charLoopIterations="+
       s.length());
   System.out.println("codePointLoopIterations="+
       s.codePoints().count());
   System.out.println("firstCharIsHighSurrogate="+
       Character.isHighSurrogate(s.charAt(0)));
   System.out.println("secondCharIsLowSurrogate="+
       Character.isLowSurrogate(s.charAt(1)));
   System.out.println("wholeCodePointScript="+
       Character.UnicodeScript.of(
           s.codePointAt(0)));
   System.out.println("firstCharScript="+
       Character.UnicodeScript.of(
           s.charAt(0)));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CharLoopPitfallDemo.java
java CharLoopPitfallDemo
```

**Verified stdout:**

```text
charLoopIterations=2
codePointLoopIterations=1
firstCharIsHighSurrogate=true
secondCharIsLowSurrogate=true
wholeCodePointScript=COMMON
firstCharScript=UNKNOWN
```

This is the core mistake to avoid in this lesson: **`UnicodeScript` must receive a full code point from code-point iteration**, never an arbitrary UTF-16 code unit.

## 41. Processing Unicode Strings by Goal

Before writing text-inspection code, answer in sequence:

1. Which Charset decodes the input bytes? Are decoding errors handled?
2. Can the `String` contain unpaired surrogates? If disallowed, validate.
3. Is canonical normalization needed, or must raw input be preserved?
4. Do you need **code-point scripts** or **Locale metadata**?
5. What is your policy for `COMMON`/`INHERITED`?
6. Are `Script_Extensions`, grapheme boundaries, BiDi, or confusables needed?
7. Is the result for **statistics**, **display**, **search**, or **security enforcement**?
8. Must UTF-16 offsets be kept for highlighting/slicing?
9. Is there a risk of user input causing excessive CPU/memory usage?
10. Must Unicode rules/JDK versions match across services?

### 41.1. A Suggested Analysis Pipeline

```text
Input bytes
    |
Decode with explicit Charset, reject/replace malformed per policy
    |
Java String
    |
Validate well-formed UTF-16 if required
    |
Normalize consistently if required (NFC/NFD and policy)
    |
String.codePoints()
    |
Character.UnicodeScript.of(cp), Character.getType(cp)
    |
Apply script-specific analysis or collect statistics
    |
If UI editing/visual length needed: grapheme segmentation separately
```

**Never** silently normalize or lowercase before finalizing business, storage, and security policies. Passwords, source code, or legal text may require preserving exact bytes/characters per specific standards.

## 42. UTF-16 Offsets, Byte Offsets, and Grapheme Boundaries

This is a frequent source of bugs in editors, search/highlighting, and APIs:

| Offset unit | Where used | Warning |
| --- | --- | --- |
| UTF-16 unit offset | `String.charAt`, `substring`, regex match indices | Can fall mid-surrogate pair |
| Code-point offset | `offsetByCodePoints`, semantic Unicode processing | Can fall mid-grapheme cluster |
| Grapheme-cluster offset | Cursor/backspace/visible character positions | Requires Unicode segmentation |
| Byte offset | Database/network/file byte sequences | Encoding-dependent; does not equal UTF-16 offset |

A system spanning a Java backend, JavaScript frontend, and Python service must agree on **offset units** before exchanging positions. Java `String` and JavaScript `String` primarily use UTF-16 indexing; Python `str` indexes by Unicode code points, yet still not grapheme clusters. Never assume "character counts" match across platforms.

### 42.1. Search/Highlight Example

When using regex `Matcher.start()` on a Java `String`, indices are **UTF-16 offsets**. To compute the number of code points before a match:

```java
int codePointsBeforeMatch=
    text.codePointCount(0, matcher.start());
```

This is an **illustrative fragment** requiring `String text` and a matched `Matcher matcher`. Never treat `matcher.start()` as "number of Unicode characters" when text contains supplementary code points.

## 43. Unicode Data Versions and Portability

`Character.UnicodeScript` uses the Unicode data bundled with each JDK version. A newly added Unicode code point beyond what an older JDK knew can be classified differently upon upgrading the JDK.

Recommended practices:
- Run tests on the **actual Java runtime** used in production.
- When business/security policies depend on exact scripts, specify version/compatibility and review on JDK upgrades.
- Never hardcode a list of "all existing scripts" from an old tutorial.
- `UNKNOWN` on an older JDK does not mean a code point stays `UNKNOWN` forever.
- `Locale` script subtags, regex Unicode properties, and `Character` data may come from distinct datasets/versions; verify deployment standards.
- If you need Unicode datasets updated independently of the JDK, choose a dedicated versioned library.

To ensure consistent behavior across JVMs, **test the required code points directly** rather than inferring code-point properties from language names.

## 44. Performance and Resource Management

`String.codePoints()` is convenient and usually fast enough for script analysis. On very large texts, performance depends on:
- Code-point count.
- Memory allocations from `Stream`/boxing/lambda captures.
- Normalization and regex complexity.
- Input length and untrusted input sources.
- Whether offsets must be retained.
- Unicode property lookups and caching.

A manual `codePointAt(i);i+=charCount(cp)` loop can be handy with lower overhead when offsets are needed; still, do not claim it is faster than streams in every case. Benchmark with JMH if performance is critical.

### 44.1. codePointCount and Offsets in Long Strings

`codePointCount(begin,end)` may scan the slice to count surrogate pairs. Do not call it repeatedly inside a loop in a way that creates an $O(n^2)$ algorithm when a single pass suffices.

### 44.2. Memory and Input Limits

If user-provided data can be very long, bound bytes/code points/graphemes per business rules and protect memory. Avoid boxing an entire text into `Character` objects when primitive `IntStream` or a simple loop works.

## 45. Common Programming Mistakes

1. Thinking Java's `char` is a complete Unicode scalar value.
2. Using `String.length()` as the code-point count.
3. Using `s.chars()` to detect the script of an emoji.
4. Calling `UnicodeScript.of(s.charAt(i))` on strings containing supplementary symbols.
5. Incrementing `i++` instead of `i+=Character.charCount(cp)`.
6. Iterating backward one `char` at a time and breaking surrogate pairs.
7. Calling `substring(0,n)` when `n` is a code-point count.
8. Assuming `codePointAt` always returns a scalar value even on lone surrogates.
9. Assuming `Character.isValidCodePoint` rejects surrogate values.
10. Skipping unpaired-surrogate validation when encoding/storage requires well-formed text.
11. Casting `int codePoint` to `char` to store an emoji.
12. Using `UnicodeScript.of` to deduce a single natural language.
13. Concluding text is English from `UnicodeScript.LATIN`.
14. Concluding text is Chinese from `UnicodeScript.HAN`.
15. Treating `Locale.getScript()` as an automatic content script detector.
16. Treating a Locale without a script subtag as `UNKNOWN` Unicode script.
17. Using `UnicodeBlock` instead of `UnicodeScript`.
18. Completely ignoring `COMMON`/`INHERITED` in identifier security.
19. Treating every mixed-script identifier as malicious.
20. Trusting script detection alone to stop all confusables/homographs.
21. Forgetting `Script_Extensions` and Unicode TR39 when security requirements exist.
22. Thinking a combining mark is always a standalone grapheme.
23. Using `codePointCount` as grapheme-cluster length.
24. Using regex `\X` without checking Unicode version/emoji behavior.
25. Calling no-arg `String.toLowerCase()` when processing locale-specific data.
26. Assuming case conversion maps one code point to one code point.
27. Assuming visually identical strings satisfy `String.equals`.
28. Picking NFKC/NFKD arbitrarily when original text must be preserved.
29. Calling `UnicodeScript.forName` on unvalidated input without catching `IllegalArgumentException`.
30. Calling `valueOf("Latn")` expecting ISO script alias resolution.
31. Calling `UnicodeScript.of(-1)` or above U+10FFFF without range checking.
32. Treating `UNKNOWN` as the sole indicator of malformed input.
33. Treating integer code point U+D83D as a valid scalar value.
34. Equating UTF-8 byte length with Java UTF-16 `String` length.
35. Using regex `Matcher.start` directly as a code-point offset.
36. Failing to specify offset units when frontend/backend exchange positions.
37. Skipping tests for surrogate pairs, combining marks, mixed scripts, and lone surrogates.
38. Assuming Unicode property data is identical across every JDK.
39. Logging raw suspicious usernames without a redaction policy.
40. Implementing script confusable/security checks with just a simple `EnumSet`.
41. Treating script detection as a guarantee of font availability or rendering.
42. Failing to bound Unicode input size before an expensive pipeline.
43. Skipping null/empty input handling at application boundaries.
44. Using Unicode normalization as a substitute for authentication and canonical identifier policies.
45. Claiming Java 7 had `String.codePoints()` when it was added in Java 8; this lesson uses current Java 17.

## 46. Self-Check Exercises with Answers

**1.** What does `String.length()` count? **UTF-16 code units**.

**2.** What does `String.codePoints().count()` count? **Code points per Java's UTF-16 iteration, including lone surrogate units if present**.

**3.** How many `char`s does emoji U+1F600 require in UTF-16? **2**.

**4.** How many code points is emoji U+1F600? **1**.

**5.** Which script classification can a combining mark have? **INHERITED**.

**6.** Which script does ASCII `'A'` have? **LATIN**.

**7.** Which script does Cyrillic U+0416 have? **CYRILLIC**.

**8.** Which script does Han U+6F22 have? **HAN**.

**9.** Which script does emoji U+1F600 have? **COMMON**.

**10.** What does `UnicodeScript.of('5')` return? **COMMON**.

**11.** By what amount should a code-point loop advance the index? **`Character.charCount(cp)`**.

**12.** Which method is used for backward iteration? **`codePointBefore(index)`**.

**13.** How does `chars()` differ from `codePoints()`? **Iterates UTF-16 units instead of pairing surrogate pairs**.

**14.** What Java type does `s.codePointAt(i)` return? **`int`**.

**15.** What does `String.offsetByCodePoints(0,n)` return? **The UTF-16 index after `n` code points, if valid**.

**16.** Does `substring` take UTF-16 or code-point offsets? **UTF-16**.

**17.** Is a lone U+D83D a Unicode scalar value? **No**.

**18.** What does `Character.isValidCodePoint(0xD83D)` return? **`true`; it checks only numerical range**.

**19.** Does `String.codePoints()` throw on a lone surrogate? **No, it can emit the surrogate code unit as an `int`**.

**20.** What is a simple way to check for lone surrogates via a stream? **Reject values in U+D800..U+DFFF**.

**21.** What does `UnicodeScript.forName("Latn")` return? **LATIN**.

**22.** What does `UnicodeScript.forName("Hani")` return? **HAN**.

**23.** Which exception is thrown for an invalid alias? **`IllegalArgumentException`**.

**24.** What does `getScript` return for Locale `"en-Latn-US"`? **`Latn`**.

**25.** Does a Locale without an explicit script subtag have script property `Unknown`? **No; it simply lacks metadata**.

**26.** Does `UnicodeScript.of` identify natural language? **No**.

**27.** Are `UnicodeBlock` and `UnicodeScript` the same? **No**.

**28.** How many code points are in `e\u0301`? **2**.

**29.** How many code points are in `\u00E9`? **1**.

**30.** Can NFC of `e\u0301` match `\u00E9`? **Yes, as shown in the test example**.

**31.** Can a grapheme cluster contain multiple code points? **Yes**.

**32.** What is Java regex `\X` used for? **Matching an extended grapheme cluster**.

**33.** Does a mixed-script detector catch every spoofing attempt? **No**.

**34.** Does script detection always require `Script_Extensions` for every use case? **No for simple statistics; insufficient for complex policies**.

**35.** Does `toLowerCase(Locale.ROOT)` always keep the same code-point count? **No**.

**36.** Where does script `INHERITED` typically appear? **Combining marks and certain context-dependent characters**.

**37.** Does `UNKNOWN` mean an out-of-range code point? **No; the value is in range, yet unassigned a script**.

**38.** What does `UnicodeScript.of(0x110000)` do? **Throws `IllegalArgumentException`**.

**39.** How many UTF-16 units does `StringBuilder.appendCodePoint(0x1F600)` append? **2**.

**40.** Does `(char)0x1F600` produce a valid emoji? **No, it loses information**.

**41.** How is `\p{sc=Latin}` written inside a Java `String` literal? **`"\\p{sc=Latin}"`**.

**42.** Which offset unit does `Matcher.start()` use on a Java `String`? **UTF-16**.

**43.** Can script alone guarantee successful font rendering? **No**.

**44.** Can you assume Python, Java, and JavaScript always index strings by the same unit? **No**.

**45.** What is needed to support JDK Unicode version upgrades? **Testing scripts/code points and compatibility policies**.

**46.** What must be watched when processing accented Vietnamese text? **Combining marks, normalization, code points, and grapheme boundaries**.

**47.** When building a UI "20-character limit," what must be defined? **Whether the unit is UTF-16, code points, graphemes, or bytes**.

**48.** Does code-point iteration act as a security sanitizer on its own? **No**.

## 47. Java 17+ Code Review Checklist

- [ ] Input is decoded using an explicit Charset with a decoding-error policy.
- [ ] `char` is clearly distinguished from Unicode code point.
- [ ] `String.codePoints()` or `codePointAt` with proper `charCount` is used.
- [ ] Surrogate pairs are never sliced by passing code-point indices to `substring`.
- [ ] When UTF-16 offsets are needed, `offsetByCodePoints` is used.
- [ ] When iterating backward, `codePointBefore` is used.
- [ ] Supplementary characters are covered by tests.
- [ ] When well-formed Unicode is required, lone surrogates are rejected.
- [ ] `isValidCodePoint` alone is not treated as scalar validation.
- [ ] `int` code points are never cast to `char` to construct text.
- [ ] `UnicodeScript.of(cp)` is called on **full code points**.
- [ ] `COMMON`, `INHERITED`, and `UNKNOWN` are handled appropriately for the use case.
- [ ] Unicode scripts are never equated with Locale scripts or languages.
- [ ] `UnicodeBlock` is not used as a script detector.
- [ ] Mixed-script heuristics are not treated as complete anti-spoofing.
- [ ] For security identifiers, proper TR39/IDNA policies apply per domain.
- [ ] `Script_Extensions` is considered when language/script policies need higher precision.
- [ ] A consistent normalization policy exists when matching equivalent text.
- [ ] Case mapping uses the appropriate Locale and accounts for length expansion.
- [ ] When the UI requires user-perceived characters, grapheme segmentation is used.
- [ ] Tests cover combining marks and ZWJ/emoji if the app has a UI.
- [ ] Regex `\X` is not assumed identical across every JDK Unicode version.
- [ ] UTF-16 offsets are not confused with bytes/code points/graphemes.
- [ ] Tests cover invalid `UnicodeScript` aliases and out-of-range code points.
- [ ] JDK Unicode data versions are considered on runtime upgrades.
- [ ] Sensitive user data is never printed into diagnostics.
- [ ] Performance is benchmarked before optimizing stream vs. loop.
- [ ] Code examples use current Java SE 17+ APIs, never private internals.

## 48. Java SE 17 Documentation and Related Standards

- [`Character` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Character.html): `codePointAt`, `codePointBefore`, `charCount`, `toChars`, `isValidCodePoint`, `isSupplementaryCodePoint`, Unicode categories.
- [`Character.UnicodeScript` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Character.UnicodeScript.html): `of(int)`, `forName(String)`, `COMMON`, `INHERITED`, `UNKNOWN`.
- [`Character.UnicodeBlock` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Character.UnicodeBlock.html): Unicode blocks vs. scripts.
- [`String` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `length`, `charAt`, `codePointAt`, `codePointBefore`, `codePointCount`, `offsetByCodePoints`, `chars`, `codePoints`.
- [`StringBuilder` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/StringBuilder.html): `appendCodePoint`, code-point methods.
- [`Locale` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): `forLanguageTag`, `getScript`, locale-sensitive text.
- [`Normalizer` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD.
- [`Pattern` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/Pattern.html): `\p{sc=...}`, `\p{Is...}`, `\X`.
- [`IntStream` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html): primitive stream from `String.codePoints`.
- [Unicode Standard Annex #29](https://unicode.org/reports/tr29/): grapheme/word/sentence boundaries.
- [Unicode Technical Standard #39](https://unicode.org/reports/tr39/): identifier security, confusables, and mixed scripts.
- [Unicode Standard Annex #15](https://unicode.org/reports/tr15/): Unicode normalization.
- [Unicode Script Property](https://www.unicode.org/reports/tr24/): Script and Script_Extensions.

**Summary:** `Character.UnicodeScript.of(cp)` identifies the **script property of a code point**, not a natural language or font. In Java, iterate text by **Unicode code points** using `String.codePoints()` or `codePointAt + Character.charCount`; never loop over `char` assuming each `char` is a complete character. Pay attention to `COMMON`/`INHERITED`/`UNKNOWN`, unpaired surrogates, normalization, and the distinctions among script, `Locale`, and grapheme clusters. These APIs remain well supported on Java 17+, yet do not on their own provide language detection, text rendering, or complete Unicode spoofing protection.