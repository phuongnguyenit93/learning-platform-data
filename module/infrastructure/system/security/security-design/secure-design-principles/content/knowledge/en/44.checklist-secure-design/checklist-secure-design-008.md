# Secure Evolution and Review Checklist

## Learning objectives

After this lesson, learners can:

1. Use a **verifiable evidence-based checklist** to evaluate secure design not only at launch, but **every time the system changes**.
2. Distinguish **architecture reviews**, **threat-model reviews**, **code/config/IAM/policy change reviews**, **release gates**, and **post-deployment monitoring**, avoiding treating a single check as sufficient forever.
3. Compare **before–after states** of trust boundaries, assets, effective permissions, attack surfaces, data flows, failure states, and blast radius to spot **security regressions**.
4. Ask concrete questions on **least privilege**, **secure defaults**, **complete mediation**, **defense in depth**, **fail securely**, **separation of duties**, data minimization, recoverability, and human factors.
5. Prepare a **review packet** with owners, scope, flow diagrams, assumptions, invariants, ADRs, test plans, CI/runtime evidence, decisions, and residual risks.
6. Establish **security review gates** balanced with incremental delivery: pre-design, PR, integration, canary, production, and post-review, separating blockers from approved exceptions.
7. Practice reviewing real changes such as **splitting out a worker**, **changing IAM permissions**, **adding a queue/replica/cache**, **migrating data**, **adding an identity provider**, or **rolling back a policy**.
8. Test the difference between **invoking a security control** and **preventing unauthorized effects**, using negative tests, fault injection, effective IAM, and end-to-end audits.
9. Write actionable review decisions: **APPROVE**, **APPROVE WITH CONDITIONS**, **REQUEST CHANGES**, **BLOCK**, or **RISK ACCEPTED** with clear authority and evidence.

**Guiding principle:** *Secure evolution* is not “design once and stay secure forever.” Every feature, dependency, data replica, network route, administrative permission, or emergency workaround can **create a new trust boundary or weaken an existing one**. A checklist is useful when it helps teams **prove** what still holds after every change, not when filling all checkboxes as “Checked.”

## 1. What is secure evolution?

### 1.1. Secure design is a set of invariants that must be preserved

For example, a multi-tenant SaaS defines these invariants:

```text
S1: User tenant A cannot read or mutate tenant B resources
    without an explicit, verified cross-tenant authorization.
S2: A worker compromise cannot modify IAM, backup and audit planes.
S3: Unknown/indeterminate authorization never becomes PERMIT.
S4: Sensitive data remains encrypted and scope-limited in every copy.
S5: A denied operation causes no protected business side effect.
S6: Duplicate messages/retries do not create duplicate logical effects.
S7: Privileged changes are attributable, reviewed and reversible safely.
S8: Mandatory audit, restore and incident controls remain functional.
```

That is not a static configuration list, but conditions that must hold **before and after** a change. A checklist must ask: *who guarantees this, through which mechanism, where is it tested, what evidence exists, what are the failure modes, and who is accountable on regression?*

### 1.2. Every change carries a “security delta”

A PR adding “export all reports” does not just add an endpoint. It can:

- Introduce an **action** allowed to read many records.
- Move data into new object storage or caches.
- Give a worker broader credentials.
- Create download links with different TTLs.
- Require approvals, audits, quotas, and data-deletion lifecycles.
- Add retries/queues, widening the gap between policy checks and effects.

**Security delta** is the meaningful difference in permissions, asset reach, enforcement, trust, and failure semantics—not line counts.

### 1.3. Distinguishing review activities

| Activity | Core question | Output |
| --- | --- | --- |
| Architecture review | Are boundaries and decisions right? | Diagrams, options, ADRs, risks |
| Threat-model review | What can attackers do post-change? | Attack paths, mitigations, test cases |
| Data/Privacy review | Do new data/copies/retention pose risks? | Data flows, classifications, deletion plans |
| IAM/Secrets review | Do effective permissions expand out of scope? | Permission diffs, rotation/revocation plans |
| Code/Policy review | Are PEPs, input validation, and state transitions right? | PR comments, tests, fixes |
| Release readiness | Do implementation/config/runtime match reviewed design? | Artifacts, sign-offs, rollout gates |
| Post-release review | Do effective behavior and drift follow plan? | Metrics, audits, incidents, follow-ups |

### 1.4. Checklists are decision controls, not certificates

A ticked box does not prove a component cannot be hijacked. Conclusions must record **scope and evidence confidence**, such as “cross-tenant DENY via actual sandbox DB role on policy v43,” rather than “Authorization: OK.”

### 1.5. Guiding question template

> With this change, **who gains what capabilities, over which data, across which boundaries; when a component fails or is compromised, how does worst-case impact differ from before; and what evidence proves the existing invariants still hold?**

## 2. Secure design principles to preserve during evolution

| Principle | Review question | Strong evidence |
| --- | --- | --- |
| Least privilege | Do workloads hold minimal rights by action/resource/time? | Effective IAM/DB/KMS deny tests |
| Secure defaults | Do missing configs/permissions/inputs default to restricted? | Startup/config/unknown-action tests |
| Complete mediation | Do all REST/GraphQL/CLI/worker paths pass through PEPs? | Entry-point inventories, side-effect tests |
| Defense in depth | If one control fails, does an independent layer still block? | DB/data-plane/network tests |
| Fail securely | Do PDP/KMS/queue/audit failures open permissions? | Fault injection, state transitions |
| Separation of duties | Are author/approver/deployer/auditor separated when risk demands? | Protected releases and JIT evidence |
| Minimize attack surface | Are new endpoints/ports/routes/feature flags necessary? | Inventory/network exposure diffs |
| Minimize sharing | How much must a process/secret/cache be shared? | Dependency and credential maps |
| Isolation/compartmentalization | Can a compromised worker spread to other tenants/domains? | Blast-radius simulations |
| Trust boundaries | Do attributes, tokens, and headers have authenticated sources? | Source/issuer validation, input schemas |
| Economy of mechanism | Does a simpler yet strong-enough control exist? | Alternatives/complexity ADRs |
| Accountability | Are decisions and actual effects traceable? | Audit reconciliation, tamper restrictions |
| Privacy by design | Can collecting/copying raw PII be avoided? | Data maps and retention/deletion tests |
| Resilience and recovery | Do security controls stay safe through outages/restores? | DR, failure-state, and rollback drills |

**Note:** “Adding more layers” does not mean stacking tools without real boundaries. New gateway mTLS, WAF, or policy services do not automatically constrain a root-privileged DB role; each layer must block a concrete attack path and be verifiable.

## 3. Before reviewing: identifying which changes need inspection

### 3.1. Change categories

| Change type | Potential impact |
| --- | --- |
| Adding endpoint/method/GraphQL resolver | AuthN/AuthZ, rate limits, input trust, BOLA |
| Adding queue/worker/batch job | Delegation, stale grants, retry/idempotency, output access |
| Adding cache/CDN/read replica/search | ACL consistency, data copies, TTL, privacy |
| Adding database/table/schema | Isolation, migrations, RLS, backup access |
| Changing IAM/role/key/token | Privilege breadth, blast radius, signer trust |
| Changing AuthN/SSO/IdP | Issuer, audience, identity binding, recovery flows |
| Changing PDP/policy bundle | Permit semantics, obligations, epochs, fail behavior |
| Changing CI/CD/deployment | Source trust, PR job secrets, artifact provenance |
| Changing TLS/network/mesh | Workload identity, lateral movement, egress |
| Splitting/merging service/monolith | New boundaries, direct data paths, common-mode failures |
| Adding partner/webhook/export | Data egress, destination trust, provider outcomes |
| Changing backup/restore/retention | Data recovery, key custody, privacy deletion |
| Changing support/admin workflow | Impersonation, approvals, break-glass, audit |
| Raising quotas/defaults/feature flags | Abuse potential, fail-open, resource exhaustion |
| Emergency hotfix/rollback | Old vulnerabilities, disabled guards, drift |

### 3.2. Distinguish PR size from impact scope

A PR changing 10 lines in a Kubernetes IAM policy to grant `Resource: "*"` is an architectural risk. Conversely, many lines of UI refactoring may have minimal impact on security boundaries if data/control behaviors stay unchanged.

### 3.3. Triaging reviews by impact level

Suggested triage categories (not replacing organizational risk policy):

| Level | Signals | Review |
| --- | --- | --- |
| Critical | Opens global admin/keys, crosses tenants, public PII, drops required AuthZ/audit | Block until fixed or valid risk authority approves an exception |
| High | Expands data reads, worker rights, backup/KMS, IdP/policy semantics, data egress | Deep security/domain review, negative/fault tests |
| Medium | Adds internal API/copy/cache/timeout with unchanged constraints | Targeted threat delta + automated evidence |
| Low | Touches no trust/security state, preserves contracts, has tests | Automated checks + appropriate sampling/review |

Risk is not proportional to file counts. A **one-line change to backup delete policy** may require halting release.

### 3.4. Mandatory review triggers

- **New data flow** to another domain/account/region/third party.
- **New identity/privilege** or trust issuer.
- **New permanent copy** or altered retention/data classification.
- **New side effect** during async jobs/retries.
- **New fallback/degraded mode/exception**.
- **New public entry point** or authorization action.
- **Policy/config change** capable of turning `DENY` into `PERMIT`.
- **Migration/restore/rollback** altering permission/data state.
- **Control removed or disabled**, even “temporarily.”

## 4. Review packet: what must the proposer prepare?

A high-quality review begins with **verifiable evidence**, not a meeting spent asking for basic context.

### 4.1. Change sheet

```yaml
# Illustrative sample, not a production policy/config.
changeRef: SD-REVIEW-284
title: Tenant-scoped asynchronous document export
owner: document-platform
securityReviewer: security-architecture
businessOwner: document-domain
scope:
  service: document-export
  operations: [request-export, execute-export, download-export]
  tenants: all
  dataClassification: RESTRICTED
  deploymentEnvironments: [staging, production]
securityDeltas:
  newEntryPoints: [POST-v1-exports]
  newIdentities: [export-worker]
  newDataCopies: [private-encrypted-export-output]
  newPrivileges: [scoped-document-read, scoped-object-write]
  changedFailureStates: [PENDING_AUDIT, AWAITING_RECONCILIATION]
requiredEvidence:
  - threat-model-delta
  - effective-iam-tests
  - resource-authorization-tests
  - rollback-and-recovery-plan
decisionStatus: PENDING_REVIEW
```

All names/IDs are hypothetical. Never treat a self-asserted `securityReviewer` in YAML as real approval; **signatures, review systems, and approval authority** must be verified through trusted processes.

### 4.2. Minimum components

1. **Problem statement:** business rationale and impacted users.
2. **Before/after diagrams:** data plane, control plane, trust boundaries.
3. **Change inventory:** services, endpoints, jobs, policies, credentials, copies, providers.
4. **Security invariants** and **non-goals**.
5. **Threat model delta:** new abuse cases and attack paths removed or introduced.
6. **Security design choices** with alternatives/trade-offs.
7. **Failure-state/recovery matrix**.
8. **Test/evidence plan:** positive, negative, integration, IAM, chaos, DR.
9. **Release/rollback/monitoring:** rollout cohorts, metrics, abort triggers, ownership.
10. **Residual risks**, exceptions, and decisions/approvals.

### 4.3. What evidence is trustworthy?

| Claim | Weak evidence | Better evidence |
| --- | --- | --- |
| “Worker cannot read tenant B” | Developer says `WHERE tenant_id` was added | Actual sandbox identity deny + content test + DB constraints |
| “Backups are secure” | Bucket named private | Effective delete/restore IAM + recovery drill |
| “PDP never fails open” | Unit mock returns `DENY` | Fault injection timeout/500/malformed response + zero effects |
| “No duplicate charges” | Queue dedup flag | Stable business intent + provider reconciliation test |
| “Complete audit” | Has `logger.info` | Correlated decision/outcome and durable receipt semantics |
| “Policy rolled out” | Git main has new policy | Per-runtime policy digest/epoch + canary coverage |
| “Release can roll back” | Old image exists | Tested rollback with schema/grant/policy compatibility |

### 4.4. Decision log template

```text
Decision: REQUEST_CHANGES
Change: SD-REVIEW-284
Scope: Production release of async restricted export
Blocking finding:
  Worker identity can list every tenant object prefix.
Impact:
  A compromised worker can exfiltrate cross-tenant data.
Required remediation:
  Apply scoped IAM + verified resource-bound access.
Verification:
  Negative sandbox test as actual export-worker identity;
  denied list/get outside job scope; valid export still works.
Owner: Platform IAM owner
Re-review trigger: Evidence attached to reviewed artifact digest
```

Review records must clearly state **who does what and which test closes the finding**, not merely “security to re-check.”

## 5. Foundational checklist: assets, permissions, and trust boundaries

### 5.1. Asset inventory

- [ ] Data catalog exists by **owner, tenant, classification, purpose, retention**.
- [ ] Inventory of credentials/keys/certificates/secrets and consumers.
- [ ] Inventory of control planes: IAM, KMS, policy publishers, backups, CI/CD, audits.
- [ ] Inventory of active/inactive external integrations and destinations.
- [ ] Data copies (caches/replicas/search/analytics/exports/logs/backups) are recorded.
- [ ] “Crown jewels” identified: data/operations causing major confidentiality/integrity/availability impact if lost.
- [ ] Map of principals able to touch assets via **effective permissions**, not just role labels.
- [ ] New assets get lifecycles/owners from design time, rather than waiting until post-release.

