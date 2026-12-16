# Separating Domain Entity, Persistence Model, and Data Schema by Isolation Needs

## 1. Why Shouldn't You Use One Model for Every Layer?

A learning platform may store course enrollment information in PostgreSQL, manipulate data via Prisma, and then return results through an HTTP API. The same **Enrollment** concept appears in many places, yet each place serves a different purpose:

- **Domain Entity** represents the identity, state, and business rules of an enrollment.
- **Persistence Model** represents data in the shape the persistence adapter needs for reading and writing.
- **Database Schema** defines tables, columns, data types, keys, indexes, and physical constraints.

If you directly use an ORM model as a Domain Entity, ORM decorators, data types, and relationships can leak into business policy. If you return raw database records directly from the API, the storage schema accidentally becomes the communication contract. When changing ORMs, normalizing tables, adding columns, or changing how money is represented, multiple layers may have to be modified simultaneously.

**Persistence mapping** is the deliberate conversion process between the business model and the storage model. It helps each layer keep its own language and responsibilities while protecting the **Dependency Rule**: Domain and Application do not have to import database schemas, ORM clients, or frameworks.

In this lesson, we use a **course enrollment** example to separate the three models, build a mapper and Repository Adapter, and then examine data integrity, migrations, performance, and testing.

### Learning Outcomes

After this lesson, readers will be able to:

1. Distinguish between Domain Entity, Persistence Model, and Database Schema.
2. Decide when a dedicated mapper is needed and when a simple read model is sufficient.
3. Convert data types, states, timestamps, and relationships explicitly.
4. Keep the ORM and schema inside the persistence adapter without making the Domain depend on technology.
5. Handle constraints, transactions, optimistic concurrency, and schema changes.
6. Write unit tests for the Domain/mapper and integration tests for adapters, migrations, and real data.

## 2. Three Models Have Three Different Purposes

| Model | Question It Answers | Example | Owner |
| --- | --- | --- | --- |
| **Domain Entity** | What is the business concept, what states are valid, and what behaviors are allowed? | Enrollment has status PENDING/CONFIRMED, only confirms when pending | Domain |
| **Persistence Model** | What data and structure does the adapter need to map reads/writes? | ORM record has tuitionAmount as BigInt, createdAt as Date, version for concurrency | Persistence Adapter |
| **Database Schema** | How is data organized and physically protected? | `enrollments` table, UUID, BIGINT, TIMESTAMPTZ, foreign key, unique index | Database/migration |

The three models may share field names or have similar structures, but **that does not mean they should be a single class**.

### 2.1. Domain Entity Focuses on Policy

The Domain Entity cares about:

- **Business identity:** `enrollmentId`, `learnerId`, `courseId`.
- **State and state transitions:** PENDING can be confirmed; CONFIRMED cannot be confirmed again.
- **Invariants:** non-negative amount; confirmation timestamp is not before creation timestamp.
- **Behavior:** `confirm()`, `cancel()`, or other meaningful domain operations.

The Domain does not need to know whether status is stored as a PostgreSQL enum, an integer code, or a JSON string; nor does it need to know whether a relationship is represented by a foreign key or a join table.

### 2.2. Persistence Model Focuses on Saving and Loading

The Persistence Model may contain technical fields that the Domain does not need:

- **version** to control concurrent updates.
- Foreign keys, partition keys, denormalized columns, or metadata for querying.
- Column names and data types dictated by the ORM or database.
- One-to-many relationships, join projections, and preloaded data.

It may also lack certain Domain concepts: the database may have a single `status` column while the Domain has a complex Value Object/transition policy; the database may store money as an integer while the Domain wants to represent `Money` with a currency.

### 2.3. Database Schema Focuses on Physical Integrity

The schema describes:

- Tables, columns, types, and nullability.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Indexes, partitions, collations, and default values.
- Migration mechanisms and data compatibility across application versions.

The schema must protect data even when there are multiple concurrent requests or another process writing directly. However, database constraints **do not replace** behavior and policy in the Domain; they are the data integrity protection layer at storage.

## 3. Example: One Enrollment, Three Representations

Suppose the business rules require:

1. A learner has at most one enrollment for a course within a tenant.
2. A new enrollment has status **PENDING**.
3. Only PENDING may transition to **CONFIRMED**.
4. Tuition is stored as **integer VND**, non-negative.
5. The confirmation timestamp cannot be before the creation timestamp.

An illustrative representation:

~~~text
Domain Entity — Enrollment
  id, learnerId, courseId, tenantId
  status: PENDING / CONFIRMED
  tuitionVnd
  createdAt, confirmedAt
  behavior confirm()

          |
          | Mapper: converts semantics and data types
          v

Persistence Model — EnrollmentRecord
  id, tenantId, learnerId, courseId
  status: ORM string/enum
  tuitionAmount: BigInt
  createdAt, confirmedAt: Date
  version: technical integer

          |
          | ORM mapping and migration
          v

Database Schema — enrollments
  UUID and BIGINT
  TIMESTAMPTZ
  ENUM / CHECK constraint
  UNIQUE (tenant_id, learner_id, course_id)
  version, foreign keys, indexes
~~~

The diagram above illustrates the **direction of data transformation** between models, not the direction of source code dependencies. The mapper belongs to the persistence adapter: it can import the Domain Entity and ORM types, whereas the Domain does not import the mapper or ORM.

