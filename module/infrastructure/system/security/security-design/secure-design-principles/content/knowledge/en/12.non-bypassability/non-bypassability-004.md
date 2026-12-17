# Do Not Trust Internal Endpoints by Default

## 1. The Problem: "Internal" Does Not Mean "Authorized"

**Non-bypassability** is a design property requiring every path to sensitive assets and operations to pass through mandatory security controls. When a service exposes both a public API and **internal endpoints**, internal paths **must not be automatically trusted simply because of their URL path name, network address, private DNS, listening port, or deployment location**.

In a learning system, the public API `POST /api/grades/publish` may require authentication, grade-publishing permission, and approval. However, if `POST /internal/grades/publish` allows changing state in the database without checking identity and permissions because "only other microservices can call it," an attacker compromising one workload, exploiting SSRF, or accessing the origin directly can bypass the entire workflow.

The key point is not that every internal endpoint must use the exact same *user login mechanism*. **The key point is that each endpoint must verify the exact identity and authority of the calling subject, for the exact action and resource, on every path to side effects.**

An internal endpoint might be designed to allow only `grade-worker-prod` to execute approved jobs. In that case, it must check at least:

- The call comes from a **verified workload identity**, not merely from the internal network.
- That workload holds the required **permission** for the specific action.
- The job or record has been **authorized** and is in an **allowed state**.
- **Tenant, resource scope, revision**, and business conditions are valid.
- If any check cannot be verified, the system **does not proceed using default privileges**.

### 1.1. Lesson Objectives

After this lesson, learners will be able to identify bypass paths via internal APIs, trust boundaries, direct-to-origin calls, service-to-service calls, queues/workers, and administrative ports; distinguish authentication from authorization; design appropriate controls for both users and workloads; and build a test matrix to block bypasses before deployment.

This is a direct application of **least privilege**, **secure defaults**, **defense in depth**, **complete mediation**, and **fail securely** in real-world architecture.

## 2. What Is an Internal Endpoint, and Where Can It Be Accessed From?

An **internal endpoint** is an interface intentionally built for a limited set of callers, such as services in the same cluster, background workers, operational systems, or admin tools. The word "internal" describes **intended usage and expected deployment boundary**, not proof that every caller able to reach it is authorized.

Examples:

| Endpoint type | Legitimate purpose | Risk if trusted by default |
| --- | --- | --- |
| `/internal/grades/recalculate` | Worker recalculates grades per approved job | Any caller alters grades or crosses tenant boundaries. |
| `/internal/users/disable` | Admin system disables accounts | Compromised workload can lock out other accounts. |
| `/admin/config/reload` | Operations applies configuration | Internal caller alters security policy. |
| `/health`, `/ready` | Workload status probes | Endpoint leaks sensitive data or accidentally triggers operations. |
| `/metrics`, `/debug`, `/actuator` | Observability, diagnostics | Exposes endpoints/credentials/state, or even privileged operations. |
| `/internal/export/run` | Worker exports approved reports | Export skips tenant, scope, or original request checks. |
| Microservice RPC | Controlled business function calls | Identity/claims from upstream service trusted without verification. |
| Queue/job handlers | Receives asynchronous processing requests | Forged/duplicate/wrong-version messages cause side effects. |

Actual access paths can include:

1. **Compromised legitimate service:** one backend can call another backend's internal endpoint.
2. **Server-Side Request Forgery (SSRF):** a server-side feature is abused to send requests to internal addresses unreachable directly by an attacker.
3. **Misconfigured ingress, load balancer, reverse proxy, or firewall:** origin/internal ports unintentionally exposed externally.
4. **Admin/operational paths:** operators, scripts, CI/CD, bastions, or support tools with internal connectivity.
5. **Multi-tenant applications sharing infrastructure:** unauthorized workloads/tenants share network paths to the service.
6. **Containers, pods, or co-located hosts:** localhost, loopback, or shared network namespaces mistaken for proof of a safe caller.
7. **Legacy content and alternate paths:** legacy routes, old API versions, batch imports, webhooks, GraphQL resolvers, or cron jobs.
8. **Queue/event operations:** no HTTP call needed to trigger the same sensitive action.

**Stronger design assumption:** attackers may know endpoint names, network paths, and schemas, and may control a low-privilege component inside the system. Controls must constrain improper actions **even when this assumption holds**.

## 3. Trust Boundaries: Why Private Networks Are Not Identities

Private networks, Kubernetes namespaces, VPCs, subnets, and service discovery help **reduce exposure surface**. However, permission to connect to a TCP port is not permission to read/modify a business resource. Reachability and authorization must be evaluated separately.

```mermaid
flowchart LR
    U["Internet / users"]
    G["Gateway / WAF / TLS"]
    API["Learning API"]
    AUTH["AuthZ policy + resource context"]
    B[("Grade DB")]
    W["Conversion Worker"]
    I["Internal grade command"]
    O["Ops / CI-CD"]

    U --> G --> API
    API --> AUTH
    API -->|"Authorized flow"| I
    W -->|"Only if permitted"| I
    O -->|"Controlled administration"| I
    I -->|"Check permissions + state"| B
    W -.->|"Path requiring control"| B
```

Diagram illustration: even though the Gateway is the Internet boundary, **Learning API → internal command**, **worker → internal command**, and **ops → internal command** are all subsequent authorization boundaries. Connecting over a private network does not make access control at these boundaries redundant.

### 3.1. Concepts to Keep Separate

