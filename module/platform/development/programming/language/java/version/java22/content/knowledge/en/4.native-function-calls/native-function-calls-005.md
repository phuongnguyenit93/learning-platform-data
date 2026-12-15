# Passing Integers, Floats, Pointers, and Structs Between Java and C

## Objective

When Java needs to call a function in a C library, both sides must agree on how parameters, return values, and memory addresses are represented. For example, a Java `int` must map to the appropriate C integer type; a C pointer must be passed as a memory address; and a `struct` must be described with the exact size, alignment, and padding required by the library's ABI.

The Foreign Function & Memory API (FFM) provides the components to accomplish this:

- `Linker`: connects Java to native functions according to the platform ABI.
- `SymbolLookup`: looks up function addresses in a native library.
- `FunctionDescriptor`: describes the parameter types and return type of a C function.
- `ValueLayout`, `AddressLayout`, and `StructLayout`: describe the data being passed.
- `MemorySegment` and `Arena`: represent, allocate, and manage memory regions.

The FFM API was finalized in JDK 22 under JEP 454 and remains the standard API in modern JDKs. This lesson uses the stable API from JDK 22 onward, with the Java SE 27 documentation as the current reference baseline. No preview flags are needed.

## Flow of Calling a C Function from Java

When Java calls a native function, the operation is called a *downcall*. The workflow typically includes these steps:

1. Obtain the native linker matching the running operating system and architecture.
2. Find the C function's address in the library.
3. Describe the C signature using `FunctionDescriptor`.
4. Create a `MethodHandle` via `Linker.downcallHandle(...)`.
5. Prepare memory regions and arguments.
6. Invoke the `MethodHandle` with Java types matching the descriptor exactly.

General diagram:

~~~text
Java code
   |
   | Linker.nativeLinker()
   v
Native Linker ---- SymbolLookup ----> C function address
   |
   | FunctionDescriptor
   v
Downcall MethodHandle
   |
   | primitive / MemorySegment
   v
C function per platform ABI
~~~

The linker is responsible for translating Java values into the platform's native calling convention, such as the System V ABI on Linux/x64 or the corresponding ABI on Windows. Java code must still describe the C function's signature accurately; the linker cannot infer the signature from the symbol name alone.

## Mapping Data Types Between C and Java

### Integers and Floating-Point Numbers

Fundamental C types are commonly mapped via `ValueLayout`:

| C Type | Common Layout | Java Carrier |
|---|---|---|
| `_Bool` / `bool` | `ValueLayout.JAVA_BOOLEAN` | `boolean` |
| `int8_t`, `char` | `ValueLayout.JAVA_BYTE` | `byte` |
| `int16_t`, `short` | `ValueLayout.JAVA_SHORT` | `short` |
| `int32_t`, `int` on ABIs with 32-bit int | `ValueLayout.JAVA_INT` | `int` |
| `int64_t`, `long long` on ABIs with 64-bit long long | `ValueLayout.JAVA_LONG` | `long` |
| `float` | `ValueLayout.JAVA_FLOAT` | `float` |
| `double` | `ValueLayout.JAVA_DOUBLE` | `double` |
| Pointers such as `char *`, `Point *` | `ValueLayout.ADDRESS` | `MemorySegment` |

The table above shows common mappings. When working with platform-dependent C types such as `long`, `size_t`, or `wchar_t`, do not assume their sizes. Retrieve canonical layouts from the linker:

`int8_t` is always an 8-bit signed integer. C's `char` type also occupies one byte, but whether `char` is signed or unsigned is implementation-defined; if a contract requires an explicit width and signedness, use `int8_t` or `uint8_t` in the C header.

~~~java
Linker linker = Linker.nativeLinker();

MemoryLayout cLong = linker.canonicalLayouts().get("long");
MemoryLayout sizeT = linker.canonicalLayouts().get("size_t");
~~~

For example, on Linux/x64, C `long` and `size_t` are typically 8 bytes; on Windows/x64, C `long` is typically 4 bytes while `size_t` is 8 bytes. Java `long` is always 8 bytes, so it cannot be used to substitute for C `long` across all platforms.

With fixed-width types such as `int32_t`, `int64_t`, `float`, and `double`, mapping is more predictable. The main examples in this lesson use `int32_t` to avoid depending on the size of C `long`.

### Unsigned Types

C has unsigned types such as `uint8_t`, `uint16_t`, `uint32_t`, and `uint64_t`. The linker generally uses the same layout with the corresponding width as the signed type; the Java carrier remains `byte`, `short`, `int`, or `long`.

