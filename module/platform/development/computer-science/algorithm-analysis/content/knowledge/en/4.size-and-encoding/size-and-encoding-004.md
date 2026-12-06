# Array size, string length, and individual element length

When analyzing algorithms, the symbol \(n\) is often used to denote input size. This notation is convenient for arrays of fixed-width integers: for an array of \(n\) elements, the data volume is usually proportional to \(n\). However, for arrays containing strings, records, or variable-length structures, knowing only the number of elements is not enough. Two arrays with the same \(n\) elements can differ vastly in character count, byte count, memory capacity, and the amount of work required.

This lesson belongs to the **Input Size and Encoding** chapter of the course on analyzing correctness, time, and memory of algorithms. The content focuses on how to describe array size, string length, and individual element length to build more accurate cost models.

After this lesson, learners can:

- Distinguish the number of elements from the total data size occupied by those elements.
- Use parameters \(n\), \(L_i\), \(L_{\max}\), \(S\), and byte counts to describe arrays with variable-length elements.
- Explain the differences among length in bytes, code units, Unicode code points, and visible characters.
- Determine when accessing an array element has constant cost and when content-processing cost must be added.
- Analyze the cost of comparing, searching, traversing, and sorting strings based on the length of each string.
- Describe memory size and time functions using all necessary parameters.

## 1. Why is the element count not enough to describe size?

Consider two arrays both having 1,000 elements:

- The first array contains 1,000 32-bit integers.
- The second array contains 1,000 strings, each of which can be from 1 to 100,000 characters long.

If we only use \(n=1,000\), the two inputs have the same size by element count. However, the integer array has an almost fixed amount of data, while the string array can contain from a few thousand to hundreds of millions of characters. An algorithm that merely counts traversed elements may run in \(O(n)\) time, but if it reads or compares all characters, the cost also depends on total string length.

Therefore, we must distinguish:

- **Element count:** how many elements or records there are.
- **Length of an element:** how many data units a string, large integer, or record has.
- **Total length:** the entire content of all elements added together.
- **Representation size:** the number of bytes or machine words actually used to store or transmit the data.

A good analytical model chooses parameters according to the work the algorithm performs. If the algorithm only counts strings, \(n\) may suffice. If it traverses all characters, total length is an important parameter. If it finds the longest string, the maximum length may also need to be kept separate.

## 2. Arrays with fixed-size elements

For an array of \(n\) elements, each having a fixed size of \(w\) bytes, the amount of element data is:

\[
M(n)=n\cdot w
\]

For example, an array of \(n\) 32-bit integers has \(w=4\) bytes, so element data occupies \(4n\) bytes. Ignoring the header and management overhead of the array structure, memory grows linearly with \(n\), i.e., \(\Theta(n)\).

In a contiguously stored array, the address of the \(i\)-th element can be computed by:

\[
\operatorname{addr}(A[i])=
\operatorname{base}(A)+i\cdot w
\]

Because \(w\) is fixed and address arithmetic is considered constant in the RAM model, accessing an element by index costs \(O(1)\). This does not mean every operation on an element costs \(O(1)\). If the element is a string or a big integer referenced via an address, reading its entire content still depends on its length.

When traversing an entire array of fixed-size integers, each element is processed in constant time, so total time is usually \(\Theta(n)\). If processing each element also calls a procedure whose cost depends on the data, the cost of that procedure must be added.

## 3. What is the length of a string?

The word "character" can refer to different units. When analyzing algorithms on text, one must state clearly which unit is being counted.

### 3.1. Bytes

A byte is a unit of storage and data transmission. A UTF-8 encoded string can use different numbers of bytes for different characters. ASCII characters typically occupy one byte, while many non-ASCII characters occupy two to four bytes. Thus, the byte count does not necessarily equal the number of characters the reader sees.

If the goal is to estimate file size, buffer memory, or data volume transmitted over a network, byte count is usually the most direct unit.

### 3.2. Code units and Unicode code points

