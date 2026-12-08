# Comparing Suffix Trees and Suffix Arrays by Space and Query Operations

When searching for a string pattern inside a large text, there are two classic index structures: **suffix trees** and **suffix arrays**. Both sort or organize all suffixes of the text to turn repeated substring queries into operations on a prebuilt index.

The two structures share the same goal yet differ in representation. A suffix tree is a compressed tree, allowing traversal along pattern characters to reach the corresponding leaf region. A suffix array stores only suffix starting positions in lexicographical order; patterns are searched via binary search on that position sequence. Suffix arrays are usually more compact and cache-friendly. Suffix trees can answer certain queries directly and faster, yet require many pointers, nodes, and allocation overhead.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it emphasizes invariants, operations, and time/space complexity to select suitable structures. This lesson focuses on **comparing suffix trees and suffix arrays by space and query operations**, covering representation, construction, pattern search, counting and listing occurrences, LCP, repeated queries, update limits, and workload-based selection.

After this lesson, you can:

- Distinguish suffix tries, compressed suffix trees, suffix arrays, and LCP arrays.
- Explain why a suffix tree has linear asymptotic size yet still consumes substantial real-world memory.
- Explain how a suffix array stores suffix starting positions instead of copying entire suffixes.
- Compare construction time and space of the two structures.
- Analyze pattern search, occurrence counting, and listing occurrence positions.
- Use an LCP array to find the longest repeated substring and count distinct substrings.
- Recognize the role of sentinels, Unicode, and character units.
- Select a structure based on query volume, query types, memory, and update needs.

## 1. The String Indexing Problem

Given a text `T` of length `n`, we want to answer many queries about a pattern string `P` of length `m`:

- Does `P` occur in `T`?
- At which positions does `P` occur?
- How many times does `P` occur?
- How long a prefix do two suffixes of `T` share?
- What is the longest repeated substring in `T`?
- How many distinct substrings exist in `T`?

If scanning the text directly for each query, a single simple pattern search costs up to `O(nm)` under naive matching. When many queries run against the same text, we can pay the index construction cost once and reuse it.

Let `n` be text length, `m` be pattern length, and `k` be the number of times the pattern occurs. Both structures in this lesson index the set of all suffixes:

```text
T = banana

Suffixes:
0: banana
1: anana
2: nana
3: ana
4: na
5: a
```

Each suffix is a string starting at a position in the text and extending to the end of the text.

## 2. Suffix Tree

A suffix tree is a **compressed trie of all suffixes** of the text. A regular trie creates one edge per character; a suffix tree merges consecutive single-branch paths into one edge labeled with a slice of the text.

### 2.1. Why Is Compression Needed?

If a separate trie is built for every suffix without compression, the number of stored characters can be:

`n + (n-1) + ... + 1 = n(n+1)/2 = O(n²)`.

That is an uncompressed suffix trie, which can require quadratic space.

A suffix tree compresses single-branch paths. Instead of copying strings onto every edge, an edge typically stores two indices `[start, end)` pointing into the original text:

```text
edge.label = T[start:end]

Edge label is referenced from the text,
no new string copy needs to be created.
```

With the text ending in a unique terminator symbol appearing nowhere else (sentinel), the suffix tree has `O(n)` nodes and edges. There are `n+1` leaves if counting the suffix starting at the sentinel; internal nodes are also linearly bounded.

### 2.2. Role of the Sentinel

One suffix can be a prefix of another suffix. For instance, in text `banana`, suffix `ana` is a prefix of `anana`. Appending a unique sentinel like `$` at the end of the text:

`banana$`

ensures every suffix ends with a unique symbol and corresponds to its own distinct leaf in the suffix tree.

The sentinel must:

- Not appear in the original data.
- Have a consistent ordering with the alphabet used by the algorithm.
- Be excluded from results when reporting positions or substrings of the original text.

If the alphabet permits all byte values or all code points, represent the sentinel as an out-of-range value, or convert characters to integers and reserve a dedicated terminator code.

