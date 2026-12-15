# Java 6 Capabilities Still Used in Modern Java Programming

## 1. Learn Useful Capabilities, Do Not Freeze Applications at JDK 6

Java 6 added and standardized many tools for building applications, libraries, and developer tooling: invoking the compiler via an API, processing annotations at compile time, discovering service providers, integrating scripting, and expanding data access and data structures.

These capabilities are still present in modern Java, but they must be used according to the contracts and packaging of the deployed JDK.

Three things must be separated:

- **Capability:** what kind of problem does it solve?
- **API:** the Java interface used to request that capability.
- **Implementation and environment:** does a provider, driver, module, or operating system actually supply it?

For example, having a scripting API does not mean a JavaScript engine is installed. Having a compiler API does not mean a minimal runtime includes a Java compiler. Having a desktop API does not mean a container has a display and default applications.

This orientation lesson focuses only on contracts that still apply. The examples run on JDK 17+, combining modern syntax when useful; the Java 6 name describes the origin of the capability group, not a requirement to compile with JDK 6.

## 2. Capability Map by Place in the Application

```text
When building the application
    -> Compiler API, annotation processing

When loading extension components
    -> ServiceLoader and SPI

When processing data
    -> JDBC, StAX, ordered data structures, Unicode normalization

When integrating with the environment
    -> Scripting API, Console, desktop/Swing depending on context
```

Not every application needs every branch. A server-only web service might need JDBC and ServiceLoader but have no reason to call Desktop. A code-generation library might need annotation processing without needing to compile code while serving requests.

The first goal is knowing how to place each tool at the right stage and within the right boundary.

## 3. Java Compiler API: Invoking the Compiler from a Java Program

### Capabilities

`javax.tools.JavaCompiler` provides a standard interface to request compilation, receive diagnostics, and manage compiler inputs/outputs.

It is useful for developer tools, checking generated code, controlled learning environments, or systems that need to compile according to a designed pipeline. There is no need to depend directly on internal compiler classes for a basic compilation API.

Components to recognize:

| Component | Role |
| --- | --- |
| `ToolProvider` | Locates the compiler tool in the current runtime |
| `JavaCompiler` | Creates a compilation task |
| `DiagnosticCollector` | Collects structured error/warning messages |
| `StandardJavaFileManager` | Manages files according to the compiler implementation |
| `JavaFileObject` | Represents a unit of data for the tool |

The contract is described in the [JavaCompiler API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html).

### Modern Conditions to Check

`ToolProvider.getSystemJavaCompiler()` can return null when no suitable compiler is present. Check the result instead of assuming every Java process is a full JDK.

You must specify the classpath/module path, target version, output destination, timeouts, and file manager lifecycle. Successful compilation also does not mean the compiled code is safe to run.

If handling untrusted code, a separate class loader does not by itself create a complete isolation environment. Resource allocation, time limits, and execution isolation are separate system concerns.

## 4. Annotation Processing: Moving Checks and Code Generation to Build Time

### Different from Reading Annotations via Reflection

An annotation can be processed at compile time to verify contracts or generate additional code/resources. This differs from a library reading annotations while the application is running.

The `javax.annotation.processing` and `javax.lang.model` APIs allow processors to work on the program model instead of having to load every application class for reflection.

Example use cases:

- Detect an invalid declaration style and report an error at the source location.
- Generate mapping code or implementation classes according to a contract.
- Produce metadata for another tool at build time.

Roles such as `Processor`, `ProcessingEnvironment`, `Messager`, and `Filer` are in the [Annotation Processing API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/package-summary.html).

### Applying to Modern Builds

A processor is code executed during the build. You must choose dependencies and configure processors intentionally, not treat every JAR on the classpath as something that should be allowed to participate in code generation.

