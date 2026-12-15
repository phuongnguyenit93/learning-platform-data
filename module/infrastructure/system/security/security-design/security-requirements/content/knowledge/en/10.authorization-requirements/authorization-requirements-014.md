# Server-side authorization checks

## 1. Why the server must decide access permissions itself

**Authorization** is deciding whether a subject is permitted to perform an action on a resource in a specific context. Server-side authorization means the server enforcement component relies on trusted identity, data, and policies to allow or deny before returning protected data or creating business side effects.

The UI may hide delete buttons, disable edit fields, or display only permitted documents. Those behaviors clarify user experience, yet users can still send direct HTTP requests, alter payloads, call another API version, or write custom clients. Thus, the UI is never the final authority on permissions.

A requirement like “only admins see the delete button” fails to commit that unauthorized users cannot delete. Server-side requirements must be more concrete:

> Every execution path deleting a document must verify the principal's `document.delete` permission on that exact document within the verified tenant. Without a valid allow decision, the system must not delete, create deletion jobs, or emit events as though the operation succeeded.

Principal is the subject representation accepted by the system after verifying authentication evidence. Tenant is an organizational or customer boundary within a shared system. Knowing only that a principal is logged in does not tell which documents they may delete.

In security requirements design, the goal is turning “check on the server” into commitments regarding scope, timing, data sources, failure behavior, and test evidence.

### 1.1. Authentication and authorization remain two separate things

| Check | Question | Example |
| --- | --- | --- |
| Authentication | Is evidence valid to establish the subject? | Session or token verified per policy and bound to Lan's account. |
| Authorization | Is the subject permitted to do this action on this resource? | Is Lan permitted to edit Minh's document in the current tenant? |

Validly signed tokens or unexpired sessions provide only part of the inputs. The server still must decide business permissions. Conversely, public APIs may let guest subjects read certain content under explicit policies; not every endpoint requires login, yet every access right must be defined intentionally.

## 2. From threat model to enforcement scope

Suppose a document portal has individual users, users shared edit access, and admins in each tenant. Documents have draft or locked states; attachments and data exports are handled via separate components.

Illustrative policy:

- Users operate only within tenants where they hold valid membership.
- Owners or users shared matching permissions can read and edit per document state.
- Deleting and managing shares are separate permissions, never inferred from reading.
- Permission administration does not automatically mean reading all contents.
- Jobs acting on users' behalf must obey delegated scope rather than substituting the worker's full technical rights for the requester's permissions.

Time thresholds in this lesson are design assumptions for this scenario and must be calibrated to risks and operational capabilities of real systems.

### 2.1. Risks to turn into requirements

| ID | Scenario | What the server must ensure |
| --- | --- | --- |
| R-S01 | User directly calls an API hidden by the UI. | Check functional permissions at the actual execution path. |
| R-S02 | Swapping resource ID, tenant, or child resource ID. | Verify exact object and tenant boundaries. |
| R-S03 | Sending extra role, owner, or sensitive fields in payload. | Never trust client-declared permission attributes; restrict editable fields. |
| R-S04 | Bypassing gateway or calling an unchecked legacy channel. | All entry paths protected, including internal and background processing. |
| R-S05 | Permissions or state change after check yet before update. | Checks and side effects maintain appropriate consistency. |
| R-S06 | Stale caches or policy service failures become allow. | Freshness and error behavior defined; never auto-open permissions. |
| R-S07 | Broadly privileged service abused to act for the wrong user. | Bind service identity to the represented subject's permissions. |
| R-S08 | API returns error yet data or side effects already occurred. | Deny before disclosing or causing protected side effects. |

These risks are not solved solely by hard-to-guess UUIDs, ID format validation, or CORS settings. CORS governs certain browser behaviors; non-browser clients can still call APIs. Protective boundaries must sit at enforcement points holding sufficient data and authority.

## 3. Dividing responsibilities across gateway, backend, and data layers

### 3.1. Gateways do not know every business condition

A gateway can validate tokens, rate-limit, or check permission to call an API group. The backend usually knows document owner, sharing scope, lock state, and the exact action requested. A token holding `document.write` scope does not automatically allow editing every document.

Architectures can separate these roles:

| Role | Responsibility |
| --- | --- |
| Policy Enforcement Point | Blocks or allows actions onward based on evaluation outcomes; typically in middleware, business layers, or queries. |
| Policy Evaluation Component | Computes decisions from principal, action, resource, and context. |
| Attribute Source | Supplies trusted tenant membership, ownership, shares, roles, and state. |
| Policy Management | Manages versioning, approval, and rollout of permission rules. |

Roles can live within one application or be distributed. Splitting into multiple services does not automatically create security; what matters is no execution path creates side effects without a valid decision.

### 3.2. Choosing check locations by required information

- Middleware suits generic conditions, such as endpoints needing a valid principal or preliminary functional permission.
- Business layers suit per-object, state, and specific-action conditions.
- Query layers can restrict resources by tenant and permitted sets, reducing accidental data exposure.
- Data constraints and conditional updates help preserve invariants under concurrency.

Avoid duplicating the same policy in uncontrolled copies across every layer. Allocate responsibilities clearly, reuse logic appropriately, and write tests proving alternate call paths cannot bypass mandatory points.

A business function invoked by both HTTP controllers and workers needs an explicit permission contract. If relying on an earlier decision, bind it to subject, action, resource, version, and proper expiration; an `authorized=true` parameter arbitrarily set by callers is not evidence.

### 3.3. Protecting trust paths between components

If a gateway forwards identity to backends via headers, backends must authenticate gateway origin and ensure clients cannot inject identical headers directly. Strip or overwrite untrusted headers at the boundary and protect internal channels per design.

Never blindly trust `X-User-Id`, `X-Role`, or `X-Tenant-Id` merely because they appear in requests. Even an internal service with valid identity may supply attributes and execute actions only within its granted scope.

## 4. Building decision context from trusted sources

A decision can be described by:

```text
Decision = Policy(Subject, Action, Resource, Context)
```

### 4.1. Subject and tenant

Subject must derive from protocol-verified evidence: e.g., server-managed sessions or tokens matching issuer, audience, expiration, and usage type. Payloads containing `userId` must not replace the principal.

Client-selected tenants are only requested scopes. Backends must verify membership or matching delegation mechanisms. Next, cross-check the resource's tenant; membership in A does not allow using an ID belonging to B.

### 4.2. Action and resource

Actions should reflect business meaning, such as `document.read`, `document.edit`, or `document.share`. Never infer full permissions solely from HTTP method. A `POST /documents/search` endpoint can be read-only, while a download endpoint can trigger sensitive data exports.

Resource IDs locate targets, not prove permissions. Owner, parent–child relations, sensitivity labels, and state must come from authoritative sources. Servers can read internal metadata needed to decide, yet must never return protected content to clients before allow.

### 4.3. Conditions and freshness

Roles, shares, membership status, and authentication timestamps change. Specify trusted sources, max staleness, and missing-attribute handling.

For example, deletion may need delete permission and fresh auth evidence no older than five minutes. Unauthorized users remain denied even after completing MFA; a client-sent `recentlyAuthenticated=true` flag proves nothing.

Policies lacking rules for a new action must deny by default, except for explicitly declared public cases. Missing policies, evaluation errors, or indeterminate attributes must never convert into admin or broad default permissions.

## 5. Processing flow for a protected request

### 5.1. Sequence of responsibilities

```text
Receive and perform basic input validation
    -> Verify authentication evidence and establish principal
    -> Verify tenant scope or delegation
    -> Identify action and retrieve required metadata
    -> Evaluate resource permissions
    -> Execute within permitted scope
    -> Restrict returned data and record appropriate events
```

Steps can coordinate inside queries or transactions. Not every system shares identical function-call ordering, yet two properties must hold: decision inputs are trustworthy, and no protected side effects occur before mandatory conditions pass.

### 5.2. Pseudocode for document edit API

```text
principal = authentication.requireValidPrincipal(request.credentials)
tenant = membership.requireActiveMembership(principal, request.tenantId)
patch = input.parseDocumentPatch(request.body)

document = repository.findWithinTenant(request.documentId, tenant.id)
if document is absent:
    return responseAccordingToDisclosurePolicy()

decision = authorization.evaluate(
    subject = principal,
    action = "document.edit",
    resource = document,
    context = trustedContext(tenant)
)

if decision is not PERMIT:
    return responseAccordingToDisclosurePolicy()

result = documentService.applyAuthorizedPatch(
    principal,
    document.id,
    expectedVersion = document.version,
    permittedPatch = patch,
    decisionContext = decision
)

return permittedDocumentView(principal, result)
```

