# Keeping HTTP Codes, Headers, Cookies, and Sessions in Communication Adapters

HTTP is an **outer-ring** protocol. Status codes, headers, cookies, request/response objects, and web framework APIs help browsers and servers exchange data; they are not the language of business policy. In Clean Architecture, an **HTTP adapter** receives those details, converts them into neutral inputs for the Application, and turns Use Case outcomes into HTTP responses.

A Use Case should understand “learner A wants to enroll in course B” and outcomes like “enrolled”, “course not found”, or “unauthorized”. It does not need to know that the request used `POST`, what the cookie is named, how the `Authorization` header is formatted, or whether to return `409` or `403`.

This lesson belongs to the **APIs and User Interfaces** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module aims to separate business policy from interfaces, databases, and frameworks under the **Dependency Rule**, using Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests. This lesson focuses on **“Keeping HTTP codes, headers, cookies, and sessions in communication adapters”**.

## 1. The HTTP adapter is a two-way boundary

~~~mermaid
flowchart LR
    CLIENT["Browser / API Client"] --> HTTP["HTTP Adapter<br/>Controller / Filter"]
    HTTP --> INPUT["EnrollLearnerUseCase<br/>Input Port"]
    INPUT --> UC["EnrollLearnerInteractor"]
    UC --> DOMAIN["Enrollment / Course<br/>Domain"]
    UC --> PORT["Enrollment Port"]
    PORT --> DB["Persistence Adapter"]
    UC --> RESULT["Application Result"]
    RESULT --> HTTP
    HTTP --> RESPONSE["HTTP Status / Headers / JSON / Cookie"]
    RESPONSE --> CLIENT
~~~

The adapter handles:

- **Inbound:** reading method, path, query, headers, cookies, body, and authenticated identity; parsing protocol formats; constructing Application input.
- **Outbound:** receiving the Application result; choosing status codes; building response DTOs; setting headers/cookies; serializing the body.

The Application receives only **data meaningful to the Use Case** and returns **outcomes meaningful to the caller**. Never pass `HttpServletRequest`, `ResponseEntity`, `HttpHeaders`, `Cookie`, or `SecurityContextHolder` across the boundary.

## 2. HTTP details and neutral data

| HTTP detail | Handled in adapter | Can be converted to |
| --- | --- | --- |
| POST /courses/{id}/enrollments | Route/method mapping | courseId |
| JSON request body | Deserialize, syntactic validation | EnrollLearnerCommand |
| Cookie `__Host-session=...` | Read cookie, extract credential | Actor identity or SessionCredential |
| Authorization: Bearer ... | Parse scheme/token, verify | Principal/actor identity |
| If-Match: "v7" | Parse ETag | expectedVersion = 7 |
| Accept-Language | Content negotiation | Locale if required by application policy |
| X-Request-Id | Correlation/tracing | Neutral request context if needed for audit |
| Cache-Control, ETag | HTTP cache policy | Version/cache metadata if needed |
| Set-Cookie | Build cookie and security flags | Session credential issued by application |

Not every header needs to enter the Application. Tracing IDs can stay in logging context; `If-Match` can become an expected version; language may serve only the Presenter. **Pass only data actually needed for Use Case decisions.**

## 3. Domain and Application do not import web frameworks

~~~java
// ANTI-PATTERN: Application depends on Spring Web.
public class EnrollLearnerService {
    public ResponseEntity<?> enroll(
            HttpServletRequest request, String courseId) {
        String session = request.getHeader("X-Session");
        // Read cookie/header, check permissions, write to database...
        return ResponseEntity.status(201).build();
    }
}
~~~

Even though the class is named `Service`, the Use Case still depends on Spring MVC, header names, status codes, and the framework’s request context. If you switch to a CLI, message consumer, or GraphQL, the business logic would have to be rewritten.

