# What is Economy of Mechanism?

## 1. Concept and Goals

**Economy of mechanism** is a secure design principle that encourages **keeping protection mechanisms as simple, compact, and easy to understand as possible**, while still fully satisfying security requirements. This is one of the classic system protection design principles commonly referenced in the work of Saltzer and Schroeder.

"Economy" here does not just mean saving money or minimizing lines of code. The core meaning is **avoiding the introduction of unnecessary states, decision branches, exceptions, mechanisms, and dependencies**, because every such element increases the effort required to prove that the system is actually secure. A design can be short yet hard to understand; a design with multiple components can still have clearer boundaries and be easier to verify.

For example: a document download service has the rule "users may only download documents belonging to tenants and projects to which they are authorized." If the system implements this rule with a clear policy API, enforced at every download path and backed by unauthorized-access tests, reasoning about it is relatively simple. If download permission is instead decided by **several headers, three environment variables, two middleware layers, a legacy cookie, an exception list, and an undocumented fallback mode**, the probability of having a policy bypass path increases.

**Ultimate goal:** having a mechanism small enough that development, security, and operations teams can accurately answer:

1. **Which assets** does this mechanism protect, and against **which threat scenarios**?
2. Which **trusted inputs** determine whether to allow or deny?
3. **How many execution paths** can reach the sensitive resource or action?
4. If the mechanism fails, **in which direction does the system fail**?
5. With which tests can valid and unauthorized behavior be **verified and proven**?

Economy of mechanism supports the goals of secure design: least privilege, secure defaults, defense in depth, attack surface reduction, and reviewing architectural decisions **before implementation**.

### 1.1. Not Synonymous with "Least Protection"

A system with only a password layer and no object-level permission check may be very concise, but it is **not** a good example of economy of mechanism. Removing a necessary control just to have less code is **leaving protection incomplete**, not making the mechanism simpler.

Conversely, a system that still has TLS, authentication, authorization checks, workload IAM, auditing, and backups—but where **each layer has clear responsibilities, clear inputs/outputs, and few special modes**—can both align with defense in depth and follow economy of mechanism.

| Decision | Looks Simple on the Surface | Proper Assessment Under the Principle |
| --- | --- | --- |
| Use a single `admin` account for all services | Fewer roles and easy to configure | Usually wrong: expands privileges and blast radius. |
| Disable authorization checks on "internal" endpoints | Reduces policy call count | Wrong if an unauthorized access path exists; creates hard-to-verify exceptions. |
| Define a single authorization check interface for all document download paths | Adds a small abstraction | Potentially good: reduces the number of ways the same policy is interpreted. |
| Separate worker accounts from the API account | Adds identities and policies | Potentially good: clarifies permissions and trust boundaries, reducing risk. |
| Use a proven cryptographic engine instead of writing a custom algorithm | Less custom code | Good: reduces the amount of mechanism to maintain and test in-house. |
| Skip auditing permission changes because it "does not affect functionality" | Fewer events | Wrong if auditing is a required protective and investigative control. |

The principle does not replace risk analysis. It helps **choose how to implement required controls in a way that leaves the fewest opportunities for error and is easiest to evaluate**.

## 2. Why Does Complexity Increase Security Risk?

Complexity creates many **state paths and interactions** that reviewers struggle to cover exhaustively. Security flaws do not only appear inside "security" code; they often lie where multiple components interpret a single decision differently.

### 2.1. Common Sources of Complexity

| Source | Example | Possible Consequences |
| --- | --- | --- |
| **Multiple authorization decisions** | Gateway, controller, worker, and database use inconsistent rules | An endpoint is bypassed or permissions are interpreted differently. |
| **Multiple configuration modes** | `legacy_mode`, `debug_mode`, `allow_unsafe`, multiple fallbacks | Unexpected permissive branches appear in production. |
| **Multiple sources of truth** | Roles in JWT, in cache, in DB, and in headers | Stale permissions or forged data are trusted. |
| **Overly complex state** | Workflow with many state transitions lacking clear guards | A path exists to jump directly to `APPROVED` or `EXECUTED`. |
| **Chained synchronous integrations** | Each request calls multiple check services with separate timeouts/retries | Cascading failures, reduced availability, difficulty handling fail-secure behavior. |
| **Manual operational exceptions** | "Admin only" bypasses verification or edits DB directly | Shortcuts that are hard to audit and revoke. |
| **Multiple legacy/new mechanism versions** | Checked endpoints and unchecked endpoints coexist | Legacy paths become bypass routes for new policies. |
| **Custom-built security code** | Inventing unnecessary crypto, token formats, or parsers | Hard to review subtle security properties. |

