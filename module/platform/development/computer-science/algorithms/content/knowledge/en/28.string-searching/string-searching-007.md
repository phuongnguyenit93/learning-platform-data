# Boyer–Moore and Its Shift Rules

**Boyer–Moore** is a **substring-searching** algorithm: given a text `T` of length `n` and a pattern `P` of length `m`, find the positions in `T` where the contiguous segment starting there equals `P`. Unlike naive matching, the algorithm **compares the pattern from right to left**, and upon detecting a mismatch **shifts the pattern by more than one position** using precomputed information. Its two best-known components are the **bad-character rule** and the **good-suffix rule**.

This lesson belongs to **String Searching** in Computer Science Algorithms and focuses directly on **“Boyer–Moore and Its Shift Rules”**. It distinguishes shifts after a mismatch vs. after a full match, constructs the last-occurrence table, explains matched suffixes and **strong good-suffix** preprocessing, proves why no valid match is skipped, handles overlapping results, analyzes cost, and compares with KMP, Rabin–Karp, and Horspool. The Java 17+ implementation runs both rules, uses Java `String` UTF-16 indices, and cross-checks against a naive oracle over **129,921 exhaustive text/pattern pairs** plus **3,000 seeded random pairs**.

## 1. Problem Statement and Notation

Text `T` has `n` characters in the chosen unit; pattern `P` has `m` characters. We need all positions `s` satisfying:

~~~text
0 <= s <= n-m
T[s + j] == P[j] for all j = 0..m-1.
~~~

Assume **0-based** indexing. If there are no matches, return an empty list. If multiple occurrences exist, return **all positions**, including **overlapping** ones.

Example:

~~~text
T = "ABABA"
P = "ABA"
m = 3

Match positions:
s=0: T[0..3) = "ABA"
s=2: T[2..5) = "ABA"

Result: [0,2].
~~~

The program at the end uses **Java `String` lengths and indices**, i.e., UTF-16 code units, not user-perceived graphemes. Thus when a pattern contains a two-unit UTF-16 emoji, returned indices are **UTF-16 offsets**, consistent with `String.indexOf`.

## 2. Why Can Naive Matching Be Slow?

The naive algorithm tries every starting position `s` from `0` to `n−m`, comparing pattern characters with the corresponding text slice. On mismatch, it always shifts `s` by 1.

~~~text
for s = 0..n-m:
    check if T[s..s+m) equals P
    if true: record s
~~~

In the worst case, each alignment can compare nearly `m` characters before hitting a mismatch, yielding up to **O(nm)** comparisons.

A repetition-heavy example:

~~~text
T = "AAAAAAAAAAAAAB"
P = "AAAAAB"
~~~

At many positions, runs of `A` match before failing near the end. Without exploiting “what was just compared” or “how the pattern is structured,” we repeatedly re-compare identical slices.

Boyer–Moore does not automatically win on tiny texts, yet often excels when the pattern is moderately long, preprocessing tables can be reused, and mismatches allow **skipping many impossible starting positions**.

## 3. Alignment Window and Right-to-Left Comparison

Boyer–Moore aligns `P` beneath a length-`m` slice of `T` at position `s`, and then compares:

~~~text
P[m-1] with T[s+m-1],
P[m-2] with T[s+m-2],
...
P[0]   with T[s].
~~~

If all `m` characters match, we have an occurrence at `s`. If a mismatch occurs at pattern index `j`, we know:

~~~text
P[j] != T[s+j]

and the characters to the right matched:
P[j+1..m) == T[s+j+1..s+m).
~~~

The **mismatching text character** feeds the bad-character rule; the **matched pattern suffix** feeds the good-suffix rule. The two rules may suggest different shift distances. Our implementation takes the **larger** shift, clamped at least to 1, because each rule is designed never to skip a valid match.

## 4. Bad-Character Rule: Last Occurrence

Build **`last[c]`** as the **last (rightmost)** index where character `c` appears in `P`, or `−1` if `c` does not occur in `P`.

~~~text
P = "EXAMPLE"
index: 0 1 2 3 4 5 6
char : E X A M P L E

last['E'] = 6
last['X'] = 1
last['A'] = 2
last['M'] = 3
last['P'] = 4
last['L'] = 5
last['Z'] = -1
~~~

When aligned at `s` and mismatching `P[j]` against text character `c=T[s+j]`, the candidate shift is:

~~~text
badShift = j - last[c]
badShift = max(1, badShift).
~~~

Idea: if `c` can appear in a later match and has an occurrence to the left of the mismatch, align `c` with a suitable occurrence in the pattern. If `c` **does not appear in the pattern**, shift far enough so `c` no longer sits under the mismatching pattern region.

