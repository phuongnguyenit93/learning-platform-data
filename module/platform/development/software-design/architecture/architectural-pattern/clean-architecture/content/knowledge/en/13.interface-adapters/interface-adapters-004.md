# Keeping Protocol Conversion and Data Formatting Outside Business Logic

## 1. Why Separate Data Conversion from Business Logic?

A learning platform provides a **Course Enrollment** feature. Users send requests from browsers over HTTP/JSON; course states are stored in SQL; paid access entitlements are queried through a subscription service API; and after a new enrollment, a notification process may read events from a queue.

Each system uses a different **technical language**:

- The browser sends `POST /courses/clean-architecture/enrollments` with authentication info and receives `snake_case` JSON.
- The database has columns `course_id`, `is_open`, and a JSON string holding prerequisite course IDs.
- The subscription service returns `enabled`, `disabled`, or HTTP codes to express check results.
- The use case only needs to know: who the learner is, whether the course is open, whether prerequisites are completed, and whether the learner has paid access entitlement.

If the application directly inspects HTTP statuses, parses JSON, reads ORM rows, or interprets SDK enums, external details invade policy. When a provider renames a field or an API is versioned, code that should only change at the integration edge spills into the domain and use cases.

The **Interface Adapter** is where conversion happens between external representations and the models understood by the application/domain. The adapter does not decide whether a learner is **business-eligible**; it ensures facts and outcomes cross the boundary with the **right types, formats, and semantics**.

> **Principle:** Convert transport media, formats, units, and data types at the edges of the system. Keep business rules inside entities, domain services, and use cases. Never allow names like `HttpRequest`, `PrismaCourse`, `VendorSubscriptionResponse`, or `AMQPMessage` to become types that policy depends on.

## 2. Distinguishing Technical Conversion from Business Decisions

Some operations look similar yet belong to different owners:

| Task | Kind of work | Appropriate location |
| --- | --- | --- |
| Reading `course_id` from route and checking it is a properly formatted string | Protocol conversion and validation | HTTP controller / inbound adapter |
| Converting `course_id` in a SQL row to `courseId` in the application model | Storage representation mapping | Persistence adapter |
| Translating API status `enabled` into "has learning access" | Provider contract interpretation | Outbound API adapter; semantics must be verified |
| Determining whether the learner has completed all prerequisite courses | **Business rule** | Entity or domain policy |
| Determining the order of loading the course, checking conditions, and saving enrollment | **Use case orchestration** | Application interactor |
| Choosing HTTP 409 for the `COURSE_CLOSED` outcome | Protocol response presentation | HTTP adapter / presenter |
| Enforcing unique constraints and committing transactions | Technical storage commitment | Persistence adapter, per application contract |
| Deciding when a new enrollment may be created | Application/business policy | Use case and domain; storage protects concurrency |

**Boundaries do not mean adapters may only rename fields.** An adapter can decode, normalize, map errors, validate schemas, and manage connections, transactions, or retries per its committed contract. However, it must not rewrite prerequisite rules, pricing policies, or aggregate state-transition conditions.

### 2.1. "Validation" Is Not a Single Category

- **Structural validation:** can the JSON be parsed, are fields the right types, are IDs well-formed, are monetary amounts integers? Usually done right at the adapter and/or value objects.
- **Security validation:** has the token been verified, is the caller allowed to act on behalf of another user? The auth boundary provides a trusted identity; the use case still applies business authorization belonging to its responsibility.
- **Business validation:** is the course open, has the learner completed prerequisites, can the enrollment transition state? Must reside in policy.
- **Consistency validation:** are there concurrent updates, unique constraints, or stale snapshots? Domain defines invariants; adapters and databases enforce commitments at write time.

If an HTTP handler checks `missingPrerequisites` instead of the use case, an actor invoking via CLI or events can bypass the condition. Conversely, if the domain accepts `Express.Request` just to parse a route parameter, policy now depends on the protocol.

## 3. Two Conversion Directions: Inbound and Outbound

### 3.1. Inbound Adapter: Outside World Calls into the Application

An inbound adapter can be an HTTP controller, GraphQL resolver, CLI command, message broker consumer, or job scheduler. It typically:

1. Receives input and checks the **protocol** contract.
2. Extracts trusted identity/permissions if needed.
3. Converts payloads, route params, and headers into an **application input model**.
4. Calls the **input port / use-case interactor**.
5. Converts the **use case output model** into an HTTP response, GraphQL result, CLI output, or ack/nack mechanism.

### 3.2. Outbound Adapter: Application Requests an External Capability

An outbound adapter may query SQL, call an API, write files, emit events, or talk to a cache. It typically:

1. Receives calls from an **output/gateway port** defined by the inside.
2. Converts application data types into provider/driver requests or commands.
3. Manages protocols, service-to-service authentication, timeouts, and resources.
4. Converts responses/rows or errors back into **data types and semantics of the inner contract**.
5. Does not add extra business decisions outside the contract.

```mermaid
flowchart LR
    CLIENT["HTTP client<br/>JSON, headers"] --> HTTP["Inbound adapter<br/>parse, validate, map"]
    HTTP --> INPUT["Application<br/>Input port / EnrollLearner"]
    INPUT --> DOMAIN["Domain policy<br/>prerequisites"]
    INPUT --> CATALOG["Output port<br/>CourseCatalog"]
    INPUT --> ENTITLE["Output port<br/>EntitlementChecker"]
    INPUT --> STORE["Output port<br/>EnrollmentStore"]
    SQL["SQL adapters<br/>rows, transaction"] --> CATALOG
    SQL --> STORE
    API["Subscription API adapter<br/>HTTP, provider DTO"] --> ENTITLE
    BOOT["Composition root"] --> HTTP
    BOOT --> INPUT
    BOOT --> SQL
    BOOT --> API
```

