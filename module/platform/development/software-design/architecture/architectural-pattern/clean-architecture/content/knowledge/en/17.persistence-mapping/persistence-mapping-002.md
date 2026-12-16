# Mapping Identity, Value Objects, Relationships, and Lifecycle States

## 1. The Problem: Persisting a Domain Model Without Distorting Its Meaning

A learner enrolls in a course. In the domain, we might have concepts like `Learner`, `Course`, and `Enrollment`. `Enrollment` has its own identity, links to a learner and a course, carries a status of `ACTIVE` or `CANCELLED`, has an enrollment timestamp, and holds immutable values such as `EnrollmentId`, `CourseId`, or `Money`.

In the database, those concepts might be stored as:

- An `id` column of type UUID, ULID, or bigint.
- Two foreign keys `learner_id` and `course_id`.
- A `status` column of type text or enum.
- A timestamp column.
- Several columns representing the components of a Value Object.

**Persistence mapping** is the process of translating between the domain model and the storage structure while preserving the true meaning of identity, values, relationships, and lifecycle states.

If you use an ORM entity directly as a domain entity, the domain can become coupled to decorators, lazy-loading proxies, sessions, and how the ORM manages relationships. If mapping is just mechanical field copying, data can lose invariants: two Enrollments sharing an identity, `Money` with an invalid currency, relationships pointing to a different tenant, or an invalid state reconstituted into a domain object.

This lesson belongs to the **Persistence Mapping** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module applies Clean Architecture to separate business policy from UI, databases, and frameworks according to the **Dependency Rule**; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems remain easier to change.

After this lesson, learners will be able to:

1. Distinguish domain identity from a primary key and choose a stable way to store identity.
2. Map Value Objects as atomic, embedded, or multi-column structures without losing invariants.
3. Persist entity relationships using foreign keys and IDs without pulling the entire object graph into an aggregate.
4. Reconstitute entities/aggregates from stored data through a controlled boundary.
5. Map lifecycle states, timestamps, soft deletes, and versions without letting the database schema dictate business logic.
6. Handle legacy data, new enums, migrations, optimistic concurrency, and mapping errors.
7. Test round-trip mapping, repository contracts, transactions, and data integrity.

> **Core Principle:** The domain model defines the meaning of identity, value, relationship, and lifecycle. The persistence adapter decides how to store those meanings using tables, columns, keys, JSON, or an ORM.

## 2. Where Persistence Mapping Sits in Clean Architecture

Persistence mapping sits outside the domain/application core. A use case needs the ability to save or load data via an output port. The adapter implements the port using a database driver or ORM, then maps storage structures into neutral types or domain objects.

```
flowchart TB
    UC["Application Use Case"]
    Port["Repository / Unit of Work Port"]
    Adapter["Persistence Adapter"]
    Mapper["Persistence Mapper"]
    DB[("Database schema")]
    Domain["Domain Entity + Value Objects"]

    UC -->|"calls contract"| Port
    Port -.->|"implemented by"| Adapter
    Adapter --> Mapper
    Mapper -->|"reconstitute / persist"| Domain
    Mapper -->|"row / columns"| DB
```

The diagram shows responsibilities and data flow. The **Dependency Rule** governs source code import directions:

- Domain does not import ORMs, SQL drivers, or migration frameworks.
- Application owns the repository/output port needed by the use case.
- The persistence adapter imports the port and domain types to implement them.
- The composition root instantiates the database adapter and injects it into the use case.

A repository can return a domain aggregate if the use case needs aggregate behavior; a query adapter can return a read DTO if only data presentation is needed. There is no requirement that every query build a domain entity.

### 2.1. Runtime Calls and Source Dependencies Are Two Different Things

Runtime:

```
sequenceDiagram
    participant U as Use Case
    participant R as Repository Port
    participant P as PostgreSQL Adapter
    participant DB as Database

    U->>R: get(EnrollmentId)
    R->>P: invoke injected implementation
    P->>DB: SELECT row
    DB-->>P: persistence row
    P->>P: validate + map
    P-->>U: Domain Enrollment
```

Source code:

```
flowchart LR
    Adapter["PostgreSQL Adapter"] --> Port["Application Repository Port"]
    Adapter --> Domain["Domain Types"]
    Application["Use Case"] --> Port
    Application --> Domain
    Bootstrap["Composition Root"] --> Adapter
    Bootstrap --> Application
```

The use case calls the repository at runtime without importing `PostgresEnrollmentRepository`. The adapter depends on the inner abstraction. Mapping is not a reason to bring SQL types or ORM models into the domain.

## 3. Distinguishing Domain Identity from Database Keys

### 3.1. Identity Is What Makes an Entity Continue to Be Itself

An **Entity** is identified by its identity throughout its lifecycle. Two enrollments may share the same learner, course, status, and nearly identical creation timestamps, yet still be two different entities if their identities differ.

For example:

- `enr-100` is the enrollment created the first time.
- The enrollment is cancelled but remains for auditing.
- The learner enrolls again, and the system creates `enr-245`.
- Two entities having identical field values does not make them the same entity.

Identity is a domain concept. A primary key is a database mechanism used to identify a row. They may use the same value, though they do not always have to.

### 3.2. Surrogate Keys and Natural Keys

| Key Choice | Example | Pros | Risks / Limits |
| --- | --- | --- | --- |
| **Surrogate key** | UUID, ULID, sequence ID | Stable, decoupled from business attributes, easy to reference | Requires ID generation and uniqueness management |
| **Natural key** | Organization-issued student code | Business-meaningful, usable for lookup | Can change, be reused, or collide across tenants |
| **Composite key** | `(tenant_id, course_code)` | Reflects natural scope | Complex to reference and update components |
| **External identity** | `(provider, external_ref)` | Used for integrations | Must handle per-provider uniqueness and mapping lifecycle |

Do not choose a natural key simply because it is readable. If a student code can change when transferring schools, using it as a long-term identity can force updates across every foreign key and audit reference. You can keep a stable surrogate domain identity while storing the business code as an attribute with a tenant-scoped unique constraint.

### 3.3. A Value Object for `EnrollmentId`