This implementation uses the **rightmost occurrence in the entire pattern**, rather than searching only prefix `P[0..j)`. If `last[c]>j`, the difference can be negative, so we clamp below at `1`. That is weaker than a `j`-dependent last-occurrence table, yet still **safe** and very simple to preprocess.

## 5. Bad-Character: Example Jumping Three Positions

Consider:

~~~text
T = "ZZZABC"
P = "ABC"

s=0:
text:    Z Z Z A B C
pattern: A B C
             ^ immediate mismatch at j=2
~~~

At `j=2`, `P[2]='C'` differs from `T[2]='Z'`. `Z` does not occur in `P`, so `last['Z']=−1`.

~~~text
badShift = j - last['Z']
         = 2 - (-1)
         = 3.
~~~

Hence we shift from **`s=0` to `s=3`**, skipping `s=1` and `s=2`. At `s=3`, `P` matches `"ABC"` completely.

~~~text
Found positions: [3].
Alignments actually checked: 2.
~~~

This illustrates Boyer–Moore's main benefit: **windows proven impossible are never inspected**. Conversely, if the text consists of characters appearing frequently near the end of the pattern, bad-character may only suggest shifting by 1.

## 6. Building Last Occurrence in Java

One left-to-right pass over `P` records the rightmost index:

~~~text
last = map from character -> index.

for i = 0..m-1:
    last[P[i]] = i.
~~~

Each assignment overwrites earlier positions, so after the loop `last[c]` holds the largest index where `P[index]=c`.

The Java version uses **`HashMap<Character,Integer>`** so we do not allocate a table for all 65,536 UTF-16 units when the pattern has only a few characters. For any character `c` absent from the pattern:

~~~text
last.getOrDefault(c,-1) = -1.
~~~

Under standard HashMap assumptions, preprocessing takes expected **O(m)** time and space. For a small known alphabet, an array `last[Σ]` initialized to `−1` costs **O(m+Σ)** time and O(Σ) space.

## 7. Good-Suffix Rule: Exploiting the Matched Portion

Suppose right-to-left comparison matched a non-empty suffix:

~~~text
P[j+1..m) equals T[s+j+1..s+m),
but P[j] differs from T[s+j].
~~~

Call `S=P[j+1..m)` the **good suffix**. We do not want to shift the pattern to any position where `S` cannot align with the text segment just verified to be `S`. Two cases apply:

1. Another **occurrence of `S` exists farther left in `P`**. Shift to align that occurrence with the matched text slice. In the **strong good-suffix** variant, also check the character preceding that occurrence so we do not pick an alignment where the already-known mismatching character is bound to fail again.
2. If no suitable copy of full `S` exists, align the **longest suffix of `S`** that is also a **prefix of `P`** with the end of the matched text slice; the rest of `S` falls past the left of the new pattern window.

Thus the good-suffix rule leverages **self-repetition inside the pattern**, rather than only the mismatching text character. It remains helpful even when the mismatching character occurs everywhere in `P`.

## 8. What Are Borders, Prefixes, and Suffixes?

A **prefix** of a string starts at index `0`; a **suffix** ends at index `m−1`. A **border** is a string that is both a prefix and a suffix; a **proper border** cannot equal the entire string.

Example:

~~~text
P = "ABAB"

Proper borders:
"A..."?  "A" is not a suffix of "ABAB".
"AB" is both a prefix and a suffix.

Longest proper border = "AB", length 2.
~~~

Right after finding a full match of `P="ABAB"`, we can shift the pattern by **`m−2=2`** positions so the old match's suffix `"AB"` aligns with the next alignment's prefix `"AB"`. This preserves overlapping occurrences:

~~~text
T = "ABABAB"
P = "ABAB"

Matches at s=0 and s=2.
~~~

Always shifting by `m=4` after a full match would **miss** the occurrence at `s=2`. Conversely, if a pattern has no non-empty proper border, shifting by `m` after a full match is safe because no overlapping match is possible.

## 9. Strong Good-Suffix Rule

On a mismatch at `j`, `S=P[j+1..m)` matched. If a copy of `S` occurs before index `j+1` in the pattern, a candidate shift can align that `S` with the matched text.

However, if the **character immediately preceding that copy of `S` equals `P[j]`**, the new alignment would compare that same pattern character against the text character already known to differ from `P[j]`. That alignment is guaranteed to fail immediately and can be **skipped**.

That is the intuition separating the **strong** rule from the “weak” good-suffix rule: the strong rule avoids doomed shifts by checking the character preceding the suffix copy.

If no valid copy exists, the safe choice aligns **a suffix of `S` with a prefix of `P`**. All shift distances can be precomputed into **`shift[0..m]`** for O(1) lookup during search:

~~~text
Mismatch at index j:
    goodShift = shift[j+1].

Full pattern match:
    fullMatchShift = shift[0].
~~~

