# Identity, Lifecycle, and the Difference Between Domain Entities and ORM Entities

In Clean Architecture, **entities** sit near the center of business policy. A domain entity can change state across multiple operations while still representing **the same business object**. Meanwhile, many ORM (Object–Relational Mapping) frameworks also use the word *entity* to refer to an object tied to a table, a primary key, and a change-tracking mechanism. The two concepts are related, yet **not synonymous**.

For example, a **course enrollment** can transition from *Pending* to *Confirmed*, and then *Cancelled*. Even though its status changes, it remains the same enrollment with ID `ENR-42`. By contrast, an ORM record loaded from a database can become detached from a session, be reloaded, or be swapped by the ORM for a different proxy; those technical events do not themselves create a new business enrollment.

This lesson in the **Entities** chapter focuses on **identity, business lifecycle, and the boundary between domain entities and ORM entities**. You will apply the Dependency Rule to keep business rules independent of the UI, database, and frameworks; and build appropriate entities, use cases, output ports, persistence adapters, composition roots, and tests.

## 1. First, in What Sense Is "Entity" Being Used?

| Term | Primary Purpose | Identifying Characteristics |
| --- | --- | --- |
| **Domain entity (DDD domain entity)** | Represents a business object with continuous identity across changes | Has identity, state transition rules, behavior, and invariants |
| **Entity in Clean Architecture** | Contains core business policies that are reusable with minimal dependence on external mechanisms | Can be an object, function, or rule structure; **not required** for every entity to have an ID |
| **ORM entity / persistence model** | Maps data to tables/collections according to storage library conventions | Has annotations/decorators, primary key, ORM relationships, lazy loading, persistence context, or dirty checking |
| **DTO / API model** | Transfers data across the boundary of a protocol or use case | Structured for input/output; does not automatically contain business behavior |
| **Value object** | Represents a value defined by its constituent parts | Usually immutable, compared by value, has no independent identity in the domain |

Two usages of "entity" must be distinguished: in DDD, **identity is a defining trait of a domain entity**; in Clean Architecture's rings, **Entities** names the region of high-level business rules and does not mandate that every element there be a class with an ID and getters/setters. Therefore, you should not infer Clean Architecture structure directly from how an ORM defines `@Entity`.

### Entity or Value Object?

Suppose two enrollment requests both have status `PENDING` and the same creation timestamp. They can still be **two distinct enrollments** because each request has its own identity. Conversely, two `Money(100_000, "VND")` values with the same amount and currency are normally treated as **the same value**, regardless of being two separate objects in memory.

A **learner** is also an entity if the system needs to track that person across changes of name, email, or address. A **shipping address** might be a value object in one domain, yet an entity with its own ID in an address-management domain if history, ownership, and independent operations are required. **Domain boundaries and business requirements determine the model**, not the noun alone.

## 2. What Is Identity?

**Identity** answers the question: *"Is this still the same business object we are tracking?"* Identity must remain stable across attribute changes that do not turn the object into a different business entity.

For example:

```text
Enrollment ENR-42
  Learner: L-09
  Course Offering: O-11
  Status: PENDING
                |
                | Confirm enrollment
                v
Enrollment ENR-42
  Learner: L-09
  Course Offering: O-11
  Status: CONFIRMED
                |
                | Cancel enrollment
                v
Enrollment ENR-42
  Learner: L-09
  Course Offering: O-11
  Status: CANCELLED
```

The ID `ENR-42` **does not change**. The states above represent *the lifecycle of the same enrollment*, not three new entities.

### 2.1. Identity Differs from Value Equality

Compare these objects:

```text
Enrollment A: id=ENR-42, status=PENDING
Enrollment B: id=ENR-42, status=CONFIRMED
Enrollment C: id=ENR-43, status=CONFIRMED
```

Within **the same class enrollment context**:

- A and B represent **the same entity** at different points in time, even though their statuses differ.
- B and C are **two different entities**, even if all their other attributes happen to match.
- Two JavaScript objects with different references in memory can still represent the same business entity. Comparing `a === b` only checks reference equality, not business identity.
- If two copies with the same ID have different statuses, do not pick one arbitrarily; clarify **data version, read timestamp, and synchronization rules**.

You can express the relationship with an identity check:

```typescript
function sameEnrollmentIdentity(
  a: { id: string },
  b: { id: string }
): boolean {
  return a.id === b.id;
}
```

This function is meaningful only if both objects belong to **the same entity type and the same identification scope**. In a multi-tenant system, identity might require a `(tenantId, enrollmentId)` pair. Comparing local IDs across tenants could misidentify objects.

