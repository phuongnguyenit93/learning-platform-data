# Roadmap to Design, Implement, and Verify a Complete API

A complete API for a business scope is more than just running endpoints. Callers need to know what to send, what success means, how errors are expressed, and whether retrying is safe. Operators need to deploy, observe, and recover the service. The development team needs evidence that actual behavior matches the published contract.

This lesson belongs to the **Overview** chapter of the **INTEGRATION_API_REST** module. The roadmap below connects design around resources, URIs, HTTP methods and status codes with data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing. Implementation examples target Java/Spring or equivalent technology; milestones do not depend on a specific framework version.

The goal is knowing **what to do, what artifacts to produce, and what evidence justifies moving forward**. This is a practical roadmap; HTTP snippets illustrate the contract, while internal processing is described at design level.

## 1. Lock down scope and define "complete"

We are building a library book catalog management API:

- Readers can view the public book list and book details.
- Authenticated users with the `CATALOG_EDITOR` role can add, edit, and delete books.
- Each book has a server-assigned identifier, a book code `code`, a `title`, and an `author`.
- `code` must not duplicate an existing book and cannot be edited after creation.
- When editing or deleting, editors must supply the version they read to prevent overwriting someone else's changes.
- Book creation has duplicate-creation protection when a client resends the same request due to a lost response.

The example does not manage physical copies, loans, borrowers, reservations, or fines. A book in the catalog is not synonymous with a physical copy available for borrowing.

Lock down additional verifiable conventions:

| Item | Decision for the example API |
| --- | --- |
| Exchange format | JSON, transmitted over HTTPS |
| Book code | 3–32 character string, containing only `A-Z`, `0-9`, `-`; reject inputs not matching the pattern |
| Book title | Non-whitespace-only string, maximum 200 characters |
| Author | Non-whitespace-only string, maximum 120 characters |
| Pagination | Paginated by `page` and `size`, with stable ordering |
| Cacheable public data | Book details may be stale up to 60 seconds per chosen cache policy |
| Data needing exact updates | Edits/deletes verify current version on the server |
| Errors | Semantically accurate HTTP status, body with stable error code and request correlation ID |

Character limits must be specified consistently across validation, persistence, and tests, especially for Unicode. Do not let one layer measure length in bytes while another measures character count unintentionally.

"Complete" here means finishing the agreed scope with its contract, implementation, tests, and operational guide. It does not mean adding every feature of a real-world library system.

**Milestone artifact:** list of actors, business rules, exclusions, and acceptance criteria. If it is not yet clear whether books are public, do not decide caching or authorization by habit.

## 2. Design resources, URIs, and HTTP semantics

The central resource is `Book`, identified by its URI. API structure derives from how users interact with resources, not directly from table names or Java method names.

| Need | Operation | Success outcome | Permission |
| --- | --- | --- | --- |
| View list | `GET /books` | `200 OK`, paginated list | Public |
| View single book | `GET /books/{bookId}` | `200 OK`, book representation | Public |
| Add book | `POST /books` | `201 Created`, `Location`, new book representation | `CATALOG_EDITOR` |
| Edit title or author | `PATCH /books/{bookId}` | `200 OK`, updated representation | `CATALOG_EDITOR`, version precondition |
| Delete book | `DELETE /books/{bookId}` | `204 No Content`, empty body | `CATALOG_EDITOR`, version precondition |

Several decisions should be written down explicitly:

- `GET` is strictly for reading; never use it to add or delete books.
- `PATCH` in this example accepts JSON containing fields to modify. Omitted fields remain unchanged, `null` is rejected, and at least one editable field must be present. This is a custom update format defined by the contract, not JSON Patch or JSON Merge Patch.
- `id`, `code`, creation timestamp, and internal fields cannot be modified via `PATCH`.
- The first `DELETE` may return `204`, a subsequent one `404`; the delete effect remains idempotent. Idempotency does not require calls to return identical responses.
- `POST` has no idempotency guarantee under general HTTP semantics. Safe retrying in the example comes from a supplementary contract designed in a later milestone.

