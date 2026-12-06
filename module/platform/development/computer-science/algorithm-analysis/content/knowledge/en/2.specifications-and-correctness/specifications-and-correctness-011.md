# Why finite testing cannot replace a general proof

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we learn how to evaluate the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the chapter **Specification and Correctness**. The focus is distinguishing two questions: “Does the program run correctly on the tested cases?” and “Is the algorithm correct for every input in the specification?”. Testing provides evidence from concrete executions. A general proof provides an argument for the entire described input domain. The two activities complement each other, yet a large number of tests does not by itself turn finite evidence into a proof of a universal proposition.

## 1. Two different kinds of claims

When we say an algorithm is correct, we usually want to assert that for every valid input, the algorithm terminates and returns a result satisfying the specification.

This idea can be expressed with a quantifier:

\[
\forall x \in D,\quad P(x)
\]

Where:

- \(D\) is the domain of all valid inputs.
- \(P(x)\) is the proposition “the algorithm processes input x and the result satisfies the specification”.

A single test runs the program on one concrete input \(x_1\) and observes the result. If the result is right, we have only confirmed \(P(x_1)\). After many tests, we may confirm:

\[
P(x_1), P(x_2), \ldots, P(x_k)
\]

That still differs from proving:

\[
\forall x \in D,\quad P(x)
\]

If domain \(D\) is infinite, a finite set of tested inputs is usually only a tiny fraction of the domain. Even when every case in the test suite succeeds, there can still exist an untested valid input on which the program fails.

### 1.1. One counterexample can refute correctness

To refute a universal claim, finding a single counterexample suffices. If it is claimed that an algorithm is correct for every sorted array yet a valid array is found on which the algorithm returns a wrong result, that claim is refuted.

Conversely, to confirm a universal claim over an infinite domain, one cannot merely list finitely many successful inputs. An argument covering every case is needed, usually based on algorithm structure, induction, invariants, or a suitable theorem.

This creates an important asymmetry:

- One reproducible bug can be enough to prove the program has a flaw.
- Many successful runs only show the program is right on the executed cases, unless the input domain has been exhausted systematically and completely.

### 1.2. Testing answers questions about executed runs

A test result is meaningful when we know:

- What input was used?
- What environment and execution configuration were used?
- How was the expected result determined?
- What did the program actually return?
- Were there errors, exceptions, hangs, or resource limit violations?

Testing can reveal that a program returns wrong values, fails to terminate, accesses out of bounds, or violates memory limits on a concrete case. It can also raise confidence when many different test classes succeed.

However, testing does not by itself explain why the algorithm is always correct. It observes the behavior of a number of executions under chosen conditions.

## 2. How large can an input domain be?

The difference between finite testing and a general proof becomes clear when looking at the size of the input domain.

An integer array of length n can have vast combinations of values. If each element belongs to a range of m values, the number of arrays of exact length n is:

\[
m^n
\]

If length is allowed to grow without bound, the total number of valid arrays is infinite. Testing even thousands or millions of arrays still does not cover that domain.

For inputs with multiple components, the number of cases grows even faster. A problem can take graphs, strings, matrices, large integers, tree structures, or combinations of parameters. The valid domain must be specified before speaking about test coverage.

### 2.1. Even small sizes can have many cases

Suppose an array has length 5 and each element is an integer from 0 to 9. The number of possible arrays alone is already:

\[
10^5 = 100\,000
\]

If elements can take larger values or length grows, the input domain expands rapidly. For graphs, the number of distinct structures by vertex count also grows sharply. For strings, each position can hold a character from the allowed alphabet.

Therefore, “tested lots of data” is not a precise description of coverage. We need to know which case classes have been tested and which classes remain unexamined.

### 2.2. Boundary cases often expose bugs

Bugs frequently appear at the boundaries of conditions or sizes:

- Empty arrays and single-element arrays.
- First index and last index.
- Minimum, maximum, or near-type-limit values.
- Already ordered, reverse-ordered, or duplicate-heavy inputs.
- Non-existent target results.
- Sizes just below, equal to, and just above a threshold.
- Graphs with no edges, one vertex, or multiple connected components.
- Empty strings, single-character strings, or strings with repeated characters.

Systematically selecting boundary cases increases the chance of finding bugs. However, a list of boundary cases is still finite; it is an input-selection strategy, not a proof that no bugs remain.

## 3. Example: a binary search bug that only surfaces on a one-element segment

Consider binary search on a sorted array. Each step compares the middle element with the target value, then shrinks the search segment.

