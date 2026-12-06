# Specifying inputs, outputs, and validity conditions

An algorithm can only be evaluated as correct when we know precisely what data it must receive, what result it must produce, and which cases are considered valid. If these conditions remain ambiguous, two people may implement two different algorithms, produce two different results, and yet both believe they have met the requirement.

In the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, we learn how to evaluate the correctness, time, and memory of algorithms using appropriate analysis models. Specification is the starting point of that process: it defines the input domain that the algorithm needs to handle, the meaning of the output, and the assumptions on which correctness reasoning relies. Only when the input domain and output requirements are clearly defined can we prove that the algorithm meets the requirements and meaningfully analyze its cost in terms of input size.

After this lesson, you will be able to:

- Describe the input data domain using types, structures, value ranges, and constraints among components.
- Distinguish well-formed data, structurally valid data, and semantically valid data.
- Write the precondition, postcondition, and contract of an algorithm.
- Clearly specify the output when there are multiple answers, no answer, or invalid input.
- Derive important test cases, especially edge cases, from a specification.

## 1. Specification is a contract between requirements and an algorithm

An algorithm specification is a precise description of the required behavior of the algorithm. It answers three questions:

1. **What is the input?** What type and structure does the data have, what values is it allowed to take, and what relationships or limits exist?
2. **What is the output?** What type and shape does the result have, what does it represent, and what properties must it satisfy?
3. **What are the applicability conditions?** What is the algorithm allowed to assume about the input, and how must it handle cases where those conditions are not met?

This contract creates a clear boundary between the caller and the implementation of the algorithm. The caller is responsible for providing inputs that satisfy the published conditions. The algorithm is responsible for producing outputs that meet the corresponding requirements, while adhering to rules regarding errors and side effects.

A specification should not be treated as secondary documentation written after the source code already exists. The specification determines what the problem actually is. If a requirement only says “find an element in an array”, many questions remain unanswered: can the array be empty, is it sorted, should it return the value or the index, if there are multiple equal elements which one should be chosen, and what should be returned if not found? Each answer can lead to a different algorithm and different complexity.

## 2. Modeling input and output conditions

We can describe a problem using the following components:

- \(D\): the set of all data that can be represented in the input format.
- \(P(x)\): the predicate determining whether input \(x\) is valid.
- \(D_P = \{x \in D \mid P(x)\}\): the valid input domain.
- \(R\): the set of results that can be represented.
- \(Q(x, y)\): the predicate indicating whether result \(y\) satisfies the requirement for input \(x\).

For each valid input \(x\), the algorithm must produce a result \(y\) such that \(Q(x,y)\) is true. In a problem with a unique result, the requirement can be modeled as a function \(f: D_P \rightarrow R\), with \(y=f(x)\). In a problem with multiple acceptable results, we usually describe it using a relation \(Q\) rather than forcing the output to be a single unique value.

For example, for the problem of finding a path from vertex \(s\) to vertex \(t\), there may be multiple valid paths. The specification needs to state clearly whether any valid path may be returned, whether the shortest path must be returned, or whether a path must be chosen according to a specific tie-breaking rule. If only any path is needed, multiple different results can still satisfy the specification.

### 2.1. Preconditions and postconditions

A **precondition** is a proposition that must be true before the algorithm starts. It usually describes the valid input domain and the assumptions the algorithm is allowed to use.

A **postcondition** is a proposition that must be true when the algorithm terminates. It describes the relationship between the initial input and the returned result.

A contract is often written as a Hoare triple:

\[
\{P\}\ A\ \{Q\}
\]

Where \(P\) is the precondition, \(A\) is the algorithm or program, and \(Q\) is the postcondition. This notation means: if \(P\) is true before running \(A\), and \(A\) terminates, then \(Q\) must be true after running.

For example, for summing integers in an array:

- Precondition: \(A\) is a finite sequence of integers representable in the chosen data type.
- Postcondition: the result \(s\) equals the mathematical sum of all elements in \(A\).

\[
\{A \text{ is a valid sequence of integers}\}\ 
\operatorname{sum}(A)=s\ 
\{s=\sum_{i=0}^{n-1} A[i]\}
\]

