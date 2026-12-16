# Applying Clean Architecture in a Modular Monolith and Within Individual Microservices

## 1. One Principle, Two Deployment Boundaries

Clean Architecture separates business policy from UI, databases, and frameworks through the Dependency Rule: source code dependencies point inward. Domain holds entities/value objects and invariants; application orchestrates use cases and defines input/output ports; adapters translate HTTP, messages, SQL, or SDKs; the composition root wires implementations.

This principle works in both a **modular monolith** and **microservices**. The main difference lies in deployment boundaries and how parts communicate:

- A modular monolith runs inside a single process/deployment, dividing the system into modules with internal APIs and clear ownership.
- Microservices run as independently deployable, scalable, and recoverable services; they communicate over the network or message brokers.
- Clean Architecture is applied **inside each module or each service**, rather than turning the whole system into one giant shared layer diagram.

Our running example is a learning platform consisting of Enrollment, Catalog, and Billing. Regardless of deployment style, Enrollment owns enrollment rules; Catalog owns course information; Billing owns payments.

After this lesson, learners will be able to:
- Organize modules/services into domain, application, adapters, and composition root.
- Design internal APIs for a modular monolith and remote contracts for microservices.
- Choose appropriate transaction boundaries and data ownership.
- Avoid cross-module dependencies and shared database coupling.
- Test architecture, use cases, adapters, and communication between modules/services.

## 2. System-Level Comparison

| Aspect | Modular Monolith | Microservices |
| --- | --- | --- |
| Runtime | One process or one deployment unit | Multiple processes/deployment units |
| Primary boundary | Module/package/build module | Service and network boundary |
| Calling other modules | In-process API, domain/application events | HTTP/gRPC or message broker |
| Database | May share one physical DB, with module-level ownership | Each service owns its own data |
| Transaction | May share a local DB transaction if explicitly designed | Local transactions within one service; cross-service needs workflows |
| Failure | Call failures typically stay within the same process | Timeouts, retries, partial failures, network partitions |
| Deployment | Usually released together | Can be released independently |
| Operational cost | Lower, less distributed infrastructure | Higher: discovery, telemetry, security, messaging |
| Testing focus | Module boundaries and internal integration | Service contracts, resilience, and distributed workflows |

Neither option is automatically "cleaner." A monolith with clear module boundaries can uphold the Dependency Rule better than a microservices system that shares schemas, makes arbitrary cross-calls, and shares an overly broad domain library.

## 3. Modular Monolith: Each Module Owns a Business Area

A repository can be structured as follows:

~~~text
src/main/java/com/acme/platform
├── enrollment
│   ├── api                 # Public module contract
│   └── internal
│       ├── domain
│       ├── application
│       │   ├── port/in
│       │   └── port/out
│       └── adapter
│           ├── persistence
│           └── event
├── catalog
│   ├── api
│   └── internal
│       ├── domain
│       ├── application
│       └── adapter
├── billing
│   ├── api
│   └── internal
│       ├── domain
│       ├── application
│       └── adapter
└── bootstrap
~~~

Each module should have:
- A small public API for other modules to use.
- Internal domain models and use cases.
- Repository/output ports owned by application.
- Persistence, messaging, or external integration adapters.
- Composition/wiring at the application level or designated bootstrap module.

Consumers see only the public API. The `internal` package must not be imported by other modules. This can be enforced using Java modules, Gradle subprojects, or ArchUnit.

Example Gradle multi-project setup:

~~~text
:enrollment:api
:enrollment:domain
:enrollment:application -> :enrollment:domain
:enrollment:adapter-persistence -> :enrollment:application, :enrollment:domain
:catalog:api
:catalog:domain
:catalog:application -> :catalog:domain
:bootstrap -> APIs and adapters needed for wiring
~~~

If you do not want many Gradle subprojects, you can start with package boundaries and architecture tests. What matters is that consumer modules cannot arbitrarily import internal implementations.

## 4. Inter-Module Communication in a Modular Monolith

Other modules should call the public API of the owning module rather than accessing internal repositories or tables.

For example, Enrollment needs to verify whether a course is open for enrollment. It calls a port/API published by Catalog:

~~~java
// catalog/api/CourseAvailability.java
package com.acme.platform.catalog.api;

