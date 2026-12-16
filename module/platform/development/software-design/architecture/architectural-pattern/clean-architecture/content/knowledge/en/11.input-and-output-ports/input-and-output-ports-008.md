# Avoiding Mechanical Per-Class Interface Mirroring and One-Size-Fits-All Ports

In **Clean Architecture**, we are often advised to place interfaces in inner rings and implement them in outer rings. That advice can be misinterpreted in two opposite ways: **every class must have an identical mirror interface** or **every use case must share one giant repository/port**. Both increase complexity without necessarily protecting business policy.

An expense management system has two features: **viewing an expense overview** and **approving an expense**. Viewing needs only a few read fields; approving must rehydrate the entity, check permissions and transition state, and then perform a conditional write to prevent lost updates under concurrent approvals. If both depend on an `IExpenseRepository` packed with `findAll`, `create`, `delete`, `approve`, `reject`, `getReport`, and dozens of other methods, each use case is forced to depend on capabilities it never uses.

Conversely, creating `IExpenseEntity` for `ExpenseEntity`, `IGetExpenseOverview` for every tiny class, and writing wrapper classes that merely forward every method without any real dependency boundary fills the codebase with ceremony rather than genuine contracts.

This lesson belongs to the **Input and Output Ports** chapter. Its goal is to design **ports driven by consumer needs**, preserve the **Dependency Rule**, apply the **Interface Segregation Principle (ISP)**, and avoid ritualistic abstraction.

After studying this lesson, you can:

- Explain **input ports**, **output ports**, **gateway ports**, **presenter boundaries**, and the role of adapters.
- Distinguish **architecturally valuable interfaces** from mechanical per-class mirror interfaces.
- Design minimal ports around the goals and guarantees of **each use case**, avoiding module-wide "god ports".
- Determine when multiple use cases may **share a small port** and when they should stay separate.
- Build both viewing and approving expense use cases in TypeScript with distinct read and approval ports implemented by **the same SQL adapter**.
- Write use-case unit tests, adapter contract tests, dependency checks, and refactor bloated repositories safely.

## 1. Two Extremes to Avoid When Designing Interfaces

### 1.1. Every Class Has a Mirror Interface

Example:

~~~ts
interface IExpenseClaim {
  approve(actorId: string): void;
  getStatus(): string;
}

class ExpenseClaim implements IExpenseClaim {
  // Single implementation, and this is a domain entity.
  // No outward dependency exists here to invert.
}
~~~

Here `IExpenseClaim` merely duplicates the entity's API. Without polymorphism or an actual boundary, this interface **does not make the system follow Clean Architecture**. It forces readers to open two files to understand behavior that belongs in one place.

Another variant:

~~~ts
interface IExpenseFormatter {
  format(expense: ExpenseClaim): string;
}

class ExpenseFormatter implements IExpenseFormatter {
  format(expense: ExpenseClaim): string {
    return expense.id;
  }
}
~~~

When there is no policy variation and no external dependency to invert, a pure function suffices. The **presence of an interface** is not evidence of an architectural boundary.

### 1.2. One Interface Containing Every Capability

~~~ts
interface IExpenseRepository {
  findById(id: string): Promise<ExpenseClaim | null>;
  findAll(): Promise<ExpenseClaim[]>;
  search(query: unknown): Promise<ExpenseClaim[]>;
  create(expense: ExpenseClaim): Promise<void>;
  update(expense: ExpenseClaim): Promise<void>;
  delete(id: string): Promise<void>;
  approve(id: string): Promise<void>;
  reject(id: string): Promise<void>;
  exportCsv(): Promise<string>;
  generateAuditReport(): Promise<string>;
}
~~~

A use case that only displays an expense overview ends up depending on an interface capable of deleting, approving, and exporting reports. Any new adapter implementing this interface must handle every method, even if it only serves read data.

The problem is not merely "too many lines". It is **coupling of capabilities and reasons to change**:

- Changing CSV reporting can force changes to a port imported by the approval use case.
- Unit-test fakes must stub dozens of unrelated methods or resort to type casts to ignore them.
- Read-only adapters are forced to carry write methods, leading to "not implemented" stubs.
- A generic `Repository` name hides vital requirements such as **version-checked atomic approval**.
- Clients can easily call overly broad methods like `update(expense)`, bypassing operation-specific business boundaries.

**The goal is not one method per interface.** The goal is that **each client knows only the capabilities it needs**, and methods within a port share **cohesive meaning**.

## 2. A Port Is a Contract at a Dependency Boundary

A **port** expresses how an inner component communicates with another component without knowing outer technologies. An **adapter** translates or implements a port contract to work with HTTP, CLI, SQL, message brokers, SDKs, or UIs.

In Clean Architecture, terminology varies slightly across sources:

| Term | Role | Example |
| --- | --- | --- |
| **Input port / input boundary** | Contract an input adapter calls to execute an application goal | `ApproveExpenseInputBoundary.execute(input)`. |
| **Interactor / use case** | Executes application workflow; calls entities, domain policy, and output ports | `ApproveExpense.execute()`. |
| **Output/gateway port** | External capability needed by the core, e.g., persistence, notifications, clock | `ApprovalExpenseStore.saveApprovalIfVersion()`. |
| **Output boundary / presenter port** | In some Clean Architecture variants, interface through which the interactor supplies outcomes to a presenter | `ApprovalPresenter.present(result)`. |
| **Input adapter** | Converts protocol requests into input DTOs and calls the use case | HTTP controller, CLI command, message handler. |
| **Output adapter** | Implements gateway/presenter ports or maps results to technology | SQL gateway, SMTP adapter, HTTP presenter. |
| **Composition root** | Instantiates concrete adapters and wires them into use cases | Application bootstrap. |

"Output port" is sometimes used broadly for **outbound gateways** (database/clock/payment), while some diagrams reserve "output boundary" for **presenters**. Agree on naming conventions within your project; **semantics and dependency direction matter more than labels**.

### 2.1. The Dependency Rule Is Central

When `ApproveExpense` needs to load and persist data, application can define `ApprovalExpenseStore`. `SqlExpenseAdapter` in the outer layer imports and implements that interface.

