# Monotonic Stack and Nearest Qualifying Element

In sequence processing, many problems ask: "which element **closest to position `i`** on the left or right has a value **greater/smaller** than `a[i]`?" Examples include the next day with a warmer temperature, the most recent past stock price higher than today's price, or the nearest shorter histogram bar to determine a rectangle's width.

If for each `i` we scan linearly until finding a matching element, complexity can reach **O(n²)**. A **monotonic stack** exploits order relations to process all `n` positions in **O(n)** time.

## 1. Precise Definition of "Nearest Element"

Given sequence `a[0..n−1]`, "nearest" means **nearest by index in the sequence**, not nearest in numeric value to `a[i]`. When querying to the left, consider only `j < i` and pick the **largest** `j` satisfying the condition; when querying to the right, consider only `j > i` and pick the **smallest** `j` satisfying the condition.

Four common variants:

| Query type at `i` | Condition on position `j` | Choice of `j` |
| --- | --- | --- |
| **Previous Greater Element (PGE)** – nearest greater on the left | `j < i` and `a[j] > a[i]` | largest `j` |
| **Next Greater Element (NGE)** – nearest greater on the right | `j > i` and `a[j] > a[i]` | smallest `j` |
| **Previous Smaller Element (PSE)** – nearest smaller on the left | `j < i` and `a[j] < a[i]` | largest `j` |
| **Next Smaller Element (NSE)** – nearest smaller on the right | `j > i` and `a[j] < a[i]` | smallest `j` |

The table uses **strict** comparisons (`>` or `<`). If the problem asks for **greater than or equal** (`≥`) or **less than or equal** (`≤`), the condition for popping elements from the stack changes.

Example with sequence:

~~~text
index:    0  1  2  3  4  5
a[index]: 2  1  2  4  3  4
~~~

The resulting indices are:

| `i` | `a[i]` | PGE | NGE | PSE | NSE |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2 | −1 | 3 | −1 | 1 |
| 1 | 1 | 0 | 2 | −1 | −1 |
| 2 | 2 | −1 | 3 | 1 | −1 |
| 3 | 4 | −1 | −1 | 2 | 4 |
| 4 | 3 | 3 | 5 | 2 | −1 |
| 5 | 4 | −1 | −1 | 4 | −1 |

**−1** denotes "does not exist." For example, at `i = 4`, `a[i] = 3`: the nearest greater element on the left is `a[3] = 4`; the nearest greater element on the right is `a[5] = 4`. At `i = 2`, `a[0] = 2` is **not** counted as "greater than" `a[2] = 2` because the two values are equal.

A problem may ask for the **index**, **value**, or **distance**:

- Index: return `j` (or `−1` if none exists).
- Value: return `a[j]` when `j` exists.
- Distance: to the right is `j − i`; to the left is `i − j`.

Storing **indices** in the stack is usually more flexible than storing values alone, because both value and distance can be obtained from the index.

## 2. Invariant of a Monotonic Stack

A stack follows **LIFO**: the most recently pushed element sits on top and is popped first. With a monotonic stack, we proactively **pop** candidates that are no longer useful so the values corresponding to indices remaining on the stack maintain a specific order.

- **Decreasing stack by value**: from bottom to top, values decrease; useful when finding **greater** elements.
- **Increasing stack by value**: from bottom to top, values increase; useful when finding **smaller** elements.

Phrases like "increasing/decreasing stack" can cause confusion if someone reads from **top to bottom**; here all descriptions read **from bottom to top**. For strict problems, the pop rule is chosen so remaining values are **strictly increasing/decreasing**. For non-strict variants, the stack may retain equal values.

Core principle: an older candidate can be discarded once a newer candidate is **closer** and at least as favorable as the older one for all future comparisons.

### Why Can Popped Elements Be Discarded?

When scanning left to right to find the **nearest greater element on the left**, suppose we are processing `a[i]` and the stack top is `j < i` with **a[j] ≤ a[i]**. We can pop `j`:

- `j` cannot be the answer for `i` because `a[j]` is not greater than `a[i]`.
- For any future position `k > i`, if `a[j] > a[k]`, then `a[i] ≥ a[j] > a[k]`, and `i` is closer to `k` than `j` is. Thus `j` can never beat `i` as the nearest greater element on the left of `k`.

This is the **dominated candidate** argument. After removing dominated candidates, the element remaining on top is the nearest qualifying element.

## 3. One-Way Scan Recipes for All Four Cases

We store **indices** in a Java **`Deque<Integer>`**, using push/pop/peek at the same end.