### 2.3. Searching for a Pattern in a Suffix Tree

To search for pattern `P`:

1. Start at the root.
2. Select the edge starting with the next character of `P`.
3. Compare characters of `P` against the edge label.
4. If a character mismatches or no edge exists, the pattern does not occur.
5. If all of `P` is read, the pattern occurs; starting positions of occurrences lie at the leaves in the subtree of the match point.

A pattern can end **in the middle of an edge label**. The pattern does not have to end exactly at a node. If the entire pattern matches a leading portion of an edge label, every leaf below that edge represents a suffix starting with the pattern.

Example:

```text
Pattern P = "ana"

Walk from root along edges with matching labels:
    "a" -> "na..."

Once "ana" has been read, all suffixes in this region
have prefix "ana".
```

### 2.4. Query Cost

If edge lookup at each node takes `O(1)` average time (e.g., character-keyed dictionary), searching for a pattern of length `m` takes `O(m)` time. If edge lists are stored sorted and branches are found via binary search, edge selection depends on node degree, typically adding a factor of `O(log σ)` for alphabet size `σ`.

After reaching the match point:

- Existence check only: `O(m)`.
- Count occurrences: `O(m)` if each node maintains the leaf count in its subtree; otherwise leaves must be traversed or counted.
- List `k` positions: `O(m+k)` by traversing the subtree and emitting each leaf once.

These costs assume the node structure is already built and edges use indices into the text rather than copying label strings.

## 3. Suffix Array

A suffix array stores starting positions of all suffixes, sorted in lexicographical order. It does not store copies of each suffix.

For `T = banana`, suffixes in lexicographical order:

| Rank | Start position | Suffix |
| ---: | ---: | --- |
| 0 | 5 | `a` |
| 1 | 3 | `ana` |
| 2 | 1 | `anana` |
| 3 | 0 | `banana` |
| 4 | 4 | `na` |
| 5 | 2 | `nana` |

Thus:

`SA = [5, 3, 1, 0, 4, 2]`

### 3.1. Ordering Invariant

With `SA[i]` being the start position of the suffix at rank `i`, the sequence must satisfy:

`T[SA[0]:] < T[SA[1]:] < ... < T[SA[n-1]:]`

in lexicographical order.

Key point: each element of SA is just an **integer index**. When comparing or querying, we access the original text starting from that position.

### 3.2. Pattern Search via Binary Search

Suffixes starting with the same pattern `P` sit contiguously in the suffix array. The reason is that lexicographical order groups all strings sharing a prefix into a contiguous interval.

We find:

- `left`: first position whose suffix is not less than `P` under prefix comparison.
- `right`: first position whose suffix is greater than the region starting with `P`.

Occurrences lie in the slice `SA[left:right]`.

Since both bounds are found via binary search, there are `O(log n)` steps. Each suffix-to-pattern comparison may read up to `m` characters, so basic search costs:

`O(m log n)`.

Counting occurrences simply takes:

`k = right - left`.

Listing occurrence positions emits values in `SA[left:right]`, taking an extra `O(k)` time. These positions are ordered lexicographically by suffix, not ascending by position in the text; if text order is required, sort the `k` positions additionally.

### 3.3. LCP Array

**LCP** (*Longest Common Prefix*) is the length of the longest common prefix of two strings.

The LCP array is typically defined as:

`LCP[i] = LCP(T[SA[i-1]:], T[SA[i]:])`

with `LCP[0] = 0`.

Example:

| `i` | `SA[i]` | Suffix | `LCP[i]` with previous suffix |
| ---: | ---: | --- | ---: |
| 0 | 5 | `a` | 0 |
| 1 | 3 | `ana` | 1 |
| 2 | 1 | `anana` | 3 |
| 3 | 0 | `banana` | 0 |
| 4 | 4 | `na` | 0 |
| 5 | 2 | `nana` | 2 |

