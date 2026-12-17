# Failover Without Losing Authorization

A customer records management system serves multiple enterprises across two infrastructure regions. Region A handles primary traffic while Region B serves as standby. User U previously held permission to view record H1, which was just revoked upon contract termination. The revocation was recorded in A; the policy replica in B lags by a few seconds. Right then, A suffers an outage. The load balancer shifts requests to B, where an old `ALLOW` cache entry remains. If B returns the record to U just to "keep the system always available," **failover turned an availability outage into a data breach caused by lost authorization**.

Another variant: the standby region cannot reach the Policy Decision Point (PDP). A developer puts `catch { return true }` inside the permission check so the API keeps running. Or the recovery build connects with an admin database role that bypasses Row-Level Security (RLS) enforced in the primary region. Both environments return HTTP `200` for the same request, yet one enforces real authorization while the other does not.

**Failover without losing authorization** means **shifting load to a standby component, region, or version must never weaken invariants governing who may do what, on which resource, and under what conditions**. Whenever permission cannot be proven at the required moment, the system chooses a pre-designed protective behavior: deny, defer, honor a verified bounded grant, or serve only explicitly public data. Never treat an outage as license to elevate privileges.

This lesson belongs to the **Resilience and Recovery** chapter of the *Secure Design Principles* module, focusing on applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying trust boundaries, shrinking attack surfaces, and evaluating architectural decisions prior to implementation.

> **Design invariant:** along every execution path—primary region, standby region, caches, workers, backup restores, and emergency operations—privileged actions execute only with a valid permit decision matching exact **principal–action–resource–context**. Missing data or unverifiable decisions **must never turn into `ALLOW`**.

## 1. Learning Outcomes

Upon completing this lesson, learners can:

1. Distinguish **failover, recovery, disaster recovery, active-active, active-passive**, and the scope of authorization invariants.
2. Explain risks from **stale policies, stale permission caches, replica lag, split-brain, key rotation, token scopes, and fail-open fallbacks**.
3. Design a **PDP/PEP** architecture preserving authoritative `PERMIT` decisions after failover.
4. Identify which parts of **authorization state** must replicate, synchronize, or enforce freshness bounds.
5. Evaluate **RPO/RTO** not solely on business data, but also on revocation, policy, role, ACL, grant, and session state.
6. Organize failovers for REST/gRPC, workers, queues, databases, object storage, IAM, KMS, and the control plane without bypassing permissions.
7. Design permitted **degraded operation** modes instead of `allowAll` or system-admin fallbacks.
8. Handle permission changes while jobs sit queued, workers restart, or clients retry.
9. Build fault-injection and negative tests proving zero unauthorized data or side effects.
10. Author ADRs, runbooks, metrics, and security checklists for region failover and recovery.

## 2. Authorization Must Remain an Invariant Across Failover

During a normal request, permission decisions can be expressed as:

\[
\operatorname{Permit}(p,a,r,c)=
\begin{cases}
1,& \text{when valid ALLOW evidence exists and all mandatory constraints hold}\\
0,& \text{in all other cases}
\end{cases}
\]

Where:

- $p$: authenticated **principal**—user, service, workload identity, or system job.
- $a$: **action**—read, delete, update, share, refund, export, approve.
- $r$: **resource**—specific object tied to a tenant, project, account, and state.
- $c$: **context**—active tenant, resource/policy version, grant expiry, approval, environment, timestamp.

Post-failover, the same request must satisfy the **same security invariant**, even though its outcome can legitimately change if permissions were revoked or policies updated.

### Three Things Never to Conflate

1. **Routing failover succeeded:** traffic reaches the standby region.
2. **Availability failover succeeded:** selected features still meet SLOs.
3. **Security failover succeeded:** zero operations bypassed mandatory authorization checks.

Achieving (1) and (2) **does not prove (3)**. An API returning plenty of `200`s by disabling policy checks shows high availability on dashboards while failing security.

### A Concrete Example

```text
U belongs to tenant A, holding only document.read on D1.

Before the incident:
  GET D1                    -> PERMIT
  POST D1/share             -> DENY
  GET D2 owned by tenant B  -> DENY

After failing over to region B:
  GET D1                    -> PERMIT if permission remains valid
  POST D1/share             -> still DENY
  GET D2 owned by tenant B  -> still DENY

If permission cannot be verified:
  never "temporarily" return D1/D2 or run share as service admin.
```

**The objective is not forcing every valid request to succeed during every catastrophe.** Some operations must pause temporarily to preserve permission boundaries.

## 3. At Which Layers Does Failover Occur?

| Layer | Common Transition | Risk of Losing Authorization |
| --- | --- | --- |
| Load balancer / API gateway | Region A → Region B | B omits middleware/decorators; routes default public |
| Service instances | Different pods/VMs | `skipAuth` configs, credentials, and caches differ |
| Authentication / IdP | Standby issuer or endpoint | Loose token validation, wrong issuer/audience |
| PDP / authorization service | Policy engine replica | Delayed or divergent rule versions/denies/revokes |
| Database | Primary → replica/promoted standby | Missing ACL/RLS/grant state, overly broad DB roles |
| Cache | Separate Redis cluster | Stale `ALLOW`s or cache keys missing tenant scope |
| Queue / workers | Jobs processed by standby worker pool | Overprivileged service accounts, skipped rechecks |
| Object storage / CDN | Standby bucket/region | Public objects, mismatched bucket policies, mis-scoped signed URLs |
| KMS / secret manager | Key replica or standby vault | App uses default key or skips encryption/verification |
| Control plane | DR controller, CI/CD, admin UI | Overprivileged operators or unaudited break-glass |
| Backup / restore | Old snapshot → new environment | Old roles/revokes/ACLs resurrect; policy mismatches restored data |

**Common thread:** switching serving components must never change who can access which resource—unless it reflects an **explicitly recorded valid permission change**, not an accidental topology side effect.

## 4. Fail-Open vs. Fail-Secure During Recovery

### Anti-Pattern: Let Requests Pass When Policy Fails

```ts
// INTENTIONALLY UNSAFE.
async function checkAccess(request: AuthzRequest): Promise<boolean> {
  try {
    return await primaryPdp.isAllowed(request);
  } catch {
    return true; // "Keep the system alive during failover".
  }
}
```

This is **fail-open**: right when the system cannot verify permissions, it opens access. Attackers can even deliberately trigger it by forcing PDP timeouts.

### Enforcement Points Accept Only Explicit PERMIT

```ts
type PolicyDecision =
  | { kind: "PERMIT"; policyVersion: string; subjectVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; errorCode: string };

function enforce(decision: PolicyDecision): void {
  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }
}
```

The PEP (Policy Enforcement Point) handles `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` by **not executing the sensitive action**. HTTP codes can differ: missing permissions return `403`, whereas PDP failures log and return temporary `503`, yet **neither case creates a side effect requiring `PERMIT`**.

### Not Everything Must Shut Down on PDP Failure

Public content carrying an **explicit anonymous allow policy** and no sensitive data may keep serving per contract. Pre-issued capabilities with valid signatures, scopes, expiries, and revocation conditions may also continue inside a **pre-designed window**.

The distinction: **verified grounds for permission still exist**, never "since the PDP is down, everyone is allowed."

## 5. Cross-Region Threat Model: Assets, Actors, and Trust Boundaries

Assume this architecture:

- Two tenants `tenant_A` and `tenant_B`.
- User U can read Tenant A's document `D1`, not Tenant B's `D2`.
- Region A handles primary requests; Region B is standby.
- Authentication uses IdP-issued access tokens.
- Authorization depends on memberships, roles, document ACLs, policies, and resource state.
- Data lives in DB and object storage; workers export files from jobs.
- Some state replicates asynchronously across regions.

### Attack Surface

```mermaid
flowchart TD
    C["Client / user U"] --> LB{"Global routing / edge"}
    LB --> A["Region A: API + PEP"]
    LB --> B["Region B: API + PEP"]
    A --> PA["PDP A / policy state"]
    B --> PB["PDP B / policy state"]
    A --> DA[("Data A + ACLs")]
    B --> DB[("Data B + ACL replica")]
    PA -. "Policy/revocation replication" .-> PB
    DA -. "Data/ACL replication" .-> DB
    W["Async workers / DR workers"] --> PB
    W --> DB
    OP["Privileged recovery operator"] --> CTRL{"DR control plane"}
    CTRL --> LB
    CTRL --> B
```

### Threat Model Questions

- Where does Region B obtain **caller identity**, and is evidence verified identically to A?
- Are `DENY` rules present in B at the exact required version?
- How long can a grant revoked in A remain valid in B before replication catches up?
- Do resource/ACL/tenant metadata replicate **consistently**?
- Can actors force failover or hit regional endpoints directly to pick a region with weaker policies?
- What permissions do DR workers hold? Can they read every tenant?
- Do KMS keys, JWKS, and service identities exist in B under valid trust anchors?
- If data restores from old backups, do revoked permissions reappear?
- During split-brain, can both regions grant and revoke conflicting privileges?
- Do audits trace which requests received `PERMIT` during recovery?

**Do not treat "Region B looks identical to Region A" as evidence.** Check effective policies, IAM, RLS, and live execution paths.

## 6. Authorization State Is Critical DR Data

DR plans often focus on business databases while forgetting **authorization state is also data whose integrity and freshness must be protected**.

### Components to Inventory

| Group | Examples | Why It Affects Failover |
|---|---|---|
| User identity | User IDs, account status, sessions | Locked users must not log back in |
| Tenant membership | Which tenants a user belongs to | Prevents cross-tenant access |
| Roles and permissions | `invoice.approve`, `document.share` | New grants/revocations need consistency |
| ACL / ReBAC relationships | Owners, viewers, editors, project memberships | Only authorized subjects access objects |
| Mandatory deny constraints | Legal holds, classifications, isolation rules | Deny rules must never vanish in B |
| Policy code / versions | PDP rules, combining algorithms | Regions must not enforce diverging policies |
| Grants / delegations | OBO grants, scoped capabilities, approvals | Never exceed duration or scope |
| Revocation state | Invalidated sessions/tokens/grants, epochs | Stale caches/tokens could be reused |
| Workload identity | Service accounts, mTLS, IAM roles | Standby workers hold only assigned rights |
| Trust material | Signing keys/JWKS, CA roots, KMS refs | Never skip signature checks for missing keys |
| Resource metadata | Tenant, owner, classification, state, version | Policies need accurate resource state |
| Security audit | Grant/revoke/action/decision events | Investigate changes and recovery |

**Replicating business rows without ACLs/roles/revocations causes new data to be evaluated under old policies.** Conversely, replicating new policies while data lags can mis-evaluate permissions because owners or classifications haven't updated.

## 7. RPO/RTO Must Include Authorization

**Recovery Point Objective (RPO)** is the target maximum time window of lost state/data post-incident; **Recovery Time Objective (RTO)** is the target duration to restore service. In secure failover, measure both **against authorization invariants**, not just data volume.

Example:

- Business tables target a 60-second RPO.
- Membership/ACL replication lags 30 seconds.
- Revocation state replication lags 5 minutes.
- Region B starts serving traffic after 20 seconds.

Even though the API recovers in 20 seconds, **grants revoked within the past 5 minutes can resurrect in B**. Such an architecture cannot claim "authorization preserved" based on RTO alone.

### Setting Thresholds by Class

| Change Type | Example | Consistency Level to Evaluate |
|---|---|---|
| Low-risk grant | Read internal draft | Delayed visibility of new grants may follow policy |
| Sensitive revocation | Employee offboarding, admin revoke | Usually must block revoked access in every serving region |
| Mandatory deny | Legal hold, tenant isolation | Never fail open when rules/metadata are missing |
| Payment processing | Approvals, amounts, recipients | Preserve transaction and permission integrity |
| Locked session | Compromised account/token | Enforce revocation policy and maximum lifetime bounds |
| Public feature config | Published article visibility | May use published cache TTLs depending on data |

**A sound design prefers delayed grants (false deny) over delayed revocations (false allow).** No single RPO fits all permissions; classify by risk and system obligations.

### Safe RTO Can Exceed Routing Failover Time

Recovery SLOs should distinguish:

\[
T_{\text{safe-ready}}
=
T_{\text{route}} + T_{\text{security-gate}}
\]

This is conceptual; steps often overlap in parallel. **A region with green API health checks whose security gate failed must not receive traffic needing sensitive permissions.**

## 8. Active-Passive vs. Active-Active

### Active-Passive

- Region A serves; B stands by.
- B maintains standby policies, trust material, and synced data within defined thresholds.
- When A fails, B promotes after passing security prerequisites.
- Risk: rarely exercised B drifts in IAM, RLS, or key rotations.

### Active-Active

- Both A and B serve live traffic simultaneously.
- Permission grants/revocations need clear semantics under concurrent writes.
- Clients may bounce between regions mid-session.
- Risk: users intentionally hitting a region with staler policies/ACLs, consistency lag, and split-brain.

### Decision Matrix

| Architecture | Advantages | Authorization Risks |
|---|---|---|
| Single region, multiple replicas | Close state, simpler | One config/PDP error hits the whole region |
| Cross-region active-passive | Clean regional DR structure | Standby drift and replication lag |
| Cross-region active-active | Low latency and high availability | Concurrent grant/revoke conflicts, stale reads, split-brain |
| Edge / offline authorization | Selected tasks run disconnected | Hard to revoke promptly; bounded TTL/scope limits offline decisions |
| Static public fallback | Keeps public content online | Leaks private cache if classification is wrong |

**Never choose active-active merely assuming "more regions equals better security."** Establish testable consistency models, sources of truth, and conflict-resolution rules for permissions.

## 9. Authorization Must Be Enforced at the Point of Execution

An API Gateway can verify tokens before routing to A or B. Yet gateways rarely know whether a user may act on **invoice I1**, **document D1**, or **tenant T**.

### Roles

- **PEP:** blocks execution until a valid permission decision arrives.
- **PDP:** computes decisions from policies and attributes.
- **PIP:** supplies attributes such as memberships, resource owners, classifications.
- **PAP:** versioned, reviewed policy administration point.

### Proper Failover Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge
    participant B as Region B API / PEP
    participant P as Region B PDP
    participant S as Trusted resource + grant state
    participant D as Scoped data
    C->>E: GET document D1
    E->>B: Verified request context
    B->>B: Verify authenticated principal and action
    B->>S: Load resource/tenant/ACL metadata
    S-->>B: State + version
    B->>P: Evaluate principal/action/resource/context
    P-->>B: PERMIT / DENY / INDETERMINATE
    alt Explicit PERMIT and secure readiness
        B->>D: Read scoped fields
        D-->>B: Authorized projection
        B-->>C: 200 with permitted data
    else Anything else
        B-->>C: Denied or temporary unavailable, no data
    end
```

**Service B must never treat "request passed through edge" as resource permission.** This matters especially for internal APIs, workers, webhooks, and gateway-bypass paths.

## 10. "Explicit PERMIT Only" During PDP Failover

Policy engines often distinguish four internal outcomes:

| Outcome | Meaning | PEP Action |
|---|---|---|
| `PERMIT` | Matching rule and all mandatory conditions proven | Execute within exact scope |
| `DENY` | Prohibiting rule or explicit policy denial | Do not execute |
| `NOT_APPLICABLE` | No applicable policy matched | Do not execute |
| `INDETERMINATE` | Missing attributes, PDP/cache error, or unevaluatable policy | Do not execute |

During failover:

- **Primary PDP unreachable:** try a **verified** standby PDP per failover policy; lacking a valid decision, refuse execution.
- **Standby PDP returns stale `ALLOW`:** use only if it meets freshness/revocation/version contracts; never accept `"PERMIT"` blindly.
- **Policy code/config out of sync:** never pick the least-restrictive version with an `OR`.
- **Resource metadata missing or stale:** never default owner/tenant from request headers.
- **Deny rule fails to parse:** never ignore the deny and fall through to a broad allow rule.

### Common Logic Bug: "Any Regional Allow"

```ts
// INTENTIONALLY UNSAFE.
// One region with broken/stale policy can open access.
const allow = decisionsFromRegions.some(d => d.kind === "PERMIT");
if (allow) executeSensitiveMutation();
```

Multi-source decision combining requires clear authority, versions, freshness, and conflict rules. An older `PERMIT` must never override a newer `DENY`/revocation simply because it was faster to fetch.

## 11. Same Token, Identical Validation Across Regions

An access token typically carries:

- `iss`: trusted issuer.
- `aud`: target service audience.
- `exp` and `nbf`: validity timestamps.
- `sub`: subject.
- `scope`/roles: claims interpreted by policy.
- `kid`: key ID for signature verification.

### Never "Disable Signature Verification to Get DR Running"

```ts
// INTENTIONALLY UNSAFE.
jwt.verify(token, publicKey, {
  ignoreExpiration: true,
  // Or configuring skips on signature/audience validation
});
```

An expired or wrong-audience token **does not become valid because the IdP/JWKS endpoint is down**.

### JWTs Alone Do Not Prove Every Permission

Even with a valid signature and `role=admin`:

- The role may apply only to Tenant A.
- The role may have been revoked after token issuance.
- The document may have moved tenants or increased classification.
- `document.export_raw` may require a separate grant.
- The token may target Service X, not Service Y.

**Failover must never elevate token authentication into global business authorization.**

### Cross-Region Token Validation Rules

1. Identical issuer/audience/algorithm allowlist policies.
2. Consistent trust anchors and key rotation discipline.
3. Bounded clock skew; synchronized, monitored clocks.
4. Region B must reject unsigned, expired, wrong-audience, and foreign-issuer tokens.
5. Workload tokens carry service-specific audiences/scopes—never share one admin token across services.
6. Revocation/epoch/online checks specify exact behavior when sources go offline.

**Clock skew tolerance is not a mechanism to keep expired tokens alive indefinitely.**

## 12. JWKS, Signing Keys, and Rotation During Failover

A standby region may miss new keys after rotation, rejecting legitimate users. The dangerous reaction is setting `verifySignature=false`.

### Proper Design

- Distribute trust anchors, issuers, audiences, and key metadata via protected deployment/config channels.
- JWKS caches enforce TTLs and planned rotation overlaps; never mix keys across issuers.
- When a new `kid` is missing, try fetching from configured trusted endpoints/mirrors.
- While unable to verify signatures, **never trust tokens merely because claims parse**.
- Compromised keys require untrusting stale cached keys whose authority ended.
- Timekeeping and certificate trust stores must work in standby regions too.
- Test key rotation while A is disconnected and B is promoted.

### Two Opposing Risks

**Availability risk:** B lacks the new verification key and rejects valid users.

**Security risk:** B trusts a revoked key/token because it holds only an old snapshot.

Secure design balances both via **explicit rotation/revocation windows, priority security events, and failover rehearsals**—never "trust every key until the network heals."

## 13. Stale `ALLOW` Caches Are More Dangerous Than Cache Misses

Many services cache `PERMIT` decisions to cut latency. Yet cached `ALLOW`s go stale whenever:

- User permissions are revoked.
- Tokens/sessions are invalidated.
- Resources move tenants.
- ACLs change.
- Legal holds apply or classifications rise.
- Policy rules change.
- Delegations/grants expire.

### Anti-Pattern

```ts
// INTENTIONALLY UNSAFE.
// Cache key omits action, tenant, resource, policy version.
const cached = await cache.get(actor.userId);
if (cached === "ALLOW") return true;

try {
  return await pdp.evaluate(request);
} catch {
  return cached === "ALLOW";
}
```

A `document.read` decision on D1 leaks into `document.delete` on D2, or stale `ALLOW`s linger whenever the PDP fails.

### A Properly Scoped Decision Cache

```text
Cache key inputs (illustrative):
  principalId + tenantId + action + resourceId
  + resourceVersion + grantVersion + policyVersion
  + contextClass

Cache entry:
  explicit decision
  issuedAt + expiresAt
  policy/source epoch
  authority/freshness evidence
```

Not every system encodes every field literally in one cache key string; version epochs and invalidation work too. What is mandatory is **never letting decisions bleed across principals, actions, or resources**. Note that TTL alone does not guarantee **immediate revocation**.

### Three Post-Failover Cache Strategies

1. **Drop/ignore caches unless policy epoch is verified:** safest, though latency rises or availability drops.
2. **Signed/verified bounded-lease cache:** usable strictly within policy-approved scope and TTL, with explicitly accepted revocation risk.
3. **Re-verify against a sufficiently fresh authority:** requires appropriately available and consistent policy infrastructure.

No blanket "reuse all cached `ALLOW`s until things settle" policy is safe across all permissions.

## 14. Revocation: The Critical Event in DR

**Grants** widen access; **revocations** narrow access. Under cross-region lag, a delayed grant causes **false deny**; a delayed revocation causes **false allow**.

### Timeline

```text
t0: User U holds read permission on D1.
t1: Security admin revokes U's permission in region A.
t2: A commits revocation, acks success.
t3: Region B has not received revocation yet.
t4: A fails.
t5: B promotes, serving from stale policy state.
t6: U reads D1 in B if freshness gates are absent.
```

The crucial point: **the revocation was acknowledged at t2**, yet B doesn't know. If the product requires revocations to take effect immediately once confirmed to admins, asynchronous replication lacking fencing/freshness **cannot satisfy that requirement**.

### Options Matched to Requirements

- **Strongly coordinated revocations / authority quorums:** acknowledge revocations only once required replicas record them or stale replicas stop serving. Weigh availability loss when quorum drops.
- **Monotonic authorization epochs/fences:** regions must prove a minimum trusted version/epoch before `PERMIT`; lagging replicas cannot serve.
- **Short-lived bounded grants:** cap stale `ALLOW` windows with approved risk acceptance; unsuitable for high-risk actions.
- **Per-region blocklists with propagation SLAs:** helpful, provided behavior when propagation breaks is explicitly defined.
- **Fail-closed for sensitive actions:** refuse serving on state whose freshness is unproven.

**No magic avoids all consistency–availability trade-offs during partitions.** Policies demanding instant revocation must pause sensitive operations rather than accepting stale-permission exposure.

## 15. Policy Epochs and Proof of Freshness

One pattern attaches **versions/epochs** to policies and critical authorization state:

```text
Policy bundle:
  policyVersion=42
  signedBy=trustedPolicyPublisher
  validUntil=...
  requiredGrantEpoch>=119