It is necessary to distinguish **essential complexity** from **design-induced complexity**. A multi-tenant system may genuinely need object-level authorization checks and state conditions. Those conditions cannot be removed just to keep an `if` function shorter. What we can do is make their **representation, enforcement points, and testing** clearer.

### 2.2. Trusted Computing Base (TCB)

The **Trusted Computing Base (TCB)** is the set of components on whose correct operation and preservation of necessary assumptions the security of the system depends. Depending on scope and threat model, the TCB may include permission enforcement code, system software, key management, the runtime platform, and related components.

Economy of mechanism aims to **shrink or simplify the portion that must be trusted and evaluated**. For example:

- Only a few modules are permitted to decrypt highly sensitive data, rather than every service holding the keys.
- Authorization logic resides in a managed mechanism with a clear contract, rather than multiple custom copies.
- Service identities are separated so a flaw in a worker does not automatically grant administrator privileges.
- Policy modification paths have separate permissions and reviews so business code cannot alter the rules protecting it.

**Reducing the TCB does not mean concentrating all privileges into a single superuser process.** A shared decision point can reduce policy duplication while simultaneously creating a dependency and single point of failure; enforcement must be kept where resources are accessed, privileges must be bounded, and recovery must be designed.

## 3. Trust Boundaries Are the Starting Point for Simplification

You cannot properly simplify a mechanism without knowing which paths it protects. A **trust boundary** is where data, identities, or privileges cross between trust domains. A flow may include the client, Gateway, API, background service, database, queue, object storage, and partners.

```mermaid
flowchart LR
    U["Learner / Client"]
    G["Gateway: TLS and authentication"]
    A["Document API: PEP"]
    P["Access Policy: PDP"]
    D[("Document Store")]
    W["Preview Worker"]
    Q[("Job Queue")]
    L[("Audit")]

    U --> G --> A
    A -->|"Permission query: subject/action/resource"| P
    P -->|"ALLOW or DENY"| A
    A -->|"Only when permitted"| D
    A --> Q
    Q --> W
    W -->|"Separate workload permissions"| D
    A -.-> L
    W -.-> L
```

The **PEP (Policy Enforcement Point)** is where decisions are enforced and invalid actions are blocked; the **PDP (Policy Decision Point)** is where policies are evaluated. They may reside in the same service or be separated. Whichever model is used, **every sensitive access path must enforce authorization**, including downloads, exports, batch jobs, workers, and admin APIs.

To simplify:

1. Identify where **each security decision** lives, who owns it, and which data sources it uses.
2. Eliminate redundant bypass paths so a resource does not have a protected "main path" and an unchecked "side path."
3. Standardize contracts between components: which tokens are trusted, which tenant is verified, and who decides object-level permissions.
4. Avoid uncontrolled duplication of policy logic while retaining **independent complementary controls** at appropriate layers.
5. Ensure that when a dependency fails, the rest of the system does not default to `ALLOW` or rely on client-asserted information.

A good architecture diagram does not need "as few boxes as possible"; it makes **attack paths, control points, and responsibilities** clearly visible.

## 4. Distinguishing Source Code Simplicity from Behavioral Simplicity

Counting lines of code, libraries, or services is not enough to conclude a design is more secure. Consider an example describing file access permissions.

### 4.1. Short but Dangerous Pattern

```python
# VULNERABLE Pseudocode: illustrates what NOT to do.
def download_file(request, file_id):
    if request.user.is_authenticated:
        return storage.download(file_id)
    raise Unauthorized()
```

The function looks concise but makes a flawed assumption: **being logged in equals permission to download any file**. If an actor knows someone else's `file_id`, they can download out-of-scope data. That is an example of Broken Object Level Authorization (BOLA/IDOR).

"Simplicity" here is merely **fewer conditions**, not an accurate representation of the security objective.

### 4.2. Explicit, Verifiable Pattern

