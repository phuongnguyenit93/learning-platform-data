# Separating Policy from Mechanism

> **Chapter:** Modularity and layering  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Designing secure systems around modules and layers with clear responsibilities, separating **policy (rules deciding what is permitted)** from **mechanism (how decisions are enforced and guaranteed)**. Apply least privilege, secure defaults, defense in depth, fail secure, trust boundaries, and attack surface reduction to evaluate architecture before deployment.

## 1. When Changing One Business Rule Forces Edits Across Many Infrastructure Layers

A document-management SaaS has two requirements:

- Users may read documents inside their tenant when holding an appropriate permission relationship.
- Only owners or specially delegated users may share documents outside the tenant.

In the initial release, the gateway held a role list, Document API checked `owner_id`, the export worker used a custom `isAdmin()` function, and the database filtered only `tenant_id`. When the product added temporary sharing grants, the team had to modify the gateway, API, worker, and a series of background jobs. Nowhere documented **the complete rule**; each component interpreted it differently, and a direct file-store read path could still bypass them all.

The core design flaw is not necessarily missing security checks. It is **policy scattered across and entangled with enforcement mechanism code**, making changes risky, verification difficult, and conflicting decisions likely. A token checker or SQL blocker should not independently decide which user may approve document sharing in every scenario.

**Modularity and layering** help separate these responsibilities:

1. **Policy:** specifies conditions allowing or denying an action in a given context.
2. **Decision:** evaluates a request against policy and authoritative facts.
3. **Enforcement:** blocks or executes the action based on a valid decision.
4. **Foundational mechanisms:** identity authentication, OS/DB/storage privilege limits, channel protection, transaction control, audit logging, and failure handling.

The goal is not placing policy "on a single server only," but ensuring **rule semantics are clear, owned, and consistently enforced** at every point capable of causing impact.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish policy from mechanism, and decision sources from enforcement points.
2. Design authentication, attribute resolution, policy evaluation, enforcement, and data access layers without granting implicit privileges between them.
3. Model decisions by **subject–action–resource–context**, including policy version, source facts, and validity windows.
4. Choose local or centralized policies based on latency, consistency, availability, and blast radius.
5. Handle `DENY/UNKNOWN/ERROR` states, caching, permission revocation, async tasks, and TOCTOU without introducing bypasses.
6. Build policy, mechanism, and integration tests proving that policy changes do not inadvertently widen permissions or break complete mediation.

## 2. Policy and Mechanism: Different Questions, Different Responsibilities

**Policy** states security conditions and desired decisions. **Mechanism** comprises the capabilities, components, and operational controls enforcing those conditions.

| Context | Policy — *when is it allowed?* | Mechanism — *how is it controlled?* |
|---|---|---|
| Reading documents | Only users granted `document.read` on the exact document in valid context | API PEP, PDP or policy library, conditional queries, DB roles, and storage ACLs |
| Signing in | User must satisfy specified authentication assurance for the operation | IdP, token/session verification, MFA, `issuer/audience/expiry` checks |
| Exporting data | Only users authorized to export a valid document set may generate and download outputs | Job permissions, queue ACLs, worker identity, execution- and download-time checks |
| Key access | Authorized workloads may use keys solely for assigned purposes | KMS IAM/key policies, workload identities, scope limits, and auditing |
| Production admin | Sensitive policy edits require appropriate roles, conditions, or approvals | IAM, approval workflows, SoD, JIT, immutable audits |
| Authorization source failure | Without a valid decision, protected data must not be released | PEP default deny, timeouts, circuit breakers, policy-approved caches |

For example, "only the owner may delete an unlocked document" is **policy**. Running a `DELETE` statement constrained by ID, owner, state, and version is part of the **enforcement mechanism**. API checks may also be needed to verify other rules, such as delegation or time limits.

### 2.1. Separating Responsibilities Does Not Mean Splitting Microservices

A small app can keep the policy evaluator and PEP in the same process behind **clean interfaces**. A large system can use a centralized engine or distribute policy bundles to each service. Both fulfill this principle when decisions and enforcement are documented, tested, versioned, and non-bypassable.

Avoid **hard-wiring policy to transport or storage details**: for instance, an HTTP middleware inferring permissions purely from `GET`, a repository assuming a DB connection implies admin rights, or a worker treating an internal queue topic as sufficient export authority.

### 2.2. Cases of Purely Cosmetic "Separation"

- Writing `PolicyService.isAllowed()` while each endpoint still hard-codes conflicting roles without a contract.
- Moving all decisions into the gateway even though the gateway lacks document metadata or live permission status.
- A PDP returns `DENY`, yet a service with a direct DB path still returns data.
- Centralizing policy in a file that any worker can overwrite with its runtime credentials.
- Dropping all DB/storage restrictions because "we already have a PDP," while export/backup paths remain open.

Separating policy from mechanism yields value only when **authority and interfaces are clearly delineated** and verifiable.

## 3. Four Logical Roles in Authorization Architecture

A useful model divides authorization into four roles:

| Role | Responsibility | Authoritative data | Typical mistake |
|---|---|---|---|
| **Policy Administration Point (PAP)** | Author, review, publish, and revoke policies | Approved policies, versions, and change provenance | Runtime service edits policies to escalate privileges |
| **Policy Information Point (PIP)** | Supply attributes required for evaluation | Memberships, tenants, ownership, classification labels, object states | Trusting client-sent `tenantId` or `isAdmin` |
| **Policy Decision Point (PDP)** | Evaluate requests against policies and valid attributes | Active policies, verified context | Checking role only while ignoring action/resource |
| **Policy Enforcement Point (PEP)** | Block or execute asset operations | Decisions verified for source/scope/validity | Calling PDP yet triggering side effects before receiving decision |

**Authentication** supplies proof of the subject; it does not replace deciding **whether the subject is permitted a specific action (authorization)**.