For example, when reading a `uint32_t` via `JAVA_INT`, the bit pattern is preserved, though values greater than `Integer.MAX_VALUE` appear as negative numbers when interpreted as `int`. You can change the interpretation:

~~~java
int raw = segment.get(ValueLayout.JAVA_INT, 0);
long unsignedValue = Integer.toUnsignedLong(raw);
~~~

For `uint8_t` and `uint16_t`, use `Byte.toUnsignedInt` and `Short.toUnsignedInt`. For `uint64_t`, `long` preserves all 64 bits; if you need to represent positive numbers exceeding `Long.MAX_VALUE`, use `Long`'s unsigned operations or `BigInteger`.

## C Pointers Are Represented by MemorySegment

A C pointer is a memory address. In FFM, `ValueLayout.ADDRESS` describes an address value, and the corresponding Java carrier is `MemorySegment`.

For example, a C function taking a pointer to a floating-point array:

~~~c
void scale_values(float *values, int32_t length, float factor);
~~~

In Java, the data region is allocated with an `Arena`; the `MemorySegment` is passed into the pointer slot:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment values = arena.allocate(
        MemoryLayout.sequenceLayout(3, ValueLayout.JAVA_FLOAT)
    );

    values.set(ValueLayout.JAVA_FLOAT, 0, 1.5f);
    values.set(ValueLayout.JAVA_FLOAT, 4, 2.5f);
    values.set(ValueLayout.JAVA_FLOAT, 8, 3.5f);

    // values is passed to a C function with a float* parameter.
}
~~~

You can attach a target layout to an address layout when the type and size of the memory region pointed to are known:

~~~java
AddressLayout floatArrayPointer = ValueLayout.ADDRESS.withTargetLayout(
    MemoryLayout.sequenceLayout(3, ValueLayout.JAVA_FLOAT)
);
~~~

The target layout helps describe the data referenced by the pointer. It does not allocate memory, nor does it prove that the native address is actually valid; the developer must still ensure the segment is large enough and stays alive throughout the call.

If the pointer points to a struct, use the corresponding struct as the target layout:

~~~java
AddressLayout pointPointer =
    ValueLayout.ADDRESS.withTargetLayout(POINT_LAYOUT);
~~~

When C accepts a nullable pointer, Java can pass `MemorySegment.NULL` if the function contract permits it. Do not pass null to functions requiring a valid pointer.

## StructLayout Describes C Structs

Composite data types like `struct` in C are described using `StructLayout`, a form of `GroupLayout`. Each field is a member layout. Fields must appear in the exact order, sizes, alignment, and padding as the compiled C struct.

C example:

~~~c
#include <stdint.h>

#if defined(_WIN32)
#define NATIVE_API __declspec(dllexport)
#else
#define NATIVE_API
#endif

typedef struct Point {
    int32_t x;
    int32_t y;
} Point;
~~~

Corresponding layout in Java:

~~~java
static final StructLayout POINT_LAYOUT = MemoryLayout.structLayout(
    ValueLayout.JAVA_INT.withName("x"),
    ValueLayout.JAVA_INT.withName("y")
).withName("Point");
~~~

This structure is 8 bytes in size and 4-byte aligned on common ABIs. The two fields reside at offsets 0 and 4. You can access them by name rather than hard-coding offsets:

~~~java
static final VarHandle POINT_X =
    POINT_LAYOUT.varHandle(MemoryLayout.PathElement.groupElement("x"));

static final VarHandle POINT_Y =
    POINT_LAYOUT.varHandle(MemoryLayout.PathElement.groupElement("y"));

static void setPoint(MemorySegment point, int x, int y) {
    POINT_X.set(point, 0L, x);
    POINT_Y.set(point, 0L, y);
}
~~~

### Padding Must Match the ABI

Do not assume `structLayout(...)` automatically inserts padding like a C compiler. For example:

~~~c
struct Sample {
    int8_t kind;
    int32_t value;
};
~~~

On common ABIs, `value` requires 4-byte alignment, so there are 3 bytes of padding after `kind`. The layout must describe that padding:

~~~java
static final StructLayout SAMPLE_LAYOUT = MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE.withName("kind"),
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT.withName("value")
).withName("Sample");
~~~

Field positions:

| Member | Offset | Size |
|---|---:|---:|
| `kind` | 0 | 1 byte |
| Padding | 1 | 3 bytes |
| `value` | 4 | 4 bytes |

