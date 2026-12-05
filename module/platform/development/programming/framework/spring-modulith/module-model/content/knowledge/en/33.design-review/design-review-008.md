# Evaluating Impact on Docs, Tests, and Events

## Evaluation Objectives

In a modular monolith application, a change in one module often affects far more than the code just edited. A public method may be called by another module; an event may have multiple listeners; a dependency rule may be documented in architecture docs and guarded by tests. Looking only at the code diff makes it easy for reviewers to miss these contracts.

Spring Modulith helps model modules, Named Interfaces, dependencies, and event interactions in a Spring Boot application. When evaluating a design change, trace its impact across three artifact groups: documentation (docs), testing (tests), and events. These three groups reveal whether the new design is accurately documented, properly tested, and preserves inter-module communication semantics.

After this lesson, you will be able to:

- Identify which architectural contracts are affected by a module change.
- Evaluate module documentation, dependency diagrams, Named Interfaces, and event documentation.
- Select which tests must be updated to protect the new structure and behavior.
- Inspect event ownership, payloads, listeners, and processing semantics.
- Write evidence-based review comments and reach a design acceptance decision.

## 1. Start from the Design Change and Affected Contracts

A design review should begin by clearly stating the current state, proposed change, and business rationale. Then identify the contracts that other modules rely on.

In Spring Modulith, contracts typically reside in these places:

| Contract | Question to Answer During Review |
|---|---|
| Module boundaries | Which packages belong to which modules? Are any modules created, merged, or split? |
| Public APIs | Which types and methods are used by other modules? Have their signatures or meanings changed? |
| Named Interfaces | Which subpackages are exposed? Have interface names or access scopes changed? |
| Dependency rules | Has dependency direction changed? Are cycles or dependencies outside `allowedDependencies` introduced? |
| Events | Which module publishes the event, which handles it, and have meanings or payloads changed? |
| Docs and tests | Which diagrams, guides, examples, and tests describe the old contract? |

Do not just ask "which files changed?". Ask "which modules rely on this contract and what happens to them after this change?". A change might not directly modify a listener yet still prevent that listener from receiving the payload or running at the right time.

## 2. Running Scenario: Replacing a Direct Call with an Event

Suppose the `orders` module currently calls `inventory`'s API directly when an order is created:

```text
orders ───────► inventory
```

Source code in `orders` may depend on a public API such as `InventoryReservation`. The team proposes moving to an event-driven model: `orders` publishes an `OrderPlaced` event, and `inventory` listens to the event to reserve stock.

The event belongs to the module where the business fact originates:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

