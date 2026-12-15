# Receiving Results in Caller-Allocated Memory and Determining Deallocation Responsibility

When calling a native function using the Foreign Function & Memory API (FFM), a common way to exchange data is for **Java to allocate a memory region beforehand, pass its address and capacity to the native function, and then read the result directly from that memory region**. This approach is commonly referred to as a caller-allocated output buffer or output parameter.

The critical point is clearly identifying who owns the memory region. If Java allocates it via an `Arena`, Java manages its lifecycle and frees the memory when the arena closes. The native function merely writes data into the borrowed memory region per the call's contract; it must not free it on its own or retain the pointer after the call finishes. If the native function itself allocates the result, Java must invoke the exact deallocation function specified by the library.

This lesson uses the stable FFM API in the `java.lang.foreign` package, standardized in Java 22 under JEP 454. The examples use `Arena`, `MemorySegment`, `Linker`, `SymbolLookup`, and `FunctionDescriptor`; old incubator APIs are not used.

## 1. Two Contract Styles for Returning Results from Native Functions

Native functions can supply output data under two primary models:

| Model | How It Works | Deallocation Responsibility |
|---|---|---|
| Caller-allocated | Java creates a buffer or struct in an `Arena`, passing its address and usually its capacity to the native function. The native function writes the result into it. | Java closes the `Arena` once the memory is no longer needed. The native function must not `free` this memory. |
| Callee-allocated | The native function allocates memory itself, then returns a pointer or writes a pointer into an output parameter. | Java must call the exact release/destroy function provided by the library, matching the allocator that allocated it. Closing a Java `Arena` does not automatically free that native memory. |

Both models can appear together in the same API. For instance, a function may accept a Java-allocated buffer while also returning the number of bytes written; or a function may return a pointer to an object created by the library. Always read the native API contract to determine which case applies.

## 2. The Caller-Allocated Output Buffer Model

Suppose a C library provides the function:

```c
int32_t write_message(char *destination, int32_t capacity);
```

Function contract:

- `destination` points to a caller-allocated buffer.
- `capacity` is the maximum number of bytes the function is permitted to write, including the NUL byte terminating the C string.
- On success, the function writes a `\0`-terminated UTF-8 string into the buffer and returns the number of content bytes, excluding the NUL byte.
- When the buffer is too small or the pointer is invalid, the function returns a negative number and does not write out of bounds.
- The function only uses the pointer during the call's execution; it does not retain the pointer and does not free the buffer.

This contract matters more than the FFM syntax itself. FFM helps Java pass the address and manage memory lifetimes, but it cannot automatically stop a native function from writing past capacity or using a pointer after Java has closed the arena.

## 3. Example: Native Function Writing into a Java-Allocated Buffer

### C Part: Writing Data into the Buffer

File `message.c`:

```c
#include <stdint.h>
#include <string.h>

int32_t write_message(char *destination, int32_t capacity) {
    static const char message[] = "Hello from native code";
    const int32_t required = (int32_t) sizeof(message);

    if (destination == NULL || capacity < required) {
        return -1;
    }

    // sizeof(message) includes the trailing '\0' byte.
    memcpy(destination, message, sizeof(message));

    // Return the number of content bytes, excluding the '\0' byte.
    return (int32_t) (sizeof(message) - 1);
}
```

The function takes a pointer and capacity. `memcpy` only writes when capacity is large enough to hold the entire string plus terminator byte. The function calls neither `malloc` nor `free`, because the buffer belongs to the caller.

This example uses `int32_t` for capacity and the return value so they map directly to `ValueLayout.JAVA_INT`. For real APIs using `size_t`, `long`, `wchar_t`, or platform-dependent types, you must map the exact size, alignment, and ABI of the OS/compiler; do not assume every C type corresponds to the same Java type.

### Java Part: Allocating, Passing the Address, and Reading the Result

