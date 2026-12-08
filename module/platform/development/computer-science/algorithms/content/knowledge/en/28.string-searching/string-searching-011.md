# Pattern Matching on Streaming Data

**Streaming / incremental pattern matching** is the problem of locating occurrences of a pattern `P` in a data stream `T` when **the entire `T` is not available in memory upfront**. Data may arrive across repeated file reads, network packets, a log stream, WebSocket messages, or character blocks returned by `Reader.read`. Each delivery provides only one new **chunk**, which may be tiny, empty, or split right between two seemingly adjacent characters.

Consider searching `P="aba"` across chunks:

~~~text
Chunk 1: "ab"
Chunk 2: "a"
Chunk 3: "ba"

Logical concatenation: "ababa"
Pattern positions (0-based): 0 and 2
~~~

The first match starts in chunk 1 and only **completes upon receiving chunk 2**; the second match **overlaps** the first and completes in chunk 3. Calling `chunk.indexOf("aba")` on each chunk independently **misses both occurrences**. Concatenating all chunks into one large string works for small data, yet becomes infeasible for gigabyte-scale or unbounded streams.

The core technique in this lesson is **incremental KMP**: preprocess the pattern with its **prefix function** `pi`, retain the **currently matched pattern prefix length** `matched` across chunks, and resume directly from that state when the next chunk arrives. No previously read text needs to be buffered. To handle Vietnamese text and emoji semantically correctly, this lesson also explains counting **Unicode code points** instead of confusing them with **UTF-16 code units**, buffering a lone high surrogate across chunk boundaries, and distinguishing character, byte, and display-character offsets.

This lesson belongs to **String Searching** in **Computer Science Algorithms**, focusing on **Pattern Matching on Streaming Data**. It covers the streaming model, KMP invariants and correctness proof, overlapping/cross-boundary examples, runnable Java 17+ code, error and EOF handling, complexity, independent brute-force verification, comparisons with rolling hash and Aho–Corasick, and practical file/network reading notes.

**Learning objectives:** define match positions when occurrences span multiple chunks; prove why retaining KMP state suffices; preserve overlapping matches; implement a clean `feed`/`finish` lifecycle; understand Unicode offsets; distinguish decoding, normalization, and chunk-reordering issues; and pick appropriate algorithms for single or multiple patterns.

## 1. Exact Model of the Streaming Problem

Given a **fixed pattern** `P` of length `m>0` and a text stream delivered sequentially:

**`C₀,C₁,...,Cₖ`**.

The final logical string is:

**`T=C₀ ⧺ C₁ ⧺ ... ⧺ Cₖ`**,

where `⧺` denotes **in-order concatenation** without inserting newlines, spaces, or separators.

We must report **every start index `i`** such that:

**`T[i..i+m−1]=P`**,

with `0≤i≤|T|−m` in the agreed index unit. A match may lie wholly inside one chunk, span two chunks, or **span many chunks** if the pattern is long.

**Do not** infer from an empty chunk that the stream has ended. An empty chunk simply supplies zero characters; **end-of-stream (EOF/`finish`)** is an explicit signal.

### Single-Pattern, Single-Stream Contract

Main specification for this lesson:

- One fixed **literal** pattern, no wildcards/regex.
- Stream chunks arrive **in exact order**, with no drops, duplicates, or reordering.
- Emit **all** occurrences, including **overlapping** matches.
- Start indices are **0-based**.
- Empty patterns are **rejected** by the code contract to avoid defining behavior across endless chunk boundaries. If an application allows empty patterns, it must explicitly define matches at all `|T|+1` inter-character boundaries.
- The Java code below compares by **exact Unicode code points**. It performs no automatic case folding, no NFC/NFD normalization, and does not equate visually similar characters with distinct code points.
- The implementation **rejects** invalid UTF-16 surrogate sequences. A high surrogate at the end of a chunk is held briefly to pair with a low surrogate in the next chunk; ending the entire stream with a pending high surrogate is an error.
- Returns positions as `long` counting **processed Unicode code points**, not byte offsets or `String.charAt` indices.

### Four Easily Confused Offset Types

| Index System | One “Unit” | When Needed |
|---|---|---|
| **Byte offset** | One byte in UTF-8, UTF-16LE, binary files, etc. | Byte-level offsets in files or wire protocols |
| **UTF-16 code-unit offset** | One Java `String` `char` element | `String.length()`, `charAt()`, `indexOf()` |
| **Unicode code-point offset** | One valid Unicode scalar value (excluding lone surrogates) | Unicode code-level text processing |
| **Grapheme-cluster offset** | One user-perceived character cluster | Cursor movement or “visible character” counts in UI |

In Java, an emoji like `🙂` uses **two UTF-16 code units** yet **one Unicode code point**. One visible letter can take **multiple code points** when using combining marks, variation selectors, or ZWJ sequences; code-point index is still not always “visible character position.”

**Pick one convention and document it in the API.** Never switch silently between code points and code units when reporting match positions.

## 2. Why Processing Each Chunk Independently Fails

Consider pattern `P="needle"` and chunks:

~~~text
"xxnee" | "d" | "lezzneedle"
~~~

The complete string is:

~~~text
xxneedlezzneedle
  ^       ^
  2       10
~~~

Both matches begin at code-point indices `2` and `10`.

The first match has `"nee"` at the end of chunk 1, `"d"` in chunk 2, and `"le"` at the start of chunk 3. No individual chunk contains the full first `"needle"`. Searching each chunk individually and shifting offsets would **miss that match completely**.

An intuitive workaround keeps **up to `m−1` trailing characters** from the previous chunk, prepends them to the new chunk, and searches that buffer. That can work if implemented carefully, yet requires:

- Not re-reporting matches that **already ended** in prior deliveries.
- Translating buffer-local indices to **global stream offsets**.
- Handling patterns longer than individual chunks and matches spanning many chunks.
- Avoiding splitting surrogate pairs or multi-byte UTF-8 characters.
- Avoiding O(m) repeated comparisons per position if naive search is used on the buffer.

**Streaming KMP** compresses “the relevant tail of the text read so far” into **a single integer** `matched` instead of retaining `m−1` past characters for repeated re-comparison.

## 3. Review of KMP and the Prefix Function

Given pattern `P[0..m−1]`, the prefix function (failure function) at index `i` is:

**`pi[i] = length of the longest proper prefix of P[0..i] that is also a suffix of P[0..i]`.**

A **proper prefix** is strictly shorter than the slice itself. Hence `pi[0]=0`.

Example `P="ababaca"`:

| `i` | `P[i]` | `P[0..i]` | `pi[i]` |
|---:|:---:|---|---:|
| 0 | a | a | 0 |
| 1 | b | ab | 0 |
| 2 | a | aba | 1 |
| 3 | b | abab | 2 |
| 4 | a | ababa | 3 |
| 5 | c | ababac | 0 |
| 6 | a | ababaca | 1 |

Array:

**`pi=[0,0,1,2,3,0,1]`**.

If we just matched `"ababa"` (5 characters) and the next character fails, we do not jump back to the start of the pattern. Knowing suffix `"aba"` (length 3) is also a prefix of the pattern, we continue directly from state `matched=3`.

### Building `pi` in O(m)

For each `i` from `1` to `m−1`, set `j=pi[i−1]`. While `P[i]≠P[j]`, fall back `j=pi[j−1]` until equal or `j=0`. If equal, increment `j`. Then set `pi[i]=j`.

~~~text
pi[0] = 0

for i = 1 .. m-1:
    j = pi[i-1]
    while j > 0 and P[i] != P[j]:
        j = pi[j-1]
    if P[i] == P[j]:
        j++
    pi[i] = j
~~~

Every increment of `j` pays for future fallbacks via `pi`; total comparisons are linear in `m` by standard KMP analysis. Preprocessing takes **O(m)** time and **O(m)** space.

**Note:** `pi` is built once for the fixed pattern. When new chunks arrive, **never recompute `pi`**. Only the match state `matched` and global stream offset change.

## 4. KMP State That Persists Across Chunk Boundaries

The matcher retains:

- `pattern[0..m−1]`: the pattern as `m` code points.
- `pi[0..m−1]`: prefix function.
- `matched=j`: number of leading pattern code points currently matching the **relevant suffix** of the data read so far, `0≤j<m` after each completed match.
- `processed`: total complete code points processed from the start of the stream.
- `pendingHigh`: at most one UTF-16 high surrogate awaiting its low surrogate in a later chunk.
- `finished`: EOF flag rejecting further feeds after completion.

When a new code point `x` arrives:

~~~text
while matched > 0 and pattern[matched] != x:
    matched = pi[matched - 1]

if pattern[matched] == x:
    matched++

processed++

if matched == m:
    emit(processed - m)   // 0-based start position
    matched = pi[m - 1]   // preserve overlaps
~~~

**Never reset `matched=0` between chunks.** That is the most common streaming bug.

### Meaning of `processed−m`

