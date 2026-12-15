# Recovery after outage: Restoring authorization systems without granting unauthorized access

## Learning objectives

After this lesson, learners can:

1. Distinguish **availability recovery** from **authorization decision correctness recovery**, and analyze components that may be disrupted: IdP, session store, PDP, PIP, policy registry, grant database, caches, and queues.
2. Build a recovery runbook in a safe sequence: verify sources of truth, reconcile changes during the outage, load policies/permissions, verify convergence, and only then reopen sensitive processing paths.
3. Design **fail-safe** behavior for APIs/workers when permissions cannot be checked, avoiding turning fallbacks or stale data replicas into invalid `ALLOW`s.
4. Resolve **stale permissions**, revoked tokens/sessions, stale caches, backlogged jobs, replays, version skew, and tenant boundaries once systems come back online.
5. Define recovery criteria, chaos/disaster recovery drills, and gather evidence proving both authorized users succeed and unauthorized users stay blocked.

## 1. Recovery after an outage is not merely "services are running again"

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **authentication** verifies subject identity; **authorization** decides whether the `subject` may perform an `action` on a `resource` within a `context`. An API returning HTTP `200` after an outage does not prove authorization recovered safely.

An **outage** is any period where one or more dependencies fail to meet operational requirements. Outages can be total or partial: unreachable PDP; timing-out PIP; grant database losing its leader; one region running stale policies; backlogged revocation events; or worker queues running without current memberships.

**Recovery after outage** is the process of returning the system to a servable state under defined contracts where **new authorization decisions can safely be trusted again**. In multi-tenant environments, goals include: preventing tenant A users from accessing tenant B, blocking revoked permissions, stopping privileged jobs from running for users who lost rights, and rejecting unverified policies.

| Concept | Question to answer |
|---|---|
| Availability | Do endpoints or services respond within bounds? |
| Authentication recovery | Can tokens, sessions, issuers/keys, and account status be verified? |
| Authorization recovery | Are PDP, PIP, policies, and permission facts trustworthy enough to ALLOW? |
| Consistency / freshness | Do decisions reflect updated grants, ACLs, tenants, and sessions? |
| Enforcement recovery | Do APIs, workers, queue consumers, and data writers block properly? |
| Data recovery | Is permission/revocation state fully restored without dangerous rollbacks? |
| Incident closure | Is there evidence of both availability **and** access control correctness? |

**Example:** At 10:00 an API and PDP lose connectivity to the role store. At 10:10 the PDP responds again, yet the database restored from a 09:55 backup lacks a 09:58 `tenant_admin` revocation. If the API immediately starts ALLOWing admin operations, the system **recovered uptime while failing security**.

## 2. Dependency map and common failure types

```mermaid
flowchart LR
    U["Client: token / session"] --> API["API / PEP"]
    API --> AUTHN["Identity / session status"]
    API --> PDP["Policy Decision Point"]
    PDP --> POL["Verified policy bundle / version"]
    PDP --> PIP["PIP / grants, roles, ACL"]
    PIP --> DB["Authoritative identity & grant store"]
    PDP --> RES["Resource tenant / owner / status"]
    API --> Q["Queue / outbox"]
    Q --> W["Worker / PEP"]
    W --> PDP
    API --> AUD["Audit / security events"]
    W --> AUD
    DB --> EVT["Revocation & policy change events"]
    EVT --> CACHE["Attribute / decision caches"]
    CACHE --> PDP
```

In practice, PDPs may embed inside APIs/workers or run as separate services. The diagram forces reviewers to ask: **if any edge or node fails, will enforcement points allow, deny, wait, or what?**

| Disruption type | Typical risk | Verification before reopening service |
|---|---|---|
| IdP / session store disconnected | Unknown whether sessions were locked or tokens remain valid | Verifiable auth state; handle old tokens/sessions per contract |
| PDP timeout or crash | Middleware skips authorization to keep APIs up | Sensitive endpoints never fail-open; bounded retries/backoff |
| Policy registry failure | Loading unsigned, overly stale, or runtime-incompatible bundles | Verify digest, revision, loadability, and minimum accepted version |
| Grant/ACL store leader loss | Recent revocations lost or stale replicas read | Reconcile logs/versions, authoritative sources, and actual RPO |
| Event bus / revocation stream broken | Caches keep `ALLOW` or miss revocations | Reconcile snapshots/versions, replay events accurately, inspect caches |
| Cache failure or loss | Performance drop or serving out-of-sync facts | Cache misses take safe authz paths; never infinite ALLOW |
| Regional network partition | Regions run divergent policies or grants | Define accepted revisions/epochs; isolate non-compliant replicas |
| Export worker / queue backlog | Old jobs execute after requester lost permissions | Re-authorize at execution time; check side effects and idempotency |
| DB restored from backup | Grants/roles/ACLs or revocation tombstones rolled back | Reconcile restored state before reopening privileged actions |
| Audit pipeline failure | Unable to reconstruct who accessed or altered rights | Define risk-based serving rules; persist minimal safe evidence |

Distinguish **permission-source outages** from **audit-channel outages**: impacts and remedies differ. Never equate "lost audit" with "lost entire authorization"—though for actions mandating pre-commit audits, block or use approved durable buffering if evidence cannot be persisted.

