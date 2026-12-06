# PUT and state replacement semantics at a client-known URI

## 1. Lesson objectives

In a REST API, the URI identifies a resource, while the HTTP method describes the client's intent toward that resource. `PUT` expresses the intent to create or replace the state of the target resource with the state described in the request content.

After this lesson, you can:

- Choose `PUT` when the client knows the target URI and wants to send a full replacement state.
- Clearly define which portion of state the client manages, and how missing fields and `null` values are handled.
- Distinguish replacement with `PUT`, partial updates with `PATCH`, and processing with `POST`.
- Explain idempotency without confusing it with identical responses every time.
- Select appropriate status codes and HTTP preconditions for creation, replacement, or update conflicts.
- Apply this contract in Java/Spring and identify scenarios to test.

The running example is a user's notification preferences resource:

```text
/users/u-42/notification-preferences
```

The client knows `u-42` and knows the URI pattern from the API contract, so it can identify the preferences URI even before preferences exist. Knowing the URI does not mean the client has permission to edit the resource; authentication and authorization remain independent requirements.

## 2. Core semantics: desired state at a specific URI

Suppose the current preferences are:

```json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "digestFrequency": "DAILY"
}
```

The client wants to replace the entire configuration with a new state:

```http
PUT /users/u-42/notification-preferences HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "emailEnabled": false,
  "smsEnabled": true,
  "digestFrequency": "OFF"
}
```

If the server accepts and succeeds, the new configuration state corresponds to the content the client sent. The server does not take absent fields and silently keep old values as in a partial update.

A helpful way to phrase it is:

> The client says: "Make the resource at this URI have the state described in the representation I am sending."

A representation is how a resource is expressed on the wire, such as JSON. A representation is not necessarily a copy of a database row. The server may store data across multiple tables, enforce business constraints, or provide multiple representations.

Therefore, `PUT` should not be interpreted as "delete the old row and insert a new row." That is an implementation choice that can cause foreign-key errors, lost history, or unintended identity changes. State can usually be updated within a transaction while preserving resource identity.

### 2.1. What does "client-known URI" mean?

The client knows the exact target resource before sending the request. This could be:

- A URI returned by the server from an earlier read.
- A URI specified by the API documentation, such as preferences tied to a known user.
- A URI containing a key the client is allowed to choose, such as a document code within a namespace the client manages.

The client does not necessarily choose every identifier. What matters is that the request specifies the URI of the resource that will receive the new state.

Compare two designs:

```http
POST /documents
Content-Type: application/json

{"title":"Operations Guide"}
```

The server chooses the new document URI, e.g., `/documents/d-901`, and returns it to the client.

```http
PUT /documents/client-guide
Content-Type: application/json

{"title":"Operations Guide","body":"..."}
```

The client already specified the URI `/documents/client-guide`. The API must allow clients to manage this name; not every API needs to support that creation pattern.

### 2.2. PUT does not automatically mean upsert

HTTP allows using `PUT` to create a resource at a URI that currently has no representation. However, an API may choose to support replacing only existing resources.

For example, for `/users/u-42/notification-preferences`:

- If the user exists and the API allows creating preferences when absent: `PUT` may create the preferences.
- If the API requires preferences to be initialized by another flow: `PUT` must not create them implicitly.
- If user `u-42` does not exist: the request does not mean automatically creating both the user and any missing parent resources.

The contract must state this policy explicitly. Do not infer a creation policy solely from the method name.

## 3. "Full replacement" must have a clear boundary

A good `PUT` contract fully defines the portion of state the client is permitted to write. It does not require the client to send every internal server attribute.

For the notification preferences resource, suppose the write contract consists of exactly three fields:

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `emailEnabled` | boolean | Yes | Accepts only `true` or `false` |
| `smsEnabled` | boolean | Yes | Accepts only `true` or `false` |
| `digestFrequency` | string | Yes | One of `OFF`, `DAILY`, `WEEKLY` |

