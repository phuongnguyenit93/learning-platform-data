# Using JFR to Compare Allocations of mapMulti, flatMap, and the Record Model

Java 16 introduced **Stream.mapMulti()**, a transformation operation that lets each input element emit zero, one, or more output elements through a **Consumer**. It can be a fitting alternative to **flatMap()** when each element produces only a small number of results. However, allocation benefits depend on the implementation, data, and actual workload.

Records also frequently appear in Stream pipelines to represent input data or intermediate results. Records provide concise data-carrier declarations and component-based equality, but they do not automatically eliminate object allocations or guarantee smaller objects than regular classes.

This lesson shows how to use Java Flight Recorder (JFR) to find allocation hot spots in a pipeline, design a fair comparison between **flatMap()** and **mapMulti()**, and compare a record against an equivalent immutable class. JFR helps locate the code paths creating objects; JMH with the GC profiler measures normalized allocation per operation.

## 1. Why Measure Allocations of a Stream Pipeline?

A Stream pipeline can create several kinds of objects during processing:

- Objects representing the pipeline and intermediate stages.
- Sub-streams created inside a **flatMap()** mapper.
- Data results such as DTOs, records, or wrappers.
- Collections and arrays used to hold results after the terminal operation.
- Auxiliary objects created by libraries or application code inside the mapper.

Not every object created in source code necessarily becomes an actual heap allocation. The JIT compiler can inline methods and eliminate some allocations via escape analysis or scalar replacement if an object does not need to exist as an independent object. Therefore, it is important to observe the application once JIT-optimized under representative runtime conditions.

When a pipeline is slow or creates GC pressure, ask specific questions:

1. Do allocations come from Stream stages or from the result objects?
2. Does **flatMap()** create significant overhead compared to **mapMulti()** in this workload?
3. Are result records a major allocation source, or is the number of created records inherent to business requirements?
4. Do allocations increase GC or latency?
5. Does a change reduce allocated bytes per request or per operation?

JFR and JMH answer different questions. JFR helps locate allocation sources in a running application; JMH quantitatively compares small code snippets in a controlled benchmark environment.

## 2. How Do mapMulti() and flatMap() Differ?

Both support one-to-many transformations and flattening the results.

### flatMap()

**flatMap()** accepts a mapper that returns a Stream. The elements of each sub-stream are concatenated into the resulting Stream:

~~~java
import java.util.Arrays;

List<String> words = List.of("java stream", "record api");

List<String> tokens = words.stream()
    .flatMap(text -> Arrays.stream(text.split(" ")))
    .toList();
~~~

For each input element, the mapper creates a sub-stream. The pipeline then consumes the elements of that sub-stream.

### mapMulti()

**mapMulti()** accepts a mapper along with a Consumer to emit resulting elements. The mapper may invoke the Consumer zero, one, or multiple times:

~~~java
List<String> words = List.of("java stream", "record api");

List<String> tokens = words.stream()
    .<String>mapMulti((text, out) -> {
        for (String token : text.split(" ")) {
            out.accept(token);
        }
    })
    .toList();
~~~

This style does not require the mapper to return a sub-stream for every input element. The Java SE API explicitly notes that **mapMulti()** can be preferable to **flatMap()** when replacing each input element with a small number of output elements, possibly zero.

The mapper must be stateless and non-interfering. Do not store the Consumer to invoke after the mapper returns; the API specifies undefined results if the Consumer is used outside the scope of the mapper call.

### Do not assume mapMulti is always faster

Examine both the API contract and the implementation:

- **flatMap()** directly expresses transforming one element into a sub-stream.
- **mapMulti()** emits results directly through a Consumer, convenient when using loops or conditionals to emit a small number of results.
- Specific implementations may optimize stages differently. The JIT may also inline or eliminate some allocations.
- The default implementation described in the **mapMulti()** API may be implemented via **flatMap()** and an internal buffer; concrete Stream implementations may override this.
- Performance outcomes depend on the JDK, data size, number of outputs per element, terminal operation, and level of JIT optimization.