This notation helps separate two things that are often mixed up: what condition is assumed when calling the algorithm, and what property the algorithm must guarantee.

### 2.2. Partial correctness and total correctness

A basic Hoare triple usually expresses partial correctness: if the algorithm terminates, the result satisfies the postcondition. To ensure the algorithm actually solves the problem, we also need to prove that it terminates for all valid inputs. Total correctness combines both requirements:

- **Correctness:** upon termination, the result satisfies the specification.
- **Termination:** the algorithm terminates in finitely many steps for every input in the committed domain.

Input and output specifications do not replace a termination proof, but they define the scope that the proof must cover. If the algorithm is only committed to handling non-empty arrays, we cannot use an empty-array case to refute that contract. Conversely, if an empty array belongs to the valid domain, the algorithm must have a defined behavior for this case.

## 3. Complete input description

A good input description requires more than variable names and data types. For each component, consider the following aspects.

### 3.1. Data types and structures

State clearly whether the input is a single number, string, array, matrix, tree, graph, record, or composite structure. If it is a nested structure, both its shape and the relationships among its parts must be described.

For example, “integer matrix” is not enough to describe a square matrix. If the algorithm requires a square matrix of order \(n\), the specification must require exactly \(n\) rows and each row having exactly \(n\) elements. For a graph, it is necessary to specify how vertices and edges are represented, whether the graph is directed or undirected, and whether parallel edges or self-loops are allowed.

### 3.2. Value ranges and bounds

Clearly state minimum and maximum values, sign, precision, and size limits. For instance:

- \(n\) is an integer and \(1 \le n \le 10^6\).
- Each element \(a_i\) belongs to the interval \([-10^9, 10^9]\).
- The input string has at most 4,096 Unicode characters.
- Edge weights are non-negative numbers.

Value bounds can directly affect numeric type selection and complexity. If the sum of \(n\) numbers can exceed the range of a 32-bit integer type, using a 32-bit type can cause overflow even if the mathematical formula is correct. If \(n\) can be very large, an \(O(n^2)\) algorithm might not meet the time limit.

### 3.3. Constraints between components

Some conditions cannot be expressed by checking each value individually. They describe relationships among multiple parts of the input, for example:

- Two arrays \(A\) and \(B\) have the same length.
- Array \(A\) is sorted in non-decreasing order.
- In a tree with \(n\) vertices, the number of edges equals \(n-1\) and the graph is connected.
- Each identifier in the list is unique.
- The total quantity of the groups does not exceed the resource limit.

These constraints are often premises for the algorithm. Binary search relies on the array's order; tree traversal algorithms rely on the tree structure; algorithms using a hash table for unique mapping need to know by what rule keys distinguish elements.

### 3.4. Meaning, units, and conventions

The data type may be right while the meaning is still wrong. A number `30` could mean 30 seconds, 30 minutes, or 30 degrees. An index may start from 0 or 1. A date-time may be interpreted in UTC or local time zone.

The specification should clearly state:

- Units of measurement and unit conversion rules.
- Indexing conventions, row/column order, and field order.
- Text encoding rules, case sensitivity, and Unicode normalization when relevant.
- Meaning of special values such as `null`, empty string, 0, or missing values.
- Epoch timestamps, time zones, and how non-existent or repeated times during daylight saving transitions are handled, if the problem involves time.

One should not assume by default that `0`, `null`, an omitted field, and an empty field have the same meaning. In many systems, they represent different states.

### 3.5. Size and resource model

For algorithm analysis, it is necessary to define what input size is measured by. For an array, size is usually the number of elements \(n\). For a graph, at least the number of vertices \(V\) and number of edges \(E\) are needed. For a string, it may be necessary to distinguish byte count, Unicode code point count, or character count according to the problem's convention.

If the data has multiple dimensions, all of them should not be merged into a single size variable when doing so obscures the cost structure. For example, a graph algorithm may have time depending on both \(V\) and \(E\). A matrix-processing algorithm may depend on the number of rows \(r\), number of columns \(c\), or the product \(rc\).

Resource limits can also be part of the contract: maximum size, allowed memory capacity, record count limits, or per-record size limits. These limits need to be aligned with the execution environment and the analysis goal.