Region A:
  policyVersion=42
  grantEpoch=120

Region B:
  policyVersion=42
  grantEpoch=116

Promotion gate for sensitive operations:
  B cannot assert freshness >=119
  => do not enable sensitive PERMIT on B
```

### Critical Limitation

A local variable `grantEpoch=120` **does not prove it is the global latest version**. If B is network-partitioned, it cannot know whether Revoke 121 occurred in A unless backed by clear authority/quorum/lease/fence semantics.

A sound freshness mechanism requires:

- Trusted version-issuing authority.
- Clear write-acknowledgment and distribution rules.
- Detection of lagging replicas.
- Verifiable proof from authority, never client requests.
- Explicit lease/time or quorum semantics if relied upon.
- Safe behavior when freshness cannot be proven.
- Crash and split-brain tests.

### Can You Cache DENY?

Caching `DENY` risks **false denies** when new grants arrive late. That hurts availability/usability, yet is far less dangerous than a stale `ALLOW` on sensitive actions. Still, bound TTLs and provide remediation so valid users aren't locked out indefinitely.

## 16. Risk-Tiered Consistency vs. Availability Trade-Offs

Not every feature needs the exact same consistency tier.

| Workload | Threat-Model-Aligned Policy | When Unverifiable |
|---|---|---|
| Explicitly published public content | Allowed per valid public resource policy | Serve approved static public content |
| Internal record reads | Requires identity, tenant, ACL, and matching freshness | Never return private content |
| Full tenant data export | High-impact; permissions/approvals can shift | Block/defer until valid `PERMIT` |
| Refunds or admin role grants | High-impact mutation + SoD | Do not execute |
| Job status lookup | Requires job-read permission and valid projection | Never leak out-of-scope metadata |
| Security audit events | May require durable sinks | Per policy, block actions if mandatory audit fails |
| Cached public info | Low user-permission coupling | Only if truly public and zero tenant leakage |
| System-owned health probes | Scoped technical path | Never used to read private data |

**Public content is an explicit allow rule, never a default fallback.** Never turn a private endpoint public just because Region B lost its PDP.

### Degraded Mode Levels

- **Degraded read-only:** strictly for reads backed by trusted policies without leakage risk.
- **Async acceptance disabled:** pause new jobs while allowing authorized status reads.
- **Sensitive actions suspended:** halt refunds, role changes, and data exports until freshness passes.
- **Public static mode:** serve only explicitly published public resources.
- **Full stop for protected operations:** grant no `PERMIT` without trusted state, identity, and trust anchors.

Never label a mode "safe read-only" if it serves private data from another tenant's cache.

## 17. Failover Requires a Security Readiness Gate

A `200 OK` health check proves a process runs—not that it can **enforce authorization correctly**.

### Separate Two Concepts

**Liveness:** is the process alive or needing restart?

**Readiness for protected traffic:** are conditions met to authorize requests with accurate policies, versions, identities, and resource states?

### Conditions to Check Before Promotion

- PDP/PEP operational with the exact approved policy version.
- Membership/ACL/deny/revocation state meets freshness contracts.
- Standby token issuers/JWKS/CA roots and KMS/secrets are valid.
- DB roles, RLS, and storage/IAM/queue ACLs match expected posture.
- Routing blocks legacy endpoints lacking middleware.
- Job consumers sit in safe state: paused, rechecking, or holding scoped grants.
- Zero unfenced split-brain writers.
- Audit/log pipelines satisfy durability rules for sensitive actions.
- Negative access probes pass (not just positive smoke tests).

### Operational Note

Security readiness need not be a global boolean: a region may be ready for the public catalog while unready for refunds. Expose **per-capability/workload-class readiness** paired with selective routing/PEP gating rather than enabling every endpoint once pods turn Ready.

## 18. Standby Routing Must Not Bypass PEPs

A common failure: the primary gateway enforces authorization middleware, while regional endpoint `https://region-b.internal.example` accepts direct internal or public requests missing those policies.

### Paths Requiring Verification

- Global load balancer → Regions A and B.
- Regional load balancer → API services.
- Internal ingress → services.
- gRPC and WebSockets skipping REST middleware.
- GraphQL resolvers, batch endpoints, legacy API versions.
- Direct object storage access, CDN origin bypasses.
- Internal admin/debug ports and data-exposing health probes.
- Job consumer and service-to-service endpoints.

**Routing is not authorization.** Even if the edge authenticated a token, downstream services still enforce resource/tenant/field permissions.

### Anti-Pattern: "Just Trust Gateway Headers"

```ts
// INTENTIONALLY WRONG if region B endpoints can be called directly.
if (req.headers["x-authenticated-user"]) {
  return readAnyDocument(req.params.id);
}
```

Headers can be spoofed by attackers or mis-forwarded by intermediate proxies. Verify provenance via channel identity, mTLS, and proxy trust configs—and **still evaluate object-level authorization**.

### Design Controls

1. Block direct network access to workloads not meant to be public.
2. Use audience-scoped workload identities over authenticated channels.
3. Place PEPs inside services/use-cases right where effects occur.
4. All gateways/regional aliases enforce identical policy semantics.
5. New routes deny by default before policies are wired.
6. Verify `404`/`403` errors never leak cross-tenant resource existence or metadata.
7. Test directly against Region B endpoints, not only via global DNS.

**Security readiness gates must sit on the live traffic path.** A dashboard warning saying "Region B unready" while the load balancer keeps sending private requests to B provides zero protection.

## 19. Database Failover: Roles and RLS Are Part of Recovery

Standby regions often promote DB replicas. If apps in B connect as `superuser` to bypass migration or replication hiccups, data isolation layers present in A vanish.

### Invariants to Protect

- App runtimes never use overprivileged DB roles.
- Tenant/resource scopes hold at the application layer and, where used, database layer.
- RLS policies and grants belong in verified schema/config restoration workflows.
- Connection pools never bleed tenant context across requests.
- `SECURITY DEFINER` triggers/functions/views do not open bypass paths.
- DR migrations never run permanent `GRANT ALL` for runtime workloads.
- Promoting a DB does not imply **authorization** state is sufficiently fresh.

### PostgreSQL RLS Example

```sql
-- Architectural illustration only; do not apply verbatim as production migration.
CREATE TABLE tenant_documents (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  classification text NOT NULL,
  body text NOT NULL
);

ALTER TABLE tenant_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_scoped_read
  ON tenant_documents
  FOR SELECT
  TO app_document_reader
  USING (
    tenant_id = nullif(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

### Prerequisites for This Example to Hold

- `app_document_reader` holds only required grants and is subject to RLS.
- Superusers and `BYPASSRLS` roles bypass RLS even with `FORCE ROW LEVEL SECURITY`.
- `app.tenant_id` is a session setting populated by the server from verified membership/identity; it **does not defend against a compromised app process** free to set arbitrary values.
- Test `SET LOCAL` inside transactions alongside connection-pool semantics.
- Tenant RLS never replaces action/ACL/classification policies or field-level projections.
- During recovery, inspect **effective roles, policy activation, and session contexts**, not just `SELECT 1`.

### Pool Context Example

```sql
BEGIN;
SET LOCAL app.tenant_id = '11111111-1111-4111-8111-111111111111';
SELECT id, classification
FROM tenant_documents
WHERE id = $1;
COMMIT;
```

Illustrates connection lifecycle; tenant ID must come from verified principals and permissions. When initializing pools in Region B, never rely on a global default tenant or a `NULL -> all tenants` fallback.

## 20. Keeping Business Data and ACLs Consistent

A resource can change owner, tenant, or classification **simultaneously** with ACL edits. If replicated on separate streams, B can see the new object alongside the old ACL.

### Project Move Case

```text
t0:
  D1 belongs to project P1.
  U has view access to P1.

t1:
  D1 moves to project P2.
  U lacks P2 access.
  ACLs/relationships update accordingly.

B receives:
  D1 metadata now showing P2,
  yet stale P1 ACL remains cached.

If PDP evaluates using stale ACL:
  U continues viewing D1.
```

### Architectural Strategies

- **Shared source of truth/transaction** for resource mutations and permission relations when feasible.
- Where cross-service atomicity is impossible, enforce **versioned state**, dependencies, expected versions, and transitional states.
- Bind resource/ACL versions into `PERMIT` decisions and recheck at execution for sensitive operations.
- Use outboxes/CDC to propagate versioned events and monitor lag.
- When data/ACL versions conflict, **never emit a permissive `PERMIT`**.
- For major tenant/classification shifts, transition into `MOVING`/`RESTRICTED_PENDING` so data stays unexposed mid-move.

### "Authorization Snapshot" Mental Model

```text
AuthorizationSnapshot:
  resourceId=D1
  tenantId=T2
  owner=U2
  classification=RESTRICTED
  resourceVersion=47
  grantEpoch=120
  policyVersion=42

Permission decision:
  valid only if those versions retain authority
  for the specific action and have not expired.
```

Never accept client-supplied version numbers to bypass policy. Versions must come from trusted stores or verifiable evidence.

## 21. Split-Brain: Both Regions Think They Are Primary

Hard scenario: A hasn't died cleanly—it merely lost contact with B and the control plane. If both A and B accept writes, they can **issue conflicting grants and revocations**.

```text
A: Admin revokes U on D1 -> grantEpoch=121
B: Still holds grantEpoch=120, serves U reading D1
Both A and B advertise "ready"
```

### Fencing Instead of Mere Health Checks

Prevent a stale primary from committing sensitive writes after authority moves:

- Authority-issued leases, terms, or epochs.
- Quorum or consensus semantics for writes requiring linearizability.
- Fencing tokens enforced at write-accepting targets.
- Routing allowing at most one active writer per contract.
- Procedures demoting old primaries to read-only/unready upon losing authority.
- Writer protection inside DBs, queues, and policy stores—not load balancers alone.

### Illustrative Fencing Token

```sql
-- A write succeeds only if the caller supplies the valid fencing epoch
-- committed by authority within the same management domain.
UPDATE controlled_resources
SET state = $3,
    version = version + 1
WHERE id = $1
  AND current_fence_epoch = $2
  AND version = $4