File `NativeBufferDemo.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class NativeBufferDemo {
    private static final int CAPACITY = 128;

    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        // Arena manages both the buffer and the lifetime of the loaded library.
        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup library = SymbolLookup.libraryLookup(
                Path.of("./libmessage.so").toAbsolutePath(), arena
            );

            MemorySegment symbol = library.find("write_message")
                .orElseThrow(() -> new IllegalStateException("Missing write_message"));

            MethodHandle writeMessage = linker.downcallHandle(
                symbol,
                FunctionDescriptor.of(
                    ValueLayout.JAVA_INT,  // int32_t return value
                    ValueLayout.ADDRESS,   // char *destination
                    ValueLayout.JAVA_INT   // int32_t capacity
                )
            );

            // Java allocates 128 bytes and retains ownership of the buffer.
            MemorySegment output = arena.allocate(CAPACITY);

            // Pass the buffer address and capacity to the native function.
            int written = (int) writeMessage.invokeExact(output, CAPACITY);

            if (written < 0 || written >= CAPACITY) {
                throw new IllegalStateException("Native function failed or returned an invalid length");
            }

            // Check the NUL terminator byte before reading the C string.
            if (output.get(ValueLayout.JAVA_BYTE, written) != 0) {
                throw new IllegalStateException("Native function did not terminate the string");
            }

            String message = output.getString(0);
            System.out.println("Bytes written: " + written);
            System.out.println("Message: " + message);
        }
        // Upon exiting try, Arena frees the buffer and closes the library lookup.
    }
}
```

In this example, `FunctionDescriptor` describes the C signature precisely: returns `int32_t`, takes `char *` and `int32_t`. The `MethodHandle` created by `downcallHandle` has an invocation type corresponding to `MemorySegment` and `int` on the Java side.

`arena.allocate(CAPACITY)` allocates native memory managed by the arena. Passing `output` into the `ADDRESS` slot lets FFM convert the segment into an address that the C function can write to. Java reads the data before closing the arena; once the `try` block exits, the segment is no longer valid.

On Linux, you can compile the sample library with:

```bash
cc -shared -fPIC -o libmessage.so message.c
javac NativeBufferDemo.java
java --enable-native-access=ALL-UNNAMED NativeBufferDemo
```

Library filenames and shared library build options differ by operating system. The Java example uses `libmessage.so` for Linux; when running on macOS or Windows, replace it with the corresponding library name. `--enable-native-access=ALL-UNNAMED` grants native access to code running on the classpath; for modular applications, grant permission to the exact module that needs to call native code.

Expected output:

```text
Bytes written: 22
Message: Hello from native code
```

The returned byte count excludes the trailing NUL byte. Java verifies that this value is within buffer bounds and checks the terminator before calling `getString(0)`. Java-side checks cannot stop native code from overflowing memory; the C function must still honor capacity as stated in the contract.

## 4. Who Owns and Who Frees the Buffer?

In the example above, ownership is divided as follows:

| Resource | Creator / Allocator | Party Permitted to Free | Valid Timing |
|---|---|---|---|
| `MemorySegment output` | Java via `Arena.allocate` | `Arena` frees when closed | Native function only writes while the buffer is alive. |
| Shared library | `SymbolLookup.libraryLookup` loads into process | Arena tied to library lookup manages library load lifetime | Do not close the arena / unload the library while function handles are still called or native code needs the library. |
| C string written in output | Native function writes into Java-allocated buffer | No separate `free` operation; buffer remains owned by arena | Java reads or copies data before the arena closes. |

Rules to remember:

1. If Java allocates it, Java manages its lifetime. The native function only borrows the address per the contract.
2. The native function must not call `free(destination)` on a buffer allocated by Java/Arena.
3. Java must not continue reading or passing the segment after the arena has closed.
4. If the result needs to be kept longer, copy it into Java memory such as a `String` or `byte[]` before closing the arena.
5. If the native function retains the pointer for asynchronous use after returning, the arena must remain alive throughout that entire period. Never close the arena while native code might still access the buffer.

`Arena.ofConfined()` is appropriate when a single thread allocates, calls the native function, and reads the result. If the memory must be accessed from multiple threads, consider `Arena.ofShared()` and also design synchronization, ownership, and arena closing timing. A shared arena does not by itself make concurrent access to the buffer safe.

## 5. When the Native Function Allocates the Result Itself

Some libraries do not accept a buffer from the caller. Instead, the native function calls `malloc` or its own allocator and returns a pointer. In that case, deallocation responsibility changes:

```c
#include <stdlib.h>
#include <string.h>

char *create_message(void) {
    const char message[] = "Created by native code";
    char *result = malloc(sizeof(message));
    if (result == NULL) {
        return NULL;
    }
    memcpy(result, message, sizeof(message));
    return result;
}

void destroy_message(char *result) {
    free(result);
}
```

Under this contract, `create_message` creates the memory region and transfers management responsibility to the caller per the library's convention. Java must call `destroy_message` exactly once for a valid result, after reading or copying the data. Prefer the `destroy` function provided by the library itself because allocators can differ across C runtimes, compilers, or native modules.

