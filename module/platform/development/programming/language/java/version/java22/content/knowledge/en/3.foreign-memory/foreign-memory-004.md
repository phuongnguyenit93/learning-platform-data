# Allocating Memory with `Arena` and Deterministic Deallocation with `try-with-resources`

When working with the Foreign Function & Memory API (FFM API), Java can allocate native memory outside the heap. This memory is not reclaimed by the garbage collector in the same way as ordinary Java objects. A program must explicitly manage when the memory is released to avoid holding resources too long or accessing memory whose lifetime has ended.

Starting in Java 22, `Arena` is the official API in `java.lang.foreign` for allocating and managing the lifetime of native memory segments. Because `Arena` implements `AutoCloseable`, the common usage pattern is to create an arena inside a `try-with-resources` statement. When the block finishes, Java automatically invokes `close()`, invalidating the segments belonging to the arena and releasing the corresponding native memory.

The content below uses the standard API from Java 22 onward, which continues to be maintained in modern Java. Older incubator or preview APIs are not required to allocate and close memory under this model.

## 1. Why Is Native Memory Lifetime Management Needed?

Java objects are typically allocated on the heap and managed by the garbage collector. When an object is no longer referenced, the JVM can reclaim its memory at an appropriate time. This management approach works well for the majority of Java applications.

However, when calling native libraries or processing off-heap data, a program may need a memory region that a C/C++ library can access directly. This memory sits outside the Java heap and can consume significant system resources. The garbage collector cannot decide the release timing on its own according to a native library's requirements.

If native memory is allocated but not released promptly, the application can increase off-heap memory consumption even while the Java heap still has plenty of free space. If released too early, Java or native code might continue using an address that is no longer valid, causing memory access errors or abnormal JVM termination.

The FFM API solves lifetime management through `Arena`. Rather than managing individual addresses manually, the program groups segments sharing the same lifetime into an arena and closes the arena at an appropriate work boundary.

## 2. What Is `Arena`?

`Arena` is an interface in the `java.lang.foreign` package. It serves two main roles:

- As a `SegmentAllocator`, providing methods to allocate native `MemorySegment` instances.
- As an `AutoCloseable`, allowing the lifetime of allocated segments to be ended via `close()` or automatically via `try-with-resources`.

Each arena manages a **scope**. Every segment allocated from an arena is bound to that scope. While the arena remains open, segments can be accessed according to the arena's thread restrictions. When the arena closes successfully, the scope is no longer alive; all segments belonging to that scope are invalidated and their backing native memory is released.

```mermaid
flowchart TD
    Create[Create Arena] --> Allocate[Allocate MemorySegment]
    Allocate --> Use[Use segment]
    Use --> Close[arena.close]
    Close --> Invalidate[Invalidate all segments in Arena]
    Invalidate --> Release[Release native memory]
    Release --> End[End lifetime]
```

One arena can manage many allocations. Closing the arena terminates the lifetime of all segments belonging to it, without needing to call a separate release function for each segment.

## 3. Allocating Memory with `Arena`

### 3.1. Allocating by Byte Size and Alignment

The `allocate(long byteSize, long byteAlignment)` method allocates a native segment with a specific size and address alignment requirement:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(128, 8);
    System.out.println(segment.byteSize()); // 128
}
```

In this example:

- `128` is the number of bytes to allocate.
- `8` is the alignment in bytes; the memory address is aligned according to this requirement.
- The segment is attached to the scope of `arena`.
- Upon exiting the `try` block, the arena closes and the 128 bytes of native memory are released.

The size must be non-negative. The alignment must be greater than 0 and a power of 2. If you need to store a specific data type, obtain the size and alignment from a layout instead of hardcoding error-prone numbers.

### 3.2. Allocating by `ValueLayout`

`ValueLayout` describes primitive data types and provides the corresponding size and alignment. You can use that information to allocate a memory region suited for the data type:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    long byteSize = ValueLayout.JAVA_INT.byteSize();
    long alignment = ValueLayout.JAVA_INT.byteAlignment();

    MemorySegment number = arena.allocate(byteSize, alignment);
    number.set(ValueLayout.JAVA_INT, 0, 2026);

    int value = number.get(ValueLayout.JAVA_INT, 0);
    System.out.println(value); // 2026
}
```

