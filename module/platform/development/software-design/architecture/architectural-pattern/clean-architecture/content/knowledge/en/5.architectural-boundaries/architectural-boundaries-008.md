# Balancing Isolation, Indirection, and Data Mapping Costs

## 1. Goal: Build Strong Enough Boundaries Without Creating Busywork

In **Clean Architecture**, separating entities, use cases, boundaries, adapters, and the composition root keeps **business policies** independent of HTTP, databases, and frameworks. The **Dependency Rule** requires inner-layer source code not to depend on outer-layer details. Yet every added interface, DTO, mapper, package, or orchestration class introduces more code to read, test, and maintain.

This lesson belongs to the **Architectural Boundaries** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module's goal is to apply Clean Architecture to separate business policies from UI, databases, and frameworks under the Dependency Rule, practicing entity, use case, boundary, adapter, composition root, and dependency-test design to refactor systems for changeability.

The practical question for this lesson is:

> **Where is a boundary needed to isolate a driver of change, and where does adding an intermediate layer only raise costs without proportional value?**

After this lesson, learners will be able to:

- Distinguish **dependency isolation**, **indirection**, and **data mapping costs**.
- Identify boundaries that pay off when APIs, ORMs, or business rules change.
- Design a flow using **ports**, adapters, and a composition root without mechanically duplicating DTOs.
- Estimate technology-change and maintenance costs to decide whether to split or merge.
- Test boundaries per responsibility while recognizing when to measure performance before optimizing.

**There is no rule saying "more layers equals cleaner."** Good design lets you change only what needs to change, preserves business invariants, and justifies why every layer exists.

## 2. Three Quantities to Balance

### 2.1. Isolation

**Isolation** is the ability to keep one type of change from spreading to unrelated parts. Examples:

- Renaming a public JSON key from `course_id` to `courseCode` does not force an entity to rename its property.
- Replacing PostgreSQL with another storage adapter does not force the use case to rewrite enrollment rules.
- Switching an HTTP controller to a message consumer does not force the use case to accept a `Request` object.
- Swapping the HTTP client library does not affect domain.

Isolation **does not mean complete immunity to all changes**. If business rules change from "enroll in any open course" to "enroll only if seats remain," the use case and ports may have to change because **the policy itself changed**.

Also distinguish **source-code isolation** from **operational isolation**. An in-process adapter still preserves the Dependency Rule; splitting into microservices adds networks, timeouts, serialization, and consistency mechanisms. Do not split deployables solely to isolate imports.

### 2.2. Indirection

An intermediate layer typically serves one or more roles:

- **Port/interface:** describes an inner-needed capability without binding to an implementation.
- **Controller/parser:** turns protocol data into commands.
- **Presenter:** turns results into UI presentation formats.
- **Mapper:** converts between types with distinct contracts or lifecycles.
- **Adapter:** implements a port using ORM, SQL, HTTP client, queue, or file system.
- **Application service/use case:** orchestrates business steps.
- **Composition root:** selects implementations and wires dependencies.

Not every class needs an accompanying interface. A pure mapper class, a few-line presenter, or a simple entity does not automatically need `IMapper`, `IPresenter`, or `IEntityFactory`. **An interface is valuable when it protects a contract needed by consumers—not to duplicate class names.**

Indirection costs include file count, extra symbols to navigate, stack trace depth, debugging time, pass-through layers, unit/contract test overhead, and synchronized edits.

### 2.3. Data Mapping Cost

**Mapping** translates data from one side's contract to another's: JSON request → command, command → domain value object, entity → SQL row, result → response.

Costs extend beyond CPU:

| Cost type | Example | Warning signs |
| --- | --- | --- |
| **Code authoring and maintenance** | Adding one field updates multiple DTOs and mappers | Many files edited together even though data meaning did not change |
| **Cognitive load** | Tracing `EnrollmentDto → EnrollmentCommand → EnrollmentModel → EnrollmentRecord` | Newcomers struggle to find the "source of truth" |
| **Conversion bug risk** | Forgetting to map timezone, currency unit, nullability, or enums | Data mismatch among response, domain, and DB |
| **Runtime overhead** | Object copying, memory allocation, serialization/deserialization | Profiling shows mapping consumes significant time |
| **Memory** | Reading 100,000 rows and allocating multiple parallel arrays | Heap growth, frequent GC, memory pressure |
| **Testing** | Mappers require contract and migration tests | Repetitive tests asserting identical values without guarding real differences |
| **Operations** | Passing data over RPC after splitting services | Network latency, retries, versioning, timeouts, monitoring |

Mapping can be a **sound investment** if it severs a dangerous dependency. The question is whether isolation benefits justify the cost.

## 3. Place Boundaries Around *Reasons to Change*

Ask: **Who has authority to change this contract, and how far should that change propagate?**

