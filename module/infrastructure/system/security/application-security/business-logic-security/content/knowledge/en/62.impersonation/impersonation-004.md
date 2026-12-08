# Impersonation scope — Limiting action scope when acting on another's behalf

## 1. Impersonation does not mean using the entire target account

In the **Impersonation** chapter, a common situation is a support agent opening the application in a user's context to investigate an issue. The target user provides the business context, yet the person directly performing actions remains the support agent.

**Impersonation scope** is the set of constraints defining what that session may do, on which data, in which tenant, through which channels, and under what conditions. A single `isImpersonating = true` flag or an `effectiveUserId` field cannot express all of these constraints.

RFC 8693 describes impersonation as one party being perceived as another principal within a given authorization context; that context can be restricted in scope and lifetime. This does not require every implementation to grant all permissions of the target account. [RFC 8693, Section 1.1](https://www.rfc-editor.org/rfc/rfc8693#section-1.1).

This lesson chooses a controlled support model: business decisions evaluate the target user's context within the granted scope, while the system separately retains the real actor's identity for eligibility checks and auditing. This is an application design choice, not an assertion that every impersonation protocol transmits the exact same set of fields.

The security objective is to prevent a scoped support session from becoming an avenue to approve payouts, edit prices, change ownership, escalate permissions, or extract data outside the active case.

### Three concepts to keep separate

| Concept | Question it answers |
|---|---|
| Real actor | Who is directly using the support feature? |
| Effective subject | Which user context is the application evaluating? |
| Impersonation session and scope | To what extent, for what purpose, and until when is the actor permitted to use that context? |

Never overwrite the real actor with the effective subject and lose action provenance. Also never merge the actor's administrative permissions with the target user's permissions to form a permission set broader than the granted scope.

## 2. Running example: investigating invoice statuses

Ha is a support agent assigned to ticket `case-017` in tenant A. Minh is the target user. Minh has permission to view several of their invoices in the application.

Ha needs to investigate why two invoices, `inv-731` and `inv-732`, display different statuses. The system issues a session with the business profile `INVOICE_DIAGNOSIS`:

- Uses Minh's context only within tenant A and for the verified ticket.
- Views only the two invoices linked to the case.
- Performs only `invoice.view` and `invoice.payment_status.view`.
- Reads only diagnostic fields such as invoice number, amount, currency, status, and necessary processing timestamps.
- Cannot edit prices, issue refunds, change payout recipients, approve disbursements, or run bulk exports.
- Cannot open another impersonation session, create API keys, grant permissions, or alter authentication credentials.
- Has a finite lifetime and can be ended or revoked.

Profile and action names in this lesson are illustrative models, not standard scope names of a specific protocol.

### Expected outcomes

| Request in session | Outcome |
|---|---|
| View status of `inv-731` if Minh is still permitted to view it | Permitted for the granted fields |
| View `inv-999`, even though Minh can view it in a normal session | Denied because it is outside the support session's invoice set |
| View an invoice in tenant B | Denied because it is outside the tenant |
| Call refund API for `inv-731` | Denied because the action is not granted |
| Request additional sensitive payment fields | Do not return fields outside the data scope |
| Generate an export of all of Minh's invoices | Denied due to different action and volume scope |
| Use Ha's own admin permissions to bypass session limits | Denied in this impersonation mode |

If a support agent truly needs an administrative operation like restoring access, the application should route it through a separately authorized admin action with clear guards and audit logs. Never silently turn a diagnostic session into a full-privilege session.

## 3. Scope consists of multiple constraint dimensions

A bare `read` or `support` string is usually insufficient. Effective scope is a combination of constraints:

| Scope dimension | Example | Failure when omitted |
|---|---|---|
| Actor | Ha and a verified support login session | Someone else reuses the session ID or session credentials |
| Subject | Minh | Client swaps the target user between requests |
| Tenant | Tenant A | Changing tenant in URL/header to read other data |
| Business action | `invoice.view` | An endpoint in the same invoice group has a refund side effect |
| Object | `inv-731`, `inv-732` | Guessing IDs or accessing every invoice the subject can view |
| Data fields | Amount, currency, status | Returning extra financial details, tokens, or unnecessary private data |
| Volume and access pattern | Detail view, no bulk export | Turning single-object view access into downloading the entire dataset |
| Purpose | Ticket `case-017` | Using support privileges outside the authorized case |
| Time and state | `ACTIVE` session, not expired | Token still within expiry while session has already ended |
| Channel and service | Billing API and granted flows | Reusing context at a service with weaker checks |
| Business guards | Version, state, approvals, and independence rules if any | Using impersonation to bypass normal workflows |

Not every system needs a separate configuration field for every row. However, every dimension that can affect a decision must have a specific rule and clear enforcement point.

### Permission by action, not just HTTP method

`GET` does not prove there are no business side effects. An endpoint can mark records read, trigger notifications, or generate documents when called. Conversely, a search API using `POST` can still be read-only.

Bind scope to meaningful actions like `invoice.view`, `invoice.export`, or `refund.create`, and map each route to its action. "Allow all GETs under `/billing`" cannot replace this model.

### Fixed scope vs. dynamic scope

The example session binds to two fixed invoice IDs. If a new invoice is created later, it is not automatically added to the session just because the subject has read permission.

Another profile might use a dynamic condition such as "orders of the subject in project X". In that case, define clearly when the relationship is evaluated, who can modify that relationship, and whether the scope may expand as data changes.

Do not mix the two semantics. An invoice list approved for a ticket should not turn into "all current and future invoices" simply because the backend changes its query.

## 4. Computing effective permissions by narrowing

In a model simulating restricted subject permissions, a decision is permitted when all of the following hold:

```text
allow(real_actor, subject, session, action, object) =
    actor is authenticated and still eligible to support this context
    AND session was issued to the right actor and permitted login context
    AND session is ACTIVE, not expired, and matches current permission version
    AND subject and tenant match session bindings
    AND action belongs to the granted set
    AND object belongs to the session's resource scope
    AND subject currently has permission to perform action on object
    AND data fields, volume, service, and purpose all match
    AND applicable business guards pass
```

This model does not take the union of actor and subject permissions. Even with separate technical admin privileges, Ha must not use them to issue refunds inside an `INVOICE_DIAGNOSIS` session.

Nor is it required that Ha already hold direct permission to view Minh's personal invoices on a regular account. Authority to use the scoped support feature is what lets Ha enter that context. What must be checked is eligibility to use impersonation and the granted scope, rather than requiring the actor to already possess all the same data permissions as the subject.

### Do not exceed subject permissions in this model

If Minh loses read access to `inv-731`, the session does not keep reading just because Minh was permitted at session creation time. Current subject permission checks must follow the application's consistency requirements.

If the subject is an administrator, the support session still does not inherit all administrative permissions. The session's scope ceiling continues to bound actions and objects.

An application may have internal investigation tools permitted to read data the subject cannot view. That is a separate type of administrative privilege with a different policy, and should not be disguised as simulating the subject's permissions in this lesson.

### Default deny and verify every call path

If an action, object type, or data field has not been explicitly granted, deny or omit that data per contract. OWASP recommends denying by default and validating permissions on every request, across all invocation paths; this is especially critical when an impersonation context has multiple entry points. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

Hiding buttons in the UI only helps operators understand boundaries; the server must still block direct calls to the action.

## 5. Issuing sessions with a clear permission ceiling

Being allowed to initiate impersonation does not mean freely choosing an unbounded scope. The session creation flow must verify which tenants and subjects the actor may support, for what purpose, and within what approved bounds.

An illustrative workflow:

1. Authenticate the actor, check account status, and verify step-up authentication if required by policy.
2. Verify the actor is assigned or authorized for the target ticket and tenant.
3. Verify the subject, related resources, and prerequisites like consent or approval if required by the workflow.
4. Compare requested scope against permitted profiles, the actor's permission ceiling, and business constraints.
5. Persist the session with bindings, version, expiration, and decision evidence.
6. Issue a verifiable access context that preserves the real actor.

Requirements around consent, approvers, or step-up authentication are policy choices depending on system type, not identical across all sessions.

### Illustrative session data

```json
{
  "session_id": "imp-083",
  "real_actor_id": "support-ha",
  "operator_login_session_id": "login-620",
  "subject_id": "user-minh",
  "tenant_id": "tenant-a",
  "purpose_ref": "case-017",
  "profile": "INVOICE_DIAGNOSIS",
  "allowed_actions": [
    "invoice.view",
    "invoice.payment_status.view"
  ],
  "resource_ids": ["inv-731", "inv-732"],
  "field_profile": "INVOICE_DIAGNOSTIC_FIELDS",
  "allowed_services": ["billing-api"],
  "bulk_export_allowed": false,
  "valid_until": "2026-11-22T04:30:00Z",
  "status": "ACTIVE",
  "scope_version": 4,
  "policy_version": "support-scope-9"
}
```

This is a server-side business structure, not a standard token format. A session identifier does not confer permission on its own; requests must still prove an access context matching the actor and session.

`operator_login_session_id` illustrates one way to bind a support session to an operator's login session. If usage across multiple login sessions or devices is allowed, design that rule explicitly rather than omitting the binding.

### Do not silently widen scope when configuration changes

Preserve the granted permission ceiling and corresponding approval evidence. Current policy may tighten usage; updating a shared profile must not automatically widen existing sessions.

To add a refund action, add more resources, or change subject/tenant, a new authorization decision with appropriate prerequisites is required. This can be a new session or a separately versioned and approved expansion mechanism, but old credentials must not automatically inherit the expansion.

Missing `resource_ids` must never default to all resources. Missing `allowed_actions` must never turn into full-access mode. An unrecognized profile name must be handled as an invalid configuration rather than falling back to a broader profile.

## 6. Enforcing object and field limits at the data access layer

The `invoice.view` permission only defines the action type. It does not answer which invoices and which fields may be read.

In a simple model where each invoice has a single `owner_user_id`, queries can join tenant, subject, and session resource set simultaneously:

```sql
SELECT i.id, i.currency, i.total_amount, i.status
FROM invoice i
JOIN impersonation_invoice_scope s
  ON s.tenant_id = i.tenant_id
 AND s.invoice_id = i.id
WHERE s.session_id = :verified_session_id
  AND i.tenant_id = :bound_tenant_id
  AND i.owner_user_id = :bound_subject_id
  AND i.id = :requested_invoice_id;
```

`verified_session_id`, `bound_tenant_id`, and `bound_subject_id` come from the verified server context, never independently from arbitrary client-submitted fields. The scope table needs appropriate tenant/object constraints and must not be user-writable.

The illustrative query assumes subject read permission is based on direct ownership. If the application uses project membership, invoice sharing, or group permissions, replace it with the actual access condition rather than treating `owner_user_id` as a universal solution.

### Do not filter only after retrieving everything

Fetching all invoices of a tenant and filtering partially in the UI can leak data through responses, total counts, pagination, caches, or logs. Apply the exact same scope to list queries, count queries, aggregations, and related file downloads.

If a batch API accepts multiple IDs, define an explicit policy for out-of-scope items: reject the whole batch or return per-item authorized results. Never let a valid first item cause the entire batch to be allowed.

### Projection and data masking

Do not serialize a full entity and hope the frontend hides sensitive fields. Build response projections according to the granted field profile. Disallowed fields must never appear in JSON, downloaded files, or error payloads.

Masking partial data does not substitute for read authorization. For instance, amounts and beneficiary names, though not credentials, may still fall outside the case's scope. Newly added fields on an entity must not automatically flow into a diagnostic profile simply because a serializer uses defaults.

Never mutate underlying source data to create a restricted view. A field profile is a presentation policy for permitted results, not an operation to erase or alter invoice values.

## 7. Scope does not bypass state machines and business rules

The `INVOICE_DIAGNOSIS` session in the example cannot write data. If another support flow permits writes, grant each specific action and constrain both the editable fields and permitted states.

Suppose a separate profile `ORDER_NOTE_ASSIST` allows only updating the delivery note of an order in an eligible state. That permission does not include changing the shipping address, quantity, price, beneficiary, or payment status.

| Check layer | Question to answer |
|---|---|
| Action scope | Is the session allowed to perform `order.delivery_note.update`? |
| Object scope | Is it the granted order, under which tenant and subject context? |
| Field scope | Is the request editing only `delivery_note`, or injecting `price`/`owner_id` too? |
| State machine | Is the order still in a state where delivery notes may be edited? |
| Object version | Does the current content match the version the operator viewed? |
| Other guards | Are approvals, length limits, or related conditions required? |

Never bind a support request into a full entity and save all fields. Use DTOs or business commands accepting only editable attributes and reject invalid fields per API contract.

### Place checks within a consistency boundary with mutations

Checking session and scope once before waiting on locks is insufficient if the session can end or the object can change state while waiting. Write flows must protect the authorization gate and the object using appropriate transactions, locks, or conditional versioning.

```text
BEGIN
  Acquire processing control of session/authorization gate and object in a consistent order.
  Read fresh decision time after necessary waiting steps.
  Verify current actor, subject, session, action, object, field, and guards.
  Update only permitted fields on the exact version.
  Record idempotency result, audit, and outbox if applicable.
COMMIT
```

If the session, subject permissions, or related state live in another system, a local transaction does not automatically synchronize them. A contract covering permission versions, freshness, decision points, and behavior under insufficient trust is required per the application's guarantees.

### Do not turn support into a separation-of-duties bypass

If an actor created a proposal in another role, switching the effective subject must not turn that actor into an independent approver. Self-approval prohibitions or two-person rules must inspect the identities and authority sources the business genuinely cares about.

In this lesson's model, a diagnostic session cannot produce approvals. In another flow, if an action requiring the customer's personal confirmation is permitted, specify which confirmations a support agent may perform. A click under impersonation is not automatically proof of the customer's self-confirmation.

### Idempotency does not expand permissions

For authorized write actions, identify intent with an appropriate scope, such as actor, session, action, and key; the fingerprint must also bind the object and request contents. Same key with a different subject, object, or command must not silently reuse a result.

If the operation already committed, retries must not repeat effects. After the session ends, re-reading historical results requires a current read-permission policy; old keys do not allow executing previously unaccepted intents or extending the session.

## 8. Preserving scope across all channels and service boundaries

Scope is only effective when every component producing results or applying effects understands and enforces it. Properly checking a web controller while GraphQL, mobile APIs, or workers ignore context still leaves a privilege-bypass path.

### Context must be verified, not merely forwarded

Internal context may contain session ID, real actor, effective subject, tenant, scope version, purpose, and target service. Those fields must come from a verified trusted mechanism; an `X-Impersonated-User` header sent from the internet is insufficient.

At the system edge, sanitize client-supplied headers and build internal context only after authentication. Downstream services must verify the caller and ensure the context fits their own expectations; never implicitly trust every request coming from an internal network.

Credentials used during impersonation must not become the subject's ordinary full-access credentials when passed to downstream services. If a downstream service cannot enforce necessary constraints, do not forward data or permit that action through it just to make the workflow run.

```mermaid
flowchart LR
    A[Authenticated actor] --> B[Resolver verifies support session]
    B --> C[Check scope and subject permissions]
    C --> D[Business service enforces object and guards]
    D --> E[Permitted data projection]
    D --> F[Audit preserves actor and subject]
```

The diagram shows a responsibility structure, not a requirement that every box be an independent service.

### Do not fall back to a normal session when context is missing

If a request uses an impersonation credential or session but lacks scope, cannot find the session, mismatches version, or cannot verify the subject, handle it as an error per policy. Never fall back to checking the actor's admin permissions or the subject's full permissions as a fallback branch.

In particular, never allow one request to pick the real actor from session A, the subject from session B, and the scope from session C. Bindings must belong to the same issued context and be verified consistently.

### Access paths easily overlooked

| Channel or mechanism | What must hold |
|---|---|
| REST, GraphQL, mobile API | Identical action/object/field semantics despite different request shapes |
| Batch APIs and nested resolvers | Authorization on every object and every data fragment |
| WebSocket or stream | Initial scope and continuation rules per contract, even when session ends |
| Attachments and download URLs | Permissions on related files, expiration, and usability after session ends |
| Background exports or reports | Scope at intake, during processing, and at result download per policy |
| Notifications or callbacks | Must not trigger out-of-scope actions simply because a read step invoked them |
| Cache | Results must not be reused across broader/narrower contexts with wrong permissions |

### Caches and download links carry authorization risk

Do not cache a subject's full response and serve it to a session limited to a narrow projection. Cache keys or projection pipelines must consider scope-determining factors: tenant, subject, object, field profile, and relevant policy version.

Permission-decision caches also depend on session state, subject permissions, and dynamic facts. Cache TTLs must match revocation or termination contracts; never serve stale permissions indefinitely when the verification source errors out.

An issued download URL can continue working independently after a session ends if the file server checks only URL signature and expiration. If policy requires blocking immediately upon download, use a download route that checks current status or an appropriate revocation mechanism. Removing the download button does not invalidate a copied URL.

## 9. Centralized check sketch in Java

Separating real actor, session, and subject into strongly typed components reduces user-ID mixup errors. Verified context should not be constructed by directly deserializing request bodies.

The following sketch reads an invoice under the diagnostic profile; classes and repositories are illustrative interfaces:

```java
@Transactional
public InvoiceDiagnosticView viewInvoice(
        VerifiedRequestContext request, UUID invoiceId) {

    request.requireMode(IMPERSONATION);
    Actor actor = request.realActor();

    ImpersonationSession session = sessions.lockForActor(
        actor.id(), request.impersonationSessionId()
    ).orElseThrow(NotFoundException::new);

    policy.requireActorSessionBinding(request, session);
    policy.requireActorEligibleForSupport(actor, session);
    policy.requireCurrentSubjectContext(session);

    Instant decisionAt = trustedClock.instant();
    policy.requireActiveSessionAndVersion(
        session, request.scopeVersion(), decisionAt
    );
    policy.requireAllowedService(session, "billing-api");
    policy.requireAllowedAction(session, "invoice.view");
    policy.requirePurposeStillValid(session);

    InvoiceDiagnosticProjection invoice = invoices
        .findVisibleInImpersonationScope(session, invoiceId)
        .orElseThrow(NotFoundException::new);

    subjectPolicy.requireCanViewInvoice(session.subjectId(), invoice);
    FieldPolicy fields = policy.allowedDiagnosticFields(session);
    InvoiceDiagnosticView result = views.project(invoice, fields);

    audit.recordImpersonatedRead(
        actor, session, invoice.id(), fields.id(), decisionAt
    );
    return result;
}
```

`lockForActor` illustrates a synchronization gate with session state changes. It does not automatically protect subject permissions or purpose relationships stored in other tables or systems. Implementations must ensure facts requiring consistency are read, locked, or version-checked under the same decision contract.

`findVisibleInImpersonationScope` must genuinely enforce tenant and session object sets, not merely search by invoice ID and trust the method name. `project` must output only allowed fields, never returning a full entity inside a wrapper.

The timestamp is captured after steps that might wait before the decision point. If significant waits remain afterward, revisit timestamp placement and live-session semantics. The clock source must meet the application's trust policy.

### Auditing before disclosing data

If this access type mandates durable auditing, return content to the client only after the required write path succeeds per design. A service-wrapping transaction can assist local co-writes, but check when the response is actually flushed.

Do not start streaming sensitive data first and hope writing an audit entry at the end of the stream always succeeds. For long streams, explicitly design acceptance checkpoints, continuation checks, and recording of served portions.

## 10. Session lifecycle and scope when policy changes

A simple lifecycle may include `REQUESTED`, `ACTIVE`, `ENDED`, `REVOKED`, and `EXPIRED`. Whether pending-approval states are needed depends on session type and policy.

Key constraints:

- Actor, subject, tenant, and scope ceiling are explicitly bound at issuance.
- Expanding scope or switching subject/tenant requires a new decision, never silently mutating an active session.
- Tightening scope must create a new version or an appropriate mechanism to invalidate stale contexts.
- Ended sessions must not reactivate from retries or a stale `ACTIVE` event arriving late.
- Do not auto-extend duration merely because of activity or token refresh, unless policy explicitly permits renewal.

When subject permissions or actor eligibility change, current checks can reduce usable rights below the ceiling set at issuance. They should not unlock actions that were excluded from the original session.

### Ending the session and returning to actor context

Upon exiting impersonation, the application returns to the verified operator context while stopping use of the subject context. Never take an arbitrary user ID from the client to identify the account to restore.

Multiple tabs require clear semantics: which session uses which subject, which session an exit action applies to, and how old credentials are handled. Avoid a global variable causing a tab viewing tenant A to accidentally send requests under a subject from tenant B.

The UI should display that the actor is in support mode, the current subject/tenant, primary scope, and how to exit. This reduces operational confusion; server checks remain the enforcement layer.

### Disallow nested sessions by default

In the example profile, all actions creating new impersonation are prohibited. If the subject is an administrator, do not allow using the subject's "view as" feature to pivot to another user and break out of the initial scope.

If a product genuinely supports such chaining, a dedicated policy is needed for the actor chain, per-step permission ceilings, depth limits, and traceability. Resetting `effectiveUserId` must never erase the original actor or granted scope.

### Revocation guarantees must be stated accurately

Ending a session at the source does not automatically close every stream, cancel every job, or invalidate every issued URL. Choose the boundaries to enforce and ensure participating components uphold them.

If the guarantee is only blocking new decisions, state that accurately. If the guarantee covers blocking file downloads or pending effects as well, checks are needed at those boundaries. A version inside a token provides no revocation effect if the enforcer compares it only against a stale cache.

## 11. Auditing to prove the scope used

Audit logs must retain both actor and subject. A line reading "Minh viewed invoice" is insufficient if Ha was actually operating through a support session.

Useful facts include:

- Session ID, real actor, operator login context, and effective subject.
- Verified tenant, ticket, or purpose reference.
- Action, object type, object ID, scope version, and policy version.
- Field profile or projection type returned, without necessarily copying all viewed data.
- Decision timestamp, session state, and allow/deny outcome.
- Operation ID along with object version when business mutations occur.
- Reason for termination, revocation, or scope change, and the authorized actor who performed it.

Distinguish requests received from data served or changes committed. A denied call must never be recorded as the customer successfully performing that operation.

Do not place support actions into the subject's personal confirmation history as if the subject clicked approve or consented themselves. When business logic requires such evidence, maintain separate actor types and confirmation sources.

### Signals to investigate

| Signal | Possibility to inspect |
|---|---|
| Multiple requests changing invoice IDs outside the session list | Object enumeration or misconfigured scope |
| Diagnostic session calling refund or role-grant endpoints | Attempted action escalation or client applying wrong mode |
| One actor switching across many subjects/tenants without matching tickets | Support feature abuse or flawed session issuance workflow |
| Returned data exceeds field profile | Projection or cache leaking out-of-scope fields |
| Requests still producing new effects after termination per contract | Call path missing checks or stale authorization info |
| Large exports originating from a detail-view-only profile | Uncontrolled bulk access path |

Signals are leads; correlate client behavior, policy, and case records before drawing conclusions. Never log bearer tokens, cookies, or secret content in audits. Permissions to search and export support history must also be restricted since it may contain sensitive customer and staff details.

## 12. Testing out-of-scope scenarios

Tests must verify data actually returned, effects actually committed, and audit provenance. Checking only that UI buttons are hidden does not prove backend security.

| Scenario | What must be proven |
|---|---|
| Another actor uses Ha's session ID | Denied due to actor/context binding mismatch |
| Modifying subject or tenant in body, URL, or header | Does not alter session binding |
| Viewing `inv-999` outside the two granted IDs | No data leaked, even though subject can view it in normal mode |
| Subject loses read access to an invoice already in scope | Does not continue reading on stale rights outside contract |
| Subject receives higher role after session issuance | Does not unlock actions beyond scope ceiling |
| Ha uses separate admin permissions while request is in impersonation | Does not combine permissions to bypass scope |
| Direct call to refund API while button is hidden | Denied with no refund outbox/effect |
| Calling a GET with business side effects outside profile | Not allowed merely because HTTP method is GET |
| GraphQL requesting out-of-scope fields or resolvers | Does not return unauthorized fields or objects |
| Batch with one valid ID and one out-of-scope ID | Behaves per partial/all-or-nothing contract without leaking unauthorized items |
| List filtered while count/aggregate endpoint is unfiltered | Test detects and blocks statistical leakage |
| Request adds sensitive fields to projection options | Does not widen response beyond field profile |
| Entity gains a new field after an application update | Does not automatically appear in diagnostic responses |
| Cache holds broad response from normal session | Not erroneously served to narrow impersonation session |
| Missing scope or wrong version while subject holds strong role | Does not fall back to full subject permissions |
| Missing impersonation context while actor holds admin role | Does not fall back to actor permissions within the failed request |
| Empty scope or unrecognized profile | Never turns into wildcard/full access |
| Creating credentials, granting roles, or nested impersonation | Blocked per illustrative profile |
| Submitting patch containing both note and price/owner | Processes only per allowed DTO and policy; writes no unauthorized fields |
| Object changes state or version while request waits on lock | Checks protected state, never uses stale guards |
| Retrying write command with same key | Does not repeat effect; key does not exempt current read-permission check |
| Changing content/subject with same key | Rejects intent conflict |
| Session expired while token still unexpired | New decisions still check session state and expiration |
| Ending session while export/stream runs | Behavior matches committed continuation/cancellation boundaries |
| Reusing download URL after session ends | Behavior matches download policy, not merely relying on button disappearance |
| Scope changes concurrently with an action | Outcome matches decision point and authoritative version |
| Two tabs using two different sessions/subjects | No mixing of actor, subject, tenant, or scope |
| Audit written for an impersonation operation | Contains real actor, subject, session, and accurate scope version |

### Quantitative scenario on returned data

Seed three invoices Minh can view in a normal session: `inv-731`, `inv-732`, `inv-999`. Create a session granting only the first two IDs and a field profile containing `id`, `currency`, `total_amount`, `status`.

When calling list, detail, count, and batch endpoints across supported paths:

```text
No inv-999 record appears in any permitted output.
List and count consistently reflect the set of two in-scope invoices.
Each record contains only fields in the granted projection.
No mutations or refund events are produced from these reads.
Audit identifies Ha as actor, Minh as subject, and session imp-083.
```

If a detail endpoint blocks properly while an export endpoint still returns all three invoices, the test must fail. Scope is a property of actions and data, not merely of one selected route under test.

### Testing concurrent changes

Hold a request right before the session check gate using a synchronization point in tests, end or tighten scope via another transaction, and let the request proceed. Verify outcomes against the defined contract while ensuring no response or effect is produced using the invalidated context.

Also test policy changes, subject permission loss, delayed workers, and services missing cache updates. Mocking a function to return `true` proves none of these boundaries; tests involving transactions and context propagation must exercise the real enforcing components.

## 13. Design self-check questions

Before implementing impersonation scope, the engineering team must be able to answer:

1. Who is the real actor, who is the effective subject, and where are both identities kept separate?
2. Under what authority and purpose is the actor permitted to support this tenant/subject?
3. How does scope constrain actions, objects, data fields, volume, and services?
4. Is the object set fixed or dynamic; can new data automatically join the scope?
5. Could effective permissions widen by merging actor and subject rights or by modifying a profile?
6. At what points are subject permission loss, actor suspension, or session termination enforced?
7. Do every endpoint, resolver, job, stream, file download, and cache maintain the exact same limits?
8. When context is missing or unverifiable, does the system deny instead of falling back to broader rights?
9. For write actions, is scope paired with field allowlists, state machines, versions, and idempotency?
10. Could the session be used to self-approve, open nested sessions, create credentials, or issue longer-lived access?
11. Can the audit log prove which scope the actor used on which data without pretending to be the subject's personal action?
12. Which tests prove scope cannot be bypassed by swapping IDs, changing channels, requesting extra fields, or running concurrently?

Impersonation scope succeeds when a session opens only the exact context needed for an authorized purpose, all access paths enforce the boundaries together, and the real actor's identity is always preserved. Subject permissions, session ceilings, and business rules must all pass before data or side effects are produced.
