# charAt, setCharAt, substring, and subSequence

## 1. Four operations on mutable strings

`StringBuilder` is a mutable character sequence introduced in Java 5. It is appropriate when a program needs to build or edit content multiple times without creating a new `String` object after every concatenation operation.

The four methods in this lesson address two groups of needs:

- `charAt(int index)` reads one `char` unit at the given position.
- `setCharAt(int index, char ch)` replaces the `char` unit at that position.
- `substring(int start, int end)` creates a `String` from a character slice.
- `subSequence(int start, int end)` retrieves a character slice according to the `CharSequence` contract.

A key point to master is that `StringBuilder` indices are counted in UTF-16 `char` units, not Unicode code points or user-visible characters. Therefore, index-based operations require understanding bounds, surrogate pairs, and whether a method mutates the builder or creates a separate result.

This lesson belongs to the **StringBuilder** chapter of module `JAVA_VERSION_JAVA5`. The content focuses on APIs still used in modern Java, while keeping examples compatible with Java 5: not using lambdas, the diamond operator, or try-with-resources syntax.

## 2. charAt(index): reading one char unit

`charAt(int index)` returns the UTF-16 `char` unit at position `index`.

Example:

```java
StringBuilder text = new StringBuilder("Java");

char first = text.charAt(0);
char last = text.charAt(text.length() - 1);

System.out.println(first); // J
System.out.println(last);  // a
```

Indices are zero-based:

| Position | Character | Value |
| ---: | --- | --- |
| 0 | J | `text.charAt(0)` |
| 1 | a | `text.charAt(1)` |
| 2 | v | `text.charAt(2)` |
| 3 | a | `text.charAt(3)` |

If the builder has length `n`, valid indices are from `0` to `n - 1`. For an empty builder, there is no valid index for `charAt`.

### 2.1. charAt does not return a complete Unicode code point

A `char` in Java is a UTF-16 code unit. Many common characters fit in a single unit, but code points outside the Basic Multilingual Plane are represented by a surrogate pair consisting of two `char`s.

Example of a rocket represented by a surrogate pair:

```java
StringBuilder text = new StringBuilder("\uD83D\uDE80");

System.out.println(text.length()); // 2
System.out.println(Integer.toHexString(text.charAt(0))); // d83d
System.out.println(Integer.toHexString(text.charAt(1))); // de80
System.out.println(Integer.toHexString(text.codePointAt(0))); // 1f680
```

`charAt(0)` only returns the high surrogate; `charAt(1)` returns the low surrogate. To read the code point at a position, use `codePointAt(index)` and advance by the number of UTF-16 units the code point occupies:

```java
int codePoint = text.codePointAt(0);
int nextIndex = text.offsetByCodePoints(0, 1);

System.out.println(
        new String(Character.toChars(codePoint))
);
System.out.println(nextIndex); // 2
```

`codePointAt` and `offsetByCodePoints` help process code points, but still do not equate to a complete displayed character. A grapheme may consist of multiple code points, such as a letter plus combining marks or an emoji joined with a zero-width joiner.

### 2.2. Checking indices before reading

If the index comes from external data, check first to provide a clear error:

```java
static char readAt(StringBuilder text, int index) {
    if (index < 0 || index >= text.length()) {
        throw new IndexOutOfBoundsException(
                "index=" + index + ", length=" + text.length()
        );
    }

    return text.charAt(index);
}
```

`charAt` itself also checks bounds and throws `StringIndexOutOfBoundsException` when the index is invalid. Checking at the business layer is useful when contextual error messages are needed; there is no need to repeat checks across every layer if input has already been clearly validated.

## 3. setCharAt(index, ch): replacing one char unit in place

`setCharAt(int index, char ch)` replaces the UTF-16 character at the given position. The method modifies the builder directly and does not return a new string.

Example:

```java
StringBuilder name = new StringBuilder("java");

name.setCharAt(0, 'J');
name.setCharAt(3, 'A');

System.out.println(name); // JavA
System.out.println(name.length()); // 4
```

After calling `setCharAt`:

- The content at index is changed.
- `length()` does not change.
- Positions after index do not shift.
- Other references to the same builder observe the modified content.

### 3.1. setCharAt does not insert or delete characters

