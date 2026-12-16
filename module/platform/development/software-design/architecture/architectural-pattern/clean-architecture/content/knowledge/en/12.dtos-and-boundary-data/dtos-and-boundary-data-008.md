# Evolving Data Contracts and Evaluating the Cost of Model Copying

## 1. Why can a small JSON change ripple through the whole system?

In Clean Architecture, **business policy** inside entities and use cases must remain independent of UI, databases, and frameworks per the **Dependency Rule**. Yet data constantly crosses boundaries: JSON from clients, input commands into use cases, domain entities, ORM/SQL records, application outputs, and API-specific responses.

An initially tempting shortcut is sharing **one `Course` class** everywhere: ORM returns `Course`, controller serializes `Course`, UI renders `Course`. When the DB schema changes, an internal field is added, or JSON names change, all three places can break. Worse, fields never meant for clients—such as `internalNote` or `costPrice`—risk leaking if the whole object is serialized.

Conversely, separating `DatabaseCourseRow`, `Course`, `CourseOfferOutput`, `CourseOfferV1Response`, and `CourseOfferV2Response` produces several similar-looking structures. They demand **mappers, tests, documentation, and updates as contracts evolve**. Therefore the real design question is not “more DTOs equals cleaner,” but:

> At which boundaries does copying/translating models deliver **real change-isolation value**, and at which boundaries does it merely duplicate identical meaning without reducing risk?

This lesson examines **data contract evolution** alongside the **maintenance and runtime costs of creating multiple models**, within Clean Architecture's context of designing entities, use cases, boundaries, adapters, and composition roots.

### Learning objectives

After this lesson, you will be able to:

- Distinguish **entities/value objects**, **input/output DTOs**, **persistence models**, **transport contracts**, and **event schemas**.
- Decide who owns the schema at each boundary, and tell compatible changes apart from breaking contract changes.
- Apply **expand → migrate → contract** to evolve API v1 to v2 without forcing simultaneous client upgrades.
- Design mappers that preserve semantics across money, dates/times, nulls, enums, and sensitive fields.
- Evaluate qualitatively, quantitatively, and via tests the cost of **model copying** versus coupling risk.
- Write unit tests for use cases, mappers, adapters, and contracts to catch data-evolution bugs early.

## 2. DTOs and model types: identical fields do not imply identical responsibilities

A **Data Transfer Object (DTO)** is a structure that transports data across a boundary. DTOs typically contain no business behavior; their meaning depends on **which boundary** they cross and **who owns the contract**. A plain `record`/interface does not automatically become a “Clean Architecture DTO” just by appending `Dto` to its name.

| Data type | Appropriate owner | Reason to change | Should never contain |
| --- | --- | --- | --- |
| **Domain entity/value object** | Domain/core | Business invariants, behaviors, concepts, and rules | HTTP statuses, JSON fields, ORM annotations when core must stay infra-free |
| **Input command/request model** | Application/use case | Business operation requires different facts | `Express.Request`, `HttpServletRequest`, transport SDK types |
| **Use-case output DTO/response model** | Application/use case | Business outcomes published to callers | CSS, locale formatting, response headers, SQL rows |
| **Persistence row/ORM model** | Persistence adapter | Columns, indexes, joins, and storage mechanics | Duplicated permission rules or diverging business logic |
| **HTTP/GraphQL response schema** | API/interface adapter or published contract | Public API versioning and client needs | Blind exposure of every entity property |
| **Integration event/message schema** | Integration contract with explicit owner | Consumer compatibility and event lifecycle | Mutable object references from the current process |

**Two similarly shaped models are not necessarily wasteful duplication.** They can carry **different stability guarantees and ownership**. For example, domain `courseId` may be a Value Object, JSON `course_id` a string, and database `course_id` a UUID or VARCHAR column.

Conversely, if two packages are **owned by the same team**, always change together, and need no independent versioning or mapping, creating two near-identical types may only add overhead. Distinguish **representation changes** from **business-meaning changes**.

## 3. Data boundaries and dependency direction

~~~mermaid
flowchart LR
    Client["HTTP client"] --> Http["HTTP adapter<br/>V1/V2 DTO + mapper"]
    Http -->|"GetOfferCommand"| UC["GetCourseOffer use case<br/>Application"]
    UC --> Domain["Course / Money<br/>Domain policy"]
    UC -->|"CourseOfferOutput"| Http
    UC --> Port["CourseReader port<br/>Application/core owned"]
    Adapter["SQL adapter<br/>Row mapper"] -.->|"implements"| Port
    Adapter --> DB[("Database")]
    Root["Composition root"] -.-> UC
    Root -.-> Adapter
    Root -.-> Http
~~~

In this diagram:

1. Clients talk through the **API contract**. The HTTP adapter parses input and builds the use-case command.
2. The use case reads `Course` via an **application-owned port** and applies policy.
3. The persistence adapter maps database rows to entities. Entities remain unaware of column names.
4. The use case creates a protocol-neutral **CourseOfferOutput**.
5. The HTTP adapter produces v1 or v2 responses from that same output without forcing the core to know URL or JSON versions.

**Runtime data flow and source-code import direction are not the same thing.** Data flows from SQL through adapters into the core and out to HTTP; the Dependency Rule holds as long as core code never imports outer adapters, ORMs, or API schemas.

### Three common points of confusion

- **Input DTOs differ from HTTP requests:** `GetOfferCommand` needs only `courseId`; `req.params`, headers, and principals belong to the adapter.
- **Output DTOs are not entities:** the use case may publish only tuition and remaining seats, hiding internal statuses, operational notes, or cost-price fields.
- **V1/V2 responses are not two domains:** renaming fields, changing display units, or regrouping JSON fields at the API **does not invent a new business rule**.

## 4. End-to-end scenario: course tuition offer API

Suppose student apps already consume endpoint v1:

~~~http
GET /v1/courses/CLEAN-101/offer
~~~

Illustrative response:

~~~json
{
  "course_id": "CLEAN-101",
  "title": "Clean Architecture",
  "price_vnd": "125000",
  "seats_left": 12
}
~~~

To support multi-currency presentation and clearer grouping, the product introduces **API v2**:

~~~http
GET /v2/courses/CLEAN-101/offer
~~~

~~~json
{
  "course_id": "CLEAN-101",
  "title": "Clean Architecture",
  "price": {
    "amount_minor": "125000",
    "currency": "VND"
  },
  "availability": {
    "remaining": 12,
    "state": "available"
  }
}
~~~

Here v2 changes only **API presentation form**, not domain pricing policy: for example, pricing is still whole VND. Adding a `currency` field **does not mean the domain suddenly supports multi-currency conversion**. When the business genuinely begins transacting in multiple currencies, update domain models/policies and adapters deliberately.

Change requirements:

- Old clients keep calling v1 and receiving `price_vnd`, `seats_left`.
- New clients call v2 and receive `price`, `availability`.
- Both use **the same use case**, same source data, and same business invariants.
- Never add `v1PriceVnd` or `v2PriceObject` onto the entity just to appease APIs.
- Never leak `internalNote` or operational course fields.

## 5. Domain and use case: keeping the inner contract stable

The following snippet uses illustrative **TypeScript**. `bigint` represents whole VND amounts without losing precision on large numbers; it is a **runtime/application type**, not a JSON type. Adapters explicitly format it to a decimal string for APIs.

Illustrative file **src/core/get-course-offer.ts**:

~~~ts
export type Course = Readonly<{
  id: string;
  title: string;
  tuitionVnd: bigint;
  capacity: number;
  confirmedCount: number;
  status: "draft" | "published";
  internalNote: string | null; // Never exposed in public APIs.
}>;

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export type GetOfferCommand = Readonly<{ courseId: string }>;

// Application output contract: independent of HTTP v1/v2.
export type CourseOfferOutput = Readonly<{
  courseId: string;
  title: string;
  tuitionVnd: bigint;
  seatsRemaining: number;
}>;

export class InvalidCourseStateError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function toOfferSnapshot(course: Course): CourseOfferOutput {
  if (course.tuitionVnd < 0n) {
    throw new InvalidCourseStateError("NEGATIVE_TUITION");
  }
  if (
    !Number.isSafeInteger(course.capacity) ||
    !Number.isSafeInteger(course.confirmedCount) ||
    course.capacity < 0 ||
    course.confirmedCount < 0 ||
    course.confirmedCount > course.capacity
  ) {
    throw new InvalidCourseStateError("INVALID_SEAT_COUNT");
  }
  return {
    courseId: course.id,
    title: course.title,
    tuitionVnd: course.tuitionVnd,
    seatsRemaining: course.capacity - course.confirmedCount,
  };
}

export class GetCourseOffer {
  constructor(private readonly courses: CourseReader) {}

  async execute(
    command: GetOfferCommand,
  ): Promise<CourseOfferOutput | null> {
    const courseId = command.courseId.trim();
    if (!courseId) {
      throw new InvalidCourseStateError("INVALID_COURSE_ID");
    }
    const course = await this.courses.findById(courseId);

    // Do not disclose unpublished courses.
    if (!course || course.status !== "published") {
      return null;
    }
    return toOfferSnapshot(course);
  }
}
~~~

Reasons to separate **CourseOfferOutput** from **Course**:

- Output contains only the fields needed to render the offer, stripping `internalNote`.
- Entity holds `status` to enforce publication rules; output does not need to expose internal status when only published courses are returned.
- The use case can add visibility rules later without leaking HTTP 403/404 codes into the core.
- API v1/v2 can evolve independently without editing `CourseReader` or the domain entity.

In this example, `null` means **no public course available to return** (missing or draft). A database timeout **must never** turn into `null`, because that disguises an infrastructure outage as a “not found” business outcome.

**Limitation:** computing `confirmedCount` for display can use a suitable read model. If seat counts are used to **commit reservations**, the enrollment use case needs dedicated concurrency/transaction controls. A display DTO never guarantees a seat will still be available when the user clicks enroll.

## 6. Persistence adapter: from database row to domain model

Suppose the database uses a table with technical column names:

~~~text
course_id, display_name, tuition_vnd_minor,
seat_capacity, confirmed_enrollments, publication_state, staff_note
~~~

These columns must never become part of the core-owned `CourseReader`. Illustrative file **src/adapters/persistence/sql-course-reader.ts**:

~~~ts
import type {
  Course,
  CourseReader,
} from "../../core/get-course-offer";

type CourseRow = Readonly<{
  course_id: string;
  display_name: string;
  tuition_vnd_minor: string; // DECIMAL/BIGINT returned as string.
  seat_capacity: number;
  confirmed_enrollments: number;
  publication_state: string;
  staff_note: string | null;
}>;

// A concrete driver implements this API in infrastructure.
export interface CourseRowClient {
  fetchCourseRow(id: string): Promise<CourseRow | null>;
}

function rowToDomain(row: CourseRow): Course {
  if (!/^(0|[1-9][0-9]*)$/.test(row.tuition_vnd_minor)) {
    throw new Error("INVALID_DB_TUITION");
  }
  if (
    row.publication_state !== "D" &&
    row.publication_state !== "P"
  ) {
    throw new Error("UNKNOWN_DB_PUBLICATION_STATE");
  }
  return {
    id: row.course_id,
    title: row.display_name,
    tuitionVnd: BigInt(row.tuition_vnd_minor),
    capacity: row.seat_capacity,
    confirmedCount: row.confirmed_enrollments,
    status: row.publication_state === "P" ? "published" : "draft",
    internalNote: row.staff_note,
  };
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: CourseRowClient) {}

  async findById(id: string): Promise<Course | null> {
    const row = await this.db.fetchCourseRow(id);
    return row ? rowToDomain(row) : null;
  }
}
~~~

The `rowToDomain` mapper converts **`snake_case` → domain fields**, `"P"/"D"` codes → domain enum, and digit strings → `bigint`. It **rejects unknown statuses** rather than guessing `draft` or exposing courses publicly by mistake. Deeper invariants are guarded by `toOfferSnapshot` inside the core.

**Correctness note:** `CourseRow` illustrates data already read from the database client. In real systems, driver outputs still require runtime validation at the boundary; TypeScript annotations are not runtime checks. If storage permits `NULL` or out-of-range numbers, the mapper must verify and handle them per contract rather than casting blindly.

## 7. HTTP adapter owns v1/v2 response contracts

Illustrative file **src/adapters/http/course-offer-contracts.ts**:

~~~ts
import type { CourseOfferOutput } from
  "../../core/get-course-offer";

export type CourseOfferV1Response = Readonly<{
  course_id: string;
  title: string;
  price_vnd: string;
  seats_left: number;
}>;

export type CourseOfferV2Response = Readonly<{
  course_id: string;
  title: string;
  price: Readonly<{
    amount_minor: string;
    currency: "VND";
  }>;
  availability: Readonly<{
    remaining: number;
    state: "available" | "full";
  }>;
}>;

// Same business output, two independently versioned JSON schemas.
export function toV1Response(
  offer: CourseOfferOutput,
): CourseOfferV1Response {
  return {
    course_id: offer.courseId,
    title: offer.title,
    price_vnd: offer.tuitionVnd.toString(),
    seats_left: offer.seatsRemaining,
  };
}

export function toV2Response(
  offer: CourseOfferOutput,
): CourseOfferV2Response {
  return {
    course_id: offer.courseId,
    title: offer.title,
    price: {
      amount_minor: offer.tuitionVnd.toString(),
      currency: "VND",
    },
    availability: {
      remaining: offer.seatsRemaining,
      state: offer.seatsRemaining > 0 ? "available" : "full",
    },
  };
}
~~~

Replacing **`price_vnd` with `price.amount_minor`** directly on v1 would break old clients reading `price_vnd`. Here we maintain **two parallel contracts** during a transition window so clients have time to migrate.

Keep these distinctions clear:

- `tuitionVnd: bigint` is an **in-process output type**. It is not directly JSON-serializable.
- `price_vnd: string` and `price.amount_minor: string` are **wire representations** with clear definitions: non-negative integer digit strings in whole VND here.
- `availability.state` is a client-friendly representation derived from `seatsRemaining`. It is **not a guarantee that enrollment will succeed** if learner eligibility, class schedules, or seat holds also apply.
- Never serialize `Course` directly via `JSON.stringify`, because `bigint` is unsupported by default and internal fields could leak.

### 7.1. Controller picks the mapper without altering policy

Illustrative file **src/adapters/http/course-offer-controller.ts**:

~~~ts
import { GetCourseOffer } from "../../core/get-course-offer";
import {
  toV1Response,
  toV2Response,
  type CourseOfferV1Response,
  type CourseOfferV2Response,
} from "./course-offer-contracts";

type ApiVersion = "v1" | "v2";
type ApiBody =
  | CourseOfferV1Response
  | CourseOfferV2Response
  | Readonly<{ error: string }>;

export type HttpResult = Readonly<{
  status: number;
  body: ApiBody;
}>;

export class CourseOfferHttpController {
  constructor(private readonly useCase: GetCourseOffer) {}

  async handle(
    version: ApiVersion,
    rawCourseId: string | undefined,
  ): Promise<HttpResult> {
    const courseId = rawCourseId?.trim();
    if (!courseId) {
      return {
        status: 400,
        body: { error: "MISSING_COURSE_ID" },
      };
    }

    const offer = await this.useCase.execute({ courseId });
    if (!offer) {
      return { status: 404, body: { error: "COURSE_NOT_FOUND" } };
    }

    return {
      status: 200,
      body: version === "v1"
        ? toV1Response(offer)
        : toV2Response(offer),
    };
  }
}
~~~

Route registration in the composition root can point `GET /v1/courses/:id/offer` and `GET /v2/courses/:id/offer` to the same controller with the corresponding version parameter. The controller manages neither transactions nor ORMs. Unexpected infrastructure failures should be caught by outer boundary error middleware, logged, and turned into safe 5xx responses—**never** turned into 404 on timeouts.

## 8. Which contract changes are safe, and which break clients?

A change is **compatible** if valid clients built against the old contract continue understanding and processing outcomes properly afterward. Compatibility must be judged by **semantics and client behavior**, not merely whether JSON still parses.

| Change | Practical assessment | Risk |
| --- | --- | --- |
| Adding a new **optional** response field | Usually compatible if clients ignore unknown fields | Strict-schema validators on clients may reject it |
| Adding a new **required** request field | Usually breaking | Old clients do not send that field |
| Renaming or removing `price_vnd` | Breaking for clients reading the old key | Accessing the old key returns `undefined` or throws |
| Changing `price_vnd` from string to number | Potentially breaking | Type, precision, and validation change |
| Changing currency unit from VND to thousand-VND under the same key | **Semantically breaking** even with identical schema | Clients miscalculate or misdisplay money |
| Adding a new response enum value | Potentially breaking for exhaustive clients | Switches lack a fallback branch |
| Switching `null` to omitted field or vice versa | Potentially breaking | Blurs “unknown,” “none,” and “not sent” |
| Adding a new status code or error code | Must evaluate with consumers | Clients retry/display wrong UI if assuming a closed set |
| Changing timezone or timestamp format | Potentially breaking | Wrong expiration dates or offset misinterpretation |
| Switching offset pagination to cursor pagination | Usually breaking in request/response | Old clients do not know how to fetch the next page |
| Adding a private database column | Usually affects only the persistence adapter | Public API needs zero changes if ownership is separated properly |

You cannot classify changes solely by “added a field” or “renamed a key”: a consumer might enforce a **strict schema**, or an “optional” field might effectively be mandatory for a business flow. Always back decisions with **contract tests and knowledge of real consumers**.

### 8.1. Request evolution differs from response evolution

For **requests**, adding an optional field with a valid business default lets older clients keep calling—never pick defaults carelessly. For **responses**, adding a field is lower-risk if clients do not treat schemas as closed. For **events**, older consumers may replay or receive delayed messages; versioning rules and support windows can differ from HTTP.

**Never confuse “still parseable” with “safe to consume.”** If v1 and v2 both emit `"125000"` yet one means **dong** and the other **cents**, downstream systems will compute wrong amounts even though the JSON shape is unchanged.

## 9. Rollout plan: expand → migrate → contract

When modifying a public API or multi-consumer schema, avoid big-bang updates hoping clients and servers deploy in lockstep.

~~~mermaid
sequenceDiagram
    participant Team as API provider
    participant Old as Client v1
    participant New as Client v2
    Team->>Team: Expand: add v2 schema & mapper
    Old->>Team: GET /v1/... (continues working)
    New->>Team: GET /v2/...
    Team-->>Old: V1 response
    Team-->>New: V2 response
    Note over Old,New: Migrate: roll out new clients in stages
    Team->>Team: Monitor traffic / errors / active versions
    Team->>Team: Contract: retire v1 per published policy
