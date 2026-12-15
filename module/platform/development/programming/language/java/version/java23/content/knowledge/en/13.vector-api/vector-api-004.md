# Lane, Element Type, VectorSpecies, and VectorShape

In the Vector API, a vector is a sequence with a fixed number of elements. Each element sits at a position called a *lane*. All lanes in the same vector have the same primitive type. The lane count is not chosen independently: it is determined by the element type and the vector size.

The two concepts describing vector format are `VectorShape` and `VectorSpecies`:

- `VectorShape` describes the overall size of the vector in bits, such as 128 or 256 bits.
- `VectorSpecies<E>` combines the element type (`ETYPE`) with a shape, thereby determining the lane count and concrete vector type.

Core relationship:

\[
\text{lane count} = \frac{\text{vector bit size}}{\text{element bit size}}
\]

Thus, a 128-bit vector has 4 `int` lanes but 16 `byte` lanes. Choosing the right species is the first step so that vector operations share the same shape and run portably across different platforms.

## Current Vector API status

The Vector API has been developed as an incubator across multiple versions:

| Version | JEP | Status |
|---|---|---|
| Java 16 | JEP 338 | First Incubator |
| Java 17 | JEP 414 | Second Incubator |
| Java 18 | JEP 417 | Third Incubator |
| Java 19 | JEP 426 | Fourth Incubator |
| Java 20 | JEP 438 | Fifth Incubator |
| Java 21 | JEP 448 | Sixth Incubator |
| Java 22 | JEP 460 | Seventh Incubator |
| Java 23 | JEP 469 | Eighth Incubator |
| Java 24 | JEP 489 | Ninth Incubator |
| Java 25 | JEP 508 | Tenth Incubator |
| Java 26 | JEP 529 | Eleventh Incubator |
| Java 27 | JEP 537 | Twelfth Incubator |

As of November 29, 2026, JDK 27 is the latest GA release. The Vector API remains an incubator module `jdk.incubator.vector`, not yet a stable Java SE API. The API may change or be removed in future JDK releases. JEP 537 continues incubating the API in Java 27 without major changes compared to the previous round.

The Vector API is an incubator API, not a preview feature. You must add the `jdk.incubator.vector` module when compiling and running; `--enable-preview` is not needed merely for using the Vector API.

In JDK 27, the supported lane types are `byte`, `short`, `int`, `long`, `float`, and `double`. `boolean` and `char` are not Vector API `ETYPE`s. JEP 548 proposes the thirteenth incubator round for JDK 28, which includes a direction to add `Float16` vectors; do not treat this type as a capability of the JDK 27 baseline.

## Lane and element type (ETYPE)

A *lane* is a data slot in a vector. Lanes are numbered from `0` to `length() - 1`. Each lane holds a primitive value, not a boxed wrapper object.

The Vector API has six specialized vector types corresponding to the six `ETYPE`s:

| ETYPE | Vector class | Size of one lane |
|---|---|---:|
| `byte` | `ByteVector` | 8 bits |
| `short` | `ShortVector` | 16 bits |
| `int` | `IntVector` | 32 bits |
| `long` | `LongVector` | 64 bits |
| `float` | `FloatVector` | 32 bits |
| `double` | `DoubleVector` | 64 bits |

For example, `Vector<Integer>` has `ETYPE` `int`: the generic parameter `Integer` is the boxed type used in Java signatures, while the data in each lane is a primitive `int` value. Similarly, `Vector<Double>` holds `double` lanes.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

