# Field-Level Authorization and Preventing Mass Assignment

> **Module:** `INTEGRATION_API_REST` — **Authorization and Security** chapter. A practical lesson on designing REST APIs based on clear resources/URIs and data contracts, focusing on **per-property read/write permissions** and **mass assignment** prevention in Java/Spring. Running examples use an orders API with authorization by user, tenant, and business state, including HTTP, OpenAPI, tests, and exercises.

## 1. Scenario: Editing a Note Allowed Changing the Price

A legitimate user is only allowed to edit `deliveryNote` on their own order:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
Accept: application/json

{"deliveryNote":"Deliver after 6 PM"}
~~~

If the controller accepts JSON and assigns every property directly onto the entity, an attacker can try:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Deliver after 6 PM",
  "tenantId": "tenant_vip",
  "status": "PAID",
  "totalAmount": "1",
  "internalApproved": true
}
~~~

Even when the caller has the `orders.write` scope and owns the order, binding `tenantId`, `status`, `totalAmount`, or `internalApproved` onto the entity is still **mass assignment/over-posting** and leads to property-level privilege escalation.

On the read path, serializing the entity directly can expose `fraudScore`, `internalComment`, or `supplierCost`. Permission to read an **order** does not automatically grant permission to read **every field**.

### Learning Objectives

After this lesson, you will be able to enforce **object/field**-level authorization, design **DTO allowlists/projections**, validate PATCH and nested objects, implement them in Java/Spring Security, describe them in OpenAPI, and test safe behavior at HTTP/database boundaries.

## 2. Threat Model: What Does the Caller Control?

The caller controls the **JSON body**, query parameters, path, `fields`, and JSON Pointers; hiding input fields in the frontend does not stop sending modified requests via curl/scripts.

~~~mermaid
flowchart TD
    A["Client: URI, body, fields, headers"] --> B["Authentication: who is calling?"]
    B --> C["Object authorization: allowed to access this order?"]
    C --> D["Field authorization: which fields may be read/written?"]
    D --> E["Domain rules: state, tenant, relationships?"]
    E --> F["DTO projection / explicit update"]
    F --> G["Persistence + audit + HTTP response"]
    B -. "Invalid" .-> X["401"]
    C -. "Invalid" .-> Y["403 or 404 per policy"]
    D -. "Invalid" .-> Z["400/403 per contract"]
~~~

| Boundary | Question | Common pitfall |
|---|---|---|
| Authentication | Is the token valid, with verified issuer/audience/scope? | Reading `tenantId` from the body instead of verified identity |
| Object-level authorization | Is the caller allowed to view/edit `ord_42`? | BOLA/IDOR: calling only `findById(id)` |
| Property-level read | Is the caller allowed to see `fraudScore`? | Returning the raw JPA entity |
| Property-level write | Is the caller allowed to write `status`? | `BeanUtils.copyProperties` or `ObjectMapper.updateValue` on the entity |
| Domain invariant | Is editing the address valid once the order is shipped? | Checking only roles, ignoring state |
| Nested reference | Does `shippingAddressId` belong to the same tenant/owner? | Setting a foreign key to someone else's object |

The OWASP API Security Top 10 (2023) classifies property flaws as **API3: BOPLA** and improper object access as **API1: BOLA**. The two control layers **complement each other**.

### 2.1. Three Attack Forms

**Mass assignment** writes unauthorized input (`"isAdmin":true`); **property exposure** leaks output (`passwordHash`); **nested bypass** assigns relationships such as `roleIds:["admin"]`. `@PreAuthorize` on an endpoint does not stop them automatically: **scopes authorize actions, while field policies restrict data**.

## 3. Designing a Permission Matrix Before Writing Controllers

Suppose a system has **customers**, **support staff**, and a **payment service**. Roles are only one factor; tenant, owner, order status, and purpose also matter.

| Property | Customer (owner) read | Customer (owner) write | Support read | Payment service write |
|---|---|---|---|---|
| `id`, `status` | Yes | No | Yes within support scope | Not arbitrarily |
| `deliveryNote` | Yes | Only before shipment | Yes if assigned | No |
| `shippingAddressId` | Yes if allowed to view | Only while order editable, address owned by owner | Per assignment | No |
| `totalAmount` | Yes | **No** | Yes per scope | No (determined by pricing service) |
| `paymentStatus` | Public view | **No** | Per permission | Only via verified workflow |
| `internalRiskScore` | **No** | **No** | Only users with risk permission | No |
| `tenantId`, `createdBy` | No need to return to customer | **No** | Per policy | **No** |

