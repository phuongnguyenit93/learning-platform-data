# length, capacity, and ensureCapacity

## 1. StringBuilder manages mutable content

`StringBuilder` is a mutable character sequence. When you need to concatenate multiple text fragments in a loop, create messages step by step, or build content from multiple data fields, a builder lets you update the same object instead of creating a new string after each concatenation.

Three methods to understand clearly:

- `length()` returns the number of UTF-16 code units currently in the content.
- `capacity()` returns the current capacity the builder can hold before needing to grow the buffer.
- `ensureCapacity(minimumCapacity)` requests the builder to ensure a capacity at least equal to the specified value.

These APIs have existed since Java 5 and remain practical in modern Java. This lesson focuses on how to read and manage the two quantities length and capacity, anticipate capacity needs, and use ensureCapacity at the right time. Do not depend on the internal buffer growth algorithm because that detail is not a fixed API contract.

After the lesson, you can:

- Distinguish currently stored characters from allocated capacity.
- Understand why length can be smaller than capacity.
- Choose a constructor with an appropriate initial capacity.
- Use ensureCapacity before adding an estimated amount of content.
- Understand what happens on append, delete, or setLength.
- Avoid confusing UTF-16 units with code points or byte counts.
- Recognize when capacity optimization is useful and when it only complicates code.
- Write Java code compatible with Java 5 syntax.

## 2. length and capacity answer two different questions

| Method | Question | Meaning |
| --- | --- | --- |
| `length()` | How many code units are currently in the content? | Length of currently stored content |
| `capacity()` | How many units can the builder currently hold before needing to expand? | Current buffer capacity |
| `ensureCapacity(n)` | How to ensure it can hold at least n units? | Requests increasing capacity if currently insufficient |

For example, a builder may have length equal to 12 and capacity equal to 32. That means the content currently uses 12 UTF-16 units, while the builder has capacity for at least 32 units before needing to grow further.

Capacity is not the content length. Nor is it the exact number of bytes the object occupies on the heap. The Java API expresses capacity in terms of the number of char units it can hold; actual memory cost also depends on implementation, object header, alignment, and how the runtime stores strings.

~~~java
StringBuilder builder = new StringBuilder();

System.out.println(builder.length());   // 0
System.out.println(builder.capacity()); // 16

builder.append("Java");

System.out.println(builder.length());   // 4
System.out.println(builder.capacity()); // vẫn ít nhất 16
~~~

The no-argument constructor initializes the default capacity to 16. When appending content shorter than capacity, length increases while capacity typically remains unchanged.

## 3. Changing content changes length

Content-modifying operations affect length:

- `append(...)` appends content to the end.
- `insert(...)` inserts content at a specified position.
- `delete(...)` deletes a slice.
- `deleteCharAt(...)` deletes one char unit.
- `replace(...)` replaces a slice with other content.
- `setLength(n)` sets the content length to n.

Example:

~~~java
StringBuilder builder = new StringBuilder("Java");

System.out.println(builder.length()); // 4

builder.append(" 5");
System.out.println(builder.length()); // 6

builder.delete(4, 6);
System.out.println(builder.length()); // 4

builder.append(" SE");
System.out.println(builder.length()); // 7
~~~

StringBuilder indices are based on UTF-16 char units and have an exclusive end point in operations like delete(start, end). When deleting or inserting, length changes by the number of UTF-16 units added or removed.

Capacity does not necessarily decrease when deleting content. The builder typically retains existing capacity so subsequent appends can reuse the buffer. Therefore, after deleting almost all content, length may be very small while capacity remains large.

## 4. Constructors with initial capacity

You can choose the initial capacity when creating a builder:

~~~java
StringBuilder defaultBuilder = new StringBuilder();
StringBuilder sizedBuilder = new StringBuilder(128);
StringBuilder textBuilder = new StringBuilder("Java");
~~~

Meaning:

