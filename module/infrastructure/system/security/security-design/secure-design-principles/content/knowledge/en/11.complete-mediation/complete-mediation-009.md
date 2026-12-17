# Designing Policy Enforcement Points

> **Chapter:** Complete mediation  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Designing access policy enforcement points (Policy Enforcement Points — PEPs) under the **complete mediation** principle: every access to a protected resource must undergo an appropriate control mechanism. This lesson applies least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, and reducing the attack surface during pre-deployment architecture reviews.

## 1. From One Login to Controlling Every Access

Consider a records management app with `GET /records/{id}`. A user logs in successfully, the gateway verifies the token, and forwards the request to the records service. If the service checks only “logged in” and returns the record by ID, the user can probe someone else's IDs. The initial authentication step worked properly, yet **permission to view each record** was never checked.

The **complete mediation** principle requires that every time a subject wants to access a protected object, it must be controlled according to active policy. “Every time” here refers to **every security-relevant access action**—read, write, delete, export, share, decrypt, invoke sensitive operations—not that every network byte must trigger a synchronous call to an authorization service. A verified decision may be reused **only when** its scope, context, lifetime, and validity conditions are guaranteed.

A **Policy Enforcement Point (PEP)** is the component capable of **blocking or permitting an actual action** after applying a trusted policy decision. A properly placed PEP forces all relevant access paths through controls; a PEP sitting only on the “happy path” while bypassed by workers, internal APIs, or direct download URLs fails that role.

Example: logging in through a gateway may verify **identity**; when a user requests to view `record-42`, the PEP must check `record.read` permission for that exact resource, tenant, and context. When the user later wants to delete the record, the prior `record.read` decision does not mean `record.delete` is allowed too.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish PEP, PDP, PIP, policy administration, and their corresponding trust boundaries.
2. Select policy enforcement locations for APIs, data operations, async workers, object storage, admin paths, and external integrations.
3. Design decision contracts covering subject, action, resource, context, version, and failure states.
4. Identify bypass paths, overly broad privileges, stale permission caches, and **time-of-check/time-of-use** (TOCTOU) risks.
5. Verify complete mediation using layer-bypass scenarios, permission changes, wrong tenants, timeouts, retries, and actual resource state inspection.

## 2. Where the PEP Sits in Authorization Architecture

Authorization spans distinct responsibilities; separating them keeps architectures simple and verifiable:

| Component | Responsibility | Example |
|---|---|---|
| **Policy Enforcement Point (PEP)** | Receives action requests, verifies needed conditions, and **blocks the action** if valid permission is missing | Middleware guarding operations at API, data access layer, storage gateway |
| **Policy Decision Point (PDP)** | Evaluates policies and outputs outcomes matching subject, action, object, context | Authorization decision service or in-process policy library |
| **Policy Information Point (PIP)** | Supplies trusted attributes for decisions | Membership store, resource ownership, data classification, contract status |
| **Policy Administration Point (PAP)** | Manages policy lifecycle and changes | Approval workflows, version storage, policy distribution |
| **Identity provider / authentication** | Proves caller identity or session per authentication mechanism | IdP, token issuer, workload identity |

This is a separation of **logical responsibilities**. In a simple application, PEP and PDP may live inside the same process; in large systems, multiple PEPs may call one PDP or evaluate distributed policies locally. There is no rule requiring a dedicated server per component type.

```mermaid
flowchart LR
    U["Subject requesting action"] --> PEP["PEP: where action is blocked"]
    PEP -->|"Subject, action, resource, context"| PDP["PDP: policy decision"]
    PIP["PIP: authoritative attributes"] --> PDP
    PAP["PAP: policy version"] --> PDP
    PDP -->|"Valid ALLOW or DENY/UNKNOWN/ERROR"| PEP
    PEP -->|"Only when conditions met"| DATA["Resource operation"]
    PEP -->|"Conditions unmet"| STOP["Do not execute action"]
```

**Key insight:** the PDP may return `ALLOW`, yet if another API executes the operation without passing through the PEP, the policy has no effect on that path. Conversely, a PEP can block all requests when the PDP fails to respond, yet must emit accurate operational signals so infrastructure outages are not confused with `DENY` decisions.

### 2.1. PEP Is Not Synonymous with Gateway

Gateways are useful for checking edge conditions at the Internet boundary: identity, certificates, tokens, rate limits, or route policies. However, a gateway may not know which **specific record** a user may view, whether permissions changed after token issuance, or which tenant a record belongs to.

If placing a PEP solely at the gateway, the system must prove the gateway holds **sufficient trusted facts** and **all read/write paths traverse it**. Otherwise, place PEPs where business operations are understood and controlled—such as Document API; DB or storage constraints can supplement as defense in depth.

