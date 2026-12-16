# Placing Resource Authorization Checks Where Sufficient Business Context Exists

## 1. Access Permissions Depend on Actor, Action, and Resource

A learning platform has learners, instructors, and support staff. The same `Enrollment` may be viewed by a learner if it is their own registration, viewed by an instructor if they teach the course, and acted upon by support staff only with the proper support permission. Simply checking whether the caller has the `LEARNER` or `STAFF` role is insufficient.

A trustworthy authorization decision requires context:

- **Actor:** who is acting, which tenant do they belong to, and what roles/permissions do they hold?
- **Action:** do they want to read, modify, cancel, approve, or export data?
- **Resource:** which resource is it, which tenant/owner/unit does it belong to, and what state is it in?
- **Relationship:** is the actor the owner, assignee, authorized delegate, or an outsider?
- **Purpose/context:** on whose behalf is the action taken, via which channel, at what time, and under which ticket or reason if required by policy?

In **Clean Architecture**, inbound adapters authenticate credentials and create the actor context. The Application Use Case gathers the actor, action, and resource facts, then invokes the appropriate authorization policy. The Domain protects business invariants. Persistence adapters scope queries and updates by tenant/version as an additional defense layer. The decision point must reside where **the business meaning of the action and the relationship to the resource** are understood—not merely where the HTTP request or database row is visible.

Running example: a learner views their own Enrollment; an instructor views Enrollments for courses they teach; support staff cancels an Enrollment on a learner's behalf when holding a specialized permission.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish authentication, coarse-grained authorization, resource-level authorization, and business invariants.
2. Identify the context needed to make permission decisions in a Use Case.
3. Design policies based on roles, attributes, and relationships without introducing frameworks into the Domain.
4. Restrict data by tenant and permissions right inside repositories/queries.
5. Handle on-behalf-of delegation, revoked permissions, and sensitive data access.
6. Protect write operations against TOCTOU and concurrent updates.
7. Test permission matrices, tenant isolation, deny-by-default, and auditing.

## 2. Do Not Equate Roles with Permissions on a Resource

The following concepts answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is calling? | Subject in a verified token |
| Role | Which group does the actor belong to? | `LEARNER`, `INSTRUCTOR`, `SUPPORT` |
| Permission | What kind of action may the actor perform? | `enrollment:cancel:any` |
| Relationship | What relationship does the actor have to the resource? | Learner owns Enrollment; instructor teaches Course |
| Attribute | Which attributes affect the decision? | `tenantId`, status, data classification level |
| Business invariant | Does the state permit the transition? | Enrollment is not completed and still within cancellation window |

Roles are often useful for feature-level permissions, but are insufficient for deciding rights on individual objects. Two users both have the `LEARNER` role, yet only one owns a specific Enrollment. An instructor may view registrations for courses they teach, not every course across the tenant.

### 2.1. RBAC, ABAC, and ReBAC

- **RBAC (Role-Based Access Control):** decisions based on roles/permissions. For example, `SUPPORT` has permission to open the support console.
- **ABAC (Attribute-Based Access Control):** decisions based on attributes of the actor, resource, action, and environment. For example, viewing only data belonging to the active tenant and not security-restricted.
- **ReBAC (Relationship-Based Access Control):** decisions based on relationships between actor and resource. For example, an instructor can view an Enrollment if they teach the Course containing that Enrollment.

Real-world systems often combine all three. Roles may permit calling a feature; relationships and attributes decide access to the specific object; the Domain then validates valid state transitions.

## 3. Placing Decisions at the Right Boundary

Convention: `A → B` in the diagram means **source code A depends on B**.

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile / Partner"]
  AUTH["Inbound Adapter: verify credential"]
  ACTOR["Authenticated Actor"]
  UC["Application Use Case"]
  POLICY["Resource Authorization Policy"]
  FACTS["Resource facts / relationships"]
  DOMAIN["Domain invariant"]
  PORT["Repository / Authorization Port"]
  ADAPTER["Infrastructure Adapter"]
  DB["Database / Identity provider"]
  CLIENT --> AUTH
  AUTH --> ACTOR
  ACTOR --> UC
  UC --> POLICY
  UC --> DOMAIN
  UC --> PORT
  ADAPTER --> PORT
  ADAPTER --> DB
  FACTS --> POLICY