| Constructor | Initial content | Initial capacity |
| --- | --- | --- |
| `new StringBuilder()` | Empty | 16 |
| `new StringBuilder(n)` | Empty | n |
| `new StringBuilder(str)` | Content of str | Length of str plus 16 |

Choose the capacity constructor when you already have a reasonable estimate of the output size. For example, if building a report line that is usually around 100 UTF-16 units long, you can start with capacity 128 to reduce the likelihood of having to expand during concatenation.

There is no need to allocate an excessively large capacity just to avoid every expansion. Unnecessarily large buffers increase retained memory. Estimate from real data and measure performance if this is a hotspot.

## 5. ensureCapacity guarantees minimum capacity

`ensureCapacity(minimumCapacity)` ensures the builder's capacity is at least minimumCapacity. If current capacity is already sufficient, the call does not need to increase capacity. If insufficient, the builder expands the buffer to meet the minimum.

~~~java
StringBuilder builder = new StringBuilder();

System.out.println(builder.capacity()); // 16

builder.ensureCapacity(40);

System.out.println(builder.capacity()); // ít nhất 40
~~~

Key points:

- The parameter is the minimum required total capacity, not the number of characters you want to append additionally.
- Calling ensureCapacity does not alter content.
- Calling ensureCapacity does not alter length.
- If current capacity is already sufficient, the builder does not need to expand.
- The API does not promise that capacity after the call equals exactly minimumCapacity.
- How capacity grows specifically is an implementation detail; you should not rely on a fixed formula.

If the builder currently has length 20 and you expect to add 30 UTF-16 units, request a minimum capacity around 50, not 30:

~~~java
StringBuilder builder = new StringBuilder();
builder.append("some existing text");

int expectedAdditional = 30;
builder.ensureCapacity(builder.length() + expectedAdditional);
~~~

This calculation clearly expresses the total requirement: current content plus expected additions.

## 6. ensureCapacity does not pre-populate elements

A common mistake is calling ensureCapacity(100) and then thinking the builder already has 100 characters. In fact, the method only ensures the container can hold at least 100 UTF-16 units; content remains unchanged.

~~~java
StringBuilder builder = new StringBuilder("Hi");

builder.ensureCapacity(100);

System.out.println(builder.length());   // 2
System.out.println(builder.capacity()); // ít nhất 100
System.out.println(builder.toString()); // Hi
~~~

If you want to change length, use append/insert or setLength. If you only want to prepare capacity before adding data, use ensureCapacity.

Nor should you use ensureCapacity as a way to create a string pre-filled with blank characters. Capacity is storage space, not content. Positions not yet within length cannot be accessed as valid characters of the builder.

## 7. Example: building a report line with estimated capacity

Suppose a program builds an info line from username, status, and group ID. We can estimate the output length and ensure capacity before appending.

~~~java
public final class ReportLine {
    public static String build(
            String user,
            boolean active,
            int groupId) {

        int userLength = user == null ? 4 : user.length();
        int expectedLength =
                "user=".length() + userLength
                + ", active=".length() + String.valueOf(active).length()
                + ", group=".length() + String.valueOf(groupId).length();

        StringBuilder builder = new StringBuilder();
        builder.ensureCapacity(expectedLength);

        builder.append("user=");
        builder.append(user);
        builder.append(", active=");
        builder.append(active);
        builder.append(", group=");
        builder.append(groupId);

        return builder.toString();
    }

    public static void main(String[] args) {
        System.out.println(build("Lan", true, 12));
    }
}
~~~

This is a simple estimate for illustration. If data can be very long or untrusted, limit input sizes and check additions to avoid requesting unreasonable capacity.

It is not necessary to call ensureCapacity in every string-building method. If a builder only joins a few small pieces, the default capacity is usually enough and the extra call provides no noticeable benefit. Pre-estimation is more useful in large loops or when the result size is relatively well known.

## 8. How capacity grows is an implementation detail

