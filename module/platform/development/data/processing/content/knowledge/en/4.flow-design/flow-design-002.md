# Linear, Branching, Merging Flows, and Dependency Graphs

> **Chapter:** Flow Design  
> **Module:** DATA_PROCESSING  
> **Focus:** Correctly representing data paths, inter-stage dependencies, and conditions required to produce reliable results.

## Learning Objectives

After this lesson, you can:

1. Identify and design a **linear pipeline**, **branching/fan-out**, **merging/fan-in**, and a **dependency graph**.
2. Distinguish **conditional routing**, **broadcasting data to multiple branches**, **dataset union**, **key-based join**, and **aggregating partial results**.
3. Define dependency relationships, trigger conditions, synchronization points, error branches, outputs, and reconciliation invariants for each stage.
4. Illustrate flow patterns using **Java Collections and the Stream API** over a bounded batch.
5. Recognize how branching and merging affect correctness, ordering, state, latency, throughput, resources, and recovery when moving to batch, streaming, or distributed processing.

## 1. From Individual Operations to Flow Design

In **DATA_PROCESSING**, we normalize, filter, transform, group, join, and aggregate data. However, a pipeline is not just a list of `map()`, `filter()`, or `collect()` calls: **how stages receive data, branch, wait for one another, and combine results** also determines correctness.

Suppose a sales system receives data from **WEB** and **STORE**, and needs to build a total revenue report by product, emit alerts for high-value transactions, and record invalid records. Multiple requirements appear simultaneously:

- Data from both sources must be brought into a common format.
- Invalid records must go to a quarantine branch and never enter revenue.
- Replayed events must be deduplicated before computing metrics.
- Revenue can be computed per channel and then summed by SKU.
- The alerting branch must receive the same valid, unique events.
- The final report must wait for the results it depends on.

This forms a **processing graph** with linear segments, branching segments, and merging segments:

~~~mermaid
flowchart LR
    W["WEB source"] --> U["Union raw data"]
    S["STORE source"] --> U
    U --> N["Normalize"]
    N --> V{"Valid?"}
    V -->|No| Q["Quarantine / error reconciliation"]
    V -->|Yes| D["Deduplicate by eventId"]
    D --> BW["WEB revenue branch"]
    D --> BS["STORE revenue branch"]
    D --> A["Alert branch"]
    BW --> M["Merge metrics by SKU"]
    BS --> M
    R["SKU catalog"] --> J["Join catalog info"]
    M --> J
    J --> F["Final report"]
    A --> F
~~~

In the diagram, `Union`, `Join`, and `Merge metrics` all have multiple inputs, yet they are **not the same operation**. Each type has distinct semantics, which will be clarified in the following sections.

## 2. Linear Pipeline: Sequential Stages One After Another

A **linear pipeline** has a main path consisting of a chain of stages. The output of one step is the input to the next:

~~~mermaid
flowchart LR
    A["Source data"] --> B["Normalize"]
    B --> C["Filter data"]
    C --> D["Transform"]
    D --> E["Aggregate"]
    E --> F["Write results"]
~~~

Example: read CSV lines containing `sku`, `quantity`, `unitPriceVnd`; trim whitespace, normalize SKU codes, exclude records with invalid quantities, compute `amount = quantity × unitPriceVnd`, sum revenue by SKU, and write the result table.

| Stage | Input Contract | Output Contract | Invariant or Check |
| --- | --- | --- | --- |
| Read | File matching schema/version | Raw records | Record total lines read |
| Normalize | Input strings with varying formats | Consistent SKU codes | Do not alter key meaning |
| Validate/filter | Normalized records | Valid records | Every excluded record has a reason |
| Transform | Valid quantity and unit price | Per-record amount | No arithmetic overflow or unit mismatch |
| Aggregate | Unique valid events | Total amount per SKU | Sum across SKUs matches sum across events |
| Sink | Metric table and metadata | Versioned published output | Rewriting does not double effects |

### 2.1. When Is a Linear Pipeline Appropriate?

A linear flow is easy to describe and verify when data follows **one main processing path**, each step has a clear contract, and there is little need to reuse intermediate results. However:

- **Filtering before recording reasons** can destroy reconciliation capability.
- **Aggregating before deduplicating** can count an event twice.
- **Converting units after summing mixed-unit values** produces meaningless numbers.
- **Choosing operation order** must be based on semantics, not just writing shorter code.

A pipeline with an error branch can still have a **linear main processing path**. The design goal is to faithfully represent important data paths, rather than forcing every case into a single straight chain.

## 3. Branching: One Data Source, Multiple Processing Paths

