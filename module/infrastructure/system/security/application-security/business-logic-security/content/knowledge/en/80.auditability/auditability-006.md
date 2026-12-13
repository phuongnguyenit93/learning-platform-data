# Audit access control

In the **Auditability** chapter, audit access control protects the system's ability to explain and verify behavior. Audit records may contain operators, affected objects, before-and-after changes, approval reasons, monetary amounts, or sensitive data. If you protect only business APIs while over-permitting audit viewing, attackers can still exploit history to extract information or hide their actions.

Within business logic security, the issue does not stop at requiring login before opening a history page. The system must uphold invariants such as: never viewing audits for out-of-scope objects, never using exports to bypass screen limits, never self-approving data export requests, and never continuing to use revoked permissions in a background job.

This lesson presents how to design object-level authorization, field limits, approval flows, transactions, idempotency, and testing for audit-related abuse scenarios.

## 1. Why do audits need their own access policy?

Suppose a support agent is allowed to view an order's status to answer a customer. The order's history also contains pre-adjustment prices, internal remarks, and refund decision details. Permission to view the current order does not automatically authorize reading every field in that history.

Another example is a manager allowed to view changes for their team. If the `/audit/events/{eventId}` endpoint checks only the `MANAGER` role, that person can swap `eventId` to read events belonging to another team. Hard-to-guess UUIDs only reduce enumeration; they do not replace object-level authorization checks.

Distinct actions must be separated:

| Action | What needs control |
| --- | --- |
| Search history | Object scope, time range, filters, cost limits |
| View event details | Permission on the event and related resources |
| View before/after data | Permission down to field groups and sensitivity levels |
| Open attached evidence | Permission on both the record and evidence files |
| View statistics or counts | Row scope before aggregation |
| Export data | Scope, fields, approvals, quotas, permissions at run time and download time |
| Modify audit policies | Dedicated admin privilege and a trail of the change itself |
| Write or correct history | Controlled write path; does not imply read or delete rights |

A UI screen hiding a button does not protect the underlying APIs. The same policy must be enforced server-side for searches, detail views, downloads, background jobs, and every other access path.

## 2. Identifying resources and authorization decision context

An authorization decision can be described with four components:

```text
Decision = authorize(
    principal,
    action,
    resource,
    trustedContext
)
```

- `principal`: authenticated actor, which may be a user or a service.
- `action`: concrete action such as `AUDIT_SEARCH`, `AUDIT_READ_DETAIL`, `AUDIT_EXPORT`.
- `resource`: event, object set, evidence, or export file being accessed.
- `trustedContext`: tenant, relationship to the object, account status, assigned scope, investigation case, and relevant policy version.

### 2.1. Role is an initial condition, insufficient for the final decision

A role like `AUDITOR` may allow using the audit-viewing feature. Data scope still requires checking tenant, object group, assigned cases, and data fields.

Role-based permissions can be combined with attribute- or relationship-based permissions:

```text
allowRead(event, principal) =
    principal has AUDIT_READ capability
    AND event.tenantId == trustedTenant(principal)
    AND principal may inspect event.resource
    AND event.classification is within principal.clearance
```

This is a rule specification, not a license to trust client-declared attributes. `trustedTenant` must be resolved by the server from identity, membership, and selectable context. An `X-Tenant-Id` header or URL parameter is merely an input to verify.

### 2.2. Event creators are not automatically allowed to view the entire event

A staff member might appear as `actorId` in an audit because they once operated on a resource, yet later transfer teams or lose access. The condition `event.actorId == currentUser.id` does not automatically re-grant permission to read historical data.

Similarly, an affected subject is not automatically allowed to view all internal investigative details appearing in the same event. If the product offers user-facing history, define a suitable projection rather than returning raw internal records.

### 2.3. Multi-object events require explicit rules

A money-transfer event can involve two accounts; a group change can involve multiple people. Permission to read one object does not inherently allow seeing everything else.

Two common design patterns exist:

- Allow viewing the full event only when authorized for all involved objects and fields.
- Produce a per-object projection where unauthorized parts are omitted or replaced with policy-safe representations.