For arrays, multiply the size of one element by the number of elements to allocate:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ArenaArrayExample {
    public static void main(String[] args) {
        long length = 4;

        try (Arena arena = Arena.ofConfined()) {
            long byteSize = length * ValueLayout.JAVA_INT.byteSize();
            MemorySegment numbers = arena.allocate(
                byteSize,
                ValueLayout.JAVA_INT.byteAlignment()
            );

            for (long i = 0; i < length; i++) {
                numbers.setAtIndex(ValueLayout.JAVA_INT, i, (int) (i + 1) * 10);
            }

            for (long i = 0; i < length; i++) {
                System.out.println(numbers.getAtIndex(ValueLayout.JAVA_INT, i));
            }
        }
    }
}
```

The output is `10`, `20`, `30`, `40`. `setAtIndex` and `getAtIndex` use indices to access elements based on the layout size. When the arena closes, the entire memory of the array is released at once.

### 3.3. Allocating and Initializing Data from Java

Because `Arena` is a `SegmentAllocator`, it also provides `allocateFrom` methods. For example, `allocateFrom(String)` converts a Java string into a UTF-8 encoded C string terminated by a `\0` byte:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment cString = arena.allocateFrom("Xin chào Java");
    System.out.println(cString.byteSize());
}
```

The string segment is allocated within the arena and is valid only during the arena's lifetime. If a native library requires a charset other than UTF-8, choose the overload accepting a `Charset` and use the exact encoding specified by the library's contract.

## 4. Deterministic Deallocation with `try-with-resources`

### 4.1. How It Works

`Arena` implements `AutoCloseable`, so it can be declared directly in the resource header of `try-with-resources`:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment buffer = arena.allocate(1024);
    // Read, write, or pass buffer to a native function here.
} // Java automatically calls arena.close() here.
```

When execution leaves the `try` block, Java automatically calls `close()`:

- When the block finishes normally, the arena is closed.
- When an exception or `return` occurs inside the block, the arena is still closed before execution leaves the `try` statement.
- If there are multiple resources in the same statement, they are closed in reverse order of declaration.

This ensures memory is released at a deterministic moment, right when the work using it completes, without waiting for the garbage collector to run.

### 4.2. What Happens When the Arena Closes?

When `close()` completes successfully:

1. The arena's scope transitions to the not-alive state.
2. Every `MemorySegment` allocated from that arena becomes inaccessible.
3. The native memory backing the segments is released.

If you continue to read or write an expired segment, the operation fails with `IllegalStateException`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ClosedArenaExample {
    public static void main(String[] args) {
        MemorySegment number;

        try (Arena arena = Arena.ofConfined()) {
            number = arena.allocate(ValueLayout.JAVA_INT);
            number.set(ValueLayout.JAVA_INT, 0, 42);
        }

        // Arena is closed; the segment is no longer valid.
        System.out.println(number.get(ValueLayout.JAVA_INT, 0));
        // Throws IllegalStateException.
    }
}
```

The example above demonstrates a lifetime error. In real applications, do not return a segment from a method if the arena managing that segment closes when the method returns. If the caller needs to keep using the memory, the caller must control the arena or receive an object that manages both the arena and the segment with the same lifetime.

### 4.3. Handling Exceptions When Closing Resources

`try-with-resources` still calls `close()` if the `try` block body throws an exception. If both the body and the close operation throw exceptions, the exception from the body is preserved as the primary exception; the exception thrown while closing is recorded as a suppressed exception and can be inspected via `getSuppressed()`.

Normally there is no need to write a `finally` block manually just to call `arena.close()`. Using `try-with-resources` clarifies ownership boundaries and makes closing the arena consistent across both normal execution and error paths.

## 5. Choosing the Right Arena Type

The FFM API provides four common ways to create an arena. They differ in lifetime, explicit closeability, and thread-access restrictions.

| Creation method | Lifetime | Explicit closing | Threads allowed to access segments |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Bounded, program-managed | Yes | Only the thread that created the arena |
| `Arena.ofShared()` | Bounded, program-managed | Yes | Multiple threads |
| `Arena.ofAuto()` | Managed by the garbage collector; release time is non-deterministic | No | Multiple threads |
| `Arena.global()` | Unbounded for the JVM lifetime | No | Multiple threads |

### 5.1. `Arena.ofConfined()` — Default Choice for Single-Thread Scope

A confined arena is tied to the thread that created it. Only the owner thread can allocate, access segments belonging to the arena, and close the arena. If another thread tries to access or close the arena, the operation fails with `WrongThreadException`.

This is usually the right choice for a method, task, or data-processing block running on one thread:

```java
void processData() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment temporaryBuffer = arena.allocate(4096);
        // Process data only within the scope of this work.
    }
}
```

A narrow scope makes it clear who owns the memory and when it is released.

### 5.2. `Arena.ofShared()` — When Multiple Threads Need Access