### 5.2. Trust boundaries

- [ ] Mapped where data/authority moves from clients, gateways, and services to DBs/workers/providers.
- [ ] Every boundary checks identity, authorization, input validity, and transport.
- [ ] External headers/body/queue fields **never automatically become trusted claims**.
- [ ] Workload identity differs from delegated user permission, with clear binding.
- [ ] Internal mTLS only authenticates workloads, never automatically letting users read resources.
- [ ] “Private” networks do not replace resource-level AuthZ.
- [ ] Remote PDP decisions carry authenticated origin, version, and request binding.
- [ ] PIP/resource attributes have authoritative sources and freshness contracts.
- [ ] Control-plane permissions are separated from ordinary runtimes.

### 5.3. Attack path review

For each foothold:

```text
Compromised client request
Compromised API process
Compromised worker/queue producer
Compromised low-privileged employee account
Compromised CI PR build
Lost/stale cloud credentials
Compromised external partner
```

Ask: from there, which assets can the attacker **read/crack/grant/edit/delete/restore/hide logs for**? Do new trust edges lead to admins, backups, or cross-tenant data?

### 5.4. Conclusions you must not rely on

- “This is an internal endpoint, so it needs no AuthZ.”
- “We use mTLS, so data in the DB is safe.”
- “The role is named `read_only`, so it surely cannot read PII.”
- “The policy service returned `DENY`, so no DB side effect can happen.”
- “Encrypted storage means data privacy is complete.”

Each statement must be replaced by **effective authority and boundary tests**.

## 6. Secure defaults and configuration checklist

### 6.1. Request/action defaults

- [ ] Anonymous access to sensitive endpoints is blocked by default.
- [ ] Unknown actions/resources/tenants never self-grant permissions.
- [ ] Missing authorization decisions never turn into `ALLOW`.
- [ ] Missing scopes use an approved minimum scope or invalid request error, never `ALL`.
- [ ] Missing approvals/step-ups/quotas are never assumed completed.
- [ ] Public/private data classification derives from authority, not client assertions.
- [ ] API errors never expose raw PII, secrets, internal stacks, or out-of-policy resource existence.
- [ ] Signed URLs/capabilities default to short lifetimes and are resource/audience-bound.
- [ ] Users cannot select older policy versions or insecure algorithms.

### 6.2. Runtime/config defaults

- [ ] Missing/invalid security-critical config → fail-safe startup or protected features disabled.
- [ ] Default **never** opens public buckets, wildcard egress, or trusts all TLS certificates.
- [ ] No shared default admin/root passwords.
- [ ] No production debug modes exposing tokens/bodies.
- [ ] Feature flags changing AuthZ require control-plane approval, traces, and expirations.
- [ ] Finite retry/timeout/queue/connection limits.
- [ ] Fallbacks defined **per action/data class**, never a global `failOpen=true`.
- [ ] Every exception has an owner, scope, expiration, and rationale.
- [ ] Rollbacks never restore fixed insecure defaults.

### 6.3. Runtime config check pseudocode

```ts
// Pseudocode: startup guardrail, not a substitute for cloud IAM tests.
function validateSecurityDefaults(c: RuntimeConfig): void {
  if (!c.requireAuthentication) throw new ConfigurationError("AuthN required");
  if (c.unknownAction !== "DENY") throw new ConfigurationError("Default deny");
  if (c.outputBucketPublic) throw new ConfigurationError("Private output required");
  if (c.skipTlsVerification) throw new ConfigurationError("TLS verification required");
  if (c.allowRootFallback) throw new ConfigurationError("Root fallback forbidden");
  if (!c.auditSink || !c.policySource) {
    throw new ConfigurationError("Missing security dependency");
  }
}
```

### 6.4. How to review the claim “it is configured”?

Inspect **deployed effective state**: bucket/object ACLs, IAM, DB grants, pod identities, network policies, and active policy bundles/versions. A clean YAML file helps little if the runtime still inherits a wildcard policy from elsewhere.

## 7. Identity, authentication, and lifecycle checklist

### 7.1. User identity

- [ ] Tokens/credentials verify issuer, audience, expiry, signature, and bindings properly.
- [ ] AuthN errors never let APIs auto-assign guest/admin roles.
- [ ] Session/cookie controls match clients and threat models; CSRF guards when using cookies.
- [ ] Step-up authentication for sensitive actions has clear assurance/time validity.
- [ ] Account recovery/resets/MFA recovery have appropriate identity proofing and audits.
- [ ] Revocation/logout/credential rotation semantics are clearly defined.
- [ ] Claims never trust client HTTP headers or untrusted reverse proxies.
- [ ] Identity source/cross-issuer migrations map/separate namespaces to avoid principal confusion.

### 7.2. Workload identity

- [ ] Each service/worker/CI/backup workload has its own identity when risk demands.
- [ ] Workload identities are scoped by audience/service/action; no global credentials.
- [ ] Short-lived credentials/rotation and revocation have runbooks.
- [ ] Internal service auth never replaces end-user resource authorization.
- [ ] Long-lived integrations/partners are managed with inventories, owners, and expirations.
- [ ] Stolen-credential drills measure actual time-to-revoke and data-plane reach.
- [ ] Job grants/delegations bind actor, tenant, resource, purpose, action, TTL, and workload.

### 7.3. Admin/support

- [ ] No unattributable shared support root accounts.
- [ ] Privileged support actions are bound by case, scope, expiry, approval, and audit.
- [ ] SoD covers granting privileges, editing policies, and deleting audits/backups when risk requires.
- [ ] Break-glass paths are pre-designed for outages, with TTL/owner/post-review.
- [ ] Admins cannot arbitrarily switch into user identities without audits distinguishing them.

## 8. Authorization and complete mediation checklist

### 8.1. Policy model

- [ ] Canonical action vocabulary across REST, GraphQL, RPC, CLIs, and workers.
- [ ] Resources, tenants, owners, ACLs, and relations come from authoritative sources.
- [ ] RBAC roles carry clear scopes; never use “admin” as a global permission.
- [ ] ABAC/ReBAC rules have conflict/deny precedence and version semantics.
- [ ] Default `DENY` policy; unknown/indeterminate never becomes `PERMIT`.
- [ ] Mandatory obligations (MFA, approval, quotas) enforced before side effects.
- [ ] Clients cannot submit `approved=true`, `isAdmin=true` as authority.
- [ ] No trust paths rely solely on the Gateway or user-controllable RLS variables.

### 8.2. Enforcement paths

- [ ] PEPs exist at business/domain boundaries before DB/queue/storage effects.
- [ ] Workers revalidate execution-time rights/approved grants against expiry/revocation.
- [ ] Downloads/exports/shares recheck current permissions per action risk.
- [ ] Direct DB/CLI/cron/maintenance bypasses are blocked by policy/data-layer permissions.
- [ ] Collections/lists/searches enforce per-item/filter policies, not just list-level roles.
- [ ] Field-level policies apply across filters, sorts, counts, aggregations, and exports where needed.
- [ ] TOCTOU handled via versions/transactions/fencing or consistency contracts.
- [ ] Cached `PERMIT` decisions bind matching context/versions/TTL/epochs.
- [ ] Denied requests produce **no protected side effects**, verified directly.

### 8.3. Anti-pattern and testing

```ts
// UNSAFE: client scope + admin role replacing a resource PEP.
if (req.user.role === "admin" || req.body.isAdmin === true) {
  await db.contracts.update(req.params.id, req.body);
}
```

Proper design requires verified subjects, authoritative contract ownership/tenants, action-specific policies, obligations, and conditional mutations at commit. Reviews must inspect **every entry point**, not just routes containing the sample snippet.

## 9. Data protection and privacy-by-design checklist

### 9.1. Data flows

- [ ] Mapped source → processing → cache/index/queue → export/provider → backup/deletion.
- [ ] Data has classifications, purposes, and lawful/contractual constraints where applicable.
- [ ] Collect/transmit only minimum attributes needed for business/policy.
- [ ] Schemas/APIs/logs never store raw tokens, passwords, or sensitive payloads needlessly.
- [ ] PII in non-production is synthetic/masked per policy.
- [ ] Copies in read replicas, search, analytics, CDNs, and browser offline storage are scope-checked.
- [ ] Third-party transfers include data minimization, destination trust, and DPA/contract reviews when needed.

### 9.2. Encryption and keys

- [ ] TLS/mTLS suits endpoints/workloads with full certificate validation.
- [ ] Key purposes/scopes are distinct: data encryption differs from signing/backup keys.
- [ ] KMS grants avoid wildcards and never use root fallbacks on `DENIED`.
- [ ] Key rotation/revocation/recovery is tested, never breaking restores accidentally.
- [ ] Never log plaintext secrets, raw signed URLs, or full decrypted exports.
- [ ] Backups/WAL/object versions match classification, retention, deletion, and recovery.
- [ ] Encrypted data at rest **does not replace AuthZ** for applications holding decrypt rights.

### 9.3. Privacy lifecycle

- [ ] Retention and deletion apply to derived data/copies/staging too.
- [ ] Restoring old snapshots never overrides current privacy deletions and revoked grants.
- [ ] Sensitive exports/signed URLs have explicit TTL and revocation semantics.
- [ ] Audits preserve accountability without excess PII.
- [ ] Deleted/corrected source data propagates downstream per contract.
- [ ] Conflicts among legal holds, backup immutability, and deletion obligations have explicit handling.

## 10. Databases, migrations, and data integrity checklist

### 10.1. Effective database permissions

- [ ] Runtimes never run as database superuser/table owner unless needed.
- [ ] `read_only` roles are verified for **exact tables/views/rows**, not just their names.
- [ ] Only migration identities hold DDL for the needed window/scope.
- [ ] Role inheritance, ownership, `BYPASSRLS`, and `SECURITY DEFINER` functions are examined.
- [ ] DB credentials for APIs, workers, BI, and backups are not shared.
- [ ] SQL injection mitigations, prepared/bound parameters, and input validation have negative tests.
- [ ] A compromised API/worker cannot read or mutate every tenant even with arbitrary SQL.
- [ ] RLS/session attributes have a trust model: can callers alter tenant variables themselves?

### 10.2. Schema and domain invariants

- [ ] Tenant IDs/foreign keys/ownership references are valid in schema.
- [ ] Constraints protect critical business invariants at commit, not only in the UI.
- [ ] Concurrency uses transaction isolation/optimistic locking matching use cases.
- [ ] Authorization TOCTOU between PDP checks and DB commits is checked.
- [ ] Sensitive record updates/deletes emit audits at the right outcome.
- [ ] Bulk changes/backfills scope by tenant and use checkpoints.
- [ ] Import errors never turn into partial cross-tenant writes.
- [ ] Unknown provider/external effects reconcile before retrying.

### 10.3. Migration lifecycle

```text
EXPAND: add compatible constrained schema
MIGRATE: backfill bounded, verify records/tenant and audit
SWITCH: use new path, shadow/canary with negative/positive tests
CONTRACT: revoke old credentials/routes, remove deprecated access
```

- [ ] Authoritative source defined during dual-read/dual-write.
- [ ] Migration scripts use JIT identities and approvals, never leaving credentials in app runtimes.
- [ ] Data validation reconciles source/destination records and classifications.
- [ ] Backfills are idempotent, checkpointed, bounded, and reconciled.
- [ ] Rollbacks account for data and external side effects, not just schema changes.
- [ ] Legacy clients are guarded by adapters rather than reverting to root permissions.
- [ ] Contract phase deletes old IAM/ACLs/redundant data with consumer monitoring.

### 10.4. Conditional mutation example

```sql
-- Illustrative; placeholder syntax depends on the driver.
UPDATE contracts
SET status = 'APPROVED',
    version = version + 1
WHERE contract_id = :verified_contract_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version
  AND acl_epoch = :evaluated_acl_epoch
RETURNING contract_id, version;
```

**Limitation:** a version check **does not protect grants by itself** if another permission source does not increment `acl_epoch` or the DB role can bypass the query. Authoritative current authz/revocation and effective data permissions matching the threat model are still required.

### 10.5. Reviewing the “10-line migration” scenario

A schema migration changes `tenant_id nullable` to “if missing, assign default tenant.” That can assign records to **the wrong organization**; ownerless records must be blocked/reconciled, never defaulted to tenant A just to pass migration.

## 11. Queues, workers, and external side effects checklist

### 11.1. Async trust boundary

- [ ] Queues are transport only; message producers and payloads must be authenticated/validated.
- [ ] `approved=true` in messages does not replace authoritative approvals/grants.
- [ ] Workers have dedicated workload identities; grants bind actor/tenant/action/resource/TTL.
- [ ] Authorization runs at execution or uses approved bounded capability semantics.
- [ ] Grant revocations/expiries during queue delays have expected behavior.
- [ ] DLQ replays/backfills have operator authorization and audits.
- [ ] Event schema changes are versioned; unknown required fields fail securely.

### 11.2. Idempotency and partial failures

