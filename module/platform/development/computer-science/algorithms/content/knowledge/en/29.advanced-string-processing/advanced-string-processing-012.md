# Choosing an Index by Query Count and Text Size

**Choosing an index by query count and text size** is the decision problem of **whether to scan the text for each pattern or pay a preprocessing cost to build a reusable lookup structure**. The exact same string-search algorithm may fit well when only a few queries arrive, yet become a bottleneck under thousands of queries against an unchanged text. Conversely, building a heavy index for a single query can be far slower than a direct scan.

This lesson belongs to **Advanced String Processing** in Computer Science Algorithms. We establish a cost model over text size, query count, and memory; compare naive search, KMP, Z-function, suffix array, suffix automaton, suffix tree, Aho–Corasick, rolling hash, and compressed indices; outline a practical decision procedure; and then use **Java 17** to illustrate strategy selection, exact pattern location with KMP and suffix array, and verification against a brute-force oracle.

**Core message:** there is no single “best index” for every problem. You must weigh the **specific query task**, **how many times the index is reused**, **build cost**, **query and output cost**, **memory**, and **whether the text is mutated**.

## 1. Characterize the Workload Before Choosing an Algorithm

Let:
- `n=|T|`: length of text T. In this lesson's Java code, length is measured in **Unicode code points**.
- `q`: total number of pattern queries against the same version of T.
- `P_i`: the i-th query pattern, of length `m_i`.
- `k_i`: number of matching positions returned for the i-th query.
- `M`: memory budget for the index.
- `u`: number of times the text is modified during usage.
- `\Sigma`: symbol alphabet, affecting transition structures and comparison cost.

Two sums matter frequently:

\[
\sum_{i=1}^{q}m_i
\qquad\text{and}\qquad
\sum_{i=1}^{q}k_i.
\]

Never look solely at `n` to pick an algorithm; the same `n` with `q=1` versus `q=100000` has completely different preprocessing economics.

### Questions to Answer

1. **One pattern or many patterns?** A single one-off pattern; many known patterns batch-processed simultaneously; or patterns arriving dynamically after text preparation?
2. **Static or dynamic text?** An immutable file, occasional version updates, or a continuously arriving stream?
3. **Query type:** does the pattern occur; how many times; at which positions; arbitrary slices; common prefixes; approximate queries?
4. **Output size:** does a query return 0 positions or millions? Regardless of index lookup speed, **emitting k results takes at least Ω(k)** time.
5. **Memory:** is there room for an O(n)-element index? In Java, `Integer[]`, objects, and `HashMap` carry substantial overhead.
6. **Characters and normalization:** ASCII bytes, Unicode code points, UTF-16, word tokens, or linguistic dictionary order?
7. **Latency vs. throughput:** must the very first query respond immediately, or does only total batch time matter?
8. **Need exact positions or just counts?** Some indices test existence/count rapidly, yet listing positions requires extra data.

**Know your output before optimizing the structure.** For instance, a suffix automaton is great for asking “is P a substring of T?”, yet does not automatically yield a list of starting positions in `O(m+k)` without adding position-tracking mechanisms.

## 2. Direct Scan, KMP, and Z: No Large Index Needed

### Naive Scan

For each position j from 0 to `n−m`, compare pattern P with the slice of T starting at j, stopping on the first mismatch.

- One query: **O(nm)** worst case.
- Extra memory excluding output: **O(1)** for pointers/comparisons.
- Very easy to implement; useful as an **oracle to verify** other algorithms.
- On short patterns and non-adversarial real data, mismatches fail early; practical performance can be good, yet **never treat good average speed as an O(n) guarantee**.

For example, `T="aaaaaaaa..."` and `P="aaaaab"` force repeated comparisons, pushing naive scan close to `nm`.

### KMP — Preprocess the Pattern, Scan the Text

KMP uses a prefix function / failure links to avoid re-comparing matched prefixes of the pattern when a match fails.

- Preprocess **pattern P**: O(m), storing `pi[]` of size O(m).
- Scan **text T**: O(n), finding all match positions including overlaps.
- Each independent pattern query: **O(n+m)** time, O(m) auxiliary space beyond output positions.
- Can scan T in **streaming** fashion without holding the entire text in an index array.

KMP fits well when **q is small**, T can change between queries, memory is tight, or a safe implementation with proven linear time is desired.

### Z-Function and Concatenated Strings

A complexity-equivalent alternative builds `P + sentinel + T`, computes Z across the combined sequence, and checks `Z[m+1+j]≥m` for each position j in T.

- Each query: **O(n+m)** time.
- Storing the full concatenated sequence and Z array: **O(n+m)** space.
- Convenient for prefix matching and concatenated-string tasks; yet when simply scanning T with minimal memory, **KMP is usually more space-friendly**.

**Key point:** building `pi` per P is not building a reusable text index across **all P on T**. With q distinct patterns, KMP/Z essentially scans T once **per pattern**.

## 3. Text Indexing: Suffix Array

A **suffix array (SA)** stores the starting positions of all **nonempty suffixes** of T in lexicographic order. Once built, all suffixes having prefix P form **one contiguous segment in SA**.

Suppose `T="banana"`:

~~~text
SA = [5,3,1,0,4,2]

rank  start  suffix
0     5      a
1     3      ana
2     1      anana
3     0      banana
4     4      na
5     2      nana
~~~

When querying `P="ana"`, **two binary searches** find both boundaries of the suffix group starting with `"ana"`. The matched SA slice holds positions `[3,1]` in lexicographic order; if ascending text positions are desired, sort to **[1,3]**.

### Cost of Prefix Doubling in Java

The illustrative implementation builds SA by:
1. Assigning initial ranks by code point value.
2. Comparing pairs `(rank[i],rank[i+len])` for `len = 1,2,4,8,...`.
3. For `i+len≥n`, using sentinel rank **−1**, smaller than every code point.
4. Sorting suffix indices by old rank pairs, compressing new ranks, and stopping once all suffixes have distinct ranks.

Using `Arrays.sort(Integer[], comparator)`, each round sorts in O(n log n) across O(log n) rounds:

\[
\boxed{\text{SA build: }O(n\log^2 n)\text{ time, }O(n)\text{ auxiliary space}.}
\]

This is the complexity **of this lesson's Java code**, not the optimal bound. Counting/radix sort on rank pairs achieves O(n log n), and linear-time builders exist in suitable models.

