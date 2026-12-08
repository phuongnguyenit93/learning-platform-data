# Text Search with Single Patterns, Multiple Patterns, and Multiple Queries

> **Topic:** Computer Science Algorithms → **Integrated Practice**. Choose the algorithm by workload: **KMP** for a single pattern, **Aho–Corasick** for a known pattern dictionary, **Suffix Array** for many queries on a static text. This lesson specifies overlap, duplicate IDs, empty patterns, and Unicode; it includes four Java 17 programs, run commands, stdout, and a fixed-seed differential test harness.

## 1. Contract and Indexing

Given text T of length n and pattern P of length m, find every start index i such that `T[i..i+m)=P`. Positions are 0-based start indexes with half-open match ranges.

```text
T = a b a b a
    0 1 2 3 4
P = a b a
```

Result `[0,2]`; two overlapping matches share index 2. Do not skip past the entire pattern after the first match if all occurrences are required.

Lesson conventions:

- Exact match, case-sensitive.
- Offsets are 0-based UTF-16 code units of Java `String`.
- Return all occurrences, including overlaps.
- Null/empty patterns are rejected with `IllegalArgumentException`.
- Empty text is valid; any non-empty pattern yields an empty result.
- Aho–Corasick preserves distinct pattern IDs even for duplicate pattern strings.

Empty patterns could be defined to match at all n+1 boundaries, but this lesson rejects them so all APIs stay consistent. `String.charAt()` counts UTF-16 code units, not Unicode code points or grapheme clusters. If code-point offsets are needed, convert via `codePoints().toArray()` and run on `int[]`. If case-folding or normalization is required, apply the same policy to both text and patterns before searching.

## 2. Naive Search as an Oracle

Try every start i from 0 to n−m and compare character by character. Worst-case time is O(nm) with O(1) auxiliary space beyond output. This approach is simple, independent, and well suited as an oracle on short inputs. For example, `T="aaaaaaaaab"`, `P="aaaaab"` forces naive search to repeat many long prefix comparisons.

## 3. KMP: Single Pattern

KMP preprocesses the pattern into a prefix function `pi`. `pi[i]` is the length of the longest proper border of `P[0..i]`: a substring that is both a prefix and a suffix, excluding the whole segment.

```text
P  = a b a b a c
pi = 0 0 1 2 3 0
```

When j characters have matched and the next character mismatches, transition `j=pi[j-1]` instead of resetting j to 0. When all m characters match, record `i-m+1`, then continue with `j=pi[j-1]` to preserve overlaps.

Prefix preprocessing takes O(m), scanning takes O(n), totaling **O(n+m)** time and O(m) prefix memory beyond O(z) output. If the same pattern is searched across multiple texts, build `pi` once and reuse it. Across chunked streams, preserve `j` across chunk boundaries.

### 3.1. Java 17 — KmpSinglePatternDemo

Save as **KmpSinglePatternDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;

public class KmpSinglePatternDemo {
    static int[] prefix(String p) {
        int[] pi = new int[p.length()];
        int j = 0;
        for (int i = 1; i < p.length(); i++) {
            while (j > 0 && p.charAt(i) != p.charAt(j))
                j = pi[j - 1];
            if (p.charAt(i) == p.charAt(j)) j++;
            pi[i] = j;
        }
        return pi;
    }

