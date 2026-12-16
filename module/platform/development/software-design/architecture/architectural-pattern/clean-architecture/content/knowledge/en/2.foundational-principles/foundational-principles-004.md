# Dependency Inversion Principle in the Relationship Between Policy and Mechanism

## Learning Objectives

After this lesson, learners can:

1. Distinguish **business policy** from **execution mechanism/detail**, even when they currently reside in the same class.
2. Explain the two clauses of the **Dependency Inversion Principle (DIP)** and relate them to the **Dependency Rule** in Clean Architecture.
3. Design **ports (interfaces)** belonging to the policy layer so that **adapters** for databases, HTTP, or external services implement them without pulling infrastructure details into use cases.
4. Wire objects at the **composition root**, test use cases using fakes, and recognize cases where dependency inversion is merely superficial.

## 1. Why Should Policy Not Depend on Mechanism?

In a software system, **policy** answers the question *what must the system decide according to business rules?*; **mechanism** answers *how does the system perform that technical work?*

For example, in a refund approval workflow:

- Policy: only refund requests in `PENDING` status with a valid amount not exceeding 5,000,000 VND may be approved.
- Mechanism: receive HTTP request, read data from PostgreSQL, use a query library, write records, and convert the result into an HTTP response.

These two kinds of decisions change for different reasons. The business can adjust the approval limit while still using PostgreSQL; the engineering team can replace PostgreSQL with another storage source without changing the approval limit. If the approval logic directly opens SQL connections or calls framework APIs, a technical change risks spilling into code expressing business rules.

| Criterion | Policy | Mechanism / detail |
| --- | --- | --- |
| Central question | Which decision is correct according to the business? | How are connection, transport, storage, and display handled? |
| Examples | Approval conditions; limits; valid state transitions | SQL, ORM, HTTP controller, message broker |
| Reason to change | Regulations, workflows, and business model | Technology, operations, integration, infrastructure optimization |
| Stability need | Typically the part to protect from technical churn | Replaceable according to technical needs |

This does not mean policy *never changes*; the main point is that **a change in mechanism must not automatically force policy to change**.

## 2. The Two Clauses of the Dependency Inversion Principle

DIP states two complementary rules:

1. **High-level modules should not depend on low-level modules; both should depend on abstractions.** High-level modules express policies and use cases; low-level modules handle concrete technical work.
2. **Abstractions should not depend on details; details should depend on abstractions.** Contracts must not be dictated by data types or APIs of a specific library, database, or framework.

This is a **source-code dependency inversion**, not necessarily an inversion of runtime calls. The use case still needs to *call* storage functionality, yet the use case's source code knows only `RefundRepository`, not `PostgresRefundRepository`. The storage class imports that contract and implements it.

The initial dependency relationship is typically:

```text
ApproveRefund (policy) ──direct import/call──> Prisma/PostgreSQL (mechanism)
```

After applying DIP, **the contract is owned by the policy side**:

```text
ApproveRefund ──depends on──> RefundRepository <──implements── PostgresRefundRepository
  (use case)                       (port)                            (adapter)
```

The arrows above denote **source-code dependencies**. At runtime, an `ApproveRefund` instance can invoke `save()` on the passed-in `PostgresRefundRepository` instance. This does not make the use case directly depend on the PostgreSQL class name or library at compile time.

### How Does DIP Relate to the Dependency Rule?

In Clean Architecture, the **Dependency Rule** requires source-code dependencies to point **inward**, from outer details to inner policies. Entities hold core business rules; use cases orchestrate application workflows; interface adapters convert data; frameworks and databases are outermost details.

```mermaid
flowchart TB
    subgraph OUTER["Outside: mechanisms"]
        HTTP["HTTP Controller"]
        SQL["PostgresRefundRepository"]
    end
    subgraph INNER["Inside: policies"]
        UC["ApproveRefund - use case"]
        PORT["RefundRepository - output port"]
        ENTITY["Refund - entity"]
        UC --> PORT
        UC --> ENTITY
    end
    HTTP --> UC
    SQL --> PORT
    SQL --> ENTITY
```

Arrows indicate **import/type reference** relationships between components; they do not necessarily reflect execution order. Ports are placed in the layer matching the business need they serve, typically the application/use case layer. There is no need to move every interface into the entity layer.

DIP is a general dependency-design principle; the Dependency Rule applies that principle into concrete architectural boundaries. **Dependency Injection (DI)** is a way of supplying implementations through constructors or factory functions; using DI while still letting the use case depend on an ORM interface does not solve the real issue.

## 3. Example: Separating Refund Approval Business Logic from PostgreSQL

Suppose an application requires: only approve pending refund requests, with the amount being a positive integer VND not exceeding 5,000,000 VND. Upon approval, the system persists the `APPROVED` status.

