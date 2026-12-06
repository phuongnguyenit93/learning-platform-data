# Variant functions and proving loop termination

A loop may perform the right operation on every iteration and still never finish. For instance, a program that keeps decrementing a variable while the loop condition requires that variable to be less than a bound can run forever. Therefore, proving an algorithm correct requires two parts: proving that the result satisfies the specification when the algorithm terminates, and proving that the algorithm actually terminates on every valid input.

In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we analyze the correctness, time, and memory of algorithms using mathematical and empirical tools. Loop invariants help reason about correctness; **variant functions** help reason about termination. The two tools are often used together to prove the total correctness of a loop.

After this lesson, you will be able to:

- Explain why it must be proved that the loop condition eventually becomes false.
- Construct a variant function taking values in a well-ordered set.
- Prove that a variant function strictly decreases after each iteration and cannot decrease infinitely.
- Use variant functions to prove termination of counting loops, search loops, Euclid's algorithm, and nested loops.
- Recognize flawed termination arguments caused by omitting branches, using an unbounded-below quantity, or overlooking the possibility that the loop body does not terminate.
- Distinguish termination proofs from iteration-count analysis and time complexity.

## 1. Why must loop termination be proved?

A loop typically has the form:

    while condition(state):
        body(state)

Where state is the program's state at the moment the condition is checked. If the condition is false from the start, the loop body does not run and the loop terminates after 0 iterations. If the condition is true, the loop body executes and the program returns to check the condition.

To prove the loop terminates, we must rule out the possibility that this process repeats infinitely. Merely having a variable change after each iteration is not enough. A variable can increase forever, decrease forever, oscillate between two values, or change in a way that does not bring the loop closer to a stopping state.

Example:

    i = 0
    while i < n:
        i = i - 1

If n is greater than 0, the initial condition holds. After each iteration, i decreases so i remains smaller than n. The loop does not terminate. Observing “i always changes” does not prove termination; we need a quantity with controlled directional progress.

### 1.1. Termination differs from a correct result

Consider two properties:

- **Termination:** the algorithm finishes after finitely many steps.
- **Partial correctness:** if the algorithm terminates on an input satisfying the precondition, the result upon termination satisfies the postcondition.

An algorithm can have partial correctness without terminating. For example, a loop that never returns a result never produces a wrong output, yet also fails to complete its task.

**Total correctness** combines both properties: the algorithm terminates on all valid inputs and the returned result satisfies the specification. When proving a program with a loop, we usually need to prove both a loop invariant and a variant function.

### 1.2. Preconditions and input domain

A termination proof is always tied to a precondition. For example, a loop counting from 0 to n terminates when n is a finite integer, yet a program implemented with fixed-width integers must also handle representation limits and overflow.

Clearly state:

- The type and value domain of control variables.
- Initial conditions.
- Loop condition.
- Updates that can occur in each iteration.
- Assumptions about data or environment on which the loop depends.

If the input lies outside the published domain, the termination conclusion may no longer hold.

## 2. What is a variant function?

A **variant function** (*loop variant*, also called a ranking function in some texts) is a function assigning each loop state a value from a well-ordered set. We choose the function so that each time the loop continues, that value strictly decreases.

For ordinary loops, the most commonly used value set is the natural numbers:

    V(state) in {0, 1, 2, 3, ...}

A useful variant function must satisfy three requirements:

1. **Well-defined:** at every state reachable at the start of an iteration, the value V can be computed.
2. **Bounded below by a well-ordering:** the value cannot decrease forever while remaining a valid value. For natural numbers, the lower bound is usually 0.
3. **Strictly decreasing when the loop continues:** if the loop body finishes and the program returns to check the condition, the new value must be smaller than the previous value.

If V is a natural number and decreases by at least 1 after each iteration, the loop cannot have infinitely many iterations. After at most the initial V decreases, there cannot be another continuing iteration while keeping V in the natural numbers.

### 2.1. Why must we use a well-ordered set?

A well-ordered set is an ordered set in which every non-empty subset has a least element. The key property here is that no infinite strictly decreasing sequence exists in that set.

The natural numbers with the usual ordering have this property:

    8 > 7 > 6 > 5 > 4 > 3 > 2 > 1 > 0

One cannot keep forming an infinite strictly decreasing sequence of natural numbers.

Conversely, merely requiring a quantity to decrease without choosing an appropriate value domain may be insufficient. In positive real numbers, we have the sequence:

    1 > 1/2 > 1/4 > 1/8 > 1/16 > ...