A shared arena has no owner thread. Multiple threads can access segments allocated from the arena, and any thread can close the arena.

```java
Arena arena = Arena.ofShared();
MemorySegment sharedBuffer = arena.allocate(4096);

// sharedBuffer can be handed off for other threads to use.
// Close the arena only after all threads have finished using the buffer.
arena.close();
```

A shared arena permits multi-threaded access, but it does not automatically synchronize memory contents. If multiple threads read and write the same data region concurrently, the application still needs locks, synchronization mechanisms, or rules partitioning write regions to avoid data races.

Before closing a shared arena, ensure operations using its segments have finished. If an arena segment is currently being accessed concurrently, closing may fail with `IllegalStateException`. Do not close an arena while native code or another thread might still use a pointer belonging to that arena.

### 5.3. `Arena.ofAuto()` and `Arena.global()` Are Not for Deterministic Deallocation

`Arena.ofAuto()` delegates deallocation to the garbage collector. Memory is reclaimed only after the arena and related segments become unreachable, at a non-deterministic time. This arena type cannot be explicitly closed; calling `close()` throws `UnsupportedOperationException`.

`Arena.global()` has an unbounded lifetime. Memory regions allocated from the global arena are never released during the JVM lifetime. Calling `close()` on the global arena also throws `UnsupportedOperationException`.

These two types have their own use cases, but they do not satisfy deterministic deallocation requirements. When you need to control when native memory is reclaimed, prefer confined or shared arenas and close them explicitly.

## 6. Lifetime Mistakes to Avoid

### Keeping a Segment After the Arena Has Closed

A segment does not independently own memory. A segment's lifetime depends on the arena's scope. Do not store a segment in a field or return it from a method if the corresponding arena will close before the recipient finishes using it.

### Closing an Arena Too Early While Native Code Still Holds a Pointer

A downcall can receive an address from a segment. If the native library stores that address for asynchronous use after the call returns, the arena must remain open until the library indicates it is done using it. Closing the arena while native code still holds the pointer can cause a use-after-free bug. Read the library's contract carefully regarding whether it only uses the pointer during the call or retains it for later use.

### Closing an Arena Twice

`Arena.close()` is not an idempotent operation. Calling `close()` on an already closed arena throws `IllegalStateException`. Therefore, when already using `try-with-resources`, do not call `arena.close()` again inside the `try` block.

### Confusing Multi-Thread Access Permission with Data Safety

`Arena.ofShared()` allows multiple threads to access a segment, but it does not make reads/writes atomic and does not prevent race conditions on its own. The application must manage data synchronization itself and close the arena only after no operations are using the memory region.

## 7. Best Practices for Managing Arenas

- Create the arena close to where native memory usage begins and close it immediately after the work finishes.
- Prefer `Arena.ofConfined()` for sequential processing on one thread; use `Arena.ofShared()` only when sharing segments is genuinely required.
- Use `try-with-resources` rather than manually calling `close()` across multiple `if`, `return`, or `catch` branches.
- Allocate using `MemoryLayout`, or size and alignment taken from a layout, to avoid data layout mismatches.
- Do not let segments or native pointers escape the lifetime of the arena owning the memory.
- For native libraries that retain pointers or callbacks, determine clearly when the library stops using them before closing the arena.
- Do not use `Arena.ofAuto()` or `Arena.global()` when business requirements demand releasing native memory at a deterministic time.
- Synchronize accesses when multiple threads share a segment; close a shared arena only after related operations have finished.

## 8. Key Takeaways

`Arena` groups native memory segments into a shared scope and manages their lifetime. When an arena closes successfully, every segment belonging to the arena is invalidated and the corresponding native memory is released. Because `Arena` implements `AutoCloseable`, `try-with-resources` is a clear and reliable way to release resources at the right time.

For work on a single thread, `Arena.ofConfined()` is usually the right choice. When multiple threads need to access memory, use `Arena.ofShared()` and ensure synchronization yourself. `Arena.ofAuto()` depends on garbage collector timing, while `Arena.global()` never releases memory during the JVM lifetime; thus neither replaces deterministic closing.

The most important rule is to keep the lifetime of every segment and native pointer within the span while the arena is alive. Close the arena after all Java code and native code have finished using the memory.

## References

- [Arena — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Arena.html)
- [Package `java.lang.foreign` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/package-summary.html)
- [AutoCloseable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html)
- [Core Libraries Developer's Guide: Memory Segments and Arenas — Java SE 26](https://docs.oracle.com/en/java/javase/26/core/memory-segments-and-arenas.html)
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
