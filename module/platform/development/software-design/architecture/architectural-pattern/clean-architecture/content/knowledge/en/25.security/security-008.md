# Testing Denied Access, Identity Spoofing, and Privilege Escalation

An endpoint returning 403 in a test does not prove the application is secure. A request might be rejected due to missing authentication before authorization ever runs; another request might send the resource owner's `actorId` in JSON to impersonate them; or a user permitted to access one course might manage to modify a course belonging to another tenant. Security testing must verify **that identity comes from a trusted source, permissions are checked on the right resource, and denied actions produce no side effects**.

In Clean Architecture, security adapters authenticate credentials and create the actor context; Application orchestrates Use Cases; Domain protects the rules governing who may do what on which resource. This lesson belongs to the **Security** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module, focused on separating business policy from UI, databases, and frameworks under the Dependency Rule. The focus is **"Testing Denied Access, Identity Spoofing, and Privilege Escalation"**. Examples use Java 17, JUnit 5, and Spring Security in adapters; Domain/Application tests require no Spring startup.

## 1. Distinguishing Authentication and Authorization

- **Authentication:** verifies who a request belongs to; e.g., token has a valid signature, is unexpired, matches issuer/audience, or session is active.
- **Authorization:** whether an authenticated actor is permitted to perform a specific action on a specific resource.
- **Object-level authorization:** checks permissions per individual object, not just per endpoint or resource type.
- **Function-level authorization:** checks permission to perform a function, e.g., only a Course Admin may delete a course.
- **Tenant isolation:** an actor may act only on data belonging to tenants they are authorized to access.

| Scenario | Typical Outcome | What Tests Must Prove |
| --- | --- | --- |
| Missing credential | 401 Unauthorized | Authentication blocks request before Use Case |
| Invalid/expired credential | 401 Unauthorized | No valid principal is created |
| Logged in but lacking function permission | 403 Forbidden | Authorization rejects valid actor |
| Not resource owner | 403 or 404 per policy | Object-level policy is enforced |
| Resource belongs to another tenant | Often 404 to avoid disclosure | Queries are scoped by tenant |
| Valid owner | 200/204 | Valid access path still works |

Do not assert only status codes. When testing authorization, ensure the actor **is already authenticated**; if the principal is invalid, a 403 test might mistakenly be testing authentication instead.

## 2. Establishing the Trusted Source of Identity

A request may contain a session cookie, bearer token, middleware-created principal, or client-supplied fields like `actorId`, `userId`, `role`, and `tenantId` in the body/query/headers.

**Only an identity verified at the security boundary may be used as the actor context.** Never trust client-supplied `actorId`, `role`, or `tenant` to decide permissions.

~~~mermaid
flowchart LR
    CLIENT["Client credential"] --> FILTER["Authentication adapter"]
    FILTER --> VERIFY["Verify signature / expiry / issuer / session"]
    VERIFY --> PRINCIPAL["Trusted principal"]
    PRINCIPAL --> CONTROLLER["HTTP adapter"]
    CONTROLLER --> COMMAND["Use Case command + actor context"]
    COMMAND --> POLICY["Domain / Application authorization"]
    POLICY --> RESULT["Allowed / Forbidden / NotFound"]
~~~

Example neutral principal created by the adapter:

~~~java
// adapter/in/security/AuthenticatedActor.java
package com.acme.learning.adapter.in.security;

import java.util.Set;
import java.util.stream.Collectors;

import com.acme.learning.domain.security.Actor;
import com.acme.learning.domain.security.Role;

public record AuthenticatedActor(
        String actorId, String tenantId, Set<String> authorities) {
    public Actor toDomainActor() {
        var roles = authorities.stream()
                .map(Role::valueOf)
                .collect(Collectors.toUnmodifiableSet());
        return new Actor(actorId, tenantId, roles);
    }
}
~~~

Request DTO contains only the data the user is permitted to request:

~~~java
// adapter/in/web/ChangeVisibilityHttpRequest.java
package com.acme.learning.adapter.in.web;

public record ChangeVisibilityHttpRequest(String visibility) {}
~~~

Do not add `actorId`, `tenantId`, or `authorities` to the request DTO allowing clients to pick an identity. If a client sends those fields, the adapter may ignore or reject them per contract; **never overwrite the principal with request values**.

## 3. Placing Authorization in Use Cases and Domain

For example, a learner may only change the visibility of a course they own; a Course Admin may manage courses within the same tenant.

