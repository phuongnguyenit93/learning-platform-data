# Prefix Queries and Dictionaries with a Trie

## 1. Why Do We Need a Prefix Tree?

A system may store thousands or millions of words, usernames, configuration keys, product codes, or search queries. We want to answer the following questions quickly:

- Does word `w` exist in the dictionary?
- How many **stored occurrences** of word `w` are there if the input allows duplicates?
- How many stored words start with prefix `p`?
- Suggest up to `k` words starting with `p`, in lexicographic order.
- Insert a new word, delete one occurrence of a word, or completely remove a word when its occurrence count reaches 0.

A **Trie** (commonly pronounced “try”), also known as a **prefix tree**, is designed for these problems. Its defining characteristic: a path from the root following character labels represents **a prefix**. Words sharing a common beginning share the same path instead of storing that entire prefix independently.

For example, when storing `app`, `apple`, `apply`, and `ape`, all words starting with `a` share node `a`, multiple words continue through branch `ap`, and `app`, `apple`, and `apply` share branch `app`.

An exact word or prefix search of length `L` does not need to compare against every dictionary entry. It only follows **at most `L` characters** from the root; therefore, the complexity depends primarily on the **length of the query key**, not directly on the number of stored words.

In this lesson, we design a **dynamic** trie (with insert/delete), distinguish **occurrence count** from **distinct word count**, support the **empty word**, list suggestions in Java `String.compareTo` order, prove the invariants, and write a **complete Java 17+** implementation cross-checked against an independent data structure.

## 2. Modeling a Trie with Nodes and Character Edges

A standard trie has:

- A **root node** representing the empty prefix `""`.
- Each outgoing edge from a node labeled with **one character**.
- From the same node, no two child edges carry the **same character label**.
- A path from the root through labels `c_1,c_2,\ldots,c_L` represents the prefix `c_1c_2\cdots c_L`.
- A node can be marked as **end of word** while still having child nodes.

For example, a trie storing `app`, `apple`, `apply`, `ape`:

```text
(root)
  |
  a
  |
  p  [prefix "ap", not yet a word]
  | \
  p  e*        * means end of word
  |
  p*           "app" is a word
  |
  l
 / \
e*   y*

Stored words: "ape", "app", "apple", "apply"
```

**Note:** the diagram above only illustrates prefix-sharing paths. When drawn strictly edge-by-character, after `"ap"` there is an `'e'` branch to `"ape"` and a `'p'` branch to `"app"`. From `"app"` there is an `'l'` branch, then `'e'` and `'y'` form `"apple"` and `"apply"`.

A more concrete visualization:

```text
(root)
   |
  'a'
   |
  'p' -------- 'e' [END: ape]
   |
  'p' [END: app]
   |
  'l'
  / \
'e' 'y'
 |   |
END END
apple apply
```

**Common pitfall:** the node corresponding to `"app"` can be a **word-ending node** while still having child nodes because `"apple"` and `"apply"` also start with `"app"`. Thus, we cannot treat “leaf node” as the sole condition for determining whether a word exists.

### 2.1. An Existing Path Does Not Mean the Word Exists

If `"apple"` is stored, then the path `a\to p\to p` exists. However, the word `"app"` is not necessarily stored.

These are two different questions:

- `startsWith("app")`: is there at least one stored word starting with `"app"`?
- `contains("app")`: is the exact word `"app"` stored?

In a simple trie, an `isEnd` flag suffices for the second question. In a trie supporting **duplicate words**, a word-ending counter describes this more accurately.

## 3. Multiset Trie: passCount and endCount

To support inserting the same word multiple times and deleting **exactly one occurrence**, each node maintains two counters:

- `endCount(v)`: number of stored occurrences of the **exact** word represented by the path from root to `v`.
- `passCount(v)`: number of stored occurrences of words having the path to `v` as a **prefix**, including words ending directly at `v`.

For example, storing:

```text
"app"   2 times
"apple" 1 time
"apply" 1 time
"ape"   1 time
```

We have:

| Path from root | `passCount` | `endCount` |
|---|---:|---:|
| `""` (root) | 5 | 0 |
| `"a"` | 5 | 0 |
| `"ap"` | 5 | 0 |
| `"ape"` | 1 | 1 |
| `"app"` | 4 | 2 |
| `"appl"` | 2 | 0 |
| `"apple"` | 1 | 1 |
| `"apply"` | 1 | 1 |

Specifically:

\[
countPrefix("ap")=5,
\]

because there are five stored word occurrences starting with `ap` (the word `app` is counted **twice**).

\[
countExact("app")=2.
\]

Meanwhile, if the **number of distinct words** starting with `ap` is requested, there are only `4` words: `ape, app, apple, apply`. These two quantities must not be conflated.

### 3.1. The Most Important Counting Invariant

At every node `v` currently existing in the trie:

\[
\boxed{
passCount(v)=endCount(v)+
\sum_{u\text{ is a child of }v}passCount(u).
}
\]

Because every word having the prefix of `v` either **ends right at `v`** or continues through **exactly one child edge**, these cases are disjoint. This is a direct sum formula over occurrence counts.

Corollary:

\[
0\le endCount(v)\le passCount(v).
\]

For the root:

\[
\boxed{passCount(root)=\text{total number of stored word occurrences}.}
\]

If the dictionary is empty, `passCount(root)=0`.

### 3.2. The Empty Word Is Valid If the API Allows It

The path representing `""` consists only of the **root node**. If `""` is inserted once:

- `endCount(root)` increases by `1`.
- `passCount(root)` increases by `1`.
- No child node needs to be created.

If `""` and `"app"` are stored, then:

```text
countExact("")   = 1
countPrefix("")  = 2
countPrefix("a") = 1
```

The empty prefix is a prefix of **every string**, so `countPrefix("")` is the total number of stored word occurrences. However, `startsWith("")` in this lesson is defined as **“there is at least one stored word starting with the empty prefix”**, i.e., `countPrefix("")>0`. On a completely empty dictionary, `startsWith("")=false`.

Some APIs stipulate disallowing the empty word; this lesson allows and thoroughly tests it. When solving exam problems, follow the problem's convention.

## 4. Inserting a Word (insert)

For a word `w=c_0c_1\ldots c_{L-1}`:

1. Start at the root and increment `root.passCount`.
2. Traverse each character `c_i` from left to right.
3. If the current node does not yet have a child edge labeled `c_i`, create a new node.
4. Move to that child node and increment its `passCount`.
5. At the final node, increment `endCount`.
6. If before incrementing, `endCount=0`, this is a **new distinct word**, so increment the total distinct words counter.

Pseudocode:

```text
insert(word):
    node = root
    node.passCount += 1

    for c in word:
        if node.children[c] missing:
            node.children[c] = new Node()
        node = node.children[c]
        node.passCount += 1

    if node.endCount == 0:
        distinctWords += 1
    node.endCount += 1
```

If `"app"` is inserted for the first time, the path is created if missing. If `"app"` is inserted a second time, no new branch is created; only the counters along the existing path are incremented.

### 4.1. Why Increment passCount at Both the Root and the Ending Node?

The root represents the empty prefix, which belongs to **every word**. The ending node represents the prefix equal to the word itself, and **the word itself** is also a word starting with that prefix.

