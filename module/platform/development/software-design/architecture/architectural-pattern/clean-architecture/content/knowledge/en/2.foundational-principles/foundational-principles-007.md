# Architectural Principle of Expressing Business Intent Through Names and Code Structure

## 1. Architecture Should Tell Readers What the System Does

When opening a project for the first time, readers usually look at folder, package, module, class, and use case names before reading individual implementation lines. Those names form the first map of the system. If the map shows only entries like `controllers`, `services`, `repositories`, `utils`, and `helpers`, readers learn that the project uses a technical organization style, yet still do not know what problem the product solves.

A good architecture should express **business intent**: the capabilities the system provides, the rules it protects, and the workflows users carry out. For a learning platform, readers should recognize concepts such as courses, course enrollment, course publishing, progress tracking, and certificate issuance. Details like Express, PostgreSQL, ORM, or UI libraries can appear in appropriate areas, but should not become the primary identity of the system's structure.

This principle is often expressed as **"architecture should scream use cases"**. Looking at the code structure, one should be able to tell whom the application serves and what goals it accomplishes, rather than only which framework was chosen.

Within Clean Architecture, this principle complements the Dependency Rule:

- **Names** indicate what a component exists to perform or protect.
- **Code structure** shows where business capabilities are grouped and separated.
- **Dependency boundaries** shield business intent from technical details.

The goal of this lesson is to learn how to name and organize code so the architecture is self-explanatory while preserving boundaries, adapters, the composition root, and independent testability.

## 2. Distinguishing Intent-Expressing Names from Mechanism-Describing Names

A good name answers the question "what does this component do in the business?". A mechanism-describing name mostly answers "which technology or technical category does this component belong to?".

| Mechanism-oriented name | Intent-expressing name | What more can readers understand? |
| --- | --- | --- |
| `DataService` | `PublishCourse` | The course publishing workflow is an application capability. |
| `ProcessManager` | `ApproveEnrollment` | The system has an action to approve a course enrollment. |
| `RepositoryImpl` | `PostgresEnrollmentStore` | This is a PostgreSQL implementation for storing enrollments. |
| `CommonController` | `CourseEnrollmentController` | The controller receives requests related to course enrollment. |
| `validate()` | `ensureCourseCanBePublished()` | The validation condition is tied to a specific policy. |
| `updateStatus()` | `closeEnrollment()` | The business action and state transition meaning are stated explicitly. |

Not every technical name is bad. `HttpController`, `PostgresCourseRepository`, or `JsonCoursePresenter` are useful names in adapters because they indicate specific integration mechanisms. Trouble arises when technical names dominate the entire map and obscure business capabilities.

A simple rule of thumb:

- For **entities, policies, and use cases**, prefer domain terminology and verbs describing goals.
- For **ports**, name after what the inner area needs, such as `CourseCatalog` or `EnrollmentStore`.
- For **adapters**, combine the technology and the contract it implements, such as `PostgresEnrollmentStore`.
- For the **composition root**, name after its role of initializing and wiring the application, such as `ApplicationBootstrap` or `CompositionRoot`.

### Use the Domain's Ubiquitous Language

Names should reflect how users and domain experts refer to things and actions. If the product distinguishes "enrollment request", "enrollment", and "enrollment approval", source code should preserve those distinctions when they carry different meanings.

For example:

- `EnrollStudentInCourse`: a learner submits an enrollment request.
- `ApproveEnrollment`: an authorized person approves a pending enrollment.
- `CancelEnrollment`: cancel a created enrollment.
- `PublishCourse`: transition a prepared course to published status.

If all of them are called `updateCourseData`, each action's distinct meaning and rules become hard to spot. Conversely, do not invent new terms in code when the team already has clear business vocabulary. Consistent naming improves communication among developers, testers, product designers, and domain experts.

## 3. Folder Structure Should Reflect Product Capabilities

There are multiple valid ways to organize code. A common approach splits the whole application into technical layers:

~~~text
src/
  controllers/
  services/
  repositories/
  models/
  validators/
  utils/
~~~

