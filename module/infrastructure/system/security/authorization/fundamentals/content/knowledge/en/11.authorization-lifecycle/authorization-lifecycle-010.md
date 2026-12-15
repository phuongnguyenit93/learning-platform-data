# Preserving Evidence — Recording and Safeguarding Justification in the Authorization Lifecycle

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, every access request can be described by **subject – action – resource – context**. The system authenticates the subject, collects attributes, evaluates RBAC/ABAC or object-level permissions, and then **enforces** the decision server-side. For auditing, incident investigation, proving permission revocation, and improving policies, the system must **preserve evidence** of the key steps in this lifecycle.

**Preserving evidence** does not mean dumping entire requests into logs. Evidence must be **sufficient to reconstruct the access story**, with clear provenance and timestamps, protected from unauthorized modification, without leaking tokens, customer data, or sensitive attributes. A log line saying `"access allowed"` is insufficient to tell which policy permitted it, on which resource, in which tenant, or whether the real operation succeeded.

## 1. What Is Authorization Evidence?

In authorization, **evidence** is the set of trustworthy data and trails retained to answer:

- **Who** made the request? Which source authenticated the principal, and did an actor act on someone else's behalf?
- **What was requested?** Was the specific action `document:read`, `invoice:approve`, or `member:grant-role`?
- **Which object?** What resource and tenant did the server actually identify?
- **On what basis was the decision reached?** Policy version, permission/relationship type, key context data, or reason code.
- **What did the PDP decide?** `Permit`, `Deny`, `NotApplicable`, or `Indeterminate`?
- **What did the PEP do?** Blocked, allowed onward execution, enforced obligations, or terminated with an error?
- **What actually happened in the business domain?** Was data read, was a grant written, did the transaction commit or roll back?
- **Can it be verified again?** Are events correlated, logically ordered, stored durably, and protected against tampering/deletion?

These answers support **accountability**, yet do not by themselves prove "the action was certainly lawful" or "the decision was certainly right". An audit log emitted by a compromised component could be forged or skipped; thus evidence trustworthiness depends on capture architecture, access controls, and integrity protections.

### Distinguishing Four Layers of Data

| Layer | Example | Goal | Limitation |
| --- | --- | --- | --- |
| **Authentication trail** | Verified session/token; principal ID; assurance level | Know identity origin | Valid token does not prove permission |
| **Decision evidence** | Action, resource ID, policy version, `Permit`/`Deny`, reason code | Explain PDP's decision | `Permit` does not prove the action executed |
| **Enforcement evidence** | Whether PEP passed or blocked; whether obligations held | Prove the system enforced policy | Passing does not mean transaction committed |
| **Business evidence** | Grant created, invoice approved, record got new version | Cross-check real-world impact | Does not replace the authorization decision record |

A request may receive `Permit`, then fail because transaction preconditions changed. If only `"Permit"` is saved, investigators may mistakenly conclude the invoice was approved. Conversely, a successful transaction lacking any PEP trail is an anomaly to investigate, never an excuse to assume "authorization happened".

## 2. How Does Evidence Follow the Authorization Lifecycle?

An illustrative processing sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as PEP / API
    participant I as PIP / Attribute Store
    participant D as PDP
    participant B as Business / DB
    participant L as Audit pipeline
    C->>P: Request + session/token
    P->>P: Authenticate, assign requestId
    P->>I: Load subject, resource, tenant, context
    I-->>P: Attributes and versions
    P->>D: Authorization request
    D-->>P: Effect, reason, policy version
    P->>L: Decision event
    alt Deny / Indeterminate / NotApplicable
        P->>L: Enforcement denied event
        P-->>C: Non-permitting response
    else Permit
        P->>B: Execute with guards / transaction
        B-->>P: Committed or rolled back
        P->>L: Outcome event
        P-->>C: Corresponding response
    end
