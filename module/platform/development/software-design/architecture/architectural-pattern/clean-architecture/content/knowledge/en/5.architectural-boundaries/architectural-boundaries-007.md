# Distinguishing In-Process Architectural Boundaries from Network and Deployment Boundaries

## 1. The Distinction to Make

**Clean Architecture** separates business policies from user interfaces, databases, and frameworks under the **Dependency Rule**: source-code dependencies point toward components holding more stable policies. An **architectural boundary** protects these components from changes in outer components. However, such a boundary is **neither automatically a network boundary** nor **automatically a deployment boundary**.

For example, an application can include controllers, use cases, entities, and database adapters all running in **the same process**. The controller calls the use case as a normal method call, yet an architectural boundary still exists between them: the controller understands HTTP, while the use case understands only business data and rules. Conversely, two services in separate containers can communicate over HTTP while remaining tightly coupled by schemas, versions, or business rules.

After this lesson, learners will be able to:

- Distinguish **source/architectural**, **process**, **network**, and **deployment** boundaries.
- Explain why the Dependency Rule remains valuable when all components run inside one process.
- Recognize the new costs introduced when converting an in-memory call into an HTTP/gRPC call or asynchronous message.
- Design ports, adapters, and composition roots so changing communication mechanisms does not pull infrastructure details into use cases.
- Choose system decomposition aligned with operational, performance, consistency, and modifiability needs.

## 2. Four Concepts from Four Different Perspectives

| Concept | Question it answers | What defines the boundary? | Primary consequence |
| --- | --- | --- | --- |
| **Architectural boundary** | Which module may know and depend on which module? | Contracts, code ownership, import rules, and policy isolation | Ability to modify, swap, and test with minimal impact on other modules |
| **Process boundary** | Do two components share an address space and process lifecycle? | One or multiple OS processes | Memory sharing, process crashes, IPC, and runtime lifecycle |
| **Network boundary** | Does a call traverse a network communication protocol? | Sockets, HTTP, gRPC, or networked protocols, including local loopback | Latency, timeouts, transport failures, auth, serialization |
| **Deployment boundary** | Can components be packaged, released, configured, or rolled back independently? | Artifacts, pipelines, versions, rollout/operational units | Release coordination, version compatibility, independent scaling |

These are **different design dimensions**, not four names for the same thing.

- A **modular monolith** can have multiple crisp architectural boundaries yet run in one process and one deployment unit.
- Two processes on one host can communicate via **named pipes/Unix-domain sockets** without crossing an IP network. If released together, they can still belong to **one deployment unit**.
- Two processes communicating over HTTP via `localhost` still cross a **network boundary**, even without hopping between physical machines.
- Two microservices may deploy independently yet be forced to release simultaneously because they share schemas or make incompatible protocol changes; in practice, their independence is limited.

**Core point:** Clean Architecture primarily constrains **source-code dependency direction**. Whether to introduce network hops or split deployments is an additional decision that must be evaluated separately.

## 3. Architectural Boundaries Within a Single Process

Suppose the learning platform runs as a single web application:

~~~mermaid
flowchart TB
  subgraph P["Single application process"]
    C["HTTP Controller<br/>Adapter"]
    U["CompleteCourse<br/>Use case"]
    D["CoursePolicy<br/>Entity / domain"]
    Ports["ProgressRepository<br/>BadgeIssuer (ports)"]
    A["SQL Repository Adapter"]
    B["Local Badge Adapter"]
    C --> U
    U --> D
    U --> Ports
    A -. "implements" .-> Ports
    B -. "implements" .-> Ports
  end
  A --> DB[("Database")]
~~~

The HTTP controller, use case, entity, and adapters are loaded into the same runtime. Calling `controller.handle() → useCase.execute()` can be a plain method invocation; it **does not need JSON serialization, HTTP calls, or sockets** to cross the architectural boundary.

The boundary still delivers value because:

1. The use case accepts **commands and interfaces** belonging to the application model, not `Express.Request` or `PrismaClient`.
2. Adapters may import entities/ports; the core never imports adapters. That is the **Dependency Rule**.
3. Entities and use cases can be tested with fakes without booting an HTTP server or database.
4. Web frameworks or persistence adapters can be swapped with minimal effect on policies.

