# Wildcard Pattern Matching and Pattern Semantics

**Wildcard matching** is the problem of determining whether a text string matches a **pattern** containing special symbols. It is a classic example of **sequence dynamic programming** (*sequence DP*): the matching result for two prefixes is derived from the matching results of shorter prefixes.

The most important step is **precisely defining pattern semantics before writing the algorithm**. The symbol **?** can mean "exactly one character" and **\*** can mean "zero or more characters"; yet in different pattern languages, those same symbols can carry completely different meanings. Only after locking down those rules do we design the state transition recurrence, choose computation order, prove correctness, and test the Java code.

This lesson adopts a **simple, full-string wildcard matching** contract. It is **not** Java's *regular expression (regex)* syntax, has no built-in escape syntax, and has no special directory-separator rules. To avoid ambiguity with emojis and supplementary Unicode characters, the Java 17+ examples define "one character" as a **Unicode code point**, rather than a UTF-16 `char` unit.

## 1. Lock Down Semantics Before Solving

Given a `text` and a `pattern`, we define three kinds of pattern components:

| Pattern component | Meaning in this lesson | Text characters matched |
|---|---|---|
| Ordinary character, e.g., `a`, `.`, `[` | Must match that **exact** character | **Exactly 1** |
| `?` | Matches **any single** Unicode code point | **Exactly 1** |
| `*` | Matches **any sequence** of Unicode code points, including empty | **0 or more** |

A pattern matches **only when the entire pattern accounts for the entire text string**, not merely finding a matching substring in the middle.

**Examples of interpretation:**

- `a?c` matches `abc`, `axc`, but **not** `ac`, because `?` cannot match the empty string.
- `a*c` matches `ac` (asterisk matches empty), `abc`, `abbbc`.
- `*.txt` matches `file.txt` but not `file.TXT` when case sensitivity is preserved.
- `*` matches even the empty string `""`.
- `*?*` requires **at least one character**, because the two asterisks can match empty while `?` cannot.
- Empty pattern `""` matches only empty text.
- `abc` does not match `xabc` or `abcd` because the problem requires **full** matching.

**A pattern symbol does not automatically "eat" everything.** For example, `a*c` against `abbbc`: `*` can match `bbb` so the remaining `c` matches; you cannot blindly let `*` consume to the end and declare failure. DP systematically considers all valid splits.

### Other assumptions that must be stated explicitly

In this lesson:

1. **Case-sensitive:** `A` differs from `a`; no automatic string normalization.
2. **Full string, not substring search:** must consume both `text` and `pattern` completely.
3. **Slash is an ordinary character:** `*` can match `/` in `a/b`. This is **not** an OS path-globbing rule.
4. **No escape syntax:** `*` and `?` are always operators. Backslash `\` is treated as an ordinary character and does not turn `\*` into a literal asterisk.
5. **Character unit is Unicode code point:** `?` matches one code point, which Java may represent as one or two UTF-16 `char` units.
6. **No automatic Unicode normalization:** two visually identical strings with different code point representations may fail to match.

If an actual problem requires `*` **not** to cross `/`, supports escaping, uses case-insensitive matching, or asks for **substring search**, you must update the specification and algorithm accordingly. Do not keep the exact same solution and assume it satisfies new semantics.

## 2. Distinguishing Simple Wildcards, Globs, and Regex

Avoid a common source of confusion: `?` and `*` **do not share the same meaning across all pattern systems**.

| Syntax | Typical meaning |
|---|---|
| Lesson wildcard: `?` | Any **single** code point |
| Lesson wildcard: `*` | Any **0 or more** code points |
| Java Regex: `.` | One character per regex dot rules and line mode |
| Java Regex: `.*` | Repeat `.` symbol 0 or more times |
| Java Regex: `x?` | Preceding item **`x`** is optional |
| Java Regex: `x*` | Repeat preceding item **`x`** 0 or more times |

For instance, wildcard `a*b` allows **any character sequence** between `a` and `b`. In regex, `a*b` allows repeating the **letter `a`** followed by `b`; those are two distinct pattern languages.

Java's `String.matches(...)` takes a **regex**, not the wildcard of this lesson. Do not call `"abc".matches("a*c")` and treat it as a test of wildcard `a*c`: regex `a*c` refers to repeated `'a'`s, not an arbitrary character sequence.

Filename/path **globs** also lack a universal standard: different APIs handle `*`, `**`, `/`, `\`, or leading dots according to their own rules. The pattern here is a **small language defined by the problem**, without automatically inheriting behaviors of `PathMatcher`, shells, or regex.

## 3. Two-Prefix DP State Definition

Let:

- \(T\) be the code point sequence of the text, of length \(n\).
- \(P\) be the code point sequence of the pattern, of length \(m\).
- \(dp[i][j]\) be **true** if the **first `i` code points of `T`** match the entire **first `j` code points of `P`**, and **false** otherwise.

Indices:

\[
0\le i\le n,\qquad 0\le j\le m.
\]

We use \(T[i-1]\) and \(P[j-1]\) for the last characters of non-empty prefixes. The answer to return is:

\[
\boxed{dp[n][m]}.
\]

This definition is especially helpful because it lets empty prefixes \(i=0\) or \(j=0\) appear naturally in the table, avoiding tricky boundary conditions.

### Base states

Two empty prefixes always match:

\[
dp[0][0]=true.
\]

An empty pattern **does not** match non-empty text:

\[
dp[i][0]=false\qquad(i>0).
\]

Empty text can match only a pattern consisting **solely of asterisks** (each choosing to match empty). Thus:

\[
dp[0][j]=
\begin{cases}
dp[0][j-1], & P[j-1]=*,\\
false, & \text{otherwise}.
\end{cases}
\quad(j>0).
\]

Therefore:

~~~text
text = ""
pattern = ""       -> true
pattern = "*"      -> true
pattern = "**"     -> true
pattern = "*?*"    -> false
pattern = "a*"     -> false
~~~

**Do not initialize all of row 0 to `true`.** Only pattern prefixes made entirely of `*` match empty text. Specifically, `?` always demands one code point, so `dp[0][j]` must be `false` once the pattern contains `?` or any unconsumed ordinary character.

## 4. State Transition Formula by Last Pattern Symbol

Suppose \(i>0,j>0\). Examine the last code point \(p=P[j-1]\) of the pattern prefix.

### Case 1: `p` is an ordinary character

It must equal the last code point of the text prefix, and the two remaining prefixes must match:

\[
dp[i][j]
=
(T[i-1]=p)\land dp[i-1][j-1].
\]

For instance, `abc` matches `abc` because the last `c` matches and prefixes `ab` match `ab`. Conversely, `abx` cannot match `abc` since the last characters differ.

### Case 2: `p` is question mark `?`

The question mark stands for **any single** code point. After consuming the last code point of the text, the two preceding prefixes must match:

\[
dp[i][j]=dp[i-1][j-1].
\]

No value comparison on \(T[i-1]\) is needed because `?` accepts any code point. However, \(i=0\) was handled separately: `?` does **not** match empty.

### Case 3: `p` is asterisk `*`

The asterisk accepts an empty string **or** a non-empty string. There are two possibilities:

1. **`*` matches 0 characters:** drop the last `*` of the pattern, keeping `i` unchanged. The state to check is \(dp[i][j-1]\).
2. **`*` matches at least 1 character:** let `*` consume the last code point of the text while **keeping `*`** in the pattern so it can also match earlier code points. The state to check is \(dp[i-1][j]\).

Hence:

\[
\boxed{dp[i][j]=dp[i][j-1]\lor dp[i-1][j]\quad\text{when }P[j-1]=*.}
\]

This is the most crucial point of the algorithm. Branch **`dp[i][j-1]`** corresponds to `*` consuming empty; branch **`dp[i-1][j]`** corresponds to `*` consuming one more code point. Use **OR** because only one valid split needs to exist for the whole string to match.

**Very common mistake:** writing `dp[i-1][j-1]` for `*`, restricting `*` to matching one character just like `?`. Another mistake is using only `dp[i-1][j]`, preventing `*` from matching empty. Both violate the contract in Section 1.

### Summary of transitions

For \(i,j>0\):

\[
dp[i][j]=
\begin{cases}
dp[i][j-1]\lor dp[i-1][j], & P[j-1]=*,\\
dp[i-1][j-1], & P[j-1]=?,\\
dp[i-1][j-1]\land(T[i-1]=P[j-1]), & \text{ordinary character}.
\end{cases}
\]

Looking at the dependent states:

- **Above:** \(dp[i-1][j]\).
- **Left:** \(dp[i][j-1]\).
- **Top-left diagonal:** \(dp[i-1][j-1]\).

Thus when iterating **row `i` ascending and column `j` ascending**, every required state is already computed. This is a direct example of **choosing evaluation order from the dependency relation** in sequence DP.

## 5. Table Trace: Text `"ab"`, Pattern `"a*"`

Let rows correspond to prefixes of `text="ab"`, and columns to prefixes of `pattern="a*"`.

| Text prefix \ Pattern prefix | `""` | `"a"` | `"a*"` |
|---|---|---|---|
| `""` | **T** | F | F |
| `"a"` | F | **T** | **T** |
| `"ab"` | F | F | **T** |

Notable cells explained:

- **`dp[0][0]=true`**: two empty prefixes match.
- **`dp[0][1]=false`**: `'a'` cannot match empty text.
- **`dp[0][2]=false`**: even though the pattern ends in `*`, the prefix before it is `'a'`, so `*` alone cannot match empty.
- **`dp[1][1]=true`**: `'a'` matches `'a'` exactly.
- **`dp[1][2]=true`**: `*` matches empty, since \(dp[1][1]=true\).
- **`dp[2][1]=false`**: pattern `"a"` alone cannot consume all of `"ab"`.
- **`dp[2][2]=true`**: `*` matches `'b'` as well, since \(dp[1][2]=true\).

Thus `"ab"` matches `"a*"`. Changing the pattern to `"a?"`, `"ab"` still matches while `"a"` does **not**, because `?` cannot be empty.

### Consecutive asterisks and multiple matching ways

Two adjacent asterisks **have the same semantics as a single asterisk** in this contract, since both accept any sequence of arbitrary length:

~~~text
"*"       ~ "**"
"a*b"     ~ "a**b"
"**?**"   ~ "*?*"
~~~

Here `~` denotes **two patterns accepting the exact same set of texts**, not an operator in the pattern language. You can **collapse consecutive `*`s** into a single `*` to shorten the pattern before running DP; that is an optional optimization, not a correctness requirement.

A pattern can have **multiple ways of partitioning characters** among asterisks. DP only needs to return `true`/`false`, so it does not have to decide which asterisk "greedily" consumes the most or fewest characters. If a task requires **extracting the substring matched by each asterisk**, you must add a tie-breaking policy and reconstruction data; it cannot be deduced uniquely from a boolean result.

## 6. Proof That DP Matches the Pattern Semantics

We prove by induction on \(i+j\) that **`dp[i][j]` is true if and only if the text prefix of length `i` matches the pattern prefix of length `j`**.

**Base cases.** When `i=j=0`, two empty strings match. When `j=0` and `i>0`, the pattern has nothing to consume the text, so no match. When `i=0`, only `*`s can consume empty; the rule \(dp[0][j]=dp[0][j-1]\) for `*` and `false` otherwise covers every case accurately.

**Inductive step.** Assume all states with smaller index sum are accurate. For `i,j>0`:

- If the last pattern symbol is ordinary character `c`, a full match exists **if and only if** the last text character equals `c` **and** the two preceding prefixes match. That is the diagonal transition.
- If the last pattern symbol is `?`, it must consume exactly the last code point of the text; the preceding parts must match. That is the diagonal transition without comparing `c`.
- If the last pattern symbol is `*`, in any valid match, that final `*` either consumes **0** code points (drop `*`, keep text) or consumes **at least 1** code point (drop the last text code point, keep `*`). Those two possibilities are exactly the left and above states. Conversely, if either of those states is true, we can always extend it to a valid match of the current two prefixes.

Thus the DP formula covers **if and only if** what the pattern permits. Consequently `dp[n][m]` is the exact answer for **full-string matching**.

One detail to notice: the `*` transition's dependency **`dp[i][j-1]`** sits to the left in the same row, while **`dp[i-1][j]`** sits in the previous row; both have smaller index sums. Therefore iterating **rows ascending, columns ascending** has no cyclic dependencies, and bottom-up code finishes all states cleanly.

## 7. Complexity and State Space Size

Let \(n\) be the number of **Unicode code points** in the text and \(m\) be the number of **Unicode code points** in the pattern.

The DP table has **`(n+1)(m+1)`** cells. Each cell is computed using at most two prior states, equality checks, and OR/AND, all taking `O(1)`. Hence:

\[
T(n,m)=O((n+1)(m+1)).
\]

Usually written simply as **`O(nm)`** when both `n` and `m` are positive. **Memory for the 2D table** is \(O((n+1)(m+1))\).

Cases `n=0` or `m=0` are already covered accurately in the full formula; do not mechanically read `O(nm)` to infer the algorithm takes zero time when one input is empty.

If strings span tens of thousands of code points, a 2D table can be too large even though the recurrence is correct. We can **compress memory down to a single row**, since only the previous row and the already-computed prefix of the current row are needed. The next section explains how to preserve dependencies when doing so.

**Java Unicode preprocessing note:** converting a `String` to an `int[]` code point array via `codePoints().toArray()` also takes `O(n)` or `O(m)` time and memory. Hence an implementation using code point arrays allocates an extra `O(n+m)` memory beyond the DP table; account for this when assessing memory. The rolling code uses **`O(m)` for boolean state**, while the program as a whole still holds both `O(n+m)` code point arrays.

## 8. Compressing 2D DP Down to a Single Row

Look at a cell:

\[
dp[i][j]\leftarrow dp[i][j-1],\ dp[i-1][j],\ dp[i-1][j-1].
\]

We can maintain a single array `row[j]`, initialized to represent **row `i=0`**. As we advance to the `i`-th text character, iterate **`j` ascending** from 1 to `m`.

At the moment `row[j]` is updated:

- `row[j]` **before update** is \(dp[i-1][j]\) – the value **above**.
- `row[j-1]` **already updated** is \(dp[i][j-1]\) – the value **to the left**.
- A variable `previousDiagonal` holds \(dp[i-1][j-1]\) – the **top-left diagonal** value saved earlier.

Compressed algorithm:

~~~text
row[0] = true
for j = 1..m:
    row[j] = (pattern[j-1] is '*') AND row[j-1]

for i = 1..n:
    previousDiagonal = row[0]   // dp[i-1][0]
    row[0] = false              // dp[i][0], since text is now non-empty

    for j = 1..m:               // MUST ITERATE j ASCENDING
        above = row[j]          // dp[i-1][j], not yet overwritten

        if pattern[j-1] is '*':
            row[j] = row[j-1] OR above
        else if pattern[j-1] is '?':
            row[j] = previousDiagonal
        else:
            row[j] = previousDiagonal
                     AND (text[i-1] == pattern[j-1])

        previousDiagonal = above

return row[m]
~~~

Setting `previousDiagonal = above` **after** computing the current cell makes it hold \(dp[i-1][j]\), which is the diagonal for the next column `j+1`.

**Why iterate `j` ascending?** For `*`, `row[j-1]` must be the **current row's** state \(dp[i][j-1]\). If iterated descending, it would still be the previous row's state, breaking the transition. For `?` and ordinary characters, saving the diagonal from the previous row before overwriting `row[j]` is essential.

This is a core lesson of **space-compressed sequence DP**: do not merely pick loop directions that look neat on indices—verify the **layer version of every state** before and after each update.

## 9. Java 17+: Two DP Approaches for the Same Semantics

The program below implements both simultaneously:

- **`matches2D`:** 2D boolean table, following the recurrence directly.
- **`matchesRolling`:** 1D boolean array, tracking the diagonal variable.

Both share the same contract: `?` matches one **Unicode code point**, `*` matches zero or more code points; all other characters are ordinary literals; **full-string** matching; case-sensitive; **no escaping supported**. Null inputs are rejected.

Save file **WildcardDpDemo.java**:

~~~java
import java.util.Objects;

public class WildcardDpDemo {
    static boolean matches2D(String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int[] t = text.codePoints().toArray();
        int[] p = pattern.codePoints().toArray();
        int n = t.length;
        int m = p.length;

        boolean[][] dp = new boolean[n + 1][m + 1];
        dp[0][0] = true;

        // Empty text matches only a prefix made entirely of '*'.
        for (int j = 1; j <= m; j++) {
            dp[0][j] = p[j - 1] == '*' && dp[0][j - 1];
        }

        for (int i = 1; i <= n; i++) {
            for (int j = 1; j <= m; j++) {
                int token = p[j - 1];
                if (token == '*') {
                    // '*' consumes nothing, or one/more code points.
                    dp[i][j] = dp[i][j - 1] || dp[i - 1][j];
                } else if (token == '?') {
                    // Exactly one code point.
                    dp[i][j] = dp[i - 1][j - 1];
                } else {
                    dp[i][j] = (t[i - 1] == token)
                        && dp[i - 1][j - 1];
                }
            }
        }
        return dp[n][m];
    }

    static boolean matchesRolling(String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int[] t = text.codePoints().toArray();
        int[] p = pattern.codePoints().toArray();
        int m = p.length;

        boolean[] row = new boolean[m + 1];
        row[0] = true;

        for (int j = 1; j <= m; j++) {
            row[j] = p[j - 1] == '*' && row[j - 1];
        }

        for (int i = 1; i <= t.length; i++) {
            boolean previousDiagonal = row[0];
            row[0] = false;

            for (int j = 1; j <= m; j++) {
                boolean above = row[j]; // old dp[i-1][j]
                int token = p[j - 1];

                if (token == '*') {
                    // Left is current row; above is previous row.
                    row[j] = row[j - 1] || above;
                } else {
                    row[j] = previousDiagonal
                        && (token == '?' || token == t[i - 1]);
                }
                previousDiagonal = above;
            }
        }
        return row[m];
    }

    public static void main(String[] args) {
        String[][] examples = {
            {"", ""},
            {"", "*"},
            {"", "**"},
            {"", "?"},
            {"a", ""},
            {"abc", "a?c"},
            {"ac", "a*c"},
            {"abbbc", "a*c"},
            {"abc", "a*d"},
            {"file.txt", "*.txt"},
            {"file.txt", "*.TXT"},
            {"猫😊", "??"},
            {"a/b", "a*b"},
            {"abc", "*?*"},
            {"", "*?*"},
            {"abc", "a*c?"},
            {"abc", ".*"}
        };

        for (String[] sample : examples) {
            String text = sample[0];
            String pattern = sample[1];
            boolean byTable = matches2D(text, pattern);
            boolean byRolling = matchesRolling(text, pattern);
            if (byTable != byRolling) {
                throw new AssertionError("DP implementations disagree");
            }
            System.out.println("\"" + text + "\" ~ \""
                + pattern + "\" = " + byTable);
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac WildcardDpDemo.java
java WildcardDpDemo
~~~

**Exact stdout:**

~~~text
"" ~ "" = true
"" ~ "*" = true
"" ~ "**" = true
"" ~ "?" = false
"a" ~ "" = false
"abc" ~ "a?c" = true
"ac" ~ "a*c" = true
"abbbc" ~ "a*c" = true
"abc" ~ "a*d" = false
"file.txt" ~ "*.txt" = true
"file.txt" ~ "*.TXT" = false
"猫😊" ~ "??" = true
"a/b" ~ "a*b" = true
"abc" ~ "*?*" = true
"" ~ "*?*" = false
"abc" ~ "a*c?" = false
"abc" ~ ".*" = false
~~~

### Interpreting the output and common misunderstandings

- **`"" ~ "**"` is true:** both asterisks choose to match empty.
- **`"ac" ~ "a*c"` is true:** the asterisk can match **0** code points, so `a` adjacent to `c` is valid.
- **`"abbbc" ~ "a*c"` is true:** the asterisk can match all three `b`s.
- **`"file.txt" ~ "*.TXT"` is false:** the example does not enable case-insensitive matching.
- **`"猫😊" ~ "??"` is true:** the string consists of two Unicode code points (character `猫` and emoji `😊`). An approach using UTF-16 `char` would count the emoji as two units and produce a different result; this code commits to code points as the unit.
- **`"a/b" ~ "a*b"` is true:** `*` matches the slash because this lesson has **no path-separator splitting rule**.
- **`"abc" ~ ".*"` is false:** the dot is an ordinary literal character in this wildcard syntax, not a regex dot.
- **`"abc" ~ "a*c?"` is false:** after matching `c` to the pattern's `c`, `?` still needs one more code point while the text has run out.

The program does not mutate inputs. Both implementations are cross-checked against each other on every example: if they disagree, the program throws `AssertionError` rather than silently printing a wrong value. In real test suites, still **cross-check against an independent oracle** or exhaustive short-string tests, since two implementations can share a design bug if semantics were misunderstood.

## 10. Testing Edge Cases Against Semantics

| Text | Pattern | Match? | Reason |
|---|---|---|---|
| `""` | `""` | True | Both strings empty |
| `""` | `"***"` | True | All asterisks match empty |
| `""` | `"?*"` | False | `?` needs one character |
| `"a"` | `"*"` | True | `*` matches one character |
| `"abc"` | `"a?c"` | True | `?` matches `b` |
| `"ac"` | `"a?c"` | False | Missing one character for `?` |
| `"ac"` | `"a*c"` | True | `*` matches empty |
| `"abbbc"` | `"a*c"` | True | `*` matches `bbb` |
| `"abc"` | `"a*d"` | False | Trailing `d` mismatches |
| `"abc"` | `"abc*"` | True | Trailing `*` matches empty |
| `"abc"` | `"*bc"` | True | Leading `*` matches `a` |
| `"xabc"` | `"abc"` | False | Matches only a suffix, not full string |
| `"abcx"` | `"abc"` | False | Unconsumed trailing `x` |
| `"aaa"` | `"a*a"` | True | `*` matches one `a` |
| `"aba"` | `"a*a"` | True | `*` matches `b` |
| `"😊"` | `"?"` | True | Emoji is one code point |
| `"😊"` | `"??"` | False | Only one code point |
| `"a/b"` | `"a*b"` | True | `*` can match `/` in this contract |

A good test suite includes: empty pattern, empty text, multiple consecutive `*`s, `*` at start/end/middle, multiple `?`s, case-sensitivity checks, Unicode, and cases that **match only a substring**.

### A Unicode distinction worth knowing

In Java, `String.length()` counts **UTF-16 code units**, not Unicode code points or user-perceived "characters" (*grapheme clusters*). Emoji 😊 takes **two** `char` units yet **one** code point. Thus `?` by code point matches 😊.

On the other hand, a visible character can span **multiple code points**. For example, `e` + combining acute accent takes two code points while rendering like **é**. If `?` is meant to mean "one user-perceived grapheme cluster", `codePoints()` is **not enough**: segment graphemes using Unicode segmentation rules and consider normalization. This lesson **explicitly chooses code points**, rather than pretending all notions of "character" are identical.

## 11. Why Can't Simple Greedy Search Be Used?

A natural impulse upon seeing `*` is to let it match **as many characters as possible** and then match the remainder. That can fail even when a valid match exists.

Example:

~~~text
text    = "abbbc"
pattern = "a*c"
~~~

If `*` immediately consumes all of `bbbc`, the pattern still has `c` left while the text is exhausted, causing a false failure. The right match lets `*` consume `bbb` and leaves the final `c` for the pattern's `c`.

There are **greedy-with-backtracking** algorithms (*greedy with remembered star*) that solve this simple wildcard problem in less memory, yet you cannot assume every variant runs in `O(n+m)` worst-case time. Backtracking behavior on adversarial inputs must be analyzed carefully.

DP prioritizes **easily verifiable correctness**: every prefix pair is evaluated at most once without guessing how many characters `*` should consume. When only yes/no is needed, rolling DP uses little state space; when tracing the match split is needed, the 2D table can be handier.

### Top-down with memoization is also valid

You can define `match(i,j)` answering whether the **two suffixes** starting at `i` and `j` match:

- If `j` reaches the end of the pattern, true only if `i` also reaches the end of the text.
- If the current symbol is `*`, try **skipping `*`** or **consuming one character and keeping `*`**.
- If `?` or a matching ordinary character, advance `i+1, j+1` together.

Memoizing each `(i,j)` avoids re-solving identical branches, bounding states to **`O((n+1)(m+1))`**. Still, recursion can grow deep and cause `StackOverflowError` on long texts; bottom-up or rolling DP is better when stack depth matters. With top-down, ensure every call transitions to a strictly advancing index pair rather than calling the same state again.

## 12. Specification Extensions: Escaping, Substring Search, and Path Globs

The requirements below **differ** from the problem implemented above; if an actual problem needs them, add dedicated semantics and tests.

### 12.1. Matching literal `*` or `?`

The current pattern language **has no escaping**: `*` and `?` are always operators. To match a **literal asterisk**, you can design an escape syntax, e.g., a preceding backslash turns `*` into a literal character.

In that case, **tokenize the pattern before running DP**, such as:

~~~text
LITERAL('*')
LITERAL('?')
ANY_ONE
ANY_MANY
LITERAL('a')
~~~

Each token carries its own **type**, not just a code point. A `LITERAL('*')` token must then be treated like an ordinary character despite sharing the asterisk glyph. Specify escaping of backslashes, trailing backslashes at the end of a pattern, and invalid escape sequences. Never simply strip `\` and then treat the following `*` as a wildcard.

### 12.2. Searching for a pattern as any substring

Matching the **entire** text against a pattern differs from "does there exist a substring matching the pattern?".

For example, text `"xabcx"` and pattern `"abc"`:

- **Full match:** `false`.
- **Substring search:** `true`, since the substring from code point index 1 to 3 matches.

You can design DP for substring search, use an appropriate search algorithm, or wrap the pattern with asterisks **if the contract lets `*` match every character**. That wrapping trick is not automatic when using regex or path globs.

### 12.3. Matching paths with separators

Some path globs use `*` to match characters **within a single path segment** while `**` matches across segments. In this lesson both `*` and `**` match any code point sequence, including `/`. Hence:

~~~text
text = "a/b"
pattern = "a*b"
result = true
~~~

If used in a filesystem, define separators, absolute/relative paths, case sensitivity, escaping, and directory structure explicitly; do not reuse the function above unchanged without updating the contract.

### 12.4. Unicode normalization or case-insensitive matching

Two strings can look alike yet have different Unicode representations (e.g., precomposed code point vs. letter plus combining mark). If the application considers them equivalent, state the normalization rule and apply it consistently to **both text and literal parts of the pattern** without altering wildcard meanings; note that Unicode case folding/normalization can change code point counts. Do not apply a string transform and assume all `?` rules stay unchanged without checking its effect on the matching unit.

## 13. Practical Cost and Implementation Choices

| Solution | Time | DP state memory | Pros / limits |
|---|---|---|---|
| 2D DP | O((n+1)(m+1)) | **O((n+1)(m+1))** | Clear, easy to trace and prove |
| 1D DP | O((n+1)(m+1)) | **O(m+1)** | Good for true/false; requires careful old/new row tracking |
| Top-down + memo | O((n+1)(m+1)) states | O(nm) cache + stack | Visits only needed states, but risks deep stack |
| Greedy with remembered star | Implementation-dependent; analyze separately | Can use O(1) state vars | Useful under tiny memory, yet easy to get wrong on backtracking |

The DP approaches above also allocate `int[]` code point arrays taking **`O(n+m)`** in the Java example; the DP state memory column **excludes** Unicode conversion arrays. To save more memory, you can iterate directly over text/pattern while carefully preserving code point access, index invariants, and UTF-16 handling.

You can optimize further by **collapsing consecutive `*`s** beforehand, or rejecting early when the pattern has more non-`*` tokens than text code points: each non-`*` token consumes one code point, so if that count exceeds `n`, a match is impossible. These optimizations **preserve semantics** under the chosen contract, though they are not required for basic correctness.

Do not judge "DP is slow" solely from Java `String` length: **code point** count can differ from `String.length()`, and state count depends on `n,m` under the chosen unit. For very large inputs, estimate `(n+1)(m+1)` before allocating a 2D table.

## 14. Common Mistakes

1. **Not defining `?` and `*`** and implicitly assuming different regex, glob, or shell conventions.
2. **Using Java's `String.matches(pattern)`** for simple wildcards expecting `*` to match anything: `String.matches` expects regex.
3. **Forgetting full-string matching:** returning `true` when only a substring matches.
4. **Letting `?` match empty:** breaks patterns like `?*` on empty text.
5. **Forcing `*` to match at least one character:** makes `ac` fail against `a*c`.
6. **Writing `*` transition as diagonal only:** makes `*` behave like `?`, unable to match multiple characters.
7. **Trying only the `*`-consumes-one branch** while forgetting the `*`-consumes-zero branch.
8. **Using AND instead of OR for the two `*` branches:** demands both splits succeed simultaneously when only one is needed.
9. **Wrong initialization of `dp[0][j]`:** only pattern prefixes consisting solely of `*` match empty text.
10. **Initializing `dp[i][0]` to `true` for `i>0`:** lets an empty pattern match non-empty text.
11. **Confusing prefix indices with character indices:** `dp[i][j]` reads `T[i-1]`, `P[j-1]` in non-empty transitions.
12. **Iterating rolling DP columns descending:** `*` needs the **left value on the current row**, not the previous row.
13. **Overwriting `dp[j]` before saving diagonal:** loses `dp[i-1][j]` needed for the next column.
14. **Assuming Java `char` is always one Unicode code point:** supplementary emojis can be UTF-16 surrogate pairs.
15. **Confusing code points with visible graphemes:** a base letter with combining mark can span multiple code points.
16. **Assuming escaping or path separators work automatically:** unless defined in the pattern language, those rules do not exist.
17. **Not testing substring-only matches:** e.g. `"xabc"` against `"abc"` must be `false` in full matching.
18. **Claiming `O(n+m)` time for two-prefix DP:** state pairs scale up to `(n+1)(m+1)`.
19. **Not checking null inputs:** causes confusing errors or silently violates contract.
20. **Mixing un-specified features** (regex groups, escapes, brackets, case folding) so the transitions no longer match the proven semantics.

## 15. Self-Check Exercises

**Exercise 1 — Asterisk matching empty.** Does text `"ac"` match pattern `"a*c"`? In the DP table, which branch is taken for `*`?

*Answer:* **Yes.** The asterisk consumes **0** code points, using the drop-asterisk branch `dp[i][j-1]` at the appropriate step.

**Exercise 2 — Question mark requires one character.** Does `"*?*"` match the empty string? Does it match `"x"`?

*Answer:* **Does not** match empty, because `?` requires one code point. **Does** match `"x"`, because both asterisks match empty and `?` matches `x`.

**Exercise 3 — Asterisk formula.** Explain the two states used when the last pattern token is `*`.

*Answer:* **`dp[i][j-1]`** is the case where `*` consumes 0 characters; **`dp[i-1][j]`** is the case where `*` consumes at least the last text character and stays available to consume more. Both branches combine with **OR**.

**Exercise 4 — Table traversal.** Why is iterating `i` ascending, `j` ascending a valid order for computing the DP table?

*Answer:* Each cell depends only on **above**, **left**, or **top-left diagonal**, all of which are completed before reaching the current cell in that order.

**Exercise 5 — Row compression.** In rolling DP, right before updating `row[j]` on row `i`, what are the three values corresponding to above, left, and diagonal?

*Answer:* **Above** is old `row[j]`; **left** is newly updated `row[j-1]`; **diagonal** is `previousDiagonal` holding the previous row's value at column `j-1`. After updating, store old `row[j]` into `previousDiagonal` for the next step.

**Exercise 6 — Regex vs. wildcard.** Does `"abc"` match wildcard `".*"` under this lesson's contract? Why does it differ from regex?

*Answer:* **No.** The wildcard dot here is a literal character, so a text must begin with a dot to match that pattern. In regex, `.` has a different special meaning.

**Exercise 7 — Unicode.** Why does `"😊"` match `"?"` with the Java code in this lesson, even though the emoji's `String.length()` is 2?

*Answer:* The code converts `String` to **Unicode code points** before DP; `😊` is one code point though represented in Java by two UTF-16 `char` units. `?` under this contract asks for one **code point**, not one `char` unit.

**Exercise 8 — Designing escaping.** If patterns must match literal asterisks, can you keep recognizing `*` as-is inside DP?

*Answer:* **No.** You must add escape syntax or tokenize the pattern to distinguish **`LITERAL('*')`** from operator **`ANY_MANY`**. Each token is then handled according to its own semantics.

**Key Takeaway:** Start with the **pattern language specification**, not with loops. For full-match wildcard `?` = one code point, `*` = zero or more code points, define **`dp[i][j]` = prefixes of length `i` and `j` match**. Ordinary characters and `?` depend on the diagonal cell; `*` depends on **left OR above**. Compute the table **row ascending, column ascending** to respect dependencies; you can compress to one row if tracking above/left/diagonal properly. Correctness comes from **keeping pattern semantics and state transitions consistent**.