Never use "the first object in the list" as the sole basis and return the entire payload. Metadata, display labels, file paths, and before/after diffs can all disclose other objects.

## 3. Invariants to maintain

| Invariant | Example business logic violation |
| --- | --- |
| Every result stays within the actor's allowed scope | Tenant filter exists in the UI but is missing in the CSV download API |
| Detail read permission is never inferred from knowing an event ID | Swapping `eventId` to view another object's history |
| Field data policies apply across all formats | JSON redacts amounts, yet exports still contain raw values |
| Approval binds to the exact request and immutable scope | Approved to export one team, then job edited to whole organization |
| Requesters cannot satisfy independent approver conditions themselves | Using two accounts of the same person to bypass separation of duties |
| Background jobs do not turn old permissions into permanent rights | Permissions revoked, yet job still exports using a broad service account |
| Retries do not spawn extra jobs or consume quota multiple times | Client times out and creates multiple exports of the same data |
| Policies and their change trails are protected | Someone under investigation grants themselves read rights or deletes traces |
| Counts, facets, and API errors do not leak out-of-scope data | Empty result set, yet `totalCount` counts forbidden events |
| Sensitive audit access leaves an appropriate trail | Bulk file downloads without knowing who downloaded or under which permission |

These invariants must hold for direct APIs, admin UIs, workers, support tools, and service-account queries. An "internal" access path can still become a bypass if invoked through user input.

## 4. Enforcing authorization before searching and aggregating

### 4.1. Avoid filtering data after pagination

An error-prone implementation looks like:

```text
rows = repository.search(clientQuery)
page = paginate(rows)
return page.filter(row -> userCanRead(row))
```

This approach can load unauthorized data into the application layer, produce abnormally short pages, return wrong `totalCount` values, and leak information through facets or search suggestions. If the loop checks permissions on only some fields, secondary payloads can still slip through.

Build a query plan already constrained by authorization from the start:

```text
trustedContext = resolveAuthenticatedContext()
validatedQuery = validateAndNormalize(clientQuery)
readPlan = authorizeAndBuildReadPlan(trustedContext, validatedQuery)
page = repository.searchWithin(readPlan)
return projectAllowedFields(page, readPlan)
```

`readPlan` is internal server-generated data. Never accept an `allowedObjectIds` list or permission expression from the client and treat it as a trusted plan.

### 4.2. Illustrating queries with object-level scoping

Suppose each event in the example has one primary object, and the scope table holds at most one active permission row per actor, tenant, and object:

```sql
SELECT
    e.event_id,
    e.occurred_at,
    e.event_type,
    e.object_type,
    e.object_id,
    e.result
FROM audit_event e
JOIN audit_read_scope s
  ON s.tenant_id = e.tenant_id
 AND s.object_type = e.object_type
 AND s.object_id = e.object_id
 AND s.principal_id = :authenticatedPrincipalId
WHERE e.tenant_id = :trustedTenantId
  AND s.can_read_audit = TRUE
  AND (s.expires_at IS NULL OR :decisionTime < s.expires_at)
  AND e.event_type IN (:eventTypeA, :eventTypeB)
  AND e.occurred_at >= :fromTime
  AND e.occurred_at < :toTime
ORDER BY e.occurred_at, e.event_id
```

Values must be bound via the data access library's parameterization mechanism. Sort column names or field names must pass an allowlist, never arbitrary string concatenation from requests. Row limits, time spans, and query execution timeouts must be enforced server-side per the authorized plan.

Here `audit_read_scope` models the authoritative permission source effective at decision time. If it is merely an eventually consistent projection, address permission revocation lag before using it on sensitive read paths. SQL with permission predicates that reads stale permission sources can still yield wrong results.

For multi-object events, replace the single-object predicate in the example with complete rules or a safe projection. The illustrative query also does not return `raw_payload`; detailed data requires its own field policy.

A bug warranting special testing is combining `AND` and `OR` without proper grouping:

```sql
-- Wrong: the event_type = :typeB branch can bypass preceding conditions.
WHERE tenant_id = :trustedTenantId
  AND object_id = :allowedObjectId
  AND event_type = :typeA
   OR event_type = :typeB
```