    static List<Integer> findAll(String text, String p) {
        if (text == null || p == null || p.isEmpty())
            throw new IllegalArgumentException("Invalid input");
        int[] pi = prefix(p);
        List<Integer> out = new ArrayList<>();
        int j = 0;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            while (j > 0 && c != p.charAt(j)) j = pi[j - 1];
            if (c == p.charAt(j)) j++;
            if (j == p.length()) {
                out.add(i - p.length() + 1);
                j = pi[j - 1];
            }
        }
        return out;
    }

    static List<Integer> naive(String text, String p) {
        if (text == null || p == null || p.isEmpty())
            throw new IllegalArgumentException("Invalid input");
        List<Integer> out = new ArrayList<>();
        for (int i = 0; i + p.length() <= text.length(); i++)
            if (text.startsWith(p, i)) out.add(i);
        return out;
    }

    public static void main(String[] args) {
        System.out.println("matches=" + findAll("ababa", "aba"));
        System.out.println("overlaps=" + findAll("aaaa", "aa"));
        System.out.println("naive oracle="
                + (findAll("ababa", "aba").equals(naive("ababa", "aba"))
                && findAll("aaaa", "aa").equals(naive("aaaa", "aa"))));
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 KmpSinglePatternDemo.java
java KmpSinglePatternDemo
```

Stdout:

```text
matches=[0, 2]
overlaps=[0, 1, 2]
naive oracle=true
```

## 4. Aho–Corasick: Multiple Patterns in One Text

Aho–Corasick compiles the dictionary into a **trie**, adding failure links and output links to scan the text in a single pass.

- Trie nodes represent prefixes; `terminal` lists store pattern IDs.
- Failure link points to the longest proper suffix that is also a pattern prefix.
- Output link points to the nearest terminal suffix, avoiding copying output lists at every node.

With patterns `"he"` and `"she"`, matching `"she"` must report both `"she"` and its suffix `"he"`.

Use BFS to build failure links. For edge `v --c--> u`, follow `fail[v]` upward until a node with a `c` transition or root; set `fail[u]` to that target node if found, otherwise root. Set `outputLink` to the failure node if it is terminal, otherwise inherit its `outputLink`.

While scanning, if the current state has no `c` edge, follow failure links until a matching edge or root. After transitioning, emit the current node's terminals and all terminals along `outputLink`. Overlaps are found naturally; duplicate patterns retain separate IDs.

Let S be total pattern length, n be text length, and z be occurrence count. Assuming O(1) expected HashMap lookup, build takes O(S), scan takes O(n+z), and memory is O(S). The program sorts output by `(start,patternId)`, adding O(z log z).

### 4.1. Java 17 — AhoCorasickMultiPatternDemo

Save as **AhoCorasickMultiPatternDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class AhoCorasickMultiPatternDemo {
    record Match(int start, int patternId) {}

    static final class Node {
        final Map<Character, Integer> next = new HashMap<>();
        final List<Integer> terminal = new ArrayList<>();
        int fail = 0, outputLink = -1;
    }

    static final class Automaton {
        final List<String> patterns;
        final List<Node> nodes = new ArrayList<>();

        Automaton(List<String> input) {
            if (input == null) throw new IllegalArgumentException("Null");
            for (String p : input)
                if (p == null || p.isEmpty())
                    throw new IllegalArgumentException("Empty pattern");
            patterns = List.copyOf(input);
            nodes.add(new Node());
            for (int id = 0; id < patterns.size(); id++) {
                int state = 0;
                String p = patterns.get(id);
                for (int i = 0; i < p.length(); i++) {
                    char c = p.charAt(i);
                    Integer next = nodes.get(state).next.get(c);
                    if (next == null) {
                        next = nodes.size();
                        nodes.get(state).next.put(c, next);
                        nodes.add(new Node());
                    }
                    state = next;
                }
                nodes.get(state).terminal.add(id);
            }
            buildFailureLinks();
        }

        private void buildFailureLinks() {
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            for (int child : nodes.get(0).next.values()) queue.add(child);
            while (!queue.isEmpty()) {
                int state = queue.remove();
                for (Map.Entry<Character, Integer> edge
                        : nodes.get(state).next.entrySet()) {
                    char c = edge.getKey();
                    int child = edge.getValue();
                    int f = nodes.get(state).fail;
                    while (f != 0 && !nodes.get(f).next.containsKey(c))
                        f = nodes.get(f).fail;
                    Integer target = nodes.get(f).next.get(c);
                    nodes.get(child).fail = target == null ? 0 : target;
                    int suffix = nodes.get(child).fail;
                    nodes.get(child).outputLink =
                            !nodes.get(suffix).terminal.isEmpty()
                            ? suffix : nodes.get(suffix).outputLink;
                    queue.add(child);
                }
            }
        }

        List<Match> findAll(String text) {
            if (text == null) throw new IllegalArgumentException("Null text");
            List<Match> out = new ArrayList<>();
            int state = 0;
            for (int i = 0; i < text.length(); i++) {
                char c = text.charAt(i);
                while (state != 0 && !nodes.get(state).next.containsKey(c))
                    state = nodes.get(state).fail;
                state = nodes.get(state).next.getOrDefault(c, 0);
                for (int v = state; v != -1; v = nodes.get(v).outputLink)
                    for (int id : nodes.get(v).terminal)
                        out.add(new Match(i - patterns.get(id).length() + 1, id));
            }
            out.sort(Comparator.comparingInt(Match::start)
                    .thenComparingInt(Match::patternId));
            return out;
        }
    }

    static List<Match> naive(String text, List<String> patterns) {
        if (text == null || patterns == null)
            throw new IllegalArgumentException("Null input");
        List<Match> out = new ArrayList<>();
        for (int id = 0; id < patterns.size(); id++) {
            String p = patterns.get(id);
            if (p == null || p.isEmpty())
                throw new IllegalArgumentException("Empty pattern");
            for (int i = 0; i + p.length() <= text.length(); i++)
                if (text.startsWith(p, i)) out.add(new Match(i, id));
        }
        out.sort(Comparator.comparingInt(Match::start)
                .thenComparingInt(Match::patternId));
        return out;
    }

    static String format(List<Match> matches, List<String> patterns) {
        List<String> labels = new ArrayList<>();
        for (Match m : matches)
            labels.add(m.start() + ":" + patterns.get(m.patternId())
                    + "#" + m.patternId());
        return labels.toString();
    }

    public static void main(String[] args) {
        List<String> p = List.of("he", "she", "hers", "his", "he");
        List<Match> found = new Automaton(p).findAll("ushers");
        System.out.println("matches=" + format(found, p));
        List<String> overlap = List.of("a", "aa", "aaa");
        List<Match> many = new Automaton(overlap).findAll("aaaa");
        System.out.println("overlapCount=" + many.size());
        System.out.println("naive oracle="
                + (found.equals(naive("ushers", p))
                && many.equals(naive("aaaa", overlap))));
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 AhoCorasickMultiPatternDemo.java
java AhoCorasickMultiPatternDemo
```

Stdout:

```text
matches=[1:she#1, 2:he#0, 2:hers#2, 2:he#4]
overlapCount=9
naive oracle=true
```

The automaton can be reused across multiple texts as long as the dictionary stays unchanged.

## 5. Suffix Array: Many Queries on One Static Text

The suffix starting at i is `T[i..n)`. A **Suffix Array (SA)** stores the start indexes of all suffixes sorted lexicographically.

For `"banana"`, sorted suffixes are `a(5), ana(3), anana(1), banana(0), na(4), nana(2)`, so `SA=[5,3,1,0,4,2]`.

Suffixes starting with the same pattern are contiguous in SA. `lowerBound` finds the first suffix not smaller than the pattern; `upperBound` finds the first suffix strictly greater than the match group.

The suffix–pattern comparator compares characters; if the entire pattern matches, it returns 0 (equal) because the pattern is a prefix of the suffix; if the suffix ends before the pattern, the suffix is smaller. The rank range `[left,right)` holds all occurrences. SA orders by suffix rather than text position; if ascending start positions are needed, sort the results. If only the count is needed, return `right-left`.

### 5.1. Doubling and Complexity

Initialize ranks from the first character. For `width=1,2,4,...`, sort suffixes by `(rank[i],rank[i+width])`, using sentinel `−1` past the end of the text. Re-compress distinct pairs into new ranks.

The Java implementation uses `Integer[]` and a comparator sort: O(log n) rounds, each O(n log n), giving **O(n log² n)** build time and O(n) auxiliary space. For pattern length m and k matches, querying takes O(m log n + k log k) when returning sorted positions. Build once for a static text; if the text changes, the old index becomes invalid.

### 5.2. Java 17 — SuffixArrayManyQueriesDemo

Save as **SuffixArrayManyQueriesDemo.java**:

```java
import java.util.Arrays;

public class SuffixArrayManyQueriesDemo {
    static final class SuffixIndex {
        final String text;
        final int[] suffixArray;

        SuffixIndex(String text) {
            if (text == null) throw new IllegalArgumentException("Null text");
            this.text = text;
            suffixArray = build(text);
        }

        private static int[] build(String text) {
            int n = text.length();
            Integer[] order = new Integer[n];
            int[] rank = new int[n];
            for (int i = 0; i < n; i++) {
                order[i] = i;
                rank[i] = text.charAt(i);
            }
            int width = 1;
            while (width < n) {
                final int step = width;
                final int[] old = rank;
                Arrays.sort(order, (a, b) -> {
                    int cmp = Integer.compare(old[a], old[b]);
                    if (cmp != 0) return cmp;
                    int x = a + step < n ? old[a + step] : -1;
                    int y = b + step < n ? old[b + step] : -1;
                    return Integer.compare(x, y);
                });
                int[] next = new int[n];
                int cls = 0;
                next[order[0]] = 0;
                for (int i = 1; i < n; i++) {
                    int a = order[i - 1], b = order[i];
                    int ax = a + step < n ? rank[a + step] : -1;
                    int bx = b + step < n ? rank[b + step] : -1;
                    if (rank[a] != rank[b] || ax != bx) cls++;
                    next[b] = cls;
                }
                rank = next;
                if (cls == n - 1 || width >= n - width) break;
                width *= 2;
            }
            int[] result = new int[n];
            for (int i = 0; i < n; i++) result[i] = order[i];
            return result;
        }

        private int compare(int start, String p) {
            int limit = Math.min(text.length() - start, p.length());
            for (int i = 0; i < limit; i++) {
                int cmp = Character.compare(text.charAt(start + i), p.charAt(i));
                if (cmp != 0) return cmp;
            }
            return limit == p.length() ? 0 : -1;
        }

        private int bound(String p, boolean upper) {
            int lo = 0, hi = suffixArray.length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                int cmp = compare(suffixArray[mid], p);
                if (upper ? cmp > 0 : cmp >= 0) hi = mid;
                else lo = mid + 1;
            }
            return lo;
        }

        int[] findAll(String p) {
            if (p == null || p.isEmpty())
                throw new IllegalArgumentException("Empty pattern");
            int left = bound(p, false), right = bound(p, true);
            int[] out = Arrays.copyOfRange(suffixArray, left, right);
            Arrays.sort(out);
            return out;
        }

        int count(String p) {
            if (p == null || p.isEmpty())
                throw new IllegalArgumentException("Empty pattern");
            return bound(p, true) - bound(p, false);
        }
    }

    static int[] naive(String text, String p) {
        if (text == null || p == null || p.isEmpty())
            throw new IllegalArgumentException("Invalid input");
        int[] buffer = new int[text.length()];
        int size = 0;
        for (int i = 0; i + p.length() <= text.length(); i++)
            if (text.startsWith(p, i)) buffer[size++] = i;
        return Arrays.copyOf(buffer, size);
    }

    public static void main(String[] args) {
        String text = "banana";
        SuffixIndex index = new SuffixIndex(text);
        System.out.println("suffixArray=" + Arrays.toString(index.suffixArray));
        String[] queries = {"ana", "na", "x", "ban", "a"};
        boolean oracle = true;
        for (String p : queries) {
            int[] found = index.findAll(p);
            System.out.printf("query=%s positions=%s%n",
                    p, Arrays.toString(found));
            oracle &= Arrays.equals(found, naive(text, p));
        }
        System.out.println("oracle=" + oracle);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 SuffixArrayManyQueriesDemo.java
java SuffixArrayManyQueriesDemo
```

Stdout:

```text
suffixArray=[5, 3, 1, 0, 4, 2]
query=ana positions=[1, 3]
query=na positions=[2, 4]
query=x positions=[]
query=ban positions=[0]
query=a positions=[1, 3, 5]
oracle=true
```

## 6. Choosing an Algorithm

| Workload | Choice | Reason |
|---|---|---|
| One pattern, one text | KMP | O(n+m), preserves overlaps |
| One pattern, many texts | KMP reuse prefix | Preprocess once |
| Many known patterns, one text | Aho–Corasick | Single pass over text |
| Same dictionary, many texts | Reuse Aho automaton | Avoid rebuilding trie |
| One static text, many arriving queries | Suffix Array | Build index once |
| Text changes | Rebuild or mutable index | Static SA tied to text |

Running KMP k times on the same text scans the text k times. Aho–Corasick shares prefix/failure structures in O(S+n+z) expected time. When k is tiny, running KMP multiple times may be simpler. Aho–Corasick fits a pre-known dictionary; Suffix Array fits pre-indexing a text for queries arriving later.

## 7. Testing and Streaming

Streaming KMP keeps prefix state `j` across chunks; streaming Aho–Corasick keeps automaton state and global offset. Resetting state at chunk boundaries drops matches spanning two chunks. Suffix Array requires the complete static text; if text changes, the old index is stale.

Tests include empty text, pattern longer than text, start/end matches, no matches, dense overlaps, duplicate IDs, suffix patterns (`"he"`/`"she"`), Unicode, empty pattern rejection, and reusing one index across multiple queries.

Differential testing checks every position against a naive oracle, not just counts. A small alphabet `{a,b,c}` makes overlaps and duplicates frequent. Fixed seeds make failures reproducible. Every returned start must satisfy `text.startsWith(pattern,start)`, positions must be ascending, and `count(pattern)==findAll(pattern).length`.

## 8. Java 17 — Differential Harness

Save as **TextSearchDifferentialHarness.java** alongside the three files above:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

public class TextSearchDifferentialHarness {
    static String randomString(Random r, int max) {
        int n = r.nextInt(max + 1);
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < n; i++)
            s.append("abc".charAt(r.nextInt(3)));
        return s.toString();
    }

    static String nonEmpty(Random r, int max) {
        String p = randomString(r, max);
        return p.isEmpty() ? "a" : p;
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Random random = new Random(557);
        for (int t = 0; t < 1200; t++) {
            String text = randomString(random, 24);
            String p = nonEmpty(random, 8);
            check(KmpSinglePatternDemo.findAll(text, p)
                    .equals(KmpSinglePatternDemo.naive(text, p)),
                    "KMP case " + t);
        }
        System.out.println("kmp cases=1200 PASS");

        for (int t = 0; t < 1200; t++) {
            String text = randomString(random, 24);
            int n = 1 + random.nextInt(5);
            List<String> patterns = new ArrayList<>();
            for (int i = 0; i < n; i++)
                patterns.add(nonEmpty(random, 7));
            var actual = new AhoCorasickMultiPatternDemo.Automaton(patterns)
                    .findAll(text);
            var expected = AhoCorasickMultiPatternDemo.naive(text, patterns);
            check(actual.equals(expected), "Aho case " + t);
        }
        System.out.println("aho cases=1200 PASS");

        for (int t = 0; t < 900; t++) {
            String text = randomString(random, 26);
            var index = new SuffixArrayManyQueriesDemo.SuffixIndex(text);
            int n = 1 + random.nextInt(6);
            for (int q = 0; q < n; q++) {
                String p = nonEmpty(random, 8);
                int[] actual = index.findAll(p);
                int[] expected = SuffixArrayManyQueriesDemo.naive(text, p);
                check(Arrays.equals(actual, expected),
                        "Suffix case " + t + " query " + q);
                check(index.count(p) == actual.length,
                        "Count mismatch " + t + " query " + q);
            }
        }
        System.out.println("suffix-array cases=900 PASS");

        String text = "điện thoại";
        check(KmpSinglePatternDemo.findAll(text, "thoại")
                .equals(List.of(5)), "KMP Unicode");
        List<String> patterns = List.of("điện", "thoại");
        var aho = new AhoCorasickMultiPatternDemo.Automaton(patterns);
        check(aho.findAll(text).equals(List.of(
                new AhoCorasickMultiPatternDemo.Match(0, 0),
                new AhoCorasickMultiPatternDemo.Match(5, 1))),
                "Aho Unicode");
        check(Arrays.equals(
                new SuffixArrayManyQueriesDemo.SuffixIndex(text)
                        .findAll("thoại"), new int[] {5}),
                "Suffix Unicode");
        System.out.println("unicode UTF-16 offsets PASS");

        boolean rejected = false;
        try {
            KmpSinglePatternDemo.findAll("abc", "");
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        try {
            new AhoCorasickMultiPatternDemo.Automaton(List.of(""));
            rejected = false;
        } catch (IllegalArgumentException ex) {
            // Expected.
        }
        try {
            new SuffixArrayManyQueriesDemo.SuffixIndex("abc").findAll("");
            rejected = false;
        } catch (IllegalArgumentException ex) {
            // Expected.
        }
        System.out.println("empty pattern rejected=" + rejected);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 KmpSinglePatternDemo.java AhoCorasickMultiPatternDemo.java SuffixArrayManyQueriesDemo.java TextSearchDifferentialHarness.java
java KmpSinglePatternDemo
java AhoCorasickMultiPatternDemo
java SuffixArrayManyQueriesDemo
java TextSearchDifferentialHarness
```

Combined stdout:

```text
matches=[0, 2]
overlaps=[0, 1, 2]
naive oracle=true
matches=[1:she#1, 2:he#0, 2:hers#2, 2:he#4]
overlapCount=9
naive oracle=true
suffixArray=[5, 3, 1, 0, 4, 2]
query=ana positions=[1, 3]
query=na positions=[2, 4]
query=x positions=[]
query=ban positions=[0]
query=a positions=[1, 3, 5]
oracle=true
kmp cases=1200 PASS
aho cases=1200 PASS
suffix-array cases=900 PASS
unicode UTF-16 offsets PASS
empty pattern rejected=true
```

## 9. Common Mistakes and Exercises

Common mistakes: dropping overlaps; wrong KMP fallback; Aho dropping terminal suffixes/duplicate IDs; forgetting z in complexity; rebuilding automaton per text; building SA with substring objects; missing −1 sentinel; inconsistent lower/upper bound comparators; taking only one suffix match; querying SA after text mutation; confusing UTF-16 units with code points; oracle checking counts only; not saving seeds.

Quick exercises:

1. `T="ababa"`, `P="aba"` → `[0,2]`.
2. `T="aaaa"`, `P="aa"` → `[0,1,2]`.
3. Prefix function of `"ababac"` → `[0,0,1,2,3,0]`.
4. KMP → O(n+m).
5. Aho `"he","she"` matching `"she"` → reports both.
6. Aho `"a","aa","aaa"` in `"aaaa"` → 9 occurrences.
7. SA of `"banana"` → `[5,3,1,0,4,2]`.
8. Query `"ana"` → `[1,3]`; `"na"` → `[2,4]`; `"a"` → `[1,3,5]`.
9. Demo SA build → O(n log² n).
10. Empty pattern per this lesson → `IllegalArgumentException`.

Checklist: define case/index/Unicode/empty-pattern rules; verify overlaps, duplicates, and suffix patterns; KMP preserves border; Aho BFS builds failure/output links; SA doubling/sentinel/two bounds; sort output positions if required; rebuild index on text change; oracle compares all positions; test Unicode and fixed seeds; account for preprocessing and output memory.

**Summary:** KMP fits single patterns; Aho–Corasick fits known pattern dictionaries; Suffix Array fits a static text with many future queries. Choose by workload, clearly define overlaps/duplicates/indexing, and verify every position against an independent oracle.
