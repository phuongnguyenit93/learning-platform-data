# Surveying the Dependency Graph, Processing Flows, and Mixed Boundaries

In the **Existing System Refactoring** chapter, this lesson guides you on how to understand the actual structure of an application before changing its architecture. For the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is to learn how to organize software according to layered architecture: identifying presentation, application orchestration, business, and data access responsibilities; understanding dependency direction; and then pinpointing places where responsibilities are mixed together.

In a system that has evolved over many years, the original architecture diagram often no longer reflects the current source code completely. A controller might simultaneously read an HTTP request, check permissions, calculate prices, write SQL, and send emails. A service might call a repository, read `HttpServletRequest` directly, update a cache, and publish a message. Package names may suggest a layer, but they do not prove that the responsibility actually lives there. Before splitting classes or moving packages, you need to survey how the system truly operates.

A good survey combines the **dependency graph**, **actual processing flows**, and **responsibility boundaries**. The graph shows which component knows about and calls which; the processing flow shows where a request travels and what side effects it produces; boundary analysis shows which layer each decision belongs to. These three perspectives complement one another. Looking only at the dependency graph can miss dynamic queries or calls through the framework; reading only one endpoint can miss other consumers sharing the same service; looking only at class names can confuse the named role with the actual role.

After this lesson, you will be able to:

- Distinguish between a static dependency graph, runtime calls, and data/side-effect flows.
- Trace a use case from its entry point to where data is read/written and to external systems.
- Classify presentation, application, business, and data access responsibilities in an existing codebase.
- Identify circular dependencies, cross-layer access, leaked data models, and duplicated responsibilities.
- Gather evidence through code reading, analysis tools, logs, traces, and tests.
- Create a reliable as-is map to select a small and safe refactoring scope.

## 1. Why survey before refactoring?

Architectural refactoring affects relationships among many components. If you only look at one class and move it to another package, you may miss direct callers, background jobs, message consumers, or reporting queries sharing the same data.

For example, the team sees that `OrderController` contains a SQL query and wants to move it to `OrderRepository`. Moving the SQL statement may make the code cleaner, but it does not solve the problem if the controller still calculates discounts, checks permissions, and sends emails on its own, while another batch job still updates the `orders` table without going through business rules. You need to know the entire flow and all points affecting the data before deciding which boundaries should change.

Surveying helps answer foundational questions:

- What entry points does the system have: HTTP, CLI, scheduler, message consumer, batch, or internal interfaces?
- Which components does a use case pass through, and which technologies does it depend on?
- Which components contain business rules, and which only transform data?
- Who owns the data, who reads/writes it, and how many update paths exist?
- Are there any circular dependencies, layer-skipping calls, direct access, or hidden side effects?
- Which behaviors are protected by tests, and which behaviors lack evidence?

The goal of surveying is not to create a pretty diagram or list every class in the repository. The goal is to understand the critical paths and the boundaries affecting changeability, reliability, and operations.

## 2. Three perspectives to survey

### Static dependency graph

The static graph shows relationships declared in or analyzable from source code: module importing module, class referencing another type, constructor accepting an interface, inheritance, annotations, or bean wiring configuration. It helps detect:

- A presentation module depending directly on a persistence package.
- A domain model importing Spring Web or JPA even though it does not need to know the framework.
- Two packages depending on each other, forming a cycle.
- One module using too many internal details of another module.
- An interface being declared while consumers still depend on the concrete implementation class.

The static graph does not necessarily show every runtime call. Reflection, dependency injection, proxies, external configuration, service loaders, or dynamically loaded class names can make actual relationships differ from what is visible through imports.

### Runtime call graph

The runtime call graph shows which methods or components a specific operation actually passed through. Traces, logs with correlation IDs, profilers, and breakpoints can help trace:

- Which use case a request goes to from a controller.
- In what order a service calls repositories or external services.
- Whether a method triggers multiple queries or calls itself through callbacks/proxies.
- Where transactions begin and end.
- At which step errors, retries, events, or asynchronous tasks occur.

A call graph depends on the scenario and runtime data. A trace of a successful request cannot represent all error branches, background jobs, or other consumers. You need to survey important scenarios—especially success, failure, and retry paths.

