# Balancing Simplicity, Testability, Performance, and Scalability

A good architectural design is not the one with the most layers, interfaces, or services. It is a design that meets current needs, preserves reasonable paths for likely changes, and does not introduce complexity costs that outweigh the benefits gained. In a layered architecture, separating responsibilities makes code easier to understand and test, yet adding too many intermediate layers can make processing flows hard to trace. Premature performance optimization can make code hard to maintain; splitting into many services for scalability can increase latency and operational burden.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at learning how to organize software using a layered architecture. In the **Design Pitfalls and Review** chapter, we examine how to balance four goals: simplicity, testability, performance, and scalability; while learning to make decisions based on requirements and measurements rather than applying one architectural formula to every project.

## Four Goals That Can Support or Conflict with Each Other

| Goal | What the Design Aims For | Cost or Risk When Pursued Excessively |
|---|---|---|
| Simplicity | Fewer concepts to grasp, clear processing flow, easy to change | Can lump too many responsibilities into one place if simplicity is mistaken for fewest files |
| Testability | Rules can be verified independently, dependencies are controlled | Too many interfaces and mocks can pull tests away from real behavior |
| Performance | Latency, throughput, and resource usage meet targets | Caching, batching, concurrency, or premature tuning can increase state and complexity |
| Scalability | Can handle higher load, add features, or grow development teams | Premature distribution increases network hops, operational overhead, and data synchronization |

These goals are not always in opposition. Separating a business rule from a controller can both make the code easier to understand and make unit tests faster. However, creating an interface for every class just to enable mocking can lengthen call chains without increasing real adaptability. Benefits and costs must be weighed in context.

## Simplicity Means Reducing Unnecessary Complexity

Simplicity does not mean stuffing everything into one controller or one giant service. A class with too many reasons to change is also hard to understand and modify. Simplicity means each component has a clear responsibility, dependencies are easy to recognize, and readers can follow a use case without opening excessive classes that add no meaning.

For example, a small order management application can start with the structure:

```text
orders
├── OrderController
├── OrderService
├── Order
└── OrderRepository
```

`OrderController` receives requests, `OrderService` orchestrates use cases, `Order` protects valid state, and `OrderRepository` accesses data. This structure can suffice for a CRUD application with simple rules.

If pricing rules grow more complex, get reused across multiple flows, and need independent testing, `PricingPolicy` can be added. Until that need exists, there is no reason to pre-create `PricingPolicyFactory`, `PricingPolicyResolver`, `PricingPolicyProvider`, and multiple wrapper classes around a small calculation. Every abstraction should solve a real problem: hiding volatile details, establishing a meaningful boundary, or enabling testing of an important rule.

### Signs of Over-Engineering

- A use case passes through multiple interfaces and forwarding classes where each class merely calls a method of the same name on the next.
- Many abstractions have only one stable implementation with no substitution need or meaningful testing seam.
- Configuration, factories, and dependency injection take more effort than the business logic itself.
- The team must understand complex frameworks or patterns just to change a minor behavior.
- Packages are created before there is an actual group of responsibilities or concepts needing separation.

This is not a rule banning interfaces or factories. An interface may be necessary to invert dependencies, isolate database adapters, or define contracts between modules. The review question should be "what does this abstraction protect?" rather than "does the project have enough interfaces?".

## Testability Comes from the Right Boundaries

A testable design allows verifying business rules without standing up the entire system. Plain Java domain objects or policies can typically be verified with unit tests. Application services can be tested for orchestration using fake repositories. Repositories and adapters require integration tests to verify queries, mappings, and behavior against real systems.

For instance, order cancellation rules can live in the domain model:

```java
public class Order {
    private OrderStatus status;

    public void cancel() {
        if (status != OrderStatus.PENDING
                && status != OrderStatus.CONFIRMED) {
            throw new OrderCannotBeCancelledException(status);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

Unit tests can verify states directly:

```java
@Test
void cancelsPendingOrder() {
    Order order = Order.withStatus(OrderStatus.PENDING);

    order.cancel();

    assertEquals(OrderStatus.CANCELLED, order.status());
}

