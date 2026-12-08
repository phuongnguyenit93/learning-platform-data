# Entitlement scope: limiting the scope of granted rights

## 1. Having an entitlement is not enough to do everything

In the **Entitlement Rules** chapter, entitlement scope is the applicability boundary of a right granted by the system to a customer, user, or other subject. That scope answers: **who may use which capability, on which resources, in what context, and within what limits**.

For example, an organization purchasing report export does not mean every member of the organization may export every project. Someone granted the feature for project P1 also does not automatically gain the right to use it on project P2 or in another tenant.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business rules against unauthorized operations, parameter tampering, skipped confirmation steps, and duplicate requests. The models and policies below are hypothetical for an illustrative product, helping turn an entitlement promise into enforceable and testable conditions.

After this lesson, you need to:

- Express entitlements using multiple scope dimensions rather than a single `isPremium` flag.
- Distinguish entitlements from role-based permissions and object-level permissions.
- Avoid combining incompatible entitlement fragments to create broader rights.
- Enforce scope across APIs, data queries, background jobs, quotas, and revocation.
- Test scope-escalation scenarios within the same tenant and across tenants.

## 2. Separating distinct decision layers

A request typically passes through multiple condition layers:

| Layer | Question | Example |
| --- | --- | --- |
| Authentication | Who is the caller and are their credentials still valid? | User U17 is logged in |
| Membership or delegation | Is the caller permitted to act within this tenant and on behalf of this subject? | U17 is still a member of organization A |
| Object-level permission | Is the caller allowed to perform the action on the specific resource? | U17 has permission to read project P1 data |
| Entitlement | Which product capabilities has the subject been granted and under what scope? | License permits report export in P1 |
| Business constraints | Do validity period, quota, and state still permit it? | Right has not expired and export budget remains |

In this lesson's model, a request is permitted when **all mandatory layers pass**. An administrative role does not automatically create a product license, and a product license does not automatically grant permission to read out-of-scope data.

Do not conflate entitlements with adjacent concepts:

- **Feature flags** control how a feature is rolled out or displayed. Enabling a flag does not replace server-side authorization checks.
- **OAuth scopes** or token claims describe an access scope recognized by the token mechanism. They are not inherently the current source of truth for licenses, quotas, or membership.
- **Subscription status** indicates contract lifecycle. An `ACTIVE` subscription does not sufficiently express features, resources, and beneficiaries.
- **Hiding a UI button** improves UX appropriateness but does not prevent calling the endpoint directly.

Entitlements may come from paid contracts, trials, promotions, special grants, or other authoritative workflows. What must be protected is the valid grant source and the scope of the right, not merely checking whether payment occurred.

## 3. Running scenario

Suppose a data analytics platform has two tenants, A and B. Within tenant A, user U17 can read both P1 and P2, but the data export entitlement is granted only for P1.

| Component | Illustrative value |
| --- | --- |
| Calling subject | U17, currently a member of tenant A |
| Feature | `REPORT_EXPORT` |
| Action | `EXPORT_CSV` |
| Resource scope | Project P1 and reports currently belonging to P1 |
| Beneficiary | U17 under an active license allocation |
| Validity period | From the start of 2026-12-01 until before the start of 2027-01-01 |
| Period boundary time zone | `Asia/Ho_Chi_Minh` |
| Quota | 1,000 rows per quota window for this allocation |
| Grant source | Recorded contract and grant version |

Expected outcomes:

- U17 exports a valid report belonging to P1: may be permitted if all other conditions remain satisfied.
- U17 changes `projectId` to P2: blocked, even though U17 has read permission on P2.
- U17 switches to a project belonging to tenant B: blocked by tenant boundary and object-level permissions.
- U17 sends another person's `subjectId` who has a broader license: must not use that identity without valid delegation.
- U17 re-submits the same export command: must not cause multiple quota deductions for the same business effect.

In the example, quota is counted on rows accepted for export. The exact counting method must be defined by the product; do not use a client-reported number to determine consumption.

## 4. Dimensions of entitlement scope

A grant can be represented conceptually as:

```text
Grant = {
  tenant,
  beneficiary,
  feature,
  allowed_actions,
  resource_scope,
  valid_interval,
  context_constraints,
  quota_policy,
  source,
  status,
  version
}
```

