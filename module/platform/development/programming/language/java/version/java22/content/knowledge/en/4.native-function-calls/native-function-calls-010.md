# Variadic Functions and Selecting a Linker Matching the Native Signature

The Foreign Function & Memory API (FFM) lets Java call native functions via `Linker` and a downcall `MethodHandle`. For C functions with a variable number of arguments (*variadic functions*), such as `printf(const char *format, ...)`, Java must describe each argument of a specific call explicitly and mark where the variadic portion begins using `Linker.Option.firstVariadicArg(int)`.

JEP 454 made the FFM API a standard API starting in Java 22. The APIs presented in this lesson remain usable in modern Java. Note that `Linker` operates according to the running platform's ABI, and `FunctionDescriptor` must match the actual C signature; in particular, variadic arguments must be described using the types after C applies default argument promotions.

## 1. What Is a Variadic Function in C?

A variadic C function has a declaration ending with an ellipsis (`...`). Parameters before the ellipsis are fixed parameters; the trailing part lets the caller pass varying counts and types of additional arguments.

```c
int printf(const char *format, ...);
```

In this declaration:

- `format` is a fixed parameter that always receives a pointer to the format string.
- Arguments after `format` are variadic arguments.
- The format string determines how `printf` interprets the additional arguments.

Example:

```c
printf("count=%d, average=%.2f\n", 3, 12.5);
```

This call has three actual arguments: a string pointer, an `int`, and a `double`. Even though the C declaration uses `...`, a specific invocation still has a finite, well-defined signature.

## 2. FFM Links a Specialized Variadic Call

The native linker does not create a downcall handle of arbitrary arity into which Java can pass any number of arguments. Instead, the application must describe a specific invocation using a `FunctionDescriptor`:

1. Specify the layout of the return type.
2. Specify the layouts of all fixed parameters.
3. Add one layout for each variadic argument that this specific call will pass.
4. Supply `Linker.Option.firstVariadicArg(index)` to mark the first argument belonging to the variadic portion.

For example, `printf("count=%d, average=%.2f", 3, 12.5)` has the following specialized signature:

```text
int printf(const char *format, int count, double average)
```

The corresponding `FunctionDescriptor` contains the `int` return layout, `ADDRESS` layout for `format`, `JAVA_INT` layout for `count`, and `JAVA_DOUBLE` layout for `average`.

### 2.1. Meaning of `firstVariadicArg`

`Linker.Option.firstVariadicArg(int index)` takes the index of the first argument layout belonging to the variadic portion in `FunctionDescriptor`. Indexing starts at `0` and counts only arguments, excluding the return layout.

This option is for downcall linkage requests: Java calling a variadic function on the native side. It does not turn a Java upcall stub into an arbitrary-arity variadic function.

Suppose the descriptor has `N` argument layouts:

| `index` value | Meaning |
| --- | --- |
| `0` | All arguments in the descriptor are variadic. |
| `m`, where `0 < m < N` | Arguments from position `m` through `N - 1` are variadic. |
| `N` | There are no variadic arguments in this call. |

For `printf`, `format` at position `0` is a fixed parameter; the first variadic argument is at position `1`. Therefore, you must use `firstVariadicArg(1)`.

Always supply this option when linking a variadic function, even when the call passes no variadic arguments. For instance, `printf("ready\n")` has one argument layout `ADDRESS` and no variadic arguments; you still pass `firstVariadicArg(1)` because `N = 1`. Some platforms may use a different calling convention for variadic functions even when no arguments follow `...`.

## 3. Selecting the Linker for the Native Platform ABI

The ABI (*Application Binary Interface*) specifies how a native function receives arguments, returns results, uses registers, aligns data, and represents C types. The ABI depends on the platform, typically the combination of operating system, CPU architecture, and toolchain conventions.

For a native library following the C ABI of the machine running the JVM, obtain the linker with:

```java
Linker linker = Linker.nativeLinker();
```

`Linker.nativeLinker()` returns the linker for the ABI tied to the operating system and processor where the Java runtime is executing. An application does not pick a Linux ABI when running on Windows, nor obtain a linker for another OS/CPU combination for cross-platform calls. The native library must be built for a platform and ABI compatible with the runtime.

This linker serves the native ABI supported by the Java runtime on the current platform. If a library uses a custom calling convention incompatible with that ABI, you need to provide a native wrapper layer with a signature matching a supported ABI and call the wrapper from Java.

Do not assume every C type has the same size across all operating systems. Use the linker's own `canonicalLayouts()` to look up the layout the current ABI uses for C types:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.util.Map;

Linker linker = Linker.nativeLinker();