```

The **PEP (Policy Enforcement Point)** is responsible for halting actions without a valid `Permit`; the **PDP (Policy Decision Point)** evaluates policies; the **PIP (Policy Information Point)** supplies attributes and relationships from trusted sources; the **PAP (Policy Administration Point)** manages policies and versions. The audit pipeline receives events and protects them per system requirements.

Each box in the diagram does not have to be a separate microservice. What is mandatory are **observable responsibility boundaries**, and never letting a PDP log entirely replace evidence of whether the PEP blocked or executed the action.

### A Timeline Example

Suppose Alice calls the API to approve invoice `invoice_27` in tenant `org_a`:

1. 09:00:00 — Server verifies session, binds `actorId=usr_alice` and `requestId=req_501`.
2. 09:00:00 — PIP loads approver role, tenant, invoice state, amount, limits, and creator from authoritative sources.
3. 09:00:01 — PDP returns `Permit` under `invoice-approve-policy@v7` with reason code `APPROVAL_WITHIN_LIMIT`.
4. 09:00:01 — PEP prepares to update under conditions that the invoice is still `submitted`, tenant matches, and version is unchanged.
5. 09:00:01 — DB commits status to `approved` and writes event `INVOICE_APPROVAL_COMMITTED`.

Three related yet distinct facts emerge: **request**, **decision**, and **execution outcome**. If at step 4 someone else already approved the invoice first, the outcome must be `CONFLICT/ROLLED_BACK` even though the initial `Permit` was accurate at evaluation time.

## 3. Which Fields Should Be Preserved?

An **audit event schema** should be designed for necessity, stability across services, and versioning. Useful field groups include:

| Group | Illustrative Fields | Value During Investigation |
| --- | --- | --- |
| Event identity | `eventId`, `schemaVersion`, `eventType` | Avoids record confusion and distinguishes schema versions |
| Correlation | `requestId`, `traceId`, `operationId` | Connects decisions to execution/DB across services |
| Timing | `occurredAt`, `recordedAt` | Distinguishes action time from ingestion time |
| Subject | `actorId`, `principalType`, `delegatedSubjectId` if any | Distinguishes human callers, service accounts, and delegations |
| Request | `action`, `resourceType`, `resourceId` | Traces exact action on exact object |
| Scope | `resourceTenantId`, `authorizationScope` | Detects tenant/project scope violations |
| Decision | `decisionEffect`, `reasonCode` | Identifies `Permit`, `Deny`, `Indeterminate`... |
| Policy | `policyId`, `policyVersion` or digest | Traces the rule set evaluated at that moment |
| Relevant attributes | Source names, versions/etags, verified predicates | Confirms data freshness without dumping all data |
| Execution | `enforcement`, `outcome`, `resourceVersionAfter` | Separates allowed, blocked, and committed transactions |
| Environment | `service`, `instanceId` if needed, `environment` | Identifies processing path and incident blast radius |

Not every field is mandatory on every event type. For example, `UNAUTHENTICATED` may lack a principal ID; `NOT_FOUND` may lack `resourceTenantId`. **Never fabricate placeholder values** or return details the caller is unauthorized to know just to populate a schema.

### Action, Scope, and Decision Must Come from Server Data

A log containing `role=admin` sent by the client does not prove the actor is an admin. Evidence is meaningful only when permission fields come from authoritative sources post-authentication. `tenantId` in audits should be the **resource's real tenant**, not merely a query parameter passed by the caller.

For sharing investigations, distinguish **grantor (actor)**, **grantee**, and **resource**. For service-to-service/delegation flows, you may also need workload identity, initiating actor, and represented subject per the approved delegation model.

## 4. Audit Event Example: Decision and Outcome Are Two Records

Suppose an app receives `document:share` from a document owner in tenant A. **The JSON below uses illustrative data**, not real events:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_1001",
  "eventType": "AUTHORIZATION_DECIDED",
  "requestId": "req_501",
  "occurredAt": "2026-11-28T09:00:01Z",
  "actorId": "usr_alice",
  "principalType": "user",
  "action": "document:share",
  "resourceType": "document",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "decisionEffect": "Permit",
  "reasonCode": "OWNER_ALLOWED_TO_SHARE_VIEW",
  "policyId": "document-share",
  "policyVersion": "v4",
  "attributeVersions": {
    "actorMembership": 12,
    "documentAuthorization": 8
  },
  "decisionSource": "PDP",
  "fromCache": false
}
```

