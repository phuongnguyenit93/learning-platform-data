# Adding ETag, 304, and If-Match to Prevent Lost Updates

In the **INTEGRATION_API_REST** module, designing a REST API around resources, URIs, HTTP methods, and status codes is only truly complete when clients know **whether a resource has changed since it was last read**. Two related HTTP mechanisms solve two distinct problems:

- **Cache revalidation:** clients send `If-None-Match` when re-reading. If the representation has not changed, the server returns `304 Not Modified` without resending the body.
- **Optimistic concurrency control:** clients send `If-Match` when updating. If the resource was already modified by someone else, the server returns `412 Precondition Failed` without overwriting the newer data.

This exercise belongs to **Integrated Exercises** and asks you to implement both mechanisms for a document management REST API using **Java/Spring, PostgreSQL, OpenAPI, and HTTP tests**. The example features a document edited nearly simultaneously by two editors. The ultimate goal is to prevent *lost update* bugs while supporting HTTP caching and semantically accurate status codes.

> **Scenario:** An and Binh both open document `42` while it is at version `7`. An successfully updates it to version `8`. Binh attempts to save using the stale copy. The API must reject Binh's operation with `412`, instead of silently overwriting An's changes.

## 1. Expected Outcomes

After this exercise, you will be able to:

1. Accurately describe the roles of `ETag`, `If-None-Match`, `If-Match`, `304`, `412`, and `428`.
2. Read a resource via `GET`, receive a strong ETag, then conditionally re-read to receive `304` with no response body.
3. Update a resource via `PUT` with `If-Match` and receive a new ETag after a successful write.
4. Reject updates carrying a stale ETag, even when two requests pass through multiple Spring instances concurrently.
5. Use a SQL **compare-and-swap** (CAS) statement to check the version and update atomically in PostgreSQL.
6. Author OpenAPI specs and tests covering the success, unchanged, version-conflict, and missing-precondition paths.
7. Explain the limitations of the example, security/cache rules, and how to extend toward APIs with authentication, authorization, and side effects.

**Completion criteria:** every change to the document representation produces a new ETag; `GET` with the current ETag returns `304` with no body; only one of two competing `PUT`s with the same old ETag succeeds; the final record holds the winner's content without silent overwrites.

## 2. Understanding the Lost Update Bug Before Writing Code

Without version preconditions, An and Binh can cause the following:

```mermaid
sequenceDiagram
    autonumber
    participant A as An
    participant API as REST API
    participant DB as PostgreSQL
    participant B as Binh
    A->>API: GET /v1/documents/42
    API-->>A: 200, content v7
    B->>API: GET /v1/documents/42
    API-->>B: 200, content v7
    A->>API: PUT An's content
    API->>DB: UPDATE documents ...
    DB-->>API: Saved v8
    API-->>A: 200
    B->>API: PUT Binh's content based on v7
    API->>DB: UPDATE documents ...
    DB-->>API: Saved v9
    API-->>B: 200
    Note over DB: An's changes were overwritten
```

This bug typically happens when a `PUT` endpoint takes the client's entire payload and executes `UPDATE ... WHERE id = ?`. The server has no idea which version the client based its edits on.

With `If-Match`, both clients receive ETag `"v7"`. An sends `If-Match: "v7"` and advances to `"v8"`. Binh also sends `If-Match: "v7"`, so the server **does not update** and responds `412`. Binh must fetch the new version, inspect differences, and decide how to merge changes.

Note: ETags detect **concurrent update conflicts on the same resource**; they do not automatically merge two versions. The UI must present conflicts appropriately to the user.

## 3. HTTP Mechanisms to Distinguish

| Component | Sent by | Meaning in this exercise |
| --- | --- | --- |
| `ETag: "v7"` | Server → client | Validator of the current document representation |
| `If-None-Match: "v7"` | Client → server on `GET` | "If it is still this version, do not resend the body" |
| `304 Not Modified` | Server → client | Cached representation matches condition; reuse stored body |
| `If-Match: "v7"` | Client → server on `PUT` | "Update only if the current representation still matches this validator" |
| `412 Precondition Failed` | Server → client | `If-Match` condition failed; update was not performed |
| `428 Precondition Required` | Server → client | Endpoint requires conditional update, but request omitted precondition |
| `200 OK` | Server → client | Read or update succeeded, usually returning the new representation |
| `404 Not Found` | Server → client | Document does not exist within the caller's permitted scope |