The diagram arrows show **source-level dependencies**. At runtime, calls start from the client and flow through the HTTP adapter, use case, output ports, and concrete adapters; yet the application imports no SQL driver, HTTP framework, or subscription-service SDK. That is the **Dependency Rule**.

### 3.3. Do Not Confuse Use Case Output with Outbound Gateways

In some Clean Architecture terminology, "output boundary" refers to the interface an interactor calls so a **presenter** can render results. In other usage, "outbound port" refers to interfaces for **repositories or API adapters** supplying data or side effects. Both styles are valid; name them clearly—such as `EnrollmentPresenter` and `EnrollmentStore`—to avoid conflating presentation with persistence.

In this lesson, the use case returns an application result type and the HTTP adapter converts it to a response. That is a sufficiently simple choice for the scenario at hand; a separate presenter class is not mandatory if it adds no real value.

## 4. Designing Inner Contracts Before Using Frameworks

Running example: a learner requests enrollment in a course. Confirmed business assumptions:

1. The course must exist and be open for enrollment.
2. The learner does not already have an enrollment for that learner/course pair.
3. All prerequisite courses must be completed.
4. If the course requires a paid subscription, the entitlement service must confirm the learner has access.
5. When eligible, the system creates only one record even if two requests arrive concurrently.
6. A successful enrollment result **does not imply an email has already been sent**.

This example does not model finite seat capacity, direct payments, or cancellation followed by re-enrollment. When those requirements appear, revisit domain, transactions, and result types rather than merely adding fields to the HTTP request.

### 4.1. Use Case Contract Free of Protocol Types

```ts
// enrollment/application/enroll-learner.ts
export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{ kind: "ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "ALREADY_ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>
  | Readonly<{ kind: "COURSE_CLOSED" }>
  | Readonly<{
      kind: "MISSING_PREREQUISITES";
      courseIds: readonly string[];
    }>
  | Readonly<{ kind: "SUBSCRIPTION_REQUIRED" }>;

// Input port — an application capability, not an HTTP endpoint.
export interface EnrollLearner {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}
```

There is no `Request`, `Response`, `Prisma.Model`, or `VendorEntitlementPayload`. The result uses a **discriminated union** so inbound adapters handle every case explicitly: the application says "course closed," while the adapter decides whether to express HTTP 409 or a CLI message.

### 4.2. Outbound Ports Express Only Facts Needed by the Use Case

```ts
// enrollment/application/enrollment-ports.ts
export type CourseAdmission = Readonly<{
  courseId: string;
  openForEnrollment: boolean;
  requiredCourseIds: readonly string[];
  requiresSubscription: boolean;
}>;

export interface CourseCatalog {
  findById(courseId: string): Promise<CourseAdmission | null>;
}

export interface LearningProgress {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}

export interface SubscriptionEntitlements {
  // false = provider confirmed no access.
  // Timeouts, malformed data, or provider outages must throw a dedicated error.
  hasAccess(learnerId: string, courseId: string): Promise<boolean>;
}

export type EnrollmentReceipt = Readonly<{
  kind: "CREATED" | "ALREADY_EXISTS";
  enrollmentId: string;
}>;

export interface EnrollmentStore {
  findExisting(
    learnerId: string,
    courseId: string
  ): Promise<Readonly<{ enrollmentId: string }> | null>;

  // Enforce uniqueness at write time, not just read-before-write.
  registerOnce(input: Readonly<{
    learnerId: string;
    courseId: string;
  }>): Promise<EnrollmentReceipt>;
}

export class EntitlementUnavailableError extends Error {
  constructor() {
    super("Subscription entitlement is temporarily unavailable");
  }
}
```

**Note:** `null` only means the course/enrollment genuinely does not exist. If SQL times out, the adapter must not return `null` to hide the outage. Similarly, `hasAccess` must not turn provider errors into `false`.

## 5. Domain and Use Case Do Not Manipulate Technical Data

### 5.1. Prerequisite Policy Is a Pure Domain Function

```ts
// enrollment/domain/prerequisite-policy.ts
export function missingPrerequisites(
  required: readonly string[],
  completed: readonly string[]
): readonly string[] {
  const completedSet = new Set(completed);
  return [...new Set(required)].filter(
    (courseId) => !completedSet.has(courseId)
  );
}
```

This rule cares only about the **set of required courses** and the **set of completed courses**. It does not know whether the underlying data came from JSON, SQL, or a REST API. If inputs are already normalized and the domain has no ordering requirement, Set comparison is a fitting choice.

### 5.2. Use Case Orchestrates Facts and Outcomes

```ts
// enrollment/application/enroll-learner-interactor.ts
import { type EnrollLearner, type EnrollCommand, type EnrollResult }
  from "./enroll-learner";
import {
  type CourseCatalog,
  type LearningProgress,
  type SubscriptionEntitlements,
  type EnrollmentStore
} from "./enrollment-ports";
import { missingPrerequisites }
  from "../domain/prerequisite-policy";

export class EnrollLearnerInteractor implements EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly progress: LearningProgress,
    private readonly entitlements: SubscriptionEntitlements,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new Error("Invalid enrollment command");
    }

    const existing = await this.enrollments.findExisting(
      command.learnerId,
      command.courseId
    );
    if (existing !== null) {
      return {
        kind: "ALREADY_ENROLLED",
        enrollmentId: existing.enrollmentId
      };
    }

    const course = await this.courses.findById(command.courseId);
    if (course === null) return { kind: "COURSE_NOT_FOUND" };
    if (!course.openForEnrollment) return { kind: "COURSE_CLOSED" };

    const completed = await this.progress.completedCourseIds(
      command.learnerId
    );
    const missing = missingPrerequisites(
      course.requiredCourseIds,
      completed
    );
    if (missing.length > 0) {
      return {
        kind: "MISSING_PREREQUISITES",
        courseIds: missing
      };
    }

    if (course.requiresSubscription) {
      const permitted = await this.entitlements.hasAccess(
        command.learnerId,
        course.courseId
      );
      if (!permitted) return { kind: "SUBSCRIPTION_REQUIRED" };
    }

    const receipt = await this.enrollments.registerOnce(command);
    return {
      kind: receipt.kind === "CREATED"
        ? "ENROLLED"
        : "ALREADY_ENROLLED",
      enrollmentId: receipt.enrollmentId
    };
  }
}
```

