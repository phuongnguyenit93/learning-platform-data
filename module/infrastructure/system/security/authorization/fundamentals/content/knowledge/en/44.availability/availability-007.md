# Policy distribution: available and secure distribution of authorization policies

## 1. What problem does policy distribution solve?

In a system with multiple APIs, workers, and tenants, authorization policies may be managed centrally, yet **authorization decisions are enforced in many places**. `document-api` checks document read permissions, `billing-api` checks invoice approval permissions, `export-worker` checks data export permissions, and internal services may run dedicated Policy Decision Points (PDPs) or share a centralized PDP. When the security team updates a policy, every relevant component must receive the **exact right version**, interpret its semantics identically, and enforce it within the committed timeframe.

**Policy distribution** is the process of delivering **approved policy artifacts** alongside **currently effective version metadata** from policy management to enforcing PDPs/PEPs while controlling integrity, freshness, recoverability, and drift across deployments.

For example: before 10:00, policy `documents.read@v7` allows owners to read `RESTRICTED` documents without MFA; `v8` requires MFA level 2. If `document-api` in region A runs `v8` while `export-worker` in region B still runs `v7`, the same document could be blocked on direct reads yet exported through a background job. This is both an **availability/consistency** issue and an **authorization enforcement** defect that can cause privilege bypass.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization relies on **subject + action + resource + context**. Proper policy distribution is prerequisite to evaluating RBAC, ABAC, object-level permissions, and tenant boundaries consistently on the server. Remember: **a valid authentication token/session never replaces an authorization decision**, and a PDP holding a new policy still cannot secure an endpoint if the PEP skips calling the PDP or fails to enforce `DENY`.

### Three core operational questions

1. **Right content?** Did every PDP load an uncorrupted, approved, engine-compatible artifact scoped to its service/tenant?
2. **Right effective version?** Does the PDP know which version is active for the request's environment/tenant, and does it update quickly enough on revocations?
3. **What when distribution fails?** Within what bounds can the system keep running on an older version, when must it fail closed, and who detects services running stale versions?

## 2. Architecture: control plane, data plane, and policy enforcement points

A controllable design separates the **control plane** (authoring, approving, publishing, activating policies) from the **data plane** (evaluating permissions on live requests).

```mermaid
flowchart LR
  subgraph CP[Control plane]
    A[Policy authors / reviewers] --> R[Policy registry / approval]
    R --> S[(Immutable artifact store)]
    R --> V[Activation registry + revision]
    V --> E[Change event / notification]
  end
  subgraph DP[Data plane: multiple services / regions]
    E -.-> F[Policy sync agent]
    V -->|Pull / reconcile| F
    S -->|Artifact + content hash| F
    F --> P[PDP local immutable snapshot]
    H[API / worker PEP] -->|Subject/action/resource/context| P
    P -->|ALLOW / DENY / ERROR| H
    H --> D[(Authorized data access)]
  end
```

| Component | Responsibility | What it must never do arbitrarily |
|---|---|---|
| **Policy authoring/review** | Author rules, run tests, review RBAC/ABAC, tenant, and object semantics | Edit published artifacts directly in production. |
| **Artifact store** | Store immutable definitions/bundles by ID, version, and hash | Mutate contents after publishing while keeping the same version. |
| **Activation registry** | Specify the active version per environment, service, tenant, or rollout cohort | Trust a client-requested version to decide permissions. |
| **Publisher/distributor** | Emit versioned signals, serve artifacts, and track rollout progress | Assume a published event means every PDP applied it successfully. |
| **Policy sync agent** | Fetch, verify, compile, check compatibility, stage, and activate snapshots | Activate unverified bundles or treat unauthenticated events as grants. |
| **PDP** | Evaluate active policies over verified inputs | Invent rules or default-allow when policies or dependencies are missing. |
| **PEP** | Block `DENY`/`ERROR` before acting; log policy version | Skip checks for internal requests or because the UI hid a button. |

**Policy logic** differs from **permission data**: rule version `v8` can stay unchanged while a user loses a role, a document changes owners, an ACL updates, or a tenant gets suspended. Systems must distribute or query **both entitlement/resource changes and policies** appropriately; syncing policy bundles alone will not prevent stale `ALLOW`s caused by outdated permission data.

