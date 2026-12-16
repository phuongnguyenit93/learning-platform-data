# Representing Success, Errors, and Missing Data

When calling a data API, the question is not just **"what value does the function return?"** but also **"why is there no value?"**. A request can succeed with data, succeed with an empty result set, fail to find the requested entity, or fail due to invalid input, business conflict, or system outage. If all of these cases are represented by `null`, an empty string, or an untyped exception, callers will struggle to make the right decision.

In **Data Oriented Programming (DOP)**, we favor data models that express **valid outcome possibilities**, decouple processing logic from transport representations, and minimize shared mutable state. A result type that distinguishes success, nonexistence, and failure branches lets programs handle each situation explicitly, stay testable and extensible, and avoid guessing from sentinel values.

This lesson belongs to the **Data APIs** chapter. Examples focus on a course-lookup API in a learning platform, using **Java 17** for type modeling and HTTP/JSON for communication. At the end, we connect these concepts to batch processing, memory layout, ECS, and SIMD: internal representation optimizations must never erase contract semantics at the API boundary.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **success with a value**, **success with an empty result**, **nonexistent resource**, and **failed request**.
2. Explain when to use `Optional<T>` versus a `Result<T, E>`-style type or multi-branch union.
3. Model states using `sealed interface` and `record` in Java 17, preventing contradictory field combinations.
4. Map domain results consistently to HTTP statuses and JSON; never equate every missing-data case with `404`.
5. Distinguish absent JSON fields, `null` fields, empty collections, and default values.
6. Design stable error codes, safe messages, retry hints, and version compatibility.
7. Verify success/error/missing paths with tests and recognize performance trade-offs when returning batch results.

## 2. An API Can Have Multiple Valid Outcomes

Suppose a service exposes the following APIs:

~~~text
GET /courses/C01              Fetch a single course by ID
GET /courses?category=java     List courses by filter
POST /enrollments              Enroll a learner in a course
~~~

Different situations carry different semantics:

| Request | Situation | Meaning |
| --- | --- | --- |
| `GET /courses/C01` | Course `C01` exists | Success, returns one `Course` |
| `GET /courses/C99` | Course `C99` does not exist | Lookup for a specific entity was not found |
| `GET /courses?category=rust` | Filter is valid, no matching records | **Success**, returns an empty list |
| `POST /enrollments` | Course and learner valid, enrollment succeeds | Success, may return created ID/record |
| `POST /enrollments` | `courseId` has invalid format | Bad request, input data needs fixing |
| `POST /enrollments` | Pair `(learnerId, courseId)` already exists | Conflict with current state or per idempotency policy |
| `GET /courses/C01` | Data store is experiencing an outage | Infrastructure failure; **must not** be interpreted as "course does not exist" |

For callers, two questions must always stay separate:

- **Did the operation execute successfully?**
- **If it succeeded, is result data present?**

"No results" can be a valid outcome. "Cannot determine the outcome because the system failed" is an entirely different state.

### 2.1. Do Not Use a Single `null` for Every Situation

Example of an ambiguous internal API:

~~~java
Course findCourse(String id); // When does it return null?
~~~

`null` could mean many things: course not found, malformed ID, broken database connection, lack of permission, or a developer forgetting to assign a value. Callers cannot tell them apart without extra documentation and another error-reporting mechanism.

A semantically richer contract:

~~~text
LookupCourseResult =
    Found(Course)
  | Missing(CourseId)
  | Failed(ApiError)
~~~

This is a **sum type** model: the result is **one of these variants**. We avoid creating an object with a pile of optional fields and guessing from their presence.

## 3. Three Axes to Distinguish: Operation, Presence, and Error

To design APIs properly, examine three axes:

1. **Operation outcome:** succeeded or failed.
2. **Data shape on success:** single entity, list, summary statistics, or no body per contract.
3. **Existence scope:** whether an entity with the requested key, an element in a collection, or a queried relationship exists.

For example:

~~~text
Find course by ID
  ├── FOUND       -> Course(C01, ...)
  ├── MISSING     -> No course with this ID
  └── FAILED      -> INVALID_ID / FORBIDDEN / STORAGE_UNAVAILABLE / ...

List courses by valid filter
  ├── SUCCESS     -> [Course(...), Course(...)]
  └── SUCCESS     -> []
        (no elements, yet the request succeeded)
~~~

An important rule: **"A list with zero elements" differs from "a record identifier does not exist"**. For listing APIs, `[]` is usually a valid value and should be treated as success. For lookup-by-ID APIs, having no record is usually a distinct not-found state.

### 3.1. Absent Fields, `null`, and Empty Collections

