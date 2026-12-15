# Describing Parameters and Return Values According to the Platform ABI

When Java calls a C function, the linker needs to know exactly what parameters the function takes and what data type it returns. This information is described using a `FunctionDescriptor`, where each parameter and return value is represented by a `MemoryLayout`. `Linker.nativeLinker()` uses the ABI of the current operating system and CPU architecture to translate the Java call into a native call.

The ABI (*Application Binary Interface*) governs how arguments are passed, how return values are received, register usage, and machine-level data layout. A C function with the same source declaration can still have different type representations across platforms. Therefore, the descriptor must match the C header and the ABI of the loaded library.

## 1. FunctionDescriptor Describes the Function Signature

A `FunctionDescriptor` contains zero or more parameter layouts and zero or one return layout. There are two ways to create a descriptor:

```java
// Function with a return value: the return layout comes first, followed by the parameters.
FunctionDescriptor addDescriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.JAVA_INT,
        ValueLayout.JAVA_INT
);

// C function returning void: describe only the parameters.
FunctionDescriptor writeDescriptor = FunctionDescriptor.ofVoid(
        ValueLayout.ADDRESS,
        ValueLayout.JAVA_INT
);
```

These two descriptors describe the equivalent signatures, respectively:

```c
int add(int left, int right);
void write_value(int *target, int value);
```

The order of parameter layouts must match the parameter order in the C declaration. With `FunctionDescriptor.of(...)`, the first layout is the return type; the remaining layouts are the parameters. With `ofVoid(...)`, the function has no return value.

`FunctionDescriptor.toMethodType()` shows the Java type that the `MethodHandle` uses. A value layout maps to its carrier type, while a group layout such as `struct` or `union` maps to `MemorySegment`.

## 2. Choosing Layouts Based on C Data Types and ABI

Do not map C types based solely on their names. Types such as `long`, `size_t`, and `wchar_t` can differ in size across ABIs. `Linker.canonicalLayouts()` returns the canonical ABI layouts supported by the current native linker.

```java
Linker linker = Linker.nativeLinker();
Map<String, MemoryLayout> cLayouts = linker.canonicalLayouts();

MemoryLayout cInt = cLayouts.get("int");
MemoryLayout cLong = cLayouts.get("long");
MemoryLayout cSizeT = cLayouts.get("size_t");
MemoryLayout cWcharT = cLayouts.get("wchar_t");
```

The native linker guarantees canonical layouts for the following fundamental C types:

| C Type | Representation in FFM | Notes |
| --- | --- | --- |
| `bool` | Canonical layout `bool` | On Linux/x64 ABI, typically `JAVA_BOOLEAN`. |
| `char`, `unsigned char` | Canonical layout `char` | Typically uses the `byte` carrier; Java's `char` is 2 bytes and therefore not equivalent. |
| `short`, `int` | Corresponding canonical layout | Sized per ABI; `int32_t` can map directly to `JAVA_INT`. |
| `long` | Canonical layout `long` | Linux/x64 is typically 8 bytes; Windows/x64 is typically 4 bytes. |
| `long long` | Canonical layout `long long` | Typically 8 bytes on common ABIs. |
| `float`, `double` | Corresponding canonical layout | Maps to `float` and `double`. |
| `size_t` | Canonical layout `size_t` | Typically 8 bytes on 64-bit ABIs and 4 bytes on 32-bit ABIs. |
| `wchar_t` | Canonical layout `wchar_t` | Size and encoding depend on the platform. |
| `void*` | `ValueLayout.ADDRESS` | Java-side carrier is `MemorySegment`. |

For example, on Linux/x64, C `long` and `size_t` typically correspond to `ValueLayout.JAVA_LONG`; on Windows/x64, C `long` typically corresponds to `ValueLayout.JAVA_INT`, while `size_t` remains an 8-byte type. Never assume `ValueLayout.JAVA_LONG` is always C `long`.

Unsigned integer types typically use a layout with the same size as the corresponding signed type. The Java carrier remains a signed type, so you need unsigned conversion operations such as `Integer.toUnsignedLong(...)` or `Long.compareUnsigned(...)` when handling value ranges beyond Java's positive limit.

For fixed-width types in `<stdint.h>`, choose layouts with the same size and compatible with how the ABI represents the underlying type: typically `int8_t` to `JAVA_BYTE`, `int16_t` to `JAVA_SHORT`, `int32_t` to `JAVA_INT`, and `int64_t` to `JAVA_LONG`. Check the typedefs and platform ABI, especially on less common architectures.

`long double` is not among the types for which the native linker is required to provide a canonical layout. Do not map it to `JAVA_DOUBLE` based solely on the name; precision and passing conventions may differ. If the current linker does not support this type, an intermediate C wrapper function converting to a supported type may be needed.

