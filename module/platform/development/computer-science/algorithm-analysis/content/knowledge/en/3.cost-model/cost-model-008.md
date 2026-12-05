# Costs of allocating, copying, hashing, and comparing objects

When analyzing algorithms, we often start with the RAM model: accessing a memory cell, assigning a machine word, or comparing two fixed-size integers is treated as a constant-time operation. This assumption is very useful, yet it can hide substantial costs in object-oriented programs and modern data structures. Creating an object may require allocating memory and initializing many fields; copying a value may require traversing an entire structure; hashing a string may need to read every character; comparing two objects may have to walk through multiple levels of data.

This lesson belongs to the **Cost Models** chapter of module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. Evaluation also combines lower bounds, hardness, parallel processing, I/O costs, and empirical measurement. To accurately model algorithms that use objects, we must also count allocation, copying, hashing, comparison, and how these operations interact with data structures.

## 1. Why must object costs be analyzed separately?

Consider the pseudocode:

~~~text
for moi_phan_tu trong danh_sach:
    if phan_tu == muc_tieu:
        return phan_tu
~~~

If each element is a machine integer, the comparison usually costs \(O(1)\). Yet if each element is a long string, a nested list, or an object with a custom comparator, the cost of a single comparison can depend on the object's size.

Similarly, an assignment statement may only copy a reference, whereas a copy operation may copy all elements of a container. An append statement may only write a reference into already-allocated memory, yet sometimes must allocate a new region and move many elements when current capacity runs out.

Therefore, one should not assume every operation that looks like one line of code has the same cost. Distinguish:

- **Operation count:** how many times the algorithm calls allocate, copy, hash, or compare.
- **Per-operation cost:** whether an operation processes one machine word or a structure with \(k\) elements or \(L\) characters.
- **Environment overhead:** allocator, garbage collector, cache, synchronization, or container reallocation.

If there are \(q(n)\) calls to an operation and each costs \(C(n)\), a simple model for total cost is \(q(n)C(n)\). In cases where per-call cost varies, sum over the calls instead of multiplying by an unjustified average value.

## 2. Memory allocation and object initialization

### 2.1. Allocating a fixed-size object

In a simple model, allocating a fixed-size block may be treated as \(O(1)\) on average or by allocator assumption. However, this is modeling an allocator operation, not a law stating that every allocation in every environment takes the exact same time.

When creating an object, the program may need to:

1. Find a sufficiently large memory region or request memory from the system.
2. Record management info such as size, object type, or allocator metadata.
3. Initialize fields to default values.
4. Update memory management structures or garbage collector info.

If an object has \(k\) fields and each field must be initialized, initialization can cost \(O(k)\). If an object contains an array of \(n\) elements and all elements must be set to a default value, initialization cost can be \(\Theta(n)\), even if requesting the memory region has near-constant cost.

Thus, one must distinguish the cost of requesting a memory block from the cost of initializing that block's contents.

### 2.2. Allocating a variable-size container

A container such as an array, vector, or dynamic list may need memory depending on the number of elements. If creating a container of \(n\) slots and initializing all \(n\) slots, time cost can be \(\Theta(n)\) and memory \(\Theta(n)\).

For example:

~~~text
tao_mang(n):
    A = cap_phat(n_o_nho)
    for i = 0 to n - 1:
        A[i] = gia_tri_mac_dinh
    return A
~~~

The allocation call can be modeled separately, yet the initialization loop certainly performs \(n\) writes. Total time is therefore \(\Theta(n)\), and array capacity is \(\Theta(n)\).

Some environments provide uninitialized allocation or page-wise virtual allocation. In that case, costs appear at different moments: the initial memory request may be fast, while touching each page for the first time triggers operating system work. Analysis must match the actual operations the program executes.

### 2.3. Repeated allocation in a loop

Creating many small objects inside a loop can significantly increase the number of allocator calls:

~~~text
ket_qua = rong
for i = 1 to n:
    doi_tuong = tao_doi_tuong(i)
    them(ket_qua, doi_tuong)
~~~

If each object has fixed size and each allocation is treated as constant cost, the object-creation total is \(O(n)\). If the constructor also copies a string of length \(L_i\), total creation cost can be:

\[
O\left(n+\sum_{i=1}^{n}L_i\right).
\]

When \(L_i=L\) for all objects, the expression becomes \(O(nL)\). Counting only loop iterations misses the data-copying work.

### 2.4. Garbage collection and deallocation timing

In languages with garbage collection, programs usually do not manually free each object as soon as it is no longer used. The collector may run periodically, scan memory regions, or move objects. This cost may appear as pauses that do not occur directly at the object-creation statement.

In languages with manual memory management or ownership, freeing can also have cost. Destroying an object with many child objects, closing resources, or invoking nested destructors can take time proportional to the number of resources released.

When analyzing algorithms abstractly, one can separate the number of objects created and peak live memory. When analyzing application performance, one should additionally measure allocation time, collection time, collection count, heap usage, and peak latency.

## 3. Dynamic arrays and amortized cost of reallocation

Dynamic arrays typically store elements in a contiguous memory region whose capacity is greater than or equal to the current element count. When the container is full, it allocates a larger region and copies the old elements.

### 3.1. Cost of a single append

Suppose the array currently has \(n\) elements and capacity equal to \(n\). When appending a new element, the system must:

1. Allocate a new memory region with larger capacity.
2. Copy the \(n\) old elements.
3. Write the new element.
4. Reclaim or discard the old region.

This append can take \(\Theta(n)\). Appends when space remains usually only write the new element, costing \(O(1)\).

Therefore, saying a single append is always \(O(1)\) is inaccurate if asking about the worst-case bound of an individual operation.

### 3.2. Total cost of a sequence of appends

Suppose capacity doubles whenever full, starting at capacity 1. When appending \(n\) elements, copies occur at moments when old capacity is 1, 2, 4, 8, ... less than \(n\).

The total number of elements copied is bounded by a geometric series:

\[
1+2+4+\cdots+2^r < 2^{r+1}=O(n).
\]

Besides copies, each append writes one new element, totaling \(n\) writes. Hence the total cost of \(n\) appends is \(O(n)\), and the average amortized cost per append is \(O(1)\).

This is an example of **amortized analysis**: an individual operation can be expensive, yet the total cost of the entire sequence of operations is linearly bounded.

### 3.3. Different capacity growth strategies

If each time the array is full capacity increases by only one slot, appending \(n\) elements may have to copy:

\[
1+2+\cdots+(n-1)=\Theta(n^2)
\]

elements. In that case, amortized cost per append is \(\Theta(n)\), no longer constant.

With a growth strategy multiplying by a fixed factor greater than 1, total copy sizes form a geometric series and sum to \(O(n)\). The growth factor affects unused memory slack and allocation count, yet still yields constant amortized cost per append in the standard model.

### 3.4. Implementation example and interpretation

~~~text
them(A, x):
    neu A.so_phan_tu == A.suc_chua:
        B = cap_phat(suc_chua_moi)
        sao_chep(A, B)
        A = B
    A[A.so_phan_tu] = x
    A.so_phan_tu = A.so_phan_tu + 1
~~~

The container-copying portion has cost depending on the current element count. When analyzing a sequence of operations, the rare copies must be included in the sum. When evaluating a single isolated call, clearly distinguish typical vs. worst case.

## 4. Cost of copying data

### 4.1. Copying a machine word or a reference

Assigning a machine integer or copying a reference is usually treated as \(O(1)\):

~~~text
y = x
doi_tuong_b = doi_tuong_a
~~~

In the second line, if doi_tuong_a is a reference to an object, the program usually only copies the reference value. Both variables can point to the same object. Object contents are not necessarily copied.