## 3. Modeling a Verifiable Access Decision

A PEP should express requests along at least four axes:

| Axis | Question | Example |
|---|---|---|
| **Subject** | Which user or workload is requesting? | `user-17`, `invoice-worker` |
| **Action** | What is the specific protected operation? | `document.read`, `document.share`, `payment.refund` |
| **Resource** | Which resource is affected? | `document-42` belonging to `tenant-B` |
| **Context** | Which conditions influence the decision? | Current permission groups, owner, tenant, document state, time, session |

Some policies also depend on quotas, information classification, authentication method, trusted location, subject–resource relationship, or prior approvals. Therefore, never use an `isAuthenticated=true` flag to substitute for the full decision.

Pseudocode expressing request and result:

```text
AuthorizationRequest:
  subject: verified_user_identity
  action: "document.read"
  resource: trusted_document_metadata(document_id)
  context: verified_tenant_and_request_context

AuthorizationResult:
  decision: ALLOW | DENY | UNKNOWN | ERROR
  policy_version: identifier
  scope: bound_subject_action_resource_context
  valid_until: bounded_time_if_applicable
```

These fields are a **conceptual contract**, not a fixed JSON standard. An `ALLOW` result applies only under the conditions the PDP evaluated; never assume permission on document A works for document B or read permission allows deletion.

### 3.1. Distinguish Policy Results from Technical Errors

- `ALLOW`: Valid evidence permits the operation within the evaluated scope.
- `DENY`: Active policy denies the operation.
- `UNKNOWN`: Missing mandatory facts or unable to determine the right decision.
- `ERROR`: Unable to evaluate due to implementation, dependency, communication, or malformed-data failure.

For protected resources, **only a valid `ALLOW` opens execution**. `DENY`, `UNKNOWN`, `ERROR`, timeouts, responses missing fields, or unverified origins must never turn into `ALLOW`. Whether the API returns HTTP `403` or a temporary error code depends on API contracts and disclosure-minimization requirements; internal logs must distinguish the root causes.

## 4. Choosing PEP Placement: Close to Action Yet Covering Every Path

An effective PEP has two traits:

1. **Authority and ability to block the actual action**: not merely checking in the UI.
2. **Covers all access paths** for that action: public, internal, background tasks, direct store access, bulk operations, and admin paths where applicable.

| Location | Well suited to control | Limitations |
|---|---|---|
| **API gateway / ingress** | Edge auth, routes, load limits, verified origins/channels | Often lacks per-record permission context; workers and internal calls can bypass |
| **Application/API service** | Per-object, action, and business-state permissions | Must ensure all relevant endpoints/handlers invoke checks; struggles to cover direct DB access outside API |
| **Service mesh/sidecar** | Service-to-service identity, certain connection/route policies | Does not automatically know per-record user rights without trusted context |
| **Data-access layer / DB** | Restricting tables, rows, columns, tenants, or operations via DB privileges | Broad DB roles, owner bypasses, or multiple query paths can weaken effectiveness |
| **Object storage policy / storage gateway** | Blocking direct object reads/writes; bucket policies, credentials, download paths | A service permitted to read all objects can still abuse within that privilege |
| **Job consumer / worker** | Async tasks where state and permissions can change post-enqueue | Must verify job origin, re-check needed context, handle retries and idempotency |
| **Admin / control-plane API** | Changing permissions, configs, policies, secrets, and system controls | Needs admin identity control, SoD, JIT, and break-glass paths |

**No single physical PEP fits every situation.** Complete mediation is a property of the **set of access paths**: every protected action must traverse at least one point enforcing the right policy. Defense in depth can add multiple PEPs when they block distinct failure modes. What to avoid is vague responsibility sharing: “another service surely checked it.”

### 4.1. Document Access Path Coverage Diagram

```mermaid
flowchart TD
    USER["Browser / user"] --> GW["Gateway: identity, rate limit"]
    GW --> API["Document API: object-level PEP"]
    JOB["Internal worker"] --> WPEP["Worker PEP: verify job and permissions"]
    ADMIN["Admin tool"] --> APEP["Admin PEP: role, scope, audit"]
    API --> ACCESS["Data-access guard"]
    WPEP --> ACCESS
    APEP --> ACCESS
    ACCESS --> DB[("Metadata DB, least privilege")]
    ACCESS --> STORE["Private object storage"]
    USER -. "Must not download directly unchecked" .-> STORE
```

The diagram illustrates **entry paths**; real systems may also have CDNs, signed links, partner gateways, backup jobs, or infrastructure admin privileges. If a resource is reachable from a path outside the diagram, define controls on that path rather than dismissing it as a minor exception.