## 3. What must be distributed and versioned

Never lump everything into one ambiguous `version` string:

| Field | Meaning | Example |
|---|---|---|
| `policy_id` | Logical identity of the policy | `documents.read` |
| `policy_version` | Immutable rule definition version | `v8` |
| `bundle_hash` | Canonical content digest of a policy bundle/dependencies | SHA-256 of released bundle |
| `activation_revision` | Monotonically increasing revision of active-version selection | `184` then `185` |
| `scope` | Target environment, service, tenant, or cohort | `production/document-api/tenant-A` |
| `policy_engine_version` | Engine/runtime version understanding the policy language | `pdp-runtime-3` |
| `entitlement_version` | Subject's role/group membership version | `user-17@42` |
| `resource_authz_version` | Resource's owner/ACL/status version | `doc-42@12` |

**Publish differs from activate:** artifact `v8` can be signed, stored, and distributed to every node without yet being used for decisions. Only when an authoritative activation record points to `v8` do matching requests switch to `v8`. Separating the two steps lets nodes pre-stage artifacts, check compatibility, and canary deliberately before changing behavior.

A **rollback** to `v7` content **should not decrement** `activation_revision` from `185` back to `183`. Instead, publish a new activation revision `186` pointing to the re-approved `v7` artifact after risk assessment. That prevents stale nodes from letting delayed events overwrite a newer activation decision.

### Artifacts must be treated as immutable

A given `policy_id + policy_version` must always map to the exact reviewed content. Hashes detect file corruption or tampering; **hashes alone do not prove provenance** if an attacker can also alter the manifest carrying the hash. Protect both manifests and download channels via signatures, trusted registries, or equivalent integrity controls.

## 4. Push, pull, and hybrid distribution

| Model | Implementation | Strengths | Weaknesses / caveats |
|---|---|---|---|
| **Push event** | Registry notifies subscribers when activation changes | Fast change detection over healthy connections | Events can drop, lag, duplicate, or arrive out of order; requires reconciliation. |
| **Periodic pull** | Nodes poll the registry for current revision on a schedule | Self-heals missed events; minimal broker coupling | Poll-interval delay; risks synchronized load spikes without jitter. |
| **Hybrid: push hint + pull reconcile** | Events signal new revisions; nodes fetch manifests/artifacts from trusted source and reconcile periodically | Balances fast detection with self-healing | Must engineer idempotency, revisions, rate limits, timeouts, and observability. |
| **Central remote PDP** | PEPs query a PDP cluster over the network per decision | Centralized logic, simpler sync inside PDP cluster | Adds network round-trips and PDP/network availability coupling; PDP replicas still sync. |
| **Embedded/local PDP** | Services evaluate loaded policies locally | Low latency, less per-request network coupling | Harder to guarantee instant global convergence; requires explicit freshness contracts. |

For multi-region architectures with strict latency goals, a common pattern is **local PDP + hybrid distribution**: events act as hints, the registry is the source of truth for active revisions, and sync agents reconcile periodically. Yet no single pattern fits all cases; admin privileges and emergency revocations may still demand online verification or halting sensitive operations.

### Why cannot you rely solely on pub/sub?

A node may be offline when the `v7 -> v8` event fires. On restart, it must fetch the **current desired state** from the registry rather than trusting the last event it remembers. Similarly, if a node sees `rev=185` and later receives `rev=184`, it must ignore the older event. With at-least-once brokers, processing the same event repeatedly must be **idempotent**, avoiding downgrades or endless recompilation.

When events are hints only, subscribers use revision/identity metadata solely to decide **whether to pull**; never trust arbitrary policy rules embedded inside unverified broker messages. Periodic polling requires jitter, retry backoff, and concurrency limits to avoid thundering herds when the registry recovers.

## 5. Consistency and availability: choosing guarantees by risk

Policy availability is not merely "is the registry up?"; it also asks **whether a request is evaluated against still-valid policies and permissions**. Three common operating modes:

| Mode | Behavior when registry/distribution is disrupted | Risk / suitable use cases |
|---|---|---|
| **Strict freshness** | PEP/PDP permits only with fresh proof of the active version; blocks if unverifiable | Privilege changes, payment approvals, sensitive exports, fast-effect revocations. |
| **Bounded stale / last-known-good** | Uses verified snapshot within an accepted max staleness window; blocks past limit | Raises availability at the cost of a bounded stale window; fits only explicitly accepted business risks. |
| **Always use cached policy** | Keeps serving last loaded bundle indefinitely when disconnected | Risks honoring revoked `ALLOW`s; unsuitable for sensitive decisions. |

**Last-known-good (LKG)** only means "last verified artifact"—**it does not mean the policy is still active or safe**. An LKG bundle can still emit `ALLOW` after a role, ACL, or policy was revoked. Never use LKG as an excuse to ignore emergency revocations.

If a system demands **immediate** or near-immediate revocation, asynchronous events, long TTLs, or long leases alone will not suffice. You need one of: **checking current versions/entitlements against a consistent store**, an acknowledgement barrier across required PEPs, or **temporarily blocking** sensitive actions until convergence is confirmed. You cannot achieve infinite offline availability and instant global revocation simultaneously.

### Freshness contracts must be quantifiable

Instead of claiming "eventual consistency is fine," specify:

- Which policy changes tolerate staleness? E.g., changing audit labels differs from revoking invoice approvals.
- Which timestamp starts the clock? **Activation commit**, event receipt, or last-node update?
- Is the target a p95/p99 propagation lag, or a hard ceiling across all relevant nodes?
- Once staleness exceeds the bound, does the PEP return `ERROR`/`503` or deny per business contract?
- What happens during a **network partition** or registry outage?

A `maxStalenessMs = 30_000` setting is a real guarantee only if the system measures proof age against managed clocks and the PEP genuinely blocks past the threshold. It does **not** guarantee 30-second revocation if some nodes lack the guard or activation commits are unsynchronized.

## 6. Safe distribution lifecycle: prepare, activate, verify

```mermaid
sequenceDiagram
  participant O as Policy operator
  participant R as Registry / control plane
  participant S as Immutable artifact store
  participant N as PDP nodes / sync agents
  participant P as PEP requests
  O->>R: Publish + approve policy v8
  R->>S: Store signed/hashed immutable bundle
  R-->>N: Desired artifact v8 (prepare notification)
  N->>S: Download bundle by ID/hash
  N->>N: Verify scope, integrity, schema, engine compatibility
  N-->>R: Prepared / rejected + node identity
  O->>R: Activate v8 for selected scope
  R->>R: Commit monotonic activation revision
  R-->>N: Revision changed (notification)
  N->>R: Pull current signed manifest
  N->>N: Atomically swap active policy snapshot
  N-->>R: Applied revision + hash + readiness
  P->>N: Authorization decision request
  N-->>P: Decision + policy revision
```

**Prepare:** distribute, verify/compile, and stage artifacts before activation so schema, signature, semantic, or compatibility failures surface early. **Activate:** the control plane atomically records the desired active revision in the registry. **Verify:** observe that PDPs actually loaded and activated the right scope and version.

Some systems require an **ack quorum/barrier** before exposing traffic to new policies; others roll out gradually by tenant/cohort. Never confuse an **atomic registry update** with **every node globally switching at the exact same instant**. When tighter atomicity is required, use coordination barriers or pause risky traffic during transitions.

### Activation is a control-plane change, not request input

Client-sent `X-Policy-Version`, `?policy=v7`, or `tenantId` parameters must never select older policies to evade stricter rules. Server-side selectors determine activation from verified environment, service, tenant, and control-plane-managed cohorts. Enforce authorization on operators creating/updating activations, and audit every publication, approval, rollout, and rollback.

## 7. Sample manifest and event

An illustrative **activation manifest** for `document-api` in `tenant-A`:

```json
{
  "environment": "production",
  "service": "document-api",
  "tenant_id": "tenant-A",
  "policy_id": "documents.read",
  "policy_version": "v8",
  "bundle_id": "authz-documents-2026-11-v8",
  "bundle_sha256": "<sha256-hex-of-canonical-bundle>",
  "activation_revision": 185,
  "min_engine_version": "3.2",
  "issued_at": "2026-11-28T10:00:00Z",
  "valid_until": "2026-11-28T10:01:00Z",
  "signing_key_id": "policy-release-key-2",
  "signature": "<signature-over-canonical-manifest>"
}
```

This is **sample data**; hashes and signatures are placeholders. Real implementations must specify canonical serialization for signing, allowed signature algorithms, trusted key distribution, key rotation, and validity bounds. `valid_until` acts as an **expiration on activation evidence**—not proof that no emergency override happened before expiry. Actual freshness guarantees depend on the chosen consistency model.

A *push-hint / pull-truth* event should be small and never carry self-asserted policies:

```json
{
  "type": "PolicyActivationChanged",
  "event_id": "evt-5204",
  "scope": {
    "environment": "production",
    "service": "document-api",
    "tenant_id": "tenant-A"
  },
  "activation_revision": 185,
  "occurred_at": "2026-11-28T10:00:00Z"
}
```

Subscribers receiving the event merely learn state may have changed, then **fetch the latest manifest from the trusted registry**. With hundreds of thousands of tenants, design narrow scopes/subscriptions so one small tenant edit does not trigger sync storms across every PDP.

## 8. TypeScript example: verifying versions, staging, then swapping

The snippet below depicts a **sync agent** triggered by events or periodic reconciliation. Interfaces like `registry`, `artifacts`, `trustedVerifier`, and `compiler` are intentionally abstract; the aim is clarifying security invariants, **not providing a drop-in production library**.

```ts
type Scope = { environment: string; service: string; tenantId: string };

type Manifest = {
  scope: Scope;
  policyId: string;
  policyVersion: string;
  bundleSha256: string;
  activationRevision: number;
  validUntilEpochMs: number;
  signature: string;
};

type CompiledPolicy = {
  evaluate(input: AuthzInput): "ALLOW" | "DENY" | "ERROR";
};

type ActiveSnapshot = {
  scopeKey: string;
  revision: number;
  version: string;
  hash: string;
  validUntilEpochMs: number;
  engine: CompiledPolicy;
};

function scopeKey(scope: Scope): string {
  return `${scope.environment}/${scope.service}/${scope.tenantId}`;
}

// Single process: updates snapshot reference atomically by assignment.
// Multi-process/thread or shared state requires appropriate synchronization.
const activeByScope = new Map<string, ActiveSnapshot>();

async function reconcileScope(scope: Scope): Promise<void> {
  const key = scopeKey(scope);

  // Fetch from trusted configured registry, never a client-provided URL.
  const signed = await registry.getCurrentSignedManifest(scope);
  const manifest: Manifest = await trustedVerifier.verifyManifest(signed);

  if (scopeKey(manifest.scope) !== key) {
    throw new Error("Manifest scope mismatch");
  }
  if (!Number.isSafeInteger(manifest.activationRevision) ||
      manifest.activationRevision < 0) {
    throw new Error("Invalid activation revision");
  }

  const current = activeByScope.get(key);
  if (current && manifest.activationRevision < current.revision) {
    return; // Discard stale or out-of-order data.
  }
  if (current && manifest.activationRevision === current.revision) {
    if (current.hash !== manifest.bundleSha256 ||
        current.version !== manifest.policyVersion) {
      throw new Error("Same revision refers to different artifact");
    }
    // Same revision may carry refreshed verified lease evidence;
    // lease renewal logic must be separated and policy-checked.
    return;
  }

  if (Date.now() >= manifest.validUntilEpochMs) {
    throw new Error("Expired activation evidence");
  }

  // Downloaded artifact must match the hash inside the verified manifest.
  const bytes: Uint8Array = await artifacts.downloadByHash(
    manifest.bundleSha256
  );
  await trustedVerifier.verifyArtifactHash(bytes, manifest.bundleSha256);

  // Compiler verifies schema, rule bounds, compatibility, and policy semantics.
  const engine: CompiledPolicy = await compiler.compileVerifiedBundle({
    bytes,
    expectedPolicyId: manifest.policyId,
    expectedVersion: manifest.policyVersion
  });

  const staged: ActiveSnapshot = Object.freeze({
    scopeKey: key,
    revision: manifest.activationRevision,
    version: manifest.policyVersion,
    hash: manifest.bundleSha256,
    validUntilEpochMs: manifest.validUntilEpochMs,
    engine
  });

  // Re-read desired revision right before swapping to avoid activating
  // a version superseded during slow download/compilation.
  // Registry returns a signed manifest; verify just like the initial fetch.
  const latest = await trustedVerifier.verifyManifest(
    await registry.getCurrentSignedManifest(scope)
  );
  if (scopeKey(latest.scope) !== key ||
      latest.activationRevision !== staged.revision ||
      latest.bundleSha256 !== staged.hash) {
    throw new Error("Activation changed during staging; retry reconcile");
  }

  // Concurrent reconciliations for the same scope must serialize/CAS.
  await perScopeLock.withLock(key, async () => {
    const nowActive = activeByScope.get(key);
    if (nowActive && nowActive.revision >= staged.revision) return;
    activeByScope.set(key, staged); // Swap whole snapshot atomically, never half a bundle.
  });

  await distributionAudit.recordApplied({
    scope: key,
    revision: staged.revision,
    version: staged.version,
    bundleHash: staged.hash
  });
}
```

