# Enumerating Keys by Prefix and Supporting Search Suggestions

When a user types a few characters into a search box, an application often wants to display keys that start with that text. For example, typing `"ca"` might suggest `"camera"`, `"cafe"`, and `"calendar"`. Scanning all keys and checking `starts_with` on every keystroke can scan a large amount of data.

A **Trie (prefix tree)** stores strings character by character or by character unit. Strings sharing a prefix share a path from the root. Therefore, after following the target prefix, we only need to traverse the subtree at the corresponding node to **enumerate complete keys** starting with that prefix. Tries also underpin autocomplete, dictionaries, prefix-based routing, and string indexes.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it also teaches invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **enumerating keys by prefix and supporting search suggestions**, from basic traversal to ranking suggestions and handling Unicode text.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why Tries fit prefix queries well.
2. Distinguish an existing path from an existing complete key.
3. Locate the node representing a prefix and enumerate all complete keys in that subtree.
4. Traverse branches in lexicographical order and limit the number of returned results.
5. Analyze costs in terms of prefix length, visited node count, and result size.
6. Distinguish lexicographical autocomplete from suggestions ranked by popularity or relevance score.
7. Design top-k suggestions, cache results, and handle ranking score updates.
8. Handle letter case, Vietnamese diacritics, and Unicode normalization consistently.
9. Implement search, enumeration, suggestion, and key deletion operations in a Trie.
10. Choose among Tries, hash tables, linear scans, and variants like radix tries based on workload.

## 2. Tries Share Common Prefixes

In a Trie, each edge represents one character (or a character unit chosen by the application). The path from the root to a node represents a prefix.

Example storing the words:

- `car`
- `cart`
- `care`
- `cat`
- `dog`

The Trie can be visualized as:

```text
root
 ├─ c
 │   └─ a
 │       ├─ r*
 │       │   ├─ t*
 │       │   └─ e*
 │       └─ t*
 └─ d
     └─ o
         └─ g*

* = node marking the end of a complete key
```

The words `car`, `cart`, and `care` share the path `c → a → r`. Each node does not need to store the full prefix string; it only stores child edges and necessary metadata.

### Why Is This Structure Useful?

With `N` keys and `L` total characters, the Trie has at most `O(L)` nodes (ignoring the root and compression details). A prefix query of length `p` follows at most `p` edges, without comparing the prefix against every key in the dataset.

Once the prefix node is reached, its subtree contains precisely the keys with that prefix, provided keys and queries are normalized by the same rule.

## 3. An Existing Node Does Not Imply a Complete Key Exists

This is the single most important invariant when enumerating keys.

With keys `car` and `cart`, the path `c → a → r` exists. Yet node `r` is both:

- The end of key `car`.
- A prefix of the longer key `cart`.

If the Trie only checked whether the node exists, querying `car` would return `true` even if `car` was never inserted while `cart` was.

Hence each node needs a flag such as:

- `is_word`: this node marks the end of a complete key.
- `terminal`: another name with the same meaning.

Example:

```text
Inserted key: "cart"

root → c → a → r → t*

Search prefix "car":
  path exists
  but without inserting "car", node r is not terminal

Search complete key "car":
  result false
```

When enumerating keys starting with `car`, the algorithm must:

1. Find the `car` node.
2. Add `car` to the results only if that node has `is_word=true`.
3. Continue traversing children to find `cart`, `care`, ...

Do not assume every prefix node is a word.

## 4. Two Steps of a Prefix Query

A `keys_with_prefix(prefix)` query has two phases:

**Step A — Walk to the Prefix Node**

- Start from the root.
- For each character in the prefix, find the corresponding child edge.
- If an edge is missing at any position, no keys match.

**Step B — Traverse the Subtree**

- Start at the prefix node.
- If the current node is terminal, add the complete key to results.
- Continue visiting children to find longer keys.
- Stop once the result limit is reached if the API specifies `limit`.

