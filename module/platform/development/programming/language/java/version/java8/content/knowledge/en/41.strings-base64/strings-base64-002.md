# StringJoiner, Prefix, Suffix, and Empty Data in Java

**Topic:** Java 8 → Strings and Base64 → StringJoiner, prefix, suffix, and empty data.

**StringJoiner** (`java.util.StringJoiner`) is an API introduced in **Java 8** and still supported in modern Java. It is used to join a sequence of text elements using a **delimiter**, optionally adding a **prefix** at the start and a **suffix** at the end of the result. The most important takeaway of this lesson is not just where commas are placed, but **distinguishing a joiner with no elements yet, a joiner with an added empty string, a joiner with an added null, and a joiner with a custom empty value via setEmptyValue()**.

Core mental model:

~~~text
new StringJoiner(", ", "[", "]")
                 │    │    │
             delimiter prefix suffix

before add()        -> "[]"
add("A")            -> "[A]"
next add("B")       -> "[A, B]"

setEmptyValue("(none)") before add():
before add()        -> "(none)"
after add("A")      -> "[A]"
~~~

**Important note:** `StringJoiner` **does not automatically escape special characters** for CSV, JSON, SQL, or HTML. It simply joins the exact character segments you provide. When input is untrusted or contains the delimiter inside elements themselves, escaping/serialization matching the target format must be handled explicitly.

This lesson uses **Java 17+** for standalone runnable programs for testing convenience. The core APIs `StringJoiner`, `String.join(...)`, and `Collectors.joining(...)` have all existed since Java 8. Where examples use `List.of(...)`, Java 9+ is required; methods like `String.isBlank()` require Java 11+. Content uses only currently applicable knowledge and avoids legacy APIs by default.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Create a `StringJoiner` with a delimiter only, or with delimiter, prefix, and suffix.
2. Distinguish **prefix**, **suffix**, and **delimiter** by insertion position.
3. Explain the `toString()` result when **no elements have been added yet**.
4. Use `setEmptyValue()` when you want to replace the display of a **truly empty joiner**.
5. Distinguish `add("")`, `add(" ")`, `add(null)`, and **not calling add**.
6. Understand why `add("")` causes the joiner to exit the empty state even though the output may look the same as before.
7. Use `length()` and understand that it counts **UTF-16** code units, not element count or visible glyphs.
8. Use `merge(StringJoiner)` with joiners that differ in delimiter, prefix, suffix, or empty state.
9. Know that `StringJoiner` copies the content of passed `CharSequence` values.
10. Choose among `StringJoiner`, `String.join`, and `Collectors.joining`.
11. Handle null, empty strings, and empty lists according to business requirements instead of conflating them.
12. Avoid mistakes with escaping, mutable object changes, and sharing across multiple threads.
13. Write deterministic tests covering important `StringJoiner` edge cases.

## 2. Structural Components

A `StringJoiner` commonly has three configuration parameters:

| Component | Position | Example |
|---|---|---|
| **delimiter** | Between two added elements | `", "` |
| **prefix** | Once before the content | `"["` |
| **suffix** | Once after the content | `"]"` |

Example:

~~~java
StringJoiner joiner =
        new StringJoiner(" | ", "<", ">");

joiner.add("Java");
joiner.add("Kotlin");

System.out.println(joiner);
~~~

Result:

~~~text
<Java | Kotlin>
~~~

`prefix` **does not repeat before each element**. `suffix` **does not repeat after each element**. The delimiter sits **only between elements**, never automatically added at the start or end.

For three elements `A`, `B`, `C`:

~~~text
prefix + A + delimiter + B + delimiter + C + suffix
~~~

With one element there is **no delimiter**; with two elements there is one delimiter; with three elements there are two delimiters.

**Do not confuse the delimiter with a regex separator.** `StringJoiner` inserts the delimiter string literally and does not treat `|`, `.`, `*`, or `?` as patterns.

## 3. The Two Constructors of StringJoiner

Java provides two constructors:

~~~java
new StringJoiner(CharSequence delimiter)
new StringJoiner(
        CharSequence delimiter,
        CharSequence prefix,
        CharSequence suffix)
~~~

### 3.1. Delimiter Only

~~~java
StringJoiner simple = new StringJoiner(", ");
simple.add("red").add("green").add("blue");

System.out.println(simple.toString());
~~~

Stdout:

~~~text
red, green, blue
~~~

No prefix or suffix is configured; by default, both behave equivalently to **empty strings**.

### 3.2. With Delimiter, Prefix, and Suffix

~~~java
StringJoiner wrapped =
        new StringJoiner(", ", "[", "]");

wrapped.add("red").add("green").add("blue");

System.out.println(wrapped);
~~~

Stdout:

~~~text
[red, green, blue]
~~~

**The constructor parameter order is `delimiter, prefix, suffix`.** A common mistake is thinking the first parameter is the prefix as in some other formatting APIs.

### 3.3. Parameters Can Be Any CharSequence

`CharSequence` can be `String`, `StringBuilder`, or another implementation. `StringJoiner` copies the character representation of delimiter/prefix/suffix at construction time. Subsequent mutations to input `StringBuilder` instances **do not modify the configuration stored inside the joiner**.

### 3.4. Constructor Parameters Must Not Be Null

`delimiter`, `prefix`, and `suffix` passed to the respective constructor must be non-null. Otherwise, the constructor throws **NullPointerException**.

**Distinction:** `add(null)` has separate behavior—it **does not throw NullPointerException**, and instead appends the literal `"null"` per the API contract.

## 4. Basic Demo: Prefix, Suffix, Delimiter, and Chaining

Save as **StringJoinerBasicsDemo.java**:

~~~java
import java.util.StringJoiner;

