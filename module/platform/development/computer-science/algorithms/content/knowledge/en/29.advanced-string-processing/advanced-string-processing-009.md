# Manacher's Algorithm for Palindromic Substrings

A **palindromic substring** is a contiguous slice of a string that reads the same from left to right as from right to left. For example, `"aba"`, `"abba"`, and `"racecar"` are palindromes; `"abca"` is not a palindrome because its two inner characters mismatch.

If you only ask whether a single specific slice is a palindrome, two pointers moving inward from both ends take O(slice length) time. However, when you need the **longest palindromic substring**, **count all palindromic substrings**, or test many slices on the same string, testing each slice individually is slow. **Manacher's algorithm** computes palindrome radii around **every center** in **O(n) time**, where n is the string length.

Rather than constructing a transformed string with separator characters, this lesson adopts the **two-radius-arrays** version:

- `odd[i]` (also called `d1[i]`): the **odd** palindrome radius centered at character i, **including the center character itself**.
- `even[i]` (also called `d2[i]`): the number of symmetric **even** pairs around the gap immediately **before** character i.

From these two arrays we obtain the **longest palindromic substring**, the **total number of palindromic substring occurrences**, and **O(1)** answers to **“is slice `[L,R)` a palindrome?”** after O(n) preprocessing.

This lesson progresses from definitions, O(n²) expand-around-center, reusing symmetry via the **mirror center** in Manacher, off-by-one boundary formulas, the O(n) proof, **standalone Java 17+** code, sample outputs, Unicode/UTF-16 considerations, brute-force verification, and practice questions.

## 1. Palindrome Definition and Problem Statement

Given a string S of n character units, indexed `0` to `n−1`. A slice `S[L,R)` uses **half-open** convention: it contains positions `L,L+1,...,R−1` and has length:

\[
len=R-L.
\]

This slice is a palindrome if:

\[
\boxed{\forall k\in[0,\lfloor len/2\rfloor):
S[L+k]=S[R-1-k].}
\]

Characters at opposite ends are compared symmetrically around the center. If any pair differs, the slice is not a palindrome.

Examples for `S="abacaba"`:

- `S[0,7)="abacaba"`: palindrome, length 7.
- `S[1,6)="bacab"`: palindrome, length 5.
- `S[2,5)="aca"`: palindrome, length 3.
- `S[0,4)="abac"`: not a palindrome.
- `S[0,0)=""`: by mathematical convention, the empty slice is a palindrome; however, when **counting palindromic occurrences**, we normally count only **nonempty** slices.

Three tasks are frequently conflated despite producing different outputs:

1. **Longest palindromic substring:** find a palindromic slice of maximum length. On ties, we can pick the one starting **earliest**.
2. **Count palindromic substrings:** count **all occurrences** of nonempty palindromic slices, including identical contents at different positions.
3. **Palindrome range query:** after preprocessing S, test whether a specific slice `[L,R)` is a palindrome.

Manacher solves all three tasks from the same two radius arrays. It **does not directly compute the number of distinct palindromic contents**: counting distinct palindromic substrings requires deduplication mechanisms such as a palindromic tree (eertree) or other suitable structures.

## 2. Two Types of Palindrome Centers: Odd and Even

A palindrome can have:

- **Odd length:** centered at **one character**. E.g., `"aba"`, centered at `'b'`.
- **Even length:** centered at the **gap between two characters**. E.g., `"abba"`, centered at the gap between the two `'b'`s.

Checking only character centers misses every even-length palindrome.

### Odd Radius odd[i]

Define `odd[i]` as the **maximum radius** of symmetry centered at character i, **including radius 1 for the center character itself**:

\[
\boxed{
odd[i]=\max\{k\ge1\mid
S[i-k+1,i+k)\text{ is a palindrome}\}.
}
\]

Because a single character is always a palindrome with itself, for every valid i:

\[
odd[i]\ge1.
\]

Given `odd[i]=k`, the longest odd palindrome centered at i has:

\[
\boxed{L=i-k+1,\quad R=i+k,\quad len=2k-1}.
\]

Note that R is the **exclusive endpoint**. If inclusive endpoints are desired, they are `i-k+1` and `i+k-1`.

For example, `"abacaba"` has center `i=3` (`'c'`); the longest palindrome spans the entire string with `k=4`:

~~~text
S:       a b a c a b a
index:   0 1 2 3 4 5 6
                 ^
                i=3

odd[3]=4
L=3-4+1=0
R=3+4=7
length=2*4-1=7
~~~

### Even Radius even[i]

Define `even[i]` as the **number of symmetric character pairs** around the gap **between `i−1` and `i`**:

\[
\boxed{
even[i]=\max\{k\ge0\mid
S[i-k,i+k)\text{ is a palindrome}\}.
}
\]

If the two characters flanking the gap differ, `even[i]=0`: **there is no nonempty even palindrome** at that gap.

Given `even[i]=k>0`, the longest even palindrome has:

\[
\boxed{L=i-k,\quad R=i+k,\quad len=2k}.
\]

Example with `S="abba"`, the gap between the two `'b'`s is `i=2`:

~~~text
S:       a b | b a
index:   0 1 | 2 3
              ^
             i=2

even[2]=2
L=2-2=0
R=2+2=4
length=4
~~~

Indexing `even[i]` at the gap **before i** is a very common convention. If another source indexes the gap **after i**, query formulas shift. Do not mix conventions.

## 3. Three Complete Radius-Array Examples

### S = "abacaba"

~~~text
i:       0 1 2 3 4 5 6
S[i]:    a b a c a b a
odd:     1 2 1 4 1 2 1
even:    0 0 0 0 0 0 0
~~~

Explanation:

- Every character center forms a length-1 slice ⇒ `odd` is at least 1.
- At `i=1`, `"aba"` has length 3 ⇒ `odd[1]=2`.
- At `i=3`, `"abacaba"` has length 7 ⇒ `odd[3]=4`.
- No two adjacent characters match ⇒ `even` is all 0s.

### S = "abba"

~~~text
i:       0 1 2 3
S[i]:    a b b a
odd:     1 1 1 1
even:    0 0 2 0
~~~

Even center `i=2` has two symmetric pairs: `b-b` and `a-a`, so `even[2]=2` and the longest slice `"abba"` has length 4.

### S = "aaaa"

~~~text
i:       0 1 2 3
S[i]:    a a a a
odd:     1 2 2 1
even:    0 1 2 1
~~~

This string is particularly effective for catching off-by-one errors: **every nonempty contiguous slice is a palindrome**.

For n=4, the total number of nonempty slices is:

\[
1+2+3+4=10.
\]

Manacher must also count exactly 10; this simultaneously tests both `odd` and `even`.

## 4. Simple Approach: Expand Around Each Center in O(n²)

Before Manacher, understand **expand around center**.

For each odd center i:

~~~text
left=i, right=i
while left>=0 and right<n and S[left]==S[right]:
    record a palindrome
    left--
    right++
~~~

For each even center at gap i:

~~~text
left=i-1, right=i
while left>=0 and right<n and S[left]==S[right]:
    record a palindrome
    left--
    right++
~~~

There are n odd centers and `n−1` internal even gaps. When S consists of identical characters, each center can expand O(n) steps, giving:

\[
\boxed{O(n^2)\text{ worst-case time}.}
\]

If only testing whether a palindrome exists on small data, expand-around-center is good enough. If counting all palindromes for large n, it can perform billions of comparisons.

### The Problem with O(n²)

Consider `"aaaaaaaaaa..."`. When processing centers near the middle, the algorithm repeats many comparisons already proven symmetric when processing an earlier center. **Manacher reuses information from the mirror center** to skip redundant comparisons lying completely inside the rightmost known palindrome.

## 5. Manacher's Idea: The Rightmost Known Palindrome

Scan centers left to right while maintaining `[left,right]` with **both endpoints inclusive**—the palindrome reaching farthest to the right among those found so far.

In the `odd` algorithm:

- If i lies **outside** `[left,right]`, we have no useful symmetry info at center i; initial odd radius is **1**.
- If i lies **inside**, use the **mirror center** of i across the center of `[left,right]`.

Mirror formula for **odd**:

\[
\boxed{mirror=left+right-i}.
\]

Equivalently \(mirror=left+(right-i)\), which reduces the chance of adding two large indices before subtracting.

Because `[left,right]` is palindromic, the symmetric portion around `mirror` **lying completely inside the known region** reflects identically to center i. Thus the initial radius at i is:

\[
\boxed{
k=\min(odd[mirror],\ right-i+1)
}
\]

when `i≤right`. Here `right-i+1` is the largest odd radius around i **not exceeding the right boundary**.

If `i>right`, initialize:

\[
k=1.
\]

Then compare characters **just outside** the known radius k inside a `while` loop, expanding whenever they match.

Once radius `odd[i]=k` is found, its interval has:

\[
newLeft=i-k+1,\qquad newRight=i+k-1.
\]

If `newRight>right`, update the tracked interval.

### Three Cases for the Mirror Center

Suppose i lies inside `[left,right]` and `mirror` is its reflection:

1. **`odd[mirror]` fits strictly inside `[left,right]`**: its radius can be copied to i without re-comparing.
2. **`odd[mirror]` extends past the left edge `left`**: at i we can only trust up to the right edge `right`; initial radius is capped by `right-i+1`.
3. **`odd[mirror]` touches the boundary exactly**: the inner portion is guaranteed symmetric, while what lies beyond is **unknown**; the `while` loop may expand past the old right boundary.

The `min` ensures we **never deduce symmetry at positions without proof**. Over-reusing mirror values beyond `right` can yield radii larger than reality.

## 6. Manacher for Odd Centers: Off-by-One-Free Formulas

Standard algorithm:

~~~text
odd = int[n] initialized to 0
left=0, right=-1    // known palindromic region is initially empty

for i=0..n-1:
    if i>right:
        k=1
    else:
        mirror = left + (right-i)
        k = min(odd[mirror], right-i+1)

    while i-k>=0 AND i+k<n
          AND S[i-k]==S[i+k]:
        k++

    odd[i]=k

    if i+k-1>right:
        left=i-k+1
        right=i+k-1
~~~

**Careful explanation of the `while` condition:**

When `k=1`, center character `S[i]` is already counted as a length-1 palindrome. The first pair to check is `S[i-1]` and `S[i+1]`. Therefore, the compared indices are `i-k` and `i+k`, not `i-k+1` and `i+k-1`.

Upon each successful expansion, k increments by 1. The interval has length `2*k-1` and endpoints `i-k+1` and `i+k-1`.

Using `k=0` as the initial odd radius while keeping the rest of this lesson's formulas would undercount the center character itself.

### Boundary Values and Initial Empty Region

Setting `right=-1` indicates no region has been recorded yet. Every `i≥0` satisfies `i>right` on the first step. After processing `i=0`, `odd[0]=1`, updating `left=0,right=0`—the exact single-character slice.

For an empty string `n=0`, the loop does not execute; `odd` is empty and never attempts to read `S[0]`.

## 7. Manacher for Even Centers: Gap Before i

An even center lies **between `i−1` and `i`**, so the initial radius with no prior info is **0** (zero symmetric pairs yet).

The reflection formula for even centers shifts by one compared to odd:

\[
\boxed{mirror=left+right-i+1}.
\]

When i lies within the known region:

\[
\boxed{k=\min(even[mirror],\ right-i+1)}.
\]

If `i>right`, `k=0`.

Expansion loop:

~~~text
while i-k-1>=0 AND i+k<n
      AND S[i-k-1]==S[i+k]:
    k++
~~~

Then `even[i]=k`, and the longest even palindrome at gap i has **inclusive** bounds:

\[
leftNew=i-k,\qquad rightNew=i+k-1.
\]

Update the tracked interval whenever `rightNew>right`.

### Full Pseudocode

~~~text
even = int[n] initialized to 0
left=0, right=-1

for i=0..n-1:
    if i>right:
        k=0
    else:
        mirror=left+(right-i)+1
        k=min(even[mirror],right-i+1)

    while i-k-1>=0 AND i+k<n
          AND S[i-k-1]==S[i+k]:
        k++

    even[i]=k

    if i+k-1>right:
        left=i-k
        right=i+k-1
~~~

Memorable differences:

| Component | Odd center `odd` | Even center `even` |
|---|---|---|
| Center | Character i | Gap before i |
| Initial k outside region | **1** | **0** |
| Mirror | `left+right-i` | `left+right-i+1` |
| Compared pair | `S[i-k]` and `S[i+k]` | `S[i-k-1]` and `S[i+k]` |
| Left endpoint of new interval | `i-k+1` | `i-k` |
| Right endpoint (inclusive) | `i+k-1` | `i+k-1` |
| Maximum length | `2*k-1` | `2*k` |

**The +1/−1 mistake in the even pass is a classic bug.** Both arrays have similar-looking formulas that are not identical, because an odd center is a character while an even center is a gap.

## 8. Detailed Walkthrough of Both Cases

### Odd Centers on "abacaba"

At `i=0`, `odd[0]=1`. At `i=1`, `S[0]` and `S[2]` are both `'a'`, so `odd[1]=2` and the tracked region advances to `[0,2]`. At `i=2`, mirror gives `k=1`, avoiding re-comparing what is already proven.

At `i=3`, expansion matches three pairs:

~~~text
S[2] == S[4]   a == a
S[1] == S[5]   b == b
S[0] == S[6]   a == a
~~~

Starting from `k=1`, three successful expansions yield `k=4`, `odd[3]=4`, and the interval extends to `[0,6]`. Subsequent centers fall inside this large palindrome, so their radii are deduced via reflection.

Result:

~~~text
odd = [1,2,1,4,1,2,1]
even = [0,0,0,0,0,0,0]
longest = "abacaba", start=0, length=7
~~~

### Even Centers on "abba"

At gap `i=2`, initially `k=0`. Comparisons:

~~~text
i=2, k=0: S[1] == S[2]  => b == b
i=2, k=1: S[0] == S[3]  => a == a
i=2, k=2: out of left bound
~~~

Thus `even[2]=2`, representing `S[0,4)="abba"` of length 4. All `odd[i]=1` because no odd palindrome exceeds length 1 here.

~~~text
odd = [1,1,1,1]
even = [0,0,2,0]
longest = "abba", start=0, length=4
~~~

### All-Identical Characters

For `S="aaaa"`, values are:

~~~text
odd  = [1,2,2,1]
even = [0,1,2,1]
~~~

Odd centers at `i=1` and `i=2` give length 3, while even center `i=2` gives length 4. When finding the longest palindrome, **both `odd` and `even` must be checked**; checking only `odd` would falsely return length 3.

## 9. Proof That the Algorithm Runs in O(n)

Expanding around each center takes O(n²) worst-case time because pairs inside already-known palindromic regions are re-compared. Manacher avoids this via three observations.

**First:** when center i lies in `[left,right]`, the portion of `mirror` inside the region can be copied without restarting comparisons from scratch. `k=min(radius[mirror],right-i+1)` gives a guaranteed-correct starting radius.

**Second:** whenever the `while` loop expands **successfully** past the current known boundary, `right` increases strictly. Within either the odd or even pass, `right` only increases from `−1` to at most `n−1`, so there are **O(n)** successful boundary-advancing expansions.

**Third:** each center incurs only a bounded number of failed checks when expansion terminates (character mismatch or boundary hit), giving **O(n)** failed checks overall. Mirror lookup, `min`, radius recording, and bound updates are O(1) per center.

Therefore:

\[
\boxed{\text{Odd Manacher}=O(n)}
\]

and:

\[
\boxed{\text{Even Manacher}=O(n).}
\]

Both passes together remain O(n), using two radius arrays of O(n) elements:

\[
\boxed{O(n)\text{ time},\quad O(n)\text{ space}.}
\]

### Condition for This Argument to Hold

The argument requires **initializing from `mirror` and expanding only outside the known region**. A variant that calls `expand` from radius 0 at **every** center—even if named Manacher—does not achieve O(n).

Nor should you loop over the entire slice `S[L,R)` on every query and call that an O(1) query: O(1) holds only when **`odd`/`even` are already computed** and a single radius check is performed.

## 10. Finding the Longest Palindrome in O(n)

For each center i, there are two candidates:

\[
lenOdd_i=2\cdot odd[i]-1,
\quad startOdd_i=i-odd[i]+1;
\]

\[
lenEven_i=2\cdot even[i],
\quad startEven_i=i-even[i].
\]

Compare candidates to keep the longest slice. On ties in length, this lesson picks the **smaller starting position** (leftmost tie-break) so output is deterministic.

This adds one O(n) pass without changing overall time complexity.

### Example with Multiple Longest Solutions

`S="babad"` has:

~~~text
"bab" at [0,3)
"aba" at [1,4)
~~~

Both have length 3. With leftmost tie-breaking, the result is `"bab"` at start 0.

Using only `len>bestLen` causes the output to depend on odd/even iteration order and center order. If a problem explicitly asks for the **earliest solution**, handle ties explicitly.

### Empty String

When `n=0`, there is no **nonempty** palindrome. The program returns:

~~~text
longest="", start=0, length=0
totalOccurrences=0
~~~

This is an API convention, not claiming a positive-length occurrence was found.

### Not Necessarily Unique

A string may have multiple longest palindromes of equal length at different positions or with different contents. If a problem asks for “a longest palindrome”, any optimal one is valid. If **all** longest palindromes are needed, collect every center achieving `bestLen` in a pass after `bestLen` is known.

## 11. Counting All Nonempty Palindromic Substrings

For an odd center i with `odd[i]=k`, there are exactly k distinct odd palindromes centered at i, of lengths:

\[
1,3,5,\ldots,2k-1.
\]

For an even center at gap i with `even[i]=k`, there are exactly k distinct even palindromes centered there, of lengths:

\[
2,4,6,\ldots,2k.
\]

Because **every nonempty palindromic slice has a unique center and radius**, summing the radii counts all occurrences:

\[
\boxed{
total=\sum_{i=0}^{n-1}odd[i]
+\sum_{i=0}^{n-1}even[i].
}
\]

This is the count of **slices by position `[L,R)`**, not **distinct string contents**.

### Example "aaaa"

~~~text
odd sum  = 1+2+2+1 = 6
even sum = 0+1+2+1 = 4
total    = 10
~~~

Indeed `"aaaa"` has:

- 4 slices of length 1;
- 3 slices of length 2;
- 2 slices of length 3;
- 1 slice of length 4.

Total = `4+3+2+1=10`. However, **distinct contents** are just `"a"`, `"aa"`, `"aaa"`, `"aaaa"` — **4 contents**, not 10.

### Why Use long in Java?

The number of nonempty substrings of a length-n string is:

\[
\frac{n(n+1)}2.
\]

If all characters are identical, every substring is a palindrome and `total` hits this upper bound. Around `n=100,000`, the sum exceeds 32-bit `int`; therefore, the code uses `long` for total occurrences, even though individual radii stay `int`.

With Java `String` and array-bounded n, this sum fits easily in `long`, as memory will constrain n long before `long` overflows.

## 12. Answering Range Queries [L,R) in O(1)

Suppose `odd` and `even` are built. For a query `S[L,R)`, let:

\[
len=R-L.
\]

If `len=0` or `len=1`, by lesson convention the slice is immediately a palindrome.

If `len` is odd:

\[
center=L+\lfloor len/2\rfloor.
\]

The slice has radius \((len+1)/2\). Hence:

\[
\boxed{isPalindrome(L,R)
\iff odd[center]\ge (len+1)/2}.
\]

If `len` is even:

\[
center=L+len/2
\]

is the **character index immediately after the center gap**; required radius is `len/2`:

\[
\boxed{isPalindrome(L,R)
\iff even[center]\ge len/2}.
\]

Example `S="abacaba"`:

~~~text
[0,7): "abacaba" -> true
[1,6): "bacab"   -> true
[0,4): "abac"    -> false
[0,0): ""        -> true (query convention)
~~~

For `S="abba"`:

~~~text
[0,4): "abba" -> true, even[2] = 2 >= 2
[1,3): "bb"   -> true, even[2] = 2 >= 1
[0,3): "abb"  -> false
~~~

**Do not subtract 1** from `len/2` when computing the even center. The gap to check lies directly between `center-1` and `center`.

### Query Bounds Validation Required

Valid when `0<=L<=R<=n`. Negative L, R greater than n, or `L>R` violates the contract; the program throws `IllegalArgumentException`.

Query time O(1) assumes preprocessing is done and arrays are in memory. For a single isolated query, two pointers directly on the string are usually simpler.

## 13. Java 17+: Complete Manacher Implementation

The program **`ManacherPalindromeDemo.java`** performs:

1. Computes `odd[]` and `even[]` with two O(n) Manacher passes.
2. Finds the longest palindrome with **smallest-start tie-breaking**.
3. Computes total **nonempty** palindromic occurrences as `long`.
4. Answers `isPalindrome(from,toExclusive)` in O(1).
5. Lists starting positions of **palindromes of a given length** via `startsOfLength(length)`.
6. Runs samples covering empty string, odd center, even center, repeated characters, tied lengths, and Unicode in **UTF-16 units**.
7. Independently verifies every slice on small samples using two pointers to catch algorithmic bugs.

