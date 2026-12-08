# Mutable Strings, Immutable Strings, and String Builders

In the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, a character string is not merely text for display. Strings are also data structures used to store lookup keys, graph vertex labels, file paths, expressions, messages, and encoded data. When designing a program, we must know whether an operation to "append a character" actually **modifies existing storage** or **creates a new string**, as well as the cumulative cost of repeating that operation.

This lesson focuses on three concepts:

- **Immutable string:** the contents of the string object cannot be changed after creation; operations that appear to modify content return a new value/object.
- **Mutable string / mutable character sequence:** the contents can be modified in place through a dedicated API, subject to size and position constraints.
- **String builder / buffer:** accumulates text fragments in an expandable memory region or collection of chunks, then produces the resulting string when needed.

These models tie directly into invariants, time and memory costs, dynamic array allocation, reference semantics, and choosing the right structure. We will illustrate them with Python and Java while pointing out differences among **characters, Unicode codes, and bytes**.

## 1. How Are Strings Represented?

Abstractly, a string is an ordered sequence of text units:

```text
String:    "DATA"
Position:   0   1   2   3
Unit:       D   A   T   A
```

In memory, however, a string may be represented in several ways:

- A **contiguous region** containing code units or bytes.
- An object carrying metadata about length, encoding, and data storage.
- A chain combining **chunks** or a **rope** structure to reduce copying in certain editing workloads.
- A builder object backed by an expandable buffer, or a list of fragments concatenated when materialized.

**Never infer from the generic term "string" that all languages share the same storage layout, the same `length`/`substring`/`append` costs, or the same counting unit.** Big-O statements in this lesson always accompany a specific implementation model and API.

### 1.1. Easily Confused Units

| Unit | Meaning | Example |
|---|---|---|
| **Byte** | An 8-bit data unit in common environments. | UTF-8 text is encoded into a byte sequence. |
| **Unicode code point** | The code value assigned to a character or mark in the Unicode standard. | The letter `á` can be a single code point U+00E1. |
| **Code unit** | Unit of a specific encoding form, such as a byte in UTF-8 or a 16-bit unit in UTF-16. | A non-BMP code point uses two UTF-16 code units (surrogate pair). |
| **Grapheme cluster** | A unit a reader typically perceives as one "character" on screen; may span multiple code points. | `a` combined with acute accent U+0301 typically renders as a single accented letter. |

Python example:

```python
precomposed = "á"      # U+00E1: one Unicode code point.
decomposed = "a\u0301"  # U+0061 and U+0301: two code points.

print(len(precomposed))             # 1
print(len(decomposed))              # 2
print(precomposed == decomposed)    # False
print(len(precomposed.encode("utf-8")))  # 2 bytes
print(len(decomposed.encode("utf-8")))   # 3 bytes
```

Two strings can render nearly identically while having different code structures. Python `len(str)` counts code points under the `str` model, **not perceived grapheme clusters**. In Java, `String.length()` and `StringBuilder.length()` count **UTF-16 code units**; a character represented by a surrogate pair increases length by two units.

Therefore, before designing a builder or sizing capacity, clarify whether you are measuring **bytes, code units, code points, or graphemes**. Each serves a distinct requirement.

## 2. Immutable Strings: Changing Means Creating a New Value

Python `str` and Java `String` are familiar examples of **immutable** strings. Once the object is created, its logical contents cannot be modified through that type's API.

```python
name = "An"
alias = name

name = name + "h"       # Creates value "Anh" and rebinds name.

print(name)            # Anh
print(alias)           # An
```

`alias` retains the value `"An"`. Reassigning `name` does not mutate the string that `alias` references.

Similarly, you cannot modify the first character via index assignment:

```python
word = "DATA"
# word[0] = "d"        # TypeError: str does not support item assignment.
updated = "d" + word[1:]
print(word)            # DATA
print(updated)         # dATA
```

