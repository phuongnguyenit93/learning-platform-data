# Non-Interfering Behavioral Functions and Avoiding Shared State

Java Streams allow describing a pipeline using operations such as filter, map, flatMap, sorted, collect, and reduce. This style is declarative: the author states which transformations to apply, while the Stream library organizes traversal, lazy evaluation, and potentially splitting work when running in parallel.

For the library to execute a pipeline safely, functions passed into a Stream must obey two important requirements: **do not interfere with the data source while the pipeline is running** (non-interference) and **do not depend on state that can mutate during evaluation** (statelessness). These two requirements are especially critical for parallel streams, while also making sequential pipelines easier to understand, test, and optimize.

This article explains both properties, how shared state makes results unpredictable, how to use collectors and reductions appropriately, and a checklist for validating pipelines when moving from sequential to parallel execution.

## 1. Two Foundational Principles of Behavioral Parameters

Stream methods accept functions or behavioral objects (behavioral parameters), such as Predicate in filter, Function in map, Comparator in sorted, Consumer in forEach, and accumulators in reduce/collect.

The library requires these functions to behave consistently during evaluation. The Java Stream documentation specifies two requirements:

- **Non-interference:** the function does not modify the stream's data source while the pipeline is executing.
- **Statelessness:** the function's result does not depend on state that may change during pipeline evaluation.

These two principles are related but distinct. A function might not mutate the source collection yet still read a constantly changing global variable, making results depend on execution timing. Conversely, a function might produce deterministic results for its input yet delete elements from the source collection while the stream is traversing it, violating non-interference.

### 1.1. Non-Interference: Do Not Mutate the Source During Processing

A stream source can be a collection, array, generator, or other data source. When a pipeline is traversing a collection, you must not structurally modify that collection from a behavioral function of the same pipeline.

The following example is a design flaw:

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "", "Binh", "Chi", "Dung")
);

names.stream()
    .filter(name -> {
        if (name.isBlank()) {
            names.remove(name);
        }
        return !name.isBlank();
    })
    .toList();
~~~

The filter function simultaneously reads the current element and mutates the collection serving as the source. For ordinary collections, this can trigger ConcurrentModificationException, skip elements, or cause undefined behavior. Do not rely on a single test run happening not to fail.

If the goal is to produce a new list containing only valid names, let the pipeline create a separate result:

~~~java
List<String> validNames = names.stream()
    .filter(name -> !name.isBlank())
    .toList();
~~~

The source remains intact; the result list is created at the end of the pipeline. If you truly need to update the original collection, do so after the stream completes, or use a collection-specific removal API designed for that purpose.

### 1.2. Statelessness: Results Depend Only on Passed Inputs

A stateless function returns the same result for the same input within the relevant context. Its output does not depend on a variable modified across invocations or shared state altered by another thread.

Example:

~~~java
Predicate<Integer> isPositive = number -> number > 0;
~~~

The result depends solely on number.

Conversely, the predicate below depends on external state:

~~~java
Set<Integer> seen = new HashSet<>();

Predicate<Integer> firstTime = number -> seen.add(number);
~~~

Each invocation mutates seen. The result for a number depends on whether that number was processed earlier. In sequential execution, behavior depends on encounter order; in parallel execution, multiple threads can access HashSet simultaneously and cause a race condition.

If the goal is removing duplicate elements, use the built-in operation:

~~~java
List<Integer> uniqueNumbers = numbers.stream()
    .distinct()
    .toList();
~~~

distinct directly expresses deduplication intent according to element equality rules. On streams with encounter order, distinct keeps the first occurrence in that order. If a different identification rule is needed, model the key explicitly and use an appropriate collector.

## 2. Data Source and Element State Are Separate Concerns

Non-interference is not just avoiding remove or add calls on the collection. You must distinguish what constitutes the source, what objects reside inside the source, and whether those objects are shared elsewhere.

For instance, a list's structure might stay unchanged while the Customer objects inside are mutated:

~~~java
customers.stream()
    .map(customer -> {
        customer.setStatus("ACTIVE");
        return customer;
    })
    .toList();
~~~

If those Customer instances are referenced elsewhere, mutating status is an observable side effect. It can cause another component to observe mid-flight data changes, making outcomes depend on processing order and timing. This does not necessarily alter the source collection's structure, yet still introduces shared mutable state and makes the pipeline hard to reason about.

Instead, if the goal is creating a new representation, map to a new value:

~~~java
List<CustomerView> views = customers.stream()
    .map(customer -> new CustomerView(
        customer.id(),
        customer.name(),
        "ACTIVE"
    ))
    .toList();
~~~

This example assumes CustomerView is immutable or treated as an isolated value. If Customer records in the system need updating, perform an intentional write step with proper transaction and synchronization rules.

A shallow copy only isolates the outer collection; element objects may still be shared. For example, List.copyOf(customers) creates a structurally unmodifiable list through that reference, but does not make the inner Customer objects immutable. If a true snapshot is needed for independent processing, deep copying or mapping to immutable value objects may be required.

## 3. Shared State Makes Pipelines Unpredictable

Shared state is data accessible across multiple function invocations or multiple threads. It can be an instance field, static field, mutable collection, counter, self-managed cache, business object, or external resource.

A pipeline becomes risky when intermediate functions read or mutate such state:

~~~java
List<Integer> results = numbers.stream()
    .map(number -> number + offset)
    .toList();
~~~

If offset stays unchanged throughout execution, this example may work reliably. However, if another thread modifies offset mid-evaluation, elements can be computed using different offset values. The result is then no longer a uniform transformation over the input.

You can capture the configuration value before building the pipeline:

~~~java
int offsetForThisRun = configuration.getOffset();

List<Integer> results = numbers.stream()
    .map(number -> number + offsetForThisRun)
    .toList();
~~~

This local variable is not reassigned, so the pipeline uses a consistent value across the run. If configuration is a complex structure, create a snapshot or an immutable configuration object instead of merely holding a reference to a mutable object.

### 3.1. Shared Counters in map or filter

The following snippet is often written to count elements passing through a pipeline:

~~~java
int[] count = {0};

List<Integer> positive = numbers.stream()
    .filter(number -> {
        count[0]++;
        return number > 0;
    })
    .toList();
~~~

Even when the stream runs sequentially, count becomes a side effect of filter. Counting is no longer part of the filter output and is hidden inside a behavioral parameter. Switching to a parallel stream lets multiple threads update count concurrently and lose increments.

Using an atomic counter avoids lost updates:

~~~java
AtomicInteger count = new AtomicInteger();

List<Integer> positive = numbers.parallelStream()
    .filter(number -> {
        count.incrementAndGet();
        return number > 0;
    })
    .toList();
~~~

Nevertheless, AtomicInteger only protects the increment from race conditions; it does not make filter stateless. The side effect remains inside an intermediate step, and update order is not guaranteed in parallel execution. Synchronizing a counter does not make other pipeline stages pure either.

If you need the count of positive elements, express counting as a separate result:

~~~java
long positiveCount = numbers.stream()
    .filter(number -> number > 0)
    .count();
~~~

If both the list and count are needed, compute them with two pipelines over a stable source, or use a custom collector to gather both in one pass. Do not use side effects inside filter just to extract an extra number.

### 3.2. Logging in Intermediate Functions

peek is commonly used to observe elements during debugging:

~~~java
List<String> normalized = names.stream()
    .peek(name -> logger.debug("Input: {}", name))
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .toList();
~~~

peek can be helpful for diagnostics, but must not serve as a business mechanism to guarantee auditing, message dispatch, or state updates. Intermediate operations are evaluated lazily, and some pipelines can be optimized to elide steps that do not affect the result. Short-circuiting terminal operations can also stop before consuming the entire source.

If audit logging is mandatory, place it in an explicit orchestration step after determining the elements to record, or design a dedicated event pipeline with explicit contracts for delivery count, ordering, errors, and retries. Do not rely on peek to guarantee an important side effect occurred.

## 4. Side Effects in Terminal Operations: Usable, With Intention

Not every side effect is forbidden in Streams. Terminal operations such as forEach and forEachOrdered are designed to perform actions on elements. The requirement is understanding ordering, parallelism, invocation count, and error handling.

### 4.1. forEach in Parallel Streams Does Not Guarantee Encounter Order

~~~java
numbers.parallelStream()
    .forEach(number -> process(number));
~~~

Actions can execute across multiple threads and execution order does not necessarily match source order. If process writes to an external system, requests can arrive out of order. If operations depend on one another, results can become wrong.

If each element is processed independently and the operation is safe for concurrent execution, parallel forEach may fit. If encounter order is required, use forEachOrdered:

~~~java
numbers.parallelStream()
    .forEachOrdered(number -> processInOrder(number));
