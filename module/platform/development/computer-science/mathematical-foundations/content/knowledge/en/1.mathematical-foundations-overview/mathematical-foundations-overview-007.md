# Distinguishing mathematical models from computer representations

In computer science, a problem is often described using mathematical objects such as numbers, sets, relations, functions, or graphs. When implementing a program, those abstract objects must be encoded into bits, data types, and finite data structures. These two layers are closely related but not identical: **a mathematical model describes the meaning and rules of the problem; a computer representation specifies how the program stores and manipulates that model**.

Being able to distinguish the two layers helps us choose suitable data structures, recognize the limits of data types, prove algorithms correct, and avoid confusing an implementation detail with the nature of a mathematical object. This is a foundational skill of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module: we use logic, sets, relations, functions, proofs, induction, and discrete mathematics to model problems with mathematical notation and structures, reason about correctness, and analyze algorithm growth.

## 1. What does a mathematical model describe?

A mathematical model is an abstract description of the problem domain. It specifies:

- **Objects:** the entities to consider, such as integers, users, graph vertices, or states of a system.
- **Sets and value domains:** which objects are permitted to appear, such as vertex set `V`, edge set `E`, or the domain of a function.
- **Relations and operations:** how objects relate or transform, such as the order relation `≤`, set union, or integer addition.
- **Constraints and properties:** conditions the model must satisfy, such as an undirected graph having symmetric edges, or a function assigning exactly one value to each element in its domain.

The model focuses on the logical meaning of the problem. It does not need to decide which memory region data resides in, how it is arranged, or how many bytes it uses.

For example, the set `{2, 4, 6}` is defined by its elements. By mathematical definition, the order in which elements are written does not change the set and an element does not appear multiple times. We have:

\[
\{2,4,6\}=\{6,2,4\}, \qquad 4\in\{2,4,6\}.
\]

These are statements about the meaning of the set, not descriptions of a specific memory layout.

## 2. What does a computer representation determine?

A representation is a convention mapping a mathematical object to data that a computer can store and process. A concrete representation typically depends on:

- Data types and value domains supported by the language or hardware.
- Storage structures such as arrays, linked lists, hash tables, trees, or matrices.
- Rules for encoding, decoding, comparing, and updating data.
- Memory limits, arithmetic precision, and time cost of operations.

For instance, the set `{2, 4, 6}` can be represented by an array `[2, 4, 6]`, a list, a search tree, or a hash table. An array has positional order and can contain duplicate elements; a mathematical set does not. Therefore, if an array is used to implement a set, the program must maintain the convention of not adding an element that already exists and not treating array order as the meaning of the set.

| Aspect | Mathematical model | Computer representation |
|---|---|---|
| Goal | Define meaning, objects, and rules | Store data and execute operations |
| Scope | Can be abstract or infinite | Limited by data types and resources |
| Order | Meaningful only when specified by the model | Often arises from storage structure |
| Uniqueness | By definition of the object | Must be enforced by structure or code |
| Cost | Does not by itself specify time or memory | Has concrete time and space costs |
| Correctness | Determined by definitions and theorems | Must ensure data and implemented operations match the model |

## 3. Relationship between model and representation

The problem-solving process can be pictured as a chain:

```text
Miền bài toán thực tế
        |
        v
Mô hình toán học
(đối tượng, quan hệ, ràng buộc)
        |
        v
Biểu diễn dữ liệu
(kiểu dữ liệu, cấu trúc, mã hóa)
        |
        v
Thuật toán và chương trình
        |
        v
Kết quả được diễn giải theo miền bài toán
```

The model helps determine what the program needs to compute. The representation helps decide how to compute it in a finite environment. One model can have multiple representations; different choices can change performance and code complexity, but must not alter the meaning the program needs to preserve.

To express this requirement, let `M` be the set of valid objects in the model and `D` be the set of valid data states in the program. A decoding function or abstraction function can be denoted:

\[
\alpha: D\rightarrow M.
\]

`α(d)` tells which mathematical object the data state `d` represents. If `enc` is a function encoding a mathematical object into data, a basic requirement is:

\[
\alpha(enc(m))=m.
\]

