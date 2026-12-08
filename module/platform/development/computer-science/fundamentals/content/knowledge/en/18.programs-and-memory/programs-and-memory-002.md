# Memory Addresses, Pointers, and References at a Conceptual Level

## 1. Why understand addresses, pointers, and references?

A program processing data needs to know not only **what the value is**, but sometimes also **where the value lives**, **who is allowed to access it**, **how long it stays alive**, and **whether two names are sharing the same data**.

Consider two Python cases:

~~~python
x = 10
y = x
x = 20
print(y)  # 10

a = [10]
b = a
a[0] = 20
print(b)  # [20]
~~~

In the first case, `int` is an immutable object, so rebinding `x` does not modify the value `y` points to. In the second case, `a` and `b` both reference a **mutable list object**, so modifying the list through `a` is observed through `b`.

At a lower level, a C program can manipulate **pointers** directly:

~~~c
int value = 10;
int *p = &value;
*p = 20;
/* value is now 20 */
~~~

Here `p` holds a pointer value used to **point to the `value` object**; `*p` designates the object at that valid pointer target.

These examples lead to the central questions of the lesson:

- What is a **memory address**?
- What does a **pointer** hold and what does it permit?
- Is a **reference** always the same as a pointer?
- Why can multiple names see the same change?
- Why can a program fail when using an address after data's lifetime ends?
- When do you need `malloc`, `free`, a garbage collector, or ownership mechanisms?
- How do these concepts relate to arrays, linked lists, network buffers, and operating systems?

This lesson belongs to the **Programs and Memory** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. Learners will connect information representation, data types, data structures, algorithms, access costs, how the operating system manages memory, and common safety bugs.

### 1.1. Learning outcomes

After this lesson, you can:

1. Distinguish **value, variable, object, storage location, address, and name binding**.
2. Read the syntax `&`, `*`, `T *p` in C in context.
3. Explain how `p` differs from `*p` and how updating through a pointer affects the original object.
4. Understand contiguous array storage and address calculation by **element type**.
5. Distinguish `NULL` pointers, uninitialized pointers, and dangling pointers.
6. Recognize conditions for **lifetime, scope, ownership, and valid access**.
7. Distinguish **C pointers**, **C++ references**, **Python object references**, and **Java/JavaScript reference-like semantics** without conflating them.
8. Describe the concepts of stack, heap, virtual memory, and garbage collection.
9. Analyze common bugs such as out-of-bounds, use-after-free, double free, aliasing, and data races.
10. Explain why an in-process address cannot arbitrarily be sent over a network or saved in a DB for later use.

### 1.2. Level of abstraction of this lesson

This lesson focuses on **conceptual models**. Address diagrams such as `1000`, `1004` are **hypothetical addresses for calculation**, not actual addresses guaranteed when a program runs. We will clearly distinguish:

- **Language semantics**: what C, C++, or Python guarantees.
- **Basic machine model**: CPU, bytes, addresses, memory regions.
- **Implementation details**: stack, heap, virtual addresses, cache, allocators, compiler optimizations.

Not every object in every language resides in a RAM cell whose address can be directly taken from the program.

## 2. Memory: from bits and bytes to addressable regions

Computers store data using physical states interpreted as **bits**; groups of bits are commonly organized into **bytes** and addressable units.

In the **byte-addressable memory** model, each byte has an addressable location. A multi-byte object occupies a contiguous **address range** whose size depends on type and representation.

~~~text
Hypothetical address  Byte contents
--------------------  -------------
1000                  [ 00101100 ]
1001                  [ 00000000 ]
1002                  [ 00000000 ]
1003                  [ 00000000 ]
1004                  [ 11110000 ]
1005                  [ 00000001 ]
...
~~~

We can picture:

\[
Memory:Address\longrightarrow Byte
\]

yet this model only describes **byte contents**; it does not yet capture all rules about types, access permissions, lifetime, virtual addresses, alignment, or pointer validity.

### 2.1. An address is a "location," not the "stored value"

Illustrative example of a cell holding an integer:

~~~text
     Address        Object containing value
      1000  ----->  [ 42 ]
~~~

- **1000** is a hypothetical address.
- **42** is the value the object at that address currently represents.
- A pointer to the object carries information allowing access to **the object's location**, not that the pointer itself is the number 42.

If the object is updated from 42 to 50, the address of that object can remain unchanged throughout its lifetime, even though its **contents** changed.

### 2.2. A value can span multiple bytes

On many real-world platforms, `int` is 4 bytes; however, the C standard **does not mandate that `int` is always 4 bytes**. You must use `sizeof(int)` to know the byte count for the corresponding C environment.

When an object of type `T` has size `w=sizeof(T)` bytes and starts at `B`, it generally spans `w` bytes of object representation. For a contiguous `T` array, elements are spaced `w` bytes apart.

### 2.3. Endianness: byte order does not imply different addresses

Suppose a multi-byte integer has hex representation `0x12345678` in a 4-byte model:

- **Big-endian** typically places the most significant byte `0x12` at the lowest address.
- **Little-endian** typically places the least significant byte `0x78` at the lowest address.

~~~text
Address        B      B+1    B+2    B+3
Big-endian     12     34     56     78
Little-endian  78     56     34     12
~~~

The same integer and **the same memory region** can have different byte orders depending on machine format. When working with binary data, files, and networks, you must follow the specified **byte order**, rather than inferring from how an integer prints.

### 2.4. Having an address does not mean every address is readable

An address may belong to a region that is:

- Not mapped into the process.
- Not permitted for reading or writing.
- Already freed or lacking a valid object.
- Holding data of another object/type.

A pointer whose bit pattern looks like an address is not enough for an access to be valid. **Object existence, type, permissions, and bounds rules** matter just as much as address arithmetic.

## 3. Value, name, variable, and address: four distinct concepts

Consider C:

~~~c
int score = 90;
~~~

In the learning model:

~~~text
Source name: score
              |
              v
int object at hypothetical address B
              |
              v
         [ value 90 ]
~~~

- `score` is the name in code.
- `int` is the type of the object.
- `90` is the initial value.
- **The address of the object** is separate information, obtainable via `&score` when usage is valid.

In Python:

~~~python
score = 90
~~~

a better model is a **binding**:

~~~text
Name score ------> Integer object representing 90
~~~

Do not equate a Python name with a C `int` memory cell. The Python runtime can store references, manage objects, and optimize in its own way.

### 3.1. Name scope differs from object lifetime

**Scope** answers "which parts of the code can mention this name?" **Lifetime** answers "how long does the object remain validly in existence?"

A heap object returned from a function can continue to exist when the local name inside the function is gone. Conversely, a pointer can continue to exist as a value in the program while **the object it once pointed to has ended its lifetime**.

### 3.2. Physical storage is not always visible

A compiler can:

- Place a variable in a register instead of always giving it a separate RAM cell.
- Eliminate an intermediate variable through optimization.
- Replace a calculation with a constant if behavior is preserved.
- Place or reorganize data according to ABI and runtime rules.

Therefore, the statement "every variable always lives on the stack at a fixed address" is **false**. The address model is especially useful for **addressable objects with storage**, but does not reflect every intermediate variable in optimized code.

## 4. Pointers in C: a value used to point to an object or function

In C, a **pointer** is a value type that can point to an object or function, or hold other special states under language rules.

Example:

~~~c
#include <stdio.h>

int main(void) {
    int value = 42;
    int *p = &value;

    printf("value = %d\n", value);  /* 42 */
    printf("*p = %d\n", *p);        /* 42 */

    *p = 50;
    printf("value = %d\n", value);  /* 50 */

    return 0;
}
~~~

### 4.1. Three important ways to read notation

| Notation | Context | Interpretation |
| --- | --- | --- |
| `int *p;` | Declaration | `p` is a pointer variable to `int` |
| `&value` | Expression | Take the address of the `value` object |
| `p` | Expression | Pointer value, used to point to a suitable object |
| `*p` | Dereference expression | Access the object at `p`'s target if valid |
| `*p = 50;` | Assignment | Write 50 into the object pointed to by `p` |
| `&p` | Expression | Take the address **of the pointer variable `p` itself** |

The `*` in `int *p` is **pointer declaration syntax**. The `*` in `*p` is the **dereference operator**. They use the same symbol yet have different roles depending on position.

### 4.2. Diagram of two distinct objects

~~~text
Object value (int)                   Object p (int *)
hypothetical address: 1000           hypothetical address: 3000
+-------------------+                +-------------------+
| value: 42         | <------------  | value: &value     |
+-------------------+      p         +-------------------+

&value : address of value
p      : pointer value pointing to value
*p     : object value (accessed through p)
&p     : address of variable p itself
~~~

**The pointer `p` itself is also an object** (in the example, a local variable `p`) and can have its own address `&p`. Thus, do not confuse `p` with `&p` or `*p`.

### 4.3. Printing addresses properly in C

~~~c
#include <stdio.h>

int main(void) {
    int value = 42;
    int *p = &value;

    printf("address of value: %p\n", (void *)&value);
    printf("pointer p:        %p\n", (void *)p);
    printf("address of p:     %p\n", (void *)&p);

    return 0;
}
~~~

In C, `printf`'s `%p` specifier expects a `void *` argument; casting to `(void *)` in the example applies to **object pointers**. How an address is formatted as hex strings or another notation is **implementation-defined**; do not conclude from printed numbers that addresses are identical across every run.

### 4.4. A pointer is a typed value

~~~c
int score = 90;
int *p = &score;
~~~

The type `int *` states that `p` is used as a pointer to `int`. It guides the compiler on interpreting `*p`, pointer arithmetic, and access rules, yet **does not by itself verify that `p` points to a live object**.

A pointer is valid for a specific operation only if all conditions on **object, lifetime, alignment, type, and address range** are satisfied.

## 5. `p` differs from `*p`: tracking assignments via addresses

Consider:

~~~c
int a = 10;
int b = 20;

