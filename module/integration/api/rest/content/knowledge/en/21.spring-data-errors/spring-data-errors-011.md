# Mapping Data Contention Errors to 409 or 412 by Context

## 1. Both Are “Conflicts,” So Why Return 409 Sometimes and 412 Other Times?

A product-management REST API allows creating products with **POST /products** and renaming them with **PATCH /products/{id}**. Two common situations arise:

**Scenario A — duplicate SKU:** A user creates a product with code **SKU-100**, yet a product with that SKU already exists in the same tenant. The database rejects it due to a unique constraint. This is a **conflict with the current state of the resource collection**, appropriately expressed as **409 Conflict**.

**Scenario B — version changed:** A client reads product P-100 and receives **ETag: "product-P-100-v7"**. Another actor then updates the product to v8. The client sends a PATCH with **If-Match: "product-P-100-v7"**. The HTTP condition requested by the client no longer holds; the right response is **412 Precondition Failed**.

In both scenarios, Spring Data JPA may throw an exception tied to the database or transaction. However, **exception type alone is not enough to pick the HTTP status**. You must examine the **HTTP method, conditional headers, target resource, business invariants, and transaction context**.

Within **INTEGRATION_API_REST**, this lesson focuses on designing REST contracts with accurate resources/URIs, HTTP codes, and error payloads, mapping Spring/JPA exceptions safely, enforcing tenant authorization, and testing contention. No need to re-learn all HTTP methods or every Spring error; the focus is **choosing 409 vs 412 with sound justification**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **409, 412, 428, 400, 404, and 422** in contention scenarios.
2. Design **If-Match + strong ETag** and protect atomicity at the database.
3. Classify **optimistic locking, unique/FK constraints, deadlocks, and infrastructure errors** before mapping.
4. Structure Spring MVC controllers, transactional services, and **`@RestControllerAdvice` + `ProblemDetail`**.
5. Avoid leaking cross-tenant resources or SQL internals through error messages.
6. Test both **HTTP statuses** and **post-concurrency data invariants across two simultaneous requests**.

## 2. Rules for Choosing 409, 412, and Related Codes

**409 Conflict** (RFC 9110) indicates the request cannot complete because of a **conflict with the current state of the target resource**: SKU already taken, seat already reserved, or an ARCHIVED product forbidding edits.

**412 Precondition Failed** indicates that a **client-supplied HTTP precondition** evaluated to false. For instance, the client read ETag v7 while the resource moved to v8:

~~~http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "product-P-100-v7"

{"name":"Blue Gel Pen"}

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/stale-product",
 "title":"Precondition Failed","status":412,
 "code":"STALE_PRODUCT",
 "detail":"Product has changed. Reload before updating."}
~~~

| Context | Appropriate Status | Meaning |
|---|---|---|
| POST duplicate SKU within tenant | **409** | Unique invariant conflicts with state |
| PATCH with stale ETag in If-Match | **412** | Precondition failed |
| PATCH missing required If-Match | **428 Precondition Required** | Required condition not supplied |
| PATCH valid ETag, product ARCHIVED | **409** | Business state forbids updating |
| Malformed If-Match syntax | **400** | Invalid request/header |
| Product missing or hidden by permissions | **404** | Do not leak out-of-scope resources |
| Syntactically valid body violating content rule | **422** or published code | Not necessarily contention |
| Unauthenticated/unauthorized | **401/403**, optionally hiding 404 | Enforce permissions before exposing version |
| DB timeout/down | **5xx/503** | Do not default to caller error |

**Do not conflate 409 with 422**: 409 ties to current resource state; 422 ties to semantically unprocessable content. **428 differs from 412**: missing precondition vs unsatisfied precondition. Spring exceptions are technical signals; the HTTP status must be based on the **specific use case and request**.

## 3. If-Match, ETag, and the Atomic Update Point

GET returns a **strong ETag** for the selected representation:

~~~http
GET /products/P-100 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
ETag: "product-P-100-v7"
Cache-Control: private, no-cache
Content-Type: application/json

{"id":"P-100","sku":"SKU-100","name":"Blue Pen","version":7}
~~~

Clients preserve the opaque ETag and send **If-Match** on writes. **If-Match uses strong comparison**: weak ETag **`W/"product-P-100-v7"`** does not strong-match validator v7; the header may hold a list of entity-tags. **`If-Match: *`** only requires a current representation to exist and **does not replace version control**. Production parsers must handle RFC syntax rather than naive raw string equality. The ETag must actually change whenever the protected representation changes; a single `@Version` column does not always cover aggregated or user-specific responses.