This is an important point in object-managed languages: reference assignment, shallow copy, and deep copy are three distinct actions.

### 4.2. Shallow copy

A shallow copy creates a new container, yet elements inside usually remain references to the old objects.

If the container has \(n\) elements, creating a shallow copy usually requires reading and writing \(n\) references, so time is \(\Theta(n)\), and new memory for the container is also \(\Theta(n)\). Referenced objects are not duplicated.

Illustration of meaning:

~~~text
A = [doi_tuong_1, doi_tuong_2, doi_tuong_3]
B = sao_chep_nong(A)
~~~

After the operation, A and B are two different containers, yet corresponding elements may point to the same objects. Changing B's structure does not necessarily change A's structure; modifying a shared object can be observed through both containers.

### 4.3. Deep copy

A deep copy creates recursive copies of child objects according to library or data-type rules. Cost depends on the total number of objects and links to traverse, not only the top-level element count.

If the structure is a tree with \(V\) nodes and each node is copied once, time and new memory are usually \(O(V)\). If the structure is a graph with \(V\) objects and \(E\) links, a proper deep copy may take \(O(V+E)\).

Graphs can contain cycles or multiple references pointing to the same object. A deep-copy algorithm needs a mapping table from old objects to created copies in order to:

- Avoid infinite loops upon encountering cycles.
- Preserve sharing relationships, if copy semantics require it.
- Avoid creating multiple distinct copies of the same original object.

For example, when copying a circular linked list, without marking visited objects, a recursive procedure could return to the head node and keep copying forever.

### 4.4. String copying and concatenation

Strings are immutable data in many languages. Assigning a reference to a string can be \(O(1)\), yet creating a new string from two strings of lengths \(n\) and \(m\) usually requires copying contents, costing \(\Theta(n+m)\).

If repeatedly appending character by character to an immutable string:

~~~text
ket_qua = ""
for ky_tu in dau_vao:
    ket_qua = ket_qua + ky_tu
~~~

At iteration \(i\), the current string has length roughly \(i\), so \(i\) characters may have to be copied. Total work:

\[
1+2+\cdots+n=\Theta(n^2).
\]

A string builder or buffer can reduce cost by appending to a buffer and creating the final string only once. If the buffer grows capacity exponentially, total append cost can be \(O(n)\) under amortized analysis.

### 4.5. Data views and slices

Some libraries allow creating views or slices without copying data. Creating a view may only need to store a reference, start position, and length, so creation cost is \(O(1)\). However, a view can keep the entire original data region alive, increasing retained memory.

Conversely, creating an independent slice may require copying \(k\) elements, costing \(\Theta(k)\) time and memory. Thus, check the API's semantics: whether it returns a view, shallow copy, or deep copy.

### 4.6. Ownership move and copy-on-write

Some languages support move semantics or ownership transfer. Then, instead of copying all contents, the program transfers usage rights to a memory region and updates some metadata; cost can be \(O(1)\) for suitable structures. This depends on data types and language rules.

Some libraries use copy-on-write: multiple references share the same data until one side needs to modify it. Creating a shared reference can be cheap, yet the first modification may have to copy the entire data region. Cost is thus deferred until write time.

Do not infer cost solely from the name of an assignment, slice, or copy operation. Check the contract of the data type and library being used.

## 5. Cost of hashing objects

A hash function maps a key to an integer value within a finite range. A hash table uses this value to pick a slot or bucket holding the key. Complexity of hash table operations depends on both hash computation cost and collision-handling cost.

### 5.1. Hashing fixed-size keys

If a key is a machine integer or a fixed one-word value, the hash function can be treated as \(O(1)\) in the RAM model. This is the usual assumption when saying hash table lookup takes expected constant time.

However, with variable-size keys, computing the hash function may require reading the whole key. One cannot assume hashing a long string is \(O(1)\) without pre-caching the hash result or another assumption.

### 5.2. Hashing strings

