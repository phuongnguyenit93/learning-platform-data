# Export download authorization

## 1. Why does downloading an export require a separate authorization decision?

In the **Export Security** chapter of the business logic security module, *export download authorization* is the decision of who is allowed to receive the contents of an export, in which context, and at what point in time. What is being protected is the actual data inside the file, not merely the record describing the export job.

A workflow typically has multiple steps:

```text
Export request → permission check → job creation → file generation → file ready
                                                                       ↓
                                 download request → permission check → file delivery
```

Two authorization decisions at two different times can yield different outcomes. A user may be locked, leave the tenant, lose a role, lose access to a customer group, or lose permission to view sensitive fields while the job is running. Therefore, having been permitted to create the job does not automatically permit downloading the result later.

For example, Lan belongs to Finance in tenant A and requests a payroll export at 09:00. At 09:05, Lan switches teams and her salary-viewing permission is revoked. The file finishes at 09:10. If the download endpoint only checks `export.requestedBy == currentUser.id`, Lan still receives the payroll even though she no longer holds the corresponding business authority.

This lesson focuses on the boundary from **the created file to delivering data to the recipient**. The examples use a multi-tenant Java system, though the principles apply to financial reports, customer records, order data, and other forms of data export.

After this lesson, learners should be able to:

- Write invariants for download authorization rather than checking only login or generic roles.
- Distinguish permissions on a job, permissions on an artifact, and permissions on the data inside the artifact.
- Design download flows via the application or via signed URLs with clear boundaries.
- Handle permission revocation, concurrent requests, retries, and partial downloads.
- Build negative tests for export download logic abuse.

## 2. Distinguish objects and sources of truth

A common design mistake is collapsing everything into a single `exportId`, then treating knowledge of the ID as sufficient to download the file. At minimum, separate the following objects:

| Object | Meaning | Source of truth for authorization decisions |
|---|---|---|
| Subject | The user or service acting | Authenticated session, verified token, and current account status |
| Tenant context | The organization within which the request operates | Membership and context verified by the server |
| Export job | Business request, requester, processing state | System-managed record |
| Artifact | Specific file, content version, storage location, data classification | Metadata recorded by a trusted worker upon completion |
| Download grant | Temporary download right with specific target and scope | Record issued by the service after authorization checks |
| Policy state | Effective permissions, approvals, classifications, and conditions | Policy store or current authorization data |

`exportId`, `artifactId`, filename, and `tenantId` in the URL are all input data to be verified. They identify the requested object; they do not prove the caller has permission over that object.

Similarly, do not take the downloader's permissions from client-sent fields like `requestedBy`, `role`, `approved=true`, or `allowedColumns`. The server must load and verify the relevant facts itself. If the user selects a tenant via header or URL, the server must still verify membership and permissions on the selected tenant.

### 2.1. The job creator is not always the person allowed to receive the file

Some systems allow only the job creator to download. Others allow an approver or audit team to download on their behalf. Both are valid business choices if clearly specified.

What is invalid is assuming that:

```text
Being the job creator ⇒ always having permission for all data in the file.
Being an admin of one tenant ⇒ having permission for exports of every tenant.
Having permission to view job status ⇒ having permission to download contents.
Knowing the storage path ⇒ having permission to read storage.
```

Model separate actions such as `EXPORT_CREATE`, `EXPORT_STATUS_READ`, `EXPORT_DOWNLOAD`, `EXPORT_DOWNLOAD_FOR_OTHER`, and `EXPORT_REVOKE` when the business needs to distinguish them. Creating a separate role for each is not strictly required; what matters is that the policy understands the exact action.

## 3. Write business invariants for downloading

A download decision can be expressed as a general condition:

```text
CanDownload(subject, tenantContext, export, artifact, now)
  = subject is active
  AND tenantContext is verified
  AND subject is allowed to perform EXPORT_DOWNLOAD in that context
  AND export.tenantId = tenantContext.tenantId
  AND artifact belongs to the exact export and same tenant
  AND export is in a state allowing download
  AND artifact is valid, exact version, and not revoked
  AND subject is allowed to receive artifact by ownership/sharing/delegation
  AND artifact's data scope remains permitted for subject
  AND approval, expiration, and authentication level conditions are met
```

