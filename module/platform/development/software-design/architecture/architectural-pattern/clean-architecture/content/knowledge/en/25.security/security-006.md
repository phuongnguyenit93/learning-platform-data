# Tenant Isolation and Preventing Cross-Data Access in Application Contracts and Adapters

## 1. Tenant Isolation Is a Cross-Cutting Security Invariant

A multi-tenant SaaS learning platform serves multiple schools. School A and School B share the same application, the same endpoints, and potentially the same database. Users from School A may only view courses, learners, and enrollments within the authorized scope of School A.

If an API accepts a course ID and calls the repository using only that ID, a user can swap the ID in the URL to attempt reading another tenant's data. This is **Broken Object Level Authorization (BOLA)**: the caller is authenticated but lacks permission on the specific object. Authentication establishes who is calling; tenant isolation and authorization establish which data they may access.

In Clean Architecture, tenant isolation cannot merely be a single middleware check or a filter forgotten in one repository. It must be expressed across multiple boundaries:

- **Inbound adapter** extracts identity from verified credentials and resolves the active tenant.
- **Application contract** requires an explicit tenant scope for use cases needing tenant data.
- **Use case/policy** checks membership and resource rights per policy.
- **Repository adapter** enforces queries/updates within the right tenant.
- **Database** uses keys, constraints, and optionally row-level security for defense in depth.

The goal is to make operations lacking tenant scope difficult to express, while protecting data right at the storage layer.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish authentication, tenant resolution, membership, and resource authorization.
2. Design application input contracts requiring a trusted tenant context.
3. Design repository ports and SQL adapters that offer no unscoped read/write paths for tenant data.
4. Use composite keys/foreign keys and row-level security as additional layers of defense.
5. Isolate caches, file storage, search indexes, and background jobs by tenant.
6. Test cross-tenant access scenarios in use cases, adapters, and the database.

## 2. Four Concepts Not to Conflate

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Authentication** | Who is the authenticated subject? | Valid JWT identifies subject ID as `user-17` |
| **Tenant resolution** | Which tenant is the request operating in? | User selects `school-a` from permitted tenants |
| **Membership** | Is that person still a member of this tenant? | `user-17` is currently a teacher at `school-a` |
| **Authorization** | Is that role permitted to act on the specific resource? | Teacher only views assigned classes |

A validly formatted tenant ID does not prove the user belongs to that tenant. A validly signed JWT also does not prove membership is still valid if access was recently revoked. Depending on security requirements, membership can be verified per request, per short-lived session, or via a bounded-lifetime cache with explicit invalidation.

### 2.1. Never Trust Client-Declared Tenant IDs

Clients may send the selected tenant in the path or a header:

~~~http
GET /api/tenants/school-a/courses/course-42
Authorization: Bearer <token>
~~~

Or:

~~~http
GET /api/courses/course-42
Authorization: Bearer <token>
X-Tenant-ID: school-a
~~~

This is merely a **tenant selector**, not proof of permission. The inbound adapter must:

1. Verify the token/session and extract subject ID from the authenticated identity.
2. Read the tenant selector from the published API source.
3. Verify the subject holds active membership in the selected tenant.
4. Create the internal tenant context only after verification.
5. Pass that context into the use case.

Never read a tenant ID from the body of a business command and blindly trust it. If the product allows a user to belong to multiple tenants, selecting a tenant is normal; **verifying permission to select that tenant** is mandatory.

## 3. Trust Flow from HTTP to Database

~~~mermaid
flowchart TD
  Client["Client: token + tenant selector + resource ID"]
  Auth["Authentication adapter<br/>verify token/session"]
  Resolve["Tenant resolver<br/>verify active membership"]
  Context["Trusted TenantContext<br/>actorId + tenantId"]
  Controller["Inbound controller"]
  UseCase["Application use case"]
  Policy["Membership / resource policy"]
  Port["Tenant-scoped repository port"]
  Adapter["SQL adapter<br/>tenant predicate on every operation"]
  DB[("Database<br/>composite constraints / optional RLS")]
  Client --> Auth --> Resolve --> Context --> Controller
  Controller --> UseCase --> Policy
  UseCase --> Port
  Adapter -. "implements" .-> Port
  Adapter --> DB
~~~

An application may combine authentication and tenant resolution in middleware, while still keeping their logical responsibilities distinct. **Middleware does not replace the repository receiving tenant scope**, and the repository does not replace policies checking the actor's permissions.

