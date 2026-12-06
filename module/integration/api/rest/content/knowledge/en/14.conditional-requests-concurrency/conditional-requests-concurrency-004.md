# If-None-Match: * for Creating Only If the Resource Does Not Exist

## 1. Business Scenario and Learning Objectives

A REST API allows users to manage documents at the URI **/api/v1/documents/{id}**. Clients are allowed to pre-select the document ID to synchronize with external systems. However, two clients may concurrently request to create a document with the same ID. If the server uses an unconditional PUT, the later request can overwrite the content saved by the earlier request.

Business rules require **creating only if the URI does not yet have a resource**, never silently overwriting existing data. HTTP provides a mechanism to express this condition:

~~~http
If-None-Match: *
~~~

When applied to a **PUT** on a specific URI, the asterisk means: perform the operation only if the target resource **has no current representation**. If one already exists, the precondition fails and the server responds with **412 Precondition Failed** instead of replacing the data.

This lesson belongs to the **Conditionals and Concurrency** chapter of the **INTEGRATION_API_REST** module. It connects the resource/URI model, HTTP methods and statuses, clear data contracts, authentication/authorization, error handling, OpenAPI, and Java/Spring testing. This mindset is especially crucial when handling competing requests or retries after network errors.

After completing this lesson, you will be able to:

1. Explain the exact syntax and semantics of **If-None-Match: \***.
2. Design **create-only PUT** with **201**, **412**, and mandatory precondition rules.
3. Distinguish **If-None-Match**, **If-Match**, **Idempotency-Key**, and ordinary existence checks.
4. Guarantee atomic resource creation in the database even when the application runs across multiple instances.
5. Design retry handling when a success response is lost.
6. Implement a sample controller/service with Spring MVC and PostgreSQL.
7. Document the contract in OpenAPI and test HTTP, concurrency, and security.

> This lesson follows the semantics of **HTTP Semantics (RFC 9110)** and the **428 Precondition Required** status code from **RFC 6585**. Code snippets are architectural illustrations; imports, dependencies, security, and data integration must be added to run in a real project.

## 2. Successful Creation HTTP Session

The client picks a valid UUID and sends the document representation:

~~~http
PUT /api/v1/documents/7d9c4f8a-93b7-4e05-a8c1-f1735d41dc22 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
If-None-Match: *

{
  "title": "Báo cáo tháng 11",
  "content": "Nội dung ban đầu"
}
~~~

Assuming the caller is authorized to create documents and the URI has no current representation, the server creates it successfully:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/documents/7d9c4f8a-93b7-4e05-a8c1-f1735d41dc22
Content-Type: application/json
Cache-Control: no-store

{
  "id": "7d9c4f8a-93b7-4e05-a8c1-f1735d41dc22",
  "title": "Báo cáo tháng 11",
  "content": "Nội dung ban đầu",
  "version": 1
}
~~~

**201 Created** indicates the resource creation completed. The PUT target URI already identifies the new resource; adding **Location** is a helpful option for clients to store the reference, though not always mandatory for PUT.

If a client sends another **PUT to the same URI** with **If-None-Match: \*** once the resource already exists:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/resource-already-exists",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "The target resource already exists; the creation operation was not performed."
}
~~~

**Critical invariant:** A 412 response must not modify the existing document's title/content/version, must not write an additional **DocumentCreated** business event, and must not trigger side effects reserved for successful creation.

## 3. Meaning of the Asterisk in If-None-Match

The **If-None-Match** header can carry a **list of entity-tags** or the special asterisk:

~~~http
If-None-Match: *
~~~

~~~http
If-None-Match: "v7"
~~~

~~~http
If-None-Match: W/"v7"
~~~

| Case | Meaning |
| --- | --- |
| **If-None-Match: \*** | The condition holds if **the target resource has no current representation**. |
| **If-None-Match: "v7"** | Compares the target's current validator against entity-tag v7 per If-None-Match semantics. |
| **If-None-Match: W/"v7"** | Uses a weak entity-tag in the corresponding comparison. |
| **If-None-Match: "\*"** | This is an entity-tag whose literal value is an asterisk, **not a wildcard**. |