```text
keys_with_prefix(prefix):
    node = find_node(prefix)
    if node does not exist:
        return []

    results = []
    DFS(node, prefix, results)
    return results
```

Key point: the first phase only locates the position. The second phase actually finds complete keys inside the subtree.

## 5. Lexicographical Enumeration

If results are desired in lexicographical order, traverse child edges in ascending character order. At each node:

1. Record the current key if the node is terminal.
2. Sort or retrieve the list of children in comparator order.
3. Traverse each subtree in that order.

For example, with keys `car`, `care`, `cart`, `cat`, ascending order is:

```text
car
care
cart
cat
```

In a Trie whose child map is a hash map, iteration order over `children` is generally not a lexicographical contract. Edge labels must be sorted during traversal or an ordered child structure must be used.

### Which Lexicographical Order?

"Lexicographical" can mean several things:

- Unicode code point order.
- Post-encoding byte order.
- Locale/language order, with specific accent and character rules.
- Order defined by an application comparator.

For instance, Python's `sorted()` compares strings by Unicode code point order. This is not necessarily the Vietnamese dictionary order users expect. If a UI needs Vietnamese sorting by linguistic rules, use an appropriate collation; do not assume code point order equals locale order.

## 6. DFS to Enumerate Keys

A simple approach is DFS from the prefix node, passing the accumulated string down:

```text
COLLECT(node, path, results):
    if node.is_word:
        results.append(path)

    for each child character ch in sorted(node.children):
        COLLECT(node.children[ch], path + ch, results)
```

At each terminal node, `path` is a complete key. The Trie does not have to store the full path in every node; the string can be built during traversal.

### Using a Buffer to Avoid Creating Excessive Intermediate Strings

In languages where string concatenation allocates a new string, `path + ch` can copy path contents at every step. For long keys or many nodes, this increases cost.

An alternative:

1. Use a character buffer that supports appending/removing at the end.
2. When descending, append the edge character.
3. When backtracking, pop the character just added.
4. Upon hitting a terminal node, join the buffer into a result string.

This constructs complete strings only when actually emitting results.

## 7. Complexity of Prefix Lookup and Enumeration

Let:

- `p`: normalized prefix length.
- `V_p`: number of nodes in the subtree actually visited by the algorithm.
- `R`: number of keys returned.
- `S`: total length of result strings.
- `d(v)`: number of child edges of node `v`.

With a child map supporting `O(1)` average edge lookup:

| Task | Cost |
|---|---:|
| Walk to prefix node | `O(p)` average |
| DFS without sorting children | `O(V_p)` |
| Construct result strings | `O(S)` characters emitted |
| Total unsorted enumeration | `O(p + V_p + S)` |

If children must be sorted at every node during traversal, the added cost is:

\[
O\left(\sum_{v\ \mathrm{visited}} d(v)\log d(v)\right).
\]

Therefore, with an unordered child map and lexicographical output required, do not always write total cost simply as `O(p + V_p + S)` while omitting the sorting cost.

If the alphabet has a small fixed size `Σ` and each node uses an ordered child array, scanning all edges can be `O(Σ V_p)`; when `Σ` is constant, the bound is `O(V_p)`, at the cost of `O(Σ)` memory per node.

### Why Can We Not Just Say O(p)?

`O(p)` is only the cost of finding the prefix node. If prefix `a` matches a million keys, returning all of them requires traversing the corresponding subtree and emitting the output. Enumeration cost depends on subtree size and total output size.

## 8. Limiting Results with limit

In autocomplete, UIs typically need only the first few suggestions. The API can accept:

```text
keys_with_prefix(prefix, limit=10)
```

DFS stops as soon as `limit` keys have been collected. This avoids traversing the entire subtree when there are many matches.

However:

- If traversing lexicographically, the algorithm still must visit earlier branches in order to know which results come first.
- If using an unspecified order, the first results may vary across calls.
- If top-k by popularity score is needed, lexicographical DFS might have to visit nearly the entire subtree before knowing which keys score highest.