Index **`j+1`** is critical: the matched suffix begins at `j+1`, not `j`. Accessing `shift[j]` instead of `shift[j+1]` is an off-by-one bug that can easily skip valid occurrences.

## 10. Good-Suffix Preprocessing via Border Positions

The Java implementation uses a standard **strong good-suffix preprocessing** technique with two arrays:

~~~text
border[i] : starting index of the next suitable border
            for the suffix starting at i, or sentinel m+1.

shift[i]  : safe shift distance computed when the
            matched suffix starts at i.
~~~

**Phase 1:** moving right to left, build border links; whenever a border cannot extend because characters differ, record the strong good-suffix shift in `shift[j]` if unset.

~~~text
i = m; j = m+1
border[m] = m+1

while i > 0:
    while j <= m && P[i-1] != P[j-1]:
        if shift[j] == 0:
            shift[j] = j-i
        j = border[j]
    i--
    j--
    border[i] = j
~~~

**Phase 2:** fill any remaining `0` entries in `shift` using the appropriate **proper border**, aligning a suffix of the verified text with a prefix of `P`.

~~~text
j = border[0]

for k = 0..m:
    if shift[k] == 0:
        shift[k] = j
    if k == j:
        j = border[j]
~~~

Phase 1 handles cases where another copy of the good suffix lies to the left; Phase 2 fills remaining entries and the full-match shift. For `m>0`, every `shift[k]` ends up strictly **positive**, never zero. Both phases follow border chains to avoid re-comparing suffixes from scratch; preprocessing runs in **O(m)** by standard amortized analysis.

## 11. Combining Both Shift Rules

On a mismatch at `j` after matching `P[j+1..m)`, compute:

~~~text
badShift  = j - last[T[s+j]].
goodShift = shift[j+1].

nextShift = max(1, badShift, goodShift).

s = s + nextShift.
~~~

If `T[s+j]` does not occur in the pattern, `last=-1`. If the entire `P` matched, there is **no mismatch `j`** and the full-match branch applies:

~~~text
Record position s.
s = s + shift[0].
~~~

Subtle point: **both `badShift` and `goodShift` are safe shifts under their own conditions**; whenever a rule proves no full match can exist prior to its shift distance, picking the larger shift skips no valid match. The Java code clamps with `max(1, ...)` to prevent infinite loops when `badShift≤0`.

Never add `badShift` and `goodShift`. Their sum **is not proven safe** and can jump right over a true occurrence. Also do not replace the full-match shift with `m` by default, since self-overlapping patterns like `"ABA"` require a shorter shift.

## 12. Behavior Across Examples

| Text `T` | Pattern `P` | Match Positions | Notable Reason |
| --- | --- | --- | --- |
| HERE IS A SIMPLE EXAMPLE | EXAMPLE | [17] | Classic string-search example |
| ABABA | ABA | [0,2] | Two overlapping occurrences |
| AAAAAA | AAA | [0,1,2,3] | Long border, shifts by 1 after full match |
| ZZZABC | ABC | [3] | Bad-character yields jump of 3 |
| BANANANA | ANA | [1,3,5] | Multiple overlapping matches |
| Empty string | A | [] | Pattern longer than text |
| ab | Empty string | [0,1,2] | Convention: every boundary is a match |

Positions are **0-based UTF-16 offsets**. The program prints several examples directly and checks the rest against a naive oracle.

**Note on single-character repeated patterns:** `"AAA"` has proper border `"AA"`, so `shift[0]=1`. Shifting by 3 after each match would miss `s=1,2,3`.

## 13. Intuitive Proof of the Bad-Character Shift

Suppose at alignment `s`, text character `c=T[s+j]` differs from `P[j]`. For a complete match at a shifted alignment `s+d` (`d>0`), if text position `s+j` still falls inside the new pattern window (i.e., `d≤j`), character `c` must align with `P[j−d]`.

Thus if `P` has no `c` anywhere to the **left of `j`** close enough, smaller shifts `d` cannot yield a full match. Setting `d≥j−last[c]` is safe with the full-pattern last-occurrence table; if `last[c]>j`, the expression is non-positive and we simply shift by `1`.

For example, when `last[c]=−1`: for all `1≤d≤j`, character `c` still sits under some character of `P`, yet `P` contains no `c` anywhere; no match is possible. Hence we can safely shift by `j+1`.

The proof does not rely on “bad character means jump far” as a magic trick, but on **ruling out every alignment incompatible with the known character**. Taking a larger shift from the other rule skips no match either because it only jumps past alignments already ruled out.

## 14. Intuitive Proof of the Strong Good-Suffix Shift

Suppose `P[j+1..m)` matched the text slice on the right, and a mismatch occurred at `j`. Any alignment shifting by less than the good-suffix distance that hopes to match completely must **align part of the known suffix** with positions inside `P`.

