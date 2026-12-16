# Checking Execution Preconditions and Resource Access at the Use Case

## 1. Validation decides whether an action is allowed to execute

A learner sends a request to cancel a course enrollment. The request may be syntactically valid and the token may be valid, yet the action must still be denied if the enrollment belongs to another learner, the course belongs to a different tenant, the enrollment is already completed, or the cancellation deadline has passed.

Therefore, validation at the Use Case is not merely checking input data. It must determine:

- **Is the input complete and valid to perform the capability?**
- **Does the authenticated actor have permission to perform this type of action?**
- **Does the actor have access to the right resource and the right tenant?**
- **Does the current state of the resource allow the action?**
- **Do those conditions still hold at the time data is written?**

In **Clean Architecture**, the inbound adapter verifies the protocol and translates the request into input. The Application Use Case coordinates access permissions, loads resources within the appropriate scope, and checks execution preconditions. The Domain protects state invariants. The database adapter performs conditional writes to prevent race conditions. These layers protect behavior together, each with a clear responsibility under the **Dependency Rule**.

Running example: a learner may only cancel their own Enrollment within the authenticated tenant, provided the Enrollment is not already cancelled and the cancellation deadline has not passed.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish authentication, authorization, input validation, and business invariants.
2. Enforce permissions at both the function level and resource level (object-level access).
3. Design Use Cases that accept an authenticated actor and load tenant-scoped data.
4. Decide when to return 403 and when to hide resources with 404.
5. Place state and deadline rules into the Domain instead of cramming them into controllers.
6. Detect TOCTOU and use conditional writes/versions to protect conditions at commit time.
7. Test access control, state transitions, tenant isolation, and concurrent contention.

## 2. Distinguishing four kinds of checks

| Kind | Question | Example | Primary responsibility |
| --- | --- | --- | --- |
| **Authentication** | Who is calling? | Does the token have a valid signature, issuer, audience, and expiry? | Inbound security adapter / identity provider |
| **Input validation** | Does the data match the expected shape and limits? | Is `enrollmentId` a valid UUID; does the body have no unknown fields? | HTTP/controller boundary; Application checks required contract |
| **Authorization** | Does the actor have permission to perform the action on this resource? | Is the learner the owner of the Enrollment? | Application access policy and data-protecting adapters |
| **Business validation** | Is the action valid according to state and business rules? | Is the Enrollment still within the cancellation window? | Domain, coordinated by the Use Case |

A valid token **does not prove** the actor can view every resource. A valid UUID **does not prove** the resource exists. Having the `LEARNER` role **does not prove** they own the requested Enrollment.

### 2.1. Authentication produces a trusted actor

The inbound authentication adapter verifies credentials and builds a structured principal/actor:

~~~ts
export type AuthenticatedActor = Readonly<{
  subjectId: string;
  tenantId: string;
  kind: "LEARNER" | "STAFF";
  permissions: readonly string[];
}>;
~~~

This data is produced after verifying a token/session or API credentials. Do not read `subjectId`, `tenantId`, `kind`, or `permissions` from a client-submitted JSON body or query string. TypeScript types do not replace verifying signature, issuer, audience, expiry, session revocation, or credential permissions.

The Use Case receives the actor via input as a value already authenticated by the inbound boundary. If multiple adapters call the same Use Case, each adapter must fulfill the authentication contract before constructing the actor.

## 3. Where does validation live in Clean Architecture?

The convention A → B in the diagram means **source code A depends on B**.

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile / Partner"]
  HTTP["HTTP Controller + Authentication"]
  INPUT["Parse and validate Request DTO"]
  UC["CancelEnrollment Use Case"]
  ACCESS["EnrollmentAccessPolicy"]
  DOMAIN["Enrollment.cancel(now)"]
  PORT["EnrollmentRepository Port"]
  DB["Database Adapter"]
  STORE["Database constraints / conditional update"]
  CLIENT --> HTTP
  HTTP --> INPUT
  INPUT --> UC
  UC --> ACCESS
  UC --> DOMAIN
  UC --> PORT
  DB --> PORT
  DB --> STORE
~~~

Execution flows from the client inward. However, Domain and Application do not import Express, HTTP status codes, ORMs, or authentication SDKs.