Core takeaways: events are **hints** only; manifests come from the registry and pass signature/scope/revision checks; artifacts match hashes and compile before swap; snapshots swap **atomically**; stale/duplicate items are discarded; services audit what actually applied. Re-reading the desired revision narrows one race window, yet **cannot guarantee the registry did not change right after that read**. Stronger guarantees require leases/epochs, subscriber barriers, or request-path freshness verification.

**Important skeleton limitations:** `Map` lives inside one process; it does not synchronize across replicas, persist anti-rollback state across restarts, protect signing keys, bound clock skew, renew leases, cap concurrency, handle retry/backoff, or manage canary variants. Implement and test `perScopeLock`, `trustedVerifier`, and `compiler` separately. On process restarts, fetch durable high-watermarks or desired state from a trusted source before marking readiness; never load a stale disk snapshot solely because its signature is valid.

### Request path must consume snapshots under freshness contracts

```ts
async function authorizeDocumentRead(
  scope: Scope,
  input: AuthzInput,
  requireStrictFreshness: boolean
): Promise<"ALLOW" | "DENY" | "ERROR"> {
  const snapshot = activeByScope.get(scopeKey(scope));
  if (!snapshot) return "ERROR"; // PEP fails closed

  // Valid-until bounds local activation evidence safety.
  if (Date.now() >= snapshot.validUntilEpochMs) return "ERROR";

  if (requireStrictFreshness) {
    // Trusted service must prove current desired revision,
    // never merely read a potentially stale local revision cache.
    try {
      const currentRevision = await activationFreshnessGuard
        .getCurrentTrustedRevision(scope);
      if (currentRevision !== snapshot.revision) return "ERROR";
    } catch {
      return "ERROR";
    }
  }

  try {
    return snapshot.engine.evaluate(input);
  } catch {
    return "ERROR";
  }
}
```

The PEP must block both `DENY` and `ERROR`, **never** treating `ERROR` as `ALLOW`. `activationFreshnessGuard` satisfies strict freshness only if backed by a sufficiently consistent authority; a replica cache lacking freshness guarantees does **not** establish a strict guarantee. Even with the right policy active, subject memberships, resource owners, ACLs, tenants, and contexts must also be fresh—handled by *authorization data freshness* alongside policy distribution.

## 9. Canary rollouts, multi-region, and controlled rollbacks

A policy deployment can impact dozens of services and thousands of tenants. Structure rollouts in stages:

1. **Static validation and unit tests:** check policy syntax, input schemas, RBAC/ABAC/object/tenant rules, and default deny; diff decision matrices before vs. after.
2. **Publish immutable artifact:** store bundle and hash; record provenance, reviewers, approvals, and engine compatibility.
3. **Prepare on target nodes:** download/verify/compile, mark `PREPARED`, and catch missing dependencies before activation.
4. **Shadow evaluation (where appropriate):** evaluate candidate policies in parallel **without using shadow results to grant access**; inspect `ALLOW -> DENY` and `DENY -> ALLOW` deltas.
5. **Small canary scope:** activate for server-selected tenants/cohorts/services; record policy/activation revisions in decision logs.
6. **Monitor and expand:** track node coverage, propagation lag, verify/compile errors, unexpected `DENY` spikes, PDP latency, and business impact.
7. **Complete / roll back:** expand only once criteria and applied acknowledgements pass; roll back via a **new** fully audited activation revision.

**Random per-request canarying** can expose multi-step workflows to inconsistent policies mid-flow. Prefer stable server-assigned cohorts per tenant or transaction, and define behavior when requests cross services or regions. Never let clients pick cohorts or versions to bypass rules.

Rollbacks are **not safe by default**. If `v8` patched a flaw in `v7`, rolling back to `v7` re-opens overly broad permissions. Pushing a `v9` hotfix or pausing sensitive actions may be safer than rolling back. Protect rollback permissions and audit reasons/approvals just as strictly as activations.

## 10. Distribution failures and expected behavior

| Failure | Risk | Control / expected behavior |
|---|---|---|
| Broker drops events | Nodes miss new revisions | Periodic pull reconciliation, startup sync, version-lag metrics. |
| Delayed or duplicate events | Overwriting newer versions or endless recompilation | Monotonic `activation_revision`, idempotent handling, version/hash checks. |
| Node offline during policy revocation | Node keeps emitting `ALLOW` under stale policy | Freshness guards, risk-bounded staleness, block sensitive paths without current-rev proof. |
| Registry temporarily unavailable | Nodes cannot fetch desired state | Retry/backoff, health/readiness, fail closed for strict-freshness actions. |
| Tampered or truncated artifact | Engine runs unintended rules or fails parsing | Verify manifest signature, content hash, schema, and compile before swap. |
| Runtime-incompatible artifact | PDP fails evaluation or diverges semantically | Engine compatibility gate; reject activation on node, never fall back to allow. |
| Instances switch versions unevenly | Identical requests diverge across regions | Ack coverage, stable cohorts, routing/barriers, or pause sensitive actions until convergence. |
| Rollback event carries lower revision | Nodes miss rollback or treat it as a downgrade | Roll back by issuing a new monotonic revision pointing to a vetted artifact. |
| Decision cache holds stale `ALLOW` | Ignores policy/role/ACL updates | Version-aware cache keys, invalidation, and execution-time re-evaluation. |
| Entitlement store partitioned | PDP holds new policy with stale permission data | Track permission-data freshness independently, check live versions, or fail closed. |
| Attacker spoofs policy event | Forces PDPs to load permissive rules | Treat events as hints only; pull signed/verified manifests from trusted registry; lock down control plane authn/authz. |
| Clock skew expires leases wrongly | False rejections or accepting stale bundles | Managed time sources, bounded skew, lease semantics, and boundary tests. |

### Cold starts and cross-region failover

Newly booted nodes **should not serve sensitive authorization** until they fetch desired activation state and verify artifacts. During a primary region outage, standby regions need valid artifacts and manifests, yet **must never assume** their latest local copy remains valid if a revocation could have occurred just before failure. Failovers require explicit consistency contracts and routing to up-to-date PDPs, or blocking unverifiable operations.

## 11. Caching and authorization data outside policy bundles

Even if `documents.read@v8` is distributed everywhere, a subject loses `viewer` at 10:05; if decision caches hold `ALLOW` from 10:03, access is breached. Manage two **separate yet coordinated** dependency classes:

- **Logic dependencies:** policy/bundle version, activation revision, combining algorithm, and engine version.
- **Data dependencies:** subject entitlement version, resource owner/ACL/status version, tenant membership, MFA/session context, and attribute freshness.

A cache key can include:

```text
authz:{service}:{tenant}:{policy_id}:{policy_version}:{activation_revision}:
     {subject_id}:{entitlement_version}:{action}:{resource_id}:
     {resource_authz_version}:{context_fingerprint}
```

