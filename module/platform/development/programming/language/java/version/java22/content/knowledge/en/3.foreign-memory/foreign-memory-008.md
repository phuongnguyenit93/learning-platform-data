# Layout Paths and VarHandles for Accessing Components in Nested Structures

The Foreign Function & Memory API (FFM API) allows Java to describe memory with `MemoryLayout`, represent memory with `MemorySegment`, and access data through APIs that enforce bounds, alignment, and lifetime checks. When data has multi-level structure—such as a rectangle containing two points or a polygon containing an array of points—we do not need to manually add offsets to locate a deeply nested field.

A **layout path** describes the path from a root layout to a component layout. From that path, `MemoryLayout` can select a sub-layout, compute an offset, or create a `VarHandle` to read and write values. This lets Java code express data structures clearly and reduces errors when layouts change.

The examples in this article use the official FFM API from JDK 22, standardized through JEP 454. This is the API in `java.lang.foreign`, not the incubator or preview APIs of older JDKs. This approach continues to apply in modern Java versions.

## 1. Data Model: MemoryLayout and Nested Structures

`MemoryLayout` describes the shape of data in memory: size, alignment, byte order, and how components are organized. Common layouts include:

| Layout type | Role |
| --- | --- |
| `ValueLayout` | Describes a primitive value such as `int`, `long`, `float`, `double`, or an address. |
| `StructLayout` | Describes components placed sequentially, similar to a `struct` in C. |
| `UnionLayout` | Describes components sharing the same starting position, similar to a `union` in C. |
| `SequenceLayout` | Describes a sequence of elements with the same layout, similar to an array. |
| `PaddingLayout` | Describes padding added to achieve a desired layout or alignment. |

For example, a two-dimensional point has two `double` fields `x` and `y`:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

static final StructLayout POINT = MemoryLayout.structLayout(
        ValueLayout.JAVA_DOUBLE.withName("x"),
        ValueLayout.JAVA_DOUBLE.withName("y")
);
```

A rectangle can contain two points, top-left and bottom-right:

```java
static final StructLayout RECTANGLE = MemoryLayout.structLayout(
        POINT.withName("topLeft"),
        POINT.withName("bottomRight")
);
```

`RECTANGLE` is a group layout containing two `POINT` group layouts. Each `POINT` in turn contains two named value layouts. This structure can be visualized as follows:

```text
RECTANGLE
|-- topLeft: POINT
|   |-- x: double
|   `-- y: double
`-- bottomRight: POINT
    |-- x: double
    `-- y: double
```

Names attached via `withName(...)` form the basis for selecting components with `PathElement.groupElement(String)`. Give clear names to fields that need to be accessed so layout paths are readable and less dependent on declaration order.

## 2. What Is a Layout Path?

A layout path is a sequence of `MemoryLayout.PathElement` instances used to select a sub-layout inside a root layout. Each element in the path selects a component belonging to the current layout, after which selection continues on the newly located sub-layout.

Three main groups of path elements:

| Path element | Purpose |
| --- | --- |
| `groupElement("name")` | Selects a named member in a `GroupLayout` (`StructLayout` or `UnionLayout`). |
| `groupElement(index)` | Selects a member by position in a group layout. |
| `sequenceElement()` | Selects an arbitrary element in a `SequenceLayout`; the index is supplied when invoking the handle. |
| `sequenceElement(index)` | Selects a specific element of a sequence when constructing the path. |
| `sequenceElement(start, step)` | Selects a sequence of positions by starting index and step. |
| `dereferenceElement()` | Follows an address described by an `AddressLayout` that has a target layout. |

Example path to the `y` field of the `bottomRight` point in a rectangle:

```java
MemoryLayout.PathElement.groupElement("bottomRight"),
MemoryLayout.PathElement.groupElement("y")
```

The path has two steps:

1. From `RECTANGLE`, select the group named `bottomRight`.
2. From the selected `POINT` group, select the value layout named `y`.