~~~

| Place | Appropriate Authorization Responsibility | What Not to Do |
| --- | --- | --- |
| Inbound adapter | Verify credentials; block requests missing coarse scopes/permissions if the contract allows | Decide permissions on every Enrollment itself |
| Application Use Case | Gather actor/action/resource facts; invoke policy; orchestrate flow and audit | Read HTTP headers or execute SQL directly |
| Authorization policy | Evaluate roles, attributes, and relationships per business contract | Depend on Express, ORM, or token SDKs |
| Domain Entity/Policy | Protect invariants and valid state transitions | Inspect JWTs, session cookies, or HTTP roles |
| Repository/DB adapter | Query by tenant/scope; conditional writes; limit returned data | Be the sole place deciding what permissions mean |
| Composition Root | Wire policy/authorization ports and implementations | Scatter environment-based branches inside Use Cases |

**No single layer is sufficient to protect everything.** Controllers lack sufficient facts about resource relationships and states; databases should not interpret the full business meaning on their own. The Use Case is the orchestration point, while specialized policies may live in Application or Domain depending on whether those rights are core concepts of the domain.

## 4. Building the Authorization Context

The context should contain exactly the data needed to make the decision, originate from a trusted source, and carry no framework objects.

~~~ts
// src/application/security/authorization-context.ts
export type ActorContext = Readonly<{
  subjectId: string;
  tenantId: string;
  roles: readonly ("LEARNER" | "INSTRUCTOR" | "SUPPORT")[];
  permissions: readonly string[];
}>;

export type EnrollmentResourceFacts = Readonly<{
  enrollmentId: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  instructorIds: readonly string[];
  classification: "NORMAL" | "RESTRICTED";
  version: number;
}>;

export type ResourceAction =
  | "enrollment:read"
  | "enrollment:cancel"
  | "enrollment:export";

export type AuthorizationContext = Readonly<{
  actor: ActorContext;
  action: ResourceAction;
  resource: EnrollmentResourceFacts;
  occurredAt: Date;
  purpose?: "SELF_SERVICE" | "TEACHING" | "SUPPORT_CASE";
}>;
~~~

`ActorContext` must be constructed from a verified authentication boundary. Do not take `tenantId`, `roles`, or `permissions` from the request body. Resource facts must be fetched from a trusted source under the appropriate scope; never use a client-supplied copy to decide access.

Do not stuff full JWT claims, HTTP requests, database rows, or personal data into the context. Pass only the facts the policy needs, preferring immutable values so decisions remain easy to test and audit.

## 5. Policy Deciding Access on the Right Resource

Example policy for Enrollment:

~~~ts
// src/application/security/enrollment-access-policy.ts
import type {
  AuthorizationContext,
} from "./authorization-context";

export type AccessDecision =
  | { allowed: true; reason: "OWNER" | "ASSIGNED_INSTRUCTOR" | "SUPPORT_PERMISSION" }
  | { allowed: false; reason: "TENANT_MISMATCH" | "NO_RELATIONSHIP" | "INSUFFICIENT_PERMISSION" | "RESTRICTED_RESOURCE" };

export class EnrollmentAccessPolicy {
  decide(context: AuthorizationContext): AccessDecision {
    const { actor, action, resource } = context;

    if (actor.tenantId !== resource.tenantId) {
      return { allowed: false, reason: "TENANT_MISMATCH" };
    }

    const restrictedPermission = action === "enrollment:export"
      ? "enrollment:restricted:export"
      : "enrollment:restricted:read";
    if (
      resource.classification === "RESTRICTED" &&
      (action === "enrollment:read" || action === "enrollment:export") &&
      !actor.permissions.includes(restrictedPermission)
    ) {
      return { allowed: false, reason: "RESTRICTED_RESOURCE" };
    }

    if (
      actor.roles.includes("LEARNER") &&
      actor.subjectId === resource.learnerId &&
      (action === "enrollment:read" || action === "enrollment:cancel")
    ) {
      return { allowed: true, reason: "OWNER" };
    }

    if (
      actor.roles.includes("INSTRUCTOR") &&
      resource.instructorIds.includes(actor.subjectId) &&
      action === "enrollment:read"
    ) {
      return { allowed: true, reason: "ASSIGNED_INSTRUCTOR" };
    }

    if (actor.roles.includes("SUPPORT")) {
      if (actor.permissions.includes(action + ":any")) {
        return { allowed: true, reason: "SUPPORT_PERMISSION" };
      }
      return { allowed: false, reason: "INSUFFICIENT_PERMISSION" };
    }

    return { allowed: false, reason: "NO_RELATIONSHIP" };
  }
}
~~~