public class StringJoinerBasicsDemo {
    public static void main(String[] args) {
        StringJoiner joiner =
                new StringJoiner(" | ", "[", "]");

        System.out.println("initial=" + joiner);
        System.out.println("initialLength=" + joiner.length());

        joiner.setEmptyValue("(none)");

        System.out.println("empty=" + joiner);
        System.out.println("emptyLength=" + joiner.length());

        joiner.add("Java").add("Kotlin");

        System.out.println("joined=" + joiner);
        System.out.println("joinedLength=" + joiner.length());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StringJoinerBasicsDemo.java
java StringJoinerBasicsDemo
~~~

**Stdout:**

~~~text
initial=[]
initialLength=2
empty=(none)
emptyLength=6
joined=[Java | Kotlin]
joinedLength=15
~~~

**Step-by-step explanation:**

1. Before any `add` call, `toString()` returns `prefix + suffix` by default, which here is `"[]"`.
2. Initial `length()` is 2, matching the length of `"[]"`.
3. `setEmptyValue("(none)")` replaces the **display when nothing has been added yet**, without modifying the configured prefix/suffix.
4. Before adding, `toString()` and `length()` reflect `"(none)"`.
5. After adding `Java` and `Kotlin`, `setEmptyValue` is no longer used to build the current string.
6. The string `[Java | Kotlin]` has 15 UTF-16 units: `[` (1), `Java` (4), ` | ` (3), `Kotlin` (6), `]` (1).
7. `add(...)` returns **the joiner itself**, allowing chained calls like `.add("A").add("B")`.

This is a single-threaded program; output does not depend on thread scheduling or external data.

## 5. The Empty State of StringJoiner

**Empty as defined by StringJoiner** does not mean **the resulting string contains zero characters**.

A `StringJoiner` is considered empty if:

- **`add()` has never been called.**
- And **no non-empty StringJoiner has been merged** into it.

A joiner with zero elements may display `"[]"`, `"{}"`, `"(none)"`, or `""` depending on prefix/suffix and `setEmptyValue`. It is still an empty joiner in internal state.

### 5.1. Without Prefix/Suffix

~~~java
new StringJoiner(",").toString()
~~~

Produces the **empty string** `""` when no elements have been added.

### 5.2. With Prefix/Suffix

~~~java
new StringJoiner(",", "{", "}").toString()
~~~

Produces `"{}"` when no elements have been added.

### 5.3. With setEmptyValue

~~~java
new StringJoiner(",", "{", "}")
        .setEmptyValue("<empty>")
        .toString()
~~~

Produces `"<empty>"` when no elements have been added.

### 5.4. One Element Is an Empty String

~~~java
new StringJoiner(",", "{", "}")
        .setEmptyValue("<empty>")
        .add("")
        .toString()
~~~

Produces `"{}"`, **not** `"<empty>"`.

This is crucial: **Once `add("")` has been called, the joiner is considered no longer empty**, even though the added content has length 0.

### 5.5. Two Elements Are Empty Strings

~~~java
new StringJoiner(",", "{", "}")
        .add("")
        .add("")
        .toString()
~~~

Produces `"{,}"`. The delimiter appears **between the two elements** even though both elements are empty strings.

**Therefore, you cannot use `toString().isEmpty()` or compare against `"{}"` to reliably deduce whether anything has been added to the joiner.** `StringJoiner` does not expose a public `isEmpty()` method for this state; if business logic needs the element count, track the count separately.

## 6. Table of Easily Confused Empty Cases

Assume we start with:

~~~java
StringJoiner j =
        new StringJoiner(",", "{", "}")
                .setEmptyValue("<empty>");
~~~

| Action | Returned String | Is Joiner Still in Empty State? |
|---|---|---|
| Not added yet | `<empty>` | Yes |
| `j.add("")` | `{}` | No |
| Add `""` a second time | `{,}` | No |
| Add `(CharSequence) null` | `{,,null}` | No |
| `j.setEmptyValue("OTHER")` after adds | Still `{,,null}` | No |
| Create a new joiner with the same config | `<empty>` | Yes |

**An empty string `""`, a single-space string `" "`, a Java `null` value, and having no elements are four distinct situations.** Do not collapse them into one form before understanding the business contract.

### 6.1. `add(" ")` Differs from `add("")`

`add(" ")` adds one space character. With `{}` wrappers it renders as `{ }`, length 3. `add("")` renders as `{}`, length 2, yet both mark that an element has been added.

### 6.2. `add(null)` Differs from `add("null")` in Input, but Matches in Output String

Per the API, `add(null)` appends the exact characters `"null"`. Once joined, you cannot distinguish a value that was actually the string `"null"` from a stringified null value without keeping metadata outside the joiner.

If null means "no data," choose a **null policy** before calling `add`, such as filtering it out or converting it to an explicit marker.

## 7. Complete Demo: No Elements, Empty Strings, and Null

Save as **StringJoinerEmptyStateDemo.java**:

~~~java
import java.util.StringJoiner;

public class StringJoinerEmptyStateDemo {
    public static void main(String[] args) {
        StringJoiner j =
                new StringJoiner(",", "{", "}")
                        .setEmptyValue("<empty>");

        System.out.println("state0=" + j);

        j.add("");
        System.out.println("state1=" + j);

        j.add("");
        System.out.println("state2=" + j);

        j.add((CharSequence) null);
        System.out.println("state3=" + j);

        j.setEmptyValue("OTHER");
        System.out.println("afterSetEmptyValue=" + j);

        StringJoiner plain = new StringJoiner(",");
        System.out.println("plainLength=" + plain.length());

        plain.add("");
        System.out.println("plainAfterOneEmpty="
                + plain.toString().isEmpty());

        plain.add("");
        System.out.println("plainAfterTwoEmpty=" + plain);
    }
}
~~~

~~~bash
javac -encoding UTF-8 StringJoinerEmptyStateDemo.java
java StringJoinerEmptyStateDemo
~~~

**Stdout:**

~~~text
state0=<empty>
state1={}
state2={,}
state3={,,null}
afterSetEmptyValue={,,null}
plainLength=0
plainAfterOneEmpty=true
plainAfterTwoEmpty=,
~~~

**Explanation:**

- `state0` uses `setEmptyValue` because no `add` has happened yet.
- `state1` is the result of **one empty-string element**, so `emptyValue` is no longer used.
- `state2` has two elements, so one comma appears even though both contents are empty.
- `state3` appends the text `"null"` per the `add(null)` contract.
- Calling `setEmptyValue` after adding **does not replace the current string**.
- For a joiner without prefix/suffix, both the **initial state** and **one `""` element** produce `""`; however, after adding a second element, the delimiter appears.

**Note:** Casting `(CharSequence) null` is not strictly required here, but clearly conveys the `add(CharSequence)` overload and the null value being passed.

## 8. setEmptyValue(): When and Why?

Signature:

~~~java
public StringJoiner setEmptyValue(CharSequence emptyValue)
~~~

**Meaning:** Configures the replacement string used when **no elements have been added yet**, according to `StringJoiner`'s empty state.

### 8.1. Using It for Lists with No Data

Suppose an application wants to display:

- Users present: `[Lan, Mai]`.
- No users: `(no users)`.

You can use:

~~~java
StringJoiner names =
        new StringJoiner(", ", "[", "]")
                .setEmptyValue("(no users)");
~~~

Call `names.add(name)` only for accepted items. If the list is empty, the result is the marker. If there is one empty-string name, the joiner is **no longer empty**, so the result is `[]`, not the marker.

### 8.2. Setting emptyValue After Adding?

The contract allows calling `setEmptyValue(...)` at various times, but **it is used only when the joiner is empty**. Once elements have been added, `setEmptyValue` does not affect the current `toString()`. `StringJoiner` provides no public reset/clear method to return to the pre-add state.

**If you want to start a new group of data, create a new StringJoiner.** Do not rely on changing `emptyValue` to erase previous elements.

### 8.3. Does emptyValue Replace Prefix/Suffix?

**Yes, but only for empty output.** Before any add, it replaces the entire default `prefix + suffix` string; after adding, the originally configured prefix and suffix are used as normal.

Example:

~~~text
prefix = "["
suffix = "]"
emptyValue = "EMPTY"

before add     => EMPTY
add("A")       => [A]
add("")        => []
~~~

**It does not automatically output `"[EMPTY]"`**; `setEmptyValue` does not simply insert an element between prefix and suffix.

### 8.4. Null emptyValue

`setEmptyValue(null)` throws **NullPointerException**. If you want to display the four characters `"null"`, pass the literal `"null"`—though you should consider a clearer marker to avoid confusion with valid data.

## 9. null in StringJoiner and String.join

`StringJoiner.add(CharSequence)` has a specific contract: when `newElement == null`, it adds the **string `"null"`**.

Example:

~~~java
StringJoiner values = new StringJoiner(", ");
values.add("A").add(null).add("B");

System.out.println(values);
~~~

Result:

~~~text
A, null, B
~~~

**`String.join` handles null elements similarly**: it adds `"null"`. However, a null **delimiter** or a null varargs/Iterable container passed to `String.join` results in `NullPointerException`, per the method contract.

### 9.1. Null Policies Before Joining

Three common policies:

1. **Explicit placeholder:** null → `"(missing)"`.
2. **Skip:** do not add null elements.
3. **Reject:** `Objects.requireNonNull(value)` or business validation.

**Do not assume `"null"` is a safe way to serialize data**: it cannot distinguish a Java null from the literal `"null"` in data.

### 9.2. Skipping Nulls When a Stream May Contain Null

~~~java
List<String> inputs =
        Arrays.asList("A", null, "B");

String result = inputs.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.joining(", "));

// result is "A, B".
~~~

This snippet requires importing `List`, `Arrays`, `Objects`, `Collectors`.

**Important:** `List.of("A", null, "B")` throws `NullPointerException` at list creation time (Java 9+), so when you need a fixture containing null, use `Arrays.asList(...)` or a suitable collection.

### 9.3. Empty Strings Are Not Null

`Objects::nonNull` **does not filter out** `""`. If business logic wants to exclude empty strings as well, add a predicate such as `!s.isEmpty()`; if you want to exclude whitespace-only strings, you can use `!s.isBlank()` on Java 11+.

**Do not automatically trim/filter all whitespace if whitespace is meaningful data**, such as filenames, token codes, or formats where spaces are significant.

## 10. Complete Demo: Three Null Policies

Save as **StringJoinerNullPolicyDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;
import java.util.stream.Collectors;

public class StringJoinerNullPolicyDemo {
    public static void main(String[] args) {
        List<String> input =
                Arrays.asList("A", null, "", "B");

        StringJoiner literal =
                new StringJoiner("|", "[", "]");

        input.forEach(literal::add);

        System.out.println("literal=" + literal);

        String skipped = input.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.joining("|", "[", "]"));

