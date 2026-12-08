# Evaluating Design Using Change Scenarios and Actual Dependency Graphs

A pretty architecture diagram is not enough to prove a system is well-layered. Design only reveals its quality when change requests arrive: modifying an API contract, adding a communication channel, changing a business rule, or switching database engines. A good design keeps changes focused in the components that own those responsibilities; a weak design causes changes to ripple across many unrelated layers.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software using a layered architecture — a design can be evaluated by combining **concrete change scenarios** with **dependency graphs extracted from actual source code and configuration**. Scenarios state what the system needs to change; graphs reveal which components depend on one another and how far a change can spread. This evaluation method helps uncover reversed dependencies, cycles, bypassed layers, overloaded central classes, and gaps between intended architecture and existing architecture.

## 1. Why Look at Both Change Scenarios and Dependency Graphs?

A design can have packages named `presentation`, `application`, `domain`, and `infrastructure` and still fail to preserve boundaries. For example, `domain` might import a JPA entity; a controller might query a repository directly; a business service might call an HTTP client outright. Package names reflect intent, whereas imports, calls, configurations, and data bindings reveal how the system is actually wired.

Conversely, a clean-looking dependency graph does not guarantee the design handles changes well. If a single class handles multiple unrelated policies, the graph may be acyclic, yet changing one policy still forces modifying multiple branches within the same class. Therefore, design questions must be asked in the context of real change requirements.

| Evaluation Tool | Question Answered | Evidence to Inspect |
|---|---|---|
| Change scenario | When requirement X arises, which components must change and which should stay stable? | Business requirements, API contracts, rules, design decisions, and change history if available. |
| Dependency graph | Which components reference, call, or require which other components? | Imports/type references, module dependencies, calls, DI configuration, schemas, and runtime communication. |
| Architecture tests | Are dependency rules enforced automatically? | ArchUnit, module/build checks, CI rules. |
| Scenario-based tests | Does behavior change within the intended scope when applying the requirement? | Unit, integration, contract tests, and build results. |

Scenarios evaluate adaptability; graphs explain structural causes. Combining both perspectives avoids drawing conclusions solely from package counts, class counts, or a self-drawn diagram.

## 2. Constructing Verifiable Change Scenarios

A good scenario describes a change concrete enough to trace through source code. Avoid overly broad statements like "the system should be extensible" or "the database might change." Explicitly state the actor, the change, the invariant rules, and the expected outcome.

Examples:

- The order placement API renames the JSON field `items` to `lines`, while order placement semantics remain unchanged.
- The business changes the discount policy for member customers.
- The system adds a CLI for staff to create orders via the same use case.
- PostgreSQL is replaced with another DBMS, while order creation rules remain unchanged.
- A message consumer receives order placement requests from a partner system.
- The use case must also write an audit record whenever an order status changes.

For each scenario, record four items:

1. **Point of change:** which requirement or decision is changing?
2. **Components expected to change:** where that contract, rule, or technical detail is owned.
3. **Components expected to stay stable:** layers or channels with no business reason to change.
4. **Acceptance evidence:** which tests, contracts, or observations prove the change stayed properly bounded?

The table below gives examples for a layered ordering application:

| Scenario | Components Expected to Change | Components Expected to Stay Stable |
|---|---|---|
| Rename JSON field in API | Request DTO, mapper or controller, API contract tests | `Order` domain and pricing policy |
| Change discount policy | Domain policy/value object and business tests | REST controller, JPA mapping |
| Add CLI for placing orders | CLI adapter and adapter tests | `PlaceOrderUseCase`, domain, and repository contract if business goal is unchanged |
| Change database engine | Persistence adapter, mapping, migration, and integration tests | Domain model and use case contracts |
| Add message consumer | Message adapter, schema/message contract, and consumer tests | Shared order placement rules |
| Write audit in use case | Audit port/contract and relevant orchestration | HTTP contract if response does not change |

These are initial expectations, not rigid rules. A policy change may entail schema changes if new data must be stored; switching databases may force adjusting a data type if the domain already depended on a vendor-specific type. What matters is being able to explain where each change spreads and why.

## 3. Reading Actual Dependency Graphs

A dependency graph represents components as nodes and dependency relationships as edges. Nodes can be classes, packages, modules, or deployment units. Edges can represent a class importing another's type, a module declaring a dependency on another module, one component calling another's API, or a runtime service sending a request to another service.

