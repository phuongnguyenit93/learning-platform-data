# Documenting Boundaries and Architectural Exceptions with Diagrams and ADRs

A layered architecture is meaningful only when the development team understands which part is responsible for what and which parts are permitted to depend on or call one another. Those rules form **architectural boundaries**. When a special requirement forces the system to diverge from standard rules, the team needs to document the exception, its rationale, and its limits so readers of the codebase understand it was an intentional decision.

Two useful tools are **architecture diagrams** and **Architecture Decision Records (ADRs)**. Diagrams show components, relationships, and permitted paths. ADRs record the context, decision, alternatives considered, and consequences. They complement each other: diagrams provide a quick structural view, while ADRs explain why that structure was chosen and when it should be revisited.

## 1. Defining Boundaries Before Drawing

A layer should have clear enough responsibilities that we can answer three questions:

- Which kinds of decisions and data does this layer own?
- Which components is this layer permitted to call or depend on?
- Which contracts must this layer provide to other components?

For a Java/Spring application, the following logical layers can serve as a starting point:

| Layer | Primary Responsibility | Example Components | What to Avoid |
|---|---|---|---|
| Presentation | Interact with users or clients; translate HTTP, UI, and messages | Spring MVC Controller, request/response DTOs | Containing business rules or SQL queries |
| Application | Orchestrate use cases, control workflows, and manage transaction boundaries | Application service, command/query handler | Becoming a dumping ground for all domain rules or depending directly on infrastructure details |
| Domain | Model business concepts, behaviors, and invariants | Entity, value object, domain service | Depending on HTTP, Spring Data, or table schemas |
| Infrastructure / Data access | Connect external technologies and convert data | JPA/JDBC adapter, message broker adapter | Allowing storage details to leak up into business layers |

This is a common way to divide responsibilities, not a mandatory layer count for every system. Small applications may combine certain parts when boundaries remain easy to understand; large systems may split out additional modules or adapters. What matters is that dependency rules fit the chosen design and are applied consistently.

### Call Flow and Dependency Direction

At runtime, a request may travel from a controller to an application service, then to the domain and a data adapter. However, the dependency direction in source code can differ from the call direction at runtime. For example, application defines `OrderRepository` as a port; the JPA adapter in infrastructure implements that interface. Application knows only the contract, not `JpaRepository` or table names.

```mermaid
flowchart TB
    subgraph P[Presentation]
        C[OrderController]
    end
    subgraph A[Application]
        U[PlaceOrderUseCase]
        RP[OrderRepository port]
    end
    subgraph D[Domain]
        O[Order and business rules]
    end
    subgraph I[Infrastructure / Data access]
        AD[JpaOrderRepository adapter]
        DB[(Database)]
    end
    C -->|calls use case| U
    U -->|applies rules| O
    U -->|uses contract| RP
    AD -.->|implements| RP
    AD --> DB
```

Solid arrows depict usage relationships or high-level processing flow; the dashed arrow depicts the adapter implementing the port. When drawing diagrams for a specific project, specify which kind of relationship is represented. Avoid using a single generic arrow for source-code dependencies, runtime calls, and data flow alike, as readers may misinterpret it.

## 2. Writing Verifiable Boundary Rules

A rule such as "layers must be separated" is too vague for code review. Express rules as verifiable conditions instead, for example:

1. Controllers depend only on application contracts; they do not import infrastructure repositories.
2. Application may call domain and the ports a use case needs; it does not depend on `EntityManager`, `JdbcTemplate`, or HTTP requests.
3. Domain does not depend on Spring, web frameworks, or persistence libraries.
4. Infrastructure implements ports and is permitted to depend on external technologies such as Spring Data JPA or JDBC.
5. Read queries may return specialized projections if invoked through a published application contract and still enforcing authentication, authorization, and required data rules.

Rules should state their scope clearly: whether they apply to an entire module or a specific flow, at compile time or runtime, and who is responsible for maintaining them. For instance, "controllers do not access the database" can be verified via package dependencies or import reviews; "every order modification must validate state transitions" must be protected by the domain model and tests.

### Closed Layering and Open Layering

In **closed layering**, a layer may only call the layer immediately below it in the established order. Controllers call application; application calls domain or required ports. This policy creates easily traceable flows and restricts skipping intermediate responsibilities.

In **open layering**, a layer may call past an intermediate layer to use a capability published by a lower layer. For example, application might use a specialized query service to read a projection instead of hydrating a full aggregate. This can be useful, yet it requires clearly defining which components may skip layers and why. "Open" does not mean every package can arbitrarily import every other package.

Choosing closed or open is a design decision based on need. If a team fails to document its policy, individual developers may interpret it differently, leading to some controllers accessing repositories directly, others going through use cases, and business rules becoming scattered.

## 3. When Is an Exception Justified?

