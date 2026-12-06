# Terminology: record, dataset, event, stage, and pipeline

> **Chapter:** Orientation  
> **Module:** DATA_PROCESSING  
> **Focus:** Name every component of a data processing system accurately before designing a pipeline.

## Learning Objectives

After this lesson, you can:

1. Define and distinguish **record**, **dataset**, **event**, **processing stage**, and **processing pipeline**.
2. Describe the relationship among events, records, datasets, and transformations in a pipeline.
3. Read a pipeline diagram, identifying sources, sinks, processing keys, and error branches.
4. Represent a small pipeline using Java Collections and the Stream API.
5. Recognize state, time, load, and error issues when moving from batch to streaming or distributed processing.

## 1. The Big Picture

Suppose a building has multiple sensors sending temperature readings to a system. Facility management wants to know the **average temperature per room** to monitor air conditioning.

When a sensor sends **"S-01 measured 30.0°C at 09:01"**, the system captures **an event** as **a record** containing fields such as event ID, sensor ID, measurement timestamp, and temperature. Multiple records form a **dataset**. The system runs **stages** to normalize IDs, validate values, deduplicate, join room info, and aggregate. These connected stages form a **processing pipeline**.

~~~mermaid
flowchart LR
    A["Temperature measurement event"] --> B["Input record"]
    B --> C["Data source"]
    C --> D["Normalize and validate"]
    D --> E["Deduplicate"]
    E --> F["Join with sensor catalog"]
    F --> G["Group and aggregate"]
    G --> H["Average temperature per room"]
    D -->|Invalid| X["Log / quarantine errors"]
    F -->|ID not found| X
~~~

The diagram depicts a concrete pipeline. To read, implement, or test it, we must understand the exact role of each term.

## 2. Record: a structured unit of data

A **record** is a unit of data describing an entity, state, or piece of information through **fields**. Each field has a name, a data type, and a meaning.

Example temperature measurement record:

~~~json
{
  "eventId": "EV-001",
  "sensorId": "S-01",
  "eventTime": "2026-11-01T09:01:00Z",
  "temperatureC": 30.0
}
~~~

| Field | Data type | Meaning |
| --- | --- | --- |
| `eventId` | String | Unique identifier of a measurement event |
| `sensorId` | String | ID of the sensor producing the measurement |
| `eventTime` | Timestamp | When the measurement actually occurred |
| `temperatureC` | Number | Temperature in degrees Celsius |

A **schema** describes a record's fields, types, and constraints. In this example, the system may require `eventId` to be non-empty, `eventTime` to be valid, and temperature to fall within a range appropriate for the sensor type.

A record can be a row in a SQL table, a JSON object, a parsed CSV line, or a Java object. **A record is not necessarily an event:** a catalog row *"S-01 belongs to PHONG_A"* describes reference information, rather than asserting that an event just happened.

### Distinguishing Keys

- `eventId` identifies **a measurement event**; two records with the same `eventId` may be a retransmission of the same event.
- `sensorId` identifies **a sensor**; one sensor can generate millions of events.
- `roomId` (added after the join step) is the **grouping key** when computing average temperature per room.

Three keys serve three different purposes. If you mistake `sensorId` for the deduplication key, the pipeline will drop almost all measurements from each sensor.

## 3. Dataset: a collection of data within a scope

A **dataset** is a collection of related data units organized for storage, exchange, or processing. A dataset can take the form of a table, a file, in-memory data, or a query result. Its scope and observation point in time must be clearly defined.

For example, we take five sensor records as the **input dataset** for one processing run:

| `eventId` | `sensorId` | `eventTime` (UTC) | `temperatureC` | Notes |
| --- | --- | --- | ---: | --- |
| EV-001 | ` S-01 ` | 09:01 | 30.0 | ID has whitespace needing normalization |
| EV-002 | S-02 | 09:02 | 24.0 | Valid |
| EV-003 | S-01 | 09:03 | 32.0 | Valid |
| EV-004 | S-99 | 09:04 | 29.0 | Missing from sensor catalog |
| EV-002 | S-02 | 09:02 | 24.0 | Resent record for EV-002 |

After each stage, an **intermediate dataset** may be produced: the normalized record set, the valid record set, or the record set enriched with room IDs.

| Dataset property | Questions to answer |
| --- | --- |
| **Schema** | Which fields exist, what are their types, which fields can be missing? |
| **Scope** | Which date, room, or version does the data belong to? |
| **Keys** | Which fields identify records, join sources, or group data? |
| **Quality** | Are there duplicates, nulls, malformed values, or missing references? |
| **Lineage** | Where did the data come from, when was it received and updated? |
| **Units** | Is temperature in °C or °F, is money in VND or USD? |