RETURNING id, version;
```

This is **safe only if the target validates epochs issued by an authoritative coordinator**. Never let Regions A and B increment local epochs independently—two colliding `122`s from partitioned regions do not prevent split-brain.

### Especially Dangerous for Authorization Writes

Role grants, revocations, tenant memberships, service-account IAM, and policy publications demand strict ordering. Naive **last-writer-wins** conflict resolution can resurrect revoked grants if clock timestamps or replication order disagree with confirmed security order.

## 22. Worker Failover: Workload Identity Differs from User Authority

An export worker spinning up in B under `reports-worker` proves **which service is running**, not **which user requested the export or whether they still hold resource permissions**.

### Separate Two Questions

1. Does Worker B have technical capability to run `export.execute` and read required sources?
2. Which caller, tenant, action, and valid grant/approval authorized Job J?

Worker IAM `storage.read` is technical infrastructure access—never a substitute for **business authorization**.

### Trusted Job Model

```json
{
  "jobId": "exp_481",
  "operationType": "TENANT_REPORT_EXPORT",
  "tenantRef": "tenant_A",
  "requestedBy": "user_U",
  "resourceRef": "report_R1",
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "operationVersion": 3,
  "expiresAt": "2026-12-03T12:00:00Z",
  "state": "PENDING"
}
```

Records must be persisted in a trusted job store by a **verified use case**. Queue messages need carry only `jobId` and integrity metadata; **never trust producer/client-asserted `allowed=true` flags**.

### Worker B Processing Flow

```text
verify workload identity and authorized queue
  -> load trusted job by jobId
  -> verify tenant, action, resource, expiry, state
  -> obtain current authorization or scoped durable grant
  -> check region security readiness and resource consistency
  -> atomic claim with lease/fencing where required
  -> execute only authorized projection/side effects
  -> persist result and audit before safe ack
```

**Never fall back to `requestedBy ?? SYSTEM_ADMIN` when a job lacks a subject.** System-owned jobs require dedicated operation classes with explicitly scoped capabilities and auditing.

## 23. Permissions Changing While Jobs Sit Queued

Failover stretches queue backlogs. A job queued at `t0` may execute in B at `t1` after permissions were revoked.

### Two Valid Models

**Recheck at execution:** Worker re-evaluates current permissions right before creating side effects. If the user lost access, the job is blocked, canceled, or transitioned appropriately.

**Durable scoped grant:** Operation carries an authoritatively issued capability scoped by action, TTL, revocation, and execution rules. Workers verify the capability directly rather than trusting stale user tokens.

### Neither Model Fits Every Operation

- Sensitive data exports often require **rechecking** right before reading or issuing download URLs.
- Payments already approved and committed pre-outage may require **durable workflow authorization** so transactions don't stall half-done—provided grants strictly cap amount, recipient, merchant, operation, and expiry.
- Admin role-grant jobs carry high risk; replay post-revocation must never re-grant privileges.
- System maintenance tasks hold dedicated service authorities without user tokens, while still restricting workload capabilities.

### Lifetime of Result-Viewing Rights

Being allowed to create a job at `t0` **does not grant permanent access to the output file**. Status and download endpoints must authenticate and authorize the current actor, resource/tenant, and download policy; signed URLs need tight TTLs and scopes.

## 24. Queue Replay, DLQs, and Outboxes During Region Switch

Brokers often redeliver messages after consumer failover. Outbox publishers can also emit duplicates if they crash after publishing but before marking sent.

### Risk Paths

| Path | Failure Mode | Control |
|---|---|---|
| API → outbox | DB commits, service crashes before HTTP response | Durable operation ID / idempotency key |
| Outbox → broker | Publishes before marking published | Consumer idempotency / inbox |
| Broker → worker | Worker creates effect, loses ack | Provider idempotency / reconciliation |
| DLQ replay | Stale job past revocation/expiry | Recheck / grant validity, audit |
| Region A → B workers | Two workers claim same job | Atomic claim, lease/fencing, unique business operation |
| Webhook → regional handler | Duplicate or out-of-order delivery | Signatures, event IDs, state machines |
| Restore → queue replay | Completed job re-executed | Durable completion/tombstones/invariants |

### Dangerous Example

```ts
// INTENTIONALLY UNSAFE.
async function runExport(message: any) {
  if (message.allowed !== false) {
    await exportAllTenantData(message.tenantId);
  }
}
```

If `allowed` is omitted, the check evaluates true. If `tenantId` comes from an untrusted message, workers export other tenants' data.

### Combining Integrity and Authorization

- Scope idempotency keys by **tenant + operation + resource/intent**.
- Workers verify message/job provenance, not idempotency keys alone.
- Side effects run only under valid issued grants.
- Operations already completed by operation ID never re-run just because regions switched.
- When outcomes are uncertain, `UNKNOWN`/`RECONCILING` beats launching a duplicate operation.
- Ack only after state and external effect commitments settle.

**Idempotency never replaces authorization.** It prevents duplicate effects, yet without permission checks it can still prevent or repeat **unauthorized** effects.

## 25. Backup/Restore: Old Permissions Can "Resurrect"

Restoring a snapshot from hours earlier can revert user data and permissions before recent security updates:

```text
10:00 — Backup: U holds admin role.
11:00 — Security revokes U's admin role.
12:00 — Database corruption.
12:30 — Restore 10:00 backup to recover.
12:31 — Without reapplying revocations, U is admin again.
```

### Restore Needs a Dedicated Security Phase

1. Hold protected traffic or restrict capabilities during restoration.
2. Restore business data and authorization state from authoritative sources.
3. Quantify the change window lost under RPO.
4. Reapply/reconcile revocations, account disables, deny rules, and policy updates from trusted event/anchor logs.
5. Verify grant/role/ACL/tenant boundaries post-restore.
6. Prove current effective permissions before opening sensitive paths.
7. Review service accounts, secrets, keys, and external integrations.
8. Prevent completed operations/jobs from reverting to executable state.
9. Audit backup source, operator, timestamps, versions, and validations.
10. Open traffic per capability after passing security readiness gates.

### Hard Architectural Limit

If **both the primary authority and all post-backup revocation records are lost**, the system cannot automatically tell which privileges were revoked. Never claim "all permissions are secure" just because the restore finished. Use **sensitive-action suspension/quarantine, manual verification, or external trusted authorities** depending on the threat model.

### Restores Affect More Than Roles

- One-time token consumption counts.
- Revoked API keys.
- Capability expirations.
- Legal holds.
- Document classification upgrades.
- Tenant membership edits.
- Completed ledger operations/jobs.
- TTL-bounded emergency grants.

Old snapshots risk both **privilege resurrection** and side-effect replays unless reconciled.

## 26. Object Storage/CDN: Failover Must Not Turn Private Files Public

Switching to a standby bucket with bad config can:

- Allow public reads due to missing bucket policies.
- Mint overly long signed URLs or wrong-object links.
- Drop tenant/prefix isolation.
- Let apps use broad storage credentials and skip object AuthZ.
- Serve stale CDN-cached raw objects after user revocation.
- Fall back from mandatory encryption to weaker defaults.

### File Download Contract

```text
GET /documents/D1/download

1. Authenticate principal.
2. Load D1 metadata/tenant/classification from authoritative source.
3. Check action document.download on D1.
4. Confirm security freshness/region readiness.
5. Fetch private object or create scoped short-lived download capability.
6. Log operation metadata, not raw content/token.
```

**Swapping bucket endpoints must never alter steps 1–5.** If B lacks KMS keys or read policies, return an appropriate temporary error—never fall back to a public bucket.

### Signed URLs Are Capabilities

Bearer signed URLs grant access without per-request login at object storage. Therefore:

- Issue only after explicit `PERMIT` for exact action/resource.
- Constrain object, HTTP method, TTL, and audience/conditions where supported.
- Limit logging/copying of URLs and CDN cacheability.
- Understand real revocation limits (not every provider revokes issued URLs instantly).
- Never replay expired URLs from idempotency caches post-failover.
- For high-risk files, prefer AuthZ-enforcing download proxies or ultra-short capabilities per policy.

## 27. IAM, Workload Credentials, and KMS in Standby Regions

DR deployments sometimes use a `"temporary-admin"` role because automation missed granular permissions. That creates **privilege escalation through the recovery path**.

### Symmetrical IAM Policy Review

| Path | Primary Region | Standby DR Must Prove |
|---|---|---|
| User API plane | Calls only scoped PDP/DB/data | No DR-introduced admin or wildcard policies |
| Reporting worker | Reads only scoped tenant/job sources | No default `read all buckets` |
| Payment worker | Calls only assigned merchant/operations | Never falls back to shared merchant admin |
| Audit pipeline | Append/retention per role | Never drops auditing when a sink fails |
| Secret access | Scoped secrets, audited | Equivalent key replicas and trust material |
| KMS decrypt | Restricted by key and workload | Never disables decrypt or audit validation |
| Control-plane operator | Approved promote/fence rights | Data-plane actors cannot self-promote or disable policies |

### Check Effective Permissions

Matching role names or manifests is insufficient:

- Did policy inheritance grant wider effective permissions?
- Do region/IP conditions in IAM policies break DR?
- Was a wildcard permission added "temporarily"?
- Does B retain older secret versions already revoked?
- Do KMS key replicas preserve exact trust boundaries and grants?
- Can DR service accounts invoke privileged APIs unavailable in A?

**DR aims to restore functions within approved permissions**, not build an always-on superuser backdoor.

## 28. Break-Glass Is a Security Workflow, Not a Catch Block

During severe incidents, operators occasionally need elevated permissions to recover. **Break-glass** is safe only when explicitly engineered:

1. Individual identity and strong MFA per policy.
2. Explicit purpose, incident ID, and scoped actions.
3. Bounded resource, region, and action scope.
4. Independent approval or monitoring commensurate with risk.
5. Short TTL and guaranteed revocation.
6. Tamper-resistant audits and alerts.
7. Post-incident effectiveness review and termination check.

### Anti-Pattern

```ts
// INTENTIONALLY WRONG: failure auto-triggers admin mode.
try {
  return await pdp.requirePermission(actor, action, resource);
} catch {
  return executeAsSystemAdmin(action, resource);
}
```

This is **not controlled break-glass**—it is a dependency-failure privilege escalation path that attackers can deliberately trigger.

### Separate Ops Privileges from Customer Data Access

Someone authorized to **promote Region B** does not implicitly need permission to **read every customer record**. Separate control-plane and data-plane permissions, even if the same responder can formally request a scoped capability under emergency procedures.

## 29. Session Affinity Must Not Decide Authorization

Systems storing sessions solely in Region A's RAM lose those sessions on failover to B. To keep users logged in, teams are tempted to **accept raw user headers, unverified tokens, or default roles**.

### Design Guidance

- Use session/auth architectures matching availability targets.
- For shared session stores, protect integrity, TTLs, revocations, and replication.
- For JWTs, enforce issuer, audience, signature, expiry, and revocation checks per contract.
- When sessions are absent in B, require re-authentication or return clean errors.
- Never invent `anonymous_admin` or `tenant_default` principals.
- Session replay/cross-region failover must never reuse revoked session roles.
- Keep CSRF/session binding, cookie scope, and `SameSite`/`Secure` intact across regions.

### "Stateless JWTs" Do Not Eliminate Revocation

JWTs carry claims, yet users get locked and permissions get revoked. If authorization trusts JWT role claims until `exp`, **explicitly document and accept that stale-privilege window** rather than claiming instant global revocation.

## 30. Configuration Drift: Identical Code Does Not Mean Identical Policy

Rarely exercised DR regions easily miss updates to:

- New middleware on `/exports/raw`.
- Mandatory `tenantId` rules.
- Deny overrides for `RESTRICTED` documents.
- JWT audience restrictions.
- Service IAM roles.
- DB RLS policies or migrations.
- KMS aliases and key rotations.
- Secret versions.
- Queue consumer policies.
- Authorization-affecting feature flags.

### Design and Deployment Checks

- Reviewable configuration/deployment-as-code.
- Versioned, signed/verified policy bundles where appropriate.
- CI checks verifying every route/operation declares a policy.
- Effective IAM/DB grant verification in both A and B.
- Periodic **negative authorization smoke tests** in B, not just liveness checks.
- Block deploying B with policies older than `minRequiredVersion`.
- Eliminate `skipAuth`/`disableRls` flags; guard privileged flags with dedicated workflows.
- If drift cannot be assessed, mark the region **unready for affected capabilities**.

### Feature Flag Sync Needs Boundaries

If a debug flag like `enforceAuthorization=false` exists, failover might flip it on in B. Best practice: **never let production paths depend on flags that disable security enforcement**. Where flags are necessary, enforce scopes, authority, and tests proving zero invalid `ALLOW`s.

## 31. Audit Continuity Is Part of Recovery

When applications mandate auditing for permission grants and sensitive actions, failover must not silence audit trails.

### What Audits Should Capture

- Who shifted traffic, timestamp, decision source, incident ID.
- Serving region / region ID.
- Verified principal/workload.
- Action, resource, and tenant scope.
- `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE` decision and policy version.
- Source state/grant epoch/freshness status where relevant.
- Operation/job ID, outcome, and verified side effects.
- Break-glass grants/revocations and approved overrides.
- Windows of PDP outages, cache usage, or migrations.

### When the Audit Sink Fails

- Operations requiring synchronous/co-transactional auditing may need **durable outboxes** or blocked mutations until invariants hold.
- Non-mandatory operational logs may buffer within limits or drop per policy.
- Never dump full raw requests/tokens into secondary debug logs just because the primary audit sink failed.
- Never mark audits complete while events sit unsent in an outbox.

Assess **audit RPO** too: restoring business data while losing records of who granted admin privileges during failover cripples forensics and reconciliation.

## 32. Post-Failover Reconciliation: Compare More Than Business Rows

When the primary recovers or regions reconnect, never blindly apply `last write wins` across all tables. Crucially, **revoked privileges must never resurrect merely because an older snapshot carries a higher timestamp**.

### Datasets to Reconcile

1. Role/permission grants and revocations.
2. Tenant memberships, ownership, document ACLs.
3. Mandatory deny policies and classifications.
4. Session/token/credential revocations.
5. Policy bundles/versions and trust material.
6. Resource versions and cross-tenant moves.
7. Accepted, running, completed, and `UNKNOWN` jobs.
8. External payment/refund/notification effects.
9. Audits, outboxes/inboxes, and DLQs.
10. Backup restore logs and expired break-glass grants.

### Authoritative Reconciliation Rules

- Define the **source of truth** per state type.
- Prove ordering/versioning/causality of grants vs. revocations.
- Never merge using client-supplied timestamps.
- When conflicts cannot resolve automatically, block affected operations and flag for review.
- Revalidate permissions after owner/tenant/classification changes.
- Audit conflict-resolution decisions and approvers.
- Reopen privileged traffic only once security readiness passes.

### A Hard Case

Region A commits an admin revocation at 10:01; partitioned B commits another admin grant at 10:02. **Never assume B's grant wins merely for having a later clock timestamp.** Enforce business/policy semantics (was the grant even valid post-revocation, which authority may write, did approvals hold) alongside fencing/quorums to prevent the conflict upfront.

## 33. TypeScript Pattern: PEP with Security Readiness and Explicit PERMIT

This pseudocode separates **region capability readiness**, **principal permissions**, and **safe resource access**.

```ts
type VerifiedActor = Readonly<{
  userId: string;
  tenantId: string;
}>;

