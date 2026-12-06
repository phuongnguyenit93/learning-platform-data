# Implementing ETag, Cache-Control, and Conditional Requests

## 1. Objectives and End-to-End Scenario

In the **INTEGRATION_API_REST** module, REST API design goes beyond resources, URIs, HTTP methods, and status codes to cover caching contracts, idempotency, authentication, authorization, and testing. The **Spring MVC** chapter brings these rules into live Java/Spring Boot endpoints.

Consider **`GET /api/v1/documents/{id}`**: a document may be read frequently on web/mobile while occasionally updated by others. We want to **avoid resending unchanged JSON** while protecting private data and **preventing one client from overwriting a newer version**.

Distinguish two problems:

- **Cache revalidation:** a client holds an older representation and sends **`If-None-Match`** to ask whether reloading is needed; if unchanged, GET typically returns **`304 Not Modified`** with no body.
- **Optimistic concurrency:** a client edits an earlier version and sends **`If-Match`** on PUT/PATCH/DELETE; if the data changed, the server typically returns **`412 Precondition Failed`** without overwriting.

After this lesson, you will:

1. Design **strong/weak ETags**, `Last-Modified`, and `Cache-Control` per HTTP semantics.
2. Implement conditional GET using Spring MVC's **`ResponseEntity`**.
3. Understand the benefits and limits of **`ShallowEtagHeaderFilter`**.
4. Implement PUT/PATCH with **`If-Match`** and **atomic** DB version checks.
5. Distinguish **200/304/412/428/409** and **`Problem Details`** responses.
6. Protect tenants/users, private caches, `Vary`, CORS, and prevent data leaks.
7. Write OpenAPI 3.1 contracts, MockMvc tests, and a hands-on exercise.

**Example scope:** uses Java 17+, Spring Boot 3 / Spring MVC, and JDBC or equivalent JPA. Storage/permission interfaces are abstractions; runnable code requires full imports, config, and schema migrations.

## 2. ETag, Validators, and HTTP Caching

**ETag** is a response header carrying an **entity tag** for the **selected representation** emitted by the server:

~~~http
GET /api/v1/documents/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-11111111-1111-4111-8111-111111111111-v7"
Cache-Control: private, no-cache

{
  "id": "11111111-1111-4111-8111-111111111111",
  "title": "Service Agreement",
  "status": "DRAFT",
  "version": 7
}
~~~

An ETag is **not** a JWT, authorization token, record lock, or a synonym for a database version column. It is an HTTP validator used to compare representations. A **`version`** column is simply one way to derive a stable ETag when the app preserves the required invariants.

### 2.1. Strong and Weak Entity Tags

~~~http
ETag: "doc-7"
ETag: W/"doc-7"
~~~

- **Strong ETag** has no **`W/`** prefix: suitable for **`If-Match`** strong comparison, and also usable for cache revalidation.
- **Weak ETag** carries **`W/`**: usable for revalidation when representations are equivalent in a weaker sense. **`If-Match` does not treat a weak ETag as a strong match**.
- For **`If-None-Match`**, HTTP uses **weak comparison**; thus weak and strong tags with matching opaque values can satisfy revalidation.

**Never strip quotes** or the `W/` prefix and compare against raw `7`: HTTP preconditions must evaluate entity tags according to standard syntax and semantics.

### 2.2. ETag Must Match the Representation

If the same URL returns different JSON depending on **`Accept-Language`**, **`Accept`**, projections, or field-level permissions, deriving a **strong ETag** from a single DB version across all bodies can be wrong: a strong validator must reflect the selected representation. Options:

- Fixed JSON API where every body change bumps `revision` → strong tag from resource ID, representation contract, and `revision`.
- Multiple variants → build variant-specific validators and add matching **`Vary`** headers.
- Unstable serialization → consider canonical serialization/hashing the representation, or a weak validator when appropriate.

