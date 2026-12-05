# Mapping, Converter, and Callback Overhead

## 1. A Fast Query Can Still Produce a Slow API

A datastore returning results quickly does not mean the application has finished reading data. After receiving raw data, the driver and mapping layer still have to decode it, instantiate objects, assign properties, convert types, and run configured callbacks. When returning many records or many fields, these small steps can add up to significant CPU and memory usage.

On the write path, an entity can also pass through callbacks, auditing, conversion, and storage representation building before the driver sends a request. If a converter or callback invokes another repository or external service, the write path incurs extra I/O that the number of `save()` calls fails to show.

In Spring Data Commons, three responsibilities should be understood:

- **Mapping** connects the object model to the structure used by the storage module, including metadata, object instantiation, and property access.
- **Converters** transform a value or object from a source type to a target type according to conversion configuration.
- **Callbacks** participate in a module-supported stage of the read/write lifecycle, potentially inspecting or modifying the object.

Shared mechanisms do not make the execution paths of JPA, MongoDB, JDBC, and R2DBC identical. During performance analysis, identify the actual module, API, and operation path.

## 2. Locate Where Mapping and Callbacks Sit

### 2.1. Generalized Read Path

```text
Datastore executes
    -> driver receives and decodes data
    -> module converts stored data into values/objects
    -> instantiates entity, DTO, or projection via the corresponding mechanism
    -> post-conversion callback if supported on the read path
    -> application continues processing
    -> serializes response if applicable
```

A callback or event on raw data may appear at a different stage depending on the module. This diagram is not a universal ordering contract for all repositories.

Mapping also does not always mean creating a new object for every read. For instance, a JPA provider may interact with the persistence context and already-managed entities. Other modules have their own converters and materialization strategies.

### 2.2. Generalized Write Path

```text
Domain object
    -> pre-conversion callback if supported
    -> conversion to storage structure
    -> pre-write callback if supported
    -> driver performs write
    -> post-write callback if supported
    -> transaction completes at its managing boundary
```

In MongoDB, you may encounter interfaces such as `BeforeConvertCallback`, `BeforeSaveCallback`, or `AfterSaveCallback` per the module's API. With JPA, entity lifecycle and auditing listeners go through the JPA/provider mechanisms; do not attach a MongoDB callback directly to a JPA entity and expect the same behavior.

A post-write callback does not prove that the outer transaction has committed. Measuring up to that callback does not necessarily include transaction completion time either.

## 3. What Does Mapping Cost?

### 3.1. Metadata and Property Access

The mapping layer needs to know the domain type, property names, ID type, version, constructor or factory used, and how fields map to stored data. Much metadata can be built and reused rather than re-analyzing the entire class for every record.

You should not assume every field assignment uses plain reflection. Some mechanisms can use optimized generated instantiators or property accessors when the model and environment meet the conditions. Exact behavior depends on the module, version, and class shape.

Even so, cached metadata does not eliminate the cost of instantiating objects, converting values, and assigning properties for actual results.

### 3.2. Object Counts and Nested Structures

A single record can instantiate many Java objects:

- The root entity or DTO.
- Value objects such as customer codes, monetary amounts, or time intervals.
- Collections along with their inner elements.
- Intermediate objects created by converters.
- Wrappers or projection proxies depending on the result form.

If a document contains many nested lists, the number of objects created can far exceed the number of returned documents. Similarly, a relational model with materialized associated data can pull in many objects beyond the root entity.

The cost is not only constructor time. Allocation also creates pressure on the heap and garbage collector. A seemingly minor string transformation repeated across hundreds of thousands of values can create many temporary objects.

### 3.3. Mapping Differs from Serialization

Converting data from the store into an entity and converting an entity into a JSON response are two separate pieces of work. If you measure the entire response while profiling only the repository, you may miss serializer cost or property access happening after the repository returned.

Conversely, a timer ending right after creating a `Stream` or reactive publisher may miss most mapping work. Conversion may occur as each element is consumed.

## 4. Converters: Small Costs Can Multiply Rapidly

### 4.1. Illustrating a Simple Converter Pair