Do not assume that closing an `Arena` will call `free` on every pointer returned by a native function. An arena only manages memory regions it allocated or resources registered with its lifecycle mechanism. A pointer returned by `malloc` inside a C library must be freed using the corresponding allocator.

If the native API returns both a pointer and a size, Java must use that exact size when creating a view to read the data, while verifying the pointer is non-null and the size is valid. When the API provides a NUL-terminated C string, you must still ensure the string has a terminator within valid memory before reading. Do not read an arbitrary address assuming a terminator byte is always present.

The lifecycle sequence for a native-allocated result is typically:

1. Call the native function to obtain the pointer and size.
2. Check error status, null pointers, and size per the contract.
3. Read or copy the data while the memory region remains valid.
4. Call the corresponding release/destroy function exactly once, even if reading fails (typically placing the release operation in a `finally` block).
5. Only afterward close the arena or release library management resources if no longer needed.

If the API does not document how to free the memory, check the library contract before using it; do not guess the allocator from the pointer type.

## 6. Case Where Output Is a Struct or Array

Caller-allocated output is not just for strings. A native function can write a C struct or multiple elements into a buffer:

```c
#include <stdint.h>

struct Point {
    int32_t x;
    int32_t y;
};

int32_t read_point(struct Point *out_point) {
    if (out_point == NULL) {
        return -1;
    }
    out_point->x = 10;
    out_point->y = 20;
    return 0;
}
```

On the Java side, describe the struct using `MemoryLayout.structLayout(...)` with the exact field order, sizes, alignment, and padding per the native compiler's ABI. Then allocate a segment of the matching size, pass the address to the function, and read the fields using `VarHandle` or layout paths. Do not assume a C struct is always packed like contiguous Java fields; the compiler may insert padding to satisfy alignment.

When the output is an array, the caller usually passes an additional capacity or element count. The native function must check bounds before writing. Java must verify that the actual number of elements returned does not exceed the allocated element count before iterating over the segment.

## 7. Common Memory Management Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Buffer too small | Native code writes out of bounds, potentially corrupting the process. | Pass capacity and require the native function to check before writing. |
| Reading result after closing arena | Accessing an expired segment. | Read or copy the result before closing the arena. |
| Calling `free` on a Java-allocated buffer | Freeing with the wrong allocator, causing undefined behavior. | Let the arena manage its own segments. |
| Not calling destroy for native-allocated memory | Native memory leak. | Call the exact release function per library docs, typically in `finally`. |
| Calling destroy twice | Double-free and potential native heap corruption. | Track ownership clearly and release only once. |
| Native retaining pointer after call ends | Use-after-free if the arena has closed. | Do not let native code retain the pointer, or keep the arena alive until native code finishes. |
| Using wrong layout/ABI | Reading wrong data, misalignment, or crash. | Map C types, sizes, alignment, padding, and calling conventions accurately. |
| Assuming FFM polices all native accesses | Native code can still write to bad addresses or overflow buffers. | Treat native libraries as code with process memory access and verify contracts. |

## 8. Checklist Before Calling a Native Function

- Clarify whether the buffer is allocated by Java or by native code.
- Determine whether capacity is measured in bytes or elements, and whether it includes the NUL terminator byte.
- Check the function signature, return type, and layouts against the platform ABI.
- Only pass segments that are alive and have appropriate access permissions.
- Verify the return status and written byte/element count before reading.
- Copy data into Java memory if it needs to outlive the arena.
- If native code allocates, identify the exact destroy function and call it once.
- Ensure native code does not retain pointers beyond the buffer's lifetime.
- Grant native access to the exact module or classpath needing to call FFM restricted operations.

## 9. Conclusion

With a caller-allocated output buffer, Java uses `Arena` to create the memory region, passes `MemorySegment` to the downcall, and reads the result while the arena remains open. The native function only borrows the address, must respect capacity, and must not free the buffer. When the native function allocates memory itself, deallocation responsibility belongs to the native API contract; Java must call the exact release function from the same library rather than expecting `Arena` to reclaim that memory automatically.

Understanding ownership, capacity, ABI, and pointer lifetimes is essential for using FFM safely. FFM provides structured memory management tools, yet the native boundary still requires the developer to follow the called library's contract precisely.

## References

- [JEP 454 – Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Foreign Function and Memory API – Java SE 25](https://docs.oracle.com/en/java/javase/25/core/foreign-function-and-memory-api.html)
- [Arena – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/Arena.html)
- [MemorySegment – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Linker – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/Linker.html)
- [SymbolLookup – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/SymbolLookup.html)