The right approach: **Controllers/Filters translate the protocol**, and the Use Case accepts plain Java input. The Dependency Rule is enforced by import direction, not by renaming classes.

## 4. Application contract: actor and command, not HTTP request

Consider a learner enrolling in a course. The Application needs to know **who is acting** and **which course**; it does not need to know whether the actor was identified via a cookie or a bearer token.

~~~java
// application/model/LearnerId.java
package com.acme.learning.application.model;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("LEARNER_ID_REQUIRED");
        }
        value = value.trim();
    }
}
~~~

~~~java
// application/model/EnrollLearnerCommand.java
package com.acme.learning.application.model;

public record EnrollLearnerCommand(
        LearnerId actorId,
        String courseId) {}
~~~

~~~java
// application/model/EnrollLearnerResult.java
package com.acme.learning.application.model;

public sealed interface EnrollLearnerResult
        permits EnrollLearnerResult.Enrolled,
                EnrollLearnerResult.CourseNotFound,
                EnrollLearnerResult.AlreadyEnrolled,
                EnrollLearnerResult.Forbidden,
                EnrollLearnerResult.CourseFull {
    record Enrolled(String enrollmentId) implements EnrollLearnerResult {}
    record CourseNotFound() implements EnrollLearnerResult {}
    record AlreadyEnrolled() implements EnrollLearnerResult {}
    record Forbidden() implements EnrollLearnerResult {}
    record CourseFull() implements EnrollLearnerResult {}
}
~~~

`LearnerId` is a neutral identifier, not a cookie, session ID, or Spring `Authentication`. If the Use Case needs to check whether the actor is permitted to perform the operation, that policy must still be enforced inside Application/Domain using the identity and required ports.

## 5. Input port and Interactor

~~~java
// application/port/in/EnrollLearnerUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface EnrollLearnerUseCase {
    EnrollLearnerResult execute(EnrollLearnerCommand command);
}
~~~

~~~java
// application/port/out/EnrollCoursePort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.LearnerId;

public interface EnrollCoursePort {
    EnrollmentAttempt enroll(LearnerId learnerId, String courseId);
}
~~~

~~~java
// application/port/out/EnrollmentAttempt.java
package com.acme.learning.application.port.out;

public sealed interface EnrollmentAttempt
        permits EnrollmentAttempt.Created,
                EnrollmentAttempt.MissingCourse,
                EnrollmentAttempt.Duplicate,
                EnrollmentAttempt.Full {
    record Created(String enrollmentId) implements EnrollmentAttempt {}
    record MissingCourse() implements EnrollmentAttempt {}
    record Duplicate() implements EnrollmentAttempt {}
    record Full() implements EnrollmentAttempt {}
}
~~~

~~~java
// application/usecase/EnrollLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.EnrollLearnerUseCase;
import com.acme.learning.application.port.out.*;

public final class EnrollLearnerInteractor
        implements EnrollLearnerUseCase {
    private final EnrollCoursePort enrollments;

    public EnrollLearnerInteractor(EnrollCoursePort enrollments) {
        this.enrollments = enrollments;
    }

    @Override
    public EnrollLearnerResult execute(EnrollLearnerCommand command) {
        if (command == null || command.actorId() == null ||
                command.courseId() == null ||
                command.courseId().isBlank()) {
            throw new IllegalArgumentException("INVALID_COMMAND");
        }

        EnrollmentAttempt attempt = enrollments.enroll(
                command.actorId(), command.courseId().trim());

        if (attempt instanceof EnrollmentAttempt.Created created) {
            return new EnrollLearnerResult.Enrolled(created.enrollmentId());
        }
        if (attempt instanceof EnrollmentAttempt.MissingCourse) {
            return new EnrollLearnerResult.CourseNotFound();
        }
        if (attempt instanceof EnrollmentAttempt.Duplicate) {
            return new EnrollLearnerResult.AlreadyEnrolled();
        }
        if (attempt instanceof EnrollmentAttempt.Full) {
            return new EnrollLearnerResult.CourseFull();
        }
        throw new IllegalStateException("UNHANDLED_ENROLLMENT_ATTEMPT");
    }
}
~~~