### 3.1. Logical Boundaries Differ from Process Separation

Putting two classes in two folders or packages only creates a **code-organization boundary** if dependency rules are obeyed. Both still run in one process, share memory, and can potentially access the same runtime objects.

For a boundary to **genuinely protect policies**, conventions or automated checks are needed:

~~~text
ALLOWED:
  adapters/http       -> core/use-cases
  adapters/persistence-> core/ports
  core/use-cases      -> core/domain

FORBIDDEN:
  core/domain         -> adapters/http
  core/use-cases      -> prisma-sdk
  core/use-cases      -> infrastructure/config
~~~

Inside one process, risks remain: **breaking boundaries via shortcut imports**, passing mutable objects across modules, or letting core call a service locator to pull a concrete adapter. Thus, folder separation alone is insufficient; maintain dependency direction and explicit contracts.

### 3.2. Not Every Internal Boundary Is a Transaction Boundary

Within a single process, two modules can share one database transaction if the application designs an appropriate transaction mechanism. Yet this is **not automatically true** merely because they run in one process. Conversely, having two interfaces in core does not guarantee that operations through them execute atomically.

Transaction scope is determined by storage capabilities and transaction coordination, **not by layer names or package counts**.

## 4. Crossing a Network Boundary: Calls Become Distributed Communication

Suppose badge issuance is extracted into a separate **Badge Service**. The course-completion use case still needs to issue a badge, yet an adapter now calls HTTP/gRPC:

~~~mermaid
flowchart LR
  subgraph App["Process A — Learning API"]
    Controller["Controller"]
    UseCase["CompleteCourse<br/>Use case"]
    Port["BadgeIssuer<br/>Core port"]
    HttpAdapter["HTTP Badge Adapter"]
    Controller --> UseCase
    UseCase --> Port
    HttpAdapter -. "implements" .-> Port
  end
  subgraph Badge["Process B — Badge Service"]
    Endpoint["Badge HTTP Endpoint"]
    BadgePolicy["Badge issuance policy"]
    Endpoint --> BadgePolicy
  end
  HttpAdapter -->|"HTTP/JSON over network"| Endpoint
~~~

The architectural boundary **remains the `BadgeIssuer` contract owned by Learning API's policy**. Yet crossing a runtime network boundary introduces costs and risks absent from in-memory calls:

| Aspect | Same-process call | Over-the-network call |
| --- | --- | --- |
| Baseline cost | Function call, in-memory data access | Serialization, transport, request/response handling |
| Common failures | Exceptions, logic bugs, process resource limits | Plus timeouts, connection drops, DNS, proxies, partial failures |
| Return outcome | Usually clear whether function returned or threw | Timeouts can happen **after the receiver already processed** |
| Data types | Can share in-program objects/types | Requires compatible wire schema/versioning between sender and receiver |
| Consistency | Can coordinate within one local transaction if designed | No automatic shared transaction across two systems |
| Security | Mainly module/process boundaries | Adds service authentication, authorization, encryption, secrets management |
| Error observability | Stack traces and logs in one process | Needs correlation IDs, distributed tracing, and cross-service logs |

For example, the adapter sends a badge-issuance request, Badge Service saves it successfully, yet the response is lost. Learning API sees a **timeout**; it cannot tell whether the request succeeded. Blindly retrying can issue duplicate badges unless the receiver enforces idempotency.

Measures commonly needed include **explicit timeouts, bounded retries, idempotency keys, circuit breakers, correlation IDs, contract versioning**, plus recording and recovering failed transactions. Using interfaces alone does not eliminate these operational concerns.

### 4.1. Not Every Remote Call Must Be Synchronous

- **Synchronous HTTP/gRPC:** the caller waits for an answer; convenient when an immediate outcome is needed, yet exposed to the receiver's latency and availability.
- **Asynchronous messages/events:** the caller records/publishes a request or event and continues; decouples execution timing, yet requires handling delivery semantics, duplicates, ordering, and eventual consistency.
- **Same-host IPC:** uses pipes, local sockets, or shared memory depending on the OS; crosses a process boundary without necessarily adding an IP network hop.

