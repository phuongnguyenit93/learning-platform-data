# Pseudocode and Language-Independent Expression

**Pseudocode** is a way of expressing the steps of an algorithm in language close to natural prose, combined with familiar logical constructs such as assignment, branching, loops, and function calls. The goal is for readers to understand **what the algorithm does and how it proceeds** before deciding to implement it in Java, Python, C++, or another language.

Good pseudocode can be translated into a program by someone else, traced by hand, evaluated for correctness, and used to estimate complexity. Pseudocode **is not** a programming language with a single universal syntax standard: different textbooks, teams, and courses may use different conventions, as long as they are defined and applied consistently.

## 1. What Does "Language-Independent" Mean?

Pseudocode describes the logic of an algorithm without tying it to the syntax, libraries, concrete data types, or runtime mechanisms of a specific language. For instance, "iterate through each element and count the positive numbers" can use a loop in Java, Python, or C++. What matters is **which state is examined, which condition is checked, and how the result is updated**, not curly braces or built-in function names.

However, language independence **does not mean ambiguity**. The author must still make clear:

- Input domain, validity conditions, and output meaning.
- Conceptual data types (integer, sequence, set, graph…), array indexing conventions, and operations.
- Execution order, branch conditions, variable updates, and termination conditions.
- Behavior in boundary scenarios, such as empty arrays or no solution found.

Pseudocode also differs from a **specification**: a specification states **what requirements the algorithm must satisfy**, whereas pseudocode proposes **how to execute** to meet those requirements. Two implementations may have completely different syntax yet realize the same pseudocode, or take different steps while still satisfying the same specification.

## 2. Common Conventions

Here is an illustrative set of notations, **not a mandatory syntax standard** for every document. When writing, pick one convention set and use it consistently.

| Meaning | Common Pseudocode Notation | Notes |
| --- | --- | --- |
| Assignment | `x ← 5` or `x := 5` | Mutates variable `x`; distinct from equality comparison. |
| Equality comparison | `x = 5` | Boolean expression, not an assignment statement. |
| Inequality comparison | `x ≠ 5` | Some documents write `x != 5`. |
| Relations | `<`, `≤`, `>`, `≥` | State clearly whether boundaries are inclusive or exclusive. |
| Logical operators | `AND`, `OR`, `NOT` | Used to combine or negate conditions. |
| Modulo / remainder | `a MOD b` | For examples in this lesson, `a ≥ 0` and `b > 0`. |
| Branching | `IF ... THEN ... ELSE ... END IF` | `ELSE` may be omitted if unnecessary. |
| Conditional loop | `WHILE ... DO ... END WHILE` | Evaluates condition before each iteration. |
| Indexed loop | `FOR i FROM ... TO ... DO` | Must specify step size and end bound. |
| Return result | `RETURN value` | Exits the current algorithm/function call. |
| Comment | `// explanation` | For readers, not a computation step. |

You can use **indentation** to denote blocks, or use closing keywords such as `END IF` and `END WHILE`. If both are used, they must be consistent. A line like "process the array appropriately" is not precise enough to count as a pseudocode step.

Conventions to declare when appropriate:

- **Indexing:** in this lesson's examples, the first element is `A[0]` and the last is `A[LENGTH(A) - 1]`.
- **FOR loops:** writing `FOR i FROM 0 TO n - 1` includes the bound `n - 1`; when `n = 0`, the loop runs **0 times**.
- **Integers:** mathematical integers or finite machine integers may be assumed; when implementing, pay attention to overflow, precision, and division semantics.
- **Parameters and data:** if the algorithm mutates an input array or structure in place, state this explicitly.

## 3. How to Write Verifiable Pseudocode

A helpful presentation starts with the **algorithm contract**, followed by the steps and finally why those steps are valid:

1. **Name and goal:** which specific problem must the algorithm solve?
2. **INPUT / preconditions:** what data is supplied, and which inputs are valid?
3. **OUTPUT / postconditions:** what exact meaning must the result have?
4. **Steps:** state variables, assignments, checks, branches, and loops in exact order.
5. **Termination condition:** which path reaches `RETURN`, and what guarantees progress?
6. **Verification:** trace by hand, analyze correctness, edge cases, and cost.

Example specification for the **greatest common divisor (GCD)** algorithm:

- **Input:** two nonnegative integers `a`, `b`, not both equal to `0`.
- **Output:** the largest positive integer dividing both `a` and `b`; denoted `gcd(a,b)`.
- **Not needed:** keyboard input, screen print statements, class structure, or specific libraries.

From this same specification, one may choose Euclid's algorithm, enumerating divisors, or another method. Pseudocode is where you express the **chosen algorithmic plan**.

## 4. Complete Example: Euclid's Algorithm for GCD

The central mathematical observation is: for `a ≥ 0` and `b > 0`, `gcd(a,b) = gcd(b, a MOD b)`. We can replace the pair `(a,b)` with `(b,r)`, where `r` is the remainder, without changing the GCD.

### Pseudocode

```text
ALGORITHM GCD_EUCLID(a, b)
    PRECONDITION:
        a, b are integers
        a >= 0 AND b >= 0
        NOT (a = 0 AND b = 0)
    POSTCONDITION:
        RETURN gcd(initial a, initial b), a positive integer

    WHILE b != 0 DO
        r <- a MOD b
        a <- b
        b <- r
    END WHILE

    RETURN a
END ALGORITHM
```

**How to read it:** while `b` is still nonzero, compute remainder `r`; move old `b` into `a`, then move `r` into `b`. When `b = 0`, `a` is the result. Using temporary variable `r` avoids ambiguity of simultaneous assignment. In the notation used here, `a <- b` is assignment; `a = b` is comparison.

Words like `PRECONDITION`, `POSTCONDITION`, `ALGORITHM`, and `END ALGORITHM` are structural labels for clarity; they are not automatically executed by a generic pseudocode interpreter.

### Hand Trace

Input `a = 48`, `b = 18`:

| Iteration | `a` before iteration | `b` before iteration | `r = a MOD b` | `(a,b)` after iteration |
| --- | ---: | ---: | ---: | --- |
| 1 | 48 | 18 | 12 | `(18, 12)` |
| 2 | 18 | 12 | 6 | `(12, 6)` |
| 3 | 12 | 6 | 0 | `(6, 0)` |

Since `b = 0`, the `WHILE` loop ends and the algorithm returns `6`. Every pair `(a,b)` in the table shares the same GCD. For `(15,0)`, the loop runs zero times and returns `15`; for `(0,7)`, it runs one iteration and returns `7`. The pair `(0,0)` is excluded right in the precondition because no largest positive GCD exists under the chosen definition.

### Why Is the Algorithm Correct and Guaranteed to Halt?

**Loop invariant:** at the start of each iteration, the GCD of the current pair equals the GCD of the original input pair. This holds before the first iteration; replacing `(a,b)` with `(b, a MOD b)` preserves it after each iteration. Upon termination with `b = 0`, we have `gcd(a,0) = a` for `a > 0`; combined with the invariant, the returned `a` is the desired GCD.

**Termination:** in an iteration with `b > 0`, the remainder always satisfies `0 ≤ a MOD b < b`. Thus the new value of `b` is a nonnegative integer **strictly smaller** than the old `b`. A strictly decreasing sequence of nonnegative integers cannot continue forever; eventually `b = 0`. The condition `b != 0` must not be omitted because `MOD 0` is undefined.

Under a computational model treating integer modulo as constant cost, Euclid's algorithm uses **O(log(max(a,b) + 1))** modulo iterations in the general case and requires only **O(1)** auxiliary variables. Bit-level cost analysis of operations on very large integers requires a finer cost model.

## 5. From Pseudocode to Java 17+

The pseudocode above is a design description; below is a **complete Java program that compiles and runs**. Name the file `EuclidDemo.java`:

```java
public class EuclidDemo {
    public static int gcd(int a, int b) {
        if (a < 0 || b < 0 || (a == 0 && b == 0)) {
            throw new IllegalArgumentException(
                    "a and b must be non-negative and not both zero");
        }

        while (b != 0) {
            int r = a % b;
            a = b;
            b = r;
        }

        return a;
    }

    public static void main(String[] args) {
        System.out.println(gcd(48, 18));
        System.out.println(gcd(15, 0));
        System.out.println(gcd(0, 7));
        System.out.println(gcd(17, 13));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac EuclidDemo.java
java EuclidDemo
```

Exact displayed output:

```text
6
15
7
1
```

| Idea in Pseudocode | Java Expression | Preserved Logic |
| --- | --- | --- |
| `WHILE b != 0 DO` | `while (b != 0) {` | Continue while second number is nonzero. |
| `r <- a MOD b` | `int r = a % b;` | Compute remainder before updating `a` and `b`. |
| `a <- b` | `a = b;` | Move current `b` into `a`. |
| `b <- r` | `b = r;` | Move remainder into `b`. |
| `RETURN a` | `return a;` | Return result and exit method. |

`public class`, `static`, semicolons, curly braces, and error-handling syntax belong to the **Java implementation**. They do not alter the mathematical proof of the algorithm. Conversely, when translating to another language, one must preserve **variable update order** and modulo semantics; swapping assignment order can break the algorithm.

To match the specification, the program checks the precondition and throws an exception when `a` or `b` is negative, or both are `0`. The Java code uses `int`; for inputs exceeding the `int` domain, the implementer must choose an appropriate representation. In this program, `System.out.println` only displays results for testing; the algorithm itself returns its result via `return`.

## 6. Another Example: Scanning a Sequence Without Depending on Language Loops

To see how pseudocode applies to sequence data as well, consider **counting positive elements**.

**Input:** array `A` of `n` integers, possibly empty; `n = LENGTH(A)`. **Output:** number of elements `A[i] > 0` for indices from `0` to `n - 1`. The input array is not modified.

```text
ALGORITHM COUNT_POSITIVE(A)
    count <- 0

    FOR i FROM 0 TO LENGTH(A) - 1 DO
        IF A[i] > 0 THEN
            count <- count + 1
        END IF
    END FOR

    RETURN count
END ALGORITHM
```

Here the `FOR` loop convention increments `i` by `1` after each iteration, includes the upper bound `LENGTH(A)-1`, and does not run if the lower bound exceeds the upper bound. For example, `A = [0, -2, 5, 3]` yields `2`. For `A = []`, the loop runs `0` iterations and returns `0`. Java's `for (int i = 0; ...)` syntax is not needed to express the idea.

A logically equivalent way to write it is:

```text
ALGORITHM COUNT_POSITIVE_WHILE(A)
    count <- 0
    i <- 0
    WHILE i < LENGTH(A) DO
        IF A[i] > 0 THEN
            count <- count + 1
        END IF
        i <- i + 1
    END WHILE
    RETURN count
END ALGORITHM
```

Both versions return the same result because they examine the exact indices `0, 1, ..., n-1` in order and increment `count` once per positive number. Before checking `A[i]`, `count` equals the number of positive elements in the already examined slice `A[0..i-1]`. When `i = n`, this invariant guarantees the final answer is correct. The condition `i < n` together with `i <- i + 1` ensures the `WHILE` loop terminates. Time complexity is **O(n)**, auxiliary space **O(1)**.

Comparing the two versions shows: **different presentation structures can still describe the same algorithm**. Yet if the `WHILE` version forgets to increment `i`, both its meaning and termination break immediately.

## 7. Pseudocode Compared to Other Algorithm Representations

| Representation | Strengths | Common Limitations | Best Suited When |
| --- | --- | --- | --- |
| Natural language description | Accessible, explains goals and intuition | Can be ambiguous about order or conditions | Introducing a problem, explaining intuition. |
| **Pseudocode** | Shows sequential, branching, and looping logic clearly with minimal syntax dependence | No single executable standard | Design, review, teaching, translating to multiple languages. |
| Flowchart | Visualizes paths and decisions | Hard to read for algorithms with many branches or large structures | Presenting short control flows, explaining branches. |
| Source code (Java/Python/...) | Compiles/runs, uses real types and libraries | Tied to language rules and environment | Implementation, testing, and deployment. |
| Formal specification | States requirements, invariants, or properties precisely | Requires notation and proof methods | Systems requiring rigorous correctness proofs. |

It is not always necessary to produce all five forms. For a short algorithm, an input/output contract and a few clear lines of pseudocode may suffice for a team to agree on the approach before coding.

**Controlled translation:** preserve preconditions and postconditions, determine what type represents each variable, translate loop bounds accurately, and test the same suite of cases across implementations. If the target language differs on overflow, integer division, floating-point comparison, or string semantics, adjust the representation and verify correspondence with the specification.

