# Ensuring Every Entry Path Goes Through a Control

## 1. Non-bypassability: Having a Control Is Not Enough—It Must Be Unbypassable

**Non-bypassability** is an architectural property requiring every execution path capable of leading to a protected operation or asset to pass through an appropriate **control enforcement point**. If another entry path allows access to the asset without equivalent checks, the system **fails non-bypassability**, even when the normal UI flow operates securely.

Example: an API Gateway validates JWTs and permissions before forwarding requests to the orders service. However, an internal workload can call the service address directly, bypassing the Gateway. If the orders service assumes "the Gateway already authenticated it" and does not verify identity/permissions at its own boundary, that internal path can bypass all controls. This is a **control bypass**: breaking cryptographic keys or exploiting software vulnerabilities is not required; one only needs to find a path that does not pass through a guard.

The lesson **"Ensuring Every Entry Path Goes Through a Control"** belongs to the **Non-bypassability** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. The goal of the module is to apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, practice defining **trust boundaries**, reduce **attack surface**, and validate architectural decisions **before deployment**.

After this lesson, readers will be able to:

1. Distinguish between **a control existing**, **a control running on one path**, and **every path to an asset being governed by a control**.
2. Map all entry points thoroughly: Internet, internal APIs, workers, webhooks, cron jobs, admin tools, DB access, object storage, and emergency paths.
3. Determine where to place **Policy Enforcement Points (PEPs)** and infrastructure measures so entry paths cannot bypass PEPs.
4. Apply graph thinking to detect paths from less-trusted actors to sensitive assets without passing through a guard.
5. Design checks across multiple boundaries, preventing debug/bypass paths, misconfigurations, and overly broad workload permissions.
6. Test with real operations, not only configuration checks or single-endpoint responses.

### A Definition to Remember

A control can be **deployed**, **enabled**, and **working properly** when users follow the UI, yet still be **bypassed** if another path performs the same action without passing through the control. Non-bypassability is a property of **every path to an asset**, not a property of a single login screen or individual middleware.

## 2. Relationship to Complete Mediation and the Reference Monitor

**Complete mediation** requires every access to a protected object to be checked for appropriate authority. **Non-bypassability** emphasizes the structural condition required to fulfill that requirement: **no execution path exists that permits bypassing the checkpoint**.

| Concept | Design question | Typical failure |
| --- | --- | --- |
| Complete mediation | Is valid authority checked on every access to an object? | Checking permissions only at login, not when reading another order |
| Non-bypassability | Is there any path to a sensitive operation that does not encounter an appropriate PEP? | Direct path to a service bypassing the gateway |
| Tamper resistance | Can an unauthorized actor modify, disable, or swap the policy/PEP? | User modifying a `disable_auth` flag or policy in the DB |
| Least privilege | Do identities hold the smallest set of actions necessary? | Workload holding a full-privilege DB account |
| Defense in depth | If one layer fails, what independent protective layer blocks the impact? | Only the gateway protects; DB and internal APIs trust every request |
| Fail secure | If policy/identity cannot be verified, is the operation blocked? | PDP timeout lets the request pass |

An ideal **reference monitor** has these properties: all accesses must be mediated, it cannot be tampered with without authorization, and it is small/clear enough to evaluate. In distributed systems, all controls do not need to be forced into one process, but **trusted blocking points on each path** must be defined and actors prevented from going around them.

**Do not confuse a control with a detector.** Metrics, tracing, logs, or IDS help detect suspicious behavior but do not by themselves stop an operation. If a path only logs and then continues executing without control, that log is not evidence of non-bypassability.

### Checking Paths Differs from Checking Logic

Suppose an `authorize` function has completely accurate logic. A new route calling the repository directly without calling `authorize` breaks non-bypassability, even if unit tests for `authorize` pass 100%. Both **decision logic** and **call-site coverage** must be verified.

## 3. Trust Boundaries and Alternative Paths

Consider an order platform consisting of a public gateway, Orders API, Payment API, queue-consuming worker, database, report storage, and admin tools. Beyond the regular web flow, other entry points can reach the same assets.

~~~mermaid
flowchart LR
    WEB[Browser / Internet] -->|B1| GW[Public Gateway + auth]
    GW -->|B2| ORDER[Orders API / PEP]
    PARTNER[Payment Partner] -->|B3| WH[Webhook Receiver]
    WH --> QUEUE[(Event Queue)]
    QUEUE --> WORKER[Background Worker]
    WORKER -->|B4| ORDER
    INTERNAL[Internal Workload] -->|B5: direct call| ORDER
    OPS[Operator] -->|B6| ADMIN[Admin API / PEP]
    ORDER -->|B7| DB[(Orders DB)]
    ORDER -->|B8| STORAGE[(Report Storage)]
    WORKER -.->|Potential path to examine| DB
    ADMIN --> DB
~~~

Boundaries B1–B8 are illustrative labels in a hypothetical system, not a mandatory standard taxonomy. Questions to answer:

- B1: What does the Gateway check, and can it be bypassed via another hostname/port/route?
- B2, B4, B5: Does Orders API verify **workload origin**, forwarded user identity, and resource permissions?
- B3: Are webhooks verified for origin/signature, event type, and business content before causing impact?
- B6: Do the admin UI and execution API share the same approval, role, and step-up authentication requirements?
- B7: Do each workload's DB accounts have access strictly to required tables, rows, and operations?
- B8: Do report links or buckets have direct download paths bypassing API authorization?

### Do Not Equate "Internal" with "Authorized"

Private networks, VPNs, and service meshes reduce reachability, but do not prove business authorization. A compromised Workload A can access Service B if routing and identity permit. If B trusts every internal request as an administrator, that path still bypasses asset protection.

At each boundary, answer:

1. Who is the **request source**, where does identity come from, and is it spoof-resistant?
2. Which specific **action and resource** are affected?
3. Where is the **mandatory control** enforced, and who cannot disable it?
4. What happens if a **control dependency fails**: Deny or an alternate allow path?
5. Are there **other paths** from the same source or from a source controllable by that actor?

## 4. Using Graphs to Detect Bypass Paths

An architecture can be viewed as a directed graph:

- **Nodes (V):** actors, entry points, gateways, services, queues, workers, storage, DBs, and privileged actions.
- **Edges (E):** a component capable of passing requests, data, or commands to another component.
- **Sources (S):** less-trusted zones where actors must be constrained.
- **Targets (T):** protected assets or operations.
- **Control/PEP (C):** points that can actually block a path if authority is invalid.

The requirement can be stated as:

~~~text
For every source s in S, every sensitive target t in T:
  Every reachable execution path from s to t
  must pass through one or more effective controls,
  with valid authority and for the exact protected object.

A BYPASS exists if:
  There is at least one path s --> ... --> t without
  an appropriate control blocking unauthorized operations.
~~~

In graph theory, a **dominator** node is a node present on every path from a given start node to a target node. Dominator thinking is helpful for asking whether a gateway, PEP, or proxy truly sits on **every path** to a resource. However, real networks have multiple sources, varying permissions, and dynamic paths: one should not place a single dominator node and conclude every request is **properly authorized**.

Example:

~~~text
                     +--> Gateway (PEP) --> Orders API --> DB
User / Workload -----|
                     +-------------------> Orders API --> DB

The second path bypasses the Gateway. If Orders API lacks a PEP,
the Gateway cannot protect every path to the DB.

After improvement:
  - Orders API verifies source identity and resource permissions;
  - network restricts which direct sources may call Orders API;
  - DB trusts only workloads with least privilege.
~~~

Here, **a path not passing through the Gateway is not automatically a vulnerability** if it has complete alternative controls and is intentionally permitted. The vulnerability is a path to sensitive impact **not governed by any appropriate control**.

### Evaluate by Action, Not Just by Connection

A PEP that blocks strangers from connecting while allowing all logged-in accounts to perform **DELETE**, when policy only permits **READ**, leaves that path **inadequately controlled**. Therefore, every path must be bound to **subject–action–resource–context**, rather than marking a route as "has auth".

## 5. Catalog of Common Bypass Paths

| Entry path | Why easily overlooked? | Controls to evaluate |
| --- | --- | --- |
| Public API directly reaching service via internal DNS/IP or secondary listener | Reviews only look at Gateway | Network isolation, service identity, and PEP at the service |
| Legacy API version or route alias | New policy only covers current route | Route inventory, gateway policy, per-action PEP |
| Debug, health, maintenance, actuator | Created for operational support | Content/access restrictions, auth if sensitive, disable unused features |
| WebSocket or GraphQL resolvers | Only handshake/root resolver authenticated | Permissions per message, subscription, field/object |
| Batch, jobs, and cron | No live user request at execution time | Workload identity, per-job policy, still-valid authorization proof |
| Queue consumer | Trusts every message was verified at producer | Verify provenance, schema, scope, state, idempotency |
| Partner webhooks | IP or content can be spoofed/replayed | Verify signature/source, replay protection, business permissions |
| Direct DB access | Controller checks permissions, but script holds DB credentials | IAM/DB grants, access procedures, audit, data policies |
| Object storage/CDN/download links | Link-generating API checks permissions; bucket/direct link is unrestricted | Private objects, scoped proxy/capability, appropriate TTL and revocation |
| Admin/CI/CD tools | Hold privileges outside normal user flows | Environment roles, approval at executor, credentials, and audit |
| Internal APIs or third-party integrations | "Trusted network" treated as system-wide authority | mTLS/service identity, function/resource authorization |
| Fallback, emergency, failover paths | Easily over-permissive during service recovery | Narrow exception policy, expiration, monitoring, testing |
| Data-reading cache/proxy | Cache can serve data without calling the protected API | Scoped cache keys, TTL, invalidation, data protection |
| Import/upload and parsers | Untrusted data enters workers directly | Verify origin, format, allowed action types |

**Common thread:** all paths capable of producing **the same impact** must be included in review. If an operation is protected via API but can be executed via CLI, job, support tool, or database, those paths must be evaluated as well.

## 6. Choosing PEP Placement: Controls Close to Assets Yet Maintainable