When content exceeds current capacity, StringBuilder must have enough space to continue appending or inserting. The API guarantees the builder meets the demand, but does not mandate a fixed capacity growth formula across all JVM versions.

Some implementations may grow by a formula based on old capacity and new demand; other implementations may vary depending on internal storage. Therefore:

- Do not write logic depending on capacity doubling.
- Do not assume ensureCapacity(40) makes capacity equal to exactly 40.
- Do not use capacity to deduce the exact number of bytes on the heap.
- Rely only on the contract: after a successful call, capacity meets the requested minimum.

If you need to know whether the builder already satisfies a storage threshold, read capacity after the call. There is no need to inspect capacity on every append in business code.

## 9. setLength changes content, not just capacity

`setLength(newLength)` sets the content length. If newLength is less than current length, the tail is truncated. If newLength is greater, the builder is appended with NUL characters of numeric value 0 up to the new length.

~~~java
StringBuilder builder = new StringBuilder("Java");

builder.setLength(2);
System.out.println(builder.toString()); // Ja

builder.setLength(5);
System.out.println(builder.length());   // 5
System.out.println((int) builder.charAt(4)); // 0
~~~

`setLength()` can increase length, but it is not a substitute for ensureCapacity. When increasing length, the builder also needs sufficient capacity; the implementation will ensure that. If you want to only prepare empty space without yet changing content, use ensureCapacity.

Do not use setLength to create blank space and then assume the new positions already contain valid data. Extended positions contain NUL characters; if other content is wanted, overwrite them with setCharAt or append/insert by design.

## 10. Deleting content does not necessarily reclaim capacity

When deleting a slice, length decreases. Capacity may remain unchanged for reuse in the next content-building pass.

~~~java
StringBuilder builder = new StringBuilder(128);
builder.append("a long temporary report");

builder.setLength(0);

System.out.println(builder.length());   // 0
System.out.println(builder.capacity()); // vẫn có thể là 128
~~~

Setting length to 0 is a way to reuse a builder within the same execution flow when appropriate. It does not mean the buffer is shrunk or memory is immediately returned to the JVM.

If a builder once held very large data and is then kept long-term, the large capacity can cause it to continue holding that storage. Consider dropping the builder reference or using `trimToSize()` when capacity really needs to be reduced. Shrinking may require allocation and copying; do not call trimToSize in a hot loop after every deletion.

## 11. trimToSize and ensureCapacity serve two opposite goals

`ensureCapacity(n)` ensures enough space for expected content. `trimToSize()` suggests shrinking excess storage; the API does not promise the new capacity will equal length exactly.

| API | Goal | When to consider |
| --- | --- | --- |
| `ensureCapacity(n)` | Prepare capacity of at least n | Before appending a large estimated amount of data |
| `trimToSize()` | Suggest shrinking excess capacity | After a large data-building phase, when the builder will be kept long-term |
| `setLength(0)` | Clear logical content | Reusing a builder without creating a new object |

You should not call ensureCapacity and trimToSize alternately in rapid succession. If every iteration shrinks and then grows again, the program may create unnecessary allocations and copies.

For a local builder that only exists inside a method and is then converted to a String, trimToSize is usually unnecessary. Let the object lifecycle end naturally after finishing its work.

## 12. length and capacity are measured in UTF-16 units

StringBuilder stores content according to the Java string model. length and capacity are expressed in the number of UTF-16 char units, not the number of Unicode code points, grapheme clusters, or bytes.

A character outside the Basic Multilingual Plane typically requires two char units (a surrogate pair). Therefore, one user-visible character can increase length by 2.

~~~java
StringBuilder builder = new StringBuilder();
builder.appendCodePoint(0x1F600);

System.out.println(builder.length()); // 2 đơn vị UTF-16
System.out.println(Character.codePointCount(
        builder, 0, builder.length())); // 1 code point
~~~

`appendCodePoint(int)` and `Character.codePointCount(...)` have existed since Java 5. The example illustrates the difference between UTF-16 units and code points. It does not mean capacity is the physical byte count of the buffer; internal storage may vary across JDK versions.