**Branching (fan-out)** occurs when a stage's output is sent to multiple downstream stages. At least two types must be distinguished:

### 3.1. Mutually Exclusive Conditional Routing

A record is **classified into exactly one of the branches** based on a defined condition, such as `valid` or `invalid`:

~~~mermaid
flowchart TD
    A["Normalized record"] --> B{"Valid?"}
    B -->|Yes| C["Business processing"]
    B -->|No| D["Quarantine + reason"]
~~~

Java example:

~~~java
Map<Boolean, List<Sale>> routed = normalized.stream()
    .collect(Collectors.partitioningBy(sale -> isValid(sale)));
List<Sale> valid = routed.get(true);
List<Sale> invalid = routed.get(false);
~~~

This is an **illustrative snippet**; `Sale`, `normalized`, and `isValid` are defined by the specific program. With a general predicate returning `true/false`, every record is placed into one group, yielding the invariant:

\[
N_{\text{input}}=N_{\text{valid}}+N_{\text{invalid}}
\]

If adding states like *pending* or *unknown*, groups must be defined to be **exhaustive and mutually exclusive**, or explicitly document when a record belongs to multiple groups. Never implicitly treat *unknown* as *valid*.

### 3.2. Broadcast / Fan-Out of the Same Data to Multiple Branches

A **valid, unique** sales event can simultaneously feed revenue aggregation and high-value transaction checks:

~~~mermaid
flowchart TD
    A["Valid deduplicated event"] --> B["Revenue aggregation"]
    A --> C["High-value alerts"]
    A --> D["Volume statistics"]
~~~

In this example, a single event can appear in **multiple valid branches**. You must not sum the output record counts across branches and treat that sum as the number of **unique source events**.

**Java Stream API note:** a `Stream` that has executed a terminal operation cannot be reused. To run multiple aggregations over the same in-memory data, retain a `List` or suitable `Collection`, then create a **new stream for each branch**. This simulates branching in memory; it is not a continuous event delivery mechanism with delivery guarantees.

### 3.3. Branching by Key or Data Partition

We can also route flows by `channel`, `country`, `productId`, or `orderId` for distinct or parallel processing:

~~~java
Map<String, List<Sale>> byChannel = accepted.stream()
    .collect(Collectors.groupingBy(Sale::channel));
~~~

If downstream needs an aggregation by SKU across **both channels**, a proper merge stage is required. When maintaining per-key state, partitioning must also ensure related records are processed consistently; do not arbitrarily change worker counts in ways that scramble business ordering.

### 3.4. Error Branching Is Part of the Data Path

For a pipeline requiring reconciliation, the error branch needs at least:

- The original record or a reference to the original record.
- A reason code (`INVALID_QUANTITY`, `UNKNOWN_SKU`, `EVENT_ID_CONFLICT`, etc.).
- Timestamp, source, contract version, and correlation identifier.
- Processing status: newly detected, awaiting fix, reprocessed, or closed per policy.

Simply counting errors and discarding contents can make fixing or auditing reports impossible. On the other hand, error data may contain sensitive information; quarantine storage needs appropriate access control and retention limits.

## 4. Merging: Multiple Inputs Producing One Result

The term **merge / fan-in** can refer to several distinct operations. Specify the exact contract before implementing.

| Merge Type | Meaning | Output | Example |
| --- | --- | --- | --- |
| **Union / concat** | Combine records from multiple sources with compatible schemas | Record set containing all occurrences | Combine WEB and STORE events |
| **Ordered merge** | Interleave sorted streams by a key/timestamp | Single stream following the chosen ordering rule | Merge two sequenced event streams |
| **Join** | Match records between two sources by key/condition | Enriched records | Attach SKU to product catalog |
| **Aggregation fan-in** | Combine per-branch results via a merge rule | One combined aggregate | Sum WEB and STORE revenue by SKU |
| **Barrier / dependency sync** | Wait for all required results to finish | Signal or input for next step | Publish report only after mandatory branches finish |

### 4.1. Union Does Not Automatically Deduplicate

Suppose:

~~~text
WEB:   [W-01, W-02, W-02]
STORE: [S-01, S-02]
Union: [W-01, W-02, W-02, S-01, S-02]
~~~

A **union-all semantics preserving every occurrence** still contains `W-02` twice. To deduplicate, a **separate stage** with an explicit key and comparison rule is required. In Java, concatenating two sources can be simulated with `Stream.concat(web.stream(), store.stream())`; calling `distinct()` is only appropriate when `equals/hashCode` matches the intended duplicate semantics. For transactions, a business key like `eventId` and a conflict-handling policy are usually required.