int *p = &a;
*p = 15;
p = &b;
*p = 25;
~~~

Trace table:

| Step | `a` | `b` | `p` points to | Effect |
| --- | ---: | ---: | --- | --- |
| Initialize | 10 | 20 | None yet | Two `int` objects |
| `p = &a` | 10 | 20 | `a` | Stores access target |
| `*p = 15` | 15 | 20 | `a` | **Modifies `a`**, does not change `p` |
| `p = &b` | 15 | 20 | `b` | **Changes `p`'s target**, modifies neither `a` nor `b` |
| `*p = 25` | 15 | 25 | `b` | **Modifies `b`** |

Diagram:

~~~text
After p=&a:      p ------> a[10]    b[20]
After *p=15:     p ------> a[15]    b[20]
After p=&b:      a[15]    p ------> b[20]
After *p=25:     a[15]    p ------> b[25]
~~~

**Core rule:**

- `p = &b` changes **the value of pointer `p`**, i.e., which target it points to.
- `*p = 25` changes **the contents of the object currently pointed to by `p`**.

Distinguishing these two operations unlocks understanding of many bugs involving linked lists, buffers, pointer parameters, and resource management.

### 5.1. Aliasing: multiple pointers to the same object

~~~c
int value = 5;
int *p = &value;
int *q = &value;

*p = 8;
/* value == 8 and *q == 8 */
~~~

`p` and `q` **alias**: both point to `value`. When `*p=8` mutates the object, reading through `q` also observes the new value in a sequential model with no other modifications.

Sharing data is useful, but also requires knowing **who can modify it** and whether the pointers remain valid.

### 5.2. Pointer equality compares pointers, not contents

~~~c
int a = 7, b = 7;
int *p = &a, *q = &b;

/* *p == *q is true: both int values equal 7. */
/* p == q is false: the two pointers point to two distinct objects a and b. */
~~~

If you need to compare **the data's value**, use `*p == *q` when both accesses are valid. If you need to know whether two pointers point to the same location, use `p == q` per pointer comparison rules.

Do not assume every pair of pointers has a **meaningful greater/less ordering**; relational ordering is only defined in specific situations, such as positions within the same array.

## 6. Pointers have types, sizes, and alignment requirements

Suppose:

~~~c
int i = 5;
double d = 2.5;

int *pi = &i;
double *pd = &d;
~~~

`pi` and `pd` have different types. When dereferencing:

- `*pi` interprets an object of type `int`.
- `*pd` interprets an object of type `double`.

You cannot take an arbitrary address value and arbitrarily use `double *` to read data that is actually `int`. Rules for **effective type / strict aliasing**, alignment, and lifetime can cause undefined behavior if violated.

### 6.1. `sizeof(T)` and pointer size are two different quantities

~~~c
#include <stdio.h>

int main(void) {
    printf("sizeof(int) = %zu\n", sizeof(int));
    printf("sizeof(int*) = %zu\n", sizeof(int *));
    printf("sizeof(double) = %zu\n", sizeof(double));
    return 0;
}
~~~

Results are **platform-dependent**. On many common 64-bit platforms, `sizeof(int*)` may be 8 and `sizeof(int)` is often 4; however, **that is not guaranteed for every C implementation**.

In particular, function pointers, object pointers, and special pointer types must not be assumed to always have the same size or representation across all architectures just because an example on a personal machine does.

### 6.2. Alignment is a requirement on storage location

A type may require its objects to start at addresses matching its **alignment**. Illustrative example: if a type requires 4-byte alignment, hypothetical addresses `1000` and `1004` fit in a simple model, whereas `1001` does not.

Casting an unaligned byte pointer to `int *` and dereferencing it can violate alignment and trigger undefined behavior. If you need to decode an integer from a byte buffer in a protocol format, use byte reads or copy bytes into a valid object per language rules and byte order rather than arbitrary casts.

### 6.3. Do not confuse address representation width with physical RAM

A process has a **virtual address space**; pointer width does not simply equal "how much RAM is plugged into the machine." Virtual addresses can be mapped to RAM, files, device regions, or remain unmapped, depending on the operating system.

## 7. Arrays and pointer arithmetic: stepping by element, not arbitrary bytes

With a C array:

~~~c
int a[4] = {10, 20, 30, 40};
int *p = a;

int x = p[0];      /* 10 */
int y = *(p + 2);  /* 30 */
~~~

In many **expressions**, the array name `a` decays to a pointer to its first element `&a[0]`. Thus `p=a` makes `p` point to `a[0]`.

### 7.1. Element address formula

For an array of elements of type `T` with size `w=sizeof(T)` and first-element address `B`, the address model is:

\[
\operatorname{addr}(a[i])=B+i\cdot w,\quad 0\le i<n.
\]

Assuming `sizeof(int)=4` bytes and `B=1000`:

| Expression | Hypothetical address | Value |
| --- | ---: | ---: |
| `a[0]` | 1000 | 10 |
| `a[1]` | 1004 | 20 |
| `a[2]` | 1008 | 30 |
| `a[3]` | 1012 | 40 |

`p+2` does **not** add 2 bytes to the `int *` pointer address. It advances by **two `int` elements**, corresponding to 8 bytes in this model.

### 7.2. `a[i]` and `*(a+i)`

For valid `i` when access conditions are met:

~~~c
a[i]
*(a + i)
~~~

access the element identically in C. This is the basis for understanding "O(1) indexed access" in the RAM model: compute the index offset and read the element, **without scanning preceding elements**.

However, reading `a[i]` is valid only when `i` is in the range with a corresponding object; the address formula does not legitimize an out-of-bounds index.

### 7.3. One-past-the-end: usable as a sentinel, not dereferenceable

~~~c
int a[4] = {10, 20, 30, 40};
int *begin = a;
int *end = a + 4;

for (int *p = begin; p != end; ++p) {
    /* *p is valid while p points to one of the four elements */
}
~~~

C permits forming a pointer **one past the last element** in valid cases to act as an ending bound. However:

~~~c
/* Do not read *(a + 4): this is one-past-the-end. */
~~~

A one-past pointer **is not a pointer to a fifth element**. Dereferencing it is undefined behavior.

### 7.4. Negative indices do not mean "last element" like in Python

~~~c
int a[3] = {10, 20, 30};
/* a[-1] does not get the last element; this access lies before a[0]. */
~~~

In Python, `items[-1]` is a valid way to get the last element of a non-empty list. You must not apply that rule to C. To get the last element of a C array with `n>0`, use `a[n-1]`.

### 7.5. Pointer arithmetic is bounded to the array object

Operations like `p+i` or `p-q` have guaranteed semantics only within the bounds and rules of **the same array object** (including one-past where permitted). Do not add a large number to a pointer and assume you can read the "adjacent" memory as valid program data.

The difference of two pointers into the same array has type `ptrdiff_t` (declared in `<stddef.h>`) and is measured in **elements**, not bytes. Array size and subtraction results must also stay within what this type can represent.

### 7.6. `a` and `&a` have different types even if they print the same address

~~~c
int a[4] = {10, 20, 30, 40};

int *p = a;           /* pointer to the first element */
int (*whole)[4] = &a; /* pointer to the entire array of four ints */
~~~

- `p+1` advances to element `a[1]`.
- `whole+1` advances past **an entire `int[4]` array object** in valid corresponding pointer arithmetic.

Their initial printed address representation may look identical, yet **pointer type determines operation meaning**.

## 8. NULL pointers, uninitialized pointers, and dangling pointers

These three concepts are often confused as "empty pointers":

1. **Null pointer:** a special pointer value that does not point to any valid object/function.
2. **Uninitialized pointer:** a pointer variable not yet initialized; reading or using its indeterminate value can lead to severe bugs.
3. **Dangling pointer:** a pointer value that once pointed to an object, yet the object's lifetime ended or its memory was freed.

### 8.1. Null pointer

~~~c
#include <stddef.h>

int main(void) {
    int *p = NULL;

    if (p != NULL) {
        /* Only dereference if there is a valid suitable pointer. */
        (void)*p;
    }

    return 0;
}
~~~

`NULL` is a **null pointer constant** defined by the C library/standard. Checking `p != NULL` avoids **dereferencing a null pointer**, but is **insufficient** to conclude that an arbitrary non-null pointer is still valid.

### 8.2. Uninitialized pointer

~~~c
void bad(void) {
    int *p;
    /* Do not use *p here: p does not yet have a determinate pointer value. */
}
~~~

Do not assume an uninitialized pointer "must equal NULL." It can have an indeterminate value and using it can cause undefined behavior.

### 8.3. Dangling pointer

~~~c
#include <stdlib.h>

int main(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return 1;
    }

    *p = 42;
    free(p);

    /* Do not use *p after free: the allocated region's lifetime has ended. */
    return 0;
}
~~~

After `free(p)`, **the allocated object is no longer valid**. The pointer `p` does not automatically turn into `NULL` just because `free` was called. Do not check `p != NULL` and infer that `*p` is safe.

Setting `p = NULL` after `free(p)` sometimes helps prevent accidentally reusing **that specific variable `p`**, yet does not fix **other aliases** holding values pointing to the freed region.

### 8.4. Checking `p != NULL` is not a proof of safety

Before reading `*p`, you need to know:

- `p` points to a live, accessible object.
- The address meets the type's alignment.
- The access obeys type/const/aliasing rules.
- The memory region has the required access permissions.
- No data race or concurrent condition invalidates the data.

A non-null pointer can still violate any of these conditions.

## 9. Passing pointers to functions: accessing caller objects

In C, ordinary arguments are **passed by value**. When passing a pointer, **the pointer value is copied** into the function's parameter. However, both the copy and the original pointer can point to the same object.

### 9.1. Passing `int` by value

~~~c
#include <stdio.h>

void increment_local(int n) {
    n += 1;
}

int main(void) {
    int count = 5;
    increment_local(count);
    printf("%d\n", count); /* 5 */
    return 0;
}
~~~