If incrementing `passCount` at the ending node is omitted, `countPrefix("app")` will fail to count copies of the word `app`, leading to wrong results.

### 4.2. When One Word Is a Prefix of Another Word

Insert `"app"` first, then insert `"apple"`. The `"app"` node has:

\[
endCount=1,\quad passCount=2.
\]

One stored occurrence ends right at `app`, and one continues to `apple`. This is a key case for verifying the invariant `pass=end+\sum child.pass`.

## 5. Exact Word and Prefix Queries

### 5.1. countExact(word)

To find the number of occurrences of **the exact word `word`**:

- Start from the root and follow all characters of `word`.
- If any edge is missing, return `0`.
- If the end of `word` is reached, return `endCount` of the final node.

`contains(word)` can be defined as:

\[
\boxed{contains(word)\iff countExact(word)>0.}
\]

For example, a trie containing only `"apple"`:

```text
contains("apple") = true
contains("app")   = false
```

The path `app` exists, but `endCount("app")=0`.

### 5.2. countPrefix(prefix)

To count **stored word occurrences** with prefix `prefix`:

- Follow the character path of the prefix.
- If an edge is missing, return `0`.
- If the path ends at a node, return `passCount` of that node.

`startsWith(prefix)` in this lesson means **there exists a stored word starting with prefix**:

\[
\boxed{startsWith(prefix)\iff countPrefix(prefix)>0.}
\]

Example:

```text
Stored: "ape", "app", "app", "apple", "apply"

countExact("app")   = 2
countExact("ap")    = 0
countPrefix("ap")   = 5
countPrefix("app")  = 4
startsWith("ap")    = true
startsWith("cat")   = false
```

A prefix might not be an independent word, yet many words can still lie beneath that branch.

### 5.3. Distinguishing “Occurrence Count” from “Distinct Key Count”

With data:

```text
app   x2
apple x1
apply x1
ape   x1
```

- `countPrefix("ap")=5` (by **multiplicity**).
- `suggest("ap",10)` returns **4 distinct words**: `[ape,app,apple,apply]`.
- `distinctWords=4`.

If a problem requires `distinctPrefix("ap")` in `O(|prefix|)`, we can additionally maintain `distinctSubtreeCount` at each node, incrementing **only when** a word's occurrence count transitions from 0 to 1 and decrementing **only when** it transitions from 1 to 0. We cannot use `passCount` as the distinct word count when duplicates exist.

The complete Java code below provides total `distinctWords` across the dictionary, while the suggestion list returns unique words in lexicographic order.

## 6. Safely Deleting One Occurrence (removeOne)

Deletion is trickier than insertion because branches can be **shared** by multiple words.

Suppose we have stored:

```text
"app"   2 times
"apple" 1 time
"apply" 1 time
```

If we delete **one occurrence** of `"app"`:

```text
countExact("app"): 2 -> 1
countPrefix("app"): 4 -> 3
```

The `app` branch must still exist because one copy of `app` and two child words remain.

If we delete `"app"` a second time:

```text
countExact("app"): 1 -> 0
countPrefix("app"): 3 -> 2
```

The node `app` still exists because `"apple"` and `"apply"` rely on it. Only `endCount` becomes `0`; we must not delete the entire branch.

### 6.1. Correct Deletion Algorithm

1. **Verify the word exists**: walk the entire path of `word` and confirm `endCount>0` at the final node.
2. If the path is missing or `endCount=0`: return `false` and **do not modify any counters**.
3. Save the list of nodes along the path (including root).
4. Decrement `endCount` at the final node by `1`.
5. Decrement `passCount` at the root and every node along the path by `1`.
6. If `endCount` transitions from `1` to `0`, decrement `distinctWords`.
7. Walk backward from the end of the path toward the root; if a child node has `passCount=0`, remove the edge from its parent to that child node. Stop when encountering a child node that still has `passCount>0`.

Pseudocode:

```text
removeOne(word):
    path = [root]
    node = root

    for c in word:
        if node.children[c] missing:
            return false
        node = node.children[c]
        path.append(node)

    if node.endCount == 0:
        return false

    lastCopy = (node.endCount == 1)
    node.endCount -= 1

    for each x in path:
        x.passCount -= 1

    for i from word.length-1 downto 0:
        child = path[i+1]
        if child.passCount == 0:
            path[i].children.remove(word[i])
        else:
            break

    if lastCopy:
        distinctWords -= 1
    return true
```

### 6.2. Why Prune Only When passCount Equals 0?

If `passCount(child)=0`, **no stored words** pass through that child node anymore. Removing the entire branch loses no words.

Conversely, if `passCount(child)>0`, words are still using this branch. Pruning the branch would lose data, even when `endCount(child)=0`.

Therefore, the branch-pruning condition is:

\[
\boxed{passCount(child)=0}
\]

and **not** `endCount(child)=0`.

### 6.3. Deleting a Non-Existent Word

For example, the trie contains `"apple"` but does not contain `"app"`. Calling `removeOne("app")` must return `false`, even though the path `app` exists. We must not decrement counters along this path because `endCount("app")=0`.

If we decremented `passCount` before confirming existence, we could corrupt the invariant and even create negative counters.

### 6.4. Deleting the Empty Word

For `word=""`, the path consists only of the root. If `endCount(root)>0`:

- Decrement `endCount(root)`.
- Decrement `passCount(root)`.
- There are no child edges to prune.
- If the last copy of the empty word was removed, decrement `distinctWords`.

This is consistent with the invariant formula at the root.

## 7. Listing Words by Prefix and Lexicographic Suggestions

Suppose the user types `"app"`. We want to suggest at most `k` distinct words with prefix `"app"`.

There are two phases:

1. Traverse each character of `prefix` to find the node representing that prefix. If the path does not exist, return an empty list.
2. Traverse the subtree rooted at that node in edge-label order; for each node with `endCount>0`, record the current path string into the results.

Example:

```text
Words: "ape", "app", "apple", "apply"
prefix = "app"

Lexicographic suggestions:
["app", "apple", "apply"]
```

### 7.1. Visiting Terminals Before Children

A word can be a prefix of a longer word. In standard lexicographic order comparing sequences of character units, the shorter word comes first when its entire prefix matches the longer word:

\[
"app"<"apple".
\]

Thus, at each node, if `endCount>0`, we must **emit the word at the current node before** descending into child edges.

Afterward, iterate over child edges in ascending character-label order. Then DFS returns distinct words in lexicographic order without needing to sort the result list afterward.

### 7.2. Why Use TreeMap in Java?

There are several ways to store `children`:

- `HashMap<Character,Node>`: average lookup close to `O(1)`, but iteration order is not guaranteed.
- `TreeMap<Character,Node>`: lookup `O(\log d)` with `d` branches at the node, and **iterates over labels in ascending order**.
- Array `Node[26]`: fast and simple if the character domain is guaranteed to be only `a..z`; must validate that characters fall in range.

This lesson chooses:

```java
TreeMap<Character, Node> children = new TreeMap<>();
```

so that `suggest(prefix,limit)` has an order **compatible with Java's `String.compareTo` over UTF-16 units**, and is not restricted to lowercase Latin letters only.

### 7.3. Limit Caps Distinct Words, Not Copy Counts

If `"app"` is stored 100 times, while `"apple"` is stored once, `suggest("app",2)` returns:

```text
["app", "apple"]
```