~~~

### Phase 1 — Expand (compatible addition)

- Keep v1 endpoints and responses operational.
- Add the v2 response DTO and `toV2Response` mapper backed by the **same use-case output**.
- Test both versions; verify money amounts never lose precision or shift units.
- When evolving a database in parallel, add nullable/optional columns or new structures that old readers still tolerate; do not drop old columns yet.

### Phase 2 — Migrate (gradual consumer rollout)

- Release new clients using v2, ready to handle new error codes, field types, and statuses.
- Monitor v1/v2 traffic ratios, parse errors, translation-related 4xx/5xx rates, and unmanaged consumers.
- For database schema changes, run backfills and **time-bounded dual-read/dual-write** only when strictly needed; avoid maintaining two sources of truth without clear authority rules.
- For events, consider publishing two versioned schemas or a versioned envelope per contract; confirm consumers handle the new version before retiring the old schema.

### Phase 3 — Contract (retire once safe)

- Remove v1 only after the announced deprecation window, per contract policy and evidence that clients have migrated or exceptions have been resolved.
- Clean up v1 mappers, DTOs, routes, and tests once no longer supported.
- After database data is migrated and old readers/writers are gone, drop legacy columns through safe DB procedures.

**Never delete a v1 field the moment “new code runs cleanly”**: mobile clients update slowly, and third-party consumers or offline workers may still run older builds. Deprecation windows must reflect real rollout telemetry, not guesswork.

### Version ownership

The API provider owns the **public contract** and support timeline; consumers supply compatibility needs and contract tests. The database adapter owns mapping storage schemas to the core. Business policy changes only when **business meaning** changes—never because a client prefers a different field name.

## 10. Costs of copying models: look at all three categories

Adding DTOs and mappers has real costs, yet **not all costs live in CPU cycles**.

### 10.1. Development and maintenance costs

A requirement like adding `validUntil` to a contract may touch multiple spots:

- Domain/value objects if the concept belongs to the business.
- Use-case commands/outputs when the operation must expose the new fact.
- Persistence mappers if stored columns change.
- HTTP v1/v2 mappers if the API contract permits publishing the field.
- Serialization schemas, OpenAPI/AsyncAPI docs, validation, and tests.

However, editing **only the affected boundaries** is intentional. For example, adding `staff_note` to the database **should not** touch the public API. Explicit mappings surface where disclosure decisions must be reviewed; sharing one model hides change costs until they break in production.

### 10.2. Runtime costs: shallow copies, mapping, and serialization

| Operation | Cost profile | Example |
| --- | --- | --- |
| Reference reassignment | Typically copies no underlying data | `const b = a` |
| Spread/shallow copy | Allocates a new object and copies top-level fields; nested objects remain shared references | `const dto = { ...row }` |
| Selective mapping | Allocates a new object and converts selected fields | `tuitionVnd.toString()` |
| Deep copy | Can allocate many objects and traverse nested graphs | Copying large trees or thousand-element arrays |
| Serialization/deserialization | Traverses data to produce JSON/bytes and parse back | HTTP, message brokers, caches |
| Network/database transfer | Adds latency, I/O, and payload overhead | SQL queries, REST responses |

Do not claim “4 DTOs means copying every byte 4 times” when code merely creates small objects holding primitives or references. Nor should you claim mappers are “free”: over massive lists, per-item mapping allocates many objects and adds GC pressure.

A mental cost model:

~~~text
Total request time
≈ input parsing + data fetching + policy evaluation
  + sum of mapper conversions + output serialization + I/O

Live memory at a point in time
≈ retained source objects + retained intermediate objects
  + concurrently held output/payloads
~~~

This is a **decomposition model**, not a benchmark formula. To prove a mapper is a bottleneck, profile on realistic data and runtimes: object sizes, row counts, request rates, CPU profiles, allocation rates, and GC pauses. Contrast mapping time against network or database I/O, which dominates in many systems.

### 10.3. Coupling and risk costs—often invisible upfront

Sharing a single ORM entity across HTTP and core causes:

- DB schema edits dragging along public API contracts.
- Outer code depending on internal columns, making refactors risky.
- New columns accidentally serialized publicly.
- Unit tests forced to mock ORMs or driver-shaped rows.
- Supporting v1/v2 bleeding versioned conditionals straight into entities.

These costs **do not scale with object allocations**; they scale with the number of teams/consumers impacted per change, regression risk, and coordination overhead.

## 11. Evaluating via a decision matrix, not class counts

