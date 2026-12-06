# PUT creation, updating, and handling missing fields

## Lesson objectives

In the **HTTP Methods** chapter of the **INTEGRATION_API_REST** module, this lesson focuses on designing a PUT operation grounded in resources, URIs, and data contracts. After studying it, you can:

- Decide whether a PUT endpoint may create a new resource or only replace an existing resource.
- Distinguish missing fields, fields with `null` values, empty strings, and empty lists.
- Design DTOs and Java/Spring logic that do not accidentally turn PUT into a partial update.
- Choose status codes, apply overwrite-protection preconditions, and document behavior with OpenAPI.
- Identify scenarios to test when a request is resent or multiple clients update concurrently.

The running example is the product resource at `/products/{productId}`. The specific field policies in this lesson are **the example API's contract**, which must be implemented and published; they do not appear automatically just because a controller carries `@PutMapping`.

## 1. Understanding PUT's intent properly

PUT requests creating or replacing state at the target URI with the state described by the sent representation. Successful creation returns `201`; successful replacement returns `200` or `204`. These are the foundational semantics of the method. [RFC 9110, Section 9.3.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4).

~~~http
PUT /products/P100 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "name": "Mechanical Keyboard",
  "price": 1290000,
  "description": "USB-C connection",
  "tags": ["keyboard", "wired"],
  "active": true
}
~~~

The client is requesting: "Set the portion of product state I am permitted to write at `/products/P100` to this state."

That differs from requesting "increase price by 100000" or "only edit the name field." In this example, `price` is the final desired price, not an amount to add.

### 1.1. A resource is not identical to a database row

The product write representation consists of `name`, `price`, `description`, `tags`, and `active`. The read representation may additionally include:

~~~json
{
  "id": "P100",
  "name": "Mechanical Keyboard",
  "price": 1290000,
  "description": "USB-C connection",
  "tags": ["keyboard", "wired"],
  "active": true,
  "createdAt": "2026-11-01T08:00:00Z",
  "updatedAt": "2026-11-17T03:00:00Z"
}
~~~

Replacing the writable portion of state does not mean deleting the old row, inserting a new row, changing the primary key, or erasing `createdAt`. The server still manages metadata and storage constraints.

If pricing and inventory belong to separate business processes, resources can be split, such as `/products/P100/pricing`. Then PUT affects the entire published writable state of the pricing resource at that URI, without implicitly replacing every product attribute.

### 1.2. The URI identifies the target

In `PUT /products/P100`, the target identifier exists before the request is processed. Clients may use a business code or a chosen UUID, if the server permits it.

In the example API, the body has no `id`; the URI is the source identifying the product. If another API allows `id` in the body, it must verify that it matches the URI and publish how mismatches are reported.

When the server is responsible for issuing identifiers and choosing new URIs, `POST /products` is usually more suitable. A SQL operation named "upsert" is not enough to choose an HTTP method; start from client intent and the resource contract.

## 2. May PUT create new resources?

Creation capability must be explicitly defined per endpoint.

| Endpoint policy | URI has no resource yet | URI already has resource |
| --- | --- | --- |
| Allow create or replace | Create at target URI if valid and authorized; return `201 Created` | Replace writable state; return `200 OK` or `204 No Content` |
| Allow replace only | Do not create; example API chooses `404 Not Found` | Replace if valid and authorized |
| Create only if absent via HTTP precondition | Send `If-None-Match: *`; creation succeeds with `201` | Condition fails; return `412 Precondition Failed` |

`404` in the second row is a policy for a nonexistent resource, not proof that PUT cannot create. If the URI exists but does not support PUT, `405 Method Not Allowed` with an `Allow` header fits that distinct case.

### 2.1. Creation example

Suppose the endpoint allows create-or-replace and `P100` does not exist yet. After the full request above, the server may return:

~~~http
HTTP/1.1 201 Created
Location: /products/P100
Content-Type: application/json

