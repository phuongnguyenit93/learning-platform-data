# Checking Whether Code Structure Expresses Business Goals and Language

## 1. Good Architecture Must Help Readers Recognize What the System Does

Clean Architecture helps separate business policies from UI, databases, and frameworks. However, having the right dependency direction alone is not enough to prove that the code structure reflects product goals. A codebase can have all the folders for entities, use-cases, repositories, and controllers and still make it hard to answer:

- What business capabilities does the system support?
- What actions can learners, instructors, or administrators perform?
- Where do rules for enrollment, course publishing, or progress tracking live?
- Which modules will a business change impact?

An architecture review needs to check traceability from business goals and terminology to use cases, domain models, boundaries, adapters, and tests. Readers should understand a module's purpose from its name and responsibilities, rather than having to trace through a series of generic classes like Manager, Processor, Helper, or DataService.

In this lesson, the examples come from a learning platform. The illustrative capabilities include course management, course publishing, learner enrollment, and progress tracking. This is a design example for practicing reviews, not an assumption about the structure of a specific product.

### Learning Objectives

After this lesson, learners can:

1. Trace product goals to capabilities, use cases, and domain concepts.
2. Evaluate whether module/class/method names use the proper business language.
3. Detect technical structures that obscure product capabilities or mix multiple capabilities.
4. Check domain ownership, boundaries, and dependency direction.
5. Use tests and dependency rules to verify the parts that can be automated.
6. Provide review findings with concrete evidence, impact, and actionable remediation steps.

## 2. Start from Agreed Goals and Terminology

Before reviewing folders or classes, read the product requirements and build a small glossary. The glossary clarifies which terms carry specific business meaning, who uses them, and what related concepts exist.

Example:

| Term | Meaning in the Domain | Avoid Using Arbitrarily as a Substitute |
| --- | --- | --- |
| Course | A course with content, status, and publishing conditions | Product, Item |
| Learner | A student participating in a course | User when role distinction is needed |
| Instructor | A person creating/managing course content | Admin |
| Enrollment | The enrollment relationship of a learner in a course | Registration if the two terms are used interchangeably |
| Prerequisite | A prior study condition required before enrolling | Generic Requirement |
| Learning Progress | Completion progress of learning content | Status if not specifying which status |
| Publish Course | The action of transitioning a course to an enrollable state | Update Course |

A glossary is not a list of English words to force into code. It is an agreement on meaning. If the business uses "enrollment" (ghi danh), the code should use `Enrollment`; do not create `Registration` for the same concept unless they genuinely mean different things.

A term needs to be defined well enough to distinguish it from near-synonyms. For example, `Course.status = published` describes the course state; `Enrollment.status = active` describes the enrollment state. Sharing a single `Status` enum for both easily blurs meaning and creates invalid states.

## 3. Trace from Goals to Code Structure

Review along the chain:

1. **Business goal:** the outcome the product or actor needs to achieve.
2. **Capability:** the business capability the system provides.
3. **Use case:** a concrete action of an actor or workflow.
4. **Domain concept/policy:** entities, value objects, and rules protecting behavior.
5. **Boundary/port:** what the use case needs or the result it must return.
6. **Adapter:** HTTP, database, queue, or external service implementing communication.
7. **Tests:** evidence that behavior and dependency boundaries are preserved.

Example traceability table:

| Business Goal | Capability | Use Case | Domain Concept | Boundary |
| --- | --- | --- | --- | --- |
| Learners can study suitable courses | Enrollment | Enroll Learner | Learner, Course, Enrollment, Prerequisite | CourseCatalog, EnrollmentRepository |
| Instructors publish content onto the platform | Course Publishing | Publish Course | Course, PublicationPolicy | CourseRepository, AuditRecorder |
| Learners track their learning outcomes | Learning Progress | Record Lesson Completion | Lesson, LearningProgress | ProgressRepository |

If a goal cannot be traced to a use case, or a use case cannot be linked to any capability, question the scope and purpose of the code. It might be a necessary technical workflow; in that case, explain which capability it serves.

## 4. Do Module Names and Structure Express Capabilities?

A structure categorized solely by technology:

~~~text
src/
  controllers/
  services/
  managers/
  repositories/
  models/
  helpers/
~~~