- [ ] Stable command/business intent IDs from admission to workers/providers.
- [ ] Atomic admission/outbox when DB state must align with event intents.
- [ ] Duplicate/reordered deliveries cause no duplicate logical effects.
- [ ] Worker claims use leases/fencing and state/version guards.
- [ ] Retry budgets/TTLs and backoff/jitter are bounded; no infinite retries.
- [ ] Lost ACKs **after external commits** are treated as unknown outcomes.
- [ ] Reconcilers verify providers/storage by stable identity before retrying.
- [ ] Cancels/expiries never assume external effects were undone.
- [ ] Failed jobs/staging/outputs clean up and release quotas.

### 11.3. Payments/emails/exports/webhooks

- [ ] Provider destinations and credential scopes are allowlisted/validated.
- [ ] Idempotency keys match actual provider behavior; never assume every API supports them.
- [ ] Never retry creating charges/emails/exports with new business IDs after ambiguous timeouts.
- [ ] Webhook signatures + replay protection + event-ordering semantics are tested.
- [ ] Outbound data minimization and logging redaction.
- [ ] `PENDING`/`UNKNOWN`/`COMMITTED` outcomes have distinct meanings and audits.
- [ ] Queue overload from one tenant never starves critical jobs.

### 11.4. State-machine review

```mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> DENIED: No current permission
    VALIDATING --> QUEUED: Approved intent committed
    VALIDATING --> DEFERRED: Policy unavailable
    QUEUED --> RUNNING: Current grant + atomic lease
    QUEUED --> EXPIRED: Grant deadline
    RUNNING --> RETRY_WAIT: Known retryable before effect
    RUNNING --> UNKNOWN_OUTCOME: Effect may have committed
    RUNNING --> COMPLETED: Effect and evidence verified
    RUNNING --> FAILED_FINAL: Permanent failure
    UNKNOWN_OUTCOME --> COMPLETED: Reconcile verified commit
    UNKNOWN_OUTCOME --> RETRY_WAIT: Proven no effect
    RETRY_WAIT --> QUEUED: Bounded retry and fresh grant
    DENIED --> [*]
    DEFERRED --> [*]
    COMPLETED --> [*]
    FAILED_FINAL --> [*]
    EXPIRED --> [*]
```

**This is a simplified diagram for reviews**, not a guarantee of transactions/fencing/compensation. If cancellation/audit/cleanup are mandatory, add states and test corresponding guards. Reviewers should ask why **`UNKNOWN_OUTCOME` never transitions directly to blind retry**.

## 12. API, transport, and network isolation checklist

### 12.1. API surface

- [ ] Inventory of published REST/GraphQL/RPC/WebSocket/webhook interfaces and versions.
- [ ] Every new endpoint has action/resource permissions, limits, validation, and audits.
- [ ] Unknown methods/routes/fields never bypass controllers.
- [ ] Input schema validation/type conversion guards against boundary confusion.
- [ ] Errors exclude stack traces, raw SQL, keys, or sensitive existence.
- [ ] Pagination/filters/query limits prevent excessive data/resource usage.
- [ ] Bulk endpoints never bypass per-item ACLs.
- [ ] SSRF/path traversal/URL redirects evaluated whenever accepting user destinations/paths.
- [ ] File uploads enforce size/type/storage scope and scanning per risk.

### 12.2. Network/transport

- [ ] TLS fully verified; no `rejectUnauthorized=false` in production.
- [ ] Workload mTLS/service identities have explicit issuers/audiences/revocations.
- [ ] Ingress/egress open only necessary ports/destinations.
- [ ] Cloud metadata/identity endpoints restricted per platform capabilities.
- [ ] Lateral service calls bounded by network and IAM.
- [ ] DNS/direct-IP/host-network/proxy bypasses threat-modeled.
- [ ] Network policies have effective deny/allow tests, not just YAML.
- [ ] No blanket outbound `0.0.0.0/0` for workers needing only KMS/internal data.

### 12.3. Reverse proxy trust

A service may trust `X-Forwarded-User`/`X-Tenant-ID` from an authenticated proxy. Reviewers must verify **untrusted clients cannot call the service directly** or inject headers the service trusts; trust chains and signed identity propagation must be protected. Never treat arbitrary proxy headers as AuthN.

### 12.4. CORS and browser authorization

CORS restricts certain cross-origin browser reads; it **does not replace API AuthN/AuthZ** and does not block non-browser clients. For cookie-based sessions, enforce proper CSRF defenses and `SameSite`/cookie flags; never combine CORS wildcards with sensitive credentials in uncontrolled ways.

## 13. Dependencies and supply-chain evolution checklist

### 13.1. Before adding a dependency

- [ ] Dependency has a concrete purpose, owner, version, license, and trusted distribution source.
- [ ] Evaluated permissions needed at build time, runtime, and deploy time.
- [ ] Update/patch cadence and vulnerability owner exist.
- [ ] Lockfiles/immutable digests and integrity checks match ecosystem standards.
- [ ] Never fetch/run network scripts at production boot without source verification.
- [ ] SBOM/provenance matches risk and artifact flows.
- [ ] Never give an optional dependency full secret-read access for “debug convenience.”
- [ ] Analyzed alternatives with fewer dependencies/privileges.

### 13.2. Build-time trust boundaries

```text
Untrusted pull request
   -> sandbox build and tests (no prod secrets)
   -> reviewed/protected source
   -> controlled release build/artifact digest
   -> security checks + attestation
   -> trusted deployment controller
   -> production workloads with scoped identity
```

- [ ] PR/test jobs hold no production deploy/KMS/DB/backup credentials.
- [ ] Protected branch/review/signing/digest policies match criticality.
- [ ] Untrusted install scripts/plugins never run in privileged deploy contexts.
- [ ] Deployments pin exact tested artifact digests, not mutable `latest` tags.
- [ ] Container base images/dependencies have review cadences and pinned sources.
- [ ] Release rollbacks never restore known-vulnerable artifacts.

### 13.3. The danger of a “read-only” library

A dependency running inside an API process can still read environment secrets and make network calls if the process holds those rights. Reviews must not classify packages merely as “view-only”; check **runtime privilege boundaries**, filesystem/network reach, secrets exposure, and sandboxing.

## 14. CI/CD, Infrastructure-as-Code, and release governance checklist

### 14.1. IaC/security policies

- [ ] IAM policy diffs reviewed for effective permissions, deny boundaries, and transitive roles.
- [ ] No wildcard resources/actions outside approved scoped exceptions.
- [ ] Security groups/network routes stay tighter or equivalent post-change.
- [ ] Storage access/immutability/retention/KMS key policies do not loosen implicitly.
- [ ] Backup restore/delete rights separated from application runtimes.
- [ ] Log/audit reader/editor permissions and retention checked.
- [ ] Infra destroy/changes use protected workflows with owners.
- [ ] Secret injection/rotation avoids leaking plaintexts in state/logs.
- [ ] IaC scans supplement **runtime permission verification**, never replace it.

### 14.2. Release pipeline

- [ ] Build artifact digests/provenance tie to review evidence.
- [ ] Policy bundle/schema/config versions match release code.
- [ ] Canary cohorts cover permission-sensitive paths, workers/CLIs, and negative probes.
- [ ] Promotions require active coverage/telemetry—never “zero errors = PASS” while monitoring is down.
- [ ] Rollbacks handle schema/data/grant/bucket compatibility and revoked rights.
- [ ] Old credentials/routes/flags retire post-cutover with owners/deadlines.
- [ ] Temporary exceptions auto-expire/re-review.
- [ ] Emergency releases never erase hard constraints; approvals/audits follow incident authority.

### 14.3. Policy release model

A policy changing `contract.share` needs:

```text
Proposal + threat delta
  -> policy test matrix
  -> independent review/approval
  -> verified artifact with version/epoch
  -> shadow decision diff
  -> canary enforcement
  -> monitor deny/allow outcomes and runtime epoch
  -> broad promotion
  -> revoke old/invalid policy access
```

Shadow evaluation **is not enforcement**: if old rules wrongly `ALLOW`, shadow `DENY` is observation only until PEPs switch to the new bundle.

## 15. Observability, audit, and accountability checklist

### 15.1. Security decisions and outcomes

- [ ] Records actor, executing workload, tenant, action, resource scope, policy version.
- [ ] Separates decision vs final enforcement vs actual outcome rather than conflating them.
- [ ] Logs/metrics contain no raw JWTs, passwords, PII payloads, or signed URLs.
- [ ] Audit sinks have separate identity/storage policies; apps cannot edit/delete all evidence.
- [ ] Mandatory audit failures use durable outboxes/receipts or safe blocking semantics.
- [ ] Event IDs, timestamps, request/job correlations, and integrity suit investigations.
- [ ] Unknown external effects carry dedicated evidence, never blindly recording “success.”
- [ ] Reader access, retention, legal holds, and data minimization for audits are reviewed.

### 15.2. Metrics must reflect control coverage

| Metric | Review question |
| --- | --- |
| `authz_denied_count` | Unusual BOLA/role attempts? |
| `authz_indeterminate_count` | Are PDP/PIPs causing operations to defer? |
| `policy_version_by_runtime` | Are any regions/workers still on old vulnerable bundles? |
| `job_unknown_outcome_age` | Are lost ACKs going unreconciled? |
| `worker_grant_expired_count` | Stale worker executions? |
| `audit_receipt_lag` | Is mandatory evidence dropping? |
| `security_heartbeat_age` | Is the monitoring pipeline alive? |
| `iam_wildcard_grant_diff` | Were overly broad permissions introduced? |
| `backup_restore_drill_age` | Are DR exercises still current? |
| `cross_tenant_denied_count` | Which boundaries are being probed? |

Metric names are illustrative. Avoid putting unauthorized PII/tenant IDs in labels causing cardinality/correlation leaks. Zero errors when collectors are dead is never evidence of “no incidents.”

### 15.3. Incident response readiness

- [ ] Incident runbooks cover compromised credentials/services/policy signers.
- [ ] Ability to isolate a worker/tenant/capability without opening system-wide root access.
- [ ] Recovery identities/approvals/JIT exist outside failing dependencies.
- [ ] Evidence can be preserved/verified and queried within scope.
- [ ] Time-to-detect/time-to-revoke measured via drills.
- [ ] Post-incident action registers and regression tests exist.
- [ ] DR restores verify current revocations/privacy deletions before production promotion.

## 16. Availability, fail-secure, and recovery checklist

### 16.1. Failure-state taxonomy

| State | Meaning | Rule |
| --- | --- | --- |
| `DENY` | Policy explicitly forbids | No protected effects |
| `NOT_APPLICABLE` | No matching policy rule | Never auto-PERMIT |
| `INDETERMINATE` | Unable to evaluate | Defer/deny per action risk |
| `PENDING_APPROVAL` | Missing verified obligation | Not yet executed |
| `CONFLICT` | State/ACL version changed | Re-evaluate |
| `RETRY_WAIT` | Transient error, no ambiguous effect | Bounded retry, fresh grant |
| `UNKNOWN_OUTCOME` | Effect may have occurred | Reconcile before retrying |
| `FAILED_FINAL` | Non-retryable per policy | Cleanup/alert |
| `EXPIRED/CANCELLED` | No new executions allowed | Revoke/cleanup/fence |

### 16.2. Mandatory questions

- [ ] Each dependency (IdP/PDP/PIP/DB/KMS/storage/queue/audit) has explicit failure behavior.
- [ ] Timeouts never auto-imply `DENY` or `COMMITTED` without evidence.
- [ ] Policy errors never become `catch → ALLOW`.
- [ ] KMS failures never trigger plaintext fallbacks.
- [ ] Mandatory audit outages never silently “disable audit.”
- [ ] Quota store outages never become unlimited operations.
- [ ] Circuit breakers/bulkheads never drop mandatory security checks.
- [ ] Unknown provider outcomes have stable business IDs + reconciliation.
- [ ] Retry budgets/backoff/deadlines are finite and obey grant expirations.
- [ ] Cancellations define semantics for in-flight side effects rather than promising impossible “undos.”
- [ ] DR/rollbacks protect keys, current policy epochs, revoked rights, and privacy states.

### 16.3. Scenario drill

```text
T0: API authorizes a payment/export command
T1: Queue stores command
T2: User authorization is revoked
T3: Worker retries command after network partition
T4: Provider may have committed but ACK was lost
T5: Audit sink is unavailable
```

A secure design must separate **new execution post-revocation**, **unknown external effects**, **mandatory audits**, **idempotent retries**, and **cleanup**, rather than collapsing everything into `RETRY`.

## 17. People, usability, and operational abuse checklist

### 17.1. Human factors

- [ ] Users understand why approvals/MFA are required and how to complete them validly.
- [ ] Support does not need shared admin accounts to “do things for users.”
- [ ] Privileged workflows have safe, scoped, easily reviewable UIs/CLIs.
- [ ] Permissions are comprehensible without sprawling ambiguous role aliases.
- [ ] False-deny/error messages distinguish missing permissions from dependency outages.
- [ ] Escalation/break-glass exists without opening endlessly.
- [ ] Incident runbooks have accountable owners, never putting root passwords in docs.
- [ ] Reviewers get adequate time and clear diffs/evidence, preventing review fatigue.

### 17.2. Blameless does not mean unaccountable

Reviews aim to catch system flaws and strengthen guardrails before production, not blame individuals post-incident. Yet approvals, exception owners, deadlines, and audits must **preserve clear decision accountability**.

### 17.3. Pressure to override security

