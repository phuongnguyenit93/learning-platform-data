# String Encoding, Terminators, and Buffer Management When Interfacing with Native Code

When Java calls a native function via the Foreign Function & Memory API (FFM API), both sides must agree on how data is represented in memory. For strings, this is especially critical: Java uses `String` with Unicode text, whereas C functions typically take a `char *` pointing to a sequence of bytes and may expect a NUL terminator (`'\0'`). If the encoding, buffer size, or memory lifetime is wrong, native code may misread data, truncate strings, or access out-of-bounds memory.

The FFM API, standardized in JDK 22, provides `Arena`, `MemorySegment`, `MemoryLayout`, `Linker`, and `SymbolLookup` to manage memory regions and link native functions. This lesson focuses on converting strings, ensuring terminators, and organizing buffers safely when calling native functions. The examples use the API in `java.lang.foreign` standardized under JEP 454; old incubator or preview APIs are not used.

## 1. Differences Between Java Strings and C Strings

A Java `String` represents Unicode text. When converting text into byte data, the program must choose a charset, such as UTF-8. Meanwhile, a C `char *` parameter is merely an address to the first byte; the pointer type itself does not indicate the charset or string length.

Many C APIs follow the convention of strings terminated by a NUL byte with value `0`. The native function reads byte by byte until it encounters NUL. Thus, a C string typically looks like:

```text
byte 0   byte 1   byte 2   ...   byte n   byte n+1
  H        i        !       ...    ...       NUL (0)
```

Key distinctions:

| Concept | Meaning |
| --- | --- |
| Java `char` | A UTF-16 code unit, 16 bits wide. |
| C `char` | A byte unit, typically used to hold bytes of an encoded string. |
| UTF-8 | A charset encoding Unicode into a variable-length byte sequence. |
| NUL terminator | The `0` byte ending a C string; not a Java string terminator. |
| Buffer capacity | Total bytes a memory region can hold, usually including the NUL byte. |

Never assume that one Unicode character always occupies one byte or that one Java `char` corresponds to one C `char`. For example, Vietnamese characters with diacritics can take multiple bytes when encoded in UTF-8.

## 2. Choosing a Charset According to the Native API Contract

The charset must be determined from the native library's documentation. UTF-8 is a common choice for modern APIs, though not every C library uses UTF-8. Some legacy APIs may use a locale-dependent encoding or a platform-specific encoding.

In Java, express the charset explicitly:

```java
import java.nio.charset.StandardCharsets;

String text = "Xin chào từ Java";
```

If the native API requires UTF-8, use `StandardCharsets.UTF_8` when allocating the string and when reading the result. Avoid relying on the machine's default charset since the program may run on different operating systems or locale configurations.

A C string cannot fully represent a Java `String` containing embedded NUL characters (`'\0'`) under the NUL-terminated convention: the C side will treat the first NUL byte as the end of the string. If data may contain NUL or binary payloads, use a pointer-plus-length protocol instead of a C string.

## 3. Converting Java String to C String with `Arena.allocateFrom(...)`

The FFM API provides `Arena.allocateFrom(String, Charset)` to encode the string, allocate sufficient native memory, and append the charset's terminator character. The overload without a charset uses UTF-8; for UTF-8, the terminator is a single NUL byte. Passing the charset explicitly makes the data contract clearer.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.charset.StandardCharsets;

public class EncodeCString {
    public static void main(String[] args) {
        String message = "Xin chào từ Java";

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment cString = arena.allocateFrom(
                    message, StandardCharsets.UTF_8);

            System.out.println("Allocated bytes: " + cString.byteSize());
            System.out.println("Read back: " + cString.getString(
                    0, StandardCharsets.UTF_8));
        }
    }
}
```

`allocateFrom(...)` returns a `MemorySegment` containing the encoded bytes and trailing terminator. With UTF-8, the segment size is the number of encoded bytes plus one NUL byte. Because UTF-8 uses a variable number of bytes per character, you cannot accurately compute capacity as `message.length() + 1`. With other charsets, the terminator size depends on that charset; C APIs taking `char *` typically need an agreed-upon byte encoding such as UTF-8.

`Arena.ofConfined()` manages native memory and frees it when the arena is closed. `try`-with-resources ensures the arena is closed even when an exception occurs. In the example, the segment is only used inside the `try` block.

### Checking the Terminator Byte

If you need to verify that a buffer ends with NUL, you can read the last byte:

```java
long lastByteOffset = cString.byteSize() - 1;
byte terminator = cString.get(java.lang.foreign.ValueLayout.JAVA_BYTE,
        lastByteOffset);