If business requirements limit the number of user-visible characters, do not use length as a direct measure. Count code points or grapheme clusters according to display requirements.

## 13. Estimating capacity from input data

You can calculate needed capacity in advance when the components to append are known:

~~~java
String prefix = "user=";
String user = "linh";
String separator = ", active=";
String state = "true";

int expectedLength =
        prefix.length()
        + user.length()
        + separator.length()
        + state.length();

StringBuilder builder = new StringBuilder(expectedLength);
builder.append(prefix);
builder.append(user);
builder.append(separator);
builder.append(state);

System.out.println(builder.length() == expectedLength); // true
~~~

Estimating from the length of each component avoids underestimating due to separators or prefixes. If part of the content is dynamically generated, a reasonable margin can be added.

With external input, set size limits to avoid overly large allocations. If summing lengths risks integer overflow on very large data, check bounds before creating the builder. Do not let user input request a huge capacity without a bounding policy.

## 14. Using ensureCapacity in a loop

If the number of elements and average length are known, you can estimate output size before looping:

~~~java
String[] names = { "An", "Binh", "Chi", "Dung" };

StringBuilder builder = new StringBuilder();
builder.ensureCapacity(names.length * 12);

for (int i = 0; i < names.length; i++) {
    if (i > 0) {
        builder.append(", ");
    }
    builder.append(names[i]);
}

System.out.println(builder.toString());
~~~

The estimate in the example assumes each name is no longer than about 10 UTF-16 units plus separators. If actual data is longer, the builder still automatically increases capacity when needed; ensureCapacity just reduces the chance of early expansions.

It does not have to be calculated with absolute precision. A reasonable estimate is usually enough; over-optimizing makes code harder to read and still does not guarantee avoiding every expansion if data exceeds predictions.

## 15. When should you use StringBuilder and when is capacity optimization unnecessary?

StringBuilder is appropriate when:

- Concatenating many fragments in a loop.
- Building text across multiple steps.
- Content changes after creation.
- Wanting to reuse a builder in a processing scope with a clear lifecycle.
- Being able to estimate output size beforehand to call the capacity constructor or ensureCapacity.

Capacity optimization is unnecessary when:

- Only joining a few short strings.
- The builder holds only a small amount of data.
- There is no evidence that buffer expansion is a bottleneck.
- Computing capacity is more complex than the allocation cost it could save.

In modern Java, the compiler and runtime can optimize some string concatenation expressions using the `+` operator. Therefore, do not conclude StringBuilder is always faster in all situations. For repeated concatenation in a loop, a builder is usually the clear choice; for short concatenation expressions, using `+` is usually easier to read and can be optimized by the compiler.

## 16. StringBuilder is not synchronized across threads

StringBuilder is mutable and does not synchronize its operations. Do not share one instance across multiple threads modifying content concurrently without proper protection.

A simple pattern is creating a local builder inside the method:

~~~java
public String createMessage(String user) {
    StringBuilder builder = new StringBuilder(64);
    builder.append("Hello, ");
    builder.append(user);
    builder.append("!");
    return builder.toString();
}
~~~

Each call has its own builder so multiple threads do not modify the same buffer simultaneously. If data needs to be shared, usually convert the result to an immutable String and publish it through an appropriate synchronization mechanism.

Do not use ensureCapacity as a thread-safety measure. It only manages capacity; it does not lock the builder and does not make concurrent append/insert operations safe.

## 17. Common mistakes

