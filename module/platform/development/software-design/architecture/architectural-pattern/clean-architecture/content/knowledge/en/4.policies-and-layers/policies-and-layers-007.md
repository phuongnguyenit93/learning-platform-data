# Adapting Layer Count to Needs Instead of Blindly Copying Four Directories

## 1. The problem: turning Clean Architecture into a fixed directory template

Many projects begin by scaffolding four directories upfront:

```text
src/
  entities/
  use-cases/
  interface-adapters/
  frameworks-and-drivers/
```

The team then tries to force every file into one of those folders, creates an interface for every class, and adds intermediate layers just to "have all the layers." In a pure quoting app, a small calculation ends up passing through multiple forwarding classes. In a large system spanning multiple business domains, four global directories turn into giant buckets holding unrelated features.

**The four circles commonly shown in Clean Architecture diagrams describe responsibilities and dependency direction, not a mandatory directory count.** Good architecture keeps business policies independent of UI, databases, and frameworks; layer count and file layout are means to that end.

This lesson belongs to the **Policies and Layers** topic in Clean Architecture. We will distinguish three frequently conflated concepts, analyze how to choose boundaries, and walk through TypeScript examples from a simple function to a data-backed use case. The guiding principle throughout is the **Dependency Rule**: source-code dependencies point inward toward higher-stability policies.

## 2. How do architectural circles, source layers, modules, and folders differ?

| Concept | What it expresses | What it does NOT equal |
| --- | --- | --- |
| **Circle** | Responsibility zone in Clean Architecture diagrams: core policies inside, interaction mechanisms outside | A specific folder that must exist |
| **Layer** | A set of components sharing the same kind of responsibility or policy level | A single package, library, or process |
| **Module** | A unit packaging a capability and exposing explicit contracts to the rest | A microservice or a global folder |
| **Folder** | On-disk file organization for locating and managing code | Proof that dependencies point in the right direction |
| **Deployment unit** | An app, library, service, or process packaged and released | Internal module boundaries within source code |

For example, an `enrollment` module can hold domain policies, use cases, and adapters in subfolders. A `billing` module can have similar parts without sharing implementation details. Both can still deploy together inside a **modular monolith**. Conversely, a project with four aptly named folders still violates Clean Architecture if `use-cases/` directly imports `PrismaClient` or an HTTP controller.

**Boundaries matter when they determine:** who owns a rule, who may depend on whom, what data crosses contracts, and which details can change independently.

## 3. The classic four circles are a map of policies and mechanisms

A common rendering of Clean Architecture uses four circles:

1. **Entities:** core business rules, invariants, and models, typically valuable beyond any single UI flow.
2. **Use Cases:** application-specific policies orchestrating steps to satisfy an actor's goal.
3. **Interface Adapters:** data and protocol translation between use cases and the outside world, e.g., HTTP controllers, presenters, persistence adapters.
4. **Frameworks & Drivers:** mechanism details such as web frameworks, database drivers, UI frameworks, SDKs, and runtime infrastructure.

This is **a reference model**. A practical adapter can contain driver calls directly, so a separate package purely for "Frameworks & Drivers" is not always necessary. Likewise, a small policy may not warrant a separate entity folder if there is no substantive separation of responsibility from the use case.

```mermaid
flowchart LR
    FW["Framework / Driver<br/>SQL, HTTP, SDK"] --> AD["Interface Adapters<br/>mapping and communication"]
    AD --> UC["Use Cases<br/>application policy"]
    UC --> EN["Entities / Domain<br/>core rules"]
```

Arrows represent **source-code dependencies**, not necessarily runtime call flow. In an architecture using interfaces/ports, a SQL adapter can be called by a use case at runtime, while the adapter's source depends on a port owned by application. As a result, the use case never imports the SQL adapter.

### 3.1. Principles that must hold regardless of layer count