**What the use case intentionally does not do:**

- Does not read `req.params.course_id` or send `res.status(201)`.
- Does not parse JSON strings from the courses table.
- Does not call `GET /entitlements` or inspect provider `429` codes.
- Does not embed `INSERT INTO enrollments` or convert ORM rows into entities.
- Does not interpret network failures as learner ineligibility.

The use case still **owns the decision order**: check existing enrollment first, then check course status, prerequisites, and access entitlement. In this example, a repeated request returns `ALREADY_ENROLLED` even if the course closed after the initial enrollment. That is an example business choice, not a mandatory rule for all products.

## 6. Inbound HTTP Adapter: From Route and Principal to Command

### 6.1. Define the Protocol Contract in the Outer Ring

Suppose the public API is:

```http
POST /api/courses/clean-architecture/enrollments
Authorization: Bearer <token>

HTTP/1.1 201 Created
Content-Type: application/json

{"enrollment_id":"enr-314","status":"enrolled"}
```

This is a **protocol example**, not domain code. The outer layer handles token authentication, route decoding, size limits, Content-Type management, and JSON response formatting.

In particular, a learner **must not choose `learnerId` in the body** when the rule is self-enrollment only. The ID must come from an authenticated identity provided by trusted middleware.

### 6.2. Controller Translating Requests into Application Input Models

```ts
// enrollment/adapters/http/enrollment-controller.ts
import {
  type EnrollLearner,
  type EnrollResult
} from "../../application/enroll-learner";
import {
  EntitlementUnavailableError
} from "../../application/enrollment-ports";

// Analogous to data already processed by HTTP framework and auth middleware.
export type HttpEnrollmentRequest = Readonly<{
  params: Readonly<{ course_id: unknown }>;
  principal: Readonly<{ learnerId: string }> | null;
}>;

export type HttpEnrollmentResponse = Readonly<{
  statusCode: number;
  body: unknown;
}>;

function present(result: EnrollResult): HttpEnrollmentResponse {
  switch (result.kind) {
    case "ENROLLED":
      return {
        statusCode: 201,
        body: {
          enrollment_id: result.enrollmentId,
          status: "enrolled"
        }
      };
    case "ALREADY_ENROLLED":
      return {
        statusCode: 200,
        body: {
          enrollment_id: result.enrollmentId,
          status: "already_enrolled"
        }
      };
    case "COURSE_NOT_FOUND":
      return { statusCode: 404, body: { error: "course_not_found" } };
    case "COURSE_CLOSED":
      return { statusCode: 409, body: { error: "course_closed" } };
    case "MISSING_PREREQUISITES":
      return {
        statusCode: 409,
        body: {
          error: "missing_prerequisites",
          missing_course_ids: result.courseIds
        }
      };
    case "SUBSCRIPTION_REQUIRED":
      return {
        statusCode: 403,
        body: { error: "subscription_required" }
      };
  }
}

export class EnrollmentController {
  constructor(private readonly useCase: EnrollLearner) {}

  async post(
    request: HttpEnrollmentRequest
  ): Promise<HttpEnrollmentResponse> {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "unauthenticated" } };
    }
    const courseId = request.params.course_id;
    if (
      typeof courseId !== "string" ||
      !/^[A-Za-z0-9_-]{1,80}$/.test(courseId)
    ) {
      return { statusCode: 400, body: { error: "invalid_course_id" } };
    }

    try {
      const result = await this.useCase.execute({
        learnerId: request.principal.learnerId,
        courseId
      });
      return present(result);
    } catch (error) {
      if (error instanceof EntitlementUnavailableError) {
        return {
          statusCode: 503,
          body: { error: "dependency_unavailable" }
        };
      }
      throw error; // General error middleware handles and logs safely.
    }
  }
}
```

**Responsibilities of this code:**

1. **Protocol decode/validation:** route parameter must be a string matching the accepted pattern.
2. **Trust boundary:** `learnerId` comes from the authenticated `principal`, never copied from a client-sent body.
3. **Input mapping:** `course_id` becomes `courseId` in the command.
4. **Output mapping:** `ENROLLED` becomes HTTP 201 and JSON `enrollment_id`; `COURSE_CLOSED` becomes HTTP 409.
5. **Infrastructure error mapping:** entitlement timeout is not faked as `SUBSCRIPTION_REQUIRED`.

The ID pattern, HTTP 403/409 choices, and JSON structure are **API conventions of this example**. If an organization uses UUIDs, accented paths, or GraphQL, the adapter must apply the corresponding contract. The domain must remain unaware of HTTP patterns or field names.

### 6.3. Why Is the Controller Still Not "Anemic"?

The controller performs real translation work: validating protocol input, extracting trusted identity, choosing status codes, and presenting errors. It does not need to contain prerequisite eligibility conditions. A controller of a few dozen lines is entirely reasonable when most lines perform boundary mapping.

**Do not** let every adapter copy the entire business workflow just because the controller "already inspects data." When adding a CLI or event consumer, those channels must call the same input port to obtain the same business decisions.

## 7. Outbound SQL Adapter: From Table Rows to Application Facts

Suppose the course catalog is stored in a table with these columns:

```text
course_id                TEXT
is_open                  SMALLINT    -- 0 or 1
requires_subscription    SMALLINT    -- 0 or 1
required_course_ids_json TEXT        -- e.g. '["intro", "foundations"]'
```

This schema belongs to the **storage model**, not the domain model. Passing `is_open: number` or `required_course_ids_json: string` into the use case just because the SQL driver returns them leaks technical details.