~~~

forEachOrdered ensures actions execute in encounter order when the stream is ordered. This can limit parallelism and does not automatically turn side effects into an atomic transaction. If an action can fail midway, a separate error-handling and recovery policy is required.

### 4.2. Synchronization Does Not Create Purity

A write operation can be guarded with synchronized or a lock to prevent two threads from mutating the same state simultaneously. However, locking solves only part of the concurrency problem:

- Results can still depend on which thread acquires the lock first.
- Side effects still occur and still require testing.
- Contention can negate parallel speedup.
- Retries or mid-flight failures can still leave unwanted state.

Whenever work can be expressed as pure transformations followed by collecting results, it is usually easier to reason about than locking around shared mutable variables.

## 5. Using collect Instead of Managing Shared Collections Manually

A common need is filtering or transforming elements and gathering them into a list, map, or groups. Streams provide Collector to manage accumulation and result combination.

### 5.1. Creating a Result List

Do not create an external ArrayList and append elements from forEach:

~~~java
List<Integer> output = new ArrayList<>();

numbers.parallelStream()
    .forEach(number -> output.add(number * 2));
~~~

ArrayList is not safe when multiple threads append concurrently. Use collect instead:

~~~java
List<Integer> output = numbers.parallelStream()
    .map(number -> number * 2)
    .collect(Collectors.toList());
~~~

Collector provides mechanisms to create containers, accumulate partitions, and combine local containers. The Stream framework coordinates this according to the collector's contract, avoiding arbitrary concurrent updates to a single mutable collection.

From Java 16, Stream.toList() can also be used to collect results:

~~~java
List<Integer> output = numbers.stream()
    .map(number -> number * 2)
    .toList();
~~~

The list returned by Stream.toList() is unmodifiable. If a mutable list is needed, use Collectors.toCollection(ArrayList::new). Do not assume Collectors.toList() always returns a specific list class or is always mutable; the collector contract does not promise those details.

### 5.2. Grouping Data with groupingBy

Example grouping orders by status:

~~~java
Map<OrderStatus, List<Order>> ordersByStatus =
    orders.stream()
        .collect(Collectors.groupingBy(Order::status));
~~~

The collector manages the map and group lists. The author specifies the group key via Order::status, and the collector handles accumulation.

To count orders by status:

~~~java
Map<OrderStatus, Long> countByStatus =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        ));
~~~

There is no need to create a shared mutable map and update it inside forEach. The declarative collector approach keeps grouping intent and aggregation inside the pipeline.

### 5.3. Creating Maps and Handling Duplicate Keys Explicitly

~~~java
Map<Long, Order> orderById = orders.stream()
    .collect(Collectors.toMap(
        Order::id,
        Function.identity()
    ));
~~~

If two orders share an id, the collector throws an error rather than silently picking one record. This is useful behavior when id is expected to be unique.

If business logic permits duplicates and specifies a selection rule, declare a merger:

~~~java
Map<Long, Order> latestOrderById = orders.stream()
    .collect(Collectors.toMap(
        Order::id,
        Function.identity(),
        (first, second) ->
            first.updatedAt().isAfter(second.updatedAt())
                ? first
                : second
    ));
~~~

The example assumes updatedAt is always present and the rule selecting the newer record is defined by business requirements. If two records share the same timestamp, a stable tie-breaker rule is needed; otherwise, the result can depend on how partial results are combined in parallel execution.

The merger function is invoked during both accumulation and combination. In parallel streams, it should be associative so work partitioning does not change the final result. A selection rule based on first or last encounter may require an ordered stream and an appropriate collector; do not assume every merger is automatically parallel-safe.

## 6. reduce and collect Solve Different Kinds of Accumulation

reduce suits combining values into a single result. collect suits accumulating into a mutable container with a supplier, accumulator, and combiner.

### 6.1. reduce with an Associative Combination Operation

Example summing integers:

~~~java
int total = numbers.stream()
    .reduce(0, Integer::sum);
~~~

Integer addition within non-overflow bounds is associative, and 0 is the identity element. Elements can be split into groups, summed separately, and then combined.

In parallel streams, the accumulator must satisfy associativity and the identity must be valid. If the operation is not associative, grouping can alter the result. For example, floating-point numbers have rounding errors, so (a + b) + c can differ at the bit level from a + (b + c). Consequently, parallel floating-point sums may differ slightly from sequential sums despite identical expressions.