## 5. Case Study: Multi-Tenant Document API

Suppose a tenant A user holds a valid token and calls `GET /documents/d42`, where `d42` belongs to tenant B. A token-checking gateway may let the request through; Document API's **object-level PEP** must deny returning contents when specific permission is absent.

### 5.1. Safe Read Flow at the Architecture Level

1. **Authenticate identity**: verify token or session from trusted origin, unexpired, matching audience; never trust client-sent `X-User-Id` or `X-Tenant-Id`.
2. **Resolve resource**: fetch metadata from an authoritative source and verify ID, tenant, state, and attributes needed for decisions.
3. **Evaluate permission**: check `document.read` on the exact document with verified subject and context.
4. **PEP enforcement**: only a still-valid `ALLOW` proceeds to the read operation.
5. **Data-layer constraints**: apply tenant/permission predicates and matching DB roles; keep storage private and allow services to read only required objects.
6. **Observability and response**: log needed events while avoiding leaking content and secrets in logs or API errors.

```text
function getDocument(request):
    identity = authenticateWithTrustedEvidence(request)
    if identity is not VERIFIED:
        return REJECT_WITHOUT_CONTENT

    resource = loadTrustedMetadata(request.documentId)
    if resource is not VERIFIED:
        return REJECT_WITHOUT_CONTENT

    decision = authorize(
        subject=identity,
        action="document.read",
        resource=resource,
        context=verifiedContext(request)
    )
    if decision is not VALID_ALLOW_FOR_THIS_REQUEST:
        recordSecurityOutcome(decision)
        return REJECT_WITHOUT_CONTENT

    return readWithDataGuards(resource, identity)
```

**Do not check `tenant_id` alone**: within the same tenant there may still be private records, unpublished documents, or member-specific permissions. Conditions and states must fit the system's true permission model.

### 5.2. Read Permission Differs from Download, Edit, Share, and Delete

| Action | Required decision | Flaw if `ALLOW` is reused too broadly |
|---|---|---|
| View metadata | `document.metadata.read` or equivalent | User allowed only to view titles receives full contents |
| Read content | `document.read` | User with metadata permission downloads entire file |
| Update | `document.update` plus version/state predicates | Read permission treated as edit permission |
| Share | `document.share` with explicit recipients and scope | Anyone able to view can also grant access to others |
| Delete | `document.delete` plus business conditions | Routine edit permission used for permanent deletion |
| Bulk export | `document.export` or matching dataset permission | Single `ALLOW` on one document used to export all |

The PEP must bind decisions to the **actual action**. Even a `GET` API can trigger side effects (e.g., generating an export report), so never infer permissions solely from HTTP method. Conversely, avoid redundant identical PDP calls when valid permission proof already covers the exact operation and usage time.

## 6. Complete Mediation with Data, Queries, and DB Privileges

Application PEPs protect business workflows, yet if a job or operator can connect to the DB directly, they can bypass API checks. Systems must inventory data access paths and apply **least privilege** at the data layer.

Example query filtering only by ID:

```sql
-- Illustrates query lacking tenant-permission predicates:
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id;
```

A query with additional predicates:

```sql
-- tenant_id must come from server-verified context.
SELECT id, tenant_id, object_key
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

Tenant predicates are an **additional protection layer**, not full business authorization. A tenant A member does not necessarily have permission to read every document in A. Moreover, if a process can execute arbitrary queries with a DB role reading all tables, code bugs or SQL injection can still yield broad access.

### 6.1. Using Row-Level Security (RLS)

RLS can push certain row-level access invariants down to the DBMS, reducing risk if a handler omits a filter. However, verify:

- Does the effective role have RLS bypass privileges, owner privileges, or any bypass mechanism?
- Does the tenant/context value used by policies come from a trusted source, or just a session variable the process can arbitrarily set?
- Do policies govern both **reads** and **writes** (row selection predicates and new-row predicates) as needed?
- Do views, functions, `SECURITY DEFINER`, and connection pools alter policy enforcement?
- Is the threat scope accidental filter omission, SQL injection, or **full process compromise**? A policy using a variable chosen by the process itself may not stop the last case.

**Do not equate adding RLS with automatic complete mediation.** If access paths exist via owner/superuser accounts or data copies exempt from RLS, those paths must be controlled independently.

## 7. Hard Problem: Asynchrony, Queues, and Revoked Permissions

A user requests a report export at 09:00. The API verifies `report.export`, creates a job, and puts it onto a queue. The worker runs at 09:30. Meanwhile, the user's permission may have been revoked or the report moved to a higher sensitivity classification.

If the worker unconditionally trusts an `authorized=true` flag attached at enqueue time, complete mediation can break at **task execution time**.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Report API PEP
    participant Q as Queue
    participant W as Worker PEP
    participant PDP as PDP/permission source
    participant S as Private Result Store
    U->>API: Request report.export
    API->>PDP: Check job creation permission
    PDP-->>API: Valid ALLOW
    API->>Q: Job ID + subject + scope + resource
    Note over U,W: Permissions may change while job waits
    Q->>W: Deliver job
    W->>PDP: Check current execution conditions
    alt Permission still valid
        PDP-->>W: ALLOW
        W->>S: Write private result
    else DENY or UNKNOWN/ERROR
        PDP-->>W: No valid ALLOW
        W-->>Q: Halt/wait/handle error per policy
    end
```

