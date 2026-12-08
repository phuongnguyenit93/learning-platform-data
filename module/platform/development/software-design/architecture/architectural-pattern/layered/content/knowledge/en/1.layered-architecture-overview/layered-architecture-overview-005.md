# Distinguishing Logical Layers, Source-Code Modules, and Physical Deployment Tiers

This lesson belongs to the **Layered Architecture Overview** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **Learning to Organize Software with Layered Architecture** curriculum. A system can be described using multiple layers, divided into multiple source-code modules, and deployed across multiple runtime environments. These three divisions solve three different problems. If we call all of them "layer" or "tier," we can easily design wrong boundaries, introduce unnecessary dependencies, or deploy more complexly than required.

After this lesson, you will be able to explain how a logical layer differs from a source-code module and a deployment tier; read a Java/Spring project structure without confusing packages with servers; and trace a request's path from the UI to the database across all three perspectives.

## 1. Three Perspectives, Three Kinds of Boundaries

### Logical Layer: What Is the Software Responsible For?

A **logical layer** is a way of dividing a system by responsibility and level of abstraction in design. Layers help determine which part receives interactions, which part orchestrates use cases, which part holds business rules, and which part communicates with external systems.

A common way to organize this is:

- **Presentation:** receives and displays data via HTTP, web UI, mobile app, or CLI.
- **Application:** orchestrates a use case, checks use-case-level authorization, opens transactions, and calls necessary components.
- **Domain:** represents core concepts, state, invariants, and business rules.
- **Data access / infrastructure:** reads and writes databases, calls external APIs, sends messages, or integrates with technical libraries and services.

This is a useful way to partition responsibilities, not a mandate that every application must have exactly four layers. Small applications can merge application responsibilities with domain or keep data access in the same source-code module. Other systems might separate additional integration, UI, or service layers. What matters is that responsibilities and dependency rules are clearly understood.

A logical layer is primarily a design concept. It can be expressed through packages, modules, classes, or team conventions. A layer by itself does not require its own process, container, or server.

### Source-Code Module: How Is Code Organized and Dependent?

A **source-code module** is a unit of code organization and dependency relationships during development, compilation, testing, or packaging. In Java, the word "module" can be used at several levels:

- A **Package** like `com.example.order.application` is a namespace for grouping Java types. Packages help with naming and organizing code, though by themselves they are not necessarily an independent build unit.
- A **Maven module or Gradle project** can have its own build configuration, dependencies, and outputs such as a JAR. This is usually a clearer boundary for controlling dependencies and builds.
- A **JPMS module** is a Java Platform Module System module, typically declared via `module-info.java`, which can specify which packages are exported and which modules are required.

In this lesson, "source-code module" refers generally to a code-organization unit; when precision is needed, explicitly call it a package, Gradle/Maven module, or JPMS module. One module can contain one or more logical layers. Conversely, one logical layer can span multiple source-code modules.

For example, a project can place `OrderController`, `PlaceOrderService`, `Order`, and `JpaOrderRepositoryAdapter` in the same Gradle module but in different packages. A larger project can split `orders-domain`, `orders-application`, `orders-adapters`, and `orders-boot` into separate Gradle modules. Both approaches can preserve the exact same logical separation of responsibilities.

### Deployment Tier: Where Do Components Run and How Are They Operated?

A **deployment tier** (sometimes called a physical tier) is a deployment and operational boundary of the system. A tier typically corresponds to a runtime environment that can be configured, secured, scaled, or released independently, such as a user's browser, an application process, a container, a database server, or a service cluster. In strict usage, "physical tier" often emphasizes infrastructure or network separation; two processes on the same machine may be two separate deployment units yet not necessarily be considered two physical tiers in every diagram.

Tiers answer questions such as: which machine or cluster does a component run on, what protocol does it communicate over, can it scale independently, where do network and security boundaries lie, and when one component goes down, what else is affected?

