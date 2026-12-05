# Retry Links

A report-generation API may temporarily fail to process a request because the system is overloaded or a rate limit has been reached. The error response should inform the client what happened, when to retry, and which action can be taken next. With hypermedia, the server can advertise a retry link so the client discovers the target of the retry operation instead of hardcoding or concatenating URIs.

Retrying involves three parts working together: **HTTP status and `Retry-After`** describe the condition and when the next request should be sent; the **link relation** points to the operation target; and the **idempotency contract** determines whether resending causes duplicate side effects. Having a retry link alone is not enough for a client to resend a request safely.

## What Is a Retry Link?

A retry link is an affordance indicating that the client can retry an operation or resume a workflow after a transient failure. The link may point to:

- The same resource/action that failed, if the API allows resending that request.
- A dedicated retry endpoint, if the server manages job or command retries.
- A recovery guidance resource, if the client needs to fix a condition before retrying.

A retry link is useful when the server wants to publish the current target. The client reads the relation and `href` from the response, then applies the method, headers, and body specified by the published contract.

### A Retry Link Is Not the Same as Retry-After

`Retry-After` is an HTTP response header, not a link relation. The header specifies the minimum time to wait before sending a follow-up request. The link provides the target URI. Both can appear together in the same error response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
Link: </api/report-requests/rpt-1042/retry>; rel="https://api.example.com/rels/retry"

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The reporting system is overloaded.",
  "retryable": true
}
```

In this example, `Retry-After: 30` instructs the client to wait at least 30 seconds. The link relation `https://api.example.com/rels/retry` points to the retry endpoint target. The client still needs to know which HTTP method and payload the retry endpoint expects.

## Is retry a Standard IANA Relation?

Do not assume `retry` is a standard relation. In the IANA Link Relations Registry checked on 2026-11-26, there is no standard relation named `retry`. If an API wants to publish this relation, define an organization-controlled extension relation URI, for example:

```text
https://api.example.com/rels/retry
```

In HAL, this URI can be shortened with a CURIE to `acme:retry`. In an HTTP `Link` header, use the full relation URI per RFC 8288; CURIE is a HAL convention, not a replacement syntax for relation URIs in headers.

Documentation for the extension relation should clearly state the context, target, HTTP method, request body, required headers, retry eligibility conditions, link expiration, and possible errors. Never silently change the semantics of a published relation.

### Distinguishing retry from monitor/status

A request returning `202 Accepted` means the server has accepted the request for processing but has not finished yet. The client should monitor the running work, not resend the request that created the work. RFC 9110 recommends that a `202` representation describe the current status and point to or embed a status monitor.

IANA defines relations such as `monitor` and `status` for tracking/status resources. Use them for polling; only publish a retry relation when the client can genuinely launch a new attempt of the operation.

| Relation | Meaning |
| --- | --- |
| `monitor` | Target used to monitor changes to the resource. |
| `status` | Target representing the status of the context. |
| `https://api.example.com/rels/retry` | API extension relation to retry an operation per the documented contract. |

## Common HTTP Statuses for Retries

Not every error is transient. Clients must combine the status, headers, problem type, and request semantics.

| Status | Common Meaning | Retry Behavior |
| --- | --- | --- |
| `408 Request Timeout` | Server did not receive the complete request within the timeout. | Can be resent if safe to retry; if the condition is temporary, the server should send `Retry-After`. |
| `429 Too Many Requests` | Client exceeded the rate limit. | Wait per `Retry-After` if present, then retry within the rate limit. 429 responses must not be cached. |
| `500 Internal Server Error` | Unspecified server error. | Only retry if the client has a policy for potentially transient errors and the request is safe. |
| `502 Bad Gateway` | Gateway received an invalid response from upstream. | May retry with limits if the request is safe. |
| `503 Service Unavailable` | Server is temporarily unable to handle the request. | Server may send `Retry-After` to suggest when to retry. |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream. | Upstream outcome may be unknown; only retry when idempotency is guaranteed. |
| `409 Conflict` | State conflict or duplicate request currently in progress. | Do not automatically retry all 409s; follow the problem type guidance or monitor link. |
| `412 Precondition Failed` | Precondition such as `If-Match` is no longer true. | Read the new representation, reconcile changes, then build a new request. |
| `400`, `403`, `404`, `422` | Request is malformed, forbidden, not found, or business-invalid. | Do not resend the same request without fixing the root cause. |