Map<String, MemoryLayout> cLayouts = linker.canonicalLayouts();
MemoryLayout cInt = cLayouts.get("int");
MemoryLayout cLong = cLayouts.get("long");
MemoryLayout cSizeT = cLayouts.get("size_t");
```

Native linkers provide canonical layouts for fundamental C types such as `bool`, `char`, `short`, `int`, `long`, `long long`, `float`, `double`, `size_t`, `wchar_t`, and `void*`. Specific layouts depend on the ABI. For example:

| C Type | Common Linux/x64 | Common Windows/x64 |
| --- | --- | --- |
| `int` | `JAVA_INT` | `JAVA_INT` |
| `long` | `JAVA_LONG` | `JAVA_INT` |
| `long long` | `JAVA_LONG` | `JAVA_LONG` |
| `size_t` | `JAVA_LONG` | `JAVA_LONG` |
| `void*` | `ADDRESS` | `ADDRESS` |

The table only illustrates common data models. When writing code intended to run on multiple ABIs, retrieve layouts from `linker.canonicalLayouts()` instead of copying size assumptions from a single development machine. For example, C `long` is typically 64 bits on Linux/x64 but 32 bits on Windows/x64. `size_t` varies with 32-bit or 64-bit data models.

`Linker` also provides `defaultLookup()` to find symbols in commonly used native libraries loaded alongside the Java runtime. If the function resides in an application-specific library, create a `SymbolLookup` appropriate for that library; the linker must still be compatible with the library's ABI.

## 4. Example: Calling `printf` with Variadic Arguments

Suppose we want to call the following C function:

```c
int printf(const char *format, ...);

// Specific call:
printf("count=%d, average=%.2f\n", 3, 12.5);
```

Java can link and invoke the function with FFM as follows:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.invoke.MethodHandle;

import static java.lang.foreign.ValueLayout.ADDRESS;
import static java.lang.foreign.ValueLayout.JAVA_DOUBLE;
import static java.lang.foreign.ValueLayout.JAVA_INT;

public class VariadicPrintf {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        MemorySegment printfAddress = linker.defaultLookup()
                .find("printf")
                .orElseThrow();

        FunctionDescriptor printfDescriptor = FunctionDescriptor.of(
                JAVA_INT,       // return type: int
                ADDRESS,        // fixed parameter: const char *format
                JAVA_INT,       // variadic argument: int count
                JAVA_DOUBLE     // variadic argument: double average
        );

        MethodHandle printf = linker.downcallHandle(
                printfAddress,
                printfDescriptor,
                Linker.Option.firstVariadicArg(1)
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment format = arena.allocateFrom(
                    "count=%d, average=%.2f\n"
            );

            int written = (int) printf.invokeExact(format, 3, 12.5d);
            System.out.println("printf wrote " + written + " characters");
        }
    }
}
```

Explanation of the key parts:

- `Linker.nativeLinker()` obtains the linker for the native ABI on the running machine.
- `defaultLookup().find("printf")` looks up the address of the `printf` symbol in the default native library group. `orElseThrow()` raises an error if the symbol is not found.
- `FunctionDescriptor.of(...)` describes the return type and all arguments of the specific invocation. `ADDRESS` represents `const char*`; `JAVA_INT` and `JAVA_DOUBLE` correspond to the two variadic arguments in the example.
- `firstVariadicArg(1)` indicates that the argument at position `1` is the first variadic argument. Position `0` is `format`, a fixed parameter.
- `allocateFrom(...)` creates a NUL-terminated C string in memory managed by `Arena`. The string must remain alive throughout the native function call.
- `invokeExact` invokes the downcall handle with a return type and argument types matching the method type derived from the descriptor.

`printf` returns the number of characters written (excluding the terminating NUL character). The return value is saved in `written` to illustrate mapping the return type.

> In C, the format string and arguments must match each other. For example, `%d` expects an `int`, while `%f` in `printf` expects a `double`. Mismatched types or argument counts can cause undefined behavior on the C side; the linker cannot infer or inspect the contents of the format string.

## 5. Default Argument Promotions in C

Arguments passed across `...` are subject to C's *default argument promotions*. This is a critical point when creating a `FunctionDescriptor`: the native linker does not automatically convert Java types or layouts to their C-promoted types.

Common promotions include:

| Pre-promotion Type | Common Post-promotion Type |
| --- | --- |
| `float` | `double` |
| `_Bool` | `int` per C integer promotion rules |
| `char` | `int` or `unsigned int` depending on the range representable by `int` |
| `short` | `int` or `unsigned int` depending on the range representable by `int` |

For `char` and `short`, the type after integer promotion depends on the value range and representation of the target type. You must determine the actual C type the function reads, rather than inferring solely from the Java type used to create the initial value.

For example, if you want to pass a Java `float` value into a variadic argument that the C function will read via `va_arg(args, double)`, the descriptor must use `JAVA_DOUBLE` and Java must pass a `double` value:

```java
double promoted = (double) 1.25f;
// The variadic argument's layout must be JAVA_DOUBLE.
```

The native linker rejects descriptors containing variadic layouts corresponding to unpromoted C types. Which layouts are rejected can be platform-dependent because C type sizes and ranges are platform-dependent. For example, on Linux/x64, layouts corresponding to `_Bool`, `unsigned char`, `unsigned short`, and `float` are rejected when used as variadic arguments. Use `canonicalLayouts()` to determine C layouts on the target platform and perform promotions yourself before linking.

## 6. Each MethodHandle Has Fixed Arity and Argument Types