Therefore, **mapMulti()** is an option to measure in appropriate cases, not a rule to replace every **flatMap()**.

## 3. Do Records Reduce Allocations?

A record is a class kind serving as a data carrier, standardized in Java 16. The compiler automatically generates the canonical constructor, accessors, and default implementations of **equals()**, **hashCode()**, and **toString()** based on components.

Example:

~~~java
public record LineAmount(String sku, long amount) {}
~~~

Each call to:

~~~java
LineAmount result = new LineAmount("SKU-01", 120_000L);
~~~

creates a record instance under current Java semantics. A record is still an object with identity; it is not a value type and does not automatically become inline data inside an enclosing object.

Records are also only shallowly immutable. If a component references a mutable object, the referenced object can still be mutated.

When comparing allocations of a record with a regular class, keep in mind:

- Both records and classes can allocate objects on the heap.
- A record does not guarantee fewer bytes than an equivalent class.
- Compiler-generated methods are not necessarily invoked on the benchmarked path.
- The JIT can eliminate allocations for both records and classes if objects do not escape optimization scope.
- If a pipeline emits one result record per line item, the number of results still depends on business logic.

Thus, records must be measured in the same transformation, with the same result count and the same output usage.

## 4. Preparing a Shared Data Model

The example below uses an order containing multiple order lines. Inputs are represented with records and prepared before benchmarking so input creation cost is excluded from the pipeline comparison.

~~~java
import java.util.List;

record OrderLine(String sku, int quantity, long unitPrice) {}

record Order(List<OrderLine> lines) {
    Order {
        lines = List.copyOf(lines);
    }
}

record LineAmount(String sku, long amount) {}
~~~

To compare the result record against a regular class, declare an immutable class with the same two fields and equivalent accessors:

~~~java
final class LineAmountClass {
    private final String sku;
    private final long amount;

    LineAmountClass(String sku, long amount) {
        this.sku = sku;
        this.amount = amount;
    }

    String sku() {
        return sku;
    }

    long amount() {
        return amount;
    }
}
~~~

In the allocation comparison, both result types have two fields and are each created once per valid order line. The example class does not yet implement **equals()** and **hashCode()** because the benchmark below does not call those two methods. If the real application uses equality or hash-based collections, implement equivalent semantics and measure those exact operations as well.

Inputs are pre-generated:

~~~java
static List<Order> createOrders(int orderCount, int linesPerOrder) {
    return java.util.stream.IntStream.range(0, orderCount)
        .mapToObj(orderIndex -> {
            List<OrderLine> lines =
                java.util.stream.IntStream.range(0, linesPerOrder)
                    .mapToObj(lineIndex -> new OrderLine(
                        "SKU-" + lineIndex,
                        1 + lineIndex % 3,
                        1_000L + lineIndex
                    ))
                    .toList();

            return new Order(lines);
        })
        .toList();
}
~~~

The **Order** constructor uses **List.copyOf()** to decouple the list structure from any mutable list passed in. **OrderLine** elements are records with primitive and String components; String is immutable. This input creation belongs to setup, not to the pipeline measurement.

## 5. Comparing flatMap and mapMulti with the Same Result Record

To isolate the impact of the two transformations, use the same input, filtering condition, calculation, and **LineAmount** output type.

### flatMap version

~~~java
static List<LineAmount> calculateWithFlatMap(List<Order> orders) {
    return orders.stream()
        .flatMap(order -> order.lines().stream()
            .filter(line -> line.quantity() > 0)
            .map(line -> new LineAmount(
                line.sku(),
                line.quantity() * line.unitPrice()
            )))
        .toList();
}
~~~

Each Order creates a sub-stream from its list of order lines. The sub-pipeline filters valid lines, creates **LineAmount**, and flattens into the result Stream.

### mapMulti version