When two sources have different schemas, **normalize to a common schema or tag the source** before unioning. Identical identifiers across two sources do not necessarily represent the same event; define the uniqueness scope of IDs.

### 4.2. Join Differs from Aggregation Fan-In

Suppose the catalog contains:

| SKU | Category |
| --- | --- |
| PEN | STATIONERY |
| BOOK | BOOKS |

**Joining** by SKU adds the category to each record or summary table. A join can multiply row counts if the catalog key is **not unique**, since one input record matches multiple reference records. With a one-SKU ↔ one-category contract, verify uniqueness of the catalog table.

**Aggregation fan-in**, on the other hand, takes totals already computed per channel and **adds units and revenue** for the same SKU:

| Branch | SKU | Units | Revenue |
| --- | --- | ---: | ---: |
| WEB | PEN | 2 | 10,000 VND |
| WEB | BOOK | 1 | 20,000 VND |
| STORE | PEN | 3 | 15,000 VND |

After fan-in:

| SKU | Units | Revenue |
| --- | ---: | ---: |
| PEN | 5 | 25,000 VND |
| BOOK | 1 | 20,000 VND |

To merge cleanly, all branches must use **the same revenue definition, currency unit, time period, and deduplication rules**. You cannot add `USD` and `VND` metrics, or gross and net-of-refund metrics, without agreed conversions and rules.

### 4.3. When Can Partial Aggregations Be Combined?

Addition of counts and amounts is mathematically associative:

\[
(a+b)+c=a+(b+c)
\]

Therefore, you can aggregate per partition and add the results **if inputs are not double-counted and appropriate arithmetic is used**. However, state subtractions, taking the latest record, averages, or time-based joins require greater care:

- **Arithmetic mean:** do not average two branch averages and divide by two if sample sizes differ. Merge `(sum, count)` pairs, then compute `sum / count`.
- **Last-write-wins:** clearly define a trustworthy version/timestamp and tie-breaking rules.
- **Join:** specify key relationship rules, multiplicity, and missing-record handling.
- **Floating-point numbers:** addition order can introduce rounding errors; money should use exact numeric types such as `long` in minor units with overflow checks, or `BigDecimal`.

## 5. Dependency Graph: Specifying What Must Wait for What

A **dependency graph** represents stages or tasks as **nodes** and prerequisite relationships as **directed edges**. The graph answers:

1. Which steps can start immediately and which require outputs from other steps?
2. Which two branches are independent and can execute concurrently?
3. Where must execution **wait** for multiple results?
4. When a step fails, which steps are no longer eligible to run?
5. Which stage lies on the slowest path and bounds completion time?

Example described by task names:

~~~mermaid
flowchart LR
    A["A: Read data"] --> B["B: Normalize"]
    B --> C["C: Validate"]
    C --> D["D: Aggregate WEB"]
    C --> E["E: Aggregate STORE"]
    C --> F["F: Emit alerts"]
    D --> G["G: Merge by SKU"]
    E --> G
    G --> H["H: Final report"]
    F --> H
~~~

Here, `G` depends on **both D and E**; `H` depends on **G and F**. D, E, and F can be scheduled independently **after C**, depending on resources and execution mechanisms.

### 5.1. DAGs and Topological Order

For a single-pass pipeline without control loops, the graph is typically a **Directed Acyclic Graph (DAG)**. A valid **topological order** is an ordering where every stage appears **after the stages it depends on**.

For the example above, `A, B, C, D, E, F, G, H` is valid; `A, B, C, F, E, D, G, H` is also valid. However, `G` appearing before `D` or `E` violates dependencies.

**A graph does not execute itself:** a DAG describes prerequisite conditions. Whether branches truly run in parallel depends on the scheduler, worker count, resources, and synchronization mechanism. Using the Java `Stream API` does not automatically create a scheduler for a multi-stage DAG.

### 5.2. Distinguishing Data Dependencies from Control Dependencies

| Dependency Type | Meaning | Example |
| --- | --- | --- |
| **Data dependency** | Downstream step needs upstream output | Aggregation needs deduplicated records |
| **Control dependency** | Downstream step runs only after a condition or approval | Publish only after reconciliation passes |
| **External source dependency** | Step needs reference data/service ready | Join needs the right catalog snapshot version |
| **Time dependency** | Step waits for period/window/watermark boundary | Finalize report after allowed lateness window |

Not every edge transfers a set of records. Some edges denote **completion or verification conditions**. During design, document why an edge exists and what output must be guaranteed.

### 5.3. Critical Path and Completion Time

Suppose processing times in seconds during a batch run are:

| Task | A | B | C | D | E | F | G | H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Duration | 2 | 3 | 1 | 4 | 6 | 2 | 2 | 1 |

Assume sufficient resources for D, E, and F to run in parallel, zero orchestration overhead, and all inputs ready. After `A→B→C`, the three branches take **4, 6, and 2 seconds** respectively. `G` waits for D and E, so it takes **2 seconds** afterward; `H` waits for G and F, taking **1 more second**.

The ideal completion time along the critical path `A→B→C→E→G→H` is:

\[
2+3+1+6+2+1=15\ \text{seconds}
\]

Total duration if executed strictly sequentially is 21 seconds. **Splitting branches reduces runtime only if they can genuinely run concurrently without saturating shared resources.** Adding too many branches that overload the sink or CPU can increase latency.

### 5.4. What About Cyclic Graphs?

Processes with feedback loops, retries, or iterative processing can be described using cyclic graphs. However, if an orchestration system **requires a DAG**, model a single processing pass as a DAG and place iteration outside, or use a stage/architecture that explicitly supports iteration.

Do not draw a data edge back to an earlier stage without specifying **stopping conditions, retry limits, state storage, and recomputation semantics**: arbitrary cycles can cause infinite loops or duplicate effects.

## 6. Designing a Flow Graph from Business Requirements

A verifiable design approach moves from **data contracts** to **dependency edges**:

| Design Step | Question to Answer | Expected Outcome |
| --- | --- | --- |
| **1. Identify sources and sinks** | Where is data? What do reports/alerts need? | List of inputs and outputs with schemas |
| **2. List transformations** | Which normalize, validate, filter, dedup, join, aggregate steps are needed? | Stages with clear responsibilities |
| **3. Classify data paths** | Which records go to which branch? Are branches exclusive or shared? | Routing conditions and fan-out |
| **4. Choose merge types** | Record union, key join, or summing branch totals? | Fan-in rules and invariants |
| **5. Draw dependencies** | What data is needed before running? Which branches must finish first? | DAG or controlled cyclic process |
| **6. Define errors and retries** | How are branch failures, missing branches, replays, or timeouts handled? | Success/provisional/missing states and recovery |
| **7. Set metrics and verify** | How are correctness, latency, throughput, and resources measured? | Test dataset, reconciliation, and acceptance criteria |

### 6.1. Example Stage Contract Specification

~~~yaml
stageId: aggregate_revenue_by_sku
input: "Valid, unique SALE records with sku and VND price"
output: "revenueBySku: {sku, units, revenueVnd}"
dependsOn:
  - validated_and_deduplicated_sales
groupKey: sku
invariants:
  - "Each eventId contributes at most once"
  - "Total revenueBySku equals total amount of accepted inputs"
onInvalidInput: "Do not aggregate; route to quarantine with error code"
onFailure: "Report error; do not publish incomplete final result"
~~~

This is merely an **illustrative documentation template**, not a mandatory framework configuration file. An equivalent specification can be written as a table or dedicated schema, provided it is clear and testable.

### 6.2. There Is No Single Merge Point for Everything

A pipeline may need multiple merge points: `Union` to combine source data, `Join` to attach catalog attributes, `fan-in` to sum partial results, and `barrier` to wait for reconciliation checks. Name them clearly:

- `union_source_events`
- `join_product_catalog`
- `merge_channel_revenue`
- `wait_for_metrics_and_alerts`

Stage names expressing **semantics** are much easier to audit than generic names like `merge1`.

## 7. Java 17 Example: Linear, Branching, and Fan-In Flows

The example uses **two bounded data sources**, WEB and STORE; each sales record contains `eventId`, channel, SKU, quantity, and unit price in VND. A product catalog table validates SKUs and attaches product categories.

### 7.1. Input Data and Expected Output

| Source | `eventId` | SKU | Quantity | Unit Price | Handling |
| --- | --- | --- | ---: | ---: | --- |
| WEB | W-01 | ` pen ` | 2 | 5,000 VND | Valid; normalize SKU |
| WEB | W-02 | BOOK | 1 | 20,000 VND | Valid; eligible for alert |
| WEB | W-02 | BOOK | 1 | 20,000 VND | Replay of same event |
| STORE | S-01 | PEN | 3 | 5,000 VND | Valid |
| STORE | S-02 | empty | 1 | 10,000 VND | Invalid |
| STORE | S-03 | UNKNOWN | 1 | 4,000 VND | SKU missing from catalog |

Rules:

- `eventId` is assumed **unique across both sources**. If IDs are only unique within each source, use a composite key `(source, eventId)` or another namespace.
- Accept only `WEB` and `STORE`; trim SKU whitespace and uppercase using `Locale.ROOT`; quantity > 0 and unit price ≥ 0.
- Unit price is in **integer VND**; check for arithmetic overflow.
- Duplicate ID with identical normalized content: count once; duplicate ID with different payload: quarantine as **conflict**.
- After deduplication, branch to compute per-channel totals and emit alerts for transactions of **at least 20,000 VND**.
- Channel revenues are **fanned-in by SKU**. The catalog attaches categories for display.

Expected outcome: **6 input records = 3 unique valid events + 1 duplicate + 2 quarantined records**. Revenue **PEN = 25,000 VND**, **BOOK = 20,000 VND**, total **45,000 VND**; alert event **W-02**.

### 7.2. Complete Code

Save as **FlowDesignDemo.java** and run with **Java 17 or newer**:

~~~java
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class FlowDesignDemo {
    record Sale(
        String eventId, String channel, String sku,
        long quantity, long unitPriceVnd
    ) {}

    record Metric(long units, long revenueVnd) {
        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd)
            );
        }
    }

    static String normalizedCode(String value) {
        return value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
    }

    static Sale normalize(Sale raw) {
        return new Sale(
            raw.eventId() == null ? "" : raw.eventId().trim(),
            normalizedCode(raw.channel()),
            normalizedCode(raw.sku()),
            raw.quantity(),
            raw.unitPriceVnd()
        );
    }

    static boolean valid(
        Sale sale, Map<String, String> categoryBySku
    ) {
        if (sale.eventId().isBlank()
            || !Set.of("WEB", "STORE").contains(sale.channel())
            || !categoryBySku.containsKey(sale.sku())
            || sale.quantity() <= 0
            || sale.unitPriceVnd() < 0) {
            return false;
        }
        try {
            Math.multiplyExact(sale.quantity(), sale.unitPriceVnd());
            return true;
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    public static void main(String[] args) {
        Map<String, String> categoryBySku = Map.of(
            "PEN", "STATIONERY",
            "BOOK", "BOOKS"
        );

        List<Sale> web = List.of(
            new Sale("W-01", "WEB", " pen ", 2, 5000),
            new Sale("W-02", "WEB", "BOOK", 1, 20000),
            new Sale("W-02", "WEB", "BOOK", 1, 20000)
        );
        List<Sale> store = List.of(
            new Sale("S-01", "STORE", "PEN", 3, 5000),
            new Sale("S-02", "STORE", "", 1, 10000),
            new Sale("S-03", "STORE", "UNKNOWN", 1, 4000)
        );

        // Two sources -> union -> normalize stage (linear).
        List<Sale> normalized = Stream.concat(
            web.stream(), store.stream()
        ).map(FlowDesignDemo::normalize).toList();

        // Branch routing: each record belongs to one true/false group.
        Map<Boolean, List<Sale>> routed = normalized.stream()
            .collect(Collectors.partitioningBy(
                sale -> valid(sale, categoryBySku)
            ));
        List<Sale> quarantine = new ArrayList<>(routed.get(false));

        // Deduplication stage: prevent replayed records from being treated as new events.
        Map<String, Sale> uniqueById = new LinkedHashMap<>();
        int duplicates = 0;
        for (Sale sale : routed.get(true)) {
            Sale previous = uniqueById.putIfAbsent(sale.eventId(), sale);
            if (previous != null) {
                if (previous.equals(sale)) {
                    duplicates++;
                } else {
                    quarantine.add(sale); // In production, attach reason CONFLICT.
                }
            }
        }

        // Fan-out by channel: each group computes local metrics.
        Map<String, List<Sale>> byChannel = uniqueById.values().stream()
            .collect(Collectors.groupingBy(
                Sale::channel, TreeMap::new, Collectors.toList()
            ));

        Map<String, Metric> totalBySku = new TreeMap<>();
        for (List<Sale> branch : byChannel.values()) {
            Map<String, Metric> partial = branch.stream()
                .collect(Collectors.toMap(
                    Sale::sku,
                    sale -> new Metric(
                        sale.quantity(),
                        Math.multiplyExact(
                            sale.quantity(), sale.unitPriceVnd()
                        )
                    ),
                    Metric::plus,
                    TreeMap::new
                ));

            // Aggregation fan-in: sum metrics for the same SKU.
            partial.forEach((sku, metric) ->
                totalBySku.merge(sku, metric, Metric::plus)
            );
        }

        // Independent broadcast branch: alert on high-value records.
        List<String> alerts = uniqueById.values().stream()
            .filter(sale -> Math.multiplyExact(
                sale.quantity(), sale.unitPriceVnd()
            ) >= 20_000L)
            .map(Sale::eventId)
            .sorted()
            .toList();

        // Join/lookup SKU catalog for final output.
        totalBySku.forEach((sku, metric) ->
            System.out.printf(
                "%s (%s): units=%d revenue=%d VND%n",
                sku, categoryBySku.get(sku),
                metric.units(), metric.revenueVnd()
            )
        );
        System.out.printf(
            "input=%d accepted=%d duplicate=%d quarantine=%d%n",
            normalized.size(), uniqueById.size(),
            duplicates, quarantine.size()
        );
        System.out.println("alerts=" + alerts);

        // Verify results within this sample batch.
        long revenue = totalBySku.values().stream()
            .mapToLong(Metric::revenueVnd)
            .reduce(0L, Math::addExact);
        if (normalized.size()
                != uniqueById.size() + duplicates + quarantine.size()
            || revenue != 45_000L
            || !new Metric(5, 25_000).equals(totalBySku.get("PEN"))
            || !new Metric(1, 20_000).equals(totalBySku.get("BOOK"))
            || !alerts.equals(List.of("W-02"))) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }
    }
}
~~~