A C function may accept many argument combinations, but a downcall `MethodHandle` is created from a `FunctionDescriptor` with a fixed number and types of arguments. For example:

| C Call | Specialized Signature | First Variadic Index |
| --- | --- | --- |
| `printf("ready\n")` | `(char*) -> int` | `1` (descriptor has 1 argument, no varargs) |
| `printf("%d", 7)` | `(char*, int) -> int` | `1` |
| `printf("%d %.1f", 7, 2.5)` | `(char*, int, double) -> int` | `1` |

If the application needs to call the same variadic function with multiple combinations of argument counts or types, create one downcall handle for each specialized signature needed. You cannot create a descriptor with `...` and expect `invokeExact` to accept an arbitrary number of arguments automatically.

Even when there are no variadic arguments, the option is still required. In the `printf("ready\n")` example, the descriptor only has `ADDRESS`, so `N = 1` and the first variadic index is `1`.

## 7. Common Mistakes

| Mistake | Why It Is Wrong | Resolution |
| --- | --- | --- |
| Not passing `firstVariadicArg` | The native linker does not know the boundary between fixed and variadic parameters. | Always pass this option for variadic functions, even when there are no varargs. |
| Using the wrong index | The index does not point to the layout of the first variadic argument. | Count argument layouts starting from `0`; do not count the return layout. |
| Omitting layouts for variadic arguments | The descriptor does not fully describe the signature of the specific call. | Add one layout for each argument to be passed. |
| Using pre-promotion type layouts | C applies default argument promotions to variadic arguments. | Convert values to the promoted types and describe them with the matching layouts. |
| Assuming C `long` is always Java `long` | The size of C `long` depends on the ABI/data model. | Look up `linker.canonicalLayouts().get("long")`. |
| Using a linker on an incompatible platform | Calling conventions and layouts may differ. | Use `Linker.nativeLinker()` and native libraries built for the same platform/ABI. |
| Mismatching `printf`'s format string | C interprets arguments with the wrong type or count. | Ensure format specifiers and promoted argument types match. |
| Using the wrong function address or signature | The native linker cannot automatically verify a symbol's real signature. | Cross-check the C header, ABI, and symbol; a wrong descriptor can crash the JVM or corrupt memory. |

## 8. Native Access Permissions and Safety Limits

Operations like `Linker.downcallHandle(...)` are restricted methods. They allow Java to invoke native code, yet descriptors cannot be fully verified against the symbol's actual signature. If you misdescribe the return type, argument order, argument count, or ABI, the result can be undefined, including a JVM crash or memory corruption.

When running an application on the classpath, enable native access for the unnamed module:

```bash
java --enable-native-access=ALL-UNNAMED VariadicPrintf
```

For applications using named modules, grant native access to the corresponding module in the runtime configuration. Only grant permission to modules that truly need to call native code.

Additionally, keep these rules in mind:

- Only call symbols whose signatures have been verified against the library's header or official documentation.
- Use the exact ABI and canonical layouts of the running platform.
- Ensure `MemorySegment`s holding strings, buffers, or pointers remain alive throughout the entire downcall.
- Do not assume the native linker validates the format string or the number of arguments the C function reads via `va_arg`.
- Do not use `Linker.Option.critical(...)` for variadic functions merely to speed them up; the critical option has its own execution contract and does not replace `firstVariadicArg(...)`.

## 9. Step-by-Step Workflow

When you need to call a variadic native function from Java, follow this sequence:

1. Read the C declaration and determine the ABI used by the library.
2. Obtain `Linker` via `Linker.nativeLinker()` for the current platform.
3. Look up required C types with `canonicalLayouts()`; use `ADDRESS` for pointers.
4. Specialize the call: determine all fixed parameters and each variadic argument after default argument promotions.
5. Create a `FunctionDescriptor` containing the return layout and all argument layouts.
6. Count the 0-based index to pass `Linker.Option.firstVariadicArg(index)`.
7. Look up the symbol, create the downcall handle, and invoke it with a method type matching the descriptor.
8. Manage segment lifetimes and grant native access to the required modules.

## Key Takeaways

- `Linker.nativeLinker()` provides the linker for the OS and CPU ABI where the JVM is running. It cannot be used to choose the ABI of another platform.
- `canonicalLayouts()` helps map C types according to the ABI, avoiding assumptions that `long` or `size_t` have the same size across all platforms.
- FFM links a specialized variadic call using a `FunctionDescriptor` with a fixed number and types of arguments.
- `Linker.Option.firstVariadicArg(index)` marks the position of the first variadic argument, 0-based and excluding the return layout. This option must be passed even when the call has no variadic arguments.
- The native linker does not automatically perform C default argument promotions. Variadic arguments must use post-promotion types and layouts, such as `float` promoted to `double`.
- `downcallHandle` is a restricted method; an incorrect signature or ABI can cause serious JVM or native memory errors.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Java SE 22 API — `Linker`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html)
- [Java SE 22 API — `Linker.Option`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.Option.html)
- [Java SE 27 API — `Linker`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html)
- [Java SE 27 API — `Linker.Option`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.Option.html)
- [Java SE 27 API — `FunctionDescriptor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html)