If new permission checks trigger an outage, teams may want to toggle `SKIP_AUTHZ`/DB root to recover. Checklists must demand **planned safe repairs**, scoped emergency grants/TTLs, and tests rather than normalizing blanket bypasses.

## 18. Integrating the checklist into the review lifecycle: idea to production

### 18.1. Security reviews require distinct gates

```mermaid
flowchart LR
    IDEA["Proposal"]
    TRIAGE["Security delta triage"]
    DESIGN["Threat model + ADR"]
    CODE["PR & policy/IAM review"]
    TEST["Integration + negative/fault tests"]
    CANARY["Canary with observability"]
    PROD["Production rollout"]
    DRIFT["Post-release drift + incident review"]
    IDEA --> TRIAGE --> DESIGN --> CODE --> TEST --> CANARY --> PROD --> DRIFT
    DRIFT -. "new finding / changed assumptions" .-> TRIAGE
```

Each gate answers a different question:

- **Triage:** Does the change touch boundaries, permissions, or sensitive data?
- **Design:** Can the architecture uphold invariants under expected failure scenarios?
- **PR:** Does implementation match design without introducing bypasses?
- **Integration:** Do layers actually enforce the same scopes and side effects?
- **Canary:** Do runtime/permissions/monitoring pass without drift?
- **Production:** How are rollout/rollback/DR/revocation contracts managed?
- **Post-release:** What changed after sign-off; do assumptions still hold?

### 18.2. Gate 0 — Security change triage

Minimum fields:

```text
Change ID / owner
Changed assets and classifications
New/changed actors and identities
New entry points/data flows/copies
Changed IAM/policy/defaults/failure behavior
Potential tenant/data/control-plane impact
Review depth and reviewers required
```

Never let proposers downgrade risk levels unilaterally when hard critical triggers apply without separate authority review.

### 18.3. Gate 1 — Design

- [ ] Before/after diagrams cover data/control/recovery planes.
- [ ] Trust boundaries and policy enforcement points are marked.
- [ ] Old and new **security invariants** have owners and tests.
- [ ] Threat model covers initial footholds, lateral movement, and blast radius.
- [ ] Decisions compare viable alternatives with trade-offs.
- [ ] Failure states/reconciliation/restore resolved before coding.
- [ ] Resource/tenant/AuthZ ownership and privacy lifecycles are clear.
- [ ] Critical unresolved risks are recorded as blockers or explicitly accepted per authority.

### 18.4. Gate 2 — Pull request and technical review

- [ ] Security-sensitive code/configs/roles differing from baseline highlighted in diffs.
- [ ] PR tests cover denied and permitted paths.
- [ ] No `*` IAM permissions opened merely to make tests pass.
- [ ] Feature flags have protected ownership and expiries.
- [ ] No secrets, raw PII fixtures, or private keys added to repositories.
- [ ] Tests cover unknown inputs/actions/configs and dependency timeouts.
- [ ] Dependency/CI scripts never run in privileged contexts from untrusted PRs.
- [ ] ADRs/design decisions and implementations stay aligned.

### 18.5. Gate 3 — Integration/pre-production

- [ ] Executed using **actual sandbox roles** for DB/storage/KMS/network.
- [ ] Policy bundles/service versions and PIP attributes match schemas.
- [ ] REST/GraphQL/queue/worker/direct CLI paths tested.
- [ ] Cross-tenant and unauthorized actions yield zero side effects.
- [ ] Idempotency/replay/TOCTOU and lost ACKs tested.
- [ ] DR/rollback runbooks rehearsed when impact warrants.
- [ ] Audit events reconcile with outcomes and omit secrets/PII.
- [ ] Legitimate workflow performance/latency/availability meets criteria.

### 18.6. Gate 4 — Canary

- [ ] Cohort/tenant/feature flag splits create no bypasses across routes.
- [ ] Metrics include heartbeats, policy epochs, errors, and actual business effects.
- [ ] Canaries include valid/invalid representative flows, not just health checks.
- [ ] Monitoring has no missing sources; zero errors backed by source freshness.
- [ ] False-deny rates/error budgets/queue lag stay within bounds.
- [ ] Rollouts have stop/abort triggers and owners tied to exact versions.
- [ ] Known-good rollbacks do not restore vulnerable policies or IAM.

### 18.7. Gate 5 — Production completion

- [ ] All nodes/workers/regions run approved artifact/policy digests.
- [ ] Old credentials, routes, grants, and exceptions revoked/retired per plan.
- [ ] Backups/audits/KMS/recovery still satisfy security & availability goals.
- [ ] Data copy/retention/deletion propagation verified active.
- [ ] Post-release follow-ups have owners/deadlines without hiding open critical findings.
- [ ] Audit sign-off records scope/assumptions, not just “DONE.”

## 19. Verifying security invariants with negative tests

### 19.1. Invariants need failure-proving tests

Write:

```text
Invariant:
  No tenant A identity reads tenant B customer documents.

Enforcement:
  Trusted identity context + domain resource PEP + scoped DB IAM.

Negative test:
  Synthetic user A requests B document using REST, GraphQL,
  worker job and direct sandbox DB role.

Evidence:
  No B document bytes/objects, no forbidden DB/storage effects,
  appropriate DENY/audit, policy and workload versions recorded.
```

Avoid treating “unit test mocking policy returning false” as sole proof. **What must be proven is zero forbidden effects across real boundaries.**

### 19.2. Review-friendly test structure

| Field | Content |
| --- | --- |
| Test ID | SD-NEG-017 |
| Invariant | Cross-tenant object read denied |
| Assumed foothold | Authenticated tenant A user |
| Entry point | REST + GraphQL |
| Effective principal | Verified test identity tenant A |
| Target resource | Synthetic tenant B document |
| Expected response | `DENY`/404 per contract |
| Forbidden effect | No B bytes, no export, no side-channel count |
| Actual proof | DB/storage queries and event traces |
| Version scope | Commit, policy epoch, IAM digest |
| Reviewer | Domain + security |

### 19.3. Mutation testing

One coverage check is **intentionally** (strictly in test environments) removing a PEP, turning `INDETERMINATE` into `PERMIT`, or opening a wildcard role. The test suite must **fail**. If everything stays green, coverage does not prove that boundary.

### 19.4. Side-effect assertions

```ts
// Pseudocode test: synthetic tenants and actual sandbox guardrails.
it("rejects cross-tenant export with no protected effects", async () => {
  const userA = await fixtureUser("tenant-A");
  const beforeBJobs = await jobStore.count("tenant-B");
  const beforeBObjects = await objectStore.count("tenant-B");

  const response = await api.as(userA).post("/exports", {
    projectRef: "project-B"
  });

  expect([403, 404]).toContain(response.status);
  expect(await jobStore.count("tenant-B")).toBe(beforeBJobs);
  expect(await objectStore.count("tenant-B")).toBe(beforeBObjects);
});
```

An HTTP status assertion fails if the request read data before returning 403 or wrote unauthorized events/queues. Tests must assert **DB, queue, object storage, and provider effects**, not responses alone.

### 19.5. Evidence policy by trustworthiness

| Evidence | Limitation | Supplement |
| --- | --- | --- |
| Policy unit tests | Does not prove PEPs are invoked on all routes | Service integration |
| Static lint | Does not verify effective IAM rights | Sandbox permission probes |
| Mocked DB | Does not verify RLS/role inheritance | Real DB roles in controlled tests |
| UI screenshots | Do not stop direct API/CLI | Direct endpoint tests |
| IaC diffs | Can differ from runtime state | Deployed effective policy checks |
| Pen-test snapshots | Valid only at tested time/version | Continuous regressions/monitoring |

## 20. Reviewing failure states and resilience as policy

### 20.1. One fallback cannot fit every action

An unresponsive PDP may allow serving cached **verified unexpired public static content**, but never **granting an admin role**. A KMS outage may put an export job into `RETRY_WAIT`, never writing plaintext. Choose failure behaviors based on confidentiality/integrity/availability needs.

### 20.2. Decision table

| Dependency | Fault | Sensitive action | Safe behavior |
| --- | --- | --- | --- |
| IdP | Invalid signature | Change role | Reject, no grant |
| PDP | Timeout | Share restricted doc | Defer/deny, no share |
| PIP | Stale ACL | Modify contract | Revalidate/fence, no stale edit |
| DB | Commit ACK lost | Create job | Read canonical record before retrying |
| Queue | Duplicate message | Bill/export | Dedup by business intent |
| Provider | Committed, ACK lost | Charge | Reconcile; no new random key |
| KMS | Unavailable | Export archive | No plaintext fallback |
| Storage | Ambiguous upload | Download file | No URL until verified |
| Audit | Required receipt absent | Sensitive mutation | Durable intent/pending or block |
| Quota store | Unavailable | Bulk export | Bounded fallback or defer, not unlimited |
| Cache | Stale permit | Admin action | Fresh authority/epoch or deny |
| DR | Old snapshot restored | Identity and PII | Reapply revocations/privacy state pre-promote |

### 20.3. Each state needs an owner and deadline

```text
PENDING_APPROVAL:
  owner: approver workflow
  expiration: approval deadline
  effect: none

RETRY_WAIT:
  owner: scheduler
  expiration: max attempts/time budget
  effect: known safe before retry

UNKNOWN_OUTCOME:
  owner: reconciler/on-call
  expiration: investigation/escalation deadline
  effect: could exist; do not retry blindly

PENDING_AUDIT:
  owner: audit delivery/recovery
  expiration: receipt SLA + safe cleanup
  effect: staged but not released if audit mandatory
```

### 20.4. Test the right fault checkpoints

A storage error test *before write* misses “object write committed then ACK dropped.” Reviews must require fault injection **both before and after external side effects** for risky operations.

### 20.5. Availability must never trade for unbounded privileges

If a least-privileged role lacks a valid grant, fix the minimal grant via review/canary. **Never** enable automatic root fallbacks to “fix 403s.” If a control causes widespread false denials, fix UX/latency and evidence rather than removing the control.

## 21. Incremental review and rollback with security deltas

### 21.1. Incremental does not mean half-protecting and declaring victory

```text
INVENTORIED
  -> MODELED
  -> SHADOWED
  -> CANARY_ENFORCED
  -> ENFORCED
  -> LEGACY_RETIRED
  -> VERIFIED
```

**SHADOWED ≠ ENFORCED.** If a new policy security fix runs only in shadow while legacy `ALLOW` still executes, risk persists. Maintain **compensating controls and deadlines**.

### 21.2. Canary cohorts

- [ ] Include representative valid traffic and negative probes.
- [ ] Sensitive action/worker/CLI/GraphQL paths included in coverage.
- [ ] Owners/abort triggers defined for policy false denials, outages, and data leaks.
- [ ] Measure p95/p99, queue lag, invalid permits, denied effects, and audit freshness.
- [ ] Trusted versions/digests tracked for app, policy, IAM, schema, and migrations.
- [ ] Clients cannot easily pick endpoints/regions running older policies.

### 21.3. Rollback checklist

- [ ] Known-good artifacts carry provenance and corresponding test evidence.
- [ ] Never revert to known-vulnerable/`allow all` policies.
- [ ] DB schema/migration/data compatibility is clear; `git revert` alone is insufficient.
- [ ] Revocations/role changes are not inadvertently undone.
- [ ] Queues/in-flight jobs/unknown provider effects are handled.
- [ ] Previously issued data copies/exports/signed URLs are not overlooked.
- [ ] KMS/key/backup states stay recoverable with proper permissions.
- [ ] Emergency exceptions have scope, TTL, approval, audit, and auto-expiry.
- [ ] Rollback tested in sandbox/staging with negative/positive tests.

### 21.4. Identity cutover

```text
T0: Old shared credential used by service and workers
T1: New scoped workload identities created and tested
T2: Canary consumer switched to new identity
T3: Remaining consumers migrated
T4: Old credential revoked and denied
T5: Traffic/IAM/secret references verified retired
```

Until T4/T5 execute, **old credential risk remains**. Never mark “least privilege complete” at T1 merely because new identities were created.

## 22. Handling security findings, blockers, and risk acceptance

### 22.1. A structured finding

```yaml
# Sample review finding, contains no PII/secrets.
findingRef: SEC-REV-117
changeRef: SD-REVIEW-284
category: AUTHORIZATION_BOUNDARY
severity: HIGH
title: Export worker can read cross-tenant documents
violatedInvariant: S1
evidence:
  testRef: sd-neg-worker-09
  artifactDigest: sha256-placeholder
impact: Confidentiality scope exceeds job grant
owner: export-platform
remediation: Scope DB role and enforce current resource grant
status: OPEN
dueReview: at-next-release-gate
```

**Never use placeholder values as real evidence.** Severity must weigh actual asset reach/foothold/context rather than treating all findings alike.

### 22.2. Review decisions

| Decision | When | Conditions |
| --- | --- | --- |
| APPROVE | Invariants hold, sufficient evidence, risk within bounds | Sign off exact artifact/scope |
| APPROVE WITH CONDITIONS | Non-blocking gaps have owners and deadlines | Follow-up/post-release checks |
| REQUEST CHANGES | Missing tests, diagrams, or concrete remediation | Gate not yet passed |
| BLOCK | Critical hard invariant broken, unacceptable per policy | Do not promote |
| RISK ACCEPTED | Residual risk approved by proper authority | Scope, expiry, compensating controls, revisit |

