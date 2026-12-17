# Designing Interfaces for Shared Mechanisms

## 1. Why Is a Shared Mechanism's Interface a Security Decision?

**Least common mechanism** is a design principle advising to **minimize the mechanisms, resources, or state that users, tenants, or components with different trust levels are forced to share**. Every shared element can create an unintended influence channel: logic bugs reach multiple parties, data leaks through caches, resources suffer contention, privileges get abused, or one side alters another's behavior.

In real applications, eliminating every shared mechanism is neither possible nor desirable. An organization may need a shared **policy engine**, token-signing service, connection manager, cache, queue, email service, or audit API. When a mechanism is truly necessary, its **interface (interaction contract)** must strictly bound who may call it, which actions they may request, which resources they may touch, within what scope, and how errors behave.

**Example:** a Shared Export Service handles export requests from tenants A and B. A dangerous interface like **export_all(schema_name)** lets clients pick an arbitrary schema while the service runs with a DB credential able to read every tenant. If caller A swaps `schema_name` to B, the service becomes a **confused deputy**: a high-privilege component tricked into acting beyond the caller's authority. A safer interface takes **authenticated actor, action, resource scope, and export purpose**, resolves tenant mappings from trusted sources, enforces permissions at execution points, and uses appropriately bounded credentials.

The lesson **"Designing Interfaces for Shared Mechanisms"** belongs to the **Least common mechanism** chapter of **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. It connects to **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while practicing defining **trust boundaries**, reducing **attack surface**, and evaluating architectural decisions before implementation.

After this lesson, you will be able to:

1. Recognize **shared state, privileges, and resources** that can connect distinct trust domains.
2. Design APIs/SDKs for shared mechanisms with **explicit contracts and minimal scope**, avoiding forcing callers to rely on hidden data.
3. Distinguish **sharing an implementation** from **sharing authority, credentials, tenant context, memory, and data**.
4. Prevent classic flaws: confused deputy, ambient authority, global mutable state, cross-tenant caches, provenance-free queues, and PEP bypasses.
5. Specify semantics for **Permit/Deny, timeouts, retries, idempotency, quotas, audits, and lifecycles** directly in the contract.
6. Compare separate instances, separated permissions, adapters, and brokered services using threat models and test suites.

## 2. Least Common Mechanism Does Not Mean "Never Reuse Code"

**Sharing pure libraries (pure functions)** to validate email formats or normalize dates differs fundamentally from **sharing an admin-privileged DB connection**. Libraries need not hold state or authority; services and connections can jointly hold identities, data, keys, queues, and resources across many tenants.

| Sharing Type | Example | Primary Risk | Handling |
| --- | --- | --- | --- |
| Sharing pure algorithms | Parse/validate library with explicit inputs and outputs | Algorithm bug impacts many callers | Tests, versioning, supply-chain control, no hidden privileges |
| Sharing policy definitions | One rule set evaluated by PEPs | Flawed policy impacts multiple services | Versioning/approvals, asset-based tests, unbypassable PEPs |
| Sharing processes/services | One Export Service serving A/B | Partitioning bugs or cross-tenant overload | Identities, scope, isolation, quotas, logs, and fail-secure design |
| Sharing DB credentials | One service account accessing all schemas | Leaked credential or SQL bug creates wide blast radius | Per-workload/tenant/task roles; restrict direct access |
| Sharing caches | One Redis cluster and key namespace | A's data leaks to B; eviction DoS | Scoped keys, ACLs, TTLs, quotas; forbid mis-scoped caching |
| Sharing queues | One topic/broker with many producers/consumers | Forged messages, replays, wrong-tenant jobs | Provenance, schemas, ACLs, context, idempotency |
| Sharing keys/secret stores | One key decrypting all tenants | Exposed key leads to broad data access | Scoped KMS grants/key policies per domain, rotation |
| Sharing compute/quotas | One worker pool | Noisy neighbors, queue stalls, context leaks | Fair scheduling, quotas, context cleanup, resource limits |

**Reusing stateless, unprivileged code** is usually much easier to govern than sharing **mechanisms carrying state and authority**. Even so, a widely used deserialization or authorization library remains a **shared dependency** needing rigorous testing and version governance.

### The Right Goal When Designing a Shared Mechanism

Do not merely "write one API for every service to call"—answer:

- Does the mechanism need to **share data or privileges**, or only share implementation?
- Which principals/tenants can touch the same data, queues, workers, keys, or quotas?
- Can an error from caller A affect request B or alter decisions for B?
- Does the interface **allow out-of-scope requests** to be expressed in the first place?
- If legitimate cross-tenant operations are needed, do those paths carry **dedicated identities and approvals**?
- If the shared mechanism fails, will callers fall back to a **broad-privilege bypass path**?

A well-designed shared mechanism has a **small API, transparent inputs, narrow privileges, and verifiable behavior**—never using "code consolidation" to erase boundaries between zones.

## 3. Trust Boundaries and Sources of Authority in Architecture

Consider a multi-tenant SaaS with Order, Support, and Reporting services calling a Shared Export Service. The Export Service connects to tenant DBs, a file store, and a download-URL issuer.

~~~mermaid
flowchart LR
    UA[Tenant A user] -->|B1: request| APIA[Orders API / PEP]
    UB[Tenant B user] -->|B1| APIB[Support API / PEP]
    APIA -->|B2: verified request| EXP[Shared Export Service / PEP]
    APIB -->|B2| EXP
    EXP -->|B3: scope + DB grants| DBA[(Tenant A data)]
    EXP -->|B3| DBB[(Tenant B data)]
    EXP -->|B4: object policy| STORE[(Private report storage)]
    EXP -->|B5: signed event| Q[(Export job queue)]
    Q --> WORKER[Export worker / PEP]
    WORKER --> STORE
    OPS[Operator / admin] -->|B6: privileged workflow| CTRL[Policies, IAM, KMS]
    CTRL -.-> EXP
    CTRL -.-> WORKER
~~~

B1–B6 illustrate boundaries:

1. **B1 – Client → Application:** clients supply parameters and resource IDs, never self-minted authority or trusted tenant claims.
2. **B2 – Application → Shared Service:** verify the **calling workload's** identity, **end-user delegation** if applicable, action, and scope; never trust arbitrary headers.
3. **B3 – Shared Service → Tenant Data:** DB credentials and data policies must block cross-domain access independently of service code.
4. **B4 – Shared Service → Storage:** exported data moves to another store; downloads need distinct permissions, TTLs, scope, and lifecycles.
5. **B5 – Queue → Worker:** jobs may duplicate or run late; authority proof must still hold when the executor writes outputs.
6. **B6 – Admin → Control plane:** anyone editing policies, grants, keys, routes, or queue permissions can open bypasses; enforce authz and audits.

An unsafe interface can accidentally pierce multiple boundaries via a single parameter like **tenant_id**, **db_role**, or **use_admin=true**. Designers must ensure privilege-affecting parameters are **derived or verified from trusted sources**, never treated as raw data.

