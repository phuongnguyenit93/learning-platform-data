# Value domain, alphabet, and key domain of a problem

When analyzing an algorithm, we do not just need to know how many input elements there are. We also need to know what values the elements can take, what symbols strings are built from, and which attributes of the data the algorithm uses for comparing, searching, or indexing. That information determines representation size, data structure choices, and even the complexity of the solution.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, evaluating correctness, time, memory, data transfer, and operation counts needs to be tied to a concrete representation model. This lesson distinguishes value domain, alphabet, and key domain; explains the relationship between the number of possible values and encoding length; and shows how those domains affect sorting, searching, hashing, tries, and algorithms on numeric data.

## 1. Three foundational concepts

### 1.1. Value domain

The **value domain** is the set of values that a variable, data field, or object in a problem is permitted to take. We usually denote this domain by \(\mathcal{V}\).

Examples:

- Integer exam scores from 0 to 100 have domain \(\mathcal{V}=\{0,1,\ldots,100\}\).
- Non-negative integers have domain \(\mathbb{N}\).
- A Boolean value has domain \(\{\text{false},\text{true}\}\).
- Geographic coordinates can be modeled using a real-number domain with constraints on value intervals and precision.

The value domain describes what is valid according to the specification. It does not necessarily equal the set of values that actually appear in a single run. If an array has 1,000 exam scores, the valid domain still has 101 values, whereas the set of actual scores might contain only 12 distinct values.

We must distinguish:

- **Valid domain**: all values allowed by the problem.
- **Observed value set**: the values actually present in a concrete input.
- **Number of distinct values**: the number of elements in the observed value set.

Let \(n\) be the number of input elements, \(U=|\mathcal{V}|\) be the number of values in a finite domain, and \(d\) be the number of distinct values appearing in an instance. We have \(d\le\min(n,U)\), yet we cannot assume \(d=U\) by default.

### 1.2. Alphabet

An **alphabet** is the set of symbols permitted for constructing strings. We usually denote the alphabet by \(\Sigma\), while \(\sigma=|\Sigma|\) is the number of symbols in the alphabet.

Examples:

- Binary strings use \(\Sigma=\{0,1\}\), so \(\sigma=2\).
- Decimal digit strings use \(\Sigma=\{0,1,\ldots,9\}\), so \(\sigma=10\).
- An identifier system might use uppercase Latin letters, digits, and hyphens.
- Unicode text has a very large character set; in a UTF-8 file, characters are encoded into variable-length byte sequences.

A string of length \(L\) over alphabet \(\Sigma\) has \(\sigma^L\) possibilities if every symbol can appear at every position. If lengths from 0 to \(L\) are allowed, the number of possible strings is:

\[
1+\sigma+\sigma^2+\cdots+\sigma^L
=\frac{\sigma^{L+1}-1}{\sigma-1},\qquad \sigma>1.
\]

This is the count of possible strings, not the length of a specific string. A string of length \(L\) has exactly \(L\) symbols; meanwhile, the number of distinct strings we can form grows exponentially in \(L\) when the alphabet has at least two symbols.

### 1.3. Key domain

In many problems, each object has multiple attributes, yet the algorithm uses only one attribute for comparing, searching, grouping, or indexing. That attribute is called the **key**.

Let \(R\) be the set of records and \(\kappa:R\rightarrow K\) be the key-extraction function. The set \(K\) is the **key domain** of the problem. For instance, a student record may contain student ID, full name, class, and score; if sorting by score then score is the key, whereas if looking up a profile then student ID may be the key.

The key domain does not necessarily coincide with the domain of the entire record:

- A record can contain many data fields, while the key is just one field or a tuple of fields.
- Multiple records can share the same key, such as multiple students having the same score.
- Keys can be integers, strings, dates, coordinate pairs, or a composite structure.

The key domain determines which operations are meaningful. Sorting requires an ordering relation on keys; a hash table requires a hash function and an equality check; a search tree requires a rule to determine whether a key is smaller or larger than the current key.

