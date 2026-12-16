# Reading and Checking Dependency Diagrams with Compliant and Violating Examples

## 1. Goal When Reading a Dependency Diagram

In Clean Architecture, the **Dependency Rule** specifies that source code in an inner layer may depend only on policies and abstractions in the same layer or further inward. Source code in an inner layer must not know names, data types, APIs, or implementation details of outer layers such as web UI, frameworks, ORMs, databases, and vendor services.

When reading a diagram, the most important question is: **what does the arrow represent?** A diagram may depict runtime calls, data flow, interface implementation relationships, or source-code import relationships. These relationships can point in different directions. The Dependency Rule applies directly to **source-code dependency direction**, so you cannot conclude an architecture is compliant merely by looking at the order of request-processing steps.

After this lesson, readers can:

- Identify the layer and boundary of each component on a diagram.
- Read arrows consistently, distinguishing source-code dependencies from runtime calls.
- Spot dependency edges pointing from an inner layer to an outer layer.
- Propose ways to invert dependencies using ports/interfaces and adapters.
- Cross-check diagrams against imports, packages, and actual instantiation in the repository.

## 2. Recap of Architectural Circles

One presentation of Clean Architecture divides the system into four regions. Names may vary across projects, yet the meaning of dependency direction remains the same.

| Region | Contents | Example |
| --- | --- | --- |
| **Entities** | Core business policies and highly stable invariants | `Course`, `Enrollment`, valid enrollment rules |
| **Use Cases** | Application workflows, business orchestration, and ports the workflows need | `EnrollStudent`, `EnrollmentRepository` |
| **Interface Adapters** | Data conversion between inner models and external UI or systems | Framework-neutral controllers, presenters, mappers |
| **Frameworks & Drivers** | Technologies and implementation details at the edges of the system | Express, Prisma, PostgreSQL driver, HTTP SDK |

The Dependency Rule can be summarized as follows:

```text
Frameworks & Drivers  ───────┐
Interface Adapters   ────────┼──> Use Cases ───> Entities
                             │
Source-code dependency arrows point inward.
```

The circles do not have to be four separate folders or four separate projects. A small application can organize by modules; a large system can split packages. What must be preserved is that **an inner module does not import an implementation module living on the outside**.

## 3. Arrow-Reading Convention

Throughout the diagrams in this lesson, the consistent convention is:

> `A → B` means component A's source code depends on, imports, references types from, or requires a contract provided by component B.

For example, `EnrollStudent → EnrollmentRepository` means the use case knows the `EnrollmentRepository` abstraction. If `PrismaEnrollmentRepository` implements that interface, we write `PrismaEnrollmentRepository → EnrollmentRepository`. Both depend on the inner contract; the use case does not need to know the concrete Prisma class.

Some UML or architecture diagrams use arrowheads under different conventions. When reading project documentation, look for a legend before drawing conclusions. Do not assume every arrow means "calls function".

### 3.1. Source-Code Dependency vs. Runtime Call Flow

Suppose a course enrollment request is handled via a controller, a use case, and a repository. At the source-code level:

- The controller depends on the use case.
- The use case depends on the `EnrollmentRepository` interface.
- The repository adapter depends on that interface in order to implement it.
- The adapter depends on an ORM library or driver to access data.

At runtime, calls can travel in another direction: the controller calls the use case; the use case invokes a method via an interface-typed reference; the actual executing object is the repository adapter passed in at startup. Polymorphism and dependency injection allow calls to reach the adapter without making the use case import the adapter.

```mermaid
sequenceDiagram
    participant Route as HTTP Route
    participant Controller as Controller Adapter
    participant UseCase as EnrollStudent
    participant Adapter as Injected Prisma Adapter
    Route->>Controller: handle(input)
    Controller->>UseCase: execute(input)
    UseCase->>Adapter: save(enrollment) via EnrollmentRepository
    Note over UseCase,Adapter: Use case knows only port type; runtime object is adapter
    Adapter-->>UseCase: save result
    UseCase-->>Controller: output
    Controller-->>Route: response data
```

The sequence diagram describes **runtime interaction flow**. It does not mean the use case imports `PrismaEnrollmentRepository`. To inspect the Dependency Rule, check a module/import diagram as well.

### 3.2. Type Imports Are Still Dependencies