For a pattern of length m:
- **Existence check / counting matching suffixes:** two binary searches, each comparison reading up to m code points, so **O(m log n)**.
- **Returning k positions in SA order:** `O(m log n + k)`.
- **Returning k positions in ascending text order:** requires sorting k positions, becoming **`O(m log n + k log k)`**.

An index **does not eliminate output cost**. If `T="aaaa..."` and `P="a"`, `k≈n`, so even instant boundary lookup must emit nearly n positions.

### Which Queries Suit Suffix Arrays?

- Same **static or rarely updated T**, with many patterns P arriving **sequentially and unknown upfront**.
- Querying prefixes of suffixes, counting occurrences, locating positions.
- Additional queries like LCP, distinct substrings, repeated segments, substring lexicographic order: add **LCP and RMQ** as needed.

Do not build SA just because T is long if **`q=1`** and you only need exact pattern matching: KMP in O(n+m) is the simpler baseline.

### LCP and Auxiliaries Have Their Own Costs

The `LCP[r]` array between adjacent suffixes in SA can be built in O(n) via Kasai after SA. An RMQ on LCP answers LCP between arbitrary suffixes, yet RMQ adds its own preprocessing and memory. Never treat these add-ons as “free” if the workload does not need them.

## 4. Suffix Automaton and Suffix Tree: When Queries Change

### Suffix Automaton (SAM)

A suffix automaton represents all **substrings** of T via states and character transitions.

- Build is typically **O(n)** in character count under suitable transition-lookup models; maximum states O(n) (at most `2n−1` for `n≥2`).
- Testing whether P occurs as a substring: follow character transitions in **expected/guaranteed O(m)** depending on map/array transitions.
- Can count occurrences if `endpos`/occurrence metadata is propagated in length order.
- **Listing starting positions** requires extra position-tracing design; do not assume every location query is O(m).

SAM is compelling for **heavy membership query workloads**, distinct-substring problems, or **append-only texts** under suitable update models. Arbitrary middle insertions/deletions do not update SAM in O(1).

### Suffix Tree

A suffix tree compresses the trie of all suffixes, allowing edge-label traversal across slices:
- Linear-time builders exist under suitable alphabet and operational models.
- Pattern lookup follows edge labels, typically **O(m)** to reach the locus, plus **O(k)** if listing k positions.
- Supports LCP, repeated segments, and many substring queries.

In exchange, implementation is tricky; object, pointer, and edge-label overhead often makes practical memory larger than array-based SA. Do not pick a suffix tree purely for an attractive Big-O bound when RAM and engineering complexity are constrained.

### When Does SAM Beat SA?

If queries mostly ask **“does P exist?”** repeatedly on large T and transition memory fits, SAM answers in O(m), avoiding SA's `log n` binary search factor. If you frequently need **position lists** or **suffix lexicographic order**, SA is usually more direct and transparent.

## 5. Aho–Corasick: Many Known Patterns, Single Text Scan

This represents a **different** decision axis from “indexing T”. When **the entire pattern set** `P_1,...,P_q` is known upfront and searched in **the same T**, instead of indexing T with SA, build a **trie and failure links over the patterns** and scan T **once** with Aho–Corasick.

Let `L=\sum_i |P_i|` be total pattern length and `K` be total matches across all patterns.

With efficient transitions, typical complexity is:

\[
\boxed{O(L+n+K)\text{ to build over patterns and scan text},}
\]

with transition cost depending on alphabet representation and failure handling. Space scales with trie nodes and transitions; dense transition tables consume far more space than sparse maps, especially on Unicode.

**Practical advantage:** instead of q KMP scans of T, T is scanned just once for all q patterns. This is often the best strategy when **q is large and all patterns are known beforehand**.

For example, a fixed dictionary of 10,000 keywords to locate inside a long log: Aho–Corasick is a natural fit. If patterns arrive **one by one independently over time**, rebuilding the multi-pattern automaton on every change is far less attractive than in a static batch.

**Warning:** outputs can explode when many patterns share prefixes/suffixes on repetitive text; the algorithm still emits `K` results if all matches are requested. Empty patterns need a separate contract; many Aho–Corasick libraries do not treat empty patterns as matching every boundary.

### Aho Indexes Patterns; SA/SAM Index Text

This is the strategic distinction:
- **SA/SAM:** pays build cost on **T** to answer arbitrary future P.
- **Aho–Corasick:** pays build cost on **known pattern set P** to scan **T once**.
- **KMP/Z:** pays tiny cost per P, scanning T each time.

Before asking “which index should I build?”, identify **which side is reused**: the text, the pattern set, or both.

## 6. Rolling Hash, n-Grams, and Fixed-Length Indices

**Rolling hash** computes slice hashes from prefix hashes and powers to compare slice hashes in O(1) after preprocessing. It helps for:
- testing slice equality across many queries;
- binary searching common-segment length;
- grouping many fixed-length slices;
- building a position hash table of k-grams when all patterns have fixed length k.

Two crucial caveats:
1. **Hash collisions:** distinct strings can share identical hashes. When **zero errors** are allowed, verify characters on hash hits or use an exact method.
2. **A hash table for length k** does not generalize cleanly to thousands of patterns of **varying lengths**. Indexing every length scales storage up to O(n²).

For queries matching whole words or tokens, an **inverted index** (token → document/position list) often fits better. It searches **words/phrases** post-tokenization, which is **not identical** to arbitrary character-level substring matching. Searching `"ana"` inside `"banana"` is substring matching; a word index on `"banana"` will not find `"ana"`.

### FM-Index and Compressed Indices

For huge texts where memory is critical, consider an **FM-index** based on the Burrows–Wheeler transform and rank structures. It enables **backward search** to count/test patterns in compressed space in appropriate implementations. However:
- Operation cost depends on rank/select structures and alphabet encoding.
- **Listing positions** requires SA sampling or locate structures; output location is not free.
- Building compressed indices, handling Unicode/large texts, and updating can be complex.

Under strict RAM budgets on mostly read-only data, FM-index is worth studying and benchmarking. Never compare Big-O alone while ignoring access latency, compression ratio, build time, and maintenance complexity.

## 7. Practical Comparison Table