```mermaid
flowchart LR
    U["Caller + request"] --> AUTH["Verify user / workload identity"]
    AUTH --> PEP["PEP: intercept actual action"]
    PEP -->|"subject, action, resource, context"| PDP["PDP: evaluate policy"]
    PIP["PIP: trusted attributes"] --> PDP
    PAP["PAP: approved policy version"] --> PDP
    PDP -->|"Scoped decision"| PEP
    PEP -->|"VALID ALLOW"| EXEC["Data mechanism: DB / storage / service"]
    PEP -->|"DENY / UNKNOWN / ERROR"| STOP["Do not execute protected action"]
    EXEC --> AUDIT["Minimal necessary audit"]
```

The diagram shows **separation of responsibilities**, not required counts of processes, servers, or network calls. A local library can act as a PDP, a DB policy can enforce a data-tier invariant, and multiple PEPs can enforce unified policy semantics.

### 3.1. Who Decides, Who Can Enforce?

A customer report reader might use:

- Gateway: authenticates client credentials and throttles traffic.
- Report API: PEP enforcing `report.read` on the exact report.
- Policy engine: PDP evaluating subject–report relationships.
- Trusted metadata source: supplies tenant, owner, labels, and state.
- DB/storage: serves data strictly within granted accounts and queries.

If users know object keys and have direct storage download paths, storage needs its own protection or policy-issued capabilities. An architecture cannot be called "cleanly layered" while a real path walks around the PEP.

## 4. Module Design Principle: One Interface, Multiple Implementations

A sound design separates **business operations**, **authorization ports**, **policy evaluators**, and **data adapters** behind concrete contracts.

```text
application/
  use_case/
    ReadDocument
    ShareDocument
    ExportReport
  ports/
    AuthorizeAction(subject, action, resource, context) -> Decision
    DocumentRepository
    AuditSink

security/
  policy/
    policy_rules
    policy_evaluator
    attribute_resolver
  enforcement/
    authorized_operation_guard
    decision_validation

adapters/
  web/
    route_handlers
  data/
    database_adapter
    storage_adapter
  transport/
    queue_consumer
```

This layout **illustrates responsibilities** without dictating folder names or frameworks. Whether organizing code via hexagonal architecture, clean architecture, or traditional modules, ensure:

1. Use cases define the **business operations** needing protection.
2. Policies describe permission rules without embedding concrete SQL or HTTP token parsing.
3. PEPs validate decisions for the exact action/resource and **return nothing** when decisions are invalid.
4. Data adapters never treat a DB connection as license to read all assets; enforce filters and roles.
5. Every entry point to the same protected action passes through matching enforcement.

### 4.1. Good Interfaces Do Not Return a Context-Free Boolean

A contract like `isAllowed(user): boolean` is too vague: allowed **to do what**, on **which resource**, at **which time**? Results are easily misapplied across actions.

A richer contract:

```text
AuthorizationRequest:
  subject: verified user/workload/delegated actor
  action: explicit action, e.g. "document.share"
  resource: trusted resource identity + attributes
  context: verified tenant, operation state, time or other needed facts

Decision:
  outcome: ALLOW | DENY | UNKNOWN | ERROR
  policy_version: version identifier
  evaluated_subject_action_resource: binding information
  validity: expiry/invalidation conditions if reusable
  obligations: explicit steps needed for valid enforcement, if any
```

`obligations` are meaningful only when policy and PEP agree on how to apply them. For instance, if `ALLOW` requires **recording an audit prior to completion**, yet the PEP ignores it, the decision is no longer fully enforced. Where obligations are unsupported, capture mandatory controls directly in explicit operation contracts rather than adding a field that gets ignored.

## 5. Do Not Hard-Code Policy Into Routes and Repositories

### 5.1. Anti-Pattern Example

```text
GET /documents/{id}:
    if request.claims.role == "editor":
        return db.findById(id)

POST /documents/{id}/share:
    if request.headers["X-Is-Admin"] == "true":
        return db.shareWithAnyone(id)

worker.exportDocument(job):
    if job.authorized == true:
        return storage.read(job.documentId)
```

The issue is not syntax—it is **three places making independent permission decisions from three non-equivalent facts**:

- `role=editor` does not prove permission to view a **specific document** or tenant.
- `X-Is-Admin` can be spoofed if caller-controlled.
- `job.authorized` inside a message can be altered, replayed, or go stale.

When a rule changes, the team cannot tell whether all paths stay consistent, especially across non-HTTP paths.

### 5.2. Extracting an Explicit Business Invariant

Example:

```text
Policy document.share:
    allow when
      subject is VERIFIED
      AND subject has share permission for this document
      AND document belongs to allowed tenant context
      AND document is not locked against sharing
      AND recipient satisfies the sharing policy
    otherwise deny
```

Then the PEP in `ShareDocument` enforces the result for the exact resource and recipient, whether invoked via REST, gRPC, or a valid support job. Lower layers still constrain DB/storage rights to bound blast radius if a use case has a bug.

**Never extract policy into a file and let callers choose whether to consult it.** Enforcement contracts must sit at non-bypassable boundaries, or secondary paths must enforce an equivalent PEP.

## 6. End-to-End Scenario: Changing Multi-Tenant Document Sharing Rules

A document management platform must support:

- Members with `document.read` view contents of the specific document.
- Owners or users with `document.share` share within the tenant.
- Sharing **outside the tenant** is permitted only if the document is not forbidden from sharing, the recipient qualifies, and required approvals exist per policy.
- Tenant administrators do not automatically gain access to every specially restricted document.
- When permissions are revoked or a document is locked, new shares violating policy must fail.

### 6.1. Layered Flow

```mermaid
sequenceDiagram
    participant U as Client
    participant API as ShareDocument PEP
    participant ATTR as Trusted attributes
    participant PDP as PDP/policy
    participant DB as DB transaction
    participant AUD as Audit
    U->>API: Share document D to recipient R
    API->>API: Authenticate subject and validate input
    API->>ATTR: Fetch owner, tenant, state, classification
    ATTR-->>API: Trusted metadata + version
    API->>PDP: subject, document.share, D, recipient/context
    PDP-->>API: ALLOW or DENY/UNKNOWN/ERROR
    alt Valid ALLOW, conditions still hold
        API->>DB: Create grant with version/state condition
        DB-->>API: Success or conflict
        API->>AUD: Record outcome per policy requirement
        API-->>U: Permitted result
    else No valid ALLOW
        API-->>U: Do not perform share
    end
```