Suppose the application uses a value object:

```java
record CustomerCode(String value) {
}
```

In a module supporting the corresponding custom conversions mechanism, this code can be represented as a string in the store:

```java
@ReadingConverter
class CustomerCodeReadConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        return new CustomerCode(source);
    }
}
```

```java
@WritingConverter
class CustomerCodeWriteConverter
        implements Converter<CustomerCode, String> {

    @Override
    public String convert(CustomerCode source) {
        return source.value();
    }
}
```

The example uses `org.springframework.core.convert.converter.Converter` together with the `org.springframework.data.convert.ReadingConverter` and `WritingConverter` annotations. Converters must be registered through the custom conversions mechanism of the module in use; do not assume merely declaring a class or bean causes every store to use it automatically.

`ReadingConverter` and `WritingConverter` declare conversion direction intent; they do not create performance or transaction guarantees. With JPA, a persistence provider's `AttributeConverter` is a different mechanism; do not assume converter configuration used for document mapping applies automatically to JPA entities.

### 4.2. Count Invocations, Not Just Entities

A converter can be invoked on one field, multiple fields, or collection elements. Some converters receive an entire object rather than individual values. Therefore, the number of times a converter runs does not necessarily equal the entity count.

A useful estimation model is:

```text
Application-side cost
    ≈ baseline materialization
    + sum of (each converter's invocation count × its average cost)
    + actual callback work executed
    + allocation/GC and related overhead
```

This is a way to reason about cost shares, not an exact timing formula. Measurement scopes can overlap; GC and asynchronous execution models also mean simple addition will not reflect every scenario.

For example, 10,000 entities with one converted field and 10,000 entities with 50 nested converted elements are two different workloads. Evaluating solely by returned row count misses this amplification.

### 4.3. Things That Easily Make Converters Expensive

| Work Inside a Converter | Cost or Consequence |
| --- | --- |
| Re-parsing the same string multiple times | CPU and temporary objects |
| Compiling a regex for every value | Repeating work that can be prepared ahead of time |
| Serializing to JSON and re-parsing to change types | Creates multiple intermediate layers and allocations |
| Reading files, making HTTP calls, or calling repositories | Injects I/O into the mapping path |
| Creating heavy formatters or configurations every time | Repeated initialization overhead |
| Full logging for every value | String formatting, I/O, and large log volume |
| Unbounded caching keyed by input value | Growing memory and hard lifecycle management |

Not every transformation needs to be removed. A converter responsible for protecting type semantics can be entirely reasonable. The goal is removing unnecessary repeated work and placing I/O where boundaries are clearer.

## 5. Keep Converters Simple and Safe Under Concurrency

Converters are typically reused across Spring infrastructure. You should not store the current request, current tenant, or entity being processed in a mutable converter field to reuse on subsequent calls.

Appropriate practices include:

- Use deterministic input-to-output conversions when possible.
- Separate preparing immutable configuration from per-value processing.
- Use thread-safe shared components; do not assume every formatter or evaluator is thread-safe.
- Limit multi-step conversion chains through intermediate formats.
- Keep null policies, invalid value handling, units, and time zones explicit.

For example, a compiled `Pattern` can be shared appropriately, whereas a per-invocation `Matcher` should not be shared arbitrarily. Likewise, choosing a thread-safe immutable formatter is easier to manage than reusing a mutable formatter without synchronization.

If considering caching conversion results, evaluate distinct value count, cache size, configuration mutability, and tenant scope. Do not use a global cache for user- or tenant-dependent data whose key omits that context.

### Do Not Trade Data Semantics for Lower CPU

Skipping accurate parsing in favor of raw strings, rounding money early, or implicitly changing time zones can introduce business bugs. Conversion tests must verify representative values and edge cases, not just speed.

Nor should you assume `write(read(value))` must always return the exact original bytes. A system may intentionally canonicalize representations, provided that canonicalization is defined. What must be preserved is data meaning under the chosen contract.

## 6. Callbacks: Amplification Depends on What Runs Inside

### 6.1. Pure-CPU Callbacks Can Still Be Significant