- **Domain knows no technical details:** it does not take web framework `Request` objects, ORM entities, SQL rows, or SDK objects to apply business rules.
- **Application policies do not depend on peripheral implementations:** use cases express required capabilities through inner contracts whenever I/O is needed.
- **Data crossing boundaries has clear semantics:** inbound adapters convert HTTP/CLI/events into use case inputs; outbound adapters convert database/SDK types into domain/application-friendly types.
- **Wiring happens at the boundary:** the composition root may know concrete adapters, configuration, and frameworks to assemble a runnable system.
- **Testing matches each responsibility:** test domain/use case rules independently of infrastructure; test adapters to verify mapping and real integration.

These principles matter far more than forcing every project to have four directory levels.

### 3.2. What is flexible

You can combine very small responsibilities in one file, introduce intermediate policy layers as rules grow complex, organize by business capability, or colocate adapters inside each module. You can also extract a shared domain library when stable shared contracts exist.

However, **reducing folder count is not a license to invert dependencies**. Placing domain logic and a SQL adapter in the same file can still force them to change together. Evaluate import sources, data types, and ownership before merging.

## 4. Example 1: a pure capability needing only a simple boundary

Suppose an e-commerce app needs cart quoting. Current confirmed requirements:

- Each line item has a non-negative VND unit price and a positive integer quantity.
- If the subtotal is 500,000 VND or more, apply a 5% discount; otherwise, no discount.
- Output includes subtotal, discount amount, and total payable.
- No database or external service access is needed to compute the quote.

A sensible layout can have just two parts:

```text
src/
  pricing/
    quote.ts        # pure quoting rules and operation
    http-route.ts   # HTTP validation/mapping; depends on quote.ts
  main.ts           # application entrypoint
```

The business function can be written clearly without unnecessary classes or interfaces:

```ts
// pricing/quote.ts
export type CartLine = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

export type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export function quoteCart(lines: readonly CartLine[]): Quote {
  if (
    lines.length === 0 ||
    lines.some(
      (line) =>
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
    )
  ) {
    throw new Error("Invalid cart");
  }

  const subtotal = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  if (!Number.isSafeInteger(subtotal)) {
    throw new Error("Amount out of range");
  }

  const discount =
    subtotal >= 500_000 ? Math.floor(subtotal * 5 / 100) : 0;

  return {
    subtotalVnd: subtotal,
    discountVnd: discount,
    totalVnd: subtotal - discount
  };
}
```

A cart with two items priced at 300,000 VND produces `subtotalVnd = 600_000`, `discountVnd = 30_000`, `totalVnd = 570_000`. The function depends on no HTTP, ORM, or framework, so it can be called from REST, CLI, or a pure test.

In this version, simple domain policy and application operation can live together in `quote.ts` because there is no multi-component orchestration yet. If later a flow fetches membership tiers, applies promo codes, and persists quotes, there will be a real reason to separate entities/domain policies from a use case.

**What is already protected:** the HTTP route does not decide discount policy; changing JSON/request formats will not force edits to `quoteCart`.

**What is not needed yet:** `QuoteRepository`, `QuoteFactory`, `IQuoteService`, and four empty folders. No external dependency or real variation justifies those abstractions.

### 4.1. Testing at the policy level without booting an application layer

```ts
// pricing/quote.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { quoteCart } from "./quote";

test("cart of 600,000 VND receives 5% discount", () => {
  assert.deepEqual(
    quoteCart([{ unitPriceVnd: 300_000, quantity: 2 }]),
    { subtotalVnd: 600_000, discountVnd: 30_000, totalVnd: 570_000 }
  );
});

test("rejects quantity of 0", () => {
  assert.throws(
    () => quoteCart([{ unitPriceVnd: 100_000, quantity: 0 }]),
    /Invalid cart/
  );
});
```

Notice that the test invokes the policy directly without mocking an HTTP controller. Testing that the HTTP adapter validates JSON, handles errors, and maps results should be done separately; that does not dictate how many folders the domain has.