A buggy version might be written as:

~~~text
BINARY-SEARCH(A, left, right, x):
    while left < right:
        mid = floor((left + right) / 2)

        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1

    return NOT_FOUND
~~~

The issue lies in the loop condition. When the search segment has exact one element left, i.e., left = right, the loop stops immediately without comparing the remaining element.

Example:

~~~text
A = [4]
left = 0
right = 0
x = 4
~~~

Condition left < right is false from the start. The function returns NOT_FOUND even though 4 is in the array. This is a valid counterexample refuting the correctness claim.

A test suite containing only multi-element arrays where targets often sit right in the middle might miss the bug. We can add cases with targets at the start, end, in the final single-element segment, and absent. Those cases make the test suite better, yet a finite test suite still does not cover all sorted arrays.

The correct version must preserve the ability to check every element in the remaining segment:

~~~text
BINARY-SEARCH(A, left, right, x):
    while left <= right:
        mid = floor((left + right) / 2)

        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1

    return NOT_FOUND
~~~

Condition left <= right allows processing a segment of exact one element. Only when the segment is empty, left > right, does the algorithm conclude not found.

This example shows testing can uncover a concrete boundary bug. An invariant proof explains why every segment narrowing still retains the ability to find x if x is in the array.

## 4. What does a general proof cover?

A correctness proof does not need to list every input. It relies on the structure of the algorithm and properties maintained during execution.

Typically, a proof needs to clarify:

1. **Specification:** which inputs are valid and which results are considered correct.
2. **Initialization:** the algorithm starts in a state satisfying the required property.
3. **Maintenance:** each execution step preserves that property.
4. **Termination:** the algorithm does not continue indefinitely.
5. **Postcondition:** upon termination, the state or result satisfies the specification.

The concrete proof method depends on the algorithm. Loops usually use invariants; recursive algorithms usually use induction; graph algorithms may use arguments about visited vertex sets or path structure.

### 4.1. Example invariant for binary search

For array A sorted in non-decreasing order, at the start of each iteration, we maintain the invariant:

> If x appears in the array, then at least one position containing x still lies in the index range from left to right.

The proof consists of three parts.

**Initialization.** Initially the search range is the entire array. If x appears in the array, that position lies in this range. The invariant holds.

**Maintenance.** Let mid be the middle index.

- If A[mid] = x, the algorithm returns a valid position.
- If A[mid] < x, because the array is sorted, every element at position at most mid is at most A[mid], hence smaller than x. If x exists, it must lie to the right of mid. Updating left = mid + 1 preserves the invariant.
- If A[mid] > x, every element at position at least mid is at least A[mid], hence larger than x. If x exists, it must lie to the left of mid. Updating right = mid - 1 preserves the invariant.

**Termination.** Each step makes the search range shorter. Eventually, the algorithm returns when x is found or when left > right. If the range is empty while the invariant still holds, no position containing x can remain in the array; thus NOT_FOUND is the right result.

This argument applies to every finite sorted array and every value x, regardless of how many arrays we have tested.

### 4.2. Correctness also requires termination

An algorithm can preserve a true property at every step yet never terminate. Then it fails to fulfill its task of returning a result.

To prove termination, one usually chooses a non-negative integer quantity that strictly decreases after each iteration. For binary search, the length of the search range is such a quantity. Each step decreases the length, so in finitely many steps the range becomes empty or a result is found.

In other algorithms, the decreasing quantity may be the number of unprocessed elements, remaining edges in a process, or another well-ordered quantity. The decrease condition must be proved across all possible branches.

### 4.3. Partial correctness and total correctness

Two concepts are commonly distinguished:

- **Partial correctness:** if the algorithm terminates on a valid input, the returned result satisfies the postcondition.
- **Total correctness:** the algorithm terminates on all valid inputs and the returned result satisfies the postcondition.

A program caught in an infinite loop can satisfy a partial correctness argument in a logical sense, yet still fail to solve the problem because it returns no result. Therefore, a termination proof is a necessary component when total correctness is required.

## 5. What can good testing achieve?

Finite testing does not replace a general proof, yet plays a huge role in software development. It helps uncover bugs in real code, verify integration behavior, and discover cases that the initial model or assumptions did not account for.

### 5.1. Example testing and boundary testing

Example testing confirms typical scenarios. Boundary testing focuses on the edges of data domains and conditions.

For a function searching for an element in an array, a basic test suite might include:

| Group | Illustrative input | What to check |
|---|---|---|
| Empty | [] | No out-of-bounds access and returns exact result |
| Single element | [8] | Found and not found |
| Multiple elements | [2, 4, 6, 8] | Found at start, middle, end |
| Duplicates | [1, 2, 2, 2, 5] | Meets specification regarding returned position |
| Non-existent | [1, 3, 5], search 4 | Returns not-found status |
| Boundary values | Elements near type limits | No overflow or wrong comparison |

Test suites must be based on the specification. If the specification only requires returning any position containing x, do not mark a valid result wrong merely because it is not the first position. Conversely, if the specification requires the first position, check that exact condition.

### 5.2. Equivalence partitioning testing

Equivalence partitioning divides the input domain into classes predicted to be handled the same way by the algorithm. We pick representatives from each class.

For example, for a function checking whether a number lies in interval [L, R], one can partition into:

- Less than L.
- Equal to L.
- Strictly between L and R.
- Equal to R.
- Greater than R.
- Invalid inputs if the specification allows error checking.

This division avoids picking inputs arbitrarily. However, class representativeness is a test-design hypothesis; if there is an unrecognized boundary or interaction, bugs can still be missed.

### 5.3. Property-based testing

Instead of hardcoding only specific inputs and expected outputs, property-based testing checks relationships that must hold across many automatically generated inputs.

For example, for a sorting function S:

- The result must have the same number of elements as the input.
- The result must be sorted in non-decreasing order.
- The result must contain the exact multiset of original elements.

These properties can catch bugs that a few concrete examples miss. However, test properties also need to be defined accurately. If a property is weak or wrong, a program can pass tests even without satisfying the full specification.

### 5.4. Fuzzing and random input generation

Fuzzing generates many inputs, often structured or mutated from seed data, and observes failures such as crashes, hangs, invalid results, or property violations.

Fuzzing is useful because it can explore input combinations a test author would not think of. When a bug is found, save the failing input to create a regression test, helping ensure that bug does not reappear after fixing.

Even after running millions of times, fuzzing still surveys only inputs produced by the generator during execution time. If the generator fails to produce an important input class, bugs in that class may never be discovered. Running longer increases the chance of finding bugs, not create a universal proof.

### 5.5. Differential testing

Differential testing compares two implementations of the same specification, such as an optimized algorithm against a simpler, easier-to-verify reference version.

Given generated inputs:

1. Run both programs on the same input.
2. Compare results against the specification.
3. If they differ, save the input and shrink it to find a minimal diverging case.

The reference version can also have bugs. Therefore, differential testing does not by itself prove which version is right; one must know the trustworthiness of the reference program or compare against an independent specification.

### 5.6. Relational testing when answers are unknown beforehand

Some problems make it hard to produce expected results for each input. In such cases one can check relationships across runs, called metamorphic testing.

Examples:

- Sorting an array and sorting the result again must yield the same sequence.
- Adding the same constant to every element of two arrays preserves order relations between corresponding elements.
- Permuting edge order in a graph's edge list should not change connectivity results.
- Renaming vertices via a one-to-one mapping must preserve connected components and corresponding adjacency relations.

These relations help check when no easy oracle exists. However, each relation confirms only part of the specification; it does not by itself replace a general proof.

## 6. Why does increasing test count still not become a proof?

There are three main reasons.

### 6.1. The input domain can be infinite

With unbounded integers, arbitrary strings, or graphs with arbitrary vertex counts, inputs cannot all be enumerated by a finite test suite. We can pick good representatives, yet still have not tested every case.

### 6.2. Bugs can depend on rare combinations

A bug may appear only when multiple conditions coincide, such as:

- Size is a multiple of a specific number.
- Data has exact one duplicate element at a boundary position.
- A recursive branch is taken only when two parameters simultaneously hit special values.
- Addition overflows only when both values are near the data type limit.
- A tree structure becomes deeply skewed only after a specific sequence of updates.

If the generator or test designer fails to produce that combination, increasing run counts may still fail to detect the bug.

### 6.3. Test suites do not prove all execution paths

One input may trigger one execution path, while another input triggers different conditional branches, loops, or states. Especially in systems with state, concurrency, or time-varying data, the number of execution paths can be huge.

Statement or branch coverage indicates which code parts were executed during the test suite. It does not prove every possible state is safe, nor guarantee every condition combination was checked.

## 7. When can finite testing be complete?

One should avoid the extreme conclusion that finite testing can never confirm correctness. If the input domain is genuinely finite and we test the entire domain following a complete procedure, exhaustive testing can confirm behavior on that domain, under assumptions about the environment and oracle.

