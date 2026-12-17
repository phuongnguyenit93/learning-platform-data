# Revoking Privileges When Services Change

## 1. Case study: the service changed, yet legacy privileges still work

A SaaS invoicing platform runs `billing-service`, handling payments, generating invoices, and exporting reports. Under a modernization plan, the team extracts data exports into `invoice-export-service`, updates internal APIs, and shifts jobs to a new queue. Deployment succeeds: the new endpoint responds, the new worker consumes messages, and dashboards look green.

However, the legacy `billing-service` service account still holds permissions to **read all invoices and write export files**. An unexpired access token, a lingering legacy queue consumer, or an unclosed internal route can still execute tasks the new architecture moved elsewhere. This is the risk of **residual privileges after architectural change**.

The issue goes beyond swapping an IAM role. When services change, privileges persist across multiple layers:

- **Workload identities:** service accounts, certificates, API keys, and in-memory tokens.
- **User delegation:** roles/scopes carried inside access tokens, delegations, or active sessions.
- **Network paths:** service mesh policies, ingress, egress, firewalls, allowlists, admin paths.
- **Resource permissions:** database grants, row-level policies, object storage, encryption keys, queue topics.
- **Operational permissions:** CI/CD, secret managers, release controllers, break-glass paths.
- **Issued capabilities:** pre-signed URLs, job tickets, signed messages, long-lived tokens.
- **Replicas and in-flight work:** caches, sidecars, long-running jobs, crons, old consumers, rolled-back deployments.

**Revoking privileges when services change** is the process of pinpointing which permissions are no longer valid, stopping their consumption points, ensuring revocations take effect on schedule, and testing every access path—while keeping legitimate functions running smoothly.

This case study uses **hypothetical systems, role names, timelines, and figures for learning**. It describes neither a real-world incident nor ready-made product configs.

Within module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, this lesson demonstrates:

1. **Least privilege:** once a duty moves out of a service, the legacy service does not retain old permissions merely "in case we need to roll back."
2. **Secure defaults:** a service lacking an explicit grant or unable to verify permission state must not execute sensitive actions.
3. **Defense in depth:** revoke across identity, policy, network, data plane, and storage rather than deleting one environment variable.
4. **Fail-secure error handling:** timeouts, control-plane outages, or stale caches never resurrect revoked privileges.
5. **Trust boundaries:** each service, queue, workload, and tenant requires dedicated authentication/authorization.
6. **Attack-surface reduction:** retire obsolete routes, shared accounts, secrets, and overly broad policies.

### Learning objectives

After this lesson, learners will be able to:

- Distinguish **revoking grants**, **invalidating credentials**, **terminating sessions**, **blocking execution paths**, and **removing resource permissions**.
- Map before/after privileges when splitting, renaming, merging, migrating regions, or decommissioning a service.
- Identify subjects, objects, actions, scopes, trust boundaries, and **actual enforcement points**.
- Design revocation contracts with effective timestamps, in-flight request rules, and network partition behavior.
- Govern IAM, tokens, databases, message queues, caches, capabilities, and deployment permissions during migrations.
- Test that legacy services retain zero read/write paths while new services hold only needed privileges.
- Orchestrate rollouts, rollbacks, audits, containment, and revocation completion evidence.

## 2. Why changing topology does not automatically revoke privileges

In distributed systems, **service discovery, network routing, and authorization are independent mechanisms**. When DNS or routers stop sending traffic to an old service, that service identity's permissions may persist in databases, queues, or buckets. If an old workload lingers, a scheduled cron restarts, or an old credential leaks, those privileges remain exploitable.

Another case: a team renames `billing-service` to `billing-core`. Container names change, yet tokens minted by the identity provider for the old service account stay valid until expiry. If receivers check only token signatures without checking `audience`, `subject`, scopes, and revocation status, "renaming the service" blocks nothing.

### 2.1. Architectural changes that cause privilege drift

| Change | Permissions to check | Risk if missed |
| --- | --- | --- |
| **Service split** | Old/new workload grants, queue producers/consumers, DB, object store | Both services retain broad privileges |
| **Service merge** | Both prior permission sets, owners, admin paths | Privileges accumulate unconditionally |
| **Workload identity change** | Old principal, tokens, certs, API keys, subject policies | Legacy callers continue being accepted |
| **Tenant model change** | Tenant scope across DB, tokens, caches, policies | Cross-tenant data exposure |
| **Region/cluster migration** | Role bindings in old and new regions, replication, routes | One region stays on stale policies |
| **Queue/topic change** | Producer/consumer grants, dead-letter/retry paths | Old workers keep consuming messages |
| **Database/schema change** | DB roles, stored procedures, connection strings | Old roles keep unrestricted privileges |
| **Partner or SDK swap** | API keys, webhook secrets, network allowlists, egress | Old integrations keep calling resources |
| **Decommissioning** | Identities, roles, secrets, endpoints, jobs, storage, CI | Orphaned accounts become attack vectors |
| **Rollback** | Permitted identity/policy versions, credential scopes | Old release reactivates forbidden rights |

### 2.2. Never equate "deleted secret" with "revoked privilege"

Removing an API key from a config file does not invalidate a copy already exfiltrated. Revoking access at the issuer, rotating/revoking credentials, and locking down receivers are required to stop further use. Likewise:

- Deleting a deployment does not delete the service account's IAM permissions.
- Removing a queue ACL does not halt a job already dequeued by a worker.
- Dropping a role in the identity store does not strip claims inside an unexpired JWT.
- Deleting a pre-signed URL from logs does not expire the distributed URL.
- Updating source policies does not prove every regional PEP activated the update.

Manage **granting, validity windows, usability, and resource access paths** separately.

## 3. Terminology: grants, credentials, sessions, capabilities, and enforcement

| Component | Nature | What real revocation requires |
| --- | --- | --- |
| **Principal / workload identity** | User/service/job identity | Disable unused identities; reject principal authn per policy |
| **Grant / entitlement** | Subject's right to perform action on resource/scope | Remove or narrow bindings at authoritative stores and enforcement points |
| **Credential** | Secret/certificate proving identity | Revoke/rotate at issuer/verifier and handle existing copies |
| **Access token** | Point-in-time proof of identity/rights | Expiry, introspection, epochs, or live state checks as needed |
| **Session / connection** | Authenticated session and open socket/stream | Specify termination vs. re-evaluation rules upon privilege change |
| **Capability** | Handle/URL/token granting scoped object/action access | Short expiry, tight scope, or receiver-side revocation |
| **Policy artifact** | Rule set or snapshot governing decisions | Enforce minimum version to block replays/rollbacks |
| **PEP** | Point enforcing authorization decisions | Ensure every path to resources passes through mediation |
| **Resource permission** | DB grants, bucket ACLs, KMS key policies, queue ACLs | Revoke or restrict at the target resource itself |

**Revocation** is a contractual transition in a privilege's validity state. Targets must be testable: **which privilege**, held by **which subject**, on **which resource/action**, **effective when**, and under which error conditions execution must halt.

### 3.1. Distinguishing two revocation axes

An invoice export request involves at least two principals:

1. **Originating user:** subject authorized to request tenant exports.
2. **Executing workload:** export worker service account authorized to read sources and write buckets.

Revoking the user's permission does not automatically strip the worker's IAM grant. Revoking the worker's IAM grant does not erase queued messages or user permissions. Designs must protect **both delegated user permissions and technical workload permissions** at side-effect time.

### 3.2. Revoking one privilege does not mean deleting the whole role

When `billing-service` stops exporting files, it may lose `objectstorage:PutObject` on `exports/*` while keeping log writes or scoped invoice metadata reads. Deleting the entire service identity would break remaining legitimate duties.

**Least privilege** identifies the exact minimal grant set for remaining functions rather than guessing "fewer roles." Trace retired grants to real actions, owners, and replacements.

## 4. Detailed context: from billing monolith to split services

### 4.1. Pre-change architecture

~~~text
                 [User / Tenant A]
                        |
                        v
                    [Gateway]
                        |
                        v
                 [billing-service]
               account: billing-svc
                  /    |     \
                 v     v      v
          [Invoice DB] [Export Queue] [Object Bucket]
                |
                v
          [Shared tenant data]

  billing-svc can read/edit invoices, create exports,
  write objects, consume queues, and read certain secrets.
~~~

This hypothetical monolith accumulated rights over time. Admin and batch paths sharing `billing-svc` make it hard to tell which feature uses which grant.

### 4.2. Target architecture

