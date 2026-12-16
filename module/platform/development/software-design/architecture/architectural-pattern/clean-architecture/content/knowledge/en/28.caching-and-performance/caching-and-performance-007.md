# Evaluating Mapping, Allocation, and Indirection Costs with Real Measurements

Clean Architecture creates clear boundaries between the domain, use cases, and adapters. As data crosses these boundaries, the system may convert DTOs, allocate intermediate objects, or traverse additional mapping layers. Those operations carry CPU and memory costs, yet class count or `new` statements alone do not reveal how slow the application actually is. Measure under a representative workload, identify the cost that truly lies on the hot path, and only then decide whether to change how mapping is implemented.

The goal is to keep business policies independent of UI, databases, and frameworks while avoiding unnecessary work. `SERVICE_NAME` scopes this lesson to Clean Architecture; within that scope, measuring performance enables evidence-based decisions on boundary implementation instead of removing boundaries by intuition.

## 1. Understanding Cost Categories

When an object flows from a persistence adapter through a use case to a presenter, several kinds of cost can arise:

| Component | Cost to observe | Question to answer |
| --- | --- | --- |
| Mapping | CPU to read, validate, and copy fields | Are any conversions repeated or unnecessary? |
| Allocation | Bytes and object count allocated | Are intermediate objects actually allocated after JVM optimizations? |
| Data copying | Copying collections, nested objects, or strings | Is an entire object graph being copied when only a few fields are needed? |
| Indirection layers | Function calls, dispatch, and extra handling | Does the layer add valuable policy, control, or substitutability? |
| Garbage collection | Collection frequency and pause duration | Does higher allocation pressure GC or latency? |

Distinguish **number of classes in source code** from **per-request cost**. An interface or adapter instantiated once at startup typically creates no new objects per request. Conversely, a mapper building a large list or copying an object graph can cause significant allocation. The JVM's JIT can also inline calls and eliminate objects that never escape their usage scope (escape analysis, scalar replacement). Counting `new` by eye therefore cannot replace actual allocation measurement.

## 2. Measuring Under a Representative Workload

Before measuring, identify the operation to improve and capture a baseline. For an API, useful metrics typically include:

- Throughput (requests/second) and p50, p95, p99 latency.
- CPU per operation or process CPU utilization.
- Allocation (bytes/request or bytes/operation), GC count, and pause times.
- Payload size, collection element count, and concurrency level.

Measure with data sizes and distributions close to production. Separate scenarios such as small/large payloads, sparse/dense collections, warm/cold caches, and varying concurrency whenever they meaningfully affect the hot path. Record runtime version, machine specs, input data, and benchmark configuration so results are reproducible.

Measure end-to-end first to learn whether users actually experience a problem. If most time goes to database queries or external service calls, saving a few microseconds in mapping may make no noticeable difference. When diagnosing root causes, use a profiler to pinpoint CPU-heavy methods and allocation hotspots; Java Flight Recorder (JFR) or an allocation profiler can reveal heavily instantiated object types.

## 3. Comparing Two Mappings with Identical Results

The example below simulates passing data from a storage record to a domain model, output model, and response DTO. The second approach constructs the response directly to establish a baseline for the pure field-copying cost:

```java
import java.math.BigDecimal;

record OrderRow(long id, String status, BigDecimal total) {}
record Order(long id, String status, BigDecimal total) {}
record OrderOutput(long id, String status, BigDecimal total) {}
record OrderResponse(long id, String status, BigDecimal total) {}

final class OrderMappings {
    static OrderResponse throughBoundaries(OrderRow row) {
        Order order = new Order(row.id(), row.status(), row.total());
        OrderOutput output = new OrderOutput(
            order.id(), order.status(), order.total()
        );
        return new OrderResponse(
            output.id(), output.status(), output.total()
        );
    }

    static OrderResponse directProjection(OrderRow row) {
        return new OrderResponse(row.id(), row.status(), row.total());
    }
}
```

This is a measurement illustration, not a conclusion that an application should bypass its domain or use cases. `directProjection` can only be considered equivalent if the collapsed steps genuinely just copy fields without transforming values, checking invariants, or enforcing business policies. In real applications, those responsibilities must remain in the layers that own them.