This is a model for implementing policy, not an expression that can be evaluated solely from request data. If using download grants, add the corresponding grant checks.

Invariants should be concrete enough to test:

| Code | Invariant | Business flaw prevented |
|---|---|---|
| I1 | Artifact is returned only when subject has current download permission | Using stale job-creation permission after permissions were revoked |
| I2 | Tenants of session, job, artifact, and grant must match per policy | Swapping IDs to download another tenant's data |
| I3 | Permissions must cover all sensitive data in the file | Having partial view rights yet downloading the entire report |
| I4 | Only complete, unexpired, unrevoked artifacts can be downloaded | Downloading in-progress, stale, or cancelled files |
| I5 | Grant binds to the exact recipient, action, and artifact version | Using a grant for a low-sensitivity file to fetch a sensitive one |
| I6 | Grant must not expand current business permissions | Downloading with an unexpired grant after losing membership |
| I7 | Initiated download sessions must not exceed grant limits | Two concurrent requests reusing a single grant start only once |
| I8 | Every byte-delivery path enforces the chosen permission model | Well-protected endpoint while bucket or CDN remains public |
| I9 | Download decisions are traceable without leaking download credentials | Tokens or signed URLs getting written into logs |

### 3.1. Direct data viewing rights are not necessarily bulk export rights

An employee might be allowed to view individual customers to handle support tickets, yet not be allowed to download the entire customer list. Exporting changes the scale of data collection, retention capabilities, and ability to move data outside the system.

Therefore, check both business export/download permissions and row, column, and sensitive-field scope. Never infer `CUSTOMER_EXPORT_ALL` from `CUSTOMER_READ`.

### 3.2. Do not compare role names alone

Two people sharing the `SALES` role can still be partitioned to different customers. Download permissions may depend on branch, assigned team, data tier, contract status, and approved usage purpose.

Checking `hasRole("SALES")` addresses only a tiny fraction of invariant I3.

## 4. Binding permissions to materialized data

An artifact is a snapshot of data at a point in time. Once a CSV or XLSX file is created, permissions are no longer enforced by the original query's `WHERE` clause every time a user reads a row.

Suppose an artifact contains:

```text
tenant: A
row scope: customers of NORTH and SOUTH branches
column scope: customer_id, name, email, credit_limit
classification: INTERNAL_FINANCIAL
artifact version: 7
```

If the downloader is currently allowed to view only the NORTH branch or only the first three columns, this entire file must not be sent. The fact that the downloader could run a similar query in the application does not prove they are allowed to receive every row and column already baked into the file.

### 4.1. Ways to verify scope

**Approach A — Invalidate when the permission context changes.** Store a trusted permission-context version when creating the artifact. At download time, require the current version to still match while also checking full download policy. If different, deny download and require regenerating the export.

This version can be a monotonically increasing number or a version vector bound to membership, row scope, field permissions, data classification, and approvals. It must change whenever facts affecting permission over the contents change. Storing only a role-definition version is insufficient if record ownership changed or the user switched teams while keeping the same role.

This approach is relatively conservative: an unrelated permission change can also force an export to be regenerated. In exchange, the system gets a crisp denial condition.

**Approach B — Verify the artifact is a subset of current permissions.** Store a manifest trusted and granular enough to check that the artifact's data scope lies completely within the downloader's current permissions. For large datasets or per-object permissions, this verification can be expensive and complex.

A manifest recording only `branch=NORTH` is insufficient if permissions also depend on each customer's assigned owner and those relationships changed. If the system cannot prove coverage, deny and regenerate the export under current permissions.

**Approach C — Artifact with fixed recipients and scope under a separate policy.** An approved business document may be permitted for delivery to a specific recipient group within a fixed window. This must be an explicitly modeled business rule with revocation conditions; never create this exception accidentally simply because the file was already saved.

### 4.2. Metadata must bind to the exact content

Store artifacts by immutable version, such as via object versioning or a separate key per version. Bind `artifactId`, version, tenant, scope, and content digest together when the worker publishes the completed file.