| Approach | Preprocessing | Single length-m pattern query | Index memory (excluding results) | Best fit |
| --- | --- | --- | --- | --- |
| Direct scan | O(1) | O(nm) worst case | O(1) | Prototyping, oracle, tiny patterns |
| KMP | O(m) per pattern | O(n+m) | O(m) | Few queries, streaming, mutating T |
| Z on `P + sentinel + T` | O(n+m) per query | O(n+m) | O(n+m) | Prefix problems, concatenated strings |
| Suffix array (comparator build) | O(n log²n) on T | `O(m log n + k log k)` for k sorted positions | O(n) | Static T, many ad-hoc P, positions needed |
| Suffix automaton | Typically O(n) on T | O(m) existence, excluding locate | O(n) states/transitions in suitable model | Heavy membership queries |
| Suffix tree | O(n) builders exist | O(m+k) to locate and list | O(n), large constant | Complex prefix/suffix queries |
| Aho–Corasick | O(L) or alphabet-dependent | One scan of T: O(n+K) post-build | O(L) nodes/transitions | Large **known** pattern batch |
| k-gram hash | O(n) for fixed k | Hash lookup + candidate verification | O(n) for fixed k | Many patterns of identical length |
| FM-index | Implementation-dependent | Backward search via m + rank; locate extra | Compressed | Massive texts, read-heavy queries |
| Inverted index | Token/data dependent | Token/postings lookup, not arbitrary substring | Postings size | Word/token semantic search |

**Notes:** k is returned match count; L is total length of known patterns; K is total batch matches. Bounds for SAM, suffix tree, and Aho assume appropriate transition structures; on Unicode or sparse maps, constants/bounds vary.

## 8. Break-Even Formula for Indexing

To compare **per-query scanning** against **building an index on T**, let:
- `B`: one-time index build cost.
- `S`: cost of scanning one query **without an index**.
- `R`: cost of answering one query **with the index**.
- `q`: number of queries executed against **the same text version**.

Approximate total cost:

\[
C_{scan}=qS,
\qquad
C_{index}=B+qR.
\]

Indexing wins on total cost when:

\[
B+qR<qS.
\]

If `S>R`, rearranging gives:

\[
\boxed{q>\frac{B}{S-R}.}
\]

This is the conceptual **break-even query threshold**. If `S≤R`, indexing never pays off under this simple cost model. Naturally, **memory must suffice** and update rebuilds must not erase the benefit.

### Illustrative Operation-Count Model for SA

Assume average pattern length `\bar m` and comparator-based SA:

\[
B\approx n(\log_2 n)^2,\quad
S\approx n+\bar m,\quad
R\approx \bar m\log_2 n.
\]

Then:

\[
C_{scan}\approx q(n+\bar m),\qquad
C_{SA}\approx n(\log_2 n)^2+
q\bar m\log_2 n.
\]

This is **purely an educational analytical model**, not measured wall-clock time. It **ignores** comparator constants, Java allocation/GC, memory locality, sorting k output positions, pattern-length variance, and other index optimizations.

For `n=1,000,000`, `\bar m=8`, `\log_2 n≈20`:
- SA build in model: roughly `1,000,000×20²=400,000,000` units.
- One KMP scan: roughly `1,000,008` units.
- One SA query: roughly `8×20=160` units before emitting results.
- Model break-even lies around **400 queries**.

Thus:
- Only **`q=2`** queries: running KMP twice is sensible.
- **`q=5,000`** independent queries on static T with sufficient RAM: building SA becomes attractive.
- If all 5,000 patterns are known upfront and T is scanned once, **Aho–Corasick can fit even better**.

Never turn 400 into a rigid universal rule across machines or datasets. It shifts dramatically with SA builder choice, pattern-length distribution, result counts, JVM warm-up, cache behavior, I/O, and RAM budget.

### Easily Overlooked Costs

**Output cost.** If a pattern occurs k times, no matter how quickly the index locates the matching suffix interval, k positions must still be allocated, stored, transmitted, or printed. When k approaches n, output generation dominates lookup time.

**Update cost.** If T is edited u times, a static suffix array usually must be rebuilt per version unless dynamic maintenance is implemented. Total build cost can become `(u+1)B`, not B. If each version sees only a few queries, repeated rebuilds do not pay off.

**Memory.** Big-O O(n) does not guarantee fitting in RAM. In Java, an `int[]` of n elements uses ~4n bytes of payload; multiple arrays, `Integer[]` boxing, SA/LCP, and GC overhead push real memory far higher. For `n=10⁷` or above, estimate byte footprints and benchmark.

**Cold-start latency vs. throughput.** Total time across q queries differs from **first-query latency**. Building an index upfront before answering the first question may violate strict real-time responsiveness requirements.

## 9. Strategy Selection Procedure

**Step 1 — Pin down the exact problem.** If exact substring matching is asked, the options above apply. If accent-insensitive matching, fuzzy search, edit distance, token search, or document ranking is desired, change the problem model first.

**Step 2 — Check pattern availability.**
- **One or a few patterns, no reuse:** KMP or Z, sometimes brute force suffices.
- **Many known patterns scanning a text/batch:** Aho–Corasick.
- **Ad-hoc patterns arriving later against long-lived, rarely updated T:** text index like SA or SAM.

**Step 3 — Lock down query semantics.**
- Existence only: SAM can excel under heavy queries.
- Position lists required: SA directly yields match slices; KMP remains simple for small q.
- LCP, suffix order, distinct substrings: SA + LCP is worth considering.
- Token search across documents: inverted index instead of character-level suffix structures.
- Compression on massive read-only corpora: consider FM-index and locate cost.

**Step 4 — Check text lifecycle.**
- Static T: index-build amortization is straightforward.
- Append-only T: streaming KMP for query streams; SAM supports appending for some targets.
- Frequent middle insertions/deletions: static SA must rebuild; consider specialized dynamic indices or per-query scans.

**Step 5 — Check break-even and memory.** Estimate q, distributions of m and k, version count, and index bytes. Eliminate options exceeding RAM or latency limits. Never mistake past query counts for guaranteed future query volume.

**Step 6 — Benchmark on representative data.** Measure build time, per-query time, total time, p95 latency, peak heap/GC, and output emission speed separately. Warm up the JVM appropriately and keep patterns and output formats identical when comparing.

**Step 7 — Verify correctness via an oracle.** On small data, check all returned positions from KMP/SA/Aho against direct matching, including empty patterns, Unicode, and overlapping hits.

### Summary Decision Tree