An encoding scheme represents text using code units. UTF-16 uses 16-bit code units; a Unicode code point outside the basic plane may require a pair of code units. UTF-8 uses variable-length byte sequences.

A **Unicode code point** is a value in the Unicode code space. The number of code points may be close to what learners call the character count, yet still does not always equal the number of displayed characters.

### 3.3. Grapheme clusters and displayed characters

A user-perceived character can consist of multiple code points, such as a base letter combined with diacritics or an emoji composed of multiple components. These components may be rendered as a single grapheme cluster.

For example, an accented letter can be represented by a precomposed code point or by a base letter and a combining mark. The two representations may look identical while having different numbers of code points and bytes. If a problem requires counting displayed characters, grapheme cluster segmentation rules must be used; counting bytes or code points does not accurately answer that question.

| Unit of measurement | Question answered | Common applications |
|---|---|---|
| Byte | How many bytes does the data occupy or transmit? | Files, network, memory |
| Code unit | How many units does the string use in the encoding? | String implementations in UTF-8, UTF-16, or other encodings |
| Unicode code point | How many code points does the string have? | Code-point-level text processing |
| Grapheme cluster | How many displayed characters does the user see? | UI, displayed character limits |

There is no single length-counting method suitable for every goal. Before analyzing, determine whether the algorithm operates on bytes, code units, code points, or grapheme clusters. The same string can have different lengths under these different measurements.

## 4. Describing string arrays with multiple parameters

Suppose array \(A\) has \(n\) strings. Let:

- \(L_i\): length of the \(i\)-th string, in the chosen unit.
- \(L_{\max}=\max_{1\leq i\leq n}L_i\): maximum length.
- \(S=\sum_{i=1}^{n}L_i\): total length of all strings.
- \(L_{\text{avg}}=S/n\): average length when \(n>0\).

Then:

\[
S=nL_{\text{avg}}
\qquad\text{and}\qquad
S\leq nL_{\max}
\]

For example, an array has four strings with lengths 2, 5, 5, and 8. We have:

\[
n=4,\quad L_{\max}=8,\quad S=2+5+5+8=20
\]

An algorithm traversing four elements may perform \(O(n)\) element-inspection operations. But if it reads every character, the work is \(O(S)\), i.e., \(O(20)\) in the example. For general inputs, \(S\) must be kept as a parameter rather than replaced by \(n\).

In many analyses, \(n\) and \(L_{\max}\) can be used to form a simple bound:

\[
S\leq nL_{\max}
\]

Therefore, an algorithm processing every character takes \(O(nL_{\max})\) time. This is an upper bound in terms of maximum length; it can be loose if only a few strings are long while most strings are very short. Using \(S\) usually describes the actual total work more accurately.

When \(n=0\), the array is empty and \(L_{\text{avg}}\) is undefined under the division formula above. One can set \(S=0\), while the maximum length can be left undefined or given a separate convention. Avoid dividing by \(n\) without handling the empty-array case.

## 5. Arrays containing records or variable-length elements

An array need not contain pure strings. An element can be a record containing a name, address, description, and list of tags. Let \(L_i\) be the total size of the variable content of the \(i\)-th record. When traversing every text field of every record, the total content to read can be proportional to:

\[
S=\sum_{i=1}^{n}L_i
\]

If each record also has a fixed structural part of \(h\) bytes, the data size has roughly the form:

\[
M(n)=nh+\sum_{i=1}^{n}L_i
\]

This expression excludes file headers, pointers, index tables, memory alignment, and object management overhead. In asymptotic analysis, the fixed parts per record usually form an \(O(n)\) term; the variable content forms an \(O(S)\) term.

For a regular two-dimensional array with \(r\) rows and \(c\) columns, the number of elements is \(rc\). However, a jagged array with row lengths \(c_i\) has total element count:

\[
E=\sum_{i=1}^{r}c_i
\]