**Read-then-compare-version followed by unconditional UPDATE** has a race: two transactions both see v7 and overwrite each other. With conditional SQL, comparison and write are **one atomic operation**:

~~~sql
UPDATE products
SET name = :name, version = version + 1
WHERE id = :id AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

One updated row means the operation won; **0 rows** must be classified further (missing, permission changed, or stale). JPA **`@Version`** provides equivalent optimistic locking for managed entities. Never rely solely on an If-Match check in the controller.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant DB as Database
    Note over A,B: Both PATCH with ETag v7
    par Transaction A
      A->>DB: UPDATE WHERE version=7
    and Transaction B
      B->>DB: UPDATE WHERE version=7
    end
    DB-->>A: Win or conflict
    DB-->>B: Conflict or win
    Note over A,B: One commits, version becomes v8
~~~

Given **two PATCH requests with different names, both carrying ETag v7, both authorized, and no infrastructure failures**, the sample contract expects **one 200 and one 412**, with final state matching the winning request; do not assume Client A always wins. After 412, the client **re-GETs, compares changes, and chooses to merge/retry with the new condition**. If the previous response was lost, getting 412 on retry does not prove the earlier operation succeeded: someone else may have modified it.

## 4. Classifying Spring/JPA Exceptions by Context

| Exception or Error | What Might It Signal? | How to Handle |
|---|---|---|
| **ObjectOptimisticLockingFailureException / OptimisticLockingFailureException**, JPA **OptimisticLockException** | Entity version changed during write | Check the precondition being evaluated: **412** when If-Match is genuinely stale; never default across all endpoints |
| **DataIntegrityViolationException** | Unique/FK/NOT NULL/check constraint | **409** only when confirmed to be a specific business conflict, e.g., unique SKU |
| **PessimisticLockingFailureException / CannotAcquireLockException** | Lock contention | Does not prove the client sent a stale ETag |
| **QueryTimeoutException / transaction timeout** | DB exceeded deadline | Investigate/safe retry or infrastructure error |
| **DataAccessResourceFailureException** | Database unavailable | **5xx/503**, not a user-caused 409 |

**Never write a global handler** turning *every* `DataIntegrityViolationException` into 409 or *every* `OptimisticLockingFailureException` into 412. A NOT NULL failure from a mapping bug is not “SKU already exists,” and an optimistic lock in an internal job without If-Match is not automatically 412.

**Flush/commit boundary:** `repository.save()` does not necessarily emit SQL or commit immediately. `@Version` and unique constraints can fail at **flush or commit**. Spring proxies typically commit transactions **after the `@Transactional` method finishes but before the controller receives the result**. To catch commit-time errors for mapping, use a **non-transactional façade calling a separate transactional bean through the Spring proxy**; avoid self-invocation, which bypasses `@Transactional`. Never swallow an exception in a rollback-only transaction and return success.

When classifying constraint errors, use reliable driver metadata/constraint names or inspect **after rollback in a new transaction**. Do not string-match SQL exception messages across locales/versions, and never expose SQLState or table names to the API. **SELECT before INSERT does not prevent races**: a DB unique index enforces the invariant.

## 5. Sample Contract: POST Creating SKU and PATCH Renaming by ETag

Assume an API for a multi-tenant catalog:

~~~text
POST  /products
GET   /products/{productId}
PATCH /products/{productId}
~~~

**Product rules:**

- Each tenant has **unique SKUs**; different tenants may reuse the same SKU.
- On successful POST, create the product and return **201 Created** with **Location**.
- GET returns the representation and strong ETag; never disclose another tenant's products.
- PATCH only permits renaming **name** via **application/merge-patch+json**, requiring **If-Match** with a specific validator per contract.
- Successful PATCH returns **200** with body and new ETag.
- Products in state **ARCHIVED** cannot be renamed; even if If-Match still matches, return **409 PRODUCT_ARCHIVED**.

| Use Case | Status | Application Error Code |
|---|---|---|
| POST SKU already exists in tenant | **409 Conflict** | SKU_ALREADY_EXISTS |
| PATCH stale If-Match | **412 Precondition Failed** | STALE_PRODUCT |
| PATCH missing If-Match | **428 Precondition Required** | IF_MATCH_REQUIRED |
| PATCH unparseable header | **400 Bad Request** | INVALID_IF_MATCH |
| PATCH matching ETag on ARCHIVED product | **409 Conflict** | PRODUCT_ARCHIVED |
| GET/PATCH product outside permission scope | **403/404** per policy | FORBIDDEN/PRODUCT_NOT_FOUND |