| Boundary to examine | Which side may change? | Change example | Useful barrier |
| --- | --- | --- | --- |
| Public API ↔ application | Client/API team | JSON keys, HTTP errors, API versions | Request parser and response presenter |
| Application ↔ domain | Application/domain policy | Enrollment rules, validation rules, status semantics | Meaningful command/result, entities/value objects |
| Application ↔ persistence | DB/infra team | ORM, SQL schema, storage engine | Repository **port** + adapter/mapper |
| Application ↔ external systems | Vendors/partner services | API fields, endpoints, status codes | Output port + ACL/adapter blocking external DTO leaks |
| Composition root ↔ implementations | Deployment/config team | Selecting adapters, connection pools, test environments | Outermost wiring |
| Process ↔ process | Ops or distributed architecture | Protocols, event schemas, retries | Network contracts + adapters + error policy |

Parts with **different reasons to change** deserve boundaries. Layers that merely forward identical data, change for the same reason, and always release together may not yet warrant extra separation.

### 3.1. Source Boundaries Differ from Network Boundaries

```mermaid
flowchart TB
  subgraph App["Single backend process"]
    HTTP["HTTP adapter"]
    UC["EnrollCourse use case"]
    Domain["Enrollment entity"]
    Repo["EnrollmentRepository port"]
    Sql["SQL adapter"]
    HTTP -->|"runtime call"| UC
    UC -->|"creates"| Domain
    UC -->|"calls via port"| Repo
    Repo -.->|"injected implementation"| Sql
  end
  Sql --> DB[("PostgreSQL process")]
```

This diagram illustrates **runtime flow and roles**, not the import graph. In source code:

```mermaid
flowchart LR
  Domain["Domain"]
  Application["Application: use case + ports"]
  HTTP["Inbound HTTP adapter"]
  Sql["Outbound SQL adapter"]
  Root["Composition root"]

  Application --> Domain
  HTTP --> Application
  Sql --> Application
  Sql --> Domain
  Root --> HTTP
  Root --> Application
  Root --> Sql
```

In the second diagram, arrows denote **source-code dependencies**. No edge goes from `Application` to `Sql`. Calling the SQL adapter at runtime **does not violate the Dependency Rule**, because the use case depends only on an abstraction owned by application.

## 4. Walkthrough Scenario: Enrolling in a Course

Let us build `POST /enrollments` for the learning platform:

1. An authenticated learner submits a course ID.
2. The system checks via the catalog whether the course is open for enrollment.
3. The system creates an enrollment with status `ACTIVE`.
4. If the learner is already enrolled, the outcome is `already_exists`, avoiding duplicate records.
5. The HTTP adapter returns JSON to the client.

Example request:

```http
POST /enrollments
Authorization: Bearer <token>
Content-Type: application/json

{
  "course_id": "clean-architecture-101"
}
```

Example success response on creation:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "course_id": "clean-architecture-101",
  "status": "ACTIVE",
  "outcome": "created"
}
```

The system derives `learnerId` from the **authenticated principal**, never trusting an arbitrary learner ID sent by the client. This is a correctness requirement at the input boundary.

To focus on architectural trade-offs, the example assumes no tuition fees, seat caps, or payments yet. Adding those policies requires revisiting workflows, consistency, and ports—not merely adding mappers.

## 5. Two Ways to Organize the Same Use Case

### 5.1. Lean Option: Fewer Objects While Protecting Business Rules

For a very small application, you can use:

```text
src/
  domain/Enrollment.ts
  application/EnrollCourse.ts
  infrastructure/SqlEnrollmentRepository.ts
  http/enrollRoute.ts
  bootstrap/main.ts
```

Flow:

```text
HTTP JSON
  → parse/validate in controller
  → EnrollCourse.execute({ learnerId, courseId })
  → Enrollment entity
  → EnrollmentRepository port
  → SQL adapter
  → use case outcome
  → HTTP response
```

Here `execute()` takes a plain object command. Separate classes like `HttpEnrollmentRequestMapper`, `EnrollmentCommandMapper`, and `EnrollmentDtoAssembler` are unnecessary when the feature has only a few fields and mapping is clear inside controllers/adapters.

**Fewer files does not mean abandoning boundaries.** Still ensure entities/use cases never directly import ORM or HTTP objects. Conversion responsibilities can live cleanly inside small, readable adapters.

### 5.2. Explicit Isolation Option: Ports and DTOs Where Needed

When APIs have multiple versions, both HTTP and message consumers exist, or SQL schemas evolve independently, explicitly named and tested contracts bring more value.

```text
domain/
  Enrollment.ts
application/
  EnrollCourse.ts
  ports.ts
adapters/
  http/EnrollCourseController.ts
  http/EnrollmentPresenter.ts
  catalog/CatalogHttpAdapter.ts
  persistence/SqlEnrollmentRepository.ts
