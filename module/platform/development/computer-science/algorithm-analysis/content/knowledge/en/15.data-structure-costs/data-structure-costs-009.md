# Tries by key length and branch storage strategies

## Tries by key length and branch storage strategies

A trie is a tree structure storing keys symbol by symbol, commonly used for strings. Each path from the root node represents a prefix; a node is marked as the end of a key if the corresponding prefix is also a complete key. By organizing data by shared prefixes, a trie supports exact search, prefix checking, word suggestions, and longest-prefix key lookup.

The cost of a trie depends mainly on the length of the key to be processed and how child branches are stored at each node. If each node has a fixed child array for every symbol in the alphabet, following a branch can be very fast yet each node must reserve space for many nonexistent branches. If only actually occurring branches are stored using a hash table, the tree saves many empty slots yet each state transition requires a lookup in a sub-structure with its own cost and memory.

This lesson belongs to the **Data Structure Costs** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module teaches how to analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When analyzing a trie, we tie the number of transitions along key length to the actual number of nodes, alphabet size, and branch-set representation.

After this lesson, the learner can:

- Describe a trie in terms of nodes, edges, prefixes, and end-of-key markers.
- Distinguish key count, total key length, maximum key length, and trie node count.
- Analyze the time of search, insertion, deletion, and prefix queries in terms of key length.
- Compute the memory cost of dense child arrays, sparse hash tables, child search trees, and child lists.
- Explain the effect of node degree on lookup time and memory allocation.
- Compare standard tries with radix tries using path compression.
- Handle duplicate keys, empty keys, keys that are prefixes of other keys, and key deletion.
- Choose a branch storage method based on alphabet size, node degree distribution, and application requirements.
- Distinguish character length, Unicode code points, and byte count when analyzing text keys.

## 1. How does a trie represent a set of keys?

A trie (pronounced roughly like “try”) is a rooted tree. Each edge carries a symbol. A path from the root to a node forms a prefix string. A node can be marked as terminating a stored key.

For example, the key set consisting of:

- "an"
- "anh"
- "at"
- "ba"

Can be represented by the following tree:

    (root)
       / \
      a   b
     / \   \
    n*  t*  a*
    |
    h*

The * mark indicates a key terminating at that node. The compact diagram above shows:

- "an" is a key because the node after symbol n is marked terminal.
- "anh" is a longer key starting with "an".
- "at" shares the initial node a but branches toward t.
- "ba" goes through branch b then a.

In the real structure, each node can hold a collection of links to child nodes, along with an end-of-key flag and data attached to the key if needed.

### 1.1. Prefixes and terminal nodes

A string p is a prefix of key k if k starts with all of p. For example, for the key "algorithm":

- The empty string is a prefix.
- "a", "al", "algo", and "algorithm" are all prefixes.
- "algorithms" is not a prefix of "algorithm".

Every node on a path represents a prefix, yet not every prefix is a stored key. A terminal flag distinguishes the two cases:

- Node with terminal = true: the prefix at the node is a complete key.
- Node with terminal = false: the prefix is only part of a longer key, or an intermediate node not marked as a key.

When storing a dictionary mapping keys to values, a terminal node can also hold a payload such as a definition, identifier, or score.

### 1.2. The root node and the empty key

A trie always has a root node, even when no keys are stored yet. The root node represents the empty prefix.

If the application allows the empty key, it suffices to mark the root node as terminal. No edges need to be created.

### 1.3. Tries do not store a full copy of every prefix

In a standard trie, each symbol is stored on an edge. A node does not necessarily have to store the entire string from the root to itself; the path already determines the prefix.

This storage method lets keys with shared prefixes share initial nodes. For example, "computer", "compact", and "company" share the "comp" prefix before branching.

If every node stored a copy of the entire prefix, memory could grow additionally with the total length of prefixes. Standard trie analysis assumes each edge stores a symbol or a reference to a key slice, while the prefix is determined by the path.

## 2. Quantities needed for analysis

To analyze trie costs, one should not use only a single variable n. We need to distinguish key count, key length, and actual node count.

Let:

- n: number of keys stored.
- \(L_i\): length of the i-th key in the chosen symbol unit.
- \(L_{\max}=\max_i L_i\): maximum key length.
- \(S=\sum_{i=1}^{n}L_i\): total length of all keys.
- \(\sigma\): alphabet size, i.e., number of possible symbols.
- \(d(u)\): number of child branches actually present at node u.
- V: number of nodes in the trie, including the root.
- E: number of edges in the trie.

For a connected rooted tree, every non-root node has exactly one parent edge, so:

\[
E=V-1
\]

The number of nodes does not exceed the number of distinct prefixes plus one root node:

\[
V\le 1+S
\]

This inequality can be quite loose. If many keys share prefixes, V is significantly smaller than the total length S.

### 2.1. Example of prefix sharing

Consider two sets of keys with the same number of keys:

- Set A: "mango", "maple", "market".
- Set B: "abcde", "fghij", "klmno".

Each set has three keys, each five symbols long, so n = 3 and S = 15.

In set A, many keys start with "ma", so paths share several nodes. In set B, keys diverge from the very first symbol, so there is less prefix sharing.

Two tries have the same n and S yet their node counts V can differ. Therefore, exact memory depends on the prefix structure of the data, not just key count.