### 2.2. Choosing a Stable Identifier

| Identifier Type | Example | Considerations |
| --- | --- | --- |
| **Application-generated ID** | UUID/ULID or code issued by an identity service | Can have identity before persisting; must manage generation and uniqueness scope |
| **Database-generated ID** | Sequence/identity column | Must define how the entity is identified before insert; avoid coupling domain directly to ORM APIs |
| **Natural key** | Contract number mandated immutable within an organization | Suitable only if truly stable, unique, and aligned with domain scope |
| **Composite key** | `(organizationId, enrollmentNumber)` | Must remain consistent when querying, passing through ports, and comparing identity |
| **External system ID** | Partner order code | May change per vendor or be unique only within a single integration |

Avoid choosing email, phone number, or display name as identity merely because they currently look unique: these are typically mutable attributes. Conversely, using a UUID does not by itself create **business identity**; usage rules, scope, and lifecycle still need to be defined.

**Business identity does not have to match the technical primary key column.** Sometimes an ORM uses an internal surrogate key for storage optimization while the domain uses a business ID. The adapter maps between them. If the primary key matches the domain ID and still respects boundaries, there is no need to invent a redundant ID.

### 2.3. Does an Entity Created Before Persistence Have an ID?

There are two valid approaches depending on requirements:

1. **The application assigns the ID before saving** via an `IdGenerator` port; the domain entity is constructed with a complete identity, and then the repository persists it. Helpful for events and cross-references right inside the use case.
2. **Infrastructure assigns the ID upon saving**, and the use case receives the generated identity back. In this case, explicitly model the pre-save and post-save forms so the domain does not casually treat a "missing ID" as a complete identity.

Which approach to choose depends on **business semantics**, integration capabilities, and consistency needs. There is no rule saying "entities must always use UUIDs" or "entities must receive keys from the ORM."

## 3. Business Lifecycle Differs from In-Memory Lifecycle

An **entity lifecycle** consists of the stages that the same business object is permitted to pass through; every change must obey **invariants and state transition rules**.

In our illustrative class enrollment, the states are `PENDING`, `CONFIRMED`, and `CANCELLED`:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Request enrollment
    PENDING --> CONFIRMED: Valid confirmation
    PENDING --> CANCELLED: Cancel request
    CONFIRMED --> CANCELLED: Cancel enrollment per policy
    CANCELLED --> [*]
```

In this example:

- An enrollment can only be **confirmed** while it is `PENDING`.
- It can be **cancelled** from `PENDING` or `CONFIRMED` if the agreed cancellation conditions are met.
- `CANCELLED` is a terminal state; it does not automatically revert to `PENDING` unless the business defines a reinstatement feature.
- The ID remains unchanged across transitions. If re-enrollment after cancellation is needed, the business may require creating **a new enrollment entity with a different ID**.
- The rule "the course offering has remaining capacity" spans **multiple entities/aggregates**; it cannot be deduced from a single enrollment's state alone and must be coordinated and kept consistent at an appropriate transaction boundary.

These are **assumed rules for learning design**, not rules universal to every education platform.

### 3.1. What Does Not Belong to the Business Lifecycle

The same `Enrollment` may sequentially be:

- Loaded as an ORM object from the database;
- Converted into a domain entity;
- Held in memory while executing a use case;
- Converted into a row/update and committed;
- Reloaded by another request or another ORM session.

Those operations **do not inherently change business state**. A "loaded" record is not a "confirmed" enrollment; a "committed" transaction is a technical storage event, not equivalent to policy permitting confirmation.

### 3.2. Invariants Must Hold Across Every Transition

An **invariant** is a condition that must hold true at defined consistency boundaries. For example: the enrollment's ID and reference keys must be non-empty; status must belong to the defined set; a cancelled enrollment cannot be confirmed.

For rules affecting multiple entities—such as "confirmed enrollments must not exceed the offering's capacity"—you must define an **aggregate/transaction boundary** or appropriate synchronization mechanism. An `enrollment.confirm()` method that only knows its own state cannot enforce capacity when multiple requests run concurrently.

Therefore, **an entity holds and protects the rules for which it has sufficient data to decide**, while the use case coordinates necessary interactions with repositories, other policies, or domain services. Do not turn an entity into a class that calls APIs, SQL, or a DI container to fetch missing information itself.

## 4. How Do Domain Entities and ORM Entities Differ?

| Aspect | **Domain entity** | **ORM entity / persistence model** |
| --- | --- | --- |
| Focus | Business meaning, behavior, and invariants | Storage structure and mapping mechanics |
| Identity | Defined by domain context and rules | Defined by ORM primary key / identity mapping |
| State | Business states such as `PENDING`, `CONFIRMED` | May include ORM states such as new/managed/detached/removed |
| Behavior | Business-meaningful methods like `confirm()`, `cancel()` | Getters/setters, lazy loading, dirty checking, persistence operations |
| Dependencies | Needs no ORM, driver, HTTP, or framework | May depend on annotations/decorators, base classes, proxies, mapping config |
| Relationships | Associations and aggregate boundaries per the domain model | Foreign keys, reference mappings, fetch strategies, cascades |
| Testing | Can be instantiated and policy-tested without a database | Often requires mocks/persistence context or integration tests to verify mapping |
| Lifecycle | Requested → confirmed → cancelled per business rules | Transient → persistent/managed → detached/removed, depending on ORM |
| Common Drivers of Change | Domain requirements and rules change | Schema, indexes, drivers, ORM, or query performance change |
| Place in Clean Architecture | Core `domain/entities`, importing no outer layers | Storage/infrastructure adapter, depending on inner contracts as needed |

**For example, a business-wise cancelled enrollment can still be managed by the ORM and stored in the database.** Conversely, calling `remove()` on an ORM object may technically delete a row without verifying that business rules permitted cancellation.

### 4.1. Having `Entity` in the Class Name Does Not Determine Responsibility

Java example:

```java
// Example persistence model located in the adapter
@Entity
@Table(name = "enrollments")
public class EnrollmentJpaEntity {
    @Id
    private String id;

