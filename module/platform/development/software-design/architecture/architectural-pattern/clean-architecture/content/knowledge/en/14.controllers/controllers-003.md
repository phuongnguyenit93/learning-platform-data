# Passing Actor Identity and Necessary Context into Application Contracts

## 1. The Problem: Use Cases Need to Know Who Is Requesting an Action

A learner submits a request to enroll in a course. The HTTP controller receives the request, middleware verifies the token, and the system obtains the user's identity. When calling the use case, the application needs to know **who is performing the action**, **whom the action affects**, **within which tenant**, and what context actually affects the decision.

If the controller passes the raw `Request`, `Session`, or JWT object into the use case, application policy becomes coupled to the outer layer. If the controller passes only `courseId` and omits the caller's identity, the use case cannot verify ownership, delegation permissions, or tenant boundaries.

This lesson focuses on passing **actor identity** and **necessary execution context** into application contracts in an explicit, minimal, and trustworthy way.

This lesson belongs to the **Controllers** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems are easier to change.

After this lesson, learners will be able to:

1. Distinguish **actor**, **target/subject**, **authenticated principal**, **tenant**, and **execution metadata**.
2. Design command/query contracts that accept verified identity without depending on an HTTP framework.
3. Distinguish identity authentication from checking permission to perform an action on a specific resource.
4. Properly handle self-service actions and delegated actions performed on someone else's behalf.
5. Include tenant, time, idempotency, and metadata in the right contracts when the business truly requires them.
6. Preserve the identity of the executing actor for auditing, even when the action is performed by an administrator or service.
7. Write tests covering identity spoofing prevention, cross-tenant access, missing permissions, and context propagation bugs.

> **Core Principle:** The controller translates a verified identity into neutral input data. The use case remains responsible for checking permissions and application-level rules. `ActorContext` is neither a copy of a JWT nor an entire HTTP request.

## 2. Distinguishing Concepts Before Designing Contracts

Terms such as user, actor, principal, subject, and context are often used interchangeably. Their meanings must be aligned before naming fields.

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Actor** | Who initiates or executes the action? | Learner, support staff, service account |
| **Target / Subject** | Who or what is affected by the action? | The enrolled learner, the canceled enrollment |
| **Authenticated principal** | What identity did the system verify from credentials? | `learner-42` inside a verified token |
| **Tenant** | Which organization/customer scope does the action belong to? | `tenant-school-a` |
| **Authorization** | Is the actor permitted to perform this action on the target/resource? | Staff may enroll learners belonging to their assigned school |
| **Execution metadata** | What technical or operational info helps handle the request? | Correlation ID, request ID, idempotency key |
| **Business context** | What facts alter the meaning of a business decision? | Effective timestamp, chosen time zone, transaction type |

### 2.1. Actor and Target Are Not Necessarily the Same Person

In a self-enrollment operation:

- Actor: `learner-42`.
- Target learner: `learner-42`.
- Course: `clean-101`.

In a support staff assisted enrollment operation:

- Actor: `staff-17`.
- Target learner: `learner-42`.
- Course: `clean-101`.

If only a single `learnerId` field is passed, the system can confuse the initiator with the affected person. That corrupts permission checks, audits, and reporting.

A clear contract keeps two distinct identities: `actorId` and `targetLearnerId`. For self-service actions, the target can be inferred from the actor per use case policy; for delegated actions, the target must be explicitly specified and authorized.

### 2.2. Authentication Differs from Authorization

- **Authentication:** is the credential valid and which principal does it represent?
- **Authorization:** can that principal perform this specific action on this specific resource?

Token-verification middleware succeeding only proves identity according to the authentication mechanism. It does not automatically prove that person can cancel every enrollment, view every profile, or operate across every tenant.

For instance, a staff member holding role `STAFF` is not automatically allowed to alter every enrollment. Permissions may depend on tenant, course, support relationship, request state, and current policy.

### 2.3. Actor Identity Is Not an Access Token

JWTs, session cookies, API keys, and OAuth tokens are **credentials** used for authentication. `ActorContext` carries only verified facts needed by the use case.

Do not pass into application:

- Raw bearer tokens or cookies.
- The `Authorization` header.
- Unrelated arbitrary claims.
- Framework `Request`, `Session`, or `SecurityContext`.
- Secrets, refresh tokens, or provider credentials.

When a use case needs to know who the actor is, pass a stable identifier and the required scope; do not force domain/application to decode JWTs.

## 3. From Credential to `ActorContext`: Responsibility of Inbound Adapters

An HTTP request can pass through this chain:

1. The HTTP server receives bytes, headers, cookies, and body.
2. Authentication middleware verifies signature/credentials, issuer, audience, expiration, and system auth rules.
3. Middleware creates an internal **trusted principal**.
4. The controller validates transport input, extracts the actor, and maps it into a command/query DTO.
5. The application use case checks authorization and business rules.

```mermaid
sequenceDiagram
    autonumber
    actor User as Learner
    participant HTTP as HTTP Server
    participant Auth as Authentication Middleware
    participant Controller as Controller
    participant UC as Application Use Case
    participant Policy as Authorization / Domain Policy

    User->>HTTP: Request + credential
    HTTP->>Auth: Verify credential
    Auth-->>HTTP: Trusted Principal
    HTTP->>Controller: Request + principal
    Controller->>Controller: Parse input, map ActorContext
    Controller->>UC: execute(command)
    UC->>Policy: Check permissions and conditions
    Policy-->>UC: Decision
    UC-->>Controller: Application result
    Controller-->>User: HTTP response
```