A callback normalizing one short field differs vastly from a callback sorting thousands of elements, computing large hashes, or rebuilding full search metadata on every save.

Example specific to Spring Data MongoDB:

```java
@Component
class CustomerCodeNormalizer implements BeforeConvertCallback<Customer> {

    @Override
    public Customer onBeforeConvert(Customer customer, String collection) {
        String code = customer.getCode();
        if (code != null) {
            customer.setCode(code.strip().toUpperCase(Locale.ROOT));
        }
        return customer;
    }
}
```

The example uses `BeforeConvertCallback` in `org.springframework.data.mongodb.core.mapping.event`, assuming a mutable `Customer` with getter/setter and a business code rule requiring uppercase. This is not a universal normalization rule for all data types.

The callback's cost is paid whenever the corresponding write path triggers it. If the same normalization is also repeated in constructors, services, converters, and serializers, examine whether every layer actually needs to redo it.

For immutable objects, a callback may have to return a replacement object per the API contract. In that case, account for allocations and avoid creating multi-layered copies with no business value.

### 6.2. Callbacks with I/O Can Create N+1

Suppose a pre-save callback invokes a repository to look up user details for each entity. A multi-entity save can turn into:

```text
entity 1 -> user lookup -> write
entity 2 -> user lookup -> write
entity 3 -> user lookup -> write
...
```

The number of extra round trips can grow with entity count, depending on the execution path and actual caching. This cost is not an inherent requirement of the callback abstraction; it comes from an implementation adding work into the lifecycle.

If supplementary data is shared across a unit of work, it can be read or resolved once in the service, then passed via appropriate context into the flow. If distinct data is needed per entity, batched reads and lookups into a bounded structure can be considered, while preserving consistency and access permissions.

Do not inject the target repository itself into a callback and re-save the same entity type uncontrollably. This can cause callback loops, circular dependencies, or extra writes.

### 6.3. Making Callbacks Asynchronous Does Not Preserve Behavior Automatically

If a callback determines data that must be written, offloading that work to an executor and letting the save proceed can cause data to be written before transformations complete. Transaction contexts and resources also do not automatically follow a new thread in an imperative model.

Distinguish mandatory write-path work from notifications that can be processed later. Post-commit or outbox work has its own lifecycle and guarantees; do not replace a synchronous callback with a background task just to shrink the `save()` timer.

## 7. Auditing Also Sits on the Path to Measure

Auditing may obtain timestamps from a configured time source and obtain the principal via `AuditorAware` or the corresponding reactive mechanism. Cost depends on the implementation, not merely the number of annotation fields on the entity.

Common cases:

| How Metadata Is Provided | What to Evaluate |
| --- | --- |
| Reading an actor ID already present in context | Context access cost and scope correctness |
| Loading a user entity on every auditing call | Auxiliary query count, circular dependencies, and extra mapping |
| Fetching time from an external source per entity | I/O latency and failure risk |
| Updating multiple audit fields with custom converters | Conversion count and allocation |

If only the actor's identifier is needed, an already-available stable ID can be simpler than loading the entire user entity in every callback. However, changing audit field types must be designed around mapping and business requirements, not performance alone.

Actor context reused across a request or batch must have a clear scope. Do not cache an auditor globally and share it across multiple users. With reactive flows, obtaining the actor must use an appropriate context mechanism rather than assuming imperative thread-locals always work.

A populated timestamp does not prove the commit succeeded. When comparing before and after optimization, preserve lifecycle timing, creation/modification policies, and auditing outcomes required by the system.

## 8. Reduce Mapping Volume Before Optimizing Individual Assignments

### 8.1. Fetch Only Needed Data When the API Permits

If a screen only needs ID and name, loading an entity with many large fields and then converting to a DTO can create wasted work. Projections or queries selecting appropriate fields can reduce transferred data and values materialized.

Illustrative list contract:

```java
interface CustomerListView {
    Long getId();
    String getName();
}
```

```java
interface CustomerRepository extends Repository<Customer, Long> {
    Slice<CustomerListView> findByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable
    );
}
```