| Strict query | Scan direction | Pop when | Answer after popping |
| --- | --- | --- | --- |
| **PGE: previous >** | Left → right | `a[top] ≤ a[i]` | Remaining top index |
| **NGE: next >** | Right → left | `a[top] ≤ a[i]` | Remaining top index |
| **PSE: previous <** | Left → right | `a[top] ≥ a[i]` | Remaining top index |
| **NSE: next <** | Right → left | `a[top] ≥ a[i]` | Remaining top index |

After determining the answer (or `−1` if the stack is empty), **push `i`**.

Easy mnemonic: to find **strictly greater**, pop elements **≤** the current value; to find **strictly smaller**, pop elements **≥** the current value. To find **previous**, scan left to right; to find **next** with the "top after popping" method, scan right to left.

### Pseudocode: Nearest Greater on the Left

~~~text
stack = empty stack storing indices
answer[0..n-1] = -1

for i = 0..n-1:
    while stack is not empty and a[stack.top] <= a[i]:
        stack.pop()
    if stack is not empty:
        answer[i] = stack.top
    stack.push(i)
~~~

Popped elements never re-enter the stack. Each index is pushed **once** and popped **at most once**.

### Step-by-Step Trace on `[2, 1, 2, 4, 3, 4]`

Finding **PGE** (nearest strictly greater on the left), showing stack from bottom → top:

| `i` | `a[i]` | Popped due to `≤ a[i]` | `PGE[i]` | Stack after pushing `i` (indices) |
| ---: | ---: | --- | ---: | --- |
| 0 | 2 | None | −1 | `[0]` |
| 1 | 1 | None | 0 | `[0, 1]` |
| 2 | 2 | `1, 0` | −1 | `[2]` |
| 3 | 4 | `2` | −1 | `[3]` |
| 4 | 3 | None | 3 | `[3, 4]` |
| 5 | 4 | `4, 3` | −1 | `[5]` |

At `i = 2`, `a[2] = 2`, popping both index `1` (value `1`) and index `0` (value `2`) shows that **equal elements do not count as strictly greater**.

## 4. Distinguishing Strict vs. Non-Strict with Equal Elements

This is one of the most common sources of wrong answers.

| Want to find | Keep top if | Pop when |
| --- | --- | --- |
| Greater **>** | `a[top] > a[i]` | `a[top] ≤ a[i]` |
| Greater or equal **≥** | `a[top] ≥ a[i]` | `a[top] < a[i]` |
| Smaller **<** | `a[top] < a[i]` | `a[top] ≥ a[i]` |
| Smaller or equal **≤** | `a[top] ≤ a[i]` | `a[top] > a[i]` |

This rule applies to the **pop-then-peek** pattern in Section 3 regardless of scan direction. For example, with **`[5, 5, 3]`**:

- Previous **strictly** greater of `i = 1` is **−1**, since `5` is not greater than `5`.
- Previous greater **or equal** of `i = 1` is index **0**.
- Next strictly smaller of `i = 0` is index **2**, because `a[1] = 5` is equal while `a[2] = 3` is smaller.
- Next smaller or equal of `i = 0` is index **1**, because `a[1] = 5` satisfies `≤ 5` and is closer.

Never choose the pop operator based solely on the name "increasing stack" without checking whether the specification is **strict** or **non-strict**.

## 5. Two Common Ways to Find Elements on the Right

Both templates run in **O(n)**.

### Approach A: Scan Right → Left and Peek Top

This is the approach in the table in Section 3. Upon reaching `i`, the stack holds candidates **to the right** of `i`; pop non-qualifying candidates and take the top as the answer. Then push `i`.

For example, for next strictly greater, pop when **`a[top] ≤ a[i]`**.

### Approach B: Scan Left → Right, Resolving Each Index When Popped

~~~text
answer[0..n-1] = -1
stack = empty

for i = 0..n-1:
    while stack is not empty and a[i] > a[stack.top]:
        j = stack.pop()
        answer[j] = i
    stack.push(i)
~~~

In Approach B, indices remaining on the stack are **waiting** for a larger element to their right. When `a[i]` is strictly greater than `a[j]`, `i` is the first qualifying element for `j` because all intermediate positions were processed without causing `j` to be popped.

Easy pitfall: **the comparison operands in Approach B's `while` loop are swapped** compared to Approach A. For "next strictly greater", Approach A pops when **`a[top] ≤ a[i]`** during a reverse scan; Approach B pops when **`a[i] > a[top]`** during a forward scan. In Approach B, **equal elements stay waiting**, because they do not satisfy "strictly greater".