## 5. Example 2: enrollment workflow with genuine data dependencies

Later, the learning platform adds course enrollment, where a use case must:

1. Find the prerequisite courses for the requested course.
2. Fetch the list of courses the learner has completed.
3. Check business eligibility.
4. Record an enrollment if valid.
5. Return an outcome for the HTTP/CLI adapter to translate into an appropriate response.

Because persistence data is involved, we need a boundary between **policy** and **read/write mechanisms**. The directory layout can use three groups inside the `enrollment` module plus a shared bootstrap:

```text
src/
  enrollment/
    domain/
      eligibility.ts
    application/
      enroll-learner.ts
    adapters/
      http/
        enrollment-handler.ts
      persistence/
        sql-course-catalog.ts
        sql-learning-history.ts
        sql-enrollment-store.ts
  bootstrap/
    main.ts
```

The `adapters/persistence` folder uses the SQL driver directly inside implementations, so a fourth directory purely for drivers is not needed yet. What matters is that `domain/` and `application/` never import `adapters/`.

### 5.1. Domain holds the eligibility rule

```ts
// enrollment/domain/eligibility.ts
export function hasAllPrerequisites(
  requiredCourseIds: readonly string[],
  completedCourseIds: readonly string[]
): boolean {
  const completed = new Set(completedCourseIds);
  return requiredCourseIds.every((courseId) => completed.has(courseId));
}
```

The function answers only the business question: have all prerequisite courses been completed? It does not care whether data came from SQL, a CSV file, or an API. With an empty prerequisite list, `every` returns `true`, matching the policy "no prerequisites means prerequisite condition is satisfied"; other rules like course openness or access permissions can be added when required.

### 5.2. Use case defines the exact I/O capabilities needed

```ts
// enrollment/application/enroll-learner.ts
import { hasAllPrerequisites } from "../domain/eligibility";

export interface CourseCatalog {
  requiredCourses(courseId: string): Promise<readonly string[]>;
}

export interface LearningHistory {
  completedCourses(learnerId: string): Promise<readonly string[]>;
}

export interface EnrollmentStore {
  save(learnerId: string, courseId: string): Promise<void>;
}

export type EnrollInput = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{ status: "ENROLLED" }>
  | Readonly<{ status: "REJECTED"; reason: "PREREQUISITES" }>;

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly history: LearningHistory,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(input: EnrollInput): Promise<EnrollResult> {
    const [required, completed] = await Promise.all([
      this.courses.requiredCourses(input.courseId),
      this.history.completedCourses(input.learnerId)
    ]);

    if (!hasAllPrerequisites(required, completed)) {
      return { status: "REJECTED", reason: "PREREQUISITES" };
    }

    await this.enrollments.save(input.learnerId, input.courseId);
    return { status: "ENROLLED" };
  }
}
```

The three ports express **the use case's needs**: reading prerequisites, reading learning history, and saving enrollment. They mention no tables, ORMs, transaction APIs, or `HttpRequest`. Even with only one SQL implementation, those ports are justified: the database is a real external dependency, and the use case needs to be tested and changed independently of it.

The whole system does not need three generic repositories matching these three ports. Each port has just the method needed for the current behavior; application owns the contract, and adapters choose how to implement it.

### 5.3. Adapter hides SQL details and record structure

```ts
// enrollment/adapters/persistence/sql-learning-history.ts
import {
  type LearningHistory
} from "../../application/enroll-learner";

type EnrollmentDb = {
  findCompletedCourseRows(
    learnerId: string
  ): Promise<readonly { course_code: string }[]>;
};

export class SqlLearningHistory implements LearningHistory {
  constructor(private readonly db: EnrollmentDb) {}

  async completedCourses(learnerId: string): Promise<readonly string[]> {
    const rows = await this.db.findCompletedCourseRows(learnerId);
    return rows.map((row) => row.course_code);
  }
}
```