| Mistake | Consequence | Correct understanding |
| --- | --- | --- |
| Thinking length equals capacity | Confusing content with capacity | length is content; capacity is current storage capacity |
| Calling ensureCapacity and expecting length to increase | Content does not change | Use append, insert, or setLength to change length |
| Passing the number of elements to add instead of total capacity | Under-reserving space | Compute current length plus expected additions |
| Assuming capacity after ensureCapacity equals the exact argument | Implementation-dependent | Only rely on the guarantee of at least that capacity |
| Relying on a specific buffer growth formula | May break on another JDK | The growth algorithm is not an API contract |
| Thinking capacity is a byte count | Wrong memory estimates | The API counts in UTF-16 char units |
| Thinking length is the number of visible characters | Wrong with surrogate pairs and Unicode sequences | Use code points/graphemes when appropriate |
| Clearing content and expecting capacity to drop automatically | The builder still retains allocated capacity | Use trimToSize thoughtfully or discard the object |
| Calling trimToSize repeatedly | Increases allocations and copying | Only shrink when justified by lifecycle/memory |
| Using setLength to reserve empty space | New content is NUL, not desired data | Use ensureCapacity to pre-reserve capacity |
| Sharing a mutable builder across threads | Race conditions and corrupted content | Use separate builders or synchronization |
| Letting arbitrary input decide capacity | Can allocate excessively large memory | Bound inputs and validate sizes |

## 18. Practice exercises

A service creates an order description string from order ID, customer name, item count, and status. The result has the form:

`order=OD-102, customer=Lan, items=3, active=true`

**Questions:**

1. Write code to create the result using StringBuilder.
2. After appending the prefix `order=`, how does length change?
3. If the builder has length 20 and capacity 32, does calling ensureCapacity(40) change the content?
4. If expecting to append 50 more UTF-16 units to a builder of length 20, what minimum capacity should be requested?
5. Why might ensureCapacity(50) not be enough in question 4's scenario?
6. If calling setLength(5) on a builder of length 20, what happens?
7. If calling setLength(25) on a builder of length 20, what do the new positions contain?
8. If appending a code point requiring a surrogate pair, how much does length increase?
9. Why can't capacity be used to calculate the exact byte count of the object?
10. When can trimToSize be useful and why shouldn't it be called after every deletion?

### Suggested answers

1. Create a builder, append each label and value, and then call toString.
2. Length increases by the number of UTF-16 units in the prefix string.
3. No. ensureCapacity only guarantees capacity of at least 40; length and content remain unchanged.
4. At least 70 UTF-16 units.
5. Because 50 is total capacity, whereas the content after appending needs 20 + 50 = 70.
6. Content is truncated to 5 UTF-16 units.
7. The five new positions are filled with NUL characters.
8. Two UTF-16 char units.
9. Capacity is in char units per the API contract; object layout and internal storage depend on the JVM/JDK.
10. When the builder already holds a large capacity and will live long; shrinking may allocate/copy so it should not be repeated frequently.

## 19. Checklist for managing length and capacity

Before optimizing a string-building snippet, check:

1. **Content:** what is the current length and how much data will be added?
2. **Initial capacity:** is the default constructor sufficient for the common case?
3. **Estimation:** can total size be calculated or estimated?
4. **ensureCapacity:** is the argument the minimum total capacity?
5. **Growth:** does the code avoid depending on internal growth formulas?
6. **Mutation:** which operations actually change length?
7. **setLength:** is the presence of NUL characters intentional when expanding?
8. **Unicode:** does the requirement count UTF-16 units, code points, or grapheme clusters?
9. **Memory:** is the builder keeping a large capacity longer than needed?
10. **trim:** is there evidence shrinking is needed and are repeated calls avoided?
11. **Concurrency:** is the builder shared across threads?
12. **Input limits:** could external data cause overly large allocations?
13. **Performance:** was it measured before adding capacity optimization?
14. **Tests:** have empty strings, long content, Unicode, deletion, setLength, and capacity been tested?

`length()` reports the number of existing UTF-16 units; `capacity()` reports current storage capacity; `ensureCapacity(n)` guarantees the builder can hold at least n units without adding content itself. Estimate total capacity from current content plus expected additions, avoid depending on buffer growth algorithms, and optimize only when there is a practical reason. These principles still apply to StringBuilder in modern Java.