```python
# Pseudocode: describes responsibilities and trusted data sources.
def download_file(request, file_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    # Tenant is a verified context, not taken directly from query/header.
    file = repository.find_scoped(
        file_id=file_id,
        tenant_id=actor.active_tenant_id,
    )
    if file is None:
        raise NotFound()

    decision = authorization.can(
        subject=actor,
        action="file:download",
        resource=file,
    )

    # UNKNOWN, ERROR, DENY, and missing-rule cases are never ALLOW.
    if decision is not True:
        raise Forbidden()

    audit.record_download(actor.id, file.id)
    return storage.download_by_id(file.storage_key)
```

The second snippet is longer, yet responsibilities are clear:

- **Authenticates** the subject and tenant from a trusted source.
- **Looks up the resource within the proper scope**, reducing cross-tenant access risk.
- **Checks permissions on the specific object**, not just a generic role.
- **Denies by default** when the policy does not explicitly return ALLOW.
- **Records sensitive actions** under a policy that does not disclose private data.

In a real implementation, query errors, auditing, download streaming, permission validity windows, caching, storage permissions, and export/preview paths must also be handled. The example does not claim that a single function by itself guarantees all security requirements; it clarifies a **security contract** that can be put under test.

### 4.3. Where Is Simplification Valuable?

| Safe to Simplify | Must Not Be Omitted |
| --- | --- |
| Consolidate permission names into a consistent vocabulary | Distinguish read, modify, bulk export, and delete when risks differ |
| Use a single authorization evaluation interface with clear parameters | Check object, tenant, and business state |
| Remove unused legacy endpoints | Paths required for recovery or legitimate business cases |
| Remove obsolete configuration flags | `deny by default` behavior when information is untrusted |
| Use proven cryptographic primitives and libraries | Key verification, nonces, key usage permissions, and error handling |
| Simplify the number of steps in a workflow | Maker–checker independence and required approval conditions |

## 5. Ways to Apply Economy of Mechanism

### 5.1. One Clear Responsibility per Control

A protection layer should have documented inputs, outputs, and decision scope. For example:

| Component | Primary Responsibility | Should Not Presume to Do |
| --- | --- | --- |
| **Gateway** | TLS, initial authentication, edge controls, and routing | Assume every user has access to every file in the database |
| **Identity service** | Verify principals, sessions, and claims/credentials per policy | Decide all business ownership relationships it does not manage |
| **Document API** | Resource authorization, tenant scoping, response filtering | Grant administrative database privileges to users |
| **Policy service/library** | Evaluate defined permissions and conditions | Infer `ALLOW` when relationship data is missing or errors occur |
| **Storage** | Enforce workload permissions, store and protect data | Trust `user_id` in a path as authorization proof |
| **Audit service** | Collect and protect access evidence per policy | Store tokens/passwords "in case debugging is needed later" |

**Clear responsibility boundaries** allow changing one component without accidentally altering policies elsewhere. However, this should not be taken to mean every responsibility must have its own microservice; over-splitting creates unnecessary network hops and operational configuration.

### 5.2. Prefer Proven Mechanisms

Security involves hard, error-prone problems such as cryptography, certificate validation, passwords, tokens, sessions, parsers, access control, and input validation. Inventing a new solution just because it looks simple can **increase the amount of security code requiring review**.

Practices to prioritize:

- Use TLS with supported libraries and configurations; do not write custom handshakes or disable certificate verification.
- Use appropriate password hashing algorithms/libraries; do not "encrypt passwords" to decrypt them later.
- Use appropriate IAM/workload identity and KMS/secret manager mechanisms instead of placing the same admin key in every service's config.
- Use policies/roles with clear semantics when supported by the framework; still verify privileges on the actual object at the business layer.
- Use proven serializers/parameterized queries and input-handling mechanisms for the technology stack in use.

**Using an off-the-shelf library does not make things automatically secure.** You must inspect supported versions, configuration, trust model, integration permissions, upgrade path, and actual runtime behavior tests.

### 5.3. Reduce Unnecessary States and Exception Paths

An approval workflow may have states `DRAFT → PENDING → APPROVED/REJECTED → EXECUTED`. Adding extra branches such as `TEMP_APPROVED`, `ADMIN_OVERRIDE`, `LEGACY_APPROVED`, and `AUTO_APPROVED` without vetted semantics makes proving SoD and fail-secure behavior difficult.

Simplify toward:

1. Documenting **all valid states** and allowed transitions.
2. Placing a unified guard on state transitions that share the same conditions.
3. Removing API paths that allow directly updating server-owned fields.
4. Clearly defining emergency exceptions with an owner, expiration, auditing, and reconciliation.
5. Testing invalid edges and dependency failures; never jump into an effectful state when evidence is missing.