        System.out.println("skipNull=" + skipped);

        String skipBlank = input.stream()
                .filter(Objects::nonNull)
                .filter(s -> !s.isBlank())
                .collect(Collectors.joining("|", "[", "]"));

        System.out.println("skipBlank=" + skipBlank);

        String withMarker = input.stream()
                .map(s -> s == null ? "(missing)" : s)
                .collect(Collectors.joining("|", "[", "]"));

        System.out.println("marker=" + withMarker);

        System.out.println("stringJoin="
                + String.join("|", input));
    }
}
~~~

~~~bash
javac -encoding UTF-8 StringJoinerNullPolicyDemo.java
java StringJoinerNullPolicyDemo
~~~

**Stdout:**

~~~text
literal=[A|null||B]
skipNull=[A||B]
skipBlank=[A|B]
marker=[A|(missing)||B]
stringJoin=A|null||B
~~~

**Explanation:**

- `literal`: keeps all elements; null becomes `"null"`, `""` creates an empty gap between two delimiters.
- `skipNull`: drops null while keeping the empty-string element, producing `||`.
- `skipBlank`: drops null and blank strings (including `""`), leaving `A|B`.
- `marker`: null is represented explicitly.
- `String.join` has no prefix/suffix and still converts null elements into `"null"`.

**Observation:** No single option fits every application. Define your null/empty policy at the data layer before building display strings.

## 11. merge(StringJoiner): Merging Content from Another Joiner

Signature:

~~~java
public StringJoiner merge(StringJoiner other)
~~~

`merge(other)` brings the **content** of `other` into the current joiner **without bringing over the prefix/suffix of `other`**. If `other` is empty as defined by `StringJoiner`, `merge` **does not modify** the receiving joiner.

Example:

~~~java
StringJoiner left =
        new StringJoiner(",", "[", "]");

StringJoiner right =
        new StringJoiner("|", "<", ">")
                .add("X").add("Y");

left.add("A").merge(right).add("B");

System.out.println(left);
System.out.println(right);
~~~

Result:

~~~text
[A,X|Y,B]
<X|Y>
~~~

### 11.1. Does a Different Delimiter Matter?

**It affects the string inside the merged part.** Per the `merge` contract, if `other` has a different delimiter, the elements of `other` are joined using **`other`'s delimiter**, and that entire content is added to the receiving joiner as **a single element**.

Thus `X|Y` appears intact as one item when merged into a joiner using `,`.

**`merge` does not convert each item's delimiter in `other` into the receiver's delimiter.** If you want all elements to share the same delimiter, store the data in a list first and create a new joiner with a uniform configuration.

### 11.2. Source Prefix/Suffix Are Discarded

If `other` is `<X|Y>` while the receiver result is `[A,X|Y,B]`, the `<` and `>` characters of the source are not inserted. The receiver continues to use its own `[` prefix and `]` suffix.

### 11.3. Is the Source Cleared After Merge?

No. `merge` is not an ownership transfer that empties the donor; the donor retains the elements added to it. In the example above, `right.toString()` remains `<X|Y>`.

### 11.4. Merging an Empty Joiner

~~~java
StringJoiner receiver =
        new StringJoiner(",", "[", "]")
                .setEmptyValue("NONE");

StringJoiner empty =
        new StringJoiner("|", "<", ">")
                .setEmptyValue("DONOR-EMPTY");

receiver.merge(empty);

// receiver still displays "NONE".
~~~

The donor's `emptyValue` **is not merged into the receiver**. Since the donor is still empty, the merge operation does not change the receiver.

### 11.5. Merging a Donor That Added an Empty String

~~~java
StringJoiner receiver =
        new StringJoiner(",", "[", "]")
                .setEmptyValue("NONE");

StringJoiner donor =
        new StringJoiner("|").add("");

receiver.merge(donor);

// receiver displays "[]", no longer "NONE".
~~~

**The donor called `add("")`, so it is not considered empty** even though its character content has length 0. Merging this donor takes the receiver out of its empty state. This is an edge case that is very easy to miss.

### 11.6. merge(null)

`merge(null)` throws **NullPointerException**. If the input might be null, check before merging or establish a clear policy.

## 12. Complete Demo: Merging Empty Joiners and Different Delimiters

Save as **StringJoinerMergeDemo.java**:

~~~java
import java.util.StringJoiner;

public class StringJoinerMergeDemo {
    public static void main(String[] args) {
        StringJoiner receiver =
                new StringJoiner(" / ", "[", "]")
                        .setEmptyValue("<none>");

        StringJoiner vacant =
                new StringJoiner("|", "{", "}")
                        .setEmptyValue("<other-empty>");

        receiver.merge(vacant);

        System.out.println("mergeVacant=" + receiver);

        StringJoiner donor =
                new StringJoiner("|", "<", ">")
                        .add("x").add("y");

        receiver.add("head").merge(donor).add("tail");

        System.out.println("mergeNonempty=" + receiver);
        System.out.println("donor=" + donor);

        StringJoiner emptySource =
                new StringJoiner(";").add("");

        StringJoiner target =
                new StringJoiner(",", "[", "]")
                        .setEmptyValue("NONE");

        target.merge(emptySource);

        System.out.println("mergeEmptyElement=" + target);
        System.out.println("mergeEmptyElementLength="
                + target.length());
    }
}
~~~

~~~bash
javac -encoding UTF-8 StringJoinerMergeDemo.java
java StringJoinerMergeDemo
~~~

**Stdout:**