`LCP = [0, 1, 3, 0, 0, 2]`.

The LCP array adds information about how similar adjacent suffixes are. It answers repeated-substring problems and can speed up pattern search when paired with LCP-aware binary search.

### 3.4. Search Using LCP

Basic binary search may re-compare many leading pattern characters at each step. An enhanced implementation tracks how many characters already matched between the pattern and the two boundary suffixes; LCP between suffixes helps deduce part of the comparison at the midpoint.

With proper LCP-aware search, inspected characters can drop to `O(m + log n)` per query, instead of repeating up to `m` characters at each step. LCP maintenance at both bounds must be implemented properly; merely having an LCP array while still running naive binary search does not automatically achieve this bound.

The LCP array can also pair with RMQ (*Range Minimum Query*) to obtain the LCP of any two suffixes after preprocessing. If `rank[i]` is the rank of the suffix starting at `i`, the LCP between two suffixes is the minimum over the LCP array segment between those two ranks.

## 4. Constructing the Two Structures

Let `n` be text length (excluding sentinel).

| Index | Common Construction | Construction Time | Index Space |
| --- | --- | --- | --- |
| Suffix tree | Ukkonen's or equivalent linear algorithm | `O(n)` with integer alphabet and suitable transition structure | `O(n)` machine words |
| Suffix array | Prefix doubling, SA-IS, or other suffix sorting algorithm | Prefix doubling `O(n log n)` with radix/counting sort; `O(n log² n)` with comparison sort; SA-IS `O(n)` for integer alphabet | `O(n)` integers |
| LCP array | Kasai after building SA | `O(n)` | `O(n)` integers |

Linear bounds depend on assumptions about the alphabet and transition lookup representation. If each suffix tree node uses a general-purpose dictionary, practical hashing and allocation costs remain substantial.

### 4.1. Prefix Doubling for Suffix Arrays

The idea is to sort suffixes by prefixes of doubling length:

1. Initially, rank each position by its first character.
2. In round of length `k`, sort by rank pairs `(rank[i], rank[i+k])`.
3. Assign new ranks to distinct pairs.
4. Double `k` until all suffixes have distinct ranks.

If pairs are sorted via comparison sort, each round takes `O(n log n)` over `O(log n)` rounds, totaling `O(n log² n)`. Using radix/counting sort on integer keys brings each round to `O(n)`, totaling `O(n log n)`.

### 4.2. Kasai's Algorithm for LCP

Once SA is available, Kasai builds LCP in `O(n)`:

- Create `rank[position]` as the rank of the suffix starting at that position.
- Iterate text positions from left to right.
- Compare the current suffix with the suffix immediately preceding it in SA.
- Exploit the fact that LCP at the next position drops by at most one character after stripping the first character.

The algorithm does not restart comparisons from zero for every pair; variable `h` is preserved across iterations so total increments/decrements of `h` are linear.

## 5. Space: Why Are Suffix Arrays Usually More Compact?

Both compressed suffix trees and suffix arrays have `O(n)` asymptotic size, yet actual byte counts differ markedly.

### 5.1. Memory of a Suffix Tree

A suffix tree typically requires:

- One leaf node per suffix.
- Internal nodes for branching.
- Edge list or map at each node.
- Pointers to parent/children or equivalent link structure.
- Two indices `start/end` per edge label when labels reference the text.
- Metadata such as subtree leaf count, suffix links, or query-helper fields depending on the variant.

Nodes and edges number `O(n)`, yet each node carries multiple fields and pointers. In implementations using individually allocated objects, allocator overhead, alignment, and hash maps can vastly exceed the raw source character size.

Do not copy full edge labels into standalone strings: that can defeat the linear space bound and consume quadratic memory. Store labels as `[start, end)` slices of the text.

### 5.2. Memory of a Suffix Array

A basic suffix array needs `n` integers for starting positions. Using 32-bit indices when `n` fits within range, SA alone occupies roughly `4n` bytes. With 64-bit indices, roughly `8n` bytes.