```ts
// domain/EnrollmentId.ts
export class EnrollmentId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: string): EnrollmentId {
    const value = raw.trim();
    if (!/^enr-[a-z0-9-]{3,80}$/.test(value)) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }
    return new EnrollmentId(value);
  }

  equals(other: EnrollmentId): boolean {
    return this.value === other.value;
  }
}
```

`EnrollmentId` is a Value Object representing the identity of `Enrollment`. In the domain, identity is compared by the ID's value:

```ts
const sameEnrollment =
  EnrollmentId.from("enr-100").equals(
    EnrollmentId.from("enr-100")
  ); // true
```

In the database, `enrollment.id` may be a UUID, a bigint, or the string `enr-100`. The adapter is responsible for converting it. If the database uses a UUID while the domain uses a prefixed ID, the mapper can store the raw UUID and maintain the public format at the boundary; there is no need to force the domain to know the column schema.

### 3.4. Tenant-Scoped Identity

If learner code `S001` can appear across multiple schools, the natural key must be scoped:

- Unique `(tenant_id, learner_code)`.
- Domain identity can still be a global `LearnerId`.
- Repository lookups need to receive tenant context when a use case may access only the current tenant's data.

Do not infer the tenant from the ID or rely on hard-to-guess UUIDs as an authorization mechanism. Identity answers "which object"; authorization answers "is the actor allowed to access it".

## 4. Mapping Identity from Domain to Database

There are several strategies. Choose a strategy with a clear contract, and do not let the ORM generate a different identity unknown to the adapter.

### 4.1. Domain ID Is the Primary Key

Example:

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL
);
```

Domain `EnrollmentId` can wrap a UUID; the adapter serializes the UUID value into the `id` column and parses it back when loading. This approach is straightforward when IDs are generated before writing and do not rely on a database sequence.

### 4.2. Database Surrogate Key Separate from Domain ID

```sql
CREATE TABLE enrollments (
  row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  enrollment_ref VARCHAR(100) NOT NULL UNIQUE,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL
);
```

- `row_id` is the technical key for the database, indexes, and joins.
- `enrollment_ref` is the identity used by the domain and application.
- The mapper reads `enrollment_ref` to reconstitute `EnrollmentId`.
- Do not expose `row_id` in the public API if it is not part of the contract.

This strategy is useful when a legacy schema already has a numeric primary key, yet the domain needs a different stable identity. Changing the technical primary key does not necessarily change the domain identity.

### 4.3. Do Not Use List Order as Identity

Some legacy systems use line numbers in a file, array positions, or table indices to identify entities. That approach is unstable under sorting, deletion, imports, or pagination. Identity must exist independently of display position.

### 4.4. Where Should IDs Be Generated?

Common options:

- The use case calls an `EnrollmentIdSource` output port.
- A domain factory receives an already-allocated ID and creates the entity.
- The domain generates the ID itself using a pure generator if the algorithm has no infrastructure dependencies.
- The database generates the ID and the adapter returns it, when the system clearly designs reconstitution after insert.

In Clean Architecture, if the use case needs to know the ID before writing—or if events/outbox records need the same ID—injecting `EnrollmentIdSource` is an easily testable choice. If using a database sequence, do not let the domain import a database client to call `nextval`.

## 5. Mapping Value Objects

A Value Object represents a meaningful value and is compared by value. Persistence mapping must preserve:

- Constituent components.
- Units and format.
- Creation invariants.
- Equality rules.
- Serialization/deserialization rules.

A Value Object may be stored as one column or multiple columns. How it is stored does not determine its domain nature.

### 5.1. Simple Value Object: `CourseId`

```ts
// domain/CourseId.ts
export class CourseId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: string): CourseId {
    const value = raw.trim();
    if (!/^[a-z0-9][a-z0-9-]{1,63}$/.test(value)) {
      throw new Error("INVALID_COURSE_ID");
    }
    return new CourseId(value);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }
}
```

Mapping:

```ts
function courseIdToColumn(id: CourseId): string {
  return id.value;
}

function courseIdFromColumn(value: string): CourseId {
  return CourseId.from(value);
}
```

The adapter does more than cast types. `courseIdFromColumn` checks whether the DB data still obeys the domain invariant. If an old row contains a malformed value, the mapper should raise a meaningful, logged data error instead of producing an invalid `CourseId`.

### 5.2. Multi-Component Value Object: `Money`

```ts
// domain/Money.ts
export type CurrencyCode = "VND" | "USD";