`503` and `429` are the two most common cases where the server specifies a wait duration. RFC 9110 also defines `Retry-After` for 3xx responses: during a redirect, it indicates the minimum time to wait before sending a request to the redirected URI. It is not an instruction to retry the original operation.

## Reading Retry-After

The `Retry-After` value takes one of two forms:

- `delay-seconds`: non-negative integer seconds, e.g. `Retry-After: 30`.
- `HTTP-date`: an absolute timestamp, e.g. `Retry-After: Fri, 27 Nov 2026 02:00:00 GMT`.

Clients must support both forms. If it is a number, wait at least that many seconds. If it is an HTTP-date, compute the duration from the current time to that timestamp. If the timestamp has already passed, the delay can be treated as 0; if the header is malformed, apply a local retry policy or stop according to policy.

Java parser example:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

static Optional<Duration> parseRetryAfter(String value, Clock clock) {
    if (value == null || value.isBlank()) {
        return Optional.empty();
    }

    try {
        long seconds = Long.parseLong(value.trim());
        return seconds < 0
            ? Optional.empty()
            : Optional.of(Duration.ofSeconds(seconds));
    } catch (NumberFormatException ignored) {
        // Try parsing the HTTP-date value below.
    }

    try {
        Instant retryAt = ZonedDateTime.parse(
            value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
        Duration delay = Duration.between(clock.instant(), retryAt);
        return Optional.of(delay.isNegative() ? Duration.ZERO : delay);
    } catch (DateTimeParseException ignored) {
        return Optional.empty();
    }
}
```

`Optional.empty()` means the header is missing or malformed; the caller must fall back to a local retry policy or stop, rather than treating it as a zero delay. In production, log malformed headers to monitor API quality. If client and server clocks can drift, consult the response `Date` header to estimate relative timing. Never retry earlier than requested by the server simply because the client clock is inaccurate.

## Retries Must Respect Idempotency

A timeout does not prove the server failed to execute the request. The client may have sent the full body and the server may have persisted data, while the response was lost on the way back. Resending a non-idempotent request can create duplicate records or double charges.

Under HTTP semantics, an idempotent method has the same intended effect on the server whether executed once or multiple times with the same request. This does not require every response to be identical. Safe methods such as `GET`, `HEAD`, and `OPTIONS` are idempotent; `PUT` and `DELETE` are also defined as idempotent. `POST` and `PATCH` are not idempotent by default.

| Request | Automatically Retryable? | Conditions |
| --- | --- | --- |
| `GET /api/orders/ord-1042` | Usually yes | With attempt limits, timeouts, and backoff. |
| `PUT /api/profiles/42` | Possible | Same URI and payload; actual endpoint semantics must be idempotent. |
| `DELETE /api/orders/42` | Possible | Endpoint follows idempotent semantics; subsequent responses may differ. |
| `POST /api/payments` | Not by default | Only retry when the server supports an idempotency key or another contract preventing duplicate effects. |
| `PATCH /api/orders/42` | Not by default | Only retry when patch semantics and deduplication guarantees make it safe. |

Even with idempotent methods, clients still need retry limits to avoid traffic spikes. For `POST`/`PATCH`, merely having a retry link does not make the request idempotent.

## Idempotency-Key for Non-Idempotent Operations

For operations like creating a payment or submitting a report export command, the API can require an `Idempotency-Key`. The client generates a key for one business intent, sends it with the request, and keeps the same key when retrying that exact request.

```http
POST /api/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: "pay-7f4d2a1c-9e82-4a56-bcb0-18d6e0f2a113"

{
  "orderId": "ord-1042",
  "amount": 1250000,
  "currency": "VND"
}
```

If the client does not receive a response and needs to resend the same operation, it reuses the original key and payload. When initiating a new payment operation, the client must generate a new key.

The API must clearly document `Idempotency-Key`: which endpoints require it, key syntax, uniqueness scope, retention window, how mismatched payloads are handled, and what response is returned while a duplicate request is still running. This header does not guarantee idempotency on its own; the server must store and enforce key state consistently.

As of 2026-11-26, the `Idempotency-Key` specification is an IETF Internet-Draft `draft-ietf-httpapi-idempotency-key-header-09`, not yet an RFC. The current draft describes the header as a Structured Field String; the example uses double quotes. Clients must follow the syntax documented by the endpoint since existing APIs may use their own conventions.

### How Does the Server Process the Key?

A common design stores the following information:

- Scope comprising tenant/principal, operation, and key.
- Request fingerprint, typically derived from the method, target, and relevant payload.
- Status `IN_PROGRESS`, `COMPLETED`, or a retryable error outcome.
- Completed response to replay for duplicate requests.
- Expiration timestamp of the key.

When receiving an existing key:

1. If the fingerprint differs, reject because the same key is being used for a different payload.
2. If the operation is still running, return a conflict status or a `monitor` link so the client can track progress.
3. If the operation has completed, return a response consistent with the initial execution.
4. If the key has expired, behavior must follow the published expiration policy.

The key retention period must be at least as long as the retry window promised by the API. If the key expires too early, a later client retry could accidentally execute the operation a second time.

## Backoff, Jitter, and Retry Limits

Many clients retrying immediately after receiving `503` or `429` can overload the server further. Clients should use exponential backoff with jitter and cap the number of attempts.

A common formula:

\[
  d_n = \min(d_{max}, d_{base} \times 2^{n-1})
\]

Where `n` is the retry attempt, `d_base` is the initial delay, and `d_max` is the cap. Jitter picks a randomized delay interval so clients do not synchronize and resend all at once.

When `Retry-After` is present, the client must wait at least that duration. You can combine them as:

\[
  d = \max(d_{server}, d_{backoff}) + jitter_{positive}
\]

`jitter_positive` only adds time so the request never arrives earlier than the deadline requested by the server.

A retry policy should include:

- Maximum number of attempts.
- Overall deadline for the entire operation.
- Per-attempt timeout.
- List of status/network errors considered transient.
- Retry budget or circuit breaker to prevent load amplification.
- Metrics for retry counts, delays, and final outcomes.

If `Retry-After` exceeds the deadline the client can wait, return the status to the caller or persist the work for later processing; never arbitrarily shorten the wait duration.

## Distinguishing Retry from Polling an Asynchronous Task

Suppose a client requests generation of a large report. The server returns `202 Accepted` because it has accepted the job but has not finished yet:

```http
HTTP/1.1 202 Accepted
Content-Type: application/hal+json
Retry-After: 5

{
  "id": "job-1042",
  "state": "RUNNING",
  "_links": {
    "self": { "href": "/api/jobs/job-1042" },
    "monitor": { "href": "/api/jobs/job-1042/status" }
  }
}
```

The client waits as instructed by the API and then performs a `GET` on the `monitor` link to check the status. It does not resend the `POST` to create the report, as doing so could spawn a second job. If the job ends in state `FAILED_RETRYABLE`, the job representation can advertise an additional custom relation `acme:retry` to launch a new attempt.

In this example, the API uses `Retry-After: 5` as a hint for the wait interval before the next poll. RFC 9110 specifically defines `Retry-After` for `503` and `3xx`; if using this header for `202` polling, the API must document that as its polling convention.

Example creating a `monitor` link with Spring HATEOAS:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link monitor = linkTo(methodOn(JobController.class).status(job.getId()))
    .withRel(IanaLinkRelations.MONITOR);

EntityModel<JobView> model = EntityModel.of(JobView.from(job), monitor);
```

`status(...)` is the endpoint for reading job status. `monitor` is a standard relation; do not use it to represent a retry command.

## Advertising Retry Links with Spring HATEOAS and Problem Details

Spring HATEOAS provides `Link` and `LinkRelation` to build targets along with relations. Spring Framework's `ProblemDetail` can represent errors per RFC 9457. You can combine a Problem Details body with the HTTP `Link` header per RFC 8288.

The example below returns a `503` error for a request that can be retried after 30 seconds. The API advertises a dedicated retry endpoint and requires an idempotency key for the retry:

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/report-requests")
class ReportRequestController {

    private static final LinkRelation RETRY_REL = LinkRelation.of(
        "https://api.example.com/rels/retry");

    private final ReportRetryService retryService;

    ReportRequestController(ReportRetryService retryService) {
        this.retryService = retryService;
    }

    @GetMapping("/{requestId}")
    ResponseEntity<ProblemDetail> temporarilyUnavailable(
            @PathVariable("requestId") UUID requestId) {
        Link retryLink = linkTo(methodOn(ReportRequestController.class)
                .retry(requestId, null))
            .withRel(RETRY_REL);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "The reporting service is temporarily overloaded.");
        problem.setType(URI.create(
            "https://api.example.com/problems/temporarily-unavailable"));
        problem.setTitle("Service temporarily unavailable");
        problem.setProperty("retryable", true);
        problem.setProperty("retry", Map.of(
            "href", retryLink.getHref(),
            "method", "POST",
            "requiresIdempotencyKey", true));

        String linkHeader = "<" + retryLink.getHref() + ">; rel=\""
            + retryLink.getRel().value() + "\"";

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .header("Retry-After", "30")
            .header(HttpHeaders.LINK, linkHeader)
            .body(problem);
    }

    @PostMapping("/{requestId}/retry")
    ResponseEntity<?> retry(
            @PathVariable("requestId") UUID requestId,
            @RequestHeader("Idempotency-Key") String idempotencyKey) {
        return retryService.retry(requestId, idempotencyKey);
    }
}
```

This example assumes `ReportRetryService` verifies permissions, job state, and the key fingerprint before creating a new attempt. In `methodOn(...)`, the `null` argument is only a placeholder for building the URI, not a header value sent to the server.

The `ProblemDetail` extension `retry` is an application-specific contract describing the method and idempotency key requirement. The HTTP `Link` header provides the relation and target per RFC 8288. Clients can use either documented mechanism; do not assume every Problem Details parser understands this extension automatically.

If the API serves cross-origin browser clients, expose the `Link` header via CORS so JavaScript can read it. When a response uses `application/problem+json`, do not treat the body as HAL; the HTTP `Link` header and Problem Details extensions let you keep the standard error format while still providing navigation.

## Client Handling of Retry Links

Clients should follow this sequence:

1. Read the status code and Problem Details `type` to classify the error.
2. Determine whether the original request can be safely retried.
3. Read `Retry-After` and calculate the minimum wait time.
4. Look for the retry extension relation in the `Link` header or error extension per contract.
5. Read the required method, body, and headers from the affordance/documentation.
6. If the operation is not idempotent, keep the same idempotency key and payload for the logical operation.
7. Retry within attempt/deadline limits and according to the backoff policy.
8. If the target is no longer available or the error is no longer retryable, stop and report the outcome to the caller.

Do not automatically follow links with unknown relations. Clients should only execute retry relations they support and for which they understand the method, payload, and safety conditions.

## Testing Retry Links

Tests should verify the status, wait-time header, relation, and target. Simply checking `503` is not enough to prove clients can navigate properly.

### Checking Problem Details and the Link Header

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(get("/api/report-requests/{id}", requestId)
        .accept(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(status().isServiceUnavailable())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(header().string("Retry-After", "30"))
    .andExpect(header().string("Link",
        containsString("rel=\"https://api.example.com/rels/retry\"")))
    .andExpect(jsonPath("$.retryable").value(true))
    .andExpect(jsonPath("$.retry.method").value("POST"))
    .andExpect(jsonPath("$.retry.requiresIdempotencyKey").value(true));
```