{
  "id": "P100",
  "name": "Mechanical Keyboard",
  "price": 1290000,
  "description": "USB-C connection",
  "tags": ["keyboard", "wired"],
  "active": true,
  "createdAt": "2026-11-17T03:00:00Z",
  "updatedAt": "2026-11-17T03:00:00Z"
}
~~~

The `Location` header in the example explicitly points to the newly created product URI. The server does not switch to creating `P101` to avoid conflicting with `P100`.

### 2.2. Replacement example

When `P100` already exists, the same endpoint may return `200 OK` with the resulting representation. If the contract chooses not to return content, use:

~~~http
HTTP/1.1 204 No Content
~~~

A `204` response has no JSON body. The choice between `200` and `204` should be stable so clients know whether to read a body.

## 3. Missing fields: the part needing the most careful design

HTTP provides no universal rule that every absent JSON property must become `null`, nor does it define how JSON maps to a database. For a replacing PUT, the API must be able to derive the final state from the body and documented contract defaults.

In this lesson, the product write contract is chosen as follows:

| Field | Write access | When missing | When `null` | When present with value |
| --- | --- | --- | --- | --- |
| `name` | Client | Reject `400` | Reject `400` | Non-blank string, max 120 characters |
| `price` | Client | Reject `400` | Reject `400` | Decimal number greater than 0 |
| `active` | Client | Reject `400` | Reject `400` | Boolean; `false` is valid |
| `description` | Client | Set to `null` | Set to `null` | String up to 2000 characters; empty string accepted |
| `tags` | Client | Set to `[]` | Set to `[]` | Replaces entire list, max 20 non-blank items |
| `id`, `createdAt`, `updatedAt` | Server | Server-managed | Reject if present in body | Reject if present in body |

The API also rejects undeclared body properties. This choice catches field-name typos and prevents clients from thinking a field was saved when the server ignored it.

Key decision: **omitted optional fields must not silently retain old values in this contract**. Receiving a missing `description` and keeping the old description makes the result depend on prior data, contradicting the replacement rule the API promises.

### 3.1. Before and after state example

Before updating, the product has:

~~~json
{
  "name": "Old Keyboard",
  "price": 990000,
  "description": "12-month warranty",
  "tags": ["sale", "wired"],
  "active": true
}
~~~

The client sends:

~~~http
PUT /products/P100 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "name": "New Keyboard",
  "price": 1190000,
  "active": false
}
~~~

After replacement per contract:

~~~json
{
  "name": "New Keyboard",
  "price": 1190000,
  "description": null,
  "tags": [],
  "active": false
}
~~~

The client omitted the description and tag list. The server clears the description, empties the tag list, and sets `active` to `false`. Server-managed metadata is handled separately.

A UI displaying only name and price should not send just those two fields via PUT to this contract if the user still wants to preserve description and tags. The UI must fetch the full writable state, use a suitable partial-update mechanism, or operate on a narrower, clearly designed resource.

### 3.2. Missing, null, and empty are three distinct cases

~~~json
{}
~~~

No `description` property is present.

~~~json
{
  "description": null
}
~~~

The `description` property is present and its value is JSON null.

~~~json
{
  "description": ""
}
~~~

The `description` property is present and its value is an empty string.

The three bodies above illustrate only one field; they are not yet valid product requests because required fields are missing.

In the example contract, the first two cases are intentionally mapped to the same result `description = null`; the third stores an empty string. Another API may forbid empty strings or normalize them to `null`, but it must publish and test that choice.

For required fields, "present" and "nullable" are also two independent rules. A schema requiring a property to exist does not necessarily forbid it from carrying null.

### 3.3. When Java needs to distinguish missing from null

A plain DTO with `String description` typically receives `null` for both a missing property and an explicit null property. That suffices for the example contract because both behave identically.

