# Designing Use Cases Callable from HTTP, CLI, Background Jobs, or Tests

A business rule should not change just because a user triggers it from a browser, an administrator runs a terminal command, or an automated worker fires at midnight. For example, the rule "only mark a reservation expired once its expiration timestamp has arrived" must hold identically for the HTTP API, CLI tool, and background job. If each channel implements its own copy of the rule, the same request can produce three different outcomes.

In **Clean Architecture**, a *use case* (or *interactor*) describes **one application goal and the sequence to achieve it**, independent of the delivery mechanism. HTTP controllers, CLI commands, schedulers, and message consumers are simply **input adapters**: they translate external inputs into the use case's input contract, call the same application boundary, and present results per their protocol. The use case uses entities, domain policies, and output ports; outer adapters implement those ports to talk to databases, system clocks, or external services.

This design fulfills the goals of the Clean Architecture module: separating **business policies** from UI, databases, and frameworks via the **Dependency Rule**; keeping entities, use cases, boundaries, adapters, and the composition root cleanly scoped; and allowing business logic to be tested without spinning up an HTTP server or database for every scenario.

This lesson belongs to the **Use Cases** chapter. After studying it, you will be able to:

- Distinguish **use case**, **input boundary**, **input adapter**, **output port**, **output adapter**, and **composition root**.
- Define a shared use case contract covering inputs, outcomes, errors, authorization, and guarantees.
- Invoke **the same interactor** from HTTP, CLI, workers/background jobs, and unit tests without duplicating policy.
- Place time, persistence, and ID generation behind ports so tests stay deterministic.
- Handle channel-specific differences in authentication, HTTP status codes, exit codes, retries, idempotency, and concurrency.
- Recognize when **not** to force distinct business goals into one use case merely because they modify the same entity.

## 1. The Problem: One Rule, Multiple Entry Points

Suppose a reservation system has four channels:

1. **HTTP API:** an administrator clicks "Expire reservation" in the UI.
2. **CLI:** an operations engineer runs a command to process a specific reservation.
3. **Background job:** a worker receives a reservation ID from a queue or scheduler when due.
4. **Tests:** tests invoke business behavior directly with test-controlled data and time.

All four paths share the same goal: **mark a due reservation as expired**, provided it is still in an expirable state.

### 1.1. Duplication-Prone Design

~~~ts
// HTTP controller
if (reservation.status === "HELD" &&
    Date.now() >= reservation.expiresAtEpochMs) {
  await db.reservations.update({ status: "EXPIRED" });
}

// CLI command
if (reservation.status !== "CONFIRMED") {
  await repository.expire(reservation.id);
}

// Background job
await db.reservations.setExpired(job.reservationId);
~~~

Three code snippets contain three inconsistent definitions of "eligible to expire." HTTP checks time; CLI only excludes one status; the worker skips status checks altogether. Every channel touches persistence and partial policy, making consistent outcomes nearly impossible.

Putting the logic into an HTTP endpoint and having CLI/workers call HTTP reduces duplication, yet **fails to fix ownership at the root**: policy stays coupled to HTTP, and internal tasks incur network/protocol overhead just to run an action inside the same application.

A remote HTTP API can be a reasonable boundary between two **independent systems**. But when HTTP, CLI, and workers are adapters of the same application, it is far better for them to depend on an **application-owned input boundary** instead of routing internal channels through a controller.

### 1.2. Shared-Goal Design

~~~text
HTTP request ──────┐
CLI arguments ──────┼──> ExpireReservationInputBoundary
Job message ────────┤               |
Unit test ──────────┘               v
                         ExpireReservationInteractor
                              |           |
                              v           v
                       Reservation     Output Ports
                         Entity       (Store, Clock)
                                          |
                                          v
                                    Outer Adapters
~~~

Different channels may need different ways to **parse input** and **present output**; that is the adapter's job. They do not need to carry formulas or state-transition rules inside each controller.

## 2. Defining Boundaries: What Must Stay the Same vs. What Can Differ?

| Concern | Unified in Application | Can Vary by Channel |
| --- | --- | --- |
| Goal | "Expire reservation when due and still valid." | UI button, CLI command, or scheduled job. |
| State rules | `HELD` can become `EXPIRED` if due; `CONFIRMED` cannot expire. | HTTP reads ID from URL; CLI from args; worker from message. |
| Authorization | Caller/actor must hold permission for the use case. | Auth mechanism: session/token, service principal, OS/SSO, or worker identity. |
| Time | Reliable timestamp from a `Clock` port. | Production adapter uses system clock; unit test uses fake clock. |
| Persistence | Update record only if status and version still match. | SQL, NoSQL, or in-memory test adapter. |
| Outcome | Business outcome codes distinguishing expired, already expired, not due, conflict. | HTTP status + JSON, CLI exit code + stdout/stderr, job ACK/retry/DLQ. |
| Logging | Protect sensitive data; enable operation traceability. | HTTP correlation ID, CLI command log, worker trace ID. |

**HTTP independence** does not mean "no contract." On the contrary, with multiple callers the contract must be **clearer**: which inputs are trusted, which errors are handleable, when success may be reported, and what guarantees apply.

### 2.1. Input Boundary Is Not Equal to Input DTO

- **Input DTO** is the data entering a use case, e.g., `ExpireReservationInput`.
- **Input boundary** is the operation contract, e.g., interface `ExpireReservationInputBoundary.execute(input)`.
- **Interactor** implements the contract, coordinating domain and ports.
- **Input adapter** receives HTTP/CLI/messages, constructs the DTO, and invokes the boundary.

Some small systems call the interactor class directly without a separate input interface; that can still be clean if controllers depend on a framework-free application API. Interfaces earn their keep when you need **a stable contract, interchangeable interactors, or isolated adapter testing**; avoid empty interfaces just to hit a class quota.