~~~mermaid
flowchart TB
  subgraph OUT["Outer Layers: Interface Adapters / Infrastructure"]
    HTTP["HTTP Controller"]
    CLI["CLI Adapter"]
    SQL["SqlExpenseAdapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application / Use Cases"]
    IN1["GetExpenseOverviewInputBoundary"]
    IN2["ApproveExpenseInputBoundary"]
    READ["ExpenseOverviewReader"]
    WRITE["ApprovalExpenseStore"]
    U1["GetExpenseOverview"]
    U2["ApproveExpense"]
  end
  subgraph DOM["Domain"]
    CLAIM["ExpenseClaim Entity"]
  end

  HTTP --> IN1
  HTTP --> IN2
  CLI --> IN2
  U1 -. "implements" .-> IN1
  U2 -. "implements" .-> IN2
  U1 --> READ
  U2 --> WRITE
  U2 --> CLAIM
  SQL -. "implements" .-> READ
  SQL -. "implements" .-> WRITE
  ROOT --> U1
  ROOT --> U2
  ROOT --> SQL
  ROOT --> HTTP
  ROOT --> CLI
~~~

Arrows show **source-code dependencies**, not runtime call order. Use cases call the SQL adapter through ports, yet **the adapter depends on inner contracts**. The inner layers never import Express, Prisma, or concrete SQL classes.

**One adapter may implement multiple ports; one port may have multiple adapters.** There is no 1:1 rule linking interfaces, classes, use cases, and adapters.

### 2.2. Ports Must Express the Caller's Needs

Compare:

~~~ts
// Mirrors technology, lacks business semantics:
interface ExpenseRepository {
  update(table: string, filter: unknown, values: unknown): Promise<number>;
}

// Expresses a capability needed from the adapter:
interface ApprovalExpenseStore {
  loadForApproval(id: string): Promise<LoadedApproval | null>;
  saveApprovalIfVersion(
    approved: ExpenseClaim,
    expectedVersion: number,
  ): Promise<"SAVED" | "CONFLICT">;
}
~~~

The second design states **needing an expense claim to apply approval rules** and **persisting only after checking its version**. Application needs no knowledge of `WHERE` clauses, transaction APIs, or ORM schemas.

In a real system, names might be `ExpenseApprovalGateway`, `ApprovalStore`, or `ExpenseApprovalRepository`. There is no mandatory `I` prefix. Check whether **the contract accurately captures the use case's needs and guarantees**.

## 3. Why ISP Matters to Clean Architecture

The **Interface Segregation Principle (ISP)** states: *clients should not be forced to depend on methods they do not use*. Here, a "client" may be a single use case or a group of use cases with genuinely identical needs—not necessarily an HTTP controller.

| Observed problem | Impact | Better design |
| --- | --- | --- |
| Read use case must import `save`, `delete` | Coupling and accidental misuse risk increase | `ExpenseOverviewReader` reads only view data |
| Approval use case receives only `update(entity)` | Fails to express version and state checks before commit | `saveApprovalIfVersion` carries atomic semantics |
| Reporting and approval share a 20-method port | Changing one flow breaks types/mocks in the other | Separate capabilities by need |
| Every single method becomes an isolated interface without checking collaboration | Excessive DI and files; hard to reason about shared transactions | Keep **cohesive** operations in one small port |
| Adapters forced to implement `UnsupportedOperation` | Interface promises what adapters cannot fulfill | Split ports around real capabilities or revisit boundaries |

ISP does not automatically mean one interface per method. For approving expenses, **loading for approval** and **version-checked approval persistence** fit cleanly in *one* port because they form a cohesive collaboration contract.

### 3.1. "Small Enough" Ports Are Judged by Semantics

Do not enforce an arbitrary cap like "at most three methods". Ask:

1. Do these methods serve the same **business purpose**?
2. Do current clients **genuinely use** all of them?
3. Would changing one method force unrelated callers to change?
4. Can adapters implement the entire contract without throwing "unsupported" errors?
5. Are critical behaviors like transactions/concurrency clear in names and specs?

If multiple clients depend on the same capability with **overlapping semantics and guarantees**, sharing one port can make sense. Merely touching the same `expenses` table does not make two use cases share a contract.

## 4. Start from Use-Case Behavior, Not Database Tables

Suppose the organization has two goals:

- **GetExpenseOverview:** an employee views the status and total amount of an expense they submitted.
- **ApproveExpense:** an authorized approver approves a pending expense; claimants cannot self-approve; the result must persist without overwriting concurrent updates.

Both work with expense data, yet the two use cases **require different capabilities**:

| Criterion | GetExpenseOverview | ApproveExpense |
| --- | --- | --- |
| Primary question | "What is the status of my expense?" | "Can this expense be approved and was the approval persisted?" |
| Inputs | Expense ID, viewer identity | Expense ID, approver identity and verified permissions |
| Read data | Small projection: ID, claimant, status, amount | Full entity to enforce invariants and state transitions |
| Domain behavior | May not need entity instantiation if read-only | `ExpenseClaim.approve()` protects approval rules |
| Writes | None | Conditional update checked by version |
| Guarantees | Never expose someone else's expense | No self-approval, no re-approval, no lost concurrent updates |
| Output port | `ExpenseOverviewReader` | `ApprovalExpenseStore` |
| Testing | Fake read port and visibility checks | Fake approval port, policy tests, concurrency integration tests |

A single shared `IExpenseRepository` "for convenience" blurs the distinction between **queries** and **commands**. You do not need full CQRS or separate physical databases; simply reflect **distinct read/write needs** in contracts.

### 4.1. Map Responsibilities Before Writing Interfaces

| Rule / need | Owner | Relevant port/adapter |
| --- | --- | --- |
| Expense amount must be positive | `ExpenseClaim` entity/value object | SQL adapter validates data when rehydrating; never alters policy |
| Only `PENDING` expenses can be approved | `ExpenseClaim.approve()` | `ApprovalExpenseStore` ensures atomic writes |
| Claimants cannot self-approve | Entity or domain policy; in the entity here | Use case passes authenticated actor |
| Caller must hold `expense:approve` permission | `ApproveExpense` use case | Input adapter authenticates actor; never trust self-asserted body permissions |
| Viewers see only their own expenses | `GetExpenseOverview` use case | `ExpenseOverviewReader` returns only needed projection |
| Check `version` and commit conditionally | Application defines guarantee; persistence implements | `ApprovalExpenseStore.saveApprovalIfVersion` |
| Map outcomes to HTTP `403/404/409` or CLI exit codes | Input/output adapters | Does not belong in domain entities |
| Instantiate SQL adapter and wire both use cases | Composition root | **Same adapter** may implement both ports |