Choosing a protocol does not alter the principle of putting **ports on the policy side** and **translating adapters on the outside**. However, port semantics must reflect reality: `enqueue` may only mean the message entered a queue, **not that the receiver finished the work**.

## 5. Deployment Boundaries: Who Releases and Operates Independently?

**Deployment boundaries** govern how components are packaged, distributed, and updated in runtime environments:

~~~mermaid
flowchart TB
  subgraph One["Option A — single deployment unit"]
    Artifact["Learning Platform artifact<br/>One pipeline/release"]
    InProcess["Controller + use cases + adapters<br/>Same process"]
    Artifact --> InProcess
  end
  subgraph Multiple["Option B — independent deployments"]
    Learn["Learning API<br/>Release A"]
    BadgeSvc["Badge Service<br/>Release B"]
    Learn -->|"Versioned API / event contract"| BadgeSvc
  end
~~~

In Option A, all modules can be packaged into one executable/container and released together. Policy boundaries still exist via interfaces, yet **individual modules cannot roll out independently** if bundled in the same artifact.

In Option B, Learning API and Badge Service can have separate pipelines, versions, configurations, resources, and scaling rates. For that independence to work, both sides must maintain **backward-compatible contracts during transitions** and avoid mutual data or release-cycle coupling.

Key nuances:

- A **container does not equal a microservice**, nor does it guarantee a good architectural boundary.
- Two processes can still belong to one deployment package or rollout unit. **A process boundary does not automatically create deployment independence.**
- Two services calling over the network while sharing a DB schema and requiring synchronized deploys have **very weak deployment independence**.
- Two components can release independently without calling each other over HTTP—for example, communicating via queues or well-contracted data artifacts.

Deployment boundaries unlock options for **scaling, release cadence, ownership, and resource isolation**; in exchange, they add compatibility management, observability, security, and distributed deployment overhead.

## 6. Technical Example: One Use Case, Two Adapter Types

Consider this requirement: when a learner scores at least **80 points** in a course and enrollment is `in_progress`, the system completes the enrollment and issues the corresponding badge. To highlight boundaries, the example places **badge issuance behind an outbound port**. That port can be implemented either by calling a **same-process** module or via **HTTP to another service**.

### 6.1. Core: Transport-Independent Policy and Ports

Illustrative file `src/core/complete-course.ts`:

~~~ts
export type Enrollment = Readonly<{
  id: string;
  learnerId: string;
  status: "in_progress" | "completed";
  score: number;
  badgeId: string | null;
}>;

export type IssueBadgeCommand = Readonly<{
  enrollmentId: string;
  learnerId: string;
  idempotencyKey: string;
}>;

export type IssueBadgeResult = Readonly<{ badgeId: string }>;

// Outbound ports owned by application policy.
export interface Enrollments {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface BadgeIssuer {
  issue(command: IssueBadgeCommand): Promise<IssueBadgeResult>;
}

export class CompletionError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function ensureEligible(enrollment: Enrollment): void {
  if (enrollment.status !== "in_progress") {
    throw new CompletionError("ALREADY_COMPLETED");
  }
  if (!Number.isInteger(enrollment.score) ||
      enrollment.score < 0 || enrollment.score > 100) {
    throw new CompletionError("INVALID_SCORE");
  }
  if (enrollment.score < 80) {
    throw new CompletionError("SCORE_TOO_LOW");
  }
}

export class CompleteCourse {
  constructor(
    private readonly enrollments: Enrollments,
    private readonly badges: BadgeIssuer,
  ) {}