This is an illustrative policy. In a real system, explicitly define role/permission semantics, whether an actor may hold multiple roles, which permissions allow reading restricted resources, and whether support permissions are bounded by tickets or time limits. Never automatically grant elevated rights just because an actor holds multiple roles.

### 5.1. Authorization Differs from Business Invariants

The policy above answers **who may perform an action on the resource**. It does not decide whether an Enrollment can transition states.

For example:

- The learner is the Enrollment's owner, so they are allowed to request cancellation.
- Yet if the Enrollment is already completed or past deadline, the Domain may still reject the state transition.
- An instructor having permission to read an Enrollment does not mean they have permission to edit grades or cancel the registration.

Keeping these two decisions separate prevents access control policies from turning into a dumping ground for all business rules.

## 6. The Use Case Is Where Sufficient Context Is Assembled

The Use Case knows the action being performed, has the authenticated actor, and can fetch resource facts through ports. Therefore, it is the right place to coordinate the policy.

~~~ts
// src/application/view-enrollment.ts
import type {
  ActorContext, EnrollmentResourceFacts,
} from "./security/authorization-context";
import { EnrollmentAccessPolicy } from
  "./security/enrollment-access-policy";

export interface EnrollmentAccessReader {
  findFactsInTenant(
    enrollmentId: string,
    tenantId: string,
  ): Promise<EnrollmentResourceFacts | null>;
}

export interface EnrollmentViewReader {
  getView(input: {
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }): Promise<{
    enrollmentId: string;
    courseName: string;
    status: string;
  } | null>;
}

export class ResourceNotVisible extends Error {}

export class ViewEnrollment {
  constructor(
    private readonly accessReader: EnrollmentAccessReader,
    private readonly viewReader: EnrollmentViewReader,
    private readonly policy: EnrollmentAccessPolicy,
    private readonly clock: { now(): Date },
  ) {}

  async execute(input: {
    actor: ActorContext;
    enrollmentId: string;
  }) {
    const facts = await this.accessReader.findFactsInTenant(
      input.enrollmentId,
      input.actor.tenantId,
    );
    if (!facts) throw new ResourceNotVisible();

    const decision = this.policy.decide({
      actor: input.actor,
      action: "enrollment:read",
      resource: facts,
      occurredAt: this.clock.now(),
      purpose: input.actor.roles.includes("INSTRUCTOR")
        ? "TEACHING"
        : "SELF_SERVICE",
    });
    if (!decision.allowed) throw new ResourceNotVisible();

    const view = await this.viewReader.getView({
      enrollmentId: facts.enrollmentId,
      tenantId: facts.tenantId,
      expectedVersion: facts.version,
    });
    if (!view) throw new ResourceNotVisible();
    return view;
  }
}
~~~

The example uses `ResourceNotVisible` to hide the resource's existence from unauthorized users. If the product needs to distinguish "resource exists but forbidden" from "not found", a different error can be used and mapped to 403; this is a public contract and threat model decision.

`EnrollmentViewReader.getView` in the example must query simultaneously by `enrollmentId`, `tenantId`, and `expectedVersion`; it must not look up by ID alone. If no matching row remains, the adapter returns `null` so the Use Case does not expose a projection based on stale facts. Another option is reading facts and the projection within the same transaction/snapshot. For instructor–course relationships, the schema should enforce tenant consistency via appropriate foreign keys or the adapter must check the relationship scope when loading facts.

Example view adapter query conditions:

~~~ts
const row = await db.enrollment.findFirst({
  where: {
    id: input.enrollmentId,
    tenantId: input.tenantId,
    version: input.expectedVersion,
  },
  select: {
    id: true,
    course: { select: { name: true } },
    status: true,
  },
});
return row && {
  enrollmentId: row.id,
  courseName: row.course.name,
  status: row.status,
};
~~~