**Never emit the same strong tag for two representations that fail strong equivalence.** Nor does an ETag need to expose internal DB versions, user IDs, emails, or sensitive payloads.

## 3. Cache-Control: Storing, Reusing, and Revalidating

**Cache-Control** is how the origin tells HTTP caches **whether a response may be stored and reused, and when it must be revalidated**. It does not create caching inside Spring and does not replace authorization.

| Directive | Practical Meaning | Notes |
| --- | --- | --- |
| **no-store** | Compliant caches must not store the response/request | Suited for sensitive data; not a purge command for previously stored entries |
| **no-cache** | May be stored, yet **must revalidate before each reuse** | Completely different from "do not store" |
| **private** | Only private caches may store; shared caches must not | For personalized responses when browser caching is acceptable |
| **public** | Marks response as storable by shared caches under HTTP rules | Use only when permissions and data permit |
| **max-age=300** | Maximum freshness of 300 seconds for eligible caches | While fresh, caches may reuse without contacting origin |
| **s-maxage=60** | Freshness override for **shared caches** | Does not replace cache-key and authorization controls |
| **must-revalidate** | Once stale, do not reuse without successful revalidation | Does not keep stale responses fresh |
| **immutable** | Hints content will not change while fresh | Suits versioned/immutable assets, not ordinary mutable documents |

Configuration examples:

~~~http
Cache-Control: public, max-age=300
~~~

May suit a public catalog where up to 5 minutes of staleness is acceptable. Never apply by default to private records.

~~~http
Cache-Control: private, no-cache
ETag: "doc-v7"
~~~

Browsers may cache the document, yet must send a conditional revalidation request before reusing it; **permissions must still be checked when the new request reaches the server**.

~~~http
Cache-Control: no-store
~~~

Suited for sensitive financial/PII data where HTTP caches must not retain responses. Even with **`no-store`**, ETag can still serve conditional writes via `If-Match`, though you generally **do not expect caches to keep the representation for 304 revalidation hits**.

### 3.1. Common Misconceptions

- **`no-cache`** does not mean **`no-store`**.
- **`ETag`** does not define freshness lifetime; caching depends on `Cache-Control`/`Expires`, status codes, and HTTP defaults.
- **`304`** does not mean the backend skips authorization or avoids inspecting resource state.
- **`max-age`** is not a lock: the resource may change right after a client's GET, so updates still need `If-Match` to prevent lost updates.
- Browsers, reverse proxies, CDNs, and client SDKs can exhibit **different cache behaviors**; test the actual layers.

## 4. Conditional GET with If-None-Match and 304

Typical flow:

~~~mermaid
sequenceDiagram
    participant C as Browser/client
    participant A as Spring MVC API
    participant D as Database
    C->>A: GET /documents/d-1
    A->>D: Check permissions + read snapshot v7
    A-->>C: 200 + ETag "v7" + JSON
    Note over C: Local cache stores representation if permitted
    C->>A: GET + If-None-Match: "v7"
    A->>D: Check permissions + current validator
    D-->>A: v7
    A-->>C: 304 Not Modified, no body
    C->>C: Reuse stored body
~~~

Revalidation request:

~~~http
GET /api/v1/documents/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "doc-11111111-1111-4111-8111-111111111111-v7"
~~~

If the server confirms the current representation matches:

~~~http
HTTP/1.1 304 Not Modified
ETag: "doc-11111111-1111-4111-8111-111111111111-v7"
Cache-Control: private, no-cache
Vary: Accept
~~~

**304 carries no response body.** Caches/clients reuse the stored 200 body if present; a standalone 304 cannot substitute for JSON if the client has no prior content.

If someone else updated the document to v8, GET must return **200 with the new body/ETag**. For conditional GET/HEAD, **`If-None-Match`** uses weak comparison. When both **`If-None-Match`** and **`If-Modified-Since`** are sent where applicable, the ETag condition takes precedence; never write custom logic returning 304 whenever *either* condition reports unchanged.

