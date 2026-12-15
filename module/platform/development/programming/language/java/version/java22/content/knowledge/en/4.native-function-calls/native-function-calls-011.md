# Capturing Call State Such as `errno` and Interpreting Library Error Reporting Conventions

When calling a native function from Java, the return value alone is often insufficient to explain why an operation failed. A C function might return `NULL`, `-1`, `EOF`, or `NaN`, and then record an error code in thread-local state such as `errno`. Win32 APIs may use `GetLastError`, Winsock uses `WSAGetLastError`, and another library might return an error code directly or maintain its own error queue.

The Foreign Function & Memory API (FFM API) provides `Linker.Option.captureCallState(...)` to capture parts of native state immediately after a downcall. This feature has existed since Java 22, when the FFM API was standardized under JEP 454. The API resides in `java.lang.foreign` within the `java.base` module; Java 22 code using this API does not require `--enable-preview` or the old incubator module. Java SE 27 documentation continues to include the FFM API and `captureCallState`.

After this lesson, you will be able to:

- Identify which error reporting convention a native library uses.
- Configure a downcall to capture `errno` or platform-supported error state.
- Read the error field from the capture-state segment using `StructLayout` and `VarHandle`.
- Interpret error codes at the right time and according to the native function's contract.
- Avoid common mistakes such as reading `errno` after another call or treating every non-zero `errno` value as an error.

## 1. Return Value and Error State Are Two Separate Things

The FFM API does not automatically convert native error codes into Java exceptions. A downcall returns a value according to the C signature described in `FunctionDescriptor`. The application must inspect the result and apply the error convention specified by the function's documentation.

Common convention styles:

| Convention | Example | How to Interpret |
|---|---|---|
| Sentinel value paired with `errno` | `fopen` returns `NULL` when opening a file fails and sets `errno` | Check the return value first; if it failed, read the captured `errno`. |
| Error code directly in the return value | Some APIs return `0` on success and a non-zero error code on failure | Interpret the return code per the documentation; do not automatically read `errno`. |
| Sentinel value paired with OS-specific state | Some Win32 functions report errors via `GetLastError`; Winsock uses `WSAGetLastError` | Check the sentinel first, then read the corresponding state field. |
| Dedicated error queue or error object | Some libraries maintain an error queue or error object | Call the library's dedicated error query API in the exact order instructed by the docs. |
| Output parameter | The function returns a status and writes details into an output pointer | Read status first, then read the output parameter if the contract allows. |

Not every native function uses `errno`. For example, many POSIX functions in the pthread family return an error code directly instead of setting `errno`. If you inspect `errno` after those functions, the program may read a stale value and mistakenly conclude the call failed.

## 2. What Is `errno` and Why Must It Be Captured Immediately After the Downcall?

`errno` is a C standard library macro representing error state tied to the current thread. A native function may set this value when an error occurs. Numeric codes are typically defined by constants such as `ENOENT`, `EACCES`, `EINVAL`, `ENOMEM`, or `ERANGE` in platform headers.

The numeric values of error constants can differ across operating systems and C runtimes. For example, `ENOENT` often has the value `2` on many Unix-like environments, but you should not write business logic based on the number `2`. Use constants generated from headers matching the platform or information provided by the library.

`errno` is not an independent return result. By C convention, you must first check whether the function signaled failure via a sentinel. When a function succeeds, `errno` may still retain the error code from an earlier call; not every function resets it to `0` on success. Therefore, do not write logic like `if (errno != 0) { ... }` unless the function's documentation explicitly specifies that usage.

Even when you know the function failed, read the error state right after the native call. Another downcall or a runtime operation can overwrite thread-local state. `Linker.Option.captureCallState("errno")` instructs the linker to copy `errno` immediately after the native function finishes into an application-supplied `MemorySegment`. Java can read this copy afterward without depending on the thread's current `errno` value.

## 3. Using `captureCallState("errno")` in Java 22

The three required components are:

1. `Linker.Option.captureCallState("errno")` requests capturing the state field named `errno` when creating the downcall handle.
2. `Linker.Option.captureStateLayout()` returns the `StructLayout` describing the capture-state segment. The layout is platform-dependent and contains named fields for capturable state.
3. A `VarHandle` derived from the layout to read the `errno` field after calling the native function.

When a downcall handle is linked with this option, the call signature gains an extra `MemorySegment` parameter to receive the state. If the symbol was already bound into the handle when created via `downcallHandle(symbol, descriptor, options...)`, the capture-state parameter precedes the native function's parameters. The segment must have size and alignment compatible with `captureStateLayout()`; `Arena.allocate(layout)` satisfies that requirement.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.invoke.VarHandle;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

Linker.Option captureErrno = Linker.Option.captureCallState("errno");
StructLayout stateLayout = Linker.Option.captureStateLayout();
VarHandle errnoHandle = stateLayout.varHandle(groupElement("errno"));

try (Arena arena = Arena.ofConfined()) {
    MemorySegment state = arena.allocate(stateLayout);

    // Pass state into a downcall handle linked with captureErrno.
    // After the call, read errno from the copy in state.
    int errno = (int) errnoHandle.get(state, 0L);
}
```

`0L` is the base offset of the `VarHandle` created from the memory layout. Do not calculate the offset of the `errno` field yourself by assuming it always sits at the first byte; the layout may contain other fields or padding depending on the platform.

If a state name is not supported on the current operating system, `captureCallState(...)` throws `IllegalArgumentException`. You can list the capture-state field names advertised by the linker:

```java
var supportedNames = Linker.Option.captureStateLayout()
        .memberLayouts()
        .stream()
        .map(MemoryLayout::name)
        .flatMap(java.util.Optional::stream)
        .toList();

System.out.println(supportedNames);
```

On Windows, the layout may include the fields `GetLastError`, `WSAGetLastError`, and `errno`. Do not assume every operating system supports the same set of fields or the same error reporting convention.

## 4. Practical Example: Opening a File with `fopen`

The C function `fopen(const char *filename, const char *mode)` returns a `FILE*` pointer when opening a file succeeds. If it fails, it returns a null pointer and sets `errno`. The `strerror(int)` function converts an `errno` code into a human-readable description string.

The example below calls `fopen`, captures `errno` directly during the downcall, and reads the error code only when the returned pointer is null. If opening succeeds, the program closes the file with `fclose`.

```java
import java.lang.foreign.*;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.VarHandle;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;
import static java.lang.foreign.ValueLayout.*;

public class NativeOpenCheck {
    private static final Linker LINKER = Linker.nativeLinker();
    private static final SymbolLookup C_LIBRARY = LINKER.defaultLookup();

    private static final Linker.Option CAPTURE_ERRNO =
            Linker.Option.captureCallState("errno");
    private static final StructLayout STATE_LAYOUT =
            Linker.Option.captureStateLayout();
    private static final VarHandle ERRNO =
            STATE_LAYOUT.varHandle(groupElement("errno"));

    // FILE *fopen(const char *filename, const char *mode)
    private static final MethodHandle FOPEN = LINKER.downcallHandle(
            C_LIBRARY.find("fopen").orElseThrow(),
            FunctionDescriptor.of(ADDRESS, ADDRESS, ADDRESS),
            CAPTURE_ERRNO);

    // char *strerror(int errnum)
    private static final MethodHandle STRERROR = LINKER.downcallHandle(
            C_LIBRARY.find("strerror").orElseThrow(),
            FunctionDescriptor.of(ADDRESS, JAVA_INT));

    // int fclose(FILE *stream)
    private static final MethodHandle FCLOSE = LINKER.downcallHandle(
            C_LIBRARY.find("fclose").orElseThrow(),
            FunctionDescriptor.of(JAVA_INT, ADDRESS),
            CAPTURE_ERRNO);