~~~text
Are there q queries to process?
├─ No → no index needed
└─ Yes
   ├─ Does T update frequently?
   │  └─ Yes → prefer scan/KMP or suitable dynamic structure
   ├─ Insufficient memory for an index?
   │  └─ Yes → KMP/streaming, consider compressed structures
   ├─ Are all patterns known upfront and scanned together?
   │  └─ Yes → consider Aho–Corasick
   └─ Independent patterns arriving on static T
      ├─ q below break-even → KMP/Z
      └─ q above break-even and sufficient RAM
         ├─ Need positions / suffix order → suffix array
         ├─ Mostly existence queries → suffix automaton
         └─ Massive compressed corpus → FM-index
~~~

This tree helps **narrow choices**, not act as an absolute rule. On borderline cases, benchmarking always beats a rigid heuristic threshold.

## 10. Case Study: Three Workloads, One Text

Suppose a system holds T of roughly **one million code points**, with average pattern length 8.

| Workload | Goal | Choices to consider |
| --- | --- | --- |
| **A:** 2 queries, T read once | Find all positions of two patterns | Run KMP twice; building SA is unlikely to pay off |
| **B:** 5,000 user queries over time, T unchanged | Find positions of many distinct P | SA can amortize build cost and cut query time |
| **C:** 5,000 known patterns, find all in one pass | Batch keyword scan | Aho–Corasick is often a very strong fit |

If T changes every 3 queries, Workload B fragments into many versions. You must compute indexing benefit using **q per version**, never q summed across all versions.

If Workload B asks only **whether a pattern exists**, needing no positions, a suffix automaton changes the trade-off. If Workload B mostly queries `"a"` in an all-`'a'` text, output size k is huge, and building SA will not eliminate output emission time.

### When a Query Needs Only Match Count

In a suffix array, bounds `[lo,hi)` bracket all suffixes starting with P, so the occurrence count equals **`hi−lo`** without sorting or materializing k positions. Depending on the application, **counting k** can be dramatically faster than **listing k**. In the Java demo below, the method returns **all positions**, hence incurring result-sorting cost.

## 11. Java 17: Same Text, KMP and Suffix Array

The complete program below has three distinct parts:
1. **Illustrative decision helper** `recommend` using a build/scan/query cost model accounting for mutating T, upfront pattern batches, and RAM limits. It returns **a recommendation**, not a proof of fastest execution.
2. Two **fully implemented, runnable algorithms**: non-indexing KMP on T and a reusable prefix-doubling suffix array supporting multiple patterns. The program **does not implement Aho–Corasick**, even though `recommend` may suggest it for known-batch workloads.
3. Independent test suite using `naiveMatches` and `naiveSuffixArray` to verify KMP and SA outputs.