### 7.1. Data Mapping Requires Validation, Not Just Type Casting

```ts
// enrollment/adapters/persistence/sql-course-catalog.ts
import {
  type CourseCatalog,
  type CourseAdmission
} from "../../application/enrollment-ports";

type CourseRow = Readonly<{
  course_id: string;
  is_open: 0 | 1;
  requires_subscription: 0 | 1;
  required_course_ids_json: string;
}>;

type CourseTable = {
  findRowById(courseId: string): Promise<CourseRow | null>;
};

export class CourseDataMappingError extends Error {
  constructor() {
    super("Invalid course data from persistence");
  }
}

function decodeRequiredIds(raw: string): readonly string[] {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new CourseDataMappingError();
  }
  if (
    !Array.isArray(value) ||
    !value.every(
      (id) => typeof id === "string" && id.trim().length > 0
    )
  ) {
    throw new CourseDataMappingError();
  }
  // Accepts a valid list; whether deduplication or ordering
  // is needed is specified by the domain.
  return value as string[];
}

export class SqlCourseCatalog implements CourseCatalog {
  constructor(private readonly table: CourseTable) {}

  async findById(courseId: string): Promise<CourseAdmission | null> {
    const row = await this.table.findRowById(courseId);
    if (row === null) return null;

    if (
      row.is_open !== 0 && row.is_open !== 1 ||
      row.requires_subscription !== 0 &&
      row.requires_subscription !== 1
    ) {
      throw new CourseDataMappingError();
    }

    return {
      courseId: row.course_id,
      openForEnrollment: row.is_open === 1,
      requiresSubscription: row.requires_subscription === 1,
      requiredCourseIds: decodeRequiredIds(row.required_course_ids_json)
    };
  }
}
```

Here, `CourseTable` represents the query layer controlled by the SQL adapter, not an application output port. `SqlCourseCatalog` is the outer implementation of `CourseCatalog`. In a real project, `CourseTable` may be backed by a specific driver or ORM.

**Key mapping principles:**

- `NULL`/not found must be distinguished from database timeouts or corrupted JSON.
- `0/1` codes map to booleans, and JSON strings decode into strongly typed ID lists.
- Parse failures must **not** turn into an empty prerequisite list; doing so could open enrollment contrary to policy.
- A repository/query adapter must use parameterized queries, bound data size, and handle driver errors; never concatenate untrusted IDs into SQL strings.
- If data structure is corrupted or incompatible with the schema, the system must error and observe; never "fix" it by altering policy.

Another way to organize this is to make the persistence mapper a pure function `courseRowToAdmission(row)` inside the adapter and unit-test it directly. It still belongs to the outer layer even though it is pure, because it knows the database schema.

### 7.2. Write Adapters Must Also Uphold Contracts at Write Time

In `EnrollmentStore.registerOnce`, a separate read followed by an `INSERT` does not protect against two concurrent requests. The SQL adapter must execute an **atomic unique write/transaction** and translate the outcome into `EnrollmentReceipt`:

```ts
// enrollment/adapters/persistence/sql-enrollment-store.ts
import {
  type EnrollmentStore,
  type EnrollmentReceipt
} from "../../application/enrollment-ports";

type RegistrationRow = Readonly<{
  enrollment_id: string;
}>;

type EnrollmentTable = {
  findByLearnerAndCourse(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationRow | null>;

  // An atomic DB-implemented operation backed by a unique constraint.
  insertIfAbsent(input: {
    learnerId: string;
    courseId: string;
  }): Promise<
    | Readonly<{ status: "inserted"; row: RegistrationRow }>
    | Readonly<{ status: "duplicate"; row: RegistrationRow }>
  >;
};

export class SqlEnrollmentStore implements EnrollmentStore {
  constructor(private readonly table: EnrollmentTable) {}

  async findExisting(learnerId: string, courseId: string) {
    const row = await this.table.findByLearnerAndCourse(
      learnerId,
      courseId
    );
    return row === null ? null : { enrollmentId: row.enrollment_id };
  }

  async registerOnce(input: {
    learnerId: string;
    courseId: string;
  }): Promise<EnrollmentReceipt> {
    const result = await this.table.insertIfAbsent(input);
    return {
      kind: result.status === "inserted" ? "CREATED" : "ALREADY_EXISTS",
      enrollmentId: result.row.enrollment_id
    };
  }
}
```

**`insertIfAbsent` in this example is a capability the DB adapter must execute genuinely atomically**, not a guarantee gained merely from the function name. It must use a unique constraint/transaction or equivalent mechanism; on duplicate, it returns the existing record's ID without fabricating an ID. If the product needs to emit an event after a new enrollment, storing the event/outbox in the same transaction must be part of the persistence contract and implementation.

The adapter must not decide "can a closed course be enrolled in?" when the use case owns that rule. However, the adapter **must** enforce the storage guarantees required by the use case contract.

## 8. Outbound API Adapter: Preventing Provider Terminology from Leaking into Policy

The subscription service is an independent system returning payloads such as:

```json
{"state":"enabled","plan_code":"learning_plus","expires_at":"2027-03-01T00:00:00Z"}
```

The use case does not need to understand `plan_code` or `expires_at` if the subscription system is responsible for determining active entitlement. It only needs a confirmed answer: **is the learner permitted to access this course?**

### 8.1. Normalizing Return Types from External APIs