### 3.1. Design Directly Coupled to Mechanism

```ts
import { PrismaClient } from "@prisma/client";

class ApproveRefund {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(id: string): Promise<void> {
    const refund = await this.prisma.refund.findUnique({ where: { id } });
    if (!refund) throw new Error("REFUND_NOT_FOUND");
    if (refund.status !== "PENDING") throw new Error("REFUND_NOT_PENDING");
    if (refund.amountVnd <= 0 || refund.amountVnd > 5_000_000) {
      throw new Error("INVALID_REFUND_AMOUNT");
    }

    await this.prisma.refund.update({
      where: { id },
      data: { status: "APPROVED" },
    });
  }
}
```

Here, business rules and Prisma operations sit in one module. `ApproveRefund` must know the `findUnique` and `update` APIs and the data shape returned by the ORM. When swapping storage tools, the use case may need edits even though approval conditions did not change. Testing business behavior is also tied to mocking Prisma.

### 3.2. Moving Invariants into the Entity

The following example uses TypeScript, split into files matching architectural boundaries. The entity contains only state and approval rules; it imports neither HTTP, SQL, nor ORM.

```ts
// domain/Refund.ts
export type RefundStatus = "PENDING" | "APPROVED";

export class Refund {
  constructor(
    public readonly id: string,
    public readonly amountVnd: number,
    private currentStatus: RefundStatus,
  ) {}

  get status(): RefundStatus {
    return this.currentStatus;
  }

  approve(): void {
    if (this.currentStatus !== "PENDING") {
      throw new Error("REFUND_NOT_PENDING");
    }
    if (!Number.isSafeInteger(this.amountVnd) || this.amountVnd <= 0) {
      throw new Error("INVALID_REFUND_AMOUNT");
    }
    if (this.amountVnd > 5_000_000) {
      throw new Error("APPROVAL_LIMIT_EXCEEDED");
    }

    this.currentStatus = "APPROVED";
  }
}
```

Putting `approve()` on the entity protects state transition rules wherever this object is used. The `5_000_000` value represents a fixed policy in this example; if the limit varies by customer type or approved configuration, that decision can be placed in a domain service/policy and passed to the entity as needed. Do not make the entity call the database itself to look up configuration.

### 3.3. Defining Output Port and Use Case in Application Layer

```ts
// application/RefundRepository.ts
import type { Refund } from "../domain/Refund";

export interface RefundRepository {
  findById(id: string): Promise<Refund | null>;
  save(refund: Refund): Promise<void>;
}
```

`RefundRepository` expresses **the use case's need**: retrieve a `Refund` and save the `Refund` after mutation. It mentions nothing about `PrismaClient`, SQL statements, HTTP statuses, connection pools, or table names.

```ts
// application/ApproveRefund.ts
import type { RefundStatus } from "../domain/Refund";
import type { RefundRepository } from "./RefundRepository";

export class ApproveRefund {
  constructor(private readonly refunds: RefundRepository) {}

  async execute(id: string): Promise<{ id: string; status: RefundStatus }> {
    const refund = await this.refunds.findById(id);
    if (!refund) throw new Error("REFUND_NOT_FOUND");

    refund.approve();
    await this.refunds.save(refund);

    return { id: refund.id, status: refund.status };
  }
}
```

The use case is responsible for **orchestration**: loading data, asking the entity to apply rules, persisting the result, and returning application data. If persistence changes, `ApproveRefund`'s signature and logic can remain intact.

### 3.4. Making the Infrastructure Adapter Depend on the Port

The PostgreSQL adapter knows table and SQL details. Those details stay in the infrastructure layer:

```ts
// infrastructure/SqlRefundRepository.ts
import { Refund, type RefundStatus } from "../domain/Refund";
import type { RefundRepository } from "../application/RefundRepository";

type RefundRow = {
  id: string;
  amount_vnd: number;
  status: RefundStatus;
};

// Internal technical interface of the adapter, not exposed to application.
export interface SqlClient {
  query<Row>(
    sql: string,
    parameters: readonly unknown[],
  ): Promise<{ rows: Row[] }>;
}

export class SqlRefundRepository implements RefundRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Refund | null> {
    const result = await this.db.query<RefundRow>(
      "SELECT id, amount_vnd, status FROM refunds WHERE id = $1",
      [id],
    );
    const row = result.rows[0];
    return row ? new Refund(row.id, row.amount_vnd, row.status) : null;
  }

  async save(refund: Refund): Promise<void> {
    await this.db.query(
      "UPDATE refunds SET status = $1 WHERE id = $2",
      [refund.status, refund.id],
    );
  }
}
```

This is an illustrative adapter focusing on DIP; real systems also need atomicity, concurrent write handling, connection error handling, and type mapping. SQL uses parameters rather than directly concatenating data into query strings.

