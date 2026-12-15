# Pointers, Unbounded Memory Regions, and Responsibilities When Using reinterpret

## 1. Why Is a Pointer Represented by a Zero-Length Segment?

The Foreign Function and Memory API (FFM API) represents native addresses using `MemorySegment`. A normal segment holds an address, a memory region size, and a scope determining how long access is permitted. However, when a native function returns a pointer, Java usually receives only the starting address; the size of the memory region and how long it remains valid depend on the native library's contract.

For example, a C function returning `char*` might return:

- A pointer to a single character.
- A pointer to a character array whose length is returned via another parameter.
- A pointer to a `\0`-terminated string.
- A pointer to memory managed by the library that stays valid only until the next call.

Looking solely at the address cannot tell which case applies. Therefore, the FFM API uses a **zero-length memory segment** (a segment with size 0) to represent a pointer whose memory region size has not yet been determined. This segment holds the address but does not allow direct reads or writes.

This is an intentional safety boundary: without knowing the memory size, the JVM cannot check whether an access lies within valid bounds. The developer must explicitly supply size and lifetime information before dereferencing the pointer.

## 2. When Does the FFM API Create a Zero-Length Segment?

Zero-length segments are used in the following common scenarios:

1. A foreign function returns a pointer.
2. A pointer is passed from native code into Java via an upcall stub.
3. Java reads an address from another segment using `get(ValueLayout.ADDRESS, offset)`.

For example, reading a pointer field in a native structure:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

static MemorySegment readPointer(MemorySegment nativeStruct, long pointerOffset) {
    return nativeStruct.get(ValueLayout.ADDRESS, pointerOffset);
}
```

`get(ValueLayout.ADDRESS, pointerOffset)` returns a native segment representing the address stored at that offset. When no target layout is attached, the returned segment has `byteSize() == 0` and belongs to the global scope. You can pass this segment as a pointer to another foreign function, but you cannot read data through it.

```java
MemorySegment pointer = readPointer(nativeStruct, pointerOffset);

System.out.println(pointer.byteSize()); // 0

if (pointer.address() == 0L) {
    // This is a NULL pointer; handle according to the native API's contract.
    return;
}

// Do not read directly from pointer here: the segment has size 0.
```

`MemorySegment.NULL` is a zero-length segment representing the null address. You can check the address with `pointer.address() == 0L`; avoid object identity comparison using `==` against `MemorySegment.NULL`.

## 3. Size and Lifetime Are Two Independent Pieces of Information

A segment has two important bounds:

- **Spatial bounds:** the starting address and number of accessible bytes.
- **Temporal bounds:** the scope determining whether the segment is still valid or has expired.

A zero-length segment has no useful spatial bounds for dereferencing. At the same time, pointers returned from native functions or read from a segment are typically attached to the global scope. The global scope prevents the wrapper itself from expiring over time, **but it does not guarantee that the underlying native memory is still allocated**.

For example: a native library returns a pointer to an internal buffer and promises the buffer is valid only until the next API call. Java can hold the zero-length segment longer than that window, yet the address has already become a *dangling pointer*. The segment's scope cannot automatically detect that the library has freed or reused the memory.

Before using a pointer, determine from the native contract:

- The memory size in bytes or number of elements.
- How the size is determined: a separate parameter, a length field, a fixed layout, a bounded sentinel, or another rule.
- Who owns the memory and who is responsible for freeing it.
- Until when the memory remains valid, and whether it can be overwritten or freed when calling another function.
- Synchronization rules if multiple threads access it concurrently.

If the native API does not provide enough information to determine size and validity duration, keep the pointer opaque and only pass it to native functions with matching contracts. Do not guess a size from the address.

## 4. `reinterpret(long)`: Reassigning the Size Bound

`MemorySegment.reinterpret(long newSize)` creates a new segment with the same address and scope as the original segment, but with size `newSize`:

```java
MemorySegment zeroLength = nativeStruct.get(ValueLayout.ADDRESS, pointerOffset);

// Valid only if the native contract confirms the memory at this address
// has at least 16 bytes and remains alive throughout usage.
MemorySegment bytes = zeroLength.reinterpret(16);