### Strong ETag vs. Weak ETag

```http
ETag: "v7"
ETag: W/"v7"
```

- `"v7"` is a **strong ETag**. Two equal strong validators must represent identical representation bytes at the granularity required for strong comparison.
- `W/"v7"` is a **weak ETag**. It suits semantic equivalence checks for reading/caching, but **does not satisfy** strong comparison for `If-Match`.
- For `If-None-Match` on `GET`, HTTP uses **weak comparison**: `If-None-Match: W/"v7"` can match strong ETag `"v7"`.
- For `If-Match`, HTTP uses **strong comparison**: `If-Match: W/"v7"` must not allow writes when the server returns `ETag: "v7"`.
- `If-Match: *` only checks whether a representation exists, not whether it changed since the last read. Because this exercise's goal is **preventing lost updates**, the practice endpoint requires a specific validator and rejects wildcards per API policy.

A strong ETag formatted as `"v7"` is valid only when **every change that could alter the representation bytes** increments `version` and JSON serialization is deterministic for a given version. If responses vary by language, media type, reader role, or serialization settings not reflected in `version`, using `"v7"` alone can be an invalid validator. In such cases, derive the ETag from a hash of the concrete representation, or distinguish variants and update versions accordingly. Never use `System.currentTimeMillis()` on `GET`, as every read would produce a new ETag and break revalidation.

### Which Status Code When?

| Request | Condition | Result |
| --- | --- | --- |
| `GET` without `If-None-Match` | Document exists | `200` + body + `ETag` |
| `GET` with current `If-None-Match` | Document unchanged | `304` + ETag/cache headers; **no body** |
| `GET` with stale ETag | Document changed | `200` + new body + new ETag |
| `PUT` with current `If-Match` | Update succeeds | `200` + new body + new ETag |
| `PUT` with stale ETag or non-matching weak tag | Precondition failed | `412`, data unchanged |
| `PUT` missing `If-Match` | Policy mandates precondition | `428`, data unchanged |
| `PUT` with `If-Match: *` | Endpoint requires specific version tag | `400` per exercise policy |
| `GET/PUT` document not found | After authentication and access checks | `404` per existence-concealment policy |

**Never use `304` to report a write failure.** `304` applies only to conditional `GET` or `HEAD` when conditions match; when an update precondition fails, use `412`. `409 Conflict` suits other types of business conflicts, whereas `412` specifically signals an `If-Match` failure. `428` is useful for requiring all clients to send update preconditions.

## 4. Designing the API Contract Before Coding

Resources used in the exercise:

```text
GET /v1/documents/{documentId}
PUT /v1/documents/{documentId}
```

JSON representation:

```json
{
  "id": 42,
  "title": "Thiết kế API",
  "body": "Bản nháp số một"
}
```

Internal `version` is stored in the database; the client receives it as an ETag in the HTTP header. Do not require clients to guess or increment versions. The update request replaces all editable fields:

```json
{
  "title": "Thiết kế REST API",
  "body": "Nội dung đã cập nhật"
}
```

### Standard HTTP Flow

**First read:**

```http
GET /v1/documents/42 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v7"
Cache-Control: private, no-cache

{"id":42,"title":"Thiết kế API","body":"Bản nháp số một"}
```

**Re-read with no changes:**

```http
GET /v1/documents/42 HTTP/1.1
Authorization: Bearer <token>
If-None-Match: "v7"

HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: private, no-cache
```

A `304` response **has no response body**. The client may reuse the cached representation matching that ETag per HTTP caching rules. If the client no longer holds the cached body, it must send an unconditional `GET` to retrieve the full data.

**An updates successfully:**

```http
PUT /v1/documents/42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "v7"
Content-Type: application/json

{"title":"REST API có điều kiện","body":"Nội dung của An"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v8"
Cache-Control: private, no-cache

{"id":42,"title":"REST API có điều kiện","body":"Nội dung của An"}
```

**Binh attempts to update from the stale copy:**

```http
PUT /v1/documents/42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "v7"
Content-Type: application/json

{"title":"Tài liệu do Bình sửa","body":"Nội dung của Bình"}

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Failed","status":412,
 "detail":"Tài liệu đã thay đổi. Hãy tải phiên bản mới rồi thử lại."}
```

In real responses, headers and error bodies may be produced by Spring's `ProblemDetail` or a unified handler. Keep HTTP statuses and error codes consistent with OpenAPI. Never overwrite data automatically even if the client's `PUT` is structurally valid.

