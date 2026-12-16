# Distinguishing Contract-Implementing Adapters from Subsystem-Hiding Facades

## 1. Both Classes "Wrap" an External System, Yet Wrap for What Purpose?

A training platform needs to determine whether a learner **has passed a course** before allowing a certificate request. Learning records are managed by a vendor LMS. To fetch learning history, a client must obtain an access token, send multiple paginated requests, and interpret result codes such as `P`, `F`, and `W`.

The development team proposes two class names:

- `LearningHubFacade`: exposes a single method returning all learning attempt rows, hiding the SDK's token-fetching and pagination steps.
- `LearningHubCourseAttemptAdapter`: implements the `CourseAttemptHistory` contract required by the use case, translating LMS data and status codes into the application model.

Both act as intermediaries. However, they solve **two different design problems**:

An **Adapter** helps **a component fulfill a contract expected by the consumer**. In Clean Architecture, an outbound adapter typically implements a *port owned by the application* and translates calls, data, and errors across the boundary. An inbound adapter turns HTTP, CLI, or events into a use case's input port.

A **Facade** helps **simplify using a subsystem** via a convenient interface, hiding internal classes/methods and call sequences within that subsystem. A facade may still speak the vendor's language; by itself, it guarantees neither that the contract belongs to the application nor that source dependencies have been inverted.

> **Core point:** An adapter emphasizes **compatibility with a contract to be fulfilled**; a facade emphasizes **reducing complexity when interacting with a subsystem**. They can appear together, or be handled by a single class when appropriate, yet they are not always interchangeable names.

For Clean Architecture, the decisive question is not "is there already a wrapper class?", but rather: **"Can the inner policies stay unchanged when the external SDK, database, or framework is replaced?"**

## 2. Definitions Viewed Through Intent, Responsibility, and Ownership

### 2.1. Adapter: Matching an Interface Expected by the Consumer

In the Adapter pattern, the caller expects one interface (*target*), while the reused system (*adaptee*) exposes a different interface. The adapter translates operations between both sides.

For example, the application defines:

```ts
interface CourseAttemptHistory {
  findAttempts(learnerId: string, courseId: string):
    Promise<readonly CourseAttempt[]>;
}
```

Yet the LMS SDK only provides `fetchResultsPage(token, learnerRef, courseRef, cursor)`. An adapter implements `findAttempts` using the SDK, normalizes fields, and returns `CourseAttempt` values that the application understands.

In **Clean Architecture**, source dependency direction is especially crucial: the port lives on the application side, while the adapter lives in the outer ring. The adapter imports the port contract; the port never imports SDK or adapter classes.

### 2.2. Facade: A Convenient Entry Point for an Entire Subsystem

A facade is a higher-level interface hiding multiple objects and steps of a subsystem. For instance, underneath sit `VendorAuthClient`, `VendorAttemptClient`, and pagination mechanics. The facade exposes:

```ts
interface VendorLearningFacade {
  getAllAttemptRows(
    learnerRef: string,
    courseRef: string
  ): Promise<readonly VendorAttemptRow[]>;
}
```

Callers no longer need to know that every fetch requires acquiring a token, managing cursors, and stitching pages. Yet if the facade still returns `VendorAttemptRow` with `result_code: "P"`, it remains a **convenience interface in the vendor's language**, not an application contract.

### 2.3. Comparison Table

| Dimension | Adapter | Facade |
| --- | --- | --- |
| **Primary intent** | Make a source/technology fulfill an interface required by a consumer | Provide a simple entry point for a multi-step/multi-component subsystem |
| **Design motivation** | Two interfaces mismatch in names, types, semantics, or dependency direction | Subsystem callers must know too many classes, calls, and ordering rules |
| **Top-side contract** | Usually owned by the consumer/application in Ports & Adapters | Usually designed for convenient subsystem use; not necessarily owned by the core |
| **Bottom-side target** | May be an SDK, database, client, or facade | Usually multiple internal APIs/clients/classes; can also be simpler |
| **Semantic translation** | Very often needed, especially at anti-corruption boundaries | Possible, though not a defining requirement |
| **Dependency Rule** | Can enforce outer → inner-port dependency direction | Does not establish proper direction if the core still imports a vendor facade |
| **Reducing usage complexity** | Possible, not a mandatory goal | The primary goal |
| **Primary tests** | Contract tests: does the implementation satisfy the port? | Orchestration tests: are subsystem steps hidden accurately? |
| **Swapping vendors** | Core keeps its contract if application semantics remain unchanged | Facade clients may still have to change with the vendor |

The term "adapter" in Clean Architecture is broader than pure GoF Adapter: controllers and presenters are also **interface adapters** because they convert across boundaries. Not every adapter class must explicitly declare `implements SomeInterface`; what matters are responsibility and dependency direction.

## 3. "Wrapper" or "Gateway" Does Not Tell Which Pattern It Is

Names like `Wrapper`, `Gateway`, `Client`, or `Service` merely hint at structural grouping. They do not prove whether a class is an adapter or a facade.

For example:

```ts
// Wrapper: unclear who owns the contract; does not protect the core.
class LearningClientWrapper {
  constructor(private sdk: VendorLearningSdk) {}

  async fetchResults(req: VendorFetchResultsRequest) {
    return this.sdk.fetchResults(req);
  }
}
```

If the use case depends on `VendorFetchResultsRequest` and receives raw SDK DTOs, adding a wrapper does not reduce vendor coupling.

By contrast:

```ts
// Application contract mentions no SDK.
interface CourseAttemptHistory {
  findAttempts(learnerId: string, courseId: string):
    Promise<readonly CourseAttempt[]>;
}
```

When an adapter implements this contract and keeps vendor types entirely outside, the boundary is far more valuable than a wrapper that merely renames a method.

### 3.1. Can One Class Be Both an Adapter and a Facade?

**Yes.** A class that directly implements `CourseAttemptHistory` while also handling token acquisition, pagination, and result-code translation fulfills both the port and subsystem hiding.

