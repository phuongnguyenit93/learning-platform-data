# Pass-by-reference does not mean all operations avoid copying

When passing a large array or a complex object into a function, passing by reference usually avoids creating an additional full copy at the moment of the function call. However, that does not mean the program will not copy data during processing. An assignment, slice operation, defensive copy, modification of a shared structure, or returning a new value can still copy part or all of the data.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, memory analysis must consider representation size, auxiliary memory, allocation, data lifetime, and data movement cost. This lesson distinguishes a reference from the referenced object, explains common types of copying, and shows how they affect time and memory. We will also learn how to read APIs and source code to identify which operations only pass a reference and which create a shallow copy, deep copy, or deferred copy.

## 1. What is a reference?

An object can occupy a large amount of memory. For example, an array of \(n\) integers, each using \(w\) bytes, requires about \(nw\) bytes for the elements, not counting management overhead and alignment. Instead of passing the entire array into a function by copying it, a language can pass a reference to that data region.

In a simple model, a reference is a small value that allows access to an object located elsewhere. If the reference size is fixed under the machine model, passing a reference costs \(O(1)\), regardless of how many elements the referenced object has.

~~~text
caller:
    data = array of n elements
    process(data)

process(reference):
    inspect elements through reference
~~~

The function receives the ability to access the original array. At the time of passing, it does not need to create a new array containing \(n\) elements. This is an important benefit of passing a reference or passing a handle to an object.

However, three things must be distinguished:

- **Object:** the actual data region, such as an array or a tree.
- **Reference/handle:** the value used to access the object.
- **Variable or parameter:** a name used within a scope to hold a reference value or another value.

Copying a reference usually only copies the handle. Copying an object may require allocating a new memory region and copying the contents. The two operations have very different costs.

## 2. Passing a reference is not copying an object

Suppose an array has \(n\) elements. If a function receives a reference to the array:

\[
T_{\mathrm{pass}}(n)=O(1)
\]

under the fixed-size reference model. The auxiliary memory to store the parameter is also \(O(1)\).

If the function receives a full copy of the array, it must read and write \(n\) elements:

\[
T_{\mathrm{copy}}(n)=\Theta(n),
\qquad
S_{\mathrm{copy}}(n)=\Theta(n).
\]

Assume each element has a fixed size. If the data consists of strings or variable-length records, a more appropriate cost may depend on the total number of bytes \(B\), not just the number of elements \(n\).

Example:

~~~text
processByReference(arrayReference):
    inspect(arrayReference[0])
    inspect(arrayReference[n - 1])

processByValue(arrayValue):
    inspect(arrayValue[0])
    inspect(arrayValue[n - 1])
~~~

The two function names here only describe two passing mechanisms in a hypothetical model. In the first function, receiving the reference can be constant time; in the second, if language semantics require copying the entire array upon passing, the copy cost is linear. Some languages pass a handle by value or apply optimizations, so one cannot infer from parameter names alone; one must understand the semantics of the specific language and data type.

## 3. Pass-by-value, pass-by-reference, and pass-by-value of a reference

Programming languages use different terminology. The parameter-passing model must be read carefully.

### 3.1. Pass-by-value

Under the pass-by-value model, the function receives a copy of the argument's value. If the value is a small integer, copying it is usually \(O(1)\). If the value is a large structure stored directly and semantics require copying the whole thing, the cost can be proportional to the structure's size.

If the copied value is a pointer or handle, only the pointer/handle is copied. The object it points to is not automatically duplicated.

### 3.2. Pass-by-reference

Under true pass-by-reference semantics, the parameter is an alias for the caller's variable. Assigning to the parameter can directly affect the caller's variable, depending on the language.

Pseudocode example:

~~~text
increment(reference to x):
    x = x + 1

caller:
    value = 4
    increment(value)
    // value is now 5
~~~

The parameter does not need to copy a large object. However, being able to modify an object through an alias introduces requirements regarding ownership, consistency, and optimization capability.

### 3.3. Pass-by-value of a reference

Some languages pass the value of a reference (pass-by-value of a reference). The function receives a copy of the reference, yet both references point to the same object:

~~~text
caller:
    object = [10, 20]
    function(object)

function(localReference):
    localReference[0] = 99
    localReference = anotherObject
~~~

In this model, modifying an element through localReference can change the object seen by caller. However, reassigning localReference to another object only changes the local reference; it does not automatically change caller's object variable.

This is a useful model for understanding many object-oriented languages and languages with managed objects. It should not be called true pass-by-reference if reassigning the parameter cannot change the caller's variable.