does not tell you whether `CourseService` handles publishing, enrollment, or progress. As the number of features grows, classes related to the same change are scattered across multiple folders, and generic classes easily become dumping grounds for logic from multiple domains.

You can organize by capability while keeping internal boundaries intact:

~~~text
src/
  courses/
    domain/
      course.ts
      publication-policy.ts
    application/
      publish-course.ts
      ports/
        course-repository.ts
        audit-recorder.ts
    adapters/
      http/
      persistence/
    public/
      index.ts
  enrollments/
    domain/
      enrollment.ts
      prerequisite-policy.ts
    application/
      enroll-learner.ts
      ports/
        course-catalog.ts
        enrollment-repository.ts
    adapters/
      http/
      persistence/
    public/
      index.ts
  learning-progress/
    domain/
    application/
    adapters/
  bootstrap/
~~~

This is one organizational option, not a mandatory folder template. Simple features may not need every directory. What needs to be reviewed is:

- Does each module have a clear capability and ownership?
- Do the use cases within a module serve the same business goal?
- Are domain and application independent of frameworks and persistence?
- Do other features import private implementations of this module?
- Does the public API accurately express the capabilities the module intends to provide?

## 5. Comparing Generic Technical Names with Business Names

| Confusing Name | Intent-Revealing Name | Why It Is Clearer |
| --- | --- | --- |
| DataManager | EnrollmentRepository | Specifies which aggregate the data belongs to |
| ProcessRequest | EnrollLearner | States the action and actor |
| UpdateStatus | PublishCourse | States the specific business transition |
| Item | Course or Lesson | Distinguishes domain concepts |
| CheckService | PrerequisitePolicy | Names the rule being evaluated |
| CommonHelper | A function named by its behavior | Avoids grouping unrelated responsibilities |

Not every technical name needs to be converted into a business term. `SqlTransaction`, `HttpClient`, `Clock`, or `JsonSerializer` are appropriate names in the outer ring. Reviews should focus on names and abstractions in the domain, application, and public API, where business terminology carries the highest value.

Method names should express domain behavior or domain questions:

~~~ts
// Ambiguous: the reader must open the method to know the rule.
service.process(data);
course.updateStatus("published");

// Expresses business intent.
enrollLearner.execute({ learnerId, courseId });
course.publish();
prerequisitePolicy.evaluate(learner, course);
~~~

Avoid overly long names created by concatenating every condition into the method name. A good name is the shortest name that still preserves meaning within the glossary and module context.

## 6. Reviewing a Use Case in Business Language

Suppose the requirement is: "A learner is enrolled in a published course if they have completed the prerequisite courses and have not enrolled before."

The use case should express that goal:

~~~ts
// enrollments/application/ports/enrollment-ports.ts
import type { Enrollment } from "../../domain/enrollment";

export interface CourseCatalog {
  findPublishedById(courseId: string): Promise<{
    id: string;
    prerequisiteCourseIds: readonly string[];
  } | null>;
}

export interface LearningProgressReader {
  completedCourseIdsFor(learnerId: string): Promise<readonly string[]>;
}