If a contract requires `description` to be present while allowing null to clear it, a single nullable Java field is insufficient. You need a dedicated representation for "was present," a custom deserializer, or reading the JSON tree prior to mapping. With Jackson `JsonNode`, you can distinguish them:

~~~java
boolean present = body.has("description");
boolean explicitNull = present && body.get("description").isNull();
~~~

Using only `hasNonNull` cannot separate missing from null. Presence checking must accompany contract validation, not replace data-type validation.

## 4. Nested objects and collections also need rules

Suppose the contract is extended with a `shipping` object where `weightGrams` and `fragile` are required properties. If the client sends:

~~~json
{
  "shipping": {
    "weightGrams": 800
  }
}
~~~

A replacement contract requiring the full object must reject this because `fragile` is missing; do not pull `fragile` from the old object. If omitting `fragile` is allowed with a default of `false`, publish that default and apply it consistently.

This is a separate extension example; the base product schema in this lesson does not yet accept `shipping`.

For collections:

- `tags: ["new"]` replaces the old list with a list containing only `"new"`.
- `tags: []` empties the list.
- Both missing `tags` and `tags: null` yield an empty list per the contract table.
- Do not automatically append new items to the old list; if adding/removing a single item is needed, design another suitable request.

Replacing a collection in a resource does not automatically authorize deleting all related records in the database. Ownership relationships must be clarified: deleting product–tag links differs from deleting tags shared across all products.

## 5. Idempotency helps with resending requests, not everything

Given the same URI and the same desired state, resending PUT must not create extra products or keep adding to the price. For instance, sending `price: 1190000` twice sets the price to 1190000 both times. That is how idempotency applies to this contract.

~~~text
Send 1: /products/P100 does not exist yet -> create P100 -> 201
Send 2: /products/P100 already exists     -> replace P100 -> 200
Desired business state: still just one P100 with the sent data
~~~

Responses do not have to match byte-for-byte. Access logs, audit records, or processing metadata may differ; they do not turn PUT into a promise to execute only once. However, do not send an extra order confirmation email or charge money again each time setting the same state is repeated. Those business effects must be designed and deduplicated separately.

Faulty implementation example:

~~~java
product.setPrice(product.getPrice().add(request.price()));
~~~

This snippet treats `price` as an increment amount. Resending the same body raises the price again.

Assignment matching the contract:

~~~java
product.setPrice(request.price());
~~~

A client encountering a timeout does not know whether the prior request committed. It may resend PUT with the same URI and body when conditions and business rules allow, with backoff, retry limits, and error handling. Never infinitely retry a request that fails validation.

Idempotency also does not promise keeping the result intact if another client wrote in between. To prevent overwriting someone else's newer state, update preconditions are required.

## 6. Preventing lost updates with HTTP preconditions

### 6.1. Writing only if the read version is still current

Suppose GET returns a strong ETag:

~~~http
HTTP/1.1 200 OK
ETag: "product-P100-v7"
Content-Type: application/json

{
  "id": "P100",
  "name": "Mechanical Keyboard",
  "price": 1290000,
  "description": null,
  "tags": [],
  "active": true
}
~~~

The client sends the new state with a precondition:

~~~http
PUT /products/P100 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "product-P100-v7"

{
  "name": "Mechanical Keyboard",
  "price": 1190000,
  "description": null,
  "tags": [],
  "active": true
}
~~~