export class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode
  ) {
    Object.freeze(this);
  }

  static of(
    minorUnits: bigint,
    currency: CurrencyCode
  ): Money {
    if (minorUnits < 0n) {
      throw new Error("NEGATIVE_MONEY_NOT_ALLOWED");
    }
    if (currency !== "VND" && currency !== "USD") {
      throw new Error("UNSUPPORTED_CURRENCY");
    }
    return new Money(minorUnits, currency);
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
```

`Money` consists of **the amount in minor units** and **the currency code**. Never store only the amount while dropping the currency; `10000 VND` and `10000 USD` are not the same value.

A relational schema:

```sql
CREATE TABLE course_prices (
  course_id UUID PRIMARY KEY,
  amount_minor_units BIGINT NOT NULL CHECK (amount_minor_units >= 0),
  currency_code CHAR(3) NOT NULL
);
```

Mapper:

```ts
type MoneyRow = {
  amount_minor_units: string | bigint;
  currency_code: string;
};

function moneyFromRow(row: MoneyRow): Money {
  const amount = typeof row.amount_minor_units === "bigint"
    ? row.amount_minor_units
    : BigInt(row.amount_minor_units);

  if (row.currency_code !== "VND" &&
      row.currency_code !== "USD") {
    throw new Error("UNKNOWN_CURRENCY_IN_DATABASE");
  }

  return Money.of(amount, row.currency_code);
}
```

Many PostgreSQL drivers return `BIGINT` as a string to avoid precision loss. The adapter needs to parse with `BigInt`; casting directly to a JavaScript `number` can lose precision past `Number.MAX_SAFE_INTEGER`.

The `minorUnits` unit must be defined per currency. This example uses an integer in the chosen smallest unit; multi-currency systems need an explicit exponent table/rule rather than assuming every currency has two decimal places.

### 5.3. Embedded Value Object: `Address`

An address may consist of street, ward, city, and country. In the domain, it is a single value with shared invariants; in a relational schema, it can be stored as multiple columns on the same aggregate:

```sql
CREATE TABLE learners (
  id UUID PRIMARY KEY,
  address_street VARCHAR(200),
  address_ward VARCHAR(100),
  address_city VARCHAR(100),
  address_country_code CHAR(2)
);
```

Domain:

```ts
export class Address {
  private constructor(
    readonly street: string,
    readonly ward: string,
    readonly city: string,
    readonly countryCode: string
  ) {
    Object.freeze(this);
  }

  static create(input: {
    street: string;
    ward: string;
    city: string;
    countryCode: string;
  }): Address {
    const street = input.street.trim();
    const city = input.city.trim();
    const countryCode = input.countryCode.toUpperCase();

    if (!street || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new Error("INVALID_ADDRESS");
    }

    return new Address(
      street,
      input.ward.trim(),
      city,
      countryCode
    );
  }
}
```

The mapper can read/write the `address_*` columns without creating an `AddressRow` entity with its own identity if the address has no independent lifecycle.

### 5.4. When Should a Value Object Have Its Own Table?

A multi-part value does not automatically need its own table. Ask:

- Does it have its own identity?
- Is it shared across multiple aggregates and updated independently?
- Does it have its own lifecycle, history, or access permissions?
- Does it frequently need to be queried independently?

If the answers to those questions are yes, the concept may have become an entity/aggregate or a separate storage resource. If not, embedded columns or JSON may be more suitable.

### 5.5. JSON Columns and Value Objects

You can store value structures in JSON/JSONB when:

- The structure rarely needs joins.
- Querying by individual nested components is not central.
- The schema has explicit versioning and validation.
- A single aggregate owns the entire value.

Drawbacks:

- Hard to enforce foreign keys on individual elements.
- SQL constraints can become complex.
- Schema changes require migration/compatibility handling.
- Indexing/querying by JSON fields is database-dependent.

Do not choose JSON simply because the mapper is easy to write; choose based on querying, constraint, and lifecycle needs.

## 6. Mapping Entity Relationships and Aggregate Boundaries

### 6.1. Domain Relationships Do Not Have to Be a Full Object Graph

In the domain, `Enrollment` can know the learner and course via identity:

```ts
export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private currentStatus: EnrollmentStatus
  ) {}

  // business behaviors...
}
```

Database storage:

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL,
  FOREIGN KEY (tenant_id, learner_id)
    REFERENCES learners (tenant_id, id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses (tenant_id, id)
);
```

`Enrollment` only holds `LearnerId` and `CourseId`; repositories can load `Learner` or `Course` when a use case needs them. Not every `Enrollment` needs to carry the entire `Learner` and `Course` object graph.

For those two composite foreign keys to be valid in PostgreSQL, the `learners` and `courses` tables need a corresponding primary key or unique constraint on `(tenant_id, id)`. Even if `id` is a globally unique UUID referenced on its own, you still need to check tenant consistency in the application or via appropriate constraints; a foreign key pointing only to `id` does not automatically guarantee two records belong to the same tenant.

### 6.2. Aggregate Boundaries Define Transaction Ownership

In DDD, an aggregate is the consistency boundary of a domain model. Typically, one aggregate is loaded/saved as a single unit; other aggregates are referenced by identity. This rule helps avoid overly large object graphs and hard-to-control transactions.

For example:

- The `Course` aggregate owns capacity and enrollment-open status.
- The `Enrollment` aggregate owns a learner's enrollment state.
- `Enrollment` references `CourseId` and `LearnerId`.
- The use case coordinates operations across aggregates via appropriate repositories/units of work.

There is no rule that every system must split aggregates identically to this example. Boundaries depend on which invariants must be protected atomically. If the invariant "the count of `ACTIVE` enrollments does not exceed capacity" spans `Course` and `Enrollment`, transaction/locking design must protect that scope.

### 6.3. One-to-Many and Many-to-Many

| Domain Relationship | Common Relational Mapping | Notes |
| --- | --- | --- |
| One-to-one | Unique FK or shared primary key | Must decide which entity owns the relationship |
| One-to-many | FK on the many-side table | Parent does not need to load all children in every use case |
| Many-to-many | Join table | If the relationship has attributes/lifecycle, consider a separate entity |
| Aggregate reference | Store ID/foreign key | Not required to store the whole object graph |
| Owned value collection | Child rows or JSON | No independent identity if owned solely by parent |

For example, `Enrollment`–`Course` is many Enrollments belonging to one Course. If a join table has attributes like `joined_at`, `status`, `cancelled_at`, it is no longer a pure join table; it represents an `Enrollment` entity with its own lifecycle.

### 6.4. Do Not Cascade Everything by Default

Cascading inserts/updates/deletes is convenient but can cause major side effects:

- Deleting a `Course` drags away `Enrollment` history needed for auditing.
- Saving an `Enrollment` accidentally writes changes to an attached `Learner` in the object graph.
- ORM cascade merge overwrites newer state from another request.

Configure cascades strictly according to defined ownership and lifecycle. For historical data, you usually need `restrict`, soft delete, or an explicit deletion workflow instead of blind cascade deletes.

## 7. Mapping Lifecycle States

### 7.1. Domain State and Persistence Representation

An entity usually has states and valid transitions. The database stores the current state, but **should not be the only place defining what state transitions mean**.

`Enrollment` example:

- `ACTIVE`: currently active.
- `CANCELLED`: cancelled.
- `COMPLETED`: learner completed the course.

Domain:

```ts
export type EnrollmentStatus =
  | "ACTIVE"
  | "CANCELLED"
  | "COMPLETED";

export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private currentStatus: EnrollmentStatus
  ) {}

  static reconstitute(input: {
    id: EnrollmentId;
    learnerId: LearnerId;
    courseId: CourseId;
    status: EnrollmentStatus;
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.status
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.currentStatus = "CANCELLED";
  }

  complete(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new Error("ONLY_ACTIVE_ENROLLMENT_CAN_COMPLETE");
    }
    this.currentStatus = "COMPLETED";
  }
}
```

