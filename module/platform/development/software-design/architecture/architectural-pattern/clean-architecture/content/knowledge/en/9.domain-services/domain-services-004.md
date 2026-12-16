# Preferring Pure Calculation Functions When Rules Depend Only on Input Data

## 1. When a Business Policy Needs No Knowledge of the Outside World

Suppose a learning platform needs to decide whether a learner is eligible to receive a certificate. Illustrative policy:

- The enrollment must be in the **COMPLETED** state.
- All required lessons must be marked complete.
- The final assessment must have a score and meet the passing threshold defined by the course.

To make this decision, the system needs data about the enrollment, required lessons, completed lessons, and assessment score. Yet **once those facts are available**, the eligibility check does not need to open a database connection, send HTTP requests, read environment variables, or query the system clock. It simply computes over its inputs and returns a result.

This is the right situation to **prefer a pure calculation function** to express the domain policy, rather than creating a service that directly holds repositories, frameworks, or global state.

This lesson belongs to the **Domain Services** chapter in the Clean Architecture module. The goal is to understand how to:

1. Identify rules that genuinely depend only on input data.
2. Distinguish domain services, entities/value objects, application services (use cases), and technical utilities.
3. Design function signatures that reflect the policy in business terminology.
4. Push I/O, time, configuration, persistence, and side effects out to the right boundaries.
5. Test determinism, input immutability, and policy boundary cases.
6. Uphold the Dependency Rule and properly handle consistency issues when real-world data changes.

**Central principle:** if a business decision can be determined entirely from available facts, express it as a computation over those facts before considering a service with side effects.

## 2. What Is a Pure Function?

A function is called **pure** when, with respect to observable program behavior:

- **Determinism:** given the same input values and the same rules, the output has the same value.
- **No observable side effects:** the function does not mutate input data, write external state, perform I/O, or alter the caller's environment.

Simple example:

~~~typescript
export function hasPassed(
  score: number,
  passingScore: number
): boolean {
  return score >= passingScore;
}

hasPassed(79, 70); // true
hasPassed(64, 70); // false
~~~

The result depends solely on the two arguments. The function accesses no database, mutates no global object, and requires no mocking framework to test.

In contrast:

~~~typescript
let currentPassingScore = 70;

export function hasPassedUsingGlobalConfig(score: number): boolean {
  return score >= currentPassingScore;
}
~~~

With the same `score = 68`, the result can change if some other code modifies `currentPassingScore`. That is a **hidden dependency**, making the function impure with respect to its declared inputs.

### Pure Does Not Mean “No Local Variables”

A function may create local arrays, `Set`s, or objects to compute and then return a new value. Mutating a data structure that **exists only inside the call** and never leaks outside is not a side effect that breaks purity in the sense used here.

~~~typescript
export function missingLessons(
  required: readonly string[],
  completed: readonly string[]
): string[] {
  const completedSet = new Set(completed); // Local data
  return required.filter(id => !completedSet.has(id));
}
~~~

The function does not mutate `required` or `completed`. It returns a new array; the caller may mutate the returned array if they choose, without modifying the inputs or hidden domain state.

### Pure Does Not Mean “Always Succeeds”

A pure function can:

- Return an ineligible outcome.
- Return a `Result` type containing a deterministic error.
- Throw a deterministic error when given inputs that violate preconditions.

What matters is that errors/results depend on **input values**, not on hidden state or external effects. In business logic, it is usually best to distinguish **invalid facts** from **valid facts that do not satisfy the policy**.

## 3. Choosing a Domain Service or a Method on an Entity?

Not every rule needs a domain service. Place behavior where **its meaning is owned**.

| Question | Typically appropriate location | Example |
| --- | --- | --- |
| Does the rule belong naturally to **one entity** and its data? | Method on the entity | `Course.ensureEnrollmentOpenAt(nowMs)` |
| Does the rule describe a **value** with invariants and operations? | Value Object | `ProgressPercent.increaseBy(points)` |
| Does the rule coordinate **multiple domain facts** and belong to no single entity? | Domain service/policy, preferring pure functions | `evaluateCertificationEligibility(facts)` |
| Does it need to load data, call multiple ports, orchestrate transactions or outcomes? | Application service/use case | `IssueCertificate.execute(input)` |
| Does it need SQL queries, API calls, sending emails, or handling HTTP requests? | Adapter/framework | `PostgresCertificationFactsReader` |
| Is the function purely a technical transformation without domain language? | Utility in the appropriate layer | `parseIsoTimestamp`, `formatJson` |

A **domain service** expresses domain-meaningful behavior that does not naturally belong to an entity/value object. It is **not** the default container for everything suffixed with `Service`.

For example, if `Course` already holds its status and deadline, a method `course.canEnrollAt(time)` is usually clearer than a `CourseDomainService.canEnroll(course, time)` that merely forwards the call. Conversely, evaluating certification based on enrollment, required lessons, and exam scores can be an independent policy.

### Must a Domain Service Be a Class?

No. In many cases, a **business-named function** is the simplest and clearest representation:

~~~typescript
const decision = evaluateCertificationEligibility(facts);
~~~

A stateless class with an `evaluate(facts)` method can also fit when a project groups policies or prefers another API structure. However, if a class has only one pure method and no needed state or polymorphism, do not add a constructor, interface, factory, or dependency injection just out of habit of calling everything a service.

### Can a Domain Service Perform I/O?

Some DDD models allow domain services to coordinate domain abstractions; however, in the **Clean Architecture** approach of this lesson, when a rule genuinely depends only on facts, we prefer **collecting data in the use case through ports**, then passing values into a pure domain function.

If I/O is needed, place the data retrieval at the **appropriate boundary**. Domain should not import ORMs, REST clients, or message brokers. A domain service does not automatically become part of the inner core merely by living in a `domain/` directory.