After the PEP verifies write conditions inside the transaction, another event reflects the outcome:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_1002",
  "eventType": "AUTHORIZATION_ENFORCED",
  "requestId": "req_501",
  "occurredAt": "2026-11-28T09:00:02Z",
  "actorId": "usr_alice",
  "action": "document:share",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "enforcement": "EXECUTED",
  "outcome": "COMMITTED",
  "granteeId": "usr_bob",
  "grantedPermission": "view",
  "grantId": "grant_93",
  "resourceAuthorizationVersionAfter": 9
}
```

**Why not just log `"success": true`?** Because `Permit`, `EXECUTED`, `COMMITTED`, and HTTP `2xx` represent different layers. A record may show PDP `Permit` yet PEP blocked due to an unfulfilled mandatory obligation; or PEP entered a transaction yet DB rolled back. Separating events enables accurate reconstruction.

**Internal reason codes** should be standardized values (e.g., `TENANT_MISMATCH`, `MISSING_SHARE_PERMISSION`, `PIP_UNAVAILABLE`). Never write raw policy expressions containing secrets/PII into events; to cross-check exact policy contents, store **version/digest** and keep policy artifacts in a controlled store.

## 5. Preserving Attribute Evidence Without Over-Collecting Data

With **ABAC** and **ReBAC**, decisions depend on changing data: roles, memberships, ACLs, owners, classifications, document-to-project relationship paths, MFA, or time. Two opposing risks exist:

1. **Storing too little:** Cannot explain why a decision resulted in `Permit`.
2. **Storing too much:** Logs turn into a trove of tokens, personal info, business secrets, and multi-tenant data.

Choose retention granularity per audit policy:

| Info Needed for Reconciliation | Generally Suitable Storage | What to Avoid |
| --- | --- | --- |
| Evaluated role | Role code and **scope/assignment version** if permitted | Dumping all unrelated accounts, groups, and rights |
| Tenant boundary | Real tenant ID + source/version | Listing every tenant the subject belongs to |
| Resource owner | `ownerMatched=true/false`, or owner ID when needed and allowed | Exposing owner in responses to unauthorized callers |
| ACL / relationship | `aclVersion`, `relationshipRevision`, applied relationship type | Dumping all project ACLs on every request |
| Step-up authentication | `mfaSatisfied=true`, assurance level, expiry if needed | Access tokens, OTPs, recovery codes, or session secrets |
| Time conditions | Server timestamp, policy, and time-window ID | Using client-reported time as truth |
| Approval limits | Reason code and limit version; amount only if genuinely needed and classified | Mass logging sensitive financial details |

**Storing IDs/versions alone does not always suffice to reconstruct decisions.** If source records are later edited or deleted, IDs and versions can no longer look up the old snapshot. For high-risk actions, consider keeping a **minimal redacted snapshot**, controlled immutable history records, or hashes bound to separately preserved artifacts. Clearly define desired reproducibility, cost, and privacy limits.

### Attaching Provenance to Decision Data

A trustworthy attribute carries not just a value, but **source** and **freshness**. For example:

```text
membership.role = "approver"
membership.source = "membership-db"
membership.revision = 42
membership.fetchedAt = 09:00:00.400Z
resource.tenantId = "org_a"
resource.source = "invoice-repository"
resource.revision = 7
```

Logs do not need every raw value, yet the system needs a reliable way to know **which source** the policy used, how fresh the record was, and whether caching/sync lag occurred. Especially for a `Permit` issued after permission revocation, `fromCache` and attribute versions can be critical investigation leads.

## 6. Evidence Integrity: More Than Appending a Log Line

Audit evidence is only valuable if protected against **modification, deletion, forgery, and event loss** within the system's threat model.

Controls to consider:

- **Append-only/WORM:** restricts altering or deleting written records; WORM (write once, read many) is one control layer, not an absolute guarantee against tampering in all scenarios.
- **Separation of privileges:** business APIs may **emit events**, yet must not implicitly hold permission to edit history or alter retention policies. Operators and log viewers also require least privilege.
- **Encryption and access control:** protect data in transit and at rest, restricting read access by role/tenant.
- **Hashes, signatures, or hash chains:** help detect post-write tampering; require key management, trusted anchors, and periodic verification.
- **Backup/durability and anti-loss:** persist with appropriate durability, monitor queues, retry idempotently, and alert when events fail to ingest.
- **Time synchronization:** use managed server clocks, storing both `occurredAt` and `recordedAt` when needed; never rely on timestamps alone for strict ordering.
- **Schema versioning:** parsers and audit tooling must handle older event schemas as schemas evolve.

### Does a Hash Chain Prove "Logs Were Not Forged"?

A chain `hash_i = H(hash_(i-1) || canonical(event_i))` can **detect chain tampering** when the root hash/anchor is held independently, write ordering is deterministic, and canonicalization is consistent. However:

- If an attacker holds permission to **rewrite the entire chain and anchor**, they can recompute a fresh chain.
- If an event **was never emitted**, a hash chain remains internally consistent despite the missing event.
- If clocks are wrong or producers spoof actors, hashes do not verify the truthfulness of input facts.

Therefore, hashes, signatures, WORM, separated operational privileges, missing-event monitoring, and cross-checking against DB/outbox are **complementary layers**, never replacements for one another.

## 7. Privacy, Tenant Scoping, and Retention

Audit logs often hold **identifying information and behavioral trails**, sometimes more sensitive than a single business record because they aggregate activity across features.

### Purpose-Bounded Minimization

Never log raw:

- Access tokens, refresh tokens, API keys, session cookies, passwords, OTPs, secrets, or bearer share links.
- Full request/response bodies containing documents, customer data, internal notes, or sensitive payloads.
- Unnecessary policy payloads/ACL details just to explain a `Deny`.
- Recipient details or IP/device granularity beyond approved needs.

Use **internal IDs, category codes, versions, check outcomes, redacted data**, or store detailed evidence in a separately gated authorization vault when truly necessary.

### Never Let Audits Cross Tenant Boundaries

In multi-tenant systems, letting a tenant A user read tenant B logs is also an **authorization vulnerability**. Authorize **audit readers** just like any other resource, including scope, action, access purpose, and support policies.

Even with centralized storage, audit search APIs must never accept `tenantId` from the client as proof of permission to view that tenant. When an admin loses permissions, audit queries over sessions/caches must reflect that revocation.

### Retention and Deletion

No single retention period fits all products. Retention policies must be based on **audit purpose, risk level, confirmed legal/contractual requirements, privacy, and cost**. Document:

1. Which event types must be kept and at what detail level.
2. Retention duration, storage location, geographic region, and access rights.
3. Legal hold mechanisms during formal investigations per approved workflows.
4. Secure deletion/destruction upon expiration, including replicas and indexes, per applicable policy.
5. Verification that deleted data is no longer queryable through unmanaged analytics copies.

A WORM store or evidence hold does not implicitly override data protection obligations; conflicts between retention and deletion rules must be resolved in system design and operational policy.

## 8. Event Recording Reliability: Audit Succeeded or Failed?

**Evidence can be lost** if producers crash, message brokers fail transiently, or logging pipelines overload. Never call a logging function without awaiting/confirming and assume evidence was captured.

| Write Approach | Advantage | Risk / Mitigation |
| --- | --- | --- |
| Synchronous write before execution | Clear confirmation of receipt | Adds latency; still needs durability and post-commit outcome |
| Async write after response | Higher throughput | Crashes can drop events; requires retries, durable queues, monitoring |
| Transactional outbox | Event written in same DB transaction as business change | Requires outbox relay worker, idempotency, deduplication, backlog alerts |
| Centralized audit pipeline | Unified access/retention policies | Does not automatically guarantee producers emit every event |

### Choosing Fail-Safe Behavior by Risk Level

For ordinary `document:read`, the system might proceed on `Permit` and emit audits via a durable queue per policy if audit rules allow. For ultra-sensitive actions like `policy:edit`, `member:grant-admin`, or `payment:approve`, policy may mandate **minimum evidence durably recorded or acknowledged by a trusted system before proceeding**; if unachievable, deny/fail safely.

There is no rule saying "every audit error must halt the entire system" for all use cases. Yet **never claim an audit was recorded** when a library merely queued an event in memory or sent best-effort without acknowledgment.

When writing events to an outbox inside a transaction, distinguish **outbox row committed** from **event delivered to audit store**. Across retries, a stable `eventId` and idempotent consumers prevent counting one action multiple times.

## 9. TypeScript Example: Generating Minimum Evidence at the PEP

The example below uses `invoice:approve` under a **hypothetical policy**: actor must be an approver in the right tenant, invoice `submitted`, cannot self-approve, amount within limit, and fresh MFA if policy requires. RBAC/ABAC checks run in the PDP; the PEP proceeds only upon receiving a valid `Permit`.

### Typed Events Without Privileged Client Fields

```ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
type Enforcement = "BLOCKED" | "EXECUTED";
type Outcome = "COMMITTED" | "ROLLED_BACK" | "NOT_EXECUTED";