This approach can work for small applications. However, as the system grows, finding all code related to a capability like course enrollment forces readers to traverse many folders and guess which files work together. Folder names do not express the system's goals.

Another option is grouping by **business capability or feature**, then expressing boundaries inside each group:

~~~text
src/
  course-enrollment/
    domain/
      enrollment.ts
      enrollment-policy.ts
    application/
      enroll-student-in-course.ts
      ports/
        course-catalog.ts
        enrollment-store.ts
    adapters/
      http/
        course-enrollment-controller.ts
      persistence/
        postgres-course-catalog.ts
        postgres-enrollment-store.ts
    tests/
      enroll-student-in-course.test.ts

  course-publishing/
    domain/
      publication-policy.ts
    application/
      publish-course.ts
    adapters/
      http/
      persistence/

  bootstrap/
    composition-root.ts
~~~

In this structure, `course-enrollment` and `course-publishing` announce product capabilities. The `domain`, `application`, and `adapters` directories further clarify architectural roles. Readers can find the entry point of a workflow and trace boundaries from there.

This is one organizational example, not a mandatory rule of Clean Architecture. Projects can choose packaging by feature, by use case, by layer, or a hybrid. What matters is:

1. Group code by a business reason or a meaningful boundary.
2. Do not let structure force hunting across the whole project for a small change.
3. Keep dependencies pointing from adapters/frameworks inward to contracts and policies.
4. Do not add extra folder layers just to make a diagram look like an architectural pattern.

### Code Structure Does Not Automatically Guarantee Architecture

Placing a class in `domain/` does not make it a domain model. If that class imports an ORM, sends HTTP requests, or reads environment variables, it still depends on technical details. Likewise, a file named `IEnrollmentRepository` placed in `infrastructure/` and imported by a use case still creates an outward dependency.

Check three pieces of evidence together:

- **Name:** what responsibility does the component claim?
- **Contents:** what responsibility does it actually execute?
- **Imports/dependencies:** which components does it know and depend on?

Only when all three align does structure truly convey architectural intent.

## 4. Naming Each Component in Clean Architecture

Each area should use names suited to its role. Names need not be verbose, yet must be specific enough that readers do not have to open a file just to guess its responsibility.

| Component | Should express | Examples |
| --- | --- | --- |
| Entity / Value Object | Domain nouns and invariants | `Course`, `Enrollment`, `Money`, `CourseSchedule` |
| Domain Policy / Domain Service | Business rules or decision logic | `EnrollmentEligibilityPolicy`, `CoursePublicationPolicy` |
| Use Case | Application action or goal | `EnrollStudentInCourse`, `PublishCourse`, `RecordLearningProgress` |
| Input / Output Model | Use case input/output data | `EnrollStudentInput`, `EnrollmentResult` |
| Port | Need the use case requires from outside | `CourseCatalog`, `EnrollmentStore`, `NotificationSender` |
| Inbound Adapter | Channel bringing requests into application | `CourseEnrollmentController`, `EnrollmentCommandHandler` |
| Outbound Adapter | Technology implementing a port | `PostgresEnrollmentStore`, `SmtpNotificationSender` |
| Presenter | How results are formatted for a channel | `EnrollmentJsonPresenter`, `EnrollmentAdminPresenter` |
| Composition Root | Where dependencies are instantiated and wired | `CompositionRoot`, `ApplicationBootstrap` |

Some naming guidelines:

- Use cases commonly use **verb + business object** to state the action clearly.
- Entities are typically domain nouns, without a `Model` suffix unless needed to distinguish from another data type.
- Ports describe the needed capability without necessarily revealing technology. `EnrollmentStore` expresses the need to store enrollments; `PostgresEnrollmentStore` expresses how it is carried out.
- Adapter names may state the technology explicitly because adapters live at the edge and are allowed to depend on those details.
- Avoid generic names like `Manager`, `Helper`, `Processor`, `Handler` without an accompanying business noun or specific role. Those words are not wrong in every situation, yet often say too little about responsibility.

## 5. Example: Names Revealing Use Case Intent

Suppose a learning platform allows learners to enroll in courses. Reading the code, we want to understand:

1. A learner requests to enroll in a course.
2. The application looks up the course and checks enrollment policy.
3. The application persists the outcome through a port.
4. The HTTP controller and database adapter merely translate data at the boundary.

### Vague Names Obscuring Business Logic

~~~typescript
class DataService {
  constructor(
    private readonly repository: any,
    private readonly validator: any
  ) {}

  async process(data: any) {
    const valid = await this.validator.check(data);
    if (!valid) return false;
    await this.repository.save(data);
    return true;
  }
}
~~~

Reading this snippet, it is impossible to tell what data is processed, what the business goal is, or which policy the validity check represents. `repository` and `validator` reveal nothing about the contract being upheld.

### Names Stating Goal and Boundaries Clearly

~~~typescript
// application/enroll-student-in-course.ts
export type EnrollStudentInput = {
  studentId: string;
  courseId: string;
};

export type EnrollmentResult =
  | { status: "enrolled"; enrollmentId: string }
  | { status: "already-enrolled"; enrollmentId: string };

export interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  createIfAbsent(
    enrollment: Enrollment
  ): Promise<EnrollmentResult>;
}

export class EnrollStudentInCourse {
  constructor(
    private readonly courseCatalog: CourseCatalog,
    private readonly enrollmentStore: EnrollmentStore
  ) {}

  async execute(input: EnrollStudentInput): Promise<EnrollmentResult> {
    const course = await this.courseCatalog.findById(input.courseId);
    if (!course) {
      throw new CourseNotFound(input.courseId);
    }

    course.ensureEnrollmentIsOpen();

    const enrollment = Enrollment.start({
      studentId: input.studentId,
      courseId: course.id
    });

    return this.enrollmentStore.createIfAbsent(enrollment);
  }
}
~~~

The snippet assumes `Course`, `Enrollment`, and `CourseNotFound` are domain types defined inside. Notably, the names clearly state the goal and the use case's needs: `CourseCatalog` to look up the course, `EnrollmentStore` to persist the enrollment. No framework or database names appear in the contract.

Outer adapters can carry concrete names:

~~~typescript
// adapters/persistence/postgres-enrollment-store.ts
export class PostgresEnrollmentStore implements EnrollmentStore {
  constructor(private readonly database: SqlDatabase) {}

  async createIfAbsent(
    enrollment: Enrollment
  ): Promise<EnrollmentResult> {
    // Convert Enrollment to SQL statements and map the result.
    // Transaction/unique constraint details belong to the adapter.
    return this.insertEnrollmentAtomically(enrollment);
  }
}
~~~

The name `PostgresEnrollmentStore` clearly states this is the storage mechanism; `EnrollmentStore` states the use case's need. The adapter depends on the port and implements it. The use case does not need to know the adapter's name.

### Good Names Help Tests Express Intent Too

Test names should describe observable behavior, conditions, and outcomes:

~~~typescript
describe("EnrollStudentInCourse", () => {
  it("rejects enrollment when the course is closed", async () => {
    // ...
  });

  it("returns already-enrolled when the student has enrolled before", async () => {
    // ...
  });

  it("creates an enrollment for an eligible student", async () => {
    // ...
  });
});
~~~

When tests have concrete names, the test suite also becomes a behavioral specification of the application. Readers can grasp key policies without starting from the implementation.

## 6. Boundaries Give Structure Meaning

Names and folders are only the visible surface. For business intent to truly be protected, each boundary needs a clear contract.

For example, the course enrollment use case needs two capabilities:

- Look up course information by ID.
- Create an enrollment if it does not yet exist.

Those are the **ports** owned or defined by the use case in the application area. A PostgreSQL adapter, a remote catalog service adapter, or an in-memory test implementation can all implement the corresponding contract.

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Inbound Adapter"]
    UC["EnrollStudentInCourse<br/>Use Case"]
    C["CourseCatalog<br/>Port"]
    S["EnrollmentStore<br/>Port"]
    PG1["PostgresCourseCatalog<br/>Adapter"]
    PG2["PostgresEnrollmentStore<br/>Adapter"]
    DB[("Database")]

    HTTP -->|"calls execute(input)"| UC
    UC --> C
    UC --> S
    PG1 -.->|"implements"| C
    PG2 -.->|"implements"| S
    PG1 --> DB
    PG2 --> DB