`processed` is the **count of code points processed** after consuming `x` (not `x`'s index). A match of length `m` finishing right now occupies positions:

**`processed−m, ..., processed−1`**,

so its start position is **`processed−m`**.

For pattern `"aba"` in `"ababa"`:

- After the 3rd code point: `processed=3` ⇒ match at **0**.
- After the 5th code point: `processed=5` ⇒ match at **2**.

Even if each chunk is one character long, the formula works identically.

### Why Set `matched=pi[m−1]` After a Match?

For `P="aba"`, `pi[2]=1`. Upon matching `"aba"`, suffix `"a"` is simultaneously prefix `"a"` of `P`, so a new match **can begin at the final `'a'` of the old match**.

In `"ababa"`:

~~~text
T:       a b a b a
Match 1: a b a
Match 2:     a b a
Start:   0   2
~~~

Setting `j=0` after a match misses the overlap and reports only one match. Keeping `j=m` and indexing `pattern[j]` on the next character causes an out-of-bounds crash. **`j=pi[m−1]`** preserves the useful suffix while keeping `j<m`.

## 5. Tracing Persisted State Across Multiple Chunks

### Case Without Any Complete Match Inside Any Chunk

Pattern `"needle"`, first chunk `"xxnee"`:

- Two `'x'` characters mismatch; `j` stays `0`.
- Read `n,e,e` ⇒ `j=3`; no match emitted yet.
- End of chunk: **keep `j=3`**.

Second chunk `"d"` only:

- Using `j=3`, `pattern[3]='d'` matches ⇒ `j=4`.
- End of chunk: **keep `j=4`**.

Third chunk starts with `"le"`:

- Read `l` ⇒ `j=5`.
- Read `e` ⇒ `j=6=m`, emit match at **offset 2**.
- Set `j=pi[5]` (`0` for `"needle"`) and continue through `"zzneedle"`.
- Near the end of chunk 3, emit the second match at **offset 10**.

Neither `"xxnee"` nor `"d"` needs to be kept after processing. Only `j=3`, then `j=4`, and total code-point count are retained.

### Consecutive and Overlapping Matches

Pattern `"aaa"`, stream `"aaaaa"`, chunks `"a"|""|"aa"|"aa"`:

- After the first three `'a'`s: match at `0`.
- After the 4th `'a'`: match at `1`.
- After the 5th `'a'`: match at `2`.

Result **`[0,1,2]`**, not `[0]` or `[0,3]`. Empty chunk `""` leaves state unchanged and produces no matches.

### Pattern Longer Than Individual Chunks

A 1000-code-point pattern can still match across 1000 one-code-point chunks. KMP advances `j` incrementally across chunks; no chunk ever needs length `≥m`.

**Key insight:** search state is not how many characters sat in the last chunk. It depends on the **entire stream processed so far**, compressed into the single variable `j` via the pattern's prefix structure.

## 6. Proof of Correctness for Streaming KMP

### State Invariant

After reading stream prefix `T[0..q−1]`, once any completed match has been reported, `j` equals the prefix length per `pi`. Outside match emission, `j` represents the **length of the longest suffix of the read data that is a prefix of `P`** useful for future completions.

The core execution invariant is:

**Every completed match is emitted exactly once; `j` summarizes all information about previously read text required to decide future matches with upcoming code points.**

### No Missed Matches

Suppose an occurrence of `P` ends at the current code point `x`. Before `x`, the already-read stream must end with a suffix equal to `P[0..m−2]` (except `m=1`). Upon receiving `x`, KMP tries its retained state `j`; on mismatch, it **steps backward along `pi`** through every viable suffix length that is still a prefix of `P`. It never skips any candidate suffix at least as long as the true one. Thus if `P` completes at `x`, `j` reaches `m` and the match is emitted.

Where chunk boundaries fall **never alters** the sequence of code points fed into the matcher, nor alters `j` between code points. Hence cross-chunk matches behave identically to intra-chunk matches from KMP's perspective.

### No False Matches

A result is emitted only when `j` reaches `m`. By KMP's invariant, the most recent `m` code points of the stream match `P` **code point for code point**. Thus `processed−m` is genuinely the start of an occurrence. Overlaps merely let valid match intervals intersect, never turning a mismatch into a match.

### No Duplicate Reports

Each occurrence is uniquely identified by its **ending position**. Each incoming code point is processed once and can emit at most one match ending there for a fixed pattern. It immediately transitions to `pi[m−1]`, so an old match can never re-trigger simply because a new chunk arrives.

### Complexity

Let `N` be total code points in the stream and `m` be code points in the pattern.

- Build `pi`: **O(m)** time.
- Process `N` code points across all chunks: **O(N)** amortized KMP time.
- Total: **`O(N+m)`** excluding match emission/consumer work.
- Matcher state: **`O(m)`** for `pattern`/`pi`, plus O(1) for `j`, `processed`, and a pending surrogate.
- If the API returns a per-chunk hit list, temporary space is **O(matches emitted in that chunk)**; the caller should consume and discard results rather than accumulating unboundedly over huge streams.

Complexity does **not multiply chunk count by `m`**, because `pi` is never rebuilt and prior text is never re-scanned.

## 7. Unicode: What Happens When a Chunk Splits an Emoji?

Java `String` uses **UTF-16**, so a Unicode code point outside the Basic Multilingual Plane can require **two `char`s**: a high surrogate followed by a low surrogate.

For instance, emoji `🙂` has Unicode code point **U+1F642**. In Java:

- `"🙂".length()==2` (two code units).
- `"🙂".codePointCount(0,2)==1` (one code point).

A `Reader.read(char[])` call or `String.substring` split at a UTF-16 index can slice that pair across **two chunks**. Example logical stream:

~~~text
x🙂a🙂a

Chunk 1: "x" + high-surrogate(🙂)
Chunk 2: low-surrogate(🙂)
Chunk 3: "a"
Chunk 4: "🙂"
Chunk 5: "a"
~~~

Searching for pattern `"🙂a"`:

- Starting offsets in **code points** are **`[1,3]`**.
- Starting offsets in **UTF-16 code units** are **`[1,4]`**.
- If UTF-8 byte-encoded, byte offsets differ again (emoji typically take four bytes).

**Never call `String.codePoints()` independently on each chunk assuming it is always safe**, because one chunk can end with a high surrogate and the next begin with its low surrogate. You must **buffer a trailing high surrogate** and pair it properly before feeding the code point into KMP.

### UTF-16 Decoding Rules in the Code Below

1. When no high surrogate is pending:
   - Normal BMP character: emit one code point immediately.
   - High surrogate followed by low surrogate inside the chunk: combine into one code point.
   - High surrogate at the end of the chunk: save in `pendingHigh`, **do not increment `processed` yet**.
   - Unpaired low surrogate: throw an error.
2. When a high surrogate is pending:
   - Empty chunk: keep waiting.
   - First char of next chunk is a low surrogate: combine, emit one code point, clear pending.
   - First char is not a low surrogate: throw an input error.
3. On `finish()`:
   - No pending surrogate: valid end of stream.
   - Still holding a high surrogate: throw an error because the overall stream has invalid Unicode.

On invalid data, callers should **discard or re-initialize the matcher**; never assume it can cleanly continue from the middle of a chunk that threw an exception.

### Code Points Are Not Always Visible Characters

For example, `"é"` can appear in two forms:

- Precomposed: code point `U+00E9`.
- Decomposed: `'e'` (`U+0065`) plus combining mark `◌́` (`U+0301`).

Both look identical yet have **different code-point sequences**. Literal KMP reports “no match” when the pattern is precomposed and the stream is decomposed unless **Unicode normalization** is applied consistently.

**Never normalize chunks independently** when combining marks can cross chunk boundaries. If NFC/NFD-normalized streaming search is required, design an **incremental normalizer retaining enough boundary context**, or ensure inputs are normalized upstream. For **case-insensitive** search, apply proper Unicode case folding; `String.toLowerCase` can depend on locale and transformations can alter length, requiring offset re-mapping.

## 8. When Input Is UTF-8 Bytes Rather Than Strings

An `InputStream` yields **byte chunks**, which can split inside a **multi-byte UTF-8 character**. Running KMP over raw bytes solves **byte-sequence search**, returning **byte offsets**—perfectly valid for binary signatures or byte-oriented protocols, though not the same as normalized Unicode text search.

To search **Unicode text** from a byte stream:

1. Use a **stateful UTF-8 decoder** across byte reads (such as `InputStreamReader`/`CharsetDecoder`).
2. Receive decoded UTF-16 `char`s from the decoder.
3. Convert `char`s to code points handling split surrogates as in Section 7.
4. Feed each code point into KMP, preserving `j` across all `feed` calls.
5. At end of stream, flush the decoder and call the matcher's `finish()`.

When malformed byte data must fail loudly instead of silently substituting replacement characters, configure:

~~~java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

// "source" is an already-open InputStream; this snippet illustrates
// wiring into an existing app, not a standalone main method.
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Reader reader = new InputStreamReader(source, decoder)) {
    char[] buffer = new char[4096];
    int count;
    while ((count = reader.read(buffer)) != -1) {
        // Feed exactly [0,count) chars to the streaming matcher.
        // matcher.feed(new String(buffer, 0, count));
    }
}
// matcher.finish();
~~~

**The snippet above illustrates decoding only** and assumes `source` and `matcher` from caller code; the standalone runnable Java program is in Section 10. It produces no output on its own without a real stream source.

### Byte Offsets and Code-Point Offsets Cannot Be Converted by Multiplication

UTF-8 uses variable byte counts per code point. To print **byte offsets** for matches while matching on code points, track byte positions per code point through the decoder, or maintain a **circular metadata buffer** spanning the pattern length. You cannot assume “code-point index `i` equals byte `i×2`” or apply any fixed multiplier.