System.out.println(species.elementType()); // int
System.out.println(species.elementSize()); // 32
```

`elementSize()` returns the size of a single lane in bits. It is not the size of the entire vector.

## VectorShape: overall vector size

`VectorShape` is an enum describing vector format/size in bits. JDK 27 defines these shapes:

| Shape | Size |
|---|---:|
| `S_64_BIT` | 64 bits |
| `S_128_BIT` | 128 bits |
| `S_256_BIT` | 256 bits |
| `S_512_BIT` | 512 bits |
| `S_Max_BIT` | Largest shape supported on the current platform |

`vectorBitSize()` returns the bit count of the shape. `S_Max_BIT` does not represent a fixed number across all machines; the actual size depends on the running platform.

Not every platform supports every shape. One machine may support 128 bits but not 512 bits; another platform may support more shapes. Therefore, code that hard-codes `S_512_BIT` may fail to run or perform poorly on some systems.

A shape is also not the name of a CPU instruction set. For example, a 256-bit shape does not guarantee every operation maps to a single 256-bit instruction; the JVM and runtime decide how to implement it on supported hardware.

## Calculating lane count from element size and shape

The lane count is determined by dividing the total shape bit count by the bit count of one element:

\[
VLENGTH = \frac{VSHAPE\_BITS}{ETYPE\_BITS}
\]

Example with a 128-bit shape:

| Element type | Bits per lane | Lanes in 128 bits |
|---|---:|---:|
| `byte` | 8 | 16 |
| `short` | 16 | 8 |
| `int` | 32 | 4 |
| `long` | 64 | 2 |
| `float` | 32 | 4 |
| `double` | 64 | 2 |

The table below shows lane counts across fixed-size shapes. This is the calculation for the corresponding shape/`ETYPE` combination; it does not mean every platform supports every combination.

| Shape | `byte` | `short` | `int` | `long` | `float` | `double` |
|---:|---:|---:|---:|---:|---:|---:|
| 64-bit | 8 | 4 | 2 | 1 | 2 | 1 |
| 128-bit | 16 | 8 | 4 | 2 | 4 | 2 |
| 256-bit | 32 | 16 | 8 | 4 | 8 | 4 |
| 512-bit | 64 | 32 | 16 | 8 | 16 | 8 |

When the shape stays fixed, the smaller the lane type, the more lanes the vector holds. For instance, a 256-bit `ByteVector` has 32 lanes, whereas a 256-bit `LongVector` has 4 lanes.

## VectorSpecies: combining ETYPE and shape

`VectorSpecies<E>` represents a unique combination of element type and shape. Every vector with the same `ETYPE` and shape belongs to the same species. A species defines:

- Primitive element type (`elementType()`).
- Size of each lane (`elementSize()`).
- Shape (`vectorShape()`).
- Lane count (`length()`).
- Total vector size (`vectorBitSize()` and `vectorByteSize()`).
- Concrete vector class (`vectorType()`) and corresponding mask type (`maskType()`).

A helpful mental model:

```text
ETYPE + VectorShape
       |
       v
 VectorSpecies<E>
       |
       +-- elementSize()
       +-- vectorShape()
       +-- length()
       +-- vectorBitSize()
       +-- vectorByteSize()
       +-- vectorType()
```

For example, an `IntVector` with a 128-bit shape and a `FloatVector` with a 128-bit shape have the same lane count (4), yet they are two distinct species because their `ETYPE` differs.

### Species query APIs

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> ints = IntVector.SPECIES_PREFERRED;

System.out.println("element type = " + ints.elementType());
System.out.println("element bits = " + ints.elementSize());
System.out.println("shape        = " + ints.vectorShape());
System.out.println("vector bits  = " + ints.vectorBitSize());
System.out.println("vector bytes = " + ints.vectorByteSize());
System.out.println("lanes        = " + ints.length());
System.out.println("vector class = " + ints.vectorType().getSimpleName());
```

`toString()` on a species has the form `Species[ETYPE, VLENGTH, SHAPE]`, which is useful when logging for diagnostics:

```java
System.out.println(ints);
// Illustrative example: Species[int, 8, S_256_BIT]
```

Specific values depend on the platform; do not rely on a log example to assume another machine has the same lane count.

### Creating a species for a specific element type and shape

When an algorithm genuinely requires a specific shape, you can use `VectorSpecies.of()`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorShape;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> int128 =
        VectorSpecies.of(int.class, VectorShape.S_128_BIT);

System.out.println(int128.length()); // 4 lanes if this species is supported
```

`int.class` is the class token for `ETYPE` `int`. `VectorSpecies.of()` throws `IllegalArgumentException` if the platform does not support that element type and shape combination. Do not use a fixed shape if the program must run across diverse CPUs without checking support.

## Choosing a portable species: preferred and largest

The Vector API offers two ways to choose a shape based on platform capabilities:

| API | Meaning | When to use |
|---|---|---|
| `VectorShape.preferredShape()` | Common preferred shape across all lane types | When a consistent shape is needed across multiple `ETYPE`s |
| `VectorSpecies.ofPreferred(etype)` | Preferred species for `ETYPE`, using the common preferred shape | Default portable choice for most algorithms |
| `VectorShape.largestShapeFor(etype)` | Largest shape supported by the platform for a specific `ETYPE` | When optimizing a single lane type and not converting/reinterpreting to another type |
| `VectorSpecies.ofLargestShape(etype)` | Largest species for a specific `ETYPE` | Similar to `largestShapeFor`, returned as a species |
| `VectorSpecies.of(etype, shape)` | Species for a specified shape | When the algorithm requires a specific shape and support has been verified |

`VectorSpecies.ofPreferred(int.class)` is equivalent to `VectorSpecies.of(int.class, VectorShape.preferredShape())`. The preferred shape is selected under the constraint of supporting all lane sizes from `byte` through `double`; thus, preferred species of different element types share the same vector bit size.

Conversely, `ofLargestShape(int.class)` may select a larger shape than the common preferred shape if the platform supports that large shape for `int`. That shape might not support other lane types, so algorithms that reinterpret across multiple `ETYPE`s are more portable when using preferred species.

### Using `SPECIES_PREFERRED` constants

Each specialized vector class provides species constants:

```java
ByteVector.SPECIES_PREFERRED
ShortVector.SPECIES_PREFERRED
IntVector.SPECIES_PREFERRED
LongVector.SPECIES_PREFERRED
FloatVector.SPECIES_PREFERRED
DoubleVector.SPECIES_PREFERRED
```

This is usually the most concise approach when the `ETYPE` is already known. The vector classes also define `SPECIES_64`, `SPECIES_128`, `SPECIES_256`, `SPECIES_512`, and `SPECIES_MAX` accordingly; fixed species should be used only after considering platform support.

The Javadoc recommends keeping species in local variables, parameters, or `static final` fields. Storing species in other ordinary fields or in arrays may incur performance overhead.

## Changing a species's ETYPE or shape

You can derive another species from an existing species:

```java
VectorSpecies<Integer> ints = IntVector.SPECIES_PREFERRED;