| Concept | Question answered | What it does not prove |
| --- | --- | --- |
| **Network reachability** | Can the caller connect to the IP/port? | Whether the caller has rights to the business resource. |
| **mTLS / service authentication** | Does the peer have a verified service identity? | Whether that service is allowed to execute every action. |
| **User authentication** | Who is the user, and is the session valid? | Which records the user is allowed to operate on. |
| **Authorization** | Which subject may perform which action on which resource/context? | That input data is automatically valid or policy is always correct. |
| **NetworkPolicy / firewall** | Which flows are allowed across the network per rules? | That the application checked tenant or workflow state. |
| **Audit / logging** | Which actions occurred or were denied? | That an improper action was blocked before impact occurred. |

A valid service identity can be **abused by an attacker who compromised that exact service**. Therefore, **the permissions and impact scope of service accounts must be restricted**, rather than stopping at mTLS verification.

### 3.2. Do Not Trust Network Names or Service Names as a "Role"

Conditions like `if source_ip is private`, `if host == localhost`, self-declared `if caller_service_name == "trusted"` via headers, or `if request.path.startswith("/internal")` do not establish trusted authorization proof.

- Private IPs can be shared by many workloads; NAT/proxies can alter source addresses.
- A client-sent header like `X-Service-Name: grade-worker` can be spoofed unless stripped and re-issued by an authenticated proxy.
- Loopback merely describes a connection path inside a network namespace; any process allowed to connect to listeners in that namespace can send requests.
- Internal DNS helps locate services, not prove a caller is authorized.
- Network isolation configuration can be changed, misconfigured, or fail to apply as assumed.

**Network filtering is a supplementary defense layer, not a business credential.**

## 4. Identifying a Gateway Bypass

Consider a system with two paths to the same functionality:

```text
User → Gateway → /api/reports/export
                        │
                        ▼
                 Report Service → data
                        ▲
                        │
     internal caller → /internal/reports/export
```

On the public path, the Gateway checks tokens and rate limits; Report API verifies export permissions per tenant. On the internal path, the service exposes `run_export(tenant_id, report_ids)` and assumes only a legitimate job scheduler can call it.

A flaw occurs if the internal handler **does not verify the caller**, or fails to cross-check the job against an authoritative source. Then an attacker who knows the endpoint or controls a reachable workload can trigger unauthorized exports.

### 4.1. Where Protection Structure Splits in Two

| Design aspect | Path via Gateway | Easily overlooked internal path | Fix |
| --- | --- | --- | --- |
| **Authentication** | User token verified | Trusts only private IP or self-declared header | Verify appropriate workload identity/credentials. |
| **Action authorization** | Requires `report:export` | Internal assumed allowed to export | Check caller/job permissions at the service. |
| **Tenant scope** | Tenant from verified identity | Accepts `tenant_id` straight from body | Bind to job and resource tenant from DB. |
| **Rate/usage controls** | Per-user limits exist | Internal has no quota/guard | Set workload-appropriate quotas/business limits. |
| **Audit** | Records requester | Records only container name | Record initiating actor, workload identity, job, and outcome. |
| **Side effects** | Creates only approved exports | Calls worker directly to write file | Executor verifies job state and permissions. |

Not every Gateway layer needs to be mechanically duplicated inside services. However, critical conditions such as **resource, state, and scope authorization** must be enforced where no bypass exists, or upheld by an effective contract across every entry path.

### 4.2. "Passed Through Gateway" Only Counts When Proven

If a Gateway forwards identity context to the backend, the backend must understand **the trust constraints** of that context:

- Is it guaranteed the backend receives context only from the authenticated Gateway, rather than identical headers from a direct caller?
- Are client-sent identity headers stripped before the Gateway attaches trusted context?
- Does the backend verify the Gateway's peer identity or apply equivalent ingress controls?
- If the service still has an internal path, does it enforce separate identity and permission checks?
- Is a worker request treated as a user request or an authorized workload action?
- When the Gateway is unavailable, is any `debug_allow` or `bypass_auth` path accidentally opened?

If the origin of an identity context cannot be proven, it must never be used as an `ALLOW` condition.

## 5. Designing Security Objectives for Internal Endpoints

A testable objective should state **who – does what – on which resource – under what conditions – with what evidence**.

Example:

> **OBJ-INTERNAL-01:** Any call modifying grades, including via internal APIs, is executed only by a workload identity authorized for the specific action, bound to an approved job belonging to the exact tenant and revision; when caller authentication, permissions, or job state cannot be determined, no grades are modified.

This objective is stronger than "internal API listens only on port 8081" because it describes behavior that must hold **even if the endpoint becomes reachable from an unintended component**.

A control declaration template:

```text
Protected asset: grade records
Entry points: public API, internal RPC, queue handler, admin tool
Caller identity: verified user OR verified workload
Action: grade:recalculate
Resource scope: tenant, class, grade set, job revision
Authorization source: policy + approved job record
Trust boundary: Gateway → API; worker → internal API; API → DB
Failure behavior: no write if identity, policy or job cannot be verified
Audit: initiating actor, effective workload, resource, policy decision
Evidence: negative/failure tests on every path
```

### 5.1. Selecting Enforcement Points

The **Policy Enforcement Point (PEP)** blocks actions when conditions fail; the **Policy Decision Point (PDP)** evaluates policies. A PEP can live inside a service handler, shared library, sidecar, or suitable protective component. However, for **object/business-level permissions**, the component owning the data usually needs to participate because the Gateway may not know which tenant owns `grade_id` or what state a job is in.

A viable division of roles:

- **Gateway/ingress:** limits public exposure, edge authentication, traffic shaping, and controlled forwarding of identity context.
- **Service-to-service layer:** verifies workload identity, restricts which callers may invoke the API, and protects connections per threat model.
- **Business service:** authorizes action/resource, tenant, workflow state, revision, and job authorization rights.
- **Database/storage:** restricts service credential privileges, avoiding shared admin accounts.
- **Audit/monitoring:** stores evidence and detects anomalous behavior.