`parseDocumentPatch` accepts only API-permitted fields; it does not prove the caller may edit the document. Conversely, edit permission does not let clients update every object field.

`applyAuthorizedPatch` must check changeable conditions at write time or use consistency mechanisms satisfying the contract. Earlier decisions are not perpetual permits, nor reusable for other documents or other actions.

Error paths must also terminate before side effects. A common flaw writes changes first and only then checks permissions to decide whether to return results. In that case, denied responses do not prove operations were prevented.

### 5.3. Action-specific permission checks

Read, content edit, share, ownership transfer, and delete should carry distinct names and conditions. If users may edit content, backends must never infer they can grant permissions to others.

An endpoint accepting multiple mutation types must check the actual set of actions. For instance, simultaneously editing title and switching to public visibility requires edit permission and publish permission per policy. Never evaluate one generic permission and execute every field JSON contains.

## 6. Protecting datasets, objects, and attributes

### 6.1. Functional checks do not suffice for objects

An annotation or middleware like “has employee role” blocks outsiders, yet fails to prove an employee may read a specific document. Add object, tenant, and share-scope conditions.

Likewise, permissions on a parent document do not prove an `attachmentId` belongs to that parent. Backends must check real relationships. Never combine a valid parent ID with an unauthorized child ID to access other files.

### 6.2. Lists, searches, and totals

For lists, systems should apply permission scopes when constructing permitted query sets. Never fetch all resources and filter display rows solely in the UI.

Pagination, totals, filters, suggestions, and aggregations must follow matching scope policies. If a list returns only permitted documents while `total` counts every document in the tenant, the system still leaks out-of-scope info.

Parameterized queries prevent one class of SQL input risks yet never create authorization. `WHERE id = :id` can still retrieve others' objects without proper constraints or checks.

### 6.3. Restricting input and output fields

Content-edit payloads should carry only fields defined for that action. Fields like `owner_id`, `tenant_id`, `role`, `approved_by`, or verification status require separate workflows and permissions if mutable at all.

Responses also need attribute restrictions. Someone permitted to read a document may not read admin notes, share keys, or sensitive contact details. Avoid returning raw storage entities hoping clients drop fields.

Lock down behavior for unauthorized fields: reject entire payloads or follow clearly documented ignore rules. In the illustrative scenario, content edit APIs reject payloads containing permission-altering fields with no partial updates.

### 6.4. Role of the data layer

Tenant filters, referential constraints, and row-level policies where supported by infrastructure can supplement protection. Specify which app accounts, queries, and bypass exemptions they cover.

If tenant context attaches to database connections, manage connection lifecycles carefully. Connections returned to pools retaining old tenants can expose wrong scopes to subsequent requests. Permission contexts in shared memory or thread-locals also need care during async execution. Using data-layer mechanisms never eliminates business-layer checks.

## 7. Keeping permissions and side effects consistent under concurrency

### 7.1. Gap between check and use

Suppose the server reads a document while Lan is owner, evaluates allow to edit, and then someone completes an ownership transfer before Lan's update runs. If the update queries solely by ID, the stale-state decision could still modify the document post-transfer.

This is the time-of-check to time-of-use (TOCTOU) risk. Requirements must specify which conditions must remain true at commit time and how changes are handled.

### 7.2. Conditional updates in a narrow flow

The SQL snippet below illustrates a flow where policy allows only owners to edit draft documents in an active tenant. Identity parameters are server-derived; parameter-binding syntax depends on the implementation tool.

```sql
UPDATE document
SET title = :title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :principal_id
  AND state = 'DRAFT'
  AND version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM membership m
      WHERE m.tenant_id = document.tenant_id
        AND m.user_id = :principal_id
        AND m.status = 'ACTIVE'
  );
```

If zero rows update, the server must never retry by dropping tenant, owner, or version. Responses must obey error policies without disclosing out-of-scope resources.