| Layer | Appropriate checks | What not to do |
| --- | --- | --- |
| Inbound adapter | JSON, UUID, headers, credentials, rate limits, request size | Decide cancellation deadlines or update state directly |
| Application Use Case | Actor capability; resource scope; coordinate access policy and Domain | Read `req/res` directly or invoke SQL |
| Domain | State transitions, deadlines, business invariants | Verify JWT signatures or HTTP role headers |
| Persistence adapter/database | Tenant-scoped queries, versions, unique/check constraints, conditional updates | Act as the sole interpreter of business policy |

Not every check needs to be duplicated verbatim in every layer. Place the **authoritative rule** where it belongs and add appropriate safeguards for boundaries that could be bypassed or face concurrency.

## 4. Example: cancelling a learner's Enrollment

### 4.1. Rules to protect

Business assumptions:

1. A learner may only cancel their own Enrollment within the same tenant.
2. Staff may cancel on behalf of a learner only with a dedicated permission.
3. An Enrollment can only be cancelled when in `PENDING` or `CONFIRMED` status.
4. Cancellation must occur before or at the published cancellation deadline.
5. An already `CANCELLED` Enrollment does not release seats a second time.
6. If data changed after reading, do not overwrite the new state with a stale snapshot.

Conditions 1–2 are **authorization**. Conditions 3–5 are **business rules**. Condition 6 is **concurrency protection**.

### 4.2. Application input and meaningful errors

~~~ts
// src/application/cancel-enrollment-contract.ts
export type CancelActor = Readonly<{
  subjectId: string;
  tenantId: string;
  kind: "LEARNER" | "STAFF";
  permissions: readonly string[];
}>;

export type CancelEnrollmentInput = Readonly<{
  actor: CancelActor;
  enrollmentId: string;
}>;

export type CancelEnrollmentOutput =
  | Readonly<{ outcome: "CANCELLED"; enrollmentId: string }>
  | Readonly<{ outcome: "ALREADY_CANCELLED"; enrollmentId: string }>;

export class InvalidUseCaseInput extends Error {}
export class ForbiddenAction extends Error {}
export class EnrollmentNotFound extends Error {}
export class ConcurrentModification extends Error {}
~~~

The Application contract contains no HTTP status codes. The inbound adapter decides how to represent these errors in HTTP. In a system using gRPC or CLI, the same Use Case can be invoked through another adapter and mapped according to that protocol.

### 4.3. Domain Entity protects state

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus =
  | "PENDING" | "CONFIRMED" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  status: EnrollmentStatus;
  cancellationDeadline: Date;
  version: number;
}>;

export class EnrollmentRuleViolation extends Error {
  constructor(
    public readonly code:
      | "CANCELLATION_WINDOW_CLOSED"
      | "ENROLLMENT_NOT_CANCELLABLE",
  ) {
    super(code);
  }
}

export class Enrollment {
  private status: EnrollmentStatus;

  constructor(private readonly data: EnrollmentSnapshot) {
    this.status = data.status;
  }

  cancel(now: Date): void {
    if (this.status === "CANCELLED") return;
    if (this.status !== "PENDING" && this.status !== "CONFIRMED") {
      throw new EnrollmentRuleViolation("ENROLLMENT_NOT_CANCELLABLE");
    }
    if (now.getTime() > this.data.cancellationDeadline.getTime()) {
      throw new EnrollmentRuleViolation("CANCELLATION_WINDOW_CLOSED");
    }
    this.status = "CANCELLED";
  }

}
~~~

The example uses `Date` for readability; in a real system, use an Instant/Clock abstraction and control timezone/precision. The Domain does not accept requests, actor tokens, or database clients. It only decides whether an Enrollment can transition state.

### 4.4. Access policy in Application

Access permissions depend on the authenticated actor and the loaded resource. We separate two questions:

- **Function-level:** is the actor allowed to invoke the cancel action type?
- **Object-level:** is the actor allowed to cancel this specific Enrollment?

~~~ts
// src/application/enrollment-access-policy.ts
import {
  ForbiddenAction, EnrollmentNotFound,
} from "./cancel-enrollment-contract";
import type {
  CancelActor,
} from "./cancel-enrollment-contract";
import type {
  EnrollmentSnapshot,
} from "../domain/enrollment";