~~~java
// domain/security/Actor.java
package com.acme.learning.domain.security;

import java.util.Set;

public record Actor(String id, String tenantId, Set<Role> roles) {
    public boolean hasRole(Role role) {
        return roles != null && roles.contains(role);
    }
}
~~~

~~~java
// domain/security/Role.java
package com.acme.learning.domain.security;

public enum Role { LEARNER, COURSE_ADMIN }
~~~

~~~java
// domain/course/Visibility.java
package com.acme.learning.domain.course;

public enum Visibility { PRIVATE, PUBLIC }
~~~

~~~java
// domain/course/CourseAccessDeniedException.java
package com.acme.learning.domain.course;

public final class CourseAccessDeniedException extends RuntimeException {}
~~~

~~~java
// domain/course/Course.java — relevant policy portion
package com.acme.learning.domain.course;

import com.acme.learning.domain.security.Actor;
import com.acme.learning.domain.security.Role;

public final class Course {
    private final String id;
    private final String tenantId;
    private final String ownerId;
    private Visibility visibility;

    public Course(String id, String tenantId, String ownerId,
                  Visibility visibility) {
        this.id = id;
        this.tenantId = tenantId;
        this.ownerId = ownerId;
        this.visibility = visibility;
    }

    public boolean canBeManagedBy(Actor actor) {
        if (actor == null || !tenantId.equals(actor.tenantId())) {
            return false;
        }
        return ownerId.equals(actor.id())
                || actor.hasRole(Role.COURSE_ADMIN);
    }

    public void changeVisibility(Actor actor, Visibility next) {
        if (!canBeManagedBy(actor)) {
            throw new CourseAccessDeniedException();
        }
        this.visibility = next;
    }
}
~~~

`Actor` is an identity already verified by the adapter and converted into a neutral model. The domain does not read JWTs, cookies, or Spring `SecurityContext`.

Use Cases must still enforce permissions for every caller, including CLIs, message consumers, and batch jobs. `@PreAuthorize` annotations on controllers can be an additional layer of defense, but **do not replace policies in the business execution path**.

## 4. Scoping Queries by Tenant and Resource

If a Use Case loads a resource globally by ID and checks permissions afterward, the response might disclose resources belonging to another tenant. For policies requiring existence hiding, use tenant-scoped queries:

~~~java
// application/port/out/CourseReader.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseReader {
    Optional<Course> findByIdInTenant(String courseId, String tenantId);
}
~~~

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    void save(Course course);
}
~~~

~~~sql
SELECT *
FROM courses
WHERE course_id = :course_id
  AND tenant_id = :trusted_tenant_id;
~~~

Never use a `tenantId` taken from the request body. It must originate from the verified actor context or another trusted policy.

There are two API choices: return 404 when the resource is outside visible scope to avoid disclosing existence; or return 403 if the API is permitted to disclose that the resource exists while the actor lacks permission. Pick a consistent policy and test both responses and query scoping.

## 5. Use Case Receives the Verified Actor Context

~~~java
// application/model/ChangeCourseVisibilityCommand.java
package com.acme.learning.application.model;

import com.acme.learning.domain.security.Actor;
import com.acme.learning.domain.course.Visibility;

public record ChangeCourseVisibilityCommand(
        Actor actor, String courseId, Visibility visibility) {}
~~~

~~~java
// application/model/ChangeVisibilityResult.java
package com.acme.learning.application.model;

public sealed interface ChangeVisibilityResult
        permits ChangeVisibilityResult.Changed,
                ChangeVisibilityResult.NotFound,
                ChangeVisibilityResult.Forbidden {
    record Changed() implements ChangeVisibilityResult {}
    record NotFound() implements ChangeVisibilityResult {}
    record Forbidden() implements ChangeVisibilityResult {}
}
~~~

~~~java
// application/port/in/ChangeCourseVisibilityUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface ChangeCourseVisibilityUseCase {
    ChangeVisibilityResult execute(ChangeCourseVisibilityCommand command);
}
~~~

~~~java
// application/usecase/ChangeCourseVisibilityInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.course.Course;