### 6.1. Why Not Check Permissions Only in the Controller?

The controller knows the token and route, but typically does not know:

- Which learner owns the Enrollment.
- Which instructors are assigned to the Course.
- Whether the resource has a restricted classification.
- Whether a support operation has a valid ticket/delegation.
- Whether the current state affects permissions or processing purpose.

If every controller loads data on its own and writes its own policy, web UIs, CLIs, GraphQL, and message consumers easily diverge in their rules. Placing the decision in a shared Use Case/policy ensures all inbound adapters pass through the exact same check.

## 7. Scoped Queries and Fetching Only Necessary Data

Application policies need trustworthy facts, while repositories should also scope data by tenant to shrink the access surface.

~~~ts
// src/adapters/db/prisma-enrollment-access-reader.ts
export class PrismaEnrollmentAccessReader
  implements EnrollmentAccessReader {
  constructor(private readonly db: PrismaClient) {}

  async findFactsInTenant(
    enrollmentId: string,
    tenantId: string,
  ): Promise<EnrollmentResourceFacts | null> {
    const row = await this.db.enrollment.findFirst({
      where: { id: enrollmentId, tenantId },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        classification: true,
        version: true,
        course: {
          select: {
            instructorAssignments: {
              select: { instructorId: true },
            },
          },
        },
      },
    });
    if (!row) return null;
    return {
      enrollmentId: row.id,
      tenantId: row.tenantId,
      learnerId: row.learnerId,
      courseId: row.courseId,
      classification: row.classification,
      version: row.version,
      instructorIds: row.course.instructorAssignments.map(
        (assignment) => assignment.instructorId,
      ),
    };
  }
}
~~~

`PrismaClient` and the schema are adapter details. The projection fetches only the facts needed for the policy, avoiding loading the full Enrollment or unrelated sensitive data.

### 7.1. Do Not Rely Only on In-Memory Policies

If a query first loads any Enrollment by ID and then filters via policy, the application might accidentally log, cache, or pass out-of-tenant data through intermediate layers before rejecting. Scoped queries reduce this risk.

However, scoped queries **do not replace policies**. For example, an instructor and a learner in the same tenant can both query the resource by tenant; only the policy determines which relationship permits which action.

### 7.2. Row-Level Security as an Additional Defense Layer

Database Row-Level Security (RLS) can enforce that every query only sees rows belonging to the tenant/session context. This is useful defense in depth, though transaction/session context must be managed carefully with connection pools and background workers. RLS should not be the sole place storing all business rules such as which instructor teaches which course or which staff member may handle a ticket.

## 8. Read Rights, Write Rights, and Sensitive Data

An actor permitted to view a resource is not automatically permitted to modify or export it. Permissions should be defined per **specific action**:

| Actor / Relationship | Read | Cancel | Export restricted |
| --- | --- | --- | --- |
| Learner owning Enrollment | Yes | Yes if Use Case/Domain permits | Not by default |
| Other learner in same tenant | No | No | No |
| Instructor assigned to Course | Yes within teaching scope | Not by default | Per separate permission |
| Support staff with permission | Within support scope | Possibly, if policy permits | Only with specialized permission |

### 8.1. Field-Level Authorization

Sometimes an actor may view an Enrollment but may not view every field, such as contact details or support notes. In that case:

- Split projections/read models by capability or actor scope.
- Use an explicit field allowlist in the presenter.
- Do not query sensitive fields if not needed.
- Test field-level disclosure as well, not just 200/403 statuses.

Never return the entire entity and rely on the frontend to hide certain fields. Clients can read raw JSON straight off the network.

## 9. On-Behalf-Of Permissions and Delegation

Support staff may be authorized to act on a learner's behalf. Keep three identities distinct:

- **Actor:** the staff member performing the action.
- **Subject:** the learner on whose behalf the action is performed.
- **Resource owner:** the owner of the resource.

Do not impersonate the actor as the learner just to make an owner policy pass. Instead, model delegation explicitly:

~~~ts
export type DelegationContext = Readonly<{
  actorId: string;
  subjectId: string;
  tenantId: string;
  permission: "enrollment:cancel:on-behalf";
  supportCaseId: string;
  expiresAt: Date;
}>;
~~~