Do not use `setCharAt` when the goal is to add or remove characters. The method only replaces an existing unit.

| Need | Appropriate method |
| --- | --- |
| Read character at position | `charAt(index)` |
| Replace an existing char unit | `setCharAt(index, ch)` |
| Insert content | `insert(offset, value)` |
| Delete one char unit | `deleteCharAt(index)` |
| Delete a slice | `delete(start, end)` |
| Replace a slice | `replace(start, end, value)` |

Example showing the distinction:

```java
StringBuilder text = new StringBuilder("cat");

text.setCharAt(1, 'u'); // cut
text.insert(3, "er");   // cuter
text.deleteCharAt(0);   // uter

System.out.println(text);
```

Insert and delete operations can change length and shift the indices of subsequent content. After a structural modification, do not reuse old indices if the positions of content have shifted.

### 3.2. setCharAt can break a surrogate pair

Because `setCharAt` replaces exactly one `char` unit, calling it in the middle of a surrogate pair can leave a UTF-16 string that is no longer validly paired.

Unsafe example:

```java
StringBuilder text = new StringBuilder("\uD83D\uDE80");

// Thay high surrogate, để lại low surrogate đứng riêng.
text.setCharAt(0, 'R');
```

If you want to replace an entire code point, determine the length of the old code point and replace the whole slice with `replace`:

```java
StringBuilder text = new StringBuilder("\uD83D\uDE80");

int index = 0;
int oldCodePoint = text.codePointAt(index);
int end = index + Character.charCount(oldCodePoint);

text.replace(
        index,
        end,
        new String(Character.toChars('R'))
);

System.out.println(text); // R
```

In this example, the old code point occupies two UTF-16 units; the replacement operation removes the entire surrogate pair and inserts the new character.

### 3.3. A code-point replacement function with boundary checks

You can encapsulate the code-point replacement operation to prevent callers from accidentally passing an index pointing to the low surrogate of a valid pair:

```java
static void replaceCodePointAt(
        StringBuilder text,
        int index,
        int replacementCodePoint) {

    if (text == null) {
        throw new NullPointerException("text");
    }

    if (!Character.isValidCodePoint(replacementCodePoint)
            || (replacementCodePoint >= 0xD800
                && replacementCodePoint <= 0xDFFF)) {
        throw new IllegalArgumentException("invalid Unicode scalar value");
    }

    if (index < 0 || index >= text.length()) {
        throw new IndexOutOfBoundsException("index=" + index);
    }

    if (index > 0
            && Character.isHighSurrogate(text.charAt(index - 1))
            && Character.isLowSurrogate(text.charAt(index))) {
        throw new IllegalArgumentException(
                "index points to the second unit of a surrogate pair"
        );
    }

    int oldCodePoint = text.codePointAt(index);
    int end = index + Character.charCount(oldCodePoint);

    text.replace(
            index,
            end,
            new String(Character.toChars(replacementCodePoint))
    );
}
```

The APIs `Character.isValidCodePoint`, `Character.charCount`, `Character.toChars`, and related code point operations have existed since Java 5. This function replaces one code point at its starting position; it does not resolve grapheme boundaries that the user sees.

## 4. substring(start, end): extracting a slice as String

`substring(int start, int end)` returns a `String` containing the characters from `start` up to before `end`.

The range convention is **closed at the start, open at the end**:

```text
StringBuilder:  J  a  v  a  5
Index:          0  1  2  3  4  5
                |-----------|
                start=1, end=4
                Kết quả: "ava"
```

With `start = 1` and `end = 4`, the result includes indices 1, 2, 3; it excludes index 4.

Example:

```java
StringBuilder text = new StringBuilder("Java 5");

String language = text.substring(0, 4);
String version = text.substring(5);

System.out.println(language); // Java
System.out.println(version);  // 5
```

Commonly used overloads:

| Method | Range |
| --- | --- |
| `substring(start)` | From start to the end of the builder |
| `substring(start, end)` | From start to before end |

### 4.1. Range validity conditions

For a builder with length `n`, a valid range must satisfy:

- `start >= 0`.
- `end <= n`.
- `start <= end`.

Therefore:

| Call | Result |
| --- | --- |
| `substring(0, length())` | Entire content |
| `substring(length(), length())` | Empty string |
| `substring(2, 2)` | Empty string if index is within bounds |
| `substring(-1, 2)` | Throws index error |
| `substring(0, length() + 1)` | Throws index error |
| `substring(3, 1)` | Throws error because start is greater than end |

When the range is invalid, the method throws `StringIndexOutOfBoundsException`. Do not use slicing to automatically clamp indices to bounds if doing so might hide calculation bugs in the caller.

### 4.2. substring does not modify the original builder

`substring` creates a separate `String`. Modifying the builder afterward does not alter the extracted string:

```java
StringBuilder builder = new StringBuilder("service-ready");

String snapshot = builder.substring(0, 7);

builder.setCharAt(0, 'S');
builder.append("-v2");

System.out.println(snapshot); // service
System.out.println(builder);  // Service-ready-v2
```

This property is useful when you need to create an immutable value to return, use as a key, log, or pass to another component.

### 4.3. substring(start) and the case where start equals length

`substring(start)` is equivalent to taking from start to `length()`. When start equals length, the result is an empty string. When start is greater than length or negative, the method throws an index error.

This differs from `charAt(length())`: substring allows an empty slice at the end of the builder, while charAt requires an existing character.

## 5. subSequence(start, end): getting a slice as CharSequence

`StringBuilder` implements `CharSequence`. Therefore it provides `subSequence(int start, int end)` to fulfill this interface's contract.

Example:

```java
StringBuilder builder = new StringBuilder("transaction-2026");

CharSequence prefix = builder.subSequence(0, 11);
CharSequence suffix = builder.subSequence(12, builder.length());

System.out.println(prefix); // transaction
System.out.println(suffix); // 2026
```

Difference in return type:

| Method | Return type |
| --- | --- |
| `substring(start, end)` | `String` |
| `subSequence(start, end)` | `CharSequence` |

Both use the same boundary rules: start is inclusive, end is exclusive. `subSequence` is provided so code can work with the `CharSequence` abstraction without needing to know whether the original source is a `String` or a `StringBuilder`.

### 5.1. Do not cast the result to String

`subSequence` has return type `CharSequence`. Callers should rely on this contract type:

```java
CharSequence part = builder.subSequence(0, 5);
String text = part.toString();
```

Do not write code relying on casting the result directly to `String`. If you need to be certain of having a `String` to store or pass to an API requiring String, call `toString()` explicitly.

### 5.2. subSequence is not a way to create a view that can edit the original builder

Do not treat `StringBuilder`'s `subSequence` as a live window to mutate the builder back. The returned result is an independent character slice according to StringBuilder's behavior; modifying the original builder afterward does not change the retrieved subsequence's content.

If you need to edit the original builder directly, use indices with `setCharAt`, `insert`, `delete`, or `replace` on the builder itself.

## 6. Sharing the same range for substring and subSequence

The two methods share the same range rules, so a slice can be used in both ways:

```java
StringBuilder source = new StringBuilder("event=created");

int equalsIndex = source.indexOf("=");
int valueStart = equalsIndex + 1;

String key = source.substring(0, equalsIndex);
CharSequence value = source.subSequence(
        valueStart,
        source.length()
);

System.out.println(key);   // event
System.out.println(value); // created
```

In this example:

- `indexOf` finds the separator.
- `substring` creates the key of type String.
- `subSequence` creates the value slice of type CharSequence.
- The original builder retains its content.

If the separator does not exist, `indexOf` returns `-1`. You must check before computing the range; if `-1` is used directly as end, substring will throw an index error.

```java
int separator = source.indexOf("=");

if (separator < 0) {
    throw new IllegalArgumentException("missing '='");
}

String key = source.substring(0, separator);
String value = source.substring(separator + 1);
```

Validating data before constructing ranges ensures errors are reported right where they arise instead of letting an index exception surface in a later slicing operation.

## 7. UTF-16 indices and errors when iterating content

`StringBuilder.length()` returns the number of UTF-16 units, not the number of code points. Therefore the loop:

```java
for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    process(ch);
}
```

iterates over each `char` unit. For a supplementary character, the loop calls processing twice: once for the high surrogate and once for the low surrogate.

If logic needs to process by code point:

```java
for (int i = 0; i < text.length();) {
    int codePoint = text.codePointAt(i);
    processCodePoint(codePoint);
    i += Character.charCount(codePoint);
}
```

This handles code points properly when the builder contains valid surrogate pairs. If data may contain unpaired surrogates, the application must explicitly specify whether to accept, replace, or reject them.

### 7.1. A code point is not yet a grapheme

A character the user sees may contain multiple code points. For example, the letter e with an acute accent can be represented as:

- Precomposed form: one code point.
- Decomposed form: letter e plus combining acute accent.

Emoji can consist of multiple code points combined with variation selectors, modifiers, or zero-width joiners. Therefore:

- Use `charAt` when you need to process UTF-16 units.
- Use `codePointAt` when you need to process Unicode code points.
- Use an appropriate grapheme segmentation mechanism when handling cursor movement, deletion, or selecting displayed characters in a UI.

Do not arbitrarily slice a displayed string by `char` or code point if the requirement is to keep the user-visible grapheme intact.

## 8. Combining operations in an example

The following example reads a builder, extracts the event category code, edits the first character, and produces two result slices:

```java
public class StringBuilderRangeDemo {

    public static void main(String[] args) {
        StringBuilder record =
                new StringBuilder("event:created:2026");

        int firstSeparator = record.indexOf(":");
        int secondSeparator =
                record.indexOf(":", firstSeparator + 1);

        if (firstSeparator < 0 || secondSeparator < 0) {
            throw new IllegalArgumentException("invalid record");
        }

        String category =
                record.substring(0, firstSeparator);

        record.setCharAt(0, 'E');

        CharSequence action = record.subSequence(
                firstSeparator + 1,
                secondSeparator
        );

        String year = record.substring(secondSeparator + 1);

        System.out.println("category=" + category);
        System.out.println("action=" + action);
        System.out.println("year=" + year);
        System.out.println("record=" + record);
    }
}
```

Output:

```text
category=event
action=created
year=2026
record=Event:created:2026
```

`category` still preserves the original content because it is a String created before the builder changed. `action` and `year` are also separate results; the current builder has replaced the first character with E.

This example illustrates choosing the right moment to take a snapshot. If you extract a slice after modifying the builder, the result reflects the new content at the time the method is called.

## 9. Performance and object allocation

`charAt` and `setCharAt` operate directly on the builder. They do not create a new result string. Conversely, `substring` creates a `String`, while StringBuilder's `subSequence` provides the slice content under the CharSequence contract and should not be treated as a view to avoid allocation.

Some principles:

- Use `charAt` to inspect individual units when the algorithm truly works with UTF-16 code units.
- Use `codePointAt` if Unicode code point semantics are needed.
- Only call `substring` when you need to keep an independent String value.
- Avoid creating many temporary substrings in a hot loop if index-based processing works.
- Measure with a benchmark on the target JDK and data before optimizing.

Example finding a separator without creating a temporary string:

```java
int separator = builder.indexOf(":");

if (separator >= 0) {
    for (int i = 0; i < separator; i++) {
        char ch = builder.charAt(i);
        inspect(ch);
    }
}
```

If you need to pass a slice to an API taking `CharSequence`, consider passing the builder together with start/end if that API supports ranges. Do not build an arbitrary custom view class without clearly defining its lifetime and whether the builder can be modified while the view is in use.

## 10. StringBuilder and thread safety

`StringBuilder` is not thread-safe. The `charAt`, `setCharAt`, `substring`, and `subSequence` operations do not automatically synchronize with modifications from other threads.

Dangerous example:

- Thread A reads `length()` and calculates a range.
- Thread B deletes or inserts content.
- Thread A calls `substring(start, end)` with a range computed from the stale state.

The result can be wrong or throw an exception. If multiple threads need access to the same content:

- Prefer each thread owning its own builder.
- Only share an immutable String after completion.
- If sharing a builder is unavoidable, synchronize the entire sequence of related operations using the same lock.
- Do not synchronize only `length()` or `charAt()` individually and assume a multi-step group of operations is atomic.

`StringBuffer` provides synchronization for instance operations, but if consistency across a multi-call workflow is needed, synchronization around the operation region at the appropriate level is still required. In typical designs, local builders and immutable Strings when sharing are simpler.