  async execute(command: { enrollmentId: string }): Promise<{
    enrollmentId: string;
    badgeId: string;
  }> {
    const enrollment = await this.enrollments.findById(
      command.enrollmentId,
    );
    if (!enrollment) {
      throw new CompletionError("ENROLLMENT_NOT_FOUND");
    }
    ensureEligible(enrollment);

    const badge = await this.badges.issue({
      enrollmentId: enrollment.id,
      learnerId: enrollment.learnerId,
      // Kept stable across retries for the same business action.
      idempotencyKey: "complete-course:" + enrollment.id,
    });
    if (!badge.badgeId) {
      throw new CompletionError("INVALID_BADGE_RESULT");
    }

    await this.enrollments.save({
      ...enrollment,
      status: "completed",
      badgeId: badge.badgeId,
    });
    return { enrollmentId: enrollment.id, badgeId: badge.badgeId };
  }
}
~~~

The use case states policy and contracts: **meet score → request badge issuance → save completed state**. It does not know whether the badge issuer is a same-process function, a REST API, or a message consumer. No `fetch`, URLs, SQL, or SDKs exist in core.

**Intentional limitation of the example:** if `issue` succeeds yet `save` fails, a partial completion state occurs. A stable idempotency key only works if the receiving adapter/destination **genuinely enforces idempotent processing**. This sample illustrates dependency boundaries; production systems need proper transactions, outbox/sagas, failure recovery, and concurrency protection.

### 6.2. Adapter 1: In-Process Internal Call

Illustrative file `src/adapters/local-badge-issuer.ts`:

~~~ts
import type {
  BadgeIssuer,
  IssueBadgeCommand,
  IssueBadgeResult,
} from "../core/complete-course";

// A badge-issuing module initialized within the same process.
export type LocalBadgeHandler = (
  command: IssueBadgeCommand,
) => Promise<IssueBadgeResult>;

export class LocalBadgeIssuer implements BadgeIssuer {
  constructor(private readonly handler: LocalBadgeHandler) {}

  issue(command: IssueBadgeCommand): Promise<IssueBadgeResult> {
    return this.handler(command); // In-memory function call.
  }
}
~~~

In the composition root, `handler` is wired to the local badge module. The call still passes through the **core port** without network protocols. The badge module can maintain its own logic and data; the adapter hides the specific invocation mechanism. This is an **in-process architectural boundary**, requiring no separate container.

### 6.3. Adapter 2: HTTP Call to Another Process

Illustrative file `src/adapters/http-badge-issuer.ts`:

~~~ts
import type {
  BadgeIssuer,
  IssueBadgeCommand,
  IssueBadgeResult,
} from "../core/complete-course";

// Abstract HTTP client so the example does not bind to a specific library.
export interface JsonHttpClient {
  postJson(
    url: string,
    body: unknown,
    headers: Readonly<Record<string, string>>,
  ): Promise<{ status: number; body: unknown }>;
}

export class BadgeTransportError extends Error {
  constructor(message: string) {
    super(message);
  }
}

export class HttpBadgeIssuer implements BadgeIssuer {
  constructor(
    private readonly http: JsonHttpClient,
    private readonly badgeServiceBaseUrl: string,
  ) {}

  async issue(command: IssueBadgeCommand): Promise<IssueBadgeResult> {
    const response = await this.http.postJson(
      this.badgeServiceBaseUrl + "/v1/badges",
      {
        enrollment_id: command.enrollmentId,
        learner_id: command.learnerId,
      },
      { "Idempotency-Key": command.idempotencyKey },
    );

    if (response.status !== 200 && response.status !== 201) {
      throw new BadgeTransportError(
        "Badge service rejected the request",
      );
    }
    const data = response.body;
    if (
      typeof data !== "object" || data === null ||
      !("badge_id" in data) ||
      typeof data.badge_id !== "string" ||
      data.badge_id.length === 0
    ) {
      throw new BadgeTransportError("Invalid badge service response");
    }
    return { badgeId: data.badge_id };
  }
}
~~~

The adapter accepts business-meaningful values, converts them to Badge Service's **wire format**, and maps the response back to `IssueBadgeResult`. A real HTTP client needs deliberate timeouts, authentication/TLS, observability, and retries. Sending `Idempotency-Key` is only half the contract: the server must store/recognize the key to prevent duplicates; status codes `200`/`201` and response schemas must be agreed by both sides.

If Badge Service returns `202 Accepted` for asynchronous processing, the current port **no longer fits**: the use case expects `badgeId` immediately. In that case, change the contract to `requestBadge(...): Promise<{requestId}>` or move application behavior to a `pending` state completed via events. **Never pretend an asynchronous job is finished merely because the HTTP request was accepted.**

### 6.4. Composition Root Decides Topology

In a single process:

~~~ts
// Illustrative pseudocode; enrollments and badgeModule initialized outside.
const useCase = new CompleteCourse(
  enrollments,
  new LocalBadgeIssuer(command => badgeModule.issue(command)),
);
~~~

When splitting Badge Service into an independent deployment:

~~~ts
// Illustrative pseudocode; httpClient and URL configured at bootstrap.
const useCase = new CompleteCourse(
  enrollments,
  new HttpBadgeIssuer(httpClient, badgeServiceBaseUrl),
);
~~~

The core remains `CompleteCourse` and `BadgeIssuer`. Swapping adapters in the composition root demonstrates the benefit of the Dependency Rule. However, to ensure truly equivalent behavior, you must **redefine and re-test consistency, timeouts, error semantics, concurrency, and retries**. Changing topology can expose hidden assumptions that held only when both modules shared a process.

## 7. Testing Boundaries at Each Level

A strong test suite verifies both **policies** and **inter-component communication**, without forcing every business rule to spin up a distributed system.

### 7.1. Unit/Use-Case Tests: Replacing Adapters with Fakes

Example `test/complete-course.test.ts` with Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  CompleteCourse,
  type BadgeIssuer,
  type Enrollment,
  type Enrollments,
  type IssueBadgeCommand,
} from "../src/core/complete-course";