export interface EnrollmentRepository {
  find(learnerId: string, courseId: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface EnrollmentIdGenerator {
  next(): string;
}
~~~

Policies and entities belong to the domain:

~~~ts
// enrollments/domain/prerequisite-policy.ts
export type PrerequisiteDecision =
  | { kind: "met" }
  | { kind: "not_met"; missingCourseIds: string[] };

export class PrerequisitePolicy {
  evaluate(input: {
    requiredCourseIds: readonly string[];
    completedCourseIds: readonly string[];
  }): PrerequisiteDecision {
    const completed = new Set(input.completedCourseIds);
    const missingCourseIds = input.requiredCourseIds.filter(
      id => !completed.has(id),
    );
    return missingCourseIds.length === 0
      ? { kind: "met" }
      : { kind: "not_met", missingCourseIds };
  }
}
~~~

~~~ts
// enrollments/domain/enrollment.ts
export class Enrollment {
  private constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
  ) {}

  static start(input: {
    id: string;
    learnerId: string;
    courseId: string;
  }): Enrollment {
    return new Enrollment(input.id, input.learnerId, input.courseId);
  }
}
~~~

The use case orchestrates the ports:

~~~ts
// enrollments/application/enroll-learner.ts
import { Enrollment } from "../domain/enrollment";
import type {
  CourseCatalog,
  EnrollmentIdGenerator,
  EnrollmentRepository,
  LearningProgressReader,
} from "./ports/enrollment-ports";
import type { PrerequisitePolicy } from "../domain/prerequisite-policy";

export type EnrollLearnerResult =
  | { kind: "enrolled"; enrollmentId: string }
  | { kind: "course_unavailable" }
  | { kind: "already_enrolled" }
  | { kind: "prerequisites_not_met"; missingCourseIds: string[] };

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly enrollments: EnrollmentRepository,
    private readonly prerequisites: PrerequisitePolicy,
    private readonly progress: LearningProgressReader,
    private readonly ids: EnrollmentIdGenerator,
  ) {}

  async execute(input: {
    learnerId: string;
    courseId: string;
  }): Promise<EnrollLearnerResult> {
    const course = await this.courses.findPublishedById(input.courseId);
    if (!course) return { kind: "course_unavailable" };

    const existing = await this.enrollments.find(
      input.learnerId,
      input.courseId,
    );
    if (existing) return { kind: "already_enrolled" };

    const completedCourseIds =
      await this.progress.completedCourseIdsFor(input.learnerId);
    const decision = this.prerequisites.evaluate({
      requiredCourseIds: course.prerequisiteCourseIds,
      completedCourseIds,
    });
    if (decision.kind === "not_met") {
      return {
        kind: "prerequisites_not_met",
        missingCourseIds: decision.missingCourseIds,
      };
    }

    const enrollment = Enrollment.start({
      id: this.ids.next(),
      learnerId: input.learnerId,
      courseId: input.courseId,
    });
    await this.enrollments.save(enrollment);
    return { kind: "enrolled", enrollmentId: enrollment.id };
  }
}
~~~

In a real system, `learnerId` must come from an authenticated identity; never trust a client-supplied ID if doing so would allow enrolling on someone else's behalf. The use case loads completion history via `LearningProgressReader`, while the policy only receives pure facts and evaluates the rule. Thus, the domain does not depend on the progress system, database, or API.

A good review will ask:

- Does `EnrollLearner` accurately reflect the action the business calls "enrollment"?
- Does `PrerequisitePolicy` genuinely own the prerequisite rule, or does it merely forward calls?
- Does `CourseCatalog` return only the minimum required data, or does it make the use case depend on an ORM model?
- Does `EnrollmentRepository` scope by learner/course and guard against duplicate enrollments in the database?
- Does the controller map the `prerequisites_not_met` result into an appropriate response without letting HTTP status codes leak into the application layer?

## 7. Checking Domain Concepts and Ownership

One sign that structure does not reflect the business is when the same rule is owned by multiple modules or when no module takes responsibility for it.

For example:

- `Course` owns the draft/published/archived states and the publish transition.
- `Enrollment` owns enrollment states such as active/completed/cancelled.
- `PrerequisitePolicy` evaluates prerequisite conditions.
- `LearningProgress` owns lesson or module completion rules.

Do not put every state into a `UserService` or `StatusManager`. Nor should you create a generic `Status` entity to represent unrelated state machines.

When two capabilities both need a rule, identify the domain owner. You can expose a stable abstraction or domain event for other capabilities to consume. Avoid importing another module's private entities or duplicating an invariant into two independent copies.

## 8. Reviewing Dependency Direction and Boundaries

Clear business names with wrong dependencies are still a Clean Architecture violation. For example, `EnrollLearner` importing `SqlEnrollmentRepository` causes the use case to know persistence details. Conversely, the adapter can implement the port defined by the application layer.

Desired dependency graph:

~~~mermaid
flowchart TB
  HTTP["HTTP Controller"] --> UC["EnrollLearner use case"]
  UC --> PORTS["CourseCatalog / EnrollmentRepository"]
  UC --> DOMAIN["PrerequisitePolicy / Enrollment"]
  SQL["SQL adapters"] --> PORTS
  ROOT["Composition root"] --> HTTP
  ROOT --> UC
  ROOT --> SQL
~~~

The review needs to confirm:

- Domain does not import application, adapters, frameworks, or databases.
- Application depends on domain and ports, not concrete adapters.
- Inbound adapters invoke use cases and do not implement domain policies themselves.
- Outbound adapters implement ports and map persistence data to domain/application types.
- The composition root is the place that knows concrete implementations.
- Other modules communicate through a public API or integration contract.