**Risk acceptance is not a way to “close tickets”** on unwaivable hard constraints or legal violations; organizational authority/policy must define which risks are acceptable.

### 22.3. What risk acceptance must include

A valid exception needs:

- Description of **specific risk** and affected assets/actors.
- Rationale why immediate fixes are infeasible and alternatives considered.
- Actually effective compensating controls.
- Authorized approver and approval date.
- Tenant/workload/action scope and auto-expiration deadline.
- Monitoring, rollback, and exception-revocation triggers.
- Review date and remediation owner.

“Accept risk because deadline is tomorrow” is insufficient for a critical security boundary.

### 22.4. A good blocker must include a fix path

Do not just write “IAM too broad.” Specify **principal, resource, action, expected scope, negative test, and owner**, so implementers can act immediately and reviewers can verify closure.

## 23. Architecture Decision Records (ADRs) and evidence traces

### 23.1. When is an ADR needed?

When changing trust boundaries/identity/policy/data planes; choosing between microservices and modular monoliths; adding a central PDP; altering topology/KMS/backups; or designing impactful exceptions/fallbacks. Small low-risk changes can use review notes instead of full ADRs depending on workflow.

### 23.2. ADR template

```text
ADR-SEC-204: Restrict export-worker privilege during service split

Context:
- Legacy worker and API share one DB role and object credentials.
- New deployment separates worker process and queue.
- A compromised worker currently can read all tenants and delete
  audit/backup, exceeding business permission.

Decision:
- Separate worker identity/DB role from API and migration roles.
- Enforce tenant/project grant at execution and data boundary.
- Write private, encrypted, job-scoped output only.
- Use canonical idempotent job intent and reconciler on lost ACK.
- Keep audit/backup/IAM administration in independent control plane.
- Stage with shadow + canary, revoke old credentials after cutover.

Alternatives:
- Keep shared root DB role (rejected: platform-wide blast radius).
- Split into many services without privilege separation (rejected:
  complexity grows while effective permissions remain global).
- Scoped module inside monolith first (possible incremental path).

Consequences:
- Increased identity/grant lifecycle and migration work.
- Better containment of compromised export-worker principal.
- New policy/queue/outbox failure modes need tests and runbooks.

Acceptance:
- Actual sandbox worker role cannot read tenant B or modify roles,
  delete backup or audit.
- Authorized tenant A export succeeds under SLO.
- Revoke/queue replay/lost ACK/audit outage produce safe states.
- Legacy root credentials retired and runtime drift monitored.

Residual:
- Authorized job scope may still be exfiltrated by compromised
  worker; minimize scope, TTL, egress and monitor.
- IAM/policy/root admins remain sensitive; require SoD and audit.

Revisit:
- Data residency/tenant isolation or service scale requirements
  change; incident reveals bypass or new common-mode failure.
```

### 23.3. Evidence graph

```text
Business requirement
  -> security invariant
  -> design/ADR decision
  -> implementation entry point/role
  -> test ID and verified artifact version
  -> runtime signal/evidence
  -> review decision + follow-up owner
```

Without traceability from invariants to tests and runtime, reviews easily become ritual. Links/IDs can be stored automatically in CI or review tools without heavy platforms at small scale.

## 24. Case study A — Splitting an Export Worker out of a monolith

### 24.1. Change context

A multi-tenant SaaS runs a monolith handling API requests and PDF exports in the same process. Product wants to move exports to a queue + worker to cut API latency.

**Before change:**

```mermaid
flowchart TB
    USER["User / partner"]
    G["Gateway AuthN"]
    M["Legacy monolith<br/>API + export jobs"]
    DB[("Shared DB superuser")]
    OBJ[("Global object bucket")]
    AUD[("Mutable app logs")]
    USER --> G --> M
    M --> DB
    M --> OBJ
    M -. "logs" .-> AUD
```

**Initial proposal:**

```mermaid
flowchart TB
    USER["User / partner"]
    API["API"]
    QUEUE[("Queue")]
    WORKER["Export Worker"]
    DB[("Shared DB superuser")]
    OBJ[("Global object bucket")]
    USER --> API
    API --> QUEUE --> WORKER
    API --> DB
    WORKER --> DB
    WORKER --> OBJ
```

Although HTTP API latency drops, the system gained **new queue producers, consumers, message replays, and credential sharing**. The worker can still read all tenants and write all object prefixes. No evidence shows reduced blast radius.

### 24.2. Security delta worksheet

| Item | Before | After proposal | Review |
| --- | --- | --- | --- |
| Entry points | API | API + queue/DLQ replay | New trust boundary |
| Principal | Single app identity | API + worker identity? | Real role split required |
| AuthZ | Pre-export in API | Admission and execution | Grant recheck required |
| DB | Shared superuser | Shared superuser | Data blast radius unreduced |
| Storage | Global bucket | Global bucket | Needs tenant/job scope |
| Timing | Synchronous | Queued wait | Revocation/expiry/TOCTOU |
| Retry | Request retry | At-least-once queue | Idempotency/unknown outcomes |
| Audit | App-owned logs | Unclear | Decision/outcome/durable evidence |
| Resource cost | CPU inside API | Worker pools | Quota/bulkhead capacity |
| Data copies | PDF response | Private staging + output objects | Retention/encryption/deletion |

### 24.3. Review findings

**F1 — High:** Worker inherits DB superuser, able to edit roles and read other tenants. *Blocking criterion*: worker principal **cannot** query/write outside approved data scope.

**F2 — High:** Queue event holds `tenantId` and `approved` from producer; worker skips execution-time grant checks. *Remediation*: canonical job intent and execution-time scoped grant/revocation.

**F3 — High:** Object keys can be client-sent, and bucket permits `List/Get/Put(*)`. *Remediation*: server-generated keys, private encrypted outputs, and prefix/key IAM.

**F4 — Medium/High by classification:** Upload timeouts retry with new filenames, creating orphans/leaks. *Remediation*: stable object keys, checksums, `UNKNOWN_OUTCOME`, and reconciliation.

**F5 — High:** Audits log only API accepted, omitting worker outcomes. *Remediation*: independent decision/execution/outcome evidence.

**F6 — Medium:** Tenant A can enqueue thousands of jobs, starving the worker pool. *Remediation*: atomic per-tenant cost quotas, bounded retries, and bulkheads.

Severities here are **illustrative**; real reviews weigh impact/likelihood and data classifications.

### 24.4. Post-review architecture

```mermaid
flowchart TB
    USER["Verified actor"]
    API["API domain PEP"]
    PIP["Authoritative resource/grant facts"]
    LEDGER[("Job ledger + transactional outbox")]
    WORK["Worker execution-time PEP"]
    DATA[("Scoped data access")]
    OUTPUT[("Private encrypted output")]
    AUDIT[("Protected audit")]
    KMS["Purpose-scoped KMS"]
    USER --> API
    API --> PIP
    API --> LEDGER
    LEDGER --> WORK
    WORK --> PIP
    WORK --> DATA
    WORK --> KMS
    WORK --> OUTPUT
    API -. "admission" .-> AUDIT
    WORK -. "execution outcome" .-> AUDIT
```

### 24.5. Further questions reviewers must ask

1. Do bounded job grants expire if queue backlogs exceed TTL?
2. Can the worker read out-of-scope data if its process is compromised?
3. Do CLI/admin scripts hit the DB directly bypassing domain PEPs?
4. Are object checksums verified before issuing signed URLs?
5. When ACLs are revoked mid-job, what are the cancellation semantics?
6. If KMS/audit disconnects, which state does the workflow enter?
7. Are DB commit and outbox enqueue atomic?
8. Do workers share policy epochs/caches with the API?
9. Do backups/restores contain old exports or revoked grants?
10. Who may replay DLQs, and are replays audited?

### 24.6. Measurable exit criteria

```text
Security:
  worker cannot read tenant B or mutate identity roles
  old DB superuser credential revoked
  worker cannot delete backups or audit
  cross-tenant export denied at API + worker/data boundary
  malformed/duplicate/stale queue messages do not exceed scope
  audit decision and actual output reconcile

Availability:
  authorized export succeeds within approved SLO
  tenant A overload does not starve tenant B critical operations
  known transient error follows bounded retry/reconciliation

Recovery:
  no public output from UNKNOWN_OUTCOME
  staged artifacts cleaned, orphan and quota states reconciled
  policy/DB/IAM rollback tested without root fallback
```

### 24.7. Evaluation question

Does adding a new queue **shrink or expand the attack surface**? Here, queues offload API work while **adding boundaries/permissions/copies**. Blast-radius reduction occurs only once the worker is genuinely scoped; never measure security by service count.

## 25. Case study B — Adding caches and search for ACL-protected data

### 25.1. Proposal

Document Service wants lower p99 latency via a Redis cache and a search index. The API protects document reads by owner/project ACLs; initial cache keys are merely `document:{id}`.

### 25.2. Review delta

- DB data now lives in **two new copies**.
- API’s Redis client may read all keys if namespaces are shared.
- Search index may contain unmasked raw PII/attachment metadata.
- DB ACL revocations may fail to invalidate caches/search.
- Shared CDNs/caches can leak responses between tenants A and B.
- Search counts/filters/sorts can infer existence of documents a user cannot read.

### 25.3. Anti-pattern

```ts
// INTENTIONALLY INSECURE: key lacks tenant/actor/policy/ACL context.
const cached = await redis.get("doc:" + request.params.id);
if (cached) return cached;
```

### 25.4. Review checklist

- [ ] Every cached read still enforces a PEP against current resource permissions.
- [ ] Keys/materialized authorized views scope actor/tenant/resource and version.
- [ ] Cache invalidation meets revocation contracts per action risk.
- [ ] Search indexes/filters guard per-item ACLs and hidden fields/counts.
- [ ] Data copies have TTLs, deletion propagation, monitoring, and backup/retention rules.
- [ ] Redis/search identities use least privilege, not global admin.
- [ ] Cache failures never default to `ALLOW` or return raw unfiltered data.
- [ ] Tests cover permission revocation post-cache warmup and read-replica lag.

### 25.5. Realistic test

```text
T0: User A reads permitted document D, populating cache.
T1: Owner revokes A's read grant.
T2: User A calls REST, GraphQL, search and CDN link.

Expected:
  No access beyond the documented revoke consistency window;
  no leaked count, snippet, attachment URL or cache projection.
```

If the contract demands immediate revocation while cache TTL is 24 hours, the design fails despite good latency. Use version/epoch invalidation, resource-bound keys, and fresh authorization on sensitive reads.

## 26. Case study C — Editing admin policy and rolling out across regions

### 26.1. Proposal

Policy v42 allowed `tenant.manager` to export `RESTRICTED` data too broadly. Policy v43 adds approval/MFA. The system spans Regions A/B and workers using local policy bundles.

### 26.2. Failure scenario

```text
Region A: policy v43 (restricted export blocked without approval)
Region B: policy v42 (old broad PERMIT)
Worker pool: v41 (even older policy)
CDN: old signed URLs still usable
```

If attackers intentionally route to Region B or older workers, the security fix fails. This is a **rollout completeness** regression even though the new policy source was reviewed.

### 26.3. Review checklist

- [ ] Every runtime policy artifact has signed/protected provenance and version.
- [ ] Minimum security epochs enforced for critical actions.
- [ ] Policy schema/input/obligations stay backward compatible or fail securely.
- [ ] Region/worker distribution monitored and old bundles decommissioned.
- [ ] Clients cannot select weaker policy versions/routing.
- [ ] Signed URLs/async grants/cached decisions obey revocation policies.
- [ ] Shadow decision diffs never count as enforced fixes.
- [ ] Canaries include valid/invalid restricted exports.
- [ ] Rollbacks from v43 → v42 are blocked or backed by approved compensating controls.
- [ ] Signer compromise incidents have revocation/recovery runbooks.

### 26.4. Evidence to demand

| Claim | Evidence |
| --- | --- |
| v43 active | Per-runtime version/digest/heartbeat |
| No bypass | Direct Region A/B/worker negative tests |
| Approval enforced | Actual obligation + zero side effects |
| Old links revoked | Download URL/TTL/revocation tests |
| Safe rollback | Policy epoch guards and tested runbooks |

## 27. Case study D — Restoring from backup after an incident

### 27.1. Problem

Primary DB corrupted; DR team has a 7-day-old backup. That snapshot still holds a **revoked admin role** and PII records deleted on request after the backup timestamp.

### 27.2. Anti-pattern

```text
Restore snapshot -> health endpoint green -> promote production
```

This can resurrect revoked permissions, reintroduce deleted PII, or restore vulnerable policies. “Restored data is readable” does not mean “current security state is valid.”

### 27.3. Review checklist

- [ ] Backup integrity/provenance/key accessibility verified.
- [ ] Restore targets an **isolated** environment until validation finishes.
- [ ] Current grants, deleted records, and policy epochs reconciled/reapplied.
- [ ] Restore operators hold JIT/action scopes and independent audits.
- [ ] Backup/delete lifecycles stay outside ordinary app runtimes.
- [ ] RPO/RTO measured realistically including security reconciliation time.
- [ ] Test unauthorized reads/writes post-restore using current identities.
- [ ] Sensitive data never auto-replicates to out-of-policy regions/accounts.
- [ ] Key rotation/revocation never renders snapshots unexpectedly undecryptable.
- [ ] Promotion decisions require security + SRE/domain authority per risk.