If all elements are traversed, the time is \(\Theta(r+E)\), including the work of stepping through the rows. Do not replace \(E\) with \(rc\) if the rows do not have the same length.

## 6. Memory size of a string array

A string array usually has at least two layers of data:

1. A region storing the array elements, such as references or pointers to strings.
2. Regions storing the content of each string.

If each reference occupies \(p\) bytes and total string content occupies \(S_b\) bytes, the approximate capacity has the form:

\[
M(n)=np+S_b+M_{\text{aux}}
\]

where \(M_{\text{aux}}\) includes object management, string lengths, alignment, hash tables, or other information. If strings have a terminating character, stored length may also include bytes or code units for that character.

With a contiguous packed representation, string contents can be placed consecutively alongside an offset table. In that case, the offset table usually needs \(O(n)\) entries, while the content region needs \(O(S_b)\) bytes. Total capacity still has the form \(O(n+S_b)\), ignoring constants from reference and offset sizes.

Accessing a string array element by index can be \(O(1)\) if the array stores fixed references or has an offset table enabling start-position lookup. However, reading the entire string still takes time proportional to the string's length. If a packed representation lacks an offset table, finding the start of the \(i\)-th string may require summing the lengths of preceding strings, leading to a cost depending on the elements passed over.

This shows that we must distinguish **element location cost** from **element content reading and processing cost**. The RAM model usually treats accessing a reference or a word as constant; it does not make copying a long string a constant operation.

## 7. Cost of string operations

Element length directly affects many common operations.

### 7.1. Traversing every character

A loop processing each character of string \(i\) takes \(\Theta(L_i)\) time if each character is processed in constant time. Traversing the entire string array takes:

\[
T(n,S)=\Theta(n+S)
\]

The \(n\) term accounts for the cost of stepping through elements; the \(S\) term accounts for character-processing work. If every string always has at least one character, then \(S\geq n\) and this simplifies to \(\Theta(S)\). With empty strings, keeping both terms is safer.

### 7.2. Comparing two strings

Lexicographical comparison typically checks character pairs until a mismatching pair is found or one string ends. For two strings of lengths \(a\) and \(b\), the number of characters checked does not exceed \(\min(a,b)+1\), if counting the step of determining that one string is a prefix of the other. Thus, the time bound is:

\[
O(\min(a,b)+1)
\]

The worst case occurs when two strings share a very long initial segment or one string is a prefix of the other. If both have maximum length \(L_{\max}\), the simple bound \(O(L_{\max})\) can be used for a single comparison.

### 7.3. Copying and concatenating strings

Copying a string of length \(L\) usually requires \(\Theta(L)\) time and an extra \(\Theta(L)\) memory for the copy, if a new container is created. Concatenating two strings of lengths \(a\) and \(b\) by creating a new string usually requires copying \(a+b\) content units, so the cost is \(\Theta(a+b)\).

If one repeatedly concatenates onto an immutable string while creating a new copy each time, the total number of copied characters can grow rapidly. For example, appending \(n\) single characters one by one into a new string at each step can copy:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=\Theta(n^2)
\]

An expandable buffer or a specialized string-joining structure can reduce overall cost, but must be analyzed according to the actual implementation.

### 7.4. Computing hash codes

If a hash function must read the entire string content and no cached hash code exists, computing the hash usually costs \(O(L)\). If the hash is cached after the first computation, subsequent queries can retrieve the stored value in constant time in the RAM model, though memory and the cost of creating or invalidating the cache upon content change must be counted.

## 8. Examples of analyzing algorithms on string arrays

Suppose \(A\) contains \(n\) strings with lengths \(L_1,\ldots,L_n\) and total length \(S\).

### 8.1. Counting total characters

~~~text
CountCharacters(A):
    total = 0
    for each string in A:
        total = total + length(string)
    return total
~~~

If the string-length function returns a length already stored in metadata, each length lookup can be \(O(1)\). Then the loop runs in \(O(n)\) time. If the function must scan the content to count characters according to a specific rule, total time can be \(\Theta(n+S)\).