A structure with nice module names but a cross-layer import graph is not a real boundary. Use architecture tests to check dependency direction instead of relying solely on folder conventions.

## 9. Testing to Prove Goals and Structure Are Preserved

### 9.1. Domain Tests in Business Language

Example for the prerequisite policy:

~~~ts
import { describe, expect, it } from "vitest";
import { PrerequisitePolicy } from
  "../src/enrollments/domain/prerequisite-policy";

describe("PrerequisitePolicy", () => {
  const policy = new PrerequisitePolicy();

  it("allows when the learner has completed all prerequisites", () => {
    expect(policy.evaluate({
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION", "BASICS", "EXTRA"],
    })).toEqual({ kind: "met" });
  });

  it("returns the missing prerequisites", () => {
    expect(policy.evaluate({
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION"],
    })).toEqual({
      kind: "not_met",
      missingCourseIds: ["BASICS"],
    });
  });
});
~~~

Test names read like business rules. Reviewers can understand the policy without knowing any framework, database, or HTTP details.

### 9.2. Use Case Tests by Actor Goal

~~~ts
import { describe, expect, it, vi } from "vitest";
import { EnrollLearner } from
  "../src/enrollments/application/enroll-learner";

describe("EnrollLearner", () => {
  it("does not save enrollment when prerequisites are not met", async () => {
    const save = vi.fn(async () => {});
    const useCase = new EnrollLearner(
      {
        async findPublishedById() {
          return {
            id: "COURSE-201",
            prerequisiteCourseIds: ["FOUNDATION"],
          };
        },
      },
      {
        async find() { return null; },
        save,
      },
      {
        evaluate() {
          return {
            kind: "not_met" as const,
            missingCourseIds: ["FOUNDATION"],
          };
        },
      },
      { async completedCourseIdsFor() { return []; } },
      { next: () => "enrollment-1" },
    );

    await expect(useCase.execute({
      learnerId: "LEARNER-7",
      courseId: "COURSE-201",
    })).resolves.toEqual({
      kind: "prerequisites_not_met",
      missingCourseIds: ["FOUNDATION"],
    });

    expect(save).not.toHaveBeenCalled();
  });
});
~~~

This test confirms the outcome tied to the "enroll learner" goal and verifies nothing is saved when the policy rejects. Fakes replace the ports; the use case needs no database.

### 9.3. Architecture Tests Protecting Dependency Boundaries

Condensed `dependency-cruiser` rules example:

~~~js
// .dependency-cruiser.cjs
module.exports = {
  forbidden: [
    {
      name: "domain-must-not-depend-on-outer-layers",
      severity: "error",
      from: { path: "^src/.*/domain" },
      to: { path: "^src/.*/(application|adapters)" },
    },
    {
      name: "application-must-not-import-adapters",
      severity: "error",
      from: { path: "^src/.*/application" },
      to: { path: "^src/.*/adapters" },
    },
    {
      name: "domain-must-not-import-frameworks",
      severity: "error",
      from: { path: "^src/.*/domain" },
      to: {
        path: "^node_modules/(express|fastify|typeorm|sequelize)/",
      },
    },
  ],
};
~~~

Verification command:

~~~bash
npx depcruise --validate .dependency-cruiser.cjs src
~~~

In a monorepo, declare package boundaries or tags by feature/layer to forbid importing private entry points across features. Rule regexes need to be tuned to your repository structure and tested against actual resolution output before enabling in CI. Do not treat a condensed example as a policy ready to use verbatim for every project.

Architecture tests verify the dependency graph; they cannot automatically verify whether the name `EnrollLearner` matches how the business refers to it. That part requires a glossary, reviews with product/domain experts, and a traceability matrix.

## 10. Architecture Review Rubric

Use a rubric for structured discussion. You can score 0–2:

- **0:** not demonstrated or clear violation present.
- **1:** partially present but inconsistent or lacking evidence.
- **2:** clear, consistent, and supported by appropriate tests/evidence.

| Criterion | Review Question |
| --- | --- |
| Goal traceability | Does every major capability have an owning use case and module? |
| Ubiquitous language | Do domain/use case names follow the glossary without mixing concepts? |
| Domain ownership | Does every invariant have a clear owner without duplication? |
| Cohesion | Do modules group behaviors of the same capability with clear responsibilities? |
| Boundary clarity | Do ports and public APIs express stable needs/capabilities? |
| Dependency direction | Does the import graph point inward toward domain/application? |
| Replaceability | Can adapters be replaced without modifying business policies? |
| Test evidence | Are domain/use cases and dependency rules protected by tests? |