The path must match the layout structure. For instance, `groupElement(...)` applies only to group layouts; `sequenceElement(...)` applies only to sequence layouts. If a component does not exist or the path is invalid, the API throws `IllegalArgumentException` when constructing the corresponding result.

## 3. Using Layout Paths to Select Sub-Layouts and Compute Offsets

We do not always need to read or write a value. Sometimes we only need to know what type a sub-layout is or which byte offset it starts at within the root layout.

### Selecting a Sub-Layout with `select(...)`

```java
MemoryLayout bottomRightYLayout = RECTANGLE.select(
        MemoryLayout.PathElement.groupElement("bottomRight"),
        MemoryLayout.PathElement.groupElement("y")
);

System.out.println(bottomRightYLayout);
```

`select(...)` returns the layout at the end of the path. In this example, the result is the layout describing a `double` value.

### Computing Position with `byteOffset(...)`

```java
long bottomRightYOffset = RECTANGLE.byteOffset(
        MemoryLayout.PathElement.groupElement("bottomRight"),
        MemoryLayout.PathElement.groupElement("y")
);

System.out.println("Offset: " + bottomRightYOffset);
```

`byteOffset(...)` returns the offset in bytes relative to the start of the root layout. With two points consisting of `double` fields, each point has size 16 bytes; `y` of `bottomRight` starts at offset 24.

Do not hardcode offset numbers in multiple places in a program. If the structure changes, compute offsets from the layout or build handles from layout paths so code automatically follows the described layout.

## 4. Creating a VarHandle from a Layout Path

A `VarHandle` is a dynamically strongly typed variable-access object. In the FFM API, `MemoryLayout.varHandle(...)` creates a handle to read or write the value layout selected by a path.

Example creating a handle to access field `y` of `bottomRight`:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.invoke.VarHandle;

static final VarHandle BOTTOM_RIGHT_Y = RECTANGLE.varHandle(
        MemoryLayout.PathElement.groupElement("bottomRight"),
        MemoryLayout.PathElement.groupElement("y")
);
```

The path ends at a `ValueLayout`, so a `VarHandle` can be created. If a path ends at a group or sequence layout rather than a value layout, `varHandle(...)` cannot create a value read/write handle and throws `IllegalArgumentException`.

### VarHandle Coordinates

An important point is that a handle created from `MemoryLayout.varHandle(...)` takes the following coordinates:

- `MemorySegment`: the memory region to be accessed.
- `long`: the base offset within the segment.
- An additional `long` for each open path element, such as each unindexed `sequenceElement()`.

For a path consisting only of two `groupElement(...)` calls like `BOTTOM_RIGHT_Y`, the handle has the conceptual signature `(MemorySegment, long) -> double`. Therefore, calling `get` or `set` requires both the segment and a base offset:

```java
double y = (double) BOTTOM_RIGHT_Y.get(segment, 0L);
BOTTOM_RIGHT_Y.set(segment, 0L, 42.5d);
```

Coordinate `0L` means starting the path calculation from the first byte of the segment. You can pass another offset if the data to be accessed lies in a sub-region of a larger segment.

## 5. Complete Example: Reading and Writing Fields in a Nested Struct

The following example allocates memory for a rectangle, writes a coordinate via `VarHandle`, and reads the value back:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

public class NestedStructAccess {
    static final StructLayout POINT = MemoryLayout.structLayout(
            ValueLayout.JAVA_DOUBLE.withName("x"),
            ValueLayout.JAVA_DOUBLE.withName("y")
    );

    static final StructLayout RECTANGLE = MemoryLayout.structLayout(
            POINT.withName("topLeft"),
            POINT.withName("bottomRight")
    );

    static final VarHandle BOTTOM_RIGHT_Y = RECTANGLE.varHandle(
            MemoryLayout.PathElement.groupElement("bottomRight"),
            MemoryLayout.PathElement.groupElement("y")
    );

    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment rectangle = arena.allocate(RECTANGLE);

            BOTTOM_RIGHT_Y.set(rectangle, 0L, 42.5d);

            double y = (double) BOTTOM_RIGHT_Y.get(rectangle, 0L);
            System.out.println("bottomRight.y = " + y);
        }
    }
}
```