This example is meaningful only on a module supporting the corresponding query/projection and with a properly mapped model. Projections do not automatically guarantee the store reads strictly two fields in every case. Open projections, nested properties, and query creators can limit optimization opportunities.

Converting an entity to a DTO after loading it in full does not necessarily reduce the initial read and mapping cost. It still has value at the API boundary, yet you must inspect actual queries to see what work was eliminated.

### 8.2. Bound Element Counts and Collection Sizes

Pagination, batched reads, or key-based queries can limit the number of objects processed at once. Deterministic ordering and continuation predicates must match the data and module capabilities.

Streaming reduces the need to hold all results in the application when used properly, yet it still pays conversion cost for every element actually read. An expensive converter does not become cheap just because it runs inside a stream.

With JPA, the persistence context can retain read entities. If a design relies on bounded memory, inspect the provider's object-management mechanism too, rather than only avoiding `collect()` in application code.

## 9. Bulk Operations and Lower-Level Access Have Their Own Semantics

A direct bulk update can be faster than reading and saving each entity because it avoids creating the same number of objects and round trips. However, that path may not trigger the same callbacks, auditing, or per-entity version checks.

Before changing the write path, answer:

1. Which fields were previously populated by converters or callbacks?
2. Which callbacks enforce mandatory invariants?
3. How will audit fields and versions be updated?
4. How are partial failures and update counts represented?
5. Will objects already managed in memory become stale?

Nor should you assume bulk APIs skip all mapping completely. Some APIs still use metadata or converters to map fields and values without executing full per-object lifecycles. Examine the exact API in use.

`saveAll()` is not a promise of a single bulk operation or a single callback invocation for the entire set. Implementation depends on the module and entity state. Java method call counts alone are not enough to conclude how many actual conversions or writes occur.

## 10. Measure CPU, Allocation, and Induced I/O Properly

### 10.1. Ask Questions Before Choosing Tools

| Question | Evidence to Collect |
| --- | --- |
| How many objects are created? | Allocation profile and actual element/field counts |
| Which converter consumes CPU? | CPU profile with converter call stacks |
| Do callbacks call the store again? | Traces or query logs correlated to the same unit of work |
| Is there cost outside the repository? | Timers extending past mapping/serialization as needed |
| Did the change truly reduce memory? | Allocation, GC, and heap under an equivalent workload |
| Has the write path completed? | Timing and errors at transaction/commit or matching acknowledgment level |

Low CPU alongside high latency may indicate I/O, pool, or lock waits. Conversely, high CPU and allocation after the store returns data signal a need to inspect mapping and application processing. Do not use server-side query time alone to conclude the entire remainder is converters.

### 10.2. Observe Invocation Counts Without Distorting Measurements

Counters or timers per converter/callback can help identify frequency, though instrumentation also carries overhead. Logging every field on a heavy workload can itself become the bottleneck.

Use profilers, sampling, or appropriate aggregated metrics to reduce noise. If a converter is wrapped for measurement, preserve its exact generic types, read/write direction, and registration; a misconfigured wrapper can prevent the framework from selecting the converter as before.

Do not sum nested timers as independent totals. A callback timer may already include auxiliary queries or other converters it calls.

### 10.3. Separate Microbenchmarks from Integration Measurements

Microbenchmarks, such as with JMH, can help compare two parsing or conversion approaches on the same value set. Account for warm-up, JIT, and consuming results so they are not optimized away.

Integration benchmarks are what show how many times a converter runs during real mapping, which callbacks participate, and whether auxiliary queries occur. An optimization that is faster in a microbenchmark may fail to improve the API if that portion is only a small fraction.

With reactive flows, measure a pipeline subscribed and consumed according to real usage. With streams, measure both iteration and resource closing. Measuring only the creation of an object representing deferred work is insufficient.

## 11. Designing Before-and-After Comparisons

A comparison must hold equivalent:

- Input data, element counts, and nested structure depth.
- Output fields and business results.
- Required callbacks, audit fields, and version checks.
- Transactions, write acknowledgment levels, and connection conditions.
- Caches, warm-up, and concurrency levels.

