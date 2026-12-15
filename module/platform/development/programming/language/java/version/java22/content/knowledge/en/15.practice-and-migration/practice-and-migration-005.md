# FFM Exercise: Reading Binary Structures and Calling a Native Library Function

## Scope and Objectives

This practice exercise belongs to the **Practice and Migration** chapter of module **JAVA_VERSION_JAVA22**. You will read a sensor data packet using the Foreign Function & Memory API (FFM), transfer the data into a memory region suitable for C, and call a function in a native library to compute the average temperature.

FFM became a permanent API in Java 22, located in the `java.lang.foreign` package of `java.base`. This exercise uses that permanent API; the mechanisms practiced here remain present in [Java 27's FFM documentation](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html). You do not need to enable preview or add an incubator module. See also the [Java 22 FFM guide](https://docs.oracle.com/en/java/javase/22/core/foreign-function-and-memory-api.html).

After this lesson, you should be able to explain:

- How to describe the size, offset, byte order, and alignment of binary data.
- How to distinguish storage format from data representation according to the C library's ABI.
- How to use `SymbolLookup`, `FunctionDescriptor`, and `Linker` to create a downcall.
- Who owns memory regions, how long memory lives, and over what duration pointers are valid.
- How to distinguish data errors, linking errors, and error returns from the C function.

## 1. Scenario and Exercise Requirements

A device sends a data packet consisting of a header and a sequence of sensor records. Each record contains a sensor kind, a sensor ID, and a temperature. A C library provides a function that computes the average of a `double` array.

Processing flow to build:

```text
Little-endian byte packet, 7-byte records
                 |
                 v
Validate header, record count, length, and values
                 |
                 v
Reading instances in Java, temperature in °C
                 |
                 v
double array in native memory, per machine ABI
                 |
                 v
average_temperature(values, count, result)
                 |
                 v
Check return code and read result
```

The program must reject invalid packets before making a native call. The C function receives only decoded values; it does not directly receive packed records.

### Practice Prerequisites

- JDK 22 or later; `java` and `javac` must point to a matching version.
- A 64-bit machine with a standard C ABI on Windows, Linux, or macOS.
- A C compiler supporting C11. The native library must be built for the same OS and architecture as the running JVM.
- Run the commands below in a dedicated practice directory where you save `sensor.c` and `FfmSensorExercise.java`.

In this example, C `int` is 4 bytes and C `double` is 8 bytes, using the standard binary representations on those platforms. The C code checks several of these assumptions at compile time.

## 2. Binary Packet Specification

### 2.1. 8-Byte Header

| Offset | Bytes | Field | Rule |
| --- | ---: | --- | --- |
| 0 | 4 | `magic` | Four ASCII bytes `FFM1`: `46 46 4D 31`. |
| 4 | 2 | `version` | Unsigned integer, little-endian; valid value is 1. |
| 6 | 2 | `count` | Unsigned integer, little-endian; from 1 to 65,535. |

### 2.2. Each Record Is 7 Bytes, Without Padding

Offsets in the table are relative to the start of each record.

| Offset | Bytes | Field | Rule |
| --- | ---: | --- | --- |
| 0 | 1 | `kind` | Unsigned integer; this exercise accepts only 1. |
| 1 | 4 | `sensorId` | 32-bit unsigned integer, little-endian. |
| 5 | 2 | `temperatureTenths` | 16-bit signed integer, little-endian; units of 0.1 °C. |

The temperature range in this exercise is -40.0 °C to 125.0 °C, meaning stored values from `-400` to `1250`. The sensor ID is stored in Java using `long` to represent the full `uint32` range.

A valid packet has exact byte length:

```text
8 + count × 7 bytes
```

Trailing extra bytes are not accepted. This is a rule of the exercise format; if a real protocol allows extensions or concatenated packets, the parser must have a different contract.

### 2.3. Sample Data You Can Verify by Hand

```text
46 46 4D 31 01 00 03 00
01 E9 03 00 00 EB 00
01 EA 03 00 00 CE FF
01 EB 03 00 00 36 01
```

| Record | sensorId | Stored Value | Temperature |
| --- | ---: | ---: | ---: |
| 1 | 1001 | 235 | 23.5 °C |
| 2 | 1002 | -50 | -5.0 °C |
| 3 | 1003 | 310 | 31.0 °C |

The packet is 29 bytes. The expected average is `16.5` °C.

Bytes `CE FF` are decoded as signed `short` `-50`. Do not convert the temperature field to an unsigned number; only `version`, `count`, and `sensorId` require unsigned widening.

## 3. Describing a Layout Matching the Format

A `ValueLayout` carries the Java carrier type used for access, size, alignment, and byte order. Default Java layouts use native machine byte order. For a format specified as little-endian, specify it explicitly rather than relying on the development machine. See [ValueLayout](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/ValueLayout.html).

Core part of the record layout:

```java
ValueLayout.OfInt leInt =
        ValueLayout.JAVA_INT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);
ValueLayout.OfShort leShort =
        ValueLayout.JAVA_SHORT_UNALIGNED.withOrder(ByteOrder.LITTLE_ENDIAN);

StructLayout recordLayout = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        leInt.withName("sensorId"),
        leShort.withName("temperatureTenths")
);
```

Here `sensorId` starts at offset 1, so it requires a layout with alignment 1. The temperature field also uses alignment 1 because records are packed and the stride between records is 7 bytes.

`MemoryLayout.structLayout` does not automatically insert padding to mimic a C compiler. If you use a layout requiring 4-byte alignment for a field at offset 1, struct layout creation can be rejected. Lowering the alignment of the whole struct afterward does not fix member alignments. This rule is documented in [MemoryLayout.structLayout](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemoryLayout.html#structLayout(java.lang.foreign.MemoryLayout...)).

The wire/file format is dictated by the protocol specification. A C `struct` with similar fields might have different padding and size. Therefore, this exercise decodes the data first and allocates a separate `double` array for the C function.

## 4. Contract of the Native Function

The library exports one C function:

```c
int average_temperature(const double *values, int count, double *result);
```

Specific contract:

| Component | Meaning |
| --- | --- |
| `values` | Points to at least `count` contiguous, properly aligned `double` elements. |
| `count` | Number of elements; must be greater than 0. |
| `result` | Points to a writable region large enough for one `double`. |
| Return value `0` | Success; `*result` contains the average. |
| Return value `-1` | Either pointer is NULL or `count <= 0`; do not use the output value. |
| Pointer lifetime | Valid only for the duration of the call; the library does not retain pointers for later use. |
| Ownership | Java allocates and frees; the C function does not call `free`. |

NULL and `count` checks in C cannot verify the actual buffer size. The caller must still ensure enough elements are allocated. Once a pointer is passed into C, reads/writes inside C do not become bounds-checked `MemorySegment` operations.

### 4.1. Complete C Code: sensor.c

```c
#include <stddef.h>
#include <limits.h>
#include <float.h>

#if defined(_WIN32)
#define SENSOR_API __declspec(dllexport)
#else
#define SENSOR_API __attribute__((visibility("default")))
#endif

_Static_assert(CHAR_BIT == 8, "This exercise requires 8-bit bytes");
_Static_assert(sizeof(int) == 4, "This exercise requires 32-bit int");
_Static_assert(sizeof(double) == 8, "This exercise requires 64-bit double");
_Static_assert(FLT_RADIX == 2 && DBL_MANT_DIG == 53,
               "This exercise requires binary double precision");

SENSOR_API int average_temperature(
        const double *values,
        int count,
        double *result) {
    if (values == NULL || result == NULL || count <= 0) {
        return -1;
    }

    double sum = 0.0;
    for (int i = 0; i < count; i++) {
        sum += values[i];
    }

    *result = sum / count;
    return 0;
}
```

The function is kept brief to focus on linking mechanics and memory lifetimes. In a real system, the value of calling C comes from an existing library or algorithm; a simple average like this could also be written directly in Java.

### 4.2. Compiling the Library

**Windows, using MSVC:** open a developer terminal configured for the x64 toolchain with the required C/C++ components installed.

```powershell
cl /nologo /std:c11 /TC /O2 /W4 /LD sensor.c /link /OUT:sensor.dll
```

The `.c` file is compiled as C; `/std:c11` enables `_Static_assert`. See [MSVC language standard reference](https://learn.microsoft.com/en-us/cpp/build/reference/std-specify-language-standard-version) and [exporting functions from a DLL](https://learn.microsoft.com/en-us/cpp/build/reference/dll-build-a-dll?view=msvc-170).

**Linux, using GCC:**

```bash
gcc -std=c11 -O2 -Wall -Wextra -fPIC -shared sensor.c -o libsensor.so
```

`-fPIC` generates position-independent code for shared libraries. See [GCC: Code Generation Options](https://gcc.gnu.org/onlinedocs/gcc/Code-Gen-Options.html) and [GCC: Link Options](https://gcc.gnu.org/onlinedocs/gcc/Link-Options.html).

**macOS, using Apple Clang:**

```bash
clang -std=c11 -O2 -Wall -Wextra -dynamiclib sensor.c -o libsensor.dylib
```

Choose a build architecture matching the JVM, especially on machines that can run both ARM64 and x64 environments. How the Clang driver handles Darwin dynamic libraries is shown in [LLVM's Darwin toolchain source](https://github.com/llvm/llvm-project/blob/main/clang/lib/Driver/ToolChains/Darwin.cpp).

## 5. From C Signature to Java Downcall

### 5.1. FunctionDescriptor

Under the stated ABI assumptions, the function descriptor is:

```java
FunctionDescriptor descriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,  // return value: int
        ValueLayout.ADDRESS,   // const double *values
        ValueLayout.JAVA_INT,  // int count
        ValueLayout.ADDRESS    // double *result
);
```

The first argument to `FunctionDescriptor.of` is the return layout. Remaining arguments are parameter layouts in exact order. For a C function returning `void`, use `FunctionDescriptor.ofVoid`. See [FunctionDescriptor](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html).

This descriptor yields the Java invocation type:

```text
(MemorySegment, int, MemorySegment) -> int
```

The `const` qualifier on the C parameter is not enforced by the descriptor itself. That part of the contract must be honored by the C code.

If you change libraries, verify the actual header and ABI. C `long` does not have the same size across all operating systems; do not blindly map every C integer type to `JAVA_LONG`. `Linker.canonicalLayouts()` lets you look up standard ABI layouts for types like `int`, `long`, `double`, and `size_t`. See [Linker: describing C signatures](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html).

### 5.2. SymbolLookup and MethodHandle

```java
SymbolLookup symbols = SymbolLookup.libraryLookup(libraryPath, arena);
MemorySegment symbol = symbols.find("average_temperature")
        .orElseThrow(() -> new IllegalStateException("Missing symbol"));
MethodHandle average = Linker.nativeLinker()
        .downcallHandle(symbol, descriptor);
```

Using an absolute path makes clear which library is loaded. `libraryLookup(Path, Arena)` ties the lifetime of the lookup and loaded library to the passed arena. Do not keep the handle for invocation after that arena closes. See [SymbolLookup](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/SymbolLookup.html).

`invokeExact` requires argument and return types at the call site to match the handle's type exactly:

```java
int status = (int) average.invokeExact(values, count, result);
```

Here `values` and `result` are typed as `MemorySegment`, `count` as `int`, and the return value is cast to `int`. Changing `count` to `long` or omitting the return value cast can trigger `WrongMethodTypeException`. See [MethodHandle.invokeExact](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/invoke/MethodHandle.html#invokeExact(java.lang.Object...)).

## 6. Complete Java Code

Save the following as `FfmSensorExercise.java`.

The code supports two ways of receiving data: using the built-in sample packet if only the library path is passed, or reading a binary file if a file path is passed as the second argument.

```java
import java.io.IOException;
import java.io.InputStream;
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;
import static java.lang.foreign.ValueLayout.ADDRESS;
import static java.lang.foreign.ValueLayout.JAVA_BYTE;
import static java.lang.foreign.ValueLayout.JAVA_DOUBLE;
import static java.lang.foreign.ValueLayout.JAVA_INT;

public final class FfmSensorExercise {
    private static final ValueLayout.OfShort LE_I16 =
            ValueLayout.JAVA_SHORT_UNALIGNED
                    .withOrder(ByteOrder.LITTLE_ENDIAN);
    private static final ValueLayout.OfInt LE_I32 =
            ValueLayout.JAVA_INT_UNALIGNED
                    .withOrder(ByteOrder.LITTLE_ENDIAN);

    private static final StructLayout HEADER = MemoryLayout.structLayout(
            MemoryLayout.sequenceLayout(4, JAVA_BYTE).withName("magic"),
            LE_I16.withName("version"),
            LE_I16.withName("count")
    );

    private static final StructLayout RECORD = MemoryLayout.structLayout(
            JAVA_BYTE.withName("kind"),
            LE_I32.withName("sensorId"),
            LE_I16.withName("temperatureTenths")
    );

    private static final long VERSION_OFFSET =
            HEADER.byteOffset(groupElement("version"));
    private static final long COUNT_OFFSET =
            HEADER.byteOffset(groupElement("count"));
    private static final long KIND_OFFSET =
            RECORD.byteOffset(groupElement("kind"));
    private static final long ID_OFFSET =
            RECORD.byteOffset(groupElement("sensorId"));
    private static final long TEMPERATURE_OFFSET =
            RECORD.byteOffset(groupElement("temperatureTenths"));

    // 8 + 65_535 * 7; limit of the specified format.
    private static final int MAX_PACKET_BYTES = Math.toIntExact(
            HEADER.byteSize() + 65_535L * RECORD.byteSize()
    );

    private record Reading(long sensorId, double celsius) {}

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    private static byte[] samplePacket() {
        return HexFormat.of().parseHex(
                "46464D3101000300"
                + "01E9030000EB00"
                + "01EA030000CEFF"
                + "01EB0300003601"
        );
    }

    private static byte[] readPacket(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            byte[] bytes = input.readNBytes(MAX_PACKET_BYTES + 1);
            require(bytes.length <= MAX_PACKET_BYTES,
                    "Packet exceeds format size limit");
            return bytes;
        }
    }

    private static List<Reading> decode(MemorySegment packet) {
        require(packet.byteSize() >= HEADER.byteSize(), "Truncated header");

        require(packet.get(JAVA_BYTE, 0) == (byte) 'F'
                && packet.get(JAVA_BYTE, 1) == (byte) 'F'
                && packet.get(JAVA_BYTE, 2) == (byte) 'M'
                && packet.get(JAVA_BYTE, 3) == (byte) '1',
                "Invalid magic");

        int version = Short.toUnsignedInt(
                packet.get(LE_I16, VERSION_OFFSET));
        require(version == 1, "Unsupported version: " + version);

        int count = Short.toUnsignedInt(
                packet.get(LE_I16, COUNT_OFFSET));
        require(count > 0, "Empty packet is not supported");

        long expectedBytes = Math.addExact(
                HEADER.byteSize(),
                Math.multiplyExact((long) count, RECORD.byteSize())
        );
        require(packet.byteSize() == expectedBytes,
                "Packet size does not match record count");

        List<Reading> readings = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            long offset = HEADER.byteSize() + (long) i * RECORD.byteSize();
            MemorySegment record = packet.asSlice(offset, RECORD.byteSize());

            int kind = Byte.toUnsignedInt(record.get(JAVA_BYTE, KIND_OFFSET));
            require(kind == 1, "Unsupported kind at record " + i);

            long sensorId = Integer.toUnsignedLong(
                    record.get(LE_I32, ID_OFFSET));
            short tenths = record.get(LE_I16, TEMPERATURE_OFFSET);
            require(tenths >= -400 && tenths <= 1250,
                    "Temperature out of range at record " + i);

            readings.add(new Reading(sensorId, tenths / 10.0));
        }
        return List.copyOf(readings);
    }

    private static double averageInJava(List<Reading> readings) {
        double sum = 0.0;
        for (Reading reading : readings) {
            sum += reading.celsius();
        }
        return sum / readings.size();
    }

    private static double averageInNative(
            Path libraryPath, List<Reading> readings) throws Throwable {
        int count = readings.size();
        require(count > 0 && count <= 65_535, "Invalid count");

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup symbols = SymbolLookup.libraryLookup(libraryPath, arena);
            MemorySegment symbol = symbols.find("average_temperature")
                    .orElseThrow(() -> new IllegalStateException(
                            "Missing native symbol: average_temperature"));

            FunctionDescriptor descriptor = FunctionDescriptor.of(
                    JAVA_INT, ADDRESS, JAVA_INT, ADDRESS);
            MethodHandle average = Linker.nativeLinker()
                    .downcallHandle(symbol, descriptor);

            // Native byte order and alignment appropriate for double.
            MemorySegment values = arena.allocate(JAVA_DOUBLE, count);
            MemorySegment result = arena.allocate(JAVA_DOUBLE);

            for (int i = 0; i < count; i++) {
                values.setAtIndex(JAVA_DOUBLE, i, readings.get(i).celsius());
            }

            int status = (int) average.invokeExact(values, count, result);
            if (status != 0) {
                throw new IllegalStateException(
                        "average_temperature returned status " + status);
            }

            double mean = result.get(JAVA_DOUBLE, 0);
            if (!Double.isFinite(mean)) {
                throw new IllegalStateException("Native result is not finite");
            }
            return mean;
        }
    }

    public static void main(String[] args) throws Throwable {
        require(args.length == 1 || args.length == 2,
                "Usage: java FfmSensorExercise <native-library> [packet-file]");

        Path libraryPath = Path.of(args[0]).toAbsolutePath().normalize();
        require(Files.isRegularFile(libraryPath),
                "Native library does not exist: " + libraryPath);

        byte[] bytes = args.length == 2
                ? readPacket(Path.of(args[1]))
                : samplePacket();

        List<Reading> readings = decode(MemorySegment.ofArray(bytes));

        for (Reading reading : readings) {
            System.out.printf(Locale.ROOT, "sensor=%d temperature=%.1f C%n",
                    reading.sensorId(), reading.celsius());
        }

        double javaMean = averageInJava(readings);
        double nativeMean = averageInNative(libraryPath, readings);

        // Exercise comparison threshold, in degrees Celsius.
        if (Math.abs(nativeMean - javaMean) > 1e-9) {
            throw new IllegalStateException(
                    "Native mean differs from Java baseline");
        }

        System.out.printf(Locale.ROOT, "javaMean=%.6f C%n", javaMean);
        System.out.printf(Locale.ROOT, "nativeMean=%.6f C%n", nativeMean);
    }
}
```

### 6.1. Why Check the Length Before the Loop?

A header may declare `count = 3` while only enough bytes remain for two records. Checking the size formula upfront produces a clear protocol error before accessing individual fields.

The calculations use `long` and `Math.addExact`/`Math.multiplyExact` to preserve overflow-safe arithmetic intent if the formula is later extended. In the current format, `uint16` caps the maximum packet size at 458,753 bytes.

`readPacket` reads at most the limit plus one byte to detect oversized files. This avoids loading an unbounded file into an array before the parser gets a chance to inspect the header.

### 6.2. Why Use asSlice?

Each slice has the exact size of one record. Consequently, field offsets are always computed relative to the start of the record rather than mixing packet offsets, record offsets, and field offsets.

`asSlice` creates a view sharing the same underlying memory; it does not copy data. Accessors perform bounds checks against the sliced segment. See [MemorySegment](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html).

If a field offset changes later, update the layout and obtain offsets via `byteOffset`; avoid maintaining a separate set of arithmetic constants disconnected from the specification.

### 6.3. Why Does the Array Passed to C Use JAVA_DOUBLE?

Data on the wire is always little-endian, whereas values read by C via `double *` must be stored in the native representation of the running machine. These two representation layers serve different purposes.

After decoding temperatures into `double`, the program uses `arena.allocate(JAVA_DOUBLE, count)` to allocate the array with size and alignment derived from the layout. Allocating the single output slot uses `arena.allocate(JAVA_DOUBLE)`. See [SegmentAllocator.allocate](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/SegmentAllocator.html#allocate(java.lang.foreign.MemoryLayout,long)).

The initial byte array is wrapped with `MemorySegment.ofArray` for reading in Java. For typical downcalls used here, pointer arguments are allocated as separate native segments.

### 6.4. Why Read result Before the Arena Closes?

`Arena.ofConfined()` suits synchronous calls on a single thread. When the arena closes, memory regions allocated by it become invalid. Returning the already-read `double` value lets the result live independently of native memory. See [Arena](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html).

Do not change it to return the `result` segment and read it outside the `try`. Similarly, do not retain `values`, function addresses, or handles for use after the lifetime block ends.

The fact that the C function does not retain pointers is an essential part of the design. If a real API uses pointers asynchronously, you must manage the arena according to the work's lifetime and wait until native code stops using them before closing.

## 7. Compiling and Running the Program

Compile the Java source:

```text
javac --release 22 FfmSensorExercise.java
```

This checks the source code against the Java 22 API when using a JDK that supports that target. Do not pass preview flags.

**Windows:**

```powershell
java --enable-native-access=ALL-UNNAMED -cp . FfmSensorExercise ".\sensor.dll"
```

**Linux:**

```bash
java --enable-native-access=ALL-UNNAMED -cp . FfmSensorExercise ./libsensor.so
```

**macOS:**

```bash
java --enable-native-access=ALL-UNNAMED -cp . FfmSensorExercise ./libsensor.dylib
```

`ALL-UNNAMED` applies to examples running on the classpath. For modularized applications, grant native access to the exact module calling restricted methods, such as `--enable-native-access=com.example.sensor`.

Loading a library and creating a downcall are restricted operations. The Linker cannot automatically verify whether a descriptor matches the symbol signature in the library. Native access configuration must accompany a valid ABI contract; enabling permission does not replace verifying signatures. See [modern Java's restricted methods guide](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html).

Expected output for the sample packet:

```text
sensor=1001 temperature=23.5 C
sensor=1002 temperature=-5.0 C
sensor=1003 temperature=31.0 C
javaMean=16.500000 C
nativeMean=16.500000 C
```

`Locale.ROOT` keeps decimal points formatted with a dot across machines with different locale settings.

The program also cross-checks the result against a Java calculation over the same temperature sequence. The `1e-9` °C threshold is an exercise criterion; the sensor data itself only has 0.1 °C resolution. When changing algorithms or data ranges, redefine the numerical tolerance per application requirements.

## 8. Running with an Actual Binary File

To generate the exact sample data on Windows, use PowerShell:

```powershell
[byte[]] $packetBytes = @(
    0x46, 0x46, 0x4D, 0x31, 0x01, 0x00, 0x03, 0x00,
    0x01, 0xE9, 0x03, 0x00, 0x00, 0xEB, 0x00,
    0x01, 0xEA, 0x03, 0x00, 0x00, 0xCE, 0xFF,
    0x01, 0xEB, 0x03, 0x00, 0x00, 0x36, 0x01
)
$packetPath = Join-Path (Get-Location) 'sample.bin'
[System.IO.File]::WriteAllBytes($packetPath, $packetBytes)
```

Then run:

```powershell
java --enable-native-access=ALL-UNNAMED -cp . FfmSensorExercise ".\sensor.dll" ".\sample.bin"
```

On other operating systems, create `sample.bin` with a binary-writing tool and pass its path as the second argument. Do not save a hex character string as a text file: 29 bytes of binary data and a text string representing hex are two different things.

In the example, file data is read into a bounded array and accessed via a segment. When larger files must be handled, explore `FileChannel.map(..., Arena)`; then the mapping lifetime and the possibility of concurrent file modification become part of the design.

## 9. Scenarios to Verify Yourself

The scenarios below help you validate your solution's contract while practicing.

| Modification | Expected Observation |
| --- | --- |
| Keep sample packet intact | Reads three records and produces mean 16.5 °C. |
| Keep only the first 7 bytes | Rejected due to truncated header. |
| Change first byte from `46` to `00` | Rejected due to invalid magic. |
| Change version from `01 00` to `02 00` | Rejected due to unsupported version. |
| Change count from `03 00` to `00 00` | Rejected as empty packet per exercise rule. |
| Set count to 4 while keeping 29 bytes | Rejected due to length mismatch. |
| Remove the last byte of the packet | Rejected as truncated packet. |
| Append one byte to the packet | Rejected due to trailing byte. |
| Change the first `kind` to 2 | Rejected due to unsupported sensor kind. |
| Change temperature to `E3 04`, i.e., 1251 | Rejected because it exceeds 125.0 °C. |
| Change the first sensorId to `FF FF FF FF` | Prints ID 4294967295, not -1. |
| Change symbol name in Java | Reports missing symbol without calling native code. |

Specifically to test the C error code, you can try a memory-valid call while passing `count = 0`. The return value must be `-1`, and Java must not read the result slot. Do not pass a count exceeding the buffer size to trigger an error: the C function here has no information to detect that on its own.

To observe arena lifetimes, allocate a small segment inside a `try (Arena ...)`, close the arena, and call `get` from Java; the access will fail because the segment is no longer valid. That experiment differs from retaining a pointer in C and dereferencing it after the memory has been freed.

## 10. Diagnosing Errors at the Right Layer

| Symptom | Where to Check |
| --- | --- |
| Cannot compile `java.lang.foreign` | JDK version and target config; example requires the permanent API from 22+. |
| C compiler not found | Toolchain environment; on Windows, use a properly configured developer terminal. |
| Library fails to load even though file exists | Architecture, library format, dependent libraries, and access permissions. |
| `average_temperature` symbol not found | Export name; whether compiled as C and whether the function was exported. |
| Nonsensical temperatures or record counts | Byte order, field offsets, and signed vs. unsigned handling. |
| Alignment error when describing or reading records | Whether member layouts fit 7-byte packed records. |
| `WrongMethodTypeException` | Types at `invokeExact`, including the return type and the type of `count`. |
| Native access warning or error | Whether launcher options granted permission to the right module or classpath. |
| Access to segment fails after closing | Arena scope and where the result is read. |
| C function returns `-1` | Error condition specified in the function, not a symbol lookup error. |
| Severe JVM crash during C call | Verify signature, ABI, buffer sizes, and pointer lifetimes. |

Keeping parser error messages separate from library errors speeds up root-cause identification. Do not catch all errors and return a default average of `0.0`, since `0.0` can also be a valid temperature reading.

The sample code uses `throws Throwable` to directly reflect `MethodHandle.invokeExact`'s signature. In production applications, wrap downcalls behind a layer with a clear error contract, preserving the root cause and managing arenas at an appropriate scope.

## 11. Guided Extension Exercises

1. **Encapsulate the parser:** refactor `decode` into a component that accepts a segment and returns Java data independent of the input memory region. Keep validation before the native call.

2. **Support version 2:** add a new field to the record and build a separate layout per version. Do not change the size of version 1 records while old data must still be read.

3. **Reuse the library:** separate the arena managing the library from the per-buffer arena. The library arena must outlive all calls using its handles; the per-request arena can close once the synchronous call completes.

4. **Describe a real C struct:** write a C function exposing `sizeof`, `_Alignof`, and `offsetof` for the target struct, then reconcile the Java layout. This shifts from a fixed storage format to an ABI problem; padding must be verified per compiler and platform.

5. **Enforce application resource limits:** beyond format limits, define a maximum record count appropriate for the service. Validate early in the flow and return a meaningful error when exceeded.

The finished deliverables of this exercise should include the data specification, a validating parser, a C library with a clear contract, a signature-matching descriptor, calls running within valid arena lifetimes, and numerical results verified against the sample data.