## 5. Practice Roadmap

Create a Spring Boot 3.x application (Java 17+) and add:

- `spring-boot-starter-web`: REST controllers, HTTP and JSON handling.
- `spring-boot-starter-validation`: validating `title` and `body`.
- `spring-boot-starter-jdbc` and `org.postgresql:postgresql` driver: explicit SQL access to PostgreSQL.
- `spring-boot-starter-security` with `spring-boot-starter-oauth2-resource-server`: bearer JWT authentication, extracting tenant from a verified token.
- `spring-boot-starter-test` and `spring-security-test`: MockMvc, assertions, and mock JWTs for testing.
- An isolated test PostgreSQL instance—use Testcontainers to verify transactions and atomic updates against the real database engine.

The examples assume the app verifies a valid JWT, partitions all documents by `tenant_id`, and receives a `tenant_id` claim issued by a trusted identity provider. If your project uses sessions, per-user authorization, or another multi-tenancy model, adjust how tenant is resolved while **keeping the query conditions and access checks**. Never read `tenantId` from a self-declared caller header.

The practice steps will sequentially build the schema, a CAS-based repository, a controller handling conditional HTTP requests, OpenAPI, manual test requests, and concurrency tests.

## 6. Creating the Versioned Resource Table

Illustrative PostgreSQL schema:

```sql
CREATE TABLE documents (
    id          bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id   text        NOT NULL,
    title       text        NOT NULL,
    body        text        NOT NULL,
    version     bigint      NOT NULL DEFAULT 1 CHECK (version > 0),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX documents_by_tenant
    ON documents (tenant_id, id);

INSERT INTO documents (id, tenant_id, title, body, version)
VALUES (42, 'tenant-demo', 'Thiết kế API', 'Bản nháp số một', 7);
```

In this simple table, `id` is the global primary key; `tenant_id` is still included in every `SELECT/UPDATE` to prevent cross-tenant reads/writes. The secondary index illustrates tenant-scoped lookup, though depending on workload it may be redundant with the primary key; inspect query plans before deploying to production. When writing real migrations, never include demo `INSERT` statements in production environments.

The `version` column has three key requirements:

1. Every modification to any field affecting the published representation must increment `version` **within the same write/transaction**.
2. **All write paths** (REST, batch jobs, admin tools, event consumers) must obey the version-increment rule; if one path skips it, ETags become unreliable.
3. The version serves as a database-level concurrency predicate, not merely decorative JSON metadata.

Unsafe approach:

```sql
-- Two requests can both read version 7 and both write.
SELECT version FROM documents WHERE id = 42;

UPDATE documents
SET title = :title, body = :body
WHERE id = 42;
```

Correct approach—**atomic compare-and-update in one statement**:

```sql
UPDATE documents
SET title = :title,
    body = :body,
    version = version + 1,
    updated_at = now()
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
RETURNING id, title, body, version;
```

If **one row** is returned, the version precondition matched and this update won. If **zero rows** are returned, the document was modified, deleted, or does not exist in scope. The server must decide between `404` and `412` based on state and response policy, and **must never retry an unconditional UPDATE**.

### Why Does SQL CAS Prevent Race Conditions?

```mermaid
sequenceDiagram
    participant A as An's PUT
    participant B as Binh's PUT
    participant DB as PostgreSQL (v7)
    A->>DB: UPDATE ... WHERE version=7
    B->>DB: UPDATE ... WHERE version=7
    Note over DB: PostgreSQL serializes updates on the same row
    DB-->>A: 1 row, version=8
    DB-->>B: 0 rows (precondition no longer holds)
    A-->>A: 200 + ETag "v8"
    B-->>B: 412, nothing written
```

Under PostgreSQL's default `READ COMMITTED` isolation, when two `UPDATE`s target the same row, the second transaction waits for the row lock and re-evaluates its predicate against the updated row version. Thus only one request expecting version `7` can advance the row to `8`. With stricter isolation levels, handle serialization failures properly; never drop `version = :expected_version` when retrying a transaction.

Never use `SELECT version` followed by `if (version == expected) UPDATE WHERE id = ?`: the gap between checking and writing allows two requests to pass the check simultaneously.

## 7. Repository Using JDBC and PostgreSQL RETURNING

The following Java code implements the data access core using Spring JDBC's `NamedParameterJdbcTemplate`. Placing the classes in the same package exposes `DocumentRow` to the controller.

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