bootstrap/
  main.ts
```

Responsibility map:

| Component | Accepts | Returns/writes | Reason to exist |
| --- | --- | --- | --- |
| HTTP controller | HTTP request/body, authenticated principal | `EnrollCommand` | Isolate protocol, validate shape |
| Use case | `EnrollCommand`, ports | `EnrollResult` | Orchestrate application policy |
| Entity | Learner ID, course ID | Valid `Enrollment` | Protect business invariants |
| Catalog port | Course ID | Whether enrollment is open | Decouple application from external SDK/API |
| Catalog HTTP adapter | Port call | HTTP DTO → port result | Isolate third-party schema |
| Repository port | `Enrollment` | `created/already_exists` | Semantic persistence contract |
| SQL adapter | Entity | SQL row/database | Isolate driver, schema, atomic insert |
| Presenter | `EnrollResult` | Status + response JSON | Isolate public API format |

**Both options can obey Clean Architecture.** The extra separation in the second option pays off only when corresponding change drivers, reuse needs, or contract testing demands exist.

## 6. Domain and Application: Where Semantics Must Be Isolated

### 6.1. Entities Carry No Protocol Data

```ts
// domain/Enrollment.ts
export class EnrollmentRuleViolation extends Error {}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly status: "ACTIVE"
  ) {}

  static create(learnerId: string, courseId: string): Enrollment {
    const normalizedLearnerId = learnerId.trim();
    const normalizedCourseId = courseId.trim();

    if (!normalizedLearnerId || !normalizedCourseId) {
      throw new EnrollmentRuleViolation("MISSING_ENROLLMENT_ID");
    }

    return new Enrollment(normalizedLearnerId, normalizedCourseId, "ACTIVE");
  }
}
```

The entity protects an invariant: an enrollment cannot be created with an empty learner or course ID. It knows nothing about `course_id` in JSON, database column `course_id`, HTTP 201, SQL drivers, or DI frameworks.

In TypeScript, `readonly` restricts property assignment at type-check time, **not replacing runtime immutability**. For complex object value objects, consider defensive copies and restricting nested mutations.

### 6.2. Ports Define Behavior Around Use Case Needs

```ts
// application/ports.ts
import type { Enrollment } from "../domain/Enrollment";

export interface CourseCatalog {
  // false means unable to enroll; network errors must be reported separately
  isEnrollmentOpen(courseId: string): Promise<boolean>;
}

export type InsertOutcome = "created" | "already_exists";

export interface EnrollmentRepository {
  insertIfAbsent(enrollment: Enrollment): Promise<InsertOutcome>;
}
```

Ports return data **sufficient for the use case to decide**. They never return `AxiosResponse`, `PrismaEnrollmentRow`, or `SqlResult`.

`insertIfAbsent` carries clearer semantics than `exists()` + `save()`. Two concurrent requests could both observe `exists=false` and both insert; the adapter must prevent duplicates with atomic writes and unique constraints. **Simplifying a port API must never compromise business correctness.**

### 6.3. Use Cases Do Not Translate HTTP/SQL

```ts
// application/EnrollCourse.ts
import { Enrollment } from "../domain/Enrollment";
import type { CourseCatalog, EnrollmentRepository, InsertOutcome } from "./ports";

export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult = Readonly<{
  courseId: string;
  status: "ACTIVE";
  outcome: InsertOutcome;
}>;

export class CourseClosed extends Error {
  constructor() {
    super("COURSE_CLOSED");
  }
}

export interface EnrollCourseInput {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}

export class EnrollCourse implements EnrollCourseInput {
  constructor(
    private readonly catalog: CourseCatalog,
    private readonly enrollments: EnrollmentRepository
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    const enrollment = Enrollment.create(command.learnerId, command.courseId);

    if (!(await this.catalog.isEnrollmentOpen(enrollment.courseId))) {
      throw new CourseClosed();
    }

    const outcome = await this.enrollments.insertIfAbsent(enrollment);
    return {
      courseId: enrollment.courseId,
      status: enrollment.status,
      outcome
    };
  }
}
```

The use case knows it must **check the course before writing the enrollment**, yet does not know whether the lookup uses HTTP, a cache, or a database. Nor does it know whether saving uses `INSERT` or a remote API. Those details live behind the two ports.

There is an **important business choice** here: the example checks enrollment-open status even before the repository detects duplicate requests. Consequently, a retry for an existing enrollment could be rejected if the course later closed. If the product requires idempotent replays to always return the prior outcome, the use case/port must be redesigned around that rule; you cannot fix it in the response mapper alone.

Code snippets in this lesson are **illustrative per-component samples**; imports, validation, and framework setup outside scope are explicitly noted.

## 7. Converting Data at Meaningful Boundaries

### 7.1. JSON → Command: Different Field Names and Data Sources

```ts
// adapters/http/enrollController.ts
// HttpRequest/HttpResponse/parseJsonEnrollmentRequest:
// types and helpers belonging to the HTTP adapter.
import type { EnrollCourseInput } from "../../application/EnrollCourse";

