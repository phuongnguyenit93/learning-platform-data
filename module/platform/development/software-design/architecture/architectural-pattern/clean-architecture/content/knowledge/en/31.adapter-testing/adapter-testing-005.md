# Testing HTTP Adapters, Status Codes, Validation, and Error Translation

An HTTP adapter is the translation boundary between the HTTP protocol and a Use Case. It receives paths, queries, headers, and JSON; validates input structure; converts the request into an Application command; and then transforms the inner result or error into status codes and response bodies according to the API contract.

In Clean Architecture, a controller should not become a place that holds business policy. It knows HTTP and DTOs; the Application knows commands, results, and ports; the Domain protects invariants. Testing an HTTP adapter needs to prove that translation across the boundary is correct: routes and methods, validation, statuses, headers, JSON, and error mapping. This lesson belongs to the **Adapter Testing** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, aimed at separating business policies from UI, databases, and frameworks according to the Dependency Rule.

The focus is **"Testing HTTP Adapters, Status Codes, Validation, and Error Translation."** Examples use Java 17, Spring MVC, Bean Validation, JUnit 5, and MockMvc.

## 1. What is an HTTP adapter responsible for?

An HTTP adapter typically performs four jobs:

1. **Receive and parse the request:** route, HTTP method, path variables, queries, headers, and body.
2. **Validate input at the boundary:** whether JSON can be parsed, whether required fields are present, and whether formats and bounds are valid.
3. **Invoke the Application:** convert DTOs into commands and pass authentication data trusted by the adapter.
4. **Build the HTTP response:** map the Application result or error into status, headers, and response body.

~~~mermaid
flowchart LR
    HTTP["HTTP request"] --> CTRL["Controller / Inbound adapter"]
    CTRL --> VALID["Parse + input validation"]
    VALID --> CMD["Application command"]
    CMD --> UC["Use Case"]
    UC --> RESULT["Application result"]
    RESULT --> MAP["HTTP response mapping"]
    MAP --> RESPONSE["Status + headers + JSON"]
~~~

An adapter should not decide rules such as "the course is full" by querying the database itself. That is a Domain/Application decision. The adapter only translates the `COURSE_FULL` result into the agreed HTTP representation, such as `409 Conflict`.

## 2. Distinguishing validation at the HTTP boundary from business rules

| Check | Example | Appropriate location |
| --- | --- | --- |
| Structure/protocol | Malformed JSON, missing body, unsupported content type | HTTP framework/adapter |
| Input format | Empty title, non-positive capacity | DTO validation in inbound adapter |
| Business rule | Course name already exists, actor lacks permission, course is full | Application/Domain |
| Final data constraint | Unique constraint, foreign key | Database adapter/database |

DTO validation rejects invalid requests before invoking the Use Case. However, do not move all business validation into annotations on request DTOs. Business rules must still be enforced when the Use Case is called from a CLI, message consumer, or another adapter.

Example course creation request:

~~~java
// adapter/in/web/CreateCourseHttpRequest.java
package com.acme.learning.adapter.in.web;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateCourseHttpRequest(
        @NotBlank(message = "TITLE_REQUIRED")
        @Size(max = 120, message = "TITLE_TOO_LONG")
        String title,

        @NotNull(message = "CAPACITY_REQUIRED")
        @Min(value = 1, message = "CAPACITY_TOO_SMALL")
        @Max(value = 5000, message = "CAPACITY_TOO_LARGE")
        Integer capacity) {}
~~~

Using `Integer` instead of `int` distinguishes a missing field (`null`) from the value `0`. Annotations only validate input shape and bounds published in the HTTP contract; the Domain must still protect invariants when invoked directly.

## 3. Application contracts contain no HTTP types

The Use Case receives a command and returns a neutral result:

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

~~~java
// application/model/CreateCourseResult.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResult
        permits CreateCourseResult.Created,
                CreateCourseResult.DuplicateName {
    record Created(String courseId) implements CreateCourseResult {}
    record DuplicateName() implements CreateCourseResult {}
}
~~~

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface CreateCourseUseCase {
    CreateCourseResult execute(CreateCourseCommand command);
}
~~~

The Application does not return `ResponseEntity`, `HttpStatus`, `ProblemDetail`, or `MethodArgumentNotValidException`. Those types belong to the HTTP adapter. As a result, the same Use Case can be invoked from HTTP, CLI, or a message consumer without faking a web request.

## 4. The controller translates requests and results