## 4. Why Preferring Pure Functions Helps Clean Architecture

Pure functions bring concrete benefits:

| Benefit | Impact on the project |
| --- | --- |
| **Easy to test** | No need to boot databases, brokers, or frameworks to test every policy branch. |
| **Easy to reproduce bugs** | Saving the input set reproduces the exact same decision. |
| **Clear contract** | Input facts and outputs are explicit in the function signature. |
| **Reduced coupling** | Policies do not depend on technology or runtime environment. |
| **Easy to reuse** | HTTP, CLI, and background jobs can call the exact same rule. |
| **Easy to compare policies** | Old and new rule versions can be tested on the same fact set. |
| **Separates unstable parts** | Clock, config, network, and persistence are pushed to boundaries. |

This is not claiming pure functions are always faster or always shorter. The most important benefit is that **the boundary between business decisions and fetching/mutating data becomes crystal clear**.

~~~mermaid
flowchart LR
    H["HTTP / CLI Controller"] --> U["IssueCertificate<br/>Use Case"]
    U --> R["CertificationFactsReader<br/>Port"]
    A["Postgres / API Adapter"] -.->|"implements"| R
    A --> DB[("Database / Service")]
    U --> P["evaluateCertificationEligibility()<br/>Pure Domain Policy"]
    P --> D["EligibilityDecision<br/>Result value"]
    U --> W["CertificateWriter<br/>Port"]
    B["Persistence Adapter"] -.->|"implements"| W
~~~

The arrows represent source code dependencies and high-level calls: the use case uses ports; adapters implement ports. **The domain policy function depends on no adapters**, receiving only an object of normalized facts.

## 5. Analyzing the Policy Before Writing Code

Consider the learner certification feature again. In this example, suppose the product team has confirmed:

- **R-01:** Enrollment must have status `COMPLETED`.
- **R-02:** **All** required lessons must be completed.
- **R-03:** A final assessment score must exist.
- **R-04:** The score must be **greater than or equal to** the passing threshold.
- **R-05:** Passing threshold and score use **integers 0–100**; a course has at least one required lesson.
- **R-06:** The required lessons list is a **set**: order and duplicate entries do not affect the decision.
- **R-07:** Completing lessons outside the required set does not invalidate eligibility.

Assumptions R-05 and R-06 must be verified with the real business. Some products allow courses with zero required lessons, decimal scores, or taking the highest score across attempts; in those cases the model and tests must change.

### Minimal Input Facts

| Fact | Type/meaning | Used for rule |
| --- | --- | --- |
| `enrollmentStatus` | Enrollment status | R-01 |
| `requiredLessonIds` | Required lesson IDs, as a set | R-02 |
| `completedLessonIds` | Completed lesson IDs | R-02, R-07 |
| `finalScore` | Integer 0–100 or `null` if missing | R-03, R-04 |
| `passingScore` | Passing threshold 0–100, supplied by course policy | R-04 |

There are no inputs like SQL connections, route names, HTTP requests, email clients, or DI containers. They are unnecessary for **making the decision**.

### Results Should Explain Why

A boolean `true/false` may suffice for a tiny rule. For a multi-condition decision, returning a structured result helps use cases and tests understand the reasons:

- `eligible`: is the learner eligible?
- `reasons`: which rules were not met?
- `missingLessonIds`: which required lessons are missing?

**Reason codes** belong to the domain language. Controllers map them to UI text or HTTP status codes; the domain should not return `409 Conflict` or locale-specific messages itself.

## 6. Building a Valid Fact Snapshot Before Calculating

Being a pure function does not mean accepting any arbitrary object. If an input has `finalScore = NaN` or `passingScore = -10`, the calculation could produce a wrong result without failing.

We can create a **value object holding a validated fact snapshot**, responsible for:

1. Validating data arriving from boundaries at **runtime**.
2. Normalizing lesson lists into a stably ordered set.
3. Copying and freezing data so callers cannot quietly mutate it during policy evaluation.
4. Passing a trusted object into the domain service.

### 6.1. Data Types and Domain Error

~~~typescript
// domain/certification-facts.ts
export type EnrollmentStatus =
  | "PENDING"
  | "ACTIVE"
  | "COMPLETED"
  | "CANCELLED";

export class InvalidCertificationFacts extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "InvalidCertificationFacts";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function validPercent(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isInteger(value) &&
    value >= 0 &&
    value <= 100;
}

function normalizedLessonIds(
  raw: unknown,
  requireNonEmpty: boolean
): readonly string[] {
  if (!Array.isArray(raw)) {
    throw new InvalidCertificationFacts("INVALID_LESSON_IDS");
  }

  const result: string[] = [];

  for (const id of raw) {
    if (typeof id !== "string" || !/^lesson-[a-z0-9]+$/.test(id)) {
      throw new InvalidCertificationFacts("INVALID_LESSON_IDS");
    }
    result.push(id);
  }

  const uniqueSorted = [...new Set(result)].sort();

  if (requireNonEmpty && uniqueSorted.length === 0) {
    throw new InvalidCertificationFacts("NO_REQUIRED_LESSONS");
  }

  return Object.freeze(uniqueSorted);
}
~~~

The regex in this example is solely a **lesson ID convention for the illustrative model**. If a real system supports different IDs, use a `LessonId` value object with confirmed rules.

### 6.2. Factory Rejecting Invalid Facts

~~~typescript
// domain/certification-facts.ts (continued)
export class CertificationFacts {
  private constructor(
    public readonly enrollmentStatus: EnrollmentStatus,
    public readonly requiredLessonIds: readonly string[],
    public readonly completedLessonIds: readonly string[],
    public readonly finalScore: number | null,
    public readonly passingScore: number
  ) {
    Object.freeze(this);
  }

