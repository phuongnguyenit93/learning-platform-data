# Finding Bypasses in Architecture Reviews

> **Chapter:** Non-bypassability  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Scope:** Practicing bypass detection against security controls during architecture reviews. Relates **least privilege, secure defaults, defense in depth, fail secure, trust boundaries, and attack surface reduction** before systems are deployed.

## 1. How Dangerous Are Architectural Bypasses?

A document storage platform uses a gateway for authentication and a Document API to check per-file permissions. The normal path works well:

```text
User -> Gateway -> Document API (checks permissions) -> Document store
```

However, the system simultaneously has a direct download path from object storage, a worker using an account with read access to all files, and an internal endpoint unprotected by the gateway. If those paths allow retrieving contents without meeting corresponding policy requirements, permission checks on the standard path **are not enough to protect documents**.

**Non-bypassability** is the design property whereby a subject cannot perform an action on a protected asset by circumventing mandatory controls. A control can be implemented accurately, yet the architecture still fails non-bypassability if an **alternate path** achieves the same outcome while skipping it.

A bypass does not have to be a complex exploit technique. Many cases stem from:

- Internal paths or admin tools built "for maintenance use only."
- Workers and background tasks using credentials broader than business needs.
- Data exported to another store whose access policies do not keep up.
- Permission checks running only at task creation, not when results are used.
- A debug flag, incident fallback path, or temporary config still active in production.
- A service trusting client-sent identity headers assuming the gateway verified them.

**Core evaluation point:** Do not ask simply "do we have authentication and authorization?"; ask **"is there any path achieving the same protected action without passing through a valid permission decision?"**

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish standard-path checks from system-wide architectural non-bypassability.
2. Map all entry **and exit paths** of an asset, including data flows, control flows, and management flows.
3. Find bypasses across secondary APIs, workers, storage/CDNs, caches, service credentials, misconfigurations, and admin permissions.
4. Write security invariants, build path coverage matrices, and propose negative tests in controlled environments.
5. Make architectural decisions ensuring mandatory controls cannot be bypassed without introducing unnecessary dependencies or complexity.

## 2. How Does Non-bypassability Differ from Complete Mediation?

The two principles are closely related yet answer different questions:

| Aspect | Complete mediation | Non-bypassability |
|---|---|---|
| **Focus** | Every protected access must undergo enforcement of an appropriate permission decision. | No alternate path exists that achieves the protected impact while evading mandatory controls. |
| **Review question** | Is this action checked for the right subject, object, conditions, and timing? | Is there any path performing that action that is not blocked by an appropriate enforcement mechanism when unauthorized? |
| **Typical flaw** | Stale `ALLOW` cache, using read permission to delete, failing to re-check job when conditions change. | Internal endpoint hitting DB directly, public object URLs, direct admin privileges skipping workflows. |
| **Relationship** | Requires enforcement points for protected actions. | Requires covering **all realistic paths** reaching that impact. |

Both properties are often discussed via the **reference monitor** concept: an access-mediating mechanism that must be invoked on relevant paths, resist unauthorized modification, and be small/clear enough to evaluate. Yet a reference monitor cannot protect itself if an admin path or data copy falls outside its mediation scope.

A request authenticated by a gateway is not yet **object-authorized**. Likewise, having a PEP (Policy Enforcement Point) does not prove the system has no bypasses: verify whether every path to data or operations passes through **an appropriate PEP**, or another permission mechanism genuinely equivalent to the protection requirement.

## 3. Mindset: Protected Targets, Paths, and Checkpoints

Model the architecture as a graph:

- **Nodes:** clients, gateways, APIs, workers, databases, object storage, CDNs, admin tools, external providers, and data copies.
- **Edges:** calls, queries, messages, read/write operations, download links, syncs, or control events.
- **Assets/targets:** sensitive content, configuration-change rights, decryption capability, data deletion, or bulk data export.
- **Checkpoints:** PEPs, IAM, ACLs, DB roles/RLS, capability signing and verification, change approvals, sandboxes, or network policies.
- **Subjects and permissions:** who controls the call, which credentials are used, and what capabilities remain if one process is compromised.

Given a set of paths from unauthorized sources to a protected impact, the requirement is **each path has an appropriate control, and that control genuinely denies when conditions fail**. Counting one `Auth Middleware` box on a diagram is insufficient: prove the path through that box enforces exact permissions, and paths not passing through it are blocked per policy.

```mermaid
flowchart TD
    U["External user"] --> G["Gateway: authentication"]
    G --> API["Document API: per-document PEP"]
    API --> DB[("Metadata DB")]
    API --> OBJ["Private object storage"]
    W["Worker / internal job"] --> DB
    W --> OBJ
    ADM["Admin console / maintenance"] --> DB
    ADM --> OBJ
    U -. "Direct download path?" .-> OBJ
    API -. "Issued URL/capability" .-> U
    DB -. "Backup / analytics copy" .-> COPY["Data copy"]
```

Dashed edges represent **questions to verify**, not claims that every system has those paths. During review, fill in exact services, data, allowed callers, and corresponding permission mechanisms.

### 3.1. Three Mandatory Scopes to Examine