type DecisionEvidence = {
  schemaVersion: 1;
  eventId: string;
  eventType: "AUTHORIZATION_DECIDED";
  requestId: string;
  occurredAt: string;
  actorId: string;
  action: "invoice:approve";
  resourceId: string;
  resourceTenantId: string;
  effect: Effect;
  reasonCode: string;
  policyVersion: string | null;
  inputVersion: number | null;
};

type EnforcementEvidence = {
  schemaVersion: 1;
  eventId: string;
  eventType: "AUTHORIZATION_ENFORCED";
  requestId: string;
  occurredAt: string;
  actorId: string;
  action: "invoice:approve";
  resourceId: string;
  resourceTenantId: string;
  enforcement: Enforcement;
  outcome: Outcome;
  resourceVersionAfter: number | null;
};

interface EvidenceStore {
  append(
    event: DecisionEvidence | EnforcementEvidence
  ): Promise<void>;
}

function decisionEvent(
  requestId: string,
  actorId: string,
  invoice: { id: string; tenantId: string; authzVersion: number },
  d: { effect: Effect; reasonCode: string; policyVersion?: string }
): DecisionEvidence {
  return {
    schemaVersion: 1,
    eventId: cryptoRandomEventId(), // CSPRNG / server identifier
    eventType: "AUTHORIZATION_DECIDED",
    requestId,
    occurredAt: new Date().toISOString(), // server clock
    actorId,
    action: "invoice:approve",
    resourceId: invoice.id,
    resourceTenantId: invoice.tenantId,
    effect: d.effect,
    reasonCode: d.reasonCode,
    policyVersion: d.policyVersion ?? null,
    inputVersion: invoice.authzVersion,
  };
}
```

`cryptoRandomEventId` is an **illustrative function**, not a standard TypeScript API. In real systems, events may include `traceId`, source revision, and service identity. Records must pass schema validation on write; clients must never inject `effect: "Permit"` or `actorId` into evidence.

### Endpoint Flow and Preventing History Distortion

Integration pseudocode:

```ts
// Request, repo, PDP, audit, and transaction functions are integration points.
const principal = await requireAuthenticatedPrincipal(request);
if (!principal) {
  return safeNoAccessResponse();
}
const invoice = await invoiceRepository.loadFromTrustedStore(
  request.params.invoiceId
);
if (!invoice) {
  return safeNoAccessResponse();
}

