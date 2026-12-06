# Testing ETag, 304, If-Match, and Concurrent Conflicts

> **Module:** `INTEGRATION_API_REST` — **Testing** chapter. Hands-on lesson on testing HTTP conditional requests in REST APIs using Java 17, Spring Boot 3, Spring MVC, Spring Security, Spring Data JPA, and a real database. Focus: **ETag, `If-None-Match`/`304 Not Modified`, `If-Match`/`412 Precondition Failed`, and two clients updating the same resource concurrently**. These techniques protect resource/URI/status contracts, caching, and business consistency rather than checking HTTP 200 alone.

## 1. Why Are Successful CRUD Tests Not Enough?

An order-management API provides:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_42-v7"
Cache-Control: private, no-cache

{"id":"ord_42","status":"DRAFT","deliveryNote":"Evening delivery"}
~~~

The frontend stores the representation and ETag. On the next GET, it asks whether content has changed:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
If-None-Match: "order-ord_42-v7"
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-ord_42-v7"
Cache-Control: private, no-cache
~~~

When editing the delivery note, the frontend sends:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-ord_42-v7"
Content-Type: application/merge-patch+json
Authorization: Bearer <access-token>

{"deliveryNote":"Deliver after 7 PM"}
~~~

If client A already updated the order to v8, client B's request still using v7 must **fail without overwriting A's change**. A test that merely sends one valid PATCH and sees 200 cannot catch this lost-update bug.

**Lesson goal:** design tests proving (1) ETag reflects the representation; (2) conditional GET/HEAD returns 304 **with no body**; (3) writing with a wrong ETag returns 412 without modifying the DB; (4) real contention between two transactions never lets both win; and (5) read/write authorization runs before revealing resource state.

## 2. HTTP Model: One ETag Serves Multiple Roles

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as REST API
    participant DB as Database
    A->>API: GET /orders/42
    API->>DB: Read authorized order version=7
    API-->>A: 200 + ETag "order-ord_42-v7"
    B->>API: GET /orders/42
    API-->>B: 200 + same ETag v7
    A->>API: PATCH If-Match v7
    API->>DB: Update / commit v8
    API-->>A: 200 + ETag v8
    B->>API: PATCH If-Match v7
    API->>DB: Recheck current version=8
    API-->>B: 412 Precondition Failed
    B->>API: GET If-None-Match v7
    API-->>B: 200 + representation v8
~~~

### 2.1. Strong ETag vs Weak ETag

`ETag` is a **representation** validator per HTTP Semantics (RFC 9110)—not a login token, secret identifier, or hard copy of a DB primary key.

| Form | Example | GET `If-None-Match` | Write `If-Match` |
|---|---|---|---|
| Strong ETag | `"order-ord_42-v7"` | Matches | Matches |
| Weak ETag | `W/"order-ord_42-v7"` | **Weak comparison** matches strong tag with same opaque value | **Fails** strong comparison |
| Different ETag | `"order-ord_42-v8"` | Mismatches v7 → sends fresh 200 | Mismatches v7 → 412 |

**A strong ETag** must change whenever the representation content changes in a way significant to strong comparison; embedding `@Version` alone works only if every representation-affecting change updates it in lockstep. If responses vary by language, tenant, permissions, encoding, or projection, validators and caching must reflect those differences too.

The **surrounding double quotes** on ETag values are part of the syntax; never strip them arbitrarily before sending `If-Match`. `If-Match: *` asserts only the existence of a current representation, not a specific version; APIs may require versioned ETags instead of allowing `*` when business rules demand it.

### 2.2. `304` Applies Only When Appropriate

For GET/HEAD, when `If-None-Match` matches the current validator, the server may return `304 Not Modified`; **304 carries no message body**. If it does not match, the server returns `200 OK` with the fresh representation. `If-None-Match` takes precedence over `If-Modified-Since` if both are sent.

304 still carries required/appropriate metadata, notably `ETag` and active cache policies. Never return JSON like `{"notModified":true}` with 304; caching clients reuse their stored copy. To verify bandwidth savings, assert an **empty body** and accurate response `ETag` rather than status alone.

If `Cache-Control: no-store` is set for sensitive data, browsers should not store representations for 304 cache reuse. Even then, `If-Match` still works for concurrent write control. This lesson uses `private, no-cache`: private caches **may store but must revalidate**—an option suitable only when data/device policies permit.

### 2.3. `If-Match` and `If-None-Match` Have Opposite Semantics

| Header / Method | Outcome When Validator Matches | Outcome When Mismatched |
|---|---|---|
| GET `If-None-Match` | `304` no body | `200` and new body |
| HEAD `If-None-Match` | `304` no body | `200` no body, new metadata |
| PATCH/PUT `If-Match` | Proceed with mutation after auth and invariant checks | `412 Precondition Failed`, **no mutation** |
| PUT/POST `If-None-Match: *` to avoid overwriting existing resource | If resource exists: `412` | When absent: may create |
| Missing `If-Match` when required by contract | Not applicable | `428 Precondition Required` |

