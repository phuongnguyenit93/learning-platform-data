# Log policy version — Recording policy versions in authorization logs

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision must evaluate **subject, action, resource, and context**. Learners practice RBAC, ABAC, object-level and tenant permissions, server-side authorization checks, policy management, and auditing access vulnerabilities. **Log policy version**, part of the **Logging** chapter, explains why **every important decision needs evidence of the policy actually used** and how to record that evidence accurately enough for investigation, testing, and reconciliation.

For example, on Monday policy `invoice-policy` revision 17 allowed any `finance_manager` to approve invoices in the tenant. Revision 18 added a rule prohibiting invoice creators from approving their own invoices (separation of duties, SoD). When Bob still manages to approve an invoice he created, a log showing only `Permit` without a policy version leaves investigators guessing: was a service still running v17, did v18 have a bug, were role/owner attributes stale, had a cached decision not expired, or did the API take another bypass path?

**Log policy version** means recording the stable identifier, version, and where appropriate **digest** of the policy set/logic **actually evaluated** by the PDP or engine for a specific decision. For a request passing through multiple checkpoints, multiple decision records may exist, each with a different policy set. `deployedPolicyVersion=18` on a dashboard **does not replace** `evaluatedPolicyVersion=17` evidence inside the decision log.

> **Core principle:** Record the exact **policy actually used at decision time**, together with the corresponding subject, action, resource, tenant, outcome, and permission data sources. Never infer the evaluated version from "the latest version", a current environment variable, or a client-supplied header. `Permit`, PEP enforcement, and business commit are **three distinct events**.

All TypeScript/SQL code, policy names, versions, timestamps, and thresholds in this lesson are **illustrative examples**, not a specific product's contract. Requirements for retention, security, clocks, and consistency must be defined according to the real system's policies and threat model.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain why policy version must be logged in every critical authorization decision.
2. Distinguish **policy definition version**, **bundle digest**, **rule ID**, **evaluator version**, **permission facts revision**, **cache version**, and **business state version**.
3. Design log schemas for `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, cache hits, step-up authentication, and mandatory obligations.
4. Distinguish **required**, **available**, **active**, **evaluated**, and **committed** versions during rollouts.
5. Log decisions at each PEP/PDP across gateway, microservices, and workers without overwriting decision provenance.
6. Investigate policy skew, stale caches, delayed revocations, and tenant/object-level bugs using verified references.
7. Connect decision records with an audit outbox/transaction, avoiding logging `COMMITTED` before the business commit.
8. Protect sensitive information in decision logs, prevent log injection, and control log read/export access.
9. Write tests verifying that the logged version **actually matches the engine that evaluated**, including under concurrency and fault injection.

## 2. Real-world problem: logging "allow" is not enough to explain

Consider the request:

```http
POST /api/tenants/org_a/invoices/invoice_a7/approve
Authorization: Bearer <redacted-token>
Content-Type: application/json

{}
```

Weak log:

```text
2026-11-28 10:00:01 INFO invoice approve allowed user_bob
```

Missing information:

- Which identity, actor, or workload was Bob authenticated as?
- Which action was evaluated: `invoice:approve` or merely `invoice:update`?
- Does `invoice_a7` truly belong to `org_a`?
- Which policy set and revision did the PDP use; was a new deny rule present?
- Which membership/ACL/owner/status revisions applied?
- Did the result come from fresh evaluation or a stale cached Permit?
- Which service enforced it, and was business state committed?

Better log:

```json
{
  "eventType": "AUTHZ_DECISION",
  "decisionId": "dec_a17",
  "requestId": "req_901",
  "actorId": "user_bob",
  "workloadId": "invoice-service",
  "tenantId": "org_a",
  "action": "invoice:approve",
  "resource": { "type": "invoice", "id": "invoice_a7", "version": 17 },
  "effect": "Deny",
  "policy": {
    "bundleId": "invoice-authorization",
    "revision": 18,
    "digest": "sha256:<digest-derived-from-immutable-bundle>",
    "evaluatorVersion": "authz-engine-5.2",
    "matchedRules": ["deny-self-approval"]
  },
  "facts": {
    "membershipRevision": "org_a/user_bob/81",
    "resourceAclRevision": "invoice_a7/42"
  },
  "decisionSource": "EVALUATED",
  "reasonCode": "SEPARATION_OF_DUTIES",
  "occurredAt": "2026-11-28T10:00:01Z"
}
```

This is an **example schema** without a real signature. `digest` must be computed from an immutable bundle and never hold a placeholder string in production. `matchedRules` should only contain allowlisted identifiers; never log raw policy expressions or personal data inspected by rules.

## 3. Distinguishing policy version from other version types

| Field | Meaning | Example | Do not infer |
| --- | --- | --- | --- |
| **policyBundleId** | Namespace/rule set used | `invoice-authorization` | Never use bare `18` without a namespace |
| **policyRevision** | Release sequence within the same namespace | `18` | Does not include membership revision |
| **policyDigest** | Content fingerprint of the evaluated bundle | SHA-256 of canonical artifact | Does not by itself prove publisher authority |
| **evaluatorVersion** | Engine version parsing and executing rules | `engine-5.2` | Does not replace policy version |
| **ruleId/ruleRevision** | Specific rule influencing outcome | `deny-self-approval` | Insufficient if combining algorithm also matters |
| **membershipRevision** | Principal's role/grant revision in tenant | `org_a/Bob/81` | Does not replace ACL/resource revision |
| **resourceAclRevision** | Object grant/relationship revision | `invoice_a7/42` | Does not prove current status/owner |
| **tenantRevision** | Tenant state/policy revision | `org_a/26` | Not synonymous with policy bundle |
| **resourceVersion** | Business state used | `invoice_a7/v17` | Does not prove authority at commit |
| **sessionAssuranceRevision** | MFA/assurance/session updates | `session_89/v3` | Does not prove user is permitted to approve |
| **decisionCacheRevision** | Cache version/key/entry, if any | `cache-entry-72` | Not a policy source of truth |
| **applicationBuild** | Application deployment build | `invoice-svc build 2026.11.28` | Does not necessarily match active policy |

**Rule:** Counters live in different namespaces. Never compare `policyRevision=18` against `membershipRevision=81` with a greater-than operator to conclude "policy is fresh enough". Even when every revision is logged, reads from multiple PIPs at different moments may not form a consistent snapshot; **consistency guarantees** must be expressed separately.

## 4. What is "Version" when policy is not in a single file?

In practice, a decision may combine multiple sources:

```text
Policy set: invoice-authorization revision 18
    |
    +-- RBAC: finance_manager role rule revision 6
    +-- ABAC: amountLimit/assurance rule revision 9
    +-- Object/SoD: deny-self-approval revision 2
    +-- Tenant: tenant-suspension rule revision 4
    +-- Combining: deny-overrides version 1
```

If the engine packages **all rules and the combining algorithm** into a signed immutable bundle, `bundleId/revision/digest` can serve as primary policy definition evidence. If the engine loads rules from multiple independent sets, logs may need **policySetReferences** (a manifest) listing sub-bundles and combining order.

Never simply log "v18" when the request actually evaluated with:

- Base policy v18 plus tenant override v4.
- Feature flags enabling specialized rules with their own revisions.
- Legacy rules hardcoded in a microservice.
- A cached decision produced by engine v17 while the process now runs v18.

**Effective policy version** must be defined by contract: e.g., a digest of the **evaluated policy closure/manifest**, plus component versions. Avoid fabricating a single synthetic revision string from unordered inputs.

## 5. Running example: gradual rollout of an SoD rule

Setup:

```text
Tenant org_a:
  Alice: invoice_creator, creator of invoice_a7
  Bob: finance_manager, limit 50M VND
  invoice_a7: submitted, creator=Bob, amount=12M VND

Tenant org_b:
  Lan: finance_manager@org_b
  invoice_b9: private to tenant B

Policy v17:
  Allow invoice:approve if finance_manager@tenant and within limit

Policy v18:
  Keep v17 rule
  + Deny if actor == resource.creator (maker-checker)
```

Three components exist:

- `gateway` has loaded v18.
- `invoice-service-replica-a` has loaded v18.
- `invoice-service-replica-b` still has v17 due to delayed update propagation.

If a request goes directly to replica B, it may `Permit` even though replica A would `Deny`. Logs must show:

```text
requested/required revision = 18
active revision at replica B = 17
evaluated revision = 17
decision = Permit
enforcement = should block because required revision not met
```

**A log entry with `deployedRevision=18` from the gateway cannot substitute for `evaluatedRevision=17` at replica B.** The gateway may deny typical external requests, yet workers or internal RPCs bypassing the gateway can still reach B. Every PEP must enforce per its own risk and consistency contract.

## 6. Three distinct versions in a single decision

At minimum distinguish:

1. **Required policy revision:** minimum revision per authority/fence that the action must satisfy, e.g., v18.
2. **Active policy revision:** revision currently selected by the engine instance, e.g., v17.
3. **Evaluated policy revision:** revision the engine **actually used for this specific decision**, e.g., v17.

Add two more concepts when needed:

4. **Available/staged revision:** bundle downloaded but **not yet activated**; never use as evaluation evidence.
5. **Committed policy revision:** when policy updates themselves are transactional, the revision committed in the policy registry/PAP; does not imply all replicas have applied it.

| Case | Required | Active | Evaluated | Security action |
| --- | ---: | ---: | ---: | --- |
| Properly synchronized | 18 | 18 | 18 | Continue checking business/facts |
| Lagging replica | 18 | 17 | 17 | Do not `Permit` high-risk below fence |
| New bundle staged | 18 | 17 | 17 | Do not log evaluated 18 |
| Stale cache after activation | 18 | 18 | 17 (cache origin) | Check cache validity/invalidation; do not claim evaluated 18 |
| Approved policy rollback | 19 | 19 | 19 | Log new revision; artifact may carry v17 semantics |
| Stale PIP role/ACL | 18 | 18 | 18 | Still insufficient fact freshness; Indeterminate/guard |

**Policy rollbacks should not spoof old revision numbers.** For example, restore v17 semantics as **revision 19 with its own issuer/digest and audit approval**, preventing a late-arriving v17 update event from looking like a legitimate rollback.

## 7. Timestamps and checkpoints to log

```mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway PEP
  participant P as PDP/Policy engine
  participant I as Invoice Service PEP
  participant D as Invoice DB
  participant L as Audit sink

  C->>G: Request approve invoice_a7
  G->>P: Route-level policy evaluation
  P-->>G: decision g1, policy gate-v7
  G->>I: Verified actor/workload context
  I->>D: Load tenant/resource facts
  I->>P: Object-level policy evaluation
  P-->>I: decision i1, invoice-policy-v18, facts refs
  I->>L: AUTHZ_DECISION (policy actually evaluated)
  I->>D: Conditional business commit + audit outbox
  D-->>I: COMMITTED or CONFLICT
  D-->>L: Commit audit outbox (async delivery)