The three JSON payloads below are **not equivalent**:

~~~json
{}
~~~

~~~json
{"description": null}
~~~

~~~json
{"description": ""}
~~~

- An **absent** field can mean "not provided", "unchanged in PATCH", or "excluded from this representation".
- `null` is an explicitly present JSON value, which may mean "no description" or "clear current value", depending on the contract.
- The empty string `""` is still a string; it may be treated as a provided but empty description.
- An empty array `[]` represents a set with zero elements; it is not an error by default.

Specify in the API contract **which fields are required, which may be absent, which allow `null`**, and what happens when a client sends an empty value.

## 4. `Optional<T>`: Suitable When You Only Need "Present or Not"

In Java, `Optional<T>` fits an internal lookup where **not finding anything is normal** and no separate reason is required:

~~~java
import java.util.Map;
import java.util.Optional;

record Course(String id, String title) {}

static Optional<Course> lookup(
        Map<String, Course> courses, String id
) {
    return Optional.ofNullable(courses.get(id));
}
~~~

Callers can handle it as:

~~~java
Optional<Course> result = lookup(courses, "C01");

result.ifPresent(course ->
        System.out.println(course.title())
);
~~~

Advantage: `Optional.empty()` expresses absence more clearly than silently returning `null`.

However, the critical limitation is that **`Optional.empty()` carries no reason**. It cannot say by itself:

- The key does not exist in the data store.
- The user lacks permission to know whether that entity exists.
- The ID has not been validated.
- The data store is unreachable.

If a function merely performs a simple lookup on an already-validated `Map`, that can suffice. But never catch system failures and convert them into `Optional.empty()`, because doing so turns errors into "no data".

> **Rule of thumb:** use `Optional<T>` for *the presence of a value* once other failure modes are handled separately; use a result type with explicit error branches when callers must branch on the cause.

Also, `Map.get(key) == null` can mean either a missing key **or** a present key mapped to `null`. The example above assumes the map never stores `null` values; without that guarantee, use `containsKey` and explicit data rules.

## 5. `Result<T, E>` and Multi-Branch Union Types

A general way to represent success/failure:

~~~text
Result<T, E> =
    Ok(T)
  | Err(E)
~~~

This fits when every non-success case is modeled as `Err`. If the problem needs to distinguish **entity does not exist** from **request/system error**, use three branches:

~~~text
LookupResult<T> =
    Found(T)
  | Missing(ResourceKey)
  | Failed(ApiError)
~~~

Branching flow diagram:

~~~mermaid
flowchart TD
    A["Data query request"] --> B["Validate input"]
    B -->|Invalid| E["Failed: INVALID_ID"]
    B -->|Valid| C["Query data source"]
    C -->|Entity exists| F["Found: Course"]
    C -->|Entity absent| G["Missing: courseId"]
    C -->|Source access failure| H["Failed: STORAGE_UNAVAILABLE"]
    F --> I["Map to HTTP / JSON"]
    G --> I
    E --> I
    H --> I
~~~

Consumers must check which variant occurred before accessing the payload. For instance, you cannot call `result.data().title()` when the result belongs to the `Missing` branch.

### 5.1. Why Is a Tagged Union Better Than an Object with Optional Fields?

A weak design:

~~~json
{
  "success": true,
  "data": null,
  "error": {
    "code": "NOT_FOUND"
  }
}
~~~

Here `success=true` yet `error` is present; the contract is hard to pin down. Using an object with `data?`, `error?`, and `found?` lets the system produce nonsensical combinations like "both succeeded and failed" or "no data and no reason".

A discriminated union restricts those invalid states at compile time, especially in statically typed languages. It does not replace runtime JSON validation: clients must still validate network payloads before trusting that data matches the declared type.

## 6. Complete Java 17 Example: Three Typed Result Branches

The example below uses `sealed interface` and nested `record` types. It models a pure course-lookup function over input data, then separates HTTP/JSON conversion into an outer adapter.

Save as `CourseApiDemo.java` and run on Java 17 or higher:

~~~java
import java.util.Map;
import java.util.Objects;

public final class CourseApiDemo {
    private CourseApiDemo() {}

    public record Course(String id, String title) {
        public Course {
            id = requireText(id, "course.id");
            title = requireText(title, "course.title");
        }
    }

    public record ApiError(
            String code,
            String safeMessage,
            boolean retryable
    ) {
        public ApiError {
            code = requireText(code, "code");
            safeMessage = requireText(
                    safeMessage, "safeMessage"
            );
        }
    }