record DocumentRow(long id, String title, String body, long version) {}

@Repository
class DocumentRepository {
    private final NamedParameterJdbcTemplate jdbc;

    DocumentRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static final RowMapper<DocumentRow> DOC_MAPPER = (rs, n) ->
        new DocumentRow(
            rs.getLong("id"),
            rs.getString("title"),
            rs.getString("body"),
            rs.getLong("version")
        );

    Optional<DocumentRow> find(String tenant, long id) {
        List<DocumentRow> rows = jdbc.query(
            """
            SELECT id, title, body, version
            FROM documents
            WHERE tenant_id = :tenant AND id = :id
            """,
            Map.of("tenant", tenant, "id", id),
            DOC_MAPPER
        );
        return rows.stream().findFirst();
    }

    Optional<DocumentRow> replaceIfVersion(
        String tenant,
        long id,
        long expectedVersion,
        String title,
        String body
    ) {
        var params = new MapSqlParameterSource()
            .addValue("tenant", tenant)
            .addValue("id", id)
            .addValue("expected", expectedVersion)
            .addValue("title", title)
            .addValue("body", body);

        List<DocumentRow> rows = jdbc.query(
            """
            UPDATE documents
               SET title = :title,
                   body = :body,
                   version = version + 1,
                   updated_at = now()
             WHERE tenant_id = :tenant
               AND id = :id
               AND version = :expected
             RETURNING id, title, body, version
            """,
            params,
            DOC_MAPPER
        );
        return rows.stream().findFirst();
    }
}
```

`RETURNING` lets you construct the response and ETag from the **exact row just updated**. If you instead run `UPDATE` followed by a separate `SELECT`, another writer could update the row in between, causing the response to reflect someone else's write rather than the current request.

This example updates a single row in one PostgreSQL statement, making the CAS itself atomic. If updating a document also requires writing an audit log or outbox record in the same database, wrap them in **one service transaction** (`@Transactional`) and emit events only when CAS succeeds; writing events outside the transaction can produce stray events on failures or retries. CAS protects this resource, and does not replace idempotency for external operations like payments.

## 8. Controller Handling ETag, 304, 412, and 428

Spring MVC supports read condition checking via `WebRequest.checkNotModified(etag)`. This handles HTTP rules like ETag lists and weak comparison better than naive `If-None-Match` string equality.

For `PUT`, the example reads validators with `HttpHeaders.getIfMatch()`, checks for a strong ETag matching the current version, and calls SQL CAS. Here, `If-Match: *` is rejected by the **endpoint's custom rule** because it does not prevent lost updates; HTTP in general permits wildcards as existence checks.

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/v1/documents")
class DocumentController {
    private final DocumentRepository documents;

    DocumentController(DocumentRepository documents) {
        this.documents = documents;
    }

    public record DocumentView(long id, String title, String body) {}

    public record ReplaceDocument(
        @NotBlank String title,
        @NotBlank String body
    ) {}

    private static String etag(long version) {
        return "\"v" + version + "\"";
    }

    private static DocumentView toView(DocumentRow row) {
        return new DocumentView(row.id(), row.title(), row.body());
    }

    private static String tenantId(Jwt jwt) {
        if (jwt == null || jwt.getClaimAsString("tenant_id") == null) {
            throw new AccessDeniedException("Missing valid tenant");
        }
        return jwt.getClaimAsString("tenant_id");
    }

    @GetMapping("/{id}")
    ResponseEntity<DocumentView> get(
        @PathVariable long id,
        @AuthenticationPrincipal Jwt jwt,
        WebRequest request
    ) {
        DocumentRow row = documents.find(tenantId(jwt), id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            ));

        String currentTag = etag(row.version());
        CacheControl policy = CacheControl.noCache().cachePrivate();

        // Spring handles If-None-Match for GET/HEAD.
        if (request.checkNotModified(currentTag)) {
            return ResponseEntity
                .status(HttpStatus.NOT_MODIFIED)
                .eTag(currentTag)
                .cacheControl(policy)
                .build();  // 304 has NO body
        }

        return ResponseEntity.ok()
            .eTag(currentTag)
            .cacheControl(policy)
            .body(toView(row));
    }

    @PutMapping("/{id}")
    ResponseEntity<DocumentView> replace(
        @PathVariable long id,
        @AuthenticationPrincipal Jwt jwt,
        @RequestHeader HttpHeaders headers,
        @Valid @RequestBody ReplaceDocument request
    ) {
        if (!headers.containsKey(HttpHeaders.IF_MATCH)) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED,
                "If-Match is required to update"
            );
        }

        List<String> tags = headers.getIfMatch();
        if (tags.isEmpty() || tags.contains("*")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "At least one specific ETag is required, not *"
            );
        }

        String tenant = tenantId(jwt);
        DocumentRow current = documents.find(tenant, id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            ));

        // Exact string match: weak ETag W/"v7" does not match "v7".
        String currentTag = etag(current.version());
        if (tags.stream().noneMatch(currentTag::equals)) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED,
                "Document has changed"
            );
        }

        // Database CAS handles races occurring AFTER the read above.
        DocumentRow updated = documents.replaceIfVersion(
            tenant, id, current.version(), request.title(), request.body()
        ).orElseThrow(() -> new ResponseStatusException(
            HttpStatus.PRECONDITION_FAILED,
            "Document was just modified or deleted"
        ));

        return ResponseEntity.ok()
            .eTag(etag(updated.version()))
            .cacheControl(CacheControl.noCache().cachePrivate())
            .body(toView(updated));
    }
}
```