### 2.2. Output Ports Express Needs, Not Technology Names

The use case may need:

- `ReservationRepository.getById()`: fetch a reservation.
- `ReservationRepository.expireIfVersion()`: conditionally persist expiration.
- `Clock.nowEpochMs()`: obtain current time.

These interfaces must be defined on the inside owned by the use case. SQL adapters and system clock adapters depend on those interfaces. Application **does not import** `PrismaClient` or call `Date.now` directly for I/O.

When a port returns `SAVED`, the adapter must genuinely honor the **commitment semantics** (committed write conditioned on version), not merely match the TypeScript signature.

## 3. Designing a Channel-Independent Contract

Before writing controllers, specify the use case across these dimensions:

| Element | Illustrative Contract for `ExpireReservation` |
| --- | --- |
| **Input** | Non-empty `reservationId`; authenticated `actor` with identity/permissions from a trusted source. |
| **Decisions** | Only actors with `reservation:expire` may execute; only `HELD` past deadline transitions to `EXPIRED`. |
| **Success** | `EXPIRED` if update committed, or `ALREADY_EXPIRED` if already expired and no write was needed. |
| **Expected errors** | `INVALID_INPUT`, `FORBIDDEN`, `NOT_FOUND`, `NOT_DUE`, `INELIGIBLE`, `CONFLICT`. |
| **Guarantees** | Never expire early; never alter `CONFIRMED`/`CANCELLED`; never overwrite concurrent updates; never report `EXPIRED` without commit. |
| **Infrastructure errors** | DB or clock failures handled at operational boundary; never disguised as user input errors. |

The Input DTO contains no `Express.Request`, `CliParserResult`, or queue message structure. The Output DTO likewise contains no `HttpResponse` or exit code.

### 3.1. Structured Outcomes Beat Booleans

Returning `expire(id): Promise<boolean>` is far too ambiguous. `false` could mean not due yet, not found, unauthorized, or concurrent conflict. Each requires **a different reaction**:

| Application Outcome | Meaning | Possible Action |
| --- | --- | --- |
| `EXPIRED` | Change persisted per contract. | Show success; ACK job. |
| `ALREADY_EXPIRED` | No change needed; already expired. | Show already handled; ACK job. |
| `INVALID_INPUT` | ID or input violates contract. | Fix input; do not retry verbatim. |
| `FORBIDDEN` | Actor lacks required permission. | Request proper permission; alert on worker config. |
| `NOT_FOUND` | Reservation does not exist. | Display notice; possibly ACK obsolete job. |
| `NOT_DUE` | Reservation is still within validity period. | Reschedule for deadline; do not alter data. |
| `INELIGIBLE` | Confirmed or cancelled; cannot expire. | Stop; do not retry identical command. |
| `CONFLICT` | Competing update occurred between read and write. | Reload and re-evaluate; bounded retry if appropriate. |

Never lump all non-success cases into a generic "500 error." Each adapter maps them to its own presentation, while **semantics** are defined by application.

### 3.2. Actors Must Be Constructed by Trusted Adapters

An `actor.permissions` field in an input DTO is **not** an invitation for external callers to self-assert permissions. The HTTP adapter must derive permissions from verified auth mechanisms; the CLI adapter must verify operator identity via SSO, service principal, OS policy, or organizational mechanism; workers use dedicated service identities with scoped permissions.

The use case still **checks application-level permissions** so newly added channels cannot accidentally skip policy. Adapters are responsible for **verifying who the actor is**; the use case is responsible for **whether that actor may achieve this goal**.

## 4. Running Problem: Expiring a Reservation

The rules below are **learning assumptions**, not universal policies for every booking system:

1. A reservation starts in `HELD` with an expiration timestamp `expiresAtEpochMs`.
2. When current time is **greater than or equal to** expiration time, `HELD` may transition to `EXPIRED`.
3. `CONFIRMED` and `CANCELLED` cannot be transitioned to `EXPIRED` by this use case.
4. Calling this on an `EXPIRED` reservation triggers no further write; the use case returns `ALREADY_EXPIRED`.
5. Only an actor with `reservation:expire` permission may execute.
6. All updates to the same reservation use **version** to prevent lost updates.
7. No emails, refunds, or external notifications occur in this use case; if added later, separate consistency and idempotency guarantees must be defined.

### 4.1. Small Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> HELD
    HELD --> CONFIRMED: confirm()
    HELD --> CANCELLED: cancel()
    HELD --> EXPIRED: expire(now) when due
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

If a background job runs earlier than expected due to schedule drift, the entity still refuses to transition to `EXPIRED` early. If a user confirms the reservation right as the worker runs, the persistence adapter must prevent overwriting the newer update.

## 5. Entity Protecting State Transitions

The entity knows nothing of HTTP, CLI, or queues. It knows only **current state**, **deadline**, and **transition conditions**.

~~~ts
// domain/reservation.ts
export type ReservationStatus =
  | "HELD"
  | "CONFIRMED"
  | "CANCELLED"
  | "EXPIRED";

export type ReservationSnapshot = Readonly<{
  id: string;
  status: ReservationStatus;
  expiresAtEpochMs: number;
}>;

export class InvalidReservation extends Error {}
export class CannotExpire extends Error {}
export class NotDueYet extends Error {}

export class Reservation {
  private constructor(
    public readonly id: string,
    private state: ReservationStatus,
    public readonly expiresAtEpochMs: number,
  ) {}