`SqlLearningHistory` depends on `LearningHistory` defined by application. Conversely, `EnrollLearner` depends only on interfaces and the domain function. Other SQL adapters implement `CourseCatalog` and `EnrollmentStore` in the same direction.

The composition root instantiates concrete implementations:

```ts
// bootstrap/main.ts — illustrative wiring code
const enrollLearner = new EnrollLearner(
  new SqlCourseCatalog(db),
  new SqlLearningHistory(db),
  new SqlEnrollmentStore(db)
);
const handler = new EnrollmentHttpHandler(enrollLearner);
```

In a real application, `db`, the adapter classes, and `EnrollmentHttpHandler` are imported and instantiated in bootstrap. This snippet intentionally illustrates only the spot permitted to know interfaces, implementations, and protocols together.

### 5.4. Dependency direction remains consistent

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["Application<br/>EnrollLearner + 3 ports"]
    SQL["SQL adapters"] --> APP
    APP --> DOMAIN["Domain<br/>hasAllPrerequisites"]
    BOOT["Composition root"] --> HTTP
    BOOT --> SQL
    BOOT --> APP
```

**At runtime**, `EnrollLearner` invokes a `SqlLearningHistory` instance. **At compile time**, only `SqlLearningHistory` imports the `LearningHistory` port; the use case never imports the SQL adapter. That is dependency inversion at a real I/O boundary.

### 5.5. Testing the use case with fake ports

```ts
// enrollment/application/enroll-learner.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EnrollLearner,
  type CourseCatalog,
  type LearningHistory,
  type EnrollmentStore
} from "./enroll-learner";

test("does not save enrollment when prerequisites are missing", async () => {
  const courses: CourseCatalog = {
    requiredCourses: async () => ["intro-to-programming"]
  };
  const history: LearningHistory = {
    completedCourses: async () => []
  };
  let saved = false;
  const enrollments: EnrollmentStore = {
    save: async () => {
      saved = true;
    }
  };

  const result = await new EnrollLearner(
    courses,
    history,
    enrollments
  ).execute({ learnerId: "learner-1", courseId: "advanced-architecture" });

  assert.deepEqual(result, {
    status: "REJECTED",
    reason: "PREREQUISITES"
  });
  assert.equal(saved, false);
});
```

This test needs no SQL driver or HTTP server. We verify the policy "do not enroll when prerequisites are missing," while the SQL adapter's mappings and queries must be verified by separate integration tests.

**Example limitations:** if the system must prevent duplicate enrollments, maintain correctness when prerequisite data changes concurrently, or write across multiple tables in one transaction, invariants and transaction boundaries must be established at storage. Having ports alone does not solve race conditions or data atomicity.

## 6. Choosing structure by scale and reasons to change

There is no rigid lookup table saying "small app = two layers, large app = four layers." The following scenarios serve as starting points to consider:

| Context | Potentially suitable structure | Rationale |
| --- | --- | --- |
| Pure calculation tool, no I/O | One module with domain functions/policies; thin CLI/HTTP wrapper if any | No repositories, interfaces, or containers needed yet |
| REST API with one business flow and SQL storage | Domain/application, inbound/outbound adapters, bootstrap; folders can merge if tiny | Database and HTTP are already dependencies worth isolating |
| Multi-feature modular monolith | `features/enrollment/{domain,application,adapters}`, `features/billing/{...}` | Keeps code for one capability together; avoids oversized global folders |
| Complex business with multiple independent rules | Explicit entities, value objects, domain policies, application workflows, ports/adapters | Invariants and use cases evolve on different lifecycles |
| Multiple channels: REST, CLI, events | Multiple inbound adapters sharing use cases and internal models | Avoids duplicating policies per transport |
| Multiple real payment/storage providers | Use-case-shaped ports, multiple outbound adapters, appropriate wiring | Avoids coupling to individual vendor SDKs/contracts |
| Multiple teams and business areas with distinct ownership | Clear module boundaries; extract packages or deployables once benefits are proven | Limits change propagation; deployment is a separate decision |

Evaluate each feature individually, because a `pricing` module might only need one domain function while `enrollment` has several use cases and adapters. **Not every module in the same repository must have an identical directory tree.**

## 7. Organize by global layers or by feature?

Both layouts below can adhere to Clean Architecture as long as import direction is preserved.

### 7.1. By global layers

```text
src/
  domain/
    pricing/
    enrollment/
  application/
    pricing/
    enrollment/
  adapters/
    http/
    persistence/
  bootstrap/