if (terminator != 0) {
    throw new IllegalStateException("C string is not NUL-terminated");
}
```

For an empty string, `allocateFrom(...)` still allocates the NUL byte, so the segment is at least one byte in size.

## 4. Calling a Native Function Taking `const char *`

The simple example below uses the standard C function `puts` with signature:

```c
int puts(const char *message);
```

The function takes a pointer to a C string, prints it to standard output, appends a newline, and returns an `int`. With the FFM API, you can describe the function with `FunctionDescriptor`, find the symbol with `SymbolLookup`, and create a downcall handle with `Linker`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.charset.StandardCharsets;

public class CallNativeWithCString {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        SymbolLookup symbols = linker.defaultLookup();

        MethodHandle printMessage = linker.downcallHandle(
                symbols.find("puts").orElseThrow(),
                FunctionDescriptor.of(
                        ValueLayout.JAVA_INT,
                        ValueLayout.ADDRESS
                )
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment message = arena.allocateFrom(
                    "Hello from Java",
                    StandardCharsets.UTF_8
            );

            int result = (int) printMessage.invokeExact(message);
            if (result < 0) {
                throw new IllegalStateException("Native puts failed");
            }
        }
    }
}
```

`puts` is a standard C function that takes `const char *`, prints the string to standard output, and appends a newline. `ValueLayout.ADDRESS` describes the pointer parameter; in the downcall handle, this parameter is represented as a `MemorySegment`. `ValueLayout.JAVA_INT` describes the C `int` return type in the example.

Creating a downcall handle via `Linker.downcallHandle(...)` is a restricted operation; `SymbolLookup.libraryLookup(...)` in the next example is also restricted. For code running in the unnamed module, you can enable native access for the program with:

```bash
java --enable-native-access=ALL-UNNAMED -cp out CallNativeWithCString
```

`defaultLookup()` finds symbols in libraries loaded by default by the runtime. The `puts` function is typically provided by the C runtime; for functions belonging to a custom library, you must load the library with `SymbolLookup.libraryLookup(...)` and look up symbols in that lookup.

## 5. Loading a Native Library and Calling a Function in a Custom Library

Suppose the `message` library exports the following C function:

```c
int write_greeting(char *buffer, int capacity);
```

Contract of the example function:

- Writes UTF-8 content into `buffer`.
- Writes an extra NUL byte after the last content byte.
- `capacity` is the total available bytes, including space reserved for NUL.
- Returns the number of content bytes, excluding NUL; returns `-1` if the buffer is insufficient.

A C implementation meeting that contract:

```c
#include <string.h>

int write_greeting(char *buffer, int capacity) {
    static const char message[] = "Xin chao";
    int length = (int) sizeof(message) - 1;

    if (capacity < (int) sizeof(message)) {
        return -1;
    }

    memcpy(buffer, message, sizeof(message)); /* includes the NUL byte */
    return length;
}
```