export function makeEnrollmentHandler(useCase: EnrollCourseInput) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const body = parseJsonEnrollmentRequest(req.body);
      // authenticatedLearnerId: obtained from middleware-verified principal
      const learnerId = authenticatedLearnerId(req);

      const result = await useCase.execute({
        learnerId,
        courseId: body.course_id
      });

      const statusCode = result.outcome === "created" ? 201 : 200;
      res.status(statusCode).json({
        course_id: result.courseId,
        status: result.status,
        outcome: result.outcome
      });
    } catch (error) {
      const view = mapEnrollmentError(error);
      res.status(view.statusCode).json(view.body);
    }
  };
}
```

At the HTTP boundary, verify body is an object, `course_id` is a non-empty string within reasonable length, payload size is bounded, and identity is authenticated. `parseJsonEnrollmentRequest` is a helper **implemented inside the HTTP adapter**, not a built-in TypeScript function.

Converting `course_id → courseId` is one line yet worthwhile: if the UI adds GraphQL with a different field name, the use case still receives `courseId`.

The presenter sits right inside the handler to avoid unneeded files/classes. When multiple response formats or complex presentation rules appear, extract `EnrollmentPresenter` and test it separately. Either way, the use case never calls `res.status(...).json(...)`.

### 7.2. Entity → SQL Row: Schema Differences and Atomicity

```ts
// adapters/persistence/SqlEnrollmentRepository.ts
import type { Enrollment } from "../../domain/Enrollment";
import type { EnrollmentRepository, InsertOutcome } from "../../application/ports";

// DbClient models a SQL adapter API; concrete drivers may vary.
type DbClient = {
  query(
    sql: string,
    parameters: readonly string[]
  ): Promise<{ rowCount: number }>;
};

export class SqlEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: DbClient) {}

  async insertIfAbsent(enrollment: Enrollment): Promise<InsertOutcome> {
    const result = await this.db.query(
      "INSERT INTO enrollments (learner_id, course_id, status) " +
      "VALUES ($1, $2, $3) " +
      "ON CONFLICT (learner_id, course_id) DO NOTHING",
      [enrollment.learnerId, enrollment.courseId, enrollment.status]
    );

    return result.rowCount === 1 ? "created" : "already_exists";
  }
}
```

This example uses PostgreSQL semantics and assumes the constraint already exists:

```sql
CREATE TABLE enrollments (
  learner_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL,
  CONSTRAINT enrollment_unique_learner_course
    UNIQUE (learner_id, course_id)
);
```

With this INSERT query, `rowCount = 1` means one row inserted; `rowCount = 0` means a unique-key conflict and no insertion. The adapter must **propagate genuine SQL errors** rather than converting every error into `already_exists`. In practice, check driver contracts and possible conflict types. Never rely on `SELECT then INSERT` to prevent race conditions.

Mapping at this boundary makes sense because:

- Entities have business-aligned field names, structure, and invariants.
- Database columns can be renamed or storage swapped without affecting entities.
- Transactions and unique constraints are persistence responsibilities.
- ORM entities must not traverse use cases to avoid framework/lazy-loading coupling.

For small mappers, inline conversion inside the adapter as shown is enough. A dedicated `EnrollmentPersistenceMapper` becomes useful when many methods share complex mapping or handle version/schema migrations. Renaming two fields alone does not justify another class.

### 7.3. External Service API → Port: Preventing Vendor Data Leakage

```ts
// adapters/catalog/HttpCourseCatalog.ts
import type { CourseCatalog } from "../../application/ports";

type ExternalCourseDto = {
  id: string;
  enrollment_status: "OPEN" | "CLOSED";
};

type CatalogClient = {
  getCourse(id: string): Promise<ExternalCourseDto | null>;
};

export class HttpCourseCatalog implements CourseCatalog {
  constructor(private readonly client: CatalogClient) {}

  async isEnrollmentOpen(courseId: string): Promise<boolean> {
    const course = await this.client.getCourse(courseId);
    if (course === null) return false;
    if (course.id !== courseId) throw new Error("CATALOG_ID_MISMATCH");
    return course.enrollment_status === "OPEN";
  }
}
```

This is an illustrative adapter. Production code must validate incoming external DTOs and normalize errors. **Timeouts or HTTP 503 must be raised as infrastructure errors**, never silently returning `false` and misleading users that the course is closed.

Mapping keeps `enrollment_status` and network calls out of the use case; the use case sees only the `isEnrollmentOpen` capability.

### 7.4. Composition Root: Wiring Point, Not Policy Holder

```ts
// bootstrap/main.ts — illustrative
const catalog: CourseCatalog = new HttpCourseCatalog(catalogClient);
const repository: EnrollmentRepository =
  new SqlEnrollmentRepository(databaseClient);