## 4. Copying a reference can be cheap, but subsequent operations can be expensive

A function can receive a reference in \(O(1)\), and then perform operations that need to read or create new data. Example:

~~~text
sum(reference to array):
    total = 0
    for each value in array:
        total = total + value
    return total
~~~

The cost of passing the reference is \(O(1)\), but the function traverses the entire array, so the time is \(\Theta(n)\). One must not conclude that the entire function call is \(O(1)\) just because the parameter is a reference.

Similarly, a function can receive a reference and then create a copy:

~~~text
sortWithoutChangingCaller(reference to array):
    localCopy = copyAllElements(array)
    sort(localCopy)
    return localCopy
~~~

The cost of creating the copy is \(\Theta(n)\), auxiliary memory is \(\Theta(n)\), and sorting also has its own cost. A reference only avoids automatic copying at the function call boundary; it does not prevent the code inside from copying data.

## 5. Shallow copy and deep copy

When an object contains references to other objects, the concept of copying becomes more complex.

### 5.1. Shallow copy

A shallow copy creates a new outer object while keeping the references to the inner objects. For example, a list containing \(n\) references to objects:

~~~text
original = [refA, refB, refC]
shallow = shallowCopy(original)
~~~

After this operation, original and shallow are two different containers, but the corresponding elements can still point to A, B, and C.

If the container has \(n\) elements, a shallow copy typically needs \(O(n)\) time to copy the references and \(O(n)\) memory for the new container. It does not recursively copy all inner objects.

Some data structures provide a shallow copy in \(O(1)\) thanks to shared structure or special representations; one should not assume every shallow copy operation is constant time. One must check the API's contract and implementation.

### 5.2. Deep copy

A deep copy creates independent copies of the object along with the inner objects within the copy scope. If the total number of elements or total size of the reachable object graph is \(N\), the cost is usually:

\[
T_{\mathrm{deep}}=\Theta(N),
\qquad
S_{\mathrm{deep}}=\Theta(N),
\]

assuming each object is visited and copied a constant number of times. If the structure has cycles or multiple paths pointing to the same object, the copying algorithm needs a mapping table to avoid infinite loops and can preserve sharing relationships properly.

### 5.3. Comparison

| Operation type | New data region | Inner objects | Typical cost |
|---|---|---|---|
| Reference copy | No | Still shared | \(O(1)\) with fixed-size handle |
| Shallow copy | Has new container | Usually still shared | \(O(n)\) for \(n\) reference elements |
| Deep copy | Has independent copy | Recursively copied by scope | \(O(N)\) by total size of object graph |

The difference is not only performance. If inner objects are shared, modifying through one reference can be observed from elsewhere. A deep copy usually provides stronger independence, but costs more time and memory.

## 6. Slice, view, and data window

A slice operation can have different semantics depending on the language and data structure:

- Creating a new array and copying the elements in the range.
- Creating a view containing a reference to the original array along with the start position and length.
- Creating a slice object that shares the data region under a memory management mechanism.

Example of a view:

~~~text
view = makeView(array, start, length)
~~~

If the view only stores the reference, start index, and length, creating the view can be \(O(1)\). Reading the \(i\)-th element through the view accesses element start + i in the original array.

Conversely, if a slice creates a new array containing \(k\) elements, the creation cost is \(\Theta(k)\) time and \(\Theta(k)\) memory.

### 6.1. A view can retain an entire large data region

A small view can hold a reference to a very large original array. While the view exists, the memory of the original array may not be freed even though the program is only using a short segment.

For example, taking a 10-element window from a 100-million-element array using a view may not allocate a new array, yet it can keep the entire original container alive longer than expected. If an independent copy of 10 elements is created, we spend \(O(10)\) new memory but may allow the large array to be freed.

Therefore, "no copying" does not mean "uses less memory in every situation". Reference lifetime and retained data regions are also part of memory analysis.

## 7. Copy-on-write: deferred copying

Copy-on-write (COW) is a technique that allows multiple references to share data until a modification operation occurs. When one party needs to modify it, the system creates a separate copy and then writes to that copy.

Simple model:

1. Two variables both reference a data region.
2. Read-only operations can share that region.
3. When one party modifies it, the system checks whether the data region is currently shared.
4. If the other party's value needs to be preserved, the system copies the data region before writing.

If the data region has \(n\) elements, creating a copy upon writing can cost \(\Theta(n)\) time and \(\Theta(n)\) additional memory. Therefore, creating the initial copy can be very cheap, while the first modification is expensive.

### 7.1. Example