Slicing and concatenating in `updated` produces a new result. If the old string has `n` data units, creating a new copy of comparable size typically takes **O(n) time** to copy or process content and **O(n) memory for the result** in a flat string model. Another runtime might use sharing, ropes, or optimizations to reduce part of that work; do not generalize conclusions across all implementations without knowing the actual representation.

### 2.1. Advantages of Immutable Strings

- **Safe sharing:** multiple components can hold the same value without worrying that another party mutates it in place.
- **Easier reasoning:** when passing a string to a function, the value that object represents does not change due to in-place mutation by the callee.
- **Suitable as keys:** immutable values preserve stable equality and hashing in hash tables, provided hash and equality functions are implemented consistently.
- **Suitable for snapshots:** keeping a reference to the current string suffices to preserve its old content.
- **Supports pure-function design:** functions taking a string and returning a new string avoid side effects tied to mutating input data.

However, immutability **does not mean every operation is O(1)**. Creating a new string of length `n` typically requires allocating or writing an amount of data proportional to `n`.

### 2.2. Immutability and Reassignment Are Different Concepts

In Python:

```python
text = "a"
text += "b"
print(text)  # ab
```

The `+=` syntax makes the operation look like appending a character to the object itself. In terms of **semantics**, the original string value remains immutable; the name `text` is rebound to the newly concatenated result. Do not use `is` to guess whether a runtime optimizes memory in a specific case. Immutable semantics hold regardless of whether the interpreter optimizes execution of concatenation.

In Java:

```java
String left = "A";
String alias = left;
left = left + "B";

System.out.println(left);   // AB
System.out.println(alias);  // A
```

`String` is not mutated in place. However, string concatenation in Java can be optimized by the compiler and runtime using various mechanisms; we still must separate **String semantics** from **actual program runtime cost**.

## 3. Mutable Strings: Updating the Same Object Across References

A mutable string allows in-place updates to an existing object's contents, such as replacing a character, deleting a range, or appending to the end. Java's `StringBuilder` is an example:

```java
StringBuilder builder = new StringBuilder("A");
StringBuilder alias = builder;

builder.append("B");
System.out.println(alias.toString()); // AB

alias.setCharAt(0, 'X');
System.out.println(builder.toString()); // XB
```

Both `builder` and `alias` reference the same `StringBuilder`. Hence a change through one is visible through the other: this is **reference aliasing**. Mutability is convenient for accumulating data, yet requires clear ownership rules on who may mutate the shared object.

A mutable structure must preserve **data invariants**. For a dynamic-array-backed builder, the core invariants are:

```text
0 <= length <= capacity
Positions [0, length) represent the current logical content.
Positions [length, capacity) do not yet belong to logical content.
```

Operations `append`, `insert`, `delete`, and `replace` must uphold these conditions. If the content holds Unicode codes, algorithms must also respect code unit representations when slicing, iterating, and writing.

### 3.1. Shared Memory Creates Side Effects

Python example with mutable byte sequence `bytearray`:

```python
data = bytearray(b"AB")
alias = data

data[0] = ord("X")
alias.append(ord("C"))

print(data)   # bytearray(b'XBC')
print(alias)  # bytearray(b'XBC')
print(data is alias)  # True
```

`bytearray` is a mutable sequence of **bytes**, not a Unicode `str`. It suits binary data or text **already encoded into bytes**. Writing an arbitrary byte into the middle of UTF-8 bytes can corrupt the encoded sequence; distinguish byte-buffer validity from decoded text validity.

When an isolated copy is needed, create an appropriate copy:

```python
data = bytearray(b"AB")
snapshot = bytes(data)  # Immutable bytes value.

data.append(ord("C"))
print(snapshot)         # b'AB'
print(data)             # bytearray(b'ABC')
```

Here `bytes` is semantically immutable. Some runtimes may reuse a `bytes` object when the input is already `bytes`; using a `bytearray` as the source produces a snapshot whose content is independent of subsequent mutations to the `bytearray`.