An exception is a specific case that departs from the default rule for a significant technical or business reason. It needs a clear owner, scope, and boundary. An exception should never become a way to dodge designing proper contracts.

Suppose a retail application has a monthly revenue reporting screen. The order write flow uses the domain model to enforce invariants. Yet the report must aggregate millions of rows, selecting only a few columns and grouping by month. Loading every full order aggregate into memory to compute the report would be resource-intensive and slow. The team may decide to use an optimized SQL query returning a read-only projection.

This exception is acceptable if:

- The query is still invoked through a query use case or a contract published by application.
- The data adapter owns the SQL and result mapping; the controller does not run queries itself.
- Report viewing permissions, tenant scope, and data filters are still enforced.
- Results are strictly read-only; they are not used to mutate order state or bypass write invariants.
- Performance and correctness tests are in place, and the boundaries of the exception are documented.

```mermaid
flowchart LR
    C[ReportController] --> Q[MonthlyRevenueQuery use case]
    Q --> Port[MonthlyRevenueReader port]
    Adapter[JdbcMonthlyRevenueReader]
    Adapter -. implements .-> Port
    Adapter --> DB[(Order database)]
    Q --> Result[MonthlyRevenueRow projection]
    Result --> C
```

Here, application still owns the `MonthlyRevenueReader` contract; the adapter implements the contract with JDBC. The projection holds only the fields needed by the report. The exception lies in how data is read: it bypasses loading full domain aggregates for an aggregation query. It does not permit the controller to call JDBC directly, nor does it alter the rules of the order write flow.

Example contract on the application side:

```java
public interface MonthlyRevenueReader {
    List<MonthlyRevenueRow> findByPeriod(
            TenantId tenantId, YearMonth from, YearMonth to);
}

public record MonthlyRevenueRow(
        YearMonth month,
        BigDecimal revenue,
        long orderCount) {}
```

The application query service checks authorization and calls the port:

```java
@Service
class MonthlyRevenueQueryService {
    private final MonthlyRevenueReader reader;

    MonthlyRevenueQueryService(MonthlyRevenueReader reader) {
        this.reader = reader;
    }

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public List<MonthlyRevenueRow> handle(
            TenantId tenantId, YearMonth from, YearMonth to) {
        if (from.isAfter(to)) {
            throw new InvalidReportPeriodException();
        }
        return reader.findByPeriod(tenantId, from, to);
    }
}
```

This snippet is illustrative; authorization enforcement may live in Spring Security, the application service, or both. What is essential is that `tenantId` comes from the authenticated context and is verified according to system policy, never trusting an arbitrary value from the request. The JDBC adapter must bind query parameters safely, filter for the right tenant, and return only data the caller is permitted to see.

An unjustified exception is adding `JdbcTemplate` into a controller because "it's faster to write." That mixes HTTP protocol handling with data access, bypasses application contracts, and makes security rules hard to control. If multiple screens need similar queries, create a query service or read module with clear responsibilities instead of duplicating exceptions.

## 4. Using Diagrams to Communicate Decisions

A good diagram should answer the reader's questions, not merely decorate documentation. Depending on the goal, you can use:

| Diagram Type | Used to Answer | What It Should Show |
|---|---|---|
| Layer / module diagram | What parts make up the system? | Layer/module names, responsibilities, and boundaries |
| Dependency diagram | In which directions may source code depend? | Dependency arrows, ports, and adapters |
| Call flow diagram | Which components does a use case traverse at runtime? | Call sequence, input/output data, and integration points |
| Exception diagram | Where does an exception diverge from default rules? | Standard path, exception path, and applicability scope |

For diagrams showing exceptions, draw both the standard path and the exception path. Use labels such as "read-only projection," "reporting module only," or "not for write commands" so viewers immediately see the limits. Naming components to match package, module, or interface names in source code makes diagrams cross-checkable during code reviews.

Do not put every class or every method into high-level architecture diagrams. Excessive detail makes diagrams go stale quickly. Include only the components and relationships needed to explain boundaries, and link diagrams to source code or detailed docs if your project uses that convention.

## 5. Recording Exceptions with an Architecture Decision Record (ADR)

An ADR is a short, structured record describing an important architectural decision. ADRs help future readers understand the context at the time a decision was made, rather than seeing a piece of code that appears to break the rules. A useful ADR typically contains these sections:

- **Title and identifier:** a short, project-unique name.
- **Status:** `Proposed`, `Accepted`, `Rejected`, `Superseded`, or equivalent statuses per team convention.
- **Context:** the problem, constraints, and evidence prompting the team to decide.
- **Decision:** the concrete choice, scope, and how it is carried out.
- **Alternatives considered:** key options along with reasons they were not chosen.
- **Consequences:** benefits, costs, risks, and resulting responsibilities.
- **Constraints / controls:** conditions that must hold so the exception does not spread.
- **Revisit when:** metrics or changes that would require the team to re-evaluate the decision.

