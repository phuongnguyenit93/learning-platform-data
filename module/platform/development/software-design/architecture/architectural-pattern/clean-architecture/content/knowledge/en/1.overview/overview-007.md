# Suitable Scenarios, Initial Costs, and Limitations of Clean Architecture

Clean Architecture helps **separate business policies from UI, databases, and frameworks**. The goal of this separation is enabling technical parts to change with minimal impact on rules that carry long-term value for the system. However, those boundaries must be designed, wired, and tested; therefore, Clean Architecture is not the default choice for every project.

This lesson focuses on the decision question: **when are the benefits of changeability and testability large enough to outweigh the upfront design cost?** Learners will evaluate suitable scenarios, identify categories of cost, understand the model's limitations, and choose a practical scope of adoption.

## 1. Basis for Evaluating Suitability

Under the **Dependency Rule**, source-code dependencies must point toward inner policies: components containing business rules must not depend directly on controllers, ORMs, databases, UIs, or frameworks. Dependency relationships can be pictured as follows:

```mermaid
flowchart LR
    UI["HTTP / CLI / UI adapter"] --> UC["Use case"]
    DB["Database adapter"] --> PORT["Port / boundary defined by use case"]
    UC --> PORT
    UC --> ENTITY["Entity / business policy"]
    ROOT["Composition root"] -. "instantiates and wires" .-> UI
    ROOT -. "instantiates and wires" .-> DB
    ROOT -. "instantiates and wires" .-> UC
```

Solid arrows denote **source-code dependencies**. For instance, the use case may know the `OrderRepository` contract, not `PrismaOrderRepository`. Concrete adapters implement that contract; the **composition root** instantiates objects and wires dependencies at runtime. Dashed arrows in the diagram indicate wiring activity, not permission for business policies to import the composition root.

When evaluating whether to adopt this architecture, distinguish:

- **Business policies**: rules deciding what the system is permitted to do, such as refund conditions, credit limits, or fee calculation.
- **Implementation details**: receiving HTTP requests, calling payment SDKs, querying data, emitting notifications, using frameworks.
- **Rate of volatility**: which parts change frequently and which can remain stable across multiple development cycles.

Clean Architecture delivers the clearest benefit when **policies need to remain stable and independently testable**, while technical details or interaction channels are likely to change.

## 2. Suitable Scenarios

| Scenario | Why boundary separation adds value | Boundaries to emphasize |
| --- | --- | --- |
| Complex business logic with many exceptions, e.g., refund approval or insurance pricing | Rules need testing across many cases without relying on test databases or runtime environments | Entities, use cases, and data contracts |
| Long-lived product with continuously changing requirements | Reduces blast radius when adding rules or changing tech; eases regression control | Feature-aligned use cases and business test suites |
| Same business logic serves REST APIs, scheduled jobs, queues, or admin apps | Multiple entry points share one use case; avoids duplicating rules in each controller | Input boundaries and outer adapters |
| Need to integrate multiple providers or swap providers | Policy is not tied directly to partner SDKs, data formats, or auth mechanisms | Output ports and integration adapters |
| System requires fast, deterministic rule testing | Fake/in-memory adapters can test use-case decisions, while real adapters are tested separately | Ports, policy unit tests, and adapter integration tests |
| Large team with clear ownership per functional domain | Boundaries prevent arbitrary coupling and keep reviews focused in the right places | Feature modules, import rules, and composition root |

For example, an e-commerce system handling returns must check many conditions: days since delivery, product category, transaction status, customer tier, and approval workflow. If this logic lives directly inside HTTP controllers and ORM queries, adding a queue-based processing channel or changing persistence will force edits to business code in multiple places. Extracting a **return-approval use case** with storage and clock ports provides real practical value.

Conversely, benefits may be minimal if a service merely provides a few simple CRUD operations with no significant business rules. Adding many interfaces and indirection layers in that situation mostly increases reading, editing, and maintenance overhead.

### Questions to answer before choosing

1. **Are business rules independent of technology?** Can key decisions be described and tested without starting a web server or database?
2. **What changes frequently?** Rules, data sources, providers, access channels, or all of them? Does boundary separation isolate that specific axis of change?
3. **Do multiple execution flows share the same policy?** For instance, sharing fee calculation across an API, scheduled order processing, and an import job?
4. **How long is the system expected to be maintained?** Will future changes be frequent enough to pay back setup and structural maintenance costs?
5. **Can the team uphold the Dependency Rule?** Do members understand ports, adapters, composition roots, and how to test each boundary?
6. **Can you start with one high-change-risk feature?** A small scope validates the benefits before expanding across the system.