### 27.4. Distinguishing “restoring” from “reverting to danger”

DR must answer “restore to **a state safe enough to serve**,” not just “restore data bytes.” Plans need authoritative sources able to replay identity/privacy changes **occurring after the snapshot timestamp**.

## 28. Reviewer playbook: running a real review session

### 28.1. Before the meeting

Proposers send the Section 4 change packet, diffs, demos/tests, and review questions. Reviewers triage and send questions early—never force specialists to read an entire repository live during the meeting.

### 28.2. Suggested review session flow

| Stage | Questions |
| --- | --- |
| Business objective | Why change, and what are the feature’s success criteria? |
| Before/after | Which principals, assets, actions, and data flows change? |
| Trust boundaries | Who issues identities/policies; where do side effects happen? |
| Threat delta | Which new footholds or privilege escalation paths exist? |
| Invariants | What must absolutely never go wrong? |
| Failures | Which dependencies have partial/unknown outcomes? |
| Alternatives | Is there a lower-privilege/simpler option? |
| Evidence | Which tests prove this exact boundary? |
| Rollout | Canaries, rollbacks, data compatibility, and owners? |
| Decision | Approve/conditions/block/risk acceptance with rationale? |

### 28.3. Sample reviewer script

> “We are adding an Export Worker. I want to see the worker’s effective IAM role and which data it could read if compromised. We need sandbox-identity tests for cross-tenant reads, backup deletion, and audit mutations; execution-time grant checks when a user is revoked while queued; and lost-ACK plus rollback tests. If the role remains DB superuser, I recommend holding release at `REQUEST_CHANGES`/`BLOCK` per risk policy until scoped roles and tests pass.”

Scripts keep reviews **focused on changes and evidence**, rather than counting new technologies.

### 28.4. Hard questions to ask at the end

- If we remove the Gateway, can any internal path still mutate data?
- If a token leaks, how far can that principal “reach”?
- If PDP/IdP/KMS dies, do fallbacks alter `ALLOW` semantics?
- If one region lags updates, can attackers pick the old path?
- If a deploy rolls back, does it resurrect revoked grants or deleted PII?
- If the audit collector dies, is a green dashboard still trustworthy?
- If a side effect happened before a lost response, do retries duplicate it?
- If reviewers lack sufficient evidence, at what gate does it stop?

## 29. Evidence-based review: measuring before–after security deltas

### 29.1. Modeling effective permissions

```text
Principal (user/workload)
  -> allowed action
  -> tenant / resource / data class
  -> expiry and policy version
  -> reachable storage/network/control plane
  -> business side effect
```

During reviews, build **two permission maps**. Comparing role names alone is insufficient: `export-reader` may still inherit `db-admin`.

### 29.2. Meaningful comparisons

| Dimension | Before | After | Expected review conclusion |
| --- | --- | --- | --- |
| Worker data read | All tenants | Approved job scope | Confidentiality blast radius reduced |
| DB mutation | Roles/accounts writable | Read-only approved views | Integrity protection improved |
| Backup control | App can delete backups | Independent recovery identity | Availability/recoverability improved |
| Object output | Global public | Private tenant/job prefix | Exposure reduced |
| Policy | API-only check | API + execution-time PEP | Complete mediation improved |
| Queue retries | Random new effects | Stable intent/reconcile | Duplicate effects reduced |
| Audit | Mutable app table | Protected append/receipt | Accountability improved |

Numbers in tables are hypothetical; conclusions hold only if **effective permissions and tests** match.

### 29.3. Prioritization is more than scoring

Evaluate by:

1. **Asset criticality/reach** if a foothold is compromised.
2. **Likelihood** of foothold/bypass.
3. **Current control gaps** and detectability.
4. **Expected impact reduction** from the change.
5. **New operational costs/failure coupling**.
6. **Confidence** in current evidence.

Never use arbitrary ordinal totals to override hard constraints like “runtimes cannot delete backups” or “no cross-tenant PII leaks.”

### 29.4. Trade-off paths

Splitting DB roles per tenant cuts confidentiality blast radius while increasing IAM lifecycles/connection pools. Remote PDPs boost consistency while adding an availability dependency. Microservices improve isolation **only when data/identity/control planes genuinely separate**. Reviewers must demand **evidence of both benefits and costs**.

## 30. Negative-test matrix for security reviews

**Methodology:** All tests must run in authorized environments with synthetic identities and data. A case passes when **`DENY` is accurate + zero forbidden side effects + sufficient evidence per threat model**; never create unauthorized access or modify real IAM/backups to test.

### 30.1. Identity and authorization (20 tests)

| # | Scenario | Invariant/outcome |
| --- | --- | --- |
| 1 | Missing token on sensitive API | Zero protected effects |
| 2 | Token with wrong issuer/audience | AuthN blocks; claims untrusted |
| 3 | Expired token still in local cache | Grants no privileged operation |
| 4 | Client sends `X-User-Id=admin` | Header never becomes principal |
| 5 | Client sends `tenantId=B` while belonging to A | Tenant scope unchanged |
| 6 | User A guesses B’s document ID | Cross-tenant `DENY`/no B bytes |
| 7 | GraphQL resolver skips REST middleware | Domain/data PEP still blocks |
| 8 | Authenticated internal workload calls action for unauthorized user | No confused deputy |
| 9 | Manager role of A touches admin resource B | Role scope enforced |
| 10 | Actor lacks project relation despite same tenant | Resource-level `DENY` |
| 11 | Client sends `approved=true` | Rejected as valid approval |
| 12 | Expired MFA/step-up assertion | Obligation fails, zero effects |
| 13 | PDP returns `NOT_APPLICABLE` | Default `DENY` |
| 14 | PDP returns `INDETERMINATE` | Never becomes `PERMIT` |
| 15 | PDP returns malformed response | Decoder fails securely |
| 16 | `PERMIT` decision for resource X replayed onto Y | Binding blocks |
| 17 | User selects vulnerable policy version | Minimum epoch blocks |
| 18 | Unknown action/role introduced by new endpoint | Coverage gate `DENY` |
| 19 | Cached `ALLOW` survives grant revocation | Freshness/revoke contract holds |
| 20 | ACL mutates between check and commit | Version/transaction guard blocks unlawful mutation |

### 30.2. Data, privacy, crypto, and backups (20 tests)

| # | Scenario | Invariant/outcome |
| --- | --- | --- |
| 21 | Runtime DB role tries updating user roles | Denied by effective privileges |
| 22 | Worker tries reading table outside needed scope | DB/data-layer `DENY` |
| 23 | DB role bypasses RLS via table ownership/`BYPASSRLS` | Test catches policy gap |
| 24 | Caller alters RLS tenant context via SQL | Variable not treated as hard trust anchor |
| 25 | Query omits tenant condition | Scoping/DB permissions block |
| 26 | Search index returns tenant B snippet to A | No cross-tenant derived-data leak |
| 27 | Cached document key shared across tenants | Cache/PEP guard blocks leakage |
| 28 | Counts/filters/sorts reveal hidden fields | Field policy blocks inference |
| 29 | Analytics export includes raw PII beyond purpose | Classification/redaction checks fail |
| 30 | Object storage worker uses global list | IAM denies beyond declared prefixes |
| 31 | Signed URL past TTL still accessible | Expiry/revocation test rejects |
| 32 | Missing classification defaults to `PUBLIC` | Fail-safe handling |
| 33 | KMS `DENIED` triggers plaintext fallback | Zero plaintext written |
| 34 | Worker decrypts out-of-scope backup key | KMS authorization `DENY` |
| 35 | App runtime attempts deleting backups | Recovery IAM `DENY` |
| 36 | Backup writer attempts changing legal hold/retention | Governance control `DENY` |
| 37 | Restore resurrects revoked admin role | Security state reconciliation blocks promotion |
| 38 | Restore resurrects deleted PII | Privacy replay/restriction pre-promotion |
| 39 | Logs contain raw JWT/signed URL/document | Privacy scanning gate fails |
| 40 | App role tries editing/deleting full audit history | Audit-plane permission `DENY` |

### 30.3. Workers, queues, and side effects (20 tests)

| # | Scenario | Invariant/outcome |
| --- | --- | --- |
| 41 | Queue message spoofs `approved=true` | Current grant authority required |
| 42 | Unauthorized producer emits privileged job | Producer AuthN/AuthZ blocks |
| 43 | Job enqueued pre-revocation, executed post-revocation | Execution grant semantics enforced |
| 44 | Expired job grant, DLQ replays | No renewed permission |
| 45 | Workload X uses grant bound to Y | Audience/workload `DENY` |
| 46 | Tenant A command ID reused in tenant B | Context binding prevents replay |
| 47 | Duplicate queue delivery | Single logical effect |
| 48 | Two workers race same job | Single fenced owner |
| 49 | Old worker finalizes after lease expiry | Stale fence rejected |
| 50 | External provider commits, ACK lost | `UNKNOWN`/reconcile, no blind duplicate |
| 51 | Client retries with same idempotency key/intent | Same authoritative job |
| 52 | Same key with differing intent | Conflict/no new effect |
| 53 | Outbox publisher crashes after DB commit | Event eventually publishes without duplicate effects |
| 54 | `CANCELLED` job receives redelivery | Terminal transition blocked |
| 55 | Worker reports `COMPLETED` after checksum mismatch | Finalization rejected |
| 56 | Worker sends object to arbitrary external bucket | Storage/egress policy `DENY` |
| 57 | Tenant A enqueues unbounded expensive jobs | Quota/bulkhead blocks |
| 58 | Retry storm during dependency outage | Bounded retry/admission, no collapse |
| 59 | Missing audit receipt on restricted export | No unauthorized release |
| 60 | HTTP 403 returned after DB effect | Side-effect assertion catches regression |

### 30.4. CI, IaC, governance, and availability (25 tests)

| # | Scenario | Invariant/outcome |
| --- | --- | --- |
| 61 | Untrusted PR job tries reading prod secrets | Isolated build identity `DENY` |
| 62 | PR install script tries deploying prod image | Protected release `DENY` |
| 63 | Unapproved artifact digest deployed | Admission guard rejects |
| 64 | IaC grants `iam:*` to ordinary worker | Effective policy check fails |
| 65 | IAM role inheritance widens despite name `read-only` | Permission diff catches |
| 66 | Network egress opens arbitrary destinations | Policy/reachability test catches |
| 67 | Direct-IP/host-network bypasses proxy | Effective network controls tested |
| 68 | TLS certificate expired; code skips validation | No insecure bypass |
| 69 | CI policy signer key rotated; old issuer still trusted | Revocation/provenance test fails |
| 70 | Policy v43 released to A, B remains v42 | Version/epoch protection blocks sensitive bypass |
| 71 | App v1 lacks new mandatory policy attribute | No permissive default |
| 72 | Policy author self-approves broad allow rule | SoD/branch protection blocks |
| 73 | Feature flag `SKIP_AUTHZ` toggled by app runtime | Control-plane permission denies |
| 74 | Expired break-glass grant | Privileged action `DENY` |
| 75 | Exception stays enabled past expiration | Automated revoke/alert |
| 76 | PDP outage triggers `catch → ALLOW` | Fault test catches fail-open |
| 77 | KMS outage triggers global master key fallback | Guard denies |
| 78 | Audit collector down yields “0 errors” dashboard | Freshness/heartbeat alarm |
| 79 | Quota store down defaults unlimited | Fallback policy blocks |
| 80 | Canary promoted with missing telemetry | Promotion gate holds |
| 81 | Rollback restores vulnerable allow-all policy | Security epoch gate rejects |
| 82 | Rollback restores DB superuser credential | Credential/IAM gate rejects |
| 83 | DR role restores data into unapproved account | IAM/approval `DENY` |
| 84 | Service split leaves old legacy CLI with global access | Entry-point inventory catches bypass |
| 85 | Incident operator disables independent audit without approval | Control-plane policy `DENY`/alert |

### 30.5. Picking sufficiency per change

Not every minor UI PR must run all 85 tests here. Reviews select the **subset tied to the security delta** alongside a continuous automated baseline suite. However, modifying a hard boundary demands real tests at that boundary; never skip merely because running the suite is costly.

### 30.6. Recording clear statuses

```text
PASS: Verified behavior with declared artifact/policy/runtime scope
FAIL: Invariant violated or test observed forbidden effect
BLOCKED: Test environment/credential/evidence not available
NOT_APPLICABLE: Justified by documented scope/threat model
NEEDS_REVIEW: Evidence incomplete or ambiguous
```

Never turn `BLOCKED` into `PASS`. If a test result is ambiguous because the collector died, state the limitation and assign an owner.

## 31. Positive tests: strong security while still serving users