Neither the port nor the Interactor takes `HttpServletRequest`, `Cookie`, `HttpStatus`, or `ResponseEntity` parameters. The same Use Case can be invoked from an HTTP Controller, CLI, or message handler.

The example omits loading the Course and checking authorization to stay focused on the boundary. A real system must protect capacity/duplicates with an appropriate transaction, constraint, or concurrency policy.

## 6. Controller translates HTTP into Application input

The controller accepts a request DTO, obtains the actor verified by the authentication boundary, and calls the input port.

~~~java
// adapter/in/web/dto/EnrollLearnerHttpRequest.java
package com.acme.learning.adapter.in.web.dto;

public record EnrollLearnerHttpRequest(String courseId) {}
~~~

~~~java
// adapter/in/web/AuthenticatedActor.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.LearnerId;

public record AuthenticatedActor(LearnerId learnerId) {}
~~~

~~~java
// adapter/in/web/EnrollmentHttpResponse.java
package com.acme.learning.adapter.in.web;

public record EnrollmentHttpResponse(String enrollmentId) {}
~~~

~~~java
// adapter/in/web/EnrollLearnerController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.adapter.in.web.dto.EnrollLearnerHttpRequest;
import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.EnrollLearnerUseCase;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses")
public final class EnrollLearnerController {
    private final EnrollLearnerUseCase useCase;