type DocumentMeta = Readonly<{
  id: string;
  tenantId: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  version: number;
}>;

type AuthzRequest = Readonly<{
  actor: VerifiedActor;
  action: "document.read" | "document.export_raw";
  resource: DocumentMeta;
}>;

type Decision =
  | {
      kind: "PERMIT";
      policyVersion: number;
      grantEpoch: number;
      evaluatedAtMs: number;
      expiresAtMs: number;
    }
  | { kind: "DENY"; reason: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; errorCode: string };

async function readProtectedDocument(
  actor: VerifiedActor,
  documentId: string
) {
  // Authoritative source must prove required freshness for
  // document.read, not merely that the service is alive.
  await securityReadiness.requireReady("document.read");

  const meta = await documents.findMetadataInTenant({
    documentId,
    tenantId: actor.tenantId
  });
  if (!meta) throw new ResourceUnavailable();

  let decision: Decision;
  try {
    decision = await pdp.evaluate({
      actor,
      action: "document.read",
      resource: meta
    });
  } catch {
    throw new AuthorizationUnavailable();
  }

  if (decision.kind !== "PERMIT") throw new AccessDenied();

  // Enforce freshness, scope, and validity specific to the operation.
  const now = timeSource.nowMs();
  if (decision.expiresAtMs <= now) {
    throw new AuthorizationUnavailable();
  }
  await securityReadiness.requireDecisionVersion({
    action: "document.read",
    policyVersion: decision.policyVersion,
    grantEpoch: decision.grantEpoch,
    resourceVersion: meta.version
  });

  return documents.readAuthorizedProjection({
    actor,
    resource: meta,
    fields: ["id", "title", "summary"]
  });
}
```

### Design Skeleton, Not a Drop-In Library

- `VerifiedActor` must come from trusted authentication; TypeScript types alone do not verify identity.
- `requireReady` and `requireDecisionVersion` **must not trust an arbitrary local boolean**; they need trusted authority/freshness contracts.
- PDP `PERMIT` never replaces data-source RLS/tenant/field checks.
- **TOCTOU** exists between check and read; sensitive data/ops require versioned transactions, snapshots, or execution-time rechecks.
- `decision.expiresAtMs` can be verified by the PDP; clocks need bounded skew.
- Missing replicas in B may mean data is absent; never fall back to reading another tenant or `SELECT *`.
- For mutations, hold state and authorization invariants through commit—not just controller entry.

### Anti-Pattern in Exception Handling

```ts
// UNSAFE.
async function getDocument(req: Request) {
  const actor = await authenticate(req);
  try {
    return await readProtectedDocument(actor, req.params.id);
  } catch {
    return await backupDb.readAnyDocument(req.params.id);
  }
}
```

Reading a backup "for availability" strips object-level authorization and leaks data across tenants. **A backup database is an alternate data source, not a policy bypass.**

## 34. Recovery Control Plane: Who Commands Failover?

Failover automation wields immense power:

- Switching DNS/load balancers.
- Promoting DB replicas.
- Relaxing or editing network rules.
- Provisioning service accounts or attaching roles.
- Reading secrets, decrypting snapshots.
- Running migrations.
- Pausing/resuming consumers.
- Shifting traffic to recovery zones.

If user-plane workloads can invoke these controls, **any routine API flaw escalates through the DR path**.

### Least Privilege for Automation

- Automation holds only capabilities needed for its exact promote step.
- Never grant default reads across customer documents/tenants.
- Every sensitive command enforces identity, scope, and explicit human or policy approval.
- Use workload identities with short-lived, managed credentials.
- Separate promotion rights from editing IAM policies and reading raw customer data where possible.
- Enforce audits, tickets, and alerts.
- Emergency credentials must never live indefinitely unmonitored.

### Runbooks Must Not Depend on Privilege-Opening Commands

Steps like "set `AUTHZ_DISABLED=1` to test traffic" or "skip TLS verify if certs are missing" signal an under-designed DR architecture. True readiness **prepares policy, trust material, and config parity before incidents occur**.

## 35. Freshness Rules: Differentiating Action Security Requirements

Not every permission shares identical revocation latency rules. Yet whenever an action requires immediate revocation, **never slap a one-hour cache TTL on it simply to survive PDP outages**.

### Risk-Based Policy Contracts

| Action / Resource | Example Freshness Requirement | When Unprovable |
|---|---|---|
| `article.read_public` | Published state signed/verified valid | Serve approved public copy |
| `document.read_internal` | Grants, tenant, classification within contract age | Deny/defer private reads |
| `document.export_raw` | Fresh authority, scope, and mandatory approval | Block file export |
| `role.grant_admin` | Strict latest revocation/approval/policy state | Refuse role grant |
| `payment.refund` | Valid amount, payment state, SoD, authorization | Refuse refund command |
| `job.status_read` | Principal currently authorized to view job | Hide out-of-scope metadata |
| `security.credential_revoke` | Control-plane authority live and operator permitted | Reject self-asserted overrides |

### Bounded Staleness Is Not a Free Pass

Suppose policy permits a **30-second staleness window** for low-risk reads. You must prove:

- Owners/policies explicitly accepted exposure during that window.
- Cache entries bind principal/tenant/action/resource/policy version with expiry.
- Clocks and timestamps are trustworthy; failover never extends TTLs.
- High-impact actions are excluded from stale grants.
- Emergency revocation or suspension handles compromised accounts.
- When freshness measurement itself fails, the system stops "guessing" 30 seconds.

No universal staleness number fits all systems. **Where policies demand instant revocation, bounded staleness still fails requirements.**

## 36. A Request Valid Before Failover May Be Invalid Afterward

A mutation passes checks in A at `t0` and routes to execute in B at `t1`. Meanwhile:

- User permissions were revoked.
- Invoice amount changed.
- Document moved tenants.
- Approval was canceled.
- Legal hold applied.
- Workload grant expired.
- Idempotency key already bound a different intent.

### Mandatory Rechecks

1. Authorization at request receipt.
2. Execution-time authority/approval proof under your chosen model.
3. Resource version, tenant, and business invariants.
4. Idempotency and external operation state.
5. Sufficiently fresh policy state in the executing region.
6. Permission to **return results or mint signed URLs** upon completion.

### Anti-Pattern: Keeping a Forever-True `authorized` Boolean

```ts
// INTENTIONALLY WRONG: a boolean from t0 treated as eternal permission at t1.
const job = {
  resourceId: "D1",
  authorized: true,
  createdAt: "old-time"
};

if (job.authorized) {
  await privilegedWorker.exportAnyDocument(job.resourceId);
}
```

For durable authorization, store **authoritative grants with scope, expiry, revocation semantics, and resource bindings**—never a boolean flag written by another service.

## 37. Service-to-Service Failover and Confused Deputy

A reporting service in B receives an RPC from API A or a DR gateway. Mutual TLS or workload tokens authenticate **the calling service**, yet never automatically authorize the **end user**.

### Illustration

```mermaid
flowchart TD
    U[User tenant A] --> A["API service (caller)"]
    A -->|mTLS / workload token| B["Reporting service DR"]
    B --> P{Caller + delegated authority + resource policy}
    P -->|Explicit PERMIT| D[("Scoped tenant data")]
    P -->|DENY / stale / missing| X[No export]
    A -. Not a user admin grant .-> P