A familiar example is a web application with a browser, a Spring Boot server, and PostgreSQL. The browser sends HTTP to the application; the application uses JDBC or a corresponding driver to talk to the database. This can be described as three deployment tiers: client, application, and database. Within the application tier, multiple logical layers can still run together inside a single Spring Boot process.

## 2. Direct Comparison

| Perspective | Boundary Used to Divide | Primary Question | Example in Java |
|---|---|---|---|
| Logical layer | Responsibility and abstraction level | What task does this component perform? | Presentation, application, domain, data access |
| Source-code module | Code organization and build/compile dependencies | Which code is grouped together and allowed to depend on which code? | Package `order.domain`, Gradle module `orders-domain`, JPMS module |
| Deployment tier | Runtime environment and operational boundary | Where does the component run and across what boundary does it communicate? | Browser, Spring Boot process, PostgreSQL server |

The three perspectives can relate to one another, but they are not identical. Logical layers are a responsibility model; source-code modules are a way of organizing and controlling code; deployment tiers are how components are distributed at runtime. Placing a component in a separate package does not make it a separate tier. Building a JAR separately does not automatically mean it is deployed as a separate service.

## 3. Tracing a Request in a Java/Spring Application

Suppose a user places an order through a web application. From a logical perspective, the request may pass through the following responsibilities:

1. `OrderController` in the presentation layer receives the HTTP request, translates input data into a use-case call, and returns an HTTP response.
2. `PlaceOrderService` in the application layer orchestrates the use case: verifies needed information, invokes business rules, saves the order, and produces a result.
3. `Order` and related domain objects in the domain layer enforce rules such as positive quantities, confirming an order only when conditions are met, or calculating totals under business policy.
4. A persistence port such as `OrderRepository` describes operations needed by the use case or domain. Where the interface is declared depends on organization; in a ports-and-adapters design, the interface usually lives on the inside.
5. `JpaOrderRepositoryAdapter` in the infrastructure/data access layer implements persistence operations using Spring Data JPA or JDBC.
6. PostgreSQL executes queries and stores data.

This flow describes **logical responsibilities** and the path taken when handling a request. It does not mean each step must run on its own server.

```mermaid
flowchart LR
    Client[Browser or mobile app]
    subgraph AppTier["Application tier: single Spring Boot process"]
        Controller["Presentation\nOrderController"]
        UseCase["Application\nPlaceOrderService"]
        Domain["Domain\nOrder and business rules"]
        Port["Persistence port\nOrderRepository"]
        Adapter["Infrastructure / data access\nJpaOrderRepositoryAdapter"]
        Controller --> UseCase
        UseCase --> Domain
        UseCase --> Port
        Adapter -. "implements port" .-> Port
    end
    Client -- "HTTP" --> Controller
    subgraph DataTier["Data tier"]
        Database[(PostgreSQL)]
    end
    Adapter --> Database
```

In a common deployment example, `OrderController`, `PlaceOrderService`, `Order`, `OrderRepository`, and `JpaOrderRepositoryAdapter` are all packaged into the Spring Boot application and run inside the same JVM. PostgreSQL runs in a separate database service or server. Including the user's browser, we can describe three deployment tiers: client, application, and database. Within the application tier, there are multiple logical layers.

A corresponding source-code layout could be:

```text
orders-app/
└── src/main/java/com/example/orders/
    ├── presentation/
    │   └── OrderController.java
    ├── application/
    │   └── PlaceOrderService.java
    ├── domain/
    │   ├── Order.java
    │   └── OrderRepository.java
    └── infrastructure/
        └── JpaOrderRepositoryAdapter.java
```

In this layout, subdirectories typically map to Java packages; all code can still belong to a single `orders-app` Gradle module. During build, Gradle produces a standalone runnable Spring Boot application. Packages help readers recognize responsibilities, without creating additional processes or tiers.

For projects needing stricter dependency control, we can split into Gradle modules:

```text
orders/
├── orders-domain/
├── orders-application/
├── orders-adapters/
└── orders-boot/
```