`limit` reduces work when early stopping is possible, yet does not automatically turn the query into `O(p + limit)`.

## 9. Prefix Search vs. Autocomplete

Two related features are not identical:

| Feature | Question | Output |
|---|---|---|
| Prefix search | Is there any key starting with this prefix? | Boolean or list |
| Prefix enumeration | Which complete keys start with this prefix? | List of keys |
| Autocomplete | Which keys should be suggested next? | Selected suggestions |
| Ranked autocomplete | Which suggestions have the highest relevance score? | Top-k by score/ranking |

Tries excel at finding the prefix subtree. However, **ranking suggestions** requires additional metadata or a ranking step.

Example:

```text
Prefix = "ca"

Matching keys:
  camera       popularity = 90
  calendar     popularity = 75
  cafe         popularity = 98
  camping      popularity = 30

Lexicographical order:
  cafe, calendar, camera, camping

Top by popularity:
  cafe, camera, calendar
```

A prefix query may return many valid keys that are not the most useful suggestions.

## 10. Ranking Suggestions by Score

Each key can carry a score:

- Search count.
- Historical selection frequency.
- Time-decayed popularity.
- Relevance score from a ranking model.
- Personalized score per user (if product policy permits).

A baseline:

1. Find the prefix node.
2. Traverse all complete keys in the subtree.
3. Retrieve each key's score.
4. Sort descending by score.
5. Return the top `k` keys.

If `R` keys match, ranking by full sort costs:

\[
O(R\log R)
\]

excluding traversal and result construction costs.

If only top-k with small `k` is needed, a min-heap of size `k` can retain the largest scores:

\[
O(R\log k)
\]

instead of sorting all `R` items. Still, this approach must traverse all `R` matching keys.

Tie-breaking should be clearly defined, for example:

1. Higher score first.
2. If scores tie, key order under the chosen collation.
3. If still tied, use a stable ID.

## 11. Optimizing Top-k with Per-Node Metadata

If the application calls autocomplete continuously and scores change infrequently, each node can store a `top_k` list of the best keys in its subtree.

On query:

1. Walk to the prefix node in `O(p)`.
2. Read the cached `top_k` list.
3. Return results in `O(k)` or the corresponding copy cost.

In return, on insert, delete, or score change:

- Update metadata at the terminal node.
- Propagate changes up to ancestors.
- Potentially merge top-k lists from child branches.

If every node stores `k` keys, extra memory can grow up to `O(kV)` where `V` is the Trie node count. Thus caching top-k trades memory and update cost for faster queries.

### Storing max-score for Pruning

A variant stores only `max_score` across all keys in the subtree:

- If a branch's `max_score` is lower than the score of the current k-th best candidate, that branch can be skipped.
- If a branch has a high maximum score, visit it to find the specific keys.

This supports branch-and-bound. Effectiveness depends on score distribution and bound tightness; worst case may still visit the entire subtree.

## 12. Updating Scores and Cache

If a key's score changes, `top_k` or `max_score` metadata along the path from terminal to root may become stale.

Strategies:

- **Eager update:** immediately update affected ancestors. Query results are always fresh, though updates can cost `O(p × k)` if each node holds top-k.
- **Lazy recomputation:** mark cache stale, recompute when a branch is queried. The first query after an update may be slower.
- **Batch rebuild:** collect multiple updates and rebuild the index on a schedule. Fits batch score updates.
- **Versioned cache:** store a version to detect whether metadata is still valid.

Do not update a terminal's score while forgetting to update metadata used for pruning; otherwise the algorithm could skip branches containing genuinely top-scoring results.

## 13. Unicode and Vietnamese: Normalize Before Entering the Trie

Unicode strings can represent the same text using multiple code point sequences. For example, `é` can be:

- One precomposed code point `U+00E9`.
- Letter `e` plus combining acute accent `U+0065 U+0301`.

