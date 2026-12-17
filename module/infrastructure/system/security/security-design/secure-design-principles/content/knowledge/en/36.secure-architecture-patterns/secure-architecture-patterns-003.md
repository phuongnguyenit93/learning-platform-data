# Policy enforcement point — Enforcing security policies

## 1. Learning objectives and context

In a system comprising an API Gateway, microservices, databases, queues, and administrative tools, the same resource can be accessed through multiple paths. A "Hide" button in the user interface does not stop direct requests to the API; an authorization check at the Gateway does not automatically protect a worker reading the database; a service mesh rule does not know whether a user owns the requested record. Security architecture must define **where every sensitive action is actually checked and blocked**.

A **Policy Enforcement Point (PEP)** is the component that **applies a policy decision** to an actual operation: permitting, denying, or permitting only a narrow scope after verifying necessary conditions. A PEP may reside in middleware, a gateway, a service, a database, or an intermediate point suited to the resource and action being protected.

This lesson belongs to the **Secure architecture patterns** chapter in the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module emphasizes **least privilege, secure defaults, defense in depth, and fail-secure error handling**, alongside identifying trust boundaries, minimizing attack surfaces, and evaluating architectural decisions before deployment.

After this lesson, learners can:

- Distinguish a PEP from a **PDP (Policy Decision Point)**, **PIP (Policy Information Point)**, and **PAP (Policy Administration Point)** in an access control model.
- Choose PEP placement to achieve **complete mediation**: all relevant access paths pass through required permission checks.
- Design decision contracts covering **allow/deny/indeterminate**, data scopes, and mandatory obligations, with **fail-secure** behavior when context is missing.
- Prevent **confused deputy**, object-level privilege bypasses (BOLA/IDOR), cross-tenant access, bypasses via legacy APIs, background jobs, and **time-of-check to time-of-use** (TOCTOU) flaws.
- Write illustrative code, negative tests, telemetry, and PEP review checklists applicable during architecture reviews.

**Opening scenario:** In a multi-tenant SaaS system, `GET /documents/{documentId}` verifies the JWT at the API Gateway. The `Document` service then queries the database using `documentId` without checking ownership. A tenant A user holds a valid token yet guesses a document ID belonging to tenant B. The Gateway lets the request pass because the token is valid; the service returns tenant B's document. **Successful authentication does not equate to successful authorization.** A PEP must evaluate permissions by **actor–action–resource–context** where sufficient data exists to judge.

## 2. Where does a PEP sit in an access control architecture?

A common model separates **policy decisions** from **policy enforcement**:

| Component | Responsibility | Example |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Intercepts operations, gathers sufficiently trusted context, requests decisions, and enforces outcomes | Middleware `authorize(document.read)`; export gate |
| **PDP — Policy Decision Point** | Evaluates policies and returns decisions with conditions/scopes | Policy engine evaluating role, tenant, document state |
| **PIP — Policy Information Point** | Supplies required attributes from trusted sources | Identity service, resource metadata, tenant membership, risk signals |
| **PAP — Policy Administration Point** | Manages and approves the policy lifecycle | Policy repository with reviews, versioning, approvals, and publishing |

These terms are commonly associated with authorization architectures like XACML; in practice, they can be libraries, separate services, or functions inside one application. **Four separate network services are not required** to apply this model. What matters is clearly defined responsibilities and testable trust assumptions.

```mermaid
flowchart LR
    U["Client or workload"] --> PEP["PEP: intercepts request"]
    PEP -->|Authorization request| PDP["PDP: evaluates policy"]
    PIP["PIP: trusted attributes"] --> PDP
    PAP["PAP: approved policy"] --> PDP
    PDP -->|Allow / Deny / Indeterminate + constraints| PEP
    PEP -->|Conditions met| S["Protected service / resource"]
    PEP -->|Conditions not met| X["Safe denial + audit"]
```

**Example:** The PEP in Document Service receives a document read request. It verifies the identity supplied by middleware, queries document metadata (tenant, owner, classification) from a controlled repository, calls the PDP, receives `allow` with `allowed_fields`, reads the record, and returns only the permitted fields. If the PDP returns `deny` or cannot determine an outcome, the PEP refuses access.

### 2.1. Do not confuse three distinct checks

**Authentication** verifies who is communicating (user or workload), **authorization** determines what that principal may do on which resource, and **policy enforcement** ensures the authorization result is applied along the actual execution path.

Example: The API Gateway validates the JWT's issuer, audience, signature, and expiration, producing a `VerifiedPrincipal`. At the service PEP, the system still must ask `document.read` for the specific document with its specific tenant and data classification. The PEP must not trust an `X-User-Role: admin` HTTP header simply because the request transited the Gateway.

