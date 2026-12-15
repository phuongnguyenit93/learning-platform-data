# Relationships Between Data Structures, Compiler Tools, and System Integration

## 1. Three Knowledge Areas Serving One Program

A Java application typically has to do three distinct things: organize data for processing, turn source code into an executable program, and exchange data with the external environment. Data structures, compiler tools, and system integration address those three needs respectively.

Imagine a service that receives records, classifies them by score, and writes results to a database:

- Data structures represent pending records and classification thresholds in memory.
- Compiler tools check Java code, produce class files, and provide extension points for developer tooling.
- The integration layer reads records from an external source, converts them into the Java model, and writes results through a contract suitable for the target system.

These three areas connect through data models and contracts, but operate at different stages. Understanding that distinction helps ask the right question when designing or debugging: is data organized improperly, is the code invalid, or did communication with another system fail?

In the context of the Java 6 topic, this lesson uses foundations introduced in that era that remain valuable today, such as `Deque`, `NavigableMap`, `JavaCompiler`, and annotation processing. Examples run on **JDK 17 or later**; installing or deploying a Java 6 environment is not required.

## 2. Distinguishing the Program Creation Flow and the Data Flow

There are two separate flows to examine.

### Program Creation Flow

```text
Java source code + library dependencies + tool configuration
                       |
                       v
              Compile / type-check
                       |
                       v
                   .class files
                       |
                       v
         Package and deploy to runtime environment
```

The compiler checks what can be determined from the source code and the provided type information. For example, calling a nonexistent method or assigning a `String` to an `int` variable is caught before execution.

A build process can also run annotation processors to validate models or generate additional code. Checking, code generation, and running the application are activities with different inputs, outputs, and timings. An annotation does not create behavior by itself: a tool or runtime code must read and process it.

### Data Flow at Application Runtime

```text
External source: file / network request / database
                       |
                       v
      Receiver: read, convert, validate input
                       |
                       v
                Typed Java model
                       |
                       v
       Data structures + algorithms + business rules
                       |
                       v
      Exporter: convert and send output externally
```

External data only appears when the program runs. Successful compilation does not prove that a newly received record has a valid score, a remote service is up, or a database account has write permission.

The two flows meet at the **contract**. Source code defines data types and permitted operations; integration must transform external data into values that satisfy that contract before core processing uses them.

## 3. Data Structures Determine How Memory Work Happens

A data structure is not just a container for multiple elements. It expresses the relationships and operations the program needs.

| Program Need | Suitable Model to Consider | Question to Clarify |
| --- | --- | --- |
| Keep records in order of arrival | Queue, possibly `Deque` as FIFO | Which end inserts and which removes? |
| Look up closest threshold not exceeding score | `NavigableMap` with ordered keys | Is the threshold inclusive or exclusive of equal scores? |
| Find record by identifier | `Map` | If two records share an ID, overwrite or report error? |
| Deduplicate values | `Set` | By what criteria are two values considered equal? |

FIFO means "first in, first out." With a `Deque`, adding at the tail via `addLast` and removing from the head via `removeFirst` expresses that policy. If replaced with adding at the head and removing from the head, the program switches to last-in, first-out processing. The same container type can still produce different behavior if used differently.

`NavigableMap` supports querying by a key's position in the ordering. For example, `floorEntry(85)` finds the mapping with the greatest key less than or equal to 85. If no key satisfies the condition, the method returns `null`. This is a threshold lookup; it is not finding the closest key by absolute distance. [NavigableMap documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html)

An important point for integration is the **meaning of ordering**. The order in which rows arrive, ascending score order, and event occurrence timestamps are three different relationships. Choosing a collection does not automatically make those three relationships match.

For example, inserting query results into a queue only preserves the order supplied by the source. If a stable business order is required, the source contract must define that order or the program must sort explicitly.

It is also necessary to distinguish memory from durable storage. An in-process queue does not automatically retain records after the process stops. If work must not be lost when a server crashes, persistent storage or a durable queue must be designed at the system boundary.

## 4. Compiler Tools Bridge Code Models to Executable Programs

In everyday use, developers invoke `javac` directly or through a build tool. When compilation needs to be integrated into a Java tool, the `javax.tools.JavaCompiler` API provides an interface to invoke the compiler and receive diagnostics. [JavaCompiler documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html)

The connection with data structures shows up in two directions:

1. Source code declares types such as `Deque<Item>` or `NavigableMap<Integer, String>`; the compiler checks the use of those types.
2. Developer tools can collect error messages, element models, or analysis results into data structures to filter, sort, and present them.

This is not a substitute for business validation. `new Item("A", 150)` can still be well-typed if the constructor takes `int`; the condition "score must be from 0 to 100" needs to be expressed with appropriate checks.

Annotation processing is another integration point. The `javax.annotation.processing` API lets tools interact with annotation processors; components such as `Filer` and `Messager` support creating files and emitting messages. From the declared model, a specific processor can generate conversion code or check conventions if configured to participate in the build. One should not assume every annotation is processed at compile time or has an effect at runtime. [Annotation Processing API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/package-summary.html)

Limits to remember:

- Generated code still must be checked and packaged like the rest of the program.
- Type checking does not verify the trustworthiness of an external server.
- Allowing users to submit Java code to compile and run is a separate security requirement. The compiler API does not provide a safe isolation sandbox for untrusted code.
- An annotation processor is tool code executed during the build; its source and configuration must be managed like other build components.

### Having a JVM Does Not Guarantee Having a Compiler

`ToolProvider.getSystemJavaCompiler()` can return `null` when the environment does not provide a compiler. Therefore, an application that only needs to run compiled code should not be forced to require a compiler inside. If a feature truly needs this API, it must check the environment condition and handle a missing tool. [ToolProvider documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html)

This separates deployment responsibilities: what tools does the build environment need, and what components does the runtime environment need? A compiler availability check should not accidentally become a startup requirement for every service.

## 5. System Integration Connects Java Contracts to External Contracts

In this lesson, a "receiver" or "exporter" is the code bridging to an external source or destination. Collectively they can be called adapters, matching the adapter concept.

For example, core processing needs a list of records:

```text
Java contract:
    load() returns valid Items

Concrete source could be:
    data file
    database
    remote service
    fixed fixture data for testing
```

Each source has its own rules for format, encoding, access permissions, and errors. The receiver is responsible for handling those differences and providing a model the core understands.

For databases, JDBC provides the API for accessing and processing data, while a specific driver handles connecting to the corresponding source. Having the API in code does not mean a suitable driver, valid address, or valid permissions are present. Feature support must also be checked against the driver in use. [java.sql overview](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/package-summary.html)

The integration boundary should answer at least the following questions:

| Aspect | Example Decision to Make Explicit |
| --- | --- |
| Conversion | Is a non-numeric score string reported as an error or skipped? |
| Validity | Where is a score outside 0..100 rejected? |
| Identity | Are two records with the same ID two events or one duplicate record? |
| Ordering | What order does the source guarantee? |
| Errors | Does a dropped connection fail the whole batch or only part? |
| Resources | Who closes connections, input streams, and query objects? |
| Volume | Read everything into memory or process in chunks? |

Core data structures should serve business operations. External wire formats should serve exchange contracts. Avoid accidentally turning an implementation class name like `TreeMap` into a protocol requirement.

Similarly, a valid Java type does not guarantee an external write succeeded. If an item has been removed from a queue but the database write fails, the program must have a policy to retain, retry, or report failure. Swapping a collection does not solve atomicity between in-memory operations and operations in another system.

## 6. Runnable Example: Receiving, Organizing, and Classifying Records

The following program uses a fixed data source for reproducible results without needing a server or database. The fixed source represents the receiving contract; this is not yet a networking or JDBC example.

Decisions in the example:

- Each `Item` must have a non-blank ID and a score within 0..100.
- Records are processed in the order supplied by the source.
- Thresholds 0, 60, and 80 start the BASIC, STANDARD, and PRIORITY bands respectively.
- The PRIORITY label is only a classification result; it does not change processing order.
- At the end of the program, a separate check reports whether a compiler is available via `ToolProvider`.

Save the file as `IntegrationMapDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.NavigableMap;
import java.util.TreeMap;
import javax.tools.ToolProvider;

public class IntegrationMapDemo {
    record Item(String id, int score) {
        Item {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("id is required");
            }
            if (score < 0 || score > 100) {
                throw new IllegalArgumentException("score must be 0..100");
            }
        }
    }

    interface ItemSource {
        List<Item> load();
    }

    public static void main(String[] args) {
        ItemSource source = () -> List.of(
                new Item("A", 85),
                new Item("B", 40));

        NavigableMap<Integer, String> bands = new TreeMap<>();
        bands.put(0, "BASIC");
        bands.put(60, "STANDARD");
        bands.put(80, "PRIORITY");

        Deque<Item> pending = new ArrayDeque<>(source.load());
        while (!pending.isEmpty()) {
            Item item = pending.removeFirst();
            String band = bands.floorEntry(item.score()).getValue();
            System.out.println(item.id() + "=" + band);
        }

        boolean compilerAvailable =
                ToolProvider.getSystemJavaCompiler() != null;
        System.out.println("compilerAvailable=" + compilerAvailable);
    }
}
```

Using JDK 17 or later, run from the directory containing the file:

```shell
javac --release 17 IntegrationMapDemo.java
java IntegrationMapDemo
```

With a full JDK providing a compiler to `ToolProvider`, stdout is:

```text
A=PRIORITY
B=BASIC
compilerAvailable=true
```

If running the class file in an environment that does not provide a compiler through this API, the last line may be `compilerAvailable=false`. The two classification lines have the same meaning; the program does not invoke dynamic compilation.

### Reading the Output Across Three Roles

**Data structures:** `ArrayDeque` is created from the source list, so it preserves the traversal order A then B. `removeFirst()` takes each element from the front. Checking `isEmpty()` before removing prevents the loop from calling head removal on an empty queue.

`TreeMap` keeps threshold keys in numeric order. For score 85, `floorEntry` selects key 80; for score 40, it selects key 0. Because scores are validated non-negative and the map always has threshold 0, the lookup result in the example is not `null`.