`409 Conflict` differs from `412`: 412 means the **HTTP precondition** no longer matches; 409 usually signals a **business state conflict**, such as modifying a shipped order even with a valid current ETag. A single request can violate multiple conditions; the server should enforce a consistent check order without leaking existence/version of unauthorized resources.

## 3. Test Contract Before Writing Code

Assume `/v1/orders/{id}` permits GET and PATCH of delivery notes while `status=DRAFT`. Every DB row carries `@Version`:

- Valid GET → `200`, matching body, **quoted strong ETag**, appropriate cache headers.
- GET with matching `If-None-Match` (including weak tag with same opaque value) → `304` **empty body**, unchanged ETag.
- GET with mismatched `If-None-Match` → `200` + new body and ETag.
- PATCH with matching strong ETag, valid body, allowed order state → `200`, updated body and new ETag.
- PATCH with stale ETag or weak tag → `412`, DB unchanged.
- PATCH missing `If-Match` → `428` when API mandates optimistic preconditions.
- PATCH with current ETag when `status=SHIPPED` → `409`, DB unchanged.
- Order outside tenant/owner → `404` (per non-disclosure policy), never returning 304 even if the client guesses the ETag.
- Two PATCHes starting from the same version → at most **one mutation wins**; the other fails/reconciles per contract.

**Note:** the API must explicitly decide whether to support `If-Match: *` and comma-separated tag lists; HTTP standards define both syntaxes. Tests should not artificially constrain servers to single-tag-only behavior unless documented, especially if full HTTP conditional semantics are claimed.

### 3.1. Error Matrix by Layer

| Operation | Status | Test Evidence |
|---|---|---|
| Malformed JSON | 400 | Mutation not called / DB unchanged |
| Missing/expired token | 401 | Order not revealed, challenge per auth scheme |
| Missing scope | 403 | No mutation |
| Object outside tenant | 404 or 403 per policy | Neither ETag nor body leaked |
| Stale `If-Match` | 412 | No overwrite |
| Missing required precondition | 428 | No overwrite |
| Business rule forbids update | 409 | No overwrite |
| Two concurrent write transactions | One succeeds; other conflicts/stale | DB holds one consistent version |
| DB/serialization error | 5xx or mapped domain status | No false 200; transaction rolled back |

Never write tests checking only JSON responses without reading the DB: an endpoint returning 412 **after mutating data** is still severely broken.

## 4. Choosing the Right Test Layer: Unit, HTTP, Database, and Concurrency

No single test proves everything. In particular, `MockMvc` tests the HTTP layer well, yet cannot create two real overlapping transactions to test races if services are mocked.

| Layer | Verifies | Cannot Prove |
|---|---|---|
| Unit tests on validator/parser | Strong/weak comparison, `*`, tag lists, malformed headers | HTTP responses/wiring |
| `@WebMvcTest` + `MockMvc` | Routes, statuses, ETag/headers, exception mapping, slice security filters | Real transactions/DB when services are mocked |
| `@SpringBootTest` + MockMvc + DB | HTTP → auth → service → DB, ETag after commit, 412 writes nothing | Races still need independent concurrent transactions |
| Testcontainers PostgreSQL + concurrent clients | `@Version`, locking/isolation, lost updates, rollbacks | Browser caching/CORS |
| Browser E2E / reverse proxy | Cache revalidation, `fetch()`, CORS Expose-Headers, reverse proxies | Does not replace DB invariant tests |

**Important test rule:** never put `@Transactional` on the test class if the goal is verifying responses succeed only after a **real transaction commit**. A test-wrapping transaction can mask flush/commit bugs or keep uncommitted fixtures invisible to concurrent threads.

Fixtures should use clear IDs—for example `ord_42` under `tenant_a/user_1` with `status=DRAFT` and version 7, plus `ord_99` in another tenant. If the DB initializes `@Version` from 0, avoid hardcoding v7 and read the `ETag` header from the initial GET instead so tests stay resilient to seed changes.

## 5. Java/Spring: Resources with ETag and JPA Versioning

The design below uses Spring Boot 3.x, Java 17, and Spring MVC/Spring Security 6. Classes are separated by responsibility for independent testing: **entity version**, **authorization/transaction service**, **conditional header parser**, and **HTTP response controller**. This is a slice requiring entity mappings, DB schema, and exception setup in a real project, not a full standalone Spring Boot app.

### 5.1. Entity and Public DTOs

~~~java
import jakarta.persistence.*;

enum OrderStatus { DRAFT, SHIPPED }

@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private String id;
    private String tenantId;
    private String ownerUserId;
    @Enumerated(EnumType.STRING)
    private OrderStatus status;
    private String deliveryNote;
    @Version
    private long version;

    protected OrderEntity() {} // JPA
    // Getters/setters and fixture/command constructors omitted.
}

record OrderView(String id, String status, String deliveryNote) {}
record OrderSnapshot(OrderView view, long version) {}
record ChangeNoteRequest(String deliveryNote) {}
~~~