export class EnrollmentAccessPolicy {
  assertCanInvoke(actor: CancelActor): void {
    if (actor.kind === "LEARNER") return;

    if (
      actor.kind === "STAFF" &&
      actor.permissions.includes("enrollment:cancel:any")
    ) return;

    throw new ForbiddenAction();
  }

  assertCanAccess(
    actor: CancelActor,
    enrollment: EnrollmentSnapshot,
  ): void {
    if (actor.tenantId !== enrollment.tenantId) {
      throw new EnrollmentNotFound();
    }

    if (
      actor.kind === "LEARNER" &&
      actor.subjectId === enrollment.learnerId
    ) return;

    if (
      actor.kind === "STAFF" &&
      actor.permissions.includes("enrollment:cancel:any")
    ) return;

    // Hide resource existence from an actor who does not own it.
    throw new EnrollmentNotFound();
  }
}
~~~

Permissions in this example are claims verified by the authentication boundary. In systems where permissions change frequently, the Use Case may need an Authorization Port to query a policy service or permission store; do not assume stale claims remain valid.

### 4.5. Output port and Use Case

~~~ts
// src/application/enrollment-repository.ts
import type {
  EnrollmentSnapshot,
} from "../domain/enrollment";

export interface EnrollmentRepository {
  findForTenant(
    enrollmentId: string,
    tenantId: string,
  ): Promise<EnrollmentSnapshot | null>;

  /**
   * Atomically set status=CANCELLED only when id, tenant, expectedVersion,
   * current status and cancellation deadline still permit the operation.
   * Return false when the condition no longer holds.
   */
  cancelIfVersionMatches(input: Readonly<{
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }>): Promise<boolean>;
}
~~~

~~~ts
// src/application/cancel-enrollment.ts
import { Enrollment } from "../domain/enrollment";
import type { EnrollmentRepository } from "./enrollment-repository";
import { EnrollmentAccessPolicy } from
  "./enrollment-access-policy";
import {
  InvalidUseCaseInput,
  EnrollmentNotFound,
  ConcurrentModification,
} from "./cancel-enrollment-contract";
import type {
  CancelEnrollmentInput, CancelEnrollmentOutput,
} from "./cancel-enrollment-contract";

export interface Clock {
  now(): Date;
}

export class CancelEnrollment {
  constructor(
    private readonly repository: EnrollmentRepository,
    private readonly access: EnrollmentAccessPolicy,
    private readonly clock: Clock,
  ) {}

  async execute(
    input: CancelEnrollmentInput,
  ): Promise<CancelEnrollmentOutput> {
    const actor = input?.actor;
    if (
      !input ||
      !actor ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      typeof actor.subjectId !== "string" ||
      !actor.subjectId.trim() ||
      typeof actor.tenantId !== "string" ||
      !actor.tenantId.trim() ||
      !Array.isArray(actor.permissions) ||
      !actor.permissions.every((permission) =>
        typeof permission === "string"
      ) ||
      (actor.kind !== "LEARNER" && actor.kind !== "STAFF")
    ) {
      throw new InvalidUseCaseInput();
    }

    // Check function-level permission before querying the resource.
    this.access.assertCanInvoke(actor);

    // Query is scoped by tenant to reduce cross-tenant access risk.
    const snapshot = await this.repository.findForTenant(
      input.enrollmentId,
      actor.tenantId,
    );
    if (!snapshot) throw new EnrollmentNotFound();

    // Check permission on the specific object, not just a general role.
    this.access.assertCanAccess(actor, snapshot);

    if (snapshot.status === "CANCELLED") {
      return {
        outcome: "ALREADY_CANCELLED",
        enrollmentId: snapshot.id,
      };
    }

    const enrollment = new Enrollment(snapshot);
    enrollment.cancel(this.clock.now());

    const saved = await this.repository.cancelIfVersionMatches({
      enrollmentId: snapshot.id,
      tenantId: snapshot.tenantId,
      expectedVersion: snapshot.version,
    });
    if (!saved) throw new ConcurrentModification();

    return { outcome: "CANCELLED", enrollmentId: snapshot.id };
  }
}
~~~