Express intent properly using grouped conditions or value sets, such as `AND event_type IN (:typeA, :typeB)`. Query builders do not guarantee permission expressions combine safely if the application builds the condition tree incorrectly.

### 4.3. Apply the same scope to derived results

`totalCount`, event-type charts, autocomplete suggestions, and facets must be computed after applying the exact same permission predicates as the list query. Otherwise, users can infer that a hidden transaction, employee, or case exists.

Detail-view APIs should verify tenant and object before returning content. Error response design for nonexistent vs. unauthorized cases should avoid unintended disclosure; exact status codes depend on the API contract. Never include forbidden object names or sensitive payloads in error messages.

## 5. Field-level and evidence-level controls

Row-level permissions answer "which events may be viewed." Field-level permissions answer "which parts of that event may be viewed." Both decisions are necessary.

Example of a price-adjustment event:

| Field | Support staff | Auditor assigned appropriate scope |
| --- | --- | --- |
| Event ID, timestamp, operation type | May view | Allowed |
| Success or failure outcome | May view | Allowed |
| Before and after price values | Only if authorized for pricing data | Per specific permission |
| Internal investigative notes | Typically excluded from support projection | Per case scope |
| Technical actor identifier | Projection needed for support | More detailed if permitted |
| Tokens, passwords, auth secrets | Excluded from audit | Excluded from audit |

This table illustrates separation; real policies must derive from product requirements. Never assume a job title grants access to every category of data.

Implementation principles:

- Prefer field allowlists over taking the entire payload and stripping a few known keys. Newly added fields will not accidentally leak before being reviewed.
- Apply the same projection across JSON, CSV, downloadable reports, notifications, and previews.
- Check nested data, arrays, display labels, and before/after diffs. Redacting a current field while leaving `beforeValue` intact still leaks information.
- Use evidence references with permission checks upon access. A direct download path must never become a bypass around event permissions.
- Do not mask only in the UI. Unauthorized data must not appear in responses or files sent to the user.

Redacting a value also needs clear semantics. Redacted values must not be misread as `null`, empty strings, or "never changed." A response structure explicitly noting a field was omitted from this projection can be used if consistent with policy.

## 6. Designing the read path at the service layer

The following pseudocode outlines the responsibilities of an audit reading service:

```text
readAudit(query, authenticatedContext):
    context = resolveTrustedPrincipalAndTenant(authenticatedContext)
    require context.accountIsActive

    normalized = validateQuery(query)
    policy = loadAuthoritativePolicy(context)
    plan = authorizeSearch(context, normalized, policy)

    require plan.action == AUDIT_SEARCH
    reserveQueryBudget(context, plan)

    rows = searchAuthorizedRows(plan)
    result = projectAllowedFields(rows, plan.allowedFields)

    recordAccessDecisionDurably(
        actor = context.principal,
        tenant = context.tenant,
        action = AUDIT_SEARCH,
        decision = ALLOW,
        policyRevision = policy.revision,
        scopeDigest = plan.scopeDigest,
        resultCount = result.count,
        correlationId = context.correlationId
    )

    return result
```

This is an illustrative algorithm, not complete Java code. Key points to uphold in implementation:

1. The service layer enforces authorization, even when requests have passed a controller security filter. Broad role filters do not replace object-level permissions.
2. Data used to build `plan` must come from controlled permission sources. A user-supplied reason string does not prove investigative authority; if a case code is used, verify permission on that case.
3. Repositories accept internal plans or equivalent safe parameters. Avoid exposing functions easily called with queries omitting tenant conditions.
4. The final response uses the allowlisted fields. Never serialize internal entities that hold broader data directly.
5. If permissions can change while a long query runs, define a decision point. Sensitive read paths may need cancellation or re-verification before returning data; never assume one check at start suffices for every request.

Database-level access controls can add another layer of defense. If passing identity via connection context, ensure it is bound per request and cleared or reset before returning connections to the pool. A database session carrying the wrong tenant can defeat that very defense layer.

## 7. Audit exports are a separate business workflow