This is **not inherently wrong** for a small integration. Split into two classes only when there is a clear reason:

- The SDK interaction workflow is complex enough to merit independent testing/maintenance.
- Multiple different adapters need shared pagination, auth, or provider mechanics.
- Application mapping rules change independently of how the SDK is called.
- The team needs to swap vendors while keeping the port and domain stable.

If a facade only forwards a single client method without reducing complexity, separating it may add only pointless indirection.

### 3.2. A Facade Is Not Where You Hide All Business Decisions

If `LearningHubFacade` starts deciding "is the learner eligible for a certificate?" using score thresholds and platform policy, the facade has taken over entity/domain policy. When LMS data sources change, rules risk being duplicated or drifting unintentionally.

The facade should hide **subsystem usage sequences**, such as acquiring tokens and looping over pages. The domain should decide **which outcome counts as passing** per business requirements. The adapter's job is to **translate vendor representations into concepts the domain understands**.

## 4. Running Example: Verifying Certificate Eligibility

A use case lets learners check whether they are eligible to request a certificate for a course.

**Illustrative business requirements:**

1. Only inspect progress records of an authenticated learner.
2. A course counts as passed if there is **at least one confirmed `PASSED` exam/assessment attempt**.
3. `FAILED` or `IN_PROGRESS` attempts are ineligible; having no assessment history is also ineligible.
4. If LMS data cannot be read, the use case **must not pretend the conclusion is `NOT_ELIGIBLE`**.
5. This flow only **checks eligibility**; it does not issue a PDF or persist a new certificate.

**Provider assumptions** in the example: the API returns rows with `learner_ref`, `course_ref`, `attempt_ref`, and `result_code`, where `P` = passed, `F` = failed, `W` = in progress. These codes and meanings are an illustrative contract and must not be assumed for another LMS without verifying provider documentation.

### 4.1. Data from Three Perspectives

| Perspective | Data type | Responsibility |
| --- | --- | --- |
| **Provider** | `VendorAttemptRow { learner_ref, course_ref, attempt_ref, result_code }` | LMS HTTP/SDK contract |
| **Application/domain** | `CourseAttempt { learnerId, courseId, attemptId, outcome }` | Technology-independent application language |
| **Use case** | `CheckCertificateEligibility.execute({ learnerId, courseId })` | Application request to evaluate eligibility |

The facade can return provider data as `VendorAttemptRow[]`. The adapter implements the port and returns `CourseAttempt[]`. Domain policy applies the rule "at least one passing attempt."

### 4.2. Layering and Dependency Diagram

```mermaid
flowchart LR
    CLIENT["HTTP / CLI"] --> INBOUND["Inbound adapter"]
    INBOUND --> IP["Input port<br/>CheckCertificateEligibility"]
    UC["Application interactor"] --> IP
    UC --> OP["Output port<br/>CourseAttemptHistory"]
    UC --> DP["Domain policy<br/>hasPassingAttempt"]
    ADAPTER["LearningHubCourseAttemptAdapter"] --> OP
    ADAPTER --> FACADE["LearningHubFacade"]
    FACADE --> AUTH["VendorAuthClient"]
    FACADE --> ATTEMPTS["VendorAttemptClient"]
    ROOT["Composition root"] --> INBOUND
    ROOT --> UC
    ROOT --> ADAPTER
    ROOT --> FACADE
```

Solid arrows show **source code dependencies**; at runtime, the application calls the concrete adapter through the port. Both the facade and SDK sit in the outer ring below the adapter. Domain/application **never** import `LearningHubFacade`.

You do not need this exact directory layout to achieve Clean Architecture. What matters is that **ports are defined from inner needs**, while classes touching SDKs depend on ports or are wired by the composition root.

## 5. First Step: Declaring the Port in Application Language

Start from *what the use case needs*, not from the LMS endpoint list. First define data and rules in the domain so the domain never has to import types from the application layer.

### 5.1. Domain Owns Semantics and Rules

```ts
// certificates/domain/course-attempt.ts
export type AttemptOutcome =
  | "PASSED"
  | "FAILED"
  | "IN_PROGRESS";

export type CourseAttempt = Readonly<{
  learnerId: string;
  courseId: string;
  attemptId: string;
  outcome: AttemptOutcome;
}>;

export function hasPassingAttempt(
  attempts: readonly CourseAttempt[]
): boolean {
  return attempts.some((attempt) => attempt.outcome === "PASSED");
}
```

The business rule "just one passing attempt suffices" lives in a pure domain function. It requires no SDK, token, HTTP, or pagination.

### 5.2. Application Port Imports Domain Types and Expresses I/O Needs

```ts
// certificates/application/ports/course-attempt-history.ts
import { type CourseAttempt } from
  "../../domain/course-attempt";

export interface CourseAttemptHistory {
  findAttempts(
    learnerId: string,
    courseId: string
  ): Promise<readonly CourseAttempt[]>;
}

export class CourseAttemptSourceUnavailableError extends Error {
  constructor() {
    super("Course attempt source is unavailable");
  }
}

export class CourseAttemptDataError extends Error {
  constructor() {
    super("Course attempt source returned invalid data");
  }
}
```

This contract takes no tokens, cursors, or page numbers. Each attempt is represented by an ID and a status meaningful to the learning platform. If the provider renames `result_code` to `evaluation_status` or switches REST to gRPC, the core does not need to change merely because the protocol changed.

**Why return a list instead of `hasPassed(): boolean`?** The example wants the "at least one pass" rule inside **domain policy** rather than letting the adapter decide how to interpret history. Another application might require only the latest attempt or a minimum certificate score; that is a new business requirement. If the contract only needs a boolean under a confirmed meaning and the provider owns that policy, a narrower port may also be appropriate.

These two files uphold the **Dependency Rule**: the domain does not import application; application imports domain models; outer adapters import application interfaces and domain types when mapping data.

## 6. Facade: Hiding the Provider Subsystem's Call Sequence