```

Stages:

| Stage | Log policy version? | What to distinguish |
| --- | --- | --- |
| Gateway route check | Yes, if making an authz decision | Gateway policy set, separate `decisionId` |
| Business PDP evaluation | Yes | Object/tenant/action-specific policy |
| Cached `Permit/Deny` used | Yes, of the **original decision** | Cache hit, origin revision, and validity |
| Step-up/reauth requirement | Yes, if a policy obligation | Assurance requirement; never log OTP |
| Final PEP enforcement | Reference decision and version | `BLOCKED`/`EXECUTION_ALLOWED` |
| DB transaction/outbox | Reference accurate decision and version | `COMMITTED`/`ROLLED_BACK` |
| Async worker action | Yes, for a **new** decision at execute | Never reuse enqueue version as current |
| Audit reconciliation | Store version references being reconciled | Distinguish evidence gaps from policy drift |

**Never use log write time to infer which policy was used.** Between evaluation and log ingestion, a new policy version may have been activated.

## 8. Version source must be the trusted engine/PDP

Three **insufficient** patterns:

```ts
// Wrong 1: client self-reports version.
const usedPolicy = req.headers["x-policy-version"];

// Wrong 2: reading "latest" after evaluation finishes.
const usedPolicy = await registry.getLatestPolicyRevision();

// Wrong 3: app build does not prove local policy bundle.
const usedPolicy = process.env.APP_VERSION;
```

None of these prove what the engine evaluated. In systems with policy hot-reload, **the version must be captured from the exact immutable snapshot/handle held by the evaluator while computing the decision**.

```ts
// Ideal API (illustrative):
const evaluated = await pdp.evaluateWithEvidence({
  subject, action, resource, context
});

await audit.logAuthorizationDecision({
  ...trustedRequestIdentifiers,
  decision: evaluated.effect,
  evaluatedPolicy: evaluated.policySnapshot.identity,
  sourceRevisions: evaluated.evidence.revisions,
  decisionId: evaluated.decisionId
});
```

If the PDP runs remotely, the service must verify the channel/issuer/trust context of the response. Arbitrary JSON from an API stating `revision:18` is not trustworthy evidence if a caller can spoof it.

## 9. Versions should include namespace, digest, and issuer

Example policy identity:

```json
{
  "policySet": "invoice-authorization",
  "revision": 18,
  "bundleDigest": "sha256:<verified-content-digest>",
  "publisherId": "policy-control-plane",
  "engineId": "pdp-invoice",
  "evaluatorVersion": "5.2.0",
  "combiningAlgorithm": "deny-overrides-v1"
}
```

Fields:

- **policySet:** avoids colliding v18 of `invoice` with `document`.
- **revision:** identifies release sequence within the defined scope.
- **bundleDigest:** distinguishes "same revision, different content"; computed from the actual canonical/immutable artifact.
- **publisherId:** traces policy authority; requires trustworthy provenance.
- **engineId/evaluatorVersion:** identifies which evaluator interpreted rule semantics.
- **combiningAlgorithm:** especially vital when multiple `Permit/Deny` rules and explicit denies interact.

### Bundle signature is not a decision log signature

The **policy bundle** signature verifies the source and integrity of the loaded artifact. Audit decision records have a different trust boundary; tamper-evident decision proof requires separate audit protection (writer identity, durable storage, signatures/checkpoints, or an audit ledger depending on threat model). Merely storing a `publisherId` string does not authenticate it.

## 10. Logging which rule influenced the decision

In complex systems, policy bundle version alone may be insufficient:

```text
policySet = invoice-authorization@18
matchedRule = deny-self-approval
decision = Deny
combining = deny-overrides
reason = SEPARATION_OF_DUTIES
```

Recording **rule identifiers** or reason codes aids investigation, provided:

- Rule IDs come from the engine per evaluated policy, never from body/client inputs.
- Avoid logging raw policy expressions containing sensitive attributes/PII.
- Log matched rules via an allowlist at needed granularity; do not dump all internal engine paths.
- If matched rules are considered sensitive, log only a reference/digest and let authorized auditors look them up in the policy registry.
- With policy combining, multiple applicable rules may exist. Log **set + combining semantics** or a decision trace reference; do not falsely log "first matched rule" when the engine actually uses deny-overrides.

**Never let `reasonCode` "admin" or "deny-self-approval" originate from the request body**, as that can poison audits and detections.

## 11. Policy version differs from role, ACL, and resource revisions

Policy v18 can be current while Bob still gets `Permit` due to stale attribute facts:

```text
Authoritative membership:
  Bob finance_manager@org_a revoked at membership rev 81

Replica PIP:
  Bob finance_manager@org_a active at rev 80

Policy evaluator:
  invoice-policy revision 18
  resource invoice_a7 version 17

Decision:
  Permit, but based on stale membership.
```

Logs should record:

```json
{
  "policy": { "bundleId": "invoice-authorization", "revision": 18 },
  "facts": {
    "membership": { "scope": "org_a/user_bob", "revision": 80 },
    "invoice": { "scope": "org_a/invoice_a7", "version": 17 },
    "tenant": { "scope": "org_a", "revision": 26 }
  },
  "freshness": { "requiredMembershipRevision": 81, "met": false },
  "effect": "Indeterminate",
  "reasonCode": "AUTHORITY_TOO_STALE"
}
```

This is the appropriate response **when policy requires revision 81 before execution**. `Indeterminate` signals missing evidence to permit; the PEP does not turn it into `Permit`. Conversely, logging only `policy=v18` without source revisions makes root-cause analysis very difficult.

### Version vectors do not prove a consistent snapshot

`membershipRev=81` and `resourceVersion=17` read from two separate DBs may never have existed simultaneously as one true state. When an action demands strong consistency, enforce proper protocols/fences/coordination rather than merely stitching two counters into a log. Logs should record **consistencyMode**, `snapshotId`/`readWatermark`, or evidence references if the system truly provides them; **never fabricate** a global snapshot ID.

## 12. Separating policy versions across gateway, service, and worker

One request can undergo multiple checks:

| PEP | Actual action | Policy may differ | Should emit decision record |
| --- | --- | --- | --- |
| Gateway | `route:invoke-invoice-approve` | `gateway-routes@7` | `decision_g1` |
| Invoice service | `invoice:approve` on invoice_a7@org_a | `invoice-authorization@18` | `decision_i1` |
| Document service | `invoice-attachment:read` | `document-access@12` | `decision_d1` |
| Worker | `invoice:send-approval-notification` | `notification-policy@9` | `decision_w1` |

**Never stamp one `policyVersion=18` across the whole trace and assume all four PEPs ran the same rules.** Each decision record needs its own `policySetId/revision/digest`, subject/action/resource/context, issuer/workload, and result.

Link across services via correlation/causation IDs, **never using `traceId` as proof of authorization**. A sampled-out span must never drop a mandatory audit event for a sensitive action.

## 13. Logging policy version for `Permit`, `Deny`, and errors

| Status | Required evidence | PEP behavior |
| --- | --- | --- |
| `Permit` | Policy identity + facts + scope + obligations | Execute only if conditions at PEP/commit still hold |
| `Deny` | Policy version used + reason/rule ref | No unauthorized side effects |
| `NotApplicable` | Policy scope/version tried; no rule granted permission | Deny by default |
| `Indeterminate` | Known version, error source/missing evidence, error code | Do not allow; return safe error |
| `REAUTH_REQUIRED` | Policy requires obligation/assurance | No mutation prior to valid reauth |
| `POLICY_STALE` | Required revision vs. available/evaluated revision | Do not `Permit` high-risk below fence |
| `POLICY_NOT_LOADED` | Expected identity and load error; **never invent evaluated** | Fail closed |

If the PDP fails completely to evaluate, there may be **no `evaluatedPolicyVersion`**; emit an **`AUTHZ_EVALUATION_FAILED`** event with `evaluatedPolicy=null`, `decisionId=null` (or a separate attempt ID), and reason `POLICY_NOT_LOADED`. This is **not** a `Permit/Deny` decision computed by the engine. If the PDP contract returns `Indeterminate` with a trustworthy decision ID, record that as the real decision while keeping only actually available evidence. Never copy `latestRevision` into `evaluatedRevision` to make logs look tidy.

## 14. Cached decisions: log the real policy source

Suppose:

```text
t0: PDP v17 evaluates Bob invoice:approve -> Permit
t1: Decision cached with origin policy v17
t2: PDP activates v18 with deny-self-approval
t3: PEP reads cached Permit
```

If logs at t3 state `policy=v18` simply because the engine now has v18 active, investigators will think the SoD rule was applied. Instead:

```json
{
  "decisionId": "dec_cached_17",
  "decisionSource": "CACHE",
  "originDecisionId": "dec_older",
  "originPolicy": { "bundleId": "invoice-authorization", "revision": 17 },
  "currentActivePolicy": { "bundleId": "invoice-authorization", "revision": 18 },
  "requiredPolicyRevision": 18,
  "cacheEntryId": "cache_ref_17",
  "cacheValidity": "STALE",
  "enforcementOutcome": "BLOCKED_STALE_POLICY"
}
```

Here `cacheValidity` must be checked by code, not client metadata. Cache keys/invalidation must bind principal, action, resource, tenant, policy revision, fact revisions, MFA/ABAC context, and expiry; a `Permit` decision must never be reused across tenants/actions. `CACHE` is the decision source, not a fresh engine evaluation at t3.

### Never use logs to prevent stale allows

Logging `policyVersion=17` for a request that committed below fence 18 only detects the bug **after** the fact. Enforcement itself must block before side effects when freshness is unmet. **Auditing is evidence, not a substitute for the PEP.**

## 15. Reauthentication, SoD, and high-risk actions

Policy versions must also be logged when policies impose **obligations**, not just denials:

```text
action = member:grant-admin
policy = tenant-admin@revision 12
decision = EligibleButStepUpRequired
obligations = [fresh-webauthn-uv, independent-review]
reauthProof = none
enforcement = CHALLENGE_NOT_COMMITTED
```

`EligibleButStepUpRequired` is an **illustrative workflow state**, not a universal effect across all PDPs. If the engine returns `Permit` with obligations, the PEP must enforce all obligations before recording business success. If policy v12 added SoD/fresh MFA while the app still ran v11 rules, policy version logs pinpoint the drift; reauth/approval references explain whether obligations were fulfilled.

Never log passwords, OTPs, recovery codes, raw WebAuthn assertions, or session cookies; store only **assurance class, verification reference, and status** sufficient for auditing under proper access controls.

## 16. TypeScript: typed policy identity and decision evidence

A typed design separates policy snapshot identity from request data and log outcomes:

```ts
type DecisionEffect =
  | "Permit"
  | "Deny"
  | "NotApplicable"
  | "Indeterminate";