## 3. Scalar Parameters and Return Values

For integer, floating-point, or boolean types, use a value layout with the appropriate carrier. For example, the following C function uses 32-bit fixed-width integers:

```c
#include <stdint.h>

int32_t add_i32(int32_t left, int32_t right) {
    return left + right;
}
```

Corresponding descriptor:

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT, // return int32_t
        ValueLayout.JAVA_INT, // int32_t left
        ValueLayout.JAVA_INT  // int32_t right
);
```

When creating a downcall handle, the return type and parameters of `invokeExact` must match the descriptor's carriers:

```java
MethodHandle add = linker.downcallHandle(addAddress, descriptor);
int result = (int) add.invokeExact(20, 22);
```

`invokeExact` requires exact types. For instance, if the descriptor uses `JAVA_LONG`, the call must pass `long` and receive a `long` result; passing an `int` and expecting the JVM to widen it automatically will result in a method type error.

For C functions that return no data, use `FunctionDescriptor.ofVoid(...)`. Java calls the handle without casting a result:

In the following snippet, `linker` has been obtained via `Linker.nativeLinker()` and `writeAddress` is the address of the `write_value` symbol found via `SymbolLookup`.

```java
// C: void write_value(int32_t *target, int32_t value);
FunctionDescriptor descriptor = FunctionDescriptor.ofVoid(
        ValueLayout.ADDRESS,
        ValueLayout.JAVA_INT
);

MethodHandle writeValue = linker.downcallHandle(writeAddress, descriptor);
try (Arena arena = Arena.ofConfined()) {
    MemorySegment target = arena.allocate(ValueLayout.JAVA_INT);
    writeValue.invokeExact(target, 99);
    int value = target.get(ValueLayout.JAVA_INT, 0);
    System.out.println(value); // 99
}
```

Here, the `int32_t *` parameter is described by `ADDRESS`, and the corresponding Java carrier is `MemorySegment`. The target memory is allocated with sufficient size and remains alive throughout the native call.

## 4. Pointers, Arrays, and C Strings

Pointer types such as `int*`, `char*`, `void*`, `struct Point*`, or function pointers are all described by an address layout. On the Java side, an address parameter is passed as a `MemorySegment`.

```c
#include <stdint.h>

int32_t sum_i32(const int32_t *values, int32_t length) {
    int32_t sum = 0;
    for (int32_t i = 0; i < length; i++) {
        sum += values[i];
    }
    return sum;
}
```

The descriptor has return type `int32_t`, the first parameter as a pointer to `int32_t` elements, and the second parameter as the element count:

The Java snippet assumes `linker` is initialized and `sumAddress` is the address of the `sum_i32` symbol in the native library.

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.ADDRESS,
        ValueLayout.JAVA_INT
);

MethodHandle sum = linker.downcallHandle(sumAddress, descriptor);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment values = arena.allocate(
            3L * ValueLayout.JAVA_INT.byteSize(),
            ValueLayout.JAVA_INT.byteAlignment()
    );
    values.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
    values.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
    values.setAtIndex(ValueLayout.JAVA_INT, 2, 30);

    int total = (int) sum.invokeExact(values, 3);
    System.out.println(total); // 60
}
```

In C, array parameters in function declarations are adjusted to pointers. Therefore, `const int32_t values[]` in a parameter list is also passed as an address; the element count usually has to be passed separately. `const` does not change the address layout, though the C contract requires the function not to modify the pointed-to data.

For C strings `const char*`, you can use `Arena.allocateFrom(String)` to create a NUL-terminated UTF-8 string:

```java
// C: int32_t count_bytes(const char *text);
FunctionDescriptor descriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.ADDRESS
);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment text = arena.allocateFrom("Xin chào");
    int count = (int) countBytes.invokeExact(text);
    System.out.println(count);
}
```

The encoding must match the library's contract. `allocateFrom(String)` produces UTF-8; if the library expects another encoding, you must encode it into the appropriate bytes yourself and allocate a memory region with a NUL terminator byte when required.

`MemorySegment.NULL` represents a null pointer when the C API allows accepting null. Do not pass Java `null` for an address; the downcall handle uses the `MemorySegment` carrier.

C function pointers are also described by `ADDRESS`. If you need to pass a callback written in Java to C, create an upcall stub using `Linker.upcallStub(...)` from a `MethodHandle`, a `FunctionDescriptor` matching the callback signature, and an `Arena` managing the stub's lifetime.

## 5. Describing Structs and Unions According to the ABI

Composite C types are described using group layouts:

- C `struct` corresponds to `MemoryLayout.structLayout(...)`.
- C `union` corresponds to `MemoryLayout.unionLayout(...)`.
- A pointer to a struct or union is still `ValueLayout.ADDRESS`.

For example, C declares a struct consisting of two 32-bit integers:

```c
#include <stdint.h>

typedef struct {
    int32_t x;
    int32_t y;
} Point;

Point translate(Point point, int32_t delta) {
    point.x += delta;
    point.y += delta;
    return point;
}
```

Java describes the same layout:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SegmentAllocator;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.VarHandle;
import java.nio.file.Path;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

public class StructByValueDemo {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            Path libraryPath = Path.of(
                    "native",
                    System.mapLibraryName("geometry")
            ).toAbsolutePath();
            SymbolLookup symbols = SymbolLookup.libraryLookup(libraryPath, arena);
            MemorySegment translateAddress = symbols.find("translate").orElseThrow();

            MemoryLayout pointLayout = MemoryLayout.structLayout(
                    ValueLayout.JAVA_INT.withName("x"),
                    ValueLayout.JAVA_INT.withName("y")
            );

            FunctionDescriptor descriptor = FunctionDescriptor.of(
                    pointLayout,              // Point returned by value
                    pointLayout,              // Point point passed by value
                    ValueLayout.JAVA_INT      // int32_t delta
            );

            MethodHandle translate = linker.downcallHandle(translateAddress, descriptor);
            VarHandle x = pointLayout.varHandle(groupElement("x"));
            VarHandle y = pointLayout.varHandle(groupElement("y"));

            MemorySegment input = arena.allocate(pointLayout);
            x.set(input, 10);
            y.set(input, 20);

            // The function returns a struct by value, so the handle requires a SegmentAllocator first.
            MemorySegment output = (MemorySegment) translate.invokeExact(
                    (SegmentAllocator) arena,
                    input,
                    5
            );

            System.out.println((int) x.get(output)); // 15
            System.out.println((int) y.get(output)); // 25
        }
    }
}
```

Because the return value is a group layout, the downcall handle takes an extra leading parameter of type `SegmentAllocator` to allocate memory for the resulting struct. `Arena` implements `SegmentAllocator`, so you can pass the arena managing the call's memory.

When describing real C structs, you must accurately account for padding between fields, per-field alignment, and trailing struct padding. For example, two consecutive `int32_t` fields typically form an 8-byte struct with 4-byte alignment. A struct containing an `int32_t` followed by a `double` may require padding between the two fields according to the ABI. Do not infer layout from declaration order while ignoring alignment.

For unions, all fields start at offset 0 and the total size depends on the largest member along with alignment requirements. The layout must accurately reflect the C definition. The native linker only supports a subset of layouts; structs or unions that do not meet the linker's size, alignment, and padding rules may be rejected when creating a downcall handle.

## 6. Pointer Return Values

If a C function returns a pointer, use an address layout as the return layout:

```c
int32_t *get_values(void);
```

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(ValueLayout.ADDRESS);
MethodHandle getValues = linker.downcallHandle(getValuesAddress, descriptor);
MemorySegment pointer = (MemorySegment) getValues.invokeExact();
```

The Java carrier for a returned address is `MemorySegment`. However, the linker cannot automatically know the memory size or lifetime of the pointer. With an address layout that has no target layout, the returned segment typically has size 0 and belongs to the global scope. You must rely on the library's contract to know the valid byte count, ownership, and corresponding deallocation function before reading or writing.

If the target size is known directly from the declaration, `AddressLayout.withTargetLayout(...)` can describe the pointer's target size. This operation is a restricted method; specifying an incorrect size or lifetime can lead to out-of-bounds memory access. Do not arbitrarily expand a pointer segment to an arbitrary size.

If the library allocates memory and transfers ownership to Java, you must call the exact deallocation function provided by the library. Do not close a Java arena to free memory allocated by a C library using its own allocator, and do not call `free` on memory allocated by a different allocator.

## 7. Variadic Functions

C functions with `...` such as `printf` are variadic functions. When linking, you must describe a specialized signature with the specific number and types of arguments for that call, while passing `Linker.Option.firstVariadicArg(index)` to mark the position of the first variadic argument.

```c
int printf(const char *format, ...);
```

Example calling `printf` with a format string and three `int` arguments:

The example assumes `linker` has been created with `Linker.nativeLinker()`; `defaultLookup()` finds symbols in common native libraries provided by the linker.