### Data flow and side effects

A processing flow is not merely a chain of calls. You must record which data is read, transformed, and written; which state changes; which messages are published; and which external resources are called. For example, `approveOrder()` might:

- Read the order and the actor's permissions.
- Check the status and approval rules.
- Update the status in the database.
- Write an audit record.
- Publish an `OrderApproved` event.
- Send an email or create a notification.

If you look only at the call graph without recording side effects, you might move a method to another class and inadvertently alter transactions, write ordering, event emission timing, or retry policies.

## 3. Scoping the survey

Do not start by reading the entire repository in directory order. Pick a vertical slice that is meaningful to users or operations, then expand along the discovered dependencies.

A good scope usually has:

1. **A clear entry point:** a specific endpoint, command, message, or job.
2. **Valuable behavior:** order creation, approval, payment, lookup, or data import.
3. **Data and side effects:** tables read/written, events emitted, external systems called.
4. **Related consumers:** other adapters or modules that also share the same components.
5. **Verifiable risks:** frequent bugs, performance issues, inconsistent data, or difficult changes.

For example, surveying `POST /orders` can start from `OrderController` and follow it to `OrderService`, repositories, the database, and the message publisher. When you discover that `OrderService` is also called from `OrderImportJob`, add that job to the scope because it is another consumer of the same behavior. There is no need to expand to every module just because they live under the same parent package.

Define your survey question first. If the problem is that pricing rules are hard to change, focus on the order creation flow and all pricing calculation sites. If the problem is inconsistent data updates, focus on every write path to the relevant aggregate/table. If the problem is that a module cannot be deployed separately, survey inter-module dependencies and shared data points.

## 4. Mapping entry points

List the ways the system initiates a behavior. This step is easily overlooked when surveying only web controllers.

| Entry point | Java/Spring example | Questions to record |
|---|---|---|
| HTTP | `@RestController`, filter, interceptor | Which endpoint, where does authentication happen, which DTOs are received/returned? |
| CLI | `CommandLineRunner`, Spring Shell, picocli | Who is allowed to run the command, which arguments, what are the exit codes and logs? |
| Scheduler | `@Scheduled`, Quartz job | Frequency, lock against concurrent runs, checkpoints, and retries? |
| Message consumer | `@KafkaListener`, `@RabbitListener` | Message schema, ack/retry, idempotency, and dead-letter handling? |
| Batch | Spring Batch, custom importer | Which chunk size is read, how do transactions and recovery work? |
| Internal call | Direct service or module invocation | Which consumer calls it, does it depend on protocol or implicit context? |

Each entry point may convert data into a command/query and call the same use case, or it may contain its own logic. Record what actually happens instead of assuming every controller or job calls a single application service.

A minimal inventory table can include entry point name, function, consumer, authentication/authorization, next component, affected data, and criticality. This table helps uncover flows that do not appear in typical web diagrams.

## 5. Tracing a processing flow end-to-end

For each important entry point, follow the steps in order:

1. **Input reception:** path, query, body, header, message payload, CLI argument, or batch data.
2. **Transformation:** where are DTOs, commands, entities, models, or maps created?
3. **Validation & checks:** where are syntactic validation, authentication, authorization, and business rules executed?
4. **Orchestration:** which component decides the order of operations and calls dependencies?
5. **Read/write:** which repository, DAO, JDBC, ORM, or manual queries are used?
6. **Side effects:** when are events, emails, caches, files, external APIs, or audits executed?
7. **Completion:** where are transaction commit/rollback, response, message ack, exit code, or batch status produced?
8. **Errors:** which exceptions can occur, where are they caught, and under what rules are retries performed?

Example sequence diagram:

~~~mermaid
sequenceDiagram
    participant Client
    participant Controller
    participant OrderService
    participant OrderRepository
    participant Database
    participant MailGateway
    Client->>Controller: POST /orders
    Controller->>OrderService: create(command)
    OrderService->>OrderRepository: save(order)
    OrderRepository->>Database: INSERT order
    Database-->>OrderRepository: generated id
    OrderRepository-->>OrderService: saved order
    OrderService->>MailGateway: sendConfirmation(order)
    OrderService-->>Controller: result
    Controller-->>Client: HTTP response