Suppose the LMS SDK has two components:

- `VendorAuthClient.getAccessToken()` to obtain a service-to-service token.
- `VendorAttemptClient.listPage(...)` to fetch one page of attempt history.

The system returns `nextCursor` when more pages remain. Subsystem callers should not have to stitch pages or manage cursors. That is an appropriate job for a facade.

### 6.1. Provider Data Types Appear Only in the Outer Ring

```ts
// certificates/adapters/learninghub/vendor-learning-facade.ts
export type VendorAttemptRow = Readonly<{
  learner_ref: string;
  course_ref: string;
  attempt_ref: string;
  result_code: string;
}>;

export type VendorAttemptPage = Readonly<{
  items: readonly VendorAttemptRow[];
  nextCursor: string | null;
}>;

export interface VendorAuthClient {
  getAccessToken(): Promise<string>;
}

export interface VendorAttemptClient {
  listPage(query: Readonly<{
    accessToken: string;
    learnerRef: string;
    courseRef: string;
    cursor: string | null;
  }>): Promise<VendorAttemptPage>;
}

export class VendorProtocolError extends Error {
  constructor() {
    super("Invalid learning provider paging response");
  }
}
```

Because this is the **adapter/facade contract with the vendor**, names like `Vendor`, `learner_ref`, and `result_code` are appropriate here. Just never leak these types into `CourseAttemptHistory` or use case parameters.

### 6.2. Facade Orchestrating Auth and Pagination

```ts
// certificates/adapters/learninghub/vendor-learning-facade.ts (continued)
export class LearningHubFacade {
  constructor(
    private readonly auth: VendorAuthClient,
    private readonly attempts: VendorAttemptClient,
    private readonly maxPages = 50
  ) {
    if (!Number.isSafeInteger(maxPages) || maxPages < 1) {
      throw new Error("maxPages must be a positive integer");
    }
  }

  async getAllAttemptRows(
    learnerRef: string,
    courseRef: string
  ): Promise<readonly VendorAttemptRow[]> {
    const accessToken = await this.auth.getAccessToken();
    const records: VendorAttemptRow[] = [];
    const seenCursors = new Set<string>();
    let cursor: string | null = null;

    for (let pageIndex = 0; pageIndex < this.maxPages; pageIndex++) {
      const page = await this.attempts.listPage({
        accessToken,
        learnerRef,
        courseRef,
        cursor
      });

      // Minimal validation so incomplete/duplicate results are not
      // produced when the provider breaks its paging contract.
      if (!Array.isArray(page.items)) {
        throw new VendorProtocolError();
      }
      records.push(...page.items);

      if (page.nextCursor === null) return records;
      if (
        typeof page.nextCursor !== "string" ||
        !page.nextCursor.trim() ||
        seenCursors.has(page.nextCursor)
      ) {
        throw new VendorProtocolError();
      }
      seenCursors.add(page.nextCursor);
      cursor = page.nextCursor;
    }

    // Must not return incomplete history as if everything was fetched.
    throw new VendorProtocolError();
  }
}
```

This facade **reduces subsystem usage complexity**: callers do not acquire tokens, manage cursors, merge pages, or detect looping cursors. It **does not yet** convert `P/F/W` codes into `PASSED/FAILED/IN_PROGRESS`.

In a real integration, the transport client must also validate `unknown` JSON payloads before turning them into `VendorAttemptPage`, and handle 401s, token refresh, timeouts, rate limits, and retries per the provider contract. The example above only implements auth + pagination + max-page bounding; it does not claim built-in token refresh/retries or full runtime validation of every field.

### 6.3. Why Doesn't a Facade Automatically Serve as an Application Adapter?

Look at its signature:

```ts
getAllAttemptRows(
  learnerRef: string,
  courseRef: string
): Promise<readonly VendorAttemptRow[]>
```

This interface still returns `VendorAttemptRow`. It is friendlier than the raw SDK, yet **does not match** the application port returning `CourseAttempt[]`. If the application imports the facade, it must understand `result_code`, `learner_ref`, and `attempt_ref`. When the vendor alters its payload, the use case is impacted even though the facade hid pagination.

This difference between **convenience over a subsystem** and **protecting application contracts** is why an adapter above the facade may be needed.

## 7. Adapter: Implementing the Port and Translating Semantics Across the Boundary

The adapter knows two worlds:

- **Inside:** `CourseAttemptHistory`, `CourseAttempt`, and normalized errors owned by the application.
- **Outside:** `LearningHubFacade`, `VendorAttemptRow`, `P/F/W` codes, and vendor connection/protocol errors.

It fulfills the internal contract without inventing the "at least one passing attempt" rule in place of domain policy.

### 7.1. Validated Data Mapping

```ts
// certificates/adapters/learninghub/course-attempt-adapter.ts
import {
  type CourseAttempt
} from "../../domain/course-attempt";
import {
  type CourseAttemptHistory,
  CourseAttemptDataError,
  CourseAttemptSourceUnavailableError
} from "../../application/ports/course-attempt-history";
import {
  LearningHubFacade,
  VendorProtocolError,
  type VendorAttemptRow
} from "./vendor-learning-facade";

function toAttempt(
  row: VendorAttemptRow,
  learnerId: string,
  courseId: string
): CourseAttempt {
  if (
    !row ||
    typeof row.learner_ref !== "string" ||
    typeof row.course_ref !== "string" ||
    typeof row.attempt_ref !== "string" ||
    typeof row.result_code !== "string" ||
    row.learner_ref !== learnerId ||
    row.course_ref !== courseId ||
    !row.attempt_ref.trim()
  ) {
    throw new CourseAttemptDataError();
  }

  switch (row.result_code) {
    case "P":
      return {
        learnerId,
        courseId,
        attemptId: row.attempt_ref,
        outcome: "PASSED"
      };
    case "F":
      return {
        learnerId,
        courseId,
        attemptId: row.attempt_ref,
        outcome: "FAILED"
      };
    case "W":
      return {
        learnerId,
        courseId,
        attemptId: row.attempt_ref,
        outcome: "IN_PROGRESS"
      };
    default:
      // Provider changed enum: must not silently treat as FAILED.
      throw new CourseAttemptDataError();
  }
}

export class LearningHubCourseAttemptAdapter
  implements CourseAttemptHistory {
  constructor(private readonly facade: LearningHubFacade) {}

  async findAttempts(
    learnerId: string,
    courseId: string
  ): Promise<readonly CourseAttempt[]> {
    let rows: readonly VendorAttemptRow[];
    try {
      rows = await this.facade.getAllAttemptRows(
        learnerId,
        courseId
      );
    } catch (error) {
      if (error instanceof VendorProtocolError) {
        throw new CourseAttemptDataError();
      }
      // Provider network/auth/quota errors are normalized.
      // Real adapters should classify retryable vs. non-retryable in more detail.
      throw new CourseAttemptSourceUnavailableError();
    }

    return rows.map((row) => toAttempt(row, learnerId, courseId));
  }
}
```