Each dimension requires clear semantics:

| Scope dimension | Question to answer | Common mistake |
| --- | --- | --- |
| Tenant | Which organization does the right belong to? | Looking up only by `grantId`, omitting the tenant condition |
| Beneficiary | Granted to which user, group, organization, or service account? | Using someone else's license simply by knowing its ID |
| Feature and action | Allowed to view, create, export, or administer? | Having permission to view reports but being allowed to export all data |
| Resource | One object, one project, or the entire tenant? | Empty `scopeId` interpreted as all resources |
| Time | When does it start, when does it end? | Using an old token after the entitlement expires |
| Context | Are there environment, channel, or usage-type restrictions? | Using a sandbox grant to execute in production |
| Quota | How much may be used and within what window? | Changing the request key to obtain a fresh budget |
| Source and state | Where was the right granted from, and is it still valid? | Retaining rights from a revoked source |

Not every product needs every dimension. However, any dimension that does not apply must still have an explicit representation and defined default, rather than letting missing values accidentally widen privileges.

### 4.1. Never turn missing values into global rights

One way to represent resource scope is:

```text
RESOURCE: a specific object
PROJECT: a project and a subset defined by policy
TENANT_ALL: all eligible resources within a tenant
```

`TENANT_ALL` must be an explicit choice created by an authoritative granting flow. Do not use `resource_id = null` to mean "maybe unconfigured or maybe entire tenant". If scope is unreadable, mismatched, or missing required data, the decision must deny according to the chosen policy.

### 4.2. Dynamic scope versus fixed resource sets

"Reports currently belonging to P1" is a dynamic scope: new reports in P1 can be covered, while reports moved out are not. "List of reports R1, R2" is a fixed set.

These two approaches behave differently when resources are added or moved. The system must record which approach is in use. Do not store project display names as authorization boundaries; names can change or collide. Use authoritative identifiers and resource relationships.

## 5. Combination rules and scope-splicing flaws

In a simple policy, the decision can be written as:

```text
ALLOW = mandatory_conditions
        AND exists grant g:
            active(g)
            AND subject_matches(g, caller)
            AND feature_matches(g, requested_feature)
            AND action_matches(g, requested_action)
            AND resource_matches(g, target)
            AND time_matches(g, server_time)
            AND context_matches(g, execution_context)
```

`mandatory_conditions` include tenant boundaries, membership, object permissions, and global blocking conditions. In this model, a global block such as a suspended account is not bypassed merely because another grant is found.

### 5.1. Dimensions of the same grant must be checked together

Suppose U17 has two grants:

| Grant | Action | Scope |
| --- | --- | --- |
| G1 | `EXPORT_CSV` | P1 |
| G2 | `VIEW_REPORT` | P2 |

What is allowed is the union of two complete permission sets: exporting in P1 or viewing in P2. One must not take the action from G1 and the resource from G2 to infer export permission in P2.

An erroneous check often looks like:

```text
Is there any grant for EXPORT_CSV? Yes.
Is there any grant covering P2? Yes.
Therefore allow exporting P2.     # Wrong: the two conditions come from two different grants.
```

This flaw commonly appears when a service merges separate `features` lists and `resources` lists, losing the relationship between them.

### 5.2. Some permission layers are intentionally combined

Not every condition must reside in a single grant row. For instance, product design may grant the export feature organization-wide, then use object permissions to determine which projects each user may export. That is a valid combination if policy explicitly specifies:

```text
Feature entitlement for tenant A
AND U17's entitlement eligibility
AND U17's EXPORT permission on P1
```

What must be avoided is arbitrarily splicing together entitlement fragments that do not share the same semantics. The data model and evaluator must preserve which combinations are intentionally allowed.

### 5.3. Multiple sources do not automatically add quotas together

Two grants covering the same action may come from a trial and a paid contract. Rules must specify source selection, source precedence, whether budgets may be pooled, and which source is deducted first.

If one grant is selected for execution, record that identifier in the command and consume its exact budget. Do not check quota on G1 while deducting from G2, and do not pick a fresh grant on each retry to bypass limits.

If pooling is permitted, the set of pooled sources must be restricted to the exact same tenant, feature, validity period, unit, and policy. Do not combine quotas from different tenants or different periods merely because they share a feature name.