**If-None-Match uses weak comparison** when matching entity-tags. However, for the special value **\***, the key question is **whether a current representation exists**, regardless of its ETag value.

Per HTTP semantics:

- When the condition is **true**, the server may proceed with processing the request if all other conditions hold.
- When the condition is **false** for **PUT/PATCH/POST/DELETE**, the server does not perform the requested operation and returns **412 Precondition Failed** per applicable rules.
- When the condition is **false** for **GET/HEAD**, the result is normally **304 Not Modified** if request and state allow conditional retrieval.

**Preconditions do not replace authentication or validation.** The server must follow HTTP condition evaluation order; an unauthorized request must never become valid merely because of a wildcard.

### What Is the Target Resource?

In the request:

~~~http
PUT /api/v1/documents/abc
If-None-Match: *
~~~

The resource being checked is **/api/v1/documents/abc**, not the entire collection **/api/v1/documents** and not every document with the same title or business key. If the request body also collides with another document's **externalReference**, that may be a **separate business conflict**, not proof that `If-None-Match` on URI `abc` failed.

## 4. Why Does Preconditioned PUT Differ from Ordinary PUT?

PUT targets a specific resource URI. If the client has permission, an unconditional PUT may create the resource if absent or replace an existing representation.

| State at Target URI | Ordinary PUT | PUT + If-None-Match: * |
| --- | --- | --- |
| No current representation | Can create, usually **201** | Can create, usually **201** |
| Representation already exists | Can replace, succeeding with **200/204** | Does not replace; **412** |
| Two clients competing on same URI | Later client risks overwriting | One creates, the other does not if write point is atomic |
| Retry after initial creation succeeded | May replace again | **412** because the URI now has a representation |
| Wanting to modify an existing resource | Appropriate if contract permits and concurrency is controlled | Inappropriate: create-only precondition fails |

A valid sequence:

~~~text
PUT /documents/X + If-None-Match: *

Attempt 1: X does not exist
  -> create X
  -> HTTP 201 Created

Attempt 2: X already exists
  -> do not modify X
  -> HTTP 412 Precondition Failed
~~~

**Identical status codes are not required for PUT to be called idempotent.** Idempotency refers to **the intended effect on state**, not every call returning the exact same response.

## 5. Comparing 201, 412, 428, and 409

| Status | Scenario | Meaning for Client |
| --- | --- | --- |
| **201 Created** | New resource created successfully | Can read URI from Location and body per contract |
| **412 Precondition Failed** | Wildcard unsatisfied because target already has a representation | Not created/overwritten; check state before deciding |
| **428 Precondition Required** | API mandates precondition but client omitted it | Add required header |
| **400 Bad Request** | Malformed header/policy violation, invalid ID or body | Fix request |
| **409 Conflict** | Business key or other state conflict, even though target URI is vacant | Inspect conflict cause |
| **401 Unauthorized** | Missing valid authentication | Re-authenticate |
| **403 Forbidden** | No permission to create in namespace/tenant | Do not continue unauthorized operation |
| **404 Not Found** | Namespace/parent missing or hidden per policy | Does not prove target already exists |
| **415 Unsupported Media Type** | Unsupported Content-Type | Send representation in supported format |
| **5xx** | Server error, possibly before or after commit | Verify outcome before retrying; do not assume uncreated |

### How Does 428 Differ from 412?

If the contract mandates every create-only request send the wildcard, a request **missing If-None-Match** may receive:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "title": "Precondition Required",
  "status": 428,
  "detail": "Send If-None-Match: * to create only when the resource does not exist."
}
~~~

If the client **did send the wildcard** and the URI already has a representation, the outcome is **412**, not 428.

### How Does 409 Differ from 412?

A document at URI **/documents/new-id** does not exist yet, so the wildcard passes. However, the body specifies **externalReference=INV-01**, which is already owned by another document. Creation would violate a unique business key. The API can return **409 Conflict** and not create the document.

Do not catch every database unique constraint violation and convert it to 412. Only when the **target resource** already has a representation causing the precondition to fail is 412 appropriate under this condition.

## 6. Choosing Create-Only PUT vs. POST + Idempotency-Key

### Create-Only PUT