If all of `S` stays inside the window, the aligned portion of `P` must be another occurrence of `S` to the left. Under the **strong rule**, any copy preceded by a character equal to `P[j]` is also ruled out because the text character at the mismatch differs from `P[j]`. If no valid full copy remains, only a **suffix of `S`** can serve as a prefix of `P` in the new alignment. The border chain locates the longest such suffix/prefix pair.

Therefore every alignment smaller than `goodShift` contradicts **either the matched suffix or the mismatching character**. No true match is missed. After a full match, the same reasoning uses the **longest proper border** to preserve overlapping matches.

Note this is a structural explanation of the rule; **exactness of the `shift` table** rests on the invariants of border and strong-shift preprocessing and is verified independently in the test suite. Never swap shift formulas between different good-suffix variants without re-verifying all invariants.

## 15. Why Combine Both Bad-Character and Good-Suffix?

The two rules exploit **two different pieces of evidence**:

- Bad-character uses **where mismatching text character `c`** appears in the pattern.
- Good-suffix uses **the matched suffix at the end of the pattern** and the pattern's borders/occurrences.

Sometimes `c` is completely absent from `P`, giving a large `badShift`; sometimes `c` appears everywhere so `badShift` is tiny while `goodShift` is large from suffix structure. Conversely, `goodShift` can be 1 while bad-character skips a large chunk.

Taking the `max` of both shifts exploits whichever evidence is stronger at each mismatch. **There is no guarantee every step shifts by more than 1**: on self-repeating patterns or texts dominated by frequent characters, shifts of 1 can occur repeatedly.

Distinguish **total character comparisons**, **window alignment count**, and **preprocessing cost**. Boyer–Moore may visit very few alignments yet still compare many characters right-to-left at each alignment.

## 16. Complexity: What Is Actually Guaranteed?

Let `n` = text length, `m` = pattern length, `k` = number of returned occurrences.

**Preprocessing:**

~~~text
last occurrence with HashMap:
  expected O(m) time, O(m) space.

Strong good-suffix preprocessing:
  O(m) time, O(m) space.
~~~

**Searching:** each step advances `start` by at least 1, so there are at most `n−m+1` alignments when `1≤m≤n`. Each alignment can inspect up to `m` characters, giving a **straightforward proven upper bound of O(nm)** for this basic implementation, plus O(k) to store `k` positions. On favorable inputs where mismatches occur immediately at the right end and shifts are nearly `m`, alignment counts are small, often yielding **sublinear** character inspections relative to `n`.

Total matcher space (excluding input text) is O(m) for the bad-character map, `border`, and `shift` tables, plus O(k) for results. Both `alignments` and `comparisons` counters use `long`.

Tighter bounds exist for complete Boyer–Moore variants, including handling periodic patterns via the **Galil rule** to avoid re-comparing known slices. Because the Java code here **does not** implement the Galil rule, we state the **safe O(nm) upper bound** instead of claiming unconditionally that every Boyer–Moore implementation runs in O(n+m) on all inputs.

## 17. Boyer–Moore vs. KMP, Horspool, and Rabin–Karp

| Algorithm | Main Idea | Strengths / Caveats |
| --- | --- | --- |
| Naive | Try every `s`, compare pattern directly | Easy to code, no preprocessing, O(nm) worst-case |
| KMP | Prefix-function/failure links retain progress | O(n+m) worst-case, scans text one character forward |
| Full Boyer–Moore | Right-to-left scan, bad-character & good-suffix | Often skips many alignments; heavier preprocessing/code |
| Boyer–Moore–Horspool | Shifts primarily from window's last text char | Simpler, practically popular; not the strong good-suffix table |
| Rabin–Karp | Hash windows and verify on equality | Useful for multiple patterns/windows; must handle collisions |
| Aho–Corasick | Trie automaton with failure links | Suited for simultaneous multi-pattern search |

KMP has a simpler linear-time guarantee to prove, whereas Boyer–Moore often shines with longer patterns and diverse alphabets. For a **single lookup** in Java, `String.indexOf` is heavily optimized by the JDK and worth using unless Boyer–Moore itself or custom instrumentation is required.

Do not confuse **Horspool** with “Boyer–Moore minus good-suffix” while keeping all formulas unchanged; Horspool has its own **specific** shift rule and inspected text position.

## 18. Edge Cases to Decide Upfront

**Empty pattern:** formally, an empty pattern occurs at every **boundary** from `0` to `n`; our Java implementation returns `[0,1,...,n]`. Since `n+1` results can be large on huge texts, a production API may opt to return only a count or stream matches.

**Empty text, non-empty pattern:** no valid window `s`, return `[]`. A pattern longer than the text also returns `[]` without reading text characters.