The test assumes the endpoint returns the illustrated error response and the extension schema is published. If the API uses a HAL error body instead of Problem Details, assert `_links` according to that media type.

### Verifying the Retry Target Can Be Followed

Read `href` from the `Link` header, parse it with an RFC 8288 parser or Spring HATEOAS `Link.valueOf(...)`, and then send a request to the target with the contract-specified method and headers. Do not construct the path from `requestId` in the test.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.test.web.servlet.MvcResult;
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;

MvcResult result = mockMvc.perform(get("/api/report-requests/{id}", requestId)
        .accept(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(status().isServiceUnavailable())
    .andReturn();

String rawLink = result.getResponse().getHeader("Link");
Link retry = Link.valueOf(rawLink);

assertThat(retry.getRel().value()).isEqualTo(
    "https://api.example.com/rels/retry");
assertThat(retry.getHref()).endsWith("/retry");
```

If a response contains multiple `Link` headers or multiple links in one header, use a parser that handles all link values and locates the target relation; do not assume the header contains only a single link.

### Testing Both Forms of Retry-After

- With `Retry-After: 30`, the client must compute a delay of at least 30 seconds.
- With an HTTP-date `Retry-After`, the client must parse the date and compute the remaining time.
- With a missing or malformed header, the client must apply the defined fallback policy.
- With a date in the past, do not produce a negative delay.
- If the delay exceeds the deadline, the client must stop or defer to asynchronous processing.

Use `Clock.fixed(...)` in unit tests to verify date parsing deterministically without relying on the system clock.

### Testing Idempotency When Retrying POST

Send the same `Idempotency-Key` and same payload twice. Verify that the server creates only one logical operation and returns consistent results. Then resend the same key with a different payload; the server must reject it per contract. Also test duplicate requests while the first is in progress and after the key has expired.

### Verifying 202 Does Not Create Duplicate Jobs

When receiving `202 Accepted`, the client must follow the `monitor` or `status` link. Tests should confirm that the client does not resend the job-creation `POST` simply because the work is still running. Only when the job transitions to a retryable failure state should the client consider the retry action link.

### Verifying Permanent Errors Are Not Retried

For `400`, `403`, `404`, or `422`, verify that the retry policy stops and does not continue sending requests. For `429` or `503`, verify that the client honors `Retry-After`, the maximum attempt count, and the deadline.

## Common Pitfalls

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Treating `Retry-After` as a link | Client has no target URI to navigate to. | Use the header for wait duration and a link relation for the target. |
| Assuming `retry` is an IANA relation | Other clients may misunderstand its semantics. | Use an extension relation URI and document it. |
| Retrying POST after a timeout without idempotency | Can create duplicate payments/jobs/records. | Use an idempotency key and server-side deduplication. |
| Generating a new key on every retry of the same operation | Server treats each attempt as a separate logical operation. | Keep the same key and payload within the same logical operation. |
| Reusing a key with a different payload | One key represents multiple business intents. | Server verifies the fingerprint and rejects mismatches. |
| Immediately retrying every 5xx | Increases load while the system is already overloaded. | Classify errors, apply backoff, jitter, and a retry budget. |
| Ignoring `Retry-After` | Client violates the wait time requested by the server. | Wait at least the header duration. |
| Treating `202 Accepted` as a failure | Spawns multiple jobs for the same request. | Follow the `monitor`/`status` link to poll. |
| Checking only the relation without knowing method/body | Client cannot invoke the retry target properly. | Use affordances or extensions describing method and headers. |
| Using links as a substitute for authorization | Client could invoke the target directly after permissions change. | Check permissions and state at the retry endpoint. |

## Key Takeaways

- A retry link points to the target; `Retry-After` specifies the minimum wait time.
- The `retry` relation is not a standard IANA relation; use an extension URI and document its semantics.
- `monitor`/`status` are for tracking `202 Accepted` tasks, not for resending job creation.
- Retries are only appropriate for transient errors and requests that can be re-executed safely.
- `GET`/`HEAD`/`OPTIONS` and idempotent methods can be retried per policy; `POST`/`PATCH` require an explicit idempotency contract.
- Use `Idempotency-Key` with the same key and payload for the same logical operation; the server must persist state and deduplicate.
- `Retry-After` can be `delay-seconds` or an `HTTP-date`; clients must parse both.
- Use exponential backoff, jitter, maximum attempts, a deadline, and a retry budget.
- RFC 9457 Problem Details can be extended with retry metadata; the HTTP `Link` header provides the relation and target.
- Test status, `Retry-After`, relation, target, idempotency, and polling behavior.

## References

- [RFC 9110 – HTTP Semantics, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3)
- [RFC 9110 – 202 Accepted and 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3)
- [RFC 6585 – 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [IETF Internet-Draft – The Idempotency-Key HTTP Header Field, draft-ietf-httpapi-idempotency-key-header-09](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring Framework API – ProblemDetail](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ProblemDetail.html)