All returned positions are **0-based Unicode code point offsets**. Conversion to **UTF-16 Java String offsets** is provided separately. By convention, the empty pattern matches at **all `n+1` boundaries**, including after the final character.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class ChoosingTextIndexDemo {
    enum Recommendation {
        NO_QUERIES,
        KMP_PER_QUERY,
        AHO_CORASICK_BATCH,
        SUFFIX_ARRAY
    }

    // Educational heuristic, NOT a benchmark.
    // canKeepIndex: enough RAM for a persistent text index.
    static Recommendation recommend(
            long n, long q, long averagePatternLength,
            boolean textChanges,
            boolean allPatternsKnownTogether,
            boolean canKeepIndex) {
        if (n < 0 || q < 0 || averagePatternLength < 0) {
            throw new IllegalArgumentException(
                    "Nonnegative workload required");
        }
        if (q == 0) return Recommendation.NO_QUERIES;
        if (textChanges || !canKeepIndex) {
            return Recommendation.KMP_PER_QUERY;
        }
        if (allPatternsKnownTogether && q >= 4 && n > 0) {
            // Candidate: Aho-Corasick is NOT implemented below.
            return Recommendation.AHO_CORASICK_BATCH;
        }

        double lg = Math.log(Math.max(2.0, (double) n))
                / Math.log(2.0);
        double saBuild = n * lg * lg;
        double scanCost = q * (n + averagePatternLength);
        double indexedCost = saBuild
                + q * averagePatternLength * lg;

        return indexedCost < scanCost
                ? Recommendation.SUFFIX_ARRAY
                : Recommendation.KMP_PER_QUERY;
    }

    static int[] points(String text) {
        return Objects.requireNonNull(
                text, "text").codePoints().toArray();
    }

    static int[] listToArray(List<Integer> a) {
        int[] out = new int[a.size()];
        for (int i = 0; i < out.length; i++) {
            out[i] = a.get(i);
        }
        return out;
    }

    static int[] boundaries(int n) {
        int[] result = new int[n + 1];
        for (int i = 0; i <= n; i++) result[i] = i;
        return result;
    }

    // O(n+m), builds no persistent index on text.
    // Outputs every position, including overlapping matches.
    static int[] kmp(int[] text, int[] p) {
        int n = text.length, m = p.length;
        if (m == 0) return boundaries(n);

        int[] pi = new int[m];
        for (int i = 1, j = 0; i < m; i++) {
            while (j > 0 && p[i] != p[j]) {
                j = pi[j - 1];
            }
            if (p[i] == p[j]) j++;
            pi[i] = j;
        }

        List<Integer> hits = new ArrayList<>();
        int j = 0;
        for (int i = 0; i < n; i++) {
            while (j > 0 && text[i] != p[j]) {
                j = pi[j - 1];
            }
            if (text[i] == p[j]) j++;
            if (j == m) {
                hits.add(i - m + 1);
                // Allow OVERLAPPING subsequent matches.
                j = pi[j - 1];
            }
        }
        return listToArray(hits);
    }

    static int[] naiveMatches(int[] text, int[] p) {
        List<Integer> hits = new ArrayList<>();
        for (int start = 0;
                start + p.length <= text.length;
                start++) {
            boolean same = true;
            for (int j = 0; j < p.length; j++) {
                if (text[start + j] != p[j]) {
                    same = false;
                    break;
                }
            }
            if (same) hits.add(start);
        }
        return listToArray(hits);
    }

    // Direct suffix comparison, FOR ORACLE USE ONLY.
    static int compareSuffix(int[] text, int a, int b) {
        while (a < text.length && b < text.length) {
            if (text[a] != text[b]) {
                return Integer.compare(text[a], text[b]);
            }
            a++;
            b++;
        }
        if (a == text.length && b == text.length) return 0;
        return a == text.length ? -1 : 1;
    }

    static int[] naiveSuffixArray(int[] text) {
        Integer[] order = new Integer[text.length];
        for (int i = 0; i < text.length; i++) {
            order[i] = i;
        }
        Arrays.sort(order,
                (a, b) -> compareSuffix(text, a, b));
        int[] sa = new int[text.length];
        for (int i = 0; i < sa.length; i++) {
            sa[i] = order[i];
        }
        return sa;
    }

    // Prefix doubling SA build: O(n log^2 n) time.
    static int[] buildSuffixArray(int[] text) {
        int n = text.length;
        if (n == 0) return new int[0];

        Integer[] order = new Integer[n];
        int[] rank = Arrays.copyOf(text, n);
        for (int i = 0; i < n; i++) order[i] = i;

        for (int len = 1; len < n;
                len = len >= n / 2 ? n : len * 2) {
            final int step = len;
            final int[] oldRank = rank;

            Arrays.sort(order, (a, b) -> {
                int first = Integer.compare(
                        oldRank[a], oldRank[b]);
                if (first != 0) return first;

                int a2 = step < n - a
                        ? oldRank[a + step] : -1;
                int b2 = step < n - b
                        ? oldRank[b + step] : -1;
                return Integer.compare(a2, b2);
            });

            int[] nextRank = new int[n];
            nextRank[order[0]] = 0;

            for (int r = 1; r < n; r++) {
                int a = order[r - 1];
                int b = order[r];
                int a2 = step < n - a
                        ? oldRank[a + step] : -1;
                int b2 = step < n - b
                        ? oldRank[b + step] : -1;
                boolean different =
                        oldRank[a] != oldRank[b]
                        || a2 != b2;

                nextRank[b] = nextRank[a]
                        + (different ? 1 : 0);
            }

            rank = nextRank;
            if (rank[order[n - 1]] == n - 1) break;
        }

        int[] result = new int[n];
        for (int i = 0; i < n; i++) {
            result[i] = order[i];
        }
        return result;
    }

    static final class TextIndex {
        final String original;
        final int[] text;
        final int[] sa;

        TextIndex(String original) {
            this.original = Objects.requireNonNull(
                    original, "original");
            this.text = points(original);
            this.sa = buildSuffixArray(text);
        }

        int[] kmpFind(String pattern) {
            return kmp(text, points(pattern));
        }

        // 0 if pattern is a prefix of suffix.
        int compareSuffixPrefix(int start, int[] p) {
            int available = text.length - start;
            for (int j = 0; j < p.length; j++) {
                if (j >= available) return -1;
                int diff = Integer.compare(
                        text[start + j], p[j]);
                if (diff != 0) return diff;
            }
            return 0;
        }

        // 2 binary searches, then sort results by text position.
        int[] suffixArrayFind(String pattern) {
            int[] p = points(pattern);
            int n = sa.length;

            if (p.length == 0) return boundaries(n);
            if (p.length > n) return new int[0];

            int lo = 0, hi = n;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (compareSuffixPrefix(sa[mid], p) < 0) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            int first = lo;

            hi = n;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (compareSuffixPrefix(sa[mid], p) <= 0) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }

            int[] hits = Arrays.copyOfRange(sa, first, lo);
            Arrays.sort(hits);
            return hits;
        }

        // Convert 0-based code-point offsets to Java UTF-16.
        int[] toUtf16Offsets(int[] positions) {
            int[] offsets = new int[text.length + 1];
            for (int i = 0; i < text.length; i++) {
                offsets[i + 1] = offsets[i]
                        + Character.charCount(text[i]);
            }
            int[] out = new int[positions.length];
            for (int i = 0; i < positions.length; i++) {
                int p = positions[i];
                if (p < 0 || p > text.length) {
                    throw new IllegalArgumentException(
                            "Bad code point position");
                }
                out[i] = offsets[p];
            }
            return out;
        }
    }

    static List<String> allWords(
            String[] alphabet, int maxLength) {
        List<String> all = new ArrayList<>();
        List<String> layer = new ArrayList<>();
        all.add("");
        layer.add("");

        for (int length = 1;
                length <= maxLength;
                length++) {
            List<String> next = new ArrayList<>();
            for (String prefix : layer) {
                for (String symbol : alphabet) {
                    next.add(prefix + symbol);
                }
            }
            all.addAll(next);
            layer = next;
        }
        return all;
    }

    static final class Counter {
        int texts, queries;
    }
    record Stats(int texts, int queries) {}

    static void checkText(
            String text, List<String> patterns, Counter c) {
        TextIndex idx = new TextIndex(text);
        int[] expectedSA = naiveSuffixArray(idx.text);
        if (!Arrays.equals(idx.sa, expectedSA)) {
            throw new AssertionError(
                    "Bad suffix order: " + text);
        }
        c.texts++;

        for (String pattern : patterns) {
            int[] p = points(pattern);
            int[] truth = naiveMatches(idx.text, p);
            int[] byKmp = idx.kmpFind(pattern);
            int[] bySa = idx.suffixArrayFind(pattern);

            if (!Arrays.equals(truth, byKmp)
                    || !Arrays.equals(truth, bySa)) {
                throw new AssertionError(
                        "Mismatch text=" + text
                        + " pattern=" + pattern);
            }

            int[] utf16 = idx.toUtf16Offsets(bySa);
            for (int offset : utf16) {
                if (!text.startsWith(pattern, offset)) {
                    throw new AssertionError(
                            "Bad UTF-16 offset");
                }
            }
            c.queries++;
        }
    }

    static int randomState = 3902026;

    // Deterministic unsigned 32-bit LCG.
    static int randomInt(int bound) {
        randomState = randomState * 1664525
                + 1013904223;
        return (int) (Integer.toUnsignedLong(randomState)
                % bound);
    }

    static Stats verify() {
        Counter c = new Counter();

        // 255 texts (length 0..7) and 63 patterns (0..5).
        List<String> texts2 =
                allWords(new String[]{"a", "b"}, 7);
        List<String> pats2 =
                allWords(new String[]{"a", "b"}, 5);
        for (String text : texts2) {
            checkText(text, pats2, c);
        }

        // 364 texts (0..5) and 121 patterns (0..4).
        List<String> texts3 =
                allWords(new String[]{"a", "b", "c"}, 5);
        List<String> pats3 =
                allWords(new String[]{"a", "b", "c"}, 4);
        for (String text : texts3) {
            checkText(text, pats3, c);
        }

        // 1,200 deterministic Unicode pairs, code-point length 0..19 / 0..7.
        String[] symbols = {
            "a", "b", "🙂", "🍎", "ắ", "é", "#", "𝄞"
        };
        for (int test = 0; test < 1200; test++) {
            int n = randomInt(20);
            int m = randomInt(8);
            StringBuilder t = new StringBuilder();
            StringBuilder p = new StringBuilder();
            for (int i = 0; i < n; i++) {
                t.append(symbols[randomInt(symbols.length)]);
            }
            for (int i = 0; i < m; i++) {
                p.append(symbols[randomInt(symbols.length)]);
            }
            checkText(t.toString(),
                    List.of(p.toString()), c);
        }

        // 255 + 364 + 1200 = 1819 texts.
        // 255*63 + 364*121 + 1200 = 61309 queries.
        if (c.texts != 1819 || c.queries != 61309) {
            throw new AssertionError(
                    "Unexpected verification counts");
        }
        return new Stats(c.texts, c.queries);
    }

    public static void main(String[] args) {
        TextIndex banana = new TextIndex("banana");
        System.out.println("banana.sa="
                + Arrays.toString(banana.sa));
        System.out.println("banana.KMP(ana)="
                + Arrays.toString(
                    banana.kmpFind("ana")));
        System.out.println("banana.SA(ana)="
                + Arrays.toString(
                    banana.suffixArrayFind("ana")));

        TextIndex idx =
                new TextIndex("banana🍎banana");
        System.out.println(
                "text.codePoints=" + idx.text.length);
        System.out.println("text.utf16Length="
                + idx.original.length());

        int[] ana = idx.kmpFind("ana");
        System.out.println("KMP(ana)="
                + Arrays.toString(ana));
        System.out.println("SA(ana)="
                + Arrays.toString(
                    idx.suffixArrayFind("ana")));
        System.out.println("UTF16(ana)="
                + Arrays.toString(
                    idx.toUtf16Offsets(ana)));
        System.out.println("KMP(ban)="
                + Arrays.toString(idx.kmpFind("ban")));
        System.out.println("SA(ban)="
                + Arrays.toString(
                    idx.suffixArrayFind("ban")));
        System.out.println("KMP(empty)="
                + Arrays.toString(idx.kmpFind("")));
        System.out.println("SA(empty)="
                + Arrays.toString(
                    idx.suffixArrayFind("")));
        System.out.println("SA(missing)="
                + Arrays.toString(
                    idx.suffixArrayFind("zz")));

        System.out.println("recommend.few="
                + recommend(1_000_000, 2, 8,
                            false, false, true));
        System.out.println("recommend.many="
                + recommend(1_000_000, 5000, 8,
                            false, false, true));
        System.out.println("recommend.batch="
                + recommend(1_000_000, 5000, 8,
                            false, true, true));
        System.out.println("recommend.mutable="
                + recommend(1_000_000, 5000, 8,
                            true, false, true));
        System.out.println("recommend.lowMemory="
                + recommend(1_000_000, 5000, 8,
                            false, false, false));
        System.out.println("recommend.zero="
                + recommend(1_000_000, 0, 8,
                            false, false, true));

        Stats s = verify();
        System.out.println("verifiedTexts=" + s.texts());
        System.out.println("verifiedQueries=" + s.queries());
    }
}
~~~

