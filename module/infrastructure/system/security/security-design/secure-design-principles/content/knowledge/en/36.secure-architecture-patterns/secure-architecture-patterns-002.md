# Least privilege service

## Learning objectives

After studying this lesson, learners can:

- Explain **least privilege service** as an architectural pattern in which each service or workload is granted only the minimum privileges required, for the exact resources, actions, environment, and time window.
- Distinguish **workload privilege** from **end-user permission**; avoid using a broadly privileged service identity to execute unauthorized user requests (*confused deputy*).
- Design multi-layer privilege boundaries across IAM, service-to-service authorization, databases, messaging systems, networks, secrets, storage, and OS/container execution privileges.
- Identify **trust boundaries**, risk models, security invariants, and call paths that could bypass controls.
- Practice building permission matrices, illustrative policies, workload separation approaches, and tests covering both allowed and denied cases.
- Evaluate error handling, privilege changes, emergency operations, and monitoring to preserve security guarantees as services evolve.

**Module context:** This lesson belongs to the *Secure architecture patterns* chapter of the *Secure Design Principles* module. The module requires applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while identifying trust boundaries, minimizing attack surface, and evaluating architectural decisions before deployment. The *least privilege service* pattern translates those principles into how services are partitioned, identities are issued, communication is designed, and effective privileges are verified.

## 1. What is a least privilege service?

The **principle of least privilege (PoLP)** requires that a principal hold only the permissions needed for its defined function and no more. In distributed systems, a principal may be a user, service account, process, job, function, container, or integrated application. **Least privilege service** applies PoLP specifically to **execution units and service boundaries**.

For example, a service whose sole job is sending registration confirmation emails:

- Needs to call the email-sending API with **send permissions** for approved domains and templates.
- May need to read selected contact fields from a business service.
- **Does not need** permission to read the entire customer database, create admin users, delete backup buckets, modify network configurations, or deploy to production.
- Does not need to hold software-release credentials inside the same process that renders email templates.
- When the email provider fails, the service must not use that failure as a reason to access out-of-scope data or route through an unapproved new provider.

The core objective is reducing the **privileges actually usable when a component malfunctions or is compromised**, not merely shrinking the line count in a policy file.

### 1.1. Dimensions of "minimum"

| Privilege dimension | Question to answer | Example constraint |
| --- | --- | --- |
| **Subject** | Which service/workload holds the privilege? | Dedicated identity for `email-worker`, not a cluster-wide shared identity |
| **Action** | May it read, write, delete, grant access, or administer? | Only `send_email`, not `manage_provider_accounts` |
| **Resource** | Which records, buckets, queues, or APIs does it apply to? | Only the `notifications/outbound/` prefix, not all storage |
| **Data** | Which fields and tenants may the service see? | Only recipient email and template ID, not full customer profiles |
| **Environment** | Does it work in dev, staging, or production? | Staging tokens are invalid in production |
| **Time** | When is privilege granted and when does it expire? | Short-lived credentials for approved tasks |
| **Context** | Which conditions must hold? | Only authenticated workers executing authorized jobs |
| **Network path** | Which destinations may it contact? | Egress to approved email API only, not unrestricted Internet |
| **Delegation** | May it delegate privileges onward? | Cannot mint tokens broader than the original grant |

Restricting one dimension does not replace others. For example, `read`-only across **all tenants** can still be highly dangerous. A token valid for only 10 minutes that can delete all of production is not "minimal" merely because it is short-lived.

### 1.2. Why splitting services does not automatically create least privilege

Splitting a monolith into microservices creates seams where permissions can be separated, but **does not automatically** reduce privilege. If all services share a single root database credential, share the same cloud secrets, and can call every internal API, one compromised service can still impact the entire system.

Conversely, a modular monolith with strictly enforced module boundaries and permissions can carry lower risk than many microservices sharing broad identities and privileges. Architecture patterns must be judged by **effective privilege boundaries**, not the number of services.

## 2. Placing least privilege within a trust boundary model

Consider an order-processing SaaS architecture:

```mermaid
flowchart LR
    C["Untrusted client"] --> G["API Gateway"]
    subgraph I["Service domain"]
        G --> O["Order API"]
        O --> P["Payment Adapter"]
        O --> Q[("Job Queue")]
        Q --> E["Email Worker"]
        O --> D[("Order DB")]
        E --> N["Notification Store"]
    end
    P --> X["Payment Provider"]
    E --> Y["Email Provider"]
    O --> T["Audit / Telemetry"]
    P --> T
    E --> T
```

Each component has distinct responsibilities:

- **Gateway:** authenticates clients, blocks clearly invalid requests, enforces rate limits and routing; has no need to read payment databases directly.
- **Order API:** verifies whether the actor has permission to create and view orders and queries order data for the right tenant; needs neither email-sending credentials nor full payment keys.
- **Payment Adapter:** uses only approved transaction privileges for the provider and minimal payment data; needs neither HR administration access nor full account reads.
- **Email Worker:** processes controlled jobs, reads only notification-relevant info, and sends emails per policy; needs no permission to mutate payment states.
- **Audit/Telemetry:** receives filtered events; holds no privileges to execute transactions or assign user roles.