Review points:

1. Client inputs `documentId` and `recipient` are **proposals**, not proof of permission.
2. Document attribute sources must be authoritative and versioned; `tenantId` must never be trusted merely from headers.
3. PDP decides **whether sharing is permitted**. It needs no concrete SQL or HTTP framework knowledge.
4. PEP verifies `ALLOW` binds the right subject, action, document, recipient, and expiration.
5. Writes must handle **TOCTOU** if documents or permissions change between check and use.
6. DB roles and data filters form an extra layer so one bug cannot write every resource.

### 6.2. Use-Case Pseudocode

```text
function shareDocument(request):
    actor = authentication.verify(request.credentials)
    if actor is not VERIFIED:
        return REJECT

    document = metadata.loadTrusted(request.documentId)
    recipient = recipientService.resolve(request.recipientId)
    if document is UNKNOWN or recipient is UNKNOWN:
        return REJECT

    decision = authorization.evaluate(
        subject=actor,
        action="document.share",
        resource=document,
        context={
            recipient: recipient,
            tenant: verifiedTenantFor(actor),
            operation: "create_share_grant"
        }
    )

    if not decision.validAllowFor(actor, "document.share", document, recipient):
        audit.recordRejection(actor, document.id, decision.outcome)
        return REJECT_OR_CONTROLLED_ERROR

    changed = repository.createShareGrantIfStillValid(
        documentId=document.id,
        documentVersion=document.version,
        actor=actor.id,
        recipient=recipient.id,
        grantScope=decision.approvedScope
    )
    if not changed:
        return CONFLICT_REEVALUATE

    audit.recordShare(actor, document.id, recipient.id)
    return SUCCESS
```

**Pseudocode illustrates responsibilities only.** If policy mandates durable auditing **before granting access**, do not create the grant and then attempt an audit write that could fail while still returning success. Design transactions, outboxes, or durable logging fulfilling business contracts. Permission decisions must also account for attribute changes between evaluation and update—not just document version if memberships can change concurrently.

## 7. Policy-as-Code and Policy Data: Separate, Yet Verify Semantics

One way to separate policy is storing rules as data or a dedicated policy language instead of embedding conditionals in every handler. This simplifies change control and shared test suites. Still, **policy-as-code does not automatically guarantee security**: bad inputs, incomplete rules, or misconfigured engines still produce wrong decisions.

### 7.1. Conceptual Declarative Policy Example

```yaml
# Illustrative DSL example; not syntax for a specific engine.
policy_id: document-share-v2
version: 2026-01
action: document.share
default: DENY
rules:
  - effect: ALLOW
    when:
      subject_authenticated: true
      subject_has_permission: document.share
      resource_tenant_matches_authorized_scope: true
      resource_share_locked: false
      recipient_meets_rules: true
      required_approval_valid: true
```

In real systems, condition fields must be defined **precisely**:

- Which permission source backs `subject_has_permission`? How are delegated grants revoked?
- Does `resource_tenant_matches_authorized_scope` read tenant from trusted metadata or from the caller?
- How does `required_approval_valid` handle "no approval needed" vs. "approval mandatory"?
- By what semantics does policy combine `ALLOW/DENY` rules? What happens when two rules conflict?
- If attributes are missing, stale, or the PIP is unavailable, does the engine return `UNKNOWN/ERROR` or `ALLOW`?

**Clean YAML is not proof.** Policy evaluators need documented semantics, conflict/intersection tests, policy versioning, and safe defaults.

### 7.2. Never Accept Rules from Requests as Authority

Never let clients send:

```json
{
  "resource_id": "document-42",
  "policy": "allow if subject == admin",
  "subject_role": "admin"
}
```

and treat it directly as authoritative policy. Callers may request **actions and targets**, never define their own permission criteria. Policies, role mappings, and attribute sources need trusted governance, change permissions, and auditing.

## 8. Which Policy Belongs in Which Layer?

Not every rule belongs in one shared PDP. **Foundational invariants** should be enforced close to assets or infrastructure even when business policies live elsewhere.

| Layer | Responsibilities to keep | What to avoid |
|---|---|---|
| **Client/UI** | Display available actions and feedback matching known rights | Treating hidden buttons or JS checks as final controls |
| **Gateway/ingress** | Authenticate external inputs, check routes/channels, rate limit | Inferring per-record permissions without facts |
| **Application/use case** | Operation/asset PEPs, business conditions, side-effect control | Duplicating conflicting rules per endpoint; calling PDP then ignoring results |
| **Policy evaluator** | Rule semantics, combining order, reasons, and permission decisions | Executing SQL/updates or sending files as hidden side effects |
| **Attribute source** | Supply trusted owner/tenant/group/classification and versions | Trusting self-declared headers or overwriting attributes from unverified input |
| **Data adapter/DB** | Query/transaction constraints, least-privilege roles, RLS if appropriate | Granting DB owner globally just because API has policy |
| **Storage/KMS** | Check object/key rights, secrets, capability lifetimes | Public buckets or key policies letting every service decrypt all data |
| **Control plane** | Govern changes, distribute policies, IAM, keys, rollouts, and audits | Letting runtime edit policies or disable enforcement |

The aim is **each layer holding verifiable responsibility**. Business policy may let User A read a specific document, while storage policy still prevents a worker from using its credentials to modify bucket policies or read unrelated secrets. That is defense in depth, not pointless duplication of policy logic.

### 8.1. Three Enforcement Options

**Option 1 — PEP at API:** suits action/resource rules where the API understands resources clearly. Pair with DB/storage privileges to limit impact if the API has bugs.