Two strings can look identical yet differ under direct code point comparison. Vietnamese has many vowels and combining diacritics, making this a practical concern.

A common pipeline:

1. Normalize Unicode to NFC.
2. Apply `casefold()` if lookup is case-insensitive.
3. Normalize NFC again after case folding.
4. Use the exact same normalization function for insert, search, prefix, and delete.

Example:

```python
import unicodedata


def normalize_key(text):
    text = unicodedata.normalize("NFC", text)
    text = text.casefold()
    return unicodedata.normalize("NFC", text)
```

If you normalize only on insert and forget to normalize prefix queries, users may fail to find keys even though visible characters look identical.

### Should Vietnamese Diacritics Be Stripped?

This is a product decision, not a mandatory Trie rule.

- If exact accent matching is wanted, keep accents after NFC.
- If accent-insensitive querying is wanted, use a separate accent-stripping function and accept that different words may collapse into the same key.
- Multiple indexes can be maintained: one exact Trie and one secondary accent-stripped index.

For example, `ma`, `má`, `mà`, `mả`, `mã`, and `mạ` are distinct strings when keeping accents. Stripping accents collapses them into the same normalized form; you then need to store a list of original keys per secondary key.

### Code Points Are Not Grapheme Clusters

A character seen by a user can consist of multiple code points. A Trie on Python `str` steps by code point, not necessarily by grapheme cluster. For exact prefix operations on normalized strings, this is usually adequate. If the UI slices strings by visible characters, use a grapheme-handling library to avoid splitting between a base character and a combining mark.

## 14. Python Trie Implementation Supporting Prefix Enumeration

The following example:

- Uses a dictionary to store child edges.
- Uses `is_word` to distinguish complete keys from prefixes.
- Normalizes with NFC and casefold consistently.
- Supports `insert`, `contains`, `has_prefix`, `keys_with_prefix`, and `delete`.
- Returns results in code point order of normalized keys.

```python
import unicodedata


class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_word = False
        self.display_key = None


class Trie:
    def __init__(self):
        self.root = TrieNode()

    @staticmethod
    def normalize(text):
        text = unicodedata.normalize("NFC", text)
        text = text.casefold()
        return unicodedata.normalize("NFC", text)

    def _find_node(self, normalized):
        node = self.root
        for ch in normalized:
            node = node.children.get(ch)
            if node is None:
                return None
        return node

    def insert(self, key):
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a non-empty string")

        normalized = self.normalize(key)
        node = self.root
        for ch in normalized:
            node = node.children.setdefault(ch, TrieNode())

        node.is_word = True
        # Keep original spelling for display; comparison key remains normalized.
        node.display_key = key

    def contains(self, key):
        if not isinstance(key, str):
            return False
        node = self._find_node(self.normalize(key))
        return node is not None and node.is_word

    def has_prefix(self, prefix):
        if not isinstance(prefix, str):
            return False
        node = self._find_node(self.normalize(prefix))
        # Empty prefix matches only when the Trie has at least one key.
        return node is not None and (node.is_word or bool(node.children))

    def keys_with_prefix(self, prefix, limit=None):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError("limit must be a non-negative integer")
        if limit == 0:
            return []

        normalized = self.normalize(prefix)
        start = self._find_node(normalized)
        if start is None:
            return []

        results = []

        def collect(node):
            if limit is not None and len(results) >= limit:
                return

            if node.is_word:
                results.append(node.display_key)
                if limit is not None and len(results) >= limit:
                    return

            for ch in sorted(node.children):
                collect(node.children[ch])
                if limit is not None and len(results) >= limit:
                    return

        collect(start)
        return results

    def delete(self, key):
        if not isinstance(key, str) or key == "":
            return False

        normalized = self.normalize(key)
        node = self.root
        path = []

        for ch in normalized:
            child = node.children.get(ch)
            if child is None:
                return False
            path.append((node, ch, child))
            node = child

        if not node.is_word:
            return False

        node.is_word = False
        node.display_key = None

        # Prune only nodes that are no longer terminal and have no children.
        for parent, ch, child in reversed(path):
            if child.is_word or child.children:
                break
            del parent.children[ch]

        return True
```

