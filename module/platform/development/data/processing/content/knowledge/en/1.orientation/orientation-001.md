# What is data processing and what value does it create?

> **Chapter:** Orientation  
> **Module:** DATA_PROCESSING  
> **Topic:** From raw data to reliable results to support decisions and operations.

## Learning Objectives

After this lesson, you can:

1. Explain what data processing is, and identify the inputs and outputs of a data processing workflow.
2. Identify the steps of normalization, filtering, transformation, deduplication, joining, grouping, and aggregation.
3. Describe the business value created by an accurate and reliable pipeline.
4. Distinguish batch processing, streaming, and distributed processing at an orientation level.
5. Recognize why state, time windows, backpressure, error handling, and result verification are critical concerns.

## 1. What is data processing?

**Data processing** is the process of taking input data and applying deterministic rules and computations to produce output data suited to a target use case. Inputs can come from databases, CSV files, APIs, application logs, transaction events, or sensors. Outputs can be cleaned data, summary tables, time-based metrics, alert notifications, or a dataset for another system to consume.

For example, a sales system records thousands of transaction lines every day. These lines may contain inconsistently formatted product codes, orders sent multiple times, invalid quantities, or products missing from the catalog. To know the **actual revenue by product**, we must apply processing rules before summing the numbers.

A workflow can be visualized as follows:

~~~mermaid
flowchart LR
    A["Raw data sources"] --> B["Normalize and validate"]
    B --> C["Filter and deduplicate"]
    C --> D["Transform and join"]
    D --> E["Group and aggregate"]
    E --> F["Reliable data"]
    F --> G["Reports, alerts, decisions"]
    B -->|Invalid records| H["Log / quarantine for handling"]
~~~

Not every pipeline needs all of these steps, and the order may vary depending on business rules. The essential requirement is that **the output must have clear meaning, be reproducible, and be verifiable**.

### From Data to Value

| Layer | Example in a sales system | Question answered |
| --- | --- | --- |
| Raw data | Event "sold 2 pens", inconsistently entered product code | What was recorded? |
| Processed data | Valid transactions, standardized product codes, no duplicate counting | Which records are eligible to be counted? |
| Information | Quantity and revenue for each product | How many were sold, how much was earned? |
| Insight | Fast-selling products or revenue drops | What is happening? |
| Action | Adjust inventory, prioritize restocking, investigate anomalies | What should be done next? |

Data processing directly produces **usable output data and information**; business value emerges when those results help a system or a person make better decisions and take better actions.

## 2. What value does data processing create?

| Value | How the pipeline contributes | Example |
| --- | --- | --- |
| **Reliability** | Validation, format standardization, deduplication, reconciliation | Not double-counting revenue from replayed events |
| **Visibility** | Grouping and aggregating by product, date, region | Having revenue reports by product |
| **Responsiveness** | Updating metrics on a schedule or immediately on events | Detecting anomalous orders early |
| **Automation** | Applying the same rules to many records | Avoiding manual spreadsheet aggregation |
| **Scalability** | Partitioning data and work as load increases | Processing higher transaction volumes |
| **Control and traceability** | Recording rejection reasons, tracking inputs/outputs, rerunning | Explaining why two reports differ |

These benefits **do not appear automatically just by having processing code**. An addition operation that runs very fast but includes duplicate data still produces wrong results. Value depends on business rules, data quality, operational practices, and verifiability.

## 3. What tasks does a pipeline typically perform?

| Step | Meaning | Example |
| --- | --- | --- |
| **Normalize** | Bring data of the same kind to a uniform representation | " pen " and "PEN" both become "PEN" |
| **Validate / Filter** | Determine valid records and exclude records not used in computation | Quantity must be greater than 0 |
| **Deduplicate** | Avoid counting the same event again when data is resent | Each event ID is counted only once |
| **Transform** | Create new fields or change data structure | Line total = quantity × unit price |
| **Join / Enrich** | Combine data from multiple sources by key and rules | Match product code with the price catalog |
| **Group** | Collect records sharing a common key | Group transactions by product code |
| **Aggregate** | Compute sum, count, min/max, average, or other metrics | Total quantity, total revenue per product code |
| **Output** | Write results to where they are consumed | Report tables, dashboards, alert systems |

It is important to clearly define **valid records**, **the event identifier key**, **join behavior when data is missing**, and **aggregation formulas**. Invalid data should not be silently dropped in real systems: record the count of rejected records, the reasons, and how they will be handled next.

## 4. Illustrative Scenario: Store Revenue

Suppose a store receives five sales events. Each event has a unique ID, a product code, and a quantity:

| Event ID | Input product code | Quantity | Handling |
| --- | --- | ---: | --- |
| E-001 | " pen " | 2 | Normalized to PEN, accepted |
| E-002 | "book" | 1 | Normalized to BOOK, accepted |
| E-003 | "PEN" | 0 | Invalid: quantity equals 0 |
| E-004 | "UNKNOWN" | 3 | No matching product in the catalog |
| E-001 | " pen " | 2 | Event E-001 was resent, not counted a second time |

Price catalog used for the example:

| Product code | Unit price |
| --- | ---: |
| PEN | 5.000 VND |
| BOOK | 20.000 VND |

After normalization, validation, deduplication, and joining with the price table, the aggregated result is:

| Product code | Valid quantity | Revenue |
| --- | ---: | ---: |
| BOOK | 1 | 20.000 VND |
| PEN | 2 | 10.000 VND |
| **Total** | **3** | **30.000 VND** |

Out of five input records, the pipeline counts only two valid, unique events. If every record were summed without checks, the metrics would not accurately reflect sales activity.

**Example assumptions:** the event ID uniquely identifies a transaction; the catalog and unit prices match the time of the transaction. In real systems, prices can change over time: you often need to store the price at the time of sale or join with the price version effective when the event occurred. You should not use the current price to recalculate historical revenue.

## 5. Implementing a Basic Pipeline with Java Collections and Stream API

The **DATA_PROCESSING** module uses Java Collections and the Stream API to practice normalization, filtering, transformation, grouping, joining, and aggregation, and from there expands to batch, streaming, and distributed processing. The following example is an **in-memory batch**, running on **Java 17 or later**.

Save as **DataProcessingIntro.java**:

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DataProcessingIntro {
    record RawEvent(String eventId, String productCode, int quantity) {}
    record Event(String eventId, String productCode, int quantity) {}
    record Sale(String productCode, long quantity, BigDecimal revenue) {}
    record Summary(long quantity, BigDecimal revenue) {}

    public static void main(String[] args) {
        // Unit price catalog used to enrich transactions (join).
        Map<String, BigDecimal> priceBySku = Map.of(
            "PEN", new BigDecimal("5000"),
            "BOOK", new BigDecimal("20000")
        );

        List<RawEvent> source = List.of(
            new RawEvent("E-001", " pen ", 2),
            new RawEvent("E-002", "book", 1),
            new RawEvent("E-003", "PEN", 0),
            new RawEvent("E-004", "UNKNOWN", 3),
            new RawEvent("E-001", " pen ", 2)
        );

        // Normalize and filter out records ineligible for computation.
        List<Event> valid = source.stream()
            .map(raw -> new Event(
                raw.eventId().trim().toUpperCase(Locale.ROOT),
                raw.productCode().trim().toUpperCase(Locale.ROOT),
                raw.quantity()
            ))
            .filter(event -> !event.eventId().isBlank()
                && event.quantity() > 0
                && priceBySku.containsKey(event.productCode()))
            .toList();

        // Each eventId is counted only once.
        Map<String, Event> uniqueByEventId = valid.stream()
            .collect(Collectors.toMap(
                Event::eventId,
                Function.identity(),
                (first, replay) -> first,
                LinkedHashMap::new
            ));

        // Join with unit price, calculate line revenue, group, and aggregate by product code.
        Map<String, Summary> summaryBySku = uniqueByEventId.values().stream()
            .map(event -> new Sale(
                event.productCode(),
                event.quantity(),
                priceBySku.get(event.productCode())
                    .multiply(BigDecimal.valueOf(event.quantity()))
            ))
            .collect(Collectors.toMap(
                Sale::productCode,
                sale -> new Summary(sale.quantity(), sale.revenue()),
                (a, b) -> new Summary(
                    a.quantity() + b.quantity(),
                    a.revenue().add(b.revenue())
                ),
                TreeMap::new
            ));

        summaryBySku.forEach((sku, summary) ->
            System.out.printf("%s | %d | %s VND%n",
                sku, summary.quantity(), summary.revenue().toPlainString())
        );

        BigDecimal grandTotal = summaryBySku.values().stream()
            .map(Summary::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println("TONG | " + grandTotal.toPlainString() + " VND");

        // Verify against a known expected result for the sample dataset.
        if (grandTotal.compareTo(new BigDecimal("30000")) != 0) {
            throw new IllegalStateException("Doanh thu tong khong khop!");
        }
    }
}
~~~

Run the program:

~~~bash
javac DataProcessingIntro.java
java DataProcessingIntro
~~~

Expected output:

~~~text
BOOK | 1 | 20000 VND
PEN | 2 | 10000 VND
TONG | 30000 VND
~~~

### Understanding the Example

- **List** holds the input events; **Map** holds the price table, supporting unit price lookup by product code.
- **stream().map(...)** normalizes strings and computes line revenue; **filter(...)** keeps only records meeting the conditions.
- **Collectors.toMap(...)** keyed by event ID removes resent records; the first occurrence is kept in the example.
- **TreeMap** sorts results by product code; the merge function in **toMap** sums quantities and amounts when multiple transactions share the same product code.
- **BigDecimal** is more suitable than binary floating-point types for currency in this example; real applications also need rules for currency units, rounding, and tax policies.

The code is a simplified model to clearly illustrate the processing operations. In real systems, if two records have the **same eventId but different payloads**, you cannot blindly take the first record: you must detect conflicts and apply resolution rules. Calling **trim()** also assumes string fields are non-null; untrusted inputs need null checks first. Rejected records must be logged for reconciliation, rather than simply disappearing after **filter**.

**Terminology note:** The **Java Stream API** is a way to express a sequence of operations on data in Java. Using **stream()** on a **List** does not automatically turn a program into a continuous event processing system (stream processing), nor does it provide distributed execution, durable state storage, or fault tolerance.

## 6. How do batch, streaming, and distributed processing differ?

| Aspect | Batch processing | Stream processing | Distributed processing |
| --- | --- | --- | --- |
| How data is received | By bounded set, batch, or scheduled run | Events arrive continuously | Data/work is partitioned across multiple processes or machines |
| When results are produced | After processing the batch or parts of the batch | Typically updated per event or time window | Depends on how batch or stream is organized |
| Example | End-of-day revenue report | Near-real-time suspicious transaction detection | Large data aggregation across multiple nodes |
| Prominent issues | Late-arriving data, reruns, periodic reconciliation | State, late events, ordering, backpressure | Data partitioning, network transfer, synchronization, and recovery |

**Batch** and **streaming** primarily describe how data is processed over time. **Distributed** describes how compute resources are divided. Therefore, a system can be both **batch and distributed**, or both **streaming and distributed**.

Choose a processing approach based on actual requirements:

- Reports can tolerate a few hours of delay, data is bounded, and reruns are easy: you can start with batch.
- Alerts must appear within seconds of an event: consider streaming, along with the cost of managing state and failures.
- A single machine cannot handle the data volume or processing rate: consider distributed processing, after measuring actual bottlenecks.

No model is inherently better by default; you must balance **latency, accuracy, cost, complexity, and operability**.

## 7. Technical questions that emerge as systems grow

### State and Processing Keys

For example, **"have we seen eventId E-001 yet?"** requires remembering the set of processed event IDs. Cumulative revenue per product code is also a form of state. With continuous data, state can grow indefinitely without appropriate storage, cleanup, recovery, and retention policies. When distributed, events with the same key typically need to be routed to the component managing that key's state.

### Time Windows and Late Events

A requirement like **"count orders every 5 minutes"** must define the 5 minutes by **when the event occurred (event time)** or **when the system received/processed it (processing time)**. An event sent at 10:04 but arriving at 10:07 can change the result of the 10:00–10:05 window if measured by event time. Streaming systems typically need a policy for **how long to wait for late events, watermarks, and updating or finalizing results**.

### Backpressure

If a source produces 10,000 events/second while downstream stages only process 6,000, queues will grow. You need rate-limiting mechanisms, bounded buffers, capacity scaling, or overload-handling strategies. Otherwise, latency can spike, memory can be exhausted, or data can be lost.

### Errors, Retries, and Idempotency

Errors can stem from invalid data, unreachable external sources, or mid-run process crashes. **Retries** help overcome transient failures, but can also cause the same event to be counted twice. You need identifying keys, **idempotent** operations (repeating them causes no unintended result changes), checkpoints, or suitable recovery mechanisms. Guarantees like **at-least-once** or **exactly-once** are only meaningful when considering the entire path through to the result sink, not just a single transformation. Unprocessable records should have a quarantine path and reason metadata for traceability.

### Result Verification

A pipeline that "runs without errors" is not guaranteed to compute the right answer. You need to verify:

1. **Data contracts:** required fields, data types, unique keys, allowed values.
2. **Counts and reconciliation:** how many input, valid, duplicate, error, and output records; whether numbers reconcile according to rules.
3. **Calculation correctness:** test with small datasets that have known results, boundary cases, and currency values.
4. **Reprocessing:** whether rerunning a batch or replaying events wrongly inflates revenue.
5. **Freshness and monitoring:** up to what point in time data is updated, and whether any stage is delayed or failing.

In the example above, the simple reconciliation is **5 input records = 2 unique valid events + 1 invalid quantity record + 1 missing catalog record + 1 duplicate record**. The result must equal **3 items** and **30.000 VND**. In real systems, persist these metrics and reasons rather than checking only total revenue.

## 8. Self-Check Exercises

**Scenario 1.** The store receives a new event **E-005, BOOK, 1**. Assuming the price catalog is unchanged, what are the BOOK revenue and total revenue after processing?

**Scenario 2.** An event E-001 is resent after the program restarts. Why is deduplicating in an in-memory **Map** insufficient to prevent double-counting across runs?

**Scenario 3.** Sales reports are updated every night; another system must detect anomalies within a few seconds. Which system is suited to start with batch and which should consider streaming? Why?

**Suggested Answers:**

1. BOOK has 2 items and **40.000 VND**; total revenue is **50.000 VND**.
2. On restart, in-memory state is lost; you must persist state or design idempotent output writes with appropriate recovery mechanisms.
3. End-of-day reports can use batch; alerting within seconds is better suited to streaming, provided the design adequately handles failures, state, and latency.

## Key Takeaways

Data processing is a **rule-driven sequence of transformations from inputs to verifiable outputs**. In DATA_PROCESSING, you will progress from operations using **Java Collections and Stream API** to more complex problems in **batch, streaming, and distributed processing**. Always start by asking **"what does this result mean, by what rules is it computed, and how do we prove it is correct?"**; that is the foundation for data to genuinely support decisions and create value.