This sequence strictly decreases infinitely without reaching 0. Therefore, proving “on each iteration the real value decreases” does not by itself prove the loop terminates. We need a value domain with no infinite descending chains, or another sufficiently strong argument.

### 2.2. Fundamental termination proposition

Consider a loop with states at the start of each iteration. Suppose:

- Function V is defined on every reachable loop-head state.
- V takes values in the set of natural numbers.
- Each iteration in which the loop body finishes and returns to the loop head strictly decreases V.
- Each execution of the loop body itself completes in finitely many steps.

Then the loop terminates.

**Argument:** Suppose to the contrary that the loop runs infinitely. Then we have a loop-head state for each iteration, and the values of V form an infinite strictly decreasing sequence of natural numbers. However, no such sequence exists in the natural numbers. This is a contradiction, so the loop must terminate.

The condition on the completion time of the loop body is crucial. The variant function only controls transitions from the start of one iteration to the start of the next. If a single iteration hangs inside a function call or a non-terminating inner loop, the program may still fail to complete.

### 2.3. How to choose a variant function

Choose a quantity that measures the remaining work, rather than merely picking a changing variable. Some common choices:

| Problem type | Possible variant function |
|---|---|
| Counting to a limit n | Remaining steps, such as n - i |
| Narrowing a search interval | Interval length, such as right - left |
| Halving problem size | Current size n |
| Euclid's algorithm | Current remainder or divisor |
| Traversing a finite set | Number of unprocessed elements |
| Multi-phase loop | Tuple of natural numbers in lexicographical order |

There is no mandatory rule that the variant function must be a loop control variable. It can be an expression combining multiple variables, the length of a segment, the number of remaining elements, or another mathematical quantity.

## 3. Procedure for proving loop termination

A clear proof can be built using the following steps.

### Step 1: Identify the loop checkpoint

Determine the state at the point where the loop condition is checked. The variant function must be computed consistently at these points. If the program has a continue statement, the return point to the condition is still the end of the iteration for the proof.

### Step 2: Choose a quantity measuring progress

Ask: if the loop runs one more iteration, how does the remaining work decrease? For example, a shorter search interval, a counter moving closer to a bound, or a smaller set of unprocessed elements.

### Step 3: Prove the value domain and lower bound

State clearly which set V belongs to. If using natural numbers, prove V is always a non-negative integer at every reachable loop-head state.

Do not check only the initial value. One must prove that updates in every branch do not make V negative or leave the chosen domain.

### Step 4: Prove strict decrease on every continuing branch

Analyze every branch that can loop back to the loop head. For each branch, prove:

    V(state_after) < V(state_before)

If a branch can repeat without V decreasing, the proof is incomplete. A branch exiting via break, return, or program termination does not loop back to the head; however, that execution path itself must finish in finitely many steps.

### Step 5: Confirm the loop body terminates on its own

If the loop body calls another procedure or contains a nested loop, one must prove those parts also terminate. One cannot infer that the loop body finishes solely from the outer loop's variant function decreasing.

### Step 6: Conclude by well-ordering

When V is a natural number and strictly decreases after each continuing iteration, there cannot be infinitely many iterations. Hence the loop terminates.

### Step 7: Separate the correctness proof

After proving termination, use a loop invariant or another argument to prove the result satisfies the specification. A variant function proves the program stops; it does not by itself prove the program returns the right result.

## 4. Example 1: Counting loop to a bound

Consider the algorithm:

    i = 0
    while i < n:
        process(i)
        i = i + 1

Assume n is a finite non-negative integer, and process(i) terminates in finitely many steps for every valid i without modifying control variables i, n.

Choose the variant function:

    V(i) = n - i

**Value domain:** When the loop condition holds, i < n so n - i is a positive integer. Thus V belongs to the natural numbers.

**Decrease:** After each iteration, new i equals old i + 1:

    V(new i) = n - (i + 1)
             = n - i - 1
             = V(old i) - 1

V decreases by exact 1 after each iteration. V initially equals n and is non-negative when the loop condition holds. Hence the loop has at most n iterations and terminates.

If n equals 0, condition i < n is false from the start. The loop terminates with 0 iterations; no decrease step needs to occur.

**Point to distinguish:** The proof above shows the loop terminates. To prove the algorithm processes the right indices, we also need an argument that every value i from 0 to n - 1 is processed once and no value outside that range is processed.

## 5. Example 2: Binary search on a shrinking interval

Consider the version finding the first position with value greater than or equal to x in array A sorted non-decreasingly. Use the half-open interval [lo, hi):

    lo = 0
    hi = n

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

When the loop stops, lo equals hi. If searching for x, we further check the element at position lo when this index still lies inside the array.