The `cancel()` and `complete()` methods guard transitions. Do not allow controllers or ORM setters to assign `status = "CANCELLED"` directly and bypass invariants.

### 7.2. State Transition Diagram

```
stateDiagram-v2
    [*] --> ACTIVE: create
    ACTIVE --> CANCELLED: cancel
    ACTIVE --> COMPLETED: complete
    CANCELLED --> [*]
    COMPLETED --> [*]
```

This is an illustrative lifecycle model. A real product might allow undoing a cancellation, renewing, or transitioning to `EXPIRED`; transitions and conditions must be clearly specified before changing the enum.

### 7.3. Database Constraints Are an Additional Layer of Protection

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  status VARCHAR(20) NOT NULL
    CHECK (status IN ('ACTIVE', 'CANCELLED', 'COMPLETED'))
);
```

Constraints prevent values outside the allowed set, but do not replace the full domain policy. A `CHECK` on one column does not know whether the actor is authorized to cancel, when the course started, or whether the enrollment qualifies for completion.

Database triggers can be used when data invariants must be protected across multiple writers, but observability, testing, and coupling to the DB must be weighed. Complex business workflows should still be orchestrated by use cases/domain.

### 7.4. Enum Evolution and Unknown Values

When the domain adds a `SUSPENDED` status, old databases or old consumers may encounter an unknown value. The mapper must not silently cast:

```ts
const status = row.status as EnrollmentStatus; // Unsafe
```

Instead, check at runtime:

```ts
function statusFromRow(value: string): EnrollmentStatus {
  switch (value) {
    case "ACTIVE":
    case "CANCELLED":
    case "COMPLETED":
      return value;
    default:
      throw new Error("UNKNOWN_ENROLLMENT_STATUS");
  }
}
```

Data errors must be logged and handled according to a compatibility strategy. If the system uses rolling deployments, migration and consumer ordering is needed so old code does not read a new enum before it is ready.

## 8. Reconstitution: Restoring an Entity from Stored Data

Creating a new entity and reconstituting an existing entity are two different operations.

- `create()` usually applies creation preconditions.
- `reconstitute()` restores a valid previously saved state.
- `restore()` in some domains may be a business behavior that restores from a soft-deleted state; do not confuse it with the mapper reading a row.

### 8.1. Why Not Call the Creation Factory When Reading a Row?

An existing entity may be in `CANCELLED` or `COMPLETED` status. A `createActive()` factory only allows creating new ones in `ACTIVE`. If the repository calls that factory when loading every row, historical data cannot be restored properly.

Example:

```ts
export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private statusValue: EnrollmentStatus
  ) {}

  static create(
    id: EnrollmentId,
    learnerId: LearnerId,
    courseId: CourseId
  ): Enrollment {
    return new Enrollment(id, learnerId, courseId, "ACTIVE");
  }

  static reconstitute(input: {
    id: EnrollmentId;
    learnerId: LearnerId;
    courseId: CourseId;
    status: EnrollmentStatus;
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.status
    );
  }
}
```

`reconstitute()` should be a controlled API, not a public constructor open to every caller. It can live in a domain factory or a restricted-access persistence mapping module depending on the language and project structure.

### 8.2. Do Not Skip Invariants During Reconstitution

Reconstitution does not mean "trust every row." The mapper needs to check:

- Is the ID properly formatted?
- Are foreign keys valid and matching the tenant?
- Is the status within the set the domain understands?
- Do timestamps have the right unit and timezone?
- Are money and currency valid?
- Is `version` a valid value?
- Are required fields `null` due to legacy data or a migration error?

If DB data violates an invariant, it should be caught at the persistence/domain boundary, with the row/entity reference and cause recorded in a controlled way. Do not build a half-valid object and let the failure surface later in another use case.

### 8.3. Mapping a Persistence Row to a Domain Entity

```ts
type EnrollmentRow = {
  id: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  created_at: Date;
  version: number;
};

function toDomain(row: EnrollmentRow): Enrollment {
  return Enrollment.reconstitute({
    id: EnrollmentId.from(row.id),
    learnerId: LearnerId.from(row.learner_id),
    courseId: CourseId.from(row.course_id),
    status: statusFromRow(row.status)
  });
}
```

This example omits several fields to focus on identity, relationships, and lifecycle. In practice, if the domain needs `createdAt`, `cancelledAt`, `completedAt`, or `version` to protect behavior, the mapper must convert all of those facts.

### 8.4. Mapping a Domain Entity to a Row

```ts
type EnrollmentWriteRow = {
  id: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: EnrollmentStatus;
};

function toRow(entity: Enrollment): EnrollmentWriteRow {
  return {
    id: entity.id.value,
    tenant_id: entity.tenantId.value,
    learner_id: entity.learnerId.value,
    course_id: entity.courseId.value,
    status: entity.status
  };
}
```

A domain entity does not necessarily need a `tenantId` getter in every design. If tenant is a repository/use case scope, the adapter can receive the tenant separately from the transaction context. The example above merely illustrates the conversion. Choose one clear owner for the tenant and avoid storing the same information from multiple sources that could conflict.

## 9. Mapping Relationships by ID and Repository

### 9.1. Repository Loads Aggregates by Boundary

A repository for `Enrollment` may have the contract:

```ts
// application/ports/EnrollmentRepository.ts
export interface EnrollmentRepository {
  findById(
    tenantId: TenantId,
    id: EnrollmentId
  ): Promise<Enrollment | null>;

  save(enrollment: Enrollment): Promise<void>;
}
```

A use case needing cancellation behavior can load the aggregate, call `cancel()`, and save:

```ts
const enrollment = await repository.findById(
  actor.tenantId,
  command.enrollmentId
);

if (!enrollment) return { kind: "not_found" };

