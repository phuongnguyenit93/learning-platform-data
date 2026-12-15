# Log resource: Recording resources in authorization logs

## 1. Purpose of resource logging

In authorization, a decision involves more than **who** sent a request and **what action** is performed. The system must also know **which resource** the action targets and in **what context**. The core model:

~~~text
authorize(subject, action, resource, context)
  -> ALLOW | DENY | ERROR
~~~

For example, An has permission to read document `doc-41` in tenant Acme, cannot delete it, and cannot read `doc-98` in tenant Beta. A log with only `user=An action=read decision=DENY` is insufficient for investigation because it omits the target object, tenant boundary, applicable policy, and specific request. Conversely, logging the full contents of `doc-98` to explain why it was denied turns the log into a new leak vector.

**Log resource** is the practice of recording resource information in access and authorization events so decisions can be traced, vulnerabilities investigated, and audit requirements satisfied, while bounding stored sensitive data.

Within the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, this lesson belongs to the **Logging** chapter. It connects subject–action–resource–context with RBAC, ABAC, object-level ACLs, tenants, server-side enforcement, policy management, and security testing.

After this lesson, learners will be able to:

- Distinguish a client-requested resource ID from the actual server-verified resource.
- Build a log schema containing `resource.type`, safe references, tenant, scope, and version.
- Record ALLOW, DENY, and policy errors without leaking forbidden metadata.
- Apply the same principles to single objects, collections, search, export, batch, and background jobs.
- Enforce log access control, minimize data, prevent log injection, and verify audit completeness.
- Test accurate resource logging and tenant boundary isolation.

## 2. What is a resource in an authorization event?

A resource is the object or set of objects on which an action is controlled. The API path may hint at the resource, but does not always represent it completely.

| Request | Action checked | Resource |
| --- | --- | --- |
| `GET /documents/41` | `document.read` | A document with ID `41` |
| `PATCH /projects/9/members/7` | `project.member.update` | Membership relationship in project `9` |
| `POST /payments/13/approve` | `payment.approve` | Payment order `13` |
| `GET /documents/search` | `document.search` | Tenant's document collection and each result |
| `POST /documents/export` | `document.export` | Collection and export job |
| `POST /roles/assign` | `role.grant` | Role, grantee, and granted scope |

A resource typically has different attributes:

- **Resource type:** document, payment, project, tenant, account, user membership.
- **Resource reference:** ID or protected reference identifying the object.
- **Tenant/scope:** organizational boundary; resources may be tenant-scoped or system-scoped.
- **Owner/parent:** ownership or parent hierarchy when required by policy.
- **Classification:** sensitivity tier used by ABAC.
- **Version:** resource version or state at decision time.

A key distinction is separating **attributes used to make the decision** from **attributes that should be stored in logs**. The PDP may inspect group names, owners, clearances, or sensitive content to evaluate policy, whereas logs usually only need resource type, a safe reference, reason code, and policy version.

## 3. Which purposes does resource logging serve?

Three channels are frequently confused:

| Channel | Purpose | Appropriate resource information |
| --- | --- | --- |
| Access log | Request diagnostics, HTTP status, latency | Route template `/documents/:id`, resource type; avoid raw URL/query |
| Authorization decision log | Explain allow/deny for an action/resource | Resource reference, verified tenant, decision, policy version |
| Business/security audit log | Trace business intent and outcome | Resource version, actor, action, outcome, transaction/approval ID |

For example, a denied `PATCH /documents/41` may produce an access log `PATCH /documents/:id 403` and an authorization event `document.update DENY`. **Never emit `document.updated`** because the document was not modified. If policy allows the update but the database fails, the authorization event may be ALLOW while the outcome is FAILED. Keep these meanings distinct so investigators do not draw wrong conclusions.

Do not duplicate the entire document across all three channels. Each channel has its own field set, authorized readers, and retention period.

## 4. Structured schema for resource authorization logs

A structured log design enables consistent querying. Typical fields:

| Field | Meaning | Trustworthy source |
| --- | --- | --- |
| `event_id` | Unique event ID for deduplication | Server |
| `occurred_at` | Decision timestamp in UTC | Server |
| `request_id` / `trace_id` | Links requests across services | Controlled middleware |
| `subject_id` / `actor_type` | Acting user, service, or job | Verified auth context |
| `action` | Action evaluated | Internal action name, allowlist |
| `resource.type` | Resource type | Handler/policy |
| `resource.ref` | Identifier or safe pseudonym | Server-side resolver |
| `resource.scope` | Object, collection, or batch | Handler/service |
| `resource.tenant_id` | Matched tenant of the resource | Repository/PIP |
| `resource.version` | Version used in decision | Repository |
| `decision` | ALLOW, DENY, ERROR | PDP or policy logic |
| `reason_code` | Internal reason code | PDP |
| `policy_id` / `policy_version` | Policy applied | Policy engine |
| `outcome` | Blocked, completed, failed, pending | Executing service |
| `response_status` | HTTP status returned to client, if any | HTTP adapter |

This is a suggested list; not every event must contain every field. Never fabricate values just to "fill the schema". A request where the resource could not be resolved may lack `resource.tenant_id` or `resource.version`.

In particular, **do not trust client-supplied resource metadata**. Separate clearly:

~~~text
requested_resource_id = ID value sent by client, UNTRUSTED
resolved_resource_ref = ID resolved against database, TRUSTED
requested_tenant_id   = tenant value requested by client, UNTRUSTED
effective_tenant_id   = verified tenant of subject
resource_tenant_id    = actual tenant of resource, if resolved
~~~

Operators reading logs must be able to distinguish client-claimed values from server-verified values.

## 5. Example decision event on a document

An belongs to tenant Acme and has read access to a document, not edit access. An internal event may look like:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-81f3",
  "occurred_at": "2026-11-28T10:15:30.123Z",
  "request_id": "req-1a85",
  "trace_id": "trace-9d72",
  "event_type": "authorization.decision",
  "subject": {
    "id": "user-17",
    "type": "user",
    "effective_tenant_id": "tenant-acme"
  },
  "action": "document.update",
  "resource": {
    "type": "document",
    "ref": "doc-pseudo-82a1",
    "ref_kind": "pseudonymous",
    "scope": "object",
    "tenant_id": "tenant-acme",
    "version": 8
  },
  "decision": "DENY",
  "reason_code": "ROLE_MISSING_PERMISSION",
  "policy_id": "document-authz",
  "policy_version": "v12",
  "outcome": "blocked",
  "response_status": 403
}
~~~

`doc-pseudo-82a1` is illustrative; pseudonym generation must use proper algorithms and key management. `reason_code` is intended only for authorized internal channels. The public response may return only `403 ACCESS_DENIED` with a request ID for support investigation.

Information that **should not be logged automatically** includes: full `document.body`, confidential titles, full paths containing personal data, ACL lists, account numbers, passwords, cookies, access tokens, OTPs, upload payloads, or detailed policy expressions. These may be used during evaluation, but do not belong in logs.

## 6. Resource IDs can also be sensitive

Even when logs omit document bodies, resource identifiers themselves can leak data:

- Sequential IDs reveal scale or make other objects guessable.
- Paths such as `/customers/acme/medical-files/person-x` can expose person names and record types.
- Filenames like `salary-review-2026.xlsx` can reveal topics and dates.
- Emails, phone numbers, employee IDs, or bank accounts used as keys are personal data.
- Search queries may contain confidential project keywords or customer data.

Representation choices depend on purpose and log readers:

| Approach | Use case | Risks / limitations |
| --- | --- | --- |
| Real ID in protected audit store | Need exact object recovery | Requires strict RBAC and export controls |
| Internal surrogate ID | Reduces exposure in names/paths | Can still be correlated to infer users/objects |
| Token/pseudonym via trusted service | Correlate events without exposing IDs | Requires mapping or key management |
| Canonicalized HMAC | Compare events for same object in lower-privilege log channels | Protect and rotate keys; consider tenant and version scoping |
| Resource type only | Aggregate metrics/telemetry | Insufficient to investigate specific objects |

**Do not treat `SHA256(resource_id)` as anonymous** for predictable IDs. Anyone with the log can compute hashes for IDs 1 through 100000 and match them. If stable pseudonymization is needed, a construct like `HMAC(secret, tenant_id || type || canonical_id)` is stronger when the key remains secret. HMAC is not reversible encryption; if original ID lookup is required, use a separately controlled mapping store.