Response DTOs never expose `tenantId`, `ownerUserId`, JPA entities, or internal fields. `@Version` enables JPA version checking on UPDATE; when two transactions update from the same version, one fails with an optimistic locking failure instead of “last writer silently wins”.

### 5.2. Generating Testable Strong ETags

~~~java
final class OrderTags {
    private OrderTags() {}

    static String current(String id, long version) {
        // ID is server-assigned using a controlled URI-safe alphabet.
        return "\"order-" + id + "-v" + version + "\"";
    }
}
~~~

This function is **illustrative** when every representation-changing mutation increments version. If JSON representations vary by role, language, or projection, emit validators per **distinct representation** (or weak ETags for semantic equivalence); never reuse identical tags across different representations if doing so breaks caching or strong comparison.

### 5.3. Parsing `If-None-Match` / `If-Match` Instead of Manual String Matching

HTTP allows entity-tag lists or `*`. Spring's `HttpHeaders` parses these headers:

~~~java
import java.util.List;
import org.springframework.http.HttpHeaders;

final class Conditions {
    private Conditions() {}

    static List<String> parse(String header, String raw) {
        if (raw == null || raw.isBlank()) {
            return List.of();
        }
        try {
            HttpHeaders headers = new HttpHeaders();
            headers.add(header, raw);
            return HttpHeaders.IF_MATCH.equals(header)
                ? headers.getIfMatch()
                : headers.getIfNoneMatch();
        } catch (IllegalArgumentException ex) {
            throw new BadConditionalHeaderException();
        }
    }

    static boolean matchesGet(String ifNoneMatch, String current) {
        return parse(HttpHeaders.IF_NONE_MATCH, ifNoneMatch)
            .stream().anyMatch(candidate ->
                "*".equals(candidate) ||
                stripWeak(candidate).equals(stripWeak(current)));
    }

    static boolean matchesWrite(String ifMatch, String current) {
        return parse(HttpHeaders.IF_MATCH, ifMatch)
            .stream().anyMatch(candidate ->
                "*".equals(candidate) ||
                (!candidate.startsWith("W/")
                    && candidate.equals(current)));
    }

    private static String stripWeak(String tag) {
        return tag.startsWith("W/") ? tag.substring(2) : tag;
    }
}

class BadConditionalHeaderException extends RuntimeException {}
~~~

`If-None-Match: W/"order-ord_42-v7"` matches a GET with strong ETag `"order-ord_42-v7"` because GET uses **weak comparison**. `If-Match: W/"order-ord_42-v7"` fails strong comparison on PATCH. `If-Match: *` only checks resource existence without guarding against concurrent edits by other clients, so if business rules demand a specific version tag, the contract may reject wildcards upfront with a documented error.

The helper above is **testable** and delegates parsing to the active Spring runtime rather than hand-rolling `split(",")` (which breaks on quoted strings and valid characters). Test malformed syntax and tag lists on your target runtime. An empty `If-Match` does not mean “allow”: the service returns 428.

## 6. Service: Authorize Before Validator, Transaction Before Commit

Example scoping the repository query by tenant first, then checking owner:

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, String> {
    Optional<OrderEntity> findByIdAndTenantId(
        String id, String tenantId);
}
~~~

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository repository;
    private final EntityManager entityManager;

    public OrderService(OrderRepository repository,
            EntityManager entityManager) {
        this.repository = repository;
        this.entityManager = entityManager;
    }

    @Transactional(readOnly = true)
    public OrderSnapshot visible(String tenant, String caller, String id) {
        OrderEntity order = authorized(tenant, caller, id);
        return snapshot(order);
    }

    @Transactional
    public OrderSnapshot changeNote(
            String tenant, String caller, String id,
            String ifMatch, ChangeNoteRequest input) {
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new MissingPreconditionException();
        }
        OrderEntity order = authorized(tenant, caller, id);
        String current = OrderTags.current(
            order.getId(), order.getVersion());
        if (!Conditions.matchesWrite(ifMatch, current)) {
            throw new StalePreconditionException();
        }
        if (order.getStatus() != OrderStatus.DRAFT) {
            throw new OrderStateConflictException();
        }
        if (input.deliveryNote() != null
                && input.deliveryNote().length() > 500) {
            throw new InvalidNoteException();
        }
        order.setDeliveryNote(input.deliveryNote());
        entityManager.flush();
        return snapshot(order);
    }

    private OrderEntity authorized(String tenant,
            String caller, String id) {
        if (tenant == null || tenant.isBlank()) {
            throw new OrderForbiddenException();
        }
        OrderEntity order = repository
            .findByIdAndTenantId(id, tenant)
            .orElseThrow(OrderNotFoundException::new);
        if (!order.getOwnerUserId().equals(caller)) {
            throw new OrderNotFoundException();
        }
        return order;
    }

    private static OrderSnapshot snapshot(OrderEntity entity) {
        return new OrderSnapshot(
            new OrderView(entity.getId(),
                entity.getStatus().name(),
                entity.getDeliveryNote()),
            entity.getVersion());
    }
}
~~~