In Java, `List<Reading>` can represent a finite dataset; `Map<String, String>` can represent a lookup dataset. A dataset is not necessarily a physical file or a single SQL table.

**Dataset and event stream are not synonymous.** A dataset is usually viewed as a collection within a scope or point in time; a streaming source can continue emitting records **with no predetermined endpoint**. You can still form finite datasets from time intervals or windows of that event stream.

## 4. Event: information about something that happened

An **event** represents something that happened, usually associated with a timestamp and an originating entity. For example:

- Sensor S-01 measured temperature 30°C at 09:01.
- Order O-100 was created at 10:15.
- A user clicked the pay button at 10:16.
- An order cancellation request was received at 10:17.

Events are typically **represented as event records**. However:

> An **event** refers to what happened; a **record** is how the system represents and stores information about it.

One event can be transmitted over the network multiple times and result in multiple input records. Conversely, an aggregated record *"average temperature PHONG_A = 31°C"* is a computed result, not necessarily a measurement event from a sensor.

### Three Common Types of Timestamps

| Term | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred | Sensor measured at 09:01 |
| **Ingestion time** | When the system received the event | Server received at 09:01:03 |
| **Processing time** | When the program processes the event | Pipeline processed at 09:01:05 |

They **do not necessarily coincide**. When a network connection drops, a measurement taken at 09:01 might only be received at 09:08. If reports are computed by measurement time, the pipeline must have rules for **late-arriving events**.

### Distinguishing Events, Commands, and State

- A **command** expresses a request for action: *"Turn on the AC in room A."*
- An **event** records what happened: *"The AC in room A turned on."*
- **State** describes or stores the current situation: *"The AC in room A is currently on."*

A command can fail and produce no success event. State can be updated from multiple events; the three concepts are related but not interchangeable.

## 5. Processing Stage: a step with a distinct responsibility

A **processing stage** is a step that receives input data, performs a defined task, and passes data or results to the next stage. A stage can have multiple inputs and multiple outputs.

| Stage | Input | Task | Output |
| --- | --- | --- | --- |
| **Normalize** | Raw records | Trim whitespace, standardize sensor IDs | Uniform records |
| **Validate / Filter** | Normalized records | Check keys, values, and conditions | Valid records; error records |
| **Deduplicate** | Valid records | Count each `eventId` only once | Unique events |
| **Join** | Events + sensor catalog | Add `roomId` via `sensorId` | Records enriched with room |
| **Group** | Records with `roomId` | Collect measurements for the same room | Groups by room |
| **Aggregate** | Groups | Count and compute average | Metrics per room |
| **Write output** | Metrics per room | Store or emit results | Metrics table / dashboard |

A `map` or `filter` operation in Java can implement part of a stage's work. However, **a stage at the design level does not have to map 1-to-1 to a line of code, a function, or a server**. A stage can combine multiple operations, run in parallel, or split into multiple branches.

### Stateless and Stateful

- **Stateless:** processes each record based solely on its own data and fixed rules, e.g., trimming whitespace in `sensorId`.
- **Stateful:** must remember information from previous records or external data, e.g., deduplicating by `eventId`, counting measurements per room, or computing averages over a time window.

Joining against a fixed catalog `Map` can be implemented as a per-record lookup. When the catalog changes over time, you must specify which catalog version is used so results are verifiable and reproducible.

## 6. Processing Pipeline: the path from source to result

A **processing pipeline** is a set of stages connected along a data path, from **source** to **sink**, to fulfill a specific processing goal.

A pipeline must answer these questions:

1. **What are the input sources?** Files, database tables, APIs, message queues, or event streams?
2. **What does each stage do?** Normalize, filter, transform, join, group, aggregate?
3. **Where does the data go?** Valid records, error records, missing-reference cases?
4. **Where are results written?** Metrics tables, files, API services, or alerting systems?
5. **How is it verified?** Schema, counts, duplicates, formulas, latency?

A pipeline is often drawn as a linear sequence of steps, but it can also **branch, merge, or have multiple sources**. A join is an example of a stage requiring two sources:

~~~mermaid
flowchart TD
    A["Sensor event source"] --> B["Normalize"]
    B --> C{"Valid data?"}
    C -->|No| X["Error records / quarantine"]
    C -->|Yes| D["Deduplicate by eventId"]
    E["Sensor catalog dataset"] --> F["Join by sensorId"]
    D --> F
    F --> G["Group by roomId"]
    G --> H["Compute count and average"]
    H --> I["Sink: room metrics table"]