This statement protects only the conditions expressed inside it. It does not implement sharing branches, admin rights, account status, or external-system attributes. When expanding policies, redesign consistency contracts and test matching scenarios.

Transactions, locks, or version checks must match real data-store semantics. If permissions live in one system and resources in another, two reads do not create an atomic snapshot; define effective times and acceptable staleness.

### 7.3. External side effects and bulk operations

Send business emails, emit success events, or call external services only after permission and state conditions pass per design. An outbox written in the same transaction helps tie data changes to durable events; consumers still must handle redelivery and their own permission scopes.

For batches, check every object. Pick all-or-nothing vs. partial results explicitly and ensure no side effects execute before knowing conditions for that slice passed. Checking only the first ID never authorizes the whole set.

Retries must preserve identical actions and delegated scope while re-evaluating fresh necessary conditions. Never let a stale decision retry indefinitely after permissions were revoked.

## 8. Covering other channels and access paths

| Channel | Easily missed point | Required control |
| --- | --- | --- |
| REST or RPC | Legacy endpoints, alternate versions, internal routes. | Each action mapped to policy and routed through mandatory enforcement points. |
| GraphQL | Checking outer query while child resolvers return different objects. | Protected fields and relations enforce matching permissions; data-loader caches never cross principal or tenant scopes. |
| WebSocket | Checking only during connection handshake. | Check permissions on business messages and subscriptions; revocations apply to live subscriptions within published limits. |
| Jobs and workers | Using powerful service accounts to run old requests. | Preserve delegation context and check permissions at runtime within freshness limits. |
| Callbacks, webhooks | Valid sender yet tampered target in payload. | Verify sender authority for the action and bind to system-accepted objects or transactions. |
| File downloads, exports | Main API blocks while file store or old links remain open. | Download mechanism enforces resource scope, expiration, and revocation matching commitments. |
| Batch, data imports | One coarse permission used across every row or object. | Check permissions per effect and apply defined outcome contracts. |

### 8.1. Distinguishing calling services from represented users

When service A calls B on Lan's behalf, B needs to know whether A may invoke that operation type and whether acting for Lan fits delegated scope. Headers carrying Lan's name self-asserted by an unauthorized sender do not constitute delegation evidence.

When using delegation tokens or signed decisions, recipients must check trusted issuer, intended audience, subject, action, resource, expiration, and protocol constraints. Signed tokens do not grant freedom to call arbitrary APIs under arbitrary identities.

Independent system tasks can use workload identities and dedicated policies. State scope and purpose of such task types clearly, avoiding turning jobs into routes holding higher rights than users.

### 8.2. Download links are capability-granting mechanisms

Signed download URLs can grant bearers access without a user session. Therefore, when issuing URLs, check permissions and restrict resource, action, duration, and conditions the mechanism supports.

If revocation requires 30 seconds yet old URLs work for one hour and cannot be revoked, the design fails requirements. Change the check mechanism, bound durations, or adjust commitments via proper risk decisions. Merely hiding links in the UI does not block issued copies.

## 9. Caching, revocation, and indeterminate behavior

### 9.1. Allow decisions have scope and expiration

In this example, removing edit permission takes effect across in-scope enforcement points within at most 30 seconds of confirming the change. Limits must cover tokens carrying stale permissions, per-node caches, live subscriptions, and queued jobs.

Caches must distinguish decision-altering dimensions: subject, tenant, action, resource, relevant conditions, and policy or permission version. Caching solely by `userId`, URL, or role name typically fails for resource-level decisions.

Putting versions in keys also does not prove nodes know new versions. Require lookups, invalidation propagation, or hard expirations meeting limits. Never extend old permissions indefinitely just because caches stay hot.

The 30-second limit describes the accepted staleness window under these assumptions. Actions requiring stronger effectiveness need dedicated requirements. Specify how in-flight operations behave; revoking for new requests does not halt bytes mid-transfer or claw back copies already downloaded.

### 9.2. Errors do not grant permissions

When policies are absent, mandatory data is missing, or evaluation engines fail, enforcement points must never treat that as `PERMIT`. An exception handler saying “if permission service fails, pass traffic to preserve availability” opens a policy bypass.