The user identifier comes from the URI. Information such as storage version, creation time, and actor are server-managed. The API does not allow clients to write those fields arbitrarily.

Separating the write model from the read model avoids forcing clients to echo back read-only data. For instance, the response might include `updatedAt`, while the replacement request does not need that field. When using OpenAPI, express this boundary with separate request/response schemas or appropriate read-only markers.

### 3.1. Omitted fields must not silently mean "keep unchanged"

The following request does not satisfy the example contract:

```http
PUT /users/u-42/notification-preferences HTTP/1.1
Content-Type: application/json

{
  "emailEnabled": false
}
```

The server must reject it because `smsEnabled` and `digestFrequency` are missing. In this lesson, the API uses `400 Bad Request` for validation errors. Another API may choose `422 Unprocessable Content` for syntactically valid content that violates schema or business rules, as long as the contract and handling are consistent.

If the server kept the two old values and only changed `emailEnabled`, the endpoint would be applying a partial merge under the name `PUT`. This makes outcomes hard to predict for contract readers, especially during retries or concurrent edits.

For optional fields, the contract must still define what omission means: clearing the value, resetting to a default, or rejecting during replacement. There is no universal JSON rule that every missing field in `PUT` automatically becomes `null`.

### 3.2. Distinguish missing field, null, and empty value

The following three requests have different data meanings:

```json
{}
```

```json
{"digestFrequency": null}
```

```json
{"digestFrequency": ""}
```

In the example contract, all three are invalid: the field is required, does not accept `null`, and an empty string is not in the allowed value set. For a different resource, `null` could indicate intent to clear a value if the API defines it that way.

In Java, using `Boolean` combined with required-field validation detects missing or `null` cases. Using primitive `boolean` can turn an absent field into `false` during deserialization, losing the ability to detect missing data.

### 3.3. Fields not allowed to be written

For example, the client also sends:

```json
{
  "emailEnabled": false,
  "smsEnabled": true,
  "digestFrequency": "OFF",
  "userId": "u-99",
  "role": "ADMIN"
}
```

The server must ensure `userId` and `role` cannot affect the persisted state. The policy of rejecting vs. ignoring unknown fields must be documented; this lesson's example chooses to reject so clients catch errors early.

Do not deserialize the request directly into an entity and save the entire entity. Use a DTO listing the writable fields, resolve the user from the URI, and check the principal's permissions for that user.

## 4. Idempotent: repeating the same intent does not double the desired effect

`PUT` is an idempotent method. Given the same valid request, the intended effect on the server when executed multiple times must be equivalent to executing it once.

Let `P(S, R)` be the result of applying representation `R` to state `S`. For a valid replacement with no intervening updates and ignoring internal incidental effects:

```text
P(P(S, R), R) = P(S, R)
```

Sending `emailEnabled = false` twice still leaves email disabled. There is no meaning of "toggling email state one more time."

### 4.1. Idempotent does not require identical responses

If the API allows creation via `PUT`:

```text
First call: PUT /users/u-42/notification-preferences → 201 Created
Next call:  PUT /users/u-42/notification-preferences → 204 No Content
```

Both bring the resource to the same desired state. The difference between creation and replacement status codes does not break idempotency.

The server may still log each request or record processing history. However, do not use that as an excuse to execute uncontracted repeated business actions. An endpoint `PUT /accounts/a-1/balance` that adds money on each request has a completely different effect from setting a balance to a specific value.

### 4.2. Retrying when no response is received

Suppose the server saved the preferences, but the connection broke before the client received the response. The client does not yet know whether the request succeeded.

With `PUT`, resending the same representation continues to express the same desired state. This is why idempotency helps when network errors occur.

However, retrying does not mean ignoring all conditions:

- Do not infinitely retry validation or permission errors.
- If the request includes `If-Match`, the version may have changed after the first write; a retry may receive `412 Precondition Failed`.
- If another client wrote in between, an unconditional `PUT` can overwrite their update.
- If updating preferences triggers sending notifications, creating invoices, or emitting events, design separately so retries do not duplicate unintended business effects.

Method idempotency does not replace concurrency control or provide exactly-once guarantees across an entire distributed system.

## 5. PUT differs from PATCH and POST in request intent

| Scenario | Common suitable method | Meaning |
| --- | --- | --- |
| Client has complete new configuration at a known URI | `PUT` | Create or replace state per contract |
| Client wants to modify only part of the configuration | `PATCH` | Apply a change document per specified media type |
| Client sends data for server to create resource and pick URI | `POST` | Server processes content at target resource, usually a collection |
| Client requests executing a business action | Often `POST` on an appropriate resource | E.g., request resending a notification or starting a processing run |

Full replacement example:

```http
PUT /users/u-42/notification-preferences HTTP/1.1
Content-Type: application/json

{"emailEnabled":false,"smsEnabled":true,"digestFrequency":"OFF"}
```

Partial change example using JSON Merge Patch, if supported by the API:

```http
PATCH /users/u-42/notification-preferences HTTP/1.1
Content-Type: application/merge-patch+json

{"emailEnabled":false}
```

In JSON Merge Patch, omitted fields remain unchanged; `null` removes the corresponding object member. That rule belongs to the patch format and must not be arbitrarily applied to `PUT` JSON bodies.

Not every `PATCH` is idempotent. Setting a fixed value can be idempotent, whereas a change document incrementing a counter may not be. Nor should you pick an HTTP method solely from repository method names like `save`, `update`, or `upsert`.

## 6. Status codes and response contracts

### 6.1. Synchronous success

| State before request | Outcome | Suitable response |
| --- | --- | --- |
| No resource exists and API permits creating with `PUT` | Created successfully | `201 Created` |
| Resource already exists | Replaced, returns representation in body | `200 OK` |
| Resource already exists | Replaced, returns no body | `204 No Content` |

A creation response can return `Location` to confirm the resource's URI:

```http
HTTP/1.1 201 Created
Location: /users/u-42/notification-preferences
Content-Length: 0
```

Because the request was already directed to the target URI, do not design `PUT /users/u-42/notification-preferences` to silently create the primary resource at a different random URI. If the server needs to choose the URI, revisit a `POST` design.

Replacement response without a body:

```http
HTTP/1.1 204 No Content
```

Do not include `{}` or a JSON message in a `204` response. If a body is needed, use `200` and document the response schema.

If only accepting asynchronous work, `202 Accepted` may be appropriate. In that case, the server is not claiming the resource state has finished being replaced; the contract must give the client a way to track the outcome.

### 6.2. Errors to distinguish

| Code | Illustrative case |
| --- | --- |
| `400 Bad Request` | Malformed JSON or missing required fields per this lesson's policy |
| `401 Unauthorized` | Lacks valid authentication credentials |
| `403 Forbidden` | Authenticated but lacks permission to edit preferences |
| `404 Not Found` | User does not exist, or API forbids creating missing preferences resource |
| `405 Method Not Allowed` | URI has a resource but does not support `PUT`; response must include appropriate `Allow` |
| `409 Conflict` | Current business state disallows replacement, e.g., preferences locked by org policy |
| `412 Precondition Failed` | `If-Match` or `If-None-Match` precondition not met |
| `415 Unsupported Media Type` | Content-Type not supported by endpoint |
| `428 Precondition Required` | API requires overwrite-protection condition but client omitted it |

An API may use `404` to avoid disclosing resource existence to unauthorized callers. This choice must be consistent with the system's access policy.

Do not use `409` for every error case. If the client supplied an HTTP precondition and that precondition failed, `412` expresses it more accurately.

## 7. Preventing lost updates with ETag and If-Match

Full replacement is especially prone to overwriting data when two clients work concurrently.

Example:

1. A and B both read preferences at version 7.
2. A enables SMS and submits the new configuration successfully.
3. B intends only to change email, yet resends the full copy read from version 7.
4. If the server accepts unconditionally, B's configuration can turn SMS back off, losing A's change.

This is a lost update. One solution is for clients to read a validator via `GET` and send `If-Match` when writing.

### 7.1. Reading representation with validator

```http
GET /users/u-42/notification-preferences HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-7"
Cache-Control: private, no-cache

{"emailEnabled":true,"smsEnabled":false,"digestFrequency":"DAILY"}
```

`ETag` is an opaque server-issued value; clients store and resend the exact value, including quotation marks. Do not derive ETags from IDs or increment version numbers client-side in headers.

For use with `If-Match`, a strong validator is required. A weak ETag like `W/"preferences-7"` does not satisfy `If-Match`'s strong comparison. If the server generates ETags from a database version, that version must change whenever the corresponding representation changes and be designed consistently with any representation variants provided.

### 7.2. Conditional replacement

```http
PUT /users/u-42/notification-preferences HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "preferences-7"

{"emailEnabled":false,"smsEnabled":true,"digestFrequency":"OFF"}
```

The server performs the replacement only if the current representation still matches the sent validator. Checking and writing must be atomic in the storage layer; checking in the controller and writing afterward without locks or version conditions leaves a race condition.

If A updated first, B's request with the stale validator receives:

```http
HTTP/1.1 412 Precondition Failed
```

The client should read the new state and let the user or business logic decide how to combine changes. Do not automatically strip `If-Match` and resend, as that defeats the lost-update protection.

### 7.3. "Create only if absent" condition

When the API allows creation via `PUT`, the client can use:

```http
PUT /users/u-42/notification-preferences HTTP/1.1
Content-Type: application/json
If-None-Match: *

{"emailEnabled":true,"smsEnabled":false,"digestFrequency":"DAILY"}
```

If the resource has no current representation and other conditions are valid, the server can create it and return `201`. If it already exists, the precondition fails and the server returns `412`, leaving existing data intact.

`If-Match: *` instead means requiring that the resource already exists; it does not bind to a specific version and therefore does not protect against all lost updates the way a specific ETag does.

### 7.4. Retrying conditional requests

After a successful request whose response was lost, retrying with the old `If-Match` can receive `412`. That does not prove the first call failed.

The client can re-read the resource to determine current state and proceed per business needs. Data matching the desired state only confirms current state; it does not by itself prove the prior request was the actor that wrote it. If tracking a specific execution is needed, a dedicated mechanism to identify and store execution outcomes is required.

## 8. Implementation outline in Java/Spring

This section illustrates controller, DTO, and conditional save boundaries. These are design fragments, not a complete Spring application with security configuration, persistence, and exception handlers.

### 8.1. DTO for replacement state

```java
import jakarta.validation.constraints.NotNull;

public record ReplaceNotificationPreferencesRequest(
        @NotNull Boolean emailEnabled,
        @NotNull Boolean smsEnabled,
        @NotNull DigestFrequency digestFrequency
) {
    public enum DigestFrequency {
        OFF, DAILY, WEEKLY
    }
}
```

When the request is validated, all three fields must have valid values. Unsupported enum values must be handled as request errors per the contract.

This DTO alone does not enforce all API rules. The JSON reader must be configured to reject unknown fields if the contract selects that policy; data type strictness must also be configured appropriately so strings or numbers are not accidentally coerced into booleans. Access permissions, HTTP preconditions, and business constraints belong to other processing steps.

### 8.2. Controller for replacing an existing resource only

The example below selects a concrete policy: replace only existing preferences and require `If-Match`. The creation branch described earlier is a different contract choice, not automatically supported by this controller.