    public sealed interface LookupResult<T>
            permits LookupResult.Found,
                    LookupResult.Missing,
                    LookupResult.Failed {

        record Found<T>(T data) implements LookupResult<T> {
            public Found {
                Objects.requireNonNull(data, "data");
            }
        }

        record Missing<T>(
                String resource,
                String key
        ) implements LookupResult<T> {
            public Missing {
                resource = requireText(resource, "resource");
                key = requireText(key, "key");
            }
        }

        record Failed<T>(ApiError error)
                implements LookupResult<T> {
            public Failed {
                Objects.requireNonNull(error, "error");
            }
        }
    }

    public record HttpResponse(int status, Object body) {}

    private static String requireText(
            String raw, String field
    ) {
        String value = Objects.requireNonNull(
                raw, field
        ).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    field + " cannot be blank"
            );
        }
        return value;
    }

    // Domain function independent of HTTP.
    public static LookupResult<Course> getCourse(
            String rawId,
            Map<String, Course> catalog
    ) {
        Objects.requireNonNull(catalog, "catalog");

        if (rawId == null || rawId.isBlank()) {
            return new LookupResult.Failed<>(
                    new ApiError(
                            "INVALID_COURSE_ID",
                            "Invalid course ID",
                            false
                    )
            );
        }

        String id = rawId.strip();

        if (!catalog.containsKey(id)) {
            return new LookupResult.Missing<>(
                    "course", id
            );
        }

        Course course = catalog.get(id);
        if (course == null) {
            // Key exists but value is null: catalog contract violation.
            return new LookupResult.Failed<>(
                    new ApiError(
                            "CATALOG_INVALID",
                            "Unable to read course information",
                            false
                    )
            );
        }

        return new LookupResult.Found<>(course);
    }

    // Adapter illustrating HTTP mapping;
    // Object body is just a body model, not yet serialized JSON.
    public static HttpResponse toHttp(
            LookupResult<Course> result
    ) {
        Objects.requireNonNull(result, "result");

        if (result instanceof LookupResult.Found<?> found) {
            return new HttpResponse(
                    200, Map.of("data", found.data())
            );
        }

        if (result instanceof LookupResult.Missing<?> missing) {
            return new HttpResponse(
                    404,
                    Map.of("error", Map.of(
                            "code", "COURSE_NOT_FOUND",
                            "message", "Course not found"
                    ))
            );
        }

        if (result instanceof LookupResult.Failed<?> failed) {
            ApiError error = failed.error();
            int status = error.code().equals("INVALID_COURSE_ID")
                    ? 400 : 500;

            return new HttpResponse(
                    status,
                    Map.of("error", Map.of(
                            "code", error.code(),
                            "message", error.safeMessage(),
                            "retryable", error.retryable()
                    ))
            );
        }

        throw new IllegalStateException(
                "Unhandled result variant"
        );
    }

    public static void main(String[] args) {
        // Map.of disallows null keys/values.
        Map<String, Course> catalog = Map.of(
                "C01", new Course("C01", "Java Basics"),
                "C02", new Course("C02", "Intro to DOP")
        );

        System.out.println(
                toHttp(getCourse("C01", catalog)).status()
        ); // 200

        System.out.println(
                toHttp(getCourse("C99", catalog)).status()
        ); // 404

        System.out.println(
                toHttp(getCourse(" ", catalog)).status()
        ); // 400
    }
}
~~~

### 6.1. Where Do the Contracts Live?

- `Course` is **domain data** with two meaningful fields. The constructor ensures neither field is blank.
- `LookupResult<T>` is the **business result shape**, permitting only the defined `Found`, `Missing`, and `Failed` branches.
- `Found<T>` requires a non-`null` payload. You cannot construct a success without data in this result type.
- `Missing<T>` represents a key not found without claiming a database or authentication error.
- `Failed<T>` carries an `ApiError` with a stable code, safe message, and retry hint.
- `getCourse` only reads the supplied map; it creates no HTTP response, writes no logs, and touches no shared state.
- `toHttp` is the **transport adapter**, deciding the HTTP status and body shape. If switched to a message queue or CLI, `LookupResult` remains reusable.
- `Map.of` in `main` creates a map unmodifiable via its API, so lookups in the demo do not mutate. In a real system, define catalog lifecycle and consistency guarantees.

This model separates **nonexistent records** from **invalid inputs** and **broken data-store contracts**. There is no need to rely on dummy values like `Course("", "")`.

### 6.2. Intentional Limits of the Example

This snippet lives at the **modeling** layer:

- `HttpResponse.body` is `Object` for easy inspection, not serialized JSON. In a real application, the serializer and HTTP schemas must be declared separately.
- `ApiError` represents caller-safe errors; real system exceptions must be logged internally with a trace ID, **never** sending stack traces or secrets to the client.
- `toHttp` handles only a few error codes for illustration. A complete error catalog should be defined centrally in the API contract.
- `LookupResult<T>` accepts only the needed types; it does not enforce deep immutability if `T` contains mutable objects.
- The example does not assume every error should become a `Failed` value: unexpected programming bugs may be thrown as exceptions, caught at the server boundary, and turned into safe responses.

## 7. Mapping Business States to HTTP

HTTP is a **transport protocol** whose status codes help clients understand outcomes at the request/response layer. It does not replace domain result modeling, yet should reflect semantics consistently.

| HTTP status | Common usage | Design note |
| --- | --- | --- |
| `200 OK` | Successful GET; returns an object or list, including an empty list | Describe payload in schema |
| `201 Created` | Resource created successfully | May provide `Location` pointing to the new resource |
| `202 Accepted` | Request accepted for asynchronous processing | Does not guarantee final work is already finished |
| `204 No Content` | Success with no response body | Send no JSON body; distinguish from `200` with `data: null` |
| `400 Bad Request` | Request invalid in syntax, parameters, types, or input rules per contract | Return errors with codes and field paths when appropriate |
| `401 Unauthorized` | Lacks valid authentication credentials | Do not conflate with `403` |
| `403 Forbidden` | Authenticated but not permitted | Security policy may mask existence with `404` |
| `404 Not Found` | Requested resource was not found | Do not use by default for a valid empty list |
| `409 Conflict` | Conflicts with current state, e.g., duplicate enrollment per policy | Provide specific error code; may differ from validation errors |
| `412 Precondition Failed` | Request precondition, e.g., `If-Match`, no longer holds | Fits conditional updates / ETags |
| `422 Unprocessable Content` | Syntactically valid payload that violates certain processing constraints | Stay consistent with the policy separating `400` and `422` |
| `429 Too Many Requests` | Rate limit exceeded | May include `Retry-After` |
| `500 Internal Server Error` | Server error not handled as another outcome | Never expose stack traces |
| `503 Service Unavailable` | Service temporarily unavailable | May include retry info when appropriate |

**There is no fixed 1:1 mapping from a domain variant to every HTTP API.** For example, `Missing` on an ID lookup is usually `404`, whereas an empty search list is `200` with `[]`. An internal existence check can return `boolean` without producing a `404` response.

Similarly, **validation errors** can use `400` or `422` depending on API convention; what matters is consistency across endpoints rather than arbitrary per-endpoint choices.

### 7.1. JSON Examples for Four Situations

**Success, data exists:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"data":{"id":"C01","title":"Java Basics"}}
~~~

**Querying a nonexistent resource:**

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "COURSE_NOT_FOUND",
    "message": "Course not found"
  }
}
~~~

**Successful listing with no results:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"data":[]}
~~~

**Invalid input:**

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_COURSE_ID",
    "message": "Invalid course ID",
    "details": [
      {
        "field": "courseId",
        "reason": "REQUIRED"
      }
    ]
  }
}
~~~

These are examples of **self-chosen contracts** for a hypothetical service. They are not the only body format mandated by HTTP. A system can use another standardized error format as long as the schema is clearly published and consistent across endpoints.

### 7.2. `204` Is Not Equivalent to `200 {"data": null}`

If a delete command succeeds and the API returns no new resource representation, `204 No Content` can fit. In that case **send no response body**.

If the API returns `200 OK` with `{"data": null}`, the JSON still carries a field with value `null`. Clients and schema code generators treat this differently from having no body. Never treat the two as interchangeable unless documented in the contract.

### 7.3. `202` and Asynchronous Processing

An API may accept a request to import one million events without having finished the work yet. `202 Accepted` expresses **accepted for processing**, without guaranteeing all data is valid or persisted.

A design may return a job ID:

~~~json
{
  "data": {
    "jobId": "J100",
    "state": "PENDING"
  }
}
~~~

Clients then poll job status at a dedicated endpoint. Statuses `PENDING`, `RUNNING`, `SUCCEEDED`, and `FAILED` must be defined; never treat an initial `200` response as proof that an import has completed.

## 8. Errors Should Be Structured Data

A plain error string such as `"Could not execute"` is hard for client code to handle programmatically and hard for systems to monitor.

A useful error structure typically distinguishes:

| Field | Meaning |
| --- | --- |
| `code` | Stable machine-readable code, e.g., `ENROLLMENT_CONFLICT` |
| `message` | Safe human-readable message for display or logging |
| `details` | List of per-field or per-record-index errors when needed |
| `retryable` | Signal or hint on whether retrying is appropriate, not a guarantee of success |
| `requestId` / `traceId` | Correlation ID linking the response to internal logs |
| `status` (if present) | Status code matching the HTTP contract |