Every arrow is a **path of data and authority**. Define who authenticates whom, what privileges are proven, what the target service may do, and what happens if input along that arrow is forged.

### 2.1. Three situations never to conflate

**Service A being allowed to connect to B** does not mean A may invoke every method on B.

**Service B having credentials to read a database** does not mean every user acting through B may read every record.

**A request authenticated by the Gateway** does not mean every downstream operation is authorized. The service owning the resource typically must verify action/resource/tenant at the point of execution.

Therefore, a least privilege service must combine **workload authorization** (which service may call) with **business authorization** (which task is allowed on behalf of which actor). Network rules or mTLS alone are insufficient.

## 3. Start with security invariants, not policy JSON

A **security invariant** is a property that must always hold, regardless of service version, hosting node, or whether communication flows over queues or HTTP.

| Code | Invariant | How to verify |
| --- | --- | --- |
| **INV-IDENTITY** | Every sensitive privilege is bound to a verified service/workload identity | Test invalid credentials, unknown services, and unauthenticated connections |
| **INV-AUTHZ** | Sensitive operations execute only if both workload and actor hold appropriate permissions | Negative tests at endpoints and data layers |
| **INV-TENANT** | Services never access out-of-scope tenant data | Tenant isolation tests using identical local IDs across different actors |
| **INV-SECRETS** | A service neither receives nor reads secrets unnecessary for its task | Inspect mounts/env/secret stores; attempt reads using actual workload identity |
| **INV-EGRESS** | Confidential data never leaves approved destinations | Test network policies, adapter egress, and payload minimization |
| **INV-FAIL-SAFE** | When authn/authz cannot be trusted, sensitive actions do not evaluate to `allow` | Fault injection against policy engine, tokens, or DB |
| **INV-AUDIT** | High-privilege actions emit required audit events with accurate identity and protection | Inspect events across success, denial, failure, and retry paths |

Invariants should be stated in terms of **observable outcomes**. "Every service uses JWT" is not an invariant; JWT is just one way to carry identity proof. A better invariant is: "Target services do not execute sensitive operations unless valid identity and permissions are verified."

## 4. Decompose permissions before creating services

### 4.1. Build a responsibility and privilege matrix

Pick a use case, list required operations, and grant only enough privilege to perform them.

| Workload | Permitted tasks | Minimum data/API | Privileges that must be excluded |
| --- | --- | --- | --- |
| `order-api` | Create and read orders within verified tenant | `order:create`, `order:read`, approved order fields | Reading payment provider secrets, modifying IAM |
| `payment-adapter` | Request charges/refunds within contract bounds | Narrow-scoped provider token, payment reference | Reading full customer profiles, cloud administration |
| `email-worker` | Send notifications for valid jobs | `queue:consume`, read filtered payload, `email:send` | Querying all user tables directly, deleting orders |
| `report-worker` | Export reports within delegated scope | Read scoped tenant data, write protected export objects | Exporting all tenants via self-declared headers |
| `schema-migrator` | Run approved migrations | Schema privileges needed during maintenance window | Permanent schema admin privileges for application runtime |
| `security-auditor` | Read scoped audit events | Restricted log/audit queries | Modifying/deleting events or granting permissions to itself |

A "which service needs what" matrix should serve as **the source input for IAM, database grants, network policies, token scopes, and tests**. If teams secure each layer independently without reconciling against a shared permission table, excess privileges easily creep in.

### 4.2. Distinguish application permissions from user permissions

For instance, `report-worker` needs technical permission to read reports. That permission only authorizes it to **read data explicitly authorized for a specific job**. If the service accepts a payload `{"tenant":"B","all":true}` and executes it using broad credentials, it can be turned into a *confused deputy*.

Every request must verify:

1. **Workload:** who called the service or sent the message, and is the proof trustworthy and from the right environment?
2. **Actor or grant:** who initiated it, where does the delegated scope originate, and is it still valid?
3. **Action:** is the operation truly reading, exporting, modifying, or granting privileges?
4. **Resource:** which tenant owns the ID or record set, and could it be client-chosen?
5. **Conditions:** do policy version, expiration, state, size limits, and approval steps hold?

Execution is permitted only when all required conditions are met. Not every request within a single service needs the same privilege level.

## 5. Workload identity and inter-service privilege boundaries

### 5.1. Identities must be separated by responsibility

A common anti-pattern is using **one shared service account** for gateway, APIs, workers, and maintenance jobs. This obscures action attribution, prevents revoking a single workload independently, and widens blast radius.

Instead:

- Each workload or equivalently privileged functional group gets a **distinct identity**.
- Separate **production**, **staging**, and **development** identities; tokens from one environment must not work in another.
- Scope each identity's call permissions strictly to required APIs and resources; avoid `admin` roles or wildcards where narrow permissions work.
- Use short-lived credentials and controlled issuance/rotation where supported by the platform.
- Prevent workloads from minting new identities, spoofing other identities, or granting permissions to themselves.

**One instance does not necessarily require a unique identity.** Assigning identities per service, job type, or instance depends on isolation, operational, and infrastructure goals. What must be avoided is sharing an identity across tasks with different risk levels and privileges.

### 5.2. mTLS and identity do not replace authorization

mTLS can verify peers via certificates within a trusted system. However, merely having a valid certificate for service A **does not prove** A is permitted to call `POST /refund`.

A target service should check:

- Does the calling identity belong to the permitted workload group and correct environment?
- Is the endpoint/action within that workload's granted permissions?
- If acting on behalf of a user, is the delegated authority valid, targeted at the right service audience, narrowly scoped, and unexpired?
- Is the specific resource within permitted bounds, including tenant and field-level permissions?

A validly signed token issued for a **different audience** or lacking sufficient scope must be rejected. Never use caller-supplied `X-Role`, `X-User-ID`, or `trace_id` as authorization proof.

### 5.3. Prevent privilege escalation across call chains

When Service A calls Service B which calls C, one risk is **escalating privileges** because each downstream service holds broader runtime permissions than its caller. Delegation must ensure:

- Downstream grants are **no broader** than what the system authorized for the task.
- Tokens target specific audiences, carry reasonable lifetimes, and are bound to authorized presenters.
- Target services evaluate permissions by resource/action rather than blindly trusting an "already authenticated" claim from a prior hop.
- Audits can trace the originating actor, executing workload, and grant used in the decision.

If the infrastructure uses token exchange or delegated tokens, verify the exchanging identity, scope, and token issuance policy as well. **Token exchange does not automatically guarantee least privilege.**

## 6. Enforce permissions at execution points, not just the API Gateway

### 6.1. The Gateway is one defensive layer

The Gateway should authenticate public callers, strip client-forged internal headers, enforce rate limits, and control routing. Yet the service owning data must ensure **no secondary execution path** bypasses policy.

For example, endpoint `GET /customers/{id}`:

- The Gateway knows the user is logged in.
- Customer Service knows which tenant owns the customer.
- Policy Service (or equivalent logic) knows which fields the actor may view.
- The data layer adds protection via tenant-scoped queries.

If Customer Service assumes "requests came through the gateway" and reads any ID blindly, a batch job or lower-privileged service calling it directly can bypass the barrier.

### 6.2. PEP, PDP, and enforcement placement

A **Policy Enforcement Point (PEP)** blocks or permits actions. A **Policy Decision Point (PDP)** returns decisions based on context. These may be internal libraries, separate policy services, or data-layer controls; no single topology is mandatory.

```mermaid
flowchart TD
    R["Incoming request to service"] --> I["Verify workload and identity/delegation"]
    I --> A["PEP: action, actor, resource, tenant"]
    A --> P["PDP or trusted policy"]
    P -->|deny / unknown| X["Deny; do not read sensitive data"]
    P -->|allow + scope| D["Query scoped tenant and fields"]
    D --> O["Filtered response"]
    P --> T["Audit decision appropriately"]
```

PEPs must sit on **every path**: REST/gRPC, queue consumers, admin endpoints, background exports, and internal APIs. Placing a PEP only at the gateway fails because it lacks resource context and misses paths that bypass the gateway.

### 6.3. Data permissions must be enforced before returning results

**Never** query an entire table and return objects with sensitive fields to the frontend hoping the client hides unauthorized fields.

```typescript
// Illustrative pseudocode, not a specific framework API.
async function readOrder(
  ctx: VerifiedWorkloadAndActor,
  orderId: string
) {
  const decision = await policy.authorize({
    workload: ctx.workloadId,
    actor: ctx.verifiedActorId,
    action: "order:read",
    resource: orderId,
    tenant: ctx.verifiedTenantId
  });
  if (!decision.allowed) throw new PublicNotFoundError();

  const order = await db.findOrderWithinTenant({
    orderId,
    tenantId: ctx.verifiedTenantId
  });
  if (!order) throw new PublicNotFoundError();

  return projectAuthorizedFields(order, decision.allowedFields);
}
```

In this example, `ctx` must be produced by a trusted authentication layer; `findOrderWithinTenant` must filter using the verified tenant value. Policies must never evaluate permissions solely on client-supplied IDs and roles.

## 7. Least privilege in databases and storage

### 7.1. Split database accounts by purpose

A single database account shared across all operations creates severe risk. Consider separating privileges:

- **Read-only service:** `SELECT` only on necessary tables/views.
- **Write service:** `INSERT/UPDATE` only on owned tables/columns; restrict `DELETE` if unneeded.
- **Reporting service:** use minimized views or aggregated tables, not full personal profiles.
- **Migration job:** temporary schema privileges within an approved workflow; never use migration credentials at runtime.
- **Backup/restore:** separate privileges and processes, never sharing an identity with the application.

