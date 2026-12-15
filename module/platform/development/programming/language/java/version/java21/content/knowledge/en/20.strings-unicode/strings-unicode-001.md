# String.indexOf with beginIndex and endIndex Range

Java 21 adds two overloads of `String.indexOf` that allow restricting the search region directly: `indexOf(int ch, int beginIndex, int endIndex)` and `indexOf(String str, int beginIndex, int endIndex)`. Both search within the range starting at `beginIndex` and stopping before `endIndex`, that is, the half-open interval `[beginIndex, endIndex)`.

These overloads are useful when parsing a subregion of a string without creating an intermediate substring. Keep in mind that `String` indices are counted in UTF-16 code units, even when searching for a Unicode code point outside the Basic Multilingual Plane.

## 1. Two new overloads in Java 21

Java 21 provides two signatures:

~~~java
public int indexOf(int ch, int beginIndex, int endIndex)

public int indexOf(String str, int beginIndex, int endIndex)
~~~

- The overload taking `int ch` searches for a character/code point.
- The overload taking `String str` searches for a substring.
- `beginIndex` is the starting position included in the search region.
- `endIndex` is the stopping position, excluded from the search region.

Both methods return the index of the first occurrence if found; if there is no match within the selected region, they return `-1`.

These methods are official APIs as of Java 21, not a preview feature.

## 2. Understanding the search range [beginIndex, endIndex)

The search range uses the half-open convention:

- Inclusive of `beginIndex`.
- Exclusive of `endIndex`.
- The length of the search region is `endIndex - beginIndex`.

Example:

~~~java
String text = "one|two|three";

int separator = text.indexOf('|', 4, 13);
int word = text.indexOf("two", 4, 7);
int outside = text.indexOf("two", 5, 7);

System.out.println(separator); // 7
System.out.println(word);      // 4
System.out.println(outside);   // -1
~~~

The string has the following positions:

~~~text
index:  0 1 2 3 4 5 6 7 8 9 10 11 12
text:   o n e | t w o | t h  r  e  e
                    ^
                    index 7
~~~

The call `indexOf('|', 4, 13)` inspects only indices from 4 to 12, so it finds `|` at 7. The call `indexOf("two", 4, 7)` finds it starting at index 4. When starting at 5, the range `[5, 7)` does not contain the entire string `"two"`, so the result is `-1`.

For the substring overload, the entire target string must lie within the specified region. A partial match starting inside the region but extending past `endIndex` is not considered a valid match.

## 3. Searching for a character or Unicode code point

The overload taking `int ch` allows passing a Unicode code point. The comparison rule depends on the value of `ch`:

- If `ch` is in the range `U+0000` to `U+FFFF`, the method compares against `charAt(k)`.
- If `ch` is greater than `U+FFFF`, the method compares against `codePointAt(k)`.

Example searching for an ASCII character:

~~~java
String text = "name=Lan;role=admin";

int equals = text.indexOf('=', 0, text.length());
int semicolon = text.indexOf(';', 5, text.length());

System.out.println(equals);    // 4
System.out.println(semicolon); // 8
~~~

Example searching for a code point outside the BMP:

~~~java
String text = "A😀B";

int emoji = text.indexOf(0x1F600, 0, text.length());

System.out.println(emoji); // 1
System.out.println(text.length()); // 4
~~~

The result is `1` because the emoji starts at UTF-16 code unit position 1. This emoji is represented by a surrogate pair, occupying two `char`s at indices 1 and 2; the character `B` is at index 3. Therefore `length()` returns 4, even though the string has three Unicode code points.

A key point to remember: the overload taking `int ch` interprets `ch` as a code point when its value is greater than `U+FFFF`, but the returned index is still a UTF-16 code unit index. It is neither the ordinal index of the code point in the string nor the index of a user-perceived grapheme cluster.

For code points outside the BMP, `codePointAt(k)` reads the surrogate pair starting at `k`. If the search region must contain that complete code point, choose `beginIndex` and `endIndex` so that the region does not split between the two code units of the surrogate pair.

## 4. Searching for a substring within a bounded region

The overload taking `String str` searches for the first occurrence of `str` within the specified region. The API contract specifies that the result is equivalent to:

~~~java
int result = text.substring(beginIndex, endIndex).indexOf(str);
if (result >= 0) {
    result += beginIndex;
}
~~~

However, `indexOf(String, int, int)` itself does not allocate an intermediate `substring` object. This is a useful benefit when searching within a region of a large string.

Example parsing a log line:

~~~java
String line = "2026-11-16 INFO user=42 action=login";

int fieldsStart = line.indexOf("user=", 16, line.length());
int actionStart = line.indexOf("action=", 16, line.length());

System.out.println(fieldsStart); // 16
System.out.println(actionStart); // 24
~~~

You can use a bounded region to find a delimiter after a specific field:

~~~java
String record = "id=42;role=admin;active=true";

int roleStart = record.indexOf("role=", 0, record.length());
int roleEnd = record.indexOf(';', roleStart, record.length());

String role = record.substring(
    roleStart + "role=".length(),
    roleEnd
);

System.out.println(role); // admin
~~~

In this example, `indexOf` locates the start and end positions of the `role` field. `substring` is only used afterward to extract the needed value.

## 5. Validating beginIndex and endIndex

Both range-bounded overloads validate index bounds. The method throws `StringIndexOutOfBoundsException` if:

- `beginIndex < 0`.
- `endIndex > text.length()`.
- `beginIndex > endIndex`.

Example:

~~~java
String text = "Java 21";

// Negative beginIndex: throws StringIndexOutOfBoundsException
text.indexOf('J', -1, 4);