1. **Data plane:** paths creating, reading, writing, deleting, downloading, exporting, and storing data copies.
2. **Control plane:** paths altering routing, policies, roles, credentials, firewalls, application configs, encryption keys, and service states.
3. **Management/recovery plane:** paths for administration, customer support, backup/restore, debugging, break-glass, and operational tools.

It is not uncommon for the data plane to have solid authorization while the control plane lets an account make a bucket policy public; the final result is still a bypass of data protection.

## 4. Start from Invariants, Not Security Product Names

Before reading diagrams, define **what must never happen**:

| Asset and impact | Sample security invariant | Paths that must be covered |
|---|---|---|
| Multi-tenant customer records | Tenant A users cannot read/edit tenant B records without authorization. | UI/API, internal APIs, workers, DB queries, exports, backups, download links. |
| Private revenue reports | Only subjects authorized on the specific report may create or download results per policy. | Job creation, job processing, result storage, URL issuance, CDN/storage. |
| Keys and secrets | Business services cannot read or modify keys outside their responsibility. | Secret mounts, KMS APIs, IAM, CI/CD, debug, backups. |
| Production IAM policies | Requesters cannot self-modify admin permissions without appropriate independent controls. | Approval workflows, CLIs, consoles, automation, break-glass. |
| Unscreened data | Unvetted files must not appear in public areas. | Upload, scan workers, quarantine, publish API, buckets/CDNs. |

**Invariants must bind to specific actions and objects.** "Has a gateway," "HTTPS enabled," or "uses zero trust" is not proof that data cannot be accessed out of scope.

For each invariant, state assumptions:

```text
Asset: per-tenant reports
Invariant: reports must not be downloaded outside active permissions
Actors: user, report-worker, support-admin, integration-service
Entrypoints: web API, internal API, queue, CDN, storage URL, admin console
Trusted facts: user identity, report owner, tenant, action, policy version
Required enforcement: object-level PEP or policy-valid capability
Failure mode: DENY / UNKNOWN / ERROR / timeout opens no download path
Evidence: cross-tenant tests, job content tampering, leaked links, admin paths
```

Describing invariants this way keeps reviews from being constrained by how the original designer imagined access paths.

## 5. Methodology for Finding Bypasses in Architecture Reviews

The process can be run in eight steps, each producing concrete evidence.

### Step 1 — Pick the Asset and Permission to Protect

Do not review an entire system with a vague question like "is it secure?". Pick one asset, e.g., `document-42`, and one action, e.g., `document.read`, `document.export`, or `policy.update`. Specify which subjects are and are not permitted.

### Step 2 — Enumerate All Call Sources and Final Impacts

List Internet users, support staff, background jobs, partner services, admin accounts, deployment pipelines, backup mechanisms, and recovery tools. For each subject, assess whether they can perform the action directly, indirectly, or by exploiting a high-privilege service to act on their behalf.

### Step 3 — Draw Every Actual Access Edge

Read deployment diagrams, API flows, and data flows at the design level provided by the owning team. Do not draw only `client → gateway → service`; examine queues, webhooks, direct databases, object storage, caches, CDNs, exports, copies, and admin paths. In reviews, asking "if the gateway didn't exist, who could still read the data?" quickly uncovers side paths.

### Step 4 — Mark Trust Boundaries and Authorization Decision Sources

On every edge, distinguish:

- **End-user identity** vs. calling **workload identity**.
- Client-supplied data vs. attributes from trusted sources.
- Channel/service authentication vs. **action- and object-level** authorization.
- Where decisions are made (PDP) vs. where blocks are enforced (PEP).

If a `tenantId` value is used for authorization, identify who can set it, who verifies it, and what stops a subject from switching it to another tenant.

### Step 5 — Search for Bypass Paths

For each path to the asset:

1. Is any mandatory control enforced?
2. Who can skip it, alter configurations, or call downstream components directly?
3. If one control fails or is compromised, what does the next layer still restrict?
4. Do copies and derived outputs preserve corresponding access policies?
5. Are checked permissions still valid **when the action actually executes**?

### Step 6 — Inspect Control Paths and Exceptions

Do not stop at how services are called. Find who can edit IAM, bucket policies, network policies, feature flags, routes, configs, database permissions, code/pipelines, and audit mechanisms. Someone unable to read data directly may be able to **open permissions to read it later**.

### Step 7 — Choose Mitigations and Define Evidence

Close unnecessary paths; place controls at exact boundaries; reduce service privileges; test direct-call possibilities; bound capabilities, credentials, and lifetimes. Create test cases proving bad paths are denied while valid business flows still work.

### Step 8 — Record Decisions and Residual Risks

Write an ADR or review table capturing assumed conditions, PEP locations, subject permissions, error handling, performance/availability tradeoffs, owners, and verification evidence. If a bypass path cannot be removed for business reasons, specify **effective compensating controls and accepted risks**—never simply write "internal path so it's safe."

## 6. Catalog of Bypasses to Hunt Systematically