~~~

The diagram only illustrates a simple success flow. When surveying a real system, include error branches, transactions, and event emission order. In particular, determine whether the email is sent before or after the transaction commits. If the email succeeds but the database rolls back, the system could send a notification for an order that does not exist. If the email is sent after commit but the process crashes before sending, the notification may be lost. This is critical architectural information that cannot be inferred from method names alone.

### Tracking data through each step

For each important variable or object, record:

- Data source: client, database, authenticated token, config, or external system.
- Data type: HTTP DTO, command, domain object, JPA entity, map, or primitive.
- Where transformations occur and the transformation rules.
- Who is allowed to mutate the data and when state changes.
- Whether values are reused across multiple layers or stored in context/thread-local storage.

If a JPA entity is passed from a repository up to a controller and serialized directly, that is a sign the persistence model has crossed a boundary. If an `HttpServletRequest` is passed deep into a service, the application layer may be coupled to the presentation protocol. If a `Map<String, Object>` travels across multiple layers, check whether the data contract is overly loose.

## 6. Classifying actual responsibilities

Package names or annotations are only hints. Read the behavior and classify each responsibility by the problem it solves.

| Responsibility | Typical owning layer | Signals in source code |
|---|---|---|
| Protocol and presentation | Presentation | HTTP status, request/response DTO, JSON, view, CLI output. |
| Use case orchestration | Application | Operation sequence, transaction boundary, port calls, multi-step coordination. |
| Business rules | Domain/business | Invariants, pricing calculation, state transitions, eligibility conditions. |
| Data access | Data access | SQL, ORM mapping, JDBC, repository adapter, storage cache. |
| External integration | Adapter/infrastructure by design | HTTP client, message broker, file system, email gateway. |

A single class may contain multiple responsibilities. When that happens, record each method or logic block instead of assigning a single label to the entire file. For instance, `OrderService` might simultaneously orchestrate a use case, calculate prices, build SQL, and send emails. Concluding that "`OrderService` belongs to the application layer" does not automatically place the remaining responsibilities in the right layer.

Not every system needs an independent domain layer or a full DDD model. In a small application, business rules may reside in services or simple models. What matters is finding where rules are enforced and whether they are duplicated or coupled to a framework—not forcing the system to have a fixed number of classes.

## 7. Identifying mixed boundaries

### Controller performing business logic and data access

~~~java
import java.math.BigDecimal;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

record CreateOrderRequest(BigDecimal price, int quantity) {}

@RestController
class OrderController {
    private final JdbcTemplate jdbc;

    OrderController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @PostMapping("/orders")
    ResponseEntity<?> create(@RequestBody CreateOrderRequest request) {
        if (request.quantity() <= 0) {
            return ResponseEntity.badRequest().build();
        }

        var total = request.price().multiply(
                BigDecimal.valueOf(request.quantity()));
        jdbc.update("insert into orders(total) values (?)", total);
        return ResponseEntity.ok().build();
    }
}
~~~

In this example, the controller is doing at least three things: handling HTTP, checking input/business conditions, and writing to the database. Checking for a positive quantity might be input validation, but if rules also depend on the product, customer, or status, they must be enforced inside the use case/business model. The controller also knows the schema and JDBC technology.

When surveying, do not just note "controller is too big." Break down the responsibilities: request mapping, structural validation, business calculation, data persistence, and response creation. Each responsibility leads to a different boundary to evaluate.

### Application service knowing protocol details

Signals include `HttpServletRequest`, `ResponseEntity`, `HttpStatus`, `MultipartFile`, or MVC annotations appearing inside orchestration classes. This makes the same use case hard to invoke from a scheduler, CLI, or message consumer. Identify exactly which protocol data is used and whether it can be turned into a protocol-independent command/context.

### Domain model depending on infrastructure

Business entities may carry ORM annotations because some projects choose that approach. That is not automatically a bug. However, if business rules depend on `EntityManager`, Spring Security, HTTP sessions, or call external APIs directly, the business model may be tightly coupled to infrastructure. Clearly note which dependencies are essential and which appear purely for implementation convenience.

### Repository containing orchestration rules