Use when **the client knows and is permitted to choose the URI**:

~~~http
PUT /api/v1/documents/external-42 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"title":"Hợp đồng","content":"..."}
~~~

The server must validate namespace, ID format, and client permissions.

### POST to Collection

Use when **the server generates the ID** for the new resource:

~~~http
POST /api/v1/documents HTTP/1.1
Content-Type: application/json
Idempotency-Key: 0b1358a9-5931-4a52-beb4-4e4878cefb5b

{"title":"Hợp đồng","content":"..."}
~~~

The server can create **/documents/{generatedId}** and return 201 + Location. **Idempotency-Key** distinguishes a retry of the same intent from an independent creation command.

**Do not use `If-None-Match: *` on `POST /documents` to mean "create a new member only if the member does not exist."** The header tests the **target resource**, which is the `/documents` collection, not a new member whose URI is not yet known.

| Goal | Appropriate Pattern |
| --- | --- |
| Client chooses resource URI, forbid overwriting | **PUT /resources/{id} + If-None-Match: \*** |
| Server assigns ID, prevent duplicates on retry | **POST /resources + Idempotency-Key** |
| Edit existing record only if version still matches | **PUT/PATCH + If-Match: "etag"** |
| Upsert (create if absent, replace if present) | **PUT** per contract, without create-only wildcard |
| Asynchronous creation not yet finished | **202 Accepted** with appropriate operation/status resource |

## 7. If-None-Match and If-Match Protect Different Lifecycle Phases

| Header | Problem Solved |
| --- | --- |
| **If-None-Match: \*** | Create new resource, never overwrite existing target |
| **If-Match: "v1"** | Edit only if current representation matches validator; reduces lost updates |
| **If-None-Match: "v1"** | GET revalidation: if unchanged, 304 can be used |
| **If-Modified-Since** | Revalidation with time-based validator |
| **If-Unmodified-Since** | Proceed only if resource did not change after a known timestamp, per HTTP rules |

A simple lifecycle:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as API
    participant D as Database
    C->>S: PUT /documents/X + If-None-Match: *
    S->>D: INSERT X atomically if absent
    D-->>S: Inserted
    S-->>C: 201 Created
    C->>S: GET /documents/X
    S-->>C: 200 OK + ETag: "v1"
    C->>S: PATCH /documents/X + If-Match: "v1"
    S->>D: Conditional UPDATE WHERE version=1
    D-->>S: Updated to version=2
    S-->>C: 200 OK / 204 No Content
~~~

**If-Match** suits edit operations and can return **412** if the validator is stale. **If-None-Match: \*** suits only the creation step when the target is absent; it does not protect versioned updates.

### Note on Validators in PUT Responses

Per HTTP Semantics, an origin must not send validators such as **ETag** or **Last-Modified** in a **successful PUT** response if the request representation was transformed before storage, or if the validator does not reflect the new representation under standard rules.

If the client sends title/content and the server adds ID/version or normalizes content, **do not automatically attach an ETag to the 201 PUT response** simply because the framework supports it. The client can GET after creation to fetch the server-issued ETag for the current representation.

## 8. Race Condition: Checking Existence First Is Not Enough

This implementation is **wrong** when multiple requests run concurrently:

~~~java
if (!repository.existsById(id)) {
    repository.save(new DocumentEntity(id, request.title(), request.content()));
    return created();
}
return preconditionFailed();
~~~

Suppose:

~~~text
Client A                        Client B
--------                        --------
SELECT X -> absent              SELECT X -> absent
INSERT X                         INSERT X
~~~

Both requests can read **X absent** before either writes. An implementation might create duplicates or perform an upsert/overwrite. **GET /documents/X followed by PUT** has the same check-and-write-at-different-times flaw.

**Solution:** the server needs an **atomic write decision point** at the authoritative data store, typically via unique constraints and transactions.

~~~mermaid
flowchart TD
    R[PUT X + If-None-Match: *] --> A[Authn, authz, validate]
    A --> B{Valid contract wildcard?}
    B -->|Missing| P[428]
    B -->|Invalid| V[400]
    B -->|Valid| I[Atomic INSERT-if-absent]
    I --> T{Outcome}
    T -->|Inserted and committed| C[201 + Location]
    T -->|Target ID exists| F[412, unchanged]
    T -->|Other business key conflict| K[409]
    T -->|Database error| E[Appropriate error, no false creation success]