  static create(raw: unknown): CertificationFacts {
    if (!isRecord(raw)) {
      throw new InvalidCertificationFacts("INVALID_FACTS");
    }

    const allowedStatuses: readonly string[] = [
      "PENDING", "ACTIVE", "COMPLETED", "CANCELLED"
    ];

    if (
      typeof raw.enrollmentStatus !== "string" ||
      !allowedStatuses.includes(raw.enrollmentStatus)
    ) {
      throw new InvalidCertificationFacts("INVALID_STATUS");
    }

    const finalScore = raw.finalScore;

    if (finalScore !== null && !validPercent(finalScore)) {
      throw new InvalidCertificationFacts("INVALID_FINAL_SCORE");
    }

    if (!validPercent(raw.passingScore)) {
      throw new InvalidCertificationFacts("INVALID_PASSING_SCORE");
    }

    const required = normalizedLessonIds(raw.requiredLessonIds, true);
    const completed = normalizedLessonIds(raw.completedLessonIds, false);

    return new CertificationFacts(
      raw.enrollmentStatus as EnrollmentStatus,
      required,
      completed,
      finalScore === null ? null : (finalScore as number),
      raw.passingScore
    );
  }
}
~~~

**Note:** `CertificationFacts.create` accepts `unknown`, rather than using `raw as CertificationFacts` to pretend data is verified. Both arrays are copied, deduplicated, sorted, and frozen. Other properties are primitives; `Object.freeze(this)` prevents direct reassignment under normal runtime execution.

If the business **forbids** duplicate IDs in the list, reject duplicate inputs instead of deduplicating them. In this example, R-06 established that the list has set semantics.

The value object only verifies **the shape and invariants of the facts**. Ensuring `completedLessonIds` truly reflects the learner's progress belongs to a trusted data source and port contract, not to self-declared client data.

## 7. Writing the Domain Service as a Pure Function

Once `CertificationFacts` is valid, the policy simply computes missing lessons, compares the score, and builds the result.

~~~typescript
// domain/evaluate-certification-eligibility.ts
import { CertificationFacts } from "./certification-facts";

export type EligibilityReason =
  | "ENROLLMENT_NOT_COMPLETED"
  | "REQUIRED_LESSONS_MISSING"
  | "FINAL_ASSESSMENT_MISSING"
  | "FINAL_ASSESSMENT_NOT_PASSED";

export type EligibilityDecision = Readonly<{
  eligible: boolean;
  reasons: readonly EligibilityReason[];
  missingLessonIds: readonly string[];
}>;

export function evaluateCertificationEligibility(
  facts: CertificationFacts
): EligibilityDecision {
  const completed = new Set(facts.completedLessonIds);

  const missing = facts.requiredLessonIds.filter(
    lessonId => !completed.has(lessonId)
  );

  const reasons: EligibilityReason[] = [];

  if (facts.enrollmentStatus !== "COMPLETED") {
    reasons.push("ENROLLMENT_NOT_COMPLETED");
  }

  if (missing.length > 0) {
    reasons.push("REQUIRED_LESSONS_MISSING");
  }

  if (facts.finalScore === null) {
    reasons.push("FINAL_ASSESSMENT_MISSING");
  } else if (facts.finalScore < facts.passingScore) {
    reasons.push("FINAL_ASSESSMENT_NOT_PASSED");
  }

  return Object.freeze({
    eligible: reasons.length === 0,
    reasons: Object.freeze(reasons),
    missingLessonIds: Object.freeze(missing)
  });
}
~~~

### 7.1. Why Is This a Domain Service?

The function expresses the **certification eligibility policy**, coordinating multiple kinds of domain facts. The rule does not naturally belong solely to `Enrollment` or `Lesson`, since it also needs course requirements and assessment scores.

The name `evaluateCertificationEligibility` clearly states the product behavior. A function named `getData()` or `process()` fails to convey that.

### 7.2. Why Is This a Pure Function?

- All information needed to make the decision resides in `facts`.
- It reads no `Date.now()`, global variables, databases, or config files.
- It sends no emails, persists no certificates, records no metrics, and calls no APIs.
- It does not mutate arrays in `facts`; `Set` and `reasons` are strictly local temporary structures.
- The result contains new frozen arrays; no mutable references are exposed back to the domain.

Two calls with **the same snapshot values** return the same **decision content**, even if not necessarily the exact same JavaScript object reference. When comparing results in tests, use `deepEqual` or value equality rather than `===` across the whole object.

### 7.3. Why Compute All Reasons Instead of Stopping at the First Failure?

In this example, the learner can learn both which lessons they are missing and that they haven't met the score threshold. This is a **business/UI choice** helpful for explanations.

Another policy might require rejecting immediately if an enrollment is cancelled without revealing further details. In that case, the algorithm and result type should change deliberately, rather than because a programmer happened to prefer early `return`s or accumulating errors.

The order of reason codes in the example is fixed by the order of checks. The missing lesson list is pre-normalized inside `CertificationFacts` so it has a deterministic order, making tests and logs easy to compare.

## 8. Illustrative Inputs and Outputs

### 8.1. Not All Lessons Completed

~~~typescript
import { CertificationFacts } from "./certification-facts";
import { evaluateCertificationEligibility } from "./evaluate-certification-eligibility";

const facts = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1", "lesson-2", "lesson-3"],
  completedLessonIds: ["lesson-3", "lesson-1"],
  finalScore: 82,
  passingScore: 70
});

const decision = evaluateCertificationEligibility(facts);