The diagram illustrates **runtime flow**. In source code, the controller imports application input contracts; application does not import HTTP middleware, JWT libraries, or framework security packages.

### 3.1. Trusted Principal Is Produced by the Authentication Adapter

An illustrative internal type:

```ts
// adapters/http/security/AuthenticatedPrincipal.ts
export type AuthenticatedPrincipal = Readonly<{
  subjectId: string;
  tenantId: string;
  actorKind: "LEARNER" | "STAFF" | "SERVICE";
}>;

// Middleware creates this type only after credentials have been verified.
```

This type is **not client-asserted data**. Middleware must build it from verified credentials and a trusted tenant source. If a token contains `tenantId`, the system must still verify that the claim was issued by a trusted issuer and matches the target resource.

In real applications, a framework `Principal` type may be used in middleware. However, it should be converted to a neutral type at the controller/use case boundary instead of passing the framework principal through all layers.

### 3.2. Controllers Do Not Construct Identity from the Body

Do not do this:

```ts
// WRONG: client can spoof learnerId.
const command = {
  learnerId: req.body.learnerId,
  courseId: req.params.courseId
};

await registerForCourse.execute(command);
```

A client could send someone else's `learnerId`. The controller must obtain the actor from the authenticated principal:

```ts
// RIGHT: actor comes from middleware-verified principal.
const command = {
  actor: {
    actorId: principal.subjectId,
    tenantId: principal.tenantId,
    actorKind: principal.actorKind
  },
  courseId: parsedCourseId
};

await registerForCourse.execute(command);
```

If an API allows staff to enroll on someone's behalf, `targetLearnerId` is a separate field with an explicit contract; never overwrite `actorId` with the target.

## 4. Putting the Actor into Application Contracts

Application contracts need to express business intent and relevant identity. Not every command needs the entire request context.

### 4.1. Small and Neutral `ActorContext`

```ts
// application/contracts/ActorContext.ts
export type ActorKind = "LEARNER" | "STAFF" | "SERVICE";

export type ActorContext = Readonly<{
  actorId: string;
  tenantId: string;
  actorKind: ActorKind;
}>;
```

These three fields carry direct meaning:

- `actorId`: who is initiating the action.
- `tenantId`: organizational scope of the action.
- `actorKind`: principal kind used to apply the right policy.

Do not include `roles: string[]` simply because a token holds many roles. If a use case needs specific roles/permissions, clarify which permissions apply, which source is authoritative, and when they are checked. Role claims can be stale or too coarse compared to resource-level permissions.

### 4.2. Commands Keep Actor and Target Separate

```ts
// application/commands/RegisterForCourse.ts
import type { ActorContext } from "../contracts/ActorContext";

export type RegisterForCourseCommand = Readonly<{
  actor: ActorContext;
  courseId: string;

  // Omitting targetLearnerId means registering the actor themselves,
  // if actorKind is LEARNER.
  targetLearnerId?: string;
}>;

export type RegisterForCourseResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "forbidden" }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>;

export interface RegisterForCourseInput {
  execute(command: RegisterForCourseCommand):
    Promise<RegisterForCourseResult>;
}
```

The command contains no HTTP status codes, `Request`, JWTs, ORM models, or connections. It represents **who requests registration**, **which course to enroll in**, and, when present, **which learner to enroll**.

Not every application contract must nest `actor` inside an object. Some codebases pass actor as a separate parameter or use a command envelope. What matters is that identity is strongly typed, passed explicitly, and framework-independent.

### 4.3. When Can Target Be Inferred?

For “learner enrolls themselves,” if the actor is `LEARNER` and the command omits `targetLearnerId`, the use case can use `actor.actorId`.

For `STAFF` or `SERVICE`, target should never be inferred from `actorId`, because the actor may not be a learner. The use case requires an explicit target and verifies delegation permissions.

This rule prevents support staff from accidentally enrolling their own staff account or treating a service account as a learner.

## 5. Authorization Must Be Checked at the Right Layer

The controller can reject requests missing credentials or lacking broad scopes. However, verifying **permission on a specific resource** must be enforced in the application/use case or a policy invoked by the use case.

Examples:

- A learner may only enroll themselves.
- Staff may only enroll learners within their assigned tenant.
- Service accounts may only operate within their granted integration scope.
- A learner must not access enrollments in another tenant even if they guess an ID.

### 5.1. Output Port for Delegation Permissions

If delegation permissions are stored in the system or provided by an authorization service, application can declare a port:

```ts
// application/ports/EnrollmentAuthorization.ts
import type { ActorContext } from "../contracts/ActorContext";

export interface EnrollmentAuthorization {
  canRegisterForLearner(input: Readonly<{
    actor: ActorContext;
    targetLearnerId: string;
    courseId: string;
  }>): Promise<boolean>;
}
```

This port belongs to application because the use case needs the ability to check permissions. An adapter can query a permission store or call an authorization service. The contract returns a neutral outcome, not an `AxiosResponse`, SQL row, or HTTP 403.

If authorization is a pure, stable rule with all facts available in the domain, a pure policy can replace the port. If permissions depend on mutable data or external systems, a port is more appropriate.

### 5.2. Do Not Rely Solely on Roles in Tokens

A token might state `role = STAFF`, yet that does not prove the staff member is allowed to enroll every learner. Resource permissions typically require:

- Tenant/resource scope.
- Relationship between staff and learner.
- Permitted operation types.
- Current state of the target object.
- Permission expiration or version.

If permissions are revoked while a request is in flight, you must decide on the consistency level. Sensitive operations may require checking permissions inside the same transaction/snapshot as the write, or using a grant/version with clear expiration. Never assume a check before a transaction always guarantees permissions remain valid at commit time.

## 6. Self-Service and Delegated Actions: Never Mix Actor with Target

### 6.1. Self-Service Action

```ts
const selfServiceCommand: RegisterForCourseCommand = {
  actor: {
    actorId: "learner-42",
    tenantId: "school-a",
    actorKind: "LEARNER"
  },
  courseId: "clean-101"
  // targetLearnerId omitted: target is learner-42.
};
```

The use case infers target `learner-42` from the actor kind. Clients cannot pick a target simply by changing a body field.

### 6.2. Staff Acting on Behalf of a Learner

```ts
const delegatedCommand: RegisterForCourseCommand = {
  actor: {
    actorId: "staff-17",
    tenantId: "school-a",
    actorKind: "STAFF"
  },
  courseId: "clean-101",
  targetLearnerId: "learner-42"
};
```

In this case:

- Actor is `staff-17`.
- Target learner is `learner-42`.
- Tenant is `school-a`.
- The use case must check whether the staff member has permission to act for this learner.
- Audit logs must record the executor as `staff-17` and the affected person as `learner-42`.

Do not write:

```ts
// WRONG: loses the identity of who actually performed the action.
const command = {
  learnerId: "learner-42"
};
```

If only the target is recorded as the actor, audit logs will falsely record that the learner self-enrolled. This compromises incident investigation, reconciliation, customer support, and legal accountability.

### 6.3. Service Accounts and Background Actions

A message consumer or background job may act on behalf of an automated workflow. The actor then is a service principal, such as `enrollment-sync-service`, not an imaginary human user.

If the original workflow initiator must be recorded, keep a separate attribution field like `initiatedByActorId` or verified event provenance metadata. Never spoof `actorId` as a human user just to make logs look nicer.

## 7. Tenant Context Is Part of the Contract in Multi-Tenant Systems

In multi-tenant applications, `tenantId` governs **data scoping** and can affect policies. Therefore, it must neither be omitted nor read solely from a query string.

### 7.1. Tenant Source Must Be Trusted

A tenant can be determined from:

- An authenticated principal, if the identity provider issues a trusted tenant claim.
- Verified tenant membership from a session/authorization store.
- A trusted service context for service-to-service calls.

Do not blindly trust `tenantId` in an arbitrary body or header. If a product lets users switch active tenants, that selection must be verified against current memberships before creating `ActorContext`.

### 7.2. Tenant Scope Must Reach Reads and Writes

```ts
// application/ports/RegistrationTransaction.ts
export interface RegistrationSession {
  loadFacts(input: Readonly<{
    tenantId: string;
    learnerId: string;
    courseId: string;
  }>): Promise<RegistrationFacts | null>;

  insertActive(input: Readonly<{
    tenantId: string;
    actorId: string;
    learnerId: string;
    courseId: string;
    enrollmentId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}
```

`tenantId` must not sit in the command only to be ignored later. Adapters must apply it to every tenant-scoped query, for instance:

```sql
SELECT ...
FROM courses
WHERE tenant_id = $1
  AND course_id = $2;
```

Likewise, inserts/updates must attach the correct tenant and verify that the learner and course belong to that tenant. Database row-level security, composite foreign keys, or constraints can act as an **additional defense layer**, but they do not replace application authorization.

### 7.3. Do Not Leak Other Tenants' Data

When a course ID does not exist in the current tenant or belongs to another tenant, the system may return the same `course_not_found` outcome to prevent cross-tenant resource enumeration. Choosing 404 or 403 is a product security contract; what matters is consistency and not returning out-of-scope data.

## 8. Application Use Case: Explicit Contract, Permission Check, and Audit Preservation

The following example combines actor context, target, authorization port, and transaction boundary. Domain policy handles enrollment conditions; application decides who is permitted to request the action.

### 8.1. Domain Policy Does Not Need to Know HTTP Principals

```ts
// domain/RegistrationPolicy.ts
export type RegistrationFacts = Readonly<{
  existingActiveEnrollmentId: string | null;
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_unavailable" }
  | { kind: "course_full" }
  | { kind: "allowed" };

export class RegistrationPolicy {
  evaluate(
    facts: RegistrationFacts,
    nowEpochMs: number
  ): RegistrationDecision {
    if (!Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity ||
        !Number.isSafeInteger(nowEpochMs)) {
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (facts.existingActiveEnrollmentId !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveEnrollmentId
      };
    }

    if (!facts.published ||
        !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "course_unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "course_full" };
    }

    return { kind: "allowed" };
  }
}
```

The policy does not accept `ActorContext` if the actor does not alter capacity or course rules. Nor does it import authentication middleware. Permission to perform the action is checked by the use case before invoking the policy.

### 8.2. Output Ports Owned by Application