"Fewer states" is only valid if it still captures necessary business and risk distinctions—for instance, `APPROVED` differs from `EXECUTED`: one records authorization to act, while the other has already produced side effects.

### 5.4. Reduce Configuration Modes and Use Secure Defaults

Flags such as `skip_auth`, `verify_tls=false`, `admin_mode=true`, and `allow_everything_on_timeout` can create dangerous branches that are easily re-enabled by accident.

Classify them as:

- **Mandatory security configurations** that cannot be disabled in production, or only changed through an approved risk process.
- **Toggleable features** where every state still preserves resource controls and data protection.
- **Diagnostic modes** that are isolated and do not expose secrets or open access to real data.
- **Exceptions** with resource limits, an accountable owner, a reason, and an expiration.

Each new flag multiplies the behavioral combinations that must be tested. Four independent Boolean flags can theoretically create up to **16 configuration combinations**; adding two more creates **64 combinations**. Not every combination is valid or used, but the example shows why configuration branches must be constrained, supported configurations declared, and effective configurations verified.

### 5.5. Limit Permissions and Scope of Processed Data

Simplification is not only about code. A workload that only reads one queue and writes to one storage prefix is usually easier to evaluate than a workload with access to every database, secret, and network port.

Least privilege and resource boundaries create a **smaller trust contract**:

- Each worker has its own task-specific identity.
- Permissions on databases, queues, and object storage are granted by action and resource.
- Services that do not need the Kubernetes API do not mount a service account token automatically.
- Unnecessary personal data is not collected or copied.
- Debug endpoints, test ports, and demo accounts are disabled in real environments.

This reduces both the **attack surface** and the number of safety cases to examine.

## 6. Architecture Example: From Multiple Check Paths to One Consistent Permission Contract

Suppose an application supports downloading course materials via REST, GraphQL, temporary download links, batch export, and a Preview Worker. The initial design is:

- REST checks the `student` role, without checking course enrollment.
- GraphQL only checks `isLoggedIn`.
- Temporary download links are issued by an endpoint that lets callers pass `tenant_id` freely.
- Batch export runs with an admin account and does not invoke business policy.
- The worker receives `file_id` from the queue and downloads the file without verifying an authorized job.

There are **five interpretations of document download permission**, meaning multiple bypass paths. Adding one more "extra blocking" middleware does not automatically resolve the inconsistency.

### 6.1. Design Objective

> **OBJ-DOC-01:** Every path that reads or exports private documents must permit only subjects authorized for the specific resource within a verified tenant; when permission cannot be determined, neither data nor authorizing URLs are issued. Workloads only have capabilities within the scope of their authorized task.

Redesign around a single **authorization check contract**:

```text
authorize(
  verified_subject,
  action,
  resolved_resource,
  trusted_context
) -> ALLOW | DENY | ERROR

Enforcement rules:
- Only an explicit ALLOW permits proceeding.
- DENY or ERROR produces no sensitive side effects.
- Resource and tenant come from verified sources.
- No channel has a bypass path when accessing the same resource.
```

This is a *contract*, not necessarily a central service. REST, GraphQL, export, and temporary link adapters can use the same reviewed library or engine; the actual enforcement point must still validate the object and context.

### 6.2. New Flow Design

```mermaid
flowchart TD
    REST["REST / GraphQL / Export"]
    API["Document API: PEP"]
    RULE["Policy contract"]
    DB[("Metadata + permissions")]
    BLOB[("Private object storage")]
    JOB["Authorized job record"]
    QUEUE[("Queue")]
    WORKER["Preview Worker"]
    AUDIT[("Audit")]

    REST --> API
    API --> DB
    API --> RULE
    RULE --> DB
    API -->|"ALLOW: serve data / scoped URL"| BLOB
    API -->|"Create authorized job"| JOB
    JOB --> QUEUE
    QUEUE --> WORKER
    WORKER -->|"Verify job/tenant/workload permission"| JOB
    WORKER -->|"Scoped access"| BLOB
    API -.-> AUDIT
    WORKER -.-> AUDIT
```

**Important:** The queue is not a source of truth for permissions. If forged or duplicate events occur, the worker needs to verify that the job is valid and its workload identity does not have permissions exceeding storage scope. Signed URLs only grant access within a specific scope, operation, and duration; anyone holding the URL can use it until expiration or platform-level blocking, so sharing and revocation risks must be considered.