`OrderEntity` requires getters/setters in real code. Domain exceptions are mapped to statuses in Section 7. `entityManager.flush()` catches many version/constraint errors before building the snapshot; **flush is not commit**. Through Spring proxies, the transaction commits when the service method exits. Optimistic locking failures must also be caught/handled when raised at flush/commit time, not solely during the initial `ifMatch` check.

Never accept ETags from unverified JWTs/headers and never return `304` before object-level authorization runs. A caller knowing an ID and guessing an ETag **must not** abuse `If-None-Match` as an oracle confirming another tenant's order exists.

## 7. Controller and HTTP Errors: Wiring ETags to Responses

### 7.1. Conditional GET and Strict PATCH Input

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    ResponseEntity<OrderView> get(@PathVariable String id,
            @AuthenticationPrincipal Jwt jwt,
            @RequestHeader(value = HttpHeaders.IF_NONE_MATCH,
                           required = false) String ifNoneMatch) {
        OrderSnapshot current = service.visible(
            tenant(jwt), jwt.getSubject(), id);
        String etag = OrderTags.current(id, current.version());
        if (Conditions.matchesGet(ifNoneMatch, etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .eTag(etag)
                .header(HttpHeaders.CACHE_CONTROL,
                    "private, no-cache")
                .build();
        }
        return ResponseEntity.ok()
            .eTag(etag)
            .header(HttpHeaders.CACHE_CONTROL, "private, no-cache")
            .body(current.view());
    }

    @PatchMapping(path = "/{id}",
                  consumes = "application/merge-patch+json",
                  produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    ResponseEntity<OrderView> patch(@PathVariable String id,
            @AuthenticationPrincipal Jwt jwt,
            @RequestHeader(value = HttpHeaders.IF_MATCH,
                           required = false) String ifMatch,
            @RequestBody JsonNode patch) {
        // Endpoint supports a Merge Patch subset: deliveryNote only.
        if (patch == null || !patch.isObject()
                || patch.size() != 1
                || !patch.has("deliveryNote")) {
            throw new InvalidNoteException();
        }
        JsonNode value = patch.get("deliveryNote");
        if (!value.isNull() && !value.isTextual()) {
            throw new InvalidNoteException();
        }
        ChangeNoteRequest input = new ChangeNoteRequest(
            value.isNull() ? null : value.textValue());
        try {
            OrderSnapshot changed = service.changeNote(
                tenant(jwt), jwt.getSubject(), id, ifMatch, input);
            String etag = OrderTags.current(id, changed.version());
            return ResponseEntity.ok()
                .eTag(etag)
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(changed.view());
        } catch (OptimisticLockingFailureException race) {
            // Service proxy has completed or rolled back the transaction.
            // On a conditional-write endpoint, a version conflict
            // means this request could not commit against the old version.
            throw new StalePreconditionException();
        }
    }

    private static String tenant(Jwt jwt) {
        String t = jwt.getClaimAsString("tenant_id");
        if (t == null || t.isBlank()) {
            throw new OrderForbiddenException();
        }
        return t;
    }
}
~~~

The endpoint intentionally accepts **only `deliveryNote`**: it uses `application/merge-patch+json` without supporting all of RFC 7396; other shapes are rejected and this restriction must be documented. JSON null clears the note; JSON omitting the property returns 400 rather than silently clearing the field. `GET` enforces permissions via the service **before** checking `If-None-Match`, then returns 304 without an entity.

Here the controller catches `OptimisticLockingFailureException` specifically on a endpoint **that uses `If-Match`**, mapping races to 412. On write endpoints without HTTP preconditions or with other business conflicts, do not blindly convert all optimistic-lock errors application-wide to 412; you may need 409 or a state reload to classify properly. If an implementation throws a different exception at commit time, verify and map it for your exact runtime/JPA vendor—never swallow errors into 200.

### 7.2. `ProblemDetail` and Status Mapping

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

class OrderNotFoundException extends RuntimeException {}
class OrderForbiddenException extends RuntimeException {}
class MissingPreconditionException extends RuntimeException {}
class StalePreconditionException extends RuntimeException {}
class OrderStateConflictException extends RuntimeException {}
class InvalidNoteException extends RuntimeException {}

@RestControllerAdvice
class OrderProblemAdvice {
    @ExceptionHandler(MissingPreconditionException.class)
    ResponseEntity<ProblemDetail> missingPrecondition() {
        return error(428, "PRECONDITION_REQUIRED");
    }
    @ExceptionHandler(StalePreconditionException.class)
    ResponseEntity<ProblemDetail> stale() {
        return error(412, "STALE_VERSION");
    }
    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> stateConflict() {
        return error(409, "ORDER_STATE_CONFLICT");
    }
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound() {
        return error(404, "ORDER_NOT_FOUND");
    }
    @ExceptionHandler(OrderForbiddenException.class)
    ResponseEntity<ProblemDetail> forbidden() {
        return error(403, "FORBIDDEN");
    }
    @ExceptionHandler({
        InvalidNoteException.class,
        BadConditionalHeaderException.class
    })
    ResponseEntity<ProblemDetail> badRequest() {
        return error(400, "INVALID_REQUEST");
    }

    private static ResponseEntity<ProblemDetail> error(
            int status, String code) {
        ProblemDetail p = ProblemDetail.forStatus(status);
        p.setType(URI.create(
            "https://api.example.test/problems/"
                + code.toLowerCase().replace('_', '-')));
        p.setTitle("Request cannot be completed");
        p.setProperty("code", code);
        return ResponseEntity.status(status)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .body(p);
    }
}
~~~

Spring Security filters can emit **401/403 before the controller**; configure `AuthenticationEntryPoint`/`AccessDeniedHandler` separately for uniform Problem Details. The advice above does not handle every gateway, cache, or container error by itself. Never include raw JPA exceptions, SQL, or other tenants' IDs inside `detail`.

### 7.3. Validator and Cache Security

A valid token without permission to view an order must receive 403/404 per policy **even if it guesses the exact ETag**. ETags never replace `Authorization`, tenant filtering, or owner checks. Specifically:

- Never read tenant from unverified query/body fields; verify JWT claims for issuer, audience, signature, expiration, and membership per policy.
- Never use shared caches to serve private representations to other callers; for sensitive data, use `no-store` and skip revalidation caching, keeping `If-Match` purely for safe updates.
- When using CORS, cross-origin frontends can read `ETag` via `fetch().headers.get("ETag")` only if actual responses include `Access-Control-Expose-Headers: ETag`. Preflights for PATCH must permit the **request header `If-Match`**; these are two separate settings.
- Never embed tokens, emails, or secrets inside ETags; correlation IDs and logs must exclude raw bearer tokens and sensitive bodies.

## 8. MockMvc Tests: `200` → `304` → Fresh `200`

Seed fixtures in the DB and enable real security filters (`@SpringBootTest` + `@AutoConfigureMockMvc`, `spring-security-test`). Assume `MockMvc mockMvc` is injected and the order belongs to `user_1`/`tenant_a`. This helper keeps tests concise:

~~~java
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

private RequestPostProcessor customer(String scope) {
    return jwt().jwt(token -> token
        .subject("user_1")
        .claim("tenant_id", "tenant_a"))
        .authorities(new SimpleGrantedAuthority(scope));
}
~~~

The snippet above is a helper method inside the test class; configuring a test JWT principal substitutes identity only within the test environment.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Test
void unchangedOrderReturns304WithoutBody() throws Exception {
    var first = mockMvc.perform(get("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.read")))
        .andExpect(status().isOk())
        .andExpect(header().exists("ETag"))
        .andReturn();

    String etag = first.getResponse().getHeader("ETag");
    assertNotNull(etag);
    assertTrue(etag.startsWith("\""));

    mockMvc.perform(get("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.read"))
            .header("If-None-Match", etag))
        .andExpect(status().isNotModified())
        .andExpect(header().string("ETag", etag))
        .andExpect(content().string(""));

    // Weak comparison on GET: W/ with same opaque tag still yields 304.
    mockMvc.perform(get("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.read"))
            .header("If-None-Match", "W/" + etag))
        .andExpect(status().isNotModified())
        .andExpect(content().string(""));

    mockMvc.perform(get("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.read"))
            .header("If-None-Match", "\"old-version\""))
        .andExpect(status().isOk())
        .andExpect(header().string("ETag", etag))
        .andExpect(jsonPath("$.id").value("ord_42"));
}
~~~

