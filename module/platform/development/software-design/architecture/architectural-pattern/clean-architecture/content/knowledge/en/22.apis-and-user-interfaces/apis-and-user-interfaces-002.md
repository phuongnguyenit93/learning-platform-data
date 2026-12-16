# Distinguishing Resource-Oriented Endpoints from Goal-Driven Use Cases

## 1. One action, two perspectives

A learning platform allows learners to enroll in courses and administrators to approve enrollments. When designing an API, a team might start from **resources**: Course, Enrollment, Approval. Or it might start from **business goals**: create a valid enrollment, approve a pending enrollment, cancel an enrollment, list enrollments.

These two perspectives are not mutually exclusive. **Resource-oriented endpoints** describe how clients access representations over the HTTP protocol. **Use cases** describe the business outcome the application must achieve, regardless of whether the request arrives via HTTP, CLI, a message consumer, or another interface.

Conflating them often pushes APIs toward two extremes: generic CRUD that leaks internal state, or one endpoint per internal method like `checkCapacity`, `validateApprover`, `setStatusApproved`. Both make the contract hard to evolve.

This lesson belongs to the **APIs and User Interfaces** chapter of the Clean Architecture module. Its goal is to separate business policy from HTTP, databases, and frameworks according to the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, and dependency testing.

After this lesson, learners can:

1. Distinguish resource-oriented APIs from goal-driven use cases.
2. Choose URIs and HTTP methods based on resource semantics.
3. Design endpoints for multi-step actions without exposing use case internals.
4. Map requests/responses through controllers, input/output ports, and presenters.
5. Keep domain/use cases independent of HTTP frameworks.
6. Handle authorization, validation, concurrency, idempotency, and protocol errors.
7. Test domain, use cases, API contracts, and adapters at the proper layers.

## 2. An endpoint is a protocol contract; a use case is an application contract

| Aspect | Resource-oriented endpoint | Goal-driven use case |
| --- | --- | --- |
| Question | Which resource does the client access or modify? | What business outcome does the user want to achieve? |
| Unit | URI, method, representation, status, headers | Command/query, policy, outcome |
| Consumer | Web, mobile, third-party client | HTTP controller, CLI, worker, scheduler |
| Dependencies | HTTP semantics and API contract | Domain rules and application ports |
| Example | POST /courses/{id}/enrollments | CreateEnrollment |

**An endpoint is not a use case.** An endpoint is an adapter entry point; a use case is application behavior. One use case can be invoked from multiple endpoints or channels. One endpoint can coordinate multiple steps inside a single use case.

~~~text
HTTP POST /courses/42/enrollments
  -> HTTP Controller
  -> CreateEnrollment.execute(command)
  -> Domain + repository ports
  -> Application result
  -> HTTP Presenter
  -> 201 Created

CLI: enroll --course 42
  -> CLI Adapter
  -> CreateEnrollment.execute(command)
  -> same application policy
  -> CLI result
~~~

The use case does not need to know whether the request came from an “Enroll” button, a web form, or a CLI. The HTTP adapter must know status codes, headers, body, and authentication mechanisms.

## 3. Resource-oriented endpoints start from nouns and relationships

A resource-oriented API typically represents collections and members:

| Client goal | Example endpoint | Meaning |
| --- | --- | --- |
| View a course | GET /courses/{courseId} | Read a Course |
| List courses | GET /courses?category=design | Read a filtered collection |
| Create an enrollment | POST /courses/{courseId}/enrollments | Create an Enrollment belonging to a Course |
| View an enrollment | GET /enrollments/{enrollmentId} | Read one Enrollment |
| View my enrollments | GET /students/me/enrollments | Read collection scoped to the current actor |
| Cancel an enrollment | DELETE /enrollments/{id} or create a cancellation resource | Depends on business lifecycle |

HTTP methods carry standard semantics: `GET` reads, `POST` creates or processes, `PUT` replaces the representation at a URI, `PATCH` performs a partial update, and `DELETE` requests resource deletion.