Choose the variant function:

    V(lo, hi) = hi - lo

**Value domain:** Initially 0 ≤ lo ≤ hi ≤ n. Both updates preserve this relation, so V is always a non-negative integer.

**Decrease:** When condition lo < hi holds, the interval length is at least 1. We have:

    mid = lo + floor((hi - lo) / 2)

Hence lo ≤ mid < hi.

There are two cases:

- If A[mid] < x, update lo = mid + 1. The new length is hi - (mid + 1), smaller than hi - lo since mid ≥ lo.
- If A[mid] ≥ x, update hi = mid. The new length is mid - lo, smaller than hi - lo since mid < hi.

In both cases, V strictly decreases and remains non-negative. The loop terminates.

Here, the variant function is the length of the search region, not the value of A[mid]. Element values can rise or fall depending on data; what we need to prove is that the search region always shrinks.

**Correctness must be proved separately:** With a sorted array, one can use the invariant: every index i < lo has A[i] < x, and every index i ≥ hi has A[i] ≥ x. Both updates maintain this invariant. When lo = hi, we identify the first position that can hold a value greater than or equal to x; if lo < n and A[lo] = x then that is the first occurrence, otherwise x is not in the array. The variant function does not prove this invariant; it only guarantees the loop does not run forever.

## 6. Example 3: Euclid's algorithm for greatest common divisor

Euclid's algorithm uses division with remainder:

    while b != 0:
        r = a % b
        a = b
        b = r

Assume a and b are non-negative integers, and division with remainder is defined for positive b. If b equals 0 from the start, the loop does not run.

When condition b != 0 holds, b is a positive integer. Choose the variant function:

    V(a, b) = b

By the property of division with remainder:

    0 <= a % b < b

After one iteration, the new value of b is r = a % b. Therefore:

    V(new a, new b) = r < b = V(old a, old b)

V is a non-negative integer and strictly decreases on each iteration. The loop must terminate when b equals 0.

Note that the new value of a may be larger or smaller than the old a; that does not affect the proof. We only need one quantity sufficient to prove the process cannot continue infinitely.

This proof only establishes termination. To prove the algorithm returns the greatest common divisor, we must add the property gcd(a, b) = gcd(b, a mod b), meaning each step preserves the greatest common divisor. Combining that invariant with the stopping condition b = 0 yields the desired result.

## 7. Nested loops and multi-component variant functions

With nested loops, one iteration of the outer loop can execute many iterations of the inner loop. We need to prove the inner loop terminates first, then prove the outer loop makes progress.

Consider:

    i = 0
    while i < n:
        j = 0
        while j < m:
            process(i, j)
            j = j + 1
        i = i + 1

Assume n, m are finite non-negative integers and each call process(i, j) terminates.

**Inner loop:** When i is fixed, choose:

    V_inner(j) = m - j

If j < m, V_inner is a positive integer. Each iteration increments j by 1 so V_inner decreases by exact 1. The inner loop terminates after at most m iterations.

**Outer loop:** After the inner loop terminates, statement i = i + 1 executes. Choose:

    V_outer(i) = n - i

When condition i < n holds, V_outer is a positive integer. After a complete outer iteration, i increases by 1 so V_outer decreases by 1. Because the inner loop has already been proved to terminate, each complete outer iteration also terminates. The outer loop therefore terminates.

If both n and m are positive, the total number of calls to process is n times m, so the number of inner-body iterations is O(nm). Variant functions help prove termination; counting calls helps analyze time.

### 7.1. When a variable is reset

There are loops where one variable decreases during one phase and is reset in the next phase. Looking only at the second variable shows it increasing again, so it is no longer a variant function for the entire process.

We can use a tuple of multiple components ordered lexicographically. For example, consider the state of two non-negative integers i, j:

    while i > 0 or j > 0:
        if j > 0:
            j = j - 1
        else:
            i = i - 1
            j = M

Assume M is a non-negative integer constant. Choose the variant tuple:

    V(i, j) = (i, j)

Compare two tuples lexicographically: the first tuple is smaller if its first component is smaller; if first components are equal, compare the second components.

- If j > 0, i stays unchanged and j decreases by 1. The variant tuple decreases.
- If j = 0, the loop condition tells us i > 0. The statements decrease i by 1; j may jump up to M, yet the first component decreased so the new tuple is lexicographically smaller.

Both components belong to the natural numbers. Lexicographical order on a finite tuple of natural numbers is a well-ordering, so there cannot be an infinite strictly decreasing sequence of tuples. The loop terminates.