    public EnrollLearnerController(EnrollLearnerUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/{courseId}/enrollments")
    public ResponseEntity<?> enroll(
            @PathVariable String courseId,
            @RequestBody EnrollLearnerHttpRequest body,
            @org.springframework.security.core.annotation.AuthenticationPrincipal
            AuthenticatedActor actor) {

        if (body == null || !courseId.equals(body.courseId())) {
            return ResponseEntity.badRequest().build();
        }

        EnrollLearnerResult result = useCase.execute(
                new EnrollLearnerCommand(actor.learnerId(), courseId));

        if (result instanceof EnrollLearnerResult.Enrolled enrolled) {
            return ResponseEntity.status(201)
                    .body(new EnrollmentHttpResponse(enrolled.enrollmentId()));
        }
        if (result instanceof EnrollLearnerResult.CourseNotFound) {
            return ResponseEntity.notFound().build();
        }
        if (result instanceof EnrollLearnerResult.AlreadyEnrolled ||
                result instanceof EnrollLearnerResult.CourseFull) {
            return ResponseEntity.status(409).build();
        }
        if (result instanceof EnrollLearnerResult.Forbidden) {
            return ResponseEntity.status(403).build();
        }
        throw new IllegalStateException("UNMAPPED_APPLICATION_RESULT");
    }
}
~~~

`@AuthenticationPrincipal` is a Spring mechanism in the inbound adapter. `AuthenticatedActor` is a neutral object created by the adapter; do not pass `Authentication` or `SecurityContext` into the Interactor.

The Controller only maps `Forbidden` to HTTP 403; it does not decide on its own whether the actor has permission. **Authentication verifies identity; business authorization checks whether the actor is permitted to perform the action on the resource.**

## 7. Status codes belong to the HTTP adapter

| Application result | Typical HTTP status | Meaning |
| --- | --- | --- |
| Enrolled | 201 Created | Enrollment resource created |
| CourseNotFound | 404 Not Found | Resource not found |
| AlreadyEnrolled | 409 Conflict | State conflict |
| CourseFull | 409 Conflict | Cannot enroll due to capacity |
| Forbidden | 403 Forbidden | Authenticated but unauthorized |
| Missing/invalid credential | 401 Unauthorized | Unauthenticated |
| Malformed JSON | 400 Bad Request | Invalid request |
| Unexpected technical error | 500 Internal Server Error | Handled by error boundary |

These are suggested mappings, not immutable laws. An API might use `422` for validation or `404` to avoid disclosing resources. **Do not put numbers like 201, 404, 409 into Domain enums**; if you switch to CLI/GraphQL, the mapping changes while the Use Case stays untouched.

When mapping grows complex, extract `EnrollLearnerHttpMapper`, `HttpStatusMapper`, or `ApiExceptionHandler`. For a simple endpoint, a switch inside the Controller may suffice; do not create a class just to wrap a single trivial line.

## 8. Request headers: parse at the boundary, pass neutral meaning

Headers may carry data needed by the Use Case, but **header names and syntax still belong to HTTP**.

For instance, `If-Match: "7"` indicates the client wants to update against version 7. The adapter parses this into `expectedVersion = 7`; the Application does not need to know the header is named `If-Match`.

~~~java
// adapter/in/web/UpdateCourseController.java — illustrative
@PutMapping("/courses/{courseId}")
public ResponseEntity<?> update(
        @PathVariable String courseId,
        @RequestHeader("If-Match") String ifMatch,
        @RequestBody UpdateCourseHttpRequest body) {

    long expectedVersion;
    try {
        expectedVersion = parseStrongVersionEtag(ifMatch);
    } catch (IllegalArgumentException ex) {
        return ResponseEntity.badRequest().build();
    }

    UpdateCourseResult result = useCase.execute(
        new UpdateCourseCommand(
            new CourseId(courseId), expectedVersion, body.title()
        )
    );

    // Adapter maps VersionConflict to 409 or 412 per the API contract.
    return responseMapper.toResponse(result);
}
~~~

The Application receives an expected version, not `If-Match`. Other headers:

- `Accept-Language`: pass locale if application policy requires it; if used only to translate HTTP messages, keep it in the Presenter.
- `X-Request-Id`: typically used for correlation/tracing; no need to pass into every command.
- `Cache-Control`, `ETag`, `Vary`: belong to the HTTP caching/presentation boundary.
- `Authorization`: the adapter verifies credentials; do not pass raw headers down to the Domain.
- `Origin`: used for CORS/CSRF policies at the web/security boundary.

**Do not pass a raw `Map<String, String> headers` into a Use Case.** That turns the Application into a disguised HTTP handler.

## 9. Cookies: the adapter manages how browsers store credentials

Cookies are an HTTP/browser mechanism. The Application does not need to know cookie names, `Path`, `SameSite`, `HttpOnly`, or `Secure`.

~~~java
// adapter/in/web/SessionCookieFactory.java
package com.acme.learning.adapter.in.web;

import org.springframework.http.ResponseCookie;
import java.time.Duration;

public final class SessionCookieFactory {
    public ResponseCookie create(String opaqueSessionId) {
        return ResponseCookie.from("__Host-session", opaqueSessionId)
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(Duration.ofHours(8))
                .build();
    }