This does not force every request to make remote calls. Cached decisions or attributes may still be used if meeting all approved conditions. When sufficiently fresh trusted data to allow is absent, block operations per defined failure behavior.

Set timeouts, resource limits, and error monitoring on authorization flows. Distinguish auth errors, authorization denials, and infrastructure failures so clients handle them properly while avoiding disclosing internal details or existence of out-of-scope resources.

### 9.3. Logging appropriate events

Authorization events should capture internal subject ID, tenant, action, appropriate resource reference, outcome, reason code, policy version, and correlation ID. When needed, store decision data age or source info to investigate stale caches.

Do not log passwords, MFA codes, cookies, access tokens, or full denied resource contents. Log reading, exporting, and retention need separate governance. Denied unauthorized document reads must never be mislogged as wrong passwords and skew login failure counters.

## 10. Verifiable requirements set

| ID | Commitment to fulfill | Risks | Responsible component | Key evidence |
| --- | --- | --- | --- | --- |
| SAZ-01 | All protected actions pass server checks; public functions declared explicitly; unpolicied actions not auto-allowed. | R-S01, R-S04 | API owners and business layer. | Direct calls to all in-scope routes with unprivileged principal are blocked. |
| SAZ-02 | Object decisions use trusted principal, verified tenant, and resource attributes from authoritative sources. | R-S02, R-S03 | Backend and permission sources. | Swapping ID, tenant, owner, or identity headers stays within scope. |
| SAZ-03 | APIs accept and return only fields permitted for action and subject; no free binding of permission-managing fields. | R-S03, R-S08 | Input and response layers. | Injecting sensitive fields alters no permission state; responses hide restricted fields. |
| SAZ-04 | Required permissions and state conditions remain true at point of impact per defined consistency contract. | R-S05 | Business service and data store. | Concurrent owner or state changes create no unauthorized updates. |
| SAZ-05 | Jobs, callbacks, child resources, and download paths enforce channel-specific scopes, including represented subjects. | R-S04, R-S07 | Workers, integrations, and storage. | Non-main-API channels neither access nor act out of bounds. |
| SAZ-06 | Removing edit permission takes effect across in-scope points within at most 30 seconds of confirmed change per illustrative policy. | R-S06 | Permission sources, caches, and enforcement points. | Still-valid sessions, multiple nodes, and old jobs stop using removed rights past limit. |
| SAZ-07 | Evaluation errors, missing policies, or expired cache usage conditions never turn into allow. | R-S06 | Evaluators and enforcement points. | Simulated dependency failures, timeouts, and missing attributes create zero protected side effects. |
| SAZ-08 | Denied requests return no data and create no business side effects as though allowed. | R-S08 | Full processing pipeline. | Reconcile responses, data, queues, events, and external calls. |
| SAZ-09 | Significant decisions have linkable trails without logging auth secrets or out-of-scope contents. | R-S04, R-S06, R-S08 | Audit producers and observability platform. | Trace decisions via correlation ID and inspect logged fields. |

Each ID must map to designs and test cases. For instance, SAZ-05 must enumerate specific jobs, resolvers, file routes, and callbacks in scope; writing vaguely “other channels also check” fails to catch omitted paths.

## 11. Specification example and acceptance matrix

### 11.1. SAZ-DELETE-01 — Server-side document deletion

**Goal:** prevent valid users from deleting out-of-scope documents or documents no longer permitted to mutate.

**Scope:** direct deletion APIs and on-behalf-of-user deletion jobs in the illustrative portal.

**Mandatory conditions:** valid principal and membership; document in verified tenant; subject holds `document.delete` on document; state permits deletion; all evaluated with committed freshness and consistency. Read or edit permissions do not grant delete permission.

**Mandatory behavior:**

1. Backend checks permissions before soft-deleting, creating jobs, or emitting deletion-success events.
2. Decision binds to principal, tenant, document ID, and delete action; never reuse read decisions or decisions for another document.
3. If state, permissions, or checked versions no longer align at point of impact, do not delete using stale decisions.
4. On-behalf-of jobs must re-check runtime permissions per policy, even if created while user still held permissions.
5. When lacking sufficient allow evidence, respond per error contract without leaking out-of-scope documents. Denial audit events can still be logged per policy.

**Acceptance criteria:**

