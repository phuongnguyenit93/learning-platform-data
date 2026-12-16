# Testing the Shared Contract Every Port Implementation Must Satisfy

## 1. One port, multiple adapters, one set of rules

In Clean Architecture, the application layer owns the **port** describing what a use case needs. Adapters in the outer ring implement that port for each technology: PostgreSQL, Redis, in-memory storage, an external API, or a fake used in tests.

For example, a use case needs to read and save courses by tenant. The system might have an `InMemoryCourseCatalog` for fast tests and a `SqlCourseCatalog` for production. Both must share the same semantics:

- A course is identified by the `(tenantId, courseId)` pair.
- Saving the same key pair again replaces the previous data.
- Not found returns `null`.
- Deleting affects only the specified tenant and course.
- Two tenants can have the same `courseId` without seeing each other's data.

A **contract test** turns those rules into a shared test suite that runs against every implementation of the port. As a result, a new adapter is not only "correct according to the TypeScript interface," but also behaves the way the use case expects.

### Learning objectives

After this lesson, learners can:

1. Write a port with clear semantics, not just method signature declarations.
2. Create an implementation-independent contract test suite.
3. Run the same suite against both an in-memory adapter and an SQL adapter.
4. Design fixture/setup/teardown so tests are isolated and repeatable.
5. Distinguish a shared contract test from technology-specific integration tests.

## 2. The contract must also describe behavior

An interface only states what types a method accepts and returns. It does not state whether `put` is an insert or an upsert, whether keys are scoped by tenant, or whether deleting a non-existent record is an error.

Example file `src/core/application/ports/course-catalog.ts`:

~~~ts
export type CourseRecord = Readonly<{
  tenantId: string;
  courseId: string;
  title: string;
  status: "draft" | "published" | "closed";
}>;

export interface CourseCatalog {
  // Upsert by composite key (tenantId, courseId).
  put(course: CourseRecord): Promise<void>;

  // Returns null when not found within the selected tenant.
  find(
    tenantId: string,
    courseId: string,
  ): Promise<CourseRecord | null>;

  // Deletes by exact composite key; deleting a non-existent record is a no-op.
  remove(tenantId: string, courseId: string): Promise<void>;
}
~~~

This is the **example's contract**, not mandatory semantics for every repository. If your product's port specifies that `insert` must report a duplicate instead of upserting, write the contract test according to that rule. What matters is that semantics are agreed upon before implementing adapters.

| Behavior | Rule under test |
| --- | --- |
| Round-trip | `put(record)` followed by `find` returns the same data |
| Not found | `find` with an absent key returns `null` |
| Upsert | A second `put` with the same composite key replaces the old content |
| Tenant isolation | The same `courseId` across two tenants returns each tenant's own record |
| Scoped delete | Deleting in tenant A does not delete the record with the same ID in tenant B |
| Idempotent delete | Deleting a non-existent key does not throw an exception |

## 3. A contract suite unaware of concrete adapters

Place the test suite in a shared test directory. It only accepts a factory that creates a `CourseCatalog` along with a cleanup function:

~~~ts
// test/contracts/course-catalog.contract.ts
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { CourseCatalog } from
  "../../src/core/application/ports/course-catalog";

export type CourseCatalogHarness = Readonly<{
  catalog: CourseCatalog;
  dispose: () => Promise<void>;
}>;

export type CourseCatalogFactory =
  () => Promise<CourseCatalogHarness>;