### 3.1. Why Does `version` Not Necessarily Belong to the Domain?

In the example, `version` is metadata for optimistic concurrency: the adapter only updates when the current version matches `expectedVersion`. If business policy does not use `version` as a meaningful concept, there is no need to put it inside the Entity. The persistence adapter can return an envelope:

~~~ts
type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  persistenceVersion: number;
}>;
~~~

Application holds the version to pass to Repository `save`; the Domain still only cares about state and behavior. If a version truly is a business concept (for example, a revision of an approved contract), then it may need to be modeled in the Domain. There is no rule that every `version` field must stay outside or inside; you must consider its **meaning**.

## 4. The Dependency Rule in Persistence Mapping

Convention: **A → B** means source code A depends on B.

~~~mermaid
flowchart TB
  subgraph OUT["Infrastructure / Frameworks"]
    ORM["Prisma Client"]
    DB["PostgreSQL Schema"]
    ADAPTER["Prisma Enrollment Repository"]
    MAPPER["Enrollment Mapper"]
  end
  subgraph APP["Application"]
    PORT["EnrollmentRepository Port"]
    UC["ConfirmEnrollment Use Case"]
  end
  subgraph DOMAIN["Domain"]
    ENTITY["Enrollment Entity"]
    POLICY["Enrollment Policy"]
  end
  UC --> PORT
  UC --> ENTITY
  UC --> POLICY
  ADAPTER --> PORT
  ADAPTER --> ORM
  ADAPTER --> MAPPER
  MAPPER --> ENTITY
  ORM --> DB
~~~

Points to maintain:

- Domain does not import Prisma, TypeORM, Hibernate, SQL drivers, or schema migrations.
- Application defines the repository port according to Use Case needs.
- The persistence adapter imports the port to implement it and imports the Domain to perform conversions.
- The mapper must not invoke Use Cases or make authorization decisions.
- The composition root in the outer layer wires the Repository implementation into the Use Case.

**A common mistake:** placing the interface inside the persistence package and claiming that Application only uses a `type`-only import. Using a type-only import does not remove the source code dependency. If Application has to know about the ORM/adapter package to obtain the interface, the dependency direction still points outward.

## 5. Pure TypeScript Domain Entity

We build the Entity independently of any ORM. Timestamps are represented as ISO-8601 UTC strings in the snapshot so the mapper converts them explicitly; money is an integer in VND and checked for safety.

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
  tuitionVnd: number;
  createdAtIso: string;
  confirmedAtIso: string | null;
}>;

export class EnrollmentDomainError extends Error {
  constructor(
    public readonly code:
      | "INVALID_ENROLLMENT"
      | "INVALID_TRANSITION"
      | "INVALID_CONFIRMATION_TIME",
  ) {
    super(code);
    this.name = "EnrollmentDomainError";
  }
}