The Use Case verifies the delegation through an Authorization Port or a policy wired in the Application. It must check tenant, permission, expiration, ticket status, and resource scope. Auditing must record both actor and subject, along with the reason if policy requires it.

A generic `SUPPORT` permission is insufficient to grant arbitrary on-behalf-of rights. Delegation should have the **minimum necessary scope and lifetime**.

## 10. When Authorization Depends on an External Service

A system may use a centralized Policy Decision Point (PDP) or authorization service. The Application calls it through an inner-defined port:

~~~ts
export type AuthorizationRequest = Readonly<{
  actorId: string;
  tenantId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  relationshipFacts: Readonly<Record<string, string>>;
}>;

export type AuthorizationResponse =
  | { decision: "ALLOW"; policyVersion: string }
  | { decision: "DENY"; reasonCode: string; policyVersion: string };

export interface AuthorizationGateway {
  decide(input: AuthorizationRequest): Promise<AuthorizationResponse>;
}
~~~

A Use Case can use the gateway when policies grow too large, require centralized governance, or are shared across multiple services. Never call a PDP SDK directly from a Domain Entity.

### 10.1. DENY Differs from Service Unavailable

- **DENY:** the policy engine evaluated the request and rejected it.
- **UNAVAILABLE/TIMEOUT:** a trustworthy decision could not be reached.

When permissions cannot be verified, **fail closed** by default: do not allow the action. However, report dependency unavailable/503 at the appropriate boundary rather than pretending the policy returned DENY; this enables proper operations and retries.

### 10.2. Permission Caching Must Have Bounds

Caching ALLOW decisions can open a window of access after permissions are revoked. If caching is used:

- Set TTL according to sensitivity level.
- Include tenant, actor, action, resource, and policy version in the cache key.
- Provide invalidation or epoch/versioning when permissions change.
- Never cache decisions for sensitive resources longer than acceptable.
- Never treat a cached error or timeout as an ALLOW.

Do not cache an "actor X can read resource Y" result by role alone; resource relationships can differ between individual objects.

## 11. Protecting Write Operations at Commit Time

An authorization decision in the Use Case can become stale before the write occurs. For example, an instructor was just removed from a Course while a grade-update request is still in flight.

Ways to mitigate TOCTOU depending on requirements:

1. Read facts, evaluate policy, and write within the same transaction/consistent snapshot when relationships live in the same database.
2. Use versioning/conditional updates so writes fail if the resource or assignment has changed.
3. With an independent authorization service, pass policy version/authorization epoch and define acceptable revocation lag.
4. For particularly sensitive operations, re-check permissions close to commit time or use appropriate locking.

Conditional update example:

~~~sql
UPDATE enrollments
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :tenant_id
  AND learner_id = :actor_id
  AND version = :expected_version
  AND status IN ('PENDING', 'CONFIRMED');
~~~

The SQL above is a **defense-in-depth** measure for the learner self-cancellation branch. It cannot represent every instructor/staff branch; each capability may need its own query/command with exact scoping. A row count of 0 must be interpreted per contract—never automatically claim the resource does not exist.

## 12. Audit and Observability for Permission Decisions

For sensitive actions, audit events should capture:

- Actor ID and subject ID if acting on someone's behalf.
- Action, resource type, and resource ID.
- Evaluated tenant/scope.
- ALLOW/DENY decision and normalized reason code.
- Policy version or decision source.
- Timestamp, correlation ID, and appropriate client/service identity.

Do not log tokens, credentials, full resource snapshots, or unnecessary personal data. Denial logs should not contain details that let another user learn that an out-of-scope resource exists.

Useful metrics include deny counts by action/reason, authorization service latency/errors, cache hit rate, and conditional write failure counts. Avoid using personal IDs as high-cardinality metric labels.

## 13. Matrix-Based Authorization Testing

Do not test only a single happy path where the owner is permitted. Test across actor, action, relationship, tenant, and resource classification dimensions.

### 13.1. Policy Unit Tests

~~~ts
import { describe, it, expect } from "vitest";

const policy = new EnrollmentAccessPolicy();
const resource: EnrollmentResourceFacts = {
  enrollmentId: "enr-1",
  tenantId: "school-1",
  learnerId: "learner-1",
  courseId: "course-1",
  instructorIds: ["teacher-1"],
  classification: "NORMAL",
  version: 3,
};