If also storing an LCP array of the same index width:

- SA: about `4n` bytes with 32-bit integers.
- LCP: about `4n` bytes.
- Combined two arrays: about `8n` bytes, excluding the text and auxiliary structures.

These estimates assume packed contiguous integer arrays such as typed arrays or vectors in systems languages. A Python `list[int]` has much larger pointer and integer-object overhead.

### 5.3. Memory Comparison Table

| Component | Compressed Suffix Tree | Suffix Array |
| --- | --- | --- |
| Representation per suffix | Leaf in tree | One integer in SA |
| Edge label | Slice reference into text | No edge labels |
| Structural links | Many pointers/child maps | Two contiguous arrays suffice for SA + LCP |
| Node/value count | `O(n)` with large constant factor | `O(n)` integers |
| Query metadata | Can store leaf count, suffix link, depth | Can add LCP, RMQ, rank |
| Locality | Often scattered due to nodes and pointers | Better due to contiguous arrays |
| Allocation overhead | Typically high | Typically low |

### 5.4. Estimation Example

Suppose a text has `n = 1,000,000` units and uses 32-bit indices:

| Component | Approximate Size |
| --- | ---: |
| Suffix array | 4 MB |
| LCP array | 4 MB |
| SA + LCP | 8 MB |

These figures exclude the original text, temporary ranks during construction, RMQ, or program memory. A suffix tree also requires `O(n)` machine words, yet many pointers and per-node objects make actual byte usage heavily implementation-dependent and usually much larger.

This is why suffix arrays are typically preferred when texts are huge and RAM budgets are tight.

## 6. Comparing Core Queries

Let:

- `n`: text length.
- `m`: pattern length.
- `k`: number of pattern occurrences.
- `σ`: alphabet size.

The table below assumes the suffix tree has an efficient edge lookup structure; the suffix array uses basic binary search unless LCP-aware is stated.

| Query | Suffix Tree | Suffix Array |
| --- | --- | --- |
| Check pattern existence | `O(m)` with `O(1)` edge lookup | `O(m log n)` basic; `O(m + log n)` possible with LCP-aware |
| Count occurrences | `O(m)` if storing leaf count per subtree | `O(m log n)` basic via two bounds; take interval width |
| List `k` positions | `O(m+k)` | `O(m log n+k)` basic |
| Longest repeated substring | Traverse internal nodes by depth | `O(n)` from max LCP |
| Count distinct substrings | Derivable from path/edge label lengths | `O(n)` from SA + LCP |
| LCP of two arbitrary suffixes | LCA in suffix tree after preprocessing | RMQ on LCP array after preprocessing |

Neither column wins unconditionally. Suffix trees shine when many subtree-based queries are needed and can be answered by walking the pattern. Suffix arrays shine when keeping the index small, scanning sequentially, or using LCP/RMQ for specialized queries.

### 6.1. Existence and Occurrence Counting

In a suffix tree, after finding the match point of `P`, if the subtree has `k` leaves, then `P` occurs `k` times. If leaf counts are stored at each node, counting just reads that number.

In a suffix array, all suffixes starting with `P` lie in the interval `[left, right)`. Occurrence count is:

`k = right - left`.

SA therefore answers counting queries very conveniently once the two bounds are found.

### 6.2. Listing Occurrence Positions

A suffix tree visits leaves under the match point and reads each suffix's start index. For `k` occurrences, output cost is `O(k)`.

A suffix array extracts indices `SA[left:right]`. They are ordered lexicographically by suffix, not by ascending position in the text. If an ascending list of positions is required, sorting `k` indices takes `O(k log k)`.

### 6.3. Longest Repeated Substring

Two adjacent suffixes in SA with the largest LCP yield a longest repeated substring:

`longest_repeated_length = max(LCP)`.

For `banana`, `max(LCP)=3`; one longest repeated substring is `ana`.