This test catches three common mistakes: forgetting ETag on 200, sending a body on 304, or applying strong comparison to weak `If-None-Match`. Follow up with an equivalent `HEAD` test; assert `Content-Length`/body per HTTP contract and runtime rather than status alone. Also test `If-None-Match: *` when the resource exists.

## 9. PATCH Tests: Strong If-Match, 412, and Unchanged DB Check

Using the same fixture, GET fetches the initial validator, PATCH succeeds, and then the **stale ETag** attempts an overwrite:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Test
void staleIfMatchMustNotOverwriteCommittedChange() throws Exception {
    String oldTag = mockMvc.perform(get("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.read")))
        .andExpect(status().isOk())
        .andReturn().getResponse().getHeader("ETag");

    String newTag = mockMvc.perform(patch("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.write"))
            .header("If-Match", oldTag)
            .contentType("application/merge-patch+json")
            .content("{\"deliveryNote\":\"Deliver after 7 PM\"}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.deliveryNote").value("Deliver after 7 PM"))
        .andReturn().getResponse().getHeader("ETag");

    assertNotNull(newTag);
    assertNotEquals(oldTag, newTag);

    mockMvc.perform(patch("/v1/orders/ord_42")
            .with(customer("SCOPE_orders.write"))
            .header("If-Match", oldTag)
            .contentType("application/merge-patch+json")
            .content("{\"deliveryNote\":\"Unauthorized overwrite\"}"))
        .andExpect(status().isPreconditionFailed())
        .andExpect(jsonPath("$.code").value("STALE_VERSION"));

    // Helper opens an independent transaction/connection to read committed data.
    assertEquals("Deliver after 7 PM", readCommittedNote("ord_42"));
}
~~~