Example multi-field error:

~~~json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Invalid request data",
    "details": [
      {"field": "learnerId", "reason": "REQUIRED"},
      {"field": "score", "reason": "OUT_OF_RANGE"}
    ],
    "requestId": "req-123"
  }
}
~~~

**Error codes** drive machine logic: clients can branch on `VALIDATION_FAILED`. **Messages** can change by language or phrasing; never write logic that matches exact prose sentences.

### 8.1. Error Categories to Distinguish

**Input errors:** missing fields, wrong types, malformed IDs, out-of-range numbers. These are request errors that need fixing; do not blindly retry the same request forever.

**Business errors:** course closed for enrollment, learner already enrolled, seats full. The payload may satisfy the schema yet violate current rules.

**Authentication/authorization errors:** distinguish unauthenticated requests from authenticated-but-unauthorized requests. Avoid leaking sensitive data via error messages.

**Infrastructure errors:** database timeout, unavailable queue, unresponsive dependency. Turning these into "not found" can cause applications to delete or create data wrongly under the false assumption that a record does not exist.

**Unexpected programming errors:** broken invariants, unexpected nulls, serializer bugs. Catch at the server boundary to emit a safe response and log diagnostics; do not pretend these are expected business states.

### 8.2. `retryable` Alone Is Not Enough for Safe Retries

A failure may be transient, yet **retrying can cause duplicate effects**, especially on writes like payments or enrollment creation.

For safe retries, consider:

- Is the request **idempotent**? Does repeating it keep the same business outcome?
- Is there an **idempotency key** to recognize a retransmission?
- Could the server have partially executed the command before the connection dropped?
- Does the client apply exponential backoff, cap retry attempts, and honor `Retry-After` when provided?

`retryable: true` should only express a policy supported by the system. It is not proof that a write request can be repeated without creating duplicates.

## 9. Separating Business Errors from Exceptions

In Java, a pragmatic approach:

- **Expected states:** not found, missing required data, business conflict — represent as result branches.
- **Exceptional failures:** programming bugs, unexpected infrastructure failures — use exceptions and handle them at appropriate boundaries.
- **At the adapter:** translate controlled exceptions into safe error codes without leaking stack traces, internal connection strings, or sensitive info.

Example handling a dependency that may fail:

~~~java
// Pseudocode illustrating a repository boundary.
LookupResult<Course> findById(String id) {
    if (!isValidId(id)) {
        return new Failed<>(
                new ApiError(
                        "INVALID_COURSE_ID",
                        "Invalid course ID",
                        false
                )
        );
    }

    try {
        return repository.find(id)
                .<LookupResult<Course>>map(Found::new)
                .orElseGet(() -> new Missing<>("course", id));
    } catch (StorageTimeoutException ex) {
        // Log internally with request ID; never send ex.getMessage() to client.
        return new Failed<>(
                new ApiError(
                        "STORAGE_UNAVAILABLE",
                        "Data service is temporarily unavailable",
                        true
                )
        );
    }
}
~~~

This is **illustrative code**, assuming `repository`, `isValidId`, `StorageTimeoutException`, and result types are imported. It demonstrates a crucial point: **catch only exceptions you actually understand and can map**, never `catch (Exception)` to turn all failures into `Missing`.

If you choose exceptions for input validation instead of `Failed`, the HTTP adapter must consistently map known exceptions to appropriate status codes. Both designs can be valid as long as boundaries and testing are clear.

## 10. Inputs Need Contracts Too: Missing Fields Differ from `null`

Data-ingestion APIs often break when a single DTO with many nullable fields fails to distinguish between **omitting a field** and **sending `null`**.

Consider updating a course description:

~~~http
PATCH /courses/C01
Content-Type: application/json

{}
~~~

and:

~~~http
PATCH /courses/C01
Content-Type: application/json

{"description": null}
~~~

A PATCH contract may define:

- `description` **absent**: keep the old value.
- `description: null`: clear the description.
- `description: ""`: set the description to an empty string, if valid.

In that case, a plain `Optional<String>` is insufficient if the parser maps both absence and `null` to `Optional.empty()`. We need a three-state model:

~~~text
PatchField<T> =
    Absent
  | Set(T)
  | Clear
~~~

A language with tagged unions can express this cleanly:

~~~typescript
type PatchField<T> =
  | { kind: "absent" }
  | { kind: "set"; value: T }
  | { kind: "clear" };

type CoursePatch = {
  description: PatchField<string>;
};
~~~