## 5. End-to-End Example: Domain Entity Protects Approval Rules

Assumptions below serve this lesson, not any specific company's policies:

1. An expense has an ID, claimant, positive integer VND amount, and status `PENDING`, `APPROVED`, or `REJECTED`.
2. Only `PENDING` expenses can be approved.
3. The claimant cannot self-approve.
4. Approved expenses must store the approver ID; non-approved expenses have no approver ID.
5. Every write mutating an expense consistently checks/increments `version`.
6. The approval use case neither sends emails nor triggers payouts; adding external side effects requires separate transaction/outbox and idempotency design.

### 5.1. Entity Independent of Ports and Frameworks

~~~ts
// domain/expense-claim.ts
export type ExpenseStatus = "PENDING" | "APPROVED" | "REJECTED";

export type ExpenseSnapshot = Readonly<{
  id: string;
  claimantId: string;
  amountVnd: bigint;
  status: ExpenseStatus;
  approvedBy: string | null;
}>;

export class InvalidExpense extends Error {}
export class NotPending extends Error {}
export class SelfApprovalForbidden extends Error {}

export class ExpenseClaim {
  private constructor(
    public readonly id: string,
    public readonly claimantId: string,
    public readonly amountVnd: bigint,
    private state: ExpenseStatus,
    private approverId: string | null,
  ) {}

  static restore(snapshot: ExpenseSnapshot): ExpenseClaim {
    if (!snapshot ||
        typeof snapshot.id !== "string" || !snapshot.id.trim() ||
        typeof snapshot.claimantId !== "string" ||
        !snapshot.claimantId.trim() ||
        typeof snapshot.amountVnd !== "bigint" ||
        snapshot.amountVnd <= 0n ||
        !["PENDING", "APPROVED", "REJECTED"].includes(snapshot.status) ||
        (snapshot.status === "APPROVED") !==
          (typeof snapshot.approvedBy === "string" &&
           snapshot.approvedBy.trim().length > 0) ||
        (snapshot.status !== "APPROVED" && snapshot.approvedBy !== null)) {
      throw new InvalidExpense("Expense data violates invariants");
    }
    return new ExpenseClaim(
      snapshot.id, snapshot.claimantId, snapshot.amountVnd,
      snapshot.status, snapshot.approvedBy,
    );
  }

  approve(actorId: string): void {
    if (typeof actorId !== "string" || !actorId.trim()) {
      throw new InvalidExpense("Missing approver identity");
    }
    if (this.state !== "PENDING") throw new NotPending();
    if (this.claimantId === actorId) throw new SelfApprovalForbidden();

    this.approverId = actorId;
    this.state = "APPROVED";
  }

  get status(): ExpenseStatus {
    return this.state;
  }

  get approvedBy(): string | null {
    return this.approverId;
  }

  snapshot(): ExpenseSnapshot {
    return {
      id: this.id,
      claimantId: this.claimantId,
      amountVnd: this.amountVnd,
      status: this.state,
      approvedBy: this.approverId,
    };
  }
}
~~~

`ExpenseClaim` needs no `IExpenseClaim` interface just to "be clean architecture". It is a domain entity with concrete behavior and its own invariants. Controllers must never do `claim.status = "APPROVED"`; the use case invokes `claim.approve(verifiedActorId)`.

In production systems, consider a Money value object and approval audit history. `bigint` here models whole VND while avoiding floating-point precision issues; converting `bigint` for JSON/databases belongs to adapters.

## 6. Designing a Read Port Around the View Use Case's Needs

For `GetExpenseOverview`, instantiating a full entity just to display ID, total amount, and status may be unnecessary. Application can define a minimal **read model**:

~~~ts
// application/get-expense-overview.ts
import type { ExpenseStatus } from "../domain/expense-claim";

export type ExpenseOverviewRecord = Readonly<{
  id: string;
  claimantId: string;
  amountVnd: bigint;
  status: ExpenseStatus;
}>;

export interface ExpenseOverviewReader {
  findById(id: string): Promise<ExpenseOverviewRecord | null>;
}

export type GetExpenseOverviewInput = Readonly<{
  expenseId: string;
  actor: Readonly<{ employeeId: string }>;
}>;

export type GetExpenseOverviewResult =
  | Readonly<{
      ok: true;
      expenseId: string;
      amountVnd: string;
      status: ExpenseStatus;
    }>
  | Readonly<{ ok: false; code: "INVALID_INPUT" | "NOT_FOUND" }>;

export interface GetExpenseOverviewInputBoundary {
  execute(input: GetExpenseOverviewInput):
    Promise<GetExpenseOverviewResult>;
}

export class GetExpenseOverview
  implements GetExpenseOverviewInputBoundary {

  constructor(private readonly reader: ExpenseOverviewReader) {}

  async execute(
    input: GetExpenseOverviewInput,
  ): Promise<GetExpenseOverviewResult> {
    if (!input ||
        typeof input.expenseId !== "string" || !input.expenseId.trim() ||
        typeof input.actor?.employeeId !== "string" ||
        !input.actor.employeeId.trim()) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const record = await this.reader.findById(input.expenseId);
    // Return the same result whether missing or owned by someone else.
    if (record === null || record.claimantId !== input.actor.employeeId) {
      return { ok: false, code: "NOT_FOUND" };
    }

    return {
      ok: true,
      expenseId: record.id,
      amountVnd: record.amountVnd.toString(),
      status: record.status,
    };
  }
}
~~~

This is a **dedicated output port** tailored to the read use case's needs. It has **no** `save`, `delete`, or `approve`. Yet it does not require a separate SQL class just to "mirror" the interface; one infrastructure adapter can implement this port alongside others.

`GetExpenseOverviewInputBoundary` is likewise a design choice: helpful when HTTP, CLI, or presenters need to depend on a stable application API. If there is only one simple caller, using `GetExpenseOverview` directly can also make sense without violating the Dependency Rule.