Output:

```text
bottomRight.y = 42.5
```

`Arena.ofConfined()` creates an arena whose lifetime is confined to the thread that created it. `arena.allocate(RECTANGLE)` allocates memory with sufficient size and alignment according to the layout. Upon exiting the `try` block, the arena is closed and segments attached to it can no longer be accessed.

Declaring layouts and `VarHandle` instances as `static final` helps reuse the structure and avoids recreating handles on every read/write. The segment still needs to be passed on each access.

## 6. Accessing Elements in a Sequence Nested Inside a Struct

Another common structure is an object containing an array of elements. For example, a polygon has a `count` field and a sequence of `points`, each having `x` and `y`.

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.SequenceLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

static final StructLayout POINT = MemoryLayout.structLayout(
        ValueLayout.JAVA_DOUBLE.withName("x"),
        ValueLayout.JAVA_DOUBLE.withName("y")
);

static final SequenceLayout POINTS = MemoryLayout.sequenceLayout(3, POINT);

static final StructLayout POLYGON = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("count"),
        MemoryLayout.paddingLayout(4),
        POINTS.withName("points")
);
```

`POLYGON` has a 4-byte integer, followed by 4 bytes of padding, and then three points. The padding is declared explicitly so that `points` begins at offset 8, matching the 8-byte alignment of `POINT`. `structLayout(...)` places members in the order supplied; when describing the ABI of a native structure, you must declare padding and alignment matching that ABI.

Creating a handle to access `y` of any element in the array:

```java
import java.lang.foreign.MemoryLayout.PathElement;
import java.lang.invoke.VarHandle;

static final VarHandle POINT_Y = POLYGON.varHandle(
        PathElement.groupElement("points"),
        PathElement.sequenceElement(),
        PathElement.groupElement("y")
);
```

`sequenceElement()` is an **open path element**: it selects an element using an index supplied when invoking the `VarHandle`. Because the path has one open element, the handle takes coordinates `(MemorySegment, long, long)`, which are the segment, base offset, and element index respectively.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment polygon = arena.allocate(POLYGON);

    for (int i = 0; i < 3; i++) {
        double y = i * 10.0;
        POINT_Y.set(polygon, 0L, (long) i, y);
    }

    for (int i = 0; i < 3; i++) {
        double y = (double) POINT_Y.get(polygon, 0L, (long) i);
        System.out.println("points[" + i + "].y = " + y);
    }
}
```

Output:

```text
points[0].y = 0.0
points[1].y = 10.0
points[2].y = 20.0
```

The index `i` is passed as a `long`, matching the coordinate required by the open path element. An index beyond the sequence's element count or an offset exceeding segment bounds results in an access error rather than silently reading out-of-bounds memory.

## 7. Open Paths and Fixed Paths

`sequenceElement()` and `sequenceElement(index)` have different meanings:

| Declaration | Meaning | Index coordinate when invoking handle |
| --- | --- | --- |
| `sequenceElement()` | Selects the element dynamically per access. | Adds an extra `long`. |
| `sequenceElement(2)` | Permanently selects the third element right inside the layout path. | No coordinate for this index. |
| `sequenceElement(1, 2)` | Selects a range of elements starting at index 1, step 2. | Adds an extra `long` to select a position within the selected range. |

For example, if you only want to access the `y` field of the third point:

```java
VarHandle THIRD_POINT_Y = POLYGON.varHandle(
        PathElement.groupElement("points"),
        PathElement.sequenceElement(2),
        PathElement.groupElement("y")
);

// The path fixes the third element, leaving only segment and base offset.
double y = (double) THIRD_POINT_Y.get(polygon, 0L);
```

Open paths fit when the index changes inside a loop or is determined at runtime. Fixed paths are useful when a specific position has a fixed meaning in the structure.

If a layout path contains multiple open path elements, each open element adds a `long` coordinate. The order of coordinates corresponds to the order in which open elements appear in the path. Keep this in mind when building handles for multi-dimensional structures or deeply nested sequences.

