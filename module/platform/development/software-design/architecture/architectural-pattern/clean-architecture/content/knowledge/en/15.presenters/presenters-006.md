# Choosing a Dedicated Presenter vs. Direct Mapping for Simple APIs

In **Clean Architecture**, a Presenter transforms a Use Case result into the shape a consumer needs: a JSON response for a REST API, data to render a screen, a table for a CLI, or a message for another channel. That responsibility matters, yet **not every endpoint requires a separate Presenter class**.

For a very simple API, an explicit mapping right inside the HTTP adapter can be clear enough, easy to test, and free of extra indirection. When the response contract grows more complex, multiple screens/channels share the same Use Case, or formatting and error handling acquire independent reasons to change, a **dedicated Presenter** isolates those changes from both the Controller and Application.

This lesson belongs to the **Presenter** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module applies Clean Architecture to separate Entities, Use Cases, boundaries, adapters, and the composition root from UI, databases, and frameworks under the **Dependency Rule**, making technologies easier to swap and dependencies easier to test. The specific topic of this lesson is **"Choosing a dedicated presenter vs. direct mapping for simple APIs"**; there are no additional scope notes.

**Key takeaway:** choose **the degree of Presenter separation based on responsibilities and reasons to change**, not on the number of classes shown in a textbook diagram. Either way, **the Use Case still returns an application result**, independent of HTTP responses, UI frameworks, or display formatting.

## 1. Two Valid Choices, One Unchanging Principle

The same API can be implemented in two ways.

**Approach A — Direct mapping in the adapter:**

~~~text
HTTP Request
  → Controller / Input Adapter
  → GetPublishedCourse Use Case
  → GetPublishedCourseResult
  → Small mapping function inside Controller / HTTP Adapter
  → HTTP Response DTO
~~~

**Approach B — Dedicated Presenter:**

~~~text
HTTP Request
  → Controller / Input Adapter
  → GetPublishedCourse Use Case
  → GetPublishedCourseResult
  → CourseHttpPresenter
  → HTTP Response DTO
~~~

Both approaches can be sound provided they guarantee:

1. The Use Case never imports `Request`, `Response`, HTTP statuses, JSON serializers, or concrete Presenters.
2. Outer layers know the Application-owned output type and convert it into outer-channel data.
3. Business logic—such as access permissions, allowed states, fee calculation, and domain invariants—is never moved into the Presenter.
4. Domain Entities or ORM objects are never returned directly to clients merely because they serialize.
5. There is explicit control over **which fields are exposed** in the response.

**"Direct mapping" does not mean skipping presentation responsibility.** It simply means that responsibility is simple enough to live near the Controller rather than in a separate Presenter module/class.

## 2. Distinguishing Output Model, Response DTO, and View Model Before Deciding

| Model | Typical Owner | Meaning | Example |
| --- | --- | --- | --- |
| **Use Case Output Model** | Application | Outcome meaningful to the application goal | `courseId`, `level: "BASIC"`, `publishedAtEpochMs` |
| **Response DTO** | HTTP/GraphQL/message adapter | Data contract published across a protocol | `id`, `level: "beginner"`, `publishedAt` ISO 8601 |
| **View Model** | Presenter / UI adapter | Data ready for a specific screen | `levelText: "Cơ bản"`, `publishedDateText`, `lessonCountLabel` |
| **Domain Model** | Domain | Object with identity, invariants, and behavior | `Course.isPublic()` |
| **ORM Model / Row** | Persistence adapter | Representation for querying and persistence | `publication_state`, `published_at_ms` |

These models may share some field names, yet their **reasons to change differ**:

- The API changes `publishedAt` to a different structure: Response DTO changes.
- The UI switches from Vietnamese to English: View Model or formatter changes.
- The policy for "which courses are public" changes: Domain/Application changes.
- The database switches from SQL to a document store: Persistence adapter changes.

A dedicated Presenter pays off when protecting distinct reasons to change. When outputs share identical semantics, serve only one consumer, and need no nontrivial formatting, **a pure mapping function in the adapter is completely acceptable**.

## 3. The Dependency Rule Does Not Demand a Presenter Class per Endpoint

~~~mermaid
flowchart TB
    CONTROLLER["HTTP Controller<br/>Input Adapter"] --> APP["GetPublishedCourse<br/>Use Case + Output Model"]
    APP --> DOMAIN["Course<br/>Domain Entity"]
    APP --> PORT["CourseReader<br/>Output Port"]
    DB["Persistence Adapter"] --> PORT
    DB --> DOMAIN
    PRESENT["HTTP Presenter<br/>or direct mapping"] --> APP
    CONTROLLER --> PRESENT
    ROOT["Composition Root"] --> CONTROLLER
    ROOT --> DB
    ROOT --> APP
~~~

**Arrows indicate source-code dependencies.** When the Use Case invokes the Repository port at runtime, the outer implementation executes the query; that does not change import direction.

What to avoid:

~~~typescript
// ANTI-PATTERN: Use Case knows about HTTP response.
export class GetPublishedCourse {
  async execute(input: Input): Promise<Express.Response> {
    // ...
  }
}
~~~

or:

~~~typescript
// ANTI-PATTERN: Application imports a concrete Presenter.
import { CourseHttpPresenter } from "../adapters/http/CourseHttpPresenter";
~~~

The right way: **the Use Case emits a neutral Result/Output**. The Controller can map the result itself or delegate to an outer-ring Presenter. If an Application-owned Output Boundary interface is used, the Presenter implementation still lives outside (see Section 16).

**The deciding principle is dependency placement, not file names.** A `toCourseResponseDto()` function placed in the HTTP adapter is still a presentation step even when no `CoursePresenter` class exists.

## 4. When Is Direct Mapping a Good Choice?

An API generally fits direct mapping when it has most of these traits:

- **A single output channel**, such as one REST endpoint.
- Few output fields with straightforward, stable structure.
- Little or no formatting variation; no complex locale, time zone, or view-specific labels.
- Only a few distinguishable outcome branches, such as `FOUND / NOT_FOUND / INVALID_INPUT`.
- No multiple API versions or consumers with differing contracts.
- The Controller remains short and readable without scattering responsibilities.
- The conversion logic is not duplicated across multiple endpoints.

For example, `GET /courses/:courseId` returns only ID, title, level, lesson count, and publication timestamp. The Controller can call the Use Case and construct a JSON object with **explicitly** selected fields.