```ts
// enrollment/adapters/subscription/subscription-api-entitlements.ts
import {
  type SubscriptionEntitlements,
  EntitlementUnavailableError
} from "../../application/enrollment-ports";

type ProviderReply =
  | Readonly<{
      status: 200;
      payload: Readonly<{
        state: "enabled" | "disabled" | "pending";
        plan_code: string;
      }>;
    }>
  | Readonly<{ status: 404 }>
  | Readonly<{ status: 429 | 500 | 503 }>;

type SubscriptionApiClient = {
  lookupEntitlement(
    learnerId: string,
    courseId: string
  ): Promise<ProviderReply>;
};

export class SubscriptionApiEntitlements
  implements SubscriptionEntitlements {
  constructor(private readonly api: SubscriptionApiClient) {}

  async hasAccess(
    learnerId: string,
    courseId: string
  ): Promise<boolean> {
    let reply: ProviderReply;
    try {
      reply = await this.api.lookupEntitlement(learnerId, courseId);
    } catch {
      // Timeouts, network errors, or provider parse failures do not mean
      // the learner lacks entitlement.
      throw new EntitlementUnavailableError();
    }

    if (reply.status === 200) {
      // Example: provider confirms enabled grants access,
      // disabled/pending means no active access yet.
      return reply.payload.state === "enabled";
    }
    if (reply.status === 404) {
      // ONLY valid if the provider contract specifies
      // 404 = no entitlement for this learner/course.
      return false;
    }
    // 429/5xx = external failure, must not become access denial.
    throw new EntitlementUnavailableError();
  }
}
```

**Important condition:** Treating HTTP 404 as "no entitlement" is valid **only under the specific provider's contract**. In another API, 404 might mean a wrong route or an uncreated resource caused by an integration bug; interpretation must be verified, never guessed from status numbers.

Similarly, `pending` may mean awaiting payment verification rather than "permanently unauthorized." If business logic needs to distinguish a pending state, an output port `hasAccess(): boolean` is too narrow and must be replaced with a result type like `ACTIVE | PENDING | INACTIVE`. **An adapter must not discard a state that the use case truly needs for its decision.**

### 8.2. Units, Currencies, and Time Are High-Risk Conversions

Beyond field names, adapters handle other mismatches:

| External data | Conversion risk | What the inner contract should specify |
| --- | --- | --- |
| Monetary string `"125000"` or cents | Wrong unit, floating-point precision loss | Currency, unit, rounding rules; prefer integers/`Money` |
| ISO timestamp with timezone | Confusing UTC instant with local time | Explicit instant type, normalized to UTC at boundary |
| Calendar date `2027-03-01` | Confusing a "day" with an "instant" | Business timezone and date-calculation rules |
| Vendor state `enabled/pending/disabled` | Losing critical business states | Neutral enum/result, explicit mapping |
| JSON with new or missing fields | Silent bad defaults, hidden behavior shifts | Schema validation, backward-compatibility handling |
| Phone numbers/IDs with special characters | Incorrect normalization causing collisions or changing identity | Verified normalization rules |
| `HTTP 429` | Turning quota errors into "no data" | Transient failure distinct from negative business result |

The adapter is responsible for **converting representations**. Yet which values are valid or which thresholds are meaningful still belong to the **domain/value objects**; for instance, an adapter does not decide a 5% discount merely while converting currency units.

## 9. Passing Errors Across Boundaries Without Corrupting Semantics

A technical error is not synonymous with a business decision.

| What the adapter observes | What it must return to the application | What it must NOT do |
| --- | --- | --- |
| DB has no course row | `null` per `CourseCatalog` contract | Guess "course is closed" |
| DB timeout | Transient retrieval error or uncertain outcome | Return `null` as if no data exists |
| Provider returns "no entitlement" per contract | `false` or `INACTIVE` status | Throw a system error if that is a valid outcome |
| Provider HTTP 429/503 | Temporary external service error | Return `false` as "learner lacks entitlement" |
| JSON response fails schema | Data/protocol error | Cast `as any` and let the domain deal with it |
| Unique constraint reports existing record | `ALREADY_EXISTS` with true ID if contract allows | Treat every unique violation as "already enrolled" |
| HTTP request has malformed ID | HTTP 400; do not call use case | Call repository hoping SQL rejects it |

Some errors can be further classified, such as service-to-service authentication errors, credential configuration mistakes, or non-retryable failures. Normalize only into error categories the use case **needs to choose behavior**; keep provider details in controlled logs/telemetry for diagnostics.

### 9.1. Do Not Handle Every Exception with the Same Branch

```ts
// Anti-pattern: hides outages and alters business decisions.
async function hasAccessBad(
  api: SubscriptionApiClient,
  learnerId: string,
  courseId: string
): Promise<boolean> {
  try {
    const reply = await api.lookupEntitlement(learnerId, courseId);
    return reply.status === 200 &&
      reply.payload.state === "enabled";
  } catch {
    return false; // Network errors become enrollment rejections!
  }
}
```

To fix this, **distinguish** confirmed lack of entitlement from inability to fetch information. If the business has a fallback policy when the provider is disrupted, that fallback policy must be explicitly stated in the application/domain, never an unprompted reflex inside the adapter.

### 9.2. Errors After Commit Can Yield Uncertain Outcomes

Suppose `registerOnce` sends a command to the database, the database commits successfully, and the connection drops before returning the response. The adapter does not always have enough information to conclude "not written." If the client retries, storage needs a unique constraint/receipt and the use case must define behavior when the record already exists.

No exception mapping alone guarantees **exactly-once**. Side effects like charging payments or sending emails especially require idempotency keys, reconciliation, and appropriate intermediate states. Proper error translation is necessary for safe handling, but does not replace transaction design.

## 10. Adapters for Events and Asynchronous Formats

REST and SQL are not the only places with data conversion. An event consumer is also an inbound adapter—for example, when the learning system receives a prerequisite-completion event from another service.

A message might contain:

```json
{
  "event_type": "CourseCompleted",
  "schema_version": 2,
  "event_id": "evt-38",
  "occurred_at": "2027-03-01T09:00:00Z",
  "payload": {
    "learner_id": "learner-17",
    "course_id": "intro"
  }
}
```

The event consumer must:

1. Check event type, schema version, and source authenticity.
2. Parse timestamps/IDs per the producer contract.
3. Convert data into an **application command/query**; never pass raw broker messages into the domain.
4. Apply deduplication/idempotency since messages may be redelivered.
5. Ack/nack/retry/dead-letter per broker semantics and error-handling policy.

**Critical trap:** "Receiving an event" does not automatically mean "every business fact inside the event is valid and verified." Depending on trust boundaries, the application may need to query an authoritative source before updating its own state.

### 10.1. Outbound Events Have Their Own Format

An application domain event like `EnrollmentRegistered({enrollmentId})` can be written as an outbox record. A publisher adapter converts it into a JSON schema, adds metadata (event ID, timestamp, schema version), and sends it to the broker. Topic names, partition keys, and retry strategies do not need to leak back into aggregates.

Do not call the broker directly inside `Enrollment.register()` just to "send notifications quickly." If domain state has not committed or the broker fails, other systems could observe false state. Choose a transactional outbox or stateful, recoverable workflows as required.

## 11. Presenters and Output Model Transformations

Inbound adapters often work in **two directions**: converting a request into use case input, then converting output into a protocol response. When presentation rules grow complex, extract a **presenter** from the controller:

```ts
// enrollment/adapters/http/enrollment-presenter.ts
import { type EnrollResult } from
  "../../application/enroll-learner";

export function toEnrollmentHttpBody(result: EnrollResult): unknown {
  switch (result.kind) {
    case "ENROLLED":
      return {
        enrollment_id: result.enrollmentId,
        status: "enrolled"
      };
    case "ALREADY_ENROLLED":
      return {
        enrollment_id: result.enrollmentId,
        status: "already_enrolled"
      };
    case "MISSING_PREREQUISITES":
      return {
        error: "missing_prerequisites",
        missing_course_ids: result.courseIds
      };
    case "COURSE_NOT_FOUND":
      return { error: "course_not_found" };
    case "COURSE_CLOSED":
      return { error: "course_closed" };
    case "SUBSCRIPTION_REQUIRED":
      return { error: "subscription_required" };
  }
}
```

This is an example of a **pure adapter presenter**. Creating a separate class makes sense only when mapping is complex or shared across routes. If the controller is already clear, a local `present` function as in section 6 is sufficient.

Do not put completion-percentage calculations, prerequisite checks, or entitlement decisions inside the presenter. The presenter only decides **how to present an already-determined outcome**.

### 11.1. Distinguish API DTOs from Application Responses

Intentionally give them separate names:

- `EnrollResult`: output model belonging to the application.
- `EnrollmentHttpResponse`: HTTP representation belonging to the adapter.
- `CourseRow`: persistence representation belonging to the SQL adapter.
- `ProviderReply`: representation of an external service.

The fact that these types hold similar data is not "duplicate code" to eliminate by sharing a single class. They have **independent reasons to change**. Using `CourseRow` as an HTTP response for convenience can cause a database schema change to accidentally alter the public API and leak unneeded data.

## 12. Testing Mappings at the Exact Boundary

You do not need to start a database or HTTP server to test most type conversions. Adapter unit tests verify **mapping, schemas, and outcomes**; use case unit tests verify **rules/orchestration**; integration tests verify **real protocols and mechanisms**.

### 12.1. Unit Testing the HTTP Adapter with a Fake Input Port

```ts
// enrollment/adapters/http/enrollment-controller.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { type EnrollLearner } from
  "../../application/enroll-learner";
import { EnrollmentController } from "./enrollment-controller";

test("reads authenticated learner ID and converts result to JSON", async () => {
  let calls = 0;
  const useCase: EnrollLearner = {
    execute: async (command) => {
      calls++;
      assert.deepEqual(command, {
        learnerId: "learner-7",
        courseId: "clean-architecture"
      });
      return { kind: "ENROLLED", enrollmentId: "enr-314" };
    }
  };

  const response = await new EnrollmentController(useCase).post({
    params: { course_id: "clean-architecture" },
    principal: { learnerId: "learner-7" }
  });

  assert.deepEqual(response, {
    statusCode: 201,
    body: {
      enrollment_id: "enr-314",
      status: "enrolled"
    }
  });
  assert.equal(calls, 1);
});

test("invalid route is rejected before use case", async () => {
  const useCase: EnrollLearner = {
    execute: async () => {
      throw new Error("Must not call application");
    }
  };
  const response = await new EnrollmentController(useCase).post({
    params: { course_id: { injected: true } },
    principal: { learnerId: "learner-7" }
  });
  assert.deepEqual(response, {
    statusCode: 400,
    body: { error: "invalid_course_id" }
  });
});
```

The first test proves the adapter converts `course_id` to `courseId`, passes identity from the trusted principal, and presents the result in the right JSON shape. The second proves wrongly typed data never enters the application.

**Limits of fakes:** this test does not verify that real tokens are checked by authentication middleware, how the HTTP framework parses routes, or that responses serialize properly; integration tests of the HTTP adapter and middleware are required.

### 12.2. Unit Testing the SQL Mapper with a Fake Table

```ts
// enrollment/adapters/persistence/sql-course-catalog.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  CourseDataMappingError,
  SqlCourseCatalog
} from "./sql-course-catalog";

test("valid SQL row converts to application facts", async () => {
  const adapter = new SqlCourseCatalog({
    findRowById: async () => ({
      course_id: "clean-architecture",
      is_open: 1,
      requires_subscription: 0,
      required_course_ids_json: '["intro","design"]'
    })
  });

  assert.deepEqual(await adapter.findById("clean-architecture"), {
    courseId: "clean-architecture",
    openForEnrollment: true,
    requiresSubscription: false,
    requiredCourseIds: ["intro", "design"]
  });
});

test("corrupted prerequisite JSON must not be treated as empty", async () => {
  const adapter = new SqlCourseCatalog({
    findRowById: async () => ({
      course_id: "clean-architecture",
      is_open: 1,
      requires_subscription: 0,
      required_course_ids_json: '{"invalid":true}'
    })
  });

  await assert.rejects(
    adapter.findById("clean-architecture"),
    CourseDataMappingError
  );
});
```