## 4. Distinguishing validity layers of data

In practice, “valid input” often consists of multiple layers of conditions. Distinguishing them helps determine where to validate and what error message is appropriate.

| Validation layer | Question to answer | Example |
|---|---|---|
| Well-formed | Can the data be parsed according to the published syntax? | A JSON string with brackets and commas in the right places |
| Structurally valid | Are the fields and components present, of the right type, and of the right shape? | The `items` field is an array; each element has an `id` field |
| Semantically valid | Do the values satisfy the rules of the problem? | Start date is not after end date |
| Satisfies algorithm preconditions | Does the input meet the assumptions used by the algorithm? | The array is sorted before binary search |

For example, the string `"abc"` may be well-formed JSON and of string type, yet invalid if that field must contain a positive integer. An integer array may have the right type and value range, yet still fail to satisfy the precondition if the algorithm requires a sorted array.

Do not lump every case into one concept of “data error”. Classification helps the system return specific messages, helps the caller fix the right issue, and helps the analyst determine which assumptions the algorithm is allowed to rely on.

## 5. Unambiguous output description

An output specification needs to define both the representation form and the meaning of the result.

### 5.1. Type, shape, and meaning

Clearly state whether the algorithm returns a value, an index, a list, a structure, or a status. If the result is a list, specify whether the list can be empty, whether order matters, and whether duplicate elements are allowed.

For example, “return the elements satisfying the condition” is not clear enough. Does the result need to preserve the appearance order from the input? Should duplicate elements be removed? If no element satisfies the condition, return an empty list or a special status?

### 5.2. Completeness and uniqueness

The specification must state clearly whether the algorithm needs to return:

- Any single answer satisfying the condition.
- The first or last answer according to a defined order.
- All answers satisfying the condition.
- An optimal answer according to a criterion, such as minimum, maximum, or shortest.

If there are multiple optimal answers, it is necessary to decide whether any optimal answer is acceptable or whether a tie-breaking rule must be applied. For example, when there are multiple paths of the same shortest length, any path may be acceptable; it may also be required to choose the path with the lexicographically smallest sequence of vertex IDs. The second requirement is stricter and can change the algorithm.

### 5.3. No solution and invalid input

These two situations must be distinguished:

- **Invalid input:** data does not satisfy the precondition or cannot be interpreted according to the contract.
- **No solution:** input is valid, but no result exists that satisfies the problem requirements.

For example, an unsorted array is invalid input for a binary search contract requiring an ascending array. A sorted array that does not contain the target value is valid input and the result is “not found”.

The specification should clearly indicate how each case is represented: error code, exception, optional result type, sentinel value, or separate status. If a special value like `-1` is used, it must be guaranteed that this value cannot be confused with a valid result.

### 5.4. Numerical precision and side effects

For floating-point results, how precision is interpreted must be defined. Exact results in the integer domain may be required, or absolute/relative error within a threshold may be permitted. Exact floating-point equality comparison should not be used when the specification actually allows tolerance.

If the algorithm modifies the input, writes data externally, updates state, or consumes observable resources, those side effects also belong to the specification. For instance, a sorting function might sort the original array in place or return a new array. Both approaches can yield the same result sequence while having different behavior for the caller.

## 6. Examples of building specifications

### 6.1. Finding the maximum value in an array

Initial requirement: “Find the largest number in an array.” This statement lacks rules for empty arrays, element types, and the result.

A clear specification might be:

**Input**

- Array \(A\) of \(n\) integers.
- \(1 \le n \le 10^6\).
- Each element belongs to the integer range safely representable by the numeric type used by the implementation.

**Precondition**

\[
n \ge 1 \quad \land \quad \forall i,\ A[i] \in \mathbb{Z}
\]

**Output**

- Return an integer \(m\).
- \(m\) equals the largest value appearing in \(A\).

**Postcondition**

\[
m \in A \quad \land \quad \forall i \in [0,n-1],\ A[i] \le m
\]

This specification does not require returning the position where the maximum value appears. If the problem needs the position, a rule must be added: return the first position, the last position, or any position containing the maximum value.