**Deny by default:** fields without granted permission do not appear in output and are not written from input; policies evaluate action, object, property, state, principal, and tenant.

`deliveryNote` can be edited in `DRAFT` but not `SHIPPED`; support only views assigned orders and cannot alter amounts. Check state **at write time**, combined with transactions/optimistic locking.

### 3.1. Who Is the Trusted Source of Tenant?

`?tenantId=tenant_other` in a query/body **does not prove permission**. Use identity/JWT with verified signature, issuer, audience, and lifetime; cross-check DB membership if access can be revoked.

Queries should filter by tenant (`findByIdAndTenantId`) and **still** verify owner/ACL/fields. A shared 404 can be used for non-existent and undisclosed objects.

## 4. Resource Contract: Do Not Equate Entities with JSON

The internal entity might contain:

~~~text
OrderEntity
  id, tenantId, ownerUserId, status, totalAmount, paymentStatus
  deliveryNote, shippingAddressId, internalRiskScore
  createdAt, updatedAt, version
~~~

But the **public response** for a customer should only contain:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "order-42-v7"

{
  "id": "ord_42",
  "status": "DRAFT",
  "totalAmount": "250000",
  "deliveryNote": "Deliver after 6 PM",
  "shippingAddressId": "addr_7"
}
~~~

The response DTO omits `internalRiskScore`/`ownerUserId`; `?fields=internalRiskScore` must not escalate read privileges either.

### 4.1. Separate Request DTOs per Command

Do not reuse `OrderResponse` as an update request. Instead:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
    @NotBlank String productId,
    @Size(max = 500) String deliveryNote,
    @NotBlank String shippingAddressId
) {}
~~~

The create DTO has its **own allowlist**; the service computes prices server-side. Update DTOs must be tailored to each command, rather than using one large DTO containing internal fields.

### 4.2. Strict Jackson Input and Tolerant Output Configuration

Spring Boot uses Jackson for JSON in many projects. Unknown input checks can be configured:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Unknown inputs like `"internalRiskScore":0` may be rejected by Jackson, but **a setting is not authorization**. `@JsonIgnore`/`READ_ONLY` can silently ignore fields; use DTO allowlists, validation, and explicit updates.

Clients reading responses may need a tolerant reader; servers receiving write requests should usually reject unknown inputs. Test the **runtime mapper**, not just configuration files.

## 5. Spring Security: Enforcing Permissions on Actions and Objects

With Spring Boot 3/Spring Security 6, configure the Resource Server to verify JWTs before controllers use `@AuthenticationPrincipal Jwt`. Method security can enable `@EnableMethodSecurity`, though checking scope on the handler alone **is not enough**:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
~~~

This is a configuration slice; a real application still needs a `SecurityFilterChain`, `oauth2ResourceServer(...jwt...)`, issuer/audience verification, permissions, and a CSRF policy matching the authentication mechanism. Never blindly trust JWTs pulled from headers without validation.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.*;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    ResponseEntity<CustomerOrderView> get(@PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(service.getVisible(
                tenant(jwt), jwt.getSubject(), id));
    }

    @PatchMapping(path = "/{id}",
        consumes = "application/merge-patch+json",
        produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    ResponseEntity<CustomerOrderView> patch(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody JsonNode patch) {
        CustomerOrderView updated = service.patchCustomerEditable(
            tenant(jwt), jwt.getSubject(), id, patch);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(updated);
    }

    private static String tenant(Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing tenant context");
        }
        return tenantId;
    }
}
~~~

`@PreAuthorize` checks only **scope**; the service also enforces tenant, owner, and field policies. 401/403 at security filters require `AuthenticationEntryPoint`/`AccessDeniedHandler`, not only MVC advice.

### 5.1. Repositories Always Read by Tenant

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, String> {
    Optional<OrderEntity> findByIdAndTenantId(
        String id, String tenantId);
}

interface ShippingAddressRepository
        extends JpaRepository<ShippingAddress, String> {
    Optional<ShippingAddress> findByIdAndTenantId(
        String id, String tenantId);
}
~~~

`OrderEntity` and `ShippingAddress` require real JPA mappings. Filtering by tenant is not enough: the service verifies owner/assignment; lists/pagination must also filter **directly in the query**.

