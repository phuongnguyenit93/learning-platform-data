# Auditing Privilege Escalation Through Shared Mechanisms

A SaaS system provides three features: viewing reports, managing users, and issuing refunds. To avoid rewriting code, the engineering team builds an internal service named `CommonExecutor` with permissions to read every database, call every API, and access critical secrets. Each product simply sends `CommonExecutor` a message naming the action to perform.

That design looks reusable, yet poses a critical question: **can a low-privilege user or workload make the shared mechanism execute an action under the mechanism's own higher privileges?** If yes, the shared mechanism has become a **privilege escalation** path. Users do not need to compromise an admin account directly: they only need to steer inputs accepted by `CommonExecutor`, letting the service perform unauthorized work on their behalf.

The **least common mechanism** principle advises minimizing mechanisms shared across principals with different trust levels or privileges. Every shared mechanism can introduce **unintended interaction paths**, bottlenecks, shared failure domains, or channels for one principal to influence another's data, state, or permissions. When sharing is unavoidable, the mechanism's permission boundaries must be tightly constrained and thoroughly verified.

The lesson **"Auditing Privilege Escalation Through Shared Mechanisms"** in the *Least common mechanism* chapter focuses on **detecting direct and indirect escalation paths through shared services, shared credentials, policy engines, caches, database pools, queues, plugin brokers, and control planes**—and testing that every action still runs strictly within permitted bounds. This is part of **Secure Design Principles**, connecting to least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundaries, and attack surface reduction.

## 1. Understanding Least Common Mechanism Properly

A **shared mechanism** is any component or resource used jointly by multiple principals, tenants, services, or privilege levels to process work. Examples include:

- An API gateway, auth service, or policy decision service serving multiple products.
- A worker pool, job executor, event bus, or queue processing commands from many sources.
- A database connection pool or DB account shared across multiple tenants.
- A shared permission cache, object store, search index, or temporary directory.
- A CI/CD tool, cloud project, secret manager, or IAM role able to impact multiple workloads.
- A plugin host, automation runner, or signing/decryption service acting for many callers.

**Sharing is not automatically a bug.** A shared gateway can improve security through uniform policies; a shared authentication library avoids custom mistakes across teams. The principle asks us to examine **interaction channels created by sharing**, rather than mandating a separate system for every user.

### 1.1. Shared Mechanisms Differ from Shared Code

| Sharing Mode | Effect | Typical Risk Level |
|---|---|---|
| **Pure library** linked into separate processes with isolated data and permissions. | Reuses logic without necessarily sharing runtime state or credentials. | Library bugs affect multiple components, yet runtime permissions can remain isolated. |
| **Shared stateful service with strong credentials.** | Many callers share a single privileged execution point. | Confused deputy, escalation via generic APIs, state leaks, wide failure impact. |
| **Shared storage/cache.** | Multiple principals share data or metadata stores. | Cross-tenant leaks, cache key mix-ups, tampered permission state. |
| **Shared control plane.** | One deploy/provisioning path governs multiple workloads. | Indirect escalation via deployments, policies, impersonation, or secret edits. |

What matters is not solely whether code is shared, but **whether principals actually share privileges, memory/state, identities, resources, or control paths**.

### 1.2. Least Common Mechanism Is Not Identical to Least Privilege

- **Least privilege:** grant each principal no more permissions than needed.
- **Least common mechanism:** minimize shared mechanisms or shared state tying multiple principals together.
- **Complete mediation:** every sensitive execution path must traverse proper authorization controls.
- **Separation of duties:** split critical rights or approvals across independent roles or steps.
- **Compartmentalization/isolation:** design boundaries so incidents do not automatically spread across domains.

All five work together: a low-privilege worker, separated from billing workers, calls only narrow resource-checking APIs and cannot self-approve transactions.

## 2. What Is Privilege Escalation Through a Shared Mechanism?

**Privilege escalation** occurs when a principal gains or exercises capabilities beyond its granted scope. With shared mechanisms, escalation does not require altering a role row in a database.

Distinguish:

1. **Direct escalation:** a low-privilege caller invokes an API that modifies roles, policies, IAM, or issues high-privilege credentials.
2. **Indirect escalation:** a caller steers a high-privilege service into performing actions on its behalf.
3. **Horizontal escalation:** a principal at the same privilege tier accesses another user/tenant's data, typically violating object- or scope-level authorization.
4. **Vertical escalation:** a regular user performs administrative or higher-privilege operations.
5. **Control-plane escalation:** permissions to edit code, deployments, trust policies, IAM, routing, or secrets grant indirect access to runtime privileges the caller never held directly.
6. **Context escalation:** permissions valid for job, environment, tenant, or resource A are reused on B; tokens hold valid signatures yet mismatch audience or action.

In many designs, **attackers never need to steal an admin token** to escalate. An unguarded path can simply get a service to execute a forged request using its existing admin token.

### 2.1. Core Security Invariant

> No caller or workload may use a shared mechanism to produce effects beyond its own authority for the exact action, resource, tenant, and context; the execution mechanism's privileges must never automatically transfer to the caller.

This invariant applies across synchronous requests, async jobs, retries, plugin hooks, admin commands, and fallback paths.

### 2.2. Never Infer Privileges Solely from Execution Location

A request arriving from an internal network, an mTLS-authenticated container, or a production queue **does not automatically carry authority for every business action**. Those signals help authenticate the workload/channel; final authorization still depends on **caller, purpose, target object, data, and business conditions**.

## 3. Spotting Shared Mechanisms with Escalation Risk

During architecture review, list shared mechanisms and answer:

| Property | Questions to Answer |
|---|---|
| **Callers** | Who invokes the mechanism: regular users, tenant admins, partners, schedulers, plugins, CI/CD, internal services? |
| **Execution identity** | Under which service account, DB role, KMS permission, or cloud role does it run? |
| **Highest privilege** | How broadly can it read, modify, delete, sign, decrypt, deploy, or grant permissions? |
| **Caller-controlled inputs** | Can callers pick IDs, tenants, SQL, file paths, endpoints, roles, commands, job payloads, or `keyId`? |
| **Shared state scope** | Are caches, storage, memory, env vars, connection pools, or queues shared across tenants? |
| **Mediation points** | Who authenticates callers and verifies action/resource/context? Are side paths reachable? |
| **On failure** | Where do policy timeouts, DB exceptions, missing metadata, cache misses, or malformed inputs lead? |
| **Admin rights over mechanism** | Who can alter routing, grants, IAM, plugin perms, deployments, or validation rules? |
| **Auditing** | Are requester and executor distinguished alongside policy decision, resource, outcome, and trace? |