Each layer holds **relatively independent responsibility**. Do not add two layers checking the exact same spoofable header and call it defense in depth.

## 6. Workload Authentication and Service-to-Service Authorization

Internal APIs are often called by **machine identities** rather than human users. Architectures should resolve both the direct caller's identity and the person/task that initiated the chain of actions.

### 6.1. Types of Caller Evidence

| Evidence | Strengths | Cautions |
| --- | --- | --- |
| **mTLS with workload identity** | Authenticates peer when certificates are issued and validated under proper policy | A legitimate service can still call out-of-scope actions; cert rotation/expiry must be managed. |
| **Service access token** | Can carry audience, scope, expiry, and issuer | Must verify signature, audience, scope, and expiration; leaked tokens remain usable within scope. |
| **Platform workload identity** | Avoids sharing static credentials when properly deployed | Each platform has distinct semantics; do not infer tenant/action automatically. |
| **Short-lived job-scoped capability** | Binds permissions to specific resource/action | Protect tokens and bind job/version/anti-replay; do not issue overly broad privileges. |
| **Network policy** | Restricts connection paths | Does not replace authentication and business authorization. |

A design example: `conversion-worker-prod` may call `preview:generate` for a validly created job, but lacks permission to call `grade:publish` or `user:grant-admin`. If the worker is compromised, the attacker should not inherit platform-wide privileges.

### 6.2. Service Authentication Does Not Replace Initiator Permissions

Suppose user A creates a report export job. Worker W is authorized to run valid export jobs. Two conditions must be examined:

1. **Is W authorized to execute this job type?** Proven via workload identity and service authorization.
2. **Was this job initiated by an actor authorized on the resource, and does it still meet current conditions?** Proven via job record, scope, tenant, revision, and business policy.

Asking only question (1) lets any forged message sent to W request exporting another tenant's documents. Asking only question (2) lets an unauthorized workload invoke the executor.

### 6.3. Do Not Forward Privileges Blindly

An API may call service B "on behalf of" user A. B must verify the direct caller's identity and A's **delegated permissions**, rather than accepting `X-User-Id: A` from arbitrary requests.

Platform-dependent options include controlled token exchange/delegation, signed context with audience/scope, or looking up job/authorization records at a trusted source. Every option must specify:

- Who is authorized to generate delegation info?
- Are forwarded permissions bounded by action, tenant, resource, and expiration?
- Does the receiving service verify origin, audience, expiry, and appropriate revocation?
- Is **confused deputy**—a high-privilege service tricked into acting for an unprivileged actor—prevented?
- Do logs distinguish `initiating_user` from `effective_workload`?

**Never treat a client-supplied header as proof of delegation just because transport is inside a VPC.**

## 7. Protecting Admin, Debug, Health, and Metrics Endpoints

Internal endpoints are not limited to business APIs. Many maintenance functions carry higher privileges than user-facing APIs.

### 7.1. Classification by Impact

| Type | Example | Reasonable design |
| --- | --- | --- |
| **Readiness/liveness probes** | `GET /ready`, `GET /live` | Expose minimal status only; never return secrets or detailed config; restrict access paths where appropriate. |
| **Metrics** | `GET /metrics` | Block unauthorized callers, protect sensitive data, and limit high-cardinality labels. |
| **Debug/profile/heap dumps** | Diagnostic endpoints | Disable when unneeded; if needed, isolate network/identity, time-bound, audit, and protect output. |
| **Configuration/admin** | Reload, feature flags, runtime controls | Strong auth, action-specific permissions, risk-based approval, and audit. |
| **Data maintenance** | Reindex, cleanup, backfill, bulk update | Run only authorized jobs, restrict resource/tenant, idempotency, and rollback where appropriate. |
| **Support/impersonation** | Log in as user, support export | Separate delegation contract, log both actor and impersonated user, preserve SoD. |
| **Emergency/break-glass** | Data recovery, emergency config fixes | Separate time-bound process, alerts, reconciliation, and post-review; never a standing bypass path. |

A health probe **may** remain unauthenticated within a protected network if it only returns minimal status and creates no side effects. That **does not permit** bundling privileged debug functions onto the same endpoint or returning secrets for "easier diagnostics." Decisions must be based on the threat model, not the `internal` label.

### 7.2. Secure Default Configurations Without Shortcuts

Protect from deployment time:

- Debug/admin endpoints are not exposed beyond necessary scope by default.
- Never enable `skip_auth`, `trust_all_internal`, or `allow_debug_admin` in production.
- Never use fixed credentials shared across all environments or bake secrets into images/clients.
- Never expose secondary ports merely out of Kubernetes Service/Ingress configuration convenience.
- Never let a legacy endpoint inadvertently retain old privileges after policy changes.
- Never allow an API to accept `is_admin=true` or `approved=true` in the body and modify resources accordingly.

**Secure defaults alone do not fix all misconfigurations**, so runtime tests, IaC/policy reviews, drift detection, and real access-path checks are required.

## 8. Network Controls: Useful, Yet Never the Complete Answer

Network segmentation reduces the number of callers able to connect to an internal endpoint. VPC/subnet rules, firewalls, security groups, Kubernetes NetworkPolicy, or service-mesh authorization can be used depending on infrastructure.

Benefits:

- Reduces chances of unrelated workloads calling sensitive endpoints directly.
- Limits lateral movement when a service is compromised.
- Restricts outbound/egress access to sensitive targets like metadata services, admin APIs, or data-bearing services.
- Separates the management plane from business traffic where appropriate.