In TypeScript, `import type` may be stripped from emitted JavaScript, yet the source code still must know the module defining that type. Thus, if Domain writes `import type { PrismaCourse } from "@prisma/client"`, it remains coupled to Prisma's data model in design and compilation. Switching to `import type` does not fix a wrong-way architectural dependency.

Similarly, annotations, decorators, generic constraints, base-class inheritance, package dependencies, dynamic imports, or class-name strings in DI config can all create coupling to outer layers. Check these forms of reference during reviews too, not only regular `import` statements.

## 4. Example of a Dependency Rule-Compliant Diagram

Consider enrolling a learner into a course. The use case needs to persist an enrollment. It declares the `EnrollmentRepository` port; an adapter using Prisma implements that port. An HTTP route receives the request, and the controller converts data into the use case's input. The composition root instantiates and wires concrete implementations.

In the following diagram, **every arrow is a source-code dependency** under this lesson's convention:

```mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers — outer layer"]
    ROOT["Composition Root"]
    ROUTE["Express Route"]
    EXPRESS["Express Framework"]
    DBADAPTER["Prisma Enrollment Adapter"]
    PRISMA["Prisma / Database Driver"]
  end
  subgraph ADAPTERS["Interface Adapters"]
    CONTROLLER["Enrollment Controller"]
  end
  subgraph APP["Use Cases"]
    UC["EnrollStudent"]
    PORT["EnrollmentRepository port"]
  end
  subgraph DOMAIN["Entities"]
    ENTITY["Enrollment"]
  end
  ROOT --> ROUTE
  ROOT --> DBADAPTER
  ROOT --> UC
  ROUTE --> EXPRESS
  ROUTE --> CONTROLLER
  CONTROLLER --> UC
  DBADAPTER --> PRISMA
  DBADAPTER --> PORT
  UC --> PORT
  UC --> ENTITY
  PORT --> ENTITY
```

Reading the diagram from concrete outer components inward:

1. `Express Route` knows Express and calls `Enrollment Controller`.
2. `Enrollment Controller` knows `EnrollStudent`'s input/output to convert data.
3. `EnrollStudent` knows `EnrollmentRepository` and `Enrollment`, yet does not know Prisma.
4. `Prisma Enrollment Adapter` knows Prisma to persist data, and knows the Application port to fulfill the contract accurately.
5. `Composition Root` knows concrete classes and decides which implementation to use. As the wiring point, it is permitted to reference multiple regions.

No arrow goes outward from `Entities` or `Use Cases` to `Frameworks & Drivers`. If Express or Prisma is replaced, the corresponding wiring and adapter can change without forcing edits to enrollment rules in the use case.

### 4.1. Cross-Checking with Source Code

The port is declared on the inside, in the application's language:

```ts
// application/enrollment-repository.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentRepository {
  save(enrollment: Enrollment): Promise<void>;
}
```

The use case receives only the port via constructor:

```ts
// application/enroll-student.ts
import type { Enrollment } from "../domain/enrollment";
import type { EnrollmentRepository } from "./enrollment-repository";

export class EnrollStudent {
  constructor(private readonly repository: EnrollmentRepository) {}

  async execute(input: { courseId: string; studentId: string }): Promise<Enrollment> {
    const enrollment: Enrollment = {
      courseId: input.courseId,
      studentId: input.studentId,
      enrolledAt: new Date(),
    };
    await this.repository.save(enrollment);
    return enrollment;
  }
}
```

The outer adapter implements the port and handles ORM details itself:

```ts
// adapters/prisma-enrollment-repository.ts
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../domain/enrollment";
import type { EnrollmentRepository } from "../application/enrollment-repository";

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async save(enrollment: Enrollment): Promise<void> {
    await this.prisma.enrollment.create({
      data: {
        courseId: enrollment.courseId,
        studentId: enrollment.studentId,
        enrolledAt: enrollment.enrolledAt,
      },
    });
  }
}
```

The code above illustrates import direction. In a real system, adapters often need mappers to convert Domain objects into persistence data, especially when the ORM schema differs from the entity structure. A `Clock` can also be passed via a port if the use case needs deterministic time for testing; the abbreviated example uses `new Date()` to stay focused on dependency direction.

## 5. Example of a Dependency Rule-Violating Diagram