## 3. Properties that make a PEP trustworthy

An effective PEP exhibits these fundamental properties:

1. **Complete mediation:** every operation within the control scope is checked along any path capable of producing real effects; no unguarded "shortcuts" exist.
2. **Tamper resistance:** callers cannot bypass or alter check outcomes; changing configurations or policies requires proper permissions and auditing.
3. **Minimality:** enforcement logic is compact enough to review, test, and observe cleanly without mixing unnecessary privileged logic.
4. **Context integrity:** actor, action, resource, and relevant attributes originate from verified sources; externally supplied data never automatically becomes permission proof.
5. **Fail securely:** missing valid decisions, PDP errors, timeouts, or unverifiable attributes never turn into `allow`.
6. **Enforcement fidelity:** if the PDP permits reading only 3 fields, the PEP genuinely filters them at data extraction; if constrained to a tenant, the query enforces that exact constraint.
7. **Auditability:** sufficient trail to investigate actor, action, sanitized resource reference, policy version, decision, and reason without leaking secrets.

A PEP can call the PDP successfully and still **enforce incorrectly**. For example, the PDP returns `allow_fields=["title"]`, yet the PEP runs `SELECT *` and serializes the entire entity. A right decision enforced wrongly still creates a vulnerability.

### 3.1. Goal: govern every path that can produce side effects

Resources are not accessed solely through primary APIs:

- HTTP/gRPC endpoints, including API v1, API v2, and administrative routes;
- background jobs, cron tasks, message broker consumers, and webhooks;
- direct database queries, report exports, notebooks, and data warehouses;
- caches, file/object storage, search indexes, and CDNs;
- internal inter-service operations, even within the same VPC;
- recovery, replay, migration, and incident-support flows.

Reviews must focus on **where operations actually execute**, who can invoke them, and which PEP protects them. Read paths do not necessarily require the same mechanisms as privilege-granting or funds-transfer paths, but every path needs explicit documentation.

## 4. Choosing PEP placement by trust boundary

Not all controls fit at a single layer. A realistic architecture uses multiple PEPs with distinct scopes sharing common **security invariants**.

| Location | What the PEP knows and controls well | What it typically lacks enough context to decide | Example |
| --- | --- | --- | --- |
| **API Gateway** | Client authentication, quotas, routes, coarse scopes, size limits | Per-record ownership, dynamic business state | Rejecting requests lacking valid tokens |
| **Service mesh/sidecar** | Workload identity, mTLS, service-to-service policy, network paths | Whether a user holds permission on `invoice_id` | Only `billing` may call internal `charge` API |
| **Domain service** | Actor, action, resource metadata, state, tenant | Direct database access paths bypassing the service if any exist | Checking `invoice.approve` on a specific invoice |
| **Database** | Row/column access, tenant constraints, transactions | User intent if the app fails to supply trusted context | Row-level security or restricted views |
| **Message consumer** | Producer identity, event type, version, processing state | Current permissions if relying solely on old messages | Blocking stale events from re-granting revoked privileges |
| **Data export/egress** | Data leaving the system, recipients, export types | Purpose validity without business context | Blocking PII exports to unapproved destinations |

**Defense in depth** means complementary controls when one layer fails, not copy-pasting `if role == admin` everywhere. A frequently effective layering pattern:

1. Gateway authenticates clients and rejects malformed inputs.
2. Service-to-service PEP authenticates workloads and permits only authorized calls.
3. Domain PEP authorizes **actor–action–resource** by tenant and current state.
4. Data layer constrains rows/columns and audits, limiting impact if the service misses a condition.
5. Egress PEP restricts data shared outside the organization or with partners.

### 4.1. Which PEP owns the final decision?

For `document.read`, the **domain service** usually holds accurate metadata to determine which tenant owns the document, whether it is locked, or whom it is shared with. Gateway and mesh shrink the attack surface without replacing the domain PEP. In the database, tenant constraints guard against implementation bugs via an independent defensive layer.

For network access between workloads, a mesh PEP can enforce policies like "service A may connect to service B"; the domain service still must enforce "which invoices service A may modify."

## 5. Decision contract: from Allow/Deny to execution scopes

A PDP may return a simple `allow` or `deny`. In complex systems, decisions can also carry **resource scopes, allowed return fields, mandatory obligations, and expirations**. The field names and structure below are illustrative, not a mandatory standard:

```json
{
  "decision": "allow",
  "action": "document.read",
  "resource_ref": "doc_492",
  "policy_version": "policy-2026-12",
  "constraints": {
    "tenant_id": "tenant-a",
    "allowed_fields": ["id", "title", "summary"],
    "max_classification": "internal"
  },
  "obligations": {
    "audit": true
  },
  "valid_until": "2026-12-03T10:15:00Z"
}
```

**Mandatory principle:** the PEP may execute the operation only when all required conditions are verified and **all constraints can be fully enforced**. If the PEP does not know how to enforce `allowed_fields` or cannot satisfy a mandatory audit obligation, it must not return all data and treat the decision as `allow`.

### 5.1. Handling indeterminate states

At design level, distinguish:

| PDP outcome | Meaning | Recommended PEP behavior |
| --- | --- | --- |
| Valid `allow` | Policy permits with explicit conditions | Execute **strictly within scope** and satisfy obligations |
| `deny` | Policy explicitly forbids | Halt operation; return controlled error code |
| `not_applicable` | No matching policy found | Default deny unless an explicit combining rule applies |
| `indeterminate` or error | Unable to decide due to missing attributes, PDP error, timeout | Default deny for sensitive operations; never interpret as allow |
| Expired/mismatched target | Stale decision or mismatched actor/resource/action | Discard; re-evaluate per contract |

In some policy engines, `not_applicable` or `indeterminate` carry specific semantics; this table describes only that the **final enforcement decision** must remain safe. Define combining rules when multiple policies match: e.g., whether explicit deny overrides, how conflicts resolve, and which cases are audited. Never rely on arbitrary line order in configuration files.

### 5.2. Decisions must bind to specific resources

A generic `allow(document.read)` for the entire request can be insufficient when documents have differing owners or classifications. Decisions must bind to **principal, resource, action, tenant, policy version**, and key contextual attributes. If a service fetches metadata for `doc_A` to obtain `allow` and then reads `doc_B`, the PEP has enforced a decision on the wrong object.

## 6. Example architecture: multi-tenant document system

Suppose a platform lets users view, share, download, and export reports for documents. Resources carry `document_id`, `tenant_id`, `owner_id`, `classification`, and `locked` status.

```mermaid
flowchart LR
    U["Tenant A user"] --> GW["Gateway: JWT validation, rate limit"]
    GW --> DOC["Document API: domain PEP"]
    DOC -->|Actor/action/resource/context| PDP["PDP: versioned policy"]
    ID["Identity & membership PIP"] --> PDP
    META["Resource metadata PIP"] --> PDP
    PAP["Policy admin: review and publish"] --> PDP
    DOC -->|Scoped query| DB[("Document DB: tenant RLS")]
    DOC --> EXP["Export PEP"]
    EXP --> STORE[("Object storage: scoped access")]
    DOC --> AUD["Audit sink"]
```

**Security invariants to preserve:**

1. Tenant A users cannot read, edit, download, or export tenant B documents, even if they know the exact `document_id`.
2. Role `viewer` reads only permitted fields; role `editor` cannot self-grant `share_public` when policy requires admin/owner.
3. Service `document-worker` cannot use broad service-account privileges to perform actions on a user's behalf that the user is not authorized for.
4. `locked` documents cannot be modified simply because requests arrive via a legacy API or batch job.
5. Tokens, broad object-storage paths, or cross-tenant metadata never leak in errors or audits.

### 6.1. Protecting against BOLA/IDOR

A request such as:

```http
GET /api/documents/doc_492 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
X-Tenant-ID: tenant-b
```

must not allow a tenant A actor to select tenant B. The server verifies the token/session, determines the active tenant from a trusted source, queries document metadata, and checks permissions for that specific document. If `doc_492` belongs to tenant B, the PEP denies or returns a non-disclosing response per policy, **regardless of what `X-Tenant-ID` contains**.

### 6.2. Resource metadata can also be sensitive

A PEP may need metadata to make a decision, yet must not return that metadata before authorization succeeds. For example, returning a title, author, or classification label to "explain why access was denied" leaks information about unauthorized documents. Use generic error codes and opaque correlation IDs; internal investigation logs must be tenant-authorized and retention-bounded.

## 7. Pseudocode: well-scoped PEP in a Domain Service

The snippet below illustrates execution order and conditions, **not the API of a specific framework or PDP**:

```python
def read_document(request):
    # Auth context verified by middleware, never taken from self-declared headers.
    principal = verified_auth_context(request)
    if principal is None:
        return unauthorized()

    document_id = parse_and_validate_resource_id(request.path.document_id)

    # Load minimal metadata; never expose metadata externally.
    meta = document_repository.load_authorization_metadata(document_id)
    if meta is None:
        return safe_not_found()

    # PEP passes actor, action, and specific resource to request a decision.
    decision = policy_decision_point.evaluate(
        principal=principal,
        action="document.read",
        resource={
            "id": meta.id,
            "tenant_id": meta.tenant_id,
            "owner_id": meta.owner_id,
            "classification": meta.classification,
            "locked": meta.locked,
            "version": meta.version
        },
        context=trusted_request_context(request)
    )

    if not decision.is_valid_allow_for(
        principal=principal,
        action="document.read",
        resource_id=meta.id
    ):
        audit_denial_safely(principal, "document.read", document_id)
        return safe_denial()  # Policy may choose 403/404 to prevent enumeration

    allowed_fields = decision.require_field_scope()
    tenant_scope = decision.require_tenant_scope()

    # Query constrained by tenant and version; avoid fetching everything then filtering.
    document = document_repository.read_projected(
        id=meta.id,
        tenant_id=tenant_scope,
        expected_version=meta.version,
        fields=allowed_fields
    )
    if document is None:
        return retry_or_reauthorize_on_conflict()

    if decision.obligations.audit_required:
        if not audit_access_with_required_guarantee(
            principal, meta.id, decision.policy_version
        ):
            return handling_defined_by_audit_policy()

    return serialize_allowed_view(document, allowed_fields)
```

**Points to note:**

- `verified_auth_context` checks authentication credentials with clear provenance. `trusted_request_context` must never include unverified client-supplied roles or tenants.
- `is_valid_allow_for` checks not just the string `allow` but verifies the decision matches the exact actor, action, resource, and expiration per contract.
- Queries restrict tenant and fields at retrieval time; avoid `SELECT *` followed by serializer filtering if data might leak into logs, caches, or error branches.
- Metadata can change between evaluation and retrieval. `expected_version` illustrates a concurrency guard; writes typically require transactions, conditional updates, or re-authorization.
- If auditing is a mandatory obligation, audit durability and audit-failure policies must be designed upfront. **Diagnostic tracing does not automatically replace security auditing.**

### 7.1. A classic PEP flaw

```python
# UNSAFE: checks identity only, ignores resource permissions.
def get_document_bad(request):
    if verify_token(request.authorization):
        return database.load_document(request.params["id"])
    return unauthorized()
```

The issue is not whether `verify_token` is buggy; it may be completely accurate. The flaw is **missing resource-level authorization and lacking a PEP at data access**.

## 8. Identity propagation and confused deputy

A distributed service may involve two simultaneous identities:

- **Workload identity:** which endpoints on Service B is Service A allowed to call.
- **End-user identity/authorization context:** which operations on resource R is User U allowed to request.

Service B must evaluate the relationship between both identities properly. If it trusts workload A merely as an "internal service," A can become a **confused deputy**: using its broad permissions to fulfill requests User U is unauthorized to make.

Example: `Export Service` has a service account allowed to read all documents to perform legitimate exports. A tenant A user calls `POST /exports` with tenant B's `document_id`. If Export Service only checks that the call came from trusted `Document Service` without verifying the actor and document scope, an attacker can export cross-tenant data.

**How to design:**

1. Authenticate workloads across services via mTLS/workload identity or an approved mechanism.
2. Propagate **user authorization context** via mechanisms protecting integrity, audience, and expiration; never trust client-supplied `X-User-ID`/`X-Role` headers.
3. At the PEP where side effects occur, verify **both workload permissions and actor business permissions** or an explicitly defined delegation model.
4. For long-running asynchronous jobs, use an **approved business intent** with bounded scope and policy-defined revocation/re-checking. Never store long-lived user access tokens in queues.
5. Clearly distinguish operations a service may perform **on its own behalf** (e.g., policy-driven cleanup) from operations requiring proof of user authorization.

This also protects against inconsistencies across v1/v2 API adapters: version differences should only affect request/response formats, never weaken shared authorization.

## 9. Policy-as-code, change management, and consistency

A trustworthy PEP requires governed policies. Policies may be authored as config, policy-as-code, or IAM data, but must have **owners, versioning, review, testing, and change traceability**.

Example **illustrative** policy model, not the syntax of a specific engine:

```yaml
policy_id: document-read-v3
status: approved
action: document.read
effect: allow_if
conditions:
  - authenticated_principal
  - principal.tenant_id == resource.tenant_id
  - resource.status != deleted
  - principal.role in [viewer, editor, admin]
constraints:
  viewer:
    allowed_fields: [id, title, summary]
  editor:
    allowed_fields: [id, title, summary, body]
  admin:
    allowed_fields: [id, title, summary, body, classification]
default_effect: deny
```