This result illustrates why we need to know how strings are represented and how the length function is defined. One cannot deduce cost from the operation's name alone.

### 8.2. Searching for a string via sequential comparison

Suppose we need to find a query string \(q\) of length \(L_q\) in the array. With lexicographical comparison, the cost for the \(i\)-th element is at most \(O(\min(L_i,L_q)+1)\). If all \(n\) strings must be checked, total time is bounded by:

\[
O\left(n+\sum_{i=1}^{n}\min(L_i,L_q)\right)
\]

A simpler bound is \(O(n\cdot \min(L_{\max},L_q)+n)\). If all strings and the query have length at most \(L\), we can write \(O(n(L+1))\), or simplify to \(O(nL)\) when \(L\geq1\).

In the best case, the target string is at the start of the array and differs at the very first character, so the algorithm may only need \(O(1)\) character operations. In the worst case, it checks every element and compares long prefixes.

### 8.3. Sorting a string array

With algorithms such as merge sort or heapsort, the number of comparisons is bounded by \(O(n\log n)\) in the worst case; some other algorithms achieve this bound in expectation or on average under appropriate assumptions. However, a string comparison is not necessarily \(O(1)\). If each string has maximum length \(L_{\max}\), a simple upper bound for comparison time is:

\[
O(n\log n\cdot L_{\max})
\]

To describe this more tightly, one can sum the lengths of the prefixes actually inspected in each comparison. With many strings sharing long common prefixes, character costs can be large even though the number of comparisons stays the same.

When sorting only moves references to strings, the cost of moving an element can be \(O(1)\) per reference swap. If the implementation copies the entire string content on each move, the cost can additionally depend on \(L_i\). Distinguish moving references from copying string data.

## 9. Choosing parameters for time and memory functions

When the input consists of variable-length elements, a time function usually needs more than one parameter:

| Task | Common cost model |
|---|---|
| Traverse element list without reading content | \(O(n)\) |
| Read every character in every string | \(\Theta(n+S)\) |
| Upper bound when each string has length at most \(L_{\max}\) | \(O(nL_{\max})\) |
| Compare pairs of strings across a given number of pairs | Number of pairs times comparison cost by prefix length |
| Store reference array and all string contents | \(O(n+S_b)\) bytes under appropriate representation model |
| Traverse jagged array | \(\Theta(r+E)\), where \(E\) is total elements across rows |

For example, if an algorithm reads every character and then sorts \(n\) strings, the two parts can be described separately: scanning content costs \(\Theta(n+S)\), while sorting has a simple upper bound of \(O(n\log n\cdot L_{\max})\) for string comparisons. Do not collapse the two terms into \(O(n\log n)\) if string length can grow independently of \(n\).

For memory, if the entire string array is kept in RAM, capacity depends on the number of references and total content bytes. If processed in streaming fashion while holding only one current string plus a fixed buffer, auxiliary memory may depend only on the maximum length of the element being processed. State clearly whether input data is counted in space complexity or only auxiliary memory is counted.

## 10. From logical length to encoding size

To analyze transmission or storage cost, convert logical length into bytes according to the encoding. Let \(b_i\) be the number of bytes used to encode the \(i\)-th element. The total payload size is:

\[
N_{\text{payload}}=\sum_{i=1}^{n}b_i
\]

With UTF-8, \(b_i\) depends on the code points in the string; thus one cannot derive the exact byte count solely from the code point count without knowing the content. If a fixed-length encoding of \(w\) bytes per code unit is used, byte count can be computed from code unit count times \(w\), though one still needs to check how characters outside the basic range are handled.

File or packet size may also include:

- Header information and format version.
- Number of elements or records.
- Individual element lengths or delimiters.
- Offset tables for fast element lookup.
- Metadata, checksums, or compression information.

Therefore, representation size typically has the form:

\[
N_{\text{total}}=
N_{\text{header}}+
N_{\text{index}}+
N_{\text{payload}}+
N_{\text{metadata}}
\]

These components can affect both memory and the number of I/O blocks that must be transferred. If elements are very short, header and index costs can take up a substantial proportion; if elements are very long, payload usually dominates.

## 11. Common pitfalls

- **Using only \(n\) for arrays with variable-length elements.** Element count does not reflect the total amount of characters or bytes that must be read.
- **Equating bytes with characters.** UTF-8 and UTF-16 encode differently; one displayed character can consist of multiple code points.
- **Using \(L_{\max}\) in place of total length without stating it is a bound.** \(nL_{\max}\) is an upper bound on \(S\), not always equal to \(S\).
- **Assuming obtaining string length is always \(O(1)\).** This depends on whether the length is stored in metadata or must be computed by scanning.
- **Treating string comparison as a constant operation.** A comparison may have to read a long prefix.
- **Confusing element access with content processing.** Fetching a reference to a string may be \(O(1)\), but copying or traversing a long string takes time proportional to its length.
- **Ignoring output size.** Copying or printing every string can take time proportional to total output length.
- **Analyzing jagged arrays like rectangular matrices.** One must use the actual total number of elements if row lengths differ.
- **Failing to state the unit of measurement.** A result in terms of code points cannot be used directly to infer transmitted byte counts.

## 12. Procedure for determining data size

Before constructing time or memory functions for an array with variable elements, check:

- [ ] Determined the number of elements \(n\) and the dimensions of the data structure.
- [ ] Determined whether elements have fixed or variable size.
- [ ] If elements are variable, defined length \(L_i\) in a clear unit.
- [ ] Computed total length \(S\), maximum length \(L_{\max}\), or needed parameters.
- [ ] Distinguished byte count from code units, code points, and grapheme clusters when processing text.
- [ ] Separated element location cost from content reading or processing cost.
- [ ] Included output size if the algorithm copies, creates, or prints elements.
- [ ] Stated the memory model and convention for counting auxiliary memory.

## 13. Practice exercises

**Exercise 1.** An array has five strings with lengths 3, 0, 4, 10, and 3 code points. Determine \(n\), \(S\), \(L_{\max}\), and \(L_{\text{avg}}\).

**Answer hint:** There are \(n=5\) strings; total length \(S=3+0+4+10+3=20\); maximum length \(L_{\max}=10\); average length \(L_{\text{avg}}=20/5=4\) code points. To compute file size, one must know the actual encoded byte count of each string.

**Exercise 2.** An algorithm traverses \(n\) strings and inspects every character of each string exactly once. Write the running time in terms of total length \(S\), then give an upper bound in terms of \(L_{\max}\).

**Answer hint:** The cost of stepping through elements and processing characters is \(\Theta(n+S)\). Since \(S\leq nL_{\max}\), an upper bound is \(O(n+nL_{\max})\), commonly written \(O(nL_{\max})\) when \(L_{\max}\geq1\). If there are empty strings or all strings are empty, keeping the expression \(O(n+S)\) describes it more accurately.

**Exercise 3.** A program retrieves a reference to the \(i\)-th string in an array, then prints the entire string. Why can we not conclude the entire operation costs \(O(1)\)?

**Answer hint:** Retrieving a reference by index may be \(O(1)\) in the RAM model, but printing the string must read and transmit its entire content. If the string has \(L_i\) content units or \(b_i\) encoded bytes, the output cost is at least proportional to that amount of data, such as \(\Omega(b_i)\) transmitted bytes.

## Conclusion

For arrays with fixed-size elements, the element count \(n\) is usually sufficient to describe data scale. For arrays of strings, records, or variable-length structures, one must include individual element lengths, total length, and possibly maximum length. For text, one must state clearly whether bytes, code units, code points, or grapheme clusters are being counted. These parameters help distinguish element-access cost from content-processing cost, while accurately describing memory, time, and transmitted data volume as input size grows.
