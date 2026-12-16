# Investigating Change Flows, Dependency Graphs, and Pain Points in Existing Code

## 1. Why Investigate Before Refactoring?

Incremental refactoring begins with understanding how the system currently works. If we only look at one long file and decide to split a class, we can miss other callers, side effects, hidden business rules, or dependencies shared across multiple places.

Pick a real change, such as "publish a course". We need to trace:

- Which user or system triggers the action?
- Which controller, application service, and domain objects does the request pass through?
- Through which repository or API is data read/written?
- Does it emit events, send emails, update a search index, or write audit logs?
- Which modules import or call the component being modified?
- In which files have similar changes frequently occurred?

Investigation is not aimed at drawing a perfect diagram of the entire system. The goal is to gather enough evidence to choose a small slice, understand the blast radius, and protect behavior before changing code.

### Learning Objectives

After this lesson, learners will be able to:

1. Select a concrete business flow to investigate.
2. Use Git history and code search to identify areas of frequent change.
3. Distinguish runtime execution flows from source code dependency graphs.
4. Identify coupling, dependency cycles, shotgun surgery, and hidden side effects.
5. Evaluate pain points based on evidence rather than gut feeling.
6. Establish characterization tests and a baseline before refactoring.

## 2. Start From a Real Change

Do not start by asking "which module is the ugliest?". Pick a user requirement or a recent bug:

> When an administrator publishes a course, the system must check its status, save the change, record an audit log, and emit an event to update the catalog.

Write down the observed behavior:

| Step | Behavior to Investigate | Investigation Questions |
| --- | --- | --- |
| 1 | Receive publish command | HTTP controller, CLI, or message handler? |
| 2 | Identify the course | Where do the ID, tenant, and permissions come from? |
| 3 | Check preconditions | Do the rules live in the entity, service, or controller? |
| 4 | Persist status | Which repository writes the data? Is there a transaction? |
| 5 | Record the action | Is the audit in the same transaction as the change? |
| 6 | Notify other systems | When is the event emitted, and how is it retried? |

This is a business flow map. It scopes the investigation around a specific outcome rather than reading the entire codebase aimlessly.

## 3. Use Change History to Find Risky Areas

Git history shows where code has changed and which files tend to change together. Useful commands include:

~~~bash
# View files frequently appearing in recent commits under the course area.
git log --since="90 days ago" --name-only --pretty=format: -- src/course

# View the change history of a single file.
git log --follow --stat -- src/course/course-service.ts

# See who and which commit modified a block of code.
git blame -L 20,90 -- src/course/course-service.ts

# Find places that may be modifying course status.
rg -n "publish|published|status" src
~~~

Interpreting the results:

- **Change frequency:** a file that changes often may represent a rapidly evolving business area.
- **Co-change:** multiple files that frequently change together in the same commit may belong to the same capability or be coupled.
- **Hotspot:** a file with both high churn and high complexity is usually worth investigating closely.
- **Ownership:** multiple teams editing the same area may indicate unclear boundaries or overlapping responsibilities.

Do not conclude that a file with many commits is necessarily poorly designed. That file may be a reasonable focal point for an actively growing capability. Cross-reference history against commit intent, product requirements, bugs, and dependency structure.

## 4. Trace the Runtime Flow

The runtime flow shows which components an operation actually calls during execution. Use breakpoints, a debugger, structured logs, or distributed traces to verify; method names and import graphs alone are not enough to know which code branches execute in production.

Example course publishing flow:

~~~mermaid
sequenceDiagram
  actor Admin
  participant HTTP as CourseController
  participant Svc as CourseService
  participant DB as CourseRepository
  participant Audit as AuditWriter
  participant Bus as EventPublisher
  Admin->>HTTP: POST /courses/CLEAN-101/publish
  HTTP->>Svc: publish(courseId, actor)
  Svc->>DB: findById(courseId)
  DB-->>Svc: Course
  Svc->>Svc: check status
  Svc->>DB: save(status = published)
  Svc->>Audit: append audit record
  Svc->>Bus: publish CoursePublished
  Svc-->>HTTP: result
  HTTP-->>Admin: HTTP response
~~~

During investigation, clearly record:

- Error branches: not found, insufficient permissions, invalid status.
- Side effects: email, audit, cache invalidation, events, files, or search index.
- Ordering and atomicity: which steps are inside the transaction, and which run after commit?
- Retries and timeouts: can the request be retried after a client timeout?
- Data sources: where do the actor, tenant, timestamp, and state come from?

In particular, distinguish "method called" from "side effect completed". An event publish call may only enqueue a message; a consumer updates the catalog later. This distinction is critical when designing characterization tests and rollback strategies.

## 5. Draw the Source Dependency Graph

Runtime flows and dependency graphs answer two different questions:

- Runtime flow: which components does a request or job call at runtime?
- Dependency graph: which file/module imports, references, or has a compile-time dependency on which module?

Example:

~~~mermaid
flowchart TB
  Controller["CourseController"] --> Service["CourseService"]
  Service --> Entity["Course"]
  Service --> RepoPort["CourseRepository interface"]
  Sql["SqlCourseRepository"] --> RepoPort
  Service --> AuditPort["AuditWriter interface"]
  AuditAdapter["SqlAuditWriter"] --> AuditPort
  Root["Composition root"] --> Controller
  Root --> Service
  Root --> Sql
  Root --> AuditAdapter
~~~

The target graph for Clean Architecture shows the application depending on ports, while SQL adapters implement those ports. If `CourseService` directly imports `SqlCourseRepository`, the source dependency points outward.

Ways to investigate:

- IDE "Find Usages" to locate callers and implementations.
- Search imports with ripgrep or an AST analysis tool.
- Use `dependency-cruiser`, Madge, or an equivalent tool to generate a dependency graph.
- Enable rules to detect circular dependencies and invalid cross-layer imports.
- Check dynamic imports, service locators, and dependency injection configuration if static graphs do not show the full picture.

Example using `dependency-cruiser` installed in the project:

~~~bash
# Export the graph for viewing with Graphviz or a DOT viewer.
npx depcruise --output-type dot src > dependency-graph.dot

# Validate configured architectural rules.
npx depcruise --validate .dependency-cruiser.cjs src
~~~

Do not confuse fan-in/fan-out with quality. A module with high fan-in may be a widely used stable abstraction; a module with high fan-out may be a legitimate orchestrator. What matters is when a module knows too many details outside its responsibility or has too many callers that cannot easily change together.

## 6. Identify Pain Points With Evidence

Do not judge a module solely by line count. Combine multiple signals:

| Pain Point | Evidence to Gather | Risk |
| --- | --- | --- |
| Shotgun surgery | A small requirement repeatedly modifies many files across unrelated layers | High change cost and missed logic |
| Divergent logic | The same rule appears in multiple controllers/services | Inconsistent behavior |
| Dependency cycle | Module A imports B and B imports A | Hard to split, test, and replace |
| Fat controller/service | Business conditionals, SQL, HTTP, and side effects in the same class | Mixed responsibilities |
| Hidden side effect | A seemingly read-only method writes cache, emits events, or mutates data | Unpredictable tests and rollbacks |
| High coupling | Changing one module forces many consumers to change | Large blast radius |
| Low testability | Tests must boot a framework/database for a pure rule | Slow feedback, bugs slip through |
| Unclear ownership | Multiple teams edit the same logic with no clear contract owner | Conflicts and uncoordinated changes |

### 6.1. Distinguishing Hotspots From Real Pain Points

For example, if `CourseService` changed 25 times in 90 days:

- If 20 of those changes added course-related use cases and the service orchestrates them cleanly, high frequency may reflect appropriate ownership.
- If 20 of those changes modified the same publishing condition across multiple call paths, the rule may be scattered.
- If every change also required modifying controllers, ORM models, event handlers, and unrelated snapshot tests, coupling and boundaries need investigation.

Change count is only a signal to ask questions. Read commits and link them to requirements/incidents to confirm the root cause.

## 7. Map Pain Points for the Publish Course Example

After investigating a flow, capture the findings concisely:

| Observation | Hypothetical Evidence | Consequence | Next Investigation Step |
| --- | --- | --- | --- |
| Controller checks status itself | Two endpoints contain the same condition | Rules may diverge | Identify invariants belonging to `Course` |
| Service imports ORM model | Use case and query builder live in the same file | Hard to test business logic independently | Consider a repository port |
| Save and audit in separate transactions | Failure path writes audit after update committed | Audit history may be incomplete | Check outbox/transaction boundary |
| Many consumers import `CourseService` | High fan-in; changing service affects many modules | Refactoring has a large blast radius | Identify public contract to preserve |
| No tests for `closed` state | No evidence for the rejection branch | Refactoring can easily alter behavior | Write characterization tests |