enrollment.cancel();
await repository.save(enrollment);
```

The repository adapter decides how to query the row, map it to an entity, track version, and update. Application does not need to know about the ORM Unit of Work or SQL statements.

### 9.2. When to Use a Reference ID Instead of an Object?

If `Enrollment` only needs `courseId` to guarantee which course it belongs to, holding the ID is enough. If a use case needs `course.title` for display, a query projection joining `course` can be used without forcing the `Enrollment` domain aggregate to hold a `Course` object.

Avoid this model:

```
Enrollment
  -> Learner
      -> Enrollments[]
          -> Course
              -> Enrollments[]
```

Circular object graphs make lazy loading, serialization, and transactions hard to control. Referencing by identity keeps aggregate boundaries clear.

### 9.3. Foreign Keys and Domain Identity

Foreign keys protect referential integrity in the DB. They do not automatically guarantee:

- That the actor has permission to access the row.
- That the relationship has the right business meaning.
- That two rows belong to the same tenant.
- That the lifecycle state is valid.
- That an update followed a valid transition.

Use foreign keys, unique constraints, and check constraints as a **data protection layer** complementing domain policy.

## 10. ORM Mapping: Keeping the Framework Outside

An ORM can assist with mapping, but should not dictate domain structure just because decorators are convenient.

### 10.1. Active Record and Data Mapper

| Pattern | Characteristics | Tradeoff with Clean Architecture |
| --- | --- | --- |
| **Active Record** | Object holds both data and save/query methods | Easy to start, but domain typically depends on persistence |
| **Data Mapper** | Independent domain object; mapper/repository translates to DB | Keeps domain pure, requires writing explicit mappings |
| **Separate ORM entity** | Framework model representing rows/relationships | Fits in the adapter; does not have to be the domain entity |
| **Pure domain entity** | Has identity and behavior, unaware of ORM | Easy to test; adapter must reconstitute/persist |

With Clean Architecture, Data Mapper generally helps keep the dependency direction clear. However, a system can still use an ORM on the outside and protect the domain as long as ORM models do not leak into inner layers.

### 10.2. Example: Prisma Model Is Not the Domain Model

The persistence schema might be:

```prisma
model EnrollmentRow {
  id        String @id @db.Uuid
  tenantId  String @map("tenant_id") @db.Uuid
  learnerId String @map("learner_id") @db.Uuid
  courseId  String @map("course_id") @db.Uuid
  status    String @db.VarChar(20)
  version   Int    @default(0)

  @@map("enrollments")
}
```

The domain model can be an `Enrollment` class with no `@map`, `@db.Uuid`, `PrismaClient`, or decorators. The persistence adapter converts:

- Prisma row → `Enrollment.reconstitute(...)`.
- `Enrollment` → Prisma update/create input.

Using generated Prisma types inside mapper/adapter files is reasonable. Importing them from domain/application pulls the framework inward.

### 10.3. Do Not Let Lazy Loading Become Hidden I/O

A getter like `enrollment.course` can silently issue SQL if the ORM lazy-loads. This makes it hard for the use case to know when I/O occurs, breaks purity in unit tests, and can fail if the transaction expires before the getter is invoked.

Load data explicitly via a repository/query port or projection. Domain behavior should not trigger hidden network or SQL calls.

### 10.4. Mapping Can Live in the Adapter or a Dedicated Module

A mapper can be pure functions in `adapters/persistence/mappers`. You do not need to create a service, factory, interface, and DI registration for every row type. Separate it when mapping is complex, reused, versioned, or needs independent testing.

## 11. Lifecycle States, Soft Delete, and History

### 11.1. Soft Delete Is Not Automatically a Domain Status

A `deleted_at` column may be a technical detail or reflect a business policy. Distinguish between:

- **Technical soft delete:** the row is hidden from normal queries yet kept for recovery/retention.
- **Business cancellation:** Enrollment is cancelled by domain rules, with actor/timestamp/reason.
- **Archival:** data is moved to archival storage per operational policy.
- **Retention/erasure:** data is deleted or anonymized per regulations.

Do not map every case to `status = DELETED` if they carry different business consequences.

### 11.2. Storing Consistent Lifecycle Timestamps

A schema may store:

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  status VARCHAR(20) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  cancelled_at TIMESTAMPTZ NULL,
  completed_at TIMESTAMPTZ NULL,
  cancelled_by_actor_id UUID NULL
);
```

Example invariants:

- When `ACTIVE`, `cancelled_at` and `completed_at` must be null.
- When `CANCELLED`, `cancelled_at` has a value.
- When `COMPLETED`, `completed_at` has a value.
- Never have both `cancelled_at` and `completed_at` set simultaneously.

These can be partially checked with DB constraints and fully protected in the domain. If the system needs a history of every transition, an `enrollment_status_history` table or domain events may fit better than simply overwriting the current status.

### 11.3. Transition History Is Not the Current Snapshot

Snapshot:

```text
id = enr-100
status = CANCELLED
```

History:

```text
ACTIVE    at 2026-12-01T09:00Z
CANCELLED at 2026-12-04T14:15Z by staff-17
```

If only the final state is stored, you cannot answer who cancelled and when without another audit mechanism. If history is needed, define it as part of business/audit requirements rather than assuming every entity must be event-sourced.

## 12. Optimistic Concurrency and Version Mapping

Two requests may both load `Enrollment` version 4. Request A cancels; request B completes. If both write without control, one change can overwrite the other.

### 12.1. Storing Version

```sql
ALTER TABLE enrollments
ADD COLUMN version INTEGER NOT NULL DEFAULT 0;
```

Domain/application can carry `version` as metadata needed by the repository, or the adapter can hold it in the persistence record depending on the contract. On save, the adapter performs compare-and-swap:

```sql
UPDATE enrollments
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4;
```

If `rowCount = 0`, the version changed or the row is no longer in scope. The adapter must distinguish conflict from not-found/forbidden according to a safe contract. Do not overwrite with a fresh update without reloading and re-evaluating business rules.

### 12.2. Optimistic Locking Does Not Replace Multi-Row Invariants

A version on a single `Enrollment` protects concurrent changes to that `Enrollment` itself. It does not automatically protect the invariant "do not exceed Course capacity" when multiple Enrollments are created. That rule needs locking, atomic updates, or constraints at the `Course` scope, or an appropriate reservation mechanism.

### 12.3. Returning Concurrency Conflicts Through the Port