## 2. Value domain and representation length

The number of possible values usually relates directly to the number of bits needed to encode them. If a finite domain has \(U\) values and every value must be distinguishable, a fixed binary code must use at least:

\[
w=\lceil\log_2 U\rceil
\]

bits per value. If \(U=1\), information-theoretically no bits are needed to distinguish values, though practical storage formats may still use at least one bit or a fixed-width field.

For example, the domain of exam scores from 0 to 100 has \(U=101\) values. We need at least \(\lceil\log_2 101\rceil=7\) bits to encode one score if using a fixed binary code. An 8-bit field is also sufficient, even though some 8-bit codes do not represent valid scores.

For a domain consisting of integers from 0 to \(U-1\), the number of bits per value is usually \(\lceil\log_2 U\rceil\). If values are unbounded integers, representation length depends on the value itself. A non-negative integer \(x>0\) requires \(\lfloor\log_2 x\rfloor+1\) bits in standard binary representation.

### 2.1. Finite domains and infinite domains

A finite domain has a definite number of elements. For example, a byte has 256 values, Boolean has 2 values, and integer exam scores 0–100 have 101 values. With such domains, a direct-address table can be used if the number of values is small enough.

Infinite domains such as \(\mathbb{N}\), \(\mathbb{Z}\), finite strings over an alphabet, or the set of rational numbers cannot be stored using a table with one slot for every value. We must represent each value using a finite encoding and choose an appropriate data structure.

In a computer, a fixed-width integer type effectively has a finite domain. For example, a \(w\)-bit unsigned integer has \(2^w\) bit patterns. However, a mathematical problem may describe integers of unbounded magnitude; in bit-level analysis, the length of the number is part of the input size.

### 2.2. Valid domains can be sparse

A domain having a large value range does not mean every value appears. For example, identifiers may lie in the range from 0 to one billion, yet a file contains only a few thousand IDs. Allocating an array of one billion slots just to store a few thousand records wastes memory.

In this case, we usually use hash tables, search trees, sorting the observed keys, or coordinate compression. Coordinate compression maps the distinct observed values into consecutive indices \(0,1,\ldots,d-1\), where \(d\) is the number of distinct keys. The mapping preserves order if we sort the values before assigning indices.

For example, the key set \(\{100, 9000, 10^9\}\) can be mapped to \(\{0,1,2\}\). After compression, an algorithm can use an array of size 3 to store information in key order. Creating the mapping also has a cost: sorting the distinct keys or using a data structure to determine each key's rank.

## 3. Alphabet determines string count and processing cost

Suppose each symbol is chosen from an alphabet with \(\sigma\) elements. A string of \(L\) symbols has \(\sigma^L\) possibilities. If each symbol is encoded with a fixed code, the number of bits per symbol needs at least \(\lceil\log_2\sigma\rceil\), so the string has representation length approximately:

\[
m=\Theta(L\log\sigma)
\]

bits when \(\sigma\) is fixed or encoding per symbol is fixed.

If the alphabet varies with the input, the cost of describing the alphabet or encoding rules must also be counted. With variable-length encodings like UTF-8, byte count does not necessarily equal symbol count times a single constant for a specific string; one should measure by actual byte counts or state suitable bounds.

### 3.1. Fixed-length and variable-length strings

With \(n\) strings, each exactly \(L\) symbols long, the total number of symbols is \(nL\). If the alphabet is fixed and each symbol uses a fixed number of bits, total size is \(\Theta(nL)\).

If the \(i\)-th string has length \(L_i\), the total number of symbols is:

\[
M=\sum_{i=1}^{n}L_i.
\]

When sequentially processing all symbols, the cost is usually expressed in terms of \(M\), possibly plus initialization cost in terms of the number of strings \(n\).

### 3.2. Lexicographic order

For strings, lexicographic order compares symbols from left to right. At the first differing position, the string with the smaller symbol is ordered first. If one string is a prefix of the other, the shorter string comes first under standard dictionary convention.

For example, with alphabet \(a<b<c\):