## 8. Common Mistakes When Writing Pseudocode

- **Writing vague statements:** "quick sort" or "handle suitable elements" does not precisely describe what the algorithm does. Specify comparisons, updates, and how the next step is chosen.
- **Confusing assignment with comparison:** `x <- y` mutates state; `x = y` tests a relation. Using one symbol for both without explanation easily causes confusion.
- **Omitting array indexing conventions:** one document starting at 0 and another at 1 for the same algorithm can cause off-by-one errors.
- **Not specifying loop bounds:** `FOR i FROM 1 TO n` must clarify whether `n` is inclusive, the step size, and the empty-domain case.
- **Updating variables in the wrong order:** in Euclid's algorithm, assigning `a <- b` before computing `r <- a MOD b` loses the old `a` and computes the wrong remainder.
- **No progress:** a `WHILE` loop whose condition stays true forever will never terminate.
- **Missing rules for invalid inputs:** `MOD 0`, accessing an empty array, or using uninitialized data all require preconditions or guard branches.
- **Confusing `PRINT` with `RETURN`:** printing a result does not automatically supply a value to the caller. State clearly whether output is a return value, mutated data, or an external side effect.
- **Copying target-language syntax verbatim:** a snippet full of `System.out.println`, `Scanner`, and Java classes may compile, yet fails as language-independent expression; mention implementation details only when needed.
- **Ignoring real operation costs:** pseudocode may treat integers as unbounded while implementations use finite types. When data can be large, specify cost models and representations.

## 9. Self-Review Checklist Upon Finishing Pseudocode

Before converting pseudocode into a program, answer these in order:

1. Can someone unfamiliar with Java or Python understand the inputs, outputs, and step order?
2. Are conventions for assignment, comparison, modulo, array bounds, and loops clear?
3. Could any boundary input cause an undefined operation, unhandled branch, or broken loop?
4. Where can each branch go; does the algorithm return the right output on all valid inputs?
5. For every loop, can you describe a variable or quantity **making progress toward termination**?
6. Can you trace every line of pseudocode on one normal example and one edge case?
7. Once implemented in a specific language, do data types and operator semantics still match the specification?

## 10. Practice Exercises with Solutions

**Exercise 1.** Using Euclid's pseudocode, trace `GCD_EUCLID(21, 14)`. **Solution:** `21 MOD 14 = 7`, updating `(a,b)` to `(14,7)`; next `14 MOD 7 = 0`, updating to `(7,0)`; returns `7`. Variable `b` decreases from 14 to 7 to 0.

**Exercise 2.** What does the positive-counting pseudocode return for `A = [-3, 0, 4, 1]` and `A = []`? **Solution:** returns `2` and `0` respectively; 0 is not positive, and an empty array has no elements to traverse.

**Exercise 3.** Someone changes the loop in `COUNT_POSITIVE_WHILE` to `WHILE i <= LENGTH(A) DO`. What goes wrong? **Solution:** when `i = LENGTH(A)`, the algorithm attempts to access `A[i]` out of bounds if the loop body stays the same. The right bound is `i < LENGTH(A)`.

**Exercise 4.** Can `RETURN a` in Euclid's algorithm be replaced with "print `a`"? **Solution:** if the specification requires returning a value to the caller, no; printing only produces a display side effect. Changing how output is delivered requires updating the specification and caller interaction.

**Exercise 5.** Write pseudocode to find the maximum value in a **nonempty** integer array. One solution:

```text
ALGORITHM MAX_VALUE(A)
    PRECONDITION: LENGTH(A) >= 1
    best <- A[0]
    FOR i FROM 1 TO LENGTH(A) - 1 DO
        IF A[i] > best THEN
            best <- A[i]
        END IF
    END FOR
    RETURN best
END ALGORITHM
```

Invariant: after processing `A[0..i]`, `best` is the maximum value in the examined slice. When `A` has a single element, the loop runs 0 times and returns that element. This also illustrates why the **nonempty array precondition** must be declared: if empty arrays were allowed, `best <- A[0]` would be invalid.

Pseudocode is most useful when readers can **trace, verify, and reimplement** it without guessing the author's intent. Language independence means independence from implementation syntax, while the algorithm's logic and contract must remain precise enough to check.