The Use Case orchestrates in the right order: validate input, check function-level capability, load the tenant-scoped resource, check object-level access, execute Domain rules, then save with a version check. It does not know how the HTTP controller sends the actor or what SQL the adapter uses.

**Ordering decisions are part of security.** Function-level authorization is checked before querying so an unauthorized actor cannot use the endpoint to probe resources. Object-level authorization is checked after loading the resource within the tenant scope.

## 5. Safe resource access: tenant scope and object-level permission

A common bug is checking only that the caller has the `LEARNER` role and then allowing them to read any Enrollment by ID. This is **Broken Object Level Authorization (BOLA/IDOR)**: knowing or guessing an ID does not grant permission to the object.

### 5.1. Scope queries directly in the repository

The repository should take `tenantId` as part of its contract:

~~~ts
const row = await db.enrollment.findFirst({
  where: {
    id: enrollmentId,
    tenantId: actor.tenantId,
  },
});
~~~

For learner operations, you can include `learnerId` in the query predicate:

~~~ts
const row = await db.enrollment.findFirst({
  where: {
    id: enrollmentId,
    tenantId: actor.tenantId,
    learnerId: actor.subjectId,
  },
});
~~~

This query reduces the risk of returning out-of-scope data, though it only fits if all actor types follow the same rule. If support staff can access based on permissions, the adapter needs a contract matching the policy; never silently drop the tenant filter.

### 5.2. 403 or 404?

| Situation | Usually appropriate response | Reason |
| --- | --- | --- |
| Missing or invalid credentials | 401 | Actor is not authenticated |
| Actor is not allowed to invoke cancellation | 403 | Function-level permission denied |
| Resource does not exist in tenant | 404 | No resource within scope |
| Resource exists but belongs to someone else and should not be disclosed | 404 | Hide object existence |
| Actor has access to the object, but state forbids cancellation | 409 or 422 per contract | Conflicts with business preconditions |

There is no mandatory rule that every object-level denial must return 404. It is a security/API contract decision. The system must be consistent and prevent attackers from distinguishing resources in another tenant via status codes, messages, or timing.

### 5.3. Preventing resource enumeration

- Using hard-to-guess IDs is a secondary defense, not a replacement for authorization.
- Query scoped by tenant and object.
- Standardize responses for "not found" and "not authorized to view" when concealment is required.
- Do not include sensitive resource details in public errors.
- Rate-limit ID-lookup endpoints and log scanning behavior.

## 6. Execution preconditions and race conditions

A Use Case may read a valid state that is then changed by another request before writing. This is a **time-of-check to time-of-use (TOCTOU)** bug.

~~~text
Request A: reads Enrollment = CONFIRMED, version 4
Request B: cancels Enrollment, writes version 5
Request A: uses snapshot version 4 to update further
~~~

If the adapter writes unconditionally, request A can overwrite B's change. Checks in the Use Case remain necessary to make the right decision, but the database must protect the condition at write time.

### 6.1. Conditional update with version

SQL example:

~~~sql
UPDATE enrollments
SET status = 'CANCELLED',
    version = version + 1,
    cancelled_at = statement_timestamp()
WHERE id = :id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status IN ('PENDING', 'CONFIRMED')
  AND cancellation_deadline >= statement_timestamp();
~~~

If the updated row count is 0, the data changed or the condition no longer holds. The adapter can return a conflict so the Use Case/client reloads state. Column names are illustrative; migrations and actual queries must match the schema.

The example uses PostgreSQL syntax with `statement_timestamp()` to evaluate the deadline at statement execution time. For other database engines, substitute the corresponding timestamp function and conditional update mechanism.

**Note:** if you need to distinguish a deleted resource, wrong tenant, expired deadline, and version conflict, the adapter may need additional queries/transactions. Do not guess the cause from `rowCount = 0` if the contract lacks sufficient data.

### 6.2. Permissions and conditions must still hold during the write

If permissions can be revoked concurrently, checking permissions only in the initial JWT may not be enough. Depending on requirements, the system needs:

- Short-lived tokens/claims with a defined acceptable revocation delay.
- An Authorization Port checking current permissions.
- Attaching version/authorization epoch to the command and verifying it inside the transaction.
- Using a policy snapshot or suitable locking for sensitive actions.