~~~text
mergeVacant=<none>
mergeNonempty=[head / x|y / tail]
donor=<x|y>
mergeEmptyElement=[]
mergeEmptyElementLength=2
~~~

**Explanation:**

1. `vacant` has never been added to, so `merge(vacant)` is a no-op, ignoring `"<other-empty>"` as well.
2. The donor keeps `x|y` inside, while the receiver uses `" / "`.
3. The donor's `< >` prefix/suffix do not appear in the receiver.
4. The donor still retains `<x|y>` after the merge.
5. `emptySource.add("")` makes the donor **non-empty**. Merging it moves `target` from displaying `"NONE"` to `"[]"`.
6. `length()` measures the length of the actual string `"[]"`, which is 2.

**Do not infer from the displayed string `[]` that the joiner never received data.** Here it received an empty element via merge.

## 13. StringJoiner Copies CharSequence Content

Constructor parameters and `setEmptyValue` are copied into character representations. `add(CharSequence)` also adds a **copy of the element's content** at the time of adding, rather than keeping a live reference that updates when a `StringBuilder` changes later.

Example:

~~~java
StringBuilder builder = new StringBuilder("A");

StringJoiner joiner = new StringJoiner(",");
joiner.add(builder);

builder.append("!");

System.out.println(joiner); // "A", not "A!".
~~~

### 13.1. Mutable Delimiter/Prefix/Suffix

~~~java
StringBuilder delimiter = new StringBuilder("/");
StringBuilder prefix = new StringBuilder("<");
StringBuilder suffix = new StringBuilder(">");

StringJoiner joiner =
        new StringJoiner(delimiter, prefix, suffix);

delimiter.append("!");
prefix.append("!");
suffix.append("!");

joiner.add("A").add("B");

// joiner is "<A/B>", not "<!A/!B>!".
~~~

**This does not mean StringJoiner is immutable.** The joiner itself is still a mutable object: calling `add`, `merge`, or `setEmptyValue` can change the representation it returns. Only the **input CharSequence values are copied**, avoiding dependence on later modifications to those source objects.

### 13.2. toString() Does Not Freeze the Joiner

~~~java
StringJoiner j = new StringJoiner(",", "[", "]");
j.add("A");

String snapshot = j.toString();

j.add("B");

// snapshot is still "[A]"
// j.toString() is "[A,B]"
~~~

`toString()` returns an immutable `String` at the moment of the call. The joiner can still be updated, and a subsequent `toString()` returns a different result.

## 14. Complete Demo: CharSequence Copies and Mutable State

Save as **StringJoinerCopyDemo.java**:

~~~java
import java.util.StringJoiner;

public class StringJoinerCopyDemo {
    public static void main(String[] args) {
        StringBuilder delimiter = new StringBuilder("/");
        StringBuilder prefix = new StringBuilder("<");
        StringBuilder suffix = new StringBuilder(">");

        StringJoiner joiner =
                new StringJoiner(delimiter, prefix, suffix);

        delimiter.append("!");
        prefix.append("!");
        suffix.append("!");

        StringBuilder element = new StringBuilder("A");

        joiner.add(element);
        element.append("!");

        joiner.add("B");

        System.out.println("copied=" + joiner);

        String firstString = joiner.toString();

        joiner.add("C");

        System.out.println("snapshot=" + firstString);
        System.out.println("current=" + joiner);
    }
}
~~~

~~~bash
javac -encoding UTF-8 StringJoinerCopyDemo.java
java StringJoinerCopyDemo
~~~

**Stdout:**

~~~text
copied=<A/B>
snapshot=<A/B>
current=<A/B/C>
~~~

All three configuration `StringBuilder`s and the element `StringBuilder` were mutated after construction/addition. The joiner still shows the contents copied at the respective times. However, the joiner can still accept `add("C")`, so the new result differs from the `String` obtained earlier.

## 15. What Length Does length() Measure?

`StringJoiner.length()` returns an `int` equal to the length of the current string representation, **equivalent to `toString().length()`**.

This includes:

- `prefix` and `suffix` once at least one element exists.
- The delimiters inserted between elements.
- The contents of the elements.
- Or `emptyValue` when the joiner has no elements and `emptyValue` has been configured.

**It is not:** the number of added elements, the word count, the terminal display width, or the number of user-perceived Unicode characters.

### 15.1. Length When Empty

~~~java
StringJoiner j =
        new StringJoiner(",", "[", "]");

System.out.println(j.length()); // 2

j.setEmptyValue("EMPTY");

System.out.println(j.length()); // 5
~~~

### 15.2. Length When Adding an Empty String

~~~java
StringJoiner j =
        new StringJoiner(",", "[", "]")
                .setEmptyValue("EMPTY");

j.add("");

System.out.println(j.length()); // 2
~~~

`EMPTY` is no longer used after `add`. The result `"[]"` has length 2.

### 15.3. Length and Unicode Supplementary Characters

Java `String.length()` measures **UTF-16 code units**. A Unicode supplementary character can occupy two `char` code units.

~~~java
StringJoiner j =
        new StringJoiner("/", "[", "]");
j.add("\uD83C\uDFAF");

String value = j.toString();

System.out.println("utf16=" + j.length());
System.out.println("codePoints="
        + value.codePointCount(0, value.length()));
~~~

For a string containing `[` + one emoji + `]`, stdout:

~~~text
utf16=4
codePoints=3
~~~

**Warning:** Code points do not always equal the number of grapheme clusters visible to the human eye: composite emojis can consist of multiple code points. If UI width limits are required, use a measurement matching the display target, not just `StringJoiner.length()`.

### 15.4. Do Not Use length() to Count Entries

Two empty elements with delimiter `","` produce length 1; one `"A"` element without wrappers also has length 1. From `length()`, you cannot deduce how many elements were added.

## 16. How Do String.join, StringJoiner, and Collectors.joining Differ?

All three are current APIs available since Java 8, with different levels of control.

| Requirement | `String.join` | `StringJoiner` | `Collectors.joining` |
|---|---|---|---|
| Join multiple strings with a delimiter | Yes | Yes | Yes |
| Direct prefix/suffix | No | Yes | Yes, three-parameter overload |
| Custom emptyValue | No | **Yes** | No emptyValue parameter in standard joining |
| Add elements incrementally | Requires a collection/array | **Yes, add** | Via Stream |
| Merge results from another joiner | No | **Yes, merge** | Collector manages combiner |
| Direct return type | String | Mutable StringJoiner → toString | String |
| Use when a Stream already exists | Possible with Iterable | Possible | **Very well suited** |

### 16.1. String.join

~~~java
String result =
        String.join(", ", "A", "B", "C");

// "A, B, C"
~~~

Has overloads taking `CharSequence...` varargs and `Iterable<? extends CharSequence>`.

**`String.join` has no prefix/suffix parameters.** If wrappers are needed, use `StringJoiner` or `Collectors.joining`.

### 16.2. StringJoiner

~~~java
StringJoiner result =
        new StringJoiner(", ", "[", "]")
                .add("A").add("B").add("C");

// result.toString() is "[A, B, C]".
~~~

Use when **building a list element by element**, or when special handling for emptiness via `setEmptyValue` is needed.

### 16.3. Collectors.joining

~~~java
String result = List.of("A", "B", "C")
        .stream()
        .collect(Collectors.joining(", ", "[", "]"));

// "[A, B, C]"
~~~

This is a Java 17+ snippet requiring imports for `List` and `Collectors`.