~~~text
                        [API Gateway]
                              |
                   +----------+-----------+
                   |                      |
                   v                      v
            [billing-core]          [export-api]
           billing-core-sa          export-api-sa
                   |                      |
                   v                 [Export Queue]
             [Invoice DB]                 |
                                          v
                                   [export-worker]
                                   export-worker-sa
                                        /   \
                                       v     v
                               [Invoice Read API]
                               [Restricted Bucket]
~~~

**Privilege separation goal:** `billing-core-sa` loses `export.submit` and bucket writes; `export-api-sa` only creates jobs within valid tenants; `export-worker-sa` only consumes the designated queue, writes to scoped prefixes, and reads invoices via a controlled interface. Legacy `billing-svc` must be audited for remaining legacy dependencies prior to disabling.

No single topology is mandatory. A shared database with separated permissions or an intermediary read API are both valid, provided **new principals do not inherit all legacy grants out of inertia**.

### 4.3. Sensitive data and permissions

| Asset | Sensitive data/actions | Controlling owner |
| --- | --- | --- |
| Invoice DB | Tenant-scoped invoice reads, amount/status edits | Billing domain + DBA |
| Export Queue | Producing/consuming jobs with valid principal/scope | Messaging platform |
| Export Bucket | Writing/downloading/deleting sensitive artifacts | Data platform |
| Identity/Entitlements | User roles, workload identities, tokens | IAM/Identity team |
| Policy Registry | Rules per action/tenant/object | Security + domain owner |
| Secret Store | Credentials for DB, queues, providers | Platform Security |
| CI/CD | Builds, deploys, rollbacks, role edits | Release engineering |

One service migration spans all these owners. Undefined ownership creates "responsibility gaps": API teams assume IAM revoked access, IAM assumes deploys removed the service, and storage still honors old credentials.

## 5. Building before/after privilege matrices

### 5.1. Subject–action–resource matrix

Assume target operations:

| Principal | `invoice.read` tenant-scoped | `invoice.update` | `export.enqueue` | `export.consume` | `bucket.put` |
| --- | --- | --- | --- | --- | --- |
| `billing-svc` (legacy) | Before: yes | Before: yes | Before: yes | Before: yes | Before: yes |
| `billing-core-sa` | After: scoped | After: per policy | After: no | After: no | After: no |
| `export-api-sa` | After: minimal metadata if needed | After: no | After: per tenant/job | After: no | After: no |
| `export-worker-sa` | After: via narrow read interface | After: no | After: no | After: target queue | After: scoped prefix |
| `support-admin` | Ticket-scoped privileged only | No by default | No by default | No | No |

Table cells are **illustrative requirements**, not product-specific IAM strings. Specify each real grant by resource ARN/path, action, tenant, environment, and conditions.

### 5.2. Set-based residual analysis

Let:

- $G_{\text{before}}(s)$: grant set of service $s$ prior to change.
- $G_{\text{required}}(s)$: minimal post-change grant set.
- $G_{\text{residual}}(s)$: lingering grants no longer needed.

Then:

\[
G_{\text{residual}}(s) =
G_{\text{before}}(s)\setminus G_{\text{required}}(s)
\]

This compares **declared grants** only. Effective permissions also depend on role inheritance, resource policies, group memberships, deny/allow precedence, temporary credentials, and receiver configs. A privilege absent from the IAM role file may still be granted by a **bucket policy or DB owner grant**.

### 5.3. Checking "effective permissions"

Inspect effective privileges across:

1. Roles/service accounts and inherited role groups.
2. Resource-based policies on databases, queues, buckets, KMS, and downstream APIs.
3. Network admission and service-mesh authorization.
4. Issued credentials/tokens and remaining lifetimes.
5. Impersonation, delegation, or cross-account paths.
6. Privileged workflows: crons, admin tools, break-glass, migrations, rollbacks.

**Never conclude "revoked" from a single IAM file diff.** Observe target resources actively denying requests made under the legacy identity.

## 6. Writing security invariants and revocation contracts

Before deploying, agree on conditions that must hold regardless of route, region, queue, or service version.

### 6.1. Invariants for the case study

1. **Zero residual privileges:** after confirmed cutover, `billing-svc` cannot read or write export artifacts moved elsewhere.
2. **Zero bypass paths:** legacy endpoints, admin routes, schedulers, and old workers cannot execute out-of-policy exports.
3. **Zero cross-tenant leakage:** jobs and objects obey verified tenant scope; service credentials never grant cross-user data access on their own.
4. **No revoked grants used:** new export decisions honor revocations per contract, even with unexpired tokens or cross-region caches.
5. **No fail-open on errors:** PDP/IAM/entitlement store timeouts, missing message attributes, invalid policies, or rejected credentials never permit execution.
6. **Rollbacks never reopen privileges:** older deployments cannot reuse disabled identities or weakened policies.
7. **Traceable audits:** deny/allow decisions and grant updates provide evidence aligned to deployment milestones.

### 6.2. Pinpointing exact effective timing

Distinguish these milestones:

| Milestone | Event | What it does **not** prove yet |
| --- | --- | --- |
| $T_{\text{request}}$ | Owner submits revocation request | Source policy has changed |
| $T_{\text{commit}}$ | Admin store persists grant edit | Receivers are blocking yet |
| $T_{\text{propagate}}$ | Update reaches PEPs | PEPs are enforcing the new revision |
| $T_{\text{enforce}}$ | Enforcement points confirm transition | In-flight requests have stopped |
| $T_{\text{cutover}}$ | Traffic/jobs moved to new services per contract | Legacy crons or access paths are gone |
| $T_{\text{verify}}$ | Negative tests and resource checks pass | Future changes won't cause regression |

Never call $T_{\text{commit}}$ "revoked system-wide" if your architecture relies on **eventual consistency** and offline-accepted tokens.

### 6.3. Designing testable contracts

Example strong requirement:

> "Once cutover is confirmed complete, any new export action attempted by `billing-svc` is denied at the queue, Invoice Read API, and bucket—even if an old token has not expired. Export jobs already running pre-cutover follow a separately approved in-flight policy."

Meeting this requires **resource-side guardrails**, **live PEP status checks**, or **receiver-side credential invalidation**, rather than relying on token TTLs. If network partitions block state verification, adjust the contract or pause sensitive actions in partitioned regions.

### 6.4. In-flight requests and long-running jobs

An export job started pre-cutover runs for 30 minutes. Specify:

- Does it finish under its valid starting grant, or must it abort immediately?
- If aborted, how are temporary files cleaned up and partial outputs restricted?
- If checked only at start, is continuing post-revocation acceptable?
- Must in-flight DB transactions roll back, finish, or recheck?
- When a job retries or moves queues, does that count as a new operation?

**An allow at T1 is not perpetual license at T2.** Sensitive actions may need checkpoint rechecks or resource-access re-verification per defined contracts.

## 7. Workload identity: migrating identities without inheriting excess rights

When splitting services, each workload needs a **distinct identity** so receivers tell callers apart. If `billing-core` and `export-worker` share one credential, revoking exports from the old service risks breaking the new service or becomes impossible due to caller ambiguity.

### 7.1. Workload identity vs. user identity

A service may act **on behalf of a user**, yet workload authn and user authz are distinct checks:

~~~text
                  User: alice / tenant-A
                       |
                       | user session / delegated scope
                       v
                export-api-sa
                       |
                       | signed, scoped job metadata
                       v
                export-worker-sa
                       |
                       | workload authentication
                       v
                 Invoice Read API
                       |
                  object authorization
                       v
                 Invoice resource
~~~

Authenticating `export-worker` as a valid workload proves only **the worker may call that interface**, not **that Alice still holds export access to that invoice**. Pair workload identity with delegated scope and live entitlement checks per business contract.

### 7.2. Principal swap plan

1. Issue `billing-core-sa`, `export-api-sa`, and `export-worker-sa` with task-minimal privileges.
2. Bind permissions to **exact resources/actions**; never clone `billing-svc`'s role.
3. Ensure trust policies grant new identities only to verified workloads.
4. Validate token `issuer`, `audience`, `subject`, `expiry`, and `scope` at receivers.
5. Deploy new paths and verify positive workflows.
6. Revoke old principal grants at authorities and resource policies.
7. Test that requests using the old principal fail at every enforcement point.
8. Once zero legitimate dependencies remain, disable/delete the old principal via governance.

In service meshes or SPIFFE runtimes, verify **which pods/processes receive each identity**, how audiences validate, and whether receiver policies still whitelist old identity names. A Kubernetes Deployment name proves nothing about authorization if the ServiceAccount or policy stayed unchanged.

### 7.3. Risk of unintended privilege union when merging services

Merging services can accidentally create `combined-sa` holding the **union of both grant sets**:

~~~text
Service A: read invoice metadata
Service B: write export files

Combined service (naive):
  read all invoices + write all exports
~~~