**Option 2 — PEP at DB:** suits certain row/column or role invariants. Watch out for owner privileges, bypass roles, app-supplied session variables, and secondary data copies.

**Option 3 — PEP at dedicated storage/gateway:** suits direct user object downloads via scoped/expiring capabilities; requires issuance, verification, and revocation matching needs.

Pick enforcement points by **ability to block the action**, **available facts**, and **actual access paths**, rather than chasing "put all security in one middleware."

## 9. Separating Policy and Mechanism in Asynchronous Systems

An API grants report creation at 09:00, yet the worker executes at 10:00. Meanwhile, the user's permission may be revoked or data reclassified. If the message carries `authorized:true` and the worker treats it as a permanent pass, **updated policy is no longer enforced** when work runs.

```mermaid
flowchart TD
    U["User requests export"] --> API["Report API: PEP at job creation"]
    API --> PDP["Policy evaluator"]
    PDP -->|"Valid ALLOW"| Q["Queue: job scope + object ref"]
    Q --> W["Worker: PEP at execution time"]
    W --> P["Verify permission/policy for execution"]
    P -->|"ALLOW per contract"| S["Scoped DB + private result"]
    P -->|"DENY / UNKNOWN / ERROR"| HOLD["Do not export data; hold/error handling"]
    U --> DL["Download PEP: result download permission"]
    DL --> S
```

**Creating a job**, **executing a job**, and **downloading results** can be three distinct actions with separate permission criteria:

| Moment | Policy question | Enforcement mechanism |
|---|---|---|
| **Enqueue** | Is the subject allowed to request this export type for this asset set? | API PEP, token/session, resource verification, broker producer rights |
| **Execute** | Does the job have valid origin, scope, and validity? Should rights re-check at runtime? | Worker PEP, job state, workload identity, DB/storage scope |
| **Publish** | Which outputs are stored/shared, and are recipients authorized? | Private store, result metadata, write rights, and audit |
| **Download** | Is the downloader currently permitted to view outputs or holding a valid capability per policy? | Download API PEP or storage/CDN capability verification |

**One-off delegated task permissions may be valid** with explicit scope and expiration, allowing execution even after the user's session ends. That policy is valid **only with an authoritative delegation decision**, clear revocation handling, and defined output destinations—never inferred simply from a job sitting in a queue.

### 9.1. Avoid Two Divergent Policy Sources

API and worker should not define `canExport` from two separate role sets. They can evaluate at two moments using **the same policy model** with distinct actions and contexts, or via an explicit delegation contract. Multiple PEPs never justify conflicting interpretations of permissions.

## 10. Policy Decisions Must Bind Context and Versions

A bare `ALLOW` boolean is easily misused when:

- A user allowed to read Document A requests Document B.
- A user in Tenant A selects Tenant B in the request.
- `document.read` permission is reused for `document.delete`.
- A document just changed owner, classification, or lock state.
- Membership was revoked, policy updated, or token expired.

Therefore, **bind** outcomes to critical attributes and a validity policy.

```text
DecisionCacheKey = (
    verified_subject,
    action,
    resource_id,
    relevant_tenant_and_context,
    policy_version,
    resource_or_membership_version_if_relevant
)
```

This structure is a mental model; depending on the system, policy may depend on location, authentication strength, risk score, or inter-user relationships. Not every attribute needs to be stuffed into a key string if **provable invalidation** exists, yet reuse boundaries must be explicit.

### 10.1. Does Caching Decisions Violate Complete Mediation?

No, provided cached decisions are reused **within exact scope, freshness bounds, and revocation policy**. Complete mediation requires valid access mediation, not necessarily a remote PDP network hop for every byte or request.

| Question | Design requirement |
|---|---|
| Who may populate the decision cache? | Only PDP/evaluator or authorized component with authenticated origin |
| To which resource is the decision bound? | Exact action/resource/context, never just `userId` |
| How do TTL and invalidation work? | Matched to stale-permission impact, policy state, and attribute freshness |
| What if PDP times out? | Use cached `ALLOW` only if policy allows and conditions hold; otherwise deny action |
| What if permissions are revoked? | Invalidation/versioning or stated maximum revocation propagation window |
| What if cache is poisoned? | Task-scoped ACLs and identities; never trust cache as unverifiable authority |

Storing policy bundles across services also introduces **version skew**: services running different versions during rollouts. For sensitive cross-service actions, coordinate rollout order, attach policy versions to decisions, or deny incompatible states.

## 11. TOCTOU: Separating Layers Must Not Stretch Check and Use Apart

**Time-of-check/time-of-use (TOCTOU)** happens when a decision is evaluated at `t1`, while the action runs at `t2` after data, attributes, or permissions changed.

Example: PDP permits `document.share` while the document is unlocked. Before the repository creates the grant, the document transitions to a non-shareable state.

If the PEP still executes an update ignoring current conditions, the valid decision at `t1` fails to protect the action at `t2`.

Sound designs may use:

- Transactions and appropriate isolation levels when conditions and mutations share one DB.
- Optimistic concurrency/versioning to detect changed resources.
- `UPDATE ... WHERE id = ... AND state = ... AND version = ...` followed by checking affected row count.
- DB policies or constraints protecting invariants at write time where expressible.
- Re-checking permissions when delayed tasks run or before serving data with strict revocation needs.

```sql
-- Illustrates partial data-condition enforcement at write time.
-- Parameters must come from verified context, never self-declared values.
UPDATE documents
SET sharing_state = :new_state,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant
  AND sharing_state = :expected_state
  AND version = :expected_version;
```

This does not express the full sharing policy; it merely ensures the mechanism **never mutates a version/state other than assumed**. If memberships can change independently of document rows, add guarantees matching required consistency.

**Separating policy from mechanism does not justify skipping checks at time of use.** Policy states rules; mechanism enforces them under live runtime concurrency.

## 12. Fail Secure: Define Error Contracts Between Layers

A strength of layered architecture is specifying **where each error is handled**. A risk is each layer inventing different error interpretations.

