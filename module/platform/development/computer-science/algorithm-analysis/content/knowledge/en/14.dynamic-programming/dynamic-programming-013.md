# Representation and copying cost of values stored in each cell

In dynamic programming, we often create a table of many states and store the result of each state in a cell. When analyzing an algorithm, counting the number of cells only gives part of the cost. A cell may contain a small integer, a long string, a set, a path, or a large object. Storing and copying those values can take more time and memory than the state transition computation itself.

Two algorithms that both fill \(n^2\) cells can have very different complexities. If each cell stores a fixed-size integer and each transition performs only a few operations, the time and memory may be \(\Theta(n^2)\). If each cell stores a string of length \(\Theta(n)\) and must copy that string when creating a new value, the cost can increase to \(\Theta(n^3)\).

This lesson belongs to the course **Computer Science Algorithm Analysis**, which studies the correctness, time, and memory of algorithms with respect to input scale. We will analyze the representation size of the value in each cell, distinguish references from copies, compute shallow and deep copying costs, and then apply this to LCS, edit distance, knapsack, and memory optimization techniques in dynamic programming.

After this lesson, you will be able to:

- Distinguish the number of DP cells from the total size of data stored in the cells.
- Estimate the representation size of numbers, strings, arrays, sets, and path structures.
- Compute the cost of reference assignment, shallow copy, and deep copy.
- Add the cost of creating, allocating, and copying values into the time formula.
- Recognize when storing the full solution in every cell increases complexity.
- Use backtracking indices, parent pointers, or shared structures to reduce copying.
- Distinguish DP table memory, memory of values in cells, and auxiliary memory for reconstructing the solution.
- Explicitly state assumptions about the language, data types, and representation model when analyzing.

## 1. A DP cell does not necessarily have constant size

Consider a dynamic programming table with \(S\) states. If each cell stores a fixed-width machine integer, we usually treat the size of each cell as \(\Theta(1)\). In that case, the table memory is:

\[
M_{\mathrm{table}}(S)=\Theta(S).
\]

However, if the \(i\)-th cell stores a value of size \(s_i\), the total data memory of the table is:

\[
\boxed{
M_{\mathrm{values}}=\Theta\left(\sum_{i=1}^{S}s_i\right).
}
\]

This formula reflects the actual size of the values. It does not yet include cell management overhead, pointers, object metadata, memory alignment, or runtime buffers. In basic algorithm models, management overhead is usually treated as constant per cell; in implementation analysis, it can be significant.

If every value has size at most \(L\), we have the bound:

\[
M_{\mathrm{values}}=O(SL).
\]

If most values truly have size \(\Theta(L)\), the total memory is \(\Theta(SL)\). If only a few cells contain large values, using \(SL\) may be a loose upper bound; the sum \(\sum_i s_i\) describes it more accurately.

### Example: same number of cells, different memory

Suppose a table has \(n^2\) cells.

- Each cell stores a machine integer: \(\Theta(n^2)\) machine words.
- Each cell stores a string of length at most \(n\): at most \(O(n^3)\) characters if each cell holds an independent copy.
- Each cell stores a reference to a shared object: the reference table may be \(\Theta(n^2)\), while the object memory is counted once separately according to the number of objects actually created.
- Each cell stores a list of at most \(n\) elements and the list is copied independently: it may require \(O(n^3)\) stored elements.

Therefore, memory cannot be inferred solely from the table size. One must determine what each cell contains and whether cells share the same data.

## 2. Cost model for the value in a cell

To analyze a DP cell, treat the stored value as an object with representation size \(L\). Operations can have different costs:

- Reading a reference to an object.
- Creating a new value.
- Copying content.
- Combining two values.
- Comparing two values.
- Allocating or freeing memory.
- Converting a value to another form.

If a value has size \(L\), a full content copy typically requires:

\[
C_{\mathrm{copy}}(L)=\Theta(L).
\]

A reference assignment typically costs \(\Theta(1)\) in the word-RAM model, because it only copies an address or handle. However, reference assignment does not create an independent copy of the data; multiple cells may point to the same object.

### Common representation cost table