The `inventory` module receives the event:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Look up the order items and perform stock reservation.
    }
}
```

This is a simplified example of an event contract; actual reservation handling needs appropriate order data and dedicated error-handling rules.

This change impacts all three review dimensions:

- **Docs:** diagrams must depict the event flow from `orders` to `inventory`, while accurately showing the source code dependency relationship.
- **Tests:** must verify module structure, event publication, listeners, and reservation outcomes.
- **Events:** must examine event naming, payload, publication timing, transactions, duplicate handling, and listener failures.

A common point of confusion is that runtime event flow differs in direction from source code dependency. `orders` publishes `OrderPlaced`; `inventory` imports that event type to handle it. Thus, the event flow runs from `orders` to `inventory`, whereas compile-time dependency forms from `inventory` to `orders`. During review, clearly record both relationships rather than using a single arrow for both.

## 3. Evaluating Impact on Documentation (Docs)

Documentation must reflect the design that actually exists. When modules, APIs, or events change, look for docs that may have become inaccurate or incomplete.

### 3.1. Module Documentation and Architecture Diagrams

Check the following content:

- List of modules and each module's business responsibility.
- Root packages, internal packages, and exposed Named Interfaces.
- Dependency diagrams between modules.
- Event flow diagrams, including publishers and listeners.
- Permitted dependency rules and documented exceptions.

If the project uses Spring Modulith's documentation generation, identify which artifacts are auto-generated and re-run the project's documentation generation step. Read the generated output to confirm diagrams accurately reflect current packages and relationships. Even auto-generated documentation must be inspected because it can reveal an unintended new dependency.

For the `OrderPlaced` example, do not merely flip the arrow `orders → inventory` to `inventory → orders` and stop there. Diagrams must distinguish source code dependency relationships from runtime event flows. If documentation conflates these two concepts, readers can misunderstand ownership and interaction order.

### 3.2. API and Named Interface Documentation

When changing public APIs, check:

- Type names, method signatures, parameters, return types, and possible exceptions.
- Whether the package containing the API remains exposed as designed.
- Whether Named Interfaces retain their names and scopes.
- Whether code examples, integration guides, and onboarding docs still compile and remain semantically accurate.
- Whether any documentation instructs other modules to call internal implementations directly.

If a synchronous API is replaced by an event, documentation must explain the difference in usage. A synchronous call can return a result immediately to the caller; an event usually only confirms the event was published, while listener work may complete later. Do not leave old descriptions that cause API consumers to expect stock is already reserved the moment an order is created.

### 3.3. Event and Operations Documentation

For each cross-module event, documentation should state:

| Item | What to Document |
|---|---|
| Business meaning | What fact does the event signify has occurred? |
| Owner | Which module defines and publishes the event? |
| Payload | What do the fields mean, are they required, and when are they populated? |
| Consumers | Which modules or listeners handle the event? |
| Processing timing | Handled immediately, after commit, or asynchronously under what configuration? |
| Errors and recovery | When a listener fails, how does the team observe, retry, and handle backlogs? |
| Compatibility | How do payload changes affect listeners or legacy integrations? |

Operations documentation must indicate where to view the logs, metrics, or publication states the application uses. If the system relies on Spring Modulith's event publication tracking, describe how the team inspects incomplete publications and the corresponding failure recovery procedure under actual configuration.

## 4. Evaluating Impact on Testing (Tests)

A design change typically requires multiple layers of testing. Never expect a single test to prove module structure, event contracts, and business behavior all at once.

### 4.1. Verifying Module Structure

Keep an architecture test that calls `ApplicationModules.verify()` to detect dependency violations, internal package access, and module cycles:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

After switching to events, re-run this test and inspect the new dependency graph. If a listener in `inventory` imports `OrderPlaced` from `orders`, that source code dependency must be understood and intentionally accepted. If the change adds an edge creating a cycle, re-examine event ownership or communication direction.

If the project declares `allowedDependencies`, update the contract only when the new relationship is genuinely designed and approved. Do not mechanically add modules to the list just to make the test pass.

### 4.2. Module-Scoped Testing

When a change affects behavior inside a module, add or update tests for that module itself. Spring Modulith's `@ApplicationModuleTest` supports creating a test context scoped to a module with configurable bootstrap modes.

For `inventory`, cases to verify may include:

- The listener receives the `OrderPlaced` event properly.
- An event with a valid order ID triggers the corresponding reservation request.
- An event missing required data is handled according to agreed rules.
- Errors during reservation are logged and recovered according to module policy.
- The listener does not accidentally call back into `orders`'s internal implementation.

Module tests should focus on the responsibilities owned by the module. If a change alters a public contract, also update tests on the consuming side to verify both sides remain compatible.

### 4.3. Testing Event Interactions

For cross-module interactions, verify both event publication and processing outcomes. Spring Modulith provides `Scenario` in its test support to describe event flows and wait for subsequent events.

Illustrative example of a test waiting for `StockReserved` after publishing `OrderPlaced`:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

import java.time.Instant;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ApplicationModuleTest
class InventoryEventTests {

    @Autowired
    Scenario scenario;

    @Test
    void reservesStockForPlacedOrder() {
        var orderId = UUID.randomUUID();

        scenario.publish(new OrderPlaced(orderId, Instant.now()))
                .andWaitForEventOfType(StockReserved.class)
                .toArriveAndVerify(event ->
                        assertEquals(orderId, event.orderId())
                );
    }
}
```

This snippet assumes the `inventory` module publishes `StockReserved` after successfully reserving stock and that event types are declared appropriately in the project. Add imports, fixtures, and assertions matching your actual test setup.

Do not merely assert that the listener was invoked. Verify business outcomes—such as order ID, reserved quantity, and recorded state. For listeners running after commit or asynchronously, tests must wait for results using Spring Modulith's support rather than assuming the listener finishes within the publish statement.

### 4.4. Testing Errors, Transactions, and Reprocessing

An event review must consider scenarios that do not occur on the happy path:

- Publishing transaction rolls back: does the listener run according to the chosen semantics?
- Listener fails: is publication recorded or recovered according to configuration?
- Same event is reprocessed: is the operation idempotent/safe when repeated?
- Two events arrive close together or out of order: does business state remain valid?
- Payload lacks a field or carries an unsupported value: how does the listener react?

When using `@ApplicationModuleListener`, verify the team understands and properly tests listener semantics under Spring Modulith configuration—especially asynchronous execution and transaction binding. Never assume that publishing an event means all listeners have finished.

## 5. Evaluating Impact on Events

Events are contracts between publisher and consumer modules. A change to class name or package can break compilation; a change to meaning or payload can cause listeners to misbehave even while code still compiles.

### 5.1. Verify Event Ownership and Semantics

Event names should express a business fact that has occurred, usually in past tense such as `OrderPlaced`, `PaymentAuthorized`, or `StockReserved`. Before changing an event, verify:

- What fact does the event reflect, and which module has the authority to confirm that fact?
- After what satisfied business condition is it published?
- Do listeners need to learn of that fact, or are they being asked to execute a command?
- Is an event being used to pass a control command instead of an appropriate API?

For example, `OrderPlaced` should mean the order has been created per `orders` module rules. If the order was only requested and could still be rejected, an event named `OrderPlaced` misrepresents the state. Choose a name and publication timing that accurately reflect the business fact.

### 5.2. Inspect Payloads and Compatibility

Payloads should contain the data listeners need, have explicit types, and not expose internal implementations. Avoid putting JPA entities, mutable objects, or entire aggregates directly into events just because a listener wants to read a few fields.

When modifying a payload, check:

- Does a newly added field have a default value or handling when absent?
- Does renaming or deleting a field break older listeners?
- Does changing a data type alter semantics or serialization?
- Does changing package or class name affect stored publications or external integrations?
- Is a versioning or payload migration strategy needed?

In an application processing only internal events, changing an event type still affects consuming modules at compile time. If events are persisted, externalized, or sent to other systems, also consider backward readability of older data and runtime schema compatibility.

### 5.3. Inspect Publication Timing and Transactions

An event can be published before or after business data is committed. This difference determines whether listeners see persisted state and can cause side effects when the original transaction rolls back.

During review, confirm:

- The event is published after business conditions have been validated.
- Whether listeners must run inside the current transaction or after transaction commit.
- Whether listeners run asynchronously and whether the publisher needs an immediate result.
- Whether listener failures affect the publishing transaction or are handled independently.
- Whether ordering guarantees across events are required.

When moving from a direct call to an after-commit listener, system behavior shifts from synchronous to eventual consistency. `orders`'s UI or API should not return a "stock reserved" message right after publishing `OrderPlaced`. An intermediate state like `PENDING_RESERVATION` may be needed, updated later upon receiving the outcome from `inventory`.

### 5.4. Inspect Listeners, Duplicates, and Recovery

List every listener of the affected event. For each listener, check:

- Does the listener still receive the right event type after package or payload changes?
- Does the listener fulfill the responsibility of its owning module?
- Does reprocessing the same event cause duplicate reservations or duplicate notifications?
- Can transient failures recover without losing business state?
- Can failed listeners or incomplete publications be observed?

If using an event publication registry, understand publication states and how the application marks completion. Do not treat the record that an event was published as proof that every listener succeeded.

## 6. Before-and-After Comparison

The table below illustrates how to evaluate a proposal moving from a direct call to an event:

| Item | Before Change | After Change | Evidence to Review |
|---|---|---|---|
| Interaction | `orders` calls `inventory` API | `orders` publishes `OrderPlaced`, `inventory` handles it | Flow diagrams and contract description |
| Code dependency | `orders` depends on `inventory` | `inventory` depends on event type owned by `orders` | `ApplicationModules.verify()` result and module diagram |
| Returned result | Can receive synchronous result from API | Listener may complete later | API response, intermediate state, and behavior docs |
| Testing | Tests for call and reservation outcome | Tests for publish, listener, outcome, and errors | Unit tests, module tests, event scenarios |
| Operations | Monitor synchronous call failures | Monitor listeners, publications, and reprocessing | Logs, metrics, runbooks, and recovery procedures |

If the post-change design lacks an answer for any row in the table, the review does not yet have sufficient evidence to conclude.

## 7. Process for Conducting a Design Review

You can apply the following process for pull requests changing module boundaries, APIs, or events:

1. **Read the change goal:** document the business problem, current behavior, and expected behavior.
2. **Map contracts:** identify modules owning affected APIs, Named Interfaces, dependency rules, and events.
3. **Trace consumers:** find modules calling APIs, importing event types, implementing listeners, or referencing outdated docs.
4. **Evaluate docs:** update module descriptions, diagrams, examples, event contracts, and operations guides.
5. **Evaluate tests:** update architecture tests, module tests, API tests, and event scenarios for both happy paths and errors.
6. **Evaluate event semantics:** verify ownership, payload, publication timing, transactions, asynchrony, duplicate handling, and recovery.
7. **Review evidence:** run appropriate tests in the project workflow, inspect generated docs, and examine changes in dependency diagrams.
8. **Record decision:** state acceptance conditions, remaining risks, accountable owners, and any missing docs or tests.

Reviews should distinguish release-blocking issues from improvements that can be scheduled later. For instance, a new cyclic dependency or a payload that breaks a listener must be resolved before acceptance. A secondary diagram not yet updated also needs fixing to prevent inaccurate docs, though prioritization may vary by team workflow.

