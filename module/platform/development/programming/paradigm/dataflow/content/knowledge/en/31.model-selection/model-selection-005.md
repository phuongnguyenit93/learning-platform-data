# Distinguishing the Dataflow Model from Data-Oriented Design

Dataflow programming and Data-Oriented Design (DOD) both focus on data, yet they solve two different problems.

- **The dataflow model** describes how computation is organized and executed: which step depends on which data, when a node becomes eligible to run, how data traverses the graph, and how stages coordinate.
- **Data-Oriented Design** describes how data is organized in memory and how the program accesses it: which fields are read together, whether data lies contiguously in memory, and how to reduce allocations and leverage CPU caches/vectorization.

Dataflow answers the question **“which task can run next once data is ready?”**. DOD answers the question **“how should data be represented and accessed so hardware processes it efficiently?”**. The two approaches can be combined in the same system.

An order-processing graph can use dataflow to connect validate, enrich, calculate, and persist steps. Inside the calculate node, DOD can organize millions of values into columnar primitive arrays to reduce pointer chasing and improve locality. The graph determines dependency order; memory layout determines how a node reads and writes data.

This lesson distinguishes the two concepts by goals, models, structures, and trade-offs; clarifies related terms such as data-driven design; provides selection criteria; and builds a Java 17 example combining `CompletableFuture` with a Structure of Arrays (SoA) data structure.

## 1. Two Different Design Questions

Let us start from two scenarios.

**Scenario A — Work Orchestration**

An event arrives at the system. After validation, two steps can run independently: looking up the customer profile and calculating shipping costs. Only when both finish can the promotion selection step run. The primary concerns are dependencies, asynchronous processing, joining results, and failure propagation.

This is a dataflow problem:

```mermaid
flowchart LR
    I["Order event"] --> V["Validate"]
    V --> P["Load customer profile"]
    V --> S["Calculate shipping"]
    P --> J["Join"]
    S --> J
    J --> D["Select offer"]
    D --> O["Output"]
```

**Scenario B — High-Volume Processing**

A node updates the positions of millions of particles. Each particle has coordinates, velocity, and mass. The program typically reads all coordinates and velocities and updates them with the same formula. If the data is stored across scattered objects, the CPU may load unnecessary fields and jump across disparate memory regions.

This is a DOD problem: organizing data to match access patterns, for instance storing all X coordinates in one array and all Y coordinates in another.

Both scenarios can occur together: the particle-processing node is a stage in a dataflow graph, while the data inside that stage is organized using SoA.

## 2. What Is the Dataflow Model?

Dataflow represents computation via nodes and dependency edges. A node typically represents a transformation, task, actor, or stage. Edges represent data or prerequisites needed before downstream nodes execute.

A node can:

- Receive one or more inputs.
- Wait for sufficient inputs or demand.
- Perform a transformation.
- Emit one or more outputs.
- Run synchronously, asynchronously, or in streaming mode.
- Signal errors, completion, or cancellation according to runtime semantics.

### 2.1. Dependencies Determine Readiness

For example, node C requires outputs from both A and B. C becomes eligible to run only after both dependencies complete or supply sufficient data per contract.

```mermaid
flowchart TD
    A["A: fetch account"] --> C["C: calculate decision"]
    B["B: fetch risk score"] --> C
    C --> D["D: persist decision"]
```

If A finishes before B, C still waits for B. Once B finishes, the scheduler can dispatch C for execution. This is dependency readiness, not a rule about how A and B lay out objects in memory.

### 2.2. Dataflow Supports Multiple Execution Styles

- **Static dataflow / SDF:** production and consumption rates are statically declared, enabling repetition vector analysis and static scheduling.
- **Dynamic dataflow:** readiness and data volumes are determined at runtime.
- **Streaming dataflow:** nodes continuously process events/tokens, often requiring watermarks, windows, backpressure, and state.
- **Asynchronous task graph:** nodes represent tasks/futures and dependencies between them.

These models have different semantics, yet all center on data flow and computational dependencies.

### 2.3. Dataflow Does Not Automatically Make Programs Faster

Graph representation helps uncover concurrency, decouple stages, control queues, and trace dependencies. However, it also carries costs:

- Scheduler and coordination overhead.
- Serialization or copying data between nodes.
- Queueing and context switching.
- Complex backpressure, retry, and cancellation logic.
- Harder debugging when state spans multiple stages.

If a graph has only a few sequential steps, an ordinary function call can be simpler and more efficient. Dataflow helps when dependencies, concurrency, streaming, or orchestration are genuine concerns.

## 3. What Is Data-Oriented Design?

Data-Oriented Design organizes programs around data and how that data is used. Rather than starting from object hierarchies or class responsibilities, DOD starts with these questions:

1. Which fields does the workload read together?
2. In what order does the workload traverse data?
3. Can data be laid out contiguously in memory?
4. Are unused fields being loaded alongside needed ones?
5. Can multiple elements be processed in a tight loop or vectorized operation?
6. How much are allocations, object indirection, and memory bandwidth costing?

DOD is not simply replacing every class with arrays. You must understand the workload and measure bottlenecks before changing data representation.

### 3.1. Array of Structures (AoS)

AoS groups an entity's fields inside a single object/record:

```java
record Particle(
        double x,
        double y,
        double vx,
        double vy,
        double mass) {}

Particle[] particles;
```

Each element contains all attributes of a particle. This is natural when logic typically operates on a complete entity.

### 3.2. Structure of Arrays (SoA)

SoA stores the same field across many entities in a dedicated array:

```java
final class ParticleBatch {
    final double[] x;
    final double[] y;
    final double[] vx;
    final double[] vy;
    final double[] mass;
}
```

When updating coordinates, the loop reads the `x`, `y`, `vx`, and `vy` arrays. It does not need to load `mass` if the calculation does not use it. Elements of the same field sit close together in memory, offering better cache locality and vectorization opportunities.

### 3.3. Comparing AoS and SoA

| Aspect | AoS | SoA |
| --- | --- | --- |
| Representation | Each entity holds all fields | Each field has its own array |
| Accessing one entity | Natural, groups related fields | Requires accessing multiple arrays |
| Scanning one field across many entities | May traverse unneeded objects/fields | Contiguous array access |
| Allocation | Potentially many objects and references | Fewer wrapper objects, multiple primitive arrays |
| Cache locality | Depends on layout and access pattern | Strong when scanning by column/field |
| Vectorization | Can be harder depending on JVM/layout | Often more favorable with simple loops |
| Domain expressiveness | Usually easy to read per entity | May require wrappers to preserve semantics |

Java object layout is not guaranteed by the language to form a contiguous C-style struct array. A `Particle[]` array holds references to `Particle` objects; each object has a header and may reside in different heap locations. Primitive arrays store primitive values contiguously within each array. Even so, real-world gains depend on JIT, GC, workload, and CPU; benchmark rather than assuming SoA always wins.

### 3.4. When Is AoS Still a Good Choice?

- Logic usually processes all fields of one entity at the same time.
- Object counts are small.
- Domain modeling and maintainability outweigh a hot loop not proven to be a bottleneck.
- External APIs require object-oriented representations.
- Data has complex relationships and random access patterns ill-suited to parallel arrays.

### 3.5. When Can SoA Be Useful?

- Scanning millions of elements across a few fields.
- Processing batch/columnar data.
- Avoiding loading unnecessary fields.
- Reducing object allocations and pointer chasing.
- Having simple loops easily optimized or vectorized.
- Needing tight control over memory footprint and data locality.

## 4. How Do Dataflow and DOD Differ?

| Criterion | Dataflow Programming | Data-Oriented Design |
| --- | --- | --- |
| Focus | Dependencies and execution graph | Data layout and access patterns |
| Primary question | Which node can run next? | How should data be laid out and read? |
| Organizing unit | Node, edge, token, stage, actor | Array, batch, column, component, memory block |
| Coordination | Scheduler, readiness, queues, demand | Loops, batch traversal, memory access |
| Concurrency | Expressed via dependencies and runtime | Can leverage partitioning/vectorization, though not mandatory |
| Performance concerns | Scheduling, queueing, parallelism, backpressure | Cache locality, allocations, bandwidth, vectorization |
| Failure concerns | Dependency failures, retries, cancellation, partial completion | Data invariants, index alignment, mutation, and ownership |
| Examples | Event pipelines, stream graphs, future graphs | ECS, simulation arrays, columnar processing |