console.log(decision);
// {
//   eligible: false,
//   reasons: ["REQUIRED_LESSONS_MISSING"],
//   missingLessonIds: ["lesson-2"]
// }
~~~

The enrollment is `COMPLETED` and the score passes, but required lesson `lesson-2` is absent from the completed set. The function returns an **ineligible decision** without throwing an error. The facts are valid; only the policy is unsatisfied.

### 8.2. Fully Completed

~~~typescript
const completeFacts = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-2", "lesson-1", "lesson-1"],
  completedLessonIds: ["lesson-1", "lesson-2", "lesson-extra"],
  finalScore: 70,
  passingScore: 70
});

const result = evaluateCertificationEligibility(completeFacts);
// result.eligible === true
// result.reasons is []
// result.missingLessonIds is []
~~~

A score **equal to** the threshold counts as passing. Lesson `lesson-extra` is optional, so it does not invalidate the result. `lesson-1` appears twice in the input yet counts as a single required lesson per R-06.

### 8.3. Distinguishing Missing Score from Failing Score

~~~typescript
const noScore = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1"],
  completedLessonIds: ["lesson-1"],
  finalScore: null,
  passingScore: 60
});

const lowScore = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1"],
  completedLessonIds: ["lesson-1"],
  finalScore: 59,
  passingScore: 60
});

evaluateCertificationEligibility(noScore).reasons;
// ["FINAL_ASSESSMENT_MISSING"]

evaluateCertificationEligibility(lowScore).reasons;
// ["FINAL_ASSESSMENT_NOT_PASSED"]
~~~

Do not silently replace `null` with `0` if the domain distinguishes “not yet taken” from “taken with a score of 0”.

## 9. Separating Fact Gathering from Business Decisions

Real-world data often lives across multiple tables or services. That **does not force the eligibility evaluation function to read repositories itself**.

Separate:

1. **Use case:** receives the request, identifies the target, calls ports to load consistent facts.
2. **Adapter:** reads real systems and maps records into a valid `CertificationFacts`.
3. **Domain policy:** computes `EligibilityDecision` from the snapshot.
4. **Use case:** based on the decision, calls the write port to issue the certificate or returns the failure reasons.
5. **Presenter:** maps the result to HTTP/CLI/message.

### 9.1. Ports and Use Case

~~~typescript
// application/issue-certificate.ts
import { CertificationFacts } from "../domain/certification-facts";
import {
  EligibilityDecision,
  evaluateCertificationEligibility
} from "../domain/evaluate-certification-eligibility";

export type CertificationSnapshot = Readonly<{
  facts: CertificationFacts;
  revision: string;
}>;

export interface CertificationFactsReader {
  load(enrollmentId: string): Promise<CertificationSnapshot | null>;
}

export type WriteCertificateResult =
  | { kind: "created"; certificateId: string }
  | { kind: "already-exists"; certificateId: string }
  | { kind: "stale" };

export interface CertificateWriter {
  issueOnce(input: {
    enrollmentId: string;
    expectedRevision: string;
  }): Promise<WriteCertificateResult>;
}

export type IssueCertificateResult =
  | { status: "not-found" }
  | { status: "ineligible"; decision: EligibilityDecision }
  | { status: "issued"; certificateId: string }
  | { status: "already-issued"; certificateId: string }
  | { status: "conflict" };

export class IssueCertificate {
  constructor(
    private readonly factsReader: CertificationFactsReader,
    private readonly certificateWriter: CertificateWriter
  ) {}

  async execute(enrollmentId: string): Promise<IssueCertificateResult> {
    if (!enrollmentId.trim()) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }

    const snapshot = await this.factsReader.load(enrollmentId);

    if (!snapshot) {
      return { status: "not-found" };
    }

    const decision = evaluateCertificationEligibility(snapshot.facts);

    if (!decision.eligible) {
      return { status: "ineligible", decision };
    }

    const written = await this.certificateWriter.issueOnce({
      enrollmentId,
      expectedRevision: snapshot.revision
    });

    if (written.kind === "stale") {
      return { status: "conflict" };
    }

    return written.kind === "created"
      ? { status: "issued", certificateId: written.certificateId }
      : { status: "already-issued", certificateId: written.certificateId };
  }
}
~~~

In this code, the **pure calculation function** remains in the domain, while the use case handles the workflow with I/O. `CertificationFactsReader` and `CertificateWriter` are **inner ports**. Adapters can use PostgreSQL or another service to implement them; the use case never imports implementations.

**This is a contract outline, not an automatic transaction guarantee.** The `revision` field is only meaningful if it protects *all decision-relevant facts*. When facts come from multiple databases/services, a single version on the Enrollment table may **not** reflect changes to scores or lesson requirements. Adapters/use cases must define a consistent snapshot mechanism, re-check conditions inside a transaction, or use an appropriate distributed workflow.

### 9.2. Adapters Handle Technical Details

An implementation might work as follows:

~~~text
PostgresCertificationFactsReader.load(enrollmentId):
  - Read enrollment status, required lessons, progress, score
  - Ensure snapshot has the agreed consistency semantics
  - Map records -> CertificationFacts.create(raw)
  - Return facts + revision covering the policy facts

PostgresCertificateWriter.issueOnce(input):
  - Within an appropriate operation/transaction, verify expectedRevision
  - Ensure no duplicate certificate is created per business key
  - Create certificate or return existing certificate
  - If facts changed, return "stale" instead of writing from an old decision
~~~

The block above is **responsibility pseudocode**, not a substitute for actual SQL implementation. If the business allows issuing certificates based on a completed snapshot at evaluation time, document the snapshot's semantics and evidence.

### 9.3. Composition Root Keeps Wiring Outside