\[
\text{an}<\text{ana}<\text{ba}<\text{cab}.
\]

To compare two strings, in the worst case one may have to inspect the entire common prefix. If two strings have maximum length \(L\), a single comparison can take \(O(L)\) time. Consequently, sorting \(n\) strings using a comparison algorithm making \(O(n\log n)\) comparisons can take up to \(O(nL\log n)\) time when every comparison must examine \(O(L)\) symbols.

For variable-length strings, using total length \(M\) can describe the cost of reading and traversing symbols more accurately than using only the string count \(n\).

### 3.3. Characters, bytes, and displayed characters

In text data, the following concepts differ:

- A byte is an 8-bit storage unit.
- A Unicode code point is a value in the Unicode code space.
- A grapheme cluster is close to a character as perceived by a user when reading.

A displayed character can consist of multiple code points, and a code point can be encoded using multiple bytes in UTF-8. Therefore, algorithms processing files byte-by-byte should use byte count as size; algorithms processing code points or grapheme clusters need to state the decoding step and boundary-detection method clearly.

String comparison also needs to specify normalization and ordering rules. Two strings can render identically yet have different Unicode representations. If the problem treats them as equivalent, normalization or an equivalence comparison must be defined before hashing, searching, or sorting.

## 4. Key domain and comparison relations

A key is useful to an algorithm only when we know how to compare or identify it. For sorting problems, we need a consistent ordering rule. For lookup problems, we need to determine when two keys are considered equal.

### 4.1. Single keys and composite keys

A single key is one value such as an ID number, age, or score. A composite key consists of multiple fields, for example:

\[
\kappa(r)=(\text{score},\text{full name},\text{student ID}).
\]

Composite keys can be compared lexicographically: compare score first; if equal, compare full name; if still equal, compare student ID. This rule induces a deterministic order among records if the last component is unique.

The representation size of a composite key depends on all components. If the \(j\)-th component requires \(b_j\) bits, the key encoding length is roughly the sum of component lengths plus separation or header cost:

\[
|\operatorname{enc}(\kappa)|=
\Theta\left(\sum_j b_j+\text{formatting cost}\right).
\]

### 4.2. Keys may have duplicates

The key domain usually has many values, yet an input may contain multiple records with the same key. For example, multiple transactions on the same date or multiple students with the same score.

If the algorithm must preserve the original relative order among records with equal keys, we need a stable sorting algorithm or to append the original sequence index to the composite key. If we only need to group records by key, a hash table or sorting followed by scanning equal groups can be used.

Key comparison must distinguish three outcomes: less than, equal to, and greater than. For data with normalization rules, two different representations can be treated as the same key. For example, case-insensitive identifiers may need normalization before comparing and hashing.

### 4.3. Total order and partial order

Some key domains have a total order: for any two keys \(a,b\), we can determine \(a<b\), \(a=b\), or \(a>b\). Integers and strings under a defined lexicographic rule are examples.

Some relations are only partial orders. For instance, sets have the subset inclusion relation: two sets \(A,B\) might not contain each other, so one cannot say which set is smaller under this relation. Standard sorting algorithms require a total order rule or a comparison rule compatible with output requirements. Comparison-based sorting algorithms cannot be directly applied if the supplied relation does not satisfy the necessary properties.

## 5. How the key domain affects algorithm selection

Knowing the size and structure of the key domain can enable specialized algorithms faster than general-purpose ones.

### 5.1. Direct-address tables and counting sort

If keys are integers in a small domain \(\{0,1,\ldots,U-1\}\), we can use a counting array \(count[0\ldots U-1]\). Each input element increments the counter at the corresponding key. Then, iterate through keys in order to produce the result.

~~~text
countingSort(A, U):
    count = array of U zeros
    for value in A:
        count[value] += 1

    output = empty list
    for key = 0 to U - 1:
        repeat count[key] times:
            append key to output
    return output
~~~

If there are \(n\) elements, initializing and scanning the counting array takes \(O(U)\), while counting and outputting elements takes \(O(n+U)\). Total time is:

\[
T(n,U)=O(n+U).
\]

Memory for the counting array is \(O(U)\); if creating a separate output list, an additional \(O(n)\) is needed. When \(U\) is small compared to \(n\), this approach can be faster than \(O(n\log n)\) comparison-based sorting. When \(U\) is very large compared to \(n\), initializing the counting array can waste time and memory.

For example, sorting integer exam scores from 0 to 100 has \(U=101\). Even with millions of records, a 101-slot counting array is small. But if keys are ID numbers in the range 0 to \(10^9\) and the input has only a few thousand IDs, a direct-address table can be too large; coordinate compression or a hash table is usually more suitable.

### 5.2. Radix sort

If keys are \(w\)-bit integers, we can split keys into digits in base \(b\). The number of digits to process is approximately:

\[
d=\left\lceil\log_b(2^w)\right\rceil.
\]

If each pass uses a stable algorithm costing \(O(n+b)\), such as counting sort by digit, total time is:

\[
T(n,w,b)=O\big(d(n+b)\big).
\]

An implementation using an extra output buffer per pass typically requires \(O(n+b)\) auxiliary memory; the exact figure depends on how counters and buffers are organized.

With fixed \(b\), \(d\) is proportional to \(w\). If keys have a fixed width under the machine format, the number of passes can be treated as a constant in a word-RAM analysis; if width grows with the input, parameter \(w\) or \(d\) must be kept in the formula.

Radix sort exploits the representation structure of keys, so it is not constrained by the comparison-only model lower bound like general sorting algorithms. In return, the algorithm needs a way to extract digits and a stable sort for each pass.

### 5.3. Lower bound for comparison-based sorting

If there are \(n\) distinct keys and an algorithm is only allowed to learn relationships between keys via comparisons, each sorted outcome corresponds to a possible ordering of the \(n\) keys. There are \(n!\) orderings, so a comparison decision tree must have at least \(n!\) leaves. A binary tree of height \(h\) has at most \(2^h\) leaves, therefore:

\[
2^h\ge n!
\quad\Rightarrow\quad
h\ge\log_2(n!)=\Omega(n\log n).
\]

Thus, in the comparison model, sorting \(n\) distinct keys has a worst-case lower bound of \(\Omega(n\log n)\) comparisons.

This conclusion relies on the model assumption: the algorithm uses only comparison results. If keys are integers belonging to a known small domain, an algorithm can access directly by value or process digit by digit, so the comparison lower bound does not apply. This is why the key domain can change algorithm choice.

## 6. How the key domain affects searching and hashing

### 6.1. Order-based searching

Binary search requires a key domain with a consistent ordering rule and data already sorted according to that rule. Each comparison eliminates a portion of the search region, so the number of comparisons is \(O(\log n)\). However, if comparing two keys costs \(C_{\text{cmp}}\), execution time is \(O(C_{\text{cmp}}\log n)\), excluding data access costs.

With strings of maximum length \(L\), a comparison can take \(O(L)\), so binary search can take \(O(L\log n)\) time in the worst case. If keys have structure allowing faster comparison, the cost can be lower.

### 6.2. Hash tables

A hash table maps the key domain \(K\) into a finite set of indices:

\[
h:K\rightarrow\{0,1,\ldots,m-1\},
\]

where \(m\) is the number of slots in the table. If the key domain is larger than the number of slots, multiple keys can map to the same index. That phenomenon is called a collision.

A hash function need not be a one-to-one mapping. A hash table must have a collision-handling mechanism, such as chaining or open addressing, and still needs an equality check to confirm the target key. Expected lookup time is usually described as \(O(1)\) when assumptions about the hash function, key distribution, and load factor are met; the worst case can be \(O(n)\).

If keys are strings, the cost of computing the hash function usually depends on string length. A lookup is called \(O(1)\) in terms of table operations when treating hash computation and key comparison as constant; in a character- or byte-level model, the cost of reading the key can be \(O(L)\).