This snippet illustrates an API with deterministic JSON per `version` using standard imports. In a real application, move update logic to a service, configure standardized `ProblemDetail` with stable error codes, enforce request size limits, auditing, appropriate scopes/roles, and JWT resource server configuration. Verify `HttpHeaders.getIfMatch()` against multiple validators and malformed headers for your Spring version. The practice API accepts one or more specific ETags, excluding wildcards.

### Why Is CAS Still Necessary After Checking `If-Match`?

Here is a common mistake:

```java
DocumentRow current = documents.find(tenant, id).orElseThrow();
if (etag(current.version()).equals(ifMatch)) {
    documents.updateWithoutVersionCheck(tenant, id, body);  // WRONG
}
```

Two requests can both read `version=7`, both pass the `if`, and both write data. `If-Match` is an **HTTP-layer condition**, while CAS turns that condition into an **atomic storage-layer constraint**. Both are required to eliminate lost updates across threads and pods.

### Security and Caching Notes

The example returns `Cache-Control: private, no-cache` so browsers may cache the representation privately while being forced to revalidate before reuse. `no-cache` does **not** mean "do not store"; if data is too sensitive to cache at all, choose `no-store` and accept losing `304` cache savings. Never use `public` for private content without safe cache partitioning.

Always authenticate and authorize before returning `200` or `304`: a `304` response can still leak the existence or validity of a resource. If representations vary by `Accept-Language` or `Accept`, include appropriate `Vary` headers and make ETags unique per representation variant. Never treat `Authorization`, cookies, or unverified tokens as trusted tenant selectors.

## 9. Declaring the OpenAPI Contract

The trimmed specification below focuses on ETag-related requests/responses. When merging into a full OpenAPI file, add `openapi`, `info`, `servers`, security schemes, and Problem Details schemas per project conventions.

```yaml
paths:
  /v1/documents/{documentId}:
    parameters:
      - name: documentId
        in: path
        required: true
        schema:
          type: integer
          format: int64
    get:
      operationId: getDocument
      summary: Read document, supporting cache revalidation
      parameters:
        - name: If-None-Match
          in: header
          required: false
          schema:
            type: string
          description: ETag of cached copy; accepts weak comparison
      responses:
        '200':
          description: Returns current representation
          headers:
            ETag:
              description: Strong ETag of the representation
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Document'
        '304':
          description: Representation unchanged; no body
          headers:
            ETag:
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '404':
          description: Document not found
    put:
      operationId: replaceDocument
      summary: Replace content if ETag has not changed
      parameters:
        - name: If-Match
          in: header
          required: true
          description: >-
            Send strong ETag from GET. If the document has changed,
            it will not be updated. API does not accept wildcard *.
          schema:
            type: string
            example: '"v7"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [title, body]
              properties:
                title:
                  type: string
                  minLength: 1
                body:
                  type: string
                  minLength: 1
      responses:
        '200':
          description: Updated; returns new representation and ETag
          headers:
            ETag:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Document'
        '400':
          description: Invalid header/input or wildcard used
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden to update
        '404':
          description: Document not found
        '412':
          description: If-Match mismatch; data not overwritten
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '428':
          description: If-Match is required to update
components:
  schemas:
    Document:
      type: object
      required: [id, title, body]
      properties:
        id: { type: integer, format: int64 }
        title: { type: string }
        body: { type: string }
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
```

