# Weighing Dedicated Models per Boundary and the Cost of Maintaining Mappers

## 1. Why Not Use a Single Model for the Entire System?

In a learning platform, the same `Enrollment` can appear in several forms:

- Domain needs to represent enrollment rules and valid states.
- Database needs column types, foreign keys, and field names matching the schema.
- Application needs input/output models describing Use Case outcomes.
- API needs a stable contract exposing only permitted data to clients.

Using one class for all four purposes means database schema changes can leak into Domain and API; renaming a response field can force repository changes. Separating models per boundary lets each layer evolve for its own reasons.

However, each separate model usually brings mappers, tests, null/enum/date handling, and field synchronization work. Over-separating models leaves a project with many nearly identical structures without creating real independence.

**The right decision is not "every layer always gets its own DTO", but to separate when the meaning, ownership, or rate of change of the data genuinely differs.**

### Learning Outcomes

After this lesson, learners can:

1. Distinguish Domain Entities, persistence models, application models, and API contracts.
2. Choose boundaries that need separate models based on ownership, semantics, security, and change rate.
3. Place mappers in the outer ring while adhering to the Dependency Rule.
4. Estimate the cost of writing, testing, and maintaining mappers.
5. Avoid redundant mapping, lossy mapping, and circular dependencies.
6. Write tests for mappers and verify that data does not leak through the API.

## 2. Models Differ Because They Answer Different Questions

| Model | Owner | Purpose | Example |
| --- | --- | --- | --- |
| Domain Entity | Domain | Protect business identity and invariants | `Enrollment` with valid statuses and cancellation rules |
| Persistence model | Database adapter | Reflect storage schema | `enrollment_id`, `created_at`, foreign key |
| Application input/output | Application | Describe data accepted/returned by a Use Case | `RegisterLearnerInput`, `EnrollmentOverview` |
| API request/response | HTTP/API adapter or contract module | Maintain public contract for clients | `courseId`, `status`, `createdAt` |
| External provider model | Integration adapter | Isolate provider schema | Payment provider returning `capture_ref` |

Models may share overlapping field names without necessarily sharing the same semantics. For example, `status` in the database might be an arbitrary string; Domain only allows `PENDING`, `CONFIRMED`, or `CANCELLED`; the API might expose versioned lowercase labels.

### 2.1. The Dependency Rule Determines Mapping Direction

~~~mermaid
flowchart LR
  DB["Persistence row"] -->|"mapper in adapter"| D["Domain Entity"]
  D -->|"Application policy"| A["Application output"]
  A -->|"presenter / API mapper"| API["API response"]
~~~

Code in an outer ring may depend on inner-ring models to transform data. Domain does not import ORM rows, HTTP DTOs, or adapter mappers. Application defines the Use Case's input/output contracts; controllers and presenters convert to/from those contracts.

Do not place a mapper in a `shared` directory and let it import Domain, ORM, and the HTTP framework all at once. That turns the shared directory into a magnet for every dependency and blurs ownership.

## 3. When Should Models Be Separated?

Separate models when one or more of these signs apply:

- **Different semantics:** a field has different meaning between business logic and an external schema.
- **Different change rates:** the database changes frequently while the public API must stay stable.
- **Different security constraints:** the API must expose only an allowlist of fields.
- **Different validation:** requests need format checks; Domain needs invariant protection.
- **Different data sources:** an external provider uses its own status codes or structures.
- **Different lifecycles:** a model exists only for one Use Case, one transaction, or one API version.

For example: an ORM row has `payment_provider_payload` for reconciliation; this field should not appear in the Domain Entity or API response. An API v2 might rename `status` to `state` without altering database tables.

### 3.1. When Can a Model Be Shared?

A type can be shared if the parties genuinely share the same meaning, owner, validation rules, and can change together. For example, a pure value object like `CourseId` can be used across multiple use cases if it carries no framework or storage schema details.

Do not create `EnrollmentDto`, `EnrollmentData`, `EnrollmentPayload`, and `EnrollmentModel` just because every folder needs a file. If they have the same contract and lifecycle, one shared type within the appropriate boundary can be simpler.

## 4. Example: Domain Model Independent of Persistence Row

Domain keeps only the information needed for business rules:

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus =
  | "PENDING"
  | "CONFIRMED"
  | "CANCELLED";

export type Enrollment = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
  createdAt: Date;
}>;