    public ResponseCookie clear() {
        return ResponseCookie.from("__Host-session", "")
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(Duration.ZERO)
                .build();
    }
}
~~~

Key principles:

- **HttpOnly:** JavaScript cannot read the cookie; reduces risk of cookie theft via XSS, though it does not eliminate XSS.
- **Secure:** sent only over HTTPS.
- **SameSite:** mitigates certain cross-site requests; choose `Lax`, `Strict`, or `None` based on login/integration flows.
- **Path=/:** cookie applies across the host for the application.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute per browsers supporting this prefix.
- Clearing a cookie must use the same name and `Path`/`Domain` scope with which it was created.
- Do not place access tokens or session secrets in URL query strings.

Cookies usually hold an **opaque session identifier** rather than full sensitive state. Session IDs must have sufficient entropy, be rotated on login or privilege changes, and be revoked on logout/expiration. Never log secret values.

`ResponseCookie` is a Spring type and belongs only in the adapter. Use Cases do not return `ResponseCookie` or `Set-Cookie` headers.

## 10. Sessions separated from cookies and frameworks

A cookie is only a transport carrier for a credential. Sessions may be managed in a database, Redis, or another store.

~~~text
Browser
  └─ Cookie __Host-session=<opaque-id>
       ↓
SessionAuthenticationFilter (HTTP/Security adapter)
  ├─ reads cookie
  ├─ converts value to SessionCredential
  ├─ calls ResolveSessionUseCase
  └─ if valid: creates AuthenticatedActor principal
       ↓
Controller
  └─ calls EnrollLearnerUseCase(actorId, courseId)
~~~

If the Application owns session lookup rules, it can define a neutral credential:

~~~java
// application/model/SessionCredential.java
package com.acme.learning.application.model;

public record SessionCredential(String value) {
    public SessionCredential {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("SESSION_CREDENTIAL_REQUIRED");
        }
    }
}
~~~

~~~java
// application/port/in/ResolveSessionUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface ResolveSessionUseCase {
    SessionResolution execute(SessionCredential credential);
}
~~~

~~~java
// application/model/SessionResolution.java
package com.acme.learning.application.model;

public sealed interface SessionResolution
        permits SessionResolution.Authenticated,
                SessionResolution.Invalid {
    record Authenticated(LearnerId learnerId) implements SessionResolution {}
    record Invalid() implements SessionResolution {}
}
~~~

The filter reads the cookie and calls the verification Use Case; if valid, it constructs the principal for Spring Security. **Spring `SecurityContext` stops at the adapter**; the Controller receives only the translated actor.

Many applications let middleware/framework verify sessions and attach the principal without a separate `ResolveSessionUseCase`. Either way, inner contracts never accept `Cookie` or `HttpServletRequest`.

## 11. Authentication, authorization, and CSRF

- **Authentication:** whom does the credential/session belong to? Is the cookie valid, expired, or revoked?
- **Authorization:** is the authenticated actor allowed to perform this action on this resource?
- **CSRF:** can a browser be tricked into sending an unintended request that automatically carries cookies?

| Situation | Typical HTTP response | Meaning |
| --- | --- | --- |
| No cookie/credential | 401 | Unauthenticated |
| Expired/invalid session | 401 | Credential is no longer valid |
| Valid actor who does not own the Course | 403 or 404 per policy | Unauthorized |
| Valid actor, resource does not exist | 404 | Not found |
| Valid actor, conflicting state | 409 | Conflict |

Some APIs intentionally return `404` instead of `403` to avoid disclosing resource existence. That is a security/API policy decision that must remain consistent; it does not mean skipping authorization checks in the Use Case.

For cookie-based authentication:

- State-changing requests require appropriate CSRF defenses, such as CSRF tokens and/or `Origin`/`Referer` checks according to the threat model.
- `SameSite` is defense in depth, not a replacement for all CSRF protections.
- CORS is not authorization; allow only necessary origins.
- Never enable `Access-Control-Allow-Credentials: true` together with a wildcard origin.
- Never use `GET` to mutate data.
- Logout must revoke the session in the store **and** return an expired cookie.
- `HttpOnly` does not eliminate XSS; output encoding, CSP, and injection defenses are still required.
- Never write session IDs/cookies to logs or traces.

These mechanisms belong in the web/security adapter and deployment configuration. The Domain does not need to know the CSRF header name, yet the Use Case still needs to check permissions against actor identity.

## 12. Response status, headers, and body at the outbound boundary

The Application may return `Enrolled(enrollmentId)`. The HTTP adapter builds the status, JSON DTO, and `Location` header. When versioning exists, the adapter can set `ETag`; caching policy sets `Cache-Control`/`Vary`; login/logout sets `Set-Cookie`.

Do not let a Use Case return:

~~~java
// ANTI-PATTERN
return ResponseEntity.status(201)
        .header("Location", "/enrollments/" + enrollmentId)
        .body(dto);
~~~

Instead, a Presenter/HTTP mapper converts the Application result:

~~~java
// HTTP adapter — illustrative
public ResponseEntity<EnrollmentHttpResponse> toHttpResponse(
        EnrollLearnerResult result) {
    if (result instanceof EnrollLearnerResult.Enrolled value) {
        return ResponseEntity.status(201)
                .header("Location", "/enrollments/" + value.enrollmentId())
                .body(new EnrollmentHttpResponse(value.enrollmentId()));
    }
    if (result instanceof EnrollLearnerResult.AlreadyEnrolled) {
        return ResponseEntity.status(409).build();
    }
    throw new IllegalArgumentException("UNSUPPORTED_RESULT");
}
~~~

You do not need a class for every header. Extract a mapper when rules repeat or the Controller grows bulky. **Do not pass `HttpHeaders` into the Application for convenience.**

## 13. Exception boundary: HTTP errors differ from business outcomes

| Error source | Handled at boundary |
| --- | --- |
| Unparseable JSON | HTTP adapter returns 400 |
| Missing/expired session | Security adapter returns 401 |
| Use Case returns Forbidden | HTTP mapper returns 403/404 per policy |
| Version conflict | Mapped to 409/412 per API |
| DB unavailable | Error boundary returns 503/500 per operations policy |
| Unexpected bug | 500, log correlation ID; never leak stack trace |

Do not catch every exception and return `400`. Do not create `HttpException(404)` inside the Domain. Domain/Application use results or domain-meaningful exceptions; the adapter decides protocol and response codes.

If a technical failure occurs, do not disguise it as `CourseNotFound`. If the Use Case rejects because the actor lacks permission, do not treat it as a request parsing error. **Classify errors where sufficient context exists and without losing their meaning.**

## 14. Other interfaces sharing the same Use Case

~~~mermaid
flowchart TB
    HTTP["HTTP Controller"] --> PORT["EnrollLearnerUseCase"]
    CLI["CLI Adapter"] --> PORT
    MSG["Message Consumer"] --> PORT
    PORT --> UC["EnrollLearnerInteractor"]
    UC --> DOMAIN["Domain Policy"]
    UC --> DB["Output Ports"]
~~~

The HTTP Controller parses paths/bodies/cookies and maps statuses/headers. The CLI adapter parses arguments and produces exit codes. The message consumer deserializes events, verifies provenance, and acks/nacks per broker semantics. **The Use Case keeps the exact same input/output contract.**

Do not change Application results to `HttpStatus` just because all current callers are HTTP. If another interface is added later, mapping changes only in its adapter.

## 15. Testing each boundary

| Test | What to verify | What it does not prove |
| --- | --- | --- |
| Use Case unit test | Policy with actor ID and fake ports | Cookies/framework work |
| Controller test | Routes, JSON, status, response headers | Full authorization on every call path |
| Security/filter test | Valid, invalid, expired, revoked cookies | Durable production session store |
| Cookie test | HttpOnly, Secure, SameSite, Path, expiry | Identical behavior across all browser versions |
| Session integration test | Create/lookup/revoke sessions, rotation | Business Use Case correctness |
| Architecture test | Domain/Application do not import HTTP/Spring | Production API contract correctness |

Example pure mapping test:

~~~java
@Test
void mapsAlreadyEnrolledToConflict() {
    var mapper = new EnrollLearnerHttpMapper();

    var response = mapper.toHttpResponse(
        new EnrollLearnerResult.AlreadyEnrolled()
    );

    assertEquals(409, response.getStatusCode().value());
}
~~~

This is an HTTP adapter test, not a Use Case test. For real sessions/cookies, integration tests against the corresponding security configuration are needed; unit tests checking cookie strings do not prove browsers will send cookies in every context.