All example IDs/tenants are fictional. The contract must clarify which status applies based on **which failure actually occurred**; when multiple error conditions coexist, status selection also depends on the order of **authentication, resource lookup, precondition evaluation, validation, and domain rules** per HTTP semantics. Never return 412 with version details for a resource the caller is not allowed to see.

## 6. Java/Spring: Entity, Repository, and Transactional Layer

Minimal model for **Spring Boot 3 + Spring Data JPA**:

~~~java
import jakarta.persistence.*;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_products_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
class ProductEntity {
    @Id
    private String id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private ProductState state;

    protected ProductEntity() {}

    void ensureRenamable() {
        if (state == ProductState.ARCHIVED) {
            throw new ProductArchivedException();
        }
    }

    void rename(String next) {
        ensureRenamable();
        name = next;
    }

    // Business constructor, getters/snapshot omitted.
}

enum ProductState { ACTIVE, ARCHIVED }

interface ProductRepository
        extends JpaRepository<ProductEntity, String> {
    Optional<ProductEntity> findByIdAndTenantId(
        String id, String tenantId);
}
~~~

**@Version** lets the ORM check the version when writing the entity. **@UniqueConstraint** documents the per-tenant SKU invariant; in production, verify that migrations/actual schema created the corresponding unique index (do not assume annotations always alter the database). The service must never trust a `tenantId` from JSON or client headers; obtain the **authenticated tenant**.

### 6.1. Transactional Service: Keep Statuses Out of Repositories

This is a **use-case skeleton** highlighting boundaries; types like **ProductEtag, IfMatchCondition, AuthorizedTenant, ProductSnapshot** are application components to implement.

~~~java
@Service
class ProductWriteTx {
    private final ProductRepository products;
    private final ProductAccessPolicy access;

    ProductWriteTx(ProductRepository products,
                   ProductAccessPolicy access) {
        this.products = products;
        this.access = access;
    }

    @Transactional
    ProductSnapshot rename(
            String id, String requestedName,
            IfMatchCondition condition, AuthorizedTenant caller) {

        access.requireCanEdit(caller);
        ProductEntity product = products
            .findByIdAndTenantId(id, caller.tenantId())
            .orElseThrow(ProductNotFoundException::new);

        // Business 409 conflict exists independently of If-Match:
        // do not turn it into 412 just because the client sent a stale ETag.
        product.ensureRenamable();

        String etag = ProductEtag.from(product);
        if (!condition.matchesStrong(etag)) {
            throw new StaleProductException();
        }

        product.rename(requestedName);
        products.flush(); // Force ORM to emit UPDATE before returning.
        return ProductSnapshot.from(product);
    }
}
~~~

**Ordering note:** in real apps, check **permission on the target product**, not just `requireCanEdit` on the tenant. Scope the lookup by tenant; if permissions depend on workspace, owner, or product role, the policy must check that resource. **`matchesStrong`** must parse If-Match per RFC rather than using ad-hoc string comparison.

This code has no catch-all for optimistic exceptions. If a competing request slips past the initial ETag check and is blocked by **@Version** at flush/commit, the exception escapes the transactional proxy. An **outer façade outside the transaction** decides whether sufficient evidence confirms the precondition went stale and translates it to the proper domain error.

### 6.2. Façade Handling Errors After the Transaction Ends

~~~java
@Service
class ProductCommandFacade {
    private final ProductWriteTx tx;
    private final ProductConflictClassifier classifier;

    ProductCommandFacade(ProductWriteTx tx,
                         ProductConflictClassifier classifier) {
        this.tx = tx;
        this.classifier = classifier;
    }

    ProductSnapshot rename(
            String id, String name,
            IfMatchCondition condition, AuthorizedTenant caller) {
        try {
            // @Transactional sits on another bean: proxy commits
            // before the tx.rename call returns to the façade.
            return tx.rename(id, name, condition, caller);
        } catch (OptimisticLockingFailureException e) {
            // Map to 412 only if the optimistic conflict is verified
            // to belong to the target product/precondition.
            throw classifier.classifyConditionalWrite(
                id, condition, caller, e);
        }
    }
}
~~~

**ProductConflictClassifier** is an abstraction you implement. It can inspect the **resource/version in a new read transaction after rollback**, distinguishing a deleted resource or changed permission from a stale precondition. Never query inside the failed transaction and keep using faulty entities. If a stale precondition cannot be confirmed, **do not blindly assign 412 to every locking failure**.