const useCase: EnrollCourseInput = new EnrollCourse(catalog, repository);

httpServer.post("/enrollments", makeEnrollmentHandler(useCase));
```

The composition root may know constructors, SQL drivers, and HTTP frameworks; it selects implementations for the running environment. Replacing `SqlEnrollmentRepository` with another adapter usually changes only the composition root and the adapter itself, **provided contracts and business guarantees remain unchanged**.

## 8. How Many Mapping Layers Are Enough?

### 8.1. Do Not Default to "One DTO Per Layer"

A data flow can be viewed across contracts:

```text
External JSON
   └─(parse + identity)→ EnrollCommand
                            └─(domain creation)→ Enrollment
                                                       └─(persistence map)→ SQL row
                                                ↳ EnrollResult
                                                      └─(present)→ External JSON
```

**Not every arrow requires a mapper class.**

- `JSON → command` is worth converting because external protocol payloads are untrusted and naming can change.
- `command → entity` is **entity instantiation with invariant checks**, not mere property copying.
- `entity → SQL row` is worth converting when persistence has its own schema/ORM, even if mapped directly inside the adapter.
- `result → response` is worth converting if the public API needs independent field names, status/error formats, or versioning.
- If `EnrollResult` already satisfies presentation needs, the presenter can just be a few lines in the controller.

Some teams **share immutable value objects or neutral types** across two adjacent layers to reduce copying while preserving dependency direction. This makes sense when the object belongs to a stable policy area and introduces no outward dependencies.

### 8.2. When to Add Dedicated DTOs or Mappers?

| Situation | Benefit of dedicated mapping | Recommended decision |
| --- | --- | --- |
| Public API has v1/v2 with different fields and enums | Prevents public contracts from forcing domain edits | Separate mapper/presenter per API version |
| ORM model has decorators, lazy relations, transaction context | Stops ORM technology from leaking into use cases | Domain ↔ persistence mapper inside adapter |
| Internal CRUD endpoint with 3 matching fields, no leaking ORM model | New mapper class mostly forwards data | Brief inline mapping in controller/adapter |
| External API managed by a third party | Hides vendor schemas and errors | Anti-corruption adapter/mapper |
| Domain uses value objects like `Money`, `TimeWindow` | Preserves units, rules, and invariants | Explicit conversion at boundaries |
| Batch processing millions of records | Repeated object mapping can burn CPU/RAM | Measure; consider streaming, projections, batching |
| Same complex mapping repeated across adapters | Reduces inconsistency bugs | Extract shared mapper/helper in **the right owning layer** |
| Every layer runs `Object.assign` without adding invariants or semantics | Creates DTO chains with no clear value | Consider merging or removing intermediate layers |

**Never put SQL mappers into domain just for reuse.** If conversion logic is tied to schemas, its natural home is the persistence adapter. If conversion logic is genuinely business logic (such as currency limit checks), model it in domain rather than hiding it in a mapper.

### 8.3. Identical Data Shape Does Not Mean Identical Ownership

Two types both shaped `{ courseId: string }` serve different purposes:

- The HTTP request model serves client contracts, exposure policies, and input validation.
- The application command expresses business intent and may add data from principals, tenants, or trusted context.
- The domain entity carries behavior and invariants.
- The persistence model reflects database schemas/lifecycles.

Do not unify everything merely because fields look alike today; nor blindly copy into four classes before differences exist. **Decide by ownership and reasons to change**, not by field count.

## 9. Quantifying Trade-Offs Instead of Deciding by Intuition

There is no fixed optimal formula, yet **lifecycle cost** can be compared using a mental model:

\[
C_{\text{life}} \approx C_{\text{initial}} +
\sum_{i=1}^{n} P_i \times C_{\text{change},i}
+ C_{\text{test}} + C_{\text{runtime}} + C_{\text{operations}}
\]

Where:

- `C_initial`: initial time to design/write classes and mapping.
- `P_i`: probability of encountering change type `i` during the evaluation horizon.
- `C_change,i`: cost to execute change `i`, including regression scope.
- `C_test`: cost to write/run/maintain tests and contracts.
- `C_runtime`: CPU, heap, object allocation, and serialization cost if significant.
- `C_operations`: deployment, monitoring, and failure-handling costs, especially across separate processes.

**This is a qualitative model**, not a mandate to plug precise numbers into every term. What matters is surfacing assumptions: which adapters are likely to change, how many clients use the API, how much reuse exists, and how much blast radius a new layer eliminates.

### A *Hypothetical* Calculation for Discussion

Suppose estimates are in **person-hours** over two years, ignoring items outside the table for illustration:

| Item | Approach A: fewer layers | Approach B: explicit boundaries & mapping |
| --- | ---: | ---: |
| Initial build cost | 8 hours | 14 hours |
| One HTTP contract change | 5 hours | 2 hours |
| One storage adapter change | 9 hours | 3 hours |
| Ongoing test/maintenance overhead | 2 hours | 4 hours |

If **certainly** one API change and one storage change occur as assumed, totals are:

- **Approach A:** `8 + 5 + 9 + 2 = 24 hours`.
- **Approach B:** `14 + 2 + 3 + 4 = 23 hours`.

The small difference in this example does not prove B is always better. If neither change occurs, B costs more; if the API changes repeatedly or regressions are costly, B saves significantly. **These numbers are purely illustrative, not benchmarks or industry norms.**

Real decisions also weigh business-bug risk, team size, feature lifespan, onboarding cost, and testability. Do not use formulas to mask unsupported assumptions.

### 9.1. Two Contrasting Cases

**Small and stable case:** An internal tool with one endpoint, one maintainer, and rarely changing formats. Keep domain/use cases independent of HTTP/DB, map directly inside adapters and controllers, and skip separate per-field mapper packages.

**Multi-channel and changing-vendor case:** The same business logic is invoked from a mobile API, admin CLI, and queue; course catalog is partner-managed with versioned schemas; database uses metadata-heavy ORM. Neutral ports/DTOs, adapter mappings, and contract tests pay off strongly by **reducing ripple effects**.

Both designs can be right as long as they protect boundaries facing real risk.

## 10. Performance Costs: Optimize with Evidence

### 10.1. Object Mapping Is Not Network Communication

Converting a small `{ course_id }` object to `{ courseId }` is typically a trivial assignment. Separating adapters **does not create network calls**; if all classes run in one process, calls through interfaces remain regular in-memory method calls.

By contrast, extracting an adapter into another service can introduce:

- JSON or protobuf serialization/deserialization.
- Extra RTT, TCP/TLS, connection pools, and timeouts.
- Retries and risk of duplicate execution.
- Contract versioning across deployments.
- Data consistency and partial failure issues.

Thus, **do not conflate "adding a mapper" with "adding a network hop"** when estimating costs.

### 10.2. For Large Data Volumes, Examine Data Movement

Suppose a reporting endpoint reads 100,000 enrollment rows. This design can strain memory:

```ts
const rows = await repository.loadAllRows();
const entities = rows.map(toEntity);
const resultDtos = entities.map(toResultDto);
const responses = resultDtos.map(toJsonRecord);
return responses;
```

Each `map` allocates another array and many objects. Options depend on business needs:

- **Projection:** query only columns needed for reporting when no entity invariants/behaviors are needed.
- **Pagination:** bound records per request; prefer keyset pagination where appropriate.
- **Streaming/batching:** process in chunks instead of holding all data simultaneously.
- **Fused mapping:** inside the reporting adapter, convert directly from row to the appropriate DTO in one pass.
- **Controlled caching:** only with a clear invalidation strategy.

Do not detour through entities just to build a read model when no business rules are enforced; a **read-side adapter/projection** still preserves boundaries because application receives a neutral DTO. Conversely, on a **write path** with domain invariants, skipping entities merely to save one mapping step risks serious business bugs.

### 10.3. Measure-Before-Optimizing Process

1. Pick representative workloads: single requests, large batches, concurrent load.
2. Measure p50/p95 latency, CPU, memory, allocations/GC, and DB/network call counts.
3. Locate hot spots with profilers and tracing.
4. Optimize mapping/batching code proven to be a bottleneck.
5. Re-run benchmarks and contract tests to ensure external models did not leak into core.

API speed is usually dominated by I/O, databases, networks, or query plans; do not guess that mapping three fields is the culprit.

## 11. Decision Rules for Code Reviews

When a PR proposes adding **a new layer**, ask:

| Question | If "yes" | If "no" |
| --- | --- | --- |
| Do the two sides have **different owners or change cadences**? | A boundary likely prevents ripple edits | Merging may stay simpler |
| Are technology/transport details trying to enter an inner layer? | Add a port or adapter | Do not add an interface merely for convention |
| Are there invariants/domain behaviors to protect? | Create or use an entity/value object | Do not force read-only DTOs through entities |
| Are there multiple consumers/producers with different contracts? | Dedicated mappers/presenters worth considering | Direct mapping may suffice |
| Are automated import checks in place? | Module/port splits can be enforced | Add enforcement rather than trusting folder names |
| Is there evidence mapping burns significant CPU/RAM? | Favor streaming/projections/batching | Optimize for readability and correctness |
| Are concurrency/transaction guarantees needed? | Design ports with atomic semantics | Avoid assuming check-then-write is safe |

A **good boundary** usually has: a concise, explainable contract, neutral data, clear ownership, one-way import rules, tests for key semantics, and an independent reason to change.

### 11.1. Signs of Splitting Too Little

- Use case calls `res.json()` directly or constructs HTTP statuses.
- Domain carries ORM annotations, lazy loading, or opens DB connections.
- Use case imports vendor SDKs, SQL queries, or connection pools.
- Renaming a database column forces edits across many use cases.
- Basic business-rule tests must boot an HTTP server or database.
- External DTOs are used directly for policy math without checking invariants.

Fix this by **inserting boundaries at the right spots**: commands/results in application, application-defined ports, adapters on the outside, and wiring in the composition root.

### 11.2. Signs of Splitting Too Much

- `EnrollRequestDTO`, `EnrollInputDTO`, `EnrollDomainDTO`, `EnrollEntityDTO` have identical fields copied end-to-end.
- `Service → Manager → Coordinator → Orchestrator → UseCase` where intermediate classes add no new responsibility.
- Interfaces have one implementation, protect neither contract nor testability, and every edit changes the interface simultaneously.
- Mappers exist for every pair of classes even when differing only by one assignment readable directly inside the adapter.
- Adding one field forces edits across eight pass-through files with zero semantic change.
- Circular package dependencies hidden behind service locators.

Fix this by **removing layers that add no independent responsibility or contract**. Folding a tiny presenter into the controller, keeping small mappings inside the SQL adapter, or omitting an interface for a pure mapper can still fully comply with Clean Architecture.

## 12. Testing to Confirm Boundaries Actually Work

### 12.1. Unit Testing Entities and Use Cases

Domain tests:

- Cannot create an enrollment if `learnerId` or `courseId` is blank.
- Valid enrollments have `status = ACTIVE`.

Use case tests with fake ports:

```ts
const saved: Enrollment[] = [];