Save to **`ChoosingTextIndexDemo.java`** and run with JDK 17 or newer:

~~~bash
javac ChoosingTextIndexDemo.java
java ChoosingTextIndexDemo
~~~

**Exact expected output:**

~~~text
banana.sa=[5, 3, 1, 0, 4, 2]
banana.KMP(ana)=[1, 3]
banana.SA(ana)=[1, 3]
text.codePoints=13
text.utf16Length=14
KMP(ana)=[1, 3, 8, 10]
SA(ana)=[1, 3, 8, 10]
UTF16(ana)=[1, 3, 9, 11]
KMP(ban)=[0, 7]
SA(ban)=[0, 7]
KMP(empty)=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
SA(empty)=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
SA(missing)=[]
recommend.few=KMP_PER_QUERY
recommend.many=SUFFIX_ARRAY
recommend.batch=AHO_CORASICK_BATCH
recommend.mutable=KMP_PER_QUERY
recommend.lowMemory=KMP_PER_QUERY
recommend.zero=NO_QUERIES
verifiedTexts=1819
verifiedQueries=61309
~~~

### Output Explanation

- `banana.sa=[5,3,1,0,4,2]` is the lexicographic starting-position order of `"banana"`'s suffixes.
- For `"ana"` in `"banana"`, both KMP and suffix array find `[1,3]`. In `"banana🍎banana"`, both return `[1,3,8,10]` in **code points**.
- `"banana🍎banana"` has **13 code points yet 14 UTF-16 `char`s**, because `🍎` is a non-BMP code point taking two `char`s. Positions of `"ana"` in UTF-16 are `[1,3,9,11]`.
- `"ban"` sits at `[0,7]` in code points; empty pattern returns all boundaries `0..13`; `"zz"` has no occurrences.
- `recommend.few` suggests KMP because too few queries arrive to amortize index build cost; `recommend.many` suggests suffix array for large q, static text, and sufficient RAM.
- `recommend.batch` suggests **Aho–Corasick** when patterns are known upfront. **There is no Aho–Corasick code in this program**; it is solely a workload recommendation branch.
- `recommend.mutable` prefers KMP when T changes; `recommend.lowMemory` avoids keeping an index; `recommend.zero` builds nothing when no queries arrive.
- `verifiedTexts` and `verifiedQueries` count executed verification checks, **not a timing benchmark**.

### Two Technical Details Worth Noting in Java

**1. KMP with overlapping matches.** After matching all m characters, the code sets `j=pi[j−1]` rather than resetting to 0. Hence on `T="aaaa"`, `P="aa"`, it returns `[0,1,2]`.

**2. Suffix array with oldRank snapshots.** In each doubling round, the comparator holds a fixed `oldRank` reference; `rank` updates only after sorting and rank compression finish. Out-of-bounds ranks are `−1`, ensuring shorter prefix suffixes come first.

Another detail: `suffixArrayFind` uses a comparator returning **0 when P is a prefix of the suffix**, without requiring the entire suffix to equal P. That ensures matching suffixes form one contiguous range, located via two binary searches.

## 12. Independent Verification Across 61,309 Queries

To catch comparison, boundary, overlap, and Unicode bugs, the code uses **independent oracles**:
- `naiveSuffixArray` sorts suffixes by directly comparing code points until a mismatch or suffix termination.
- `naiveMatches` tries every starting position and compares P character-by-character against T.
- `kmp` computes the prefix function and scans T without using the suffix array.
- `suffixArrayFind` runs two binary searches on the prefix-doubling SA.