In production, document validation error schemas, security rules, API versioning, rate limits, full examples, and invalid-tag handling policies. Examples for `200`, `304`, and `412` must match real responses; run contract tests in CI to detect drift between code and OpenAPI.

## 10. Self-Testing Over HTTP

Below are illustrative `curl` commands in a Bash shell. You need the API running on `localhost:8080`, the database seeded with document `42` under `tenant-demo`, and a valid bearer token authorized for that document.

```bash
# TOKEN must be pre-configured in your test environment.
# Never put real tokens in documentation or commits.
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  http://localhost:8080/v1/documents/42
```

The first response is `200`, with `ETag: "v7"` and the body. Next:

```bash
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  -H 'If-None-Match: "v7"' \
  http://localhost:8080/v1/documents/42
```

Expect `304`, validator/cache headers, and **no body**.

Save an update:

```bash
curl -i -X PUT \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H 'If-Match: "v7"' \
  --data '{"title":"REST API có điều kiện","body":"Nội dung của An"}' \
  http://localhost:8080/v1/documents/42
```

Expect `200` + `ETag: "v8"`. Repeating `PUT` with `"v7"`:

```bash
curl -i -X PUT \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H 'If-Match: "v7"' \
  --data '{"title":"Tài liệu do Bình sửa","body":"Nội dung của Bình"}' \
  http://localhost:8080/v1/documents/42
```

Expect `412`. Then `GET` to confirm the database still holds **An's content** and the new ETag is `"v8"`.

Try additional scenarios:

- Send `GET` with `If-None-Match: "v1"` → `200` + current document.
- Send `GET` with `If-None-Match: W/"v8"` → `304` via weak comparison.
- Send `PUT` without `If-Match` → `428`, no update.
- Send `PUT` with `If-Match: W/"v8"` → `412` because a weak ETag cannot satisfy strong comparison.
- Send `PUT` with `If-Match: *` → `400` per this exercise endpoint's specific policy.
- Send `GET` for a document outside the authenticated tenant → `404`; never reveal the other tenant's body or ETag.

These commands assume starting from the `v7` fixture. If re-running after updates, use the current ETag instead of hardcoding `"v7"`.

## 11. Integration Testing with Spring MockMvc

In tests, seed deterministic document fixtures and invoke the real HTTP layer to check statuses, headers, bodies, and database state. With Spring Security Test, you can synthesize test JWTs using `jwt()` without real tokens.