describe("EnrollmentAccessPolicy", () => {
  it("allows a learner to read their own Enrollment", () => {
    const decision = policy.decide({
      actor: {
        subjectId: "learner-1",
        tenantId: "school-1",
        roles: ["LEARNER"],
        permissions: [],
      },
      action: "enrollment:read",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision.allowed).toBe(true);
  });

  it("denies another learner in the same tenant", () => {
    const decision = policy.decide({
      actor: {
        subjectId: "learner-2",
        tenantId: "school-1",
        roles: ["LEARNER"],
        permissions: [],
      },
      action: "enrollment:read",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: false,
      reason: "NO_RELATIONSHIP",
    });
  });

  it("allows the assigned instructor to read, but not automatically to cancel", () => {
    const actor = {
      subjectId: "teacher-1",
      tenantId: "school-1",
      roles: ["INSTRUCTOR"] as const,
      permissions: [],
    };
    const context = {
      actor,
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    };
    expect(policy.decide({
      ...context,
      action: "enrollment:read",
    }).allowed).toBe(true);
    expect(policy.decide({
      ...context,
      action: "enrollment:cancel",
    }).allowed).toBe(false);
  });

  it("denies across tenants even when actor is owner by subject ID", () => {
    const decision = policy.decide({
      actor: {
        subjectId: "learner-1",
        tenantId: "school-2",
        roles: ["LEARNER"],
        permissions: [],
      },
      action: "enrollment:read",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: false,
      reason: "TENANT_MISMATCH",
    });
  });

  it("requires explicit permission to read restricted data", () => {
    const restricted = { ...resource, classification: "RESTRICTED" as const };
    const actor = {
      subjectId: "learner-1",
      tenantId: "school-1",
      roles: ["LEARNER"] as const,
      permissions: [],
    };
    const decision = policy.decide({
      actor,
      action: "enrollment:read",
      resource: restricted,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: false,
      reason: "RESTRICTED_RESOURCE",
    });
  });

  it("allows support to cancel only with the exact action permission", () => {
    const actor = {
      subjectId: "support-1",
      tenantId: "school-1",
      roles: ["SUPPORT"] as const,
      permissions: ["enrollment:cancel:any"],
    };
    const decision = policy.decide({
      actor,
      action: "enrollment:cancel",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: true,
      reason: "SUPPORT_PERMISSION",
    });
  });
});
~~~

### 13.2. Testing That the Use Case Returns No Data When Policy Denies

~~~ts
import { vi, it, expect } from "vitest";

it("does not invoke sensitive data reader after policy denial", async () => {
  const viewReader = { getView: vi.fn() };
  const accessReader = {
    findFactsInTenant: async () => resource,
  };
  const useCase = new ViewEnrollment(
    accessReader,
    viewReader,
    policy,
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    actor: {
      subjectId: "learner-2",
      tenantId: "school-1",
      roles: ["LEARNER"],
      permissions: [],
    },
    enrollmentId: "enr-1",
  })).rejects.toBeInstanceOf(ResourceNotVisible);

  expect(viewReader.getView).not.toHaveBeenCalled();
});
~~~

The example uses Vitest and the fixtures above; the test verifies the Application does not load sensitive projections after policy denial. In a real project, use fully typed interfaces for fakes.

### 13.3. Integration / Security Tests

With a real test database and real inbound adapters, verify:

- An actor in tenant A cannot read or modify tenant B's resources.
- Another learner in the same tenant who is not the owner cannot access the resource.
- Instructors can access only assigned courses.
- Restricted permissions are not bypassed via export or batch endpoints.
- Sensitive fields do not appear in responses when the actor has only basic read rights.
- Queries do not fetch out-of-tenant data; RLS functions if enabled.
- Revoked permissions and concurrent updates behave according to the consistency contract.
- Message/CLI adapters also invoke the same Application policy with no shortcuts.

Tests must verify responses, side effects, database state, and audit events. Checking only HTTP 403 does not prove data was not loaded or logged improperly before denial.