This key is a **conceptual pattern**; all versions inside it must come from sufficiently fresh trusted sources. If the version numbers themselves are read from stale caches, changing key formats will not stop bugs. On new policy releases, pre-warming compiled bundles reduces latency spikes, whereas bulk-warming `ALLOW` decisions without verified entitlements is unsafe.

For **search, list, and export**, every data path must enforce identical per-object semantics or a provably equivalent query pushdown. Never turn one `ALLOW` on a single document into access for a whole folder or tenant, and never substitute a worker service's `admin` role for the user it acts on behalf of.

## 12. Observability, auditing, and policy distribution SLOs

Knowing the control plane logged "publish succeeded" **is not enough**. Operations must see which version each node actually applies, for which scope, and how requests behave.

| Metric / signal | How to use it |
|---|---|
| `policy_activation_revision_desired` | Target revision from registry for each managed scope. |
| `policy_activation_revision_applied` | Revision actually running on each node; never derive from received events. |
| `policy_distribution_lag_seconds` | Time from activation commit until nodes apply it; track p95/p99 and max. |
| `policy_distribution_ack_coverage` | Share of eligible nodes in scope acknowledging desired revision. |
| `policy_bundle_verify_failures_total` | Signature/hash/scope/schema/compatibility errors; trigger alerts. |
| `policy_reconcile_errors_total` | Pull/compile/registry errors or prolonged retries. |
| `policy_snapshot_age_seconds` | Age of activation/snapshot evidence on the request path. |
| `policy_evaluation_error_total` | PDP returning `ERROR` or PEP failing closed when unable to verify. |
| `authz_decision_allow_deny_rate` | Spots decision shifts post-rollout; analyze alongside traffic mix. |
| `policy_shadow_diff_rate` | Divergence rate between candidate and active policies during shadow runs. |

Labeling metrics by service, region, environment, policy family, or rollout cohort is helpful; avoid high-cardinality labels like `subject_id`, `resource_id`, or thousands of raw tenant IDs. Keep detailed tenant/scope records in access-controlled audit logs with controlled retention and minimal sensitive fields.

### Auditing two distinct event streams

1. **Management/distribution audit:** who authored, approved, published, activated, or rolled back; artifact/hash, before/after revisions, scope, timestamps, rationale, node acknowledgements, and deployment errors.
2. **Authorization decision audit:** request/trace ID, subject, action, resource, tenant, effect/reason, `policy_version`, `activation_revision`, PEP/PDP point, and permission-data revisions where relevant.

Example credential-free event:

```json
{
  "event_type": "POLICY_SNAPSHOT_APPLIED",
  "occurred_at": "2026-11-28T10:00:04Z",
  "service": "document-api",
  "region": "region-2",
  "scope": "production/document-api/tenant-A",
  "policy_id": "documents.read",
  "policy_version": "v8",
  "activation_revision": 185,
  "result": "APPLIED"
}
```

Never log raw access tokens, signing private keys, sensitive full policy inputs, or document contents. Audit evidence must answer "which node enforced which version," and the log-viewing API itself must enforce proper tenant/role authorization.

## 13. Testing distribution and fault tolerance

Pair **policy unit tests** with **distribution integration/chaos tests**, because a bug-free evaluator means little if nodes run the wrong version. Tests should assert **actual decisions and data-plane state**, not merely event-callback firing.

| Test case | Outcome to verify |
|---|---|
| Publish `v8` without activating | Nodes may stage `v8`; production requests continue using active version. |
| Activate `v8` for tenant A while B stays on `v7` | Exact scope selection; zero cross-tenant permission/decision/cache bleed. |
| `rev=185` event delivered twice | Idempotent; no endless recompile/swap, unchanged results. |
| `rev=184` arrives after `rev=185` | Stale event ignored; snapshot never downgrades. |
| Dropped event or offline node reconnects | Periodic reconcile / startup sync converges to desired revision. |
| Manifest has bad signature or scope | Artifact rejected; never emits `ALLOW` from untrusted rules. |
| Corrupt artifact hash or compile failure | Never swaps half-loaded policies; errors/metrics recorded. |
| One regional PDP lags on old version | Readiness/routing/barriers or freshness guards uphold committed policy. |
| Registry down under strict freshness | PEP fails closed; sensitive actions blocked. |
| Bounded-staleness window expires | Stops emitting `ALLOW` from expired LKG snapshot. |
| Roll back `v8 -> v7` via new revision | Nodes accept monotonic new revision; reason audited and over-permission risk tested. |
| Role/ACL/owner revoked without policy bundle change | Stale cached `ALLOW`s rejected; entitlement/resource freshness enforced. |
| Concurrent policy and resource updates | Zero TOCTOU leaks; PEP/repository uphold consistency contract. |
| Old engine lacks support for new policy | Rejects preparation/activation; never relaxes or ignores unknown rules. |
| User tampers with `X-Policy-Version` or tenant ID | Server ignores client-selected version/tenant. |
| Worker/job/export running across activation change | Applies defined version pinning or revalidation; zero bypasses. |