These findings are illustrative. In a real system, each row must reference specific file paths, commits, traces, or tests. Never record "bad code" without evidence and impact.

## 8. Establish a Baseline and Characterization Tests

Before moving logic, capture current behavior at an observable boundary. A characterization test answers: "What does the system currently do with this input?" It may record less-than-ideal behavior, as long as consumers rely on it and an explicit decision is needed on whether to keep or change it.

For example, a legacy service might be called from a controller:

~~~ts
// src/legacy/publish-course.ts
type CourseStatus = "draft" | "published" | "closed";
type PublishResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" };

interface LegacyCourseStore {
  findById(id: string): Promise<{ id: string; status: CourseStatus } | null>;
  updateStatus(id: string, status: CourseStatus): Promise<void>;
}

export async function legacyPublishCourse(
  id: string,
  store: LegacyCourseStore,
): Promise<PublishResult> {
  const course = await store.findById(id);
  if (!course) return { kind: "not_found" };
  if (course.status !== "draft") return { kind: "invalid_state" };
  await store.updateStatus(id, "published");
  return { kind: "published" };
}
~~~

Tests capturing outputs and side effects:

~~~ts
// test/characterization/publish-course.test.ts
import { describe, expect, it, vi } from "vitest";
import { legacyPublishCourse } from "../../src/legacy/publish-course";

describe("legacy publish behavior", () => {
  it("publishes a draft course and writes the new status", async () => {
    const updateStatus = vi.fn(async () => {});
    const store = {
      async findById() {
        return { id: "CLEAN-101", status: "draft" as const };
      },
      updateStatus,
    };

    await expect(legacyPublishCourse("CLEAN-101", store))
      .resolves.toEqual({ kind: "published" });
    expect(updateStatus).toHaveBeenCalledWith("CLEAN-101", "published");
  });

  it("does not write when the course is already closed", async () => {
    const updateStatus = vi.fn(async () => {});
    const store = {
      async findById() {
        return { id: "CLEAN-101", status: "closed" as const };
      },
      updateStatus,
    };

    await expect(legacyPublishCourse("CLEAN-101", store))
      .resolves.toEqual({ kind: "invalid_state" });
    expect(updateStatus).not.toHaveBeenCalled();
  });

  it("returns not_found without writing when the course is missing", async () => {
    const updateStatus = vi.fn(async () => {});
    const store = {
      async findById() { return null; },
      updateStatus,
    };

    await expect(legacyPublishCourse("MISSING", store))
      .resolves.toEqual({ kind: "not_found" });
    expect(updateStatus).not.toHaveBeenCalled();
  });
});
~~~

This is a simplified example of a legacy seam; in a real project, prefer calling existing entry points rather than rewriting an implementation just to test it. If tests are written after refactoring, they are no longer independent evidence of pre-change behavior.

A baseline should include:

- Business outcomes and error codes/HTTP statuses observed by consumers.
- Side effects: database writes, audit logs, events, emails, cache invalidation.
- Dependency call counts if that is an important characteristic.
- Latency/error rate for problematic flows, if operational metrics exist.
- Unclear or untested behaviors recorded as open questions to verify.

## 9. Choose a Refactoring Slice With Controlled Risk

After investigation, prioritize a small change that has:

- Identifiable rules or responsibilities.
- Known entry points and consumers.
- Tests able to lock behavior before editing.
- Controllable scope of side effects.
- Clear improvement value, such as removing duplicate conditionals or separating SQL from the use case.

Example roadmap for `PublishCourse`:

1. Add characterization tests for `draft`, `closed`, and `not found`.
2. Move the status check into `Course.publish()`.
3. Move orchestration into the `PublishCourse` use case.
4. Define the `CourseRepository` port in application.
5. Wrap existing persistence with an adapter implementing the port.
6. Wire the use case and adapter at the composition root.
7. Switch one controller to call the use case; preserve the response contract.
8. Remove legacy logic only after all callers have migrated.
9. Run regression, integration, and architecture tests; monitor the flow after deployment.

There is no need to change the database or split microservices in the same step if the current goal is solely to extract domain behavior. Each step should be independently reviewable, testable, and rollback-capable.

