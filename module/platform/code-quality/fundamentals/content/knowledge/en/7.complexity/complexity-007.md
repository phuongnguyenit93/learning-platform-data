# Too Many Layers of Indirection and the Cost of Tracing Behavior

A method may be only three lines long, yet to understand its output, a developer must open six more files. The controller calls a facade; the facade calls a manager; the manager calls a handler; the handler calls a processor; the processor calls a service; finally the service accesses data or executes rules. Each class on its own looks simple, while **the overall behavior becomes hard to trace**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is reliable, understandable, and modifiable. The topic of **Complexity** is not solely about the number of **if** branches or loops. It also concerns **the cognitive cost of tracing calls, data, and side effects** across many layers of indirection.

The goal of this lesson is to recognize redundant indirection, understand when an intermediate layer brings real value, and know how to reduce maintenance difficulty without accidentally changing behavior.

## 1. What Is Indirection in Software?

**Indirection** occurs when a caller does not interact directly with the component performing the task, instead going through an intermediate object, interface, adapter, handler, or method.

Example path of an order-status query API:

~~~mermaid
flowchart LR
    A["HTTP Controller"] --> B["OrderStatusFacade"]
    B --> C["OrderStatusManager"]
    C --> D["OrderStatusQueryHandler"]
    D --> E["OrderStatusService"]
    E --> F["OrderRepository"]
    F --> G[("Database")]
~~~

An intermediate layer can play a valid role: separating protocols from business logic, managing transactions, isolating external dependencies, or providing a stable contract. Trouble begins when **a layer merely forwards calls**, adding no meaningful responsibility or semantics.

| Concept | Question to ask | Example |
| --- | --- | --- |
| **Layer of indirection** | Which steps does a call pass through before reaching execution? | Controller → Facade → Service. |
| **Useful abstraction** | Does the intermediate step hide volatile details or create a clear contract? | PaymentGateway isolates business logic from payment SDKs. |
| **Redundant indirection** | If we remove this step, do we lose any real rule or responsibility? | Manager merely calls the exact same method on Service. |
| **Cost of tracing behavior** | How many places must be searched to understand data, decisions, errors, and side effects? | Opening multiple interfaces and implementations just to find permission checks. |

**There is no fixed rule that fewer classes is always better.** A multi-layered system with well-separated responsibilities can be easier to understand than one giant class. You must evaluate the value of each boundary.

## 2. Why Do Too Many Intermediate Layers Harm Understandability?

When a maintainer wants to modify behavior, they usually need to answer:

1. **Where is the entry point?** An endpoint, job, message consumer, or method called elsewhere?
2. **Which actual implementation runs?** Does the interface have multiple implementations? How does dependency injection pick one?
3. **Where are decisions made?** At which step are business conditions, authorization, and validation checked?
4. **How does data change?** Where are DTOs mapped, state updated, and values transformed?
5. **When do side effects occur?** At which layer do DB queries, event emissions, payments, or network calls happen?
6. **Where do failure paths go?** Which class catches exceptions, rolls back, retries, or translates error codes?
7. **How is the return value shaped?** Which class converts internal results into the user response?

Every file switch or implementation lookup adds a **navigation step**. Every condition, data type, and relationship to remember increases **cognitive load**.

Common signs:

| Symptom | Impact on understanding and editing code |
| --- | --- |
| Many methods named **handle / process / execute** | Readers struggle to tell which method truly owns the rule. |
| Classes with a single dependency and one forwarding call | Increases files and navigation hops without adding information. |
| Interfaces that express no distinct contract | Forces jumping from declaration to implementation without learning anything new. |
| Identical DTOs converted across multiple layers | Adds mapping work and risks dropping fields. |
| Exceptions wrapped repeatedly without reason | Obscures root cause and real error contracts. |
| Behavior attached via annotations or hidden config | Code looks simple while runtime performs extra work. |

This is primarily a **code comprehension cost**, distinct from runtime cost. An extra Java method call will not necessarily slow an API noticeably, yet it can still make editing a rule time-consuming.

## 3. Example: A Chain of Pass-Through Classes

Suppose a system has the path:

~~~text
OrderStatusController
  -> OrderStatusFacade
    -> OrderStatusManager
      -> OrderStatusQueryHandler
        -> OrderStatusService
          -> OrderRepository
~~~

The intermediate classes look alike. The snippet below illustrates three forwarding layers, assuming a **Status** type declared in the order model:

~~~java
final class OrderStatusFacade {
    private final OrderStatusManager manager;

    OrderStatusFacade(OrderStatusManager manager) {
        this.manager = manager;
    }

    Status getStatus(long orderId, String actorId) {
        return manager.getStatus(orderId, actorId);
    }
}

final class OrderStatusManager {
    private final OrderStatusQueryHandler handler;

    OrderStatusManager(OrderStatusQueryHandler handler) {
        this.handler = handler;
    }

    Status getStatus(long orderId, String actorId) {
        return handler.getStatus(orderId, actorId);
    }
}

final class OrderStatusQueryHandler {
    private final OrderStatusService service;

    OrderStatusQueryHandler(OrderStatusService service) {
        this.service = service;
    }

    Status getStatus(long orderId, String actorId) {
        return service.getStatus(orderId, actorId);
    }
}
~~~

All three classes preserve identical parameters and return values. They apply no access rules, perform no data conversion, coordinate no multiple steps, and introduce no visible contract in the example. A reader wanting to know **who may view an order's status** must trace all the way down to OrderStatusService.

When the API needs a new **tenantId** parameter, it may have to pass through a whole chain of signatures that do nothing with it. This structure increases **mechanical scope of change**, even when behavior changes in only one spot.

Still, never delete a class solely because its method body is one line: check **callers, annotations, proxies, transactions, interceptors, public contracts, and framework configuration**. Value or side effects may live outside the method body.

## 4. Cleaner Structure and Remaining Boundaries

For the order-status read use case, a clearer path might be:

~~~mermaid
flowchart LR
    A["HTTP Controller"] --> B["OrderStatusService"]
    B --> C["OrderRepository"]
    C --> D[("Database")]
~~~

The Controller handles HTTP translation. The Service executes business rules and authorization. The Repository isolates data-access details.

Java 17 example showing where behavior belongs:

~~~java
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;

public final class OrderStatusService {
    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    public record Order(long id, String ownerId, Status status) {}

    public interface OrderRepository {
        Optional<Order> findById(long orderId);
    }

    private final OrderRepository repository;