`n` is a parameter initialized to 5. `n+=1` modifies **the local variable `n`**, not `count` in `main`.

### 9.2. Passing an address so a function modifies the original object

~~~c
#include <stdio.h>

void increment_target(int *target) {
    if (target != NULL) {
        *target += 1;
    }
}

int main(void) {
    int count = 5;
    increment_target(&count);
    printf("%d\n", count); /* 6 */
    return 0;
}
~~~

In the call `increment_target(&count)`:

1. `&count` produces a pointer value to `count`.
2. Parameter `target` receives **a copy of that pointer value**.
3. `*target += 1` accesses **the `count` object** and increments it from 5 to 6.

This is not C "passing a variable by reference" in C language syntax. C still **passes by value**; it is just that **the value passed this time is a pointer**.

### 9.3. Swapping two numbers with pointers

~~~c
#include <stdio.h>

void swap_ints(int *left, int *right) {
    int tmp = *left;
    *left = *right;
    *right = tmp;
}

int main(void) {
    int a = 7;
    int b = 12;

    swap_ints(&a, &b);
    printf("%d %d\n", a, b); /* 12 7 */
    return 0;
}
~~~

The function requires **two valid pointers to writable `int` objects**. If `left==right` and both point to a valid `int`, the algorithm leaves that object's value unchanged. If either pointer is invalid, it must not be dereferenced.

### 9.4. `const T *`: the function may only read through this path

~~~c
int sum_array(const int *data, size_t n) {
    int sum = 0;
    for (size_t i = 0; i < n; ++i) {
        sum += data[i];
    }
    return sum;
}
~~~

In the illustrative snippet, parameter `const int *data` forbids the function from assigning `data[0]=...` **through that pointer**. The function still requires preconditions: `data` has at least `n` valid elements, the sum does not overflow signed `int`, and data is not concurrently modified in an invalid way.

**`const` does not prove the entire object is globally immutable**: another non-const reference path to an originally non-const object can exist and mutate it under language rules.

## 10. Pointer to pointer: when you want to change the pointer value itself

In `void change(int *p)`, parameter `p` is **a copy**. `p=&other` inside the function only changes that copy, not the caller's pointer.

~~~c
#include <stdio.h>

void redirect_local(int *p, int *other) {
    p = other;         /* only changes local parameter p */
    (void)p;
}

int main(void) {
    int a = 1, b = 2;
    int *p = &a;

    redirect_local(p, &b);
    printf("%d\n", *p); /* 1: p in main still points to a */
    return 0;
}
~~~

To let a function update **the pointer variable itself** in the caller, pass **the address of the pointer variable**, i.e., use a pointer to a pointer:

~~~c
#include <stdio.h>

void redirect(int **destination, int *new_target) {
    *destination = new_target;
}

int main(void) {
    int a = 1, b = 2;
    int *p = &a;

    redirect(&p, &b);
    printf("%d\n", *p); /* 2: p now points to b */
    return 0;
}
~~~

### 10.1. Reading each star level

~~~text
a            : int object
p            : variable of type int *, pointing to int
&p           : address of variable p, type int **
*(&p)        : variable p itself, type int *
**(&p)       : object a/b that p currently points to, type int
~~~

Each level of `*` adds one dereference step in a valid pointer chain. However, do not learn a shortcut like "two stars are always safe if there are two arrows": **both dereferences** require live, properly typed, valid targets.

### 10.2. An application: allocating and returning a pointer via an out-parameter

~~~c
#include <stdlib.h>

int make_number(int **out) {
    if (out == NULL) {
        return 0;
    }

    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return 0;
    }

    *p = 42;
    *out = p;
    return 1;
}

int main(void) {
    int *value = NULL;

    if (!make_number(&value)) {
        return 1;
    }

    /* Use *value while the pointer is still valid. */
    free(value);
    value = NULL;
    return 0;
}
~~~

The function stores the allocated region's address into **the caller's pointer variable `value`** via `*out=p`. It must not write `*out` if `out==NULL`.

This is only an example of the `T **` passing technique; production APIs must document **who owns the new region, when it must be freed, and what happens on failure**.

## 11. Dynamic allocation: `malloc`, `free`, and lifetime management responsibility

When data size is only known at runtime or data must outlive a local block, a C program can use dynamic allocation.

### 11.1. A valid allocation lifecycle

~~~c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t n = 5;
    int *values = malloc(n * sizeof *values);

    if (values == NULL) {
        return 1;
    }

    for (size_t i = 0; i < n; ++i) {
        values[i] = (int)(i + 1);
    }

    for (size_t i = 0; i < n; ++i) {
        printf("%d\n", values[i]);
    }

    free(values);
    values = NULL;
    return 0;
}
~~~

Steps:

1. `malloc` requests a region large enough for `n` `int` elements.
2. Returns a pointer value to the allocated region on success; otherwise returns `NULL`.
3. Memory from `malloc` **does not have initialized `int` values** from that call itself; the example writes elements before reading.
4. Use the region with valid type, alignment, and size.
5. `free` returns the allocated region to the memory manager.
6. Never reuse any dangling pointer pointing to the region after `free`.

### 11.2. Why use `sizeof *values`?

~~~c
int *values = malloc(n * sizeof *values);
~~~

This form ties the size to **the type `values` points to**. If the pointer type is later changed, `sizeof *values` automatically reflects the new target type, reducing under-allocation risk compared to hardcoding `4` or a mismatched `sizeof`.

In C, the `void *` returned by `malloc` converts to an appropriate object pointer on assignment without an explicit cast. These details differ from C++ `new`/`delete`.

### 11.3. Avoiding size overflow during allocation

The expression `n * sizeof *values` can **overflow the integer type `size_t`** before reaching `malloc` if `n` is very large.

A conceptual check:

~~~c
#include <stdint.h>
#include <stdlib.h>

int *allocate_ints(size_t n) {
    if (n == 0) {
        return NULL; /* this API convention does not allocate empty arrays */
    }

    if (n > SIZE_MAX / sizeof(int)) {
        return NULL; /* avoid overflow when multiplying */
    }

    return malloc(n * sizeof(int));
}
~~~

The caller must still handle allocation failure and use the exact length `n`. `SIZE_MAX` is the limit of `size_t` in C environments supporting the corresponding header. Handling `malloc(0)` can be implementation-defined, so the example sets an explicit convention returning `NULL` for n=0.

### 11.4. Common heap management bugs

| Bug | Description | Potential consequence |
| --- | --- | --- |
| **Memory leak** | Losing all paths to an allocated region without freeing it | RAM grows, resources exhausted |
| **Use-after-free** | Using a pointer after the region has been `free`d | Undefined behavior, security bug |
| **Double free** | Freeing the same allocation again | Undefined behavior |
| **Invalid free** | `free`ing a pointer not validly returned by the corresponding allocator | Undefined behavior |
| **Out-of-bounds** | Accessing before/after the allocated region | Undefined behavior |
| **Uninitialized read** | Reading data before valid initialization | Indeterminate value or UB depending on case |
| **Allocation size overflow** | Multiplication overflows, allocating too small a region | Can lead to out-of-bounds writes |

**An allocator might catch some bugs on one run, yet not every wrong behavior automatically crashes.** A program with UB can appear to work normally in one configuration, then fail under optimization, a different compiler, or different data.

## 12. Object lifetimes: automatic, static, and allocated storage

In C, **storage duration** determines the span during which storage exists.

### 12.1. Automatic storage duration

~~~c
int *dangerous(void) {
    int local = 42;
    return &local; /* returns address of an object whose lifetime will end */
}
~~~

`local` has **automatic storage duration**. When the call finishes, the local object is no longer alive; the address `&local` can no longer be validly dereferenced.

Some compilers will warn. **Do not** infer from the old stack region "still holding 42" that the returned pointer is valid.

### 12.2. Static storage duration

~~~c
int *persistent_counter(void) {
    static int count = 0;
    return &count;
}
~~~

`count` has **static storage duration**, so it exists for the lifetime of program execution under the corresponding C semantics. `&count` does not become dangling simply because one call to `persistent_counter` ends.

However, `count` is **shared state across calls**. If multiple threads update it concurrently without synchronization, data races can still occur.

### 12.3. Allocated storage duration

~~~c
#include <stdlib.h>

int *create_value(void) {
    int *p = malloc(sizeof *p);
    if (p != NULL) {
        *p = 42;
    }
    return p;
}
~~~

If successful, the allocated region persists until properly freed, **not bounded by the call duration of `create_value`**. The caller or contractual owner must call `free` when no longer needed.

### 12.4. Scope and lifetime are not equivalent

| Case | Name scope | Data lifetime |
| --- | --- | --- |
| `int local=42;` in a function | Name visible within appropriate function scope | Automatic data ends upon leaving the specified scope/point |
| `static int count;` in a function | Function-local name | Object exists for the entire program |
| Region returned by `malloc` | Where the pointer has a name depends on declaration | Region exists until valid `free` |
| Python object returned | Local name may leave scope | Object can live on via external references |

**Do not use a name's scope to infer data lifetime automatically.**

## 13. Stack, heap, static data: a common model, not a mandatory physical law

A typical process can have virtual address regions with different roles:

~~~text
    Virtual address space (CONCEPTUAL DIAGRAM)
    +-----------------------------------+
    | machine code / execute-only region|
    +-----------------------------------+
    | static data, global, BSS          |
    +-----------------------------------+
    | dynamic allocation / heap         |
    |  (managed by allocator)           |
    +-----------------------------------+
    | memory-mapped regions / libraries |
    +-----------------------------------+
    | stack / call frames               |
    +-----------------------------------+
~~~

**Do not** infer that this diagram describes the exact address order or growth direction on every OS, CPU, and ABI. ASLR, dynamically loaded libraries, mmap regions, and runtimes can yield different layouts.

### 13.1. What is the stack used for?