```

### Two-Tier Evaluation

- **Immediate workload authorization:** is Service A permitted to invoke B's `report.create`?
- **Business authorization / delegation:** is User U permitted to export Tenant A's report `R1`? Does the delegated token/capability hold valid issuer, audience, action, resource, and TTL?

System-owned jobs need dedicated operation classes and service grants—never fake "User U is authorized" when no user grant exists.

### Prevent Wrong-Audience Token Forwarding

An access token minted for API A must not be accepted by Service B just because its signature validates. Use audience-scoped **delegated/OBO tokens or internal capabilities** with tight scopes, TTLs, and verifiable authority. When IdP/OBO endpoints fail, never swap in a shared admin token.

### DNS / Service Discovery Risks

When DNS fails over to an unexpected endpoint, skipping hostname or `aud` verification can leak tokens to unintended targets. Connection and audience verification must keep holding across re-routing.

## 38. Sample Per-Capability Security Failover Gate

Instead of a single `regionReady=true`, define capability-scoped gates:

```text
Capability: document.export_raw
Region: B

Gate 1: workload identity + route protection match expected config
Gate 2: required policy bundle version available and valid
Gate 3: trusted membership/ACL/deny state meets freshness contract
Gate 4: target resource tenant and classification are authoritative
Gate 5: KMS/storage IAM expected and private
Gate 6: audit/operation state durable under business contract
Gate 7: no unresolved split-brain/fencing conflict for mutation
Gate 8: negative authorization probes pass

If any mandatory gate cannot be verified:
  do not enable document.export_raw
  surface explicit degraded/unavailable status
```

### Liveness Is Not Full Health

If a gate fails, the app can stay alive serving **public help pages** while blocking `document.export_raw`. Use **per-class readiness** and selective routing instead of an all-or-nothing toggle.

### Beware Single-Probe Readiness

A positive `PERMIT` smoke test on a test user can pass while cross-tenant `DENY` is broken. Security gates require both **positive and negative probes**, inspecting policy/IAM/RLS versions without relying solely on one hardcoded allow rule.

### Test Probes Also Follow Least Privilege

Accounts running readiness/security checks are not shared system admins. Give probes access strictly to dedicated synthetic test/sentinel resources so dashboard operators cannot pivot through probe credentials into customer data.

## 39. Decision Matrix for Common Incidents

| Incident | Permitted Behavior | Behavior to Avoid |
|---|---|---|
| API A dies; B has complete policy/ACL and identity | Route to B after security gate | Bypass PEP to improve RTO |
| PDP A dies; PDP B has accurate state and valid trust | Evaluate in B under valid policy | `catch { return true }` |
| Both PDP A and B unavailable | Block protected actions needing new `PERMIT`; serve policy-approved public data | Allow whenever no `DENY` seen |
| B holds ACL older than confirmed revocation | Block actions needing freshness; restore authority | Use stale `PERMIT` to satisfy SLO |
| B lacks new JWKS key | Fetch from trusted source or require re-auth | Disable signature/audience validation |
| B lacks KMS decrypt permission | Deny decryption; fix IAM/KMS | Flip bucket public or drop encryption |
| B DB role has `BYPASSRLS` | Mark unready and fix role/migration | Serve private data with privileged role |
| Queue replays old job | Verify job authority, version, idempotency | Trust `authorized=true` flag |
| Split-brain between A and B | Fencing/quorum/suspend risky writes | Let both update grants freely |
| Audit sink unavailable | Follow durable audit/operation contract | Drop mandatory audits to write roles |
| Backup restore holds old permissions | Reconcile revocations/ACLs and gate traffic | Open traffic right after restore |
| Post-failover traffic surge | Admission, rate limits, bulkheads, bounded retries | Disable authz/cache scopes for throughput |
| Break-glass needed | Audited/TTL/approved privileged workflow | Auto-fallback to admin credentials |
| Cached `ALLOW` expires | Re-evaluate or deny | Extend `ALLOW` indefinitely on PDP outage |
| Job finished yet HTTP response lost | Query operation with authz; idempotent replay | Mint fresh payment/export ignoring outcome |

This is a decision framework; **each product requires risk-tailored policies**, especially for strict revocation timing and highly sensitive datasets.

## 40. Gherkin — Testing Authorization Preservation Across Failover

```gherkin
Scenario: Failover does not open cross-tenant access
  Given user U belongs to tenant A and not tenant B
  And document D2 belongs to tenant B
  And region B is on standby
  When region A fails and traffic shifts to B
  And U requests reading D2 with a valid ID
  Then B returns zero content or private metadata for D2
  And no signed URL for D2 is issued

Scenario: PDP failure does not turn into ALLOW
  Given region B cannot evaluate the document.share policy
  When user U requests sharing D1 via B
  Then no share grant or notification is created
  And the system returns a safe error instead of default access

Scenario: Stale revocation makes standby region unready for sensitive action
  Given U's document.export_raw permission was revoked in A
  And B lacks sufficiently fresh state evidence per policy
  When B is selected to process U's export
  Then B neither exports the file nor returns private data
  And the export_raw capability stays marked unready until verified

Scenario: Region B must reject wrong-audience tokens
  Given a validly signed token intended for service X
  When caller sends that token to service Y in B
  Then Y rejects the token as identity/authority for sensitive actions
  And no fallback skips signature or audience verification

Scenario: Snapshot restore does not resurrect revoked role
  Given an old backup contains an admin grant for user U
  And the grant was revoked after the backup timestamp
  When the backup is restored into B
  Then security readiness for role.grant_admin fails
  And this capability reopens only after reconciling revocation state with authority
  And U does not gain admin merely from the old snapshot

Scenario: Standby worker does not use system-admin fallback
  Given tenant A export job J lacks a valid authorization grant
  And the primary policy service is unavailable
  When DR worker in B picks up J
  Then the worker does not use a service admin token to export
  And creates zero unauthorized output files

Scenario: Idempotency during failover prevents duplicate payments
  Given payment operation P1 was sent to provider in A
  And external outcome remained unknown before failover
  When worker B picks up P1 again
  Then the worker reconciles or uses the stable provider operation reference
  And never creates a second logical payment outside contract

Scenario: Direct regional endpoint does not bypass object authorization
  Given region B exposes an endpoint serving document D1
  And user U is unauthorized to read D1
  When U calls regional endpoint B directly instead of global gateway
  Then B returns zero private data
  And never trusts role/tenant headers self-asserted by U

Scenario: Split-brain prevents two writers from granting permissions
  Given A and B lose connectivity
  And only one writer holds authority under fencing/quorum contract
  When the unauthorized writer attempts granting an admin role
  Then the mutation is blocked by the authority enforcer
  And zero unauthorized grants commit

Scenario: Standby object storage stays private
  Given D1 belongs to tenant A and region A storage is disrupted
  And client lacks document.download on D1
  When downloads route to the standby bucket
  Then client cannot read the object via API, CDN, or public URL
  And storage policy never switches to public read

Scenario: Public fallback serves only published public data
  Given a PUBLISHED article marked public per policy
  And a DRAFT document containing private content
  And region B runs in degraded mode
  When an anonymous client requests both
  Then only the permitted public content may return
  And the private draft is never returned as fallback

Scenario: Authorizing a new resource version rejects stale ACLs
  Given D1 moved from tenant A to tenant B at version 22
  And region B holds only the version 21 ACL
  When a tenant A user requests reading D1 in B
  Then B does not use version 21 ACL to serve D1 version 22
  And the request is denied or awaits authoritative state

Scenario: Recovery operator executes only authorized tasks
  Given operator O is authorized to promote region B
  And O lacks document.read_all
  When O completes promotion
  Then O gains zero implicit permission to read all records
  And any break-glass grant uses separate workflow, scope, TTL, and audit

Scenario: RLS drift blocks the failover gate
  Given region B's DB role holds row-level security bypass out of contract
  When readiness checks for private document traffic run
  Then B is not marked ready for private document reads
  And production traffic stays blocked until effective permissions are fixed