**Resource-oriented does not mean everything must be CRUD.** Letting clients directly set state via a generic `PATCH` can bypass policy:

~~~http
PATCH /enrollments/enr-42
Content-Type: application/json

{ "status": "APPROVED" }
~~~

The API must specify who is authorized to change status, which transitions are valid, which version is being updated, and which audit events must be recorded. Clients must not decide policy merely because `status` is a JSON field.

## 4. Business actions may need command/action endpoints

An action with distinct semantics can be represented as:

~~~http
POST /enrollments/enr-42/approval
If-Match: "7"
Content-Type: application/json

{ "reason": "Prerequisites verified" }
~~~

There are two interpretations:

- If an Approval has its own ID, approver, timestamp, and history, `POST /enrollments/{id}/approvals` creates a child resource.
- If approval is solely a state-transition command with no separate lifecycle resource, `POST /enrollments/{id}/approve` or `/approval` can serve as an action endpoint. This is more RPC-style, yet still a reasonable HTTP contract.

There is no single mandatory URI. Choose based on **lifecycle and consumer needs**; clearly publish preconditions, outcomes, and retry semantics.

If using an action endpoint without creating an Approval resource, `/approve` often communicates a command more clearly than `/approval`. If creating a child resource, the response can be `201` with a `Location` pointing to the Approval resource. Do not return `201` merely because a command was accepted; clarify which resource was actually created.

| Question | Child resource | Action endpoint |
| --- | --- | --- |
| Does the outcome have its own identity/lifecycle? | Appropriate | Not necessarily |
| Do clients need to read outcome history? | Separate URI is beneficial | Can return result directly |
| Is the action a conditional transition? | Subresource can be used | Usually easier to express |
| Are there multiple business steps? | URI need not expose each step | Command can express the goal |

## 5. Endpoints do not mirror internal method names

Do not require clients to drive individual steps:

~~~text
POST /enrollmentRepository/save
POST /checkCapacity
POST /validateApprover
POST /setStatusApproved
POST /sendApprovalEmail
~~~

Clients would have to know the internal sequence and could omit steps or call them out of order. Instead, the endpoint expresses the goal. The server coordinates authentication, authorization, loading the aggregate, checking domain transition/capacity, persisting with concurrency guards, and committing.

**API boundaries stay stable around client and business goals**, not around current package structure.

## 6. One endpoint does not mean one use case

~~~mermaid
flowchart TB
    HTTP["HTTP POST /enrollments/{id}/approval"] --> UC["ApproveEnrollment"]
    CLI["CLI approve --enrollment id"] --> UC
    MSG["Verified command message"] --> UC
    UC --> PORT["EnrollmentRepository port"]
    UC --> DOMAIN["Enrollment domain"]
    PORT -.-> DB["Persistence adapter"]
~~~

Multiple inbound adapters can call the same use case. Conversely, an endpoint that creates an Enrollment may coordinate course eligibility checks, learner permissions, seat reservation, and saving the Enrollment. The client only needs to invoke one meaningful operation.

Do not force a 1:1 ratio between endpoints and use case classes. However, business side effects must have a **clear application boundary**, rather than placing that logic in the controller.

## 7. Defining application input/output contracts in Java

Command:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public record ApproveEnrollmentCommand(
    UUID actorId,
    UUID enrollmentId,
    long expectedVersion,
    String reason
) {}
~~~

Result:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public sealed interface ApproveEnrollmentResult {
    record Approved(UUID enrollmentId, long newVersion)
        implements ApproveEnrollmentResult {}
    record NotFound() implements ApproveEnrollmentResult {}
    record Forbidden() implements ApproveEnrollmentResult {}
    record InvalidTransition() implements ApproveEnrollmentResult {}
    record Conflict() implements ApproveEnrollmentResult {}
}
~~~