Do not add complex mechanisms if the business does not require them; explicitly document **when permissions are evaluated** and the acceptable revocation lag.

## 7. Mapping validation errors to the API

Application and Domain should not throw HTTP 403 or 409. The inbound adapter translates meaningful errors into status codes and the response contract:

| Application error | Example HTTP mapping |
| --- | ---: |
| InvalidUseCaseInput | 400 |
| ForbiddenAction | 403 |
| EnrollmentNotFound | 404 |
| CANCELLATION_WINDOW_CLOSED | 409 or 422 |
| ENROLLMENT_NOT_CANCELLABLE | 409 |
| ConcurrentModification | 409 |

Example mapper:

~~~ts
import {
  InvalidUseCaseInput,
  ForbiddenAction,
  EnrollmentNotFound,
  ConcurrentModification,
} from "../../application/cancel-enrollment-contract";
import {
  EnrollmentRuleViolation,
} from "../../domain/enrollment";

type ApiProblem = {
  status: number;
  code: string;
  title: string;
};

export function mapCancelError(error: unknown): ApiProblem {
  if (error instanceof InvalidUseCaseInput) {
    return { status: 400, code: "INVALID_INPUT", title: "Invalid request" };
  }
  if (error instanceof ForbiddenAction) {
    return { status: 403, code: "FORBIDDEN", title: "Not authorized to perform action" };
  }
  if (error instanceof EnrollmentNotFound) {
    return { status: 404, code: "ENROLLMENT_NOT_FOUND", title: "Enrollment not found" };
  }
  if (error instanceof ConcurrentModification) {
    return { status: 409, code: "ENROLLMENT_CHANGED", title: "Data has changed" };
  }
  if (error instanceof EnrollmentRuleViolation) {
    return {
      status: 409,
      code: error.code,
      title: "Cannot cancel enrollment in its current state",
    };
  }
  return { status: 500, code: "INTERNAL_ERROR", title: "An error occurred" };
}
~~~

This mapper is a simplified example; import error types from the exact Application/Domain locations and add internal logging with a correlation ID. Never include stack traces, SQL, tokens, or another user's resource details in responses.

## 8. Testing validation in the Use Case

Unit tests should prove both **allowed** and **denied** cases, while verifying there are no side effects when validation fails.

### 8.1. Small fake repository

~~~ts
import type { EnrollmentRepository } from
  "../src/application/enrollment-repository";
import type { EnrollmentSnapshot } from "../src/domain/enrollment";

class FakeEnrollmentRepository implements EnrollmentRepository {
  readonly cancelAttempts: Array<{
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }> = [];
  readonly lookups: Array<{ id: string; tenantId: string }> = [];
  result: EnrollmentSnapshot | null = null;
  saveResult = true;

  async findForTenant(id: string, tenantId: string) {
    this.lookups.push({ id, tenantId });
    return this.result;
  }

  async cancelIfVersionMatches(input: {
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }) {
    this.cancelAttempts.push(input);
    return this.saveResult;
  }
}
~~~

The following tests continue in the same test file; they use these implementations and error types:

~~~ts
import { CancelEnrollment } from
  "../src/application/cancel-enrollment";
import { EnrollmentAccessPolicy } from
  "../src/application/enrollment-access-policy";
import {
  EnrollmentNotFound,
  ForbiddenAction,
  ConcurrentModification,
} from "../src/application/cancel-enrollment-contract";
~~~

### 8.2. Owner can cancel within the deadline

~~~ts
import { it, expect } from "vitest";

it("allows learner to cancel their own Enrollment", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-20T00:00:00Z"),
    version: 4,
  };

  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  const result = await useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "learner-1",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  });

  expect(result.outcome).toBe("CANCELLED");
  expect(repository.cancelAttempts).toEqual([{
    enrollmentId: "enr-1",
    tenantId: "school-1",
    expectedVersion: 4,
  }]);
  expect(repository.lookups).toEqual([{
    id: "enr-1",
    tenantId: "school-1",
  }]);
});
~~~

### 8.3. Non-owning actor cannot cancel the resource