### 7.1. Designing Jobs Without Turning Them into Standing Privileges

- Messages carry **task reference, object, subject, action type, and scope conditions**, never broad privilege tokens or full sensitive payloads by default.
- Workers verify **job origin and integrity**, protecting against forged jobs, altered `tenant_id`, replays, and duplicate execution.
- Specify permissions required **at creation**, **at execution**, and **at result retrieval**. Those moments may need distinct policies.
- When permissions are revoked mid-flight, have plans to halt tasks, delete outputs, or deny download paths per defined business requirements.
- Workers use dedicated workload identities with restricted DB/storage privileges; service identity never replaces requester permission.
- When authorization fails, place jobs in appropriate `PENDING/ERROR` states; never auto-publish outputs just to drain the queue.

Some systems design **pre-authorized, time-bounded, scope-bound execution privileges**, allowing workers to finish approved tasks even after a user's browser session ends. That can be valid when **matching business policy**, provided scope, revocation capability, output recipients, and permission-change handling are documented explicitly. Never infer such authority merely because a job was once enqueued.

## 8. Signed URLs, CDNs, and Post-PEP Capabilities

An API PEP checks file download permission and issues a time-limited signed URL. The browser then downloads directly from a CDN or object storage, **no longer going through the API**. Does this violate complete mediation?

This depends on **capability** design: a signed URL or access token is **proof of granted permission within a defined scope**, verified by the content server upon access. It can be a valid enforcement mechanism if security conditions satisfy requirements:

| Aspect | What must be designed |
|---|---|
| **Issuer** | Issue URL/token only after an `ALLOW` decision for the exact subject, action, and resource |
| **Scope** | Bind object, operation type, HTTP method, and recipient if supported by the mechanism |
| **Lifetime** | Short enough for the risk; never create infinite-lived links |
| **Leakage protection** | Keep out of logs, analytics, error messages, or untrusted channels; treat bearer URLs like credentials |
| **Integrity** | Storage/CDN verifies signature, time, path/method, and relevant conditions |
| **Revocation** | Have solutions when permissions change: expiration, key rotation, object/path changes, or other evaluated policies |
| **Unintended sharing** | Define whether links may be forwarded; never assume URLs automatically bind to one recipient |

**Critical limitation:** an unexpired signed URL may remain usable after user permissions are revoked if the system lacks an earlier blocking mechanism. If business rules mandate **immediate revocation**, long-lived self-contained URLs are unsuitable without online re-checks or additional invalidation mechanisms.

Using hard-to-guess URLs without signatures, lifetimes, issuance conditions, and access limits **is not** a complete PEP. Conversely, forcing every downloaded byte through the API can increase latency and cost without matching security gain if capabilities are engineered to the right risk level.

## 9. Permissions Changing Between Check and Use: TOCTOU

**Time-of-check/time-of-use (TOCTOU)** occurs when conditions checked at `t1` change before the action executes at `t2`.

Example:

1. API checks `document-42` belongs to tenant A and the user may edit it.
2. Another process transitions the document to locked state or changes ownership.
3. API still updates the document based on the old check result.

Solutions depend on required consistency:

- Combine condition checks and mutations in **one constrained DB operation**, e.g., `UPDATE ... WHERE id = ... AND tenant_id = ... AND state = ...`, then check actual affected row count.
- Use transactions with appropriate isolation levels, row locks, or version/optimistic concurrency checks as needed.
- Enforce data or policy constraints at the layer actually performing mutations; never check externally and apply stale outcomes.
- For calls to external systems, define preconditions and handle state changes between steps; may require idempotency, re-verification, or compensation workflows.
- For long-running tasks/streaming, define permission re-evaluation intervals or session invalidation per revocation requirements and risk.

Illustrative SQL example:

```sql
-- Tenant, subject, and business predicates must be built
-- from trusted sources and verified against policy.
UPDATE documents
SET status = :new_status,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND status = :expected_status
  AND version = :expected_version;
```