The records inside the sealed result can be nested types as shown above or placed in separate files. In Java projects, each public top-level type usually resides in its own file.

Input port:

~~~java
package com.acme.enrollment.application;

public interface ApproveEnrollment {
    ApproveEnrollmentResult execute(
        ApproveEnrollmentCommand command
    );
}
~~~

The port does not take `HttpServletRequest`, `ResponseEntity`, JPA entities, or JSON trees. The adapter translates `If-Match` into `expectedVersion`; a CLI/message adapter might read the version from an argument or metadata.

The contract should specify: `Approved` is returned only after the persistence contract has committed; `Conflict` indicates the version no longer matches; `InvalidTransition` is a domain state rejection; `Forbidden` is an authorization rejection. Database/commit failures must not be disguised as `NotFound`.

## 8. Domain entity holds transition rules

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, APPROVED, CANCELLED }

    private final UUID id;
    private final UUID courseId;
    private final UUID studentId;
    private final Status status;
    private final Instant approvedAt;

    private Enrollment(
        UUID id, UUID courseId, UUID studentId,
        Status status, Instant approvedAt
    ) {
        this.id = id;
        this.courseId = courseId;
        this.studentId = studentId;
        this.status = status;
        this.approvedAt = approvedAt;
    }

    public Enrollment approve(Instant now) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("INVALID_TRANSITION");
        }
        if (now == null) {
            throw new IllegalArgumentException("TIME_REQUIRED");
        }
        return new Enrollment(
            id, courseId, studentId, Status.APPROVED, now
        );
    }

    public UUID id() { return id; }
    public UUID courseId() { return courseId; }
    public Status status() { return status; }
    public Instant approvedAt() { return approvedAt; }
}
~~~

The entity has no knowledge of the `/approve` endpoint, HTTP 409, `If-Match`, or frameworks. The same behavior can be triggered from web, CLI, or worker.

Production code needs a factory to reconstitute valid state, value objects for IDs, and complete invariants (for example, `APPROVED` must have `approvedAt`). The snippet focuses on the transition.

## 9. Use case orchestrates policies and ports

~~~java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.Enrollment;
import java.time.Clock;
import java.util.Optional;

public final class ApproveEnrollmentService
    implements ApproveEnrollment {

    private final EnrollmentRepository repository;
    private final ApproverAccess access;
    private final Clock clock;

    public ApproveEnrollmentService(
        EnrollmentRepository repository,
        ApproverAccess access,
        Clock clock
    ) {
        this.repository = repository;
        this.access = access;
        this.clock = clock;
    }

    @Override
    public ApproveEnrollmentResult execute(
        ApproveEnrollmentCommand command
    ) {
        Optional<LoadedEnrollment> loaded =
            repository.findById(command.enrollmentId());

        if (loaded.isEmpty()) {
            return new ApproveEnrollmentResult.NotFound();
        }

        LoadedEnrollment current = loaded.get();
        if (current.version() != command.expectedVersion()) {
            return new ApproveEnrollmentResult.Conflict();
        }

        if (!access.canApprove(
            command.actorId(), current.enrollment().courseId()
        )) {
            return new ApproveEnrollmentResult.Forbidden();
        }

        final Enrollment approved;
        try {
            approved = current.enrollment().approve(clock.instant());
        } catch (IllegalStateException invalid) {
            return new ApproveEnrollmentResult.InvalidTransition();
        }

        boolean saved = repository.saveApprovedIfVersionMatches(
            approved, current.version(), command.reason()
        );
        if (!saved) return new ApproveEnrollmentResult.Conflict();

        return new ApproveEnrollmentResult.Approved(
            approved.id(), current.version() + 1
        );
    }
}
~~~

Application-owned ports:

~~~java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.Enrollment;
import java.util.Optional;
import java.util.UUID;

public interface EnrollmentRepository {
    Optional<LoadedEnrollment> findById(UUID id);