### 5.2. DTO Projections: Output Contains Only Allowed Data

~~~java
public record CustomerOrderView(
    String id,
    String status,
    String totalAmount,
    String deliveryNote,
    String shippingAddressId
) {
    static CustomerOrderView from(OrderEntity order) {
        return new CustomerOrderView(
            order.getId(),
            order.getStatus().name(),
            order.getTotalAmount().toPlainString(),
            order.getDeliveryNote(),
            order.getShippingAddressId());
    }
}
~~~

`CustomerOrderView` includes only approved properties. Avoid `BeanUtils.copyProperties(entity, response)` or serializers scanning the entire entity with a `@JsonIgnore` blacklist: newly added entity fields can accidentally appear on the wire.

Support and customers should have permission-specific DTOs/projections. `?fields=fraudScore` may only select **already-authorized** fields and cannot escalate permissions.

## 6. Reading Data: Do Not Leak Fields Through Side Paths

Do not check only GET detail:

- **Pagination and search:** filters, sorts, or error messages must not expose private values (e.g., `sort=internalRiskScore`). Expose only authorized filter/sort fields.
- **Export/CSV/NDJSON:** apply the same read policy as JSON detail; exports are often missed because they run through separate code paths.
- **Cache and ETag:** key caches by principal/tenant when data varies by permission; use `Cache-Control: private` or `no-store` per sensitivity. `Vary: Authorization` **does not** replace a safe per-user caching policy.
- **Logs, audits, traces:** do not record raw requests/responses containing PII, tokens, or risk scores; log authorized events with field/decision codes without necessarily logging values.
- **Errors/validation:** do not reflect internal entities, sensitive rejected values, or SQL/ORM messages.
- **OpenAPI and SDKs:** public schemas must omit server-only fields; test that generated clients do not serialize whole entities automatically.

`200 OK` that leaks `internalRiskScore` is still a security vulnerability.

## 7. PATCH and Nested Objects: Validate Every Field Before Mutating

JSON Merge Patch (RFC 7396) uses **absence** to preserve, **new value** to replace, `null` to delete a property, and recursive merging for nested objects.

This endpoint restricts Merge Patch to **two top-level fields** (`deliveryNote`/`shippingAddressId`), forbidding nested objects/arrays and all server-owned fields. This is an intentional subset, not a general-purpose RFC 7396 engine.

### 7.1. Validate All Input Before Touching the Entity

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Set;

record AllowedPatch(
    boolean hasDeliveryNote,
    String deliveryNote,
    boolean hasAddress,
    String addressId
) {}

final class CustomerPatchParser {
    private static final Set<String> ALLOWED =
        Set.of("deliveryNote", "shippingAddressId");

    static AllowedPatch parse(JsonNode body) {
        if (body == null || !body.isObject()
                || body.size() == 0) {
            throw new InvalidPatchException(
                "Expected nonempty JSON object");
        }
        var fields = body.fieldNames();
        while (fields.hasNext()) {
            String field = fields.next();
            if (!ALLOWED.contains(field)) {
                // Both unknown and forbidden fields are rejected,
                // without disclosing internal permission details.
                throw new InvalidPatchException(
                    "Unsupported patch property");
            }
        }
        boolean hasNote = body.has("deliveryNote");
        JsonNode note = body.get("deliveryNote");
        if (hasNote && !note.isNull() && !note.isTextual()) {
            throw new InvalidPatchException(
                "deliveryNote must be string or null");
        }
        String value = hasNote && !note.isNull()
            ? note.textValue() : null;
        if (value != null && value.length() > 500) {
            throw new InvalidPatchException("Note too long");
        }

        boolean hasAddress = body.has("shippingAddressId");
        JsonNode address = body.get("shippingAddressId");
        if (hasAddress && (!address.isTextual()
                || address.textValue().isBlank())) {
            throw new InvalidPatchException(
                "shippingAddressId must be nonblank string");
        }
        return new AllowedPatch(hasNote, value,
            hasAddress, hasAddress ? address.textValue() : null);
    }
}

class InvalidPatchException extends RuntimeException {
    InvalidPatchException(String message) { super(message); }
}
~~~

The parser **validates all fields before mutating**; enable duplicate-key detection if needed so layers do not interpret the same property differently.

