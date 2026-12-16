# Evolving API Versions Without Forcing Changes to the Business Model

## 1. Changing the API contract does not mean changing business policy

A learning system publishes an API for its website, mobile apps, and partners. Over time, the product team wants to rename fields, group data more clearly, and add details for a new UI. These changes can **break clients relying on the old JSON** even though the underlying business action is still simply “view learning progress”.

A tightly coupled approach is to edit the `LearningProgress` entity into `LearningProgressV2`, add `if (apiVersion === "v1")` inside the use case, or force the repository to return the exact JSON shape of the endpoint. Then an API change drags the core along with it, defeating the goal of **Clean Architecture**: separating business policy from interfaces, databases, and frameworks according to the **Dependency Rule**.

Instead, distinguish:

- **Business model:** objects, values, invariants, and decisions in the domain.
- **Application contract:** use case commands/results, neutral to HTTP or UI.
- **API contract:** routes, request/response schemas, status codes, error codes, headers, data formats, and compatibility policy.
- **UI ViewModel:** colors, labels, formatting, layout, and user interactions.

When only the **wire representation or data organization** changes, API versions can share **the same use case and domain model** through separate adapters.

### Learning outcomes

After this lesson, learners can:

1. Classify API changes as transport contract changes versus business policy changes.
2. Implement two API versions on top of one use case without letting the core import versioned HTTP/JSON types.
3. Distinguish backward-compatible changes, contract-breaking changes, and semantic-breaking changes even when schemas look unchanged.
4. Build a controlled rollout path with parallel serving, client migration, and retirement of older versions.
5. Test mapping, authorization, error contracts, consumer compatibility, and UI adapters.

## 2. An API is a boundary, not a domain model

~~~mermaid
flowchart LR
  Mobile["Mobile client v1"] --> Route1["HTTP v1 controller"]
  Web["Web client v2"] --> Route2["HTTP v2 controller"]
  Route1 --> Mapper1["V1 response mapper"]
  Route2 --> Mapper2["V2 response mapper"]
  Route1 --> UC["GetLearningProgress use case"]
  Route2 --> UC
  UC --> Policy["Domain policy"]
  UC --> Port["ProgressReader port"]
  SQL["SQL adapter"] -.->|"implements"| Port
  SQL --> DB[("Database")]
~~~

**Runtime call flow:** client → controller → use case → gateway adapter; results return through each version’s mapper. **Source dependency direction:** controllers/mappers import application types; the SQL adapter implements the core’s port; the core never imports frameworks, routes, OpenAPI schemas, or v1/v2 DTOs.

In this architecture, `GET /api/v1/...` and `GET /api/v2/...` are **two communication contracts**, not automatically two business systems. The composition root can instantiate the same use case once and wire it into both controllers.

| Component | What does it decide? | Example |
| --- | --- | --- |
| **Domain policy** | Whether progress is valid and whether it is completed | `0 <= completedLessons <= totalLessons` |
| **Application use case** | Fetch progress for the right learner, return business result | `GetLearningProgress.execute(command)` |
| **HTTP v1 adapter** | Legacy JSON structure and legacy error envelope | `completed`, `total`, `finished` |
| **HTTP v2 adapter** | Object-grouped JSON and new field names | `lessons.completed`, `phase` |
| **UI adapter** | Labels, layout, i18n, and display states | “In progress”, progress bar |
| **Composition root** | Bind routes to the right controllers/use cases | `/v1` and `/v2` |

**Boundaries follow contract ownership.** The domain should not carry names like `finishedV1` or `progressJsonV2` just to satisfy two clients.

## 3. Running example: learning progress API

A learner views their own progress in course `CLEAN-101`. Source data:

- Total lessons: 8.
- Completed lessons: 7.
- Status: not started, in progress, or completed.

API v1 already used by mobile apps:

~~~http
GET /api/v1/me/courses/CLEAN-101/progress
Authorization: Bearer <token>
~~~

~~~json
{
  "course_id": "CLEAN-101",
  "completed": 7,
  "total": 8,
  "finished": false
}
~~~

The new UI team wants a clearer response structure adding `remaining` and granular status. API v2:

~~~http
GET /api/v2/me/courses/CLEAN-101/progress
Authorization: Bearer <token>
~~~

~~~json
{
  "course": { "id": "CLEAN-101" },
  "lessons": {
    "completed": 7,
    "total": 8,
    "remaining": 1
  },
  "phase": "in_progress"
}
~~~