In many ABIs, the **call stack** holds frames for function calls, return addresses, some local variables, or temporaries. However, compilers can keep variables in registers, inline functions, or perform other optimizations.

A variable declared inside a function **does not automatically have a tangible stack address** in every optimized program. "Stack" is useful as a model for managing calls and lifetimes, not a guarantee that every statement writes a RAM slot on the stack.

### 13.2. Is the heap a single growing region?

Not necessarily. An allocator may manage multiple arenas, mmap regions, free lists, slabs, or custom structures depending on the runtime/OS. A `malloc` call does not necessarily advance a single "heap pointer" monotonically.

Heap regions are also seen through the process's **virtual addresses**; mapping details down to physical memory are managed by the OS and hardware.

### 13.3. A heap object can have a short lifetime

Heap does not mean "lives forever." A `malloc`ed region can be freed immediately after one calculation. Conversely, a static object can exist for the whole program without `malloc`.

**Lifetime** depends on storage and ownership rules, not merely the label stack/heap.

## 14. Structs, field addresses, and the `->` operator

A `struct` holds multiple named fields. A pointer to a `struct` accesses fields through the same object.

~~~c
#include <stdio.h>

struct Student {
    int id;
    int score;
};

int main(void) {
    struct Student s = {101, 8};
    struct Student *p = &s;

    printf("%d\n", p->score);  /* 8 */
    p->score = 9;
    printf("%d\n", s.score);   /* 9 */

    return 0;
}
~~~

### 14.1. Dot and arrow

- `s.score` accesses field `score` on object `s`.
- `(*p).score` first dereferences `p`, then accesses the field.
- `p->score` is shorthand equivalent to `(*p).score` when `p` is valid.

The parentheses in `(*p).score` are essential because the member access operator has higher precedence than `*` in expressions; `*p.score` has a different meaning.

### 14.2. Padding and alignment make struct sizes unpredictable

~~~c
struct Example {
    char flag;
    int count;
};
~~~

You must not assert `sizeof(struct Example) == sizeof(char)+sizeof(int)` across all platforms. The compiler may add **padding** to ensure alignment of fields and of the object itself.

To find a field's byte offset in C, you can use `offsetof(struct Example, count)` from `<stddef.h>` under that macro's requirements. Do not guess offsets by summing field sizes.

### 14.3. A struct diagram does not mean fields live in independent regions

~~~text
struct Student s
+-------------------------+
| id     | score          |
+-------------------------+
  ^            ^
  |            |
  &s.id        &s.score
~~~

Fields typically belong to **one struct object** with a layout determined by the language/ABI. Field addresses are addresses of **subobjects**, not separate allocations per field.

## 15. `const` and pointer types: protecting the value or protecting the target?

The following C syntax often confuses beginners:

~~~c
int x = 10, y = 20;

const int *p = &x;  /* pointer to int read-only through p */
int *const q = &x;  /* pointer q cannot change target */
const int *const r = &x; /* both fixed like q, and read-only through r */
~~~

### 15.1. Reading table

| Declaration | Can retarget pointer elsewhere? | Can assign `*p=...` through pointer? |
| --- | --- | --- |
| `int *p` | Yes | Yes, if target is valid and writable |
| `const int *p` | Yes | No, through this pointer itself |
| `int *const p` | No after initialization | Yes, if target object is valid |
| `const int *const p` | No | No, through this pointer itself |

Example:

~~~c
int x = 10, y = 20;

const int *p = &x;
p = &y;    /* valid */
/* *p = 30;  invalid: modifying int through const int* */

int *const q = &x;
*q = 30;   /* valid: modifies x */
/* q = &y;  invalid: cannot reassign q */
~~~

**Remember:** `const int *p` does not promise "all aliases to x are forbidden from modifying it," and `int *const p` does not promise "x cannot change." One governs **the access path**, the other governs **the value of the pointer variable itself**.

### 15.2. Caution with objects actually declared `const`

If an object is defined as `const int x=5`, casting away const and **writing** to that object is undefined behavior in C. Never use casts to circumvent an immutability contract.

## 16. C++ references: an alias in language semantics

C++ has **reference types** like `int&`, in addition to pointers `int*`. References and pointers are related but **not identical**.

~~~cpp
#include <iostream>

int main() {
    int x = 10;
    int& ref = x;

    ref = 20;
    std::cout << x << "\n"; // 20
}
~~~

`ref` is a **reference name** for the object `x`. Assigning `ref=20` updates `x`, rather than changing `ref`'s "target."

### 16.1. How do C++ pointers and references differ?

| Property | `int* p` | `int& ref` |
| --- | --- | --- |
| Initialization | Can be `nullptr` or a valid address | Lvalue reference must be initialized at declaration in this case |
| Accessing value | `*p` | `ref` is used directly like the target object |
| Retargeting after init | Can be assigned another pointer | Assigning `ref = y` **assigns value to the target object**, does not rebind |
| Physical representation | Pointer value has a representation | May be implemented as an address, yet the language **does not require every reference to have the same layout as a pointer** |
| Dangling risk | Yes if the object dies | **Also yes** if the reference is used after the target's lifetime |
| Null check | `p == nullptr` | A valid reference has no defined null state like a pointer |

### 16.2. Assigning through a reference does not change the referenced object

~~~cpp
int x = 10;
int y = 99;
int& ref = x;

ref = y; // updates x with y's value; ref remains an alias of x
~~~

Afterward `x=99`, `y=99`, and `ref` still references `x`. Do not read `ref=y` as "the reference now points to y."

### 16.3. `const` reference and lifetime

~~~cpp
#include <string>

void show(const std::string& text) {
    // Can read text via reference; cannot mutate via text.
}
~~~

`const std::string&` is commonly used to accept large objects without copying. However, the reference must refer to an object that stays alive throughout its use.

C++ has **lifetime extension rules** for temporaries bound to references in certain expressions; these rules have many exceptions, so do not assume "every referenced temporary lives forever."

### 16.4. Rvalue references and move

C++ also has `T&&` (rvalue reference), used in move semantics/perfect forwarding. It is **not merely a two-star pointer**, nor a "reference pointing to an address" in the C sense. At an introductory level, just know C++ distinguishes several reference categories to express value usage and optimize resource transfer; learn more when studying C++ ownership management.

## 17. Ownership and RAII: who is responsible for freeing?

A pointer shows a way to **access data**, yet the C type `T*` alone does not answer who **owns the memory region** and who must free it.

Common models:

- **Unique ownership:** one primary owner holds responsibility for freeing.
- **Shared ownership:** multiple owners can extend lifetime until none remain.
- **Borrowing:** using a resource within allowed limits without owning it.
- **Automatic memory management:** the runtime controls reclamation, typically based on reachability or related mechanisms.

### 17.1. RAII in C++

**RAII (Resource Acquisition Is Initialization)** ties a resource to the lifetime of a managing object. When the RAII object is destroyed along normal control flow, its destructor cleans up the resource.

~~~cpp
#include <iostream>
#include <memory>

int main() {
    auto value = std::make_unique<int>(42);

    std::cout << *value << "\n"; // 42
    // unique_ptr frees the object when destroyed.
}
~~~

`std::unique_ptr<int>` represents **exclusive ownership** of an appropriately allocated `int` object. When exceptions occur, destructors can still run during normal stack unwinding, avoiding missed `delete`s.

### 17.2. `shared_ptr` and `weak_ptr`

~~~cpp
#include <memory>

int main() {
    auto owner = std::make_shared<int>(42);
    std::shared_ptr<int> other = owner;
    std::weak_ptr<int> observer = owner;

    if (auto locked = observer.lock()) {
        // *locked is valid while locked holds shared ownership.
    }
}
~~~

- `shared_ptr` uses ownership counting to manage multiple owners.
- `weak_ptr` does not itself extend lifetime as a strong owner.
- When objects hold `shared_ptr`s in a **cycle**, counts may never reach 0 even with no external paths; `weak_ptr` can help break cycles.
- `observer.lock()` attempts to produce a valid `shared_ptr` or returns empty if the object's lifetime has ended.

### 17.3. Owning files/sockets differs from owning RAM

RAII is also useful for locks, files, sockets, and system handles. However, closing a resource on scope exit **does not mean** data was committed, backed up, or durably synced. Memory management is only part of a **resource contract**.

## 18. Rust: borrowing and lifetime checking

Rust uses **ownership, borrowing, and lifetimes** to prevent many memory access bugs at compile time in **safe code**.

~~~rust
fn length_of(text: &String) -> usize {
    text.len()
}

fn main() {
    let message = String::from("xin chao");
    let n = length_of(&message);
    println!("{}", n);
    println!("{}", message);
}
~~~

`&message` provides a **shared reference** for reading. `length_of` does not take ownership of `message`.

### 18.1. Borrowing to mutate

~~~rust
fn add_mark(text: &mut String) {
    text.push('!');
}

fn main() {
    let mut message = String::from("Hi");
    add_mark(&mut message);
    println!("{}", message); // Hi!
}
~~~

`&mut` expresses a **mutable reference** with borrowing rules restricting conflicting read/write paths during active use. It does not mean "each object can have only one pointer in the whole program"; multiple shared references can still be valid.

### 18.2. References to dead local variables are rejected

Example that **does not compile in safe Rust**:

~~~rust
// INVALID:
// fn bad<'a>() -> &'a String {
//     let s = String::from("local");
//     &s
// }
~~~

`s` ends its lifetime when the function finishes, so you cannot return a reference outliving the target object. Rust also supports **raw pointers** and `unsafe` for systems programming; unsafe operations are not guaranteed safe if the programmer violates invariants.

### 18.3. Identical symbols do not imply identical semantics

`&` in Rust, address-of `&` in C, and `&` in C++ reference declarations have different roles depending on language and context. When learning multiple languages, you must **read each type system's rules** rather than copying a syntax trick directly.

## 19. Python: names, objects, and references