Exports aggregate many records into a new resource. Large scope and long execution times require dedicated rules, even when the requester can view individual pages.

### 7.1. Freeze the approved request content

An export request should contain:

```text
ExportRequest:
    jobId
    tenantId
    requesterPrincipalId
    action = AUDIT_EXPORT
    normalizedFilter
    allowedFieldProjection
    timeRange
    dataCutoffOrSnapshotReference
    purposeOrCaseReference
    requestFingerprint
    policyRevisionAtRequest
    state
    version
```

The fingerprint must cover fields affecting export scope and content: tenant, targets, filters, time range, field list, purpose, and data cutoff. Use a canonical representation when computing the fingerprint. Never treat a hash as sufficient if users can still edit both the request and the approval record.

To change scope after approval, create a new request or transition the request back to the approval step via an explicitly defined transition. Never allow modifying an approved job's JSON while keeping state `APPROVED`.

Data cutoffs need concrete semantics. A business-event timestamp does not automatically guarantee late-arriving records are included. If a reproducible dataset is needed, use an appropriate snapshot or watermark for the store and document how it is interpreted.

### 7.2. State machine preventing approval bypass

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: Valid permissions and approval conditions
    PENDING --> REJECTED: Rejected
    PENDING --> CANCELLED: Request cancelled
    APPROVED --> RUNNING: Worker re-verifies permissions and scope
    APPROVED --> CANCELLED: Cancelled or no longer eligible
    RUNNING --> READY: Completed and artifact published
    RUNNING --> CANCELLED: Stopped per handling rules
    READY --> EXPIRED: Download expired
    READY --> REVOKED: Download permission revoked per policy