Repositories should focus on retrieval and persistence. If a repository decides which orders require approval, sends emails, or coordinates multiple use cases, it may be carrying responsibilities outside data access. Some specialized queries may still contain data-filtering conditions; distinguish query predicates from business decisions.

### Multiple places enforcing the same rule

For example, the controller checks inventory, `OrderService` checks it again differently, and the batch import skips the check altogether. This indicates the rule has no clear single owner. Find all related read/write or calculation sites, compare behaviors, and determine where the invariant should be protected.

### Circular and reverse dependencies

An application package importing a controller, domain importing a JPA repository, or two modules calling each other directly can create reverse or circular dependencies. Cycles make initialization, testing, and independent change difficult. Distinguish compile-time static dependencies from runtime callback calls; sometimes dependency inversion produces a reverse runtime call flow while compile-time dependencies still point toward the proper abstraction.

## 8. Building a useful dependency graph

You do not need to draw every class. Start at the module/package level and expand nodes relevant to the selected use case. Each edge should indicate the relationship type:

- **Compile-time:** imports, type references, inheritance, or module dependencies.
- **Runtime call:** method invocations, message sending, callbacks, or queries.
- **Data dependency:** reading/writing the same table, file, cache key, or schema.
- **Configuration dependency:** beans created by configuration, profiles, reflection, or class names.
- **Deployment dependency:** requiring a database, broker, file share, or external service to run.

An example as-is graph might look like this:

~~~mermaid
flowchart TD
    Web[web / controllers] --> App[services]
    Web --> DB[JdbcTemplate / JPA]
    App --> DB
    App --> Domain[domain models]
    Batch[batch jobs] --> App
    Batch --> DB
    App --> Mail[mail client]
    DB --> Store[(orders database)]
~~~

This diagram shows that both the controller and batch job access the database directly, while the service uses both domain models and persistence. This is an as-is map, not a target diagram. Do not alter the diagram to make the architecture look cleaner before verifying the source code.

### Noting confidence levels

Each edge can be marked as:

- **Verified:** observed in code or in a trace of a specific scenario.
- **Likely:** inferred from configuration, annotations, or call sites, though not yet observed at runtime.
- **Unknown:** reflection, external configuration, or rare call paths not yet inspected.

Recording confidence levels prevents treating an incomplete diagram as absolute truth. If an important dynamic dependency is unclear, log it as an investigation question instead of guessing.

## 9. Search and survey tools in Java

### Targeted code reading

Find entry points first, then follow called methods and constructor dependency types. Look for infrastructure access signals such as `JdbcTemplate`, `EntityManager`, `DataSource`, `RestTemplate`, `WebClient`, message templates, or file APIs. Look for protocol signals such as `HttpServletRequest`, `ResponseEntity`, `@RequestMapping`, `MultipartFile`, and security annotations.

Text search helps locate call sites quickly, but it does not replace type and configuration analysis. A bean can be created via `@Bean`, profiles, or auto-configuration; a call can happen through a proxy or reflection. Expand your investigation when evidence points to those mechanisms.

### Static dependency analysis

Tools such as IDE dependency analysis, `jdeps`, or ArchUnit can help:

- Inspect which module/package depends on which module/package.
- Detect circular dependencies at the package level.
- Check whether classes in the presentation package import persistence.
- Verify that the domain package does not depend on Spring Web or concrete adapters if that is a project rule.

`jdeps` analyzes dependencies at the bytecode/package/module level and does not fully understand business semantics or every runtime relationship. ArchUnit checks rules against bytecode and must be configured with the right packages. Tools provide structural evidence; humans must still interpret responsibilities.

### Runtime observation

Logs with correlation IDs, distributed tracing, JFR, APM, or a debugger can help trace actual flows. Choose representative scenarios and observe timing, errors, queries, events, and transactions. Avoid enabling overly verbose logging in production if it introduces overhead or logs sensitive data.

### Checking the database and shared data

Locate where queries, stored procedures, views, triggers, and out-of-app jobs execute. Check database permissions, schema ownership, migrations, and other consumers. A Java application may not be the only place updating data; ETL tools, reports, operational scripts, or legacy systems might also write to the same database.

## 10. Analyzing circular dependencies and scattered responsibilities