Empty arrays are excluded from the valid domain. Another contract could allow empty arrays and return an optional result type, such as `None` when there are no elements. Both choices can be reasonable; what matters is choosing and publishing a single choice.

### 6.2. Binary search and index selection rules

Initial requirement: “Find \(x\) in a sorted array.” We need to clarify sort direction, indexing convention, the not-found case, and how duplicate elements are handled.

A concrete specification:

**Input**

- Array \(A\) of \(n \ge 0\) integers, 0-indexed.
- \(A\) is sorted in non-decreasing order: \(A[i] \le A[i+1]\) for all \(0 \le i < n-1\).
- The target value is an integer \(x\).

**Precondition**

\[
\forall i \in [0,n-2],\ A[i] \le A[i+1]
\]

**Output**

- Return the smallest index \(k\) such that \(A[k]=x\), if it exists.
- Return `-1` if no element equals \(x\).

**Postcondition**

If \(k=-1\), then:

\[
\forall i \in [0,n-1],\ A[i] \ne x
\]

If \(k \ne -1\), then:

\[
0 \le k < n \quad \land \quad A[k]=x
\]

And because the smallest index is required:

\[
k=0 \quad \lor \quad A[k-1] < x
\]

The last condition clarifies behavior when multiple elements equal \(x\). An algorithm that only returns any matching position might be correct for a weaker requirement, yet insufficient to meet this specification.

A point to note about cost: checking that the entire array is sorted takes \(O(n)\) time. If binary search is committed to running in \(O(\log n)\), the contract usually places the responsibility for ensuring array order on the caller or performs validation at another boundary. One cannot simultaneously require the algorithm to inspect every element on every call and claim the total time of the entire operation is \(O(\log n)\).

### 6.3. Checking a time interval

Suppose the input consists of start time \(s\) and end time \(e\). The requirement “check if a time interval is valid” remains ambiguous if the boundary convention is unknown.

We can choose the specification:

- \(s\) and \(e\) are two valid timestamps, both represented in UTC.
- The time interval is interpreted as half-open \([s,e)\): including the start time and excluding the end time.
- The validity condition is \(s < e\).
- The output is `true` when \(s < e\), and `false` otherwise.

The half-open convention prevents two consecutive intervals \([a,b)\) and \([b,c)\) from being considered overlapping at timestamp \(b\). If the problem uses a closed interval \([s,e]\), the boundary result will differ. Therefore, the boundary convention is part of the specification rather than an arbitrary implementation detail.

## 7. From specification to data validation

Validation is the process of verifying whether actual inputs satisfy the contract. Validation can be divided according to where responsibility lies:

- **At the input boundary:** parsing syntax, checking required fields, types, sizes, and semantic rules. This is usually the right place to generate error messages for the user or calling system.
- **At interfaces between components:** confirming important preconditions when data arrives from another component with a different trust level or contract.
- **Inside the algorithm:** maintaining invariants and optionally checking local assumptions when useful for reliability or debugging.

Not every precondition needs to be re-scanned on every call. If a function takes a sorted array and is used inside a program with clear validation boundaries, scanning the entire array before every binary search would change the cost from \(O(\log n)\) to \(O(n)\). The contract may stipulate that the caller must provide a sorted array; a component that produces the array bears responsibility for guaranteeing that property.

However, “the caller must guarantee” should not be used to skip defining responsibilities. The specification needs to indicate which party guarantees the condition and what happens if the condition is violated. For data coming from users or the network, data cannot be assumed trustworthy just because a downstream algorithm requires valid data.

### 7.1. Choosing behavior when data is invalid

A system can choose one of the following policies, depending on the problem:

1. **Reject:** return an error or throw an exception when the input violates the contract.
2. **Normalize:** convert data to a canonical form if the conversion has clear meaning, such as trimming whitespace from both ends of a name string.
3. **Skip elements:** only appropriate when the specification allows skipping faulty elements and defines how to report them.
4. **Use default values:** only appropriate when the default value has clear business meaning.

Data should not be silently modified according to a rule unknown to the caller. For example, automatically changing a negative number to 0 can hide an input bug and make the result look valid while being semantically wrong. If normalization modifies data, clearly document the transformation and whether the output is computed from the original or normalized data.