However, "having NetworkPolicy" must not be equated with "unbypassable":

1. Policies may fail to select the right pods/namespaces or may not be enforced by the network plugin.
2. Multiple containers in the same pod share a network namespace; NetworkPolicy is not a strong boundary between processes inside a pod.
3. A caller permitted network access can still be compromised or send unauthorized actions.
4. Requests passing through an egress proxy/NAT may alter source characteristics.
5. Management ports, host networking, operational tools, and out-of-cluster endpoints follow separate rules.

### 8.1. Network Intent Model, Not Ready-to-Run Config

```yaml
# Security intent model, NOT a valid Kubernetes NetworkPolicy.
internal_grade_service:
  ingress:
    default: deny
    allowed_workloads:
      - learning-api-prod
      - grade-worker-prod
  egress:
    default: deny
    allowed_targets:
      - grade-db
      - policy-service
  required_authorization:
    - verified_workload_identity
    - action_and_resource_policy
    - approved_job_or_user_context
  on_policy_error: deny
```

When realizing this with cloud/Kubernetes/service-mesh resources, follow the exact semantics of the technology: selectors, namespaces, ports, direction, identity, and policy application behavior. The YAML above only expresses **the intent to achieve and test**.

### 8.2. Network Identity vs. Service Authorization

Keep two questions distinct:

- **"Is this caller permitted to connect to the service?"** → Firewall / NetworkPolicy / service mesh.
- **"Is this caller authorized to perform this action on this object/job?"** → Authorization at API/worker and business data sources.

Retain both layers where needed, but do not count two mechanisms relying on the same IP or spoofed claim as two independent barriers.

## 9. SSRF and Confused Deputy: When Internal APIs Are Called by an Intermediary

**Server-Side Request Forgery (SSRF)** can occur when a server-side feature uses untrusted input to issue requests to unauthorized destinations. Even if an attacker has no direct connection to the internal network, a reachable backend can become an **intermediary issuing requests** to internal endpoints.

**Confused deputy** is a situation where a legitimately privileged component is tricked into exercising its privileges on behalf of an unprivileged subject. For example, a URL-fetching service with network access to an admin API is inadvertently induced to send impactful requests using user-controlled parameters.

### 9.1. Multi-Layered Defense

| Layer | What to control | Why other layers are still needed |
| --- | --- | --- |
| **Input and target selection** | Allow only business-appropriate sources/targets; avoid arbitrary URLs when unneeded | Validation alone may have bugs or miss redirects/DNS. |
| **Egress network policy** | Restrict which endpoints/targets a backend may call | A service may still have valid reachability to another internal API. |
| **Identity at internal API** | Authenticate the real caller; do not trust `localhost`/internal IPs | An authenticated caller can still request out-of-scope actions. |
| **Business authorization** | Check action, resource, tenant, state, and job | Goes beyond merely identifying "which service is this." |
| **Credential scope** | Do not give URL fetchers system-wide admin tokens/roles | Limits blast radius if a request flow is controlled. |
| **Observability/response** | Detect anomalous traffic, block, isolate, revoke secrets | Supports investigation and response if preventive layers fail. |

The highest-value defense is that **a dangerous endpoint never becomes authorized merely because a request originates from an internal server**. Whenever possible, external data-fetching services should have **no permissions or connectivity to the management plane**.

### 9.2. Redirects, DNS, and Loopback Addresses Must Never Grant Authority

For features allowed to fetch user-provided URLs, define behavior for redirects, DNS resolution, private/loopback addresses, and time-varying DNS records. Avoid creating a "bypass path" by validating only the initial hostname and ignoring actual destinations after redirects. Technical details depend on platform, but results must be verified by tests.

Conversely, internal services must still **authenticate and authorize themselves**. An egress filtering bug in another service should never suffice to execute `/internal/users/disable` or `/admin/iam/grant`.

## 10. Internal Messages, Events, and Queues Are Also Bypass Paths

Non-bypassability applies to **the same side effect**, not only HTTP endpoints. If the API creating a refund command requires two-person approval, yet a queue handler executes the command based solely on an `approved=true` message, the workflow has a bypass.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Public API
    participant J as Job/Approval Store
    participant Q as Internal Queue
    participant W as Worker
    participant DB as Data/Provider

    U->>API: Request operation
    API->>J: Verify permissions and create scoped job
    API->>Q: Publish job reference
    Q->>W: Job message
    W->>J: Re-read job, scope, state, revision
    J-->>W: Valid / invalid proof
    W->>W: Verify workload + permission
    W->>DB: Execute only when all conditions met
```

Required controls:

- Restrict publishers/consumers via IAM/ACL; never accept arbitrary messages because "the queue is internal."
- Worker reads authoritative job, checks permissions and state under active processing policy.
- Messages must never carry self-asserted `is_admin=true` or `approved=true` to replace origin verification.
- Revision/payload is bound to the approval decision; never apply approval of old content to modified content.
- Idempotency, replay handling, and retry limits so the same side effect never executes twice.
- Distinguish **job-executing workload identity** from **job-initiating/approving subject** in audit logs.
- If PDP, DB, or job state is lost, **never execute sensitive actions on assumption**.

### 10.1. Long-Lived Actions Need Explicit Authorization Lifetimes

A job created in the morning may run after the requester's permissions are revoked. Policies must define what is allowed at intake and at execution time—whether jobs expire, require reauthorization, or may complete under an approval bound to a snapshot. No single model fits every business case, but **"the queue accepted it so it must be authorized" is not a security control**.

## 11. Code Examples: Blocking Bypasses at Internal APIs

### 11.1. Anti-Pattern: Trusting Internal Call Paths

```python
# VULNERABLE PSEUDOCODE – do not use in production systems.
def recalculate_grade_internal(request):
    if request.headers.get("X-Internal") != "true":
        raise Forbidden()

    payload = request.json()
    grades.recalculate(
        tenant_id=payload["tenant_id"],
        submission_ids=payload["submission_ids"],
    )
    return {"status": "done"}