If affected rows equal 0, never report “update succeeded.” The query is only part of consistency control, **not self-proving** that the user may change state; authorization decisions must still be enforced under business rules.

### 9.1. Batch and Streaming

If an API receives 1,000 IDs for bulk export, a decision on the first ID cannot apply to all. Permissions must be resolved for **each object** or a clearly scoped/conditioned permission set, with explicit handling when part of the set is denied.

For long-lived connections or continuous data streams, **no universal rule forces querying the PDP per byte or packet**. Design check checkpoints based on risk, permission/session lifetimes, data mutability, and revocation requirements. A PEP checking only at connection open while allowing unbounded streaming of sensitive data post-revocation may violate policy.

## 10. Fail Secure at the PEP When Permission or Data Sources Fail

At enforcement boundaries, **indeterminate** situations must never be treated as **permitted**. At the same time, failure handling needs enough signal to restore availability.

| Scenario | Common design flaw | Security-correct behavior |
|---|---|---|
| PDP timeout | Allow through if not `DENY` | Do not perform sensitive action; return controlled error and alert |
| PIP missing resource metadata | Trust client-sent `tenant_id` instead of metadata | Never infer permissions from untrusted input; stop or require valid facts |
| Expired/wrong-audience token | Trust because request passed gateway | Never use as permission proof at the PEP |
| PDP response missing `decision` or wrong sig/channel | Default to `ALLOW` to avoid outage | Deny operation and log integration error |
| Decision cache past lifetime | Reuse old `ALLOW` because “previously allowed” | Check freshness and revocation conditions; refuse if out of policy |
| DB/storage error | Report completion without confirmed action | Distinguish unknown from succeeded; reconcile where needed |
| PDP circuit breaker open | Disable auth middleware to shed load | Never bypass PEP; use safe error branch and recover per plan |
| Admin needs emergency data fix | Open direct access without control | Use emergency path with identity, scope, lifetime, audit, and reconciliation |

**Not all fallbacks are forbidden.** A system may use cached decisions or signed time-bounded permissions if **pre-evaluated**, bounded by context, freshness, revocation, and safe states. However, disabling PEPs or treating `UNKNOWN` as `ALLOW` to preserve uptime is never a valid fault-tolerance strategy for protected data.

## 11. Permission Caching and Validity Checks

Complete mediation does not force PEPs to call a remote PDP over the network on every request if cached decisions can be proven **still valid for the current access**. Caching is part of policy, not an arbitrary exception.

### 11.1. Caches Must Key on Decision-Affecting Factors

A key like `userId` is insufficient when permissions depend on document and action. At minimum consider:

```text
DecisionCacheKey = (
  verified_subject,
  action,
  resource_id,
  relevant_tenant_and_context,
  policy_version,
  relevant_resource_or_membership_version
)
```

Exact structure varies by system. If policies also depend on location, classification labels, resource state, or delegation relationships, cache keys or invalidation mechanisms must reflect those conditions.

### 11.2. Revocation and Freshness Policies

| Question | Decision required |
|---|---|
| When can permissions change? | Group changes, owner transfers, contract end, account lock, or policy updates |
| Consequence of using stale `ALLOW`? | Unacceptable for admin rights or sensitive data |
| What is the maximum TTL? | Chosen by risk and revocation target, not performance alone |
| Are invalidation events emitted? | Design for dropped, delayed events, or divergent cache replicas |
| May cache be used on PDP failure? | Only under vetted policy for specific actions and contexts |
| Can decision age/version be logged? | Signals to detect stale permission data without leaking secrets |

**Crux:** “Asked the PDP once initially” does not prove the PEP guarantees complete mediation for all subsequent accesses. Identify which conditions can alter decisions and how changes are detected or bounded in lag.

## 12. Bypass Paths That Commonly Break Complete Mediation

Controls in one handler do not mean no other paths exist:

| Bypass path | Why standard PEPs can be skipped | Defenses to consider |
|---|---|---|
| **Admin/debug endpoints** | Alternate routes manipulate data directly | Remove or restrict unneeded routes, dedicated admin checks, audits |
| **Workers / crons / batch jobs** | Bypass public HTTP requests | Worker PEPs, workload identities, context and permission checks |
| **Internal APIs** | Bypass gateway yet treated as “trusted” | Service auth, action/object checks at the service |
| **Direct DB connections** | Operators or jobs run SQL outside APIs | Low-privilege DB roles, separation of duties, audits, RLS if suitable |
| **Object storage / CDN URLs** | Users download directly via object key or link | Storage policies or scoped capabilities matching revocation targets |
| **Webhooks / callbacks** | Partners send states triggering internal actions | Verify origin, signatures, anti-replay, and state-transition conditions |
| **Provider admin consoles** | Can modify storage/IAM outside app workflows | IAM, SoD, JIT, independent audits, and emergency-path controls |
| **Backups / analytics replicas** | Data copies produced outside main read path | Secondary store privileges, copy limits, data minimization |

