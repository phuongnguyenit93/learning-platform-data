# GET for reading and the risk of side effects from read operations

In the **HTTP Methods** chapter of the `INTEGRATION_API_REST` module, GET is a commitment about the semantics of a read operation. When calling a URI to view data, a client must be able to reopen that URI without accidentally confirming an order, consuming a one-time code, or sending another email.

This lesson uses a notification and order management system to connect resource design, URIs, status codes, data contracts, caching, and access control with implementation in Java/Spring. These decisions also apply when using other technologies.

## 1. Learning outcomes

After this lesson, you can:

- Design GET for a single resource or a collection with filtering, sorting, and pagination.
- Distinguish semantic safety, idempotency, and cacheability.
- Spot business state changes hidden inside an operation named "read."
- Explain why prefetching, link scanning, retries, and caching make a poorly designed GET dangerous.
- Separate read paths from state-changing commands in a Java/Spring API.
- Write test criteria covering both returned data and post-read state and events.

Prerequisites: HTTP request/response structure, paths, query parameters, JSON, and basic concepts of authentication and authorization.

## 2. What does GET request?

GET requests a representation of the resource identified by the URI. "Safe" means the client does not request a state change; "idempotent" means repeating the request has the same intended effect as calling it once. Neither property promises identical responses every time. See [RFC 9110, Sections 9.2–9.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2).

Example of an order lookup API:

```http
GET /orders/ord-1042 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord-1042",
  "status": "CONFIRMED",
  "total": {
    "amount": "350000",
    "currency": "VND"
  }
}
```

This endpoint's contract is to return order information the caller is authorized to view. It does not include transitioning the order to `CONFIRMED`; that value reflects existing state.

A URI for a collection result can be:

```http
GET /orders?status=CONFIRMED&page=0&size=20&sort=createdAt,desc HTTP/1.1
Host: api.example.test
Accept: application/json
```

Here, query parameters select the set of orders and presentation. Zero-based `page` indexing, `size` limits, and `sort` values must be published in the API contract. They are application decisions, not universal defaults for every REST API.

## 3. Three concepts to keep separate

| Concept | Design question | Example in the notification system |
| --- | --- | --- |
| Semantic safety — safe | Is the client requesting a business state change? | Viewing notification content only retrieves data. |
| Idempotency — idempotent | Does calling the same request again produce additional intended effects? | Viewing again does not create another read confirmation. |
| Cacheability | Under what policy may an existing response be used to answer a later request? | A personal notification list may choose `no-store`. |

In this lesson's example, we design GET to preserve the business state under consideration. If another process just created a new notification, two GET calls on the list may have different contents while both comply with the read contract.

Similarly, `generatedAt`, request trace IDs, and processing time may differ between responses. When testing read semantics, do not merely compare the entire JSON to conclude whether side effects exist.

A command "set `read=true`" can be designed so calling it again yields the same final state. That does not make it a read operation: the first call still requests a business change.

Conversely, choosing `Cache-Control: no-store` is only a response storage decision. It does not fix a GET that executes an order cancellation command.

## 4. Which side effects must be distinguished?