**Accented or cased patterns:** matching compares **exact UTF-16 code units**; `'A'` differs from `'a'`, `'é'` differs from `'e'`, and decomposed Unicode differs from precomposed forms even when visually identical. If business logic requires case-insensitivity or Unicode normalization, normalize **both text and pattern** and remember normalization can shift offsets relative to the original string.

**Emoji and surrogate pairs:** Java `String.length` counts UTF-16 units; an emoji like `😊` typically takes two `char`s. In `"A😊B😊"`, the two occurrences of `"😊"` have UTF-16 offsets **[1,4]**. If code-point or grapheme-cluster counts are required, change the character/indexing model rather than interpreting `char` offsets as code-point offsets.

**Overlaps:** `"ABABA"`/`"ABA"` returns `[0,2]`, not just `[0]`. **All-identical-character patterns:** `"AAAAAA"`/`"AAA"` returns `[0,1,2,3]`. These two cases catch common full-match shift bugs.

## 19. Standalone Java 17+ Implementation

Program **`BoyerMooreShifts.java`** includes:

- Constructor taking a non-null `String` pattern, building the **last occurrence** map and **`border`/`shift`** tables for strong good-suffix.
- **`preprocessStrongGoodSuffix`** with two phases building borders and filling remaining shifts.
- **`search(text)`**: scans alignment windows; compares from the pattern end, takes `max(1,badShift,goodShift)` on mismatch, and uses `shift[0]` after a full match.
- **`SearchResult`**: position list plus **`alignments` / `comparisons`** counters recorded during search to distinguish window count from comparison count.
- **`naive`**: completely independent oracle testing every position with `String.regionMatches` instead of shift tables.
- **`verify`**: exhaustive binary text/pattern pairs, seeded random tests, Unicode, overlaps, empty inputs, and `null` rejections.
- **`start` overflow guard:** before adding a shift distance to `start`, compares against remaining window distance; breaks if the jump exceeds `maxStart`. This prevents `int` overflow on shift addition.

**Contract:** case-sensitive, exact UTF-16 code-unit matching; 0-based positions; all overlapping occurrences returned; `null` rejected with `IllegalArgumentException`. Returned position lists are immutable via `List.copyOf`. Both constructor and `search` accept empty patterns, returning all boundaries `0..n` per the convention.

The code does **not** use regex, Aho–Corasick, or delegate to `String.indexOf`; both Boyer–Moore rules are implemented directly.

~~~java
import java.util.*;

public final class BoyerMooreShifts {
    public record SearchResult(List<Integer> positions,
                               long alignments, long comparisons) {
        public SearchResult {
            positions = List.copyOf(positions);
        }
    }

    private final String pattern;
    private final int m;
    private final Map<Character, Integer> last = new HashMap<>();
    private final int[] shift;
    private final int[] border;

    public BoyerMooreShifts(String pattern) {
        if (pattern == null) {
            throw new IllegalArgumentException("null pattern");
        }
        this.pattern = pattern;
        this.m = pattern.length();
        this.shift = new int[m + 1];
        this.border = new int[m + 1];
        for (int i = 0; i < m; i++) {
            last.put(pattern.charAt(i), i);
        }
        if (m == 0) {
            shift[0] = 1;
        } else {
            preprocessStrongGoodSuffix();
        }
    }

    private void preprocessStrongGoodSuffix() {
        int i = m;
        int j = m + 1;
        border[i] = j;
        while (i > 0) {
            while (j <= m &&
                    pattern.charAt(i - 1) != pattern.charAt(j - 1)) {
                if (shift[j] == 0) {
                    shift[j] = j - i;
                }
                j = border[j];
            }
            i--;
            j--;
            border[i] = j;
        }
        j = border[0];
        for (int k = 0; k <= m; k++) {
            if (shift[k] == 0) {
                shift[k] = j;
            }
            if (k == j) {
                j = border[j];
            }
        }
        for (int k = 0; k <= m; k++) {
            if (shift[k] <= 0) {
                throw new AssertionError("nonpositive good-suffix shift");
            }
        }
    }

    public SearchResult search(String text) {
        if (text == null) {
            throw new IllegalArgumentException("null text");
        }
        int n = text.length();
        List<Integer> positions = new ArrayList<>();
        if (m == 0) {
            for (int i = 0; i <= n; i++) {
                positions.add(i);
            }
            return new SearchResult(positions, (long) n + 1, 0);
        }
        int start = 0;
        int maxStart = n - m;
        long alignments = 0, comparisons = 0;
        while (start <= maxStart) {
            alignments++;
            int j = m - 1;
            while (j >= 0) {
                comparisons++;
                if (pattern.charAt(j) != text.charAt(start + j)) {
                    break;
                }
                j--;
            }
            int distance;
            if (j < 0) {
                positions.add(start);
                distance = shift[0];
            } else {
                char bad = text.charAt(start + j);
                int badCharacter = j - last.getOrDefault(bad, -1);
                int goodSuffix = shift[j + 1];
                distance = Math.max(1, Math.max(badCharacter, goodSuffix));
            }
            if (distance > maxStart - start) {
                break;
            }
            start += distance;
        }
        return new SearchResult(positions, alignments, comparisons);
    }