function isCanonicalUtc(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const date = new Date(value);
  return !Number.isNaN(date.getTime()) &&
    date.toISOString() === value;
}

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static create(input: {
    id: string;
    tenantId: string;
    learnerId: string;
    courseId: string;
    tuitionVnd: number;
    now: Date;
  }): Enrollment {
    if (
      !(input.now instanceof Date) ||
      Number.isNaN(input.now.getTime())
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return Enrollment.restore({
      id: input.id,
      tenantId: input.tenantId,
      learnerId: input.learnerId,
      courseId: input.courseId,
      status: "PENDING",
      tuitionVnd: input.tuitionVnd,
      createdAtIso: input.now.toISOString(),
      confirmedAtIso: null,
    });
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    if (
      typeof snapshot.id !== "string" || !snapshot.id.trim() ||
      typeof snapshot.tenantId !== "string" || !snapshot.tenantId.trim() ||
      typeof snapshot.learnerId !== "string" || !snapshot.learnerId.trim() ||
      typeof snapshot.courseId !== "string" || !snapshot.courseId.trim() ||
      !Number.isSafeInteger(snapshot.tuitionVnd) ||
      snapshot.tuitionVnd < 0 ||
      !isCanonicalUtc(snapshot.createdAtIso)
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    if (snapshot.status === "PENDING") {
      if (snapshot.confirmedAtIso !== null) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else if (snapshot.status === "CONFIRMED") {
      if (
        !isCanonicalUtc(snapshot.confirmedAtIso) ||
        Date.parse(snapshot.confirmedAtIso) <
          Date.parse(snapshot.createdAtIso)
      ) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({ ...snapshot });
  }

  confirm(now: Date): Enrollment {
    if (this.data.status !== "PENDING") {
      throw new EnrollmentDomainError("INVALID_TRANSITION");
    }
    if (
      !(now instanceof Date) ||
      Number.isNaN(now.getTime()) ||
      now.getTime() < Date.parse(this.data.createdAtIso)
    ) {
      throw new EnrollmentDomainError("INVALID_CONFIRMATION_TIME");
    }

    return Enrollment.restore({
      ...this.data,
      status: "CONFIRMED",
      confirmedAtIso: now.toISOString(),
    });
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

The Entity can be newly created with `create()` or reconstituted with `restore()`. Both paths check invariants. The persistence adapter must not bypass validation by assigning private fields directly or creating a fake object just to match the ORM.

**Why not use ORM decorators in this class?** The Entity can be instantiated in unit tests, CLI tools, or processes without an ORM. Importing annotations, base models, or lifecycle hooks couples policy to the storage mechanism.

## 6. Persistence Model and Mapper

### 6.1. Defining the Shape the Adapter Needs

The persistence model reflects how the adapter works with the ORM. For example:

~~~ts
// src/adapters/db/enrollment-record.ts
export type EnrollmentRecord = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: string;
  tuitionAmount: bigint;
  createdAt: Date;
  confirmedAt: Date | null;
  version: number;
}>;

export type EnrollmentWriteRecord = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: string;
  tuitionAmount: bigint;
  createdAt: Date;
  confirmedAt: Date | null;
}>;
~~~

The Persistence Model uses `bigint` for money to match a `BIGINT` column, `Date` for timestamps returned by Prisma, and `version` for concurrency. These are the **adapter's data types**, not types the Domain is forced to use.

### 6.2. Mapper Converting from Persistence Model to Domain Entity

~~~ts
// src/adapters/db/enrollment-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type { EnrollmentStatus } from "../../domain/enrollment";
import type {
  EnrollmentRecord,
  EnrollmentWriteRecord,
} from "./enrollment-record";

export class PersistenceMappingError extends Error {
  constructor(public readonly field: string) {
    super("INVALID_PERSISTED_ENROLLMENT:" + field);
    this.name = "PersistenceMappingError";
  }
}

function toSafeVnd(value: bigint): number {
  if (
    value < 0n ||
    value > BigInt(Number.MAX_SAFE_INTEGER)
  ) {
    throw new PersistenceMappingError("tuitionAmount");
  }
  return Number(value);
}

function toDomainStatus(value: string): EnrollmentStatus {
  if (value === "PENDING" || value === "CONFIRMED") return value;
  throw new PersistenceMappingError("status");
}

function toCanonicalIso(value: Date, field: string): string {
  if (!(value instanceof Date) || Number.isNaN(value.getTime())) {
    throw new PersistenceMappingError(field);
  }
  return value.toISOString();
}

export class EnrollmentMapper {
  static toDomain(row: EnrollmentRecord): Enrollment {
    try {
      return Enrollment.restore({
        id: row.id,
        tenantId: row.tenantId,
        learnerId: row.learnerId,
        courseId: row.courseId,
        status: toDomainStatus(row.status),
        tuitionVnd: toSafeVnd(row.tuitionAmount),
        createdAtIso: toCanonicalIso(row.createdAt, "createdAt"),
        confirmedAtIso: row.confirmedAt === null
          ? null
          : toCanonicalIso(row.confirmedAt, "confirmedAt"),
      });
    } catch (error) {
      if (error instanceof PersistenceMappingError) throw error;
      throw new PersistenceMappingError("domainInvariant");
    }
  }

  static toPersistence(
    entity: Enrollment,
  ): EnrollmentWriteRecord {
    const data = entity.snapshot();
    return {
      id: data.id,
      tenantId: data.tenantId,
      learnerId: data.learnerId,
      courseId: data.courseId,
      status: data.status,
      tuitionAmount: BigInt(data.tuitionVnd),
      createdAt: new Date(data.createdAtIso),
      confirmedAt: data.confirmedAtIso === null
        ? null
        : new Date(data.confirmedAtIso),
    };
  }
}
~~~

The mapper performs meaningful conversions:

- **BIGINT → number:** converts only when within `Number.MAX_SAFE_INTEGER`; does not silently round money.
- **ORM enum/string → Domain union:** accepts only statuses understood by the Domain.
- **Date → ISO UTC:** normalizes timezone and representation.
- **null → null:** preserves the meaning of having no confirmation timestamp.
- **Domain → Persistence:** converts money back to `BigInt` and ISO timestamps back to `Date`.

Do not cast `status as EnrollmentStatus` and assume the data is valid. A new status written by a migration or an older process must be handled according to a clear compatibility policy.

### 6.3. Two-Way Mapping Is Not Necessarily Perfectly Symmetric

Mapping Domain → Persistence is often not the exact inverse of Persistence → Domain:

- Persistence may contain `version`, audit metadata, or technical columns not present in the Domain.
- The database may store data normalized across multiple tables, while the Domain needs a single aggregate.
- The Domain may have a Value Object stored as multiple columns or a single JSON column.
- Some fields used only for read projections do not need to be reconstituted into an Entity.

Therefore, the mapper should explicitly specify **which fields are allowed to be converted**. Do not use a deep clone or serialize the entire object and hope every layer understands the same structure.

## 7. Database Schema: Integrity Constraints at Storage

### 7.1. Illustrative Relational Schema

PostgreSQL example:

~~~sql
CREATE TYPE enrollment_status AS ENUM (
  'PENDING',
  'CONFIRMED'
);

CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  learner_id UUID NOT NULL REFERENCES learners(id),
  course_id UUID NOT NULL REFERENCES course_offerings(id),
  status enrollment_status NOT NULL DEFAULT 'PENDING',
  tuition_amount BIGINT NOT NULL CHECK (tuition_amount >= 0),
  created_at TIMESTAMPTZ NOT NULL,
  confirmed_at TIMESTAMPTZ NULL,
  version INTEGER NOT NULL DEFAULT 0,

  CONSTRAINT uq_enrollment_tenant_learner_course
    UNIQUE (tenant_id, learner_id, course_id),

  CONSTRAINT ck_enrollment_confirmation
    CHECK (
      (status = 'PENDING' AND confirmed_at IS NULL)
      OR
      (status = 'CONFIRMED' AND confirmed_at IS NOT NULL
        AND confirmed_at >= created_at)
    )
);

CREATE INDEX ix_enrollments_tenant_learner
  ON enrollments (tenant_id, learner_id);
~~~

Supporting constraints:

- **PRIMARY KEY:** identifies a record.
- **UNIQUE:** prevents two enrollments for the same tenant/learner/course even when two requests run concurrently.
- **CHECK:** protects non-negative amounts and the status/timestamp relationship.
- **INDEX:** supports queries by tenant and learner; should be confirmed with an actual query plan.

Database constraints protect data when multiple application instances, background jobs, or migration scripts write concurrently. They **do not replace** the `confirm()` method in the Domain: if there is only a CHECK constraint without Domain behavior, anywhere in the application can still attempt an invalid status update and only discover it upon write.

### 7.2. ORM Schema Is Not Domain Schema

Example Prisma schema mapping camelCase properties to snake_case columns:

~~~prisma
enum EnrollmentStatus {
  PENDING
  CONFIRMED

  @@map("enrollment_status")
}

model Enrollment {
  id             String           @id @db.Uuid
  tenantId       String           @map("tenant_id") @db.Uuid
  learnerId      String           @map("learner_id") @db.Uuid
  courseId       String           @map("course_id") @db.Uuid
  status         EnrollmentStatus @default(PENDING)
  tuitionAmount  BigInt           @map("tuition_amount")
  createdAt      DateTime         @map("created_at") @db.Timestamptz(6)
  confirmedAt    DateTime?        @map("confirmed_at") @db.Timestamptz(6)
  version        Int              @default(0)

  @@unique(
    [tenantId, learnerId, courseId],
    map: "uq_enrollment_tenant_learner_course"
  )
  @@index([tenantId, learnerId], map: "ix_enrollments_tenant_learner")
  @@map("enrollments")
}
~~~

This is the **ORM schema definition** for Prisma to generate its client and migrations; the actual database is managed via migrations and applied schema state. Giving a Prisma model the same name `Enrollment` as the Domain Entity does not make the two classes one. The Prisma model belongs to the adapter, with `BigInt`/`Date` types and `version`; the Domain Entity belongs inside.

When replacing the ORM, the Prisma schema and mapper may disappear, but the Domain Entity and business policy do not necessarily have to change.

## 8. Repository Adapter Using the Mapper

### 8.1. Port Owned by Application

~~~ts
// src/application/enrollment-repository.ts
import type { Enrollment } from "../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  persistenceVersion: number;
}>;

export interface EnrollmentRepository {
  findForTenant(
    id: string,
    tenantId: string,
  ): Promise<LoadedEnrollment | null>;

  save(
    enrollment: Enrollment,
    expectedVersion: number,
  ): Promise<void>;
}
~~~

The port speaks in terms of Application needs: find an enrollment within a tenant and save the modified version with `expectedVersion`. It does not expose Prisma `TransactionClient`, `updateMany`, or column names.

### 8.2. Prisma Adapter Converting at the Boundary

~~~ts
// src/adapters/db/prisma-enrollment-repository.ts
import type { PrismaClient } from "@prisma/client";
import type { EnrollmentRepository } from
  "../../application/enrollment-repository";
import { EnrollmentMapper } from "./enrollment-mapper";

export class PersistenceConflict extends Error {
  constructor() {
    super("PERSISTENCE_CONFLICT");
  }
}

export class PrismaEnrollmentRepository
  implements EnrollmentRepository {
  constructor(private readonly db: PrismaClient) {}

  async findForTenant(id: string, tenantId: string) {
    const row = await this.db.enrollment.findFirst({
      where: { id, tenantId },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        status: true,
        tuitionAmount: true,
        createdAt: true,
        confirmedAt: true,
        version: true,
      },
    });
    if (!row) return null;

    return {
      entity: EnrollmentMapper.toDomain(row),
      persistenceVersion: row.version,
    };
  }

  async save(
    enrollment: Enrollment,
    expectedVersion: number,
  ): Promise<void> {
    const data = EnrollmentMapper.toPersistence(enrollment);
    const result = await this.db.enrollment.updateMany({
      where: {
        id: data.id,
        tenantId: data.tenantId,
        version: expectedVersion,
      },
      data: {
        status: data.status,
        tuitionAmount: data.tuitionAmount,
        confirmedAt: data.confirmedAt,
        version: { increment: 1 },
      },
    });
    if (result.count !== 1) throw new PersistenceConflict();
  }
}
~~~