## 6. Granting, inheritance, and delegation must preserve limits

### 6.1. Do not let clients self-expand grants

Endpoints that grant or modify rights must verify that the issuer has authority to create that exact grant type and scope. Permission to use a feature does not automatically allow granting it to others.

Clients must not decide authoritative fields such as:

```text
tenant_id, issuer_id, source_contract_id, source_status,
quota_used, entitlement_version_to_trust, is_global
```

If an API allows choosing beneficiary, resource, or validity period, the server must still verify they fall within the scope the issuer is permitted to manage. Do not bind the request body directly onto the grant entity.

### 6.2. Group-based rights depend on membership

If a grant is issued to the Analytics group, users benefiting through the group must still hold valid membership at the time required by policy. Having been in the group in the past does not automatically create a perpetual personal license.

Direct grants and group-derived benefits must be clearly distinguished. Upon removal from the group, rights derived from the group cease per policy, while an independent direct grant may remain valid. Revoking one source does not automatically delete all other sources unless that is the defined rule.

If rights are tied to seats, assigning or revoking a seat is decision-affecting data. Two users simultaneously claiming the last seat must not exceed the license count due to an unprotected concurrent counter.

### 6.3. Delegation only narrows rights in this model

A delegated child grant needs to stay within the parent grant's limits:

```text
actions(child) ⊆ actions(parent)
resources(child) ⊆ resources(parent)
valid_interval(child) ⊆ valid_interval(parent)
context(child) is no broader than context(parent)
```

Delegated budgets also require dedicated modeling. If the parent has only 100 units left, creating ten independent child grants with 100 units each turns into 1,000 units without a parent budget or protected allocation mechanism.

When a parent right is revoked or narrowed, child grants must not continue operating as independent rights exceeding the parent if the product uses dynamic inheritance. Check the source chain or use an update mechanism with verifiable evidence and bounded latency.

Do not trust `onBehalfOf` from the client to switch the beneficiary. The caller, the represented subject, and the delegation relationship are three objects that must all be verified.

## 7. Scope checks in APIs and data queries

### 7.1. Target objects must come from authoritative sources

A report export endpoint may accept `reportId`, but the report's actual tenant and project must be looked up from server data. Do not check entitlement on a client-sent `projectId` and then export a `reportId` belonging to another project.

Example of a proper flow:

```text
Authenticate caller
→ determine tenant authorized for use in the request
→ load report scoped to that tenant
→ retrieve the report's actual project
→ check object permissions and entitlements on that exact project
→ select and export only the permitted dataset
```

A tenant parameter in the URL or header may serve as a context selector, but only after verifying the caller has rights in that context. It is not a self-granting authority.

### 7.2. Checking once then querying broadly is insufficient

The following conceptual snippet is flawed:

```java
requireCanExport(actor, projectId);
return reports.findAllByUserSuppliedFilter(filter);
```

If `filter` can select another tenant or project, the output data is no longer constrained by the checked object.

Queries must be built from server-verified scope:

```text
tenant_id = authorized_tenant
AND project_id IN authorized_project_set
AND permitted business filter conditions
```

If a command is authorized for only one project, do not widen it to the set of all projects the user can see. Permission to view multiple resources does not necessarily imply an entitlement to export multiple resources.

### 7.3. Lists, totals, and bulk actions

Scope must apply to primary data, result counts, aggregate summaries, and file download endpoints alike. A properly filtered list that returns a tenant-wide `totalCount` can still leak out-of-scope information.

For bulk requests, check every object or use a query proving the entire set falls within scope. Define all-or-nothing vs. partial results explicitly; do not apply the first item's permission to every subsequent item.

Pagination cursors and result download paths must be bound to the query, scope, and appropriate authentication mechanisms. A signed cursor only prevents tampering; if the server does not check the current user and entitlement validity, it can still be reused unexpectedly.

## 8. Expiration, scope changes, and decision freshness

### 8.1. Use intervals with explicit boundaries

An easily testable convention is the half-open interval:

```text
valid_from <= server_now < valid_until
```

At exact `valid_until`, the grant has expired. Timestamps come from the server clock and are compared using consistent instants. Clients must not send an old `now` to continue enjoying rights.