## 8. Variable-Length Arrays and `arrayElementVarHandle(...)`

A fixed-size array can be described with `sequenceLayout(count, elementLayout)`. However, in some native structures, the number of elements is known only at runtime. For instance, a polygon has a `count` field and a C flexible array member `points[]`.

In that case, you can describe the trailing part with a sequence of element count 0, compute the array's starting offset, and then use `arrayElementVarHandle(...)` on the element layout:

```java
static final StructLayout POLYGON_HEADER = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("count"),
        MemoryLayout.paddingLayout(4),
        MemoryLayout.sequenceLayout(0, POINT).withName("points")
);

static final long POINTS_OFFSET = POLYGON_HEADER.byteOffset(
        PathElement.groupElement("points")
);

static final VarHandle POINT_ARRAY_Y = POINT.arrayElementVarHandle(
        PathElement.groupElement("y")
);
```

`arrayElementVarHandle(...)` creates a handle to access consecutive elements whose root layout is `POINT`. This handle takes coordinates `MemorySegment`, `long` base offset, `long` array index, followed by coordinates for any open path elements inside the element layout (if present). In the example above, the path inside `POINT` only selects member `y`, so the invocation takes the form:

```java
double y = (double) POINT_ARRAY_Y.get(polygon, POINTS_OFFSET, (long) i);
```

The base offset is `POINTS_OFFSET`, pointing to the start of the flexible array. Index `i` specifies which element in the array to access. The segment must be large enough to hold the entire header and the actual number of elements; `arrayElementVarHandle` does not automatically allocate or expand memory.

With real native data, obtain the element count, memory size, and alignment rules from the native library's contract. Never deduce that a flexible array can be accessed safely merely because a header layout describes its offset.

## 9. Layout Paths with Pointers and `dereferenceElement()`

A native structure may contain an address field pointing to another structure. If an `AddressLayout` has a target layout, the `dereferenceElement()` path element can follow that address to select fields inside the pointed-to object.

The following example declares an address field pointing to `POINT`, then creates a handle to read the `y` field of the pointed-to point:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemoryLayout.PathElement;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

static final StructLayout RECTANGLE_WITH_POINTER = MemoryLayout.structLayout(
        ValueLayout.ADDRESS.withTargetLayout(POINT).withName("pointAddress")
);