An example combining the core cases (standard JUnit 5, Spring MockMvc, JDBC, and AssertJ imports omitted to focus on the problem):

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentConditionalRequestIT {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private RequestPostProcessor actor() {
        return jwt().jwt(token ->
            token.claim("tenant_id", "tenant-demo")
        );
    }

    @BeforeEach
    void seed() {
        jdbc.update("DELETE FROM documents WHERE id = ?", 42L);
        jdbc.update(
            """
            INSERT INTO documents(id, tenant_id, title, body, version)
            VALUES (42, 'tenant-demo', 'Thiết kế API',
                    'Bản nháp số một', 7)
            """
        );
    }

    @Test
    void getWithCurrentEtagReturns304WithoutBody() throws Exception {
        mvc.perform(get("/v1/documents/42").with(actor())
                .header("If-None-Match", "\"v7\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string("ETag", "\"v7\""))
            .andExpect(content().string(""));
    }

    @Test
    void staleIfMatchCannotOverwriteNewVersion() throws Exception {
        String payloadA = """
            {"title":"Bản của An","body":"Nội dung A"}
            """;
        String payloadB = """
            {"title":"Bản của Bình","body":"Nội dung B"}
            """;

        mvc.perform(put("/v1/documents/42").with(actor())
                .header("If-Match", "\"v7\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content(payloadA))
            .andExpect(status().isOk())
            .andExpect(header().string("ETag", "\"v8\""));

        mvc.perform(put("/v1/documents/42").with(actor())
                .header("If-Match", "\"v7\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content(payloadB))
            .andExpect(status().isPreconditionFailed());

        String currentTitle = jdbc.queryForObject(
            "SELECT title FROM documents WHERE id = 42",
            String.class
        );
        Long currentVersion = jdbc.queryForObject(
            "SELECT version FROM documents WHERE id = 42",
            Long.class
        );

        assertThat(currentTitle).isEqualTo("Bản của An");
        assertThat(currentVersion).isEqualTo(8L);
    }

    @Test
    void missingIfMatchReturns428() throws Exception {
        mvc.perform(put("/v1/documents/42").with(actor())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"title":"Bản bất kỳ","body":"Nội dung"}
                    """))
            .andExpect(status().isPreconditionRequired());

        Long version = jdbc.queryForObject(
            "SELECT version FROM documents WHERE id = 42", Long.class
        );
        assertThat(version).isEqualTo(7L);
    }
}
```

To run this example, include static imports for `MockMvcRequestBuilders`, `MockMvcResultMatchers`, `SecurityMockMvcRequestPostProcessors.jwt`, and `Assertions.assertThat`, along with the `spring-security-test` dependency. If your application uses filters checking additional roles/scopes, configure the test JWT with matching authorities. This fixture targets an isolated test database; do not put `@Transactional` on the whole test class if you want to verify commits and contention across separate connections.

### Mandatory Test: Two Concurrent PUTs

The sequential test above is useful but insufficient to catch *check-then-act* bugs. Launch two tasks that both send `PUT` with `If-Match: "v7"` to document `42`, using a `CountDownLatch` so they start nearly together. Expectations:

- Exactly **one** request returns `200` with ETag `"v8"`.
- The other request returns `412`.
- `SELECT version FROM documents WHERE id=42` returns `8`.
- `title/body` matches **one** winning request's content, not a mix of both.
- Logs contain no second successful update event.
- Repeat the test multiple times; test on real PostgreSQL via Testcontainers rather than relying solely on H2, as locking/isolation semantics differ.

Concurrency test pseudocode:

```java
var start = new CountDownLatch(1);
var pool = Executors.newFixedThreadPool(2);

Callable<Integer> writerA = () -> {
    start.await();
    return performPutWithEtagAndPayload("\"v7\"", payloadA);
};
Callable<Integer> writerB = () -> {
    start.await();
    return performPutWithEtagAndPayload("\"v7\"", payloadB);
};

Future<Integer> a = pool.submit(writerA);
Future<Integer> b = pool.submit(writerB);
start.countDown();

List<Integer> statuses = List.of(a.get(), b.get());
assertThat(statuses).containsExactlyInAnyOrder(200, 412);
assertThat(readVersionFromDb()).isEqualTo(8L);
pool.shutdown();
```

In this pseudocode, `performPutWithEtagAndPayload` and `readVersionFromDb` are helpers you implement in the test. Set timeouts on `Future.get(...)`, shut down the executor in `finally` (or try-with-resources where your Java version supports it), and isolate fixtures per test to avoid data collisions. To verify across multiple instances, point two clients at two pods connected to the same PostgreSQL database with the same expected version.

## 12. Common Implementation Bugs

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `GET` always returns `200` | Random ETag generated per response or server ignores `If-None-Match` | Emit stable validators; handle conditional GET |
| `304` still returns JSON body | Controller builds response improperly | Use `ResponseEntity.status(304).build()`, attach no body |
| `304` yet browser shows wrong cached copy | Identical ETag across distinct representations, missing `Vary`, or wrong shared cache | Bind validator to representation and variants |
| Binh overwrites An despite `If-Match` | Version checked in Java then updated only by id | Use `WHERE version = :expected` and check affected rows |
| Both writers get `200` | Version column not atomically incremented, alternative write path, or DB constraint bypassed | Audit SQL CAS, transactions, and all write paths |
| `PUT` without `If-Match` still succeeds | Endpoint omitted `428` policy | Add precondition guard and contract test |
| Client sends `W/"v7"` to update | Using weak ETag on writes | Server must enforce strong comparison; client uses strong ETag from GET |
| Update succeeds yet returns old ETag | Response built from row read before UPDATE | Use `UPDATE ... RETURNING` or committed post-update state |
| `304` for a user who lost access | Cache/conditional check runs before authorization | Authenticate and authorize before evaluating conditions |
| ETag unchanged when background job edits document | Job forgot to increment version | Route all mutations through versioning rules |
| Wrong `If-Match` returns `409` | Confusing business conflict with HTTP precondition | Return `412` when `If-Match` fails |
| `If-Match: *` used to bypass lost-update protection | Wildcard checks existence only | Define API to require specific tags; test and document the rule |

When debugging incidents, log `requestId`, `tenantRef`, `documentId`, `method`, `ifMatch`/`ifNoneMatch` (filtered per security policy), `currentVersion`, `updatedRows`, and `responseStatus`. Avoid logging sensitive document contents and bearer tokens.

## 13. Extensions: Caching, Versioning, and Business Changes

### What If the Document Is Served in Multiple Formats?

One resource may support `application/json`, `text/html`, or multiple languages. A strong ETag must identify the specific representation. If deriving ETag from `version`, ensure each variant has a distinct validator whenever bytes differ—for example, appending a variant identifier or hashing the serialized output bytes. Set `Vary: Accept` and `Vary: Accept-Language` when performing content negotiation. Caches must never reuse another variant's body merely because the version matches.

### What If the Document Is Edited via PATCH?

`PATCH` also needs lost-update protection whenever operations depend on prior state. The client sends `If-Match` and the server applies conditional updates using the same CAS principle. Replacing whole content via `PUT` or patching partially via `PATCH` does not remove the need for version verification.

### What If Users Need to Resolve Conflicts Manually?

After `412`, the UI can:

1. Preserve Binh's local edited draft.
2. Send `GET` to fetch the latest representation and ETag.
3. Display a diff among Binh's starting copy, Binh's edits, and the server's current version.
4. Let Binh merge manually and send a new `PUT` with the fresh ETag from `GET`.
5. If someone else updates while Binh is merging, `412` can happen again. Never silently loop to grab the latest ETag and overwrite blindly without asking the user.

### What If Updates Also Emit Events?

Suppose editing a document also sends `DocumentUpdated` over a broker. Enqueue the outbox event **only after CAS succeeds**, in the same transaction as the update. If CAS affects 0 rows, emit no "update succeeded" event. Consumers need their own idempotency for message retries. `If-Match` protects one resource's version; it does not resolve side effects in other systems.

### What About Adding `Last-Modified` and `If-Unmodified-Since`?

That is a time-based conditional option. Timestamps suffer from resolution limits and clock skew; two updates close together may fall in the same time unit, making the condition imprecise. In exercises focused on catching concurrent updates, **strong ETag + version CAS** is the more direct choice.

## 14. Practice Evaluation Checklist

| Item | Passing criteria | Suggested points |
| --- | --- | ---: |
| HTTP GET | `200` with body, strong ETag, and cache policy | 10 |
| Conditional GET | Matching `If-None-Match` → `304` no body; stale → `200` | 15 |
| Conditional PUT | Current `If-Match` → `200` + new ETag | 15 |
| Prevent lost updates | Stale ETag → `412`, DB retains newer version | 20 |
| Enforce missing precondition | Missing `If-Match` → `428`, no write | 10 |
| Atomic concurrency | Two writers with same ETag: only one succeeds | 15 |
| OpenAPI & tests | Status/headers/schema synced, branch tests present | 10 |
| Data security | Tenant/auth checked before revalidation and update | 5 |
| **Total** | | **100** |

A full-credit submission must explain **why the SQL CAS statement determines the outcome under concurrency**, and prove it with a test. Controller code that merely reads `If-Match` or checks an `if` in Java fails the concurrency criterion.

## 15. Self-Check Questions

1. Why does `GET` return `304` without a response body? Where does the client get the content to display?
2. What is the core difference between `If-None-Match` and `If-Match`?
3. Given server ETag `"v7"`, why can `If-None-Match: W/"v7"` match on GET while `If-Match: W/"v7"` fails to protect PUT?
4. If two threads both read `version=7` and both run `UPDATE WHERE id=42`, what happens?
5. Why does `UPDATE ... WHERE id=:id AND version=:expected RETURNING ...` resolve the race?
6. Why should an endpoint distinguish `412` from `428`?
7. When a client receives `412`, why shouldn't it automatically resubmit the data with the new ETag without merging changes?
8. If the server localizes JSON by language while generating ETags solely from document version, what risk arises?
9. If a batch job bypasses the rule to increment `version`, what happens to cache revalidation and optimistic locking?
10. Why run concurrency tests against real PostgreSQL rather than only running two sequential PUTs?

**Practice takeaway:** `ETag + If-None-Match + 304` saves body transfers when re-reading unchanged resources; `ETag + If-Match + 412` signals when a client attempts to write based on a stale version; **SQL CAS with version in the UPDATE predicate** turns the HTTP contract into an atomic database guarantee. Combining them with `428`, OpenAPI, authentication/authorization, and concurrency tests lets REST APIs detect conflicts and avoid silently losing user updates.