This is a simplified example, assuming the Prisma model and database schema match the described fields. The adapter uses an explicit `select` to avoid loading unnecessary columns. `version` stays in the persistence envelope and is not placed in the Domain Entity.

`updateMany` with the condition **id + tenantId + version** performs a conditional update. If two processes both read version 4, only one succeeds in updating and incrementing the version; the other receives count 0 and must handle the conflict. In a real system, you need to distinguish whether count 0 means the record is missing/wrong tenant or a version conflict according to the security policy and repository contract.

### 8.3. Use Case Using Entity and Repository Port

~~~ts
// src/application/confirm-enrollment.ts
import type { EnrollmentRepository } from "./enrollment-repository";

export class ConfirmEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(input: {
    enrollmentId: string;
    tenantId: string;
    now: Date;
  }): Promise<void> {
    const loaded = await this.enrollments.findForTenant(
      input.enrollmentId,
      input.tenantId,
    );
    if (!loaded) throw new Error("ENROLLMENT_NOT_FOUND");

    const confirmed = loaded.entity.confirm(input.now);
    await this.enrollments.save(
      confirmed,
      loaded.persistenceVersion,
    );
  }
}
~~~

The Use Case knows only the repository port. It does not call Prisma or modify the `status` column directly. The Domain decides whether confirmation is allowed; the adapter executes persistence with concurrency control.