### Sample ADR: Using a JDBC Projection for Revenue Reporting

The example below is an illustrative ADR for the reporting scenario above. Identifiers and module names only illustrate the recording format; real projects should follow their own ADR storage conventions.

```markdown
# ADR-007: Read revenue report using JDBC projection

- Status: Accepted
- Scope: Reporting / monthly revenue query

## Context

The revenue report screen must aggregate large volumes of orders by month.
Loading full Order aggregates causes extra queries, memory allocation, and latency.
The existing order write flow still needs the domain model to enforce invariants.

## Decision

Create MonthlyRevenueQueryService in application and a
MonthlyRevenueReader port owned by application.
Infrastructure implements the port with JDBC and returns a read-only projection.
ReportController calls only the query use case.

## Alternatives considered

1. Load all Order aggregates and aggregate in Java:
   keeps a unified read approach but incurs high memory and time cost.
2. Have the controller run SQL directly:
   fewer classes but breaks the presentation/application boundary.
3. Build an asynchronous reporting read replica:
   may scale better but adds synchronization latency and operational overhead.

## Consequences

- Read queries can be optimized for the database and fetch only needed columns.
- The projection and SQL tests must be maintained when the schema changes.
- Report data may reflect state at query time;
  stronger consistency requirements must be evaluated separately.

## Constraints

- Applies only to approved read-only reporting queries.
- Controllers must not depend on JDBC or repository adapters.
- Every query must restrict by tenant and follow report authorization.
- Projections must not be used to perform order updates.
- Integration tests verify aggregation logic and tenant isolation.

## Revisit when

- Reporting requires near-real-time data under significantly higher load.
- Query latency or cost exceeds agreed operational thresholds.
- Schema or consistency requirements make the current read approach unsuitable.
```

This ADR records a decision; it does not replace API documentation or SQL specifications. If the decision changes, create a new ADR referencing the old one and change the old record's status to `Superseded`; do not quietly edit history to pretend the old decision never existed. For a decision still under discussion, keep its status as `Proposed` until approved by the appropriate person or group.

## 6. Integrating Boundaries and ADRs into the Development Workflow

For documentation to remain useful, the team needs to tie it to day-to-day engineering work:

1. **When creating a module or use case:** identify the layer owning responsibilities, published contracts, and permitted dependencies.
2. **When a need arises to diverge from rules:** describe the problem, measure or gather evidence, define the smallest possible scope for the exception, and list alternatives.
3. **Before accepting:** draw a diagram showing both standard and exception paths; write an ADR documenting the decision, consequences, and safeguards.
4. **During implementation:** place interfaces and adapters in the right modules; add tests to protect boundary rules and exception behavior.
5. **During review or modification:** check whether source code still aligns with diagrams and ADRs; update status or write a superseding ADR when decisions change.

Parts of boundaries can be checked automatically via package-by-feature organization, module systems, or dependency analysis tools. For example, ArchUnit can verify that `domain` does not depend on controller packages or Spring Data. Such tools catch structural violations, yet they cannot decide whether an exception is justified on business or performance grounds; that part still requires review and evidence.

Example of checking dependency direction with ArchUnit:

```java
@AnalyzeClasses(packages = "com.example.orders")
class LayerDependencyTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnWebOrPersistence =
            noClasses().that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage("..presentation..", "..infrastructure..",
                            "org.springframework.data..",
                            "jakarta.persistence..");
}
```

Package names and ArchUnit configuration must match the project. If an exception is approved, scope it to a specific package or module and cover it with dedicated tests; avoid relaxing global rules just to let one special case pass.

## 7. Evaluating the Quality of an Exception

Before approving one, check the following questions:

| Question | Sign of a Good Decision |
|---|---|
| Is the problem real and backed by evidence? | Concrete business requirements, performance measurements, technical limits, or operational constraints exist |
| Is the exception scope small? | Only the needed use case, module, or query type is affected |
| Are contracts still clear? | Components call through an owned interface or API |
| Are security and business rules preserved? | Authentication, authorization, tenant isolation, and invariants remain protected |
| Can it be tested? | Appropriate unit, integration, or architecture tests exist |
| Can we return to the standard rule? | Revisit conditions and alternative options are defined |

If an exception gets reused repeatedly across many places, that may signal the original layering rule needs adjustment. In that case, re-evaluate the underlying architecture, update diagrams, and write a new ADR announcing the updated rule. Do not accumulate countless small exceptions without examining whether they have become a prevalent system pattern.

## Conclusion

Architectural boundaries should be expressed as verifiable responsibilities, contracts, and dependency directions. Diagrams clarify structure and flow; ADRs record the rationale, scope, and consequences of decisions, especially when the system requires exceptions. When exceptions are scoped, tested, and revisited under concrete conditions, teams can meet practical demands while keeping the architecture understandable and adaptable.