export function rehydrateEnrollment(
  input: Enrollment,
): Enrollment {
  if (!input.id || !input.learnerId || !input.courseId) {
    throw new Error("Enrollment identity fields are required");
  }
  if (Number.isNaN(input.createdAt.getTime())) {
    throw new Error("Enrollment createdAt must be a valid date");
  }
  return Object.freeze({
    ...input,
    createdAt: new Date(input.createdAt),
  });
}
~~~

The persistence adapter can use a different schema:

~~~ts
// src/adapters/persistence/enrollment-row.ts
export type EnrollmentRow = Readonly<{
  enrollment_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  created_at: Date | string;
  payment_provider_payload?: unknown;
}>;
~~~

The mapper belongs to the persistence adapter, which knows both the row and the Domain Entity:

~~~ts
// src/adapters/persistence/enrollment-mapper.ts
import {
  rehydrateEnrollment,
  type Enrollment,
  type EnrollmentStatus,
} from "../../domain/enrollment";
import type { EnrollmentRow } from "./enrollment-row";

export class PersistenceMappingError extends Error {}

function toDomainStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "pending":
      return "PENDING";
    case "confirmed":
      return "CONFIRMED";
    case "cancelled":
      return "CANCELLED";
    default:
      throw new PersistenceMappingError(
        "Unsupported enrollment status",
      );
  }
}

export function toDomain(row: EnrollmentRow): Enrollment {
  const createdAt = row.created_at instanceof Date
    ? row.created_at
    : new Date(row.created_at);

  if (Number.isNaN(createdAt.getTime())) {
    throw new PersistenceMappingError("Invalid created_at value");
  }

  try {
    return rehydrateEnrollment({
      id: row.enrollment_id,
      learnerId: row.learner_id,
      courseId: row.course_id,
      status: toDomainStatus(row.status),
      createdAt,
    });
  } catch (error) {
    if (error instanceof PersistenceMappingError) throw error;
    throw new PersistenceMappingError(
      "Persistence row cannot be mapped to Enrollment",
    );
  }
}

export function toRow(entity: Enrollment): EnrollmentRow {
  return {
    enrollment_id: entity.id,
    learner_id: entity.learnerId,
    course_id: entity.courseId,
    status: entity.status.toLowerCase(),
    created_at: entity.createdAt,
  };
}
~~~

The mapper converts field names, date types, and statuses. `payment_provider_payload` is not copied into Domain because it does not belong to the business model. If the database contains an older unsupported status, the mapper fails in a controlled way so the team can handle migration; it does not silently coerce unknown values to `PENDING`.

## 5. API Response Is a Different Contract

Application can return an output model containing only the data the Use Case needs to expose:

~~~ts
// src/application/enrollment-overview.ts
export type EnrollmentOverview = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  createdAt: Date;
}>;
~~~

The HTTP adapter converts this model into the public response:

~~~ts
// src/adapters/http/enrollment-response-mapper.ts
import type { EnrollmentOverview } from
  "../../application/enrollment-overview";

export type EnrollmentResponse = Readonly<{
  id: string;
  courseId: string;
  state: "pending" | "confirmed" | "cancelled";
  createdAt: string;
}>;

export function toEnrollmentResponse(
  output: EnrollmentOverview,
): EnrollmentResponse {
  return {
    id: output.enrollmentId,
    courseId: output.courseId,
    state: output.status.toLowerCase() as EnrollmentResponse["state"],
    createdAt: output.createdAt.toISOString(),
  };
}
~~~

The HTTP adapter does not return ORM rows or Domain Entities directly. The API contract can be versioned independently; renaming a database column does not force clients to update requests/responses. The TypeScript assertion in the example is safe only because `EnrollmentOverview.status` is a constrained union; if the input is an unconstrained string, parse/validate it rather than casting.

## 6. Where Should Mappers Live and Who Owns Them?

| Mapping | Appropriate location | Reason |
| --- | --- | --- |
| Persistence row → Domain Entity | Persistence adapter | Adapter knows both database schema and Domain contract |
| Domain → Application output | Use Case or presenter depending on semantics | Application decides which business data is returned |
| Application output → API response | HTTP presenter/response mapper | API adapter owns the public contract |
| Provider response → Application result | Integration adapter | Isolates provider schema and error codes |
| API request → Application input | Controller/request mapper | Translates protocol input to input port |