**Compiler tools:** the `javac` command checks and generates executable code for the entire example. `--release 17` sets the language level, class file format, and corresponding platform API surface for this compilation; it does not automatically install external libraries or validate business data. Calling `ToolProvider` in `main` only checks the tool's presence and does not perform another compilation. [javac command documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)

**Integration:** `ItemSource` is the receiving contract. The core needs `List<Item>` without needing to know how records are read. A fixed source lets you test the algorithm without external connection dependencies. When replacing the source, guarantees around validity, order, and data meaning must still be preserved.

The `Item` constructor shows a business constraint checked upon object creation. It does not prove the ID is unique across the whole dataset; uniqueness, if needed, requires checking across the dataset or at the storage layer.

### Guarantees the Example Does Not Yet Provide

The example does not bound the number of records, persist the queue durably, or handle concurrency. `ArrayDeque` forbids `null` elements and does not guarantee thread safety under concurrent access. Those conditions must be accounted for when replacing the fixed source with a real source. [ArrayDeque documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)

If the number of records can be very large, a `load()` contract returning an entire `List` may be unsuitable. In that case, chunked reading, bounding pending data, and managing resource lifetimes must be designed. That is an integration contract change, not merely swapping a collection class.

## 7. Placing Checks and Error Handling in the Right Spot

A good practice is tying each check to the information it actually has.

| Situation | Place With Information to Handle | Why |
| --- | --- | --- |
| Calling a nonexistent method on `Item` | Compiler | Types and method signatures are present in code |
| Input line has score `"abc"` | Receiver | Actual data must be read to know conversion fails |
| Score is 150 | Model validation or business rule | This is a value constraint, not just an `int` type constraint |
| Two records have the same ID | Component with appropriate data scope | A single object does not see all identities |
| No threshold found | Configuration and classification layer | Depends on table contents and input value domain |
| Database connection drops | Integration layer and use-case policy | Must know what tasks completed and whether retries are safe |

In particular, retrying does not merely mean "put the item back into the queue again." If the target system already wrote successfully but the response was lost, resending can create duplicates. A request-identity contract or an explicit deduplication policy is required. An "exactly once" guarantee cannot be inferred from a local collection.

When diagnosing, error info should retain context: record ID, current step, input vs. connection error, and completed actions. Do not log connection secrets into user-facing messages.

## 8. Common Misconceptions

### "If it compiles, the data is validated"

Compilation verifies part of program validity under language and type rules. Data arriving after compile time still must be converted, validated, and error-handled.

In the example, type `int` allows many values outside 0..100. The constructor is what enforces the domain constraint.

### "Having an in-memory queue means having a queuing system"

A local data structure helps organize work inside a single process. A durable queuing system must also solve persistence, acknowledgments, recovery, and multiple participants. Those are additional contracts.

### "Using generics guarantees external data is valid"

`List<Item>` helps check list usage in typed code. It does not automatically turn an arbitrary JSON string or file line into valid `Item` instances. Conversion and value constraints are still needed.

### "Annotations are always read via reflection at runtime"

A tool may process annotations at build time; another component may read metadata at runtime if the annotation and usage mechanism permit it. You must identify who reads them, when, and with what effect. Do not treat the two mechanisms as one.

### "Every JVM can invoke the compiler"

The ability to run class files and the ability to provide a compiler via API are two separate conditions. Check the actual environment instead of ignoring the case where `ToolProvider` returns `null`.

## 9. Practice to Reinforce the Relationships

### Exercise 1: Check Threshold Boundaries

Replace the two records with four records having scores 59, 60, 79, and 80. Predict the labels before running.

Classification results must be BASIC, STANDARD, STANDARD, and PRIORITY respectively. Scores equal to a threshold belong to the band starting at that threshold because `floorEntry` is used.

### Exercise 2: Separate Ordering from Classification

Swap the order of A and B in the source list without changing scores.

B will be printed before A, yet B remains BASIC and A remains PRIORITY. This demonstrates that the queue governs processing order while the threshold map governs labels.

### Exercise 3: Identify Error Detection Stage

Try changing `new Item("A", 85)` to `new Item("A", 150)`.

The program remains well-typed at the instantiation expression, but throws `IllegalArgumentException` when the constructor runs. The source is constructed during `load()` and fails before the classification loop starts.

Next, change the call `item.score()` to `item.unknownScore()`. This error is caught by the compiler because `Item` does not declare that method.

### Exercise 4: Design a Real Source on Paper

Suppose the fixed source is replaced with database data. Before writing connection code, describe:

1. Which columns form an `Item` and how missing values are handled.
2. The order of records the source returns.
3. Who closes resources after reading.
4. What to do if reading succeeds partially and then fails.
5. Whether the entire list needs to be loaded or read in batches.

A good answer separates model rules, in-memory data organization, and connection responsibilities. Changing the source should not silently change the meaning of scores, record IDs, or classification thresholds.

After these exercises, articulate a record's journey in your own words: where it is read and validated, which structure holds and looks it up, what the compiler already verified, and what can only be confirmed at runtime. That is the foundation for studying each API group deeply while keeping the whole program picture in view.