### 2.2. Node degree

The out-degree of node u is \(d(u)\), the number of distinct symbols having outgoing edges from u.

We always have:

\[
0\le d(u)\le\sigma
\]

A node of degree 0 is a leaf node. A node of degree 1 has only one child branch. A high-degree node has many next choices.

Node degree directly affects how child lookup works:

- Direct-indexed array: no search over degree needed, yet reserves slots for all \(\sigma\) symbols.
- Hash table: expected lookup near O(1), yet needs memory for the table and collision handling.
- Search tree: lookup usually O(log d(u)).
- Linked list: finding a branch can be O(d(u)).
- Sorted child array: search via binary search O(log d(u)), yet insertion can be O(d(u)) due to shifting elements.

## 3. Basic operations on a trie

A trie usually supports these operations:

- Insert a key.
- Exact key search.
- Check whether any key starts with prefix p.
- List keys with prefix p.
- Delete a key.
- Find the longest key that is a prefix of a query string.

All these operations follow symbols of the key or prefix. If a query key has length L, a full path has at most L steps.

### 3.1. Exact search

To search for key k:

1. Start at the root.
2. Read each symbol of k.
3. At each node, find the edge carrying the next symbol.
4. If no such edge exists, the key does not exist.
5. If reaching the end of the key, return found only when the final node is marked terminal.

    contains(root, key):
        node = root

        for symbol in key:
            node = child(node, symbol)
            if node does not exist:
                return false

        return node.terminal

The last point is very important. If a trie contains "computer", querying "comp" reaches a valid node yet "comp" is not necessarily a key. Checking key existence must inspect the terminal flag.

### 3.2. Key insertion

To insert key k:

1. Start from the root.
2. For each symbol, find the corresponding branch.
3. If the branch does not exist yet, create a new child node and edge.
4. Continue to the end of the key.
5. Mark the final node as terminal and store payload if any.

    insert(root, key, value):
        node = root

        for symbol in key:
            next = child(node, symbol)

            if next does not exist:
                next = create_node()
                set_child(node, symbol, next)

            node = next

        node.terminal = true
        node.value = value

If the key already exists, the operation can update the payload instead of creating a new path. If only storing a set of keys, inserting a duplicate may leave the structure unchanged.

### 3.3. Prefix check

To check whether any key starts with p, simply follow the symbols of p. If all of p is traversed without losing a branch, at least one key path passes through that node.

In a trie built solely from valid keys, a non-terminal node that has children still represents a prefix of a stored key. Thus, checking prefix existence does not require the terminal flag at the final node.

### 3.4. Listing keys by prefix

After reaching node p, traverse the subtree of that node to list keys having prefix p.

The cost consists of two parts:

- Reaching the prefix node: depends on the length of p.
- Traversing the subtree and producing results: depends on the number of nodes or symbols in the output.

If the subtree has \(V_p\) nodes and the total number of output symbols is R, a common bound is:

\[
O(|p|+V_p+R)
\]

If only knowing whether a key with the prefix exists is needed, traversing the whole subtree is unnecessary; only walking to node p is needed, so time in symbol count is O(|p|) when child lookup has constant cost.

## 4. Storing the branch set with a dense child array

A simple implementation gives each node an array of \(\sigma\) slots. The j-th slot holds the child corresponding to symbol j, or null if that branch does not exist.

For example, with the lowercase English alphabet, we can use 26 slots:

    Node:
        terminal: boolean
        value: optional payload
        children[0..25]: Node reference

Mapping a symbol to an index:

\[
index(c)=c-'a'
\]

Then, to follow symbol c, we access directly:

    next = node.children[index(c)]

No linear search or hashing over the branch set is needed.

### 4.1. Time cost

If array access is O(1), one edge transition costs O(1). For a key of length L:

- Search: O(L).
- Prefix check: O(L).
- Insert: O(L) transition steps, plus cost of creating new nodes.
- Delete: O(L) path-finding steps, plus cost of detaching needed edges.

If \(\sigma\) is treated as a constant, initializing the child array at each node also has constant cost. Then insertion and search are usually described as O(L).

If \(\sigma\) is a parameter growing with the input, array initialization cost must be counted. A new node must allocate and initialize \(\sigma\) slots; inserting a key can create up to L nodes, so initialization cost in the worst case can be O(L\sigma). Searching for an existing key still takes O(L) accesses.

### 4.2. Memory cost

Each node reserves \(\sigma\) reference slots, including slots with no branches. Therefore:

\[
S_{\mathrm{dense}}=O(V\sigma)
\]

If each reference slot occupies a fixed amount of memory, byte count grows proportionally to V times \(\sigma\).

For example, if \(\sigma=26\), each node has 26 child slots. A node with only one branch still reserves space for 25 nonexistent branches.

For small, fixed alphabets, this approach may be acceptable. For large alphabets, empty-slot cost can dominate the memory actually needed for edges.

### 4.3. When is a dense child array suitable?

- Small, fixed alphabets, such as two binary symbols or 26 letters.
- The trie has many high-degree nodes, so the fraction of used slots is relatively large.
- Lookup needs few control branches and direct access.
- Memory is plentiful and lookup speed is critical.

Dense arrays have predictable layout and direct index access. Yet one should not choose them solely because lookup is O(1); one must count the empty slots across all nodes.