Python is commonly explained via a **names bound to objects** model, unlike an `int` variable with an explicit address in C.

~~~python
a = [1, 2]
b = a
a.append(3)

print(a)        # [1, 2, 3]
print(b)        # [1, 2, 3]
print(a is b)   # True
~~~

Diagram:

~~~text
Name a ---+
          |
          v
       List L1: [1, 2, 3]
          ^
          |
Name b ---+
~~~

### 19.1. Rebinding differs from mutation

~~~python
a = [1, 2]
b = a
a = [3, 4]

print(a)  # [3, 4]
print(b)  # [1, 2]
~~~

Rebinding name `a` to a new list does not mutate the old list that `b` references.

### 19.2. Equality and identity

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)  # True: equal contents
print(a is b)  # False: two distinct objects
print(a is c)  # True: same object
~~~

`==` expresses **data-type equality**; `is` checks **same object**. Do not use `is` to compare integer/string values, as the runtime may intern or reuse objects in certain cases.

### 19.3. `id()` is not a contract returning a RAM address

~~~python
items = []
print(id(items))
~~~

`id(items)` returns a unique, stable integer identifier **during the object's lifetime** per Python's contract. In CPython, it often relates to the object's address, yet there is no guarantee that every Python runtime uses RAM addresses for `id`. You cannot take `id(items)+8` and dereference it like a C `int*` in ordinary Python.

### 19.4. Python lists and C arrays have different layouts

A Python `list` typically holds an **array of object references**, not directly a contiguous sequence of equal-sized C `int`s. Hence `a[i]` is still typically O(1), yet the `int` objects the list points to do not have to sit adjacent in RAM.

### 19.5. Python parameter passing: call by sharing

~~~python
def mutate(items):
    items.append(9)

def replace(items):
    items = [0]

data = [1]
mutate(data)
replace(data)

print(data)  # [1, 9]
~~~

Parameter `items` is a local name bound to the passed object. `append` mutates the shared list, whereas `items=[0]` only rebinds the local name inside `replace`.

Do not describe Python as having two different parameter-passing mechanisms for `int` and `list`: the observed difference comes mainly from **mutability and operation kind**.

## 20. Object references in Java and JavaScript

### 20.1. Java: references passed by value

~~~java
class Box {
    int value;
}

class Demo {
    static void update(Box box) {
        box.value = 9;
    }

    public static void main(String[] args) {
        Box a = new Box();
        a.value = 1;

        Box b = a;
        update(b);

        System.out.println(a.value); // 9
    }
}
~~~

`a` and `b` reference the same `Box` object. `update` receives **a copy of the reference value**, so changing field `box.value` affects the same object. Writing `box=new Box();` inside the method would not change variable bindings `a` or `b` in the caller.

Java does not allow raw pointer arithmetic on object references in ordinary application code; the GC and runtime manage physical addresses.

### 20.2. JavaScript: bindings and mutable objects

~~~javascript
const a = { score: 7 };
const b = a;

b.score = 9;
console.log(a.score); // 9
~~~

Both bindings reference the same object. Conversely:

~~~javascript
let a = { score: 7 };
const b = a;
a = { score: 10 };
console.log(b.score); // 7
~~~

Reassigning `a` does not change `b`. `const` in JavaScript forbids **rebinding**, yet **does not make the object immutable**:

~~~javascript
const student = { score: 7 };
student.score = 9; // valid
~~~

### 20.3. Primitives vs. objects

~~~javascript
let x = 5;
let y = x;
x = 9;
console.log(y); // 5
~~~

For numeric primitives, reassigning `x` does not change `y`. For mutable objects, changing a property is observable through all aliases. This is a language-level reference model, **not permission to add addresses and read bytes like C**.

## 21. Garbage collection and reachability

An automatically memory-managed runtime can use **reachability from roots** or other mechanisms to decide which objects to keep.

~~~text
Runtime roots (global, frames, ...)
        |
        +------> Object A ----> Object B

Object C <----------> Object D
 (no remaining path from roots to C/D)
~~~

With a tracing GC, if `C` and `D` are no longer reachable, both can be reclaimed even though they reference each other.

### 21.1. Reference counting and cycles

In reference counting, each object tracks the count of counted references to it. When it hits 0, it can be freed. If two objects reference each other, counts may not reach 0 even after losing all external paths.

CPython typically combines reference counting with a cycle collector; other Python runtimes may use different strategies.

### 21.2. Even with GC, business-level memory leaks can occur

If a cache or event listener keeps references to objects no longer needed, the objects remain **reachable** and are not reclaimed. That is a **retention leak** or logical memory leak, even without forgetting to call `free`.

GC also does not automatically:

- Lock concurrent updates.
- Close files and sockets at required deadlines.
- Roll back DB transactions.
- Prevent two aliases from modifying the same data.

### 21.3. Do not rely on when GC runs

An object no longer used in the current scope is not necessarily reclaimed **immediately** in every runtime. For non-RAM resources, use explicit management mechanisms such as Python's `with` or Java's `try-with-resources`, rather than relying on finalizers running on time.

## 22. Aliasing and program optimization

**Aliasing** is when multiple pointers or access paths can point to the same object.

~~~c
int x = 1;
int *p = &x;
int *q = &x;
*p = 5;
/* *q == 5 if validly read in a sequential program */
~~~

### 22.1. Two parameters can alias

~~~c
void update(int *a, int *b) {
    *a = 10;
    *b = 20;
}
~~~

If `a==b` and the target is validly writable, after the function the target's value equals **20**. If they point to two distinct objects, one is 10 and the other is 20.

Therefore, the signature `void update(int*,int*)` is insufficient to determine post-call state without knowing **the aliasing relationship of the arguments**.

### 22.2. Compilers must preserve behavior of valid programs

Optimizations must not arbitrarily assume two access paths do not alias if the language permits them to alias. C/C++ have specific type and aliasing rules, and C has `restrict` under suitable conditions to express a no-aliasing promise. If that promise is violated, the program can lose semantic guarantees.

### 22.3. Immutability reduces confusing shared state

If a data structure is not modified via another reference path while a function reads it, reasoning about correctness and optimizing are usually easier. However, `const int *` only restricts modification **through that pointer** under C rules; it does not prove no other alias can modify an originally mutable object.

## 23. The most important memory safety bugs

| Bug | Meaning | Typical example |
| --- | --- | --- |
| **Out-of-bounds** | Accessing beyond array bounds | `a[n]` in an array of `n` elements |
| **Use-after-free** | Using a `free`d region | `*p` after `free(p)` |
| **Dangling reference** | Using a reference after target lifetime | Returning `&local` from a C function |
| **Double free** | Freeing an allocation again | `free(p); free(p);` |
| **Invalid free** | Freeing a pointer of wrong origin/address | `free(&local)` |
| **Null dereference** | Dereferencing a null pointer | `*p` when `p=NULL` |
| **Uninitialized access** | Reading an uninitialized pointer/value | `int *p; *p=1;` |
| **Misalignment** | Accessing with wrong type alignment | Casting an unaligned byte pointer to read `int` |
| **Type aliasing violation** | Accessing via disallowed type | Using an incompatible pointer type to read an object |
| **Data race** | Unsynchronized conflicting read/write | Two threads mutating the same ordinary `int` |

### 23.1. Crashing is not the only symptom of a bug

A C program with undefined behavior might **not crash** on a given run. That does not prove validity. Changing compilers, optimization levels, data, or memory layout can make the bug manifest differently.

### 23.2. Reused memory does not resurrect a dangling pointer

After `free`, the allocator may reuse **the same numerical address** for a new allocation. Seeing two printed addresses match does not make the old pointer valid: lifetime, provenance, and access permission rules must still be met.

### 23.3. Layers of defense

- **Type systems and languages:** borrow checking, bounds checking, lifetime rules.
- **APIs:** pointers paired with lengths, clearly documented ownership.
- **Testing/builds:** AddressSanitizer, UndefinedBehaviorSanitizer, static analysis, fuzzing.
- **OS/hardware:** page protection, memory permissions, ASLR.
- **Design:** minimize mutable aliasing, use safe containers, centralize resource management.

No single layer replaces all others. For instance, ASLR helps reduce exploitability of some bugs yet **does not fix the underlying out-of-bounds bug in code**.

## 24. Virtual memory: process addresses are not necessarily physical addresses

Modern operating systems typically give each process a **virtual address space**.

~~~text
Process A: virtual address 0x1000 --> page table A --> physical frame X
Process B: virtual address 0x1000 --> page table B --> physical frame Y
~~~

Two processes can use **the same virtual address number** while accessing two different RAM regions, or be configured by the OS to share pages where appropriate.

### 24.1. MMU, page tables, and TLB

- **MMU** cooperates with hardware/page tables to translate virtual addresses and enforce access permissions.
- **Page table** determines where a virtual page maps and can carry permission metadata.
- **TLB** caches frequently used address translations.
- **Page fault** can be a normal event for the OS to load/allocate a page, or indicate an illegal access resulting in a process fault.

Hence a page fault **does not automatically mean a pointer bug**.

### 24.2. ASLR and addresses across runs

**ASLR (Address Space Layout Randomization)** can shift the virtual locations of regions across different runs. Allocators, libraries, and runtime context also influence layout. Never hardcode an address printed on a previous run and reuse it as if it were a durable address of the same object.

### 24.3. Cache and complexity

In the RAM model, reading `a[i]` at a valid index is typically O(1); on real machines, cache misses, TLB misses, page faults, or locality make absolute latency vary. **Big-O** and **actual memory performance** are complementary perspectives.

## 25. Do not send raw pointers over the network or use them as DB IDs

Suppose a C program has:

~~~c
int value = 42;
int *p = &value;
~~~

Sending the bytes representing `p` to another machine does not mean the other machine can access `value`. A pointer value belongs to **its process context, address space, type, and lifetime**; the receiving machine has its own context.

### 25.1. Sending data requires serialization