Response DTOs also belong to the adapter:

~~~java
// adapter/in/web/CourseCreatedHttpResponse.java
package com.acme.learning.adapter.in.web;

public record CourseCreatedHttpResponse(String id, String title) {}
~~~

Error responses use stable error codes rather than internal exception messages:

~~~java
// adapter/in/web/ApiErrorResponse.java
package com.acme.learning.adapter.in.web;

public record ApiErrorResponse(String code, String message) {}
~~~

The controller only maps input/output:

~~~java
// adapter/in/web/CourseHttpController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/courses")
public final class CourseHttpController {
    private final CreateCourseUseCase useCase;

    public CourseHttpController(CreateCourseUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    public ResponseEntity<?> create(
            @Valid @RequestBody CreateCourseHttpRequest request) {
        var command = new CreateCourseCommand(
                request.title().trim(), request.capacity());

        var result = useCase.execute(command);

        if (result instanceof CreateCourseResult.Created created) {
            var body = new CourseCreatedHttpResponse(
                    created.courseId(), command.title());
            return ResponseEntity
                    .created(URI.create("/api/courses/" + created.courseId()))
                    .body(body);
        }

        return ResponseEntity.status(409).body(
                new ApiErrorResponse(
                        "COURSE_NAME_EXISTS",
                        "A course with this name already exists"));
    }
}
~~~

Here:

- `201 Created` indicates that the resource was created; the `Location` header points to the new resource.
- `409 Conflict` indicates that the request is syntactically valid but conflicts with business state.
- The controller does not query a repository or decide on its own whether the name already exists.
- The response does not return a Domain object or a JPA entity.

In larger projects, a separate mapper can be extracted to keep the controller concise. That mapper still belongs to the adapter because it translates between HTTP DTOs and Application models.

## 5. Standardizing validation errors and request errors

Spring MVC can throw `MethodArgumentNotValidException` when a DTO fails Bean Validation and `HttpMessageNotReadableException` when JSON is malformed or cannot be deserialized. The HTTP adapter needs to convert them into stable responses.

~~~java
// adapter/in/web/CourseHttpExceptionHandler.java
package com.acme.learning.adapter.in.web;

import java.util.Comparator;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class CourseHttpExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiErrorResponse> invalidFields(
            MethodArgumentNotValidException ex) {
        String code = ex.getBindingResult().getFieldErrors().stream()
                .sorted(Comparator.comparing(error -> error.getField()))
                .map(error -> error.getDefaultMessage())
                .findFirst()
                .orElse("INVALID_REQUEST");

        return ResponseEntity.badRequest().body(
                new ApiErrorResponse(code, "Request validation failed"));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiErrorResponse> malformedJson(
            HttpMessageNotReadableException ex) {
        return ResponseEntity.badRequest().body(
                new ApiErrorResponse(
                        "MALFORMED_REQUEST",
                        "Request body is missing or malformed"));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiErrorResponse> unexpected(Exception ex) {
        // Log the exception at the error boundary; do not expose ex.getMessage() to clients.
        return ResponseEntity.internalServerError().body(
                new ApiErrorResponse(
                        "INTERNAL_ERROR",
                        "An unexpected error occurred"));
    }
}
~~~

In production, the error boundary needs to log with a correlation ID and preserve the cause for diagnosis. Do not log the stack trace repeatedly across the controller, Use Case, and advice. Client responses must not contain SQL, hostnames, stack traces, credentials, or provider messages.

If the API needs to return a list of multiple field errors, create a response containing `errors` with `field` and `code`, sorted deterministically. Do not let clients depend on default messages that can change across framework versions or locales.

## 6. Choosing status codes by contract, not by arbitrary exception names

| Scenario | Common HTTP status | Meaning |
| --- | --- | --- |
| Resource created successfully | `201 Created` | A new resource has been created |
| Read/update succeeded | `200 OK` or `204 No Content` | With or without response body |
| Malformed syntax/validation failure | `400 Bad Request` | Client needs to fix the request |
| Unauthenticated | `401 Unauthorized` | Valid credentials are required |
| Authenticated but lacks permission | `403 Forbidden` | Actor is not allowed |
| Not found or hidden by policy | `404 Not Found` | Resource is unavailable within API scope |
| Business state conflict | `409 Conflict` | E.g., duplicate name or version conflict |
| Unsupported Content-Type | `415 Unsupported Media Type` | Client sent an unaccepted format |
| Overloaded or temporary dependency failure | `503 Service Unavailable` | Can be retried per contract |
| Unexpected failure | `500 Internal Server Error` | Do not disclose internal details |

Status codes must reflect the API contract. Do not map every exception to `400`; database errors or bugs are not client errors. Do not return `404` for every error to mask outages.

`401` and `403` are typically produced by the security filter chain before the controller runs. Therefore, testing them requires configuring real authentication/authorization in an appropriate test slice or integration test, rather than just mocking the Use Case.

## 7. Testing the HTTP adapter with MockMvc

`@WebMvcTest` initializes the Spring MVC slice, and `MockMvc` sends requests through routing, binding, validation, serialization, and controller advice without opening a real HTTP socket. Mock the Use Case to focus on verifying the inbound adapter.

~~~java
@WebMvcTest(CourseHttpController.class)
@AutoConfigureMockMvc(addFilters = false) // Security filter chain is tested separately in Section 12.
@Import(CourseHttpExceptionHandler.class)
class CourseHttpControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    CreateCourseUseCase useCase;

    @Test
    void createsCourseAndReturnsLocation() throws Exception {
        when(useCase.execute(any()))
                .thenReturn(new CreateCourseResult.Created("course-42"));

        mvc.perform(post("/api/courses")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"title":"Clean Architecture","capacity":30}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                    "Location", "/api/courses/course-42"))
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("course-42"))
            .andExpect(jsonPath("$.title").value("Clean Architecture"));

        var captor = ArgumentCaptor.forClass(CreateCourseCommand.class);
        verify(useCase).execute(captor.capture());
        assertEquals("Clean Architecture", captor.getValue().title());
        assertEquals(30, captor.getValue().capacity());
    }
}
~~~