Report latency, throughput, CPU, allocation, and error rates against targets. If throughput increases solely by dropping validation or auditing, recognize that as a semantics change.

Datasets should include typical values, nulls where valid, long values, and large realistic structures. A converter that is fast on short strings may behave differently on long strings or invalid inputs.

When measuring a callback that accesses the store, separate application processing time from extra I/O if possible. Do not attribute the entire callback duration to callback-dispatch overhead.

## 12. Analyzing a Customer Synchronization Task

### Illustrative Current State

A job reads many customers and writes them to another model. Each customer has many classification codes and metadata. Symptoms include high CPU, heavy GC, and more queries than expected.

Observations to make:

1. Count customers and the total number of classification codes actually converted.
2. Check whether converters re-parse or re-serialize the same data.
3. Check whether callbacks reload actor or configuration data for every entity.
4. Identify which objects remain retained across multiple batches.
5. Measure store, mapping, and write-completion times separately.

### Changes to Consider Based on Evidence

If a converter recompiles the same regex, prepare the immutable configuration once in a thread-safe way. If a callback queries the same actor for every entity, resolve the actor context once within the appropriate task scope. If only certain fields are needed for synchronization, evaluate queries/projections to reduce materialized data.

If data volume is large, read and write in bounded batches. Do not build a final result collection holding all entities if the goal is processing and releasing batch by batch.

Each change must preserve classification code rules, tenant isolation, audit metadata, and error handling. If moving to a bulk API, explicitly populate the fields previously handled by callbacks.

### What Not to Conclude Prematurely

You cannot conclude "reflection is the cause" simply because the task uses a mapping framework. CPU may sit in custom JSON parsing, string normalization, or log serialization. Similarly, extra queries may come from an application callback rather than a converter being forced to access the database.

## 13. Common Optimization Mistakes

| Practice | Issue |
| --- | --- |
| Caching all converter results in a global map | Unbounded memory, wrong scope, or stale data |
| Using a shared mutable formatter to cut allocations | Can cause bugs under concurrent thread access |
| Dropping validation or lowering parsing precision | Speeds up by altering data semantics |
| Running write callbacks on an executor without waiting | Changes ordering, transaction boundaries, and saved results |
| Measuring only the server query | Misses mapping, callbacks, data transfer, and serialization |
| Measuring only stream/publisher creation time | Fails to measure work run during consumption |
| Using bulk APIs while expecting full per-entity callbacks | Fails to redefine the lifecycle of the new write path |
| Calling a repository from a converter to enrich data | Injects hard-to-observe I/O into a potentially high-frequency conversion path |
| Optimizing individual assignments before dropping unused fields | Misses the larger source of unnecessary work |

## 14. Applied Exercise

A repository returns 5,000 customers. Each customer has 20 value objects requiring a converter. The converter performs intermediate JSON parsing and logs every value. A pre-save callback reloads the same tenant configuration for each customer. The task currently times only the server query and concludes that because the database is fast enough, the mapping framework is the sole bottleneck.

Design an analysis and optimization plan:

1. Estimate the sources amplifying converter and callback invocations, and specify what to measure to confirm.
2. Separate CPU, allocation, and auxiliary I/O from the main query time.
3. Propose how to eliminate repeated work while preserving exact data conversion.
4. Identify a safe scope for reusing tenant configuration.
5. Clarify how to verify audit fields, versions, and outcomes when switching to batched reads/writes or a bulk API.

A strong solution must demonstrate which work was eliminated, which work was merely shifted in time, and which guarantees remain preserved.

## 15. Key Takeaways

Mapping, converters, and callbacks carry real cost, yet their impact depends on object counts, conversion frequency, and work placed into the lifecycle. Lookups or side effects inside callbacks can generate more I/O than the dispatch overhead of the callback mechanism itself.

Prioritize observing what data is actually materialized, keep converters simple, clarify context scopes, and reduce repeated work. Every optimization must preserve mapping, auditing, versioning, and transaction boundaries according to the capabilities of the module and datastore in use.