~~~typescript
// bootstrap/composition-root.ts (sketch)
const database = createDatabase(settings);
const reader = new PostgresCertificationFactsReader(database);
const writer = new PostgresCertificateWriter(database);

const issueCertificate = new IssueCertificate(reader, writer);
const controller = new IssueCertificateHttpController(issueCertificate);
~~~

The adapters mentioned here are implementations to be built separately. The **composition root** may import outer classes and use cases; domain policies do not.

## 10. When Time, Configuration, or Data Sources Change

A call to the clock, environment variables, or network easily turns a seemingly pure rule into a hidden dependency.

### 10.1. Time: Pass the Timestamp Into the Function

Avoid:

~~~typescript
function canEnroll(windowEndMs: number): boolean {
  return Date.now() < windowEndMs;
}
~~~

With the same `windowEndMs`, the result varies depending on when it is called. Better:

~~~typescript
export function canEnrollAt(
  nowMs: number,
  windowEndMs: number
): boolean {
  return nowMs < windowEndMs;
}
~~~

The use case gets `nowMs` from a `Clock` port or a defined time source. Tests can check exact values at `windowEndMs - 1` and `windowEndMs`. The rule “can one enroll right at the deadline?” must be agreed with the business before choosing the comparison operator.

**Do not turn the current time into an invariant of EnrollmentWindow:** a closed window is still a valid window. Only **the decision of whether enrollment is open at a given time** depends on `nowMs`.

### 10.2. Configuration: Turn Config Into Policy Facts

Do not let the domain read directly:

~~~typescript
const passingScore = Number(process.env.CERT_PASSING_SCORE);
~~~

If the passing threshold is a course policy, it must be fetched from a trusted source and passed into `CertificationFacts`. If policies change across versions, store the **policy version** or effective timestamp rather than treating a current environment variable as valid history for all previously issued certificates.

### 10.3. Randomness: Separate Data Generation from Evaluation

A decision function may have to evaluate “is this learner selected for a scholarship?”. If the policy requires a draw, distinguish:

- The domain rule uses a **supplied draw value** to determine the outcome (which can be pure).
- Generating fair or cryptographically secure random numbers is a data-source responsibility at the boundary.

Do not hide `Math.random()` inside a function where tests expect the same input to yield the same output.

### 10.4. I/O: Fetch Data First, Compute Afterward

Avoid:

~~~typescript
async function evaluateCertification(enrollmentId: string) {
  const enrollment = await orm.enrollments.findOne(enrollmentId);
  const lessons = await orm.lessons.findRequired(enrollment.courseId);
  // ... query more, check conditions, and save certificate ...
}
~~~

This snippet mixes **querying**, **rules**, and **persisting results**. It is no longer a pure calculation function, even if placed in `domain/`. Let application/orchestration read data through ports and call `evaluateCertificationEligibility(facts)`.

## 11. Subtle Hidden Side Effects Often Missed

| Habit in a “domain service” | Problem | How to adjust |
| --- | --- | --- |
| Reading `Date.now()` or default timezone | True inputs are undeclared | Pass timestamp/timezone explicitly |
| Reading `process.env` or mutable config singletons | Output changes with global state | Pass policy snapshot or value object |
| Querying repository/ORM inside the function | Couples computation with I/O, hard to test and swap DB | Use case loads facts via port |
| Sending email, publishing messages, or writing DB | Result depends on side effects and external failures | Let application/adapter execute after decision |
| Calling `array.sort()` on an input array | `sort()` mutates the caller's array | `[...array].sort()` or normalize in factory |
| Calling `push()` on a passed-in array | Input is mutated, observable by caller | Create new arrays with `map/filter` or copy |
| Writing to a global cache/map | Behavior or result depends on state across calls | Cache in adapter/use case with explicit contract |
| Logging/debugging inside domain function | Side effect outside computation, needs mock logger | Log in use case/adapter; or return explanatory data |
| Throwing a framework-specific error | Domain depends on HTTP/framework | Domain error or pure Result |
| Accepting `Prisma.Course` as a parameter | Input depends on schema and ORM | Normalized domain DTO/value object |
| Defining thresholds as magic numbers in code | Policy hard to trace and change deliberately | Named policy/value object, sourced facts |
| Branching logic on global current user role | Rule depends on hidden state | Pass verified role/permission facts |

**Note on logging:** system observability is a real need, but not a reason to couple a domain policy to a logger. The use case can log `EligibilityDecision` and a correlation ID after receiving the result without blurring responsibilities.

## 12. Testing a Pure Domain Service

A pure function is easy to test using **input–output pairs**. No fake database, mock clock, or HTTP server is needed for the rules; those are only needed when testing use cases and adapters.

### 12.1. Testing the Happy Path and Rejection Reasons

~~~typescript
// tests/evaluate-certification-eligibility.test.ts
import { strict as assert } from "node:assert";
import { CertificationFacts } from "../domain/certification-facts";
import {
  evaluateCertificationEligibility
} from "../domain/evaluate-certification-eligibility";

function facts(overrides: Record<string, unknown> = {}) {
  return CertificationFacts.create({
    enrollmentStatus: "COMPLETED",
    requiredLessonIds: ["lesson-1", "lesson-2"],
    completedLessonIds: ["lesson-1", "lesson-2"],
    finalScore: 75,
    passingScore: 70,
    ...overrides
  });
}

const passed = evaluateCertificationEligibility(facts());

assert.deepEqual(passed, {
  eligible: true,
  reasons: [],
  missingLessonIds: []
});

const missing = evaluateCertificationEligibility(
  facts({ completedLessonIds: ["lesson-1"] })
);

assert.deepEqual(missing, {
  eligible: false,
  reasons: ["REQUIRED_LESSONS_MISSING"],
  missingLessonIds: ["lesson-2"]
});