Similarly, code-point positions do not always equal Java `String.indexOf` offsets because supplementary characters occupy two UTF-16 code units.

## 9. Streaming API Design: `feed`, `finish`, and Receiving Results

A clean API has three responsibilities:

**Initialization with a fixed pattern:**

- Reject empty patterns if unsupported by the contract.
- Decode the pattern into valid code points.
- Build `pi` once.
- Initialize `j=0`, `processed=0`, and no pending surrogate.

**`feed(chunk)`:**

- Can be called repeatedly, including with `""`.
- Never resets `j` or `processed`.
- Processes every complete code point in the chunk.
- Returns matches **completing during this `feed` call**; their start offsets may lie in earlier chunks.
- If a chunk ends with an unpaired high surrogate, waits until the next chunk supplies its low surrogate before processing that code point.

**`finish()`:**

- Signals EOF, distinct from feeding an empty chunk.
- Verifies no trailing incomplete Unicode surrogate remains.
- Locks the matcher so subsequent `feed` calls are rejected.
- Never invents extra matches for non-empty patterns because no new code points arrived.

### Returning Lists vs. Invoking Callbacks?

For short demos, `List<Long> feed(String chunk)` is easy to read and test. Yet if pattern `"a"` matches millions of times, keeping **all stream matches in one global list** exhausts RAM even though KMP itself uses only O(m) state.

In production systems you can:

- Process and discard the chunk's hit list right after each `feed`.
- Replace the returned list with a `LongConsumer onMatch` callback pushing offsets downstream.
- Forward matches through a **backpressure-aware** queue, pausing reads if consumers fall behind.
- Maintain a match counter instead of storing positions when only counts are needed, watching for counter overflow.

**Note:** `List<Long>` in the demo buffers **hits from one chunk**; when demo `main` merges them into one list for printing, that memory belongs to the **caller**, not KMP's state requirement.

## 10. Complete Java 17+: Incremental KMP over Unicode Code Points

The program below runs standalone on **Java 17 or later**. It uses neither regex nor `String.indexOf` for searching; all matching runs through KMP.

**Each demo's input** is a pattern and an array of chunks. The matcher validates UTF-16, bridges split surrogate pairs across chunks, and outputs 0-based Unicode code-point start positions.

Code structure:

- `pattern`: `int[]` of decoded pattern code points.
- `pi`: `int[]` KMP prefix table.
- `matched`: current KMP prefix length.
- `processed`: `long` count of complete code points consumed.
- `pendingHigh`: `char` buffering a trailing high surrogate.
- `finished`: prevents `feed` after EOF.
- `feed`: returns matches completing within the delivered chunk.
- `finish`: validates complete UTF-16; idempotent to call repeatedly, while disallowing further `feed` calls.

The program performs no Unicode normalization or case folding; pattern and stream must match **literally** by code point.

Save as **`StreamingKmpDemo.java`**:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class StreamingKmpDemo {
    private static final class StreamingKmp {
        private final int[] pattern;
        private final int[] pi;

        private int matched;
        private long processed;
        private char pendingHigh; // 0 means none.
        private boolean finished;

        StreamingKmp(String literalPattern) {
            if (literalPattern == null
                    || literalPattern.isEmpty()) {
                throw new IllegalArgumentException(
                        "Pattern must be nonempty");
            }
            pattern = decodePattern(literalPattern);
            pi = buildPrefix(pattern);
        }

        // Unlike codePoints() on arbitrary chunks, this
        // rejects malformed surrogate sequences in the PATTERN.
        private static int[] decodePattern(String text) {
            int[] temp = new int[text.length()];
            int count = 0;

            for (int i = 0; i < text.length();) {
                char ch = text.charAt(i++);
                if (Character.isHighSurrogate(ch)) {
                    if (i >= text.length()
                            || !Character.isLowSurrogate(
                                    text.charAt(i))) {
                        throw new IllegalArgumentException(
                                "Unpaired high surrogate in pattern");
                    }
                    char low = text.charAt(i++);
                    temp[count++] =
                            Character.toCodePoint(ch, low);
                } else if (Character.isLowSurrogate(ch)) {
                    throw new IllegalArgumentException(
                            "Unpaired low surrogate in pattern");
                } else {
                    temp[count++] = ch;
                }
            }
            return Arrays.copyOf(temp, count);
        }

        private static int[] buildPrefix(int[] p) {
            int[] prefix = new int[p.length];

            for (int i = 1; i < p.length; i++) {
                int j = prefix[i - 1];
                while (j > 0 && p[i] != p[j]) {
                    j = prefix[j - 1];
                }
                if (p[i] == p[j]) {
                    j++;
                }
                prefix[i] = j;
            }
            return prefix;
        }

        private void processCodePoint(
                int cp, List<Long> matches) {
            while (matched > 0
                    && pattern[matched] != cp) {
                matched = pi[matched - 1];
            }
            if (pattern[matched] == cp) {
                matched++;
            }

            // Positions are in CODE POINTS, not UTF-16 chars.
            processed = Math.addExact(processed, 1L);

            if (matched == pattern.length) {
                matches.add(processed - pattern.length);
                // Preserve overlaps; never index pattern[m].
                matched = pi[matched - 1];
            }
        }

        List<Long> feed(String chunk) {
            if (finished) {
                throw new IllegalStateException(
                        "Cannot feed after finish");
            }
            if (chunk == null) {
                throw new IllegalArgumentException(
                        "Null chunk is not an empty chunk");
            }

            List<Long> matches = new ArrayList<>();
            int i = 0;

            // Finish an emoji/code point split at the
            // PREVIOUS chunk boundary, if possible.
            if (pendingHigh != 0 && !chunk.isEmpty()) {
                char low = chunk.charAt(0);
                if (!Character.isLowSurrogate(low)) {
                    throw new IllegalArgumentException(
                            "High surrogate not followed by low");
                }
                processCodePoint(
                        Character.toCodePoint(pendingHigh, low),
                        matches);
                pendingHigh = 0;
                i = 1;
            }

            while (i < chunk.length()) {
                char ch = chunk.charAt(i++);

                if (Character.isHighSurrogate(ch)) {
                    if (i == chunk.length()) {
                        pendingHigh = ch;
                        break; // Wait for next feed().
                    }
                    char low = chunk.charAt(i++);
                    if (!Character.isLowSurrogate(low)) {
                        throw new IllegalArgumentException(
                                "Malformed surrogate pair");
                    }
                    processCodePoint(
                            Character.toCodePoint(ch, low),
                            matches);
                } else if (Character.isLowSurrogate(ch)) {
                    throw new IllegalArgumentException(
                            "Unexpected low surrogate");
                } else {
                    processCodePoint(ch, matches);
                }
            }
            return List.copyOf(matches);
        }

        void finish() {
            if (pendingHigh != 0) {
                throw new IllegalArgumentException(
                        "Stream ended after high surrogate");
            }
            finished = true;
        }

        long processedCodePoints() {
            return processed;
        }
    }

    private static void show(
            String label, String pattern, String... chunks) {
        StreamingKmp matcher = new StreamingKmp(pattern);
        List<Long> all = new ArrayList<>();

        for (String chunk : chunks) {
            all.addAll(matcher.feed(chunk));
        }
        matcher.finish();

        System.out.println(
                label + ": matches=" + all
                + ", codePoints="
                + matcher.processedCodePoints());
    }

    private static void showReader() throws IOException {
        StreamingKmp matcher = new StreamingKmp("aba");
        List<Long> all = new ArrayList<>();

        // Only a TWO-char buffer: matches can cross read calls.
        try (Reader reader = new StringReader("xxababa!")) {
            char[] buffer = new char[2];
            int count;

            while ((count = reader.read(buffer)) != -1) {
                all.addAll(matcher.feed(
                        new String(buffer, 0, count)));
            }
        }

        matcher.finish();
        System.out.println(
                "Reader: matches=" + all
                + ", codePoints="
                + matcher.processedCodePoints());
    }

    public static void main(String[] args)
            throws IOException {
        show("Overlapping", "aba", "ab", "a", "ba");
        show("Repeated", "aaa", "a", "", "aa", "aa");
        show("Chunk boundary", "needle",
                "xxnee", "d", "lezzneedle");

        String emoji =
                new String(Character.toChars(0x1F642));
        String high = String.valueOf(emoji.charAt(0));
        String low = String.valueOf(emoji.charAt(1));

        show("Emoji split", emoji + "a",
                "x" + high, low, "a", emoji, "a");

        show("Vietnamese", "mẫu",
                "m", "ẫ", "u", " mẫ", "u");

        show("No match", "xyz", "ab", "abc");
        show("Empty chunks", "a", "", "", "");
        showReader();
    }
}
~~~