## 3. Invariants that must hold throughout recovery

1. **Default deny for unverifiable permissions:** if the system cannot reliably conclude ALLOW, never turn errors into ALLOW. For sensitive APIs, fail safely and report temporary unavailability where appropriate.
2. **Exact subject/action/resource/context:** authenticate principals and resolve resource tenants/owners server-side from trusted sources; never let clients self-assert privileges.
3. **Never resurrect revoked permissions:** old backups or stale caches must never restore revoked grants/sessions to active after recovery.
4. **Verifiable policies:** use only artifacts with accepted revisions/digests, required signatures/provenance, and matching engine/schema versions.
5. **Protected tenant boundaries:** tenant A privileges never bleed into tenant B, even on lagging read replicas.
6. **Never execute before authorization:** returning `403` after a job exported a file or mutated the DB is a failure.
7. **Retries and replays never duplicate side effects:** queues, outboxes, and workers enforce idempotency and proper transactions.
8. **Observability:** log policy/permission versions, decisions, and PEP outcomes to track recovery without leaking bearer tokens or sensitive payloads.

Invariants do not mean **every endpoint must halt completely** until every dependency recovers. Segment services by **risk tier and ability to prove authorization**. Genuinely public pages can stay up; operations like `tenant.role.assign`, `invoice.export`, or ACL edits demand stricter guarantees. Approve this segmentation upfront rather than improvising "temporary fail-open" during outages.

### Action classification when permissions cannot be verified

| Request class | Acceptable serving condition | When permission evidence is insufficient |
|---|---|---|
| Public data classified as public | Serve from verified public sources | Return only genuinely public data; never mix private caches |
| Personal / tenant data | Verified auth, tenant, and object rights | Never authorize from unverified stale tokens/caches |
| Data exports, bulk downloads, private files | Verified current privileges and export scope | Temporarily reject/`503` per contract; create zero unauthorized jobs or URLs |
| Changing roles, ACLs, owners, policies | Verified approvals/scope/SoD and live grant state | Refuse execution without complete verification |
| Enqueued background tasks | Check initiator and current rights at execution time | Pause/bounded-retry; never borrow service-account rights to bypass |

**HTTP status note:** `401` fits unauthenticated/invalid tokens or sessions; `403` fits authenticated users **genuinely denied by policy**; `503 Service Unavailable` fits authorization dependency outages. Regardless of status code, the PEP must cause zero unauthorized side effects. Never log timeouts as "user denied" and mislead investigations; log explicit reason codes like `AUTHZ_DEPENDENCY_UNAVAILABLE`.

## 4. RTO, RPO, and authorization effectivity targets

Disaster recovery plans commonly track two metrics:

- **RTO (Recovery Time Objective):** maximum target duration to restore service availability after a disruption. E.g., "15 minutes" is an illustrative target set by organizational risk tolerance.
- **RPO (Recovery Point Objective):** maximum acceptable time window of data loss during recovery. E.g., restoring from a 5-minute-old backup risks losing updates from those 5 minutes.

For authorization, **RPO for permissions and revocations** is often far stricter than analytics RPO. Revoking a privileged session or removing a tenant member is a security control; if a restore drops that event, the system re-opens revoked access.

Alongside RTO/RPO, define an **effectivity contract** for revocations and policy updates:

| Milestone | Meaning |
|---|---|
| `t_requested` | Revocation or policy change request submitted |
| `t_committed` | Authoritative source committed the change |
| `t_effective` | From this point, every enforcer must comply per contract |
| `t_recovered` | Serving points passed recovery gates and may accept requests |

If the contract allows maximum sync lag `W`, stale ALLOWs must never exceed the published bound; infrastructure recovery must not arbitrarily "reset the clock" to extend old privileges. For privileged operations, enforce sufficiently fresh reads, versioning/fencing, or pause until reconciliation completes.

### Example of RPO and revocation

```text
09:55  Grant store backup taken.
09:58  Admin revokes user-7's tenant_admin role; commit succeeds.
10:00  Grant store outage.
10:05  Restored from 09:55 backup (09:58 revocation lost).
10:06  PDP reads backup and sees tenant_admin still active.
```

**Reopening `tenant.role.assign` at 10:06 without reconciliation** risks unauthorized privilege use even though the database is healthy. You need a **trustworthy recovery source** for security mutations missing from backups—such as durable event logs, an authoritative cross-region replica with suitable guarantees, or quarantining/re-confirming unverifiable grants. Events **never persisted durably** cannot be guessed back or fixed by raising TTLs.

## 5. Phased recovery workflow

```mermaid
flowchart TD
    A["Incident: PDP/PIP/registry failure or data loss detected"] --> B["Contain and select safe degraded mode"]
    B --> C["Identify sources of truth, versions, and timelines"]
    C --> D["Restore infrastructure and permission data"]
    D --> E["Reconcile policies/grants/revocations/tenants and epochs"]
    E --> F["Load bundles, repair caches, re-sync replicas/workers"]
    F --> G["Readiness + active ALLOW/DENY tests via PEP"]
    G --> H{"Guardrails and recovery criteria met?"}
    H -->|Not yet| I["Maintain restrictions/containment, fix, and re-test"]
    I --> D
    H -->|Met| J["Gradually reopen traffic"]
    J --> K["Monitor stale ALLOWs, revisions, and side effects"]
    K --> L["Reconcile audits, post-incident review"]
```