In a suffix tree, a repeated substring corresponds to a path from the root to an internal node with at least two leaves beneath it. The character depth of the deepest such internal node gives the length of the longest repeated substring.

### 6.4. Counting Distinct Substrings

A text of length `n` has `n(n+1)/2` total non-empty substrings when counting positional repeats.

With a suffix array and LCP, the number of distinct substrings is:

```text
distinct_substrings
    = n(n+1)/2 - sum(LCP[i], i=0..n-1)
```

Each suffix contributes its non-empty prefixes. Prefixes already present in the preceding suffix are counted in LCP, so subtracting the LCP sum removes duplicates.

For `banana`, `n=6` and the LCP sum is `6`:

`6*7/2 - 6 = 15` distinct substrings.

## 7. Python Implementation of Suffix Array and LCP

The code below uses **prefix doubling with comparison sort** for illustration. It is not the fastest construction algorithm: its complexity is `O(n log² n)`. In large applications, use SA-IS, radix/counting sort, or an optimized library.

### 7.1. Building the Suffix Array

The idea is to sort suffixes by prefixes of doubling length:

1. Initially, rank each position by its first character.
2. In round of length `k`, sort by rank pairs `(rank[i], rank[i+k])`.
3. Assign new ranks to distinct pairs.
4. Double `k` until all suffixes have distinct ranks.

```python
def build_suffix_array(text: str) -> list[int]:
    n = len(text)
    if n == 0:
        return []

    sa = list(range(n))
    rank = [ord(char) for char in text]
    width = 1

    while width < n:
        def sort_key(start: int):
            second = rank[start + width] if start + width < n else -1
            return (rank[start], second)

        sa.sort(key=sort_key)

        new_rank = [0] * n
        for i in range(1, n):
            previous = sa[i - 1]
            current = sa[i]

            previous_key = (
                rank[previous],
                rank[previous + width] if previous + width < n else -1,
            )
            current_key = (
                rank[current],
                rank[current + width] if current + width < n else -1,
            )
            new_rank[current] = (
                new_rank[previous] + (current_key != previous_key)
            )

        rank = new_rank
        if rank[sa[-1]] == n - 1:
            break
        width *= 2

    return sa
```

The algorithm never creates substrings `text[i:]` for each suffix, avoiding copying `O(n²)` total characters. It sorts only integer rank pairs.

### 7.2. Building LCP with Kasai

```python
def build_lcp(text: str, sa: list[int]) -> list[int]:
    n = len(text)
    if n == 0:
        return []

    rank = [0] * n
    for order, start in enumerate(sa):
        rank[start] = order

    lcp = [0] * n
    matched = 0

    for start in range(n):
        order = rank[start]
        if order == 0:
            matched = 0
            continue

        previous_start = sa[order - 1]
        while (
            start + matched < n
            and previous_start + matched < n
            and text[start + matched] == text[previous_start + matched]
        ):
            matched += 1

        lcp[order] = matched
        if matched:
            matched -= 1

    return lcp
```

The function's convention is `lcp[i]` comparing the suffix at `sa[i]` with the suffix immediately before it at `sa[i-1]`; `lcp[0]=0`.

### 7.3. Finding the Suffix Interval Starting with a Pattern

The comparison function returns:

- `-1` if the suffix is smaller than the pattern in prefix order.
- `0` if the suffix starts with the entire pattern.
- `1` if the suffix is greater than the pattern.