If `save()` fails because the version changed, Application can return a conflict error or reload and re-evaluate according to policy. **Do not blindly retry** with the old Entity: a new state might mean the `confirm` action is no longer valid.

## 9. Not Every Query Needs to Reconstitute a Domain Entity

Another mistake is assuming every piece of data read from the database must be mapped into a full Domain aggregate.

If a reporting screen needs:

- Total learners per course.
- Total revenue collected per month.
- Enrollment count by status.

then a **read model/projection** may be more appropriate than loading each Enrollment Entity and recalculating. The read adapter can use SQL aggregates, views, or dedicated projections:

~~~ts
// src/application/enrollment-report-query.ts
export type EnrollmentSummary = Readonly<{
  courseId: string;
  pendingCount: number;
  confirmedCount: number;
  collectedVnd: number;
}>;

export interface EnrollmentReportReader {
  summarizeByCourse(input: {
    tenantId: string;
    fromIso: string;
    toIso: string;
  }): Promise<readonly EnrollmentSummary[]>;
}
~~~

The read adapter can use SQL aggregates, views, or dedicated projections. There is no need to map the result to Domain Entities because the report does not invoke state transition behaviors on individual enrollments.

**Clear distinction:** A Domain Entity is used to protect business rules and invariants; a **Read Model** is used to read/present data for query goals. Both can be inner models, but they do not share the same role.

### 9.1. When Is a Mapper Needed?

| Situation | Appropriate Approach |
| --- | --- |
| ORM row has many technical or sensitive columns | Explicit mapper/projection |
| Domain uses Value Objects, ORM uses scalars | Two-way conversion mapper |
| Database is normalized into multiple tables, Domain is an aggregate | Mapper/repository assembling the data |
| Report only needs SQL aggregates | Dedicated Read Model/DTO, do not force into an Entity |
| Small CRUD, matching structure, no complex policy | A simple shape in the adapter can work if it does not leak ORM into Domain |
| Frequently changing schema, multiple storage sources | Clear mapping boundary to isolate churn |

Do not create complex mappers just to copy `name` to `name` if there is no boundary or conversion to protect. The goal is **change isolation**, not maximizing class count.

## 10. Fields That Require Careful Mapping

### 10.1. Money and Integers

In the example, the Domain uses `number` but only accepts safe integers; persistence uses `BigInt` to match PostgreSQL `BIGINT`.

Things that must be defined:

- Is money integer VND, minor units of another currency, or decimal?
- Are negative numbers allowed (refunds, debit balances)?
- Can the maximum value exceed `Number.MAX_SAFE_INTEGER`?
- Do rounding rules live in the Domain or Application?
- Does the database driver return `BIGINT` as `string` or `BigInt`?

Do not cast `Number(bigint)` without range checking. If the Domain needs very large amounts or multiple currencies, use a **Money Value Object** with explicit units and precision rules; the mapper converts between `Money` and the amount/currency column pair.

Another note: JavaScript does not support direct JSON serialization of `BigInt` values. Returning persistence records directly over HTTP can cause `JSON.stringify` to fail or force serialization rules into the wrong layer. Convert to a Response DTO with a clearly published money type and format, such as a safe integer or a decimal string with currency.

### 10.2. Time and Time Zones

`TIMESTAMPTZ` in PostgreSQL represents an absolute point in time; it does not retain the original time zone name selected by the user. Prisma may return a `Date`, and JavaScript `Date` represents an instant in UTC epoch. The mapper uses `toISOString()` to create a canonical snapshot.

Distinguish between:

- **Instant:** the point in time when an event occurred, such as `createdAt`, `confirmedAt`.
- **Local date/time:** a class schedule at 09:00 at a location.
- **Time zone:** e.g., `Asia/Ho_Chi_Minh`, with region-specific DST rules.

Do not convert a local time to UTC and discard the original time zone when the business needs to reconstruct the schedule. The Domain may need a schedule Value Object containing local date/time + zone; persistence can store a UTC instant alongside the zone identifier.

**Time precision must also be agreed upon:** PostgreSQL `TIMESTAMPTZ(6)` can store microseconds, whereas JavaScript `Date` only represents milliseconds. A mapper using `Date`/`toISOString()` can lose the microsecond fraction. If that precision is business-significant, choose a representation that preserves it (such as epoch microseconds as `BigInt` or a canonical timestamp string) and write round-trip tests; if not needed, limit precision in the schema to match the contract rather than assuming no data is lost.

### 10.3. Enums and States

Domain union types, ORM enums, and database enums may share the same current values while having different change lifecycles. When the database adds a `REFUNDED` status, an older application version might not understand it. The mapper must choose a strategy:

- **Reject/raise mapping error** if the status is unsupported and data integrity must be protected.
- **Temporary compatibility** using a broader representation if there is a specific rollout plan.
- **Expand-contract migration**: deploy code that understands the new value before allowing the database or writers to write that value.