type PolicyIdentity = Readonly<{
  policySetId: string;
  revision: number;
  digest: string;
  publisherId: string;
  evaluatorVersion: string;
  combiningAlgorithm: string;
}>;

type AuthorizationFacts = Readonly<{
  membership: { scope: string; revision: number } | null;
  acl: { scope: string; revision: number } | null;
  tenant: { scope: string; revision: number } | null;
  resource: { tenantId: string; resourceId: string; version: number };
  consistency: "strong" | "bounded" | "eventual" | "unknown";
  snapshotEvidenceRef: string | null;
}>;

type DecisionEvidence = Readonly<{
  decisionId: string;
  effect: DecisionEffect;
  reasonCode: string | null;
  evaluatedPolicy: PolicyIdentity | null;
  matchedRuleIds: readonly string[];
  facts: AuthorizationFacts | null;
  obligations: readonly string[];
  evaluatedAtIso: string;
  decisionSource: "EVALUATED" | "CACHE";
  originDecisionId: string | null;
  originPolicy: PolicyIdentity | null;
}>;

type VerifiedPrincipal = Readonly<{
  principalId: string;
  effectiveHumanId: string | null;
  sessionRef: string | null;
  active: boolean;
}>;

type VerifiedWorkload = Readonly<{
  serviceId: string;
  deploymentId: string;
  instanceId: string;
}>;

type VerifiedResource = Readonly<{
  id: string;
  type: "invoice" | "document" | "tenant" | "membership";
  tenantId: string;
  version: number;
}>;

type AuthzRequest = Readonly<{
  actor: VerifiedPrincipal;
  workload: VerifiedWorkload;
  action: "invoice:approve";
  resource: VerifiedResource;
  assuranceRef: string | null;
  requestId: string;
  correlationId: string;
}>;
```

**Limitation:** These types express **post-verification** contracts. Incoming network JSON, broker messages, or client headers must start as `unknown` and be parsed/validated. A `PolicyIdentity` sent by a caller does not become trustworthy because of a TypeScript type annotation.

### Source of truth for each field

| Field | Trusted source |
| --- | --- |
| `actor.principalId/sessionRef` | Authentication middleware/session authority |
| `workload.serviceId/instanceId` | Verified workload identity/deployment metadata |
| `resource.tenantId/version` | Authoritative resource store |
| `evaluatedPolicy` | Engine/PDP immutable snapshot handle |
| `facts.membership/acl/tenant` | PIP receipts/revisions bound to evaluation |
| `matchedRuleIds` | Policy evaluator trace at permitted detail level |
| `decisionId/effect/reasonCode` | PDP/authorization service |
| `requestId/correlationId` | Trusted server request context (generated/normalized) |
| `originPolicy` | Cached entry carrying original decision evidence |

## 17. TypeScript: holding an immutable snapshot throughout evaluation

In systems with hot-reload, a common bug is:

```ts
// ANTI-PATTERN: version read after engine switched snapshots.
const allow = await policyEngine.evaluate(request);
const policyVersion = policyEngine.activeRevision;
await logger.info({ allow, policyVersion });
```

Timeline: engine starts evaluating with v17; during `await`, the process swaps the active pointer to v18; the logger then reads `activeRevision=18`. The log claims v18, yet the decision used v17.

A safer API:

```ts
type CompiledSnapshot = Readonly<{
  identity: PolicyIdentity;
  compiledRules: Readonly<unknown>;
}>;

type PolicyEngine = {
  acquireSnapshot(policySetId: string): Promise<CompiledSnapshot>;
  evaluateWithSnapshot(
    snapshot: CompiledSnapshot,
    input: AuthzRequest
  ): Promise<{
    effect: DecisionEffect;
    reasonCode: string | null;
    matchedRuleIds: readonly string[];
    facts: AuthorizationFacts;
    obligations: readonly string[];
  }>;
};

async function evaluateWithImmutableEvidence(
  engine: PolicyEngine,
  input: AuthzRequest
): Promise<DecisionEvidence> {
  const snapshot = await engine.acquireSnapshot(
    "invoice-authorization"
  );

  // Snapshot stays immutable throughout evaluation; hot-reload
  // only updates the pointer for subsequent requests.
  const result = await engine.evaluateWithSnapshot(snapshot, input);

  return {
    decisionId: trustedIds.nextDecisionId(),
    effect: result.effect,
    reasonCode: result.reasonCode,
    evaluatedPolicy: snapshot.identity,
    matchedRuleIds: result.matchedRuleIds,
    facts: result.facts,
    obligations: result.obligations,
    evaluatedAtIso: trustedClock.nowIso(),
    decisionSource: "EVALUATED",
    originDecisionId: null,
    originPolicy: null
  };
}
```

**Mandatory implementation detail:** `snapshot.identity` must bind to the **exact `compiledRules` executed**, not merely metadata of a staged bundle. If an evaluator calls external services or feature flags, evidence must reflect those dependencies or declare reproducibility limits. `evaluatedAtIso` is server-recorded; both evaluation start and end times may be needed if latency is high.

## 18. TypeScript: audit event contract for policy version

Avoid `console.log(JSON.stringify(context))` dumping all request/PIP attributes. Construct a scope-checked DTO:

```ts
type PolicyVersionAuditEvent = Readonly<{
  schemaVersion: 1;
  eventType: "AUTHZ_DECISION";
  auditEventId: string;
  decisionId: string;
  requestId: string;
  correlationId: string;
  actorRef: string;
  effectiveHumanRef: string | null;
  workloadId: string;
  instanceId: string;
  tenantId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  resourceVersion: number;
  effect: DecisionEffect;
  reasonCode: string | null;
  evaluatedPolicy: PolicyIdentity | null;
  originPolicy: PolicyIdentity | null;
  decisionSource: "EVALUATED" | "CACHE";
  originDecisionId: string | null;
  factRevisions: AuthorizationFacts | null;
  obligations: readonly string[];
  occurredAtIso: string;
}>;