| Type of value in cell | Representation size | Typical copying cost |
|---|---:|---:|
| Machine integer, machine float | \(\Theta(1)\) machine words | \(\Theta(1)\) |
| Boolean or choice code | \(\Theta(1)\) | \(\Theta(1)\) |
| Arbitrary-precision integer with \(B\) bits | \(\Theta(B)\) bits | \(\Theta(B)\) bits |
| String with \(L\) characters | \(\Theta(L)\) | \(\Theta(L)\) if copying content |
| Array with \(L\) elements | \(\Theta(L)\) elements | \(\Theta(L)\) if copying array |
| List or set with \(L\) elements | Usually \(\Theta(L)\) elements, plus metadata | Usually \(\Theta(L)\) when copying entirely |
| Tree with \(L\) nodes | \(\Theta(L)\) nodes | \(\Theta(L)\) if deep-copying the entire tree |
| Reference or pointer | \(\Theta(1)\) machine words | \(\Theta(1)\) |

The figures above describe standard storage models. Specific languages and libraries may use data sharing, copy-on-write, immutable objects, or compressed representations that alter the cost.

## 3. Machine integers and arbitrary-precision integers

In the RAM model, an integer fitting in one machine word is treated as having fixed size. If a cell stores a value within the representable range of a machine integer type, we usually count:

\[
S_{\mathrm{cell}}=\Theta(1),
\qquad
C_{\mathrm{copy}}=\Theta(1).
\]

However, some DP problems count the number of ways, strings, or configurations. The result can grow very fast and exceed the range of machine integers. In that case, the program may use arbitrary-precision integers (big integers).

If a value has \(B\) bits, simply storing the value requires \(\Theta(B)\) bits. Copying the entire value also requires \(\Theta(B)\) time in the bit-copy model. Adding two \(B\)-bit numbers costs at least proportional to the number of bits that must be read/written, and big-arithmetic algorithms can have higher costs depending on the operation.

### Example: number of ways growing exponentially

Suppose a problem has \(A_n=2^n\) ways. The value \(A_n\) does not have constant size: its binary representation requires \(n+1\) bits.

If a table has \(n+1\) cells and the \(i\)-th cell stores \(A_i=2^i\), the total number of stored bits is:

\[
\sum_{i=0}^{n}\Theta(i)=\Theta(n^2).
\]

If we only count the number of cells, the result is \(\Theta(n)\), but that is the number of arithmetic entries, not the total number of bits required for storage.

In many basic algorithm analyses, we can still use the machine-integer model and assume values do not overflow. When a problem requires exact large numbers, we need to switch to the bit-complexity model.

## 4. Strings and path lists in DP cells

An intuitive implementation is to store the best solution directly at each state. For example, instead of only storing the length of the longest common subsequence, each cell can directly store that subsequence string.

This approach is easy to understand, but each cell may hold a long string. If the table has \(mn\) cells and each string has length at most \(L\), the memory for storing independent contents is bounded by:

\[
O(mnL).
\]

If creating each new value requires copying the string from the previous cell and appending one character, the copying cost can also reach \(O(L)\) per cell. The total time for \(mn\) cells can be:

\[
O(mnL).
\]

With \(L=O(\min(m,n))\), the upper bound becomes:

\[
O(mn\min(m,n)).
\]

If \(m\) and \(n\) are of the same order, this can be \(O(n^3)\), even though the number of states is only \(\Theta(n^2)\).

### Storing the list of chosen elements

A cell can store a list of choices, such as the items selected in the knapsack problem. If each state keeps a separate list of at most \(n\) elements, \(S\) states can occupy \(O(Sn)\) stored elements.

If we only store a decision index or a reference to the previous state, each cell may only need \(\Theta(1)\) extra data. When the final result is needed, we trace back along the decisions to reconstruct the list.

This is an important trade-off: storing the entire solution in every cell allows direct retrieval, whereas storing backtracking information usually saves memory at the cost of an extra reconstruction step.

## 5. Reference assignment, shallow copy, and deep copy

The following three operations have different semantics and different costs.

### 5.1. Reference assignment

A new variable receives a reference to the same object:

~~~text
B = A
~~~

In many languages with reference objects, assignment only copies the address or handle. The cost is usually \(\Theta(1)\), regardless of how many elements the object has.

However, B and A point to the same data. If one side modifies the object, the other side can see the change. This is the aliasing problem (multiple names referencing the same object).