~~~

The diagram shows the use case expressed in application language, while adapters bear technology names. When switching from HTTP to CLI, a new inbound adapter can be added. When swapping databases, outbound adapters and wiring can be changed. The use case name stays the same as long as the business goal does not change.

### Control Flow and Dependency Direction

A package name cannot substitute for checking dependencies. At runtime, the controller calls the use case, the use case calls ports, and adapters execute database operations. Yet in source code, the use case knows only ports; adapters know ports to implement them. Source dependencies still point inward.

The composition root sits in the outer area and may import use cases, controllers, adapters, and configuration to construct the object graph. The name `CompositionRoot` or `ApplicationBootstrap` marks where components are connected; it is not the place to put a rule like "closed courses reject enrollment".

## 7. Name for Business Change, Avoid Naming After Screens

A common mistake is structuring the application after current screens or endpoints:

~~~text
src/
  pages/
    enroll-course-page/
    course-detail-page/
  api/
    post-enrollment/
    get-course/
~~~

This organization may suit a frontend or a specific delivery layer. Yet if it becomes the primary structure of the entire system, enrollment policies can scatter across pages, endpoints, and services. A use case can often be triggered from multiple channels: web, mobile, CLI, background jobs, or partner APIs.

Prefer naming after application behaviors on the inside, then let each adapter represent its communication channel:

~~~text
course-enrollment/
  application/
    enroll-student-in-course.ts
  adapters/
    http/
      enroll-student-controller.ts
    cli/
      enroll-student-command.ts
    messaging/
      enrollment-request-handler.ts
~~~

Three adapters can invoke the same use case if they fulfill the same goal and follow the same contract. If one channel genuinely has its own policy, express that rule clearly in the appropriate model or use case instead of hiding it inside an endpoint name.

## 8. Misleading Naming and Organization Patterns

| Sign | Problem | How to improve |
| --- | --- | --- |
| `services/` holding dozens of `*Service` classes | Unclear which class is a use case, domain policy, or adapter. | Name after business actions/concepts; group by boundaries. |
| `utils/` holding fee calculation or enrollment rules | Important policies are treated like generic helper functions. | Move rules into clearly named domain policies or use cases. |
| `CommonRepository` with methods across multiple domains | One large abstraction bundles multiple reasons to change. | Split ports by the needs and ownership of each application area. |
| `IRepository` as the sole name for every contract | Impossible to tell which object or behavior the repository serves. | Use `EnrollmentStore`, `CourseCatalog`, or capability-specific names. |
| Framework-named top package like `NestApp/` wrapping all code | Structure makes the framework the center of architecture. | Keep framework in adapters/bootstrap; surface business capabilities at top level. |
| File named `domain.ts` holding unrelated domains | Filename does not help locate concepts or changes. | Split by meaningful entities, value objects, or policies. |
| Use case named `SaveCourse` when the behavior is publishing a course | "Save" describes a persistence action, not the publishing policy. | Name it `PublishCourse`; the adapter handles how state is saved. |
| Creating an interface for every class with no boundary | Adds indirection without meaningful substitutability or testability. | Create ports where there is an external need, variation point, or boundary to control. |

A name does not need to be as long as possible. It must be specific enough to distinguish responsibilities while staying concise and consistent with the team's language.

## 9. Process for Improving an Existing Structure

You do not need to rename the whole project at once. You can improve one business capability at a time using these steps:

### Step 1 — Start from User Goals

List what users or the system must accomplish: enroll in a course, publish a course, record progress, complete a lesson, issue a certificate. Each goal is a candidate for locating a use case and its related code group.

### Step 2 — Identify Business Terminology

Consult domain-knowledgeable people to confirm concept and action names. Distinguish similar-sounding words that carry different rules. Record brief definitions so each package does not invent its own terminology.

### Step 3 — Trace the Code Fulfilling That Goal