For example, `orders-application` depends on `orders-domain`; `orders-adapters` provides adapters implementing the required ports; `orders-boot` wires components together and configures Spring. This modular split lets the build catch some unwanted dependencies and makes code boundaries sharper. However, if `orders-boot` packages these modules into one application running on one JVM, they still belong to the same application tier when deployed. Having multiple JARs or multiple Gradle modules does not automatically create multiple tiers.

## 4. Common Mapping Patterns

There is no one-to-one mapping rule between logical layers, source-code modules, and deployment tiers. Some valid configurations:

| Organization Style | Logical Layers | Source-Code Modules | Deployment Tiers |
|---|---|---|---|
| Small application | Multiple logical responsibilities distinguished by classes or packages | One Maven/Gradle module | One backend application; database can be a separate tier; client can be another tier |
| Modular monolith | Logical layers have clear responsibility boundaries | Multiple domain/application/adapter modules assembled into one application | One backend deployment unit, plus client or database tiers if present |
| Distributed system | Each service may contain its own presentation/API, application, domain, and infrastructure | Multiple modules and projects per service or shared libraries | Multiple services/processes/containers, usually communicating over a network, plus data tiers |

### One Logical Layer Can Span Multiple Modules

Suppose the domain layer has multiple business subdomains and the development team wants independent dependency management. They might split `billing-domain`, `inventory-domain`, and `shipping-domain` into different modules. All three remain business logic, even though they reside in three source-code units. Splitting modules should be driven by dependency boundaries, ownership, or build needs, not simply a desire for more folders.

### One Source-Code Module Can Contain Multiple Logical Layers

In a small application, a single Gradle module can contain controllers, application services, domain objects, and repository adapters. That does not eliminate the ability to distinguish responsibilities. The team can still enforce that controllers contain no business rules, domain does not depend on Spring MVC, and database access goes through adapters.

### One Deployment Tier Can Contain Multiple Logical Layers and Modules

This is the common case for a modular monolith. The application is divided into multiple modules to manage code, yet packaged and released as a single unit. At runtime, the modules can reside together in one JVM. Module boundaries are code boundaries; the application tier is the deployment boundary.

### A Logical Layer Is Not Necessarily a Tier

There is no need to deploy presentation, application, domain, and data access separately onto four servers. Splitting each layer into a service prematurely turns in-process calls into network calls, introducing latency, connection failures, inter-service authentication, retries, observability overhead, and distributed transaction management. Deployment boundaries should only be introduced when operational or organizational reasons are clear enough.

## 5. Distinguishing "Layered" and "Three-Tier" in Architecture Documentation

Documentation and tooling sometimes use *layer* and *tier* inconsistently. The phrase "three-tier architecture" typically refers to a deployment model consisting of a presentation tier, an application tier, and a data tier. Meanwhile, "three-layer architecture" can refer to three logical layers inside source code. The two models may have the same count of elements, but that is merely one specific mapping.

When reading or writing documentation, check what a diagram is describing:

- If the boxes are controller, service, domain model, and repository, the diagram is usually discussing logical responsibilities or structure.
- If the boxes are packages, Maven/Gradle projects, or JARs, the diagram is discussing code organization and builds.
- If the boxes are browser, application server, container, database server, or cloud service, the diagram is discussing deployment and operations.

Do not conclude the number of tiers solely from the number of packages or modules. Nor conclude the number of logical layers solely from the number of servers. If a diagram uses a generic label without clarifying the perspective, add labels such as "logical layer," "source-code module," or "deployment tier."

## 6. Module Boundaries, Dependency Direction, and Layering Styles

The three perspectives are distinct yet must work together. Logical layers describe responsibilities; dependency rules state which layer's code may know about which other layer; source-code modules can use the build system or language mechanisms to enforce part of those rules. Deployment tiers, on the other hand, determine whether components communicate via in-process calls or over a network.

For example, if a team chooses *closed layering*, a layer only calls the adjacent layer according to established rules. Controllers call application services; application services call domain and persistence ports. Controllers do not access repositories directly if architectural rules disallow it. With *open layering*, some layers may be allowed to use lower layers without passing through every intermediate layer. This is a choice about logical dependency paths, not a decision about the number of modules or servers.