  static restore(snapshot: ReservationSnapshot): Reservation {
    const statuses: readonly ReservationStatus[] = [
      "HELD", "CONFIRMED", "CANCELLED", "EXPIRED",
    ];
    if (!snapshot ||
        typeof snapshot.id !== "string" || !snapshot.id.trim() ||
        !statuses.includes(snapshot.status) ||
        !Number.isSafeInteger(snapshot.expiresAtEpochMs) ||
        snapshot.expiresAtEpochMs < 0) {
      throw new InvalidReservation("Invalid reservation snapshot");
    }
    return new Reservation(
      snapshot.id, snapshot.status, snapshot.expiresAtEpochMs,
    );
  }

  get status(): ReservationStatus {
    return this.state;
  }

  expire(nowEpochMs: number): "EXPIRED" | "ALREADY_EXPIRED" {
    if (!Number.isSafeInteger(nowEpochMs) || nowEpochMs < 0) {
      throw new InvalidReservation("Invalid evaluation timestamp");
    }
    if (this.state === "EXPIRED") return "ALREADY_EXPIRED";
    if (this.state !== "HELD") throw new CannotExpire();
    if (nowEpochMs < this.expiresAtEpochMs) throw new NotDueYet();

    this.state = "EXPIRED";
    return "EXPIRED";
  }
}
~~~

Key points:

- `Reservation.expire()` keeps state rules in the **domain**, independent of caller identity/channel.
- `nowEpochMs` is an absolute instant in milliseconds since Unix epoch. Comparisons avoid timezone bugs; **local-timezone display formatting** belongs in adapters.
- The condition `now >= expiresAt` is explicit. Tests can check `now = expiresAt - 1` and `now = expiresAt`.
- For `EXPIRED`, the method returns `ALREADY_EXPIRED` without mutating state, expressing **idempotency of entity effect**.
- Reconstitution from persistence validates basic format/status; severely corrupted data is never hidden behind a business `NOT_FOUND`.

A fuller model might include `confirm()` and `cancel()`; this example needs only `expire()` to focus on multi-channel invocation.

## 6. Application Defines the Contract and Output Ports

Application states needs without picking an ORM or framework. These types live in the application module:

~~~ts
// application/expire-reservation-contract.ts
export type VerifiedActor = Readonly<{
  subjectId: string;
  permissions: readonly string[];
}>;

export type ExpireReservationInput = Readonly<{
  reservationId: string;
  actor: VerifiedActor;
}>;

export type ExpireReservationResult =
  | Readonly<{
      ok: true;
      reservationId: string;
      outcome: "EXPIRED" | "ALREADY_EXPIRED";
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_DUE"
        | "INELIGIBLE"
        | "CONFLICT";
    }>;

export interface ExpireReservationInputBoundary {
  execute(input: ExpireReservationInput): Promise<ExpireReservationResult>;
}
~~~

`VerifiedActor` is a **contract name**: adapters must guarantee it came from verified auth. TypeScript alone cannot stop an adapter from copying `permissions` from a request body. Security still requires testing at real boundaries.

Output ports:

~~~ts
// application/expire-reservation-ports.ts
import type { Reservation } from "../domain/reservation";

export type LoadedReservation = Readonly<{
  reservation: Reservation;
  version: number;
}>;

export interface ReservationRepository {
  getById(id: string): Promise<LoadedReservation | null>;

  // Write EXPIRED only if record is still HELD, matches version,
  // and deadline has passed at observedAtEpochMs.
  // Return SAVED only after write has committed per contract.
  expireIfVersion(
    id: string,
    expectedVersion: number,
    observedAtEpochMs: number,
  ): Promise<"SAVED" | "CONFLICT">;
}

export interface Clock {
  nowEpochMs(): number;
}

export class ReservationStoreUnavailable extends Error {}
~~~

The name `expireIfVersion` deliberately expresses a tighter application need than a generic `save(any)`: avoid overwriting concurrent updates and never expire prematurely. The SQL adapter implements an atomic operation honoring the contract; an in-memory fake returns controlled outcomes in unit tests.

**Version is consistency metadata**, not domain business state. Keeping `LoadedReservation.version` outside the entity lets domain focus on expiration policy; another system could place version on the aggregate if that fits its architecture better.

## 7. Interactor Executes One Goal Without Channel-Specific Code

~~~ts
// application/expire-reservation-interactor.ts
import {
  CannotExpire, InvalidReservation, NotDueYet,
} from "../domain/reservation";
import type {
  ExpireReservationInput, ExpireReservationResult,
  ExpireReservationInputBoundary,
} from "./expire-reservation-contract";
import type {
  Clock, ReservationRepository,
} from "./expire-reservation-ports";