Find the controllers, services, queries, models, and tests involved. Do not rely solely on filenames: inspect actual behavior, input/output data, and imported dependencies.

### Step 4 — Rename Around Responsibilities

Replace overly generic names with names describing business meaning or specific roles. For instance, `EnrollmentService.process()` might be extracted into `EnrollStudentInCourse.execute()`, while database queries move into a `PostgresEnrollmentStore` adapter.

### Step 5 — Clarify Boundaries and Dependency Direction

Identify which external capabilities the use case needs. Define ports with plain inputs/outputs; move database, HTTP, queue, or framework-dependent implementations to adapters. Place the composition root in the outer ring to wire implementations.

### Step 6 — Reorganize by Feature or Use Case

Group components sharing the same reason to change and help readers trace an action from entry point to policy. Avoid moving files en masse before understanding dependencies; work in small batches for easier review.

### Step 7 — Verify with Tests and Imports

Run unit tests for entities/use cases with fake dependencies. Check integration tests for adapters. If the project uses architecture checks, add import rules so domain does not depend on adapters/frameworks and application does not depend on infrastructure.

### Step 8 — Update Documentation and Examples

Module diagrams, onboarding guides, and code examples should use the same terminology as source code. Documentation saying `EnrollStudentInCourse` while the code still only has `DataService` erodes readers' trust in the architectural map.

## 10. Evaluating Whether a Structure Is Self-Explanatory

When reviewing a module or pull request, ask these questions:

| Question | Good sign |
| --- | --- |
| Looking at top-level package names, are business capabilities recognizable? | Names like `course-enrollment`, `course-publishing`, `learning-progress`. |
| Can the starting point of a user action be found easily? | A goal-named use case with clear input/output. |
| Do entities and policies express domain rules? | Names reflect concepts; methods reflect behaviors and invariants. |
| Do ports clearly state inner needs? | Capability-based names, technology-independent. |
| Do adapters reveal integration details in the right place? | Names and contents identify HTTP, PostgreSQL, SMTP, queue, etc. |
| Can delivery channels or storage be swapped without changing policies? | Add/swap adapters and composition root; use cases import no frameworks. |
| Do tests describe business behavior? | Test names state conditions and observable outcomes. |
| Does the structure avoid unnecessary layers or abstractions? | Every boundary addresses a concrete reason to change or testing need. |

Not every project needs identical folder names. Evaluate whether readers can understand intent, responsibilities, and dependency direction from the actual structure.

## 11. Self-Check Exercises

**Question 1.** A top-level package is named `postgres/` and holds all controllers, use cases, entities, and queries. What is that structure communicating?

**Hint:** It places storage technology at the center while making it hard for readers to identify business capabilities. Organize so business capabilities and boundaries appear clearly at top levels, with PostgreSQL inside adapters.

**Question 2.** How do `EnrollmentStore` and `PostgresEnrollmentStore` differ in meaning?

**Hint:** The first describes the port/capability the application needs; the second describes a concrete adapter using PostgreSQL to implement that capability.

**Question 3.** Is renaming `services/` to `use-cases/` enough to make a system compliant with Clean Architecture?

**Hint:** No. Check contents and dependencies. If use cases still import ORM, router, or adapters, dependency direction is still wrong.

**Question 4.** Why does `PublishCourse` usually convey intent better than `SaveCourse` when users request publishing a course?

**Hint:** Publishing is the business goal, potentially involving eligibility checks and state transitions. Saving is merely a technical operation that may occur during that process.

**Question 5.** Should you create an interface for every class for easy substitution?

**Hint:** No. Create abstractions at boundaries with clear change, testing, or dependency-inversion needs. Interfaces without a reason to exist increase indirection and maintenance cost.

## 12. Key Takeaways

Architecture should help readers recognize **what the product does and why components exist**. Entity, policy, and use case names should reflect business language; top-level structure should showcase product capabilities; ports describe inner needs; adapters state external integration mechanisms clearly. When names, structure, and dependency direction express the same intent, the codebase becomes a reliable map for evolving and changing the system.