```

Pros: makes responsibility kinds easy to see at small scale and simplifies certain package-level import rules. Cons: as features grow, code for a single business area scatters; `adapters/` or `application/` grow huge, obscuring team ownership.

### 7.2. By feature/module with local layers

```text
src/
  modules/
    pricing/
      domain/
      application/
      adapters/
    enrollment/
      domain/
      application/
      adapters/
  bootstrap/
```

Pros: behaviors, tests, and adapters for one business capability sit together; team ownership and feature-level changes are clear. Cons: requires explicit inter-module communication conventions so `enrollment/adapters` does not read `pricing`'s database directly or import another module's internals.

**The choice is not about which tree looks prettier.** Base it on code discoverability, invariant ownership, change cadence, and import paths. With a feature-based layout, public APIs, linter rules, or dependency graph rules can forbid reaching into another module's internal adapters or files.

### 7.3. When splitting by feature, dependencies have two classification axes

Distinguish between:

1. **Within a feature:** adapters point into application; application points into domain. Domain does not depend on adapters/frameworks.
2. **Between features:** one module uses only another module's public contract when a genuine business relationship exists. Never allow packages in the application layer to freely reach into another feature's internals just because "they are in the same layer."

For example, if `enrollment` needs to verify that a learner paid for a plan, it should do so through a clearly defined capability contract such as `SubscriptionEntitlementReader`, or via a managed API/event; it should not query the `billing.subscriptions` table owned by `billing`. Introducing that contract has a clear reason: the entitlement verification capability is required by the use case.

## 8. When to merge layers, and when to add layers?

### 8.1. Merge when responsibilities are genuinely simple

Consider merging code when separated pieces act solely as pass-throughs:

```ts
// Multiple intermediate layers adding no rules:
class PriceFacade {
  constructor(private readonly manager: PriceManager) {}
  getQuote(input: QuoteInput) {
    return this.manager.getQuote(input);
  }
}