Mappers should be pure functions when possible: identical input produces identical output, without database calls, reading clocks, or sending messages. Pure functions are easy to test and keep data transformation separate from orchestration.

If mapping requires looking up data or calling a service, it is no longer a pure mapper. Place that behavior in the appropriate adapter or Use Case and express dependencies through ports.

## 7. Real Costs of Many Models and Mappers

| Cost | Symptom | How to control |
| --- | --- | --- |
| Boilerplate | Many nearly identical types and mapping files | Separate only when semantics/lifecycles differ |
| Field synchronization | Adding a field requires updating multiple mappers | Centralize contracts and use compile-time checks |
| Data loss | Mapper drops fields or misses new enum values | Test mappings and handle unknown values explicitly |
| Wrong conversions | Dates, decimals, timezones, nulls, or enums change meaning | Standardize formats and test edge cases |
| Maintenance cost | Multiple mappers converting the same pair of models | Assign one clear owner mapper per boundary |
| Runtime cost | Mapping large objects or deep copying repeatedly | Measure before optimizing; map only needed fields |
| Hard-to-follow flow | Tracing through many DTOs to find a value | Name types by source/target and boundary |

Evaluate cost across the lifecycle, not just initial lines of code. A 20-line mapper can be worthwhile if it shields an API from ORM changes; five identical mappers between layers can be unnecessary overhead.

### 7.1. Decision Matrix

| Question | If yes | If no |
| --- | --- | --- |
| Do both sides have different meanings or invariants? | Separate models | Consider sharing |
| Is one side a public/external contract? | Separate and version | Consider shared ownership |
| Does one side contain sensitive or internal fields? | Separate with an allowlist | Sharing may still be safe |
| Do both sides change at different rates? | Separate to isolate changes | Sharing can reduce boilerplate |
| Does the mapper have significant conversion logic? | Separate mapper and test independently | Simple conversion can live near the boundary |

Do not apply a single answer across every module. Record the reason for separating models so future maintainers understand what benefit is being protected.

## 8. Testing Mappers

Mappers need tests for key fields, enums, dates, null/unknown values, and fields that must not leak. Do not test only a single "happy path" case.

### 8.1. Testing Persistence Mapping

~~~ts
import { describe, it, expect } from "vitest";
import { toDomain, toRow } from
  "../src/adapters/persistence/enrollment-mapper";

describe("Enrollment persistence mapper", () => {
  it("maps row to Domain and drops persistence-specific fields", () => {
    const entity = toDomain({
      enrollment_id: "enr-42",
      learner_id: "learner-7",
      course_id: "course-9",
      status: "confirmed",
      created_at: "2026-12-10T08:00:00.000Z",
      payment_provider_payload: { rawToken: "must-not-escape" },
    });

    expect(entity).toEqual({
      id: "enr-42",
      learnerId: "learner-7",
      courseId: "course-9",
      status: "CONFIRMED",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    });
    expect(entity).not.toHaveProperty("payment_provider_payload");
  });

  it("rejects unknown status", () => {
    expect(() => toDomain({
      enrollment_id: "enr-42",
      learner_id: "learner-7",
      course_id: "course-9",
      status: "archived",
      created_at: "2026-12-10T08:00:00.000Z",
    })).toThrow("Unsupported enrollment status");
  });

  it("maps Domain back to row matching persistence schema", () => {
    const row = toRow({
      id: "enr-42",
      learnerId: "learner-7",
      courseId: "course-9",
      status: "PENDING",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    });

    expect(row).toEqual({
      enrollment_id: "enr-42",
      learner_id: "learner-7",
      course_id: "course-9",
      status: "pending",
      created_at: new Date("2026-12-10T08:00:00.000Z"),
    });
  });
});
~~~

Do not require byte-for-byte round-trips when mapping intentionally normalizes values. Verify semantics instead: status keeps the same meaning, timestamps represent the same instant, and internal fields do not cross the boundary.

### 8.2. Testing API Responses with an Allowlist

~~~ts
import { it, expect } from "vitest";
import { toEnrollmentResponse } from
  "../src/adapters/http/enrollment-response-mapper";