Instead of sending a pointer, systems should send **values and relationships** in a protocol format:

~~~text
Logical data: student_id=101, score=8

Illustrative JSON:
{"student_id":101,"score":8}
~~~

The receiver decodes it into new objects and manages its own addresses. Object addresses on two machines do not need to match and usually do not.

### 25.2. Durable IDs differ from RAM addresses

`student_id` in a database is a **logical** identifier. A pointer pointing to an object exists only within one runtime context. Saving address `p` into a DB does not create a key usable after a process restart. Likewise, do not treat Python's `id(obj)` as a durable foreign key.

### 25.3. Serializing a linked list

~~~text
Node A: value=5, next ----> Node B
Node B: value=9, next ----> NULL
~~~

When saving to a file or sending over a network, store **values and relationships** (e.g., node order or IDs), rather than copying raw `next` pointers to reuse in another process.

This is a key connection between **pointers, data structures, information representation, and distributed systems design**.

## 26. Pointers as the foundation of linked lists and trees

A **singly linked list** consists of nodes. Each node holds data and a link to the next node.

~~~text
head
 |
 v
+---------+     +---------+     +---------+
| 5 | next|---->| 9 | next|---->|12 | NULL|
+---------+     +---------+     +---------+
~~~

Nodes do not need to sit contiguously in RAM like elements of a C array. The predecessor–successor relationship is represented by the **`next` pointer**, not the next address by formula `B+i×w`.

### 26.1. Illustrative implementation in C

~~~c
#include <stdio.h>
#include <stdlib.h>

struct Node {
    int value;
    struct Node *next;
};

int main(void) {
    struct Node *first = malloc(sizeof *first);
    if (first == NULL) {
        return 1;
    }

    struct Node *second = malloc(sizeof *second);
    if (second == NULL) {
        free(first);
        return 1;
    }

    first->value = 5;
    first->next = second;
    second->value = 9;
    second->next = NULL;

    for (struct Node *p = first; p != NULL; p = p->next) {
        printf("%d\n", p->value);
    }

    free(second);
    free(first);
    return 0;
}
~~~

Two-line output:

~~~text
5
9
~~~

Here:

- `first` and `second` point to **two separate allocations**.
- `first->next=second` forms the logical link between nodes.
- `second->next=NULL` marks the end of the list.
- The `for` loop traverses along **`next` links**, not `p+1`.
- Finally both allocations are freed exactly once.

### 26.2. Complexity and locality

With `n` nodes:

- Accessing the first node via `head`: O(1).
- Finding the `i`-th element: typically O(i), up to O(n) due to following links.
- Traversing the entire list: O(n).
- Inserting a node **after a known node**: can be O(1) given the new node and valid update conditions.
- Finding an insertion or deletion position by **value**: may take O(n) to search.

Linked lists allow updating links at certain positions without shifting whole blocks of elements, yet usually spend extra **pointer memory** and have poorer cache locality than contiguous arrays.

### 26.3. Bug when freeing a list

A classic bug pattern:

~~~c
/* Wrong logic example, do not use:
for (struct Node *p = head; p != NULL; p = p->next) {
    free(p);
}
*/
~~~

After `free(p)`, the `p=p->next` step attempts to read from the freed node → **use-after-free**.

The right approach saves `next` before freeing:

~~~c
struct Node *p = head;

while (p != NULL) {
    struct Node *next = p->next;
    free(p);
    p = next;
}
~~~

This function assumes the list has nodes separately allocated by an appropriate allocator, has no cycles, and is owned by the caller. If multiple structures point to nodes or the list has cycles, a different ownership contract is required.

### 26.4. Trees and graphs are also reference relationships

A binary tree node can contain `left` and `right` pointing to child nodes. A graph can store lists of adjacent vertex references/IDs. **Pointers represent connecting edges in memory**, yet when serializing, we usually convert edges into **logical IDs or indices** rather than writing raw pointers.

## 27. Buffers and bytes: from addresses to protocol data

A **buffer** is a storage region used to hold data while reading, writing, or communicating. For example, a network packet might represent length with **two big-endian bytes** at the start, followed by the payload.

~~~text
Byte index:     0        1       2       3        ...
             +--------+--------+--------+--------+
Contents:    | len_hi | len_lo | payload byte ... |
             +--------+--------+--------+--------+
~~~

To read safely:

1. Know the **address/access path to the buffer**.
2. Know the **actual buffer length**.
3. Check the buffer has enough bytes for the header.
4. Decode the length per the protocol format.
5. Check the payload has enough bytes per the header.
6. Only then access the payload.

### 27.1. C example decoding a header

~~~c
#include <stddef.h>
#include <stdint.h>

int parse_packet(
    const uint8_t *buf,
    size_t n,
    size_t *payload_length
) {
    if (buf == NULL || payload_length == NULL || n < 2) {
        return 0;
    }

    size_t length = ((size_t)buf[0] << 8) | (size_t)buf[1];

    if (length > n - 2) {
        return 0;
    }

    *payload_length = length;
    return 1;
}
~~~

In this example:

- `n` is the **number of readable bytes**, not an address.
- Checking `n<2` happens **before reading `buf[0]` and `buf[1]`**.
- Cast each byte to `size_t` before left-shifting.
- `length > n-2` is computed only after knowing `n≥2`, avoiding unsigned underflow when `n<2`.
- The function returns 0 if data is invalid, without reading the payload.
- The calling API must also ensure `buf` points to a region of at least `n` genuinely valid bytes; a `NULL` comparison alone does not prove that.

### 27.2. Endianness and layout must follow the protocol

If the two length bytes are `0x01`, `0x02`, big-endian represents:

\[
length=1\cdot256+2=258.
\]

Do not directly cast `buf` to `uint16_t*` and read, as that may violate **alignment**, read in CPU endianness rather than protocol endianness, or violate type-access rules. Explicit byte decoding is much easier to keep under control.

### 27.3. Pointer + length is an important pair of information

A raw pointer does not know how long its buffer is. An API like:

~~~c
void process(const unsigned char *data, size_t length);
~~~

passes separately:

- `data`: start of the data region.
- `length`: number of bytes permitted to be read under the contract.

In modern languages, a **slice/span** packages pointer and length into a unified interface, avoiding many bounds bugs. Even with a slice, however, you must understand the lifetime and ownership of the underlying data region.

## 28. Concurrency: multiple pointers to one cell do not make updates atomic

Suppose two threads both update one variable:

~~~text
counter = 0

Thread A reads 0
Thread B reads 0
Thread A computes 1 then writes 1
Thread B computes 1 then writes 1

Final observed state can be 1 in a compound-operation model.
~~~

Each individual read/write may take constant time, yet a **read–modify–write** operation does not automatically become an atomic update.

### 28.1. In C/C++, a data race can be undefined behavior

If threads access a non-atomic object, at least one writes, and there is no appropriate synchronization relation, a **data race** in C/C++ leads to undefined behavior. There is no guarantee the final result can only be 1 or 2 as in a simple interleaving model.

### 28.2. Atomic counter in C11

~~~c
#include <stdatomic.h>

atomic_int counter = ATOMIC_VAR_INIT(0);

void increment(void) {
    atomic_fetch_add_explicit(
        &counter,
        1,
        memory_order_relaxed
    );
}
~~~

For the goal of **independently counting atomic increments**, `memory_order_relaxed` can be suitable because it guarantees atomicity of the update on `counter` without imposing stronger ordering constraints for other data.

Do not infer that `relaxed` suffices to synchronize a multi-field structure with cross-field invariants. In such cases, a mutex or an atomic protocol with appropriate memory ordering may be required.

### 28.3. Multi-process systems need synchronization at the right layer

A mutex in one process does not lock data modified by multiple instances on other machines. If the logical variable is **a balance in a DB**, you may need a transaction, constraints, and atomic updates at the storage layer.

Address and pointer concepts help understand **memory sharing within one context**, whereas distributed systems must use **logical identifiers, messages, and protocols** to coordinate.

## 29. Debugging pointers: observing value, target, lifetime, and permissions

When seeing a memory-related bug, don't just ask "is `p` equal to NULL?" Ask a sequence of questions:

1. **Where was the pointer created from?** `&local`, `malloc`, array element, external API?
2. **Was it validly initialized?**
3. **Has the target been freed or left scope/lifetime?**
4. **Is the pointer within the object/array bounds?**
5. **Are type and alignment suitable?**
6. **Is another alias modifying the data region?**
7. **Is another thread reading/writing without synchronization?**
8. **Who owns the resource and who is allowed to free it?**
9. **Were buffer lengths and allocation sizes checked for overflow?**

### 29.1. A trace diagram is worth more than a hex address

Example:

~~~text
Time t0:
  owner p ---> Block B (alive)
  alias q ---/

Time t1:
  free(p) --> Block B's lifetime ends

Time t2:
  q is still an old alias --> must not read *q
~~~

The important information is **Block B's lifetime**, not whatever hex value `p` or `q` happens to print.

### 29.2. Common tools

- **Debuggers (gdb, lldb, Visual Studio):** inspect call stacks, variables, pointers, memory regions, and crash points.
- **AddressSanitizer:** helps detect many issues like out-of-bounds and use-after-free in supported builds.
- **UndefinedBehaviorSanitizer:** helps detect certain forms of undefined behavior with instrumentation.
- **Valgrind/Memcheck on supported environments:** assists checking memory accesses and leaks.
- **Static analyzers:** attempt to spot uninitialized usage paths, invalid lifetimes, or pointer bugs before running.
- **Fuzzing:** feeds unpredictable inputs to trigger error paths, especially helpful for parsers and buffers.

No tool proves **every program is safe** simply because one run produced no warnings. Results depend on execution paths, tools, builds, and data.

### 29.3. When must input be treated as untrusted?

Sizes or indices coming from network packets, files, web requests, databases, or external libraries all require validation against **contracts and trust boundaries**. Never let a sender-claimed `length` field automatically dictate how many real bytes exist in a buffer.