    private static List<Integer> naive(String text, String pattern) {
        List<Integer> result = new ArrayList<>();
        int m = pattern.length();
        for (int start = 0; start + m <= text.length(); start++) {
            if (text.regionMatches(start, pattern, 0, m)) {
                result.add(start);
            }
        }
        return result;
    }

    private static void check(String text, String pattern) {
        BoyerMooreShifts matcher = new BoyerMooreShifts(pattern);
        SearchResult actual = matcher.search(text);
        List<Integer> expected = naive(text, pattern);
        if (!actual.positions().equals(expected)) {
            throw new AssertionError("mismatch text=" + text +
                    " pattern=" + pattern +
                    " actual=" + actual.positions() +
                    " expected=" + expected);
        }
        for (int start : expected) {
            if (!text.startsWith(pattern, start)) {
                throw new AssertionError("invalid occurrence");
            }
        }
        if (actual.alignments() < 0 || actual.comparisons() < 0) {
            throw new AssertionError("invalid counters");
        }
    }

    private static String binaryWord(int mask, int length) {
        char[] chars = new char[length];
        for (int i = 0; i < length; i++) {
            chars[i] = ((mask >>> i) & 1) == 0 ? 'A' : 'B';
        }
        return new String(chars);
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid argument accepted");
    }

    private static void verify() {
        int exhaustive = 0;
        for (int n = 0; n <= 9; n++) {
            for (int t = 0; t < (1 << n); t++) {
                String text = binaryWord(t, n);
                for (int m = 0; m <= 6; m++) {
                    for (int p = 0; p < (1 << m); p++) {
                        check(text, binaryWord(p, m));
                        exhaustive++;
                    }
                }
            }
        }

        Random random = new Random(3722026L);
        char[] alphabet = {'a', 'b', 'Z', 'é', '0'};
        int seeded = 0;
        for (int trial = 0; trial < 3000; trial++) {
            int n = random.nextInt(61);
            int m = random.nextInt(19);
            StringBuilder t = new StringBuilder(n);
            StringBuilder p = new StringBuilder(m);
            for (int i = 0; i < n; i++) {
                t.append(alphabet[random.nextInt(alphabet.length)]);
            }
            for (int i = 0; i < m; i++) {
                p.append(alphabet[random.nextInt(alphabet.length)]);
            }
            check(t.toString(), p.toString());
            seeded++;
        }

        check("A\uD83D\uDE0AB\uD83D\uDE0A", "\uD83D\uDE0A");
        check("café café", "fé");
        check("aAaAA", "AA");
        check("BANANANA", "ANA");
        check("AAAAAA", "AAA");
        check("ABABABAB", "ABAB");
        check("", "");
        check("", "A");
        check("A", "");
        check("ab", "abcdef");
        check("ZZZABC", "ABC");

        expectInvalid(() -> new BoyerMooreShifts(null));
        expectInvalid(() -> new BoyerMooreShifts("A").search(null));

        System.out.println("Exhaustive binary text/pattern pairs: " +
                exhaustive + " PASS");
        System.out.println("Seeded UTF-16 text/pattern pairs: " +
                seeded + " PASS");
        System.out.println("Overlaps, Unicode, empty and invalid cases: PASS");
    }

    public static void main(String[] args) {
        System.out.println("EXAMPLE: " +
                new BoyerMooreShifts("EXAMPLE")
                        .search("HERE IS A SIMPLE EXAMPLE").positions());
        System.out.println("ABA overlaps: " +
                new BoyerMooreShifts("ABA").search("ABABA").positions());
        System.out.println("AAA repeats: " +
                new BoyerMooreShifts("AAA").search("AAAAAA").positions());
        SearchResult jump =
                new BoyerMooreShifts("ABC").search("ZZZABC");
        System.out.println("Bad-character jump: " + jump.positions() +
                ", alignments=" + jump.alignments());
        System.out.println("Emoji UTF-16 offsets: " +
                new BoyerMooreShifts("\uD83D\uDE0A")
                        .search("A\uD83D\uDE0AB\uD83D\uDE0A")
                        .positions());
        System.out.println("Empty pattern in ab: " +
                new BoyerMooreShifts("").search("ab").positions());
        verify();
    }
}
~~~

Save the code above as **`BoyerMooreShifts.java`**, then run with Java 17 or newer:

~~~bash
javac BoyerMooreShifts.java
java BoyerMooreShifts
~~~

**Exact stdout observed when the program succeeds:**

~~~text
EXAMPLE: [17]
ABA overlaps: [0, 2]
AAA repeats: [0, 1, 2, 3]
Bad-character jump: [3], alignments=2
Emoji UTF-16 offsets: [1, 4]
Empty pattern in ab: [0, 1, 2]
Exhaustive binary text/pattern pairs: 129921 PASS
Seeded UTF-16 text/pattern pairs: 3000 PASS
Overlaps, Unicode, empty and invalid cases: PASS
~~~

The `"Bad-character jump"` line shows only **two alignments** at `s=0` and `s=3` for `T="ZZZABC"` and `P="ABC"`. The `PASS` lines print after all comparisons against the naive oracle finish.

## 20. Exhaustive Testing of 129,921 Text/Pattern Pairs

Generate every binary string over `'A'` and `'B'`, with:

~~~text
Text length n = 0..9:
  text count = 2^0 + ... + 2^9
             = 2^10 - 1
             = 1023.

Pattern length m = 0..6:
  pattern count = 2^0 + ... + 2^6
                = 2^7 - 1
                = 127.

Test pairs = 1023 * 127 = 129921.
~~~

Every pair is executed by both:

1. **`BoyerMooreShifts`** using both the `last` table and strong good-suffix.
2. **Naive oracle** scanning every position and checking exactness via `String.regionMatches`.

Both result lists must **match completely**, including count, order, and overlapping positions. Because empty patterns and empty texts are included, exhaustive testing covers most edge cases of the UTF-16 index model. Highly repetitive strings like `"AAAAAA"` are included as well.

Small exhaustive tests **are not a mathematical proof** for arbitrarily long patterns, yet serve as strong QA because they catch over-shifting, broken borders, or missing overlaps after full matches that isolated examples miss.

## 21. Testing 3,000 Random Pairs and Unicode Cases

The program uses **`Random(3722026L)`** to generate 3,000 pairs:

~~~text
random text length 0..60;
random pattern length 0..18;
alphabet = {'a','b','Z','é','0'}.
~~~

This generator tests:

- Long and short texts, including texts shorter than patterns.
- Uppercase, lowercase, and accented characters.
- Repeated characters and randomly occurring borders.
- Patterns absent from the text or appearing multiple times.
- Overlaps and bad characters both inside and outside the pattern.

Additional explicit edge cases test: emoji with UTF-16 surrogate pairs, `"café café"`, case-sensitive patterns, `"BANANANA"`/`"ANA"`, `"AAAAAA"`/`"AAA"`, `"ABABABAB"`/`"ABAB"`, empty text, empty pattern, pattern longer than text, and `null` arguments.

Every test compares Boyer–Moore's position list with the **naive oracle**, and also checks `String.startsWith` on oracle positions to confirm each position truly yields an occurrence. `alignments`/`comparisons` counters must be non-negative.

## 22. Full Algorithm Correctness Proof

Invariant at the start of each loop iteration: **every start position smaller than `start` has been checked or safely eliminated by a valid shift rule**; all matches at those positions have been recorded.

- If all `m` characters match, `T[start..start+m)` equals `P`, so `start` is recorded. `shift[0]` based on the proper border prevents missing overlapping occurrences.
- On mismatch at `j`, both bad-character and strong good-suffix rely on known evidence (mismatching character and matched suffix) to rule out intermediate positions that cannot form a full match. Picking the larger safe shift clamped at `1` preserves the invariant.
- Each iteration increases `start` by at least `1`, so termination is guaranteed in finitely many alignments (for `m>0`, at most `n−m+1` alignments).
- Once `start` exceeds `n−m`, no valid unexamined start positions remain; recorded positions are exact occurrences of `P` in `T`.

The `m=0` case is handled separately per the all-boundaries `0..n` convention, so `P[m−1]` is never accessed when `m=0`. The `m>n` case skips the loop and returns `[]`.

**The trickiest part to prove carefully** when writing a custom variant is the safety of the good-suffix table. Changing preprocessing formulas requires re-verifying the border invariants and skipped shifts; never assume “picking the max shift” holds for **arbitrary unverified shift tables**.

## 23. Common Mistakes When Writing Boyer–Moore