`If-Match` uses strong comparison. In the example policy, a version mismatch produces `412` without writing data. `If-Match: *` only checks that a representation currently exists and does not detect version changes. [RFC 9110, Section 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

Checking the ETag and writing must live inside an atomic mechanism: a transaction with appropriate locking or a version-conditioned update. Checking in the controller and writing separately still leaves a window for another request to interleave. Optimistic locking with `@Version` can help detect conflicts, though it does not automatically read HTTP headers or map every conflict to `412`.

After `412`, the client re-reads the resource, lets the user resolve differences, and sends a new update intent. Do not mechanically strip `If-Match` and resend.

### 6.2. Creating only when absent

~~~http
PUT /products/P100 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{
  "name": "Mechanical Keyboard",
  "price": 1290000,
  "active": true
}
~~~

`If-None-Match: *` prevents PUT from replacing an existing resource; a failed condition returns `412`. [RFC 9110, Section 13.1.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.2).

Two clients creating `P100` simultaneously must be arbitrated atomically in the storage layer. An unprotected "SELECT sees absent, then INSERT" sequence can race; a unique constraint on the identifier remains necessary.

If creation succeeded but the response was lost, resending this conditional request may receive `412`. The client must read and reconcile the resource; it must not conclude the first attempt definitely failed. A different status code on resend does not negate the idempotency of the creation intent.

### 6.3. Do not arbitrarily return ETag in PUT responses

If the server transforms the received representation, do not emit validators like `ETag` in a successful PUT response. The client can issue a GET to obtain the current representation and validator. [RFC 9110, Section 9.3.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4).

The product example adds metadata and normalizes missing fields, so the illustrated PUT responses omit ETag. The `If-Match` header for the next write can be retrieved from GET.

## 7. Java/Spring illustration: replacement DTO and explicit mapping

The snippets below illustrate the HTTP layer and replacement state construction using Java records, Spring MVC, and Jakarta Bean Validation. This is not a complete application; repositories, transactions, authorization, and HTTP preconditions still need to be implemented.

### 7.1. Input DTO separated from entity

~~~java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.util.List;

public record ReplaceProductRequest(
        @NotBlank
        @Size(max = 120)
        String name,

        @NotNull
        @DecimalMin(value = "0", inclusive = false)
        BigDecimal price,

        @Size(max = 2000)
        String description,

        @Size(max = 20)
        List<@NotBlank String> tags,

        @NotNull
        Boolean active
) {}
~~~

`Boolean` paired with `@NotNull` ensures missing or null is rejected while `false` remains valid. Using primitive `boolean` with a binding configuration that supplies defaults easily conflates an omitted property with requesting `false`.

`@Size` on optional fields does not forbid null. Null or blank elements inside `tags` are rejected by the `@NotBlank` constraint when validation runs.

For the "reject unknown properties" contract to take effect, enable checks at JSON binding. In a Spring Boot setup using Jackson, one configuration approach is:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

This setting has application-wide scope; check its impact on other endpoints. If you only want this policy for a subset of requests, configure the corresponding deserializer rather than implicitly altering the behavior of the entire API.

### 7.2. Building replacement state before touching the entity

~~~java
import java.math.BigDecimal;
import java.util.List;

public record ProductState(
        String name,
        BigDecimal price,
        String description,
        List<String> tags,
        boolean active
) {
    // Call only after ReplaceProductRequest has been validated.
    public static ProductState from(ReplaceProductRequest request) {
        List<String> replacementTags = request.tags() == null
                ? List.of()
                : List.copyOf(request.tags());

        return new ProductState(
                request.name(),
                request.price(),
                request.description(),
                replacementTags,
                request.active()
        );
    }
}
~~~

The mapper does not read old values to fill missing fields:

- Missing or null `description` becomes null.
- Missing or null `tags` becomes an empty list.
- `active` is unboxed only after validation guarantees it is non-null.

When applying `ProductState` to an existing entity, assign all five fields. Do not use a "copy non-null properties only" helper for the contract in this lesson: that helper would retain the old description when the client asks to clear it.

Do not bind the body directly onto an entity containing sensitive fields such as `ownerId`, `tenantId`, or `approvedBy`. The DTO defines the list of writable fields; metadata and ownership are determined on the server.

### 7.3. Controller distinguishing creation and replacement

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.util.UUID;

@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PutMapping(value = "/{productId}", consumes = "application/json")
    public ResponseEntity<ProductView> put(
            @PathVariable UUID productId,
            @Valid @RequestBody ReplaceProductRequest request
    ) {
        PutProductResult result = service.replaceOrCreate(
                productId,
                ProductState.from(request)
        );

        if (result.created()) {
            return ResponseEntity
                    .created(URI.create("/products/" + productId))
                    .body(result.product());
        }

        return ResponseEntity.ok(result.product());
    }
}
~~~