const failedScore = evaluateCertificationEligibility(
  facts({ finalScore: 69 })
);

assert.deepEqual(failedScore.reasons, [
  "FINAL_ASSESSMENT_NOT_PASSED"
]);

const noScore = evaluateCertificationEligibility(
  facts({ finalScore: null })
);

assert.deepEqual(noScore.reasons, [
  "FINAL_ASSESSMENT_MISSING"
]);
~~~

### 12.2. Testing Boundary Values and Multiple Simultaneous Reasons

~~~typescript
const atThreshold = evaluateCertificationEligibility(
  facts({ finalScore: 70, passingScore: 70 })
);
assert.equal(atThreshold.eligible, true);

const onePointBelow = evaluateCertificationEligibility(
  facts({ finalScore: 69, passingScore: 70 })
);
assert.equal(onePointBelow.eligible, false);

const multipleFailures = evaluateCertificationEligibility(
  facts({
    enrollmentStatus: "ACTIVE",
    completedLessonIds: ["lesson-1"],
    finalScore: null
  })
);

assert.deepEqual(multipleFailures.reasons, [
  "ENROLLMENT_NOT_COMPLETED",
  "REQUIRED_LESSONS_MISSING",
  "FINAL_ASSESSMENT_MISSING"
]);
assert.deepEqual(multipleFailures.missingLessonIds, ["lesson-2"]);
~~~

Here, a score equal to the threshold passes under R-04; if the policy changes to “strictly greater than threshold,” tests will catch the change.

### 12.3. Testing Determinism and Not Mutating Inputs

~~~typescript
const required = ["lesson-2", "lesson-1", "lesson-1"];
const completed = ["lesson-1"];

const snapshot = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: required,
  completedLessonIds: completed,
  finalScore: 80,
  passingScore: 70
});

const first = evaluateCertificationEligibility(snapshot);
const second = evaluateCertificationEligibility(snapshot);

assert.deepEqual(first, second); // Same facts -> same values.

required.push("lesson-3");
completed.push("lesson-2");

const afterInputMutation = evaluateCertificationEligibility(snapshot);
assert.deepEqual(first, afterInputMutation);
// Factory copied and normalized input arrays.
~~~

If an input contains deeply nested mutable objects, copy/freeze appropriately. TypeScript's `readonly` alone does not prove runtime immutability; that is why the snapshot in the example uses a validating and copying factory.

### 12.4. Testing Invalid Facts Blocked at the Factory

~~~typescript
import { InvalidCertificationFacts } from "../domain/certification-facts";

for (const badInput of [
  { finalScore: Number.NaN },
  { finalScore: 100.5 },
  { finalScore: 101 },
  { passingScore: -1 },
  { requiredLessonIds: [] },
  { requiredLessonIds: ["wrong-id"] }
]) {
  assert.throws(
    () => facts(badInput),
    (error: unknown) => error instanceof InvalidCertificationFacts
  );
}
~~~

This test separates **invalid fact errors** from **eligible/ineligible outcomes**. Do not turn corrupted data into a generic “ineligible” reason, because fixing bad data and completing a lesson are fundamentally different actions.

## 13. Using Property-Based and Metamorphic Tests for Pure Rules

When a domain service has a broad input space, you can add properties that hold for **all** valid facts rather than picking only a few examples.

With the confirmed certification policy, we can test:

1. **Determinism:** for the same snapshot, the result by value does not change.
2. **Lesson order independence:** permuting `requiredLessonIds` or `completedLessonIds` does not change the result.
3. **Duplicate element independence:** adding a duplicate ID neither breaks nor grants eligibility.
4. **Adding a valid completed lesson:** holding all other facts fixed, the number of missing required lessons does not increase.
5. **Score threshold monotonicity:** with a non-null `finalScore`, raising `passingScore` can move a learner from passing to failing, never from failing to passing solely because the bar rose.
6. **No mutation:** after calling the function, input facts remain unchanged.

Illustrative test for order independence:

~~~typescript
const a = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-1", "lesson-2"],
  completedLessonIds: ["lesson-2", "lesson-1"],
  finalScore: 78,
  passingScore: 70
});

const b = CertificationFacts.create({
  enrollmentStatus: "COMPLETED",
  requiredLessonIds: ["lesson-2", "lesson-1", "lesson-2"],
  completedLessonIds: ["lesson-1", "lesson-2"],
  finalScore: 78,
  passingScore: 70
});

assert.deepEqual(
  evaluateCertificationEligibility(a),
  evaluateCertificationEligibility(b)
);
~~~

**Property-based testing** generates many random valid facts to verify these properties. **Input generation inside the test** may be random, while the domain function under test remains pure. When a test fails, save the seed or failing input for reproduction.

### When an “Obvious Property” Might Be False

“The more lessons completed, the more eligible” holds under current R-02. However, if the product restricts credit to lessons within one term or disqualifies overdue lessons, the property needs extra conditions. Never assert monotonicity when real policy does not guarantee it.

## 14. Purity Does Not Replace Consistency During Execution

This is the most important limitation. A pure domain function can produce the right result for **snapshot A**, yet by the time the use case prepares to issue the certificate, real data has moved to **snapshot B**.

Example:

~~~text
T1: Use case loads enrollment COMPLETED, all lessons done, score 82.
T2: Domain function returns eligible = true.
T3: Another transaction revokes the score or updates required lessons.
T4: Use case writes the certificate based on the stale snapshot result.
~~~

The domain function **has no calculation bug**. The problem lies in the boundary of **when the decision is effective** and **atomicity when applying it**.

Possible strategies include:

- **Optimistic concurrency:** the snapshot carries a version/revision representing all critical facts; writing succeeds only if the version still matches.
- **Transaction/locking:** read, evaluate, and write inside a single transaction with an appropriate isolation level, when facts reside in the same database and boundaries allow it.
- **Immutable evidence snapshot:** record the evidence and accepted policy version; certificate issuance is based on the snapshot valid at a defined point in time.
- **Saga/distributed workflow:** when data lives in independent services without a shared transaction, define states, compensations, and recovery instead of assuming instant consistency.

**A version token on the Enrollment table alone is not enough** if exam scores and required lessons in other systems can still change. Ports must express the guarantees the use case truly needs.

Purity supports **correctness of the decision calculation**. Transactions and boundary contracts support **correctness of applying the decision in a concurrent system**. Both problems must be solved together, at their respective responsibilities.

## 15. Data Errors, Ineligibility, and Infrastructure Failures Must Stay Separate

| Result category | Example | Typical handling |
| --- | --- | --- |
| **Invalid facts** | `finalScore = NaN`, malformed lesson ID | Factory rejects; investigate input/mapping/migration |
| **Valid but ineligible** | Missing required lesson, score below threshold | Domain returns `EligibilityDecision` with reasons |
| **Entity not found** | No enrollment exists | Use case returns `not-found` |
| **Data conflict** | Snapshot changed before write | Writer returns `stale`, use case handles conflict/retry with re-evaluation |
| **Infrastructure error** | Database timeout, network unavailable | Adapter/use case handles retry/observability appropriately |

Do not throw `HttpException(409)` inside a domain service. An HTTP adapter might use 409 for a conflict; a CLI or background job might present the same decision differently. Domain only needs to describe **meaning**.

### Never Turn Every Error Into False

Bad example:

~~~typescript
async function canIssueCertificate(id: string): Promise<boolean> {
  try {
    const facts = await repository.load(id);
    return evaluate(facts);
  } catch {
    return false;
  }
}
~~~

This snippet treats database errors, corrupted data, and “not eligible” identically. As a result, the application may tell the learner they are ineligible when in reality the system failed to read data.

A clean design uses a **domain decision** for policy outcomes and lets **application/adapters** report data/infrastructure errors under separate contracts.

## 16. Pure Functions and Performance, Caching, and Reuse

Pure functions are often convenient for optimization because results depend only on inputs. Even so, do not cache unconditionally:

- If the function is simple, the cost of creating and maintaining a cache may exceed recomputation.
- If inputs are objects, caching by **identity** can be semantically wrong when two instances share the same value.
- If inputs contain unnormalized arrays or mutable data, keys easily become inconsistent.
- If policies change across versions, the cache must distinguish **policy version** and corresponding facts.
- If decisions are sensitive or contain personal data, define storage scope, access rights, and cache lifecycle.

Keep the domain function **pure and uncached**, then add caching at a layer suited to performance needs if required. Invalidation strategy then becomes the cache component's responsibility, not a hidden side effect in the business calculation.

### Cost of Building Snapshots

Normalizing arrays with `Set` and `sort()` has a cost, trading off for consistent results and a clear contract. Optimize only when backed by measurements and real scale data. If lesson lists are very large, choose appropriate data structures and algorithms while preserving **no mutation at the domain boundary**.

### Reusing Without Corrupting Semantics

A pure policy can be reused for:

- The actual certificate-issuance use case.
- A “check certificate eligibility” preview page.
- Data reconciliation jobs.
- A tool simulating passing-score threshold changes.
- Regression test suites when updating rules.

However, a “preview” page can tolerate slightly stale data, whereas **actually issuing a certificate** requires stronger consistency guarantees. Sharing a calculation does not mean sharing the same I/O guarantees.

## 17. Refactoring from a Domain Service Mixing Multiple Responsibilities

An existing system may have a class like this:

~~~typescript
// Example of a hard-to-change design
class CertificationService {
  constructor(
    private readonly db: DatabaseClient,
    private readonly email: EmailClient
  ) {}

  async issue(enrollmentId: string) {
    const enrollment = await this.db.loadEnrollment(enrollmentId);
    const lessons = await this.db.loadLessons(enrollment.courseId);
    const score = await this.db.loadFinalScore(enrollmentId);

    const eligible = enrollment.status === "COMPLETED" &&
      lessons.every(x => x.completed) &&
      score >= Number(process.env.PASSING_SCORE);

    if (!eligible) return { ok: false };

    await this.db.insertCertificate(enrollmentId);
    await this.email.sendCertificateEmail(enrollmentId);

    return { ok: true };
  }
}
~~~

Issues:

1. Rules are coupled to database, email, and environment configuration.
2. The function only returns `ok: false` so it cannot explain why.
3. Missing scores might be treated like low scores depending on types.
4. Separate DB write and email send can leave inconsistent state.
5. Unit tests must mock multiple systems just to test changing a threshold.
6. The policy is hard to reuse from a CLI or analytics job.

### Controlled Refactoring Process

**Step 1 — Rewrite the rules in business language.** Verify enrollment status, required lessons, score, and threshold requirements; document the passing boundary `score >= passingScore`.

**Step 2 — Design pure inputs.** Create `CertificationFacts` with runtime validation; do not pass ORM records directly into the domain.

**Step 3 — Extract the decision function.** Write `evaluateCertificationEligibility(facts)` returning `EligibilityDecision`. Ensure inputs are never mutated.

**Step 4 — Write unit tests before changing orchestration.** Lock down happy path, missing lessons, missing score, failing score, exact threshold, and multiple reasons.

**Step 5 — Create the use case and ports.** `IssueCertificate` loads facts, calls the policy, and requests certificate issuance. Adapters handle queries and persistence.

**Step 6 — Protect the write.** Design unique constraints/idempotency, versioning, or transactions to avoid duplicate issuance and issuing on stale snapshots.