| Organization style | When appropriate | Benefits | Trade-offs |
| --- | --- | --- | --- |
| One shared model for domain and public API | Small prototypes, no sensitive fields, contracts change together | Minimal mappers and code | High coupling, hard to evolve independently |
| Domain model + one output DTO + one mapper | Use case needs stable output, single simple API | Keeps policy out of UI, few classes | Output edits require updating mapper |
| Domain + application output + v1/v2 contracts | Public API with staggered consumer releases | Version compatibility, localized changes | Multiple mappers/schemas, deprecation tracking, more tests |
| Domain + dedicated DTO per boundary/consumer | Multiple bounded contexts, sensitive data, diverse protocols | Clear ownership, minimal leaks | More translations, risk of duplicated rules if poorly structured |
| Generated transport models + mapper into domain | Published API/event schemas, managed codegen | Fewer schema typos, explicit contracts | Never let generated classes dictate domain design |

### When should you copy/separate models?

Prefer **separate models + explicit mappers** when at least one of these holds:

1. Two sides have **different owners and change cadences**.
2. A public contract must support **multiple versions** or diverse consumers.
3. Representations differ in **names, units, nullability, enums, dates, or numeric formats**.
4. Sensitive or internal fields must never cross the boundary.
5. One side uses **framework/ORM/SDK-generated types**, while the other is a stable business model.
6. You need contract tests or swappable adapters without altering policy.

You can **avoid extra copies** when data shares the exact same semantics, same owner, no independent axis of change, and a mapper would be pure busywork. Even across package boundaries, two types can share **small, immutable, clearly owned value types**—just never share infrastructure classes to save a few lines of mapping.

### Avoiding overengineering

A small use case returning `{courseId, eligible}` can pass that output DTO directly to an adapter if it is already protocol-neutral. You do not need `CoreResponse → ApplicationResponse → TransportResponse → ApiPresenterResponse` if every hop just renames identical fields without differing ownership, schemas, or meaning.

Conversely, when a system genuinely serves HTTP v1, HTTP v2, integration event v3, and legacy SQL tables, having **multiple similar-looking models** is a reasonable price to protect independence.

## 12. Testing use cases and mappers across versions

The examples below use **Vitest** in a properly configured TypeScript project. They illustrate separating tests by boundary rather than forming a complete buildable repository.

### 12.1. Testing output policy without real HTTP or databases

Illustrative file **test/get-course-offer.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  GetCourseOffer,
  type Course,
  type CourseReader,
} from "../src/core/get-course-offer";

const course: Course = {
  id: "CLEAN-101",
  title: "Clean Architecture",
  tuitionVnd: 125_000n,
  capacity: 30,
  confirmedCount: 18,
  status: "published",
  internalNote: "Operations staff only",
};

function reader(value: Course | null): CourseReader {
  return {
    async findById(id) {
      return value?.id === id ? { ...value } : null;
    },
  };
}

describe("GetCourseOffer", () => {
  it("returns output DTO containing only public facts", async () => {
    const result = await new GetCourseOffer(reader(course))
      .execute({ courseId: "CLEAN-101" });

    expect(result).toEqual({
      courseId: "CLEAN-101",
      title: "Clean Architecture",
      tuitionVnd: 125_000n,
      seatsRemaining: 12,
    });
    expect(result).not.toHaveProperty("internalNote");
    expect(result).not.toHaveProperty("status");
  });

  it("does not disclose drafts", async () => {
    const result = await new GetCourseOffer(
      reader({ ...course, status: "draft" }),
    ).execute({ courseId: "CLEAN-101" });
    expect(result).toBeNull();
  });

  it("does not hide invalid capacity data", async () => {
    await expect(new GetCourseOffer(reader({
      ...course,
      confirmedCount: 31,
    })).execute({ courseId: "CLEAN-101" }))
      .rejects.toThrow("INVALID_SEAT_COUNT");
  });
});
~~~

This test verifies the use case **never exports raw entities**. When v1/v2 API representations change, use-case tests stay unchanged as long as policy and application output remain stable.

### 12.2. Testing v1 and v2 contracts independently

Illustrative file **test/course-offer-contracts.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  toV1Response,
  toV2Response,
} from "../src/adapters/http/course-offer-contracts";

const offer = {
  courseId: "CLEAN-101",
  title: "Clean Architecture",
  tuitionVnd: 125_000n,
  seatsRemaining: 12,
} as const;