~~~ts
it("hides Enrollment belonging to another learner", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-owner",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-20T00:00:00Z"),
    version: 4,
  };
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "another-learner",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  })).rejects.toBeInstanceOf(EnrollmentNotFound);

  expect(repository.cancelAttempts).toHaveLength(0);
});
~~~

### 8.4. Without function-level permission, do not query the resource

~~~ts
it("rejects staff lacking permission before querying", async () => {
  const repository = new FakeEnrollmentRepository();
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "staff-1",
      tenantId: "school-1",
      kind: "STAFF",
      permissions: [],
    },
  })).rejects.toBeInstanceOf(ForbiddenAction);

  expect(repository.lookups).toHaveLength(0);
  expect(repository.cancelAttempts).toHaveLength(0);
});
~~~

### 8.5. Expired deadline or resource version changed

~~~ts
it("rejects when cancellation deadline has passed", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-01T00:00:00Z"),
    version: 4,
  };
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "learner-1",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  })).rejects.toThrow("CANCELLATION_WINDOW_CLOSED");
  expect(repository.cancelAttempts).toHaveLength(0);
});

it("reports conflict when version has changed", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-20T00:00:00Z"),
    version: 4,
  };
  repository.saveResult = false;
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "learner-1",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  })).rejects.toBeInstanceOf(ConcurrentModification);
});
~~~

Fakes test Use Case decisions. They do not prove the database performs conditional updates properly; that requires integration tests.

## 9. Testing authorization and tenant isolation against a real adapter

With a test database, create at least two tenants and two learners:

| Actor | Enrollment | Expected outcome |
| --- | --- | --- |
| Learner A, tenant A | Belongs to Learner A, tenant A | Allowed if status/deadline are valid |
| Learner A, tenant A | Belongs to Learner B, tenant A | Not found or hidden |
| Learner A, tenant A | Belongs to Learner A, tenant B | Not found in scope |
| Staff lacking permission | Any Enrollment | 403 before lookup |
| Staff with permission in right tenant | Enrollment in granted tenant | Allowed per policy |
| Staff with permission but different tenant | Enrollment outside tenant | Access denied |

Integration tests must verify both the **response** and **database state** after a rejected request: no changes to status, version, audit records, or outbox events.

### 9.1. Conditional updates must run on a real database

A concurrency test should:

1. Seed Enrollment version 4 in `CONFIRMED` status.
2. Read the snapshot twice for two requests from the same actor.
3. Request A saves `CANCELLED` status with `expectedVersion` 4 and succeeds.
4. Request B tries to save the stale snapshot with `expectedVersion` 4 and must fail.
5. Re-read the database and confirm status is `CANCELLED` and version incremented only once.

Do not use a fake `Map` to draw conclusions about row locks, transaction isolation, or SQL affected-row semantics.

## 10. Cases requiring careful analysis

| Case | Design question |
| --- | --- |
| Actor has role but does not own object | Is access role-based or does it require object-level permission? |
| Resource is in another tenant | Should 404 be returned to conceal it? |
| Resource deleted between read and write | Should the adapter report not found or conflict? |
| Permission revoked while request is in flight | At what point is permission evaluated? |
| Two requests cancel simultaneously | Does the second return `ALREADY_CANCELLED` or conflict? |
| Domain rule held at read time but failed at write time | How do conditional updates/transactions protect it? |
| Permission-checking dependency fails | Fail closed; never treat an error as permission granted |
| Admin acts on behalf of a learner | Are both the acting actor and affected subject audited? |

### 10.1. Fail closed when permissions cannot be verified

If the Authorization Port or identity provider cannot verify current permissions, never default to allowing the action. Depending on operational policy, the Use Case/API can return a dependency-unavailable error; what matters is **never interpreting an authorization check failure as permission granted**.

### 10.2. Acting on behalf and auditing

When staff cancels on behalf of a learner, distinguish:

- **Actor:** the staff member performing the action.
- **Subject/resource owner:** the affected learner.
- **Permission:** the privilege allowing staff to act on behalf.
- **Audit:** who acted, on which resource, when, and for what reason or ticket if policy requires it.