In DP, sharing references can save memory, but it is only safe if the data is used in a way that does not corrupt already-stored states.

### 5.2. Shallow copy

A shallow copy creates a new container but usually keeps the references to the inner elements unchanged.

For example, copying an array of \(L\) references usually requires creating \(L\) new reference slots:

\[
C_{\mathrm{shallow}}(L)=\Theta(L).
\]

The two outer arrays are distinct, but the child objects may still be shared.

### 5.3. Deep copy

A deep copy creates an independent copy of the entire data structure included in the copy operation.

If the structure has a total of \(L\) elements or nodes to copy, the cost is usually:

\[
C_{\mathrm{deep}}(L)=\Theta(L).
\]

If the structure has cycles or shares multiple branches, the deep copy implementation must also handle avoiding duplicate copies or preserving reference relationships properly. Therefore, the exact cost depends on the structure and library.

### Comparison

| Operation | Outer object | Inner objects | Typical cost |
|---|---|---|---:|
| Reference assignment | Shared | Shared | \(\Theta(1)\) |
| Shallow copy | Creates new container | Usually shared | \(\Theta(L)\) for an \(L\)-element container |
| Deep copy | Creates new copy | Copies child content as well | \(\Theta(L)\) by total structure size |

Do not infer cost merely from assignment syntax. Check the semantics of the data type and language being used.

## 6. General cost of a DP table

Suppose an algorithm computes \(S\) states. For state \(i\), let:

- \(C_{\mathrm{trans}}(i)\): the cost of computing the new value from previous states.
- \(C_{\mathrm{copy}}(i)\): the cost of copying values.
- \(C_{\mathrm{alloc}}(i)\): the cost of allocating or creating objects.
- \(s_i\): the size of the value retained in the cell.

A general model for time is:

\[
\boxed{
T=
\sum_{i=1}^{S}
\left(
C_{\mathrm{trans}}(i)
+
C_{\mathrm{copy}}(i)
+
C_{\mathrm{alloc}}(i)
\right).
}
\]

The memory storing the values in the cells is:

\[
\boxed{
M_{\mathrm{values}}=
\Theta\left(\sum_{i=1}^{S}s_i\right).
}
\]

If there are \(S\) cells and each cell stores a value of size at most \(L\), we have the simple bounds:

\[
T=O(S(C_{\mathrm{trans}}+L+C_{\mathrm{alloc}})),
\]

\[
M=O(SL),
\]

when copying cost is proportional to \(L\) and transition cost is uniformly bounded.

If values are shared, do not add the size of a shared object multiple times. In that case, count the memory of the cells or references, the memory of each object actually created, independent copies, and temporary buffers.

### Not every operation on large values requires copying

A comparison of two strings may stop at the first differing character or may have to read the entire strings if they are identical. A string concatenation may create a new string and copy both parts, or use a rope/persistent string to share segments. Therefore, the cost model must be tied to the specific operation, not just the data size.

## 7. Example: LCS storing length or storing the entire string?

The Longest Common Subsequence (LCS) problem takes two strings \(X\) and \(Y\), of lengths \(m,n\) respectively. We need to find a subsequence appearing in the same order in both strings, not necessarily contiguous.

Definition:

\[
DP[i][j]=\text{length of the LCS of }X[1..i]\text{ and }Y[1..j].
\]

Transition formula:

\[
DP[i][j]=
\begin{cases}
0, & i=0\text{ or }j=0,\\
DP[i-1][j-1]+1, & X[i]=Y[j],\\
\max(DP[i-1][j],DP[i][j-1]), & X[i]\neq Y[j].
\end{cases}
\]

There are \((m+1)(n+1)=\Theta(mn)\) states. If each cell stores a length as a machine integer, each cell has size \(\Theta(1)\), and each state transition performs a constant number of operations:

\[
T(m,n)=\Theta(mn),
\qquad
M(m,n)=\Theta(mn).
\]

### Storing the entire LCS string at each cell

Suppose each cell stores the best LCS string of the corresponding prefixes. The string length in a cell can be up to:

\[
L=\min(m,n).
\]

If each cell holds an independent copy and concatenation or copying takes time proportional to string length, we have the bounds:

\[
T(m,n)=O(mnL),
\]

\[
M(m,n)=O(mnL).
\]