On modern javac, annotation processing is requested through appropriate configuration such as processor, processor path/module path, or processing options. Do not assume an old guide about automatic processor discovery will behave identically across all JDKs. See [javac: Annotation Processing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html#annotation-processing).

Generated code needs a clearly defined output directory, reproducibility, and build participation. Do not let a processor silently modify user-owned source files if the tool contract is output generation only.

## 5. ServiceLoader: Separating Service Interfaces from Providers

### Model

```text
Application knows the service interface
               |
         ServiceLoader
               |
  Providers implemented in the environment
```

The application references the contract, while libraries supplying implementations can be packaged independently. This is a foundation for building extension points without hard-coding every implementation class in the calling code.

On the classpath, providers can register via `META-INF/services` resources. In the modern module system, there is also the `uses` and `provides ... with ...` contract.

Points to remember:

- No providers might be found.
- Multiple providers might exist; a selection policy is required.
- Provider loading can happen on demand.
- Misconfiguration/broken providers can fail during iteration, not only when creating the ServiceLoader.

The current contract is in the [ServiceLoader API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html).

Do not rely on the "first provider" as a business priority if ordering is not defined by the application. Nor treat provider discovery as a sandbox: a provider is code that can be loaded and executed.

## 6. JDBC 4: Data Access Foundation Still Used Daily

JDBC predates Java 6; Java 6 brought JDBC 4 with capabilities such as provider-based driver discovery and expanded connection/data contracts.

In modern applications:

- A JDBC driver matching the database and JDK is still required.
- Properly registered drivers can be discovered without requiring hard-coded class loading everywhere.
- The class loader, classpath, or module path still determines whether a driver is visible.
- `DataSource` is the appropriate connection entry point for many application designs; connection pooling is a specific component/configuration, not an automatic consequence of calling JDBC.

How DriverManager locates drivers and the role of DataSource are described in the [DriverManager API](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/DriverManager.html).

Learning JDBC 4 capabilities does not replace current responsibilities: parameterized statements, transactions, timeouts, resource closing, error handling, and credential management. Having a driver JAR does not prove the connection, permissions, or schema are right.

Do not confuse "automatic driver discovery" with "everything configures itself."

## 7. Ordered Data Structures and Double-Ended Queues

### NavigableMap and NavigableSet

When you need an element near a threshold, instead of scanning the entire collection, you can use ordered lookup operations:

| Lookup | Meaning |
| --- | --- |
| `lower...` | Strictly less than threshold |
| `floor...` | Less than or equal to threshold |
| `ceiling...` | Greater than or equal to threshold |
| `higher...` | Strictly greater than threshold |

Examples: finding the pricing tier with the lowest applicable threshold for a value; finding the nearest timestamp before/after; taking a key range with inclusive/exclusive bound rules.

`NavigableMap` specifies these contracts in the [current API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

You must understand comparators and key consistency. `TreeMap` is not automatically safe for concurrent updates. When an ordered structure is needed across multiple threads, consider an appropriate concurrent implementation and compound operation contracts.

### Deque and ArrayDeque

Deque represents a double-ended queue, supporting explicit insertion/removal at the head or tail. ArrayDeque fits many single-threaded stack/queue uses, does not accept null, and is not synchronized.

If waiting when empty/full or exchanging items across threads is needed, do not just rename a variable to "queue"; use a structure with an appropriate concurrent/blocking contract. Ordered data and synchronization mechanisms are two different concerns.

## 8. StAX: Reading XML as an Event Stream

Streaming API for XML lets the application actively pull through XML data. It offers a cursor API and an event API instead of requiring the entire tree to be built in memory.

It is useful when processing large XML data or when only a sequential partial read is needed. StAX does not mean total memory is always small: if the application still collects every element into a large list, application code itself retains all the data.

Two questions to ask:

1. Does the streaming read model fit the data access pattern?
2. Do the parser and application have appropriate data limits, error handling, and external resource access policies?

Do not let input documents control external resource access without an explicit allow policy. Streaming capability does not replace secure XML configuration.

The reader/writer/factory groups are described in the [StAX API](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/package-summary.html).

## 9. Scripting API Still Exists, but the Engine Is a Separate Dependency

`javax.script` standardizes finding and using script engines, passing objects via Bindings, and invoking optional capabilities.

Distinguish between:

| Component | What it provides |
| --- | --- |
| Scripting API | Integration interface in the Java application |
| Script engine | Language implementation and script execution |
| Script | Program processed by the engine |
| Execution policy | Granted permissions, resources, timeouts, and data scope |

`ScriptEngineManager` may find no engines. `getEngineByName(...)` may return null. `Compilable` or `Invocable` capabilities are not required on every engine; actual capabilities must be checked.

Engine discovery and extension contracts are in the [javax.script API](https://docs.oracle.com/en/java/javase/25/docs/api/java.scripting/javax/script/package-summary.html).

Do not write examples relying on an implicit engine bundled in the JDK and treat that as a property of the API. Nor treat script eval as a safe way to run arbitrary user-submitted content. The execution environment must be designed and controlled separately.

## 10. Text Utilities and Environment Interaction

### Normalizer

Two Unicode representations can look identical yet have different code point sequences. Normalizer helps convert to a canonical form such as NFC when the data contract requires it.

Normalization does not mean stripping diacritics, changing case, or making every identifier safe. You must decide which data is normalized and when, especially if data involves signatures or requires preserving exact representation.

See the [Normalizer API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html).

### Console

Console provides interaction with the console device if the environment has one. `System.console()` can return null in IDEs, background jobs, or CI.

Reading passwords with the appropriate API does not replace the responsibility of managing the character array lifecycle and not logging secrets. Do not assume a background service has a user waiting to enter input.

Environment conditions are described in the [Console API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html).

### Desktop and SwingWorker

In desktop applications, Desktop integrates with OS capabilities such as opening files or URIs with registered applications. You must check platform and action support before use; do not treat it as an always-available server utility. See the [Desktop API](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Desktop.html).

SwingWorker supports background work and GUI updates following the Swing threading model. Long tasks should not run on the Event Dispatch Thread; Swing component updates must follow EDT rules. This is a model for Swing UIs, not a reason to replace every service executor with SwingWorker. See the [SwingWorker API](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingWorker.html).

## 11. Java 17+ Example: Observing Capabilities and Using APIs by Contract

The following program:

- Looks up a tier by threshold using NavigableMap.
- Processes both ends of a task list with Deque.
- Verifies a Unicode normalization operation.
- Queries whether the runtime has a compiler and how many script engines are found.

It does not compile/run external code, connect to a database, or launch desktop applications.

Save as `Java6CapabilitiesDemo.java`:

```java
import java.text.Normalizer;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;
import javax.script.ScriptEngineManager;
import javax.tools.ToolProvider;

public class Java6CapabilitiesDemo {
    public static void main(String[] args) {
        NavigableMap<Integer, String> bands = new TreeMap<>();
        bands.put(0, "BASIC");
        bands.put(100, "STANDARD");
        bands.put(1_000, "BULK");
        Map.Entry<Integer, String> selected = bands.floorEntry(750);
        if (selected == null) {
            throw new IllegalStateException("No matching band");
        }
        System.out.println("band=" + selected.getValue());
        System.out.println("descendingKeys=" + bands.descendingKeySet());

        Deque<String> tasks = new ArrayDeque<>();
        tasks.addLast("import");
        tasks.addLast("validate");
        System.out.println("nextTask=" + tasks.removeFirst());
        System.out.println("remaining=" + tasks);

        String composed = Normalizer.normalize(
                "e\u0301", Normalizer.Form.NFC);
        System.out.println("normalizedEquals="
                + composed.equals("\u00E9"));

        System.out.println("compilerAvailable="
                + (ToolProvider.getSystemJavaCompiler() != null));
        System.out.println("scriptFactoryCount="
                + new ScriptEngineManager().getEngineFactories().size());
    }
}
```

Compile and run:

```shell
javac -Xlint:all -Werror Java6CapabilitiesDemo.java
java Java6CapabilitiesDemo
```

Stdout on a full JDK 17 with no extra script engine installed:

```text
band=STANDARD
descendingKeys=[1000, 100, 0]
nextTask=import
remaining=[validate]
normalizedEquals=true
compilerAvailable=true
scriptFactoryCount=0
```

The first five lines verify data created within the program. The last two lines are environment discovery results; they can change when the runtime lacks a compiler or has additional engine providers.

`scriptFactoryCount=0` does not mean the Scripting API is broken. It means the manager found no factories in the current discovery scope. Similarly, `compilerAvailable=false` calls for reviewing runtime components, not calling an internal API to bypass the check.

## 12. Modern Packaging: Having the API Is Not Enough

The module system arrived after Java 6. When deploying on a modern JDK, you may encounter modules such as:

| API Group | Related Modern Module |
| --- | --- |
| Collections, ServiceLoader, Console, Normalizer | `java.base` |
| Compiler API and annotation processing | `java.compiler` |
| JDK javac implementation | `jdk.compiler` |
| JDBC | `java.sql` |
| StAX | `java.xml` |
| Scripting API | `java.scripting` |
| AWT/Swing/Desktop | `java.desktop` |

The module containing the API and the module containing a specific implementation can differ. External drivers/providers still need to be packaged properly.

Do not conclude an API has been removed just because a minimal runtime omits its module. Nor assume every technology once bundled with an older JDK release is still shipped by the current JDK. Always check the documentation of the specific API and artifacts in use.

## 13. Choosing a Starting Point by Real Need

| Need | Capability to Explore First |
| --- | --- |
| Build tools that inspect or compile code | JavaCompiler and diagnostics |
| Compile-time checking/code generation | Annotation processing |
| Load multiple implementations by contract | ServiceLoader |
| Database access | JDBC/driver/DataSource |
| Find elements near a threshold or in a range | NavigableMap/NavigableSet |
| Read XML sequentially | StAX |
| Intentionally embed a scripting language | Scripting API with a chosen engine |
| Compare text in canonical form | Normalizer per data policy |
| Interactive CLI applications | Console and handling missing console |
| Swing/desktop applications | EDT, SwingWorker, Desktop capabilities |

This is a selection guide, not a requirement that every application use the entire list.

For each tool, learners should be able to answer: what are the inputs, what environmental conditions are required, what errors must be handled, who owns the resources, and what evidence demonstrates correct behavior.

## 14. Self-Check

1. Why is learning APIs introduced in Java 6 still valuable? **Many foundational contracts are still used, but they must be applied according to the current environment.**
2. Does having the Scripting API guarantee a specific language engine is present? **No.**
3. Is annotation processing the same as reading annotations at application runtime? **No; the phase and processing contract differ.**
4. Does ServiceLoader always find exactly one provider? **No; missing and multiple providers must be handled.**
5. Does automatic driver discovery replace transaction and resource management? **No.**
6. Does streaming XML automatically guarantee low memory and safe input? **No; application data retention and parser configuration still matter.**
7. Does the Desktop API always work inside a container? **No; it depends on modules, platform, and environment capabilities.**
8. Is getting a sample to run sufficient evidence for production deployment? **No; providers, errors, resources, and system policies must still be verified.**