The struct is 8 bytes in size and 4-byte aligned. For more complex structures, padding between fields and trailing padding may be required so that the size of each element in an array is a multiple of the struct's alignment.

Cross-check the actual C header, compiler, architecture, and ABI. Padding examples are only accurate under the stated platform assumptions; do not copy one platform's layout to another without verification.

## Passing Structs by Pointer vs. Passing Structs by Value

C can accept a struct in two ways:

~~~c
void move_point(Point *point, int32_t dx, int32_t dy);
int32_t point_manhattan(Point point);
~~~

- `Point *point`: the function receives an address and can modify the struct's memory directly.
- `Point point`: the function receives a copy of the struct according to C calling conventions.

Both can be described with FFM. The pointer case uses `ADDRESS` with a target layout; the pass-by-value case uses `POINT_LAYOUT` directly in `FunctionDescriptor`.

~~~java
FunctionDescriptor movePointDescriptor = FunctionDescriptor.ofVoid(
    ValueLayout.ADDRESS.withTargetLayout(POINT_LAYOUT),
    ValueLayout.JAVA_INT,
    ValueLayout.JAVA_INT
);

FunctionDescriptor manhattanDescriptor = FunctionDescriptor.of(
    ValueLayout.JAVA_INT,
    POINT_LAYOUT
);
~~~

With a group layout as a parameter, the Java carrier is `MemorySegment`. With a group layout as a return value, the downcall handle requires an additional leading `SegmentAllocator` parameter to allocate memory holding the resulting struct. Not all struct shapes are supported by all ABIs; the linker may reject layouts that do not conform to the platform's calling rules.

## Complete Example: Java Calling a C Library

The example covers integers, floating-point numbers, pointer arrays, and structs. C code:

~~~c
#include <stdint.h>

typedef struct Point {
    int32_t x;
    int32_t y;
} Point;

NATIVE_API int32_t add_i32(int32_t a, int32_t b) {
    return a + b;
}

NATIVE_API float multiply_f32(float a, float b) {
    return a * b;
}

NATIVE_API double average_f64(double a, double b) {
    return (a + b) / 2.0;
}

NATIVE_API void scale_values(float *values, int32_t length, float factor) {
    for (int32_t i = 0; i < length; i++) {
        values[i] *= factor;
    }
}

NATIVE_API void move_point(Point *point, int32_t dx, int32_t dy) {
    point->x += dx;
    point->y += dy;
}

NATIVE_API int32_t point_manhattan(Point point) {
    int32_t x = point.x < 0 ? -point.x : point.x;
    int32_t y = point.y < 0 ? -point.y : point.y;
    return x + y;
}

NATIVE_API Point translate_point(Point point, int32_t dx, int32_t dy) {
    Point result = { point.x + dx, point.y + dy };
    return result;
}
~~~

Java code:

~~~java
import java.lang.foreign.AddressLayout;
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SegmentAllocator;
import java.lang.foreign.StructLayout;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.VarHandle;
import java.nio.file.Path;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

public class NativeCallExample {

    private static final ValueLayout.OfInt I32 = ValueLayout.JAVA_INT;
    private static final ValueLayout.OfFloat F32 = ValueLayout.JAVA_FLOAT;
    private static final ValueLayout.OfDouble F64 = ValueLayout.JAVA_DOUBLE;

    private static final StructLayout POINT_LAYOUT = MemoryLayout.structLayout(
        I32.withName("x"),
        I32.withName("y")
    ).withName("Point");

    private static final AddressLayout FLOAT_ARRAY_POINTER =
        ValueLayout.ADDRESS.withTargetLayout(
            MemoryLayout.sequenceLayout(3, F32)
        );

    private static final AddressLayout POINT_POINTER =
        ValueLayout.ADDRESS.withTargetLayout(POINT_LAYOUT);

    private static final VarHandle POINT_X =
        POINT_LAYOUT.varHandle(groupElement("x"));

    private static final VarHandle POINT_Y =
        POINT_LAYOUT.varHandle(groupElement("y"));