### 7.2. Numeric cases that require explicit rules

Specifications using numbers should consider the following cases:

- **Integer overflow:** can intermediate or final results exceed the representable range of the data type?
- **Non-finite floating-point values:** are `NaN`, `+Infinity`, and `-Infinity` accepted?
- **Rounding error:** exact comparison or comparison with a tolerance?
- **Division by zero:** is this invalid input, a case requiring a separate status, or an operation with a special convention?
- **Extreme boundary values:** are addition, multiplication, taking absolute value, or negation safe at the minimum/maximum value of the type?

For example, if the input is two 64-bit integers and the requirement is to compute the product, merely saying “return the product \(a \times b\)” is insufficient when the product may exceed the 64-bit range. The specification must choose how to handle it: restrict the input domain so the product is always representable, use arbitrary-precision integers, return an overflow error, or explicitly define arithmetic modulo a value.

## 8. Using specifications to design test cases

Testing does not replace specification. The specification is the basis for deciding which result is correct; testing selects concrete inputs to check whether an implementation adheres to that basis.

An effective approach is to partition inputs into equivalence classes: values processed according to the same rule. Then pick representatives from each class and pay attention to boundaries between them.

For the problem of finding the maximum value in a non-empty array, recommended cases include:

| Case group | Example | What to check |
|---|---|---|
| Single element | `[7]` | The result is the sole element |
| Increasing | `[-3, 0, 8, 12]` | The last element is the maximum |
| Decreasing | `[12, 8, 0, -3]` | The first element is the maximum |
| Contains negative numbers | `[-9, -4, -11]` | Does not default the maximum to 0 |
| Duplicate maximum values | `[2, 9, 9, 1]` | Returned value is correct; if position is required, must follow the position selection rule |
| Type boundary values | Minimum/maximum allowed values | No overflow or type mishandling |

For invalid inputs, the committed behavior must be tested separately. If empty arrays are forbidden, verify that the system rejects them in the exact manner described. If empty arrays are allowed and the result is optional, verify that the “no value” status is returned correctly.

Useful techniques include:

- **Boundary value testing:** test at the limit, just below the limit, and just above the limit.
- **Equivalence class testing:** pick representatives for each input group with the same behavior.
- **Property-based testing:** verify a property that must hold across many automatically generated inputs. For example, the result of a maximum-finding function must be an element of the array and not smaller than any element.
- **Differential testing:** compare against a simple, trustworthy solution on small inputs.

When writing tests, express expectations according to the postcondition rather than merely copying the implementation. For problems with multiple valid answers, tests should verify properties of the answer rather than forcing the result to equal a single answer not required by the specification.

## 9. Common specification mistakes

**Omitting edge cases.** Failing to state whether empty arrays, single-element lists, negative values, huge data, or duplicate elements are allowed. As a result, implementations behave inconsistently.

**Confusing invalid data with unsolvable problems.** A valid graph with no path from \(s\) to \(t\) is different from a malformed graph structure or one violating input conditions.

**Using qualitative words without defining them.** Words like “fast”, “nearest”, “first”, “unique”, “valid” need measurable criteria or concrete rules.

**Not specifying order and duplicates.** If the output is a list, it is necessary to clarify whether order is preserved and whether duplicates are removed.

**Not stating side effects.** A function may modify the input in place even when the caller expects the original data to remain intact.

**Specifications contradicting performance goals.** Requiring a full scan of the input for validation on every call while claiming total cost depends only logarithmically on input size is one example. It must be clearly specified which stage owns validation cost and who is responsible.

**Setting preconditions too strictly.** If an algorithm can handle an empty array naturally, forbidding empty arrays without reason narrows usability. Preconditions should reflect genuine problem requirements or necessary algorithm constraints.

**Not specifying types and representation domains.** A mathematical formula can be right while the implementation is still wrong due to overflow, precision loss, or unsafe type conversion.

## 10. Process for writing a verifiable specification

When receiving a requirement in natural language, perform the following steps in order:

1. **Identify objects and goal.** What kind of data does the algorithm process and what question must it answer?
2. **List all input components.** Record types, structures, value ranges, sizes, units, and representation conventions.
3. **Write constraints.** Include individual constraints, inter-component constraints, and assumptions needed by the algorithm.
4. **Define the valid domain.** Distinguish formatting errors, structural errors, semantic errors, and precondition violations.
5. **Describe the output.** State type, shape, meaning, completeness, ordering, tie-breaking rules, and precision.
6. **Specify special cases.** Define behavior for empty input, no solution, multiple solutions, or contract violations.
7. **State side effects and validation responsibilities.** Clarify whether data is modified, which component verifies each condition, and how errors are reported.
8. **Derive test cases.** Choose normal examples, boundary values, equivalence classes, and invalid inputs.
9. **Cross-check with analysis goals.** Define the input size variable and include validation costs in the execution stage to which they actually belong.

The following short template can be used to record the contract for an algorithm:

```text
Tên bài toán:

Đầu vào:
- Thành phần và kiểu dữ liệu:
- Miền giá trị và kích thước:
- Ràng buộc giữa các thành phần:
- Quy ước và đơn vị:

Điều kiện trước:
- ...

Đầu ra:
- Kiểu và hình dạng:
- Ý nghĩa:
- Quy tắc thứ tự, trùng lặp hoặc phá hòa:
- Độ chính xác và tác dụng phụ:

Điều kiện sau:
- ...

Trường hợp đặc biệt và lỗi:
- Đầu vào rỗng:
- Không có lời giải:
- Đầu vào không hợp lệ:

Kích thước dùng trong phân tích:
- ...
```

This template is not a mandatory form for every problem. For a simple function, a few lines of preconditions and postconditions may suffice. For a complex API or data-processing algorithm, more detail needs to be recorded so that parties can implement and test independently.

## 11. Self-check exercises

### Exercise 1: Clarifying requirements

A function receives a list of numbers and returns “the second number”. List at least four points that need clarification before implementing.

**Hint:** It is necessary to determine whether “second” means the element at the second position after sorting or the second largest distinct value; whether the list can be empty or have only one element; whether duplicate elements are counted multiple times; and what the result is when no suitable value exists.

### Exercise 2: Writing a postcondition

An algorithm receives an array of integers and returns the count of positive elements. Write the postcondition in words and in mathematical notation.

**Reference answer:** If the result is \(c\), then \(c\) equals the number of indices \(i\) in the range \(0 \le i < n\) satisfying \(A[i] > 0\):

\[
c = \left|\{i \mid 0 \le i < n \land A[i] > 0\}\right|
\]

The precondition needs to state that \(A\) is a finite sequence of integers and clearly specify the value range if the representation type is bounded.

### Exercise 3: Distinguishing two cases

A path-finding function takes a graph and two vertices \(s,t\). Give an example of invalid input and an example of valid input with no solution.

**Reference answer:** Invalid input could be a graph referencing a non-existent vertex, while the specification requires every edge endpoint to belong to the vertex set. Valid input with no solution could be a graph consisting of two disconnected components, in which \(s\) belongs to the first component and \(t\) belongs to the second component.

## 12. Connection to algorithm analysis

The specification determines the set of inputs we need to analyze. When we say an algorithm takes \(O(n \log n)\) time, we must know what quantity \(n\) measures and which inputs belong to the valid domain. For graphs, \(V\) and \(E\) are usually two independent variables that need to be kept. For matrices, the number of rows and number of columns can affect cost differently.

The output specification also affects complexity. Returning one element satisfying a condition can be cheaper than returning all elements; finding any path can have a different cost from finding a shortest path; returning an arbitrary optimal answer can differ from applying an extra tie-breaking rule. Therefore, complexity cannot be reliably analyzed without knowing precisely which results are accepted.

Finally, input validation cost needs to be placed accurately in the model. If each call must check \(n\) elements, that cost is \(O(n)\). If data has already been validated once and many subsequent operations share that guarantee, the validation cost can be amortized over the preparation phase. Which accounting fits depends on the contract and actual usage scenario.

A good specification aligns three activities: the caller knows what to provide, the implementer knows what to guarantee, and the analyst knows on which data domain to prove correctness and measure cost. That is the foundation for evaluating an algorithm as both meeting requirements and fitting input scale.