This test proves both the HTTP contract and the mapping from request to command. It does not test the logic of creating a `Course` inside the Use Case; that part requires separate Application/Domain tests.

## 8. Validation tests must prove the Use Case was not called

~~~java
@Test
void rejectsBlankTitleAndInvalidCapacityBeforeCallingUseCase()
        throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"   ","capacity":0}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
        .andExpect(jsonPath("$.code").exists());

    verifyNoInteractions(useCase);
}
~~~

The `verifyNoInteractions` assertion is crucial: it proves the invalid request was blocked at the HTTP boundary before the Use Case ran. If you only assert `400`, a controller could invoke the Use Case and then return an error while the test still passes.

~~~java
@Test
void rejectsMissingCapacity() throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Clean Architecture"}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(useCase);
}
~~~

## 9. Testing translation of business results into statuses and bodies

~~~java
@Test
void mapsDuplicateCourseNameToConflict() throws Exception {
    when(useCase.execute(any()))
            .thenReturn(new CreateCourseResult.DuplicateName());

    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Clean Architecture","capacity":30}
                """))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("COURSE_NAME_EXISTS"));

    verify(useCase).execute(any());
}
~~~

Other results must have corresponding tests: `CourseNotFound` usually becomes `404`; `CourseFull` may become `409`; `Forbidden` becomes `403` if the actor is already authenticated. This mapping table is part of the API contract and should be reviewed alongside business changes.

Do not assert that the controller called a specific private mapper method. Assert the final response observed by the client.

## 10. Testing malformed JSON, unsupported content types, and unsupported methods

Syntactically invalid JSON:

~~~java
@Test
void mapsMalformedJsonToBadRequest() throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("MALFORMED_REQUEST"));

    verifyNoInteractions(useCase);
}
~~~

Unsupported Content-Type:

~~~java
@Test
void rejectsUnsupportedContentType() throws Exception {
    mvc.perform(post("/api/courses")
            .contentType(MediaType.TEXT_PLAIN)
            .content("title=Clean Architecture"))
        .andExpect(status().isUnsupportedMediaType());

    verifyNoInteractions(useCase);
}
~~~

HTTP method not supported by the route:

~~~java
@Test
void rejectsUnsupportedHttpMethod() throws Exception {
    mvc.perform(get("/api/courses"))
        .andExpect(status().isMethodNotAllowed());
}
~~~

Statuses `415` and `405` may be handled by Spring MVC before controller advice runs. Tests should verify API behavior rather than forcing every framework error through the same handler.

## 11. Testing unexpected errors without leaking internal information

~~~java
@Test
void mapsUnexpectedFailureToSafeInternalError() throws Exception {
    when(useCase.execute(any()))
            .thenThrow(new IllegalStateException("database host is private"));

    mvc.perform(post("/api/courses")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Clean Architecture","capacity":30}
                """))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
        .andExpect(jsonPath("$.message")
                .value("An unexpected error occurred"))
        .andExpect(content().string(not(containsString("database host"))));
}
~~~