    @Column(name = "status_code")
    private String statusCode;

    // Constructors, getters/setters to satisfy JPA mechanics
}
```

The `@Entity` annotation only indicates that the class is managed by an ORM. It **does not automatically enforce** rules like "only confirm when pending" or "do not confirm if capacity is full." Placing that class in a `domain` package also does not turn framework annotations into business logic.

Conversely, a plain `Enrollment` class with no annotations and no ORM base class, containing only identity and a `confirm()` method, can still be a complete domain entity.

### 4.2. Must There Always Be Two Separate Classes?

**No.** For small systems with stable ORM mappings, simple policies, and low risk of framework coupling, the same object can serve both domain and storage; that is a **design trade-off**. However, if the goal is enforcing a **strict Dependency Rule**, introducing annotations, base classes, or ORM types into the core creates dependency constraints that must be evaluated.

Separating them pays off when:

- The domain has many invariants/states or needs independent testing;
- The schema evolves for storage optimization while domain semantics must stay stable;
- Multiple adapter types are needed or the ORM might be replaced;
- The ORM requires constructors/setters/proxies that make protecting invariants awkward;
- Translating between an aggregate and multiple tables/collections is required.

On the flip side, separation incurs **mapping overhead, extra classes, and data-synchronization discipline**. The goal is protecting important policies, not creating two classes for every data field just to satisfy an "architectural template."

## 5. What Should a Domain Entity Know and Not Know?

A domain `Enrollment` may know:

- Enrollment ID, learner ID, and offering ID;
- Current business status and request timestamp if meaningful;
- Transition preconditions it has enough data to evaluate;
- Methods expressing behavior such as `confirm()` and `cancel()`.

It **does not need to know**:

- The `enrollments` table name, `UPDATE` statements, or indexing strategy;
- `EntityManager`, `PrismaClient`, JPA annotations, or ORM sessions;
- HTTP response codes, JSON requests, or endpoint paths;
- How to fetch secrets, open connections, publish Kafka messages, or send emails;
- How the composition root selects implementations and configures frameworks.

Operations outside the domain are executed through use cases and ports/adapters following the Dependency Rule.

```mermaid
flowchart LR
    HTTP["HTTP controller (input adapter)"] --> UC["ConfirmEnrollment use case"]
    UC --> DOMAIN["Enrollment (domain entity)"]
    UC --> PORT["EnrollmentRepository (application port)"]
    DBADAPTER["SqlEnrollmentRepository (persistence adapter)"] --> PORT
    DBADAPTER --> DOMAIN
    DBADAPTER --> ORM["ORM model / SQL driver"]
    ROOT["Composition root"] --> HTTP
    ROOT --> UC
    ROOT --> DBADAPTER
```

The diagram depicts **source-code dependencies**. At runtime, the use case can call a `SqlEnrollmentRepository` instance through the `EnrollmentRepository` type. Yet imports in the application layer still point to the port owned by the application layer, never directly to the ORM.

## 6. TypeScript Example: Building an Entity with Clear Identity and Lifecycle

The following code blocks represent **separate files**. They illustrate the rules of the enrollment itself. Checking remaining offering capacity, authorization, and seat-allocation transactions would be designed additionally to meet real business needs.

### 6.1. Domain Entity Preserving Identity and Protecting State

```typescript
// domain/Enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