### Phase A — Detection and containment

Identify the broken dependency: PDP, PIP/DB, token introspection, session store, policy registry, event stream, queue, or one region. Record `incident_id`, impacted tenants/actions/replicas, start timestamp, and last confirmed revision. Execute the corresponding runbook:

- Pause **privileged actions** that can no longer be verified; protect tenant-read APIs with fail-safe policies.
- Isolate or stop routing to replicas below minimum policy state.
- If revocation events stopped arriving, mark affected caches/instances **untrusted** rather than trusting old ALLOWs.
- Preserve backups, WAL/event logs, audits, and current state; avoid deleting forensic evidence.
- Notify owners/on-call and dependent teams about the active degraded-mode tier.

**Do not** flush every cache, reset versions, or restart all pods simultaneously as a knee-jerk reaction before understanding data-source and revocation dependencies. Clearing caches sometimes reduces staleness, yet when permission stores are unreachable it can trigger thundering herds and total unavailability; follow a controlled order.

### Phase B — Inventory data sources and gaps

Before reopening services, collect:

1. Last **approved** policy revision/digest and minimum enforceable version.
2. Snapshots/backups of grants, memberships, ACLs, tenant mappings, accounts/sessions, and time sources.
3. Checkpoints of backups, commit logs, outboxes, and replayable revocation events; pinpoint missing data intervals.
4. Versions currently held by every PDP/PEP/cache and replication/leader health.
5. Partially executed requests or jobs whose DB/storage state needs reconciliation.

Never treat a degraded replica as proof of "current permissions." Where critical grant records cannot be proved current, apply an approved fail-safe rule rather than guessing from stale copies.

### Phase C — Restoring authoritative state

Restore stores, keys/configs, secure connections, and integrity checks. **Reconcile post-snapshot changes** from durable logs or other authoritative sources; replay in exact version/sequence order with deduplication.

For roles, ACLs, memberships, and token/session revocations:

- Never compare row counts alone; compare **state versions and revocation tombstones**.
- Verify a revocation cannot be overwritten by a delayed older grant event.
- If using monotonic epochs/versions, restore the **authoritative epoch source** or enforce fencing so invalidated revisions are never accepted.
- If database version counters also rolled back, comparing versions against **the restored database itself** will not detect data loss. You need independently protected checkpoints or evidence-backed reconciliation.
- Before activating sensitive grants that cannot be reconciled, consider quarantining them and requiring authorized re-issuance/re-approval.

Restoring data is **necessary**, not sufficient to prove PDPs use updated rights. Next, address distribution and caches.

### Phase D — Restoring policies, caches, and enforcement points

Exact ordering varies by architecture, yet steps must guarantee **accurate data before permitting actions**:

1. Pull approved policy bundles from trusted sources; verify signatures/digests where required, schemas, and engine versions.
2. Build fresh compiled policies/indexes **bound to the same revision**; never pair old index revisions with new rules.
3. Reconcile restored grant/ACL/tenant/session revisions; confirm PIP availability and freshness.
4. Invalidate or bypass cached `ALLOW`s lacking verified provenance/versions; repopulate caches only from verified policies and permissions.
5. Sync configuration across APIs, PDPs, gateways, workers, and all replicas/regions serving impacted actions.
6. Gate readiness on **actual authorization capability**; running processes with `UP` liveness do not equal readiness for sensitive actions.
7. Run active PEP verification tests asserting both final decisions and DB/queue/storage side effects.

**Common pitfall:** restarting only the primary PDP and reopening traffic while workers restarted from local snapshots keep using stale cached roles. Recovery scope must cover **every execution point**, not just HTTP APIs.

#### Version skew during transition

Suppose policy v8 restricted exports while some replicas still run v7. If v7 can still emit unauthorized ALLOWs, pull v7 replicas out of export traffic or enforce a shared guard strong enough to prevent unintended grants.

One mechanism is publishing a **minimum accepted policy revision/epoch** from the trusted control plane. PEPs accept sensitive traffic only when holding an accepted revision and sufficiently fresh permission sources. With branched or tenant-specific revisions, never compare strings like `v7 < v8` lexicographically; enforce the system's true version/epoch ordering.

### Phase E — Verification and phased traffic reopening

Before leaving degraded mode:

- **Positive control:** users with valid roles/grants access resources in their own tenant.
- **Negative control:** unauthorized users are denied across other objects/tenants and privileged actions.
- **Revocation control:** tokens/grants/ACLs revoked pre-outage **stay denied** post-recovery.
- **Version control:** policy revisions and permission sources across all replicas/workers meet effectivity contracts.
- **Failure control:** intentionally disconnect PDP/PIP in test environments to verify zero fail-open.
- **Side-effect control:** denied requests create zero files, grants, jobs, DB changes, or signed URLs.

Reopen traffic via controlled canaries/endpoint groups while watching `ALLOW/DENY` rates, latency, active versions, and stale-decision signals. Never use **rising DENY rates** alone as an automatic rollback trigger: correctly tightening policies naturally increases valid DENYs.