Approach B is especially convenient for problems like "how many days until a warmer temperature?", because immediately upon popping `j`, you can set **`answer[j] = i − j`**.

## 6. Java 17+: Complete Implementation of All Four Variants and Temperatures

The code below is a standalone program. All nearest results are **0-based indices**; **−1** means no qualifying element exists. The first four methods use Template A, while **`daysUntilWarmer`** uses Template B.

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;

public class MonotonicStackDemo {

    // Nearest strictly greater index on the left.
    static int[] previousGreater(int[] a) {
        int[] answer = new int[a.length];
        Arrays.fill(answer, -1);
        Deque<Integer> stack = new ArrayDeque<>();

        for (int i = 0; i < a.length; i++) {
            while (!stack.isEmpty() && a[stack.peek()] <= a[i]) {
                stack.pop();
            }
            if (!stack.isEmpty()) {
                answer[i] = stack.peek();
            }
            stack.push(i);
        }
        return answer;
    }

    // Nearest strictly greater index on the right.
    static int[] nextGreater(int[] a) {
        int[] answer = new int[a.length];
        Arrays.fill(answer, -1);
        Deque<Integer> stack = new ArrayDeque<>();

        for (int i = a.length - 1; i >= 0; i--) {
            while (!stack.isEmpty() && a[stack.peek()] <= a[i]) {
                stack.pop();
            }
            if (!stack.isEmpty()) {
                answer[i] = stack.peek();
            }
            stack.push(i);
        }
        return answer;
    }

    // Nearest strictly smaller index on the left.
    static int[] previousSmaller(int[] a) {
        int[] answer = new int[a.length];
        Arrays.fill(answer, -1);
        Deque<Integer> stack = new ArrayDeque<>();

        for (int i = 0; i < a.length; i++) {
            while (!stack.isEmpty() && a[stack.peek()] >= a[i]) {
                stack.pop();
            }
            if (!stack.isEmpty()) {
                answer[i] = stack.peek();
            }
            stack.push(i);
        }
        return answer;
    }

    // Nearest strictly smaller index on the right.
    static int[] nextSmaller(int[] a) {
        int[] answer = new int[a.length];
        Arrays.fill(answer, -1);
        Deque<Integer> stack = new ArrayDeque<>();

        for (int i = a.length - 1; i >= 0; i--) {
            while (!stack.isEmpty() && a[stack.peek()] >= a[i]) {
                stack.pop();
            }
            if (!stack.isEmpty()) {
                answer[i] = stack.peek();
            }
            stack.push(i);
        }
        return answer;
    }

    // Number of days to wait for a strictly higher temperature.
    static int[] daysUntilWarmer(int[] temperatures) {
        int[] answer = new int[temperatures.length];
        Deque<Integer> waiting = new ArrayDeque<>();

        for (int i = 0; i < temperatures.length; i++) {
            while (!waiting.isEmpty()
                    && temperatures[i] > temperatures[waiting.peek()]) {
                int previousDay = waiting.pop();
                answer[previousDay] = i - previousDay;
            }
            waiting.push(i);
        }
        return answer; // Positions without a warmer day keep 0.
    }

    public static void main(String[] args) {
        int[] a = {2, 1, 2, 4, 3, 4};
        System.out.println("Gia tri: " + Arrays.toString(a));
        System.out.println("Truoc lon hon: "
                + Arrays.toString(previousGreater(a)));
        System.out.println("Sau lon hon: "
                + Arrays.toString(nextGreater(a)));
        System.out.println("Truoc nho hon: "
                + Arrays.toString(previousSmaller(a)));
        System.out.println("Sau nho hon: "
                + Arrays.toString(nextSmaller(a)));

        int[] temperatures = {73, 74, 75, 71, 69, 72, 76, 73};
        System.out.println("Ngay cho am hon: "
                + Arrays.toString(daysUntilWarmer(temperatures)));
    }
}
~~~

Save the file with the exact name **MonotonicStackDemo.java**, then compile and run with JDK 17 or newer:

~~~bash
javac MonotonicStackDemo.java
java MonotonicStackDemo
~~~

Expected exact stdout:

~~~text
Gia tri: [2, 1, 2, 4, 3, 4]
Truoc lon hon: [-1, 0, -1, -1, 3, -1]
Sau lon hon: [3, 2, 3, -1, 5, -1]
Truoc nho hon: [-1, -1, 1, 2, 2, 4]
Sau nho hon: [1, -1, -1, 4, -1, -1]
Ngay cho am hon: [1, 1, 4, 2, 1, 1, 0, 0]
~~~