When \(m\) and \(n\) are of the same order \(N\), this bound is \(O(N^3)\), significantly larger than storing lengths.

### Storing length and backtracking

We store only the lengths in the table. After computation finishes, start at \(DP[m][n]\):

- If the last two characters are equal, add that character to the result and move diagonally up-left.
- Otherwise, move to the cell with the larger value between the cell above and the cell to the left.
- Continue until reaching row or column \(0\).
- Reverse the collected characters.

Each backtracking step decreases at least one index, so there are at most \(O(m+n)\) steps. The total time remains \(\Theta(mn)\), plus \(O(m+n)\) to build the result. Table memory is \(\Theta(mn)\), and the final result has at most \(O(\min(m,n))\) characters.

If only the length is needed, two consecutive DP rows can be used to reduce memory to \(O(\min(m,n))\). However, this does not retain enough information for direct backtracking; reconstructing the string requires storing additional decisions, using divide-and-conquer, or recomputing part of the table.

## 8. Example: edit distance and storing the edit path

The edit distance between two strings can be computed using dynamic programming. Let \(D[i][j]\) be the minimum cost to transform the prefix of length \(i\) of the first string into the prefix of length \(j\) of the second string.

With insertion, deletion, and substitution costs equal to \(1\), the formula is:

\[
D[i][j]=
\min
\begin{cases}
D[i-1][j]+1,\\
D[i][j-1]+1,\\
D[i-1][j-1]+[X[i]\neq Y[j]].
\end{cases}
\]

The table has \(\Theta(mn)\) cells. Each cell stores an integer in the range \(O(m+n)\), so it requires \(O(\log(m+n))\) bits in the bit model; in the machine-integer model with appropriate input lengths, each cell can be treated as \(\Theta(1)\) machine words.

If only the distance value is needed, time is \(\Theta(mn)\) and table memory is \(\Theta(mn)\) machine words.

### Storing the entire operation sequence at each cell

Suppose each cell stores a list of insertions, deletions, and substitutions producing the solution for that prefix. The list can have length \(O(m+n)\). If each cell creates an independent copy of its parent list and appends one operation, the total cost can reach:

\[
O(mn(m+n))
\]

for both copying time and memory to store the lists.

### Storing backtracking decisions

A more economical choice is to store a decision code for each cell: whether it came from the cell above, to the left, or diagonally. Each cell only needs a few bits or one machine word depending on implementation. After completing the table, we follow the decisions from \(D[m][n]\) to build the operation sequence.

This keeps memory at \(\Theta(mn)\) for the table and decision information, plus \(O(m+n)\) for the result. We do not need to copy the entire edit history in every cell.

## 9. Example: knapsack and item lists in each cell

The 0/1 knapsack problem has \(n\) items. Item \(i\) has weight \(w_i\), value \(v_i\), and the knapsack capacity is \(W\). Each item can be chosen at most once.

Define \(DP[i][c]\) as the maximum value achievable with the first \(i\) items and capacity \(c\):

\[
DP[i][c]=
\max\left(
DP[i-1][c],
DP[i-1][c-w_i]+v_i
\right)
\]

if \(c\geq w_i\), and only use the option of not choosing item \(i\) if \(c<w_i\).

The table has \((n+1)(W+1)=\Theta(nW)\) cells. Each cell stores a numeric value, so standard table time and memory are:

\[
T(n,W)=\Theta(nW),
\qquad
M(n,W)=\Theta(nW).
\]

### Storing the list of chosen items in each cell

If each cell also stores a list of items that produces that value, the list can have length up to \(n\). If each update copies the previous list, a single transition can take \(O(n)\). With \(\Theta(nW)\) states:

\[
T(n,W)=O(n^2W),
\]

and if independent lists are kept in every cell:

\[
M(n,W)=O(n^2W).
\]

This is an upper bound in the list-copying model; the actual cost may be lower if lists are usually short or data is shared.

### Storing decisions or parent pointers

Instead of storing the whole list, we can store one bit indicating whether the current item is chosen, a pointer or index pair to the previous state, or a small decision code.

After computation finishes, starting from \(DP[n][W]\), trace back the decisions to find the item set. The decision table needs \(O(nW)\) bits or machine words depending on representation; backtracking time is \(O(n)\).