Application can receive a standardized error:

```ts
export class ConcurrentModification extends Error {
  constructor() {
    super("CONCURRENT_MODIFICATION");
  }
}
```

The use case decides whether to retry, ask the user to try again, or return a conflict outcome per business policy. Do not let the use case depend on ORM exception classes.

## 13. Mapping When Schema Changes: Migrations and Compatibility

### 13.1. Adding a New Column

If adding `completed_at`, a safe order is typically:

1. Migration adds a compatible nullable/default column.
2. Adapter can read both old and new rows.
3. Deploy code that starts writing the new column.
4. Backfill data if needed.
5. Add constraints once data is valid.
6. Remove the old read path in a separate release once no consumers remain.

This is an example of **expand-and-contract**. The exact order depends on deployment and rollback strategy.

### 13.2. Renaming a Column

Do not rename a column and deploy code that only reads the new name in a single step if multiple application versions run concurrently. You can:

- Add the new column.
- Dual-write or use a temporary synchronization trigger.
- Backfill.
- Have the adapter read using a transition strategy.
- Switch writers/readers.
- Drop the old column once it is no longer used.

The mapper keeps the domain contract stable while the schema changes.

### 13.3. Changing Enum Representations

If the domain renames `CANCELLED` to `WITHDRAWN`, the database and APIs/events may continue using the old name for some time. The adapter can map both persistence values to the same domain status if their semantics are genuinely equivalent.

Do not map two states together just because their names sound similar. If `WITHDRAWN` has a different refund policy from `CANCELLED`, they may be two distinct domain concepts.

### 13.4. Versioning JSON/Value Snapshots

If storing `address_json` or `pricing_snapshot`, consider a schema version field:

```json
{
  "schemaVersion": 2,
  "street": "12 Example Road",
  "city": "Ho Chi Minh City",
  "countryCode": "VN"
}
```

The adapter can support versions 1 and 2, migrating on read or running a backfill. Avoid letting the domain receive raw JSON and guess the persistence structure.

## 14. Repository, Unit of Work, and Mapping Within a Transaction

### 14.1. Repository Is a Collection-Like Contract, Not a Public Database Wrapper

A port:

```ts
export interface EnrollmentRepository {
  findById(
    tenantId: TenantId,
    id: EnrollmentId
  ): Promise<Enrollment | null>;

  save(enrollment: Enrollment): Promise<void>;
}
```

should reflect domain/application needs. Avoid putting `findMany(options: Prisma.EnrollmentFindManyArgs)` into the port; that is an ORM API, not a use case contract.

### 14.2. Unit of Work Groups Changes Within a Transaction

A use case may need to write an `Enrollment` and an audit/outbox record in the same transaction:

```ts
export interface EnrollmentUnitOfWork {
  execute<T>(
    operation: (repositories: EnrollmentRepositories) => Promise<T>
  ): Promise<T>;
}
```

The adapter implements the transaction, repositories share the transaction context, and results are returned only after commit. The domain does not receive a connection handle.

Do not create a Unit of Work abstraction if the ORM/repository already has a simple, suitable transaction contract. Introduce it only when it expresses a real consistency boundary.

### 14.3. Mapping Must Complete Within the Transaction Lifecycle

If the adapter returns a lazy ORM object outside the transaction, accessing relationships after commit can fail or trigger uncontrolled queries. Map into domain objects or read DTOs while data is loaded and the session is still valid.

## 15. Complete Example: PostgreSQL Row ↔ Enrollment Domain Entity

### 15.1. Simplified Domain Types

```ts
export class LearnerId {
  private constructor(readonly value: string) {}
  static from(value: string): LearnerId {
    const v = value.trim();
    if (!v) throw new Error("INVALID_LEARNER_ID");
    return new LearnerId(v);
  }
}

export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private state: EnrollmentStatus,
    readonly version: number
  ) {}

  static reconstitute(input: {
    id: EnrollmentId;
    learnerId: LearnerId;
    courseId: CourseId;
    status: EnrollmentStatus;
    version: number;
  }): Enrollment {
    if (!Number.isSafeInteger(input.version) || input.version < 0) {
      throw new Error("INVALID_ENROLLMENT_VERSION");
    }
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.status,
      input.version
    );
  }

  get status(): EnrollmentStatus {
    return this.state;
  }

  cancel(): void {
    if (this.state !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.state = "CANCELLED";
  }
}
```

This snippet is a pure domain model; it does not import Prisma, SQL, decorators, or frameworks.

### 15.2. Persistence Row and Mapper

In this full example, the database uses a technical key `row_id` and a separate domain identity `enrollment_ref`:

```sql
CREATE TABLE enrollments (
  row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  enrollment_ref VARCHAR(100) NOT NULL UNIQUE,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL,
  version INTEGER NOT NULL DEFAULT 0
);
```

Foreign keys to learner/course can be added according to the actual schema and tenant model. To prevent cross-tenant references directly in the database, declare composite foreign keys to `(tenant_id, id)` pairs that have a unique constraint.

```ts
type EnrollmentDbRow = {
  enrollment_ref: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  version: number;
};

type EnrollmentDbWrite = {
  enrollment_ref: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: EnrollmentStatus;
  version: number;
};

function mapStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "ACTIVE":
    case "CANCELLED":
    case "COMPLETED":
      return value;
    default:
      throw new Error("UNKNOWN_ENROLLMENT_STATUS");
  }
}

function toEnrollment(row: EnrollmentDbRow): Enrollment {
  return Enrollment.reconstitute({
    id: EnrollmentId.from(row.enrollment_ref),
    learnerId: LearnerId.from(row.learner_id),
    courseId: CourseId.from(row.course_id),
    status: mapStatus(row.status),
    version: row.version
  });
}

function toDbWrite(
  tenantId: string,
  entity: Enrollment
): EnrollmentDbWrite {
  return {
    enrollment_ref: entity.id.value,
    tenant_id: tenantId,
    learner_id: entity.learnerId.value,
    course_id: entity.courseId.value,
    status: entity.status,
    version: entity.version
  };
}
```