VectorSpecies<Float> floats = ints.withLanes(float.class);
VectorSpecies<Integer> anotherShape = ints.withShape(VectorShape.S_128_BIT);
```

- `withLanes(float.class)` keeps the same shape and changes the lane type to `float`.
- `withShape(S_128_BIT)` keeps the same lane type and changes the shape to 128 bits.

Both methods may throw `IllegalArgumentException` if the new combination is unsupported on the platform. Creating a new species does not automatically convert an existing vector; to transform vector data, use operations designed for conversion or reinterpretation.

## Vector operations require the same species

Lane-wise operations such as `add()`, `mul()`, or `compare()` pair lanes at the same position. By default, input vectors must have the same `VSHAPE` and `VLENGTH`—that is, the same species. If shapes or lane counts differ, corresponding lane-by-lane operations cannot be performed directly.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

IntVector left = IntVector.broadcast(species, 10);
IntVector right = IntVector.broadcast(species, 20);
IntVector sum = left.add(right);
```

`left`, `right`, and `sum` all have the same species. Each lane of `sum` equals `30`. When using multiple vectors as inputs to an operation, create them from the same species or validate with `check()` when explicit verification is needed.

Some operations are explicitly documented as shape-changing, such as conversion or reinterpretation. Those operations require specifying a target species and may require selecting a data slice (`part`) if the lane count changes. Do not assume every type conversion preserves the lane count.

## Example: inspecting species across element types

```java
import jdk.incubator.vector.ByteVector;
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.ShortVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesOverview {
    static void print(String label, VectorSpecies<?> species) {
        System.out.printf(
                "%-7s elementBits=%2d vectorBits=%3d lanes=%2d shape=%s%n",
                label,
                species.elementSize(),
                species.vectorBitSize(),
                species.length(),
                species.vectorShape()
        );
    }

    public static void main(String[] args) {
        print("byte", ByteVector.SPECIES_PREFERRED);
        print("short", ShortVector.SPECIES_PREFERRED);
        print("int", IntVector.SPECIES_PREFERRED);
        print("long", LongVector.SPECIES_PREFERRED);
        print("float", FloatVector.SPECIES_PREFERRED);
        print("double", DoubleVector.SPECIES_PREFERRED);
    }
}
```

On the same platform, the six preferred species share the same `vectorBitSize()` and `vectorShape()`, while `length()` varies with `elementSize()`. Specific output depends on the running JDK, CPU, and runtime.

## Common misconceptions

| Misconception | Reality | How to remember |
|---|---|---|
| A lane is a thread or CPU core | A lane is a data slot inside a vector | One vector has many lanes; it does not mean spawning multiple threads |
| Shape determines the data type | Shape only describes the overall size | Both `ETYPE` and shape are needed to define a species |
| Same shape means same species | `ETYPE` must also match | 128-bit `IntVector` and `FloatVector` are two distinct species |
| 256-bit vectors always run on every CPU | Not every platform supports every shape | Use preferred species for portability |
| `SPECIES_MAX` is always the best choice | The largest shape per `ETYPE` may not fit conversion/reinterpretation to other lane types | Prefer `SPECIES_PREFERRED` for multi-type algorithms |
| Lane count is fixed by data type | Lane count also depends on shape | Computed as `vectorBitSize() / elementSize()` |
| `Vector<Integer>` holds `Integer` objects | Lanes hold primitive `int` | Generic `E` is the boxed type; `ETYPE` is the lane type |
| Any two vectors can be added | Lane-wise operations usually require the same species | Use a shared species for operands |
| The Vector API is a stable Java SE API | In JDK 27 it is still an incubator | Follow JEPs and use the proper module flags |

## Compiling and running on JDK 27

The Vector API resides in the incubator module `jdk.incubator.vector`. The example above can be compiled and run with JDK 27 as follows:

```bash
javac --add-modules jdk.incubator.vector SpeciesOverview.java
java --add-modules jdk.incubator.vector SpeciesOverview
```

If using `module-info.java`, declare the module:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

The compiler/runtime may warn that an incubator module is in use; this is the expected status. `--enable-preview` is not required for the Vector API.

## References

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — incubator status of the Vector API in Java 27.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — definitions of lane, `ETYPE`, shape, species, and vector subtypes.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `length()`, `elementSize()`, `vectorBitSize()`, `ofPreferred()`, `ofLargestShape()`, and `withLanes()`.
- [VectorShape — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html) — shapes, `preferredShape()`, and `largestShapeFor()`.
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — species for `int` lanes.
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548) — proposed next incubator round for JDK 28, including `Float16` support.