For every text, the code asserts SA matches naive sorting **exactly**. For every pattern, **the entire position list** from KMP and SA must **match the oracle exactly**—positions, ascending order, and overlapping matches.

Test groups:

| Data group | Texts | Patterns per text | Queries |
| --- | ---: | ---: | ---: |
| Alphabet `{a,b}`, T length `0..7`, P length `0..5` | 255 | 63 | 16,065 |
| Alphabet `{a,b,c}`, T length `0..5`, P length `0..4` | 364 | 121 | 44,044 |
| Deterministic pseudo-random Unicode, `n=0..19`, `m=0..7` | 1,200 | 1 | 1,200 |
| **Total** | **1,819** | | **61,309** |

The Unicode group includes symbols `a, b, 🙂, 🍎, ắ, é, #, 𝄞`. A fixed-seed pseudo-random generator reproduces inputs deterministically. Each found code-point offset is converted to a **UTF-16 offset** and verified via `String.startsWith(pattern,offset)` to confirm compatibility with Java's `String` API.

Exhaustive cases cover:
- Empty text and empty pattern;
- Pattern longer than text;
- Repeated identical-character texts;
- Multiple matches, including overlaps;
- Absent patterns;
- Non-BMP Unicode and `#`;
- Short suffixes that are prefixes of longer suffixes.

**Finite testing does not replace algorithm proofs.** It catches implementation bugs, whereas general guarantees on arbitrary inputs come from KMP prefix-function correctness, the prefix-doubling invariant, and monotonicity of prefix-sharing suffix intervals.

## 13. Correctness: Why Both Search Methods Agree

### A. KMP Scans Accurately Without Dropping Overlaps

`pi[j−1]` is the longest proper prefix of the pattern that is also a suffix of the matched segment. On mismatch, KMP falls back to that border instead of retesting guaranteed matches. Thus it misses no valid match position while advancing/decreasing j an amortized O(n+m) times.

Upon reaching m matched characters, the match starts at `i−m+1`. Resetting `j=pi[m−1]` preserves the reusable matched suffix, ensuring overlapping occurrences are never skipped.

### B. Suffix Array Maintains Lexicographic Order

Initially `rank` distinguishes length-1 prefixes. Assuming `rank` accurately orders blocks up to length `len`, prefixes of length `2len` comprise two consecutive blocks, so comparing `(rank[i],rank[i+len])` compares length-`2len` prefixes lexicographically; out-of-bounds ranks take `−1` so shorter suffixes precede. Sorting pairs and compressing ranks preserves the invariant. Once all suffixes have distinct ranks (or `len` covers the string), SA is exact.

### C. Suffixes Containing P Lie Contiguously

In lexicographic order, all strings having prefix P lie in one interval: if A and B both start with P, any string X lexicographically between A and B must also start with P. Hence after sorting suffixes, those starting with P form **one contiguous segment**.

The program's comparator returns:
- negative if suffix is smaller than P at the first differing character, or ends before P finishes;
- 0 when P is a prefix of suffix;
- positive if suffix is greater than P at the first differing character.

These values partition SA into **negative, zero, positive** regions, so lower/upper bounds pinpoint the zero segment. SA entries in that segment are **all occurrences** of P, missing none and adding none.

### D. Empty Pattern

By problem convention, the empty pattern matches at every boundary of the n code points, covering `0..n`. Both KMP and SA handle it explicitly via `boundaries(n)`, staying completely consistent rather than inferring from an SA holding only n nonempty suffixes.

## 14. Common Index-Selection Pitfalls

| Conceptual / implementation mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing large n and building SA for `q=1` | Build can cost far more than scanning | Weigh n, q, m, k together |
| Large q while T mutates frequently | Every version may force a rebuild | Compute q **per version** |
| Knowing all patterns upfront yet scanning T q times | Wastes batch-matching opportunity | Consider Aho–Corasick |
| Using SAM and promising all positions in O(m) | Ignores location-extraction work | Separate membership / count / locate |
| Comparing only SA query time while ignoring build time | Misjudges total cost | Measure build + queries |
| Ignoring index memory | OOM or heavy GC | Estimate bytes/heap |
| Ignoring result count k | Unfair benchmark comparisons | Measure output cost |
| Calling every SA algorithm O(n log n) | False for comparator doubling | State O(n log²n) for this code |
| Using a token index as a substring index | Cannot find patterns inside tokens | Pick the right abstraction |
| Trusting rolling hash to be collision-free | False matches possible | Verify or accept probabilistic risk explicitly |
| Resetting `j=0` in KMP after a match | Drops overlapping matches | Set `j=pi[m−1]` |
| SA comparator comparing full suffixes per doubling round | Falls back to expensive comparisons | Compare two integer ranks |
| SA binary search checking full `suffix == pattern` | Misses suffixes having P as a prefix | Stop comparator when P ends |
| Using out-of-bounds rank 0 overlapping valid ranks | Misorders short suffixes | Use `−1` |
| Mixing code points with UTF-16 offsets | Wrong positions with emoji | Convert indices explicitly |
| Leaving empty pattern undefined | Divergent outputs across implementations | Lock down `n+1` boundary rule |
| Hardcoding `q=100` as universal threshold | Ignores runtime, structure, and data | Model + benchmark |
| Measuring only post-warmup latency, skipping cold start | Index stalls on first query | Measure build / cold start too |
| Ignoring normalization and case folding | Missing or spurious matches | Normalize consistently on both sides |

### Do Not Conflate Index Types

“String index” can refer to vastly different structures:
- Suffix array for static text;
- Automaton for substring sets;
- Trie/failure links for known pattern batches;
- Posting lists for tokens;
- BWT/rank for compressed indices;
- k-gram hashes for fixed-length slices;
- Specialized dynamic indices when updates occur.

Choosing the right **indexed object** and **query contract** matters more than memorizing structure names.

## 15. Self-Practice Exercises with Answers

**Exercise 1 — Small q.** T has `10⁶` characters and a single pattern has length 15. Start with KMP or comparator-based suffix array?

*Answer:* KMP in O(n+m) is the standard baseline. Building an O(n log²n) SA for one query rarely pays off unless the index serves additional tasks.

**Exercise 2 — Many independent queries.** T stays unchanged for days, 50,000 ad-hoc patterns arrive over time, and positions are needed. Which option makes sense?