## 5. Storing the branch set with a sparse structure

Instead of reserving \(\sigma\) slots at every node, we only store edges that actually exist. A node with d branches keeps d pairs:

\[
(\text{symbol},\text{child node reference})
\]

where d = \(d(u)\), usually much smaller than \(\sigma\).

Common implementations:

- Hash table mapping symbol to child node.
- Balanced search tree ordered by symbol.
- Array or vector of symbol and child-node pairs.
- Linked list of edges.

### 5.1. Sparse hash table

Each node has a small hash table containing only symbols that have branches. Looking up one symbol usually takes expected O(1) time, if the hash function and collision handling policy are suitable.

For a key of length L, search takes expected time:

\[
O(L)
\]

Insertion also takes expected O(L) time, plus the cost of creating new nodes and updating hash tables. Path deletion takes expected O(L) time, excluding any traversal to determine which nodes to keep or remove outside the saved path.

Memory for edge entries is O(E). If each node has its own hash table object, there is also metadata, spare capacity, and empty-slot cost per table. Asymptotically with bounded load factor, memory is usually described as O(V + E), i.e., O(V) since E = V - 1; yet practical constant factors can be substantial.

#### Collisions and worst-case bound

The O(1) of a hash table is usually expected or average under assumptions on the hash function and key distribution. If many symbols fall into the same collision cluster, lookup can slow down.

In a simple chaining hash table model, a lookup at a node of degree d can be as bad as O(d). Along a path of L nodes, a conservative bound can be the sum of degrees at visited nodes:

\[
O\left(\sum_{u\text{ on the path}}d(u)\right)
\]

One should not state O(L) as an unconditional worst-case bound if the hash structure lacks a corresponding guarantee.

### 5.2. Balanced search tree for branches

A node can store child branches in a balanced search tree, ordered by symbol.

If a node has d branches, finding a symbol takes:

\[
O(\log(d+1))
\]

For a key of length L, search time has the bound:

\[
O\left(\sum_{j=1}^{L}\log(d_j+1)\right)
\]

where \(d_j\) is the degree of the node at step j. Since \(d_j\le\sigma\), we have a simple upper bound:

\[
O(L\log(\sigma+1))
\]

This approach has a better deterministic worst-case bound than a standard hash table, yet each node must store a search tree structure and balance links, increasing memory factor and allocation cost.

### 5.3. Sorted child array

A node can hold a vector of symbol-child pairs in symbol order. Finding a branch uses binary search:

\[
O(\log(d+1))
\]

Inserting a new edge into a sorted vector may have to shift O(d) elements. Therefore:

- Search: O(log(d + 1)) for one step.
- Insert new branch: O(d) at that node due to shifting.
- Delete branch: may need O(d) to shift remaining elements.

Vectors usually have contiguous layout, low overhead, and good cache utilization. At small degrees, linear search can even be faster than binary search due to lower control overhead.

### 5.4. Linked list

A linked list only stores existing edges and easily adds an edge at the front of the list. Yet to find symbol c, it must traverse edges until c is found or the list ends.

One transition at node u costs O(d(u)). Over a key of length L:

\[
O\left(\sum_{j=1}^{L}d_j\right)
\]

This approach suits when each node's degree is very small or operations are primarily adding edges, yet can be slow when nodes have many branches.

## 6. Comparing branch storage methods

The following table summarizes costs for a node with d actual branches, in an alphabet of size \(\sigma\).

| Child storage | Lookup one branch | Add/remove branch | Memory at node | Characteristics |
|---|---:|---:|---:|---|
| Dense array | O(1) | O(1) once array exists | O(\(\sigma\)) | Fast, many empty slots if d is small |
| Hash map | O(1) expected | O(1) expected | O(d) entries, with overhead | Flexible, depends on hash quality |
| Balanced tree | O(log(d + 1)) | O(log(d + 1)) | O(d) | Clear worst-case bound |
| Sorted vector | O(log(d + 1)) | O(d) | O(d) | Compact, contiguous access, insertion shifts |
| Linked list | O(d) | O(1) if adding at front | O(d) | Easy to implement, sequential lookup |

For a trie with V nodes and E edges:

- Dense array: O(V\sigma) child slots.
- Sparse structure: O(V + E) structural entries, plus implementation-specific overhead.
- Since E = V - 1, the edge entry count of a sparse structure is O(V).

### 6.1. Example of empty-slot cost

Suppose the alphabet has \(\sigma=256\) byte values. The trie has V = 100,000 nodes, yet on average each node has only 1.4 child branches.

A dense array reserves:

\[
100.000\times256=25.600.000
\]

reference slots.

The actual number of edges is only:

\[
E=99.999
\]

A sparse structure stores roughly one entry per edge, plus metadata and overhead. The difference in child slot count is huge.

However, a separate hash table for every single node also carries substantial overhead. If most nodes have only one or two children, a small vector or compact edge representation can save more memory than a hash map.

### 6.2. Average degree does not determine total cost

Two tries can have the same V and the same edge count yet different degree distributions. One trie has a few high-degree nodes and many degree-1 nodes; another trie has many medium-degree nodes.

- Dense array depends on V and \(\sigma\), not directly on the distribution of d.
- Sparse structures store according to total edge count, yet overhead may depend on the number of nodes having child tables.
- Balanced trees and vectors pay lookup/insert costs per d(u).
- Linked lists pay search costs according to d(u).