Run:

~~~bash
javac FlowDesignDemo.java
java FlowDesignDemo
~~~

Deterministic output on the sample data:

~~~text
BOOK (BOOKS): units=1 revenue=20000 VND
PEN (STATIONERY): units=5 revenue=25000 VND
input=6 accepted=3 duplicate=1 quarantine=2
alerts=[W-02]
~~~

### 7.3. Mapping Code to Flow Diagram

| Design Component | Related Code | Meaning |
| --- | --- | --- |
| **Source union** | `Stream.concat(web.stream(), store.stream())` | Concatenate two bounded sources, retaining replayed records |
| **Linear flow** | `map(FlowDesignDemo::normalize)` | Normalize each record before validation |
| **Exclusive routing** | `partitioningBy(valid)` | Separate valid and quarantined records; each goes to one group |
| **Deduplication** | `putIfAbsent` by `eventId` | Ensure each valid ID takes effect once in the batch |
| **Channel branching** | `groupingBy(Sale::channel)` | Split WEB/STORE to compute separate metrics |
| **Fan-in** | `totalBySku.merge(..., Metric::plus)` | Sum metrics of the same SKU across branches |
| **Broadcast branch** | New stream from `uniqueById.values()` | Reuse deduplicated data for alerts |
| **Catalog join** | `categoryBySku.get(sku)` | Attach category for display |
| **Reconciliation barrier** | End-of-program invariant checks | Accept results only when numbers match |

The example uses **a batch and in-memory data structures**. Splitting into `List`s and calling sequential streams **does not mean the branches actually execute concurrently**. The Java Stream API is a tool for expressing transformations; continuous streaming, distributed execution, queues, and checkpoints require additional operational design.

**Limitations of the example:** the `quarantine` branch only holds records without error codes and without durable storage; the join uses a simple catalog snapshot; `eventId` is assumed unique across both sources. When multiple valid events share an `eventId` with different payloads, a production application must record the conflict reason and handle it properly. Persist source records, contract versions, reference data, and metadata for accurate reruns; do not treat in-memory state from a single run as durable deduplication state.

## 8. Batch, Streaming, and Distributed Execution: Same Diagram, Different Operations

### 8.1. Batch

With bounded batches, you can read all data, produce intermediate datasets, and combine per-branch results. An end-of-day report typically requires:

- Identifying `batchId`, data period, source snapshots, and reference catalogs.
- Ensuring mandatory branches finish **before publishing** official figures.
- If a branch fails, recording a failed or provisional status rather than publishing a partially missing summary table as complete.
- Supporting **reruns** with identical results and sink writes that do not duplicate data.

A distributed batch pipeline can perform map/partial aggregation across multiple nodes and then merge. In that case, shuffle cost, intermediate data volume, and key skew directly affect speed.

### 8.2. Continuous Streaming

In streaming, data sources may **have no endpoint**, so you cannot wait for "all events to arrive" before running fan-in or join. Contracts typically require:

| Concern | Design Question |
| --- | --- |
| **Time** | Use event time, ingestion time, or processing time? |
| **Window** | Tumbling, sliding, or session window? Which timezone defines window boundaries? |
| **Watermark** | When can a window be published; how are overly late events handled? |
| **Stream-to-stream join** | Join by which key and time interval; how long is state retained? |
| **Fan-in** | Are two branches synchronized by the same period/window/version or updated asynchronously? |
| **Replay** | Does an event passing through multiple branches cause duplicate effects at the sink? |
| **Backpressure** | When one branch slows down, how are the source and other branches throttled? |
| **Recovery** | How are state, checkpoints, and sink results recovered consistently? |