~~~text
a = largeArray
b = share(a)          // có thể chỉ tăng bộ đếm tham chiếu
read(b[0])            // có thể không sao chép
b[0] = 7              // có thể kích hoạt copy-on-write
~~~

This is pseudocode illustrating the mechanism, not guaranteed syntax of a specific language. COW details depend on the implementation, data type, reference count, execution threads, and how the runtime manages memory.

### 7.2. Impact on measurements

If a benchmark only creates copies without modifying them, it may measure a very low cost. If real workloads frequently write to shared data, that benchmark is not representative. When measuring COW, separate:

- Cost of creating a shared reference/copy.
- Cost of reading while data is still shared.
- Cost of copying on write.
- Cost of deallocation and metadata updates.

## 8. Move and ownership

Some languages or APIs allow transferring ownership of an object instead of copying its contents. After a move, the receiver becomes the valid owner; the sender can no longer use the old value in the language's usual way.

For a large buffer, a move can simply transfer a handle, pointer, and metadata, so the cost is close to \(O(1)\). The buffer contents do not need to be copied.

~~~text
bufferA = allocate(n)
fill(bufferA)
bufferB = move(bufferA)
// bufferB owns the allocation
// bufferA is no longer used as the original value
~~~

Move is not the same as copy:

- Copy creates an additional independent value according to the data type's semantics.
- Move transfers a resource or ownership elsewhere.
- Borrow/reference allows access to a resource for a period of time without necessarily transferring ownership.

In languages with ownership and borrowing rules, the type system can prevent certain invalid concurrent accesses. However, specific rules vary by language. One cannot assume every reference is safe to store long-term or modify.

## 9. Object allocation also has a cost

Even without copying contents, creating a new object can still require:

- Finding a free memory region or updating the allocator.
- Writing metadata such as size, type, or management information.
- Initializing fields and data regions.
- Updating reference counts or lifetime management structures.
- Garbage collection or releasing resources later.

If each object creation only requires constant work, \(n\) object creations can cost \(\Theta(n)\) total time and produce a total allocation of \(\Theta(n)\) objects. Peak live memory can be only \(O(1)\) if each object is freed before the next is created. If each object contains \(k\) initialized elements, the cost can be \(\Theta(nk)\).

A program can avoid copying the input array yet still allocate millions of small objects in a loop. In that case, allocation overhead, metadata, memory fragmentation, and garbage collection can become the bottleneck.

### 9.1. Repeated allocation and reuse

~~~text
for each item in input:
    temp = allocateBuffer(fixedSize)
    process(item, temp)
    release(temp)
~~~

If the buffer has a fixed size, the total amount of data allocated over \(n\) iterations is \(\Theta(n)\) byte-iterations, even though simultaneously live memory can be only \(O(1)\) if each buffer is released before the next iteration.

If one buffer is reused:

~~~text
temp = allocateBuffer(fixedSize)
for each item in input:
    reset(temp)
    process(item, temp)
~~~

we can reduce the number of allocations, but must ensure that reset does not leave state behind from the previous iteration and does not alter the result. Time analysis must include initialization, reset, and processing costs.

## 10. Aliasing and the impact of modifications

When multiple references point to the same object, they create aliases. Modifying the object through one alias can change the data seen through other aliases.

~~~text
first = sharedArray
second = first
second[0] = 42
// first[0] may now be 42
~~~

This matters for correctness: a function can unintentionally modify data that the caller or another component is using. It also affects performance:

- Defensive copying may be needed to avoid modifying shared data.
- The compiler has difficulty proving two memory regions do not overlap, so some optimizations may be restricted.
- Concurrent updates require synchronization if multiple threads access mutable memory.
- Reference counting and ownership checks can add overhead.

A reference does not create a copy, but it changes how parts of the program share state. Performance analysis must go hand in hand with correctness analysis of modification permissions.

## 11. Example of cost analysis across an API

Suppose an API receives a list of \(n\) records, filters the valid records, and returns the result:

~~~text
filterRecords(recordsReference):
    result = newList()
    for each record in recordsReference:
        if isValid(record):
            result.append(record)
    return result
~~~

We must separate the components:

1. Passing a reference to the input list: \(O(1)\) if the handle has fixed size.
2. Traversing \(n\) records: \(O(n)\) checks, assuming isValid has constant cost.
3. Creating the result list: depends on the number of retained records, at most \(O(n)\) elements.
4. Appending elements: if a dynamic list grows capacity geometrically, the amortized cost per append is usually \(O(1)\).
5. Returning the list: may transfer a handle or ownership in \(O(1)\), but could also copy if required by the API or language.