Do not map an unknown status to `PENDING` just to keep the UI running; doing so could turn a paid or cancelled state into a pending enrollment.

### 10.4. Null, Missing, and Default

| Data State | Possible Meaning |
| --- | --- |
| Column `NULL` | Not yet confirmed, or optional value does not exist |
| Column absent from projection | Query did not load that field; does not mean the value is `NULL` |
| Column with `DEFAULT` | Database supplies value automatically when `INSERT` omits the field |
| `PATCH` field absent | Do not change existing value |
| `PATCH` field = `null` | May request clearing the value if the contract permits |

The mapper should not automatically replace `NULL` with an empty string, `0`, or the current timestamp if those values have different business meanings. Defaults should be clearly defined at Entity creation, Application, or database according to intent.

### 10.5. IDs and Data Types

The database may use UUIDs, sequence integers, or composite keys; the Domain may use an `EnrollmentId` Value Object. The mapper converts at the boundary and validates format. The Domain does not need to know whether a UUID is stored as `UUID`, `CHAR(36)`, or binary.

If using a composite key, consider whether it is truly the business identity or just a database structure. Do not push a technical surrogate key into every Domain rule if the business does not need it.

## 11. Relationships, Aggregates, and Data Normalization

Domain Aggregates and ORM relationships do not necessarily share the same structure:

- The ORM may represent `Enrollment` belonging to `CourseOffering` via a foreign key.
- The Domain Entity may only hold `courseId` instead of containing the entire `Course` object.
- The repository may load additional objects needed to assemble the aggregate.
- The database may separate audit, payment, and enrollment tables; the Domain may simply coordinate them across Use Cases.

Do not load an entire ORM graph just because the model has `include` relations. Doing so can cause N+1 queries, heavy queries, or accidentally pull sensitive data where it is not needed.

### 11.1. A Mapper Can Assemble Multiple Tables

A Domain Aggregate can be built from multiple persistence records:

~~~text
enrollments
  ├─ enrollment_id
  ├─ learner_id
  └─ course_id

enrollment_payments
  ├─ enrollment_id
  ├─ amount
  └─ payment_status

enrollment_audit
  ├─ enrollment_id
  └─ event history
~~~

If a Use Case needs enrollment status together with payment state, the repository can return an appropriately designed application model or aggregate. Do not default to merging all audit history into the main Entity; audit data has its own lifecycle and queries.

### 11.2. Write Model and Read Model

A system may use:

- **Write model:** Domain Entity/aggregate to check invariants and change state.
- **Read model:** projections serving screens, reports, or searches.

This is a form of read/write separation; it does not require implementing full CQRS. Simply ensure the read model does not become a source for mutating business data or bypassing write rules.

## 12. Schema Evolution: Changing the Database Without Forcing the Domain to Change

Suppose tuition is initially stored in column `tuition_amount BIGINT`; later, the system needs to store currency as well or split it into `amount` and `currency`.

If the Domain Entity uses a `Money` type with clear semantics, you can change the persistence mapping and migrations without changing business policy. Conversely, if the Domain holds `Prisma.Decimal`, every ORM change can spread widely.

### 12.1. Expand-Contract Migration

A safe process for major changes typically consists of:

1. **Expand:** add new columns/tables in a way that old code keeps working.
2. **Backfill:** convert old data to the new form, with verification and rerun capability.
3. **Controlled dual-read or dual-write:** if needed, maintain compatibility during rollout.
4. **Switch:** deploy the new adapter reading/writing the new structure.
5. **Verify:** compare counts, total amounts, statuses, and data invariants.
6. **Contract:** only after all old writers/readers have been replaced, drop the old columns/tables.

Do not drop old columns immediately when new code is deployed; old instances, background jobs, or batch tasks may still be running.

### 12.2. Renaming States or Splitting Columns

If `status` is renamed to `state_code`, the mapper can isolate the name change. If `status` is split into `paymentStatus` and `enrollmentStatus`, re-analyze the business model: these may be two distinct concepts rather than merely a database change.

**A mapper is not a tool to hide every semantic change.** When business policy changes, the Domain and Use Cases must change accordingly. The mapper only isolates storage representation when the meaning of the data has not changed.

### 12.3. Backward/Forward Compatibility

During a rolling deployment:

- New code may have to read both old and new data for a period of time.
- Old code must not write a new enum value if it does not understand it.
- Migrations must be safe to rerun or have checkpoints.
- The mapper must distinguish valid legacy data by version from corrupt data.
- Test migrations on a representative copy of data, not just an empty database.

## 13. Transactions, Concurrency, and Data Integrity

Separating the Domain Entity from the Persistence Model does not automatically solve race conditions. The database and adapter still must protect invariants that must hold when multiple requests run concurrently.

### 13.1. Optimistic Concurrency

Suppose two requests both load Enrollment at version 4:

~~~text
Request A reads version = 4
Request B reads version = 4

A: UPDATE ... WHERE id = X AND version = 4
   -> 1 row, version = 5

B: UPDATE ... WHERE id = X AND version = 4
   -> 0 rows, conflict
~~~

`version` is persistence metadata; the adapter performs the conditional update. Application receives the conflict and decides whether to return a conflict error or reload and re-evaluate according to policy. Do not overwrite the new version just to make the stale request succeed.

### 13.2. Constraints Protect Cross-Process Invariants