describe("course offer API contracts", () => {
  it("preserves v1 schema for older clients", () => {
    expect(toV1Response(offer)).toEqual({
      course_id: "CLEAN-101",
      title: "Clean Architecture",
      price_vnd: "125000",
      seats_left: 12,
    });
  });

  it("produces v2 schema from the same output", () => {
    expect(toV2Response(offer)).toEqual({
      course_id: "CLEAN-101",
      title: "Clean Architecture",
      price: { amount_minor: "125000", currency: "VND" },
      availability: { remaining: 12, state: "available" },
    });
  });

  it("v2 reflects sold-out state", () => {
    expect(toV2Response({ ...offer, seatsRemaining: 0 })
      .availability.state).toBe("full");
  });

  it("monetary strings are not rounded as numbers", () => {
    const huge = 9_007_199_254_740_993n;
    expect(toV2Response({ ...offer, tuitionVnd: huge })
      .price.amount_minor).toBe("9007199254740993");
  });

  it("each response is JSON serializable", () => {
    expect(() => JSON.stringify(toV1Response(offer))).not.toThrow();
    expect(() => JSON.stringify(toV2Response(offer))).not.toThrow();
  });
});
~~~

When updating v2 later, v1 tests act as a **regression guardrail** while v1 remains supported. Note that these object comparisons test only the **provider's mappers**, not whether every consumer interprets the schema properly; supplement with OpenAPI/schema validation or consumer-driven contract tests.

### 12.3. Testing persistence mapping and anomalous data

Illustrative file **test/sql-course-reader.test.ts**:

~~~ts
import { expect, it } from "vitest";
import {
  SqlCourseReader,
  type CourseRowClient,
} from "../src/adapters/persistence/sql-course-reader";

it("maps legacy row to SQL-neutral Course", async () => {
  const db: CourseRowClient = {
    async fetchCourseRow(id) {
      expect(id).toBe("CLEAN-101");
      return {
        course_id: id,
        display_name: "Clean Architecture",
        tuition_vnd_minor: "125000",
        seat_capacity: 30,
        confirmed_enrollments: 18,
        publication_state: "P",
        staff_note: "private",
      };
    },
  };
  const course = await new SqlCourseReader(db).findById("CLEAN-101");

  expect(course).toMatchObject({
    id: "CLEAN-101",
    tuitionVnd: 125_000n,
    confirmedCount: 18,
    status: "published",
  });
});

it("does not silently map unknown enum to a default state", async () => {
  const db: CourseRowClient = {
    async fetchCourseRow(id) {
      return {
        course_id: id,
        display_name: "Clean Architecture",
        tuition_vnd_minor: "125000",
        seat_capacity: 30,
        confirmed_enrollments: 18,
        publication_state: "ARCHIVED", // No official mapping defined yet.
        staff_note: null,
      };
    },
  };
  await expect(new SqlCourseReader(db).findById("CLEAN-101"))
    .rejects.toThrow("UNKNOWN_DB_PUBLICATION_STATE");
});
~~~

That is an **adapter unit test** using a fake client. Proving real SQL queries, driver data types, schemas, transactions, and access controls still requires **database integration tests**.

### 12.4. Adding contract tests and deployment coordination

For public APIs or critical integrations, verify:

- **v1/v2 response schemas:** required/optional fields, numeric/string types, enums, null semantics.
- **Consumer contracts:** fields student apps actually rely on, tolerance for new fields, and error-code handling.
- **Serialization round-trips:** large values, Unicode text, timezones, decimals, and IDs without losing meaning.
- **Backward compatibility tests:** older clients reading newer providers throughout the support window.
- **Database migration tests:** old and new app builds reading/writing safely during expand/migrate phases.
- **Failure tests:** malformed payloads never silently turn into valid data; DB failures stay distinct from `not_found`.

You can generate TypeScript transport types from a published schema to avoid field-name typos. **Never let OpenAPI/ORM-generated types become domain entities merely because they already exist**; you may still need mappers to preserve semantics and prevent coupling.

## 13. Common mistakes when copying/evolving models

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Serializing raw ORM entities | Leaks private fields, couples API to DB schema | Define explicit output DTOs and allowlisted mappers |
| Letting domain import `V2ApiResponse` | Web contract edits force core edits | Neutral application output and outer HTTP mappers |
| Keeping `price_vnd` while changing meaning from VND to thousand-VND | Clients miscalculate money; subtle bugs | Explicitly version/name units; add semantic tests |
| Switching string to number for large amounts | Integer precision loss | Decimal strings or documented precision-safe representations |
| Silently switching `null` to `undefined`/omitted | Confuses unknown with absent | Specify null/omitted/optional in schemas |
| Coercing new enums to an old default state | Masks business changes, risks wrong disclosures | Reject or map via explicit compatibility rules |
| Updating API schemas without updating consumer tests | Misses breaking older clients | v1/v2 contract tests, check real consumers |
| Adding DTOs at every layer out of habit | Duplicated boilerplate and mapping code | Keep DTOs at boundaries with independent ownership/change axes |
| Sharing one type across two bounded contexts due to matching fields | Semantic coupling between teams | Anti-corruption mapping into context-owned types |
| Copying entire large entities for tiny responses | Wasted allocations, serialization, and leak risk | Select fields, use projections/pagination, and measure performance |
| Deleting v1 fields as soon as new clients launch | Breaks older clients and offline/mobile workers | Expand → migrate → contract; monitor rollout |
| Using mapping to “patch over” broken business invariants | Domain receives fake masked state | Boundary validators and domain invariants |