The mapper converts types on both sides and checks invariants. `tenant_id` is passed separately from the repository scope in this example; if the domain entity owns the tenant, it can be mapped from the entity. Pick one authoritative source to avoid conflicts between `tenantId` in the context and on the entity.

### 15.3. Repository Adapter

```ts
export class PostgresEnrollmentRepository
  implements EnrollmentRepository {
  constructor(private readonly tx: SqlTransaction) {}

  async findById(
    tenantId: TenantId,
    id: EnrollmentId
  ): Promise<Enrollment | null> {
    const row = await this.tx.oneOrNone<EnrollmentDbRow>(
      "SELECT enrollment_ref, tenant_id, learner_id, course_id, " +
      "status, version FROM enrollments " +
      "WHERE tenant_id = $1 AND enrollment_ref = $2",
      [tenantId.value, id.value]
    );

    return row ? toEnrollment(row) : null;
  }

  async save(
    tenantId: TenantId,
    entity: Enrollment
  ): Promise<void> {
    const data = toDbWrite(tenantId.value, entity);

    const result = await this.tx.execute(
      "UPDATE enrollments SET status = $1, version = version + 1 " +
      "WHERE tenant_id = $2 AND enrollment_ref = $3 AND version = $4",
      [data.status, data.tenant_id, data.enrollment_ref, data.version]
    );

    if (result.rowCount !== 1) {
      throw new ConcurrentModification();
    }
  }
}
```

This is **adapter pseudocode**. Real drivers may return different result types; the repository must handle not-found, unique violations, deadlocks, cancellation, and transactions according to its contract. The update example illustrates compare-and-swap; decide whether the current version is incremented in the domain or the adapter so it is not incremented twice. In the snippet, the entity holds the loaded version and the adapter increments the column in the DB; if the domain needs the new version immediately within the same use case, the contract must return the new version or update the metadata appropriately.

### 15.4. Tracing a Change Across Layers

- The use case calls `findById(tenantId, enrollmentId)`.
- The PostgreSQL adapter queries by tenant + domain ID.
- The mapper validates ID/status/version and constructs `Enrollment`.
- The use case calls `enrollment.cancel()`.
- The repository adapter maps the new state and updates by version.
- The transaction commits.
- The presenter returns a neutral result.

No step requires the domain to know SQL statements or the use case to know ORM entities.

## 16. Testing Persistence Mapping

Tests must verify that **meaning is preserved across conversions**, not just that the mapper returns an object.

### 16.1. Round-Trip Test for Value Objects

```ts
const original = Money.of(1200000n, "VND");
const row = moneyToColumns(original);
const restored = moneyFromColumns(row);

assert(restored.equals(original));
```

Cases to test:

- Valid amounts and valid currencies.
- Negative or out-of-range values are rejected.
- Unsupported currencies.
- `BIGINT` returned as a string is parsed accurately.
- Large values without precision loss.
- `Null` in a required column is caught.

### 16.2. Round-Trip Test for Entities

An entity after saving and reloading must preserve:

- Identity.
- Value Objects.
- Relationship IDs.
- Lifecycle status.
- Required timestamps/versions.
- Aggregate invariants.

Round-trip does not mean object references must be identical (`===`). Reloading from the repository can produce a new instance; what must be preserved is **domain equality/identity and observable behavior**.

### 16.3. Mapping Tests for States

| Persistence Value | Expected Domain Outcome |
| --- | --- |
| `ACTIVE` | `ACTIVE` Enrollment |
| `CANCELLED` | `CANCELLED` Enrollment |
| `COMPLETED` | `COMPLETED` Enrollment |
| Unsupported `SUSPENDED` | Clear data/compatibility error |
| `null` in `NOT NULL` column | Persistence data error |

Do not automatically map unknown values to `ACTIVE`, as doing so could restore privileges that were suspended or cancelled.

### 16.4. Repository Contract Tests

A contract test suite can run against both the PostgreSQL adapter and an appropriate fake:

- `findById` does not return entities belonging to another tenant.
- Save preserves identity and relationships properly.
- Duplicate identity violates the unique constraint.
- Foreign keys forbid pointing to a non-existent learner/course.
- Stale version does not overwrite a newer version.
- Transaction rollback leaves no partial state.
- Invalid rows are caught during reconstitution.
- Queries load only required relationships.

Fakes test the use case; integration tests against a real database test SQL, constraints, isolation, and driver mapping. Fakes do not prove database constraints work.

### 16.5. Architecture Tests

Import rules:

```
domain/**               does not import ORM, SQL driver, migration tool
application/**          imports only domain and its own ports/contracts
adapters/persistence/** imports application ports, domain types,
                        ORM/driver, and mapper
bootstrap/**            instantiates concrete adapters and injects them
```

Check `import type`, generated ORM types, barrel exports, and circular dependencies as well. Successful compilation does not automatically prove the Dependency Rule.

## 17. Common Mapping Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using DB row as domain entity | Domain depends on schema and ORM | Mapper/reconstitution in persistence adapter |
| Using mutable natural key as identity | References and audit break when code changes | Stable domain ID + unique business key |
| Omitting currency when storing `Money` | Value unit is misinterpreted | Store both amount and currency |
| Casting `BIGINT` to `number` | Precision loss | Keep `bigint`/string and validate |
| ORM lazy-load outside transaction | Hidden I/O, session errors | Load explicitly and map inside adapter |
| Saving entire object graph | Unintended cascade writes/deletes | Aggregate boundaries, reference by ID |
| Using `as EnrollmentStatus` | Unknown rows enter domain | Runtime enum mapping |
| Calling creation factory when loading rows | Cannot restore historical states | Controlled `reconstitute()` factory |
| Allowing public status setters | Bypasses lifecycle invariants | Domain transition methods |
| Treating soft delete as cancellation | Loses business meaning and audit | Separate technical deletion from business lifecycle |
| Using only row optimistic version for multi-row quota | Fails to protect cross-aggregate invariants | Lock/atomic constraints matching invariant scope |
| Mapper ignores tenant | Cross-tenant relationships or data leaks | Scope tenant in port, queries, and constraints |
| Schema migration breaks running code | Deployment incompatibility | Expand-and-contract, versioned mapping |
| Mapper silently defaults bad fields | Masks corrupt data | Fail explicitly, log safely, and repair |
| Creating mappers/interfaces for every field | Overengineering | Separate only when contracts/complexity warrant it |