const eligible: Enrollment = {
  id: "enr-17",
  learnerId: "learner-9",
  status: "in_progress",
  score: 88,
  badgeId: null,
};

class FakeEnrollments implements Enrollments {
  saved: Enrollment | null = null;

  constructor(private readonly current: Enrollment | null) {}

  async findById(id: string): Promise<Enrollment | null> {
    return this.current?.id === id ? { ...this.current } : null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    this.saved = { ...enrollment };
  }
}

class FakeBadges implements BadgeIssuer {
  readonly issued: IssueBadgeCommand[] = [];

  async issue(command: IssueBadgeCommand) {
    this.issued.push(command);
    return { badgeId: "badge-101" };
  }
}

describe("CompleteCourse", () => {
  it("requests badge issuance then saves when eligible", async () => {
    const enrollments = new FakeEnrollments(eligible);
    const badges = new FakeBadges();
    const useCase = new CompleteCourse(enrollments, badges);

    await expect(useCase.execute({ enrollmentId: "enr-17" }))
      .resolves.toEqual({
        enrollmentId: "enr-17",
        badgeId: "badge-101",
      });
    expect(enrollments.saved).toMatchObject({
      status: "completed",
      badgeId: "badge-101",
    });
    expect(badges.issued).toEqual([{
      enrollmentId: "enr-17",
      learnerId: "learner-9",
      idempotencyKey: "complete-course:enr-17",
    }]);
  });

  it("rejects score below 80 without calling outer port", async () => {
    const enrollments = new FakeEnrollments({ ...eligible, score: 79 });
    const badges = new FakeBadges();
    const useCase = new CompleteCourse(enrollments, badges);

    await expect(useCase.execute({ enrollmentId: "enr-17" }))
      .rejects.toThrow("SCORE_TOO_LOW");
    expect(badges.issued).toEqual([]);
    expect(enrollments.saved).toBeNull();
  });
});
~~~

These tests prove **rules** and orchestration across ports **without a Badge Service process or HTTP server**. Whether production uses `LocalBadgeIssuer` or `HttpBadgeIssuer`, use-case tests stay unchanged as long as the core contract stays unchanged.

### 7.2. Contract/Adapter Tests: Verifying Communication Mechanics

The HTTP adapter needs separate tests verifying URL construction, payload, idempotency headers, response parsing, error status codes, and malformed data:

~~~ts
import { expect, it } from "vitest";
import {
  HttpBadgeIssuer,
  type JsonHttpClient,
} from "../src/adapters/http-badge-issuer";

it("translates core command to HTTP request and returns badgeId", async () => {
  const http: JsonHttpClient = {
    async postJson(url, body, headers) {
      expect(url).toBe("https://badge.test/v1/badges");
      expect(body).toEqual({
        enrollment_id: "enr-17",
        learner_id: "learner-9",
      });
      expect(headers["Idempotency-Key"]).toBe(
        "complete-course:enr-17",
      );
      return { status: 201, body: { badge_id: "badge-101" } };
    },
  };
  const issuer = new HttpBadgeIssuer(http, "https://badge.test");

  await expect(issuer.issue({
    enrollmentId: "enr-17",
    learnerId: "learner-9",
    idempotencyKey: "complete-course:enr-17",
  })).resolves.toEqual({ badgeId: "badge-101" });
});
~~~