Therefore, when choosing a child structure, inspect the node degree distribution rather than just the average degree.

## 7. Time analysis by key length

Suppose a query key has length L.

Each symbol is processed at most once on the path from the root. If branch lookup at each node has constant cost, the number of transition steps is O(L).

### 7.1. Dense array

Each symbol selects a child slot directly:

\[
T_{\mathrm{search}}(L)=O(L)
\]

For insertion, if \(\sigma\) is constant, initializing a new node is O(1), so:

\[
T_{\mathrm{insert}}(L)=O(L)
\]

If \(\sigma\) is a non-fixed parameter and each new node must initialize \(\sigma\) slots, insertion cost can be O(L\sigma).

### 7.2. Sparse hash map

Looking up each symbol takes expected O(1) time, so:

\[
\mathbb{E}[T_{\mathrm{search}}(L)]=O(L)
\]

This is an expectation under hashing assumptions. The worst-case bound depends on collision counts and how they are handled.

### 7.3. Balanced tree or sorted vector

With a balanced tree, each lookup step takes O(log(d_j + 1)). Thus:

\[
T_{\mathrm{search}}(L)=
O\left(\sum_{j=1}^{L}\log(d_j+1)\right)
\]

A simple bound is O(L log(\(\sigma+1\))).

Sorted vectors have the same degree-based search bound, yet inserting or deleting a new branch may require shifting O(d_j) elements at that node.

### 7.4. Time in terms of key count n

With a trie, finding a key does not necessarily require O(log n) or O(n) full-key comparisons. Step count depends mainly on key length L.

However, n indirectly affects:

- Node count V and edge count E.
- Node degrees d(u).
- Memory of child structures.
- Cost of building the trie from the entire key set.
- Cost of listing results by prefix.

Thus, the statement “trie search is O(L)” is only complete when stating that branch lookup has O(1) (or expected O(1)) cost.

## 8. Cost of building a trie from multiple keys

Suppose we insert n keys with total length:

\[
S=\sum_{i=1}^{n}L_i
\]

Each symbol of each key is examined once. If looking up and creating an edge has expected or amortized O(1) cost, construction time is:

\[
O(S)
\]

With a dense array and fixed alphabet, insertion time in terms of total length is also O(S). If \(\sigma\) grows and initializing child arrays costs O(\sigma) per new node, total initialization cost can reach O(V\sigma), plus O(S) symbol-traversal steps.

### 8.1. Why is total length the right quantity?

A set of 10,000 keys of 5 symbols each requires processing about 50,000 symbols when inserting every key. A set of 10 keys of 10,000 symbols each requires processing about 100,000 symbols.

Key count n alone does not reflect all the work. Total length S describes the number of input symbols to traverse.

### 8.2. Prefix sharing reduces node count

When many keys share prefixes, the trie reuses existing paths. A symbol of a new key may only need to look up an existing edge without allocating a new node.

Traversal operations remain proportional to S if every key is inserted in full, yet the number of created nodes equals only the number of newly arising prefixes.

### 8.3. Duplicate keys

If the same key is inserted multiple times:

- The trie needs no extra nodes.
- The terminal flag remains true.
- If storing values, a policy is needed: overwrite, keep old value, accumulate, or store a list of records.

Duplicate-data policy affects semantics and payload memory, yet does not increase path node count if keys are identical.

## 9. Key deletion and reclaiming unneeded branches

Deleting key k is not simply deleting the final node immediately. That node can simultaneously be a prefix of another key.

For example, a trie stores "an" and "anh". If "an" is deleted, the terminal node of "an" must clear its terminal flag, yet branch "h" is still needed to keep key "anh".

Deletion procedure:

1. Follow key k from the root and record the path.
2. If an edge is missing or the final node is not marked terminal, the key does not exist.
3. Clear the terminal flag and payload at the final node.
4. Walk back along the path; delete a node if it is no longer terminal and has no children.
5. Stop when encountering a node that is still terminal, still has children, or reaches the root.

    delete(root, key):
        node = root
        path = empty list

        for symbol in key:
            if child(node, symbol) does not exist:
                return false

            next = child(node, symbol)
            append (node, symbol, next) to path
            node = next

        if node.terminal == false:
            return false

        node.terminal = false
        clear payload of node

        for entry in path in reverse:
            parent, symbol, child_node = entry

            if child_node.terminal or child_node has children:
                break

            remove_child(parent, symbol)

        return true

### 9.1. Deletion complexity

Finding the path takes L steps. Walking back visits at most L nodes.

If deleting an edge costs expected O(1) in a hash table or O(log d) in a balanced tree, total cost is expected O(L) or O(L log \(\sigma\)) under the simple bound respectively.

If a linked list must search again to detach an edge, each deletion step can cost O(d(u)); a vector may have to shift O(d(u)) elements.

Saving the path needs O(L) auxiliary references. If using recursion to descend and delete on backtrack, the call stack can also use O(L) memory.

### 9.2. Do not delete nodes still representing a needed prefix

A node may only be reclaimed when simultaneously:

- Not marked as terminal.
- Has no child nodes.

This condition ensures every remaining key still has a complete path from the root.

## 10. Prefix queries, suggestions, and longest prefix

