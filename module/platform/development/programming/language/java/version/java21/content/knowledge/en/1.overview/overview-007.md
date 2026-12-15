# Choosing Features by Problem Instead of Changing Code Just for New Syntax

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), the goal is to pick the right feature to solve a concrete problem regarding concurrency capacity, clarity of the data model, working with ordered collections, or JVM operational cost. Java 21 is an LTS release, but the availability of a new feature does not mean every project needs to adopt it.

A change is worthwhile when it improves observable outcomes, matches the deployed JDK version, and makes the code easier to maintain. If existing code is already simple, readable, and meets requirements, keeping it unchanged is also a sound engineering decision.

## Start from the Problem to Solve

| System Problem | Java 21 Feature to Consider | When Suitable | When Not Yet Suitable |
|---|---|---|---|
| Many concurrent tasks mainly waiting on I/O, such as HTTP calls or querying other services | Virtual Threads (JEP 444) | Need to handle many waiting tasks while keeping synchronous per-task code easy to understand | Work is primarily CPU-bound, or the bottleneck lies in the database, connection limits, or external services |
| Multiple processing branches based on types in a closed domain model | Pattern Matching for `switch` and Record Patterns (JEP 441, JEP 440) | Want to explicitly express each case and extract record data right inside the handling branch | A polymorphic method call or a simple conditional already expresses the logic more clearly |
| Code frequently retrieves first/last elements or traverses an ordered collection in reverse | Sequenced Collections (JEP 431) | Encounter order is part of the business or API contract | The collection has no meaningful order, or code only needs operations already well supported by the current type |
| Pause latency or garbage collection cost is impacting operational targets | Generational ZGC (JEP 439) | Metrics from GC, JFR, and load testing show a need to evaluate a different GC configuration | No measurements prove GC is the bottleneck, or the new configuration raises resource costs without improving SLOs |

These features address different problem domains. Identify the problem first, then choose the feature and verify its effectiveness.

## Choosing Virtual Threads for I/O-Waiting Tasks

A virtual thread is a lightweight thread managed by the JVM. Java 21 provides stable APIs for creating virtual threads, allowing programs to preserve familiar synchronous code structure while handling large numbers of concurrent tasks that primarily wait on I/O.

For example, an aggregation screen needs to load customer information and an order list from two independent services:

```java
record CustomerView(String customer, List<Order> orders) {}

CustomerView loadView(String customerId)
        throws InterruptedException, ExecutionException {
    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<String> customer = executor.submit(
                () -> loadCustomerFromService(customerId));
        Future<List<Order>> orders = executor.submit(
                () -> loadOrdersFromService(customerId));

        return new CustomerView(customer.get(), orders.get());
    }
}
```

In this example, the two service calls can wait independently. Virtual threads make the one-task-per-thread model practical at higher concurrency without manually managing a large number of platform threads. The data-loading functions represent synchronous I/O; production code must handle errors, timeouts, and task cancellation according to service contracts.

Consider virtual threads when:

- Each request performs multiple I/O operations that can wait independently.
- Existing synchronous code is readable, and rewriting to callbacks or reactive style would add complexity.
- The system needs to increase concurrent task count and downstream resource limits have been verified.

Do not expect virtual threads to make CPU-bound computations run faster. Nor do they automatically increase the capacity of databases or external services. If you need to cap concurrent queries, enforce limits at the protected resource using a connection pool, semaphore, rate limiter, or appropriate back-pressure mechanism. Do not create a pool to reuse virtual threads; typically, create one virtual thread per task.

In Java 21, watch out for *pinning*: a virtual thread can be pinned to its carrier thread when executing a blocking operation inside a `synchronized` block or in native code. This can reduce scalability if the blocking region lasts long. When signs of contention appear, use Java Flight Recorder to inspect `jdk.VirtualThreadPinned` events and address the actual hotspots. There is no need to replace every `synchronized` block merely because virtual threads are used.

## Choosing Pattern Matching and Record Patterns for Explicit Type Models

Pattern matching for `switch` allows branching by type and checking case exhaustiveness. Record patterns allow deconstructing record components directly inside the matching branch. These two features are useful when a domain model has a fixed set of types, such as a sealed interface with records implementing it.

```java
sealed interface Payment permits CardPayment, CashPayment {}

record CardPayment(String lastFour, long amountInCents)
        implements Payment {}

record CashPayment(long amountInCents) implements Payment {}

static String describe(Payment payment) {
    return switch (payment) {
        case null -> "No payment method";
        case CardPayment(var lastFour, var amount) ->
                "Card ending in " + lastFour + ", amount " + amount;
        case CashPayment(var amount) -> "Cash, amount " + amount;
    };
}
```