| Situation | Anti-pattern | Proper contract |
|---|---|---|
| PDP returns `DENY` | PEP calls another endpoint skipping checks | Do not execute action; audit per policy |
| PIP lacks resource metadata | Uses `tenantId` from request as truth | `UNKNOWN` or controlled error; grant no access |
| Policy bundle fails to load | Uses allow-all fallback so system "runs" | Use valid cached bundle only if approved by policy; else halt sensitive ops |
| PDP timeout | Treats "no DENY seen" as `ALLOW` | Do not execute without `VALID_ALLOW`; emit operational error |
| Spoofed PDP channel or malformed response | Trusts `ALLOW` in arbitrary JSON | Authenticate origin/channel and validate response |
| DB/storage unavailable | Reports success despite unconfirmed side effect | Distinguish executed, failed, and unknown outcome; reconcile before retry |
| Cached permission expired | Keeps reusing stale decision | Expired → re-evaluate or deny |
| Mandatory audit fails | Executes while dropping trail despite policy | Durable/transactional logging or refuse execution |
| API policy mapping error | Leaves unconfigured routes open by default | Default deny for protected actions |

### 12.1. Do Not Conflate `DENY`, `UNKNOWN`, and `ERROR`

All three are **not authorization to execute**, yet their operational meanings differ:

- `DENY`: policy evaluated and refused.
- `UNKNOWN`: insufficient facts or unable to determine outcome.
- `ERROR`: error evaluating or communicating with a dependency.

PDPs may define their own status models, yet PEPs must enforce one rule: **accept only valid affirmative permit decisions**. Client HTTP codes should balance minimal info disclosure and error clarity; internal logs/metrics must distinguish policy denials from infrastructure outages.

### 12.2. Availability Fallbacks Must Not Replace Policy

If a central PDP is unreachable, architecture may allow **verified, still-valid local policy bundles** to evaluate at the service, or bounded cached decisions under approved conditions. That is still policy enforcement, not bypassing. Admin, deletion, or sensitive publishing operations may require stricter freshness than low-risk reads.

## 13. Local Policy vs. Central PDP: Architectural Trade-Offs

No single topology guarantees the best policy separation. Consistent policy semantics can be achieved in multiple ways.

| Approach | Advantages | Risks/trade-offs | Best suited when |
|---|---|---|---|
| **In-process policy evaluator** | Minimal network hops, enforces near task, fewer runtime dependencies | Requires version management, audit, and cross-service consistency | Small/medium apps or stable policies with controlled bundles |
| **Versioned shared policy library** | Standardized rules, reusable tests, easy integration | Stale library in some services, shared bugs, config drift | Multiple services sharing a permission model with coordinated rollouts |
| **Centralized PDP service** | Single decision point, easier policy updates and observability | Latency, single dependency, fallback ops and timeouts | Dynamic rules, many consumers, strict time consistency |
| **Distributed policy bundles, local eval** | Low latency and offline resilience; versioned bundles | Distribution, revocation, version skew, temporary inconsistency | High throughput needs where policies can be distributed/synced |
| **Partial constraints in DB/storage** | Blocks close to data, curbs some bypasses | Cannot express all business rules; role bypass or dual-source risk | Row/object invariants expressible efficiently near storage |

**How to choose:** start from trust boundaries and protection goals; measure load, latency, service count, freshness requirements, and resilience. Never pick a central PDP solely to "manage everything in one place," nor local policy solely to avoid network calls. Both must prove PEPs are non-bypassable and decisions are fresh.

### 13.1. Watch for Common-Mode Failures

A bug in a shared policy library can make every service mis-decide identically. An over-privileged or misconfigured central PDP can impact all tenants. Defense in depth should rely on **principled complementary constraints**: DB roles, object ACLs, workload privilege bounds, data conditions, and separated admin rights—not merely re-running the same flawed rule in three layers.

### 13.2. Performance and Availability Must Be Measured, Not Guessed

During reviews, track p95/p99 decision latency, attribute lookup count, context-scoped cache hit rate, timeout rate, revocation propagation lag, and behavior during PDP outages. If a PEP requires many scattered attributes, adding unnecessary network hops can make decisions fragile.

Never invent figures like "a central PDP always adds less than 10 ms." Numbers depend on the environment and must be measured under representative load.

## 14. How Can Policies Change Safely?

Separating policy from mechanism lets teams update rules without editing request handlers everywhere. Consequently, **the policy update pipeline becomes a sensitive control plane**.

### 14.1. Controlled Policy Lifecycle

```mermaid
flowchart TD
    REQ["Propose policy change"] --> REVIEW["Business + security review"]
    REVIEW --> TEST["Unit / property / regression tests"]
    TEST --> SIGN["Approve, version, and protect artifact"]
    SIGN --> ROLL["Controlled distribution/rollout"]
    ROLL --> OBS["Monitor decisions and access outcomes"]
    OBS --> CHECK{"Invariants still hold?"}
    CHECK -->|"Yes"| DONE["Archive change record"]
    CHECK -->|"No"| RBACK["Rollback to valid version, reconcile impact"]
    RBACK --> TEST
```

A practical pipeline requires:

- **Ownership:** who has authority over policy for each function, who deploys, and who audits.
- **Versioning/provenance:** rules, attributes, engine, combining config, and released artifacts are traceable.
- **Least privilege:** runtime services cannot alter permission policies or edit admin roles.
- **SoD where appropriate:** sensitive changes require independent approval rather than letting one account author, approve, and hide audits.
- **Impact testing:** allowed and denied cases, old-vs-new transitions, multi-tenant assets, and delegated rights.
- **Safe rollout:** canary or shadow evaluation, ensuring shadow `ALLOW`s never grant access beyond active policy.
- **Rollback and revocation:** know which version runs where, how caches behave after policy updates, and impact on recently revoked access.

### 14.2. Shadow Policies Must Never Silently Open Access