export type EnrollmentSnapshot = {
  id: string;
  learnerId: string;
  offeringId: string;
  status: EnrollmentStatus;
  requestedAt: Date;
};

export class Enrollment {
  private currentStatus: EnrollmentStatus;
  private readonly createdOn: Date;

  private constructor(snapshot: EnrollmentSnapshot) {
    if (!snapshot.id.trim() ||
        !snapshot.learnerId.trim() ||
        !snapshot.offeringId.trim()) {
      throw new Error("ENROLLMENT_IDENTITY_REQUIRED");
    }
    if (!["PENDING", "CONFIRMED", "CANCELLED"].includes(snapshot.status)) {
      throw new Error("UNKNOWN_ENROLLMENT_STATUS");
    }
    if (!Number.isFinite(snapshot.requestedAt.getTime())) {
      throw new Error("INVALID_REQUEST_TIME");
    }

    this.id = snapshot.id;
    this.learnerId = snapshot.learnerId;
    this.offeringId = snapshot.offeringId;
    this.currentStatus = snapshot.status;
    this.createdOn = new Date(snapshot.requestedAt.getTime());
  }

  readonly id: string;
  readonly learnerId: string;
  readonly offeringId: string;

  static request(input: {
    id: string;
    learnerId: string;
    offeringId: string;
    requestedAt: Date;
  }): Enrollment {
    return new Enrollment({ ...input, status: "PENDING" });
  }

  // Used when restoring from persisted data, still verifying invariants.
  static rehydrate(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(snapshot);
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  get requestedAt(): Date {
    return new Date(this.createdOn.getTime());
  }

  confirm(): void {
    if (this.currentStatus !== "PENDING") {
      throw new Error("ONLY_PENDING_CAN_BE_CONFIRMED");
    }
    this.currentStatus = "CONFIRMED";
  }

  cancel(): void {
    if (this.currentStatus === "CANCELLED") {
      throw new Error("ENROLLMENT_ALREADY_CANCELLED");
    }
    this.currentStatus = "CANCELLED";
  }

  sameIdentityAs(other: Enrollment): boolean {
    return this.id === other.id;
  }
}
```

Notable choices:

1. **Immutable identity:** `id`, `learnerId`, and `offeringId` are `readonly`. In this example, an enrollment's associations cannot be reassigned to another learner/offering; if the product supports transferring classes, you must decide whether that **modifies the old entity or creates a new enrollment**.
2. **Controlled state:** clients have no arbitrary `status` setter; `confirm()` and `cancel()` express domain actions.
3. **Meaningful creation:** `request()` creates `PENDING` rather than accepting any status from an HTTP request.
4. **Restoration does not skip invariants:** `rehydrate()` is used when the adapter loads saved data, yet it still validates IDs, status, and timestamp.
5. **Time is passed in:** the entity does not call `new Date()` itself to decide request time; the use case can use a `Clock` port and tests can pass fixed times.
6. **No ORM:** the entity uses only basic TypeScript/JavaScript types and business rules.

The code does not check cancellation permissions, cancellation deadlines, or offering capacity because those facts are outside the entity's scope. Calling `cancel()` when `CONFIRMED` is allowed under this lesson's assumptions; a real system must confirm that policy first.

### 6.2. Use Case Interacting Through a Repository Port

```typescript
// application/enrollment/EnrollmentRepository.ts
import type { Enrollment } from "../../domain/Enrollment";

export interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}
```

```typescript
// application/enrollment/ConfirmEnrollment.ts
import type { EnrollmentRepository } from "./EnrollmentRepository";

export class ConfirmEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(id: string): Promise<"CONFIRMED" | "NOT_FOUND"> {
    const enrollment = await this.enrollments.findById(id);
    if (!enrollment) return "NOT_FOUND";