import java.util.UUID;

public interface CourseAvailability {
    Availability findAvailability(UUID courseId);
}

public record Availability(
    UUID courseId,
    boolean openForEnrollment,
    long catalogVersion
) {}
~~~

The Enrollment use case depends only on the contract:

~~~java
public final class EnrollStudent {
    private final CourseAvailability courses;
    private final EnrollmentRepository enrollments;

    public EnrollStudent(
        CourseAvailability courses,
        EnrollmentRepository enrollments
    ) {
        this.courses = courses;
        this.enrollments = enrollments;
    }

    public EnrollmentId execute(UUID studentId, UUID courseId) {
        Availability availability = courses.findAvailability(courseId);
        if (!availability.openForEnrollment()) {
            throw new CourseNotOpenForEnrollment();
        }

        Enrollment enrollment = Enrollment.start(studentId, courseId);
        enrollments.save(enrollment);
        return enrollment.id();
    }
}
~~~

In a monolith, the implementation of `CourseAvailability` can be an adapter that directly calls Catalog's application query. This is an in-process call, requiring no HTTP client or network DTO serialization.

If a module needs to react to a fact that occurred, internal domain/integration events can be used. Event contracts must belong to the public API with clear versioning and semantics; never broadcast internal entities or ORM objects.

## 5. Data Ownership in a Modular Monolith

Sharing a physical database does not mean every module can read/write every table.

For example:
- Enrollment owns the `enrollments` table and enrollment statuses.
- Catalog owns `courses`, `course_offerings`, and course-opening policies.
- Billing owns `invoices`, `payments`, and payment statuses.

Other modules retrieve information through API/query contracts or published projections. Never join another module's tables directly in application code, as that creates coupling to their schema and migrations.

The monolith can share a database and transaction manager. Still, transaction boundaries must be clearly decided:
- A module's use case typically owns the transaction for that module's data.
- A business action requiring atomicity across multiple modules may have an explicitly designated application-level orchestrator sharing the transaction manager; this is intentional coupling that must be controlled.
- Do not let modules arbitrarily extend each other's transactions or write to each other's tables.
- If eventual consistency is acceptable, use events/outbox and handle duplicates.

Using a separate schema per module can increase isolation even on the same database server. Database permissions can restrict each module to writing only its own schema.

## 6. Microservices: Applying Clean Architecture Inside Each Service

When split into microservices, each service has an independent runtime and deployment boundary:

~~~text
Enrollment Service
├── domain
├── application
├── adapter-in
│   ├── rest
│   └── message
├── adapter-out
│   ├── persistence
│   └── catalog-client
└── bootstrap

Catalog Service
├── domain
├── application
├── adapter-in
├── adapter-out
└── bootstrap

Billing Service
├── domain
├── application
├── adapter-in
├── adapter-out
└── bootstrap
~~~

Inside Enrollment Service:
- Domain knows nothing about HTTP, Kafka, databases, or Catalog's client.
- Application defines ports such as `CourseAvailability` and `EnrollmentRepository`.
- REST/message adapters receive requests/events and call input ports.
- An HTTP client adapter implements the output port calling Catalog.
- The persistence adapter stores Enrollment data.
- Bootstrap configures endpoints, credentials, connection pools, and dependency injection.

Each service has its own composition root. Never build one system-wide composition root to instantiate internal implementations of all services in a single process.

## 7. Inter-Microservice Communication via Remote Contracts

In microservices, cross-boundary calls are network calls that can time out, retry, return partial failures, or lose responses. Application should not depend directly on a concrete HTTP client.

Port in Enrollment:

~~~java
public interface CourseAvailability {
    Availability findAvailability(UUID courseId);
}
~~~

Adapter implementing the port:

~~~java
public final class CatalogHttpAdapter implements CourseAvailability {
    private final CatalogHttpClient client;

    public CatalogHttpAdapter(CatalogHttpClient client) {
        this.client = client;
    }

    @Override
    public Availability findAvailability(UUID courseId) {
        CatalogResponse response = client.getAvailability(courseId);
        return new Availability(
            response.courseId(),
            response.openForEnrollment(),
            response.version()
        );
    }
}
~~~