~~~java
static List<LineAmount> calculateWithMapMulti(List<Order> orders) {
    return orders.stream()
        .<LineAmount>mapMulti((order, out) -> {
            for (OrderLine line : order.lines()) {
                if (line.quantity() > 0) {
                    out.accept(new LineAmount(
                        line.sku(),
                        line.quantity() * line.unitPrice()
                    ));
                }
            }
        })
        .toList();
}
~~~

The mapper iterates directly over the order lines and sends each result through the Consumer. No sub-stream is created in the mapper code. Each valid line still creates one **LineAmount** because that is the result object required by the application.

### Elements that must stay identical

| Factor | flatMap | mapMulti |
| --- | --- | --- |
| Input | Same Order list | Same Order list |
| Filter condition | quantity > 0 | quantity > 0 |
| Calculation | quantity × unitPrice | quantity × unitPrice |
| Result type | LineAmount record | LineAmount record |
| Result count | One result per valid line | One result per valid line |
| Terminal operation | toList() | toList() |

If one version produces fewer results, uses a different collection, or skips business conditions, the comparison is no longer fair.

## 6. Comparing Record vs. Class in the Same Pipeline

After comparing **flatMap()** and **mapMulti()** on the same record, you can separately test the cost of the result model. Keep **mapMulti()**, the input, and the calculation unchanged; change only the output object type.

~~~java
static List<LineAmountClass> calculateWithClass(List<Order> orders) {
    return orders.stream()
        .<LineAmountClass>mapMulti((order, out) -> {
            for (OrderLine line : order.lines()) {
                if (line.quantity() > 0) {
                    out.accept(new LineAmountClass(
                        line.sku(),
                        line.quantity() * line.unitPrice()
                    ));
                }
            }
        })
        .toList();
}
~~~

Two methods can be compared:

- **calculateWithMapMulti()** creates a **LineAmount** record for each valid line.
- **calculateWithClass()** creates a **LineAmountClass** instance for each valid line.

Both methods use the same number of fields, same values, same conditions, and same result collection type. Benchmark results show the difference on the tested JDK and workload; they do not establish a general rule that records always allocate less or more than classes.

To properly measure the impact of **equals()**, **hashCode()**, or **toString()**, create a separate benchmark group that invokes them at the same frequency. Do not mix that cost into a measurement that only creates and stores results.

## 7. Using JFR to Find Allocation Sources in a Pipeline

JFR is suited for observing a running application and identifying where allocations come from. With a representative workload, capture a short recording using the **profile** configuration:

~~~bash
java -XX:StartFlightRecording=filename=stream-allocation.jfr,settings=profile,duration=3m -jar app.jar
~~~

Run requests or tasks using the pipeline during the recording. After the recording ends, inspect the summary:

~~~bash
jfr summary stream-allocation.jfr
~~~

Filter allocation samples and stack traces:

~~~bash
jfr print --events jdk.ObjectAllocationSample --stack-depth 32 stream-allocation.jfr
~~~

When reading events, focus on:

| Field | How to use |
| --- | --- |
| **objectClass** | Identify the sampled object, e.g., LineAmount, LineAmountClass, byte[], or internal Stream classes |
| **weight** | Estimate the allocation amount represented by the sample |
| **eventThread** | Identify the request thread, worker, or scheduler executing the pipeline |
| **stackTrace** | Trace back to the mapper, application method, and business call path |
| **startTime** | Correlate with when the workload was executed |

Weight is a statistical weight, not the exact size of the object in the event. Do not take the event count as the number of objects created, and do not use a short recording to conclude a small difference is significant.

### Recognizing allocations from the pipeline

In stack traces, you may see:

- Application frames in the mapper creating **LineAmount** or **LineAmountClass**.
- Stream library frames related to intermediate stages.
- Frames creating collections or arrays for the terminal operation's result.
- Frames handling other data processing such as string formatting or buffer copying.