~~~

Do not rely on **synchronized** inside a single JVM as the sole mechanism if the API runs across multiple pods; another request can hit a different instance.

## 9. Database: Unique Key and INSERT-if-Absent

PostgreSQL example storing documents:

~~~sql
CREATE TABLE documents (
    id        UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    title     TEXT NOT NULL,
    body      TEXT NOT NULL,
    version   BIGINT NOT NULL DEFAULT 1
);
~~~

If IDs are **globally unique**, an operation can be:

~~~sql
INSERT INTO documents
    (id, tenant_id, title, body, version)
VALUES
    (:id, :tenant_id, :title, :body, 1)
ON CONFLICT (id) DO NOTHING
RETURNING id, title, body, version;
~~~

Interpretation:

- **One row returned:** insert succeeded within the transaction.
- **No row returned:** conflict occurred on **id**, existing row untouched; map to **412** if this is the checked target.
- **Other unique constraint error:** handle separately, potentially **409**.
- **Commit failure:** do not return 201; handle infrastructure errors and retryability.

**`ON CONFLICT ... RETURNING` is PostgreSQL syntax**, not portable SQL. Other databases require unique constraints, locks, or equivalent atomic writes. If the URI is namespaced by tenant and IDs are unique only within a tenant, the target key is **(tenant_id, id)**; both HTTP routing and constraints must align.

If there is also a **DocumentCreated** business event, write a **transactional outbox** record in the same transaction when INSERT succeeds. When a request loses the condition, write no outbox record. Consumers still need idempotency by event ID because event delivery can repeat.

## 10. Spring MVC: Illustrative Controller

Example uses Java 17+, Spring MVC, Spring JDBC, and PostgreSQL.

### Request/Response DTOs

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateDocumentRequest(
    @NotBlank @Size(max = 200) String title,
    @NotBlank String content
) {}

public record DocumentResponse(
    java.util.UUID id,
    String title,
    String content,
    long version
) {}
~~~

**tenantId/ownerId** are not attributes callers may self-assign. The server derives permission scope from the verified principal.

### Controller Mandating the Wildcard

~~~java
@RestController
@RequestMapping("/api/v1/documents")
public class DocumentController {

    private final DocumentService service;
    private final TenantAccess tenantAccess;

    public DocumentController(
            DocumentService service,
            TenantAccess tenantAccess) {
        this.service = service;
        this.tenantAccess = tenantAccess;
    }

    @PutMapping("/{id}")
    public ResponseEntity<DocumentResponse> createOnly(
            @PathVariable UUID id,
            @RequestHeader(
                value = HttpHeaders.IF_NONE_MATCH,
                required = false) String ifNoneMatch,
            @Valid @RequestBody CreateDocumentRequest body,
            Authentication authentication) {

        if (ifNoneMatch == null) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED,
                "If-None-Match: * is required");
        }
        if (!"*".equals(ifNoneMatch.trim())) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Endpoint only supports If-None-Match: *");
        }

        String tenantId =
                tenantAccess.authorizedTenantId(authentication);

        DocumentResponse created = service
                .createIfAbsent(tenantId, id, body)
                .orElseThrow(() -> new ResponseStatusException(
                    HttpStatus.PRECONDITION_FAILED,
                    "Resource already exists"));

        URI location = URI.create("/api/v1/documents/" + id);

        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(created);
    }
}
~~~

**Limitations of the example:** The controller accepts only the wildcard because this is a create-only endpoint contract. If an endpoint must support entity-tag lists per HTTP semantics, use a standard precondition parser/logic rather than simple string matching. **Security**, **TenantAccess**, validation, and Problem Details must be implemented in the project. Root-relative Location URIs are valid; never build hosts from untrusted proxy headers.

### Service Performing Atomic INSERT

~~~java
@Service
public class DocumentService {

    private final NamedParameterJdbcTemplate jdbc;