```java
MethodHandle printf = linker.downcallHandle(
        linker.defaultLookup().find("printf").orElseThrow(),
        FunctionDescriptor.of(
                ValueLayout.JAVA_INT,
                ValueLayout.ADDRESS,      // const char *format
                ValueLayout.JAVA_INT,     // first variadic int
                ValueLayout.JAVA_INT,     // second variadic int
                ValueLayout.JAVA_INT      // third variadic int
        ),
        Linker.Option.firstVariadicArg(1)
);

try (Arena arena = Arena.ofConfined()) {
    int written = (int) printf.invokeExact(
            arena.allocateFrom("%d + %d = %d\n"),
            2,
            3,
            5
    );
}
```

The index `1` is the 0-based position of the first variadic layout in the descriptor; the format parameter at index 0 is a fixed parameter. You must provide this option for variadic functions even if a particular call passes no variadic arguments, because some platform ABIs have different calling conventions.

C applies *default argument promotions* to arguments after `...`: `float` is promoted to `double`; `char` and `short` are promoted to `int` or `unsigned int` according to integer promotion rules. The native linker does not perform these promotions automatically. The descriptor must use the post-promotion types; the linker may reject invalid variadic layouts.

## 8. Inspecting the Signature and MethodHandle Type

Before calling native code, you can inspect the Java type produced by a descriptor:

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.ADDRESS,
        ValueLayout.JAVA_INT
);

System.out.println(descriptor.toMethodType());
```

For the descriptor above, the corresponding type is `(MemorySegment, int)int`. When using the `linker.downcallHandle(address, descriptor)` overload, the target address is already bound to the handle and is no longer a parameter to `invokeExact`.

If you use the `linker.downcallHandle(descriptor)` overload without pre-binding an address, the handle has an extra leading `MemorySegment` parameter holding the function address. If the return layout is a group layout, the handle also has an additional `SegmentAllocator` parameter to receive the result memory. Understanding these extra parameters helps avoid `WrongMethodTypeException` when invoking the handle.

## 9. Workflow for Creating ABI-Compliant Downcalls

```mermaid
flowchart TD
    A[Read C header and function contract] --> B[Determine library ABI]
    B --> C[Select layout for return type]
    C --> D[Select layouts in parameter order]
    D --> E[Describe pointers, structs, unions, and padding]
    E --> F[Create FunctionDescriptor]
    F --> G[Link address with Linker]
    G --> H[Check MethodHandle type]
    H --> I[Invoke via invokeExact with matching carriers]
```

When reviewing a descriptor, verify:

1. The library is compiled for the exact operating system, CPU, and ABI of the Java process.
2. The return type and number of parameters match the C declaration.
3. Each scalar layout has the appropriate size and carrier; platform-dependent C types are retrieved from `canonicalLayouts()`.
4. Pointers use `ADDRESS`; the memory pointed to has valid size, access permissions, and lifetime.
5. Structs and unions have ABI-compliant size, alignment, and padding.
6. Variadic functions include `firstVariadicArg` and use types after default argument promotions.
7. The `invokeExact` call site types match the `MethodHandle` exactly.

## 10. Common Pitfalls and Safety Limits

- **Using the wrong layout:** C `long` or `size_t` can have different sizes between Windows and Linux. Retrieve canonical layouts from the current linker.
- **Confusing C `char` with Java `char`:** C `char` is a 1-byte unit; Java `char` is 2 bytes. Use the corresponding C layout.
- **Wrong parameter order:** The descriptor preserves declaration order. Swapping layouts can cause the function to receive wrong data even though the handle is still created.
- **Wrong return type:** Use `ofVoid` for `void` functions; do not mistakenly declare a return layout.
- **Wrong struct signature:** Missing padding or alignment can shift field positions and break how the ABI passes the struct.
- **Forgetting promotion in variadic functions:** FFM does not automatically convert `float` to `double` or promote small integer types.
- **Confusing pointer ownership:** Having a valid address does not mean Java knows its size or has permission to free it.

`downcallHandle` is a restricted method because the linker cannot read the function signature from a symbol to check whether the descriptor matches the C code. A wrong descriptor can cause undefined behavior, memory corruption, or abnormal JVM termination. Only create handles from trusted C declarations and enable native access for modules that need FFM.

When running an application on the classpath, enable native access with:

```bash
java --enable-native-access=ALL-UNNAMED -cp . NativeApp
```

For named module applications, replace `ALL-UNNAMED` with the module name. Per-module configuration makes explicit which components are permitted to call restricted native operations.

## 11. References

- [Java SE 22 — Linker](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html) — ABI, canonical layouts, C type mapping, downcalls, and variadic functions.
- [Java SE 22 — FunctionDescriptor](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html) — describing parameter and return layouts.
- [Java SE 22 — Linker.Option](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.Option.html) — `firstVariadicArg` and linking options.
- [Java SE 22 — ValueLayout](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/ValueLayout.html) — carriers and layouts for value types.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — standard FFM API since Java 22.
