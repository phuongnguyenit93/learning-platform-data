# insert, delete, deleteCharAt, and replace

## 1. Four operations for editing StringBuilder content

`StringBuilder` is a mutable sequence of characters. Unlike immutable `String`, a `StringBuilder` instance allows inserting, deleting, or replacing a region of characters directly on the same object. This is useful when creating text step by step, building reports or messages, or processing a piece of text that needs multiple edits.

Four commonly used methods:

- `insert(offset, value)` inserts data at a position.
- `delete(start, end)` deletes a region of characters.
- `deleteCharAt(index)` deletes the character at a position.
- `replace(start, end, text)` replaces a region with a new string.

These methods mutate the builder itself and return a reference to that builder, so calls can be chained. They use indices in Java `char` units (UTF-16 code units), with different boundary rules among offset, index, and range.

This lesson belongs to the **StringBuilder** chapter of module **JAVA_VERSION_JAVA5**. The content focuses on each method's contract, practical overloads, index bounds, null handling, boundary errors, Unicode, chaining operations, and situations where standard APIs in modern Java should be used. `StringBuilder` was introduced in Java 5 and remains an appropriate choice for building strings within a single execution thread.

## 2. StringBuilder mutates in place and returns itself

Example:

~~~java
StringBuilder text = new StringBuilder("Java");

text.insert(4, " SE");
text.delete(4, 7);
text.append(" 5");

System.out.println(text); // Java 5
~~~

Calls to `insert`, `delete`, and `append` modify the builder's content. There is no need to create a new variable for each result.

The modification methods return the same instance being modified:

~~~java
StringBuilder text = new StringBuilder("Hello");

StringBuilder same = text.insert(5, " Java");

System.out.println(same == text); // true
~~~

This enables method chaining:

~~~java
StringBuilder message = new StringBuilder()
    .append("Order")
    .append(' ')
    .insert(6, "#")
    .append("-2026");
~~~

Result:

~~~text
Order #-2026
~~~

The chaining example is only meant to illustrate returning the same builder; in applications, choose the insertion position so the content matches the requirement. When an immutable string is needed to return outward, call `toString()` after editing is complete.

## 3. Index rules and the [start, end) range

Before using the four methods, it is necessary to understand how indexing works:

- Character indices start at `0`.
- `length()` is the current number of `char` units.
- Insertion offsets lie in the range from `0` to `length()`, including the end of the string.
- Deletion/replacement ranges use a start boundary `start` and an end-exclusive boundary `end`.
- The index for `deleteCharAt` must point to an existing character position, so it is less than `length()`.

Example of the string `ABCDE`:

~~~text
Ký tự:    A   B   C   D   E
Index:    0   1   2   3   4
Boundary: 0   1   2   3   4   5
~~~

The range `[1, 4)` includes `B`, `C`, `D` and excludes `E`.

~~~java
StringBuilder text = new StringBuilder("ABCDE");

text.delete(1, 4);

System.out.println(text); // AE
~~~

Distinguish a character's index from a boundary between characters. `insert` takes a boundary, whereas `deleteCharAt` takes the index of a character. `delete` and `replace` take two boundaries forming a range.

## 4. insert(offset, value): inserting at a boundary

`insert` inserts data immediately before the character at `offset`. If `offset == length()`, the data is appended to the end. If `offset == 0`, the data is inserted at the beginning.

~~~java
StringBuilder text = new StringBuilder("Java");

text.insert(0, "Learn ");
text.insert(text.length(), " SE");

System.out.println(text); // Learn Java SE
~~~

With the initial content `Java`:

- `insert(0, "Learn ")` produces `Learn Java`.
- `insert(length(), " SE")` appends ` SE` to the end.

Valid offsets range from `0` to `length()`:

| Offset | Insertion position |
|---:|---|
| `0` | Before the first character |
| `1` | Between the first and second characters |
| `length() - 1` | Before the last character |
| `length()` | After the last character |

A negative offset or one greater than `length()` will cause `IndexOutOfBoundsException`.

### Inserting into the middle of a string

~~~java
StringBuilder path = new StringBuilder("/api/users");

path.insert(4, "/v2");

System.out.println(path); // /api/v2/users
~~~

There is no need to create substrings and concatenate both sides. Direct insertion expresses the intent of editing at a position more clearly.

## 5. Commonly used insert overloads

`StringBuilder` has many overloads for inserting different data types and character regions:

| Method form | Purpose |
|---|---|
| `insert(int, String)` | Inserts a string |
| `insert(int, CharSequence)` | Inserts a general character sequence |
| `insert(int, CharSequence, int, int)` | Inserts a range of a CharSequence |
| `insert(int, char[])` | Inserts an entire character array |
| `insert(int, char[], int, int)` | Inserts a slice of a character array |
| `insert(int, char)` | Inserts a single character |
| `insert(int, boolean)` | Inserts a boolean representation |
| `insert(int, int)` / `insert(int, long)` | Inserts an integer |
| `insert(int, float)` / `insert(int, double)` | Inserts a floating-point number |
| `insert(int, Object)` | Inserts the string representation of an object |

Example:

~~~java
StringBuilder text = new StringBuilder("ID:");

text.insert(text.length(), ' ');
text.insert(text.length(), 105);
text.insert(text.length(), " active");

System.out.println(text); // ID: 105 active
~~~

Numeric overloads convert values to text form according to their respective rules. If numbers need to be formatted by locale, width, or precision, format them separately using Formatter and then insert the resulting string.

### Inserting a CharSequence slice

~~~java
StringBuilder text = new StringBuilder("Java");
StringBuilder suffix = new StringBuilder(" concurrency");

text.insert(text.length(), suffix, 2, 9);

System.out.println(text); // Javaoncurre
~~~

The source range of this overload also has an inclusive `start` boundary and an exclusive `end` boundary. You must check the range on the source CharSequence, independent of the target offset in the builder.

## 6. insert with null and character arrays

Some overloads represent null as the text `null`, but the overload accepting a character array has a different rule:

- `insert(offset, (String) null)` inserts the four characters `null`.
- `insert(offset, (Object) null)` inserts the `null` representation.
- `insert(offset, (CharSequence) null)` inserts the `null` representation.
- `insert(offset, (char[]) null)` throws `NullPointerException`.

Example casting to make the overload explicit:

~~~java
StringBuilder text = new StringBuilder("value=");

text.insert(text.length(), (String) null);

System.out.println(text); // value=null
~~~

The `null` literal can make an overload call ambiguous because multiple overloads take reference types. When you want to represent a specific type, cast explicitly.

For business data, do not assume the string `null` is a friendly display. Decide beforehand whether null is valid or needs a placeholder such as `(not available)`.

## 7. delete(start, end): deleting a range

`delete(start, end)` deletes characters from `start` up to before `end`.

~~~java
StringBuilder text = new StringBuilder("Hello World");

text.delete(5, 6);

System.out.println(text); // HelloWorld
~~~

The range `[5, 6)` contains only the space at index `5`.

Example deleting the opening part:

~~~java
StringBuilder text = new StringBuilder("DEBUG: request accepted");

text.delete(0, 7);

System.out.println(text); // request accepted
~~~

`delete` is useful when you need to remove a slice at known positions, such as a prefix, suffix, or content between two boundaries.

### Empty range

If `start == end`, the range contains no characters so the content does not change:

~~~java
StringBuilder text = new StringBuilder("Java");

text.delete(2, 2);

System.out.println(text); // Java
~~~

### End boundary exceeding length

According to the contract of `StringBuilder.delete`, if `end` is greater than `length()`, the end is clamped to `length()`. This allows deleting to the end of the string without manually calculating the final boundary, provided `start` is still valid.

~~~java
StringBuilder text = new StringBuilder("Java");

text.delete(2, 100);

System.out.println(text); // Ja
~~~

Negative `start`, `start` greater than `length()`, or `start > end` will cause `StringIndexOutOfBoundsException` (a kind of `IndexOutOfBoundsException`). Do not rely on `end` being clamped to skip validation of `start`.

## 8. deleteCharAt(index): deleting the character at a position

`deleteCharAt(index)` deletes the character at the specified index:

~~~java
StringBuilder text = new StringBuilder("Javva");

text.deleteCharAt(3);

System.out.println(text); // Java
~~~

Valid indices are from `0` to `length() - 1`. Calling with a negative index or an index equal to `length()` will cause `IndexOutOfBoundsException`.

Distinction:

- `delete(start, end)` deletes a range, which can delete multiple characters or no characters.
- `deleteCharAt(index)` deletes the character at one specific position.

Example deleting a trailing separator if present:

~~~java
StringBuilder tags = new StringBuilder("java,concurrency,");

if (tags.length() > 0
        && tags.charAt(tags.length() - 1) == ',') {
    tags.deleteCharAt(tags.length() - 1);
}

System.out.println(tags); // java,concurrency
~~~

The length check beforehand prevents accessing index `-1` when the builder is empty.

## 9. replace(start, end, str): replacing a range

`replace(start, end, str)` deletes the range `[start, end)` and then inserts the string `str` at position `start`.

~~~java
StringBuilder text = new StringBuilder("Hello Java");