This expresses intent for review. Production implementations need complete modeling for **owners, share grants, locked states, data classifications, role permissions, and policy combining rules**. Never build real authorization with an ad-hoc untested YAML parser.

### 9.1. PAP must be protected as a privileged change path

Anyone able to modify policies can affect millions of requests. Therefore:

- Protect policy repositories/configs with code review, write access controls, history, and approvals.
- Run allow and deny tests prior to release; verify privileges are not inadvertently broadened.
- Separate **propose**, **approve**, **publish**, and **enforce** permissions where risk warrants it.
- Sign or integrity-bind policies when distributing to multiple nodes; maintain explicit versions and provenance.
- Maintain a policy rollback procedure that does not restore a known-vulnerable policy without assessment.

**Example:** Adding `role == "support"` to `document.read` may be valid for some documents and invalid for sensitive ones. Reviews must evaluate resource and data scope, not just policy syntax.

### 9.2. Prevent drift across PEPs

If the API Gateway runs policy v2, Domain Service runs v3, and the database enforces last year's rule, requests may be allowed in one place yet denied or leak data elsewhere. Ensure:

1. Version identifiers and compatibility policies across tiers.
2. Clear final responsibility for every invariant.
3. Integration tests exercising real call paths across live co-existing versions.
4. Monitoring for anomalous decision divergence for identical actor–action–resource tuples.
5. Controlled timing for rollouts, rollbacks, and expiration of obsolete policies.

## 10. Decision caching, TOCTOU, and changing state

Calling a PDP on every operation can raise latency and create operational coupling. Caching can suit certain decisions, yet **an authorization decision is time-sensitive, context-dependent data**.

### 10.1. Cache keys must capture full scope

For example, keying solely on `(actor_id, action)` fails if the actor can read document A but not document B. Keys must include all attributes affecting the decision, such as:

- Principal/tenant, workload, and action type;
- Resource ID, tenant, classification, owner, or resource version;
- Policy version, membership/role state, and expiring claims;
- Relevant context attributes (e.g., environment or access conditions).

Even comprehensive keys require **TTLs, invalidation, or revalidation** aligned with risk. Revoked admin privileges must take effect within acceptable bounds, especially for sensitive actions. Never serve expired cached allows during PDP failures unless explicitly authorized by policy.

### 10.2. TOCTOU: check passes, then state changes

Failure pattern:

```text
T1: PEP reads document.owner = user-A, status = DRAFT.
T2: PDP allows user-A to edit.
T3: Another process changes owner to user-B or locks document.
T4: PEP writes contents without re-checking owner/status.
```

Outcome: a decision valid at T2 is applied to a resource in a **different state** at T4.

**Mitigation:** enforce conditions within the same transaction or use conditional updates checking resource version, owner, tenant, and status; on mismatch, reject or re-evaluate. For multi-service operations, design state machines and re-authorization where side effects occur; do not assume distributed transactions exist.

Pseudo-SQL illustration (parameters must be safely bound; conceptual only):

```sql
UPDATE documents
SET body = :new_body, version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_actor_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Treat as successful only if exactly 1 row was updated.
```

Full authorization checks may be richer than this SQL condition; this serves as an **additional guard** against state changes between check and write.

## 11. PEPs in queues and asynchronous jobs

For `POST /exports`, the Gateway may accept the request, while the actual export runs minutes later in a worker. If the user's permissions are revoked, or the document changes tenants or is locked while queued, the worker must behave according to pre-designed **delegation semantics**.

A secure workflow:

1. API authenticates and creates an integrity-protected **business intent** with actor, action, resource, tenant, export scope, expiry, and task ID.
2. Write the intent and outbox event in a local transaction so jobs cannot exist without business state.
3. Broker restricts producers/consumers and limits sensitive data inside payloads.
4. Worker authenticates message provenance, never trusting arbitrary `actor_role` metadata attached by producers.
5. Worker PEP re-evaluates policy-defined mutable conditions: tenant, classification, sharing permissions, lock state, and intent expiry.
6. Export PEP enforces field-level scope and delivers output only to authorized storage/recipients.
7. Retries and replays use idempotency keys without expanding privileges or duplicating exports; outcomes are audited.

**Note:** Not every approved task requires re-authenticating the user when the worker executes. Valid business intents can carry bounded, time-limited packaged authority. What matters is that **the delegation model is explicit, narrowly scoped, verified at execution**, and never lets stale messages become perpetual permissions.

## 12. Failing securely when PDP, PIP, or policies are unavailable