A flawed design often emerges when a use case constructs a concrete repository itself or accepts framework data types directly:

```mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers"]
    PRISMA["Prisma Client"]
    EXPRESS["Express Request / Response"]
    SDK["External Student SDK"]
  end
  subgraph APP["Use Cases"]
    UC["EnrollStudent"]
  end
  subgraph DOMAIN["Entities"]
    ENTITY["Course / Enrollment"]
  end
  UC --> PRISMA
  UC --> EXPRESS
  UC --> SDK
  ENTITY --> PRISMA
```

The edges `EnrollStudent → Prisma Client`, `EnrollStudent → Express Request/Response`, `EnrollStudent → External Student SDK`, and `Course/Enrollment → Prisma Client` all point from inner layers to outer layers. These are Dependency Rule violations.

Problematic source-code example:

```ts
// application/enroll-student.ts — bad example
import { PrismaClient } from "@prisma/client";
import type { Request, Response } from "express";

export class EnrollStudent {
  async handle(req: Request, res: Response) {
    const prisma = new PrismaClient();
    const course = await prisma.course.findUnique({
      where: { id: req.body.courseId },
    });
    // Business rules and HTTP/ORM details are mixed in the same class.
    if (!course?.registrationOpen) {
      res.status(409).json({ code: "COURSE_CLOSED" });
      return;
    }
  }
}
```

This design leads to multiple consequences:

- Unit tests for the use case must build or mock Express and Prisma objects.
- Changing the ORM forces editing the business orchestration layer.
- Invoking the same business logic from a CLI or background job is harder because the use case demands `Request` and `Response`.
- Business rules are easily duplicated across controllers as more interfaces are added.
- Instantiating dependencies inside the use case makes managing connection lifecycles, transactions, and swapping implementations harder.

### 5.1. How to Fix

Turn what is needed into an abstraction owned by the inside, accept that abstraction via constructor, and let an outer adapter implement it. Separate converting the HTTP request into an input DTO from executing business logic. The use case does not need to know whether requests come from Express, a CLI, or a message queue.

```text
Wrong:
EnrollStudent ──> PrismaClient
EnrollStudent ──> Express Request

Right:
EnrollStudent ──> EnrollmentRepository (interface)
PrismaAdapter ──> EnrollmentRepository (implements)
ExpressRoute ──> EnrollmentController ──> EnrollStudent
```

Inverting dependencies does not mean dumping all interfaces into a generic `interfaces` folder. Place each port on the side that **needs the behavior**. If the use case needs to save enrollments, Application owns `EnrollmentRepository`; the adapter merely fulfills the contract.

## 6. How to Read an Unfamiliar Diagram

Follow the order below to avoid confusing names, call flows, and actual dependencies.

### Step 1: Find the Legend and Identify Diagram Type

Check whether the diagram depicts modules/imports, classes/interfaces, packages, sequences, or deployments. Find the meaning of arrowheads, solid/dashed lines, diamonds, and labels such as `uses`, `implements`, `calls`, `depends on`. If there is no legend, ask the author or explicitly state your assumptions before concluding.

### Step 2: Assign Each Component to a Layer

Read the responsibilities and kinds of data each component handles. A class named `Service` might be a use case, an adapter, or an infrastructure service; class names alone are insufficient to classify. Check whether it contains business rules, orchestration, data conversion, or external technology calls.

### Step 3: Follow Every Arrow from Source to Target

Under the `A → B` convention, ask:

- Does A import or reference B?
- Is B in the same region or deeper inside the architecture?
- Does A know B's specific data types or APIs?
- Is this a dependency on an abstraction or on a concrete implementation?

If A lies in Use Cases or Entities while B lies in Interface Adapters or Frameworks & Drivers, treat that edge as a violation until proven the arrow represents another relationship.

### Step 4: Check Indirect Edges and Wiring Points

A use case might not import Prisma directly yet import `DatabaseService`, where `DatabaseService` lives in an infrastructure package and exposes Prisma types. Dependencies still leak through facades or barrel exports. Trace data types, generics, parent classes, annotations, and package dependencies.

The composition root is allowed to know both abstractions and implementations to build the object graph. However, do not put business logic in the composition root; it only selects and wires components.

### Step 5: Cross-Check the Diagram Against the Repository