Never use resource IDs, customer names, or emails as metric labels: that explodes cardinality and spreads sensitive data to monitoring systems with broader access than the audit store.

## 7. When the resource does not exist or is concealed

Some endpoints follow an **existence-concealment** policy, returning the same `404` for "ID does not exist" and "resource exists, but caller lacks permission to know". Internal logs may distinguish these for investigation, but must never expose that distinction to the client.

Example:

~~~text
GET /documents/999999
  public: 404 RESOURCE_NOT_FOUND
  internal: resource_resolution=NOT_FOUND

GET /documents/41 (not permitted to view)
  public: 404 RESOURCE_NOT_FOUND
  internal: decision=DENY, disclosure=CONCEALED
~~~

The internal distinction is only valid if the log channel is properly access-controlled. Never send `owner_id`, `resource_tenant_id`, `classification`, or confidential reason codes in HTTP bodies, headers, redirect URLs, or caller-accessible dashboards.

An unresolved resource only has an **attempted reference**. If a client sends `id=../../private`, do not log it as an actually existing object. Bound length, escape control characters, and mark the source as untrusted. The verified `resource.tenant_id` must remain `null` when no trusted source exists.

For unauthenticated requests, object resolution can often be skipped altogether to avoid processing or leaking metadata. Logs then record actor type `anonymous` and the normalized route, without attempting to fetch tenant metadata from restricted objects.

## 8. Hierarchical and related resources

Many decisions rely on parent–child relationships. Example:

~~~text
tenant/acme
  -> project/9
    -> document/41
      -> comment/6
~~~

When a user deletes a comment, the PDP may evaluate permissions on both the comment and the parent document. The resource log can record a primary target alongside essential relationships:

~~~json
{
  "action": "comment.delete",
  "resource": {
    "type": "comment",
    "ref": "comment-pseudo-6",
    "tenant_id": "tenant-acme",
    "parent": {
      "type": "document",
      "ref": "document-pseudo-41"
    }
  },
  "decision": "DENY",
  "reason_code": "PARENT_DOCUMENT_ACCESS_DENIED"
}
~~~

Include the parent only when needed for investigation or specific policies. Do not copy entire folder trees, member lists, or ACLs unnecessarily.

For a payment, the primary resource is `payment/13`, while `source_account` and `beneficiary` are related resources. One representation uses a `related_resources` array with explicit `relation`:

~~~json
{
  "resource": { "type": "payment", "ref": "payment-pseudo-13" },
  "related_resources": [
    { "relation": "source", "type": "account", "ref": "account-pseudo-a" },
    { "relation": "destination", "type": "beneficiary", "ref": "beneficiary-pseudo-b" }
  ]
}
~~~

If related resources span different tenants, enforce policy checks on each boundary rather than assuming the payment ID authorizes all related entities.

## 9. Collections, search, export, and batch operations

### Collections and search

`GET /documents/search?q=...` targets a collection-scoped resource; each hit becomes an individual resource when applying read permissions. Search logs may record:

~~~json
{
  "action": "document.search",
  "resource": {
    "type": "document",
    "scope": "collection",
    "tenant_id": "tenant-acme"
  },
  "query_fingerprint": "query-hmac-token",
  "authorized_result_count": 5,
  "decision": "ALLOW",
  "outcome": "completed"
}
~~~

Do not log raw search queries by default. Keywords can contain customer names or confidential terms. `authorized_result_count` must reflect permission-filtered results; logs must not become a shortcut exposing total restricted document counts.

### Export

For exports, instead of logging thousands of IDs and all exported data, record `export_job_ref`, tenant scope, policy, permitted record count, a protected manifest reference, and a digest for reconciliation. The manifest requires its own storage, access control, and retention. Download endpoints must check permissions at access time per business requirements.

### Batch

A bulk delete of 100 documents might include 85 valid targets and 15 unauthorized ones. Policy may be **all-or-nothing** or **partial success**. Logs must accurately reflect the chosen semantics:

~~~json
{
  "action": "document.bulk_delete",
  "resource": {
    "type": "document",
    "scope": "batch",
    "batch_ref": "batch-7e5",
    "tenant_id": "tenant-acme"
  },
  "requested_count": 100,
  "allowed_count": 85,
  "denied_count": 15,
  "outcome": "partial"
}
~~~