Circular dependencies commonly appear in two forms:

1. **Compile-time cycle:** module A references B, B references C, and C references A back.
2. **Runtime/orchestration cycle:** A calls B, B calls callback C, and C calls back into A; this may not create an import cycle yet still makes control flow hard to follow.

For example, `OrderService` calls `CustomerService` to check credit limits, while `CustomerService` calls `OrderService` to compute unpaid order totals. Both need part of the other's information. You need to determine which rules belong to the customer, which belong to the order, and who coordinates the collaboration. A smaller query/port or an application-layer coordinating use case may be needed.

Do not break cycles by dumping all logic into a `CommonService` or creating empty interfaces solely to satisfy the compiler. First identify the responsibilities and the data that actually need to be exchanged. A good abstraction expresses a meaningful contract rather than merely hiding a cycle.

Scattered responsibilities also appear when the same rule is repeated across multiple controllers, services, and batch jobs. Search by status names, conditions, data fields, and queries—not only by method names. Rules may be written in different ways.

## 11. Recording survey findings

A useful survey produces a few small artifacts that can be used during reviews and planning:

| Artifact | Content | Purpose |
|---|---|---|
| Entry point list | Endpoints, jobs, CLI, consumers, batch jobs | Know everywhere behavior can be triggered. |
| Dependency graph | Modules/classes and relationship types | See dependency direction, cycles, and cross-layer access. |
| Sequence/flow diagram | Steps, data, and side effects | Understand execution order, transactions, and errors. |
| Responsibility map | Components and actual responsibilities | Identify where logic is mixed or duplicated. |
| Data ownership map | Tables/schemas, consumers, readers/writers | Know who owns data and all write paths. |
| Risk/findings list | Evidence, impact, confidence, priority | Choose a refactoring scope with appropriate value and risk. |

Each finding should have a concrete description, for example:

~~~text
Finding: OrderController writes directly to the orders table

Evidence:
- OrderController injects JdbcTemplate and executes INSERT.
- OrderService also saves orders via OrderRepository.
- OrderImportJob calls OrderRepository but bypasses status checks in the controller.

Impact:
- Two order creation paths may apply different rules.
- Controller depends on schema and JDBC technology.
- Difficult to guarantee consistent auditing and transactions.

Confidence: Verified in source code; production behavior needs trace cross-checking.
Next scope: Compare order creation rules in HTTP and batch, identify protective tests before making changes.
~~~

Do not write vague findings like "bad code," "service too large," or "needs clean architecture." State evidence, impact, and questions to verify. A long class is not necessarily a problem if it has one clear responsibility; a short class can still violate boundaries if it depends on the wrong layer.

## 12. Prioritizing based on impact and confidence

Not every violation needs to be fixed immediately. You can prioritize along two axes:

- **Impact:** effect on data correctness, security, changeability, reliability, performance, or development speed.
- **Confidence:** whether it has been observed in code/traces/tests or is still a hypothesis.

| Priority | Signals | Appropriate action |
|---|---|---|
| High | Can cause corrupt data, bypassed authorization, lost transactions, or reproducible production bugs | Add protective tests, verify write paths, and address the risk first. |
| Medium | Cross-layer dependencies cause a change to spread frequently or trigger integration bugs | Select a vertical slice to improve boundaries and monitor. |
| Low | Package naming, class structure, or minor duplication with no clear impact yet | Record it and address during related work; avoid unfocused broad refactoring. |
| Needs investigation | Only hints from dynamic configuration or a non-representative trace | Gather more evidence before deciding. |

A wrong-direction dependency in a core module may deserve higher priority than a long yet stable controller. Conversely, a direct write to financial data may need attention first even if it appears in only a small class. Prioritize by real risk, not by how visually messy the code looks.

## 13. Protecting behavior before starting changes

An architectural survey should go hand in hand with identifying behaviors to preserve. Before moving responsibilities, locate or add characterization tests for the current flow:

- What results and side effects do valid inputs produce?
- How are invalid inputs or unauthorized actors handled?
- Under what conditions do business states transition?
- Where do transactions commit/rollback?
- Are events, emails, or external calls executed before or after commit?
- What happens on timeout, retry, or duplicate message processing?