public final class ChangeCourseVisibilityInteractor
        implements ChangeCourseVisibilityUseCase {
    private final CourseReader reader;
    private final CourseWriter writer;

    public ChangeCourseVisibilityInteractor(
            CourseReader reader, CourseWriter writer) {
        this.reader = reader;
        this.writer = writer;
    }

    @Override
    public ChangeVisibilityResult execute(
            ChangeCourseVisibilityCommand command) {
        var course = reader.findByIdInTenant(
                command.courseId(), command.actor().tenantId());

        if (course.isEmpty()) {
            return new ChangeVisibilityResult.NotFound();
        }

        Course target = course.get();
        if (!target.canBeManagedBy(command.actor())) {
            return new ChangeVisibilityResult.Forbidden();
        }

        target.changeVisibility(command.actor(), command.visibility());
        writer.save(target);
        return new ChangeVisibilityResult.Changed();
    }
}
~~~

This is a simplified example. Real applications must validate commands, handle versioning, and ensure the read–check–write cycle has proper concurrency control. The key point is that **authorization occurs before side effects**, and the actor comes from a trusted boundary.

## 6. Testing Domain Policies: Allowing and Denying per Object

Testing policies directly verifies rules without Spring, HTTP, or a database.

~~~java
class CourseAuthorizationTest {
    private final Course course = new Course(
            "course-7", "tenant-a", "owner-1", Visibility.PRIVATE);

    @Test
    void ownerCanManageCourse() {
        var owner = new Actor(
                "owner-1", "tenant-a", Set.of(Role.LEARNER));
        assertTrue(course.canBeManagedBy(owner));
    }

    @Test
    void anotherLearnerCannotManageCourse() {
        var other = new Actor(
                "learner-2", "tenant-a", Set.of(Role.LEARNER));
        assertFalse(course.canBeManagedBy(other));
    }

    @Test
    void adminCanManageCourseInOwnTenant() {
        var admin = new Actor(
                "admin-1", "tenant-a", Set.of(Role.COURSE_ADMIN));
        assertTrue(course.canBeManagedBy(admin));
    }

    @Test
    void adminFromAnotherTenantCannotManageCourse() {
        var admin = new Actor(
                "admin-2", "tenant-b", Set.of(Role.COURSE_ADMIN));
        assertFalse(course.canBeManagedBy(admin));
    }
}
~~~

Always test allowed cases too. If you test only denials, an implementation that always returns `false` would pass every negative test while breaking valid functionality.

## 7. Testing Use Cases: Denial Must Not Write Data

The most important test for privilege escalation verifies **no side effects occur**. A `Forbidden` response is not enough if the Use Case still persists the Course or emits an event.

~~~java
@ExtendWith(MockitoExtension.class)
class ChangeCourseVisibilityInteractorTest {
    @Mock CourseReader reader;
    @Mock CourseWriter writer;

    @Test
    void rejectsAnotherLearnerWithoutSavingCourse() {
        var actor = new Actor(
                "learner-2", "tenant-a", Set.of(Role.LEARNER));
        var course = new Course(
                "course-7", "tenant-a", "owner-1", Visibility.PRIVATE);

        when(reader.findByIdInTenant("course-7", "tenant-a"))
                .thenReturn(Optional.of(course));

        var useCase = new ChangeCourseVisibilityInteractor(reader, writer);
        var result = useCase.execute(new ChangeCourseVisibilityCommand(
                actor, "course-7", Visibility.PUBLIC));

        assertInstanceOf(ChangeVisibilityResult.Forbidden.class, result);
        verify(writer, never()).save(any());
    }

    @Test
    void hidesCourseOutsideActorTenant() {
        var actor = new Actor(
                "admin-2", "tenant-b", Set.of(Role.COURSE_ADMIN));

        when(reader.findByIdInTenant("course-7", "tenant-b"))
                .thenReturn(Optional.empty());

        var useCase = new ChangeCourseVisibilityInteractor(reader, writer);
        var result = useCase.execute(new ChangeCourseVisibilityCommand(
                actor, "course-7", Visibility.PUBLIC));

        assertInstanceOf(ChangeVisibilityResult.NotFound.class, result);
        verify(writer, never()).save(any());
    }
}
~~~

If the Use Case also invokes `EventPublisher`, `PaymentPort`, or `AuditPort`, denial tests must also verify that business side-effect ports are not called. A security audit event for "attempt denied" may be logged per design, but distinguish it from a successful business state transition.

## 8. Testing Identity Spoofing at the HTTP Adapter

The controller derives the actor from the principal created by security middleware, not from the request body.

~~~java
@RestController
@RequestMapping("/courses")
class ChangeCourseVisibilityController {
    private final ChangeCourseVisibilityUseCase useCase;