```ts
// application/ports/RegistrationPorts.ts
import type { ActorContext } from "../contracts/ActorContext";
import type { RegistrationFacts } from "../../domain/RegistrationPolicy";

export interface EnrollmentAuthorization {
  canRegisterForLearner(input: Readonly<{
    actor: ActorContext;
    targetLearnerId: string;
    courseId: string;
  }>): Promise<boolean>;
}

export interface RegistrationSession {
  loadFacts(input: Readonly<{
    tenantId: string;
    learnerId: string;
    courseId: string;
  }>): Promise<RegistrationFacts | null>;

  insertActive(input: Readonly<{
    tenantId: string;
    actorId: string;
    learnerId: string;
    courseId: string;
    enrollmentId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationTransaction {
  withCourseScope<T>(
    input: Readonly<{ tenantId: string; courseId: string }>,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdSource {
  generate(): string;
}
```

Ports express capabilities the use case needs without bringing transaction handles or DB drivers inside. `withCourseScope()` must have an explicit consistency contract: reading facts and writing the enrollment are protected within the same transaction/appropriate lock, and the method resolves only after a successful commit.

### 8.3. Use Case Resolves Actor and Target

```ts
// application/usecases/RegisterForCourse.ts
import type { ActorContext } from "../contracts/ActorContext";
import type {
  RegisterForCourseCommand,
  RegisterForCourseInput,
  RegisterForCourseResult
} from "../commands/RegisterForCourse";
import type {
  Clock,
  EnrollmentAuthorization,
  EnrollmentIdSource,
  RegistrationTransaction
} from "../ports/RegistrationPorts";
import { RegistrationPolicy } from "../../domain/RegistrationPolicy";

export class RegisterForCourse implements RegisterForCourseInput {
  constructor(
    private readonly authorization: EnrollmentAuthorization,
    private readonly transactions: RegistrationTransaction,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    command: RegisterForCourseCommand
  ): Promise<RegisterForCourseResult> {
    const actor: ActorContext = command.actor;

    if (!actor.actorId.trim() ||
        !actor.tenantId.trim() ||
        !command.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    const targetLearnerId =
      command.targetLearnerId ??
      (actor.actorKind === "LEARNER" ? actor.actorId : "");

    if (!targetLearnerId.trim()) {
      return { kind: "forbidden" };
    }

    if (actor.actorKind === "LEARNER") {
      if (targetLearnerId !== actor.actorId) {
        return { kind: "forbidden" };
      }
    } else {
      if (!command.targetLearnerId) {
        return { kind: "forbidden" };
      }
      const allowed = await this.authorization.canRegisterForLearner({
        actor,
        targetLearnerId,
        courseId: command.courseId
      });
      if (!allowed) return { kind: "forbidden" };
    }

    return this.transactions.withCourseScope(
      { tenantId: actor.tenantId, courseId: command.courseId },
      async (session): Promise<RegisterForCourseResult> => {
        const facts = await session.loadFacts({
          tenantId: actor.tenantId,
          learnerId: targetLearnerId,
          courseId: command.courseId
        });

        if (facts === null) {
          return { kind: "course_not_found" };
        }

        const nowEpochMs = this.clock.nowEpochMs();
        const decision = this.policy.evaluate(facts, nowEpochMs);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "course_unavailable":
          case "course_full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.generate();
            await session.insertActive({
              tenantId: actor.tenantId,
              actorId: actor.actorId,
              learnerId: targetLearnerId,
              courseId: command.courseId,
              enrollmentId,
              registeredAtEpochMs: nowEpochMs
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

This use case keeps four distinct meanings separated:

- `actor.actorId`: who executes the action, used for authorization and audit.
- `targetLearnerId`: the learner receiving the enrollment.
- `actor.tenantId`: read/write scope.
- `courseId`: the resource acted upon.

**Production note:** if delegation permissions reside in the same database and can be revoked concurrently, consider checking permissions inside the same transaction/snapshot as the enrollment. Calling the authorization port before the transaction keeps code readable, but introduces a gap between permission check and commit. The permission consistency contract must match real-world risk.

## 9. Execution Context: Add Only Truly Necessary Information

Not every piece of metadata belongs in `ActorContext`. Group items by their semantics:

| Information | Category | Should It Pass into Use Case? |
| --- | --- | --- |
| Actor ID | Identity | Yes, if decisions/audits need to know who requested |
| Tenant ID | Business/permission scope | Yes, when data or policies are tenant-scoped |
| Actor kind | Identity/principal type | Yes, if rules distinguish learner, staff, service |
| Target learner ID | Affected subject | Yes, when operations can be delegated |
| Idempotency key | Command/retry semantics | Yes, when repeating a command must return the same result or prevent duplicate side effects |
| Correlation ID | Technical tracing | Usually belongs to telemetry/logging context; pass explicitly only if use case/outbox needs correlation |
| IP address/User-Agent | Request metadata | Usually in audit/security adapters, not domain commands |
| Locale | Presentation/language | Needed only if use case generates localized content |
| Time zone | Time semantics for local calendars | Pass only when rules truly depend on the user's time zone |
| Raw JWT/session | Credential | Never pass into application/domain |
| HTTP method/path | Transport | Needed only by the controller |

### 9.1. Idempotency Key Can Be Part of the Command Contract

If retries after timeouts could duplicate an action, the command can include a key:

```ts
export type RegisterForCourseCommand = Readonly<{
  actor: ActorContext;
  courseId: string;
  targetLearnerId?: string;
  idempotencyKey?: string;
}>;
```

When present, application needs an output port to store/lookup idempotency outcomes under an appropriate scope, e.g., actor + tenant + operation + key. The key does not replace authorization, uniqueness, or transactions. Reusing the same key with a different payload must be handled per an explicit contract, typically by rejecting with a conflict.

Do not pass an idempotency key simply because every request carries `X-Request-Id`. **Request IDs and idempotency keys serve different purposes**: a request ID traces a single invocation; an idempotency key identifies an intent that may be retried.

### 9.2. Correlation ID Usually Does Not Belong in Domain Commands

Correlation IDs are useful for tying together logs across HTTP, use cases, database adapters, and message consumers. They can be attached to telemetry context at the inbound boundary or passed via an application-owned logging/tracing abstraction when genuinely needed.

Do not let domain policies decide registration outcomes based on correlation ID. It is not a business fact. If an outbox event needs a correlation ID for tracing, application can place it in event metadata separate from the domain payload.

### 9.3. Locale and Time Zone Require a Business Reason

If the use case returns only a result code and the HTTP presenter translates messages, locale belongs in the presenter. If a rule such as “last day to register” depends on a learner's chosen time zone specified by the product, time zone can be business context. Pass a validated time zone—never pass the whole `Request` so the use case can read the `Accept-Language` header itself.

## 10. How Does the Controller Construct `ActorContext`?

The controller is an inbound adapter. Its job is to map authenticated data and transport inputs into the application contract.

### 10.1. Principal and Request Are Two Separate Sources

```ts
// adapters/http/RegisterCourseController.ts
type HttpRequest = Readonly<{
  params: { courseId?: unknown };
  body?: unknown;
  principal?: AuthenticatedPrincipal;
}>;