    public DocumentService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Optional<DocumentResponse> createIfAbsent(
            String tenantId, UUID id, CreateDocumentRequest body) {

        String sql = """
            INSERT INTO documents
                (id, tenant_id, title, body, version)
            VALUES
                (:id, :tenantId, :title, :body, 1)
            ON CONFLICT (id) DO NOTHING
            RETURNING id, title, body, version
            """;

        var params = new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("tenantId", tenantId)
                .addValue("title", body.title())
                .addValue("body", body.content());

        List<DocumentResponse> result = jdbc.query(
                sql, params,
                (rs, n) -> new DocumentResponse(
                    rs.getObject("id", UUID.class),
                    rs.getString("title"),
                    rs.getString("body"),
                    rs.getLong("version")));

        return result.stream().findFirst();
    }
}
~~~

Imports for **Optional, List, UUID, Spring JDBC/Transaction** are needed. Creation permission checks happen before calling the service; in a real app, also protect namespace constraints, handle other unique constraints, and map errors properly. **Only return 201 after the service transaction commits successfully**, never based on an uncommitted temporary INSERT that later rolls back.

### Why Not Catch Every DB Error and Return 412?

If the database loses connection, another constraint fails, or a deadlock/timeout happens, the API has no proof the target already exists. Returning 412 for every exception masks infrastructure failures. Distinguish **conflicts on the exact target ID** from other errors, log internally, and return appropriate status/Problem Details.

## 11. Multiple Competing Clients: Only One Can Create

Two requests with the same ID but different bodies:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as API / multiple instances
    participant DB as Database UNIQUE(id)
    A->>S: PUT X + If-None-Match: *, body A
    B->>S: PUT X + If-None-Match: *, body B
    S->>DB: INSERT X for request A
    S->>DB: INSERT X for request B
    Note over DB: Constraint resolves conflict atomically
    DB-->>S: One INSERT succeeds
    DB-->>S: Other INSERT adds no row
    S-->>A: One gets 201, the other 412
    S-->>B: One gets 412, the other 201
~~~

You cannot predict whether A or B wins. Success means:

- **Exactly one row** represents the target.
- The body belongs to **the winning request**; the losing request leaves the row untouched.
- **Initial version** is not incremented by the failed request.
- Only **one Created business event** is recorded.
- Outcomes hold even when requests hit two different API instances.
- Commit failures are never turned into 201.

If using multiple independent writable primary databases, a unique constraint on each database does not guarantee global uniqueness. The architecture needs a single authoritative write source/consensus or proper ownership partitioning.

## 12. Retrying After a Lost Response: Why 412 Alone Is Not Conclusive

Suppose:

~~~text
T1: Client sends PUT X + If-None-Match: *
T2: Database commits X successfully
T3: 201 response is lost on the network
T4: Client retries same PUT X + If-None-Match: *
T5: API sees X already exists -> 412
~~~

**412 does not prove the client's first attempt was the one that created X.** Another client might have created X earlier or during the retry window.

Desired client behavior:

1. Keep the same ID and payload for the same creation intent.
2. If timeout/5xx makes the outcome unclear, you can retry the create-only request per contract.
3. If retry receives 412, and if permitted, **GET /documents/X**.
4. Compare returned data against **business key**, normalized content, owner, and **creation token** if supported by the API.
5. If it matches the desired state without confirming the creator, distinguish **"target currently holds the desired data"** from **"I am certain my request succeeded."**
6. If it differs, report a conflict and never switch to an unconditional PUT to overwrite.
7. If GET is unauthorized or no reconciliation mechanism exists, surface **unknown outcome** instead of claiming success or failure.

**If-None-Match: \*** prevents overwriting state; it **is not a mechanism for replaying the exact original 201 response**. When business needs require retrieving the prior response, supplement with `Idempotency-Key`, operation ID, or durable intent-to-outcome mapping per security policy.

## 13. Soft Deletes, Tombstones, and URI Reuse

"Target does not exist" does not always mean "no row in the database."

| State | Design Question |
| --- | --- |
| URI never created | Is create-only PUT permitted? |
| Hard deleted | Is reusing the same ID allowed? |
| Soft-deleted record | Does the URI still have a current representation? |
| Tombstone recording deletion | Is ID reuse forbidden permanently or during a retention window? |
| Resource transitioned to archived | Does it remain available for GET/PUT or is it hidden from the API? |