If the product supports non-expiring grants, use an explicit validity state. Do not let a missing expiration date caused by a data bug silently become a perpetual right.

License validity, quota windows, login session lifetime, and token age can differ. A still-valid token does not extend an expired grant; a new quota window also does not restore a revoked grant.

### 8.2. Scope changing between check and execution

Suppose at T1, report R1 belongs to P1 so the check passes. At T2, the report moves to P2. At T3, the system exports R1 based on the stale check result.

If policy evaluates against current location, this is a time-of-check-to-time-of-use flaw. Resource relationships must be protected by transactions, locks, versions, or snapshot mechanisms with clear semantics.

Similarly, a grant may be narrowed, a user removed from a group, or a seat revoked after the UI rendered the export button. A UI-side decision has no authority to override the server decision at command creation time.

### 8.3. Tokens and caches require freshness bounds

A cache key containing only `userId` and `feature` is too broad if the decision also depends on tenant, resource, action, grant version, and context. It may reuse a result for a different object.

Authorization data or decision results may be cached with appropriate components and invalidation rules. Define:

- How stale a decision may be at most for each operation type.
- Which caches are invalidated when grants, groups, seats, or resources change.
- Whether policy versions or an authorization epoch are used to detect changes.
- When required freshness cannot be verified, whether the operation is blocked or accepted under a specific bounded policy.

Short TTLs only bound staleness; they do not provide instant revocation. Publishing a cache-eviction event also does not prove every instance received it. If business rules require immediate blocking after a commit point, the execution path must have a way to verify the current version or use a decision source that meets that requirement.

A signed JWT proves the payload was signed by the issuer and has not been altered. It does not prove the entitlement claims remain current. If choosing to use bounded capabilities allowing offline/independent execution, accept and publish the corresponding revocation semantics; do not promise real-time checks while relying only on stale tokens.

## 9. Transactions, quotas, and idempotency must preserve the same scope

### 9.1. Check the right grant before reserving the exact budget

In the example where U17 has 300 rows of quota left, two concurrent requests want to export 200 rows each. Both could read remaining = 300 and both be accepted if checking and updating are separated.

An atomic boundary is required for scope confirmation and budget reservation. For example, quota counters can be protected by locks or conditional updates:

```text
used + reserved + requested <= limit
```

Budgets must tie to the exact selected identifier, such as the valid grant or pool, feature, time window, and unit. Do not create a new quota row per `requestId` so every request starts with a full allowance.

If both per-user and tenant-wide limits exist, both must be satisfied. Reserving personal budget must not exceed the aggregate budget; updating related budgets requires the same transaction or equivalent coordination mechanism.

### 9.2. Reserve beforehand and settle afterward

For asynchronous export jobs, reserve a maximum row count before running, then settle based on the actual count:

```text
On command acceptance: reserved += row_limit
On success: reserved -= row_limit; used += actual_rows
Condition: 0 <= actual_rows <= row_limit
On cancellation or confirmed failure: release reservation exactly once
```

The worker must enforce the corresponding output limit. If 100 rows were reserved but 1,000 rows are exported because data grew, quota reservation no longer protects the business rule. Use a frozen dataset or a hard-limited query with consistent counting rules.

An expired reservation does not prove the old worker has stopped. Before releasing and reallocating budget, invalidate the old execution's completion authority, such as via execution generations and version checks upon result publication. Otherwise, both the old worker and a new worker could consume the same quota.

### 9.3. Retries must not change scope or deduct quota again

A durable command should bind to a fingerprint comprising meaningful inputs:

```text
tenant, actor or represented subject,
action, target_resource, normalized_filter, row_limit
```

The server stores idempotency keys within the appropriate tenant, subject, and operation type scope:

- Same key, same content: resolve to the same command and reservation without reserving additional quota.
- Same key, different resource, filter, or row limit: return conflict without modifying the original intent.
- Different key: may be a new command, but still shares the same business budget without granting new quota outside policy.

When returning an old result, check current access rights per product semantics. A command once permitted does not automatically allow someone whose rights were revoked to download data forever.

## 10. Java pseudocode: accepting an export command within authorized scope

The following snippet illustrates command acceptance, grant selection, and quota reservation in a single database. It uses a tenant-level coordination lock to clarify the consistency boundary; this is simplified for illustration and may cause high contention in real systems.