If only the optimal value is needed, two rows or a one-dimensional array can be used to reduce memory. With a one-dimensional array for 0/1 knapsack, capacity must be traversed in decreasing order so the same item is not reused multiple times in one update pass.

## 10. Structural sharing instead of full copying

An important technique is creating new values by sharing unchanged parts of data. This approach is commonly called structural sharing and appears in immutable or persistent data structures.

For example, an immutable linked list can create a new list by adding a node at the front and pointing to the old tail:

~~~text
new_list = Node(new_item, old_list)
~~~

If only one new node is created and the tail is shared, creating the new list can be \(\Theta(1)\). Multiple DP states can share parts of previous solutions.

However:

- Shared data must not be mutated in a way that alters old states.
- Total memory depends on the number of newly created nodes, not the sum of logical lengths of all lists.
- Accessing elements or constructing the final result may take additional time.
- If each state creates a new structure of large size without sharing, the benefit is lost.

### Example: storing paths with parent nodes

Instead of copying the entire path from the previous state and adding a new choice, we can store a node containing the current choice and a reference to the parent node. Each state only creates one new node and references the parent node. When the path is needed, we follow the node chain backward and then reverse the order.

If each state creates at most one node and there are \(S\) states, the number of new nodes is \(O(S)\). Memory can be reduced from \(O(SL)\) to \(O(S)\), provided the structure is shared and each node holds only constant-size information.

## 11. Copying the DP table or row in each pass

It is not only values inside cells that cause cost. How an entire row or table is updated can also create large copies.

Consider an algorithm with \(n\) outer loops, where each pass creates a copy of a DP array of length \(W+1\):

~~~text
current = initial_row

for i = 1 to n:
    next = copy(current)
    update(next, current, item[i])
    current = next
~~~

Each copy requires \(\Theta(W)\) operations and \(\Theta(W)\) temporary memory. Over \(n\) passes, the copying cost is:

\[
\Theta(nW).
\]

If the update step also iterates over \(W\) cells, the total time is still \(\Theta(nW)\), but copying is a significant portion of the execution constant factor.

If in each pass we copy a two-dimensional \(n\times W\) table, the cost can increase by an extra factor of \(n\), leading to \(O(n^2W)\). Determine precisely which object is copied and what its size is.

### In-place updates

Some DPs can update the current array directly, reducing allocations and copies. However, the update order must guarantee that the transition formula reads the correct states from the previous round.

For example, 0/1 knapsack traverses capacity in decreasing order so that values at smaller capacities have not yet been updated by the current item itself. If traversed in increasing order, the algorithm can turn into the problem that allows taking an item multiple times.

Copy optimization must not change state semantics or break the correctness of dynamic programming.

## 12. Two DP rows and the trade-off with backtracking

Many DP formulas depend only on a few previous rows or layers. In that case, we do not need to keep the entire table to compute the optimal value.

If state \(DP[i][j]\) depends only on row \(i-1\) and some cells in the same row, we can keep two rows:

- The previous row.
- The row currently being computed.

After finishing a row, swap the two references and reuse the memory region.

If the full table has \(mn\) cells, memory can be reduced from:

\[
\Theta(mn)
\]

down to:

\[
\Theta(n)
\]

or \(\Theta(\min(m,n))\) if we swap the roles of the two dimensions to keep the shorter row.

### What must be traded off

If we need to recover the path or specific solution, two rows no longer store the full state history. There are several options:

- Store a small decision table for each cell.
- Store branching points or parent pointers.
- Recompute part of the table during backtracking.
- Use a divide-and-conquer algorithm to construct the solution with lower memory.
- Accept storing the full table if fast backtracking is required and memory permits.

One should not conclude that reducing to two rows always preserves the ability to reconstruct the solution. It must be stated clearly whether the required output is only the optimal value or also the solution structure.

## 13. Object allocation and reclamation in cells

If each cell creates its own object, the cost may include:

- Allocating memory.
- Initializing data fields.
- Copying or referencing other data.
- Lifetime management.
- Freeing or leaving it for the garbage collector to handle.

In the simple RAM model, allocating a constant-size object is usually treated as \(\Theta(1)\). However, if the object contains \(L\) elements that must be initialized, the initialization cost can be \(\Theta(L)\).