## 14. Common Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Checking only roles in the controller | Fails to protect object ownership/relationships | Policy receives actor, action, and resource facts at Use Case |
| Trusting client-supplied `tenantId`/`ownerId` | Cross-tenant access | Derive actor from identity boundary; resource facts from repository |
| Filtering only in the frontend | API still returns unauthorized data | Server-side authorization and projection allowlist |
| Relying solely on database RLS | Cannot express full relationships/business context | Use Case policy + RLS as defense in depth |
| Policies scattered across multiple controllers | Different interfaces produce inconsistent outcomes | Shared policy/application capability |
| Allowing all actions because actor is owner | Owner can bypass business permissions | Decide per specific action |
| Unbounded support permissions | Privilege escalation and hard to audit | Scoped, expiring, ticketed, and audited delegation |
| Treating PDP timeout as ALLOW | Fail open | Fail closed, distinguish DENY from UNAVAILABLE |
| Caching ALLOW without expiry/version | Stale permissions persist after revocation | TTL, policy version, and invalidation |
| Checking permission then writing unconditionally | TOCTOU / lost updates | Transactions, versioning, and conditional writes |
| Testing only the happy path | Misses tenant/object disclosure | Permission matrix and integration/security tests |

## 15. Review Checklist

- [ ] Actor is built from verified credentials; clients never self-declare roles/permissions/tenant.
- [ ] Decisions explicitly specify actor, action, resource, and necessary relationships/attributes.
- [ ] Coarse permissions at adapters do not replace object-level policies.
- [ ] Use Cases gather sufficient context and invoke shared policies.
- [ ] Domain invariants are separated from authorization decisions.
- [ ] Repository queries enforce tenant/scope and return only required facts.
- [ ] Read, write, export, and admin actions have distinct appropriate permissions.
- [ ] Deny and authorization service unavailable are distinguished; fail closed by default.
- [ ] Delegation keeps actor/subject separate with scope/expiry/audit.
- [ ] Sensitive fields are queried/serialized only when authorized.
- [ ] Data writes include transaction/version/conditional checks where needed.
- [ ] Authorization caching has TTL, scoped keys, and policy versioning/invalidation.
- [ ] Audits log structured decisions without leaking secrets or extraneous data.
- [ ] Unit tests cover owner, non-owner, role, action, tenant, and restricted data.
- [ ] Integration tests verify side effects, tenant isolation, and access across all adapters.

## 16. Hands-On Exercise

A system has three endpoints: learners view an Enrollment, instructors export a class roster, and support staff cancel on a learner's behalf. Currently, each controller only checks roles and calls the repository by ID.

**Requirements:**

1. List the actor, action, resource facts, and relationships needed for the three capabilities.
2. Design `AuthorizationContext` and a shared policy covering role, tenant, owner, instructor assignment, and restricted data.
3. Indicate which parts belong in the authentication adapter, Application policy, Domain invariants, and repository scope.
4. Design the Use Case flow for view/export/cancel; ensure policy denies before returning sensitive data.
5. Design delegation for support staff, keeping actor and subject separate.
6. Specify how to handle authorization service timeouts or freshly revoked permissions.
7. Design a conditional write when instructor assignment or Enrollment version changes concurrently.
8. Write unit tests for owner, non-owner, instructor, support, and tenant mismatch.
9. Write integration tests confirming no unauthorized data/side effects occur and auditing is complete.
10. Propose a policy cache and how to avoid serving stale ALLOW decisions.

**Self-assessment hint:** an actor holding a valid role may still lack rights on a specific resource. Policies must use trustworthy data, the right tenant, and the right action. When a policy cannot be verified, the system must never allow access by default. Database scoping and conditional writes reinforce the Application's decision without replacing business context.

## 17. Summary

**Placing authorization checks where sufficient business context exists** means the Use Case coordinates the authenticated actor, action, resource facts, tenant, and relationships before execution. Authorization policies may use RBAC, ABAC, and ReBAC; the Domain continues to protect invariants; repositories/databases limit data and protect writes against concurrency.

Controllers only verify credentials and apply appropriate coarse gates; they should not decide object-level permissions themselves. Database RLS and query scoping provide defense in depth, not a substitute for policies that understand business meaning. When delegation, sensitive data, policy services, caching, and auditing are designed clearly, different interfaces can share Use Cases while preserving the **Dependency Rule** and preventing unauthorized access.