**Actual responsibilities of this adapter:**

1. **Implements port** `CourseAttemptHistory` defined by the application.
2. **Translates field names** `learner_ref` → `learnerId`, `attempt_ref` → `attemptId`.
3. **Translates confirmed codes** `P/F/W` → `PASSED/FAILED/IN_PROGRESS`.
4. **Verifies returned data belongs to the requested learner/course**, preventing accidental cross-user data mixing.
5. **Distinguishes provider errors** from the business case "learner has no passing attempts yet."
6. **Never returns vendor DTOs** to the application.

This class does not know "one `PASSED` attempt qualifies for a certificate." That is **domain policy**, because the rule can change for business reasons unrelated to the vendor.

### 7.2. Never Silently Discard Business Information

If the provider adds status `R` = revoked or `X` = exempted, mapping them to `FAILED` or dropping them from the array just to keep the code running can cause wrong decisions.

Verify the semantics first:

- If `R` means a prior passing result was revoked, the domain model and eligibility policy may need a new status or rule.
- If `X` means course exemption treated as equivalent to completion, the domain may need an `EXEMPTED` concept.
- If an unknown status indicates a broken provider contract, the adapter should raise a data error rather than returning a fake result.

**Adapters have no authority to invent policy to fill gaps in external contracts.** When information is missing, clarify requirements and update contract/provider tests.

### 7.3. Empty Results, Data Errors, and Network Failures Differ

| Provider situation | Adapter behavior | Use case behavior |
| --- | --- | --- |
| Valid empty list returned | Returns `[]` | Domain determines ineligible |
| Valid `P` row returned | Returns `CourseAttempt(outcome="PASSED")` | Domain decides eligible |
| Unknown status code | Throws `CourseAttemptDataError` | Does not claim "ineligible" |
| Provider timeout or 503 | Throws `CourseAttemptSourceUnavailableError` | Does not make a fake business decision |
| Looping cursor or incomplete pages | Throws `CourseAttemptDataError` | Does not evaluate incomplete history |
| Returns another learner's row | Throws `CourseAttemptDataError` | Protects correctness and privacy |

This is the difference between **translating data** and **evaluating data**. The domain does not need to know whether the provider returned status 200 or token names; it needs confidence that the port supplied meaningful facts.

## 8. Use Case Works Only with Ports and Domain

### 8.1. Application Input Port

```ts
// certificates/application/check-certificate-eligibility.ts
import {
  type CourseAttemptHistory
} from "./ports/course-attempt-history";
import {
  hasPassingAttempt
} from "../domain/course-attempt";

export type EligibilityCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EligibilityResult =
  | Readonly<{ kind: "ELIGIBLE" }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>;

export interface CheckCertificateEligibility {
  execute(input: EligibilityCommand): Promise<EligibilityResult>;
}

export class CheckCertificateEligibilityInteractor
  implements CheckCertificateEligibility {
  constructor(private readonly history: CourseAttemptHistory) {}

  async execute(input: EligibilityCommand): Promise<EligibilityResult> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      throw new Error("Invalid eligibility command");
    }
    const attempts = await this.history.findAttempts(
      input.learnerId,
      input.courseId
    );
    return hasPassingAttempt(attempts)
      ? { kind: "ELIGIBLE" }
      : { kind: "NOT_ELIGIBLE" };
  }
}
```

This is a **read-only** flow. Not every use case needs a `save` repository. Actually issuing a certificate requires another use case handling rule versioning, idempotency, issuance persistence, PDF generation, and an outbox; never treat `ELIGIBLE` as implicitly asserting a certificate was issued.

If business rules also require checking access entitlements or course status, the application can introduce corresponding ports. Eligibility policy can move into a domain service when combining multiple independent concepts.

### 8.2. When an External Facade Is Replaced

Suppose the LMS switches from a REST SDK to a gRPC API with a different pagination mechanism. Then:

- The outer facade or client changes how it calls and stitches pages.
- The adapter updates mapping if provider status codes change.
- The `CourseAttemptHistory` contract and `hasPassingAttempt` domain rule **can remain unchanged** if business meaning stays intact.
- `CheckCertificateEligibilityInteractor` does not need to import a single gRPC type.

That is the goal of Clean Architecture: **changing mechanisms has minimal impact on policy**. If learning policy changes—for example, only accepting passes within 12 months—the domain and possibly data ports should change deliberately rather than forcing old code to stay unchanged at all costs.

## 9. Inbound Adapters Do Not Necessarily Need a Facade

In Clean Architecture, **interface adapters** include controllers/presenters on the incoming side. An HTTP controller is also an adapter because it translates from HTTP language to an input port.