    enrollment.confirm();
    await this.enrollments.save(enrollment);
    return "CONFIRMED";
  }
}
```

The use case determines **find, confirm, save** as a business flow. It knows nothing about PostgreSQL, Prisma, or JPA. The error `ONLY_PENDING_CAN_BE_CONFIRMED` originates from the domain entity.

This example deliberately **checks only the state transition of a single enrollment**, without checking remaining capacity, authorization, or concurrency. If confirmation depends on capacity, the use case/port must be extended and capacity checks must be **atomic** with saving, such as via a transaction and suitable locking/conditional updates. Do not treat `findById()` followed by `save()` in this illustration as a solution against overbooking.

## 7. ORM Entities and Mappers Live in the Adapter

A database might store enrollments in an `enrollments` table with these columns:

| Storage Column | Technical Meaning | Domain Mapping |
| --- | --- | --- |
| `enrollment_id` | Primary/reference key in the database | `Enrollment.id` |
| `learner_id` | Foreign key referencing learner | `Enrollment.learnerId` |
| `offering_id` | Foreign key referencing offering | `Enrollment.offeringId` |
| `status_code` | Persisted status code | `Enrollment.status` |
| `requested_at` | Timestamp according to storage convention | `Enrollment.requestedAt` |
| `row_version` | Version for optimistic locking | Technical detail or concurrency token by contract, **not business state** |

In SQL, a **row** is stored data; an ORM can create a **persistence entity** with matching fields. In the TypeScript example below, we use `EnrollmentRow` as the persistence model to focus on mapping without forcing you to install a specific ORM.

### 7.1. Converting from Row to Domain and Back

```typescript
// infrastructure/persistence/EnrollmentMapper.ts
import {
  Enrollment,
  type EnrollmentStatus
} from "../../domain/Enrollment";

export type EnrollmentRow = {
  enrollment_id: string;
  learner_id: string;
  offering_id: string;
  status_code: string;
  requested_at: string;
  row_version: number;
};

function parseStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "PENDING":
    case "CONFIRMED":
    case "CANCELLED":
      return value;
    default:
      throw new Error("INVALID_STORED_ENROLLMENT_STATUS");
  }
}

export function toDomain(row: EnrollmentRow): Enrollment {
  return Enrollment.rehydrate({
    id: row.enrollment_id,
    learnerId: row.learner_id,
    offeringId: row.offering_id,
    status: parseStatus(row.status_code),
    requestedAt: new Date(row.requested_at)
  });
}

export function toPersistence(
  entity: Enrollment
): Omit<EnrollmentRow, "row_version"> {
  return {
    enrollment_id: entity.id,
    learner_id: entity.learnerId,
    offering_id: entity.offeringId,
    status_code: entity.status,
    requested_at: entity.requestedAt.toISOString()
  };
}
```

The mapper is an **infrastructure detail**: it can know both `EnrollmentRow` and `Enrollment`. The domain does not import the mapper. `row_version` is omitted from the business data to emphasize that version locking can be handled in the adapter or via a separate concurrency contract instead of forcing the domain entity to carry every technical column.

Conversion can fail if legacy data is invalid. That signals a need to handle data cleanup or compatibility rules explicitly; **never silently skip validation** inside `rehydrate()` just to let every row pass.

### 7.2. Adapter Implementing the Repository Port

```typescript
// infrastructure/persistence/SqlEnrollmentRepository.ts
import type { EnrollmentRepository }
  from "../../application/enrollment/EnrollmentRepository";
import type { Enrollment } from "../../domain/Enrollment";
import {
  toDomain, toPersistence, type EnrollmentRow
} from "./EnrollmentMapper";

export interface SqlClient {
  queryOne(sql: string, values: readonly unknown[]):
    Promise<EnrollmentRow | null>;
  execute(sql: string, values: readonly unknown[]):
    Promise<{ rowCount: number }>;
}

export class SqlEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Enrollment | null> {
    const row = await this.db.queryOne(
      "SELECT * FROM enrollments WHERE enrollment_id = $1",
      [id]
    );
    return row ? toDomain(row) : null;
  }

  async save(entity: Enrollment): Promise<void> {
    const data = toPersistence(entity);
    const result = await this.db.execute(
      "UPDATE enrollments SET status_code = $1 WHERE enrollment_id = $2",
      [data.status_code, data.enrollment_id]
    );
    if (result.rowCount !== 1) {
      throw new Error("ENROLLMENT_WRITE_NOT_APPLIED");
    }
  }
}
```

`SqlClient` is an internal technical contract of the adapter, which can be implemented by an appropriate PostgreSQL driver. Parameter placeholders `$1`, `$2` are used instead of string concatenation in SQL. In practice, the adapter must also standardize insert behavior, update timestamps, errors, transactions, date/time types, and schema compatibility.

**Important:** `save()` here only illustrates **mapping and dependency direction**. The `UPDATE` statement does not check `row_version` and is unsafe under concurrent updates. Appropriate protection must be added before using it in flows where multiple actors confirm or cancel concurrently.

### 7.3. Composition Root Decides the Concrete Implementation

```typescript
// bootstrap/createConfirmEnrollment.ts
import { ConfirmEnrollment }
  from "../application/enrollment/ConfirmEnrollment";