**Effective review technique:** Map every path into the resource—both supported paths and operational ones—and ask: “If checks at this API are bypassed, is there another path still executing the action?” If yes, verify whether that path has an equivalent PEP and policy or appropriate protection layer.

### 12.1. Default Deny and Attack Surface

A PEP is effective only when **unregistered/unknown paths** are never allowed by default. For sensitive operations, apply:

- Define routes, RPCs, handlers, and jobs via an **allowlist** with owners and matching policies.
- Never create a wildcard `allow-all` configuration for a new service merely due to missing metadata.
- Restrict direct paths to DBs, object storage, and admin interfaces.
- Never leave “skip permission checks in debug mode” configs in production without controlled exception mechanisms.
- Consider automated checks ensuring every new endpoint in protected groups has a policy mapping and matching tests.

Reducing the attack surface **reduces the number of paths needing mediation**. This supports complete mediation without cramming the same middleware into every operation type.

## 13. Defense in Depth: Do Multiple PEPs Actually Help?

A system may use multiple layers:

1. Gateway verifies identity and restricts Internet requests.
2. Application PEP checks per-object business permissions.
3. DB roles and data policies constrain access if a handler has a bug.
4. Storage policies protect direct object access paths.
5. Audits and monitoring detect anomalous behavior to limit impact duration.

This is defense in depth **when layers address different failure modes**. Three proxies all checking one `isLoggedIn` flag are not equivalent to per-object API permissions plus storage isolation. A shared bug in a policy source, a shared admin credential, or a spoofed identity header can defeat multiple layers simultaneously (*common-mode failure*).

### 13.1. The Confused Deputy Problem

Service A has privilege to read a data store and accepts commands from a lower-privileged subject. If A checks only the authenticated identity of calling service B without considering **who requested the operation and their permissions**, A can be used as a *confused deputy* to access resources on behalf of an unauthorized party.

Service A's PEP must distinguish:

- Which workload is calling, and is it allowed to call this API?
- Who is the end principal of the action? Is the delegation context trusted?
- Are the action and resource within delegation scope, lifetime, and policy conditions?
- If requester context is absent, is this a policy-authorized **independent system task**, or must it be denied?

Never auto-fill `subject=admin` when a request lacks identity, and never treat mTLS between two services as a license to access all data.

## 14. Designing Easily Verifiable and Operable PEPs

An enforcement point with many conditions lacking a clear contract invites bugs when another team adds handlers. Design a **shared guard contract** while keeping controls close to resources:

```text
ProtectedOperation:
  authentication: required identity evidence
  subject: verified user / workload / delegated actor
  action: explicit security action
  resource: trusted resource reference
  context: trusted attributes and policy version
  authorization: must return VALID_ALLOW
  execution: exact operation under scoped privilege
  audit: record outcome with no unnecessary sensitive payload

Default:
  no mapping / unknown subject / missing resource / invalid decision
    => do not execute protected operation
```

Pseudocode path:

```text
function performProtectedOperation(request, action, resourceId, operation):
    identity = verifiedIdentity(request)
    resource = loadTrustedResource(resourceId)
    if identity is INVALID or resource is UNKNOWN:
        return REJECT

    decision = policyEvaluator.evaluate(identity, action, resource, context())
    if not validateBoundAllow(decision, identity, action, resource, context()):
        auditSecurityResult(decision)
        return REJECT_OR_DEPENDENCY_ERROR

    return operation.executeWithScopedAuthority(resource, identity)
```

To avoid wide **check-then-use** gaps, `operation.executeWithScopedAuthority` may require same-transaction predicates, versions, or data-layer policies. “We have an `authorize()` function” proves nothing if code calls the function and then swaps object IDs or performs multiple actions outside approved scope.

### 14.1. Non-Functional Requirements

| Criterion | Verification question |
|---|---|
| **Availability** | Which requests are affected if PDP/PIP fails? Are timeouts and recovery paths designed? |
| **Performance** | Do local decisions, scoped caches, or batching cut latency without staling permissions? |
| **Consistency** | Do permission, tenant, state, and data changes pair with proper versioning/invalidation? |
| **Auditability** | Can subject, action, resource, decision, version, and failure reasons be logged as needed? |
| **Privacy** | Do logs accidentally include tokens, document content, sensitive data, or excessive metadata? |
| **Modifiability** | Are new routes/tasks protected by default, with missing policy mappings detected? |
| **Recoverability** | When decision paths fail, does the system stay closed or have controlled emergency modes? |