and **does not** return `"app"` twice.

To suggest by **frequency** or ranking score, a different model is needed: traverse matching words and sort by `endCount`, or store top-k metadata at each node and update it upon insertions/deletions. A trie using `TreeMap` by default provides lexicographic order, **not a popularity ranking table**.

### 7.4. Capping at Exactly k Results

During DFS, as soon as the number of results reaches `k`, stop. Thus, we do not need to enumerate every word in the subtree and then truncate the list.

However, one should not claim the cost is always `O(k)`: we may have to traverse many intermediate nodes before reaching terminals, and constructing each output string takes time proportional to its word length.

If `k=0`, return an empty list immediately. If `k<0`, the sample API throws `IllegalArgumentException`.

### 7.5. Recursive Traversal and Depth Limits

The illustrative Java code uses **recursive** DFS for readability. Maximum stack depth corresponds to the length of the deepest traversed suffix. With an extremely long word, the program could throw `StackOverflowError`, even though regular word lookups remain safe because they are iterative.

In a system accepting very long keys, recursive DFS can be replaced by an **explicit stack holding an iterator per node**, or by a justified key-length limit. This is an implementation constraint, not a theoretical limitation of tries.

## 8. Simulating Insert, Query, and Delete Together

Consider the operations in order:

```text
insert("")
insert("app")
insert("apple")
insert("app")
insert("apply")
insert("ape")
insert("bat")
insert("banana")
insert("banana")
insert("bán")
insert("áo")
```

Total stored occurrences:

\[
1+2+1+1+1+1+2+1+1=11.
\]

Total distinct words is **9**:

```text
""
"ape"
"app"
"apple"
"apply"
"banana"
"bat"
"bán"
"áo"
```

Here the display order follows Java's `String.compareTo`, not Vietnamese linguistic collation order.

### 8.1. Query Results Before Deletion

| Query | Result | Reason |
|---|---:|---|
| `totalWords()` | 11 | Counts duplicates |
| `distinctWords()` | 9 | Each distinct key counted once |
| `countExact("app")` | 2 | Inserted twice |
| `countExact("ap")` | 0 | Prefix only, not stored as a word |
| `countPrefix("ap")` | 5 | `ape` 1 + `app` 2 + `apple` 1 + `apply` 1 |
| `countPrefix("app")` | 4 | `app` 2 + `apple` 1 + `apply` 1 |
| `countPrefix("")` | 11 | Root counts everything |
| `contains("apple")` | true | A complete stored word |
| `startsWith("ban")` | true | Has `banana` |
| `startsWith("cat")` | false | No such branch |

Suggestions:

```text
suggest("ap",3) = ["ape","app","apple"]
suggest("app",10) = ["app","apple","apply"]
suggest("",4) = ["","ape","app","apple"]
```

The empty word is listed first in the empty-prefix query because it is a terminal at the root; a shorter word precedes every longer word starting with it.

### 8.2. Deleting the First Copy of app

```text
removeOne("app") = true
countExact("app") = 1
totalWords() = 10
distinctWords() = 9
```

One copy of `app` still remains, so the distinct word count does not change.

### 8.3. Deleting the Second Copy of app

```text
removeOne("app") = true
removeOne("app") again = false

countExact("app") = 0
countPrefix("app") = 2
suggest("app",10) = ["apple","apply"]
```

The `app` node still exists thanks to `apple` and `apply`, but `endCount("app")=0`. This is the most important example for avoiding the bug of “deleting all words starting with the same prefix”.

### 8.4. Deleting the Empty Word and banana

```text
removeOne("") = true
countPrefix("") = 8

removeOne("banana") = true
countExact("banana") = 1

removeOne("banana") = true
countExact("banana") = 0

totalWords() = 6
distinctWords() = 6
```

After two deletions of `banana`, since no other word uses the `banan...` branch, nodes with no remaining words passing through them are pruned from the trie. The words `bat` and `bán` remain because they follow different branches.

## 9. Complete Java 17+: Trie with Counters, Deletion, and Autocomplete

The illustrative problem establishes a unified contract:

- Distinguishes character units **exactly**, being case-sensitive and diacritic-sensitive.
- Allows the empty word `""`.
- Allows inserting the same word multiple times; `insert` increments the stored occurrence count.
- `countExact` and `countPrefix` return **stored occurrence counts**, of type `long`.
- `removeOne` deletes **one copy**, returning `false` and modifying nothing if the word is absent.
- `suggest(prefix,limit)` returns **distinct words in `String.compareTo` order**, up to `limit` results; `limit=0` returns `[]`, and `limit<0` is rejected.
- `null` is rejected with `NullPointerException`.
- The code uses `charAt` and `TreeMap<Character,...>`, meaning trie edges follow **UTF-16 units**, without automatic Unicode normalization or Vietnamese collation order.
- Counters of type `long` guard against the case where total insertions reach `Long.MAX_VALUE`; further insertions are disallowed to prevent overflow.

**Standalone file:** `TriePrefixDictionaryDemo.java`.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.TreeMap;

public final class TriePrefixDictionaryDemo {
    private TriePrefixDictionaryDemo() {
    }

    private static final class Node {
        final TreeMap<Character, Node> children =
            new TreeMap<>();

        long passCount;
        long endCount;
    }

    public static final class Trie {
        private final Node root = new Node();
        private long distinct;

        public long totalWords() {
            return root.passCount;
        }

        public long distinctWords() {
            return distinct;
        }

        private Node walk(String key) {
            Objects.requireNonNull(key, "key");

            Node node = root;
            for (int i = 0; i < key.length(); i++) {
                node = node.children.get(key.charAt(i));
                if (node == null) {
                    return null;
                }
            }
            return node;
        }

        public void insert(String word) {
            Objects.requireNonNull(word, "word");

            // Every child node has passCount <= root.passCount.
            // As long as the total has not overflowed, incrementing all counters is safe.
            if (root.passCount == Long.MAX_VALUE) {
                throw new ArithmeticException(
                    "too many stored word occurrences"
                );
            }

            Node node = root;
            node.passCount++;

            for (int i = 0; i < word.length(); i++) {
                char c = word.charAt(i);
                node = node.children.computeIfAbsent(
                    c, ignored -> new Node()
                );
                node.passCount++;
            }

            if (node.endCount == 0) {
                distinct++;
            }
            node.endCount++;
        }

        public long countExact(String word) {
            Node node = walk(word);
            return node == null ? 0 : node.endCount;
        }

        public long countPrefix(String prefix) {
            Node node = walk(prefix);
            return node == null ? 0 : node.passCount;
        }

        public boolean contains(String word) {
            return countExact(word) > 0;
        }

        public boolean startsWith(String prefix) {
            return countPrefix(prefix) > 0;
        }

        public boolean removeOne(String word) {
            Objects.requireNonNull(word, "word");

            List<Node> path =
                new ArrayList<>(word.length() + 1);
            Node node = root;
            path.add(root);

            for (int i = 0; i < word.length(); i++) {
                node = node.children.get(word.charAt(i));
                if (node == null) {
                    return false;
                }
                path.add(node);
            }
            if (node.endCount == 0) {
                return false;
            }

            boolean removedLastCopy = node.endCount == 1;
            node.endCount--;
            for (Node item : path) {
                item.passCount--;
            }

            // Prune branches that no remaining word passes through.
            for (int i = word.length() - 1; i >= 0; i--) {
                Node child = path.get(i + 1);
                if (child.passCount == 0) {
                    path.get(i).children.remove(
                        word.charAt(i)
                    );
                } else {
                    break;
                }
            }

            if (removedLastCopy) {
                distinct--;
            }
            return true;
        }