Never replace contents under the same key and continue treating old grants as valid. A grant issued for artifact version 7 must not be usable to download version 8. A digest detects content tampering; it does not prove the downloader is authorized.

Workers creating files typically have stronger storage credentials than users. The worker being able to read an object is not proof the recipient is permitted to read it. This is a key boundary to prevent the service from acting as a *confused deputy*: using its internal privileges to serve an unauthorized external request.

## 5. State machines for jobs, artifacts, and download rights

Never use a single `completed=true` flag to represent all download conditions.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> GENERATING
    REQUESTED --> CANCELLED
    GENERATING --> READY: Complete and publish artifact
    GENERATING --> FAILED
    GENERATING --> CANCELLED
    READY --> EXPIRED: Retention period elapsed
    READY --> REVOKED: Revoked by business rule
    READY --> DELETING: Deletion started
    EXPIRED --> DELETING
    REVOKED --> DELETING
    DELETING --> DELETED
```

In this model, only `READY` may be considered for download. `READY` is a necessary condition; the caller must still pass authorization checks.

Several state transition rules must be agreed upon:

- Workers must not publish `READY` before the file is completely written and metadata is verified.
- Worker callbacks or retries must not move a job from `CANCELLED` or `REVOKED` back to `READY`.
- Upon revocation, the application blocks initiating new downloads immediately per the chosen synchronization mechanism; do not wait for physical object deletion before blocking downloads.
- If the artifact is missing in storage even though metadata says `READY`, handle it as a consistency error and deny; never guess another key to serve a file.

Download grants have their own lifecycle. For a grant allowing only one download session to start:

```text
ISSUED → STARTED
   ├──→ EXPIRED
   └──→ REVOKED

STARTED → managed onward via download session if retry or resume is needed
```

State names must reflect what is actually guaranteed. `STARTED` means the system accepted starting a download session. It does not mean the user received all bytes or saved the file successfully.

## 6. Choose the right file delivery path

There are two common models with different guarantees.

| Criterion | Application/gateway-controlled download path | Direct signed URL to storage/CDN |
|---|---|---|
| Current permission checks | Can be performed before every request | Usually performed only when issuing the URL |
| Credential sent to recipient | Application session or server-checked grant | URL containing time-limited read capability |
| Binding to recipient | Can verify account and session | Typical URLs are bearer capabilities |
| Revocation before expiration | Can block subsequent requests via server state | Depends on storage, CDN capabilities, and cache design |
| Limiting download initiations | Can be managed atomically in the application | Not inherently provided by expiration or signature alone |
| Data transfer cost | Application/gateway infrastructure handles traffic | Storage/CDN serves most traffic |

### 6.1. Download via application or gateway

Recommended flow when dynamic permissions or sensitive data are involved:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application / gateway
    participant P as Policy and metadata
    participant S as Private storage
    U->>A: Request download exportId
    A->>P: Authenticate, load job/artifact, check current permissions
    P-->>A: Allow or deny
    alt Allowed
        A->>P: Record download start, check grant if present
        A->>S: Read exact object/version with service credentials
        S-->>A: File contents
        A-->>U: Stream contents
    else Denied
        A-->>U: Error response per API convention
    end
```

Storage must remain private. Clients must never obtain a public URL that bypasses all gateway checks.

If using an internal reverse proxy to stream the file after application approval, the internal location must be callable only via a trusted path. The proxy must strip client-supplied internal control headers and never expose backend paths.

### 6.2. Signed URLs: signatures protect the URL, not the identity of the bearer

A signed URL typically allows whoever possesses the URL to read an object during the signed duration. If Lan forwards the URL to Minh, storage generally does not know whether Minh is permitted by the application.

The following inferences are unfounded:

```text
URL expires in one minute ⇒ only the account owner can use it.
URL contains userId in query ⇒ storage verifies the exact user.
URL is called one-time ⇒ it can only be downloaded once.
Application revoked the grant ⇒ already-issued URL is immediately invalid at the CDN.
```

A `userId` parameter only enforces binding if the file-serving component actually authenticates the caller and verifies that parameter. Signing a query parameter does not create such authentication on its own.