text.replace(6, 10, "World");

System.out.println(text); // Hello World
~~~

The replacement string's length does not need to match the old range's length:

~~~java
StringBuilder text = new StringBuilder("status=OLD");

text.replace(7, 10, "ACTIVE");

System.out.println(text); // status=ACTIVE
~~~

`replace` is appropriate when the exact boundaries to replace are already known. It does not search for all occurrences of a substring and does not support regular expressions. If you need to replace every occurrence matching a pattern, use an appropriate search/replace API on `String` or a text-processing library.

### Empty range and replacing at the end

If `start == end`, `replace` inserts the new string at that boundary:

~~~java
StringBuilder text = new StringBuilder("Java");

text.replace(4, 4, " SE");

System.out.println(text); // Java SE
~~~

`insert` can be used to express insertion intent more clearly; this example shows the relationship between the two operations.

If `end` is greater than `length()`, the range is clamped to the end of the string, similar to `delete`. `start` must lie within `[0, length()]` and must not be greater than `end`.

## 10. replace with null

If `str` passed into `replace` is null, `StringBuilder` inserts the string representation `null` into the range:

~~~java
StringBuilder text = new StringBuilder("name=unknown");

text.replace(5, text.length(), null);

System.out.println(text); // name=null
~~~

This is the rule for converting a null value into a string, not a business rule for handling null. If a field is required to have a value, validate before calling `replace`.

To make code clearer, you can normalize the replacement value:

~~~java
String displayName = null;

String replacement = displayName == null
    ? "(chưa cập nhật)"
    : displayName;

StringBuilder text = new StringBuilder("name=unknown");
text.replace(5, text.length(), replacement);
~~~

Then the resulting content expresses the proper business meaning instead of letting the text `null` appear unexpectedly.

## 11. Combining insert, delete, deleteCharAt, and replace

The four methods can work together to edit text step by step. Example normalizing a label:

~~~java
StringBuilder label = new StringBuilder("user:  alice  ");

label.delete(5, 7);       // bỏ hai dấu cách sau dấu :
label.delete(label.length() - 2, label.length()); // bỏ hai dấu cách cuối
label.replace(5, 10, "Alice");
label.insert(0, "[").append("]");

System.out.println(label); // [user:Alice]
~~~

Each operation changes length, so indices computed from old content may no longer be valid after the previous operation. Compute boundaries from the builder's current state or perform edits from right to left when there are multiple independent ranges based on the same initial string.

### Editing multiple ranges from right to left

If you have a list of ranges in the original string and deleting a range on the left shifts the indices of ranges on the right, an easily controllable approach is to process ranges with larger indices first:

~~~java
StringBuilder text = new StringBuilder("A--B--C--D");

// Xóa dấu phân cách từ phải sang trái.
text.delete(7, 9);
text.delete(4, 6);
text.delete(1, 3);

System.out.println(text); // ABCD
~~~

When deleting from right to left, positions on the left have not yet been shifted by deletions on the right. If processing from left to right, indices must be recalculated after each edit.

## 12. Choosing insert, delete, deleteCharAt, or replace?

| Need | Method | Reason |
|---|---|---|
| Inserting prefix/suffix or mid-string content | `insert` | Takes a boundary and new data |
| Deleting a slice by two boundaries | `delete` | Expresses range `[start, end)` |
| Deleting one character at a known index | `deleteCharAt` | Expresses a single-position operation |
| Replacing a slice with new content | `replace` | Combines deleting a range and inserting replacement |
| Replacing every occurrence by pattern | Another search/replace API | `StringBuilder.replace` is not regex replacement |
| Building a new string from parts | `append` | Appending at the end is simpler |

Do not use `replace` to search for a word by content. First determine the index of the slice to replace using a search operation, and then call `replace`.

Example finding and then replacing the first occurrence:

~~~java
StringBuilder text = new StringBuilder("Java is old; Java is useful");

int index = text.indexOf("old");

if (index >= 0) {
    text.replace(index, index + "old".length(), "modern");
}

System.out.println(text);
~~~

`indexOf` returns `-1` if not found; check before constructing the range.

## 13. UTF-16 indices and supplementary Unicode characters

`StringBuilder` indices are based on UTF-16 `char` units, not code point counts or user-visible grapheme counts. A Unicode character outside the Basic Multilingual Plane can be represented by a surrogate pair consisting of two `char`s.

Example:

~~~java
String emoji = "\uD83D\uDE00";
StringBuilder text = new StringBuilder("A" + emoji + "B");

System.out.println(text.length()); // 4 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
~~~