This is an **adapter unit test** with a fake HTTP client. It does not prove compatibility with a live running service. Once network/deployment boundaries exist, add:

| Test type | What it must prove |
| --- | --- |
| **Domain/use-case unit tests** | Business rules, states, and behavior across ports |
| **Adapter mapping tests** | Request/response payloads, headers, fields, and error mapping match contract |
| **Consumer-provider contract tests** | Sender and receiver agree on schemas, enums, statuses, and versions |
| **Integration tests** | Real clients, auth, networking, database/broker, and timeouts work in realistic environments |
| **Failure/recovery tests** | Timeouts after server processing, duplicate retries, restarts, duplicate messages, data recovery |
| **End-to-end tests** | Learner workflow traverses actually required services and produces consistent results |

You do not need to run every scenario in every environment on every commit. Favor **fast, isolated** tests for policies; use **contract and integration** tests to verify communication boundaries and deployment assumptions.

## 8. Choosing Boundaries: When to Split Processes or Deployments?

There is no rule that "Clean Architecture requires microservices." The right degree of separation depends on change pressure and operational needs:

| Practical need | Typically start with | When to consider splitting further? |
| --- | --- | --- |
| Small team, single product, unified release cadence | **Modular monolith** with clear ports/adapters | When a module develops clearly distinct release/scale/ownership needs |
| Business logic needs tight transactions in one database | Same process with clear module boundaries | Only split once distributed consistency handling is designed |
| Heavy processing needing separate resources or lifecycle | Separate worker/process; may still release together | When worker needs independent scaling/releases |
| Multiple teams owning distinct business domains | Can split services along bounded contexts | When clear contracts, privately owned data, and independent operations exist |
| Need process-level fault isolation or reliability | Split into appropriate processes | Consider network/independent deploy if benefits outweigh coordination overhead |
| Need remote communication or partner integration | Network adapter behind a port | Design timeouts, versioning, idempotency, auth, and observability |

Questions to answer **before extracting a module into a service**:

1. **Is the business boundary clear?** A service should own a relatively self-contained capability and its data, not just a single class extracted for a "new layer."
2. **Is independent deployment genuinely needed?** If two components always change and release together, networking may only add cost.
3. **Are there cross-boundary transactions or invariants?** If so, distributed consistency will be harder than a local transaction.
4. **What latency, outages, and eventual consistency are acceptable?** Every remote call adds a failure point.
5. **Is the contract stable enough?** Do versioning, contract tests, and zero-downtime rollout mechanisms exist?
6. **Can the team operate it?** Distributed observability, secret management, deployments, alerting, and incident response all require owners.

In practice, it is usually effective to **build strong source-code boundaries inside a modular monolith first**, moving to network/deployment boundaries only for clear reasons. That does not make future extraction free: a local interface may not yet carry the right semantics for async messaging, timeouts, or distribution.

## 9. Common Misconceptions and Design Mistakes

### 9.1. Confusing Multiple Containers with Clean Architecture

Splitting controllers, use cases, and entities into three containers and making them call each other over HTTP injects distributed overhead into every business step. Clean Architecture's **rings are source-code dependency concepts**, not physical services by default.

### 9.2. Letting Use Cases Directly Import HTTP Clients or ORM Types

~~~ts
// Violates Dependency Rule: policy depends on outer details.
import { PrismaClient } from "@prisma/client";
import { badgeApiClient } from "../infrastructure/badge-api";

// Inside use case:
// await badgeApiClient.post("/badges", ...);
~~~

When swapping transport or frameworks, policy code must change. Move business needs into core-owned ports; adapters translate to HTTP, SQL, or vendor SDKs.

### 9.3. Assuming Remote Calls Share Local Function Semantics

An in-memory `issue()` call returns fast with easily observable failures; over a network, **a timeout does not prove the receiver never executed**. Do not mask distributed risks behind identical method names. Document success, retries, idempotency, ordering, return payloads, and timeouts explicitly in contracts.

