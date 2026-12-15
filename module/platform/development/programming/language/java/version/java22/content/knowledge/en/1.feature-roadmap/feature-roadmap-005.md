# Stream Gatherers and the Class-File API: From Preview in Java 22 to Final in JDK 24

Java 22 introduced two preview APIs aimed at different tasks, both important for the Java ecosystem:

- **Stream Gatherers** extend the Stream API by allowing custom intermediate operations that can maintain state, group elements, emit multiple results, or terminate processing early.
- **Class-File API** provides a standard API for reading, generating, and transforming `.class` files—the bytecode structure used by the JVM.

Both went through two preview rounds in JDK 22 and JDK 23, then became final APIs starting in JDK 24. This lesson focuses on stable usage from JDK 24 onward; preview code appears only in the historical section to explain their evolution.

## Roadmap from Preview to Final API

| Feature | JDK 22 | JDK 23 | JDK 24 and Later |
|---|---|---|---|
| Stream Gatherers | [JEP 461](https://openjdk.org/jeps/461) — Preview | [JEP 473](https://openjdk.org/jeps/473) — Second Preview | [JEP 485](https://openjdk.org/jeps/485) — Final |
| Class-File API | [JEP 457](https://openjdk.org/jeps/457) — Preview | [JEP 466](https://openjdk.org/jeps/466) — Second Preview | [JEP 484](https://openjdk.org/jeps/484) — Final |

Across preview releases, names, method signatures, and certain API details may change. Therefore, when reading older articles or upgrading experimental code from JDK 22/23, check against the final API instead of assuming preview code remains compatible. On JDK 24 and later, neither feature requires enabling `--enable-preview`.

---

## Part I — Stream Gatherers

### Why Does the Stream API Need Gatherers?

The Stream API includes many familiar intermediate operations such as `map`, `filter`, `flatMap`, `distinct`, `sorted`, and `limit`. These operations cover most data transformation needs, but sometimes a problem requires processing multiple elements together or maintaining state across elements.

Examples:

- Splitting an event list into groups of three events.
- Creating sliding windows to compute moving averages.
- Emitting a running total after each element.
- Removing consecutive duplicate elements.
- Processing several I/O tasks concurrently with a concurrency limit.

Before Gatherers, these problems often required custom loops, a `Spliterator`, or another intermediate structure. **Gatherer** adds an extension point to the Stream API: developers can describe a new intermediate operation and continue composing it with other operations in the pipeline.

### How Does a Gatherer Work?

A Gatherer receives elements of type `T` from the input stream and can emit zero, one, or many elements of type `R` to the next operation. It can be stateless or use an intermediate state to remember data it has received.

```text
Stream<T>
   |
   v
Gatherer<T, A, R>
   |  receives each T
   |  updates state A
   |  emits 0..n elements R
   v
Stream<R>
   |
   v
Subsequent intermediate operations / terminal operation
```

Where:

- `T`: input element type.
- `A`: intermediate state type, which can be a mutable structure.
- `R`: output element type.

`Stream.gather(Gatherer)` is a **stateful intermediate operation**. The pipeline is still evaluated lazily as usual: the Gatherer only actually processes data when a terminal operation is executed.

A Gatherer can be described by four components:

| Component | Role |
|---|---|
| `initializer` | Creates the initial state for an execution or processing partition. |
| `integrator` | Receives the state, next element, and `Downstream`; updates state or emits results. |
| `combiner` | Combines two states when the Gatherer supports parallel processing. |
| `finisher` | Performs a final action when upstream has no more data, optionally emitting additional results. |

Not every Gatherer needs all four components. The API provides factory methods for stateless Gatherers, sequential Gatherers, and Gatherers capable of combining state for parallel execution.

### Built-in Gatherers in the JDK

The `java.util.stream.Gatherers` class provides several common Gatherers. The following methods belong to the stable API from JDK 24 onward and remain in Java SE 27:

| Method | How It Works | Suitable Scenarios |
|---|---|---|
| `windowFixed(size)` | Splits elements into consecutive, non-overlapping groups. The last group may have fewer than `size` elements. | Grouping events into batches, chunking data. |
| `windowSliding(size)` | Creates sliding windows; each subsequent window drops the oldest element and adds the newest element. | Moving averages, time-series analysis. |
| `scan(initial, accumulator)` | Emits the accumulated result after each element. | Running totals, progress states. |
| `fold(initial, accumulator)` | Accumulates the entire input sequentially and emits a single final result. | Producing a single aggregate value when no suitable parallel combiner exists. |
| `mapConcurrent(maxConcurrency, mapper)` | Maps elements using concurrent tasks, capped at a concurrency limit and running on virtual threads. | Calling services or executing independent I/O tasks with bounded concurrency. |

Windows created by `windowFixed` and `windowSliding` are unmodifiable `List`s. With `windowFixed`, the final window may be incomplete. With `windowSliding`, if the stream has fewer elements than the window size, the Gatherer produces one window containing all available elements.

#### Splitting Data into Fixed Batches

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowsExample {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        batches.forEach(System.out::println);
    }
}
```

Output:

```text
[1, 2, 3]
[4, 5, 6]
[7, 8]
```

Elements `7` and `8` are retained in the final window. If every batch must have all three elements, the program must decide how to handle the last batch, such as discarding it or padding it.

#### Creating Sliding Windows

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindowExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .toList();

        windows.forEach(System.out::println);
    }
}
```

Output:

```text
[10, 20, 30]
[20, 30, 40]
[30, 40, 50]
```

This is a convenient way to produce consecutive overlapping groups of elements. When using it to compute over large datasets, consider the window size because each window holds a list of elements.

#### Computing Accumulated Values with `scan` and `fold`

`scan` emits the state after each element:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ScanExample {
    public static void main(String[] args) {
        List<Integer> runningTotals = Stream.of(2, 3, 5, 7)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(runningTotals);
    }
}
```

The output is `[2, 5, 10, 17]`. The initial value `0` serves as the starting state; the first result is emitted after processing the first input element.

`fold` emits only the final aggregated result:

```java
import java.util.Optional;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FoldExample {
    public static void main(String[] args) {
        Optional<Integer> total = Stream.of(2, 3, 5, 7)
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .findFirst();

        System.out.println(total.orElse(0));
    }
}
```

The output is `17`. For an empty stream, `fold` can still emit the initial value provided by the `Supplier`. `fold` suits ordered accumulation or cases without a valid combiner; if the operation can be expressed naturally with `reduce` or `collect`, consider using those operations first.

#### Mapping Concurrent Tasks with `mapConcurrent`

`mapConcurrent` runs the mapper on virtual threads up to the concurrency limit specified by the program. Results preserve the stream's encounter order:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class ConcurrentMappingExample {
    record Product(String id) {}
    record Price(String productId, int amount) {}

    static Price fetchPrice(Product product) {
        // Replace with an actual service call.
        return new Price(product.id(), 100);
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("P-01"),
                new Product("P-02"),
                new Product("P-03")
        );

        List<Price> prices = products.stream()
                .gather(Gatherers.mapConcurrent(8, ConcurrentMappingExample::fetchPrice))
                .toList();

        prices.forEach(System.out::println);
    }
}
```

In this example, at most eight mappers execute concurrently. This value is an upper limit, not a guarantee that eight tasks are always running simultaneously.

`mapConcurrent` is useful for I/O-bound tasks with noticeable wait times. It does not automatically make CPU-bound computations faster; for heavy computation, measure performance and pick an appropriate parallel model. When downstream no longer needs more data, cancellation of running tasks is only attempted on a best-effort basis.

### Creating a Custom Gatherer

When built-in operations do not meet your requirements, you can implement a custom `Gatherer`. The following example emits only every third element:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class EveryThirdElementExample {
    public static void main(String[] args) {
        Gatherer<Integer, int[], Integer> everyThird = Gatherer.ofSequential(
                () -> new int[1],
                (count, element, downstream) -> {
                    count[0]++;

                    if (count[0] % 3 == 0) {
                        return downstream.push(element);
                    }

                    return true;
                }
        );

        List<Integer> result = Stream.of(10, 20, 30, 40, 50, 60, 70, 80, 90)
                .gather(everyThird)
                .toList();

        System.out.println(result);
    }
}
```

The output is `[30, 60, 90]`.

In the example:

- `int[]` is the state `A`; the `initializer` creates a fresh state for an execution.
- The `integrator` receives the current element, updates the counter, and decides whether to emit the element to `downstream`.
- `downstream.push(element)` returns `false` when downstream does not want any more data. Returning this value helps the Gatherer stop accepting input when the downstream pipeline terminates early.
- `ofSequential` explicitly declares that this Gatherer runs sequentially. It does not supply a `combiner` to merge states across parallel partitions.

For a Gatherer that needs to run in parallel, the `combiner` must be designed so that two independent states can be merged while still producing the semantically correct result for the operation. Never add a combiner just to enable parallel execution without proving the merge operation is correct.

### When Can a Gatherer Run in Parallel?

A Gatherer can only be processed in parallel when it has an appropriate combiner. When a stream is split into partitions, each partition has its own state; after integrating elements, the combiner merges states to produce the final state. This design lets a Gatherer avoid sharing a single mutable state across multiple threads.

Key points to note:

- `Gatherer.ofSequential(...)` describes a sequential-only operation.
- `Gatherer.of(...)` with `initializer`, `integrator`, `combiner`, and `finisher` creates a Gatherer capable of parallel execution.
- `Gatherer.of(integrator)` is used for stateless operations.
- Returning `false` from an integrator signals that it does not want to receive more elements.
- `finisher` is called when upstream ends and can emit results remaining in the state.
- `andThen` allows chaining the output of one Gatherer into the input of another Gatherer.

Do not confuse a Gatherer's parallel execution capability with a mapper running concurrently on its own. `mapConcurrent` is a built-in operation with its own concurrent task execution mechanism; custom Gatherers need a correct combiner to take advantage of parallel streams.

### How Does Gatherer Differ from Collector?

| Criterion | Gatherer | Collector |
|---|---|---|
| Position in pipeline | Intermediate operation via `Stream.gather(...)`. | Terminal reduction via `collect(...)`. |
| Output | Can emit multiple elements and continue the pipeline. | Produces a single final result from all elements. |
| State | Can retain state between integrations. | Uses an accumulator container during collection. |
| Use cases | Restructuring streams, windowing, incremental emission, short-circuiting. | Collecting data into a `List`, `Map`, groups, or summary result. |

For example, if you only need to collect elements into a `List`, `Collectors.toList()` or `Stream.toList()` is more suitable. If you need to split data into windows and continue with `map` or `filter` on each window, Gatherer captures that exact position in the pipeline.

---

## Part II — Class-File API

### What Is a Class File?

After Java code is compiled, the compiler produces a `.class` file. This file stores the representation understood by the JVM, including:

- Class, superclass, and interface information.
- Fields, methods, and access flags.
- The constant pool with type names, method names, strings, and referenced constants.
- Method bytecode.
- Attributes such as annotations, generic signatures, debug information, and bootstrap information.

Frameworks, agents, bytecode analysis tools, instrumenters, and code generators may need to read or modify this structure. Before the Class-File API, developers often relied on external libraries or internal JDK APIs. JDK 24 introduced a standard API for working with class files directly.

The Class-File API operates on **compiled bytecode**, not an API for parsing Java source code syntax. If the goal is analyzing source code, use the Java Compiler API or an appropriate parser.

### From JEP 457 to JEP 484

| Version | JEP | Status |
|---|---|---|
| JDK 22 | [JEP 457](https://openjdk.org/jeps/457) | Class-File API first appeared in preview. |
| JDK 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview, continuing to refine the model and API. |
| JDK 24 | [JEP 484](https://openjdk.org/jeps/484) | The API was finalized and became a standard part of Java SE. |

The main package is `java.lang.classfile`. Related packages include `java.lang.classfile.attribute`, `java.lang.classfile.constantpool`, and `java.lang.classfile.instruction`. From JDK 24 onward, this API can be used without enabling preview.

### Core Model: Model, Element, Builder, and Transform

The Class-File API organizes class file structures around immutable models:

| Component | Role |
|---|---|
| `ClassFile` | Context providing parse, build, transform, and verify operations along with processing options. |
| `ClassModel`, `MethodModel`, `FieldModel`, `CodeModel` | Models for reading classes, methods, fields, and bytecode bodies. |
| `ClassElement`, `MethodElement`, `CodeElement` | Elements encountered when traversing the corresponding structure. A model can also be an element of a parent model. |
| `ClassBuilder`, `MethodBuilder`, `CodeBuilder` | Builds class files, methods, and bytecode. |
| `ClassTransform`, `MethodTransform`, `CodeTransform` | Describes how to keep, drop, or replace elements during transformation. |
| `ClassDesc`, `MethodTypeDesc` | Represents class names and method descriptors symbolically, reducing work with raw descriptor strings. |

Models and elements are immutable and can be traversed as a tree or as a stream of elements. Parsing is lazy: detailed data is read only when an accessor or traversal needs it. Therefore, a structural error may be surfaced when accessing part of a model, not necessarily during the `parse` call itself. The API documentation also notes that lazy models may not be thread-safe; avoid sharing one model across multiple threads without proper synchronization.

### Reading and Inspecting a `.class` File

`ClassFile.of()` creates a context with default options. You can parse from a `byte[]` or from a `Path`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClassFile {
    public static void main(String[] args) throws IOException {
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.println("- " + field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.println("- " + method.methodName().stringValue());
        }
    }
}
```

Run the program with the path to the `.class` file to inspect. `ClassModel` provides accessors such as `fields()`, `methods()`, `flags()`, and `thisClass()`. From `MethodModel`, you can drill down into `CodeModel` and iterate over each `CodeElement` to inspect instructions.

For instance, a dependency analysis tool can traverse `InvokeInstruction` and `FieldInstruction` elements to find classes referenced by bytecode. This traversal does not require loading those classes into the JVM via a class loader.

### Generating a Class File with Builders

The Class-File API uses builders to construct class file structures. Each level has a corresponding builder: `ClassBuilder` for classes, `MethodBuilder` for methods, and `CodeBuilder` for bytecode.

The following example generates a `HelloGenerated` class with a constructor and a `main` method that prints a line of text:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.lang.constant.ConstantDescs.CD_Object;
import static java.lang.constant.ConstantDescs.CD_String;
import static java.lang.constant.ConstantDescs.CD_void;
import static java.lang.constant.ConstantDescs.INIT_NAME;
import static java.lang.constant.ConstantDescs.MTD_void;

public class GenerateClassFile {
    public static void main(String[] args) throws Exception {
        ClassDesc generatedClass = ClassDesc.of("HelloGenerated");
        ClassDesc systemClass = ClassDesc.of("java.lang.System");
        ClassDesc printStreamClass = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc mainDescriptor =
                MethodTypeDesc.of(CD_void, CD_String.arrayType());
        MethodTypeDesc printlnDescriptor =
                MethodTypeDesc.of(CD_void, CD_String);

        byte[] bytes = ClassFile.of().build(generatedClass,
                classBuilder -> classBuilder
                        .withVersion(ClassFile.JAVA_24_VERSION, 0)
                        .withFlags(ClassFile.ACC_PUBLIC)
                        .withMethodBody(INIT_NAME, MTD_void, ClassFile.ACC_PUBLIC,
                                code -> code.aload(0)
                                        .invokespecial(CD_Object, INIT_NAME, MTD_void)
                                        .return_())
                        .withMethodBody("main", mainDescriptor,
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.getstatic(systemClass, "out", printStreamClass)
                                        .ldc("Hello from Class-File API")
                                        .invokevirtual(printStreamClass, "println", printlnDescriptor)
                                        .return_())
        );

        Files.write(Path.of("HelloGenerated.class"), bytes);
    }
}
```

After running `GenerateClassFile`, the `HelloGenerated.class` file is created. You can run the generated class with:

```shell
java HelloGenerated
```

Output:

```text
Hello from Class-File API
```

The example sets the class file version to `ClassFile.JAVA_24_VERSION` to produce bytecode compatible with JDK 24 and later. If `withVersion` is omitted, the builder uses the default class file version of the runtime executing the generator program. When older runtimes must be supported, verify the class file version as well as all bytecode, attributes, and APIs used by the generated class.

### Transforming a Class File

A common task is reading an existing class, keeping most of its structure, and changing only certain elements. `ClassTransform` describes this operation; `ClassFile.transformClass` creates a new byte array from a model and a transform.

The following example removes methods whose names start with `debug_`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class TransformClassFile {
    public static void main(String[] args) throws IOException {
        ClassFile classFile = ClassFile.of();
        Path input = Path.of(args[0]); // For example: Example.class in the default package
        ClassModel original = classFile.parse(input);

        ClassTransform removeDebugMethods = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().stringValue().startsWith("debug_")
        );

        byte[] transformed = classFile.transformClass(original, removeDebugMethods);
        List<VerifyError> errors = classFile.verify(transformed);

        if (!errors.isEmpty()) {
            throw new IllegalStateException("Class file verification failed: " + errors);
        }

        Path output = Path.of("out").resolve(input.getFileName());
        Files.createDirectories(output.getParent());
        Files.write(output, transformed);
    }
}
```

A transform can keep an element by passing it to the builder, drop an element by omitting it, or replace an element with one or more new elements. Transforms at the same level can be composed with `andThen`; code-level transforms can be lifted to method or class level using factory methods such as `MethodTransform.transformingCode(...)` and `ClassTransform.transformingMethods(...)`.

In the example, the class keeps its name and belongs to the default package, so the resulting file is `out/Example.class`. For a class in a named package, preserve the exact package directory layout beneath the output directory so the path matches the binary name of the class.

The method-removal example only illustrates filtering elements. In real applications, deleting methods can break calls from other classes, reflection, frameworks, serialization, or API contracts. Perform dependency analysis and test related classes before using transforms as a production bytecode processing step.

### Verification and Important Limitations

`ClassFile.verify(...)` returns a list of `VerifyError` instances detected while verifying a class file. This is a useful check after generating or transforming bytecode, though it does not prove that the program behaves correctly from a business logic standpoint. Testing linking and execution in the target environment is still necessary.

Several important limitations:

- The runtime can only parse class file versions supported by that JDK version. `parse` may throw `IllegalArgumentException` if the file is malformed or has a version not yet supported by the runtime.
- Parsing is lazy, so malformed data errors may surface when accessing a model or element.
- The API provides mappers for standard attributes. If custom attributes from other tools need to be read, configure an appropriate `AttributeMapper`; unrecognized attributes may be represented as `UnknownAttribute` with raw byte contents.
- Builders do not automatically perform every consistency check when elements are added. An invalid structure can fail during build or verification.
- Transforms must decide explicitly how to handle unknown elements. When modifying only part of a structure, it is usually best to pass unrelated elements through unchanged via `builder.with(element)`.
- When processing untrusted class files, treat the input as binary data that may be malformed or intentionally crafted to consume excessive resources. Parsing and verification are not a sandbox for bytecode.

### When Should the Class-File API Be Used?

The Class-File API suits tools or libraries that need to operate at the bytecode level:

- Reading metadata, fields, methods, and instructions for dependency analysis or class structure checks.
- Generating class files or method bytecode in code generation tools.
- Transforming method bodies, replacing calls, adding instrumentation, or removing elements according to specific rules.
- Building agents, analyzers, or developer tools that need a JDK-standardized class-file API.

If you only need to invoke methods or read annotations on an already loaded class, Reflection is usually more appropriate. If you need to compile or parse Java source code, choose the Compiler API. If you need to process bytecode, the Class-File API is the standard option built into JDK 24 and later.

## Combining Both Features in Modern Java Work

Stream Gatherers and the Class-File API do not depend on each other, but they can appear together in a developer tool. For example, a program analyzing a build directory could:

1. Walk `.class` files and create a stream of paths.
2. Use `mapConcurrent` with a concurrency limit to parse multiple independent class files.
3. Use the Class-File API to inspect methods, fields, and instructions of each class.
4. Use a custom Gatherer to group warnings or dependencies according to the tool's rules.
5. Aggregate results with a terminal operation like `toList()` or `collect(...)`.

This example shows how each API solves a distinct layer of problems: Gatherers organize data flow inside a Java program; the Class-File API understands and modifies bytecode structures.

## Key Takeaways

- Stream Gatherers were previewed in JDK 22 and 23, and finalized in JDK 24 via JEP 485. Use `Stream.gather`, `Gatherer`, and `Gatherers` for custom, stateful, or multi-emission intermediate operations.
- The Class-File API was previewed in JDK 22 and 23, and finalized in JDK 24 via JEP 484. Use the `java.lang.classfile` package to parse, build, transform, and verify `.class` files.
- When writing new code, use the final APIs from JDK 24 onward. Only enable preview when actively studying or reproducing API history on JDK 22/23.
- Prefer simple built-in operations before writing a custom Gatherer; enable parallel execution only when the combiner matches the logic correctly.
- For bytecode, always pay attention to class file versions, attributes, dependencies, and testing classes after transformation.

## References

### JEPs

- [JEP 461 — Stream Gatherers (Preview, JDK 22)](https://openjdk.org/jeps/461)
- [JEP 473 — Stream Gatherers (Second Preview, JDK 23)](https://openjdk.org/jeps/473)
- [JEP 485 — Stream Gatherers (JDK 24)](https://openjdk.org/jeps/485)
- [JEP 457 — Class-File API (Preview, JDK 22)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview, JDK 23)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API (JDK 24)](https://openjdk.org/jeps/484)

### Java SE APIs and Guides

- [Java SE 27 API — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Java SE 27 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 27 API — Package `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html)
- [Java SE 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [Java Virtual Machine Specification — The `class` File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html)