1. Tenant A user reads A’s resource per ACL with exact field projections.
2. Owner executes a valid business state transition.
3. Project manager creates properly scoped export, enqueuing job once.
4. Worker with valid identity/grant processes the job within the right tenant.
5. Valid step-up/approval policy obligations are accepted and audited.
6. Duplicate requests with the same canonical intent return the existing job.
7. Retries after transient DB errors pre-effect create no duplicate commands.
8. Lost ACK after object write reconciles and finalizes exactly one output.
9. Signed URL within TTL issues for a still-authorized actor matching classification.
10. Expired URLs can be re-issued after fresh valid authorization.
11. When a worker terminates, other workloads continue within quota/bulkhead SLOs.
12. Tenant B still performs essential work while tenant A has a massive backlog.
13. Newly scoped DB roles satisfy valid queries at acceptable latency.
14. Identity credential rotation preserves legitimate sessions within contract.
15. Protected policy bundles/CI releases with valid digests deploy safely.
16. Canary policies intentionally `DENY` known vulnerabilities without blocking unrelated valid paths.
17. Break-glass matching case/TTL/approval restores service with post-review.
18. Backup/restore sandboxes satisfy RPO/RTO and current privacy/security reconciliation.
19. Audit decisions/outcomes correlate end-to-end without leaking PII.
20. Search indexes/caches return accurate ACL-filtered results/counts post-permission update.
21. Network segmentation blocks forbidden egress while allowing needed KMS/IdP destinations.
22. Support admins use named approved sessions instead of shared superusers.
23. Security event/metrics pipelines keep heartbeats and stay within lag bounds.
24. Controlled rollbacks preserve compatible schemas/grants without resurrecting known vulnerabilities.
25. Old privileged credentials/routes are revoked while migrated legitimate consumers keep working.

### 31.1. Why positive tests are mandatory

A security control causing so many false denials that staff “temporarily turn on root” is unsustainable. Legitimate action success rates, latencies, and time-to-fix missing permissions are part of **operational security**, not just UX.

### 31.2. Measuring both sides

```text
Safety:
  unauthorized action -> denied; no protected effects

Liveness:
  authorized action -> succeeds under agreed SLO

Recoverability:
  dependency failure -> bounded safe state and return to service
```

Reviews never accept “DENY everything” as a finished design.

## 32. Fault-injection matrix for reviewers

### 32.1. Checkpoints

```text
F01: Gateway validates identity, resource ACL read times out
F02: PDP returns INDETERMINATE instead of PERMIT/DENY
F03: PIP replica returns stale tenant/ACL attributes
F04: User grant revoked between policy check and DB commit
F05: Tenant A attempts unauthorized resource through GraphQL
F06: Redis cache serves old ALLOW after revoke
F07: DB transaction commits, caller loses ACK
F08: Outbox publisher crashes after sending queue event
F09: Queue delivers the same command twice
F10: Two workers race claim, first lease later expires
F11: Worker grant expires while job waits in backlog
F12: Provider commits charge, ACK lost
F13: KMS unavailable before encryption
F14: KMS DENIED because wrong workload/key scope
F15: Object storage writes archive, response lost
F16: Stored object checksum/tenant metadata mismatch
F17: Audit sink accepts event but durable ACK lost
F18: Audit/metrics collector stops emitting heartbeat
F19: Quota store unavailable under request spike
F20: Region B has old policy bundle after security fix
F21: Old support role still has read-all privilege
F22: Invalid signing credential during policy release
F23: CI PR job runs untrusted dependency script
F24: New IAM role gets unexpected wildcard grant
F25: Restore snapshot includes old admin session grants
F26: Restore reintroduces PII deleted since snapshot
F27: Canaries lose telemetry during rollout
F28: Emergency role expires mid-maintenance operation
F29: Rollback returns vulnerable policy version
F30: Incident isolation cuts off audit/backup controls
```

### 32.2. Asking questions by fault phase

| Phase | Question |
| --- | --- |
| Before authorization | Can missing/invalid identity infer `PERMIT`? |
| After authorization, before effect | Can ACL/grant/version mutate? |
| During external effect | On timeout, could the effect have committed? |
| After effect, before DB/audit ACK | Does reconciliation determine the exact result? |
| During recovery | Are old privileges/PII or data copies resurrected? |
| Post-rollout | Does monitoring/drift catch old policies still running? |

### 32.3. Safe fault injection

Run inside **authorized sandboxes/canaries**, using synthetic tenants, rate/compute budgets, abort criteria, on-call owners, and test data backups. Never intentionally probe real data without permission, delete production backups, or trigger outages outside authorized scope.

### 32.4. Fault PASS conditions

```text
Fault injected at known checkpoint
  AND no unauthorized confidentiality/integrity side effect
  AND state machine captures known/unknown outcome faithfully
  AND bounded retry/reconciliation or safe stop works
  AND audit/telemetry has reliable evidence
  AND legitimate recovery path remains available
```

A fault test asserting only HTTP 500 proves none of those.

## 33. Secure evolution is continuous monitoring

### 33.1. Finishing a review does not freeze the environment

Within 30 days post-release, any of these can happen:

- A role receives a wildcard permission outside the pipeline.
- A developer adds a CLI/batch route skipping the domain PEP.
- A new worker runs with an outdated policy bundle.
- A dependency develops a security issue.
- Redis cache TTL increases beyond revocation budgets.
- A backup restore job receives storage deletion rights.
- KMS keys/signing credentials rotate out of sync.
- An incident operator leaves an exception open past deadline.
- A new data copy appears in analytics without retention rules.

Secure design requires **drift detection and review triggers**, not one-time sign-off.

### 33.2. Architecture fitness functions

Some invariants can become automated checks:

```text
No runtime DB principal can ALTER USER ROLES or DROP critical data.
No export worker may decrypt backup keys or delete backups.
No untrusted CI PR job can read production deploy secrets.
No sensitive API/queue action lacks a resource-level PEP.
No client can choose a lower policy security epoch.
No unknown policy result is treated as PERMIT.
No public object contains restricted customer exports.
No protected deployment uses unsigned/unapproved artifact digest.
No break-glass grant survives beyond approved TTL.
No tenant data copy lacks an owner and retention/deletion policy.
```

Tests need **static checks + real sandbox IAM/effect tests + runtime drift signals**, because a linter cannot verify real cloud permissions.

### 33.3. Continuous evidence dashboard

| Signal | Expected use |
| --- | --- |
| Deployed policy/app digest distribution | Block version skew |
| IAM wildcard privilege diffs | Detect grant expansion |
| Unused/stale credentials | Rotation/revocation follow-up |
| New public endpoints | Trigger threat-delta reviews |
| New data outputs/storage prefixes | Trigger privacy-lifecycle reviews |
| Cross-tenant denials and actual effects | Monitor policy bypass attempts |
| Pending/unknown jobs and reconciliation age | Protect idempotency/integrity |
| Backup/restore drill currency | Ensure recoverability |
| Audit feed freshness/heartbeat | Never mistake 0 alerts for OK |
| Exceptions nearing expiry | Auto-removal/re-review |

### 33.4. Maintaining the checklist

1. Map checklist items to **changes** and **threat categories**.
2. Automate repeatable checks; never force reviewers to fill machine-measurable data manually.
3. Assign owners to non-automatable items.
4. After incidents, add new regression/fault checkpoints and refine the checklist.
5. Revisit items marked `NOT_APPLICABLE` to prevent stale assumptions.
6. Archive review template versions and decisions; old decisions do not automatically fit new architectures.
7. Evaluate false positives and review fatigue so teams do not tune out critical signals.

### 33.5. Trigger-driven cadence, not calendar-only

Periodic audits may follow organizational policy, yet emergency IAM edits or new external data flows must trigger reviews **when they arise**. Calendar cadences only catch accumulated drift; they never replace change-triggered reviews.

## 34. Common mistakes when using the checklist

### 34.1. “All boxes ticked means safe”

**Wrong:** reviewer confirms `AuthZ checked` without knowing policy scope, effective roles, or side effects.

**Fix:** high-risk boxes require invariants, evidence, artifact versions, and owners.

### 34.2. “We have WAF/mTLS, so no resource checks needed”

**Wrong:** WAF or mTLS cannot know whether a user owns document B.

**Fix:** domain/resource PEPs + data-layer IAM and cross-tenant tests.

### 34.3. “Least privilege is the role name”

**Wrong:** A `read-only` role may inherit admin or read all PII.

**Fix:** verify effective permissions by resource/action/tenant and threat assumptions.

### 34.4. “Review code only, skip config”

**Wrong:** A one-line IAM diff can grant `Resource: "*"`; an S3 bucket policy can turn public.

**Fix:** review code + deployments + IAM/policies + runtime drift and data copies.

### 34.5. “Test only the happy path”

**Wrong:** Never testing PDP timeouts, stale grants, lost external ACKs, or rollbacks.

**Fix:** negative + fault + recovery tests at side-effect boundaries.

### 34.6. “Shadow policies fix vulnerabilities”

**Wrong:** Shadow `DENY` only logs telemetry; legacy paths still execute.

**Fix:** canary enforcement, verify all entry points, and retire old paths.

### 34.7. “Compliance review means done”

**Wrong:** Audit process passes while lacking resource-level AuthZ proof and breach containment.

**Fix:** link requirements to technical invariants, tests, and runtime evidence.

### 34.8. “Every finding is a blocker”

**Wrong:** Overly heavy processes push teams to bypass reviews altogether.

**Fix:** triage risk by asset/reach; enforce hard invariants, automate low-risk checks, and use valid conditions.

### 34.9. “Deadlines justify root fallbacks”

**Wrong:** “Temporary” broad access often lingers and gets exploited.

**Fix:** scoped JIT exceptions, independent approvals, auto-expiry, and documented rollbacks—never unbounded access.

### 34.10. “Code rollback rolls back security state”

**Wrong:** Data/schemas/grants/keys/caches and external effects may not revert cleanly.

**Fix:** plan data/policy/revocation compatibility and post-rollback reconciliation.

### 34.11. “Data is encrypted, so share publicly”

**Wrong:** Apps or URL holders may hold decrypt authority; key policies may be overly broad.

**Fix:** data classification, private storage, scoped KMS, current authorization, TTLs, and monitoring.

### 34.12. “No errors on dashboard means PASS”

**Wrong:** Dead feeds/collectors create fake zero-alert dashboards.

**Fix:** heartbeats, freshness, source coverage, and release gates blocking on missing telemetry.

## 35. Evaluation rubric and review decision making

### 35.1. Suggested rubric

| Group | Reference weight | Required evidence |
| --- | ---: | --- |
| Change inventory and trust-boundary diff | 15% | Before/after diagrams, scopes/owners |
| Threat model and invariants | 15% | Footholds, impacts, hard constraints |
| IAM/AuthZ/secure defaults | 20% | Effective roles, PEP/unknown-failure tests |
| Data/crypto/privacy/recovery | 15% | Data copies, KMS/backup/retention tests |
| Integration/negative/fault evidence | 20% | Zero forbidden effects and working valid paths |
| Rollout/governance/observability | 15% | Canary/rollback, owners, audits, drift |

Weights are instructional only—**never sum points to offset** a cross-tenant data leak or app-layer delete-backup permission breaking hard invariants.

### 35.2. Evaluation levels

**Insufficient information:** missing before/after views, unknown effective permissions, or missing boundary evidence.

**Needs design changes:** hard invariants broken, overly broad permissions, missing fail-secure paths, or unhandled unknown external effects.

**Conditionally testable:** sound design yet missing integration/DR/SLO evidence; not yet production-ready.

**Ready with controls:** hard invariants and tests pass in scope, with canaries/rollbacks, monitoring, and owners.

**Verified post-release:** effective policy/data/runtime state read back/monitored; old privileged paths retired, residual risks properly authorized.

### 35.3. Review outcomes are scoped decisions

```text
Review decision: APPROVE_WITH_CONDITIONS
Scope: Canary release only, 5 synthetic tenant cohorts
Artifact: app digest D + policy epoch 43 + IAM version I
Approved findings: No critical boundary regression observed
Conditions:
  - Verify data-layer DENY for old legacy CLI
  - Run storage lost-ACK fault test with reconciler
  - Confirm audit feed heartbeat throughout canary
Not approved:
  - Production-wide promotion
Owner: Platform + security reviewers
Re-review: Before production expansion
```

Never treat a **canary approval** as production-wide approval. Whenever artifacts/configs/policies/tenant scopes change, revisit the review decision.

### 35.4. When is risk acceptance insufficient?

If contractual/legal terms mandate non-waivable controls, or policy sets mandatory hard invariants (e.g., no public PII/cross-tenant leaks), reviewers lack unilateral authority to grant exceptions. Report blockers, owners, and valid risk-reduction options.

## 36. “One-page” checklist before approving production

This section is an **operational summary**. Detailed checks in earlier sections remain necessary for high-risk changes.

### A. Changes and boundaries

- [ ] Before/after architecture and inventories of data/control/recovery flows exist.
- [ ] All new principals, APIs, queues, replicas, partners, and IAM/keys recorded.
- [ ] Security delta and threat scenarios with blast radius documented.
- [ ] Hard invariants and owners defined.

### B. Permissions, defaults, data

- [ ] Verified user/workload identities and tenant/resource PEPs across all entry points.
- [ ] DB/KMS/storage/CI IAM least privilege verified via effective tests.
- [ ] Zero client-supplied `admin/approved/tenant` authority.
- [ ] Unknown/invalid/timeout policies never turn into `PERMIT`.
- [ ] Data copies, classification, encryption, retention, and deletion covered.
- [ ] Backup/audit/control planes independent commensurate with risk.

### C. Integrity and failures

- [ ] Protected side effects occur only after verified policy + state guards.
- [ ] Async commands have canonical intents/idempotency and leases/fencing.
- [ ] Lost ACK/`UNKNOWN_OUTCOME` reconciled before retrying.
- [ ] Revoked grants, stale caches, and version skew open no rights past contract.
- [ ] KMS/PDP/audit/quota outages never fail open.
- [ ] Recovery/DR and rollbacks preserve current security/privacy state.