JMH can compare the two implementations inside the same JVM environment:

```java
import java.math.BigDecimal;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class MappingBenchmark {
    private OrderRow row;

    @Setup
    public void setup() {
        row = new OrderRow(42L, "PAID", new BigDecimal("125.50"));
    }

    @Benchmark
    public OrderResponse throughBoundaries() {
        return OrderMappings.throughBoundaries(row);
    }

    @Benchmark
    public OrderResponse directProjection() {
        return OrderMappings.directProjection(row);
    }
}
```

Run the packaged benchmark with the GC profiler enabled:

```bash
java -jar target/benchmarks.jar MappingBenchmark -prof gc
```

Inspect both average time and `gc.alloc.rate.norm` (bytes allocated per operation). Do not look at a single timing figure alone: if both approaches show similar duration and near-identical allocation, the JVM may already have optimized away intermediate objects. If the multi-step path allocates more yet has no impact on latency or GC under a realistic workload, the benefit of collapsing steps may not justify the added complexity.

JMH requires warm-up, multiple iterations, and multiple forks to mitigate JVM startup, JIT compilation, and environmental noise. Benchmarks must return results or consume them via `Blackhole` to avoid dead-code elimination. Never use a handwritten `System.nanoTime()` loop as sole proof for a micro-optimization.

## 4. Testing Equivalence Before Optimizing

Performance measurements do not prove that two mapping approaches preserve business semantics. Test outputs and edge cases before changing implementations:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;

class OrderMappingsTest {
    @Test
    void both_mappings_produce_the_same_response() {
        var row = new OrderRow(42L, "PAID", new BigDecimal("125.50"));

        assertEquals(
            OrderMappings.throughBoundaries(row),
            OrderMappings.directProjection(row)
        );
    }
}
```

In real problems, cover null or missing fields if the contract allows them, boundary values, unrecognized enums, empty collections, and rounding or currency conversion rules. Also verify that the response does not leak internal fields. If a mapping step normalizes data or applies a policy, tests must confirm that behavior is preserved.

After changing the code, re-run the same benchmark with identical data and configuration. Compare across multiple runs and report differences alongside variance; avoid setting CI thresholds tighter than runner noise. Integration-level performance tests should run in a stable environment and track trends over time.

## 5. Deciding Whether to Reduce Mapping or Indirection

Optimize only when measurements show the cost lies on the critical path and the improvement meaningfully advances system goals. Common worthwhile directions include:

- Map only the fields the use case or response genuinely needs; avoid loading and copying entire large object graphs.
- Avoid converting the same values repeatedly across multiple DTOs when intermediate steps add no semantic value.
- Use projections or queries selecting only needed columns when loading full entities is confirmed as a cost source.
- Avoid creating intermediate collections or unnecessary deep copies inside loops over many elements.
- Consider code-generated mappers or explicit mapping if a profiler reveals reflection-based mappers take substantial cost.
- Keep interfaces and adapters when they protect dependency direction, enable infrastructure substitution, or aid testing; class count by itself is not a performance metric.

Do not merge classes merely to shrink line counts or call counts. If a class enforces business rules, checks access permissions, translates semantics, or isolates a framework, its cost may be warranted. If a class merely forwards data without a clear responsibility, consider removing it after inspecting callers and tests.

## 6. Evaluation Checklist

Before accepting a mapping optimization, confirm:

1. A baseline was measured using representative workloads and payloads.
2. CPU, allocation, or GC costs were identified with an appropriate profiler or benchmark.
3. Both compared implementations produce identical outputs and preserve business rules.
4. Re-measurement occurred after the change under identical conditions, accounting for variance.
5. The Dependency Rule, boundaries, and testability remain intact.
6. The observed gain meaningfully improves system latency, throughput, or resource consumption.

Evaluating mapping in Clean Architecture is an evidence-driven decision. Measuring real cost separates valuable abstractions from redundant work while preserving the boundaries needed for a changeable and testable system.