### 6.3. Before/After Comparison Matrix

| Characteristic | Distributed, Inconsistent Design | Economy of Mechanism Design |
| --- | --- | --- |
| Source of permission | Per-endpoint roles, headers, and custom logic | Verifiable identity, relationship, and resource sources |
| Permission contract | Multiple inconsistent names and semantics | Permissions/actions and decisions with unified meaning |
| Enforcement points | Some paths bypassed | Every sensitive path has a clear PEP |
| Workload accounts | One shared admin credential | Task-specific credentials, narrow scope |
| Policy failure | Some paths allow on timeout | Deny or fail safely, with operational signals |
| Export resources | Can pull an entire tenant unchecked | Only approved and audited scope |
| Testability | Many hidden scenarios, hard to enumerate | Matrix of actor/action/resource and entry paths |
| Cost of policy change | Edit many places, easy to drift | Update policy per contract, regression-test adapters |

This is a **reduction in behavioral and permission complexity**, not necessarily fewer services. Compatibility, latency, and reliability of shared policy dependencies still need to be checked.

## 7. Defense in Depth Does Not Conflict with Economy of Mechanism

A common concern: if economy of mechanism encourages simplicity, should protection layers be removed to avoid a complex architecture? The answer is **do not remove a layer merely because it is a layer**.

**Defense in depth** calls for multiple complementary controls so one failure does not collapse the entire defense. **Economy of mechanism** calls for each needed control to be **clear, small, and easy to audit**, without pointless functional overlap. Evaluate based on risk and failure modes.

| Situation | Are Multiple Layers Valuable? | How to Reduce Complexity |
| --- | --- | --- |
| API checks object permissions and DB credential can only read one view | Yes: constrains risk via two distinct mechanisms | Clear API contract, DB privileges, data scope, and negative tests |
| Three middlewares all check the same client-sent `X-Admin` header | No: all trust an untrusted source | Drop self-asserted source; verify identity and permissions via one proper policy |
| TLS from client to Gateway and TLS/mTLS between services | Yes if the threat model requires protecting trust legs | Standardize cert issuance/rotation, peer verification, and observability |
| Two WAF systems with duplicate rules, no owner, and no false-positive tracking | Uncertain: can add confusion and misblocks | Define each layer's role, merge duplicate rules, keep valuable layers |
| Auditing and backups alongside access control | Yes: supports detection, investigation, and recovery | Minimize logged data, restrict log access, clarify retention/restore |

A design should only be called "simpler" after examining **protective capability, failure scope, dependencies, operability, and recoverability**, not just by looking at a diagram with fewer components.

### 7.1. Watch Out for Shared Failure

If multiple layers rely on the same unverified JWT claim, a stale permission cache, or a misconfigured policy engine, they can fail together. Simplification should expose **common points of dependency** and choose compensating controls aligned with risk.

For example, the API checks objects via a policy engine while the DB account is restricted to a specific set of tables/views; if the API is compromised, the DB account should not also have permissions to modify IAM or delete backups. The two layers serve different responsibilities and provide relatively independent boundaries.

## 8. Process for Applying the Principle in System Design

### Step 1. Document Assets, Threat Scenarios, and Security Requirements

Do not start with "let's reduce the number of services." State sensitive assets, actors, allowed actions, impact of data exposure/modification/deletion, and non-negotiable protection requirements.

Example: *Learners may only view submissions belonging to them or validly shared with them, and cannot download submissions from another tenant even if they know the ID or URL.*

### Step 2. Map All Data Paths and Enforcement Points

Diagram client → Gateway → API → service → database/storage, including workers, queues, webhooks, jobs, exports, admin paths, and CI/CD. Mark trust boundaries, authentication points, and authorization enforcement points.

Catalog paths capable of causing **the same side effect**. If multiple endpoints can modify a security state, cleaning up one endpoint while missing another does not make the system secure.

### Step 3. Inventory Duplicated Decisions and Mechanisms

Locate existing ways of deciding permissions, validating inputs, issuing tokens, accessing secrets, handling errors, and recording audits. For each mechanism, ask:

- What distinct risk does it mitigate?
- Does it use the same information source with different interpretations?
- Is any resource allowed to bypass via legacy/debug configuration?
- Can a clear contract be used without introducing a shared single point of failure?
- Must multiple independent layers be preserved to contain blast radius?