For example, a function taking an 8-bit integer has a finite value domain. If the function only takes a single 8-bit integer, we can run all possible input values. For an input structure with multiple 8-bit fields, the number of combinations can be huge yet still finite.

For exhaustive testing to be valid, one must ensure:

- The entire input domain has been precisely identified.
- The generator truly enumerates every element in the domain without omission.
- Every input is run and its result is checked against a trustworthy specification.
- The execution environment has no hidden state altering results.
- There is no uncontrolled randomness.

If we only test all inputs of length at most 10, we have verified that bounded domain. The conclusion does not automatically extend to length 11 or greater.

This is exhaustive checking on a finite domain or bounded verification. It can be very useful, yet the covered bound must be stated explicitly.

## 8. Proof and testing: two complementary layers of evidence

Their roles can be seen in the following table:

| Aspect | General proof | Finite testing |
|---|---|---|
| Scope | All inputs in specification, if proof is valid | The inputs and environments executed |
| Goal | Establish true proposition by reasoning | Uncover bugs and observe behavior |
| Failure outcome | A flawed reasoning step or counterexample to the proof | A failing run can provide a counterexample |
| Success outcome | Guarantee within assumptions and model | Increase confidence on tested cases |
| Limitations | Can be hard to construct, depends on specification and modeling | Can miss inputs, branches, or states |
| Target | Algorithm, model, or proved code | Actual implementation and runtime environment |

A good development process typically combines both:

1. Write a specification to know what must hold.
2. Prove the algorithm at an abstract level.
3. Implement the algorithm.
4. Test examples, boundary cases, and properties.
5. Use fuzzing or differential testing to find unpredictable bugs.
6. When a bug is found, save the counterexample and add a regression test.
7. When fixing code, recheck whether the algorithm-level proof still applies to the implementation.

Proofs can miss bugs in the step translating from algorithm to source code. Testing can find implementation bugs not reflected by the abstract model. Combining them raises both theoretical assurance and practical confidence.

## 9. From algorithm proof to program assurance

An important point is that proving an algorithm on paper does not automatically prove every implementation of that algorithm is correct.

There can be multiple layers to consider:

- **Specification:** problem requirements are accurately described.
- **Algorithm:** abstract steps are proved to satisfy the specification.
- **Source code:** the program faithfully implements the algorithm's steps.
- **Compilation and execution:** compiler, libraries, data types, and environment execute the program under the required assumptions.

For example, the binary search proof uses exact computation of mid over mathematical integers. Yet if source code computes left + right using a bounded integer type, the addition can overflow before dividing by two. Then machine code may no longer execute the exact arithmetic proved on paper.

A safer way to write it in environments with overflow risk is computing mid from the difference, such as:

~~~text
mid = left + floor((right - left) / 2)
~~~

This still requires ensuring right - left lies within the valid representable range and indices are used properly under the data type. Proving the algorithm and testing on actual numeric types must work together to detect gaps between the model and the program.

In critical systems, formal verification can be used to prove properties of source code, function contracts, or state models. Even then, the scope of assurance still depends on what was modeled and assumptions about the compiler, runtime, hardware, or libraries.

## 10. Evaluating the trustworthiness of a test suite

A test suite has value not merely because it has many cases. We must examine the quality of the cases and how results are checked.

### 10.1. Is the oracle trustworthy?

The oracle is the mechanism determining the right result for comparison. It can be a manually computed result, a reference implementation, a property, or a metamorphic relation.

If the oracle is wrong, the test suite can mark a program right when it is actually wrong, or mark it wrong when the result is valid. For complex problems, use multiple independent verification sources when possible.

### 10.2. Do inputs cover the important classes?

Make a list of equivalence classes, boundaries, unusual cases, and conditional branches. Cross-check the test suite against this list to find gaps.

### 10.3. Is the full postcondition checked?

Do not check only part of the result. For a sorting algorithm, checking whether the output array is ascending is not enough; the program could drop or duplicate elements. Check both ordering and preservation of the input multiset.

### 10.4. Are bugs reproducible?

A good bug report should be saved with input, code version, configuration, and details needed to reproduce it. After fixing, that case should become a regression test. This helps catch the bug if it returns in later changes.

### 10.5. Are resource limits tested?

An algorithm may return right results on small inputs yet overflow the stack, run out of memory, or run too slowly on large inputs. Load tests and performance tests help uncover operational issues, yet their results still apply only to the measured workload. Complexity analysis and bound proofs remain necessary to predict trends at larger scale.