`@JsonIgnoreProperties(ignoreUnknown=true)` can silently swallow forbidden fields. Use **400** for unsupported properties or **403** for lacking permission on known properties if the contract chooses, without leaking secret fields.

### 7.2. Service Checks Object, Field, State, and Relationships

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.fasterxml.jackson.databind.JsonNode;

@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final ShippingAddressRepository addresses;

    public OrderApplicationService(
            OrderRepository orders,
            ShippingAddressRepository addresses) {
        this.orders = orders;
        this.addresses = addresses;
    }

    @Transactional(readOnly = true)
    public CustomerOrderView getVisible(
            String tenant, String user, String id) {
        return CustomerOrderView.from(
            authorizedCustomerOrder(tenant, user, id));
    }

    @Transactional
    public CustomerOrderView patchCustomerEditable(
            String tenant, String user, String id, JsonNode body) {
        // Validate full shape and fields before mutating.
        AllowedPatch p = CustomerPatchParser.parse(body);
        OrderEntity order = authorizedCustomerOrder(
            tenant, user, id);

        if (order.getStatus() != OrderStatus.DRAFT) {
            throw new OrderStateConflictException();
        }
        if (p.hasAddress()) {
            ShippingAddress address = addresses
                .findByIdAndTenantId(p.addressId(), tenant)
                .orElseThrow(OrderNotFoundException::new);
            if (!address.getOwnerUserId().equals(user)) {
                throw new OrderNotFoundException();
            }
        }

        if (p.hasDeliveryNote()) {
            // null per contract means clearing the note.
            order.setDeliveryNote(p.deliveryNote());
        }
        if (p.hasAddress()) {
            order.setShippingAddressId(p.addressId());
        }
        // JPA dirty checking persists changes on transaction commit.
        return CustomerOrderView.from(order);
    }

    private OrderEntity authorizedCustomerOrder(
            String tenant, String user, String id) {
        OrderEntity order = orders.findByIdAndTenantId(id, tenant)
            .orElseThrow(OrderNotFoundException::new);
        if (!order.getOwnerUserId().equals(user)) {
            throw new OrderNotFoundException();
        }
        return order;
    }
}

class OrderNotFoundException extends RuntimeException {}
class OrderStateConflictException extends RuntimeException {}
~~~

The entities/repositories are skeletons. The service assigns only two explicit fields rather than calling `entityManager.merge(requestBody)`; the address must belong to the same tenant and owner.

`@Transactional` rolls back when validation/auth throws a runtime exception, **it does not check permissions or prevent lost updates on its own**. Use JPA `@Version`; if `If-Match` is present, verify the validator inside the transaction and handle conflicts at flush/commit as well.

### 7.3. PUT, JSON Patch, and Nested Fields

Choose an update mechanism and validate with accurate semantics:

| Format or write method | Risk | Safe design |
|---|---|---|
| Full-resource JSON `PUT` | Client sends server-owned fields as well | Provide a dedicated update representation; reject forbidden fields, define full replacement clearly |
| JSON Merge Patch | `null` deletes fields; nested objects merge | Allowlist editable **paths**, per-field schemas, permissions at commit time |
| JSON Patch `application/json-patch+json` | `op=move/copy`, `path`, `from`, or array index traverses sensitive fields | Validate every operation plus both source/destination; canonicalize JSON Pointers before authorization |
| Form/query binding | Binder automatically binds nested properties or collections | Bind only to specific DTOs and restrict field names |
| DTO → entity mapping | Mapper automatically picks up new fields after refactoring | Map only approved fields, add regression tests |

For JSON Patch, never use `path.startsWith("/deliveryNote")` because it accidentally matches `/deliveryNoteInternal`. Parse JSON Pointers (`~0`/`~1`), compare segments, and check both `path/from`, including `move/copy` and array paths like `/roles/0`.

Validate **whole-document invariants** after patching, not just individual fields.

## 8. Field Permissions Are More Than Roles: ABAC, State, and Purpose

RBAC for `orders.read/write` is only the first requirement; sensitive properties often require **ABAC** based on object and context:

~~~text
allow(customer, UPDATE, order.deliveryNote)
  iff customer.id == order.ownerUserId
  and customer.tenantId == order.tenantId
  and order.status == DRAFT

allow(support, READ, order.internalComment)
  iff support.tenantId == order.tenantId
  and support.assignedOrderIds contains order.id
  and support.hasPrivilege("orders.internal.read")