const catalog: CourseCatalog = {
  isEnrollmentOpen: async (courseId) =>
    courseId === "clean-architecture-101"
};

const repository: EnrollmentRepository = {
  insertIfAbsent: async (enrollment) => {
    saved.push(enrollment);
    return "created";
  }
};

const useCase = new EnrollCourse(catalog, repository);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-architecture-101"
});

// Expected: result.status === "ACTIVE"
// Expected: result.outcome === "created"
// Expected: saved.length === 1
```

All illustrative fakes implement ports; no HTTP client or database is required. Add a closed-course case: `CourseClosed` is thrown and the repository **is never called**. When a port throws an infrastructure error, it must never falsely report `created`.

### 12.2. Contract/Integration Tests at Adapters

Fake-based unit tests **do not prove** real implementations honor contracts:

| Test | Why needed |
| --- | --- |
| SQL adapter first insert → `created` | Reflects true save status |
| SQL adapter repeat insert on same key → `already_exists` | Enforces unique constraint |
| Two concurrent inserts → only one row created | Protects atomicity against races |
| SQL connection drop → throws, does not return `already_exists` | Distinguishes technical failures |
| Catalog returns `OPEN/CLOSED` → true/false | Accurate enum mapping |
| Catalog timeout → raises distinct error | Never confuses infra outage with closed course |
| Malformed HTTP input → client error | Invalid data never reaches use case |
| HTTP result `created` → 201; `already_exists` → 200 | Presenter preserves API contract |

### 12.3. Automated Dependency Checks

Sample rules:

```text
domain/          -> must not import application/, adapters/, infrastructure/
application/     -> may import domain/, must not import adapters/ or HTTP/SQL frameworks
adapters/        -> may import application/ and domain/ per contracts
bootstrap/       -> allowed to import implementations for wiring
```

Use dependency/import checks in CI. Check `import type`, path aliases, and barrel re-exports too, as they still establish source-level dependencies. A passing build **does not prove** dependency direction is clean.

Avoid tests that merely assert implementation structure—for example, asserting "the use case has three DTO classes"—without verifying behavior or boundaries. Good tests protect **semantics** or **architectural rules**, not arbitrary class counts.

## 13. Step-by-Step Refactoring Practice

Suppose an existing project has an `EnrollmentController` that parses JSON, calls the HTTP catalog, evaluates rules, runs ORM queries, and returns responses. Splitting it can proceed incrementally:

1. **Mark sources of change:** HTTP handling, enrollment-open rules, enrollment data, persistence.
2. **Extract pure business logic:** create `Enrollment` and `EnrollCourse` where behavior truly warrants it, adding unit tests.
3. **Introduce ports in application:** `CourseCatalog` and `EnrollmentRepository` replacing direct SDK imports.
4. **Move technology to adapters:** HTTP catalog and SQL repository implement ports, backed by contract tests.
5. **Place wiring in the composition root:** inject adapters via constructors.
6. **Place mapping where ownership changes:** JSON in controller, SQL rows in adapter; avoid intermediate copy classes that add no function.
7. **Block wrong-way imports:** add automated architecture checks and boundary reviews.
8. **Measure and adjust:** observe how many files change during API/DB edits, test speed, latency, and memory; optimize where evidence points.

Refactor slice-by-slice per use case to lower migration risk. **Preserve observable behavior** before and after refactoring (except requested changes); API and integration tests verify end-to-end equivalence beyond unit tests.

### When to Consider Removing an Intermediate Layer

Example of a pure forwarding class:

```ts
class EnrollmentManager {
  constructor(private readonly useCase: EnrollCourseInput) {}