    public OrderStatusService(OrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Status getStatus(long orderId, String actorId) {
        if (orderId <= 0 || actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }

        Order order = repository.findById(orderId)
                .orElseThrow(() -> new NoSuchElementException("Order not found"));

        if (!actorId.equals(order.ownerId())) {
            throw new SecurityException("Access denied");
        }

        return order.status();
    }
}
~~~

Here, key questions are answered in predictable places:

- **Controller:** How are HTTP requests, responses, and authenticated user info translated?
- **OrderStatusService:** Are inputs valid? Is the caller allowed to view this order?
- **OrderRepository:** How is the order retrieved from storage?

This snippet is not yet a complete production design. **actorId must come from a trusted server-side authentication context**; multi-tenant authorization, delegated permissions, and response shaping to avoid leaking resource existence must also be considered. Simplifying the call flow must not drop these security requirements.

**The goal is not to push SQL or authorization logic into the Controller.** The goal is to remove intermediate steps that hold no responsibility so maintainers find decision points faster.

## 5. Which Layers of Indirection Bring Real Value?

A boundary can be worth keeping even with a short implementation if it protects a clear responsibility:

| Boundary | Value created | When it is usually justified |
| --- | --- | --- |
| **HTTP Controller / Adapter** | Isolates protocol, request parsing, response mapping. | Use cases serving HTTP or needing an explicit API contract. |
| **Application Service** | Orchestrates a use case and business rules. | When conditions, operation ordering, or transactions must be upheld. |
| **Repository** | Hides SQL, DB, and storage mapping from business logic. | Application logic should not depend on persistence details. |
| **PaymentGateway** | Separates business logic from payment providers. | Stable charge/refund contract requiring dedicated adapters. |
| **Authorization Policy** | Encapsulates permission rules used across flows. | Meaningful rules needing independent testing. |
| **Retry / Cache Decorator** | Applies cross-cutting technical policies consistently. | Safety, scope, and observability are well defined. |
| **Public Facade** | Keeps API stable for consumers. | External callers or long-term compatibility requirements exist. |

Example of an outward-facing boundary:

~~~java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
~~~

Even with a single implementation, this contract keeps business logic from depending on provider-specific HTTP request types, error formats, or SDK libraries. If someone later adds **PaymentGatewayManager** and **PaymentGatewayInvoker** merely to forward calls, those two new classes likely add no value.

**An interface with one implementation is not automatically redundant design.** It can establish an architectural boundary, decouple modules, or block infrastructure dependencies. Evaluate the contract rather than merely counting implementations.

## 6. Premature Abstraction Can Create Complexity

Some constructs deserve another look:

- A **Factory** that merely instantiates one simple object with no policy or creation variants.
- A **Strategy** with a single implementation and no real behavioral variation yet.
- A **Base class** carrying many unused hooks while forcing subclasses to know internal details.
- A **Generic Handler** loaded with type parameters that obscure the concrete use case.
- A **chain of 1:1 mappers** renaming data types without semantic transformation.
- An **interface for every class** out of rigid convention without creating a meaningful dependency boundary.

A helpful test: **“If we remove this layer and connect the caller directly to where work actually happens, what do we lose?”**

If the answer is only “one file and one method call,” simplifying may help. If the answer is “a public contract, transaction control, infrastructure isolation, or a shared policy,” that layer plays a role worth keeping.

Do not build stacks of layers based on **what might be needed someday** when no clear use case exists yet. Abstraction manages current or well-evidenced variation, not every conceivable future change.

## 7. Indirection Hidden in Frameworks and Runtime

Not every intermediate layer appears in explicit Java call chains:

- **Dependency injection** selects implementations from configuration or profiles.
- **Proxies / AOP** wrap calls with transactions, logging, security, or caching.
- **Annotations** trigger framework behavior at runtime.
- **Event buses** make one publish call fan out to multiple, possibly asynchronous consumers.
- **Reflection / dynamic dispatch** selects implementation types at runtime.
- **Serialization / mappers** transform data outside the service body.

For example, a method that only calls `service.submit()` yet carries a transaction management annotation may not be a pointless wrapper. Removing that class could alter **transaction boundaries**. Similarly, changing a call through a proxy into a direct self-invocation inside the same object can bypass interceptors depending on the framework.

Therefore, **“a one-line method” is a signal to investigate**, not sufficient proof to delete it.

## 8. How to Trace a Concrete Behavior

Consider a request to check order status:

~~~text
GET /orders/{id}/status
  -> HTTP Controller receives request
  -> Authentication mechanism supplies actorId
  -> OrderStatusService validates input and permissions
  -> OrderRepository loads data
  -> Service returns status or rejects
  -> Controller maps result to HTTP response
~~~

To analyze existing code, proceed in order:

1. **Start from observable behavior.** What result does the endpoint, job, or message produce?
2. **Find the real entry point.** Check routes, handlers, or config instead of guessing from class names.
3. **Trace call by call.** Note which class validates, transforms data, orchestrates, or merely forwards.
4. **Mark technical boundaries.** DB, network, transactions, cache, queues, events, and async jobs.
5. **Locate invariant owners.** For instance, “only the order owner can view status” must have a clear responsible owner.
6. **Trace failure paths.** Inspect exception mapping, rollback, retry, fallback, and what is returned to callers.
7. **Verify the actual runtime path.** With multiple implementations or proxies, use configuration, a debugger, logs, and traces to confirm the true target.

When the IDE jumps to an **interface** via “Go to definition,” continue to the runtime implementation. Never treat the interface declaration as the sole source of behavior.

### Responsibility Map After Tracing

| Component | Decisions it owns | What it should not need to know |
| --- | --- | --- |
| Controller | Translating HTTP requests/responses | SQL and storage details. |
| OrderStatusService | Rules for viewing status, permission checks | Table schemas or HTTP SDKs. |
| OrderRepository | Reading orders and data mapping | HTTP presentation policies. |

Adding an **OrderStatusManager** whose only job is “calling OrderStatusService” leaves the responsibility map with no clear answer for the new class.

## 9. Distinguish Code-Reading Complexity from Performance

Do not equate many call steps with a slow algorithm:

| Cost type | What to observe | Appropriate tool / measure |
| --- | --- | --- |
| **Cognitive cost** | How much effort to understand or edit a use case? | Review the real flow, identify navigation steps and responsibilities. |
| **Algorithmic complexity** | How work scales with input size? | Algorithm analysis, time/space complexity. |
| **Runtime overhead** | Do intermediate steps increase latency or resource usage? | Profiler, benchmarks, distributed tracing, and latency metrics. |

Four pass-through Java methods likely cost more reading effort than CPU time. However, if each layer hits a DB, network, serializes large objects, or holds locks, runtime cost can grow significantly too.

Never conclude that deleting three classes will make an API three times faster without measurements. The primary guaranteed benefit to evaluate first is **understandability and modifiability**; performance must be verified separately.

## 10. Safe Refactoring When Removing Indirection

Suppose **Facade → Manager → Handler** classes merely forward calls and no independent responsibility is found. A safe workflow includes:

1. **Verify callers and contracts.** Who is calling? Is the API consumed by other modules?
2. **Check hidden behavior.** Look for transactions, security, caching, retries, metrics, tracing, exception mapping, listeners, and DI configuration.
3. **Confirm logic ownership.** Keep rules in the service, data access in the repository, and protocol concerns in the adapter.
4. **Rewire call paths in a controlled way.** Connect callers to the right service or contract.
5. **Remove unused structures.** Delete redundant classes, interfaces, mappings, and config within the confirmed scope.
6. **Verify behavior.** Compare outputs, exceptions, permissions, transactions, dependency call counts, and side effects.
7. **Re-read the flow after editing.** Can someone else locate where decisions are made without tracing through pointless layers?

If a class is part of a public API, avoid breaking compatibility accidentally; you may need to keep the facade during a transition period or follow a clear migration plan.

### JUnit 5 Example Protecting the Use Case

The following tests use an in-memory stub repository for `OrderStatusService` from Section 4:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderStatusServiceTest {
    @Test
    void ownerCanViewStatus() {
        var service = new OrderStatusService(id -> Optional.of(
                new OrderStatusService.Order(
                        id, "user-A",
                        OrderStatusService.Status.CONFIRMED)));

        assertEquals(OrderStatusService.Status.CONFIRMED,
                service.getStatus(42L, "user-A"));
    }

    @Test
    void anotherUserCannotViewStatus() {
        var service = new OrderStatusService(id -> Optional.of(
                new OrderStatusService.Order(
                        id, "user-A",
                        OrderStatusService.Status.CONFIRMED)));

        assertThrows(SecurityException.class,
                () -> service.getStatus(42L, "user-B"));
    }

    @Test
    void invalidRequestStopsBeforeRepository() {
        var service = new OrderStatusService(id -> {
            fail("Repository must not be called");
            return Optional.empty();
        });

        assertThrows(IllegalArgumentException.class,
                () -> service.getStatus(0L, "user-A"));
    }

    @Test
    void missingOrderIsHandled() {
        var service = new OrderStatusService(id -> Optional.empty());

        assertThrows(java.util.NoSuchElementException.class,
                () -> service.getStatus(42L, "user-A"));
    }
}
~~~

These cases protect several rules of the **service**; they do not test framework configuration, transactions, or HTTP mapping. If refactoring alters those areas, add appropriate integration tests to verify behavior remains intact.

## 11. When Should Intermediate Layers Be Kept?

There are many cases where an intermediate layer serves a distinct purpose:

**Transaction boundaries:** Application services coordinate multiple writes and define commit/rollback scope. Merging carelessly can leave partially updated state.

**Infrastructure boundaries:** PaymentGateway isolates business logic from vendor SDKs and protocols. Removing the boundary lets external API changes leak into business logic.

**Shared rules:** An authorization policy centralizes permission rules so use cases do not implement them inconsistently.

**Security boundaries:** Layers handling tenant isolation, authorization checks, or auditing may hold mandatory responsibilities. Never remove them just to cut call counts.

**Asynchronous integration:** Consumers, handlers, and orchestrators can own retries, message acknowledgments, deduplication, and event tracing.

**Stable public contracts:** Facades keep APIs compatible while underlying implementations evolve over time.

Common thread: maintainers can explain **why the layer exists** and **what would be lost by removing it**.

## 12. Trade-offs of Reducing Indirection Layers

| Potential benefit | Risk to verify |
| --- | --- |
| Fewer navigation steps to locate rules | A wrapper API might still be used by other callers. |
| Fewer files and signatures needing mechanical edits | Annotations/proxies may hold behavior invisible inside the method body. |
| Clearer path from entry point to side effects | Risk losing dedicated validation, caching, or mapping if removed carelessly. |
| Easier to identify the rule owner | Over-merging can create one class carrying too many responsibilities. |
| Simpler error paths | Could lose meaningful trace/metrics metadata or exception mapping. |

Do not minimize class count at all costs. Aim for **just enough indirection to hide volatile details and clarify responsibilities**.

## 13. Checklist for Reviewing a Multi-Layer Call Chain

When encountering an intermediate layer, ask yourself:

- **Responsibility:** Does this layer genuinely validate, decide, transform, or orchestrate, or does it merely forward?
- **Contract:** Does it protect an interface/module boundary or an independent property?
- **Callers:** What else depends on it?
- **Framework:** Are there transactions, proxies, caching, security, or interceptors?
- **Data:** Does it drop information or perform necessary data mapping?
- **Errors:** Does it translate, swallow, log, or recover from errors?
- **Navigability:** After reading the class name and responsibility, can we tell where actual behavior lives?
- **Verification:** If simplified, what tests or runtime evidence can protect behavior?

**Practical signal:** If three consecutive classes accept and return the exact same data without distinct responsibilities, investigate. That is **a reason to investigate**, not a rule to delete immediately.

## 14. Practice Scenarios

### A. Wrapper Chain

~~~text
Controller -> CustomerFacade -> CustomerManager
           -> CustomerQueryHandler -> CustomerRepository
~~~

The three middle layers merely pass along **findCustomerById**, with no validation, mapping, annotations, or external contracts.

**Question:** How would you improve this structure?

**Hint:** Verify callers and configuration, then consider placing query logic and business checks in CustomerService while keeping CustomerRepository responsible for data retrieval. Do not move SQL into the Controller.

### B. Payment Boundary

~~~text
CheckoutService -> PaymentGateway -> ExternalPaymentAdapter
~~~

The gateway defines a charge/refund contract, and the adapter converts vendor-specific formats and errors.

**Question:** Is this redundant indirection?

**Hint:** Usually a necessary boundary: it isolates an external dependency. Inspect each layer's role rather than counting layers alone.

### C. Wrapper with a Transaction Annotation

A class only calls `service.submit()`, yet it is where the framework begins a transaction. A developer deletes the class and calls the service directly without rechecking transactions.

**Question:** Why can a small structural change corrupt data?

**Hint:** Changing the call path or annotation placement can alter transaction and rollback boundaries. Inspect framework behavior and test write-failure cases.

### D. Slow API Passing Through Six Methods

An API responds slowly; the Java call flow crosses six methods. No per-step measurements exist yet.

**Question:** Can we conclude the six layers cause the slowness?

**Hint:** Not yet. Use a profiler, traces, or benchmarks to find where real time goes—network, DB, serialization, locks, or algorithms. Navigation difficulty and performance require separate evidence.

---

**Key takeaway:** Indirection helps when it creates clear contracts, separates responsibilities, or guards change boundaries. Indirection becomes a burden when readers must trace through many layers just to find a single decision while each layer adds almost no information. Evaluate **actual paths, responsibilities, and hidden behavior**, then trim redundant layers through verified refactoring.