Because `Payment` is sealed and lists its permitted implementations, the compiler can verify that all cases are handled. When a new payment type is added to the `permits` list, switch expressions that are no longer exhaustive will require updating. The `case null` branch makes null handling explicit; if the application's contract forbids `null`, you can validate and reject that value at the input boundary.

Choose this approach when branching by type is a natural part of the domain logic and seeing all cases in a single expression helps readers understand the flow. If each type already encapsulates appropriate behavior, polymorphism via methods may be cleaner. For open hierarchies or types coming from external modules, consider default branches and how extensibility and exhaustiveness are maintained.

## Choosing Sequenced Collections When Order Is Part of the Contract

Java 21 adds the `SequencedCollection`, `SequencedSet`, and `SequencedMap` interfaces. They provide a uniform way to work with collections that have a defined encounter order, including retrieving first/last elements and viewing the collection in reverse order.

```java
List<String> events = new ArrayList<>(List.of("created", "paid", "shipped"));

String firstEvent = events.getFirst();
String latestEvent = events.getLast();
List<String> newestFirst = events.reversed();

events.addFirst("received");
events.addLast("delivered");
```

`List` in Java 21 inherits the capabilities of `SequencedCollection`, so there is no need to switch to a new collection type just to call these methods. `reversed()` returns a reverse-ordered view of the backing collection, not an independent copy. Therefore, changes to the original collection are visible through the view and vice versa when the operation is supported. Methods that retrieve the first or last element throw `NoSuchElementException` if the collection is empty; check for emptiness when input data is not guaranteed to be non-empty.

For ordered maps, `SequencedMap` provides operations such as `firstEntry()`, `lastEntry()`, `putFirst()`, and `putLast()`. For example, `LinkedHashMap` can be used as a `SequencedMap` when key iteration order is part of the requirement. Use these APIs when order matters to callers or business logic; do not convert a `HashMap` into an ordered structure if order is not an actual requirement.

## Changing GC Configuration Only When Metrics Indicate a Need

Generational ZGC is a runtime option added in Java 21. This mode divides the heap into generations to take advantage of the short lifetime of many objects in certain applications. With JDK 21, it can be evaluated using:

```shell
java -XX:+UseZGC -XX:+ZGenerational -jar application.jar
```

This is a JVM operational decision, not a reason to rewrite business code. Before switching GCs, collect data from GC logs, Java Flight Recorder, and load tests to establish current pause times, throughput, CPU usage, and memory footprint. After switching, rerun the same scenarios and compare against latency, throughput, and resource-cost goals. There is no single garbage collector that is best for every application.

## Distinguishing Stable APIs from Preview and Incubator Features

Java 21 includes several features in preview or incubator status, such as String Templates, Structured Concurrency, Scoped Values, Unnamed Patterns and Variables, the Foreign Function & Memory API, and the Vector API. Do not treat these features as default stable APIs for production applications running Java 21.

Preview features must be explicitly enabled with `--enable-preview` at compile time and runtime, and they may change or be removed in another JDK release. Incubator APIs also have experimental status and specific usage rules. If you need to evaluate them, create a bounded experiment, verify their status on the exact target JDK, and assess upgrade costs before bringing them into production. Do not mix preview code into a shared foundation when deployment modules cannot guarantee the same JDK version.

## Decision-Making Process Before Adoption

1. **Describe the problem with data or concrete examples.** For example, concurrent I/O calls are increasing, switch expressions are hard to verify for exhaustiveness, or element ordering currently requires manual boilerplate.
2. **Pick the feature that matches the problem.** Identify the expected benefit and the code that will change. Do not bundle multiple unrelated changes together just to use several new features at once.
3. **Check the deployment environment.** Confirm that the JDK toolchain, runtime, frameworks, libraries, container images, and CI pipeline support Java 21. You can set the compilation target with `--release 21` to enforce target APIs and language rules; this option does not automatically enable preview features.
4. **Test on a small scope.** Use functional tests, load tests, or appropriate benchmarks. For concurrency changes, test timeouts, errors, cancellation, and resource limits; for GC changes, use identical data and load for comparison.
5. **Assess maintainability.** Can others understand why the feature was chosen and how to operate it? If new syntax makes code harder to read without delivering measurable benefits, keep the simpler implementation.
6. **Monitor after deployment.** Compare results against the initial goal using logs, metrics, traces, or JFR. If benefits do not materialize or operational risk increases, adjust or roll back the change.

## Selection Checklist

- The problem to solve is clearly described and verifiable.
- The selected feature is in a stable state on the target JDK.
- The application, libraries, and deployment environment are compatible.
- Appropriate tests exist to compare before and after the change.
- The development team understands the impact on errors, performance, and operations.

Choose a Java 21 feature when it solves the right problem and improves system quality in a verifiable way. New syntax is only a means; correctness, compatibility, and maintainability remain the deciding criteria.