export function defineCourseCatalogContract(
  implementationName: string,
  createHarness: CourseCatalogFactory,
): void {
  describe(`CourseCatalog contract: ${implementationName}`, () => {
    let harness: CourseCatalogHarness | undefined;

    beforeEach(async () => {
      harness = await createHarness();
    });

    afterEach(async () => {
      await harness?.dispose();
      harness = undefined;
    });

    function catalog(): CourseCatalog {
      if (!harness) throw new Error("HARNESS_NOT_INITIALIZED");
      return harness.catalog;
    }

    it("stores and retrieves a record by composite key", async () => {
      const record = {
        tenantId: "school-a",
        courseId: "CLEAN-101",
        title: "Clean Architecture",
        status: "published" as const,
      };

      await catalog().put(record);

      await expect(catalog().find("school-a", "CLEAN-101"))
        .resolves.toEqual(record);
    });

    it("returns null when the record does not exist", async () => {
      await expect(catalog().find("school-a", "MISSING-101"))
        .resolves.toBeNull();
    });

    it("a second put replaces the content of the same composite key", async () => {
      const original = {
        tenantId: "school-a",
        courseId: "CLEAN-101",
        title: "Old Title",
        status: "draft" as const,
      };
      const replacement = {
        ...original,
        title: "New Title",
        status: "published" as const,
      };

      await catalog().put(original);
      await catalog().put(replacement);

      await expect(catalog().find("school-a", "CLEAN-101"))
        .resolves.toEqual(replacement);
    });

    it("isolates two tenants that share the same courseId", async () => {
      const courseA = {
        tenantId: "school-a",
        courseId: "SHARED-101",
        title: "School A Course",
        status: "published" as const,
      };
      const courseB = {
        tenantId: "school-b",
        courseId: "SHARED-101",
        title: "School B Course",
        status: "draft" as const,
      };

      await catalog().put(courseA);
      await catalog().put(courseB);

      await expect(catalog().find("school-a", "SHARED-101"))
        .resolves.toEqual(courseA);
      await expect(catalog().find("school-b", "SHARED-101"))
        .resolves.toEqual(courseB);
    });

    it("deleting in one tenant does not affect the other tenant", async () => {
      const courseA = {
        tenantId: "school-a",
        courseId: "SHARED-101",
        title: "Course A",
        status: "published" as const,
      };
      const courseB = {
        ...courseA,
        tenantId: "school-b",
        title: "Course B",
      };
      await catalog().put(courseA);
      await catalog().put(courseB);

      await catalog().remove("school-a", "SHARED-101");

      await expect(catalog().find("school-a", "SHARED-101"))
        .resolves.toBeNull();
      await expect(catalog().find("school-b", "SHARED-101"))
        .resolves.toEqual(courseB);
    });

    it("deleting a non-existent key is a safe operation", async () => {
      await expect(catalog().remove("school-a", "MISSING-101"))
        .resolves.toBeUndefined();
    });
  });
}
~~~

Each test receives a fresh harness and calls `dispose` after running. The contract suite does not import a PostgreSQL driver, ORM, or in-memory class. That is the core point: **the same set of expectations can run against any adapter that implements the port**.

## 4. Running the same contract on an in-memory adapter

An in-memory adapter can use a nested map to keep tenant and course keys separate, avoiding string concatenation with delimiters that risk collisions.

~~~ts
// src/adapters/memory/in-memory-course-catalog.ts
import type {
  CourseCatalog,
  CourseRecord,
} from "../../core/application/ports/course-catalog";

export class InMemoryCourseCatalog implements CourseCatalog {
  private readonly tenants = new Map<
    string,
    Map<string, CourseRecord>
  >();

  async put(course: CourseRecord): Promise<void> {
    let courses = this.tenants.get(course.tenantId);
    if (!courses) {
      courses = new Map<string, CourseRecord>();
      this.tenants.set(course.tenantId, courses);
    }
    courses.set(course.courseId, { ...course });
  }

  async find(
    tenantId: string,
    courseId: string,
  ): Promise<CourseRecord | null> {
    const course = this.tenants.get(tenantId)?.get(courseId);
    return course ? { ...course } : null;
  }

  async remove(tenantId: string, courseId: string): Promise<void> {
    const courses = this.tenants.get(tenantId);
    if (!courses) return;
    courses.delete(courseId);
    if (courses.size === 0) this.tenants.delete(tenantId);
  }
}
~~~

Contract runner file:

~~~ts
// test/contracts/in-memory-course-catalog.test.ts
import { defineCourseCatalogContract } from "./course-catalog.contract";
import { InMemoryCourseCatalog } from
  "../../src/adapters/memory/in-memory-course-catalog";

defineCourseCatalogContract("in-memory", async () => {
  return {
    catalog: new InMemoryCourseCatalog(),
    dispose: async () => {},
  };
});
~~~