Internal Stream class names are implementation details that can change across JDKs. Use them to understand the specific recording, not to couple application logic to internal class names.

If JFR shows **LineAmount** has a large weight, that may reflect the required volume of result records being created. Switching from **flatMap()** to **mapMulti()** does not eliminate those output records. Potential gains lie in auxiliary pipeline objects, not in the count of business results.

## 8. Using JDK Mission Control to Analyze Stack Allocations

Open **stream-allocation.jfr** in JDK Mission Control (JMC). Depending on the JMC version, page names and layouts may differ. Focus on the allocation and method profiling views:

1. View allocations by class to find object groups with large weight.
2. Open stack traces or allocation profiles to identify object-creating methods.
3. Separate results by thread if multiple workloads run concurrently.
4. Select the time window corresponding to the request or task being compared.
5. Correlate with GC and latency in the same recording.

If JMC displays sample counts and allocation weights in different views, make sure you know which metric you are looking at. Sample count is not byte count. When you need to check the event's **weight** field, use event details or **jfr print** on the recording file.

A single recording containing both test runs is only useful if you can clearly distinguish the time range of each run and its corresponding workload. For a clear comparison, record each variant separately or mark distinct timestamps and workloads.

## 9. Using JMH to Measure Allocations per Operation

JFR sampling is suited for locating allocation sources in real applications. When you want to compare three small variants like **flatMap()**, **mapMulti()**, and record/class, use JMH with the GC profiler to measure normalized allocation per operation.

JMH has a **gc** profiler. The **gc.alloc.rate.norm** metric represents allocation normalized per operation, typically shown in B/op. This is a more suitable measurement for comparing per-run allocations in a benchmark than manually dividing JFR event counts.

Example benchmark command:

~~~bash
java -jar target/benchmarks.jar ".*AllocationBenchmark.*" -prof gc -f 3 -wi 5 -i 8
~~~

Where:

- **-prof gc** enables the GC profiler.
- **-f 3** runs three independent JVM forks.
- **-wi 5** runs five warmup iterations.
- **-i 8** runs eight measurement iterations.

Compare the **gc.alloc.rate.norm** column across benchmarks. Execution time and throughput should also be reviewed together; an option that reduces allocations but slows processing may not be suitable.

### Benchmark design principles

- Prepare inputs in **@Setup(Level.Trial)** so fixture creation cost is excluded from the measurement.
- Use the same data, order count, line count, and quantity distribution for all benchmarks.
- Place each variant in a separate **@Benchmark** method.
- Return the result or use **Blackhole** so JMH does not eliminate unobserved work.
- Use warmup and multiple forks to reduce JVM startup effects.
- Do not write JFR recordings to the same file across multiple benchmark forks; each fork can overwrite the file or mix data. Use the JMH GC profiler to measure B/op and run JFR separately when stack traces within a workload are needed.
- Do not write custom **System.nanoTime()** loops as a benchmark substitute for JMH.

A benchmark skeleton can be organized as follows:

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
@State(Scope.Thread)
public class AllocationBenchmark {
    private List<Order> orders;

    @Param({"100", "1000"})
    public int orderCount;

    @Param({"4", "16"})
    public int linesPerOrder;

    @Setup(Level.Trial)
    public void setup() {
        orders = createOrders(orderCount, linesPerOrder);
    }

    @Benchmark
    public List<LineAmount> flatMapRecord() {
        return calculateWithFlatMap(orders);
    }

    @Benchmark
    public List<LineAmount> mapMultiRecord() {
        return calculateWithMapMulti(orders);
    }

    @Benchmark
    public List<LineAmountClass> mapMultiClass() {
        return calculateWithClass(orders);
    }
}
~~~

The records, class, and methods **createOrders()**, **calculateWithFlatMap()**, **calculateWithMapMulti()**, and **calculateWithClass()** are placed in the same benchmark project; the helper methods can be static methods in **AllocationBenchmark** or a utility class in the same package. Add JMH dependencies and build configuration according to the JMH project guidelines.