| Bypass category | Sample scenario | Why controls are bypassed | Protection direction |
|---|---|---|---|
| **Alternate API path** | `/internal/documents/{id}` reads data without using the public API's PEP | Same asset has two paths with two permission levels | Close redundant paths; require policy mapping and service-level checks |
| **Direct service call** | Job or microservice queries DB directly instead of via Document API | Gateway does not cover internal flows | Dedicated workload identities, appropriate DB roles/RLS, job/resource checks |
| **Storage/CDN download path** | Object keys or output URLs downloadable without API | Publishing policy does not match API permission checks | Private buckets, scoped and expiring capabilities/signed URLs |
| **Data copies** | Backups, analytics, search indexes hold sensitive content | Copies lack permissions of the primary source | Authorize copy stores, minimize data, control export/restore paths |
| **Overly broad credentials** | Worker can read all tenants when needing only one job | Technical permission path broader than business rights | Scope/role limits, split workers, object-level permission checks |
| **Context spoofing** | Client-supplied `X-User-Id` or `tenant` trusted by service | Identity auth replaced by self-declared headers | Verify origin, strip spoofed headers, bind context |
| **Cached/stale permissions** | `ALLOW` reused indefinitely after permission revocation | Decision reused outside scope/expiration | Context-complete cache keys, TTLs, invalidation, revocation rules |
| **Asynchronous tasks** | `authorized: true` message trusted by worker hours later | Execution-time conditions no longer match checked ones | Verify jobs, check execution conditions, idempotency |
| **Debug/feature flags** | `skipAuth` flag enabled from production config | Skips checks without governing policy | Remove bypass flags, restrict config edits, deploy checks |
| **Error/fallback paths** | PDP timeout makes API allow by default | Indeterminate state promoted to `ALLOW` | Fail secure, controlled recovery paths |
| **Admin paths** | Cloud console/IAM edits bucket policy directly | Control plane bypasses business workflows | SoD, least privilege, JIT, audit, and exception management |
| **CI/CD and configs** | Swapping artifacts post-review; pipeline runs with admin credentials | Control system runs unapproved code | Protect branches/pipelines, digests, approvals, and narrow deploy rights |

**Subtle point:** the paths above are not automatically vulnerabilities by default. An admin may need to edit policies during an emergency procedure; a signed URL can be a valid capability; a worker may hold explicitly granted system permissions. A bypass occurs when that path achieves a protected impact **without satisfying the corresponding policy or controls**.

## 7. Running Scenario: Multi-Tenant Report Exports

A data management platform serves organizations A and B. User A may generate and download A's reports, but must never receive B's data. The system includes:

```text
Browser -> Gateway -> Report API -> Queue -> Report Worker
                                           -> Database
                                           -> Object Storage
Browser -> Download API -> Object Storage
Browser -> CDN URL -> Object Storage
Admin console -> IAM / Bucket Policy / Database
```

On the standard path, Report API checks that the creator holds `report.export` before placing the job in the queue. However, three issues remain:

1. Worker trusts `tenant_id` and `authorized=true` in messages without verifying origin or active policy.
2. Worker uses a DB account able to read all tenants; the output store defaults to public for download convenience.
3. Operations admins can edit bucket policies directly without passing controlled change workflows.

### 7.1. Bypass Paths Inside the Same System

```mermaid
flowchart TD
    USER["Tenant A user"] --> GW["Gateway"]
    GW --> API["Report API: checks report.export"]
    API --> QUEUE["Queue: job"]
    QUEUE --> WORKER["Worker"]
    WORKER --> DB[("Multi-tenant DB")]
    WORKER --> BUCKET["Result bucket"]
    USER --> DL["Download API: checks report.read"]
    DL --> BUCKET
    USER -. "Direct download URL?" .-> BUCKET
    INTERNAL["Internal service"] -. "Send job with arbitrary tenant?" .-> QUEUE
    ADMIN["Cloud / IAM admin"] -. "Make bucket public?" .-> BUCKET
    DB -. "Analytics copy" .-> COPY["Analytics / backups"]
```

Reviews do not merely look at the drawing; for each dashed edge, answer: **who can call it, what permission proof is required, what mechanism denies when unauthorized, and what test proves it**.

### 7.2. Invariants for the Reporting System

```text
R1. Tenant A users never read/export tenant B reports without permission.
R2. Messages/jobs never mint permissions merely via tenant or authorized fields.
R3. Workers carry neither DB admin rights nor rights to make buckets public.
R4. Newly created result files start private by default.
R5. Direct download paths require policy-valid capabilities.
R6. Revoked permissions take effect within committed time bounds.
R7. PDP/IdP/queue failures never open new permission-granting paths.
R8. IAM, store policy, and admin-path changes pass dedicated controls.
```

### 7.3. Boundary-by-Boundary Remediation Design