An in-memory adapter is suitable for unit tests and certain fast tests. It does not prove that an SQL query includes a tenant predicate, that transactions work, or that database constraints are configured properly.

## 5. Running the same contract on an SQL adapter

The SQL adapter implements the declared semantics. In PostgreSQL, a composite key allows the same `courseId` to exist across multiple tenants:

~~~sql
CREATE TABLE courses (
  tenant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('draft', 'published', 'closed')),
  PRIMARY KEY (tenant_id, course_id)
);
~~~

The adapter uses the composite key for upsert, read, and delete:

~~~ts
// src/adapters/sql/sql-course-catalog.ts
import type {
  CourseCatalog,
  CourseRecord,
} from "../../core/application/ports/course-catalog";

export interface SqlClient {
  query<T>(
    sql: string,
    parameters: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

type CourseRow = {
  tenant_id: string;
  course_id: string;
  title: string;
  status: CourseRecord["status"];
};

export class SqlCourseCatalog implements CourseCatalog {
  constructor(private readonly db: SqlClient) {}

  async put(course: CourseRecord): Promise<void> {
    await this.db.query(
      `INSERT INTO courses (tenant_id, course_id, title, status)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (tenant_id, course_id)
       DO UPDATE SET title = EXCLUDED.title, status = EXCLUDED.status`,
      [course.tenantId, course.courseId, course.title, course.status],
    );
  }

  async find(
    tenantId: string,
    courseId: string,
  ): Promise<CourseRecord | null> {
    const result = await this.db.query<CourseRow>(
      `SELECT tenant_id, course_id, title, status
         FROM courses
        WHERE tenant_id = $1 AND course_id = $2`,
      [tenantId, courseId],
    );
    const row = result.rows[0];
    if (!row) return null;
    return {
      tenantId: row.tenant_id,
      courseId: row.course_id,
      title: row.title,
      status: row.status,
    };
  }

  async remove(tenantId: string, courseId: string): Promise<void> {
    await this.db.query(
      "DELETE FROM courses WHERE tenant_id = $1 AND course_id = $2",
      [tenantId, courseId],
    );
  }
}
~~~

The contract runner for SQL uses a dedicated test database and an isolated schema:

~~~ts
// test/contracts/sql-course-catalog.test.ts
import { defineCourseCatalogContract } from "./course-catalog.contract";
import { SqlCourseCatalog } from
  "../../src/adapters/sql/sql-course-catalog";
import { testDatabase } from "../support/test-database";

defineCourseCatalogContract("postgres", async () => {
  const schema = await testDatabase.createIsolatedSchema();
  const db = await testDatabase.clientForSchema(schema);
  await testDatabase.migrate(schema);

  return {
    catalog: new SqlCourseCatalog(db),
    dispose: async () => {
      await db.close();
      await testDatabase.dropSchema(schema);
    },
  };
});
~~~

`testDatabase` is a test infrastructure helper: it creates a schema with a validated/safely quoted random name, runs migrations, and provides a client pointing to that schema. Never interpolate arbitrary schema names from external input into SQL. Each harness must have its own data; if sharing a schema and only using `TRUNCATE`, avoid running tests in parallel where they delete each other's data.

## 6. Where do contract tests fit in the testing strategy?

A contract suite verifies **semantics observable through the port**. It does not replace all tests for individual adapters.

| Test layer | Shared or specific? | Examples |
| --- | --- | --- |
| Port contract test | Shared across all implementations | Upsert, not-found, tenant isolation, scoped delete |
| Adapter unit test | Implementation-specific | Row-to-record mapping, data type handling |
| Adapter integration test | Technology-specific | SQL constraints, transactions, RLS, connection pool |
| Application test | Tests use case with fake ports | Policy rejection does not call `put` |
| End-to-end test | Tests full path through the system | HTTP request → use case → SQL database |

For example, the contract test proves that `find("school-a", "SHARED-101")` does not return tenant B's record. A separate SQL integration test needs to verify that the actual query contains both conditions, that the composite primary key exists, and that RLS works under the application role if the system uses RLS.

## 7. What a good contract suite must guarantee

### 7.1. Test independence

- Each test starts with clean state or its own namespace.
- No dependency on test execution order.
- Do not rely on IDs or leftover data from previous runs.
- Teardown runs even when an assertion fails.
- Do not share a database schema across parallel tests without an isolation mechanism.

### 7.2. Test semantics, not internal details

A contract test should not require the SQL adapter to issue a specific query or the in-memory adapter to use a specific `Map` structure. Two implementations may differ in how they store data, but they must return the same results through the port.

Conversely, properties that exist only in one technology belong in adapter-specific tests. For example:

- SQL uses bound parameters, indexes, and proper transactions.
- Redis sets TTL, handles eviction, and handles serialization.
- An HTTP client sends proper headers, timeouts, and status mapping.
- A file adapter handles permissions, paths, and streams.

### 7.3. Add tests when port semantics change

If a use case begins requiring pagination, sorting, or optimistic concurrency, update the port contract first and then extend the suite. For instance, if `put` changes from upsert to insert-only, the existing upsert test must be replaced with a duplicate test that has a defined outcome. Never let adapters choose their own semantics independently.

## 8. Common pitfalls

| Pitfall | Consequence | How to improve |
| --- | --- | --- |
| Only checking whether the adapter implements the interface | Can be type-correct yet semantically wrong | Run a contract suite against every implementation |
| Writing nearly identical separate test suites per adapter | Tests easily drift and miss behaviors | Use a shared factory/harness |
| Contract test depends on SQL/ORM | In-memory adapter cannot run the suite | Call only public port methods |
| Sharing a database/schema across parallel tests | Tests corrupt each other's data | Use separate schemas/databases or proper isolation |
| Not defining upsert/duplicate semantics | Adapters return different behaviors | Document semantics clearly in the port contract |
| Testing only round-trip | Misses tenant scope, delete, and not-found | Test every important observable behavior |
| Using in-memory tests to claim SQL safety | Fails to check constraints/queries/RLS | Add SQL integration tests |
| Contract suite checks implementation details | Harmless refactors break tests | Assert outcomes through the port |

## 9. Workflow for adding a new implementation

1. Read the port and identify the declared semantics.
2. Write or update the contract suite before adding the adapter.
3. Create a factory that provides the adapter along with test resources and a `dispose` function.
4. Run the contract suite on existing implementations to confirm the suite reflects the right behavior.
5. Add the new implementation and register it with the same suite.
6. Run adapter-specific integration tests for transactions, constraints, protocols, or specific configuration.
7. Wire the adapter in the composition root; the use case continues to depend on the port.

### Review checklist

- Does the port describe the semantics of every method, including not-found and duplicate cases?
- Does the contract suite depend only on the public port?
- Do all implementations run the exact same suite?
- Do setup/teardown isolate data and clean up resources?
- Are round-trip, not-found, upsert, tenant isolation, and delete scope tested?
- Are there dedicated tests for database/driver/framework characteristics?
- Are contract tests repeatable and order-independent?
- Does the composition root select the adapter without making the core aware of the implementation?

## 10. Practice exercises

**Scenario A — Adding a Redis adapter:** The current port has upsert and not-found semantics. Identify which tests in the contract suite must run against Redis and which Redis-specific tests need to be added for TTL/serialization.

**Scenario B — Two tenants sharing an ID:** The in-memory suite passes, but the SQL suite returns tenant B's record when reading tenant A. Identify the key constraints and query predicates that need to be checked.

**Scenario C — Changing semantics:** The product changes `put` from upsert to insert-only. Which tests must change, and why should you not modify only the SQL adapter?

**Hints:** (A) Run the entire shared suite as-is, and add separate tests for TTL and serialization; (B) Use a composite key and a predicate including both tenant ID and resource ID; (C) Update the port contract and suite so all adapters change semantics together.

## 11. Conclusion

Contract tests turn a port's promises into a verification suite that can run against every adapter. When the same suite is applied to in-memory, SQL, or any new implementation, discrepancies in not-found, upsert, tenant scoping, or deletion are caught right at the boundary.

Keep contract tests technology-independent, isolate fixtures, and complement them with adapter-specific integration tests. That way, use cases only need to depend on a stable port, while swapping databases or adding implementations does not alter business meaning.