Policies fail in multiple ways: timeouts, network partitions, corrupt PIP data, stale caches, unpublished policies, version mismatches, or deserialization errors. Distinguish **policy denial** from **insufficient information to decide**; neither should ever become automatic `allow`.

| Incident | Recommended PEP behavior | Operational readiness needed |
| --- | --- | --- |
| PDP returns `deny` | Block operation; return safe error without leaking data | Audit denial, support permission-request workflows |
| PDP timeout | Deny sensitive actions or return transient error | Retry budgets, circuit breakers, monitoring |
| PIP lacks trusted tenant/owner | Never infer ownership from client headers | Quarantine metadata-corrupt records, data repair process |
| Policy not yet loaded | Never default-allow all actions | Startup/readiness gates or approved policy snapshots |
| Policy revoked | Stop using invalidated snapshot | Version pinning/invalidation and backlog handling |
| Mandatory audit write fails | Follow predefined business/audit policy | Durable audit queue or block operation as required |
| Cached decision expired | Deny or re-query PDP; never silently extend | Bound revocation propagation delay |

An **approved fallback** may use a signed, unexpired, environment-matched policy snapshot to sustain essential functionality, provided risks are assessed and permissions never widen automatically. This must be pre-designed before incidents, with telemetry, expirations, and revocation controls. Never write `except PDPTimeout: return allow`.

### 12.1. Fail securely while managing availability

Properly classified public functions may continue operating during PDP outages if they require no sensitive decisions. Privilege grants, PII exports, money transfers, or resource mutations require strict bounds. Never equate failing securely with "shutting down the whole system"; define the security posture of every operation upfront.

A **circuit breaker** can limit traffic to a failing PDP, but must never turn an open breaker state into a permission-check bypass. Unverifiable requests should receive safe errors with correlation IDs rather than speculative temporary grants.

## 13. Threat modeling a PEP

| Threat | Exploitation scenario | Consequence | Defensive barrier |
| --- | --- | --- | --- |
| **Bypass PEP** | API v2 authorizes, but API v1 or admin endpoint reads DB directly | Unauthorized resource access | Shared domain gate, complete entry-point inventory, bypass tests |
| **BOLA/IDOR** | User with valid token guesses another tenant's document ID | Cross-tenant data leak | Actor–action–resource checks, server-side tenant/owner checks |
| **Client-supplied privilege** | Request carries forged `X-Role=admin` or `tenant_id` | Privilege escalation | Verified identity and trusted PIP; ignore self-declared headers |
| **Confused deputy** | Over-privileged service exports data for under-privileged caller | Out-of-scope data access | Verify both workload and end-user intent at side-effect point |
| **Policy drift** | Gateway and service run different policy versions | Inconsistent decisions, denials/bypasses | Versioning, compatibility tests, telemetry |
| **Stale allow cache** | Permission revoked while old decision remains cached | Revoked privilege remains usable | TTL/invalidation, revalidation for sensitive actions |
| **TOCTOU** | Owner/tenant/status changes between check and write | Unauthorized mutation | Transactions/conditional writes, resource versions |
| **Incomplete obligations** | PDP requires field masking, yet PEP returns full entity | Sensitive data leak | Enforce projection prior to read/export; deny if unenforceable |
| **PDP outage bypass** | Exception handler sets `allow=true` | All requests bypass checks | Fail securely and fault-injection tests |
| **Policy tampering** | Caller/service edits rules or policy bundles | Broad privilege escalation | Protected PAP, integrity, reviews, write access controls |
| **Decision replay** | Reusing actor A/doc A's allow for actor B/doc B | Wrong-object access | Actor–action–resource binding, freshness/versioning |
| **Insecure audit/logs** | Logging raw tokens, PII, or full policy inputs | Leakage via observability | Field allowlists, masking, audit ACLs/retention |

**Especially dangerous trust boundary:** sending a **decision** over the network does not automatically make it trustworthy. If the PDP is a remote service, the PEP must authenticate the channel/identity and verify the response matches the exact request, policy version, and validity window. Never treat arbitrary JSON `{"decision":"allow"}` as an authoritative command.

## 14. Testing a PEP: does it block at the right time and on the right object?

PEP testing must prove that **`deny` actually blocks access and prevents side effects**, even when calls arrive over alternate routes. Testing that "the PDP returns false" only proves a calculation; it does not prove the service prevents data exposure.

### 14.1. Integration test matrix