There is no need to create `/getAllBooks`, `/createBook`, or `/deleteBookById` just because internal methods bear those names. URIs identify resources; HTTP methods express operations in this contract.

**Milestone artifact:** table of operations, permissions, effects, and success codes. Every operation must explain which resource it reads or modifies.

## 3. Finalize representations and contracts before implementing

### 3.1. Separate accepted input from returned output

| Data group | Fields | Source of truth |
| --- | --- | --- |
| Create book | `code`, `title`, `author` | Client sends; server validates |
| Edit book | One or both of `title`, `author` | Client sends; server validates |
| Book representation | `id`, `code`, `title`, `author`, `createdAt`, `updatedAt` | Server returns per persisted state |
| Representation version | `ETag` header | Server generates; client treats as opaque value |

In this example, out-of-contract fields are rejected with a validation error. Do not bind input JSON directly onto an entity and implicitly allow clients to modify any entity property.

The book identifier is a server-assigned string. Clients must not parse meaning out of `b_42` or guess the next identifier. Returned timestamps include timezone info; the example uses UTC with suffix `Z`.

### 3.2. Draft a canonical request/response pair upfront

```http
POST /books HTTP/1.1
Host: library-api.example
Authorization: Bearer <access-token>
Idempotency-Key: 2f4d6c8e-1012-4356-9abc-1234567890ab
Content-Type: application/json
Accept: application/json

{
  "code": "JAVA-001",
  "title": "Introduction to Java",
  "author": "Nguyen An"
}
```

After data and deduplication records are committed consistently, a success response can be:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /books/b_42
ETag: "book-b_42-v1"
Cache-Control: no-store

{
  "id": "b_42",
  "code": "JAVA-001",
  "title": "Introduction to Java",
  "author": "Nguyen An",
  "createdAt": "2026-11-17T03:00:00Z",
  "updatedAt": "2026-11-17T03:00:00Z"
}
```

`201` confirms the resource was created; `Location` indicates the new resource URI. `Content-Type` describes the body being sent, while `Accept` in the request describes the representation type the client wishes to receive. Headers serve distinct roles and must not be replaced by a `success: true` field in JSON.

The token in the example is a placeholder. The idempotency key is illustrative data, not a login secret and not a substitute for permission checks.

### 3.3. Capture the contract in OpenAPI

The OpenAPI document must describe the agreed operations, including:

- Path parameters, query parameters, required headers, and media types.
- Schemas for creation, editing, representations, paginated results, and errors.
- Required fields, lengths, book code pattern, unknown-field policy, and `null` handling.
- Success responses, `Location`, `ETag`, and necessary error branches.
- Security schemes and security requirements per operation; public reads differ from protected writes.
- Valid examples and descriptions of rules like unique codes or handling duplicate idempotency keys.

OpenAPI does not automatically prove the database has a unique constraint or that the service checks permissions properly. You can use it to generate documentation or client tools, yet runtime behavior must still be verified.

**Milestone artifact:** a contract complete enough for someone else to build a sample client without reading server source code.

## 4. Implement one complete vertical slice before expanding

Instead of writing all controllers, then all services, and only then trying to save data, complete one small slice through all layers: an editor creates a valid book and a reader fetches it back. The first write path must include authentication, authorization, and validation; do not wait until project end to bolt protection onto an already exposed endpoint.

```mermaid
flowchart LR
    A[HTTP request] --> B[Authentication & authorization]
    B --> C[Read & validate DTO]
    C --> D[Business processing]
    D --> E[Transaction & persistence]
    E --> F[Format representation]
    F --> G[HTTP response]
