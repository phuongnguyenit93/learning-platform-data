# Final Features of Java 22: FFM, Unnamed Variables, Multi-File Source Launch, and G1 Region Pinning

Java 22 adds several improvements across the language, libraries, program launcher, and virtual machine. This lesson focuses on four features that became final in Java 22 and remain useful when developing with modern JDKs:

- **Foreign Function & Memory API (FFM)** – connects Java with native functions and off-heap memory.
- **Unnamed Variables & Patterns** – omits names for unused variables or pattern components.
- **Launch Multi-File Source-Code Programs** – runs programs consisting of multiple `.java` files directly using the `java` command.
- **Region Pinning for G1** – lets G1 continue garbage collection while native code holds references that must stay pinned.

All of these are final features and do not require enabling preview. The examples target stable APIs from Java 22 onward; when deploying applications, use a JDK that is still supported by a vendor.

## 1. Map of the Four Features

| JEP | Feature | Scope | Value in Modern Java |
|---|---|---|---|
| [454](https://openjdk.org/jeps/454) | Foreign Function & Memory API | Libraries and native interop | Uses `java.lang.foreign` to call native functions and manipulate off-heap memory with lifecycle control. |
| [456](https://openjdk.org/jeps/456) | Unnamed Variables & Patterns | Java language | Clarifies intent to ignore unused data in loops, lambdas, `catch`, and record patterns. |
| [458](https://openjdk.org/jeps/458) | Launch Multi-File Source-Code Programs | Java launcher | Runs multi-file source programs directly when learning, experimenting, or writing small utilities. |
| [423](https://openjdk.org/jeps/423) | Region Pinning for G1 | Garbage collector | Reduces G1 pause delays when JNI holds pointers to Java data inside critical regions. |

These features address different needs. FFM and unnamed variables/patterns directly affect how code is written. Multi-file source launch shortens the experimentation loop. Region pinning is an internal JVM improvement; applications typically need no code changes to benefit from it.

## 2. Foreign Function & Memory API – JEP 454

### When Is FFM Needed?

Java applications sometimes need to call C/C++ libraries, use operating system libraries, exchange data with devices, or read memory managed by native code. Previously, JNI was a common mechanism for this, but it required native code and a separate integration workflow.

FFM provides a Java API for two categories of tasks:

- **Foreign function**: calling functions outside the JVM (*downcall*) or allowing native code to call back into Java (*upcall*).
- **Foreign memory**: reading and writing off-heap memory, such as buffers allocated by a native library or file-mapped data.

FFM was standardized in JDK 22 via JEP 454. The final API resides in the `java.lang.foreign` package. For modern projects, learn this API rather than older experimental FFM APIs from the `jdk.incubator.foreign` module.

### Key Concepts

| Component | Role |
|---|---|
| `MemorySegment` | Represents a contiguous region of memory, which may reside on-heap or off-heap. |
| `Arena` | Manages the lifecycle of allocated memory. When the arena closes, segments tied to that arena can no longer be accessed. |
| `MemoryLayout` / `ValueLayout` | Describes the structure, size, and data types at positions in memory. |
| `Linker` | Creates links between Java and native functions according to the platform calling convention. |
| `SymbolLookup` | Looks up the address of a native function in loaded libraries or in the default lookup. |
| `FunctionDescriptor` | Describes the return type and parameters of a native function. |

`Arena` helps define precisely when memory is released. `MemorySegment` provides bounds-checked and lifetime-checked operations, allowing Java code to manage native memory in a more structured way. However, calling native code remains a trust boundary: declaring an incorrect function signature or passing an invalid address can still crash the process.

### Example: Calling C's `strlen` Function

The following example calls the `strlen` function in the standard C library to obtain the length of a UTF-8 string allocated off-heap. The `size_t` signature uses `JAVA_LONG` in this Linux/x64 example; layout types must match the actual platform ABI.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class FfmDemo {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        SymbolLookup standardLibrary = linker.defaultLookup();

        MethodHandle strlen = linker.downcallHandle(
            standardLibrary.find("strlen").orElseThrow(),
            FunctionDescriptor.of(
                ValueLayout.JAVA_LONG,
                ValueLayout.ADDRESS
            )
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment cString = arena.allocateFrom("Hello");
            long length = (long) strlen.invokeExact(cString);
            System.out.println(length); // 5
        }
    }
}
```

Key steps:

1. Obtain the platform's `Linker` and look up the `strlen` symbol.
2. Describe the C function using `FunctionDescriptor`: returns a 64-bit integer in this example and takes one address.
3. Create a `MethodHandle` via `downcallHandle`.
4. Open an `Arena`, allocate a null-terminated C string, invoke the native function, and close the arena.

When running an application on the classpath, operations such as creating a downcall handle are restricted operations and require native access permission. The example can be run on a modern JDK with:

```bash
java --enable-native-access=ALL-UNNAMED FfmDemo.java
```

For modular applications, specify the module name needing native access rather than granting it to the entire classpath. Grant access only to modules that genuinely need to call native code. Starting in JDK 24, unenabled native access emits a warning by default when performing a restricted operation; this policy is designed to tighten further in future JDK releases.

FFM is suitable when integrating native libraries or managing off-heap memory. It does not automatically migrate every JNI library to FFM, nor does it make every native operation completely safe. You still need to understand the ABI, memory ownership, segment lifecycles, and the contract of the called library.

## 3. Unnamed Variables & Patterns – JEP 456

### Omitting Names When Values Are Unused

In certain code constructs, Java requires a variable declaration because the syntax demands one, even though the logic does not need to read that value. Before Java 22, developers commonly used names like `ignored`, `unused`, or `ignoredException`. Those names still created a variable that could be referenced even when the program did not need it.

Java 22 allows using the underscore `_` as an *unnamed variable* or *unnamed pattern*. Because `_` is a reserved keyword, it cannot be used as a regular variable name to read a value.

For example, a loop that only counts elements:

```java
int[] orderIds = {34, 45, 23, 27, 15};
int total = 0;

for (int _ : orderIds) {
    total++;
}

System.out.println(total); // 5
```

The loop variable is declared, but has no name to use inside the loop body. The intent to ignore each value is expressed directly in the code.

Unnamed variables are also useful in `catch`, lambdas, and try-with-resources:

```java
try {
    int number = Integer.parseInt(input);
    System.out.println(number);
} catch (NumberFormatException _) {
    System.out.println("Input is not a number");
}

java.util.function.Consumer<String> task = _ -> System.out.println("Task started");
task.accept("unused input");

try (var _ = new java.io.FileReader("input.txt")) {
    System.out.println("Resource opened");
}
```

In the lambda example, the input parameter is unnecessary for the lambda body. In try-with-resources, the resource is still closed automatically upon exiting the block even without needing a reference to a resource variable. The try-with-resources snippet is a code fragment inside a method that declares handling for `IOException`.

### Ignoring Components of a Record Pattern

An unnamed pattern helps match a component of a record without creating a variable for that component. The following example only needs the coordinates of `Point`, not the color of `ColoredPoint`:

```java
class PatternDemo {
    record Point(int x, int y) {}
    record ColoredPoint(Point point, String color) {}

    static int xCoordinate(Object value) {
        if (value instanceof ColoredPoint(Point point, _)) {
            return point.x();
        }
        return -1;
    }
}
```

The pattern `ColoredPoint(Point point, _)` requires the object to match the `ColoredPoint` record while also matching the `point` component. The `color` component is still checked against the record structure, but no variable is created for use. This style makes it clear that color does not participate in the computation.

Unnamed patterns can also be used in `switch` when only type discrimination is needed without the value:

```java
sealed interface Employee permits Salaried, Freelancer {}
record Salaried(String name, long salary) implements Employee {}
record Freelancer(String name) implements Employee {}

class EmployeeDemo {
    static String category(Employee employee) {
        return switch (employee) {
            case Salaried salaried -> "Salaried: " + salaried.name();
            case Freelancer _ -> "Freelancer";
        };
    }
}
```

### When to Use

- Use `_` when a variable is declared solely because syntax requires it and its value is unnecessary.
- Use an unnamed pattern when matching the structure or type of data without needing to retain a component for further processing.
- Keep meaningful names for any value that will be read, passed along, or used in conditions. `_` is not a shorthand for a variable you still intend to access later.

This feature is a final part of the language as of Java 22, so `--enable-preview` is not required.

## 4. Launch Multi-File Source-Code Programs – JEP 458

### Running Multiple Source Files Directly

Java has supported running a single source file directly with `java` since JDK 11. JEP 458 extends that mode in JDK 22 so the launcher can locate, compile, and load other source files that the main file depends on.

Suppose a directory has the following structure:

```text
demo/
├── Main.java
└── greeting/
    └── Greeter.java
```

File `greeting/Greeter.java`:

```java
package greeting;

public class Greeter {
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

File `Main.java`:

```java
import greeting.Greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("Java 22"));
    }
}
```

Run from inside the `demo` directory:

```bash
java Main.java
```

The launcher recognizes `Main.java` as a source file, compiles the main file along with the necessary referenced source files, and runs the program. Secondary files must reside at paths matching their packages so the launcher can locate them.

If the program uses external libraries, provide JARs via the classpath:

```bash
java --class-path "lib/*" Main.java
```

### Limitations and Use Cases

Multi-file source-code launch mode is well-suited for learning Java, creating multi-class examples, trying out APIs, or writing small internal utilities. It lets learners split classes across multiple files without needing to set up a manual compilation step yet.

This remains the launcher's source-file mode. For applications requiring dependency management, testing, packaging, annotation processing, multiple source sets, or artifact publishing, continue using an appropriate build workflow such as Maven or Gradle. This feature does not automatically search for or download third-party libraries; the classpath or module path still must be configured.

## 5. Region Pinning for G1 – JEP 423

### Why Is Pinning Needed?

A garbage collector can move objects on the heap to compact free memory. However, when native code holds a direct pointer to a Java array inside a JNI critical region, the JVM must guarantee that the pointed-to object is not moved until the pointer is released.

JNI provides function pairs such as `GetPrimitiveArrayCritical()` and `ReleasePrimitiveArrayCritical()` to acquire and release this access. The code between the two calls is a critical region; native code must obey strict restrictions and exit this region promptly.

Before G1 supported region pinning, holding a pointer inside a critical region could force G1 to delay garbage collection. JEP 423 lets G1 continue collecting other regions of the heap while keeping the necessary objects in stable locations.

### How It Works and Its Impact

G1 divides the heap into many regions. When JNI needs to keep an object from moving, G1 pins the region containing that object. During garbage collection, G1 can continue processing other eligible regions; the region with pinned objects will not be evacuated in a way that invalidates native pointers.

This helps reduce wait times and latency in applications using JNI critical regions. Several consequences to understand:

- This is an internal change in G1, not a Java API that applications call.
- The feature applies only to G1; do not generalize this behavior to all garbage collectors.
- Pinned objects cannot be moved during the corresponding collection. Modern GC logs may still record `Evacuation Failure: Pinned`; that region can be reconsidered for collection in a later cycle.
- JNI code must still release pointers properly and must not hold critical regions for long. Region pinning does not remove JNI's constraints.

If you are analyzing latency in an application using G1 and native code, you can enable GC logging to observe evacuation events:

```bash
java -Xlog:gc -jar application.jar
```

No extra flag is needed to enable region pinning. When the JVM uses G1, this mechanism applies automatically in eligible pinning scenarios.

## 6. Choosing the Right Feature for the Job

| Need | Feature to Learn | Reason |
|---|---|---|
| Call C/C++ libraries, access native memory | FFM | Provides the official Java API for foreign functions and foreign memory. |
| Write loops, lambdas, or patterns with unused data | Unnamed Variables & Patterns | Eliminates dummy variables like `ignored` and clearly expresses ignored data. |
| Split an example into multiple files while running quickly | Multi-File Source-Code Launch | The launcher automatically compiles secondary source files following package structure. |
| Analyze GC latency in apps using JNI with G1 | Region Pinning for G1 | Explains how G1 handles objects that must stay stationary during critical regions. |

The two language features and FFM are knowledge you can apply directly in source code. Multi-file launch is a tool supporting the development workflow. Region pinning matters when analyzing JVM and native code interaction; most pure-Java applications do not need to configure or directly invoke this feature.

## 7. Compatibility and Learning in Modern JDKs

| Feature | First Version | Preview Required? | Notes for Current Use |
|---|---:|---|---|
| FFM API | Java 22 | No | Uses package `java.lang.foreign`; grant native access to modules calling restricted methods. |
| Unnamed Variables & Patterns | Java 22 | No | `_` is a reserved keyword for unnamed declarations and unnamed patterns. |
| Multi-File Source-Code Launch | Java 22 | No | Use `java Main.java`; ensure secondary source files match package structure. |
| G1 Region Pinning | Java 22 | No | Automatic G1 mechanism when handling JNI critical regions. |

When reading Java 22 documentation, distinguish the final features in this lesson from other proposals that appeared as preview or incubator in the same release. The four items here achieved final status in Java 22 and continue to be documented in modern JDKs. For new projects, use a still-supported JDK version and check the documentation for that exact version, especially when integrating native code or relying on garbage collector behavior.

## References

- [JEP 454 – Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 456 – Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [JEP 458 – Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [JEP 423 – Region Pinning for G1](https://openjdk.org/jeps/423)
- [Foreign Function and Memory API – Java SE 25](https://docs.oracle.com/en/java/javase/25/core/foreign-function-and-memory-api.html)
- [Restricted Methods and Native Access – Java SE 25](https://docs.oracle.com/en/java/javase/25/core/restricted-methods.html)
- [Unnamed Variables and Patterns – Java SE 22](https://docs.oracle.com/en/java/javase/22/language/unnamed-variables-and-patterns.html)
- [Launching Multi-File Source-Code Programs – dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
- [G1 Garbage Collector – Java SE 25](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html)