Tries are especially useful when applications need operations on prefixes rather than only comparing complete keys.

### 10.1. Prefix existence check

For prefix p of length P, walk P edges. If all edges exist, at least one key passes through the final node in a trie built from keys.

Time is O(P) if each branch lookup is O(1), or expected O(P) with a hash map.

### 10.2. Listing all keys with a prefix

After finding node p, traverse all nodes in the subtree and emit terminal nodes.

If the subtree has \(V_p\) nodes, traversal cost is O(\(V_p\)) before counting result string construction. If outputting full keys, the number of emitted symbols must be added.

One can use a path buffer:

- Initialize with prefix p.
- When descending edge c, append c to the buffer.
- When reaching a terminal node, output the buffer.
- When backtracking, pop the last symbol.

This avoids creating a new prefix string at every node, though the buffer still needs up to the depth of the trie.

### 10.3. Autocomplete

Autocomplete usually performs two steps:

1. Walk to the node representing the prefix the user typed.
2. List or rank keys in the subtree.

If the top k suggestions by frequency must be returned, the trie can store auxiliary metadata at each node, such as the highest score in the subtree or a short list of best suggestions. Auxiliary metadata speeds up queries yet increases memory and update cost on insertion, deletion, or score change.

There is no single complexity for autocomplete; it depends on how many results are traversed, ranking method, and stored metadata.

### 10.4. Longest prefix match

Given query string q, follow the trie until no matching edge remains. While walking, remember the deepest position with a terminal node.

The deepest terminal position is the longest key in the trie that is also a prefix of q.

For example, if the trie stores "a", "app", and "apple", querying "application" may return "app" if the path continues to a nonexistent symbol before completing "apple".

Time is O(L) where L is the query string length and branch lookup is O(1).

## 11. Path compression: Radix trie and Patricia trie

A standard trie creates a node for every new prefix. If there are many path segments consisting solely of degree-1 non-terminal nodes, we can merge them into a single edge carrying multiple symbols.

This structure is commonly called a radix trie or compact trie. Some binary variants are called Patricia tries.

For example, instead of a chain of nodes for "c" → "o" → "m" → "p" → "u" → "t" → "e" → "r", a single edge can store the segment "computer" if no key terminates between two branching points.

### 11.1. Memory benefits

Path compression reduces node count and edge object count. This is useful when:

- Keys are long.
- Many paths have degree 1.
- Nodes and child tables have high overhead.
- Data has few branching points.

If edge labels are stored as substrings or slice references to original data, copying all symbols can be avoided. If labels are copied, total label length must also be counted.

### 11.2. Edge-label comparison cost

When following an edge with label length r, the algorithm must compare up to r symbols of the label against the corresponding portion of the query key.

Along an entire path, label segments do not overlap in key position. The total number of compared symbols remains bounded by O(L), provided selecting the first edge has constant or expected constant cost.

Path compression reduces node accesses, yet does not eliminate the cost of reading the key's symbols.

### 11.3. When inserting a new key

If a new key only partially matches an edge label, the edge must be split into segments:

- The common prefix stays on the current edge.
- The remainder of the old label becomes one branch.
- The remainder of the new key becomes another branch.
- If the new key ends right at the split point, the branching node is marked terminal.

Splitting edges makes the structure more complex yet preserves prefix relations.

### 11.4. When to use a compressed trie?

A compressed trie fits when reducing node count and memory overhead is needed, especially with long keys having few branching points. A standard trie is easier to implement and has a more direct structure. The choice depends on prefix density, update requirements, and edge-label management cost.

## 12. Alphabets and character encoding

Key length L only has meaning once the symbol unit is defined.

For text data, a “character” can be interpreted as:

- Byte.
- Unicode code point.
- User-perceived grapheme cluster.
- Symbol normalized according to application rules.

These counts do not always agree.

### 12.1. Byte-based trie

If storing UTF-8 strings by byte, the alphabet has at most 256 values. Each step follows one byte.

Advantages:

- Fixed alphabet.
- Can use a 256-branch array or sparse structure.
- Direct comparison and storage by byte representation.

Disadvantages:

- One Unicode code point can span multiple bytes.
- The trie may have intermediate nodes sitting between bytes of the same code point.
- Path length is measured in bytes, not display characters.

If a key has L code points and is UTF-8 encoded in B bytes, byte-based time is O(B), where B depends on content and can exceed L.

### 12.2. Code-point-based Unicode trie

If each edge carries a Unicode code point, key length is measured in code points. Using a dense child array of the entire Unicode space at every node is practically impossible.

Sparse structures usually fit better because each node only has a few code points appearing as next symbols.

Unicode normalization, case sensitivity, and diacritics handling must be decided clearly. Two strings with identical visual appearance sometimes have different code representations. If the application wants to treat them as the same key, both insertion and search must normalize beforehand under the same rule.

### 12.3. Normalization is part of key processing cost

If every key must be normalized or lowercased before trie operations, preprocessing cost must be counted separately.

Let B be the number of input bytes. A linear scan and normalization pass usually costs O(B) time, though some normalizations may need to process multiple symbols together or allocate a new string.

Overall analysis should write:

\[
T_{\mathrm{total}}=
T_{\mathrm{normalize}}+
T_{\mathrm{trie}}
\]

One should not report only O(L) for the trie if the real application also has to decode, normalize, or convert alphabets.