In other words, encoding and then decoding must recover the original object within the supported representation range. For a mathematical operation `f` and its corresponding implemented operation `f_D`, correctness also requires the result after execution to carry the same meaning:

\[
\alpha(f_D(d))=f(\alpha(d)),
\]

for valid inputs on which the operation is defined. This formula is a general view of how an implementation must preserve the semantics of the model.

## 4. Example: one graph has many representations

An undirected graph can be modeled by the pair:

\[
G=(V,E),
\]

where `V` is the set of vertices and `E` is the set of edges. For a simple undirected graph, each edge is an unordered pair of two distinct vertices. If `{A,B}` belongs to `E`, then the edge connecting `A` and `B` exists; writing `{B,A}` does not create a different edge.

Consider the model:

\[
V=\{A,B,C,D\},\qquad E=\{\{A,B\},\{A,C\},\{B,D\}\}.
\]

This is the mathematical structure. We can represent it in multiple ways:

**An adjacency list** stores the neighboring vertices of each vertex:

```text
A: B, C
B: A, D
C: A
D: B
```

**An adjacency matrix** uses a matrix `A` with `A[i][j] = 1` when there is an edge between the two corresponding vertices:

|   | A | B | C | D |
|---|---:|---:|---:|---:|
| A | 0 | 1 | 1 | 0 |
| B | 1 | 0 | 0 | 1 |
| C | 1 | 0 | 0 | 0 |
| D | 0 | 1 | 0 | 0 |

The two structures above differ in form and cost, yet both represent the same graph. With an adjacency list, iterating over neighbors of vertex `v` takes time proportional to the degree of `v`; memory is usually proportional to `|V| + |E|`. With an adjacency matrix, checking a specific edge can be done in constant time, but memory is proportional to `|V|²`. Therefore, adjacency lists usually suit sparse graphs, while adjacency matrices can be convenient when graphs are dense or edge checks are frequent.

When switching from an adjacency list to an adjacency matrix, the model `G=(V,E)` does not change. If a program accidentally omits an edge, adds a wrong edge, or records only one direction for an undirected graph, the representation no longer accurately reflects the model.

## 5. Example: mathematical integers and finite integer types

In mathematics, the set of integers `ℤ` is unbounded above and below. A typical computer integer type can only represent a finite domain.

For example, a 32-bit signed integer in two's complement representation typically has the range:

\[
-2^{31}\leq n\leq 2^{31}-1.
\]

The mathematical value `2^{31}` is still a valid integer in `ℤ`, but cannot be represented exactly by a 32-bit signed integer type. If addition exceeds the data type limit, the result depends on the rules of the language and execution environment. In Java, adding two `int` values can overflow and wrap around according to the 32-bit representation:

```java
int max = Integer.MAX_VALUE;
int next = max + 1;

System.out.println(next); // -2147483648
```

This result does not contradict arithmetic on `ℤ`; it shows that operations on the `int` type have their own finite semantics. If the problem requires arbitrary-size integers, `BigInteger` can be used. If the input domain is bounded, one must prove that all intermediate values stay within the chosen data type's range.

Floating-point real numbers are also finite representations. Many decimal values, such as `0.1`, have no exact finite binary representation. Consequently, floating-point arithmetic can introduce rounding errors. When a model requires exact arithmetic, such as currency or rational fractions, one should consider representing values as integers in the smallest unit, fractions, or an appropriate decimal type rather than defaulting to `float` or `double`.

## 6. Example: mathematical functions and the `Map` structure

A mathematical function `f: A → B` assigns **exactly one** element of `B` to each element in the domain `A`. This property is part of the definition of a function.

A `Map<K,V>` structure usually stores key–value pairs. However, it only has values for keys that have been inserted. Therefore, a `Map` does not automatically represent a total function on every element of `A`.

Suppose the model requires the function:

\[
f:\{1,2,3\}\rightarrow\{\text{red},\text{green},\text{yellow}\}
\]

with `f(1) = red`, `f(2) = green`, `f(3) = yellow`. A key–value map containing only keys `1` and `2` is an incomplete representation of this function. If the program calls `get(3)` and receives `null`, that is a state of missing data relative to the model, not a fourth value of the function.