### 6.3. Coordinate compression and sparse key mapping

When keys are large integers yet only few distinct values exist, coordinate compression turns observed keys into consecutive ranks. The process usually consists of:

1. Copying or collecting the keys to be compressed.
2. Sorting and removing duplicate keys.
3. Assigning ranks 0 to \(d-1\) to the distinct keys in increasing order.
4. Replacing each key with its corresponding rank.

If there are \(n\) keys, the sorting step takes \(O(n\log n)\) in the comparison model; rank assignment and mapping can be done via \(O(\log d)\) binary search per key or an appropriate lookup table. After compression, array-based structures can use \(O(d)\) space instead of depending on the largest key value.

Coordinate compression preserves the order among keys, but does not preserve arithmetic distances. For example, keys 10, 1000, and 1,000,000 can be mapped to 0, 1, and 2. Order comparisons remain valid, but computing differences or distances on the ranks no longer represents the original differences.

## 7. Alphabet affects tries and string processing

A trie stores strings symbol by symbol. Each node corresponds to a prefix; outgoing edges from a node are labeled with the next symbol. With an alphabet of \(\sigma\) symbols, an implementation can use an array of \(\sigma\) pointers at each node, or use a hash table/edge list to store only the symbols that actually occur.

If there are \(n\) strings with total length \(M\), the number of trie nodes does not exceed \(1+M\). Inserting or searching for a string of length \(L\) takes \(O(L)\) symbol-traversal steps, assuming edge lookup by symbol has constant cost. However, memory per node depends on how edges are represented:

- A pointer array may require \(O(\sigma)\) slots per node, fast when \(\sigma\) is small but memory-heavy when the alphabet is large.
- An edge list stores only occurring branches, more economical when the trie is sparse though edge lookup can be slow if the list is long.
- An edge hash table can give fast expected lookup, but needs extra memory and collision handling.

Therefore, not only string length \(M\), but also alphabet size \(\sigma\) and branching density affect structure choice.

## 8. Choosing the right parameters in complexity analysis

A complexity formula is meaningful only when parameters are clearly defined. For problems with keys or strings, common parameters include:

| Symbol | Meaning |
|---|---|
| \(n\) | Number of input records or keys |
| \(U\) | Number of values in a finite domain |
| \(d\) | Number of distinct keys that actually appear |
| \(\sigma\) | Number of symbols in the alphabet |
| \(L\) | Maximum length of a key or string |
| \(M\) | Total length of strings or variable-length keys |
| \(w\) | Number of bits representing a fixed key |

Examples:

- Counting sort takes \(O(n+U)\) time and \(O(U)\) memory for the counting array, possibly plus \(O(n)\) for output.
- Comparison-based sorting makes \(O(n\log n)\) comparisons, but if one key comparison takes \(O(L)\), time can be \(O(nL\log n)\).
- A trie over a set of strings with total length \(M\) has \(O(M)\) nodes; memory cost also depends on the number of possible branches per node and how edges are stored.
- Radix sort on \(w\)-bit keys in base \(b\) has \(d=\lceil w/\log_2 b\rceil\) passes, taking \(O(d(n+b))\) time when each pass uses stable counting sort.

One should not replace all parameters with one variable \(n\) if doing so hides the difference between element count and key domain. For example, two inputs both with one million elements—where one has only 101 keys and the other has sparsely distributed 64-bit integer keys—can suit very different algorithms.

## 9. Procedure for analyzing value domain and key domain

When reading a problem statement, perform the following steps:

1. **Identify objects and records.** What fields does each element contain?
2. **Identify the valid domain.** What type, bounds, normalization rules, and special values does each field have?
3. **Identify the key.** Which attribute is used for sorting, searching, grouping, or indexing?
4. **Identify domain cardinality.** Does the key domain have \(U\) finite values, is it an encoded infinite domain, or is it a sparse value set?
5. **Identify alphabet and lengths.** For string keys, one must know \(\sigma\), maximum length \(L\), total length \(M\), and comparison rules.
6. **Choose a representation.** Direct-address table, compressed array, trie, hash table, search tree, or another structure?
7. **Count resources by the right parameters.** Separate costs in terms of \(n,U,d,\sigma,L,M,w\) when they play independent roles.
8. **Check algorithm assumptions.** Comparison lower bounds, expected hashing time, or array access costs all depend on the specific model and conditions.