### 4.1. Last-Modified and If-Modified-Since

~~~http
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
~~~

~~~http
GET /api/v1/documents/d-1
If-Modified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

**Last-Modified** is a timestamp validator; handy for resources lacking an ETag, though one-second granularity and clock skew make it less safe than a **strong ETag** for distinguishing rapid back-to-back updates. For GET revalidation, both ETag and `Last-Modified` can be emitted if data sources are reliable. To prevent lost updates, prefer `If-Match` with strong tags.

## 5. Generating Stable ETags in Spring MVC

Two primary strategies:

**Version-based:** e.g., a row holds **`revision=7`** and the server guarantees every representation change increments `revision`.

~~~java
public final class DocumentEtags {
    private DocumentEtags() {}

    public static String strong(UUID id, long revision) {
        return "\"document-" + id + "-rev" + revision + "\"";
    }
}
~~~

**Content-hash:** compute a hash over the returned representation bytes, suited when representations are complex. Requires consistent serialization, media type, encoding, and variants:

~~~java
public static String sha256Tag(byte[] representation) {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] hash = digest.digest(representation);
        return "\"" + HexFormat.of().formatHex(hash) + "\"";
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException(ex);
    }
}
~~~

Hashing requires **`byte[]` of the representation**, making it unsuitable for large bodies if materialized in full. For small JSON APIs, hashing can be acceptable; for binary streaming, use a storage-provided generation/version or precomputed upload hash. **Never hash the request DTO and treat it as the response ETag** when the response includes other fields.

### 5.1. Requirements for a Revision-Based ETag to Be Strong

- **Every write path**, including scheduled jobs and native SQL, increments `revision` when visible data changes.
- Fields derived from joined tables also update the revision or validator.
- Dynamic fields like "current GET timestamp" are never inserted into the body while leaving `revision` unchanged.
- Jackson/serialization config, content negotiation, and permissions/variants never produce different bodies under the same strong tag.
- Versions remain consistent across instances; never use the local JVM clock as an ETag.

Document the representation convention in the API contract and test updates across all write paths.

## 6. GET Controller with ResponseEntity, ETag, and Cache-Control

Assumed types:

~~~java
public record DocumentView(
        UUID id, String title, String status, long revision) {}

public interface DocumentQueryService {
    DocumentView requireReadable(Authentication principal, UUID id);
}
~~~

**`requireReadable`** must verify principal, tenant, and read permissions even when the client sends `If-None-Match`. Never let an unauthorized caller receive 304 just because they guessed an ETag.

~~~java
@RestController
@RequestMapping("/api/v1/documents")
public class DocumentController {
    private final DocumentQueryService queries;