### 13.1. Do not duplicate business rules inside mappers

A mapper turns `tuition_vnd_minor` into `tuitionVnd`, yet **should never apply a 10% discount itself** just because the UI displays promotions. When pricing policy changes, evaluate that rule in the appropriate entity/domain service/use case, and let the mapper present the **already decided result**.

Likewise, if remaining seats are computed as `capacity - confirmedCount`, keep that calculation in domain/application as shown, rather than copying it into the v1 mapper, v2 mapper, and CLI presenter. Duplicating **rules** is far riskier than repeating a few lines of **representation mapping**.

### 13.2. Difference between immutable DTOs and TypeScript `Readonly`

TypeScript's `Readonly<T>` **does not create runtime immutability**. If output contains nested arrays or objects, a mapper may share references that a consumer later mutates unexpectedly. For stable snapshots, use immutable value objects, copy arrays when building DTOs, and avoid passing mutable entities to adapters.

For nested responses, copying **where ownership requires it** matters more than deep-cloning everything. Deep-cloning large objects without a clear immutability need wastes CPU and can break `Date`, `Map`, `BigInt`, or class instances.

## 14. Quick decision table and refactoring checklist

When faced with a data change request, ask in order:

1. **Who owns the semantics?** If pricing rules or enrollment conditions changed, edit domain/application policy. If only JSON field names changed, edit the adapter.
2. **What kind of boundary is this?** HTTP, event, database, between bounded contexts, or simply inside one module?
3. **Can both sides deploy out of sync?** If yes, treat it as a versioned contract with a migration plan.
4. **Should any data stay behind the boundary?** Build outputs from minimal allowlists; never serialize internal objects.
5. **Could mapping alter meaning?** Verify money/units, enums, nulls, timestamps, pagination, and authorization.
6. **How many models are needed?** Keep models that protect ownership; avoid copies differing only in class name with no distinct role.
7. **Is copying overhead noticeable?** When in doubt, measure latency, CPU, allocations, and payload size on real data; optimize hot spots rather than deleting boundaries everywhere.
8. **Are compatibility checks in place?** v1/v2 schema/contract tests, mapping unit tests, storage integration tests, and rollout smoke checks.
9. **Is there a retirement plan for the old contract?** Identify owners, telemetry, deadlines, unmigrated consumers, and rollback steps.

### Scenario exercises

**Scenario A:** The ORM adds `internalCostVnd` for accounting. The HTTP controller currently serializes the ORM entity directly. What risks arise, and what boundary should be added?

**Scenario B:** Old clients read `price_vnd: "125000"`; the new API wants `price: {amount_minor:"125000",currency:"VND"}`. Would you edit v1 in place or open a new contract? What tests are needed?

**Scenario C:** Within an internal module, `CourseOfferOutput` and the CLI return type are identical and owned by the same release team. Must you copy them into two separate classes?

**Scenario D:** A developer notices mappers consuming 12% CPU on an endpoint returning 100,000 records. Should the endpoint return raw domain entities directly? What should be measured and weighed?

**Scenario E:** DB column `publication_state` gains `ARCHIVED`, yet the current mapper treats every value other than `P` as `draft`. Why is that dangerous, and what principle fixes it?

**Hints:** (A) data leaks and API-persistence coupling—add output DTO/allowlist; (B) keep v1 and add v2 with contract tests/rollout; (C) no, unless an independent axis of change exists; (D) measure allocations/serialization/I/O and optimize projections/streaming/pagination before removing boundaries; (E) new statuses need explicit mapping rules or errors rather than silently changing meaning.

## 15. Conclusion

**DTOs and boundary data** are tools for guarding axes of change, not a contest to create as many classes as possible. Contracts evolve safely when **owners, semantics, schemas, compatibility windows**, and old-to-new migration steps are explicit. In Clean Architecture, domain and use cases hold policy-expressing data types, while adapters translate to and from SQL, HTTP, SDKs, or other bounded contexts.

Evaluate model copying along **two parallel axes**: the cost of creating/maintaining mappers and runtime allocations/serialization versus the cost of coupling, broken compatibility, data leaks, and cascading edits. The sound choice is **copying intentionally at boundaries that genuinely need independent stability**, reusing contracts when semantics and ownership align, testing versions before rollout, and profiling performance rather than guessing. That keeps the Dependency Rule intact while leaving the system simple enough to evolve and refactor long term.