This type is used **internally** after decoding the request. The JSON wire format does not need to send `kind`; the decoder determines the branch from whether the field is absent, `null`, or holds a value. What matters is **not losing semantics** when converting from JSON to DTO.

## 11. Designing Errors and Results for Batch Processing

An API importing 1,000 records might encounter 997 valid records, 2 invalid IDs, and 1 duplicate. You must decide the **atomicity level of the operation**.

**Option A — all-or-nothing:** if even one record fails, reject the entire batch; write nothing. Suitable when records together form an indivisible state.

**Option B — partial success:** valid records are still accepted; each position gets its own outcome. Suitable when records are independent and users need to fix only the failing items.

Example response body for partial success:

~~~json
{
  "summary": {
    "accepted": 2,
    "rejected": 1
  },
  "results": [
    {
      "index": 0,
      "status": "accepted",
      "resourceId": "E101"
    },
    {
      "index": 1,
      "status": "rejected",
      "error": {
        "code": "INVALID_COURSE_ID",
        "message": "Invalid course ID"
      }
    },
    {
      "index": 2,
      "status": "accepted",
      "resourceId": "E102"
    }
  ]
}
~~~

Clearly specify:

1. Which request element `results[index]` corresponds to; use the original index or client-supplied ID to avoid mismatches if the pipeline reorders items.
2. If one element succeeds and the request is resent, how the system avoids creating duplicates.
3. If an item fails because it depends on another record in the same batch, whether items can be accepted independently.
4. If the client disconnects after the server wrote part of the batch, where the client queries status.
5. How the **overall request** HTTP status is chosen per contract. Never assume a single HTTP code captures every element in a batch.

An API might return `200` with a body detailing partial success, or another documented status design. Do not automatically use `207 Multi-Status` just because there are multiple outcomes without defining clearly how clients interpret item statuses.

### 11.1. Streaming Needs Result Boundaries Too

If an API streams records or events, an error can occur **after some elements have already been emitted**. At that point, you cannot change the initial HTTP status code as you would in a synchronous request before sending the body.

The design may need a terminal record containing status, processed line count, and error code, or a separate job-tracking channel. This must be published in the streaming protocol; never leave clients guessing whether a closed stream meant "finished" or "failed partway".

## 12. Version Compatibility and Contract Stability

When multiple clients consume an API, changing result shapes can break caller code.

For example, version 1 returns only:

~~~json
{"error":{"code":"NOT_FOUND","message":"Not found"}}
~~~

Later, `requestId` or `details` are added:

~~~json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found",
    "requestId": "req-123",
    "details": []
  }
}
~~~

**Adding fields** is usually easier to keep compatible than renaming or changing types of old fields, though it still depends on whether clients reject unknown fields and whether schemas allow extensions.

Changes requiring special caution:

- Changing `404` to `200 {data: null}` on the same endpoint.
- Changing from an object to a list or vice versa.
- Removing or renaming an `error.code` that clients depend on.
- Adding a new error variant that breaks client `switch`/pattern matching.
- Changing the semantics distinguishing `null` from an absent field.
- Changing version-number or identifier semantics without migration guidance.

Internally, `sealed interface` defines the possible variants at compile time; across the network, JSON still needs **versioning and runtime validation**. Adding a variant to an internal model may require updating clients that exhaustively match every branch.

### 12.1. Error Contracts Should Be Documented Independently of Messages

An error catalog can document:

| Code | Meaning | Retryable? | Client behavior |
| --- | --- | --- | --- |
| `INVALID_COURSE_ID` | ID missing or malformed | No | Fix input |
| `COURSE_NOT_FOUND` | No course with this ID in accessible scope | Not with current data | Display not-found |
| `ENROLLMENT_CONFLICT` | Already enrolled per uniqueness policy | Depends on idempotency | Reload current state or navigate |
| `VERSION_CONFLICT` | Data changed after client's read version | May retry after re-reading | Sync then reapply command if valid |
| `STORAGE_UNAVAILABLE` | Data source temporarily unavailable | Possibly | Bounded retry per API rules |

This is a product-level catalog example. Each code must have a clear meaning and stay consistent; never let each endpoint invent different names for the same error.

## 13. DOP API Design: Domain Model Separated from HTTP and I/O

An API pipeline can be expressed as:

~~~mermaid
flowchart TD
    A["HTTP request / JSON"] --> B["Decode + structural validate"]
    B --> C["Explicitly typed Command / Query"]
    C --> D["Domain function + authoritative source data"]
    D --> E["Found / Missing / Failed"]
    E --> F["Adapter maps HTTP status + JSON"]
    F --> G["HTTP response"]
    B --> H["Structured validation errors"]
    H --> F