Run these in test harnesses controlling **network delay, event ordering, clocks, registry availability, and deployment topology**. Compare outputs against a policy reference oracle across `ALLOW`/`DENY`, RBAC, ABAC, object-level, tenant, and default-deny cases. For immediate-block requirements, include **emergency revocation** tests proving stale nodes cannot complete forbidden operations.

### Hands-on scenario: when one region misses the latest version

A system runs `region-A` and `region-B`, both on `documents.read@v5`. At 14:00, security activates `v6` to **forbid viewers from reading `RESTRICTED` documents without MFA**. Region A applies `rev=206` immediately; region B loses registry connectivity and remains on `rev=205`. At 14:01, a user lacking MFA tries reading a restricted document through region B.

**Questions:** (1) If `region-B` returns `ALLOW` using `v5`, what is the risk? (2) Which controls prevent violating revocation commitments? (3) Once connectivity returns, what must the node do if it receives `rev=204` then `rev=206`?

**Suggested solution:** If `v6` requires immediate effect, region B allowing via `v5` is a **security failure**—the enforcement path breached its freshness contract even though `v5` was previously valid. To prevent this, require trusted live revision checks, block sensitive operations when freshness cannot be proved, or enforce activation barriers/routing to updated regions. If the product intentionally accepts bounded staleness for low-risk operations, document the bound explicitly and never promise immediate revocation. Upon reconnection, the node pulls the current desired manifest, verifies and loads the new snapshot, ignores `rev=204`, and applies `rev=206` if it is the valid desired revision for that scope/hash with nothing newer. Audits must record exactly when each node switched versions.

## 14. Pre-production checklist for policy distribution

1. **Authoritative control plane:** immutable policy artifacts, trusted manifests/hashes/signatures, and registry-managed activation revisions per environment/service/tenant.
2. **Separate publish and activate:** stage and verify/compile before switching active pointers; restrict activation/rollback to authorized operators.
3. **Self-healing distribution:** events as hints, periodic pull reconciliation, startup sync, retry/backoff, handling dropped/delayed/duplicate events, and monotonic revisions.
4. **Atomic snapshot swaps:** never run half-new/half-old bundles; check engine compatibility and scope before swapping.
5. **Risk-aligned consistency contracts:** strict freshness or bounded staleness; emergency revocations never rely on arbitrary TTLs or indefinite LKG.
6. **Server-side enforcement:** PEPs block `DENY`/`ERROR`; every API, service, worker, search/export, and data path enforces matching permissions.
7. **Track permission data too:** roles, groups, owners, ACLs, tenants, contexts, and caches also require freshness, versioning, and invalidation.
8. **Observability and auditing:** desired vs. applied revisions, node coverage, distribution lag, verify/compile failures, and decision versions/reasons.
9. **Test failure modes pre-production:** partitions, cold starts, rollbacks, mixed versions, stale caches, signature mismatches, cross-tenant, revocations, TOCTOU, and fail closed.

**Policy distribution** coordinates **system availability** with **authorization correctness**. Fast distribution matters only when policies are verified, scoped accurately, reflect currently active revisions, and never keep granting unauthorized access when distribution fails. Sound designs state clear consistency targets, monitor every PDP/PEP's real state, and keep server-side blocking intact whenever permissions cannot be verified with certainty.