### Two Identities to Keep Separate

- **Caller workload identity:** which service or worker may call the Export Service?
- **Delegated subject identity:** which customer, staff member, or workflow requested the resource export?

A workload may be trusted **to call the export method** without having authority to export every customer's data. Conversely, a user permitted to view their own order does not entitle a workload to system-wide DB secrets. **Never collapse both identity levels into one role** and lose the ability to evaluate principal–action–resource accurately.

## 4. Properties of a Secure Interface

A shared mechanism's interface should exhibit these essential characteristics:

| Property | Design Question | Red Flag |
| --- | --- | --- |
| **Specific intent** | What is the request doing and for what purpose? | Functions like `run_any_sql`, `execute_admin`, or `export_all` |
| **Explicit authority** | How are caller, delegated actor, and provenance verified? | User ID or role read from arbitrary headers |
| **Resource binding** | Which object/tenant is permitted? | Accepting client-supplied `schema_name` |
| **Least privilege** | Which credentials/permissions does the mechanism use downstream? | One DB/KMS admin account for all tasks |
| **Input contract** | Schema, data types, size caps, versioning? | Free-form payloads with safety override flags |
| **Error/failure semantics** | Are timeouts, missing policies, and missing trust sources blocked? | Swallowed exceptions continuing via default allow |
| **Temporal semantics** | Until when is the decision valid? | Permits/jobs/share links with no expiration |
| **Side-effect boundaries** | When do DB/file/queue mutations start? | Writing the file before checking permissions |
| **State isolation** | Can tenant/actor context leak via pools/caches? | Mutable global `current_tenant` |
| **Observability** | Correlation ID, actor, action, outcome, minimal data? | Logging raw tokens, PII, or lacking ownership |
| **Limits and fairness** | Do callers/tenants have quotas preventing resource abuse? | One tenant monopolizing the global worker pool |
| **Versioning** | Could contract changes widen permissions or restore old bypasses? | Unknown fields silently enabling legacy allow mode |

**A long API is not automatically less secure; a concise API is not automatically safe.** What matters is clear semantics per parameter, especially parameters granting privileges or crossing boundaries.

### Do Not Let Interfaces Rely on Ambient Authority

**Ambient authority** is power a component already holds in its runtime environment that calls fail to specify or constrain—such as a service carrying an all-privilege DB credential. Caller requests "export report A," while the service can read A, B, and C; if code resolves the wrong target, the system exercises broad rights on the caller's behalf.

To reduce this risk:

- Use **narrowly scoped capabilities/handles**, or per-scope runtime principals/roles, instead of "defaulting to whatever ambient rights exist."
- Constrain both **data plane** and **control plane**; a role able to grant itself privileges is not narrow.
- Define an **authority contract**: who requested, which resource, which action, purpose, expiry, and verified evidence.
- Never let callers freely choose credential IDs, KMS keys, schemas, or service accounts without authorization checks.

## 5. Comparing a Dangerous Interface and a Controlled Contract

### Anti-Pattern: Accepts Everything and Uses Broad Credentials

~~~python
# WRONG: never use in real applications.
def export_all(tenant_id: str, table: str, bypass_auth=False):
    if bypass_auth:
        return admin_database.export_table(tenant_id, table)
    return admin_database.export_table(tenant_id, table)
~~~

Flaws in this interface:

1. Callers pick **tenant_id** and table names with zero permission bindings.
2. The service uses **admin_database** far beyond task scope.
3. `bypass_auth` exposes an explicit bypass toggle—and in this example, both branches skip checks anyway.
4. No caps on fields, size, runtime, destination, or TTL.
5. No authorization proof for workers running async jobs.
6. No specification of policy errors, transaction states, or idempotency.

### Contract Favoring Specific Actions and Bound Authority

~~~json
{
  "request_id": "req-182",
  "action": "orders.export",
  "resource": {
    "type": "order_set",
    "tenant_ref": "tenant-a",
    "filter_ref": "approved-filter-41"
  },
  "purpose": "customer_support_case",
  "output": {
    "projection": "order-summary",
    "format": "csv",
    "max_rows": 1000
  },
  "idempotency_key": "job-182",
  "deadline": "2026-12-03T12:00:00Z"
}
~~~

This is an **illustrative payload**, not authorization proof: clients can still fabricate JSON. **Caller workload identity must be authenticated at transport** (e.g., mTLS/workload identity or validated service tokens); delegated user identity and tenant must **bind to trusted sources** via access tokens/capabilities issued by the auth system or by re-querying authoritative state. **tenant_ref** is treated as a **scope request**, never self-issued authority.

**Output projection** selects an asset-owner-approved field set. **Filter reference** points to a filter with trusted ID/owner/version rather than accepting raw SQL. **Deadline** is requested by the caller, while the server enforces maximum policy TTL and execution caps so clients cannot demand unbounded lifetimes.

### Logical Interface Example