## 10. Assess Blast Radius and Priority

A module with many consumers or sitting on the path of multiple workflows must be changed cautiously. You can rank qualitatively:

| Factor | Question |
| --- | --- |
| Change frequency | Is this area modified frequently? |
| Dependency scope | How many modules/callers are affected? |
| Business criticality | Do bugs here affect money, permissions, data, or key user experience? |
| Test coverage | Do tests protect the critical branches? |
| Uncertainty | Are there unknown side effects or consumers? |

You can score each factor from 1–5 to guide discussion, but do not treat the total score as an objective metric. An infrequently changed operation involving admin permissions or sensitive data may still warrant high priority.

When blast radius is large or uncertainty is high, first add observability, tests, and contracts. Do not start with a sweeping structural rewrite.

## 11. Common Mistakes During Investigation

| Mistake | Why It Is Dangerous | How to Avoid |
| --- | --- | --- |
| Only reading the longest file | Misses entry points and real consumers | Start from a business flow |
| Looking only at Git churn | Confuses actively developed areas with bad design | Cross-reference commits, bugs, and dependencies |
| Drawing only a runtime sequence | Misses import cycles and compile-time coupling | Inspect both call paths and the dependency graph |
| Drawing only an import graph | Misses events, retries, queues, and runtime side effects | Use traces/debugger and inspect handlers |
| Refactoring before writing tests | Cannot tell which behaviors changed | Write characterization tests first |
| Splitting files by intuition | Creates extra abstractions without reducing coupling | Tie every change to an evidenced pain point |
| Changing multiple boundaries at once | Hard to isolate the root cause of failures | Pick one slice, verify, then proceed |
| Ignoring rarely used callers | Can break CLIs, workers, or legacy integrations | Find usages and audit non-HTTP consumers |

## 12. Investigation Profile and Checklist

Before starting a refactoring, write a short profile:

| Item | Required Content |
| --- | --- |
| Change scenario | Specific requirement or bug |
| Entry points | HTTP, queue, CLI, scheduler, or other consumers |
| Runtime path | Steps and dependencies invoked |
| Static dependencies | Import graph, cycles, notable fan-in/fan-out |
| Business rules | Where invariants and policies currently reside |
| Side effects | Database, audit, events, email, cache, external APIs |
| Pain points | Evidence, consequences, and related files/modules |
| Baseline | Tests, outcomes, metrics, and behaviors to preserve |
| Candidate seam | Proposed port, entity, use case, or adapter |
| Risk/rollback | Affected consumers and how to revert |

### Review Checklist

- Has a concrete business change been selected?
- Have entry points and all important callers been identified?
- Have runtime flows been distinguished from the source dependency graph?
- Have change history and co-change been inspected rather than only line counts?
- Have domain rules, I/O, and side effects been identified?
- Has current behavior been recorded with tests or equivalent evidence?
- Have blast radius and unknowns been assessed?
- Is the proposed slice small, testable, and rollback-capable?
- Can you explain which pain point each change addresses?

## 13. Practice Exercises

**Scenario A — Frequently changing service:** `CourseService` appears in many commits and is called by many modules. Identify what additional evidence is needed before deciding to split the service.

**Scenario B — Short controller but complex workflow:** The controller calls only one method, yet traces show that method writes to the database, sends email, and emits an event. Which dependencies and failure modes must be investigated?

**Scenario C — Refactoring PublishCourse:** List the characterization tests, runtime steps, source dependencies, and side effects to verify before moving publishing rules into the entity.

**Hints:** (A) check co-change, callers, commit intent, duplicate rules, dependency graph, and testability; (B) inspect transactions, retries, idempotency, side-effect ordering, and failure per dependency; (C) test draft/closed/not found, identify controller/service/repository/event/audit, and only then select a seam.

## 14. Conclusion

Investigating change flows, dependency graphs, and pain points ensures refactoring starts from evidence. Runtime flows show where an action actually executes; dependency graphs show which modules know about which modules; Git history and tests show which areas change often and which behaviors must be protected.

Record side effects, callers, blast radius, and baseline before editing. A good refactoring slice has a clear goal, is testable, changes few boundaries, and can be rolled back. This approach moves domain rules, use cases, ports, and adapters to their proper responsibilities while keeping the system working through small steps.