## 13. Choosing child representation by node degree

Not every node has to use the same child storage structure. Storage can be chosen based on degree d(u).

A common hybrid strategy:

- Nodes with 0 or 1 child: store a single reference or symbol-child pair directly.
- Nodes with a few children: use a small vector or linear array.
- Nodes with many children: switch to a hash map or search tree.

The goal is reducing overhead at low-degree nodes while keeping fast lookup at high-degree nodes.

### 13.1. Structure transition cost

If a node starts as a small vector and transitions to a hash map when child count exceeds threshold t, the transition must copy t existing entries into the new structure.

Transition cost at one node is expected O(t) with a hash map. If transitioning only once and using a hash map thereafter, this cost can be amortized over the edge additions that grew the node degree. However, calling it amortized analysis requires stating the transition policy and number of transitions explicitly.

A simpler way is counting transition cost as a one-time cost at that node, then adding it to trie construction cost.

### 13.2. Environment-dependent thresholds

There is no single optimal threshold t for every system. It depends on:

- Reference size.
- Object and hash-table overhead.
- Allocation cost.
- CPU cache.
- Actual node degree distribution.
- Frequencies of search, insert, and delete.

Asymptotic analysis shows trends; empirical measurement helps choose suitable thresholds in implementation.

## 14. Total memory of a trie

Let V be node count, E = V - 1 be edge count, n be key count, and S be total key length.

A node usually contains:

- Terminal flag.
- Payload or reference to payload if the node terminates a key.
- Structure storing child edges.
- Possibly metadata such as key count in subtree or ranking score.

Total memory can be decomposed into:

\[
S_{\mathrm{total}}=
S_{\mathrm{nodes}}+
S_{\mathrm{edges}}+
S_{\mathrm{payload}}+
S_{\mathrm{key\ storage}}+
S_{\mathrm{metadata}}
\]

### 14.1. Dense array

Each node reserves \(\sigma\) child slots:

\[
S_{\mathrm{children}}=O(V\sigma)
\]

Adding metadata and payload:

\[
S_{\mathrm{total}}=
O(V\sigma+S_{\mathrm{payload}})
\]

if full key copies are not also stored.

### 14.2. Sparse structure

Each edge is stored once:

\[
S_{\mathrm{edges}}=O(E)=O(V)
\]

Adding nodes and metadata:

\[
S_{\mathrm{total}}=
O(V+E+S_{\mathrm{payload}})
=O(V+S_{\mathrm{payload}})
\]

under the structural-entry counting model, without counting concrete overhead factors of individual hash tables, vectors, or objects.

### 14.3. Storing key copies at terminal nodes

Some implementations store the full key at terminal nodes to easily return results. Then, besides trie edges, string memory can be O(S) if one copy is stored per key.

If each key is stored only once in an original data region and terminal nodes hold references or index slices, extra memory can be smaller. One must inspect the actual implementation rather than assuming tries always or never store full strings.

### 14.4. Payload can dominate memory

If each key is attached to a large object, payloads can occupy more memory than the trie structure itself. Then optimizing child slot count may not yield the largest savings.

Analysis must distinguish memory solely for the index from memory of the data the index points to.

## 15. Comparing tries with hash tables and search trees

A trie is not the best choice for every type of lookup.

| Structure | Exact key search | Prefix queries | Memory and characteristics |
|---|---|---|---|
| Trie | O(L) with O(1) branching | Natural, by prefix | Can have many nodes; depends on branch storage |
| Hash table | Expected O(L) to hash and verify key | Not naturally supported | Usually more compact if only exact lookup is needed |
| Balanced search tree over keys | O(L log n) in string-comparison model with O(L) per comparison in simple bound | Can traverse by range and prefix | Stores n keys; preserves key order |
| Sorted key array | O(L log n) for binary search via string comparison | Can find start bound then scan segment | Good search, insert/delete usually costs O(n) reference shifts |

### 15.1. When a hash table is more suitable

If an application only needs to check whether a complete key exists, a hash table is usually the simpler choice. It does not need to create a node for every prefix.

However, to list all keys starting with a prefix, a hash table lacks direct structure. It may have to scan all keys or build an additional index.

### 15.2. When a trie is more suitable

Tries are useful when an application needs:

- Word suggestions by prefix.
- Autocomplete.
- Longest prefix match.
- Path or domain-name lookup by component.
- Bit-by-bit binary string search.
- Traversing keys in lexicographical order.

In return, a trie needs memory for prefixes and edges, so child representation strongly impacts efficiency.

## 16. Structure selection examples

### 16.1. Binary key set

If all keys consist only of "0" and "1", \(\sigma=2\). Each node having two child slots is a very compact dense representation.

Searching a key of length L takes O(L) accesses. Child memory is O(2V) = O(V).

In this case, a sparse structure can add unnecessary hash-table overhead.

### 16.2. Lowercase dictionary

With 26 letters, a 26-child array can be a reasonable choice when the trie has high enough branch density or access speed is critical.

If most nodes have only one child, a sparse structure or compressed trie can substantially reduce memory.

### 16.3. URL index or byte strings

A byte alphabet has at most 256 values. A 256-reference array at every node can be very costly if the trie has millions of nodes and each node has only a few branches.