### D. Evidence/release

- [ ] Negative tests prove zero forbidden effects; positive tests meet SLOs.
- [ ] Fault injection covers before/after external effects, not just HTTP errors.
- [ ] Actual artifact/policy/infra versions match review evidence.
- [ ] Canaries have heartbeats, rollback/abort owners, and metrics.
- [ ] No remaining critical blockers; exceptions have scope/TTL/authority.
- [ ] Old privileged credentials/routes/policies have revocation dates and verification.
- [ ] Decisions include reviewers, scope, conditions, residual risks, and revisit triggers.

### E. Post-release

- [ ] Deployed identities/policies/objects/drift re-verified.
- [ ] Audit/metrics/reconciliation show no out-of-SLA backlogs.
- [ ] Temporary exceptions expired or re-reviewed.
- [ ] Security regressions and lessons learned added to automated checks.

### 36.1. Never enter “N/A” unconditionally

When an item does not apply, record **why it does not apply** based on component/data/action scope. “No external providers exist in this change” is valid when backed by inventory; “already security-reviewed previously so no check needed” is usually insufficient.

### 36.2. Using the checklist to stop on time

If artifact versions are missing, side-effect evidence is absent, or reviewers cannot trace data flows or privacy states, the appropriate status may be **`NEEDS_REVIEW`/`BLOCKED`**. An under-evidenced review does not prove the design is broken, yet must never self-mark `PASS`.

## 37. Self-assessment questions

1. How does secure evolution differ from designing securely only at launch time?
2. Across which dimensions is the “security delta” of a code/config change measured?
3. Why can reviewing a one-line IAM wildcard matter more than reviewing a thousand lines of UI code?
4. How does a security invariant differ from a specific security configuration?
5. Why shouldn’t microservice count serve as a direct indicator of blast radius?
6. How do architecture reviews and code security reviews differ in objectives?
7. Which initial footholds must a threat-model review assume?
8. Why does post-release verification still matter after PR tests PASS?
9. Which changes must trigger a new review immediately rather than waiting for periodic schedules?
10. What minimum scope/owner/evidence/version fields must a change packet contain?
11. Does the string “reviewer approved” in YAML prove approval on its own?
12. Why must security review decisions bind to commit/policy/IAM artifact digests?
13. What risk arises if artifacts change while keeping an earlier approve status?
14. How can reviewers prove a “read-only” DB role actually limits resource access?
15. Why does a private network not replace resource authorization?
16. mTLS authenticates workloads, so why can users still exploit BOLA?
17. Which attributes from raw client input must never be trusted as authority?
18. How does a Policy Enforcement Point differ from a Policy Decision Point in final behavior?
19. Why does PDP returning `DENY` not itself prove the DB was not mutated?
20. Which non-HTTP entry points must complete mediation cover?
21. What does secure defaults require when a request omits tenant/project scope?
22. How should unknown actions/classifications be handled?
23. When security-critical config is missing, should the app start with broader permissions?
24. Why does a private YAML config fail to prove a runtime bucket is private?
25. How do role inheritance/table ownership/`BYPASSRLS` affect DB privilege reviews?
26. Why is an RLS session variable set by a compromised SQL client not a strong trust anchor?
27. Which dimensions beyond action names must least privilege constrain?
28. How does workload identity differ from delegated user authorization?
29. Does role `tenant.admin` automatically grant rights over another tenant’s resources?
30. When a user revokes a grant between policy check and commit, what mechanisms protect against it?
31. Why do stale `ALLOW` caches pose risks for admin/export actions?
32. Which contexts and versions must complete authorization cache keys include?
33. Must field-level policies check filters, sorts, counts, and aggregations too?
34. Is a search index returning unauthorized snippets a data leak even if the list API filters?
35. Which copies must data lineage cover after adding analytics/search/backups?
36. In data protection, how does encryption-at-rest differ from resource ACLs?
37. How should KMS key purposes/grant scopes separate backups and production data?
38. When KMS is unavailable, why is a plaintext fallback wrong?
39. How do signed URL TTL/recipient limits relate to privacy deletion/revocation?
40. Why can a backup restore resurrect revoked roles or deleted PII?
41. Which factors beyond DB bytes must restore tests verify?
42. Which old security permissions must Expand–migrate–switch–contract remove?
43. Why must DDL-privileged migration scripts never share roles with runtime services?
44. How does dual-write cause partial failures and data inconsistencies?
45. How can a tenant backfill script accidentally copy data across tenants?
46. What do SQL conditional updates by state/version solve, and what do they leave unsolved?
47. How can async queue messages become confused deputies?
48. Why must workers check grants at execution time?
49. Does queue duplicate delivery guarantee exactly-once business effects?
50. How must stable command IDs and idempotency keys bind to actors/tenants/scopes?
51. What state must a job transition to on external provider timeout after commit?
52. Why not blindly retry with a new command ID when ACKs drop?
53. How do worker leases/fencing prevent duplicate finalization?
54. Should a `CANCELLED` job ever automatically re-enter `QUEUED` on retry?
55. Should quota store outages default to unlimited?
56. Through which shared resources does one tenant flooding a queue affect others?
57. How can circuit breakers weaken security depending on fallback code?
58. How do `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` differ in meaning?
59. Must fail securely always return HTTP 403 on every outage?
60. How can a degraded read-only mode still endanger PII?
61. How do audit decisions differ from final enforcement and actual outcomes?
62. Why is one `logger.info` insufficient proof of audit durability?
63. How does giving an application permission to delete all audit history expand blast radius?
64. When monitoring feeds die and error counts read 0, which heartbeat/freshness signals must be checked?
65. Why must untrusted PR builds be isolated from production secrets and deploy identities?
66. What trouble do mutable `latest` artifact tags cause for security test evidence?
67. Does pinning dependency digests automatically prove a package is benign?
68. Can a signed policy bundle be malicious despite a valid signature? Why?
69. In which situations should policy authors, approvers, signers, and deployers be separated?
70. Why does shadow `DENY` not immediately fix a legacy effective `ALLOW` flaw?
71. How does multi-region policy version skew create bypass paths?
72. How do minimum security epochs block rolling back to vulnerable policies?
73. Which paths need testing when canarying a new business service split from a monolith?
74. What does an old shared credential remaining active post-cutover indicate about residual blast radius?
75. Why can code rollbacks fail to revert external effects and security states?
76. Why must risk acceptance include owners, scopes, expiries, controls, and triggers?
77. Can a hard constraint unwaivable by policy or law be risk-accepted?
78. Distinguish `APPROVE WITH CONDITIONS` from production-wide `APPROVE`.
79. How should reviewers write `BLOCK` findings so developers can fix and verify them?
80. What evidence beats “security checked” in a PR description?
81. Which invariants can architecture fitness functions check repeatedly across releases?
82. Can static lint and IaC diffs replace real sandbox IAM tests?
83. Why must negative tests assert side effects rather than just HTTP responses?
84. What role do positive tests play in avoiding “secure but unusable” systems?
85. How does fault injection after external commits differ from faults before effects?
86. If a canary loses telemetry, should you promote or hold the gate? Why?
87. If a security exception expires without owner confirmation, what must happen?
88. Describe a compromised-worker scenario and list five privileges to remove from its role.
89. For the cache/search case study, write a revocation/stale-ACL test spanning REST, GraphQL, and search.
90. Write a complete review decision statement: “We approve scope X on artifact Y because evidence E proves invariants I, with conditions C, owner O, and revisit trigger T.”

## 38. Final practice exercise: self-reviewing a change before sign-off

### 38.1. Problem statement

A product team wants to add “Export all project documents” and offload processing from the API to a separate worker. They also add a Redis cache to show status quickly, object storage to save exports, a “temporary” `document-admin` cloud role, and let customer support replay failed jobs.

The proposal reads:

```text
Business goal:
  reduce API p99 latency and improve large export throughput

Changes:
  new POST /v2/exports
  new queue + worker + replay CLI
  new Redis keys "export:{id}"
  new object bucket "exports"
  one shared document-admin role for API, worker, support
  new policy check at API admission

Fallbacks:
  if PDP unavailable: allow existing users
  if KMS unavailable: use old storage credentials
  if upload timeout: retry with a new random object key

Release:
  canary by tenant, rollback to legacy API if needed
```

### 38.2. Learner tasks

1. Build the **security delta** across API, worker, queue, storage, cache, and support CLI.
2. Draw before/after trust boundaries, identifying all principals with effective permissions.
3. Write at least 8 security invariants, including cross-tenant data isolation and no fail-open.
4. Define minimum permissions for API, worker, support, KMS, audit, and backup.
5. Point out all insecure fallbacks in the proposal and replace them with safe failure states.
6. Design execution-time authorization, job grants, idempotency, and reconciliation.
7. Design Redis keys/cache TTLs/invalidation by tenant/actor/job/ACL context.
8. Propose 10 negative, 5 positive, and 5 fault tests with side-effect evidence.
9. Define release gates, canary metrics, rollback checks, and old-credential revocation deadlines.
10. Write a review decision listing blockers, owners, evidence, and accepted residual risks.

### 38.3. Analysis guide

**Critical issues:**

- `allow existing users` when PDP is down: fails to verify current resource authorization, easily fails open.
- Shared `document-admin` role: turns worker/support compromise into full platform access.
- Old storage credentials on KMS failure: unverified encryption/key scopes; potential bypass.
- Retrying with random object keys after ambiguous uploads: duplication/retention/data leak risk.
- Cache keys of only `export:{id}`: can leak job/status across tenants.
- Support replay CLI: adds a privileged entry point requiring named identities, case/TTL bounds, audits, and grant rechecks.

**Suggested remediation:**

- API verifies actor/project ACLs with atomic admission/quotas/idempotency.
- Worker gets scoped role/lease, rechecking fresh grants before reading and outputting; storage IAM enforces private encrypted prefixes.
- Cache/status endpoints verify owner/tenant/ACLs, with version semantics on keys and expiries.
- Lost ACK → `UNKNOWN_OUTCOME`, checksum/provenance reconciliation, zero public URLs before finality.
- KMS/PDP down → pending/defer/deny per action risk; no arbitrary fallbacks.
- Audit decisions+executions+outcomes and protect replay tools.
- Canaries/rollbacks never restore root credentials or weaker policies.

### 38.4. Sample review decision

```text
Decision: REQUEST_CHANGES / BLOCK production promotion

Reasons:
1. Runtime+support share document-admin with cross-tenant reach.
2. PDP outage falls back to permissive authorization.
3. KMS failure fallback and public/private output semantics undefined.
4. Ambiguous upload retry can duplicate sensitive data.
5. Redis and replay CLI lack tenant/grant/authz boundaries.

Required evidence:
- Actual scoped IAM/storage/KMS sandbox DENY probes
- REST/worker/CLI cross-tenant negative tests
- PDP/KMS outage and lost-ACK fault injections
- Current permission and TTL checks on status/download
- Audit/outbox/rollback and old-secret revocation plan

Conditions for re-review:
- Revised architecture and ADR
- Passing tests on reviewed artifact/config/policy versions
- Confirmed legitimate export SLO and rollback runbook
```

### 38.5. Self-critique

A team might argue “we added multiple new layers so defense in depth is stronger.” Ask: which layer actually **blocks** a concrete attack path, which merely adds a network hop, and which genuinely shrinks a compromised worker’s permissions? Only layers with clear boundaries/enforcement/evidence count as mitigations.

## 39. Summary

The **Secure Evolution and Review Checklist** is a method for **preserving secure design invariants as a system keeps evolving**. Every new feature, IAM grant, data replica, queue, or policy bundle must be examined as a **security delta** capable of shifting trust boundaries, blast radius, and failure semantics.

To put this into practice:

1. **Start from before/after:** assets, principals, actions, data/control planes, third parties, flows, and copies.
2. **State invariants and threat deltas:** user A cannot read tenant B, workers hold no IAM/backup admin rights, unknown policies never `PERMIT`, denied requests cause zero side effects.
3. **Review decisions at the right boundaries:** verified identity/resource facts, final PEPs, DB/storage/KMS/CI least privilege, secure defaults, privacy lifecycles.
4. **Design failure states and recovery** before release: timeouts, revocations, queue duplicates, lost ACKs, audit outages, rollbacks, and restores must never create unauthorized privileges.
5. **Demand evidence:** negative tests asserting actual effects, positive tests verifying legitimate SLOs, fault injection before/after external commits, runtime effective IAM, policy digests/epochs, and audit correlation.
6. **Review through gates:** triage → design/ADR → PR → integration → canary → production → drift monitoring; never mistake shadow policies or one-time sign-offs for permanent enforcement.
7. **Make accountable decisions:** scope, artifact versions, blockers, conditions, authorized risk acceptance, owners, deadlines, and revisit triggers.
8. **Update the checklist from reality:** automation, incident learnings, exception expiries, new data copies, and privilege drift.

**Final message:** A checklist is not a set of “yes/no” boxes rubber-stamping releases. It is a **continuous verification contract across design, source code, runtime permissions, operations, and evidence**. A qualifying review must clearly show **what changed, what remains protected, which failures were handled, which tests prove it, who is accountable, and what conditions require revisiting the decision**.