## 18. Persistence Mapping Design Process

1. **Identify domain identity:** which entities have an independent lifecycle and what stable ID represents them.
2. **Identify Value Objects:** which values carry invariants/equality and which components must be stored together.
3. **Define aggregate boundaries:** which invariants must be protected within a single transaction.
4. **Define relationships:** reference by ID, foreign key, join table, or owned collection.
5. **Define lifecycle:** states, transitions, timestamps, soft deletes, and required history.
6. **Design schema and constraints:** primary/foreign/unique/check keys, tenant scope, version.
7. **Write mapper/reconstitution:** validate types, formats, enums, nulls, units, and legacy data.
8. **Implement repository/Unit of Work:** scoped queries, commit/rollback, concurrency.
9. **Test round-trip and integration:** valid data, corrupt data, tenants, duplicates, races, and migrations.
10. **Verify Dependency Rule:** domain/application do not import persistence implementations.

Do not start by pulling an ORM model into the domain and trying to untangle it later. Start from **domain meaning and use case contracts**, then choose the appropriate storage layout.

## 19. Practice Exercises

### Exercise 1 — Domain Identity and Database Key

A system uses `student_code` as its primary key. When a learner transfers schools, the code changes and every referencing enrollment must be updated. Propose a new schema with a stable identity, a tenant-scoped unique business key, and a migration plan that does not lose history.

### Exercise 2 — Mapping Money

Design a `Money` Value Object with amount and currency. Choose relational or JSON storage, specify column types, precision, rounding rules, and round-trip tests. Explain why storing only `price = 10000` is missing information.

### Exercise 3 — Aggregate Relationships

A `Course` has tens of thousands of `Enrollment` records. Decide whether to load all Enrollments inside the `Course` aggregate. Define capacity invariants, repository boundaries, and an appropriate transaction strategy.

### Exercise 4 — Lifecycle Mapping

`Enrollment` has statuses `ACTIVE`, `CANCELLED`, `COMPLETED`. Write valid transitions, status/timestamp column schemas, and appropriate constraints. Describe how to handle a row with `status = SUSPENDED` when current code does not yet understand that status.

### Exercise 5 — Reconstitution and Legacy Data

An old row is missing `cancelled_at` even though `status` is `CANCELLED`. Should the mapper default to the current date, return null, or raise an error? List the facts to ask about and a safe backfill/migration plan.

### Exercise 6 — Optimistic Concurrency

Two requests both load `Enrollment` version 4. One request cancels, the other completes. Write a compare-and-swap update and describe the outcome when only one request succeeds. Distinguish single-`Enrollment` conflicts from `Course`-wide quotas.

### Exercise 7 — Tenant-Aware Foreign Keys

An enrollment accidentally references a learner from tenant A and a course from tenant B. Design composite foreign keys or constraints to prevent this error. Also describe authorization checks in Application.

### Exercise 8 — Decoupling ORM from Domain

An `Enrollment` class currently extends `BaseEntity`, uses `@Column` decorators, and uses lazy relations. Separate the domain entity, persistence model, and mapper. Draw the before/after import graph following the Dependency Rule.

### Self-Check Questions

1. **Must domain identity always be the database primary key?** No; a separate stable domain ID can be used.
2. **Must a multi-field Value Object become its own table?** No; embedded columns or JSON can fit if lifecycle and queries allow.
3. **Do foreign keys guarantee authorization?** No; they guarantee data referential integrity, not actor permissions.
4. **Should a repository return an ORM entity?** Not to inner layers; return pure domain entities or read DTOs as needed.
5. **Is reconstitution the same as creating new?** No; it restores previously saved state, including valid lifecycle states.
6. **Does a database `CHECK` replace domain transitions?** No; it is an additional protection layer.
7. **Is soft delete always a domain status?** No; it may be a storage/retention policy.
8. **Does an optimistic lock on one row protect multi-row invariants?** No; a consistency mechanism matching the invariant scope is needed.
9. **Should a mapper silently turn an unknown enum into `ACTIVE`?** No; it must detect data/compatibility issues.
10. **What problems can ORM lazy loading cause?** Hidden I/O and dependency on session/transaction lifetimes.
11. **Must migrations be compatible with concurrently running code?** Yes, during rolling deployments or when rollback is needed.
12. **Should round-trip tests compare object references?** No; verify identity, values, and behavior are preserved.

## 20. Persistence Mapping Review Checklist

- **Stable identity?** Domain ID does not depend on mutable fields unless intentional.
- **Intact Value Objects?** All components, units, currencies, and invariants are stored.
- **Clear relationships?** Foreign keys and aggregate references reflect ownership.
- **Reasonable aggregate boundaries?** Transactions protect the right invariants without loading huge object graphs.
- **Modeled lifecycle?** Transitions live in domain, persistence state maps cleanly, and history is kept where needed.
- **Safe reconstitution?** Rows are validated; unknown enums, nulls, and wrong units do not enter the domain.
- **Tenant scope enforced?** Lookups, foreign keys, and updates never cross tenants.
- **Concurrency handled?** Versions/locks/constraints match the invariant scope.
- **ORM kept in adapter?** No decorators, proxies, DB drivers, or generated ORM types in domain/application.
- **Migration strategy in place?** Expand-and-contract, backfill, version compatibility, and rollback.
- **Sufficient testing levels?** Value/entity round-trip, repository contract, DB integration, concurrency, and architecture imports.
- **No overengineering?** Mappers and abstractions are added only when justified by meaning or independent reasons to change.

**Conclusion:** Persistence mapping must preserve **entity identity, Value Object values, relationship meaning, and lifecycle state** when crossing between domain and database. The domain defines invariants and behavior; application owns repository/output ports; the persistence adapter maps IDs, columns, foreign keys, enums, timestamps, and versions while handling transactions and concurrency. Keeping mapping outside allows changing schemas or ORMs without pulling storage details into business policy, thereby upholding the **Dependency Rule** of Clean Architecture.
