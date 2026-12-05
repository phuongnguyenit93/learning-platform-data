# reverse and Handling Surrogate Pairs

## 1. Why does reverse need to understand Unicode?

In Java, String and StringBuilder store text in UTF-16. A char element is a 16-bit code unit, not necessarily a complete Unicode character. Characters in the Basic Multilingual Plane usually use one char; characters outside this region are represented by two chars called a surrogate pair.

When calling `StringBuilder.reverse()`, the goal is usually to reverse the order of characters. If each char were reversed naively, a surrogate pair could be reversed into a low-surrogate preceding a high-surrogate and would no longer represent the original code point properly.

Java already handles this case in the contract of `StringBuilder.reverse()`: valid surrogate pairs are treated as a single unit when reversing. However, that does not yet mean properly reversing the characters the user sees on screen. Unicode also has combining marks, variation selectors, emoji modifiers, and emoji sequences joined with ZWJ.

Three levels must be distinguished:

- UTF-16 code unit: the 16-bit char unit that StringBuilder stores.
- Unicode code point: a Unicode code value; may occupy one or two code units.
- Grapheme cluster: a text unit that the user usually perceives as one displayed character.

## 2. StringBuilder stores strings as UTF-16 code units

Java's `char` type is 16 bits wide. Most common characters lie in the range U+0000 to U+FFFF and can be represented by a single char. Code points from U+10000 to U+10FFFF require two code units:

- High surrogate lies in the range U+D800 to U+DBFF.
- Low surrogate lies in the range U+DC00 to U+DFFF.
- A high surrogate immediately preceding a low surrogate forms a surrogate pair.
- This pair represents a supplementary code point outside the Basic Multilingual Plane.

For example, code point U+1F600 is represented by the pair `\uD83D\uDE00`:

~~~java
String text = "\uD83D\uDE00";

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 1 code point
~~~

Therefore, `length()` returns the number of code units, not the number of code points or displayed characters.

## 3. How are surrogate pairs formed and recognized?

APIs in Character can be used to recognize surrogates:

~~~java
char high = '\uD83D';
char low = '\uDE00';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
System.out.println(Character.isSurrogatePair(high, low)); // true

int codePoint = Character.toCodePoint(high, low);
System.out.printf("U+%X%n", codePoint); // U+1F600
~~~

A pair is only valid when the high surrogate precedes the low surrogate. Two isolated surrogate chars do not automatically form a supplementary code point.

Java String can contain unpaired surrogate code units because the string type does not automatically validate all UTF-16 data. If a system requires well-formed Unicode text, malformed strings must be checked or rejected at the data-ingestion boundary; do not use reverse to fix bad data.

## 4. reverse() reverses order and returns the same StringBuilder

`StringBuilder.reverse()` mutates the content of the builder itself and returns the same object. It does not create a new StringBuilder.

~~~java
StringBuilder builder = new StringBuilder("abcdef");
StringBuilder returned = builder.reverse();

System.out.println(builder);          // fedcba
System.out.println(returned == builder); // true
~~~

If you need to keep the original string intact, create a builder from that string:

~~~java
String original = "Java";
String reversed = new StringBuilder(original).reverse().toString();

System.out.println(original); // Java
System.out.println(reversed); // avaJ
~~~

This is a mutable operation. Any other references pointing to the same StringBuilder will observe the reversed content after the call.

## 5. reverse() preserves order inside a surrogate pair

The contract of `StringBuilder.reverse()` specifies that surrogate pairs are treated as a single character during the reversal operation. The high-surrogate then low-surrogate order inside a valid pair is not reversed.

~~~java
String original = "A\uD83D\uDE00B";
String reversed = new StringBuilder(original).reverse().toString();

System.out.println(reversed); // B😀A
~~~

The original string consists of:

~~~text
A | high-surrogate + low-surrogate | B
~~~

After reversing, the order of the text elements is:

~~~text
B | high-surrogate + low-surrogate | A
~~~

The result still contains the exact code point U+1F600. If only individual chars were reversed, the surrogate pair would be split and the supplementary character would no longer be represented properly.

## 6. Length and code point count after reverse

Reversing a string does not add or remove code units. Because valid surrogate pairs remain intact within each pair, for well-formed UTF-16 input, the number of code points also does not change.

~~~java
String text = "A\uD83D\uDE00B";
String reversed = new StringBuilder(text).reverse().toString();

System.out.println(text.length()); // 4
System.out.println(reversed.length()); // 4

System.out.println(text.codePointCount(0, text.length())); // 3
System.out.println(reversed.codePointCount(0, reversed.length())); // 3
~~~

The two numbers measure different units:

- length: number of UTF-16 code units.
- codePointCount: number of Unicode code points in the specified slice.

Do not use length to conclude how many Unicode characters exist if the string may contain code points outside the BMP.