**The business rule did not change.** The same 7/8 progress produces two representations:

- V1 prioritizes `finished: boolean` relied on by older clients.
- V2 lets the UI display “not started”, “in progress”, or “completed” without inferring it from multiple fields.

V1 is not deleted, nor is `finished` renamed to `phase` on the old endpoint. **Renaming or restructuring fields is a breaking change for consumers on the older contract.**

### 3.1. Business bounds to keep the example clear

In this example, a valid course has at least one lesson, and `completedLessons` is an integer from `0` to `totalLessons`. When `0`, the phase is `not_started`; when equal to total, `completed`; otherwise `in_progress`.

This is an **illustrative domain rule**. If a real product supports zero-lesson courses, optional modules, exempted lessons, or certificate criteria independent of completed lesson count, model those rules explicitly rather than hiding new policy inside a v2 mapper.

## 4. The core maintains one policy and one use case

### 4.1. Models and policy functions contain no API field names

Illustrative file `src/core/learning-progress.ts`:

~~~ts
export type ProgressRecord = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
}>;

export type ProgressPhase =
  | "not_started"
  | "in_progress"
  | "completed";

// Snapshot at the application boundary, not an HTTP response.
export type ProgressSummary = Readonly<{
  courseId: string;
  completedLessons: number;
  totalLessons: number;
  remainingLessons: number;
  phase: ProgressPhase;
}>;

export class InvalidProgressError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function summarizeProgress(
  record: ProgressRecord,
): ProgressSummary {
  if (
    !record.courseId.trim() ||
    !record.learnerId.trim() ||
    !Number.isSafeInteger(record.totalLessons) ||
    record.totalLessons < 1 ||
    !Number.isSafeInteger(record.completedLessons) ||
    record.completedLessons < 0 ||
    record.completedLessons > record.totalLessons
  ) {
    throw new InvalidProgressError("INVALID_PROGRESS_STATE");
  }

  const { completedLessons, totalLessons } = record;
  const phase: ProgressPhase = completedLessons === 0
    ? "not_started"
    : completedLessons === totalLessons
      ? "completed"
      : "in_progress";

  return {
    courseId: record.courseId,
    completedLessons,
    totalLessons,
    remainingLessons: totalLessons - completedLessons,
    phase,
  };
}
~~~

This function knows nothing about v1/v2 JSON responses. It can be tested independently and reused for HTTP, CLI, or workers. `ProgressSummary` is an **application output model** that can remain stable even as the external API evolves across multiple versions.

### 4.2. Input port and gateway port

Illustrative file `src/core/get-learning-progress.ts`:

~~~ts
import {
  InvalidProgressError,
  summarizeProgress,
  type ProgressRecord,
  type ProgressSummary,
} from "./learning-progress";

export type GetProgressCommand = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export type GetProgressResult =
  | Readonly<{ kind: "found"; progress: ProgressSummary }>
  | Readonly<{ kind: "not_found" }>;

export interface GetProgressInputPort {
  execute(command: GetProgressCommand): Promise<GetProgressResult>;
}

export interface ProgressReader {
  findForLearner(
    courseId: string,
    learnerId: string,
  ): Promise<ProgressRecord | null>;
}

export class GetLearningProgress implements GetProgressInputPort {
  constructor(private readonly reader: ProgressReader) {}

  async execute(command: GetProgressCommand): Promise<GetProgressResult> {
    if (!command.courseId.trim() || !command.learnerId.trim()) {
      throw new InvalidProgressError("INVALID_PROGRESS_COMMAND");
    }

    const record = await this.reader.findForLearner(
      command.courseId,
      command.learnerId,
    );
    if (!record) return { kind: "not_found" };

    if (
      record.courseId !== command.courseId ||
      record.learnerId !== command.learnerId
    ) {
      throw new InvalidProgressError("MISMATCHED_PROGRESS_IDENTITY");
    }

    return {
      kind: "found",
      progress: summarizeProgress(record),
    };
  }
}
~~~

Points to note:

- `GetLearningProgress` does not accept `apiVersion`; the same use case serves both v1 and v2.
- `learnerId` must come from a trusted principal in the inbound adapter, never from a self-asserted client body.
- `ProgressReader` is a core-owned port; the SQL adapter must query by **both course and learner** so it never returns another user’s data.
- `not_found` only means no progress visible to the user exists. A database timeout must surface as a separate infrastructure error, not `not_found`.
- Catching inconsistent data is a protective duty of the core and adapters; never let a mapper silently alter completed lesson counts into a different value.