| Boundary | Design change | What must be proven |
|---|---|---|
| Client → Report API | Authenticate identity, authorize by action/report/tenant; distrust self-declared tenant | User A cannot enqueue B's report by altering parameters |
| Report API → queue | Job has ID, verified origin, validated scope/identifiers; carries no broad-privilege tokens | Cannot inject forged jobs or alter params to another tenant |
| Queue → worker | Worker verifies job and permissions at execution time per policy; handles replays | Permission changes while job waits never cause unauthorized worker exports |
| Worker → DB | Task-scoped roles, bounded queries, row-protection mechanisms where suitable | Worker credentials hold no admin rights or out-of-scope read access |
| Worker → bucket | Private bucket/namespace, write access limited to needed prefix; cannot edit policy | Worker cannot make entire store public |
| User → outputs | Download PEP or storage/CDN-verified capabilities with matching expiry/revocation | Knowing object key is insufficient to download data |
| Admin → control plane | Separated admin duties, approvals, policy-change alerts, bounded emergency rights | No single business account opens a bypass silently |
| Source → analytics/backups | Separate controls for copied data, read rights, retention, and exports | No copy is easier to access than the original source |

Here, a **dedicated service account** does not prove least privilege on its own. Test with the actual credentials to inspect what data it can read/create/delete or where it can modify IAM.

## 8. How to Evaluate PEPs and Bypass Paths

A good PEP must sit where it can block actual impact. Yet during architecture reviews, inspect **coverage**, **decision binding**, and **tamper resistance**:

| Criterion | Mandatory question |
|---|---|
| **Coverage** | Do all relevant endpoints, jobs, download paths, and admin tools pass through appropriate PEPs/controls? |
| **Subject binding** | Which user, workload, and delegation relationships is the decision bound to? |
| **Resource binding** | Does the decision match the exact object, tenant, and resource version? |
| **Action binding** | Is `read` reused for `export`, `share`, or `delete`? |
| **Context binding** | Do identity, tenant context, state, classification, and policy come from trusted sources? |
| **Freshness** | Are permissions/cache/capabilities still valid at action time, or only valid previously? |
| **Enforcement** | On `DENY` or `UNKNOWN`, is the real operation blocked? Did any side effect fire before the check? |
| **Tamper resistance** | Who can edit/disable the PEP, roles, middleware, routes, debug flags, or authorization policies? |
| **Observability** | Is there evidence of decisions and final actions, including bypass attempts? |

### 8.1. PEPs at the Gateway vs. PEPs at the Data

Gateways are usually well suited for edge authentication, rejecting malformed requests, and rate limiting. They may lack metadata and permission relationships needed to decide every record. Then the API or data layer must enforce object-level permissions. Internally connected services must not assume full privileges merely from traversing private networks.

**Do not force every request through the exact same physical PEP** if a verified capability download path exists or a worker performs an independent system task with dedicated permissions. Non-bypassability requires that path to be governed commensurately with its action and policy, not necessarily sharing the same endpoint.

### 8.2. A PEP Can Be "Evaded" Even When the Check Code Executed

For example, an API calls `authorize(user, reportA)` and then runs a query for `reportB` because a resource variable changed after the check. Traces show a PDP call occurred, yet the decision **was not bound to the real resource**. This is a semantic bypass, not a routing bypass.

Therefore, tests must verify **final actions and final resources**, not merely a log line saying `authorize() returned ALLOW`.

## 9. Identity and Permission Traps

### 9.1. Headers, Claims, and Delegation Context

Suppose the gateway validates a JWT, and the service receives:

```text
X-User-Id: admin
X-Tenant-Id: tenant-B
```

If clients can set these headers and the gateway does not safely strip/overwrite them, the service may mistake untrusted data for gateway-verified identity. The bypass path is **context promoted in trust without evidence**, even though the request still traversed the gateway.

Mitigations include verifying token/session issuer, audience, and validity; designating reserved headers; stripping or rejecting client-set headers; trusted service-to-service channels; and enforcing **subject–action–resource** permissions where appropriate.

### 9.2. Confused Deputy

A service holding credentials to read all files receives requests from a less-privileged service. If it checks only the calling workload's identity without checking **the delegated user or task**, it can be exploited as an intermediary to access wrong resources.

In reviews, check:

- Is this work an independent authorized system task, or acting on behalf of a user?
- If acting for a user, does delegation context have a trusted origin, scope, and expiration?
- Are workload credentials broader than the execution task?
- Can the service be invoked via another endpoint with an arbitrary `resourceId`?

**mTLS authenticates only the workload/channel**, not a user's business permissions over a specific record.

### 9.3. Permissions Computed from Stale Caches or Data

An `ALLOW` cache keyed solely by user ID can be misapplied to all documents, all actions, or after group memberships change. Caches must include decision-affecting factors or have accurate invalidation; **having checked once can never serve as proof of perpetual allowance**.

## 10. Bypasses Through Asynchronous Workflows and Copied Data

### 10.1. Worker Running After Permissions Changed

Someone creates a report export job at 09:00 while authorized. The job runs at 10:00 after the user lost permissions. If the message carries only `authorized: true`, the worker has no way to prove this remains a permitted action.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API PEP
    participant Q as Queue
    participant W as Worker PEP
    participant POL as PDP / permission data
    participant S as Result storage
    U->>API: Request export
    API->>POL: Check permissions at job creation time
    POL-->>API: ALLOW
    API->>Q: Job ID, subject, resource, scope
    Note over U,W: Permissions may change before job runs
    Q->>W: Job
    W->>POL: Check current execution policy
    alt Valid permission
      POL-->>W: ALLOW
      W->>S: Write private output
    else No valid ALLOW
      POL-->>W: DENY / UNKNOWN / ERROR
      W-->>Q: Halt/park safely
    end