Compile and run, explicitly setting source encoding so Vietnamese/emoji literals compile accurately on non-UTF-8 defaults:

~~~bash
javac -encoding UTF-8 StreamingKmpDemo.java
java StreamingKmpDemo
~~~

**Exact stdout:**

~~~text
Overlapping: matches=[0, 2], codePoints=5
Repeated: matches=[0, 1, 2], codePoints=5
Chunk boundary: matches=[2, 10], codePoints=16
Emoji split: matches=[1, 3], codePoints=5
Vietnamese: matches=[0, 4], codePoints=7
No match: matches=[], codePoints=5
Empty chunks: matches=[], codePoints=0
Reader: matches=[2, 4], codePoints=8
~~~

### Explaining the 8 Cases

**Overlapping:** chunks form `"ababa"`. `"aba"` matches at `0` and `2`. After the first match, `j` becomes `pi[2]=1`, preserving `"a"` as the start of the next match.

**Repeated:** `"aaa"` in five consecutive `'a'`s yields three overlapping matches at `0,1,2`. Empty chunks change nothing.

**Chunk boundary:** the first `"needle"` spans all three chunks, finishing on `"le"` at the start of the last chunk. The second match lies at the end of chunk 3. Global offsets are `2` and `10`.

**Emoji split:** pattern has two code points `🙂` and `'a'`. The first feed delivers `'x'` and **only the emoji's high surrogate**; the next delivers the low surrogate. The matcher increments `processed` for the emoji only once paired; matches start at code-point offsets `[1,3]`, not UTF-16 offsets `[1,4]`.

**Vietnamese:** logical string is `"mẫu mẫu"`, 7 code points long. Pattern `"mẫu"` is 3 code points and occurs at `0,4`. Arbitrary splits between letters leave output unchanged.

**No match:** `"ababc"` does not contain `"xyz"`. Zero matches emitted.

**Empty chunks:** no real code points arrive; the matcher finishes cleanly with zero matches for a non-empty pattern.

**Reader:** `StringReader` yields at most two UTF-16 code units per read. The program needs no knowledge of chunk boundaries upfront; `"aba"` matches at `2` and `4` in `"xxababa!"`.

## 11. Specific Java Pitfalls

### `String.length()` vs. Pattern Length

For pattern `"🙂a"`, `String.length()` returns **3 UTF-16 code units** (emoji 2 + `a` 1), yet `pattern[]` inside the matcher has **2 code points**. That is why the code uses `pattern.length` after decoding to `int[]`, never subtracting `String.length()` when computing code-point offsets.

### Surrogates Split Across `feed` Boundaries

A Java `String` **can contain an isolated surrogate half**; `substring` or `new String(char[],...)` does not enforce well-formed Unicode sequences. Calling `chunk.codePoints()` on each chunk separately exposes a lone high surrogate as a stray integer and the subsequent low surrogate as another, breaking code-point matching.

The code holds a trailing high surrogate and invokes `Character.toCodePoint(high,low)` only once paired with a valid low surrogate. Malformed sequences are rejected rather than matched silently.

### Empty Patterns

Mathematically, the empty string can be considered to occur at **every inter-symbol boundary**, i.e., `N+1` positions for `N` code points. Under streaming, one must decide when to emit the initial boundary, final boundary, and avoid duplicate emissions across empty chunks. This lesson **deliberately rejects empty patterns** to keep the API contract clean and avoid inventing unrequested conventions.

### When `feed` Fails Mid-Chunk

Suppose a chunk contains several valid code points followed by an invalid surrogate. `feed` may already have updated internal state for the prefix before throwing `IllegalArgumentException`. Never treat `feed` as **atomic** and retry the whole chunk expecting no duplicate matches. Callers should treat a failed matcher as corrupted and **re-initialize from verified data** if recovery is required.