## 5. Both response contracts live in the HTTP adapter

Illustrative file `src/adapters/http/progress-contracts.ts`:

~~~ts
import type { ProgressSummary } from
  "../../core/learning-progress";

export type ProgressV1Response = Readonly<{
  course_id: string;
  completed: number;
  total: number;
  finished: boolean;
}>;

export type ProgressV2Response = Readonly<{
  course: Readonly<{ id: string }>;
  lessons: Readonly<{
    completed: number;
    total: number;
    remaining: number;
  }>;
  phase: "not_started" | "in_progress" | "completed";
}>;

export function toProgressV1(
  progress: ProgressSummary,
): ProgressV1Response {
  return {
    course_id: progress.courseId,
    completed: progress.completedLessons,
    total: progress.totalLessons,
    finished: progress.phase === "completed",
  };
}

export function toProgressV2(
  progress: ProgressSummary,
): ProgressV2Response {
  return {
    course: { id: progress.courseId },
    lessons: {
      completed: progress.completedLessons,
      total: progress.totalLessons,
      remaining: progress.remainingLessons,
    },
    phase: progress.phase,
  };
}
~~~

**The only place aware of v1/v2 field names is the outer adapter.** Turning `finished` into `phase` or grouping `lessons` requires zero edits to `summarizeProgress` or `GetLearningProgress`. Legacy clients can stay on v1 while new clients adopt v2.

Mappers may change names and structure, but **must not redefine policy**. For instance, changing the completion rule to “80% of lessons” inside `toProgressV2` would give two clients conflicting business conclusions for the same course. If the real policy changes, update the core policy based on business requirements—do not hide it inside a version mapper.

## 6. HTTP controller selects contract, not policy

Illustrative file `src/adapters/http/progress-controller.ts`:

~~~ts
import type { GetProgressInputPort } from
  "../../core/get-learning-progress";
import {
  toProgressV1,
  toProgressV2,
} from "./progress-contracts";

export type ApiVersion = "v1" | "v2";

export type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
  principal?: Readonly<{ learnerId: string }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function errorResponse(
  version: ApiVersion,
  status: number,
  code: string,
): HttpResponse {
  return version === "v1"
    ? { status, body: { error: code } }
    : { status, body: { error: { code } } };
}

export class ProgressController {
  constructor(
    private readonly useCase: GetProgressInputPort,
    private readonly version: ApiVersion,
  ) {}

  async handle(req: HttpRequest): Promise<HttpResponse> {
    const learnerId = req.principal?.learnerId.trim();
    if (!learnerId) {
      return errorResponse(this.version, 401, "UNAUTHENTICATED");
    }

    if (typeof req.params.courseId !== "string") {
      return errorResponse(this.version, 400, "INVALID_COURSE_ID");
    }
    const courseId = req.params.courseId.trim();
    if (!courseId) {
      return errorResponse(this.version, 400, "INVALID_COURSE_ID");
    }

    const result = await this.useCase.execute({ courseId, learnerId });
    if (result.kind === "not_found") {
      return errorResponse(this.version, 404, "PROGRESS_NOT_FOUND");
    }

    return {
      status: 200,
      body: this.version === "v1"
        ? toProgressV1(result.progress)
        : toProgressV2(result.progress),
    };
  }
}
~~~

Choices like `400`, `401`, `404`, and the error envelope are **HTTP contracts** in this example. The core only has `found`/`not_found`. Never catch all exceptions and return `404`: if `ProgressReader` loses its database connection, the HTTP-boundary error-handling middleware must log safely and return an appropriate server error.

A project may create separate `ProgressV1Controller` and `ProgressV2Controller` classes if request/response protocols diverge significantly. This example uses **one controller whose version is fixed at wiring time**, without passing version into the use case. When divergence grows, splitting controllers still does not force splitting business policy.

### 6.1. Composition root wires the same input port to two routes

Illustrative file `src/bootstrap/progress-routes.ts`:

~~~ts
import { GetLearningProgress } from "../core/get-learning-progress";
import { SqlProgressReader } from "../adapters/sql-progress-reader";
import { ProgressController } from "../adapters/http/progress-controller";

export function buildProgressRoutes(db: ProgressDbClient) {
  const reader = new SqlProgressReader(db);
  const useCase = new GetLearningProgress(reader);

  return {
    v1: new ProgressController(useCase, "v1"),
    v2: new ProgressController(useCase, "v2"),
  };
}