        private static void collect(
                Node node, StringBuilder current,
                List<String> output, int limit) {
            if (output.size() >= limit) {
                return;
            }

            // A word ending at this node precedes its suffixes.
            if (node.endCount > 0) {
                output.add(current.toString());
            }
            if (output.size() >= limit) {
                return;
            }

            for (Map.Entry<Character, Node> entry
                    : node.children.entrySet()) {
                current.append(entry.getKey());
                collect(
                    entry.getValue(), current, output, limit
                );
                current.setLength(current.length() - 1);

                if (output.size() >= limit) {
                    return;
                }
            }
        }

        public List<String> suggest(
                String prefix, int limit) {
            Objects.requireNonNull(prefix, "prefix");
            if (limit < 0) {
                throw new IllegalArgumentException(
                    "limit must be nonnegative"
                );
            }
            if (limit == 0) {
                return List.of();
            }

            Node node = walk(prefix);
            if (node == null || node.passCount == 0) {
                return List.of();
            }
            List<String> results = new ArrayList<>();
            collect(
                node, new StringBuilder(prefix),
                results, limit
            );
            return results;
        }

        // For testing only: re-verify every node using
        // pass = end + sum(pass of children).
        private record Counts(long total, long distinct) {
        }

        private static Counts inspect(Node node) {
            long total = node.endCount;
            long different = node.endCount > 0 ? 1 : 0;

            for (Node child : node.children.values()) {
                if (child.passCount <= 0) {
                    throw new AssertionError(
                        "unpruned empty child"
                    );
                }
                Counts sub = inspect(child);
                total += sub.total();
                different += sub.distinct();
            }

            if (node.passCount != total
                    || node.endCount < 0
                    || node.endCount > node.passCount) {
                throw new AssertionError(
                    "trie count invariant violated"
                );
            }
            return new Counts(total, different);
        }

        public void assertInvariants() {
            Counts counts = inspect(root);
            if (counts.total() != root.passCount
                    || counts.distinct() != distinct) {
                throw new AssertionError(
                    "global counters disagree"
                );
            }
        }
    }

    // Independent oracle: map from word -> stored count.
    // Does not use nodes, passCount, or failure/tree structures.
    private static long referencePrefix(
            Map<String, Integer> dictionary,
            String prefix) {
        long count = 0;

        for (Map.Entry<String, Integer> entry
                : dictionary.entrySet()) {
            if (entry.getKey().startsWith(prefix)) {
                count += entry.getValue();
            }
        }
        return count;
    }

    private static List<String> referenceSuggest(
            Map<String, Integer> dictionary,
            String prefix, int limit) {
        return dictionary.keySet().stream()
            .filter(word -> word.startsWith(prefix))
            .sorted()
            .limit(limit)
            .toList();
    }

    private static long referenceTotal(
            Map<String, Integer> dictionary) {
        long total = 0;
        for (int count : dictionary.values()) {
            total += count;
        }
        return total;
    }

    private static String randomWord(
            Random random, int tokens) {
        String[] alphabet = {"a", "b", "á", "🙂"};
        StringBuilder result = new StringBuilder();

        for (int i = 0; i < tokens; i++) {
            result.append(
                alphabet[random.nextInt(alphabet.length)]
            );
        }
        return result.toString();
    }

    private static String quoted(List<String> words) {
        return words.stream()
            .map(word -> "\"" + word + "\"")
            .toList()
            .toString();
    }