Hash maps, small vectors, or sparse edge representations are usually worth considering instead. If URLs are split by "/" or domain components, a component-based trie may suit better than a byte-based trie, depending on required queries.

### 16.4. Unicode alphabet

The code point space is huge and data is usually sparse. A dense child array spanning the entire Unicode domain at every node is virtually unusable. Sparse structures by code point, combined with consistent normalization, are a more natural choice.

## 17. Time and memory bounds across different cases

The table below uses L for query key length, V for node count, and d_j for node degrees along the path.

| Operation | Dense array | Sparse hash map | Balanced tree per node |
|---|---:|---:|---:|
| Search key of length L | O(L) | Expected O(L) | \(O(\sum_j\log(d_j+1))\) |
| Check prefix of length P | O(P) | Expected O(P) | \(O(\sum_{j=1}^{P}\log(d_j+1))\) |
| Insert key | O(L) if \(\sigma\) fixed; can be O(L\sigma) when initializing nodes | Expected O(L) | \(O(\sum_j\log(d_j+1))\), plus node creation |
| Delete key | O(L) with O(1) edge ops | Expected O(L) | \(O(\sum_j\log(d_j+1))\), plus node reclamation |
| Edge memory | O(V\(\sigma\)) | O(E) entries plus overhead | O(E) entries plus balance metadata |

The bounds apply to their respective structural models. With a hash map, O(L) is expected under appropriate hashing assumptions; it is not an unconditional worst-case bound. With a dense array, direct access time is O(1) yet initialization and memory cost depend on \(\sigma\).

### 17.1. Bounds in terms of total data

If building a trie by inserting all keys, total length is S. With a branch structure having expected or constant O(1) cost:

\[
T_{\mathrm{build}}=O(S)
\]

With a dense array having initialization cost of \(\sigma\) slots per new node:

\[
T_{\mathrm{build}}=O(S+V\sigma)
\]

Memory:

- Dense array: O(V\(\sigma\)).
- Sparse structure: O(V + E) = O(V) structural entries, plus payload and key data if copies are stored.

### 17.2. Worst-case bounds differ from expected bounds

If using a hash map, assumptions on the hash function must be stated. An implementation can have expected O(L) time, yet under severe collisions a lookup step can depend on node degree.

If a deterministic worst-case bound is required, one can use a balanced tree for branches or a structure with an appropriate time guarantee.

## 18. Empirical measurement and implementation decisions

Asymptotic analysis indicates how costs grow with input size, yet does not fully capture allocation overhead, cache, and memory layout.

When comparing two branch storage methods, measure on the same key set and the same query set.

Quantities to record:

- Key count n.
- Total length S and maximum length \(L_{\max}\).
- Node count V and edge count E.
- Node degree distribution, such as fraction of nodes with 0, 1, 2, or more children.
- Actual memory footprint.
- Build time.
- Successful and unsuccessful search time.
- Prefix query and result listing time.
- Insert and delete time if the application updates frequently.

### 18.1. Designing test datasets

Include multiple data groups:

1. Random keys with little prefix sharing.
2. Keys with long common prefixes.
3. Very short keys in large numbers.
4. Long keys with many degree-1 nodes.
5. Small alphabets such as binary or lowercase letters.
6. Byte or Unicode data with sparse symbol distribution.
7. Successful queries, early-failing queries, and queries failing at the last symbol.
8. Prefix queries returning very few or very many keys.

### 18.2. Reading benchmark results

If a dense array is faster yet uses more memory, that can be a reasonable trade-off when RAM is sufficient. If a small vector outperforms a hash map on low-degree nodes, the cause may be hash-table overhead and cache.

One should not conclude which structure is always better from a single dataset. Tries are sensitive to prefix and node-degree distributions, so benchmarks must reflect the application's real data.

## 19. Common mistakes

1. **Using only n for analysis.** Trie operation time depends on key length L and total length S when building.
2. **Forgetting the root node.** A trie has at least one node, even when the key set is empty.
3. **Mistaking every node for a key.** A terminal flag is needed to distinguish prefixes from complete keys.
4. **Using a dense array without counting empty slots.** Every node reserves \(\sigma\) slots even with only d branches.
5. **Stating O(L) for hash maps as a worst-case bound.** That is usually expected under hashing assumptions.
6. **Ignoring child-array initialization cost.** When \(\sigma\) is not fixed, creating a new node can cost O(\(\sigma\)).
7. **Assuming a trie has O(n) memory.** Node count can be proportional to total key length S, not just key count.
8. **Deleting a terminal node that still has children.** The node may be a prefix needed by a longer key.
9. **Misusing the terminal flag when checking prefixes.** Checking prefix existence differs from checking a complete key.
10. **Not counting result-listing cost.** Finding the prefix node quickly does not mean emitting thousands of keys is also fast.
11. **Equating bytes with characters.** UTF-8, Unicode code points, and grapheme clusters have different lengths.
12. **Not normalizing keys consistently.** Two equivalent text representations can follow two different paths.
13. **Assuming radix compression makes everything O(1).** Symbols in edge labels must still be compared.
14. **Ignoring payloads and key copies.** Data attached to terminals can dominate memory.
15. **Choosing a structure solely by asymptotic complexity.** Overhead, cache, and node degree distribution significantly affect real-world performance.

## 20. Self-practice exercises

### Exercise 1: Maximum node count