    // Atomic version predicate; false if version changed.
    // true only after the transaction containing the write (and outbox if any) commits.
    boolean saveApprovedIfVersionMatches(
        Enrollment updated, long expectedVersion, String reason
    );
}

public interface ApproverAccess {
    boolean canApprove(UUID actorId, UUID courseId);
}

public record LoadedEnrollment(Enrollment enrollment, long version) {}
~~~

`Clock` is a standard JDK abstraction that allows injecting `Clock.fixed(...)` in tests. The adapter must execute the version predicate atomically; if an outbox is needed, write the event in the same transaction as the transition. The use case does not call a message broker before commit.

## 10. Controller/presenter maps HTTP

Spring MVC example:

~~~java
@RestController
@RequestMapping("/enrollments")
public final class EnrollmentController {
    private final ApproveEnrollment useCase;

    public EnrollmentController(ApproveEnrollment useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/{id}/approval")
    public ResponseEntity<?> approve(
        @PathVariable UUID id,
        @RequestHeader("If-Match") String ifMatch,
        @RequestBody ApprovalRequest body,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        long version = parseStrongVersionTag(ifMatch);

        var result = useCase.execute(
            new ApproveEnrollmentCommand(
                principal.userId(), id, version, body.reason()
            )
        );

        if (result instanceof ApproveEnrollmentResult.Approved ok) {
            return ResponseEntity.ok()
                .eTag(quoteVersion(ok.newVersion()))
                .body(new ApprovalResponse(
                    ok.enrollmentId(), ok.newVersion()
                ));
        }
        if (result instanceof ApproveEnrollmentResult.NotFound) {
            return ResponseEntity.notFound().build();
        }
        if (result instanceof ApproveEnrollmentResult.Forbidden) {
            return ResponseEntity.status(403).build();
        }
        if (result instanceof ApproveEnrollmentResult.InvalidTransition) {
            return ResponseEntity.status(409).build();
        }
        return ResponseEntity.status(412).build();
    }
}
~~~

This is a Spring MVC sketch; `ApprovalRequest`, `ApprovalResponse`, `AppPrincipal`, `parseStrongVersionTag`, and `quoteVersion` must be defined. Pattern-matching `instanceof` is available from Java 16 onward. The actor must come from verified authentication middleware, not from a self-asserted client body field.

HTTP status is an adapter/API contract decision, not a domain rule:

| Status | Common meaning |
| --- | --- |
| 400 | Request has invalid syntax/shape |
| 401 | Unauthenticated |
| 403 | Authenticated but unauthorized |
| 404 | Not found (or resource hidden per security policy) |
| 409 | Business state conflict |
| 412 | `If-Match` precondition failed |
| 201 | New resource created; usually includes Location |
| 202 | Accepted for asynchronous processing, not yet completed |
| 204 | Success, no body needed |

Choose status codes according to published semantics; do not return raw SQL errors or stack traces to the client.

## 11. API DTOs are not domain entities

~~~java
public record ApprovalRequest(String reason) {}

public record ApprovalResponse(
    UUID enrollmentId,
    long version
) {}
~~~

Do not serialize `Enrollment` or a JPA entity directly to JSON: the domain may contain non-public fields; persistence entities have relations/lazy proxies/cascades; and the client contract must remain stable across schema/domain refactors. The presenter converts the application result into a response DTO. The UI can have its own screen-specific view models; do not force the frontend to depend on database entities or internal Java classes.

## 12. Validation and authorization at the right boundary

| Kind | Example | Where handled |
| --- | --- | --- |
| Protocol parsing | Path ID is not a UUID | HTTP adapter |
| Request shape | Missing reason | Request DTO/adapter |
| Authentication | Invalid signature or expired token | Middleware/auth adapter |
| Authorization | Does actor have permission on Course? | Use case via port/policy |
| Domain invariant | Enrollment must be PENDING | Domain |
| Concurrency | Is version still current? | Use case + persistence guard |
| Persistence integrity | Unique/FK/check constraints | DB adapter/schema |

Do not validate solely on the frontend. UI validation improves user experience; clients can be bypassed. Domain/use cases must enforce invariants on the server. The domain does not need to know about malformed JSON; the controller must not decide whether a transition is valid.

Some APIs choose `404` over `403` to avoid disclosing resource existence; that is a security policy that must be applied consistently. Authentication verifies the actor; authorization checks permissions on the action/resource.

In the use case example above, `NotFound` is returned before checking permissions, so a caller could distinguish a nonexistent resource from an existing one for which the actor is denied. If your threat model requires hiding existence, use an actor-scoped lookup or map both cases to the same response under a consistent policy.

## 13. UI flow does not necessarily match API endpoints

~~~mermaid
sequenceDiagram
    participant UI as Web/Mobile UI
    participant API as HTTP Adapter
    participant UC as CreateEnrollment
    participant DB as Persistence Adapter
    UI->>API: POST /courses/42/enrollments
    API->>API: Authenticate + parse
    API->>UC: CreateEnrollment command
    UC->>DB: Atomic create/reserve
    DB-->>UC: Created / duplicate / full
    UC-->>API: Application result
    API-->>UI: 201 / 200 / 409
    UI->>UI: Update view state
~~~

The UI does not need to know how many tables the use case updates. If a workflow is asynchronous and the Enrollment has not yet been created, return `202 Accepted` with an operation/status URL; do not return `201 Created` as if the resource already existed.

A Backend-for-Frontend (BFF) can aggregate data or optimize representations for web/mobile. A BFF is still an adapter; do not duplicate business rules into each UI backend.

## 14. Concurrency, ETag, and idempotency

Two administrators read Enrollment version 7 at the same time. The first approves it; the second sends a command with the stale version. The API can use conditional requests:

~~~http
GET /enrollments/enr-42

HTTP/1.1 200 OK
ETag: "7"
~~~

~~~http
POST /enrollments/enr-42/approval
If-Match: "7"
Content-Type: application/json

{ "reason": "Eligible" }
~~~

The server commits only if the version still matches; success returns `ETag: "8"`. The repository must check the version atomically (e.g., `UPDATE ... WHERE version = ?`); checking in the controller and then performing an unconditional update still suffers from race conditions.

~~~sql
UPDATE enrollments
SET status = 'APPROVED', version = version + 1
WHERE enrollment_id = :id
  AND status = 'PENDING'
  AND version = :expectedVersion;
~~~

The adapter checks the updated row count: exactly one row means success; zero rows means conflict/not-current per the contract. If an outbox is needed, insert the event in the **same transaction**. The `If-Match` parser must handle entity-tag syntax per the API contract; this example uses only a strong ETag.

Distinguish:

- **ETag/If-Match:** prevents writes based on a stale representation/version.
- **Idempotency-Key:** retries of the same command do not repeat side effects.
- **Business uniqueness:** prevents creating two Enrollments with the same business key.

If the server commits a `POST` but the response is lost, a retry may need an `Idempotency-Key` or business key to return the original result. Do not assume every `POST` is idempotent; publish key scope, payload fingerprinting, and retention window.

For an approval command, ETag prevents two writes from a stale version, yet may not suffice to return the original outcome after a timeout. If clients need to retry commands and receive the same outcome, store an operation/idempotency record keyed appropriately within the commit boundary.

## 15. Query API and command API

~~~text
GET /courses/42/enrollments?status=PENDING
  -> ListPendingEnrollments query
  -> read port / query adapter
  -> page DTO

POST /enrollments/42/approval
  -> ApproveEnrollment command
  -> domain + write repository
  -> application result
~~~

This separates reading from mutating without mandating full CQRS or event sourcing. Query projections can be optimized independently; commands must enforce invariants. Do not use an eventually consistent read model to decide permissions or capacity when the business requires strongly consistent data.

## 16. API evolution: preserve the contract without freezing the domain

The domain can evolve a finer-grained state machine without the API exposing every new internal state. Presenters can preserve older responses or release a new API version.

- Do not expose persistence column names or ORM types.
- Adding response fields is usually safer than removing/renaming published fields; strict consumers still need verification.
- Changing the meaning of a field/status is a breaking change even if the JSON schema stays identical.
- Version around contracts/consumer needs, not around every internal class.
- Error responses should have a stable schema (`code`, `message`, `correlationId`) without stack traces.
- Establish a deprecation timeline and measure consumer usage before removing endpoints.

Use cases can be split or merged internally; the public contract evolves with consumer needs and product policy, not with current Java method names.

## 17. Testing domain and use cases

Domain tests verify invariants:

~~~java
@Test
void onlyPendingEnrollmentCanBeApproved() {
    Enrollment pending = pendingEnrollment();

    Enrollment approved = pending.approve(
        Instant.parse("2026-01-01T00:00:00Z")
    );

    assertEquals(Enrollment.Status.APPROVED, approved.status());
    assertThrows(
        IllegalStateException.class,
        () -> approved.approve(Instant.now())
    );
}
~~~

Use case tests inject fake ports:

~~~java
@Test
void rejectsUnauthorizedApproverWithoutWriting() {
    FakeEnrollmentRepository repository =
        new FakeEnrollmentRepository(pendingEnrollment(), 7);

    ApproverAccess access = (actor, course) -> false;

    ApproveEnrollmentService useCase =
        new ApproveEnrollmentService(
            repository, access,
            Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC
            )
        );