If a protocol requires atomic `feed`, pre-validate/decode the entire chunk before mutating state, or add explicit checkpoint/rollback support outside this minimal KMP core.

### `finish()` Is Not an Empty `feed`

Feeding `""` is harmless, even between a high and low surrogate. Calling `finish()` with a trailing unpaired high surrogate indicates incomplete Unicode data and throws an error. Once `finish()` succeeds, subsequent `feed` calls must fail so callers do not accidentally append a new stream onto a closed one.

### `long` Limits for Offsets

`processed` is a `long` incremented via `Math.addExact`. Real streams rarely approach `Long.MAX_VALUE`, yet checked addition guards against silent negative wraparound in extreme long-running services. When byte offsets are needed, never multiply `processed` by a constant factor.

## 12. Reading Large Files and Sockets Without Concatenating Text

Pattern for scanning very large text files:

~~~text
open text Reader (UTF-8 decoder with defined malformed policy)
create StreamingKmp once for pattern
allocate reusable char buffer

repeat:
    n = reader.read(buffer)
    if n == -1: break
    feed exactly buffer[0..n)
    publish matches returned from this feed

finish matcher
close Reader
~~~

Each `Reader.read` **need not fill the buffer completely**. Always use the exact returned count `n`; never pass `new String(buffer)` where stale trailing data from the previous read remains.

When reading logs **line by line** via `readLine()`, line endings are stripped. If patterns can contain `'\n'` or offsets must include newlines, **re-attach exact delimiters** or read via a raw `char` buffer; never blindly append `'\n'` because input might use CRLF `"\r\n"` or omit a trailing newline.

### Each Connection Needs Its Own State

An immutable `P` and `pi` can be shared across connections, while these fields:

- `matched`;
- `processed`;
- `pendingHigh`;
- `finished`;

are **per-stream mutable state**. Never share one mutable matcher across two sockets, or the tail of connection A will merge with the head of connection B and produce false positives.

In multithreaded environments, ensure each matcher receives chunks sequentially in exact order; if multiple threads feed one stream, **synchronize and preserve ordering**. Out-of-order chunks alter the logical string `T`, causing even a bug-free KMP to answer for the **wrong string**.

### Recovering After Disconnection

For resumable sources, checkpointing a matcher requires persisting:

- Pattern ID/version and Unicode comparison policy.
- `matched`, `processed`.
- `pendingHigh` if awaiting a low surrogate.
- Confirmed **source consumption position** (byte offset / record sequence).
- **UTF-8 decoder state** if bytes may break mid-character.
- Downstream-acknowledged match offset if **exactly-once** delivery is required.

Saving `matched` without knowing the source byte position risks duplicate matches on replay. Saving only the byte offset while losing `j` misses matches straddling the checkpoint.

## 13. Special Characters, Newlines, Case, and Normalization

KMP in this lesson matches **literal patterns**: every character in the pattern is treated as an exact code point with no wildcards.

- `P="a.b"` matches `'a'`, dot, `'b'`, **not regex `a.b`**.
- `P="a\nb"` requires an actual newline; line-oriented readers stripping newlines will not match.
- `P="Test"` does not match `"test"` without case folding.
- `P="é"` does not match `"e" + U+0301` without normalization.
- `P="🙂"` matches code point `U+1F642`; multi-code-point emoji (ZWJ sequences) require patterns containing the full code-point sequence.

If **linguistic/morphological matching** is needed, such as accent-insensitive Vietnamese search, specify the transformation before matching. Transformations can **change string length and offsets**, requiring a mapping from normalized offsets back to original offsets; never transform only the pattern or ignore offset shifts.

### Why Per-Chunk Normalization Is Dangerous

Suppose chunk 1 ends with `'e'` and chunk 2 starts with combining mark `U+0301`. Running NFC independently on each chunk gives:

- `NFC("e") = "e"`.
- `NFC(U+0301)` remains the combining mark.

Concatenating the two results may fail to equal **`NFC("e"+U+0301)`**, which yields precomposed `'é'`. Normalization therefore **depends on chunk boundaries**, and a correct streaming normalizer must retain trailing combinable context until boundary resolution.

**Do not treat `String.equalsIgnoreCase`, `toLowerCase`, or regex case-insensitive flags as universal Unicode normalization.** Match semantics must match application requirements.

## 14. Alternatives: Sliding Buffers, Rabin–Karp, and Aho–Corasick

### Keeping `m−1` Trailing Characters

For a pattern of `m` code points, one can buffer the last `m−1` code points of the prior stream, prepend them to the new chunk, search the buffer, and emit only **matches ending inside the new data**.

Pros: easy reuse of existing search functions once offsets and Unicode are handled. Cons: buffer management, copying, deduplicating previously emitted matches, and up to O(m) comparisons per position if naive search is used.

**Complexity:** depends on the search algorithm run on each buffer; keeping `m−1` characters does not automatically make it linear. Using a linear-time matcher on the buffer can still perform well.

### Rabin–Karp / Rolling Hash

Maintains a **length-`m` window** over the stream, updating a rolling hash across the latest `m` elements. For each incoming element:

- Drop the oldest element's contribution.
- Multiply by the base and add the new element (per the hash formula).
- Compare the window hash against the pattern hash.
- When hashes match, typically **verify the actual code points** in the window against the pattern to eliminate hash collisions.

Requires O(m) space to know the outgoing element and verify candidates. Rolling hashes help screen many candidates quickly, yet **equal hashes are never absolute proof** without verification or a collision-free domain guarantee.

On untrusted streams, an attacker can trigger frequent collisions and degrade performance. KMP has **no collision false positives** and a guaranteed worst-case linear bound for a single literal pattern.

### Aho–Corasick for Multiple Patterns

To search a pattern set `P₁,P₂,...,P_k` simultaneously:

- Build a **trie** of the patterns.
- Compute **failure links** and terminal output lists at nodes.
- Persist **one automaton state** across chunks.
- On each incoming character, update state via trie/failure links and emit all patterns ending there.

One Aho–Corasick automaton usually outperforms `k` independent KMP matchers when `k` is large. Preprocessing and space depend on total pattern length and transition representation, while streaming time scales with stream length **plus emitted results**. Multiple patterns can end at the same position.