## 11. Practical workflow combining proof and testing

For a new algorithm, one can proceed in the following order:

1. **Write the specification:** define input domain, preconditions, output, and postconditions.
2. **Select properties to prove:** correctness, termination, invariants, or resource bounds.
3. **Construct proofs:** use loop invariants, induction, decreasing quantities, or suitable arguments.
4. **Create a basic test suite:** include typical examples, empty inputs, small sizes, and boundary cases.
5. **Add property-based tests:** verify relationships that must always hold on outputs.
6. **Generate diverse data:** use fuzzing, seeded random testing, and differential testing when appropriate.
7. **Analyze coverage:** inspect which statements, branches, conditions, and data classes were tested.
8. **Save counterexamples:** every discovered bug needs a stable reproducible case.
9. **Reconcile code with proof:** check assumptions on arithmetic, indices, state, and data structures in the implementation.
10. **State limitations explicitly:** state the proved domain, tested domain, and remaining assumptions.

When reporting, use precise language. “Passed 500 generated test cases” is a verifiable result. “Proved correct” should only be used when there is a valid general argument within the specification's scope.

## 12. Common misconceptions

**“Passing all existing tests means no bugs remain.”** That only confirms the cases in the test suite. The suite may not yet contain a bug-triggering input.

**“More tests eventually equal a proof.”** Quantity does not replace comprehensive reasoning. A million inputs can still miss a simple boundary condition.

**“If no counterexample has been found yet, the algorithm is correct.”** Not having found a counterexample does not mean no counterexample exists.

**“A paper proof guarantees source code is right.”** An algorithm proof must be connected to actual code. Differences in numeric types, indices, evaluation order, or libraries can break assumptions.

**“100% branch coverage proves correctness.”** Coverage tells which branches were executed at least once as measured. It does not prove every value, state, or interaction is right.

**“Random testing finding no bugs means no rare bugs exist.”** The generator might rarely or never produce the needed input. Data generation distribution directly affects detection capability.

**“We can exhaustively test all small sizes and infer all large sizes.”** Testing a small domain confirms the small domain. Extending the conclusion requires proving a general rule.

## 13. Self-check exercises

**Exercise 1.** A function is tested correctly on 10,000 integer arrays of lengths from 1 to 100. Can we conclude the function is correct for all integer arrays? Explain.

**Exercise 2.** A binary search program passes every test in the test suite. Name three input classes that might still be missing and explain why they matter.

**Exercise 3.** A sorting function returns an ascending array on every test. Why is checking ascending order alone insufficient to confirm the sorting specification?

**Exercise 4.** An input domain consists of all 8-bit unsigned integers. Under what conditions can exhaustive testing verify the function across that entire domain?

**Exercise 5.** A fuzzer runs for 24 hours without finding a bug. State the exact conclusion the development team can report.

**Exercise 6.** Explain why a single counterexample can refute the claim “the algorithm is correct for every valid input”, whereas thousands of passing tests are insufficient to confirm that claim on an infinite domain.

### Suggested answers

1. We can only conclude the function gave right results on the 10,000 tested arrays. There is no guarantee for lengths over 100 or other ungenerated arrays.
2. Missing classes may include empty or single-element arrays, targets at the first/last element or in a single-element remaining segment, and the case where the target does not exist. These cases check stopping conditions and index update boundaries.
3. An ascending output can still drop elements, add elements, or alter values. In addition to ascending order, one must check that the output is a permutation of the input.
4. One must enumerate all 256 values, run each value, have an accurate oracle for each result, and control any influencing environmental state. The conclusion applies only to the specified 8-bit domain.
5. One can report that fuzzing ran for 24 hours on the recorded generator, configuration, and seed without finding bugs. One cannot conclude that no bugs exist.
6. A universal proposition needs only one falsifying case to be false. Passing tests confirm each tested case; on an infinite domain there can always remain an untested input.

## Conclusion

Finite testing and general proofs produce two different kinds of evidence. Testing observes the program on concrete inputs, which is very useful for finding counterexamples and uncovering implementation bugs. Proofs use reasoning about algorithm structure to establish correctness across the entire specified domain.

A good test suite can substantially raise confidence, yet run count does not replace a universal argument. Conversely, an algorithm proof also needs to be connected to source code and the execution environment. With clear specifications, rigorous proofs, purposeful testing, and saved counterexamples, we have a firmer foundation to evaluate a solution for both correctness and operational reliability.