```java
import jakarta.validation.Valid;
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class NotificationPreferencesController {
    private final NotificationPreferencesService service;

    public NotificationPreferencesController(
            NotificationPreferencesService service) {
        this.service = service;
    }

    @PutMapping(
            path = "/users/{userId}/notification-preferences",
            consumes = "application/json"
    )
    public ResponseEntity<Void> replace(
            @PathVariable("userId") String userId,
            @RequestHeader(value = "If-Match", required = false)
            String ifMatch,
            @Valid @RequestBody
            ReplaceNotificationPreferencesRequest request,
            Principal principal) {

        service.replaceExisting(
                principal, userId, ifMatch, request);

        return ResponseEntity.noContent().build();
    }
}
```

`NotificationPreferencesService` is the business boundary to implement. The controller intentionally passes both principal and target URI user ID down to the service; do not trust a `userId` supplied in the body. Security configuration must require authentication before the endpoint executes.

The contract of `replaceExisting` must guarantee:

1. The principal has permission to edit preferences for `userId`.
2. The target resource exists per endpoint policy.
3. Missing `If-Match` is returned as `428`.
4. Syntactically invalid headers are rejected per contract; valid headers are evaluated per HTTP semantics.
5. The representation is fully replaced, and condition checking plus writing occur atomically.
6. Valid conditions that no longer match return `412` without writing data.
7. An exception handler maps errors to consistent HTTP codes and error bodies rather than defaulting business errors to `500`.

The `If-Match` parser must handle real syntax such as entity-tag lists and `*`. Do not implement it with `replace("\"", "")` and parse the remainder as a number. Example ETag values only illustrate the protocol; they do not license clients or servers to ignore header syntax.

### 8.3. Full write with version condition

After authorizing and mapping a valid validator to the current version, a save operation can use this idea:

```sql
UPDATE notification_preferences
SET email_enabled = :emailEnabled,
    sms_enabled = :smsEnabled,
    digest_frequency = :digestFrequency,
    version = version + 1
WHERE user_id = :userId
  AND version = :expectedVersion;
```

All three write-state fields receive values from the request. Do not use "if field is present, update only that field" merging for this contract.

If zero rows are updated, the persistence/service layer must classify the cause per policy and check timing: missing resource, mismatched condition, or another conflict. Do not turn zero updated rows into an insert, since the example endpoint only permits replacing an existing resource.

The SQL above illustrates only matching one specific version. Branches for `If-Match: *`, multiple entity-tags, or creation with `If-None-Match: *` must be handled properly before or within the appropriate save operation. For a creation branch, a unique constraint on `user_id` and a transaction prevent two concurrent requests from creating two configurations.

If saving preferences and emitting an event are a coupled business operation, consider persisting the event in the same transaction via an outbox pattern, along with deduplication rules on the consumer. Choosing `PUT` alone does not make effects through a message broker automatically exactly-once.

### 8.4. Be careful returning ETag immediately after PUT

Do not automatically attach the saved state's ETag to every successful `PUT` response. HTTP allows returning validators like `ETag` or `Last-Modified` in a successful `PUT` response only when the received representation is stored without transformation and the validator reflects that new representation.

If the server normalizes JSON, adds fields, alters the representation, or transforms content before storing, this condition must be evaluated. The example controller returns `204` without a validator; the client can perform a subsequent `GET` to obtain the canonical representation and ETag. Omitting ETag on the `PUT` response does not diminish the validity of the `If-Match` check performed for the request.

## 9. Caching and data copies after replacement

`PUT` responses are not cacheable under method semantics. When a cache receives a non-error response for an unsafe method like `PUT`, it must invalidate stored responses for the target URI per HTTP caching rules.

This does not mean all related data across the system refreshes automatically. For example:

- An aggregated list `/users?hasSms=true` may contain information derived from the updated preferences.
- Application caches, Redis, or frontend state might not be HTTP caches.
- A CDN or another cache not on the write request path may not observe the `PUT` response.