If the result contains references to the original records, the result list only copies the references; the records remain shared. If the API requires independent records, each record must be copied. With \(r\) retained records, the deep-copy cost depends on the total data size of the \(r\) records, not just the number of references.

Therefore, the statement "the function receives a reference so it does not copy" is incomplete. One must describe the entire data path from input to output.

## 12. Cost model by element count and byte count

If each element has fixed size \(w\) bytes, copying \(n\) elements costs:

\[
T_{\mathrm{copy}}(n)=\Theta(nw)=\Theta(n)
\]

when \(w\) is constant. If the size of each element varies, use the total number of bytes:

\[
B=\sum_{i=1}^{n}b_i,
\]

where \(b_i\) is the representation size of the \(i\)-th element. A full copy of the data typically costs \(\Theta(B)\) time and \(\Theta(B)\) new memory.

For strings, records with text fields, or nested object trees, the element count is not enough to predict cost. Two lists both having 1,000 elements can differ greatly if one list contains small integers and the other contains long strings.

### 12.1. Separating reference cost from content cost

A general model:

\[
T_{\mathrm{operation}}(n,B)
=T_{\mathrm{handle}}+T_{\mathrm{data}}(n,B)+T_{\mathrm{allocation}}.
\]

Where:

- \(T_{\mathrm{handle}}\) is the cost of creating or passing a reference.
- \(T_{\mathrm{data}}\) is the cost of reading, writing, traversing, or copying contents.
- \(T_{\mathrm{allocation}}\) is the cost of allocating memory regions and metadata.

If only a handle is passed, the first term can be \(O(1)\). The latter two terms can still depend on \(n\) or \(B\).

## 13. Effects on auxiliary memory and data lifetime

When analyzing memory, distinguish:

- **Input memory:** the data region the program receives.
- **Auxiliary memory:** new memory used by the algorithm beyond input and output according to the analysis convention.
- **Output memory:** the resulting data produced.
- **Peak live memory:** the total memory still referenced at a given point in time.

Passing by reference can avoid an input copy, yet the algorithm can still require \(O(n)\) output memory. Conversely, an algorithm can use \(O(1)\) auxiliary memory yet hold a reference to a large structure, keeping the process's peak memory high.

A small view holding a large array, a closure holding an object by reference, or a cache keeping results long-term can all make data lifetimes longer than expected. Therefore, memory analysis does not merely count allocation statements; it must examine when objects no longer have reachable reference paths and are freed under the runtime model.

## 14. Compilers and runtimes can change observed costs

Program semantics determine that the result must be correct, but the compiler or runtime can optimize how it is executed:

- Eliminating unnecessary copies if proven not to affect semantics.
- Using copy elision when creating and returning values.
- Transferring resources via move instead of copying contents.
- Coalescing or eliminating temporary allocations.
- Using copy-on-write or immutable shared data structures.
- Inlining functions and keeping data in registers when appropriate.

Therefore, source code that appears to return an object by value does not necessarily always create a physical copy. However, one should not rely on an optional optimization if the language contract or compilation configuration does not guarantee it.

When an accurate conclusion is needed, distinguish:

1. **Semantics:** what is the program's observable behavior?
2. **Cost model:** which operations are assumed to have what costs?
3. **Concrete implementation:** how do the compiler, runtime, and library execute the operation?

Asymptotic analysis is usually based on an abstract cost model. Benchmarks show what constants and overhead a concrete implementation has.

## 15. How to read an API to detect copying

When using a library or designing a function, check:

1. Are parameters passed by value, reference, pointer, or handle?
2. Does the handle have fixed size or contain size-dependent metadata?
3. Does the function commit not to modify input data? If so, how does it enforce that?
4. Does creating a slice return a view or a new data region?
5. Is copying shallow or deep? Are sub-objects still shared?
6. Is there a copy-on-write or lazy materialization mechanism?
7. Does returning a result transfer ownership, return a reference, or create a copy?
8. How long must the original data region stay alive for the reference or view to remain valid?
9. Are there temporary allocations, buffers, format conversions, or copies when crossing the API boundary?
10. When running across multiple threads, does shared data require locks or synchronization mechanisms?

Function names like clone, copy, slice, view, borrow, move, or toArray can suggest behavior, but documentation contracts and language semantics are the actual authority. One should not assume the same name has the same cost across all libraries.

## 16. Example comparing three ways of processing large data

Suppose we need to compute the sum of an array of \(n\) integers.