If PostgreSQL is later replaced with another data store, only a new adapter satisfying `RefundRepository` and an updated wiring configuration at initialization are needed. There is no need to import the new driver into entities or use cases.

### 3.5. Wiring Implementations at the Composition Root

```ts
// bootstrap/makeApproveRefund.ts
import { ApproveRefund } from "../application/ApproveRefund";
import {
  SqlRefundRepository,
  type SqlClient,
} from "../infrastructure/SqlRefundRepository";

export function makeApproveRefund(db: SqlClient): ApproveRefund {
  const repository = new SqlRefundRepository(db);
  return new ApproveRefund(repository);
}
```

At the **composition root** (e.g., web server startup), the application initializes the SQL client from environment configuration and calls `makeApproveRefund(db)` to pass the implementation into the use case. The HTTP controller only needs to call `approveRefund.execute(id)` and translate results/errors into HTTP responses. The outer layer is allowed to know the inner layer when assembling the system; the use case's source-code dependency direction is not reversed.

Using a DI container is not mandatory. Constructor injection or pure factory functions as shown above are sufficient while the number of dependencies remains manageable.

## 4. Testing Policies Without a Database

A clear sign of well-applied DIP is the ability to test rules with an in-memory implementation of the same port:

```ts
// test/ApproveRefund.test.ts
import { test } from "node:test";
import { strict as assert } from "node:assert";
import { Refund } from "../domain/Refund";
import { ApproveRefund } from "../application/ApproveRefund";
import type { RefundRepository } from "../application/RefundRepository";

class FakeRefundRepository implements RefundRepository {
  constructor(private readonly items: Map<string, Refund>) {}

  async findById(id: string): Promise<Refund | null> {
    return this.items.get(id) ?? null;
  }

  async save(refund: Refund): Promise<void> {
    this.items.set(refund.id, refund);
  }
}

test("approves valid request and persists new status", async () => {
  const refunds = new Map([
    ["refund-1", new Refund("refund-1", 1_000_000, "PENDING")],
  ]);
  const useCase = new ApproveRefund(new FakeRefundRepository(refunds));

  const result = await useCase.execute("refund-1");

  assert.deepEqual(result, { id: "refund-1", status: "APPROVED" });
  assert.equal(refunds.get("refund-1")?.status, "APPROVED");
});

test("rejects request exceeding limit", async () => {
  const refunds = new Map([
    ["refund-2", new Refund("refund-2", 6_000_000, "PENDING")],
  ]);
  const useCase = new ApproveRefund(new FakeRefundRepository(refunds));

  await assert.rejects(
    useCase.execute("refund-2"),
    /APPROVAL_LIMIT_EXCEEDED/,
  );
  assert.equal(refunds.get("refund-2")?.status, "PENDING");
});
```

Further cases to test include: request not found, status already `APPROVED`, amount equal to 0 or not a safe integer, amount right at the limit, and errors during `save()`. Fakes allow testing **business decisions** quickly, deterministically, and independently of databases. At the same time, dedicated **integration tests** for the SQL adapter remain necessary to verify mapping, queries, transactions, and consistency when concurrent requests run; fakes cannot prove those things.

> **Concurrency note:** The `findById` → `approve` → `save` example does not yet handle two processes approving the same request simultaneously. In production, you can use transactions, optimistic locking, or conditional updates. Protection mechanisms must be implemented at the appropriate adapter/storage boundary, while business invariants remain clearly expressed on the policy side.

## 5. Designing Abstractions in the Right Direction

Adding an interface does not automatically achieve DIP. Identify **who has the need** and **who owns the contract**.

| Design | Assessment | Reason |
| --- | --- | --- |
| `ApproveRefund` accepts `RefundRepository` defined by application | Appropriate | Use case expresses its need; adapter implements details |
| `ApproveRefund` accepts `PrismaClient` via constructor | Falls short | Has DI, yet still directly depends on the ORM API |
| `RefundRepository` interface placed in infrastructure and returns `Prisma.Refund` | Violates boundary | Use case still has to know types and contracts dictated by mechanism |
| SQL adapter imports `RefundRepository` and maps rows to `Refund` | Appropriate | Dependency points inward; data details remain in adapter |
| Generic port `executeSql(query: string): Promise<any>` | Poor abstraction | Policy must know SQL and query mechanics |

A good port should have these characteristics:

- **Named after the use case's needs**, such as `findById` and `save`, rather than the storage tool's API.
- **Inner-side data types** are domain objects or application DTOs; no `Request`, `Response`, `ResultSet`, ORM entities, or driver-proprietary error types.
- **Right-sized contract** for what use cases actually need; avoid a dozen-method interface forcing every adapter to implement unused functionality.
- **Clear error and consistency conventions**: distinguish not-found, write failure, version conflict; specify transaction requirements when needed by the business.
- **Independently implementable and testable**: both a simple fake and a real adapter obey the same semantics.