This is an **internal log**, never JSON to return verbatim to the client. If the existence of those 15 denied documents is secret, the public response cannot expose that count. For all-or-nothing operations, check all resources before mutating anything to avoid partial mutations before hitting a DENY.

## 10. Logging at the server-side policy enforcement point

The **PEP (Policy Enforcement Point)** blocks or allows the action; the **PDP** decides permissions; the **PIP** provides membership, ACL, classification, and tenant facts. Resource logging should sit at the PEP or a shared component close to enforcement.

~~~mermaid
flowchart TD
  A[HTTP or Job request] --> B[Verify subject and tenant]
  B --> C[Resolve appropriate resource]
  C --> D[PEP calls PDP]
  D --> E{Decision}
  E -- ALLOW --> F[Business processing]
  E -- DENY --> G[Block request]
  E -- ERROR --> H[Fail closed]
  F --> I[Record outcome]
  G --> J[Structured authorization event]
  H --> J
  I --> J
  J --> K[Protected audit pipeline]
~~~

A single request can invoke authorization multiple times, e.g., checking `document.read` and then `document.update`. Use `decision_id`, or `request_id` combined with `action`, to show events represent distinct decisions rather than conflating them.

Decide when events are emitted: when the PDP responds, when business execution finishes, or both with explicit linking. `ALLOW` only means permission was granted; never infer `SUCCESS` when databases or external services may still fail.

A simplified TypeScript example:

~~~ts
type DecisionKind = "ALLOW" | "DENY" | "ERROR";