```ts
// certificates/adapters/http/eligibility-controller.ts
import {
  type CheckCertificateEligibility,
  type EligibilityResult
} from "../../application/check-certificate-eligibility";
import {
  CourseAttemptDataError,
  CourseAttemptSourceUnavailableError
} from "../../application/ports/course-attempt-history";

type HttpRequest = Readonly<{
  authenticatedLearnerId: string | null;
  params: Readonly<{ courseId: unknown }>;
}>;

type HttpResponse = Readonly<{
  statusCode: number;
  body: unknown;
}>;

function toHttpResult(result: EligibilityResult): HttpResponse {
  return result.kind === "ELIGIBLE"
    ? { statusCode: 200, body: { eligible: true } }
    : { statusCode: 200, body: { eligible: false } };
}

export class EligibilityController {
  constructor(private readonly useCase: CheckCertificateEligibility) {}

  async get(request: HttpRequest): Promise<HttpResponse> {
    if (request.authenticatedLearnerId === null) {
      return {
        statusCode: 401,
        body: { error: "unauthenticated" }
      };
    }
    if (
      typeof request.params.courseId !== "string" ||
      !/^[A-Za-z0-9_-]{1,80}$/.test(request.params.courseId)
    ) {
      return {
        statusCode: 400,
        body: { error: "invalid_course_id" }
      };
    }

    try {
      const result = await this.useCase.execute({
        learnerId: request.authenticatedLearnerId,
        courseId: request.params.courseId
      });
      return toHttpResult(result);
    } catch (error) {
      if (error instanceof CourseAttemptSourceUnavailableError) {
        return {
          statusCode: 503,
          body: { error: "learning_source_unavailable" }
        };
      }
      if (error instanceof CourseAttemptDataError) {
        return {
          statusCode: 502,
          body: { error: "invalid_learning_source_response" }
        };
      }
      throw error; // General error middleware handles without exposing SDK details.
    }
  }
}
```

The controller needs no separate facade because reading the route parameter and building the response are simple here. If a complex UI required multi-step view-model assembly, a presentation presenter/facade could exist, though it is optional.

### 9.1. Trust Boundary: Do Not Trust Learner IDs from the Client

Assume `authenticatedLearnerId` is supplied by the authentication system, **not an arbitrary value sent by the user in query/headers**. A real HTTP adapter must extract it from a verified security context and enforce tenant/role access rights.

Merely converting an HTTP request into a command does not create security by itself. If users are allowed to specify another learner's ID, the application needs a corresponding authorization policy. Never use a facade or adapter to mask an authorization gap.

## 10. Composition Root: Wiring Adapter, Facade, and Use Case

Actual dependency wiring:

```text
bootstrap
  ├── VendorAuthClient (real SDK/client)
  ├── VendorAttemptClient (real SDK/client)
  ├── LearningHubFacade(auth, attemptClient)
  ├── LearningHubCourseAttemptAdapter(facade)
  ├── CheckCertificateEligibilityInteractor(adapter)
  └── EligibilityController(interactor)
```

Illustrative wiring code:

```ts
// bootstrap/main.ts
const authClient = new VendorAuthHttpClient(authConfig);
const attemptClient = new VendorAttemptHttpClient(apiConfig);

const facade = new LearningHubFacade(authClient, attemptClient);
const history: CourseAttemptHistory =
  new LearningHubCourseAttemptAdapter(facade);
const eligibility: CheckCertificateEligibility =
  new CheckCertificateEligibilityInteractor(history);

const controller = new EligibilityController(eligibility);
```

Concrete clients, configurations, and imports must be supplied in a real app; the snippet illustrates the **composition root**, not a self-contained runnable program. You can use a DI container or wire with `new`; the Dependency Rule does not require a specific DI framework.

Do not let the interactor instantiate `new LearningHubFacade(new VendorAuthClient(...))`, as that forces the application to import vendor details. With wiring like the above, the facade can be replaced while the application contract remains intact.

## 11. Testing: Two Layers with Different Focuses

One benefit of separating the adapter from the facade is testing each kind of commitment cleanly.

### 11.1. Unit Testing the Facade: Auth and Pagination Are Hidden

```ts
// certificates/adapters/learninghub/vendor-learning-facade.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  LearningHubFacade,
  VendorProtocolError,
  type VendorAuthClient,
  type VendorAttemptClient
} from "./vendor-learning-facade";

test("facade acquires one token and stitches two pages of results", async () => {
  let authCalls = 0;
  const cursors: (string | null)[] = [];

  const auth: VendorAuthClient = {
    getAccessToken: async () => {
      authCalls++;
      return "service-token";
    }
  };
  const attempts: VendorAttemptClient = {
    listPage: async (query) => {
      assert.equal(query.accessToken, "service-token");
      assert.equal(query.learnerRef, "learner-1");
      assert.equal(query.courseRef, "course-1");
      cursors.push(query.cursor);

      if (query.cursor === null) {
        return {
          items: [{
            learner_ref: "learner-1",
            course_ref: "course-1",
            attempt_ref: "a-1",
            result_code: "F"
          }],
          nextCursor: "cursor-2"
        };
      }
      return {
        items: [{
          learner_ref: "learner-1",
          course_ref: "course-1",
          attempt_ref: "a-2",
          result_code: "P"
        }],
        nextCursor: null
      };
    }
  };

  const result = await new LearningHubFacade(
    auth,
    attempts
  ).getAllAttemptRows("learner-1", "course-1");

  assert.equal(authCalls, 1);
  assert.deepEqual(cursors, [null, "cursor-2"]);
  assert.deepEqual(
    result.map((row) => row.attempt_ref),
    ["a-1", "a-2"]
  );
});

test("facade detects looping cursor instead of returning partial history", async () => {
  const facade = new LearningHubFacade(
    { getAccessToken: async () => "token" },
    {
      listPage: async () => ({
        items: [],
        nextCursor: "same-cursor"
      })
    }
  );
  await assert.rejects(
    facade.getAllAttemptRows("learner-1", "course-1"),
    VendorProtocolError
  );
});
```

These tests verify the **facade's reason to exist**: keeping callers free from token/cursor loops and preventing partial history on cursor errors. They do not test whether a learner qualifies for a certificate.