class PriceManager {
  constructor(private readonly calculator: PriceCalculator) {}
  getQuote(input: QuoteInput) {
    return this.calculator.getQuote(input);
  }
}
```

If `Facade` and `Manager` perform no protocol translation, control no transactions, orchestrate no use case, and own no policy, they merely lengthen the reading path. One function or application service with clear responsibility is better.

Merging layers **does not** mean pushing enrollment eligibility checks into an HTTP controller, or passing `Prisma.User` into a domain policy. Those merges create wrong-way dependencies.

### 8.2. Add a layer or boundary when a concrete force for change exists

Meaningful signals include:

- Multiple inbound channels (REST, CLI, event consumers) need to share one policy without duplication.
- A use case begins coordinating transactions or multiple adapters; domain policies must be separated from workflow.
- A new SDK/database arrives and its types, errors, and lifecycle must be hidden from use cases.
- A set of business rules has invariants that must be protected across multiple entry points.
- Two business capabilities release or change independently and currently cause cross-module edits.
- An external system makes tests slow or flaky; a small port enables testing the use case in isolation.

The change may justify adding a package, interface, or adapter—not necessarily adding another **global architectural circle**.

### 8.3. Do not use class count or folder count as a metric

A project with 20 classes does not inherently have a better architecture than one with 5 classes. A class with one implementation is not automatically redundant either: a repository port keeps SQL out of application, which brings real value. Likewise, a module with few classes can still be tightly coupled if it uses database models or global state everywhere.

Better metrics are **blast radius of changes, test independence, clarity of responsibilities, and adherence to the Dependency Rule**.

## 9. Anti-patterns from blindly copying four folders

| Symptom | Why is it dangerous? | Fix |
| --- | --- | --- |
| `entities/` contains ORM entities with framework decorators | Pulls infrastructure dependencies into core policies | Keep domain models independent; map ORM models inside adapters |
| `use-cases/` imports concrete `SqlRepository` | Use cases are coupled to the implementation | Create an outbound port owned by application; adapters implement it |
| `interface-adapters/` is a mixed bag of every feature | Hard to tell who owns logic or change one feature safely | Group adapters by feature or capability, keeping public contracts clear |
| `frameworks-and-drivers/` contains only pointless pass-through wrappers | Complexity grows without creating a real boundary | Put drivers directly inside appropriate adapter implementations |
| Every use case has `IUseCase` and `UseCaseImpl` just for the pattern | More names without reducing coupling | Use a concrete class/function when inbound adapters can rely on a stable use case contract |
| Every feature has four folders even when three are empty | Bloated structure; learners confuse folders with responsibilities | Only create packages/folders that hold real code and genuine boundaries |
| Turning a pure domain function into its own microservice | Adds network calls, retries, partial failures, distributed data | Start with logical modules; split deployables only when clear requirements warrant it |
| Layering folders while modules freely import each other's internals | Unintended cross-dependencies and wide change propagation | Enforce module public APIs, import rules, and data ownership |

### 9.1. Watch out for the terms "domain model" and "database model"

Naming a class `UserEntity` does not make an ORM class a domain entity. Inspect its behavior, invariants, and dependencies. If the class carries SQL annotations, lazy-loading collections, or transaction session hooks, keeping it in the infrastructure data layer is safer; the application can map it to an appropriate domain type.

### 9.2. Watch out for the `shared` layer

A large `shared/` folder holding miscellaneous utilities easily becomes a hidden coupling hub between modules. Share only genuinely stable concepts with clear ownership. For distinct business rules, accepting a bit of early code duplication is often safer than binding two features to a premature shared abstraction.

## 10. Process for choosing and adjusting layers as the system evolves

### Step 1. Identify core policies

List invariants and rules: "Learners missing prerequisites cannot enroll," "Carts from 500,000 VND get 5% off." Identify what stays true if UI, database, or framework changes. Those are candidates for domain policies.

### Step 2. Identify real use cases

Write out actors, inputs, outputs, expected errors, and orchestration steps. If everything is a pure calculation, a function suffices. If there is a workflow reading data, validating, and persisting, a dedicated use case has a clear role.

### Step 3. Map current dependencies

Mark HTTP, queues, databases, SDKs, filesystems, and other business modules. If application imports `PrismaClient` or `HttpRequest`, that needs fixing. If domain function A merely calls domain function B, you do not automatically need an interface between them.

### Step 4. Create boundaries where isolation is genuinely needed

Separate inbound adapters when protocols exist, outbound ports when I/O requires inverting dependencies, and domain policies when invariants need protection. Place ports on the side needing the capability and name them in business terms: `LearningHistory.completedCourses` is more meaningful than `DatabaseGateway.query`.

### Step 5. Pick a directory layout convenient for the team

With few features, global layer organization can be easy to read. With many features and clear ownership, feature/module organization is usually more convenient. In either style, logical boundaries are enforced by interfaces, imports, and data contracts; folders only support those rules.

### Step 6. Test with hypothetical changes

Try three scenarios: swap REST for CLI; swap SQL for an API; change the discount rule. See which code files must change. A system with sound boundaries keeps protocol, technology, and policy edits inside their respective areas, unless requirements genuinely alter contracts.

### Step 7. Protect dependency direction with tools and tests

Use import rules, linters, dependency graphs, or package visibility to block `domain → adapters`, `application → framework`, and inter-module cycles. Write unit tests for policies/use cases using fake ports, and integration tests for SQL, HTTP, and I/O contracts.

### Step 8. Refactor when structure no longer reflects the business

When a module grows too large or parts evolve independently, split along real responsibilities, move adapters, and update public APIs. When a layer only forwards calls with no reason to exist, merge it away. Adding or removing layers is normal maintenance, not a sign that Clean Architecture failed.

## 11. Applied exercise: three systems, three structures

Consider three contexts within the same learning platform:

**Context A — Internal grade calculator:** takes a validated list of scores and weights and returns a weighted average; stores no data and calls no external systems.

**Context B — Course enrollment:** enforces prerequisite rules, reads learning history from SQL, persists enrollment, and returns an HTTP response.

**Context C — Course refund:** checks refund policies, fetches transactions, calls an external payment gateway, writes ledger entries, and emits audit events. Has strict requirements for retries, idempotency, and data consistency.

**Task:** For each context, sketch its responsibility groups/modules; explain where ports/adapters are needed; draw key import directions; choose testing approaches; and point out one abstraction at risk of premature creation.

**Reference solution direction:**

| Context | Reasonable structure | Boundaries and testing |
| --- | --- | --- |
| **A** | One `grading` module with domain functions, plus thin CLI/HTTP wrapper if needed | Test pure formulas; no repository or multi-algorithm strategy needed before variants exist |
| **B** | `enrollment` module with domain policy, application use case, HTTP and SQL adapters, bootstrap | Ports for reading progress and saving enrollment owned by application; unit tests with fakes, SQL/HTTP integration tests |
| **C** | `refund` module with domain refund policy, orchestrating use case, payment/ledger/event adapters, and transaction/outbox per consistency contract | Needs clear I/O contracts, idempotency, error handling; test policies, retries/integration, and failure modes |

In **C**, having multiple adapters does not automatically mean adding microservices or splitting every step into multiple "manager" layers. Transaction, idempotency, and event/outbox designs should flow from real consistency needs, not from wanting more circles on a diagram.

## 12. Structure review checklist before finalizing

For each module, answer:

1. **Where is the policy?** Can a reader find entities, invariants, and business rules without reading HTTP handlers or SQL queries?
2. **What does the use case orchestrate?** Is there real application work, or just a pointless forwarding wrapper?
3. **Which way does source code depend?** Do domain/application import frameworks, adapters, specific drivers, or database models?
4. **Which ports solve real dependencies?** Does each interface serve a genuine I/O, testing, or module-contract need?
5. **Is data mapped at boundaries?** Are `Request`, ORM models, or SDK responses passed deep into policies?
6. **Is the module cohesive around the business?** Do parts inside the same module change for related reasons?
7. **Does the directory layout support maintenance?** Does finding all enrollment behavior require jumping across unwieldy global folders?
8. **Can it be tested independently?** Can policies/use cases be tested without running a web server, SQL, or external SDKs?
9. **Is the cost of an extra layer worth it?** Does the new layer hold a distinct responsibility or just pass calls along?
10. **When requirements change, can the structure adapt?** Can you add adapters, ports, or split modules while keeping core dependency rules intact?

These are evaluation questions, not a scoring system optimizing file counts.

## 13. Conclusion

Clean Architecture separates **business policies** from **communication and storage mechanisms** via boundaries with consistent dependency direction. The four reference circles help clarify responsibilities, yet **they are not a mandatory template of four folders, four packages, four projects, or four services**.

For a pure calculation, one policy module and a thin interface adapter may be enough. When real workflows and I/O appear, add use cases and appropriate ports/adapters. As the system grows, organize by feature, split modules, or introduce deployment boundaries when change rates, ownership, and operational needs justify them.

**The decisive question is not "do we have all four layers yet?", but "which volatile details are our business rules protected from, and how does each existing boundary make the system easier to change, test, or understand?"**
