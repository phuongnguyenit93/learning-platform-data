# Turning the Dependency Rule into Automatically Testable Constraints

## 1. Why Is Architecture Testing Needed?

Clean Architecture requires source code dependencies to point inward: the domain knows nothing about the application, database, HTTP framework, or UI. The application defines use cases and ports; adapters in the outer ring implement those ports; the composition root wires the concrete components together.

This rule may hold at design time but gradually erodes as a project grows. A developer might import an ORM into a use case to write a quick query, a controller might call an SQL repository directly, or an entity might use a framework `Request` type. The code still compiles and unit tests still pass, yet the core now depends on external details.

An **architecture test** inspects the source code's dependency graph and turns architectural rules into CI conditions that can reject violations. It complements unit/integration tests: unit tests verify behavior; architecture tests verify dependency structure.

### Learning Objectives

After this lesson, learners can:

1. Write dependency rules by layer and boundary.
2. Use an import graph analysis tool to detect violations automatically.
3. Protect the domain/application from frameworks and infrastructure.
4. Detect dependency cycles and layer-skipping adapter calls.
5. Integrate architecture checks into the local workflow and CI.
6. Test the rule set itself with an intentional violation change.

## 2. Translating a Layer Diagram into a Dependency Matrix

Suppose a module has the following structure:

~~~text
src/
  domain/
    course/
  application/
    use-cases/
    ports/
  adapters/
    inbound/
      http/
    outbound/
      persistence/
  bootstrap/
    create-app.ts
~~~

Desired dependency matrix:

| Import source | Domain | Application | Inbound adapter | Outbound adapter | Bootstrap |
| --- | :---: | :---: | :---: | :---: | :---: |
| Domain | Yes | No | No | No | No |
| Application | Yes | Yes | No | No | No |
| Inbound adapter | Yes | Yes | Yes | No | No |
| Outbound adapter | Yes | Yes | No | Yes | No |
| Bootstrap | Yes | Yes | Yes | Yes | Yes |

This is the convention for this example. A project may organize layers differently, but **who is allowed to depend on whom** must be explicitly documented before configuring the tool. The key point of the Dependency Rule is that source code in the inner rings does not know the names or APIs of the outer rings.

~~~mermaid
flowchart TB
  subgraph Outer["Outer ring"]
    HTTP["Inbound adapter<br/>HTTP controller"]
    SQL["Outbound adapter<br/>SQL repository"]
    ROOT["Composition root"]
  end
  APP["Application<br/>Use case + ports"]
  DOMAIN["Domain<br/>Entity + policy"]
  HTTP --> APP
  SQL --> APP
  APP --> DOMAIN
  ROOT --> HTTP
  ROOT --> SQL
  ROOT --> APP
~~~

The arrows represent source code dependency direction. At runtime, a use case can call a port and the actual object is an SQL adapter; that does not mean the application imports the SQL class.

## 3. Example: Port Inside, Implementation Outside

The port belongs to the application:

~~~ts
// src/application/ports/course-reader.ts
import type { Course } from "../../domain/course/course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}
~~~

The use case only knows the port:

~~~ts
// src/application/use-cases/get-course.ts
import type { CourseReader } from "../ports/course-reader";

export class GetCourse {
  constructor(private readonly courses: CourseReader) {}

  execute(courseId: string) {
    return this.courses.findById(courseId);
  }
}
~~~

The SQL adapter depends on the port in order to implement it:

~~~ts
// src/adapters/outbound/persistence/sql-course-reader.ts
import type { CourseReader } from
  "../../../application/ports/course-reader";
import type { Course } from "../../../domain/course/course";
import type { SqlClient } from "./sql-client";

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const result = await this.db.query(
      "SELECT id, title FROM courses WHERE id = $1",
      [courseId],
    );
    const row = result.rows[0];
    return row ? { id: row.id, title: row.title } : null;
  }
}
~~~

The composition root is allowed to know both sides:

~~~ts
// src/bootstrap/create-app.ts
import { GetCourse } from "../application/use-cases/get-course";
import { SqlCourseReader } from
  "../adapters/outbound/persistence/sql-course-reader";
import { createSqlClient } from
  "../adapters/outbound/persistence/sql-client";

const db = createSqlClient();
const courseReader = new SqlCourseReader(db);
export const getCourse = new GetCourse(courseReader);
~~~

If `get-course.ts` directly imports `SqlCourseReader`, the use case can no longer swap out the database adapter independently. An architecture test needs to catch that dependency even though TypeScript still compiles.

## 4. Choosing a Dependency Graph Checking Tool

ESLint import rules can be used for simple rules. For multi-layer dependency graphs, TypeScript aliases, and circular dependency detection, this example uses **dependency-cruiser**.