    private static void require(
            boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        Trie empty = new Trie();
        System.out.println(
            "Empty dictionary: total=" + empty.totalWords()
            + " prefixEmpty=" + empty.countPrefix("")
            + " startsWithEmpty=" + empty.startsWith("")
            + " suggest=" + empty.suggest("", 3)
        );

        Trie trie = new Trie();
        String[] input = {
            "", "app", "apple", "app", "apply",
            "ape", "bat", "banana", "banana",
            "bán", "áo"
        };
        for (String word : input) {
            trie.insert(word);
        }

        System.out.println(
            "Initial: total=" + trie.totalWords()
            + " distinct=" + trie.distinctWords()
        );
        System.out.println(
            "Exact: app=" + trie.countExact("app")
            + " ap=" + trie.countExact("ap")
        );
        System.out.println(
            "Prefix: ap=" + trie.countPrefix("ap")
            + " app=" + trie.countPrefix("app")
            + " empty=" + trie.countPrefix("")
        );
        System.out.println(
            "Boolean: apple=" + trie.contains("apple")
            + " ban=" + trie.startsWith("ban")
            + " cat=" + trie.startsWith("cat")
        );
        System.out.println(
            "Suggest ap 3: " + trie.suggest("ap", 3)
        );
        System.out.println(
            "Suggest app 10: " + trie.suggest("app", 10)
        );
        System.out.println(
            "Suggest empty 4: "
            + quoted(trie.suggest("", 4))
        );

        boolean removed = trie.removeOne("app");
        System.out.println(
            "Remove app 1: " + removed
            + " exact=" + trie.countExact("app")
            + " total=" + trie.totalWords()
        );
        boolean removed2 = trie.removeOne("app");
        boolean removed3 = trie.removeOne("app");

        System.out.println(
            "Remove app 2: " + removed2
            + " remove app 3: " + removed3
        );
        System.out.println(
            "After app: prefix=" + trie.countPrefix("app")
            + " suggest=" + trie.suggest("app", 10)
        );
        System.out.println(
            "Remove empty: " + trie.removeOne("")
            + " total=" + trie.totalWords()
        );
        System.out.println(
            "Remove banana 1: "
            + trie.removeOne("banana")
            + " exact=" + trie.countExact("banana")
        );
        System.out.println(
            "Remove banana 2: "
            + trie.removeOne("banana")
            + " exact=" + trie.countExact("banana")
        );
        trie.assertInvariants();
        System.out.println(
            "Final: total=" + trie.totalWords()
            + " distinct=" + trie.distinctWords()
        );

        boolean negativeLimitRejected = false;
        try {
            trie.suggest("a", -1);
        } catch (IllegalArgumentException expected) {
            negativeLimitRejected = true;
        }
        System.out.println(
            "Negative limit rejected: "
            + negativeLimitRejected
        );

        Trie tested = new Trie();
        Map<String, Integer> oracle = new HashMap<>();
        Random random = new Random(379L);

        int operations = 0;
        int queryChecks = 0;

        for (int trial = 0; trial < 4_000; trial++) {
            String word = randomWord(
                random, random.nextInt(8)
            );
            int operation = random.nextInt(5);

            if (operation <= 1) {
                tested.insert(word);
                oracle.merge(word, 1, Integer::sum);
            } else if (operation == 2) {
                int previous = oracle.getOrDefault(word, 0);
                boolean expected = previous > 0;
                boolean actual = tested.removeOne(word);

                require(actual == expected,
                    "remove mismatch trial=" + trial
                );

                if (previous == 1) {
                    oracle.remove(word);
                } else if (previous > 1) {
                    oracle.put(word, previous - 1);
                }
            }

            tested.assertInvariants();
            operations++;

            // Query after every operation, compared against the independent map.
            String candidate = randomWord(
                random, random.nextInt(8)
            );
            String prefix = candidate.substring(
                0, random.nextInt(candidate.length() + 1)
            );
            int limit = random.nextInt(7);

            long expectedPrefix =
                referencePrefix(oracle, prefix);
            long expectedExact =
                oracle.getOrDefault(word, 0);

            require(tested.countExact(word) == expectedExact,
                "countExact mismatch trial=" + trial
            );
            require(tested.contains(word)
                    == (expectedExact > 0),
                "contains mismatch trial=" + trial
            );
            require(tested.countPrefix(prefix)
                    == expectedPrefix,
                "countPrefix mismatch trial=" + trial
            );
            require(tested.startsWith(prefix)
                    == (expectedPrefix > 0),
                "startsWith mismatch trial=" + trial
            );
            require(tested.suggest(prefix, limit).equals(
                    referenceSuggest(oracle, prefix, limit)),
                "suggest mismatch trial=" + trial
            );

            require(tested.totalWords()
                    == referenceTotal(oracle),
                "total mismatch trial=" + trial
            );
            require(tested.distinctWords()
                    == oracle.size(),
                "distinct mismatch trial=" + trial
            );
            queryChecks++;
        }

        System.out.println(
            "Random operations verified: " + operations
        );
        System.out.println(
            "Random query checks: " + queryChecks
        );
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 TriePrefixDictionaryDemo.java
java TriePrefixDictionaryDemo
```

**Standard output:**

```text
Empty dictionary: total=0 prefixEmpty=0 startsWithEmpty=false suggest=[]
Initial: total=11 distinct=9
Exact: app=2 ap=0
Prefix: ap=5 app=4 empty=11
Boolean: apple=true ban=true cat=false
Suggest ap 3: [ape, app, apple]
Suggest app 10: [app, apple, apply]
Suggest empty 4: ["", "ape", "app", "apple"]
Remove app 1: true exact=1 total=10
Remove app 2: true remove app 3: false
After app: prefix=2 suggest=[apple, apply]
Remove empty: true total=8
Remove banana 1: true exact=1
Remove banana 2: true exact=0
Final: total=6 distinct=6
Negative limit rejected: true
Random operations verified: 4000
Random query checks: 4000
```

### 9.1. Why Does the Code Store `passCount` at the Root as Well?

`totalWords()` is simply `root.passCount`. Each `insert` increments root by one, and each successful `removeOne` decrements root by one. For the empty prefix, `walk("")` immediately returns root, so `countPrefix("")=totalWords()`.

### 9.2. Why Does distinct Change Only When endCount Crosses 0?

If `app` is already stored once and inserted a second time, we only add a **duplicate copy**; there is no new distinct word. `distinct` increments when `endCount` before insertion is `0`.

Upon deletion, if `endCount` is `2` and decreases to `1`, the word still exists, so distinct does not change. Distinct decrements only when `endCount` goes from `1` to `0`.

### 9.3. Why Not Prune a Node When endCount=0?

In the example, after deleting all copies of `app`, the node representing `app` has `endCount=0` but `passCount=2` because `apple` and `apply` remain. The pruning condition based on `passCount=0` preserves the necessary prefix path.

### 9.4. Why Do TreeMap and Terminal-Before-Children Give Lexicographic Order?

For two distinct words:

- If one word is a prefix of the other, the shorter word is emitted at its terminal node before DFS descends into children.
- If they differ at some position, the two branches have different `char` labels; `TreeMap` visits the smaller label first.

That is precisely Java's `String.compareTo` rule over UTF-16 units. The `suggest` results contain no duplicates and are sorted in this exact order.

### 9.5. Why Use long Instead of int for Counters?

With many insertions, the total number of **stored occurrences** can exceed `Integer.MAX_VALUE` even when the number of nodes is not large; for instance, inserting `"a"` billions of times.

`long` expands the counting range. The sample guards against `root.passCount` reaching `Long.MAX_VALUE` so a subsequent insertion cannot overflow. The properties `passCount(node)\le root.passCount` and `endCount(node)\le passCount(node)` guarantee that child counters cannot overflow as long as the root still has room.

If a real system requires occurrence counts exceeding even `long`, a different data model and counter (such as `BigInteger` or distributed storage) is needed rather than silently letting numeric types overflow.

### 9.6. Why Can HashMap Serve as an Oracle?

`HashMap<String,Integer>` stores **each full word** and its occurrence count without using a trie or `passCount` nodes. The oracle iterates through all keys to count prefixes and generates suggestions via `startsWith` filtering followed by `sorted`.

Therefore, if the trie mistakenly deletes a child node, miscounts copies, or lists results out of order, the output will diverge from this independent implementation. That testing approach is stronger than comparing two tries that share the same bug.

## 10. Proving Operations Preserve the Invariant

### 10.1. Base Case

An empty trie has only the root:

\[
passCount(root)=endCount(root)=0.
\]

There are no children, so:

\[
passCount(root)=endCount(root)+0.
\]

`distinctWords=0` and `totalWords=0`.

### 10.2. Insertion Step

Consider word `w` with path through nodes `v_0=root,v_1,\ldots,v_L`.

- At the ending node `v_L`, `endCount` increments by one and `passCount` increments by one. Both sides of the invariant equation increase by one.
- At each intermediate node `v_i`, one of its child nodes has `passCount` incremented by one, while `passCount(v_i)` also increments by one. The formula still holds.
- Nodes not on the path remain unchanged.
- If new nodes were created, their initial counters are all `0`; after updating along the insertion path, they also satisfy the formula.

Thus, `insert` preserves:

\[
passCount(v)=endCount(v)+\sum child.passCount.
\]

### 10.3. Deletion Step When the Word Exists

When deleting one copy of `w`:

- At the final node, `endCount` and `passCount` both decrement by one.
- At intermediate nodes, `passCount` decrements by one and `passCount` of exactly one child branch decrements by one.
- Nodes outside the path remain unchanged.

Because `endCount(w)>0` was verified beforehand, every `passCount` along the path is at least `1`, so no negative counters are created.

If a branch reaches `passCount=0`, no words use it anymore. We can remove that branch; its contribution to the children's sum is `0`, so pruning does not break the invariant at the parent.

### 10.4. Correctness of Queries

The path root→node represents a prefix exactly. Therefore:

- `countExact(w)` returns the stored occurrence count ending **at node(w)**, which is `endCount`.
- `countPrefix(p)` returns the stored occurrence count passing through **node(p)**, which is `passCount`.
- If no path exists for the query, no stored word can start with that path.
- DFS in the subtree of `p` emits exactly the remaining terminals below, which are precisely the words with prefix `p`.

This is a proof based on **the meaning of each node** and the counter invariants, independent of any specific insertion order.

## 11. Complexity: Query Length, Branching Factor, and Result Size

Let:

- `L`: number of character units in the word to insert/delete.
- `p`: length of the query prefix.
- `d`: maximum number of child branches at a node.
- `N`: number of nodes in the trie.
- `R`: total number of characters across all words actually returned in the suggestion list.
- `V_s`: number of nodes visited by DFS when generating suggestions.

With `TreeMap<Character,Node>`, each edge traversal via `get/computeIfAbsent/remove` takes `O(\log(d+1))` in the worst case (at a node with `d` branches).

| Operation | Time, excluding unusual allocation overhead | Auxiliary space |
|---|---|---|
| `insert(word)` | `O(L\log(d+1))` | Up to `O(L)` new nodes |
| `countExact(word)` | `O(L\log(d+1))` | `O(1)` |
| `countPrefix(prefix)` | `O(p\log(d+1))` | `O(1)` |
| `contains` / `startsWith` | Same as corresponding query | `O(1)` |
| `removeOne(word)` | `O(L\log(d+1))` | `O(L)` to store parent path |
| `suggest(prefix,k)` | `O(p\log(d+1)+V_s+R)` | `O(h+R)` for stack + results |
| `totalWords` / `distinctWords` | `O(1)` | `O(1)` |

Here `h` is the maximum DFS depth. Using a `HashMap` and assuming `O(1)` average lookup time, path-following operations can average near `O(L)`. If the alphabet is fixed and indexed directly via an array, `O(L)` can also be achieved with a constant alphabet size.

**Note:** when `d` is large and some branches have no nearby terminals, `suggest` may still traverse many nodes before emitting `k` results; one cannot blindly claim the cost is only `O(p+k)`. Building the output strings requires `O(R)` work.

### 11.1. Memory of a Trie

Each **distinct prefix** corresponds to at most one node, so:

\[
\boxed{
N\le 1+\sum_{\text{distinct word}}|word|.
}
\]

Words sharing prefixes save nodes compared to building separate paths for every word, yet each node carries object, map, and reference overhead. When there are many very short words or a large alphabet, overhead can be significant.

Inserting duplicate words **does not** increase the number of nodes if the path already exists; it only increments counters.

Total memory for the trie is `O(N)` node and edge objects, though the constant factor depends on how `children` is represented.

### 11.2. A Trie Is Not Automatically More Memory-Efficient Than HashMap

If you only need to check **exact word membership**, `HashSet<String>` or `HashMap<String,Integer>` is often simpler, more compact, and faster on many datasets. A trie becomes particularly attractive when there are many **prefix** queries, autocomplete/finding words sharing a prefix, or when exploiting character-path structure.

Not every dictionary system should be switched to a trie. Consider query patterns, data size, alphabet, memory footprint, and ordering requirements.

## 12. Unicode, Vietnamese, and “Lexicographic Order” Are Different Concepts

### 12.1. Java char and UTF-16

Java `String` stores **UTF-16 units**. A Unicode character outside the Basic Multilingual Plane, such as the emoji `🙂`, typically takes **two `char` units** (a surrogate pair).

This trie creates one edge per `charAt(i)`, so an emoji traverses two edges. Insertion, lookup, prefix counting, and suggestions remain consistent with **`String.startsWith` and `String.compareTo` over UTF-16 units**, provided all methods apply the exact same rule.

However, “word length” here means **number of code units**, not necessarily the number of Unicode code points or user-perceived characters.

If a problem requires a trie over **code points**, you can extract `int codePoint` values via `String.codePoints()`, store edges in `Map<Integer,Node>`, and reconstruct strings via `appendCodePoint`. In that case, you must redefine sorting rules and how prefixes split inside a surrogate pair.

### 12.2. Vietnamese Diacritics and Unicode Normalization

Two strings that look nearly identical may be encoded differently:

- A precomposed accented vowel as a single code point.
- The same vowel represented as a base character plus a combining diacritic.

A trie matches **exact code sequences**, so the two representations are not automatically treated as the same word. To unify them, you must **normalize both inserted data and query data** (e.g., NFC) under a consistent policy.

If the system wants accent-insensitive search, it must also clearly define accent stripping, handling the letter `đ`, case normalization, and mapping results back to original forms. This is application-layer logic, not a built-in feature of a trie.

### 12.3. Sorting by UTF-16 Is Not Vietnamese Alphabetical Order

`TreeMap<Character,...>` iterates over labels by `char` value; `String.compareTo` compares strings by UTF-16 code units. Therefore, an accented string such as `"áo"` does not necessarily appear right next to every word starting with `"a"` in linguistic intuition.

If sorting according to Vietnamese rules is required, you can use `java.text.Collator` with the appropriate locale when sorting suggestions, or design custom normalization/sort keys. When using a collator on whole words, **DFS order via a TreeMap of individual code units is not guaranteed to match Collator order**. Do not label this output as “standard Vietnamese lexicographic order”.

### 12.4. Distinguishing Literal Prefix from Fuzzy Autocomplete

A prefix trie only finds words starting **exactly** with the prefix. If the user mistypes a character or omits diacritics, literal lookup may return an empty list.

Suggestions based on fuzzy matching, edit distance, language context, usage frequency, or personalized ranking require additional algorithmic layers. A trie can serve as a candidate structure, but it does not solve all search requirements by itself.

## 13. Ways to Store children and Structural Variants

### 13.1. Fixed Array of 26 Characters

When the problem guarantees all words consist solely of `a..z`, you can use:

```java
Node[] children = new Node[26];
int id = c - 'a';
```

Advantage: `O(1)` edge traversal and simple operations. Disadvantage: each node reserves space for 26 children even if most are unused; does not support accented letters, uppercase, digits, or emoji without changing the model.

You must validate `'a'<=c<='z'` before computing the index and accessing the array. If the input includes uppercase letters or Unicode data, `c-'a'` can be negative or exceed 25.

### 13.2. HashMap<Character,Node>

Saves child-table space on sparse branches, with average lookup near `O(1)`. However, iteration order in `HashMap` is **not lexicographically sorted**. If ordered suggestions are needed, child keys must be sorted at traversal time, or a sorted structure like `TreeMap` must be used.

### 13.3. TreeMap<Character,Node>

Used in the sample code: branches are ordered, convenient for autocomplete matching `String.compareTo`, in exchange for `O(\log d)` lookup and higher overhead than arrays in some cases.

### 13.4. Compressed Trie / Radix Tree

If many nodes have only **one child** and are not marked as word endings, a chain of single-child edges can be compressed into one edge carrying a **character string**. This structure is commonly called a **radix tree / compressed trie**.

Advantage: reduces node count and overhead when there are long unbranched segments. Disadvantage: insert/delete must split/merge edge labels when a key branches off, and multiple characters must be compared along an edge.

Do not apply the counting formula `pass=end+\sum child.pass` mechanically if the structure and semantics have changed; invariants must be redefined for each compressed/terminal edge.

### 13.5. Suffix Trie and Suffix Tree Are Not Regular Dictionary Tries

A trie of **dictionary words** serves **prefix** queries. To query whether an arbitrary string **occurs inside** a text, consider structures such as suffix trie/suffix tree/suffix array or automaton. You cannot use a prefix dictionary trie and expect it to solve general substring queries out of the box.

## 14. Application Scenarios and Choosing the Right API

### 14.1. Autocomplete While Typing

After each character the user types, query:

```text
suggest(prefix, 5)
```

Walking the prefix path quickly identifies the suggestion subtree. If the dictionary is dynamic, `insert`/`removeOne` update counters so suggestions never include completely deleted words.

However, production systems must also account for Unicode normalization, ranking, sensitive data protection, concurrent users, and dictionary updates during reads.

### 14.2. Checking Word Existence

`contains(word)` returns a boolean. If word frequency must be counted, `countExact(word)` stores multiplicity, though one must ensure frequency means insertion count rather than user lookup count.

### 14.3. Prefix Counting for Statistics

`countPrefix(prefix)` returns the stored occurrence count of words with that prefix, useful for key statistics, code-count checks, or grouping names starting with a given string. When **unique key count** is needed, maintain a separate distinct counter or traverse terminals.

### 14.4. Deleting Data Without Breaking Shared Branches

In a contact list containing `"An"`, `"Anh"`, and `"Anita"`, deleting `"An"` must not lose the two longer names. This is why `endCount` and `passCount` must be distinguished during deletion.

### 14.5. Prefix Queries Are Not Substring Containment Queries

`startsWith("cat")` finds words starting with `cat`; it does not return `"educate"` just because `cat` appears in the middle. If substring containment is required, a standard prefix trie cannot answer quickly without additional indices or structures.

## 15. QA and Independent Random Testing

A correct program does not just pass a few examples. Interleaved insert/delete operations can introduce counter bugs after many rounds.

### 15.1. Simple Reference Oracle

Use a `HashMap<String,Integer>` independent of the trie:

- `insert(w)`: `map[w]++`.
- `removeOne(w)`: if `map[w]>0`, decrement; if it reaches `0`, remove key; if absent, return `false`.
- `countExact(w)`: `map.getOrDefault(w,0)`.
- `countPrefix(p)`: iterate over all entries, summing counts where `word.startsWith(p)`.
- `suggest(p,k)`: filter keys with `startsWith(p)`, sort using `String.compareTo`, and keep up to `k` keys.
- `distinctWords`: `map.size()`; `totalWords`: sum of all values.

This approach is slower on prefix queries, yet simple and **independent of trie algorithms**, making it suitable as an oracle on small data.

### 15.2. Verify Invariants After Every Operation

The code includes `assertInvariants()`, traversing every node to recompute:

\[
passCount(node)=endCount(node)+\sum_{child}passCount(child).
\]

And also checks:

\[
distinctWords=\#\{node:endCount(node)>0\},
\]

\[
totalWords=passCount(root).
\]

Checking the entire tree can take `O(N)`, so this is a **test/diagnostic** tool, not necessarily meant to run after every operation in production.

### 15.3. Generating Data with Duplicates, Empty Words, and Unicode

The Java program uses `Random(379L)` to generate **4,000 random operations** with an alphabet containing:

```text
"a", "b", "á", "🙂"
```

Words can have `0..7` tokens, covering empty words, shared prefixes, and emoji (two UTF-16 code units). Operations include insertion, single-copy deletion, or queries only.

After each operation:

1. Compare the `removeOne` result (if executed) against the oracle.
2. Verify invariants at every node.
3. Compare `countExact`, `contains`, `countPrefix`, and `startsWith`.
4. Compare `suggest(prefix,limit)` against the independently sorted list.
5. Compare total stored occurrences and total distinct words.

When generating test prefixes, `String.substring` cuts at an arbitrary UTF-16 boundary, which may land in the middle of a surrogate pair. That remains valid within the program's **code-unit contract** and helps catch implementations that accidentally mix different index units. If an application requires prefixes only at Unicode code point boundaries, a different query generator is needed.

### 15.4. Important Edge Cases

```text
Empty trie:
  totalWords=0
  distinctWords=0
  countPrefix("")=0
  startsWith("")=false
  suggest("",10)=[]

Inserting the empty word:
  endCount(root) increases
  passCount(root) increases
  suggest("",10) includes ""

Inserting the same word twice:
  countExact(word)=2
  distinctWords increases by only 1

Word is a prefix of another word:
  insert("app")
  insert("apple")
  removeOne("app")
  contains("apple") remains true

Deleting a non-existent word:
  removeOne(word)=false
  all counters remain unchanged

Deleting the last copy:
  distinctWords decreases by exactly 1
  branch is pruned only if passCount=0

Non-existent prefix:
  countPrefix=0
  suggest=[]

Prefix equals an entire word:
  countPrefix(word) counts both word and longer words

Limit equals 0:
  suggest(prefix,0)=[]

Negative limit:
  throws IllegalArgumentException

Words with diacritics or emoji:
  matches literally by UTF-16
  no automatic accent stripping or normalization

Many duplicate words:
  suggest lists each distinct word once
```

### 15.5. Why Random Tests Do Not Replace Proofs

When all 4,000 operations match the oracle, we have strong empirical evidence for the implementation on the test dataset, especially regarding shared-branch deletion bugs. However, the proof in Section 10 explains **why** `passCount`/`endCount` always hold for every valid sequence of operations.

Combining testing with proof yields a data structure with clearer, more maintainable behavior.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Using only `isEnd` when duplicates are allowed | Cannot track exact stored counts | Use `endCount` |
| Treating an existing path as an existing word | `contains("app")` returns true when only `apple` is stored | Check `endCount>0` |
| Not incrementing `passCount` at the terminal node | `countPrefix(word)` misses the word itself | Increment at every node on the path including root |
| Not incrementing `passCount(root)` | `countPrefix("")` is wrong | Root represents the empty prefix |
| Confusing multiplicity with distinct word count | Wrong prefix counts | Distinguish `passCount` and `distinct` |
| Checking path existence on deletion without checking `endCount` | May decrement an unstored prefix | Confirm `endCount>0` first |
| Decrementing counters before verifying existence | Counters may go negative or become inconsistent | Verify before modifying |
| Pruning branch when `endCount=0` | Loses longer words sharing the prefix | Prune only when `passCount=0` |
| Deleting entire branch when deleting one copy | Loses remaining copies and child words | `removeOne` decrements by 1 only |
| Failing to decrement `distinct` when deleting last copy | Distinct word statistics become wrong | Decrement only on `endCount:1\to0` |
| Repeating words in suggestions by copy count | Duplicate entries in autocomplete | Emit each terminal once |
| Visiting child nodes before terminal | `apple` could appear before `app` | Emit terminal before children |
| Using `HashMap` and assuming sorted traversal | Erratic suggestions | Use `TreeMap` or sort branches |
| Claiming frequency-based suggestions while doing lexicographic DFS | Wrong ranking criteria | Add ranking metadata |
| Not handling empty prefix | Wrong totals or missing empty word | Define root convention clearly |
| Using `c-'a'` for arbitrary characters | Index errors with uppercase, accents, emoji | Validate alphabet or use Map |
| Assuming `charAt` returns Unicode code point | Wrong length expectations on emoji | Specify UTF-16 code units |
| Assuming TreeMap sorts in standard Vietnamese order | Accent/emoji order ignores locale | Sort with Collator if needed |
| Normalizing on insert only, not on query | Queries miss stored data | Apply same normalization policy |
| Not rejecting `limit<0` | Ambiguous empty return or inconsistent errors | Define contract and validate |
| Recursive DFS on very deep words | Potential StackOverflowError | Explicit stack or key-length limit |
| Using `int` counters with massive insertions | Overflow and negative counts | Use `long` and check overflow |
| Using a prefix trie for arbitrary substring queries | Prefix trie does not directly solve substring matching | Choose an appropriate substring index |
| Testing deletion only on isolated words | Fails to catch shared-branch bugs | Test `app` + `apple` and duplicates |
| Testing a trie against a near-identical trie | Both share the same invariant bugs | Use independent HashMap + filter/sort |

## 17. Self-Practice Exercises with Answers

**Exercise 1 — Structure.** What is a trie and why do words with a common prefix share paths?

*Answer:* A trie is a character-edged tree where each node corresponds to a prefix. Two words sharing a prefix follow the same sequence of edges to that prefix's node and diverge only where their characters differ.

**Exercise 2 — Path vs. Word.** `apple` is stored, but `app` has not been stored. What is `countExact("app")`?

*Answer:* `0`, even though path `app` exists. `countPrefix("app")` is `1` if only one `apple` is stored.

**Exercise 3 — Duplicate Words.** Store `app` twice and `apple` once. What are `countExact("app")` and `countPrefix("app")`?

*Answer:* `2` and `3`.

**Exercise 4 — Empty Prefix.** Store `""` once and `"a"` twice. What is `countPrefix("")`?

*Answer:* `3`. Root has `passCount=3`; `countExact("")=1`.

**Exercise 5 — Terminal.** Why can the node representing `app` have both `endCount>0` and child nodes?

*Answer:* `app` is a stored word; `apple` or `apply` can also be stored and continue through child edges from that same node.

**Exercise 6 — Deleting a Copy.** `endCount("app")=3`, and `removeOne("app")` is called once. How do the new `endCount` and distinct word count change?

*Answer:* `endCount=2`; distinct word count is **unchanged**.

**Exercise 7 — Deleting the Last Copy.** `endCount("app")=1`, deleted once. When may the `app` node be pruned?

*Answer:* When after deletion `passCount("app")=0`; if `apple` exists, `passCount` remains positive and it must not be pruned.

**Exercise 8 — Deleting an Absent Word.** Only `apple` is stored. What must `removeOne("app")` return?

*Answer:* `false`; keep all counters and branches unchanged because `app` was never stored.

**Exercise 9 — Node Formula.** Write the invariant relating `passCount`, `endCount`, and child nodes.

*Answer:*

\[
passCount(v)=endCount(v)+\sum_{child}passCount(child).
\]

**Exercise 10 — Suggestions.** Store `ape,app,app,apple,apply`. What does `suggest("ap",3)` return?

*Answer:* `[ape,app,apple]`, each distinct word once, in lexicographic order.

**Exercise 11 — Limit.** What does `suggest("app",0)` return? What about `suggest("app",-1)`?

*Answer:* `[]`, and throws `IllegalArgumentException` per this lesson's contract.

**Exercise 12 — Complexity.** Why does `countPrefix(p)` not need to traverse every word under branch `p`?

*Answer:* Occurrence counts are maintained in `passCount` at `p`'s node; simply follow `|p|` characters and read the counter.

**Exercise 13 — Multiplicity and Distinct.** Store `app` three times and `apple` once. How many stored occurrences have prefix `app`, and how many distinct words lie under that prefix?

*Answer:* `4` stored occurrences, `2` distinct words.

**Exercise 14 — TreeMap.** Why is `TreeMap` advantageous if suggestions should follow Java's `String.compareTo` order?

*Answer:* It iterates over child labels in ascending `char` order. Combined with emitting terminals before children, DFS produces UTF-16 lexicographic order.

**Exercise 15 — Vietnamese.** Why does `TreeMap` order not necessarily match Vietnamese dictionary order?

*Answer:* `TreeMap` compares `char` values in UTF-16 rather than following Vietnamese syllable/diacritic collation rules.

**Exercise 16 — Emoji.** Why can the emoji `🙂` traverse two edges in this Java trie?

*Answer:* It is encoded as two UTF-16 code units; the code iterates over `word.charAt(i)` rather than code points.

**Exercise 17 — Unicode Normalization.** Are two visually identical strings with different Unicode encodings treated as the same word by the trie?

*Answer:* Not by default. Both insertion and query inputs must be normalized consistently if the application requires treating them as equivalent.

**Exercise 18 — Child Array.** When can `Node[26]` be used?

*Answer:* When the input alphabet is guaranteed to contain only `a..z` (or has a valid finite mapping); bounds checking is required and per-node memory overhead must be accepted.

**Exercise 19 — Popularity-Based Autocomplete.** Are `TreeMap` and DFS alone enough to rank the most searched words first?

*Answer:* Not yet. DFS gives lexicographic order. Frequency metadata and dedicated top-k logic are needed to rank by popularity.

**Exercise 20 — Reference Test.** Why is using `HashMap<String,Integer>` and filtering via `startsWith` valuable for testing a trie?

*Answer:* `HashMap` stores complete words without node or path-count structures; independent counting/filtering/sorting catches trie maintenance bugs.

## 18. Checklist When Solving Prefix Queries with a Trie

1. Does the problem ask for exact words, prefixes, or **arbitrary** substrings?
2. Can words repeat? Is a `boolean` or **multiplicity** needed?
3. Is the **distinct word** count needed separately from occurrence counts?
4. Does root represent prefix `""` and properly count the empty word?
5. Do `endCount` and `passCount` at each node have exact meanings?
6. After insert/delete, is `pass=end+\sum child.pass` preserved?
7. Does `countExact` check terminal status rather than just path existence?
8. Does `countPrefix` return `passCount` at the prefix node?
9. Is `startsWith` defined as **there is a stored word starting with prefix**?
10. Before deleting, is `endCount>0` verified?
11. Does deletion remove only **one copy**, not all copies, if the API is `removeOne`?
12. Are branches pruned only when `passCount=0`, not because `endCount=0`?
13. Does `distinct` increment on `end:0\to1` and decrement on `end:1\to0`?
14. When suggesting, is the terminal word emitted before longer words?
15. Are child nodes traversed in an order matching the sorting criterion?
16. Is `limit` handled for `0`, negative values, and values exceeding available results?
17. Is it clear that current suggestions are **lexicographic**, not popularity-ranked?
18. Does Java `String` use `charAt`/UTF-16, and does the application require code points or Vietnamese normalization?
19. Is complexity checked against **key length**, branching factor, visited nodes, and total output length?
20. Have duplicates, empty words, words that are prefixes of other words, invalid deletions, last-copy deletions, and Unicode been tested?
21. Is every operation verified against an independent Map oracle and per-node invariants?

## Key Takeaways

A trie node represents a **prefix**. In the multiset model, there are two counters:

\[
\boxed{endCount(v)=\text{stored occurrences ending at }v,}
\]

\[
\boxed{passCount(v)=\text{stored occurrences passing through }v.}
\]

Crucial invariant:

\[
\boxed{
passCount(v)=endCount(v)+\sum_{child}passCount(child).
}
\]

Exact lookup reads `endCount`, while prefix lookup reads `passCount`. When deleting a copy, prune only branches with **no remaining words passing through** (`passCount=0`). For Java lexicographic suggestions, visit **terminals first and children in ascending `TreeMap` order**, stopping after `k` distinct words.

A trie excels when there are **many prefix queries**; path-following operations have cost proportional to word/prefix length (plus branch lookup cost). Distinguish UTF-16 lexicographic order from Vietnamese collation, and do not confuse copy counters with distinct key counts.

**What determines correctness is not the tree diagram, but consistent node semantics, counter formulas, and deletion logic that preserves shared branches.**