`readCommittedNote(...)` is a test helper using a separate JDBC/transaction, not a built-in Spring method. Some DB transactions running under other isolation levels may hide new commits if the test itself is wrapped in `@Transactional`; keep setup, execution, and assertions separated.

### 9.1. Boundary Cases Not to Overlook

~~~java
// Missing required precondition → 428.
mockMvc.perform(patch("/v1/orders/ord_42")
        .with(customer("SCOPE_orders.write"))
        .contentType("application/merge-patch+json")
        .content("{\"deliveryNote\":\"Other\"}"))
    .andExpect(status().isEqualTo(428));

// Weak tag must not be accepted as strong If-Match.
mockMvc.perform(patch("/v1/orders/ord_42")
        .with(customer("SCOPE_orders.write"))
        .header("If-Match", "W/" + newTag)
        .contentType("application/merge-patch+json")
        .content("{\"deliveryNote\":\"Other\"}"))
    .andExpect(status().isPreconditionFailed());
~~~

Add tests for `If-Match` with a list of two strong tags, `If-Match: *` per contract, malformed headers, unquoted tags, valid headers with invalid JSON bodies, and orders already in `SHIPPED` state. On every error, verify **version did not increment**, delivery note stayed unchanged, and no spurious events/outbox rows were emitted.

### 9.2. Distinguishing 409 from 412 in Tests

Two requests can both be rejected for distinct reasons:

- `If-Match` does not match the **current representation** → **412**.
- `If-Match` matches, yet `status=SHIPPED` or a “no edits after payment” rule triggers → **409**.

Seed a `SHIPPED` state and fetch its **current ETag**, then send PATCH to confirm `409` stems from the business rule rather than a stale tag. Always using a stale ETag means `409` tests might never reach the business validator.

### 9.3. Ensuring HTTP Errors Leak No Information

With missing/expired bearer tokens, wrong scopes, or cross-tenant IDs, verify 401/403/404 per policy; responses must omit ETags, owners, unauthorized row IDs, SQL, or stack traces. Repeat with a guessed matching `If-None-Match` and guessed matching `If-Match`: preconditions **must never** unlock data. If access was revoked since the first GET, conditional GETs must deny access rather than returning 304 just because the tag did not change.

## 10. Testing Concurrent Conflicts: Two Transactions Must Actually Overlap

Sequential tests (“PATCH v7, then PATCH v7 again”) verify **post-commit stale reads**. They **do not** prove the code is free from *time-of-check/time-of-use* (TOCTOU) races where **both** transactions read v7 and pass preconditions before either commits.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant DB as DB row version=7
    T1->>DB: Read version 7
    T2->>DB: Read version 7
    T1->>T1: If-Match v7 passes
    T2->>T2: If-Match v7 passes
    T1->>DB: UPDATE ... WHERE version=7
    DB-->>T1: Commit version 8
    T2->>DB: UPDATE ... WHERE version=7
    DB-->>T2: Optimistic lock failure
    Note over T1,T2: Only one write succeeds
~~~

If code checks tags by reading and then calling `save` without `@Version`, row locks, or conditional SQL updates, both requests can return 200 and one update is silently lost. `@Version` ensures one writer loses on databases properly supporting optimistic locking.

### 10.1. Creating a Controlled Race Instead of `Thread.sleep`

Use two threads, **two independent transactions**, and a barrier placed **after reading the same version and before mutating/flushing**. Illustrative integration test (assuming `TransactionTemplate`, repository, `EntityManager`, fixtures, and PostgreSQL Testcontainers are configured):

~~~java
import java.util.concurrent.*;
import org.springframework.dao.OptimisticLockingFailureException;

@Test
void concurrentWritesFromSameVersionCannotBothCommit()
        throws Exception {
    CountDownLatch bothRead = new CountDownLatch(2);
    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Callable<Boolean> writer = () -> {
            try {
                transactionTemplate.execute(tx -> {
                    OrderEntity order = repository
                        .findByIdAndTenantId("ord_42", "tenant_a")
                        .orElseThrow();
                    // Both transactions have read the same version.
                    bothRead.countDown();
                    try {
                        if (!bothRead.await(10, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "Test barrier timed out");
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(interrupted);
                    }
                    order.setDeliveryNote(
                        Thread.currentThread().getName());
                    entityManager.flush();
                    return null;
                });
                return true;
            } catch (OptimisticLockingFailureException conflict) {
                return false;
            }
        };

        Future<Boolean> a = pool.submit(writer);
        Future<Boolean> b = pool.submit(writer);
        int committed = (a.get(15, TimeUnit.SECONDS) ? 1 : 0)
            + (b.get(15, TimeUnit.SECONDS) ? 1 : 0);
        assertEquals(1, committed);
        assertEquals(initialVersion + 1,
            readCommittedVersion("ord_42"));
    } finally {
        pool.shutdownNow();
    }
}
~~~