**@State(Scope.Thread)** creates separate state per benchmark thread. Inputs are built during setup and remain unchanged during measurement. Each benchmark returns a List so JMH consumes the result.

If the application runs in parallel in production, create a separate benchmark for parallel workloads after measuring the sequential baseline. Do not mix parallelism differences into the initial comparison between the two transformations.

## 10. Reading Results and Avoiding False Conclusions

Suppose JMH yields illustrative results:

| Benchmark | gc.alloc.rate.norm |
| --- | ---: |
| flatMapRecord | 18.4 KB/op |
| mapMultiRecord | 15.7 KB/op |
| mapMultiClass | 15.8 KB/op |

These are hypothetical numbers to illustrate how to read results, not actual measurements. You can observe:

- In this workload, **mapMultiRecord** has lower allocation/op than **flatMapRecord**.
- **mapMultiClass** is close to **mapMultiRecord**, so the record model creates no significant allocation difference in this measurement.
- Differences between records and classes should be verified across multiple forks and confidence intervals before making decisions.
- If results shift with the number of lines per order, the output count per input may affect the efficiency of mapMulti.

When combining JFR and JMH:

| Tool | Questions it answers well |
| --- | --- |
| JFR **ObjectAllocationSample** | Which classes, threads, and stack traces generate allocations in the application? |
| JMC | How are hot spots distributed by class, method, and time? |
| JMH **-prof gc** | How many bytes does each operation of each variant allocate in the benchmark? |
| JMH timing/throughput | Which variant runs faster in the benchmark configuration? |

Do not use JFR sample counts as bytes/op. Do not use a single JMH microbenchmark to conclude the entire production application will be faster. Re-measure on a workload close to reality.

## 11. Comparison Workflow in a Project

You can apply this workflow when optimizing a pipeline:

1. Identify the one-to-many pipeline and the average number of results per input element.
2. Record JFR with a representative workload to find prominent allocation classes and stack traces.
3. Create **flatMap()** and **mapMulti()** implementations with the same input, filter, calculation, and output.
4. Use the same result record type to isolate differences between the transformations.
5. Run JMH with the GC profiler to measure B/op and processing time.
6. Create a separate benchmark to compare the record against an immutable class with identical fields and usage.
7. Cross-check JFR to see whether allocations come from Stream stages, result records, or the output collection.
8. Verify correctness of results, ordering, element count, and empty-input cases.
9. Re-run with a representative workload and compare allocations, GC, throughput, and latency.
10. Keep changes only when measurable benefits justify code clarity and maintainability.

If each order typically produces thousands of results, **flatMap()** may still be the more readable expression. If each order emits only a few results or none, **mapMulti()** is worth testing. Measurements on real workloads should decide the choice.

## 12. Conclusion

Both **mapMulti()** and **flatMap()** support transforming one element into multiple elements. **mapMulti()** can be fitting when each input element emits a small number of results, though allocation efficiency depends on the implementation and workload. Records help model output data concisely, but do not automatically eliminate allocations or guarantee less memory than an equivalent class.

Use JFR to locate classes and stack traces generating allocations in your application. Use JMH **-prof gc** to measure B/op per operation in benchmarks with warmup, multiple forks, and fairly prepared inputs. Compare the Stream transformation and the data model separately, then confirm with a representative workload alongside GC, throughput, and latency metrics.

## References

- [Stream.mapMulti() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#mapMulti(java.util.function.BiConsumer))
- [Stream — Java SE 16 API Specification](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [JEP 395: Records](https://openjdk.org/jeps/395)
- [Record — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html)
- [JLS 27 — Record Classes (Section 8.10)](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/se27/html/jls-8.html#jls-8.10)
- [JFR Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JDK Mission Control 9 — Using JDK Flight Recorder](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
- [OpenJDK JMH — Profilers Sample 35](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java)