~~~

`ADMIN` does not automatically have permission for every purpose. Place policies in reusable services/components shared across REST, batch, message consumers, and exports.

Relying solely on `@JsonView` to hide properties still allows unauthorized data to be fetched/logged in other layers. For sensitive data, choose minimal DB projections; new fields default to **unreadable/unwritable**.

### 8.1. TOCTOU Flaws and Resource Versions

If state changes from `DRAFT` to `SHIPPED` between check and write, optimistic locking is required:

~~~java
@jakarta.persistence.Version
private Long version;
~~~

Clients can also send HTTP preconditions:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Deliver at East Gate"}
~~~

Mismatched ETag → **412**; missing required precondition → **428**. `@Version`/ETag must stay consistent; commit failures must roll back and never retry by bypassing permission/state checks.

## 9. HTTP Responses When Fields or Permissions Are Invalid

| Scenario | Typical status | Notes |
|---|---|---|
| Unauthenticated / invalid token | `401 Unauthorized` | Via security entry point, appropriate challenge |
| Missing scope / action privilege | `403 Forbidden` | Do not retry automatically with another token |
| Object does not exist or is undisclosed | `404 Not Found` | Same message for cross-tenant if policy chooses |
| Malformed JSON / unsupported field / wrong type | `400 Bad Request` | Never silently ignore |
| Known property but caller cannot write it | `403` or `400` per policy | Do not leak sensitive metadata |
| Object is in a state that disallows editing | `409 Conflict` | GET latest state, do not force update |
| Valid field type but violates domain invariant | `422 Unprocessable Content` if API chooses | Contract must be consistent |
| Stale / missing `If-Match` | `412` / `428` | Do not overwrite newer version |
| DB, mapper, or unexpected bug | `500` or `503` | Never expose SQL/stack traces |

Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order-patch",
  "title": "Invalid patch document",
  "status": 400,
  "code": "INVALID_PATCH",
  "detail": "Request contains an unsupported property."
}
~~~

Applications can use `@RestControllerAdvice`/`@ExceptionHandler` to map `InvalidPatchException` → 400, `OrderNotFoundException` → 404, and `OrderStateConflictException` → 409. Problem Details (RFC 9457) helps clients handle `type/status/code`; never echo raw bodies, private fields, sensitive rejected values, or exception stacks. For 401/403 in Spring Security filters, configure appropriate error handlers—MVC advice is not guaranteed to catch errors raised before `DispatcherServlet`.

## 10. OpenAPI 3.1: Documenting Allowed Inputs and Public Outputs

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /v1/orders/{id}:
    parameters:
      - in: path
        name: id
        required: true
        schema: {type: string}
    get:
      security: [{bearerAuth: []}]
      responses:
        '200':
          description: Order information visible to customer
          content:
            application/json:
              schema: {$ref: '#/components/schemas/CustomerOrder'}
        '404': {description: Not found or not disclosed}
    patch:
      security: [{bearerAuth: []}]
      summary: Edit only deliveryNote and shippingAddressId while order is DRAFT
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema: {$ref: '#/components/schemas/CustomerPatch'}
      responses:
        '200':
          description: Update succeeded
          content:
            application/json:
              schema: {$ref: '#/components/schemas/CustomerOrder'}
        '400': {description: Invalid JSON, type, or property}
        '403': {description: Missing operation permission}
        '404': {description: Order or address not accessible}
        '409': {description: Order state does not allow editing}
        '412': {description: Precondition no longer matches, if applicable}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    CustomerPatch:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        deliveryNote:
          type: [string, 'null']
          maxLength: 500
          description: Null to clear delivery note
        shippingAddressId:
          type: string
          minLength: 1
          description: Must belong to same tenant and owner
    CustomerOrder:
      type: object
      required: [id, status, totalAmount]
      properties:
        id: {type: string, readOnly: true}
        status: {type: string, readOnly: true}
        totalAmount: {type: string, readOnly: true}
        deliveryNote: {type: [string, 'null']}
        shippingAddressId: {type: string}
~~~

`additionalProperties: false`/`minProperties: 1` match the allowlist parser. OpenAPI `readOnly` is only an annotation and **does not enforce permissions**.

## 11. Testing Field-Level Permissions at HTTP and Database Layers

Tests must prove **the DB does not change when rejected**, output does not leak, and no bypass exists via nested/alternate endpoints.