When using `Map` to represent a function, clearly specify:

- Which keys make up the domain of the function.
- Whether every key in the domain is required to exist.
- Whether `null` is allowed or is used to indicate missing data.
- Whether keys can collide under the structure's equality criterion.

If the model is a partial function, having some inputs without values can be valid. If the model is a total function, the program needs to verify completeness of the key domain or use a representation that ensures every valid input has a result.

## 7. Example: mathematical relations and stored data

A binary relation `R` on set `A` is a subset of the Cartesian product `A × A`:

\[
R\subseteq A\times A.
\]

For example, the relation `≤` on integers contains the pair `(a,b)` if and only if `a ≤ b`. This relation has properties such as reflexivity, antisymmetry, and transitivity.

In a program, we can implement checking the relation with a Boolean function:

```java
boolean lessThanOrEqual(int a, int b) {
    return a <= b;
}
```

The function above is a way to evaluate the relation within the domain supported by `int`. If the model requires the relation over all of `ℤ`, the `int` type domain makes the implementation scope narrower than the model. When checking properties of a relation, one must examine the exact domain and value type being used; one cannot conclude that a finite implementation covers all integers from just a few test cases.

A relation can also be stored as a list of pairs, a Boolean matrix, or a predicate function. The storage structure does not change the definition of the relation, yet the program must ensure the stored pairs match the rules of the relation.

## 8. Representation affects performance

Different representations can be equally correct semantically while having very different costs. When choosing, consider the operations the algorithm performs frequently.

| Mathematical object | Possible representations | Characteristics to consider |
|---|---|---|
| Finite set | Array or list | Easy to iterate; linear search without auxiliary structures; must handle duplicates |
| Finite set | Hash set | Membership check usually takes `O(1)` expected time; do not rely on iteration order |
| Ordered set | Balanced search tree | Maintains order; search, insert, and delete usually `O(log n)` |
| Graph | Adjacency list | Memory-efficient for sparse graphs; convenient neighbor traversal |
| Graph | Adjacency matrix | `O(1)` edge check; requires `O(|V|²)` memory |
| Large integer | Machine integer type | Fast and compact within bounded domain; risk of overflow |
| Large integer | Arbitrary-length integer | Supports wide domain; costs more memory and time depending on number size |

Representation complexity is part of algorithm analysis and growth analysis. As input size grows, functions such as `O(1)`, `O(log n)`, `O(n)`, and `O(n²)` describe cost growth under specific assumptions. The model tells which operations need to be performed; the data structure determines the actual cost of those operations. When analyzing, state representation assumptions clearly, such as whether hash table lookup cost is expected or worst-case.

## 9. Preserving semantics during implementation

A good representation must allow the program to execute the operations required by the model without distorting meaning. That can be checked across three layers.

**State validity:** every data state considered valid must obey the representation convention. For example, a list used to represent a set must not contain two copies of the same element if the algorithm relies on uniqueness.

**Operation correctness:** each implemented operation must correspond to the operation in the model. If `add(x)` is understood as adding an element to a set, calling the operation twice with the same `x` must not change the meaning of the set after the first call.

**Result correctness:** when translating program output back into the language of the model, the result must satisfy the mathematical specification. For a sorting algorithm, for instance, the result must contain the exact same input elements and satisfy the chosen order relation. An ascending array that dropped or duplicated an element is not a valid result of the sorting problem.

In more complex problems, we often state a **representation invariant**: a condition that must always hold for valid data states. The invariant bridges the mathematical definition to source code and serves as the basis for proving each operation preserves correctness.

## 10. Mathematical proof, testing, and program limits

Mathematical proof and program testing answer different questions.

- Proof relies on definitions, hypotheses, and logical reasoning to establish a property for all cases within the stated scope.
- Testing runs the program on a number of specific inputs to detect bugs in the implementation.
- Representation analysis determines the input range the program can handle correctly, along with arithmetic, memory, and resource limits.

Mathematical induction is a tool for proving statements by structure size or step count: prove the base case, assume the statement holds at `n`, then prove it holds at `n + 1`. When analyzing an algorithm processing a sequence of `n` elements, induction can help establish properties for all `n` within the model's scope. Afterwards, one still needs to check whether the implementation has limits on array length, indices, and data types.