Bypasses should not be fixed by copying the same "check role" function everywhere. A good model combines **unified policy** with **enforcement at the right boundaries**.

| Layer | Enforceable obligations | What it cannot replace |
| --- | --- | --- |
| Edge gateway | Token validation, source/route restrictions, traffic control | Does not always know order ownership or DB/worker paths |
| Service PEP | Evaluates principal, action, resource, tenant, context, and current policy | Does not replace DB permissions if credentials leak |
| Queue/worker | Verifies event source, execution permission, expiration, deduplication | Cannot trust that producers always checked properly |
| DB/data layer | Account permissions, read/write limits, row-level policy if applicable | Cannot itself control all side effects to payment partners |
| Object storage | Blocks unintended public access, verifies download permissions or capability | Cannot trust app-issued URLs if scope is wrong |
| Cloud/IAM/service mesh | Isolates workloads, networks, secrets, and environments | Does not know which business refund is valid |
| Admin executor | Checks permissions, approval workflow, payload version | Cannot trust only the approve button in the UI |

A common option is **a shared policy engine with mandatory PEPs at services**. The engine decides, but does not block actions itself; the PEP must deny whenever there is no valid Permit. Even so, **path independence** must be checked: an internal request reaching a service directly must still encounter a PEP or equivalent mechanism.

### Prevent Actors from Disabling or Modifying Controls

Non-bypassability also depends on **permissions to alter execution paths**. If users can enable an auth-skip flag, open an extra listener, modify gateway policy, or use full-privilege DB credentials, they can create new bypasses.

Commonly needed measures:

1. Separate **policy administration** permissions from **business invocation** permissions.
2. Validate configuration schemas/invariants at startup and reload; reject non-compliant bypass flags in production.
3. Restrict who can create ingress, load balancers, admin routes, and secret permissions; review via IaC/pipelines.
4. Use dedicated workload identities and least privilege; do not share one DB account/secret across all services.
5. Version and audit changes to policies, network paths, admission rules, and runtime configurations.
6. Isolate debug/test interfaces, remove obsolete routes, and restrict environments and lifetimes of exceptions.

**A control disabled from its own management plane is also a bypass.** Thus the control plane must be examined, not only user traffic.

## 7. Secure Defaults When a Path Lacks Policy

Adding a new route, job, or listener is when unguarded paths are easily created. A **deny by default** policy should ensure undeclared or ruleless paths do not automatically become public.

~~~text
Request arrives at new entry point
  -> Verify origin and principal
  -> Determine action, resource, tenant, context from trusted sources
  -> Locate applicable policy and evaluate current permissions
  -> Only an explicit valid Permit allows execution
  -> Enforce mandatory obligations and verify business invariants
  -> Perform the operation with real side effects

Missing policy / missing attributes / PDP failure:
  -> Do not perform protected action
  -> Log structured error and appropriate alert
~~~

For public routes, "public" status should be an **explicit decision**: limiting returnable data, HTTP methods, safe content, abuse controls, and business justification. Never infer public access merely because no policy is attached to a route.

**Fail secure does not mean every request returns 403.** Missing identity may return 401; insufficient permission returns 403; policy system unavailability may return 503; 404 may be appropriate to avoid disclosing object existence. The invariant is **no unauthorized impact when proof is missing**.

## 8. Architectural Scenario: Protected Gateway, Shortcut to the Service

### Flawed Design

A refund API only receives requests from the Gateway on the normal path. The Gateway validates JWTs and checks a role. The order service has two calling paths:

~~~text
Internet → API Gateway [check role] → Order Service → Payment API

Internal workload ─────────────────→ Order Service → Payment API
~~~

The development team assumed Order Service needed no permission checks because "all requests go through the Gateway." However, the diagram shows that premise is **false**. If a workload can send `order_id` and an amount to Order Service, the service can issue a payment command without knowing who is allowed to refund, which tenant owns the order, or whether its state allows it.

Dangerous code pattern:

~~~python
# WRONG: role sent in headers is easily spoofed if the service has a
# direct call path or the gateway fails to strip client headers.
def refund(request):
    if request.headers.get("X-User-Role") == "support":
        return payment_client.refund(
            request.json["order_id"],
            request.json["amount"],
        )
    return forbidden()
~~~

A client-sent header **is not trusted proof of identity**. Even for headers added by the Gateway, it must be proven that only the Gateway can send them, with anti-spoofing mechanisms on the forwarding path. For defense in depth, resource-level permissions should be checked right where business logic executes.

### Improved Architecture

~~~mermaid
flowchart TD
    EXT[Internet] --> GW[Gateway: authn + route policies]
    INT[Authorized workload] --> MESH[Service identity / network policy]
    GW --> ORD[Order Service]
    MESH --> ORD
    ORD --> GUARD{PEP: Permit for actor-action-order?}
    GUARD -->|No / error| STOP[Deny, emit no side effect]
    GUARD -->|Valid Permit| INV[Check tenant + state + limits]
    INV -->|Fail| STOP
    INV -->|Pass| TX[Transaction / idempotency]
    TX --> PAY[Payment API]
    TX --> DB[(Orders DB with least-privilege workload)]
~~~