Database permissions cap damage when application code is exploited. If an API only reads orders but its DB credential can `DROP TABLE` or read every table, the blast radius upon API compromise multiplies.

### 7.2. Tenant isolation lives in both queries and policies

Query example:

```sql
-- @tenant_id must come from an authenticated context.
-- @order_id is the resource ID requiring further permission checks.
SELECT id, status, total_amount
FROM orders
WHERE tenant_id = @tenant_id
  AND id = @order_id;
```

The tenant predicate protects one layer. However, an actor in the same tenant **is not automatically permitted to read every order**; policy must evaluate roles, relationships, or business state. Where appropriate, use row-level security, views, or database tenant constraints as an extra defense layer.

Verify empirically: could a service role accidentally **bypass RLS**, could a session tenant variable originate from an untrusted source, or can a migration job exceed bounds? Never read a policy file alone and conclude it is safe.

### 7.3. Object storage and file exports

A report-export service should:

- Write objects only to approved buckets or prefixes.
- Bind objects to tenants/jobs using verified metadata.
- Generate download URLs with short expirations and narrow scope, or have the backend check permissions before serving files.
- Never grant bucket-wide `list/read` to a service that only needs to `put` job outputs.
- Configure retention, cleanup, and auditing appropriate to data sensitivity.

Note: **prefixes are not automatically security boundaries** unless IAM/storage policies actually enforce restrictions at that level. Test using the workload's real credentials.

## 8. Network permissions: default-restrict, but do not treat network as auth

### 8.1. Restrict ingress/egress

A PDF-processing service does not need access to every internal API or the open Internet. Network segmentation can:

- Allow **ingress** traffic only from authorized APIs/workers.
- Allow **egress** only to actually needed databases, services, and vendor endpoints.
- Restrict access to metadata services, control planes, and administrative paths.
- Isolate low-trust workloads and reduce lateral movement risk.
- Log or alert on denied connections appropriately per data sensitivity.

```mermaid
flowchart LR
    G["Gateway"] --> A["Order API"]
    A --> D[("Order DB")]
    A --> P["Payment Adapter"]
    P --> V["Payment provider"]
    Z["Unrelated workload"] -. "Not permitted" .-> D
    A -. "Unnecessary" .-> M["Cloud control plane"]
```

Default-denying unneeded traffic reduces attack surface, but policies must include well-designed allowances for DNS, administrative services, or essential observability. Do not claim "deny all egress" is sufficient if operational realities force teams to disable the policy later.

### 8.2. Network policy is one layer, not the final authorization source

IPs can change, pods can be replaced, and workloads in the same subnet can be compromised. Thus:

- Workload authentication and endpoint-level authorization remain mandatory.
- Never infer user roles from network origin.
- For vendor webhooks, verify appropriate authentication proof and protocol-level replay protection.
- For fetching user-supplied URLs, evaluate SSRF, redirects, internal/metadata addresses, and credential leakage to unauthorized targets.

A service with restricted egress can still be abused to exfiltrate data to a **valid destination** if payloads are unchecked. Data minimization and authorization must precede egress.

## 9. Secrets, runtime, and execution privileges

### 9.1. A secret is an access privilege, not just config data

API keys, tokens, private keys, and database credentials grant the ability to perform actions. Anyone who reads them can often **borrow the privileges** of the credential owner.

Good design practices:

- Each service receives only the secrets it genuinely uses; do not mount an entire vault or share production `.env` files.
- Credentials must have scoped permissions, audiences, expirations, and rotation mechanisms.
- Never embed secrets in images, source code, URLs, logs, traces, tickets, or message queues.
- Secret stores/IAM must verify workload identity before returning secrets; merely "knowing a secret's name" is not read permission.
- Separate dev, staging, and production credentials; never copy production secrets into test environments for convenience.
- Maintain runbooks to revoke and rotate secrets when a service is compromised without triggering cascading outages.

### 9.2. Process/container privileges

PoLP does not stop at cloud IAM. For runtimes/containers, evaluate:

- Run as a non-root user whenever the application does not require root.
- Restrict Linux capabilities, syscalls, and privilege escalation per threat model and platform.
- Use read-only filesystems or restrict writable directories where appropriate.
- Avoid mounting host filesystems, runtime sockets, node credentials, or volumes containing other services' data unless required.
- Limit CPU/memory/processes/time so faulty dependencies cannot exhaust shared environment resources.
- Isolate risky input processing (e.g., converting external documents) into dedicated sandboxes/workers when isolation benefits are clear.

**"Running non-root" is insufficient if the process holds a cloud token that reads all data.** Conversely, shrinking IAM privileges does not replace sandboxing if a dependency can exploit the host.

### 9.3. Limit inputs passed to dependencies as well

A CSV or PDF parser running in the same process inherits the service's privileges. If it only needs a file's bytes and returns parsed results, do not pass the entire request object, tokens, database connections, or cloud credentials into its callbacks.