**Security condition:** `actor.employeeId` must come from an authenticated adapter, never trusted from client input. The use case enforces object-level visibility; if managers or accountants should view multiple claims, introduce an intentional authorization policy rather than dropping guards in the adapter.

## 7. Designing a Command Port for the Approval Use Case

The approval use case needs more than a read model. It must:

1. Rehydrate `ExpenseClaim` to invoke `approve`.
2. Know the `version` that was read.
3. Persist `APPROVED` via an **atomic** conditional update.
4. Report clear outcomes for missing claim, unauthorized, self-approval, non-pending status, or write conflicts.

### 7.1. Approval Use Case Output Port

~~~ts
// application/approve-expense-ports.ts
import type { ExpenseClaim } from "../domain/expense-claim";

export type LoadedApproval = Readonly<{
  claim: ExpenseClaim;
  version: number;
}>;

export interface ApprovalExpenseStore {
  loadForApproval(id: string): Promise<LoadedApproval | null>;

  // SAVED only after status/approver and version updates
  // commit atomically. Every write path on this aggregate increments version.
  saveApprovalIfVersion(
    approved: ExpenseClaim,
    expectedVersion: number,
  ): Promise<"SAVED" | "CONFLICT">;
}

export class ExpenseStoreUnavailable extends Error {}
~~~

This signature does not mimic an ORM API. It states **the guarantees the application requires**. Both methods belong in one port because they are tightly cohesive steps of the approval use case—never split every two methods into two interfaces dogmatically.

**Caution:** `version` is persistence consistency metadata. Every write path on the same record must obey the version convention; an interface alone cannot prove concurrency safety.

### 7.2. Approval Input Boundary and Use Case

~~~ts
// application/approve-expense.ts
import {
  NotPending, SelfApprovalForbidden,
} from "../domain/expense-claim";
import type { ApprovalExpenseStore } from "./approve-expense-ports";

export type ApproveExpenseInput = Readonly<{
  expenseId: string;
  actor: Readonly<{
    employeeId: string;
    permissions: readonly string[];
  }>;
}>;

export type ApproveExpenseResult =
  | Readonly<{
      ok: true;
      expenseId: string;
      status: "APPROVED";
      version: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "SELF_APPROVAL"
        | "NOT_PENDING"
        | "VERSION_CONFLICT";
    }>;

export interface ApproveExpenseInputBoundary {
  execute(input: ApproveExpenseInput): Promise<ApproveExpenseResult>;
}

export class ApproveExpense implements ApproveExpenseInputBoundary {
  constructor(private readonly store: ApprovalExpenseStore) {}