    public DocumentController(DocumentQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public ResponseEntity<DocumentView> get(
            @PathVariable UUID id,
            Authentication principal) {

        DocumentView doc = queries.requireReadable(principal, id);
        String etag = DocumentEtags.strong(id, doc.revision());

        return ResponseEntity.ok()
                .eTag(etag)
                .cacheControl(CacheControl.noCache().cachePrivate())
                .body(doc);
    }
}
~~~

Spring MVC handles **conditional GET/HEAD** using validators from **`ResponseEntity`** in the proper pipeline. When `If-None-Match` matches, the framework can return **304** without serializing the response body. **However, the service method still runs** because the validator and permissions must be checked. Prove statuses and headers with **MockMvc integration tests** rather than guessing by reading Java code.

If the data is too sensitive for browser caches to retain, switch to **`CacheControl.noStore()`**. You can still emit an ETag for `If-Match` updates, though you should not expect 304 cache hits.

**Note:** the example assumes a single JSON representation invariant across clients/encodings where fields align with `revision`. For APIs varying representations by role, language, or projection, adjust validators and **`Vary`** accordingly. Caching never replaces authorization.

### 6.1. Optimizing Validator Lookups

Instead of loading large JSON payloads, a service can fetch **revision and permissions** via a lightweight query, evaluate conditional GET, and only build the full body when needed. If taking this route:

1. Guarantee a **consistent snapshot**: never evaluate ETag v7 and then emit a v8 body with tag v7.
2. Use Spring's conditional request API like **`WebRequest.checkNotModified(etag)`** within appropriate GET scopes, keeping in mind it evaluates preconditions and configures the response.
3. Never hardcode 304 whenever `checkNotModified` returns true without knowing the applicable HTTP status (it can also represent **`If-Match` false** on conditional writes).
4. Pick transaction/read consistency when reading revision and body; account for replica lag with an explicit freshness policy.

For most small JSON REST endpoints, **`ResponseEntity` with `eTag`** is easier to keep right than manually string-parsing `If-None-Match`.

## 7. ShallowEtagHeaderFilter: Convenient, Not Free

Spring MVC offers **`ShallowEtagHeaderFilter`** to compute ETags from response content. Example configuration **restricted to small, non-sensitive GET endpoints** after testing the filter:

~~~java
@Configuration
public class EtagFilterConfig {
    @Bean
    public FilterRegistrationBean<ShallowEtagHeaderFilter> etagFilter() {
        var registration =
                new FilterRegistrationBean<ShallowEtagHeaderFilter>();
        registration.setFilter(new ShallowEtagHeaderFilter());
        registration.addUrlPatterns("/api/v1/catalog/*");
        registration.setOrder(10);
        return registration;
    }
}
~~~

**The word "shallow" matters:** the handler still runs and the **response body is still generated** so the filter can compute the tag. It **does not** replace DB version checks, does not prevent expensive queries, and **buffers the response**, incurring memory cost.

| Tag Strategy | Strengths | Limitations |
| --- | --- | --- |
| **`ResponseEntity.eTag(revision)`** | Explicit validator control; can skip serialization on revalidation | Must keep `revision` strictly aligned with representation |
| **`ShallowEtagHeaderFilter`** | Derives validator from endpoint output with minimal code | Handler still runs; buffers body, poor fit for streaming |
| **Service content hashing** | Tied to serialized bytes when done right | Hashing/serialization CPU and memory cost on large payloads |

**Never apply this filter blindly to `StreamingResponseBody`, video, multi-GiB files, or SSE.** Private or `no-store` content remains subject to security policy, and the filter performs no caller authorization.

## 8. Vary, Proxies/CDNs, CORS, and Private Caches

The same URL can yield different representations:

~~~http
GET /api/v1/catalog
Accept-Language: vi
~~~

~~~http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: public, max-age=120
ETag: "catalog-vi-r12"
~~~

For **`Accept-Language: en`**, the server must emit the corresponding body and validator. **`Vary`** tells caches which request headers influence representation selection; gateways and CDNs must configure matching cache keys. When API versions or formats depend on media type, **`Vary: Accept`** is critical.

**Sending `Authorization` does not make shared caching of private data safe.** For authenticated APIs returning personal data, prefer **`private, no-cache`** or **`no-store`** and verify intermediary policies. Never apply **`public, s-maxage`** to per-user/tenant data merely to lower DB load.

### 8.1. CORS and Reading ETag from JavaScript

`ETag` is not exposed to JavaScript by default on cross-origin `fetch` responses. If a cross-origin frontend needs to read `ETag` to send `If-Match`, the server must emit:

~~~http
Access-Control-Expose-Headers: ETag
~~~

Also configure CORS for allowed origins, PUT/PATCH/DELETE methods, and **`If-Match` / `If-None-Match`** request headers during preflight where applicable. Never combine wildcard origins with credentials casually; CORS **does not replace** server-side authentication/authorization.

### 8.2. Cache Invalidation Is Not Concurrency Control

When data changes, cached collection/item entries may need purging or key rotation. Delayed CDN invalidation can let a client GET a stale validator and immediately hit **`412`** on PUT at the origin. While data stays protected, UX suffers. For read-your-writes, consider primary reads/consistency policies, targeted invalidation, and monitoring replica lag.

## 9. If-Match and Conditional Writes

Unlike **`If-None-Match`** for GET revalidation, **`If-Match`** requires the resource to remain unchanged since the version the client read before applying PUT/PATCH/DELETE.

~~~http
PATCH /api/v1/documents/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "document-11111111-1111-4111-8111-111111111111-rev7"

{"title":"Reviewed draft"}
~~~

If the document is already at `rev8`, the server normally rejects:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/stale",
 "title":"Document changed","status":412,
 "detail":"Fetch the latest version before saving.","code":"ETAG_MISMATCH"}