## 4. Application Contracts Must Express Tenant Scope

A contract such as `findById(courseId)` fails to express which tenant the data belongs to. A stronger contract forces the caller to pass the tenant:

~~~ts
// src/core/tenancy/tenant-context.ts
export type TenantId = string & { readonly __brand: "TenantId" };
export type ActorId = string & { readonly __brand: "ActorId" };
export type CourseId = string & { readonly __brand: "CourseId" };

export type TenantContext = Readonly<{
  tenantId: TenantId;
  actorId: ActorId;
}>;
~~~

Branded types prevent mixing up IDs in TypeScript code, but are **not a runtime security boundary**. Any code can cast via type assertions; only the verifying adapter may construct contexts used for requests. Never treat format parsing as a membership check.

### 4.1. Tenant-Scoped Port

~~~ts
// src/core/application/ports/course-reader.ts
import type { CourseId, TenantId } from "../../tenancy/tenant-context";

export type Course = Readonly<{
  id: CourseId;
  tenantId: TenantId;
  title: string;
  status: "draft" | "published" | "closed";
}>;

export interface CourseReader {
  findInTenant(
    tenantId: TenantId,
    courseId: CourseId,
  ): Promise<Course | null>;
}
~~~

The name `findInTenant` and mandatory parameter make the query scope explicit. Avoid exposing unscoped methods like `findById(id)` in repositories serving tenant data. If a global query is needed for administrative tasks, create a **separate port, separate permission, and separate use case** so cross-tenant capabilities stand out clearly in code reviews.

### 4.2. Ports for Checking Membership and Resource Permissions

~~~ts
// src/core/application/ports/access-policy.ts
import type { ActorId, TenantId } from "../../tenancy/tenant-context";
import type { Course } from "./course-reader";

export interface TenantMembershipReader {
  isActiveMember(actorId: ActorId, tenantId: TenantId): Promise<boolean>;
}

export interface CourseAccessPolicy {
  canRead(actorId: ActorId, course: Course): Promise<boolean>;
}
~~~

Membership answers whether the actor belongs to the tenant; resource policy answers whether the actor may read the specific course. A teacher may be a school member yet not be permitted to view every class in the school. Do not collapse both concepts into a single tenant ID comparison.

## 5. Use Cases Verify Context and Query Within the Tenant

Illustrative file `src/core/application/get-course.ts`:

~~~ts
import type {
  CourseId,
  TenantContext,
} from "../tenancy/tenant-context";
import type {
  Course,
  CourseReader,
} from "./ports/course-reader";
import type {
  TenantMembershipReader,
  CourseAccessPolicy,
} from "./ports/access-policy";

export type GetCourseResult =
  | { kind: "found"; course: Course }
  | { kind: "not_found" }
  | { kind: "forbidden" };

export class GetCourse {
  constructor(
    private readonly memberships: TenantMembershipReader,
    private readonly courses: CourseReader,
    private readonly access: CourseAccessPolicy,
  ) {}

  async execute(input: {
    tenant: TenantContext;
    courseId: CourseId;
  }): Promise<GetCourseResult> {
    const { tenant, courseId } = input;
    const isMember = await this.memberships.isActiveMember(
      tenant.actorId,
      tenant.tenantId,
    );
    if (!isMember) return { kind: "forbidden" };

    const course = await this.courses.findInTenant(
      tenant.tenantId,
      courseId,
    );
    if (!course) return { kind: "not_found" };

    // Defense in depth: do not trust the adapter if it returns the wrong tenant.
    if (course.tenantId !== tenant.tenantId) {
      throw new Error("TENANT_SCOPE_VIOLATION");
    }
    if (!(await this.access.canRead(tenant.actorId, course))) {
      return { kind: "forbidden" };
    }
    return { kind: "found", course };
  }
}
~~~

The use case:

- Does not take the tenant from the request body; takes `TenantContext` constructed by the inbound boundary.
- Checks membership to handle cases where access has been revoked.
- Calls the repository with a mandatory tenant ID.
- Checks resource policy separately.
- Defends further in case the adapter returns a record from the wrong tenant.

In a real system, choosing between `not_found` and `forbidden` for out-of-tenant resources depends on the threat model. Returning `not_found` can reduce ID enumeration across tenants; invalid membership can typically still return 403. Keep conventions consistent and never let responses disclose that a resource exists in another tenant.

### 5.1. Tenant Context Must Be Created at a Trusted Boundary