Therefore, the design must determine invalidation or revalidation strategies for related copies. For per-user configuration data, cache policy must also fit access scope. `Cache-Control: private, no-cache` in the `GET` example permits private caches to store data while requiring revalidation before reuse; `no-cache` does not mean forbidding storage.

## 10. Scenarios to test

Tests must verify contract-observable behavior, not just check that the controller calls a service method.

| Scenario | Outcome to observe |
| --- | --- |
| Replace preferences with full body and matching condition | Writable fields take the exact new values; `200` or `204` response per contract |
| Omit a required field | Validation error; prior data remains unchanged |
| Send `null`, unknown enum, or wrong data type | Consistently rejected; no partial write |
| Send disallowed field such as `role` | Rejected per example policy; out-of-contract field is not persisted |
| Resend same body unconditionally on permitting endpoint | Desired state does not become addition, toggling, or new record creation |
| Two clients use the same stale ETag | Only the request still satisfying the condition writes; the other receives `412` |
| Omit `If-Match` on condition-requiring endpoint | Receives `428`, no write |
| `If-Match` has weak tag, tag list, or `*` | Evaluates syntax and comparison semantics accurately |
| Client edits preferences of an unauthorized user | Not written despite valid URI and body |
| Missing resource on replace-only endpoint | Not auto-created; returns documented error |
| Create with `PUT` on creation-permitting endpoint | Exact target URI and `201` response |
| Create with `If-None-Match: *` when resource already exists | Receives `412`, preserves existing state |
| `204` response | No body |
| Transaction fails during save | Leaves no partially replaced configuration |

The two test groups for missing resources must run according to the respective endpoint contract. Do not require the same endpoint to both forbid creation and return `201` for the same input conditions.

A particularly valuable integration test reads the ETag, issues two write requests with the same condition, and re-reads the resource. It verifies that lost-update protection is genuinely enforced at the persistence layer rather than merely mocked in unit tests.

## 11. Common design mistakes

### Naming it PUT while processing like PATCH

The server updates only fields present in JSON and keeps the rest, while documentation describes full replacement. Re-align the contract: require a full body for `PUT`, or provide `PATCH` with clear format and semantics.

### Forcing clients to send back the entire entity

Clients have to send `createdAt`, internal flags, and database keys just to update preferences. This exposes storage models and increases the risk of writing privileged fields. Define the resource and write DTO with clear boundaries.

### Treating the method name as authorization

Knowing `/users/u-99/notification-preferences` does not grant permission to edit `u-99`'s configuration. Permissions on the target resource must be checked on every request.

### Assuming idempotency prevents lost updates

Two distinct requests can both be idempotent yet still overwrite each other. Use version preconditions or suitable concurrency control when edits by others must be protected.

### Turning every PUT into a repository upsert

The API states "replace only," yet the repository inserts when not found, silently changing the creation contract. Existence policy must be decided in the business layer and enforced in the save operation.

### Using PUT for repeatable actions

A request meaning "send one more SMS" or "increase quota by 10" does not express replacement state like the preferences example. Model an appropriate action or result resource, and define a dedicated retry mechanism.

## 12. Self-check with a design decision

Suppose a screen only has a toggle for SMS, while the preferences resource has three fields. The frontend holds data read a few minutes earlier.

If the frontend sends `PUT` with all three fields from its old copy, the request can overwrite an email setting changed on another device. Two design options to consider are:

1. Continue using `PUT`, require an ETag, and handle `412` when state has changed. The client must fetch full state to submit a valid replacement.
2. Provide `PATCH` for partial changes, with an appropriate media type and concurrency precondition. If fields have cross-field constraints, the patch must still be validated against the resulting state.

The UI editing only one field does not give `PUT` merge semantics automatically. Method choice must align with request intent and the resource contract.

When designing a `PUT` endpoint, lock down four points: the target URI is known; the replaceable state scope is clear; the creation vs. replace-only policy is published; and concurrent writes have appropriate protection. Only then will response codes, validation, and tests rest on a consistent foundation.