**Streaming KMP** is the natural fit for **one fixed literal pattern**; Aho–Corasick fits multiple patterns. Avoid heavy regex engines when searching a single literal and wanting tight control over state, chunks, and offsets.

### Regex or Wildcard Expressions

A pattern like `a.*b` is not a literal string. Match lengths can be unbounded; keeping a single KMP integer `j` is insufficient. You need an NFA/DFA state machine or a **streaming-capable regex engine**, plus explicit decisions on greedy/non-greedy behavior, lookbehind limits, multiline mode, EOF, and resource caps. Never call `String.matches` per chunk and assume cross-chunk regex works.

## 15. Defining Outputs for Real-World Applications

In production, “find a pattern in a stream” is underspecified. Clarify:

1. **First match or all occurrences?** Existence queries can stop at the first match; full extraction continues.
2. **Are overlaps allowed?** Standard KMP supports overlaps via `pi[m−1]`; to forbid overlaps, reset state per non-overlapping policy explicitly.
3. **Start index or end index?** This code returns **start**, not current `processed` or end index.
4. **0-based or 1-based?** This code is 0-based; add `1` on output if 1-based is required.
5. **Bytes, UTF-16 code units, code points, or graphemes?** This code uses code points.
6. **Case/accent/normalization sensitivity?** This code distinguishes every code point.
7. **Can transport retry, duplicate, or reorder?** Callers must normalize transport delivery before calling `feed`.
8. **What about malformed input?** This code throws strictly rather than substituting `U+FFFD`.
9. **Empty pattern?** Rejected here.
10. **At EOF?** Always call `finish()` to catch dangling high surrogates.

These choices are **part of the algorithm's contract**. Changing them changes counts and offsets even on the same visible text.

## 16. Independent Testing via Brute-Force Search

The strongest check for streaming KMP compares it against an **oracle using an unrelated mechanism** on small inputs.

### Whole-Concatenated Oracle

In tests, concatenate all chunks into `T` and decode into a **valid Unicode code-point array**. For every `i` from `0` to `N−m`:

- Compare `T[i+j]` against `P[j]` for `0≤j<m`.
- If all match, append `i` to `expected`.
- Verify `expected` equals the complete offset sequence emitted by streaming KMP.

This oracle uses **O(N·m)** time and **O(N)** RAM in tests, yet touches neither `pi` nor KMP state, making it an ideal independent reference.

### Random Chunk Boundaries

To catch boundary bugs, do not test only neat chunk splits:

1. Generate texts mixing ASCII, Vietnamese letters, combining marks, emoji, and repeated characters.
2. Generate random non-empty patterns; sometimes slice directly from the text to ensure matches occur.
3. Convert the text into a Java UTF-16 `String`.
4. Split at **arbitrary UTF-16 indices**, including right between high and low surrogates of emoji.
5. Insert empty chunks at random positions.
6. Feed sequentially into KMP and call `finish()` at the end.
7. Compare all emitted offsets against the oracle over the whole code-point sequence.

**Invariance property:** for fixed pattern and `T`, **changing how `T` is chunked must never alter the match set or offsets**. That makes an excellent property-based test for streaming.

### Fixed Cases You Must Include

| Pattern | Input Chunks | Code-Point Offset Results |
|---|---|---|
| `aba` | `ab \| a \| ba` | `[0,2]` |
| `aaa` | `a \| "" \| aa \| aa` | `[0,1,2]` |
| `needle` | `xxnee \| d \| lezzneedle` | `[2,10]` |
| `mẫu` | `m \| ẫ \| u \| " mẫ" \| u` | `[0,4]` |
| `xyz` | `ab \| abc` | `[]` |
| `a` | three empty chunks | `[]` |
| `🙂a` | trailing high surrogate in chunk, leading low in next | `[1,3]` in `x🙂a🙂a` |

For error paths, test empty patterns, unpaired low surrogates, trailing high surrogates at EOF, high surrogates not followed by low surrogates, and calling `feed` after `finish`. The API **must reject** all such invalid calls per contract.

### Count and Ordering Checks

For a non-empty pattern and `N` code points, maximum matches equal:

**`max(0,N−m+1)`**.

Offsets must be **strictly increasing** because each new match ends at a strictly greater code-point position. Matches can overlap, yet start offsets can never repeat. When the pattern is longer than the stream, the result is empty.

Verify every offset `i` satisfies `0≤i≤N−m` and the slice starting at `i` truly equals `pattern`.

## 17. Common Mistakes