import {
  SqlEnrollmentRepository, type SqlClient
} from "../infrastructure/persistence/SqlEnrollmentRepository";

export function createConfirmEnrollment(db: SqlClient): ConfirmEnrollment {
  return new ConfirmEnrollment(new SqlEnrollmentRepository(db));
}
```

The **composition root** is allowed to import both the use case and the SQL adapter to wire them together. The entity and use case **do not import upward** from the composition root or database driver. When storage needs to change to a different adapter, policy code can stay intact **if the port and business semantics still hold**.

## 8. Identity, ORM Sessions, and Concurrency Consistency

An ORM can provide useful features, yet it cannot replace domain lifecycle design.

### 8.1. An Identity Map Is Not Full Business Identity

ORMs commonly manage an **identity map within a session/persistence context**: each row by primary key may be represented by the same managed object within that session. This provides reference consistency inside the session, but it does not prove that two objects loaded in **two different requests** are two distinct business entities.

After the session closes, the domain entity still has identity `ENR-42`. When reloaded, the new object may have a different memory reference while still representing the same enrollment.

### 8.2. Managed/Detached Is Not Synonymous with PENDING/CONFIRMED

ORM state and business state are **two orthogonal axes**:

| ORM State or Operation | Technical Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| New/transient | Object is not yet managed/persisted by the ORM | Enrollment request has not been submitted |
| Managed | Object is currently tracked by the persistence context | Enrollment has been confirmed |
| Detached | Object is no longer attached to an active context | Enrollment has been cancelled |
| Removed/deleted | ORM plans to delete or has deleted the row | Business rules permitted cancellation |
| Flush/commit | Synchronizes or commits the storage transaction | All business rules have been verified |

You may need **soft deletes** or to retain enrollment history after cancellation. Calling `repository.delete(id)` cannot replace `enrollment.cancel()` if policy requires checking permissions, deadlines, or releasing seats.

### 8.3. Lost Updates and Optimistic Concurrency

Suppose two requests load `Enrollment(id=ENR-42, status=PENDING)`, and then one request **confirms** while the other **cancels**. If both save using an `UPDATE` without version checking, the later write can overwrite the earlier one even though it acted on stale data.

A common mechanism is **optimistic locking**:

```sql
UPDATE enrollments
SET status_code = :new_status,
    row_version = row_version + 1
WHERE enrollment_id = :id
  AND row_version = :expected_version;
```

If the updated row count is **0**, the adapter can detect a version conflict or missing record and report it per the designed contract. Distinguish between those two causes when the application requires different handling. Another approach is using transactions with appropriate locking.

For the **offering capacity** constraint, checking the version of *a single enrollment* is not enough; confirmation must be protected against the offering's total seat count. An entity only protects its internal invariants; **cross-aggregate rules require a broader consistency boundary**.

Do not have the use case pass `EntityManager` or `PrismaTransactionClient` directly just to handle concurrency. If the use case needs semantics like "atomically confirm while capacity remains," design a port or unit of work that expresses those semantics and let the adapter provide the underlying mechanism.

## 9. Testing Domain Entities Independently of the ORM

### 9.1. Unit Tests for Identity and Lifecycle

```typescript
// tests/Enrollment.test.ts - illustrated with Vitest
import { expect, it } from "vitest";
import { Enrollment } from "../domain/Enrollment";

const requestedAt = new Date("2026-12-01T10:00:00.000Z");

it("preserves identity after confirming then cancelling", () => {
  const enrollment = Enrollment.request({
    id: "ENR-42",
    learnerId: "L-09",
    offeringId: "O-11",
    requestedAt
  });

  const originalId = enrollment.id;
  enrollment.confirm();
  expect(enrollment.status).toBe("CONFIRMED");
  enrollment.cancel();
  expect(enrollment.status).toBe("CANCELLED");
  expect(enrollment.id).toBe(originalId);
});

it("disallows confirming a cancelled enrollment", () => {
  const enrollment = Enrollment.request({
    id: "ENR-42",
    learnerId: "L-09",
    offeringId: "O-11",
    requestedAt
  });
  enrollment.cancel();

  expect(() => enrollment.confirm())
    .toThrow("ONLY_PENDING_CAN_BE_CONFIRMED");
});