A system may evaluate a new policy in parallel to measure differences. During evaluation, **only the designated enforcement policy** may control actions; shadow outcomes serve comparison and controlled auditing only. Using `shadowAllow || currentAllow` turns unapproved test policies into live privilege grants.

### 14.3. Assessing Change Impact

For example, shifting from "owners may share" to "owners or special-grant holders may share" requires checking:

1. Who can create special grants, with what scope and expiration?
2. Can they share restricted-label documents?
3. Can permission on Document A leak onto B or across tenants?
4. When a grant is revoked, how do caches and queued jobs react?
5. Do internal APIs and workers share the same policy semantics?

Policy edits should not require manually patching `if role == ...` across adapters; yet **invariants, facts, contracts, and tests** must still be updated whenever policy truly changes.

## 15. Attribute Data Responsibility: PIP Is Not Where Users Grant Themselves Rights

Separating policy from mechanism works only when attributes fed into policy come from **trusted sources**:

| Attribute | Commonly accepted source | Risk if trusting wrong source |
|---|---|---|
| `subject_id` | Identity from verified token/session, identity service | Self-declared client headers enable impersonation |
| `tenant_id` | Tenant bound to subject/resource per trusted metadata | Caller picks another tenant for cross-tenant reads |
| `resource_owner` | Authoritative resource metadata | User claims to be owner |
| `group_membership` | Membership store with clear lifecycle/admin governance | Stale roles or ungoverned mutations |
| `classification` | Protected classification/approval workflow and labels | User downgrades data sensitivity to share it |
| `approval` | Approval system with actor, scope, expiry, state | Boolean from request or job message |
| `policy_version` | Verified/deployed policy artifact | Caller selects older policy version with wider permissions |

Separate **user-requested inputs** from **system-verified attributes**. For instance, `recipientId` sent by the caller indicates who they want to share with; which organization the recipient belongs to and whether they qualify to receive the document must come from authoritative sources.

### 15.1. Handling Missing and Inconsistent Attributes

If service A's `admin` role and service B's `admin` role mean different things, sharing a generic `admin` name grants excess rights. Policies must define explicit scopes: `tenant_admin`, `document_owner`, `platform_operator` are not automatically equivalent.

If the PIP is unreachable or resource state is unknown, **never infer permission from convenient defaults**. Required attributes need defined freshness bounds, origin verification, and failure behavior.

## 16. Testing: Policy Correctness vs. Mechanism Correctness

Separate test levels to catch the right flaw classes:

1. **Policy unit tests:** given specified subject/action/resource/context, policy returns expected outcome.
2. **Policy property/invariant tests:** rules never allow cross-tenant reads, using read permission to delete, or exceeding expiration.
3. **Contract tests:** PEP/PDP agree on schema, context passing, error outcomes, versions, and obligation meanings.
4. **Mechanism integration tests:** middleware, DB, storage, queues, KMS actually reject unauthorized actions.
5. **End-to-end bypass tests:** direct paths, workers, download URLs, admin tools, legacy routes, and backups expose no protected results.
6. **Failure/rollout tests:** timeouts, stale caches, policy version skew, data races, rollbacks, replays, and revoked permissions.

### 16.1. Illustrative Matrix

| Test case | Subject/action | Expected policy decision | Mechanism check |
|---|---|---|---|
| Reading own document | User A, `document.read`, authorized doc A | `ALLOW` | API returns right doc; storage serves only valid data |
| Cross-tenant read | User A reads Tenant B document | `DENY` | Zero B data in response, cache, job, or URL |
| Read-only tries sharing | User with `read` calls `share` | `DENY` | No grant record or recipient notification created |
| Share-locked document | Owner tries sharing locked document | `DENY` | DB contains no new grant |
| Owner attribute unverified | PIP fails to return valid metadata | `UNKNOWN/ERROR` | No grant created; error signal emitted |
| Forged admin header | Request sets `X-Is-Admin: true` | Verified subject unchanged | Gateway/API grants no new privilege |
| Token wrong audience | Token for service X sent to Y | Subject rejected | Y rejects before acting |
| PDP timeout | Share operation needs fresh decision | No `VALID_ALLOW` | Operation does not execute |
| Stale cache | Membership revoked while old cache persists | Per revocation policy | No expired or out-of-context `ALLOW` used |
| Policy version skew | API and worker run incompatible versions | No policy-exceeding decision | Job waits/rejects or proven compatible |
| Side effect before PEP | Request denied after entering handler | `DENY` | Zero DB/queue/storage mutations |
| Direct worker injection | Unauthorized producer queues export job | `DENY` | Broker/consumer produces no export |
| Leaked download URL | Subject lacks valid permission/capability | `DENY` at download point | Storage/CDN returns no object |
| TOCTOU | State changes mid-share | Old `ALLOW` no longer suffices | Transaction/version blocks wrong write |
| Runtime edits policy | Service identity tries altering artifacts/IAM | Lacks admin privilege | Control plane denies; audit logged |

**Verify final effects, not just HTTP status.** A request returning `403` that already enqueued a job or wrote to the DB before evaluation still fails. Reconcile outcomes in DB, object storage, queues, IAM, and audit logs.

### 16.2. Independent Policy Test Example

```text
test "read permission does not imply share permission":
    policy = documentSharingPolicy(version="v2")
    subject = verifiedUser(
        id="u-17",
        permissions=["document.read"]
    )
    resource = trustedDocument(
        id="d-42",
        owner="u-18",
        tenant="A",
        shareLocked=false
    )

    result = policy.evaluate(
        subject=subject,
        action="document.share",
        resource=resource,
        context={recipient:"u-19", tenant:"A"}
    )
    assert result == DENY
```

Next, an integration test must prove **`ShareDocument` actually invokes that evaluator** and no adapter creates a grant when the outcome is `DENY`.

## 17. Anti-Patterns in Modularity and Layering