```

Some business flows allow finishing **pre-authorized** work even if the user session ended; then design scoped, expiring, revocable delegation grants with clear recipients. Never infer this authority from a boolean or mutable message field.

### 10.2. Bypasses via Exports, Search, Analytics, and Backups

A production table enforces tenant permissions, yet copies flow into an analytics warehouse where other users run broad queries. The source API has no bug, yet data has **escaped the control boundary**.

Map:

1. Which copies hold raw data, transformed data, or only aggregates?
2. Who may query, download, or share copies?
3. Are classification, access, retention, and deletion policies enforced appropriately at the destination?
4. When restoring from backups, who can read copies before business PEPs exist?
5. Can restore paths resurrect deleted data or alter permission states?

**Note:** not every copy needs the exact same middleware as the primary API. An analytics store can use its own permission model, yet must uphold required data invariants across the boundary.

## 11. Capabilities and Signed URLs: Bypass or Legitimate Path?

Suppose the API checks file-read permissions and issues a time-limited signed URL. The browser downloads directly from object storage/CDN instead of hitting the API again. That is **not automatically a bypass** if the URL/token is a policy-issued capability and the data store verifies the capability when serving.

| Condition | Review question |
|---|---|
| **Issuance** | Does the URL-issuing user/flow authorize the exact action and object? |
| **Scope** | Is the URL scoped strictly to the needed object, method, and conditions, or does it open the whole bucket? |
| **Duration** | Does expiration match sensitivity and revocation policy? |
| **Value protection** | Are bearer URLs logged, stored in history/analytics, or sent over untrusted channels? |
| **Verification** | Does storage/CDN actually verify signatures and conditions before returning content? |
| **Revocation** | After permissions are revoked, how long does the URL remain usable? Does it meet commitments? |
| **Other permissions** | Can a single-file download capability be abused to write, list, or share other resources? |

If **immediate revocation** is required, long-lived self-contained URLs are typically unsuitable without invalidation or re-check mechanisms. If requirements allow a bounded revocation delay, short-lived URLs can be a sound performance design. Document commitments accurately.

An unguessable URL lacking permission checks, scope, and expiration is **not equivalent** to a secure capability. Meanwhile, forcing every byte through a service just to "avoid direct paths" is unnecessary if the store enforces access controls meeting business needs.

## 12. TOCTOU and Actions Occurring Before Checks

**Time-of-check/time-of-use (TOCTOU)** is the window between checking permissions/state and using the object. Here, non-bypassability can break **right on the standard path**.

Example:

1. API checks the user is permitted to update document `d42` in tenant A.
2. Object ownership transfers or state changes.
3. API uses the stale check result to update `d42` in its new state.

Mitigations depend on needed consistency:

- Combine version/state conditions and the write in a single DB operation checking affected row counts.
- Use transactions, row locks, or optimistic concurrency where suitable.
- Place extra controls close to data operations to shrink the check-to-use window.
- For long-running operations, define re-check points or session revocation conditions.
- For external services, design idempotency, post-timeout status verification, and partial-step handling.

```sql
-- Illustrative SQL: tenant and version conditions must come from trusted context.
UPDATE documents
SET status = :new_status,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND status = :expected_status;
```

If zero rows update, do not report success. Still, this SQL constraint **does not replace** business permission checks; it only ensures state and object preconditions are checked right at write time.

**Another variant:** an API emits a side effect before calling `authorize()` and only then returns HTTP `403`. The HTTP result looks blocked, yet data changed. Tests must inspect real state in DB, storage, queues, and subsystems—not only response codes.

## 13. Control-Plane Bypasses: Altering the Protection Mechanism Itself

Many review teams focus solely on application `GET/POST` calls, whereas the control plane can create a stronger bypass path:

| Change path | Bypass it can create | Architectural control |
|---|---|---|
| Editing IAM roles | Granting data-read permissions outside workflows | SoD, independent approvals, narrow admin rights, audit |
| Altering bucket policies | Opening public access to sensitive files | Org/account-level guardrails, drift alerts, restricted edit rights |
| Editing gateway configs | Turning off authentication on a route | Change reviews, policy-as-code, deploy gates, and testing |
| Toggling debug feature flags | Skipping middleware or logging sensitive content | Never deploy `skipAuth` flags to production; limit config edits |
| Modifying CI/CD workflows | Skipping checks, deploying unapproved artifacts | Protect branches, pipelines, image digests, and deploy credentials |
| Changing approver lists | Letting creators self-approve sensitive changes | SoD over the approval policy itself, independent audit |
| Altering log/retention configs | Concealing unauthorized operations | Separate audit permissions, alerts on sensitive changes |

Not every change needs two people. Control strength depends on impact; however, **permissions to modify security controls** cannot be treated as routine unprotected operations.

### 13.1. Checking "Permissions Over Permissions"

During review, ask:

```text
Who can alter routes to bypass the gateway?
Who can grant roles able to read DB/buckets?
Who can edit authorization policies or swap approvers?
Who can disable auditing or delete evidence?
Who can create a high-privilege workload/service account?
Who can run commands directly in production bypassing the pipeline?
```

If the answer is the same business service account or a widely shared credential, non-bypassability is not yet achieved.

## 14. Bypasses in Error Handling and Break-Glass

Failure recovery paths are often built under time pressure and easily become permanent bypasses.

| Event | Unsafe response | Proper design |
|---|---|---|
| PDP timeout | Skip middleware or allow all requests | Do not run permissioned actions; controlled, monitored failure |
| IdP unavailable | Trust unverified client context | Block operations lacking valid identity proof |
| Worker hits `permission denied` | Fall back to DB owner/superuser | Keep least privilege; fix grants via review |
| Signed link expired | Reissue endlessly without checking permissions | Require valid permissions to issue new capabilities |
| Export task stuck | Email full payload to personal inbox | Wait/reconcile via approved channels; never open arbitrary targets |
| Gateway outage | Expose internal endpoint "temporarily" | Use fallback with equivalent authentication/permissions |
| Emergency production incident | Open shared, non-expiring admin credentials | Pre-designed break-glass: identity, scope, expiry, alerts, and post-review |
| Pipeline blocked by failed check | Skip all checks for that deploy | Halt or follow emergency process with evidence and bounded rights |

**Fail secure does not mean ignoring availability goals.** Sensitive operations can pause while low-risk operations continue, or evaluated fallback authorization mechanisms can be used. What is forbidden is turning a policy-system outage into unintended access.

### 14.1. Break-Glass Is an Access Path That Must Be Reviewed

A valid emergency flow defines who triggers it, conditions, scope, lifetime, strong authentication, independent audit, real-time alerts, revocation, and post-incident reconciliation. If an emergency credential works anytime without trace or cannot be revoked, it is an uncontrolled bypass path.

In critical recovery scenarios unable to wait for regular approvals, organizations may accept a policy-defined exception. That is an **explicit risk decision**, not proof the system lacks bypass paths.

## 15. From Diagrams to Coverage Matrices

Diagrams help uncover suspicious paths; matrices turn questions into owned tasks and verification tests.

| Entry point / actor | Achievable impact | Required control | Failure when skipped | Test evidence |
|---|---|---|---|---|
| Client via web API | Read a document | Auth + object PEP + data permissions | BOLA/IDOR | User A requesting B's doc is blocked |
| Client via CDN | Download file | Capability or equivalent permission check | Exposed link / public store | Object key alone fails; wrong/expired link denied |
| Worker via queue | Generate/export data | Job origin + scope + execution-time checks | Forged job, stale permissions | Tenant-swapped/replayed/revoked job exports no wrong data |
| Internal service | Call read/write API | Workload identity and per-action authorization | Internal network treated as trusted | Direct service call lacking permission is denied |
| DB user | Query tables | GRANT/roles, appropriate row/column constraints | Over-privileged account | Runtime credentials cannot read out-of-scope tables/tenants |
| Admin console | Change policy/store | IAM, SoD, expiration, audit | Indirect permission opening | Regular account cannot edit policy; sensitive edits detected |
| CI/CD | Alter production code or config | Artifact review, narrow deploy rights, workflow protection | Running unapproved code | Post-review digest change cannot deploy |
| Backups/analytics | Read copies | Store permissions, classification, retention, audit | Copies more open than source | Unauthorized account cannot download copies |

Do not write a static path list and treat it as permanently complete. Every new feature, deployment variant, or integration must update the matrix. An architecture with `100%` of public endpoints checked can still expose a public object store.

### 15.1. Graph Interpretation

If paths `source → ... → target` are represented in a graph, a set of controls acts as **blocking points** across all paths for the same protected action. Yet **cutting the graph by connectivity** is only step one: a PEP sitting on a path that always returns `ALLOW` when context is missing still protects nothing.

Combine:

- **Coverage:** which paths can reach the target?
- **Correctness:** does the control evaluate exact subject, action, object, and context?
- **Integrity:** who can modify, disable, or change conditions of the control?
- **Freshness:** are permissions still valid when the action executes?
- **Resilience:** when controls or dependencies fail, do access paths open automatically?

This is why non-bypassability reviews must combine architectural diagrams with authorization, failure-state design, and end-to-end testing.

## 16. Testing Bypasses in Controlled Environments

Good tests start from **invariants** and use strictly limited identities to probe alternate paths. Use synthetic data and authorized environments; never test directly on live customer data.

| Test case | Setup | Outcome to prove |
|---|---|---|
| **Wrong tenant** | User A holds valid token yet requests object B | Zero B data in responses, jobs, logs, or output stores |
| **Bypass gateway** | Call service via reachable internal path | Service returns no data when proper context/permissions are missing |
| **Header spoofing** | Send `X-User-Id` and `X-Tenant-Id` differing from identity | Self-declared headers do not change subject/permissions |
| **Forged job** | Message has altered `tenantId`, `resourceId`, or origin | Worker rejects; writes no out-of-scope objects |
| **Delayed job** | Revoke permissions between enqueue and execution | Does not export data against active policy |
| **Direct storage** | Use object key without capability/credentials | Cannot download resource |
| **Expired URL** | Use signed URL past expiration/revocation per policy | Cannot download outside committed limits |
| **Simulated leaked credential** | Use worker identity to read unrelated tables/secrets | Denied by effective permissions |
| **PDP failure** | Inject timeout, malformed response, `UNKNOWN` | Never converts to `ALLOW`; emits operational signal |
| **Stale cache** | Change permissions or owner while `ALLOW` remains cached | Behavior obeys revocation/TTL bounds |
| **Admin policy edit** | Use regular role to attempt making bucket public | Insufficient permissions; valid edits audited |
| **CI/CD bypass** | Attempt deploying artifact modified post-review | Pipeline rejects unapproved version/digest |
| **TOCTOU** | Change state/owner right before write operation | Does not write when business/permission conditions fail |
| **Side effects pre-auth** | Trigger denied request, then inspect DB/queue | Zero unauthorized operations occurred |
| **Backups / analytics** | Use low-privilege account to read copies | Cannot access out-of-scope data |

### 16.1. Clear PASS/FAIL Criteria

```text
Test: bypass-report-export-by-direct-job
Actor: user A / workload unpermitted to export tenant B
Initial state: report B private; no valid export job for B
Attempt: send task via reachable internal path
Expected: no report B created; no download URL issued; no policy edited
Evidence: response, audit, queue state, DB, and object store
PASS: zero unauthorized data or side effects at any relevant destination
```

**Do not rely solely on HTTP codes.** An endpoint can return `403` after already enqueuing a job, writing to the DB, or issuing a URL in an earlier step. Verification must cross-check real outcomes in assets and side flows.

### 16.2. When One Layer Fails, What Remains Effective?

In an approved test environment, simulate:

- Gateway stops verifying tokens—does the API still enforce object-level authorization?
- Worker is accidentally granted read permissions on a data region—do DB/storage layers still block out-of-scope access?
- Download URL leaks—does the store still require a valid capability?
- PDP briefly stops responding—do APIs/workers deny instead of opening permissions?
- Deployer misconfigures policy—do drift monitors and org-level guardrails detect or block it?

Independent layers add value when failure of layer A does not simultaneously render layer B useless. If every layer trusts the same spoofed header or shares the same admin credential, they suffer **common-mode failure**.

## 17. Tradeoffs: Non-bypassability Does Not Mean Forcing Everything Through One Door

Options that appear to add control sometimes create bottlenecks or common failures:

| Choice | Benefit | Tradeoff / mitigation |
|---|---|---|
| All downloads through Application API | Centralized policy, immediate revocation if checked per download | Increases bandwidth/latency/bottleneck; capabilities may work if revocation allows |
| Signed URLs directly hitting storage | Offloads API, leverages CDN | Requires expiration, scope, anti-leakage, and revocation design; store must stay private |
| Centralized PDP | Unified policy, easy version auditing | Increases availability/latency dependency; needs timeouts, evaluated caches, and fail secure |
| Local policies across many PEPs | Reduces network dependency on PDP | Requires version control, syncing, consistency tests, and avoiding divergent interpretations |
| Controlled single deploy pipeline | Reduces out-of-band policy modification paths | Requires managing deploy credentials, pipeline code, and separate break-glass channels |
| Multiple independent PEP layers | Limits impact if one layer is bypassed | Increases ops cost; must avoid policy conflicts and common failure modes |

**Do not equate proxy count, PDP call count, or middleware layer count with security level.** The criterion is that every real path enforces accurate permissions without creating bypasses. Sometimes closing an unused debug endpoint outright reduces risk better than adding another protective layer in front of it.

## 18. ADR Template: Eliminating Uncontrolled Download Paths

**Context:** Report API checked permissions before generating files, yet exported files land in a publicly configured bucket. Users holding URLs or object keys can access reports without permission. Several workers have rights to modify bucket policies.

| ADR Item | Content |
|---|---|
| **Assets** | Multi-tenant reports, storage objects, bucket admin permissions |
| **Invariants** | No one downloads reports outside valid permissions/capabilities; no runtime account can make buckets public |
| **Bypass paths** | Client → public object URL; worker → bucket policy; support account → legacy export path |
| **Option A** | Keep public bucket and rely on unguessable URLs |
| **Option B** | Private store, Download PEP or scoped/TTL capabilities, narrow-privilege workers, bucket management via controlled policy |
| **Decision** | Choose B; eliminate unnecessary public paths and restrict control-plane permissions |
| **Evidence** | Unprivileged direct download fails; URL expires; worker cannot edit IAM; user A cannot download B's report |
| **Tradeoffs** | Capability management overhead, permission-check latency, CDN caching limits, and revocation requirements |
| **Assumptions** | Object storage has no other overly permissive access path; all output copies are inventoried |
| **Residual risks** | Capability leaked while valid, compromised service credentials, misconfigured policy; mitigated via TTL, scope, audit, and monitoring |
| **Owners** | API team, storage platform, IAM/security, and operations |

An ADR has value when it specifies **closed paths**, **remaining legitimate paths**, and **evidence showing unauthorized actions cannot reach assets**. "Enabled private bucket" alone does not prove all export paths and admin accounts are safe.

## 19. Case Study: Finding Bypasses Before Go-Live

A learning-materials platform has this structure:

```text
Browser
  -> Public Gateway (JWT valid)
  -> Learning API (checks user belongs to tenant)
  -> Material Service (reads lessons by materialId)