const requestId = trustedRequestId(request);
const decision = await pdp.evaluate({
  subjectId: principal.id,
  action: "invoice:approve",
  resourceId: invoice.id,
  resourceTenantId: invoice.tenantId,
  context: serverVerifiedContext(request),
});

await evidenceStore.append(
  decisionEvent(requestId, principal.id, invoice, decision)
);

if (decision.effect !== "Permit") {
  await evidenceStore.append({
    schemaVersion: 1,
    eventId: cryptoRandomEventId(),
    eventType: "AUTHORIZATION_ENFORCED",
    requestId,
    occurredAt: new Date().toISOString(),
    actorId: principal.id,
    action: "invoice:approve",
    resourceId: invoice.id,
    resourceTenantId: invoice.tenantId,
    enforcement: "BLOCKED",
    outcome: "NOT_EXECUTED",
    resourceVersionAfter: null,
  });
  return safeDeniedResponse(decision.effect);
}

// Write logic must guard exact tenant, active role,
// invoice state, and version; needs transaction/outbox per design.
const result = await approveInvoiceWithGuardAndOutbox({
  actorId: principal.id,
  invoiceId: invoice.id,
  tenantId: invoice.tenantId,
  expectedVersion: invoice.authzVersion,
  requestId,
});

return result.committed
  ? safeApprovedResponse()
  : safeConflictResponse();