For example, revenue per **[10:00, 10:05)** window by event time. A WEB event occurring at 10:04 but arriving at 10:08 still belongs to the 10:00–10:05 window; the pipeline needs a late-data policy. If one branch closes at 10:06 while the other is still waiting for the 10:04 record, the final report can be **incomplete** unless there is a contract for watermarks, wait times, or result updates.

**Unioning two streams does not guarantee global ordering**: arrival times of events can interleave. If you must update state by `orderId`, design logical ordering and key-based partitioning instead of relying on the physical arrival order of a merge.

### 8.3. Distributed Processing

A multi-branch graph does not automatically run distributedly. When running across multiple machines/nodes, consider:

1. **Partitioning:** where is data with the same key routed; does changing the worker count affect ordering/state?
2. **Fan-out:** must an event be delivered to every consumer that needs it; how is receipt acknowledged?
3. **Fan-in:** which window/version tags each partition's result to prevent merging across wrong periods?
4. **Slow nodes and skew:** a hot key can make one branch much slower than others.
5. **Retries:** when a node fails, completed work must be safely replayable and sinks must handle writes idempotently.
6. **Resource costs:** more branches can increase network, RAM, state storage, checkpointing, and orchestration overhead.

### 8.4. Choices When One Branch Fails

| Policy | Meaning | Appropriate When |
| --- | --- | --- |
| **Fail whole report** | Do not publish final report if a mandatory branch fails | Financial reporting, reconciliation requiring complete data |
| **Partial with explicit status** | Publish provisionally with an `INCOMPLETE` flag and list of missing branches | Decision-support dashboards that accept provisional data |
| **Retry/backoff** | Retry transient errors within bounds | Intermittent API/DB dependencies |
| **Quarantine selected records** | Separate contract-violating records, continue with valid data | Record-level errors can be handled separately |
| **Recompute/upsert** | Recompute and replace results by version/window | Late events or delayed branches supported by the contract |

There is no universal policy for every pipeline. Rules must specify **which results are provisional**, **which are final**, and **who or which system consumes them**.

## 9. Verifying a Flow Graph Before Production

A syntactically valid graph does not guarantee correct results. A verification suite should cover:

| Scenario | Expected Outcome |
| --- | --- |
| Valid event from WEB | Follows correct business branch; counted once |
| Valid event from STORE | Result fanned-in properly by SKU |
| Duplicate event | Does not increase revenue; `duplicate_count` increments |
| SKU missing from catalog | Goes to error branch with reason code, excluded from totals |
| High-value event | Included in revenue and appears in alert branch |
| Single record passing through multiple broadcast branches | Not counted as multiple distinct source events |
| Fan-in of two branches with same SKU | Total units/revenue equals sum of branch metrics |
| Fan-in of two branches with different units/periods | Detected as incompatible; never silently summed |
| One branch slow or missing | Report waits or marks provisional per policy |
| One branch fails after another writes to sink | Recovery/rewrite does not double effects |
| Changing partition or worker count | Preserves per-key invariants without drops or duplicates |
| Late-arriving event time | Assigned to right window and produces revision if contract allows |

### 9.1. Observability Metrics by Stage and Edge

| Group | Example Metrics | Purpose |
| --- | --- | --- |
| **Input and reconciliation** | `input_count`, `valid_count`, `duplicate_count`, `quarantine_count` | Know where every record goes |
| **Per branch** | `branch_input_count`, `branch_output_count`, `branch_error_count` | Detect branches missing data or failing |
| **Per merge** | `merge_pending`, `window_version`, `join_miss_count` | Detect stalled waits or incomplete joins |
| **Latency** | `stage_duration`, `queue_wait`, `end_to_end_p95`, `data_freshness` | Identify critical path and freshness |
| **Throughput** | `arrival_rate`, `completed_rate`, `consumer_lag` | Detect backlog |
| **Resources** | CPU, heap/GC, disk I/O, network, state size | Find bottlenecks, control costs |
| **Recovery** | `retry_count`, `checkpoint_age`, `recovery_time` | Assess correctness under failure |

**Reconciliation must match branching semantics:**