    var result = useCase.execute(new ApproveEnrollmentCommand(
        managerId(), enrollmentId(), 7, "reason"
    ));

    assertInstanceOf(
        ApproveEnrollmentResult.Forbidden.class, result
    );
    assertEquals(0, repository.writeCount());
}
~~~

Fixture helpers such as `FakeEnrollmentRepository`, `pendingEnrollment`, and ID factories are defined by the test suite. This test proves the use case does not write when unauthorized; it does **not** prove HTTP returns 403 or that the database enforces optimistic locking.

## 18. Testing the API contract and persistence adapter

**HTTP integration tests** should verify:

- Missing token → 401, use case is not called.
- Invalid path ID → 400.
- Unauthorized → 403 (or 404 if policy hides the resource).
- Invalid transition → 409.
- Stale `If-Match` → 412 per contract.
- Success → exact body, `ETag`, and `Location`.
- Infrastructure errors → error handler does not leak SQL/stack traces.

**Persistence/concurrency tests** use a real database and two connections:

1. Seed Enrollment at version 7, status `PENDING`.
2. Concurrently issue two approve commands with `expectedVersion` 7.
3. Only one command commits.
4. Read back on a new connection: `APPROVED`, version 8.
5. If using an outbox, only one event was committed.

Fault injection: force the outbox insert to fail; verify the Enrollment update rolls back if both changes belong to the same atomic contract.