Scores only point to areas needing discussion, not an architectural certification. A low-scoring criterion should be accompanied by concrete examples: files, imports, duplicated rules, missing use cases, or failing tests.

## 11. Writing Actionable Review Findings

Avoid vague remarks like "needs cleaner code" or "this module doesn't follow Clean Architecture." A useful finding includes:

1. **Evidence:** specific files, symbols, dependencies, or tests.
2. **Business impact:** which goal or rule is hard to find, error-prone, or hard to change.
3. **Architecture impact:** which coupling, ownership, or dependency direction is affected.
4. **Recommendation:** small, verifiable change steps.

Example:

~~~text
Finding: Prerequisite rule is scattered

Evidence:
- CourseController checks prerequisites before enrolling.
- AdminEnrollmentService duplicates the condition but skips one prerequisite.

Business impact:
- The same learner can be enrolled through the admin flow while being rejected
  through the learner flow.

Architecture impact:
- A rule belonging to the enrollment domain resides in two inbound/application paths.

Recommendation:
- Move prerequisite evaluation into PrerequisitePolicy.
- Have both use cases invoke the policy through the same domain behavior.
- Add policy tests and use case tests for both entry points.
~~~

Prioritize findings by their impact on business goals, potential for data/permission errors, and scope of change. There is no need to refactor an entire module if a policy can be safely extracted in a small slice.

## 12. Architecture Review Process

1. **Confirm the goal:** select the capability or product change currently under evaluation.
2. **Align on vocabulary:** record domain terms, definitions, and easily confused words.
3. **Build traceability:** goal → capability → use case → domain concept → port/adapter → test.
4. **Inspect the structure:** check module names, ownership, public APIs, and policy placement.
5. **Inspect the dependency graph:** look for cross-layer imports, private feature imports, and cycles.
6. **Inspect behavior:** read domain/use case tests, contract/integration tests, and coverage of critical branches.
7. **Record findings:** include evidence, business impact, and recommendations.
8. **Choose next steps:** prioritize small, testable changes with measurable outcomes.

### Review Checklist

- Does the module structure reveal the product's core capabilities?
- Can readers locate use cases starting from business goals?
- Are entity, value object, policy, and use case names consistent with the glossary?
- Does each invariant have a clear domain owner?
- Does the application layer depend on ports while adapters sit in the outer ring?
- Do other features use public contracts rather than importing private files?
- Are controllers free of business policies?
- Are tests named after business behaviors and guarding rejection cases?
- Do review findings include evidence, business impact, and recommendations?

## 13. Applied Exercises

**Scenario A — UserService Module:** A module handles login, course enrollment, progress updates, and certificate issuance. Identify which capabilities are being bundled together, which glossary terms need clarification, and how to split ownership.

**Scenario B — Two Names for One Concept:** One part of the code uses `Registration` while another uses `Enrollment` for the same learner-course relationship. Assess the impact on APIs, events, and the database, and propose how to standardize without breaking existing consumers.

**Scenario C — Right Name, Wrong Boundary:** `EnrollLearner` has a clear business name but directly imports `SqlEnrollmentRepository`. Describe the finding and propose an appropriate port and wiring.

**Hints:** (A) separate identity, enrollment, learning progress, and certification by capability/ownership; (B) standardize the glossary and migrate contracts with versioning/deprecation; (C) define `EnrollmentRepository` in the application layer, have the SQL adapter implement the port, and let the composition root inject the implementation.

## 14. Conclusion

An architecture review must prove that code structure expresses business goals and language. Starting from a goal, readers must be able to trace down to the corresponding capability, use case, domain policy, port, adapter, and tests. Module names and public APIs should use agreed terminology; domain invariants need clear owners; the dependency graph must point inward.

Clean Architecture provides boundaries and the Dependency Rule to protect business policies. Reviewing with traceability, a glossary, dependency graphs, and test evidence helps determine whether those boundaries genuinely reflect how the product works or are merely technical folders. Every finding should include concrete evidence and actionable remediation steps so the architecture evolves alongside the product.