Do not replace the actor's `subjectId` with the Enrollment owner's `learnerId` just to make the policy pass. Keep both identities separate in Application input and audit events.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Authenticate token only and trust every ID | IDOR/BOLA | Authorize by object and tenant |
| Check only general role | Users with the same role access each other's data | Check ownership or specific permissions |
| Read `tenantId` from request body | Cross-tenant access | Take tenant from authenticated principal |
| Check permissions only in the frontend | Clients can call APIs directly | Enforce at server-side Use Case/boundary |
| Put business rules in controllers | Other UIs can bypass rules | Move invariants into the Domain |
| Return 403/404 inconsistently | Leaks resource existence | Publish a clear concealment policy |
| Read then write without version/condition | TOCTOU, lost updates | Conditional write/optimistic concurrency |
| Allow through when authorization service errors | Fail open | Fail closed, report controlled error |
| Use fakes to prove SQL constraints | Tests create a false sense of security | Integration tests against a real database |
| Use exception messages as API contract | Clients depend on internal text | Stable error codes/types and mappers |

## 12. Review checklist for Use Case validation

- [ ] Input contract is validated before use; request parsing lives in the inbound adapter.
- [ ] Actor is constructed from verified authentication, not taken from body/query.
- [ ] Function-level permission is checked before queries where appropriate.
- [ ] Resource queries are always scoped by tenant/authorization context.
- [ ] Object-level access is checked on the specific resource.
- [ ] 403/404 policy is chosen consistently and does not leak out-of-scope data.
- [ ] Domain Entity protects state and execution preconditions.
- [ ] Data writes use version/conditional updates to prevent TOCTOU.
- [ ] Dependency errors while verifying permissions are never treated as allow.
- [ ] No side effects occur when input, permissions, or business rules are rejected.
- [ ] Audits distinguish actor, subject, and resource when acting on behalf of someone.
- [ ] Unit tests cover allowed/denied, tenant, ownership, deadline, and conflict cases.
- [ ] Integration tests verify tenant isolation and conditional writes on a real database.
- [ ] Error mapper does not leak stack traces, SQL, tokens, or unauthorized resources.

## 13. Practice exercise

An API allows learners to view and cancel enrollments. Currently the controller only checks if a token exists, takes `enrollmentId` from the URL, and calls the repository:

~~~ts
// INTENTIONALLY WRONG
app.delete("/enrollments/:id", async (req, res) => {
  if (!req.headers.authorization) {
    return res.sendStatus(401);
  }
  await db.enrollment.delete({ where: { id: req.params.id } });
  return res.sendStatus(204);
});
~~~

**Requirements:**

1. List the authentication, function-level authorization, object-level authorization, and tenant isolation risks.
2. Design `AuthenticatedActor` constructed after credential verification.
3. Write Application input, `EnrollmentAccessPolicy`, and Domain rules for the cancellation deadline.
4. Design `EnrollmentRepository` with tenant-scoped queries and a save accepting `expectedVersion`.
5. Write a Use Case that checks permissions first, loads the scoped resource, verifies ownership, and only then executes business rules.
6. Decide which cases return 403 and which return 404; explain the risk of resource enumeration.
7. Write unit tests for owner, non-owner, staff lacking permission, different tenant, expired deadline, and concurrent modification.
8. Write an integration test using two tenants and two learners, confirming rejected requests do not mutate the database.
9. Design a conditional update so two simultaneous cancel requests do not overwrite each other.
10. Describe how to audit when staff is allowed to cancel on behalf of a learner and how to handle temporary authorization service unavailability.

**Self-assessment hint:** a valid token only tells you who is calling. Permission for a capability does not automatically grant permission for every object. State rules belong in the Domain, while permissions and access scope are coordinated by the Use Case. A successful check on read is insufficient if conditions can change before the write.

## 14. Summary

Validation at the Use Case is the coordination point between **the authenticated actor, resource access permissions, and business preconditions**. Inbound adapters verify credentials and request shape; the Application checks function-level permissions, tenant scope, and object-level access; the Domain decides whether state can transition; and the persistence adapter/database protects writes against concurrency.

A safe Use Case does not merely return the right result when everything is valid. It also rejects at the right time, avoids leaking out-of-scope resources, produces no side effects when validation fails, and does not overwrite changed data. Combining unit tests with integration tests for tenant isolation and conditional writes verifies these boundaries while preserving the **Dependency Rule**.
