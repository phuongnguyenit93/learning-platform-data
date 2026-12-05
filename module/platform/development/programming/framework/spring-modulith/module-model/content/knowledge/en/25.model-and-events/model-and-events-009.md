# Verifying the Graph When Adding a Subscriber

In Spring Modulith, one module can communicate with another using application events. The publishing module exposes the event type as part of its contract; the module registering to listen for the event depends on that contract. Therefore, adding a subscriber can change the application's dependency graph even without adding any direct service calls.

When adding a subscriber, verify the graph to check whether the new dependency is valid or introduces a dependency cycle. `ApplicationModules.verify()` is the appropriate architectural check to run after this change. It analyzes dependencies between modules, including dependencies inferred from event listeners, and reports an error if the structure violates rules.

## 1. Event Flow and Dependency Graph Are Two Perspectives

Suppose the `order` module publishes `OrderCompleted`. The `shipping` module listens for that event to create a shipping request.

The event flow goes from publisher to subscriber:

~~~text
order
  |
  | publish OrderCompleted
  v
OrderCompleted
  |
  | delivered to listener
  v
shipping
~~~

However, in the dependency graph, dependency direction is viewed from the contract-consuming module to the contract-owning module:

~~~text
shipping ─────depends on─────> order
             OrderCompleted
~~~

`shipping` needs to know the `OrderCompleted` type to declare a listener. The event type belongs to `order`'s API, so `shipping` depends on `order`.

Distinguishing these two directions helps read the graph accurately. The event flow arrow represents where the event is sent; the dependency arrow represents which module needs a contract owned by which module.

## 2. Place the Event in the Publisher's API

Events consumed by other modules should belong to the exposed API of the publishing module. For example, the `order` module declares a record:

~~~java
package com.acme.shop.order;

public record OrderCompleted(
        String orderId,
        String customerId
) {
}
~~~

Placing the event in the base package `com.acme.shop.order` puts it in the module's default API. If the project organizes events in a subpackage, expose that package using a named interface and permit subscribers to depend on that interface.

Avoid letting subscribers import an event class from `order.internal`. Internal packages are implementation details; the publishing module should expose the event contract subscribers are permitted to use.

## 3. Publisher Emits the Event

The `order` module publishes the event after business logic completes:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderCompleted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class CompleteOrderService {

    private final ApplicationEventPublisher events;

    CompleteOrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void complete(String orderId, String customerId) {
        // Persist completed order state.
        events.publishEvent(new OrderCompleted(orderId, customerId));
    }
}
~~~

`ApplicationEventPublisher` is Spring's API for publishing application events. The publisher does not need to know which modules will listen for the event. Subscribers can be added independently as long as the event contract and architectural dependencies remain valid.

In real applications, publish the event only after business state updates succeed. If listeners must execute after the transaction commits, choose a listener annotation matching the application's transaction semantics.

## 4. Adding a Subscriber Creates a New Dependency

Suppose the `shipping` module registers a listener:

~~~java
package com.acme.shop.shipping.internal;

import com.acme.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Create a shipping request from completed order details.
    }
}
~~~

`@ApplicationModuleListener` is Spring Modulith's listener for integration between application modules. The listener explicitly declares the event type the module receives. Referencing `OrderCompleted` creates a dependency from `shipping` to the `order` module.

After adding the subscriber, the graph gains an edge:

~~~text
shipping ─────> order
          event contract
~~~

This is an architectural change even though no line of code in `shipping` directly calls `CompleteOrderService`.

## 5. Why Verify the Graph After Adding a Subscriber?

Adding a subscriber can cause several changes:

- Creates a new dependency toward the module owning the event.
- Turns a previously nonexistent dependency into one that must be permitted.
- Introduces a dependency cycle if the publishing module already depends on the subscriber in another direction.
- Exposes that the event type resides in an internal package instead of the published API.
- Alters assumptions about runtime event ordering and execution timing.

For example, initially `order` calls `shipping`'s API to request delivery:

~~~text
order ─────> shipping
       direct API call
~~~

Later, `shipping` adds a listener for `order`'s `OrderCompleted`:

~~~text
order ─────> shipping
  ^              |
  |              |
  └──────────────┘
    event dependency