Application receives `Availability`, not `HttpResponse`, status codes, or HTTP library DTOs. The adapter maps:
- HTTP 404 to a not-found result according to the contract.
- HTTP 429/503/timeouts to retryable integration errors if semantics allow.
- Business rejections to business outcomes, without infinite retries.
- Invalid payloads to observable, alertable contract/protocol errors.

Contracts should include versioning, timeout budgets, authentication, correlation IDs, and backward-compatibility rules. Consumer-driven contract tests verify that the provider still satisfies how consumers use the API.

## 8. Data Ownership and Transactions in Microservices

Each service owns its own database/schema. Other services must not query those tables directly or connect to that database, even if they run on the same database server.

An Enrollment use case may commit an enrollment record in a local transaction. Afterward, Billing needs to create an invoice. A standard ACID transaction cannot span both services' databases.

There are two approaches:
- Synchronous over API when an immediate result is needed and latency/availability coupling is acceptable.
- Asynchronous via events/messages when the workflow can be eventual and must tolerate partial failures.

Example workflow:
1. Enrollment creates a record in `PENDING_BILLING` status.
2. In the same transaction, write `EnrollmentRequested` to the outbox.
3. A relay publishes the event.
4. Billing processes it idempotently, creates an invoice, and emits `InvoiceCreated` or `InvoiceRejected`.
5. Enrollment receives the outcome and transitions to the appropriate state.

Each service commits only its own data. Long-running workflows are coordinated via a Saga/process manager or event choreography; they require timeouts, retries, idempotency, compensation, and explicit pending states.

Never assume publishing an event and committing a database transaction are atomic. Outbox/inbox patterns handle dual-writes and duplicate delivery.

## 9. Sharing Code: Share Contracts, Not Domain Ownership

A shared library can be useful for:
- Event envelopes/serialization primitives.
- Observability helpers and logging conventions.
- Stable API schemas or generated clients.
- Truly primitive value types that carry no bounded-context-specific policies.

Be cautious with:
- Shared entities reused across multiple services.
- Shared repository interfaces tied to one database schema.
- A `common-domain` library containing business rules of multiple bounded contexts.
- Shared internal DTOs preventing providers from evolving independently.
- Shared libraries pulling frameworks/ORMs into every service's domain/application.

If Enrollment and Billing both have a `Money` concept, they may have similar representations while having different policies/ownership. Only extract an abstraction when semantics are genuinely stable and sharing reduces overall coupling.

## 10. Composition Root and Configuration by Deployment Style

In a modular monolith, bootstrap can wire modules within the same process:

~~~java
@Bean
CourseAvailability courseAvailability(CatalogQuery catalogQuery) {
    return new InProcessCourseAvailabilityAdapter(catalogQuery);
}
~~~

In microservices, Enrollment's composition root wires the HTTP adapter:

~~~java
@Bean
CourseAvailability courseAvailability(CatalogHttpClient client) {
    return new CatalogHttpAdapter(client);
}
~~~

The `EnrollStudent` use case does not need to change just because the port implementation shifted from in-process to HTTP. However, port semantics must clearly reflect timeouts, freshness, and integration failures; never assume a remote call has the reliability of an in-process function call.

Environment configuration (endpoints, credentials, retry budgets, pool sizes) belongs in bootstrap/infrastructure. Never hard-code service URLs or secrets in use cases.

## 11. Testing by Boundary

A suitable test suite consists of multiple layers:

| Test Type | Modular Monolith | Microservices |
| --- | --- | --- |
| Domain/unit | Entities, policies, and invariants of each module | Entities, policies, and invariants of each service |
| Use case | Fake internal ports; verify orchestration | Fake HTTP/message output ports; verify orchestration |
| Architecture | Do not import internal packages of other modules; no cycles | Dependency Rule inside each service |
| Adapter integration | SQL mapping, transactions, and event adapters | Database, HTTP client, broker adapters |
| Contract | Public module API/event schemas | Consumer/provider API and event contracts |
| End-to-end | Flows across modules in-process | Flows across multiple services and networks |

### Architecture Tests for a Modular Monolith

With ArchUnit, you can forbid the Enrollment module from depending on Catalog's internal implementations:

~~~java
@ArchTest
static final ArchRule enrollment_must_not_depend_on_catalog_internal =
    noClasses()
        .that().resideInAPackage("..enrollment..")
        .should().dependOnClassesThat()
        .resideInAPackage("..catalog.internal..");
~~~

This test protects the public module boundary. You can add rules forbidding modules from accessing another module's persistence packages and forbidding dependency cycles between modules.

### Tests for Microservice Adapters

Use case tests use fake ports to verify business decisions; adapter tests use a mock HTTP server to verify:
- Request path, method, headers, and authentication.
- Timeouts, 404, 429, 503, and error payloads are mapped properly.
- Response version/contract is parsed properly.
- Retries occur only for transient errors and do not repeat non-idempotent side effects.

Consumer/provider contract tests verify API/event schemas and semantics. End-to-end tests should cover only a handful of critical workflows because of their higher cost and flakiness.

## 12. When to Choose Modular Monolith vs. Microservices?

A modular monolith fits when:
- The team is small or has no need for independent deployments yet.
- Business flows require strong transactions across multiple modules.
- Low internal latency and simple operations are priorities.
- Domain boundaries are clear, but distributed operational maturity is not yet ready.

Microservices fit when:
- A bounded context needs independent scaling/deployment.
- Teams have separate ownership and release lifecycles.
- There are strict fault-isolation, security, or data residency requirements.
- The organization can operate observability, automation, messaging, and incident response.

Do not split services just because packages grew large or to use a different tech stack. Splitting processes introduces network failures, eventual consistency, versioned contracts, and operational overhead. Have a measurable reason.

A safe progression is usually:
1. Clarify bounded contexts and ownership within a modular monolith.
2. Create public module APIs and forbid access to internal packages.
3. Separate schemas/data ownership and eliminate cross-module table access.
4. Measure load, release coupling, and isolation needs.
5. When justified, extract a module into a service via API/event contracts.
6. Replace the in-process adapter with a remote adapter, keeping use cases/domain stable.
7. Add outbox/inbox, resilience, contract, and operational tests.

## 13. Anti-Patterns and Checklist

| Anti-Pattern | Consequence | Adjustment |
| --- | --- | --- |
| Modular monolith where every module accesses every table | Schema coupling, fragile migrations | Data ownership and public APIs |
| Module directly calls internal implementations | Boundaries exist only on diagrams | ArchUnit/module compile rules |
| Microservices sharing a database as one shared schema | Illusion of independent deployment | Each service owns its data |
| Splitting services while keeping a shared domain model | Version coupling and release coupling | Explicit contracts, separate models per bounded context |
| Remote calls treated like local functions | Unmanaged timeouts/partial failures | Timeouts, error mapping, retry budgets |
| Using distributed transactions for every workflow | Hard to operate, high coupling | Local transactions + outbox/Saga |
| One composition root instantiating all services | Deployment boundaries broken | Separate bootstrap per service |
| End-to-end tests replacing every other test type | Slow and hard to diagnose | Unit, architecture, integration, contract |
| Splitting into microservices too early | Operational overhead before it is needed | Start with module boundaries |

Review checklist:
- Does each module/service have clear domain and use case ownership?
- Do source code dependencies point inward?
- Do other modules use only public APIs without importing internals?
- Does each service have its own database/data ownership?
- Do cross-boundary calls have contracts, timeouts, and error mapping?
- Are transaction boundaries defined according to ownership?
- Do cross-service workflows have outbox/inbox, idempotency, and recovery?
- Is the composition root scoped appropriately to deployment?
- Are architecture, adapter, contract, and workflow tests sufficient?
- Is there a measurable business/operational reason for every separated service?

## 14. Summary

Clean Architecture is not exclusively for microservices. In a modular monolith, it helps each module keep domain/application independent and communicate via in-process public APIs. In microservices, each service applies the same Dependency Rule internally while communicating via remote contracts or messages with timeouts, versioning, and partial failures.

The biggest differences lie not in layer names, but in **runtime boundaries, data ownership, and consistency models**. A modular monolith can share a process and database while still maintaining strict module boundaries. Microservices require independent data ownership and resilient distributed workflows.

**Establish clear module boundaries first; turn them into network boundaries only when deployment, scaling, or isolation demands are strong enough.**