### 9.4. Sharing a Database Makes Independent Deployment Nominal

If Learning API and Badge Service directly update each other's tables, schema changes can force simultaneous deploys. One solution is **strict data ownership**: other services interact via versioned APIs/events, accepting the resulting operational and consistency costs.

### 9.5. Equating Process Boundaries with Network Boundaries

Two processes on the same machine can use IPC or local sockets. Communicating over loopback HTTP crosses a network boundary without crossing a physical link between hosts. Inspect the **actual transport mechanism** before concluding anything about serialization, authentication, and cost.

### 9.6. Equating Co-Deployment with Same-Process Execution

One installer may launch a web process and a background worker process that are always released and rolled back together. That setup has **multiple processes** and possibly IPC/network communication, yet lacks **independent release capability**.

## 10. Practice Scenarios

### Scenario A: Well-Layered Monolith

A Spring Boot application has `CheckoutController`, `CheckoutUseCase`, `Order`, and `JpaOrderRepository` running in one process. The controller only translates requests to commands, the use case references only the core-declared `OrderRepository`, and the JPA adapter implements the port.

**Question:** Does an architectural boundary exist? Is there a network boundary between controller and use case? Must it be split into four services to qualify as Clean Architecture?

**Analysis:** A source-code dependency boundary exists if import directions are right; internal calls between controller and use case create no network boundary; architectural rings need not be split into services.

### Scenario B: Two Services Sharing One Database

Learning Service and Badge Service run in two containers calling each other over HTTP. Badge Service renames a column in a shared table, forcing Learning Service to update and deploy on the same day.

**Question:** Which boundaries exist? Why is deployment independence still weak?

**Analysis:** Process and network boundaries exist with two deployment artifacts, yet **shared schema coupling** forces coordinated releases. Two services do not become independent business modules merely through topology.

### Scenario C: Extracting a Video-Processing Worker

Video uploads are written to a queue, and a worker process runs transcoding. The web API and worker share a release pipeline while running in separate processes.

**Question:** Which process, network, and deployment boundaries exist? Does the worker reporting "job accepted" mean transcoding is finished?

**Analysis:** A process boundary exists; network boundaries likely exist among API, broker, and worker; independent release capability does not exist if released together. "Job accepted" only reflects request acceptance, not completion of the asynchronous task.

### Scenario D: Switching a Local Adapter to HTTP

A `BadgeIssuer` previously called an in-process function. Now an HTTP adapter calls the service and hits a timeout after the target service already created the badge.

**Question:** Is swapping the interface implementation enough?

**Analysis:** Source-code dependency direction stays protected, yet runtime guarantees must be redefined: idempotency, retries, recovery from partial processing, and representing indeterminate outcomes.

## 11. Pre-Deployment Design Checklist

- **Architectural boundaries:** Does core import adapters, ORMs, or transports? Are ports owned by the policy side needing them?
- **Process boundaries:** Do components share a process/address space and lifecycle? If one process crashes, what is affected?
- **Network boundaries:** Are serialization/deserialization, timeouts, partial failures, transport security, and tracing handled?
- **Deployment boundaries:** Can parts be versioned, rolled out, scaled, and rolled back independently? Do incompatible schemas or protocols force coordination?
- **Data semantics:** Are there cross-boundary transactions? Are idempotency, outbox, eventual consistency, or compensation mechanisms needed?
- **Testing:** Do policy unit tests run without infrastructure? Are adapters, contracts, network failures, and deployments tested at suitable levels?

## 12. Conclusion

An **architectural boundary** organizes dependencies so business policies remain shielded from outer details. It can live entirely **within a single process**, where calls are ordinary method invocations. A **network boundary** adds serialization, latency, and partial failure modes. A **deployment boundary** adds versioning, compatibility, and independent release/operational requirements. These boundaries can overlap, yet they are not synonymous.

Applying Clean Architecture well means **giving entities, use cases, boundaries, adapters, and the composition root their proper responsibilities**, maintaining the Dependency Rule in source code, and then choosing a deployment topology aligned with real needs. Starting with crisp module boundaries makes the system easier to test and refactor; when extracting services becomes necessary, explicitly engineer distributed-system guarantees rather than merely replacing function calls with HTTP.