**If-None-Match: \*** evaluates the current representation per HTTP semantics; it does not decide policy on **whether ID reuse is permitted**. An API may forbid recreating a previously existing URI even if no current representation remains, to protect identity and prevent the **ABA** problem (an old URI reassigned to a new entity).

If the server uses tombstones, document clearly how 404/410 is returned on reads and 409/412 on creation attempts per actual state, avoiding confusion between preconditions and business rules.

## 14. Security and Access Control

An API can inadvertently leak the existence of someone else's document: returning 412 if data exists at the URI, or 201 if absent. Without permission checks first, this turns the endpoint into an **existence oracle**.

Principles:

- Check **authentication** and **authorization** before allowing creation.
- Obtain **tenant/namespace** from the principal or check membership; never trust a self-reported field.
- If clients may choose IDs, validate format, scope, quota, and namespace permissions.
- Never return 412 revealing a target belonging to another tenant when the caller is unauthorized to know about it. Use 403/404 per appropriate policy before evaluating preconditions.
- Configure unique keys matching the URI: global ID or **(tenant_id, id)**.
- Do not rely on hard-to-guess UUIDs as a substitute for authorization.
- Never include tokens, PII, stack traces, or internal SQL in error responses.
- Consider **Cache-Control: no-store** for sensitive responses; cache policy never replaces authz.

With **/tenants/{tenantId}/documents/{id}**, someone authorized in tenant T1 is not automatically allowed to create in T2. Tests must verify both data integrity and that the API does not disclose unauthorized resources.

## 15. OpenAPI 3.1: Explicitly Defining the Mandatory Wildcard

~~~yaml
openapi: 3.1.0
info:
  title: Documents API
  version: 1.0.0
paths:
  /api/v1/documents/{id}:
    put:
      summary: Create document at URI if it does not yet exist
      description: >
        Create-only; does not replace an existing document.
        Requires If-None-Match: *.
        Returns 412 if target has a current representation.
      operationId: createDocumentIfAbsent
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
            format: uuid
        - in: header
          name: If-None-Match
          required: true
          description: Mandatory wildcard, not an entity-tag
          schema:
            type: string
            const: "*"
          example: "*"
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [title, content]
              properties:
                title: { type: string, minLength: 1, maxLength: 200 }
                content: { type: string, minLength: 1 }
      responses:
        '201':
          description: Document created
          headers:
            Location:
              description: URI-reference of the new document
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema:
                type: object
                required: [id, title, content, version]
                properties:
                  id: { type: string, format: uuid }
                  title: { type: string }
                  content: { type: string }
                  version: { type: integer, minimum: 1 }
        '400':
          description: Body, ID, or header violates contract
        '401':
          description: Missing valid authentication
        '403':
          description: Not authorized to create
        '409':
          description: Other business conflict
        '412':
          description: Wildcard failed, target already exists
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  title: { type: string }
                  status: { type: integer, const: 412 }
                  detail: { type: string }
        '415':
          description: Unsupported media type
        '428':
          description: Missing mandatory precondition
~~~

**OpenAPI 3.1** uses modern JSON Schema and can declare **const: "*"**. Some code generators have incomplete support; contract tests still need to check actual headers and status codes.

You should also document **GET /documents/{id}** and the retry reconciliation process, and add security schemes, namespace rules, unauthorized responses, and ID reuse policies. Never assume OpenAPI automatically enforces atomicity in the database.

## 16. MockMvc: Testing Precondition Success and Failure

### 16.1. Two Creations on the Same URI

~~~java
@Test
void createOnlyDoesNotOverwriteExistingDocument() throws Exception {
    UUID id = UUID.randomUUID();
    String uri = "/api/v1/documents/" + id;

    mockMvc.perform(put(uri)
            .header(HttpHeaders.IF_NONE_MATCH, "*")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Bản đầu","content":"Nội dung A"}
                """))
        .andExpect(status().isCreated())
        .andExpect(header().string("Location", uri))
        .andExpect(jsonPath("$.version").value(1));

    mockMvc.perform(put(uri)
            .header(HttpHeaders.IF_NONE_MATCH, "*")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"title":"Ghi đè","content":"Nội dung B"}
                """))
        .andExpect(status().isPreconditionFailed());

    mockMvc.perform(get(uri))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.title").value("Bản đầu"));
}
~~~