## 10. Common mistakes

- **Equating the valid domain with observed values.** A domain can be huge even if an input uses only a few keys.
- **Equating element count with distinct key count.** Multiple records can share keys; element count \(n\) and distinct key count \(d\) are two different parameters.
- **Choosing a direct-address table for too large a domain.** An array of size \(U\) can be wasteful when \(U\gg n\).
- **Applying comparison lower bounds outside the comparison model.** Counting or radix algorithms exploit key domain structure and are not bound by comparison decision-tree arguments.
- **Ignoring string comparison cost.** A single comparison does not necessarily take constant time if multiple symbols must be read.
- **Confusing bytes with characters.** UTF-8 and variable-length encodings make byte counts differ from code point counts.
- **Using composite keys without defining an order.** One must state field priority order and how ties are handled.
- **Assuming hash functions have no collisions.** A large key domain mapped into a finite table means collisions can occur and must be handled.
- **Compressing coordinates and then using ranks as original values.** Compression preserves order but does not preserve arithmetic distances.

## 11. Synthesis example: choosing algorithms for three key domains

Suppose we need to sort \(n\) records in ascending key order. Consider three situations:

| Situation | Key domain | Approach | Considerations |
|---|---|---|---|
| Exam scores | Integers 0–100, \(U=101\) | Counting sort | Small \(O(U)\) memory; may need to preserve records and ensure stability |
| 64-bit IDs | Very large domain, sparse observed values | Radix sort or comparison sort | Radix exploits bit width; comparison can be simpler when keys already have a machine type |
| Usernames | Strings, variable alphabet and length | Lexicographic sort, trie, or string index structure | Comparison cost depends on common prefixes and total length |

No single algorithm is always best for all three situations. For exam scores, a counting table is small and simple. For IDs, a direct-address table can be too large. For usernames, one must define normalization rules, case sensitivity, and string order before choosing a structure.

## 12. Self-check

**Question 1.** A score field accepts integers from 0 to 100. How many elements does the value domain have, and at least how many bits are needed for a fixed binary code?

**Answer:** There are \(U=101\) values. \(\lceil\log_2 101\rceil=7\) bits are needed per value.

**Question 2.** There are \(n\) records yet only \(d\) distinct keys. Which relationship always holds between \(d,n\)?

**Answer:** \(d\le n\). If the key domain is finite with \(U\) values, then \(d\le U\) also holds.

**Question 3.** Why is counting sort suitable for exam scores 0–100 yet potentially unsuitable for IDs from 0 to one billion?

**Answer:** Counting sort requires time and memory depending on \(U\). With \(U=101\), the counting array is small; with very large \(U\) and small \(n\), initializing a direct-address table causes waste.

**Question 4.** How much time can a single comparison of two strings of maximum length \(L\) take in the worst case?

**Answer:** \(O(L)\), because it needs to inspect up to the first differing position or the end of a string.

**Question 5.** Why must a hash function from a large key domain into a finite table handle collisions?

**Answer:** Multiple distinct keys can be mapped into the same slot. Mapping from a large domain into a finite index set is not guaranteed to be one-to-one.

**Question 6.** Does coordinate compression preserve arithmetic distances between keys?

**Answer:** No. Coordinate compression preserves order among distinct values but replaces distances with rank differences.

---

The value domain tells us which values are valid; the alphabet tells us which symbols strings are built from; the key domain tells us which record attribute the algorithm operates on. Identify all three before choosing data structures and writing complexity functions. By keeping element count, domain size, distinct key count, and encoding length separate, we can accurately explain why an algorithm fits one form of data yet is unsuitable for another.