Java code can load the library and create a downcall handle as follows:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class ReadNativeBuffer {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            Path libraryPath = Path.of(
                    System.getProperty("user.dir"),
                    System.mapLibraryName("message")
            );
            SymbolLookup library = SymbolLookup.libraryLookup(
                    libraryPath, arena);

            MethodHandle writeGreeting = linker.downcallHandle(
                    library.find("write_greeting").orElseThrow(),
                    FunctionDescriptor.of(
                            ValueLayout.JAVA_INT,
                            ValueLayout.ADDRESS,
                            ValueLayout.JAVA_INT
                    )
            );

            int capacity = 256;
            MemorySegment buffer = arena.allocate(capacity, 1);

            int written = (int) writeGreeting.invokeExact(buffer, capacity);
            if (written < 0 || written >= capacity) {
                throw new IllegalStateException(
                        "Native function failed or returned an invalid length");
            }

            byte terminator = buffer.get(ValueLayout.JAVA_BYTE, written);
            if (terminator != 0) {
                throw new IllegalStateException(
                        "Native function did not write the NUL terminator");
            }

            String message = buffer.getString(
                    0, StandardCharsets.UTF_8);
            System.out.println(message);
        }
    }
}
```

Library filenames are platform-dependent, so `System.mapLibraryName("message")` produces the appropriate name such as `message.dll`, `libmessage.so`, or `libmessage.dylib`. The path in the example assumes the library file is in the current working directory; a real project should pass an explicitly configured path.

Compile and run the Java class (after building the native library with the proper name and placing it in the working directory):

```bash
javac --release 22 -d out src/ReadNativeBuffer.java
java --enable-native-access=ALL-UNNAMED -cp out ReadNativeBuffer
```

In the example, the same arena manages both the loaded library and the native buffer. When the arena closes, resources tied to the arena are released per the API contract. Therefore, only use symbols and buffers while the arena remains alive.

`arena.allocate(capacity, 1)` allocates a 256-byte buffer with 1-byte alignment, suitable for a byte sequence. The buffer needs at least `written + 1` bytes to hold the content and NUL. Checking `written < capacity` and the terminator byte ensures `getString(...)` does not read past the buffer under the example function's contract.

## 6. Self-Allocating Buffers and Managing Sizes

When native code writes data into a Java-allocated buffer, Java must know or determine the required capacity. Three common API design patterns exist:

| Native API Style | Java-Side Management |
| --- | --- |
| Known maximum output size | Allocate a buffer large enough per the documented limit. |
| Function taking buffer and capacity | Pass capacity; check return codes and prevent native code from writing out of bounds. |
| Function supporting a size query first | Call once to obtain the size, allocate the buffer, then call again to write data. |

If the library follows a convention of returning the required byte count when the buffer is too small, read the documentation carefully to distinguish whether the count includes or excludes NUL. Never guess that convention. When calculating capacity for a C string, reserve an extra NUL byte if the API requires a NUL-terminated string.

Do not rely solely on the native return value while ignoring segment bounds. Every offset and length used to read the result must lie within `buffer.byteSize()`. If the native API does not enforce write bounds, Java cannot use `MemorySegment` to stop a C function from writing past the buffer through a raw pointer; you must fix the native contract or use a C wrapper that checks capacity.

## 7. Explicit-Length Strings and Binary Data

Not all native APIs use NUL-terminated strings. Some APIs accept a `const char *data, size_t length` pair. This approach is better suited when:

- Strings may contain embedded NUL bytes.
- The data may be binary rather than text.
- The sender already knows the exact byte count.
- The API wants to avoid having native code scan memory for a terminator.

For this style of API, you can encode the string into a byte array in Java and copy it into a native segment:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.charset.StandardCharsets;

String text = "Xin chào";
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment bytes = arena.allocate(encoded.length, 1);
    bytes.copyFrom(MemorySegment.ofArray(encoded));

    // Pass `bytes` and encoded.length to the native function taking pointer + length.
}
```

In this example, the buffer holds the exact UTF-8 bytes without adding NUL. The length passed to native code is `encoded.length` (the byte count), not `text.length()` (the number of UTF-16 code units). The length parameter's type must match the actual C signature; if C uses `size_t`, use `Linker`'s canonical `size_t` layout rather than assuming it is always `int` or `long` across all platforms.

When native code returns a pointer along with a length, handle it according to the pointer's ownership and lifetime contract. Never arbitrarily close or free memory owned by the native library; use the library's corresponding release function if documented.

## 8. Keeping Buffers Alive Long Enough

The lifetime of a `MemorySegment` must cover the entire time native code uses its address.

### Native Only Uses the Pointer During the Call

This is the simplest case. The buffer can be allocated inside an `Arena.ofConfined()` wrapping the downcall. Once the function returns, native code is no longer permitted to retain or use that pointer.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocateFrom("request", StandardCharsets.UTF_8);
    callNativeSynchronously(input);
}
```

### Native Retains the Pointer for Use After Returning

If the library stores the pointer for asynchronous processing or later callbacks, a local arena will close too early. You must choose an arena with a longer lifetime, such as `Arena.ofShared()` if the segment must be accessed from multiple threads, and only close the arena after the library has stopped using the pointer.

```java
Arena sharedArena = Arena.ofShared();
MemorySegment persistentInput = sharedArena.allocateFrom(
        "long-lived request", StandardCharsets.UTF_8);

registerNativeCallback(persistentInput);