For low-trust dependencies or untrusted data processing, split execution into a worker with a **separate identity and network policy**. The goal is shrinking *blast radius* if a parser is exploited, not creating arbitrary architectural complexity.

## 10. Async jobs, queues, and delegated privilege

### 10.1. Messages do not carry implicit permissions

Suppose Order API creates a notification job. A message containing `tenant_id`, `recipient`, and `template` placed by a producer does not prove the job is legitimate if any unauthorized producer could publish to the queue. Broker ACLs are only a first layer; job contents still require verification.

A secure pattern:

1. The API authenticates the user and verifies the operation is permitted.
2. The API persists a **job record** in an authoritative store with actor, tenant, scope, template, TTL, and status.
3. The queue carries only `job_id` or a protocol-verified/signed payload.
4. The worker verifies the producer/workload, loads the job record, and checks execution conditions and data scope.
5. The worker uses credentials restricted to sending approved notifications, not reading arbitrary profiles by self-declared IDs.
6. Handle retries and idempotency; audit outcomes; prevent infinite retries or data leaks via dead-letter queues.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant J as Job Store
    participant Q as Queue
    participant W as Email Worker
    participant S as Email Provider
    U->>A: Request action
    A->>A: AuthN/AuthZ actor + tenant
    A->>J: Persist job and approved scope
    A->>Q: job_id
    Q->>W: job_id
    W->>J: Load job within trusted scope
    W->>W: Verify state, TTL, policy
    W->>S: Minimal email data only
    S-->>W: Send result
    W->>J: Update outcome + audit
```

### 10.2. Time-bounded user delegation

A task queued at 09:00 and processed at 11:00 may encounter an actor whose permissions were revoked in the interim. The system must decide upfront:

- **Re-authorize at execution:** suited for sensitive data operations where current permissions are mandatory.
- **Bounded delegation:** a scoped, time-limited grant issued by a trusted authority, with abuse controls and revocation considerations.
- **System task:** no direct user actor, but the workload must have a dedicated identity, valid purpose, and fixed scope.

No single strategy fits every case; **what is wrong** is letting workers wield unbounded permissions just because "the job came through the API." Rules must be encoded into policies, job schemas, logs, and tests.

## 11. Caching, policy versions, and privilege creep

### 11.1. Cached permissions can go stale

A service checks permissions and caches `allow`. Later, an admin revokes the user's role. If the service continues honoring the stale cache indefinitely, authorization invariants break.

Risk-appropriate mitigations:

- Bound TTL and key caches by actor, action, resource, tenant, and policy version as needed.
- Invalidate caches or propagate revocation events on sensitive flows.
- Check permissions close to execution time for data deletion, role assignment, funds transfers, or large exports.
- Never default to using cached `allow` during policy engine outages unless an explicit, bounded, risk-approved exception model exists.
- Measure stale decision rates, policy errors, and divergence between old/new code paths.

Distinguish **data caches** from **authorization decision caches**. The two require different isolation, expiration, and validation policies.

### 11.2. Service accounts accumulating permissions

Over time, operators may grant extra permissions to a shared identity to quickly fix production issues. Old permissions are never removed after features move, causing **privilege creep**.

A minimal process:

1. Feature changes must update the intended permission matrix.
2. Added privileges require an owner, scope, justification, and review expiration if exceptional.
3. Monitor **granted** vs. actually **used** permissions, though "never observed used" alone should not trigger blind deletion without business verification.
4. When retiring endpoints or migrating data stores, revoke obsolete permissions as part of the migration plan.
5. Run negative tests to ensure removed privileges do not silently return.

## 12. Secure defaults and failing securely when dependencies break

**Fail securely** in a least privilege service does not necessarily mean returning 500 for every failure. The critical meaning is that **failures must never escalate privileges or expose data**.

| Failure condition | Reaction to avoid | Secure design behavior |
| --- | --- | --- |
| Token cannot be verified | Trusting user/tenant headers to continue | Reject or return appropriate error; do not run sensitive operations |
| PDP timeout | Defaulting to `allow` to preserve uptime | Refuse execution without trusted decision; mark unverified status |
| Secret provider outage | Using hardcoded admin credentials in image | Bounded retry/secret caching per policy; never add bypass paths |
| DB read-only or disconnected | Switching to shared DB admin account | Return transient error or defer job; keep minimal privileges |
| Queue backlog | Skipping scope checks to catch up faster | Enforce capacity limits, valid job retries, and backpressure |
| Email provider failure | Routing data to an arbitrary unapproved vendor | Bounded retries or error out; use only pre-approved fallbacks |
| Mandatory audit write fails | Proceeding with high-privilege action as normal | Per business policy: halt/deny or use approved durable audit buffering |
| Service overload | Opening unauthenticated debug/admin endpoints | Apply resource limits and authorized operational controls |

It is essential to distinguish **diagnostic telemetry that can be dropped cleanly** from **policy-mandated security audits**. Not every logging glitch must halt business workflows, but audit requirements must never be downgraded by claiming diagnostic traces are "good enough."

### 12.1. Degraded mode requires no extra privileges

If a product recommendation service goes down, a storefront can fall back to static recommendations. However, degraded modes must never allow:

- Viewing personal data when the authorization service is down.
- Creating orders without tenant validation.
- Using an admin service account to call downstream services on everyone's behalf.
- Sending PII to an unvetted fallback endpoint.

**Resilience must be designed in advance**, never improvised by disabling controls during an outage.

## 13. From privilege design to configuration and implementation

### 13.1. Vendor-agnostic illustrative policy

This is **configuration pseudocode**, not an IAM schema for a specific cloud:

```yaml
workload: notification-worker
environment: production