    ChangeCourseVisibilityController(ChangeCourseVisibilityUseCase useCase) {
        this.useCase = useCase;
    }

    @PutMapping("/{courseId}/visibility")
    ResponseEntity<Void> change(
            @PathVariable String courseId,
            @RequestBody ChangeVisibilityHttpRequest body,
            @AuthenticationPrincipal AuthenticatedActor principal) {

        Actor actor = principal.toDomainActor();
        var command = new ChangeCourseVisibilityCommand(
                actor, courseId, Visibility.valueOf(body.visibility()));

        var result = useCase.execute(command);
        if (result instanceof ChangeVisibilityResult.Changed) {
            return ResponseEntity.noContent().build();
        }
        if (result instanceof ChangeVisibilityResult.NotFound) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.status(403).build();
    }
}
~~~

The request DTO contains only allowed fields:

~~~java
public record ChangeVisibilityHttpRequest(String visibility) {}
~~~

Test with principal `learner-2` while the body tries sending `actorId=owner-1`. Whether the JSON binder ignores or rejects unknown fields, the request **must never execute as the owner**.

~~~java
@WebMvcTest(ChangeCourseVisibilityController.class)
class ChangeCourseVisibilityControllerTest {
    @Autowired MockMvc mvc;
    @MockBean ChangeCourseVisibilityUseCase useCase;