Install the tool:

~~~bash
npm install --save-dev dependency-cruiser
~~~

Create `.dependency-cruiser.cjs` at the project root:

~~~js
// .dependency-cruiser.cjs
module.exports = {
  forbidden: [
    {
      name: "domain-must-not-depend-on-outer-layers",
      severity: "error",
      from: { path: "^src/domain" },
      to: { path: "^src/(application|adapters|bootstrap)" },
    },
    {
      name: "application-must-not-depend-on-adapters",
      severity: "error",
      from: { path: "^src/application" },
      to: { path: "^src/(adapters|bootstrap)" },
    },
    {
      name: "inbound-must-not-import-outbound",
      severity: "error",
      from: { path: "^src/adapters/inbound" },
      to: { path: "^src/adapters/outbound" },
    },
    {
      name: "outbound-must-not-import-inbound",
      severity: "error",
      from: { path: "^src/adapters/outbound" },
      to: { path: "^src/adapters/inbound" },
    },
    {
      name: "adapters-must-not-import-bootstrap",
      severity: "error",
      from: { path: "^src/adapters" },
      to: { path: "^src/bootstrap" },
    },
    {
      name: "core-must-not-import-frameworks",
      severity: "error",
      from: { path: "^src/(domain|application)" },
      to: {
        path: "^node_modules/(express|fastify|typeorm|sequelize|@nestjs/)",
      },
    },
    {
      name: "no-circular-dependencies",
      severity: "error",
      from: {},
      to: { circular: true },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
  },
};
~~~

Explanation of the rules:

- Domain does not import application, adapters, or bootstrap.
- Application does not import concrete adapters or the composition root.
- Inbound and outbound adapters do not import each other directly; both communicate through application contracts.
- Adapters do not import the composition root; only bootstrap is allowed to wire components together.
- Domain/application do not import the listed frameworks.
- Dependency cycles are treated as errors.

The framework list must be adjusted to match the actual stack. With package managers that use symlinks or pnpm, resolved dependency paths may differ; inspect the dependency-cruiser output and adjust the matchers accordingly. Avoid adding an overly broad rule that bans every package if the domain is genuinely allowed to use pure, stable libraries.

### 4.1. Declaring the Check Command

Add to `package.json`:

~~~json
{
  "scripts": {
    "test:architecture": "depcruise --validate .dependency-cruiser.cjs src"
  }
}
~~~

Run:

~~~bash
npm run test:architecture
~~~

When there is an `error`-level violation, the command returns a non-zero exit code. Detailed output can be used to inspect the source module, target dependency, and violated rule. Architecture tests should scan the entire production source directory; if only a few folders are scanned, violating imports in skipped folders will go undetected.

## 5. Violations the Rules Need to Catch

### 5.1. Domain Importing a Framework

~~~ts
// Wrong: src/domain/course/course.ts
import type { Request } from "express";

export class Course {
  constructor(readonly id: string) {}
  updateFromRequest(request: Request) {
    // Domain should not know about HTTP requests.
  }
}
~~~

Entities should accept domain types or primitive values:

~~~ts
// Right: src/domain/course/course.ts
export class Course {
  constructor(
    readonly id: string,
    private title: string,
  ) {}

  rename(title: string): void {
    if (!title.trim()) throw new Error("COURSE_TITLE_REQUIRED");
    this.title = title;
  }
}
~~~

The inbound adapter is responsible for reading the request, validating the schema, and calling the use case with normalized input.

### 5.2. Application Importing an Implementation

~~~ts
// Wrong: src/application/use-cases/get-course.ts
import { SqlCourseReader } from
  "../../adapters/outbound/persistence/sql-course-reader";
~~~

The use case only imports `CourseReader` from the application port. The composition root instantiates `SqlCourseReader` and injects it into the use case.

### 5.3. Inbound Adapter Calling an Outbound Adapter Directly

~~~ts
// Wrong: src/adapters/inbound/http/course-controller.ts
import { SqlCourseReader } from
  "../../outbound/persistence/sql-course-reader";
~~~

The controller should call an input port/use case. That allows changing the HTTP framework or database without making one adapter directly depend on the other.

## 6. Integrating Architecture Tests into CI

Run the architecture check as a mandatory step before merging:

~~~yaml
# Example GitHub Actions workflow
name: verify
on:
  pull_request:
  push:
    branches: [main]

jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - run: npm run test:architecture
      - run: npm test
~~~

This is a sample workflow; integrate the architecture check step into the existing pipeline and use the Node/package versions appropriate for the project. There is no need to create a second workflow if the repository already has a verification job.

Architecture tests should run fast and produce deterministic results. If rules are too noisy or only run manually, developers will ignore them. When a valid exception exists, scope the exception by path and document the reason; do not lower the severity of an entire rule just to make CI green.

## 7. Verifying the Rule Set with an Intentional Violation

A test guard is only meaningful when proven to fail at the right time. It can be verified manually in a test branch:

1. Temporarily add an import of `SqlCourseReader` in `src/application/use-cases/get-course.ts`.
2. Run `npm run test:architecture`.
3. Confirm the command fails and reports `application-must-not-depend-on-adapters`.
4. Remove the violating import, run it again, and confirm it passes.

Do not commit the violating import. Also try importing `express` into a domain file to confirm the framework rule works.

If you want to automatically test the rule configuration, you can create a small fixture in an architecture test directory and invoke the dependency-cruiser API/CLI on the fixture. The fixture must be isolated from production source so it does not break normal scans. For small projects, a controlled mutation check in CI or a dedicated fixture-testing script may suffice.

## 8. Limitations of Static Architecture Tests

Import-graph-based architecture tests do not detect all runtime behaviors. Their scope must be clearly understood:

| Case | Static dependency rule |
| --- | --- |
| Direct adapter import from a use case | Detected if the file is within scan scope |
| Framework import from the domain | Detected if the dependency is resolved and the matcher matches |
| Circular dependencies between modules | Detected with a circular rule |
| Dynamic loading by string name | May not be detected |
| Runtime service locator/global registry | Not necessarily detected |
| Reflection, plugin discovery, or DI container configured outside source code | Requires additional checks |
| Wrong business rules despite valid dependencies | Only caught by unit/domain tests |

Therefore, architecture tests do not replace code review, unit tests, or integration tests. They control a specific class of risk: dependency direction and module boundaries.

## 9. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Relying only on folder naming | Files can sit in the right folder yet import the wrong layer | Check the actual dependency graph |
| Checking only the domain | Application can still import SQL/HTTP | Write rules for each boundary |
| Mechanically banning all external dependencies | Core cannot use pure libraries even without violating policy | Ban specific frameworks/infrastructure per the architecture |
| Not resolving TypeScript aliases | Alias imports are missed or misreported | Configure tsconfig for dependency-cruiser |
| Running only on developer machines | CI still accepts violating dependencies | Add to a required pipeline |
| Allowing global exceptions | Rules lose effectiveness | Narrow exceptions with reason and owner |
| Assuming static checks prove runtime behavior | Misses service locators, reflection, and business bugs | Combine with tests at other layers |

## 10. Module Adoption Process

1. List the layers and define allowed dependency directions.
2. Define ports at the appropriate application/domain boundaries.
3. Choose an import graph analysis tool.
4. Write rules forbidding domain/application from depending on adapters and frameworks.
5. Enable circular dependency detection rules.
6. Run against the entire source and resolve real violations.
7. Add the command to CI and verify with an intentionally wrong import.
8. Review exceptions and update rules when the architecture evolves.

### Review Checklist

- Is the domain independent of frameworks, databases, and adapters?
- Does the application depend on ports rather than implementations?
- Do inbound adapters call use cases instead of SQL adapters?
- Do outbound adapters implement core ports?
- Is the composition root the place that wires concrete dependencies?
- Is there a rule detecting dependency cycles?
- Are TypeScript aliases and package resolution configured?
- Does the architecture check run in CI and return a failing exit code on violations?
- Do exceptions have narrow scope, a documented reason, and an accountable owner?

## 11. Practice Exercises

**Scenario A — Domain imports a logger:** An entity imports a logger from a logging package to record events. Identify which rule should catch the violation and where the logging responsibility should be moved.

**Scenario B — Use case imports an ORM:** A developer imports an ORM model to avoid mapping. Describe the correct dependency graph using ports and adapters.

**Scenario C — CI stays green despite a wrong import:** List possible causes: source directory not scanned, aliases unresolved, matcher not matching the package path, or rule severity set to warning only.

**Hints:** (A) Domain must not depend on logging infrastructure; emit an event/result or let the application boundary handle logging; (B) Use case depends on a repository port, ORM adapter implements the port, and composition root wires them; (C) Verify scope, resolver, matcher, and severity using an intentional violation.

## 12. Conclusion

The Dependency Rule needs to be expressed as concrete constraints on the dependency graph: domain and application do not depend on adapters/frameworks; inbound and outbound adapters communicate through ports; the composition root wires implementations; circular dependencies are rejected.

When architecture checks run in CI, structural violations are caught right in the pull request instead of waiting until swapping a framework or database becomes painful. Combining static architecture tests with unit/integration tests and reviews keeps boundaries meaningful throughout the system's lifecycle.