The two concepts are not mutually exclusive. Dataflow can orchestrate nodes; each node can apply DOD to the data it processes.

## 5. Further Distinction from Data-Driven Design

An easily confused term is **Data-Driven Design/Development**. In many systems, this phrase refers to behavior or decisions being driven by configuration data, rule tables, metadata, or content rather than hard-coded logic.

Examples:

- A configuration table determining fee rates by region.
- A rule table specifying transaction approval thresholds.
- A workflow engine reading step definitions from a database.

That differs from DOD:

- **Data-driven:** configuration data determines which behavior runs.
- **Data-oriented:** data representation and access patterns are optimized around hardware and data access.
- **Dataflow:** a dependency graph describes how data flows across computations.

An application can use all three: a rule table dictates fee tiers, dataflow orchestrates fee-calculation steps, and DOD optimizes transaction batches inside the calculation step.

## 6. Example: Looking at One Problem from Both Angles

Suppose a system receives a batch of transactions and needs to:

1. Validate records.
2. Enrich account information.
3. Calculate risk scores.
4. Aggregate totals by account.
5. Write results.

### 6.1. Dataflow Perspective

The graph expresses dependencies:

```mermaid
flowchart LR
    S["Read batch"] --> V["Validate"]
    V --> A["Load account data"]
    V --> R["Calculate risk"]
    A --> R
    R --> G["Group by account"]
    G --> W["Write results"]
```

We can run `Load account data` and independent validation steps in parallel. `Calculate risk` runs only once both valid data and account data are ready.

Dataflow helps answer:

- Which nodes are independent?
- Which nodes must wait?
- Can the next batch be processed while the previous batch is writing?
- If `Load account data` fails, which branches are affected?
- How should queues between `Validate` and `Calculate risk` be bounded?

### 6.2. DOD Perspective

Inside the `Calculate risk` node, if millions of transactions must be scanned, data representation can heavily impact CPU and memory:

```java
final class TransactionBatch {
    final long[] accountIds;
    final long[] amountCents;
    final int[] countryCodes;
    final int[] riskScores;
}
```

If the hot loop only needs `amountCents` and `countryCodes`, SoA lets it scan those two arrays contiguously without loading full transaction objects.

DOD helps answer:

- Which fields are needed per pass?
- Should amounts and country codes be stored in primitive arrays?
- Can batches be split into chunks to reduce working sets?
- Should data be converted to columnar format?
- Can intermediate result allocations be reduced?

### 6.3. Combining Both Perspectives

Dataflow establishes that `Calculate risk` depends on `Validate` and `Load account data`. Once that node starts, it processes `TransactionBatch` in SoA layout. The output batch continues to `Group by account`.

```mermaid
flowchart TD
    S["Read batch"] --> V["Validate"]
    V --> A["Load account data"]
    V --> R["Calculate risk"]
    A --> R
    R --> G["Group by account"]
    G --> W["Write results"]
    D["SoA arrays inside risk node"] -.-> R
```

Graph and memory layout are two independent design layers that work together.

## 7. Java 17: CompletableFuture Graph Processing an SoA Batch

The example below uses:

- SoA to store particle positions and velocities in primitive arrays.
- `CompletableFuture` to express dependencies between computations.
- Two analysis branches reading the same updated batch.
- `thenCombine` to merge the results of both branches.