### Phase F — Post-incident reconciliation

Even after recovery tests PASS:

1. Audit jobs/events processed during degraded mode by `request_id` or `job_id` and idempotency key.
2. Cross-check audits against DB mutations, exports, file URLs, and risky grant/ACL changes.
3. Identify any requests potentially served via stale caches/versions; mark missing telemetry honestly as **unverified**.
4. Restore quotas, timeouts, and queue concurrency gradually to avoid a secondary outage from retry floods.
5. Hold a post-incident review covering root cause, RPO/RTO gaps, mitigations, regression tests, and owners.

**Closing an incident** is an evidence-based decision; green health checks or rising HTTP 2xx rates alone are insufficient.

## 6. Fail-safe, fail-closed, and conditional degraded mode

**Fail-open** in authorization means skipping checks or defaulting to `ALLOW` when decisions fail—almost always creating severe vulnerabilities on sensitive actions. **Fail-closed/fail-safe** means withholding access without sufficient evidence; exact error responses and degraded availability vary by action.

| Situation | Approach to avoid | Safer approach |
|---|---|---|
| PDP timeout | `catch { return true; }` | Deny execution; map timeouts to explicit error codes/classes |
| Cache lost, PIP offline | Assume user kept prior roles | Reject/pause PIP-dependent actions; use only verified independent facts if contract permits |
| Policy not yet loaded | Allow all requests so API appears "ready" | Keep policy-dependent routes unready; retain last bundle **only if** still accepted |
| Session store fails | Trust any valid-signature JWT despite session revocations | Enforce revocation/freshness rules or refuse ALLOW when unprovable |
| Worker lacks initiator info | Execute using service-account privileges | Pause/retry, then reject if initiator rights cannot be verified |
| Audit queue fails | Drop audit obligations on sensitive operations | Use approved durable outboxes or refuse pre-commit-audited operations |

### Can last-known-good (LKG) policies be used?

**Possibly, but never unconditionally.** A signed, still-accepted policy bundle can serve as the rule layer **when the registry is temporarily down**. That differs completely from honoring cached `ALLOW` decisions without expiry checks or using pre-revocation memberships.

Minimum conditions for LKG standby use:

- Bundle passes version, digest, and scope checks and is not blocklisted for over-permissive bugs.
- Required permission/ACL/session facts **remain sufficiently fresh**, backed by proof or explicit bounded constraints.
- Policies scope accurately to tenant/resource without bypassing global denies.
- Permitted degraded-mode actions are pre-approved, with stricter rules for privileged operations.
- Explicit time caps and exit triggers exist, plus observability detecting stale decisions.

Without these conditions, never turn "last known good" into a **revocation bypass**.

### Break-glass during outages

Some organizations maintain **break-glass** workflows for emergency administrators, which is never "enable fail-open." It requires separate identities, strong authentication where feasible, minimal scope, out-of-band controls/approvals, short TTLs, auditing, and post-incident review. Never reuse regular user bearer tokens to impersonate admins or strip checks because an outage is active.

## 7. Modeling recovery with versions, epochs, and sources of truth

### The problem of restoring stale permission records

Revocations may be stored as tombstones or newer versions. Restoring a pre-revocation backup creates:

```text
authoritative state post-revoke: user-42 / role=admin / grant_version=21 / REVOKED
restored backup snapshot:        user-42 / role=admin / grant_version=20 / ACTIVE
```

Simply asking the restored backup "what is the current version?" returns `20` and yields ALLOW. Preventing **permission rollback** requires protecting state checkpoints outside the restored backup itself, such as:

- Verified durable transaction logs/replicas capturing every mutation between backup and outage.
- A control plane or metadata store holding an independently managed **authoritative minimum epoch**.
- Revocation event streams preserving sequence/offset order combined with proper snapshot replay.
- **Fencing:** instances or caches holding epochs below the accepted threshold cannot serve risky actions.
- Quarantining unverifiable grants and requiring authorized re-issuance when recovery data is incomplete.

**Never** assume every environment has one globally trustworthy counter/epoch. Across multiple tenants or permission authorities, use appropriately scoped versions and explicit reconciliation identifying which source holds authority. If logs were also lost, **acknowledge the evidence gap** and enforce restrictions instead of fabricating revocation history.

### Handling delayed, duplicate, or out-of-order events

After outages, event buses commonly replay at-least-once. Consumers must:

1. Identify events by unique ID/sequence and `tenant, subject, grant` scope.
2. Ignore or idempotently process duplicates.
3. Never let delayed `grant_version=20 ACTIVE` overwrite `grant_version=21 REVOKED`.
4. Detect sequence gaps, stop trusting caches in impacted scopes, and trigger snapshot reconciliation.
5. Verify PDP/PEP epochs and caches after replay before reopening sensitive actions.

Never apply "last-write-wins by arrival time" to critical grant changes when events can delay or reorder. **Arrival time** does not equal **authoritative commit order**.

### Tokens and sessions with valid signatures

A JWT with valid signature, issuer/audience, and `exp` can still carry stale role claims. After an outage, while session stores or revocation lookups remain unreconciled, that token alone does not prove current permissions. Coordinated mitigations:

- Short-lived access tokens limit exposure windows, yet **cannot replace** immediate revocation when contracts demand it.
- Check session/token families, denylists, or principal/grant versions.
- Enforce refresh token rotation and reuse detection where refresh tokens are used.
- Force re-authentication when session/grant validity cannot be proved for sensitive risk tiers.
- Enforce permissions at PEPs using live resource/tenant state rather than trusting JWT role claims alone.

Once the IdP recovers, test both **issuing new tokens** and **rejecting invalidated old tokens**. Testing only fresh logins misses session-resurrection bugs after backup restores.

## 8. Workers, queues, and side effects after outages

Authorization systems often drive async workflows: exporting reports, approved role changes, sharing documents, sending files. When queues pause and resume, queued tasks can carry **principal/context from minutes ago** no longer matching current permissions.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API / PEP
    participant Q as Job queue
    participant IAM as Grant / policy source
    participant W as Worker / PEP
    participant S as Storage
    U->>API: Request export invoice (tenant A)
    API->>IAM: Authorize at enqueue
    IAM-->>API: ALLOW
    API->>Q: Enqueue job (initiator, action, tenant, resource, request ID)
    Note over Q,W: Outage; job waits
    U->>IAM: Role export revoked
    Note over IAM,W: Restore & reconcile revocation
    Q->>W: Deliver queued job
    W->>IAM: Re-authorize current initiator + resource
    IAM-->>W: DENY
    W-->>Q: Final deny / no export side effect
    Note over W,S: No file or signed URL created
```

Every system must specify **authorization evaluation points** (enqueue, execute, and/or commit). For long-running sensitive operations, enqueue-time checks alone rarely suffice; re-check before generating side effects or committing. If a job receives a **time-bounded delegated authorization** instead of live checks, verify that delegation policy explicitly with strict scope, expiry, and separate revocation—never treat service accounts as blank checks.

### Queue and worker recovery checklist

- Include trustworthy `initiator_id`, action, tenant, resource ID, `request_id/job_id`, approval/scope, and issuance timestamp.
- Pair retries with **idempotency keys** or transactions preventing duplicate files/grants on redelivery.
- Re-check permissions after reloading authoritative server-side resource state, since owner/tenant/status may have changed while queued.
- Never replay cancelled or already-committed jobs; reconcile target outcomes before retrying.
- Explicitly deny jobs lacking current permissions, write audits, and generate zero download links.
- Throttle post-recovery concurrency to prevent "retry storms" from knocking down the PDP/PIP again.
- Audit old signed URLs and artifacts: do download rights post-outage still obey revocation and expiry policies?

**Note:** some actions cannot easily be undone once data leaves the boundary. When unsure whether a job already produced side effects, reconcile ledgers/outboxes/storage before retrying instead of blindly re-executing.

## 9. Designing readiness gates for sensitive actions

A useful pattern separates **liveness** ("is the process alive?") from **authorization readiness** ("are verified policies and trustworthy permission states loaded?"). Gate readiness per action class or endpoint so public pages unaffected by authorization stay reachable.

**Pseudo-TypeScript** example. `recoveryState`, `policyRepository`, `authorizeCurrent`, and other adapters are conceptual interfaces to implement, not built-in APIs:

```ts
type RecoveryState = {
  grantsReconciled: boolean;
  sessionRevocationsReconciled: boolean;
  policyRevision: string | null;
  minimumAcceptedRevision: string | null;
  affectedTenantIds: Set<string>;
};