A trie is built from n keys with total length S. Why does node count V not exceed 1 + S?

**Answer:**

Each symbol during insertion can create at most one new node. In total S symbols are processed, plus one root node. Hence \(V\le1+S\). If prefixes are shared, actual node count is smaller.

### Exercise 2: Dense child array

A trie has V nodes and an alphabet of size \(\sigma=64\). Each node has an array of 64 child references. What is the order of memory for child slots?

**Answer:**

Each node reserves 64 slots, so total slot count is 64V. Since 64 is a constant, memory is Θ(V) in this case; if treating \(\sigma\) as a parameter, it is Θ(V\(\sigma\)).

### Exercise 3: Sparse structure

A trie has V nodes. Every non-root node has exactly one parent edge. How many edges are there and how many edge entries does a sparse structure store?

**Answer:**

Because it is a rooted tree, E = V - 1. A sparse structure stores one entry per edge, so edge entry count is Θ(V).

### Exercise 4: Key search

A key has L symbols. Each branch lookup step costs O(1). What is the search time bound?

**Answer:**

The algorithm follows at most one edge per symbol. Thus time is O(L). If the key exists and all L symbols must be traversed, time is Θ(L).

### Exercise 5: Hash map

Why should one write “expected O(L)” when a trie uses a hash map at each node?

**Answer:**

Hash table lookup is usually expected O(1) under assumptions on the hash function and collisions. In a bad collision case, lookup at a node can depend on node degree d. Therefore O(L) is not an unconditional worst-case bound.

### Exercise 6: Prefix deletion

A trie stores two keys "car" and "cart". If "car" is deleted, may the final node of "car" and the entire path be deleted?

**Answer:**

No. The node representing "car" must clear its terminal flag, yet still keep the path and branch "t" to preserve key "cart". Only non-terminal nodes with no remaining children may be reclaimed.

### Exercise 7: Construction cost

There are n keys with total length S. If each lookup or edge addition has expected O(1) cost, what is the trie construction time?

**Answer:**

Each symbol is processed once when inserting keys. Total symbol count is S, so expected construction time is O(S).

### Exercise 8: Large alphabet

A trie stores bytes with \(\sigma=256\), and most nodes have only one or two children. Why can a hash map or small vector save more memory than a 256-slot array?

**Answer:**

A dense array reserves 256 slots for every node, including nonexistent branches. A sparse structure only stores one or two actual edge entries at those nodes, despite having its own overhead. At low degrees, total sparse memory is usually much smaller.

### Exercise 9: Compressed trie

A compressed trie merges a chain of degree-1 nodes into a single edge carrying multiple symbols. Does this eliminate the dependence of search time on key length?

**Answer:**

No. The algorithm still must compare symbols of edge labels against the query key. Compression reduces node count and structure accesses, yet total symbols to check remains bounded by O(L).

### Exercise 10: Unicode

A key has L Unicode code points and B UTF-8 bytes. If the trie stores by byte, in terms of which quantity is search time described?

**Answer:**

Time is described in terms of B, the number of bytes to traverse, so it is O(B) with O(1) branch lookup. If the trie stores by code point, it can be described in terms of L. The symbol unit must be defined before stating complexity.

## 21. Procedure for analyzing and choosing a trie

When designing or evaluating a trie, proceed sequentially:

1. Identify the key's symbol unit: bytes, Unicode code points, or normalized symbols.
2. Record n, total length S, maximum length \(L_{\max}\), and alphabet \(\sigma\).
3. Determine whether empty keys, duplicate keys, payloads, and terminal flags must be stored.
4. Estimate node count V from distinct prefixes, not just key count.
5. Measure or estimate the degree distribution d(u).
6. Choose a dense array if \(\sigma\) is small and branch density is high enough.
7. Choose a sparse structure if most branches do not exist; weigh hash maps, balanced trees, or vectors by time-bound requirements.
8. Separately compute child-structure initialization cost, especially when \(\sigma\) is not fixed.
9. Analyze search, insert, delete, and prefix-query time in terms of L.
10. Add subtree traversal and output generation cost when listing results.
11. If many degree-1 nodes exist, consider a radix trie to reduce node overhead.
12. Include payload, metadata, and key copies in total memory.
13. If normalizing or transcoding, add preprocessing cost.
14. Benchmark with data whose prefix and degree distributions resemble the real application.

## 22. Conclusion on tries and branch storage strategies

A trie organizes keys by shared prefixes. For a key of length L, the search path has at most L steps; if looking up one branch costs O(1), searching and prefix checking take O(L) time. When building from multiple keys, total length S is the natural quantity to describe symbol-traversal work.

How branches are stored determines the time–memory trade-off. Dense child arrays give direct access yet use O(V\(\sigma\)) slots and can initialize many empty entries. Sparse structures store only E actual edges, usually with O(V) structural memory, yet lookup cost depends on whether a hash map, balanced tree, vector, or list is chosen. Hash maps give expected O(L); balanced trees have a bound in the sum of log degrees; vectors and lists can suit when degrees are small.

When choosing an implementation, consider key length, alphabet, distinct prefix count, node degree distribution, payload, and text encoding unit. Compressed tries reduce node count on sparsely branching paths, while benchmarks help evaluate overhead and cache. Fully analyzing these quantities enables choosing a structure fitting both time requirements and memory limits.