```

The diagram depicts logical responsibilities. Exact execution order may vary by security mechanism and framework; not every operation requires authentication if the contract allows public reads.

In a Java/Spring application, responsibilities can be divided as follows:

| Component | Primary responsibility | Signs it is doing too much |
| --- | --- | --- |
| Security layer | Verify credentials, enforce permission policies | Trusting a role sent by client in body |
| Controller & request DTO | HTTP mapping, reading input, structural validation | Containing all SQL and business rules |
| Service | Orchestrate business logic, transaction boundaries, deduplication, version checks | Simply forwarding calls while rules scatter everywhere |
| Repository | Query and persist data | Deciding HTTP status codes returned to clients |
| Response DTO & error mapper | Keep output contract stable | Returning entities or stack traces directly |

This division of responsibilities is a helpful guideline, not a mandate to create a separate class for every row in the table. A small API still needs clear contracts and correct rules even with a leaner codebase layout.

At the end of the first slice, it must be observable that `POST` returns `201` with `Location`, and `GET` on that URI returns the exact newly created book. Do not report success merely because the controller received the body or because a save command was queued.

**Milestone artifact:** a working create–read slice in development with appropriate integration tests. Expand to listing, editing, and deleting only after understanding the data flow and error paths in this first slice.

## 5. Ensure data correctness under errors and concurrency

### 5.1. Storage constraints protect business rules

Pre-checking "does this book code already exist?" is useful for early feedback, yet insufficient to prevent two concurrent requests from creating the same code. Between checking and writing, another request could have created that book.

Therefore, combine:

- Validation and business checks in the application.
- Appropriate unique constraint in storage for `code`.
- Transactions covering changes that must succeed or fail together.
- Mapping recognized constraint violations to `409 Conflict`, avoiding leaking database error messages.

Do not map every database exception to "duplicate code." Dropped connections, out-of-space errors, and violations of other rules must be classified accurately.

### 5.2. Prevent lost updates with version preconditions

Suppose two users both read book `b_42` with ETag `"book-b_42-v1"`. The first edits the title, then the second edits the author based on stale data. If the system writes without checking versions, one update can silently overwrite the newly changed data.

The contract requires editors to send the ETag they read:

```http
PATCH /books/b_42 HTTP/1.1
Host: library-api.example
Authorization: Bearer <access-token>
If-Match: "book-b_42-v1"
Content-Type: application/json
Accept: application/json