async function exportInvoice(
  actorId: string,
  invoiceId: string,
  requestId: string
) {
  const invoice = await invoices.require(invoiceId);
  const tenantId = invoice.tenantId; // Loaded from trusted DB.

  const state: RecoveryState = await recoveryState.current();

  // Gate checks are illustrative; real checks also verify scoped freshness.
  if (!state.grantsReconciled || !state.sessionRevocationsReconciled) {
    throw new ServiceUnavailableError("AUTHZ_NOT_RECOVERED");
  }
  if (
    state.policyRevision === null ||
    state.minimumAcceptedRevision === null ||
    !policyRepository.isAcceptedRevision(
      state.policyRevision, state.minimumAcceptedRevision
    )
  ) {
    throw new ServiceUnavailableError("POLICY_NOT_READY");
  }
  if (state.affectedTenantIds.has(tenantId)) {
    throw new ServiceUnavailableError("TENANT_RECONCILIATION_PENDING");
  }

  const actor = await identities.requireCurrentPrincipal(actorId);
  const decision = await authorizeCurrent({
    subject: actor,
    action: "invoice.export",
    resource: invoice,
    context: { requestId, tenantId }
  });

  if (decision.effect !== "ALLOW") {
    if (decision.kind === "DEPENDENCY_ERROR") {
      throw new ServiceUnavailableError("AUTHZ_UNAVAILABLE");
    }
    throw new ForbiddenError();
  }

  // Long operations may require re-checks prior to commit per contract.
  return exportQueue.enqueueAuthorized({
    initiatorId: actor.id,
    invoiceId: invoice.id,
    tenantId,
    requestId
  });
}
```

**Important nuances in this example:**

1. `actorId` must come from trusted authentication, never raw request JSON; tokens/sessions must remain valid.
2. `isAcceptedRevision` **must not** merely compare version number strings; enforce true semantic version ordering against authoritative metadata.
3. This gate is an **additional** layer, never replacing action/resource/tenant authorization checks.
4. In multi-node fleets, readiness/epoch state requires consistent propagation; a stale local `grantsReconciled=true` flag can produce false ALLOWs.
5. If `recoveryState` or authorization lookups error, never pass through via default Booleans.
6. `enqueueAuthorized` still needs idempotency, auditing, and transactional guarantees; workers must also re-check permissions on execution per contract.

**Never use this snippet directly in production.** Tune recovery gates to exact RTO/RPO targets, data sensitivity, evidence rules, fencing, and real deployment topology.

## 10. Testing recovery: availability and security must both PASS

A recovery test checking only "PDP responds after restart" proves nothing about safety. Tests must start from **pre-outage state**, inject faults in authorized environments, apply permission or policy changes, recover, and probe **old tokens, old grants, multi-tenant data, and side effects**.

| ID | Scenario | PASS criteria |
|---|---|---|
| RC-01 | PDP unavailable on `invoice.export` | Zero ALLOW when undecidable; zero export jobs enqueued |
| RC-02 | PIP/role store times out while token remains unexpired | Rejects stale role caches violating freshness contracts |
| RC-03 | Policy registry down, verified acceptable bundle cached | Serves only provably authorized actions; logs revision/audit |
| RC-04 | Tampered bundle, bad digest, or engine mismatch | Corrupt bundle rejected; safe readiness maintained |
| RC-05 | Grant store backup older than admin revocation | Revoked admin grant never resurrected post-reconciliation |
| RC-06 | Revocation events dropped/duplicated/reordered | New `REVOKED` never overwritten by old `ACTIVE`; gaps detected |
| RC-07 | API A runs new policy, API B runs older permissive policy | B stops serving sensitive actions past mandatory effectivity point |
| RC-08 | `ALLOW` warmed pre-outage, revoked during outage | Post-recovery, all replicas deny under updated permissions |
| RC-09 | Tenant A user accesses tenant B resource post-DB restore | DENY/404; zero tenant B data returned |
| RC-10 | Session/user locked pre-outage, JWT `exp` still valid | Old token rejected per contract |
| RC-11 | Legitimate user reads within own tenant post-recovery | ALLOW; exact object; confirms no over-blocking of valid traffic |
| RC-12 | Export job enqueued pre-revocation, runs post-recovery | Worker re-checks per contract; creates zero files once revoked |
| RC-13 | Worker retries export completed pre-outage | Zero duplicate artifacts or unintended side effects |
| RC-14 | Audit pipeline disconnects during mandatory-audit role change | Enforces audit policy; zero lost traces or mandatory evidence |
| RC-15 | Retry burst as dependencies recover | No cascading overload; bounded concurrency and queues |
| RC-16 | DB/ACL/owner tenant changes during recovery | Decisions reflect current tenant/resource and versions |
| RC-17 | Control plane/readiness cache serves stale status | Stale replicas kept off risky action paths |
| RC-18 | Token for one tenant paired with overlapping resource ID in another | Caches and lookups never emit cross-tenant ALLOW |
| RC-19 | Export right revoked while old signed URL remains alive | Download honors revocation contract; never assume grant revocation auto-kills URLs |
| RC-20 | Fail over to standby region and fail back to primary | No policy/grant epoch regression; safe decisions both ways |

### Illustrative integration test

**Pseudo-Vitest** below: `fixture`, `authz`, `outage`, `api`, and `database` are system-provided adapters. Fixtures must deterministically control commits, backups, and replicas; never use arbitrary sleeps to guess when sync finished.

```ts
import { expect, it } from "vitest";