Use when data is already in a Stream pipeline and you want a `String` result. For a source with an encounter order, the collector joins in encounter order. If the source is unordered, do not expect stable string order without applying explicit ordering.

### 16.4. Empty Streams and Prefix/Suffix

~~~java
List.<String>of()
        .stream()
        .collect(Collectors.joining(", ", "[", "]"))
~~~

Produces `"[]"`. Standard `Collectors.joining` has no overload taking `emptyValue`, so if a special empty string is required, build a `StringJoiner` directly or write a custom collector obeying the contract.

**Do not write `Collectors.joining(...).setEmptyValue(...)`**: `Collectors.joining` returns a `Collector`, not a `StringJoiner`.

## 17. Complete Demo: String.join and Collectors.joining

Save as **JoiningApisDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.StringJoiner;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class JoiningApisDemo {
    public static void main(String[] args) {
        String direct =
                String.join("|", "A", "B", "C");

        System.out.println("stringJoin=" + direct);

        StringJoiner manual =
                new StringJoiner("|", "<", ">");

        manual.add("A").add("B").add("C");

        System.out.println("joiner=" + manual);

        String collected = List.of(
                "red", "green", "blue")
                .stream()
                .map(String::toUpperCase)
                .collect(Collectors.joining(
                        ", ", "<", ">"));

        System.out.println("collected=" + collected);

        String none = List.<String>of()
                .stream()
                .collect(Collectors.joining(
                        ",", "[", "]"));

        System.out.println("emptyCollected=" + none);

        String withEmptyElement = List.of("", "A")
                .stream()
                .collect(Collectors.joining(
                        ",", "[", "]"));

        System.out.println("emptyElement=" + withEmptyElement);

        String nullElement = String.join(
                "|", Arrays.asList("A", null, "B"));

        System.out.println("nullElement=" + nullElement);
    }
}
~~~

~~~bash
javac -encoding UTF-8 JoiningApisDemo.java
java JoiningApisDemo
~~~

**Stdout:**

~~~text
stringJoin=A|B|C
joiner=<A|B|C>
collected=<RED, GREEN, BLUE>
emptyCollected=[]
emptyElement=[,A]
nullElement=A|null|B
~~~

**Explanation:**

- `String.join` joins directly without wrappers.
- `StringJoiner` adds `< >` prefix/suffix.
- Stream maps to uppercase first, then `Collectors.joining` collects.
- Stream with zero elements produces `"[]"` when prefix/suffix are specified.
- Stream whose first element is `""` produces `[,A]`, unlike an empty stream.
- With a null element, `String.join` uses `"null"` per its contract.

**Compilation note:** `List.of` was introduced in Java 9; the program runs on Java 17+. For projects targeting Java 8 only, replace with `Arrays.asList(...)` or `Collections.emptyList()`.

## 18. Should You Use Collectors.joining with Parallel Streams?

`Collectors.joining` is designed to act as a collector in the Stream API, with an appropriate combiner for intermediate results. With **a source that has an encounter order**, it produces the result in the source's encounter order, even when the pipeline runs in parallel under the collector contract.

Example:

~~~java
List<String> parts =
        List.of("A", "B", "C", "D");

String result = parts.parallelStream()
        .collect(Collectors.joining(","));

// result is "A,B,C,D" for an ordered List source.
~~~

Points to distinguish:

- **The Collector manages merging intermediate containers** according to its contract.
- **This does not mean you can share a single `StringJoiner` yourself and call `add` from multiple unsynchronized threads.**
- If the stream source is unordered or an operation drops encounter order, do not claim output order stays unchanged.
- `parallel()` does not automatically speed up small string-joining tasks; splitting and merging costs can outweigh benefits.

**`StringJoiner` is a mutable object; treat it as task-local state or protect it with synchronization if actually shared.**

## 19. When to Choose StringJoiner Over StringBuilder?

**`StringJoiner`** automatically manages delimiters between elements, prefix/suffix, and `emptyValue`. For a moderately simple list of elements, it avoids logic like:

~~~java
// Manual approach prone to leading/trailing comma bugs.
StringBuilder builder = new StringBuilder("[");

for (String value : values) {
    if (builder.length() > 1) {
        builder.append(",");
    }
    builder.append(value);
}

builder.append("]");
~~~

This is an illustrative snippet where `values` is already declared.

If the prefix is longer than 1 character, the condition `builder.length() > 1` is buggy logic. With `StringJoiner`, delimiter insertion is based on **whether an add has occurred**, not on prefix length.

**`StringBuilder`** remains a current API and is well suited for complex custom formatting logic. Choose it when you need to insert diverse conditional content or formats that do not follow a single uniform delimiter.

### 19.1. Do Not Call toString Repeatedly Inside a Large Loop

A performance anti-pattern:

~~~java
for (String item : items) {
    joiner.add(item);
    String partial = joiner.toString();
    // Performing expensive work with partial on every item.
}
~~~

If you build a String of the entire current content on every iteration, total cost can grow steeply with data size. When only the final output is needed, add all items and call `toString()` once.

### 19.2. StringJoiner Does Not Stream Data to Files

It accumulates characters in memory. For huge datasets, consider writing incrementally to a `Writer`, response stream, or a true streaming API with proper escaping/encoding. `StringJoiner` provides neither streaming output nor backpressure.

## 20. Applied Example: Displaying a Friendly List When Empty

Suppose a page needs:

- Staff list with elements: `[Lan; Mai; Nam]`.
- Without elements: `(no data yet)`.
- Null elements: skip.
- Blank elements: skip **solely due to the display policy of this example**.

Save as **FriendlyListDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.StringJoiner;

public class FriendlyListDemo {
    static String formatNames(List<String> names) {
        StringJoiner joiner =
                new StringJoiner("; ", "[", "]")
                        .setEmptyValue("(no data yet)");

        for (String name : names) {
            if (name != null && !name.isBlank()) {
                joiner.add(name);
            }
        }

        return joiner.toString();
    }

    public static void main(String[] args) {
        System.out.println("many="
                + formatNames(
                        List.of("Lan", "Mai", "Nam")));

        System.out.println("none="
                + formatNames(List.of()));

        System.out.println("filtered="
                + formatNames(Arrays.asList(
                        null, "", " ", "Lan")));
    }
}
~~~

~~~bash
javac -encoding UTF-8 FriendlyListDemo.java
java FriendlyListDemo
~~~

**Stdout:**

~~~text
many=[Lan; Mai; Nam]
none=(no data yet)
filtered=[Lan]
~~~

**Important:** The logic `name != null && !name.isBlank()` is a **business rule** chosen before calling `add`, not an automatic feature of `StringJoiner`. For data where whitespace is meaningful, do not filter like this.

If all entries are filtered out, the joiner still has no adds and uses `emptyValue`. This provides a clear empty-state display to the user.

## 21. Delimiter Inside Data: No Automatic Escaping

Suppose you want CSV:

~~~text
name,comment
"Doe, Jane","hello"
~~~

If you write:

~~~java
new StringJoiner(",")
        .add("Doe, Jane")
        .add("hello");
~~~

The result is:

~~~text
Doe, Jane,hello
~~~

This string is **not guaranteed to represent two valid CSV fields**, because the first field itself contains a comma. `StringJoiner` only inserts the delimiter; it has no knowledge of CSV rules.

Similarly:

- **JSON:** Does not automatically add quotes or escape backslashes/quotes/control characters.
- **SQL:** Does not prevent SQL injection; do not use `StringJoiner` to build queries from untrusted data. Use `PreparedStatement`/parameterized queries.
- **HTML:** Does not escape content for safe HTML insertion.
- **URI:** Does not automatically URL-encode.
- **File/Path:** Does not replace NIO's `Path.resolve(...)`.

### 21.1. Small Example of CSV Quoting

If you need to illustrate joining properly quoted CSV fields, you can use a basic double-quote escaping helper. For real-world data, especially spreadsheet exports, also consider **CSV formula injection** and the target tool's specification.

Save as **CsvJoinerDemo.java**:

~~~java
import java.util.Objects;
import java.util.StringJoiner;

public class CsvJoinerDemo {
    static String quoteCsv(String value) {
        Objects.requireNonNull(value);

        return "\""
                + value.replace("\"", "\"\"")
                + "\"";
    }

    public static void main(String[] args) {
        StringJoiner csv = new StringJoiner(",");

        csv.add(quoteCsv("Doe, Jane"))
                .add(quoteCsv("a\"b"))
                .add(quoteCsv("simple"));

        System.out.println(csv);
    }
}
~~~

~~~bash
javac -encoding UTF-8 CsvJoinerDemo.java
java CsvJoinerDemo
~~~

**Stdout:**

~~~text
"Doe, Jane","a""b","simple"
~~~

**Explanation:** `quoteCsv` surrounds each field with `"` and doubles internal `"` characters per basic CSV double-quote rules. `StringJoiner` only handles joining the **already-escaped** fields with commas.

**Do not treat this short helper as a complete production CSV library**: you need policies for nulls, newlines, encoding, formula injection, untrusted content, and specific CSV dialects. For serious data, use a well-maintained, properly configured CSV library.

### 21.2. StringJoiner Does Not Sanitize Data Either

If an element contains the prefix, suffix, or delimiter, those characters are preserved verbatim. That is the correct behavior for a string-joining API. If the format must remain parseable, apply escaping/serialization at the appropriate layer.

## 22. Null Cases That Throw vs. Do Not Throw

| Call | Result |
|---|---|
| `new StringJoiner(null)` | NullPointerException |
| `new StringJoiner(",", null, "]")` | NullPointerException |
| `new StringJoiner(",", "[", null)` | NullPointerException |
| `joiner.setEmptyValue(null)` | NullPointerException |
| `joiner.add(null)` | Appends literal `"null"` |
| `joiner.merge(null)` | NullPointerException |
| `String.join(null, "A", "B")` | NullPointerException |
| `String.join(",", (CharSequence[]) null)` | NullPointerException |
| `String.join(",", "A", null)` | Appends literal `"null"` |

**Do not conclude from `add(null)` being allowed that every `StringJoiner` API accepts null.** Only certain operations have special semantics for null elements.

### 22.1. Error Unit Tests Must Test the Right Method

A test proving a null delimiter in the constructor fails must call the constructor with null, not `add(null)`. Conversely, a test verifying `add(null)` must assert the string contains `"null"`, not assert a `NullPointerException`.

## 23. Testing Key Contracts with a Standalone Program

No external libraries are required to verify deterministic outcomes.

Save as **StringJoinerContractTest.java**:

~~~java
import java.util.StringJoiner;

public class StringJoinerContractTest {
    static void check(String label, boolean valid) {
        if (!valid) {
            throw new AssertionError(label);
        }
        System.out.println("PASS " + label);
    }

    public static void main(String[] args) {
        StringJoiner a =
                new StringJoiner(",", "[", "]");

        check("default-empty",
                a.toString().equals("[]"));

        a.setEmptyValue("NONE");

        check("custom-empty",
                a.toString().equals("NONE"));

        check("custom-length",
                a.length() == 4);

        a.add("");

        check("added-empty-string",
                a.toString().equals("[]"));

        a.add("");

        check("two-empty-elements",
                a.toString().equals("[,]"));

        a.add(null);

        check("null-element",
                a.toString().equals("[,,null]"));

        StringJoiner donor =
                new StringJoiner("|", "<", ">")
                        .add("X").add("Y");

        StringJoiner receiver =
                new StringJoiner(",", "{", "}");

        receiver.merge(donor);

        check("merge-strips-donor-wrapper",
                receiver.toString().equals("{X|Y}"));

        check("merge-preserves-donor",
                donor.toString().equals("<X|Y>"));

        StringJoiner emptyDonor =
                new StringJoiner(";")
                        .setEmptyValue("EMPTY");

        receiver.merge(emptyDonor);

        check("merge-empty-no-op",
                receiver.toString().equals("{X|Y}"));

        check("length-equals-string-length",
                receiver.length()
                        == receiver.toString().length());

        check("string-join",
                String.join("|", "A", "B")
                        .equals("A|B"));
    }
}
~~~

~~~bash
javac -encoding UTF-8 StringJoinerContractTest.java
java StringJoinerContractTest
~~~

**Stdout:**

~~~text
PASS default-empty
PASS custom-empty
PASS custom-length
PASS added-empty-string
PASS two-empty-elements
PASS null-element
PASS merge-strips-donor-wrapper
PASS merge-preserves-donor
PASS merge-empty-no-op
PASS length-equals-string-length
PASS string-join
~~~

**Explanation:** The assertions verify the difference between empty state and empty element; custom `emptyValue`; null; merge; prefix/suffix; and length. There are no assumptions about thread scheduling, locale, or filesystem.

**Suggested extensions:** Add a test merging a donor that called `add("")`; add tests verifying `setEmptyValue(null)` and `merge(null)` throw `NullPointerException`; add tests verifying copies of mutable `CharSequence` inputs.

## 24. Things StringJoiner Does Not Do Automatically

Do not equate `StringJoiner` with a full formatter or parser.

- **Does not sort:** element order follows `add` call order (or received merged content).
- **Does not deduplicate:** adding `"A"` twice still produces two elements.
- **Does not trim:** `" A "` retains its whitespace.
- **Does not skip null:** null becomes `"null"`.
- **Does not skip empty strings:** `add("")` still adds an element.
- **Does not escape CSV/JSON/HTML/SQL.**
- **Does not validate business IDs or numeric values.**
- **Does not expose a public element count or `isEmpty()`.**
- **Does not provide `remove`, `clear`, or `reset` for added elements.**
- **Does not guarantee thread safety for shared concurrent mutation.**
- **Does not stream directly to files/sockets;** the result is a String built in memory.
- **Does not add newline characters automatically** unless delimiter/prefix/suffix/element contains them.

If you want filtering, sorting, formatting, or escaping logic, perform it **before calling `add`** or use an appropriate pipeline/serializer.

## 25. Output Format Design: Distinguishing "No Data" vs. "Data with Empty Value"

Consider three cases:

~~~text
Case A: No records at all
Case B: One record, field name = ""
Case C: One record, field name = null
~~~

If you use:

~~~java
StringJoiner j =
        new StringJoiner(",", "[", "]")
                .setEmptyValue("NO_DATA");
~~~

then:

| Input | How Added | Output |
|---|---|---|
| A | `add` not called | `NO_DATA` |
| B | `add("")` | `[]` |
| C | `add(null)` | `[null]` |