~~~

| Scenario | Status |
| --- | --- |
| GET + matching `If-None-Match` | **304**, no body |
| GET + stale `If-None-Match` | **200**, new representation |
| PATCH + mismatched `If-Match` | **412**, no mutation applied |
| Missing `If-Match` when API requires it | **428 Precondition Required** |
| Matching ETag, but document is locked | **409 Conflict** |
| Unauthenticated / unauthorized | **401/403**, or 404 per privacy policy |
| Completed PATCH without body | **204** |

**`If-Match` uses strong comparison.** Weak tags **`W/"..."`** never count as a strong match. A comma-separated tag list means **any listed tag** matches strongly; **`If-Match: *`** only checks that a representation exists and **does not prevent lost updates**. APIs enforcing version safety must require specific strong tags.

**Retries after timeouts:** a PATCH may have committed `rev7 → rev8` even though the response was lost. Retrying with the old ETag may return 412; that **does not prove the first request failed**. Inspect via GET/operation state, use idempotency for side effects where needed, and never blindly overwrite with the new ETag.

## 10. Spring MVC: PATCH Combined with SQL Compare-and-Swap

Example changing only **`title`** via **`application/merge-patch+json`**, rejecting null and blank strings. Place the method below inside **`DocumentController`** from Section 6 and inject **`DocumentAccess`** and **`DocumentUpdateService`**.

~~~java
public record RenameDocumentRequest(
        @NotBlank @Size(max = 200) String title) {}

public record AuthorizedScope(UUID tenantId, UUID userId) {}

public interface DocumentAccess {
    AuthorizedScope requireWrite(Authentication principal, UUID id);
}

@PatchMapping(path = "/{id}", consumes = "application/merge-patch+json")
public ResponseEntity<Void> rename(
        @PathVariable UUID id,
        @Valid @RequestBody RenameDocumentRequest input,
        @RequestHeader(value = HttpHeaders.IF_MATCH, required = false)
        String ifMatch,
        Authentication principal) {

    var scope = access.requireWrite(principal, id);
    if (ifMatch == null || ifMatch.isBlank()) {
        throw new ResponseStatusException(
            HttpStatus.PRECONDITION_REQUIRED, "If-Match required");
    }

    updates.renameIfCurrent(scope.tenantId(), id, ifMatch, input.title());
    return ResponseEntity.noContent()
        .cacheControl(CacheControl.noStore()).build();
}
~~~

This code is **illustrative** and needs imports, DTOs/repositories/security, and exception mapping to run. Returns **204** without an ETag; clients re-GET if they need the new validator. For PUT, HTTP imposes extra rules on emitting validators when the stored body is transformed.

### 10.1. Service Enforcing Version Intent

~~~java
@Service
public class DocumentUpdateService {
    private final DocumentDao dao;

    public DocumentUpdateService(DocumentDao dao) {
        this.dao = dao;
    }

    @Transactional
    public void renameIfCurrent(
            UUID tenantId, UUID id, String ifMatch, String title) {

        DocumentRow row = dao.requireActive(tenantId, id);
        String etag = DocumentEtags.strong(id, row.revision());

        // Sample limitation: single strong tag only.
        if (!etag.equals(ifMatch)) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED, "ETag mismatch");
        }
        if (!"DRAFT".equals(row.status())) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT, "Document locked");
        }

        int rows = dao.renameIfVersion(
            tenantId, id, row.revision(), title);
        if (rows != 1) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED, "Version changed");
        }
    }
}
~~~