## 4. Why Can Repeated String Concatenation Become O(n²)?

Suppose we want to build an `n`-character string by appending one character at a time. A simple way to write this is:

```python
result = ""
for _ in range(n):
    result = result + "x"
```

**In a naive model where each concatenation creates a new flat string and copies the entire prefix**, the steps write:

```text
Step 1:  "x"                  1 char
Step 2:  "xx"                 2 chars
Step 3:  "xxx"                3 chars
...
Step n:  "x" repeated n times n chars
```

The cumulative number of characters written into resulting strings is:

\[
1 + 2 + \dots + n = \frac{n(n+1)}{2} = \Theta(n^2).
\]

Even though the final value has only `n` characters, this approach can perform **Θ(n²)** total work. This matches the total cost of a dynamic array growing capacity **by one slot at a time** and copying all prior data on every expansion.

**Scope of this conclusion:** Python, Java, or other runtimes may optimize certain concatenation patterns (e.g., reusing memory, folding expressions, using internal builders). Hence, one should not claim every `+=` loop in every interpreter version runs in Θ(n²) in actual benchmarks. What is proven is that **if each step must copy the full prefix into a new flat result**, total work is quadratic. Algorithms needing predictable performance at scale should use an explicit string-building mechanism rather than relying on unspecified optimizations.

### 4.1. Concatenating Uneven Fragments

Given `k` fragments of lengths `\ell_1, \ell_2, \ldots, \ell_k`, total final length is:

\[
L = \sum_{i=1}^{k} \ell_i.
\]

When creating **a new flat string on each step**, the total output content written is:

\[
\sum_{i=1}^{k} \left(\sum_{j=1}^{i}\ell_j\right).
\]

This sum can reach **O(kL)** and approaches that worst case when fragments have similar sizes. If each fragment is a single character, `k = L = n`, yielding Θ(n²). What must be measured is not only **the number of concatenations**, but also **the prefix lengths repeatedly reprocessed**.

### 4.2. Contrast with a Single Concatenation

A single concatenation of two flat strings of lengths `a` and `b` typically takes O(a + b) time and O(a + b) output memory. **There is nothing wrong with one O(n) concatenation** if the application only performs it once. Quadratic cost arises from repeating the operation many times and re-copying existing content over and over.

## 5. What Does a String Builder Solve?

A **string builder** collects updates in an accumulator object, deferring construction of the final string until needed. Two common strategies exist:

1. **Expandable character/byte buffer:** tracks `length` and `capacity`, appending data into spare space; when full, grows capacity via a suitable policy.
2. **Collection of chunks:** stores unmerged fragments, then computes total length and emits the resulting string in a single assembly pass.

Both strategies avoid copying **the entire accumulated prefix** after each append.

### 5.1. Dynamic-Array-Backed Builder

Imagine a builder holding `"DATA"` and then receiving `"!"`:

```text
length = 4, capacity = 8
Buffer: [ D | A | T | A | - | - | - | - ]

append("!")
length = 5, capacity = 8
Buffer: [ D | A | T | A | ! | - | - | - ]

toString() → "DATA!"
```

When sufficient space remains, appending an `m`-unit fragment simply writes `m` units at the end: O(m) in a contiguous buffer model. When space runs out, the builder grows capacity, copies old contents, and writes the new fragment. If capacity grows by a **constant factor greater than 1**, the total copying work to build `L` units from empty is O(L), and total writing of fragments is also O(L).

Thus, **the entire accumulation process can achieve O(L) time**, measured in output length; the final `toString()` call typically creates an immutable string value taking O(L) time and output memory in a flat model. Total time remains **O(L)**. Memory is typically O(L) for the builder and O(L) for the output string while both coexist.

### 5.2. Why the Capacity Growth Policy Matters