Choose direct signed URLs only when the business accepts a bearer-URL access window and corresponding revocation limitations. When using them:

- Perform full permission checks right before issuing the URL.
- Sign the exact object/version and required HTTP method; avoid granting bucket listing or broad prefix read permissions.
- Set a short expiration suited to file size and user experience.
- Keep the bucket private and verify origin/CDN paths have no alternate public access.
- Never put URLs into logs, analytics tools, public emails, or pages that risk leaking the URL to third parties.
- Explicitly define behavior for URL expiration, in-flight requests, Range downloads, or cached data; these details depend on the actual delivery system.

If the business requirement is "once permission is lost, all new download requests must be rejected immediately", an unrevocable signed URL valid for many minutes does not satisfy that requirement. Switch delivery paths or use a distribution-edge mechanism supporting revocable permission checks.

## 7. Designing download grants when separate control is needed

Download grants are useful when separating the download-authorization decision from initiating file transfer, applying step-up authentication, or controlling download sessions. Grants do not replace business policy.

A grant record may include:

| Field | Role |
|---|---|
| `id`, `tokenDigest` | Lookup and verification of a sufficiently strong random token; avoid storing raw tokens |
| `subjectId`, `tenantId` | Authorized recipient and tenant |
| `exportId`, `artifactId`, `artifactVersion` | Binding to the exact approved file |
| `action` | Allows download only; never edit or delete |
| `issuedAt`, `expiresAt` | Validity window per server clock |
| `policyContextVersion` | Data for verifying permission context, if used by design |
| `state`, `startedAt`, `revokedAt` | Lifecycle and audit trail of initiation or revocation |
| `authContext` | Required authentication level or re-authentication timestamp, if needed |

Do not send tokens over unnecessary channels. In an account-bound grant design, the caller must have both a valid authenticated session and possession of a valid grant. Knowing the token is insufficient if `subjectId` does not match.

If the business genuinely requires sharing with external people without accounts, that is a separate sharing policy: requiring an authorized sharer, data scope, recipient or verification method, expiration, and appropriate revocation. Never implicitly turn internal grants into anonymous download paths.

### 7.1. Both grant issuance and download must check permissions

Example API:

```http
POST /api/exports/exp_A7/download-grants
Cookie: session=...
X-CSRF-Token: ...

GET /api/download-grants/grant_A7/content
Cookie: session=...
```

In this example, `grant_A7` is a lookup ID, not proof of authorization. The download endpoint still checks the session's subject, tenant, artifact, and current policy. If an additional secret token is used, transmit and protect it according to the specific design; never include secrets in example logs or error messages.

When authenticating via cookies, grant-issuing or state-changing endpoints need proper CSRF protection. `SameSite` is one layer of defense; do not assume every cookie configuration suffices to handle CSRF.

### 7.2. Prevent link previews from consuming grants

Browsers, security scanners, or link-preview tools may fetch a URL before the user does. For a grant allowing only one download session to start, do not let a preview or `HEAD` request accidentally consume the turn.

A clean approach is:

```text
Download confirmation page
  → authenticated, CSRF-protected POST to start a download session
  → GET content of the session bound to the exact user
```

The final `GET` path still needs session permission checks. Designs may vary, but they must clearly specify which operation consumes a turn and which only reads metadata.

## 8. Atomicity, TOCTOU, and "one-time" limits

### 8.1. Separate check-then-update creates a race condition

The following logic fails under concurrency:

```java
// Unsafe example.
if (grant.getState() == ISSUED) {
    streamArtifact();
    grant.setState(STARTED);
    save(grant);
}
```

Two requests can both observe `ISSUED` and both start downloading. Marking after streaming widens the race window even further.

Use appropriate transactions and locking, or an atomic conditional update to claim initiation rights:

```sql
UPDATE download_grant
SET state = 'STARTED', started_at = :now
WHERE id = :grant_id
  AND subject_id = :subject_id
  AND tenant_id = :tenant_id
  AND artifact_id = :artifact_id
  AND artifact_version = :artifact_version
  AND state = 'ISSUED'
  AND expires_at > :now;
```