    private static void printErrno(MemorySegment state, String function)
            throws Throwable {
        int code = (int) ERRNO.get(state, 0L);
        MemorySegment messagePointer = (MemorySegment) STRERROR.invokeExact(code);
        String message = messagePointer
                .reinterpret(Long.MAX_VALUE)
                .getString(0);

        System.err.printf("%s failed: errno=%d (%s)%n", function, code, message);
    }

    static void inspectFile(String fileName) throws Throwable {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment state = arena.allocate(STATE_LAYOUT);
            MemorySegment path = arena.allocateFrom(fileName);
            MemorySegment mode = arena.allocateFrom("r");

            // JDK 27+: captureCallState initializes the captured state before
            // the downcall as well as saving it afterwards. On JDK 22 this
            // initializes only the Java-side buffer; the post-call capture
            // still works as shown in the Java 22 API.
            ERRNO.set(state, 0L, 0);
            MemorySegment file = (MemorySegment) FOPEN.invokeExact(state, path, mode);

            if (file.address() == 0L) {
                printErrno(state, "fopen");
                return;
            }

            ERRNO.set(state, 0L, 0);
            int closeResult = (int) FCLOSE.invokeExact(state, file);
            if (closeResult == -1) { // EOF in the C standard library
                printErrno(state, "fclose");
            }
        }
    }

    public static void main(String[] args) throws Throwable {
        String fileName = args.length == 0
                ? "file-that-does-not-exist.txt"
                : args[0];
        inspectFile(fileName);
    }
}
```

When the file does not exist on a POSIX-like system, the output typically looks like:

```text
fopen failed: errno=2 (No such file or directory)
```

The number `2` and the message above are only common examples; actual codes and wording depend on the C runtime, operating system, and locale. `fopen` returning null is what signals failure. `errno` supplies the details for that failure.

In the example, `strerror` returns a pointer to a NUL-terminated C string. The returned native pointer initially has segment size 0 because FFM cannot automatically know how long the memory region behind that address is. `reinterpret(Long.MAX_VALUE)` is a restricted operation that assigns a read bound to the pointer; only use this style of read when the native contract guarantees the pointer is valid and the string is NUL-terminated. For production APIs returning memory of a known size, prefer using that exact size or writing a native wrapper that copies data into a bounded buffer. Read the `strerror` string immediately after the call because the library may reuse the buffer holding the message on subsequent calls.

## 5. Reading the Right Error Reporting Convention for Each Platform

`captureCallState` accepts state names supported by the linker on the current platform. For Windows APIs, the field to capture may differ from `errno`:

| API Group | Commonly Used State | Failure Indicator to Check |
|---|---|---|
| C standard library | `errno` | Per each function's contract, such as `fopen` returning null. |
| Win32 | `GetLastError` | Per the function's contract, typically `FALSE`, `NULL`, or another sentinel value. |
| Winsock | `WSAGetLastError` | Per the socket API contract, typically `SOCKET_ERROR` or a documented failure value. |
| Library with its own error queue | Library's error query API | Per the library's convention; do not substitute `errno` if the library does not set it. |

For instance, when the linker advertises the `GetLastError` field, you can link a handle with:

```java
Linker.Option captureWindowsError =
        Linker.Option.captureCallState("GetLastError");