For a string of length \(L\), a typical hash function must read characters or bytes to combine them into a hash value. Computing the hash from scratch usually costs \(O(L)\).

If a hash table stores string keys and every lookup must recompute the hash, a single lookup can cost \(O(L)\) for hashing, plus probing and key-comparison costs on collisions.

If the object is immutable and the hash result is cached after the first calculation, subsequent calls can retrieve the stored hash in near \(O(1)\) cost. Yet the initial calculation still costs proportional to string length; hash storage memory and caching policy are also part of the design.

### 5.3. Hashing composite objects

An object may consist of multiple fields: integers, strings, tuples, or child objects. A composite hash function usually combines the hashes of its fields.

If an object has \(k\) fixed-size fields, cost can be \(O(k)\). If fields contain strings of lengths \(L_1,\ldots,L_k\), initial hash cost can be:

\[
O\left(k+\sum_{i=1}^{k}L_i\right).
\]

If fields are nested structures, one must sum the total size of data actually traversed. An object with only a few top-level fields can still take significant time to hash if one field holds a large tree or list.

### 5.4. Hashing and collisions

Two different keys can have the same hash value. This is called a collision. The hash table must resolve collisions via chaining, open addressing, or another strategy.

In a standard hash table model with a well-distributed hash function and controlled load factor, lookup, insertion, and deletion usually have expected \(O(1)\) time in the number of stored entries. However, the worst-case bound of an operation can be \(O(n)\), such as when many keys land in the same bucket or a probe chain becomes long.

For keys with non-constant hash and equality costs, these costs must be added. For example, looking up a string can cost \(O(L)\) to hash plus the cost of comparing strings checked during collisions.

### 5.5. Load factor and table resizing

The load factor is typically defined as:

\[
\alpha=\frac{\text{number of stored keys}}{\text{number of slots or buckets}}.
\]

As the load factor increases, collisions or probe lengths usually increase. Many implementations resize the table when the load factor exceeds a threshold, creating a new table and redistributing keys.

A single resize may have to rehash or reinsert \(n\) keys, costing \(O(n)\). If the table grows exponentially, resizing cost over a sequence of operations can be analyzed amortizedly; total cost of inserting \(n\) keys is usually \(O(n)\) in the expected hashing model, giving \(O(1)\) expected amortized cost per insertion.

These are two separate cost layers:

- A single insertion can cost \(O(n)\) when the table resizes.
- A sequence of insertions can have \(O(1)\) expected amortized cost each if hash-function and resizing assumptions hold.

### 5.6. Keys mutable after insertion

Keys in a hash table must remain stable across the fields participating in hashing and equality comparison. If an object is inserted into a table and then mutates a field changing its hash, it may stay in the old bucket while lookups search the new bucket. Consequently, the key may not be found or the table structure may violate its contract.

Therefore, keys should usually be immutable values or remain unmodified while inside the table. If a key must change, the safe approach is removing it from the table and reinserting after updating.

## 6. Cost of comparing objects

### 6.1. Comparing fixed-size values

Comparing two machine integers or two fixed-size values is usually treated as \(O(1)\). This is a reasonable assumption in the word-based RAM model.

When data has variable size, comparison cost can depend on how many elements must be checked before detecting a difference or confirming equality.

### 6.2. Comparing strings

Lexicographical comparison of two strings typically reads characters in order until:

- Encountering a differing character pair.
- One string ends.
- Or both strings have been checked completely and concluded equal.

Let \(L\) be the length of the common prefix checked. Cost is \(O(L+1)\) when detecting a difference at the next character; if two strings are equal and have length \(L\), cost is \(\Theta(L)\).

In the worst case, comparing two strings of length at most \(n\) takes \(O(n)\). Therefore, a sorting algorithm on \(n\) strings cannot always be described merely as \(O(n\log n)\) if per-comparison cost depends on string length. A general bound can be \(O(n\log n\cdot L)\) if every comparison may read \(L\) characters.