int firstValue = bytes.get(ValueLayout.JAVA_INT, 0);
```

`reinterpret` does not allocate new memory, does not copy data, does not change the address, and does not free memory. It merely creates a new *view* over the same memory region with a size bound supplied by the developer.

Because zero-length segments usually have global scope, `reinterpret(16)` also retains global scope. The new segment can be accessed from multiple threads and does not automatically expire when the native library frees the buffer. Thus, `reinterpret(long)` changes only the spatial bound; it does not address ownership or the lifetime of native resources.

If `newSize` is negative, the method throws `IllegalArgumentException`. If the segment is not a native segment, it throws `UnsupportedOperationException`. Even when `newSize` is non-negative and the call succeeds, Java still does not verify whether the actual memory has that many bytes.

## 5. Determining Size Before Calling reinterpret

Size information often comes from another parameter or data field supplied by the native API. For instance, a function returns a pointer to an integer array along with its element count:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

static void readNativeIntArray(
        MemorySegment pointer,
        long elementCount) {

    if (pointer.address() == 0L) {
        if (elementCount == 0) {
            return; // This rule must match the native contract.
        }
        throw new IllegalStateException("Native API returned NULL");
    }

    if (elementCount < 0) {
        throw new IllegalArgumentException("Negative element count");
    }

    long byteSize = Math.multiplyExact(
            elementCount,
            ValueLayout.JAVA_INT.byteSize());

    // The native owner must guarantee the buffer remains valid within this block.
    try (Arena accessArena = Arena.ofConfined()) {
        MemorySegment values = pointer.reinterpret(byteSize, accessArena, null);

        for (long i = 0; i < elementCount; i++) {
            int value = values.getAtIndex(ValueLayout.JAVA_INT, i);
            System.out.println(value);
        }
    }
}
```

`Math.multiplyExact` helps detect integer overflow when converting element count to byte count. Checking that `elementCount` is non-negative also prevents invalid length data from entering the calculation. These checks only guard Java-side arithmetic; they still do not prove the pointer actually points to a sufficiently large memory region. That must be guaranteed by the native API.

In this example, `reinterpret(byteSize, accessArena, null)` binds the new segment to the scope of `accessArena`. When the arena closes, Java no longer permits accessing the new segment. `null` means no cleanup action is registered. This arena only bounds how long Java is allowed to access it; it **does not automatically free** a buffer owned by the native library.

## 6. `reinterpret(long, Arena, Consumer)`: Attaching Size, Scope, and Cleanup

When Java receives a native memory region allocated by a native allocator and the application is responsible for freeing it, you can attach the memory's lifetime to an arena:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.util.function.Consumer;

static MemorySegment manageNativeAllocation(
        MemorySegment rawPointer,
        long byteSize,
        Arena owner,
        Consumer<MemorySegment> nativeFree) {

    if (rawPointer.address() == 0L) {
        throw new OutOfMemoryError("Native allocator returned NULL");
    }
    if (byteSize < 0) {
        throw new IllegalArgumentException("Invalid size");
    }

    return rawPointer.reinterpret(byteSize, owner, nativeFree);
}
```

Here `nativeFree` is a cleanup action calling the exact deallocation function provided by the library, such as `free` paired with `malloc`. When `owner.close()` is called, the segment's scope is invalidated and the cleanup action runs to return the memory to the native allocator.

This overload performs three things:

1. Preserves the pointer address.
2. Assigns the `byteSize` bound provided by the program.
3. Attaches the segment to `owner`'s scope and registers a cleanup action to run when that scope closes.

The cleanup action receives a new `MemorySegment` representing the same address and size, but belonging to the global scope and accessible from any thread. Thus, cleanup can pass that segment to a `free` foreign function. Do not let the cleanup action leak this segment to other code, as the memory may already be freed right after cleanup completes.

Use cleanup only to free resources that Java genuinely owns. If the native library retains ownership and frees the buffer itself, do not also register `free`; otherwise, a *double free* bug may occur. If cleanup throws an exception, closing the arena may also fail with a runtime exception.

## 7. Overload Changing Scope Without Passing Size

The FFM API also provides `reinterpret(Arena arena, Consumer<MemorySegment> cleanup)`. This overload preserves the address, binds the segment to the provided arena's scope, and registers a cleanup action. It takes no `newSize` argument; for a zero-length pointer, the API returns a segment with unbounded size.

Unbounded size does not mean Java discovered the true allocation size. It merely means the spatial bound check has been removed. Use this form only if the native contract guarantees access requires no finite size bound and the developer can prove every access is valid. For arrays or structures of known size, prefer the overloads with `newSize` to maintain explicit spatial bounds.

## 8. When Size Is Statically Known: `AddressLayout.withTargetLayout`

If the target memory size is already known when defining the layout, you can attach a target layout to an `AddressLayout`. When reading the pointer, the FFM API creates a segment with size equal to `targetLayout.byteSize()` instead of a zero-length segment:

```java
import java.lang.foreign.AddressLayout;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

