# String.codePointAt and String.codePointBefore

## 1. Context and objectives

In Java, String stores content as UTF-16 code units. A char is only 16 bits, so a Unicode code point outside the Basic Multilingual Plane (BMP) is represented by two chars forming a surrogate pair. If only charAt() is called, the program may read the high surrogate or low surrogate separately instead of retrieving the complete code point.

Java 5 added two methods String.codePointAt(int) and String.codePointBefore(int) to read the code point at a UTF-16 position or immediately before that position. Both return int, because a code point can exceed the limit of char.

These two methods remain foundational APIs in modern Java. They help iterate strings by code point, inspect supplementary characters, read strings backward, and avoid treating a surrogate pair as two separate characters. However, they do not merge combining marks or emoji sequences into one displayed character; their scope is a single code point.

After this lesson, you will be able to:

- Distinguish charAt from codePointAt and codePointBefore.
- Understand that the index of both methods is a UTF-16 index, not a code point ordinal.
- Determine when the methods combine a surrogate pair and when they return a single char value.
- Iterate a string by code point in both directions.
- Correctly handle start/end boundaries and strings with unpaired surrogates.
- Recognize that code points differ from grapheme clusters.

## 2. The two methods and reading directions

Signatures:

~~~java
int codePointAt(int index);
int codePointBefore(int index);
~~~

| Method | Position read | Surrogate rule |
| --- | --- | --- |
| codePointAt(index) | Code point starting at UTF-16 index index. | If the char at index is a high surrogate and the next char is a low surrogate, returns the supplementary code point combined from both chars. |
| codePointBefore(index) | Code point ending immediately before UTF-16 index index; index is an exclusive position. | If the char immediately before index is a low surrogate and the char preceding it is a high surrogate, returns the supplementary code point combined from both chars. |

Remember the two ways of positioning:

~~~text
UTF-16 index:       0       1          2       3
String:             A    [high]     [low]      B
                          \_________/
                         một code point

codePointAt(1)  -> đọc từ high surrogate tại index 1, ghép index 1 và 2
codePointBefore(3) -> đọc lùi từ index 3, ghép index 1 và 2
~~~

codePointAt uses the index of the starting character. codePointBefore uses the index immediately after the character to read. This is an important difference when writing forward and backward loops.

## 3. codePointAt: reading from a UTF-16 index

codePointAt(index) reads the char at index:

- If it is a high surrogate and immediately followed by a low surrogate, returns the corresponding supplementary code point.
- In other cases, returns the char value at index widened to int.

Example:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.length()); // 4 UTF-16 code units
System.out.println(text.codePointAt(0)); // 65: U+0041
System.out.println(Integer.toHexString(text.codePointAt(1))); // 1f600
System.out.println(text.codePointAt(3)); // 66: U+0042
~~~

The string consists of four UTF-16 code units yet three code points:

| UTF-16 index | Content | codePointAt(index) |
| ---: | --- | --- |
| 0 | A | U+0041 |
| 1 | High surrogate of emoji | U+1F600, combining index 1 and 2 |
| 2 | Low surrogate of emoji | Returns low surrogate value if called directly at this index |
| 3 | B | U+0042 |

If index points directly to a low surrogate, codePointAt does not look backward to find a high surrogate. The method reads starting at the given index; it only combines forward when that position is a validly paired high surrogate.

Therefore, when iterating from the beginning of a string, increment the index by Character.charCount(codePoint) to skip both code units of a supplementary code point. Do not simply increment the index by one after each read.

## 4. codePointBefore: reading backward from a UTF-16 index

codePointBefore(index) reads the code point ending immediately before index:

- Inspects the char at index - 1.
- If that char is a low surrogate and the char before it is a high surrogate, returns the supplementary code point combined from the pair.
- Otherwise, returns the char value at index - 1 as an int.

Example:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.codePointBefore(1)); // U+0041
System.out.println(Integer.toHexString(text.codePointBefore(3))); // 1f600
System.out.println(text.codePointBefore(4)); // U+0042
~~~

At index 3, the character immediately before index is the low surrogate at position 2; the method inspects position 1 and recognizes the high surrogate, then combines them into U+1F600.

If codePointBefore(2) is called, the character immediately before index is the high surrogate at position 1. The method does not look forward to find a low surrogate, so it returns the lone high surrogate value. To read the complete pair when moving backward, place index immediately after the low surrogate, which is 3 in the example.

## 5. How does charAt differ from codePointAt?

charAt(index) always returns a 16-bit char. codePointAt(index) returns int and can combine high/low surrogates into one supplementary code point.