```python
def compare_suffix_to_pattern(
    text: str,
    suffix_start: int,
    pattern: str,
) -> int:
    offset = 0

    while offset < len(pattern) and suffix_start + offset < len(text):
        a = text[suffix_start + offset]
        b = pattern[offset]
        if a < b:
            return -1
        if a > b:
            return 1
        offset += 1

    if offset == len(pattern):
        return 0  # Pattern is a prefix of the suffix.
    return -1  # Suffix ends before matching the full pattern.


def suffix_interval(
    text: str,
    sa: list[int],
    pattern: str,
) -> tuple[int, int]:
    n = len(sa)

    # Left bound: first element with compare >= 0.
    low, high = 0, n
    while low < high:
        mid = (low + high) // 2
        if compare_suffix_to_pattern(text, sa[mid], pattern) < 0:
            low = mid + 1
        else:
            high = mid
    left = low

    # Right bound: first element with compare > 0.
    low, high = left, n
    while low < high:
        mid = (low + high) // 2
        if compare_suffix_to_pattern(text, sa[mid], pattern) <= 0:
            low = mid + 1
        else:
            high = mid
    right = low

    return left, right
```

### 7.4. Testing the Example

```python
text = "banana"
sa = build_suffix_array(text)
lcp = build_lcp(text, sa)

assert sa == [5, 3, 1, 0, 4, 2]
assert lcp == [0, 1, 3, 0, 0, 2]

left, right = suffix_interval(text, sa, "ana")
positions = sa[left:right]

assert set(positions) == {1, 3}
assert right - left == 2

longest_repeated_length = max(lcp, default=0)
assert longest_repeated_length == 3
longest_index = lcp.index(longest_repeated_length)
longest_start = sa[longest_index]
assert text[longest_start:longest_start + 3] == "ana"

distinct_count = len(text) * (len(text) + 1) // 2 - sum(lcp)
assert distinct_count == 15
```

The search function here is basic binary search, so character comparison cost is `O(m log n)` in the worst case. It illustrates retrieving the occurrence interval; achieving the LCP-aware bound requires storing and updating the LCP between the pattern and both bounds at each search step.

## 8. LCP Queries and RMQ

The LCP array does not only serve repeated substring lookup. It also allows finding the common prefix length of any two suffixes.

Suppose two suffixes have ranks `a < b` in SA. Their LCP equals:

`min(LCP[a+1], LCP[a+2], ..., LCP[b])`.

This is a range minimum query over a slice of the LCP array.

RMQ can be preprocessed with:

- Segment tree: `O(n)` space, `O(log n)` query, `O(log n)` update if RMQ data changes.
- Sparse table: `O(n log n)` space, `O(1)` minimum query after `O(n log n)` preprocessing.
- Advanced linear RMQ structure: `O(n)` preprocessing/space and `O(1)` query under suitable implementation assumptions.

If an application has many LCP queries on a static text, RMQ can make a suffix array even stronger while staying more compact than a suffix tree.

## 9. Character Units, Unicode, and Multiple Texts

Suffix trees and suffix arrays see only the elements passed to the builder. A position in the index can be:

- A byte offset if input is a byte/UTF-8 sequence.
- A code point offset if input is a Unicode string such as Python `str`.
- A token offset if text has been segmented into words or another unit.

Every step of construction, querying, and position conversion must use the exact same frame of reference. The Python code in this lesson uses `len(text)`, `ord(char)`, and `text[i]`, so indices are code point positions, not UTF-8 byte offsets.

If search needs to ignore Unicode form or letter case, normalize the text before building the index and normalize patterns by the exact same rule. Normalization can change code point counts; if the application must return positions in the original text, store a mapping from normalized positions back to original positions.

When indexing multiple documents with a generalized suffix tree or generalized suffix array, insert separators absent from content between documents and retain boundary information. Queries must not treat a string spanning across a separator as a valid match within a single document. For multiple documents, a distinct separator code per document or checking that match lengths stay within document boundaries may be necessary.

## 10. Text Updates and Index Staticness

Suffix trees and suffix arrays are normally built for a fixed text.

### 9.1. Appending Characters to the End

Suffix trees have online construction algorithms such as Ukkonen's: processing characters one by one and updating the tree in linear total time under suitable alphabet assumptions. However, online implementations remain complex and do not mean all arbitrary updates are cheap.

Standard suffix arrays do not support inserting a character into the text and updating only a few slots. The lexicographical order of many suffixes can change; the simple approach is to rebuild the index.