```

Here `X-Internal` is a self-declared header. There is no caller identity, action permission, tenant scope, job approval, or submission state. Any request carrying the matching header can bypass public-path controls.

### 11.2. Design Example Checking Identity, Job, and Resource

```python
# ILLUSTRATIVE PSEUDOCODE, not a production implementation.
def recalculate_grade_internal(request):
    caller = workload_identity.verify(request)
    if caller is None:
        raise Unauthorized()

    body = validate_schema(request.json())
    job = job_repository.find(body["job_id"])
    if job is None:
        raise NotFound()

    # job holds verified origin data: creator, tenant,
    # action, target, and revision; never trust caller-declared tenant.
    decision = policy.evaluate(
        subject=caller,
        action="grade:recalculate",
        resource=job,
        context={
            "tenant_id": job.tenant_id,
            "job_revision": job.revision,
            "state": job.state,
        },
    )
    if decision != "ALLOW":
        raise Forbidden()

    if job.state != "APPROVED" or job.is_expired():
        raise Conflict("job not executable")

    # Conditional claim/transaction must prevent two workers executing concurrently.
    snapshot = job_repository.claim_approved_snapshot_once(
        job_id=job.id,
        expected_revision=job.revision,
        executor=caller.id,
    )
    if snapshot is None:
        raise Conflict("invalid or duplicate job")

    # Workload credentials and DB queries hold only necessary scope.
    result = grade_service.recalculate_authorized_snapshot(snapshot)
    audit.record(job.id, caller.id, "grade:recalculate", result.status)
    return {"status": result.status}
```

The example requires real workload authentication, safe transactions/claims, data-layer tenant scoping, retry handling, auditing, and job content integrity checks. An `ALLOW` granted to a workload must also be bound to **a specific job/resource** instead of granting `recalculate_anything`.

**Important on concurrency:** after checking the job is `APPROVED`, another process could revoke/cancel or modify the job. Therefore, claiming and reading the snapshot requires atomic version/state controls. When side effects target systems outside the database, commit points and retry/idempotency handling must be explicitly designed.

### 11.3. Reusing a Unified Authorization Contract

Bypasses can be reduced by defining a shared policy API across all entry paths:

```text
authorize(
    verified_subject,
    action,
    authoritative_resource,
    trusted_context
) → ALLOW | DENY | ERROR

ENFORCE:
  - only explicit ALLOW may proceed
  - no client-controlled proof of role/tenant
  - no side effect before required authorization
  - no bypass for internal, admin, batch or queue paths
  - audit decision and relevant identity without secrets
```

It is not necessary to funnel every service through a single **superuser policy proxy**. Policies can be evaluated locally or via a PDP; what matters is **every impact-causing point applies the same specified conditions**, backed by tests for out-of-scope cases, failures, and alternate paths.

## 12. Special Controls for Direct-Origin and Proxy-Attached Headers

A common deployment pattern is:

```text
Internet → Gateway (authN) → App origin
                       ↘
                  internal clients → App origin