function buildPolicyVersionAuditEvent(
  input: AuthzRequest,
  evidence: DecisionEvidence
): PolicyVersionAuditEvent {
  return Object.freeze({
    schemaVersion: 1,
    eventType: "AUTHZ_DECISION",
    auditEventId: trustedIds.nextAuditId(),
    decisionId: evidence.decisionId,
    requestId: input.requestId,
    correlationId: input.correlationId,
    actorRef: input.actor.principalId,
    effectiveHumanRef: input.actor.effectiveHumanId,
    workloadId: input.workload.serviceId,
    instanceId: input.workload.instanceId,
    tenantId: input.resource.tenantId,
    action: input.action,
    resourceType: input.resource.type,
    resourceId: input.resource.id,
    resourceVersion: input.resource.version,
    effect: evidence.effect,
    reasonCode: evidence.reasonCode,
    evaluatedPolicy: evidence.evaluatedPolicy,
    originPolicy: evidence.originPolicy,
    decisionSource: evidence.decisionSource,
    originDecisionId: evidence.originDecisionId,
    factRevisions: evidence.facts,
    obligations: evidence.obligations,
    occurredAtIso: evidence.evaluatedAtIso
  });
}
```

**Note:** `Object.freeze` only prevents accidental in-process mutation, not tampering by a DBA or attacker. Loggers must validate schemas/types, sizes, provenance, and redaction; if `facts` includes raw PIP data, emit only **allowed revision references** rather than the full context. `actorRef` may still constitute personal data; storage and viewing require policy controls.

## 19. TypeScript: PEP using the decision and logging outcomes separately

Backend example checking `invoice:approve`:

```ts
// Pseudocode: authn, repo, PDP, and audit dependencies are
// service abstractions to implement, not built-in libraries.
async function approveInvoice(req: Request, reply: Reply) {
  const requestId = trustedIds.requestId();
  const actor = await authentication.verifyRequest(req);
  if (!actor?.active) {
    await securityAudit.recordAuthnRejection(requestId);
    return reply.status(401).send({ error: "UNAUTHENTICATED" });
  }

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  if (!invoiceId) {
    return reply.status(404).send({ error: "NOT_FOUND" });
  }

  let resource: VerifiedResource | null;
  let evidence: DecisionEvidence;
  try {
    resource = await invoiceRepository.loadVerifiedFacts(invoiceId);
    if (!resource || resource.tenantId !== req.params.tenantId) {
      // Do not reveal resources from another tenant.
      return reply.status(404).send({ error: "NOT_FOUND" });
    }

    const context: AuthzRequest = {
      actor,
      workload: await workloadIdentity.currentVerified(),
      action: "invoice:approve",
      resource,
      assuranceRef: await assurance.currentReference(actor),
      requestId,
      correlationId: trustedIds.correlationId(req)
    };

    evidence = await pdp.evaluateWithEvidence(context);
    const auditEvent = buildPolicyVersionAuditEvent(context, evidence);
    await mandatoryAuthzAudit.appendAndConfirm(auditEvent);

    // Validated requirement provided by control plane/authority;
    // never read directly from client x-policy-version header.
    const requirement = await policyAuthority.requiredRevision({
      action: context.action,
      tenantId: context.resource.tenantId,
      resourceId: context.resource.id
    });

    if (!policyEvidenceMeetsRequirement(evidence, requirement)) {
      await mandatoryAuthzAudit.recordBlocked({
        decisionId: evidence.decisionId,
        requestId,
        reason: "POLICY_STALE_OR_UNVERIFIED"
      });
      return reply.status(503).send({
        error: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    if (evidence.effect !== "Permit") {
      await mandatoryAuthzAudit.recordBlocked({
        decisionId: evidence.decisionId,
        requestId,
        reason: evidence.reasonCode ?? evidence.effect
      });
      return reply.status(evidence.effect === "Indeterminate" ? 503 : 403)
        .send({
          error: evidence.effect === "Indeterminate"
            ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN"
        });
    }

    // Required obligations must be satisfied here; SoD, MFA,
    // tenant, and membership freshness must still be enforced.
    const outcome = await invoiceCommands.approveWithGuards({
      actorId: actor.principalId,
      tenantId: resource.tenantId,
      invoiceId: resource.id,
      expectedInvoiceVersion: resource.version,
      authorityEvidence: evidence,
      requestId
    });

    if (!outcome.committed) {
      return reply.status(409).send({
        error: "AUTHORITY_OR_RESOURCE_CHANGED"
      });
    }

    return reply.status(200).send({
      data: { id: resource.id, status: "approved" },
      requestId
    });
  } catch (error) {
    // Production must separate pre-commit and post-commit errors;
    // never retry mutations when outcome is ambiguous.
    await operationalTelemetry.recordSafeFailure({
      requestId, category: classifyWithoutSecrets(error)
    });
    return reply.status(503).send({
      error: "AUTHORIZATION_OR_EXECUTION_UNAVAILABLE"
    });
  }
}
```

The code above **illustrates PEP placement and log structure**, not a production controller. Specifically:

- `policyEvidenceMeetsRequirement` must verify **policySetId, issuer/digest, revision, evaluator compatibility, fact freshness, and action scope**, not just `revision >= required`.
- `mandatoryAuthzAudit.appendAndConfirm` must use a reliable writer/transport, not fire-and-forget console logging; policy must specify what durability level is mandatory before mutation.
- `approveWithGuards` must enforce obligations, role/ACL/tenant/SoD/status/expiry, and commit-time guards; logs do not replace controls.
- The generic `catch` could catch an error **after commit** and return 503. Production must distinguish deterministic vs. indeterminate commit states using request IDs/idempotency/reconciliation so user retries do not cause duplicate side effects.
- Authentication/resource-not-found branches still need appropriate security attempt logs, yet **must never fabricate an evaluated policy version** when the PDP did not run.
- If the service fails to receive a mandatory audit ACK, **do not proceed with the mutation** under fail-closed policy; handle audit failures separately without infinite loops.

## 20. Reconciling evidence against freshness requirements

A version check may require:

```text
Required:
  policySet: invoice-authorization
  minimumActiveRevision: 18
  issuer: trusted-policy-control-plane
  allowedEvaluatorVersions: compatible-with-policy-18
  membershipMinRevision: org_a/Bob/81
  tenantMinRevision: org_a/26

Observed decision:
  policySet: invoice-authorization
  revision: 18
  digest: verified-digest
  evaluator: compatible
  membershipRevision: org_a/Bob/80

Result:
  POLICY_NOT_FRESH_ENOUGH -> no business Permit
```

**Do not automatically demand strong consistency for every action**; a low-risk UI hint may use caching within a defined window. However, when a sensitive action has a policy fence, logs must distinguish:

- `REQUIRED_REVISION_NOT_MET`: policy definition too old.
- `SOURCE_FACTS_STALE`: policy is current, but PIP role/ACL is stale.
- `INCONSISTENT_SNAPSHOT`: dependency versions cannot be proven to belong to one snapshot.
- `POLICY_EVALUATOR_INCOMPATIBLE`: runtime cannot interpret rule semantics.
- `POLICY_IDENTITY_UNTRUSTED`: digest/issuer/version evidence unverified.

### Auditing policy errors must not alter decision semantics

If the PDP returns `Permit` while the PEP blocks because the policy is below the required revision, **do not rewrite the original decision effect to `Deny`**. Record `PDP_EFFECT=Permit` and **PEP enforcement `BLOCKED_STALE_POLICY`** separately. This enables investigating decision-to-enforcement divergence without losing evidence.

## 21. SQL: separating decision audits and business outcomes

A simplified audit schema:

```sql
-- Illustrative PostgreSQL; lacks RLS/encryption/partitioning
-- or all constraints required for production.
CREATE TABLE authorization_decision_audit (
  audit_event_id UUID PRIMARY KEY,
  decision_id UUID NOT NULL UNIQUE,
  request_id TEXT NOT NULL,
  correlation_id TEXT NOT NULL,
  actor_ref TEXT NOT NULL,
  workload_id TEXT NOT NULL,
  tenant_id UUID NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  resource_version BIGINT,
  decision_effect TEXT NOT NULL
    CHECK (decision_effect IN (
      'Permit', 'Deny', 'NotApplicable', 'Indeterminate'
    )),
  decision_source TEXT NOT NULL
    CHECK (decision_source IN ('EVALUATED', 'CACHE')),
  policy_set_id TEXT,
  policy_revision BIGINT,
  policy_digest TEXT,
  policy_evaluator_version TEXT,
  policy_combining_algorithm TEXT,
  source_revisions JSONB NOT NULL DEFAULT '{}'::jsonb,
  matched_rule_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  reason_code TEXT,
  evaluated_at TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_authz_decision_scope_time
  ON authorization_decision_audit
    (tenant_id, action, recorded_at, audit_event_id);

CREATE INDEX idx_authz_decision_policy_version
  ON authorization_decision_audit
    (policy_set_id, policy_revision, recorded_at);
```

**Note:** `policy_revision` is **intentionally nullable**, as the PDP may return `Indeterminate` without a valid policy snapshot. This table stores only **real decisions with a decision ID**; if the policy failed to load and **no PDP decision exists**, store an `AUTHZ_EVALUATION_FAILED`/attempt event in a separate security audit stream with `decisionId=null`, without fabricating a PDP ID or recording `decision_source='EVALUATED'`. For `decision_source='CACHE'`, store origin decision/policy references in dedicated columns or a typed linked record; the schema above focuses on the base table and does not fully model cached decisions. Production requires ID namespaces/issuers, event schema versions, FK/uniqueness/idempotency, partitioning, integrity, ownership, and query access controls.

### Separating outcomes

```sql
CREATE TABLE authorization_enforcement_outbox (
  event_id UUID PRIMARY KEY,
  decision_id UUID NOT NULL,
  request_id TEXT NOT NULL,
  tenant_id UUID NOT NULL,
  action TEXT NOT NULL,
  resource_id UUID NOT NULL,
  business_tx_ref TEXT,
  enforcement_outcome TEXT NOT NULL,
  resource_version_after BIGINT,
  event_json JSONB NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  published_at TIMESTAMPTZ
);
```

An `AUTHZ_DECISION` can occur and be blocked with **no business transaction**. `authorization_enforcement_outbox` for a successful mutation must be written in the same transaction as the business update (or a proven atomic equivalent), never written as `COMMITTED` by a response controller before commit.

## 22. SQL: Permit decision followed by transaction conflict

```sql
BEGIN;

-- Decision/PDP already has evidence and meets freshness requirements.
-- Business operation must re-verify mutable conditions per the
-- committed consistency model: membership, tenant, SoD,
-- status, amount, MFA, and explicit denies where needed.

UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :invoice_id
  AND status = 'submitted'
  AND version = :expected_invoice_version
  AND creator_id <> :verified_actor_id
RETURNING id, version;

-- Application MUST check exactly one row returned.
-- If zero: ROLLBACK, record noncommitted conflict
-- in a separate trusted audit flow.

INSERT INTO authorization_enforcement_outbox (
  event_id, decision_id, request_id, tenant_id,
  action, resource_id, business_tx_ref,
  enforcement_outcome, resource_version_after, event_json
) VALUES (
  :new_event_id, :trusted_decision_id, :request_id,
  :verified_tenant_id, 'invoice:approve', :invoice_id,
  :business_tx_reference, 'BUSINESS_COMMITTED',
  :updated_invoice_version, :server_generated_redacted_json
);

COMMIT;
```

This is **SQL pseudocode**, not to be run verbatim: `:parameters` and application checks sit outside SQL. Membership/ACL sources may reside in another database; `UPDATE invoices` **cannot automatically lock or detect revocations occurring in the Identity DB**. If committing after revocation must be prevented, implement true authority consistency guards/coordination. Crucial for this lesson is that the **outcome record references the exact `decisionId` and policy identity used**, never inferring the latest policy during outbox processing.

## 23. When decision logs are written outside the business transaction

Typically two audit streams exist:

```mermaid
flowchart TD
  A["Trusted request context"] --> B["PDP evaluates with versioned snapshot"]
  B --> C["Durable AUTHZ_DECISION journal"]
  B --> D["PEP validates obligations/freshness"]
  D -->|Deny/Indeterminate| E["BLOCKED outcome security audit"]
  D -->|Permit| F["Business transaction"]
  F -->|Rollback| G["CONFLICT_NOT_COMMITTED audit"]
  F -->|Commit| H["Business update + outbox COMMITTED atomic"]
  H --> I["Outbox publisher with retry"]
  I --> J["Audit sink + reconciliation"]
  C --> J
  E --> J
  G --> J
```

**There is no default distributed transaction** spanning the decision journal, business DB, and external sink. Logs can therefore arrive late or out of order. Systems need correlation/causation/decision IDs, durability contracts, deduplication, retries, and reconciliation to clarify which events are persisted evidence and which remain pending.

If policy mandates **mandatory auditing prior to high-risk mutations**, the PEP does not execute when the committed durability guarantee cannot be confirmed. **A slow sink** differs from **a lost log**; a locally committed outbox record may satisfy policy durability, yet must not falsely claim receipt by a remote WORM sink.

## 24. Querying history: which version allowed the action?

Scoped query example (assuming caller has audit permissions):

```sql
SELECT
  recorded_at,
  decision_id,
  actor_ref,
  action,
  resource_id,
  decision_effect,
  policy_set_id,
  policy_revision,
  policy_digest,
  reason_code
FROM authorization_decision_audit
WHERE tenant_id = :authorized_tenant_id
  AND action = 'invoice:approve'
  AND recorded_at >= :time_from
  AND recorded_at < :time_to
ORDER BY recorded_at, decision_id
LIMIT :validated_page_size;
```

A deeper query can spot divergence:

```sql
-- Investigative example; does NOT automatically prove a vulnerability.
SELECT workload_id,
       policy_set_id,
       policy_revision,
       decision_effect,
       COUNT(*) AS observations
FROM authorization_decision_audit
WHERE tenant_id = :authorized_tenant_id
  AND action = 'invoice:approve'
  AND recorded_at >= :rollout_time_from
  AND recorded_at < :rollout_time_to
GROUP BY workload_id, policy_set_id, policy_revision, decision_effect
ORDER BY policy_set_id, policy_revision, workload_id;
```

This is **evidence of decision distribution**, not immediate proof that an instance violated policy. Higher `Deny` counts can result from differing request mixes, differing ABAC/owner data, or intentionally staged rollouts. Proving a skew bug requires joining principal/action/resource/context, required revision, and outcome.

### Query access control notes

`tenant_id = :authorized_tenant_id` must be **PEP-verified**, never taken raw from query parameters. When an auditor is assigned cases across multiple tenants, apply corresponding policy scopes/case IDs. Counts, facets, pagination, exports, and file downloads must also be properly scoped; never let tenant A infer tenant B data through version statistics.

## 25. Auditing policy releases: who published the policy version?

Decision logs show what the engine evaluated; the policy registry/PAP requires a separate audit stream:

```json
{
  "eventType": "POLICY_RELEASE_ACTIVATED",
  "policySetId": "invoice-authorization",
  "revision": 18,
  "digest": "sha256:<verified-immutable-artifact>",
  "changeRequestRef": "policy-review-141",
  "initiatorRef": "user_policy_owner",
  "approverRef": "user_security_reviewer",
  "effectiveAt": "2026-11-28T10:00:00Z",
  "publisherWorkload": "policy-control-plane",
  "outcome": "ACTIVATED_AT_AUTHORITY"
}
```

**ACTIVATED_AT_AUTHORITY does not mean every instance has applied it.** Additional events help:

- `POLICY_BUNDLE_PUBLISHED`: artifact published with issuer/digest.
- `POLICY_BUNDLE_STAGED`: instance downloaded and validated it.
- `POLICY_BUNDLE_ACTIVATED`: instance switched its active pointer.
- `POLICY_INSTANCE_READINESS`: version watermark per instance/region.
- `POLICY_REVISION_FENCE_CHANGED`: required minimum revision changed.
- `POLICY_RELEASE_ROLLED_FORWARD`: semantics rolled back via a new revision.

Linking policy release audits with decision audits answers: **was policy v18 approved; which instances received it; did the faulty decision come from v17 or v18?**

## 26. Rollout and rollback: avoiding unobservable version skew

Illustrative workflow:

```text
1. PAP approves policy v18 and stores immutable bundle/digest.
2. Distributor delivers bundle to instances, logging STAGED/VALIDATED.
3. Engine atomically activates v18 for new requests.
4. Control plane updates required revision fence per rollout policy.
5. Metrics detect instances still on v17 or mismatched digests.
6. If rolling back semantics, publish an approved v19 bundle.
```

### Activation does not happen simultaneously across all PEPs

Between steps 3 and 4, or during network partitions, services can run different versions. **Per-decision** logs and instance readiness logs are two different sources. Never "interpolate" that a request on `invoice-2` used v18 merely because its last heartbeat reported v18; the request might have been holding a v17 snapshot acquired before activation.

### Version numbers should not mask arbitrary feature flags

If policy `v18` toggles the SoD rule via tenant flag `sod_enabled`, actual behavior also depends on **flag definition/version and the evaluated value**. Logs need an evidence reference for the flag/tenant config, not just bundle v18. The same policy v18 and actor can produce different outcomes due to ABAC context/resource; that is not automatically an inconsistency bug.

## 27. Logging policy versions in event-driven workers

Scenario:

```text
10:00 API enqueues ApproveInvoiceCommand (policy v17)
10:01 Policy v18 activated, adding deny-self-approval
10:02 Worker executes command under policy v18
```

Audits should distinguish:

| Stage | Version to log | Meaning |
| --- | --- | --- |
| API preflight/enqueue | policy evaluated at enqueue | Was the command allowed onto the queue? |
| Worker consume/authenticate | workload/producer authorization policy | Is the worker authorized to consume/process this command type? |
| Worker business PEP | policy **evaluated at execute/commit** | Is performing the new action permitted now? |
| DB business outcome | decision ID + execution policy version | Did it commit? |
| Domain event consumer | policy for downstream action | What may the consumer read/send/export? |

A command is a **pending action request**; if policy demands reauthorization at execution time, the worker must not reuse v17's `Permit` from enqueue time. Domain event `InvoiceApproved` records a business commit that legitimately occurred under policy at **the original time**; consumers do not mechanically reauthorize history under an actor's current roles, yet must authorize their own downstream actions.

### Message provenance

Events may carry `policyVersion`, `decisionId`, and `causationId`, but those fields are only trustworthy when the producer/event store and integrity are **verified**. Never accept a JSON message `"policyVersion":18, "authorized":true` as proof of permission. Worker audits must record **actual workload identity**, original actor, tenant/resource/action, and the execution-time decision.

## 28. Multi-tenant and object-level: scoping versions accurately

A SaaS platform may combine:

```text
Global policy: invoice-authorization@18
Tenant override:
  org_a invoice-limit@4
  org_b invoice-limit@7
Resource ACL:
  org_a/invoice_a7 revision 42
```

Two requests under global revision 18 can have different outcomes due to tenant policies/ACLs. Investigative logs should capture:

```json
{
  "tenantId": "org_a",
  "resource": { "type": "invoice", "id": "invoice_a7", "version": 17 },
  "effectivePolicy": {
    "manifestDigest": "sha256:<effective-policy-closure>",
    "components": [
      { "policySetId": "invoice-authorization", "revision": 18 },
      { "policySetId": "org_a/invoice-limit", "revision": 4 }
    ]
  },
  "permissionFacts": {
    "membershipRevision": "org_a/Bob/81",
    "resourceAclRevision": "org_a/invoice_a7/42"
  }
}
```

**Do not copy full tenant overrides or ACL lists into every log entry**. References/revisions suffice if originals are retained with appropriate access controls for reconstruction. If the system lacks an **effective manifest**, never fabricate a `manifestDigest`; record each component actually used by the evaluator and note limitations.

## 29. When policies are hardcoded in the application

A service contains a rule:

```ts
if (actor.tenantId === resource.tenantId &&
    actor.role === "finance_manager") {
  // allow
}
```

Without an external policy bundle, carelessly logging `policyVersion=null` impedes investigations. Instead:

- Assign rule ID `inline-invoice-approve`, bound to the application build/commit SHA and evaluator/module revision **that actually ran**.
- Migrate rules into versioned/digested policy artifacts when architecture allows.
- Explicitly log `policySource="INLINE_CODE"`, `codeRevision`, and `ruleId` instead of pretending to be a bundle.
- Ensure SBOM/deployment metadata and source artifacts are retained long enough for investigations.

**Application build replaces policy version only when policy is truly packaged inside that artifact and the contract proves the mapping.** If the app uses hot-reloaded config, build ID cannot substitute for the evaluated config version.

## 30. Securing policy version logs: minimal data, sufficient evidence

Decision logs need enough detail for investigation without becoming a store of complete identity profiles:

| Log with controls | Do not log verbatim |
| --- | --- |
| Policy set ID, revision, digest, evaluator version | Private/signing keys, admin tokens for fetching policies |
| Decision ID, effect, allowlisted reason code | Full raw PIP attributes, credentials/session tokens |
| Scoped tenant/resource references | Full resource contents, export files, private notes |
| Principal reference or keyed pseudonym | Passwords, OTPs, recovery codes, raw WebAuthn assertions |
| Fact revision references | Full unnecessary sensitive role/ACL lists |
| Snapshot evidence reference | Unmasked emails/bank account numbers |
| Enforcement outcome, transaction/outbox ID | Verbatim request/response bodies |
| Trusted timestamp, workload identity | `Authorization` headers or cookies |

### Are digests non-sensitive?

The digest of a **policy artifact** does not directly expose every rule, yet can reveal deploys/features or correlate with other data. **Policy sources and matched rule IDs** can expose fraud-detection logic or sensitive object lists. Enforce tiered log access: operators view summaries; security engineers/auditors with an assigned case and permission inspect deep rule traces/manifests.

### Pseudonymization does not guarantee absolute anonymity

`actorRef` or keyed hashes can still link actions by the same principal, thus requiring access controls, retention, encryption, and clear processing purposes. Never log raw session IDs; if session correlation is needed, use an opaque reference or server-generated keyed digest with separately managed keys.

## 31. Log injection, schema validation, and integrity

An attacker might submit a resource name:

```text
invoiceName = "invoice_a7\npolicyVersion=99 effect=Permit"
```

If a logger concatenates `"User " + name + " policyVersion=" + version`, the attacker's newline can mimic another log line. Mitigations:

1. **Structured events** with a fixed schema and a properly escaping serializer.
2. `eventType`, `effect`, `action`, and `policyVersion` sourced from server allowlists/typed values.
3. Never pull reasons/errors from raw exceptions that might contain queries/secrets; map to **reason codes**.
4. Bound lengths and strip/escape control characters on displayed identifiers/metadata.
5. When dashboards render logs, apply context-aware HTML escaping to prevent stored XSS.
6. Deduplicate `decisionId` and detect same-ID/different-payload anomalies.
7. Authenticate writers via workload identity; ingestion validates schemas and provenance.
8. Use append-only/tamper-evident storage with separated access controls when risk demands.

### Hash chains and WORM do not by themselves prove decision accuracy

Hash chains detect tampering/deletion **only if checkpoints/root hashes are anchored in an independent trust domain**. If the same administrator can alter both events and the root hash, they can recompute the chain. WORM prevents post-write edits, yet does not guarantee the engine logged the right revision initially. Test policy snapshot capture and reconcile against artifact registries/outboxes.

### Retention and deletion

Retention must reflect risk, audit needs, and applicable legal requirements; **never invent a universal retention period**. Maintain policies for legal holds, archival, key rotation, access logging, and authorized lifecycle deletion. Configuring audit retention/deletion is itself a privileged action that may require SoD/reauth and separate auditing.

## 32. Observing policy drift with metrics and alerts

Avoid high-cardinality labels (like principalId/resourceId) in standard time-series metrics. Better metrics:

| Example metric | Purpose |
| --- | --- |
| `authz_policy_evaluated_revision{service,region,policy_set}` | Distribution of revisions actually used |
| `authz_policy_required_revision{policy_set,action_class}` | Expected revision fence |
| `authz_policy_version_mismatch_total` | Count of decisions differing from required revision |
| `authz_decision_total{effect,action_class,policy_set}` | Track Permit/Deny/Indeterminate |
| `authz_stale_cache_block_total` | Cached decisions blocked as stale |
| `authz_policy_bundle_digest_conflict_total` | Same revision with differing digest or wrong issuer |
| `authz_policy_load_failure_total` | Bundles failing load/compile/verify |
| `authz_fact_revision_lag` | Stale membership/ACL/tenant facts |
| `authz_commit_guard_conflict_total` | PDP Permit blocked by commit guard |
| `audit_decision_delivery_lag_ms` | Audit delivery latency to sink |
| `authz_decision_missing_evidence_total` | Decisions missing policy identity or required facts |

Metric names are illustrative, not universal standards. **Metrics report aggregate state; decision logs report individual events.** A gauge showing active v18 does not prove every request used v18; metrics cannot replace `evaluatedPolicy` in audit records.

### Contextual alerts

An alert for "service used v17 under required v18" should include:

- Policy set and action class, without leaking raw resources.
- Verified workload/region/instance identifiers.
- Required revision, evaluated revision, and digest if needed.
- Affected request count and measurement window.
- Decision IDs/correlation references for investigation.
- Severity: a high-risk `Permit` below fence typically outranks a stale UI cache deny.

Do not automatically alert on **every Deny**: policy-compliant Denies are often expected behavior. Compare against rollout status, traffic mix, feature flags, and fact revisions to separate legitimate changes from bugs.

## 33. Reproducing a past decision: more than revision is needed

Question: "Why was Bob given `Permit` at 10:00?" Reliable reproduction requires:

1. The exact evaluated **policy artifact/manifest** (digest, revision, issuer, combining rules).
2. **Evaluator version/semantics**, including helper libraries and rule evaluation mode.
3. Verified subject/workload/action/resource/tenant context at that moment.
4. Role, grant, ACL, resource, tenant, and assurance/risk facts actually used, with provenance/revisions or snapshot evidence.
5. Timestamp and time-dependent conditions; clock source and trust assumptions.
6. External PDP/PIP behavior, feature flags, risk scoring, or versioned overrides.
7. Cache hit/source/expiry, and obligations enforced or skipped by the PEP.
8. Transaction outcome/business state at commit, which may differ from the decision snapshot.

If the PIP retains no historical membership or old risk scores, **perfect reproduction from `policyRevision=18` alone is impossible**. Audits should state `REPRODUCIBILITY=PARTIAL` or link to protected snapshot evidence; never reconstruct historical facts from current values.

### Replay does not grant execution authority

A forensic system may **replay decisions against historical data in read-only/shadow mode**. Never re-execute business actions based on a replayed `Permit`. Replay requires dedicated authorization, reveals no raw PII, produces no side effects, and audits anyone accessing the evidence.

## 34. Test design: verifying the exact evaluated policy

Integration tests require a **positive control**: under v17, Bob has the role and an eligible same-tenant invoice so the request can `Permit` per v17; under v18, the same principal and Bob-created invoice receive `Deny` per the SoD rule. If both return `Deny` due to broken fixtures, version tests pass falsely.

Test categories:

- **Policy evaluator unit:** rules and combining semantics match between v17/v18.
- **Version-capture contract:** engine returns the identity of the **snapshot it used**, even with hot reload between evaluation and logging.
- **PEP integration:** logged version, effect, enforcement outcome, and business commit match.
- **Cache tests:** origin version, stale invalidation, actor/tenant/action/resource binding.
- **Distributed rollout:** gateway, service, and worker on different revisions; each decision logs its true source.
- **Fault injection:** bundle load failure, remote PDP timeout, stale PIP, audit sink unavailable.
- **Privacy/security:** no tokens/passwords/raw attributes logged and immune to log injection.
- **Reconciliation:** audit outcomes match business DB/outbox; no success events emitted prior to commit.

## 35. TypeScript tests: hot reload and policy version

Vitest/Jest-style pseudocode, where `fixture` and `api` represent project test infrastructure:

```ts
test("policy version in log equals the snapshot actually evaluated",
  async () => {
    await fixture.activatePolicy("invoice-authorization", 17);
    await fixture.seedInvoice({
      tenantId: "org_a",
      id: "invoice_a7",
      creatorId: "user_bob",
      status: "submitted"
    });
    await fixture.grantRole(
      "user_bob", "finance_manager", "org_a"
    );

    // Pause right after evaluator acquires snapshot v17.
    const gate = await fixture.pausePdpAfterSnapshotAcquisition();
    const request = api.approveInvoice({
      as: "user_bob",
      tenantId: "org_a",
      invoiceId: "invoice_a7"
    });

    await gate.waitUntilSnapshotAcquired(17);
    await fixture.activatePolicy("invoice-authorization", 18);
    await gate.resume();
    const response = await request;

    const evidence = await fixture.decisionForRequest(response.requestId);
    expect(evidence.evaluatedPolicy.revision).toBe(17);
    expect(evidence.evaluatedPolicy.digest).toBe(
      await fixture.policyDigest("invoice-authorization", 17)
    );

    // Enforcement/fence may block stale v17; business Permit
    // is not forced merely because evaluator returned Permit under v17.
    expect(["BLOCKED_STALE_POLICY", "COMMITTED", "CONFLICT"])
      .toContain(await fixture.enforcementOutcome(response.requestId));
  }
);
```

**Important note:** If policy `requiredRevision=18` took effect before commit, a `COMMITTED` outcome is a **security failure** under that consistency contract. The test above illustrates only **version capture**, not fence activation timing. A dedicated test must pin the required fence to prove no commits happen under old revisions.

### Testing the version fence

```ts
test("sensitive action never commits using policy below required fence",
  async () => {
    await fixture.resetInvoice(
      "org_a", "invoice_a7", "submitted", "user_bob"
    );
    await fixture.grantRole(
      "user_bob", "finance_manager", "org_a"
    );
    await fixture.setRequiredPolicyRevision({
      policySet: "invoice-authorization",
      tenantId: "org_a",
      action: "invoice:approve",
      minimumRevision: 18
    });
    await fixture.pinPdpReplica("invoice-pdp-replica-b", 17);

    const before = await fixture.readInvoice(
      "org_a", "invoice_a7"
    );
    const outboxBefore = await fixture.countOutbox(
      "org_a", "invoice_a7", "InvoiceApproved"
    );
    const response = await api.approveViaReplica({
      replica: "invoice-pdp-replica-b",
      as: "user_bob",
      tenantId: "org_a",
      invoiceId: "invoice_a7"
    });

    expect([409, 503]).toContain(response.status);
    const evidence = await fixture.decisionForRequest(response.requestId);
    expect(evidence.evaluatedPolicy.revision).toBe(17);
    expect(await fixture.enforcementOutcome(response.requestId))
      .toBe("BLOCKED_STALE_POLICY");
    expect(await fixture.readInvoice("org_a", "invoice_a7"))
      .toEqual(before);
    expect(await fixture.countOutbox(
      "org_a", "invoice_a7", "InvoiceApproved"
    )).toBe(outboxBefore);
  }
);
```

### Cache origin version

```ts
test("cache hit preserves original decision policy version", async () => {
  await fixture.createCachedPermit({
    actorId: "user_bob",
    tenantId: "org_a",
    action: "invoice:approve",
    invoiceId: "invoice_a7",
    policyRevision: 17,
    originDecisionId: "dec_17"
  });
  await fixture.activatePolicy("invoice-authorization", 18);

  const response = await api.requestDecisionFromCache({
    as: "user_bob",
    tenantId: "org_a",
    invoiceId: "invoice_a7"
  });
  const evidence = await fixture.decisionForRequest(response.requestId);
  expect(evidence.decisionSource).toBe("CACHE");
  expect(evidence.originDecisionId).toBe("dec_17");
  expect(evidence.originPolicy.revision).toBe(17);
  if (evidence.evaluatedPolicy !== null) {
    expect(evidence.evaluatedPolicy.revision).toBe(17);
  }
});
```

**Note:** The test fixture must deliberately allow observing a cache hit (even if the PEP later blocks the stale entry) rather than invalidating it so the request gets re-evaluated. If a system uses `evaluatedPolicy=null` for cache hits and `originPolicy=v17`, assert `originPolicy`; if it populates `evaluatedPolicy` from origin, it must be v17. Never force one single log model across all SDKs; what is mandatory is **never pretending a cache hit is a fresh v18 evaluation**.

## 36. TypeScript tests: Deny, missing policy, and audit outcomes

```ts
test("policy unavailable records no invented evaluated version", async () => {
  await fixture.makePolicyBundleUnavailable(
    "invoice-authorization"
  );
  const response = await api.approveInvoice({
    as: "user_bob",
    tenantId: "org_a",
    invoiceId: "invoice_a7"
  });

  expect(response.status).toBe(503);
  const event = await fixture.securityEventForRequest(response.requestId);
  expect(event.reasonCode).toBe("POLICY_NOT_LOADED");
  expect(event.evaluatedPolicy).toBeNull();
  expect(event.enforcementOutcome).toBe("BLOCKED_BEFORE_SIDE_EFFECT");
});

test("Permit then DB conflict does not log business COMMITTED", async () => {
  await fixture.seedValidApproverScenario();
  await fixture.forceResourceVersionConflictAfterPdp();

  const response = await api.approveInvoice({
    as: "user_bob",
    tenantId: "org_a",
    invoiceId: "invoice_a7"
  });
  expect(response.status).toBe(409);

  const decisions = await fixture.decisionsForRequest(response.requestId);
  expect(decisions.some(d =>
    d.effect === "Permit" && d.evaluatedPolicy !== null
  )).toBe(true);
  expect(await fixture.hasCommittedAuditEvent(response.requestId))
    .toBe(false);
});

test("cross-tenant Deny log does not leak resource details", async () => {
  await fixture.seedInvoice({
    tenantId: "org_b",
    id: "invoice_b9",
    creatorId: "user_lan",
    status: "submitted"
  });
  const response = await api.approveInvoice({
    as: "user_bob",
    tenantId: "org_b",
    invoiceId: "invoice_b9"
  });
  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain("user_lan");
  expect(await fixture.hasCrossTenantMutation()).toBe(false);
});
```

Ensure fixtures grant Bob a **valid role in tenant A** so tenant B tests truly exercise isolation rather than passing only because Bob is unauthenticated. In the DB conflict test, verify an **initial Permit existed** prior to conflict rather than accepting a `409` from validation errors.

## 37. Test matrix for Log policy version

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | PDP v17 evaluates Permit | Logs evaluated v17, accurate digest |
| 2 | PDP v18 evaluates Deny SoD | Logs evaluated v18 and deny rule ID |
| 3 | v17 and v18 share same build via hot reload | Does not falsely log app build as policy version |
| 4 | Active pointer changes between evaluate and log | Logs snapshot actually used, not current pointer |
| 5 | Policy v18 staged while v17 active | Logs evaluated v17 |
| 6 | Gateway on v18, service on v17 | Two decision records with separate versions |
| 7 | Worker on v18, API enqueue on v17 | Two decision records at two distinct times |
| 8 | Different policy sets sharing revision 18 | Namespaces never conflated |
| 9 | Same policy revision, different digests | Detects integrity/release conflict |
| 10 | Bundle digest differs from real raw artifact | Rejects bundle/evidence or flags invalid |
| 11 | Invalid bundle issuer | Version not treated as trusted |
| 12 | Evaluator incompatible with policy rule | Indeterminate/blocked with accurate reason |
| 13 | Combining `deny-overrides` changes version | Logs accurate combining algorithm |
| 14 | Multiple sub-policy bundles | Logs evaluated effective manifest/components |
| 15 | Tenant override v4 for org_a | Logs accurate tenant policy component |
| 16 | Override for org_b appears in org_a request | Never used or mislogged |
| 17 | Source membership rev80, required rev81 | No high-risk Permit; logs stale facts |
| 18 | Resource ACL rev42 updates to rev43 | Logs accurately evaluated ACL revision |
| 19 | Policy v18, stale invoice status version | Logs fact versions and conflict |
| 20 | Role rev81 and invoice snapshot inconsistent | Indeterminate or consistency guard triggered |
| 21 | Cached Permit from v17, engine active v18 | OriginPolicy v17; never pretends evaluated v18 |
| 22 | Cached Deny from v17 under policy v18 | Logs origin v17; handles stale deny per SLA |
| 23 | Cache key missing tenant | Cross-tenant leak test must fail |
| 24 | Cache key missing action | Never reuses `read` for `approve` |
| 25 | Cache key missing resource/owner context | Never reuses BOLA decision |
| 26 | Cache expires while PDP unavailable | Never fails open using stale Permit |
| 27 | Cache invalidation event lost | Freshness requirement catches it; no out-of-SLA access |
| 28 | Required policy v18 while evaluated v17 | PEP blocks before mutation |
| 29 | Client-supplied required revision | Never treated as issuer authority |
| 30 | Session token has old role claim | Logs fact revision; enforces current authority policy |
| 31 | PDP `Permit` while PEP blocks obligation | Logs original Permit + blocked enforcement |
| 32 | PDP `Deny` | Logs version + reason; zero side effects |
| 33 | PDP `NotApplicable` | Default deny; logs policy scope |
| 34 | PDP `Indeterminate` | Fails closed with reason; never fakes Permit |
| 35 | Policy bundle fails to load | EvaluatedPolicy null; logs error safely |
| 36 | Policy times out after partial rules | Never fabricates policy identity; follows evaluator evidence contract |
| 37 | Reauth required under v18 | Logs obligation version; no raw OTP |
| 38 | SoD rule v18 prevents self-approve | Logs rule ID and performs no business commit |
| 39 | MFA valid, wrong tenant membership | Denies per business policy |
| 40 | Request already blocked at gateway | Never fabricates downstream service decision that didn't happen |
| 41 | Internal gRPC bypasses gateway | Service PEP still evaluates and logs version |
| 42 | Policy v18 active in partial regions | Instance/evaluated revisions observable |
| 43 | Rollback semantics from v18 back to v17 | Releases new revision v19; audits rollout |
| 44 | Late old policy update arrives after v19 | Does not auto-downgrade |
| 45 | Policy bundle with invalid signature | Rejects; logs issuer/integrity failure |
| 46 | Feature flag changes under same policy version | Logs relevant config version/refs |
| 47 | Inline rule in code | Logs codeRuleId/build/commit per contract |
| 48 | New app build running old policy | Does not report new evaluated policy |
| 49 | Client sends `x-policy-version:99` | Ignores/distrusts header |
| 50 | Malicious resourceName injects newlines | Structured logs create no fake events |
| 51 | Malicious `reasonCode=Permit` in body | Server reason allowlist prevents override |
| 52 | Log contains access token/OTP | Privacy test FAILS |
| 53 | Log contains raw sensitive PIP attributes | Redacted; references per policy |
| 54 | Tenant admin A queries tenant B logs | Denied; leaks no counts/facets |
| 55 | Unauthorized audit export | Denied and access attempt audited |
| 56 | Audit writer has permission to delete all logs | Least privilege test FAILS |
| 57 | Audit event altered with independent checkpoint | Tamper detection catches it |
| 58 | Both hash chain and root attacker-controlled | Never claims guaranteed tamper resistance |
| 59 | PDP Permit followed by DB rollback | Does not log business COMMITTED |
| 60 | DB commits successfully, outbox publish delayed | Commit evidence stays durable |
| 61 | Outbox publishes same event ID/digest twice | Sink deduplicates idempotently |
| 62 | Same event ID with different payload | Integrity conflict/quarantined |
| 63 | Sink outage before high-risk mandatory-audit mutation | Fails closed or enforces policy durability barrier |
| 64 | Decision log delayed past rollout | Records evaluation-time version, not ingest time |
| 65 | Clock skew between PDP and PEP | Never infers revision order from timestamps alone |
| 66 | Aggregate versions arrive out of order in worker | Reconciles/guards; does not overwrite state |
| 67 | Historic domain event actor later revoked | Does not mechanically reauthorize committed history |
| 68 | Incident requires replaying v17 decision | Snapshot evidence/limitations clear; zero side effects |
| 69 | Required v18 while evaluator logs v18 with stale facts | Never treats policy version alone as proof of freshness |
| 70 | Positive read/approve matching version/role/resource/tenant | Logs Permit and business outcome matching DB |

### What to verify when tests finish?

**Positive path:** Logs contain trusted evaluated policy identity/digest and accurate fact references; result complies with policy; PEP/commit audits match database version/transaction if committed.

**Negative path:** Decision logs hold accurate version or `null` when unevaluated; Deny/Indeterminate/blocked outcome; **zero unauthorized DB mutations, role grants, queue jobs, outbox successes, exports, or notifications**.

**Fault injection:** Delays, reordering, duplicates, crashes, and network partitions must never forge v18 logs for v17-evaluated requests or cause the PEP to fail open without evidence.

## 38. Scenario exercises with solutions

### Scenario A — Logging current version instead of evaluated version

Engine evaluates v17 at 10:00:00, rollout activates v18 at 10:00:01, logger reads `activeRevision=18` at 10:00:02. Log says `Permit@18`. What went wrong?

**Solution:** Policy version was fetched after evaluation. Capture `snapshot.identity` from the immutable handle actually used, logging `Permit@17`. If required v18 took effect prior to commit, the PEP must block per the freshness contract.

### Scenario B — Policy is current, but role is stale

Identity DB revoked Bob at rev81. PDP runs policy v18, yet PIP still has rev80 and returns `Permit`. Can you conclude permissions were enforced accurately just from `policyVersion=v18`?

**Solution:** No. Check membership revision/freshness and authority consistency; when policy requires rev81, a `Permit` on rev80 is insufficient. Log both policy v18 and facts rev80, and record PEP blocked/Indeterminate accurately.

### Scenario C — Gateway and service run different rules

Gateway runs `gateway-routes@7` and service runs `invoice-authorization@18`. A developer stamps `policyVersion=18` on every span in the trace.

**Solution:** Wrong. Each decision has its own namespace/revision/digest/effect. Correlation IDs link decisions, rather than making them share a policy.

### Scenario D — Cache hit after rollout

PDP already activated v18, yet a cached Permit was produced by v17. Logger reads active v18 and records `policyVersion=18`.

**Solution:** Must record `decisionSource=CACHE`, `originPolicy=v17`, and cache validity; if v17 is below the minimum fence, PEP blocks. A cache hit is not a re-evaluation.

### Scenario E — Same revision, different digest

Two PDPs both report `invoice-policy@18` with different digests. The team says "both are v18 so they are in sync".

**Solution:** Could indicate artifact drift, publish conflict, or compromise. Verify publisher/digest/canonical bundle and quarantine/alert per policy rather than trusting revision numbers alone.

### Scenario F — Policy rollback

Security restores v17 semantics after v18 caused bugs by letting workers re-consume an `ActivateRevision=17` message.

**Solution:** Prone to downgrade attacks from delayed messages and confuses forensics. Issue a new approved revision (e.g., v19) carrying the desired semantics, with its own digest/issuer/audit, and protect the minimum accepted revision.

### Scenario G — Permit followed by transaction rollback

PDP returns Permit under `invoice-policy@18`, but DB UPDATE affects 0 rows because the invoice was cancelled. Controller logs `approved success`.

**Solution:** Separate PDP decisions from business outcomes. Log `Permit@18` and `CONFLICT_NOT_COMMITTED`; emit neither `InvoiceApproved` outbox nor `BUSINESS_COMMITTED` audit.

### Scenario H — Policy driven by feature flags

Global `invoice-policy@18` uses tenant flag `sod_enabled`. Org A enables it, Org B disables it per approved config. Two services both log v18 yet produce opposite outcomes.

**Solution:** Do not conclude a bug from v18 alone. Log verified tenant, feature flag revision/value evidence, and resource facts. Inspect policy combining and tenants to explain the divergence.

### Scenario I — Decision replay for investigation

Audit stores policy v18, but the role/grant DB retains only current state rev120; rev81 data was purged. Investigator replays v18 against current roles and claims that was the past decision.

**Solution:** Replay cannot fully reproduce the decision due to missing historical PIP facts. Record `PARTIAL_REPRODUCTION`/evidence gap, query retained valid snapshots if available; never fabricate historical conclusions from present data.

### Scenario J — User self-reports version

Client sends `X-Policy-Version: 99`, and the service writes that header into the audit log to assist support. Is this safe?

**Solution:** It may be stored separately as an **untrusted client claim** if needed for diagnostics, but must never be labeled evaluated/required policy version or used to grant access. Trusted versions must come from verified PDP/control-plane metadata.

### Scenario K — Audit sink loses connectivity

Action `tenant:delete` requires mandatory auditing. The app still executes the deletion, merely calling `console.error` that the sink is down and hoping logs resend later.

**Solution:** Fails mandatory audit compliance. Require a proper durability barrier (e.g., transactional outbox) before mutation; fail closed if mandatory evidence cannot be guaranteed. Define clearly whether remote sink ACK is mandatory or a local durable record suffices.

### Scenario L — Logging every role/ACL for easy debugging

A team wants to serialize all roles, ACLs, session claims, request bodies, and access tokens into every `AUTHZ_DECISION` for complete forensics.

**Solution:** Increases secret/PII exposure risk and retention costs. Log policy digest/revision, fact revision references, reason codes, and evidence references; store sensitive snapshots only if genuinely required in encrypted storage with separate access/retention policies, never logging tokens/OTPs.

## 39. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Logging `latestPolicyVersion` | Logs wrong evaluated version | Capture snapshot identity inside PDP |
| Using bare `v18` without namespace | Mixes multiple policy sets | Bundle ID + revision + digest |
| Logging app build as policy under hot-reload | Unknown active rules | Identify the rules/bundle actually executed |
| Logging v18 when serving cached Permit from v17 | Masks stale allow | Origin decision/version and cache metadata |
| Logging v18 without fact revisions | Misses stale PIP | Membership/ACL/resource/tenant evidence |
| Rewriting PEP block into PDP Deny | Loses evidence of blocked Permit | Separate decision effect and enforcement |
| Logging `COMMITTED` right after PDP Permit | Fabricates success | DB transaction/outbox outcome |
| Trusting client `x-policy-version` | Audit poisoning and broken authority | Verified PDP/control-plane metadata |
| Logging raw context/tokens/PII | Leaks sensitive data | Allowlisted DTOs and redaction |
| Logging only successful requests | Loses probing/bypass signals | Audit denied/indeterminate attempts |
| Using trace sampling for mandatory audits | Loses high-risk evidence | Dedicated durable security audit |
| Allowing audit writers to delete/edit evidence | Actors can hide tracks | Append-only + separation of privileges |
| Treating digest/WORM as proof policy was right | Overlooks bad source facts | Reconciliation/snapshot verification |
| Collapsing all PEPs into one version | Cannot isolate faulty service | Per-decision policy identity |
| Defining a revision fence without PEP checks | Stale allows still slip through | Enforce required/fact freshness before commit |

## 40. Implementation checklist for Log policy version

- [ ] Are namespace and revision clearly defined for every policy set/bundle?
- [ ] Are immutable artifacts/digests and trusted issuer/publisher provenance in place?
- [ ] Does the engine hold the exact policy snapshot/manifest during evaluation rather than reading latest afterward?
- [ ] Are required, staged, active, and **evaluated** revisions distinguished?
- [ ] Are policy set ID, evaluated revision, digest, and evaluator version logged where available?
- [ ] For composite policies, are effective manifests/combining algorithms or component references logged?
- [ ] For inline policies, are real code/module revisions logged instead of masquerading as bundles?
- [ ] Are policy rule IDs/reason codes emitted by the evaluator and subject to access control/allowlists?
- [ ] Are subject, workload, action, tenant, and resource verified on the server?
- [ ] Are membership, ACL, tenant, and resource revision references saved when relevant?
- [ ] Do we avoid treating version vectors as proof of consistent snapshots without a coordination protocol?
- [ ] Do cache hits include `decisionSource=CACHE`, origin version, and validity?
- [ ] Does the PEP verify policy freshness/required fences and fail closed when high-risk evidence is missing?
- [ ] Are `Deny/NotApplicable/Indeterminate` logged accurately without inventing versions when policy failed to load?
- [ ] Are reauth, SoD, audit obligations, and fulfillment references logged appropriately?
- [ ] Does each gateway/service/worker emit its **own** decision evidence without overwriting metadata?
- [ ] Do async commands record execution-time decision versions rather than substituting enqueue-time versions?
- [ ] Is `Permit` separated from enforcement outcome/business commit/rollback?
- [ ] Are commit audits/outboxes bound to `decisionId` and written atomically when required by policy?
- [ ] When mandatory audit is unavailable, do high-risk mutations fail closed or meet equivalent durability guarantees?
- [ ] Are duplicates, out-of-order events, and sink backlogs handled with reconciliation?
- [ ] Do audit events include schema version, request/correlation/decision IDs, and trusted timestamps?
- [ ] Are passwords, OTPs, raw tokens/cookies, private data, and full PIP attributes excluded from logs?
- [ ] Are log viewers/exports protected by tenant/case/field-level authorization?
- [ ] Does structured logging prevent injection/stored XSS and detect same-ID/different-digest conflicts?
- [ ] Do policy release/activation/rollback and instance readiness have separate audits?
- [ ] Do metrics/alerts detect stale policies, digest conflicts, fact lag, and missing evidence?
- [ ] Are hot reload, cache origin, policy skew, fault injection, and rollbacks tested?
- [ ] Do negative tests verify **no DB mutations/outbox success** on Deny/Indeterminate/stale policy?
- [ ] Are historical reproducibility limits and evidence retention defined?

## 41. Conclusion

**Log policy version** is not just adding an integer field to a log line. Meaningful evidence must state **which policy set, revision/digest was actually evaluated, by which evaluator, for which actor/action/resource/tenant and fact revisions, producing what effect and enforced how by the PEP**. These details distinguish **policy drift**, stale caches, outdated PIP data, tenant scope mismatches, incompatible rule versions, and business conflicts.

In multi-service architectures, every PEP/PDP may apply different policies; each decision must preserve its **own** policy identity, connected via decision/correlation/causation references. For high-risk actions, a **Permit decision** is not itself a **business commit**: transaction guards, audit outboxes, and reconciliation are needed for accurate conclusions.

Combining **immutable policy snapshots, verified digests/issuers, revision evidence, server-side PEPs, least privilege, deny by default, fail closed, structured privacy-conscious audits, and fault-injection testing** enables systems not only to make accurate decisions, but also to **explain under which exact policy each decision was made**, supporting policy governance, access-control investigations, and ongoing security improvements.