**Do not equate "simple" with field count alone.** Two semantically tricky fields like `amount` and `currency` can still warrant a dedicated converter/formatter. Conversely, 12 plain fields may map cleanly inline if there are no variants.

## 5. When Does a Dedicated Presenter Start Adding Value?

Consider an independent Presenter if one or more of these signals appear:

1. **Multiple output shapes**: REST, GraphQL, web View Model, mobile BFF, or CLI.
2. **Substantial formatting**: currency units, time zones, locales, accessibility labels, decimals, and precision.
3. **Many outcome branches**: partial success, pending, completed, rejected, conflict, indeterminate outcome.
4. **API versioning**: v1/v2 with different field names and enums requiring contract tests.
5. **Sensitive data or visibility policies**: requires output allowlisting and contract-level exposure checks.
6. **Duplication across Controllers**: the same Output Model is mapped identically in several places.
7. **Controller readability degrades**: input parsing, Use Case invocation, output mapping, money/date formatting, and error handling get tangled in one function.
8. **UI/API team changes independently of the Domain team**: separation isolates reviews and tests.
9. **Frequent UI churn**: labels, tones, placeholders, and per-screen progress formats must not bleed into Application.
10. **Need to test presentation in isolation** without booting an HTTP server or running the Use Case.

A dedicated Presenter can simply be **a pure function** `presentCourse(result)`. You do not need a class, dependency injection, or an interface every time you return an object.

## 6. Decision Table: Choose by Cost of Change

| Scenario | Sensible Starting Choice | When to Consider Extracting |
| --- | --- | --- |
| Health check returning `{ healthy: true }` | Direct mapping or shared plain type | When endpoint needs versioning or multiple shapes |
| GET public Course, 5 fields | Direct mapping with field allowlist | When adding multiple consumers/formatters |
| POST create Enrollment, returning ID | Direct mapping + clear status code | When errors/workflows, versions, or responses grow complex |
| GET localized tuition breakdown | Dedicated Presenter or clear formatter module | Immediately when money/time zones/permissions are nontrivial |
| Dashboard page with labels, badges, accessibility | Dedicated View Presenter | Usually from the start if UI states are rich |
| REST v1/v2 sharing one Use Case | Versioned Presenters/mappers | When versioned contracts genuinely diverge |
| CLI and HTTP serving the same application output | Channel-specific adapters/presenters | When channels format differently |
| API returning multiple ORM relations directly | **Must separate domain/output from ORM**; mapping style by complexity | Never return ORM entities directly, even on simple endpoints |

This table is not a rigid mandate. **The goal is to minimize coupling and total cost of change**, not maximize class count.

## 7. Running Example: API to View a Published Course

Suppose the learning platform has an endpoint:

~~~http
GET /courses/course-42
Accept: application/json
~~~

API v1 contract:

~~~json
{
  "id": "course-42",
  "title": "Clean Architecture",
  "level": "beginner",
  "lessons": { "total": 8 },
  "publishedAt": "2026-01-01T00:00:00.000Z"
}
~~~

Illustrative rules:

- Only courses in the `PUBLISHED` state may appear in the public API.
- A published course must have at least one lesson and a valid publication timestamp.
- The Use Case returns neutral data, never JSON field names or HTTP statuses.
- The Presenter/controller translates `level: "BASIC"` into the public code `"beginner"`.
- ORM and database schemas must never leak into the output.
- When a course does not exist or is unpublished, consumers receive a contracted not-found outcome without knowing the internal reason.

Flow diagram:

~~~mermaid
sequenceDiagram
    participant Client
    participant HTTP as Controller
    participant UC as GetPublishedCourse
    participant Repo as CourseReader port
    participant Adapter as Persistence Adapter
    participant Domain as Course Entity
    Client->>HTTP: GET /courses/course-42
    HTTP->>UC: execute({courseId})
    UC->>Repo: findById(courseId)
    Repo->>Adapter: runtime dispatch
    Adapter-->>UC: Course or null
    UC->>Domain: publicSummary()
    Domain-->>UC: Summary or null
    UC-->>HTTP: GetPublishedCourseResult
    HTTP->>HTTP: Direct map or call Presenter
    HTTP-->>Client: JSON response
~~~

In the diagram, calling the adapter through the port illustrates runtime dispatch; in source code, the Repository port is owned by the inside and imported by the adapter to implement it.

## 8. Domain Model: Invariants Do Not Belong to the Presenter

~~~typescript
// domain/Course.ts
export type CourseLevel =
  | "BASIC"
  | "INTERMEDIATE"
  | "ADVANCED";

export type CourseStatus = "DRAFT" | "PUBLISHED";

export type PublicCourseSummary = Readonly<{
  id: string;
  title: string;
  level: CourseLevel;
  lessonCount: number;
  publishedAtEpochMs: number;
}>;