~~~

Notable points:

- **Input contract:** normalize IDs, distinguish missing fields from `null`, validate enums and bounds.
- **Domain processing:** take command/query and required facts, return a result; no need to know HTTP status codes.
- **I/O boundary:** database, cache, network; only the layer with full context decides whether an entity exists.
- **Output contract:** a result type with discriminated branches and schema-defined payloads.
- **Observability:** request IDs, internal logs, stable error codes; never mix technical diagnostics into public data.
- **Mutable state:** if building an error list or counters, confine mutation inside one task and return a result snapshot.

DOP does not require every function to be purely mathematical. Querying a database is clearly I/O. Yet separating validation, result transformation, and protocol mapping lets you test core logic without a database or HTTP server.

## 14. Memory Layout and Performance Without Altering Result Semantics

An API may return millions of records while internally using **Array of Structures (AoS)**, **Structure of Arrays (SoA)**, columnar data, ECS, or contiguous numeric arrays to speed up processing.

For example, a progress-analytics system has columns:

~~~text
learnerIds: [U01, U02, U03]
courseIds:  [C01, C01, C02]
seconds:    [ 60, 120,  30]
~~~

A batch loop can scan `seconds[]`, leverage SIMD if the runtime supports it, and compute statistics. Yet the **public API** must still distinguish:

- Successful statistics query: return valid summary numbers or objects.
- No matching records: may return zero stats or an empty list **per contract**.
- Requested course does not exist: return `Missing` when querying a resource by ID.
- Unable to read data: return a technical/application error, never disguise it as `0`.

**ECS (Entity–Component–System)** can likewise use systems to process components in groups, yet entity queries still need to model whether the entity exists, lacks a component, or the operation failed. ECS does not decide HTTP status codes.

### 14.1. Do Not Materialize Unnecessary Data Just to Report "Not Found"

If the goal is simply checking whether a course exists by ID, perform a keyed or indexed lookup rather than reading the entire list and building DTOs for every course.

When a filtered list is needed, empty results can be represented by an empty collection without dummy records. For large datasets, pagination, streaming, or storage-side filtering reduces network load and allocations.

A real system should measure:

- Latencies for successful queries, not-found cases, and dependency failures.
- Payload sizes, allocated objects/collections, and JSON serialization cost.
- Error rates, retry load, rate-limited requests, and cache hit/miss ratios.
- Live batch memory, memory locality, and AoS/SoA conversion overhead.
- Result correctness under concurrency or when underlying data mutates mid-processing.

**Internal optimizations must never compromise clarity at the API boundary.** A single-byte internal status code may save memory in a batch, yet external callers still need schema-compliant meanings and fields.

## 15. Common Design Mistakes

**Mistake 1 — Treating `null` as sufficient for every outcome.** Callers cannot tell not-found apart from system failure. Use `Optional` for simple absence or multi-branch results when multiple causes exist.

**Mistake 2 — Returning `404` for an empty list.** A valid list query with zero records is normally a success with `[]`. Distinguish listing APIs from single-identifier lookups.

**Mistake 3 — Mixing `data` and `error` in the same result without rules.** Produces contradictory states. Use tagged unions/variants with discriminators.

**Mistake 4 — Catching every exception and returning `Missing`.** Hides infrastructure outages and misleads clients into concluding a resource does not exist. Map only known errors per policy.

**Mistake 5 — Sending `ex.getMessage()` or stack traces to the API.** Can expose query details, file paths, or internal architecture. Send safe messages and log detailed diagnostics in controlled sinks.

**Mistake 6 — Relying on `message` prose for automation.** Wording can change by locale. Rely on stable `error.code` values.

**Mistake 7 — Failing to distinguish absent PATCH fields from `null`.** Risks unintended overwrites or deletions. Use a three-branch model for single-field updates.

**Mistake 8 — Assuming `Optional.empty()` means an error.** It represents only absence; `Optional` itself cannot explain why a value is missing.

**Mistake 9 — Trusting static types instead of JSON validation.** Network data can still violate schemas. Decode and validate at runtime before constructing domain values.

**Mistake 10 — Using HTTP status as the entire result schema.** Status codes cannot convey which field failed, which error code to act on, or which batch items succeeded. Use well-defined response bodies when needed.

**Mistake 11 — Allowing unbounded retries on every write request.** Can create duplicates or repeat side effects. Define idempotency and retry policies.

**Mistake 12 — Changing schemas without thinking about older clients.** Changing status codes, error codes, `null` vs. absent fields, or adding variants requires a compatibility strategy.

## 16. Hands-On Exercise: Enrollment Management API