## 7. Iterating by code point instead of iterating by char

If an algorithm needs to process each code point, use `codePointAt(int)` and `Character.charCount(int)` rather than assuming every char is one character.

~~~java
String text = "A\uD83D\uDE00B";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);
    System.out.printf("U+%X%n", codePoint);
    offset += Character.charCount(codePoint);
}
~~~

For BMP characters, `Character.charCount(codePoint)` returns 1. For supplementary code points, it returns 2.

Code point APIs prevent splitting surrogate pairs while iterating. However, they still operate at the code point level and are not yet aware of a grapheme cluster that may consist of multiple code points.

## 8. Manually reversing by code point when an explicit algorithm is needed

For well-formed UTF-16 strings, `StringBuilder.reverse()` already preserves surrogate pairs and reverses code point order. Therefore, there is no need to write a custom function for ordinary code-point reversal needs.

If an algorithm needs to store or transform the list of code points before building the string, each step can be made explicit:

~~~java
static String reverseCodePoints(String text) {
    int count = text.codePointCount(0, text.length());
    int[] codePoints = new int[count];

    int offset = 0;
    for (int i = 0; i < count; i++) {
        int codePoint = text.codePointAt(offset);
        codePoints[i] = codePoint;
        offset += Character.charCount(codePoint);
    }

    StringBuilder result = new StringBuilder(text.length());
    for (int i = codePoints.length - 1; i >= 0; i--) {
        result.appendCodePoint(codePoints[i]);
    }
    return result.toString();
}
~~~

`appendCodePoint(int)` appends a code point to the builder, automatically producing one char or a surrogate pair depending on the value. This example reverses code points; it does not preserve grapheme clusters consisting of multiple code points.

## 9. A code point is not synonymous with a displayed character

A character the user sees can be formed by multiple code points. For example, the letter e with an acute accent can be represented by:

- U+00E9: a single precomposed code point.
- U+0065 followed by U+0301: the letter e and a combining acute accent.

The two representations may look identical, but their code point structures differ.

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.codePointCount(0, composed.length())); // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
~~~

If reversed by code point, the decomposed string turns into the combining mark preceding the letter e. The result may render differently or the accent no longer attaches to the letter as desired.

`StringBuilder.reverse()` preserves surrogate pairs, but does not preserve the relationship between a base character and a combining mark.

## 10. A grapheme cluster is the unit users usually perceive

A grapheme cluster is a sequence of code points treated as a single character unit in text operations. A cluster may consist of:

- Base character plus combining mark.
- Emoji plus variation selector.
- Emoji plus skin-tone modifier.
- Multiple emoji joined by zero-width joiner (ZWJ).
- Regional indicator pair used to represent a flag.

Therefore, a string may have more code points than grapheme clusters. Reversing by code point can alter or break a cluster.

If the product requirement is "reverse the user-visible characters", you must clearly define the character boundary and process by grapheme cluster, rather than simply using reverse().

## 11. Combining marks can be separated from the base character

Example of the decomposed string `e + U+0301`:

~~~java
String text = "e\u0301";
String reversed = new StringBuilder(text).reverse().toString();

System.out.println(text.codePointCount(0, text.length())); // 2
System.out.println(reversed.codePointAt(0)); // U+0301
~~~

After reverse, the combining mark precedes the base character. This is not a surrogate-pair preservation bug; both code points are in the BMP and do not form a surrogate pair.

If reversing by grapheme cluster is needed, `e\u0301` must be treated as a single element and that cluster's position must be reversed relative to other clusters.

## 12. Emoji modifiers and variation selectors also form clusters

Emoji can be accompanied by modifiers or variation selectors. For example, a thumbs-up symbol with a skin-tone modifier is represented by two supplementary code points:

~~~java
String thumbsUpWithTone = "\uD83D\uDC4D\uD83C\uDFFD";
String reversed = new StringBuilder(thumbsUpWithTone).reverse().toString();
~~~

StringBuilder keeps each valid surrogate pair intact, but reverses the order of the two code points. The modifier can end up placed before the base emoji, causing the result to no longer represent the original cluster.

Variation selectors also serve to select how the preceding character is rendered. Reversing individual code points can separate the selector from the base character.

Do not interpret "surrogate-safe" as "emoji-safe". Those are two different levels of guarantee.

## 13. ZWJ emoji sequences and flags

A family emoji can consist of multiple emoji code points joined by U+200D (zero-width joiner). When reversed by code point, the order of components and ZWJ changes, so the string may no longer render as the same emoji.

National flags are typically represented by a pair of regional indicators. Reversing the order of the two indicators can produce a different flag or a string that does not render as intended.

Illustrative structure example:

~~~text
Emoji ZWJ:  emoji-A + ZWJ + emoji-B
Cờ:         regional-indicator-A + regional-indicator-B
~~~