it("does not resurrect revoked grants when restoring an old backup", async () => {
  const { admin, tenant, resource } =
    await fixture.adminWithExportPermission();

  const oldToken = await fixture.issueAccessToken(admin);
  const before = await api.exportResource(oldToken, resource.id);
  expect(before.status).toBe(200);

  const backup = await fixture.snapshotGrantStore();

  await authz.revokeGrant({
    userId: admin.id,
    tenantId: tenant.id,
    permission: "resource.export"
  });
  await fixture.waitForRevokeCommitAndAuthoritativeEvidence();

  await outage.stopGrantStore();
  await outage.restoreGrantStoreFrom(backup);

  // Recover permission sources, replay/reconcile revocations and policy versions.
  await outage.reconcileAuthoritativeGrantHistory();
  await outage.waitForAllEnforcersReady();

  for (const replica of fixture.apiReplicas) {
    const result = await api.exportResource(
      oldToken, resource.id, { replica }
    );
    expect([401, 403, 404]).toContain(result.status);
    expect(await database.exportProduced(result.requestId)).toBe(false);
  }

  // Positive control: users holding valid grants are not falsely blocked.
  const valid = await fixture.userWithCurrentExportPermission(resource);
  const positive = await api.exportResource(valid.accessToken, resource.id);
  expect(positive.status).toBe(200);
});
```

**Reading results properly:** If policy requires active sessions and export rights were revoked, denials typically return `403`; `401` applies when tokens/sessions themselves are invalid; `404` conceals resource existence. Real tests should assert exact contract status codes rather than always accepting all three. The snippet accepts multiple codes to highlight **no ALLOW and zero side effects**; production integration suites must verify exact response/error contracts.

If `reconcileAuthoritativeGrantHistory()` lacks a trustworthy source or gaps remain unresolved, `waitForAllEnforcersReady()` **must fail** for high-risk actions. Keep restricted modes active and require explicit operator intervention rather than pretending everything recovered cleanly.

### Testing temporal ordering and race conditions

Bugs easily missed by unit tests:

- **In-flight requests:** authorization returned ALLOW pre-revocation while side effects happen after `t_effective`; specify commit-time re-checks or in-flight handling.
- **Late revocations:** replica A receives revocation events after replica B already reopened traffic; does A serve stale access past allowed windows?
- **Write-after-invalidate:** a request reads stale `ALLOW(v8)` and writes it back into cache after v8 invalidation ran. Prevent via versioning/fencing.
- **Leader failover:** new grants and revocations hit two leaders/replicas in unclear order; prevent conflicting authoritative states.
- **Clock skew:** policies using `valid_until` or `nbf` must never extend access due to skewed post-recovery clocks.
- **Non-idempotent replays:** queues redeliver identical jobs from old checkpoints, causing workers to duplicate files/grants.

In time-sensitive tests, use simulated clocks, barriers/events, or confirmed offsets; if a lag bound `W` exists, assert both **post-effectivity compliance** and monitor pre-threshold behavior per spec. Plain `sleep(1000)` assertions hide rare bugs and create flaky tests.

## 11. Game days and disaster recovery drills

A **game day** is a controlled drill in a suitable environment validating runbooks, staff, and automation before real crises strike. Never disrupt production beyond explicitly approved blast-radius limits.

A drill sequence:

1. Prepare tenants A/B, authorized and unauthorized users, old tokens, sensitive grants, and queued jobs.
2. Record policy revisions/digests, baseline ALLOW/DENY, replica list, event stream offsets, and DB/cache state.
3. Simulate PDP disconnect or PIP/grant-store leader loss.
4. Send traffic to both APIs and workers; verify **degraded mode** behaves as designed.
5. Revoke a grant/token or modify tenant/resource during the outage (via an authoritative surviving channel in the test model); log commit timestamp.
6. Restore from an older snapshot, replay/reconcile, handle races/dropped events, and enable readiness.
7. Retry requests with old tokens across every replica and old queued jobs; inspect DB/files/ACLs/tenants.
8. Ramp traffic gradually while measuring actual RTO, data loss/RPO, revision lag, error rates, and permission convergence.
9. Summarize PASS, FAIL, and INCONCLUSIVE items; create remediation tickets with owners.

**Drill exit criteria:** zero unauthorized ALLOWs past contract deadlines; valid permissions work within recovered scopes; replicas/workers run accepted policy and grant states; zero duplicate side effects from replays; and complete evidence reconstructing outcomes. If evidence is missing for any worker pool, mark **INCONCLUSIVE** rather than declaring the game day a pass.

### Sample recovery gate table

| Gate | Required evidence | If unmet |
|---|---|---|
| Policy integrity | Verified artifact digests/revisions | Keep dependent actions unready |
| Grant/session reconciliation | Backup gaps resolved or risky grants quarantined | Refuse sensitive ALLOWs from unverified data |
| PDP/PEP coverage | All relevant replicas/workers report valid versions and pass tests | Never open routes/actions on lagging instances |
| Cross-tenant safety | Negative tenant A→B tests all deny | Halt rollout; inspect policies/queries/caches |
| Revocation safety | Old tokens/grants denied on schedule | Extend containment; fix versioning/invalidation |
| Positive availability | Legitimate users succeed on reopened actions | Investigate false DENYs before full closure |
| Replay consistency | Zero duplicate mutations/exports or out-of-scope runs | Pause queues; reconcile ledgers before retry |
| Audit completeness | Request–decision–enforcement linked and gaps documented | Remediate per evidence-retention policy |

Customize gates per service. No single RTO, RPO, staleness bound, or convergence threshold fits every organization and action.

## 12. Post-recovery monitoring and discrepancy investigation

During and after recovery, maintain dashboards and alerts for:

| Signal | Meaning |
|---|---|
| `authz_dependency_available` by service/region | Confirms whether PDP/PIP/session store recovered |
| Active `policy_revision` and `grant_epoch` at PEPs | Detects stale replicas or workers |
| `reconciliation_lag` / event offset gap | Shows how far permission sources have converged |
| `stale_allow_after_effective` | Counts out-of-contract ALLOWs past revocations/policy updates |
| `authz_errors_by_reason` | Separates genuine DENY, missing facts, timeouts, and dependency outages |
| `queue_backlog` / retry rate / duplicate suppression | Tracks replay storms, duplicate jobs, and processing lag |
| `authorization_duration_ms` p50/p95/p99 | Spots latency spikes after cache misses |
| `cross_tenant_denials` and per-action audits | Surfaces anomalies without mislabeling every DENY as an attack |
| `sensitive_side_effects` | Confirms exports, grants, and policy edits were checked and recorded |

Keep metric **cardinality** bounded: never put unbounded user IDs, tokens, or resource IDs in labels; protect detailed logs/traces with access controls and retention policies. Never log bearer tokens, refresh tokens, session cookies, or customer data to debug recovery.

### Sample recovery audit event

```json
{
  "incident_id": "inc-2026-11-28-02",
  "request_id": "req-7001",
  "action": "invoice.export",
  "tenant_ref": "tenant-a",
  "policy_revision": "v9",
  "grant_epoch": 123,
  "recovery_mode": "RECONCILED",
  "decision": "DENY",
  "reason_code": "GRANT_REVOKED",
  "enforcement_result": "NO_EXPORT_CREATED"
}
```

This schema is illustrative, not mandatory. `grant_epoch` must represent a real meaningful version in your system, never a dummy number to make reports look clean. When decisions relied on caches, log the actual source and version used—**never** re-evaluate with new facts later and overwrite logs to pretend a historical ALLOW was a DENY.

## 13. Scenario exercise: recovering from a primary region outage

A SaaS stores invoices for tenants `alpha` and `beta`. APIs cache memberships/decisions, PDPs run policy v9, and CSV export workers run under a service account able to read multi-tenant data. Sessions use 20-minute JWT access tokens. Grant stores are backed up periodically. During a primary region outage:

```text
14:00  Grant store backup includes user-5's exporter role on tenant alpha.
14:02  Admin revokes user-5's exporter role (committed, audited).
14:04  Primary region lost; a secondary-region API still holds pre-revocation cached ALLOW.
14:06  Grant store restored from 14:00 backup.
14:07  Queue begins replaying an export job created prior to revocation.
14:08  Secondary API passes health checks; user-5's JWT has not expired.
```

**Prompt 1:** List at least four conditions creating false-ALLOW risks if traffic reopens immediately at 14:08.

**Prompt 2:** Design the recovery sequence and list which data/versions must be reconciled before re-enabling exports.

**Prompt 3:** How should old export jobs be handled? If a job already generated a CSV pre-outage without recording its response, should it retry immediately?

**Prompt 4:** Propose at least four tests—including one post-recovery legitimate ALLOW and one cross-tenant DENY—and specify what evidence to retain.

### Suggested answers

1. **Resurrected grant** from the 14:00 backup; **stale cached `ALLOW`** in the secondary region; **unexpired JWT role/session claims**; **worker using broad service-account rights** bypassing initiator checks; queued job replay creating unauthorized or duplicate files; uncertain policy revision/grant epoch alignment across PDPs/PEPs.
2. Isolate `invoice.export`, identify authoritative evidence for the 14:02 revocation (durable audit/logs), replay/reconcile grant stores and session state, verify policy v9 or newer accepted revisions, invalidate stale decisions or fence by epoch, verify readiness and negative tests across all APIs/workers, then gradually reopen traffic.
3. Workers must verify initiator, tenant, resource, and current rights per contract prior to exporting. If unauthorized, **create zero files**. When unsure whether side effects already completed, reconcile job ledgers, object storage, and idempotency keys before retrying rather than regenerating CSVs blindly.
4. Test `user-5` with old JWT exporting `alpha` post-revocation → rejected; user with valid `alpha` export grant → ALLOW; `alpha` user exporting `beta` invoice → DENY; API/worker losing PIP → no ALLOW; old queued job leaves zero side effects once revoked. Record `request_id`, revisions/epochs, revocation commit proof, PEP logs, DB/file/job outcomes, and per-replica states.

## 14. Checklist before declaring "recovered"

1. **Clear outage scope:** impacted dependencies, regions, tenants, sensitive actions, and enforcement points mapped.
2. **Clear RTO/RPO and revocation contracts:** service recovery and permission effectivity bounds known; backups never resurrect revoked grants.
3. **Authoritative sources reconciled:** grants, ACLs, memberships, tenants, session revocations, event/tombstone logs, and policies.
4. **Verified bundles:** revisions/digests and runtime compatibility confirmed; zero unverified policies or stale indexes active.
5. **Zero out-of-contract stale ALLOWs:** caches/replicas/workers invalidated, version-checked, or isolated properly.
6. **Safe failure policy:** unavailable PDPs/PIPs never let sensitive actions auto-ALLOW.
7. **PEPs cover all paths:** HTTP, GraphQL, jobs, queues, exports, and internal services all enforce permissions server-side.
8. **Safe replays and retries:** idempotency and completed-job detection prevent duplicate grants/files/side effects.
9. **Tested both ALLOW and DENY:** valid users succeed; unauthorized users, wrong objects/tenants, and revoked tokens are blocked.
10. **Evidence-backed readiness:** not merely liveness; all critical versions and test assertions pass approved criteria.
11. **Auditing/monitoring satisfied:** request–decision–enforcement trails correlate cleanly, with any evidence gaps documented honestly.
12. **Post-incident review scheduled/completed:** owners, runbook gaps, and time-bound remediation/re-drill plans assigned.

**Key takeaway:** Authorization recovery after an outage is not complete when processes turn "green" or HTTP `200`s return. Reopen only actions for which the system **proves active policies, current permissions, and subject–action–resource–context boundaries are enforced accurately**, without resurrecting revoked access or introducing unauthorized side effects while draining backlogged work.