Characterization tests record existing behavior; they do not implicitly assert that all current behaviors are business-correct. When an incorrect behavior is discovered, distinguish a known bug from behavior that must be preserved during refactoring to avoid unintended changes.

Do not write tests solely to lock down private method structures or class counts. Test through contracts and observable outcomes, while adding architectural tests for important dependency directions.

## 14. Example: surveying an order creation flow

Suppose the current system has the following components:

| Component | Observed behavior | Initial assessment |
|---|---|---|
| `OrderController` | Receives JSON, checks quantity, calculates total, and calls JDBC | Mixes presentation, business logic, and data access. |
| `OrderService` | Checks status, applies discount, calls repository | Contains application orchestration and business rules. |
| `OrderRepository` | Saves and reads JPA entities | Data access, though external module consumers must be checked. |
| `OrderImportJob` | Reads CSV, calls repository directly, performs partial checks | Batch adapter may bypass some service rules. |
| `NotificationClient` | Sends email after saving the order | External side effect; ordering relative to transaction needs verification. |

As-is graph:

~~~mermaid
flowchart TD
    HTTP[OrderController] --> S[OrderService]
    HTTP --> JDBC[JdbcTemplate]
    JOB[OrderImportJob] --> REPO[OrderRepository]
    S --> REPO
    S --> DOMAIN[Order / Pricing rules]
    S --> MAIL[NotificationClient]
    REPO --> DB[(orders database)]
    JDBC --> DB
~~~

From the diagram and processing flow, hypotheses to verify can be formulated:

1. HTTP and batch may create orders under different rules because they take two write paths.
2. The controller depends directly on the schema through JDBC.
3. Discount rules may live in `OrderService`, but we must check whether the controller or job recalculates them independently.
4. Emails may be sent inside the transaction or before commit; actual ordering needs verification.
5. `OrderRepository` may be exposing JPA entities outside the module.

Next investigation steps are reading call sites of `OrderService` and the repository, tracing the batch job, inspecting queries and transactions, observing traces/logs, and identifying existing tests. Only after verification should you pick a refactoring scope—such as routing both HTTP and batch through the same order creation use case and keeping queries behind a data contract.

## 15. Common mistakes when surveying legacy systems

- **Reading only directory structure:** names like `service`, `domain`, and `repository` do not prove actual responsibilities.
- **Surveying only HTTP:** misses schedulers, batch jobs, CLIs, consumers, and operational scripts.
- **Drawing only static dependencies:** misses proxies, reflection, callbacks, events, and runtime side effects.
- **Inspecting only success traces:** misses error branches, retries, rollbacks, and duplicate message handling.
- **Assuming a table has only one writer:** misses ETL, reports, legacy apps, or operational tools.
- **Treating every direct dependency as wrong:** creates unnecessary interfaces and pass-through layers.
- **Drawing the target diagram instead of the current state:** hides problems that need investigation and misleads readers about the running system.
- **Refactoring immediately before understanding the flow:** changes too many things at once, making it hard to trace the root cause if behavior breaks.
- **Labeling every issue as technical debt:** fails to provide concrete evidence, impact, or priority.

## 16. Self-check before planning refactoring

1. Have the main entry points and consumers sharing components been identified?
2. Do you have both a static dependency graph and runtime evidence for critical flows?
3. Has data been traced from input to reads/writes and side effects?
4. Have presentation, orchestration, business, and data access responsibilities been distinguished?
5. Are there circular dependencies, cross-layer accesses, or multiple write paths to the same data?
6. Which hypotheses have been verified, and what remains unclear?
7. Have behaviors to protect with characterization/integration tests been identified?
8. Do findings include evidence, impact, confidence, and next investigation scope?
9. Can a small vertical slice be chosen to refactor and verify results?

## Conclusion

Surveying an existing system requires combining three perspectives: the dependency graph shows how components connect, the processing flow shows where requests and side effects actually travel, and responsibility analysis shows which boundaries are mixed. Start from a valuable vertical slice, list all entry points and read/write paths, cross-check source code against traces and tests, and record findings with evidence and confidence levels. A reliable as-is map helps select a small refactoring scope, protect critical behavior, and avoid turning architectural improvement into an uncontrolled rewrite.