## 8. Review Record Table Template

Use this table in pull request descriptions or design review notes:

| Group | Changed Items | Affected Parties | Evidence | Status |
|---|---|---|---|---|
| Docs | Module diagrams, APIs, event catalog, runbooks | Developers and operations | Updated docs or regenerated artifacts | Not checked / Passed / Needs revision |
| Tests | Architecture tests, module tests, event scenarios | Publisher and consumer modules | Test results and failure reports | Not checked / Passed / Needs revision |
| Events | Name, payload, owner, listeners, transactions | All consumers | Listener list, compatibility and error-handling tests | Not checked / Passed / Needs revision |

A good review comment clearly states evidence and consequences. For example:

> `inventory` now imports `OrderPlaced` from `orders`, so the source code dependency has reversed direction even though event flow runs from `orders` to `inventory`. The diagram currently only shows runtime flow. Please update the diagram to distinguish the two relationships and keep the architecture test confirming the new dependency graph.

Or:

> The listener runs after the order creation transaction commits. The current API still returns a "stock reserved" status immediately after publishing the event, without evidence that the listener completed. Align the response status and add a test for listener failure before accepting the change.

## 9. Pre-Approval Design Checklist

### Docs

- [ ] Documentation accurately describes each module's responsibilities and boundaries.
- [ ] Dependency diagrams distinguish source code relationships from runtime event flows.
- [ ] Public APIs and Named Interfaces are documented accurately.
- [ ] The event catalog specifies meaning, owner, payload, and listeners.
- [ ] Examples, guides, and runbooks no longer describe legacy behavior.

### Tests

- [ ] `ApplicationModules.verify()` confirms valid module structure.
- [ ] Module tests cover changed behavior in the owning module.
- [ ] API or consumer tests verify contracts after the change.
- [ ] Event scenarios verify listeners and business outcomes.
- [ ] Tests exist for errors, rollbacks, duplicate handling, or recovery where relevant.

### Events

- [ ] Events accurately express a business fact and have a clear owner.
- [ ] Payloads are sufficient, stable, and do not expose internal implementations.
- [ ] Publication timing and transaction semantics are confirmed.
- [ ] Listeners, asynchrony, and processing order fit requirements.
- [ ] Duplicates, errors, and incomplete publications have clear handling.
- [ ] Payload changes are compatible with consumers and persisted data if applicable.

Only mark an item as passed when backed by concrete evidence, such as doc diffs, test results, or verified listener lists. A simple "looks good" is not enough to prove contracts remain intact.

## 10. Practice Exercise

Suppose the team is considering moving stock reservation from a synchronous call inside `orders` to an `OrderPlaced` event.

**Task A — Trace the Design**

1. Record the current API `orders` calls in `inventory`.
2. Identify relevant packages, Named Interfaces, and dependency rules.
3. Separately draw the source code dependency graph and runtime interaction flow of the proposed design.
4. List modules, listeners, and documents that could be impacted.

**Task B — Review Docs**

1. Rewrite the interaction description between `orders` and `inventory` under the event design.
2. Update diagrams to clearly show both relationship directions.
3. Add the definition of `OrderPlaced`, owner, payload, and listeners to event docs.
4. Explicitly state when the order creation API is permitted to report successful stock reservation.

**Task C — Review Tests**

1. Run architecture tests and record the dependency graph after the change.
2. Write tests for the stock reservation listener receiving `OrderPlaced`.
3. Write an event scenario verifying the `StockReserved` result.
4. Test scenarios where the listener fails and the event is reprocessed.
5. Verify the order creation API does not report reservation complete before the corresponding outcome arrives.

**Task D — Review Event Contract**

1. Identify the module owning `OrderPlaced` and explain why.
2. Evaluate payload fields and what data listeners genuinely need.
3. Determine event publication timing relative to transaction commit.
4. Describe handling for errors, duplicates, and incomplete publications.
5. Write a review decision: approve, request changes, or request more info; cite evidence for the decision.

## 11. Completion Criteria

- The reviewer identifies all altered module contracts and affected consumers.
- Documentation accurately reflects boundaries, source code dependencies, and event flows.
- Architecture tests and relevant behavioral tests protect the new design.
- Event contracts have clear ownership, payloads, publication timing, and error-handling rules.
- Changes across synchronous, asynchronous, and eventual consistency semantics are reflected in APIs and docs.
- Review decisions state clear evidence, remaining risks, and conditions required for completion.

A thorough design review lets the team see a change's impact across all module contracts. Documentation shows how the system is designed, tests guard which rules apply, and events define how modules coordinate as business processes unfold. When all three reflect one cohesive design, a modular monolith can keep evolving without losing boundaries or communication clarity between modules.