### 6.3. Comparing tuples, lists, and nested structures

Lexicographical comparison of a tuple typically compares the first field, then the next field if earlier fields are equal. If fields have different costs, total cost depends on how many fields are checked and the cost of each comparison.

Comparing two lists may need to traverse up to the first differing element or the end of the lists. If two lists have length \(n\) and are equal, cost is \(\Theta(n)\). For trees or nested structures, structural comparison may traverse a large part or all of the tree.

A custom comparator defined by a programmer might query a database, normalize strings, or compute a complex value. In that case, the comparator's body must be analyzed as an independent algorithm.

### 6.4. Identity comparison vs. value equality

Identity comparison checks whether two references point to the same object. In many models, this operation costs \(O(1)\).

Value equality checks whether contents are equal. For two complex objects, this operation may need to traverse fields or elements. Two distinct objects can be equal in value yet not share identity.

For example, two independent lists containing the same sequence of numbers can be value-equal, yet not the same object. Algorithm analysis needs to know which kind of comparison the program uses.

## 7. Contract between hash function and equality comparison

When using objects as keys in a hash table, the hash function and equality comparison must obey a consistent contract. The fundamental rule is:

\[
a=b\quad\Longrightarrow\quad hash(a)=hash(b).
\]

Two objects considered equal must have the same hash. The converse is not required: two objects with the same hash can still be different, because the hash range is finite while the key set can be vast.

This contract lets the hash table use the hash to locate a candidate bucket, then use equality comparison to confirm the key. Hash equality does not prove two keys are equal.

If a class defines equality without defining a compatible hash, two equal objects can be placed in different buckets and lookup fails. If hash depends on a mutable field, keys can become unreachable after modification.

A proper key class typically has these properties:

- Fields participating in equality and hash are clearly defined.
- Hashes of two equal values are always identical.
- Those fields do not change while the object is used as a key.
- Equality comparison has stable, reflexive, symmetric, and transitive semantics per the data type's contract.

## 8. Combining object costs with algorithms

### 8.1. Linear search on strings

Suppose there are \(n\) strings, each of length at most \(L\), and we need to find a string equal to key \(x\). The algorithm can check at most \(n\) elements. If each comparison costs \(O(L)\), worst-case time is:

\[
O(nL).
\]

If strings typically differ at the first character, actual time may be lower, yet the worst-case bound must consider strings sharing long common prefixes.

### 8.2. Sorting objects

A comparison-based sorting algorithm typically performs \(O(n\log n)\) comparisons. If one comparison costs \(C(n)\), the comparison cost component can be modeled as:

\[
O(n\log n\cdot C(n)).
\]

If each string comparison has length at most \(L\), a simple bound is \(O(nL\log n)\). Additionally, the algorithm may move or copy objects. If each move is an \(O(1)\) reference move, this part can be low; if each move deep-copies an \(S\)-element structure, the corresponding cost must be added.

A common technique is computing a sort key once per object, then sorting by the precomputed key. If key computation costs \(O(L)\), total preprocessing is \(O(nL)\); subsequent comparisons can be cheaper if keys have fixed size or are normalized. This approach is useful when direct comparison would otherwise repeat expensive work many times.

### 8.3. Using a hash table with string keys

Suppose we need to count frequencies of \(n\) strings, each of length at most \(L\). With a well-distributed hash table, each insertion or lookup has constant expected collisions. However, computing the hash for an uncached string can cost \(O(L)\). Thus total expected cost for \(n\) strings can be \(O(nL)\), plus collision handling and key comparison costs.

If strings are very long and hashes are recomputed many times, caching hashes or normalizing keys can reduce repeated work. Yet caching needs memory and only pays off when reuse savings exceed storage, lookup, and cache-management overhead.

### 8.4. Copying inside a loop

Consider copying an entire list at each step:

~~~text
ket_qua = rong
for i = 1 to n:
    tam = sao_chep_toan_bo(ket_qua)
    them(tam, phan_tu_moi(i))
    ket_qua = tam
~~~

At step \(i\), the list may hold \(i-1\) elements, so the number of elements copied across all steps is:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2).
\]

If only appending elements is needed, an expandable list or suitable builder can reduce total cost to \(O(n)\) in the amortized model. This example shows how copying a small structure at every step can produce quadratic total cost.

## 9. Memory, references, and locality

Time cost is not the only factor. An object typically has data payload and metadata. There are also costs for references, memory alignment, free space padding, and allocator management structures.

A structure containing \(n\) small objects can use more memory than the sum of data field sizes, because each object has its own overhead. Replacing it with a contiguous array of records or a flat data structure can reduce allocations and improve locality.

**Spatial locality** means data accessed closely together in memory. When elements sit contiguously, cache memory can load multiple elements at once. When an algorithm must follow many pointers to scattered objects, it can cause many cache misses and slow memory accesses.

In the basic RAM model, both access patterns may be counted as \(O(1)\) per read. Yet actual running times can differ substantially. Therefore:

- Asymptotic analysis helps understand operation counts and scale trends.
- Detailed memory models help understand cache, locality, and pointer chasing.
- Empirical measurement reveals the magnitude of impact on specific hardware.

When evaluating object-oriented data structures, record object counts, total fields or links, container capacities, and allocation counts if they affect performance.

## 10. How to model costs for an object operation

A procedure applicable to allocation, copying, hashing, and equality:

1. **Identify data type:** primitive value, string, array, complex object, or reference graph.
2. **Identify size:** number of fields, elements, bytes, characters, bits, or nodes and edges.
3. **Identify operation semantics:** new creation, reference assignment, shallow copy, deep copy, hashing from scratch, using cached hash, identity comparison, or value equality.
4. **Count data traversed:** one machine word, an entire string, a list, or an entire object graph.
5. **Compute call count:** once, per element, per pair, or per comparison in a larger algorithm.
6. **Add auxiliary costs:** reallocation, initialization, garbage collection, collision handling, object movement, and output writing.
7. **State analysis case:** best, worst, expected, or amortized over a sequence of operations.
8. **Report time and memory separately:** operation count does not substitute for required memory capacity.

For example, if an algorithm compares \(n\) pairs of strings of maximum length \(L\), clearly state that up to \(L\) characters may be read per comparison. If an algorithm hashes each string once and caches the hash, count \(O(nL)\) for the initial hashing phase and analyze subsequent lookups separately.

## 11. Reference table of common costs

The table below states common models, with assumed conditions listed explicitly. These are not guarantees for every language or library.

| Operation | Common cost | Assumptions or notes |
|---|---|---|
| Assigning machine integer or reference | \(O(1)\) | Copies only one machine word/reference |
| Allocating a fixed object | \(O(1)\) in simple model | Ignores or separately models initialization and GC |
| Initializing \(n\) elements | \(\Theta(n)\) | Every element must be written |
| Shallow-copying an \(n\)-element container | \(\Theta(n)\) | Copies elements or references |
| Deep-copying a structure with \(V\) nodes, \(E\) links | \(O(V+E)\) | Each node/link processed finitely many times |
| Concatenating two strings of lengths \(n,m\) | \(\Theta(n+m)\) | Creates independent result string |
| Hashing machine integer | \(O(1)\) | Key is one word in size |
| Hashing string of length \(L\) | \(O(L)\) | Computes hash from content |
| String comparison | \(O(L)\) | \(L\) is max length of prefix needing inspection |
| Comparing two equal lists of length \(n\) | \(\Theta(n)\) | Element-by-element comparison |
| Hash table lookup | Expected \(O(1)\) in entry count | Requires valid hash/equality and good distribution |
| Single dynamic array resize | \(O(n)\) | Copies \(n\) old elements |
| Appending to dynamic array | Amortized \(O(1)\) | Capacity grows exponentially |