### Do Not Confuse DIP with Related Concepts

| Concept | Role | Diagnostic question |
| --- | --- | --- |
| **DIP** | Directs dependencies between policy, abstraction, and detail | What is the use case importing? |
| **Dependency Rule** | Constrains dependencies to point into inner layers of Clean Architecture | Do data types and imports cross boundaries in the wrong direction? |
| **Dependency Injection** | Mechanism for supplying dependencies from outside | Where are concrete objects passed in? |
| **Inversion of Control (IoC)** | Idea of delegating orchestration/instantiation elsewhere | Who decides control flow or object lifecycle? |

DI is a tool commonly used to realize DIP, yet it **does not replace** DIP. Conversely, DIP can also be achieved through function injection or other structures, as long as policies do not know concrete implementations.

## 6. Common Mistakes and How to Spot Them

**Mistake 1 — Interface on the wrong side of the boundary.** Placing `IDatabaseService` in the infrastructure package and having the use case import it only replaces a concrete type name with another type owned by infrastructure. When the infrastructure API changes, the abstraction still drags the policy along. Declare the port next to where it is used and let the adapter import it.

**Mistake 2 — Leaking framework data types.** Returning `Response`, `Prisma.Model`, `EntityManager`, or `QueryBuilder` from a port forces inner layers to import external libraries. Convert to domain objects/DTOs in the adapter and define application error types with business meaning.

**Mistake 3 — Overusing abstractions.** Creating interfaces for every class, including stable pure calculation functions with no volatile boundary, makes the system hard to read. Focus ports where policy interacts with replaceable mechanisms: persistence, clock, email, APIs, file system, message broker.

**Mistake 4 — Moving all logic into adapters.** If `SqlRefundRepository` decides approval limits itself, swapping adapters can change business behavior. Adapters should handle translation and technical interaction, while approval rules reside in entities/use cases or domain services.

**Mistake 5 — Thinking fakes replace integration tests.** Fake tests only verify that the use case obeys an assumed contract. Real adapters must be tested for matching semantics, especially with transactions, write contention, retries, and external system error handling.

## 7. Process for Refactoring a Framework-Coupled Use Case

1. **Identify policies to preserve**: conditions, invariants, inputs/outputs, and business-meaningful error cases; add behavioral tests before moving code if needed.
2. **Identify interactions with mechanisms**: reading/writing data, sending messages, getting time, calling APIs; distinguish which operations truly belong to the use case's needs.
3. **Create ports in inner layers** with methods and data types in business language. Move invariants into entities/domain services and orchestration steps into the use case.
4. **Write adapters** to convert data, map errors, and perform infrastructure operations; have adapters implement ports.
5. **Wire dependencies at the composition root** so controllers or entry points use the use case supplied with implementations.
6. **Verify with two test layers**: unit tests for policies using fakes; integration tests for real adapters. Inspect imports to ensure no framework types leak into domain/application.

A practical review check is answering: **If PostgreSQL is replaced with another storage service tomorrow, which files must be edited?** With good DIP boundaries, the answer concentrates on adapters, configuration, and composition root; approval rules and use case tests need not change merely because technology changed.

## 8. Applied Exercise

A retail application has a `CreateOrderService` class that directly accepts `Express.Request`, uses `PrismaClient` to check inventory, calculates totals, saves the order, and uses an email SDK to send confirmation. Propose a redesign following DIP:

1. List which parts are policy and which are mechanism.
2. Propose at least two output ports and identify which layer owns each port.
3. Sketch source-code dependency directions from controller, use case, entity, and adapters toward abstractions.
4. Explain how to test pricing calculation rules without starting Express, Prisma, or the email service.

**Self-check hints:** `CreateOrder` accepts an application DTO and orchestrates entities/domain services; ports such as `InventoryAvailability`/`OrderRepository` or `OrderConfirmationSender` are defined on the application side when needed by the use case; Prisma and email SDK adapters implement those ports. The Express controller converts HTTP requests into input DTOs, and the composition root wires implementations. Pricing rules are tested with plain data; adapters have separate integration tests. If sending email can fail after saving the order, explicitly define a handling policy (e.g., outbox or retry) rather than ignoring consistency.

## Summary

**DIP protects policies from mechanism volatility by inverting source-code dependency direction through abstractions owned by the policy side.** In Clean Architecture, use cases and entities govern business rules; ports describe what they need; adapters fulfill ports using concrete technology; the composition root connects objects at runtime. Practical value shows in replacing infrastructure within a bounded scope, testing business logic independently, and keeping the Dependency Rule consistent across layers.