A display string can **lose data distinctions** if the caller only inspects text. In domain APIs, preserve the **original data structure** such as `List`, `Optional`, or DTOs when full distinction is required. `StringJoiner` fits **presentation**, not as a replacement for a data model.

### 25.1. Why Not Use `"null"` Internally to Mark Null?

Valid data might literally be `"null"`, making the output indistinguishable:

~~~java
joiner.add(null);
joiner.add("null");
~~~

If both turn into the same text, the receiver can no longer tell which was a Java null. For data exchange, use a serializer with explicit types/escaping rather than inventing a protocol on top of `StringJoiner`.

## 26. Performance and Memory Guidelines

`StringJoiner` is suitable for building short-to-medium strings within a single-threaded scope. However:

1. **Every element is copied into internal state**, not kept as a live `CharSequence` reference.
2. **`toString()` creates a String representation** of the current state; calling it repeatedly inside a large update loop can do redundant work.
3. **Continuing to call `add` after `toString()` remains valid**, as `toString` does not close or finalize the joiner.
4. **Do not accumulate unbounded data** if the output is huge and could cause memory pressure.
5. **Do not manually insert delimiters when calling `add`**, because `StringJoiner` does that automatically.
6. **Do not use `parallelStream().forEach(sharedJoiner::add)`** as a safe collector; use `Collectors.joining` or proper synchronization if truly shared.
7. **Do not pick `StringJoiner` to encode JSON/CSV** when the target format involves complex escaping—a proper serializer is far more reliable.
8. **Do not treat `length()` as byte length**; UTF-8 and UTF-16 have different sizes.

If you need to compare performance between `StringJoiner`, `StringBuilder`, and `Collectors.joining`, benchmark with real workloads using JMH. Do not draw conclusions from a tiny loop because JIT compilation and allocations affect the results.

## 27. Common Mistakes

### Mistake 1 — Mixing Up Constructor Parameter Order

**Wrong:** thinking the first parameter is the prefix.

**Right:** `new StringJoiner(delimiter, prefix, suffix)`.

### Mistake 2 — Thinking the Delimiter Appears at the End

`add("A").add("B")` with delimiter `","` yields `"A,B"`, not `"A,B,"`.

### Mistake 3 — Thinking `setEmptyValue` Adds an Element

It only changes the string representation when no elements exist; it does not make the joiner non-empty.

### Mistake 4 — Thinking `add("")` Leaves the State Unchanged

It marks the joiner as having an element; custom `emptyValue` no longer applies.

### Mistake 5 — Thinking `add(null)` Throws an Error

`add(null)` becomes `"null"`; however, null arguments to constructors and `setEmptyValue(null)` throw `NullPointerException`.

### Mistake 6 — Using `length()` to Count Elements

`length()` is the UTF-16 length of the String representation, including delimiters, prefix/suffix, or `emptyValue`.

### Mistake 7 — Thinking `merge` Preserves the Donor's Prefix/Suffix

It strips the donor's wrappers and keeps its content.

### Mistake 8 — Thinking an Empty Donor's Custom `emptyValue` Gets Merged

`merge(emptyDonor)` is a no-op and does not add the donor's `emptyValue`.

### Mistake 9 — Thinking a Donor That Called `add("")` Is Still Empty

It already has an element by API state. Merging it can cause the receiver to lose its custom `emptyValue` even though the contributed string has zero characters.

### Mistake 10 — Thinking Two Joiners with Different Delimiters Normalize All Elements

Donor content using the donor's own delimiter is inserted into the receiver as a single content piece.

### Mistake 11 — Thinking `merge` Clears the Donor

The donor retains all elements added to it.

### Mistake 12 — Thinking `String.join` Supports Prefix/Suffix

It only provides a delimiter; choose `StringJoiner` or the three-parameter `Collectors.joining` overload if wrappers are needed.

### Mistake 13 — Thinking `Collectors.joining` Has `setEmptyValue`

A `Collector` is not a `StringJoiner`; standard overloads do not support a custom `emptyValue`.

### Mistake 14 — Thinking `String.join` Skips Null Elements

It outputs `"null"`, so preprocess if filtering is needed.

### Mistake 15 — Using `List.of("A", null)` in Tests

`List.of` forbids nulls, so an exception occurs before `StringJoiner`/`String.join` is even called.

### Mistake 16 — Thinking `StringJoiner` Escapes CSV/JSON

No; delimiters inside data are kept verbatim, so escaping/serialization is required.

### Mistake 17 — Using StringJoiner to Concatenate User Input into SQL Queries

Do not put unparameterized data into SQL strings; use `PreparedStatement`.

### Mistake 18 — Sharing a Mutable Joiner Across Threads Without Synchronization

There is no thread-safety guarantee for concurrent mutation. Use thread-local state or an appropriate collector/framework.

### Mistake 19 — Concluding StringJoiner Is Always Faster Than StringBuilder

Not guaranteed; performance depends on workload, complexity, and allocations.

### Mistake 20 — Using `toString().isEmpty()` to Infer Nothing Was Added

A joiner without wrappers can have `add("")` called and still produce an empty string.

### Mistake 21 — Counting Displayed Characters with `length()`

`length()` measures UTF-16 code units; a supplementary character can take 2 units.

### Mistake 22 — Calling `setEmptyValue` to Reset a Joiner

It does not remove old elements. To start over, create a new `StringJoiner`.

### Mistake 23 — Manually Calling `.add(",")` Between Elements

The delimiter is inserted automatically; adding a comma adds an element containing a comma, causing extra delimiters.

### Mistake 24 — Not Defining a Null/Blank Policy

Empty data can mean different things depending on the domain. Pick rules before calling `add` rather than silently normalizing.

## 28. Production Checklist for StringJoiner

- [ ] Have delimiter/prefix/suffix and exact constructor parameter order been confirmed?
- [ ] When there are no elements, is the desired output `prefix+suffix` or a custom `emptyValue`?
- [ ] Have you distinguished **no elements** from **one `""` element**?
- [ ] Is a null policy defined: display, skip, placeholder, or reject?
- [ ] Should whitespace-only values be skipped or preserved?
- [ ] If merging, have you verified the donor's delimiter and empty-donor behavior?
- [ ] Are you not expecting the donor's prefix/suffix to appear after a merge?
- [ ] Are you avoiding using `length()` as an element count or byte length?
- [ ] Are you not relying on later mutations to a source `StringBuilder` to update the joiner?
- [ ] Are you avoiding sharing a mutable joiner across multiple unsynchronized writers?
- [ ] If the output is CSV/JSON/HTML/SQL, is a proper format encoder/serializer used?
- [ ] If ordering matters, have you ensured add order or stream encounter order?
- [ ] Are you avoiding assuming a collector on an unordered stream yields deterministic order?
- [ ] Are you avoiding materializing huge strings in memory when a streaming solution exists?
- [ ] Are edge cases thoroughly tested: zero elements, one empty element, two empty elements, null element, different delimiters, empty merge, Unicode?
- [ ] Have you distinguished original Java 8 APIs from Java 9/11/16+ utilities in your code?
- [ ] When displaying user data, are you avoiding treating `StringJoiner` as a substitute for escaping or security validation?

## 29. Practice Exercises

### Exercise 1 — Prefix/Suffix

Create `StringJoiner(" / ", "<", ">")`, add `A`, `B`, `C`. Predict the output and total `length()`.

### Exercise 2 — Empty State