### 6.2. Do Not Use reduce to Mutate a Shared Mutable Container

A common incorrect pattern:

~~~java
List<Integer> result = numbers.parallelStream()
    .reduce(
        new ArrayList<>(),
        (list, number) -> {
            list.add(number * 2);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

reduce is designed for combining values under an identity/associativity contract. Passing a single mutable identity and mutating it in the accumulator can cause multiple parallel branches to share the same object, breaking correctness.

Use collect so containers are created per branch via the collector mechanism:

~~~java
List<Integer> result = numbers.parallelStream()
    .map(number -> number * 2)
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Collector defines how to create containers, add elements, and combine containers. This is the right mechanism for mutable reduction.

### 6.3. Custom Collectors Require Consistent Contracts

A Collector has four core parts:

- **Supplier:** creates a new accumulation container.
- **Accumulator:** adds an element to a container.
- **Combiner:** combines two independent containers.
- **Finisher:** converts the intermediate container into the final result, if needed.

Example using the collector API to gather both count and sum:

~~~java
record Summary(long count, long total) {}

Collector<Integer, long[], Summary> summaryCollector =
    Collector.of(
        () -> new long[2],
        (state, value) -> {
            state[0]++;
            state[1] += value;
        },
        (left, right) -> {
            left[0] += right[0];
            left[1] += right[1];
            return left;
        },
        state -> new Summary(state[0], state[1])
    );

Summary summary = numbers.parallelStream()
    .collect(summaryCollector);
~~~

Each container is created from the supplier and can be accumulated independently. The combiner sums partial results. The example illustrates collector structure; in production applications, pick numeric types with sufficient range and check for overflow if totals can grow large.

Do not declare CONCURRENT or UNORDERED characteristics unless the collector actually satisfies the corresponding requirements. Collector characteristics are contracts made to the framework regarding accumulation and ordering, not arbitrary performance flags.

## 7. Parallel Streams and Mutable Data Sources

Parallel streams split work into multiple parts. This is effective when operations are independent, computational cost is substantial, and the source splits cleanly. It also exposes assumptions about shared state and ordering.

### 7.1. The Source Must Remain Stable During Pipeline Execution

With an ordinary ArrayList, do not structurally modify the list while the stream is running. If a pipeline needs to read a snapshot, make a copy beforehand:

~~~java
List<Order> snapshot = List.copyOf(orders);

List<OrderView> views = snapshot.parallelStream()
    .map(OrderView::from)
    .toList();
~~~

List.copyOf creates a list whose structure cannot be mutated through the snapshot reference. However, inner Order objects can still be mutable. If another thread mutates those Order instances while the pipeline reads them, a shallow snapshot is not enough to isolate data; immutable objects, deep snapshots, or proper synchronization are needed.

### 7.2. Concurrent Collections Do Not Equal Consistent Snapshots

Some collections such as ConcurrentHashMap are designed to permit concurrent access. Streams obtained from such sources may be weakly consistent: traversal can reflect some concurrent updates per the collection's contract, without necessarily representing a point-in-time snapshot of the entire state.

If business logic requires a consistent snapshot, create one using the data source's synchronization or transaction mechanism. Using a concurrent collection alone does not guarantee all elements are observed as a single consistent version of data.

### 7.3. Avoiding Side Effects Dependent on Completion Order

In a parallel stream, elements may finish processing in an order different from encounter order. If each element updates the same object, sends dependent requests, or writes sequentially to a file, determine whether ordering is part of the result.

If sequential processing is needed, a sequential stream is usually simpler and more predictable. If ordering is needed when performing terminal actions, forEachOrdered can enforce encounter order at the cost of coordination overhead. If actions are independent and can execute concurrently, ensure each action is parallel-safe and order-independent.

## 8. Designing Non-Interfering, Minimally Stateful Pipelines

A well-structured pipeline typically follows this pattern: read a stable source, transform with pure functions, collect results with a collector, and execute side effects at a clearly defined boundary if required by business logic.

For example, instead of mutating each order to compute tax-inclusive total:

~~~java
orders.parallelStream()
    .forEach(order ->
        order.setTotal(order.subtotal() * taxRate)
    );
~~~

you can produce separate computed results:

~~~java
BigDecimal rateForThisRun = taxRate;

List<OrderTotal> totals = orders.parallelStream()
    .map(order -> new OrderTotal(
        order.id(),
        order.subtotal().multiply(rateForThisRun)
    ))
    .toList();
~~~

Here, rateForThisRun is captured before the pipeline; each map invocation creates a distinct result value. The assumption that Order instances are not concurrently modified while being read must still be upheld. To persist totals back to the database, use a separate write step with appropriate transactions and error policies.

You can use these patterns:

| Need | Recommended Pattern | What to Ensure |
|---|---|---|
| Filter elements | filter with a pure Predicate | Predicate does not mutate source or shared state |
| Transform elements | map creating new values | Do not mutate objects shared outside the pipeline |
| Deduplicate | distinct or keyed map with explicit merger | Equality/key rules and conflict resolution are clear |
| Collect into a list | collect or toList | Pick appropriate result type and mutability |
| Group or count | groupingBy, counting, summing | Collector and merge operation are parallel-safe |
| Compute a single value | reduce with valid identity and combination | Operation is associative; identity is valid |
| Write data or call services | Explicit orchestration step or intentional terminal action | Clarify order, errors, retries, idempotency, and concurrency |

## 9. Testing Non-Interference and Statelessness

A pipeline passing on a small dataset does not prove it is safe in parallel or when data sources change. Verify the relevant properties.

### 9.1. Verifying the Source Is Unchanged

Capture the source structure before execution and compare afterward. If elements are mutable, comparing sizes or reference lists is insufficient; verify fields that might have been modified as well.

### 9.2. Verifying Functions Do Not Depend on Mutable State

Given the same input, invoke functions in independent runs and compare outputs. Look for references to mutable variables, instance fields, caches, system clocks, random numbers, or external services. Such dependencies can prevent pipelines from being stateless or deterministic.

### 9.3. Comparing Sequential and Parallel When Both Are Supported

~~~java
List<Result> sequential = source.stream()
    .map(this::transform)
    .toList();

List<Result> parallel = source.parallelStream()
    .map(this::transform)
    .toList();

assertEquals(sequential, parallel);
~~~

This comparison is meaningful when transform is pure, the source is stable, and encounter order and the result contract are well-defined. If the result is an unordered set, normalize or compare using set semantics instead of assuming list orders must match.

Do not run just once. For concurrent logic, repeat tests with sufficiently large datasets and edge cases, while remembering that testing cannot prove every schedule is safe. Designing without shared mutable state reduces risk from the start.

### 9.4. Checking Custom Collectors and Reductions

For custom collectors or reduce, verify:

- Are sequential and parallel results equivalent under the contract?
- Does the supplier create a new container for each accumulation partition needed?
- Does the combiner merge two independent results accurately?
- Is the operation associative and is the identity valid?
- Are duplicate keys, empty data, and boundary values handled?
- Can side effects execute multiple times or in a different order?

## 10. Common Mistakes

- **Mutating the source collection inside filter or map:** violates non-interference, causing traversal errors or undefined results.
- **Using mutable variables inside lambdas:** makes outcomes depend on call schedules and changing state.
- **Using shared HashSet or ArrayList in parallel streams:** structures are unsafe for concurrent updates.
- **Assuming AtomicInteger makes a pipeline stateless:** increments are thread-safe, yet side effects remain.
- **Using peek for auditing or business logic:** lazy evaluation and short-circuiting can prevent execution on all elements.
- **Using reduce to accumulate into mutable collections:** violates identity and combination expectations, especially in parallel.
- **Assuming forEach preserves order:** parallel forEach does not guarantee encounter order.
- **Assuming shallow snapshots make elements immutable:** elements can still be modified from elsewhere.
- **Attaching CONCURRENT or UNORDERED arbitrarily to Collectors:** wrong characteristics can cause the framework to combine data improperly.
- **Switching to parallel just because data is large:** splitting overhead, synchronization, poorly splittable sources, or side effects can degrade performance.

## 11. Key Principles to Remember

Non-interference protects the data source from modification while the pipeline is running. Statelessness ensures a function's result does not depend on state changing between calls. Avoiding shared mutable state makes both sequential and parallel streams easier to reason about.

Write filter and map as pure transformations over input values, use distinct and collectors for deduplication or accumulation needs, and use reduce for combination operations with valid identity and associativity. When side effects are needed, place them in an intentional step with explicit ordering, error handling, retry, and idempotency semantics. When using parallel streams, check properties of the source, element objects, collectors, and any external state.

**The less a pipeline interferes with its source and depends on shared state, the more freedom the engine has to evaluate, partition work, and combine results while preserving program semantics.**