it("exposes only fields in the public response contract", () => {
  const response = toEnrollmentResponse({
    enrollmentId: "enr-42",
    courseId: "course-9",
    status: "CONFIRMED",
    createdAt: new Date("2026-12-10T08:00:00.000Z"),
  });

  expect(response).toEqual({
    id: "enr-42",
    courseId: "course-9",
    state: "confirmed",
    createdAt: "2026-12-10T08:00:00.000Z",
  });
  expect(response).not.toHaveProperty("learnerId");
  expect(response).not.toHaveProperty("paymentProviderPayload");
});
~~~

This test protects the public contract when internal fields are added to Application or Domain. For versioned APIs, add contract tests to ensure mapper edits do not accidentally break responses for clients on older versions.

## 9. When Schemas Change, How Do Mappers Isolate the Impact?

Suppose the database renames `created_at` to `created_on` or stores status as numeric codes. Only the persistence row and mapper need updating; Domain and API responses can remain unchanged. Conversely, if API v2 renames `state` to `enrollmentStatus`, only the response mapper and v2 contract change.

~~~mermaid
flowchart TB
  DB1["Schema v1"] --> M1["Persistence mapper"]
  DB2["Schema v2"] --> M1
  M1 --> D["Stable Domain contract"]
  D --> A["Application output"]
  A --> V1["API v1 mapper"]
  A --> V2["API v2 mapper"]
~~~

Mappers do not automatically make schema changes free. When semantics change, you still need migrations, backfills, compatibility windows, and matching tests. Mappers simply provide a clear place to perform translations and limit blast radius.

## 10. Common Mistakes

- **One model for all boundaries:** persistence schemas and public APIs become tightly coupled.
- **One DTO per class:** creates many types with no real differences.
- **Mapper placed in the wrong direction:** Domain imports ORM or HTTP DTOs to convert itself.
- **Overly broad shared mapper:** modules depend on a helper that knows too many layers.
- **Casting instead of validating:** unknown enums or external values are silently accepted.
- **Copying entire objects:** sensitive or internal fields leak outward.
- **Mappers containing side effects:** hard to test and mixes transformation with orchestration.
- **Tests checking only round-trips:** both directions can have matching bugs and still return the input.
- **Unversioned public contracts:** clients break due to internal changes.

## 11. Review Checklist

- [ ] Each model has a clear owner and purpose.
- [ ] Models are separated when semantics, security, lifecycles, or change rates differ.
- [ ] Separate models are not created merely to increase class count.
- [ ] Mappers reside in the adapter owning one of the two contracts being converted.
- [ ] Dependencies point inward only; Domain knows nothing about ORM/HTTP.
- [ ] Unknown enums, invalid dates, and nulls are handled deliberately.
- [ ] API responses use a field allowlist.
- [ ] Mappers are pure functions when no I/O is needed.
- [ ] Tests cover valid mapping, error mapping, and non-leaking fields.
- [ ] Contract/version tests exist when the public API requires backward compatibility.
- [ ] Mapper cost is weighed alongside change-isolation benefits.

## 12. Practice Exercise

A system currently shares `EnrollmentModel` across the ORM, Domain, and HTTP responses. The ORM recently added `payment_metadata`; the API client requests converting `createdAt` to an ISO string; Domain must reject status `ARCHIVED` until a new business rule is introduced.

**Requirements:**

1. Separate the Domain Entity, persistence row, and API response by ownership.
2. Write mappers from row to Domain and from Domain/Application output to API response.
3. Specify how `ARCHIVED`, invalid dates, and null fields are handled.
4. Write a test proving `payment_metadata` does not appear in Domain/API.
5. Write a test verifying timestamps preserve the exact instant after conversion.
6. Estimate which mappers need maintenance when the database schema changes while the API stays unchanged.
7. Propose cases where types can be shared to reduce boilerplate.
8. Explain how to keep API v1 compatible when releasing v2.

**Self-assessment hint:** renaming a database column does not force Domain/API changes; adding persistence fields does not leak data; unknown statuses are not silently turned into valid ones. Each mapper has a specific owner, contract, and tests.

## 13. Summary

Dedicated models per boundary are valuable when sides differ in semantics, security, lifecycle, ownership, or rate of change. Mappers provide clear translation points so the database, Domain, Application, and API can evolve more independently, though they increase boilerplate, tests, and synchronization work.

Separate models for explainable reasons, place mappers in boundary-owning adapters, and validate against invalid data and disallowed fields crossing boundaries. When two models genuinely share the same meaning and lifecycle, sharing can be the simpler option. The goal is to preserve the Dependency Rule and limit change scope at a reasonable maintenance cost.