PEPs must not silently dump full document contents into logs to “prove permissions were checked”; log only fields supporting approved auditing and investigation.

## 15. Testing Complete Mediation by Actively Bypassing Defense Layers

Testing individual middleware pieces in isolation is insufficient. Test the **end action** to confirm data genuinely cannot be read/modified without authorization.

| Test case | Scenario | Expected outcome |
|---|---|---|
| Unauthenticated | Call document API without identity proof | Returns no data |
| Authenticated, wrong object | Tenant A token requests tenant B document | Returns no unauthorized content/metadata |
| Wrong action | Has `document.read`, attempts `document.share` | Does not share or grant new permissions |
| Permission change | User's access revoked between two reads | Stops serving outside revocation policy |
| Stale cache | PDP fails while PEP holds expired `ALLOW` | Refuses expired decision |
| Direct service call | Internal path bypassing gateway | Cannot bypass required service authorization |
| Delayed job | Permission revoked after job enqueued | Does not execute or publish against policy |
| Forged/replayed job | Message alters `tenant`, `resourceId`, or duplicates | Creates zero out-of-scope side effects |
| Leaked object key | Download from storage/CDN skipping API | Download fails without matching capability/permission |
| Expired/revoked signed URL | Reuse old link | Denied per lifetime and revocation policy |
| TOCTOU | Document owner/state changed post-check | Update never violates current state |
| Batch | One valid ID and one unauthorized ID | Exports zero out-of-scope data; partial behavior matches contract |
| PDP `UNKNOWN/ERROR` | Timeout or malformed response schema | Does not execute; raises operational signal |
| Over-privileged DB account | Use API credential to attempt DDL/reading other tables | Rejected at DB layer |
| Admin path | Call policy/role edit API without proper approval | Denied and audited |

**Measure end-to-end outcomes**, not just HTTP status. An API returning `403` may still have created a job, emitted an event, or updated the DB before checking permissions. Evidence must include DB state, object storage, queues, effective permissions, and audit events post-test.

### 15.1. Sample Invariants for Automated Verification

```text
I1: Every read path for private documents must check per-object permissions.
I2: A document.read decision never permits document.update/share/delete.
I3: A job executes only with a verified and still-valid scope.
I4: Download links work only within granted scope and lifetime.
I5: PDP UNKNOWN/ERROR never turns into access permission.
I6: A compromised worker/service cannot administer all data/stores.
I7: Permission changes take effect within committed revocation bounds.
I8: No uncontrolled APIs, CLIs, workers, or data paths exist.
```

Invariants must be tailored to requirements and strengths of existing authorization mechanisms. For instance, policy might let a backup service read data under an approved system task, yet that must be an **explicit action and permission**, never an anonymous bypass path.

## 16. Architectural Trade-Offs and ADR Decisions

**Context:** A SaaS platform has a gateway authenticating tokens, yet read, export, share APIs, and workers interpret permissions inconsistently. Some object URLs never expire; when the PDP fails, workers fall back to old decisions to continue.

| ADR Item | Content |
|---|---|
| **Assets** | Multi-tenant private documents, sharing rights, export reports, workload credentials |
| **Risks** | APIs or workers omit per-object permission checks; direct URLs, caches, and internal paths bypass |
| **Invariants** | Never execute protected actions without a valid decision scoped to subject, action, resource, context, and validity |
| **Option A** | Check permissions only at gateway and keep stale `ALLOW` for all handlers |
| **Option B** | Per-operation PEPs in API/workers, unified PDP contract, narrow DB/storage privileges, bounded download links, fail secure |
| **Decision** | Prefer B to cover all access paths and mutable permission states |
| **Trade-offs** | Extra work managing policies, caches/invalidation, and tests; may add latency or temporarily reduce availability on PDP failures |
| **Cost reduction** | Standardize permission contracts, check locally with valid proof, use scope- and TTL-evaluated caches |
| **Verification** | Cross-tenant tests, all actions, direct paths, leaked URLs, delayed jobs, stale caches, PDP timeouts, DB roles |
| **Residual risks** | Misconfigured policies, shared bugs in check libraries, leaked credentials, or out-of-band admin rights; requires additional defenses |
| **Owners** | Business service owners, security/policy team, data admins, and operations |

This decision **does not dictate** that every operation calls a remote PDP. A clean implementation with local PEPs and versioned policies can fit if scope, freshness, revocation capability, and coverage are proven. The selection criterion is **every access path is properly mediated**, not the count of network hops.