// HTTP framework router in the outer layer:
// GET /api/v1/me/courses/:courseId/progress → routes.v1.handle(req)
// GET /api/v2/me/courses/:courseId/progress → routes.v2.handle(req)
~~~

`ProgressDbClient` and `SqlProgressReader` are concrete outer-layer infrastructure contracts/implementations assumed to exist. The wiring snippet illustrates the dependency graph rather than a standalone compilable project. The SQL adapter must filter by both `courseId` and `learnerId`, not rely solely on controller or UI filtering:

~~~sql
SELECT course_id, learner_id, completed_lessons, total_lessons
FROM learning_progress
WHERE course_id = :course_id
  AND learner_id = :learner_id;
~~~

`:course_id` and `:learner_id` must be passed as bound parameters per the real driver, never string-concatenated from the request. The query illustrates the retrieval contract and does not replace authorization checks in the use case/infrastructure when a system has multiple organizations or access roles.

## 7. How are API versions identified?

There is no single versioning scheme suited to every API. Choose a convention that can be documented and operated consistently.

| Strategy | Illustrative example | Pros | Considerations |
| --- | --- | --- | --- |
| **URI path** | `/api/v1/... `, `/api/v2/...` | Clear when debugging; routes and caches easily distinguished | URLs change across versions |
| **Media type negotiation** | `Accept: application/vnd.learning.progress.v2+json` | Preserves resource URI, describes representation | Clients/proxies/caches must handle `Accept` and `Vary` properly |
| **Custom version header** | `API-Version: 2` | Path stays unchanged | Must align with gateway/cache, logging, and tooling |
| **Additive changes without splitting version** | Keep v1, add optional fields | Fewer parallel endpoints | Safe only when truly compatible with consumers |

In this lesson we choose **URI versioning** because the two JSON shapes differ and mobile apps update asynchronously.

**API version is not the same as application, database schema, or domain version.** A single deployment can serve both v1 and v2. Conversely, v1 itself can be patched many times while keeping its contract compatible.

### 7.1. Do not attach versions to entities

~~~ts
// Avoid putting transport choices into the domain:
class LearningProgress {
  toApiV1Json() { /* ... */ }
  toApiV2Json() { /* ... */ }
}
~~~

Domain entities are responsible for protecting policies and invariants, not deciding HTTP media types or JSON fields. Functions `toProgressV1` and `toProgressV2` live in the adapter so clients can evolve independently.

## 8. Compatibility: schema changes vs. semantic changes

**Backward compatibility** here means consumers operating on the older contract continue to receive and process responses correctly when the provider changes. Evaluation must consider both **schema and semantics**, not merely whether JSON parses.

| Change | Risk to older consumers | Reason |
| --- | --- | --- |
| Add optional response field | Usually low, not guaranteed | Some clients use strict decoding and reject unknown fields |
| Remove/rename `finished` | High, **breaking** | Older clients still read that field |
| Change `finished: boolean` to `phase: string` | **Breaking** | Changes name, type, and value domain |
| Change `completed` from number to string | **Breaking** | Clients have type checks, arithmetic, and serialization logic |
| Keep field name but change meaning or unit | **Semantically breaking** | Clients display/compute wrong values despite parsing cleanly |
| Add a new `phase` enum value | Potentially breaking | Clients may use exhaustive switch statements |
| Change `null` to omitted field | Potentially breaking | `null`, `undefined`, and absent can carry distinct meanings |
| Add required request field | Usually breaking | Older clients do not send it |
| Change status/error code or retry semantics | Potentially breaking | Clients have hardcoded UI, retry, or error branches |
| Change pagination/sort/cursor behavior | Potentially breaking | Clients may miss or duplicate items across pages |

Some changes that leave schemas untouched can still break clients: changing default sort order, removing the 404/403 distinction, altering rate-limiting behavior, or dropping support for a previously accepted input format. Therefore, **a contract includes observable behavior**, not just TypeScript interfaces.

### 8.1. When does a change force editing the business model?

You do not need to edit the core when only:

- Renaming transport fields, grouping objects, or converting camelCase ↔ snake_case.
- Translating UI labels or adjusting layout.
- Adding a new endpoint/route for the same output.
- Changing the JSON error envelope in the adapter while preserving error semantics.

Consider modifying the core when requirements change **rules or facts the use case genuinely needs**, such as:

- A course becomes completed when exceeding a new percentage threshold.
- Lesson exemptions or weighted lesson scoring are introduced.
- Managers gain permission to view progress under a new business role.
- A new task requires computing “certificate eligible or not” under a dedicated policy.

If only v2 wants **new business content**, do not compute it inside the mapper just to pretend the core stays unchanged. Create a new use case or extend the application model cleanly per the requirement.

## 9. UI and client adapters also need clear boundaries

Clients should not treat a JSON response as an arbitrarily mutable business entity. The frontend typically has its own **API client/transport adapter** and **ViewModel**:

~~~mermaid
flowchart LR
  API["V2 JSON response"] --> Client["API client / decoder"]
  Client --> VM["ProgressViewModel"]
  VM --> UI["React / mobile / CLI view"]
  UI --> User["Learner"]
~~~

The client adapter can validate the received payload shape, map fields into a stable ViewModel, and decide presentation. For example, in a web client consuming v2:

~~~ts
import type { ProgressV2Response } from
  "./generated-api-types";

type ProgressViewModel = Readonly<{
  heading: string;
  subtitle: string;
  isFinished: boolean;
}>;

function toProgressViewModel(
  data: ProgressV2Response,
  locale: "vi" | "en",
): ProgressViewModel {
  const labels = {
    vi: { done: "Hoàn thành", active: "Đang học", new: "Chưa bắt đầu" },
    en: { done: "Completed", active: "In progress", new: "Not started" },
  }[locale];

  const subtitle = data.phase === "completed"
    ? labels.done
    : data.phase === "not_started"
      ? labels.new
      : labels.active;

  return {
    heading: locale === "vi" ? "Tiến độ khóa học" : "Course progress",
    subtitle,
    isFinished: data.phase === "completed",
  };
}
~~~

This is a **presentation decision**: translating business status into user-facing labels. The UI must not redefine 7/8 lessons as `completed` just to render a green badge. When migrating v1 → v2, the UI adapter/decoder can change while the server-side domain remains intact.

### 9.1. Frequently overlooked client-side issues

- Mobile apps update slowly; never assume all clients switch to v2 immediately after a server deployment.
- Browser caches, CDNs, proxies, and client-side caches must distinguish versions/contracts; avoid serving v1 JSON to a v2 decoder.
- Generated types from OpenAPI/GraphQL catch field-name mismatches at build time, yet **do not replace runtime validation** for network payloads.
- Localized labels, date/currency formatting, empty states, and accessibility belong to the UI; do not emit locale-hardcoded text from the domain.
- The UI needs explicit branches for 401/404/5xx and loading states, never inferring “no progress” from every network error.

## 10. Security and errors must stay consistent across versions

Versioning must never create a bypass around authentication or authorization.

In the `/me` example, `learnerId` comes from the authenticated principal. Both v1 and v2 invoke `GetLearningProgress` with the `(courseId, learnerId)` pair. Neither endpoint accepts `learnerId` from a JSON body to read another user’s progress.

| Scenario | Core/application | V1 HTTP | V2 HTTP |
| --- | --- | --- | --- |
| Progress exists | `found` | 200 with V1 JSON | 200 with V2 JSON |
| No visible progress | `not_found` | 404, `{"error":"PROGRESS_NOT_FOUND"}` | 404, error object with code |
| Unauthenticated | Use case not called | 401, error string | 401, error object |
| Missing course ID | Use case not called | 400, error string | 400, error object |
| Database timeout | Infrastructure error | 5xx via shared handler | 5xx via shared handler |

When error envelopes differ across versions, **stable error codes and error semantics** should remain consistent or be clearly documented in migration guides. Never expose stack traces, SQL, other learners’ course details, or sensitive data in any version.

**Note:** collapsing nonexistent and unauthorized into `404` can be a deliberate security choice to prevent resource enumeration; if an API requires `403` by policy, model and document it clearly rather than changing it arbitrarily in v2 alone.

## 11. Releasing new versions through a clear lifecycle

A breaking change needs a rollout and end-of-support plan, rather than adding `/v2` and leaving v1 around forever without an owner.

### Phase A — Expand

1. Keep v1 responses, statuses, and error contracts unchanged.
2. Add v2 schemas/mappers/controllers and documentation with request/response examples.
3. Test both versions against the same business snapshot.
4. Deploy the server supporting both v1 and v2 **before** releasing clients that understand only v2.

### Phase B — Migrate