Only the request updating exactly one row wins the turn. This SQL specifically illustrates grant contention; it **does not automatically verify** membership, current permissions, artifact state, or revocations in other tables. Those conditions must reside in a consistent synchronization mechanism covering the entire download-authorization decision.

### 8.2. Permission checks and revocations must have deterministic ordering

A transaction locking only the grant does not stop another transaction from revoking membership. If you must guarantee that once a revocation commits all subsequent download starts are rejected, both flows must share an arbitration mechanism.

For example, in a system holding permission data and grants in the same database:

1. Define an `authorization_guard` record for the permission scope to protect, such as a tenant or a subject within a tenant.
2. Any change affecting download rights locks the corresponding guard and increments its version in the same transaction as the permission change.
3. The download-start flow locks the same guard, loads current policy, checks job/artifact, and claims the grant turn within a short transaction.
4. Establish a fixed lock ordering, e.g., guard → export → grant, and require revocation flows to follow a compatible order.
5. Commit the download-start decision before streaming content.

A tenant-wide guard is simple but causes high contention. Finer-grained guards must ensure every permission dependency is covered, including field-permission changes, data-ownership transfers, or approval changes. Never just name a column `policyVersion` and assume concurrency is solved.

If policy lives in an external service or is cached, explicitly document synchronization latency and the service's guarantees. An application database transaction cannot turn a stale cached policy result into an immediately effective decision.

### 8.3. Decision point and revocation limits

In the model above, transaction commit is the point establishing that a download initiation was accepted. Revocations committing before that point must block initiation. Revocations committing after that point may encounter an already-accepted download session.

Do not hold database transactions and locks open for the entire duration of streaming a large file. If active streams must also be stopped, use a separate cancellation mechanism at the gateway or periodic checks; you must still acknowledge that already-sent bytes cannot be recalled.

"One-time" should usually be defined as **at most one download session accepted to start**. The server cannot reliably infer that the user saved the file successfully merely from finishing writing the response. If a grant was consumed and the connection failed, provide a controlled retry mechanism rather than resetting the grant back to `ISSUED` and reopening the race.

## 9. Java flow illustrating the download-start decision

The snippet below is **Java-like pseudocode**, showing the ordering and required responsibilities. Repositories, policies, and transaction runners are hypothetical domain components; this is not copy-paste runnable code.

Assumptions of the example:

- Artifacts are immutable and storage is private.
- Download policy takes the conservative approach: if relevant permission context changes, the export must be regenerated.
- All relevant permission changes follow the guard mechanism described.
- Grants allow starting only one download session; sessions are stored separately to support retries.
- Authentication and CSRF protection for session initiation are handled at the HTTP layer.

```java
record DownloadTicket(
    String sessionId,
    String artifactId,
    long artifactVersion,
    String objectKey,
    String objectVersion,
    String safeFilename,
    String mediaType
) {}

DownloadTicket startDownload(
        AuthenticatedPrincipal principal,
        VerifiedTenantContext tenant,
        String exportId,
        String grantId) {

    return transactions.required(() -> {
        Instant now = serverClock.instant();

        // Lock ordering must align with permission-change/revocation flows.
        AuthorizationGuard guard = guards.lockForTenant(tenant.id());
        access.requireActiveMembership(principal, tenant, guard);

        ExportJob job = exports.lockByTenantAndId(tenant.id(), exportId)
            .orElseThrow(NotFoundException::new);

        Artifact artifact = artifacts.requireCurrentImmutable(job);
        DownloadGrant grant = grants.lockById(grantId)
            .orElseThrow(NotFoundException::new);

        if (job.state() != READY
                || artifact.revoked()
                || !now.isBefore(artifact.expiresAt())) {
            throw new DownloadDeniedException();
        }

        grant.requireBoundTo(
            principal.id(), tenant.id(), job.id(),
            artifact.id(), artifact.version(), EXPORT_DOWNLOAD);
        grant.requireIssuedAndUnexpired(now);

        // Verify current action, recipient, data scope, and approval.
        CurrentPolicyContext current = policy.loadCurrentUnderGuard(
            principal, tenant, artifact, guard);
        policy.requireCanReceiveExport(principal, job, artifact, current);

        if (!artifact.policyContextVersion().equals(current.version())) {
            throw new ExportMustBeRegeneratedException();
        }

        DownloadSession session = sessions.createBoundSession(
            principal.id(), tenant.id(), artifact.id(),
            artifact.version(), now);

        grant.markStarted(session.id(), now);
        grants.save(grant);

        // Outbox commits together with the download-start decision.
        auditOutbox.appendDownloadStarted(
            principal.id(), tenant.id(), job.id(),
            artifact.id(), artifact.version(), grant.id(), session.id());

        // Never take raw object keys or filenames from the client request.
        return ticketFactory.fromTrustedArtifact(session, artifact);
    });
}
```