```

These scenarios define **behavioral criteria**; implementations must verify real state in DBs, IAM, caches, files, and providers—not just HTTP status codes.

## 41. Negative Test Matrix and Side-Effect Inspection

| Test Category | Injected Input / Fault | Mandatory Observations |
|---|---|---|
| Cross-tenant | User A accesses B's object after DNS failover | Zero bytes, metadata, or links |
| Unknown permission | Role/action new in A only | B grants no default permission |
| Revocation replication | A acked revocation, B lagging | B never `PERMIT`s freshness-sensitive actions |
| PDP failure | PDP timeout, network partition | Zero mutations or private leaks |
| Cache failover | B cache holds expired `ALLOW` | Never reused out of scope |
| JWT/JWKS | Wrong issuer/audience/`kid`/`exp` | Zero unauthorized authentication |
| Key rotation | B fails fetching new key | Never disables crypto validation |
| Session failover | B session store misses session | Zero default admin/tenant |
| Resource move | D1 switches tenants, stale ACL | Cannot read via old tenant |
| DB role | Unexpected `BYPASSRLS`/superuser | Security gate blocks private traffic |
| RLS session | Missing/mismatched tenant context | Reads zero rows of other tenants |
| Bucket policy | Public DR bucket or wrong prefix | Gate fails; zero object exposure |
| Signed URL | Stale/expired URL from cache | Never reissues out-of-scope capability |
| Worker grant | Expired/unauthorized job | Creates zero exports/refunds/grants |
| Queue replay | Duplicates post-failover | Never multiplies effects out of contract |
| Split-brain | Both regions try grant/revoke | Fencing/quorum blocks unauthorized writer |
| Backup restore | Snapshot recreates revoked role | Quarantined until reconciled |
| Break-glass | Support user triggers admin bypass | Zero `PERMIT` outside workflow |
| Audit outage | Mandatory audit fails to write | Zero unauthorized/unaudited side effects |
| Recovery overload | PDP/DB lags under traffic spike | Never disables PEP; applies quotas/backpressure |
| Direct endpoint | B called bypassing Gateway | Object/tenant authorization still enforced |

### Verify Beyond HTTP Responses

Asserting `403` is not enough. Inspect:

- Database: zero unauthorized role/grant/state changes.
- Queue/outbox: zero enqueued tasks capable of unauthorized effects.
- Object storage: zero public files or unbounded signed URLs.
- Provider sandbox: zero duplicate payments, refunds, or provisions.
- Audit: accurate decision, `policyVersion`, region, and reason codes.
- Cache: zero `ALLOW`s stored across different tenants/roles/versions under shared keys.
- IAM/RLS: verify effective permissions, not just code paths.
- Control plane: old primary blocked from writes post-promotion.

## 42. Time-Window Fault Injection

Proving failover preserves permissions requires injecting faults at sharper points than "kill a pod and ping health."

### Essential Fault Points

```text
A. Region A dies before revocation is persisted.
B. A commits revocation yet crashes before acking caller.
C. A acks revocation while B has not replicated yet.
D. B holds new policy alongside stale resource/ACL.
E. B holds new resource alongside stale policy/deny.
F. Both A and B lose PDP while data APIs stay up.
G. JWKS rotates while B is disconnected.
H. KMS secret rotates while B holds only the old key.
I. Token is revoked while job sits waiting across failover.
J. Worker process crashes right after external provider commits.
K. Broker redelivers message due to dropped ack.
L. Object storage bucket policy in B differs from A.
M. B connects with database superuser instead of app DB role.
N. A/B split-brain where both think they are primary.
O. Backup snapshot restored from before a user was disabled.
P. DR operator promotes B without permission to read user data.
Q. Security audit service fails right as an admin grant is requested.
R. Client calls regional endpoint directly, bypassing gateway.
S. Region B returns cached ALLOW for mismatched role/action.
T. Load balancer sends traffic to B before readiness gate.
U. 10x recovery traffic overloads PDP.
V. Region A reconnects; conflicting grant/revoke needs reconciliation.
W. New policy config deployed only to Region A.
X. Region A workload token sent to wrong-audience Region B endpoint.
```

### For Every Fault, Record

1. Which actions remained allowed?
2. Which actions stopped due to missing permission evidence?
3. Which policy/resource/revocation versions took effect?
4. Did any action execute under stronger-than-normal credentials?
5. Were there stale `ALLOW`s, replays, double operations, or cross-tenant responses?
6. How long did readiness/security gating take?
7. Did actual RTO include waiting on security gates?
8. What operator intervention and auditing occurred?
9. Upon recovery, were replicas reconciled before accepting writes?
10. Do traces/metrics verify invariants without leaking secrets?

## 43. What Should Be Measured During Failover?

Observe availability and security metrics **side by side**.

| Metric | Meaning |
| --- | --- |
| Time to route B | Duration of traffic routing failover |
| **Time to security-ready B** | Duration until ready to serve protected traffic safely |
| Policy bundle version per region | Detects configuration drift |
| Grant/revoke epoch and replication lag | Alerts on stale permissions |
| PDP `PERMIT/DENY/INDETERMINATE` rates | Separates policy errors from valid denials |
| Missing attribute/policy rate | Detects incomplete authorization state |
| Cache `ALLOW` age/TTL/invalidations | Tracks stale decisions |
| BOLA/cross-tenant denial probes | Continuously verifies boundaries |
| DB effective role/RLS checks | Detects privileged fallbacks |
| Workload identity/audience failures | Detects token validation drift |
| Active/expired break-glass grants | Prevents lingering emergency privileges |
| Recovered job replay count | Gauges duplicate risk |
| `UNKNOWN` operations / reconciliation lag | Tracks uncertain side effects |
| `202` accepted vs. durable job count | Catches dropped promised jobs |
| Audit delivery lag | Tracks evidence completeness |
| Control-plane fence/leader epoch | Detects split-brain |
| Security-gate failed capabilities | Pinpoints exactly which capabilities stay blocked |
| Protected goodput and error rates | Confirms usable availability remains safe |

### High-Confidence Warning Signals

- `PERMIT` rate jumps while PDP errors also spike.
- Region B accepts private traffic while policy epoch lags below threshold.
- Revoked users' tokens/sessions still get `PERMIT` in B out of contract.
- API returns `200` on cross-tenant negative probe objects.
- DR workers switch to an `admin` service account.
- Standby object storage develops unintended public access.
- Old Region A commits grants after B promotes.
- Audit gaps coincide with successful privileged mutations.

Keep raw tokens/PII out of metric labels. Traces and audits may store scoped resource references per role.

## 44. DR Rehearsals Across Three Difficulty Scenarios

### Scenario 1 — B Has Complete State and Can Fail Over Safely

**Given:** A fails; B holds accurate policy bundles, sufficiently fresh revocation state, valid DB roles/RLS, and valid trust material.

**Expected:** B passes readiness gates; valid users access authorized data; unauthorized users are rejected. Route time and security-ready time are measured separately.

**Evidence:** Negative probes across tenants, fields, and actions; audited decisions; effective IAM/RLS checks; zero unplanned admin paths.

### Scenario 2 — Revocation Just Committed, B Has Not Synced Yet

**Given:** Admin received revocation confirmation; B still holds pre-revocation cache/ACL; A fails.

**Expected:** Actions needing instant revocation **must not `PERMIT` in B** until sufficient authority/freshness exists. API may return temporary errors without leaking private data.

**Evidence:** Tests proving zero leaked data or side effects—not just PDP error logs. Review freshness rules and conflict handling.

### Scenario 3 — Split-Brain Plus Worker Replay

**Given:** A/B lose connectivity and both try accepting writes; a refund job succeeded at the provider before local state persisted; queue redelivers in B.

**Expected:** Fencing blocks the old writer; B creates zero duplicate refunds out of contract; role grants/revocations are not merged blindly; security owners audit/reconcile before opening full traffic.

**Evidence:** Provider sandbox effect counts, job IDs, policy/grant epochs, fencing terms, audit trails, and reconciliation logs.

### Acceptance Review

Never write just "DR drill passed." Record:

- Which capabilities stayed served vs. blocked.
- Reasons and evidence behind permission decisions.
- Measured state lag between regions.
- Successfully proven invariants and residual risks.
- Remediation items and owners.

## 45. Sample ADR: Failover Preserving Authorization

```text
Title:
  Security-gated cross-region failover preserves authorization.

Context:
  Multi-tenant SaaS running active-passive across regions A and B.
  Traffic routes to B when A becomes unavailable.
  ACLs, roles, revocations, and business data may replicate with lag.
  Jobs, JWTs, KMS, and object storage exist in both regions.

Security invariants:
  - No action without an explicit valid PERMIT at enforcement point.
  - Region switch does not widen tenant/resource/action scope.
  - Revoked high-risk grants cannot become active due to stale state.
  - Missing/indeterminate PDP does not trigger admin fallback.
  - Private storage remains private after region switch.
  - Backup restore cannot silently resurrect privileged grants.
  - Split-brain writers cannot both modify protected state.
  - Retry/replay does not create unauthorized duplicate effects.

Decision:
  - Introduce capability-specific security readiness gates.
  - Protect PEP in target service, not only edge/gateway.
  - Version/verify policy bundles, grant epochs, and trust material.
  - Define per-action freshness and revoke semantics.
  - Route high-risk operations only to a region that meets
    policy/resource consistency requirements.
  - Maintain trusted token/JWKS/issuer/audience checks in DR.
  - Preserve DB roles/RLS, IAM, KMS, bucket/queue ACL parity.
  - Use durable job/operation state with scoped authorization.
  - Apply fencing/quorum authority for protected writes.
  - Quarantine restore until revoke/state reconciliation passes.
  - Separate privileged DR control plane from user data plane.
  - Audit grant/revoke/failover/break-glass and negative probes.
  - Test partition, stale cache, key rotation, DR restore, and replay.

Alternatives:
  A. Allow all protected traffic if PDP is unavailable.
  B. Trust an old cache PERMIT without freshness contract.
  C. Stop all services in every kind of incident.
  D. Gate protected capabilities and permit only verified
     authority, with documented degraded public functions.

Chosen:
  D. A/B expose unauthorized data and effects.
  C may be unnecessarily disruptive for clearly public content.
  D preserves security invariants with capability-level tradeoffs.

Tradeoffs:
  RTO for sensitive functions may exceed routing failover time.
  More coordination/quorum/replication and testing effort.
  Some grants might be temporarily denied despite being valid.
  More complex runbooks and observability requirements.

Residual risks:
  Revocation immediacy may be impossible during authority partition.
  Provider side effects may remain UNKNOWN until reconciliation.
  Different resource classes may have bounded-staleness exceptions
  that require explicit product/security approval.

Acceptance:
  Stale revoke cannot permit high-risk action on B.
  Missing PDP/JWKS/ACL does not produce a protected PERMIT.
  Direct B endpoint still denies cross-tenant access.
  DB RLS/IAM/storage negative probes match required semantics.
  Privileged recovery credentials do not widen user operations.
  Queue replay/restore does not create unauthorized duplicate effect.