| Anti-pattern | Why is it dangerous? | Responsibility-based fix |
|---|---|---|
| **Policy scattered in routes, SQL, and workers** | Each place applies different rules and drifts | One versioned policy model, decision contracts, explicit PEPs |
| **PDP decides and directly writes DB** | Mixes evaluation with side effects; hard to test and replay | PDP returns decisions; PEP/use case controls execution |
| **PEP calls PDP only superficially** | Check logged, yet outcome ignored | Execute only on scoped `VALID_ALLOW` |
| **Gateway is sole permission checker** | Workers, internal calls, or direct downloads bypass it | PEPs where actions can be blocked plus data-layer guards |
| **Unscoped "admin" role** | Conflates platform admin, tenant admin, resource owner | Standardize identities and action/object-scoped permissions |
| **Caller supplies tenant/policy version** | Untrusted input treated as authority | Verify from authoritative metadata/identity/policy sources |
| **Unbounded `ALLOW` cache** | Fails on revocations and resource changes | TTL/versioning/invalidation and freshness policies |
| **Policy engine holds DB admin creds** | A PDP flaw can mutate any data | Separate engine/attribute/PEP/DB rights via least privilege |
| **Shadow policy grants access** | Unapproved policy inadvertently escalates rights | Enforce only official active versions |
| **Fail-open on PDP error** | Infrastructure outage disables security | `UNKNOWN/ERROR` never equals `ALLOW` |
| **Ad-hoc copied authz helpers** | Version skew, policy drift | Shared library/contract tests, versioned controlled rollout |
| **Testing only PDP** | Bypass paths still reach assets | Test mechanisms and end-to-end paths including control plane |

An often-overlooked flaw is **pushing excessive business semantics into infrastructure layers**: for example, a database trigger making network calls to decide permissions, or a gateway querying multiple unauthoritative sources to guess approval state. Those increase coupling and make failure paths unpredictable. The layer closest to authoritative facts and actual impact should hold matching responsibility, while limiting every layer's privileges.

## 18. Architecture Review: Finding Where Policy and Mechanism Tangled Together

A review can follow these steps:

1. **Select assets and invariants:** who may read, write, share, delete, or decrypt which resources?
2. **Map entry points:** HTTP/gRPC, workers, queues, storage, admin, backups, CLI, and partner integrations.
3. **Locate policy:** ask where rules come from, who can edit them, and what role/action/resource semantics mean.
4. **Locate mechanisms:** Gateway, API, DB, storage, KMS, IAM, and whether each PEP truly blocks actual impact.
5. **Audit attribute sources:** are self-declared headers or messages trusted as owner/tenant/approval?
6. **Find duplicated and divergent policies:** why do two services decide differently for the same subject/action/resource?
7. **Test failures and changes:** PDP timeout, new policy, stale cache, wrong-audience token, delayed job, resource version change.
8. **Evaluate coupling:** does changing a rule force editing DB adapters or routes everywhere? Does business logic live in drivers/gateways?
9. **Propose separation:** explicit policy interfaces, non-bypassable PEPs, trusted attribute sources, narrow data-layer privileges.
10. **Record ADR and tests:** option chosen, latency/availability trade-offs, versions, owners, test cases, and residual risks.

### 18.1. Review Matrix

| Operation | Policy owner / decision | Enforcement mechanism | Bypass paths to verify | Tests |
|---|---|---|---|---|
| Read document | User/action/resource rules | Document API PEP + DB/storage guards | Internal APIs, caches, object URLs | Wrong tenant, wrong role, leaked URL |
| Share | Owner, classification, recipient rules | Share use case + DB transaction | Admin/support endpoints, batch jobs | Share locked doc, TOCTOU |
| Export report | Clear create/execute/download rules | API + worker + result store | Queue producers, direct downloads | Forged job, revoked right, stale policy |
| Change permissions | Governance and approval policy | IAM/PAP/control-plane PEPs | CLI, pipelines, break-glass | Runtime role cannot alter policy |
| Secret access | Workload/key/scope rules | KMS/secret store | Backups, node credentials, debug | Wrong-task worker cannot decrypt |
| Data restore | Restore and tenant conditions | Backup/restore mechanism, approvals | Shared admin accounts | Cannot restore into wrong tenant |

A matrix is meaningful when **each row has an owner, fact source, enforcement layer, failure paths, and evidence**—not merely security product names.

## 19. Sample ADR: Unifying Policy While Keeping Enforcement Near Assets

**Context:** A multi-tenant SaaS has a gateway, Document API, Report Worker, and storage. Read/share/export rules are hard-coded inconsistently across handlers. Several workers hold broad credentials; permission updates fail to invalidate stale caches.

| ADR Section | Content |
|---|---|
| **Assets** | Per-tenant documents, sharing grants, exported reports, workload credentials |
| **Problem** | Divergent rules across routes/workers; direct paths can skip PEPs; stale `ALLOW` caches |
| **Goal** | Unified policy semantics, subject–action–resource authorization, complete enforcement across execution paths |
| **Option A** | Keep rules inside each service, add comments and manual reviews |
| **Option B** | Versioned policy with unified contract and shared evaluator; PEPs in use cases and workers; scoped DB/storage permissions |
| **Option C** | One central PDP serving all PEPs, preserving DB/storage guards and approved caches |
| **Illustrative decision** | Choose B first; consider C if dynamic policy updates and PDP operations justify it |
| **Rationale** | Eliminates policy drift without adding an online network hop to every request; avoids concentrating execution privileges into one super-privileged service |
| **Trade-offs** | Bundle version management, ordered deployments, contract tests, and cache/revocation handling |
| **Invariants** | No cross-tenant reads; `read` never grants `share`; `UNKNOWN/ERROR` grants no access; runtime cannot edit policy |
| **Evidence** | Policy unit, contract, integration, bypass, version skew, PDP error, stale cache, delayed job tests |
| **Residual risks** | Shared evaluator bugs, misconfigured DB/storage permissions, stale policy metadata, global admins, and backup paths |
| **Monitoring** | Policy version per service, decision rates, errors/timeouts, revocation lag, caught bypasses, p95/p99 |
| **Owners** | Product/policy owner, API/worker teams, IAM/security, platform and operations |