### 9.2. Inserting/Deleting in the Middle of Text

Inserting or deleting in the middle can alter many suffixes and start positions. Both static structures require complex updates or full rebuilds.

If text mutates continuously and queries must be answered immediately, consider specialized dynamic indexes, rope/piece-table structures paired with segment indexes, or splitting the text into blocks and indexing per block. That is a different design from a static whole-text suffix tree/array.

## 11. Choosing a Structure by Workload

| Requirement | Preferred Choice | Reason |
| --- | --- | --- |
| Large text, limited RAM | Suffix array + LCP | Contiguous integer arrays, few pointers |
| Very many pattern existence queries | Suffix tree or LCP-aware SA | Both reuse the index; benchmark actual costs |
| Counting occurrences | Suffix array | Find interval then take `right-left`; suffix tree is also fast if storing leaf counts |
| Listing all occurrence positions | Both | SA extracts index slice; suffix tree traverses leaves |
| Longest repeated substring | Suffix array + LCP | Simply take max LCP |
| Many LCP queries between suffixes | SA + LCP + RMQ or suffix tree + LCA | Answerable after preprocessing |
| Need subtree queries and direct tree structure | Suffix tree | Nodes/subtrees represent suffix groups |
| Need compact setup, easy disk persistence | Suffix array | Index and LCP arrays serialize easily |
| Text requires online appending | Online suffix tree fits better | Has online build algorithms; still weigh implementation cost |
| Frequent arbitrary mid-text inserts/deletes | Avoid defaulting to either static structure | Need a dynamic or chunked index |

### 10.1. Decision Checklist

Before choosing, answer four questions:

1. Is the text fixed throughout the index's lifetime?
2. Is RAM the primary constraint?
3. Are queries mainly pattern search, counting, listing positions, LCP, or repeated substrings?
4. Are online text updates required?

If the text is static and RAM matters, suffix array + LCP is usually a balanced choice. If operations on suffix subtrees or direct tree-path pattern lookup are needed, a suffix tree can fit, provided its memory footprint is acceptable.

## 12. Common Mistakes

| Mistake | Why Is It Wrong? | How to Avoid |
| --- | --- | --- |
| Confusing suffix trie with suffix tree | Suffix tries can have `O(n²)` characters; only compressed suffix trees have linear size | Explicitly specify single-branch paths are compressed |
| Copying full edge labels | Can cause space to grow quadratically | Store `[start, end)` slices of the text |
| Thinking suffix arrays store suffix strings | SA stores only start positions | Access suffixes via `T[SA[i]:]` when needed |
| Binary searching SA while ignoring comparison cost | Each step can compare up to `m` characters | Analyze `O(m log n)` or use LCP-aware search |
| Thinking adding an LCP array automatically speeds up binary search | Requires a search algorithm maintaining LCP at bounds | Implement proper LCP-aware search |
| Counting occurrences by scanning all of SA | Ignores contiguity of suffixes sharing a prefix | Find both bounds and take interval width |
| Treating `SA[left:right]` order as ascending text position | That is suffix lexicographical order | Sort the `k` positions if the API requires text order |
| Forgetting a sentinel when building a suffix tree | A suffix can be a prefix of another suffix | Append a unique terminator or handle termination separately |
| Including the sentinel in results | Positions/substrings can exceed the original text | Exclude the sentinel when reporting results |
| Using byte indices in one step and code points in another | Offsets no longer share a frame of reference | Choose one consistent unit for construction and queries |
| Concluding suffix trees are always faster | Pointers, allocations, and cache misses can dominate | Benchmark with real queries and data |
| Concluding suffix arrays are always sufficient | Some subtree queries need extra structures or algorithms | Identify exact query types upfront |

## 13. Practice Exercises

**Exercise 1 — Listing Suffixes.** Write all suffixes of `banana` along with their starting positions.

**Exercise 2 — Suffix Array.** From the lexicographical order of `banana`'s suffixes, derive its suffix array.