A table with \(S\) cells, where each cell allocates a list of size \(L_i\), has total initialization cost:

\[
\Theta\left(\sum_{i=1}^{S}L_i\right)
\]

if each element must be created or initialized individually.

In practical implementations, allocating many small objects can increase allocator overhead, garbage collector pressure, and memory fragmentation. These factors affect measured runtime, even though asymptotic analysis still uses total number of objects and total data size to describe the trend.

## 14. Compressed representations and bitsets

Some DP states only need to store choice sets, feasibility sets, or Boolean values. Using a separate Boolean element per state can cost one byte or one machine word depending on representation. Using a bitset can store many states in a single word.

If there are \(S\) Boolean states:

- A regular Boolean array may need \(\Theta(S)\) bytes or machine words.
- A bitset needs \(\Theta(S)\) bits, equivalent to \(\Theta(S/w)\) machine words for \(w\)-bit words.

Bitset operations can process \(w\) states simultaneously with a single machine-word operation. This can reduce both time and memory constant factors, though one must account for bit shifting, union, and handling the remainder at the end.

### Example: subset sum

In the subset sum problem, we can represent reachable sums from \(0\) to \(W\) using a bitset. When processing value \(v\), update:

~~~text
reachable = reachable OR (reachable << v)
~~~

If a machine word has \(w\) bits, a shift and OR operation on a bitset of length \(W+1\) bits takes about \(O(W/w)\) word operations in an appropriate model, instead of updating each Boolean individually.

However, if we need to trace back the subset of elements producing a sum, keeping only the final bitset may not be sufficient. Additional decision information must be stored or the reconstruction method redesigned.

## 15. Bit model and large DP values

When cell values are large integers, counting operations on machine integers can underestimate the cost.

Let \(B_i\) be the number of bits of the value in cell \(i\). Then:

\[
M_{\mathrm{values}}
=
\Theta\left(\sum_i B_i\right)
\]

bits for arbitrary-precision integers, excluding overhead.

If each state transition adds two numbers of at most \(B\) bits, addition using the standard algorithm takes \(O(B)\) time. If there are \(S\) states, the total arithmetic time can be:

\[
O(SB)
\]

instead of \(O(S)\).

If transitions multiply large numbers, the cost also depends on the multiplication algorithm and the bit sizes of the operands. Therefore, when DP counts the number of ways or stores very large arithmetic costs, one should state clearly whether the RAM model or the bit model is being used.

### Example: counting paths

In a grid, the number of paths from one corner to the other can be a binomial coefficient. For an \(n\times n\) grid, the number of paths can grow exponentially in \(n\), so the bit length of the result is \(\Theta(n)\).

The table has \(\Theta(n^2)\) cells. If exact integers are stored in each cell, the bit size of cells near the end can be \(\Theta(n)\), and the total number of bits can reach \(O(n^3)\). If results are stored modulo a constant, each cell can return to fixed machine-word size, at the trade-off that the problem only retains the remainder rather than the exact count.

## 16. Practical memory evaluation

The overall memory of a DP algorithm can be broken down into:

\[
M_{\mathrm{total}}
=
M_{\mathrm{table}}
+
M_{\mathrm{values}}
+
M_{\mathrm{copies}}
+
M_{\mathrm{temporary}}
+
M_{\mathrm{output}}.
\]

Where:

- \(M_{\mathrm{table}}\): space holding cells, indices, and references.
- \(M_{\mathrm{values}}\): contents of retained values.
- \(M_{\mathrm{copies}}\): independent copies created during computation.
- \(M_{\mathrm{temporary}}\): temporary space for concatenating strings, merging arrays, or intermediate allocations.
- \(M_{\mathrm{output}}\): the final result if it is not excluded from auxiliary memory by convention.

Some regions may overlap or be shared; the same object must not be counted multiple times. Conversely, a string concatenation may temporarily hold both the old string, the new string, and a buffer, making peak memory higher than the final result size.

### Peak memory differs from total allocation

If an algorithm creates an object and frees it before creating the next one, the total allocation throughout the run may be large while concurrent memory is small. Conversely, if every copy is kept in the table, peak memory grows with the total size of live objects.

Therefore, it is necessary to distinguish:

- Total bytes allocated across the entire run.
- Live memory at a given point in time.
- Peak memory.
- Retained DP table size.
- Auxiliary memory as defined by the problem.