Clarify which edge type is being inspected. There are at least three distinct views:

- **Source-code / compile-time dependencies:** one class uses another class's types, interfaces, or annotations; one module declares a dependency on another module.
- **Runtime call flow:** a request flows from controller through use case to repository adapter and database. Dependency injection may cause the implementation class to be selected at runtime.
- **Operational / integration dependencies:** the application requires a database, message broker, environment variables, message schemas, external services, or network permissions.

Do not mix these edge types into one unlabeled diagram. For example, runtime call flow may show the application calling a repository interface that dispatches to a JPA adapter at runtime. However, source-code dependency direction may show the adapter importing the interface defined by application. The two diagrams answer different questions.

### Source-Code Dependency Graph of a Layered Application

Suppose an application has these packages:

~~~text
com.example.shop
├── presentation
├── application
├── domain
└── infrastructure
    └── persistence
~~~

A dependency structure might be organized as follows:

~~~mermaid
flowchart BT
    Domain["Domain<br/>Order, Money, policy"]
    Application["Application<br/>Use cases, ports"]
    Presentation["Presentation<br/>REST, CLI adapters"]
    Infrastructure["Infrastructure<br/>JPA, HTTP, broker adapters"]

    Application --> Domain
    Presentation --> Application
    Infrastructure --> Application
    Infrastructure --> Domain
~~~

This diagram describes **source-code dependencies** pointing from the user of a type/contract toward the referenced target. Application can define the `OrderRepository` interface; infrastructure implements that interface. Domain does not need to import Spring Web or JPA. Depending on organization, some ports may reside in the `domain` or `application` package; what matters is that contracts are owned by the inner part needing them, while technical adapters depend on those contracts.

At runtime, the execution flow can look different:

~~~mermaid
flowchart LR
    Request["HTTP request"] --> Controller["OrderController"]
    Controller --> UseCase["PlaceOrderUseCase"]
    UseCase --> Service["PlaceOrderService"]
    Service --> Domain["Order.place(...)"]
    Service --> Port["OrderRepository"]
    Port -.runtime implementation.-> Adapter["JpaOrderRepositoryAdapter"]
    Adapter --> Database[("PostgreSQL")]
~~~

The controller calls the use case; the service calls the repository interface; Spring injects the JPA adapter to execute persistence operations. The dashed edge indicates runtime implementation of the contract, not that application needs to import the `JpaOrderRepositoryAdapter` class.

## 4. Extracting Graphs from Source Code Instead of Trusting Diagrams Alone

Diagrams in architecture docs usually express intent. To evaluate reality, cross-check against source code, build configuration, and wiring.

Several sources of evidence:

- **Imports and type references:** inspect cross-package imports, field/constructor types, annotations, and return types.
- **Build dependencies:** inspect dependencies between Gradle/Maven modules; which module pulls frameworks or adapters into which module.
- **Static bytecode dependencies:** tools like `jdeps` can reveal which packages/modules reference which classes in compiled bytecode.
- **Dependency injection:** inspect Spring configuration, `ComponentScan`, `@Bean`, profiles, and qualifiers to see which implementation gets wired into each port.
- **Runtime calls and network:** use traces, logs, or request inspection to see which service actually calls which service.
- **Storage/schema:** inspect repositories, migrations, SQL, ORM mappings, and database views/triggers if they create data dependencies.
- **Message/API contracts:** inspect event schemas, topics, endpoints, API versions, and consumers depending on those structures.

For example, Gradle's dependency tree can reveal that the `application` module depends on the `infrastructure` module. That is evidence worth investigating if the goal is for `application` to depend only on inner contracts. A package graph might show `domain` importing `org.springframework.web`; a runtime trace might show a controller calling an external service directly instead of going through a use case.

No single tool sees the entire system. `jdeps` primarily analyzes static references in bytecode and misses dependencies created via reflection, bean names in configuration, dynamic SQL queries, environment variables, or network communication. Combine multiple sources and verify with tests or runtime observation.

## 5. Evaluating a Scenario by Walking the Graph

Consider the scenario: replacing PostgreSQL with another database management system while keeping order placement business logic unchanged.

Evaluation process:

1. Identify that the change point is storage technology and schema, not the meaning of `Order`.
2. Find all edges from `domain`/`application` to PostgreSQL-, Hibernate-, or Spring Data-specific types.
3. Locate relevant adapters, mappings, native SQL queries, migrations, and datasource configurations.
4. Determine what must change for a new adapter to implement the same repository contract.
5. Run domain/application tests to prove rules did not change; run repository integration tests on the new engine to prove the adapter works.
6. Record any unexpected dependencies—for instance, `domain` using `PGobject`, PostgreSQL SQL, or JSONB data types directly.

If switching databases forces modifying `Order`, `Money`, and `PlaceOrderService` solely because they import vendor types, persistence details have leaked inward. If only adapters, mappings, and migrations need to change, the persistence boundary is working as expected.

Another scenario: adding a CLI to create orders. Trace where order placement rules currently live. If the controller contains product loading, price calculation, and order confirmation, the CLI will have to duplicate that logic or call the controller internally. That signals the use case has not been placed in the application layer. If both the controller and CLI can translate input into `PlaceOrderCommand` and call the same `PlaceOrderUseCase`, business logic can be reused.

## 6. Warning Signals in Dependency Graphs

Several structural patterns are typically worth examining:

| Signal | What Might Be Happening | Evaluation Question |
|---|---|---|
| Cycles between packages/modules | Two responsibility groups need to know each other, hard to build/test independently. | Can the shared contract move to its rightful owner or responsibilities be separated? |
| Domain depends on presentation/infrastructure | Business rules are tied to protocols or technologies. | Can dependencies be turned into pure domain interfaces/types? |
| Application imports concrete JPA/HTTP implementations | Use cases are hard to swap adapters for and hard to test in isolation. | Can application depend on a port while the adapter implements it? |
| Presentation calls repositories directly | Skips orchestration, permissions, transactions, or shared rules. | Is this genuinely an allowed simple read query, or does it need a use case? |
| One class has excessive fan-in/fan-out | Class may be a central dependency bottleneck or hold too many responsibilities. | Do its dependencies belong to a single reason to change? |
| Many adapters depend directly on one concrete inner class | Hard to evolve contracts and may leak implementation details. | Is a more stable interface/port needed? |
| Runtime dependencies lack clear timeouts/retries | A failing tier can drag down other tiers. | Is behavior defined for timeouts, errors, and indeterminate outcomes? |

Not every direct edge is a bug. A small CRUD application may allow presentation to call a simple query service if that is an intentional decision. A domain module may also depend on a helpful pure Java library. Evaluation must be grounded in change risk, coupling degree, and system requirements, rather than mechanically enforcing a single textbook diagram.

### Dependency Cycles

Suppose:

~~~mermaid
flowchart LR
    A["application"] --> D["domain"]
    D --> I["infrastructure"]
    I --> A
~~~

This cycle makes the three packages hard to change independently. For instance, `domain` imports a repository implementation in `infrastructure`, while `infrastructure` implements an interface from `application`. Determine which side owns the contract and move concrete references out of `domain`. If `domain` needs load/save capabilities, define the port in `domain` or `application` depending on language and ownership; the infrastructure adapter implements that port.

Cycles in a package graph can also come from a misplaced utility class. Do not merely delete an edge to make the diagram look pretty; identify the reason for the dependency and move responsibilities or contracts to a sensible location.

## 7. Using Fan-In, Fan-Out, and Change Concentration as Signals

- **Fan-in** is the number of components depending on a component. High fan-in can indicate a valuable shared contract, but also means changing that component has a wide impact radius.
- **Fan-out** is the number of components a component depends on. High fan-out can indicate a class orchestrating too many details or a module knowing too much about other parts.
- **Dependency cycles** show groups of components that cannot be ordered into a clear dependency hierarchy and are usually hard to separate during build/testing.
- **Change concentration** indicates how many classes, packages, or modules a requirement typically modifies. If a policy change forces edits to controllers, ORM entities, mappers, and multiple adapters, a boundary may be misplaced.

Do not apply a universal fan-in/fan-out threshold to every project. A domain interface used by many adapters can have high fan-in yet remain stable. A facade class with high fan-out can be an intentional orchestration point. Numbers are merely prompts for questions, to be combined with change scenarios and edit history.

A helpful practice is recording per scenario: how many packages needed edits, how many modules were affected, which tests needed updates, and which external contracts changed. Across multiple changes, the team can see which boundaries routinely cause edit propagation.

## 8. Turning Architecture Rules into Automated Tests