This illustrates architecture and representation. It is not a benchmark proving SoA outperforms AoS on every JVM.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DataflowAndDodDemo {
    static final class ParticleBatch {
        private final double[] x;
        private final double[] y;
        private final double[] vx;
        private final double[] vy;
        private final double[] mass;

        private ParticleBatch(
                double[] x,
                double[] y,
                double[] vx,
                double[] vy,
                double[] mass) {
            int size = x.length;
            if (y.length != size || vx.length != size
                    || vy.length != size || mass.length != size) {
                throw new IllegalArgumentException("Column lengths must match");
            }
            this.x = x;
            this.y = y;
            this.vx = vx;
            this.vy = vy;
            this.mass = mass;
        }

        static ParticleBatch copyOf(
                double[] x,
                double[] y,
                double[] vx,
                double[] vy,
                double[] mass) {
            return owned(
                    x.clone(), y.clone(), vx.clone(), vy.clone(), mass.clone());
        }

        private static ParticleBatch owned(
                double[] x,
                double[] y,
                double[] vx,
                double[] vy,
                double[] mass) {
            return new ParticleBatch(
                    x, y, vx, vy, mass);
        }

        int size() {
            return x.length;
        }

        double xAt(int index) {
            return x[index];
        }

        double yAt(int index) {
            return y[index];
        }

        double vxAt(int index) {
            return vx[index];
        }

        double vyAt(int index) {
            return vy[index];
        }

        double massAt(int index) {
            return mass[index];
        }

        double[] copyVx() {
            return vx.clone();
        }

        double[] copyVy() {
            return vy.clone();
        }

        double[] copyMass() {
            return mass.clone();
        }
    }

    record Analysis(double totalKineticEnergy, int fastParticleCount) {}

    static ParticleBatch advance(ParticleBatch input, double deltaTime) {
        int size = input.size();
        double[] nextX = new double[size];
        double[] nextY = new double[size];
        double[] nextVx = input.copyVx();
        double[] nextVy = input.copyVy();
        double[] mass = input.copyMass();

        // SoA traversal: read the columns needed by this transformation.
        for (int i = 0; i < size; i++) {
            nextX[i] = input.xAt(i) + nextVx[i] * deltaTime;
            nextY[i] = input.yAt(i) + nextVy[i] * deltaTime;
        }

        return ParticleBatch.owned(nextX, nextY, nextVx, nextVy, mass);
    }

    static double totalKineticEnergy(ParticleBatch batch) {
        double total = 0.0;
        for (int i = 0; i < batch.size(); i++) {
            double vx = batch.vxAt(i);
            double vy = batch.vyAt(i);
            total += 0.5 * batch.massAt(i) * (vx * vx + vy * vy);
        }
        return total;
    }

    static int countFastParticles(
            ParticleBatch batch,
            double speedThreshold) {
        int count = 0;
        double thresholdSquared = speedThreshold * speedThreshold;
        for (int i = 0; i < batch.size(); i++) {
            double vx = batch.vxAt(i);
            double vy = batch.vyAt(i);
            if (vx * vx + vy * vy >= thresholdSquared) {
                count++;
            }
        }
        return count;
    }

    static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(3);

        ParticleBatch input = ParticleBatch.copyOf(
                new double[] {0.0, 1.0, 2.0, 3.0},
                new double[] {0.0, 1.0, 2.0, 3.0},
                new double[] {1.0, 2.0, 3.0, 4.0},
                new double[] {0.0, 1.0, 0.0, 1.0},
                new double[] {1.0, 2.0, 1.0, 0.5});

        try {
            // Node 1: one computation produces a shared immutable-by-contract batch.
            CompletableFuture<ParticleBatch> advanced =
                    CompletableFuture.supplyAsync(
                            () -> advance(input, 0.5),
                            cpuExecutor);

            // Nodes 2a and 2b depend on the same completed batch and can run independently.
            CompletableFuture<Double> energy =
                    advanced.thenApplyAsync(
                            DataflowAndDodDemo::totalKineticEnergy,
                            cpuExecutor);

            CompletableFuture<Integer> fastCount =
                    advanced.thenApplyAsync(
                            batch -> countFastParticles(batch, 2.5),
                            cpuExecutor);

            // Join node waits for both analysis branches.
            CompletableFuture<Analysis> analysis =
                    energy.thenCombine(fastCount, Analysis::new);

            ParticleBatch result = advanced.join();
            System.out.println("particles=" + result.size());
            System.out.println("firstPosition=("
                    + result.xAt(0) + ", " + result.yAt(0) + ")");
            System.out.println("analysis=" + analysis.join());
        } finally {
            shutdown(cpuExecutor);
        }
    }
}
```

Save as `DataflowAndDodDemo.java`, compile and run with JDK 17+:

```text
javac DataflowAndDodDemo.java
java DataflowAndDodDemo
```

Expected output:

```text
particles=4
firstPosition=(0.5, 0.0)
analysis=Analysis[totalKineticEnergy=14.25, fastParticleCount=2]
```

### 7.1. What Is Dataflow in the Example?

- `advanced` is the node that updates the batch.
- `energy` and `fastCount` are two downstream nodes depending on `advanced`.
- Both branches can run concurrently because they only read the `advanced` result.
- `analysis` is a join node that completes only when both branches have results.
- `Executor` and `CompletableFuture` provide the execution mechanism; the dependency graph is expressed via the stage chain.

### 7.2. What Is DOD in the Example?

- `x`, `y`, `vx`, and `vy` are stored in separate primitive arrays.
- The `advance` loop accesses columns by index.
- The analysis functions read only the fields they require.
- The input batch is not mutated in place; `advance` creates new output arrays so both downstream branches can safely share reads.

### 7.3. Limitations of the Example

The example copies arrays to keep ownership clear. For large batches, copying can consume memory bandwidth and allocations. Production code can use buffer pools, ownership transfer, chunked processing, or appropriate immutable memory segments. Each option requires clearly defining lifetime, mutation, and concurrency safety.

## 8. Choosing a Model Based on the Problem to Solve

| Problem Signal | Priority Direction | Rationale |
| --- | --- | --- |
| Multiple tasks with clear dependencies | Dataflow | Graph expresses readiness and joins |
| Continuous events requiring stream processing | Dataflow / stream processing | Manages stages, state, windows, and backpressure |
| Independent tasks able to run in parallel | Dataflow or task graph | Scheduler can exploit concurrency |
| Hot loop scanning millions of records | DOD | Optimizes layout and sequential access |
| High CPU cache misses / pointer chasing | DOD | Reduces indirection and improves locality |
| Allocation / GC is the bottleneck | DOD and memory ownership design | Reduces object churn or reuses buffers safely |
| Workflow needs to be expressed via config | Data-driven design | Behavior is driven by rules/metadata |
| Small, sequential application with few bottlenecks | Simple structures | Avoids graph overhead or premature optimization |

### 8.1. Use Dataflow When

- There is a complex dependency graph.
- There are independent branches and join points.
- There are continuous streams/events.
- Asynchronous orchestration and backpressure are required.
- State, errors, and retries must be tracked per stage.

### 8.2. Use DOD When

- Profiling shows memory access is the bottleneck.
- The workload scans large batches across a subset of fields.
- Object allocation or pointer chasing imposes substantial cost.
- Data can be organized into contiguous arrays/chunks.
- Vectorization or cache locality needs to be leveraged.

### 8.3. Combine Them When

- A graph has multiple stages and certain stages are hot paths.
- A stage processes large batches or columnar data.
- Orchestration needs to be decoupled from data representation.
- Stages can exchange immutable batches or buffers with clear ownership.

## 9. Trade-Offs to Consider

### 9.1. Dataflow Trade-Offs

**Benefits**

- Dependencies are explicitly represented.
- Independent branches can run in parallel.
- Easier to observe queues, readiness, and stage failures when supported by the runtime.
- Suits streams, async workflows, and pipelines.

**Costs**

- Scheduler/coordination overhead.
- Queues and buffers consume memory.
- Retries/cancellation/partial failures are more complex.
- Copying or serialization between stages.
- Ordering and exactly-once semantics require explicit design.

### 9.2. DOD Trade-Offs

**Benefits**

- Can improve cache locality.
- More efficient field-wise scanning.
- Reduces object indirection and allocations in certain workloads.
- Easier to split into batches/chunks and optimize loops.

**Costs**

- Code can be less intuitive in terms of domain objects.
- Multiple arrays must maintain matching lengths and aligned indices.
- Mutation/ownership requires discipline.
- Converting between object models and data layouts incurs cost.
- Optimizing for one access pattern can slow down another.

### 9.3. Cost at Node Boundaries

Combining dataflow with DOD can backfire if every node repeatedly converts:

Object records → SoA arrays → serialized batch → object records.

Conversion, copying, and allocation costs can outweigh locality gains. Keep a consistent representation across a sufficiently long segment of the pipeline, or convert only at truly necessary boundaries.

## 10. Common Selection Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Thinking dataflow and DOD are two names for the same model | One addresses execution dependencies, the other addresses data representation | Evaluate the two axes separately |
| Thinking dataflow automatically optimizes memory | Graphs do not dictate object layout | Profile memory and choose layouts |
| Thinking SoA is always faster than AoS | Access patterns and runtime determine results | Benchmark representative workloads |
| Converting all code to primitive arrays prematurely | Adds complexity without proven gains | Optimize hot paths first |
| Turning every function into a tiny node | Scheduler and data movement cost more than computation | Choose granularity based on cost |
| Parallelizing nodes with shared mutable state | Race conditions and nondeterministic results | Use immutable results or clear ownership/partitioning |
| Copying batches at every edge | Memory bandwidth and GC increase | Reduce copies; use controlled buffer ownership |
| Confusing data-driven with data-oriented | Rules/config are not memory layout | Identify the actual problem to solve |

## 11. Decision and Implementation Process

A practical workflow can follow these steps:

1. **Describe dependencies:** draw stages, inputs/outputs, parallel branches, and joins.
2. **Measure the workload:** identify which nodes consume CPU, I/O, allocations, or memory bandwidth.
3. **Choose execution model:** use dataflow if dependencies/streams/orchestration require explicit management.
4. **Choose data representation:** keep AoS if suitable; test SoA/columnar/chunked layouts on hot paths when evidence warrants.
5. **Define ownership:** determine which node owns, may mutate, or may only read a batch.
6. **Control queues and concurrency:** set capacities, backpressure, and in-flight limits.
7. **Re-measure:** compare throughput, p95/p99 latency, allocations, GC, cache misses, and memory footprint.
8. **Verify correctness:** confirm ordering, isolation, deterministic behavior, and absence of data races.

### 11.1. Metrics to Track

| Group | Metrics |
| --- | --- |
| Dataflow | Node duration, queue wait, queue depth, in-flight count, backpressure, retries |
| Throughput | Records/s, batches/s, bytes/s |
| DOD / memory | Allocation rate, object count, heap footprint, GC pauses |
| CPU / memory hierarchy | Cache misses, memory bandwidth, vectorization where tools support it |
| End-to-end | p50/p95/p99 latency, error rate, deadline misses |

Do not draw conclusions from a single metric. Higher throughput at the expense of worse p99, memory, or error rates may be an unacceptable trade-off.

## 12. Selection Checklist

Before choosing or combining both approaches, answer:

- [ ] Does the main problem lie in dependencies/execution or data layout/access?
- [ ] Is the dependency graph, stream, or async stage complex enough to warrant dataflow?
- [ ] Is there a hot loop or batch workload large enough to warrant DOD?
- [ ] Have we profiled before changing representation?
- [ ] Does the access pattern read by entity or by field?
- [ ] Does AoS or SoA fit the majority of the actual workload?
- [ ] Are batches immutable or clearly owned when read by multiple branches?
- [ ] Does copying/serialization between nodes negate optimization benefits?
- [ ] Are queues, buffers, and in-flight work bounded?
- [ ] Have we benchmarked on representative JVMs, data, and hardware?
- [ ] Have we verified correctness, ordering, and concurrency safety?

## 13. Summary

Dataflow programming is a model that organizes computation around dependency graphs and data flow. It clarifies which nodes can run, which must wait, how branches coordinate, and how streams or asynchronous tasks are managed.

Data-Oriented Design organizes representation and access patterns around data. It focuses on locality, allocations, memory bandwidth, and scanning data to leverage hardware effectively.

The two approaches complement each other. A system can use dataflow to orchestrate the pipeline and apply DOD inside heavy-processing nodes. Choose based on measured bottlenecks: if dependencies need orchestration, consider dataflow; if memory access needs optimization, consider DOD; if both appear together, combine them across boundaries with clear ownership and data-movement costs.