Output explanation:

- At `i = 2`, `a[i] = 2`, **PGE = −1** because value `2` at index `0` is not strictly greater.
- At `i = 3`, `a[i] = 4`, **NGE = −1** because element `4` at index `5` equals `4`.
- At `i = 4`, `a[i] = 3`, **NGE = 5**; distance is `5 − 4 = 1`.
- For the temperatures sequence, day `i = 2` has temperature `75`; day `i = 6` finally reaches `76 > 75`, so the wait is **4 days**.
- The default value `0` in **daysUntilWarmer** does not mean a day has a temperature difference of `0`; it signals **no warmer day exists ahead** per this problem's convention.

In Java, **`ArrayDeque`** is preferred for general stack operations over the legacy **`Stack`** class. Never call **`peek()`** when the stack is empty; the loops check **`!stack.isEmpty()`** before accessing the top.

## 7. Why Is Total Time O(n), Even with Nested `while` Loops?

Looking at the code shows a **`for`** loop with an inner **`while`** loop, yet one cannot immediately conclude O(n²).

In a single pass:

1. Each index `i` is **pushed exactly once**.
2. Once popped, an index is never pushed back during that pass.
3. Hence the total number of pops across the entire `for` loop is **at most `n`**, even though a single `i` may pop many indices.
4. Each `ArrayDeque` `push`, `pop`, and `peek` takes O(1) under standard analysis.

In total, there are `n` pushes and at most `n` pops → **O(n) time** to produce `n` results. This is **amortized analysis**: a single `while` loop can do O(n) work, yet it cannot do so at every `i`.

Auxiliary space: **O(n)** in the worst case for the stack. The `answer` array adds **O(n)** output space. If all `n` answers must be stored, total space is also O(n).

For an empty sequence, the Java methods return an empty array; for a single-element sequence, all four strict nearest queries return **`[−1]`**. When all elements are equal, strict queries find no greater/smaller element, so all nearest indices are `−1`.

## 8. Applications: Stock Span and Largest Rectangle in Histogram

### 8.1. Stock Span: How Many Consecutive Prior Days Had Price ≤ Today's?

Given daily stock prices, **`span[i]`** is the number of consecutive days including today and going backward where price is **≤ `price[i]`**.

Example:

~~~text
price: [100, 80, 60, 70, 60, 75, 85]
span:  [  1,  1,  1,  2,  1,  4,  6]
~~~

Find the **previous strictly greater** index `j` (`price > price[i]`); if none exists, set `j = −1`. Then:

**`span[i] = i − j`**.

Because days strictly between `j` and `i` (if any) do not have a higher price than today, they belong to the span. Day `j` is excluded because its price is strictly higher.

For example, at `i = 5`, `price[5] = 75`; previous strictly greater is at `i = 1` (price `80`), so `span = 5 − 1 = 4`, covering days `2, 3, 4, 5`. Changing the condition to "strictly lower price" would make this stock span formula wrong when prices are equal.

### 8.2. Largest Rectangle in Histogram: Nearest Shorter Bars

Given a histogram with non-negative heights **`h[0..n−1]`**, each bar having unit width, to find the largest rectangle area contained completely within the bars, we can choose each position `i` as the **minimum height `h[i]`**.

Let:

- **`L[i]`**: index of the nearest **strictly shorter** (`< h[i]`) bar on the left, or `−1` if none exists.
- **`R[i]`**: index of the nearest **strictly shorter** (`< h[i]`) bar on the right, or `n` if none exists.

Then:

**`width[i] = R[i] − L[i] − 1`**,  
**`area[i] = h[i] × width[i]`**,  
**`answer = max area[i]`**.

Example:

~~~text
h: [2, 1, 5, 6, 2, 3]
          ^
   bars 5 and 6 form a rectangle of height 5, width 2
~~~

For `h[2] = 5`, `L[2] = 1` (height `1`), `R[2] = 4` (height `2`), so `width = 4 − 1 − 1 = 2` and `area = 5 × 2 = 10`. This is the largest area in the example.

**With equal-height bars:** if boundaries are computed using **strictly** shorter elements, equal bars are treated as part of the region sharing that minimum height. An equivalent solution can use an asymmetric convention between the two sides (one strict, the other non-strict), as long as width calculation and equal-bar handling are consistent. When using **`−1`** on the left and **`n`** on the right as sentinels, do not confuse these sentinels with the **`−1`** convention on both sides of standard nearest-element functions.

## 9. When Is a Monotonic Stack Not the Right Choice?