    public static void main(String[] args) throws Throwable {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Pass the path to the native library as the first argument"
            );
        }

        try (Arena arena = Arena.ofConfined()) {
            Linker linker = Linker.nativeLinker();
            SymbolLookup library =
                SymbolLookup.libraryLookup(Path.of(args[0]), arena);

            MethodHandle addI32 = linker.downcallHandle(
                library.findOrThrow("add_i32"),
                FunctionDescriptor.of(I32, I32, I32)
            );

            MethodHandle multiplyF32 = linker.downcallHandle(
                library.findOrThrow("multiply_f32"),
                FunctionDescriptor.of(F32, F32, F32)
            );

            MethodHandle averageF64 = linker.downcallHandle(
                library.findOrThrow("average_f64"),
                FunctionDescriptor.of(F64, F64, F64)
            );

            MethodHandle scaleValues = linker.downcallHandle(
                library.findOrThrow("scale_values"),
                FunctionDescriptor.ofVoid(
                    FLOAT_ARRAY_POINTER,
                    I32,
                    F32
                )
            );

            MethodHandle movePoint = linker.downcallHandle(
                library.findOrThrow("move_point"),
                FunctionDescriptor.ofVoid(
                    POINT_POINTER,
                    I32,
                    I32
                )
            );

            MethodHandle pointManhattan = linker.downcallHandle(
                library.findOrThrow("point_manhattan"),
                FunctionDescriptor.of(I32, POINT_LAYOUT)
            );

            MethodHandle translatePoint = linker.downcallHandle(
                library.findOrThrow("translate_point"),
                FunctionDescriptor.of(
                    POINT_LAYOUT,
                    POINT_LAYOUT,
                    I32,
                    I32
                )
            );

            int sum = (int) addI32.invokeExact(12, 30);
            float product = (float) multiplyF32.invokeExact(1.5f, 4.0f);
            double average = (double) averageF64.invokeExact(10.0, 14.0);

            MemorySegment values = arena.allocate(
                MemoryLayout.sequenceLayout(3, F32)
            );
            values.set(F32, 0, 1.0f);
            values.set(F32, 4, 2.0f);
            values.set(F32, 8, 3.0f);
            scaleValues.invokeExact(values, 3, 2.0f);

            MemorySegment point = arena.allocate(POINT_LAYOUT);
            POINT_X.set(point, 0L, 10);
            POINT_Y.set(point, 0L, 20);

            movePoint.invokeExact(point, 1, -2);
            int x = (int) POINT_X.get(point, 0L);
            int y = (int) POINT_Y.get(point, 0L);

            // Struct parameter passed by value.
            int manhattan = (int) pointManhattan.invokeExact(point);

            // Struct returned by value requires a leading SegmentAllocator.
            MemorySegment translated = (MemorySegment)
                translatePoint.invokeExact(
                    (SegmentAllocator) arena,
                    point,
                    5,
                    7
                );

            int translatedX = (int) POINT_X.get(translated, 0L);
            int translatedY = (int) POINT_Y.get(translated, 0L);

            System.out.println("add_i32 = " + sum);
            System.out.println("multiply_f32 = " + product);
            System.out.println("average_f64 = " + average);
            System.out.println("scaled values = "
                + values.get(F32, 0) + ", "
                + values.get(F32, 4) + ", "
                + values.get(F32, 8));
            System.out.println("moved point = (" + x + ", " + y + ")");
            System.out.println("point_manhattan = " + manhattan);
            System.out.println("translated point = ("
                + translatedX + ", " + translatedY + ")");
        }
    }
}
~~~

Expected output:

~~~text
add_i32 = 42
multiply_f32 = 6.0
average_f64 = 12.0
scaled values = 2.0, 4.0, 6.0
moved point = (11, 18)
point_manhattan = 29
translated point = (16, 25)
~~~

The example demonstrates the data passing styles:

| C Function | Parameter / Return Types | Java Representation |
|---|---|---|
| `add_i32` | `int32_t, int32_t -> int32_t` | `int, int -> int` |
| `multiply_f32` | `float, float -> float` | `float, float -> float` |
| `average_f64` | `double, double -> double` | `double, double -> double` |
| `scale_values` | `float *, int32_t, float` | `MemorySegment, int, float` |
| `move_point` | `Point *, int32_t, int32_t` | `MemorySegment, int, int` |
| `point_manhattan` | `Point -> int32_t` | `MemorySegment -> int` |
| `translate_point` | `Point, int32_t, int32_t -> Point` | `SegmentAllocator, MemorySegment, int, int -> MemorySegment` |

## Compiling the C Library and Running Java

Save the C code as `native_demo.c`. Build a shared library for your operating system:

~~~bash
# Linux
cc -std=c11 -fPIC -shared -o libnative_demo.so native_demo.c

# macOS
cc -std=c11 -dynamiclib -o libnative_demo.dylib native_demo.c