If replacing raw SQL with an ORM, run the same repository contract suite to verify versioning, mapping, transactions, and error semantics. An in-memory fake does not prove real locking/rollback.

## 19. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Controller contains business rules | HTTP becomes the only channel that understands the business | Move policy into domain/use case |
| One endpoint per internal method | Clients must know implementation sequence | Design API around resources/intent |
| PATCH allows setting any status freely | Bypasses transition policy | Guarded command endpoint |
| Use case accepts `HttpServletRequest` | Application depends on framework | Command DTO and input port |
| Returning JPA entities directly | Leaks schema, proxies, sensitive data | Response DTO/presenter |
| Domain decides HTTP status | Domain knows the protocol | Map result in adapter |
| Checking permissions only in the UI | Can be bypassed | Server-side authorization |
| Checking version only in controller | Race between check and write | Atomic version predicate |
| Retrying POST without idempotency | Duplicate side effects | Idempotency key/business key |
| GET causes side effects | Breaks semantics/caching | Appropriate method/command |
| Catching all errors into 404 | Masks DB failures | Clear error taxonomy |
| Sharing one DTO across UI, DB, and domain | Changes ripple across the system | Boundary-specific DTOs |

## 20. Endpoint design process

1. Identify actors and goals: who wants to do what on which object?
2. Discover resources/lifecycles: does the outcome have its own identity and history?
3. Write invariants and postconditions when reporting success.
4. Choose URI, method, request, response, status, headers, and retry semantics.
5. Define application commands/queries free of framework types.
6. Keep authorization and transition policies inside application/domain.
7. Build controllers/presenters strictly to parse, authenticate, map, invoke input ports, and map results.
8. Use separate DTOs; never return domain aggregates/ORM entities.
9. Protect concurrency/idempotency where needed.
10. Test domain, use cases, API contracts, and persistence integration.