static final VarHandle POINTED_Y = RECTANGLE_WITH_POINTER.varHandle(
        PathElement.groupElement("pointAddress"),
        PathElement.dereferenceElement(),
        PathElement.groupElement("y")
);
```

Here, `pointAddress` is an `AddressLayout` with target layout `POINT`. `withTargetLayout(...)` is a restricted method because interpreting a raw address as a segment can break memory safety. When running code that uses this method, native access permission must be granted, such as `--enable-native-access=ALL-UNNAMED` for code in the unnamed module. On access, the FFM API reads the address, constructs a segment matching the target layout, and continues selecting member `y`.

Dereferencing does not verify that the native pointer actually points to valid memory under the business contract. The program must still guarantee that the address is accessible, the target region is still alive, and the target layout size accurately describes the data. When working with untrusted pointers or native libraries with their own lifetimes, verify ownership and memory lifespan.

## 10. Alignment, Bounds, and Memory Lifetime

Layout paths help compute locations, but a `VarHandle` access succeeds only when memory conditions are satisfied:

- The segment must be large enough to hold the value region at the computed offset.
- The access address must satisfy the alignment required by the root layout.
- The current thread must be permitted to access the segment according to its scope.
- The segment's scope must still be alive; segments attached to a closed arena can no longer be used.
- When writing, the segment must not be read-only.
- Index coordinates must select valid elements and not cause offset arithmetic overflow.

Common errors:

| Error | Common cause |
| --- | --- |
| `IllegalArgumentException` when creating handle | Invalid path or path does not end at a `ValueLayout`. |
| `IndexOutOfBoundsException` | Offset or index leads outside segment bounds. |
| `IllegalStateException` | Arena or scope is closed. |
| `WrongThreadException` | Accessing a confined segment from a thread that does not own it. |
| `IllegalArgumentException` when writing | Read-only segment or access address does not satisfy alignment. |

Do not use `VarHandle` as a substitute for determining the ABI. `MemoryLayout` must accurately describe the field order, size, byte order, and alignment of the structure that the actual data follows. For C structs, it may be necessary to add `paddingLayout(...)`, set `withByteAlignment(...)`, or pick a `ValueLayout` with the appropriate byte order. Cross-check against headers and platform ABI rules before accessing native data.

## 11. When to Use `byteOffset`, `select`, `varHandle`, or `sliceHandle`?

These methods address different needs:

| Method | When to use |
| --- | --- |
| `select(path...)` | Need to retrieve a sub-layout to inspect its size, alignment, name, or type. |
| `byteOffset(path...)` | Need to compute the fixed offset of a component. |
| `byteOffsetHandle(path...)` | Need to compute an offset with sequence indices passed dynamically at runtime. |
| `varHandle(path...)` | Need to read/write a value at the position selected in the layout. |
| `sliceHandle(path...)` | Need to obtain a sub-`MemorySegment` corresponding to the selected layout. |
| `arrayElementVarHandle(path...)` | Need to access consecutive elements sharing the same layout, especially useful for variable-length arrays. |

If the goal is to read a primitive field inside a nested structure, `varHandle(...)` is usually the direct choice. If you need to pass an entire sub-structure to another function, `sliceHandle(...)` may be more appropriate because it produces a sub-segment rather than reading a single value.

## 12. Project Integration Workflow

When integrating native data or binary formats into Java, you can follow these steps:

1. **Identify the source structure**: read the C header, file specification, or data contract to learn field order, types, sizes, and alignments.
2. **Describe layouts from the inside out**: create `ValueLayout`s, combine them into `StructLayout`/`UnionLayout`, and create `SequenceLayout`s for sequences.
3. **Name members to be accessed**: use `withName(...)` so layout paths can select by name.
4. **Build paths**: combine `groupElement(...)`, `sequenceElement(...)`, and `dereferenceElement()` as the structure requires.
5. **Create reusable handles**: declare `VarHandle` instances in an appropriate place, usually `static final`.
6. **Pass exact coordinates**: segment, base offset, and indices for each open path element.
7. **Manage lifetimes**: access segments only while the arena/scope is alive and the thread is allowed access.
8. **Test with real data**: verify offsets and read/written values against native structures or known byte sequences.

## 13. Key Points to Remember

- `MemoryLayout` describes memory structure; a layout path selects a sub-layout inside that structure.
- `groupElement(...)` traverses struct/union members; `sequenceElement(...)` traverses sequence elements.
- `sequenceElement()` is an open path element and adds a `long` index coordinate to the `VarHandle`.
- `MemoryLayout.varHandle(...)` creates a handle to read/write the selected value layout; basic coordinates include the segment and base offset.
- `byteOffset(...)`, `select(...)`, and `sliceHandle(...)` address offset calculation, layout selection, and retrieving sub-segments.
- `arrayElementVarHandle(...)` is useful when accessing consecutive elements, especially flexible array members.
- Alignment, padding, byte order, and sizes must be described accurately, while also managing `MemorySegment` bounds and lifetimes.
- The FFM API has been an official API since JDK 22 via JEP 454 and remains the current foundation for working with foreign memory in Java.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — standardization of the FFM API in JDK 22.
- [MemoryLayout — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — layout paths, `select`, `byteOffset`, `varHandle`, `sliceHandle`, and `arrayElementVarHandle`.
- [MemoryLayout.PathElement — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemoryLayout.PathElement.html) — path elements for groups, sequences, and dereferencing.
- [Package `java.lang.foreign` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/package-summary.html) — current FFM API.
- [Core Libraries Developer Guide, Chapter 12: Memory Layouts and Structured Access](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf) — practical examples using layout paths and VarHandles.