**Explicit limitation:** **`String.equals`** is not a full HTTP `If-Match` evaluator; it does not handle tag lists, wildcards, weak-tag rejection, or RFC 9110 precondition precedence. Production code must use a compliant parser/evaluator and full test coverage.

### 10.2. Atomic Database Write

~~~sql
UPDATE documents
SET title = :title,
    revision = revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND tenant_id = :verifiedTenant
  AND revision = :expectedRevision
  AND status = 'DRAFT'
  AND deleted_at IS NULL;
~~~

The DAO can call **`NamedParameterJdbcTemplate.update(sql, params)`** with the tenant derived from the principal. If two requests read `rev7` and the first updates to `rev8`, the second **cannot overwrite `rev8`** because `revision = 7` no longer matches. Checking the header and then updating solely by `id` is a TOCTOU race bug.

**`Affected rows = 0`** can happen because the version changed, the resource was deleted, or the status is `LOCKED`; production code must distinguish **412/404/403/409** accurately per evidence and privacy policy. With JPA **`@Version`**, note that optimistic lock exceptions may occur at **flush/commit**. All background jobs/native SQL must also increment `revision`; emit 2xx only after transaction commit succeeds.

### 10.3. Spring ProblemDetail

~~~java
// Method inside a @RestControllerAdvice class.
@ExceptionHandler(DocumentStaleException.class)
ResponseEntity<ProblemDetail> stale(DocumentStaleException ex) {
    ProblemDetail p =
        ProblemDetail.forStatus(HttpStatus.PRECONDITION_FAILED);
    p.setTitle("Document changed");
    p.setProperty("code", "ETAG_MISMATCH");
    return ResponseEntity.status(412).body(p);
}
~~~

**`DocumentStaleException`** is an application-defined exception. The service snippet used `ResponseStatusException`; keep your mapper consistent. Never convert DB timeouts/deadlocks into 412 automatically or leak stack traces/PII.

## 11. Security and Common Mistakes

| Mistake | Consequence / Fix |
| --- | --- |
| Treating `no-cache` as "do not store" | Use **`no-store`** when storage must be prohibited |
| Omitting `Cache-Control` | Unpredictable cache freshness |
| Applying shallow filter to large files | Buffers bodies, puts pressure on heap |
| Background jobs mutating data without bumping `revision` | Stale/wrong validators |
| Returning 304 before authentication/authorization | Can leak resource existence/state |
| Shared cache mixing tenants/variants | `private`/`no-store`, `Vary`, and cache keys |
| Checking ETag then updating solely by `id` | Lost updates from race conditions |
| Treating `If-Match: *` as a version lock | Only checks that a representation exists |
| Blindly retrying stale ETags forever | Re-GET and merge deliberately |

ETags are **not credentials**. A caller holding an ETag for another tenant's document still cannot read or write it. Cross-origin browsers need **`Access-Control-Expose-Headers: ETag`** for JavaScript to read the header; CORS never replaces server-side authorization.

## 12. OpenAPI 3.1 Describing GET and PATCH

~~~yaml
openapi: 3.1.0
info:
  title: Document Conditional API
  version: 1.0.0