Create `StringJoiner(",", "[", "]").setEmptyValue("EMPTY")`. Call `toString` before adding, after `add("")`, and after a second `add("")`. Explain why `"EMPTY"` disappears starting from the very first add.

### Exercise 3 — Null Policy

Given `Arrays.asList("A", null, "", "B")`, produce two outputs: one keeping literal null and one skipping both null and blank. Compare the delimiter counts.

### Exercise 4 — Merge Different Delimiters

Receiver uses `,` and `[ ]` wrappers; donor uses `|` and `< >` wrappers. Donor adds `x`, `y`. Merge into receiver after adding `A`. Predict the output of both joiners after the merge.

### Exercise 5 — Merge Empty Donor

Donor has `setEmptyValue("DONOR_EMPTY")` with nothing added. Merge into receiver that has `setEmptyValue("NO_DATA")`. Does the receiver's state change?

### Exercise 6 — Merge Donor with One Empty Element

Donor called `add("")`; receiver has nothing added and has a custom `emptyValue`. After merging, does the receiver still display its custom `emptyValue`?

### Exercise 7 — Count and Length

Write code adding two empty elements with delimiter `","`. Why does `length()` not equal the element count? What must you do to count elements accurately?

### Exercise 8 — Mutable CharSequence

Pass a `StringBuilder` as delimiter and element, then mutate the `StringBuilder`. Prove that the joiner still holds a copy of the initial content.

### Exercise 9 — Compare Three APIs

Use `String.join`, `StringJoiner`, and `Collectors.joining` to output `A|B|C`. Pick the right one if data is already in a Stream and `[A|B|C]` is needed.

### Exercise 10 — No Data in UI

Write a method returning `(none)` if the list is empty, and `[Lan; Mai]` if it has data. If the list contains only `" "`, what should your policy be?

### Exercise 11 — CSV Escaping

Given inputs `Doe, Jane` and `a"b`. Why is `StringJoiner(",").add(...)` directly insufficient? Write a CSV quoting helper suitable for the basic example.

### Exercise 12 — Unicode

An element is a Unicode supplementary character. Predict the difference between `length()` and `codePointCount()` when prefix/suffix are present.

### Exercise 13 — Ordering

Join a stream from `List.of("B","A","C")` using `Collectors.joining`. To get alphabetical order, add `.sorted()` before `collect`. What happens with an unordered stream?

### Exercise 14 — Thread Safety

Explain why `sharedJoiner.add` must not be called concurrently from 20 threads. Propose a collector or a per-task joiner ownership design.

### Exercise 15 — Reset

After adding two elements, you want to reuse the same configuration for a new list. Can you call `setEmptyValue` to clear the old elements? What is the right approach?

## 30. Review Questions and Answers

**1. What is the parameter order of the three-argument constructor?** — `delimiter, prefix, suffix`.

**2. Before any add, what does a joiner with `[ ]` wrappers return?** — `"[]"` if `setEmptyValue` has not been called.

**3. Before any add, what does a delimiter-only joiner return?** — The empty string `""`.

**4. What does `setEmptyValue` do?** — Changes the representation when the joiner is empty by API state.

**5. Does `setEmptyValue` add an element by itself?** — No.

**6. Does `add("")` mark the joiner as non-empty?** — Yes.

**7. What does `add(null)` append?** — The literal `"null"`.

**8. What does `setEmptyValue(null)` do?** — Throws `NullPointerException`.

**9. What does `merge(null)` do?** — Throws `NullPointerException`.

**10. Does merging an empty donor add the donor's `emptyValue`?** — No, it is a no-op.

**11. Does merging a donor with a different delimiter keep the donor's delimiter inside its content?** — Yes.

**12. Does merging a donor keep the donor's prefix/suffix?** — No.

**13. Does `merge` clear the donor?** — No.

**14. What does `length` measure?** — `toString().length()`, in UTF-16 code units.

**15. Does `length` give the number of added elements?** — No.

**16. Does mutating a `CharSequence` after `add` modify the joiner?** — No; the content has been copied.

**17. Does `toString` freeze the joiner?** — No; the joiner can continue receiving `add` calls.

**18. Does `String.join` support prefix/suffix wrappers?** — No.

**19. Can `Collectors.joining` accept delimiter, prefix, and suffix?** — Yes, via the three-parameter overload.

**20. What does collecting an empty stream with `joining` using prefix `[` and suffix `]` return?** — `"[]"`.

**21. Does standard `Collectors.joining` support `setEmptyValue` directly?** — No.

**22. How does `String.join` handle a null element?** — Appends the literal `"null"`.

**23. Does `StringJoiner` automatically escape CSV/JSON?** — No.

**24. Should multiple threads concurrently call `add` on an unsynchronized mutable joiner?** — No.

**25. Why should an empty element be tested separately from zero elements?** — Both can produce identical text yet differ in state and affect delimiter insertion and `emptyValue`.

**26. Is the delimiter treated as a regex?** — No, it is inserted verbatim.

**27. Is `add` order preserved in the output?** — Yes for sequential `add` calls; Stream collectors follow encounter order when the source is ordered.

**28. If you need a new string after adding elements, can you use `setEmptyValue` to reset?** — No; create a new `StringJoiner`.

**29. Does mutating a source `StringBuilder` after constructor execution change the joiner's delimiter?** — No, `StringJoiner` copies the configured characters.

**30. Should null in a business domain always default to the text `"null"`?** — Only when that is the desired policy; usually filtering, an explicit marker, or validation is required.

## 31. Summary

**`StringJoiner` is the current standard choice for joining text segments by a delimiter, with prefix/suffix and special handling for the zero-elements state.** However, **zero elements, an empty-string element, a null element, and a custom `emptyValue`** have distinct semantics and must not be conflated.

Core rules:

- `new StringJoiner(delimiter, prefix, suffix)` — the delimiter sits **between**, and the wrappers sit **outside**.
- Before adding anything, `toString()` defaults to `prefix + suffix`, or `""` without wrappers.
- `setEmptyValue(value)` replaces the entire representation when **no elements exist**; it does not insert `value` as an element.
- `add("")` makes the joiner **non-empty**; `add(null)` appends `"null"`.
- `merge(other)` **strips `other`'s prefix/suffix** and keeps its inner content; an empty donor has no effect on the receiver.
- With a donor using a different delimiter, the donor's content is joined by its own delimiter and added into the receiver.
- `length()` measures **UTF-16 character units of the string representation**, not element count or visual width.
- `StringJoiner` copies `CharSequence` values for configuration and elements; `toString()` produces a `String`, while the joiner stays mutable.
- Use `String.join` for simple wrapper-free cases, `Collectors.joining` for Stream pipelines, and `StringJoiner` when incremental adding and custom `emptyValue` are needed.
- Do not use `StringJoiner` in place of CSV/JSON/HTML/SQL escaping or data validation.
- Do not share a mutable joiner among multiple writers without synchronization.
- Write unit tests for empty/null/merge/copy/length cases; define your null/blank policy before building strings.

### Current Official Documentation

- [Oracle Java SE 26 — StringJoiner: constructors, add, merge, setEmptyValue, length, and toString](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/StringJoiner.html)
- [Oracle Java SE 26 — String.join and Unicode String semantics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
- [Oracle Java SE 26 — Collectors.joining](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Stream and encounter order](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — CharSequence](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/CharSequence.html)
- [Oracle Java SE 26 — Objects and null validation](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html)