AddressLayout fourIntsPointer = ValueLayout.ADDRESS.withTargetLayout(
        MemoryLayout.sequenceLayout(4, ValueLayout.JAVA_INT));

MemorySegment fourInts = nativeStruct.get(fourIntsPointer, pointerOffset);
int last = fourInts.getAtIndex(ValueLayout.JAVA_INT, 3);
```

This snippet describes a pointer to exactly four `int` elements. It is suitable when the target layout is fixed and reliable. `AddressLayout.withTargetLayout` is also a restricted method, so native access must still be enabled. If the size is known only at runtime, obtain the size from the native contract and use `reinterpret(newSize)` or an appropriate arena overload.

## 9. Why Is `reinterpret` a Restricted Method?

Normal `MemorySegment` access operations are checked by the JVM based on address, size, and scope. `reinterpret` lets developers change these bounds without the JVM being able to verify whether the physical memory is actually valid.

If the assigned size exceeds the allocation, reads or writes can touch unrelated memory, corrupt native data, crash the JVM, or create security vulnerabilities. If a scope outlives the allocation's lifetime, the program can access freed memory (*use-after-free*). Therefore, `reinterpret` is marked as a restricted method and can be used only when the calling module has native access enabled.

For applications running on the classpath (unnamed module), native access can be enabled with:

```bash
java --enable-native-access=ALL-UNNAMED -cp out com.example.Main
```

For applications using named modules, specify the module name:

```bash
java --enable-native-access=com.example.app -m com.example.app/com.example.Main
```

If a module calling a restricted method has not been granted native access, Java throws `IllegalCallerException`. This is not a preview flag; it is a permission allowing a module to use native/restricted APIs.

## 10. Checklist Before Dereferencing a Pointer

Before calling `reinterpret` or reading/writing through a segment representing a pointer, verify:

1. **The pointer is non-null:** check `pointer.address() != 0L` according to the native API's rules.
2. **The size comes from a reliable source:** take it from library documentation, a length parameter, a struct field, or a fixed layout. Do not guess from the address.
3. **Size calculation does not overflow:** validate element counts and use `Math.multiplyExact` when multiplying by element size.
4. **Alignment is valid:** the address must satisfy the alignment requirement of the layout used during access.
5. **Ownership is clear:** know who allocates and who must free. Call the exact matching allocator/deallocator pair.
6. **Lifetime is long enough:** the memory must remain valid for the entire time Java or native code uses it.
7. **Scope is appropriate:** use an arena to bound how long Java accesses it; understand that a scope does not keep an externally managed allocation alive on its own.
8. **Cleanup is safe:** if registering cleanup, do not double-free and do not leak the segment passed to the cleanup action.
9. **Native access is enabled:** the module calling `reinterpret` or `withTargetLayout` must be granted the appropriate permission.

If you cannot prove the size and lifetime of the memory region, do not dereference the pointer. Ask the native API to provide a length or a checked accessor function instead of expanding segment bounds by guesswork.

## 11. API Scope and References

The Foreign Function and Memory API became an official API in Java 22 via JEP 454. `MemorySegment.reinterpret` and `AddressLayout.withTargetLayout` continue to appear in current Java SE documentation, but are marked restricted because they can break memory safety guarantees if misused. This article uses only standardized API signatures and does not use legacy preview API names such as `MemoryAddress` or `ResourceScope`.

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — status and design of the official API since Java 22.
- [Java SE 22 API: MemorySegment](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html) — zero-length segments, `get(AddressLayout, long)`, and `reinterpret` overloads.
- [Java SE 26 API: MemorySegment](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemorySegment.html) — current contract, restricted methods warnings, and cleanup responsibilities.
- [Java SE 26 API: Linker](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Linker.html) — examples managing pointers returned from foreign functions and releasing native allocations via cleanup actions.
- [Oracle Java SE 26 Core Libraries Guide: Foreign Functions That Return Pointers](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf) — guide on pointers, memory region sizes, and native resource lifetimes.