A proper mapper must preserve data meaning. This test catches a dangerous regression: malformed JSON must never silently turn into "no prerequisites required." Use case tests with a fake `CourseCatalog` cannot replace this mapper test.

### 12.3. Unit Testing the Provider Adapter: Technical vs. Business

```ts
// enrollment/adapters/subscription/subscription-api-entitlements.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EntitlementUnavailableError
} from "../../application/enrollment-ports";
import {
  SubscriptionApiEntitlements
} from "./subscription-api-entitlements";

test("provider enabled maps to permitted", async () => {
  const adapter = new SubscriptionApiEntitlements({
    lookupEntitlement: async () => ({
      status: 200,
      payload: { state: "enabled", plan_code: "learning_plus" }
    })
  });
  assert.equal(await adapter.hasAccess("learner-7", "advanced"), true);
});

test("provider 503 must not map to unauthorized", async () => {
  const adapter = new SubscriptionApiEntitlements({
    lookupEntitlement: async () => ({ status: 503 })
  });
  await assert.rejects(
    adapter.hasAccess("learner-7", "advanced"),
    EntitlementUnavailableError
  );
});
```

### 12.4. Use Case and Integration Testing

Unit tests of `EnrollLearnerInteractor` should use fake `CourseCatalog`, `LearningProgress`, `SubscriptionEntitlements`, and `EnrollmentStore` to verify:

- Missing courses trigger no write operations.
- Closed courses do not trigger prerequisite checks if policy prefers failing early.
- Missing prerequisites return the list of courses to complete.
- Free courses do not call the subscription service.
- `EntitlementUnavailableError` is not converted into `SUBSCRIPTION_REQUIRED`.
- When `registerOnce` returns `ALREADY_EXISTS` due to concurrent requests, the use case returns the duplicate status and stored ID.

Outer integration tests must verify:

1. SQL queries/ORM map accurately against the real schema and handle `NULL`, JSON, and transactions.
2. Unique constraints actually prevent duplicate records when two requests execute concurrently.
3. HTTP authentication middleware actually verifies principals rather than trusting spoofed headers.
4. The subscription API client decodes versions/statuses/schemas and timeouts per the provider contract.
5. Events/outbox entries, if present, are stored in the same transaction and published after commit; consumers handle duplicates.

Do not treat "passing tests with a mock driver" as proof that the real database preserves atomicity. **Each test level proves a different commitment**.

## 13. Checking Dependency Direction via Source Code Structure

One *possible* directory structure:

```text
src/
  enrollment/
    domain/
      prerequisite-policy.ts
    application/
      enroll-learner.ts
      enrollment-ports.ts
      enroll-learner-interactor.ts
    adapters/
      http/
        enrollment-controller.ts
      persistence/
        sql-course-catalog.ts
        sql-enrollment-store.ts
      subscription/
        subscription-api-entitlements.ts
  bootstrap/
    main.ts
```

This is an example organized **by capability and responsibility level**, not a mandate to have an exact directory count or every file type for every feature.

In `bootstrap/main.ts`:

```ts
// Illustrative composition root — concrete clients configured externally.
const courses = new SqlCourseCatalog(courseTable);
const progress = new SqlLearningProgress(progressTable);
const entitlements = new SubscriptionApiEntitlements(subscriptionClient);
const enrollments = new SqlEnrollmentStore(enrollmentTable);

const interactor = new EnrollLearnerInteractor(
  courses,
  progress,
  entitlements,
  enrollments
);
const controller = new EnrollmentController(interactor);
```

Variables `courseTable`, `progressTable`, `subscriptionClient`, `enrollmentTable`, and class `SqlLearningProgress` are real implementations/wiring to be supplied in the application; this example is not a standalone executable program. Only the **composition root** knows both the application and concrete adapters in order to wire them.

### 13.1. Table of Allowed and Disallowed Imports

| File | Appropriate imports | Should NOT import |
| --- | --- | --- |
| `domain/prerequisite-policy.ts` | Value objects / pure domain functions | HTTP framework, ORM, application interactor |
| `application/enroll-learner-interactor.ts` | Domain + application ports | SQL adapter, `fetch` for vendor APIs, `res.status` |
| `adapters/http/enrollment-controller.ts` | Application input port/result | SQL driver, progress table details |
| `adapters/persistence/sql-course-catalog.ts` | Application output port + SQL driver | HTTP controller, course eligibility policy |
| `adapters/subscription/...` | Application output port + SDK/API client | End-user HTTP response structure |
| `bootstrap/main.ts` | Interactor and concrete adapters | Rewritten prerequisite completion rules |

You can use dependency-cruiser, import boundary lint rules, or dependency-graph checks in CI to prevent a change from accidentally introducing ORM models into the application. Upholding the Dependency Rule must be **evaluated on actual imports**, not just folder names.

## 14. Common Anti-Patterns

| Anti-pattern | Consequence | Direction for change |
| --- | --- | --- |
| Controller both parses JSON and evaluates prerequisites | Logic tied to HTTP and duplicated in CLI/events | Controller only translates input; domain decides |
| Application accepts `Express.Request` or `PrismaCourse` | Outer dependencies; framework edits affect policy | Commands, DTOs, and ports owned by application |
| Sharing DB row as HTTP response | Exposes schema, excess data, cross-layer coupling | Map to output model then presentation DTO |
| SQL adapter decides `COURSE_CLOSED` from multiple business rules | Policy scattered and hard to unit test | Adapter returns facts; use case/domain evaluates |
| `catch { return false; }` around provider | Timeouts become business rejections | Separate technical errors from negative states |
| Parsing corrupted JSON as empty array | Bypasses prerequisites | Raise data mapping error and investigate data |
| Adapter forwards entire SDK DTO through interface | Fails to form a real anti-corruption boundary | Choose minimal types matching application needs |
| Calling provider before commit then reporting success | Side effects may occur even if business state isn't saved | Consistent outbox/workflow |
| Creating pointless wrappers around every function | More code without reducing coupling | Create adapters at real conversion/dependency boundaries |
| Adapter retries payment writes without idempotency | Duplicate side effects, loss of reconciliation | Define retries, idempotency, and unknown outcomes |
| Hiding schema errors with `as any` casts | Data errors surface deep in the domain | Validate schema at boundary, normalize results |
| Treating `INSERT` as the entirety of enrollment logic | Ignores invariants, concurrency, and events | Use case decides; adapter commits with clear guarantees |