  execute(command: EnrollCommand): Promise<EnrollResult> {
    return this.useCase.execute(command);
  }
}
```

If `EnrollmentManager` owns no independent contract, enforces no authorization, adds no workflow, and is not an adapter with its own reason to exist, callers can invoke `EnrollCourseInput` directly. Conversely, if it holds real responsibility (such as coordinating application transactions), name and test that responsibility rather than deleting it solely as "an extra layer."

## 14. Design Thinking Exercises

### Exercise 1 — Choosing Mapper Placement

A mobile endpoint returns `course_name`, the use case uses `courseTitle`, and the database column is `title_v2`. Trace the data path and place each field's conversion. If mobile renames `course_name` to `display_name`, what must change and what stays untouched?

### Exercise 2 — Spotting Overengineering

A feature with a single caller and a single storage adapter contains these classes:

```text
HttpRequestDTO → RequestMapper → InputDTO → DTOConverter
 → BusinessDTO → UseCase → ResponseDTO → DTOAssembler → HttpResponseDTO
```

Cross out or merge classes that add no distinct contract, invariant, or reason to change; propose a simpler flow that still keeps domain/application independent of HTTP/DB.

### Exercise 3 — Batch Performance

A report export query loads 500,000 records. Current code allocates three object arrays over the same dataset before writing CSV. State two ways to cut allocations without letting CSV/SQL dependencies enter domain. Explain why a read-side projection can be wiser than instantiating 500,000 entities merely to export a few columns.

### Exercise 4 — Semantics Matter More Than Line Count

Two concurrent calls both try to enroll one learner in the same course. Why is `findExisting() → if missing → insert()` insufficient to prevent duplicates? Design a port method ensuring atomicity and specify the integration test required.

### Exercise 5 — Change-Driven Decisions

A team says: "Create a mapper class for every interface because Clean Architecture mandates it." Evaluate this claim by asking: who has authority to change contracts, what semantics does mapping add, does the new class block wrong-way dependencies, and what is the two-year maintenance cost?

### Self-Check Questions

1. **Does good isolation require many packages?** No. Small projects can enforce boundaries with interfaces, files, and import checks.
2. **Can mapping live inside an adapter instead of a separate mapper class?** Yes, when mapping is small, clear, and needs no independent reuse/testing.
3. **Why shouldn't a use case command be an HTTP Request?** Because HTTP frameworks and transport schemas are volatile outer-layer details.
4. **Why avoid passing ORM entities into domain?** Because it risks pulling persistence state, decorators, lazy loading, and driver dependencies into policies.
5. **When is mapping an acceptable cost?** When it protects an independent contract, converts critical semantics, or isolates vendors/schemas.
6. **If latency spikes, should we immediately delete domain mappers?** No. First measure DB, I/O, CPU, allocations, and network to locate the real bottleneck.
7. **Must every adapter become a microservice?** No. Source-code boundaries do not default to deployment boundaries.

## 15. Quick Checklist Before Finalizing a Boundary Design

- **Which policy needs protection?** Identify entities/use cases and invariants that must stay framework-free.
- **Which sides change independently?** API, DB schema, vendors, domain; place boundaries along reasons to change.
- **Are ports in business language with small contracts?** Avoid leaking SDK types and avoid bloated CRUD interfaces.
- **What responsibility does an intermediate layer add?** If it only forwards/copies, consider merging.
- **What semantics does mapping protect?** Check currency units, timezones, nulls, enums, identifiers, and data ownership.
- **Who instantiates implementations?** The outer composition root; core never calls `new` on adapters.
- **Where are port semantics verified?** Domain/use-case unit tests; adapter contract/integration tests; import/dependency checks.
- **Have real costs been measured?** Especially for large batches, network hops, and concurrent load.
- **If HTTP/ORM swaps tomorrow, which files change?** The edit footprint is the practical test of boundary quality.

**Conclusion:** Clean Architecture delivers value when critical policies are **isolated from volatile details**. Ports, adapters, and mappings are tools for building boundaries; they carry costs and must earn their keep. Use the **fewest intermediate layers sufficient to protect contracts, invariants, and dependency direction**, increasing isolation when scale, change cadence, or system risk justifies it.