1. **Comparing left to right** while applying shift formulas meant for right-to-left comparison, invalidating the proof.
2. **Storing the first occurrence in `last[c]`** instead of the last occurrence.
3. **Initializing missing characters to `last[c]=0`**, making bad-character shifts smaller and confusing them with index 0.
4. **Computing `badShift` from text index `s+j`** rather than pattern index `j`.
5. **Forgetting to clamp below at `1`** when `last[c]>j`, yielding non-positive shifts and infinite loops.
6. **Setting `goodShift=shift[j]`** instead of `shift[j+1]` on mismatch.
7. **Adding `badShift` and `goodShift`** instead of taking the `max` of two individually safe shifts.
8. **Failing to distinguish the matched suffix from the uncompared prefix**, invalidating the good-suffix table.
9. **Ignoring the character preceding a suffix copy in the strong rule**, producing a weaker or broken shift table.
10. **Failing to fill remaining `shift=0` entries** in the second border phase.
11. **Always shifting by `m` after a full match**, missing overlapping occurrences.
12. **Always shifting by `1` after a full match**, producing correct results while wasting border info and reducing efficiency.
13. **Not handling empty patterns**, causing `charAt(-1)` or infinite loops.
14. **Not handling patterns longer than the text**, causing index-out-of-bounds errors.
15. **Assuming one `char` is one Unicode code point**, misinterpreting emoji offsets.
16. **Mishandling case sensitivity and Unicode normalization**, breaking product requirements.
17. **Assuming `HashMap` `last` lookup is strict worst-case O(1)**, ignoring expected/amortized assumptions.
18. **Claiming all Boyer–Moore variants are always O(n+m)** without specifying the exact variant, auxiliary rules, and conditions.
19. **Testing only non-repeating patterns**, missing border/overlap bugs.
20. **Testing only single-match examples**, omitting multi-match and zero-match cases.
21. **Delegating to `String.indexOf` and claiming it is Boyer–Moore**, without implementing any shift rules.
22. **Failing to cross-check against an independent oracle**, allowing shift-table bugs to drop results silently.
23. **Rebuilding pattern tables for every text** instead of reusing the preprocessed matcher across texts.
24. **Conflating match positions with alignment counts**, misreading performance gains from printed output.

## 24. Practice and Extension Exercises

**Exercise 1 — Last occurrence:** for pattern `"EXAMPLE"`, build the `last` table for all characters in the pattern plus `'Z'` absent from it. Determine `badShift` on mismatch at `j=5` for `'X'` and for `'Z'`.

**Exercise 2 — Bad-character jump:** trace `"ZZZABC"`/`"ABC"` by hand: record each alignment, mismatch `j`, and shift distance. Why can positions 1 and 2 never match?

**Exercise 3 — Overlaps:** for `"ABABA"`/`"ABA"`, explain the pattern's longest proper border and why `fullMatchShift=2`. For `"AAAAAA"`/`"AAA"`, explain why `fullMatchShift=1`.

**Exercise 4 — Good suffix:** try a pattern with repeating suffixes such as `"ABAB"`. List its proper borders; explain both the full-match case and a mismatch occurring after matching a suffix.

**Exercise 5 — Strong vs. weak:** construct a pattern where suffix `S` has multiple occurrences to the left, yet one occurrence is preceded by a character equal to mismatching `P[j]`. Why can the strong rule skip that alignment?

**Exercise 6 — Independent implementation:** replace `HashMap<Character,Integer>` with `int[65536]` filled with `−1`. Compare initialization time and memory; test string pairs with Vietnamese diacritics.

**Exercise 7 — Oracle:** generate all texts `n≤9` and patterns `m≤6` over `{A,B}`; cross-check Boyer–Moore matches against brute force. Compute the exact number of test pairs.

**Exercise 8 — First match only:** modify `search` to return the first position instead of a list; compare with Java's `String.indexOf`. Explain why an API returning “all matches” can require O(k) space.

**Exercise 9 — Unicode:** search for emoji `"😊"` in `"A😊B😊"`, state the UTF-16 offsets `[1,4]` and how to convert to code-point indices if required; test combining Unicode marks.

**Exercise 10 — Performance comparison:** measure alignments and comparisons on random text with a large alphabet vs. text with many `A`s. Compare against naive and KMP across multiple `n,m`/seeds rather than concluding from one input.

**Exercise 11 — Horspool:** implement Boyer–Moore–Horspool separately with its own shift table and explain how it differs from strong good-suffix. Do not reuse `shift[j+1]` from this program unchanged inside Horspool.

**Exercise 12 — Galil:** study the idea of remembering previously verified text slices on periodic patterns. Explain how re-comparing already-verified characters can be avoided across consecutive shifts.

**Conclusion:** Boyer–Moore searches for patterns by comparing **right to left**, using **bad-character** to exploit the mismatching text character and **good-suffix** to exploit the matched pattern suffix. Both safe shifts combine via **`max`**, while after a full match **`shift[0]`** must be used instead of jumping `m` to preserve overlaps. Correctness rests on proving no occurrence can exist at eliminated positions; performance depends on pattern and text structure. In Java implementations, maintain consistent **UTF-16 offsets**, handle empty strings, and test thoroughly across patterns with borders, overlaps, repeated characters, and Unicode.