A monotonic stack excels on problems where **an order relation lets you permanently eliminate dominated candidates**. Do not assume it solves every "nearest" question.

- **Nearest greater/smaller by index**: suitable, because comparison creates the dominance property.
- **Nearest value by magnitude `|a[j] − a[i]|`**: that is a different problem; nearest index by position and nearest value by magnitude are distinct concepts.
- **Elements whose digit sums satisfy an arbitrary constraint**: you cannot take a greater/smaller pop rule and assume it works; you must prove candidate elimination holds.
- **Max/min in a fixed-length-`k` sliding window**: typically uses a **monotonic deque**, because elements **leaving the window at the front** must be evicted alongside dominated elements at the back.
- **Point update queries and arbitrary range max/min queries**: may require a segment tree or range-query structure rather than re-running a stack from scratch on every query.

A monotonic stack also does not mean the input data is sorted. Rather, the **set of candidates remaining on the stack** maintains monotonic order.

## 10. Workflow for Solving a Nearest-Element Problem

1. **Specify the output.** Do you need index, value, distance, days waited, or width? When none exists, use `−1`, `0`, or `n`?
2. **Determine search direction.** "Previous/left" differs from "next/right"; pick the scan direction or the pop-on-resolve template.
3. **Determine comparison operator.** Strict `>`, strict `<`, `≥`, and `≤` give four distinct pop rules. Check with a test case containing two equal values.
4. **Choose stack invariant.** For greater queries, keep candidates decreasing from bottom to top; for smaller, keep them increasing per Section 2's convention.
5. **Store indices.** From an index you can compute value and distance, avoiding information loss on duplicate values.
6. **Lock in non-existent sentinel.** Standard nearest uses `−1`; daily temperatures uses `0`; histogram right boundary uses `n`.
7. **Check edge cases.** `n = 0`, `n = 1`, all equal, strictly increasing, strictly decreasing, negative numbers, extrema at start/end.
8. **Prove.** Explain why popped elements can never be future answers and why the remaining top is the nearest valid one. Then analyze pushes/pops to establish O(n).

### Common Mistakes

- **Using `>=` instead of `>` (or vice versa).** Sequences with equal elements will produce different answers.
- **Returning values instead of indices.** If distance is needed, values alone cannot compute `i − j`.
- **Wrong scan direction.** Scanning left → right and peeking top yields left-side answers; getting right-side answers this way requires scanning backward or answering on pop.
- **Forgetting sentinel initialization.** Indices that never find a candidate must hold the agreed "not found" sentinel.
- **Not popping all dominated candidates.** Checking once with `if` breaks the invariant; `while` is required.
- **Counting O(n²) solely from nested loops.** Analyze total pushes/pops across the entire `for` loop.
- **Inconsistent histogram rules on equal heights.** Verify with `[2, 2]`, `[2, 2, 2]`, and repeated bars.
- **Overflow when computing large areas/distances.** If `h[i]` and `n` are large, use `long` for **`(long) h[i] × width[i]`** even if indices are `int`.
- **Mutating the sequence after building results.** Precomputed nearest arrays reflect the old data; if data changes, update or recompute appropriately.

## 11. Self-Check

**Question 1.** Given `a = [4, 4, 2]`, what is the next strictly smaller index for `i = 0`?  
**Answer:** `2`, because `a[1] = 4` does not satisfy `<`.

**Question 2.** Given `a = [4, 4, 2]`, what is the next smaller-or-equal index for `i = 0`?  
**Answer:** `1`, because `a[1] = 4 ≤ a[0] = 4` and it is the nearest one on the right.

**Question 3.** Given `a = [1, 3, 2]`, what is the previous strictly greater element for `a[2] = 2`?  
**Answer:** Index `1`, value `3`; distance to the left is `2 − 1 = 1`.

**Question 4.** Why is the algorithm still O(n) despite having a `while` inside a `for`?  
**Answer:** In a single pass, each index is pushed once and popped at most once; total pops are bounded by `n`.

**Question 5.** Does stock span include prior days with price **equal** to today's price?  
**Answer:** Yes, by definition span uses price `≤` today's price. Thus we must find the previous **strictly greater** day, not previous greater-or-equal.

## 12. Key Takeaways

A **monotonic stack** turns `n` nearest greater/smaller queries into a single **O(n)** pass by storing indices of still-useful candidates. Before writing code, always lock down three choices: **left or right**, **greater or smaller**, and **strict or non-strict**. The right pop rule, the right sentinel, and the argument "each index is pushed once and popped at most once" are the three essentials for implementing and proving the algorithm.
