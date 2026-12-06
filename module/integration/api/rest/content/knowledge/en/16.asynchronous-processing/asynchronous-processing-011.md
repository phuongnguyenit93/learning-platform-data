# Authorizing Access to Job Status and Results

> **Module:** `INTEGRATION_API_REST` — **Asynchronous Processing**. This lesson designs access control for a REST API that accepts background jobs, exposes status via an operation resource, and serves results upon completion. The focus is on authentication, tenant/owner authorization, securing download links, and testing with Java/Spring.

## 1. Why Does Asynchronous Processing Create Additional Authorization Surface?

Suppose a customer requests exporting all their invoices. The server cannot generate the file within a single request, so it returns `202 Accepted` and a tracking link:

~~~http
POST /v1/report-jobs HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-A>
Idempotency-Key: b9f4c6b1-1ff6-4c56-a5fb-7a765b491ad0
Content-Type: application/json

{"reportType":"INVOICES","month":"2026-10"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v1/operations/op_8f7c
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{
  "id":"op_8f7c",
  "status":"QUEUED",
  "links":{"self":"/v1/operations/op_8f7c"}
}
~~~

Suppose user B learns or guesses `op_8f7c` and calls `GET /v1/operations/op_8f7c`. If any valid token suffices to receive status, B can learn that A just exported invoices. If the result download endpoint only checks `status=SUCCEEDED` before serving the file, B can even steal A's financial data.

**Rule:** an operation ID is only an identifier, not an access grant. **Authentication** establishes who the caller is; **object-level authorization (BOLA/IDOR)** decides whether the caller may view the operation, download the result, or request cancelling **that specific operation**.

Three resources/actions must be protected independently:

| Action | Question to verify | Consequence if missing |
|---|---|---|
| `GET /operations/{id}` | May the caller view **progress and metadata** of this job? | Leaks job existence, status, filenames, processing errors |
| `GET /operations/{id}/result` | Is the caller still permitted to read **result data** at download time? | Unauthorized download of reports, personal data, or secrets |
| `POST /operations/{id}/cancellations` | May the caller **request stopping** this job? | Others can sabotage running jobs |

Never infer “able to view status implies able to download file” or “created the job implies permission to cancel forever.” Permissions can vary by role, tenant, time, and result type.

### Learning Objectives

After this lesson, learners can design an authorization model for operations/results/cancellations; handle `401/403/404/410`; distinguish creation-time permissions from read-time permissions; build a Java/Spring API enforcing tenant/owner checks in queries and policies; protect signed download URLs; and test cross-user access, cross-tenant access, permission changes, and data lifecycles.

## 2. Resource Model and Trust Boundaries

~~~mermaid
flowchart LR
    C["Caller: user / service"] -->|"JWT + scope"| API["REST API"]
    API --> P["Authorization policy\ncurrent user, tenant, ACL"]
    P --> O[("Operation store\nowner, tenant, state, resultKey")]
    API --> Q["Queue"]
    Q --> W["Worker identity\nleast privilege"]
    W --> O
    W --> S[("Private result storage")]
    API -->|"authorize then mint short-lived URL"| S
    C -->|"download with scoped URL"| S
~~~

A minimal operation record can contain:

~~~text
Operation
  publicId             = op_8f7c            # Random public ID, non-sequential
  tenantId             = tenant_7           # Security boundary
  ownerSubjectId       = user_A             # Initiating principal
  jobType              = INVOICE_EXPORT
  state                = QUEUED|RUNNING|SUCCEEDED|FAILED|CANCELLED
  progress             = 0..100             # If backend has reliable progress
  resultObjectKey      = opaque internal key, nullable
  createdAt, expiresAt = timestamps
  policyContext        = data classification / projectId / evaluated scope
~~~

**Never store a user's access token for the worker to reuse later.** Tokens can expire, be revoked, or carry overly broad privileges. Workers authenticate with a dedicated service identity, authorized only to read inputs and write outputs belonging to the assigned job with strict data-scope controls.

### 2.1. Who Owns the Job?

A policy for a multi-tenant application:

- **Owner:** the creator can view status within their tenant, provided their account remains valid.
- **Delegated reader:** someone granted explicit access via ACL or project permissions can view status; not automatically permitted to download every result.
- **Downloader:** must hold permission to read that specific data/report type **at download time**.
- **Canceller:** the owner or an appropriately authorized operator can request cancellation.
- **Worker:** uses a service identity to execute; does not inherit API permissions of arbitrary users.

Authorization is typically a function of caller, tenant, operation, action, and current state:

\[
allow = Policy(caller,\ tenant,\ operation,\ action,\ currentState,\ currentEntitlements)
\]

A `tenantId` parameter sent by the client in query/body **is not** a trusted source to widen access. The actual tenant must come from verified session claims or membership records.

### 2.2. Permissions at Creation Time vs. Result Read Time

Suppose A is allowed to export reports at 09:00, loses access at 09:05, and the job completes at 09:10. For sensitive data, **recheck ACL/tenant/data entitlements at view or download time**, rather than treating enqueue-time permission as permanent. Retaining creation-time permissions (*authorization snapshot*) should only be used when policy explicitly permits it, with time bounds and auditing. Authorization must cover the **entire result content**, not merely job metadata.

## 3. HTTP Contract for a Secure Lifecycle

### 3.1. Reading Status

~~~http
GET /v1/operations/op_8f7c HTTP/1.1
Authorization: Bearer <access-token-A>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{
  "id":"op_8f7c",
  "status":"RUNNING",
  "progressPercent":45,
  "createdAt":"2026-11-18T09:00:00Z",
  "links":{"self":"/v1/operations/op_8f7c"}
}
~~~

`200` here means **reading the operation succeeded**, not that the job succeeded. A `FAILED` job can still be read with `200`, `status:"FAILED"`, and a safely sanitized business error code. Never return stack traces, raw SQL, storage keys, other users' emails/IDs, or secrets in the `error` field.

### 3.2. When the Job Completes

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{
  "id":"op_8f7c",
  "status":"SUCCEEDED",
  "links":{
    "self":"/v1/operations/op_8f7c",
    "result":"/v1/operations/op_8f7c/result"
  }
}
~~~

**The result link is only a navigation hint.** The `/result` endpoint must **recheck authorization**; never assume “the caller has the link, so they are authorized.” If a status viewer lacks download permission, the server may **omit** `result` from their representation, yet hiding the link never replaces authorization at the download endpoint.

### 3.3. Reading Results and Errors

| Request/outcome | Appropriate status | Meaning |
|---|---|---|
| Job creation accepted | `202 Accepted` + monitor `Location` | Does not promise job will succeed |
| Authorized GET monitor | `200 OK` | Returns current status |
| GET result ready and authorized | `200 OK` with stream/file, **or `303 See Other`** to download URL | Chosen by contract |
| GET result while job unfinished | `409 Conflict` per **this lesson's convention** | Current state not yet downloadable; do not auto-retry POST |
| Missing/invalid token | `401 Unauthorized` | Authentication needed, `WWW-Authenticate` when appropriate |
| Authenticated caller lacks permission | `403 Forbidden` or `404 Not Found` | Choose existence-hiding policy |
| Job/result missing or hidden | `404 Not Found` | Never confirm owner of an unauthorized ID |
| Job/result expired and disclosure allowed | `410 Gone` per policy | If hiding existence is desired, use `404` |
| Cannot cancel because already done | `409 Conflict` | Business lifecycle conflict |
| Polling exceeds rate limit | `429 Too Many Requests`, optionally with `Retry-After` | Bounded backoff |

For a `FAILED` monitor GET, do not return `500` simply because the worker failed: the HTTP request reading status succeeded. Only if the monitor itself suffers an infrastructure failure does `5xx` apply.

### 3.4. Cancellation Permission Is a Separate Action

~~~http
POST /v1/operations/op_8f7c/cancellations HTTP/1.1
Authorization: Bearer <access-token-A>
Content-Type: application/json

{"reason":"USER_REQUEST"}
~~~

If the cancellation request is accepted asynchronously, `202 Accepted` can be returned. The worker might already finish just as cancel arrives; **never promise instant cancellation**. The API checks cancellation permission and updates state via concurrency-safe operations (CAS/optimistic locking), not disconnected `GET` then `UPDATE`. Afterward the caller monitors `CANCELLING/CANCELLED/SUCCEEDED` per contract.

## 4. Preventing BOLA/IDOR and Cross-Tenant Leaks

**Anti-pattern:**

~~~java
// Do not use: any logged-in user can read any job.
@GetMapping("/v1/operations/{id}")
OperationEntity get(@PathVariable String id) {
    return repository.findByPublicId(id).orElseThrow();
}
~~~

The bug does not vanish just because `id` is an unguessable UUID. IDs can appear in logs, emails, browser history, shared URLs, or analytics. Moreover, returning the entity directly can expose `resultObjectKey`, `ownerId`, and internal fields.

**Safe pattern:** data must be filtered by tenant scope **and** object-level policy:

~~~sql
SELECT public_id, tenant_id, owner_subject_id,
       status, progress_percent, result_object_key
FROM operations
WHERE public_id = :operation_id
  AND tenant_id = :verified_tenant;
~~~

After fetching the row within the allowed tenant, enforce the specific authorization policy such as verified owner or ACL. You can push the full policy into the query or DB row-level security if properly implemented; either way, **no query path may bypass checks via filters, cursors, or service accounts**.

### 4.1. Not Leaking Information Through Errors

To prevent attackers from probing whether an operation exists:

- For nonexistent IDs and out-of-tenant IDs, the API can return `404` for both.
- For in-tenant IDs the caller is not permitted to read, `404` can also be returned under a non-disclosure policy.
- Record the true reason in **internal audit logs**, without leaking owner, tenant, or result key in the body.
- Evaluate response times and metadata handling to reduce side channels when data is especially sensitive.

A `403` policy instead of `404` also makes sense in internal admin systems where callers are already allowed to know resources exist. What matters is **consistency and never leaking unauthorized information**.

### 4.2. Authorizing Status Viewing, Downloading, and Cancellation

| Caller | View status | Download result | Request cancel |
|---|---|---|---|
| In-tenant owner with active entitlement | Yes | Yes if authorized to read exported data | Yes when state permits |
| Same-tenant member without ACL | No | No | No |
| Delegated viewer with tracking permission | Yes | **Not by default** | No |
| Support assigned to case with specific permission | Per policy | Only with matching data permission | Per policy |
| Worker service identity | Via restricted internal API | Only assigned job's input/output | Cannot assume owner permissions |
| User from another tenant | No | No | No |

RBAC (roles) defines what *kind* of actions are allowed; ABAC/ACL defines access **on the specific operation**. Roles like `SUPPORT` or scopes like `reports.read` are **insufficient** without tenant and object bindings.

## 5. Result Files: Re-Protecting at the Storage Boundary

An authorized job can produce large CSV/PDF files. Two ways to deliver results:

**A. Stream through the REST API after authorizing:**

~~~http
HTTP/1.1 200 OK
Content-Type: text/csv
Content-Disposition: attachment; filename="invoices-2026-10.csv"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
~~~

The API checks authorization on every GET and supports range/streaming if required by the contract; the trade-off is API bandwidth consumption.

**B. Redirect to a time-limited download URL:**

~~~http
HTTP/1.1 303 See Other
Location: https://download.example.test/objects/opaque?signature=short-lived-token
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

The server **mints the URL only after verifying download permission at request time**. A time-limited signed URL is a **bearer capability**: anyone holding the URL can download while valid without sending the API's JWT to storage. Therefore:

1. Keep URL TTL short, bound to the exact object and operation, restricted to GET and other storage-supported attributes.
2. Never log full URLs or place them in analytics/public emails; prevent leaks via `Referer`, browser history, and tracing.
3. Never automatically forward the `Authorization` header from the API origin to the download host; control redirects and enforce HTTPS.
4. Object storage must remain private by default; never open a public bucket just because signed URLs are used.
5. When access is revoked **after issuing a signed URL**, the URL can remain valid until it expires. If immediate revocation is required, consider a download proxy that rechecks permissions or platform URL/key revocation.

**Never accept `objectKey` or `filePath` from clients for direct download.** The API looks up the result key from the authorized operation and verifies the object actually belongs to that job/tenant. Prefixing bucket keys by tenant helps organization but **does not replace** access policies.

### 5.1. Storage Lifecycle

Define retention (e.g., 24 hours after completion); upon expiration, return `410` if disclosure is allowed or `404` if existence must be hidden. Delete both blobs and metadata/keys per policy. For sensitive data, use encryption at rest, HTTPS, and download audits; sanitize filenames, guard against CSV formula injection, and verify `Content-Type`.

## 6. Workers Have Their Own Identity, Never “Borrowing” User Privileges Indefinitely

A worker pulls jobs from a queue, reads data, and writes results. **Confused deputy** risk occurs when a worker holds broad system privileges, trusts raw `tenantId`/`objectKey` from a message, and accidentally exports another tenant's data.

Implementation rules:

- Messages carry `operationId`, never JWTs, refresh tokens, or client-chosen permissions.
- Workers authenticate via a service identity; they read job metadata from a trusted store using the saved tenant/owner/policy context.
- Data queries filter strictly by confirmed tenant, scope, and report type. Never rely on raw SQL or filters from messages.
- Recheck permissions prior to execution when policy requires; if permissions were revoked, stop with a safe business error.
- Results are written to private storage linked to the exact operation; commit `SUCCEEDED` only once the result is genuinely ready.
- Queues may redeliver: workers use idempotent processing, leases, and CAS so two workers never write conflicting results.

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as REST API
    participant DB as Operation store
    participant W as Worker
    participant S as Private storage
    U->>API: POST report-jobs (JWT, Idempotency-Key)
    API->>API: Check creation permission
    API->>DB: Save job owner/tenant/params safely
    API-->>U: 202 + Location monitor
    W->>DB: Receive opId via service identity
    W->>DB: Read job metadata & scope
    W->>S: Write result to private storage
    W->>DB: Mark SUCCEEDED + resultKey
    U->>API: GET /operations/{id}/result
    API->>DB: Scope by tenant + recheck data ACL
    API-->>U: 303 short-lived download URL
    U->>S: GET download URL (no API JWT sent)
    S-->>U: Authorized, time-limited file
~~~

Messages and DB records need transactional boundaries so the HTTP layer never returns `202` while the queue drops the job. Use a transactional outbox or equivalent durable acceptance mechanism.

## 7. Java/Spring: Authorizing Resources, Not Only Endpoints

The Spring Boot / Spring Security example below outlines the core structure; repository, ACL, and signer interfaces must be implemented in the application. It assumes **Spring OAuth2 Resource Server** already verified the JWT (issuer, audience, expiration, signature) and the tenant claim is trustworthy; when accounts belong to multiple tenants, also check membership in the active tenant.

### 7.1. Controller: Scopes Are Only the Outer Gate

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

@RestController
@RequestMapping("/v1/operations")
class OperationController {
    private final OperationAccessService operations;

    OperationController(OperationAccessService operations) {
        this.operations = operations;
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_reports.status')")
    ResponseEntity<OperationResponse> status(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        OperationResponse response =
            operations.visibleStatus(Caller.fromVerifiedJwt(jwt), id);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(response);
    }

    @GetMapping("/{id}/result")
    @PreAuthorize("hasAuthority('SCOPE_reports.download')")
    ResponseEntity<Void> result(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        URI url = operations.authorizedDownloadUrl(
            Caller.fromVerifiedJwt(jwt), id);
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(url)
            .cacheControl(CacheControl.noStore())
            .build();
    }
}

record Caller(String subject, String tenantId) {
    static Caller fromVerifiedJwt(Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new IllegalArgumentException("Missing tenant claim");
        }
        return new Caller(jwt.getSubject(), tenant);
    }
}

record OperationResponse(
    String id, String status, Integer progressPercent,
    java.util.Map<String, String> links
) {}
~~~

**Do not** treat `SCOPE_reports.status` as permission to read all jobs: it only checks general operation capability. `OperationAccessService` enforces authorization on the **specific operation** by tenant, owner, and ACL. Invalid claims should be handled as identity errors (`401/403` per policy), never letting `IllegalArgumentException` leak as `500` or expose claims in logs.

### 7.2. Service: Tenant Scoping and Entitlement Rechecks

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.net.URI;
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

@Service
class OperationAccessService {
    private final OperationRepository repository;
    private final OperationAcl acl;
    private final PrivateDownloadSigner downloads;

    OperationAccessService(OperationRepository repository,
            OperationAcl acl, PrivateDownloadSigner downloads) {
        this.repository = repository;
        this.acl = acl;
        this.downloads = downloads;
    }

    @Transactional(readOnly = true)
    OperationResponse visibleStatus(Caller caller, String publicId) {
        OperationEntity op = visibleOperation(caller, publicId);
        if (!acl.mayReadStatus(caller, op)) {
            throw new HiddenResourceException();
        }
        Map<String, String> links = new LinkedHashMap<>();
        links.put("self", "/v1/operations/" + op.publicId());
        if (op.status() == JobState.SUCCEEDED
                && acl.mayDownloadResult(caller, op)) {
            links.put("result",
                "/v1/operations/" + op.publicId() + "/result");
        }
        return new OperationResponse(
            op.publicId(), op.status().name(),
            op.progressPercent(), links);
    }

    @Transactional(readOnly = true)
    URI authorizedDownloadUrl(Caller caller, String publicId) {
        OperationEntity op = visibleOperation(caller, publicId);
        // Downloading is a separate privilege; recheck on GET /result.
        if (!acl.mayDownloadResult(caller, op)) {
            throw new HiddenResourceException();
        }
        if (op.expiresAt().isBefore(Instant.now())) {
            throw new ResultExpiredException();
        }
        if (op.status() != JobState.SUCCEEDED) {
            throw new ResultNotReadyException();
        }
        if (op.resultObjectKey() == null) {
            throw new IllegalStateException("Missing completed result");
        }
        // Signer only signs the objectKey fetched from the operation's DB row;
        // never accept key/path from the client.
        return downloads.signGet(op.resultObjectKey(),
            Duration.ofMinutes(2));
    }

    private OperationEntity visibleOperation(
            Caller caller, String publicId) {
        return repository
            .findByPublicIdAndTenantId(publicId, caller.tenantId())
            .orElseThrow(HiddenResourceException::new);
    }
}

interface OperationRepository {
    java.util.Optional<OperationEntity> findByPublicIdAndTenantId(
        String publicId, String tenantId);
}
interface OperationAcl {
    boolean mayReadStatus(Caller caller, OperationEntity op);
    boolean mayDownloadResult(Caller caller, OperationEntity op);
}
interface PrivateDownloadSigner {
    URI signGet(String trustedObjectKey, Duration ttl);
}
enum JobState { QUEUED, RUNNING, CANCELLING,
                CANCELLED, SUCCEEDED, FAILED }
record OperationEntity(
    String publicId, String tenantId, String ownerSubjectId,
    JobState status, Integer progressPercent,
    String resultObjectKey, Instant expiresAt
) {}
~~~

The exceptions in the snippet are **application error types to define** and map to Problem Details. `findByPublicIdAndTenantId` guards the tenant boundary but is **not enough** when multiple users share a tenant; ACLs must check owner/delegation and current data access permissions. If signed URLs carry revocation risk, use a streaming/proxying download endpoint instead of redirecting.

In particular, avoid patterns like calling `findById(id)` and checking `if (op.owner.equals(...))` in one code path while forgetting the check in another endpoint. Centralize policy in the service and cover **status/result/cancel** with integration tests. Concurrent state/ACL changes require proper transactions or version checks; checks on GET never substitute for permission checks on mutating endpoints.

### 7.3. Controlled Security Error Mapping

`@RestControllerAdvice` can map `HiddenResourceException` → `404`, `ResultNotReadyException` → `409`, and `ResultExpiredException` → `410` if disclosing expiration is allowed; `401/403` are handled by Spring Security per configuration. Return `application/problem+json` with stable `code` values, without leaking `resultObjectKey`, SQL, bucket names, or authorization details; log internal reasons in access-controlled audit logs.

## 8. OpenAPI 3.1: Permission and Response Contracts

Abridged example; identity and ACL enforcement happen on the server, never automatically just because `security` is declared in OpenAPI:

~~~yaml
openapi: 3.1.0
info:
  title: Async Report API
  version: 1.0.0
paths:
  /v1/report-jobs:
    post:
      summary: Create a report export job under current permissions
      security: [{bearerAuth: [reports.create]}]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string}
      responses:
        '202':
          description: Accepted, not yet complete
          headers:
            Location:
              required: true
              schema: {type: string, format: uri}
        '401': {description: Unauthenticated}
        '403': {description: Unauthorized to create}
  /v1/operations/{id}:
    get:
      summary: View job status within allowed scope
      security: [{bearerAuth: [reports.status]}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Operation representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '401': {description: Unauthenticated}
        '403': {description: Denied by policy}
        '404': {description: Not found or not disclosed}
        '429': {description: Polling exceeded rate limit}
  /v1/operations/{id}/result:
    get:
      summary: Retrieve result after checking current download permissions
      security: [{bearerAuth: [reports.download]}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '303':
          description: Private download URL, short lifetime
          headers:
            Location:
              required: true
              schema: {type: string, format: uri}
        '401': {description: Unauthenticated}
        '404': {description: Not found or not disclosed}
        '409': {description: Job not ready}
        '410': {description: Result expired}
components:
  securitySchemes:
    bearerAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth/token
          scopes:
            reports.create: Create jobs
            reports.status: View permitted statuses
            reports.download: Download permitted results
  schemas:
    Operation:
      type: object
      required: [id, status, links]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [QUEUED, RUNNING, CANCELLING,
                 CANCELLED, SUCCEEDED, FAILED]
        progressPercent:
          type: [integer, 'null']
          minimum: 0
          maximum: 100
        links:
          type: object
          additionalProperties: {type: string}
~~~

`clientCredentials` illustrates **how one type of client obtains tokens**; end-user applications typically use authorization-code/PKCE or another suitable flow. Even when scopes are declared, they **never replace per-operation ACL/ABAC checks**. When the GET result endpoint supports streaming `200` instead of `303`, document the corresponding status code and media type in the contract.

## 9. Testing: Focusing on Privilege Escalation Paths

| Scenario | Expectation |
|---|---|
| A creates job in tenant T | `202`, A's monitor Location |
| A reads own status | `200`, no storage key leaked |
| B in same tenant, not delegated, reads A's status | `404` per existence-hiding policy |
| C outside tenant knows operation ID | `404` across status, result, and cancel |
| User with status permission but no download permission | `200` status, no result link; GET result denied |
| A's data permission revoked after creating job | GET result denied even though job SUCCEEDED |
| Job RUNNING, caller authorized to download | GET result `409 RESULT_NOT_READY` |
| Job FAILED | GET monitor `200` + state FAILED; sanitized error |
| Result expired | `404`/`410` per policy, private file no longer downloadable |
| A calls cancel while job runs | Allowed only with proper permission; controlled state update |
| Worker redelivers same job | Does not overwrite another tenant's result, no duplicate effects |
| Signed URL leaked or expired | Bounded TTL/scope; verify revocation behavior per design |
| Client follows redirect to storage | Does not forward API bearer token to another origin |
| Attacker sends spoofed `objectKey` | API ignores it; uses only key looked up from authorized operation |

Example assertions for Spring MockMvc with two test JWT identities and DB fixtures:

~~~java
// Assumes security test setup and fixture op_8f7c owned by user_A.
mockMvc.perform(get("/v1/operations/op_8f7c")
        .with(jwt().jwt(j -> j.subject("user_B")
            .claim("tenant_id", "tenant_7"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.status"))))
    .andExpect(status().isNotFound());

mockMvc.perform(get("/v1/operations/op_8f7c/result")
        .with(jwt().jwt(j -> j.subject("user_A")
            .claim("tenant_id", "tenant_7"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.download"))))
    .andExpect(status().isSeeOther())
    .andExpect(header().exists("Location"));
~~~

These are **illustrative assertions**, not a standalone test class: you must import Spring Security Test/MockMvc, enable method security, seed a `SUCCEEDED` fixture, mock the signer, and configure the ACL to return the right decisions. The most important tests are **integration tests with a real DB**: change owner/tenant or revoke permissions between enqueue and download to verify the file cannot be retrieved, and confirm all endpoints share the same policy. For signed URLs, test both lifetime limits and URL-sharing behavior within the validity window.

## 10. Exercise

**Prompt:** A payroll-export API returns `202 Location: /operations/op_42`. Employee X creates a job for department A. Employee Y at the same company has permission to view progress, yet lacks permission to view payroll data. Later, X transfers to department B, the job completes, and the CSV file is generated.

Design and explain: (1) a **status/result/cancel** permission matrix for X, Y, and authorized admins; (2) how tenant, department, and current permissions are checked on every GET; (3) `200` monitor responses for `RUNNING`/`SUCCEEDED`, `409` when result is not ready, and `404` for cross-tenant access; (4) two file-delivery approaches—API streaming vs. `303` signed URL—and risks when X's permissions are revoked; (5) at least six negative tests and one worker-vs-cancel race test.

**Hints:** For payroll data, prefer rechecking department permissions **right at download time**, not only at creation time. Y may see progress if ACL allows, yet must never receive the download link or file. An already-issued signed URL remains valid until expiry, so if instant revocation is required, design an alternative mechanism. Never let the worker use X's stale identity to bypass policy.

## 11. Key Takeaway

**Key takeaway:** `202 Accepted` and `Location` only tell the client that the work was accepted and where to track it—**never a license to read every status or result**. Permissions must bind to the **current principal, tenant, object, and action**, checked on every access; security is complete only when the REST API, worker, and storage all enforce those boundaries.