## 21. Short exercises

**Exercise 1.** An API has `PATCH /enrollments/42` with `status: APPROVED`. What are the risks?

*Hint:* The client is choosing the state directly; authorization, transitions, versioning, and auditing are needed. Consider a command endpoint.

**Exercise 2.** A use case is called from HTTP and a queue worker. Do you need two domain services?

*Hint:* No, if the goal and policy are the same. Two inbound adapters verify their respective identity/producer and call the same input port.

**Exercise 3.** When is `/enrollments/42/approvals` more appropriate than `/enrollments/42/approve`?

*Hint:* When Approval has its own identity/lifecycle/history. If it is purely a transition command, an action endpoint is also reasonable.

**Exercise 4.** The server enqueues a workflow and returns `201` even though the Enrollment has not been created yet. Is this accurate?

*Hint:* No, if `201` implies the resource already exists. `202` with an operation/status resource can be returned instead.

**Exercise 5.** Why is checking `If-Match` in the controller insufficient?

*Hint:* Race condition between check and write. The repository must execute an atomic version predicate.

**Exercise 6.** The UI hides the approve button for non-managers. Does the use case still need authorization?

*Hint:* Yes. The UI is not a security boundary.

## 22. Review checklist

- Do URIs clearly express resources/relationships or actions?
- Do HTTP methods match semantics; is GET free of side effects?
- Do clients have to call internal steps one by one to complete a business action?
- Are use cases independent of HTTP frameworks and protocol DTOs?
- Does the controller only parse/authenticate/map/invoke/present?
- Does the domain hold invariants while application orchestrates policies and ports?
- Are request/response DTOs separated from domain/persistence models?
- Is error/status mapping stable without leaking sensitive data?
- Does version/`If-Match` protect concurrent updates?
- Do `POST` retries have appropriate idempotency/business keys?
- Do incomplete workflows use `202`/status resources?
- Does the UI merely reflect server outcomes rather than deciding success itself?
- Do tests cover auth, serialization, status codes, and persistence?
- Does API versioning reflect contract changes rather than internal refactors?

## 23. Summary

**Resource-oriented endpoints** answer which representation a client accesses or modifies. **Goal-driven use cases** answer what action the application must execute and which invariants must hold. They collaborate through adapters rather than replacing each other.

In Clean Architecture:

- Endpoints belong to inbound adapters, translating requests into commands/queries.
- Use cases orchestrate policies and ports independently of frameworks.
- Domain entities enforce invariants; persistence adapters protect transactions/concurrency.
- Presenters transform application results into HTTP responses; UIs turn responses into view state.
- API contracts are designed around consumer needs and resource lifecycles, never by copying internal method names.

A good API is intuitive in terms of resources and HTTP semantics while clearly expressing business goals, without forcing clients to know the application’s internal structure. When endpoints, use cases, and the domain keep their proper responsibilities, you can swap UIs, frameworks, or databases without changing published business commitments.