### Usage Example

```python
trie = Trie()
for word in ["car", "cart", "care", "cat", "dog"]:
    trie.insert(word)

print(trie.contains("car"))             # True
print(trie.contains("ca"))              # False
print(trie.has_prefix("ca"))            # True
print(trie.keys_with_prefix("car"))     # ['car', 'care', 'cart']
print(trie.keys_with_prefix("ca", 2))   # First two keys in order
print(trie.keys_with_prefix("z"))       # []

trie.delete("car")
print(trie.contains("car"))             # False
print(trie.contains("cart"))            # True
print(trie.keys_with_prefix("car"))     # ['care', 'cart']
```

In this code, if two spellings share the same form after NFC and casefold, the terminal node retains the most recently inserted spelling. If the product needs to keep multiple display variants, store an alias set or record list at the terminal node rather than a single `display_key`.

The example uses recursive DFS for readability. For extremely long keys that could exceed the runtime's recursion limit, switch to an explicit stack. Auxiliary space of the Trie is proportional to node and edge counts; with `V` nodes and `E=V−1` edges, structural space is `O(V)`, excluding display strings, scores, and cache metadata.

## 15. Testing Edge Cases

A test suite for prefix enumeration should include:

| Case | Example | Expected Result |
|---|---|---|
| Prefix matches a key and longer keys | `car`, `cart`, `care` | Returns all three |
| Prefix is a key with no longer keys | `dog` | Returns `dog` |
| Prefix exists but is non-terminal | Has `cart`, not `car` | Returns `cart`, not `car` |
| Prefix does not exist | `zoo` | Empty list |
| Empty prefix | `""` | Returns all keys if specified by the API |
| Limit equals 0 | `limit=0` | Empty list |
| Limit larger than match count | `limit=100` | Returns all matches |
| Duplicate keys after normalization | `Café`, `café` | Same normalized key per policy |
| Different Vietnamese accents | `ma`, `má` | Different keys if accents are kept |
| Deleting a key that is also a prefix | Delete `car`, `cart` remains | Keeps nodes needed for `cart` |
| Deleting the last key of a branch | Delete `dog`, no `d...` keys left | Prunes unused branch |
| Multiple results with tied scores | Words with equal popularity | Deterministic tie-break per contract |

## 16. Deleting Keys and Pruning Branches

When deleting a key, do not remove the entire path if that path still represents another key.

Example:

```text
Stored: "car", "cart", "care"

          c → a → r*
                  ├→ t*
                  └→ e*

Delete "car":
          c → a → r
                  ├→ t*
                  └→ e*

Node r is still needed because cart and care remain.
```

Walk backward from the terminal node and delete only when the node:

- Is no longer marked end-of-key.
- Has no remaining children.

Pruning can walk backward up to key length `L`, taking `O(L)` average time if child lookup is `O(1)`.

If terminal nodes store scores, aliases, or ranking metadata, `delete` must also update that metadata on ancestors.

## 17. Tries vs. Other Structures for Prefix Search

| Structure | Exact Key Lookup | Prefix Lookup | Prefix Enumeration | Notes |
|---|---:|---:|---:|---|
| Hash table | Average `O(L)` for string hash | Usually must scan keys | `O(N)` plus compare/output cost | Good for exact lookup |
| Sorted key array | `O(log N)` key comparisons, each length-dependent | `O(log N)` to find lower bound | Output-sensitive after finding range | Compact, easy for static data |
| Trie | `O(L)` average along edges | `O(L)` | Traverse matching subtree | Shares prefixes |
| Radix/compressed trie | Proportional to total compared edge label length | By prefix and edge label | Traverse subtree | Fewer nodes |
| Suffix array/index | Depends on index type | Supports different string queries | Index-dependent | Fits substring/suffix search |