~~~ts
// src/adapters/auth/tenant-context-resolver.ts
import type {
  ActorId,
  TenantContext,
  TenantId,
} from "../../core/tenancy/tenant-context";
import type { TenantMembershipReader } from
  "../../core/application/ports/access-policy";

export class TenantContextResolver {
  constructor(private readonly verifier: TenantMembershipReader) {}

  async resolve(input: {
    authenticatedActorId: ActorId;
    selectedTenantId: string;
  }): Promise<TenantContext | null> {
    if (!/^[a-z0-9][a-z0-9-]{1,62}$/.test(input.selectedTenantId)) {
      return null;
    }
    const tenantId = input.selectedTenantId as TenantId;
    const allowed = await this.verifier.isActiveMember(
      input.authenticatedActorId,
      tenantId,
    );
    if (!allowed) return null;
    return { actorId: input.authenticatedActorId, tenantId };
  }
}
~~~

The resolver takes `authenticatedActorId` from middleware that already verified credentials; it never takes a client-sent actor ID. If a token contains a tenant ID, still consider claim freshness and membership revocation mechanisms. When a user switches their active tenant, the adapter must verify the selected tenant before creating a new context.

The use case still checks membership in the example above as a defense-in-depth layer. Repeated queries can be avoided if the context is a verified capability scoped to a single request and policy allows it; however, trust lifetime and revocation handling must be explicitly decided. **Never skip checks simply because middleware ran earlier.**

## 6. SQL Adapters Must Apply Tenant Predicates on Every Access Path

Illustrative file `src/adapters/persistence/sql-course-reader.ts`:

~~~ts
import type { CourseId, TenantId } from
  "../../core/tenancy/tenant-context";
import type { Course, CourseReader } from
  "../../core/application/ports/course-reader";