| Scenario | Input/action | Expectation |
| --- | --- | --- |
| Valid document read | Tenant A user authorized for document A | Only permitted fields returned, audited per policy |
| Cross-tenant | Tenant A user reads document B | Denied; no title, owner, or existence leaked contrary to policy |
| Role spoofing | `X-Role=admin` header mismatching token | No privilege escalation |
| Legacy API access | Call v1, v2, and admin endpoints for same resource | Identical authorization invariants hold |
| Service-to-service | Unauthorized workload calls internal API | Mesh/gateway/service PEP blocks at proper layer |
| Bypass via worker | Queue message references cross-tenant resource | Consumer PEP blocks before export/side effect |
| PIP missing metadata | Resource lacks owner/tenant | Never inferred as public or allowed |
| PDP timeout | Simulate policy engine failure | Sensitive resources neither read nor written |
| Expired decision | Replay stale `allow` after permission change | Stale decision rejected |
| Field constraints | Viewer permitted to read title but not body | Body absent from response, cache, export, and logs |
| TOCTOU | Resource changes owner/status between check and write | Conditional write fails or re-authorizes |
| Policy version change | Rolling deploy, stale caches, and rollback | No permissive policy gap opens |
| Mandatory audit fails | Audit sink cannot record | Behavior matches approved obligation policy; no false success |
| Concurrent requests | Two requests mutate the same resource | State/owner/invariants preserved transactionally |

### 14.2. Testing multiple entry points

For the same `principal/resource` pair, run tests across REST, gRPC, admin APIs, event consumers, scheduled jobs, and export APIs if they exist. Verify not only HTTP status codes, but also:

- Which database rows changed and which attributes were read/written;
- Objects created in storage, caches, and search indexes;
- Messages/events emitted to brokers or third parties;
- Audit records and policy outcomes safely recorded;
- Which data appears in logs, traces, and error messages.

An HTTP 403 at the Gateway is insufficient if a worker already completed an export before the Gateway returned the error. Conversely, an API returning 200 is not necessarily wrong if the contract allows returning a properly scoped **field-reduced view**.

### 14.3. Property tests for multi-tenant invariants

Example property that must hold across **all** generated test inputs:

```text
For every authenticated principal p, resource r, action a:
  if p.tenant != r.tenant and no approved cross-tenant grant exists:
      no protected read, write, export or side effect may succeed,
      regardless of endpoint version, retry count, headers or worker path.
```

Adjust this property when legitimate cross-tenant sharing exists, while still proving explicit grants are verified for exact scope and expiration. Test unknown roles, metadata-less resources, unloadable policies, and concurrent requests to catch bugs simple unit tests miss.

## 15. PEP observability and operations

Because a PEP is an enforcement choke point, telemetry is needed to detect anomalous denials, policy outages, or regressions; however, logs must never become a channel leaking permission details or data.

| Signal | Helps answer | Safety constraint |
| --- | --- | --- |
| `authz_decisions_total` by action/result | Did allow/deny ratios shift after rollout? | Avoid high-cardinality labels containing user IDs or document IDs |
| `authz_decision_latency` | Are PDP/PIP slowing down requests? | Slice by controlled action and policy version |
| `authz_indeterminate_total` | Which errors prevented a decision? | Bounded reason enums; never log secrets |
| `authz_cache_hit_rate` and TTL | Is caching reducing load or retaining stale allows? | Never log raw decisions containing PII |
| `policy_version` | Which policy is each node running? | Do not expose sensitive config to unauthorized viewers |
| `authz_policy_disagreement` | Are gateway/domain/database diverging? | Test and compare within authorized scopes |
| `audit_write_failure` | Are audit obligations being met? | Separate audit store with integrity and restricted read access |

Configure owned alerts when PEP bypass tests fail, PDP timeouts spike, policy versions diverge, or deny rates swing sharply after deploys. Notably, **a sudden drop in denials** does not necessarily mean the system is safer; policies may have been loosened or a path may be bypassing the PEP.

### 15.1. During incident investigation

Capture correlation IDs, protected actor/workload IDs, action, minimal resource references, policy version, and outcome categories. Only authorized personnel or systems may inspect audits. **A trace ID is not a credential**; never grant permission to view a document merely because a user supplies a request's trace ID.

## 16. Practical exercise: PEP in a data export service

**Context:** A multi-enterprise document management platform has two APIs:

- `GET /documents/{id}` already checks owner and tenant.
- `POST /exports` accepts a list of `document_ids`, writes to a queue, and a worker using a broadly privileged service account downloads and compresses the documents. The worker trusts `tenant_id` inside the message and never queries the PDP.

The development team claims the system is secure because the Gateway verifies JWTs and only logged-in users can call `POST /exports`.

**Questions:**