`L` is key length, `N` is key count. A sorted array can locate a prefix range with two binary searches using a prefix-aware comparator, then iterate the slice. If data rarely changes, this can save memory over a Trie.

## 18. Radix Trie and Path Compression

A basic Trie creates one node per character. With many long keys having sparsely branching segments, consecutive single-child edges can be compressed into one label:

```text
Regular Trie:
    c → a → t → a → l → o → g

Radix trie:
    "catalog"
```

In a radix trie, an edge can hold a whole string instead of a single character. When searching for a prefix, match the prefix against the edge label:

- If the prefix ends in the middle of an edge label, that edge's subtree still contains the matching keys.
- If a character mismatches, there are no results.
- If insert or delete splits branches mid-label, edge labels must be split or merged.

Radix tries reduce nodes and pointers, though prefix traversal logic is more complex.

## 19. Pagination and Large Queries

If a prefix matches hundreds of thousands of keys, returning everything in one request can incur large memory and latency costs. The API can support pagination:

```text
list(prefix, limit=20, cursor=...)
```

A cursor should represent the continuation point in traversal order, such as:

- The last returned key in comparator order.
- A node path and next child position (if internal cursors may live across requests).
- A token containing prefix, comparator version, and last key.

If data changes between pages, results may duplicate or skip items. Choose semantics explicitly:

- Snapshot pagination: all pages see the same data version.
- Live pagination: each page sees the latest data, accepting shifted positions.

With keyset pagination by last key, a consistent comparator and unique tie-breaker are needed to avoid ambiguity.

## 20. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Treating an existing node as an existing key | Returns uninserted prefixes as results | Check `is_word`/terminal |
| Finding the prefix node without DFS | Only knows prefix exists, cannot list keys | Traverse subtree at prefix node |
| Iterating children in hash map order and claiming lexicographical results | Ordering is not guaranteed | Sort children or maintain child order |
| Forgetting to include the prefix itself if terminal | Misses the key equal to the prefix | Check terminal at the DFS starting node |
| Scanning the entire Trie for every prefix | Loses prefix-sharing benefit | Follow `p` edges and traverse only the subtree |
| Claiming every query with `limit` is `O(p+k)` | A prefix can have a large subtree or many branches to visit | Analyze via `V_p`, output, and early stopping |
| Ranking top-k after taking only k keys from lexicographical DFS | May miss higher-scoring keys | Visit all matches, use top-k heap, or metadata pruning |
| Updating score without updating cache | Wrong ranked suggestions | Eager update, version, or rebuild cache |
| Normalizing insert and query differently | Fails to find visually identical strings | Use the same normalization pipeline |
| Stripping accents without handling collisions | Multiple original keys collapse into one | Store aliases or use a secondary index |
| Deleting a terminal node along with its children | Loses longer keys | Only prune non-terminal, childless nodes |
| Using a Trie as if it natively supports substring search | Cannot find strings inside the middle of keys | Use a suffix index or appropriate structure |
| Returning thousands of results without pagination | Increases memory and latency | Use limit/cursor or streaming |

## 21. Practice Exercises

**Exercise 1 — Terminal.** A Trie stores only `cart`. What do `contains("car")` and `has_prefix("car")` return?

**Hint:** `contains` is false; `has_prefix` is true.

**Exercise 2 — Prefix Enumeration.** A Trie stores `car`, `cart`, `care`, `cat`. Which keys must `keys_with_prefix("car")` return?

**Hint:** `car`, `care`, `cart` when sorted in standard code point order.

**Exercise 3 — Prefix Is Itself a Key.** A Trie stores `app` and `apple`. When listing prefix `app`, why must terminal status be checked right at the prefix node?

**Hint:** To include `app` in results before traversing the `apple` branch.