`transactionTemplate`, `repository`, `entityManager`, `initialVersion`, and query helpers are integration test fixtures, not framework magic. **Never place `@Transactional` on the test method.** This is a DB-level test for `@Version`; it intentionally bypasses HTTP/security to force the race at the exact spot. Separate HTTP tests in Section 9 prove conditional-request status mapping. To test *two concurrent HTTP requests*, insert a **test-only gate** after the service checks version and before flush, send two MockMvc/HTTP calls on two threads, and assert one 200 and one 412 per contract.

With real JPA/DB providers, the exception may be translated to `ObjectOptimisticLockingFailureException`, `OptimisticLockException`, or an equivalent commit error; tests must match the **exact exception types** for the stack in use rather than `catch (Exception) { return false; }`, which would mistake DB misconfigurations for “locked properly”.

### 10.2. Testing Three Additional Race Scenarios

1. **Delete vs update:** client B sends PATCH with an old ETag while client A deletes the order. Outcomes may be 404/412 depending on auth/existence order and contract, yet it **must never resurrect** a deleted resource.
2. **Business state transition vs note update:** one transaction moves `DRAFT→SHIPPED` while another updates the note; verify `@Version` or locks/invariants allow only valid outcomes to commit.
3. **Two clients in different tenants:** guessing the same ID must never leak cross-tenant outcomes; queries always scope by tenant/owner even when sending someone else's ETag.

Avoid flaky tests caused by random delays and `Thread.sleep(100)`. Use deadline-bounded latches/barriers, isolated fixtures per test, two real DB connections, and final assertions against **committed** data.

## 11. Headers, Caches, Proxies, and Browsers: What to Test Beyond Controllers

Clients can store ETags in browsers, CDNs, API gateways, or local caches. Most bugs here do not live inside `get()`:

- **Bodyless 304:** verify on the wire via an HTTP client/gateway, not just a DTO. Never send `Content-Type: application/problem+json` on 304.
- **`Cache-Control`:** `private, no-cache` lets private caches store and revalidate; `no-store` forbids storing. Choose based on sensitivity; never use `public` for orders containing personal info.
- **`Vary` and content negotiation:** if responses vary by `Accept-Language`/`Accept-Encoding`/permissions, cache keys and ETags must reflect variants. Gateways compressing/transforming bodies while keeping stale strong ETags break validators.
- **ETag on 412:** do not assume 412 responses always carry the new ETag. Clients should issue an authorized GET to fetch the new validator; 412 is never a reason to drop `If-Match` automatically.
- **CORS:** cross-origin frontends can read ETag via `fetch().headers.get("ETag")` only when actual responses include `Access-Control-Expose-Headers: ETag`. Sending `If-Match` on PATCH requires `Access-Control-Allow-Headers: If-Match` on preflight.
- **Auth and private data:** conditional GETs must never “optimize away” auth or tenant ACLs. Shared caches must never leak representations or ETags across customers.

Browser example:

~~~javascript
const uri = "https://api.example.test/v1/orders/ord_42";
const first = await fetch(uri, {
  headers: {"Authorization": "Bearer " + accessToken},
  cache: "no-cache"
});
if (!first.ok) throw new Error("Read failed");
const etag = first.headers.get("ETag");
if (!etag) throw new Error("ETag missing or not exposed");

const update = await fetch(uri, {
  method: "PATCH",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Content-Type": "application/merge-patch+json",
    "If-Match": etag
  },
  body: JSON.stringify({deliveryNote: "Deliver after 7 PM"})
});
if (update.status === 412) {
  // Refetch and surface conflict for the user to decide.
}
~~~

`cache:"no-cache"` in Fetch does not by itself prove the server returned 304; browsers manage underlying cache revalidation and expose synthesized statuses. Use proper E2E tests and inspect network/proxy logs rather than relying solely on JavaScript `Response.status`.

### 11.1. Wire-Level HTTP Checks with curl

~~~bash
# Use test tokens only; never store real tokens in shell history or logs.
curl -i -H 'Authorization: Bearer TEST_TOKEN' \
  https://api.example.test/v1/orders/ord_42

curl -i -H 'Authorization: Bearer TEST_TOKEN' \
  -H 'If-None-Match: "order-ord_42-v7"' \
  https://api.example.test/v1/orders/ord_42

curl -i -X PATCH \
  -H 'Authorization: Bearer TEST_TOKEN' \
  -H 'If-Match: "order-ord_42-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"deliveryNote":"Deliver after 7 PM"}' \
  https://api.example.test/v1/orders/ord_42
~~~

ETag values in these commands are **illustrative**: in real tests, copy the exact tag returned by the first GET. Curl inspects raw HTTP headers unfiltered by Fetch/CORS; proving JavaScript can read ETag requires a browser test. Against secured endpoints, test bearer tokens must hold proper scopes—never use production tokens.