The test requires an isolated fixture/transaction and a valid principal. Never disable authorization just to make tests pass. The **GET** in the test assumes a read endpoint implemented by the project; the create-only controller in Section 10 did not define a GET endpoint.

### 16.2. Missing Header and Invalid Header

~~~java
@Test
void wildcardIsRequired() throws Exception {
    UUID id = UUID.randomUUID();
    String uri = "/api/v1/documents/" + id;
    String body = """
        {"title":"Mới","content":"Văn bản"}
        """;

    mockMvc.perform(put(uri)
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isPreconditionRequired());

    mockMvc.perform(put(uri)
            .header(HttpHeaders.IF_NONE_MATCH, "\"v1\"")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());
}
~~~

In this sample contract, the server **mandates the exact wildcard**, rejecting specific entity-tags at creation time. Thus **If-None-Match: "v1"** violates endpoint policy and returns 400. An endpoint supporting all forms of `If-None-Match` may have different logic, so docs and tests must agree.

### 16.3. Database Concurrency Test

A realistic test should use PostgreSQL (or the production engine) with the unique constraint created. Two concurrent requests target the same URI:

~~~text
ID X does not exist yet.

Worker A: PUT X, If-None-Match: *, body A
Worker B: PUT X, If-None-Match: *, body B

Synchronize start of both requests as closely as possible.

Expectations:
- One 201 response.
- One 412 response.
- Exactly one row for target ID X.
- Row contains the body of the winning request.
- No second Created outbox/event.
- No 5xx error masked as 412.
~~~

**Sequential MockMvc tests alone cannot prove atomicity**, because buggy **exists → insert** code passes all sequential tests. Real race conditions must be tested against a database and across multiple instances if possible.

### 16.4. Full Test Matrix

| Scenario | Expectation |
| --- | --- |
| New URI, valid wildcard | 201, Location, one new row |
| Existing URI, valid wildcard | 412, body/version unchanged |
| Missing header | 428 |
| Header is an entity-tag instead of wildcard | 400 per sample contract |
| Malformed JSON or missing title | 400/validation error, not created |
| Unauthorized caller | 403/404 per policy, no data leaked |
| Other business key conflict | 409 and not created |
| Two concurrent PUTs on same ID | One row, only one request wins |
| HTTP 201 lost after commit | Retry does not overwrite; GET/reconciliation path exists |
| Two tenants using same ID/namespace | Outcome respects unique key and authz |
| Soft delete then recreate | Follows lifecycle policy, no guessing |
| Outbox replayed | Consumer idempotent; no duplicate side effects |
| DB error before commit | Does not return 201 |
| Connection failure after commit | Client marks unknown outcome, reconciles |
| GET after creation | Correct representation, ETag if GET supports validators |

## 17. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Unconditional PUT for create-only | Overwrites existing resource | Mandate wildcard and atomic insert |
| GET 404 first then PUT | Race between two requests | Check at the atomic write point |
| Comparing header **"*"** as a wildcard | Confuses quoted entity-tag with special token | Parse and test contract |
| Putting wildcard on POST collection | Checks collection instead of member | PUT specific URI or POST + Idempotency-Key |
| Treating 412 on retry as proof of creation | Another client may have created it | GET, fingerprint, operation token/reconciliation |
| Catching every unique violation as 412 | Masks business key conflicts | Separate 412 and 409 |
| Locking only inside one JVM | Multiple pods create concurrently | DB unique constraint / equivalent distributed mechanism |
| Publishing event before INSERT wins | Duplicate or phantom events | Outbox only upon successful insert |
| Skipping tenant/namespace check | Data leak or unauthorized modification | Authorize before processing |
| Automatically attaching ETag to PUT that transformed body | May violate validator rules | Attach only when eligible, fetch ETag via GET |
| Leaving soft delete and ID reuse undefined | Confuses old and new resources | Define lifecycle/tombstone policy |
| Checking only status, not data | Overwrite might still happen | Assert row, version, outbox |
| Returning 201 before commit | False success notification | Ensure transaction finishes before response |