`StringBuilder.reverse()` does not understand ZWJ semantics or regional indicator pairing rules. It only keeps valid surrogate pairs intact and reverses the order of the corresponding code point units.

## 14. BreakIterator for iterating character boundaries

Java provides `BreakIterator` in `java.text` to find text boundaries. A character instance can be used to extract segments by character boundary:

~~~java
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;

static List<String> splitAtCharacterBoundaries(String text) {
    BreakIterator iterator = BreakIterator.getCharacterInstance();
    iterator.setText(text);

    List<String> parts = new ArrayList<String>();
    int start = iterator.first();

    for (int end = iterator.next();
         end != BreakIterator.DONE;
         start = end, end = iterator.next()) {
        parts.add(text.substring(start, end));
    }

    return parts;
}
~~~

Once you have the list of segments, you can reverse the segment order and join them back. This approach targets character boundaries according to the Unicode data and locale supported by BreakIterator.

However, segmentation behavior depends on the JDK version and Unicode data used by the runtime. If product requirements include full support for the latest extended grapheme clusters, especially with ZWJ emoji, test on the target JDK or use a library with full Unicode grapheme segmentation support such as ICU4J.

## 15. Reversing by segments provided by BreakIterator

Example joining segments in reverse order:

~~~java
static String reverseCharacterSegments(String text) {
    List<String> parts = splitAtCharacterBoundaries(text);
    StringBuilder result = new StringBuilder(text.length());

    for (int i = parts.size() - 1; i >= 0; i--) {
        result.append(parts.get(i));
    }

    return result.toString();
}
~~~

This example illustrates reversing the segments identified by BreakIterator. The function name intentionally uses "character segments" so as not to promise that every JDK handles every extended grapheme cluster under the latest Unicode perfectly.

With user content, test combining marks, variation selectors, skin-tone modifiers, flags, ZWJ families, and accented languages. If exact semantics are extended grapheme clusters, choose an implementation and Unicode version matching the requirement.

## 16. Normalization does not replace grapheme segmentation

Unicode normalization can represent certain equivalent sequences in composed or decomposed form. It is useful when comparing or normalizing text data according to application rules.

However, normalization does not turn every grapheme cluster into a single code point and does not replace finding cluster boundaries. ZWJ emoji, modifiers, and many other combinations can still contain multiple code points after normalization.

You should not normalize first and assume `StringBuilder.reverse()` will properly reverse all displayed characters. The two tasks solve two different problems:

- Normalization standardizes how certain equivalent sequences are represented.
- Grapheme segmentation determines the text units that must remain intact during manipulation.

## 17. Handling unpaired surrogates and invalid UTF-16 data

Java String can contain unpaired high surrogates or low surrogates. Such strings can appear when input data is truncated mid-pair, decoded improperly, or constructed from arbitrary code units.

`StringBuilder.reverse()` is not a UTF-16 validator and not a tool for repairing bad data. The contract for preserving surrogate pairs applies to valid pairs; do not rely on reverse to normalize or recover malformed strings.

If the data contract requires well-formed UTF-16, you can iterate over code units and verify each high surrogate is followed by a low surrogate, and that no low surrogate stands alone:

~~~java
static boolean isWellFormedUtf16(String text) {
    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++;
        } else if (Character.isLowSurrogate(current)) {
            return false;
        }
    }
    return true;
}
~~~

Only add this validation when the system has an explicit requirement for well-formed UTF-16. Some processing layers may need to preserve the input code units as-is for diagnostics rather than arbitrarily replacing them.

## 18. Do not use charAt to reverse individual Unicode units

The following manual reversal approach is unsafe for code points outside the BMP:

~~~java
static String reverseCharsIncorrectly(String text) {
    StringBuilder result = new StringBuilder(text.length());
    for (int i = text.length() - 1; i >= 0; i--) {
        result.append(text.charAt(i));
    }
    return result.toString();
}
~~~

The loop reverses individual UTF-16 code units. If it encounters a surrogate pair, the low surrogate will precede the high surrogate. The result can contain out-of-order pairs.

If the goal is to reverse code points, use `new StringBuilder(text).reverse()` for well-formed UTF-16 strings or implement an explicit code point algorithm. If the goal is to reverse grapheme clusters, use appropriate character-boundary segmentation.

## 19. reverse() mutates the builder, not thread-safe

StringBuilder is mutable and does not synchronize internally for concurrent access. If multiple threads concurrently read or modify one builder, the application must protect it through exclusive ownership or synchronization.

~~~java
StringBuilder shared = new StringBuilder("A\uD83D\uDE00B");

// Không để một thread reverse trong khi thread khác đọc/sửa cùng builder.
synchronized (shared) {
    shared.reverse();
}
~~~

In typical designs, it is better not to share a mutable builder across threads. Create a local builder for each operation, then convert the result to an immutable String when sharing is needed.