it("recognizes the same entity despite differing status", () => {
  const previous = Enrollment.rehydrate({
    id: "ENR-42", learnerId: "L-09", offeringId: "O-11",
    status: "PENDING", requestedAt
  });
  const latest = Enrollment.rehydrate({
    id: "ENR-42", learnerId: "L-09", offeringId: "O-11",
    status: "CONFIRMED", requestedAt
  });

  expect(previous === latest).toBe(false);
  expect(previous.sameIdentityAs(latest)).toBe(true);
});
```

These tests **need no ORM, HTTP server, or database**; they verify policies and identity semantics. Tests for `rehydrate()` receiving invalid data are also necessary, because persisted data may have been written by older software versions.

### 9.2. Unit Tests for Use Cases via a Fake Repository

```typescript
// tests/ConfirmEnrollment.test.ts - illustrated with Vitest
import { expect, it } from "vitest";
import { Enrollment } from "../domain/Enrollment";
import { ConfirmEnrollment }
  from "../application/enrollment/ConfirmEnrollment";
import type { EnrollmentRepository }
  from "../application/enrollment/EnrollmentRepository";

class FakeEnrollments implements EnrollmentRepository {
  readonly saved: Enrollment[] = [];
  constructor(private readonly enrollment: Enrollment | null) {}

  async findById(id: string): Promise<Enrollment | null> {
    return this.enrollment?.id === id ? this.enrollment : null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    this.saved.push(enrollment);
  }
}