### Step 4. Simplify the Contract and Permission Scope

Define permissions, resources, conditions, `ALLOW/DENY/ERROR`, fail-secure rules, and owners. Remove redundant modes, constrain unvetted states, and reduce wildcard permissions.

**Policy-as-code** or a shared interface can manage decisions, but enforcement must remain right where resources are accessed. "One central policy" will not solve the problem if an endpoint still has a path around the PEP.

### Step 5. Use Secure Default Configurations

Before accepting real traffic or data, new resources need least privilege, unnecessary public access locked down, policy-compliant encryption/transport protection, and clear error handling.

Inspect every exception explicitly. Any `skip_auth` and `allow_on_error` in real environments must be treated as danger indicators; never assume they will "never be turned on."

### Step 6. Prove with Positive, Negative, and Failure Tests

Tests must show both that **valid tasks succeed** and that **unauthorized paths are blocked**. Do not only test the policy function; test API routes, exports, queues, workers, and final state updates.

Test scenarios where the policy engine does not respond, credentials are revoked, resources change tenants, states change concurrently, events repeat, and input data is missing or untrusted. Verify no side effects occur on denial.

### Step 7. Measure Operational and Maintenance Burden

Track p95/p99 authorization check latency, dependency failures, inconsistent configurations, unverified access paths, log volume, noisy alerts, and effort to change policies. When adding new features, assess the risk of creating another bypass path before release.

If an improvement reduces component count but leaves operations unable to diagnose failures or identify permission approvers, it may be **simple on a diagram yet complex in practice**.

## 9. How to Measure Whether a Design Is Truly Simpler

There is no single standard "economy of mechanism score" applicable to every system. A set of **quantitative and qualitative** signals can compare before/after designs within the same scope.

| Signal | How to Observe | Warning Signs |
| --- | --- | --- |
| **Number of places able to grant access to sensitive resources** | Inventory APIs, jobs, admin tools, DB procedures | Undocumented paths or paths without a PEP exist. |
| **Number of data sources deciding permissions** | Map sources of roles, owners, tenants, relations, caches | Sources conflict or accept self-asserted client claims. |
| **Number of special modes and fallback branches** | Audit config flags, legacy modes, error handling | Production branches bypass checks or return `ALLOW` on error. |
| **TCB scope and privileges** | Inventory services able to decrypt or alter IAM/DB | Too many services or people hold needlessly broad permissions. |
| **Test coverage** | Matrix of actor × action × resource × entry path | Only UI or happy paths tested; unauthorized cases missing. |
| **Latency and availability under failure** | Tracing policy calls, timeouts, dependencies, p95/p99 | A new dependency causes cascading failure or unsafe fallback. |
| **Cost of policy change** | Number of places edited, review time, regression count | One change requires editing multiple inconsistent copies of logic. |
| **Auditability** | Ability to explain why allow/deny happened and who changed policy | Unclear owner, missing logs, or untrustworthy logs. |

**Fewer lines of code** can be a good outcome, but it is not a security KPI on its own. You must explain why protection is equivalent or better after the change. Nor should mandatory layers be removed merely to make a diagram look "clean."

### 9.1. Example Comparison with Clear Criteria

Suppose the old design had six document read paths, three rule sets, and two bypass flags, while the new design has six paths sharing one authorization evaluation contract, one verified ownership data source, and zero production bypass flags.

You can report:

- **Business paths:** still six, with no loss of functionality.
- **Permission decision sources:** three interpretations → one consistent contract.
- **Check-bypass flags:** two → none remaining on production paths.
- **Tests:** previously only checked logged-in user; now cover cross-tenant access, unauthorized objects, expired URLs, forged events, policy timeouts, and revocation checks.
- **Operational cost:** measure p95/p99, PDP errors, and denied events to verify new impact.

A good conclusion is not "reduced three to one, therefore definitely secure." A good conclusion is **there are fewer interpretations and bypasses, and tests confirm that critical protective conditions are still enforced**.

## 10. Risks of Oversimplification

Some designs labeled "minimal" actually ignore important distinctions.

### 10.1. Using Overly Broad Roles to Avoid Managing Permissions

Having only `admin` and `user` keeps an RBAC model short, but when someone only needs to publish grades for an assigned class, the system may force granting `admin`. A better design pairs stable roles with resource/tenant bindings and uses business conditions when needed, avoiding per-record role explosion.