async function updateDocument(
  ctx: VerifiedRequestContext,
  id: string,
  patch: ValidatedDocumentPatch
) {
  // tenant comes from verified membership, never from request body
  const doc = await documents.findInTenant(id, ctx.tenantId);

  if (!doc) {
    await audit.append({
      requestId: ctx.requestId,
      subjectId: ctx.subject.id,
      action: "document.update",
      resource: {
        type: "document",
        scope: "object",
        attemptedRef: safeAttemptedReference(id),
        resolvedRef: null,
        tenantId: null
      },
      decision: "DENY",
      reasonCode: "NOT_FOUND_OR_NOT_VISIBLE",
      outcome: "blocked"
    });
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  const result = await policy.authorize({
    subject: ctx.subject,
    action: "document.update",
    resource: doc,
    context: { tenantId: ctx.tenantId }
  });

  await audit.append({
    requestId: ctx.requestId,
    subjectId: ctx.subject.id,
    action: "document.update",
    resource: {
      type: "document",
      scope: "object",
      resolvedRef: pseudonymize(doc),
      tenantId: doc.tenantId,
      version: doc.version
    },
    decision: result.kind,
    reasonCode: result.reasonCode,
    policyVersion: result.policyVersion,
    outcome: result.kind === "ALLOW" ? "authorized" : "blocked"
  });

  if (result.kind === "ERROR")
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");

  if (result.kind !== "ALLOW")
    throw publicError(403, "ACCESS_DENIED");

  return documents.applyAuthorizedUpdate(ctx, doc, patch);
}
~~~

This is pseudocode illustrating how to structure logs. Production systems must also enforce **existence-concealment** policies when the caller lacks read access: a 403 is only appropriate if the caller is permitted to know the object exists. Re-verify permissions at commit time when state may change between check and use (TOCTOU), and protect service paths from callers bypassing the handler.

`audit.append` is important, but never treat successful event emission as a successful business transaction. For actions requiring mandatory durable auditing, use an outbox/transaction mechanism or a strategy guaranteeing logging before commit.

## 11. Consistency across services and background tasks

In microservices, a request may traverse the gateway, API, PDP, worker, and storage. If each service logs resources inconsistently or drops correlation IDs, investigators cannot reconstruct the flow.

~~~text
Gateway         trace_id=tr-77 request_id=req-100
Document API    action=document.export resource=collection/acme
PDP             decision_id=dec-8 decision=ALLOW
Export worker   job_id=job-55 initiator=user-17
Storage service job_id=job-55 export_ref=exp-55
~~~

Standardize `resource.type`, tenant scoping, reference pseudonymization, and `event schema version`. Not every service needs raw IDs; if a service only handles job IDs, logging the job ID and correlation ID suffices.

For queued tasks, distinguish:

- **Initiator:** subject that requested the work.
- **Executor:** service account identity performing the processing.
- **Resource:** object or batch acted upon by the worker.
- **Auth decision:** decision at job creation time and decision at execution time, if policy requires re-evaluation.
- **Outcome:** completed, denied, failed, or unknown status.

For instance, a user is permitted to export at 10:00 but loses membership at 10:05; the worker starts at 10:10. If policy requires authorization at execution time, it must re-check. A log entry at job creation time cannot serve as an indefinite permit.

## 12. Preventing log injection and forged metadata

URL and request data can contain newlines, quotes, JSON, or strings spoofing another event. An error-prone pattern:

~~~ts
logger.info("Denied resource=" + request.params.id);
~~~

Mitigations:

1. Use a structured logger and standard JSON serializer; never concatenate raw input into log strings.
2. Validate ID format, length, encoding, and control characters.
3. Never allow clients to supply field names, resource types, subject IDs, or action codes via the body.
4. Clearly mark `requested_*` as untrusted; `resolved_*` comes from authoritative databases/PDPs.
5. Enforce a field allowlist at log ingestion; drop out-of-schema data.
6. Never log `Authorization` headers, cookies, OTPs, access tokens, raw bodies, or file uploads by default.

Structured logging keeps parsers reliable, but does not make inputs trustworthy. Content controls and log-system access controls remain essential.

## 13. Audit durability: avoiding lost or duplicate events

Sensitive actions such as fund transfers, admin role grants, or critical deletions often require guaranteeing **every executed action has a durable audit trail**. Calling `console.log` and continuing does not satisfy this requirement.

Common mechanisms:

- **Transactional outbox:** write the business update and outbox record in the same transaction; a worker relays the event to the audit sink.
- **Append-only store:** store events append-only and protect against unauthorized edits/deletions.
- **Idempotent ingestion:** stable event IDs to recognize duplicate retries.
- **Pipeline monitoring:** track backlog, error rates, latency, and missing required fields.
- **Fail closed when needed:** if policy mandates pre-commit audit guarantees and that mechanism is unavailable, halt the sensitive operation.

For read-only operations, asynchronous logging can reduce latency impact, provided acceptable log loss is defined per operational requirements. Never implicitly promise "zero lost events" on a best-effort architecture.

In distributed pipelines, events may arrive out of order. Use timestamps, sequences, resource versions, and correlation IDs to reconstruct ordering rather than relying solely on log ingestion time.

## 14. Securing the log store and restricting access

Resource logs can reveal who accessed which documents, whether an account exists, how many transactions a tenant has, or who approved an action. Therefore, **logs themselves are resources requiring authorization**.

| Risk | Control |
| --- | --- |
| Dashboard letting all staff view raw resource IDs | RBAC/ABAC for log readers and tenant scoping |
| Beta's logs visible to Acme operators | Index/tenant isolation or server-side query policy filtering |
| Sensitive data replicated into search indexes/snapshots | Apply consistent access controls and retention to all copies |
| Producers forging events | Authenticate services; verify source and ingestion schema |
| Logs altered to erase tracks | Restrict write/delete permissions; append-only and integrity monitoring |
| Logs containing tokens or confidential content | Redact at source; check pipeline and destinations |
| Indefinite retention | Retention periods matching purpose, sensitivity, and regulations |
| Uncontrolled log exports | Authorize and audit log export operations themselves |

Restrict who can view `resource.ref`, `reason_code`, and `resource.tenant_id`, even internally. Consider maintaining a restricted audit store with real IDs for investigations alongside a reduced-detail metrics/observability stream.

Never impose a fixed retention duration across every organization. Audit obligations, contracts, laws, and data protection policies dictate retention.

## 15. Monitoring from resource logs

For metrics, use only low-cardinality labels such as service, action, resource type, decision, and broad error codes:

~~~text
authorization_decisions_total{
  service="document-api",
  action="document.update",
  resource_type="document",
  decision="DENY"
} 124
~~~

Never attach `resource_id`, email, document title, search query, or access token as labels. Beyond leak risks, huge label sets cause high load and degrade metric usability.

Useful signals to monitor:

- DENY rates by action and resource type; sharp shifts after policy deploys.
- PDP errors and timeouts aggregated appropriately by service/tenant.
- Same subject rapidly probing many object IDs.
- ACL permissions revoked shortly before new access attempts.
- Unusual spikes in exports, deletions, or sensitive permission grants.
- Audit ingestion lag, backlog, schema validation failures, and retry counts.

Anomalies are signals for investigation, not automatic proof of attack. For instance, a 403 spike may stem from a buggy client or staggered policy rollout.

## 16. Resource logging testing exercises

Create fixtures with two tenants Acme/Beta; An and Binh within Acme; a tenant-public document, a private document, a document shared via ACL to An, a Beta document, and a nonexistent ID.

| Scenario | Check expected results |
| --- | --- |
| An reads a permitted document | Event records accurate action and resource reference; decision ALLOW |
| An edits a read-only document | DENY, outcome blocked, no `document.updated` event |
| An reads a Beta document | Receives no data; internal log does not mark forged tenant input as verified |
| Nonexistent ID | Only attempted reference recorded; no fabricated owner/tenant metadata |
| An alters `tenant_id` or `user_id` in body | Effective tenant/subject still comes from auth context |
| User's ACL revoked | New decision reflects active policy; no ALLOW from stale cache |
| PDP timeout | ERROR event and no execution; not falsely logged as policy DENY |
| Search with private keywords | Logs do not store raw query in shared observability systems |
| Batch export includes restricted documents | Logs accurate batch scope and outcome; response leaks no forbidden metadata |
| ID contains newlines/fake JSON | No forged log event created; schema still parses cleanly |
| Request carries cookie, bearer token, or OTP | Never appears in logs or dashboards |
| Worker retries the same event | Event ID/correlation supports deduplication |
| Acme staff queries Beta tenant audits | Denied by server; Beta resource metadata invisible |
| Audit sink unavailable | Sensitive action requiring mandatory audit does not commit contrary to policy |

Invariants to automate:

~~~text
for event in authorization_events:
    assert event.resource.type is registered
    assert event.action is trusted
    assert event.decision in {ALLOW, DENY, ERROR}
    assert event.effective_tenant is derived_from_verified_context
    assert noSecretsOrRawSensitivePayload(event)

for denied_sensitive_action in requests:
    assert noBusinessSideEffect(denied_sensitive_action)
    assert existsCorrelatedAuthorizationEvent(denied_sensitive_action)

for log_reader in test_users:
    assert log_reader.sees_only_authorized_audit_entries
~~~

Also test log-reading and audit-export APIs. Recording accurate events while letting users view another tenant's logs remains a critical authorization flaw.

## 17. Practice and checklist

**Exercise:** Design `GET /documents/:id`, `PATCH /documents/:id`, and `POST /documents/export` for tenants Acme/Beta. Access depends on RBAC (role), ABAC (classification, membership), ownership, object-level ACL, and tenant.

Implement:

1. Define `AuthorizationEvent` with subject, action, resource, context, decision, outcome, policy version, and request ID.
2. Separate `requested_resource_id` from `resolved_resource_ref` and server-derived tenant.
3. Create pseudonymization/allowlist helpers so raw contents or sensitive metadata are never logged.
4. Log decisions at the PEP for ALLOW, DENY, and ERROR; log outcomes separately when operations actually complete.
5. Attach correlation IDs across the export job and worker flow, with idempotent retries.
6. Write integration tests for cross-tenant access, nonexistent IDs, missing edit permissions, ACL revocation, log injection, and unauthorized log readers.

Before deploying, verify:

- Which object is the primary resource, and which are secondary relationships?
- Are resource type, scope, tenant, and version defined consistently across services?
- Are client-requested IDs clearly separated from server-resolved objects?
- Are any fields unnecessarily logging raw bodies, tokens, ACLs, or personal data?
- Do audits distinguish ALLOW/DENY/ERROR from business success/failure?
- Are batch, search, export, queue, and recently revoked permission flows covered?
- Are log read, export, and retention policies tested and audited?

**Key takeaway:** Resource logging clarifies **which target object** was checked for authorization in a specific request. A solid record links the resource to the subject, action, tenant, decision, policy version, and execution outcome; a safe record avoids copying sensitive contents, protects resource identifiers, and strictly controls access to the logs themselves.
