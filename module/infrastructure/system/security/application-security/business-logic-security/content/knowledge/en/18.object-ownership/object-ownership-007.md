# Ownership denial response

## 1. Proper denial must protect both data and actions

A user alters an ID in the URL to edit someone else's draft. The API returns an error, yet the message states the owner's full name, email address, and draft status. In another version, the API returns `403` after already updating the data. Neither is safe denial behavior.

**Ownership denial response** is how the system responds and halts processing when the caller lacks the required ownership relationship or access basis for an object.

A complete contract must guarantee:

- No unauthorized business action is executed.
- No object, owner, or data outside what the caller may know is disclosed.
- No automatic owner reassignment, impersonation, or use of broader service privileges to complete the request.
- Policy denials are distinguished from states where the relationship cannot yet be evaluated.
- Operational trails exist without placing secrets into responses or unprotected logs.

In business logic security, ownership is only one authorization basis. Even an owner may be barred from self-approving, editing finalized records, or re-executing a disbursement. Conversely, a non-owner may still view or act under a valid grant.

## 2. When must the system actually deny?

### 2.1. Not being the owner does not guarantee having no permissions

Do not implement every action with the rule:

```text
actorId differs from ownerId → deny all
```

A policy may permit the owner, team members in an appropriate role, users with shared grants, or verified delegates. Administrators are also permitted only within their designed administrative scope, not granted every permission by default.

Example:

| Caller's relationship | View | Edit draft | Transfer owner | Approve |
|---|---|---|---|---|
| Direct owner | May be allowed | May be allowed | Per separate transfer authority | Not granted automatically; may be barred from self-approval |
| View-only shared user | Within grant scope | No | No | No |
| Delegate with edit permission | Within delegation scope | When grant and state permit | Not inferred | Per separate policy |
| No valid relationship or grant | No for private resources | No | No | No |

This table illustrates an example policy, not a universal default.

Deny only after evaluating all access bases accepted by the action's policy. Never use ownership to invalidate a valid sharing mechanism, and never use a narrow sharing grant to expand into owner privileges.

### 2.2. Resolved and unauthorized differs from unable to evaluate

| Situation | Meaning | Behavior for the requested command |
|---|---|---|
| Owner known and actor lacks required relationship/grant | Basis for denial exists | Do not execute |
| Invalid owner reference | Insufficient data to apply normal policy | Do not assign caller as owner |
| Cannot resolve mandatory principal or membership | Required identity not established | Do not fail open |
| Relationship or policy store temporarily failing | Cannot evaluate a mandatory condition | Do not execute; report appropriate error |
| Valid grant exists for the specific action | Does not need to be direct owner | Proceed to state and business checks |

Never use an owner-loading error as an excuse to conclude "there is no owner so anyone can edit." Nor should every timeout be masked as a normal `NOT_OWNER` decision, as that hides operational outages.

## 3. Choosing responses based on permission to know existence

### 3.1. 401, 403, and 404 serve different situations

| Situation | Typical response | Applicability condition |
|---|---|---|
| Action requires identity and caller is not validly authenticated | `401` | Per authentication mechanism contract |
| Caller may know the object exists yet lacks action permission | `403` | May explain within permitted disclosure limits |
| Private object does not exist within known scope | `404` | Used consistently to hide out-of-scope existence |
| Authorized user operates on stale version/owner revision | `409` | Return details only after verifying permission to know |
| Mandatory dependency fails | Service error such as `503` or suitable internal error | Do not leak object data in error content |

A public-resource read API may not require login. Do not mechanically return `401` for every request lacking an owner identity.

When using `401`, match the API's authentication scheme. Never use it to force an authenticated user into infinite retries when the true cause is lack of permission on the object.

### 3.2. Example for private resources

Suppose policy states out-of-scope users must not learn whether a draft exists. Both nonexistent IDs and other users' IDs can share the same response contract:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store