An invariant such as **each learner has only one enrollment per course** must be protected by an actual unique constraint. Checking first with `findFirst()` and then calling `create()` is insufficient when two application instances run concurrently.

Similarly, capacity limits require atomic operations, transactions, or appropriate locking. The Domain can enforce "do not exceed capacity," but the adapter/database must provide consistent data and operations to uphold that decision.

### 13.3. Transactions Should Not Leak ORM APIs

If a Use Case needs multiple operations to commit together, define a **Unit of Work** or a business-meaningful port in Application. The adapter implements the transaction with Prisma/SQL.

Do not pass `Prisma.TransactionClient` into the Domain Entity or let the Use Case write queries inside a transaction callback. When multiple external systems participate, a database transaction does not span HTTP APIs or message brokers; dedicated outbox/saga and recovery mechanisms are needed.

## 14. Testing Each Model and Mapper

### 14.1. Domain Entity Unit Tests

~~~ts
import { describe, it, expect } from "vitest";
import { Enrollment } from "../src/domain/enrollment";

describe("Enrollment", () => {
  it("creates PENDING and confirms with a new Entity", () => {
    const pending = Enrollment.create({
      id: "enr-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      courseId: "course-1",
      tuitionVnd: 350_000,
      now: new Date("2026-01-15T08:00:00.000Z"),
    });
    const confirmed = pending.confirm(
      new Date("2026-01-15T09:00:00.000Z"),
    );

    expect(pending.snapshot().status).toBe("PENDING");
    expect(confirmed.snapshot().status).toBe("CONFIRMED");
    expect(confirmed.snapshot().confirmedAtIso)
      .toBe("2026-01-15T09:00:00.000Z");
  });

  it("does not confirm a second time", () => {
    const confirmed = Enrollment.create({
      id: "enr-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      courseId: "course-1",
      tuitionVnd: 350_000,
      now: new Date("2026-01-15T08:00:00.000Z"),
    }).confirm(new Date("2026-01-15T09:00:00.000Z"));

    expect(() => confirmed.confirm(
      new Date("2026-01-15T10:00:00.000Z"),
    )).toThrow("INVALID_TRANSITION");
  });
});
~~~

Domain tests do not require a database, Prisma, or a mapper. They verify the Entity's invariants and behaviors.

### 14.2. Bidirectional Mapper Unit Tests

~~~ts
import { it, expect } from "vitest";
import { EnrollmentMapper } from
  "../src/adapters/db/enrollment-mapper";

it("maps persistence record to Domain and back", () => {
  const record = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "CONFIRMED",
    tuitionAmount: 350_000n,
    createdAt: new Date("2026-01-15T08:00:00.000Z"),
    confirmedAt: new Date("2026-01-15T09:00:00.000Z"),
    version: 3,
  };

  const entity = EnrollmentMapper.toDomain(record);
  const saved = EnrollmentMapper.toPersistence(entity);

  expect(entity.snapshot().status).toBe("CONFIRMED");
  expect(saved.tuitionAmount).toBe(350_000n);
  expect(saved.confirmedAt?.toISOString())
    .toBe("2026-01-15T09:00:00.000Z");
  expect(saved).not.toHaveProperty("version");
});
~~~

### 14.3. Testing Invalid Data and Unsupported States

~~~ts
import { it, expect } from "vitest";
import { EnrollmentMapper, PersistenceMappingError } from
  "../src/adapters/db/enrollment-mapper";

it("rejects unsupported persistence status", () => {
  const row = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "REFUNDED",
    tuitionAmount: 350_000n,
    createdAt: new Date("2026-01-15T08:00:00.000Z"),
    confirmedAt: null,
    version: 1,
  };
  expect(() => EnrollmentMapper.toDomain(row))
    .toThrow(PersistenceMappingError);
});

it("does not convert BigInt outside safe integer range", () => {
  const row = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "PENDING",
    tuitionAmount: BigInt(Number.MAX_SAFE_INTEGER) + 1n,
    createdAt: new Date("2026-01-15T08:00:00.000Z"),
    confirmedAt: null,
    version: 1,
  };
  expect(() => EnrollmentMapper.toDomain(row))
    .toThrow(PersistenceMappingError);
});
~~~

### 14.4. Integration Tests for Repository and Migrations

Mapper unit tests do not prove that Prisma mappings or database constraints are correct. You need tests against a test database to verify:

- Tenant-scoped reads only return records belonging to that tenant.
- Inserting two Enrollments with the same triple creates only one record.
- Check constraints reject negative `tuitionAmount` and invalid status/timestamp combinations.
- Optimistic updates with a stale version do not overwrite the newer version.
- Migrations create the right enums, foreign keys, indexes, and unique constraints.
- The mapper handles historical data according to the chosen compatibility strategy.
- Transactions roll back properly when an operation within the aggregate fails.

Migration tests should run against a **database with representative data**, not only verifying that migrations run on an empty schema.

## 15. Mapper Performance and Limits

Explicit mapping has CPU and allocation overhead, though that cost is usually small compared to database I/O. Even so, a poorly designed mapper can cause:

- Loading entire graphs with many unnecessary relationships.
- N+1 queries when mapping each aggregate in a loop.
- Instantiating thousands of Domain Entities for a report that only needs a SQL aggregate.
- Unnecessary repeated JSON/`BigInt`/`Date` conversions.
- Holding both a large ORM graph and a large Domain graph in memory simultaneously.