// Only call after the native library confirms it no longer retains the pointer.
// sharedArena.close();
```

The snippet above illustrates the lifecycle; the application must have a synchronization mechanism to know when it is safe to call `close()`. Closing the arena while native code still holds the pointer can cause subsequent accesses to fail or corrupt memory depending on how the library uses the address.

`Arena.ofShared()` allows access from multiple threads but does not automatically synchronize the data. If multiple threads read/write the buffer concurrently, synchronization or clear ownership rules are still required.

## 9. Common Errors When Passing Strings and Buffers

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using a default charset mismatched with the library | Garbled diacritics or corrupted characters. | Agree on a charset and pass `StandardCharsets.UTF_8` when the API expects UTF-8. |
| Forgetting the NUL terminator | C function reads past the end of the buffer looking for NUL. | Use `Arena.allocateFrom(...)` or reserve an extra byte and write NUL yourself. |
| Computing capacity with `String.length()` | Buffer may lack bytes for UTF-8. | Compute from encoded bytes or use `allocateFrom(...)`. |
| Forgetting the NUL byte in capacity | Native code has no room to terminate the string. | Capacity must cover both content and terminator. |
| Unbounded native string reads | May read past segment bounds if NUL is missing. | Check the contract, segment bounds, and terminator before reading. |
| Closing the arena too early | Segment becomes invalid while native code still uses the pointer. | Keep the arena alive until native code finishes; synchronize before closing. |
| Passing a heap segment as a native address | Downcall cannot obtain a valid native address from a heap segment. | Allocate native segments via `Arena`. |
| Ignoring native error codes or returned lengths | May process incomplete or invalid buffers. | Check return codes, lengths, and terminator conventions. |

In particular, never call `getString(...)` on an untrusted native memory region unless you know it contains a NUL within the segment bounds. For data with explicit lengths, use the validated length to slice and decode the exact number of bytes.

## 10. When to Use C Strings vs. Pointer + Length?

| Need | C string (NUL-terminated) | Pointer + length |
| --- | --- | --- |
| Compatibility with traditional C APIs | Suitable when the contract requires `char *`. | Use only if the API supports it. |
| UTF-8 text with no embedded NUL | Suitable. | Suitable. |
| Data containing embedded NUL bytes | Not suitable. | Suitable. |
| Binary data | Not suitable. | Suitable. |
| Exact byte count already known | Still requires NUL if the API demands it. | Pass the byte count directly. |
| Risk of native code scanning past buffer end | Must ensure terminator exists within memory bounds. | Must ensure length does not exceed memory bounds. |

Follow the signature and contract of the native library. Java cannot decide on its own whether a `char *` parameter is a UTF-8 string or binary data; that must be defined between the two sides.

## 11. Safe Practice Workflow

When integrating a native function that handles strings, check step by step:

1. **Read the native signature**: determine whether the parameter is `const char *`, `char *`, pointer + length, or a wide string.
2. **Determine the charset**: UTF-8, locale encoding, or a library-specific encoding.
3. **Determine the termination rule**: NUL terminator or explicit length; if NUL, capacity must include room for the terminator byte.
4. **Create ABI-compliant layouts and descriptors**: pointers use `ValueLayout.ADDRESS`; numeric and length types must match the C ABI.
5. **Allocate via an arena**: pick `Arena.ofConfined()` for synchronous calls or a longer-lived arena for retained pointers.
6. **Validate the result**: verify return codes, byte length, terminator, and bounds before decoding.
7. **Close resources at the right time**: only close the arena after native code no longer uses segments or symbols tied to it.

## 12. Key Takeaways

- `String` is Unicode text; C's `char *` is an address to bytes. Both sides must agree on the charset.
- C strings are typically terminated by a `0` NUL byte; the terminator byte must be accounted for in buffer capacity.
- `Arena.allocateFrom(String, Charset)` creates a native segment containing the encoded string and NUL terminator.
- `MemorySegment.getString(offset, Charset)` reads a C string using the chosen charset; ensure NUL lies within segment bounds.
- When native code writes into a buffer, Java must pass the right capacity and check length, error codes, and the terminator before reading.
- Data with embedded NUL bytes or binary data should use pointer + length if supported by the native API.
- The arena must outlive all native uses of the pointer; closing an arena too early invalidates the segment.
- The FFM API has been standard since JDK 22 under JEP 454; examples require neither preview flags nor external bytecode/native wrapper libraries.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — standardizing the FFM API in JDK 22.
- [Arena — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html) — memory allocation and lifetime management, including `allocateFrom`.
- [MemorySegment — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html) — segment access and NUL-terminated string conversion.
- [Linker — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html) — creating downcall handles and describing native function signatures.
- [Package `java.lang.foreign` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/package-summary.html) — current FFM API.