The length is 4 `char`s: `A`, high surrogate, low surrogate, `B`; yet there are 3 code points.

When computing indices to insert or replace:

- Do not confuse code point count with `StringBuilder` index.
- Do not split a surrogate pair in half if the goal is to keep the supplementary Unicode character intact.
- If you need to move by code points, use `offsetByCodePoints`.
- If processing text by grapheme cluster (for example, a displayed character consisting of a base character and combining mark), an appropriate Unicode library/logic is required; a single code point may still not correspond to one user-visible character.

Per the API contract, if the index of `deleteCharAt` points to the high surrogate starting a valid surrogate pair, the method deletes both `char`s forming that supplementary character. Even so, indices are still UTF-16 code units; when operating by range with `delete` or `replace`, choose boundaries that do not split a surrogate pair if you want to preserve supplementary Unicode characters. Do not take an index from the number of displayed characters in a UI and pass it straight into the builder without converting to the proper index system.

## 14. Boundary errors and how to avoid them

The editing methods can throw `IndexOutOfBoundsException` or a specific subclass when an index/range is invalid.

Conditions to check:

| Method | Condition to ensure |
|---|---|
| `insert(offset, value)` | `0 <= offset <= length()` |
| `delete(start, end)` | `0 <= start <= length()` and `start <= end`; end greater than length is clamped |
| `deleteCharAt(index)` | `0 <= index < length()` |
| `replace(start, end, str)` | `0 <= start <= length()` and `start <= end`; end greater than length is clamped |

Example helper to delete a range with checks:

~~~java
static void removeRange(
        StringBuilder text,
        int start,
        int end) {

    if (start < 0 || start > text.length()
            || end < start) {
        throw new IllegalArgumentException(
            "Range không hợp lệ"
        );
    }

    text.delete(start, end);
}
~~~

This helper proactively rejects `end < start` and out-of-range `start`. `StringBuilder.delete` still handles clamping `end` greater than length according to its contract.

You should not catch `IndexOutOfBoundsException` and ignore it in all cases. If the index is computed from business data, an error usually indicates the position-calculation logic needs fixing. Validating at the boundary where the index is produced makes errors easier to diagnose.

## 15. Performance and avoiding stale indices

`StringBuilder` is designed to edit content without creating a new string after each operation. However, each insertion or deletion in the middle may have to shift characters after that position. Repeatedly inserting/deleting near the beginning of a large string can incur significant cost.

Some practices:

- If only appending at the end, use `append` instead of `insert(length(), value)` to express intent.
- If the expected size is known, consider the capacity constructor or `ensureCapacity`.
- When editing multiple ranges based on original indices, process from right to left.
- Avoid calling `toString()` after every edit in a loop if an immutable result is not yet needed.
- Recompute indices from the current builder after operations that change length.
- Measure performance with real workloads before optimizing.

Do not assume `insert` or `delete` is always faster than string concatenation. Effectiveness depends on edit position, data length, and number of content shifts.

## 16. Is StringBuilder safe when modified concurrently by multiple threads?

`StringBuilder` is not thread-safe. Two threads concurrently calling `insert`, `delete`, or `replace` on one instance without synchronization can corrupt content or observe inconsistent state.

If a builder is owned by only one thread throughout the string-building process, no lock is needed. This is the normal and efficient usage.

If multiple threads need to update together:

- Prefer each thread building its own content and combining results afterward.
- If a mutable buffer truly needs to be accessed by multiple threads, synchronize the entire sequence of related operations.
- `StringBuffer` is a method-level synchronized option, but it does not automatically make a sequence of multiple calls an atomic transaction.
- For complex shared data, design clear ownership and result publication points.

Do not synchronize only individual `insert` calls while ignoring the relationship between index calculation, content reading, and subsequent updates. A multi-step business operation needs a common synchronized region if the steps must be consistent with one another.

## 17. Practical example: building and editing an API path

Example creating a path from parts, then inserting a version, removing a trailing `/`, and replacing the resource name:

~~~java
public final class ApiPathBuilder {

    public static String build(
            String resource,
            String id) {

        if (resource == null || resource.length() == 0) {
            throw new IllegalArgumentException(
                "resource là bắt buộc"
            );
        }

        StringBuilder path = new StringBuilder("/api/");
        path.append(resource);

        if (id != null && id.length() > 0) {
            path.insert(path.length(), "/");
            path.append(id);
        }

        path.insert(5, "v2/");

        if (path.length() > 1
                && path.charAt(path.length() - 1) == '/') {
            path.deleteCharAt(path.length() - 1);
        }

        int usersIndex = path.indexOf("users");
        if (usersIndex >= 0) {
            path.replace(
                usersIndex,
                usersIndex + "users".length(),
                "accounts"
            );
        }

        return path.toString();
    }