### 11.2. Unit Testing the Adapter: Fulfilling the Port

```ts
// certificates/adapters/learninghub/course-attempt-adapter.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  CourseAttemptDataError
} from "../../application/ports/course-attempt-history";
import { LearningHubCourseAttemptAdapter }
  from "./course-attempt-adapter";
import { LearningHubFacade }
  from "./vendor-learning-facade";

test("adapter converts provider codes to application outcomes", async () => {
  const facade = new LearningHubFacade(
    { getAccessToken: async () => "token" },
    {
      listPage: async () => ({
        items: [{
          learner_ref: "learner-1",
          course_ref: "course-1",
          attempt_ref: "a-1",
          result_code: "P"
        }],
        nextCursor: null
      })
    }
  );
  const port = new LearningHubCourseAttemptAdapter(facade);

  assert.deepEqual(
    await port.findAttempts("learner-1", "course-1"),
    [{
      learnerId: "learner-1",
      courseId: "course-1",
      attemptId: "a-1",
      outcome: "PASSED"
    }]
  );
});

test("adapter must not treat unknown status code as FAILED", async () => {
  const facade = new LearningHubFacade(
    { getAccessToken: async () => "token" },
    {
      listPage: async () => ({
        items: [{
          learner_ref: "learner-1",
          course_ref: "course-1",
          attempt_ref: "a-2",
          result_code: "X"
        }],
        nextCursor: null
      })
    }
  );
  await assert.rejects(
    new LearningHubCourseAttemptAdapter(facade)
      .findAttempts("learner-1", "course-1"),
    CourseAttemptDataError
  );
});
```

These tests check the **output port contract and semantic translation**. An adapter returning raw `result_code: "P"` fails to fulfill the port; an adapter interpreting `X` as `FAILED` risks corrupting business decisions.

### 11.3. Unit Testing Domain and Use Case: No Vendor Needed

```ts
// certificates/application/check-certificate-eligibility.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  CheckCertificateEligibilityInteractor
} from "./check-certificate-eligibility";
import {
  type CourseAttemptHistory
} from "./ports/course-attempt-history";

test("eligible when at least one PASSED attempt exists", async () => {
  const history: CourseAttemptHistory = {
    findAttempts: async (learnerId, courseId) => [
      {
        learnerId,
        courseId,
        attemptId: "attempt-1",
        outcome: "FAILED"
      },
      {
        learnerId,
        courseId,
        attemptId: "attempt-2",
        outcome: "PASSED"
      }
    ]
  };
  const result = await new CheckCertificateEligibilityInteractor(
    history
  ).execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });
  assert.deepEqual(result, { kind: "ELIGIBLE" });
});

test("empty history is ineligible", async () => {
  const history: CourseAttemptHistory = {
    findAttempts: async () => []
  };
  const result = await new CheckCertificateEligibilityInteractor(
    history
  ).execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });
  assert.deepEqual(result, { kind: "NOT_ELIGIBLE" });
});
```

Use case unit tests use a fake **application port** without instantiating the facade or SDK. Thus pagination bugs are never confused with bugs in the "at least one pass" rule.

### 11.4. Integration/Contract Tests to Implement Separately

| Component | Commitment to verify against near-real environment |
| --- | --- |
| **VendorAuthClient** | Authentication, token lifecycle, credential errors, secret-handling discipline |
| **VendorAttemptClient** | HTTP statuses, real schemas, cursors, rate limits, responses with new fields |
| **Facade** | Fetching all pages on multi-page datasets, mid-pagination interruptions/errors, page limits |
| **Adapter** | Mapping documented provider codes, learner/course ownership match, unswallowed unknown errors |
| **HTTP controller** | Authenticated session/principal, blocks learner ID spoofing, hides SDK details |
| **End-to-end boundary** | Provider unavailable → temporary failure response; provider empty → ineligible business outcome |

Do not treat a fake provider using made-up responses as proof that the external API actually emits `P/F/W`. Contract integration tests must follow authoritative provider documentation or sandboxes.

## 12. When to Use One Class vs. Two Classes?

### 12.1. Direct Adapter Only

Imagine an SDK with only:

```ts
type Provider = {
  isEnrolled(user: string, course: string): Promise<boolean>;
};
```

And the application needs:

```ts
interface EnrollmentStatusReader {
  isEnrolled(learnerId: string, courseId: string): Promise<boolean>;
}
```

When the SDK already offers a single simple call with matching semantics and no complex sub-workflow, a **direct adapter** suffices:

```ts
class VendorEnrollmentStatusAdapter
  implements EnrollmentStatusReader {
  constructor(private readonly provider: Provider) {}

  isEnrolled(learnerId: string, courseId: string): Promise<boolean> {
    return this.provider.isEnrolled(learnerId, courseId);
  }
}
```

Here the adapter lets the core depend on its own interface. If the provider can throw unnormalized errors, a real implementation must translate errors so the application is not coupled to SDK error types. Adding an extra facade just to forward one call adds no value.

### 12.2. Adapter + Facade When the Subsystem Is Complex

When one application operation requires three clients, tokens, multiple pages, refreshes, and rate-limit handling, a facade organizes the underlying subsystem into a clean interface. The adapter above it handles **application contract** translation, such as result structures and status codes.

This two-class split reflects two relatively independent reasons to change:

- **The facade changes** when the SDK changes authentication or pagination.
- **The adapter changes** when mappings between provider data and business language need adjustment.

The two classes are not completely independent: a provider payload change may touch both. Still, separating responsibilities clarifies **where** to edit and test.

### 12.3. A Facade Without an Adapter?

In outer-layer code, an internal subsystem can be called directly via a facade—for instance, an HTTP adapter using a JSON-rendering facade. That is reasonable as long as the core never depends on that facade.

However, when a **use case needs an external system's capability**, if a facade is SDK-owned and exposes vendor types, letting the core import the facade defeats dependency inversion. The fix is either an adapter implementing the port or the facade itself implementing the application port interface (when suitable). What must be protected are **contracts and dependency direction**, not having two mandatory class names.