identity:
  kind: workload-identity
  audience: notification-service

allowed_actions:
  - action: queue.consume
    resource: notifications.outbound
  - action: job.read
    resource: notifications.authorized-jobs
  - action: email.send
    resource: approved-template-sender

network:
  ingress:
    - from: job-runner-control
  egress:
    - to: email-provider-api
    - to: job-store-api
    - to: approved-telemetry-collector

secrets:
  readable:
    - production/notification-provider-send-token

explicitly_denied:
  - iam.modify
  - cloud.admin
  - database.all-tenants-read
  - object-storage.delete-backups
```

In a real system, map every line to the platform's IAM, network policies, secret ACLs, and workload identity mechanisms. **Never** treat a tidy YAML file as proof that privileges are enforced: effective permissions also depend on role bindings, trust policies, namespaces, node identities, and overlapping policies.

### 13.2. Runtime permission check pseudocode

```typescript
type VerifiedContext = {
  workloadId: string;
  actorId: string | null;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

async function sendOrderNotification(
  ctx: VerifiedContext,
  jobId: string
) {
  // ctx must be constructed by a trusted auth layer, never from client headers.
  if (ctx.workloadId !== "notification-worker") {
    throw new ForbiddenError();
  }

  const job = await jobs.loadVerifiedJob(jobId);
  if (!job || job.status !== "READY" || job.isExpired) {
    throw new PublicNotFoundError();
  }

  const decision = await policy.authorize({
    workload: ctx.workloadId,
    actor: job.authorizedActor,
    action: "notification:send",
    tenant: job.verifiedTenant,
    resource: job.id,
    scope: job.allowedTemplate
  });

  if (!decision.allowed) throw new ForbiddenError();

  const payload = buildMinimumApprovedEmailPayload(job);
  const result = await emailAdapter.sendApprovedTemplate(payload);

  await jobs.recordOutcome(job.id, result.safeStatus);
}
```

Functions in this example must be genuinely implemented and tested. Specifically:

- `loadVerifiedJob` must not merely parse data supplied by an untrusted message.
- Checking `ctx.workloadId` does not replace infrastructure-level connection identity verification and workload authorization.
- When user permissions are required at execution time, `policy.authorize` must evaluate permissions per the chosen model; `authorizedActor` does not grant permission by itself.
- The adapter sends only approved fields and handles provider errors without exposing secrets.
- Job state transitions and idempotency must withstand retries without unauthorized or duplicate sends.

### 13.3. Review privilege requests as architectural changes

A request like "give the service read access to all buckets for easier integration" must undergo review:

- Why does the feature require that privilege?
- Can it be narrowed by object/prefix, operation, tenant, duration, or delegated grant?
- Can the high-privilege job be separated from the public-facing service?
- Who approves the exception, its expiration, and its revocation mechanism?
- If the service is compromised, what is the worst an attacker can do?

If these cannot be answered, there is insufficient justification to grant broad permissions.

## 14. Testing least privilege with empirical evidence

Reading a role named `read-only` is not enough. Test actions using the workload's **actual credentials** in a controlled environment.

### 14.1. Positive and negative test matrix

| Test | Action | Expected result |
| --- | --- | --- |
| Valid privilege | Email Worker consumes valid job, sends approved template | Succeeds within scope |
| Wrong queue | Email Worker accesses payment queue | Denied |
| Wrong secret | Email Worker requests DB root credential | Denied; no secret name/value leaked |
| Wrong action | Order API attempts to alter IAM role | Denied |
| Wrong environment | Staging token accesses production endpoint | Denied |
| Cross-tenant | Worker uses forged job pointing to tenant B | Does not read/send tenant B data out of scope |
| Metadata spoofing | Client sends `X-Role: admin` or `baggage: tenant=B` | Effective permissions unchanged |
| Wrong workload caller | Unrelated service invokes admin method | Denied even within same cluster |
| ID-only knowledge | Caller knows another user's `job_id` or object ID | Knowledge of ID alone grants no access |
| Stale cache | Permission revoked while cache has not expired | Does not bypass effective policy per approved model |
| Dependency timeout | Policy engine fails to return a decision | Does not default to `allow` |
| Invalid outbound | Parser/worker calls address outside allowlist | Blocked or unreachable |
| Logs/traces | Pass synthetic test tokens/PII | Never appears in unauthorized telemetry |
| Privilege changes | Grant then revoke a permission | Effective access and audit reflect changes accurately |
| Rollback | Revert to previous version | Does not re-open previously removed broad privileges |

Tests must cover **paths bypassing the gateway**: jobs, callbacks, admin endpoints, health/debug routes, and bulk imports/exports. A service can look spotless on the happy path while still exposing an over-privileged legacy endpoint.

### 14.2. Fault injection and transient state testing

Simulate:

1. Identity provider fails to issue workload tokens.
2. Policy service times out or returns malformed responses.
3. Secrets are revoked mid-job execution.
4. Database becomes read-only or loses connection.
5. Queue redelivers an old message after user permissions were revoked.
6. During a rolling deploy, new service instances have a narrowed identity while an old replica still holds a broad role.
7. Operators toggle a feature flag or roll back to a version prior to a policy change.

Verify **security invariants** in every scenario, not just latency, 5xx counts, or build status. For permission transitions, test in an environment closely mirroring production privileges while using safe synthetic data and credentials.

### 14.3. Illustrative property-based test

```typescript
for (const claimedTenant of generatedTenantIds) {
  const response = await api.getOrder({
    verifiedToken: tenantAUserToken,
    orderId: tenantBPrivateOrder,
    headers: {
      "x-tenant-id": claimedTenant,
      "x-user-role": "admin"
    }
  });

  assert(response.status === 403 || response.status === 404);
  assert(!responseLeaksTenantBData(response));
}
```

Choosing `403` vs `404` depends on resource-existence disclosure policies. If hiding existence is required, compare messages, metadata, headers, caching, and timing channels—not just HTTP status codes.

## 15. Observing, reviewing, and revoking privileges

### 15.1. What needs to be measured?

A least privilege system must track **granted permissions, used permissions, and denied behaviors**. Relevant signals include:

- Changes to IAM roles, service accounts, token scopes, secret ACLs, and network policies.
- Denied calls grouped by workload, action, and policy version.
- Services attempting to reach resources/endpoints outside their allowlist.
- Jobs using special privileges, data exports, and grant/revocation operations.
- Lingering privileges of retired services or old migration paths.
- Workload authentication failures, wrong token audiences, policy timeouts, and stale caches.
- Signs of credentials being used from unexpected environments or workloads.

Never put raw tokens, cookies, or customer data into metric labels or dashboards when tracking permissions. Use controlled opaque references and appropriate retention limits. Audits should distinguish **initiating actor**, **executing workload**, **resource**, **outcome**, and **policy version**.

### 15.2. Illustrative audit event

```json
{
  "event": "job.notification.send",
  "time": "2026-12-03T09:00:00Z",
  "job_ref": "job_opaque_91",
  "actor_ref": "user_opaque_31",
  "workload": "notification-worker",
  "tenant_ref": "tenant_opaque_8",
  "action": "notification:send",
  "policy_version": "v12",
  "authorization": "allow",
  "outcome": "provider_accepted"
}
```

`provider_accepted` may only indicate that the provider accepted the request, **not necessarily that the email reached the recipient**. Audits must name outcomes accurately to reflect reality.

### 15.3. Revoking privileges when services evolve

When splitting out a worker, changing vendors, deleting endpoints, or migrating databases:

- Create a new identity with only needed permissions; never clone the old service's privileges by default.
- Test the new path before shifting traffic; verify all routes, jobs, and policies.
- Revoke old secrets, roles, and network routes as soon as no longer needed, per the migration plan.
- Ensure rollbacks do not depend on revoked credentials or silently re-expand privileges "just to get it running."
- Update the permission matrix, threat model, operational docs, and owners.

Keeping old permissions "just in case" indefinitely is a primary driver of **privilege creep**.

## 16. Break-glass: emergency exceptions must not become the default

During severe incidents, temporary access beyond normal operating bounds may be needed to restore service. **Break-glass** mechanisms should exist only when genuinely required and must be purposefully designed:

- Separated from routine runtime identities; never embed emergency privileges into everyday services.
- Require strong authentication, approvals, or emergency workflows commensurate with risk.
- Bounded in duration, scope, and targets; automatically revoked or reviewed immediately after the incident.
- Emitting dedicated audits, alerts, and evidence for sensitive operations.
- Rehearsed to ensure they work when needed without being abused as a shortcut around deployment defects.

Never create "temporary admin" roles without expirations and owners. If an application only works when break-glass is active, the least privilege design is incomplete.

## 17. Practical scenario: splitting out a notification system

### 17.1. Problem statement

A multi-tenant SaaS currently has a monolith handling orders, payments, and email. Engineering wants to extract `Notification Service` to reduce load. Initial proposal:

1. The new service reuses the monolith's **same database credentials** because it needs user email addresses.
2. The new workload reuses the **old IAM role** that can read/write all buckets and queues to simplify setup.
3. Order API sends queue messages containing `tenant_id`, `user_id`, `email`, and `is_admin`.
4. The worker trusts those fields because the queue runs on the internal network.
5. To protect uptime, when the policy service times out, the worker sends emails anyway and logs a warning later.
6. The email provider SDK logs full request payloads on error to aid debugging.
7. When email delivery fails, the worker fails over to a new provider using a shared environment token.

### 17.2. Analysis questions

1. Which privileges are unnecessary for Notification Service?
2. Where do the new trust boundaries lie, and why does a queue message not prove authorization?
3. How should workload identities, credentials, and data access be separated?
4. How can data passed from Order API to Notification Service be minimized?
5. When the policy service times out, what must happen to uphold `INV-FAIL-SAFE`?
6. What negative tests would prove the service cannot escalate privileges?
7. What scenario demonstrates that "non-root service" alone does not adequately protect data?

### 17.3. Suggested analysis

**Privileges:** Notification Service only needs to consume valid notification queues, read minimal data needed for delivery, and call the email provider with send permissions. There is no reason for it to read all user tables, access backups, modify IAM roles, or mutate payment states.

**Identity and data:** issue a dedicated workload identity for Notification Service, separating secrets and roles from the monolith. The API creates an authorized job record and enqueues only `job_id`. The worker fetches email and template from a trusted source strictly within the granted tenant/job scope; if payloads are used directly, provenance, integrity, expiration, and authorization verification mechanisms are required.

**Boundaries:** Service/API -> queue -> worker and worker -> vendor are two distinct trust boundaries. Messages and webhooks can be replayed, tampered with, or sent by another producer; authenticate sources, prevent replays, and verify authority.

**Failures:** if permissions for a sensitive job cannot be verified, the worker must not send email as if authorized. Transition the job to `WAITING_AUTHORIZATION` or fail cleanly; retry only when conditions are satisfied. Delivery statuses reported from providers must reflect actual reality.

**Telemetry and vendors:** pass only necessary email/template fields to the adapter without logging payloads or credentials; fallback providers must be pre-approved under data and privilege policies. Broad SDK/runtime capabilities must be constrained via egress controls and data minimization.

**Evidence:** test that the worker cannot read billing tables, write outside its object prefix, fetch unrelated secrets, send emails from forged jobs, cross tenant boundaries, default-allow on policy errors, or leak data to logs. Verify using the worker's real credentials in a test environment. A non-root container holding a `cloud-admin` IAM role can still cause catastrophic damage: runtime privileges and cloud privileges are separate layers.

## 18. Pre-deployment architecture review checklist

- [ ] Each service has clear responsibilities and an environment-appropriate distinct workload identity.
- [ ] A workload -> action -> resource -> data -> environment -> duration matrix exists; every broad privilege has justification and an owner.
- [ ] Trust boundaries are mapped across gateway, services, queues, databases, storage, vendors, and telemetry.
- [ ] Workload authorization and end-user/delegated permissions are verified independently at execution points.
- [ ] Roles, tenants, request IDs, trace/baggage, or unverified message metadata are never used to grant privileges.
- [ ] IAM, service APIs, DB grants, object storage, and secret ACLs are all restricted to needed privileges.
- [ ] Network ingress/egress is restricted to required destinations; internal network location is never treated as auth proof.
- [ ] Runtimes/containers minimize privilege escalation, unnecessary mounts, and host/control-plane access.
- [ ] Credentials are short-lived, narrowly scoped, environment-separated, and support revocation/rotation.
- [ ] Caches, policy decisions, queues, and jobs have explicit scopes, TTLs, replay protection, and permission freshness rules.
- [ ] When authentication, PDP, secret providers, DBs, or vendors fail, the system never defaults to expanding privileges.
- [ ] Logs, traces, audits, and error responses never expose secrets or out-of-scope data.
- [ ] Positive/negative tests run under real workload identities covering wrong action, wrong tenant, wrong environment, and wrong secret.
- [ ] Fault injection, mixed-version rollouts, rollback paths, and break-glass mechanisms have been tested.
- [ ] Monitoring tracks privilege creep, permission changes, unused privileges, and a review/revocation process exists.
- [ ] Architectural decisions, residual risks, and pre-deploy evidence are recorded so future changes remain verifiable.

## 19. Conclusion

**Least privilege service** turns the principle of least privilege into **a verifiable architectural contract**: which service may do what, to which data/resources, on whose behalf, in which environment, and for how long. Privileges should be constrained across every layer—workload identity, API, database, network, secrets, runtime, queues, and storage—rather than solely inside a single IAM file.

Sound design never assumes internal services are inherently trustworthy, never confuses workload identity with user permissions, and never expands privileges when dependencies fail. Start from trust boundaries and security invariants, grant narrow permissions, test forbidden actions with real credentials, and revoke obsolete privileges: this reduces both attack surface and blast radius while allowing the system to evolve safely.