### 10.2. Using One "Security Gateway" for Everything

A gateway can handle authentication and edge controls, yet typically lacks knowledge of per-object ownership in the database. If the backend trusts that any request past the Gateway is allowed to do everything, BOLA flaws remain. A centralized decision point can help, but **the PEP at the resource-owning component** still needs to check actions in the proper context.

### 10.3. Removing Exception Handling to Have Fewer Branches

If code does not handle timeouts from KMS or the policy engine, the system may return uncontrolled errors or fall into dangerous fallbacks. Minimal branching **must include fail-secure error behavior**, distinguishing valid states from unverifiable states.

### 10.4. Writing Custom Cryptography or Tokens Because It Is "Lighter"

A homegrown algorithm may take only a few lines yet lack critical security properties. Secure designs typically use vetted primitives, libraries, and protocols while minimizing custom logic around them.

### 10.5. Concentrating All Privileges and Secrets in One Place

A "master security service" can centralize configuration, but if it can use every key, modify every policy, and read every tenant, compromise impact is huge. Functional, administrative, and decryption privileges should be separated when the threat model calls for it; monitor and build redundancy for shared dependencies.

### 10.6. Dropping Logs/Backups Because They Are Not on the Main Flow

Auditing and backups are often outside synchronous responses, yet are essential for detection, investigation, and recovery. True economy means **logging sufficient needed evidence without logging secrets; keeping proper backups without letting every account delete them**, rather than eliminating the ability to detect and recover from incidents.

## 11. Detailed Scenario: Approving Production Permission Changes

An organization has a workflow for production IAM changes. The process requires a proposer to create a change, an independent reviewer to approve it, and a pipeline to execute the exact approved policy.

### 11.1. Complex and Hard-to-Verify Design

- The UI shows an `Approve` button only to reviewers, yet a `PATCH /requests/{id}` endpoint still updates `status`.
- Two services independently check "reviewer differs from maker" using two different ID types.
- The pipeline accepts policies directly from the request instead of the approved snapshot.
- An `emergency=true` flag bypasses checks without user or time restrictions.
- The pipeline's service account has permissions to modify IAM across all environments.

The diagram may show only a few services, yet multiple **ways exist to reach a dangerous outcome** without genuine approval.

### 11.2. Controlled Simplified Design

Define an easily verifiable invariant:

> Production IAM deployment is permitted only with a valid approval from an independent principal, bound to a specific `policy_digest`, environment, permission set, and revision; the executor runs only that snapshot. If any condition is missing or unverifiable, no IAM change occurs.

Design:

1. Store requests and immutable policy snapshots by revision.
2. One `approve` command guarded by reviewer permissions, independence check, environment, and digest.
3. Disallow clients from directly updating status and approval fields.
4. The pipeline can only read approved snapshots and has IAM scope restricted per environment.
5. Emergency operations follow a separate break-glass procedure with expiration, alerting, auditing, and post-review.
6. Logs record actor, revision, decision, approver, and outcome, without tokens or secrets.

### 11.3. Key Test Cases Table

| Case | Required Outcome |
| --- | --- |
| Request creator calls approval endpoint directly | No valid approval and no IAM change. |
| Reviewer outside production scope approves | Rejected. |
| `policy_digest` changes after approval | Forces a new revision or blocks deploying the change. |
| Pipeline receives forged `Approved` event | Does not execute without valid durable state/approval. |
| Concurrent approve and policy-edit requests run together | Never combines an old revision's approval with a new payload. |
| Policy service does not respond | Does not bypass checks or deploy without sufficient evidence. |
| Valid break-glass activation | Strictly within scope, time-bounded, audited, and reconciled. |
| Worker attempts IAM change outside scope | Denied by the IAM platform. |
| Valid deployment by independent reviewer | Succeeds and deployed digest is traceable. |

**Lesson:** instead of bolting scattered checks onto an ambiguous process, create a **small, explicit invariant contract** and ensure every path causing side effects obeys it. This combines economy of mechanism with SoD, least privilege, and defense in depth.

## 12. Hands-On Exercise: Minimizing Mechanism Without Reducing Protection

A learning platform has a certificate issuance service. Learners complete a course, instructors confirm results, `Certificate API` creates certificates, and `Delivery Worker` sends emails. The legacy system has:

- `GET /certificates/{id}` only checks login status.
- `GET /legacy/download/{id}` skips tenant checks to support an old app.
- `POST /certificates/issue` allows clients to send `verified=true`.
- Two services hold the same certificate signing key in environment variables.
- `Delivery Worker` has write/modify permissions on all certificates.
- Three flags—`legacy`, `debug`, `skip_validation`—can be enabled independently.
- Audits log raw tokens for tracing convenience.

**Tasks:**

1. Identify at least **seven points making the TCB/attack surface larger than necessary**.
2. Write one security objective for issuance and one objective for certificate download.
3. Propose how to unify the contract and permission verification without breaking legitimate learner functionality.
4. State layers that **must not be removed** even if they lengthen the architecture.
5. Write three negative tests, one failure test, and one test verifying that both download paths enforce the same policy.
6. Choose three metrics to evaluate the new design after deployment.

### Suggested Answers

| Issue | Improved Design | Evidence |
| --- | --- | --- |
| Primary download endpoint checks login only | Check permissions on certificate, tenant, and owner | User A cannot retrieve User B's private certificate. |
| Legacy endpoint skips checks | Remove or route through the same PEP, or apply equivalent policy | Both download paths reject wrong-tenant access. |
| Client asserts `verified=true` | Verify completion proof from trusted business source | Client forging the claim cannot self-issue. |
| Two services share signing key | Narrow services permitted to sign, manage keys, and separate privileges | Worker cannot forge new certificates. |
| Worker can modify all records | Grant read-only access to delivery jobs and issued files | Worker cannot update or issue certificates. |
| Three flags with many combinations | Reduce supported modes, ban validation bypass in production | New config disallows `skip_validation` on real data. |
| Audit logs raw tokens | Log filtered actor/action/resource/outcome with retention | Test confirms fake token never appears in logs. |

**Issuance objective:** only an authorized component signs/issues certificates based on verified completion records; learners cannot self-generate valid certificates via client parameters. **Download objective:** users may only download certificates validly shared with them or intentionally public, and cannot download private certificates from another tenant.

**Negative tests:** User A downloads B's certificate; client sends `verified=true` before completion; worker attempts to sign/modify a certificate. **Failure test:** completion verification service unavailable does not auto-issue certificates. **Comparing two download paths:** same identity/resource yields the same authorization decision regardless of endpoint name.

**Metrics:** negative permission test pass rate, count of remaining check-bypass configurations, p95 issuance/download latency, and number of services authorized to use the signing key. Select at least three indicators with clear owners and collection methods.

## 13. Architecture Review Checklist for Economy of Mechanism

- [ ] Assets, threat scenarios, and security objectives were defined before selecting mechanisms.
- [ ] Data paths and trust boundaries from client to API, worker, queue, database, storage, and partners are mapped.
- [ ] Each control has clear responsibilities, an owner, trusted data sources, and fail behavior.
- [ ] Every path accessing or modifying sensitive assets has a corresponding permission enforcement point.
- [ ] No legacy/debug/admin endpoint bypasses checks without a controlled exception design.
- [ ] Default configuration does not auto-grant broad permissions, expose data publicly, or turn `ERROR` into `ALLOW`.
- [ ] Authorization logic uses consistent semantics/permissions, not client-asserted roles or tenants.
- [ ] Custom-built code for crypto, tokens, sessions, and parsers is minimized where suitable proven libraries/mechanisms exist.
- [ ] Workflow states, transition guards, and side-effecting actions are explicitly documented without arbitrary shortcuts.
- [ ] Workload, database, secret, key, and CI/CD permissions are scoped to tasks, not pooled into shared credentials.
- [ ] Independent controls providing defense-in-depth value are preserved, not removed merely to cut layer count.
- [ ] Positive tests, negative tests, and failure tests cover critical entry paths and boundaries.
- [ ] Procedures exist to revoke permissions, update policies, check drift, and recover when security dependencies fail.
- [ ] Metrics on errors, latency, excess privileges, change cost, and audit evidence are tracked post-deployment.
- [ ] Residual risks and shared dependencies are documented for decision-makers with authority.

**Conclusion:** Economy of mechanism does not demand that a security system have "as few components as possible." The principle requires **mechanisms simple enough to explain, evaluate, test, and operate**, while essential protective conditions remain enforced at the proper trust boundaries. By eliminating redundant paths, conflicting policies, and excess privileges, engineering teams can reduce the attack surface while preserving defense in depth and resilience against errors or incidents.