type HttpResponse = {
  status(code: number): { json(body: unknown): void };
};

function parseCourseId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return /^[a-z0-9][a-z0-9-]{1,63}$/.test(normalized)
    ? normalized
    : null;
}
```

In this example, the controller does not verify token signatures itself; middleware did that and attached the principal. If the principal is missing, the request is unauthenticated.

### 10.2. Mapping Request to Command

```ts
export function makeRegisterCourseController(
  useCase: RegisterForCourseInput
) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    const principal = req.principal;

    if (!principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const courseId = parseCourseId(req.params.courseId);
    if (!courseId) {
      res.status(400).json({ error: "INVALID_COURSE_ID" });
      return;
    }

    const command: RegisterForCourseCommand = {
      actor: {
        actorId: principal.subjectId,
        tenantId: principal.tenantId,
        actorKind: principal.actorKind
      },
      courseId
    };

    try {
      const result = await useCase.execute(command);

      switch (result.kind) {
        case "created":
          res.status(201).json({
            outcome: "created",
            enrollment_id: result.enrollmentId
          });
          return;
        case "already_registered":
          res.status(200).json({
            outcome: "already_registered",
            enrollment_id: result.enrollmentId
          });
          return;
        case "forbidden":
          res.status(403).json({ error: "FORBIDDEN" });
          return;
        case "course_not_found":
          res.status(404).json({ error: "COURSE_NOT_FOUND" });
          return;
        case "course_unavailable":
        case "course_full":
          res.status(409).json({ error: result.kind });
          return;
      }
    } catch {
      // Production error handler classifies errors and logs safely.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

The mapping of outcomes to HTTP statuses is an adapter decision. A product might choose 404 instead of 403 to avoid revealing resource existence; stay consistent with the threat model and API contract.

**Never read the actor from the body.** If the body contains `actorId`, `tenantId`, `actorKind`, or `role`, the controller must ignore or reject them according to the schema. Do not spread `req.body` into the command.

### 10.3. Why Not Pass the Entire Principal?

A principal may hold dozens of claims: roles, scopes, token ID, issuer, audience, auth method, session metadata, and provider details. If the use case only needs actor ID, tenant, and actor kind, map only those three values.

If a use case needs a specific permission, add **a clearly defined permission contract** or an authorization output port. Do not turn `ActorContext` into a grab bag for every claim that might appear in the future.

## 11. The Same Contract Across Multiple Inbound Adapters

A use case is not called solely from HTTP. CLIs, message consumers, and scheduled jobs can also construct the same application command, though each source must establish actor context in a trustworthy manner.

### 11.1. CLI

```ts
// adapters/cli/register-course.ts
export async function runRegisterCommand(
  args: Readonly<{ courseId: string; operatorId: string; tenantId: string }>,
  useCase: RegisterForCourseInput
): Promise<void> {
  const command: RegisterForCourseCommand = {
    actor: {
      actorId: args.operatorId,
      tenantId: args.tenantId,
      actorKind: "STAFF"
    },
    courseId: args.courseId,
    targetLearnerId: "learner-42"
  };

  const result = await useCase.execute(command);
  // CLI renders result as terminal output.
}
```

This is a simplified example: a production CLI must authenticate the operator/service identity and verify tenant membership. Do not treat an `operatorId` value supplied in an arbitrary args file as a trusted identity.

### 11.2. Message Consumer

```json
{
  "eventId": "evt-501",
  "eventType": "EnrollmentRequested",
  "tenantId": "school-a",
  "requestedBy": {
    "actorId": "staff-17",
    "actorKind": "STAFF"
  },
  "targetLearnerId": "learner-42",
  "courseId": "clean-101"
}
```

A consumer can map an event from a verified source into a command. However, `requestedBy` inside the payload is **attribution from the message producer**, not automatically the current principal of the consumer. The consumer needs to verify message provenance, schema, and authorization to process the event; the running service itself can be recorded separately as the executing actor if that matches the system's audit semantics.

An audit model might keep:

- `initiatedByActorId`: original initiator.
- `executedByServiceId`: executing consumer service.
- `targetLearnerId`: affected person.
- `tenantId`: data scope.

Do not cram all roles into one `actorId` if the product needs to trace the delegation chain.

### 11.3. Scheduled Job

A system job has no logged-in human user. The actor can be `course-registration-scheduler` with `actorKind = SERVICE`. If the job continues an earlier request, the initiator's attribution is kept in separate metadata and must originate from a trusted event source.

### 11.4. Same Use Case Does Not Mean Same Permissions

An HTTP controller, CLI, and message consumer can call the same input port, yet they must not automatically share identical permissions. Each inbound adapter must build an appropriate context; the use case still enforces shared authorization, while specialized capabilities may apply separate policies.

## 12. Audit Logging: Preserving Executor, Subject, and Tenant

A delegated action that stores only `learnerId` loses who performed it. A multi-tenant action storing only `courseId` makes tracing and reconciliation difficult.

A minimal audit record can include:

```ts
export type EnrollmentAuditData = Readonly<{
  tenantId: string;
  actorId: string;
  actorKind: "LEARNER" | "STAFF" | "SERVICE";
  targetLearnerId: string;
  courseId: string;
  action: "ENROLLMENT_CREATED";
  occurredAtEpochMs: number;
}>;
```

Not every audit has to be a separate table; it may be written in the same transaction, emitted as a domain event, or sent to an audit service depending on requirements. What matters is **never losing the original actor as data crosses layers**.

### 12.1. Do Not Confuse Business Audits with Technical Logs

| Business Audit | Technical Log / Trace |
| --- | --- |
| Who performed the action? | Which services did the request traverse? |
| Which action was accepted? | How long did the handler take? |
| Which subject was affected? | Which SQL query was slow? |
| Within which tenant? | Which correlation ID links spans? |
| At what business timestamp? | Which processing timestamps and retries occurred? |

You can link both systems with a correlation ID, but do not use logs as a substitute for durably guaranteed audits. Conversely, do not dump entire HTTP headers into an audit record merely because they are available.

## 13. Authorization and Tenant Isolation in Output Adapters

The use case passes tenant/actor to the output port, yet the adapter must properly implement the contract. One `WHERE` clause missing a tenant filter can leak data even if the controller extracted the principal accurately.

### 13.1. Scoped Queries

```sql
SELECT course_id, published, registration_open, starts_at, capacity
FROM courses
WHERE tenant_id = $1
  AND course_id = $2
FOR UPDATE;
```

The adapter returns only snapshots belonging to the requested tenant. When writing:

```sql
INSERT INTO enrollments
  (tenant_id, id, learner_id, course_id, created_by_actor_id, status)
VALUES
  ($1, $2, $3, $4, $5, 'ACTIVE');
```

Database constraints should ensure critical relationships cannot accidentally link across tenants. Composite foreign keys, unique constraints, or row-level security can be used when appropriate for the DB architecture.

### 13.2. Do Not Rely Only on the Controller

The controller ensures the actor comes from a trusted principal; the use case ensures business permissions; the output adapter ensures every query/update respects scope and consistency contracts. This is **defense in depth**, not meaningless repetition of the exact same check.

### 13.3. Permissions Can Change

If a staff member's permissions are revoked mid-operation, handling must be explicit:

- For low-risk actions, checking authorization before the transaction may satisfy requirements.
- For sensitive actions, permission versioning/locking or checking inside the same transaction/snapshot may be necessary.
- If an external permission service has latency, define grant lifetimes and behavior when the service is unavailable.

Never rely indefinitely on stale cached permission results to grant access. And never turn a permission service error into “course not found” when the two situations require distinct handling.

## 14. Context and Change Over Time

Identity is usually stable within a single request; certain context values can change between receipt and commit.

Examples:

- Tenant membership may be revoked.
- Staff permissions may be modified.
- The course registration window may close.
- Membership tier may change.
- User profile time zone or locale may change.

Therefore, distinguish **actor snapshots** from **resource facts**:

- Actor context from the principal indicates who authenticated at request time.
- Resource facts are loaded within the required consistency boundary.
- Permissions may require revalidation depending on risk.
- Clock is accessed through a port and the evaluation moment is clearly defined.

Do not stuff every value into a token and treat it as immutable truth for an entire session. A verified token can still hold stale claims.

### 14.1. Time Zone Is Business Context Only When Rules Depend on It

If the condition is simply `now < startsAt` and both are UTC instants, no user time zone is needed in the command. If policy states “registration open until 23:59 the day before in the campus time zone,” the campus time zone is **business context** that must be loaded from a trusted source or passed via a verified contract.

Never read a time zone from an arbitrary header if it alters user entitlements without an explicit policy.

## 15. Anti-Patterns When Passing `ActorContext`

| Anti-Pattern | Risk | Better Design |
| --- | --- | --- |
| Taking `actorId` from request body | Identity spoofing | Read from trusted principal |
| Passing raw `Request` into use case | Application depends on framework | Map to command/query DTO |
| Passing full JWT into domain | Leaks credentials and couples auth | Pass only required actor ID/tenant/kind |
| Using one `userId` for both actor and target | Loses executor identity | Separate `actorId` and `targetLearnerId` |
| Trusting `role=ADMIN` as permission on all resources | Bypasses scope/tenant/ownership | Authorize per action and resource |
| Reading `tenantId` from query string and trusting it | Cross-tenant access | Verify membership and scope from principal |
| Controller decides delegation permissions itself | Other channels can bypass | Application use case verifies authorization |
| Putting all `roles`, `scopes`, `claims` on every command | Bloated context, hard to version | Select only facts needed by the use case |
| Using correlation ID as idempotency key | Mixes tracing with retry semantics | Use a dedicated key per command intent |
| Assigning service account as initiating user | Incorrect audit trail | Keep executing actor and initiator separate |
| Treating stale token claims as permanent permissions | Revoked permissions stay usable | Revalidate/version/expire based on risk |
| Omitting tenant filter in repository because “controller checked” | Queries/updates can touch other tenants | Enforce tenant scope in ports and adapters |
| Using global mutable request context in domain | Hard to test, leaks across concurrent requests | Pass context explicitly or via safe abstraction |
| Turning permission service timeout into forbidden | Hides infra outage and misleads callers | Distinguish denied decision from unavailable authorization |

## 16. Testing: Proving Actor/Context Is Passed Accurately and Cannot Be Spoofed

Tests are needed at multiple layers because each layer protects a different guarantee.

### 16.1. Controller Unit Test: Actor Must Come from Principal

Use a fake input port to record commands invoked by the controller:

```ts
const received: RegisterForCourseCommand[] = [];

const fakeUseCase: RegisterForCourseInput = {
  execute: async (command) => {
    received.push(command);
    return { kind: "created", enrollmentId: "enr-100" };
  }
};

// Simulated request:
// principal.subjectId = "learner-42"
// principal.tenantId = "school-a"
// params.courseId = "clean-101"
// body = { actorId: "attacker", tenantId: "school-b" }

// After invoking controller, assert:
console.assert(received.length === 1);
console.assert(received[0].actor.actorId === "learner-42");
console.assert(received[0].actor.tenantId === "school-a");
console.assert(received[0].courseId === "clean-101");
```

This test proves the controller maps from the principal rather than the body. It does not prove authentication middleware actually verifies real tokens; that requires separate integration tests with middleware and appropriate test keys/issuer/expiry.

### 16.2. Use Case Unit Test: Self and Delegated Actions

Key scenarios:

| Actor | Target | Delegation Permission | Expectation |
| --- | --- | --- | --- |
| LEARNER `learner-42` | Omitted | Not needed | Enrolls `learner-42` |
| LEARNER `learner-42` | `learner-99` | Not applicable | `forbidden`, no write |
| STAFF `staff-17` | `learner-42` | Granted | Proceeds to policy and transaction |
| STAFF `staff-17` | `learner-42` | Denied | `forbidden`, no write |
| SERVICE `sync-worker` | `learner-42` | Has grant | Allowed per service policy |
| Actor tenant A | Target/resource tenant B | No cross-tenant grant | Does not leak resource, no write |

Tests must assert not only the result, but also **which ports were called**. For example, if authorization is denied, the transaction insert must not be called.

### 16.3. Use Case Unit Test: Tenant and Audit Attribution

A fake transaction can record inputs:

```ts
const writes: Array<{
  tenantId: string;
  actorId: string;
  learnerId: string;
}> = [];

const fakeSession: RegistrationSession = {
  loadFacts: async ({ tenantId, learnerId, courseId }) => {
    // Fake can assert input scope per test case.
    return {
      existingActiveEnrollmentId: null,
      published: true,
      registrationOpen: true,
      startsAtEpochMs: 200,
      capacity: 10,
      activeCount: 9
    };
  },
  insertActive: async (record) => {
    writes.push({
      tenantId: record.tenantId,
      actorId: record.actorId,
      learnerId: record.learnerId
    });
  }
};

// When STAFF staff-17 enrolls on behalf of learner-42 in school-a,
// assert record preserves actorId=staff-17, learnerId=learner-42,
// tenantId=school-a.
```

Never assert `actorId === learnerId` in every test case. Doing so would accidentally validate a bug that loses attribution.

### 16.4. Output Adapter Integration Tests

- Course queries always filter by `tenant_id`.
- Enrollment inserts cannot link a learner and a course belonging to two different tenants.
- Permission revocation honors the chosen consistency contract.
- Failed transaction commits do not leave a successful enrollment.
- Two concurrent requests never exceed `capacity`.
- Audit records preserve the exact actor, target, and tenant.
- Resources in other tenants are not leaked via error messages or divergent responses outside the contract.

### 16.5. Architecture Tests

Example import rules:

```text
domain/**       must not import application/**, adapters/**,
                HTTP frameworks, JWT libraries, or ORMs
application/**  may import domain/** and its own contracts/ports;
                must not import adapters/**, HTTP/SQL/auth SDKs
adapters/**     import application contracts/ports to call/implement them
bootstrap/**    is allowed to know implementations for wiring
```

`import type` is still a source code dependency. Check path aliases, barrel exports, and generated types so frameworks do not sneak in through an intermediate package.

## 17. When Should `ActorContext` Be Used and When Not?

Not every domain function needs an actor.

| Component | Needs `ActorContext`? | Reason |
| --- | --- | --- |
| HTTP controller | Has principal to map | Authentication and transport source |
| Application command needing authz/audit | Usually yes | Needs to know who requested and in which tenant |
| Personal data query | Has actor/scope | Needs resource ownership checks |
| Pure pricing function | Usually no | Needs only price, currency, and discount facts |
| `Money` Value Object / Entity | No | Meaningless who invoked addition |
| `Enrollment.cancel()` entity method | Possibly no | If only checking state transitions; authz can stay in use case |
| Audit/outbox workflow | Usually needs attribution | Must record initiator and target |
| CLI/queue/job adapter | Has appropriate context | Can be staff/service principal, never spoofed user |
| Public catalog query | Depends on policy | If data is public and unpersonalized, actor may be unnecessary |

Passing actor into every function creates coupling and makes the domain harder to reuse. Pass actor only where **permissions, tenant scope, attribution, or business decisions truly require it**.

## 18. Practice Exercises

### Exercise 1 — Distinguish Actor and Target

A support staff member cancels an enrollment on behalf of a learner. Identify:

- Actor ID.
- Target learner ID.
- Enrollment ID.
- Tenant ID.
- Minimum audit information.

Explain why storing only learner ID is insufficient to know who performed the operation.

### Exercise 2 — Fix a Spoofable Contract

Current command:

```ts
type CancelEnrollmentCommand = {
  userId: string;
  enrollmentId: string;
  isAdmin: boolean;
};
```

A client can send `isAdmin: true`. Redesign it with `ActorContext`, target/resource ID, and an authorization output port if needed. Specify which fields come from the authenticated principal.

### Exercise 3 — Tenant Isolation

An application serves two schools. A user in tenant A guesses an enrollment ID from tenant B. Design the input contract and repository port so tenant A cannot read or cancel that enrollment. List defense layers in the use case, SQL, and database constraints.

### Exercise 4 — Delegation and Audit

A service account runs a workflow triggered by a request from staff member `staff-17`. Design a context preserving both the executing service and the initiator. Distinguish `actorId`, `initiatedByActorId`, and `targetLearnerId`.

### Exercise 5 — Classify Metadata

A request includes `X-Request-Id`, `Idempotency-Key`, `Accept-Language`, `X-Time-Zone`, and a bearer token. Classify each value as transport, execution metadata, business context, or credential. Indicate which values may enter the command and under what conditions.

### Exercise 6 — Permissions Changing Mid-Processing

A staff member is authorized to enroll on behalf of learners when the controller authenticates the request, but their permission is revoked before the transaction commits. Propose a suitable consistency contract for a high-risk use case. Why is checking roles once in middleware insufficient?

### Exercise 7 — Write an Anti-Spoofing Test

Create a fake input port, send a request body containing spoofed `actorId` and `tenantId`, while the valid principal belongs to tenant A. Assert the received command only contains actor/tenant from the principal and the parsed course ID. Assert no sensitive body fields cross the boundary.

### Exercise 8 — Multiple Inbound Adapters

The same use case is called from HTTP, CLI, and a queue consumer. Write an `ActorContext` example for each source; explain how to verify service identity and preserve original event attribution. Why is a queue payload not automatically a trusted principal?

### Self-Check Questions

1. **Is the actor always the target?** No; delegated actions have a distinct actor and target.
2. **Does successful authentication mean successful authorization?** No; permissions also depend on action, resource, and scope.
3. **Should a use case receive a raw JWT?** No; it receives verified identity/context via a neutral contract.
4. **Can Tenant ID be taken arbitrarily from the body?** No; membership and scope must be verified from a trusted source.
5. **Can a controller check authentication?** Yes, yet resource-level authorization still needs protection in the appropriate application/policy layer.
6. **Can a service account be an actor?** Yes; do not spoof it as a human user.
7. **Is a Correlation ID an idempotency key?** No; those two metadata pieces serve different goals.
8. **Does every domain method need an actor?** No; pass it only where permissions, tenant, or attribution are needed.
9. **Is a role claim sufficient to access every resource?** No; scope and resource-level authorization are needed.
10. **Should audits record only the target learner ID?** Not if you need to know who initiated and who executed the action.

## 19. Application Contract Review Checklist

- **Clear actor?** Has a stable ID and appropriate principal kind.
- **Separated target?** Delegated actions do not overwrite actor with target.
- **Trusted identity source?** Principal is built after authentication; body/query never self-declare actor.
- **Tenant scoped?** Reads, writes, and authorization all carry the required tenant.
- **Authorization at the right layer?** Controller handles authentication/transport; use case verifies permissions by action and resource.
- **No credential/framework leakage?** Never pass raw JWT, Request, Session, ORM model, or security context.
- **Minimal context?** Do not turn commands into bags of arbitrary claims and headers.
- **Business context separated from technical metadata?** Time zone/locale/idempotency appear only when required by the contract; correlation ID normally stays in telemetry.
- **Audit preserves attribution?** Actor, target, tenant, and timestamp are recorded accurately.
- **Permission freshness defined?** Consistency strategy exists when permissions may change between check and commit.
- **Other adapters build context accurately?** HTTP, CLI, consumers, and schedulers never fabricate an invalid principal.
- **Adequate testing?** Spoofed body, self/delegated, cross-tenant, permission denied, audit, and import boundaries.
- **Dependency Rule upheld?** Application contracts stay neutral, adapters depend inward, composition root wires implementations.

**Conclusion:** Bringing actor identity and context into application contracts lets the use case know **who is requesting**, **whom the action affects**, and **within which scope**. The controller obtains the principal from a verified source and maps it into a minimal `ActorContext`; application checks authorization, tenant scope, and business rules; output adapters protect data and transactions. Keeping actor, target, and metadata distinct protects systems against identity spoofing, cross-tenant access, flawed audits, and HTTP/framework coupling, while upholding Clean Architecture's **Dependency Rule**.