In this code the identifier is a UUID; when testing, use a URI such as `/products/81a124cf-dfe5-4f42-a8b3-4071b586359c` instead of the `P100` code used in the HTTP examples. An API using business codes can change the parameter type and validate format accordingly.

`ProductService`, `ProductView`, and `PutProductResult` are application types to supply; `PutProductResult` holds a `created` flag and product representation. The service must determine creation vs. replacement within the same atomic save workflow. Do not infer `created` from an existence check prior to the transaction.

The service flow must perform:

1. Identify user, tenant, and access permission for the target URI.
2. Check policy permitting creation if the resource does not exist.
3. When the resource exists, check replacement permission; do not assume creation permission equals overwrite permission.
4. Enforce business constraints and update preconditions if the endpoint supports them.
5. Create the resource or assign the full writable state; preserve server-owned metadata per its rules.
6. Commit and return the exact created/replaced outcome.

The minimal controller above **does not yet implement `If-Match` or `If-None-Match`**. To advertise support for these two headers, pass them down to a precondition handler and service with atomic verification; do not merely add parameters and ignore their values.

### 7.4. Choosing and returning errors consistently

The example API chooses `400` for malformed JSON, disallowed properties, or DTO validation violations. Another API might choose `422 Unprocessable Content` for syntactically valid content violating data rules; clearly document the classification.

| Scenario | Code in example design | Behavior to guarantee |
| --- | --- | --- |
| Body missing `price`, blank `name`, `active` null | `400 Bad Request` | No partial data written |
| Lacks valid authentication credentials | `401 Unauthorized` | Return challenge matching auth scheme |
| Authenticated but lacks create/replace permission | `403 Forbidden` | Do not write; resource-hiding policy may choose `404` |
| Product missing and endpoint is replace-only | `404 Not Found` | Do not auto-create product |
| Current state disallows replacement, e.g., locked product | `409 Conflict` | Describe actionable business conflict |
| Version precondition failed | `412 Precondition Failed` | Do not overwrite |
| Unsupported media type | `415 Unsupported Media Type` | Do not try treating every body as JSON |

A structured error body helps clients pinpoint the field to fix:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-product",
  "title": "Invalid product data",
  "status": 400,
  "detail": "Replacement request is missing a required field.",
  "errors": [
    {
      "field": "price",
      "code": "required",
      "message": "price must be provided and greater than 0."
    }
  ]
}
~~~

`errors` is an extension field of the example error contract. To return this exact structure in Spring, an exception handler is needed; `@Valid` does not generate all fields in the illustrated body on its own.

## 8. Documenting missing-field policy in OpenAPI

An OpenAPI 3.1 schema excerpt for the example request:

~~~yaml
components:
  schemas:
    ReplaceProductRequest:
      type: object
      additionalProperties: false
      required:
        - name
        - price
        - active
      properties:
        name:
          type: string
          minLength: 1
          maxLength: 120
          pattern: '\S'
          description: Name must not contain only whitespace characters.
        price:
          type: number
          exclusiveMinimum: 0
        active:
          type: boolean
        description:
          type: [string, "null"]
          maxLength: 2000
          description: Omitting or sending null clears the description; empty string is preserved.
        tags:
          type: [array, "null"]
          maxItems: 20
          items:
            type: string
            minLength: 1
            pattern: '\S'
          description: Replaces the entire list; omitting or null produces an empty list.
~~~

Keep the backslash in the YAML pattern `\S`. This checks that the string contains a non-whitespace character; for Unicode requirements or differing validation engines, align whitespace rules between schema and Java.

In this schema:

- `required` forces the three properties to appear.
- Types `string`, `number`, and `boolean` exclude null, so the three required fields do not accept null.
- `description` and `tags` explicitly permit null.
- `additionalProperties: false` matches the policy rejecting unknown properties.
- Descriptions state the consequence of omitting a field; inspecting the `required` list alone does not reveal whether omitted fields are cleared.

Adding `default: []` to a schema documents a default, without automatically making the controller or database populate it. The server still needs normalization logic like `ProductState.from`.

In the PUT operation section, document the create/replace policy, `201`/`200`/`204` responses, chosen errors, and actually supported precondition headers. Request and response schemas should be kept separate so clients do not have to resubmit read-only fields.

## 9. Caching and re-reading after replacement

PUT responses are not cacheable. HTTP caches traversing a successful PUT request must invalidate stored entries for the target URI. [RFC 9110, Section 9.3.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4).

In an application, there may also be list caches for `GET /products`, search caches, and internal caches that do not directly observe HTTP requests. The design must update or invalidate related caches after commit; changing the method to PUT does not automatically synchronize every cache layer.

When the client needs the final post-normalization representation, it can use the `200` response body or issue a GET. If `204` is chosen, the client must not try to parse a JSON body.

## 10. Scenarios to test

The scenarios below are practice exercises for this lesson, not assertions that an existing test suite is already running in a concrete application.

| Scenario | Outcome to observe |
| --- | --- |
| URI does not exist, endpoint permits creation | `201`, exact URI, only one product created |
| URI exists, valid full body | `200` or `204` per contract; writable state replaced |
| Missing `name`, `price`, or `active` | `400`; data prior to request remains unchanged |
| `active: false` provided | Accepted and stored as false |
| Missing `description` | Old description becomes null |
| `description: ""` provided | Empty string stored per contract |
| Missing `tags`, `tags: null`, or `tags: []` | All result in an empty list |
| `tags: ["new"]` provided | Only the new tag remains in the product's list |
| Sending `ownerId`, `id`, or misspelled field name | `400`; ownership and metadata remain unchanged |
| Sending same PUT twice with no intervening write | Does not duplicate product; business state is not accumulated |
| Two clients update the same version | With preconditions implemented, one request writes; stale request is rejected |
| Two clients create concurrently with `If-None-Match: *` | Only one creation succeeds; the other does not overwrite |
| Validation fails when prior data exists | Entire resource stays intact; no partial update |
| Client from another tenant calls same product code | Cannot read/write across tenant boundary |
| Replace-only endpoint when URI does not exist | No new row created in database |

In Java/Spring, test binding and status codes with MockMvc, replacement and rollback at the service/repository layer, and use integration tests for transaction concurrency. A mock always returning `created = true` does not prove upsert correctness under concurrency.

## 11. Common design mistakes

**Naming it PUT while keeping every null field from the old entity.** A mapper ignoring nulls prevents clients from clearing descriptions and obscures what missing fields actually mean. Choose a clear replacement contract or provide a partial update operation.

**Allowing empty bodies because Java fields have defaults.** An `{}` request can accidentally wipe product data. Required fields must be validated before modifying the entity.

**Returning `201` on every PUT.** Creation and replacement are two distinct outcomes; the result flag must reflect actual persistence.

**Reading GET and sending the read representation directly to PUT.** The response may contain read-only fields, links, or non-writable metadata. Clients must build requests from the published write schema.

**Treating idempotency as concurrency protection.** Two different replacement intents can still overwrite each other. Use version preconditions when business rules require detecting stale data.

**Adding optional fields without considering older clients.** Older clients do not know about the new field, so they may omit it in PUT and accidentally clear values written by newer clients. Before extending the schema, assess default policies, representation versioning, transition windows, and splitting resources.

A solid PUT contract lets clients know the complete state to send, which values vanish when omitted, when a request may create, and how conflicts are detected. These decisions must remain aligned across documentation, schemas, validation, mappers, and the storage layer.