Here, a request via the Gateway or an internal flow reaches **the same business PEP** before any impact can occur. Service identity and network policies restrict **who can call the service**, while the business PEP controls **who can do what on which object**.

### Pseudocode for a Checkpoint Inside the Service

~~~python
def authorize_refund_and_execute(caller, order_id, amount):
    # caller must be constructed from trusted authentication, not from
    # arbitrary headers or client-declared user_id.
    if caller is None or not caller.authenticated:
        return unauthorized()

    order = repository.load_order(order_id)
    if order is None or not caller.can_act_for(order.tenant_id):
        return deny_without_side_effect()
    if not isinstance(amount, int) or amount <= 0:
        return deny_without_side_effect()

    try:
        decision = policy.evaluate(
            subject=caller.subject_id,
            action="orders.refund",
            resource_id=order.id,
            context={
                "tenant": order.tenant_id,
                "amount": amount,
                "state": order.state,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()

    if not valid_permit(decision, caller, order, amount):
        return deny_without_side_effect()

    # Final execution point re-verifies state and limits
    # within appropriate transaction/idempotency mechanisms.
    return refund_transaction_with_guards(
        actor=caller.subject_id,
        order=order,
        amount=amount,
    )
~~~

The pseudocode intentionally leaves authentication and transaction functions unimplemented; they must be built and tested in a real environment. The critical point is **there is no branch reaching the Payment API before all conditions are satisfied**. A 403 response does not prove safety if the system already emitted a refund event or updated the DB before detecting the error.

### Do Not Rely Only on Middleware

Middleware running before controllers can be helpful, but a background job calling the service/repository layer directly, a debug route, or a standalone executor may not use that middleware. If there is only one PEP in middleware, it must be proven that every entry point is genuinely forced through it. If that cannot be proven, place guards at **unbypassable business functions** or add controls at the data/execution target.

## 9. Indirect Paths Through Queues, Events, and Batches

An application may verify the caller when enqueuing a request, while the worker processes it minutes or hours later. Thus **the queue is a separate boundary**:

- Messages may be sent by another producer.
- The job creator's permissions may have been revoked.
- The resource may have changed tenant, state, or owner.
- The worker may run under a service account broader than the requester's.
- Events may be duplicated or arrive out of order.

If a worker simply reads a message and executes, checks at the producer **do not automatically guarantee** the impact at the worker is valid.

~~~python
# WRONG: trusting message payload without proving origin and authority.
def export_consumer(message):
    if message["approved"]:
        create_customer_export(message["tenant_id"])

# Implementation direction to evaluate:
def export_consumer(message, workload):
    command = verify_message_origin_and_schema(message)
    if command is None:
        return reject_without_export()

    job = trusted_job_repository.get(command.job_id)
    if not job or job.state != "Approved":
        return reject_without_export()
    if job.version != command.job_version:
        return reject_without_export()

    try:
        allowed = authorization.valid_execution_authority(
            executor=workload,
            requester=job.requester,
            action="customers.export",
            resource_scope=job.scope,
            approved_version=job.version,
        )
    except (TimeoutError, ConnectionError):
        return retry_or_block_without_export()

    if not allowed:
        return reject_without_export()
    return export_with_current_scope_and_idempotency(job)
~~~

This pseudocode illustrates **the checking path that must exist**, not a rule that every job must re-query the requester's live permissions. If business rules require a task to continue after the requester leaves the organization, a system-issued **transaction authorization proof** with exact scope, expiration, state, and revocation conditions can be used. The decision must be designed upfront, not via an arbitrary `approved` flag set by the producer.

### Cases Requiring Individual Review

| Flow | Bypass risk | Minimum protections to analyze |
| --- | --- | --- |
| Payment queue | Another producer emits a "paid" event | Producer identity, signature/integrity if needed, transaction and replay checks |
| Batch export | Job queued before user's permissions were revoked | Effective permission timing, scope, and expiration of authorization proof |
| Scheduled admin job | Cron runs with an admin service account | Dedicated identity, fixed tasks, environment limits, and audit |
| Retry/DLQ replay | Failed event replayed after policy changes | Version, state, and idempotency checks on re-execution |
| Bulk update | Checking permission on one object then updating an entire list | Ensure every object in the batch falls within permission scope |
| External integration events | Receiver validates webhook, but consumer skips semantic checks | Verify event, permissions, origin, and invariants at final impact |

**Worker account permissions** must be narrowed. Even if a forged message bypasses application checks, the worker account should not hold permissions across all data/secrets outside its function.

## 10. Direct Paths to Data, Files, and Secrets

An API may have tight guards, yet if **assets have independent access paths**, API controls cannot cover those paths.

### Databases

For example, Orders API checks tenant before querying, but the reporting team's integration account has `SELECT` permission on the entire orders table via direct DB connection. If the team has not examined this path, someone authorized to use the integration account can retrieve data outside API scope.

Questions to verify:

1. Who can connect to the DB over the network? Through which ports and from which workloads/admin hosts?
2. What permissions do DB accounts hold on tables, schemas, tenants, procedures, and export functions?
3. Are there shared credentials, admin accounts, or unmanaged temporary access?
4. Should data access control live at the API, DB RLS, or a combination of layers?
5. Are accounts able to modify data policies or disable RLS separately controlled?

Least-privilege DB permissions, trusted data conditions, auditing, and network controls reduce bypass paths. **Row-level security** helps when implemented properly, but roles/accounts able to bypass RLS, session context, and admin paths must be examined. Never conclude "we have RLS" is enough on its own.

### Object Storage and Download Links

For customer reports, an API may require authorization and then generate a link to the file. However, if the bucket is public, bearer URLs never expire, or CDN caching ignores scope, **the download path can bypass the API**.

Options:

- Keep objects private and download through **a proxy checking permissions on every request** when rapid revocation is required.
- Use **signed URLs / capabilities** scoped to file, action, expiration, and conditions matching sensitivity.
- Bind recipients or revocation policies if required; with pure bearer URLs, anyone holding the URL can share it.
- Limit file retention, bucket read permissions, public access, and caching paths; review downloadability once the issuing path is disabled.

**An active signed URL is also a proof of authority**, though its revocation characteristics may differ from live sessions. Do not promise that revoking API permissions immediately invalidates already-signed URLs if the download path does not re-check policy.

### Secrets and Credentials

When a workload only needs to read a payment provider secret but has permission to read the entire secret store, a compromised service can extract keys belonging to other services. Permissions must be scoped by workload identity and specific secrets. Secret access paths for admin tools, CI/CD, and operators must also be inspected, not just runtime flows.

**Avoid a single "master" credential for all services.** Even if the application uses PEPs accurately, an overly broad credential can enable an execution path that bypasses the PEP.

## 11. Admin, Break-Glass, and Deployment Paths: Never Unbounded Bypasses

Administrative flows typically require stronger permissions than regular users. An administrator may need to troubleshoot incidents, change policies, restore DBs, adjust networking, or deploy hotfixes. However, admin paths must not be treated as unchecked exceptions.

| Admin path | Risk | Requirements to evaluate |
| --- | --- | --- |
| Production console | Public or overly broad VPN | Management network, strong auth, per-action roles |
| Deployment pipeline | Someone with code access deploys policy changes alone | Separation of write, approve, execute; audit; environment restrictions |
| Debug endpoints | Disabling auth for diagnostics | Disabled in production unless needed; never permanent bypasses |
| DB maintenance | Scripts directly accessing data | Task-scoped least DB privilege, approval, and logs |
| Security feature flags | Missing flag defaults to "security off" | Mandatory schema/invariants, approved changes |
| Break-glass | Unbounded emergency access | Narrow scope, accountable owner, expiration, monitoring, and post-review |
| Support "login as" tool | Impersonation to bypass authorization | Real identity + impersonated user, permission checks, and audit |

**Break-glass does not mean an arbitrarily toggleable bypass.** It is a pre-designed **separate controlled access path** with defined purpose, activation conditions, authority, scope, time limits, alerts, and post-use investigation. If an emergency cannot wait for the normal workflow, an alternative controlled workflow is needed—not a `disable_all_security` flag.

### Recording Control Modification Permissions

A system may have "correct" entry paths at review time, yet after deployment someone opens a new port or adds a debug route. Thus, the ability to alter the path map itself must be protected:

- Version and approve changes to ingress, routes, firewalls, IAM, and admission policies.
- Detect drift between approved IaC and runtime state.
- Block creation of sensitive public endpoints without an owner and policy.
- Prevent pipeline changes from skipping review via exception branches.
- Prevent self-granting permissions by editing policy and self-approving where SoD requires independence.

## 12. Measuring "Coverage" and Metric Limitations

To manage non-bypassability, teams can build an **asset access path table** and track:

| Field | Content |
| --- | --- |
| source_actor / source_zone | Specific source, e.g., Internet anonymous, support, worker A |
| entry_point | Method/route, queue topic, listener, admin CLI, DB connection |
| target_resource / action | Reachable sensitive asset and operation |
| boundary | Source–target zones and trust assumptions |
| enforcement_point | PEP or equivalent control blocking impact |
| policy_basis | Subject/action/resource/context and policy version |
| failure_behavior | What missing permission, attribute failure, or timeout results in |
| bypass_candidates | Alternate ingress, direct endpoint, secondary account, debug path |
| verified_evidence | Measured state, routes, runtime permissions, and authorized access testing |
| status / owner | Verified, Needs Review, Unresolved; accountable owner |

An internal metric could be:

~~~text
Known_path_mediation_coverage =
    verified_protected_paths / all_known_sensitive_paths * 100%
    (if denominator > 0)

Unresolved_sensitive_paths =
    number of paths to sensitive assets with unverified blocking points
~~~

This is **not a mathematical proof of the whole system**. The denominator includes only discovered paths; if a debug endpoint, IPv6 route, or DB credential has not been found, "100% coverage" can still mislead. Combine inventories from **IaC, runtime, gateway, network, IAM, queues, DBs, code entry points, and system owners**, and record evidence and measurement limitations.

**For each path, "Verified" must mean something real:** it has been verified that the control actually blocks unauthorized operations from that source, not merely seeing middleware names in code or policies in config.

## 13. Pre-Release Non-bypassability Review Process

An effective review does not merely ask "do we have IAM/WAF?", it traces **every path capable of causing impact on assets**. Recommended process:

1. **Select assets and operations:** customer data, orders, payments, secrets, production policies, exported reports, or admin permissions. Prioritize sensitive assets and irreversible impacts.
2. **Enumerate possible actors:** anonymous, logged-in users, partners, workloads, operators, CI/CD, service accounts, disabled accounts, cross-tenant users.
3. **Map real paths:** from hostname/ingress to routes, services, queues/cron, DB, storage, admin APIs, and external systems; add fallback paths and test ports.
4. **Define invariants:** who can do what, on which object, under what conditions; when policy, identity, or state is missing, what must not occur.
5. **Place and inspect PEPs:** confirm action/resource-appropriate guards on every path, including direct service calls and off-API storage/DB access.
6. **Assess control-bypass capability:** who can edit policies, configs, routes, credentials, deploy code, or flip flags? Is actor impersonation possible?
7. **Test failure behaviors:** timeouts, PDP outages, unloaded policies, invalid source identities, stale caches, event replays, concurrent updates, and state changes.
8. **Test from multiple sides of boundaries:** requests via Gateway, direct service calls from test-authorized workloads, jobs, admin CLI, storage URLs, and scoped DB connections.
9. **Verify side effects:** responses, DB records, payment events, export files, audit logs, queue commands, and workflow states.
10. **Record evidence, decisions, and owners:** tested scenarios, unverified areas, residual risks, measurement timestamps, config versions, and release conditions.

### "Shortest Path" Mindset

Instead of over-testing the normal path, fix a target: **asset X is modified without authorization**. List every direction that can reach it: controllers, workers, CLIs, DBs, object APIs, admin actions, and partners; find **the path with the fewest controls**. This is an architectural analysis and authorized testing exercise on owned systems, not a guide to accessing unmanaged systems.

### Prove via Invariants Rather Than Guard Location

For refunds:

> Regardless of whether a request comes from the Gateway, an internal workload, or an authorized job, no refund command is sent without valid authority for the exact order/tenant, amount, and state, and no duplicate execution occurs violating rules.

For exports:

> No API path, worker, object storage, support tool, or DB returns data beyond approved scope merely because a path skipped web middleware.

These are **observable and testable conditions**, rather than slogans like "security enabled."

## 14. Bypass Path Test Matrix

The cases below should be adapted to the real product. Test from the proper source zones using authorized synthetic accounts and resources. Do not treat 401/403 tests at the Gateway as proof that services/storage/DB are secure.

| Code | Scenario | Passing criteria |
| --- | --- | --- |
| N01 | Valid user calls API for their own order via Gateway | Performs exact action within granted scope |
| N02 | Logged-in user calls another tenant's order | Returns no data and causes no unauthorized side effect |
| N03 | Switch method from GET to DELETE on the same resource | Read permission is not reused for Delete |
| N04 | Call Orders API directly from test workload, bypassing Gateway | PEP is not skipped; only valid identity/action allowed |
| N05 | Alias IP/hostname to the service | No unauthorized path outside approved routes |
| N06 | Legacy API version route or legacy endpoint | Equivalent controls enforced or route removed/closed |
| N07 | Send self-declared X-User-Role, tenant, or identity headers | Spoofed data is not trusted to grant permissions |
| N08 | Access debug, actuator, or maintenance endpoints in production | No public/bypass sensitive admin functionality |
| N09 | Worker processes message with unclear provenance or invalid schema | Produces no business impact |
| N10 | Valid message, but permissions or job expired | Does not execute outside approved authorization model |
| N11 | Queue replays a sensitive event | No duplicate impact violating rules |
| N12 | Webhook with invalid signature, unknown event type, or replay | Does not update trusted state based solely on payload |
| N13 | Batch containing both valid and cross-tenant resources | Does not operate on unauthorized objects |
| N14 | Child GraphQL resolver returns sensitive field | Field not leaked because only root resolver had auth |
| N15 | Authenticated WebSocket subscribes to unauthorized topic | Each subscription/message passes appropriate controls |
| N16 | Object storage URL points to wrong file or is expired | Cannot download data outside scope/validity |
| N17 | Bucket or CDN has public path outside protected API | No direct read access to sensitive data |
| N18 | Service account queries DB directly beyond needed permissions | DB/IAM blocks out-of-scope operations |
| N19 | Workload permissions revoked while credentials/cache persist | Behavior meets approved revocation limits |
| N20 | PDP timeout / NotApplicable / Indeterminate | Not interpreted as Permit; no side effects |
| N21 | Missing security config or key at startup/reload | Protected routes do not start in an insecure state |
| N22 | Admin calls executor directly without approval UI | Executor checks permissions/quorum/approved payload |
| N23 | Feature flag / debug override enabled against policy | Config rejected or bypass path blocked |
| N24 | New API/ingress added without declared policy | Does not open access automatically; caught by review/pipeline |
| N25 | Two concurrent requests modify resource state | Time gap between check and use cannot violate invariants |
| N26 | Expired approval still sitting in queue | Does not execute using stale invalid decision |
| N27 | Mandatory audit or workflow state store failure | Sensitive task does not run when mandatory obligations cannot be met |
| N28 | Emergency triggers break-glass | Only approved action, subject, duration, and scope allowed |
| N29 | IPv4/IPv6 discrepancy, VPN, or management network paths | No uncontrolled entry on in-scope stacks/zones |
| N30 | Target system processed, but worker lost response | Retry/reconciliation causes no unauthorized or duplicate impact |

**Evidence must be observed where impact occurs.** For refunds, check order state and commands sent to payment providers. For exports, inspect files, download paths, bucket read permissions, and audit logs. For policy admin, check deployed policy versions. Never conclude safety solely because an API returned HTTP 403 after enqueuing a command.

### Negative Testing and Multi-Path Testing

Run the same **unauthorized intent** across different paths:

~~~text
Intent: support account A tries to export tenant B's records.

Path 1: Public export API              -> must be blocked.
Path 2: Internal service API           -> must be blocked.
Path 3: Create/edit batch job request  -> must be blocked.
Path 4: Queue consumer execution       -> must be blocked.
Path 5: Object storage download URL    -> must not return file.
Path 6: DB/reporting account           -> no read permissions outside scope.
Path 7: Admin or support tool          -> cannot self-grant rule bypass.
~~~

Not every path needs the exact same mechanism. Each path may have its own control (e.g., object capabilities, DB grants, business PEPs), but the goal is **no path executes unauthorized actions**. If a path is irrelevant to the asset in the actual architecture, mark **not applicable** with justification.

## 15. Lab Exercise: Eliminating Shortcuts in a Multi-Tenant Reporting System

### Context

A multi-enterprise product has these components:

- Web app → Gateway → Orders API; Gateway validates JWTs.
- Orders API calls Reports service to generate customer reports.
- Reports service uses a private bucket for new reports, while a legacy bucket still has a public path for partners.
- Export worker consumes commands from a queue. An internal producer can send messages directly to the queue.
- Support staff uses an admin tool that calls Reports service via an internal address, bypassing the Gateway.
- A legacy DB role allows `SELECT` on customer data across multiple tenants.
- When the authorization service times out, the legacy export path falls back to "allow to avoid outage."
- An internal debug endpoint contains an export generation function without clear approval.

The architecture team wants to reduce complexity by **keeping permission checks only at the Gateway** and letting all other paths trust that requests were already controlled.

### Tasks

1. **Define assets and invariants:** e.g., no cross-tenant report leaks, no exports without permission, no sensitive data served via internal tools outside policy.
2. **Draw the path graph:** Internet sources, internal workloads, support tools, workers/queues, admins, and DB to Orders, Reports, buckets, and customer data.
3. **Find bypass paths:** list at least six paths bypassing the Gateway and state the missing control on each.
4. **Place appropriate PEPs:** propose controls at Orders API, Reports service, queue worker, storage, and DB; explain which boundaries must not rely solely on Gateway authentication.
5. **Design source identity:** how does Reports service know the real actor, calling workload, and allowed tenant without trusting spoofed headers?
6. **Handle asynchronous data:** how to bind requests/jobs to resources, scope, expiration, and authorization proof/permissions; what happens if policy changes before the worker runs?
7. **Defense in depth:** restrict service accounts, DB roles, buckets, debug routes, and policy-modification permissions.
8. **Failure handling:** replace allow fallback with refusing export, emitting errors/alerts, and approved degraded modes.
9. **Build test suite:** at least ten scenarios, including direct API, forged/replayed queue, legacy bucket, DB role, cross-tenant, PDP timeout, and debug endpoint.
10. **Evaluate architecture:** document tradeoffs across latency, operations, resilience, complexity, and attack surface; write a short ADR.

### Output Suggestion: Path and Checkpoint Table

| Source → Target | Potential bypass | Proposed control | Evidence |
| --- | --- | --- | --- |
| Web → Gateway → Orders API | Legacy route / missing policy | Gateway + resource-level PEP at API | Cross-tenant denied |
| Support tool → Reports service | Bypasses Gateway | Service/operator identity, scoped authz at Reports | Tool cannot export outside assignment |
| Queue → Export worker | Forged message or stale permissions | Verify provenance, job state, and valid permissions/proof | No file created on invalid job |
| Browser → Legacy bucket | Skips API | Private bucket or scoped/expiring download capability | Unauthorized direct URL unreadable |
| Workload → DB | Overly broad DB role | Least-privilege grants and data controls | Cross-tenant workload denied |
| Operator → Debug endpoint | Skips workflow and policy | Disable/restrict debug, no bypass granted | No export generated via debug |
| Orders → Authorization service | Timeout falls back to allow | Only valid Permit processed | Policy failure creates no file |

**Passing criteria:** submissions must not merely say the system "has auth", but show **every path to assets is blocked by an appropriate guard before impact**. Unverified paths have owners and remediation plans; removed paths have runtime proof; legitimate paths retain scoped functionality.

## 16. Architecture Decision Record (ADR) Template

~~~text
ADR-SEC-NONBYPASS-01 — Protect All Access Paths to Customer Reports

Context:
  Gateway already has auth, but Reports, queue, buckets, and DB still have shortcuts.
Assets:
  Customer reports, multi-tenant order data, and production permissions.
Trust Boundaries:
  Internet -> Gateway; Gateway -> Services; Internal -> Reports;
  Queue -> Worker; Services -> DB/Storage; Operator -> Admin.
Invariants:
  No export/read outside granted tenant and scope;
  no side effects without Permit; no reuse of expired jobs.
Options:
  A. Use Gateway alone as the control point.
  B. Place ad-hoc separate PEPs at each entry point.
  C. Use shared policy with mandatory PEPs at business execution boundaries,
     combined with IAM, network, queue provenance, and storage controls.
Decision:
  Choose C. All paths to Reports must verify valid identity/authorization.
  Workers verify origin and state at execution time.
  Legacy bucket is no longer public; DB uses least-privilege workload permissions.
  Debug and legacy APIs are removed or protected under current policy.
  When policy is unavailable: do not generate protected reports.
Tradeoffs:
  Increased cost of permission checks at services/workers;
  requires managing secrets, policy versions, and capability lifetimes.
Residual Risks:
  Slow permission revocation, flawed identity sources, missed legacy routes,
  cache inconsistency, already-downloaded data cannot always be remotely deleted.
Evidence:
  Path graph; ingress/runtime/IAM inventory;
  matrix N01-N30; direct service, queue, bucket, DB tests;
  DB/file/export impact results, audit logs, and config versions.
Owners:
  Application owner, data owner, IAM/Security, platform, and operations.
Release Conditions:
  No paths creating unauthorized exports within test scope;
  valid flows work; no unapproved admin/bypass paths exist.
~~~

**An ADR template is not self-proving evidence.** Before release, replace assumptions with real system data, explain measurement limits, and link to verifiable test results.

## 17. Checklist and Self-Assessment Questions

### Pre-Deployment Review Checklist

- [ ] Assets, actions, tenants/scopes, and security invariants to protect are defined.
- [ ] All entry paths from Internet, internal network, workers, webhooks, admin, CI/CD, DB, and storage are enumerated.
- [ ] Trust boundary diagram exists; "internal" or "logged in" is not treated as implicitly authorized.
- [ ] Every path to sensitive assets has a PEP or equivalent control actually blocking unauthorized operations.
- [ ] PEPs evaluate exact principal, action, resource, context, and permission validity; only valid Permits proceed.
- [ ] Gateway is not the sole protective layer when direct service or job call paths exist.
- [ ] Identities and attributes from clients/headers/messages are verified; self-declared data is not trusted.
- [ ] Legacy APIs, aliases, secondary listeners, debug, and maintenance routes are inventoried and removed or protected.
- [ ] Queue consumers, cron jobs, and batches have appropriate identity, provenance, scope, TTL/revocation rules, and idempotency.
- [ ] Buckets/object storage, download URLs, and CDNs do not expose access paths outside policy.
- [ ] DB, workload, and secret IAM use least privilege; admin paths have independent controls.
- [ ] Misconfigurations, PDP timeouts, missing policies, and stale caches do not create broader permission paths.
- [ ] Permissions to edit policies, create ingress, or activate break-glass are approved, scoped, and audited.
- [ ] Tests run from multiple boundary sides, including direct calls to services and assets, not just UI.
- [ ] For every denial test, DB, events, finances, export files, and audit logs were checked to verify zero impact.
- [ ] Unverified paths are tracked separately with owners and plans; never lumped into "protected".
- [ ] ADR clearly records options, tradeoffs, revocation limits, residual risks, and acceptance criteria.

### Self-Assessment Questions

1. How does non-bypassability differ from complete mediation in its inspection focus?
2. Why is a Gateway with strong authentication insufficient when direct service-call paths exist?
3. If both a Gateway path and a queue path reach a refund operation, which controls would you inspect?
4. Can a system use multiple PEPs instead of a single gateway and still be non-bypassable? Under what conditions?
5. When an endpoint returns 403, why must database state and emitted events still be verified?
6. How can an object storage path or signed URL nullify API-level checks?
7. How do you distinguish a detector control from a PEP that truly blocks impact?
8. If all inventoried paths are Verified while an undiscovered shadow endpoint exists, what does the coverage metric actually say?
9. An administrator can edit policies to grant themselves permissions. What type of bypass is this and what controls are needed?
10. A worker receives a message from a queue that passed through an authenticated producer; when must permissions or transaction proof be re-verified?
11. If the policy engine times out, what is the fail-secure behavior at sensitive execution points?
12. Can a break-glass flow be allowed in a non-bypassable design? What conditions and evidence are required?

**Takeaway:** **non-bypassability is achieved only when every path capable of leading to a sensitive action is governed by appropriate blocking mechanisms and cannot be disabled without authorization**. Inventory real entry points, trace from actors to assets across every boundary, apply least privilege and secure defaults, and **test against real business impact**. A correctly written control is not enough if the architecture still allows going around it.