After the method returns and the transaction commits, the gateway uses `objectKey` and `objectVersion` from the internal ticket to read storage. Do not serialize this ticket verbatim to the client if it contains backend-only details.

The content-serving path for a download session must re-authenticate the subject, tenant, artifact, and permission conditions on every new request per policy. It must not become an endpoint where knowing `sessionId` alone lets anyone read the file. The pseudocode above shows only session initiation, not streaming controllers, retries, or resume.

If opening storage fails after commit, the session has started yet zero bytes were delivered. The system may allow retries through that exact session or controlled re-issuance per policy; never claim this guarantees exactly-once successful download.

## 10. Retries, idempotency, and Range requests

Large file downloads often involve retries or multiple partial requests. Protecting only the initial request creates a bypass.

### 10.1. Idempotency does not replace authorization

If the `POST` starting a session supports `Idempotency-Key`, the idempotency record must bind at least the subject, tenant, operation, and relevant request payload, including export/artifact version or corresponding grant.

Two requests with the same key but different files must be detected as a conflict. Two different users using the same key string must not receive each other's session. When returning an existing result, still verify current permissions before granting file access.

An idempotency key enables safe operation retries per API contract. It does not prove the sender is authorized to perform that operation.

### 10.2. Permissions must apply to every content-fetching request

All of the following paths need a consistent policy:

```http
GET  /api/download-sessions/sess_A7/content
GET  /api/download-sessions/sess_A7/content
Range: bytes=1048576-2097151

HEAD /api/download-sessions/sess_A7/content
```

- New `Range` requests must check session, caller, tenant, and revocation conditions; never trust `sessionId` or `ETag` alone.
- Sessions must bind to an immutable artifact so byte ranges never come from two different versions.
- If Range is not supported, reject or ignore `Range` per chosen HTTP contract; never implement uncontrolled offset slicing yourself.
- If multiple ranges or parallel connections are supported, limit resources and connection counts per policy to avoid turning resume capability into an uncontrolled bulk-scraping path.
- `HEAD` returns no body, yet can reveal existence, size, or filename. It also requires permission checks and should not unexpectedly consume download turns.

You may choose not to support resume for highly sensitive data, though UX consequences should be documented. What must be ensured is that "download turn", "download session", and "byte-fetching request" are not conflated.

## 11. HTTP boundaries, caching, and metadata

An endpoint with proper permission checks can still be undermined by how responses are served.

### 11.1. Caches must not become shared file stores

For sensitive exports served through the application, response policies may include:

```http
Cache-Control: private, no-store
Content-Disposition: attachment; filename="customer-export.csv"
Content-Type: text/csv; charset=utf-8
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
```

Filenames must be normalized, stripped of control characters, and properly encoded when constructing headers. Never concatenate client-supplied names directly into `Content-Disposition`. `Content-Type` must reflect the actual format rather than hardcoding CSV for every artifact.

`no-store` instructs compliant caches not to store responses; it does not prevent an authorized user who downloaded the file from saving or sharing it themselves. Also verify actual configurations of reverse proxies, CDNs, and service workers if the application uses them.

Do not let shared caches serve user A's response to user B just because URLs match. Do not assume adding `Vary` alone fixes every misconfigured CDN. When using conditional validation via `ETag` or `304` responses, still evaluate permissions before confirming reuse rights.

### 11.2. Error messages and auxiliary endpoints are also data surfaces

API conventions may use `404` for invisible objects to reduce existence disclosure, or `403` when existence is already permitted to be known. Apply consistently, never using status codes as a substitute for authorization.