**Exercise 4 — Complexity.** A prefix has length `p` yet matches one million keys. Why can we not conclude the enumeration query takes only `O(p)`?

**Hint:** The subtree must be traversed and results emitted; cost depends on `V_p` and total output size.

**Exercise 5 — Limit.** If only the first 5 suggestions in lexicographical order are needed, when can DFS stop?

**Hint:** Once 5 terminal nodes are collected; however, earlier branches in order must still be traversed.

**Exercise 6 — Ranking.** There are 10,000 keys with the same prefix, yet only top 10 by popularity are needed. How does a min-heap of size 10 help?

**Hint:** Visits 10,000 keys while keeping only the 10 best scores, ranking cost `O(R log k)` instead of sorting in `O(R log R)`.

**Exercise 7 — Cache.** Why can updating popularity at a terminal node without updating ancestors' `max_score` lose the best suggestion?

**Hint:** Pruning based on stale bounds may skip the branch holding the newly boosted key.

**Exercise 8 — Unicode.** Why might NFC and NFD representations of the same word fail to match under direct code point comparison?

**Hint:** They have different code point sequences; normalize consistently.

**Exercise 9 — Vietnamese Diacritics.** If accents are stripped, what can `ma`, `má`, and `mà` become?

**Hint:** The same secondary key `ma`; aliases or a secondary index are needed.

**Exercise 10 — Delete.** A Trie stores `car` and `cart`. After deleting `car`, is node `r` pruned?

**Hint:** No, because it still has child `t` representing `cart`.

**Exercise 11 — Radix Trie.** A prefix ends in the middle of edge label `catalog`. Can that subtree be returned?

**Hint:** Yes, if the entire prefix matches the start of the edge label; every key below that edge shares that prefix.

**Exercise 12 — Pagination.** Why might a cursor containing only the last key be insufficient if the comparator allows multiple entries with the same key?

**Hint:** A unique tie-breaker or stable ID is needed to pinpoint the next position.

## 22. Prefix Search and Autocomplete Design Checklist

Before shipping a Trie in production, verify:

1. **Edge unit:** byte, code point, grapheme, or token?
2. **Normalization:** are NFC/NFD, casefold, and accent handling consistent?
3. **Terminal:** are prefix nodes distinguished from complete keys?
4. **Prefix semantics:** does an empty prefix return all keys?
5. **Enumeration order:** code point, locale collation, or custom comparator?
6. **Limit:** does it stop early and return fewer results when requested?
7. **Ranking:** lexicographical, popularity, relevance, or personalized?
8. **Top-k:** full scan, heap of size k, top-k cache, or branch-and-bound?
9. **Cache invalidation:** when scores change, how is ancestor metadata updated?
10. **Deletion:** are only non-terminal, childless nodes pruned?
11. **Pagination:** are cursors stable when data mutates?
12. **Memory:** is a regular Trie, radix trie, or sorted array better suited?
13. **Complexity:** are visited subtree, sorting, and output size accounted for?
14. **Privacy:** if ranking is personalized, are user data and retention controlled?

## 23. Summary

Tries support prefix enumeration in two steps: **follow the prefix's characters to find the starting node**, then **traverse the subtree to collect terminal nodes**. An existing node only shows that the prefix occurs on a path; it is a complete key only when marked terminal. If lexicographical order is required, define the comparator and traverse children in that order.

Finding the prefix node typically costs `O(p)`. Enumeration cost depends on visited node count and total output length; if sorting children at each node, include the sorting cost. `limit` enables early stopping when possible, yet does not guarantee `O(p+k)` in all cases.

Autocomplete also requires choosing suggestion order. You can traverse then rank, use a top-k heap, cache top-k at nodes, or store score bounds for pruning. Each trades off query cost, update cost, and memory. For Vietnamese, normalize consistently and decide explicitly whether to preserve diacritics. **Good design begins with contracts for prefixes, terminals, comparators, ranking, and updates**, and only then chooses between a regular Trie, radix trie, or another index.