~~~python
def submit_export(
    authenticated_caller,
    delegated_authority,
    export_request,
):
    # 1. Verify both calling workload identity and delegated authority.
    caller = verify_workload_identity(authenticated_caller)
    authority = verify_delegation(delegated_authority)
    if caller is None or authority is None:
        return deny_without_side_effect()

    # 2. Binding: subject, action, tenant, resource, projection, and purpose.
    scope = trusted_registry.resolve_requested_scope(
        caller=caller, authority=authority, request=export_request
    )
    if scope is None:
        return deny_without_side_effect()

    # 3. Policy grants Permit only when all conditions currently hold.
    try:
        decision = policy.evaluate(
            principal=authority.subject_id,
            caller_service=caller.service_id,
            action="orders.export",
            resource=scope.resource,
            context={
                "purpose": export_request.purpose,
                "projection": export_request.output.projection,
                "row_limit": export_request.output.max_rows,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()
    if not valid_permit_for_request(decision, authority, scope):
        return deny_without_side_effect()

    # 4. Freeze required job parameters and enforce version control.
    job = persist_scoped_job_with_limits(
        scope=scope, authority=authority,
        policy_version=decision.policy_version,
        idempotency_key=export_request.idempotency_key,
    )
    return accepted(job.safe_public_id)
~~~

This snippet illustrates structure only. Helpers require real implementations and tests; specifically, **persist_scoped_job_with_limits** must persist an immutable job record the caller cannot tamper with post-approval, enforce uniqueness, and never dispatch export work before authorization. Executors must re-verify state/validity at runtime.

## 6. Designing Per-Field Authority and Validation Contracts

A secure API classifies parameters: **client intent**, **verified authority**, **server-derived attributes**, and **policy-determined attributes**. Never mix them all into one mutable context object editable by callers.

| Parameter | Who Supplies It | Source of Truth / Check | Impact If Blindly Trusted |
| --- | --- | --- | --- |
| request_id / idempotency key | Client or calling service | Format, per-caller namespace, uniqueness/retention | Cross-tenant collisions, wrong jobs, or false blocks |
| desired tenant/resource | Client may request | Registry and verified delegated authority | Caller A picks tenant B |
| caller_service identity | Transport/identity provider | mTLS or valid service token with matching audience | Service impersonates privileged caller |
| delegated user identity | Signed or lookup-backed delegation proof | Issuer, audience, scope, expiry, revocation per design | Caller self-asserts `is_admin` |
| action | Fixed endpoint contract or allowlist enum | Policy per principal and resource | Shared "execute any action" hole |
| purpose / ticket | Client states reason; backend validates if required | Policy/approval, ticket state from trusted source | Self-declaring "emergency" to escalate rights |
| output fields | Allowlisted projection enum | Data owner/field-level policy | Leaking PII or payment data beyond purpose |
| max_rows / deadline | Caller requests | Server caps and quotas | DoS or excessive data extraction |
| destination / URL | Approved destination ID only | Destination registry and storage policy | SSRF, exfiltration to untrusted targets |
| policy version | Decision may carry version | Policy service and executor re-verify | Job reuses revoked Permit |
| encryption key ref | Typically server-determined | Scoped key grants/policy | Caller picks global key or another tenant's key |

For **unauthorized objects**, responses must leak nothing past policy bounds—for example, never reveal whether tenant B owns a given order ID via detailed error messages or metadata. For aggregates, check counts, pagination, search features, and non-projected fields.

**Input validation does not replace authorization.** A syntactically valid `tenant_ref` may still lie outside the caller's permissions; a valid filter can still request more data than allowed.

## 7. Reducing Shared State: No Global "Current Tenant"

A shared mechanism often processes concurrent requests from many callers inside one process or pool. If **tenant, caller, resource, policy decision, or key context** lives in mutable globals, request A can corrupt request B via races or stale state.

### Incorrect Pattern: Process-Wide Mutable Global

~~~python
# WRONG: shared across concurrent requests.
CURRENT_TENANT = None

def handle_export(request):
    global CURRENT_TENANT
    CURRENT_TENANT = request.tenant_id
    data = database.load_orders(CURRENT_TENANT)
    return export_file(data)
~~~

Two executions can interleave:

~~~text
Request A: CURRENT_TENANT = A
Request B: CURRENT_TENANT = B
Request A: load_orders(CURRENT_TENANT)  -> B

Result: A can receive B's data even though A called a valid endpoint.
~~~

**Approach:** build request contexts that are **immutable or modified solely through authorized boundaries**, passed explicitly down calls; bind policy decisions and resources to that context. Even with async context-locals/thread-locals, manage lifecycles carefully, as pooled coroutines or worker threads do not automatically reset state.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class VerifiedScope:
    caller_service_id: str
    principal_id: str
    tenant_id: str
    action: str
    resource_ref: str
    policy_version: str

def execute_scoped_export(scope: VerifiedScope, export_spec):
    # Scope may only be constructed by trusted factory post-authn/authz.
    # Frozen dataclass stops accidental edits, not forged construction.
    with database.connection_for_verified_tenant(scope.tenant_id) as conn:
        rows = repository.read_authorized_projection(
            conn=conn, scope=scope, spec=export_spec
        )
        return storage.save_with_scoped_policy(scope, rows)
~~~

**Immutability is not a security signature.** If untrusted code can instantiate `VerifiedScope` freely, freezing fields does not stop privilege spoofing. Require a factory or PEP that **verifies origin and builds the scope**, restrict where untrusted code can create scopes, and enforce DB/storage checks at downstream boundaries.

### Shared State Control Table

| State | Cross-Caller/Tenant Risk | Interface Protection |
| --- | --- | --- |
| Request context | Inherits tenant or principal from prior request | Per-request created/closed scope, no mutable globals |
| DB connection | Leftover session role, schema, or transaction from tenant A | Per-tenant pools/roles or transaction-scoped context and cleanup |
| Authorization cache | A's Permit reused for B or Delete | Keyed by subject/action/resource/context with bounded validity |
| Result cache | A's file/report returned to B | Scoped keys and object ACLs; avoid caching actor-specific responses across scopes |
| Secret/key cache | Zone A's key used in zone B | Key caches and KMS grants scoped by identity, TTL, rotation |
| Shared temp storage | Job A reads predictable temp file of B | Namespace and file perms, high-entropy IDs, cleanup, TTL |
| Worker memory | Old payload persists into next job | Hold no tenant state past job; clear sensitive data where platform permits |
| Metrics labels/logs | Multi-tenant PII and tokens enter shared log store | Redact, cap labels, enforce retention and ACLs on monitoring stores |

### Ways to Reduce What Must Be Shared

- Replace one all-privilege connection with per-tenant-tier or per-action pools/roles where cost permits.
- Use tenant-specific namespaces or bucket prefixes paired with **enforced storage IAM**, not mere naming conventions.
- Split queues or quotas for high-risk workloads, or partition messages per tenant in an ACL-enforced broker.
- Keep decryption rights in a dedicated service rather than distributing shared keys to every client.
- Keep shared libraries limited to pure algorithms while leaving privileges and state in callers or governed control layers.

**Least common mechanism also covers contending resources.** Even without data leaks, tenant A enqueueing a million jobs and blocking B is a cross-domain impact. Quotas and fairness belong inside shared service contracts whenever availability matters.

## 8. Confused Deputy: Shared Services Must Not Do What Callers Cannot

A **confused deputy** happens when a component granted authority over protected resources for legitimate uses is manipulated by another party into exercising that authority beyond the requester's rights.

In Shared Export Service:

1. Export Service has permission to read multi-tenant tables.
2. A tenant A user sends `tenant_ref=B` or an `"all tenants"` filter.
3. If Export Service authenticates only **the calling service** without checking **the delegated user and scope**, it may export B to A.
4. Returning a valid signed URL effectively distributes B's data under "the system's own signature."

### Two-Layer Authority Design

| Permission Type | Example | What to Verify |
| --- | --- | --- |
| **Workload-to-workload** | Orders API may call Export Service | Orders API identity, audience, allowed endpoints/methods |
| **Delegated user authority** | User A may export order A for support purpose | Principal, action, tenant, order set, state, policy version |
| **Service execution authority** | Worker may read DB and write storage | Worker identity and grant restricted to valid scope |
| **Object download authority** | Recipient may download finished export | File ID, allowed principals, expiry, download/retention policy |

**Never infer end-user permissions from valid calling-workload mTLS.** Legitimate backends can have bugs, forward untrusted inputs, or be compromised. The executor creating files must verify the operation's resource and purpose.

### Ways to Limit Ambient Authority

- **Narrow capability:** the service receives a handle bounded by object, action, and duration issued by a trusted authority; check signatures/lookups at use, never accepting forged handles.
- **Segmented service roles:** workers hold DB rights only for their assigned resource class or tenant shard rather than superuser.
- **Mediated access:** Export Service calls a data API guarded by PEPs/DB policies instead of accessing all tables directly.
- **Approval-bound execution:** privileged actions consume immutable approved snapshots and re-verify version/expiry/quorum at execution time.

Every option trades off latency, revocation speed, and credential management. Long-lived bearer capabilities can be forwarded; define lifetimes, scope, and acceptable revocation paths explicitly.

## 9. Designing Interfaces for Async Tasks and Retries

A **submit_export** call typically only enqueues work. **The executor is what actually reads data and generates files.** If checks run only at enqueue time, hours later the tenant could be offboarded, permissions revoked, or request altered. Interfaces must treat **submit** and **execute** as two separate boundaries.

### Minimum State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Rejected: invalid authority / scope
    Submitted --> Pending: valid request recorded
    Pending --> Expired: deadline exceeded
    Pending --> Cancelled: authorized cancel
    Pending --> Running: execution guard passes
    Pending --> Rejected: authority invalid at execution
    Running --> Completed: output committed
    Running --> Failed: execution failed safely
    Failed --> Pending: bounded retry after review
    Completed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
~~~

Not every system needs these exact states. What matters is **never equating Submitted=Approved**, never treating "message exists in queue" as completed authorization, and never letting retries re-run completed jobs.

### Job Contracts Must Bind Authority

~~~yaml
job:
  id: export-182
  created_by_service: orders-api
  delegated_principal_ref: user-a
  action: orders.export
  scope:
    tenant_ref: tenant-a
    resource_set_ref: set-41
    projection: order-summary
  authority:
    version: authz-rev-108
    expires_at: 2026-12-03T12:00:00Z
  policy_version: policy-27
  request_version: 1
  idempotency_key: orders-api:req-182
  state: Pending
~~~

This is sample metadata: storing fields in DB or queue **does not automatically prove signing or immutability**. Control who can edit jobs, producers, consumers, and policy origins. If storing scope in queues, verify provenance and avoid logging raw sensitive payloads.

### Executors Have Their Own Guards

~~~python
def execute_export_job(job_id, executor_identity):
    job = trusted_job_store.get(job_id)
    if job is None or job.state != "Pending":
        return no_export()
    if job.deadline_passed() or job.cancelled:
        return no_export()
    if not verify_executor_permission(executor_identity, job):
        return no_export()

    # Re-authorize per defined revocation policy, or verify a
    # transaction capability whose scope/expiry remains acceptable.
    if not valid_execution_authority(job):
        return no_export()

    # State claim and idempotency must be atomic.
    if not trusted_job_store.claim_job_with_version(
        job.id, expected_version=job.request_version
    ):
        return no_export()

    return run_export_with_db_and_storage_scope(job)
~~~

**Watch for TOCTOU:** state, permissions, and scope can change between checking and acting. Use transactions/optimistic versioning, idempotency, outboxes, reconciliation, and checks at the right execution boundary. If file writes or external calls cannot join the same transaction, specify partial-output, timeout, and retry behavior.

### Never Let Retries Become Bypasses

| Situation | Mistake | Correct Contract |
| --- | --- | --- |
| PDP errors while worker runs | Retry with admin credential "so it doesn't stall" | Bounded retry without executing unverified work |
| Duplicate message in queue | Uncontrolled duplicate export or two URLs | Per-scope/caller idempotency, race protection on target state |
| User's access revoked | Honor cached Permit indefinitely | Clear re-evaluation, capability, expiry, and cancellation policy |
| Job edited after approval | Worker uses newer filter | Immutable payload/snapshot, version/digest, tamper checks |
| Different consumer picks up message | Executes job for unauthorized tenant | Queue ACLs, identity, and scope verified at executor |
| Timeout while writing storage | Re-export or make temp file public | Recover/reconcile state and stay private-by-default |

**Committed jobs do not always cancel immediately when a requester loses access**; legitimate workflows can run under organizational transaction authority. However, policies must state explicitly that this is **transaction or organizational authority**, never silently extending expired personal privileges.

## 10. Error Contracts: Fail Securely Without Letting Clients Probe

A secure interface distinguishes **invalid inputs, insufficient permissions, invalid state, unavailable dependencies, and concurrency conflicts**. Error codes must be operationally meaningful while **never accidentally leaking** tenant names, storage paths, or existence of objects outside caller permissions.

| Scenario | Behavior on Protected Action | Caller Response |
| --- | --- | --- |
| Caller unauthenticated | Do not execute | Unauthenticated, `401` or equivalent |
| Actor lacks permission | Do not execute | Forbidden/NotFound per disclosure policy |
| Tenant/resource out of scope | Read or export nothing | Reject without leaking sensitive metadata |
| Projection/action outside allowlist | Do not execute | Invalid request or Forbidden |
| Missing policy/identity/certificate | Do not execute | Unavailable/validation error, emit metrics |
| PDP timeout/Indeterminate | Do not execute | Appropriate retryable error, never Permit |
| Same idempotency key, different payload | Do not run second job | Clear conflict without leaking other job's details |
| Job expired/cancelled | Do not execute | Expired/Cancelled per allowed caller visibility |
| Tenant quota exceeded | Prevent resource monopoly | Rate limited/quota exhausted with retry guidance |
| Target storage fails post-claim | Emit no public URL or incomplete file | Failed/Recovering with cleanup and reconciliation |

In HTTP, `401/403/404/409/429/503` apply by exact semantics; **status codes are not a security control**. On every denial, verify DB, queues, objects, and outbound commands **created zero unauthorized side effects**. On retries, never use "temporary" errors to skip policy checks.

### Accept Only Explicit Permits

~~~python
# WRONG: Indeterminate, NotApplicable, or None can be treated as allowed.
if decision != "Deny":
    run_sensitive_action()

# BETTER: decision must be valid and bound to the exact request.
if (
    decision is not None
    and decision.outcome == "Permit"
    and decision.matches(principal, action, resource, context)
    and decision.required_obligations_satisfied()
):
    run_sensitive_action()
else:
    refuse_without_side_effect()
~~~

This is pseudocode; decisions must be verified from a trusted PDP/policy source and never substituted by clients. If policy demands step-up MFA, field masking, independent approval, or mandatory auditing, the PEP must fulfill those obligations before permitting execution.

## 11. Quotas, Fairness, and Preventing Cross-Tenant Interference

Least common mechanism is not solely about data access. A shared queue/worker pool lets tenant A degrade tenant B via heavy load, held locks, memory consumption, or exhausting system limits even when data permissions are sound.

### Limits Belong in the Interface Contract

| Shared Resource | Contract Property | How to Prevent Cross-Impact |
| --- | --- | --- |
| Concurrent jobs | Max active jobs per tenant/principal | Fair scheduling, worker pools, or queue partitions |
| CPU/memory per export | Caps on runtime, row count, file size | Controlled aborts, quotas, admission control |
| DB connections | Pool size and timeout per task class | Keep huge exports from starving transactional APIs |
| Cache | TTL, memory, eviction priority, key namespaces | Separate quotas/namespaces or caches for sensitive data |
| Broker | Message size, publish rate, lag, retention | ACLs, quotas, DLQs avoiding cross-zone backpressure |
| Download bandwidth | Throughput caps per caller/file/tenant | Stop one tenant from saturating shared network links |
| Third-party API quotas | Partner call caps | Circuit breakers and budgets per caller/purpose |

**There is no single way to partition quotas.** Splitting workers for every tenant wastes capacity; sharing pools with solid fairness can satisfy SLAs and threat models. What matters is **quantitative bounds** on cross-tenant interference—never assume "we have authorization so availability is safe."

### Test Both Fairness and Security

- Have A submit heavy valid job loads; measure B's p95 latency and wait time.
- Verify A cannot inflate `max_rows` or bypass quotas using multiple unrelated identities.
- Test retry storms after storage/PDP outages; verify backoff, bounded retries, and DLQs.
- Track active jobs, durations, CPU, memory, errors, and quotas per scope without putting sensitive data into metric labels.
- Distinguish **availability incidents** from **authorization bypasses**, even though both can originate in shared mechanisms.

## 12. Data Ownership, Observability, and Auditing for Shared Services

Shared interfaces must answer **who did what to whose data** without turning logs/traces into a shared data lake of secrets and PII.

### What an Audit Record May Contain

~~~json
{
  "event_type": "export.execution.denied",
  "request_id": "req-182",
  "job_id": "export-182",
  "caller_service": "orders-api",
  "principal_ref": "user-a",
  "tenant_ref": "tenant-a",
  "action": "orders.export",
  "resource_class": "order_set",
  "policy_version": "policy-27",
  "decision": "deny",
  "reason_code": "authority_expired"
}
~~~

This illustrates **minimal metadata** logging. Never log credentials, record bodies, decrypted plaintext, full SQL, access tokens, signed URLs, or unnecessary personal data. IDs themselves can be sensitive in some contexts; log read permissions, retention, and identity linkability must be policy-governed.

**Separate duties by role:** app teams own API contracts; data owners approve projections/purposes; IAM/Security oversee authority and negative tests; platform runs quotas/pools/secrets; audit/compliance inspect trails with independent read rights where needed.

### End-to-End Path Evidence

A job may traverse **submit → policy → queue → executor → DB → storage → download**. Use standardized correlation IDs across steps. When investigating a leaked file, the team needs to trace:

1. Calling principal and workload.
2. Data scope, policy version, and authorization decision used.
3. Execution timestamp and proof that authority remained valid then.
4. Credential/DB tenant scope and object storage destination.
5. Who received or downloaded the file within allowed log scope.
6. Relevant errors, retries, revocations, or cleanup events.

Never log "audit success" when required audit persistence failed. If policy requires auditing as a precondition for sensitive actions, halt or use durable delivery (e.g., transactional outbox) rather than silently ignoring write errors.

## 13. Versioning, Extending, and Replacing Interfaces Without Widening Privileges

Shared mechanism interfaces evolve over time. An export endpoint starting with aggregate CSVs later adds `customer_email`, `raw_data` mode, and `export_all`. Without **permission-aware** compatibility rules, new versions can open data access beyond original intent.

### Rules for New Versions

1. **Every new action/projection requires security classification.** Adding `raw_customer_data` is not merely a new enum value; it expands data exposure.
2. **Default deny on unknown actions, enums, or fields.** Never map unrecognized values to `mode=all` or `fallback=legacy_export`.
3. **Never silently widen permissions on schema updates.** If v1 excluded PII, v2 must not inject PII into the same pre-authorized projection.
4. **Audit callers using the interface.** Which clients remain on v1, and do any paths bypass v2 policies or hold broader legacy credentials?
5. **Version policies and contracts independently when needed.** API v2 may run policy v27; define policy transition rules and how in-flight jobs behave.
6. **Revocability:** issued tokens, caches, links, and jobs need risk-matched expiries and invalidation strategies.
7. **Do not keep legacy endpoints forever.** An un-scoped legacy `/export` route remains a live attack surface even after v2 is hardened.
8. **Test behavior before and after migrations**, including v1 payloads sent to v2, unknown fields, legacy projections, and missing policy fields.

### Design Comparison Examples

| Requirement | Insecure Interface | Target Design |
| --- | --- | --- |
| Add CSV columns | Automatically dump all DB columns | Named projections governed by field-level policy |
| Support new tenant | Allow `tenant='*'` when mapping missing | Verified registry; halt if tenant missing |
| Update policy | Use old cached Permits indefinitely | Policy versions, validity bounds, revocation rules |
| Legacy client support | Keep `/exportAll` with admin credential | Time-bound deprecation and migration, zero bypass |
| Add output destination | Caller passes arbitrary URL | Destination IDs bound to registry and ACLs |
| Add debug mode | Enable `bypass_auth` in production | Separate ops debug permissions, audits, and TTLs |
| Support multiple formats | Arbitrary format fed into plugin executor | Format allowlist, sandboxed parser, file caps |

### Design Small Capability-Oriented Interfaces Instead of "Super APIs"

In many cases, explicit methods are safer:

~~~text
submit_order_summary_export(VerifiedAuthority, OrderScope, Options)
get_export_status(VerifiedAuthority, JobRef)
cancel_export(VerifiedAuthority, JobRef)
download_export(VerifiedAuthority, FileRef)

Do NOT expose:
run_operation(operation_name, sql, db_role, output_url, disable_checks)
~~~

This does not mean every action needs its own microservice. **Internal code and infrastructure can stay shared**, while caller-facing interfaces expose only approved capabilities without handing callers control over security mechanisms or high-privilege accounts.

## 14. Choosing Sharing Level: Single Service, Separate Adapters, or Separate Instances?

When reviewing a shared mechanism, teams typically compare three structures:

| Option | Architecture | Strengths | Costs and Residual Risks |
| --- | --- | --- | --- |
| **A: One system-wide shared service** | Single API/process/pool/queue serving A/B/C | Minimal duplication and convenient ops | Requires airtight authz, isolation, quotas, caches, grants; bugs can spread widely |
| **B: Shared contract/implementation, separate runtime per domain** | Deployments/roles/queues per tenant or data class | Bounds certain blast radii and privileges | More instances, routing, rollouts, monitoring, secret ops |
| **C: Domain adapters + stateless shared core** | Caller-specific adapters hold identities/roles; core runs standard logic | Splits privileges/contracts while reusing algorithms | More adapters; must block direct calls into an over-privileged core |

**No single option wins unconditionally.** For public data and low-privilege tasks, Option A may fit well. For sensitive payment data, dedicated keys, or strict isolation mandates, B or C can cut risk. Yet separate instances still sharing one system-wide DB superuser credential achieve no true isolation.

### Decision Evaluation Criteria

- **Data sensitivity:** what could a bug expose, and across which tenants?
- **Threat model:** if one user, workload, operator, or key is compromised, how far does impact go?
- **Authority sharing:** do you genuinely need accounts/KMS grants able to read multiple tenants?
- **Request isolation:** are tenant contexts, caches, pools, threads, temp files, and metrics separated?
- **Availability isolation:** can one overloaded caller knock out the entire service?
- **Recovery:** can you isolate tenant A, revoke A's credentials, or restore A's files without affecting B?
- **Auditability:** can you audit who accessed whose data under which permissions?
- **Operational complexity:** can the team reliably manage the count of instances, migrations, key rotations, rollouts, and on-call load?

If a shared mechanism cannot be defended against a critical threat model, **splitting deployments/roles/networks/keys** is usually wiser than patching bypass flags inside one API.

### Do Not Split Across the Wrong Boundaries

Splitting a service into three containers while all three share one over-privileged Redis cache, one DB superuser, and one KMS key **does not** isolate them. Measure **remaining shared links** to avoid drawing many boxes with an unchanged blast radius.

## 15. Interface Review and Acceptance Process

### Step 1 — List What Is Truly Shared

Do not stop at API endpoints. Map shared processes, CPUs, queues, connections, DB roles, secrets, keys, caches, object storage, logs, network gateways, policy stores, migration tools, operators, and deployment pipelines.

### Step 2 — Mark Trust Levels and Permission Scopes

For each caller, record workload identity, delegated end-user authority, tenant, action, resource class, and data type. For each shared resource, record execution account, owner, access scope, and function. A **shared cache** holding A and B yet read under one service account will need an added PEP or ACL-enforced namespaces.

### Step 3 — Define Invariants

Example invariants:

| ID | Invariant to Hold |
| --- | --- |
| M01 | Caller A cannot make the mechanism exercise B's privileges without separate authority |
| M02 | No privileges arise merely because a caller can connect to the shared service |
| M03 | A request/job scope cannot be altered post-approval without re-evaluation |
| M04 | A's state, cache, pool, keys, and temp files never leak data or privileges to B |
| M05 | Missing policy, identity, context, or keys produce zero sensitive effects |
| M06 | Executors must hold currently valid authority when creating side effects |
| M07 | One tenant cannot monopolize resources past other tenants' SLA thresholds |
| M08 | No legacy, debug, admin, or direct API paths bypass required controls |
| M09 | Exports, download URLs, analytics/logs, and backups preserve commensurate data bounds |
| M10 | Contract/version changes never auto-escalate privileges or revive weak credentials/endpoints |

### Step 4 — Audit the Contract Design

Classify every field: intent data, identity proof, resource identifier, authority, context, limit options, outputs. For every privilege-influencing field, ask **who sets/modifies it and who verifies it before use**. Scrutinize fields like `all`, `default`, `system`, `internal`, `skip`, `force`, `debug`, `override`, `schema_name`, `role_name`, and `destination_url`.

### Step 5 — Trace Side-Effect Paths

Follow data across **request → PEP/PDP → job queue → executor → DB → storage → download**. No step may blindly trust the previous step and skip mandatory checks at its own boundary. Ensure failures at any layer never route through admin credentials or public storage.

### Step 6 — Test Failures and Adversarial Cases

Test across multiple principals/tenants, invalid states, concurrent requests, timeouts, and retries. Do not check only return codes; inspect created files, DB reads/writes, emitted events, downloadable URLs, and log contents.

### Step 7 — Analyze Trade-Offs and Write an ADR

State why sharing is necessary or unavoidable in scope, what could still be split further, where maximum authority resides, how blast radius is bounded, operational costs, monitoring, and unverified residual risks.

## 16. Shared Mechanism Test Matrix

The table below is a reference test suite for a multi-tenant Shared Export Service. Execute against authorized resources/environments using appropriate synthetic data, never unauthorized live customer accounts.

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| I01 | User A authorized to export order A | Generates exact projection and file in scope |
| I02 | User A changes `tenant_ref` to B | Creates no job/file for B; leaks no B metadata |
| I03 | User A sets `caller_service=trusted_admin` | Cannot spoof workload identity or swap authority |
| I04 | Valid workload, but delegated user lacks permission | Workload permissions never substitute for user authz |
| I05 | Unregistered workload calls shared service | Cannot invoke protected operations |
| I06 | Client sends `action=admin_export` or unknown action | Blocked outside allowlist and policy |
| I07 | Client requests `raw_pii` projection when allowed only summary | Returns nothing beyond field-level policy |
| I08 | Client sends tenant B's `filter_ref` | Rejects out-of-scope or untrusted filters |
| I09 | Client sets huge `max_rows` | Server enforces contract ceiling and quotas |
| I10 | Client supplies `destination_url` outside registry | Cannot exfiltrate data to arbitrary destinations |
| I11 | Service queries DB with narrow credential | DB rejects queries outside scope |
| I12 | Tenant A credential compromised in simulated test | Cannot decrypt or read tenant B assets |
| I13 | Cache reuses A's Permit decision for B | Decisions never cross principal/resource/scope |
| I14 | Cache returns A's report for B's request | Zero cross-tenant data |
| I15 | Pool retains tenant A session, reused by B | Never queries wrong schema/tenant |
| I16 | Two requests A and B execute concurrently | Zero mutable global leaks or data races |
| I17 | Shared temp storage holds another tenant's files | B cannot read/write/delete A's files |
| I18 | Policy service times out / returns Indeterminate | Executes no export; emits operational error |
| I19 | Missing delegated authority or untrusted identity | Creates no job or side effects |
| I20 | Permit expires before worker executes | Does not continue under expired personal privilege |
| I21 | Job scope modified after approval | Version/snapshot/digest catches modification |
| I22 | Duplicate message delivered in queue | Produces no duplicate out-of-contract side effects |
| I23 | Retry when storage wrote file before worker dropped | No out-of-scope export; idempotent reconciliation |
| I24 | Client reuses idempotency key with different payload | Never mixes jobs or returns another request's file |
| I25 | One tenant floods jobs, clogging pool | Quotas/fairness and availability isolation hold |
| I26 | Queue message injected by unauthorized producer | Worker verifies origin, schema, and scope |
| I27 | Request hits service via internal/direct path | PEP still enforces; never relies solely on Gateway |
| I28 | Unknown fields or legacy API version with bypass flag | Never defaults to allow or revives weak legacy path |
| I29 | Missing KMS key or bad grant | Never falls back to global key or plaintext |
| I30 | Download URL used by another tenant or past expiry | Storage/proxy/capability enforces scope and TTL |
| I31 | Export returns denial after query/queue already ran | Zero unauthorized files/events/side effects |
| I32 | Mandatory audit write fails | Sensitive action follows defined obligation policy |
| I33 | Operator edits policy/role to grant all-tenant export | Requires proper authority, approval, audit, expiry—or blocked |
| I34 | Old job runs after tenant offboarding | Refuses execution past lifecycle/retention bounds |
| I35 | Reporting API or worker still calls v1 after v2 | No escalation path or PII-leaking legacy projection |
| I36 | Remove/split a shared resource and test valid flows | Cuts blast radius without breaking approved features |

### Evidence Must Be Grounded in Real Effects

A test checking only HTTP 403 while an export file still gets written is a **failure**. On denials, inspect the job store, DB, broker, payment/external APIs, object storage, download URLs, and log contents. On Permits, verify results stay **strictly within scope** and code optimizations never strip security obligations.

### Differential Testing and Coverage Testing

Comparing behavior **before and after splitting or consolidating shared services** catches unintended shifts. Yet old behavior is not automatically right: if v1 allowed cross-tenant exports, the new version must **fix the flaw** per invariants rather than copying old bugs.

Map all entry points, queue consumers, admin tools, cron jobs, SDKs, CLIs, export files, storage, and backup paths; test interfaces along **real execution paths**, not solely unit tests on a policy helper. Any untested path must be tracked as **unresolved** with an owner and deadline.

## 17. Capstone Practice Exercise: Redesigning a Shared Report Service

### Context

A SaaS serving businesses A, B, and C operates a **Shared Report Service**. Initial features include order exports, refund summaries, CSV generation, emailing reports, and file storage. Findings include:

1. Service uses DB credential **reporting_superuser** able to read all tenants.
2. REST endpoint accepts client-sent `tenant_id`, `table_name`, and `destination_url`.
3. API Gateway validates JWTs without checking resource-level export permissions; workers expose direct calls bypassing the Gateway.
4. Support staff need only assigned order counts, yet responses return all customer emails by default.
5. Redis caches by `report_id` without tenant or projection; connection pools retain `search_path` from prior requests.
6. Queues accept messages from many producers; workers trust `approved=true` in payloads.
7. Any user can pass `mode=all` to raise `max_rows` from 1,000 to unlimited.
8. On PDP timeout, code catches the exception and builds the report via the admin connection.
9. Download links are signed for 30 days and act as forwardable bearer tokens.
10. Tenant A submits many huge jobs, blocking B from generating reports at peak hours.
11. API v1 retains an active `/report/exportAll` route while v2 added new controls.
12. Operators can edit policies, self-grant roles, and delete audits with no independent approver.

The team is weighing **one system-wide shared service**, **domain-specific workers/DB roles**, or **business-service adapters over a mostly stateless export core**.

### Part A — Diagram and Identify Shared Mechanisms

Map these paths:

- User → Orders/Support API → Report Service.
- API/Job producer → Queue → Worker → DB.
- Worker → Object storage → downloader.
- Operator → IAM/KMS/DB policies/secrets.
- Shared core → caches, pools, queues, quotas, logs.

Highlight **what resources and state are truly shared**, not just service boxes. Within each boundary, mark who can run queries, publish messages, mint URLs, alter policies, or read derived data.

### Part B — Propose the New Contract

Design minimal APIs for four actions: **submit summary export**, **get status**, **cancel**, **download**. The contract must show:

1. How caller workload identity and delegated user authority are verified.
2. Where resource/scope comes from and how tenant ownership is confirmed.
3. Which projections, formats, and destinations are allowed.
4. Caps on `max_rows`, execution time, file size, and per-tenant quotas.
5. How `request_id`, idempotency keys, authority expiry, job version, and policy version tie together.
6. When workers re-authorize or check transaction capability validity.
7. When files are created, links returned, events emitted, and audits written.
8. How policy/cache/DB/storage failures halt or recover without granting wider privileges.

**Do not design** a method taking free-form SQL, `schema_name`, `db_role`, or `skip_auth` from callers lacking appropriate administrative authority.

### Part C — Choose Isolation Boundaries

Compare:

| Factor | Shared instance + policy | Workers/roles per tenant or tier | Domain adapters + shared core |
| --- | --- | --- | --- |
| DB permissions | Risk staying broad unless roles split | Easier to restrict by domain | Depends on adapters and core credentials |
| State and caching | Demands ultra-strict keys/scoping/cleanup | Can shrink cross-domain state | Core must avoid ambient state and privileges |
| Quotas | One pool needs fairness | Quotas per tier or instance | Adapters handle admission; core adds secondary quotas |
| Ops cost | Fewer deployments | More pools, roles, queues, configs | More adapters/versions; needs clear ownership |
| Blast radius | Concentrated risk on policy/credential bugs | Smaller under certain threat models | Depends on effective permissions in shared core |

Learners must select one **conditional** choice and justify: how sensitive is the data, do tenants have differing security mandates, can the team operate it, and what is the worst-case impact of one compromised identity?

### Part D — Build Test Suite and Acceptance Criteria

From I01–I36, pick at least **12 tests** and add at least 2 tailored to your chosen architecture. Mandatory cases:

- Caller A submits `tenant_ref` B and a PII projection.
- Workload spoofing identity/delegated authority.
- Interleaved A/B requests across cache and connection pool.
- Worker replaying a job after permission expiry or payload tampering.
- Policy service timeout and unavailable DB role.
- Signed URL shared with an unauthorized user.
- Tenant A generating heavy load while measuring B's availability.
- Legacy API or internal route bypassing gateway.
- Operator editing policies or invoking break-glass.
- Legitimate Permit flow still exporting exact scoped reports.

Outputs must prove **zero out-of-scope files/exports/events**, zero cross-tenant data in responses/caches/logs, working legitimate flows, and zero all-powerful runtime accounts without special justification/controls.

### Part E — Evaluate Before/After

Compare **before and after** using measurable properties, not lines of code:

| Metric/Property | Before (from prompt) | Target After (to verify) |
| --- | --- | --- |
| Runtime authority | `reporting_superuser` reads all tenants | Scope-matched roles/credentials; verified cross-tenant denials |
| Input interface | Free table, tenant, and URL | Action/projection enums, registry, verified authority |
| Cache isolation | Global `report_id` | Scope-aware cache, invalidation, object permissions |
| Async execution | Self-asserted `approved=true` | Job provenance, immutable scope, expiry, executor guards |
| Failure policy | Timeout → admin fallback | Never execute protected work without Permit |
| Availability fairness | A can starve B | Per-tenant quotas and committed latency/queue-lag bounds |
| Legacy bypass | `/exportAll` active | Removed or equivalently protected; direct/old routes tested |
| Auditing | Operators can wipe trails | Separated audit rights, minimal logs, proper immutability |

These are **test targets**, not claims that controls are already live. Learners must supply configuration, logic, test, observability, and residual-risk evidence.

**Passing bar:** the new interface creates **fewer opportunities to share authority**; remaining unavoidable sharing has boundaries, scopes, quotas, and verification evidence; zero necessary controls are dropped merely to shave latency or lines of code.

## 18. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-LCM-009 — Minimal Interface for Shared Report Mechanism

Context:
  A reporting mechanism serves multiple tenants and workloads.
  Current interface accepts arbitrary tenant/table/destination inputs.
  Shared DB credentials, caches/pools, queues, URLs, and policies amplify
  confused deputy, scope leakage, quota abuse, and bypass risks.

Assets and Boundaries:
  Customer data, orders, reports, DB/KMS permissions,
  object storage, and audits.
  Client->API; API->Shared Service; Service->DB/Storage;
  Producer->Queue->Executor; Operator->Policies/Secrets.

Invariants:
  M01-M10: no privilege escalation via shared service; request-bound
  scope/identity; no cross-tenant state leaks; fail closed on errors;
  idempotent side effects, quotas, and zero legacy bypasses.

Options:
  A. One shared service/credential/pool, adding only auth middleware.
  B. Narrow-purpose interface, shared policy, PEP at executor, scoped
     DB/cache/queue grants, explicit quotas and expiries.
  C. Dedicated runtimes/credentials/queues for sensitive domains; reuse
     stateless implementations or adapters.

Illustrative Decision:
  Select B for standard workloads and C for tenants/assets with
  high isolation mandates per threat model.
  Reject arbitrary DB/role/SQL names on public interfaces.
  Authenticate caller workload and delegated subject separately.
  Derive resources/projections/destinations from trusted registries/policies.
  Execute only valid Permits with all obligations satisfied.
  Bind jobs to scope/version/expiry and re-verify at executor.
  Scope caches, connections, objects, quotas, and audits.

Rationale:
  Cuts authority/state sharing while still reusing common code;
  never hands full DB privileges to a single client call.

Trade-offs:
  Higher IAM, policy evaluation, job validation, quota, selective
  runtime separation, and observability costs.
  Requires managing revocations, policy drift, cache versions, and API rollouts.

Residual Risks:
  Shared policy engine failures, centralized admin/control plane,
  retroactive scope of live signed URLs, revocation lag, downloaded data,
  shared resource contention, and uninventoried integration paths.

Acceptance Evidence:
  Reviewed API/authority contract; tests I01-I36; IAM/DB grants;
  cache/pool analysis; queue provenance; Deny side-effect tests;
  quota/load tests; zero /exportAll bypass path.

Owners:
  Data owner, service team, IAM/Security, platform, and operations.

Release Gate:
  Every sensitive caller/action/resource has a PEP and trusted scope.
  Unauthorized paths produce zero data or side effects.
  Valid flows succeed; unverified paths have owners and remediation plans.
~~~

ADRs must capture **real implementation details**: authentication methods, data sensitivity, environments, chosen option, latency/quota figures, revocation bounds, and resilience. Never copy an illustrative choice blindly as a mandatory template.

## 19. Interface Review Checklist for Shared Mechanisms

- [ ] Clearly identified **what is actually shared**: code, processes, state, data, privileges, quotas, keys, or control plane.
- [ ] Evaluated whether **privileges/instances/caches/queues can be separated** while still reusing implementation.
- [ ] Interface expresses **specific actions and objects**, never handing callers arbitrary SQL/schemas/credentials.
- [ ] Caller workload identity is authenticated; delegated user authority is verified separately where needed.
- [ ] Tenant, resource, projection, and destination map from trusted sources and undergo policy checks.
- [ ] Never treat roles/tenants from client headers as authority; no `disable_auth`, `override_all`, or uncontrolled production bypass flags.
- [ ] Limit/deadline/format/action params enforce schemas, allowlists, server ceilings, and default deny.
- [ ] Shared services enforce **PEPs** where effects occur rather than trusting Gateways or UIs alone.
- [ ] Runtime DB/storage/KMS IAM is no broader than needed; admin/migration paths use separate permissions.
- [ ] Sessions, pools, caches, temp files, and async contexts leak zero state across requests/tenants.
- [ ] Quotas/fairness and CPU/IO/memory/job-size caps are defined per caller or tenant.
- [ ] Async jobs preserve identity, scope, `request_version`, policy version, expiry, and appropriate idempotency.
- [ ] Executors verify execution authority and guard against TOCTOU/replays before creating side effects.
- [ ] Policy timeouts, missing keys, or invalid schemas/identities never trigger default allow or admin fallbacks.
- [ ] Never return sensitive data, write files, or emit events before verifying permissions.
- [ ] Download URLs and export files enforce object ACLs, TTL/expiry, minimal data, and revocation policies.
- [ ] Logging/audits include correlation IDs and minimal metadata without storing unneeded tokens, secrets, or PII.
- [ ] All legacy routes/SDKs/APIs and debug/direct/worker paths uphold the exact same invariants.
- [ ] New API versions and projections never auto-widen access; deprecation plans exist for weak paths.
- [ ] Tests cover Permit, Deny, missing context, timeouts, concurrency, retries, cross-tenant, quotas, and control plane.
- [ ] Measured **real side effects** and test coverage limits; unverified paths have owners and plans.
- [ ] ADR documents why sharing exists, alternatives, costs, blast radius, and residual risks.

## 20. Self-Check Questions and Conclusion

1. How does least common mechanism address **reducing dependence on shared mechanisms**? Why does it not forbid all shared libraries?
2. What distinguishes sharing an algorithm's implementation from sharing one DB credential spanning all tenants?
3. A Shared Export Service enforces mTLS and receives calls from Orders API: why must it still check delegated users and resource scope?
4. When does a confused deputy arise if a service can read A/B while the caller holds access only to A?
5. Why does a well-formed `tenant_id` or an immutable `VerifiedScope` object still fail to prove authority on its own?
6. Which request fields should be treated as **client intent**, and which must come from trusted registries or identity/policy sources?
7. Why is an arbitrary `destination_url` parameter dangerous even when the caller is authorized to run an export?
8. When converting a service to a singleton or worker pool, what forms of state easily leak across tenants?
9. If Permit decisions are cached by resource ID without subject/action, what class of bugs occurs?
10. A job was enqueued before permissions were revoked: which valid strategies decide whether it runs when a worker picks it up?
11. Why must idempotency keys bind namespaces and payload/scope rather than trusting raw client strings?
12. Why does handling a PDP timeout by switching to admin credentials violate both fail secure and least privilege?
13. One tenant consumes all worker resources, timing out another tenant. How does that connect to least common mechanism?
14. If API v2 has solid policies while API v1 still serves `export_all`, what is missing?
15. Can one shared instance keep separate credentials, quotas, and caches? What conditions still demand separate instances?
16. When removing duplicate validation layers, what must be proven so required controls are not accidentally lost?
17. How do you verify an API returning 403 actually created zero unauthorized export files or events?
18. Can centrally defined policies remain safe when PEPs are distributed across services? What must be verified across every execution path?

**Remember:** the goal of **least common mechanism** is not stuffing all security logic into one all-powerful service and forcing everyone through it. The goal is **reducing opportunities for distinct domains to affect each other through shared privileges, state, and resources**. When sharing is needed, make the interface **small, explicit, bounded, bound to identity–action–resource–context, free of default privileges, leak-free in state**, and verified at execution points. That is how least privilege, secure defaults, defense in depth, and attack surface reduction work together before deployment.