## 17. How to rewrite DP to reduce copying cost

When you discover that each cell stores a large value, consider the following approaches.

### Store only the value needed for transitions

If subsequent states only need a length, cost, or score, store exactly that quantity instead of storing the full solution. For example, store the LCS length instead of the full LCS string.

### Store decisions instead of history

Store choice codes, parent indices, or backtracking directions. Construct the solution once at the end instead of copying history in every cell.

### Use immutable references

If values are not modified after being stored, multiple states can reference the same data. This avoids content copies, though it requires managing lifetimes and ensuring no update mutates old states.

### Use shared structures

Immutable linked lists, persistent trees, or parent-node structures can create a new version by allocating only the changed portion. Both access cost and final solution reconstruction cost must be counted.

### Use a rolling array

If only a few previous state layers are needed, reuse arrays instead of keeping the entire table. Update order and backtracking requirements must be checked.

### Use bitsets or compressed representations

When states are just Booleans or small sets, bitsets can reduce space and leverage word-level operations.

### Use modulo when the problem allows

If the problem only asks for the number of ways modulo \(M\), storing the remainder bounds the number size. Modulo must not be used if exact results are needed or if optimal comparisons would be altered by taking remainders.

## 18. Procedure for analyzing representation and copying cost

When reading a dynamic programming algorithm, follow these steps:

1. **Count the number of states:** determine the number of cells \(S\) in terms of input parameters.
2. **Identify the value type:** machine number, big integer, string, list, set, pointer, or another structure.
3. **Estimate each value's size:** denote it \(L_i\) or \(B_i\); do not assume it is constant by default.
4. **Read assignment semantics:** does assignment create a copy, a shallow copy, or only pass a reference?
5. **Count the number of copies:** how many values does each cell copy, and what is the size of each value?
6. **Compute transition cost:** add comparisons, concatenations, big-integer additions, allocations, and copies.
7. **Compute concurrently retained memory:** distinguish shared objects, independent copies, and temporary buffers.
8. **Check backtracking:** does the algorithm store the entire solution in each cell or only store decisions?
9. **Find appropriate optimizations:** rolling array, parent pointers, structural sharing, bitset, or modulo if valid.
10. **State the model:** word RAM, bit complexity, or execution cost dependent on language/runtime.

### Report template

“The algorithm has \(S(n)\) states. Each cell stores a value of maximum size \(L(n)\), and each state copies that entire value once. Therefore, the copying cost is \(O(S(n)L(n))\), and the value memory if keeping independent copies is \(O(S(n)L(n))\). If values are replaced by references to an immutable structure and only one new constant-size node is created per state, memory can be reduced to \(O(S(n))\), excluding retained shared data.”

## 19. Common mistakes

**Counting cells and immediately concluding memory.** The number of cells only tells the number of states. If each cell contains a long string or list, the content size must be added.

**Treating every assignment as a full copy.** An assignment may only copy a reference. Conversely, a copy operation or concatenation may create a large copy. The actual semantics must be determined.

**Treating a shallow copy as a deep copy.** The new container may still share child objects. This affects both memory and correctness when data is mutable.

**Ignoring string concatenation cost.** Concatenating two strings usually has to create new content in flat string representations. If done at every DP cell, the cost can add a factor equal to the string length.

**Storing the entire solution in each state.** This approach is simple but can cause memory and time to grow sharply. Consider storing decisions or parent pointers.

**Multiplying a large size by the number of cells without considering sharing.** If multiple cells reference the same object, do not count the entire object content repeatedly for every reference. Count independent copies and actual objects.

**Ignoring temporary memory.** Concatenations, conversions, or copies can create temporary buffers that coexist with old data. Peak memory can be larger than the table after completion.

**Using the machine-integer model for large numbers.** If results have thousands or millions of bits, addition and copying are no longer constant-cost.

**Memory optimization breaking backtracking.** Two DP rows may suffice to compute the value but not to reconstruct the path. The required output must be clearly stated.

**In-place updates in the wrong order.** In 0/1 knapsack, traversing capacity in the wrong direction can use an item multiple times. Copy optimization must preserve the dependency relation of states.

## 20. Self-check exercises

### Exercise 1 — Number of cells and value size