paths:
  /api/v1/documents/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema: { type: string, format: uuid }
    get:
      operationId: getDocument
      security: [{ bearerAuth: [] }]
      parameters:
        - name: If-None-Match
          in: header
          schema: { type: string }
      responses:
        '200':
          description: Current representation
          headers:
            ETag:
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Document'
        '304': { description: Unchanged, no body }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Not found }
    patch:
      operationId: renameDocument
      security: [{ bearerAuth: [] }]
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              required: [title]
              additionalProperties: false
              properties:
                title: { type: string, minLength: 1, maxLength: 200 }
      responses:
        '204': { description: Updated }
        '400': { description: Invalid input }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '404': { description: Not found }
        '409': { description: Document locked }
        '412':
          description: ETag no longer matches
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '428': { description: Missing If-Match }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    Document:
      type: object
      required: [id, title, status, revision]
      properties:
        id: { type: string, format: uuid }
        title: { type: string }
        status: { type: string }
        revision: { type: integer, minimum: 0 }
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
~~~

**OpenAPI does not enforce caching, security, or DB CAS**; in production, add headers on 304, 415/422 responses per contract, and error examples.

## 13. MockMvc and Integration Tests

~~~java
@Test
void currentEtagReturns304() throws Exception {
    UUID id = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    String tag = DocumentEtags.strong(id, 7L);

    mvc.perform(get("/api/v1/documents/{id}", id)
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + testToken)
            .header(HttpHeaders.IF_NONE_MATCH, tag))
        .andExpect(status().isNotModified())
        .andExpect(header().string(HttpHeaders.ETAG, tag))
        .andExpect(content().string(""));
}
~~~

Fixture has a document at revision 7 and a valid principal. Scenarios to test:

| Case | Result |
| --- | --- |
| Initial GET / stale `If-None-Match` | 200, JSON and ETag |
| Matching `If-None-Match` | 304 with no body |
| Expired token / wrong tenant | Must not return unauthorized 304 |
| PATCH with valid / stale / missing tag | 204 / 412 / 428 |
| PATCH with weak tag / `If-Match: *` | Honors semantics and policy |
| Two concurrent PATCHes on same revision | At most one transaction succeeds |
| `LOCKED` document | 409 even when tag matches |
| Background job modifies body | ETag changes |
| Tenant/variant caching | Never mixes responses |
| Retry after timeout / DB error | No duplicate side effects |

**MockMvc with a mocked service does not prove DB CAS**. Write integration tests against a real DB using two transactions and a barrier; assert final version and content. Track 304/412/428 rates, p95, query counts, and memory usage, keeping tokens/PII out of metric labels.

## 14. Practice Exercise

Design a Spring Boot API for **`document(id, tenantId, title, status, revision)`**. Two users edit `title` concurrently; web clients frequently re-GET, and documents must not be stored in shared caches.

**100-point rubric:** HTTP GET with ETag/`Cache-Control`/304 (25); Spring PATCH `If-Match` + SQL CAS or `@Version`, 412/428/409 (30); tenant permissions, `Vary`/CORS (20); at least eight tests covering stale tag, 304, concurrency, `LOCKED`, job updates, cross-tenant, and retries (25).

**Solution guide:** use **`private, no-cache`** when browsers may store but must revalidate, or **`no-store`** when storage is forbidden. The server checks permissions before 304; PATCH writes with an atomic version predicate. Upon 412, the client keeps local edits, re-GETs, and merges deliberately.

## 15. Checklist and Standards

- [ ] Distinguish strong/weak ETags, `If-None-Match`, and `If-Match`.
- [ ] Understand `no-cache` vs. `no-store`, and `private` vs. `public`.
- [ ] GET 304 has no body and never skips auth.
- [ ] `ResponseEntity`/`CacheControl` behavior verified by tests.
- [ ] Avoid shallow filter on large payloads.
- [ ] `Vary`, CORS, and tenant isolation configured.
- [ ] PATCH enforces `If-Match` and atomic DB version predicates.
- [ ] 304/412/428/409 returned with accurate semantics.

**Key takeaway:** ETag/`Cache-Control` serve caching; `If-None-Match` revalidates GETs; `If-Match` protects version expectations. Neither replaces authorization nor atomic transactions.

**Standards:** RFC 9110, RFC 9111, RFC 6585, RFC 9457, RFC 5789, OpenAPI 3.1, and Spring MVC.