**Standalone code for Java 17 or newer:**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class ManacherPalindromeDemo {
    record Result(
        String text,
        int[] odd,
        int[] even,
        long totalOccurrences,
        int longestStart,
        int longestLength
    ) {
        String longest() {
            return text.substring(
                longestStart, longestStart + longestLength
            );
        }

        // Query a half-open UTF-16 interval [from, toExclusive).
        boolean isPalindrome(int from, int toExclusive) {
            int n = text.length();
            if (from < 0 || from > toExclusive
                    || toExclusive > n) {
                throw new IllegalArgumentException(
                    "invalid substring range"
                );
            }
            int len = toExclusive - from;
            if (len <= 1) {
                return true;
            }

            if ((len & 1) != 0) {
                int center = from + len / 2;
                return odd[center] >= len / 2 + 1;
            }

            int center = from + len / 2; // Gap BEFORE center.
            return even[center] >= len / 2;
        }

        // Enumerate nonempty palindromic windows of one length.
        List<Integer> startsOfLength(int length) {
            if (length <= 0 || length > text.length()) {
                return List.of();
            }

            List<Integer> result = new ArrayList<>();
            for (int start = 0; start <= text.length() - length;
                    start++) {
                if (isPalindrome(start, start + length)) {
                    result.add(start);
                }
            }
            return List.copyOf(result);
        }
    }

    static Result analyze(String text) {
        Objects.requireNonNull(text, "text");
        int n = text.length();
        int[] odd = new int[n];
        int[] even = new int[n];

        // Odd-length palindromes, center at character i.
        int left = 0;
        int right = -1;
        for (int i = 0; i < n; i++) {
            int k;
            if (i > right) {
                k = 1;
            } else {
                int mirror = left + (right - i);
                k = Math.min(odd[mirror], right - i + 1);
            }

            while (i - k >= 0 && i + k < n
                    && text.charAt(i - k) == text.charAt(i + k)) {
                k++;
            }

            odd[i] = k;
            if (i + k - 1 > right) {
                left = i - k + 1;
                right = i + k - 1;
            }
        }

        // Even-length palindromes, center in gap before i.
        left = 0;
        right = -1;
        for (int i = 0; i < n; i++) {
            int k;
            if (i > right) {
                k = 0;
            } else {
                int mirror = left + (right - i) + 1;
                k = Math.min(even[mirror], right - i + 1);
            }

            while (i - k - 1 >= 0 && i + k < n
                    && text.charAt(i - k - 1)
                       == text.charAt(i + k)) {
                k++;
            }

            even[i] = k;
            if (i + k - 1 > right) {
                left = i - k;
                right = i + k - 1;
            }
        }

        long total = 0L;
        int bestStart = 0;
        int bestLength = 0;

        for (int i = 0; i < n; i++) {
            total += (long) odd[i] + even[i];

            int oddLength = 2 * odd[i] - 1;
            int oddStart = i - odd[i] + 1;
            if (oddLength > bestLength
                    || (oddLength == bestLength
                        && oddStart < bestStart)) {
                bestLength = oddLength;
                bestStart = oddStart;
            }

            int evenLength = 2 * even[i];
            int evenStart = i - even[i];
            if (evenLength > 0
                    && (evenLength > bestLength
                        || (evenLength == bestLength
                            && evenStart < bestStart))) {
                bestLength = evenLength;
                bestStart = evenStart;
            }
        }

        return new Result(
            text, odd, even, total, bestStart, bestLength
        );
    }

    static boolean brutePalindrome(
        String text, int from, int toExclusive
    ) {
        int left = from;
        int right = toExclusive - 1;
        while (left < right) {
            if (text.charAt(left) != text.charAt(right)) {
                return false;
            }
            left++;
            right--;
        }
        return true;
    }

    // Independent O(n^3) oracle for small strings only.
    static void verifyWithBrute(String text) {
        Result r = analyze(text);
        long count = 0;
        int bestStart = 0;
        int bestLength = 0;

        for (int from = 0; from <= text.length(); from++) {
            for (int end = from; end <= text.length(); end++) {
                boolean expected = brutePalindrome(text, from, end);
                if (r.isPalindrome(from, end) != expected) {
                    throw new AssertionError(
                        "range mismatch at " + from + ":" + end
                    );
                }

                int len = end - from;
                if (len > 0 && expected) {
                    count++;
                    if (len > bestLength
                            || (len == bestLength
                                && from < bestStart)) {
                        bestLength = len;
                        bestStart = from;
                    }
                }
            }
        }

        if (r.totalOccurrences() != count
                || r.longestStart() != bestStart
                || r.longestLength() != bestLength) {
            throw new AssertionError(
                "count or longest palindrome mismatch"
            );
        }
    }

    static void show(String text) {
        Result r = analyze(text);
        System.out.println(
            "text=\"" + text + "\" -> longest=\""
            + r.longest() + "\", start=" + r.longestStart()
            + ", length=" + r.longestLength()
            + ", total=" + r.totalOccurrences()
        );
        System.out.println("  odd=" + Arrays.toString(r.odd()));
        System.out.println("  even=" + Arrays.toString(r.even()));
    }

    public static void main(String[] args) {
        String[] samples = {
            "abacaba", "abba", "aaaa", "banana",
            "babad", "cbbd", "", "a😀a"
        };
        for (String s : samples) {
            show(s);
            verifyWithBrute(s);
        }
        System.out.println("Brute-force checks: PASS");

        Result odd = analyze("abacaba");
        System.out.println("abacaba [0,7): "
            + odd.isPalindrome(0, 7));
        System.out.println("abacaba [1,6): "
            + odd.isPalindrome(1, 6));
        System.out.println("abacaba [0,4): "
            + odd.isPalindrome(0, 4));
        System.out.println("abacaba length-3 starts: "
            + odd.startsOfLength(3));

        Result even = analyze("abba");
        System.out.println("abba [0,4): "
            + even.isPalindrome(0, 4));
        System.out.println("abba [0,3): "
            + even.isPalindrome(0, 3));

        Result empty = analyze("");
        System.out.println("empty [0,0): "
            + empty.isPalindrome(0, 0));

        System.out.println("ten a's total: "
            + analyze("a".repeat(10)).totalOccurrences());

        try {
            odd.isPalindrome(-1, 2);
        } catch (IllegalArgumentException e) {
            System.out.println("Invalid range rejected: "
                + e.getMessage());
        }
    }
}
~~~

**Compile and run command** (JDK 17 or newer, UTF-8 source encoding):

~~~bash
javac -encoding UTF-8 ManacherPalindromeDemo.java
java ManacherPalindromeDemo
~~~

**Exact expected stdout** under the code's iteration order and tie-breaking rules:

~~~text
text="abacaba" -> longest="abacaba", start=0, length=7, total=12
  odd=[1, 2, 1, 4, 1, 2, 1]
  even=[0, 0, 0, 0, 0, 0, 0]
text="abba" -> longest="abba", start=0, length=4, total=6
  odd=[1, 1, 1, 1]
  even=[0, 0, 2, 0]
text="aaaa" -> longest="aaaa", start=0, length=4, total=10
  odd=[1, 2, 2, 1]
  even=[0, 1, 2, 1]
text="banana" -> longest="anana", start=1, length=5, total=10
  odd=[1, 1, 2, 3, 2, 1]
  even=[0, 0, 0, 0, 0, 0]
text="babad" -> longest="bab", start=0, length=3, total=7
  odd=[1, 2, 2, 1, 1]
  even=[0, 0, 0, 0, 0]
text="cbbd" -> longest="bb", start=1, length=2, total=5
  odd=[1, 1, 1, 1]
  even=[0, 0, 1, 0]
text="" -> longest="", start=0, length=0, total=0
  odd=[]
  even=[]
text="a😀a" -> longest="a", start=0, length=1, total=4
  odd=[1, 1, 1, 1]
  even=[0, 0, 0, 0]
Brute-force checks: PASS
abacaba [0,7): true
abacaba [1,6): true
abacaba [0,4): false
abacaba length-3 starts: [0, 2, 4]
abba [0,4): true
abba [0,3): false
empty [0,0): true
ten a's total: 55
Invalid range rejected: invalid substring range
~~~

### Analysis of How the Program Works

**`analyze`** runs two independent Manacher passes. The odd pass tracks `[left,right]` with `mirror=left+(right-i)`; the even pass **resets `left/right` to `0/-1`** and uses `mirror=left+(right-i)+1`.

**The `while` pairs** differ between passes: odd compares `i-k` and `i+k`; even compares `i-k-1` and `i+k`. Getting `-1` wrong causes `"abba"` or `"aaaa"` to produce wrong radii.

**`totalOccurrences`** uses `long` and sums radii at all centers: a palindrome occurring in two places is counted **twice**.

**`longest`** slices via `longestStart,longestLength` after checking both center types, with smallest-start tie-breaking.

**`isPalindrome`** reads only **one `odd` or `even` value**, so it runs in O(1). It rejects invalid intervals, while empty and 1-character slices return `true`.

**`startsOfLength`** scans every valid start position to list palindromes of an exact requested length using O(1) checks per position. Time is O(n), space is O(k) for k result positions. For `length≤0`, it returns an empty list because only **nonempty slices** are listed.

**`verifyWithBrute`** is an independent oracle using direct two-pointer checks per `[from,end)`. It should run only on **small strings**; running on large texts checks every interval in O(n³), negating Manacher's linear speed.

**Record API and arrays:** `Result` in the demo exposes `int[]` via accessors. For a public API demanding **strict immutability**, defensively clone both arrays on construction and access; the demo omits that to keep focus on the algorithm.

## 14. Unicode and Index Units: Special Notes in Java

The Java code uses `String.length()` and `String.charAt(i)`, meaning it inspects **UTF-16 code units**, not necessarily **Unicode code points** or displayed characters.

For example, `"a😀a"` has **3 Unicode code points** (`a`, emoji, `a`) yet **4 UTF-16 code units**, because the non-BMP emoji takes **two units**. By code points, this string is a palindrome. By code units:

~~~text
a, high-surrogate, low-surrogate, a
~~~

it is **not a palindrome**, since the two middle surrogate units differ. Consequently, the `charAt`-based code returns **longest `"a"`** under UTF-16, rather than all of `"a😀a"`.

This is a **semantic difference**, not a bug in Manacher's loop. In fact, a code-unit palindrome could even split a surrogate pair and produce a `String` not representing intact Unicode characters.

### Counting by Unicode Code Points

Convert the string via `int[] symbols=text.codePoints().toArray()`, then apply **the exact same Manacher formulas** comparing `symbols[left]==symbols[right]`. Then:

- n is the code point count;
- `odd`/`even` and `start`/`length` use **code-point indices**;
- to slice the original Java `String`, map code-point positions to UTF-16 offsets (e.g., via `offsetByCodePoints` or a prefix offset table).

**Even a code point is not always one perceived character.** A grapheme cluster can combine a base letter, combining marks, or a ZWJ emoji sequence. If palindromicity over **grapheme clusters** is needed, segment into grapheme units before running the algorithm.

### Normalized Comparisons

Precomposed `é` differs in code points from `e` plus a combining acute accent; Vietnamese also has multiple equivalent encodings. Manacher checks **equality of the supplied input units**, without normalizing text or ignoring case.

If equivalent Unicode representations should match, **normalize consistently** before computing radii. If offsets in the original text are required, preserve an **index mapping** across normalization, since lengths may change.

## 15. Important Edge Cases

| Case | Correct behavior |
|---|---|
| Empty S | `odd`/`even` empty, `total=0`, `longest=""` |
| Length-1 S | `odd=[1]`, `even=[0]`, `total=1` |
| All-distinct characters, no palindrome > 1 | `odd` all 1s, `even` all 0s |
| `S="abba"` | `even[2]=2`, `longest="abba"` |
| `S="aba"` | `odd[1]=2`, `longest="aba"` |
| `S="aaaa"` | `odd=[1,2,2,1]`, `even=[0,1,2,1]`, `total=10` |
| `S="babad"` | Two length-3 solutions; smallest start picks `"bab"` |
| All characters identical | Every nonempty slice is palindromic, `total=n(n+1)/2` |
| Even length | Center is the gap **before i**, not character i |
| Query `[L,R)` with `L=R` | `true` per empty-slice query convention |
| Query `L<0` or `R>n` or `L>R` | Throws `IllegalArgumentException` |
| `startsOfLength(0)` | Returns empty list per nonempty enumeration API |
| Needing distinct palindromic contents | Sum of `odd+even` is **not** the desired answer |
| Unicode emoji | Indices are UTF-16, not graphemes |
| Handling continuously changing strings | Static Manacher must recompute; use a dynamic model |
| Many palindrome queries | O(n) preprocessing, O(1) per query |
| Single small-slice query | Direct two pointers may be simpler |