No single "yes" suffices to mandate Clean Architecture. Weigh **combined business complexity, likelihood of change, product lifespan, and team capability**.

## 3. When to Choose a Simpler Architecture

| Context | Often more sensible option | When to re-evaluate |
| --- | --- | --- |
| Prototype validating an idea, requirements changing rapidly | A simple feature-structured app, avoiding premature ports | When core rules stabilize and the product enters long-term development |
| Thin CRUD service, mainly validating input and calling the database | Controller–service–repository with clear responsibilities | When services gain many business branches or multiple execution channels |
| Small internal tool, short lifespan, few maintainers | Simple modules/layers, testing critical flows | When the tool becomes a long-lived system or gains many integrations |
| Code almost entirely tied to one technology, e.g., an SDK format converter | Encapsulate as a dedicated adapter or specialized module | When independent business policies emerge or another provider must be supported |
| Legacy system lacking tests, unclear rules and ownership | Add characterization tests and identify per-feature boundaries first | Once there is evidence of behaviors to preserve and suitable split points |

A single system can combine approaches: **features with critical rules** use use cases and ports, while simple CRUD features keep a leaner structure. The key is preventing outer simplicity from pulling critical business logic into backward dependencies on the framework.

## 4. Upfront Costs to Pay

Separating policy from infrastructure requires visible immediate work, while benefits usually appear during subsequent changes.

| Cost item | Practical work | Risk if applied mechanically |
| --- | --- | --- |
| Domain analysis | Identifying entities, invariants, use cases, and what truly constitutes policy | Naming classes after technical roles instead of business behavior |
| Boundary and port design | Defining inputs/outputs, data types, and required methods | Creating interfaces for every class even with no volatile boundary |
| Writing adapters | Converting between business models and HTTP, ORMs, SDKs, messages | Duplicating unnecessary DTOs, mappings, and conversion logic |
| Composition root | Configuring dependency injection, object lifecycles, and concrete implementations | Scattered instantiation, service locators, or hidden dependencies |
| Building tests | Unit tests for policies, integration tests for adapters, and key flow tests | Using only mocks and assuming the system integrates properly |
| Training and code review | Aligning on dependency direction, package/module layout, and review conventions | Teams interpreting ports/adapters differently, creating inconsistent structures |
| Boundary maintenance | Enforcing imports and propagating contract changes across layers | Allowing "shortcuts" that make business logic depend on ORMs or frameworks again |

**Upfront cost is not merely extra files.** Greater cost often lies in discovering real policies, choosing meaningful boundaries, and keeping them consistent. If the business is misunderstood or ports are placed poorly, the system can remain hard to change despite having `domain`, `application`, and `infrastructure` folders.

### Understanding the break-even point

Total lifecycle cost can be viewed as:

```text
Total cost ≈ initial design cost
           + modification cost across requirement changes
           + testing, bug-fixing, and operational cost
```

Clean Architecture usually **increases the upfront portion**, expecting to **reduce part of future change and testing costs**. That expectation materializes only when boundaries align with actual axes of change and the team genuinely follows the Dependency Rule. There is no universal savings ratio or class-count threshold across projects.

Illustrative example: a feature starting with one API and one persistence store can be built very quickly as a service calling the ORM directly. If later a background job, another provider, and multiple approval rules arrive, the team must spend effort untangling logic mixed with HTTP and the ORM. In a product where such changes are anticipated, establishing boundaries early can be cheaper than splitting them later. Yet if those changes never occur, multi-layer architecture adds cost without corresponding return.

## 5. Example: Added Cost in Exchange for Testability and Swappable Adapters

Consider an illustrative policy: allow return requests only when an order is **delivered** and within **14 × 24 hours** of delivery. This is a hypothetical rule for design illustration, not a policy for every store.

A tightly coupled implementation often places the ORM query, deadline check, and HTTP response in a single controller. Testing the rule requires preparing a database, request/response objects, and possibly real system time. When queue execution is needed later, decision logic gets copied.

With Clean Architecture, the use case accepts application-defined ports and imports neither HTTP nor ORM libraries:

```typescript
type Order = {
  id: string;
  status: "DELIVERED" | "RETURN_APPROVED" | "CANCELLED";
  deliveredAt: Date;
};

interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface Clock {
  now(): Date;
}

class ApproveReturn {
  constructor(
    private readonly orders: OrderRepository,
    private readonly clock: Clock
  ) {}

  async execute(orderId: string) {
    const order = await this.orders.findById(orderId);

    if (!order || order.status !== "DELIVERED") {
      return { approved: false, reason: "NOT_ELIGIBLE" };
    }

    const elapsedMs =
      this.clock.now().getTime() - order.deliveredAt.getTime();
    const returnWindowMs = 14 * 24 * 60 * 60 * 1000;

    if (elapsedMs < 0 || elapsedMs > returnWindowMs) {
      return { approved: false, reason: "OUT_OF_WINDOW" };
    }

    await this.orders.save({ ...order, status: "RETURN_APPROVED" });
    return { approved: true };
  }
}
```

**Extra pieces to build**: `OrderRepository`, `Clock`, real data-query adapter, real clock adapter, and the composition root injecting implementations into `ApproveReturn`. The HTTP controller turns input into `orderId`, invokes the use case, and maps the result to a status code. If a queue job is added, it can invoke the same use case via its contract.

**What is gained**: in-time, expired, ineligible status, and missing-order scenarios can all be tested with an in-memory repository and a fixed clock. Switching the ORM touches only the relevant adapter, provided contracts and business semantics stay compatible. Integration tests are still needed to confirm mappings, queries, and transactions work against the real database.

The example omits several production concerns: concurrent requests, transaction control, I/O errors, and "14 calendar days" versus "14 × 24 hours." Those issues are **not solved automatically** by adding interfaces. They require explicitly defined policies and execution mechanisms.

## 6. Limitations Clean Architecture Does Not Solve on Its Own

### 6.1. Separating dependencies does not simplify complex business logic

When a domain inherently has many rules, exceptions, or conflicting states, rearranging package structure does not automatically make policies easy to understand. The team still needs a fitting domain model, alignment with domain experts, and tests for key invariants.

Conversely, splitting every small action into `UseCase`, `Port`, and `Mapper` classes without clear purpose can make simple flows harder to trace.

### 6.2. Does not automatically guarantee performance or scalability

Every boundary may involve mappings and indirect calls. These costs are usually small compared to network or database queries, yet **should not be assumed negligible**: high-throughput, real-time, or query-intensive systems can be affected by layering choices.

Clean Architecture does not automatically fix N+1 queries, database locks, bad caching, external service latency, or poor algorithms. Measure performance along real flows. For reports or complex reads, you can use **specialized read models / query adapters** while keeping critical write policies inside; there is no need to force every read query through a behavior-rich entity model.

### 6.3. Does not automatically guarantee consistency and reliability

A use case calling two adapters does not automatically create an atomic transaction across a database and an external service. Systems must explicitly design transaction boundaries, idempotency, retries, outboxes, or compensating mechanisms where appropriate. Likewise, port separation does not replace access control, data security, observability, and incident operations.

Architectural boundaries clarify where decisions live, while **mechanisms guaranteeing runtime correctness** must still be built and verified.

### 6.4. Does not make technology swaps "free"

Ports can reduce coupling to a library, yet migrating a relational database to a document store can change querying capabilities, consistency, and data modeling. When semantic differences reach business policies, writing a new adapter alone is not enough.

Similarly, if a port exposes `PrismaClient`, `HttpRequest`, `JpaEntity`, or SQL syntax, the Dependency Rule might look satisfied at the folder level while technology isolation has already failed.

### 6.5. Does not create organizational or service boundaries by itself

A system following Clean Architecture can still be a **monolith**; splitting into microservices is not required. Conversely, having many microservices does not guarantee framework-independent policies. Deployment boundaries, data ownership, and inter-service communication are separate decisions requiring independent evaluation.

### 6.6. There is no single "correct" directory structure

Four conceptual rings do not mean every project must create four folders, an interface per class, or a DTO per step. What must be preserved are **source-code dependency direction and the boundary between policy and implementation detail**. Organize by feature if doing so helps readers find an entire use case more easily.

## 7. Common Misapplications