This technique is useful when an algorithm has multiple phases or inner counters are reinitialized. Higher-priority components must decrease when transitioning to a later phase; trailing components are allowed to increase when a higher-priority component decreases.

## 8. Traversing a finite structure

Some loops have no explicit counter variable. We can still prove termination by measuring the number of unprocessed objects.

Suppose an algorithm processes every vertex in the set of vertices reachable from a start vertex, and each vertex is enqueued only once. Let:

    V = number of reachable vertices not yet processed

The vertex set is finite. Each iteration removes a new vertex for processing, so the number of unprocessed vertices decreases by at least 1. Adding new neighbors to the queue does not increase the number of unprocessed vertices in the entire reachable set; it only determines processing order. Therefore, after finitely many iterations, no vertices remain to process and the queue is empty.

In a graph traversal implementation, one must guarantee each vertex is enqueued only once, usually by marking it visited as soon as it is added to the queue. If a vertex can be enqueued infinitely many times or the data has infinitely many vertices, the argument above no longer applies directly.

This example shows that a variant function does not have to be a numeric variable in the source code. It can be the size of a set defined from the algorithm's state.

## 9. Common mistakes when proving termination

### 9.1. Merely saying a variable changes

A variable can change without moving closer to the stopping condition. It may grow unboundedly or oscillate. One must prove a specific quantity strictly decreases in a suitable value domain.

### 9.2. Not proving a lower bound

If V decreases without a lower bound, we have not ruled out infinite descending chains. For instance, negative integers can decrease forever. Prove that V always belongs to the natural numbers or another well-ordered set.

### 9.3. Checking only one branch

If the loop body has multiple branches, check all branches that can loop back to the loop head. One branch that fails to decrease V can create an infinite execution sequence even if other branches always make progress.

### 9.4. Forgetting boundary cases

Check when the loop condition is false from the start, minimum variable values, and the case with only one unit of work left. In binary search, an interval of length 1 is a case where it is easy to get the midpoint formula wrong and repeat the same state.

### 9.5. Ignoring inner loops or function calls

If the loop body contains a non-terminating inner loop, the outer loop's variant function cannot prove the entire program terminates. Prove each nested part separately or use a variant tuple reflecting the full control state.

### 9.6. Using a decreasing real quantity without a discrete step bound

A decreasing positive quantity does not necessarily reach 0 in finitely many steps. The sequence 1, 1/2, 1/4, ... is a counterexample. If real numbers are used, one must additionally prove a fixed minimum decrement, a finite step count, or a suitable well-ordered structure.

### 9.7. Ignoring overflow and machine semantics

Mathematical arguments may assume unbounded integers, whereas programs run on fixed-width integer types. Addition can overflow, subtraction can wrap around or raise an error depending on the language. Then values in the program no longer obey the mathematical arithmetic used in the proof.

For example, a counter decrementing from 0 on an unsigned integer type can wrap around to a huge value instead of becoming negative. If the loop relies on the counter hitting 0, check the condition before decrementing and prove according to exact data-type semantics.

### 9.8. Confusing termination with efficiency

A strictly decreasing variant function proves there are not infinitely many iterations, yet does not necessarily give a useful time bound. A loop can decrement V from a huge value one unit at a time; it certainly terminates yet can still be very slow.

## 10. From variant functions to iteration count bounds

A variant function can provide an upper bound on the number of iterations if we know the minimum decrease.

Suppose:

- Initial V equals V₀, a non-negative integer.
- Each iteration decreases V by at least 1.
- V cannot be less than 0.

Then the number of iterations does not exceed V₀. This is a simple upper bound on iteration count, not necessarily a tight bound on running time.

If each iteration performs multiple operations, multiply the iteration count by the per-iteration cost or analyze per-iteration cost separately. If per-iteration cost depends on data, one cannot assume each iteration is O(1) by default.

### 10.1. Halving example

Consider:

    while n > 0:
        n = n // 2

For n a non-negative integer, choose V(n) = n. When n > 0:

    0 <= floor(n / 2) < n

V strictly decreases so the loop terminates. However, the bound V₀ = n only says the number of iterations does not exceed n, without accurately reflecting the rate of decrease.

Because each iteration halves n, after k iterations the value does not exceed initial n divided by 2 to the k, taking floor according to division rules. The required number of iterations is of order O(log n). Thus, a variant function can prove termination, while analyzing the rate of decrease helps derive a better iteration-count bound.

### 10.2. Variant functions and time complexity

Three levels of reasoning must be distinguished:

1. **Termination:** no infinite execution sequence exists.
2. **Iteration bound:** there is a limit on how many times the loop body executes.
3. **Time bound:** there is a limit on the total cost of operations across those iterations.