All state changes affecting decisions in this model—including grants, membership, seats, and resource relationships—must adhere to the same coordination protocol. If another service updates independently, versioning or another coordination mechanism is required; a method name containing `lock` does not automatically guarantee distributed consistency.

```java
@Transactional
public ExportReceipt requestExport(
        Actor actor,
        UUID reportId,
        ExportFilter inputFilter,
        int rowLimit,
        String idempotencyKey) {

    // tenant comes from the authenticated and authorized context.
    scopeGuard.lockTenant(actor.tenantId());

    var report = reports.findInTenant(actor.tenantId(), reportId)
        .orElseThrow(NotFound::new);

    var filter = filters.normalizeAndValidate(inputFilter);
    require(rowLimit > 0 && rowLimit <= policy.maxRowsPerExport(),
            "INVALID_ROW_LIMIT");

    var decision = authorization.requireCurrentDecision(
        actor,
        REPORT_EXPORT,
        EXPORT_CSV,
        report,
        executionContext.fromTrustedServerState()
    );
    // Includes object permissions, eligibility, and a fully matching grant.

    var fingerprint = fingerprints.forExport(
        actor, report, filter, rowLimit
    );

    var prior = operations.findByIdempotencyKeyForUpdate(
        actor.tenantId(), actor.subjectId(), "EXPORT", idempotencyKey
    );

    if (prior.isPresent()) {
        prior.get().requireSameFingerprint(fingerprint);
        access.requireCanReadOperation(actor, prior.get());
        return ExportReceipt.from(prior.get());
    }

    var binding = decision.toScopeBinding(
        report.id(), report.projectId(), filter, rowLimit
    );
    var operation = operations.createPending(
        actor, binding, fingerprint, idempotencyKey
    );

    quotas.reserveForUpdate(
        decision.budgetId(), decision.quotaWindow(),
        operation.id(), rowLimit
    );

    outbox.appendExportRequested(operation.id());
    return ExportReceipt.pending(operation);
}
```

Requirements for production code:

- `requireCurrentDecision` must not take tenant, group, object permissions, or grants directly from the request body.
- `decision` preserves the relationship between action and scope of the selected grant rather than returning just a `true` flag.
- Quota and operation commit together. If quota cannot be reserved, the operation and outbox roll back as well.
- Unique constraints cover the idempotency scope and the reservation per operation. Pre-checking does not replace constraints against concurrent creation.
- `scopeBinding` captures resource, filter, limits, and required versions; it is not an indefinite license for the worker.
- Every subsequent query and join still enforces tenant boundaries. Filtering by tenant once upfront does not protect another query using only an external ID.
- This only accepts the command, not yet generating or publishing the file. Subsequent steps must preserve the constraints in the next section.

In high-traffic systems, tenant-wide locks may be replaced with narrower locks, optimistic locking, or a decision service with a versioning protocol. Regardless of the choice, the same invariants must be proven rather than simply dropping locks to reduce latency.

## 11. Background jobs and result downloads must preserve permission boundaries

An export flow may span multiple steps:

```mermaid
flowchart TD
    A[Export request] --> B[Check permissions and scope]
    B --> C[Reserve quota and save operation]
    C --> D[Worker claims exact operation]
    D --> E[Re-check current permissions and binding]
    E --> F[Generate private result in exact scope]
    F --> G[Check before publish and settle]
    G --> H[Mark ready]
    H --> I[Check permissions on download]
```

In this lesson's model, the entitlement must remain valid when the worker starts, when the result is published, and when the user downloads it. Other products may grandfather commands accepted prior to expiration, but that exception must be explicitly defined; do not let queuing accidentally turn into perpetual rights.

### 11.1. Workers derive intent from durable operations

Queue messages should reference the operation. The worker re-reads server-pinned data instead of trusting a payload containing `tenantId`, `isPremium`, `projectIds`, and `approved=true`.

Re-deliveries of the same message must not spawn new operations or reservations. The worker must claim execution rights according to valid state and generation while preserving the identity of the same intent.

If the report moved projects, the grant was revoked, or the user lost group eligibility, the re-check must detect it per current policy. Do not switch targets to another resource to "help" the job keep running.