This test verifies the response contract, not the internal logger. Logging needs to be tested separately with an appender if there are specific operational requirements. An error for a given request should have one final place that logs the stack trace; do not log and rethrow at every layer.

## 12. Testing security statuses at the right boundary

If the API uses Spring Security:

- Requests without valid credentials typically receive `401`.
- Valid principals lacking the required authority receive `403`.
- Authorized principals accessing a resource outside their visibility scope may receive `404` per policy.

Use `WithMockUser` only when the application actually uses a compatible principal. If the application uses a custom principal, construct an `Authentication` of the exact type. For `POST`/`PUT`/`PATCH`/`DELETE`, configure CSRF in tests according to the application's policy; tests must prove the failure comes from authentication/authorization rather than the CSRF filter.

Do not mock the controller to test the security filter chain. Use `@WebMvcTest` with security configuration or `@SpringBootTest` when you need to verify the full chain.

## 13. Distinguishing adapter tests from end-to-end integration tests

| Test | What it proves | What it does not prove |
| --- | --- | --- |
| Controller unit test | Pure method mapping if invoked directly | Routing, JSON binding, validation, filter chain |
| `@WebMvcTest` + `MockMvc` | Routing, binding, validation, status, headers, serialization, advice | Real database/broker/provider |
| `@SpringBootTest` + `MockMvc` | MVC and broader application context configuration | Real socket/network |
| Random-port integration test | Real HTTP server, filter chain, and wiring | Every production behavior outside the test environment |

Use test slices to cover the HTTP contract quickly. Only add full-application integration tests for risks that require verification, such as security filter chains, CORS, serialization configuration, or exception handler wiring.

## 14. Anti-patterns to avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Controller contains business rules | Policies become coupled to HTTP | Move to Use Case/Domain |
| Application returns `ResponseEntity` | Dependency Rule is inverted | Return neutral Application results |
| Every exception becomes `400` | Hides server errors and outages | Map by cause and contract |
| Returning exception messages to clients | Leaks internal information | Use safe error codes/messages |
| Asserting only status, ignoring body/headers | Broken contracts still pass | Check status, headers, and key JSON fields |
| Testing validation without verifying Use Case | Invalid requests may have run business logic | Use `verifyNoInteractions` |
| Mocking Use Case and concluding Domain is right | Business rules remain untested | Write separate Domain/Application tests |
| Asserting call order of private helpers | Tests break easily on refactor | Assert response and side-effect contracts |
| Using `@WebMvcTest` to claim DB transactions work | Testing the wrong boundary | Write persistence integration tests |

## 15. Review checklist

- [ ] Route and HTTP method match the contract.
- [ ] DTO contains only fields clients are allowed to send.
- [ ] Bean Validation checks input shape and bounds at the boundary.
- [ ] Invalid requests do not invoke the Use Case.
- [ ] Controller converts DTO to Application command without business policy.
- [ ] Application results map to consistent status codes.
- [ ] Responses have appropriate content types, headers, and JSON schemas.
- [ ] Malformed JSON, unsupported content types, and unsupported methods are handled cleanly.
- [ ] Error responses never leak stack traces, SQL, hostnames, or secrets.
- [ ] `401` and `403` are tested with appropriate principals at the security boundary.
- [ ] HTTP adapter tests are separated from Domain, Application, and persistence tests.
- [ ] Tests focus on client-observable behavior rather than locking down implementation details.

## 16. Summary

Testing an HTTP adapter aims to protect the **contract between the HTTP protocol and the Use Case**:

- Requests are parsed and validated properly at the inbound boundary.
- The Application receives neutral commands, not HTTP types.
- Business results map cleanly to clear statuses and response bodies.
- Validation errors, malformed JSON, and unexpected failures produce safe responses.
- Tests verify statuses, headers, bodies, and whether the Use Case was or was not invoked.
- `MockMvc` verifies the MVC boundary; integration tests verify filter chains and required wiring.

Final review question: **"For valid requests, malformed requests, business conflicts, and server errors, does the client receive the published status and body, while the Use Case only executes when the request passes validation at the HTTP boundary?"** If tests answer both parts, the adapter is protecting the HTTP boundary properly.