1. **Searching each chunk separately:** misses cross-boundary matches.
2. **Resetting `j=0` on every new chunk:** drops matched suffix state.
3. **Resetting `j=0` after a match:** misses overlapping occurrences.
4. **Keeping `j=m` after a match and reading `pattern[m]`:** out-of-bounds crash.
5. **Recomputing `pi` per chunk:** wastes work and fails to fix boundaries.
6. **Confusing `processed` with the last 0-based index:** start offset is `processed−m` when `processed` counts code points consumed.
7. **Reporting chunk-relative offsets:** wrong offsets for matches starting in earlier chunks.
8. **Buffering and concatenating all chunks to search:** memory grows with stream length, defeating streaming.
9. **Treating an empty chunk as EOF:** terminates prematurely or emits wrong results.
10. **Not calling `finish()` at EOF:** misses a dangling trailing UTF-16 high surrogate.
11. **Counting `String.length()` as code points:** offsets drift starting at the first emoji.
12. **Calling `codePoints()` separately per chunk when surrogates can split:** breaks split code points.
13. **Accepting an unpaired low surrogate:** invalid Unicode handling.
14. **Splitting UTF-8 bytes and decoding each byte chunk independently:** introduces spurious `U+FFFD` or lost characters.
15. **Assuming UTF-8 byte offsets equal code-point offsets:** fails on multi-byte text.
16. **Inconsistent NFC/NFD normalization between pattern and stream:** misses visually identical text.
17. **Normalizing chunks independently when combining marks can cross boundaries:** differs from whole-string normalization.
18. **Leaving case-sensitivity unspecified:** fails user expectations.
19. **Assuming one code point is always one user-visible grapheme:** fails for combining marks and ZWJ sequences.
20. **Using rolling hash without collision verification:** risks false positives.
21. **Using literal KMP for wildcard regex:** solves the wrong problem.
22. **Sharing one mutable matcher across threads/connections:** corrupts state across streams.
23. **Feeding chunks out of order or replaying duplicates:** matches against a corrupted string.
24. **Accumulating unbounded matches in a `List`:** RAM grows with match count despite O(m) matcher state.
25. **Ignoring backpressure:** slow downstream consumers blow up output buffers.
26. **Conflating `readLine` with raw character streams:** loses newlines or CRLF distinctions.
27. **Passing the entire `char[]` buffer when `read` returns fewer chars:** feeds stale leftover characters into the matcher.
28. **Leaving 0-based vs. 1-based offsets unspecified:** wrong outputs despite correct detection.
29. **Continuing to feed a matcher after an exception mid-chunk:** risks duplicate or misaligned matches.
30. **Thinking KMP must buffer `m−1` trailing text chars:** KMP keeps only `j` and `pi`, not tail text.
31. **Assuming a pattern cannot span more than two chunks:** long patterns can span arbitrarily many chunks.
32. **Failing when the pattern is longer than the stream:** must return empty, not throw.
33. **Claiming O(N) time while checking the whole pattern at every index:** degrades to O(Nm).
34. **Confusing text prefix/suffix with pattern prefix/suffix:** `pi` belongs to `P`, while `j` links `T`'s read suffix to `P`'s prefix.
35. **Not testing overlaps:** misses `j=0` post-match bugs.
36. **Not testing surrogate splits across `feed` calls:** leaves Unicode boundary reliability untested.
37. **Not checkpointing decoder state when resuming byte streams:** corrupts multi-byte characters at resume boundaries.
38. **Not saving source offsets on resume:** risks missed or duplicated matches even if `j` is saved.
39. **Calling one matcher concurrently without locking:** races on `j` and `processed`.
40. **Inserting artificial separators between chunks:** mutates the stream, creating false matches or breaking real ones.

## 18. Applied Exercises

**Exercise 1 — Count matches only.** Change the API from `List<Long> feed` to a `long totalMatches` counter incremented when `matched==m`. Prove state remains O(m) and time O(N+m) without storing positions. Check `long` overflow on huge streams.

**Exercise 2 — Callback streaming.** Accept a `LongConsumer` invoked on each match. Modify `feed` to allocate no `List` per chunk; verify callback offsets match the list-based demo on `"aaaaa"` and `"aaa"`.

**Exercise 3 — Empty pattern.** Design a convention for empty patterns: every boundary among `N` code points, including before the first and after the last, is a match. Track state so empty chunks do not emit duplicate boundaries; prove exactly `N+1` matches are emitted by EOF.

**Exercise 4 — Streaming NFC normalization.** Pattern `"é"` and text `"e"+U+0301` must match. Show why normalizing per chunk can fail; design a buffer holding combining context and mapping normalized offsets back to original text offsets.

**Exercise 5 — Multiple patterns.** Given 1,000 keywords of varying lengths, compare time/memory of 1,000 independent KMP matchers vs. Aho–Corasick. Describe how the automaton persists state across chunks and prints start positions per pattern.

**Exercise 6 — Checkpoint resume.** A UTF-8 byte stream can reconnect. Design a checkpoint record storing source byte offset, decoder partial bytes, `matched`, `processed`, pending surrogate, and confirmed match offset. Describe the risk of replaying a chunk twice.

**Exercise 7 — Pure byte matching.** Replace `int[]` code points with `byte[]` pattern and feed byte chunks, emitting byte offsets. Prove the exact same KMP invariant holds on byte sequences without Unicode decoding when raw byte signatures are required.

**Exercise 8 — Recent-window matching.** Care only about matches ending within the last `W` code points. Keep KMP emitting events, maintain a deque of recent match positions, and expire old events. Do not confuse the result retention window with KMP's matching state.

## 19. Design and Submission Checklist

- Defined stream concatenation **in exact order** with no artificial separators?
- Clarified whether the pattern is **literal** or regex/wildcard, single or multiple?
- Stated whether **overlapping** matches are returned?
- Empty pattern either rejected or given the `N+1`-boundary convention?
- Code returns **start positions** under **0-based** conventions?
- Offset unit clearly stated: bytes, UTF-16 units, Unicode code points, or graphemes?
- `pi` built **once** from the pattern, never rebuilt per chunk?
- `j` and `processed` **persisted across `feed` calls**?
- After a match, uses `j=pi[m−1]` rather than `j=0`?
- Global offset computed from total code points consumed, not chunk-local indices?
- Empty chunks leave state unchanged and emit no false matches?
- Supports patterns spanning **more than two consecutive chunks**?
- For UTF-16 `String`/`Reader`, surrogate pairs split across chunks are reassembled properly?
- `finish()` catches dangling high surrogates and rejects further `feed` after EOF?
- For UTF-8 bytes, a stateful decoder persists across reads?
- If Unicode normalization/case folding is required, **chunk boundaries and offset mapping** are handled properly?
- Callers consume outputs incrementally instead of accumulating unbounded `List`s?
- In multi-stream/multithreaded apps, each stream has isolated matcher state?
- On reconnect/retry, source position and matcher state are checkpointed consistently?
- Tested overlaps, pattern longer than stream, empty chunks, split emoji, and absent patterns?
- Cross-checked against a **brute-force oracle on the full concatenated text** for small inputs?
- Tested random chunk splits confirming identical outputs?
- Analyzed O(N+m) time, O(m) state space, and output costs?
- Clearly contrasted KMP for one pattern, rolling hash for window checks, and Aho–Corasick for multiple patterns?

**Conclusion:** when searching for a literal pattern on streaming data, chunk size does not matter—what matters is **preserving exact matching state across chunk boundaries**. KMP preprocesses the pattern into `pi`, updates `matched` for each incoming code point, emits `processed−m` upon completion, and resets to `pi[m−1]` to preserve overlapping occurrences. Streams can be arbitrarily long while the matcher uses only **O(m) space** and **O(N+m) time** across `N` received code points (excluding external storage of all outputs). On real-world text, clearly specify UTF-8/UTF-16 encoding, offset units, split Unicode handling, normalization, error policies, EOF, and delivery guarantees—the exact conditions ensuring an algorithm correct on complete strings stays **correct online**.