~~~

The dependency graph now has a cycle between `order` and `shipping`. Even though one direction uses a direct call and the other uses an event, both remain dependencies between application modules. Events reduce runtime coupling, yet they do not eliminate architectural dependencies.

## 6. Verifying the Graph with ApplicationModules.verify()

Create an architecture test to verify the module model:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencyGraph() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.of(ShopApplication.class)` builds the model from the application's packages and metadata. `verify()` checks architectural rules, including dependency cycles and unauthorized access to internal packages.

When adding a subscriber, run this test as part of the same change. If the subscriber adds a new edge that causes a cycle or violates dependency rules, the check fails and provides details to pinpoint the involved modules.

Place the test in the standard test source set and keep it running in CI. Every listener or event contract change will then be verified alongside the application's other dependencies.

## 7. Inspecting Violations for Detailed Reporting

If you want to collect messages before failing the test, use `detectViolations()`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ModuleGraphReportTest {

    @Test
    void reportsViolationsAfterSubscriberChanges() {
        Violations violations =
                ApplicationModules.of(ShopApplication.class)
                        .detectViolations();

        if (violations.hasViolations()) {
            violations.getMessages().forEach(System.err::println);
        }

        violations.throwIfPresent();
    }
}
~~~

`detectViolations()` returns `Violations` so the code can inspect the list of errors. `throwIfPresent()` throws if violations exist, failing the test after the messages have been logged.

If you only need a pass/fail check, `verify()` is usually more concise. If you need reporting, filtering, or custom handling of results, `detectViolations()` is more flexible.

## 8. allowedDependencies Must Also Reflect Event Dependencies

If the consuming module restricts dependencies via `allowedDependencies`, event dependencies must comply with that allowlist.

For example, the `shipping` module is only allowed to depend on the `order` module:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package com.acme.shop.shipping;
~~~

If the event is exposed in a named interface `events`, the module can restrict the dependency to that interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.acme.shop.shipping;
~~~

The `order` module's event package must be annotated:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
~~~

The subscriber then imports the event from `com.acme.shop.order.events`. The name in `allowedDependencies` must match the actual module identifier and named interface identifier.

Do not open all module dependencies simply to let a new listener pass verification. Expose the exact event contract the subscriber needs.

## 9. Adding a New Subscriber Without Creating a Cycle

Suppose `order` publishes `OrderCompleted`, and both `shipping` and `analytics` listen:

~~~text
              ┌──────────────> shipping
              |
order ──event─┤
              |
              └──────────────> analytics
~~~

Dependency graph:

~~~text
shipping ─────> order
analytics ────> order
~~~

Both consuming modules depend on `order`'s event contract. As long as `order` does not depend back on `shipping` or `analytics`, the graph remains cycle-free even as subscribers are added.

This is typically the right way to scale out: the publisher exposes a stable event contract, and multiple subscribers implement their own reactions within their respective modules. The publisher does not need to know the subscriber list.

Nevertheless, check other dependencies in the graph. A new event edge can still close a cycle formed by existing API calls or other events.

## 10. How to Resolve a Cycle When One Appears in the Graph

When verification reports a cycle, trace each edge and identify the contract creating the dependency:

1. Identify the publishing module and the event type referenced by the subscriber.
2. Locate the reverse dependency from publisher to subscriber, which may come from constructor injection, an API call, or another listener.
3. Determine whether the two modules genuinely need a bidirectional dependency or have unclearly split responsibilities.
4. Consider moving the event contract to an appropriate owning module, or extracting a shared capability into its own module if justified by business domain logic.
5. Consider replacing the reverse call with an event if business semantics fit and stay consistent.
6. Re-run `ApplicationModules.verify()` after adjusting.

For example, if `order` needs shipping outcomes and `shipping` needs order completion, a clear event contract might be defined in each direction. However, bidirectional events still create two dependencies in the graph. Changing the message transport alone does not remove a cycle; data ownership and module responsibilities must be reviewed.

Another option is placing a shared event contract into a dedicated module, provided that module has coherent responsibilities and a sound API. Do not create a `common` module merely to bypass cycle checks.

## 11. Graph Verification Does Not Replace Event Delivery Testing

`ApplicationModules.verify()` verifies the application's dependency structure. It does not execute full business workflows to prove listeners actually receive and process events successfully.

The two testing groups have different goals:

| Test | Question Answered |
| --- | --- |
| Application module verification | Does the subscriber create a valid dependency? Does the graph have cycles or internal package access? |
| Spring context test | Are the listener and publisher registered in the application context? |
| Event integration test | When the publisher emits the event, does the subscriber receive it and perform the expected reaction? |
| Transaction test | Is the listener triggered at the right transaction phase? |

With `@ApplicationModuleListener`, keep in mind that the listener may execute asynchronously and follow Spring Modulith's transaction semantics. Integration tests must await or synchronize using appropriate mechanisms rather than assuming listener processing finishes as soon as `publishEvent()` returns.

Treat graph verification as a dedicated architecture test. Then write integration tests for critical event behaviors, covering input data, subscriber outcomes, and failure handling if required by the business.

## 12. Testing Workflow When Adding a Subscriber

Follow this sequence:

1. Identify the event contract and the module owning the event.
2. Place the event in the exposed base package or named interface.
3. Add the subscriber inside a package of the consuming module.
4. Confirm the consuming module is allowed to depend on the publisher via `allowedDependencies` if an allowlist is used.
5. Run `ApplicationModules.verify()` to check the updated graph.
6. If verification fails, read the cycle or dependency violation and locate the new edge.
7. Adjust boundaries or contracts if needed and re-run verification.
8. Run Spring context/integration tests to confirm the listener is registered and events are processed.
9. Keep the architecture test in CI so future subscriber additions are checked as well.

Example graph before and after:

~~~text
Before:
order ─────> inventory

Add listener:
shipping ───> order

Graph after:
shipping ───> order ───> inventory
~~~

Without an edge returning to `shipping`, this graph remains cycle-free. If `inventory` or `order` has a reverse dependency on `shipping`, verification will detect the corresponding cycle.

## 13. Common Misconceptions

**Assuming subscribers create no dependencies because publishers do not call them.** Subscribers require the publisher's event type, so an architectural dependency still exists from the subscriber to the module owning the event.

**Reading the event flow direction as the dependency direction.** Events flow from publisher to subscriber; dependencies point from subscriber to the module providing the event contract.

**Assuming event-based dependencies cannot create cycles.** Events reduce direct runtime coupling, yet still add edges to the module graph. Multiple event edges can form cycles.

**Placing events in internal packages.** Subscribers should not depend on implementation details. Expose events in the base package or a named interface.

**Assuming component scanning governs permitted dependencies.** Scanning registers the listener bean. Spring Modulith verifies module dependencies and boundaries.

**Assuming `verify()` proves listeners execute properly.** Verification checks the architectural graph; integration tests confirm events are delivered and processed correctly.

**Widening allowlists overly broadly to silence errors.** Declare dependencies only on the exact modules or named interfaces needed.

## 14. Checklist Before Merging a Subscriber Change

- [ ] Event type belongs to the exposed API of the publishing module.
- [ ] Subscriber resides in a package of the consuming module.
- [ ] Dependency graph is understood as subscriber depending on publisher.
- [ ] `allowedDependencies` permits only the necessary module or named interface.
- [ ] `ApplicationModules.verify()` passes after adding the listener.
- [ ] No new dependency cycles are introduced.
- [ ] No imports come from internal packages of other modules.
- [ ] Listener is registered in the Spring context.
- [ ] Integration tests confirm the event is processed and account for async/transaction semantics.
- [ ] Architecture test remains enabled in CI.

## 15. Conclusion

Adding a subscriber changes Spring Modulith's dependency graph. A subscriber depends on the module owning the event contract because it needs the event type to register its listener. The new edge can introduce an unpermitted dependency or form a cycle with existing direct or event-based edges.

Expose events in the publisher's API, add listeners in consuming modules, and run `ApplicationModules.verify()` after the change. Use `detectViolations()` if you need to collect a report before failing the test. Finally, combine architecture tests with integration tests to verify both graph validity and runtime event handling behavior.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `ApplicationModuleListener` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