## 15. Exercise: Swapping a Data Port Without Modifying Business Rules

A course-selling platform currently uses an internal database to confirm payments. Now the team must integrate an external payment service returning:

```json
{
  "payment_ref": "pay-108",
  "result_code": "SETTLED",
  "amount_minor": "125000",
  "currency": "VND",
  "processed_at": "2027-04-10T09:30:00Z"
}
```

The **Activate Course After Payment** use case only needs to know whether a payment has been confirmed successful, matches the right payer/order, and matches the expected amount. Payment ownership facts must come from an authoritative source; it is unsafe to conclude solely from `payment_ref` or a status string sent by the client.

### Practice Tasks

1. Propose an application output port reflecting **payment verification needs**, without copying the entire provider API.
2. Specify how `SETTLED`, `PENDING`, `DECLINED`, and error/timeout responses map to contract results or errors.
3. Normalize `amount_minor` with the exact currency and unit; do not assume every currency has two decimal places.
4. Separate verifying payment facts from the **rule deciding whether the course may be activated**.
5. Specify how to handle receiving a paid webhook before the enrollment/order record has been persisted.
6. Write one fake adapter test and one integration/contract test for the external API.

### Reference Solution Approach

Assume the provider **explicitly specifies** that `amount_minor` for VND in this API represents the currency unit accepted by the internal system (do not assume this rule for other providers by default). A contract could look like:

```ts
// application/ports/payment-confirmation.ts
export type VerifiedPayment =
  | Readonly<{
      status: "CONFIRMED";
      transactionId: string;
      amountVnd: number;
      enrollmentId: string;
    }>
  | Readonly<{ status: "PENDING" }>
  | Readonly<{ status: "DECLINED" }>;

export interface PaymentConfirmationReader {
  findVerifiedPayment(
    paymentReference: string
  ): Promise<VerifiedPayment>;
}
```

The payment adapter must **verify response authenticity, how the transaction links to an enrollment, and currency units**, safely validate numeric amount format, and map to `VerifiedPayment`. If the provider only supplies `payment_ref` without identifying the transaction owner and matching enrollment, the adapter cannot fabricate `enrollmentId`; an authoritative lookup mechanism must be added before asserting that payment is verified.

The use case uses verified facts to decide whether to activate the course and saves state using an appropriate repository/transaction. `PENDING` cannot be turned into `DECLINED` just to simplify UI display. If the provider times out, represent an outage or uncertain outcome, **never** return `DECLINED`.

If webhooks can be redelivered, consumers use event IDs/idempotency keys and transactions to avoid activating multiple times. If payment arrives before enrollment, design a pending reconciliation state or retry queue rather than forcing fake domain records.

## 16. Review Checklist for Data Conversion in Adapters

1. **Clear boundaries:** Which representations belong to HTTP, SQL, SDK, or events, and which belong to application/domain?
2. **Correct dependency direction:** Do domain/application import frameworks, drivers, or provider DTOs?
3. **Clean inputs:** Are routes, queries, headers, and bodies decoded and format-checked before the use case?
4. **Trusted identity:** Does the caller ID come from an authenticated source rather than an arbitrary client-declared field?
5. **Neutral outputs:** Does the use case return business outcomes while adapters decide HTTP statuses, JSON fields, and display formats?
6. **Lossless semantic mapping:** Are important enums/provider statuses accurately represented rather than silently collapsed?
7. **Data units:** Are money, timestamps, timezones, ID formats, and encodings governed by explicit conversion rules?
8. **Schema mismatches:** Are malformed JSON, missing fields, and unexpected values handled transparently without dangerous defaults?
9. **Distinguished errors:** Are not-found, business rejection, timeout, and commit-unknown kept distinct?
10. **Contractual writes:** Are unique constraints, transactions, versions, and events/outbox protected by the storage adapter?
11. **Tested mappers:** Are there unit tests for normal and malformed mappings, plus integration/contract tests against real providers/databases?
12. **No redundant layers:** Does the adapter mark a real conversion/dependency boundary, or is it merely copying an SDK without protecting anything?

## 17. Summary

**The Interface Adapter is the translation layer at Clean Architecture boundaries.** Inbound adapters convert HTTP/CLI/events into application commands/queries and present outcomes per protocol. Outbound adapters convert application port calls into SQL/API/SDK operations and translate external data and errors back into neutral models.

**Technical conversion** covers parsing, serialization, schema validation, field-name mapping, data types, units, error codes, and protocols. **Business decisions** cover checking whether a course is open, prerequisites are met, aggregate states are valid, and an action is permitted. These two groups support each other yet have **different reasons to change**, so they should not live together in one huge controller or repository.

When boundaries are properly separated, you can replace REST with GraphQL, SQL with another datastore, or swap subscription providers **without modifying confirmed policies**. Use cases continue orchestrating via input/output ports, the domain continues enforcing rules, and the composition root wires concrete adapters under the Dependency Rule.

Review question to keep in mind: **"If a provider renames a field, JSON data changes shape, or the HTTP framework changes how responses are returned, do the domain or use cases have to change?"** If the answer is yes even though business policy did not change, that conversion likely belongs back in an adapter.