Suppose a builder starts empty and grows by only **one slot** whenever full, reallocating and copying all old contents each time:

```text
Append 1st char: copy 0 old chars.
Append 2nd char: copy 1 old char.
Append 3rd char: copy 2 old chars.
...
Append L-th char: copy L - 1 old chars.
```

Total copy work is `L(L - 1)/2 = Θ(L²)`. Having an `append` API **does not automatically guarantee O(L)** if storage management is poor. Proportional capacity growth, preallocation, or retaining chunks is essential to achieving the complexity bound.

With capacity doubling, the sum of old buffer sizes copied has the form:

\[
1 + 2 + 4 + 8 + \cdots < 2L.
\]

Hence building `L` characters under a ×2 growth strategy incurs O(L) total copying; each single-character `append` costs **amortized O(1)**, even though a single expansion event when full can take O(L).

### 5.3. Mutability Does Not Make Every Operation Cheap

Builders primarily optimize **appending at the end**. Inserting at the beginning or middle of a contiguous buffer can require shifting trailing units:

```text
Initial: [ A | B | C | D ]
insert(0, "X") →
         [ X | A | B | C | D ]  (must shift A, B, C, D)
```

A single front insertion can cost O(L). Performing `L` consecutive front insertions can still take Θ(L²) total time, even with a good capacity growth policy. For random editing on very large texts, structures such as **ropes**, **piece tables**, or **gap buffers** are worth considering; exact costs depend on implementation and edit positions.

## 6. Python: Collecting Fragments in a List, Then Joining

In Python, `str` is immutable and there is no standard-library `StringBuilder` with Java's API. An idiomatic way to build multi-part text is to **append `str` fragments to a list and call `str.join` once**.

```python
def build_report(rows: list[tuple[str, int]]) -> str:
    parts: list[str] = []

    parts.append("Score Report\n")
    for student, score in rows:
        parts.append(f"- {student}: {score}\n")

    return "".join(parts)


data = [("An", 9), ("Bình", 8), ("Chi", 10)]
print(build_report(data))
```

Output:

```text
Score Report
- An: 9
- Bình: 8
- Chi: 10
```

`parts.append(...)` adds a **reference to each string fragment**, typically amortized O(1) per call for a Python `list`. Fragments are not repeatedly copied into a growing prefix string inside the loop.

When calling `"".join(parts)`, Python constructs the result string in fragment order. For `k` fragments totaling `L` code points in the result, building the list and joining is typically analyzed as **O(k + L) time**, plus the cost of formatting/creating individual fragments; extra memory includes O(k) list references and O(L) for the output string, alongside the existing fragment strings.

### 6.1. Using a Separator

`str.join` inserts the **separator between fragments**, without adding one at the start or end:

```python
names = ["An", "Bình", "Chi"]

print(", ".join(names))  # An, Bình, Chi
print("\n".join(names))  # Three lines, no trailing newline added automatically.
print("".join(names))    # AnBìnhChi
```

If inputs are integers, convert them to strings first:

```python
numbers = [3, 7, 11]
text = ", ".join(str(n) for n in numbers)
print(text)  # 3, 7, 11
```

Do not use `sum(parts, "")` to concatenate strings: Python rejects `sum` for `str` and suggests `join`; even in APIs allowing repeated addition, prefix-rebuilding patterns can be costly.

### 6.2. Can Fragments Alias Mutable Objects?

A `list[str]` holds references to **immutable strings**. If another part of the code rebinds a variable pointing to a fragment, the content already placed into `parts` does not change:

```python
piece = "A"
parts = [piece]

piece = "B"  # Rebinds name piece.
print("".join(parts))  # A
```

Conversely, if you store **mutable `bytearray`** instances in a chunk collection and defer reading/combining them, other code can mutate a bytearray before assembly. The output then depends on when it is read. When a snapshot is needed, convert to `bytes` or copy the relevant data at the right boundary.