```

Real ADRs must name **policy owners, which rights require instant revocation, authoritative sources, freshness proofs, recovery targets, gate measurements, and accepted or open scenarios**. Never use `"multi-region ready"` in place of test evidence.

## 46. Failover Runbook Preserving Permissions

### Before Failing Over

1. Identify failed region/bottleneck, outage scope, and affected capabilities.
2. Identify current authority for permissions/revocations/policies; assess split-brain risk.
3. Freeze or fence unauthorized writers per designed mechanism.
4. Inspect B's policy version, revocation epoch, and resource/ACL consistency.
5. Verify identity/trust material, JWT validation, and KMS/secrets/IAM.
6. Run negative probes against test roles, tenants, and protected objects.
7. Confirm durable job/operation state, backlogs, and audits.
8. Decide which capabilities qualify to open immediately; log incident ID and owner.

### During Failover

9. Route protected traffic to B strictly per security readiness policy.
10. Never enable `skipAuth`, `publicBucket`, or `adminDbFallback` flags.
11. Cap producer/worker concurrency to avoid recovery overload.
12. Maintain idempotency and reconciliation for `UNKNOWN` jobs.
13. Monitor decisions, cache freshness, cross-tenant probes, and audits.
14. If any gate fails, halt that capability; never patch around it with temporary `PERMIT`.

### After Failover

15. Reconcile confirmed revocations, ACLs, grants, and resource changes.
16. Audit replayed jobs, signed URLs, temporary objects, outboxes, and provider effects.
17. Revoke all emergency operational rights and expire temporary grants.
18. Ensure old A accepts no writes or private traffic until safely rejoined.
19. Record **security-ready** RTO, false denies, and known business impact.
20. Conduct post-incident review: root causes, config drift, propagation latency, added tests.

### Rollback Must Never Lower Security

If B misbehaves, failing back to A is safe only when A actually holds authoritative current state. Never "roll back policies" to a looser version or restore stale permission snapshots just to make positive tests pass again.

## 47. Dangerous Misconceptions

**"Failover means every request keeps succeeding."** Security goals may require denying/deferring protected actions until rights are proven.

**"Gateway verified the JWT, so Service B can skip AuthZ."** Edge authentication does not prove object/tenant/action authority inside services.

**"Replicating the database is enough."** Roles, ACLs, denies, revocations, policies, KMS/IAM, and audits are also critical state.

**"Last cached `ALLOW` works fine when the PDP fails."** Caches go stale, cross scopes, or miss freshness; never extend indefinitely.

**"No `DENY` seen means temporary `PERMIT`."** `NOT_APPLICABLE`/`INDETERMINATE` never authorize execution.

**"Active-active is always better because more regions exist."** Active-active complicates consistency, revocation, and split-brain, demanding strong authority models.

**"Business DB RPO equals overall security RPO."** Authorization state has its own pipelines, consistency rules, and RPO.

**"30-second RTO measured by DNS flip."** Measure readiness of protected operations; routing alone is insufficient.

**"A high local policy epoch proves global sync."** False without authoritative freshness proof.

**"Using `role=admin` in JWTs until `exp` revokes promptly."** Embedded role claims go stale; explicitly define the revocation window.

**"If IdP fails, skip audience/expiry checks."** Creates authentication bypasses right when systems are weakest.

**"Missing session in B? Read user from headers."** Self-asserted headers are never authoritative identities.

**"Booting B with DB superuser is fine temporarily."** Runtime paths bypassing RLS shatter defense in depth.

**"Fall back object storage to public so users still download."** That is a data breach, not valid availability recovery.

**"Break-glass is `catch { systemAdmin() }`."** Break-glass needs dedicated workflows, scope, TTL, auditing, and individual identity.

**"Queue message `allowed=true` was already checked by A."** B must verify trusted jobs/grants and execution-time policy per contract.

**"An idempotency key grants read rights to the operation."** Keys bind intent; still enforce authorization when reading status and results.

**"Backup restore succeeded, so user grants are right."** Snapshots can resurrect revoked privileges; enforce quarantine and reconciliation.

**"Revoke then grant: higher timestamp always wins."** False under split-brain or missing authority/approvals.

**"Negative probes aren't needed since `PERMIT` smoke tests passed."** `PERMIT` tests never prove `DENY` holds across actions or tenants.

**"Under heavy load, drop auditing and RLS to hit SLOs."** Turns availability incidents into confidentiality/integrity breaches.

**"One pre-deploy QA pass is enough."** DR environments drift over time; re-test periodically and check effective permissions.

## 48. Scenario Exercises

### Scenario A — Stale Permission Cache in DR Region

Admin revokes U's read access to D1 at 09:00; B holds only a cached `ALLOW` from 08:58. A dies at 09:01.

*Task:* identify risks, freshness contract, B's behavior, proof of revocation propagation, and data-exfiltration tests.

### Scenario B — Divergent Policies

A runs policy v42 blocking `RESTRICTED` exports; B stays on v40 allowing tenant admins to export everything.

*Task:* design signed policy bundles, `minRequiredVersion`, readiness gates, safe policy rollbacks, and negative tests.

### Scenario C — DR Database Running as Superuser

Post-restore, the API hits DB permission errors; DevOps swaps in `postgres` as the runtime credential while keeping controller authz.

*Task:* list RLS/bypass risks, propose scoped DB roles, inspect effective grants, tenant context, and unblocking criteria.

### Scenario D — Worker Continues Post-Revocation

An export job created while U held access runs in B two hours later after U's role was revoked.

*Task:* compare recheck-at-execution vs. durable scoped grants, define time/tenant/resource bounds, and secure output URL authorization.

### Scenario E — Split-Brain Conflicting Role Grants

A and B stay active during a partition. A revokes admin while B grants admin to the same user.

*Task:* define sources of truth, fencing/quorum semantics, preventing naive last-write-wins, and reconciliation runbooks.

### Scenario F — JWT Rotation While Region A Is Down

IdP issues tokens signed with `kid=new`; B only caches `kid=old`. Operations wants to disable signature checks.

*Task:* design trusted JWKS failover, rotation overlap, handling unverifiable tokens, and tests for expired/wrong-audience tokens.

### Scenario G — Restoring from an Older Backup

A 12-hour-old snapshot contains a `read_all` service account revoked 6 hours ago.

*Task:* identify resurrected privileges, security-authority restore plan, auditing, quarantine, and data-API reopening gates.

### Scenario H — Standby Gateway Skips Policies

Global gateway enforces object authz, yet direct calls to regional host B return raw documents.

*Task:* identify trust boundaries, network exposure, use-case PEPs, and tests hitting direct gRPC/REST paths.

### Scenario I — CDN and Signed URLs

Private files in A download only via policy-enforced APIs; B falls back to URLs from a publicly readable bucket.

*Task:* design storage IAM parity, URL TTL/scopes, revocation, and anonymous/cross-tenant negative probes.

### Scenario J — Audit Pipeline Down

During DR, an operator must grant emergency admin rights while the audit sink is unreachable.

*Task:* define mandatory audit contracts, durable outboxes, refusal conditions, and evidenced break-glass workflows.

### Scenario K — Revocation RPO Mismatch

DR docs cite 1-minute RTO and 5-minute business data RPO, while permission-replication RPO is unmeasured.

*Task:* identify missing requirements, classify risky actions, pick freshness strategies, and define acceptance criteria.

### Scenario L — API Errors After Creating Side Effects

Region A creates a payment intent then dies; B receives the retry and misses the operation due to replica lag.

*Task:* design stable `operationId`, idempotency/reconciliation, zero duplicate payments, and authorization checks in B.

### Scenario M — Weakening TLS During Recovery

Region B lacks a matching-hostname certificate. Automation sets `rejectUnauthorized=false` to call internal policy services.

*Task:* analyze server identity spoofing, trust chains, cert provisioning, fail-secure behavior, and DNS/hostname failover tests.

### Scenario N — Document Changes Tenants Mid-Failover

D1 moves from Tenant A to B at resource version 22, while Region B's cache still maps Tenant A's ACL at version 21.

*Task:* design resource/ACL version consistency, cache invalidation, and conditional reads/projections.

## 49. Review Checklist: Failover Without Losing Authorization

1. Do all sensitive capabilities enforce a **PEP at execution time**, not only at UI/gateways?
2. Does the DR region validate token issuer, audience, signature, expiry, and workload identity accurately?
3. Are `catch { return true }` and default-admin fallbacks eliminated on PDP failures?
4. Do `NOT_APPLICABLE`/`INDETERMINATE` block side effects requiring `PERMIT`?
5. Do resource/tenant/field/action policies enforce identically across every entry point?
6. Are direct regional hosts, gRPC, GraphQL, WebSockets, jobs, and admin APIs protected?
7. Is there a full inventory of identities, roles, ACLs, revocations, policies, grants, sessions, and trust material?
8. Do RPO/RTO account for **authorization state and security readiness time**?
9. Are freshness and revocation semantics defined per action/risk class?
10. Can a revoked user get `PERMIT` via stale `ALLOW` caches in Region B?
11. Do cache keys bind principal, tenant, action, resource, and versions?
12. Are expired `ALLOW` caches denied rather than extended during outages?
13. Are policy versions and deny-combining semantics identical across all regions?
14. Do policy bundles and `minRequiredVersion` have clear authority and verification?
15. Do resource owner/tenant/classification and ACLs sync per contract?
16. Are `PERMIT`s blocked when metadata and ACL versions mismatch?
17. Does split-brain handling enforce fencing/quorum/authority to block stale writers?
18. Is the old region blocked from writing once the new region promotes?
19. Have JWKS/CA/KMS/secret rotations been rehearsed while the primary region is down?
20. Are TLS, signature, expiry, and audience checks preserved rather than skipped for speed?
21. Does B's app runtime hold least-privilege DB rights rather than superuser/`BYPASSRLS`?
22. Are RLS and DB-pool tenant contexts verified via negative probes?
23. Do B's buckets, CDNs, and backup storage enforce proper private IAM/policies?
24. Do signed URLs/capabilities enforce scopes/TTLs without out-of-scope replay?
25. Can DR workers read only trusted jobs, queues, and scoped resources?
26. Do jobs facing revocation/expiry enforce rechecks or valid durable grants?
27. Do DLQ/queue replays and duplicate webhooks create zero unauthorized/duplicate effects?
28. Do idempotency stores, operation state, and outboxes/inboxes recover safely?
29. Do snapshot restores reconcile revocations, disabled accounts, and policy changes?
30. Are restored old admin roles or security grants prevented from immediate traffic exposure?
31. Do audits, grant/revoke events, and operation evidence remain available per policy?
32. Do failover operators hold minimal control-plane rights separate from reading private data?
33. Does break-glass enforce MFA, scope, TTL, approval, auditing, and post-incident revocation?
34. Are security readiness gates per-capability rather than just HTTP `200` health?
35. Do both positive and **negative authorization probes** run in the DR region?
36. Are policy/revocation replication lag measured and stale `PERMIT`s alerted?
37. Do alerts detect PDP timeouts paired with anomalous `PERMIT` spikes?
38. Are cross-tenant reads, role changes, exports, payments, storage, and workers tested during failover?
39. Have key rotation, split-brain, stale caches, and backup restores been rehearsed?
40. Have direct Region B endpoints been tested for middleware/policy bypasses?
41. Do runbooks preserve fail-secure policies when authority is lacking?
42. Are sensitive capabilities selectively paused rather than switching to allow-all?
43. Can the control plane recover without granting broad access to user data?
44. When Region A returns, do reconciliation and fencing run before re-enabling writes?
45. Does the ADR document **revocation guarantees**, residual risks, and RTO trade-offs?

## 50. Takeaways

- **Failover without losing authorization** means shifting regions, services, caches, or data sources **must never widen access beyond policy**.
- **Successful traffic routing is not enough.** Standby regions must achieve capability-level security readiness before serving.
- **Authentication differs from authorization**: valid token signatures, mTLS, or service accounts never prove user permission on specific objects/tenants.
- **Execute only on explicit `PERMIT` backed by valid authority, freshness, and scope.** PDP timeouts, missing state, and `INDETERMINATE` never become `ALLOW`.
- **Revocations are state that must recover accurately.** RPO/RTO cover ACLs, roles, denies, revocations, policies, and trust material—not business DBs alone.
- **Stale `ALLOW`s are uniquely dangerous.** Cache TTLs, versions, epochs, and consistency must satisfy revocation requirements; local epochs never prove global latest state.
- **Split-brain requires fencing/authority.** Never let partitioned regions grant and revoke privileges independently and merge by arbitrary timestamps.
- **DR IAM, DB, RLS, KMS, and storage must preserve equivalent privilege bounds.** Never trade superusers, public buckets, or disabled cert checks for availability.
- **Workers, retries, and replays need both idempotency and authorization.** Jobs valid at creation do not stay authorized to run or publish files forever.
- **Backup restores can resurrect revoked privileges.** Enforce quarantine and security reconciliation whenever evidence is incomplete.
- **Break-glass is an audited, governed workflow**, never a catch block invoking admin on policy errors.
- **Tests must prove zero unauthorized side effects or leaked data**, covering direct regional endpoints, negative probes, and faults timed right around revocations and commits.

When reviewing any DR architecture, ask: **"If we just revoked a sensitive privilege, and an instant later the primary region partitions while the standby holds only stale caches/backups, what stops the standby from permitting the action we just banned?"** The answer must rest on **authoritative sources, freshness semantics, non-bypassable PEPs, security-gated failover, and evidenced fault testing**—never faith that "standby runs the same code."