## 12. OpenAPI 3.1: Documenting Preconditions as Part of the Contract

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema: {type: string}
    get:
      security: [{bearerAuth: []}]
      parameters:
        - name: If-None-Match
          in: header
          required: false
          schema: {type: string}
          description: Enables conditional GET via weak comparison.
      responses:
        '200':
          description: Current representation
          headers:
            ETag: {schema: {type: string}}
            Cache-Control: {schema: {type: string}}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '304':
          description: Not Modified, no response body
          headers:
            ETag: {schema: {type: string}}
            Cache-Control: {schema: {type: string}}
        '401': {description: Unauthenticated}
        '403': {description: Insufficient permission}
        '404': {description: Not found or hidden}
    patch:
      summary: Update note only if strong ETag matches
      security: [{bearerAuth: []}]
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: {type: string}
          description: Strong entity tag of the representation being modified.
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              required: [deliveryNote]
              additionalProperties: false
              properties:
                deliveryNote:
                  type: [string, 'null']
                  maxLength: 500
      responses:
        '200':
          description: Updated successfully; returns new ETag
          headers:
            ETag: {schema: {type: string}}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '400': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '412': {$ref: '#/components/responses/Problem'}
        '428': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    Order:
      type: object
      properties:
        id: {type: string}
        status: {type: string}
        deliveryNote: {type: [string, 'null']}
  responses:
    Problem:
      description: RFC 9457 error
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type: {type: string, format: uri-reference}
              title: {type: string}
              status: {type: integer}
              code: {type: string}
~~~

OpenAPI does not automatically enforce validation or atomic preconditions. If the implementation supports `If-Match: *` or ETag lists, document them; if it requires a single strong tag, publish that constraint and test consistently. `304` omits a content schema because it carries no body. CI can include contract tests verifying 200/304/412/428 against declared schemas and headers.

## 13. Lab Exercise: Preventing Lost Updates in an Inventory API

**Context:** `GET /v1/inventories/{sku}` returns stock levels and an `ETag`, and `PATCH /v1/inventories/{sku}` adjusts `reorderThreshold`. The system is multi-tenant; warehouse managers may only edit SKUs in warehouses they manage. Two browser UIs and a batch worker can update thresholds concurrently.

**Tasks:**

1. Design the representation/ETag and GET cache policy; decide between `private, no-cache` and `no-store`.
2. Define GET `If-None-Match` with strong/weak tags, empty-body `304`, and GET with a mismatched validator.
3. Design PATCH requiring `If-Match`, `412`/`428` statuses, `reorderThreshold >= 0` rule, and `409` for locked warehouses.
4. Implement the `@Version` entity, tenant/warehouse-scoped repository, transactional service, controller, and Problem Details.
5. Write MockMvc tests for 200→304, HEAD, weak `If-None-Match`, rejected weak `If-Match`, successful PATCH, and stale PATCH leaving the DB unchanged.
6. Write an integration test with two transactions reading the same version using a latch/barrier, proving both cannot commit. Do the same with two HTTP requests to verify status mapping.
7. Test BOLA: grab an ETag from tenant A, try GET/PATCH on tenant B's SKU; leak neither existence, quantity, ETag, nor status.
8. Add OpenAPI specs and browser CORS Expose-Headers/Allow-Headers; verify `fetch` reads ETag and sends If-Match safely.

**Passing criteria:** at most one mutation wins per version under concurrency tests, failed requests leave state untouched, ETags never bypass access control, and 304 responses have no message body.

## 14. Review Checklist Before Completing STEP 4

| Risk | Required Evidence |
|---|---|
| ETag present yet fails to reflect representation | Test changing fields → validator updates when needed |
| Conditional GET always returns 200 | Test matching `If-None-Match` → 304 |
| 304 includes a body | Assert empty body across raw HTTP/proxies |
| Weak tag mistakenly accepted on writes | Test `If-Match: W/"..."` → 412 |
| Missing precondition still mutates | Test 428 and verify DB unchanged |
| 412 returned after DB already mutated | Read DB after request |
| Race where two transactions both pass pre-write check | DB test with barrier + `@Version` |
| 409 and 412 conflated | Test current ETag with conflicting business state |
| Tenant/owner bypassed by guessing tags | HTTP/security tests on unauthorized IDs |
| Cache/CORS blocks frontend from reading ETag | Browser E2E, response headers, origin checks |
| Commit-time exception reported as false success | Test flush/commit errors + rollback |
| Outbox/events emitted even when write rejected | Assert zero success events after failed transaction |

## 15. Takeaways

**ETag validates representations; `304` saves transfer bandwidth; `If-Match` provides preconditions against overwriting stale versions.** Proper tests inspect response status, headers, body, caller permissions, **and post-commit/rollback database state**.

Sequential `200 → 304 → PATCH → 412` checks are necessary yet **insufficient**: two transactions can both pass `If-Match` and race to write. Only combining `@Version`/locking or conditional SQL updates with controlled concurrency integration tests proves lost updates cannot occur. Conditional request behavior in REST APIs is trustworthy only after verifying **HTTP contracts, security, DB, and browser caching** together.