### 12.4. One Class Acting as Both Facade and Adapter?

If it **implements an application port** while simplifying a complex subsystem, you can describe it as fulfilling both roles. That works well while the class stays small, cohesive, and testable. Once it grows into a "god gateway" with dozens of unrelated methods, split it along actual needs rather than forcing a single pattern.

## 13. Facade, Adapter, and Anti-Corruption Layer Differ

In large systems, there is also the **Anti-Corruption Layer (ACL)** concept from Domain-Driven Design. An ACL shields a bounded context's domain model from the language and assumptions of another system.

| Concept | Focus | Example in this lesson |
| --- | --- | --- |
| Adapter | Implements a consumer-needed contract and converts interfaces/data across a boundary | `LearningHubCourseAttemptAdapter` implementing `CourseAttemptHistory` |
| Facade | Simplifies using a subsystem | `LearningHubFacade` acquiring tokens and stitching pages |
| Anti-Corruption Layer | Protects the domain model from incompatible external meanings/concepts | Translating `P/F/W` to domain outcomes, classifying errors, handling incompatible versions/models |

An ACL is typically **not just one class**. It may combine adapters, facades, translators, mappers, intermediate value objects, schema validation, and trust policies for external data.

### 13.1. When a Record Lacks a One-to-One Mapping

For instance, a provider sets `student_status = "active"`, whereas in the learning platform's domain, "active" could mean:

- The learner still has an active login account.
- The learner has paid.
- The learner has not yet completed the course.

These three meanings are **not equivalent**. A mapper blindly turning `active` into `ACTIVE` without verifying semantics can cause severe policy bugs. An ACL requires clarifying concepts in **both sides' business languages**, then designing contracted, tested translations.

Likewise, a `getStudent()` facade returning every vendor field fails to protect the domain if the application still inspects `student_status` under vendor conventions.

### 13.2. Do Not Turn the ACL into a Place That Arbitrarily Alters Rules

An ACL can contain fairly involved mapping logic when two models diverge. Even so, **your system's own business decisions**—such as "just one `PASSED` attempt suffices"—should stay owned by the domain. The ACL ensures data entering the domain carries accurate meaning; the domain uses that data to apply policy.

## 14. Design Mistakes and Fixes

| Bad sign | Consequence | Fix |
| --- | --- | --- |
| Use case imports `LearningHubFacade` containing SDK DTOs | Domain/application changes whenever vendor changes | Define application port, implement via adapter; keep facade outside |
| Facade merely forwards each SDK call with an extra layer | No complexity reduced, pointless extra tests | Remove facade if no real multi-step workflow is hidden |
| Adapter returns raw `VendorAttemptRow[]` | Inner contracts polluted by external terms | Map to `CourseAttempt[]` and neutral errors |
| Adapter evaluates "learner is eligible for certificate" | Policy pushed to outer ring | Adapter supplies facts; domain policy decides |
| Facade returns data after 50 pages even though cursor remains | Business conclusions drawn on incomplete history | Raise pagination error, never return truncated history |
| Adapter catches all errors and returns empty array | Timeouts become "ineligible" | Distinguish data errors, availability, and empty results |
| Mapping unknown statuses to `FAILED` | Wrong semantics; hides provider version drift | Raise data error and update contracts deliberately |
| Facade mishandles tokens/secrets outside boundary | Credentials leak into domain or logs | Keep secrets in bootstrap/clients; redact logs |
| Calling provider directly inside entities | Violates Dependency Rule; domain tests require network | Move I/O to adapters behind output ports |
| One facade for all LMS, payment, and email features | Low cohesion; swapping one vendor impacts everything | Split by bounded context or actual capability |
| Testing use cases with fakes only, never pagination/schema | Races and provider errors go undetected | Unit test facade/adapter; integration/contract test real API |
| Creating an interface per SDK method | Abstraction mirrors vendor instead of consumer needs | Name ports after application capabilities |

### 14.1. Misleading Surface Clues

A class ending in `Adapter` that returns `HttpResponse` still violates boundaries if the application must import it. A class ending in `Facade` that implements an application-owned interface and returns only domain types can still function as an adapter.

**Names cannot substitute for checking imports, data types, ownership, and responsibilities.** Check who consumes the class and which kinds of changes force it to change.

## 15. Design Decision Workflow

### Step 1. Start from the Use Case and Needed Facts

Write: "To decide certificate eligibility, the application needs a learner's attempt history for a course." Do not start from the vendor's API endpoint list.

### Step 2. Define the Port on the Inside

For example, `CourseAttemptHistory.findAttempts(learnerId, courseId)` returning `CourseAttempt[]`. Include only fields needed by policy rather than copying every property of `VendorStudentProfile`.

### Step 3. List Language and Interface Differences

Document field names, status codes, ID namespaces, units, timezones, and external errors. Which fields might lose meaning during mapping? Which values require confirmation from the vendor or domain experts?

### Step 4. Assess Subsystem Complexity

Does the SDK require acquiring tokens, chaining multiple APIs, pagination, caching, or token refreshes? If yes, a facade isolates that workflow; if not, a direct adapter suffices.

### Step 5. Implement the Adapter Against the Port

The adapter calls the facade/SDK and returns application types; it distinguishes empty, not found, invalid data, unavailable, and uncertain outcomes per contract.

### Step 6. Keep Domain Decisions in the Domain/Use Case

Score thresholds, certificate eligibility, enrollment permissions, and aggregate state rules must reside in their natural owners, never hidden inside a facade merely because the facade already fetched the data.

### Step 7. Separate Test Levels

Test the facade with a fake SDK to verify call sequences; test the adapter to verify mapping/error semantics; test the use case with fake application ports; integration test against the real SDK/API.

### Step 8. Review Dependency Direction and Necessity