@Test
void rejectsCancellationAfterShipment() {
    Order order = Order.withStatus(OrderStatus.SHIPPED);

    assertThrows(OrderCannotBeCancelledException.class, order::cancel);
}
```

Because the rule sits in the domain, tests do not need to start Spring, open an HTTP server, or connect to a database. However, unit tests do not prove that the repository saves the state properly or that the endpoint maps errors to the right HTTP status codes. Those behaviors need integration or API-level tests.

### Do Not Turn Every Dependency into a Mock

Mocks are useful when isolating an application service from an external port or verifying an important interaction. However, if you mock every repository, mapper, factory, clock, policy, and intermediate class, tests may merely verify how the current implementation calls itself. A harmless refactoring can break tests even when user-facing behavior stays unchanged.

Choose test types based on the question to answer:

| Test Type | Use to Verify | Insufficient to Prove |
|---|---|---|
| Unit test | Rules and boundary cases of an object/policy | SQL, Spring configuration, or network integration works |
| Application service test | Orchestration sequence and reaction to dependency results | Database executes queries as expected |
| Repository integration test | Queries, mappings, transactions, and constraints | Entire API or user interface |
| API/integration test | Flows across multiple components and external contracts | Every rule combination that can be tested quickly at unit level |
| Architecture test | Dependency rules between packages/modules | Correct business behavior for specific input data |

A balanced test suite usually has many small, fast tests for rules, a set of integration tests for key technical boundaries, and just enough end-to-end tests for core user flows. Do not force every project into a fixed test ratio.

## Performance: Measure Before Optimizing

A layered application running in the same JVM typically incurs negligible cost for method calls between classes. Major performance issues usually come from I/O, database queries, network service calls, data serialization, lock contention, memory allocation, or repeated processing. Consequently, deleting an application service merely to save one method call rarely fixes the actual bottleneck.

Measure metrics relevant to user experience and load:

- Latency p50, p95, and p99 for key APIs or use cases.
- Throughput, concurrent requests, and error rates.
- CPU, heap, garbage collection, and allocation rate.
- Connection pool, connection wait time, query duration, and queries per request.
- Queue depth, wait time, and background job processing time.

For example, if an order list API takes 1.5 seconds and traces show 1.2 seconds spent in repeated queries loading customers, the bottleneck may be an N+1 query. Optimizing with a fetch strategy, projection, batching, or an appropriate query can yield far greater gains than merging controller and service into a single class.

### Weighing Caching, Batching, and Asynchronous Processing

| Technique | Benefit | Costs and Conditions to Consider |
|---|---|---|
| Caching | Reduces repeated queries and response time | Must handle invalidation, stale data, eviction, and cache stampede |
| Batching | Reduces round-trips and per-operation overhead | Increases request size, memory, and latency waiting to fill a batch |
| Async/background job | Returns response early for deferrable work | Needs job state, retries, idempotency, observability, and error handling |
| Read model/projection | Returns read data in tailored structure, reducing joins or conversions | Must sync with write data and tolerate update lag if any |
| Connection pooling | Reuses connections and lowers setup cost | Oversized pool can overload database; undersized pool causes waiting |

Do not choose caching just because a query "looks slow." Measure read frequency, mutation rate, tolerance for stale data, and invalidation cost first. When consistency requirements are high, caching can introduce subtle business bugs that outweigh performance gains.

## Scalability Has Multiple Dimensions

Scaling is not just adding servers. Distinguish between:

- **Load scalability:** handling more requests or data, typically via scale-up, scale-out, caching, partitioning, or optimizing dependencies.
- **Feature scalability:** adding rules and use cases without tangling or cross-coupling existing parts.
- **Team scalability:** enabling multiple teams to own and modify different areas with low conflict.
- **Operational scalability:** deploying, observing, recovering, and changing configuration without making the system unmanageable.

Feature-based packages, module boundaries, and clear contracts can support feature and team scalability without prematurely splitting into microservices. A modular monolith can still enforce strict module boundaries and deploy as a single application.

### When Should You Split Processes or Services?

Splitting deployment can make sense when a part needs independent scaling, has distinct security or fault-isolation requirements, has its own release lifecycle, or is owned by a team with clear operational responsibility. However, once split, internal calls become network communication: introducing latency, timeouts, retries, service-to-service authentication, serialization, observability, and partial failures.

Before splitting, weigh:

1. Do metrics show that one part is a bottleneck needing separate scaling?
2. Are data boundaries and ownership clear enough to reduce synchronous dependencies?
3. How does the system handle a service being slow, unreachable, or returning indeterminate results?
4. Are the team and infrastructure ready to deploy, monitor, secure, and troubleshoot multiple services?
5. Do the benefits of independence outweigh communication, data synchronization, and operational costs?

There is no mandatory number of deployment tiers or services. A single-process Spring Boot application can handle substantial load and organizational needs for a long time. Splitting services is an option when there is concrete justification, not an automatic next step for every system.

## An Example of Phased Balancing

Suppose a team builds an appointment scheduling system for a small clinic. Early on, a Spring Boot application might contain controllers, application services, domain models, and repositories in the same process. The database is a separate tier. The team keeps rules like time-slot validation and appointment status transitions in the domain; controllers only handle HTTP. Unit tests verify rules, integration tests check repositories, and API tests cover booking flows.

As appointment volume grows, metrics show that the query finding open time slots is a bottleneck. The team adds appropriate indexes, optimizes the query, and load-tests it. If lookup data rarely changes, short-lived caching with an explicit invalidation policy can be tested. There is no need to extract the entire scheduling feature into a new service if database optimization meets the target.

Later, sending appointment reminders can be moved to an asynchronous worker because it has distinct load and retry requirements, and booking requests do not need to wait on email delivery. The team adds an outbox or durable queue, idempotency, and metrics for backlog depth. This is a deployment boundary with concrete justification; core scheduling management can still remain inside the modular monolith.

This example shows how architecture can evolve based on evidence. Each change should address an observed limitation and preserve operability, rather than building every mechanism that might possibly be needed in the future.

## Process for Evaluating a Design Decision

When reviewing an architectural change, follow this sequence:

1. **State verifiable goals.** For example, p95 under 300 ms at 200 requests/second, order cancellation rules independently testable, or the catalog team able to deploy without affecting the orders module.
2. **Identify constraints and priorities.** Security, data correctness, response time, operational cost, and team capability may carry different weights.
3. **Measure current state.** Use profiling, metrics, tracing, tests, and feedback from operations to pinpoint the real problem.
4. **Compare the smallest options meeting the goal.** This could be fixing a query, extracting a policy, adding tests, creating a module boundary, or splitting out a worker.
5. **Assess new costs.** Examine added concepts, failure points, network hops, state to synchronize, testing effort, and operational requirements.
6. **Roll out incrementally and re-measure.** Keep deployment changes rollback-capable, compare before/after, and adjust if expected benefits fail to materialize.

A good decision should document context, goals, chosen option, accepted trade-offs, and signals indicating when to revisit. You do not need lengthy documents for every minor change; a short note suffices if rationale and consequences are clearly understood.

## Architecture Balance Checklist

| Review Question | Positive Sign |
|---|---|
| Is the use case flow easy to follow? | Each class has a clear responsibility and reason to exist |
| Are critical rules independently testable? | Domain/policy tests do not require booting the entire system |
| Do tests verify real behavior at technical boundaries? | Integration tests cover key queries, transactions, and adapters |
| Is performance measured? | Latency, throughput, saturation, and per-dependency traces exist |
| Do optimizations target identified bottlenecks? | Before/after metrics and documented limits exist |
| Is scaling backed by concrete reasons? | Needs for load scaling, ownership, security, or fault isolation are clear |
| Is new complexity accounted for? | Operational, observability, security, and recovery plans exist |

## Choosing the Right-Sized Architecture Over the Largest One

Simplicity, testability, performance, and scalability are goals that must be balanced continuously. Separating responsibilities just enough keeps business rules clear and testable; measurement pinpoints where optimization is needed; clear module boundaries let the system grow without forcing premature distribution. Conversely, too little structure creates a tangled codebase that is hard to change, while too many abstractions or services make the system expensive and hard to operate.

Start from current requirements and scale, maintain meaningful logical boundaries, measure real constraints, and expand only where needed. There is no single layering scheme, test ratio, or service count suitable for every project; design quality lies in understanding trade-offs and being able to explain why a chosen approach meets the system's goals.