### 29.4. Size calculations must be safe before access

Suppose we need to check a subrange `[offset,offset+count)` inside a buffer of length `size`. If all variables are bounded non-negative integers, we can check:

\[
offset\le size\quad\land\quad count\le size-offset.
\]

This avoids computing `offset+count` before knowing whether the sum could overflow.

## 30. Integrative case: lifecycle of a data buffer in a service

Suppose a service needs to receive a message of length `n` bytes, decode it, update a student record, and return a result.

### 30.1. Layers to distinguish

~~~text
Client sends payload bytes
        |
        v
OS receives bytes into network buffer
        |
        v
Parser reads buffer + length, checks header
        |
        v
Builds logical structure StudentUpdate
        |
        v
Checks permissions and business rules
        |
        v
Database transaction
        |
        v
Serializes response into bytes
        |
        v
Sends response over network
~~~

In this diagram:

- **Pointers** are suited for accessing in-process buffers or interacting with low-level APIs.
- **Lengths and indices** ensure we do not read outside the buffer.
- **Objects/records** represent data at the business layer.
- **`student_id`** is a logical identifier; not an object's address.
- **Transactions** enforce durable consistency rules per design conditions.
- **Serialization** converts logical data into protocol-appropriate bytes.
- **Ownership/lifetime** ensures the buffer is not freed before the parser finishes reading.

### 30.2. Responsibility table

| Component | Data held | Main risk |
| --- | --- | --- |
| Network buffer | Bytes of specified length | Out-of-bounds read, insufficient data |
| Parser | Pointer/slice into buffer | Use after buffer lifetime ends |
| Record object | ID, score, status | Modified via unexpected alias |
| Database repository | Connection, transaction | Lost update, improper rollback, I/O error |
| Serializer | Byte output | Byte order, length, format |
| Event handler | Callback with environment | Retaining resources too long or firing after teardown |

### 30.3. Illustrative invariants

During buffer processing, we can require:

\[
0\le offset\le length,
\]

\[
0\le fieldLength\le length-offset.
\]

While holding a pointer `p` to a data region, we need the resource-level invariant:

> The region `p` needs to access **is alive**, has appropriate access permissions, and matches the size/type per the contract.

At the business level there may be other invariants, such as `0≤score≤10` or not recording duplicate completions for a learner. Do not confuse **memory safety** with **business correctness**: a program that never reads out of bounds can still write wrong data if business logic is wrong.

## 31. Worked exercises

Try predicting the result or drawing address diagrams **before reading the solutions**. C examples are interpreted in a sequential model with valid pointers unless an exercise explicitly marks an error.

### Exercise 1. Address vs. value

**Problem:** An object `int x` has value 35 and hypothetical address 1000. What two pieces of information do `&x` and `x` describe?

**Solution:** `x` represents **the value 35** when read normally. `&x` is **the pointer value pointing to object x**, corresponding to hypothetical address 1000. Do not substitute `&x` with the integer 35.

### Exercise 2. Pointer and dereference

**Problem:**

~~~c
int x = 7;
int *p = &x;
*p = 11;
~~~

What is the final value of `x`?

**Solution:** **11**. `p` points to `x` and `*p=11` writes directly into object `x`.

### Exercise 3. Changing a pointer's target

**Problem:**

~~~c
int a = 2, b = 9;
int *p = &a;
*p = 5;
p = &b;
*p = 12;
~~~

What are `a` and `b` at the end?

**Solution:** `a=5`, `b=12`. `p=&b` changes **where it points**, without reverting `a` to 2.

### Exercise 4. Aliasing

**Problem:**

~~~c
int value = 3;
int *p = &value;
int *q = &value;
*q = 8;
~~~

What is `*p`?

**Solution:** **8**, because both pointers point to the same `value` object.

### Exercise 5. Two objects with equal values

**Problem:**

~~~c
int x = 5, y = 5;
int *a = &x, *b = &y;
~~~

Do `*a==*b` and `a==b` give the same result?

**Solution:** No. `*a==*b` is true because both `int` values equal 5. `a==b` is false because the two pointers point to two distinct objects.

### Exercise 6. Pointer size

**Problem:** Can you conclude `sizeof(int*)=8` from a machine being described as "64-bit"?

**Solution:** You should not conclude that without specifying the ABI/implementation. Many common 64-bit environments have 8-byte object pointers, yet guarantees about pointer size/representation are implementation-dependent.

### Exercise 7. Array element address

**Problem:** An `int` array has hypothetical first-element address `B=2000`, `sizeof(int)=4`. What is the address of `a[3]`?

**Solution:**

\[
2000+3\cdot4=2012.
\]

This is a calculation **in the hypothetical model**, not a guaranteed address in a real run.

### Exercise 8. Pointer arithmetic

**Problem:** `int *p` points to `a[1]`. Where does `p+2` point if `a` is long enough?

**Solution:** `a[3]`, because `p+2` advances **two `int` elements**, not two bytes. The condition is that the operation remains within the valid pointer range of the same array.

### Exercise 9. One-past-the-end

**Problem:** Given `int a[4]`, can you form `a+4`? Can you read `*(a+4)`?

**Solution:** You can form the **one-past pointer** in valid cases as a bound. You **must not** dereference it; no valid `a[4]` element exists.

### Exercise 10. Negative indices

**Problem:** Why are Python's `items[-1]` and C's `a[-1]` not equivalent?

**Solution:** Python lists define negative indices from the end of the sequence, whereas C has no such rule. `a[-1]` lies before the first element of a C array, not a valid way to get the last element.

### Exercise 11. Pass by value in C

**Problem:**

~~~c
void change(int x) {
    x = 100;
}

int main(void) {
    int n = 5;
    change(n);
    return 0;
}
~~~

What is `n` after the call?

**Solution:** `n=5`. The function modifies **its parameter copy `x`**, not the caller's variable.

### Exercise 12. Passing a pointer in C

**Problem:**

~~~c
void change(int *p) {
    *p = 100;
}

int main(void) {
    int n = 5;
    change(&n);
    return 0;
}
~~~

What is `n` finally?

**Solution:** `n=100` because the function writes to the object through a pointer pointing to `n`.

### Exercise 13. Changing the pointer variable itself

**Problem:** In `void redirect(int *p)`, does `p=&x` change the caller's pointer `p`?

**Solution:** No. `p` inside the function is **a copy**. If the function needs to modify the caller's pointer variable, you need a design like passing `int **` or returning the new pointer and assigning it in the caller.

### Exercise 14. `malloc` and uninitialized data

**Problem:** Having just succeeded in calling `int *p=malloc(sizeof *p)`, can you assume `*p` is definitely 0?

**Solution:** **No**. `malloc` allocates a memory region without initializing the `int` element to 0. You must write a valid value before reading; or use an allocation mechanism with appropriate initialization rules like `calloc` when zero-initialized bytes are actually required by contract.

### Exercise 15. Use-after-free

**Problem:**

~~~c
int *p = malloc(sizeof *p);
if (p != NULL) {
    *p = 7;
    free(p);
    /* What if we read *p here? */
}
~~~

**Solution:** Reading `*p` after `free` is **use-after-free**, leading to undefined behavior. Printing `p`'s address and seeing it "looks the same as before" does not bring the old region back to life.

### Exercise 16. Null pointer vs. uninitialized pointer

**Problem:** Are `int *p=NULL;` and `int *q;` inside a C function equivalent?

**Solution:** No. `p` is initialized to a **null pointer**. `q` is uninitialized and thus has no determinate pointer value to use. Never assume `q==NULL`.

### Exercise 17. Returning address of a local variable

**Problem:**

~~~c
int *bad(void) {
    int x = 7;
    return &x;
}
~~~

Why can't the result be used to read 7 after the function returns?

**Solution:** `x` has automatic storage duration and its lifetime ends when the function finishes. The returned pointer no longer points to a live `int` object. Dereferencing causes undefined behavior, even if physical memory happens to still contain the bits of 7.

### Exercise 18. `static` inside a function

**Problem:**

~~~c
int *counter(void) {
    static int n = 0;
    n += 1;
    return &n;
}
~~~

If `counter()` is called twice sequentially, is `n` recreated as 0 each time?

**Solution:** No. `n` has static storage duration; it is initialized once per language rules and retains state across calls. After two calls, `n=2`, assuming no other calls.

### Exercise 19. C++ reference

**Problem:**

~~~cpp
int a = 3;
int b = 8;
int& r = a;
r = b;
~~~

Does `r` "switch to pointing to b"?

**Solution:** No. `r=b` **assigns b's value to a**, so `a=8`. `r` remains an alias of `a`. This is a major difference from `int *p`, which can be assigned `p=&b` to change its target.

### Exercise 20. Python aliasing

**Problem:**

~~~python
a = [1]
b = a
a.append(2)
a = [9]
print(b)
~~~

**Solution:** Prints `[1,2]`. `append` mutates the old list that `b` also points to. The subsequent `a=[9]` rebinds name `a` to a new list without modifying `b`.

### Exercise 21. JavaScript `const`

**Problem:**

~~~javascript
const record = { score: 5 };
record.score = 9;
console.log(record.score);
~~~

Is there an error just because `record` is `const`?

**Solution:** No. Prints `9`. `const` prevents rebinding `record`, not modifying properties of the referenced object.

### Exercise 22. Garbage collection and cycles

**Problem:** Two objects only reference each other, with no path left from runtime roots. Are they guaranteed "impossible to reclaim"?

**Solution:** No. A **tracing** GC can recognize that neither is reachable and reclaim them. A system using pure reference counting can hit cycle issues and need additional mechanisms.

### Exercise 23. Linked lists and complexity

**Problem:** Why isn't getting the `i`-th element of a linked list automatically O(1) like C array access `a[i]`?

**Solution:** Nodes can be scattered; the address of the `i`-th node cannot be derived directly from `B+i×w`. You usually have to follow `next` pointers through `i` steps → O(i).