Inspect APIs for listing exports, reading status, fetching filenames, sizes, completion notifications, and redirect endpoints. Someone not permitted to know a payroll export exists should not receive the name `salary-board-2026.xlsx` via a metadata API either.

Do not include `objectKey`, detailed storage errors, tokens, or signed URLs in error responses. Admin pages and "download again" links must also pass through the same appropriate policy boundaries.

## 12. Typical business logic abuse scenarios

### 12.1. Swapping export IDs to download someone else's file

```http
GET /api/exports/exp_other_user/content
```

The caller is legitimately logged in but swaps the ID. If the server checks only `isAuthenticated()`, the request can retrieve unauthorized data.

Fix by checking object-level, tenant, and content-scope permissions. Random IDs make guessing harder, but never replace these checks.

### 12.2. Treating `READY` status as an approval stamp

A user calls the download endpoint as soon as the worker reports completion, even though a sharing request has not been approved. Technical completion status does not equal a business authorization decision for the recipient.

Policy must check the corresponding approval, recipient, artifact version, and approval validity. An approval for an older version must not automatically carry over to a new file containing more data.

### 12.3. Reusing a grant after losing permissions

A grant is issued before an account is locked or membership is removed. If the endpoint checks only grant expiration, stale permissions persist.

Under a dynamic permission model, check current state at start and on every new content request. If using direct signed URLs, evaluate against the actual URL validity window rather than claiming revocation occurred just because the grant record changed state.

### 12.4. Swapping artifacts or storage keys

A client sends a valid `exportId` while injecting another report's `objectKey`. The backend authorizes against job A, then reads file B using service credentials.

The server must derive the artifact and storage location from the trusted relation of the authorized job. Grant, version, and read object must all point to the same artifact. Never accept arbitrary read paths from the client.

### 12.5. Sharing a file wider than export permissions

A creator has permission to export their customer group, then uses an "export share" feature to grant access to someone authorized only for a different group. If sharing permission relies solely on owning the job, the artifact crosses data boundaries.

Check the sharer's permission to share and the recipient's permission to receive under the chosen policy. Transferring job ownership does not automatically legitimize all data already inside the file.

## 13. Testing logic attack scenarios

Set up test data containing tenants A and B; An and Binh in A but in different data groups; Chi in B; an approver; artifacts with and without sensitive columns; and valid, expired, and revoked grants.

In negative tests, do not assert status codes alone. Confirm no sensitive bytes, no redirect headers containing signed URLs, and no unauthorized metadata are returned. Where appropriate, observe storage calls to prove denied branches never begin reading contents.

| Scenario | Test action | What must be proven |
|---|---|---|
| Cross-tenant | An uses Chi's export ID | Denied; no grant, URL, or content issued |
| Same tenant, wrong scope | Binh downloads an artifact containing An's customers | Denied unless sharing policy explicitly allows |
| Permission lost after job creation | Revoke An's permission then complete the job | Cannot download merely because An is the creator |
| Permission lost after grant issuance | Issue grant, revoke membership, then start download | Denied under dynamic permission model |
| Permission lost on one column | Revoke view permission for `credit_limit` | Does not return whole artifact still containing that column |
| Data ownership changed | Move a customer out of An's scope | Version/manifest mechanism detects or denies per policy |
| Wrong version | Use grant for artifact v7 to request v8 | Denied or serves only exact v7 if v7 remains permitted |
| Incomplete | Download while `GENERATING` | Temporary file is not returned |
| Revoked or expired | Download `REVOKED` or `EXPIRED` artifact | Denied even though physical object still exists |
| Grant contention | Two concurrent requests on a single-session grant | At most one download session is accepted to start |
| Revocation races download | Interleave two transactions in controlled order | Outcome obeys defined decision point |
| Reused idempotency key | Retry same user/same request, then try changing file | Retry per convention; differing request flagged as conflict |
| Wrong user with same key | Binh uses An's idempotency key string | Does not receive An's session or artifact |
| Resume after revocation | Start download, revoke, send new Range request | New request blocked per policy |
| `HEAD` and preview | Send `HEAD`, open preview page | No unauthorized metadata leaked; grant not unexpectedly consumed |
| Application bypass | Access object or origin directly | No anonymous reads if design requires gateway |
| Cross-user cache | An downloads, then Binh requests the same URL | Binh does not receive An's cached response |
| Copied token | Binh uses a grant bound to An's account | Denied in account-bound grant model |
| Connection fails post-commit | Abort stream before receiving all bytes | Controlled retry; does not reopen grant for concurrent downloads |