| Case | Setup and operation | Expected outcome |
| --- | --- | --- |
| Permitted | Principal in right tenant, holding delete permission on deletable document. | Deletes per contract, generates appropriate success evidence. |
| Direct call | Unauthorized user calls API via custom client, bypassing UI. | Denied, zero deletion jobs created. |
| Wrong object | Permitted on A, swaps ID to out-of-scope B. | B unaltered, B's data unreturned. |
| Wrong tenant | Valid account in A sends B's document ID and alters tenant header. | Cannot apply A's rights to B's resource. |
| Spoofed identity | Client sets role or user ID headers on untrusted path. | Cannot establish principal or rights from that claim. |
| Edit-only rights | User can edit content yet lacks delete permission. | Cannot delete. |
| Concurrent change | Document transitions to locked state before deletion commits. | Does not delete under stale state per consistency contract. |
| Removed permission | Session remains valid, delete permission removed per action's deadline. | Cannot use old session to delete past accepted window. |
| Policy error | Evaluator times out, lacking valid data or decision. | Does not allow and creates no deletion side effects. |
| Delayed job | Job waits in queue, requester loses permission before execution. | Stale decision insufficient; job obeys current runtime rights per policy. |

Revocation deadlines for delete permissions must be finalized separately in deployment profiles. Never extrapolate from the 30-second edit example to all actions if risks and requirements differ.

### 11.2. Evidence to verify beyond response codes

An HTTP denial outcome does not prove data was protected. Check payloads, headers, data states, job records, business events, and external calls to confirm zero unauthorized side effects.

For lists, mix permitted and unpermitted data, checking totals and pagination. For batches, mix objects with differing permissions. For GraphQL, query child relations and multiple fields in one query. For WebSockets, revoke permissions while connections remain open and watch data cease flowing past committed limits.

Use valid principals lacking permissions to test authorization. If every case uses fake or expired tokens, suites may prove only authentication. Also include allowed cases to catch misconfigurations denying everything.

Measure revocation from confirmation of permission change to enforcement points, including cached nodes and queued jobs. Test dependency failures, concurrent requests, and gateway-bypassing calls per actual deployment scope. Evidence needs corresponding configs and policy versions for reproducibility.

## 12. Maintaining requirements across the development lifecycle

Every new action requires defined subject, resource, conditions, and enforcement points before release. Route, resolver, job, and download catalogs must link to requirement IDs and test cases. Adding an endpoint skipping legacy middleware or offloading work to workers can open unchecked paths if relying solely on coding habits.

An illustrative traceability chain:

```text
R-S02: Swap documentId to access out-of-scope document
    -> SAZ-02: Verify trusted principal, tenant, and resource
    -> Tenant-scoped query + object policy on backend
    -> Cases with valid principal, wrong object, and wrong tenant
    -> Monitor denial decisions alongside correlation ID
```

Changing policies, caches, or attribute sources requires updating revocation requirements, deployment configs, and evidence. Simply verifying login still works does not prove authorization remains right. During recovery or version rollbacks, check policy and permission data compatibility to avoid restoring previously broader access states.

### 12.1. Applied exercise

A team says: “The gateway already checks tokens; the frontend only shows delete buttons to document owners; internal workers can trust every job.”

Complete the requirements by:

1. Listing read, edit, delete, export, and data-download paths needing permission enforcement.
2. Identifying trusted sources for principal, tenant, owner, and share permissions.
3. Writing conditions the server must check for an action on a specific object.
4. Specifying behavior when permissions change between check and update, or when jobs execute post-revocation.
5. Locking down cache scope, revocation deadlines, and behavior when policy sources go down.
6. Writing direct API test cases with valid principals hitting wrong objects, wrong tenants, and missing functional permissions.

Partial example answer: backend verifies `document.delete` on the current document, verified tenant, and permissible state before causing side effects. Workers receive trusted delegation context and evaluate runtime permissions per policy. Client headers, hidden buttons, or stale read decisions grant no delete permissions.

Server-side authorization requirements succeed when design teams identify every enforcement point, developers keep decisions accurate until the point of impact, and testers prove valid users remain blocked on out-of-scope actions. That is the foundation for protecting access rights across architecture and development lifecycles.