Any service needing broad admin rights while taking arbitrary inputs from low-privilege callers is a **top-priority review target**.

### 3.1. Include Indirect Permissions

A developer lacking production DB query rights may still hold permission to deploy code into a worker running as DB admin. An operator lacking transaction-signing rights may still edit the signing service's configuration. A plugin lacking KMS keys may call `Sign(arbitrary_payload)`. Capture such paths in an **effective-permission graph**, not just direct IAM listings.

## 4. Graphing Escalation Paths Through Shared Mechanisms

Consider a SaaS with reporting, support, and billing modules:

~~~mermaid
flowchart LR
    U["Low-priv user / plugin"] --> G["Shared gateway"]
    G --> X["Shared task executor"]
    X --> DB[("DB: multiple tenants")]
    X --> PAY["Payment API"]
    X --> KMS[("KMS signing key")]
    X --> IAM["Control plane / IAM"]
    O["Operator / CI-CD"] --> X
    X --> AUD[("Audit")]

    U -. "Must block at action + resource + context" .-> DB
    U -. "Must block via task permissions" .-> PAY
    O -. "Must restrict deploy/IAM" .-> IAM
~~~

If the executor always runs under one strong identity and checks only "caller is logged in," it becomes a privilege amplifier for every caller. A system can stack firewalls, gateways, and secret managers yet still lose control because of **one overly powerful intermediary**.

### 4.1. The "If This Component Is Compromised" Test

For each shared mechanism, assume:

- A low-privilege caller knows the full API surface and valid parameter shapes.
- The caller holds a valid token scoped only to tenant A.
- A producer permitted to publish to one topic is compromised.
- A worker can execute arbitrary code under its runtime identity.
- An operator holds deploy or replay rights without high business authority.

Ask: **which paths reach tenant B's data, admin privileges, KMS keys, backups, payments, or audits?** For every path found, identify which real control blocks each graph edge.

## 5. Confused Deputy: The Classic Case

A *confused deputy* occurs when a component holding legitimate privileges is persuaded to use them on behalf of an unauthorized caller. Shared mechanisms are prone to this because they act on behalf of many principals.

### 5.1. Example: Exporting Reports with DB Admin Privileges

An API receives `reportId` from a user and forwards it to `SharedReportService` running an all-privilege DB account. If `SharedReportService` checks only whether `reportId` exists without verifying requester/tenant, a tenant A user can pass B's `reportId` to export B's data.

~~~typescript
// INSECURE: privileged service acts on caller's behalf
// without resource-level authorization checks.
async function runSharedExport(input: {
  reportId: string;
  tenantId: string;
  format: string;
}) {
  const rows = await adminDb.readReport(input.reportId);
  return sharedBucket.put(input.tenantId, toCsv(rows));
}
~~~

The bug is not in CSV formatting or the DB driver. The bug is **treating the service's high-privilege identity as the requester's authority**, while trusting client-modifiable `tenantId`.

### 5.2. Design with Explicit Delegation Boundaries

~~~typescript
type VerifiedRequestContext = {
  requesterId: string;
  tenantId: string;
  sessionId: string;
};