1. Roll out v2 web/mobile clients incrementally with rollback capability.
2. Monitor request volume by API version, client/app version, error rates, and decode errors.
3. Check external consumers, older mobile app builds, and scheduled background jobs.
4. Maintain v1 contract tests for as long as v1 remains supported.
5. Publish migration notes: old/new field names, types and semantics, error envelopes, and items needing re-verification.

### Phase C — Deprecate and retire

1. Announce v1 as **deprecated** once a migration path to v2 is ready.
2. Publish a sunset date and contact channels in line with your committed compatibility policy.
3. Verify via telemetry and consumer outreach; zero requests over a short window **does not guarantee** no consumers remain.
4. Only after all criteria are met, remove v1 routes/mappers/schemas/tests under change management.

~~~mermaid
flowchart LR
  Old["V1 only serving"] --> Expand["V1 + V2 active"]
  Expand --> Migrate["Clients migrate in waves"]
  Migrate --> Deprecate["Announce v1 deprecated"]
  Deprecate --> Retire["Retire v1 per commitment"]
~~~

There is no single mandatory timeline for every product. For mobile apps, B2B consumers, or offline integrations, migration windows are often longer than for team-owned web clients.

### 11.1. What should be observed?

| Signal | Purpose |
| --- | --- |
| Traffic by v1/v2 and client version | Identify who still depends on the old contract |
| Client-side decode and validation errors | Catch schema-breaking mistakes |
| 4xx/5xx rates per version | Spot mapping bugs or auth divergence |
| p95 latency / payload size | Check whether v2 introduces unexpected overhead |
| Contract tests and integration tests | Protect semantics during adapter refactoring |
| Inventory of remaining v1 consumers | Make evidence-based sunset decisions |

Never log bearer tokens, sensitive identifiers, or full progress bodies. Use version-tagged metrics with bounded cardinality.

## 12. Tests separate policy from API contracts

The examples below use **Vitest** in an appropriately configured TypeScript project. The goal is to show testing separated into three layers: policy/use case, contract mappers, and HTTP adapters.

### 12.1. Domain and use case have a single test suite

Illustrative file `test/get-learning-progress.test.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  GetLearningProgress,
  type ProgressReader,
} from "../src/core/get-learning-progress";
import {
  summarizeProgress,
  type ProgressRecord,
} from "../src/core/learning-progress";

const record: ProgressRecord = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
  completedLessons: 7,
  totalLessons: 8,
};

describe("core progress policy", () => {
  it("computes phase and remaining lessons consistently", () => {
    expect(summarizeProgress(record)).toEqual({
      courseId: "CLEAN-101",
      completedLessons: 7,
      totalLessons: 8,
      remainingLessons: 1,
      phase: "in_progress",
    });
  });

  it("rejects completed lessons exceeding total lessons", () => {
    expect(() => summarizeProgress({
      ...record,
      completedLessons: 9,
    })).toThrow("INVALID_PROGRESS_STATE");
  });

  it("queries the right learner without knowing API version", async () => {
    const reader: ProgressReader = {
      async findForLearner(courseId, learnerId) {
        if (courseId !== record.courseId || learnerId !== record.learnerId) {
          return null;
        }
        return record;
      },
    };
    const useCase = new GetLearningProgress(reader);

    await expect(useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    })).resolves.toEqual({
      kind: "found",
      progress: summarizeProgress(record),
    });
  });
});
~~~

You do not need `progressV1Test` and `progressV2Test` for the same domain rule. One shared policy suite protects both interfaces.

### 12.2. Contract tests lock down both representations

Illustrative file `test/progress-contracts.test.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  toProgressV1,
  toProgressV2,
} from "../src/adapters/http/progress-contracts";
import type { ProgressSummary } from "../src/core/learning-progress";

const summary: ProgressSummary = {
  courseId: "CLEAN-101",
  completedLessons: 7,
  totalLessons: 8,
  remainingLessons: 1,
  phase: "in_progress",
};

describe("published progress contracts", () => {
  it("preserves exact v1 shape for legacy mobile clients", () => {
    expect(toProgressV1(summary)).toEqual({
      course_id: "CLEAN-101",
      completed: 7,
      total: 8,
      finished: false,
    });
  });

  it("returns v2 with phase and remaining lessons", () => {
    expect(toProgressV2(summary)).toEqual({
      course: { id: "CLEAN-101" },
      lessons: { completed: 7, total: 8, remaining: 1 },
      phase: "in_progress",
    });
  });

  it("keeps finished=true on v1 when completed", () => {
    expect(toProgressV1({
      ...summary,
      completedLessons: 8,
      remainingLessons: 0,
      phase: "completed",
    }).finished).toBe(true);
  });

  it("both representations serialize cleanly to JSON", () => {
    expect(() => JSON.stringify(toProgressV1(summary))).not.toThrow();
    expect(() => JSON.stringify(toProgressV2(summary))).not.toThrow();
  });
});
~~~