### 13.1. Concurrency tests must control ordering

For single-session grants, use a barrier in integration tests so two requests reach the contention point together. Verify the count of created sessions, state transitions, and opened streams. Firing many random requests and seeing "no errors" does not prove atomicity.

For revocation, test at least two orderings:

```text
Case A:
  revocation commits → start download → must be denied

Case B:
  start download commits → revocation commits
  → already-started session handled per active-stream policy
  → new content requests must follow current permissions
```

Test both the policy cache path and actual membership updates. A test that only flips a `revoked` field on the grant will miss bugs where permission changes from other sources are ignored.

### 13.2. Test signed URLs per chosen model

If choosing bearer signed URLs, another person possessing the URL and reading within its expiration may be accepted behavior of the model, not proof that the URL is account-bound. Testing must clarify this with business reviewers.

Verify the signed object/version, expiration, CDN/origin accessibility, actual revocation effectiveness, and whether the URL appears in logs. If results contradict promised invariants, change the file distribution design.

## 14. Auditing and operational observability

Events should distinguish the following steps:

```text
DOWNLOAD_GRANT_ISSUED
DOWNLOAD_DENIED
DOWNLOAD_STARTED
DOWNLOAD_STREAM_FINISHED
DOWNLOAD_STREAM_FAILED
DOWNLOAD_GRANT_REVOKED
```

`DOWNLOAD_STREAM_FINISHED` describes the server-observed state; it does not claim the user read or saved the file. Avoid using an ambiguous `DOWNLOAD_SUCCESS` event for both URL issuance and transfer completion.

Investigative fields may include subject, tenant, export ID, artifact/version, non-secret grant/session ID, timestamp, policy version, decision reason, and correlation ID. Detailed reasons such as `TENANT_MISMATCH`, `SCOPE_CHANGED`, or `APPROVAL_REVOKED` belong in protected internal logs; external responses follow the API's information-disclosure convention.

Do not log session cookies, raw tokens, full signed URLs, or artifact data. Committed decision logs can be guaranteed via outbox; denied attempts need a separate recording path because rolled-back business transactions will not retain outbox records written inside that transaction.

Signals worth monitoring include frequent export ID switching, frequent cross-tenant denials, download attempts after revocation, spikes in grant contention, and repeated session re-issuance after connection errors. They help detect abuse and design flaws; they do not replace authorization checks on each download path.

## 15. Design exercise

A system allows branch managers to export revenue. Workers save files to a private bucket. When a job completes, the API returns a signed URL valid for 24 hours. The endpoint checks only that the caller is the job creator. Branch managers can switch branches after requesting an export, and customer-info view permissions can be removed independently of revenue permissions.

Redesign it to meet these requirements:

1. Users may receive only data within their current scope and currently viewable columns.
2. Once a permission revocation completes, all new download starts must be blocked.
3. Retries on network errors are possible, but retries cannot open unlimited parallel download sessions.
4. Auditing distinguishes download start from server-side transfer completion.

Implementation hints:

- Write invariants for branches, sensitive columns, tenant, and job state before choosing download technology.
- Use immutable artifacts binding trusted scope metadata to exact content versions.
- Pick a scope verification mechanism; if the file cannot be proven still valid, require regeneration.
- Choose a gateway checking current permissions if a 24-hour signed URL cannot satisfy revocation requirements.
- Use an atomic session-start decision, user-bound sessions, and policy-bounded retries.
- Test losing permissions between job creation, grant issuance, download start, and resume requests.

A compliant design must answer a concrete question: **"Why is this person, in this tenant, at this moment, allowed to receive the entire content of this exact file version?"** The answer must rest on invariants, state, and trusted facts that the system actually verifies.