## 7. Python: StringIO for Streaming Write APIs

When code is structured around "writing sequentially to a text stream", `io.StringIO` provides a convenient API:

```python
from io import StringIO

stream = StringIO()
stream.write("Hello")
stream.write(", ")
stream.write("data structures!")

result = stream.getvalue()
print(result)  # Hello, data structures!
stream.close()
```

`StringIO` manages an in-memory text buffer and exports its content as a `str`. It suits combining output from multiple functions accepting a `write` interface, such as simple CSV output, log generation, or text assembly.

Do not assume **every** internal `StringIO` operation is always O(1) or that every `getvalue()` call copies identically across all runtime versions. For accumulating once and extracting the result once, it is a reasonable option. Calling `getvalue()` after **every** write and reprocessing the entire prefix repeatedly will once again incur work proportional to cumulative prefix lengths, losing the batching benefit.

A common usage pattern:

```python
from io import StringIO

def render_lines(items: list[str]) -> str:
    output = StringIO()
    for item in items:
        output.write(item)
        output.write("\n")
    return output.getvalue()

assert render_lines(["A", "B"]) == "A\nB\n"
```

**Should you choose `join` or `StringIO`?** `join` is clean when you already have a list or iterator of fragments. `StringIO` fits when multiple places need sequential `write` calls. To decide based on actual performance, benchmark with representative fragment counts and sizes.

## 8. Java: String, StringBuilder, and StringBuffer

Java exposes APIs that cleanly distinguish all three ideas: immutable `String`, mutable `StringBuilder` for assembling strings, and `StringBuffer` with synchronized methods.

```java
public class StringBuildingDemo {
    public static void main(String[] args) {
        String original = "A";
        String alias = original;
        String next = original + "B";

        System.out.println(original); // A
        System.out.println(alias);    // A
        System.out.println(next);     // AB

        StringBuilder builder = new StringBuilder(16);
        builder.append("A");
        builder.append("B");

        String snapshot = builder.toString();
        builder.append("C");

        System.out.println(builder.toString()); // ABC
        System.out.println(snapshot);           // AB
    }
}
```

**Key points:**

- `String` has no public operation to alter characters in place; concatenation semantically produces a new string value.
- `StringBuilder.append(...)` mutates the **existing builder**. Any aliases referencing the same builder observe the new contents.
- `toString()` produces a semantically immutable `String`. Subsequent modifications to the builder do not change `snapshot`.
- `StringBuilder` **is not designed for concurrent mutation by multiple threads without synchronization**. `StringBuffer` offers synchronized methods, yet synchronizing individual methods does not automatically make multi-step compound operations atomic.

### 8.1. Reserving Capacity When Expected Length Is Known

`StringBuilder` lets you specify an initial capacity:

```java
StringBuilder output = new StringBuilder(1_000);
for (int i = 0; i < 100; i++) {
    output.append("ID").append(i).append('\n');
}
String result = output.toString();
```

An initial capacity reduces reallocations when estimated close to the output's **UTF-16 code unit** count. However, `new StringBuilder(1_000)` **does not pre-populate 1,000 characters of content**; it only reserves capacity. `length()` remains 0 prior to appending.

Also distinguish `StringBuilder.length()` from the text's grapheme cluster count. If an application enforces "100 user-perceived characters", relying directly on UTF-16 `length()` will not accurately enforce the requirement.

### 8.2. Mid-String Insertion Can Still Be Slow

`StringBuilder.insert(0, text)` can require shifting all content after the insertion point. Consequently, `n` front insertions of short fragments can still take Θ(n²). **`StringBuilder` optimizes appending many fragments at the end**, not arbitrary-position string edits in O(1).

## 9. Byte Sequences, Bit Sequences, and Text Strings Are Three Distinct Layers

Because this chapter covers both **strings and bit sequences**, keep them separate:

- **Text string:** a sequence of code points or code units per language representation; used for characters and natural language processing.
- **Byte sequence:** integer values 0–255; typically encoded text or binary data.
- **Bit sequence:** a sequence of 0/1 values, packable into bytes, machine words, or a bitset type to save memory.

In Python:

```python
text = "Cà phê"

encoded: bytes = text.encode("utf-8")
editable: bytearray = bytearray(encoded)

print(type(text).__name__)      # str
print(type(encoded).__name__)   # bytes
print(type(editable).__name__)  # bytearray

assert encoded.decode("utf-8") == text
```

`str` and `bytes` are immutable. `bytearray` is mutable and supports appending bytes via `append`/`extend`. However, appending **one byte** does not necessarily equal appending **one Unicode character**: for example, `"à"` occupies multiple bytes in UTF-8.

### 9.1. Example: Building a Bit Sequence with bytearray

Suppose we store eight status flags in one byte. We can set/clear bits with bitwise operations:

```python
flags = bytearray([0b00001111])  # One byte, lowest four bits set.

flags[0] |= 1 << 6               # Set bit 6.
print(f"{flags[0]:08b}")         # 01001111

flags[0] &= ~(1 << 2)            # Clear bit 2.
print(f"{flags[0]:08b}")         # 01001011

frozen = bytes(flags)            # Immutable byte snapshot.
flags[0] = 0
print(f"{frozen[0]:08b}")        # 01001011
```

For `N` flags requiring 1 bit each, a packed bitset needs roughly `ceil(N / 8)` data bytes for the bits, plus metadata/overhead. Using one byte per flag uses roughly eight times as much data storage. Which representation to choose depends on operations such as indexed access, bit insertion/deletion, finding set bits, and implementation complexity.

**Do not blindly apply byte-level mutations to UTF-8.** Arbitrarily replacing bytes can produce invalid encodings; text operations must respect code point or grapheme boundaries whenever required by specification.

## 10. Time and Memory Cost Summary Table

Let `L` be total constructed data length and `k` be the number of input fragments. The table assumes **flat string** and **geometrically growing buffer-backed builder** models; it is not a guarantee for every language.

| Operation / representation | Time | Auxiliary or result space | Conditions |
|---|---:|---:|---|
| Indexed read on a random-access flat string | Typically O(1) in storage unit | O(1) | Must know whether API indexes by byte, code unit, or code point; some representations decode on access. |
| **Single** concatenation of two flat strings of lengths `a` and `b` | O(a + b) | O(a + b) for new result | Assumes creating a new string and copying contents. |
| Repeated concatenation `n` times, creating a new flat string adding 1 char each time | Θ(n²) total | O(n) for final result; peak can be higher due to coexisting old/new copies | Total data **allocated/written over time** is Θ(n²) in this model. |
| Builder appending char by char with geometric buffer growth | O(n) total; amortized O(1) per char | O(n) active buffer | A single expansion can still take O(n). |
| Builder appending `k` fragments totaling `L` units | O(k + L) assuming O(1) overhead/fragment | O(L) buffer and metadata | Excludes prior cost of creating source fragments. |
| Python `list.append` fragments then `"".join(parts)` | O(k + L) total once fragments exist | O(k) list refs and O(L) result | Fragments must be `str`; source strings stay alive while referenced. |
| Export flat string from builder | Typically O(L) | O(L) result value | Buffer and result may coexist temporarily. |
| Insert at front/middle of contiguous builder | O(L) worst case | Typically O(1) beyond buffer growth | Shifts contents following insertion point. |
| Copy a `bytearray` of length `L` into `bytes` | O(L) under copy model | O(L) snapshot | After copying, mutating the bytearray does not alter the snapshot. |

### 10.1. Peak Memory Differs from Cumulative Allocations

In naive concatenation, old and new strings can coexist during one step. If they are of size O(L), peak memory at that step can be O(L), whereas **total bytes or code units allocated/written across the whole loop** can be Θ(L²).