// endIndex exceeds length(): throws StringIndexOutOfBoundsException
text.indexOf("21", 5, 20);

// beginIndex greater than endIndex: throws StringIndexOutOfBoundsException
text.indexOf('a', 5, 2);
~~~

Valid boundary cases:

~~~java
String text = "Java";

System.out.println(text.indexOf('J', 0, 0));  // -1
System.out.println(text.indexOf('J', 0, 1));  // 0
System.out.println(text.indexOf("Java", 0, 4)); // 0
System.out.println(text.indexOf("Java", 0, 3)); // -1
System.out.println(text.indexOf("", 2, 2)); // 2
~~~

When `beginIndex == endIndex`, the search region is empty. No character can be found, so the `int ch` overload returns `-1`. For an empty search string, the result is `beginIndex` itself, following the empty-string search rule of `String.indexOf`.

Note: the older overloads taking `fromIndex` have different rules. They do not throw an exception solely because `fromIndex` is negative or greater than the string length; the overloads with both `beginIndex` and `endIndex` validate the search region more strictly.

## 6. Comparison with older indexOf overloads

| Call | Search scope | Out-of-range index handling |
|---|---|---|
| indexOf(ch) | Entire string | No input index |
| indexOf(ch, fromIndex) | From `fromIndex` to end of string | Negative `fromIndex` is treated as 0; greater than length returns -1 |
| indexOf(ch, beginIndex, endIndex) | Range `[beginIndex, endIndex)` | Throws `StringIndexOutOfBoundsException` if the range is invalid |
| indexOf(str) | Entire string | No input index |
| indexOf(str, fromIndex) | Search substring from starting position | Negative `fromIndex` starts from 0; greater than length starts from length (a non-empty needle will not match) |
| indexOf(str, beginIndex, endIndex) | Substring must lie completely within the selected range | Throws `StringIndexOutOfBoundsException` if the range is invalid |

Before Java 21, to bound both ends, you could create a substring and then search inside it:

~~~java
String text = "one|two|three";

int localIndex = text.substring(4, 7).indexOf("two");
int absoluteIndex = localIndex >= 0 ? localIndex + 4 : -1;
~~~

As of Java 21, you can write it directly:

~~~java
int absoluteIndex = text.indexOf("two", 4, 7);
~~~

The new call is shorter, keeps indices relative to the original string, and avoids creating an intermediate substring. When processing large strings or searching across many regions, this helps avoid unnecessary intermediate objects/copies.

## 7. String indices are UTF-16, not display character positions

Java `String` stores text in UTF-16. Index-based APIs such as `length()`, `charAt()`, `substring()`, and `indexOf()` express positions in UTF-16 code units.

This leads to three concepts that should be distinguished:

- **UTF-16 code unit:** a 16-bit `char` value; `String` index APIs use this unit.
- **Unicode code point:** a Unicode code value; a code point can occupy one or two UTF-16 code units.
- **Grapheme cluster:** the character unit a reader typically perceives, which may consist of multiple code points, such as a base letter combined with a diacritical mark.

`indexOf(int ch, beginIndex, endIndex)` can find code points outside the BMP, but the returned index is still a UTF-16 position. `indexOf(String str, beginIndex, endIndex)` searches for a substring matching the exact represented UTF-16 sequence; it does not perform natural-language matching, does not automatically normalize Unicode, and does not group grapheme clusters.

For example, the letter `é` can be represented by a precomposed code point (`U+00E9`) or by `e` combined with an acute accent (`U+0065 U+0301`). These two strings look identical but have different code point sequences; `indexOf` does not automatically treat them as equal. If business requirements need canonical equivalence matching, normalize both the source string and search string with `java.text.Normalizer` before searching, while noting that post-normalization indices may no longer map directly to the original string.

## 8. Practical example: finding a delimiter within a region

Suppose a string contains multiple parts separated by `|`, and you only want to find the delimiter inside a single field:

~~~java
String data = "header|name=Lan|role=admin|footer";

int nameStart = data.indexOf("name=", 0, data.length());
int roleStart = data.indexOf("role=", nameStart, data.length());

int endOfName = data.indexOf('|', nameStart, roleStart);
int endOfRole = data.indexOf('|', roleStart, data.length());

String name = data.substring(
    nameStart + "name=".length(),
    endOfName
);

String role = data.substring(
    roleStart + "role=".length(),
    endOfRole
);

System.out.println(name); // Lan
System.out.println(role); // admin
~~~

Each delimiter search restricts its start and end region appropriately. In production code, you must check for `-1` before using the returned index to compute extraction positions; the example above assumes well-formed input data.

## 9. Choosing the right overload

- Use `indexOf(ch)` when searching across the entire string.
- Use `indexOf(ch, fromIndex)` when you only need to bound the start point and accept the `fromIndex` handling rules of the older overload.
- Use `indexOf(ch, beginIndex, endIndex)` when searching for a code point within a region where both start and end bounds are validated.
- Use `indexOf(str, beginIndex, endIndex)` when searching for a substring that must lie completely within the specified region.
- Use `substring` when you genuinely need to create/return part of a string; do not create a substring just to search.
- When handling Unicode outside the BMP, remember that `int ch` can be a code point, but all input/output indices remain UTF-16 code units.
- If you need case-insensitive, locale-sensitive, or canonical-equivalence matching, apply appropriate normalization/matching rules before or during the search process; `indexOf` performs exact sequence matching.

## Official references

- [Java SE 21 API — String.indexOf(int, int, int)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#indexOf(int,int,int))
- [Java SE 21 API — String.indexOf(String, int, int)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html#indexOf(java.lang.String,int,int))
- [Java SE 21 API — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)
- [Java SE 21 API — java.text.Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html)