A table has \(n^2\) cells. Each cell stores a string of length at most \(n\) characters, and each string is an independent copy. Give an upper bound on the content memory.

**Answer:** \(O(n^3)\) characters, because there are \(n^2\) strings and each string has length \(O(n)\).

### Exercise 2 — Reference assignment

A table has \(S\) cells, each holding a reference to one of \(K\) shared string objects. Each reference has constant size. How are reference memory and string memory counted?

**Answer:** The reference table requires \(\Theta(S)\) machine words. String content is counted once according to the objects that actually exist, without multiplying the string size by \(S\) if they are shared.

### Exercise 3 — List copying

There are \(nW\) DP states. Each state copies a list of at most \(n\) elements before adding a new choice. Give an upper bound on total copying time if each element is copied in constant time.

**Answer:** \(O(n^2W)\).

### Exercise 4 — LCS storing length

For two strings of length \(m,n\), the LCS table stores a machine integer at each cell. Determine the time and table memory.

**Answer:** There are \(\Theta(mn)\) cells and each transition does constant work, so time is \(\Theta(mn)\) and table memory is \(\Theta(mn)\) machine words.

### Exercise 5 — LCS storing string

If each LCS cell stores a string of maximum length \(L=\min(m,n)\), and creating each new cell copies the entire string, give an upper bound on copying time and memory when keeping all strings independent.

**Answer:** \(O(mnL)\) for both copying time and content memory.

### Exercise 6 — Rolling array

A DP has \(m\) rows and \(n\) columns, where each row depends only on the previous row. If only the final value is needed, how much can table memory be reduced to?

**Answer:** Using two rows requires \(O(n)\) memory; it can be \(O(\min(m,n))\) if swapping dimensions to store the shorter row.

### Exercise 7 — Large integers

A table stores integers of size at most \(B(n)\) bits across \(S(n)\) cells. Give the memory bound in bits and the cost of copying the entire table once.

**Answer:** Content memory is \(O(S(n)B(n))\) bits; copying the entire table requires \(O(S(n)B(n))\) time in the bit-copy model.

### Exercise 8 — Shallow and deep copy

A list has \(L\) elements, each of which is a reference to a subarray of length \(K\). Compare the cost of shallow copy and deep copy in a model without copy sharing.

**Answer:** Shallow copy creates the container and copies \(L\) references, costing \(\Theta(L)\). Deep copy also copies the \(L\) subarrays, costing \(\Theta(LK)\).

### Exercise 9 — Knapsack and backtracking

Why is storing a decision code or parent pointer in each cell usually more economical than storing the full list of items in each cell?

**Answer:** A decision code or pointer has constant size, whereas the list can have length \(\Theta(n)\). Backtracking constructs the final list only once.

### Exercise 10 — In-place update

In 0/1 knapsack using a one-dimensional array, why must capacity be traversed in decreasing order?

**Answer:** So that values at smaller capacities still belong to the state before considering the current item. If traversed in increasing order, an item can be used multiple times in the same pass, changing the problem into unbounded knapsack.

## 21. Lesson completion criteria

You have mastered the representation and copying cost of values in each DP cell when you can:

- Distinguish the number of states from the total size of stored data.
- Compute memory based on the sum of value sizes across cells.
- Distinguish machine integers from arbitrary-precision integers.
- Estimate the copying cost of strings, arrays, lists, and tree structures.
- Distinguish reference assignment, shallow copy, and deep copy.
- Add copying and allocation costs into the time of each state.
- Explain why storing the full solution in every cell can increase complexity.
- Use backtracking, parent pointers, or structural sharing to reduce copies.
- Apply a rolling array when states depend only on a few previous rows.
- Analyze LCS, edit distance, and knapsack in terms of both time and memory.
- Recognize the impact of large integers, bitsets, and the bit-complexity model.
- Explicitly specify table memory, shared objects, copies, and temporary space.

In dynamic programming, the number of cells only describes the number of states; actual cost also depends on how values are represented and how values are created, copied, and retained. If each cell stores a fixed-size quantity, the familiar model based on the number of states is usually appropriate. If each cell stores strings, lists, or large integers, the size and operation costs on that content must be added. Storing compact values, using backtracking, and sharing structures can significantly reduce time and memory while preserving the algorithm's result.