~~~java
String emoji = new String(Character.toChars(0x1F600));

char firstUnit = emoji.charAt(0);
char secondUnit = emoji.charAt(1);
int codePoint = emoji.codePointAt(0);

System.out.println(Integer.toHexString(firstUnit));  // d83d
System.out.println(Integer.toHexString(secondUnit)); // de00
System.out.println(Integer.toHexString(codePoint));  // 1f600
~~~

The two individual chars are high surrogate U+D83D and low surrogate U+DE00. The complete code point is U+1F600. The int return type allows holding the full supplementary value.

Choose an API according to the goal:

| Need | API |
| --- | --- |
| Read a specific UTF-16 code unit | charAt(index) |
| Read code point starting at index | codePointAt(index) |
| Read code point immediately before index | codePointBefore(index) |
| Count code points in a UTF-16 range | codePointCount(begin, end) |
| Shift index by number of code points | offsetByCodePoints(index, offset) |
| Convert code point into one or two chars | Character.toChars(codePoint) |

## 6. Iterating forward using codePointAt

Standard loop pattern:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    System.out.println("U+" + Integer.toHexString(codePoint));
    index += Character.charCount(codePoint);
}
~~~

Character.charCount(codePoint) returns 1 if the code point is in the BMP and 2 if the code point is supplementary. Thus, the loop:

1. Reads the code point at the current index.
2. Processes the received int value.
3. Increments the index by the exact number of UTF-16 code units occupied by the code point.

If index++ is used instead of charCount, a supplementary character will be read as two separate values: first the high surrogate, next the low surrogate. Character counting or processing results will be wrong.

### 6.1. Iterating backward using codePointBefore

Backward loop pattern:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = text.length(); index > 0;) {
    int codePoint = text.codePointBefore(index);
    System.out.println("U+" + Integer.toHexString(codePoint));
    index -= Character.charCount(codePoint);
}
~~~

Index starts at length(), i.e., immediately after the last code unit. Each iteration:

1. Reads the code point ending before index.
2. Processes the code point.
3. Steps index back by charCount(codePoint).

Do not use index-- when wanting to iterate code points; that operation can stop in the middle of a surrogate pair.

## 7. Handling unpaired surrogates

A Java String can contain a high surrogate or low surrogate without a valid pair. This can occur when data is manually constructed, sliced at the wrong position, or received from an unvalidated source.

codePointAt and codePointBefore do not automatically validate the entire string. If at the read position there is no valid surrogate pair in the corresponding direction, they return the lone char value as an int.

Example of a lone high surrogate:

~~~java
String malformed = String.valueOf((char) 0xD83D);

int value = malformed.codePointAt(0);
System.out.println(Integer.toHexString(value)); // d83d
System.out.println(Character.isHighSurrogate((char) value)); // true
~~~

The returned value still lies in the surrogate range. It is not a valid Unicode scalar value to represent an independent character in well-formed Unicode text.

If data needs validation, check surrogate pairs:

~~~java
public static boolean hasWellFormedSurrogates(String text) {
    for (int i = 0; i < text.length(); i++) {
        char ch = text.charAt(i);

        if (Character.isHighSurrogate(ch)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++;
        } else if (Character.isLowSurrogate(ch)) {
            return false;
        }
    }
    return true;
}
~~~

This check iterates code units because it needs to verify surrogate structure. A high surrogate must have a low surrogate immediately after it; a low surrogate must not appear alone or precede a high surrogate.

## 8. Valid boundaries and exceptions

The two methods have different index conditions:

| Method | Valid index | Reason |
| --- | --- | --- |
| codePointAt(index) | 0 <= index < length() | There must be at least one code unit at index. |
| codePointBefore(index) | 1 <= index <= length() | There must be at least one code unit before index. |

Boundary cases:

~~~java
String text = "Java";

text.codePointAt(0);      // Hợp lệ: J
text.codePointAt(3);      // Hợp lệ: a
text.codePointAt(4);      // StringIndexOutOfBoundsException

text.codePointBefore(4); // Hợp lệ: a
text.codePointBefore(1); // Hợp lệ: J
text.codePointBefore(0); // StringIndexOutOfBoundsException
~~~

For an empty string, there is no valid index for codePointAt or codePointBefore. Check length or loop bounds before calling.

In code handling untrusted input, do not catch exceptions to substitute for index checking on each iteration. Designing the proper loop condition is clearer and less costly.

## 9. Code points are not grapheme clusters

codePointAt and codePointBefore process one code point at a position. They do not treat a multi-code-point sequence as a single displayed character.

Example letter e with combining acute accent:

~~~java
String text = "e\u0301";

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 2 code points
System.out.println(Integer.toHexString(text.codePointAt(0))); // 65
System.out.println(Integer.toHexString(text.codePointAt(1))); // 301
~~~

Users usually see one accented letter e, yet the string contains two code points: U+0065 and U+0301. codePointAt(0) returns letter e; codePointAt(1) returns the combining mark.

An emoji can have a variation selector, skin-tone modifier, or ZERO WIDTH JOINER to combine multiple code points into one grapheme cluster. Therefore:

- Use codePointAt/codePointBefore when needing to process code points.
- Use codePointCount when required to count code points.
- Use BreakIterator or a library supporting Unicode grapheme segmentation when needing to operate by user-visible characters.

Do not use these two methods to slice display names by number of grapheme clusters.

## 10. Example: reading code points and classifying

The following example iterates a string, prints code points, and identifies supplementary characters:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int cp = text.codePointAt(index);

    System.out.println(
            "U+" + Integer.toHexString(cp)
            + ", supplementary=" + (cp > 0xFFFF));

    index += Character.charCount(cp);
}
~~~

In practical processing, Character methods accepting int can be used to classify code points instead of casting to char. For example Character.isLetter(int), Character.isDigit(int), and Character.getType(int) work with supplementary code points.

Do not cast a supplementary code point to char to call an API that only accepts char; the cast loses essential information. Prefer the overload accepting int when available.

## 11. Common mistakes

| False assumption | Reality |
| --- | --- |
| index is the ordinal of the code point. | String's index is a UTF-16 code unit index. |
| codePointAt always reads two chars. | It reads two chars only when index points to a high surrogate with a low surrogate immediately after; otherwise it returns one char. |
| codePointBefore takes the index of the character to read. | index is the exclusive position immediately after the code point to read. |
| Calling codePointAt at a low surrogate will look backward for a preceding high surrogate. | No; the method reads forward from the given index. |
| Calling codePointBefore at a high surrogate will look forward for a following low surrogate. | No; the method reads backward from index and only combines a low surrogate with a preceding high surrogate. |
| Return type char is enough for every code point. | Supplementary code points require int. |
| Both methods validate the entire UTF-16 string. | Lone surrogates are still returned as char values if they do not form a pair in the reading direction. |
| One code point is always one displayed character. | Combining sequences and emoji sequences can consist of multiple code points. |
| Iterating code points can always use index++. | Must increment/step back by Character.charCount(codePoint). |
| Checking codePointAt alone is enough for untrusted Unicode data. | Must validate surrogate pairs and data rules at the appropriate layer. |

## 12. Self-check exercises

**Question 1.** What does codePointAt(1) return if index 1 points to a high surrogate and index 2 is a low surrogate?

**Answer:** Returns the supplementary code point combined from the two UTF-16 code units.

**Question 2.** Which position does codePointBefore(3) read?

**Answer:** Reads the code point ending immediately before UTF-16 index 3; index 3 is not part of what is read.

**Question 3.** Why can codePointAt(2) return a lone low surrogate in the emoji example at indexes 1 and 2?

**Answer:** Because the method starts at index 2 and does not look backward to find a high surrogate.

**Question 4.** Why must a code point loop increment by Character.charCount(cp)?

**Answer:** Because a code point occupies one or two UTF-16 code units; incrementing by one unit can re-read half of a surrogate pair.

**Question 5.** Is codePointBefore(0) valid?

**Answer:** No. There must be at least one code unit before index; valid indexes start at 1.

**Question 6.** Does codePointAt automatically fix a high surrogate without a low surrogate?

**Answer:** No. It returns the single char value as an int; to validate, check surrogate structure.

**Question 7.** How many code points does the string e plus combining acute accent have?

**Answer:** Two code points, even though it usually displays as one grapheme cluster.

## Key takeaways

String.codePointAt(index) reads the code point starting at the UTF-16 index; String.codePointBefore(index) reads the code point ending immediately before index. Both return int and only combine surrogate pairs in their respective reading directions: codePointAt combines high then low, codePointBefore combines low then high when reading backward. Index is not the code point ordinal. When iterating forward or backward, increment/step back by Character.charCount(cp). Lone surrogates are not automatically fixed or validated; code points are also not synonymous with grapheme clusters.

### References

- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): contracts of codePointAt, codePointBefore, codePointCount, and offsetByCodePoints.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): code point, surrogate pair, charCount, and code point classification.
- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): appendCodePoint to append code points to mutable strings.
- [Unicode Standard](https://www.unicode.org/versions/latest/): Unicode code space and Unicode scalar values.
