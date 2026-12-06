# PATCH and conditions for using patch formats

In the **INTEGRATION_API_REST** module, HTTP method design always pairs with resources, URIs, and data contracts. This lesson focuses on one scenario: a user updates only part of a customer profile while the system must protect the remaining fields, edit permissions, and data recently updated by someone else.

After this lesson, you can choose between JSON Merge Patch and JSON Patch, specify the exact meaning of absent fields and `null`, design conditional PATCH, and organize patch application in Java/Spring. The examples below are illustrative contracts for a customer management API; business limits are stated explicitly so they can be replaced with your real system's rules.

## 1. How does PATCH request changes?

`PATCH /customers/42` requests applying a patch to customer resource 42. The body is a document describing changes; **the patch format determines how the body is interpreted**. PUT carries a replacement representation, whereas PATCH carries modification instructions. PATCH is neither inherently safe nor inherently idempotent; the server must apply the patch atomically, avoiding partially completed states. These characteristics are specified in [RFC 5789, Section 2](https://www.rfc-editor.org/rfc/rfc5789.html#section-2).

Suppose GET returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-42-v8"

{
  "id": 42,
  "displayName": "An",
  "phone": "0900000042",
  "address": {
    "city": "Huế",
    "postalCode": "530000"
  },
  "tags": ["newsletter", "priority"]
}
```

The user wants to change only the display name. Under a JSON Merge Patch contract, the request can be:

```http
PATCH /customers/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "customer-42-v8"

{
  "displayName": "An Nguyễn"
}
```

Here the URI identifies the customer; `Content-Type` determines how the patch is understood; `Accept` specifies the response format; `If-Match` ties the edit to the read version.

You cannot simply write "accepts JSON" in the contract and expect every client to interpret it identically. One client may assume `null` means delete while another wants to store null; one client wants to replace an entire array while another wants to append an item. These differences must be resolved when choosing the format.

### Distinguishing update needs from business operations

| Screen requirement | Illustrative design | Reason for choice |
| --- | --- | --- |
| Replace entire user-managed notification configuration | `PUT /customers/42/notification-preferences` | Client owns the complete representation of the configuration |
| Edit displayed name and address | `PATCH /customers/42` | Changes can be expressed directly on profile data |
| Add a newsletter subscription with its own identity | `POST /customers/42/subscriptions` | Creates a child resource with its own lifecycle |
| Request a refund for a payment | `POST /payments/81/refund-requests` | Has its own checks, approval, and processing states |

These are modeling choices for the example, not rigid rules forcing every action onto one URI pattern. If "changing a field" actually triggers payment, approval, or document issuance, design around the business meaning instead of letting clients arbitrarily edit internal status fields.

## 2. Finalize the contract before picking a library

For the profile API in this lesson, the development team agrees:

- Accept PATCH only for existing customers; do not create new customers via PATCH.
- `id`, owner, and system roles are server-managed.
- Users may edit `displayName`, `phone`, `address`, and `tags` within granted permissions.
- `displayName` is a non-blank string, max 100 characters; it cannot be deleted.
- `phone` is optional; deleting it makes the property absent from the returned representation.
- When `address` is present, it must have a valid `city`; changing the city may trigger postal code validation.
- Every update requires the read version. Invalid or conflicting patches must not alter data.
- A successful response returns the persisted representation along with the new ETag.

Agreeing on these points separates two questions: "is the patch valid according to the format?" and "is the post-patch state accepted by business rules?" A library may return a completely valid JSON tree that still lacks a required name or contains an unauthorized field.

## 3. JSON Merge Patch: expressing values to change

The media type for JSON Merge Patch is `application/merge-patch+json`. For objects, absent properties are preserved; `null` requests removing the property; objects are processed recursively. Arrays are replaced in whole. A non-object patch replaces the entire target value, so the standard does not restrict patches to objects. See [RFC 7396, Section 2](https://www.rfc-editor.org/rfc/rfc7396.html#section-2).

### 3.1. Example updating multiple fields

Applied to the profile from Section 1:

```json
{
  "displayName": "An Nguyễn",
  "phone": null,
  "address": {
    "city": "Đà Nẵng"
  }
}
```

Candidate result before business validation:

```json
{
  "id": 42,
  "displayName": "An Nguyễn",
  "address": {
    "city": "Đà Nẵng",
    "postalCode": "530000"
  },
  "tags": ["newsletter", "priority"]
}
```

The example reveals an important application concern: the old postal code remains. If that code does not match the new city, the server must reject the request and ask the user to supply additional details. Do not equate "merge succeeded" with "address is valid."

### 3.2. Table distinguishing absent, null, and empty fields

Under the profile contract in question:

| Body sent to server | Candidate result | Next check |
| --- | --- | --- |
| `{}` | Current profile preserved | API must specify response for no-op changes |
| `{"phone": null}` | `phone` property removed | Allowed because phone is optional |
| `{"phone": ""}` | Phone becomes empty string | Reject if empty string is not a valid phone number |
| `{"displayName": null}` | Display name removed | Reject because name is required |
| `{"tags": []}` | Tag list becomes empty | Allowed if user has permission to clear tags |
| `{"address": {}}` | Current address object preserved | Do not treat this as a command to delete address |
| `{"address": null}` | Address removed | Accept or reject per profile rules |

Do not deserialize the request straight into a DTO where both "field omitted" and "field set to null" collapse into the same Java `null`. After that step, the service no longer has enough information to decide whether to preserve or delete.

### 3.3. When should you choose Merge Patch?

A small profile edit screen fits Merge Patch well when users adjust scalar values or nested objects with little need to manipulate individual array items. Client teams can build the body from only the fields the user actually edited.

If the domain must strictly distinguish "property exists with JSON null value" from "property does not exist," consider JSON Patch. For large lists, resending all of `tags` is also awkward for clients and increases the risk of overwriting someone else's changes.

The profile API may restrict the patch root to an object to protect the profile's shape. Then a body of `null`, an array, or a string is rejected per the application contract, even though they are valid JSON values with defined semantics in the Merge Patch spec.

## 4. JSON Patch: expressing concrete operations

JSON Patch uses the media type `application/json-patch+json`. The body is an array of operations executed sequentially; each later operation sees the result of earlier ones. The six standard operations are `add`, `remove`, `replace`, `move`, `copy`, and `test`. Failure in any operation prevents the patch from completing successfully. See [RFC 6902, Sections 3–5](https://www.rfc-editor.org/rfc/rfc6902.html#section-3).

Example on a profile that still has a phone number:

```http
PATCH /customers/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json
If-Match: "customer-42-v8"

[
  { "op": "test", "path": "/displayName", "value": "An" },
  { "op": "replace", "path": "/displayName", "value": "An Nguyễn" },
  { "op": "remove", "path": "/phone" },
  { "op": "add", "path": "/tags/-", "value": "beta-user" }
]
```

| Operation | Meaning to remember |
| --- | --- |
| `add` | Adds an object member or inserts an array element; an existing object member may be replaced |
| `remove` | Removes the value at an existing location |
| `replace` | Replaces the value at an existing location |
| `move` | Takes the value from `from`, removes the source, and adds it at `path` |
| `copy` | Copies the value from `from` to `path` |
| `test` | Compares the value at `path` with `value`; fails if unequal |

When replacing an existing property with `{"op":"replace","path":"/phone","value":null}`, the result is a null value. That differs from `remove`.

### 4.1. Reading paths accurately

`path` and `from` use JSON Pointer: `/address/city` points to city; `/tags/0` points to the first element. Inside property names, `~` is encoded as `~0`, and `/` as `~1`. For example, a property named `a/b` is addressed by `/a~1b`. An empty pointer string points to the whole document. See [RFC 6901, Sections 3–4](https://www.rfc-editor.org/rfc/rfc6901.html#section-3).

In JSON Patch, `/tags/-` is used as an `add` target to append to the end of an array. When element 0 is removed, subsequent indices shift. Therefore, the client's operation list must be evaluated in order rather than reordered "to optimize."

### 4.2. When should you choose JSON Patch?

A document editor that needs to delete, insert, or move individual entries can benefit from JSON Patch. A sync client can also express explicit operations instead of resending the entire structure.

In return, the client must understand paths and base state. If `/tags/1` used to be the `priority` tag but someone else just deleted element 0, index 1 now points to a different tag. For items with business identity, an API like `/customers/42/subscriptions/{subscriptionId}` often lets clients express intent more stably.

`test` is useful when a client wants to state a precondition on a field. It does not by itself protect other fields from concurrent updates; checking and writing data still need a concurrency control mechanism.

## 5. Choosing a format based on data and clients

| Design question | Merge Patch | JSON Patch |
| --- | --- | --- |
| Form only edits a few values | Easy to build body from modified fields | Must translate changes into an operation list |
| Need to store JSON null as a value | Cannot directly express setting an object member to null | Can use `add` or `replace` with `value: null` |
| Need to edit individual array elements | Resends whole array | Has index-based operations |
| Need precondition on an old value | Handled via HTTP preconditions or app rules | Has the `test` operation |
| Client knows little of internal structure | Can expose a small, clear update schema | Requires careful documentation and path restrictions |

For the profile in this lesson, you can start with **Merge Patch only** and add JSON Patch when specific operation needs warrant it. Supporting both formats simultaneously doubles the contracts, permission checks, and test scenarios to maintain.

If an API defines a custom update body under `application/json`, it must document that body's exact rules. Do not call it JSON Merge Patch if its handling of null or arrays differs from the standard.

### Advertising supported formats

The API can respond to OPTIONS as follows:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

`Allow` advertises methods, while `Accept-Patch` advertises the patch media types the resource accepts. When rejecting a format with 415, the response can include `Accept-Patch` so clients know valid options. See [RFC 5789, Sections 2.2 and 3](https://www.rfc-editor.org/rfc/rfc5789.html#section-3).

The list above is appropriate only when the server actually implements both formats. If the product initially accepts Merge Patch, advertise only the corresponding media type. For cross-origin browser calls, CORS configuration must also permit PATCH along with required request headers, and expose `ETag` if JavaScript needs to read it.

## 6. Preventing overwrites with If-Match and conditional saves

Suppose two users both read customer v8:

1. User A updates the phone number; the server saves v9.
2. User B changes the city based on v8 data.
3. If B resends the old address and the server accepts unconditionally, a newer change can be overwritten.

`If-Match` uses strong ETag comparison. A weak validator like `W/"customer-42-v8"` does not satisfy strong comparison; `If-Match: *` only checks existence and does not lock onto a specific version. When the version precondition no longer holds, servers typically return `412 Precondition Failed`. See [RFC 9110, Section 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

Under this lesson's contract, B sends:

```http
If-Match: "customer-42-v8"
```

The server is at v9 and rejects the request. The client re-reads the data, shows differences if needed, and constructs a new patch against the current version. Do not automatically swap the header for the new ETag and resend the old patch without reviewing the user's intent.

If the API requires conditional requests, omitting the condition can return `428 Precondition Required`, defined in [RFC 6585, Section 3](https://www.rfc-editor.org/rfc/rfc6585.html#section-3). This is a published API policy, not a mandatory rule for every PATCH endpoint.

### 6.1. Comparing ETag in the controller alone is not enough

Two requests can concurrently pass a v8 comparison in Java before either writes to the database. Commit time must also be protected:

```sql
UPDATE customers
SET profile_json = :newProfile,
    version = version + 1
WHERE id = :customerId
  AND version = :expectedVersion;
```

This example assumes every profile change increments the same `version` column. If the update affects 0 rows because the version changed, the service must not report success. After classifying the cause, the service returns the error matching the request's preconditions; for the stale ETag in the example, that is 412.

You can use storage-layer optimistic locking or appropriate locks. Whichever you choose, the version check and the write must protect the same resource state together. A transaction wrapping only a `save` call while reading and checking outside it can still let concurrent updates slip through.

The ETag illustrated in this lesson is valid as a strong validator only if the server ensures the version changes whenever the selected representation changes. Representation variants or alternative ETag calculation schemes must be designed consistently.

## 7. Atomicity, idempotency, and retries are three separate issues

Suppose a patch includes renaming, removing phone, and adding a tag. If the final operation fails, name and phone must also keep their pre-request state. A suitable flow for the example:

```text
Authenticate and check resource access permission
  -> Check media type and patch structure
  -> Read state + version
  -> Check If-Match precondition
  -> Check permissions for affected fields/paths
  -> Apply entire patch to a copy
  -> Validate schema and business rules on final result
  -> Perform conditional save inside transaction
  -> Commit and return representation + ETag
```

Do not mutate an ORM-managed entity directly before the patch is accepted. A swallowed exception or unexpected flush can persist partial data.

Regarding retries, consider what the operation means:

- Setting `displayName` to the same value usually preserves the same state when reapplied, assuming no business rule triggers additional changes.
- `add` of a tag to `/tags/-` can append the same tag multiple times if applied repeatedly.
- Resending a request with the old ETag after the first commit will normally receive 412 under the example policy. That error does not tell the client for certain whether its own first request succeeded or another user updated in between.

If a client loses connectivity after sending, it must reconcile current state or use a request-tracking mechanism designed by the API. An additional `Idempotency-Key` contract, if provided, must define key scope, retention window, how same-key different-payload is detected, and how results are replayed. Adding a header name to documentation alone does not create duplicate-execution protection.

If updating a profile triggers emitting events, for example, events can be written to an outbox table in the same transaction. Publishers and consumers still need duplicate handling. Database transactions do not automatically make sending emails or calling external systems atomic.

## 8. Checking permissions per change

Permission to PATCH a profile does not mean permission to edit every JSON property.

With Merge Patch, the server checks requested fields as well as fields affected by replacing an entire object or array. With JSON Patch, the server checks both `path` and `from`. For example, `copy` from a private field to an editable field can leak data if only the destination is checked.

A policy for the profile API:

| Data area | Illustrative policy |
| --- | --- |
| `/displayName`, `/phone` | Profile owner or authorized staff |
| `/address` and declared subfields | Check address edit permission and validity of final address |
| `/tags` | Restrict which tags each user group may modify |
| `/id`, `/ownerId`, `/roles` | Disallowed from modification via profile endpoint |
| Root path | Reject replacing entire document in this contract |
| Undeclared profile field | Reject to avoid accepting unintended changes |

Do not use raw string checks like `startsWith("/address")` as your entire authorization check: it can mistakenly match `/addressBook`. Parse the JSON Pointer and inspect individual path tokens and actual operations.

Besides write permissions, examine read permissions for `test` and `from`; a pass or fail response can leak information. Bounding body size, operation count, JSON depth, and copy cost prevents a small-line patch from consuming excessive resources.

## 9. Illustration in Java/Spring

### 9.1. Declaring media types on the controller

Spring MVC supports `@PatchMapping` and `consumes`/`produces` conditions to route by method, request type, and response type. See [Spring documentation on request mapping](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html).

Below is a controller skeleton for a **Spring MVC setup using Jackson 2.x**. Types `CustomerPatchService` and `UpdatedCustomer` are application contracts to implement; this is not a standalone runnable server program.

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class CustomerPatchController {
    private final CustomerPatchService service;

    CustomerPatchController(CustomerPatchService service) {
        this.service = service;
    }

    @PatchMapping(
        path = "/customers/{id}",
        consumes = "application/merge-patch+json",
        produces = "application/json"
    )
    ResponseEntity<JsonNode> patch(
        @PathVariable("id") long id,
        @RequestHeader(name = "If-Match", required = false) String ifMatch,
        @RequestBody JsonNode patch,
        Principal principal
    ) {
        UpdatedCustomer updated =
            service.mergePatch(id, ifMatch, patch, principal);

        // service has committed; etag is a quoted header value.
        return ResponseEntity.ok()
            .header("ETag", updated.etag())
            .body(updated.body());
    }
}
```

Making `If-Match` optional at binding lets the service/exception handler explicitly return 428 per contract rather than receiving the framework's generic missing-header error. If a project uses a different Jackson generation, adjust imports and JSON converters to match the project setup.

The annotation only selects the handler. It does not automatically execute Merge Patch, block forbidden fields, or resolve optimistic locking.

### 9.2. Distinguishing absent from null before applying

Example logic at the JSON boundary, not used directly to mutate an entity:

```java
if (patch.has("phone")) {
    JsonNode value = patch.get("phone");

    if (value.isNull()) {
        // Sent phone: null -> request removing the phone property.
    } else if (value.isTextual()) {
        // Sent new value -> validate and normalize phone number.
    } else {
        // Reject: data type does not match profile contract.
    }
} else {
    // Did not send phone -> keep existing information.
}
```

Using `hasNonNull("phone")` as the sole condition makes the deletion branch disappear. If using a standard DTO with nullable fields, a separate representation for "not sent" is required.

### 9.3. Service responsibility boundary

The service can be described with the following pseudocode:

```text
mergePatch(id, ifMatch, patch, actor):
    require actor is authenticated
    require patch root is an object
    begin transaction

    current = read profile and version
    verify actor may edit this profile
    check If-Match per API policy
    check patched fields are permitted to be edited

    candidate = apply RFC 7396 to a copy of current
    verify candidate still has required fields
    validate data types and cross-field constraints
    explicitly map allowed fields to storage model

    update with expectedVersion
    if conflict: rollback and return version-precondition error
    record needed audit/outbox entries in same transaction
    commit

    return saved representation and matching ETag
```

A patch library should own format semantics; the service owns permissions, business rules, and conditional persistence. There is no need to rewrite a JSON Patch interpreter using strings and scattered `Map.put` calls.

In particular, Bean Validation on a patch DTO is insufficient when that DTO omits many fields. Validate the **final candidate state**, where name, address, and cross-field constraints coexist.

## 10. Success and error responses

Example response after changing only the name:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-42-v9"

{
  "id": 42,
  "displayName": "An Nguyễn",
  "phone": "0900000042",
  "address": {
    "city": "Huế",
    "postalCode": "530000"
  },
  "tags": ["newsletter", "priority"]
}
```

204 may be chosen if the contract returns no body; 204 carries no response content. Never return 200 with candidate data when commit has not succeeded. Meanings of HTTP success and error codes are described in [RFC 9110, Section 15](https://www.rfc-editor.org/rfc/rfc9110.html#section-15).

The table below shows the mapping chosen for the illustrative API:

| Scenario | HTTP status |
| --- | --- |
| Unreadable JSON or malformed patch operation structure | 400 |
| Lacks valid authentication credentials | 401 |
| User not permitted to edit requested resource/field | 403 |
| Customer does not exist per endpoint policy | 404 |
| Endpoint does not support PATCH method | 405, with `Allow` |
| Unsupported patch media type | 415 |
| Missing update precondition required by API | 428 |
| Sent ETag no longer matches | 412 |
| Business conflict; or `test` failure under this contract | 409 |
| Structurally valid patch producing an invalid profile | 422 |

Operational errors such as removing a nonexistent path must also be classified and documented consistently. Do not let default internal exceptions turn every patch error into 500.

Example of a custom application error envelope:

```json
{
  "code": "CUSTOMER_PATCH_INVALID",
  "message": "Display name cannot be deleted.",
  "violations": [
    {
      "path": "/displayName",
      "reason": "required"
    }
  ]
}
```

For JSON Patch, the index of the failing operation can be included for client correlation. Avoid putting full patches, tokens, or sensitive values in messages and logs. Error details should suffice to fix the request while respecting data read permissions.

## 11. Describing the contract in OpenAPI

OpenAPI lets you declare separate schemas per media type in request bodies and describe headers/responses. The excerpt below uses **OpenAPI 3.1** syntax; see [OpenAPI 3.1.1 Specification](https://spec.openapis.org/oas/v3.1.1.html#request-body-object).

This example documents an endpoint accepting only Merge Patch for `displayName` and `phone`, a narrowed profile scope to keep the schema clear:

```yaml
paths:
  /customers/{id}:
    patch:
      summary: Partially update a customer profile
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
        - name: If-Match
          in: header
          required: true
          description: Strong ETag from the most recent profile read
          schema:
            type: string
          example: '"customer-42-v8"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                displayName:
                  type: string
                  minLength: 1
                  maxLength: 100
                  pattern: '\S'
                phone:
                  type: [string, 'null']
                  description: Absent keeps current; null removes property
            example:
              displayName: An Nguyễn
              phone: null
      responses:
        '200':
          description: Saved; returns current profile representation
          headers:
            ETag:
              description: ETag of the post-update representation
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
        '412':
          description: Version changed; profile must be re-read
        '415':
          description: Patch media type not supported
        '422':
          description: Update result violates profile contract
        '428':
          description: Required update precondition missing
```

Patch fields are not marked `required` simply because they are required in the complete resource: clients are allowed not to modify them. In the example, `displayName` disallows null directly in the schema, while `phone` accepts null to express deletion.

When extending to address and tags, add corresponding schemas, array limits, and permission notes. The excerpt is not a complete OpenAPI document; a real document still needs authentication config, response/error schemas, and endpoint error codes.

The schema does not replace authorization checks or business constraints. Nor does it apply the patch to current state to verify whether the final result remains valid.

## 12. Testing against the contract and persisted state

The following scenarios serve as a practical API testing guide. Every error case should inspect both the response and persisted data afterward.

| Practice case | What to observe |
| --- | --- |
| Merge Patch changing only name | Phone, address, and tags remain unchanged |
| Omitting `phone` vs. sending `phone: null` | The two requests have two distinct effects |
| Sending `tags: []` | Empty list stored per contract |
| Modifying one subfield of address | Remaining field preserved and final address validated |
| Removing required name | Returns error; pre-request profile intact |
| Sending admin field like `roles` | Rejected, not mapped into entity |
| JSON Patch with valid first op and failing later op | Effect of first operation is not saved |
| Two requests using same ETag committing concurrently | Only one update passes version precondition |
| Sending wrong media type | 415; do not guess format from JSON shape |
| `copy` from unreadable path | Does not leak data into destination field |
| Timeout after commit followed by resend | Client handles uncertain outcome per retry contract |

In Spring tests, requests can be sent via MockMvc to check binding, media types, and error mapping. Version-contention cases need integration tests against a real persistence mechanism; mocking a repository that always reports success does not prove lost-update prevention.

With sensitive data, use dummy profiles and verify logs contain no tokens or private values. Functional PATCH testing must verify that state outside the request's scope remained untouched.

## 13. Common design mistakes

**Sending a partial body while using PUT like a selective update.** This leaves clients guessing whether omitted fields are preserved or cleared. Define clear replacement contracts and patch contracts per endpoint.

**Calling a JSON object Merge Patch while ignoring null.** Users will be unable to delete properties even when sending the right format. Preserve whether a field was sent from the start of processing.

**Applying the patch directly onto an entity before validating.** When a later operation fails, earlier effects may already have entered the persistence context. Build candidate state and persist only after the whole request is accepted.

**Allowing all fields to be edited because the user is signed in.** Login checks do not replace per-region edit permissions. Explicitly map allowed fields and check sources of move/copy operations.

**Using ETag while writing data unconditionally.** Checks at request entry can pass while data changes before commit. The storage mechanism must detect this condition.

**Automatically retrying every PATCH on network errors.** Array append operations can repeat effects. Design clients around patch semantics, version preconditions, and request-identification mechanisms if the API supports them.

A complete PATCH endpoint connects four parts: **client update intent, published patch format, permissions and rules on the final state, and atomic persistence with version control**. Choosing a library is an implementation step after these four parts have a clear contract.