## 11. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Calling `charAt(length())` | Index is out of range | Use an index less than length |
| Calling `setCharAt` to insert a character | Length does not increase; content is overwritten in place | Use `insert` |
| Calling `setCharAt` to delete a character | Does not delete or shift subsequent content | Use `deleteCharAt` or `delete` |
| Treating `charAt` as reading a Unicode code point | May read only half of a surrogate pair | Use `codePointAt` |
| Replacing one surrogate with `setCharAt` | Can break the surrogate pair | Replace the entire code point range with `replace` |
| Assuming substring's end is inclusive | Extracts one extra unit | Remember the range `[start, end)` |
| Passing start greater than end | Throws an index error | Validate the range before slicing |
| Thinking substring modifies the builder | Using the wrong result after mutation | Remember substring returns a separate String |
| Casting subSequence to String | Depends on a specific implementation | Use `CharSequence` or call `toString()` |
| Treating subSequence as a live view | Expecting builder changes to alter the extracted result | Operate directly on the builder if edits are needed |
| Creating temporary substrings continuously in a hot loop | Increases allocation and GC pressure | Use indices and benchmark |
| Sharing a builder across multiple threads | Inconsistent reads/writes | Thread confinement or synchronize the entire operation |

## 12. Checklist before operating by index

Before calling the four methods in this lesson, check:

1. Is the builder null?
2. Is the index in `0..length-1` for `charAt` and `setCharAt`?
3. Does the range satisfy `0 <= start <= end <= length`?
4. Is end understood to be exclusive?
5. Is the logic handling UTF-16 code units, code points, or graphemes?
6. Could `setCharAt` break a surrogate pair?
7. Do you need to modify the builder or only create a snapshot?
8. Do you need the String type or the CharSequence abstraction?
9. Are many temporary substrings being created inside a loop?
10. Is another thread modifying the builder while the range is being computed?
11. Was the result of `indexOf` checked before using it as a range?
12. Is data after modification published as an immutable String when shared?

## 13. Self-check exercises

1. What data type does `charAt(index)` return?
2. What is the last valid index of a builder with length 8?
3. Does `setCharAt(index, ch)` change length?
4. When should `insert` be used instead of `setCharAt`?
5. Does `substring(start, end)` include the character at end?
6. Why is `substring(length(), length())` valid?
7. Does `substring` return a String or a StringBuilder?
8. What declared type does `subSequence` return?
9. Why shouldn't the result of `subSequence` be cast to String?
10. Are StringBuilder indices measured in code points or UTF-16 code units?
11. How many char units does a supplementary code point usually occupy?
12. Why can `setCharAt` break a surrogate pair?
13. Which method is used to get the code point at an index?
14. Why is a code point still not equivalent to a grapheme?
15. Why can substring in a hot loop cause allocations?
16. Which approach is safer when multiple threads need to share data built from a builder?

**Suggested answers:**

1. `char`.
2. Index 7.
3. No; it only replaces an existing char unit.
4. When you need to insert content and shift the trailing part.
5. No; end is exclusive.
6. Because it is an empty range at the end of the string.
7. String.
8. CharSequence.
9. Because the contract type is CharSequence; call `toString()` if a String is needed.
10. UTF-16 code units.
11. Two char units.
12. Because the method only replaces one unit in a two-unit pair.
13. `codePointAt(index)`.
14. A grapheme can consist of multiple code points.
15. Because each slice creates a new String.
16. Share an immutable String after completing the builder or synchronize the appropriate operation region.

## 14. References

- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): `charAt`, `setCharAt`, `substring`, `subSequence`, and editing operations.
- [Java SE API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html): character sequence access contract and `subSequence`.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): UTF-16 surrogates, code points, and `charCount`.
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): immutable strings, substring, and code point operations.

**Remember:** `charAt` reads one UTF-16 code unit; `setCharAt` replaces exactly one code unit in place; `substring` returns a String; `subSequence` returns a CharSequence. Both slicing methods use the `[start, end)` range without modifying the original builder. When data contains Unicode outside the BMP, distinguish code units from code points and replace the entire surrogate pair if replacing a code point. Keep the builder within a clear ownership scope, validate indices/ranges, and only create a String snapshot when sharing or storing the result.