**Step 7 — Separate post-commit notifications.** If email does not need to block the action, handle it post-transaction via a reliable mechanism (such as an outbox when required). Never send email before knowing the certificate issuance committed.

**Step 8 — Verify the Dependency Rule and deploy incrementally.** Domain imports no ORM, HTTP, or email clients; application uses ports; adapters sit on the outside. Compare old and new version outputs across approved business scenarios.

~~~mermaid
flowchart TD
    A["Legacy service:<br/>load + rule + save + email"] --> B["Extract facts<br/>CertificationFacts"]
    B --> C["Pure domain policy<br/>evaluateEligibility"]
    C --> D["Orchestrating use case<br/>IssueCertificate"]
    D --> E["Ports + adapters<br/>read, write, notify"]
    E --> F["Unit + integration + architecture tests"]
~~~

What matters during refactoring is **preserving confirmed policies**, not merely renaming classes. If legacy code had implicit behavior—such as accepting courses with zero required lessons—review that behavior with the business before changing the algorithm.

## 18. Checklist for Designing Pure Domain Service Functions

Before accepting a new domain service, verify:

| Question | Good sign |
| --- | --- |
| Does the rule have genuine domain meaning? | Named like `evaluateCertificationEligibility` instead of `processData` |
| Does it belong naturally to an entity/value object? | If so, consider placing it there before creating a service |
| Are all needed facts in the parameters? | No hidden reads of clocks, global config, or request context |
| Are inputs valid and verified? | Snapshot/value object built with runtime validation |
| Does the function mutate caller data? | No `push/sort` on input arrays; no entity mutation |
| Does the function perform I/O or side effects? | No SQL, HTTP, email, broker, file, or external logging |
| Does the result describe business meaning? | Boolean when sufficient; decision/reasons when explanation is needed |
| Are bad data and ineligibility separated? | Fact-creation errors differ from valid decisions |
| Can it be tested purely with input–output? | Unit tests require no adapters or frameworks |
| Is boundary behavior clear? | At threshold, missing score, duplicate lessons, extra lessons |
| Is the rule stable against DB/framework changes? | Domain imports no outer implementations |
| Is applying the decision safe when data changes? | Use case/adapter enforces versioning, transactions, or equivalent |

**Create interfaces only to protect a boundary.** A pure function does not naturally need `IEligibilityCalculator` and a DI container. If multiple valid algorithm versions can be swapped at runtime, consider an abstraction according to real need.

## 19. Applied Exercises

### Exercise 1 — Classify Responsibilities

In a course enrollment flow, classify four tasks: (a) read the course from the database, (b) check whether the current time falls within the registration window, (c) save the enrollment, (d) return HTTP 409 when registration is disallowed.

**Hint:** (a) and (c) execute via adapters/ports; (b) is a pure domain function if given the window and `nowMs` as arguments; (d) belongs in the presenter/controller.

### Exercise 2 — Remove a Hidden Dependency

A function `isFinalExamPassed(score)` uses `process.env.PASSING_SCORE`. Rewrite the signature to make it pure and state where the threshold comes from.

**Hint:** `isFinalExamPassed(score, passingScore)`; the use case obtains the threshold from the course or a trusted policy snapshot.

### Exercise 3 — Distinguish Missing Data from Failing

Inputs have `finalScore: null`, `passingScore: 60`. Should the policy result match the case `finalScore: 0`?

**Hint:** Not in this example. Missing score and failing score are two distinct business states, leading to different reason codes.

### Exercise 4 — Order Independence

Why do `requiredLessonIds = ["lesson-2", "lesson-1"]` and `["lesson-1", "lesson-2", "lesson-1"]` return the same result in the illustrative model?

**Hint:** R-06 treats the list as a set. The factory deduplicates and sorts, and the policy only checks set inclusion.

### Exercise 5 — Purity of Sort

A function runs `requiredLessonIds.sort()` and returns a result. Is the function still pure if the array was passed in by the caller?

**Hint:** No, if the operation mutates the caller's array. Use `[...requiredLessonIds].sort()` or a pre-normalized snapshot.

### Exercise 6 — Synchronizing Facts

The use case loads scores first, then loads required lessons from another service. Meanwhile, an administrator updates the passing score policy. Is `evaluateEligibility` responsible for detecting the race condition?

**Hint:** No. The function must decide accurately on its input snapshot. The read/write boundary needs consistency contracts, policy versioning, transactions, or an appropriate eventual consistency workflow.

### Exercise 7 — When Is a Domain Service Unnecessary?

The `ProgressPercent` entity already has a `isComplete()` method returning `this.value === 100`. Should we also create `ProgressService.isComplete(progress)`?

**Hint:** Usually no. The rule belongs naturally to the value object; adding a forwarding service creates unnecessary indirection.

### Exercise 8 — Infrastructure Errors Are Not Policy Failures

When the database times out, the controller returns “You are not eligible for a certificate.” What is wrong?

**Hint:** There are insufficient facts to reach a conclusion. Return a service error or indeterminate state with appropriate logging/monitoring; do not fold infrastructure failures into `eligible = false`.

## 20. Key Takeaways

**When a business rule depends only on available data, prefer a pure calculation function**: take a valid snapshot, compute a domain-meaningful result, read no hidden state, and cause no side effects. Such a function is usually simpler than a service class injecting multiple dependencies and far easier to test.

Let **entities/value objects** protect rules belonging to the object itself, **pure domain services** handle multi-fact decisions, **use cases** orchestrate and invoke ports, and **adapters** handle HTTP, databases, frameworks, messaging, and write consistency. Keeping these responsibilities clear allows business policies to be tested, modified, and reused without being tied to outer technical mechanisms.