### Distinct Palindrome Counting Issue

`S="aaaa"` has 10 palindromic slices **by position**, yet only 4 distinct palindromic **contents**. If a problem asks for `distinct palindromic substrings`, never use \(\sum odd+\sum even\).

A structure like a **palindromic tree (eertree)** supports counting distinct palindromic substrings. Manacher excels at **radii around all centers**, slice checks, and occurrence counting.

### Manacher Is Not the Tool for Every Palindrome Query

Manacher is designed for **a static string**. If every query mutates an arbitrary character and re-queries palindromes, `odd`/`even` can change broadly; recomputing O(n) per edit is not necessarily efficient.

For dynamic palindrome queries or slice comparisons with frequent updates, consider bidirectional rolling hashing, segment trees storing hashes, or specialized data structures, with appropriate collision and update analysis. That is a different problem from static Manacher.

## 16. Common Mistakes When Implementing Manacher

1. **Handling only odd centers**, missing `"abba"`, `"noon"`, `"aabbaa"`.
2. **Initializing odd `k=0`** while keeping the center-inclusive length formula `2*k-1`.
3. **Initializing even `k=1`**, assuming two characters flanking every gap always match.
4. **Using the odd mirror formula for even**, missing `+1` in `left+right-i+1`.
5. **Using the odd comparison pair for even**, comparing `i-k` instead of `i-k-1`.
6. **Wrong boundary conditions**, accessing `charAt(-1)` or `charAt(n)`.
7. **Not capping the mirror radius by the right boundary**, copying symmetry beyond the proven region.
8. **Forgetting to update `[left,right]` upon expanding further**, losing linearity or miscomputing later radii.
9. **Confusing inclusive vs. exclusive endpoints**, causing off-by-one lengths.
10. **Not resetting `left/right` between odd and even passes**, using stale bounds from the previous center type.
11. **Confusing `odd[i]` with palindrome length**, whereas odd length is `2*odd[i]-1`.
12. **Confusing `even[i]` with palindrome length**, whereas even length is `2*even[i]`.
13. **Counting palindromes via `sum(2*odd-1)`**, whereas odd palindromes at a center count `odd[i]`.
14. **Forgetting to add `even` into the total**, missing even-length palindromes.
15. **Using `int` for total slices** when n is large, overflowing 32 bits.
16. **Not checking empty/out-of-bounds queries**, throwing unexpected errors.
17. **Ignoring tie-breaking rules**, failing “earliest slice” requirements.
18. **Assuming `odd`/`even` index perceived Unicode characters**, while Java `charAt` uses code units.
19. **Normalizing the string while keeping old indices**, slicing wrong substrings.
20. **Treating total radius sum as distinct palindromes**, double-counting identical contents at separate positions.
21. **Claiming O(n) while restarting expansion from `k=0` at every center**, actually O(n²).
22. **Calling `substring` on every expansion step**, adding unnecessary copying/comparison overhead.
23. **Testing only odd-palindrome examples**, missing even-pass bugs.
24. **Skipping all-identical-character strings**, which readily expose radius and counting bugs.
25. **Skipping empty or single-character strings**, breaking result conventions.
26. **Not cross-checking against an independent brute-force oracle**, allowing two compensating bugs to pass small examples.
27. **Checking only the longest palindrome instead of all `[L,R)`**, leaving O(1) query bugs hidden.
28. **Returning mutable radius arrays and letting callers mutate them**, breaking later queries.
29. **Reusing old Manacher arrays after editing S**, when radii no longer reflect the current string.
30. **Counting the empty slice as an occurrence in `odd+even`**, whereas that formula intentionally counts nonempty slices only.

## 17. Independent Testing with the Two-Pointer Algorithm

A solid QA approach writes an oracle testing **every `[L,R)`** of a small string, checking endpoints directly and counting nonempty palindromic slices. This avoids Manacher's mirrors, radii, and invariants, effectively catching formula errors.

### Palindrome Check Oracle

~~~text
brutePalindrome(S,L,R):
    i=L
    j=R-1
    while i<j:
        if S[i]!=S[j]: return false
        i++, j--
    return true
~~~

### Radius Check Oracle

For odd center i, test `k=1,2,...` until `[i-k+1,i+k)` is invalid or not palindromic; the largest valid k is `odd[i]`.

For even center at gap i, test `k=0,1,2,...` until `[i-k,i+k)` is invalid or not palindromic; the largest valid k is `even[i]`.

### Total Count and Longest Oracle

Iterate all pairs:

\[
0\le L<R\le n.
\]

If `[L,R)` is palindromic, increment counter and update the longest slice (preferring smaller L on ties). Results must match:

\[
\sum_i odd[i]+\sum_i even[i]
\]

and Manacher's `longestStart/longestLength`.

### Representative Test Suite