## 18. Practice Exercise: Creating a Non-Overwriting Webhook Configuration

An integration platform allows each tenant to create a webhook with a fixed name **shipping-events**:

~~~http
PUT /api/v1/tenants/t-42/webhooks/shipping-events HTTP/1.1
If-None-Match: *
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "callbackUrl": "https://partner.example/callback",
  "enabled": true
}
~~~

Business requirements:

- Clients choose the webhook name, but only inside an authorized tenant.
- If the name is unused, the API creates it and returns **201 Created**.
- If it already exists, the API returns **412**, leaving URL and `enabled` untouched.
- Missing wildcard returns **428**.
- Two concurrent requests for the same tenant/name create **only one** webhook.
- The **WebhookRegistered** event is recorded only once.
- When the initial response is lost, the client must have a reconciliation path.
- Callback URL must be validated, mitigating SSRF risks and allowing only policy-approved destinations.

### Tasks

1. Write the 201 request/response and a Problem Details 412 response.
2. Define **name** formatting rules, tenant permissions, and how to hide unauthorized resource existence.
3. Design a schema with **UNIQUE (tenant_id, name)**; write INSERT-if-absent or an equivalent solution.
4. Explain how two competing requests are synchronized so only one writes successfully.
5. Create a runbook for when a client times out and receives 412 on retry; distinguish its own resource from someone else's.
6. Implement the Spring controller/service or equivalent.
7. Write OpenAPI for **If-None-Match**, 201/412/428/409, and authorization.
8. Write integration tests for concurrency, version/row count, and outbox.
9. Write a short ADR explaining why create-only PUT was chosen over POST + Idempotency-Key and its trade-offs.

**Deliverables:** HTTP contract, atomic write diagram or pseudocode, code, OpenAPI, test cases, permission/concurrency risk table, and architectural decision.

### Self-Evaluation Criteria

The submission passes when it proves three things: **accurate HTTP preconditions**, **no duplicate data or side effects under contention**, and **no cross-tenant leakage or privilege escalation**. Getting 201/412 right while the DB still gets overwritten is not a passing result.

## 19. Production Readiness Checklist for the Endpoint

| Question | Passes Only When |
| --- | --- |
| Is the client allowed to pick the resource URI? | ID/name and namespace are valid |
| Is this genuinely create-only? | PUT with `If-None-Match: *` |
| Are missing/invalid headers handled clearly? | 428/400 per contract |
| Does an existing target block updates? | 412, row/version/events untouched |
| Is the unique key properly scoped? | Global ID or tenant + ID |
| Are check and write atomic? | Transaction/constraint resolves races |
| Does it remain correct across multiple instances? | Concurrent integration tests |
| Are 412 and 409 distinguished? | Target conflict separated from business constraints |
| Can retries after lost responses be reconciled? | GET/token/operation mapping |
| Are business side effects idempotent? | Outbox and consumer deduplication |
| Are authn/authz enforced before write and response? | Never creates/leaks unauthorized resources |
| Are deletion and URI reuse rules defined? | Clear lifecycle |
| Do OpenAPI and tests match the code? | Status, headers, body, permissions, and concurrency |
| Is 201 returned only after commit? | Never reports success if transaction fails |

## 20. Conclusion

**If-None-Match: \*** is a clear HTTP way to express the precondition: **perform the operation only if the target URI currently has no representation**. Combined with PUT, it enables **create-only** design: **201 Created** when creation succeeds, **412 Precondition Failed** when the target already exists, preventing accidental overwrites.

For that contract to hold even under concurrent contention, you need **an atomic write source, unique constraints, permission checks, retry handling, and side-effect safety**. In particular, a 412 upon retry does not by itself prove the client's prior request succeeded.

The final question to test your design is: **"If two clients simultaneously create the same URI or the 201 response is lost, can the system prove it prevented overwrites, prevented duplicates, and provided a way to determine the true state?"**