Documentation diagrams can go stale. Check source-code imports, `package.json` or package configuration files, DI configuration, and application startup points. If the diagram claims the use case depends only on an interface yet the code runs `new PrismaEnrollmentRepository()`, record the discrepancy and update either the design or the code.

## 7. Checklist and Verification Matrix

The matrix below can be used during architecture reviews:

| Source component | Dependency target | Assessment | Reason |
| --- | --- | --- | --- |
| Entity | Another Value Object/Entity | Usually valid | Same business policy region |
| Entity | Use Case | Violation | Domain knows the application orchestration layer |
| Entity | Prisma/ORM model | Violation | Business policy depends on persistence |
| Use Case | Entity | Valid | Application uses business models |
| Use Case | Repository port in Application | Valid | Depends on abstraction needed by the use case |
| Use Case | Concrete Prisma repository | Violation | Application depends on outer implementation |
| Use Case | Express Request/Response | Violation | Application depends on transport/framework |
| Adapter | Use Case port | Valid | Adapter implements inner contract |
| Adapter | ORM or HTTP SDK | Valid | Adapters are where technology details belong |
| Composition root | Use Case and implementations | Valid | This is where the object graph is wired |

Before signing off on a diagram, check each item below:

- [ ] Arrows are clearly defined as source-code dependencies or interaction flows.
- [ ] Entities do not reference frameworks, databases, transport, or SDKs.
- [ ] Use cases reference only entities, abstractions, and data types owned by the inside.
- [ ] Adapters depend on the ports they implement; use cases do not import concrete adapters.
- [ ] Data crossing boundaries does not expose ORM models, HTTP requests, or SDK responses to inner layers.
- [ ] The composition root is where implementations are chosen and dependencies wired.
- [ ] The diagram matches current imports, packages, and startup configuration in the codebase.

## 8. Tools That Help Detect Wrong-Way Dependencies

Reading diagrams by eye is necessary yet insufficient for large repositories. Import-graph analyzers or lint rules can automatically detect invalid edges. For example, a policy might require:

```text
domain       must not import application, adapters, bootstrap, or frameworks
application  may import domain; must not import adapters, bootstrap, ORM, or web frameworks
adapters     may import application/domain and infrastructure libraries
bootstrap    may import implementations to wire the system
```

Tools such as dependency-cruiser, ESLint boundaries, or equivalent rules can express policies by package path. Configuration names and syntax depend on the tool and repository layout; what matters is that the policy reflects the project's real boundaries.

Do not rely solely on tool output. An import can pass through a barrel file; a service can disguise SDK types; dynamic imports and string-configured class names may not appear in static graphs. Conversely, tests may intentionally import adapters for integration testing. Separate production code and test scopes when evaluating.

## 9. Diagram-Reading Exercise

Given the following source-code dependencies, assuming `EnrollmentRepository` is defined in Application, `Enrollment` belongs to Domain, and `PrismaEnrollmentRepository` sits in an outer layer:

```text
A. EnrollStudent          → Enrollment
B. EnrollStudent          → EnrollmentRepository
C. PrismaEnrollmentRepo   → EnrollmentRepository
D. Enrollment             → PrismaEnrollmentRepo
E. EnrollStudent          → Express.Request
F. CompositionRoot        → PrismaEnrollmentRepo
```

Classify each edge as valid or a Dependency Rule violation, and explain in terms of source and target layers.

**Self-check hint:** A, B, C, and F align with the described dependency directions. D and E go from inner policies to outer details, so they violate the rule. C is an essential edge: the adapter knows the port to implement the port, while the use case does not need to know the adapter.

A deeper question: if `EnrollmentRepository` is moved into an `infrastructure` package solely because the team wants to group all interfaces in one place, what happens? Even though the type keyword is still `interface`, the use case must import an outer package. Evaluate **where the abstraction is owned and the actual import direction**, not just the `interface` keyword.

**Key takeaway:** Read the Dependency Rule by clearly defining arrows, assigning components to layers, and tracing source-code dependency directions. A compliant diagram lets outer layers depend on inner contracts; Entities and Use Cases do not know frameworks, ORMs, protocols, or concrete implementations. When diagrams and source code disagree, check imports and boundary data types before concluding the architecture is protected.