```

Do not allow clients to set `state = READY` directly or invoke worker endpoints to bypass `APPROVED`. Transitions are server-controlled and version-checked.

If the request requires an independent approver, verify the real human identity or canonical identifier used by the system for that rule. Two accounts or two roles belonging to the same person do not create two independent parties. Furthermore, the approver must hold permissions for the right tenant and export scope.

Approval should bind to `requestFingerprint` and request version. Within one transaction, the system checks current state, independence rules, and approval permission, then persists the state transition and corresponding event. Use row locks or version-conditioned updates; if mismatched, emit no success event.

When dispatching a job run command, write an outbox record in the same transaction as the state transition. Workers handle duplicate messages using job ID and stored state, never creating extra artifacts merely because a single approval was redelivered.

### 7.3. Do not let service accounts expand requester permissions

Workers often possess technical permissions to read the audit store. Those permissions serve execution, not exporting arbitrary data based on client parameters.

When execution starts, the worker must load the saved request and verify:

- State, version, and fingerprint still match the approval.
- The requester remains active and still holds permissions for the relevant scope under current policy.
- Approval conditions remain satisfied per product rules.
- Execution scope and field projection are no broader than what was approved.
- Quotas, expirations, and job security conditions remain valid.

Delegation context must bind to requester, tenant, job, and action. Never let an arbitrary `requesterId` string turn a service identity into someone else's access rights. Nor should long-lived user login tokens be stored merely to keep a worker running.

For long-running jobs, define additional permission checkpoints or cancellation signals. A design may require checks both at execution start and before artifact publication. If a special case uses a policy snapshotting permissions at approval time, that must be an explicitly defined rule—never an accidental side effect of workers reading stale caches.

### 7.4. Artifact download permissions are checked separately

Export files must maintain protection matching their contents. Knowing `jobId` or a file path is insufficient to download.

Download endpoints must authenticate the user, tenant, artifact permission, and whether status still allows downloading. Storage buckets should remain private. If using time-limited signed URLs, understand revocation limits: an already issued URL may remain usable until expiry if the storage system does not support early invalidation as used.

If permission checks are required on every download, use an authenticated download gateway that re-checks artifact state. Short lifetimes narrow the risk window of temporary URLs without creating continuous permission checks on their own.

Revoking download permission does not retrieve copies the user already finished downloading. Logs should distinguish granting download access, starting transfer, and completing transfer as observed by the server, rather than asserting the user read the content.

## 8. Idempotency, quotas, and caches must not become bypasses

### 8.1. Idempotent export creation

A unique constraint can be defined:

```text
UNIQUE (tenantId, requesterPrincipalId, idempotencyKey)
```

Inside the job-creation transaction:

1. Check current permission for the request.
2. Find or claim the idempotency slot via the unique constraint.
3. If same key and same fingerprint, return stored result per current permissions without creating a new job.
4. If same key but different fingerprint, reject as conflict.
5. If new request, create job, record quota usage, and save receipt in the same transaction or an equivalent consistent mechanism.

Never skip authentication or authorization checks merely because a receipt is found. A retry after losing permissions must not use a receipt to read metadata or download artifacts outside current scope.

Quotas are also business invariants. Two concurrent requests must not both read "one slot left" and create two exports. Use conditional updates or proper locking, and define clearly when cancelled or failed jobs refund quota. Idempotency does not replace per-user, per-tenant, or data-volume limits.

### 8.2. Caches and cursors must retain permission context

Caching results solely by URL or filter can serve person A's data to person B. Cache keys must reflect tenant, actor or proven-equivalent permission class, scope, field projection, and relevant versions.

Policy version in a cache key is insufficient if membership permissions change without incrementing that version. Invalidation mechanisms must cover the factors actually determining permissions, or sensitive read paths must re-check against authoritative sources.

Pagination cursors are not authorization tickets. Cursors must be tamper-protected and bound to appropriate context such as tenant, normalized query, and sort order. The server must still check current permissions when using a cursor. A validly signed cursor never restores revoked access.

Cases where permissions change between pages need clear rules: rebuild scope, deny and require restarting, or follow another product-defined behavior. Never continue with stale permissions simply because page one was allowed.

## 9. Recording trails of audit access itself

Audit access logs help detect abuse of investigative features. They are distinct from the original business events the user is viewing.

An access decision record may include:

| Group | Illustrative information |
| --- | --- |
| Identity | Authenticated actor, delegating actor if any, service type |
| Scope | Tenant, resource type, job ID, or digest of query scope |
| Action | Search, view details, approve, export, download evidence |
| Decision | Allow or deny, safe reason code |
| Basis | Policy version, assigned case, approval reference |
| Observed outcome | Prepared result count, artifact ID, transfer status if known |
| Correlation | Request ID, correlation ID, recording timestamp |

Do not copy the entire returned dataset into the access log. Search filters can also hold sensitive data; consider storing sanitized structures, references, or fingerprints instead of raw search strings. Never log tokens or session cookies.

Use structured data rather than string-concatenating logs from user-entered reasons. Controlling newlines, lengths, and text fields reduces log-line spoofing or viewer corruption.

### 9.1. Distinguish what the system knows from what it guesses

An `ALLOW` record proves the system permitted access at decision time. A `RESPONSE_PREPARED` record proves data was prepared. If the process crashes or the connection drops, do not assert the client received and read all data.

For sensitive access paths, durable trail persistence can be required before returning data or granting download rights. If the central log receiver is unavailable, a durable local queue or outbox can be part of the design; in-memory-only logs do not satisfy that requirement. Blocking, waiting, or continuing rules must be defined per operation type and auditability requirements.

### 9.2. Avoid infinite audit-logging loops

Reading audits must produce traces, yet the trace-writing service must not re-trigger the same read flow and loop infinitely. Separate internal write paths, event types, and service permissions with explicit purpose.

Never allow clients to set `internal = true` to disable access auditing. Only trusted components may use internal write paths. Logs of audit access and policy changes also require their own read permissions, as they can disclose active investigations.

## 10. Protecting administrative rights and audit write paths

Read permissions, event-creation permissions, and audit-store administration rights must be separated. A service writing business events does not necessarily need to read all history. An auditor with read permissions does not necessarily hold rights to change retention periods or edit authorization policies.

For sensitive administrative operations:

- Enforce permissions on the exact tenant or platform scope; never use an empty tenant as a wildcard to "view everything."
- Record policy changes, operator, basis, and before/after versions as required.
- Apply independent approval conditions where workflows require them, especially when changes can expose or lose evidence.
- Maintain a clear-semantics history correction path; never turn admin rights into an unlogged arbitrary edit or delete API.
- Control database accounts, support tools, and analytics replicas as well, since a secure API cannot protect an overly permissive replica.

Emergency access, if required by the product, must be a scoped, time-bounded workflow with a verified reason and audit trail. It must never be a query parameter toggling permission checks off. Emergency state changes must also be protected so the accessing user cannot self-extend or widen access.

On write paths, actor identity, tenant, and correlation IDs must come from trusted context or authenticated source events. If a user supplies `actorId` and the system logs it verbatim, the audit record may appear valid while attributing actions to someone else.

## 11. Testing abuse scenarios

Tests must observe responses, retrieved or returned rows, job state, artifacts, quotas, and decision logs. HTTP 403 is insufficient if a file was already written to a public download location prior to returning the error.

| Scenario | Test method | What to prove |
| --- | --- | --- |
| Cross-tenant bypass | Swap tenant in header, query, path, or job | Cannot read, count, or export data outside valid tenant |
| Cross-object bypass | Know another object's `eventId` and call detail endpoint | Event ID does not substitute for permission; no payload or evidence leaked |
| Actor abuse | Search all events with own `actorId` after losing team access | Read permission not restored merely for having been the actor |
| Aggregation leakage | Compare list with counts, facets, and suggestions | Derived results enforce the same permitted scope |
| Condition grouping bug | Combine tenant with multiple filter `OR` branches | No branch bypasses permission predicates |
| Sensitive field leakage | Compare JSON, diffs, CSV, and evidence downloads | Consistent field projection, no leakage via nested data |
| Multi-object event | Hold access to only one side of an event | Enforces whole-event rule or safe projection accurately |
| Approval bypass | Call job execution endpoint directly or set state in request | No state transitions outside state machine |
| Self-approval | Requester uses another account or role of same identity | Does not bypass workflow independence requirements |
| Edit scope post-approval | Change job filter, projection, or data cutoff | Old approval invalid for new content |
| Revocation while pending | Revoke permission after APPROVED, before worker runs | Worker does not export using broad service identity |
| Revocation at download | Revoke permission after READY, before download call | Download endpoint re-checks; issued URL behaves per design |
| Concurrent retries | Multiple export creation requests with same key and fingerprint | One job, one receipt; quota never multiplied or exceeded |
| Reuse key with different content | Keep key while changing target or export fields | Conflict rejected; old job not expanded |
| Approval vs. cancel race | Run both commands on same version concurrently | Only valid transition wins; event matches committed state |
| Cache permission bug | Two users or two tenants use identical filters | No data shared across unverified-equivalent permission classes |
| Stale cursor | Reuse cursor after losing permissions or changing tenant | Cursor does not restore access or switch scope |
| Trail write interruption | Inject failure at chosen log or outbox boundary | Block/wait/continue follows contract; never claims durable write prematurely |
| Internal bypass | Invoke worker, support tool, or replica query with spoofed scope | Every execution path preserves tenant and object authorization |

For concurrency tests, synchronize requests so they genuinely contend on the same initial state. Then compare job counts, versions, receipts, quotas, and events. For revocation tests, control timing before execution, before publication, or before download to verify the exact chosen boundary.

Denied attempts may generate separate security logs. Expecting "no unauthorized changes" does not mean erasing traces of the attack attempt.

## 12. Criteria for a complete design

An audit access control design must answer with concrete rules and data:

- Who may perform each action, on which objects, and view which fields?
- Do tenant and object predicates carry through search, count, detail, evidence, export, and download?
- Which scope and version does approval bind to, and which edits require re-approval?
- At which milestones are permissions checked during long jobs or revocations?
- Do retries and concurrent requests preserve consistent state, quotas, and trails?
- Do access logs accurately describe what the system observed without duplicating extra sensitive data?
- How are accounts able to alter policies or touch the audit store controlled and monitored?

When these questions have verifiable answers, audits support business investigations while avoiding becoming an unauthorized data-access channel or a tool for concealing abuse.