A qualitative termination proof may only show the loop is finite without giving a practical bound. To analyze efficiency, we must quantify the initial value, decrement size, per-iteration cost, and any relevant preparation or I/O costs.

## 11. Connection to recursion

The idea of a variant function is also used to prove that recursive procedures terminate. Instead of measuring state at the loop head, we measure problem size in each call.

For example, the procedure computing factorial of n has base case n = 0 and the next call uses n - 1. For n a non-negative integer, choose V(n) = n. Each recursive call decreases V by 1 and eventually reaches 0.

For recursive algorithms on trees, subtree size can serve as a variant function. For divide-and-conquer algorithms, each subproblem size is usually smaller than the current problem; however, if there are multiple recursive branches, one must prove every branch terminates. To analyze time, we also need to set up a recurrence relation describing the total cost of the calls.

Changing an argument does not automatically make recursion terminate. If a call produces a new call with equal or larger size without another mechanism ensuring progress, the call chain can be infinite.

## 12. Self-check exercises

### Exercise 1: Choosing a variant function

A loop has condition i < n, starts at i = 0, and increases i by 2 on each iteration. Assume n is a non-negative integer. Choose a variant function and prove the loop terminates.

**Reference answer:** One can choose V(i) = max(0, n - i). When condition i < n holds, V is positive. Each iteration increases i by 2, so V decreases by at least 1 until the condition becomes false. V is always non-negative and cannot decrease infinitely.

### Exercise 2: Spotting an incomplete argument

Someone proves a loop terminates by writing: “Variable x decreases after each iteration, therefore the loop stops.” Why is this argument insufficient?

**Reference answer:** The value domain and lower bound of x have not been specified. If x is an integer that can be arbitrarily negative in the mathematical model, it can decrease forever. If x is a positive real number, it can decrease along 1, 1/2, 1/4, ... without reaching 0. A variant function over a well-ordered set and a proof of strict decrease are needed.

### Exercise 3: Branch analysis

Consider the loop with non-negative integer i:

    while i > 0:
        if condition:
            i = i - 1
        else:
            i = i

Is the loop guaranteed to terminate?

**Reference answer:** No. Choosing V(i) = i, the first branch decreases V, but the second branch keeps V unchanged. If condition is always false, the loop makes no progress and runs infinitely. To prove termination, one must rule out execution paths repeating the second branch infinitely or modify the algorithm so every continuing branch decreases the variant function.

### Exercise 4: Nested loops

An outer loop runs i from 0 to n - 1. On each outer iteration, an inner loop runs j from 0 to m - 1. State two variant functions that can be used and a bound on inner-body executions.

**Reference answer:** For the inner loop, use V_inner = m - j; for the outer loop, use V_outer = n - i. The inner loop has at most m iterations per outer iteration; the outer loop has n iterations. The total number of inner-body iterations is n times m, i.e., O(nm).

### Exercise 5: Termination proof and time analysis

A loop repeatedly divides n by 2 using floor division until n equals 0. What does function V(n) = n prove? What additional argument is needed to obtain an O(log n) bound?

**Reference answer:** V proves termination because it is a non-negative integer and strictly decreases when n > 0. To obtain an O(log n) bound, one must use the property that each iteration reduces n by at least a factor of one-half; after k iterations, n does not exceed the initial value divided by 2 to the k. From this it follows that the number of iterations is proportional to the logarithm of the initial n.

## 13. Connection to total correctness proofs

When proving that a loop solves a problem correctly, organize the argument into two separate parts:

- **Loop invariant:** identify what is always true at the start of each iteration and why, when the loop stops, that leads to the required result.
- **Variant function:** identify a quantity in a well-ordered set and prove it strictly decreases after each continuing iteration.

The invariant explains why the result is right. The variant function explains why the process cannot continue indefinitely. Both must rest on the stated precondition and execution model.

When moving from proof to efficiency analysis, add quantitative information: initial value of the variant function, minimum decrease, number of operations per iteration, and data access costs. A good variant function can both clarify progress and suggest an iteration bound, yet complexity conclusions must be proved separately.

## 14. Key takeaways

A loop terminates when it cannot keep generating infinitely many loop-head states. Variant functions help prove this by mapping states into a well-ordered set, usually the natural numbers, and proving the value strictly decreases after every continuing iteration.

When writing a proof, specify the function, value domain, lower bound, decrease across all branches, and the assumption that each iteration body terminates on its own. Only then conclude that the loop terminates. Finally, combine the termination proof with a loop invariant to establish total correctness; further analyze the decrease rate and per-iteration cost to evaluate execution efficiency.