it("confirms a pending enrollment and requests persistence", async () => {
  const original = Enrollment.request({
    id: "ENR-42", learnerId: "L-09", offeringId: "O-11",
    requestedAt: new Date("2026-12-01T10:00:00.000Z")
  });
  const repository = new FakeEnrollments(original);

  const result = await new ConfirmEnrollment(repository)
    .execute("ENR-42");

  expect(result).toBe("CONFIRMED");
  expect(repository.saved).toHaveLength(1);
  expect(repository.saved[0].status).toBe("CONFIRMED");
});
```

Fakes ensure the use case does not need a SQL adapter to test **business orchestration**. However, unit tests with fakes do not prove that SQL queries, mappers, optimistic locking, or transactions work properly.

### 9.3. Integration Tests for the ORM/SQL Adapter

Dedicated persistence-layer tests should verify:

1. Rows inserted or read from the database map accurately to domain identity, status, and timestamps.
2. After persisting and reloading, the entity has **the same business identity** and the permitted state.
3. Schema constraints and duplicate-ID checks hold under concurrent access.
4. When two updates target the same version, the adapter detects the lost update per the chosen strategy.
5. Invalid rows (unknown status, bad timestamp) raise errors properly rather than being silently corrected.
6. Lazy loading, cascades, transactions, relationship mappings, and migrations are tested against appropriate infrastructure.

Architecture tests or lint rules can block `domain` from importing `infrastructure`/ORM and block `application` from importing storage implementations. This turns the Dependency Rule from advice into a repeatable check.

## 10. Common Pitfalls When Confusing Domain Entities with ORM Entities

| Symptom | Impact | Corrective Direction |
| --- | --- | --- |
| Using `@Entity` or `PrismaModel` and calling it a domain entity solely because of the class name | Business rules become coupled to ORM details | Identify behaviors/invariants first; evaluate whether a separate domain model is needed |
| Entity has only getters/setters while use cases mutate status arbitrarily | Transition rules scatter, invariants are hard to protect | Use meaningful methods like `confirm()`, `cancel()` |
| Comparing entities solely by all current attributes | An entity whose state changes is treated as a different object | Compare by identity within the proper context |
| Using email or person name as the learner's ID | Mutable attributes make identity unstable | Choose a durable identifier and keep email as an attribute |
| Using `===` to infer the same domain entity across two requests | Object references do not express identity across loads | Compare IDs appropriately, considering data versions when needed |
| ORM constructor allows freely setting all fields before saving | Can produce invalid domain states | Block at domain factories/transitions and back up with storage constraints |
| Transitioning to `CANCELLED` by deleting the row | Loses history and bypasses cancellation checks | Model cancellation behavior per rules; separate it from technical deletion |
| Letting the domain query the database directly to check capacity | Violates the Dependency Rule, hard to test and control transactions | Use case orchestrates via ports; adapter executes consistent checks/writes |
| Ignoring version/concurrency because "the ORM will handle it" | Can overwrite updates or exceed capacity | Define consistency boundaries and configure tested locking mechanisms |
| Always creating two classes with 1:1 mapping for every CRUD screen | Increases complexity and maintenance cost | Separate where boundaries add clear value, prioritizing key policies |
| DTO/API returns an ORM entity with lazy relationships directly | Leaks schema, triggers hidden queries, or exposes data | Map to dedicated output models in the adapter |

## 11. Workflow for Identifying Entities from Real Requirements

When analyzing an unfamiliar domain, you can proceed as follows:

1. **Capture the business language:** which objects need continuous tracking across multiple events? How do users identify them?
2. **Separate identity from attributes:** identify what can change and what keeps the entity the same; clarify the uniqueness scope.
3. **Map the lifecycle:** list statuses, transition commands, valid preconditions, and forbidden cases.
4. **Identify invariants:** do rules belong to one entity or require coordinating multiple entities/aggregates? What must hold under concurrent processing?
5. **Place behavior in the domain when data suffices:** use business-named methods and avoid open setters.
6. **Place orchestration in use cases:** fetch data and invoke the domain via ports; never let entities import adapters or frameworks.
7. **Design a separate persistence model when needed:** configure tables, keys, indexes, ORM relationships, mappings, and transaction mechanisms in infrastructure.
8. **Test each boundary:** unit test identity/lifecycle, test use cases with fakes, integration test adapters, and enforce architecture rules.

### Quick Decision Matrix

| Question | If the answer is "yes" | Recommendation |
| --- | --- | --- |
| Must the object keep the same identity across multiple changes? | Needs identification by a stable ID | Consider a **domain entity** |
| Does the object only matter for its current value, with no separate lifecycle? | Two identical values can be considered equivalent | Consider a **value object** |
| Does the class have decorators, proxies, storage keys, and dirty checking? | Serves ORM/persistence | Place technical responsibilities in the adapter |
| Do rules need testing without a database connection? | Important policy needs independence | Separate behavior/entity from the ORM class when beneficial |
| Can multiple requests modify the same entity concurrently? | Risk of lost updates or invariant violations | Define transactions/locking and test concurrency |
| Does data need storing without significant policies? | Mostly CRUD/mapping | Keep the design lean and avoid unnecessary layer separation |

## 12. Exercises and Self-Check Questions

**Exercise A — Identity:** In a sales system, a customer changes their phone number, email, and address while keeping the same customer code. Explain why this is usually **the same entity**. If email were used as the primary key, what would happen when changing email? Distinguish a business ID from a technical key.

**Exercise B — Lifecycle:** Draw a state diagram for `Order` with `DRAFT`, `PLACED`, `PAID`, and `CANCELLED`. Define valid state transitions and rejected cases. Identify which operations require data from another entity or a payment gateway.

**Exercise C — Distinguishing ORM:** A class has `@Entity`, `@Id`, and `@ManyToOne`, alongside an `approve()` method checking business conditions. Point out which parts are ORM details and which are policy. Propose how to separate them if the core must not depend on JPA.

**Exercise D — Concurrency:** Two requests both read a `PENDING` enrollment; then one confirms while the other cancels. Using only `UPDATE status_code WHERE id` can cause what failure? Propose at least one conflict-detection strategy and how to test it.

**Exercise E — Mapping:** An ORM row has `row_version`, `status_code`, and `created_timestamp`. The domain entity has `status`, `requestedAt`, and behavior `confirm()`. Which data should pass through the mapper? What must be checked during `rehydrate()`?

**Self-Check Questions:**

1. Why can two distinct objects in memory represent the same domain entity?
2. When does an entity's ID need to include `tenantId` or a contextual scope?
3. Why does the ORM's `managed` state not indicate that an enrollment is `CONFIRMED`?
4. Why shouldn't calling `repository.delete(id)` be treated as the business operation "cancel enrollment"?
5. Must a domain entity always be an ORM-annotated class? Distinguish an entity in Clean Architecture from a domain entity in DDD.
6. In the `ConfirmEnrollment` example, what must be added to prevent exceeding capacity when multiple users confirm simultaneously?
7. Why do we still need integration tests for the SQL adapter even after separating the mapper and domain entity?

## 13. Conclusion

A **domain entity** expresses a business object with **identity and lifecycle**; state changes through behavior must preserve invariants while identity remains stable within the domain scope. An **ORM entity** expresses how a framework maps and manages data, with a session/persistence lifecycle distinct from the business lifecycle. These two meanings of "entity" should not be merged into one.

In Clean Architecture, entities and use cases must protect **policies** from HTTP, databases, ORMs, and frameworks under the **Dependency Rule**. Repository ports are owned by the inside, outer adapters implement storage and mapping, and the composition root wires concrete implementations. Separating domain entities from ORM entities is not a formalistic ritual: its value lies in **making it easier to model identity, test transitions, uphold invariants, and swap storage mechanisms under control**. When business logic is simple, a leaner design with fewer layers may be appropriate; when policies are critical and lifecycles are complex, clear boundaries help the system evolve safely.