Architecture tests should block `org.springframework.web`, `jakarta.servlet`, `ResponseEntity`, `Cookie`, and `SecurityContext` in Domain/Application. An import rule helps protect the Dependency Rule as the codebase grows.

## 16. Common anti-patterns

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Use Case takes `HttpServletRequest` | Framework leak | Controller translates to Application command |
| Domain returns `ResponseEntity` | HTTP becomes policy | Plain result and HTTP mapper |
| Application compares status 409 | Coupled to protocol | `AlreadyEnrolled` result |
| Domain reads cookies | Mixes transport with business logic | Security adapter verifies session |
| Use Case takes all headers | Application becomes HTTP handler | Pass only needed data |
| Controller decides ownership | Authorization in wrong layer | Use Case/Domain checks actor-resource |
| Raw `SecurityContext` in Interactor | Framework coupling | Neutral principal/ActorId |
| Token in URL | Leaks via logs/history/referrer | Secure cookie or Authorization header |
| Cookie missing proper Secure/HttpOnly | Increases theft risk | Cookie flags per threat model |
| SameSite replaces all CSRF defenses | Misunderstood guarantee | Complete CSRF/origin policy |
| Returning 404 for every exception | Hides system errors | Source-based error mapping |
| Catch-all converts to 400 | Bugs/DB outages treated as client error | Typed exception boundary |
| Using GET to mutate data | Cache/prefetch may trigger side effects | Appropriate methods like POST/PUT/DELETE |
| Logging cookies/session IDs | Credential leak | Redact, log correlation ID |
| Application creates cookies itself | HTTP leakage | Adapter creates `Set-Cookie` |

## 17. Review checklist

- [ ] Domain/Application do not import Servlet API, Spring Web, `ResponseEntity`, `Cookie`, or `SecurityContext`.
- [ ] Controller/Filter parses HTTP and builds neutral inputs.
- [ ] Application commands contain necessary actor/resource identity, never raw requests.
- [ ] Authentication is separated from business authorization.
- [ ] Use Case checks resource permissions rather than relying solely on Controller/UI.
- [ ] Status codes are mapped from Application results in the HTTP adapter.
- [ ] Headers are passed into Application only when values carry neutral meaning.
- [ ] Cookie names, flags, path, domain, and expiry reside in adapter/config.
- [ ] Session credentials are verified, expired, rotated, and revoked per policy.
- [ ] Cookie-based unsafe requests have appropriate CSRF defenses.
- [ ] Response headers/bodies are created at the outbound boundary.
- [ ] Technical exceptions and business results are distinguished.
- [ ] Logs/traces do not contain cookies, tokens, or session secrets.
- [ ] Use Case unit tests, controller/security/cookie tests, and architecture tests exist.
- [ ] Integration tests cover the session store and authentication lifecycle.

## 18. Summary

Keeping HTTP status codes, headers, cookies, and sessions inside communication adapters lets the protocol evolve without disturbing business policy:

- **Controller/Filter** receives requests, parses headers/cookies, verifies sessions, and converts identity into neutral data.
- **Application** receives commands/queries and actor identity, executes Use Cases, and returns results in business terms.
- **Domain** protects invariants and business authorization without knowing HTTP or browsers.
- **HTTP presenter/mapper** turns results into status codes, response DTOs, and headers/cookies.
- **Session store and credential handling** use appropriate ports/adapters; a cookie is a transport carrier for a session credential, not a Domain model.
- **Security policy** separates authentication, authorization, CSRF, CORS, and secret protection at the proper boundaries.
- **Testing** isolates Use Cases from web frameworks while verifying HTTP/security adapters via controller, cookie, session, and architecture tests.

Before adding a parameter to a Use Case, ask: **“Is this value meaningful to the business, or does it merely describe how HTTP delivered it?”** If it is only a method, status code, header name, cookie, or framework object, keep it in the adapter and pass across the boundary only the meaning the Application actually needs.