The façade is also the right place to classify the **known unique constraint** for POST SKU creation once the creation transaction finishes/rolls back. When catching **DataIntegrityViolationException**, translate to **SkuAlreadyExistsException** only for that specific unique invariant; other database failures must be handled separately. Crucially, **never auto-retry PATCH with an old ETag against the new version** and turn a failed precondition into a client-unintended success.

## 7. Spring MVC: Thin Controller and Problem Details

The controller translates **HTTP If-Match + DTO** into the use case; the service handles permissions, transactions, and domain conflict classification:

~~~java
record RenameProductRequest(@NotBlank String name) {}

@RestController
@RequestMapping("/products")
class ProductController {
    private final ProductCommandFacade commands;
    private final CallerResolver callers;

    ProductController(ProductCommandFacade commands,
                      CallerResolver callers) {
        this.commands = commands;
        this.callers = callers;
    }

    @PatchMapping(
        path = "/{id}", consumes = "application/merge-patch+json")
    ResponseEntity<ProductView> rename(
            @PathVariable String id,
            @RequestHeader(name = "If-Match", required = false)
                String ifMatch,
            @Valid @RequestBody RenameProductRequest request) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new MissingIfMatchException();
        }
        IfMatchCondition condition =
            IfMatchCondition.parseRequiredVersion(ifMatch);
        ProductSnapshot changed = commands.rename(
            id, request.name(), condition,
            callers.fromSecurityContext());

        return ResponseEntity.ok()
            .eTag(ProductEtag.from(changed))
            .body(ProductView.from(changed));
    }
}
~~~

Example uses Spring MVC; add imports and implementations for **ProductView, CallerResolver, IfMatchCondition**, and exception types. The DTO lets clients edit only **name**; never bind entities with **tenantId, SKU, version**. For full **JSON Merge Patch**, clearly define missing/null fields and non-editable fields. The If-Match parser must follow HTTP syntax; if the contract requires a **specific version validator**, handle **`If-Match: *`** explicitly rather than silently treating it as a version ETag.

**@RestControllerAdvice** maps classified domain exceptions to HTTP statuses and Problem Details:

~~~java
@RestControllerAdvice
class ProductErrorAdvice {
    @ExceptionHandler(StaleProductException.class)
    ResponseEntity<ProblemDetail> stale(RuntimeException ex) {
        return problem(412, "STALE_PRODUCT",
            "Product has changed, please reload");
    }

    @ExceptionHandler(SkuAlreadyExistsException.class)
    ResponseEntity<ProblemDetail> duplicate(RuntimeException ex) {
        return problem(409, "SKU_ALREADY_EXISTS",
            "SKU is already in use within the allowed scope");
    }

    @ExceptionHandler(ProductArchivedException.class)
    ResponseEntity<ProblemDetail> archived(RuntimeException ex) {
        return problem(409, "PRODUCT_ARCHIVED",
            "Product is archived");
    }

    @ExceptionHandler(MissingIfMatchException.class)
    ResponseEntity<ProblemDetail> missing(RuntimeException ex) {
        return problem(428, "IF_MATCH_REQUIRED",
            "Provide If-Match");
    }

    private ResponseEntity<ProblemDetail> problem(
            int status, String code, String detail) {
        ProblemDetail p = ProblemDetail.forStatus(status);
        p.setTitle(HttpStatus.valueOf(status).getReasonPhrase());
        p.setDetail(detail);
        p.setProperty("code", code);
        return ResponseEntity.status(status)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .cacheControl(CacheControl.noStore()).body(p);
    }
}
~~~

**All domain exceptions are application-declared types.** Handle **ProductNotFoundException (404)**, malformed If-Match **400**, validation **400/422**, and unknown errors **5xx** separately. **401/403** typically happen in Spring Security filters before controllers/advice; configure entry point/denied handler if a unified schema is required.

**Important ordering rule:** servers must ignore HTTP preconditions when the request without preconditions would already fail with a status other than **2xx or 412** (RFC 9110 rule). Thus, check authentication, authorization, resource existence, and independent business conflicts (archived product) before concluding stale. Then use **`@Version`/atomic updates** to prevent TOCTOU races. Never return the current ETag or DB details of a resource the caller cannot view.

## 8. Unique Constraints, Delete Conflicts, and Infrastructure Failures