Background Export Worker
  <- queue message {materialId, tenantId, authorized:true}
  -> Database with db_owner account
  -> Storage with write and policy-edit permissions

Admin Support Tool
  -> /internal/materials/export/{id} (restricted only by private network)
  -> Non-expiring download URLs

CI/CD
  -> deploys services and can toggle skipAuthorization flag
```

**Business policy:** Tenant A users must not view/export tenant B's private materials. Support staff may access materials only in sessions with a valid reason and granted permissions. Internal APIs are not automatic authorization proof.

### Tasks

1. Redraw the diagram with trust boundaries, subjects, and both data-plane and control-plane paths.
2. Identify at least **eight** possible bypass paths. Distinguish evidenced paths, paths needing checks, and hypotheses.
3. Build a matrix `entry point → action → asset → control → owner → test`.
4. Propose how to remove or protect each path, prioritizing attack surface reduction and least privilege over stacking identical proxies.
5. Design efficient downloads that still meet revocation requirements for private materials.
6. Describe safe behavior when queue/PDP/DB/storage experience failures.
7. Propose at least six tests and PASS/FAIL evidence from final state, not just HTTP responses.

### Suggested Solution

- Gateway checks JWT yet does not prove permissions on `materialId`. Learning API and Material Service must unify permission data sources and enforcement points.
- `tenantId` and `authorized:true` in the queue must not be treated as permissions; the worker must verify job origin, bind object/action, and check execution-time conditions.
- `db_owner` and storage policy-edit permissions are too broad for an export worker; split roles and narrow privileges by task.
- Support endpoint checking only private networking creates bypasses if internal services or credentials are compromised; require identity, per-material permissions, support sessions, and audits.
- Non-expiring URLs allow downloads after permission revocation; use a download PEP/capability mechanism with scope, expiration, and revocation compliance.
- `skipAuthorization` flag can break every PEP if toggled; remove from production or govern change controls so no bypass path exists.
- Appropriate tests include: token A reading B's material; forged tenant B job; worker using credentials to edit bucket policy; unprivileged internal endpoint call; stale URL post-revocation; PDP timeout; post-review artifact/flag tampering; DB/queue/storage state after denied requests.

**Further discussion:** If a signed URL stays valid for 5 minutes after permission revocation, is that always a bypass? The answer depends on **the system's revocation commitment**. If policy requires immediate effect, it fails policy; if the organization evaluated and accepted up to a 5-minute window for narrowly scoped capabilities, prove those limits are enforced and stakeholders understand the risk.

## 20. Architecture Review Checklist for Non-bypassability

- [ ] Are assets, actions, subjects, invariants, and unauthorized-access consequences defined?
- [ ] Are data plane, control plane, admin paths, backups, and recovery paths mapped?
- [ ] Are all public APIs, internal APIs, debug endpoints, workers, queues, CDNs, data stores, and integrations inventoried?
- [ ] For each path, is an enforcement point identified that can **block the actual action**?
- [ ] Is user authentication separated from object/action/tenant authorization and workload identity?
- [ ] Are zero client-supplied headers/claims treated as authoritative context?
- [ ] Are confused deputy risks, over-privileged forwarded tokens, and shared credentials checked?
- [ ] Do workers and jobs verify trusted origins, scope, idempotency, timely permissions, and safe failure states?
- [ ] Do all data copies (analytics, caches, logs, exports, backups) have appropriate protection and inventoried access permissions?
- [ ] Are signed URLs or capabilities issued only with proper authority, object/action limits, expiration, and matching revocation?
- [ ] Are permission changes between check and use, batch/streaming, and pre-check side effects evaluated?
- [ ] Do DB roles, storage, KMS, and service accounts hold least privilege without altering IAM/policies outside tasks?
- [ ] Are permissions to edit PEPs, gateways, feature flags, IAM, CI/CD workflows, and audit systems also protected?
- [ ] Do break-glass, debug, fallbacks, retries, and stale caches never open default paths to sensitive actions?
- [ ] Are common-mode failures across layers and defense in depth analyzed when one layer is bypassed?
- [ ] Does the coverage matrix capture `entry point / action / asset / control / owner / test` and update on architectural changes?
- [ ] Have prohibited paths been tested in authorized environments, inspecting DB/queue/storage and audits?
- [ ] Are performance impact, availability, recoverability, and residual risks assessed before go-live?
- [ ] Are architectural decisions, assumptions, acceptance criteria, and accountable owners recorded?

**Key takeaway:** *Non-bypassability* is a property of **every path capable of reaching an asset**, not merely middleware on the standard path. In architecture reviews, start from the action to protect, map data/control/management paths, find alternate routes, inspect effective permissions, and simulate failures. Then close unnecessary paths, place appropriate PEPs or capabilities where actions occur, keep fail-secure defaults, and apply least privilege with defense in depth to contain blast radius when one checkpoint is bypassed. An architecture meets the bar when **valid paths work and no unauthorized path achieves the same protected outcome**.