| S | Longest (start, length) | Total occurrences |
|---|---|---:|
| `""` | `""` (0,0) | 0 |
| `"a"` | `"a"` (0,1) | 1 |
| `"abc"` | `"a"` (0,1) | 3 |
| `"abacaba"` | `"abacaba"` (0,7) | 12 |
| `"abba"` | `"abba"` (0,4) | 6 |
| `"aaaa"` | `"aaaa"` (0,4) | 10 |
| `"banana"` | `"anana"` (1,5) | 10 |
| `"babad"` | `"bab"` (0,3) | 7 |
| `"cbbd"` | `"bb"` (1,2) | 5 |
| `"aabbaa"` | `"aabbaa"` (0,6) | 11 |

Generate hundreds of short random strings over small alphabets, verifying:

- Every `odd[i]` and `even[i]` equals the oracle radius.
- Every `[L,R)` query, **including empty slices**, returns the right boolean.
- Total occurrences and longest slice match the oracle.
- Returned length never exceeds n and recovers the exact substring over the range.
- `"a"*n` cases have total equal to `n*(n+1)/2`.
- Unicode code units compare consistently with the stated contract.

For long strings, do not run the O(n³) oracle; use sample tests and closed-form sums/bounds. Manacher itself is what handles large n.

## 18. Self-Practice Exercises

**Exercise 1 — Concept.** Where is the center of `"aba"`?

*Answer:* Odd center at character `'b'`; if 0-indexed, center is `i=1`.

**Exercise 2 — Even Center.** In `"abba"`, where is the center of the length-4 palindrome?

*Answer:* The gap between the two `'b'`s, i.e., the gap right before `i=2`.

**Exercise 3 — Odd Radius.** If `odd[5]=4`, how long is the longest odd palindrome centered at 5?

*Answer:* `2*4-1=7`.

**Exercise 4 — Even Radius.** If `even[5]=4`, how long is the longest even palindrome centered at the gap before 5?

*Answer:* `2*4=8`.

**Exercise 5 — Odd Bounds.** If `odd[5]=4`, what are the half-open endpoints?

*Answer:* `[5-4+1,5+4)=[2,9)`.

**Exercise 6 — Even Bounds.** If `even[5]=4`, what are the half-open endpoints?

*Answer:* `[5-4,5+4)=[1,9)`.

**Exercise 7 — Arrays for "abba".** What are `odd` and `even`?

*Answer:* `odd=[1,1,1,1]`, `even=[0,0,2,0]`.

**Exercise 8 — Arrays for "aaaa".** What are `odd` and `even`?

*Answer:* `odd=[1,2,2,1]`, `even=[0,1,2,1]`.

**Exercise 9 — Sum.** Given `odd=[1,2,2,1]`, `even=[0,1,2,1]`, how many nonempty palindrome occurrences are there?

*Answer:* `6+4=10`.

**Exercise 10 — Odd Mirror.** While maintaining `[left,right]` and inspecting interior center i, what is the mirror center?

*Answer:* `left+right-i`.

**Exercise 11 — Even Mirror.** What is the mirror for the even center at the gap before i?

*Answer:* `left+right-i+1`.

**Exercise 12 — Why take min with right-i+1?**

*Answer:* To copy only the portion guaranteed to lie within the existing symmetric region, avoiding extrapolating past the right boundary.

**Exercise 13 — Query.** `S="abba"`, is `[0,4)` a palindrome? Which array entry is checked?

*Answer:* `even[2]>=2`, true since `even[2]=2`.

**Exercise 14 — Odd Query.** `S="abacaba"`, is `[1,6)` a palindrome?

*Answer:* Yes. Length 5, center `i=3`, `odd[3]=4≥3`.

**Exercise 15 — Longest Tie.** For `"babad"`, if the earliest longest palindrome is required, which is chosen?

*Answer:* `"bab"` starting at 0; `"aba"` also has length 3, yet starts at 1.

**Exercise 16 — Counting Only Distinct Palindromes.** Is `sum(odd+even)` the number of distinct palindromic contents?

*Answer:* No. It counts **all positional occurrences**. For `"aaaa"`, `total=10`, yet distinct contents are only 4.

**Exercise 17 — Empty Case.** What do Manacher's longest palindrome and total occurrences return on an empty string?

*Answer:* `longest=""`, `length=0`, `total=0`; query `[0,0)` is `true` by convention.

**Exercise 18 — Unicode.** Why is `"a😀a"` not a palindrome in Java code using `charAt`, despite being a palindrome by Unicode code points?

*Answer:* The emoji occupies **two UTF-16 code units** in high/low surrogate order, which is not symmetric when reversed at the code-unit level. For code points, run on `int[]` code points.

**Exercise 19 — Complexity.** Why can direct expand-around-center take O(n²), whereas Manacher takes O(n)?

*Answer:* Direct expansion retests already-known pairs; Manacher reflects radii inside the tracked palindrome and expands only past the boundary, while `right` advances O(n) times.

**Exercise 20 — Mutability.** After modifying one character in S, can the old `odd`/`even` arrays still be trusted?

*Answer:* No. Editing a character can invalidate or create many palindromes; you must recompute or use a dynamic-string data structure.

**Summary:** Manacher handles all palindrome centers via **two radius arrays `odd`/`even`** in **O(n) time and O(n) space**. For odd centers, radius k corresponds to `[i-k+1,i+k)` of length `2k-1`; for even centers at the gap before i, radius k corresponds to `[i-k,i+k)` of length `2k`. Tracking the rightmost palindrome **`[left,right]`** and using the **mirror center** initializes radii and restricts checks outside the boundary, eliminating redundant work. From `odd`/`even`, we find the longest palindrome in O(n), **count all palindrome occurrences by summing radii**, and answer **`[L,R)`** range queries in **O(1)**. In Java, pay attention to odd/even distinctions, half-open bounds, `long` sums, and **UTF-16 index semantics**; if code points or graphemes are required, convert units before running the algorithm.