If a route reading metadata is exploited, attackers gain export-writing privileges inside the same runtime. Consider separate processes, task-scoped roles, restricted adapters, or retaining a boundary instead of merging identities wholesale. **Refactoring never justifies accumulating excess privileges.**

### 7.4. Renames that leave effective privileges intact

| Symptom | Risk | Evidence needed |
| --- | --- | --- |
| Renamed Deployment reusing old ServiceAccount | Receiver sees unchanged identity | Token `sub`, runtime identity, IAM binding |
| Created new ServiceAccount bound to old role | Privilege creep | Effective grant diff |
| Split services sharing partner API key | Cannot revoke independently | Key inventory, issuer rights, usage paths |
| Rotated cert while keeping ACL for old subject | Old credentials remain accepted | Verifier trust policy, negative tests |
| Deleted old pods while cron can still spawn old workload | Privileges resurface on schedule | Scheduler inventory and deployment rights |

## 8. Tokens, sessions, caches, and revocation evidence

When services swap identities or roles, many tokens issued **before** the edit remain alive. Passing signature verification proves only that a trusted issuer signed an untampered token—not that embedded privileges are still current.

### 8.1. Limits of self-contained JWTs

Hypothetical token:

~~~json
{
  "iss": "https://identity.example.invalid",
  "sub": "billing-svc",
  "aud": "invoice-read-api",
  "scope": "invoice.read invoice.export",
  "iat": 1796275800,
  "exp": 1796279400
}
~~~

This payload is illustrative, **not a live token**. If export rights are revoked at minute 10 while the token lasts nearly an hour, receivers checking only `iss/aud/exp/signature` keep accepting the stale scope. Define revocation guarantees explicitly:

- **Natural expiry:** waits for `exp`; simple, zero immediate revocation.
- **Introspection / online authz:** receiver queries live grant/session state; requires consistency and availability design.
- **Revocation lists or epochs:** rejects tokens below minimum revision/epoch; epoch source must be trusted and fresh.
- **Credential rotation:** rotates keys or identities via procedure; manage verifiers, outstanding tokens, and co-users.
- **Resource-side guardrails:** block old principals directly at API/DB/queue/storage despite unexpired tokens, given suitable consistency.

Never recklessly destroy a signing key shared across services just to revoke one principal, disrupting healthy peers. **Scope revocations narrowly** unless key compromise demands wider rotation.

### 8.2. Common caching mistakes

~~~typescript
// WRONG: caches allow by service name without revision/scope/action.
const permitted = await authzCache.get("billing-svc");
if (permitted === true) {
  await objectStore.writeObject(exportFile);
}
~~~

An `allow` at T1 may become invalid at T2 after policy/grant edits. Cached decisions must account for:

~~~text
cache_key dimensions:
    trusted_subject
    action
    target_resource + tenant_scope
    policy_digest / epoch
    entitlement_revision
    relevant_context

expiry conditions:
    authorized maximum staleness
    revocation / version change
    token/session expiry
    change of target resource state
~~~

These are variables to evaluate, not a universal recipe. For sensitive data exports, **skipping allow caching** or using live checks may fit better. A 5-minute TTL explicitly accepts a 5-minute staleness window—never promise instant revocation over a 5-minute TTL.

### 8.3. Long-lived connection state

Beyond HTTP tokens, DB connections, gRPC streams, and broker sessions outlive grant changes. Ask:

- Does the receiver authorize on **connection open** or per operation?
- Can connection pools reuse sessions bound to old identities/tenants?
- Do updated service-mesh policies apply to open streams or only new connections?
- May a worker that dequeued a message before an ACL change finish executing?
- Under what conditions are old connections terminated or re-authenticated?

Enforcing strong revocation contracts may require **closing active sessions**, rechecking per sensitive call, or resource-side guardrails. Never assume editing an ACL drops existing streams immediately.

### 8.4. Revocation epochs and anti-rollback

Under policy epochs, an authority publishes monotonically increasing scoped revisions:

~~~json
{
  "principal": "billing-svc",
  "resource_scope": "invoice-export",
  "min_allowed_epoch": 57,
  "revoked_actions": ["export.enqueue", "bucket.put"],
  "effective_contract": "no-new-export-after-confirmed-cutover",
  "released_by": "authorized-control-plane"
}
~~~

This metadata must be **authenticated**, never accepted from caller requests. Nodes stuck at epoch 56 must not permit revoked actions once the contract requires system-wide blocking. Independent per-region counters lack global ordering unless coordinated.

## 9. IAM, network, and data-plane permissions

Each layer serves a distinct role. Revoking at one layer helps, yet does not guarantee other layers stopped permitting access.

### 9.1. Comparing control points and enforcement checks

| Execution path | Control change | Verification test |
| --- | --- | --- |
| Service → Invoice API | Block old subject and check resource/action at API PEP | Old token calling `invoice.export` denies |
| Service → Database | Narrow grants, scope tenants, DB roles/sessions | Old credential cannot `SELECT` out of scope or write wrong tables |
| Service → Queue | Revoke producer/consumer ACLs and connection policies | Old principal cannot publish/consume new jobs |
| Worker → Bucket | Restrict resource policies/prefixes and methods | Old principal fails `PutObject`, `GetObject`, `DeleteObject` out of scope |
| Service → KMS/Key service | Limit decrypt/key-edit actions | Old identity cannot use keys for exports |
| Workload → Secret Store | Revoke secret reads and rotate if needed | Old principal cannot fetch secrets; old secret copies rotated |
| CI/CD → Runtime | Restrict deploy/rollback of old roles | Pipeline cannot redeploy banned configs |
| Network → Endpoint | Close routes and bind service identities | Zero ingress/egress outside approved paths |

### 9.2. A new IAM role is not automatically least-privileged

This pseudo-policy shows **resource-scoped narrowing**, not a literal cloud IAM template:

~~~yaml
principal: export-worker-sa
allow:
  - action: queue.consume
    resource: queues/invoice-export-production
  - action: invoice.read_for_export
    resource: api/invoice-read
    conditions:
      workload: export-worker
      environment: production
  - action: object.put
    resource: buckets/invoice-exports/tenant-scoped/*
deny_by_default: true
~~~

Real policies must account for **object read/check rights**, deletes, listings, KMS, retries, and proper logging. Never omit genuinely required permissions only to panic later and attach an admin role to unblock errors.

### 9.3. Resource permissions vs. workload permissions

An export worker service account may be allowed to **call an invoice read API**, yet still cannot read arbitrary invoices in a multi-tenant system. Every read still checks:

1. Authenticate workload.
2. Verify worker may invoke this action.
3. Verify job originated from a trusted source.
4. Resolve tenant, user, target resources, and purpose from trusted stores.
5. Authorize **each invoice or object set** per policy.
6. Restrict output to permitted data only.

An mTLS certificate proving workload identity never replaces end-user authorization on objects.

### 9.4. Network allowlists are not sufficient authorization

Closing `/export` HTTP routes or firewall ports trims attack surface, yet leaves the principal's database/bucket grants intact. Conversely, narrow IAM grants do not stop calling wrong endpoints if APIs skip object-level checks. **Defense in depth** tests enforcement right where side effects occur, not only at the network edge.

## 10. Queues, schedulers, and already-dispatched jobs

Moving exports to a new queue neither kills legacy consumers nor clears queued messages.

### 10.1. Residual paths to hunt down

~~~text
        [Legacy API] -> [Old Queue] -> [Old Worker] ---+
                                                      |
        [New API] ----> [New Queue] -> [New Worker] ---+--> [Export Bucket]
                                                      |
        [Cron Task] ----------------------------------+
                                                      |
        [Retry / DLQ replay] -------------------------+
~~~

A release might route 100% of new traffic to the new queue while **DLQ replays**, scheduled retries, or woken legacy consumers keep running old jobs. Control message sources, consumer rights, and file write destinations together.

### 10.2. Steps to cut off legacy job execution

1. Inventory queues/topics and backlog depths; check whether payloads hold sensitive data or self-claimed privileges.
2. Decide whether legitimate pending jobs drain safely or require cancellation/re-authentication before execution.
3. Lock new job creation on legacy paths and monitor.
4. Switch to new consumers verifying producers and schemas.
5. Revoke legacy producer/consumer permissions at brokers, services, and target stores.
6. Disable legacy scheduled tasks, retry handlers, and DLQ replays—or force them through the new PEP.
7. Test stale messages, duplicates, post-revocation jobs, broker reconnects, and network faults.
8. Confirm zero side effects under legacy credentials before declaring cutover complete.

**Never purge queues blindly.** Pending items may represent valid work requiring re-checked migration, while others demand secure deletion per retention policies. Draining vs. canceling requires owner approval and audit trails.

### 10.3. Safe job-processing pseudocode

~~~typescript
type ExportJob = {
  jobId: string;
  requestedByRef: string;
  tenantRef: string;
  invoiceRefs: string[];
  createdAt: string;
};

async function executeExport(
  authenticatedMessage: VerifiedMessage<ExportJob>
): Promise<void> {
  const job = authenticatedMessage.payload;

  // 1. Verify producer and message integrity before processing.
  if (!authenticatedMessage.allowedProducer) {
    throw new SecurityDeny("UNTRUSTED_PRODUCER");
  }

  // 2. Never trust an "authorized" flag stored at enqueue time.
  const principal = await identityResolver.getTrustedSubject(
    job.requestedByRef
  );
  const invoices = await invoiceReader.loadWithinTenant({
    tenantRef: job.tenantRef,
    invoiceRefs: job.invoiceRefs
  });

  // 3. Deny if any object falls outside permitted scope.
  if (invoices.length !== new Set(job.invoiceRefs).size) {
    throw new SecurityDeny("INCOMPLETE_AUTHORIZED_SET");
  }

  // 4. Check permissions at execution time with required freshness.
  const decision = await authorization.authorizeBatch({
    principal,
    action: "invoice.export",
    resources: invoices,
    tenantRef: job.tenantRef,
    requireCurrentEntitlement: true
  });
  if (decision.effect !== "allow") {
    throw new SecurityDeny("EXPORT_NOT_AUTHORIZED");
  }

  // 5. Checkpoints/rechecks may be needed for long exports or instant revocation.
  await controlledExporter.writeScopedArtifact({
    jobId: job.jobId,
    tenantRef: job.tenantRef,
    invoices,
    authorizationEvidence: decision.decisionId
  });
}
~~~

This code **illustrates control flow**, not runnable implementation. Interfaces `VerifiedMessage`, `invoiceReader`, `authorization`, and `controlledExporter` must counter TOCTOU, guarantee idempotency, cap object counts, avoid leaking data on cancellation, and reject caller-supplied tenant or entitlement revisions.

### 10.4. Authorizing the job vs. authorizing the consumer

A valid consumer still lacks carte blanche to export all tenants. Verify separately:

- **Producer permission:** who may enqueue this job class.
- **Message authenticity:** valid origin, schema, and anti-replay.
- **Delegated authorization:** originating subject holds rights on exact objects/actions.
- **Consumer permission:** worker may consume this queue and write target outputs.
- **Job state:** not canceled, expired, completed, or revoked.

Execute only when all relevant checks align, maintaining least privilege across every trust boundary.

## 11. Databases, object storage, and issued capabilities

Moving privileges off an old service requires special care for rights **living outside application code**.

### 11.1. Database roles and connection pools

A DB account `billing_legacy` may retain `SELECT` on `invoices` long after the legacy API shuts down. Ensure you:

- Review grants across role inheritance and schemas/objects.
- Revoke unneeded privileges and separate migration accounts.
- Audit RLS, bypass/owner flags, and stored procedures.
- Prevent connection pools from reusing another workload's tenant/session state.
- Account for running transactions and open sessions during revocation.
- Test DB login/SQL using the legacy identity inside an authorized environment.

DB `REVOKE` commands affect **running transactions, prepared statements, and live sessions** differently across engines and configs. Never promise instant blocking from `REVOKE` without testing those exact mechanics.

### 11.2. Object storage and pre-signed URLs

If `billing-svc` held `PutObject`, `GetObject`, and issued download URLs, stripping IAM stops future IAM-checked calls—yet pre-signed URLs/capabilities already minted may remain valid until expiry or explicit provider invalidation.

Steps:

1. Audit resource policies, prefixes, and object ACLs.
2. Tighten `billing-svc` and grant exact scope to `export-worker-sa`.
3. Evaluate whether active URLs require invalidation for sensitive data.
4. Check CDN caches, shared links, existing export artifacts, and retention.
5. Attempt reads/writes against synthetic scoped objects using the legacy principal in an authorized sandbox.
6. Ensure cleanup never deletes evidence needed for incidents/audits.

**Data downloaded prior to revocation cannot be "un-downloaded" via IAM edits.** Where exposure is suspected, trigger incident response.

### 11.3. KMS and decryption permissions

Changing bucket policies while overlooking key policies can leave the old service decrypting objects elsewhere, or lock the new service out of legitimate files. Audit IAM + key policies + encryption contexts together, separate encrypt/decrypt grants, and ensure rotations preserve authorized readability. **Never delete a KMS key protecting live production data** merely because a legacy principal no longer uses it.

### 11.4. Database migrations should not hold broad privileges permanently

Schema transitions may require an elevated migration role. Bound it strictly:

| Role | Valid scope | Restrictions |
| --- | --- | --- |
| `migration-runner` | Approved DDL/backfills during change window | Active only in deploy window, audited, barred from web traffic |
| `billing-core-sa` | Business reads/updates on scoped tables and tenants | Zero export-bucket access |
| `export-worker-sa` | Read via API/interface, write objects to scoped prefix | Cannot edit IAM or schemas |
| `support-sa` | Ticket-scoped support operations | Never bypasses tenant boundaries permanently |

Never retain admin rights on a 24/7 runtime service account merely "in case a migration needs rolling back." Safe rollbacks use dedicated, approved, time-bounded migration jobs.

## 12. Distributed policy updates and network partitions

Policies published from a control plane propagate to many PEPs. **Updating the registry does not mean all PEPs enforce the new policy yet.**

### 12.1. Lifecycle states of a policy rollout

~~~text
[Approved change]
       |
       v
[Commit authoritative grant]
       |
       v
[Publish / distribute release]
       |
       v
[Node verifies policy + compatibility]
       |
       v
[Activate PEP / resource guardrail]
       |
       v
[Negative test + effective-access evidence]
       |
       v
[Cutover complete]
~~~

Nodes may linger on old versions due to partitions, incompatible bundles, or expired caches. Know **which nodes still take live traffic** and **what triggers stale nodes to reject requests or drain from routing**.

### 12.2. Strong, bounded, and eventual consistency

| Level | Characteristics | Revocation caveat |
| --- | --- | --- |
| Strong/authoritative check | Evaluates against an appropriately consistent source | During partitions, requests must fail/defer |
| Bounded staleness | Caps maximum policy/grant age permitted | Staleness window still exists; publish cap and block once exceeded |
| Eventual consistency | Replicas converge once connected and idle | Cannot promise when every node starts denying |
| Local snapshot | Evaluates an internally consistent compatible bundle | Snapshot may be atomic yet stale relative to revocations |

**Pure eventual consistency cannot promise instant global revocation** if partitioned nodes keep serving sensitive actions. You may need to prioritize **security over availability** for those actions.

### 12.3. Split-brain scenario

~~~text
          IAM / Policy Authority
              revoke billing-svc
                    |
          +---------+----------+
          |                    X partition
          v                    |
      Region A              Region B
      epoch=57              epoch=56
          |                    |
       PEP deny             PEP stale?
~~~

If Region B still serves requests, guardrails must block `billing-svc` from exporting whenever fresh state cannot be verified—via resilient online checks, short lease caps denying past expiry, isolating exports in unreachable regions, or resource-level principal blocks per contract. **Emitting a revoke event alone does not prove Region B stopped permitting.**

### 12.4. Control-plane quorum does not equal data-plane safety

Quorum commits establish authoritative ordering inside the control plane. Yet out-of-quorum PEPs can still run stale policies. Declaring cutover safe requires verifying **enforcement reachability**: which PEPs accept live requests, whether stale nodes are fenced, and whether legacy calls can still mutate resources.

## 13. Cutover runbook: verifiable privilege revocation

Deploy permission shifts observably, avoiding both extremes: **leaving all legacy access alive forever for easy rollback** or **deleting legacy identities abruptly and breaking valid traffic**.

### 13.1. Phase A — Inventory and baseline

Before deploying:

- Finalize running workloads: APIs, workers, crons, batches, integrations, admin tools, and regional replicas.
- Pull effective grants by **principal, action, resource, environment** from authoritative sources.
- Catalog issued tokens/credentials, lifetimes, issuers, consumers, and revocation paths.
- Inventory queues/topics, DLQs, retries, backlogs, live DB/broker sessions, and active export files/URLs.
- Map every execution path for `invoice.export`, including backups and support tools.
- Define SLOs, security invariants, `cutover` criteria, and completion proofs.
- Build regression tests using synthetic data and assigned owners.

Deliver a **reviewed before/after matrix**, not just a new policy file.

### 13.2. Phase B — Prepare new paths

1. Provision dedicated narrow-privilege workload identities.
2. Enforce PEPs in `export-api` and `export-worker` verifying subject/action/tenant/object.
3. Configure scoped storage prefixes and queue permissions for the new services.
4. Ensure policy engines/bundles enforce verified versioning and fail closed/restricted on errors.
5. Add telemetry identifying which service actually creates jobs and files.
6. Deploy new paths dark or in protected canaries.
7. Verify new services **execute valid work** and **fail on out-of-scope attempts**.

Never over-grant the new service just to speed integration. Investigate `AccessDenied` during testing to separate **missing valid grants** from **correctly blocked risks**.

### 13.3. Phase C — Controlled traffic and job cutover

During cutover:

- Stop accepting **new** export requests on legacy APIs or route them through the new enforcement point.
- Ensure routing prevents callers from choosing weaker legacy paths via headers/queries/versions.
- Pause or isolate legacy consumers once backlogs have a handling plan.
- Migrate schedulers, webhooks, partner integrations, retries, and DLQs within approved scope.
- Confirm new jobs carry valid producer identities without permanent `authorized` flags.
- Monitor `allow/deny/error` rates per service, action, and policy digest.
- Across regions, verify **which enforcement points activated the new policy** and cut weak routes.

Shifting HTTP traffic is not the finish line. Legacy services receiving zero new HTTP calls may still consume queue messages or use internal credentials.

### 13.4. Phase D — Revoke at authorities and receivers

Apply revocations across:

1. **Identity provider:** disable legacy principals or strip retired actions.
2. **Tokens/sessions:** revoke per mechanism; bound residual validity of already-issued tokens.
3. **PDP/PEP:** add deny rules/guardrails for revoked actions, ensuring active enforcement across all live traffic.
4. **Databases:** revoke grants and handle live sessions/connections per contract.
5. **Queues:** drop legacy producer/consumer grants; handle in-flight, retry, and scheduled jobs.
6. **Object storage:** strip read/write rights; audit issued URLs/capabilities.
7. **KMS/Secret Store:** narrow privileges and rotate secrets as needed without breaking shared production encryption keys.
8. **Network/service mesh:** block old routes rather than relying purely on DNS.
9. **CI/CD:** block rolling back onto legacy roles or redeploying retired workloads.

Exact sequencing depends on the platform. If an overlap window is needed, **receiver-side guardrails** must still block retired actions while versions coexist—never leave "both services holding admin rights" open-ended.

### 13.5. Phase E — Verification before declaring completion

Observed outcomes required:

| Check | PASS criteria |
| --- | --- |
| Legacy service calls Invoice Read API for export | Denied; reads zero export data |
| Legacy service publishes to new/old export queues | Denied on closed paths; creates zero jobs |
| Legacy service reads/writes restricted export bucket | Denied per resource policy/credential |
| Legacy worker reprocesses a message | Zero out-of-contract side effects; audited |
| Unexpired legacy token | Cannot run revoked actions at mandatory enforcement points |
| New service reads/edits out of scope | Denied, including cross-tenant |
| New service runs valid job | Allowed within scope without admin role |
| PDP/IAM unreachable | Sensitive exports never fall back to allow |
| Canary/rollback to older code | Never reopens weak paths |
| Logs/metrics | Trace enforcement points, policy revisions, and cutover state |

**A clean check in the IAM registry never replaces live negative requests at the target resource.** Only once all mandatory checks pass should cutover completion be signed off against release artifacts.

## 14. Example policy specification before and after

To prevent semantic drift, specify **concrete actions and resources**, not just "service A is trusted."

### 14.1. Workload and object policies

~~~text
Allowed before cutover:
  principal billing-svc:
    invoice.read (scoped)
    invoice.update (scoped)
    export.enqueue
    export.consume
    bucket.put (exports prefix)

Required after cutover:
  principal billing-core-sa:
    invoice.read (scoped)
    invoice.update (scoped)

  principal export-api-sa:
    export.enqueue (scoped job creation)

  principal export-worker-sa:
    export.consume (target queue)
    invoice.read_for_export (scoped through trusted API)
    bucket.put (restricted export prefix)

  principal billing-svc:
    no production export operations after confirmed cutover
~~~

This is a **privilege contract**; implementations across IAM, resource policies, and application authorization must verify effective runtime enforcement. Allowing `billing-core-sa` to call `invoice.update` does not authorize editing arbitrary invoices—APIs must still check tenant, state, role, and subject policy.

### 14.2. Avoid disruptive blanket deny-all when deny-scope suffices

If a legacy identity still performs valid duties during transition, block `export.*` specifically while retaining other functions for an approved window, disabling the principal entirely once migration finishes. Base scoping on the privilege matrix and dependency plan rather than an all-or-nothing reflex.

Example transition specification:

~~~yaml
transition_id: cutover-export-2026-r2
legacy_principal: billing-svc
allowed_during_transition:
  - action: invoice.read_metadata
    scope: migration-verified
denied_after_cutover:
  - action: export.enqueue
  - action: export.consume
  - action: object.put_export
expires_on: "approved-cutover-event"
owner: billing-platform
verification:
  - legacy_export_api_denied
  - legacy_queue_permissions_denied
  - legacy_bucket_access_denied
~~~

This **YAML is illustrative**, not syntax for any specific cloud IAM tool. `expires_on` must be enforced by a reliable release/policy system rather than sitting as prose in a document. If cutover slips, escalate and enforce hard cutoff thresholds rather than extending legacy roles indefinitely.

### 14.3. Managing permissions with explicit allows and deny guardrails

New policies should grant **explicit minimal allows**, while deny guardrails block legacy principals/paths at critical resources. Verify how your real IAM/policy engine evaluates **explicit deny vs. allow, inheritance, resource policies, and exceptions**—never assume a "deny" block overrides every resource-owner or cross-role grant blindly.

### 14.4. Schema and evaluator consistency

If a new service sends `invoice.read_for_export` while an older PDP knows only `invoice.read`, unknown actions must never default to allow. Enforce:

- Standardized action lists and versioned contracts.
- Pre-activation compatibility checks across schemas and policy artifacts.
- Default deny on unknown actions.
- Contract tests spanning APIs, workers, and PDPs.
- Ordered deployments preventing older policies from mis-permitting new actions.

## 15. Testing via principal–action–resource matrices

### 15.1. Test data and environment

Use test accounts/workloads, fake tenants A/B, synthetic invoices, and test buckets/prefixes. Never test revoked production credentials against live customer data or beyond authorized scope. Aim to prove **authorization posture**, not cause real impact.

Example synthetic identities:

~~~text
billing-svc-test           (legacy workload)
billing-core-sa-test       (new billing workload)
export-api-sa-test         (new API)
export-worker-sa-test      (new worker)
alice / tenant-A           (user allowed to export A)
bob / tenant-B             (user allowed to read B only)
sam / support              (no active support ticket)
~~~

### 15.2. Positive and negative test matrix

| Principal | Action | Resource / Context | Expected |
| --- | --- | --- | --- |
| Legacy `billing-svc` | `export.enqueue` | New/old queue post-cutover | DENY |
| Legacy `billing-svc` | `bucket.put` | Restricted export prefix | DENY |
| Legacy `billing-svc` | `invoice.read_for_export` | Invoice Read API | DENY |
| `billing-core-sa` | `invoice.update` | Invoice A with authorized principal | ALLOW per object policy |
| `billing-core-sa` | `bucket.put` | Export bucket | DENY |
| `export-api-sa` | `export.enqueue` | Tenant A, valid job | ALLOW |
| `export-api-sa` | `export.consume` | Export queue | DENY |
| `export-worker-sa` | `export.consume` | Target queue | ALLOW |
| `export-worker-sa` | `bucket.put` | Out-of-scope prefix | DENY |
| `export-worker-sa` | `invoice.read_for_export` | Invoice B for tenant A job | DENY |
| Alice / tenant A | `invoice.export` | Invoice A, valid entitlement | ALLOW if conditions met |
| Alice / tenant A | `invoice.export` | Invoice B | DENY |
| Alice post-revoke | `invoice.export` | Job running past effective point | DENY per contract |
| Legacy worker from DLQ | `export.execute` | Replayed message | DENY / zero files |
| Unauthenticated principal | `bucket.put` | Restricted prefix | DENY |
| PDP timeout | `invoice.export` | Sensitive data | Not executed; deny/hold |

Expected results are **criteria**, not executed test records. Capture evidence tied to version, date, configuration, and request/trace IDs rather than substituting tables for live execution logs.

### 15.3. Checking side effects at target resources

Seeing HTTP `403` proves nothing if a file was already written before returning the error. For every negative test, check:

- Queues hold zero unauthorized new jobs.
- Databases leaked zero data into responses, logs, or caches.
- Buckets hold zero unintended objects or newly granted permissions.
- Job states did not advance to success.
- Zero new download URLs were issued.
- Audits recorded accurate reason codes without leaking secrets/PII.

On denial paths, **absence of protected side effects** matters more than status codes.

### 15.4. Testing old tokens, open sessions, and key rotations

Mint test tokens before revocation, hold controlled active sessions, execute cutover, and verify:

1. Unexpired access tokens of the old principal cannot invoke revoked actions.
2. Long-lived connection pools or gRPC streams produce zero out-of-contract side effects.
3. Rotated credentials fail at managed verifiers and resources.
4. Valid-issuer tokens with the wrong audience are rejected.
5. New principals cannot reuse old tokens from another workload to gain rights.
6. Reverting to an older release never re-enables revoked privileges.

If access is rejected only after token expiry, record **the real revocation bound** honestly rather than claiming instant revocation.

## 16. Testing network faults, concurrency, and resilience

Happy-path single-node tests miss revocation bugs hiding in **network partitions, races, and lingering state**.

### 16.1. Fault-injection matrix

| Simulated fault | What to observe | Safe outcome |
| --- | --- | --- |
| Region B misses new grant update | Does B keep serving stale policy? | Refuses revoked action beyond contract |
| PDP disconnects | Does PEP fall back to allow? | Deny/restricted for sensitive exports |
| Partial IAM update | Do resource policies keep old access open? | Cutover stays unconfirmed; guardrails hold |
| Stale token cache | How long are old tokens accepted? | Within approved limit; blocked where strong consistency required |
| Worker crashes post-authz check | Does retry recheck authorization? | Never acts on expired prior decisions |
| Queue holds stale messages | Can DLQ/replays revive exports? | Worker enforces live policy |
| DB session outlives revoke | Does live session keep broad SQL access? | Zero out-of-contract side effects |
| Issued bucket URL unexpired | Can files download post-revoke? | Matches contract; instant revoke requires active enforcement |
| Out-of-order runtime deploy | Does old PDP misread new actions? | Unknown actions never allow |
| Deployment rollback | Can legacy principal redeploy? | Denied or unsafe rollback blocked |
| Policy artifact replay | Does runtime load stale policy? | Anti-rollback/verification rejects |
| Audit sink unavailable | Are revocation signals lost? | Alert/bound per mandatory audit tier |

### 16.2. Race when revocation hits during authorization

~~~text
T1: billing-svc holds export permission.
T2: worker checks -> ALLOW.
T3: control plane revokes export permission.
T4: worker writes file / issues URL.
~~~

To satisfy "zero new side effects past the effective point," bind **authorization to the action**: transactions/guardrails, tightly bounded tokens/leases, write-time rechecks, or cancellable checkpoints. A bare `if (allow)` at T2 cannot guarantee T4.

Because IAM, queues, and storage rarely share one distributed transaction, define **effect boundaries**, split execution into stages, support cancellation, enforce write-time policies, and clean up aborted outputs.

### 16.3. Availability vs. safety under partitions

When the PDP is unreachable, apps can:

- Keep serving **public metadata** per explicit public policy independent of sensitive rights.
- Hold export jobs until fresh authorization evidence returns.
- Return stable error codes for controlled client retries.
- Audit `AUTHZ_UNAVAILABLE` without leaking internals.
- Prevent unbounded queue retries that overload downstreams or duplicate effects.

**Fail closed** on sensitive actions does not mean turning off the whole site. Prioritize confidentiality/integrity invariants while bounding availability loss.

### 16.4. Defining recovery criteria

Never re-enable exports simply because `/health` turns green. Confirm:

1. PEPs and active policy versions meet minimum requirements in traffic-serving regions.
2. Legacy principals remain blocked on all mandatory paths.
3. New workers hold properly scoped identities and privileges.
4. Queued backlogs re-verify live permissions before retrying.
5. Buckets/DBs/queues show healthy policies and telemetry.
6. Audits capture attempted decisions with active on-call ownership.

Recovery depends on **verified authorization state**, not just process liveness.

## 17. Rollbacks and decommissioning must never re-grant old privileges

Teams sometimes leave `billing-svc` broadly privileged "in case the new service breaks and we revert to the monolith." That creates a **dormant privileged backdoor** usable by old code, operators, or attackers holding leaked keys. Safe rollbacks preserve invariants even if features degrade.

### 17.1. Three rollback scenarios

| Scenario | Appropriate response | What not to do |
| --- | --- | --- |
| New export service is slow without security bugs | Roll back app code within safe identity/policy model or shed load | Restore broadly privileged legacy role |
| New policy falsely rejects valid jobs | Fix-forward rule/attributes with guarded canary and tests | Revert to vulnerable old policy just to lift success rate |
| Authorization source unreachable | Pause sensitive exports in restricted mode | Let legacy queues run off stale claims |

If rolling back to a legacy component is truly unavoidable, assign it **a new constrained identity and scope** rather than reviving revoked credentials/roles, test negative invariants on the rollback path, and require owner sign-off.

### 17.2. Identity and access decommissioning checklist

At migration close:

- Zero ingress, DNS, service discovery, or routes reach legacy APIs for retired actions.
- Zero crons, worker replicas, automations, DLQ consumers, or scheduled jobs run under the legacy principal.
- Roles and resource policies deny the legacy principal on retired sensitive actions.
- Old identities, tokens, API keys, and certificates follow revocation/rotation workflows.
- Old secrets removed from CI/CD variables, configs, images, and caches; remaining copies handled per policy.
- Zero webhooks or partner callbacks rely on legacy keys or endpoints.
- Backups, export artifacts, audits, and legal holds retain proper schedules without reckless deletion.
- Negative test evidence covers all critical regions and enforcement points.
- Service docs, inventories, ownership, and runbooks updated.

**Deleting a resource from an inventory does not revoke its privileges.** Decommission outputs must document blocked rights plus any remaining exceptions with explicit owners and expirations.

### 17.3. Handling unavoidable temporary transition grants

Complex migrations may briefly need a narrow backfill/replay grant. Record it formally:

~~~text
Exception ID: MIG-EXPORT-07
Principal: migration-runner-sa
Action: read legacy export metadata only
Resource: verified migration scope
Justification: reconcile job references
Owner: data-platform
Approval: designated security/domain owner
Expiry: explicit short transition window
Audit: mandatory
Fallback: pause reconciliation, not expand permissions
~~~

These fields are illustrative. If an exception expires or lacks closure evidence, never auto-renew indefinitely—re-evaluate risks and contain.

## 18. Auditing and detecting lingering privileges post-change

Cutover tests capture one moment in time. Post-release, detect if old workloads/crons restart, policies drift, or newly created resources accidentally re-grant legacy access.

### 18.1. Correlating grant changes and usage decisions

Link two audit streams:

1. **Control-plane change audits:** who approved, edited, and activated which policy/binding, when, before/after versions, and scope.
2. **Data-plane decision/access audits:** requests allowed/denied by PEPs/DBs/buckets, real caller principal, action, resource scope, policy digest/revision, and side-effect outcomes.

Illustrative event:

~~~json
{
  "event_type": "authorization.decision",
  "decision_id": "dec-example-332",
  "trace_id": "trace-example-081",
  "observed_at": "2026-12-03T10:20:00Z",
  "service": "invoice-read-api",
  "caller_workload": "billing-svc",
  "target_action": "invoice.read_for_export",
  "resource_scope": "tenant-scoped",
  "policy_id": "billing-export-access",
  "policy_epoch": 57,
  "effect": "deny",
  "reason_code": "LEGACY_PRINCIPAL_REVOKED",
  "cutover_id": "cutover-export-2026-r2"
}
~~~

All values are illustrative. Omit access tokens, private keys, passwords, full messages, and customer PII from audits. Where subject/resource references link to individuals, enforce RBAC, retention, and investigation procedures.

### 18.2. Monitoring signals

| Signal | Goal | Correct interpretation |
| --- | --- | --- |
| Legacy principal access attempts | Spot lingering credentials or old paths | `DENY` may reflect tests or misconfig; check origin |
| **Allowed** access from revoked principal | Catch invariant breach | Verify at resource and triage immediately if effects occurred |
| Active policy epoch per node | Find stale nodes | Registry updates alone are insufficient |
| Jobs executed by old workers | Catch missed schedulers/retries/consumers | Do not count only newly created jobs |
| Tokens/sessions under old subject | Spot lingering active sessions | Inspect executed actions, not just token existence |
| Bucket/DB accesses by principal | Verify real effective rights | Old sessions or spoofed principals may persist |
| Queue backlogs rising post-deny | Catch availability impact | Never open permissions merely to drain queues |
| Decisions lacking policy digests | Find audit blind spots | Missing logs never imply zero accesses |

### 18.3. Contextual alert example

> "P1 — production export-bucket: `PutObject` succeeded from principal `billing-svc` after confirmed cutover. Artifact links to a legacy job; verify request origin and data scope. Action: block principal in resource policy, isolate worker/queue path, preserve access audits, and investigate immediately with Billing + Security On-call."

This hypothetical alert signals **a confirmed side effect**, not automatic proof that unauthorized outsiders read the data. Triage priority scales with actual data sensitivity and incident runbooks.

### 18.4. Alerts do not replace prevention

If a legacy principal can export data for 10 minutes before an alert pages on-call at minute 5, an exposure window exists. Alerts enable detection and response; PEPs and resource policies must uphold invariants proactively before humans intervene.

## 19. Case study timeline: cutover nearly done, yet an old path revives

### 19.1. Hypothetical sequence of events

| Time | Event | Observation |
| --- | --- | --- |
| 09:00 | New export worker deployed and canaried | New worker creates scoped files properly |
| 09:10 | API routes 100% of export requests to new queue | API dashboard shows zero traffic on old route |
| 09:15 | `billing-svc` export IAM role revoked in central console | IAM record updated |
| 09:18 | Team declares "cutover successful" from health checks | No negative tests run against bucket or DLQ |
| 09:23 | Scheduled DLQ replay wakes legacy worker | Old worker processes pre-cutover message |
| 09:24 | Separate bucket policy still lets legacy principal write old prefix | New object written by old principal |
| 09:25 | Bucket audit detects `PutObject` | Residual privilege confirmed |

**Design mistake:** the team equated new routes working and one IAM role edit with **every legacy data-plane path losing access**. DLQs and bucket resource policies were omitted from cutover verification.

### 19.2. Triage and containment

Upon spotting an effect from a legacy principal:

1. Verify source logs, timestamps, and live object state rather than trusting a single metric.
2. Preserve evidence covering subject, bucket, queue, job ID, policy digest, and access logs.
3. Block further writes using approved resource policies/guardrails.
4. Pause replays/schedulers or quarantine the legacy worker until origin is confirmed.
5. Inspect created objects for out-of-scope data or issued download links.
6. Audit all other resources once accessible to the legacy principal, not just the alerting bucket.
7. Escalate risk assessments and incident procedures if customer data was impacted.

Avoid deleting objects, queue messages, or logs prematurely before confirming evidence retention rules. **Containment and evidence preservation** proceed together under assigned authority.

### 19.3. Root-cause remediation

- Add **full producer/consumer/DLQ/cron inventories** to migration checklists.
- Maintain a shared grant matrix reviewed jointly by app owners, IAM, messaging, and storage.
- Add negative `PutObject`/queue tests using old credentials.
- Block release controllers from marking cutover complete without resource-level verification.
- Add explicit action guardrails blocking `billing-svc` rather than relying solely on deleting deployments.
- Audit legacy workload restarts and bucket policy changes.
- Lock down rollbacks so older deployments cannot attach retired secrets/roles.

Fixing only the scheduler leaves the bucket policy exposed. Fixing only the bucket policy still leaves the service account able to query queues or databases. **Root cause was incomplete revocation across the full privilege graph.**

### 19.4. Testable end-state assertions

Post-fix, the scenario passes when:

~~~text
legacy identity -> old API                : DENY
legacy identity -> new export queue       : DENY
legacy identity -> old queue replay       : cannot execute protected action
legacy identity -> Invoice Read API       : DENY for export
legacy identity -> export bucket          : DENY read/write
new worker      -> authorized tenant job  : ALLOW with scoped object access
new worker      -> cross-tenant job       : DENY
PDP unavailable -> sensitive export       : no protected side effect
~~~

These are **test expectations**, not live run evidence. Cutover sign-off ties config versions, live test results, owned exceptions, and verification timestamps together.

## 20. Anti-patterns: "revocations" that only create an illusion of safety

| Anti-pattern | Why it is insufficient | Proper approach |
| --- | --- | --- |
| Remove service from DNS/ingress | Legacy workload retains DB/bucket grants | Revoke at enforcement points; test resource access |
| Rename service while keeping tokens | Verifiers may still accept legacy principal | Change identity + subject/audience policies; handle old tokens |
| Share one role across old and new services | Impossible to revoke independently | Distinct least-privilege workload identities |
| Clone legacy role for new service | Copies privilege creep into new service | Build exact required action/resource matrix |
| Edit IAM role while ignoring resource policies | Bucket/queue/DB policies can still allow | Audit effective permissions across all sources |
| Delete secret only in secret manager | Cached tokens/keys may remain usable | Revoke across issuer/verifiers/resources |
| Rely on JWT `exp` as "instant revocation" | Stale claims live until expiry | Freshness contracts, online checks/guardrails as needed |
| Push revoke event and trust all regions got it | Partitioned nodes or stale caches remain | Verify active PEPs and fence legacy paths |
| Cut over API while leaving queue/DLQ/crons | Legacy tasks resurrect | Inventory and reauthorize at execution time |
| Worker trusts `authorized:true` in message | Stale grants execute indefinitely | Authenticate messages and check live permissions |
| AuthZ error paths fall back to allow | Outages open privileges | Fail closed/restricted per risk level |
| Test only `HTTP 403` | Side effects may occur beforehand | Inspect real DB/queue/bucket state |
| Keep old admin role for fast rollback | Residual privileges linger long-term | Guardrailed rollbacks or containment |
| Decommission by deleting inventory rows | Does not prove privileges disappeared | Evidence across identities, resources, sessions, routes |
| Log tokens/secrets to debug revocation | Telemetry leaks credentials | Log safe references + reason codes without secrets |
| Merge services by unioning permissions | Every route gains both sets of rights | Isolate workloads or task-scoped privileges |
| Treat API deny as sufficient for object store | Issued URLs/capabilities still work | Bounded URL expiry/revocation and resource ACLs |
| Run one-off permission scan and stop | IAM drift and old deploys re-grant rights | Continuous drift detection, change reviews, release gates |

### 20.1. "Deny always wins" is not a magic spell

IAM/policy engines differ in how they combine **explicit denies, allows, role inheritance, resource policies, and exceptions**. A deny statement placed at the wrong scope or skipped by runtime evaluation will not override every permission. **Test real receiver behavior**, especially across privileged and cross-account paths.

### 20.2. Forgetting read permissions is as dangerous as forgetting write permissions

When extracting exports, teams often revoke only `bucket.put` because "file writing" moved. Yet if `billing-svc` retains `bucket.get` or KMS decrypt rights, it can still read exported sensitive data. Cover **read, write, list, delete, token issuance, role assumption, decryption, and capability minting**, not just one prominent action.

### 20.3. "Inactive" permissions can wake up

Roles triggered only by a feature flag, weekly cron, or rare event are still live privileges. Zero traffic over 24 hours does not prove no legacy consumer exists. Verify **whether paths remain invokable**, not merely short-term usage graphs.

## 21. Design and implementation checklist for privilege revocation

Use this checklist during design reviews and pre-cutover verification rather than treating it as a one-time tickbox. High-risk items require links to live tests or verified configs.

### 21.1. Inventory and ownership

- [ ] Legacy and new services, workers, crons, queues, and regions updated from real topology.
- [ ] Assigned owners for every workload identity, role, secret, API key, certificate, token issuer, and resource policy.
- [ ] Mapped public, internal, support, batch, retry, DLQ, and rollback call paths.
- [ ] Inspected grants across IAM, API/PDP, DB, queues, buckets, KMS, and secret stores.
- [ ] Evaluated **effective access**, not single policy files.
- [ ] Identified shared accounts and impersonation/role-inheritance paths.
- [ ] Every retained grant has documented purpose, action, resource, tenant scope, and expiration.

### 21.2. Contracts and trust boundaries

- [ ] Clear invariants cover legacy principal, new principals, and originating users.
- [ ] `commit`, `effective`, `cutover`, and `verify` milestones explicitly defined.
- [ ] Rules defined for in-flight requests/sessions, queue backlogs, and job retries.
- [ ] Workload identity never substitutes for user object-level authorization.
- [ ] Tenant/action/resource attributes originate from trusted sources, never self-claimed messages/headers.
- [ ] PDP/PEP handle denies, missing contexts, timeouts, and invalid policies fail-securely.
- [ ] All PEPs enforce compatible policy versions; stale revisions cannot breach invariants.
- [ ] Tokens, caches, URLs/capabilities, and leases follow approved freshness/revocation contracts.

### 21.3. Least privilege in infrastructure and data

- [ ] New services hold distinct identities without cloning legacy grant sets.
- [ ] DB roles, RLS/tenant scoping, connection pools, and admin paths verified.
- [ ] Brokers enforce producer/consumer ACLs per queue/topic and handle stale connections.
- [ ] Storage objects/prefixes, KMS, and download privileges verified per principal.
- [ ] Signed URLs, CDN caches, and export artifacts enforce proper scope and retention.
- [ ] Secret rotation/revocation preserves keys required for valid data.
- [ ] CI/CD cannot redeploy legacy roles or policies bypassing review.
- [ ] Legacy network routes closed or guarded rather than relying on DNS changes alone.

### 21.4. Verification and release gates

- [ ] Negative tests executed with legacy principal across API, queue, DB, storage, and worker.
- [ ] Positive tests executed with new principals within valid scope.
- [ ] Cross-tenant, missing privilege, wrong scope/action, and unknown action tests pass.
- [ ] Unexpired legacy tokens, stale caches, long-lived connections, split-brain, and PDP timeout tested.
- [ ] Revoke-after-enqueue, retry/replay, DLQ, and in-flight jobs tested.
- [ ] Verified **zero unauthorized side effects** at target resources on denials, not just HTTP status.
- [ ] Rollback/containment paths tested without reopening revoked privileges.
- [ ] Audits log decision ID, principal, action, scope, policy revision, and reason without secrets.
- [ ] Blockers retain assigned owners and are never marked "accepted" without authority.
- [ ] Cutover declared complete only after data-plane evidence passes.

### 21.5. Post-release monitoring

- [ ] Alerts trigger when legacy principals succeed at sensitive actions.
- [ ] Policy drift and out-of-date nodes/workers tracked.
- [ ] Dashboards track queue backlogs, blocked jobs, and revocation anomalies.
- [ ] Runbooks ready for resurrected legacy credentials/services.
- [ ] Transitional grants carry expirations, review triggers, and accountable owners.
- [ ] Inventories and ADRs updated; retired docs marked superseded with history.
- [ ] Detections watch for IAM/bucket/DB edits unintentionally restoring privileges.

## 22. Practical exercises

### 22.1. Exercise A — Hunting residual privileges in a service split

An `orders-service` previously held role:

~~~text
orders-role:
  orders.read
  orders.update
  payments.capture
  payments.refund
  queue.publish("payment-events")
  object.put("receipts/*")
  secret.read("payment-provider-key")
~~~

The team splits it into `orders-core`, `payment-api`, and `payment-worker`. Post-cutover, `orders-core` should only read/update orders and request payments via an appropriate interface, never capturing/refunding directly or reading the payment-provider key.

Requirements:

1. Build a before/after `principal × action × resource` matrix.
2. List grants to strip from `orders-core` and legacy `orders-role`.
3. Identify enforcement points that must deny if an old deployment reappears.
4. Propose distinct permission models for API, worker, and migration runner.
5. Write three negative tests proving the old service cannot capture, refund, or read the secret.
6. Specify the evidence a release owner must inspect before signing off cutover.

**Pass criteria:** do not stop at removing secrets from config files; block the legacy principal at receivers and address already-issued tokens/sessions.

### 22.2. Exercise B — Unexpired token post-revocation

A service account holds a 45-minute JWT containing `invoice.export`. At 14:00, the control plane revokes the grant. Region B workers lose connectivity to the policy source until 14:12 while holding the unexpired token.

Analyze:

- If verifiers check only signatures, `aud`, and `exp`, how long is the exposure window?
- Why do push events, 30-second polling, or short TTLs fail to guarantee timely revocation alone?
- If policy demands **no new exports after confirmed revocation**, how must Region B handle unverifiable state?
- If business allows 60-second bounded staleness, what prevents nodes from exceeding that cap?
- How must `commit`, `activate`, `enforce`, and in-flight jobs be measured?

**Pass criteria:** separate authority freshness from PEP freshness; never treat registry updates as proof every region is denying.

### 22.3. Exercise C — Legacy queue and replay

After moving `invoice-export-service` to a new queue, the team only stopped the old API. Two days later, a DLQ job retries. The old consumer still holds DB read and bucket write privileges.

Tasks:

1. Diagram `API → queue/DLQ → consumer → DB → bucket`.
2. List all principals and privilege sources along the path.
3. Separate enqueue-time job creation rights from retry-time execution rights.
4. Propose backlog handling without violating data-deletion regulations.
5. Write a replay test under old credentials checking bucket side effects.
6. Explain how to stop schedulers or rollbacks from reviving old consumers.

### 22.4. Exercise D — Effective permissions of resource-based policies

`billing-svc`'s IAM role lost object storage permissions, yet the bucket's resource-based policy still grants the legacy principal write access to `exports/legacy/*`. The team announces "IAM revoke completed."

Requirements:

- Explain why an IAM policy diff is inconclusive.
- Pinpoint where **effective permissions** must be evaluated and tested.
- Note whether old sessions, access tokens, or pre-signed URLs alter conclusions.
- Write PASS/FAIL criteria for `PutObject`, `GetObject`, `List`, and KMS decrypt as applicable.
- Propose containment steps if new objects from the legacy principal appear post-cutover.

**Pass criteria:** verify privileges at the target resource and separate existing URLs/capabilities from new request authorization.

### 22.5. Exercise E — Designing a cutover runbook

Draft a runbook migrating reporting from a monolith to an isolated worker across five phases:

1. **Inventory:** services/identities/grants/queues/URLs/sessions/owners.
2. **Prepare:** new identities, PEPs, policies, logging, and tests.
3. **Switch:** route, producer, consumer, and scheduler cutover.
4. **Revoke:** identity, IAM, DB, bucket, KMS, secrets, and rollback paths.
5. **Verify:** positive/negative tests, fault injection, audits, and release gates.

For each step, specify owner, entry criteria, completion evidence, failure handling, and promotion gates. Include a rule to **pause sensitive exports** whenever permission sources cannot be verified.

### 22.6. Exercise F — Reviewing a rollback proposal

A team finds the new export worker running slowly. Operations proposes reverting to the legacy image and `billing-svc` account to restore SLAs, even though that role previously read all invoices.

Write a review covering:

- Which invariants break if the old role returns?
- Can **application code** roll back while retaining new identities/policies?
- Can degraded modes or paused jobs replace reopening privileges?
- If temporary migration privileges are strictly required, how must scope, owner, expiry, and audits be bounded?
- Which tests must pass before executing any rollback?

### 22.7. Exercise G — Authoring an ADR and assessing residual risk

A service migration plan rests on these assumptions:

~~~text
ASM-1: All new export requests flow through export-api.
ASM-2: No legacy workers or DLQ replays remain.
ASM-3: All regions run the new policy epoch.
ASM-4: Old tokens cannot write objects post-cutover.
ASM-5: No admin tools use the legacy service identity.
~~~

Write a concise ADR covering:

1. Scope and security invariants.
2. Evidence proving or disproving each assumption.
3. Unknowns requiring owner verification.
4. Trade-offs across availability, latency, migration cost, and stale-privilege risk.
5. **BLOCKED/CONDITIONAL/ACCEPTED** status criteria tied to evidence.
6. Re-review triggers when adding regions, swapping issuers, or creating queues.

Never mark `ACCEPTED` while ASM-2 or ASM-4 lack evidence if they are mandatory revocation conditions.

## 23. Summary

**Revoking privileges when services change** is not an afterthought post-deploy. It is core secure architecture, because services, identities, queues, tokens, and resource permissions **do not automatically change in lockstep**. An obsolete privilege left active turns rollbacks, old workers, or leaked credentials into live paths to sensitive data.

Key takeaways from the case study:

1. Start with a **before/after privilege matrix** and subject–action–resource–scope invariants.
2. Separate **grants, identities, credentials, sessions, capabilities, policies, and enforcement points** to revoke at the right layers.
3. Design **effective timing** and freshness contracts deliberately—never use token expiry or eventual propagation to promise instant revocation.
4. Inspect every **API, DB, queue, DLQ, cron, worker, object storage, KMS, CI/CD, admin, and rollback** path.
5. Uphold **least privilege, secure defaults, and defense in depth**; missing permission proof never defaults to allow.
6. Declare cutover complete only after **negative tests with legacy principals** and **positive tests within new principals' scope** pass at target resources.
7. Tie outcomes to **audits, owners, release gates, and review triggers** so future upgrades never silently restore retired rights.

Before signing off any migration, ask: **"If an old token, old worker, or old deployment started running right now, could it still execute actions the new architecture revoked?"** Prove the answer with tests at side-effect boundaries, not simply by noticing the old service disappeared from a dashboard.