### 11.2. Input checks do not protect the entire file generation process

When a data scan runs for a long time, scope may change between start and finish. One approach is generating data in private storage, binding the query to the confirmed binding, and re-checking versions and current permissions before publishing.

If changes render the result invalid, cancel or regenerate according to the new decision; do not publish a file containing out-of-scope data simply because the initial check passed. The publish flow must coordinate with revocation so there is a clear arbitration point, rather than "read permission then update READY" without protecting the gap.

Writing files to object storage is outside the local database transaction. Therefore, intermediate files must stay private; downloads should only be allowed through an authoritative published state and proper check mechanism. When the database rolls back, an orphaned intermediate file must not become a public download path.

### 11.3. Download paths are also data access paths

An endpoint that checks permissions properly but returns a long-lived public URL creates a bypass around future checks. If signed URLs are used, understand the storage mechanism's lifetime and revocation capabilities.

If policy requires checking current permissions on every download, use a download gateway that performs checks and controls access to the private object. An independently valid direct download URL does not satisfy that promise merely because it was generated after a valid initial check.

Revoking rights cannot make a user forget data they previously downloaded. The system's guarantee boundary is preventing subsequent actions and accesses at defined enforcement points.

## 12. Grant lifecycle and narrowing rights

A grant state machine may include `PENDING`, `ACTIVE`, `SUSPENDED`, `EXPIRED`, `REVOKED`. Only states allowed by policy participate in allow decisions.

Transitions to distinguish:

| Change | Required behavior |
| --- | --- |
| Time renewal | Requires ongoing grounds and a new version; does not auto-restore revoked sources |
| Narrowing from tenant-wide to P1 | Rights on other resources cease at effective time and per in-flight command policy |
| Removing U17 from group | Group-derived rights cease; independent direct grants are evaluated separately |
| Seat revocation | Old seats must not remain usable via stale tokens or caches beyond allowed lag |
| Moving report out of P1 | Dynamic-scope rights must re-evaluate current relationships |
| Suspending grant source | Dependent grants are evaluated per defined dependency rules |
| Re-granting after revocation | Requires authorized action and new audit trail; not triggered automatically by an old request |

Storing source, version, and effective timestamps explains why an earlier decision was allowed while the current decision is denied. Do not rewrite grant history to pretend a user was never granted or was always granted more broadly.

If a user holds multiple valid grants, revoking one does not necessarily eliminate all usability. The evaluator must recompute under the combination policy while respecting global deny conditions. Avoid both extremes: retaining rights whose grounds ended or mistakenly deleting independent still-valid rights.

## 13. Testing scope-escalation scenarios

Tests must observe both the decision and side effects: returned data, operations, reservations, quota used, published files, and downloadability. An HTTP denial code is insufficient if the file was still generated or data still leaks through another endpoint.

| Scenario | How to test | Result to prove |
| --- | --- | --- |
| Wrong tenant | Switch ID to a resource in tenant B | No data read, quota reserved, or out-of-scope command created |
| Wrong beneficiary | Send `subjectId` of someone with a broader grant | Beneficiary identity not switched without delegation |
| Wrong project | Entitled to P1, request export for P2 | Blocked even with view permission on P2 |
| Wrong action | Have `VIEW_REPORT`, call `EXPORT_CSV` | Export permission not inferred from view permission |
| Splicing two grants | G1 allows export P1, G2 allows view P2 | Exporting P2 not allowed by combining dimensions |
| Missing scope | Grant missing required resource identifier | Does not default to tenant-wide |
| Wrong environment | Use sandbox grant on production | Execution context not widened |
| Exact expiration boundary | Call before, at, and after `valid_until` | Behavior follows the defined time interval |
| Revoked source | Hold old token and use after block time | Does not exceed staleness bound allowed by policy |
| Removed from group | Create command then remove group eligibility | Handled at enforcement points per defined policy |
| Resource moved | Check R1 in P1 then move to P2 before execution | Old relationship not used to export out of scope |
| Broad filter injection | Checked P1 but filter selects all projects | Query retrieves only data within granted scope |
| Mixed-scope batch | Send IDs belonging to P1, P2, and tenant B together | First item's permission not used to allow the whole batch |
| Retry with same key | Replay identical payload multiple times | Same operation, no extra quota reserved or deducted |
| Changed payload with same key | Change report or row limit under old key | Conflict, original intent unaltered |
| Concurrent quota | 300 rows remaining, two commands of 200 rows each | Total 400 rows not concurrently reserved |
| Expired reservation | Old worker continues after budget is reallocated | Old worker can no longer publish or settle |
| Download bypass | Reuse URL or access object store directly | Does not bypass access control and promised lifetime |
| Totals endpoint | Request list in narrow scope | Counts and aggregations do not leak out-of-scope data |
| Replay old grant operation | Revoke grant then replay processed request | Does not auto-restore rights due to missing dedup and state checks |