{
  "title": "Practical Introduction to Java"
}
```

If the version still matches and the update succeeds, the response returns `200`, the new representation, and a new ETag, e.g., `"book-b_42-v2"`. If the version has changed, return `412 Precondition Failed`. If the required precondition is missing, this contract returns `428 Precondition Required`. For a nonexistent resource, return `404` per published policy.

Checking the version and writing the change must be bound together atomically, such as a version-conditional database update or suitable optimistic locking. Reading the version, comparing in memory, and running an unconditional update still leaves a race window.

Clients treat ETag as an opaque value and send back the exact value received; they do not increment version numbers themselves. The example uses strong ETags for `If-Match`; ETag generation must accurately reflect the representation and variants served by the server. Do not mark an ETag as weak and expect it to satisfy strong comparison in `If-Match`.

Upon receiving `412`, the client re-reads and lets the user resolve differences. Do not automatically fetch the new ETag and immediately overwrite just to make the next request succeed. `DELETE` also enforces version preconditions under this contract.

**Milestone artifact:** verified tests for duplicate codes, rollbacks, and two concurrent updates; only one change matching the same initial version is accepted.

## 6. Verify authentication, authorization, and errors

### 6.1. Write a permission matrix before writing check branches

| Actor | Read list/detail | Add/edit/delete |
| --- | --- | --- |
| Unauthenticated | Allowed | `401 Unauthorized` |
| Authenticated, missing `CATALOG_EDITOR` | Allowed | `403 Forbidden` |
| Authenticated, has `CATALOG_EDITOR` | Allowed | Allowed if remaining conditions are met |

Authentication answers "who is the caller"; authorization answers "what is that person allowed to do." Role names are obtained by the server from a trusted identity source per the chosen mechanism, never from a `role` field in the request body. Public endpoints also need clear handling policies for malformed credentials; never assume "public read" means ignoring invalid authentication credentials.

If using bearer tokens, `401` responses must include an appropriate `WWW-Authenticate` challenge. Do not merely decode token contents and trust them; verify tokens according to the corresponding security mechanism and configuration.

### 6.2. Standardize observable errors

| Scenario | Example HTTP status |
| --- | --- |
| Malformed JSON or unparseable pagination parameters | `400 Bad Request` |
| Request body uses an unsupported media type | `415 Unsupported Media Type` |
| Syntactically valid JSON violating schema or validation rules | `422 Unprocessable Content` |
| Not validly authenticated for a protected operation | `401 Unauthorized` |
| Authenticated but lacking permission | `403 Forbidden` |
| No book exists at the requested URI | `404 Not Found` |
| Duplicate book code or idempotency key reused with different payload | `409 Conflict` |
| Version precondition mismatch | `412 Precondition Failed` |
| Missing mandatory version precondition | `428 Precondition Required` |
| Unexpected error | `500 Internal Server Error` |

A custom API error body might look like:

```json
{
  "code": "BOOK_CODE_EXISTS",
  "message": "Book code is already in use.",
  "requestId": "req_81c2",
  "errors": [
    {
      "field": "code",
      "code": "DUPLICATE_VALUE"
    }
  ]
}
```

Return the body above with `409` and an appropriate no-cache policy. Clients use `code` to drive behavior, not by parsing prose in `message`. Never return `200` for all errors and ask clients to hunt for errors inside JSON.

The codes in the table belong to the example contract. If a framework defaults to another code for validation, configure mapping or intentionally adjust the contract and notify stakeholders. Avoid having docs say `422` while the program always returns `400` unnoticed.

**Milestone artifact:** tests covering both permitted and denied access, consistent error bodies, and no leaked stack traces, SQL statements, or tokens.

## 7. Complete data reading: pagination and caching

### 7.1. Lists must be bounded and ordered

Example request:

```http
GET /books?page=0&size=20 HTTP/1.1
Host: library-api.example
Accept: application/json
```

The contract selects `page` starting at 0, default `size` 20, maximum 100. Negative values, `size` equal to 0, exceeding the cap, or unparseable values all return `400`; do not silently coerce bad inputs into other values.

The response might be:

```json
{
  "items": [
    {
      "id": "b_42",
      "code": "JAVA-001",
      "title": "Introduction to Java",
      "author": "Nguyen An"
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": false
}
```

Books are sorted by `createdAt` descending with `id` descending as a tie-breaker. Sort direction and keys must be specified explicitly; a database is under no obligation to return a stable order when a query omits ordering.

`hasNext` indicates whether a next page exists, without implying the API counted every total record. An empty list returns `200` with `items: []`, not `404`.

Page-number pagination can still duplicate or skip records when data changes between two reads. Stable ordering does not turn multiple requests into a snapshot. If traversing large or rapidly changing datasets is required, cursor pagination can be chosen with corresponding consistency rules; do not silently switch mechanisms once clients depend on the old contract.

### 7.2. Caching based on business-acceptable staleness

Example enabling public caching for book details:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "book-b_42-v1"
```

The snippet only illustrates headers; an actual `200` response also includes the book representation body. The list endpoint in the example uses `Cache-Control: no-store` to keep the initial cache policy scope simple.

When a cached entry needs revalidation, the client can send `If-None-Match` with the received ETag. If the representation has not changed, the server returns `304 Not Modified` without a body, along with matching ETag and cache headers; if changed, it returns `200` with the new representation.

`If-None-Match` serves read/cache conditions here, whereas `If-Match` protects write operations in the earlier milestone. They do not substitute for one another.

After an edit or delete, cached detail entries may still serve stale data while still fresh under the published policy. Choosing `max-age=60` means the business accepts that lag; if immediate reflection everywhere is required, change the policy and add appropriate invalidation. Never assume a write response automatically purges caches for every related URI.

Use public caching policies only when the representation is genuinely public and caller-independent. If internal notes or account-specific data are ever added, revisit the representation, cache keys, and headers before releasing.

**Milestone artifact:** tests covering empty pages, page-size bounds, tie-breaker ordering on identical timestamps, `200`/`304`, and promised staleness bounds.

## 8. Design safe retries for creation

The problem to solve is when the server created the book yet the response was lost. A client timeout only means the client did not receive an outcome in time; it does not prove the database wrote nothing.

The `POST /books` contract in the example requires the `Idempotency-Key` header with these rules:

| Item | Decision |
| --- | --- |
| Key format | Non-empty string, maximum 128 characters; client generates a fresh low-collision key per creation intent |
| Missing or malformed key | `400` with appropriate application error code |
| Key scope | Authenticated actor, book-creation operation, and key value |
| Payload fingerprint | Generated from parsed and consistently canonicalized business payload |
| Same key, same payload, completed | Replay the recorded creation result without creating a new book |
| Same key, different payload | `409`, code `IDEMPOTENCY_KEY_REUSED` |
| Request with same key still in progress | Wait briefly; if still unresolved, return `409`, code `REQUEST_IN_PROGRESS`, optionally with `Retry-After` |
| Retention window for completed results | At least 24 hours from completion; replay not guaranteed beyond this window |

The client must resend **the same key and the same data intent** when retrying an uncertain request. Generating a new key per attempt causes the server to see distinct requests.

The fingerprint should not change solely due to differing JSON property order. Conversely, it must change when the submitted title or author genuinely differs under the chosen canonicalization rules. Do not include the access token in the fingerprint lest a token refresh accidentally turn the same request into a different payload.

On the server, simultaneously ensure:

1. Check authentication and permissions before returning any result, including replayed results.
2. Prevent two handlers with the same key from creating two books.
3. Persist the book and the replayable result record within the same appropriate consistency boundary. With a single database in this example, one transaction can cover both.
4. Store sufficient status, body, and required headers such as `Location` and `ETag` to replay the creation result.
5. Handle rollbacks, abandoned in-progress keys, and intentional cleanup of expired records.

Failed validation does not create a book and must not be recorded as a successful creation result. If the creation transaction rolls back, no record claiming completion may remain either.

A replayed result is the outcome of the original creation, not a fresh read of current state. If the book was edited later, the body or ETag in the replayed result may be older; clients read the resource URI when needing latest state. Deleting a resource after creation also must not allow silently recreating it using a still-valid key.

A unique book-code constraint and idempotency complement each other. The unique constraint prevents business-rule violations; the idempotency record lets the client recover the exact result of its prior request. Merely detecting "code already exists" does not prove it resulted from the same client's prior attempt.

**Milestone artifact:** tests simulating a lost response after commit, resending the same key returns the same creation result, and two concurrent requests do not create two resources.

## 9. Produce verification evidence across multiple boundaries

Do not evaluate an API solely from one successful call in an HTTP client tool. Each testing layer detects a different class of bugs.

| Test type | Primary question | High-value examples |
| --- | --- | --- |
| Business unit tests | Do rules hold across relevant inputs and states? | Disallow editing `code`, reject whitespace-only titles |
| Persistence integration tests | Do transactions, queries, and constraints work with the real database type? | Two duplicate code creations, rollbacks, concurrent updates |
| HTTP boundary tests | Do requests map to proper statuses, headers, and bodies? | `201` with `Location`, `204` without body, schema-compliant validation errors |
| Security tests | Does each actor have proper permissions per operation? | User lacking role cannot edit even when knowing the ID |
| Contract tests | Does implementation match OpenAPI and published conventions? | Required fields, response schemas, precondition headers |
| Journey tests | Do chained operations meet real usage flows? | Create, read, versioned edit, re-read, delete |
| Targeted load tests | Does the system meet agreed load and bounds? | Bounded lists, response times under concurrent readers |

Mocking repositories helps unit testing, yet does not prove real unique constraints or transactions work properly. If the test database differs in engine or configuration from production, note which behaviors remain unverified.

### 9.1. Minimum verification matrix for the example

| Scenario | Evidence required |
| --- | --- |
| Valid creation | `201`, valid URI, reading back matches data, single record only |
| Existing code | `409`, no extra resource created |
| Unknown field or rule violation | `422`, consistent error details, nothing persisted |
| Unauthenticated creation | `401` and appropriate challenge |
| Authenticated without write permission | `403`, no mutation |
| Empty list or page beyond data | `200`, `items: []`, accurate pagination info |
| Invalid pagination parameters | `400`, no unbounded query |
| Two updates using the same ETag | One succeeds, the other is rejected with `412` |
| Edit/delete missing `If-Match` | `428`, resource unchanged |
| Read with unchanged ETag | `304`, empty body, proper cache headers |
| Same creation key and same payload | Same creation result within validity window, no extra book |
| Same creation key with different payload | `409`, new payload not applied |
| Lost response after commit then retry | No duplicate book; recorded result returned |
| Failure mid-transaction across saves | No partial data or fake deduplication record |
| Successful deletion | `204`, empty body; direct origin read afterward returns `404` |

Reading from a fresh cache immediately after deletion may not yet return `404` under the agreed policy. Tests must distinguish direct origin reads from cached reads, rather than mistaking permitted cache behavior for a bug or overlooking an origin bug.

When testing concurrency, coordinate two tasks to actually contend on the same initial state using a synchronization barrier or equivalent mechanism. Running two sequential requests and calling it a concurrency test misses the exact races you need to catch.

Archive evidence as automated test results, sanitized request/response samples, and required environment conditions. A screenshot of a `200` response does not prove permission branches, rollbacks, or deduplication work.

**Milestone artifact:** key business criteria each have corresponding verification; unverified areas are explicitly noted to avoid misunderstandings about completeness.

## 10. Prepare for deployment and operations

An API must run outside its author's machine. Before handover, complete the items directly tied to how the service will run:

- **Configuration:** externalize database endpoints, authentication configuration, and secrets from source code; document required config variables and safe sample values.
- **Migrations:** create tables, indexes, unique constraints, and required data via versioned migrations; test upgrading from existing versions.
- **Limits:** cap request sizes, returned item counts, timeouts, and connection pools to match load targets.
- **Observability:** log request ID, operation, status, latency, and needed error codes; monitor storage errors, conflicts, and latency. Never log access tokens or secrets.
- **Health checks:** distinguish process liveness from readiness to serve traffic based on critical dependencies; avoid a health endpoint returning unconditional success.
- **Release:** include steps for verifying config, migrations, smoke tests, and handling a failing new version.
- **API consumer docs:** include OpenAPI, HTTP examples, how to obtain credentials in test environments, retry rules, caching, and operational contact info.

Do not assume rolling back to an older application version reverses every database migration. Release plans must consider backward/forward compatibility between code and data, especially for destructive or transformative migrations.

Load targets should be set with concrete numbers fitting the environment and real demand: request rate, read/write split, dataset size, and latency thresholds. Do not substitute an arbitrary goal like "always under 100 ms" for agreed requirements.

### 10.1. Keep the contract intact as the API evolves

Once consumers exist, renaming fields, changing types, adding required input fields, or altering pagination can break clients. Changes like tightening authorization, altering cache freshness, or shortening idempotency windows can also affect client behavior.

Every change must be reviewed against the published contract, compatibility tests, and migration plans. Do not assume every new output field is accepted by every client, especially clients using closed schemas. Choosing a versioning strategy must reflect how consumers use and upgrade the API.

**Milestone artifact:** a repeatable deployable release with operational runbooks and verification evidence in the target environment.

## 11. Use milestones to structure learning and practice

You do not need to build every mechanism simultaneously, provided the final contract stays clear and never advertises guarantees that do not exist yet. Practice can be split into the following increments:

| Increment | Main work | Gate to proceed |
| --- | --- | --- |
| A | Lock scope, resources, operations, schemas, and errors | Can explain success and failure behavior for every operation |
| B | Create–read with auth, write permissions, validation, and storage | End-to-end slice works; never returns success before commit |
| C | Listing, editing, deleting, unique constraints, and version checks | Reads are bounded; concurrent writes never lose updates |
| D | Caching, idempotency, and hard failure cases | Verified tests for cache, retries, rollbacks, and concurrent requests |
| E | Finalize contract, test suite, config, and trial release | Runtime behavior matches docs; ready for handover and operations |

If a stage temporarily lacks idempotency or caching, that version's documentation must reflect the current state accurately. Never write "supported" merely because a feature is planned.

Before considering the exercise done, walk through an end-to-end journey yourself: who may send the request, which resource is affected, which fields the server decides, when commit occurs, which status/headers/body the client receives, and what happens on duplicate requests or lost responses. Connecting those decisions to test evidence is the goal of this roadmap.