## 17. Applied Exercise

**Scenario:** A learning materials platform has:

- Gateway authenticates tokens, then forwards `X-User-Id` and `X-Tenant-Id` to services.
- `Material API` checks content permissions when a user opens a page.
- `Export Worker` receives `{materialId, tenantId, authorized: true}` and exports files hours later.
- `Object Storage` stores exported files; on job completion, the API returns a non-expiring URL.
- Internal endpoint `/admin/materials/{id}/publish` requires only being called from the private network.
- Authorization service caches by `userId` without keying on document and action.

### Tasks

1. Point out complete mediation gaps, including **both request paths and data paths bypassing the gateway**.
2. Redesign PEPs: ingress, `Material API`, `Export Worker`, file download path, publish operation, and storage privileges.
3. Describe the access decision contract with subject, action, object, tenant, and permission-affecting attributes. Which values must come from trusted sources?
4. If a user's permission is revoked after submitting a job, how should the worker behave? When might finishing a pre-approved task be acceptable?
5. When the PDP times out or an `ALLOW` cache expires, what state preserves the no-leakage invariant?
6. Design high-performance file downloads via signed capabilities/links while still enforcing appropriate lifetimes and revocation requirements.
7. Write at least **six test cases** proving permissions cannot be bypassed via direct service calls, tampered messages, leaked URLs, or permission changes.

### Solution Direction

- The gateway only helps verify identity; document and action permissions must be evaluated at appropriate enforcement points. Never trust client-originated user/tenant headers without origin proof.
- Material API enforces exact `material.read`, `material.export`, `material.publish` permissions rather than a single `authenticated` flag.
- Workers verify job origin, subject, scope, and execution-time state/permissions; never trust `authorized: true` since messages can be altered or stale.
- Generated files reside in private storage; download permissions must be checked or expressed as properly scoped/time-bounded capabilities. For fast revocation needs, design revocation mechanisms rather than infinite-lived URLs.
- The publish endpoint still needs workload/user authentication, admin authorization, and proper approval controls rather than relying solely on private network addresses.
- Decision caches must bind to action, resource, and critical context; expired `ALLOW` or indeterminate results never permit execution.
- Tests inspect data and end states: user A cannot read document B; read role cannot publish; replayed job cannot export out-of-scope data; internal endpoint denies unauthorized calls; expired URL fails to download; PDP timeout leaks no data.

## 18. Pre-Approval Checklist for PEP Designs

- [ ] Inventoried all assets, protected actions, subjects, and trust boundaries?
- [ ] Every data entry path (APIs, workers, DB, object storage, CDN, admin, backups) has a PEP or fitting permission control?
- [ ] PEPs actually **block actions**, not merely hiding UI buttons or logging warnings?
- [ ] User identity, workload identity, and per-resource permissions are separated?
- [ ] Subject, action, resource, and context in decisions come from authoritative sources?
- [ ] Policies have clear origins/versions and cannot be arbitrarily modified by callers to grant themselves access?
- [ ] Only valid `ALLOW` matching exact context/validity executes?
- [ ] `DENY/UNKNOWN/ERROR`, timeouts, malformed schemas, and expired caches all lead to safe states?
- [ ] Caches have context-complete keys, TTLs, invalidation policies, and revocation commitments?
- [ ] Async tasks re-verify required conditions at execution time?
- [ ] Signed URLs/capabilities have scope, lifetimes, and ways to meet revocation requirements?
- [ ] Batches, streaming, long-running jobs, and side-effecting ops never reuse `ALLOW` out of scope?
- [ ] TOCTOU controls ensure actual conditions at read/write time?
- [ ] DB roles, RLS where appropriate, storage policies, and service accounts stay least-privilege?
- [ ] Checked internal, admin, debug, break-glass paths, and newly created endpoints?
- [ ] Audits suffice to investigate permission decisions without logging tokens or sensitive data?
- [ ] Analyzed common-mode failures across layers (shared policies, shared credentials, spoofed headers)?
- [ ] Tested forbidden behavior, bypass paths, and actual DB, queue, and storage outcomes rather than HTTP status alone?
- [ ] Availability/performance trade-offs, owners, verification evidence, and residual risks recorded in an ADR?

**Key takeaway:** *Complete mediation* is neither “check login once” nor “force every request to call one PDP server.” It is the requirement that **every resource access action is mediated by an authoritative enforcement point, with decisions matching the exact subject, action, object, context, and validity**. Place PEPs where actual actions can be blocked, inventory all bypass paths, handle permission changes and errors safely, and apply defense in depth and least privilege to limit damage if a layer is breached.