{
  "code": "RESOURCE_NOT_AVAILABLE",
  "message": "Resource not found within your access scope.",
  "correlationId": "req-4a81"
}
```

Never add `actualOwnerId`, owner email, document title, or object processing status to this response.

### 3.3. Example when viewing is allowed but editing is not

Someone with a view-only grant is already permitted to know the object exists. When they try to edit, `403` with a code like `ACTION_NOT_ALLOWED` may be appropriate.

The message may explain that current permissions do not include editing. There is no need to expose internal role configurations, identities of who can grant permissions, or the full list of owners.

Choosing `403` versus `404` depends on disclosure policy rather than a one-size-fits-all formula across all objects. Consistency across endpoints, responses, and returned data is what matters.

## 4. Preventing leaks via bodies, headers, and secondary read paths

### 4.1. An error message can become a data-probing API

The following responses leak unauthorized information:

```text
You are not the owner. This record belongs to Nguyen A.
Document exists, but the owner is currently locked.
Finance department's request is awaiting payment of 80 million.
Please sign in with email a***@company.example.
```

Even a partially masked email hint can help link an object to a person. Only provide such information if policy intentionally permits it—never as a default debug detail.

A generic hint to double-check the active account or contact a published support channel suffices without confirming which account is the owner.

### 4.2. Check before conditional responses and file-download redirects

Protect more than `200` responses. `HEAD` requests, range downloads, status queries, thumbnails, and file-download paths must also enforce corresponding permissions.

Specifically, never return `304 Not Modified` or redirect to a file-download URL solely because an ETag or cache key matches before checking current permissions. A user who switched accounts or lost ownership must not use this path to retrieve private content from an unauthorized context.

If time-limited download URLs are used as capabilities, document the scope and revocation limits of the URL itself. Issued URLs may remain usable until expiry if the mechanism does not re-check; never claim immediate ownership revocation while issuing standalone valid capabilities.

### 4.3. Search, counts, and parent–child relationships

An endpoint returning a safe `404` can still leak information if search endpoints expose owner names, count endpoints return totals, or child-line paths skip parent object permissions.

Inspect lists, autocomplete suggestions, history, evidence, exports, and job status endpoints. Permission to view a summary row does not implicitly grant permission to download full underlying documents.

### 4.4. Response differences go beyond status codes

When intentionally hiding existence, check error structure, unnecessary length differences, headers, links, and meaningful processing time differences. Never claim switching status to `404` eliminates every inference channel.

Adding a fixed artificial delay to every error is not necessarily required. Prioritize non-leaking designs, consistent execution paths, and testing for exploitable differences in the real system.

## 5. Zero business side effects in the denial branch

### 5.1. Check permissions before mutating or emitting side effects

A proper flow establishes tenant, object, relationship, and action permission before persisting changes or dispatching outbound commands.

Never execute in this order:

```text
update draft
→ emit event
→ check whether actor is owner
→ return 403
```

An error response cannot recall an emitted event or an already executed network call. A local transaction also does not automatically roll back external side effects.

### 5.2. Which writes can still be valid?

Denial audits, rate-limit counters, or request traces may be written by design. Therefore, verify that no unauthorized business mutations occurred, rather than asserting the entire database is untouched.

For a blocked edit command, fields such as state, owner, basis, business content, and effective decision sets must preserve invariants. Never reassign the owner to the caller to "fix a permission error."

### 5.3. Never fall back to broader privileges

After a denial, never automatically retry with a service token, admin account, or an owner-check-bypass mode. That turns the system into a proxy executing actions the caller has no authority to perform.

If an administrative or delegation workflow legitimately exists, it must be an explicitly authorized and audited action. Never infer that authority simply because the original request failed.

### 5.4. Never return fake success

For a single command, returning `200` and silently dropping the update misleads the client into thinking the change was saved. Returning "queued" while knowing the caller lacks permission is equally misleading unless a specific contract dictates it.

This differs from list APIs that return only permitted objects. An empty list can be a valid successful query; a forbidden edit command requires a clear outcome.

## 6. Java illustration for a command hiding existence

This example uses the policy: a private draft can be edited only with a valid relationship/grant; out-of-scope callers must not learn whether the object exists. Dependencies represent application contracts, not library APIs.

```java
enum AccessResult {
    PERMIT, DENY, INDETERMINATE
}