| Input / behavior | Expected |
|---|---|
| Customer edits `deliveryNote` on own DRAFT order | 200; only note changes |
| Body contains `deliveryNote` and `totalAmount=1` | 400; **not even** the note is updated |
| Sends `status=PAID`, `tenantId=tenant_other`, or `internalRiskScore` | 400; database unchanged |
| Sends `shippingAddressId` of another owner | 404/403 per policy; FK unchanged |
| Edits order of another tenant or owner | 404/403 per policy; order not disclosed |
| Order already SHIPPED with valid note patch | 409; no write |
| `deliveryNote:null` | Clears note; other fields unchanged |
| `shippingAddressId:null` or nested object | 400, no edit |
| JSON object with duplicate keys having different values | Rejected or consistent parser policy, independent of parser ordering |
| GET order containing `internalRiskScore` in entity | JSON **does not contain** that property |
| `?fields=internalRiskScore` or export/CSV | Cannot escalate read permissions |
| Missing token, missing scope, other-tenant token | Appropriate 401/403/404, no mutation invoked |
| Two competing PATCH requests, stale ETag | No lost update; 412 when contract uses `If-Match` |

### 11.1. MockMvc with a JWT Test Principal

The following assertions assume `@SpringBootTest`/`@AutoConfigureMockMvc` boots the app, test security uses `spring-security-test`, and a fixture order `ord_42` belongs to `user_1`/`tenant_a`. This is a test snippet and does not create fixtures or `@Version` by itself:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
mockMvc.perform(patch("/v1/orders/ord_42")
        .with(jwt().jwt(token -> token
            .subject("user_1")
            .claim("tenant_id", "tenant_a"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.write")))
        .contentType("application/merge-patch+json")
        .accept("application/json")
        .content("""
            {"deliveryNote":"Valid","totalAmount":"1"}
            """))
    .andExpect(status().isBadRequest());

// Re-read DB via repository in integration test:
// assertEquals("250000", order.getTotalAmount().toPlainString());
// assertEquals("Old note", order.getDeliveryNote());
~~~

Mocking services **does not prove** authorization/rollback. Use real service and DB integration tests for tenant/FK checks and optimistic locking; `@WebMvcTest` only verifies the HTTP/security slice.

### 11.2. Fuzzing Structured Input

Also test attack patterns such as: differently cased field names, nested fields like `{"payment":{"status":"PAID"}}`, arrays containing unauthorized link IDs, overly long strings, unknown properties, JSON Pointers with `~0`/`~1` escapes, nulls, and duplicate keys. Do not write only a single `"isAdmin": true` test; a refactor that automatically adds a field to a DTO can open a new vulnerability missed by old tests.

## 12. Practice Lab: Locking Down Permissions at API Properties

**Context:** API `/v1/accounts/{id}` allows customers to change `displayName` and `phone`. The entity also has `role`, `tenantId`, `creditLimit`, `isVerified`, and `passwordHash`. Support staff may only view the phone number of assigned accounts; only internal business workflows may change `creditLimit`.

**Requirements:**

1. Build a **read/write** permission matrix across customer, support, internal service, and account state.
2. Design separate create/update request DTOs and response DTOs; never return `passwordHash` and never bind `role/creditLimit`.
3. Write `PATCH` allowing only `displayName`/`phone`, define null/absent semantics, and check nested fields.
4. Enforce tenant/owner/assignment checks in the service, never taking tenant from JSON.
5. Choose HTTP status codes for forbidden field inputs, cross-tenant callers, insufficient permissions, and state conflicts; use safe Problem Details.
6. Document in OpenAPI 3.1 (`additionalProperties: false`, request vs. response) without treating schemas as authorization.
7. Write at least ten HTTP/database tests, including valid+forbidden over-posting in one body, cross-tenant references, serialization leaks, and concurrent updates.

**Acceptance criteria:** valid fields are editable, sensitive properties cannot be read/written, failing requests do not partially update; adding an entity field does not open permissions.

## 13. Key Takeaways

**Permission on a resource does not imply permission on every field.** Prevent mass assignment and property leaks using **DTO allowlists/projections and service/transaction checks for tenant, owner, field, and state**.

Frontends, `@JsonIgnore`, OpenAPI `readOnly`, or broad scopes do not replace server-side authorization. Prove safety with **HTTP/database tests** covering nested payloads, new fields, concurrency, and exports.