| Symptom | Consequence | Corrective adjustment |
| --- | --- | --- |
| Turning every class into an interface, even pure logic with no variants | Excessive pass-through layers, higher reading and editing cost | Create ports only at boundaries needing dependency inversion or substitution/testing |
| Use case returns HTTP responses or imports ORM entities | Rules depend on transport and persistence again | Use fitting DTOs/boundaries in application; map HTTP/ORM in adapters |
| Building one giant generic repository for all domains | Port mirrors generic data operations instead of expressing use-case needs | Design methods around usage intent and domain boundaries |
| Testing use cases only with mocks while skipping real adapters | Contracts look fine, yet queries, mappings, or transactions may fail | Combine policy unit tests with adapter integration/contract tests |
| Migrating an entire legacy system to the new structure in one big bang | Huge change scope; hard to tell architectural issues from business regressions | Extract incrementally by high-value features while keeping existing behavior tests |
| Tying use cases to a dependency injection container | Hard to test and hard to switch frameworks | Use constructor injection or framework-agnostic wiring in the core |
| Extracting use cases yet duplicating rules in controllers, jobs, and listeners | Multiple sources of truth; policy updates easily missed | Centralize business decisions; adapters only translate protocols and dispatch inputs |

Not all duplication should be eliminated: some validation belongs to input transport protocols, while some is a **business invariant** that must hold whether requests arrive from HTTP, CLI, or queues. Placing responsibility in the right place matters more than pursuing "zero duplicated lines."

## 8. Incremental Adoption Path with Verifiable Value

A low-risk approach is starting with one **vertical slice** that has substantial rules and frequent changes, such as "approve return":

1. **Select a concrete feature and record current pain points.** For example: adding a new order-entry channel forced editing the same rule in two controllers; unit tests required a database connection.
2. **Capture business cases and test existing behavior.** For legacy systems, add characterization tests before refactoring to preserve correct outputs.
3. **Define independent policy.** Extract entities or pure business functions and an orchestrating use case; define inputs, outputs, and key invariants.
4. **Create minimal ports at infrastructure touchpoints.** Write adapters for current infrastructure to implement the ports, move wiring to the composition root, and keep controllers thin.
5. **Test at the right layers.** Unit tests for policy branches, integration tests for adapters, and selected end-to-end tests for critical user flows; check import directions for reverse dependencies.
6. **Evaluate after real changes.** Compare readability, number of files touched, test execution time, and regressions. Expand this organization to other features only when evidence shows net benefit.

In active projects, the last step is crucial: finishing a "folder move" does not prove a better architecture. Stopping at a **hybrid** model is completely valid if remaining features stay simple and low-churn.

## 9. Practical Decision Matrix

| Observed context | Suggested approach | What to verify |
| --- | --- | --- |
| Complex business rules, multiple integrations, and many expected changes | Apply Clean Architecture clearly to core domains: entities, use cases, ports, adapters, composition root | Do boundaries genuinely shield policies from technical details? |
| A few critical business flows, the rest mostly CRUD | Apply selectively to critical flows; use lean modules/layers for simple parts | Do features have clear responsibilities without duplicating policy? |
| Small feature, few rules, short product timeline | Favor simple organization, keeping code readable and testable | Are there signs of growing complexity, channels, or product lifespan? |
| Legacy system hard to test and tightly coupled to a framework | Extract flow by flow after adding behavior-protecting tests | Are regressions and incremental migration costs under control? |

**Selection principle:** add a boundary only when it protects an important policy, isolates a volatile dependency, or unlocks valuable testability. If an abstraction serves none of these goals, consider removing or deferring it.

## 10. Self-Check

1. Why can a small CRUD application incur higher total cost when applying full Clean Architecture from day one?
2. If a use case does not import the ORM, yet an output port returns ORM-specific objects, has the boundary truly isolated the database? Why?
3. When switching payment providers, which parts should typically change? Are there situations where business policies must also change?
4. Do use-case unit tests running without a database prove transactions and retries work in production? What additional tests are needed?
5. In a legacy system where multiple controllers duplicate the same rule, which feature would you extract first, and what indicators would you check to confirm benefit?

**Conclusion:** Clean Architecture is an investment in **controlled changeability**. That investment makes the most sense when business policies are important enough, long-lived, or shared across multiple interaction channels, while databases, UIs, and frameworks are changeable details. Applying it properly means honoring the Dependency Rule, designing ports/adapters around real needs, wiring dependencies at the composition root, and testing both policies and infrastructure. Limits around performance, transactions, correctness, and team capacity must still be addressed as separate engineering decisions.