export interface SqlClient {
  query<T>(
    sql: string,
    params: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

type CourseRow = {
  id: string;
  tenant_id: string;
  title: string;
  status: "draft" | "published" | "closed";
};

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findInTenant(
    tenantId: TenantId,
    courseId: CourseId,
  ): Promise<Course | null> {
    const result = await this.db.query<CourseRow>(
      "SELECT id, tenant_id, title, status " +
      "FROM courses WHERE tenant_id = $1 AND id = $2",
      [tenantId, courseId],
    );
    const row = result.rows[0];
    if (!row) return null;
    return {
      id: row.id as CourseId,
      tenantId: row.tenant_id as TenantId,
      title: row.title,
      status: row.status,
    };
  }
}
~~~

The `tenant_id = $1` condition must reside inside the SQL query in the persistence adapter, not merely be filtered in memory after fetching records. Use bound parameters to prevent SQL injection. Never concatenate tenant IDs or resource IDs into SQL strings.

### 6.1. Updates and Deletes Must Also Be Scoped

~~~sql
-- Wrong: ID may belong to another tenant.
UPDATE courses
SET title = $1
WHERE id = $2;

-- Right: tenant is part of the update condition.
UPDATE courses
SET title = $1
WHERE tenant_id = $2
  AND id = $3;
~~~

The adapter must check the affected row count. If no rows were affected, the use case can return `not_found` or `conflict` per contract. Never read a record from tenant A and then update a record in tenant B using a client-supplied ID.

Every access path must be audited: find, list, count, exists, update, delete, bulk update, export, report, and raw SQL. A shared helper can enforce consistent tenant predicates, though the generated SQL/ORM queries must still be tested.

## 7. Database Constraints as an Additional Defense Layer

In a shared-database/shared-schema setup, every tenant-data table should include `tenant_id`. Do not merely store the tenant ID for filtering; include it in keys and relationships.

~~~sql
CREATE TABLE courses (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE enrollments (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  learner_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses (tenant_id, id)
);
~~~

Composite foreign keys guarantee an enrollment in tenant A cannot reference a course that exists only in tenant B. A foreign key on `course_id` alone cannot express this tenant constraint.

If business rules dictate that a learner can enroll in a course only once within the same tenant, you can add:

~~~sql
CREATE UNIQUE INDEX uq_enrollment_per_learner
ON enrollments (tenant_id, course_id, learner_id);
~~~

This constraint follows the example's business assumptions; if there are multiple cohorts or re-enrollments, include the term key or status in the uniqueness model.

### 7.1. Row-Level Security in PostgreSQL

RLS can add a guardrail at the database level:

~~~sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_courses_policy ON courses
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Within each transaction, the adapter sets the tenant context:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', $1, true);
-- Tenant SELECT/INSERT/UPDATE/DELETE statements here.
COMMIT;
~~~

The adapter passes the tenant ID via bind parameter `$1`. The third argument `true` to `set_config` limits the setting's lifetime to the current transaction. This is critical when using connection pools: never set tenant via persistent session state and return the connection to the pool without resetting it. Ensure every query executes on the right transaction connection; queries running outside a transaction may lack tenant context and must be rejected.

RLS does not replace application authorization. Audit database role privileges, owner/bypass-RLS flags, migration privileges, and administrative connection paths. In production, test with the actual application database role; roles with bypass privileges can render RLS ineffective.

### 7.2. Storage Topology Choices Do Not Replace Tenant Scope

| Model | Isolation Mechanism | Main Trade-offs |
| --- | --- | --- |
| **Shared schema** | All tables use `tenant_id`, composite keys, and predicates/RLS | Easy centralized operations; requires strict tenant filtering discipline |
| **Schema per tenant** | Dedicated schema per tenant; adapter routes schemas | Higher migration, connection, and schema management complexity |
| **Database per tenant** | Dedicated database/connection per tenant | Stronger operational isolation; more complex backups, migrations, pooling, and higher cost |

Regardless of the chosen topology, application contracts should still carry tenant context. It identifies the tenant when selecting connections, building cache keys, storing files, running jobs, and auditing; separate databases do not automatically solve authorization at other boundaries.

## 8. Isolation Does Not Stop at the Repository

A use case may query the right tenant from the database yet still leak data via caches, files, search indexes, or background jobs.

| Component | Risk | Isolation Rule |
| --- | --- | --- |
| **Cache** | Key `course:42` shared across tenants | Key must include tenant: `tenant:school-a:course:42` |
| **Object storage** | Guessing URL/file key of another tenant | Prefix by tenant, check permissions before issuing signed URLs |
| **Search index** | Queries omit tenant filter | Mandatory tenant filter and permission check before returning results |
| **Background job** | Message carries only resource ID, worker queries globally | Message carries tenant ID + operation ID; worker verifies and calls scoped ports |
| **Export/report** | Aggregate query forgets tenant predicate | Mandatory tenant context on report queries and output files |
| **WebSocket/events** | Subscribing to a channel by resource ID alone | Tenant-scoped channels/topics and permission checks upon subscription |
| **Logs/metrics** | Sensitive tenant data leaked or excessive cardinality | Log only permitted tenant references; never put PII in labels |

### 8.1. Cache Keys Must Include the Tenant

~~~ts
function courseCacheKey(tenantId: TenantId, courseId: CourseId): string {
  return "tenant:" + tenantId + ":course:" + courseId;
}
~~~

Never use cache keys based solely on resource ID unless IDs are guaranteed globally unique and contents never vary across tenants. Cache invalidation must also be tenant-scoped; deleting a shared key by mistake can mix data or evict another tenant's cache.

### 8.2. Background Jobs Carry Explicit Tenant Context

~~~ts
// src/adapters/workers/rebuild-course-index.ts
import type {
  ActorId,
  CourseId,
  TenantId,
} from "../../core/tenancy/tenant-context";
import { TenantContextResolver } from "../auth/tenant-context-resolver";

type RebuildCourseIndexJob = Readonly<{
  tenantId: string;
  courseId: string;
  producerId: string;
  jobId: string;
}>;

interface JobActorResolver {
  authenticatedActorFor(job: RebuildCourseIndexJob): Promise<ActorId | null>;
}

interface TenantCourseIndexer {
  rebuildForTenant(tenantId: TenantId, courseId: CourseId): Promise<void>;
}

function parseCourseId(value: string): CourseId | null {
  if (!/^[A-Za-z0-9][A-Za-z0-9-]{2,63}$/.test(value)) return null;
  return value as CourseId;
}

async function handleRebuildCourseIndex(
  job: RebuildCourseIndexJob,
  actors: JobActorResolver,
  resolver: TenantContextResolver,
  indexer: TenantCourseIndexer,
): Promise<void> {
  // Verify producer/message before trusting the tenant selector in the job.
  const actorId = await actors.authenticatedActorFor(job);
  if (!actorId) throw new Error("UNTRUSTED_JOB_PRODUCER");
  const courseId = parseCourseId(job.courseId);
  if (!courseId) throw new Error("INVALID_COURSE_ID_IN_JOB");
  const tenant = await resolver.resolve({
    authenticatedActorId: actorId,
    selectedTenantId: job.tenantId,
  });
  if (!tenant) throw new Error("JOB_TENANT_ACCESS_REVOKED");
  await indexer.rebuildForTenant(
    tenant.tenantId,
    courseId,
  );
}
~~~

This is pseudocode illustrating context handling. Workers must verify a trusted job producer, check actor/service identity and tenant membership per policy; never trust a message merely because it resides in an internal queue. Some system jobs run under a service principal instead of a user; those require dedicated policies and audits rather than impersonating a user actor.

## 9. Cross-Tenant Testing: Proving Tenant B Cannot Read Tenant A's Data

Tenant isolation testing requires both positive and negative tests:

- Tenant A reads Tenant A's data successfully.
- Tenant A cannot read, modify, or delete Tenant B's data even when knowing its ID.
- A user whose membership was revoked is denied.
- The repository returns no records when the tenant predicate does not match.
- List, count, export, and cache queries also maintain scope.
- Database constraints/RLS reject cross-tenant operations even if the application adapter is misinvoked.

### 9.1. Use Case Unit Tests

~~~ts
import { describe, expect, it, vi } from "vitest";
import { GetCourse } from "../src/core/application/get-course";
import type {
  TenantId,
  ActorId,
  CourseId,
  TenantContext,
} from "../src/core/tenancy/tenant-context";

const tenantId = (value: string) => value as TenantId;
const actorId = (value: string) => value as ActorId;
const courseId = (value: string) => value as CourseId;
const tenantA: TenantContext = {
  tenantId: tenantId("school-a"),
  actorId: actorId("user-a"),
};

describe("GetCourse tenant boundary", () => {
  it("queries with the tenant from the verified context", async () => {
    const findInTenant = vi.fn(async () => ({
      id: courseId("course-1"),
      tenantId: tenantA.tenantId,
      title: "Clean Architecture",
      status: "published" as const,
    }));
    const useCase = new GetCourse(
      { async isActiveMember() { return true; } },
      { findInTenant },
      { async canRead() { return true; } },
    );

    const result = await useCase.execute({
      tenant: tenantA,
      courseId: courseId("course-1"),
    });

    expect(result.kind).toBe("found");
    expect(findInTenant).toHaveBeenCalledWith(
      tenantA.tenantId,
      courseId("course-1"),
    );
  });

  it("rejects an actor without active membership before reading the course", async () => {
    const findInTenant = vi.fn(async () => null);
    const useCase = new GetCourse(
      { async isActiveMember() { return false; } },
      { findInTenant },
      { async canRead() { return true; } },
    );

    const result = await useCase.execute({
      tenant: tenantA,
      courseId: courseId("course-1"),
    });

    expect(result).toEqual({ kind: "forbidden" });
    expect(findInTenant).not.toHaveBeenCalled();
  });

  it("detects when adapter returns a record from another tenant", async () => {
    const useCase = new GetCourse(
      { async isActiveMember() { return true; } },
      {
        async findInTenant() {
          return {
            id: courseId("course-1"),
            tenantId: tenantId("school-b"),
            title: "Private course",
            status: "published" as const,
          };
        },
      },
      { async canRead() { return true; } },
    );

    await expect(useCase.execute({
      tenant: tenantA,
      courseId: courseId("course-1"),
    })).rejects.toThrow("TENANT_SCOPE_VIOLATION");
  });
});
~~~

The test factories merely shorten branded ID construction. In the real application, tenant context is created only by adapters after verifying actor and membership; never use these type assertions to trust client data.

### 9.2. Repository Integration Tests

With a real test database, seed two tenants and two courses sharing the same ID if the schema uses composite keys:

~~~ts
it("does not return tenant B's course when querying in tenant A", async () => {
  await seedCourse({ tenantId: "school-a", id: "course-1", title: "Course A" });
  await seedCourse({ tenantId: "school-b", id: "course-1", title: "Course B" });

  const result = await reader.findInTenant(
    tenantId("school-a"),
    courseId("course-1"),
  );

  expect(result?.tenantId).toBe("school-a");
  expect(result?.title).toBe("Course A");
});
~~~

Additional tests must prove:

1. Updating with tenant A and an ID belonging solely to tenant B affects 0 rows.
2. A composite foreign key from a tenant A enrollment to a tenant B course is rejected.
3. RLS returns no tenant B rows when the session context is tenant A.
4. Connection pools do not leak the previous request's tenant context into the next request.
5. Bulk queries, counts, pagination, and exports all filter by tenant.

Merely asserting that a mock was called with a tenant ID is insufficient to prove the SQL adapter is safe. Run integration tests with the application database role and inspect returned records and affected row counts. If RLS is enabled, test with a non-owner/non-bypass role to ensure policies actually take effect.

## 10. Common Design Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Trusting `X-Tenant-ID` or body `tenantId` | Client selects an unauthorized tenant | Verify membership and create internal context |
| Repository only exposes `findById(id)` | Easy to forget tenant predicate | Tenant-scoped ports require tenant ID |
| Filtering tenant only in the controller | Workers/CLIs can call repositories bypassing filters | Scope at application contracts and adapters |
| Checking membership without checking resource permissions | Any member reads all tenant resources | Enforce role/permission policies on resources |
| Tenant filter on reads, missing on updates/deletes | Cross-tenant modifications/deletions | Scope all CRUD and bulk operations |
| Composite foreign keys omit `tenant_id` | Data relationships link across tenants | Composite PK/FK or equivalent constraints |
| Cache keys omit tenant | Serves another tenant's cached data | Tenant prefix and scoped invalidation |
| Workers trust message `tenantId` | Queue becomes an authorization bypass path | Verify producer/context and use scoped ports |
| RLS uses unreset session state | Tenant context leaks across connection pool | Transaction-local settings, test connection reuse |
| Unaudited admin bypasses | Global access hard to govern | Dedicated admin ports/use cases, policy, and audit |

## 11. Tenant Isolation Review Process

For each use case reading/writing tenant data:

1. Identify the actor, tenant selector, and authentication source.
2. Verify membership and permission to select the tenant.
3. Include tenant context in the input contract; never make tenant an optional parameter or implicit default.
4. Design repository ports scoped by tenant.
5. Ensure all queries, updates, deletes, counts, and exports include a tenant predicate.
6. Add composite keys/foreign keys and RLS where appropriate for the database.
7. Audit caches, storage, search, events, and background jobs.
8. Write cross-tenant tests for use cases, adapters, and the database.
9. Design cross-tenant admin rights as a special, audited use case.

### Checklist

- Is `TenantId` verified against an authenticated actor?
- Is revoked membership reflected within the chosen trust window?
- Do application commands require mandatory tenant scope?
- Are there any unscoped repository methods for tenant data?
- Do reads, writes, deletes, bulk ops, and reports share the same policy?
- Is resource-level authorization separated from tenant membership?
- Do database constraints prevent cross-tenant relationships?
- Are RLS and connection pools tested using the application role?
- Are caches, files, search, events, and workers tenant-scoped?
- Are cross-tenant accesses audited and responses prevented from leaking data existence?

## 12. Practice Exercises

**Scenario A — User belongs to two schools:** A user holds memberships at School A and School B. They send `X-Tenant-ID: school-b`. Describe how to verify the tenant selector and build the request context.

**Scenario B — Knowing another tenant's ID:** User A guesses a course ID belonging to Tenant B. Design the application port and SQL query so no record is returned.

**Scenario C — Background job:** A queue message contains `tenantId` and `courseId`. Why must the worker still verify context and use scoped repositories?

**Scenario D — RLS with connection pooling:** A Tenant A request finishes and the connection is reused for Tenant B. What guarantees that Tenant A does not become Tenant B's session context?

**Hints:** (A) authenticate actor, verify membership in the selected tenant, build verified context; (B) `findInTenant(tenantA, courseId)` and SQL with both predicates; (C) messages do not prove authorization on their own—workers need service/actor identity and scoped ports; (D) use transaction-local settings, keep operations on the same transaction connection, and test reuse/reset.

## 13. Conclusion

**Tenant isolation is an invariant spanning from identity all the way to data storage.** Inbound adapters verify the actor and selected tenant; application contracts require tenant context; use cases verify membership and resource permissions; repository adapters apply tenant predicates on every operation; database constraints and RLS provide additional barriers.

Clean Architecture clarifies these responsibilities via tenant-scoped ports owned by the application and implemented by outer adapters. The exact same principle must apply to caches, object storage, search, events, and background jobs. The most critical test proves that an actor in Tenant A cannot read or alter Tenant B's data, even when knowing the resource ID.