This choice is **illustrative**. If a system needs instantaneous policy updates across many entry points, a fault-tolerant central PDP may make more sense. If policies are simple within a single app, adding a dedicated policy service can add operational weight for little benefit.

## 20. Practical Exercise: Refactoring Policy Out of Mechanism

A learning-materials platform has these paths:

```text
Browser -> API Gateway -> Learning API -> Material DB
                              |
                              +--> Export Queue -> Export Worker -> Result Storage
Support Tool -> Internal Learning API
CI/CD -> Policy Config + IAM
```

Current state:

- Gateway lets any account with role `editor` enter `/materials/*`.
- Learning API checks only `tenantId` taken from a user header.
- Export worker trusts `authorized:true` in the message and uses a DB account able to read all tenants.
- Support Tool calls an internal API relying on private network trust, with no clear session scope.
- Result Storage uses long-lived download URLs; anyone holding the link can download.
- Policies are hard-coded across handlers; when an experimental policy service times out, the system falls back to a default `ALLOW`.
- Pipeline can edit policy files and IAM using the same broad-privilege credential.

### Requirements

1. Identify at least **eight issues** caused by mixing policy with mechanism, untrusted attribute sources, overly broad privileges, or bypasses.
2. Define explicit policies for `material.read`, `material.export`, and `material.publish`, separating subject/action/resource/context and tenant conditions.
3. Propose interfaces: `AuthorizeAction`, `TrustedAttributes`, `Repository`, `Audit`; explain each layer's responsibility and privileges.
4. Diagram PAP/PIP/PDP/PEP across HTTP, worker, download, and admin paths.
5. Explain how to handle membership revocation while a job is queued, or policy updates while services are mid-rollout.
6. Design fast downloads via capabilities or a Download PEP while still meeting defined revocation policies.
7. Build at least **six policy tests**, **six mechanism/bypass tests**, and PASS/FAIL criteria inspecting DB/queue/storage/IAM state.
8. Compare local evaluator, versioned policy library, and central PDP across privileges, latency, availability, operations, and policy drift.
9. Write an ADR covering the chosen option, residual risks, and policy governance privileges.

### Analysis Guide

- **`editor` role does not grant access to every object.** Policies must check specific actions, subject–resource relationships, and tenants from trusted sources.
- **Tenant headers and `authorized:true` carry no authority.** PIP and job origins must be verified; workers verify execution-time policy conditions.
- **PEPs belong where impacts occur.** API, worker, and download paths each enforce matching controls rather than relying solely on gateway or private networks.
- **Mechanisms uphold least privilege.** Restrict DB/storage roles, prevent runtime from editing IAM/PAP policies; support paths require identity, scope, and audits.
- **Fail secure and policy versioning.** `UNKNOWN/ERROR` never becomes `ALLOW`; caches are context/TTL-scoped; rollouts prevent newer/older versions from widening rights unintentionally.
- **Full verification.** A denied HTTP response is insufficient if a job was queued, grant created, or download link issued; reconcile side effects.

**Open question:** If all rules move into a PDP while the worker keeps a DB superuser credential, have policy and mechanism been separated safely? Explain why **a PDP can decide accurately yet an over-privileged enforcement mechanism still leaves bypass paths open**, and propose complementary worker/DB/storage controls.

## 21. Design Review Checklist

- [ ] Is **policy (permitting conditions)** cleanly separated from **mechanism (enforcing/blocking actions)**?
- [ ] Are assets, subjects, actions, resources, contexts, and trust boundaries defined for each critical use case?
- [ ] Do roles, tenants, owners, classifications, and approvals come from authoritative sources rather than self-declared headers?
- [ ] Does the PAP/policy source have separated admin privileges, versioning, and proper approval workflows?
- [ ] Do the PDP/evaluator specify explicit rule-combining semantics, defaults, and failure outcomes?
- [ ] Do PEPs verify `VALID_ALLOW` for the right subject, action, resource, context, and validity before acting?
- [ ] Are UI and gateway avoided as final controls for object-level business permissions?
- [ ] Do all API, gRPC, worker, queue, storage, admin, backup, and download paths have enforcement or appropriate capabilities?
- [ ] Do DB/storage/KMS/IAM enforce least privilege so a use-case bug never grants full control?
- [ ] Does the policy evaluator avoid hidden side effects, and do PEPs enforce all mandatory obligations?
- [ ] Is a `read` permission prevented from being reused as `share`, `export`, or `delete`?
- [ ] Are decision caches bound to policy version, resource/action/context, or proper invalidation with clear revocation behavior?
- [ ] Do async tasks distinguish creation, execution, and download rights instead of trusting stale `authorized` flags?
- [ ] Is TOCTOU mitigated via versioning, transactions, write-time checks, or suitable mechanisms?
- [ ] Are `DENY`, `UNKNOWN`, `ERROR`, timeouts, and invalid policy bundles prevented from opening sensitive actions?
- [ ] Do services handle policy version skew and safe rollouts/rollbacks?
- [ ] Do policy edits have owners, reviews, tests, artifact versions, audits, and SoD where needed?
- [ ] Are shadow policies strictly observational without participating in access grants prior to approval?
- [ ] Do independent tests cover policies, contracts, mechanisms, integrations, and end-to-end bypass paths?
- [ ] Have performance/availability and common-mode failures across layers sharing an evaluator been assessed?
- [ ] Does an ADR record choices, trade-offs, residual risks, owners, and re-review conditions?

**Key takeaway:** Within *modularity and layering*, **separating policy from mechanism** is not merely moving `if` statements into another file or spinning up a separate PDP. It is distinguishing **who defines rules, who provides facts, who decides, and who can actually block actions**. Keep rules clear enough to test and evolve, while placing enforcement on every live path, protecting attribute sources, constraining infrastructure privileges, and handling failures securely. A strong architecture lets you **change policies without breaking enforcement mechanisms**, and swap infrastructure mechanisms without silently altering access semantics.