~~~

**Pipeline** is the overall organization of stages; **stage** is a step with a distinct responsibility. **Data flow** describes the path data travels between them. **Event stream** is an event source that may arrive continuously. These terms are related but not identical.

## 7. Java 17: Connecting All Five Terms in One Example

The following code simulates a **finite batch** of five sensor event records. The filter stage accepts only temperatures between -40°C and 100°C (the lesson's assumption) and sensor IDs present in the catalog. Events with repeated `eventId` are counted only once; then room IDs are joined and averages computed.

**Sensor catalog:**

| `sensorId` | `roomId` |
| --- | --- |
| S-01 | PHONG_A |
| S-02 | PHONG_B |

Save the code as **ProcessingTermsDemo.java**:

~~~java
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ProcessingTermsDemo {
    // Record: structure of a temperature measurement event record.
    record Reading(String eventId, String sensorId,
                   Instant eventTime, double temperatureC) {}

    public static void main(String[] args) {
        // Lookup dataset: sensorId -> roomId.
        Map<String, String> roomBySensor = Map.of(
            "S-01", "PHONG_A",
            "S-02", "PHONG_B"
        );

        // Input dataset: 5 records, including one missing reference
        // and one retransmission of event EV-002.
        List<Reading> input = List.of(
            new Reading("EV-001", " S-01 ",
                Instant.parse("2026-11-01T09:01:00Z"), 30.0),
            new Reading("EV-002", "S-02",
                Instant.parse("2026-11-01T09:02:00Z"), 24.0),
            new Reading("EV-003", "S-01",
                Instant.parse("2026-11-01T09:03:00Z"), 32.0),
            new Reading("EV-004", "S-99",
                Instant.parse("2026-11-01T09:04:00Z"), 29.0),
            new Reading("EV-002", "S-02",
                Instant.parse("2026-11-01T09:02:00Z"), 24.0)
        );

        // Stage 1, 2: normalize and filter records.
        List<Reading> valid = input.stream()
            .map(e -> new Reading(
                e.eventId().trim().toUpperCase(Locale.ROOT),
                e.sensorId().trim().toUpperCase(Locale.ROOT),
                e.eventTime(),
                e.temperatureC()
            ))
            .filter(e -> !e.eventId().isBlank()
                && e.eventTime() != null
                && Double.isFinite(e.temperatureC())
                && e.temperatureC() >= -40.0
                && e.temperatureC() <= 100.0
                && roomBySensor.containsKey(e.sensorId()))
            .toList();

        // Stage 3: deduplicate by eventId.
        Map<String, Reading> unique = valid.stream()
            .collect(Collectors.toMap(
                Reading::eventId,
                Function.identity(),
                (first, repeated) -> first,
                LinkedHashMap::new
            ));

        // Stage 4-6: join roomId, group, and aggregate (average).
        Map<String, Double> avgByRoom = unique.values().stream()
            .collect(Collectors.groupingBy(
                e -> roomBySensor.get(e.sensorId()),
                TreeMap::new,
                Collectors.averagingDouble(Reading::temperatureC)
            ));

        // Illustrative sink: print results.
        avgByRoom.forEach((room, avg) ->
            System.out.printf(Locale.ROOT, "%s: %.1f C%n", room, avg)
        );
        System.out.println("Unique valid events: " + unique.size());
    }
}
~~~

Run the example:

~~~bash
javac ProcessingTermsDemo.java
java ProcessingTermsDemo
~~~

Expected output:

~~~text
PHONG_A: 31.0 C
PHONG_B: 24.0 C
Unique valid events: 3
~~~

**Mapping terms to source code:**

| Term | Representation in the program |
| --- | --- |
| **Record** | Each `Reading` object with four fields |
| **Dataset** | `input`, `valid`, `unique.values()`, and `roomBySensor` |
| **Event** | Each actual sensor measurement; EV-002 is resent but remains the same event |
| **Stage** | Normalization/filtering; deduplication; join/grouping/aggregation |
| **Pipeline** | Data path from `input` through the stages to the printed output |

Here, `input.stream()` is the **Java Stream API** used to iterate over and transform a `List`'s data in a single pass. It **does not automatically make the program a continuous streaming system**, nor does it provide durable state storage, checkpointing, distributed execution, or backpressure.

**Limitations of the example:** Input strings are assumed non-null; real systems must check for null before calling `trim()`. Two records sharing an `eventId` with different payloads must be detected and resolved by rule. Rejected records should be persisted with reasons rather than silently dropped. Keeping `unique` in memory only deduplicates within a single run and does not prevent recounting data after a program restart.

## 8. When Processing in Batch, Streaming, and Distributed Mode

The foundational terms stay the same; the differences lie in how sources, stages, and state are implemented:

| Aspect | Batch on finite sets | Continuous streaming | Distributed processing |
| --- | --- | --- | --- |
| **Records / events** | Read many records in one batch | Receive event records over time | Records distributed across multiple processes or machines |
| **Dataset** | Data collection for a period/run | Can be a window or continuously updated state | Dataset may be partitioned |
| **Stage** | Runs when the batch is triggered | Typically long-running or micro-batch | Can be multiple parallel tasks |
| **Pipeline** | Scheduled or on-demand | Continuously receives new events | Stages exchange data over the network |
| **Key issues** | Reruns, reconciliation, late data | State, late events, backpressure, retries | Key partitioning, synchronization, node failures, and recovery |

**Batch** and **streaming** describe how data is processed over time; **distributed** describes how compute resources are organized. A system can be both batch and distributed, or both streaming and distributed.

In the sensor example, if average temperature is needed **every 5 minutes**, the pipeline must define windows by **event time** or **processing time**. A measurement at 09:03 received at 09:08 can change the 09:00–09:05 window result. **Watermark**, late-data, and window finalization/update policies must be specified.

When distributed, deduplication by `eventId` and aggregation by `roomId` must ensure records related to the same key are processed consistently. If incoming data rate exceeds downstream processing capacity, the system needs **backpressure**. When **retrying** after an error, the same event may be redelivered; the design must prevent duplicate counting and provide state recovery mechanisms.

## 9. Common Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Every record is an event." | A record is a representation format; reference or summary records are not necessarily events. |
| "Two input records are always two different events." | One event can be resent and appear as multiple records. |
| "`sensorId` is the unique key of an event." | `sensorId` identifies the sensor, `eventId` identifies the measurement; one sensor generates many events. |
| "A dataset is always a CSV file." | A dataset can be represented as a file, table, in-memory collection, or query result. |
| "One stage must correspond to one line of code." | A stage is defined by processing responsibility, not lines of code or number of machines. |
| "A pipeline is always a straight line." | A pipeline can have multiple sources, branches, merges, and error paths. |
| "Java Stream API is synonymous with a stream processing system." | Java Stream API provides transformation operators on a data source; continuous event processing also involves state, time, and fault tolerance. |
| "Running successfully means computing accurately." | You must verify counts, validity, duplicates, joins, aggregation formulas, and result freshness. |

## 10. Self-Check

### Questions

1. Is `{"sensorId":"S-01","roomId":"PHONG_A"}` a record or an event? Why?
2. Why does the input table have **5 records** while only **3 valid, unique events** are used to compute the average?
3. Should you use `eventId`, `sensorId`, or `roomId` for: (a) event deduplication, (b) catalog join, (c) room aggregation?
4. If you add a stage to **convert Celsius to Fahrenheit**, is this stage usually stateless or stateful? Give the formula.
5. An event occurs at 09:04 but reaches the system at 09:07. What must be specified before computing the average for the 09:00–09:05 window?
6. Can `List.stream()` be considered a distributed streaming system? Explain.

### Suggested Answers

1. It is **a reference record** about a sensor and a room; it does not itself record a new occurrence.
2. `EV-004` has no matching sensor in the catalog; `EV-002` appears twice. After excluding one invalid record and one duplicate, `EV-001`, `EV-002`, and `EV-003` remain.
3. (a) `eventId`; (b) `sensorId`; (c) `roomId`.
4. Typically **stateless** because each value is processed independently: **°F = °C × 9/5 + 32**.
5. Choose event time or processing time, and define policies for accepting late data and updating/finalizing windows.
6. **No.** `List.stream()` is a set of processing operations on a Java source; distributed streaming also requires continuous sources, coordination, and state, time, load, and failure management.

## Key Takeaways

- **Record:** a data unit consisting of fields.
- **Dataset:** a collection of data units organized for storage or processing.
- **Event:** something that happened, typically represented by an event record.
- **Stage:** a processing step with clear responsibility and defined inputs/outputs.
- **Pipeline:** connected stages from source to result, potentially including multiple sources and error branches.

In the **DATA_PROCESSING** module, these five concepts form the shared foundation for designing pipelines to **normalize, filter, transform, group, join, and aggregate** using **Java Collections and the Stream API**, and then scaling to **batch, streaming, distributed processing, state management, time windows, backpressure, error handling, and result verification**.