| Approach | Time cost | Auxiliary memory | Notes |
|---|---|---|---|
| Pass reference and traverse directly | \(\Theta(n)\) | \(O(1)\) | No array copy needed |
| Copy array then traverse copy | \(\Theta(n)\) to copy and \(\Theta(n)\) to traverse | \(\Theta(n)\) | Extra memory and copy bandwidth used |
| Create view then traverse view | \(\Theta(1)\) to create view, \(\Theta(n)\) to traverse | \(O(1)\) metadata | View may keep original array alive longer |

The first two approaches both have \(\Theta(n)\) total time, but their constant factors and memory differ. The third avoids copying contents when creating the view, yet still must traverse \(n\) elements to compute the sum. None of them turns reading the entire array into \(O(1)\).

If the data resides outside RAM, all three approaches also incur I/O cost. A copy may read and then write the entire data, increasing the bytes transferred. Direct sequential traversal may utilize cache and bandwidth better, though actual results still depend on memory layout.

## 17. Empirical measurement of copying costs

To compare pass-by-reference, copy, and view, one can design benchmarks across multiple sizes \(n\):

1. Prepare data outside the timed region if the goal is to measure the operation in isolation.
2. Measure the time to pass or create a handle.
3. Separately measure the time for a full copy.
4. Separately measure view creation time and view traversal time.
5. Measure read and write operations to identify memory bandwidth.
6. Track peak memory and allocation volume.
7. Run enough iterations, avoiding optimizations that eliminate unobservable work.
8. Verify output results to ensure the benchmark actually performs the intended operation.
9. Separate cache-warm and cache-cold runs if they match the workload.

If copying time grows nearly linearly with the number of bytes, that is common behavior when data is larger than cache or memory bandwidth dominates. For small data, fixed overhead and allocation may obscure the trend.

Benchmarks do not replace semantic contracts. A fast measurement of a view does not prove the view is safe if the original data region's lifetime has ended; a fast copy measurement on small data does not prove it is cheap for large data.

## 18. Common mistakes

- **Assuming pass-by-reference means no copies occur.** Code inside can still create copies or temporary copies.
- **Confusing a reference copy with an object copy.** Copying a handle is usually cheap; copying contents can be linear in size.
- **Equating shallow copy and deep copy.** Shallow copies can continue sharing sub-objects; deep copies copy recursively by scope.
- **Assuming every slice is a view.** Some APIs create a new data region, while some only create metadata.
- **Ignoring data lifetime.** A small view can keep a large array alive longer.
- **Treating copy-on-write as free.** The first write can trigger copying the entire shared region.
- **Confusing move with copy.** Move transfers ownership or resources; copy creates another value according to type semantics.
- **Ignoring object allocation.** Not copying contents does not mean avoiding object creation and metadata costs.
- **Counting only element counts.** For strings and variable-length records, total byte count is the appropriate parameter.
- **Ignoring aliasing.** Multiple references pointing to the same object can alter behavior upon modification and limit optimizations.
- **Relying solely on small benchmarks.** Constant factors, cache, and runtime can distort predictions at large scale.

## 19. Self-check

**Question 1.** Does passing a fixed-size reference to an \(n\)-element array require copying \(n\) elements?

**Answer:** No. Passing the handle can be \(O(1)\); the function can still cost \(O(n)\) if it traverses or copies the contents afterward.

**Question 2.** Does a shallow copy of a list of references necessarily copy the inner objects?

**Answer:** No. It usually creates a new container while retaining references to the inner objects, so those objects remain shared.

**Question 3.** If a slice copies \(k\) elements, what are the typical time and memory costs?

**Answer:** \(\Theta(k)\) time and \(\Theta(k)\) new memory, assuming each element has fixed size.

**Question 4.** Why can a 10-element view retain a very large array?

**Answer:** The view may contain a reference to the original data region; while the view is alive, the original data region may not yet be freed.

**Question 5.** At which operation can copy-on-write incur a large cost?

**Answer:** On the first modification while the data is still shared and the system must create a separate copy to preserve the other party's data.

**Question 6.** How does move differ from copy?

**Answer:** Copy creates an additional independent value according to type semantics; move transfers resources or ownership, often able to transfer just the handle and metadata.

---

Passing by reference usually helps avoid copying the entire object at the call boundary, but it does not determine the cost of all subsequent operations. Distinguish handles from contents, clearly determine whether an API creates a view or a copy, and consider copy-on-write, ownership, allocation, and data lifetime. When analyzing complexity, count both the number of elements and the total bytes to be moved; when measuring empirically, separate reference-passing, copying, allocation, and traversal times to pinpoint the true source of cost.