*Answer:* Suffix array (or another persistent text index), amortizing build cost across many queries. Account for RAM and total output positions.

**Exercise 3 — Known batch of patterns.** You have 8,000 keywords and need to scan a long log in one pass. What should you consider?

*Answer:* Aho–Corasick built over the pattern set, scanning T once; building a suffix array on T is unnecessary.

**Exercise 4 — Streaming.** Text arrives continuously character by character, pattern P is fixed, and matches must be emitted immediately. Which algorithm fits well?

*Answer:* KMP maintains state j and processes streams in amortized O(1) per character after O(m) preprocessing.

**Exercise 5 — Existence only.** A static text receives millions of queries asking whether P is a substring, without needing positions. An alternative to SA?

*Answer:* A suffix automaton checks membership by following P's transitions in O(m) depending on transition lookup, once built.

**Exercise 6 — Mutating data.** T changes every 2 queries; why can't you take total monthly q to compute SA break-even?

*Answer:* Old indices become invalid for updated T. You must divide q per text version and include rebuild costs.

**Exercise 7 — Break-even threshold.** Build `B=1000` units, scan `S=100` units/query, indexed `R=10`. At how many queries does indexing pay off?

*Answer:* `q>1000/(100−10)=11.11…`; for integer q, starting from **12** queries.

**Exercise 8 — Never breaking even.** If `R≥S` in the same model and `B>0`, can indexing ever lower total cost?

*Answer:* Not under the simple `B+qR` vs `qS` model; you need a different approach, data representation, or requirements.

**Exercise 9 — Output size.** T is a million `'a'`s and `P="a"`. Why can't all positions be returned in `O(log n)` total time?

*Answer:* There are `k≈n` positions. Emitting k results alone requires `Ω(k)`.

**Exercise 10 — Result order.** SA locates a slice holding `[3,1]`. The API requires ascending positions. What do you do?

*Answer:* Sort the start positions to `[1,3]`, paying `O(k log k)`.

**Exercise 11 — Suffix automaton.** After building SAM and checking P exists in O(m), can you claim returning all positions also takes O(m)?

*Answer:* No. Locating positions requires extra structure/traversal plus output cost proportional to k.

**Exercise 12 — Rolling hash.** Do two slices with matching hashes definitely have equal contents?

*Answer:* No, collisions are possible; for exactness, verify contents or use a deterministic algorithm.

**Exercise 13 — Token vs. substring.** Does a word-based inverted index directly return positions of `"ana"` in `"banana"`?

*Answer:* Not by default; a token index differs from a character-level substring index.

**Exercise 14 — Z vs. KMP.** How long do both take to find a length-m pattern in length-n text T?

*Answer:* `O(n+m)`. KMP can use O(m) auxiliary space and stream; Z with concatenation typically holds O(n+m) space.

**Exercise 15 — Rank pairs.** Prefix doubling is at `len=4`; where does the second rank for suffix starting at i come from?

*Answer:* `rank[i+4]` if `i+4<n`; otherwise `−1` past the end.

**Exercise 16 — Counting only.** If only the **count** of match positions is needed, must SA sort the k positions?

*Answer:* No. The two SA bounds give the match count directly as `hi−lo`.

**Exercise 17 — Unicode.** `T="banana🍎banana"`, `P="ana"`. What are code-point positions vs. UTF-16 positions?

*Answer:* Code point `[1,3,8,10]`, UTF-16 `[1,3,9,11]`.

**Exercise 18 — Empty pattern.** For T of `n=4` code points, what positions does the program return for `P=""`?

*Answer:* `[0,1,2,3,4]`, the `n+1` boundaries.

**Exercise 19 — Throughput and latency.** Why can SA excel across 10,000 queries yet lag on the first query?

*Answer:* Upfront build pays a heavy cost before the first answer, which amortizes over many queries; measure cold-start latency and total throughput separately.

**Exercise 20 — Memory.** Is an O(n) suffix array automatically lighter than an O(n log n) alternative?

*Answer:* No. Big-O hides byte constants, boxing, object pointers, sparse/dense transitions, GC, and heap pressure.

**Exercise 21 — Dynamic text.** Text is append-only, needing membership queries for many substrings. Which structure can grow with the text?

*Answer:* A suffix automaton supports append updates in standard online construction; however, for middle insertions/deletions, do not assume updates stay cheap.

**Exercise 22 — Compressed index.** For a massive mostly-read text needing tight RAM and pattern counts, which index should you investigate?

*Answer:* FM-index/BWT with rank structures; remember to account for locate cost if positions are needed.

## 16. Final Checklist

1. **Restate the query contract:** exact substring, token, membership, count, locate, or fuzzy.
2. **Measure `n, q, m_i, k_i` accurately**, with q **per text version**.
3. **Determine pattern availability:** known upfront in a batch or arriving incrementally.
4. **Determine mutability:** static, append-only, middle edits, rebuild frequency.
5. **Estimate build + queries + output**, not solely post-build lookup.
6. **Compute break-even** and check whether indexing pays off for actual q.
7. **Estimate RAM bytes** for the concrete structure, not Big-O alone.
8. **Distinguish:** KMP/Z do not index text; Aho indexes patterns; SA/SAM index text.
9. **Never assume:** SAM returns positions automatically, rolling hash never collides, or token indices find arbitrary substrings.
10. **Preserve correctness:** test overlaps, empty strings, patterns longer than T, Unicode, and code-point vs. UTF-16 positions.
11. **Benchmark identical data and identical outputs**, covering build, cold start, warm queries, peak memory, and GC.
12. **Use a small oracle** to verify full position lists whenever switching structures.

## Key Takeaways

- **Few queries / mutating text:** KMP or Z is simple, linear in `n+m`, and avoids large text indices.
- **Many known patterns scanned together:** Aho–Corasick indexes the pattern set and scans T in one pass.
- **Many ad-hoc queries on static T:** suffix array is standard when memory fits; suffix automaton stands out for existence queries.
- **Massive text and tight RAM:** consider compressed indices like FM-index; for **token search**, consider an inverted index instead of a substring index.
- **Real total time** equals **preprocessing + query count × per-query cost + output emission cost + update cost**.
- **Break-even** varies by implementation and dataset; heuristics are only a starting point, and benchmarks settle the choice.
- The Java 17 program runs KMP and suffix array on the exact same patterns while demonstrating a workload heuristic. Independent cross-checking over **61,309 queries across 1,819 texts** verifies result equality, though it **does not measure speed** or prove the heuristic is always optimal.