### Exercise 24. Does the buffer have enough data?

**Problem:** A buffer is `n=6` bytes long, header is 2 bytes, declared payload length is 5 bytes. Is there enough data?

**Solution:** No. Available payload bytes are `n−2=4`, less than 5. The parser must reject before reading 5 bytes, even if the buffer pointer is non-null.

### Exercise 25. Addresses across the network

**Problem:** Machine A sends an integer obtained by printing an object address in A to machine B. Can machine B cast that number to a pointer and read the same object?

**Solution:** There is no guarantee and you must never do this. Addresses belong to process A's context; B must receive **serialized data** and construct its own object, or use a memory-sharing mechanism with a clearly established contract.

### Exercise 26. Concurrency and atomicity

**Problem:** Two C threads both execute `counter++` on a non-atomic, unsynchronized `int` variable. Can you assert the final result is only 1 or 2?

**Solution:** No. In C, data accessed concurrently like that can create a **data race and undefined behavior**. For a safe shared counter, use appropriate atomics or synchronization; memory ordering also depends on other coordinated data.

### Exercise 27. Logical memory leaks in a GC language

**Problem:** A Java application keeps all query results in a global `Map` and never removes them. Can RAM grow despite GC?

**Solution:** Yes. Objects still reachable through the map are not considered garbage simply because the application no longer uses them. You need cache bounds, eviction, or a different storage design.

### Exercise 28. Cost of reading an element

**Problem:** An `int` array has `n` elements stored contiguously. Why is valid `a[i]` access counted as O(1) in the RAM model yet not guaranteed to have identical actual latency on every read?

**Solution:** The address calculation and read involve a fixed number of operations independent of `n`. However, caches, TLB, page faults, layout, and contention can cause absolute latency to vary.

## 32. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "An object's address is the object's value." | An address identifies a location/access path; the value is the represented contents. |
| "Every variable is a RAM slot on the stack." | Compilers/runtimes may use registers, heap, static, or other optimizations. |
| "On a 64-bit machine, every pointer type is always 8 bytes." | That is a common convention on certain ABIs, not a rule for every implementation. |
| "A pointer in C is just an integer you can freely add to." | Pointers have types, arithmetic bounds, lifetimes, alignments, and access rules. |
| "`p` and `*p` are the same." | `p` is the pointer value; `*p` accesses the object at `p`'s target. |
| "`p=&x` changes the contents of x." | It changes the pointer value `p`, without modifying `x`. |
| "`*p=x` changes pointer p's target." | It assigns to the object pointed to by `p`. |
| "Two differently named pointers definitely point to two different objects." | They can alias the same object. |
| "`p!=NULL` means `*p` is safe." | A pointer can be dangling, mistyped, misaligned, or out of bounds. |
| "`malloc` always fills the allocated region with 0." | `malloc` does not initialize allocated memory to 0. |
| "`free(p)` automatically sets all aliases to null." | `free` ends the region's lifetime; old aliases do not change automatically. |
| "Returning `&local` from a C function is safe if the number is still on the stack." | Local lifetime has ended; dereferencing is invalid. |
| "All heap data lives forever." | Allocated regions have lifetimes until freed or as managed by the runtime. |
| "A C++ reference is always implemented identically to a physical pointer." | The language specifies reference semantics, not a mandatory fixed layout. |
| "C++ references cannot dangle." | References can also dangle if the target's lifetime ends. |
| "Python's `id()` is a RAM address usable like a C pointer." | `id` is an object identifier; physical meaning is implementation-dependent. |
| "A Python list directly holds contiguous `int`s like a C array." | Lists typically hold object references, not a sequence of C `int`s. |
| "JavaScript `const` makes an object immutable." | It prevents rebinding, not property mutation. |
| "With GC, memory never leaks." | Caches/globals can keep unneeded objects reachable indefinitely. |
| "Saving a pointer in a DB stores a durable object ID." | Pointers have lifetimes and address spaces; logical IDs are a separate concept. |
| "Segfault is the only form of undefined behavior." | UB may not crash, may produce wrong results, or may vary by build. |
| "Pointers allow fast access, so linked-list i-th lookup is O(1)." | You must follow `next` node by node, typically O(i). |
| "Using a lock in one process synchronizes the DB across all servers." | Synchronization must apply at the actual shared data layer and scope. |

## 33. Checklist when writing code that works with memory

Before using a pointer, reference, or shared object, ask yourself:

1. **What kind of value is it?** Integer, object reference, pointer, C++ reference, slice, or handle?
2. **Are address and contents distinguished?** `p` differs from `*p`.
3. **Is the pointer validly initialized?**
4. **Is the target currently alive?** Could `free`, leaving scope, or a late callback occur?
5. **Does the target have the right type and alignment?**
6. **How large is the data region?** Does the pointer come with a valid length/capacity?
7. **Is the index within valid range?** Could `n−1`/`n` be off-by-one?
8. **Can offset/length/size calculations overflow?**
9. **Is there a one-past pointer?** Could it be accidentally dereferenced?
10. **Who owns the resource?** Who is responsible for freeing it, and when?
11. **Who only borrows?** Does the borrow's lifetime exceed the target's?
12. **Do other aliases access the object?**
13. **Are name rebinding and mutation being confused?**
14. **Does data need shallow or deep copying?** Are child objects shared?
15. **Are there concurrent updates?** Are atomics/locks or DB transactions needed?
16. **Must the resource be released promptly?** Is appropriate RAII/context management used?
17. **Is there a GC?** Do caches/listeners retain unneeded objects?
18. **Are we relying on specific addresses or stack/heap layout?**
19. **Are we transferring data across processes/machines?** Should we serialize with logical IDs instead of raw pointers?
20. **Is untrusted input validated before reading bytes?**
21. **Are memory safety and business logic correctness distinguished?**
22. **Have appropriate debuggers/sanitizers/static analyzers been considered?**
23. **Have edge cases been tested?** `n=0`, `n=1`, large `n`, allocation failure, truncated input.
24. **Are the guarantees of the current language understood?** C, C++, Rust, Python, and Java differ.
25. **Are clear contracts written for ownership, lifetime, inputs, and errors?**

## 34. Key terminology

| Term | Meaning |
| --- | --- |
| **Bit** | Binary unit of information |
| **Byte** | Storage unit of `CHAR_BIT` bits in C, typically 8 bits on common platforms |
| **Address** | Location used to identify a memory region in an addressing model |
| **Virtual address** | Address used by a process under memory translation/protection mechanisms |
| **Physical address** | Location at the physical/hardware memory layer |
| **Pointer** | Pointer value used to point to an object/function or hold a special state |
| **Pointee** | Object that a valid pointer points to |
| **Dereference** | Accessing a pointer's target via the appropriate operator/construct |
| **Address-of operator** | Operator taking an address, e.g. `&x` in C |
| **Pointer arithmetic** | Shifting a pointer by elements within permitted bounds |
| **One-past-the-end** | Pointer immediately after the last element, usable as a bound but not dereferenceable |
| **Null pointer** | Pointer value not pointing to any object/function |
| **Dangling pointer** | Pointer referencing an object whose lifetime has ended |
| **Alias / aliasing** | Multiple access paths able to refer to the same object |
| **Alignment** | Address alignment constraint matching a type |
| **Padding** | Padding bytes potentially inserted in a layout to meet constraints |
| **Object representation** | How an object is represented in bytes/bits |
| **Byte order** | Byte ordering of multi-byte data such as big-endian/little-endian |
| **Scope** | Code range where a name can be looked up |
| **Lifetime** | Period during which an object/resource validly exists |
| **Storage duration** | Classification of storage duration rules such as automatic/static/allocated in C |
| **Stack frame** | Storage/execution context of a function call under ABI/runtime models |
| **Heap** | Region/resource managed by a dynamic allocator |
| **malloc/free** | C APIs for dynamic memory allocation/deallocation |
| **Ownership** | Rules on who has the right/responsibility to manage a resource's lifecycle |
| **Borrowing** | Using a resource without owning it under a defined contract |
| **Reference** | Reference concept with semantics varying by language |
| **RAII** | Tying resource lifetime to the lifetime of a managing object |
| **Garbage collection** | Automatic object reclamation managed by runtime mechanisms |
| **Reachability** | Ability to reach an object from considered roots |
| **Reference counting** | Tracking owning reference counts to assist lifetime management |
| **Memory safety** | Validity of memory accesses with respect to bounds, lifetime, type, and permissions |
| **Undefined behavior** | Cases where the language standard places no behavioral guarantees |
| **Data race** | Unsynchronized conflicting memory access per the memory model |
| **MMU / TLB** | Hardware mechanisms supporting address translation and caching |
| **ASLR** | Address layout randomization mechanism to hinder certain exploits |
| **Serialization** | Converting logical data into a storable/transmittable and recoverable format |

## 35. Summary: addresses are useful only with validity rules

**Memory addresses** help us understand that data has a location and storage region. **Pointers** provide a way to refer to objects or functions by memory location/relationship; in C, we use `&` to take an address and `*` to access a valid target. **References** in C++, Python, Java, JavaScript, and Rust have differing semantics, so none of them should all be treated simply as numbers you can freely add and subtract.

Sharing data regions enables building **arrays, linked lists, trees, buffers, callbacks, and large-data systems**. Yet that same capability demands understanding **types, indices, alignment, aliasing, lifetime, and ownership**. A pointer holding a numerically right-looking address can still be dangling or misused.

In real systems, multiple layers of guarantees work together: length-paired APIs, input validation, RAII or GC/borrowing, synchronization across concurrent tasks, serialization formats across networks, and transactions when writing to DBs. Understanding these differences is a crucial step from manipulating variables to designing **correct, memory-safe, and resource-efficient software**.

The mindset to keep after this lesson is: **an address tells us where we want to access; a contract about type, bounds, lifetime, and access permissions decides whether we are allowed to access there.**