```

In this pseudocode, `approveInvoiceWithGuardAndOutbox` **must record outcome evidence in the same transaction or an equivalently guaranteed mechanism**; logging only `Permit` and returning success fails to capture execution state when the transaction rolls back. For denied operations, if policy mandates durable logging before responding, handle `evidenceStore.append` errors strictly per policy.

This code **is not a runnable standalone endpoint**: helper functions, libraries, `request` types, and transaction mechanics are left abstract. PDP/PIP exception handling must also map to `Indeterminate` or safe errors, **never letting an exception default execution into Permit**.

### Where Should Evidence Sit in a Transaction?

Suppose invoice status updates and outcome events share the same DB:

```text
BEGIN TRANSACTION
  1. Check role/tenant conditions and current state with trusted guard
  2. UPDATE invoice SET status = approved, version = version + 1
     WHERE tenant_id = ? AND id = ? AND status = submitted AND version = ?
  3. If affected rows != 1: ROLLBACK, never report COMMITTED
  4. INSERT audit_outbox(eventId, requestId, outcome=COMMITTED, ...)
COMMIT

After commit:
  Worker relays outbox -> audit store, idempotent retry by eventId
```

This is a **conceptual outline**, not complete SQL. Guards must check **all security conditions that can change concurrently**; checking `status/version` alone is insufficient if a role is revoked mid-write. Appropriate permission locking/reads, grant versions, or a mechanism guaranteeing consistency between permissions and resources may be required.

## 10. Evidence for Deny, Indeterminate, and Decision Caches

### On `Deny` or `NotApplicable`

PEP does not execute the action. Records should contain effect, action, safely loggable resource/scope, and internal reason code. **Never** expose ACLs, owners, role lists, or other tenants in responses to unauthorized callers.

### On `Indeterminate` or Missing Attributes

If ACLs, memberships, classifications, or policies fail to load, the PDP may return `Indeterminate`. Log a `reasonCode` such as `PIP_TIMEOUT`, `REQUIRED_ATTRIBUTE_MISSING`, or `POLICY_EVALUATION_ERROR`, along with error source and policy version if known. Do not collapse everything into `Deny` if the organization needs to separate **valid denial** from **unable to evaluate**; yet at the PEP, **execute neither**.

### When Decisions Come from Cache

A `Permit` served from a decision cache must still **bind to the actual request** and current timestamp. Records may include `fromCache=true`, a safe cache key digest, expiration time, and represented policy/data versions if helpful for investigations. Never log raw tokens or cache keys containing sensitive information.

A previously valid `Permit` never justifies access after revocation. If caches failed to invalidate or source metadata was stale, audits help **detect** the issue, yet cannot "legitimize" an erroneous decision. Cache design must still guarantee TTL/version/invalidation within committed revocation latencies.

## 11. Reconciling Evidence by Events, Not Just Log Text

When investigating a role change, sources to cross-check may include:

1. `AUTHORIZATION_DECIDED` audit for `member:grant-role`.
2. `AUTHORIZATION_ENFORCED` audit and assignment-change event.
3. Role/membership history records (or versions) before and after.
4. Applied policy version and PAP policy-change trails.
5. Outbox records, queue transit times, and actual commit events.

If audits claim `COMMITTED` yet the DB shows no change, investigate duplicate events, rollbacks, sync errors, or forged logs. If the DB changed with zero PEP/PDP events, investigate un-instrumented routes, direct DB edits, or dropped events in the pipeline.

**Correlation does not equal strict timestamp ordering:** events from multiple services may arrive out of clock order. `requestId`, `eventId`, `operationId`, object versions, and transaction metadata are far more reliable than sorting purely by timestamp; if global ordering is required, design a dedicated ordering mechanism.

## 12. Evidence Preservation Test Matrix

Testing must ask not merely "was something logged?" but verify **accuracy, completeness, durability, and leak boundaries**:

| Scenario | Expectation |
| --- | --- |
| `viewer` reads permitted document | Decision trail exists with exact subject/action/resource |
| `viewer` attempts `document:share` | `Deny` recorded, zero `COMMITTED` events, no new ACL created |
| Tenant A user requests tenant B resource | No permission granted; audit identifies real scope where allowed; response hides tenant B |
| Valid token yet user lacks role | Authentication never converts into authorization; reasonCode reflects missing permission |
| PIP timeout or critical attribute missing | `Indeterminate`/appropriate error code, no `Permit`, minimal error-source info |
| PDP `Permit` yet transaction rolls back | Reconcilable `Permit` alongside `ROLLED_BACK`/no commit |
| Role revoked mid-write | Guard blocks unauthorized update; outcome never falsely reports `COMMITTED` |
| Cached `Permit` existed prior to revocation | Audit reflects cache source/version and system obeys allowed revocation lag |
| Policy changes from v3 to v4 | New events bind to new policy version; old version artifacts remain reconcilable |
| Actor is a delegated service | Distinguishes workload, actor, and represented subject when policy requires |
| Queue delivers duplicate event | Idempotent consumer; never interpreted as two business operations |
| Queue/audit store temporarily down | Retries/durable outbox or fail-safe behavior per policy; backlog alerts trigger |
| Event altered in store or sequence gap | Integrity checks and reconciliation detect within defined threat scope |
| Request payload carries access token/PII | Tokens and sensitive data never leak into audits |
| Tenant A admin searches tenant B audits | Denied unless specifically authorized/approved; no cross-tenant results |
| Logs read via export API | Audit/export endpoints enforce dedicated authorization, no ID bypass |
| Audit schema upgrades from v1 to v2 | Can parse both old and new events; recognizes missing fields rather than guessing |
| Retention expires | Retained/deleted per policy; no unmanaged residual copies |

### Practice Scenarios

**Scenario A.** A service returns `200 OK` after logging `AUTHORIZATION_DECIDED: Permit`. However, the role-change transaction failed. Is the current log enough to claim the role changed?

**Answer:** No. `Permit` is a decision, not a commit outcome. Separate outcome evidence and DB/outbox reconciliation are required; success responses must also reflect actual transaction state.

**Scenario B.** A system logs `actorId` and `action`, omitting tenant and resource ID. What problem arises when investigating tenant A rights used in tenant B?

**Answer:** You cannot determine which object or scope the decision applied to. Resource ID, real tenant, and policy/version are needed, with controlled access to audits.

**Scenario C.** A developer logs raw JWTs and full HTTP bodies "for complete evidence". Is this right?

**Answer:** No. That increases exposure risk for credentials and sensitive data. Store verified IDs/sources, reason codes, and purpose-limited minimal attributes/versions; never log secrets.

**Scenario D.** A hash chain is used for audits, yet the same service holds permission to edit/delete logs and replace the hash anchor. Can tampering always be detected?

**Answer:** No. If an attacker controls both the chain and the anchor, they can rebuild a valid chain. Privilege separation, independent anchors, storage controls, and missing-event monitoring are needed.

**Scenario E.** The audit service fails, yet the `platform_admin` granting API proceeds and logs only debug text to RAM. What is wrong?

**Answer:** It violates evidence requirements for high-privilege actions. Policy must state minimum evidence that must durably persist before granting; otherwise block/fail safely.

## 13. Implementation Checklist

- [ ] Clearly defined **evidence goals**: compliance, investigation, accountability, retention?
- [ ] Separated logs for **requests**, **PDP decisions**, **PEP enforcement**, and **business outcomes**?
- [ ] Have `requestId`/`eventId` and schema versions to correlate events?
- [ ] Accurately record subject, action, resource, tenant, and policy version using trusted server data?
- [ ] Distinguish `Deny`, `NotApplicable`, `Indeterminate`, and dependency errors?
- [ ] Capture provenance/version of key attributes and decision-cache flags when needed?
- [ ] Never log secrets, tokens, sensitive bodies, full ACLs, or out-of-purpose data?
- [ ] Audit store enforces tenant-scoped access control, separation of duties, encryption, and integrity protection?
- [ ] Monitor dropped events, queue backlogs, retry/idempotency, and outbox durability?
- [ ] Sensitive actions behave fail-safely when mandatory evidence cannot be persisted?
- [ ] Retention/deletion periods and investigation access have approved policies?
- [ ] Tested reconciling decisions with transaction commits/rollbacks and PEP-bypassing paths?

## 14. Conclusion

**Preserving evidence means capturing trustworthy trails of how an authorization decision was made and enforced, not dumping every piece of request data.** Useful evidence tells who requested which action on which resource/tenant, under which effective policy and attributes, what the PDP decided, whether the PEP blocked or passed it, and whether the business transaction ultimately succeeded.

To keep an authorization system secure and auditable, design clear event schemas, separate `Permit` from `COMMITTED`, use correlation IDs and trusted data sources, minimize sensitive data, protect evidence stores from unauthorized edits/deletions, and test audit loss and failure modes. Combining evidence with **server-side** enforcement, RBAC/ABAC, tenant boundaries, revocation mechanics, and policy versioning enables accurate vulnerability detection and decision accountability across the entire **authorization lifecycle**.