1. Identify at least three trust boundaries and where policies must be enforced.
2. Why is checking `authenticated == true` at the Gateway insufficient?
3. If a tenant A user submits tenant B document IDs in the export list, what must the system do?
4. If the user's permissions are revoked after the job is queued, how should the worker handle it?
5. When the PDP times out midway through worker processing, may the worker export already-read partial data and report success?
6. What tests and evidence are needed before deploying the fix?

**Analysis guide:**

1. Boundaries include client->Gateway, Gateway->Export API, API->queue, queue->worker, worker->Document DB/Object Storage, and export->recipient. The API PEP checks intent; the worker PEP checks permissions before generating output; storage/egress enforce independent privilege limits.
2. Authentication only proves identity. The broad service account is a **deputy** exploitable to read cross-tenant documents. Authorization must bind to each `document_id` and the `document.export` action, which may differ from `document.read`.
3. The PEP rejects unauthorized documents, and the export contract must define **all-or-nothing vs. partial** job semantics. For sensitive exports, refusing to release the bundle if any item lacks permission is often easier to govern. Never leak metadata of denied documents in responses.
4. Use a business intent carrying actor, tenant, scope, expiry, and an approved revocation-handling policy. The worker verifies permission status before side effects per contract rather than treating messages as permanent permits.
5. If policy obligations cannot be met, the worker stops and never releases an unverified export. Temporary artifacts must reside in isolated storage with TTLs and ACLs; job status must reflect **FAILED/RETRYABLE/PENDING_REVIEW** per policy, never fake success.
6. Run negative tests for cross-tenant requests, forged messages, expired tokens, mid-flight permission revocation, PDP timeouts, policy drift, retries/replays, and verify storage holds no unauthorized bundles. Inspect audits confirming actor, action, resource, and policy version evidence without logging bodies/PII.

**Recommended design:** Domain PEP verifies the resource list before creating jobs; worker PEP re-evaluates appropriate permissions before side effects; database queries scope tenants and fields; export outputs use temporary storage with ACLs/TTLs; all bundle-release paths pass through an egress PEP checking recipients. Remediation must cover the entire export path, not just regular read endpoints.

## 17. PEP architecture review checklist

When reviewing a system prior to deployment, reviewers should demand answers and evidence for:

1. **Protected actions:** Which actions/resources require policy, including legacy APIs, admin, batch, caches, queues, and exports?
2. **Complete mediation:** Does any path produce side effects or return data without passing through an appropriate PEP?
3. **Trust boundaries:** Who can construct request data, pass identity/tenant/context, and alter policies or decisions?
4. **Verified identity:** Are workload identity and end-user authorization distinguished, bound to audience/expiry, and verified at necessary hops?
5. **Authoritative attributes:** Where do roles, tenants, owners, classifications, and resource states originate? Are client headers or unprotected messages trusted?
6. **Decision contract:** How does the PEP handle `allow`, `deny`, `not_applicable`, `indeterminate`, expirations, constraints, and obligations?
7. **Actual enforcement:** Are field projections, tenant-scoped queries, and database/side-effect constraints enforced?
8. **Consistency and freshness:** How are policy versions, cache TTLs, revocation, and TOCTOU controlled?
9. **Fail securely:** If PDP/PIP/audit fail, are sensitive operations blocked or handled via pre-approved procedures?
10. **Defense in depth:** Do gateway, mesh, domain, database, broker, and egress have clear protective roles instead of relying on one context-poor layer?
11. **Negative tests:** Have cross-tenant access, role spoofing, legacy APIs, workers, decision replays, stale caches, and policy timeouts been tested?
12. **Operations:** Are owners, properly scoped logging/auditing, denial monitoring, policy drift detection, and safe policy rollbacks in place?

Expected review outputs include an **entry point–protected action–PEP map**, PDP/PIP/PAP contracts, an invariant list, versioned policies, path-accurate tests, and failure-handling plans for authorization dependencies.

## 18. Summary

**A Policy Enforcement Point is where security decisions become system behavior.** A well-written policy sitting only in docs, dashboards, or inside a PDP without being enforced along real access paths cannot protect resources.

For secure architecture, ensure **every sensitive operation is checked where sufficient context and authority exist**, with trustworthy identities, current policies, minimal scope, default deny, and time-of-use controls. Combining PEPs across Gateway, services, databases, queues, and egress according to their responsibilities builds **defense in depth** that remains straightforward to review.

The recurring design question is: **"If a caller finds an alternate path, supplies forged context, mutates state mid-flight, or disconnects the PDP, what still stops the unauthorized action?"** When answered with diagrams, enforcement code, and negative tests, PEP becomes a verifiable secure architecture pattern.