**Two POSTs with the same SKU in one tenant:** two requests can both SELECT “SKU does not exist yet,” yet **unique index `(tenant_id, sku)`** allows only one transaction to commit. If the error matches the **exact identified business constraint**, the losing request receives **409 SKU_ALREADY_EXISTS** and creates no extra row. Never apply that rule across different tenants with the same SKU if the contract permits it.

If the API supports **`Idempotency-Key`**, retries with the same key/payload can return the stored result per contract rather than creating again; **retrying the same operation** differs from **issuing two independent operations with a duplicate SKU**. Deduplication must be atomic, never held in a single API instance's RAM.

**FK violation on deleting** a category that still has products can be **409 CATEGORY_IN_USE** if policy forbids deletion. Yet unexpected FK errors from data/transaction bugs must not be disguised as valid conflicts. When a resource is absent, consider **404**; when unauthorized, consider **403/404** per policy.

**Deadlocks, serialization failures, or lock timeouts** do not prove a stale precondition. Transactions may be retried with bounded backoff if semantics and side effects allow; if they still fail, return an appropriate **5xx/503**. Never automatically retry a PATCH with an old ETag using the new version. When emails/payments/webhooks are involved, use idempotency or **transactional outbox** to avoid duplicate side effects during retries.

## 9. Security and Operations When Reporting Contention Errors

**Prevent information leaks via error messages:** if a tenant B user guesses a tenant A ID/SKU, responses must never disclose **current version, owner name, constraint name, or internal resource details**. Check authorization before distinguishing stale from conflict, scope lookups by authenticated tenant/role, and consistently enforce **403 or hiding 404**.

Useful fields for **internal logs**: route template, HTTP status, domain error code, correlation/trace ID, classified constraint type, transaction outcome, and expected/current version **only when permitted by data policy**. Never log Authorization, Cookie, SQL with PII, or full payloads. Metrics should use bounded labels like **route, errorCode, result**; never use raw SKUs, tenant IDs, or correlation IDs as metric tags.

Rising 412 rates can signal **concurrent edits on the same resource**, not necessarily a server bug. Rising 409 SKU_ALREADY_EXISTS rates can reflect retries lacking idempotency or poor SKU selection UX. Conversely, **rising deadlocks/5xx** require investigating transaction and database configuration rather than mixing them into a “business conflicts” dashboard.

## 10. Testing: Match Status Against Post-Transaction Data

### 10.1. Core Test Matrix

| Scenario | Expected HTTP | What to Verify After Request |
|---|---|---|
| POST new SKU in tenant A | **201** | One product, valid Location |
| POST same SKU in tenant A | **409** | No second product created |
| POST same SKU in tenant B | **201** if caller authorized | Unique index is tenant-scoped |
| PATCH matching If-Match, product ACTIVE | **200** | Name updated and new ETag/version |
| PATCH missing If-Match | **428** | No update |
| PATCH stale If-Match | **412** | Previous change not overwritten |
| PATCH weak validator failing strong-match | **412** when precondition evaluated | Not written |
| PATCH malformed header syntax | **400** | Not written |
| PATCH ARCHIVED product even with matching header | **409** | Not written |
| Product from another tenant | **403/404** per policy | Existence/version not leaked |
| Two PATCHes with same v7, different names | **One 200, one 412** in example | One commit; version +1 |
| Two POSTs with same SKU, two transactions | **One 201, one 409** | One row per (tenant, sku) |
| Unknown DB error/deadlock | **5xx/retry** per policy | Not mislabeled as 409/412 |

### 10.2. MockMvc: Checking HTTP Semantics

Assume the test class has **MockMvc mockMvc**, a fixture for product P-100 owned by the caller, and Spring Security Test. These snippets verify mapping; add imports and auth fixtures appropriate to your app:

~~~java
// Missing If-Match: 428, rename must not run.
mockMvc.perform(patch("/products/P-100")
        .with(user("editor"))
        .with(csrf())
        .contentType("application/merge-patch+json")
        .content("{\"name\":\"New Name\"}"))
    .andExpect(status().is(428))
    .andExpect(jsonPath("$.code").value("IF_MATCH_REQUIRED"));

// Stale If-Match: 412, Problem Details response.
mockMvc.perform(patch("/products/P-100")
        .with(user("editor"))
        .with(csrf())
        .header("If-Match", "\"product-P-100-v6\"")
        .contentType("application/merge-patch+json")
        .content("{\"name\":\"New Name\"}"))
    .andExpect(status().isPreconditionFailed())
    .andExpect(header().string(
        "Content-Type", containsString("application/problem+json")))
    .andExpect(jsonPath("$.status").value(412))
    .andExpect(jsonPath("$.code").value("STALE_PRODUCT"));