**Context:** a learning platform has records `Course(id, title, active)` and `Enrollment(learnerId, courseId)`. A learner may enroll only once in each active course.

Design three operations:

- `getCourse(courseId)`: retrieve information for one course.
- `listCourses(category)`: list courses by category.
- `enroll(learnerId, courseId, expectedVersion)`: enroll with status and version checks.

### 16.1. Questions

1. For `getCourse("C99")`, what result variant should be returned if the course does not exist?
2. For `listCourses("nonexistent-category")`, should it return `404` if no courses match?
3. If `learnerId` is an empty string, which branch and error code should be chosen?
4. If the course exists with `active=false`, is that "not found", "validation error", or "business conflict"? State a reasonable policy.
5. If the learner is already enrolled, how do you distinguish a conflict from a retried request carrying an idempotency key?
6. When two requests both read `expectedVersion=7` and try to write, what mechanism protects the data?
7. Propose an error JSON structure containing `code`, `message`, and `requestId`. Which field drives client logic?
8. For an API importing 100 enrollments, would you choose all-or-nothing or partial success? Explain duplicate detection and per-input-index error reporting.
9. If the data store times out after an enrollment request was sent, what should the client do to avoid double enrollment?
10. Write tests covering: success, not found, empty list, invalid input, conflict, data-store failure, and retry.

### 16.2. Design Hints

A result type for enrollment could be:

~~~text
EnrollResult =
    Enrolled(EnrollmentId, Version)
  | AlreadyEnrolled(EnrollmentId)
  | InvalidInput(List<FieldViolation>)
  | CourseUnavailable(CourseId)
  | VersionConflict(ExpectedVersion, CurrentVersion)
  | DependencyFailure(ApiError)
~~~

This is **one domain contract example**, not a default HTTP status mapping. For `AlreadyEnrolled`, the API may treat it as idempotent success or conflict depending on published rules; never leave it up to accidental implementation details.

Course lookup can use `LookupResult<Course>` from Section 6. Listing returns a list where `[]` is a success value. Enrollment must check cross-record constraints within the **authoritative transaction/data source**, not merely a local map before writing.

### 16.3. Extension Exercise: Batch Result Modeling

Implement:

~~~text
processBatch(List<EnrollCommand>) -> BatchReport
~~~

where `BatchReport` contains `acceptedCount`, `rejectedCount`, and a list of `ItemResult` with variants `Accepted`, `Rejected`, and `Duplicate`. Specify clearly when an invalid record fails the entire batch versus when partial acceptance is permitted.

Test against these inputs:

- An empty batch.
- Two identical commands in the same batch.
- A command duplicating an existing database record.
- A structurally valid ID pointing to a nonexistent course.
- An infrastructure failure occurring after several lines were accepted.
- Two workers concurrently processing the same command.

For each case, document **what data was persisted**, **what status the caller receives**, **whether retrying is safe**, and **how to verify nothing was lost or duplicated**.

## 17. Self-Check Questions

1. Why do `GET /courses/C99` and `GET /courses?category=unknown` usually produce different HTTP responses?
2. How does `Optional<T>` differ from `Result<T,E>` in expressive power?
3. What nonsensical combinations does `Found(T) | Missing(Key) | Failed(Error)` prevent?
4. How does `204 No Content` differ from `200 {"data": null}`?
5. Why does `Map.get(key) == null` not necessarily prove a key is absent?
6. When should `409`, `412`, or `422` be used? What request information does that depend on?
7. How do `error.code` and `error.message` differ in responsibility?
8. Why must JSON results still be validated at runtime even in statically typed applications?
9. Why can `PATCH {}` differ from `PATCH {"description": null}`?
10. When is `retryable=true` still insufficient to guarantee safe write retries?
11. When a batch allows partial success, why must each command's index or ID be preserved?
12. How should an API contract remain intact when internal pipelines switch from record arrays to SoA, ECS, or SIMD?

## 18. Summary

A good data API does more than return the right payload; it must **explicitly express the outcome state of the operation**. Success with data, success with an empty set, nonexistent resource, input error, business conflict, and infrastructure failure are situations with distinct meanings.

`Optional<T>` works when you only need to know whether a value is present; `Result<T,E>` and multi-branch unions fit when callers must know the cause and how to react. Using `record`, `sealed interface`, stable error codes, and HTTP/JSON adapters **separates the domain contract from transport**, while preventing contradictory states.

In **Data Oriented Programming**, validate data at boundaries, keep results structured, confine mutable state within operations, and publish snapshots with clear semantics. Memory layout, batching, ECS, or SIMD can be optimized internally, yet **must never trade away the distinction between "no data" and "unable to retrieve data"**.