- For **exclusive** branches, the sum of branch outputs equals input count if every record is classified exactly once.
- For **broadcast** branches, the sum of branch outputs can be **greater than** source event count, and that is expected behavior.
- For **union**, pre-filter output count equals the sum of records from all sources, including duplicates (under union-all semantics).
- For **join**, output row count depends on key multiplicity and join type; never assume row count remains constant.
- For **aggregation**, output group count is usually smaller than source record count; reconcile **aggregate totals** and contributing event counts rather than relying solely on row counts.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "A pipeline must be a straight chain." | It can branch, merge, have multiple sources/sinks, and dependency relationships. |
| "All branches are mutually exclusive." | Conditional routing can be exclusive, whereas broadcast delivers the same event to multiple branches. |
| "Union deduplicates automatically." | Combining sources can preserve duplicates; dedup requires its own key and contract. |
| "Join and merge both mean adding data." | Join matches records by relation; fan-in aggregation sums results; union concatenates records. |
| "Joining an SKU with a catalog always yields one row." | If the catalog has multiple rows per key, a join can multiply rows. |
| "Having a DAG means branches run in parallel." | A graph describes dependencies; the scheduler and resources determine execution. |
| "Merging averages of two branches equals the mean of the two numbers." | You must merge sums and counts if sample sizes differ. |
| "Java `stream()` is event streaming." | Java Stream API on a List does not provide unbounded event streams, state, or backpressure. |
| "A report can be published once the fastest branch finishes." | You must know which branches the report depends on and the policy when others are incomplete. |
| "Adding workers always improves performance." | Bottlenecks can occur at fan-in, hot partitions, network, checkpointing, or the sink. |

## 11. Self-Check

### Questions

1. A pipeline receives data from WEB and STORE, each with 10 records. If union preserves all occurrences, how many records are in the output immediately after union? If two records represent the same event, does it automatically become 19?
2. After validation, an event must go into both revenue calculation and fraud checking. Is this exclusive routing or broadcast? Why?
3. WEB branch has `PEN: 2 items, 10,000 VND`; STORE has `PEN: 3 items, 15,000 VND`. What is the aggregation fan-in for PEN?
4. Two partitions have average temperatures of **20°C from 2 records** and **30°C from 8 records**. What is the true combined average? Why shouldn't you take `(20+30)/2`?
5. In DAG `A→B`, `A→C`, `B→D`, `C→D`, can D run once B finishes while C has not finished? What is one valid topological order?
6. A daily report consumes results after both WEB and STORE branches. When STORE fails, can WEB's result be published as the complete report?
7. In streaming, an event has event time 10:04 but arrives at 10:08; window [10:00, 10:05) was already published. What must the design specify?
8. Why might adding workers to an upstream branch fail to shorten report time if the fan-in or sink step is bottlenecked?

### Suggested Answers

1. **20 records** immediately after union; deduplication is a separate stage with event-identification rules and does not happen automatically.
2. **Broadcast/fan-out** because the same valid event is used for both objectives rather than being routed exclusively.
3. **PEN: 5 items, 25,000 VND**, assuming the two branches do not double-count and use the same revenue rules.
4. **28°C**, because the weighted average is `(20×2 + 30×8)/(2+8) = 28`. Each mean must be paired with its sample count.
5. **No**, D must wait for both B and C. One valid topological order is `A, B, C, D`; `A, C, B, D` is also valid.
6. **No** if the contract requires a complete report; publish provisionally only when policy allows and tag it `INCOMPLETE`.
7. It must specify **event time, watermark, allowed lateness, windows, revision/upsert semantics, or a late-event channel**.
8. Because completion time also depends on the **critical path and the capacity of the merge/sink stage**; speeding up one branch does not help if another branch or shared stage limits throughput.

## Key Takeaways

- **Linear pipeline:** each main stage receives the previous stage's output, suitable when there is a single sequential path.
- **Branching:** can be **exclusive routing** or **broadcasting the same data to multiple targets**; reconcile according to branch type.
- **Merging:** distinguish **union/concat**, **join**, **merging partial aggregations**, and **waiting for multiple completion conditions**.
- **Dependency graph:** specifies which step depends on which; in a DAG, topological order must respect edges, while completion time depends on the critical path and resources.
- **Correctness:** depends on keys, deduplication, units, merge semantics, and branch completeness, not just whether the diagram finishes running.
- **Batch, streaming, distributed:** require additional contracts for state, time windows, late data, backpressure, errors, retries, checkpoints, and result verification.

In **DATA_PROCESSING**, designing a good pipeline means clarifying **which paths data flows through, why it splits or merges there, which results must be waited on, and what conditions prove the output is right**. Once these relationships are clearly described, implementing them with **Java Collections and the Stream API** or scaling to batch, streaming, and distributed processing rests on a consistent foundation.