Do domain/application import vendor classes or outer facades? Are there pointless pass-through wrappers forwarding single calls? Do any ports mirror an entire SDK API rather than application needs? If so, adjust toward independent changeability.

## 16. Exercise: Adapter and Facade for a Certificate Storage Service

A training platform is switching to an external storage service. When issuing PDF certificates, the system must:

- Store a generated PDF file using an application-managed certificate ID.
- Ensure repeated requests with the **same certificate ID and same content** do not produce conflicting outcomes.
- Never report `STORED` unless the record/file is durably stored per contract.
- Only after successful storage, emit an event for the notification system to process.
- The object storage provider requires creating an upload session, uploading chunks, finalizing the upload, and attaching metadata.
- The provider returns `ProviderUploadSession`, `VendorObjectKey`, and provider-specific error codes.

**Tasks:**

1. Propose a meaningful **application output port** such as `CertificateArchive.storeIssuedPdf(...)`. Choose inputs/outputs and how to distinguish "same content already exists" from "same ID with conflicting content."
2. Propose an outer **facade** to hide the sequence create session → upload chunks → finalize → metadata.
3. Identify which parts belong to the adapter implementing the port and which belong to the facade managing the SDK.
4. Classify provider errors: timeout during finalize, object not found, quota exceeded, and uncertain commit state into appropriate outcomes. Avoid concluding `NOT_STORED` when the response drops after storage succeeded.
5. Sketch dependency directions from `IssueCertificate` to the port and from the adapter to the facade/SDK.
6. Write tests for matching ID/content, duplicate ID with different content, failure on the second chunk, and lost response after finalize.

### 16.1. Reference Solution Approach

A port could be modeled as:

```ts
// application/ports/certificate-archive.ts
export type StoreCertificatePdf = Readonly<{
  certificateId: string;
  pdfBytes: Uint8Array;
  sha256Hex: string;
}>;

export type ArchiveReceipt =
  | Readonly<{ kind: "STORED"; archiveId: string }>
  | Readonly<{ kind: "ALREADY_STORED"; archiveId: string }>
  | Readonly<{ kind: "CONFLICTING_CONTENT" }>;

export interface CertificateArchive {
  storeIssuedPdf(input: StoreCertificatePdf):
    Promise<ArchiveReceipt>;
}
```

This contract still requires **detailed specifications**: how hashes are verified, who authoritatively verifies content, whether storage supports conditional writes/idempotency keys, after which step `STORED` may be reported, and whether timeouts require lookup before retry.

The **Facade** can expose `uploadObjectWithMetadata(objectKey, bytes, metadata)`, hiding chunking and finalization. The **Adapter** implements `CertificateArchive`, maps `certificateId` to a safe object key, verifies uniqueness/content, and translates provider errors into meaningful outcomes/errors. When the vendor changes multipart upload mechanics, the facade changes; when the application changes certificate ID or idempotency rules, the adapter/contract may need updates.

If persisting events alongside issuance state is mandatory, **merely calling object storage and then writing SQL/outbox does not form an atomic distributed transaction**. The use case needs intermediate processing states, recovery mechanisms, or a suitable outbox/saga. Never let a facade claim it solves cross-system consistency just because it hides multiple SDK calls.

### 16.2. Self-Check Questions

- If only the object storage provider changes, does the domain need edits?
- If a new chunk-upload step is added, which component has a reason to change: the facade or certificate issuance policy?
- If PDF content disagrees with a previously stored certificate, is that a technical error or a business conflict?
- On timeout after finalize, can you immediately return `STORED` or `NOT_STORED` without reconciliation?
- Could you remove the facade if the SDK already offered an atomic single-call upload?

## 17. Review Checklist for Distinguishing Adapter and Facade

- **Purpose:** Does this class fulfill a contract expected by a caller, or simplify a subsystem?
- **Contract owner:** Is the interface defined by the application, or is it an SDK/provider convenience utility?
- **Data types:** Does it convert vendor DTOs into domain/application types, or still return every SDK field?
- **Import direction:** Does the use case depend on outer facade/SDK classes?
- **Policy:** Are business rules hidden inside the facade or mappers?
- **Complexity:** Does the facade hide tokens/pagination/multiple clients, or merely forward one method?
- **Errors:** Are empty, missing, invalid data, timeouts, quotas, and uncertain outcomes semantically distinguished?
- **Data safety:** Do mappers validate schemas, IDs, unknown statuses, security, and avoid data leaks?
- **Tests:** Facade tests subsystem workflow; adapter tests port semantics; domain tests policy; integration tests real provider?
- **Appropriate layering:** Are there independent reasons to change justifying two classes, or is one simple adapter enough?
- **Composition root:** Are concrete SDKs, facades, adapters, and interactors wired at the outer layer?
- **Vendor swap readiness:** Can you swap the SDK without changing business logic while keeping the core and input/output ports intact?

## 18. Conclusion

**Adapters and facades can both be wrappers, yet they do not share the same purpose.** An adapter ensures an external system **fulfills a contract needed by the consumer**; in Clean Architecture, it typically translates data and errors across an inner-owned port, upholding the Dependency Rule. A facade **reduces subsystem usage complexity** by hiding clients, authentication steps, pagination, or call sequences; a facade does not by itself guarantee vendor vocabulary is isolated from the core.

In our LMS example, `LearningHubFacade` hides tokens and pagination; `LearningHubCourseAttemptAdapter` implements `CourseAttemptHistory` and translates `P/F/W` into `CourseAttempt` models. Domain policy decides whether a `PASSED` result exists; the use case orchestrates the action; the composition root wires outer components to ports.

**You do not need two classes when one class is clear and cohesive.** Choose structure based on real complexity, subsystem volatility, domain language, and verifiable commitments—avoiding both pointless wrappers and "god services" that mix SDKs, mapping, and policy together.

The final self-evaluation question is: **"Is this class helping a provider match the application's contract, or helping callers avoid knowing how a subsystem operates?"** Once you can answer that, you will know whether you need an adapter, a facade, both, or just a simple mapping function.