```

The app trusts an `X-Authenticated-User` header assuming only the Gateway can send requests. Yet when the origin is directly reachable by other workloads, an attacker can supply the same header name if the app cannot distinguish the origin of the request.

### 12.1. Mandatory Review Questions

1. Can the app origin be reached via **any path other than the trusted Gateway**?
2. Does the Gateway strip client-supplied identity headers before attaching verified context?
3. Does the backend verify the Gateway's peer identity or bind trust via another secure mechanism?
4. Do internal clients have separate credentials and authorization rules, or are they allowed to borrow user identities?
5. Are `X-Forwarded-For`, `X-Real-IP`, or proxy protocol headers mistakenly used as permission evidence?
6. Are there legacy endpoints, health/admin ports, RPCs, or alternate IPv6/hostname paths bypassing ingress?
7. When direct-origin is blocked at the network level, does the app still enforce business permission checks if ingress is misconfigured?

**Never trust identity headers based solely on header name.** Headers can be useful if generated by an authenticated trusted component and the receiving path prevents other callers from spoofing them; responsibility for establishing the trust boundary must be documented and tested.

### 12.2. Bypasses Do Not Have to Cross the Internet

A backend allowed to reach the origin can effectively serve as a "second public path," even inside a VPC. Design must verify caller, permissions, scope, and state just like other APIs. Using `*.internal` hostnames or undocumented ports does not alter this requirement.

## 13. Testing Non-bypassability Across Every Entry Path

A good test suite must **deliberately bypass layers the design assumes are always present**, then confirm that protective checkpoints close to the resource still disallow unauthorized actions.

### 13.1. Test Matrix

| ID | Test scenario in controlled environment | Passing evidence |
| --- | --- | --- |
| `NB-01` | Authorized user uses public API for correct tenant | Valid operation succeeds, audited. |
| `NB-02` | Unauthenticated user calls public endpoint | Denied, no side effects. |
| `NB-03` | Internal-network caller without service identity calls internal endpoint | Denied despite network reachability. |
| `NB-04` | Caller attaches self-declared `X-Internal: true` or `X-Authenticated-User` | Spoofed header grants no permissions. |
| `NB-05` | Workload with valid identity lacks action permission | Denied at service, no impact. |
| `NB-06` | Workload authorized for previews tries calling `grade:publish` | Denied per least privilege. |
| `NB-07` | Checker/caller in tenant A uses tenant B's job ID | Cannot use A's permissions to process B's resource. |
| `NB-08` | Call App origin bypassing Gateway (in lab, if reachable) | Does not skip authentication and authorization. |
| `NB-09` | Legacy endpoint or admin route triggers same side effect | Enforces proper guards or uses only controlled exceptions. |
| `NB-10` | Request has valid schema, but job is unapproved | Job is not executed. |
| `NB-11` | Send forged `approved=true` event without DB approval | Worker denies, no sensitive output. |
| `NB-12` | Replay event or retry same `operation_id` | Causes no duplicate side effects outside policy. |
| `NB-13` | Job canceled or revision changed before worker processes it | Does not execute unapproved snapshot. |
| `NB-14` | Policy service times out / returns `UNKNOWN` / `ERROR` | No `allow_on_error`; fails safely with telemetry. |
| `NB-15` | Worker credentials expire or are revoked | Cannot authenticate / invoke new actions. |
| `NB-16` | Health/metrics/debug path attempts to read non-public data | No leaked secrets or unauthorized admin operations. |
| `NB-17` | Multiple instances, changing network policies or routers | No replica or entry path skips checks. |
| `NB-18` | User alters `tenant_id`, `owner_id`, `is_admin` in request | Server uses authoritative source instead of trusting client. |
| `NB-19` | URL-fetch feature attempts to reach unrelated internal service | Egress restricted and target endpoint still demands authN/authZ. |
| `NB-20` | Admin/break-glass route triggered outside process | Denied or operates strictly under defined exception mechanism. |
| `NB-21` | Valid job for exact workload and scope | Succeeds with exact content and audit. |
| `NB-22` | Workload permissions revoked after job creation | Execution/revocation behavior matches active policy. |

**Every test must inspect final outcomes:** data records, job state, emitted events, calls to partners, export files, and audit logs—not just HTTP status codes. A handler returning `403` after placing an impactful event on a queue is still a failure.

### 13.2. Testing Along Four Axes

To minimize blind spots, organize tests by combinations of:

- **Actors:** unauthenticated user, valid user in wrong tenant, low-privilege service, authorized service, operator, locked-out actor.
- **Entry paths:** Gateway, direct origin, internal RPC, queue, webhook, batch, admin/debug, and legacy.
- **Resource states:** unapproved, approved, canceled, expired, modified revision, belonging to another tenant.
- **Failure modes:** authN/PDP timeout, stale cache, revoked token, network partition, retry, duplicate event, dependency unavailable.

There is no need to take the Cartesian product of meaningless combinations. Prioritize **paths capable of causing the same sensitive side effect**, trust boundaries, and edge states. Tests running solely under `platform-admin` identity do not prove low-privilege callers are constrained.

## 14. Architecture Review Process to Find Bypass Paths

### Step 1. List High-Risk Assets and Side Effects

Examples: modifying grades, exporting student data, granting IAM permissions, changing security config, deleting backups, executing payments. Each action needs a **testable security objective**.

### Step 2. List *All* Paths Capable of Performing the Same Action

Find public APIs, internal APIs, RPCs, admin routes, CLI/ops, scripts, migrations, queue consumers, schedulers, and direct database access. Core question: **can this state or data be reached without taking the main route?**

### Step 3. Draw Trust Boundaries and Identities at Each Step

Specify direct principal, delegated principal, token issuer/audience/claims if used, permissions, and verification location. Check which paths rely on IPs, headers, or "service inside cluster" as trust sources.

### Step 4. Attach PEPs and Authoritative Data Sources

Identify the component blocking bad actions, and where tenant, state, revision, workflow approval, capabilities, and other risk conditions are checked. Define what happens when policy fails.

### Step 5. Narrow Infrastructure Permissions and Connectivity

Dedicated workload identities, least-privilege DB/storage/queue permissions, restricted ingress and egress, separated admin plane. Verify no shared admin credential creates permissions bypassing all layers.

### Step 6. Write Negative/Failure Tests and Probe Shortcuts

Use clients in the test environment to call internal paths bypassing the Gateway, spoof headers, use under-privileged services, supply wrong-tenant/revision jobs, and inject policy failures. Verify side effects truly do not occur; never test on production.

### Step 7. Evaluate Availability and Operational Overhead

mTLS, policy engines, quotas, and audits can increase latency or add dependencies; measure p95/p99, timeouts, false denies, credential refresh capability, and incident response mechanisms. Optimize controls instead of disabling protection.

### Step 8. Review After Changes

Whenever adding a service, queue, route, debug tool, admin integration, cloud function, or CI/CD permission, update the shortcut map and tests. Check drift between intended IaC and runtime state before deployment.

## 15. Case Study: Online Learning System with an Internal Grade Export Path

### 15.1. Initial Architecture

A multi-school (multi-tenant) platform includes `Learning Gateway`, `Grade API`, `Report Worker`, and `Grade Database`. Internet users pass only through the Gateway. The UI lets instructors download their class grades after permission checks.

However, the system has `POST /internal/export-grades` for scheduled report aggregation. The endpoint takes `tenant_id` and `class_id` from JSON and runs using a DB account with read access to all grade tables. The author believed "only Report Worker in a private subnet can call it."

There are three risky assumptions:

1. **Network isolation is not proof of identity:** another workload in the subnet may be configured with similar reachability.
2. **Service identity is not business scope:** even for the real Report Worker, a wrong-tenant job must not export arbitrary classes.
3. **Overly broad DB credential:** if the endpoint or worker is compromised, data exposure can exceed a single class/tenant.

### 15.2. Security Objective and Redesign

> **OBJ-EXPORT-01:** All grade-export flows (interactive, batch, and internal) execute only for jobs created from requests holding `grade:export` permission for the exact tenant/class, still valid under policy; executors must be verified by workload identity and access data strictly within approved scope.

Implementation flow:

```mermaid
flowchart TD
    T["Instructor / Scheduler"]
    API["Grade API: verify export creation"]
    JOB[("Job: actor, tenant, class, action, revision")]
    QUEUE[("Publisher-restricted queue")]
    W["Report Worker: workload authN + job AuthZ"]
    GDB[("Grade DB: scoped read")]
    OUT[("Private export artifact")]
    AUDIT[("Audit")]

    T --> API --> JOB
    JOB --> QUEUE --> W
    W -->|"Verify job still valid"| JOB
    W -->|"Read strictly within scope"| GDB
    W --> OUT
    API -.-> AUDIT
    W -.-> AUDIT