### 13.1. Concurrent testing with business data

Two sequential requests do not prove race-control mechanisms. Use two independent transactions or connections with a synchronization barrier to genuinely contend on the initial state.

When quota has 300 rows left and two new commands each reserve 200 rows:

```text
Accepted new reservations <= 1
Total used + reserved <= limit
No valid running operation lacks a corresponding reservation
Retrying an already accepted command does not increase reserved again
```

For revocation racing with file publication, exercise both commit orders. If revocation wins at the defined arbitration point, the file must not be published based on stale rights. If publication wins, subsequent downloads must still obey the model's current authorization rules.

### 13.2. Sequence and property-based testing

Useful sequences include:

```text
Grant P1 → create command → narrow scope → worker runs
Grant via group → create command → leave group → download result
Check report in P1 → move report to P2 → publish
Reserve quota → interrupt worker → reservation expires → old worker resumes
Send same key → change resource → resend
Revoke parent grant → use child grant
```

General properties testable in models without privilege-expanding exceptions:

- Narrowing resources on the same grant never widens the permitted set of actions.
- Shortening validity never introduces a new right after the end time.
- Adding a view grant on P2 never expands an export grant on P1 to P2.
- Retrying the same command creates no additional effect or budget consumption.
- Every published file has a valid binding and exactly-once settlement record.

These properties must align with the specific policy, especially when multiple sources or pooling exist. Do not assume a naive invariant like "revoking one grant removes all access" if the user still holds another valid independent source.

## 14. Audits and explaining decisions

A decision needs sufficient evidence to answer why a request was allowed or blocked:

- Actor, beneficiary or represented subject, and actual tenant.
- Action, feature, resource, and project relationship checked.
- Grant or valid source set used, versions, and evaluation timestamp.
- Grant source, group membership or seat, and relevant blocking conditions.
- Budget, quota window, reservation, operation, and settlement outcome.
- Timestamp of revocation or scope change, worker generation, and publish timestamp if applicable.

Reason codes like `TENANT_MISMATCH`, `NO_MATCHING_SCOPE`, `EXPIRED_GRANT`, or `QUOTA_EXCEEDED` aid observability and testing. Internal details need not be returned verbatim to callers; avoid disclosing out-of-scope resources in error messages.

Trails of successful changes must be durably persisted within the appropriate boundary. If a denial rolls back, an audit row in the same transaction rolls back too; denied events need an appropriate persistence path if tracking is required.

Notable signals include repeated ID tampering within the same feature, continuous tenant-wide scope probes, using old tokens after revocation, rotating keys to spawn extra commands, or bursts of quota errors. Monitoring supports abuse detection; scope enforcement must still block directly before the protected effect occurs.

## 15. Design self-review

1. Is the entitlement represented as a single flag, or does it preserve the relationship among subject, action, and resource?
2. Is there anywhere a feature from one grant is combined with a resource from another grant?
3. If a scope parameter is missing, does the system deny or accidentally allow everything?
4. Where are the resource's project and tenant resolved from, and do output queries enforce the same scope?
5. When group membership, seats, or delegations change, how are current decisions updated?
6. When background jobs run after expiration or revocation, which point re-checks and blocks publication?
7. Do caches, tokens, and download URLs satisfy the exact revocation semantics promised by the product?
8. Are quota, idempotency, and results bound together to the same operation and immutable scope?

Entitlement scope turns a granted right into concrete enforcement boundaries. Protecting those boundaries requires keeping relationships intact across authorization dimensions, applying them to the exact data, and re-verifying at every effect-producing point—even amidst scope changes, retries, or asynchronous execution.