~~~

**MockMvc may bypass parts of the production gateway/filter chain** under minimal test setups. Tests must verify that services/fixtures do not write after 412/428; mocking the service only verifies controller and advice, **not optimistic locking**.

### 10.3. Concurrency Tests with a Real Database

Use PostgreSQL/MySQL equivalent to production with two independent transactions. Tests must **commit fixtures before worker threads run**; avoid running inside a single JUnit test transaction thinking it is shared over HTTP.

~~~text
Arrange:
    tenant A has product P-100, name="Old", version=7
    clients A and B both receive strong ETag v7
    both requests are authorized to edit P-100

Act:
    two PATCH requests with different names sent nearly simultaneously
    both send If-Match v7

Assert:
    outcomes are (200, 412) or (412, 200)
    final product matches the winning request's value
    version incremented by exactly 1 per contract
    no two updates/events succeeded
    losing response is 412 Problem Details, not 500
~~~

Synchronizing with client-side **`CountDownLatch/CyclicBarrier`** sends requests close together, yet **does not guarantee both transactions read v7 together**; for hard-to-reproduce races, a test-only hook after the read step with a timeout can be used (disabled in production). POST unique tests also need two concurrent requests with the **same tenant/SKU** verifying **only one row**, active DB constraint, and 409 classification for the loser.

Improve coverage with **multi-instance tests** against the same DB, rollback/commit failure tests, and verifying that payments/emails are not fired twice when use cases have side effects. Never treat “1000 requests returned zero 500s” as proof that business invariants held.

## 11. Practice Exercise: Choosing 409 or 412

An API **`/reservations/{id}`** allows changing reservation times via PATCH with **If-Match**, while **POST /reservations** creates a new reservation. Each room in a time slot can have at most one confirmed reservation.

Choose the status, error code, and where to protect the invariant for each case:

1. PATCH sends **If-Match version 3**, while the resource is currently at version 4.
2. PATCH omits If-Match even though the contract requires it.
3. PATCH has a matching ETag, yet the reservation is **CANCELLED** and cannot be rescheduled.
4. POST creates a reservation for the same room/time slot as an existing confirmed reservation.
5. Two simultaneous POSTs for the same room/time slot both check and see “available.”
6. Database experiences a temporary deadlock; no evidence of a stale precondition.
7. A caller in tenant B guesses a reservation ID belonging to tenant A.

**Solution guide:** (1) **412 STALE_RESERVATION**; (2) **428 IF_MATCH_REQUIRED**; (3) **409 INVALID_RESERVATION_STATE**; (4) **409 SLOT_UNAVAILABLE**; (5) **unique constraint/lock/transaction** prevents two commits, error classified as **409**; (6) bounded transaction retry if safe, otherwise **5xx/503** per policy, **never** automatically 412; (7) **403 or hiding 404**, revealing neither state nor ETag. Explain why **SELECT before INSERT** is insufficient for item 5.

## 12. Checklist and References

- [ ] Distinguish **409 as state conflict** from **412 as failed HTTP precondition**; 428 is for missing required precondition.
- [ ] Authenticate/authorize before revealing conflicts, resource existence, or ETags; scope queries by tenant.
- [ ] Strong ETag accurately reflects representation; If-Match is parsed/evaluated per HTTP semantics.
- [ ] Precondition and write are protected **atomically** via `@Version`, CAS, or proper locking.
- [ ] Unique/FK constraints are classified per business rule; never return 409 for all `DataIntegrityViolationException`.
- [ ] **Flush/commit** errors are caught at the right transaction boundary; never swallow rollback-only failures.
- [ ] Infrastructure/deadlock failures are not disguised as 409/412; retries are bounded and do not duplicate side effects.
- [ ] `@RestControllerAdvice` uses Problem Details and stable codes without leaking SQL/stack traces/tenant data.
- [ ] MockMvc/HTTP tests check headers/status/schema; database concurrency tests check **final data and invariants**.
- [ ] OpenAPI documents **409/412/428**, If-Match requirements, and related error codes.

References: [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (409, 412, preconditions, and If-Match); [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (428); [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html); [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html).

**Remember:** Spring Data exceptions signal **data/transaction errors**, not HTTP statuses. **409** is for conflicts with business state, **412** is for failed HTTP preconditions; accurate mapping requires knowing the **contract, access permissions, contention source, and actual commit state**.