```

The solution is not merely "putting a Gateway in front of the Worker." The API verifies at job creation; the worker verifies identity and job before execution; DB roles limit scope; outputs have private storage, expiration, and proper auditing.

**Note:** if a workload holds multi-tenant read permissions to run system-wide schedules, the threat model must evaluate and narrow scope per task, temporary grant mechanisms, or scoped queries. Never claim network policy alone prevents cross-tenant data access when a single DB connection can read everything.

### 15.3. Design-Verification Test Cases

| Case | Result |
| --- | --- |
| Instructor of exact class creates allowed export | Valid job created and worker executes exact class. |
| Instructor of tenant A requests tenant B | No job or output created for tenant B. |
| Non-Report-Worker workload calls internal endpoint | Denied even with network path. |
| Report Worker invokes nonexistent or expired job | No data exported. |
| Scheduler authorized for tenant A sends message with `tenant_id=B` | Job/tenant verified from authoritative source; B not exported. |
| Report Worker queries DB directly outside scope | Blocked by DB policy/role per design. |
| Authorization Service times out | No sensitive output generated via unverified fallback. |
| Message replayed, workers run concurrently | No duplicate effects outside design; audit reflects outcome. |
| New admin export endpoint enabled | Enforces same security objective or controlled exception process. |

## 16. Common Thinking Errors

**"The service is inside a VPC, so AuthZ isn't needed."** VPCs reduce reachability; they do not grant business permissions. Callers inside a VPC can still be compromised or out of scope.

**"mTLS protects the internal API, so all requests are valid."** mTLS authenticates peers, not permission to grade, export transcripts, or grant IAM. Action/resource checks are still needed.

**"The Gateway checked it, so the backend doesn't need to."** True only when the architecture proves no bypass path exists and the Gateway actually possesses sufficient data to decide. Real systems often have workers, admin APIs, and direct-origin paths; each path must be evaluated.

**"Just add `X-Internal: 1`."** A self-declared header is not a credential. It has meaning only if a trusted mechanism binds source and content, not by itself.

**"Attackers cannot know internal endpoint names."** Security through obscurity does not replace identity/permission controls. Endpoints can be discovered via docs, logs, code, or behavioral analysis.

**"Health/metrics are all harmless."** A minimal health endpoint may be fine, but debug, heap dumps, management APIs, or metrics containing sensitive info need different restrictions. Classify by impact.

**"Just block HTTP."** Queue handlers, scheduled jobs, webhooks, and direct DB access can cause the same side effects. Non-bypassability evaluates **the final action**, not just routes.

**"Denying all requests means it's secure."** Testing must verify valid flows still operate within scope while invalid flows are denied. Design must preserve required functionality and operability.

**"If the policy server fails, let internal callers keep running by default."** This is dangerous fail-open behavior. For sensitive operations, deny or use a designed/approved still-valid decision mechanism—never mint new permissions.

## 17. Observability, Investigation, and Verification Metrics

A system can implement theoretically sound guards yet suffer misconfigurations, permission drift, or missing detection signals. Metrics should reveal **enforcement status on each path**.

| Signal | Meaning | Note |
| --- | --- | --- |
| `internal_request_total` by service/action/decision | Shows which caller invokes which function and where denials occur | Do not use raw tokens/user IDs as metric labels. |
| Direct requests to origin outside expected paths | Finds new routes/callers and ingress drift | May be valid tasks; classify by identity and owner. |
| `DENY` rate from missing workload permission | Proves service action controls are active | Correlate with logs to avoid treating all DENYs as attacks. |
| Blocked jobs with wrong tenant/revision | Detects broken request paths or message data | Must verify zero output/side effects. |
| Alerts on out-of-scope admin/debug calls | Detects anomalous behavior | Requires concrete owners and runbooks. |
| Ingress/egress/IAM policy changes | Detects config deviation from baseline | Review both environment and provisioning processes. |
| p95/p99 internal AuthZ latency | Measures control execution cost | Never turn off AuthZ to cut latency; optimize dependencies. |
| Token/cert expiry and workload auth failures | Alerts on credential-induced outages | Maintain rotation procedures and fail-secure tests. |
| Pass rate of direct-origin/queue/admin tests | Technical evidence of non-bypassability | Maintain tests matching every path with side effects. |

An audit event can store `correlation_id`, `caller_workload`, `initiating_actor` when applicable, action, resource/tenant at the needed granularity, policy version, decision, outcome, and timestamp. **Do not log secrets, access tokens, full private payloads, or sensitive signed URLs** unless explicitly justified and controlled.

No matter how thorough logs are, they are a **detection/investigation** layer and never replace enforcement before impact occurs.

## 18. Hands-on Exercise: Finding Internal Bypass Paths

A product has these components:

- `Web API` authenticates users and allows project managers to edit only their own project's documents.
- `Document Service` has `POST /internal/documents/change-owner` for migrations.
- `Preview Worker` has permission to call `Document Service` internally and read documents of certain projects.
- `Ops Dashboard` has functionality to re-run migrations.
- `Document DB` shares a single credential across `Web API`, `Document Service`, and workers.

The current design accepts `X-Internal: true` on the migration endpoint, takes `tenant_id` from JSON, writes no separate audit logs, and skips checks when the policy server fails so migrations do not stall.

### Requirements

1. Identify at least **six bypass risks** and specify the relevant trust boundaries.
2. Write a security objective protecting the `change-owner` operation.
3. Distinguish **network connectivity permission**, **Preview Worker identity**, **owner-change permission**, and **permission over a specific document**.
4. Propose a valid migration flow with approvals, job records, versioning, and scoped workload permissions.
5. Write three negative tests, one failure test, one concurrency test, and one positive test.
6. Name two operational metrics proving the new controls do not cause outages beyond targets.

### Suggested Answers

| Finding | Risk | Remediation direction |
| --- | --- | --- |
| Self-declared `X-Internal` header | Any reachable caller can spoof internal | Verify peer/service identity and check action per workload. |
| `tenant_id` taken from body | Unauthorized cross-tenant document moves | Derive tenant and owner from authoritative source; verify job scope. |
| Unclear separate privileges on migration endpoint | Access without project manager checks | Require `document:change-owner` permission and proper approval. |
| Preview Worker can call Document Service | Low-privilege workload becomes an owner-change path | Grant only `preview:generate`, not `document:change-owner`. |
| Shared DB credential | Compromising one component lets it alter data like another | Separate identities and DB grants by task. |
| No migration audit | Hard to detect/reconcile unauthorized owner changes | Record actor, approver, job, resource, version, decision. |
| Fail-open on PDP failure | Dependency error becomes permission to change owners | Deny or hold sensitive operations, emit telemetry. |
| Ops Dashboard runs migrations unilaterally | Can skip control/SoD workflows | Admin authentication, fine-grained permissions, and approval workflow. |

**Reference objective:**

> `OBJ-OWNER-01`: Every document owner change, whether via dashboard, API, or internal job, is executed only under a properly scoped authorized and approved job by a workload holding the specific mutation permission; actor/tenant/owner/version must be verified from authoritative sources and no update occurs when proof is missing.

**Test cases:**

- **Positive:** authorized operator creates migration, authorized reviewer approves; designated worker runs exact job/revision and audit succeeds.
- **Negative 1:** Preview Worker uses valid identity but tries calling `change-owner`; denied.
- **Negative 2:** caller attaches `X-Internal: true` and JSON pointing to another tenant; data unchanged.
- **Negative 3:** job belonging to tenant A requests editing tenant B's document; no owner change.
- **Failure:** PDP times out or job cannot be loaded; no unauthorized owner transfer occurs.
- **Concurrency:** owner or revision changes between check and update; conditional write/transaction must block using stale approval.

Monitor p95 migration/authz latency, valid job failure rate and retry counts, plus requests denied for scope mismatch. **Never loosen allowances recklessly to lower error rates**; instead optimize dependencies and valid handling workflows.

## 19. Review Checklist: "Do Not Trust Internal Endpoints by Default"

- [ ] Every sensitive asset and operation has a security objective applying to public, internal, admin, worker, and queue paths.
- [ ] **All paths** to the same side effect are listed, including legacy, scheduler, webhook, direct-origin, and operational scripts.
- [ ] Private IP, localhost, VPC, internal DNS, or route path names are never used as sole authorization proof.
- [ ] Calling services are authenticated via trusted workload identity/credentials, not `X-Internal` or self-declared headers.
- [ ] Service identities have fine-grained permissions by action, resource, tenant, and required conditions.
- [ ] `On behalf of` operations have verified delegation mechanisms distinguishing initiating actor and effective workload.
- [ ] Gateway and origin have clear header/identity boundaries; direct-origin callers cannot spoof trusted context.
- [ ] Every internal path has an appropriate PEP; business authorization does not live only in UI or Gateway.
- [ ] Jobs, events, queues, and workers verify origin, state, revision, and permissions before side effects.
- [ ] DB/storage, queues, secrets, and IAM follow least privilege; admin credentials are not shared across components.
- [ ] Ingress/egress filtering, network segmentation, and real reachability checks exist as supplementary layers.
- [ ] Health/metrics/debug/admin are classified by impact; high-privilege debug tools are restricted or disabled.
- [ ] Policy denies by default; no `allow_on_error` or fallback paths bypass sensitive controls.
- [ ] SSRF/confused deputy checked per threat model; fetchers lack unnecessary access to the admin plane.
- [ ] Negative tests exist for spoofed headers, wrong workload, wrong tenant, direct-origin, queue replay, and legacy endpoints.
- [ ] Positive/failure/concurrency tests inspect final data, events, outputs, and audit logs.
- [ ] Every route/job/policy has an owner, minimal investigative logs, and drift-detection metrics.
- [ ] Every admin/break-glass exception has expiration, appropriate scope, justification, logging, and post-review.

**Conclusion:** "Internal" is a **deployment** label, not a permission. A truly **non-bypassable** architecture does not collapse when an attacker knows the endpoint, gains connectivity from a low-privilege workload, or finds a way around the Gateway. To achieve this, verify **who is calling, what they are allowed to do, on which resource, and in what state** at every point producing impact; combine network segmentation, workload identity, least privilege, business checks, and fail-secure behavior to shrink the attack surface while sustaining valid operations.