For a geometrically growing builder, the buffer holds spare capacity. During expansion, old and new buffers may briefly coexist, and exporting adds the final immutable string. Thus peak memory remains O(L), though with a notable constant factor. **Peak memory Big-O cannot be deduced from cumulative allocation time**, and vice versa.

## 11. Choosing an Approach for Practical Scenarios

### 11.1. Joining Just a Few Fixed Strings

```python
full_name = first_name + " " + last_name
```

With only a few short fragments, this clear syntax is generally sufficient. You do not need a builder just because `+` appears. Significant cost arises mainly when concatenation runs in a long loop or repeatedly processes large strings.

### 11.2. Exporting Reports from Tens of Thousands of Records

Use `parts.append(...)` with `"".join(parts)` or `StringIO.write(...)`, since fragment counts can be high and total length `L` must be handled efficiently. If data is huge and does not need to reside in RAM all at once, consider **streaming directly to a file or buffered stream** piece by piece to bound memory. Total time then also depends on I/O and destination buffering.

### 11.3. Generating Queries or Expressions

Consider building a query string from multiple components. A builder merges fragments efficiently, yet **does not automatically ensure syntactic safety**. For SQL queries, use parameterized queries instead of directly interpolating user data; for HTML output, apply context-appropriate escaping. These correctness requirements are **orthogonal** to string-building Big-O.

### 11.4. Interactive Text Editing

An editor frequently inserts or deletes at a cursor in the middle of a long document. A contiguous buffer with `append` does not fully address this: each mid-document insert can shift many characters. Consider **gap buffers**, **piece tables**, or **ropes**, evaluating cursor movement, insert, delete, undo, and memory against workload needs.

### 11.5. Keys in Hash Tables, Graph Vertex Labels, and Shared Data

Immutable strings suit map keys or shared labels because another component cannot mutate them in place. When a name must change, update the **key/label and any associated indices** through the API rather than mutating data participating in hashing or ordering.

When storing strings in structures such as linked lists, stacks, or queues, distinguish **replacing a reference with a new string** from **mutating a shared mutable builder** referenced by multiple elements or subsystems.

## 12. Common Mistakes When Using Strings and Builders

1. **Confusing string reassignment with mutation.** In Python `str` and Java `String`, concatenation yields a new value; old aliases elsewhere see no change.
2. **Believing every `+=` is Θ(n²) at runtime.** Quadratic complexity holds in the flat-copy-prefix-every-step model; runtimes may optimize some patterns, so separate model theory from measurements.
3. **Believing every builder automatically provides O(1) appends.** Check capacity growth strategy, measurement units, and handling of large fragments.
4. **Forgetting the cost of materializing the result.** `toString()` or `join` may allocate and fill a flat string of length `L`; include O(L) and peak memory.
5. **Using a builder for repeated front insertions.** With a contiguous buffer, shifting trailing items can cost O(L) each time, leading to quadratic total work.
6. **Sharing a mutable builder without a contract.** In-place edits in one place surprise readers elsewhere; avoid unintended aliasing or manage ownership explicitly.
7. **Confusing byte counts with perceived character counts.** UTF-8, UTF-16, code points, and grapheme clusters differ; e.g., Vietnamese text with combining marks.
8. **Using `bytearray` to arbitrarily patch UTF-8 bytes.** This can break encoding or split a code point in half.
9. **Reserving too little or too much memory.** Pre-reserving avoids reallocations, yet bad estimates inflate spare capacity; some APIs do not expose `reserve`.
10. **Equating `StringBuffer` with thread safety for compound operations.** Per-method synchronization does not replace coordination across multi-step sequences.

## 13. Decision Process for Choosing a String-Building Structure

When tasked with constructing text or bit sequences, walk through these steps:

1. **Define the output:** Unicode text, UTF-8 bytes, or packed bit sequence? In what unit is length measured?
2. **Identify the operation pattern:** joining a few fixed parts, continuous appending at the end, mid-buffer insertion, or random-position edits?
3. **Estimate scale:** fragment count `k`, total length `L`, export frequency, and whether final size is known upfront.
4. **Choose mutability:** safe shared read-only values or in-place updates? Will multiple references point to the same object?
5. **Select the buffer:** list + join, `StringIO`, `StringBuilder`, `bytearray`, or a specialized structure. If data is huge, consider streaming instead of holding everything in RAM.
6. **State invariants and costs:** for buffers, track `0 <= length <= capacity`; for Unicode, track encoding boundaries and normalization rules if needed; distinguish worst-case from amortized bounds.
7. **Measure under realistic load:** allocation count, total bytes copied, build time, tail latency, peak RAM; test Unicode accents, empty chunks, and large inputs.

## 14. Self-Check

**Question 1.** In Python, after `a = "X"; b = a; a += "Y"`, what is `b`?

**Answer:** `b` is still `"X"`. `str` is immutable; the name `a` is rebound to `"XY"`.

**Question 2.** Why can creating a new flat string on every single-character append cost Θ(n²)?

**Answer:** The string after the `i`-th append has length `i`; if the entire prefix is copied at every step, total work is `1 + 2 + ... + n = n(n+1)/2 = Θ(n²)`.

**Question 3.** How does a proportional capacity growth policy improve builder complexity?

**Answer:** Reallocations become exponentially sparser thanks to spare capacity. Total elements copied after `L` single-unit appends are O(L), making appends amortized O(1) and total construction O(L), excluding non-tail operations.

**Question 4.** Given `parts = ["A", "B", "C"]`, does `"".join(parts)` modify `parts` or its three substrings?

**Answer:** No. It creates a new result string `"ABC"`; neither the list nor the source strings are mutated by joining.

**Question 5.** Does calling `StringBuilder.toString()` and then `builder.append("X")` alter the previously returned `String`?

**Answer:** No. `String` is semantically immutable; the earlier snapshot keeps its own contents.

**Question 6.** Why can `len("a\u0301")` in Python equal 2 even though it displays as one accented letter?

**Answer:** Because the string holds two code points: `a` and combining acute accent U+0301. `len(str)` counts code points, not perceived grapheme clusters.

**Question 7.** Why can mutating a single byte in the middle of a UTF-8 `bytearray` cause an error?

**Answer:** A Unicode code point can span multiple UTF-8 bytes. Altering or deleting an interior byte can render the byte sequence invalid UTF-8.

**Question 8.** Should a builder be used for every string concatenation?

**Answer:** No. Joining a few short fragments can use the concatenation operator for readability. Builders or `join` shine when combining many fragments where total cost and memory matter.

**Question 9.** A builder has a good capacity growth policy, yet the program repeatedly inserts characters at index 0. Are `n` total insertions guaranteed to be O(n)?

**Answer:** No. Each insertion at the front of a contiguous buffer can shift all existing contents, resulting in Θ(n²) total work. Capacity growth solves reallocation cost, not position-induced shifting.

## Takeaways

- **Immutable strings** preserve the contents of existing objects; "edits" typically yield new values. **Mutable strings** allow in-place edits, making changes visible across aliases.
- If repeated concatenation **creates a new flat string and copies the entire prefix every time**, total cost to build `n` characters can reach **Θ(n²)**.
- A **string builder** with a proper capacity growth policy, or **collecting fragments then joining**, avoids re-copying the prefix on every iteration; building an `L`-unit result typically runs in **O(L)** time under the appropriate model.
- Account for the cost of **materializing the final immutable string**, peak memory, capacity management policies, and side effects of shared mutable data.
- When working with **Unicode, bytes, and bits**, identify the exact operation unit and validity rules. Always choose structures based on data kind, update frequency, invariants, and problem time/space complexity.