Once the intended dependency direction is agreed upon, turn critical rules into tests to prevent new violations. ArchUnit enables package dependency checks in Java.

Example: domain must not depend on presentation or infrastructure; application must not depend directly on infrastructure:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule domainDoesNotDependOnOuterLayers =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..presentation..",
                "..infrastructure.."
            );

    @ArchTest
    static final ArchRule applicationDoesNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");
}
~~~

These rules assume actual packages match the corresponding structure and test sources include the ArchUnit dependency. Additional rules can be added for adapters, controllers, or other modules according to the project's architecture. Adjust package patterns accurately; rules that are too broad or too narrow can produce false results.

ArchUnit checks source-code/bytecode dependencies at the level it supports. It does not prove that HTTP client timeouts are configured properly, which beans are selected in production, that message schemas are compatible, or that services can deploy independently. Those require configuration tests, contract tests, integration tests, and runtime observation.

Module dependencies can be checked in Gradle/Maven builds and enforced in CI. The goal is catching dependency-direction violations as soon as a change happens, rather than waiting until a major refactor or deployment.

## 9. Evaluating Data Structures and External Contracts as Well

Class/package graphs do not capture all dependencies created by data and contracts. For example:

- Domain uses an enum whose declaration order matches an ordinal column in the database; reordering enum values can alter the meaning of existing data.
- API responses return JPA entities directly; changing relationships or lazy loading can change external contracts.
- A message consumer depends on field names or semantics of events emitted by another service.
- Multiple services write to the same table; schema changes can force coordinated deployments.
- A reporting query depends on database views or stored procedures that the application team does not see in class graphs.

During review, also ask who owns schemas and contracts, which versions are in use, how backward-compatible changes work, and whether deployments can roll out incrementally. These dependencies may not appear in import graphs yet still determine blast radius.

## 10. Template for Recording Review Findings

An evaluation can be recorded concisely using the following template:

| Item | Content to Record |
|---|---|
| Scenario | Example: switch database while preserving order placement behavior. |
| Expected outcome | Only persistence adapters, mappings, migrations, and integration tests should change. |
| Observed graph | Application imports JPA repository implementations; domain references Hibernate types. |
| Deviation | Persistence contracts and ORM types have leaked into inner layers. |
| Impact | Switching databases forces edits to use cases and domain, increasing testing cost. |
| Adjustment direction | Define ports in application/domain; infrastructure adapter implements them; mapper converts domain to persistence entities. |
| Post-fix evidence | ArchUnit rules pass, domain/application tests stay unchanged, repository integration tests pass on the target engine. |

Evaluations should distinguish observed facts from assumptions. For example, "application imports `JpaRepository`" is concrete evidence; "this will cause all database changes to spread to domain" is an assessment to verify against actual scenarios and structure. If a boundary is intentionally relaxed to simplify CRUD, record the rationale, scope, and conditions for revisiting it.

## 11. Design Review Process Using Changes and Graphs

When reviewing a layered application, follow this sequence:

1. **Pick several likely change scenarios.** Include API changes, business policy changes, communication channels, storage technologies, and external integrations.
2. **State the expected scope of change beforehand.** Which components should change, which should stay stable, and why?
3. **Collect the actual dependency graph.** Combine imports/type references, module dependencies, DI wiring, runtime traces, and data contracts.
4. **Trace propagation paths.** From the point of change, walk edges to identify classes/modules needing edits and hidden dependencies.
5. **Look for structural signals.** Check for cycles, reversed dependencies, bypassed layers, abnormal fan-in/fan-out, and classes with multiple reasons to change.
6. **Cross-check with tests.** Identify which tests prove domain, application, adapters, and external contracts remain valid.
7. **Propose the smallest useful adjustment.** Move ports, split mappers, consolidate responsibilities, or introduce adapters when doing so demonstrably reduces change propagation.
8. **Automate critical rules.** Use ArchUnit, build rules, or contract tests to guard boundaries in CI.
9. **Re-evaluate with the same scenarios.** Verify the number of affected components and remaining risks after the change.

A good layered design is not judged merely by having the right packages or matching a reference diagram. Check which parts a concrete requirement changes, then use the actual dependency graph to explain why changes reach those parts. When boundaries align with reasons to change, dependencies have clear direction, and rules are automatically tested, the system becomes easier to maintain without formalistic layer or module splitting.