If hash or equality cost depends on key size, add that cost to hash table operations. Similarly, if dynamic array elements are large objects and resizing must deep-copy them, resizing cost is no longer just the reference count.

## 12. Common misconceptions

- **Treating every object assignment as a deep copy:** reference assignment usually copies only the reference; object contents may remain shared.
- **Treating allocation as the entire object-creation cost:** initializing fields or elements can take time proportional to size.
- **Saying appending to a dynamic array is always \(O(1)\):** an individual append can cost \(O(n)\); \(O(1)\) is usually amortized cost.
- **Treating shallow and deep copies alike:** deep copying can traverse an entire object graph and needs a visited table to handle cycles.
- **Assuming string hashing is \(O(1)\):** computing a hash from scratch usually must read characters.
- **Equating same hash with same key:** hashing only selects a candidate bucket; equality confirms two keys are equal.
- **Ignoring comparison cost in sorting:** \(O(n\log n)\) comparisons can become \(O(nL\log n)\) time if each string comparison costs \(O(L)\).
- **Mutating an object after using it as a key:** modifying fields involved in hash/equality can break lookups.
- **Counting only time while ignoring memory:** copies, hash tables, hash caches, and metadata all take space.
- **Equating theoretical models with real machine time:** allocators, GC, cache, and fragmentation can change actual latency.

## 13. Self-check

**Question 1.** Why does creating an array of \(n\) elements and initializing all elements usually cost \(\Theta(n)\), even though allocation may be modeled as \(O(1)\)?

**Answer:** Because besides requesting the memory region, the program must write initial values for \(n\) elements. The number of writes grows linearly with \(n\).

**Question 2.** Does assigning a reference variable to another variable necessarily copy the object?

**Answer:** No. Usually only the reference value is copied; two variables can point to the same object. Duplicating contents requires a separate copy operation.

**Question 3.** Why does deep-copying a graph structure need to handle cycles?

**Answer:** A node may reference back to a previously visited node. Without storing a map of copied objects, the algorithm could loop infinitely or create multiple copies for the same node.

**Question 4.** Why does appending \(n\) elements to a capacity-doubling dynamic array have \(O(n)\) total cost?

**Answer:** Resizes copy numbers of elements forming a geometric series \(1+2+4+\cdots\), summing to \(O(n)\). Adding \(n\) writes of new elements remains \(O(n)\), so amortized cost per append is \(O(1)\).

**Question 5.** How much time does hashing a string of length \(L\) from scratch usually take?

**Answer:** \(O(L)\), because a typical hash function must read string contents. If the hash has been cached on an immutable object, retrieving it later can be cheaper.

**Question 6.** If two objects have the same hash, can we conclude they are equal?

**Answer:** No. Collisions are possible. A hash table must use equality comparison to confirm the key.

**Question 7.** Why should a hash table key not mutate after insertion?

**Answer:** If fields participating in hashing change, the object may stay in the old bucket while lookups compute the new bucket. The key may not be found or the structure loses consistency.

**Question 8.** A sorting algorithm performs \(O(n\log n)\) comparisons of strings of length at most \(L\). What is a simple bound for the comparison portion?

**Answer:** \(O(nL\log n)\), because each comparison may have to read up to \(L\) characters and the algorithm performs \(O(n\log n)\) comparisons.

## Conclusion

In a more realistic cost model, allocating, initializing, copying, hashing, and comparing objects can all depend on data size. Allocating a fixed block can be modeled as constant, yet initializing an \(n\)-element container is linear; copying a reference can be constant, whereas deep copying must traverse the structure; string hash and equality usually depend on length; hash table operations are also affected by collisions and capacity resizing. Proper analysis must state operation semantics, object sizes, call counts, the case under consideration, and memory usage. Those details help predict scalability and explain differences between asymptotic notation and measured performance.