# Windows (Visual Studio Developer Command Prompt)
cl /LD native_demo.c /link /OUT:native_demo.dll
~~~

Save the Java code as `NativeCallExample.java`, then compile with JDK 22 or later:

~~~bash
javac NativeCallExample.java
~~~

Run with the path to the generated library:

~~~bash
# Windows
java --enable-native-access=ALL-UNNAMED NativeCallExample native_demo.dll

# Linux
java --enable-native-access=ALL-UNNAMED NativeCallExample ./libnative_demo.so

# macOS
java --enable-native-access=ALL-UNNAMED NativeCallExample ./libnative_demo.dylib
~~~

`--enable-native-access=ALL-UNNAMED` enables native access for code running on the classpath. If the application runs on the module path, enable native access for the exact module name, such as `--enable-native-access=com.example.app`.

## Important Rules on ABI and Safety

### FunctionDescriptor Must Match the C Function Exactly

`FunctionDescriptor` describes the count, order, size, and type of every parameter as well as the return value. The linker cannot read the prototype from the symbol to validate the descriptor automatically. If you declare the wrong type, wrong order, or wrong ABI, the call can cause undefined behavior, memory corruption, or abrupt JVM termination.

Verify the prototype in the C header and the actual layout. Do not use `JAVA_LONG` in place of C `long` across all platforms; use `Linker.canonicalLayouts()` for platform-dependent ABI types.

### Pointers and Memory Lifetime

- Memory passed via a pointer must remain alive throughout the native call.
- Do not close the arena while the C function is still using the segment.
- If C stores a pointer for use after returning, the Java memory must have a sufficiently long lifetime; do not use a short-lived confined arena.
- When a C function returns a pointer, Java typically receives a segment of size 0 and does not automatically know how long the memory region is or who is responsible for freeing it. Only create a larger segment when the exact size and lifetime are known from the native contract.
- If the return value's descriptor uses `ADDRESS.withTargetLayout(layout)`, the resulting segment is assigned a size according to `layout.byteSize()`. The target layout must still match the real memory region.
- If C allocates with `malloc`, it must be freed using the library's corresponding deallocation function, such as `free`; do not let Java close a memory region owned by C.
- Use `MemorySegment.NULL` only when the C API allows null pointers.

### Native Access Permission Must Be Enabled

Several FFM operations are restricted methods, including `Linker.downcallHandle`, `Linker.upcallStub`, `SymbolLookup.libraryLookup`, and `AddressLayout.withTargetLayout`. They can crash the JVM or cause memory corruption if the signature, address, or target layout is inaccurate.

Starting in JDK 24, the runtime warns by default when a module performs native access without permission enabled. Current documentation recommends explicitly enabling permission via `--enable-native-access`; in future releases, ungranted native access will be denied by default. Grant permission only to modules that actually need to call native code.

### Variadic C Functions

Variadic functions like `printf(const char *format, ...)` have special calling rules. FFM requires describing a specialized call form and supplying `Linker.Option.firstVariadicArg(index)`. Variadic arguments are also subject to C's default argument promotions; for example, `float` is promoted to `double`. Do not use a variadic function's descriptor as if it were a fixed-signature function.

## Choosing How to Pass Data

| Need | C | Java / FFM |
|---|---|---|
| Pass 32-bit integer | `int32_t` | `JAVA_INT`, carrier `int` |
| Pass 32-bit float | `float` | `JAVA_FLOAT`, carrier `float` |
| Pass 64-bit float | `double` | `JAVA_DOUBLE`, carrier `double` |
| Pass pointer to array | `float *` | `ADDRESS` and `MemorySegment` |
| Pass pointer to struct | `Point *` | `ADDRESS.withTargetLayout(POINT_LAYOUT)` |
| Pass struct by value | `Point` | `StructLayout` in `FunctionDescriptor` |
| Return struct by value | `Point` | Group layout and `SegmentAllocator` |
| Pass ABI-dependent type | `long`, `size_t` | `Linker.canonicalLayouts()` |

## References

- [JEP 454 – Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Foreign Function and Memory API – Oracle Java SE 27](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html)
- [Calling a C Library Function with the FFM API – Java SE 27](https://docs.oracle.com/en/java/javase/27/core/calling-c-library-function-foreign-function-and-memory-api.html)
- [Linker – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html)
- [FunctionDescriptor – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html)
- [SymbolLookup – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SymbolLookup.html)
- [ValueLayout – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [Restricted Methods – Oracle Java SE 27](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