```

Then obtain the `VarHandle` from `Linker.Option.captureStateLayout()` using the corresponding field name and read it after a Win32 function reports failure. For Winsock, use `WSAGetLastError` if that is the state specified by the function. Do not invoke an error-querying API after the downcall and only then read the state, because the query call itself or another native call could overwrite the information you want to preserve.

If an API returns an error code directly, keep that code. For example, many pthread functions return `0` on success and a non-zero error code on failure; the documentation requires interpreting the return value, not reading `errno`. For libraries with an error queue, you must query the queue at the right time and on the right thread per the library's contract.

## 6. Differences Between Java 22 and Current JDKs

The FFM API was standardized in Java 22 under JEP 454. Both `Linker.Option.captureCallState(String...)` and `captureStateLayout()` have been available since Java 22. The examples use `java.lang.foreign`, `Arena`, `MemorySegment`, `FunctionDescriptor`, and `Linker`; they do not use the old preview APIs in `jdk.incubator.foreign`.

There is one documentation change to keep in mind when running code on newer JDKs:

| Version | Documented Behavior for `captureCallState` |
|---|---|
| Java 22 through Java 26 | Captures state immediately after the downcall and writes it into the capture-state segment. |
| JDK 27 | Initializes the selected state parts from the capture-state segment before the downcall, then captures the state again immediately after the downcall. |

Therefore, in JDK 27, if a function requires a specific initial state, initialize the corresponding field in the segment before the call. For example, set `errno` to `0` via `ERRNO.set(state, 0L, 0)` before the downcall. In Java 22, this operation merely sets the initial value of the Java buffer; capturing `errno` after the call still works as normal. Do not rely on uninitialized buffer values when migrating programs to newer JDKs.

## 7. Practical Rules to Avoid Misreading Errors

- **Read the function's contract before linking.** Identify the return type, sentinel, auxiliary state, and the conditions under which error state is meaningful.
- **Check the result before reading state.** Only read `errno` after the function has reported failure per its contract.
- **Capture state in the downcall itself.** Attach `captureCallState` when creating the handle so the value is preserved before another call can overwrite it.
- **Use the linker-provided layout.** Do not manually define the struct, offsets, size, or alignment of the capture-state segment.
- **Check supported fields.** Names like `errno`, `GetLastError`, and `WSAGetLastError` are platform-dependent; an unsupported name throws `IllegalArgumentException`.
- **Do not combine `captureCallState` with `Linker.Option.critical(...)`.** These two linker options cannot be combined on the same downcall handle.
- **Preserve the original error code in Java exceptions or logs.** Record the function name, numeric code, and operation context; the text message is only supplementary explanation.
- **Do not parse error strings to drive logic.** Strings from `strerror` or OS APIs can vary by locale and version. Use numeric error codes or corresponding constants for handling.
- **Bound native memory regions.** Pointers returned by libraries require clear size and lifetime rules. Operations like `MemorySegment.reinterpret` are restricted and must follow the native contract.

To call restricted methods of the FFM API, enable native access for the module containing the calling code. For applications on the classpath:

```bash
javac NativeOpenCheck.java
java --enable-native-access=ALL-UNNAMED NativeOpenCheck
```

For applications using named modules, replace `ALL-UNNAMED` with the module name, such as `--enable-native-access=com.example.nativebridge`. This option grants permission to call the JVM's restricted native APIs; it does not grant file permissions or OS privileges to the C library. In particular, `Linker.downcallHandle(...)` and `MemorySegment.reinterpret(...)` are restricted operations because the linker cannot fully verify function signatures or the real size of a native pointer.

## 8. Conclusion

`Linker.Option.captureCallState(...)` is the standard FFM API mechanism for preserving native state such as `errno` immediately after a downcall. However, reading that state is only valid when the function actually uses that state and the return value has already indicated an error. For APIs that return error codes directly, Windows-specific states, or library error queues, follow the corresponding contract.

When implementing, use `captureStateLayout()` to allocate a segment with the right size and alignment, read fields with `VarHandle`, check which states are supported on the OS, and preserve the original error code for diagnostics. The FFM API has been official since Java 22 and continues to be maintained in JDK 27; there is no need to fall back to old incubator or preview FFM versions.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Oracle Java SE 22: Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/22/core/foreign-function-and-memory-api.html)
- [Oracle Java SE 22: Checking for Native Errors Using errno](https://docs.oracle.com/en/java/javase/22/core/checking-native-errors-using-errno.html)
- [Java SE 22 API: `Linker.Option`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.Option.html)
- [Java SE 22 API: `MemoryLayout`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [Java SE 22 API: `SegmentAllocator`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/SegmentAllocator.html)
- [Java SE 27 API: `Linker.Option`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.Option.html)
- [Oracle Java SE 27: Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [Oracle Java SE 27: Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html)