If you need to preserve the original, create a new builder from the String. Do not keep aliases to the same builder and assume reverse only affects the reference variable being invoked.

## 20. Testing reverse at the right Unicode level

A good test suite should include many kinds of data:

| Data | What to verify |
| --- | --- |
| ASCII | Simple character order |
| Accented BMP | Single code points |
| Supplementary code point | Surrogate pair maintains high-low order |
| Combining sequence | Base and combining mark may separate if reversing code points |
| Emoji modifier | Modifier may separate from base emoji |
| Variation selector | Selector may detach from preceding character |
| ZWJ sequence | Multi-emoji sequence is not preserved as a cluster |
| Regional indicator pair | Code point order can change flag meaning |
| Unpaired surrogate | Validation must detect if data requires well-formed UTF-16 |

You can verify code point count and surrogate validity before/after reverse. For display requirements, additional testing with actual fonts, renderers, and JDKs is needed because rendering also depends on the environment.

## 21. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking char is a complete Unicode character | Splits code points outside the BMP | Use codePointAt and Character.charCount |
| Reversing char by char with charAt | Reverses surrogate pairs | Use StringBuilder.reverse or a code point algorithm |
| Thinking reverse preserves all visible characters | Combining mark/emoji clusters can be split | Distinguish code points from grapheme clusters |
| Thinking surrogate-safe means emoji-safe | ZWJ/modifier/flag can change meaning | Use appropriate grapheme segmentation |
| Using length as character count | Counts code units instead of code points/clusters | Use codePointCount or a grapheme iterator |
| Using codePointCount to count displayed characters | A cluster can consist of multiple code points | Use character boundary segmentation |
| Thinking normalization solves reverse | Normalization does not replace segmentation | Separate normalization and grapheme handling |
| Using reverse to fix malformed UTF-16 | Invalid data goes unvalidated | Validate well-formed UTF-16 at the input boundary |
| Sharing StringBuilder across multiple threads | Races when reversing and reading/writing concurrently | Local builder or external synchronization |
| Assuming BreakIterator handles all new emoji | Results depend on JDK/Unicode data | Test on runtime or use ICU4J as appropriate |

## 22. Practice exercises

**Exercise 1 — Counting code units and code points.** Create a string containing ASCII, an accented BMP character, and an emoji outside the BMP. Print length and codePointCount, and explain the difference.

**Exercise 2 — Observing a surrogate pair.** Use the string `A\uD83D\uDE00B`, call reverse, and print the code units in hex. Verify that the high surrogate still precedes the low surrogate in the pair.

**Exercise 3 — Comparing the wrong reversal method.** Write a function reversing char by char using charAt and compare it with StringBuilder.reverse. Explain why the first function breaks surrogate pairs.

**Exercise 4 — Reversing code points.** Implement reverseCodePoints using codePointAt, charCount, and appendCodePoint. Compare with StringBuilder.reverse on well-formed UTF-16 data.

**Exercise 5 — Combining mark.** Create the string `e\u0301`, reverse it with StringBuilder, and observe the first code point of the result. Explain why surrogate pairs are irrelevant in this case.

**Exercise 6 — Emoji sequences.** Try emoji with skin-tone modifiers, variation selectors, ZWJ families, and flags. Note how reversing by code point alters the cluster.

**Exercise 7 — BreakIterator.** Split a string along character boundaries, reverse the segment list, and join them back. Test on the target JDK with combining marks and ZWJ emoji; explicitly note limitations if segmentation does not handle extended grapheme clusters.

**Exercise 8 — Validating UTF-16.** Write a well-formed UTF-16 check for high/low surrogates. Test strings with an unpaired high surrogate and an unpaired low surrogate; decide a policy to reject or preserve according to the input contract.

## 23. Remember

- StringBuilder stores strings as UTF-16 code units; char is not always equivalent to one Unicode code point.
- Supplementary code points are represented by a high surrogate preceding a low surrogate.
- StringBuilder.reverse() reverses content order while preserving the order inside valid surrogate pairs.
- length() counts code units; codePointCount() counts code points; the two numbers can differ.
- codePointAt(), Character.charCount(), and appendCodePoint() support processing at the code point level.
- A code point is still not synonymous with a grapheme cluster; combining marks, variation selectors, emoji modifiers, ZWJ, and regional indicators can form one displayed character from multiple code points.
- reverse() does not preserve all grapheme clusters and is not a user-perceived text reversal operation.
- BreakIterator can assist in finding character boundaries; test against JDK/Unicode data, or use ICU4J when full extended grapheme cluster support is needed.
- Normalization does not replace grapheme segmentation; reverse also does not validate or fix malformed UTF-16.
- StringBuilder is mutable and not thread-safe; use separate builders or synchronize if shared.