    @Test
    void bodyCannotReplaceAuthenticatedActor() throws Exception {
        when(useCase.execute(any()))
                .thenReturn(new ChangeVisibilityResult.Forbidden());

        var principal = new AuthenticatedActor(
                "learner-2", "tenant-a", Set.of("LEARNER"));

        mvc.perform(put("/courses/course-7/visibility")
                .with(authentication(new UsernamePasswordAuthenticationToken(
                        principal, null,
                        List.of(new SimpleGrantedAuthority("ROLE_LEARNER")))))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"visibility":"PUBLIC","actorId":"owner-1"}
                    """))
            .andExpect(status().isForbidden());

        var captor = ArgumentCaptor.forClass(
                ChangeCourseVisibilityCommand.class);
        verify(useCase).execute(captor.capture());
        assertEquals("learner-2", captor.getValue().actor().id());
    }
}
~~~

This illustrates Spring Security test support; real projects must configure their exact principal type and custom `Authentication`. If the endpoint rejects unknown JSON fields, assert 400; the requirement is never using the spoofed field as the actor.

## 9. Testing Authentication and Authorization Separately

**Authentication tests**

- Missing credential → 401.
- Invalid signature, wrong issuer/audience, or expired token → 401.
- Revoked session → fails to create a valid principal.
- Principal is created only after middleware verifies credentials.

**Authorization tests**

- Valid principal lacking role → 403.
- Appropriate role but resource belongs to another tenant → 404 or chosen policy.
- Same tenant but not the owner → 403.
- Owner or properly scoped admin → succeeds.
- Actor sends fake ID/role/tenant in body → does not change actor context.

When testing authorization, always set up a valid principal. If using `@WithMockUser` when the application expects a custom `AuthenticatedActor`, the test may fail during principal casting and never run the policy at all. Use the right test principal type or a custom `Authentication` factory.

## 10. Testing Object-Level and Function-Level Authorization

An endpoint with role checks can still suffer from IDOR (Insecure Direct Object Reference): a valid user changes `courseId` in the URL to access someone else's object.

| Actor | Resource | Action | Expected |
| --- | --- | --- | --- |
| Tenant A owner | Own Tenant A course | Change visibility | Allow |
| Other Tenant A learner | Tenant A course | Change visibility | Deny |
| Tenant A admin | Tenant A course | Change visibility | Allow |
| Tenant B admin | Tenant A course | Change visibility | Deny |
| Tenant A learner | Tenant B course | Change visibility | 404 per tenant policy |
| Tenant A learner | Tenant A course | Delete course | Deny if missing function permission |
| Anonymous | Private course | Change visibility | 401 |

Do not test only `GET /courses/{id}`. Test every sensitive action: reading details, downloading files, editing, deleting, publishing, exporting, changing owner, and accessing nested resources. Another endpoint may omit object policies even when the first endpoint is properly protected.

For lists, queries must scope by tenant/permissions before pagination. Never load all data and merely hide a subset in the UI.

## 11. Verifying Permissions Are Not Bypassed Through Other Adapters

The same Use Case can be called from HTTP, CLI, scheduler, or message consumers. If authorization lives only in controller annotations, other callers can bypass it.

- Invoke the Use Case with an insufficiently privileged actor and verify denial.
- Invoke the same Use Case via HTTP and verify the adapter maps outcomes properly.
- If consumer/batch adapters exist, test that they build the actor context from trusted sources and do not accept arbitrary roles from message payloads.

`@PreAuthorize` can block early at the adapter, yet owner/tenant/resource policies must still be enforced inside the Use Case/Domain or a policy service called by the Use Case.

## 12. Subtle Scenarios to Test

- **Role escalation:** client sends role `COURSE_ADMIN`; actor context still derives from verified credentials.
- **Tenant switching:** client sends a different `tenantId`; queries still scope by the trusted tenant.
- **IDOR:** swap resource ID with another user's guessable ID; policy is still enforced.
- **Stale authorization:** role/ownership is revoked after token issuance; system has expiry/revocation mechanisms or re-checks for sensitive actions.
- **Mass assignment:** body sends `ownerId`, `status`, `approved`, `tenantId`; DTO allowlist prevents writing those fields directly into the Domain.
- **Confused deputy:** backend holds broad service account privileges without checking the end actor; Use Case must recognize the initiator and enforce policy.
- **Race on permission change:** ownership/role may change concurrently with a write; use appropriate versioning/transactions/conditional writes.
- **Enumeration:** response/timing differences reveal resource existence; unify 403/404 policies and avoid overly detailed messages.
- **Cache leakage:** private responses are not shared across actors/tenants in caches; verify cache keys and headers properly.

## 13. Guarding Tests Against False Positives

A negative test is only valuable if it fails when authorization is removed.

- Set up an authenticated actor when testing 403.
- Use a non-owner actor in the same tenant to test horizontal escalation.
- Use an admin in another tenant to test the tenant boundary.
- Include valid-owner tests to prove the policy does not deny everything.
- Verify no writers, event publishers, or side-effect ports are called upon denial.
- Use database integration tests for tenant-scoped queries and row-level policies if the system relies on them.
- Do not assert only HTTP status; inspect the actor passed to the Use Case and verify data remains unchanged.
- Test spoofed payloads using a valid principal; do not send unauthenticated requests alone.
- When mocking Use Cases in controller tests, pair them with Use Case unit tests so real policies are exercised.
- Run mutation tests or temporarily remove authorization checks to confirm the corresponding tests genuinely fail.

## 14. Review Checklist

- [ ] Actor context is built solely from verified credentials/sessions.
- [ ] Body, query, and headers cannot set actor ID, role, or tenant.
- [ ] Authentication and authorization have separate tests.
- [ ] Negative authorization tests use an authenticated principal.
- [ ] Tests cover both owner/allowed paths and unauthorized paths.
- [ ] Object-level policies are checked per resource/action.
- [ ] Tenant scope is enforced right in queries or controlled policies.
- [ ] Use Cases/Domain protect policies rather than relying solely on controller annotations.
- [ ] Denied actions do not write data or emit business events.
- [ ] API 403/404 responses follow a consistent resource-disclosure policy.
- [ ] Tests cover role escalation, tenant switching, IDOR, and mass assignment.
- [ ] Non-HTTP adapters are tested to ensure they cannot bypass authorization.
- [ ] Integration tests exist for database-backed security queries/constraints.
- [ ] Positive controls exist so policies do not always deny.
- [ ] Security event logs include actor/resource/correlation context without logging tokens or secrets.

## 15. Summary

Security testing in Clean Architecture must verify **identity origin, permission decisions, and action consequences**:

- Security adapters verify credentials and build trusted principals.
- Controllers convert principals into actor contexts; never extract identity/role/tenant from request bodies.
- Domain/Application check permissions on the right resource and tenant for every caller.
- Persistence adapters restrict queries to the authorized access scope.
- Test authentication separately from authorization; test both valid owners and privilege-escalating actors.
- When denied, produce no business side effects; responses disclose only information permitted by policy.
- Test across multiple adapters and real databases to catch policy-bypass paths.

Final review question: **"If a valid learner swaps a course ID, sends the owner's `actorId`, or self-declares an admin role, which tests prove the system still uses the verified identity, enforces the exact resource permissions, and writes zero unauthorized changes?"** Until tests answer all three parts, the authorization boundary is not fully protected.