**Exercise 3 — LCP.** Compute LCP between adjacent suffixes in `banana`'s SA. What is the resulting LCP array?

**Exercise 4 — Pattern Search.** At which positions does pattern `ana` occur in `banana`? Which interval of SA holds suffixes starting with `ana`?

**Exercise 5 — Counting Occurrences.** Why does taking `right-left` suffice to count pattern occurrences in a suffix array?

**Exercise 6 — Memory.** Why do both compressed suffix trees and suffix arrays have `O(n)` size, yet suffix arrays typically use fewer bytes?

**Exercise 7 — Complexity.** Binary search on SA takes `O(log n)` steps. Why can basic pattern search still cost `O(m log n)`?

**Exercise 8 — LCP-Aware.** What repeated work does LCP-aware binary search avoid? Why is storing an LCP array without changing the search algorithm insufficient for the better bound?

**Exercise 9 — Repeated Substring.** Based on `banana`'s LCP array, find the length and one longest repeated substring.

**Exercise 10 — Distinct Substrings.** Compute the distinct substring count of `banana` using total substrings minus total LCP.

**Exercise 11 — Choosing an Index.** An application stores a huge text, only needs pattern search and occurrence counting, and has tight RAM. Do you pick a suffix tree or suffix array + LCP? Explain.

**Exercise 12 — Updates.** Why is a static suffix array unsuitable when an application frequently inserts characters mid-text and needs immediate queries?

<details>
<summary>Answer Hints</summary>

1. `banana` (0), `anana` (1), `nana` (2), `ana` (3), `na` (4), `a` (5).
2. Lexicographical order is `a` (5), `ana` (3), `anana` (1), `banana` (0), `na` (4), `nana` (2); hence `SA=[5,3,1,0,4,2]`.
3. `LCP=[0,1,3,0,0,2]`.
4. `ana` starts at positions 1 and 3. In SA, the corresponding suffixes are `ana` and `anana`, lying in index interval `[1,3)`.
5. All suffixes with prefix `P` lie contiguously in lexicographical order; each suffix corresponds to exactly one start position. Interval width equals occurrence count.
6. Suffix trees have many nodes, pointers, edge maps, and metadata. Suffix arrays are primarily contiguous integers, easily packed with good locality.
7. There are `O(log n)` suffix comparisons; each can read up to `m` characters before deciding, giving the naive bound `O(m log n)`.
8. It avoids re-comparing leading characters already known to match at the bounds. LCP between the pattern and bounds must be maintained at each step; a standalone LCP array does not alter naive binary search.
9. `max(LCP)=3`, one longest repeated substring is `ana`.
10. Total positional non-empty substrings is `6*7/2=21`; LCP sum is `1+3+0+0+2=6`; result is `15`.
11. Suffix array + LCP usually fits because it stores contiguous integer arrays, finds the pattern interval, and counts via bound difference. A suffix tree has higher real memory due to many pointers and objects.
12. Mid-text insertion alters the order and positions of many suffixes. Updating SA efficiently is no longer a simple cell edit; rebuilding or using a specialized dynamic/chunked index is needed.

</details>

## 14. Key Takeaways

**Suffix trees and suffix arrays both index all suffixes, yet pay memory costs in two different ways.** A suffix tree compresses suffix trie paths into edges referencing text slices, achieving linear node count and `O(m)` pattern lookup with efficient edge lookup; in return, its pointer-, map-, and object-heavy layout incurs high practical memory overhead.

A suffix array stores only suffix starting positions in lexicographical order. It is usually compact, contiguous, and easy to store; basic binary search takes `O(m log n)`, while LCP-aware search can reduce compared characters. The LCP array supports counting distinct substrings, finding longest repeated substrings, and pairing with RMQ for LCP queries. For static texts and limited RAM, suffix array + LCP is typically the balanced choice; choose a suffix tree when subtree-based queries deliver enough benefit to justify the memory cost.