A request passing through a system usually leaves traces. Access logs, metrics, or cache warming are accompanying technical effects; what must be avoided is using GET to request a business state change. The RFC does not require every internal operation inside GET to be strictly read-only. See [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

Classification of several choices in the sample system:

| Behavior inside the GET processing path | Evaluation in this design |
| --- | --- |
| Logging requests and processing time | Operational trace; data in logs must be bounded and protected. |
| Incrementing a request counter to monitor load | Operational metric, not proof that the user read the content. |
| Populating cache from the authoritative data source | Acceptable if it only creates a reproducible copy without altering rights or obligations. |
| Setting `notification.readAt = now()` | Modifies user notification state; requires a separate command. |
| Calling an SMS service to "remind to view notification" | Triggers an external side effect; do not attach implicitly to data retrieval. |
| Deducting a download credit from a customer's purchased package | In this sample contract, that is a consumable entitlement; requires an explicit business flow. |
| Deleting the notification immediately after returning it | Turns reading into resource consumption; unsuitable for this lesson's GET path. |

Technical naming does not determine nature. A row written to `analytics_events` is still a business change if downstream systems use it to pay bonuses, send gifts, or certify training completion.

Conversely, one should not claim that every database write makes GET wrong. A cache stored in a database can still be merely an implementation detail. You need to trace which decisions the written data will affect.

For specialized metering or billing systems, analyze the specific contract; do not infer a blanket rule that every money-related change shares the same HTTP semantics. In this example, consuming user entitlements is a behavior intentionally separated from reading.

## 5. Why must a GET not be equated with an intentional click?

Suppose an application exposes the following endpoint:

```http
GET /orders/ord-1042/cancel HTTP/1.1
Host: api.example.test
```

If the server cancels the order immediately upon receiving the request, any component fetching this URI can trigger the cancellation business flow. Renaming it to `/orders/ord-1042?action=cancel` does not change the problem.

### 5.1. Automated requests and prefetching

A UI page contains a link to the endpoint above. Link crawlers, previewers, or prefetch features may access the URI before the user intends to cancel the order. Whether a request carries sufficient credentials depends on the tool and environment; the design flaw arises when an authorized read is interpreted as a command.

For email confirmation URLs containing a token, email link-scanning tools are an especially notable scenario: authorization to act may reside directly in the URI rather than a cookie. If GET both opens the page and consumes the token, an automated scan can complete the action before the account owner does.

In the sample design, GET opens a confirmation page, while the state-changing request is sent only after an interactive confirmation step. Token expiration and permission checks must still be enforced on the server; the confirmation page alone does not replace those controls.

### 5.2. Retries when responses are lost

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API with flawed GET
    participant M as Email service
    C->>A: GET /invoices/inv-8?sendEmail=true
    A->>M: Send invoice email
    A--xC: Response lost in transit
    C->>A: Resend same GET
    A->>M: Send another invoice email
    A-->>C: 200 OK
```

The client does not know how far the first request got. If the read protocol is used for an email-sending command, a network error can turn into two real emails. Deduplication can reduce the fallout, but the endpoint is still expressing a command via GET.

### 5.3. Caching changes server-side execution counts

Consider `GET /lessons/lesson-9` that both returns content and marks the lesson complete:

1. The first call reaches the server and records completion.
2. Subsequent calls may be served from cache if the response allows it.
3. The server does not re-run the marking branch, even though the UI displayed the content.

Therefore, counting endpoint executions does not reliably reflect how many times users read content. For lesson completion, use a command with its own business definition and clear acceptance criteria.

## 6. A sample incident: opening a notification clears the unread count

Suppose the application has a notification:

```json
{
  "id": "ntf-17",
  "ownerId": "user-7",
  "title": "Order delivered",
  "readAt": null
}
```

The UI calls `GET /notifications/ntf-17` to display a preview. At the same time, the backend sets `readAt` and emits a `NotificationRead` event. When the user opens the list, the unread count drops even though they never opened the detail screen.

The mistake lies in merging two contracts:

- "Show me the content I have permission to access."
- "Record that I have read the notification."

Resources for these two concerns can be designed as follows:

| Purpose | Sample request | Published effect |
| --- | --- | --- |
| Get notification details | `GET /notifications/ntf-17` | Returns data; leaves `readAt` unchanged. |
| Get unread list | `GET /notifications?read=false&page=0&size=20` | Returns filtered list. |
| Record read status for signed-in user | `PUT /me/notification-receipts/ntf-17` with body `{"read":true}` | Creates or updates a read receipt belonging to the caller. |

The receipt URI is proposed by this lesson; it is not a mandatory REST naming rule. Alternative approaches include updating a status resource with PATCH, or creating an acknowledgment request with POST if the business contract calls for it.

With the PUT option above, the contract must specify: the first call records the server-accepted timestamp, and subsequent calls setting the same state do not advance that timestamp or emit another "first read" event. The implementation must also handle concurrent requests. Merely changing an annotation or HTTP method does not automatically satisfy these requirements.

## 7. Authentication, authorization, and CSRF still apply to GET

### 7.1. Semantic safety does not mean public

`GET /notifications/ntf-17` intended only for the owner still requires authentication and permission checks. Do not trust a client-supplied `ownerId` to decide data scope.

A suitable design for the sample system:

1. Obtain the account identifier from the authenticated principal.
2. Query by both `notificationId` and `ownerId`.
3. If no data exists within the caller's scope, return an error result according to the published policy.
4. Apply the same scoping rules to the list, unread count, and detail APIs.

The team may choose `404` to avoid revealing the existence of someone else's notification, or `403` when intentionally indicating denial. What matters in the example is consistency, rather than returning content and relying on the UI to hide it.

### 7.2. State-changing GET opens a CSRF vector

If an API uses session cookies and GET can cancel an order, an external page can attempt to make the browser send a request to that URI. Whether cookies accompany the request depends on configuration and context; this must be evaluated rather than assuming browsers always send or always block them.

OWASP recommends not using GET for state-changing operations and applying CSRF protection for flows that require it. See [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

In the sample system, after moving the confirmation command to PUT or POST, authentication, authorization, and CSRF protection appropriate for the cookie mechanism must still be applied. Changing the method fixes semantics, not the entire security posture.

CORS also does not replace server-side access control. JavaScript on an origin being unable to read a response does not prove a request cannot cause a change.

### 7.3. Do not put secrets in query parameters for GET convenience

Examples to avoid in regular APIs:

```text
GET /accounts/me?access_token=<secret>
GET /customers?identityNumber=<sensitive-value>
```

In the sample implementation, URLs can pass through logs, monitoring tools, browser history, or link-sharing channels. Choose authentication headers and appropriate sensitive-data handling workflows. HTTPS does not eliminate URL storage at both ends.

A pre-signed URL can be an intentional design for document downloads. In that case, the capability-bearing URI must be managed for lifetime, scope, and logging; it does not become an entitlement-consuming command merely by being signed.

## 8. Caching is part of the read contract

Caches can answer GET without re-running the controller. Therefore, the design here avoids placing a mandatory business effect on the read path.

| Response header | Policy meaning |
| --- | --- |
| `Cache-Control: public, max-age=60` | Allows shared caches to store the response, with a 60-second freshness lifetime based on response age. |
| `Cache-Control: private, max-age=30` | Forbids shared caches from storing; private caches may store per policy. |
| `Cache-Control: no-cache` | Do not reuse a stored response without successful revalidation. |
| `Cache-Control: no-store` | Instructs caches not to store the request/response under this directive. |

`no-cache` does not mean "do not store"; `private` also does not mean `no-store`. See [RFC 9111, Section 5.2.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

In the personal notification example, this lesson chooses `no-store` to keep the policy simple. A public catalog endpoint may use caching with a short freshness lifetime. Never copy a `public` header from a catalog endpoint onto a response containing account-specific data.

When using ETags, a conditional read exchange looks like:

```http
GET /public-categories HTTP/1.1
Host: api.example.test
If-None-Match: "categories-v7"
```

```http
HTTP/1.1 304 Not Modified
ETag: "categories-v7"
Cache-Control: public, max-age=60
```

This response has no body. See [RFC 9110, Section 15.4.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.5).

For the sample application, omitting the body must not skip any business operation. If every view strictly requires creating a business receipt, the receipt must have its own flow rather than depending on the `200` vs. `304` branch.

Application-side caches must also preserve account boundaries. For instance, caching by `notificationId` alone while ignoring user scope can break access control even when HTTP headers specify `no-store`.

## 9. GET parameters and status codes in the sample contract

GET with a request body has no standardized general semantics for that content; do not rely on it for normal interoperability. Use path/query parameters for suitable queries, or design a POST with its own contract for complex criteria sets. See [RFC 9110, Section 9.3.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.1).

Notification list example:

```http
GET /notifications?read=false&page=0&size=20&sort=createdAt,desc HTTP/1.1
Host: api.example.test
Accept: application/json
```

```json
{
  "items": [
    {
      "id": "ntf-17",
      "title": "Order delivered",
      "readAt": null
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": false
}
```

An empty set is still a valid result set, e.g., `items: []` and `hasNext: false`. There is no need to produce a "list not found" error just because a filter matches zero records.

The following table is the contract chosen for the lesson's notification API:

| Scenario | Chosen status and behavior |
| --- | --- |
| Detail exists within access scope | `200`, returns `NotificationView`. |
| Valid list, no items | `200`, returns envelope with `items: []`. |
| Invalid query parameter type or `size` out of bounds | `400`, returns error description matching common schema. |
| Unauthenticated for protected resource | `401`, with challenge matching authentication scheme. |
| Detail not found within caller's scope | `404`, does not disclose other owners. |
| Dependent service temporarily unavailable | Map to `5xx` per policy; do not turn into an empty list. |

The error schema should include stable application codes and enough details for the client to handle, without exposing stack traces or internal query details in the response. A good read contract distinguishes "no data" from "unable to read data due to an error."

## 10. Illustrative implementation in Java/Spring

### 10.1. Flawed pattern: reading while marking as read

```java
@GetMapping("/notifications/{id}")
public NotificationView get(@PathVariable("id") String id) {
    Notification entity = repository.findById(id).orElseThrow();
    entity.markAsRead(clock.instant());
    repository.save(entity);
    events.publish(new NotificationRead(entity.getId()));
    return toView(entity);
}
```

This is a flawed illustration, not production-ready code. Beyond folding a command into GET, it omits user scoping. Even if `save()` is removed, mutating an ORM-managed entity can still be persisted at flush time depending on transaction configuration. Remove the mutating behavior itself, not just a single repository call.

### 10.2. Designing the read path with a dedicated return model

The snippet below illustrates the controller and query service boundary. Declarations belong in their respective Java files in an application; the example excludes server startup, datasource, or security layer configuration.

Assume the security layer already requires login for `/notifications/**` and `principal.getName()` returns the system's stable account identifier.

```java
import java.security.Principal;
import java.time.Instant;
import java.util.Optional;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

record NotificationView(
        String id,
        String title,
        String body,
        Instant readAt) {
}

interface NotificationReadRepository {
    Optional<NotificationView> findVisibleByIdAndOwnerId(
            String notificationId,
            String ownerId);
}

@Service
class NotificationQueryService {
    private final NotificationReadRepository repository;

    NotificationQueryService(NotificationReadRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public NotificationView getVisible(String id, String ownerId) {
        return repository.findVisibleByIdAndOwnerId(id, ownerId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Notification not found"));
    }
}

@RestController
@RequestMapping("/notifications")
class NotificationController {
    private final NotificationQueryService queries;

    NotificationController(NotificationQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public ResponseEntity<NotificationView> get(
            @PathVariable("id") String id,
            Principal principal) {
        NotificationView view = queries.getVisible(id, principal.getName());
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
```

`NotificationReadRepository` is a query port requiring a project-provided implementation; it is not a Spring Data repository that works automatically from interface declaration alone. The implementation's contract is to filter by both ID and owner, map to the display DTO, and perform no business state updates.

Benefits of this layout:

- The controller expresses the URI, method, response, and cache policy of the read operation.
- The query service receives no dependencies for sending emails or publishing notification-change events.
- The DTO contains no `markAsRead` method, reducing the chance of accidentally modifying an entity while building the response.
- User scope travels with the query instead of being checked only in the UI.

This is risk reduction via code structure, not complete proof that every implementation has no side effects. You still must inspect repositories, ORM callbacks, interceptors, and downstream services.

### 10.3. `readOnly = true` is a supporting hint, not an absolute barrier

According to [Spring TransactionDefinition.isReadOnly()](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/TransactionDefinition.html#isReadOnly()), the read-only flag is a hint to the transaction subsystem; it does not guarantee every write attempt will fail.

In this example, the annotation expresses intent and may enable optimizations depending on the transaction manager. It does not prevent an HTTP call that sends an email, a Redis write, or writes executed outside the managed transaction.

A read-only database account can serve as an additional safeguard for a dedicated query path. Still, the API must properly design its dependencies and control systems external to that database.

## 11. Expressing the contract in OpenAPI

An OpenAPI excerpt for the detail endpoint can be written as follows:

```yaml
openapi: 3.0.3
info:
  title: Notification API
  version: 1.0.0
paths:
  /notifications/{id}:
    get:
      operationId: getNotification
      summary: Retrieve a notification within the signed-in user's scope
      description: >-
        Returns current content; does not mark as read,
        send new notifications, or emit NotificationRead events.
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Found notification within access scope
          headers:
            Cache-Control:
              description: Example policy is no-store
              schema:
                type: string
                example: no-store
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/NotificationView'
        '401':
          description: Valid authentication credentials required
          headers:
            WWW-Authenticate:
              schema:
                type: string
                example: Bearer
        '404':
          description: No notification within access scope
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    NotificationView:
      type: object
      required: [id, title, body, readAt]
      properties:
        id:
          type: string
        title:
          type: string
        body:
          type: string
        readAt:
          type: string
          format: date-time
          nullable: true
```

This documentation states expected effects explicitly so integrators do not have to guess whether GET changes notification state. A valid OpenAPI document still needs implementation and testing; the `description` field does not enforce server behavior by itself.

When adding a read-receipt endpoint, separately document creation/update conditions, operation permissions, responses, and repeat handling. Do not add `markRead=true` to GET as a way to avoid defining a command.

## 12. What to test to detect state-changing GETs?

A test that only asserts `status == 200` and that JSON contains the right `id` can miss that `readAt` was updated or an email was sent. You must observe post-request consequences.

In the sample system, set up an unread notification for `user-7`, a notification for `user-8`, and observable external dependencies. Snapshot initial state in an isolated test environment.

| Scenario | Response to observe | State/consequences to observe |
| --- | --- | --- |
| Owner GETs detail | `200`, correct content | `readAt` remains null; no new receipts. |
| Same caller repeats GET three times | Valid read responses | No new `NotificationRead`, SMS, or email. |
| GET unread list | Returns scoped notifications | Unread count does not decrease from fetching the list. |
| Another user GETs same ID | Error per `404` policy | Notification is unchanged and content is not leaked. |
| GET with invalid query | `400` error per list contract | No updates or business jobs created. |
| Metadata-only request with HEAD if supported | No body | Does not trigger the mark-as-read branch. |
| PUT receipt command, then GET | GET reflects updated state | Change originates from the authenticated PUT command. |

Pseudocode for the most important integration test:

```text
given:
  user-7 owns ntf-17 with readAt = null
  no read receipt and no NotificationRead event exist for ntf-17

when:
  call GET /notifications/ntf-17 three times as user-7
  wait for any background tasks triggered by the request to finish in the test environment

then:
  all three responses return the expected content for user-7
  re-read data via a new transaction/connection: readAt is still null
  count of read receipts and NotificationRead events for ntf-17 did not increase
  no email or SMS send calls occurred for ntf-17
```

Re-reading via a new transaction or connection avoids inspecting only an in-memory object. If the system uses queues, an outbox, or post-commit hooks, tests must cover that boundary; test transaction rollbacks can hide behavior that only appears on an actual commit.

You can add architecture tests ensuring query paths do not depend on command services, though a dependency check does not replace integration tests. Conversely, do not write tests forcing every GET to produce zero records anywhere in the system: access logs and metrics can still be valid behavior.

## 13. Subtle mutations often overlooked

### Creating defaults when data is missing

`GET /me/preferences` calls `findOrCreatePreferences()` to create default settings. In the sample design, prefer returning a default representation without persisting yet, or initialize settings in a separate account-creation flow/command. If record creation affects quotas, business audits, or downstream workflows, it must be treated as an explicit business decision.

### Returning "next item" by dequeuing

`GET /jobs/next` both returns a job and locks processing ownership so the next read gets a different job. If the goal is claiming work, this lesson suggests `POST /job-claims` to express creating a claim. Keep GET separate for looking up existing jobs or claims.

### Generating a report and emailing it on download

`GET /reports/monthly?email=true` mixes reading a report with emailing a copy. In the sample contract, GET only downloads an existing result or computes a representation within published bounds; requesting a long-running report job or emailing is modeled with a dedicated request resource.

CPU-intensive computation is not automatically a business state-changing command. However, creating a long-lived job, consuming a customer's quota, or dispatching results externally are effects requiring separate analysis. Method choice does not replace load limits, timeouts, or pagination.

### Updating `lastSeen` without clear semantics

If `lastSeen` is strictly operational telemetry, it may be an accompanying trace. If that value extends login sessions, alters account expiration, or triggers customer outreach workflows, its business impact must be evaluated. Do not decide based solely on field name.

### Redirecting GET to another URL that runs a command

A GET endpoint returning a redirect to another GET that cancels an order still retains the same flaw. The entire processing chain must be fixed, including redirect targets, callbacks, and background jobs.

## 14. How to fix a misimplemented endpoint

Suppose clients currently use `GET /notifications/{id}?markRead=true`. A remediation path in the sample project:

1. Define the read contract: return content, check permissions, preserve read status.
2. Design the corresponding receipt resource or update command; publish success criteria and repeat handling.
3. Move write logic and event emission to the command path, including indirectly called dependencies.
4. Add before/after state tests for GET and dedicated tests for the command.
5. Update the UI, integrating clients, and OpenAPI so read acknowledgment comes from the agreed action.
6. Stop allowing GET to execute the command according to the project's published compatibility plan; return a helpful error or keep GET read-only depending on the migration contract.
7. Monitor client errors and business events during the transition.

If the old GET continues mutating data during the transition period, the risk remains throughout that window. Implementation status must be described honestly rather than treating adding a new endpoint as having fixed the old path.

## 15. Completion criteria for a GET design

Before shipping a read endpoint in the sample application, verify:

- The URI and query describe a resource or result set, without hiding a command like `delete`, `confirm`, or `sendEmail`.
- The contract specifies returned data, access scope, pagination, and input errors.
- Controllers, services, repositories, callbacks, and background tasks do not perform business state changes belonging to a different command.
- Repeated calls do not create extra receipts, processing requests, outgoing notifications, or consumed entitlements within the designed scope.
- Cache policy suits public/personal data and cannot leak data across accounts.
- Authentication and authorization are enforced on the server, including for count and list queries.
- Tests observe persistent data and external side effects, not just a `200` response.
- State-changing commands have their own requests, permission conditions, and test criteria.

GET is trustworthy when integrators can use it to retrieve information without guessing whether a read triggers another business action. In the lesson's notification system, viewing content and recording read receipts are two independently expressed and tested contracts.