Comparing objects with `toEqual` catches **missing, extra, or renamed fields** in mappers. However, provider-written tests alone do not prove every client decodes properly. For public contracts, combine schema validation, real HTTP integration tests, and **consumer-driven contract tests** or tests against released SDKs/clients.

### 12.3. Controller tests protect permissions and error semantics

Illustrative file `test/progress-controller.test.ts`:

~~~ts
import { describe, expect, it, vi } from "vitest";
import { ProgressController } from
  "../src/adapters/http/progress-controller";
import type { GetProgressInputPort } from
  "../src/core/get-learning-progress";

const command = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
};
const request = {
  params: { courseId: "CLEAN-101" },
  principal: { learnerId: "learner-7" },
};

describe("progress HTTP controllers", () => {
  it("v1 extracts learner ID from principal and preserves legacy shape", async () => {
    const execute = vi.fn(async () => ({
      kind: "found" as const,
      progress: {
        courseId: "CLEAN-101",
        completedLessons: 7,
        totalLessons: 8,
        remainingLessons: 1,
        phase: "in_progress" as const,
      },
    }));
    const useCase: GetProgressInputPort = { execute };
    const controller = new ProgressController(useCase, "v1");

    expect(await controller.handle(request)).toEqual({
      status: 200,
      body: {
        course_id: "CLEAN-101",
        completed: 7,
        total: 8,
        finished: false,
      },
    });
    expect(execute).toHaveBeenCalledWith(command);
  });

  it("does not invoke use case when unauthenticated", async () => {
    const execute = vi.fn();
    const controller = new ProgressController({ execute }, "v2");

    expect(await controller.handle({
      params: { courseId: "CLEAN-101" },
    })).toEqual({
      status: 401,
      body: { error: { code: "UNAUTHENTICATED" } },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("not_found uses different envelopes with the same meaning", async () => {
    const useCase: GetProgressInputPort = {
      async execute() { return { kind: "not_found" }; },
    };

    expect(await new ProgressController(useCase, "v1")
      .handle(request)).toEqual({
      status: 404,
      body: { error: "PROGRESS_NOT_FOUND" },
    });
    expect(await new ProgressController(useCase, "v2")
      .handle(request)).toEqual({
      status: 404,
      body: { error: { code: "PROGRESS_NOT_FOUND" } },
    });
  });
});
~~~

These tests do not replace tests for authentication middleware, SQL query filters, route wiring, caching, or real HTTP serialization. Those parts require **integration/end-to-end tests** at the adapter boundary.

## 13. Advanced scenarios when operating multiple API versions

### 13.1. A v2 endpoint needs new data while keeping old policy

If v2 needs `lastActivityAt` so the UI can display “Last activity”, you may need to add that fact to the query port/application output and v2 mapper, without **necessarily changing domain invariants**. Distinguish clearly:

- Adding read/display data: can extend projection/use case output.
- Adding a business decision: requires changing policy in the core.

Do not rush to create `LearningProgressV2` in the domain just because an API gains a new field. Conversely, do not let a mapper query the database itself to fill missing data without a clear contract; design an appropriate read query/port.

### 13.2. API versions and event versions are not the same

A system may have HTTP v1/v2 alongside a `LearningProgressChanged` message with its own schema. Do not couple event schemas to HTTP responses, because asynchronous consumers have different lifecycles, ordering, replay, and latency characteristics. Each contract needs its own owner and compatibility policy.

### 13.3. Frontend/backend synchronization gives no guarantee for external clients

Even when a team-owned website deploys alongside the backend, mobile apps, background jobs, or third parties do not update instantaneously. Version evaluation must be based on the **actual consumer inventory**, not just the latest frontend in the repository.

### 13.4. If the system already uses GraphQL

GraphQL generally favors **field-level schema evolution** and `@deprecated` directives over duplicating entire endpoints. Even so, changing field semantics, removing fields, or adding enum values still requires a compatibility plan. The boundary principle remains intact: resolvers/adapters translate requests/responses without forcing domain entities to know the GraphQL schema.

## 14. Common mistakes

| Mistake | Why is it harmful? | Improvement |
| --- | --- | --- |
| Putting `if (version === "v2")` in entities/use cases | Core depends on transport | Select mapper/controller by version in outer layer |
| Renaming a field directly in v1 | Older clients may break | Add v2 or verified compatible migration |
| Creating two v1/v2 domain policies just for different JSON | Duplicated logic and diverging results | Share core, separate transport DTOs |
| Returning ORM entities directly as HTTP JSON | Leaks persistence details and internal fields | Output model + allowlisted mapper |
| Assuming adding fields is always compatible | Strict clients may reject them | Consumer contract tests and decoder monitoring |
| Changing `finished` semantics without changing name/version | Clients misinterpret despite unchanged schema | Treat as a breaking semantic change |
| API v2 skips v1’s authorization | Leaks learner data | Share access policy and trusted principal |
| Returning `not_found` on database timeout | Disguises infrastructure outage as business outcome | Classify errors and use HTTP exception handler |
| Deleting v1 once the new web app runs | Mobile/legacy consumers still depend on it | Telemetry, deprecation schedule, and sunset |
| Testing only 200 responses, ignoring error responses | Clients fail on error paths | Test statuses, error codes, auth, and retry semantics |

## 15. Decision process and checklist

When asked to “release API v2”, ask in sequence:

1. **What changed?** Only field names/formats, new display data, or new business rules?
2. **Who uses v1?** Web, mobile, CLI, other backends, partners, or scheduled jobs?
3. **Are there breaking changes?** Examine requests, responses, enums, nulls, errors, pagination, ordering, and semantics.
4. **Does the core need to change?** If only representation changes, keep domain/use cases intact; if policy changes, place the change in the core.
5. **Which boundary owns the version?** HTTP mappers/controllers, OpenAPI schemas, and API clients in outer layers.
6. **Can v1 and v2 run in parallel?** Wire the same use case to both routes, separate mappers, and write contract tests.
7. **Are security and errors consistent?** Principal, authorization, resource visibility, 4xx/5xx, and sensitive data.
8. **How will clients migrate?** Deploy server first, migrate in cohorts, monitor with telemetry, and keep rollback ready.
9. **When can v1 be retired?** Have an owner, announcements, evidence of consumer migration, and clear support timelines.

### Review checklist

- Does the domain import HTTP types, UI frameworks, or DTOs named `V1/V2`?
- Do all versions invoke the same business policy when behavior is unchanged?
- Is the application’s output DTO protocol-neutral?
- Does v1 preserve its published shape, types, and semantics?
- Does v2 have an explicit mapper that avoids sneaking new rules into presentation?
- Do API clients handle all error branches and runtime schema validation?
- Do contract tests exist for both v1 and v2, HTTP integration, and key consumers?
- Do caching, logging, metrics, documentation, and support schedules distinguish versions?
- Is no client forced to upgrade simultaneously with the server without prior agreement?

### Application questions

1. API v1 returns `finished: false`; v2 wants to return `phase: "in_progress"`. Must the domain change?
2. A client uses a strict JSON decoder. Is adding an optional field to the v1 response always safe?
3. V2 needs to add the count of exempted lessons under a new policy. May the mapper compute it from JSON?
4. Why must `/api/v2/me/...` never read `learnerId` from a client-supplied body?
5. The v2 client is deployed to web, but 30% of mobile users still call v1. Can the v1 route be deleted immediately?
6. Both versions return status 404 with different error envelopes. What needs to be tested?

**Hints:** (1) No, if only representation changes; (2) No, consumers must be checked; (3) Policy and facts must be defined in the core; (4) Protects permissions and prevents impersonation; (5) Not yet—requires a support schedule and migration; (6) Status, error codes, shape, auth, and client behavior.

## 16. Conclusion

**API evolution is communication contract evolution**, not automatically business model evolution. When the requirement is only to change field names, JSON grouping, response envelopes, or UI presentation, keep policy in domain/use cases and build versioned mappers/controllers in the outer ring. A single input port can serve multiple API versions without violating the Dependency Rule.

When making breaking changes, protect v1 consumers through compatible contracts, tests, parallel serving, telemetry, and clear deprecation/sunset procedures. Modify the domain model only when **business meaning or invariants genuinely change**. This separation lets APIs and UIs upgrade independently, cuts policy duplication, and keeps a Clean Architecture system testable and refactorable as technology and interface needs evolve.