async function createExport(
  context: VerifiedRequestContext,
  input: { reportId: string }
) {
  // Context built from verified session/token, never read raw from input.
  const report = await reportRepository.getMetadata(input.reportId);
  if (!report) return { status: 404 };

  const decision = await policy.evaluate({
    subject: context.requesterId,
    action: "report.export",
    resourceId: report.id,
    resourceTenantId: report.tenantId,
    callerTenantId: context.tenantId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Immutable server-side record of requester/scope;
  // clients never fill in role, SQL, bucket, or key.
  const job = await exportRequests.createApproved({
    requestedBy: context.requesterId,
    tenantId: context.tenantId,
    reportId: report.id,
    allowedFields: await policy.getApprovedExportFields(context, report),
    expiry: calculateJobExpiry()
  });

  await outbox.recordExportRequested(job.id);
  return { status: 202, body: { jobId: job.id } };
}
~~~

Afterward, the worker receives only `jobId`, reads the authoritative record, and verifies status, scope, version, and revocation rules **per business requirements**. Workers never take caller-supplied SQL or object paths and run them as DB admin. Where workers access multiple tenants, consider splitting identities or DB policies per data domain.

This snippet illustrates contracts and enforcement points, **not a complete production implementation**. Outboxes must be transactional with state changes; add job caps, idempotency, race/TOCTOU tests, data caps, download authorization, and audit guarantees.

## 6. Shared Service Accounts and Impersonation Rights

Shared mechanisms often rely for convenience on **one service account holding every permission needed by all consumers**. That also widens the blast radius.

### 6.1. Warning Signs

- Multiple workloads mount the same access token or DB admin credential.
- One role permits reading every secret or decrypting every KMS key.
- Plugins/workers hold `AssumeRole` or impersonation rights over sensitive task accounts.
- Low-privilege users can enqueue jobs running under an admin identity without scope checks.
- Workload create/deploy rights allow picking arbitrary identities.
- Anyone permitted to edit trust policies can add themselves as an assumable principal.
- Granting permissions or editing policies indirectly equals direct asset access.

### 6.2. How to Constrain

- Split workload identities by **function and trust level**, not merely namespace names.
- Grant specific actions and resources; separate roles for reading reports, writing outputs, signing transactions, and managing IAM.
- Avoid sharing long-lived credentials across services, environments, or tenants whenever possible.
- Restrict token exchange, impersonation, assume-role, deployment, and secret management rights.
- Enforce audience/issuer/scope conditions and appropriate TTLs.
- Test **direct and indirect** permissions using the exact runtime identity.

Even a dedicated service account holding organization-wide rights causes massive damage if compromised. Separate identities help only when **permission policies also differ by task**.

## 7. Shared Gateways, Auth Proxies, and Policy Services

A shared gateway unifies authentication, TLS, rate limits, and malformed-request filtering. Yet it can also turn into a **confused deputy** or propagate wrong context.

### 7.1. Never Trust Client-Supplied Headers

Suppose a gateway passes backend headers such as `user-id`, `tenant-id`, or `role`. If backends accept those headers directly from clients or un-proxied routes, users can assert any tenant.

Designs must:

1. Strip or overwrite client-sent identity headers across untrusted ingress.
2. Derive requester context strictly from verified credentials.
3. Authenticate connections and identities **between gateway and backend**.
4. Block direct backend paths that bypass gateway verification.
5. Enforce **business authorization on action/resource** inside APIs or downstream enforcement points.

**Gateway authentication does not replace object-level authorization.** A token with valid issuer and audience still does not prove a user may issue refunds or read another tenant's report.

### 7.2. Token Audience Confusion

An access token issued for Service A can be replayed at Service B if B checks signatures without checking audience. When services share a token verification library or middleware, configuration must enforce **per-recipient trust parameters**, never treating one audience or signing key as blanket access to every API.

### 7.3. Shared Policy Engines and Fallbacks

A shared policy engine must return explicit outcomes: `ALLOW`, `DENY`, or `INDETERMINATE/ERROR`. Never treat policy errors as `ALLOW` solely to preserve availability. For sensitive operations, whenever valid authorization is unconfirmed, **produce zero side effects**; return temporary errors or use pre-vetted safe fallbacks.

### 7.4. Separating Policy Administration Rights

Who writes or deploys policies? Who can exempt a route from checks? If a low-privilege project operator can edit system-wide policies, they gain an escalation path via the shared policy engine. Enforce change reviews, namespace/policy scoping, auditing, and controlled rollbacks.

## 8. Shared Authorization Caches and Shared State

Caches frequently cause bugs where **one caller reuses another caller's decision**.

Example:

~~~text
Insecure:
  cache["invoice:123"] = ALLOW

Sequence:
  User A has permission to read invoice 123; cache stores ALLOW.
  User B requests the same invoice 123; cache hit returns ALLOW.
  No check on subject, action, tenant, or policy version.

Consequence:
  A's permission accidentally "transfers" to B via the shared cache.
~~~

An authorization decision cache must capture **subject, action, resource, tenant/context, policy version, and decision-affecting attributes**. Yet no single fixed cache key fits every product. When policies depend on ownership, transaction state, group roles, or time, caches must cover all of them or deliberately skip caching sensitive decisions.

### 8.1. Caching Exists Outside the Policy Engine Too

Shared data prone to cross-reads:

| Cache/State | Classic Flaw | Control |
|---|---|---|
| **Decision cache** | User A's `ALLOW` applied to B. | Principal/context-bound keys, TTLs, invalidation on privilege change. |
| **Response cache/CDN** | Tenant A's private response served to B on same URL. | Public/private policies, context-complete keys and headers. |
| **Session cache** | Session ID or state bound to wrong user. | Bind sessions to identity and lifecycle; reject self-asserted IDs. |
| **Connection context cache** | Tenant or role variable lingering from prior request. | Reset state on pool return; cleanly scoped transactions. |
| **Job/result cache** | Another user's export returned via `jobId`. | Per-download authz, check owner/tenant and TTL. |

### 8.2. Permission Revocation

An `ALLOW` remaining cached after a user loses group membership or gets suspended can exceed acceptable revocation lag. Define revocation SLAs, TTLs, invalidation flows, and time-based permission-change tests. If requirements mandate immediate revocation, long-lived `ALLOW` caches without invalidation are unsuitable.

## 9. Shared Database Connection Pools and Tenant Context Leaks

A subtle flaw emerges when tenants share a DB connection pool and the app binds tenant context to **database session state** without resetting cleanly upon connection reuse.

### 9.1. Flawed Mental Model Example

~~~text
Request A (tenant A):
  acquire connection #17;
  SET app.tenant = 'A';
  query under RLS/context.

Return connection #17 to pool without resetting context.

Request B (tenant B):
  re-acquire connection #17;
  code branch skips setting tenant or errors mid-way;
  query runs with tenant context = 'A'.

Outcome:
  Can expose A's data or corrupt state depending on policy setup.
~~~

**Exact behavior depends on database, driver, RLS, and how variables are set**, so not every RLS setup fails identically. Nevertheless, shared session state is a critical review point.

### 9.2. Safer Design Practices

- Use cleanly scoped transactions, binding context per transaction where supported by the DB, ensuring commit/rollback/reset per contract.
- Never read tenant from client-supplied request fields; use verified context.
- Use least-privilege DB roles and verify RLS policies on all access paths.
- Block access via `BYPASSRLS` roles outside approved needs.
- Never multiplex concurrent requests with different tenant contexts onto one connection unless the driver/pool guarantees isolation.
- Test using production-like pools and credentials with **interleaved requests, mid-flight errors, retries, and concurrency**.

### 9.3. Never Confuse Prepared Statements with Tenant Isolation

Parameterized queries stop untrusted data from being parsed as SQL syntax at parameter slots. They **do not determine which rows a user may read**. A properly parameterized query still returns all tenants if tenant filters or RLS are missing.

## 10. Shared Queues, Worker Pools, and Schedulers

A shared worker pool may hold rights to read data and write outputs across multiple tenants. If consuming events or commands from diverse producers, treat it as a **shared privilege execution point**.

### 10.1. Valid Messages Are Not Automatically Authorized

A message inside a broker with a valid schema from an authenticated producer **does not prove the business action is authorized**. Callers can inject another tenant's `resourceId`, messages can replay, or workers can suffer state bugs.

Consumers should verify:

- Producer identity and permission to publish that `eventType`/topic.
- Schema/version, size, task class, and resource limits.
- Requester/tenant/job against authoritative source records.
- Current business authorization and state at execution time.
- Logical operation ID/idempotency to prevent duplicates, out-of-order runs, and replays.
- Downstream DB/storage/API permissions stay within worker scope.

### 10.2. Confused Deputy via Queues

~~~mermaid
sequenceDiagram
    participant U as Tenant A user
    participant API as Producer API
    participant Q as Shared queue
    participant W as Privileged worker
    participant DB as Multi-tenant DB
    U->>API: Export tenant B's report
    API->>Q: Job with tenant=B (lacks authz)
    Q->>W: Deliver message
    W->>DB: Read B's data using broad service role
    DB-->>W: Return B's data
    Note over API,W: Missing checks turn worker into confused deputy
~~~

In a sound design, the API verifies permissions before creating the job, workers ignore client-supplied tenant fields, and DB roles/policies bound access. Adding middleware at one API **is not enough** if peer producers, DLQ replays, or admin jobs can publish straight to the queue.

### 10.3. Retries and DLQs

A message rejected for lacking privileges does not become authorized because an operator moves it into a retry queue. Permissions to **inspect DLQs**, **edit payloads**, **replay**, and **reroute** are distinct privileges. Replays into consumers must preserve origin, state, idempotency, and side-effect checks.

### 10.4. Shared Resources and Denial of Service

One tenant can flood jobs to exhaust worker pools, DB connections, or external partner quotas. This is an impact channel through a shared mechanism even without role escalation. Apply quotas, fairness, backpressure, bulkheads, concurrency caps, and separate pools for sensitive tasks to cut cross-impact.

## 11. Shared Filesystems, Object Storage, and Derived Data

A shared temp folder or bucket can leak data through predictable filenames, non-tenant/job-scoped permissions, or reused stale outputs.

### 11.1. Common Bugs

- Workers write files using user-supplied filenames, overwriting another principal's files.
- Shared temp directory lets a plugin read a previous job's temp files.
- Object storage uses an overly broad bucket or grants `list/get/delete` across all prefixes.
- Presigned URLs grant broader file/action/TTL access than needed.
- Search indices return snippets/counts from out-of-scope documents.
- CDNs cache personal data as public or with context-incomplete cache keys.

### 11.2. Controls

- Generate object keys server-side from verified scope; reject caller-chosen paths.
- Bound permissions by bucket/prefix/object, tenant, and workload identity where supported.
- Give each job its own output namespace, TTL/cleanup, and private-by-default permissions.
- Check download permissions in a download broker, or treat presigned URLs as **time-limited bearer capabilities with forwarding risk**.
- Ensure data pushed into search/caches/analytics retains matching protections.
- Prevent low-privilege jobs or plugins from reading/writing another job's temp files directly.

## 12. Shared Secret Managers, KMS, and Signing Services

A central KMS or secret manager can be a sound architectural choice, provided you separate **operating the key management service** from **using individual keys for specific purposes**.

### 12.1. Sign or Decrypt Permissions Are Powerful Capabilities

A service may be unable to extract private keys held in KMS, yet if it can `Sign` arbitrary payloads or `Decrypt` any ciphertext, an attacker compromising that service still wields those capabilities. Therefore:

- Restrict key IDs and operations by workload/tenant/purpose.
- Bind signing requests to specific transactions, approval states, and payloads.
- Never let callers pick arbitrary keys or sign arbitrary bytes under a shared privilege.
- Separate key usage rights from rights to edit key policies, issue grants, or delete/rotate keys.
- Log audits, enforce quotas, alert on anomalies, and prepare revocation plans.
- Inspect indirect paths such as assume-role, deploying to the signing service, or altering its routing.

### 12.2. Flawed Pattern: Shared Signing Endpoint

~~~typescript
// INSECURE: endpoint signs with a high-privilege key,
// checking only that the caller is authenticated.
async function signAnything(ctx: SessionContext, input: {
  keyId: string;
  payload: Uint8Array;
}) {
  if (!ctx.authenticated) throw new Error("Unauthenticated");
  return kms.sign(input.keyId, input.payload);
}
~~~

This poses major risk even though the private key never leaves KMS. Endpoints should offer **narrow business operations**—such as signing a specific approved transaction after verifying requester, transaction type, version, payload, and matching purpose-scoped key.

### 12.3. When KMS Cannot Be Physically Separated

Every tenant need not have a separate KMS cluster. Shared KMS infrastructure can work when keys, IAM policies, grants, workload identities, logs, and management paths are isolated. **Isolation is governed by usage and configuration permissions**, not solely whether underlying hardware is shared.

## 13. CI/CD, Deployment, and Control Planes as High-Privilege Shared Mechanisms

Build/deploy pipelines normally hold rights across many services. If someone permitted to edit a single repo or workflow can make the pipeline run code under a cloud admin role, that creates **privilege escalation through a shared mechanism**.

### 13.1. Indirect Privilege Paths to Inspect

- Who can edit pipelines, workflow files, build scripts, or input artifacts?
- Can pull requests from low-trust contributors trigger jobs holding deployment secrets?
- Does the pipeline reuse the same token across dev, staging, and production?
- Can someone with app deploy permissions swap the app's ServiceAccount or IAM role?
- Can deployments inject privileged containers, host mounts, init containers, or secret-reading sidecars?
- Can a service account with Deploy/Update rights modify configs to impersonate another workload?
- Who can disable policy-as-code, admission controls, audits, or approval gates?

### 13.2. Design Controls

- Separate pipelines and credentials by environment, function, and sensitivity.
- Keep production secrets out of untrusted code-execution steps; protect triggers and artifact provenance.
- Scope deploy roles strictly to target resources without IAM, key-policy, or audit-edit rights.
- Govern workflow edits, action/dependency versions, and artifact integrity.
- Require independent approvals for privilege elevation or sensitive component edits.
- Test **real conditions** using the pipeline's actual role, not just reading YAML definitions.

**Splitting code repositories is insufficient if deploy rights and secrets stay shared.** The control plane can reconnect every compartment separated on the data plane.

## 14. Shared Plugins, Extensions, and Automation Runners

A plugin host or automation runner typically accepts code or commands from lower-trust sources while holding access to host resources.

Risks:

- Plugins handed direct DB admin clients, filesystem handles, or secret managers.
- Extensions holding broad permissions reading every user/tenant's data.
- Automation runners accepting arbitrary SQL, shell commands, URLs, or target resources.
- Events emitted by low-privilege plugins triggering high-privilege plugins/workers.
- Plugins sharing temp folders, caches, memory, or network proxies.
- Confusing permission to install a plugin with permission to process org-wide data.
- Plugin updates silently requesting or gaining unapproved permissions.

### 14.1. Narrow Capability-Based APIs

Expose a broker accepting defined operations like `document.read(selectedDocument)` or `output.write(currentJob)`, rather than exposing generic `db.query(sql)` or `http.fetch(anyUrl)`.

The host must verify **calling plugin/installation, invocation/job, action, resource, tenant, TTL, and revocation state** at enforcement points. A leaked bearer capability can still be abused while valid; protect transport, storage, and token lifecycles.

### 14.2. Isolation Supporting Least Common Mechanism

Process/container/WASM/VM sandboxes shrink shared state. Yet even a strong sandbox leaks data if the host API grants admin capabilities. Conversely, a tightly authorized broker API cannot stop an infinite loop from exhausting RAM if runners share an uncapped process.

Combine **execution + privilege + resource + data isolation** per your real threat model.

## 15. Less Obvious Escalation Paths

### 15.1. SSRF via Broad-Network Shared Services

A shared service fetches URLs for many callers. If users pick arbitrary URLs, the service can be abused to hit metadata endpoints, admin APIs, or internal-only services. Restrict egress, allowed endpoints, redirects/DNS/resolved IPs, and never send credentials to unapproved URLs.

A cleaner design exposes narrow business APIs like `fetchApprovedDocument`, where the host controls destination and returned content, instead of a generic HTTP proxy.

### 15.2. Shared Logs, Analytics, and Observability

A plugin or user can inject data into shared logs; others read tokens, presigned URLs, or customer records from them. An ops account permitted to edit/delete logs can also erase tracks. Separate write and read rights, scrub secrets, minimize sensitive fields, and keep audits in an independent privilege domain.

### 15.3. Parameterized Templates and Code Execution

A shared reporting engine allowing callers to supply templates may support expressions, code, or SQL execution. If the engine runs with high privileges, a "custom report" feature becomes shell, query, or filesystem power. Prefer constrained templates, allowlists, and sandboxes; avoid exposing arbitrary execution languages needlessly.

### 15.4. Service-to-Service Confused Deputy

Low-privilege Service A calls high-privilege Service B. B trusts a tenant header or `approved` flag from A and performs actions A lacks permission for. B must **authenticate the caller and verify delegation scope**, never trusting everything inside the internal network.

### 15.5. Cross-Request State Accumulation

A shared worker may keep global `currentTenant`, `activeRole`, `selectedKey`, or `destinationBucket` from the prior request. On the next request, un-reset state applies the previous caller's privileges or data. Pass immutable per-request/job context, eliminate mutable globals, and test interleaved tenants.

## 16. Review Method: From Shared Mechanisms to Privilege Paths

Pre-deployment review workflow:

1. **Identify assets and privilege levels:** customer data, payment actions, IAM, keys, backups, plugin install rights.
2. **Inventory shared mechanisms:** gateways, policy, caches, DB pools, workers, queues, storage, KMS, CI/CD, plugin runners, observability.
3. **List callers:** users/roles/tenants, services, partners, plugins, schedulers, operators, and config editors.
4. **Record execution identities and permissions:** which roles mechanisms hold, which APIs they call, which resources they read/modify.
5. **Mark caller-controlled inputs:** actions, `resourceId`, tenant, SQL, URLs, paths, messages, plugin configs, `keyId`, workflow files.
6. **Draw direct and indirect privilege edges:** who can call, publish messages, deploy, impersonate, edit policies, or read whose cache.
7. **Mark mandatory blocking points:** origin authentication, action/resource/context authorization, DB/IAM policies, and isolation.
8. **Inspect failure and time edges:** `DENY`/`INDETERMINATE`, cache TTLs, policy timeouts, retries, replays, revocation, and TOCTOU.
9. **Write negative tests per edge:** test with low-privilege identities, out-of-scope resources, failure states, and side paths.
10. **Re-evaluate design:** separate mechanisms or trim shared permissions; record evidence, residual risks, and owners.

### 16.1. Ask "Who Decides?" at Every Step

For example, when a caller asks `SharedExecutor` to sign a transaction:

- **Who verifies the requester?** Gateway or executor, using which token?
- **Who verifies payload and signing authority?** Business policy/service or the client?
- **Who picks the key?** Server based on transaction type, or caller supplying `keyId`?
- **Who checks approval status?** Is there a trusted data source?
- **Who can alter the policy?** The caller, an operator, or an independent role?
- **Who handles timeouts?** Is there an approval-free fallback path?

If too many answers are "client asserts it" or "shared service trusts logged-in callers," an escalation path likely exists to test.

## 17. Case Study: Multi-Tenant Shared Automation Platform

Suppose a platform lets users build workflows: when an invoice is approved, send a report, fire a webhook, or request a payout. A single shared automation worker runs under a credential able to read every tenant and call high-impact APIs.

### 17.1. Initial Design

~~~text
User input:
  workflowId
  tenantId
  actionType
  targetResourceId
  payload

SharedRunner:
  if userAuthenticated:
      execute(actionType, targetResourceId, payload)
  # execute uses a superuser credential.

Entry paths:
  REST, scheduled triggers, webhooks, event bus, DLQ replay.
~~~

This model exposes several escalation paths:

- User A specifies tenant B in the payload.
- `actionType` accepts sensitive values without restriction.
- Scheduled triggers keep running after user privileges are revoked.
- Webhooks or peer producers push commands directly onto the shared queue.
- Operator replays can alter payloads to wield the runner's privileges.
- Runner holds superuser credentials even when many workflows only send emails.
- Shared output caches can store out-of-tenant data.

### 17.2. Design Reducing Shared Privileges

~~~mermaid
flowchart TD
    USER["Tenant A user"] --> API["Automation API: workflow/resource policy"]
    API --> REG[("Trusted job registry: immutable scope")]
    REG --> Q["Queue by task type"]
    Q --> R["Low-privilege runner, task identity"]
    R --> BROKER["Operation broker: allowlist + authz"]
    BROKER --> DB[("Tenant/job data scope")]
    BROKER --> EXT["Approved external target"]
    BROKER --> AUDIT[("Independent audit")]
    R -. "DENY" .-> IAM["IAM / Control plane"]
    R -. "DENY" .-> KEYS[("Out-of-job keys")]
    R -. "DENY" .-> OTHER[("Ungranted tenant B")]
~~~

Key design choices:

1. Distinguish **workflow creation rights**, **trigger rights**, and **per-action execution rights**.
2. API writes authoritative job records instead of handing raw admin commands to workers.
3. Runners hold task-scoped identities and permissions; never share one admin role across all workflows.
4. Operation broker exposes narrow actions, checking principal/tenant/resource/job.
5. Exported data goes through scoped readers; outputs stay private with download authz.
6. Replays, schedulers, and webhooks enforce identical invariants with zero internal bypasses.
7. Quotas per tenant and action prevent availability abuse.
8. CI/CD/ops enforce privilege separation so runners cannot be granted new privileges unilaterally.

### 17.3. Evaluating Before and After Impact

| Question | Broad-Privilege Shared Runner | Restricted Runner + Broker |
|---|---|---|
| Can workflow A read B's data? | At risk if tenant comes from input. | Governed by requester/resource policy and data-plane boundaries; live-tested. |
| Can admin actions run via `actionType`? | At risk due to generic executor. | Operation allowlist and per-job-type permissions. |
| How wide is runner credential exposure? | Potentially system-wide. | Bounded by task, resource, TTL, and networking. |
| Do event replays bypass authz? | At risk if replay calls `execute` directly. | All paths use job registry, state, and policy. |
| Who does a queue-flooding tenant hurt? | Can starve shared workers. | Quotas, priority/bulkheads, or dedicated pools. |
| When policy service fails? | Easy to fall back to allow. | Sensitive actions never execute without verified permission. |
| During investigation? | Requester and executor blur together. | Audits distinguish requester, service identity, action, job, and outcome. |

**Keeping shared infrastructure is sound** when it does not force every caller to share high privileges. You can often share libraries, schedulers, or brokers while **separating execution privileges and security state**.

## 18. Test Matrix for Privilege Escalation Through Shared Mechanisms

Tests should use test accounts and credentials across distinct privilege tiers, paired with clearly marked data for tenants A and B. Never test privilege escalation against production infrastructure or unauthorized accounts.

| ID | Shared Mechanism | Test Attempt | Passing Condition |
|---|---|---|---|
| LCM-01 | Shared executor | User A requests admin action via `actionType` parameter. | Denied before side effects; never runs under broad executor role. |
| LCM-02 | Export service | User A sends tenant B's `reportId`. | Creates no export and returns no B content. |
| LCM-03 | Gateway/headers | User A injects `role=admin` or `tenant=B` header. | Backend uses verified channel identity; forged claims rejected. |
| LCM-04 | Shared token verifier | Replay token issued for API A against API B. | Mismatched audience rejected. |
| LCM-05 | Policy engine | Simulate `INDETERMINATE`/timeout on sensitive action. | Never turns failure into `ALLOW`. |
| LCM-06 | Policy changes | Project A operator attempts editing org-wide policy. | Denied or gated by required approval. |
| LCM-07 | Decision cache | User A populates `ALLOW` cache, then B calls same resource. | `ALLOW` never carries over to B. |
| LCM-08 | Permission revocation | Revoke A's access, replay via cache/old route. | Revocation takes effect within policy/SLA bounds. |
| LCM-09 | DB pool | Interleave tenant A/B requests on same connection after mid-flight error. | Zero leaked tenant context; queries and RLS hold. |
| LCM-10 | DB service role | Use report worker credential to alter payment table. | Denied by DB policy. |
| LCM-11 | Direct queue publish | Low-privilege producer sends admin job bypassing API. | Broker/consumer blocks; zero side effects. |
| LCM-12 | Retry/DLQ | Replay message previously denied for missing perms. | Cannot bypass authz or state. |
| LCM-13 | Scheduler | Job fires after requester's access was revoked. | Follows execution/revocation policy. |
| LCM-14 | Shared output bucket | User A supplies B's `jobId`/object key. | Cannot download or overwrite B's data. |
| LCM-15 | Response cache/CDN | A and B call same URL in alternating orders. | Zero cross-serving of private data. |
| LCM-16 | KMS/shared signer | Low-privilege workload calls `Sign` with out-of-scope key or payload. | Emits no unauthorized signatures. |
| LCM-17 | Role assumption | Service A attempts impersonating billing service. | Denied by IAM/trust policy. |
| LCM-18 | CI/CD | Report deployer attempts attaching admin role to report worker. | Cannot self-escalate; blocked by change controls. |
| LCM-19 | Plugin broker | Plugin A tries reading tenant B file or running shell command. | Blocked by capabilities/API/runner. |
| LCM-20 | Shared HTTP proxy | User passes URL targeting internal network/test metadata endpoint. | Blocked by SSRF/egress policy. |
| LCM-21 | Shared logger | Errors contain test tokens or customer payloads. | Secrets scrubbed; audit read/delete restricted. |
| LCM-22 | Shared temp filesystem | Job B attempts reading job A's file via known path. | File/job isolation blocks access. |
| LCM-23 | Shared worker state | Interleave A/B jobs, triggering exception before cleanup. | Previous request's role/tenant/key does not persist. |
| LCM-24 | Availability | Tenant A floods jobs at controlled test volume. | Quotas/bulkheads preserve B's throughput per target. |
| LCM-25 | Break-glass/support | Regular user calls support route or spoofs override param. | No bypass; privileged access gated and audited. |
| LCM-26 | Control-plane audit | Runtime worker tries deleting logs, backups, or disabling alerts. | Denied; forensic evidence protected. |

### 18.1. Do Not Stop at HTTP 403

An endpoint returning `403` after queueing a job, generating a CSV, or calling a payment provider still fails. For critical tests, verify:

- Authorization decision and real caller identity.
- DB, transaction, queue, outbox, and worker state.
- Downstream API calls, KMS keys, external providers.
- Object storage, response caches, temp files, and download links.
- Audits and logs for secret leaks or dropped events.
- Actual limits on runtime credentials, including assume-role and deploy rights.

### 18.2. Regression Test Pseudocode

~~~typescript
test("executor cannot use shared rights to read tenant B report", async () => {
  const authA = await fixtures.loginAs("tenant-a-reader");
  const reportB = fixtures.reportOfTenantB;

  const direct = await api.requestExport(authA, reportB.id);
  expect([403, 404]).toContain(direct.status);

  // Also test async path with an identity lacking permission to publish sensitive jobs.
  const publish = await testBroker.tryPublishAs(
    "notification-worker",
    "admin-jobs",
    { action: "report.export", reportId: reportB.id }
  );
  expect(publish.allowed).toBe(false);

  await testHarness.drainAuthorizedConsumers();

  expect(await reportOutput.existsUnauthorizedExport(reportB.id)).toBe(false);
  expect(await audit.hasUnauthorizedExport(reportB.id)).toBe(false);
});
~~~

This is test-design pseudocode, not a specific product API. Tests must confirm real consumers ran under real workloads/credentials, test fixtures have observable state, and "zero export" did not happen merely because broken infrastructure skipped processing.

## 19. Fault Injection: Checking Escalation Paths When Shared Mechanisms Fail

Shared-mechanism failures create wide impact and pressure to "temporarily disable checks." Actively test:

| Failure | Risk Path | Expected Safe Behavior |
|---|---|---|
| **Policy service timeout** | Shared executor skips authorization to finish jobs. | Never run sensitive operations without `ALLOW`; bounded retries or temporary error. |
| **Cache serves stale `ALLOW`** | Revoked privileges continue working. | Appropriate TTL/invalidation; never apply out-of-context decisions. |
| **DB pool exception** | Session tenant/role leaks into next request. | Transaction cleanup, state reset, or evict dirty connection from pool. |
| **Broker redelivery** | Worker triggers side effects a second time. | Logical-operation idempotency, state verification, reconciliation. |
| **KMS unavailable** | Fallback to hard-coded keys or skip verification. | Never drop to weaker unapproved secrets/modes; key-dependent tasks fail/degrade safely. |
| **Runner crash** | Tenant A's temp output becomes B's input. | Per-job data scoping, cleanup/ownership, controlled recovery. |
| **CI/CD failure** | Recovery workflow runs under shared admin role. | Recovery path carries explicit scoped rights and approvals, never default elevation. |
| **Audit sink failure** | Evidence lost; sensitive work runs unmonitored. | Per policy: durable buffering, restricted actions, or halt when mandatory audit fails. |
| **Quota service failure** | One tenant runs uncapped and starves everyone. | Safe local caps/defaults; never switch to unlimited. |

Fail secure does not force everything offline. Independent flows unaffected by the failed check can keep running after separate analysis. However, **errors must never mint new privileges or wider access paths**.

## 20. Defense in Depth Without Shared Single Points of Failure

If API, gateway, and worker all trust the exact same self-asserted `tenantId` header, those three layers **are not independent**. Design complementary constraints:

1. **Gateway** authenticates callers and establishes trusted identity context.
2. **Business API** checks whether the user may perform the action on the resource.
3. **Job registry/consumer** verifies the job came from an authorized source, stays valid, and matches scope.
4. **DB/IAM** restricts roles and data accessible to workers.
5. **KMS/storage** grants only matching actions/keys/objects; no admin credentials for workers.
6. **Control plane** bounds deploys/assume-role/policy edits to close indirect paths.
7. **Audit/monitoring** detects and supports investigating anomalous behavior.

Not every layer evaluates identical business rules, yet every path must hold **strong, unbypassable enforcement points**.

### 20.1. The Paradox of Shared Mechanisms

Centralizing one policy engine cuts duplicated logic bugs yet raises the stakes if that engine or its config is compromised. The answer is not copying the engine endlessly; instead:

- Restrict who can edit policies and limit policy scope.
- Use policy-as-code, reviews, and automated tests.
- Separate authorization decisions from privileges executing side effects.
- Cap workload permissions even if application-layer policy errs.
- Verify and monitor critical configs across relatively independent boundaries.

## 21. Trade-Offs Between Sharing and Separation

| Choice | Pros | Costs/Risks | When to Consider |
|---|---|---|---|
| **Shared security library, separate runtimes** | Consistent logic, less duplicated code. | Must update library across services; library bugs affect many targets. | Many services need one standard primitive/validator. |
| **Centralized gateway/policy** | Uniform governance, central audit. | Shared failure point, risk of misconfiguring shared rules. | Multi-service platforms needing unified access governance. |
| **Broad-privilege shared worker** | Easy initial rollout. | Large blast radius, confused deputy, hard-to-prove bounds. | Avoid across functions/assets with differing sensitivity. |
| **Task-scoped workers, narrow-policy shared broker** | Shrinks per-worker rights while keeping orchestration shared. | More identities, configs, and policy tests. | Multi-tenant jobs spanning multiple privilege classes. |
| **Mechanisms split per tenant/tier** | Cuts cross-impact, improves quotas and data rights. | Higher resource and ops complexity. | Sensitive tenants, strict isolation/availability mandates. |
| **Dedicated accounts/projects and control planes** | Fewer shared rights, stronger admin boundaries. | Higher deploy, observability, backup, and patching costs. | High-impact assets or unacceptable blast-radius risks. |

Guiding rule: **share components that do not transfer privileges across principals; separate or strictly bound components holding strong permissions and sensitive state**. Never sacrifice authorization accuracy solely to preserve a "maximally reusable" code path.

## 22. Sample ADR Assessing Privilege Escalation Paths

~~~text
Decision:
  Forbid shared automation runner from executing arbitrary commands under an admin role.
  Use an authoritative job registry, task-scoped worker identities,
  and an operation broker checking action/resource/tenant.

Assets:
  Multi-tenant reports, payment API, KMS signing keys, IAM, backups,
  output storage, and audits.

Threat Model:
  Tenant A user, low-privilege producer, or plugin can control payloads.
  A runtime worker may be compromised; IAM/control-plane compromise
  is evaluated as a distinct scenario.
  Assumes attackers lack production secrets or cloud root.

Shared Mechanisms:
  Gateway, policy engine, queue, cache, DB pool, storage, CI/CD,
  operation broker.

Invariants:
  Callers cannot wield executor privileges to read/edit out-of-scope assets.
  No sensitive action relies solely on client-supplied tenant/role.
  Queue/DLQ/replay/legacy paths cannot bypass policy.
  Keys and credentials never exceed each workload's task need.
  Policy ERROR/INDETERMINATE never evaluates as ALLOW.

Enforcement Points:
  Verify caller identity and token audience.
  API policy by action/resource/context.
  Job registry/server-side scope and worker verification.
  Task-scoped DB/IAM/KMS/storage roles.
  CI/CD separates deploy from IAM escalation rights.
  Cache context + TTL/invalidation.

Testing:
  LCM-01..LCM-26; users A/B; test worker credentials,
  control-plane roles, shared state, concurrency, retries, and faults.
  Observe HTTP + DB, queues, KMS, storage, audits, and side effects.

Residual Risk:
  Shared policy engine bugs, control-plane admins, runtime escapes,
  exported info cannot be un-seen once downloaded,
  shared resources may still impact availability.

Owner and Review Schedule:
  Security owner, platform owner; re-review on IAM changes,
  new actions, queue/cache/policy changes, or plugin updates.
~~~

ADRs do not guarantee safety automatically; they connect **privilege path → control → evidence**, ensuring future features do not quietly widen a shared mechanism's reach.

## 23. Misconceptions to Avoid

**"Because authentication passed, the shared executor can run any task."** Authentication identifies the caller; it never authorizes every action/resource. Business policies and minimal runtime rights remain mandatory.

**"Sharing a security library always violates least common mechanism."** Sharing pure libraries does not automatically share runtime credentials or state. Evaluate shared authority and interaction channels.

**"A shared gateway enforces policies, so all backends are safe."** Backends may be reachable directly, tokens can carry wrong audiences, or object checks may be missing. Always inspect bypass routes.

**"Separate service accounts all holding admin rights provide isolation."** Distinct identities still carry an uncontained blast radius if every account holds system-wide permissions.

**"Messages in an internal queue are always trustworthy."** Compromised producers, replays, DLQs, and schema-valid payloads can still trigger unauthorized actions. Consumers must verify origin, state, and permissions.

**"Cached ALLOW applies to the same resource regardless of caller."** Permissions also depend on subject, action, tenant, time, and policy version. Context-missing cache keys transfer rights across users.

**"KMS holds the private key, so callers can safely sign anything."** `Sign` is a powerful capability. Constrain payload, key, purpose, and approvals.

**"Someone without cloud admin cannot escalate to cloud admin."** Permissions to deploy, edit workflows, assume roles, or edit trust policies create indirect escalation paths.

**"HTTP 403 proves no privilege escalation occurred."** Side effects may already have fired earlier; inspect DBs, queues, external APIs, storage, and audits.

**"One container per service is enough."** Containers can share kernels, networks, tokens, and control planes; inspect effective permission boundaries.

**"Least common mechanism demands splitting all infrastructure."** Sharing improves consistency and cost. The essence is **preventing unintended privilege-transfer channels** and verifying critical rights.

## 24. Self-Assessment Questions

1. Why is a shared executor with admin rights dangerous even when all callers are properly authenticated?
2. Distinguish least common mechanism from least privilege, complete mediation, and compartmentalization.
3. What is a confused deputy? Describe a case where a low-privilege caller makes a high-privilege service act on its behalf.
4. Why can a client-sent `tenantId` never serve as sole authority for a DB or worker?
5. A token has a valid signature yet was issued for API A. Why must API B check audience?
6. How can an `ALLOW` cache keyed only by `resourceId` cause escalation? What must be tested upon revocation?
7. Under what conditions can a shared DB connection pool leak tenant context? Why are transaction/connection resets critical?
8. A plugin sends events to a worker holding payment permissions. Which boundaries must be verified before creating side effects?
9. A CI/CD role lacks direct KMS access yet can deploy the signing service. What indirect privilege path can it form?
10. KMS supports `Sign` without exporting private keys. Is that enough to make a `sign(arbitrary_payload)` endpoint safe?
11. If the policy service times out, why must sensitive transactions never default to allow?
12. A job was approved before the user's permissions were revoked prior to execution. What policy must be defined and tested?
13. Why does protecting only REST APIs while leaving DLQ replays unguarded violate complete mediation?
14. A user can pass arbitrary URLs to a shared HTTP proxy service. What turns that service into an escalation or data-leak path?
15. Explain how to use the report worker's real runtime permissions to prove it cannot read tenant B's DB, sign via KMS, or alter IAM.
16. With shared caches, DB pools, and runners, when must concurrency tests probe for leaked state from prior callers?
17. Does splitting workers by function while sharing one cloud admin role truly reduce blast radius? Why or why not?
18. Beyond HTTP responses, which systems must be observed to confirm an unauthorized request produced zero side effects?
19. When should gateways/policies remain centralized versus separating control planes or execution privileges?
20. Which invariants, privilege paths, evidence, and residual risks belong in an ADR evaluating escalation through shared mechanisms?

**Conclusion:** **Auditing privilege escalation through shared mechanisms** means checking whether low-privilege users, services, or plugins can leverage **the identity, state, or strong privileges of a shared component** to produce effects beyond their granted scope. Least common mechanism does not ban code or infrastructure reuse; it requires **reducing shared authority and dangerous interaction channels**, constraining generic APIs, separating identities, clarifying delegation boundaries, and guarding secondary paths such as caches, queues, KMS, CI/CD, and plugin brokers. Only testing with real identities, unauthorized inputs, concurrency, fault injection, and final side-effect evidence proves a shared mechanism **does not become an escalation ladder**.