  async execute(input: ApproveExpenseInput):
    Promise<ApproveExpenseResult> {

    if (!input ||
        typeof input.expenseId !== "string" || !input.expenseId.trim() ||
        typeof input.actor?.employeeId !== "string" ||
        !input.actor.employeeId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("expense:approve")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const loaded = await this.store.loadForApproval(input.expenseId);
    if (loaded === null) return { ok: false, code: "NOT_FOUND" };

    try {
      loaded.claim.approve(input.actor.employeeId);
    } catch (error) {
      if (error instanceof NotPending) {
        return { ok: false, code: "NOT_PENDING" };
      }
      if (error instanceof SelfApprovalForbidden) {
        return { ok: false, code: "SELF_APPROVAL" };
      }
      throw error; // Programming bugs/corrupted snapshots must not masquerade as input errors.
    }

    const outcome = await this.store.saveApprovalIfVersion(
      loaded.claim, loaded.version,
    );
    if (outcome === "CONFLICT") {
      return { ok: false, code: "VERSION_CONFLICT" };
    }

    return {
      ok: true,
      expenseId: loaded.claim.id,
      status: "APPROVED",
      version: loaded.version + 1,
    };
  }
}
~~~

The use case knows nothing about `Prisma.ExpenseWhereInput`, HTTP return types, or table names. It **owns the sequence** of validating input and permissions, loading the entity, calling domain behavior, persisting through the port, and returning results.

In a complete design, actor/permissions must come from a trusted authentication source. If approval rights depend on amount thresholds, departments, or org hierarchies, add a domain policy/authorization service called by the use case rather than hiding those rules inside `SqlExpenseAdapter`.

### 7.3. Outcomes and Errors Belong to Application, Not HTTP

| Use-case result | Meaning | Possible HTTP mapping | Possible CLI mapping |
| --- | --- | --- | --- |
| `ok: true` | Approval saved and version incremented | `200 OK` | Exit code `0` |
| `INVALID_INPUT` | Missing or malformed input | `400 Bad Request` | Print invalid arguments |
| `FORBIDDEN` | Actor lacks permission | `403 Forbidden` | Print unauthorized |
| `NOT_FOUND` | Expense not found | `404 Not Found` | Print not found |
| `SELF_APPROVAL` | Claimant attempted self-approval | `409 Conflict` or `403` per API contract | Print rule violation |
| `NOT_PENDING` | Expense is no longer pending | `409 Conflict` | Print invalid state |
| `VERSION_CONFLICT` | Record changed after read | `409 Conflict` | Reload and decide retry |

HTTP status codes and CLI exit codes are **adapter responsibilities**, never appearing in `ExpenseClaim` or `ApproveExpense`. When adding new channels, business contracts remain intact.

## 8. One SQL Adapter Can Implement Two Different Ports

Splitting interfaces by use-case needs **does not require** two databases, two connection pools, or two adapter classes. One SQL adapter can implement both `ExpenseOverviewReader` and `ApprovalExpenseStore` if that keeps the code tidy.

### 8.1. Adapter Example

~~~ts
// infrastructure/sql/sql-expense-adapter.ts (illustrative code)
import {
  ExpenseClaim,
  type ExpenseStatus,
} from "../../domain/expense-claim";
import type {
  ExpenseOverviewReader, ExpenseOverviewRecord,
} from "../../application/get-expense-overview";
import type {
  ApprovalExpenseStore, LoadedApproval,
} from "../../application/approve-expense-ports";

type ExpenseRow = Readonly<{
  id: string;
  claimant_id: string;
  amount_vnd: string; // DB driver returns whole-VND numeric string.
  status: ExpenseStatus;
  approved_by: string | null;
  version: number;
}>;

// Abstraction illustrating driver API in infrastructure, not a domain port.
interface ExpenseDbClient {
  readExpense(id: string): Promise<ExpenseRow | null>;
  approveIfPendingAndVersionMatches(input: {
    expenseId: string;
    approverId: string;
    expectedVersion: number;
  }): Promise<0 | 1>; // 1 only after transaction commits.
}

export class SqlExpenseAdapter
  implements ExpenseOverviewReader, ApprovalExpenseStore {

  constructor(private readonly db: ExpenseDbClient) {}

  async findById(id: string): Promise<ExpenseOverviewRecord | null> {
    const row = await this.db.readExpense(id);
    if (row === null) return null;
    return {
      id: row.id,
      claimantId: row.claimant_id,
      amountVnd: BigInt(row.amount_vnd),
      status: row.status,
    };
  }

  async loadForApproval(id: string): Promise<LoadedApproval | null> {
    const row = await this.db.readExpense(id);
    if (row === null) return null;
    return {
      claim: ExpenseClaim.restore({
        id: row.id,
        claimantId: row.claimant_id,
        amountVnd: BigInt(row.amount_vnd),
        status: row.status,
        approvedBy: row.approved_by,
      }),
      version: row.version,
    };
  }

  async saveApprovalIfVersion(
    approved: ExpenseClaim,
    expectedVersion: number,
  ): Promise<"SAVED" | "CONFLICT"> {
    if (approved.status !== "APPROVED" ||
        approved.approvedBy === null) {
      throw new Error("Adapter received unapproved entity");
    }

    const changed = await this.db.approveIfPendingAndVersionMatches({
      expenseId: approved.id,
      approverId: approved.approvedBy,
      expectedVersion,
    });
    return changed === 1 ? "SAVED" : "CONFLICT";
  }
}
~~~

This is **illustrative infrastructure code**, not a full SQL driver. `ExpenseDbClient` organizes DB calls for readability; in production, the adapter needs error mapping, snapshot checks, `version` validation, and explicit transaction configuration. `BigInt(row.amount_vnd)` is valid only when database data is a properly formatted integer string; malformed DB values must raise data errors rather than silently defaulting to `0`.

The key point is that **two small interfaces can share one concrete implementation**. If the adapter later grows large with reporting queries, you can still split it into separate infrastructure classes. Separating **application contracts** and dividing **adapter classes** are two distinct decisions.

### 8.2. SQL Must Fulfill Atomicity Guarantees

`approveIfPendingAndVersionMatches` can use:

~~~sql
UPDATE expense_requests
SET status = 'APPROVED',
    approved_by = :approverId,
    version = version + 1
WHERE id = :expenseId
  AND status = 'PENDING'
  AND version = :expectedVersion;
~~~

The adapter returns `SAVED` **only when** exactly one row was updated and committed. If zero rows matched, return `CONFLICT`; during the initial load the use case may have seen `PENDING`, yet another request approved or rejected before the write ran.

Necessary condition: **every write path for expenses** must check/increment `version` consistently. If a `reject` flow updates status without incrementing `version`, optimistic locking no longer upholds its promise. When multiple tables must change together, use proper transaction scope; fake-port unit tests cannot prove this.

### 8.3. Query Ports May Use Read Models Distinct from Aggregates

`ExpenseOverviewReader` returns a tiny projection; `ApprovalExpenseStore` returns an entity with invariants. That choice avoids hydrating an entire aggregate for a read-only screen.

However, **do not force every query into a flat read model**. If a read use case must evaluate complex domain rules or authorization logic needing aggregate behavior, hydrating the entity via an appropriate port can be right. Start from actual needs rather than a rigid dogma of "queries always return DTOs, commands always load entities".

## 9. Composition Root Wires Capabilities Instead of Mirroring One Interface per Class

~~~ts
// infrastructure/bootstrap.ts (illustrative code)
const dbClient = createExpenseDbClient(config.database);
const expenseGateway = new SqlExpenseAdapter(dbClient);

const getExpenseOverview = new GetExpenseOverview(expenseGateway);
const approveExpense = new ApproveExpense(expenseGateway);

registerExpenseHttpRoutes({
  getExpenseOverview,
  approveExpense,
});

registerApproveExpenseCli(approveExpense);
~~~

The composition root depends on both application and infrastructure to wire them. `GetExpenseOverview` sees only `ExpenseOverviewReader`; `ApproveExpense` sees only `ApprovalExpenseStore`. **There is no architectural reason forcing `SqlExpenseAdapter` to split into two classes merely because two ports exist.**

In unit tests, each use case receives a fake matching only the interface it needs. In production, both can share the same connection pool. Tomorrow, if the overview screen switches to a search index, simply inject a different read adapter into `GetExpenseOverview`; the approval contract and SQL transactions stay untouched.

### 9.1. Interfaces May Be Used for Input Boundaries, Yet Not Always Required

For example, having both HTTP and CLI invoke `ApproveExpenseInputBoundary` gives a good reason to maintain an explicit input contract. Conversely, if a pure domain helper has one implementation and is not a substitution point, consider using a function or class directly.

**Interface count is not a Clean Architecture scorecard.** Real value means: inner layers are technology-independent, clients depend only on required capabilities, and changing a mechanism does not force changing business policy.

## 10. When Does Sharing a Port Make Sense?

"Avoiding one-size-fits-all ports" **does not prohibit sharing ports**. A stable capability with consistent semantics can be used by multiple use cases.

| Scenario | Can it be shared? | How to evaluate |
| --- | --- | --- |
| Two use cases need `Clock.now()` with identical time semantics | Usually yes | All callers agree on timezone/precision/source, no side effects |
| Several use cases write domain audit records under one contract | Possibly | Explicitly specify durability, errors, correlation, and transactions |
| List view and detail view need very different projections | Not required | Separate if one client gets dragged into another's schemas/filters |
| Approval and rejection both use version preconditions | Worth considering | Can share a clear state-transition write capability **if** it never turns into an unguarded setter |
| Every use case accesses the `expenses` table | Insufficient reason | Same table does not mean same contract |
| Multiple use cases need `save(entity)` with differing transaction guarantees | Do not merge vaguely | Differing postconditions/atomicity mean distinct capabilities |

### 10.1. General Criteria for Sharing

Share only when **all** of these hold:

1. **Same input/output meaning**, not two concepts that accidentally share field types.
2. **Same guarantees and error semantics**: atomicity, idempotency, consistency, durability where relevant.
3. **Same reasons to change**: modifying the contract is a business/technical decision relevant to all clients.
4. **Clients genuinely need** every method on the port.
5. No adapter ends up throwing "not supported" for some clients.

If a port is used by only one use case, that is not a flaw. **A single use case is a valid consumer.** Conversely, if three use cases genuinely share the exact same small abstraction, duplicating three identical interfaces creates needless redundancy.

### 10.2. Name After Capabilities, Not Historical Packaging

Instead of `ICommonRepository` or `IDataManager`, prefer names stating the contract clearly:

- `ExpenseOverviewReader` — reads projections for display screens.
- `ApprovalExpenseStore` — serves the approval flow with conditional writes.
- `Clock` — supplies time from a defined source.
- `PaymentAuthorizationGateway` — requests payment authorization with explicit statuses.
- `InvoiceNumberAllocator` — allocates invoice numbers with uniqueness guarantees if business rules require.

Clear names help reviewers spot boundaries. Yet do not turn every noun or simple function into an interface merely because it is easy to name.

## 11. Testing Ports from Two Perspectives

Every port has two distinct testing perspectives:

- **Client/use-case tests:** does the use case invoke the port and handle its outcomes properly? Fakes work well here.
- **Contract/integration tests:** does the adapter truly satisfy the port's semantics? Requires the real adapter against a controlled database, clock, or external service.

### 11.1. Unit-Testing the Read Use Case Needs Only a Tiny Fake

~~~ts
// application/get-expense-overview.test.ts (illustrative)
import { strict as assert } from "node:assert";
import {
  GetExpenseOverview,
  type ExpenseOverviewReader,
} from "./get-expense-overview";

const reader: ExpenseOverviewReader = {
  async findById() {
    return {
      id: "expense-100",
      claimantId: "employee-A",
      amountVnd: 125_000n,
      status: "PENDING",
    };
  },
};

const useCase = new GetExpenseOverview(reader);
const own = await useCase.execute({
  expenseId: "expense-100",
  actor: { employeeId: "employee-A" },
});
assert.deepEqual(own, {
  ok: true,
  expenseId: "expense-100",
  amountVnd: "125000",
  status: "PENDING",
});

const foreign = await useCase.execute({
  expenseId: "expense-100",
  actor: { employeeId: "employee-B" },
});
assert.deepEqual(foreign, { ok: false, code: "NOT_FOUND" });
~~~

This fake needs no `save`, `delete`, or `approve`; **ISP makes unit tests concise** without complex mocking frameworks.

### 11.2. Unit-Testing Approval Needs Only the Approval Port Methods

~~~ts
// application/approve-expense.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { ExpenseClaim } from "../domain/expense-claim";
import { ApproveExpense } from "./approve-expense";
import type { ApprovalExpenseStore } from "./approve-expense-ports";

const writes: string[] = [];
const store: ApprovalExpenseStore = {
  async loadForApproval() {
    return {
      claim: ExpenseClaim.restore({
        id: "expense-100",
        claimantId: "employee-A",
        amountVnd: 125_000n,
        status: "PENDING",
        approvedBy: null,
      }),
      version: 7,
    };
  },
  async saveApprovalIfVersion(claim, version) {
    writes.push(claim.id + ":" + version + ":" + claim.status);
    return "SAVED";
  },
};

const approve = new ApproveExpense(store);
const result = await approve.execute({
  expenseId: "expense-100",
  actor: {
    employeeId: "manager-B",
    permissions: ["expense:approve"],
  },
});

assert.deepEqual(result, {
  ok: true,
  expenseId: "expense-100",
  status: "APPROVED",
  version: 8,
});
assert.deepEqual(writes, ["expense-100:7:APPROVED"]);
~~~

To test **self-approval**, use a fake returning a claim whose `claimantId` matches `actor.employeeId` and verify `SELF_APPROVAL` while **never calling** `saveApprovalIfVersion`. To test conflicts, have the fake return `CONFLICT` and verify the use case returns `VERSION_CONFLICT` without reporting approval success.

### 11.3. Test and Guarantee Matrix

| Clause | Use-case unit test | Adapter contract/integration test |
| --- | --- | --- |
| Viewers see only their own claims | Fake reader, verify identical `NOT_FOUND` for missing and other-owner | Verify projection omits excess fields; verify mapping |
| Approvers must have permission | Actor lacking `expense:approve` never calls store | Input adapter verifies permissions from trusted source |
| Claimants cannot self-approve | Entity/use-case test returns `SELF_APPROVAL` | Can add DB constraint/transaction if other write paths exist |
| Only `PENDING` claims can be approved | Test `NotPending` on entity and use-case mapping | SQL `WHERE status='PENDING'` enforces condition at write time |
| Same stale version cannot succeed twice | Fake returns `CONFLICT` to test branch | Two competing updates against real DB; only one returns `SAVED` |
| Successful write increments version | Use case returns incremented version per contract | Re-read row and verify `version` and `approved_by` actually updated |
| VND amounts never lose precision | Test `bigint` and DTO serialization | Test storing/reading large numbers with real DB driver |
| Domain/application import no ORM | No mock needed | Static architecture tests/linters verify imports |

**Mocks cannot prove real transactions.** Use-case tests verify proper handling when ports keep their promises, whereas integration tests verify adapters actually uphold those promises in practice.

## 12. Refactoring Bloated Interfaces Without Breaking the System

Suppose an application currently shares `IExpenseRepository` across 15 use cases. Editing the interface directly causes wide blast radius; refactor incrementally around behavior instead.

1. **List actual clients:** which use cases import the interface and which methods do they call? Never guess from class names.
2. **Build a client–capability matrix:** e.g., View uses `findById`, Approve uses `findById` + `update`, Export uses `search`; note guarantees for each call.
3. **Spot semantic mismatches:** does `update` need optimistic locking? Does `findById` return an ORM model or read projection? These differences matter more than renaming.
4. **Define one small port for a pilot use case:** `ExpenseOverviewReader` or `ApprovalExpenseStore` owned by application.
5. **Have the existing adapter implement the new port:** one existing class can implement multiple interfaces without changing the database immediately.
6. **Migrate one use case at a time to its tailored port:** preserve tested outputs and behavior; do not bundle business policy changes simultaneously.
7. **Add unit tests and adapter contract tests:** target previously ambiguous guarantees such as versioning, durability, and mapping.
8. **Gradually remove methods from the universal port:** only once zero clients remain; delete the old interface when obsolete.
9. **Re-check the dependency graph:** application imports no infrastructure; adapters depend on application-defined ports.
10. **Re-evaluate granularity:** are any ports over-split where two use cases genuinely share the same contract? If so, merge intentionally.

### 12.1. Sample Client–Capability Matrix

| Client | `findForView` | `loadForApproval` | `saveApprovalIfVersion` | `searchForReport` | `sendReminder` |
| --- | :---: | :---: | :---: | :---: | :---: |
| `GetExpenseOverview` | ✓ |  |  |  |  |
| `ApproveExpense` |  | ✓ | ✓ |  |  |
| `ExportExpenseReport` |  |  |  | ✓ |  |
| `RemindPendingApprovals` |  |  |  | ✓* | ✓ |

**The asterisk (\*)** flags a needed review: sharing `searchForReport` with reminder jobs may be semantically flawed reuse. Reminders need pending claims within an SLA window; reports need different projections and filters. When conditions and guarantees differ, define a new capability rather than hijacking a method that happens to "read data".

## 13. Subtle Mistakes in Port Design

### 13.1. Merely Prefixing Interfaces

~~~ts
interface IOrderService {
  execute(request: any): Promise<any>;
}

class OrderService implements IOrderService {
  // Imports ORM and HTTP requests directly inside.
}
~~~

`IOrderService` does not make the application tech-independent if the application implementation still imports frameworks/ORMs. **The Dependency Rule checks import direction and contract ownership**, not interface count.

### 13.2. Generic Repositories Hiding Critical Capabilities

~~~ts
interface Repository<T> {
  find(id: string): Promise<T | null>;
  save(entity: T): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

`Repository<T>` can be useful as an **internal infrastructure helper**, yet as the sole port for all use cases it hides critical semantics like "save approval only if version still matches" or "write outbox event in the same transaction". `save(entity)` states no guarantees on its own.

If a group of use cases truly needs generic CRUD with identical semantics, there is no absolute ban. Document transaction, error, and authorization contracts explicitly—never use a generic abstraction to dodge policy design.

### 13.3. Letting Output Ports Accept Framework Structures

~~~ts
// Application should not know ORM types:
interface ExpenseStore {
  list(args: Prisma.ExpenseFindManyArgs): Promise<Prisma.Expense[]>;
}
~~~

This port forces application edits whenever the ORM changes and scatters query logic into use cases. Use application/business-meaningful criteria and tech-independent result types instead.

### 13.4. Splitting Ports While Keeping One "Do-Everything" DTO

Two tiny interfaces remain tightly coupled if both exchange an `ExpenseEverythingDto` carrying 50 fields for every screen and job. **Interface segregation must pair with appropriate data contracts**: read models return only needed display fields; commands accept policy-validated entities/values.

### 13.5. Ports Throwing "Not Implemented" Exceptions

A read-only cache adapter implementing `save` via `throw new Error("Not supported")` signals an oversized interface or misassigned adapter. Segregate ports by capability so clients cannot call operations an adapter never promised to support.

### 13.6. Over-Splitting One Workflow into Too Many Ports

If `ApproveExpense` must inject `ExpenseLoader`, `ExpenseWriter`, `ExpenseStatusUpdater`, `VersionChecker`, and `ApprovalCommitter` when they are inseparable steps of one write operation, extra dependencies obscure the transaction contract. One cohesive `ApprovalExpenseStore` with `loadForApproval` and `saveApprovalIfVersion` is far clearer.

### 13.7. Letting Adapters Decide Access Policy

If `SqlExpenseAdapter` decides internally that "managers can approve everything" from a role table while the use case cannot see that rule, business policy has leaked into infrastructure. Adapters may enforce **supplementary defensive data filtering**, yet authorization semantics must be explicitly owned in application/domain.

### 13.8. Ignoring Breaking Changes to Port Semantics

A port originally promises "persisted successfully", and a new implementation merely enqueues the job and returns before commit. Even with an identical signature, **the contract was broken**. New implementations must preserve postconditions, or the result model must be redesigned (`ACCEPTED` vs. `COMMITTED`) and callers/tests updated.

### 13.9. Enforcing 1:1 File Symmetry Between Ports and Adapters

`ExpenseOverviewReader.ts` and `SqlExpenseOverviewReader.ts` can be tidy, yet not mandatory. One adapter implementing multiple ports, or multiple adapters implementing one port, is completely valid. Boundaries are defined by **dependency contracts**, not symmetrical filenames.

### 13.10. Turning Input Boundaries into "God Interfaces" Too

~~~ts
interface AllApplicationUseCases {
  listExpenses(): Promise<unknown>;
  approveExpense(): Promise<unknown>;
  rejectExpense(): Promise<unknown>;
  sendReminder(): Promise<unknown>;
}
~~~

A controller for "viewing expenses" should not depend on every action in the application. Split input boundaries by goal, or group only operations sharing genuine clients and guarantees—never bundle them just because one large `ApplicationService` class happens to implement them all.

## 14. Quick PR Review Decision Flow

When reviewing a new interface, do not ask "how many methods does it have?" first. Ask in order:

1. **Who is the consumer?** One specific use case, multiple use cases with identical needs, or an adapter?
2. **Where is the boundary?** Is there a framework, database, clock, API, or presenter dependency to invert?
3. **What capability is needed?** Which methods are actually called? What semantics, inputs/outputs, and postconditions are required?
4. **Does the signature leak technology?** If `HttpRequest`, `PrismaModel`, or query builders appear, revisit ownership.
5. **Are clients forced to know unused methods?** If yes, consider splitting the port per ISP.
6. **Do new ports duplicate identical semantics?** If several clients share one capability with identical guarantees, a small shared port may be kept.
7. **Does the interface add real value?** If it merely mirrors an entity/pure function with no boundary or meaningful polymorphism, consider removing it.
8. **Which tests prove the contract?** Client unit tests, adapter integration/contract tests, and dependency-direction architecture tests.

### 14.1. Example Where Either Choice Can Be Valid

**Option A:** `GetExpenseOverview` and `GetExpenseHistory` share `ExpenseReadModelReader` if both need the exact same methods, projections, and semantics. That is intentional sharing.

**Option B:** `GetExpenseOverview` uses `ExpenseOverviewReader`, while `GetExpenseHistory` uses `ExpenseHistoryReader` because history needs pagination, date filtering, and a completely different projection. That is separation driven by differing port clients.

You cannot pick A or B merely by counting interfaces. Understand **reasons to change** and **each client's true contract**.

## 15. Practice Exercises

### Exercise A — Spotting Mechanical Mirror Interfaces

A team creates `IPriceCalculator` solely to wrap `PriceCalculator.calculate()`, where pricing is a pure function with a single algorithm and no configuration or polymorphism needed.

**Task:** Explain whether this interface brings architectural value.

**Hint:** Likely not. A plain class or pure domain function suffices; if multiple genuine pricing strategies emerge later, define a contract around meaningful variations rather than wrapping every class preemptively.

### Exercise B — Splitting a Universal Port

`IExpenseRepository` has `findById`, `findAll`, `save`, `delete`, `approve`, `generateReport`. The view use case calls only `findById`, while the approval use case loads the entity and performs conditional updates.

**Task:** Propose two ports and explain why one SQL adapter can implement both.

**Hint:** `ExpenseOverviewReader.findById` and `ApprovalExpenseStore.loadForApproval/saveApprovalIfVersion`. Both contracts belong to application; the SQL adapter implements both and can share one database connection. No separate adapter per method is needed.

### Exercise C — Generic Repository Lacking Guarantees

A money-transfer use case uses `Repository<Transfer>.save(transfer)`; a developer claims this guarantees transfers never execute twice.

**Task:** Point out what is missing.

**Hint:** A `save` signature expresses nothing about transactions, idempotency keys, double-entry ledgers, concurrency, or reconciliation. Contracts must express business guarantees, and adapters must prove them via integration/contract tests; a generic interface confers zero guarantees by itself.

### Exercise D — When to Share?

Three use cases need system time with identical semantics; two other use cases query order history with very different filters.

**Task:** Evaluate sharing `Clock` versus `OrderReader`.

**Hint:** Sharing a small `Clock` with unified units/source makes sense. For history queries, examine projections, pagination, and query constraints; if clients have divergent needs, separate ports by behavior.

### Exercise E — Lost Update Between Read and Write

Two managers load the same `PENDING` expense at version `7`. Both call `approve()` on the entity and persist with `UPDATE expense_requests SET status='APPROVED' WHERE id=:id`.

**Task:** Explain why entity invariant checks alone are insufficient; write a safer update condition.

**Hint:** Both read the same stale snapshot. SQL needs `WHERE status='PENDING' AND version=:expectedVersion` and an atomic version increment. Two concurrent requests with the same version must never both report `SAVED`. On `CONFLICT`, the use case must re-read to determine the right outcome.

### Exercise F — Same Port Name, Different Semantics

An order-creation use case's `SaveOrderPort` promises "commit the order record before returning"; a new adapter enqueues the command and returns success immediately.

**Task:** Does the adapter comply with the port?

**Hint:** Not if the contract still specifies `COMMITTED`. Durable enqueueing promises only `ACCEPTED`, with no guarantee the order was written yet. Either preserve the postcondition or update the contract and use-case flow.

### Exercise G — Splitting an Input Boundary

An `ApplicationFacade` holds 40 operations, and every controller and worker imports this interface. Propose how to split it and note when no interface is needed.

**Hint:** Create input boundaries for goals with explicit contracts such as `ApproveExpenseInputBoundary` and `SendExpenseReminderInputBoundary`; very simple use cases may be invoked through their classes directly if no separate interface is needed. Clients should never depend on unused operations.

## 16. Port Review Checklist

- [ ] A **real consumer** needs this contract; no interface created merely because a class exists.
- [ ] The port expresses **capabilities and semantics** of the use case, not database CRUD.
- [ ] The contract sits inside the boundary; adapters and technical dependencies point toward it.
- [ ] Input boundaries accept pure DTOs, never framework requests or raw messages.
- [ ] Output ports leak no ORM entities, raw SQL, or SDK types.
- [ ] Clients are never forced to know unused methods (**ISP**).
- [ ] Methods within the same port share cohesive responsibility; no pointless fragmentation.
- [ ] Clear justification exists whenever use cases share a port; never merge merely because of a shared table.
- [ ] No adapter is forced to implement "not supported" methods.
- [ ] One adapter may implement multiple ports, and one port may have multiple adapters.
- [ ] Contracts cover inputs, outputs, errors, transactions, concurrency, and idempotency where needed.
- [ ] Queries and commands use appropriate read models/entities rather than one do-everything DTO.
- [ ] Business policy stays in entities/domain/use cases, never hidden in SQL adapters.
- [ ] Composition root knows concrete adapters; application/domain never import infrastructure.
- [ ] Use-case unit tests fake only needed capabilities; integration tests prove adapters honor contracts.
- [ ] Swapping databases, frameworks, or presentation channels does not force rewriting policy.

## Conclusion

In Clean Architecture, **a port is a contract for a genuine need at a dependency boundary**, neither a mechanical mirror of every class nor a module-wide "super repository". The **Dependency Rule** governs dependency direction; the **Interface Segregation Principle** ensures each use case knows only the capabilities it needs.

When designed from the consumer's perspective, `GetExpenseOverview` can depend only on `ExpenseOverviewReader`, while `ApproveExpense` depends on `ApprovalExpenseStore` with conditional-write guarantees—while both can still share one outer SQL adapter. This keeps entities and use cases framework-independent, makes contracts straightforward to test, and lets you swap databases or add UI channels without duplicating or diluting business policy.