export class Course {
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly title: string,
    readonly level: CourseLevel,
    private readonly status: CourseStatus,
    lessonIds: readonly string[],
    private readonly publishedAtEpochMs: number | null
  ) {
    if (![id, title].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_COURSE_ID_OR_TITLE");
    }

    if (!["BASIC", "INTERMEDIATE", "ADVANCED"].includes(level)) {
      throw new Error("INVALID_COURSE_LEVEL");
    }

    if (status !== "DRAFT" && status !== "PUBLISHED") {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (lessonIds.some(
      lessonId => typeof lessonId !== "string" ||
                  lessonId.trim().length === 0
    ) || new Set(lessonIds).size !== lessonIds.length) {
      throw new Error("INVALID_LESSON_IDS");
    }

    if (status === "PUBLISHED" &&
        (lessonIds.length === 0 ||
         publishedAtEpochMs === null)) {
      throw new Error("INVALID_PUBLISHED_COURSE");
    }

    if (publishedAtEpochMs !== null &&
        (!Number.isSafeInteger(publishedAtEpochMs) ||
         publishedAtEpochMs < 0)) {
      throw new Error("INVALID_PUBLICATION_TIME");
    }

    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicSummary(): PublicCourseSummary | null {
    if (this.status !== "PUBLISHED" ||
        this.publishedAtEpochMs === null) {
      return null;
    }

    return Object.freeze({
      id: this.id,
      title: this.title,
      level: this.level,
      lessonCount: this.#lessonIds.length,
      publishedAtEpochMs: this.publishedAtEpochMs
    });
  }
}
~~~

This is an **illustrative** Domain Entity, with enough state and behavior to separate publication policy from response formatting. The rule that a `PUBLISHED` Course must have at least one lesson is specific to this example; a real system needs domain-appropriate invariants.

`Course` has no `toHttpJson()`, `toResponseDto()`, or `formatLevelLabel()` methods. If the API later renames `id` to `courseId`, **the Domain does not have to change**.

## 9. Application Input and Output: Neutral Toward HTTP

~~~typescript
// application/GetPublishedCourse.ts
import { Course, CourseLevel } from "../domain/Course";

export type GetPublishedCourseInput = Readonly<{
  courseId: string;
}>;

export type PublishedCourseOutput = Readonly<{
  courseId: string;
  title: string;
  level: CourseLevel;
  lessonCount: number;
  publishedAtEpochMs: number;
}>;

export type GetPublishedCourseResult =
  | Readonly<{
      kind: "FOUND";
      output: PublishedCourseOutput;
    }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export class GetPublishedCourse {
  constructor(private readonly courses: CourseReader) {}

  async execute(
    input: GetPublishedCourseInput
  ): Promise<GetPublishedCourseResult> {
    if (typeof input.courseId !== "string" ||
        !input.courseId.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    const course = await this.courses.findById(
      input.courseId.trim()
    );

    if (course === null) {
      return { kind: "NOT_FOUND" };
    }

    const summary = course.publicSummary();
    if (summary === null) {
      // Do not disclose that an unpublished course exists.
      return { kind: "NOT_FOUND" };
    }

    return {
      kind: "FOUND",
      output: {
        courseId: summary.id,
        title: summary.title,
        level: summary.level,
        lessonCount: summary.lessonCount,
        publishedAtEpochMs: summary.publishedAtEpochMs
      }
    };
  }
}
~~~

**What the Use Case decides:** both missing courses and unpublished courses yield `NOT_FOUND`; the fields in `output` are exactly what the operation permits exposing.

**What the Use Case does not decide:** HTTP `200`/`404`/`400`, public field names `id` and `publishedAt`, ISO 8601 formatting, or `"Cơ bản"` labels. Those belong to the adapter/Presenter.

**Why use an Entity in this example?** To emphasize that publication eligibility is a domain policy. For high-throughput read-only queries, Application can define a read port returning a **contract-filtered projection** instead of always loading the full Aggregate. Neither changes the rules governing where the Presenter lives.

## 10. Option A: Direct Mapping in the HTTP Controller

For a small v1 endpoint, we can transform the result right inside the HTTP adapter.

~~~typescript
// adapters/http/GetCourseController.ts
import {
  GetPublishedCourse,
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CourseHttpResponseDto = Readonly<{
  id: string;
  title: string;
  level: "beginner" | "intermediate" | "advanced";
  lessons: Readonly<{ total: number }>;
  publishedAt: string;
}>;

type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function toHttpLevel(
  level: PublishedCourseOutput["level"]
): CourseHttpResponseDto["level"] {
  switch (level) {
    case "BASIC": return "beginner";
    case "INTERMEDIATE": return "intermediate";
    case "ADVANCED": return "advanced";
    default: {
      const neverLevel: never = level;
      throw new Error("UNMAPPED_COURSE_LEVEL: " + neverLevel);
    }
  }
}

function toCourseHttpDto(
  output: PublishedCourseOutput
): CourseHttpResponseDto {
  return {
    id: output.courseId,
    title: output.title,
    level: toHttpLevel(output.level),
    lessons: { total: output.lessonCount },
    publishedAt: new Date(
      output.publishedAtEpochMs
    ).toISOString()
  };
}

export async function getCourseHttp(
  request: HttpRequest,
  useCase: GetPublishedCourse
): Promise<HttpResponse> {
  if (typeof request.params.courseId !== "string") {
    return { status: 400, body: { code: "INVALID_COURSE_ID" } };
  }

  const result = await useCase.execute({
    courseId: request.params.courseId
  });

  switch (result.kind) {
    case "FOUND":
      return { status: 200, body: toCourseHttpDto(result.output) };
    case "NOT_FOUND":
      return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
    case "INVALID_INPUT":
      return { status: 400, body: { code: "INVALID_COURSE_ID" } };
  }
}
~~~

Key points to notice:

- `CourseHttpResponseDto` belongs to the HTTP adapter; application never imports it.
- `toCourseHttpDto()` is a **small presentation function**, even though it is not wrapped in a `Presenter` class.
- `toHttpLevel()` maps the enum explicitly rather than casting `as string`.
- The Controller knows only the application outcome and selects the response structure.
- A technical error from the Repository is **not** swallowed and turned into 404; an outer error boundary must handle it separately.
- Fields absent from the DTO are never exposed. Never use `{ ...course }` to dump every Entity property.

**What keeps this example "simple"?** There is only one v1 response, a few enums, and one timestamp; the Controller is short enough to understand end to end. Once locales, multiple response versions, and multiple screens appear, consider extracting.

### Direct Mapping Does Not Mean Application Returns HTTP Objects

The structure remains:

~~~text
Use Case → GetPublishedCourseResult (application)
HTTP adapter → { status, body } (HTTP)
~~~

Never change a Use Case to `execute(): Promise<HttpResponse>` just to save one mapping step.

## 11. Pros and Cons of Direct Mapping

**Pros:**

- Fewer files, classes, and abstractions to read for a small API.
- Fast to start, easy to locate where responses are built.
- Minimal boilerplate, especially with pure functions and Result unions.
- Easy to test the endpoint and mapping in one place.
- Still obeys the Dependency Rule as long as mapping stays in the HTTP adapter.

**Limitations:**

- Controllers bloat easily as both business flows and presentation grow.
- Mapping gets duplicated if multiple endpoints return the same data.
- API version changes may require editing many Controllers.
- Money/date/locale formatting across multiple handlers easily drifts into inconsistency.
- Error classification logic may get copy-pasted and diverge across endpoints.
- Unit testing the mapping separately becomes harder if it is tightly coupled to routing/framework APIs.

**Judging the trade-off accurately:** a Controller containing a few field assignments is not a code smell by itself. However, a Controller **handling multiple responsibilities with independent reasons to change** is a clear signal to extract.

## 12. Concrete Signals to Extract a Presenter from a Controller

Suppose the API grows:

- JSON v2 changes `lessons.total` to `learning.lessonsCount`.
- A mobile BFF needs `levelText` in Vietnamese or English.
- Publication timestamps must be formatted in the viewer's time zone.
- A field must be omitted based on access permissions.
- Error branches `NOT_FOUND / FORBIDDEN / CONFLICT / PENDING` acquire distinct contracts.
- The outcome is consumed by both REST and GraphQL.
- Endpoint tests become heavyweight just to verify a formatting rule.

At that point, you can **extract the already-working mapping logic** into a `CourseHttpPresenter` module without touching the Use Case. That is incremental refactoring—no upfront over-architecture needed.

~~~mermaid
flowchart TD
    A["Controller with a few lines of mapping"] --> Q{"New reasons to change?"}
    Q -- "Not yet" --> KEEP["Keep clear direct mapping"]
    Q -- "Multiple versions / locales / formats / tests" --> EXTRACT["Extract pure Presenter"]
    EXTRACT --> P["CourseHttpPresenter"]
    P --> TEST["Presenter unit tests"]
    TEST --> REUSE["Thin Controller, stable contract"]
~~~

**Crucial rule:** the new Presenter **accepts `GetPublishedCourseResult` or `PublishedCourseOutput`**, never an ORM entity, SQL row, or Domain object carrying lazy proxies.

## 13. Option B: Dedicated HTTP Presenter as a Pure Function/Class

We extract the logic from Section 10 into a module accepting a `Result` and returning an HTTP response. Neither Application nor Domain needs edits.

~~~typescript
// adapters/http/CourseHttpPresenter.ts
import {
  GetPublishedCourseResult,
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CourseResponseDtoV1 = Readonly<{
  id: string;
  title: string;
  level: "beginner" | "intermediate" | "advanced";
  lessons: Readonly<{ total: number }>;
  publishedAt: string;
}>;

export type CourseHttpResult = Readonly<{
  status: number;
  body: unknown;
}>;

function unreachable(value: never): never {
  throw new Error("UNSUPPORTED_PRESENTATION_VALUE: " + value);
}

function levelToPublic(
  level: PublishedCourseOutput["level"]
): CourseResponseDtoV1["level"] {
  switch (level) {
    case "BASIC": return "beginner";
    case "INTERMEDIATE": return "intermediate";
    case "ADVANCED": return "advanced";
    default: return unreachable(level);
  }
}

export function toCourseResponseV1(
  output: PublishedCourseOutput
): CourseResponseDtoV1 {
  return {
    id: output.courseId,
    title: output.title,
    level: levelToPublic(output.level),
    lessons: { total: output.lessonCount },
    publishedAt: new Date(output.publishedAtEpochMs).toISOString()
  };
}

export class CourseHttpPresenter {
  present(result: GetPublishedCourseResult): CourseHttpResult {
    switch (result.kind) {
      case "FOUND":
        return {
          status: 200,
          body: toCourseResponseV1(result.output)
        };
      case "NOT_FOUND":
        return {
          status: 404,
          body: { code: "COURSE_NOT_FOUND" }
        };
      case "INVALID_INPUT":
        return {
          status: 400,
          body: { code: "INVALID_COURSE_ID" }
        };
      default:
        return unreachable(result);
    }
  }
}
~~~

Now the Controller contains only transport handling:

~~~typescript
// adapters/http/GetCourseControllerWithPresenter.ts
import {
  GetPublishedCourse
} from "../../application/GetPublishedCourse";
import {
  CourseHttpPresenter,
  CourseHttpResult
} from "./CourseHttpPresenter";

type Request = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
}>;

export class GetCourseControllerWithPresenter {
  constructor(
    private readonly useCase: GetPublishedCourse,
    private readonly presenter: CourseHttpPresenter
  ) {}

  async handle(req: Request): Promise<CourseHttpResult> {
    if (typeof req.params.courseId !== "string") {
      return {
        status: 400,
        body: { code: "INVALID_COURSE_ID" }
      };
    }

    const result = await this.useCase.execute({
      courseId: req.params.courseId
    });

    return this.presenter.present(result);
  }
}
~~~

**Here there is still preliminary input/error mapping in the Controller.** That is not a flaw: the Controller is responsible for parsing protocol requests. If the team wants to unify all HTTP error shapes into one shared formatter, that helper can be shared **in the HTTP adapter** without making the Use Case aware of HTTP status codes.

### Class or Function?

Both are reasonable:

~~~typescript
// A pure function can also serve as a Presenter.
export function presentCourseHttp(
  result: GetPublishedCourseResult
): CourseHttpResult {
  return new CourseHttpPresenter().present(result);
}
~~~

If the Presenter has no state and needs no dependencies like locale, clock, or formatters, a pure function can be simpler. A class is handy when configuration is injected or an explicit Output Boundary must be implemented. **Do not create an interface solely to wrap a pure function with a single call site.**

## 14. Why a Dedicated Presenter Isolates Reasons to Change

When the API adds v2:

~~~json
{
  "course": {
    "id": "course-42",
    "name": "Clean Architecture"
  },
  "difficulty": { "code": "BASIC" },
  "learning": { "lessonsCount": 8 },
  "publication": {
    "timestamp": "2026-01-01T00:00:00.000Z"
  }
}
~~~

The v2 Presenter can take the **exact same `PublishedCourseOutput`** and map it to a different shape:

~~~typescript
// adapters/http/CourseResponseV2Mapper.ts
import {
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CourseResponseDtoV2 = Readonly<{
  course: Readonly<{ id: string; name: string }>;
  difficulty: Readonly<{
    code: "BASIC" | "INTERMEDIATE" | "ADVANCED";
  }>;
  learning: Readonly<{ lessonsCount: number }>;
  publication: Readonly<{ timestamp: string }>;
}>;

export function toCourseResponseV2(
  output: PublishedCourseOutput
): CourseResponseDtoV2 {
  return {
    course: {
      id: output.courseId,
      name: output.title
    },
    difficulty: { code: output.level },
    learning: { lessonsCount: output.lessonCount },
    publication: {
      timestamp: new Date(
        output.publishedAtEpochMs
      ).toISOString()
    }
  };
}
~~~

The Use Case and Domain do not need an `apiVersion` parameter just to support two field names. The router or API adapter picks the Presenter by version.

**Note:** if v2 changes **business semantics**—for example, exposing courses only after a new moderation review—that change belongs in Domain/Use Case. A Presenter must never invent an "approved" policy out of existing fields just to keep responses compatible.

## 15. Second Example: View Model by Language and Time Zone

A web screen wants to display:

~~~text
Clean Architecture
Trình độ: Cơ bản
Số bài học: 8 bài học
Ngày công bố: [date formatted according to viewer's time zone]
~~~

This is no longer neutral API protocol data, but **UI-ready data**.

~~~typescript
// adapters/web/CoursePagePresenter.ts
import {
  PublishedCourseOutput
} from "../../application/GetPublishedCourse";

export type CoursePageViewModel = Readonly<{
  heading: string;
  levelLabel: string;
  lessonsLabel: string;
  publishedDateLabel: string;
}>;

export type PresentationOptions = Readonly<{
  locale: "vi-VN" | "en-US";
  timeZone: string;
}>;

function levelLabel(
  level: PublishedCourseOutput["level"],
  locale: PresentationOptions["locale"]
): string {
  const vi = locale === "vi-VN";

  switch (level) {
    case "BASIC": return vi ? "Cơ bản" : "Beginner";
    case "INTERMEDIATE": return vi ? "Trung cấp" : "Intermediate";
    case "ADVANCED": return vi ? "Nâng cao" : "Advanced";
    default: {
      const neverLevel: never = level;
      throw new Error("UNKNOWN_LEVEL: " + neverLevel);
    }
  }
}

export function toCoursePageViewModel(
  output: PublishedCourseOutput,
  options: PresentationOptions
): CoursePageViewModel {
  const vi = options.locale === "vi-VN";
  const date = new Date(output.publishedAtEpochMs);

  return {
    heading: output.title,
    levelLabel: levelLabel(output.level, options.locale),
    lessonsLabel: vi
      ? output.lessonCount + " bài học"
      : output.lessonCount + " lessons",
    publishedDateLabel: new Intl.DateTimeFormat(
      options.locale,
      {
        dateStyle: "medium",
        timeZone: options.timeZone
      }
    ).format(date)
  };
}
~~~

**What must stay intact:** `PublishedCourseOutput` still carries a raw timestamp value; the View Presenter handles locale/time zone. Never ask a Domain Entity to return `"01/01/2026"` or `"Jan 1, 2026"`.

**Time zone reliability:** callers must pass a validated time zone identifier or apply an intentional fallback; invalid time zones cause `Intl` formatters to throw `RangeError`. Never fall back implicitly to the server's time zone when the display contract specifies per-user formatting.

### What If the Web App Consumes JSON from a REST API?

A web frontend may see only the **Response DTO**, never calling the Use Case Output directly. In that setup, `Response DTO → View Model` mapping happens **in a client/UI adapter**, still on the outer side. Never force a backend service to expose its internal Application Output Model to browsers merely to share Presenter code.

## 16. Another Variant: Use Case Calling an Output Boundary Interface

A classic Clean Architecture formulation puts an **Output Boundary interface** in Application; an adapter Presenter implements it. This is an **alternative design choice** to having `execute()` return a Result.

~~~typescript
// application/output/GetCourseOutputBoundary.ts
import {
  GetPublishedCourseResult
} from "../GetPublishedCourse";

export interface GetCourseOutputBoundary {
  present(result: GetPublishedCourseResult): void;
}
~~~

An HTTP Presenter can implement that interface:

~~~typescript
// adapters/http/BoundaryCoursePresenter.ts
import {
  GetCourseOutputBoundary
} from "../../application/output/GetCourseOutputBoundary";
import {
  GetPublishedCourseResult
} from "../../application/GetPublishedCourse";
import {
  CourseHttpPresenter,
  CourseHttpResult
} from "./CourseHttpPresenter";

export class BoundaryCoursePresenter
  implements GetCourseOutputBoundary {
  private response: CourseHttpResult | null = null;
  private readonly mapper = new CourseHttpPresenter();

  present(result: GetPublishedCourseResult): void {
    this.response = this.mapper.present(result);
  }

  getResponse(): CourseHttpResult {
    if (this.response === null) {
      throw new Error("PRESENTER_NOT_READY");
    }
    return this.response;
  }
}
~~~

The variant interactor accepts `GetCourseOutputBoundary` and calls `present(result)` instead of returning a Result; **application knows only the inner interface**, never importing the outer implementation class.

**When is this choice helpful?** When the codebase already uses Output Boundaries across Use Cases, or the Presenter participates in control flow per a specific design.

**Watch out for state:** a Presenter holding a `response` field must never be a singleton shared across concurrent HTTP requests; each request needs its own instance or explicit state isolation. If there is only one synchronous result and no state is needed, **Use Case returning Result + pure mapping** is usually simpler.

Never have one Use Case both return a Result and call a Presenter merely to "fill every box" in a diagram. They are **alternatives**—pick one source of truth.

## 17. Managing Error Branches: Controller, Presenter, and Error Boundary

An endpoint has more than a happy path. Clarify **who interprets each failure type**.

| Result / Error Type | Decision Location | Example Representation |
| --- | --- | --- |
| Missing or malformed input | Input Adapter | HTTP `400`, code `INVALID_COURSE_ID` |
| Course not found | Use Case returns `NOT_FOUND` | Presenter/Controller maps HTTP `404` |
| Unpublished course | Domain/Application decides not public | API may intentionally return the same `404` to prevent leaks |
| Update conflict | Use Case / Repository port concludes | Adapter maps `409` if API contract specifies |
| Workflow still processing | Application returns business state | API may use `202`/`200` per explicit contract |
| Database disconnected | Infrastructure error boundary | HTTP `5xx`/`503`, log/correlation ID, never disguise as `404` |
| Output formatting failure | Presenter/Adapter error | Integration or programming bug; never swallow silently |
| Authentication | Auth middleware/adapter + inner policy | HTTP `401`/`403` or `404` per permissions and anti-enumeration |

**Extracting a Presenter does not change the core rule:** the Use Case returns business-meaningful codes; output adapters pick HTTP status codes and body shapes. A Presenter must never update the database or call a payment provider to "finish" a task.

### Do Not Catch All Exceptions and Return "Not Found"

~~~typescript
// ANTI-PATTERN
try {
  return await getCourseHttp(request, useCase);
} catch {
  return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
}
~~~

If the database fails, the client receives misleading information. Handle system failures at an **error boundary** with logging, correlation IDs, and safe messages—never exposing stack traces or connection strings.

### Exhaustive Mapping Prevents Missing New States

In TypeScript, discriminated unions paired with `never` trigger compiler errors when a new branch is added without updating the Presenter. When the Use Case adds `REQUIRES_REVIEW`, the Presenter must explicitly define the published contract rather than defaulting to `FOUND` or `NOT_FOUND`.

## 18. Security: A Dedicated Presenter Does Not Create Access Control

A common misconception: "Once we have a Presenter, our data is safe." In reality, a Presenter helps **allowlist fields**, whereas **authorization belongs to Domain/Application policy** and identity verification.

Example:

~~~typescript
// ANTI-PATTERN: exposing all internal Entity fields.
return { status: 200, body: { ...course } };
~~~

Risks:

- Adding `ownerEmail`, `isDraft`, or `internalNote` to the Entity accidentally leaks them in JSON responses.
- ORM objects with lazy relations or technical metadata get serialized.
- Clients can infer unpublished resources or unauthorized data.
- The response contract changes unintentionally whenever the Domain changes.

Instead, whether using direct mapping or a dedicated Presenter, **select fields explicitly**:

~~~typescript
return {
  id: output.courseId,
  title: output.title,
  level: levelToPublic(output.level)
  // Add further fields only when the contract permits.
};
~~~

In the published-course example, the Use Case returns `FOUND` only if the Course is `PUBLISHED`. The Presenter must not query the Entity itself to re-evaluate publication permission.

**Never treat a UI flag as real authorization.** Even if a View Model includes `showEnrollButton: true`, the enrollment Use Case must re-verify authorization, course state, and capacity at commit time.

## 19. API Contracts and Versioning Dictate Where Changes Go

An API is a **contract with consumers**, not a mirror of every detail in the Output Model. The following changes typically require a versioning plan:

- Renaming `id` → `courseId`.
- Changing `publishedAt` ISO string → Unix epoch integer.
- Changing `level` from string to object.
- Changing `lessonCount` from "total lessons" to "public lessons".
- Adding sensitive fields or altering behavior for `null`/absent fields.
- Changing enum values or error codes.

Separate Presenters per version keep v1 stable:

~~~text
GetPublishedCourseResult
   ├── CourseResponseV1Mapper → HTTP /v1/courses
   ├── CourseResponseV2Mapper → HTTP /v2/courses
   └── CoursePagePresenter     → Web View Model
~~~

If you only have one stable API, building `V1PresenterFactory`, `V2PresenterRegistry`, and an abstract hierarchy prematurely adds cost without benefit.

**Growth principle:** start with clean boundaries and extract a Presenter once a real reason to change emerges; do not wait until the Controller hits hundreds of lines.

## 20. Performance: The Presenter Layer Is Rarely the Bottleneck

A few object allocations and string formats in a Presenter are tiny compared to database queries or network calls. Still, design carefully for these concerns:

1. **N+1 in the Presenter:** never let a Presenter touch ORM relations or call Repositories to lazy-load missing fields.
2. **Large collections:** for responses with thousands of items, avoid loading full Aggregates when a projection suffices.
3. **Streaming:** for CSV/NDJSON/large exports, use an output adapter streaming row by row instead of materializing a massive View Model in memory.
4. **Expensive formatters:** for high-volume data, reuse an `Intl.DateTimeFormat` configured once in a safe Presenter or formatter service.
5. **Concurrency:** pure Presenters can be shared across requests; Presenters holding per-request mutable state must be isolated.
6. **Caching:** caching Response DTOs must account for version, permissions, locale/time zone, and freshness; never share cache entries across unauthorized actors.
7. **Payload size:** the Presenter exposes only needed fields rather than serializing entire object graphs.

**There is no rule saying "more Presenters make apps slow."** Optimize based on profiling, while clean boundaries let you swap delivery or rendering strategies without touching business policy.

## 21. Testing Direct Mapping Without Booting a Framework

With the Controller from Section 10, we can inject a Use Case backed by a fake `CourseReader`, without starting an HTTP server or SQL database.

~~~typescript
// tests/GetCourseController.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import {
  GetPublishedCourse
} from "../application/GetPublishedCourse";
import {
  getCourseHttp
} from "../adapters/http/GetCourseController";

function publishedCourse(): Course {
  return new Course(
    "course-42",
    "Clean Architecture",
    "BASIC",
    "PUBLISHED",
    ["lesson-1", "lesson-2"],
    1767225600000
  );
}

test("direct mapping returns contracted fields and formats", async () => {
  const useCase = new GetPublishedCourse({
    findById: async () => publishedCourse()
  });

  const response = await getCourseHttp({
    params: { courseId: "course-42" }
  }, useCase);

  assert.deepEqual(response, {
    status: 200,
    body: {
      id: "course-42",
      title: "Clean Architecture",
      level: "beginner",
      lessons: { total: 2 },
      publishedAt: "2026-01-01T00:00:00.000Z"
    }
  });
});

test("DRAFT course is not exposed publicly", async () => {
  const useCase = new GetPublishedCourse({
    findById: async () => new Course(
      "course-42",
      "Draft Course",
      "BASIC",
      "DRAFT",
      [],
      null
    )
  });

  const response = await getCourseHttp({
    params: { courseId: "course-42" }
  }, useCase);

  assert.deepEqual(response, {
    status: 404,
    body: { code: "COURSE_NOT_FOUND" }
  });
});
~~~

This tests a **simple Use Case → direct mapper path**. It verifies shape, enums, timestamps, and suppression of `DRAFT` data. No `Presenter` interface is needed just to write this test.

**Limitation:** a fake Repository does not prove the real SQL/ORM adapter returns valid `Course` instances; persistence still needs its own integration tests.

## 22. Testing a Dedicated Presenter Without Running the Use Case

Once mapping logic is extracted into `CourseHttpPresenter`, conversions can be tested completely in isolation:

~~~typescript
// tests/CourseHttpPresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  CourseHttpPresenter
} from "../adapters/http/CourseHttpPresenter";

test("Presenter maps Result FOUND to proper HTTP DTO", () => {
  const response = new CourseHttpPresenter().present({
    kind: "FOUND",
    output: {
      courseId: "course-42",
      title: "Clean Architecture",
      level: "INTERMEDIATE",
      lessonCount: 8,
      publishedAtEpochMs: 1767225600000
    }
  });

  assert.deepEqual(response, {
    status: 200,
    body: {
      id: "course-42",
      title: "Clean Architecture",
      level: "intermediate",
      lessons: { total: 8 },
      publishedAt: "2026-01-01T00:00:00.000Z"
    }
  });
});

test("Presenter maps expected errors per contract", () => {
  const presenter = new CourseHttpPresenter();

  assert.deepEqual(
    presenter.present({ kind: "NOT_FOUND" }),
    { status: 404, body: { code: "COURSE_NOT_FOUND" } }
  );

  assert.deepEqual(
    presenter.present({ kind: "INVALID_INPUT" }),
    { status: 400, body: { code: "INVALID_COURSE_ID" } }
  );
});
~~~

The advantage of a dedicated Presenter is testing the **presentation contract** without fake Repositories, route params, or frameworks.

### Testing a Locale-Aware View Model

~~~typescript
// tests/CoursePagePresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  toCoursePageViewModel
} from "../adapters/web/CoursePagePresenter";

test("web View Model uses vi-VN labels", () => {
  const view = toCoursePageViewModel({
    courseId: "course-42",
    title: "Clean Architecture",
    level: "BASIC",
    lessonCount: 8,
    publishedAtEpochMs: 1767225600000
  }, {
    locale: "vi-VN",
    timeZone: "Asia/Ho_Chi_Minh"
  });

  assert.equal(view.heading, "Clean Architecture");
  assert.equal(view.levelLabel, "Cơ bản");
  assert.equal(view.lessonsLabel, "8 bài học");
  assert.ok(view.publishedDateLabel.length > 0);
});
~~~

Assert the entire formatted date string only if the application **strictly requires a fixed format** and the ICU/time-zone runtime is pinned. Locale formatting can differ in spacing or Unicode characters across environments.

## 23. Contract Tests and Architecture Tests Complement Unit Tests

Presenter unit tests catch mapping bugs, yet they do not replace other checks:

| Test Type | What It Protects |
| --- | --- |
| **Use Case unit test** | Public visibility policy, permissions, Output selection |
| **Direct mapping / Presenter unit test** | Field allowlist, enums, formatting, expected errors |
| **HTTP integration test** | Parsers, routing, authentication, serialization, and statuses |
| **Consumer contract test** | OpenAPI/JSON Schema v1/v2 and client compatibility |
| **Domain unit test** | `Course` invariants, never exposing `DRAFT` |
| **Persistence integration test** | ORM/SQL mapping, schema, corrupted data, concurrency |
| **Architecture test** | Application/Domain never import adapters, ORM, or HTTP frameworks |
| **UI/component test** | Proper View Model rendering, i18n, accessibility |

A conceptual architecture rule:

~~~text
domain/
  ALLOW → domain/
  FORBID → application/, adapters/, orm/, http/, ui/

application/
  ALLOW → application/, domain/
  FORBID → adapters/, orm/, http/, ui/

adapters/http/
  ALLOW → application/, domain/, HTTP framework

adapters/web/
  ALLOW → application/, presentation-local types

main/
  ALLOW → application/, domain/, adapters/, frameworks/
~~~

Enforce this with `dependency-cruiser`, ESLint import restrictions, ArchUnit, or an equivalent tool for your language.

**Extracting a Presenter does not prove Dependency Rule compliance by itself.** If the Use Case imports `CourseHttpPresenter`, dependencies still point the wrong way. Conversely, if direct mapping stays in the Controller while Application remains completely independent of HTTP, the boundary can still be clean.

## 24. Anti-Patterns to Avoid in Either Option

| Symptom | Risk | Adjustment |
| --- | --- | --- |
| Creating a `Presenter` class for every `{ id }` response | Boilerplate with little value | Use direct mapping when there is only one simple contract |
| Stuffing complex formatting into an oversized Controller | Hard to test, hard to version, easy to copy/paste | Extract a dedicated Presenter/formatter |
| Use Case returning `Express.Response` | Framework coupling, hard to reuse | Return neutral Result/Output |
| Returning raw Entity or ORM model because "the API is simple" | Data leaks, coupling, lazy proxies | Explicit allowlist DTO, even with few fields |
| Presenter calling Repository to "fetch extra info" | Scattered policy, I/O inside presentation | Use Case Output provides all authorized data |
| Presenter deciding whether actor can enroll | Duplicated/bypassed authorization | Domain/Application decides; command re-checks |
| HTTP Presenter holding rounded fee used for tuition calculation | Incorrect money rules | Format from contracted domain/VO values |
| Using timestamps without defined time zones | Clients misinterpret the instant | Explicit ISO/epoch and adapter-managed time zones |
| Mapping all errors to 404 | Masks DB outages and unknown states | Separate expected results from infrastructure failures |
| Using a mutable singleton Presenter | Cross-request mixed results | Pure function or per-request instance |
| Sharing Response DTO v1 and i18n View Model | Hard to keep API contract stable | Separate contracts per consumer |
| Creating multi-level generic `BasePresenter` inheritance | Obscure abstractions | Pure mappers named after their responsibility |
| Duplicating enum mapping across 8 Controllers | Drift when adding new enum values | Extract tested translator/presenter |
| Waiting until Controller hits 500 lines to extract | Risky refactor, hard testing | Extract once an independent reason to change appears |

**Important:** Anti-patterns are not about having "few classes" or "many classes"; they are about **placing reasons to change in the wrong layer**.

## 25. Refactoring Path: From Direct Mapping to a Dedicated Presenter

You do not need to rewrite the Use Case as a Controller grows.

1. **Lock current responses with contract tests.** Record exact fields, enums, HTTP statuses, `null`/absent behavior, and timestamp format.
2. **Identify the pure mapping block** inside the Controller, separating it from input validation and Use Case invocation.
3. **Extract `toCourseResponseDto()`** alongside the Response DTO type inside the HTTP adapter.
4. **Move result branching into a `present()` function or class** if status/error mapping has also grown complex.
5. **Update the Controller to simply call the Use Case and Presenter.** Never alter Application output solely for API shape.
6. **Write Presenter unit tests** from existing cases; preserve HTTP integration and consumer contract tests.
7. **Move shared formatters into a presentation module** when multiple channels/endpoints genuinely use them.
8. **Split by version** if v1/v2 contracts diverge; keep the Domain unaware of versions.
9. **Audit architecture and performance**: no queries in Presenters, no ORM objects passed across, no shared mutable state.
10. **Stop when it is enough**: do not invent factories or hierarchies without real need.

~~~mermaid
flowchart LR
    A["Controller<br/>calls Use Case + direct mapping"] --> B["Extract pure mapper"]
    B --> C["Dedicated Presenter<br/>as logic grows"]
    C --> D["Presenters per API version / View<br/>if consumers diverge"]
    A -. "Keep as-is if no new reason to change" .-> A
~~~

**The goal is not always reaching D.** A project can happily stay at A forever if responsibilities remain small and the contract stays stable.

## 26. Code Review Checklist for Choosing the Design

- [ ] Use Case returns a Result/Output **free of HTTP statuses, CSS, JSON serializers, or ORM types**.
- [ ] Domain Entity guards invariants and has no `toHttpJson()` method serving a single endpoint.
- [ ] Direct mapping lives in the HTTP adapter, never pushed into Application.
- [ ] Response DTO explicitly allowlists fields rather than spreading the whole Entity.
- [ ] Single channel/version, small logic, no duplication? **Consider direct mapping.**
- [ ] Multiple error/format/consumer branches or bloating controller? **Consider a dedicated Presenter.**
- [ ] If using a dedicated Presenter, its input contract is Use Case Output/Result, never ORM rows.
- [ ] Presenter never performs authorization or business side effects.
- [ ] Locale/time zone/currency have explicit semantics and data sources.
- [ ] Expected errors map explicitly; infrastructure failures are not swallowed.
- [ ] New enum/Result union variants cause compiler warnings or test failures until mapped.
- [ ] API versions maintain separate contracts when needed without pulling versions into the Domain.
- [ ] Pure Presenters can be tested independently; stateful Presenters are isolated per request.
- [ ] Contract/integration tests protect external behavior, not just unit tests.
- [ ] Import rules block inside-out dependencies.
- [ ] No classes/hierarchies created solely to match the box count of an architecture diagram.

## 27. Practice Scenarios

**A.** A health check only returns `{ healthy: true }` and has no versioning. Must we create `HealthCheckPresenter`, `HealthCheckPresenterInterface`, and `HealthCheckViewModel`?

**Answer:** No. Direct mapping or intentionally sharing a plain data type is sufficient. What matters is keeping Application free of HTTP framework dependencies.

**B.** A course-detail endpoint controller contains 10 simple field assignments. Is that already a Clean Architecture violation?

**Answer:** No. As long as they reside in the HTTP adapter, contain no domain policy, use an allowlist, and are easy to test, it is valid. Extract when a genuine independent reason to change appears.

**C.** The API starts supporting v1 and v2 with different JSON structures while the Use Case stays unchanged. How should it be structured?

**Answer:** Use separate mappers/Presenters per API contract in the outer layer against the same Use Case Output. Never add `apiVersion` to the Entity.

**D.** The Web UI wants `"Cơ bản"` while the API returns `"beginner"`. Should the Use Case return both strings?

**Answer:** No, if these are presentation choices. The Use Case returns `"BASIC"` with application meaning; the Web Presenter maps the label and the HTTP adapter maps the public enum.

**E.** A new Presenter has one `present()` method that calls a Repository to fetch tuition fees and then calculates discounts. Are responsibilities placed properly?

**Answer:** No. Those are business data and policies that the Use Case must coordinate and the Domain must decide. The Presenter should receive validated output and format it into strings.

**F.** The Use Case returns `NOT_FOUND`, and the HTTP Presenter returns `404`. Yet when the DB times out, middleware also returns `404`. Where is the bug?

**Answer:** Middleware/error boundary confused a technical failure with an expected outcome. A timeout is not "not found"; classify errors and log/respond safely per contract.

**G.** A Controller directly returns `{ ...courseEntity }`. The API has few fields and currently works. Should we keep it?

**Answer:** No. Spreading the Entity can expose internal fields and couple clients to Domain/ORM changes. Use Use Case output and explicit field projection even without a Presenter class.

**H.** A singleton Presenter holds `lastResponse` and serves 50 concurrent requests. What bug can occur?

**Answer:** Response state can be overwritten or mixed across requests. Use a pure function, immutable data, or per-request instances.

**I.** A Presenter needs to format 10,000 timestamps for an export. Should formatting move into the Domain to go faster?

**Answer:** No. Optimize formatters or streaming in the output adapter and measure performance. The Domain should not know locales or export file formats.

**J.** Three nearly identical endpoints copy the same enum-conversion and error-mapping logic across three Controllers. What should be done?

**Answer:** Extract a shared function/Presenter in a layer allowed to know the output models and HTTP contract, and add tests. Do not move it into Application if it contains HTTP codes.

**K.** In a project using an Output Boundary interface, the Presenter holds state, yet a fresh instance is created per request. Must it be rewritten to pure return values?

**Answer:** No. Output Boundary + per-request Presenter can obey the Dependency Rule. Pick based on consistency with the project's architecture and avoid mixing two result mechanisms simultaneously.

**L.** An API response adds a `canEnroll` field. Is this UI formatting or a business conclusion?

**Hint:** Clarify its meaning. If it reflects a specific learner's eligibility/permission to enroll, Domain/Application must compute it against all rules, and the Presenter only renames/represents it. If it merely means "show an Explore button", that is presentation logic—never use it to grant real authorization.

## 28. Summary

Both options are valid in Clean Architecture:

- **Direct mapping in the adapter** fits short responses, simple contracts, few outcome branches, and single-channel endpoints. The Controller must still explicitly map Use Case Output to a Response DTO—never return Entities or ORM objects raw.
- **A dedicated Presenter** pays off when mappings, enums, errors, locales, API versions, visibility rules, or UI states introduce multiple reasons to change and benefit from isolated tests.
- **A dedicated Presenter does not have to be a class.** A pure function or mapper module is often enough; an Output Boundary interface is a valid variant when the project architecture calls for it.
- **The Dependency Rule holds in both approaches:** Domain/Application never import HTTP frameworks, Presenters, or outer-ring DTOs.
- **Never push domain policy into a Presenter.** It should not decide permissions, allowed states, or business pricing; it only interprets results published by Application.
- **Test by boundary:** Use Case tests guard policy; direct mapping / Presenter tests guard shape; contract tests stabilize APIs; architecture tests block reverse imports.
- **Evolve complexity intentionally:** start direct, extract mappers/presenters when real reasons to change appear, and avoid speculative layers upfront.

The deciding question before each endpoint is: **"Is presentation here just a few immediately obvious field conversions, or are there already independent responsibilities and reasons to change that warrant a dedicated Presenter?"** Answering in terms of boundaries, testability, and cost of change keeps APIs simple without compromising Clean Architecture.