Dependency direction is also not synonymous with runtime data flow direction. For instance, a database adapter may depend on the `OrderRepository` interface defined inside, while at runtime the application service calls the interface and Spring provides the adapter implementation. This keeps code dependencies pointing toward business policies; it does not require the adapter to run in a separate tier.

A module can help enforce boundaries by omitting dependencies on forbidden modules. However, simply creating a separate `domain` module does not guarantee domain is free of infrastructure dependencies; actual dependencies and build configuration must be inspected. Similarly, placing two components in two containers does not automatically produce good logical layering: their responsibilities and communication protocols still must be designed.

## 7. Which Boundary to Choose and When?

Start from the problem you need to solve:

| Need | Boundary to Consider | Benefit | Cost to Weigh |
|---|---|---|---|
| Clarify responsibilities, reduce mixing UI with business logic | Logical layer | Easier to understand, change, and test by responsibility | Requires clear conventions to avoid meaningless pass-through layers |
| Prevent unwanted dependencies, split ownership, or enable independent builds | Source-code module | Enforces dependencies, increases development independence | More complex build config, versioning, and project structure |
| Scale load, isolate security, or release/operate independently | Deployment tier | Independently scalable, access-restricted, and fault-isolated per unit | Network communication, latency, observability, and distributed error handling |

For example, if the problem is that controllers contain too many business rules, separate logical responsibilities and move the rules into appropriate components. If multiple teams repeatedly violate dependency boundaries during edits, consider splitting build modules and adding dependency rules. If image processing needs to scale independently of the orders API, or data needs to reside in a private network, only then consider a separate deployment unit.

Do not split tiers just because a diagram has many logical layers. In-JVM calls are usually simpler and faster than network calls; a modular monolith can be a sound long-term choice. Conversely, do not keep everything in one process when security, scalability, availability, or release-lifecycle requirements genuinely demand isolation. Decisions should be grounded in load, risk, operational capacity, and cost of change.

## 8. Common Confusions to Avoid

1. **"Four packages means four tiers."** Packages are a way of grouping code; tiers are deployment boundaries. Four packages can live inside one JAR and one JVM.
2. **"Every Gradle module is a service."** A Gradle module is a build unit. Multiple modules can be assembled into a single application.
3. **"A repository is the database tier."** A repository or repository adapter is a code component belonging to the data access responsibility. The database server is the storage system that may be deployed on its own tier.
4. **"Every logical layer must have its own server."** There is no such requirement. Multiple layers commonly run together inside one application process.
5. **"Three logical layers always correspond to three deployment tiers."** Counts and mappings depend on topology. Describe each perspective explicitly rather than inferring one from another.
6. **"Splitting modules is enough for a sound architecture."** Modules only provide a mechanism for organization and dependency control. Responsibilities, dependency direction, and communication still need to be designed and verified.

## 9. Self-Check on Reading an Architecture

Given a system consisting of a browser, a Spring Boot application, and PostgreSQL; inside the application there are `web`, `application`, `domain`, and `persistence` packages; the entire backend is built as one Gradle module and runs in one container:

- **Logical layers:** four responsibility groups (`web`, `application`, `domain`, `persistence`) can be identified according to project conventions.
- **Source-code modules:** there is one Gradle module; the four packages are internal organization within that module.
- **Deployment tiers:** three tiers can be described as client, application, and database. The application container holds packages belonging to multiple logical layers.

If the team later splits `domain` and `application` into separate Gradle modules while still packaging them in the same application container, the number of source-code modules changes while deployment topology can remain unchanged. If the team moves the persistence adapter into a separate service communicating over the network, the deployment topology changes; at the same time, protocols, network failures, transactions, and data ownership must be re-evaluated. These changes show that the three boundaries are related yet independent.

When reviewing a layered architecture, always ask three separate questions: **how are logical responsibilities divided, what modules is code split into, and where are components deployed?** Answering these three questions separately makes architecture diagrams more accurate and helps teams pick the right boundary for the problem at hand.