export class ExpireReservationInteractor
  implements ExpireReservationInputBoundary {

  constructor(
    private readonly reservations: ReservationRepository,
    private readonly clock: Clock,
  ) {}

  async execute(
    input: ExpireReservationInput,
  ): Promise<ExpireReservationResult> {
    if (!input ||
        typeof input.reservationId !== "string" ||
        !input.reservationId.trim() ||
        !input.actor ||
        typeof input.actor.subjectId !== "string" ||
        !input.actor.subjectId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("reservation:expire")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const loaded = await this.reservations.getById(input.reservationId);
    if (loaded === null) {
      return { ok: false, code: "NOT_FOUND" };
    }

    const observedAt = this.clock.nowEpochMs();
    let outcome: "EXPIRED" | "ALREADY_EXPIRED";
    try {
      outcome = loaded.reservation.expire(observedAt);
    } catch (error) {
      if (error instanceof NotDueYet) {
        return { ok: false, code: "NOT_DUE" };
      }
      if (error instanceof CannotExpire) {
        return { ok: false, code: "INELIGIBLE" };
      }
      // InvalidReservation (broken clock/snapshot) is an internal error;
      // do not convert it into user-facing INVALID_INPUT.
      throw error;
    }

    if (outcome === "ALREADY_EXPIRED") {
      return {
        ok: true,
        reservationId: loaded.reservation.id,
        outcome,
      };
    }

    const persisted = await this.reservations.expireIfVersion(
      loaded.reservation.id, loaded.version, observedAt,
    );
    if (persisted === "CONFLICT") {
      return { ok: false, code: "CONFLICT" };
    }

    return {
      ok: true,
      reservationId: loaded.reservation.id,
      outcome: "EXPIRED",
    };
  }
}
~~~

**The use case knows only the application goal:**

1. Validate input contract.
2. Check execution permission.
3. Read entity through repository port.
4. Read time from clock port.
5. Ask entity to apply business rules.
6. If a change is needed, ask repository for a conditional update.
7. Return a protocol-neutral application result.

There is no `req.params`, `console.log`, `process.exit`, `amqp.ack`, or `PrismaClient` in the interactor. Only after the SQL adapter returns `SAVED` post-commit does the use case return `EXPIRED`. On conflict, the in-memory entity changed, yet that object is never returned for reuse; persisted state **must not be assumed `EXPIRED`**.

**Crucial distinction:** if an operator wants to **cancel a reservation early** or a customer wants to **confirm a reservation**, those are **different goals**, requiring `CancelReservation` or `ConfirmReservation`. Never cram everything into `ExpireReservation` with a `force: true` flag letting channels bypass invariants.

## 8. HTTP Adapter: Translating Protocol to Application Contract

An HTTP input adapter typically handles authentication, payload limits, routing, and mapping outcomes to status/body.

~~~ts
// infrastructure/http/expire-reservation-route.ts (illustrative)
import type {
  ExpireReservationInputBoundary,
} from "../../application/expire-reservation-contract";

export function registerExpireRoute(
  router: Router,
  useCase: ExpireReservationInputBoundary,
) {
  router.post(
    "/reservations/:id/expire",
    requireAuthenticatedAdmin,
    async (req, res, next) => {
      try {
        const result = await useCase.execute({
          reservationId: req.params.id,
          // req.auth is populated by auth middleware from a trusted source.
          actor: {
            subjectId: req.auth.subjectId,
            permissions: req.auth.permissions,
          },
        });

        if (result.ok) {
          res.status(200).json({
            reservationId: result.reservationId,
            outcome: result.outcome,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          FORBIDDEN: 403,
          NOT_FOUND: 404,
          NOT_DUE: 409,
          INELIGIBLE: 409,
          CONFLICT: 409,
        } as const;
        res.status(statusByCode[result.code]).json({
          code: result.code,
        });
      } catch (error) {
        next(error); // Outer handler maps infrastructure outages to 503/500.
      }
    },
  );
}
~~~

This snippet assumes `Router`, `requireAuthenticatedAdmin`, and `req.auth` types are declared in the HTTP application. This is **illustrative adapter code**, not a library for domain use. For unauthenticated requests, middleware can return `401` before the use case runs; for authenticated actors lacking permission, the use case returns `FORBIDDEN` which the HTTP adapter maps to `403`.

The controller never compares `Date.now() >= expiresAt`, runs SQL, or reads `req.body.permissions`. Switching Express to Fastify or GraphQL changes only adapters and bootstrap; contracts and use cases stay intact while the business goal remains unchanged.

### 8.1. An API Endpoint Is Not a Use Case

One endpoint can invoke multiple use cases, yet each use case should have **one clear goal**. Conversely, multiple endpoints or channels can invoke the same use case.

For example, `POST /reservations/:id/expire` is an HTTP representation of the action; route names, status codes, request schemas, and framework auth mechanics must never dictate the internal shape of `Reservation`.

## 9. CLI Adapter: Same Use Case, Different Input/Output

A CLI can be an operations tool running in a pre-configured environment. The CLI adapter's job is to:

- Parse arguments, display help, and format messages.
- Verify identity/role via SSO, service principal, OS policy, or organization-approved mechanism.
- Invoke the **same** `ExpireReservationInputBoundary`.
- Map result codes to stdout/stderr and appropriate exit codes.

~~~ts
// infrastructure/cli/expire-command.ts (illustrative)
import type {
  ExpireReservationInputBoundary, VerifiedActor,
} from "../../application/expire-reservation-contract";

export async function runExpireCommand(
  reservationId: string,
  authenticatedActor: VerifiedActor,
  useCase: ExpireReservationInputBoundary,
): Promise<number> {
  const result = await useCase.execute({
    reservationId,
    actor: authenticatedActor,
  });

  if (result.ok) {
    console.log(result.outcome + ": " + result.reservationId);
    return 0;
  }

  console.error(result.code + ": " + reservationId);
  return result.code === "CONFLICT" ? 75 : 2;
}
~~~

Illustrative convention: `0` for success, `2` for business/input errors that should not be retried as-is, `75` for conflicts eligible for controlled retry. Exit codes are not universal semantics; the ops team must document tool conventions. Dependency failures are handled at the outermost CLI layer, logging and returning a transient error code rather than turning all exceptions into `INVALID_INPUT`.

**Never accept `--permissions=reservation:expire` as proof of authorization.** Permissions must come from a trusted context. Even a CLI test script must use verified auth or a controlled test environment rather than letting production become a tool where callers grant themselves permissions.

## 10. Background Worker: Same Goal, Plus Retries and Delivery Semantics

A background worker normally has no user clicking a button. It receives a message or ID produced by a scheduler, yet must still go through the use case to enforce **the exact same domain rules**.

~~~ts
// infrastructure/worker/expire-reservation-handler.ts (illustrative)
import type {
  ExpireReservationInputBoundary, VerifiedActor,
} from "../../application/expire-reservation-contract";

type ExpireReservationJob = Readonly<{ reservationId: string }>;
type JobOutcome = "ACK" | "RETRY_LATER" | "RESCHEDULE" | "DEAD_LETTER";

export async function handleExpireJob(
  job: ExpireReservationJob,
  serviceActor: VerifiedActor,
  useCase: ExpireReservationInputBoundary,
): Promise<JobOutcome> {
  // serviceActor is a service identity granted permissions by worker runtime.
  const result = await useCase.execute({
    reservationId: job.reservationId,
    actor: serviceActor,
  });

  if (result.ok) return "ACK"; // EXPIRED or ALREADY_EXPIRED

  switch (result.code) {
    case "NOT_DUE":
      return "RESCHEDULE";
    case "CONFLICT":
      return "RETRY_LATER";
    case "NOT_FOUND":
    case "INELIGIBLE":
      return "ACK";
    case "INVALID_INPUT":
    case "FORBIDDEN":
      return "DEAD_LETTER";
  }
}
~~~

This is an **illustrative message-handling policy**, not a default for every queue. `RESCHEDULE` must be implemented by a scheduler that knows or re-fetches the deadline before scheduling—never spinning in a tight loop. `RETRY_LATER` requires backoff, retry limits, and monitoring. Thrown infrastructure errors must be classified by the worker runtime for safe retries or dead-letter routing.

### 10.1. At-Least-Once Delivery and Idempotency

Many queuing systems can deliver **the same message multiple times**. A database can also commit successfully before the worker crashes prior to ACK, causing redelivery.

In our example:

1. First run: valid `HELD` transitions to `EXPIRED` and commits.
2. Redelivery: repository reads `EXPIRED`, entity returns `ALREADY_EXPIRED`.
3. Worker ACKs both outcomes without issuing a second update.

This is **idempotency of state effect**, not a promise that two calls return the identical result string. `EXPIRED` and `ALREADY_EXPIRED` differ while yielding the same final state.

If the use case also **sends emails, charges cards, or emits integration events**, guarding the status column alone is insufficient. You need stored idempotency keys or event IDs, transactional outbox writes, deduplication, and matching retry policies to prevent duplicate or lost side effects.

### 10.2. Using a Scheduler Does Not Skip Deadline Checks

Schedulers can fire early or late, worker clocks can drift, and reservation states can change after a job was queued. **Deadlines must still be verified when the use case runs**, never blindly trusting timestamps embedded in a message. Here `Clock` provides the trusted time; domain checks it and the SQL adapter re-checks the condition atomically.

## 11. Persistence Adapter Enforces Concurrency Guarantees

Suppose `reservations` has `id`, `status`, `expires_at_epoch_ms`, and `version`. A SQL adapter can implement `expireIfVersion()` as:

~~~sql
UPDATE reservations
SET status = 'EXPIRED',
    version = version + 1
WHERE id = :reservationId
  AND status = 'HELD'
  AND version = :expectedVersion
  AND expires_at_epoch_ms <= :observedAtEpochMs;
~~~

You must check **updated row count and commit outcome**:

- **One row updated/committed:** return `SAVED`.
- **Zero rows matched:** return `CONFLICT` so the caller reloads, because status, version, or deadline eligibility may have changed.
- **Database error:** translate into a clear dependency failure (or let the operational boundary handle it), never fake `SAVED`.

This is atomic in databases supporting transactional conditional updates. If multiple records must change or events must emit together, define transaction boundaries and additional consistency mechanisms.

**Critical condition:** every other write path altering reservations—such as `confirm` or `cancel`—must also consistently check and increment `version`. If any code path writes `status = 'CONFIRMED'` without bumping `version`, optimistic concurrency breaks.

### 11.1. Race Between Confirmation and Expiration

Suppose:

1. Worker reads `HELD` at version `7`.
2. User confirms; adapter saves `CONFIRMED` and bumps version to `8`.
3. Worker tries to write expiration with version `7`.

`UPDATE ... WHERE version = 7 AND status = 'HELD'` matches zero rows. The worker gets `CONFLICT` and does not overwrite `CONFIRMED`. On reload, the entity sees `CONFIRMED` and returns `INELIGIBLE` for expiration. A workflow can treat that as terminal and ACK the job.

Checking `status` on an in-memory entity without an atomic conditional save **cannot prevent this race condition**.

### 11.2. Distinguish Timeouts from Business Failures

If the database commits but the connection drops before returning, the caller may not know whether the command succeeded. Never treat a timeout as proof of "not expired." On retry, reload current state; if already `EXPIRED`, the use case returns `ALREADY_EXPIRED`. For actions with additional financial or notification effects, separate reconciliation/idempotency mechanisms are required.

### 11.3. Time Must Have a Clear Source and Semantics

`Clock` can wrap `Date.now()` in infrastructure:

~~~ts
// infrastructure/time/system-clock.ts
import type { Clock } from "../../application/expire-reservation-ports";

export class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
~~~

Local timezones only affect display and scheduling; epoch milliseconds represent an absolute instant. In distributed systems needing tight accuracy, specify the clock source, acceptable clock skew, and consider using database time as the authoritative source rather than individual worker clocks. If you switch time sources, the port contract must reflect **reliability** and **evaluation instant** rather than hiding semantic changes behind an identically named interface.

## 12. Composition Root Wires Use Cases and Adapters per Environment

The **composition root** is where an application selects concrete implementations for interfaces. It may know application, domain, and infrastructure; domain and application must never import the composition root.

~~~ts
// infrastructure/bootstrap.ts (illustrative)
const repository = new SqlReservationRepository(database);
const clock = new SystemClock();

const expireReservation = new ExpireReservationInteractor(
  repository,
  clock,
);

registerExpireRoute(router, expireReservation);
registerExpireCliCommand(expireReservation, verifiedCliIdentity);
registerExpireWorkerHandler(expireReservation, workerServiceIdentity);
~~~

`register...`, `SqlReservationRepository`, and identity providers here are illustrative adapters. Production might run the HTTP server, CLI, and worker in **three separate processes**; each process has its own composition root, yet all **share the same application/domain module** and adhere to the same contract.

### 12.1. Dependency Diagram

~~~mermaid
flowchart TB
    subgraph INPUTS["Outer Ring: Input Adapters"]
      HTTP["HTTP Controller"]
      CLI["CLI Command"]
      JOB["Worker / Scheduler Handler"]
    end
    subgraph APP["Application"]
      IB["ExpireReservationInputBoundary"]
      UC["ExpireReservationInteractor"]
      RP["ReservationRepository Port"]
      CP["Clock Port"]
    end
    subgraph DOMAIN["Domain"]
      RES["Reservation Entity"]
    end
    subgraph OUTPUTS["Outer Ring: Output Adapters"]
      SQL["SQL Repository"]
      CLOCK["System Clock"]
      BOOT["Composition Root"]
    end

    HTTP --> IB
    CLI --> IB
    JOB --> IB
    UC -. "implements" .-> IB
    UC --> RES
    UC --> RP
    UC --> CP
    SQL -. "implements" .-> RP
    CLOCK -. "implements" .-> CP
    BOOT --> HTTP
    BOOT --> CLI
    BOOT --> JOB
    BOOT --> UC
    BOOT --> SQL
    BOOT --> CLOCK
~~~

Arrows depict **source-code dependencies**, not runtime call sequence. Input adapters import the application boundary; the interactor uses domain and output ports; SQL/clock adapters import inner ports. The outer composition root references the pieces it wires together.

**Subtle point:** sharing the same interactor *instance* across processes is not required. "Same use case" means **same contract and business implementation**, while each process instantiates its own instance wired to appropriate DBs, configs, and identities.

## 13. Unit Testing the Use Case Without HTTP, CLI, or Queues

Because all I/O sits behind ports, tests can supply a fake repository and fake clock. Tests need neither a scheduler nor `sleep` waiting for real wall-clock time.

### 13.1. Controllable Fake Ports

~~~ts
// application/expire-reservation-interactor.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Reservation } from "../domain/reservation";
import { ExpireReservationInteractor } from "./expire-reservation-interactor";
import type {
  ReservationRepository, Clock,
} from "./expire-reservation-ports";

const authorized = {
  subjectId: "operator-1",
  permissions: ["reservation:expire"],
} as const;

function makeUseCase(
  state: "HELD" | "CONFIRMED" | "CANCELLED" | "EXPIRED",
  now: number,
) {
  const writes: Array<{
    id: string;
    expectedVersion: number;
    observedAt: number;
  }> = [];
  const reservation = Reservation.restore({
    id: "reservation-42",
    status: state,
    expiresAtEpochMs: 10_000,
  });
  const repository: ReservationRepository = {
    async getById() {
      return { reservation, version: 4 };
    },
    async expireIfVersion(id, expectedVersion, observedAt) {
      writes.push({ id, expectedVersion, observedAt });
      return "SAVED";
    },
  };
  const clock: Clock = { nowEpochMs: () => now };
  return {
    useCase: new ExpireReservationInteractor(repository, clock),
    writes,
  };
}

const due = makeUseCase("HELD", 10_000); // Exact expiration instant
assert.deepEqual(
  await due.useCase.execute({
    reservationId: "reservation-42", actor: authorized,
  }),
  { ok: true, reservationId: "reservation-42", outcome: "EXPIRED" },
);
assert.deepEqual(due.writes, [{
  id: "reservation-42", expectedVersion: 4, observedAt: 10_000,
}]);

const early = makeUseCase("HELD", 9_999);
assert.deepEqual(
  await early.useCase.execute({
    reservationId: "reservation-42", actor: authorized,
  }),
  { ok: false, code: "NOT_DUE" },
);
assert.equal(early.writes.length, 0);

const already = makeUseCase("EXPIRED", 12_000);
assert.deepEqual(
  await already.useCase.execute({
    reservationId: "reservation-42", actor: authorized,
  }),
  {
    ok: true, reservationId: "reservation-42",
    outcome: "ALREADY_EXPIRED",
  },
);
assert.equal(already.writes.length, 0);
~~~

This test proves **the use case uses ports correctly** without relying on real wall-clock time. Because the fake returns `SAVED` without touching a DB, it cannot prove SQL atomicity. Concurrency needs integration tests against a real adapter.

### 13.2. Full Test Matrix

| Condition | Expected Result | Appropriate Test |
| --- | --- | --- |
| Blank ID or malformed actor contract. | `INVALID_INPUT`; no storage queries. | Use case unit test. |
| Authenticated actor lacks permission. | `FORBIDDEN`; no entity read/write. | Use case unit test. |
| Reservation not found. | `NOT_FOUND`. | Use case unit test. |
| `HELD`, now 1ms before deadline. | `NOT_DUE`; no write. | Domain + use case unit test. |
| `HELD`, now equals deadline. | `EXPIRED` after `SAVED`. | Domain + use case unit test. |
| `HELD`, now past deadline. | `EXPIRED`. | Unit test. |
| Already `EXPIRED` in store. | `ALREADY_EXPIRED`; no extra write. | Domain + use case unit test. |
| `CONFIRMED` or `CANCELLED`. | `INELIGIBLE`. | Domain + use case unit test. |
| Adapter returns `CONFLICT`. | `CONFLICT`; never claims saved. | Use case unit test. |
| Two operations on same DB version. | Only one succeeds; later one never overwrites newer state. | SQL adapter integration test. |
| HTTP missing token or self-asserted permissions. | Rejected before or at boundary. | HTTP auth/adapter test. |
| CLI without trusted identity. | Does not grant permission from CLI flag. | CLI adapter test. |
| Worker receives duplicate message. | No duplicate effect; ACKs after handling. | Worker + integration test. |
| Domain imports HTTP/ORM or application imports SQL adapter. | Dependency Rule violation. | Static architecture test. |

### 13.3. Testing HTTP, CLI, and Workers Tests Adapters, Not Business Logic

To test adapters, create a **fake input boundary** returning a deterministic outcome:

~~~ts
const fakeBoundary: ExpireReservationInputBoundary = {
  async execute(input) {
    assert.equal(input.reservationId, "reservation-42");
    assert.equal(input.actor.subjectId, "operator-1");
    return {
      ok: true,
      reservationId: "reservation-42",
      outcome: "EXPIRED",
    };
  },
};
~~~

- HTTP tests use this fake to verify the route extracts the right ID, passes the verified actor, and maps the result to status/body.
- CLI tests verify argument parsing, output messages, and exit codes **without a database**.
- Worker tests verify `NOT_DUE` reschedules, `CONFLICT` performs bounded retry, and `ALREADY_EXPIRED` ACKs.
- Interactor unit tests use fake repository/clock to verify **business logic**.
- Repository integration tests against a real DB verify **port semantics**.

**Never call HTTP endpoints from unit tests to test use cases.** Testing use cases only through HTTP runs slower and blurs business failures with router/middleware issues.

## 14. Common Mistakes

### 14.1. Using HTTP Request as the Interactor Parameter

~~~ts
// Design that couples application to framework:
class ExpireReservation {
  execute(request: Express.Request): Promise<Express.Response> {
    // ...
  }
}
~~~

CLI and workers do not have `Express.Request`. Convert needed fields into a plain input DTO, return an application result, and let the controller handle protocol mapping.

### 14.2. Calling the Controller Directly from Background Jobs

A worker forging a fake request to call a controller couples the use case to middleware, router, and HTTP status handling. When worker and HTTP belong to the same app, call the **application input boundary**. If they are truly independent services, HTTP/gRPC between them may be needed as a system boundary, not as controller business logic.

### 14.3. Skipping Auth Checks Because Jobs Are "Internal"

A queue is not automatically a trusted source. The worker's service account should follow least privilege; messages should be authenticated or come from publisher-restricted infrastructure. The use case still checks application permissions. Never let `actor = { permissions: ["*"] }` be constructed from external message payloads.

### 14.4. Calling `Date.now()` Directly Inside Use Cases

Unit tests become dependent on wall-clock time or forced to monkey-patch global clocks. Pass time through a `Clock` port with a fake clock in tests; also define trusted time sources and skew handling across nodes.

### 14.5. Letting Use Cases Know SQL or Queue SDKs

An interactor calling `db.query()`, `queue.ack()`, or `process.exit()` binds the business goal to specific tech and channels. Use output ports for I/O; keep ack, logging, and exit codes in outer adapters.

### 14.6. Treating Every Error as Retryable

`NOT_DUE` needs rescheduling for the deadline, `FORBIDDEN` is a permissions problem, `INELIGIBLE` can terminate the job, and `CONFLICT` requires reloading; only transient errors and mutable conditions suit retries. Blind retries cause infinite loops, system overload, or duplicate side effects.

### 14.7. Equating "Safe to Retry" with "Always Returns Identical Response"

An operation can be idempotent in state effect while returning `EXPIRED` first and `ALREADY_EXPIRED` on retry. If product rules demand **replaying the exact original response**, store idempotency keys/outcomes and design an explicit replay policy.

### 14.8. Cramming Multiple Distinct Goals into One Method

`changeReservationStatus(id, targetStatus, force, skipChecks)` invites bypassing invariants and obscures intent. `ExpireReservation`, `ConfirmReservation`, and `CancelReservation` may share the same entity/repository yet are **different use cases** when actors, conditions, and outcomes differ.

### 14.9. Creating Ports Just to "Do Clean Architecture"

Not every pure function needs an interface. Ports belong at **boundaries with dependencies that need inversion**: databases, external systems, clocks, or capabilities needing fakes. Pure domain functions can be called directly by application.

### 14.10. Testing Use Cases Only with Fakes and Skipping Real Port Tests

A fake can return `SAVED` even if the real SQL adapter runs an unconditional `UPDATE`. You need integration/contract tests for atomicity, mapping, and transactions—especially under contention.

## 15. Process for Designing and Refactoring a Multi-Channel Use Case

1. **State the business goal in one sentence:** what outcome the actor wants, without mentioning HTTP routes, shell commands, or job names.
2. **Split use cases by goal:** expire, confirm, and cancel are separate actions when they have distinct policies.
3. **Specify input/output:** required fields, trusted source of actor, success outcomes, and expected errors.
4. **List invariants:** which rules belong to entities/domain services; what orchestration belongs in application.
5. **Define output ports:** storage, clock, event emission, external services, and their guarantees.
6. **Write the interactor depending only inward:** import no frameworks, logger SDKs, ORMs, or queue clients.
7. **Create fakes for unit tests:** control time, data, conflicts, and errors deterministically.
8. **Write channel adapters:** HTTP mapping, CLI args/exit codes, worker scheduling/ack/retries.
9. **Wire in the composition root:** each process/channel can have its own config while sharing the same business contract.
10. **Integration test:** conditional SQL updates, auth boundaries, duplicate messages, post-commit failures.
11. **Delete duplicated logic:** controllers, CLI, and workers no longer maintain divergent status checks.
12. **Verify imports/dependencies:** inner rings depend on no adapters; changing channels touches neither entities nor use cases.

When migrating a live system, write characterization tests for current behavior first, replace one channel at a time with an adapter calling the new use case, and compare contract outcomes. Never change business rules, protocols, and transaction semantics all at once without a matching test and migration plan.

## 16. Practice Exercises

### Exercise A — Moving Controller Logic into a Use Case

A controller reads `req.params.id`, queries a row via ORM, checks `Date.now()`, updates status, and sends `res.status(200)`. A CLI script copies that exact algorithm.

**Task:** list the components to extract.

**Hint:** Move state/deadline rules into the `Reservation` entity; put `ExpireReservationInputBoundary` and interactor in application; create `ReservationRepository` and `Clock` ports. HTTP/CLI adapters parse inputs, construct trusted actors, and map results; SQL/system clock adapters handle I/O; composition root wires dependencies.

### Exercise B — Background Job Firing Early

A scheduler dispatches a message at 09:59:59.999 while the reservation expires at 10:00:00.000.

**Task:** determine the application outcome and how the worker should react.

**Hint:** Entity throws `NotDueYet`; use case returns `NOT_DUE` without writing. Worker reschedules for the actual deadline or lets an on-time cron sweep pick it up; never tweak the clock or skip guards just to "get it done."

### Exercise C — Authentication Across Three Channels

An HTTP client sends `permissions = ["reservation:expire"]` in JSON; a CLI has an `--admin` flag; a worker receives unsigned messages with no publisher context.

**Task:** identify the risks and propose trusted actor sources for each channel.

**Hint:** HTTP extracts identity/permissions from verified auth middleware; CLI uses SSO/OS policy or an authorized service principal; worker uses a managed service identity with publisher-restricted queues. Never accept self-asserted permissions; the use case still checks application permissions.

### Exercise D — Two Competing Requests

HTTP and worker both read a `HELD` reservation at version `7`. HTTP confirms it; worker tries to expire it.

**Task:** prove why in-memory domain checks are insufficient and write a SQL condition preventing lost updates.

**Hint:** Both can observe the stale state. Use `UPDATE ... WHERE id = ? AND version = 7 AND status = 'HELD' ...` and increment version atomically; for the worker also add `expires_at_epoch_ms <= observedAt`. Only one update against the same version may commit. Reload after `CONFLICT` to decide next steps.

### Exercise E — Testing Without Wall-Clock Time

You want to test the `now == expiresAt` boundary without `sleep()`.

**Task:** design a fake clock and three boundary cases.

**Hint:** `Clock.nowEpochMs()` returns a test-controlled value. With `expiresAt = 10_000`, assert `9_999` returns `NOT_DUE`, `10_000` returns `EXPIRED`, and `10_001` returns `EXPIRED`. No system clock changes needed.

### Exercise F — When Not to Reuse the Same Use Case

HTTP lets customers cancel reservations; a worker marks reservations expired; CLI lets admins confirm bookings.

**Task:** should all three merge into `UpdateReservationStatus` just because they modify the `reservations` table?

**Hint:** No, because goals, actors, and business rules differ. Split into `CancelReservation`, `ExpireReservation`, and `ConfirmReservation`, sharing entities/Value Objects/domain policies where appropriate. "Multi-channel" means **one goal accessible through multiple adapters**, not cramming every goal into one technical command.

### Exercise G — Worker Crashes After Commit

The worker expires a reservation, the DB commits, and the process crashes before ACK. The queue redelivers the same message.

**Task:** propose the outcome and explain idempotency; if it also sends an email, what else is needed?

**Hint:** The retry sees `EXPIRED` and returns `ALREADY_EXPIRED`, making no second status write. If email must have an effective once-only guarantee, add event/outbox persistence and an idempotent notification consumer keyed by event ID; an idempotent entity method alone is not enough.

## 17. Multi-Channel Use Case Review Checklist

- [ ] Use case is named for an **application goal**, not an HTTP route or job runner.
- [ ] Input boundary takes plain DTOs; no `Request`, `Response`, ORM models, or queue message types.
- [ ] Actors come from a **trusted auth source** in each channel; use case enforces needed authorization.
- [ ] Entity/domain owns invariants and policies, not duplicated exclusively in controllers/CLI/workers.
- [ ] Use case depends only on domain and inner abstractions.
- [ ] Clocks, databases, and I/O sit behind ports with explicit contracts.
- [ ] Outcomes and errors have neutral semantics; HTTP/CLI/workers map them per channel.
- [ ] Use case has no `process.exit`, `console.log` as output, `ack/nack`, or framework libraries.
- [ ] Retries, timeouts, duplicate messages, and idempotency are defined by **real effects**.
- [ ] Write ports enforce atomic conditions where concurrent updates can conflict.
- [ ] Background schedulers cannot bypass time/state guards.
- [ ] Composition root may know adapters; domain/application never import it back.
- [ ] Use case unit tests use fake repository/clock; adapters and transactions have separate tests.
- [ ] HTTP, CLI, and workers call the **same input boundary** for the same goal without copying policy.
- [ ] Goals with distinct business rules remain separate use cases.

## Conclusion

Designing a use case callable from **HTTP, CLI, background jobs, or tests** is an exercise in **policy and contract ownership**, not just reusing a function. Application publishes inputs, outputs, permissions, and guarantees; domain enforces invariants; output ports state I/O needs; adapters translate protocols and run mechanisms; the composition root wires them together.

When multiple channels invoke `ExpireReservationInputBoundary`, they can differ in authentication, input parsing, error rendering, and retry handling while obeying a single state-transition rule. Thanks to the **Dependency Rule**, adding a new UI or swapping the SQL database does not force rewriting business logic. Unit tests invoke the interactor directly with a fake clock and repository, while integration tests prove real adapters honor transaction and concurrency commitments.