For example, one can prove an algorithm finding the maximum element in a non-empty array using an invariant: after inspecting the first `i` elements, the variable `max` holds the largest value in the inspected segment. However, if input data is read into a numeric type with too narrow a range, values may already be wrong before the algorithm starts. Proving an algorithm over the mathematical integer model does not automatically prove the data reading and representation steps are accurate.

Therefore, a correctness argument for a program needs to state preconditions, data domains, representation conventions, algorithm properties, and postconditions clearly. For finite numeric types, consider overflow, rounding, and special values. For data structures, consider missing data, duplicates, ordering, and link consistency.

## 11. Process for moving from model to representation

When solving a problem, one can carry out the following steps in order:

1. **Identify problem meaning:** describe entities, input data, results, and rules in the problem domain's language.
2. **Build the model:** choose an appropriate set, function, relation, graph, or mathematical structure; clearly record domains and constraints.
3. **List required operations:** what search, insert, delete, traverse, compare, compute, or relation queries are needed?
4. **Choose the representation:** weigh data types and storage structures by value domain, primary operations, time, and memory.
5. **Define invariants:** state the conditions for a data state to accurately represent an object in the model.
6. **Check limits:** inspect numeric ranges, precision, input sizes, missing data, and edge cases.
7. **Verify operations against the model:** prove or argue that implemented operations preserve semantics; add tests for critical cases.

Do not choose a data structure merely because it is familiar. The structure must fit the model and the operations the problem actually requires.

## 12. Common misconceptions

**Assuming storage order is always mathematical order.** An array has positions from `0` to `n-1`, but a mathematical set has no default order. If order matters, the model must express it as a sequence, ordered tuple, or corresponding structure.

**Assuming a data type with the same name as a mathematical object has the same value domain.** `int` is not identical to `ℤ`; `double` is not identical to the set of real numbers `ℝ`. Names suggest analogies, yet representation ranges and operation rules have concrete limits.

**Assuming the storage structure automatically guarantees all properties of the model.** A list does not automatically become a set; a `Map` does not automatically become a total function; a matrix does not automatically ensure symmetry of an undirected graph. The program must maintain the corresponding invariants.

**Assuming testing a few examples proves correctness.** Testing is useful for detecting bugs, but does not replace proof for all inputs in the domain. Conversely, proofs on a model also need to be connected to source code and representation limits.

**Ignoring the cost of representation.** Two implementations may produce the same result while having significantly different time and memory usage. Algorithm analysis must be tied to actual data structures.

## 13. Self-check

1. The mathematical set `{a,b,c}` is stored using the array `[c,a,b]`. Does changing the array order alter the represented set? Why?
2. A problem requires computation over all integers, but the program uses `int`. What limits must be stated before considering the implementation suitable?
3. When using `Map` to represent a total function `f: A → B`, what condition must be ensured for keys in `A`?
4. For a sparse graph, why does an adjacency list usually save more memory than an adjacency matrix?
5. An algorithm has been proved correct on mathematical integers. Why is it still necessary to check numeric types and operations in the program?

**Answer hints:**

1. No. A set does not depend on listing order; the array is only a storage method. One must ensure there are no duplicate elements if the array is used as a set.
2. One must identify the input domain and intermediate values, check overflow risk, and then choose a wide-enough type or an arbitrary-length integer type.
3. Each key in `A` must have exactly one corresponding value in `B`; the program must clearly distinguish a missing key from a valid value.
4. An adjacency list stores existing edges, typically needing `O(|V|+|E|)` memory, whereas an adjacency matrix requires `O(|V|²)` cells.
5. Because computer data types have finite domains and their own arithmetic rules. Overflow or rounding errors can cause the program to no longer execute the model's operations faithfully.

## Conclusion

The mathematical model defines what the problem means; computer representation turns the model into finite data and operations. A correct program must preserve the connection between the two layers: data must faithfully represent objects, operations must preserve model rules, and results must be interpreted accurately. By always clarifying this connection, we have a solid basis for choosing data structures, analyzing complexity, and proving algorithm correctness.