DraftReceipt changePurpose(
        UUID routeTenantId,
        UUID expenseId,
        ChangePurposeCommand command) {

    Actor actor = identity.requireAuthenticatedActor();
    TenantContext context = tenantAccess.requireVerifiedContext(
            actor, routeTenantId);
    validateShape(command);

    return transactions.required(() -> {
        ExpenseRequest expense = expenses
                .lockByTenantAndId(context.tenantId(), expenseId)
                .orElseThrow(ResourceNotAvailable::new);

        AccessDecision decision = accessPolicy.evaluate(
                context, "EDIT_DRAFT_PURPOSE", expense);

        switch (decision.result()) {
            case PERMIT -> { }
            case DENY -> throw new ResourceNotAvailable();
            case INDETERMINATE -> throw new AuthorizationUnavailable();
        }

        expense.requireState(ExpenseState.DRAFT);
        expense.requireExpectedVersion(command.expectedVersion());

        int changed = expenses.updatePurpose(
                context.tenantId(), expense.id(), expense.version(),
                expense.ownerReference(), command.validatedPurpose());
        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        DraftReceipt result = new DraftReceipt(
                expense.id(), expense.version() + 1);
        audit.appendDraftChanged(context, expense, decision, result);
        return result;
    });
}
```

Contracts that must be implemented properly:

- Tenant context is verified server-side, never taken from self-asserted roles or memberships.
- Policy evaluates stored owner, valid sharing/delegation, and action permission—not merely an owner ID sent in the body.
- No update branch executes before permit.
- The update binds tenant, ID, version, state, and owner basis as implemented.
- Failures roll back the transaction per contract; never catch and commit partial updates.
- `ResourceNotAvailable` maps to an existence-hiding response under this policy; other applications may choose `403` when the caller may know the object exists.
- Dependency errors are handled as insufficient basis to permit, never faking a permit or swallowing errors as success.
- Denial audits live in an appropriate mechanism outside the rolled-back business unit; responses need not reveal the true owner.

Type and method names merely express contracts. Tests are needed to prove repositories, transactions, and mappers actually uphold those conditions.

## 7. Ownership changes between check and update

### 7.1. One read does not grant lasting permission

Suppose An opens a draft while serving as owner. Later, ownership transfers to Binh. An's stale browser tab submits an update.

The server must apply policy against protected current evidence rather than trusting an `isOwner` flag the client received earlier. If policy prohibits former owners from editing, the command must be blocked or return a conflict per contract—never silently update under old privileges.

Locks or versions must cover ownership changes. If relationships reside in a separate table, every mutation path must participate in the corresponding protocol.

### 7.2. Do not reveal the new owner via conflict errors

The user may need to be told the data is no longer available or state has changed. That does not permit returning the identity of the new ownership recipient.

If the actor still holds view permission after handover, appropriate details may be returned. If view permission was lost, follow disclosure policy again; never assume anyone who once owned an object may learn about all subsequent changes.

### 7.3. Caches and previously issued data

Permission/response caches must bind tenant, actor, action, and required relationship versions. A stale permit must not be reused past freshness guarantees after ownership transfer or grant revocation.

The server cannot recall bytes already validly downloaded earlier. Current controls aim to block new unauthorized access or mutations while managing client caches by design to prevent cross-account display on shared devices.

Never claim immediate revocation if caches, tokens, or capability URLs remain accepted without live checks.

## 8. Retries, idempotency, batches, and async work

### 8.1. An idempotency key is not an ownership certificate

Knowing a key must not allow claiming another principal's success response. Before returning a saved result, verify identity, tenant, and current permission to receive the result per contract.

The replay branch neither re-executes the mutation nor demands the old source state still match as if it were a new command. Yet it also never skips access control.

If ownership changed after initial success, policy must clarify whether the former owner can still receive the old receipt and which fields are included. Never return a full sensitive snapshot solely because they once had access.

### 8.2. Batches must return per-scope outcomes

A batch may mix caller-owned objects, shared objects, and unauthorized IDs. Check every element rather than inferring from the first.

If all-or-nothing, a blocked item must not leave earlier items committed contrary to contract. If partial processing is supported, outcomes must be clear, and errors for unauthorized items must not leak owners or confirm existence contrary to policy.

### 8.3. Exports, job statuses, and downloadable artifacts

An export job valid at creation time does not let anyone knowing the job ID download the output. Status, cancel, and artifact-download endpoints require corresponding permissions.

Determine access based on the job requester, current resource owner, or an accepted scoped grant. Never let a worker use broad privileges and then expose artifacts behind merely hard-to-guess IDs.

### 8.4. Already triggered operations must not be erased from history

A newly denied request does not prove an earlier operation never ran. If a payment or external side effect was already dispatched, an authorized service must still reconcile it per workflow.

Never delete an operation or auto-reverse it solely because current ownership changed. Compensation actions require separate conditions and authority; the caller's permission to view outcomes is checked independently.

## 9. User experience after being blocked

Messages should be brief, actionable, and never promise data was saved. A correlation ID can be provided for support lookup without naming the true owner.

### 9.1. Do not trigger an access-request flow as a hidden side effect

If the product has a request-access feature, make it an explicit action with its own contract and anti-abuse rate limits. Never automatically notify the owner whenever someone probes IDs, as that enables spam and leaks relationships.

A public support path may be shown generically. It is unnecessary to return the name or email of someone who can grant access.

### 9.2. Keep user-entered input within scope

When a command is blocked, the UI may retain text the user typed so they do not lose work, if permitted by device and data policy. Never fetch private data from the object to merge into a new copy.

Never automatically create a replacement object, reassign ownership, or write the draft to another resource just to make the error disappear. Those actions require explicit user intent and separate permissions.

### 9.3. Switching accounts or tenants must re-verify context

An application may let users switch between accounts/tenants they are permitted to use. The server still re-evaluates requests under the new context; never treat client hints as proof of ownership.

Clearing or partitioning UI caches on account switch avoids displaying stale loaded data across contexts. That supports user experience; it does not replace server checks on subsequent requests.

## 10. Auditing and observing denials

Internal logs can distinguish out-of-scope objects, unmet relationships, expired grants, broken mappings, or unavailable dependencies. Public responses need not carry that same detail.

Useful fields include:

- Actual principal, verified tenant, and action.
- Object reference within permitted logging scope.
- Owner/reference version and evaluated relationship basis when needed for investigation.
- Evaluation result, reason code, policy version, and correlation ID.
- Whether a related operation already existed prior to the attempt.

Never log credentials, tokens, or entire objects just to explain a single blocked request. Log-viewing tools also need proper access controls because owner references and sharing relationships can be sensitive data.

### 10.1. Denials must leave a trail after rollback

Success audits can commit in the same transaction as the change. Denial audits need a suitable mechanism so they are not lost when the business transaction rolls back.

If auditing fails, the unauthorized action must still not execute. Error reporting or log recovery follows operational requirements and must never turn into a fail-open allow.

### 10.2. Monitoring ID probing and misconfigurations

Repeated accesses to unauthorized IDs may indicate resource probing, or simply stale links after an ownership transfer or sync bug. Grouping by cause helps distinguish them.

Rate limits, log aggregation, and alerts must protect operational resources. Never let log throttling alter authorization decisions or drop mandatory events unintentionally.

## 11. Testing responses and side effects

| Scenario | Expected behavior |
|---|---|
| Stranger changes ID in URL to a private draft | Cannot view/edit; does not leak owner |
| Missing credentials for authenticated action | Proper auth response; no side effects |
| User with view-only grant attempts edit | Action denied; not mistaken for owner |
| Delegate with valid edit grant | Permitted flow succeeds; avoids blocking all non-owners |
| Different-tenant user submits real ID | No tenant/owner leak or data mutation |
| Broken mapping or relationship store failure | No owner fallback or fail-open allow |
| Client spoofs `ownerId`, `isOwner`, `approvedBy` | Does not alter server-side authority basis |
| `HEAD`, ETag/304, range, or file-download redirect | Does not bypass permission checks on secondary paths |
| Response cache shared across two accounts | Never serves one account's data/results to another |
| Owner changes after client opens page | No mutation based on stale relationship violating guarantees |
| Replay after losing permission to view result | Does not leak sensitive response solely from valid key |
| Batch mixing nonexistent and unauthorized IDs | Outcome matches contract; leaks no disallowed differences |
| Worker/export returns artifact via job ID | Appropriate permission check on result retrieval |
| Audit or mandatory write fails | Unauthorized business changes do not commit |

### 11.1. Comparing responses properly

When policy hides existence, compare status codes and normalized structure/content between nonexistent and unauthorized cases. Correlation IDs may differ; do not demand byte-for-byte equality when valid dynamic fields exist.

Verify the absence of owner names, emails, titles, amounts, storage keys, or private URLs. Evaluating meaningful timing differences requires proper statistical methodology; a single measurement does not prove the absence of a side channel.

### 11.2. Checking business projections

After a denial, confirm that owner, state, business versions per contract, content, approvals, and operations did not change unauthorizedly. Verify no event authorizing side effects was recorded unintentionally.

Do not assert the entire database is untouched if denial audits or rate limits were validly written. Observe outbound integration ports to detect effects dispatched before an error response.

### 11.3. Positive tests and controlled races

Both valid owners and non-owners with valid grants must succeed within their allowed scopes. This catches overly broad denial policies.

Coordinate two transactions where one reads the owner and the other transfers ownership or revokes a grant to verify consistency guarantees. For locks, versions, and transactions, integration tests against the deployed database engine carry far more weight than mocking an `isOwner` boolean.

## 12. Denial contract self-review

Before considering an endpoint's ownership protected, answer:

1. Does action authorization consider valid sharing/delegation, or only direct owner checks?
2. Is the caller permitted to know the object and owner exist?
3. Do status codes, bodies, headers, conditional responses, and secondary download paths uphold the same disclosure policy?
4. Is the deny branch truly free of mutations, event emissions, and outbound side effects?
5. Could missing mappings or dependency errors accidentally fail open?
6. Do owner changes, caches, replays, or async jobs leave paths open to stale privileges?
7. Does the UI accurately report the operation failed without auto-reassigning ownership or escalating rights?
8. Does auditing retain sufficient evidence across rollbacks without exposing sensitive data?

A proper ownership denial response halts unauthorized actions and discloses only information the caller is entitled to know. That guarantee must hold across every read, write, retry, and asynchronous path—not just in a single HTTP status code.