    public static void main(String[] args) {
        System.out.println(build("users", "42"));
    }
}
~~~

Result:

~~~text
/api/v2/accounts/42
~~~

The example shows:

- `append` attaches resource and ID at the end.
- `insert` adds version at a boundary.
- `deleteCharAt` removes the trailing separator if present.
- `replace` replaces a range found using `indexOf`.
- `toString` creates an immutable result to return to the caller.

In real applications, URL paths should be constructed using a URI/URL API or appropriate router if each segment needs encoding. This example focuses on string operations; it does not replace URL encoding rules.

## 18. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Using offset equal to `length() + 1` | `IndexOutOfBoundsException` | Maximum insertion offset equals length |
| Confusing character index with boundary | Inserts off by one position | Clearly determine position before/after character |
| Thinking `end` is inclusive | Deletes/replaces one extra character | Range is `[start, end)` |
| Calling `deleteCharAt(length())` | Index does not exist | Check `index < length()` |
| Thinking `replace` finds all occurrences | Only replaces the specified range | Find index first or use an appropriate API |
| Using stale indices after insert/delete | Edits the wrong region | Recompute indices or process right to left |
| Confusing null with an empty string | Displays `null` unexpectedly | Normalize null according to domain |
| Passing null literal when overloads are ambiguous | Unintended overload selection or compile error | Cast to a specific reference type |
| Using code point index as char index | Slices at wrong Unicode position | Convert using `offsetByCodePoints` |
| Sharing a builder across multiple threads | Race condition | Single owner or synchronize the entire operation |
| Calling `toString()` repeatedly in an edit loop | Creates many intermediate Strings | Only materialize when needed |
| Using StringBuilder to edit URLs without encoding | Segments with special characters produce invalid URLs | Use a URI/router API to encode |

## 19. Self-check exercises

### Exercise 1 — Boundary of insert

A builder has content `Java`, length equal to 4. What offset inserts at the end of the string?

**Answer:** Offset `4`, equal to `length()`. Insertion offsets also allow the final boundary.

### Exercise 2 — End-exclusive range

What result does `new StringBuilder("ABCDE").delete(1, 4)` produce?

**Answer:** `AE`. The range `[1, 4)` includes B, C, D; it excludes E.

### Exercise 3 — Empty range

Does `replace(2, 2, "X")` delete any characters?

**Answer:** No. The range is empty so the operation inserts `X` at boundary 2.

### Exercise 4 — deleteCharAt

With a builder of length 5, is calling `deleteCharAt(5)` valid?

**Answer:** No. The maximum valid index is `length() - 1`, which is 4.

### Exercise 5 — Null replacement

What does `StringBuilder("name=x").replace(5, 6, null)` replace `x` with?

**Answer:** The string `null`, according to the rule of this overload converting null to a string representation.

### Exercise 6 — Replacing one occurrence

Does `StringBuilder.replace(start, end, text)` replace all matching substrings?

**Answer:** No. It only replaces the specified `[start, end)` range. To replace multiple occurrences, each position must be searched or an appropriate API must be used.

### Exercise 7 — Unicode index

Why can't code point counts always be used as offsets for StringBuilder?

**Answer:** StringBuilder indexes by UTF-16 code units. A supplementary code point can occupy two `char`s; conversion via `offsetByCodePoints` is needed when working by code points.

### Exercise 8 — Thread safety

Is it safe for two threads to concurrently call `insert` and `delete` on a shared builder?

**Answer:** No. StringBuilder is not thread-safe. Use single-thread ownership or synchronize all related operations.

## 20. Remember when applying in modern Java

**`insert` inserts at a boundary, `delete` deletes a range, `deleteCharAt` deletes at an index, and `replace` replaces a range with a new string.** Ranges use an end-exclusive boundary; insertion offset can equal `length()`, while the index for deleting a single character must be less than `length()`. Modification methods return the builder itself to support chaining.

Recompute indices after every operation that changes length. With multiple ranges based on the original string, processing from right to left keeps positions on the left stable. Remember that indices are based on UTF-16 code units; if business logic operates by code points or graphemes, convert boundaries appropriately. Null is converted into the text `null` in several overloads, so define a domain null policy before modifying strings.

`StringBuilder` is suitable when a single thread needs to build and edit text multiple times. It is not thread-safe; manage ownership or synchronize the entire sequence of operations. Use `append` for appending to the end, the four editing methods for specific positions/ranges, and specialized URI or serializer APIs when the text belongs to a protocol with specific encoding rules.