Ways to improve:

1. **Minimal projection:** only `SELECT` columns that are needed.
2. **Batch queries:** group queries in batches rather than calling the repository inside a loop.
3. **Dedicated Read Models:** use query projections for reports.
4. **Map by aggregate boundary:** load just enough data to protect invariants, not every relationship.
5. **Measure performance:** use query plans, tracing, and benchmarks with realistic data before optimizing.

Do not eliminate the mapper just because you guess it is slow. Measure first. When optimization is needed, preserve the boundary: you can use an efficient projection adapter without forcing the Domain to import the ORM.

## 16. Common Anti-Patterns

| Practice | Problem | Fix |
| --- | --- | --- |
| Domain Entity extends Prisma Model | Domain depends on ORM/lifecycle | Pure Entity, mapper in adapter |
| Returning Prisma row as API output | Database schema becomes API contract, risks leaking columns | Allowlisted Response DTO |
| Casting `status as EnrollmentStatus` | Unknown statuses slip into Domain | Explicit enum check in mapper |
| Unchecked `Number(bigint)` | Loss of monetary precision | Check safe range or use a Money type |
| Converting `NULL` directly to `0` | Loses the meaning of "no data yet" | Define explicit null/default mapping rules |
| Domain contains `Prisma.TransactionClient` | Policy depends on adapter | Unit of Work / transaction port |
| Mapper silently fixes bad data to build an Entity | Hides data corruption | Mapping error, migration, or controlled repair |
| Always mapping every query to an Entity | Heavy and wrong for read goals | Read Model/Projection |
| Database relies solely on app validation | Concurrent writes can violate invariants | Constraints/indexes/transactions in DB |
| Changing schema and dropping old columns immediately | Breaks old instances/background jobs | Expand-contract rollout |

## 17. Persistence Mapping Review Checklist

- [ ] Domain Entity does not import ORM, database driver, schema migration, or framework.
- [ ] Persistence Model is kept inside the adapter and not passed raw to the API.
- [ ] Database Schema is managed through versioned, tested migrations.
- [ ] Mapper converts fields, types, enums, timestamps, money, and nulls explicitly.
- [ ] Invalid persisted data or unsupported statuses are handled explicitly rather than silently changing meaning.
- [ ] Domain invariants are still checked in both `create` and `restore`.
- [ ] Projections load only necessary fields and enforce tenant/object scoping.
- [ ] Unique/check/foreign-key constraints protect required data integrity.
- [ ] Versioning/transactions/concurrency are designed by contract without leaking ORM APIs into the Domain.
- [ ] Read Models are used when the goal is reporting/querying rather than forcing aggregates.
- [ ] Migrations include compatibility, backfill, and appropriate rollback/forward-fix strategies.
- [ ] Unit tests exist for Domain and mapper, plus repository integration tests and migration tests.
- [ ] Performance is measured; no unnecessary graphs are loaded or Entities mapped unnecessarily.

## 18. Practice Exercise

An existing system uses `PrismaEnrollment` directly in the Domain and returns that object over HTTP. The model has these fields:

~~~text
id, tenantId, learnerId, courseId, status,
tuitionAmount (BigInt), createdAt (DateTime),
confirmedAt (DateTime?), version, internalNotes
~~~

The team wants to migrate from Prisma to another SQL adapter, change how money is stored, and add a `REFUNDED` status.

**Requirements:**

1. Design the `Enrollment` Domain Entity with invariants and a `confirm` behavior; explain which fields are business data and which exist only for persistence.
2. Design a Persistence Model suited for `BigInt`/`Date`/`version` and a Database Schema with unique/check constraints.
3. Write a bidirectional mapper; verify precision-safe money, UTC timestamps, and unsupported statuses.
4. Write a Repository port in Application, an adapter implementing the port, and optimistic concurrency.
5. Show why `PrismaEnrollment` must not be returned directly over HTTP and design an allowlisted Response DTO.
6. Propose an expand-contract migration for the `REFUNDED` status, including compatibility code and backfill if needed.
7. Write unit tests for Domain/mapper and integration tests for uniqueness, transactions, version conflicts, and migrations.
8. Identify which files need to change when switching from Prisma to a SQL driver; explain why the Domain does not necessarily have to change.
9. Analyze a report of total tuition collected by course: should all `Enrollment` Entities be loaded and summed, or should a read model/query projection be used?

**Self-assessment hints:** The Domain knows nothing about `BigInt`, column names, or Prisma enums; the mapper converts explicitly; the adapter enforces constraints and concurrency; the API returns only permitted DTOs. When changing money storage, preserve meaning and precision; when adding `REFUNDED`, update the Domain if it is a new business state while ensuring migrations and mappers support a safe rollout.

## 19. Summary

**Separating Domain Entity, Persistence Model, and Database Schema** lets each layer be designed for its own purpose: the Domain protects policy, the Persistence Adapter converts data for saving/loading, and the Database Schema ensures physical integrity and query performance. The mapper is a conversion boundary, not a place to put business rules or silently fix corrupt data.

With the **Dependency Rule**, Domain and Application do not depend on ORMs or schemas; adapters depend on inner ports and handle mapping. When the schema changes, migrations and mappers can evolve without disrupting policy. When business rules change, Entities and Use Cases are updated and tested accordingly. Combining unit tests, contract/integration tests, migration tests, and concurrency checks keeps the system adaptable while protecting data.
