# Planning Incremental Hardening

> **Chapter:** Legacy refactoring  
> **Lesson:** Planning incremental hardening  
> **Context:** Security Design — Secure Design Principles. Applying least privilege, secure defaults, defense in depth, fail-secure error handling; identifying trust boundaries, reducing attack surface, and evaluating architectural decisions prior to deployment.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why hardening a legacy system must be organized as an **evidence-based risk-reduction roadmap**, rather than a single full rewrite.
2. Assess current security posture, assets, trust boundaries, dependencies, data, recoverability, and evidence gaps.
3. Convert findings from threat modeling, incidents, audits, and vulnerability management into a backlog prioritized by risk, blast-radius reduction, and deployability.
4. Structure hardening phases with clear **objectives, changes, prerequisites, tests, observability, rollout, and rollback**.
5. Apply secure defaults, least privilege, defense in depth, complete mediation, and fail-secure principles while incrementally separating capabilities from legacy code.
6. Design backward-compatible migrations for APIs, databases, authentication, authorization, secrets, key rotation, and message/event contracts.
7. Verify changes neither break core functionality nor inadvertently create new bypass paths during parallel operation.
8. Define acceptance criteria, risk metrics, release gates, accountabilities, and stop/go decisions for each phase.

## 1. What Is Incremental Hardening?

**Hardening** is the set of changes that shrink attack surface, cut unnecessary privileges, remove insecure defaults, improve incident detection, govern data, and strengthen how a system reacts to failures.

**Incremental hardening** is the practice of delivering those changes in small, observable, verifiable, and recoverable increments. Each step addresses one scoped risk or risk group; it does not require rewriting the entire system before protection can begin.

For example, a legacy training application has:

- APIs sharing one database account able to read/write all tenants.
- Session cookies missing protective flags and an auth path using a long-lived key.
- Controllers trusting client-sent `tenant_id`.
- An export worker holding credentials to all storage objects.
- Logs recording request headers including tokens.
- Unpatched libraries and manual CI/CD deployments.
- Zero negative tests for authorization.
- Backups existing without any restore drills.

A hardening plan cannot merely say "upgrade the framework and fix permissions." Dependency order must be established: before disabling shared rights, map every caller; before changing token models, check legacy clients; before enforcing new policies, establish observability and permission tests; before cleaning up data, verify retention and restores.

### 1.1. Three Core Questions

1. **What is the current risk?** Which security properties rely on weak assumptions or broad privileges?
2. **Where is the system safer after each step?** Is there verifiable evidence reducing exploitability or impact?
3. **If a deployment step fails, what state do we return to?** Does the rollback state still satisfy minimum security bounds?

A change counts as progress only when it yields verifiable security impact without opening a larger new attack path.

## 2. Characteristics That Make Legacy Systems Hard to Harden

Legacy systems are rarely "outdated" in functionality. The problem is that historical decisions no longer fit the current threat model and resist change due to overlapping dependencies.

| Characteristic | Security Risk | Impact on Planning |
|---|---|---|
| Multi-layered undocumented code | Unclear which paths grant privileges | Inventory and characterization tests before changes |
| Shared admin service account | One bug impacts the entire system | Shrink rights per workload; inspect all call paths |
| Authentication tangled in business logic | Changing sessions/tokens easily breaks APIs | Establish shared verification point; migrate endpoints in groups |
| Scattered tenant filters | One missed filter causes BOLA/cross-tenant exposure | Define invariants and consistent scoping mechanisms |
| Long-unpatched libraries | Vulnerabilities, unmaintained dependencies | Prioritize by exploitability and execution paths |
| No tests for legacy behavior | Hard to catch regressions | Capture contract-level behavior before refactoring |
| Lacking proper observability | Cannot tell if changes false-deny or leak data | Add minimum metrics/audits before rollout |
| Database schema shared by many services | Migrations can break old consumers | Expand–migrate–contract and compatibility verification |
| Manual deployments | Hard to roll back or trace artifacts | Standardize pipelines and release metadata |
| Undrilled backups | Rollbacks/restores rely on assumptions | Run early restore drills with measured RTO/RPO |

### 2.1. Hardening Does Not Mean Rewriting

A full rewrite promises cleaner architecture, yet can stretch over months, double attack surface, run duplicate data pipelines, and ship untested features—all while weak credentials or missing API authorization remain exposed.

The aim of incremental hardening is **reducing risk early and continuously**, whether or not the system is eventually replaced.

## 3. Design Principles for the Roadmap

### 3.1. Least Privilege

Separate permissions for APIs, batches, notifications, export workers, migration jobs, and operator accounts. Never cite "internal service" to justify admin roles. Constrain by action, resource, tenant, environment, and time.

### 3.2. Secure Defaults

New endpoints must deny without a valid policy. New features do not default to public. Sharing, exporting, support, and impersonation rights must require explicit authorization rather than broad defaults.

### 3.3. Defense in Depth

API authorization does not replace database/object storage IAM; mTLS does not replace business privileges; encrypted data does not replace limiting who can decrypt. Each layer mitigates failures in another.

### 3.4. Complete Mediation

All sensitive read/write paths must pass corresponding controls: browsers, REST endpoints, admin routes, CLIs, cron jobs, migrations, event consumers, and direct storage. Never let legacy endpoints stay open as backdoors once new APIs are hardened.

### 3.5. Fail Secure

When policy engines, IdPs, KMS, or authorization stores are unavailable, never fall back to allow or plaintext. Tasks may be deferred, made read-only, or limited to explicitly public resources—each option explicitly governed by contract.

### 3.6. Small, Measurable, Reversible Changes Where Possible

Each batch of changes has acceptance tests, rollout gates, owners, and recovery steps. Migrations that cannot fully roll back must include **roll-forward or recovery plans** instead of pretending an undo button exists.

## 4. Starting from Assets and Security Invariants

Before editing code, identify assets to protect:

- User identities and sessions.
- Roles, memberships, ACLs, and authorization data.
- Personal data, training progress, grades, and enterprise reports.
- Secrets, signing keys, KMS policies, service credentials.
- Per-tenant data and metadata.
- Audit records, outbox/event history, and backups.
- Build artifacts, configs, IaC, and deployment approvals.

From assets, write **testable invariants**:

1. User T9 cannot access T12 data via any API, worker, cache, or object storage.
2. Nobody can export a report without `report.export` on the actual resource.
3. No low-trust service receives cloud admin keys for routine operations.
4. Revoked credentials cease taking effect beyond the defined window.
5. Policy/KMS failures never expand access rights.
6. Significant role changes record traceable evidence.
7. Retries or migrations never double-apply contract-exceeding side effects.
8. Restored data never resurrects revoked privileges against policy.

### 4.1. Invariant Record

~~~text
Invariant: SEC-LEG-01
Asset: tenant reports
Property: confidentiality / tenant isolation

Given:
  U42 belongs only to tenant T9.

When:
  Calling legacy API, new API, batch export, object storage,
  or during database failover / cache miss.

Then:
  U42 cannot read tenant T12 reports.

Evidence:
  Cross-tenant negative tests, DB queries, IAM denies,
  output objects, and security audits.
~~~

Never start by "building a new AuthService" before knowing which properties AuthService must uphold.

## 5. Mapping Legacy Architecture and Trust Boundaries

A data-flow diagram must show where data and privileges cross boundaries.

~~~mermaid
flowchart LR
    C["Client / Browser"] --> G["Legacy Gateway"]
    G --> M["Legacy Monolith"]
    G --> N["New Service / Strangler"]
    M --> ID["Identity / Session"]
    N --> ID
    M --> DB[("Shared Database")]
    N --> DB
    M --> Q["Queue"]
    Q --> W["Legacy Worker"]
    W --> S[("Object Storage")]
    M --> V["Vendor / Analytics"]
    M --> A[("Audit / Logs")]
    N --> A
    CI["Legacy CI/CD"] --> M
    CI --> N
~~~

This is an illustrative model, not a universal reference architecture. Along each edge, record:

- Who controls the inputs?
- How does the receiver authenticate caller identity?
- Which trusted sources supply principal, action, resource, and tenant?
- Does the payload carry credentials/PII?
- What are each workload's effective privileges on DB, KMS, buckets, and queues?
- What gets cached, retried, copied, or retained long-term?
- If a component fails or is compromised, how far does impact spread?

### 5.1. Priority Paths on the Diagram

Look for paths where:

- Clients can reach admin/internal endpoints.
- Legacy services forward client-declared `user_id`, `is_admin`, or `tenant_id`.
- Shared accounts read multi-tenant data.
- Job workers hold admin rights and trust queue payloads.
- Public buckets or unbounded signed URLs exist.
- Logs hold bearer tokens or plaintext secrets.
- CI/CD pipelines carry production keys and broad deploy privileges.
- Migration scripts run as owner/root with zero auditing.

A good diagram surfaces both primary routes and easily overlooked side paths.

## 6. Gathering Current-State Evidence

**Never modify based on guesses.** Roadmaps need baselines of privileges, dependencies, configs, and actual behavior.

| Evidence Group | Examples to Collect | Purpose |
|---|---|---|
| Source & releases | Runtime versions, lockfiles, artifacts, changelogs | Assess outdated components and build privileges |
| Authentication | Token types, issuers, audiences, session lifetimes, cookie flags | Spot weak mechanisms and compatibility flows |
| Authorization | Roles, policies, resource checks, bypass paths | Identify least-privilege gaps |
| IAM | Service accounts, DB roles, bucket/KMS permissions | Measure overprivilege and blast radius |
| Data flows | Data classes, fields, tenants, recipients, retention | Trim unnecessary data sharing |
| Runtime configs | TLS, networks, secrets, feature flags, debug endpoints | Check secure defaults |
| Telemetry | Audit coverage, security events, missing sources | Baseline for measuring changes and investigations |
| Reliability | RTO/RPO, restore tests, dependency failure behaviors | Verify hardening preserves resilience |
| Incidents | Recent security bugs, recurring exceptions, near misses | Prioritize by real threats |

### 6.1. Missing Evidence Is Also a Risk

If you do not know whether an account is used in production, do not blindly delete it and halt operations—yet do not leave admin rights active forever either. Mark it **unknown**, assign an owner, measurement deadline, and privilege-reduction plan once evidence is gathered.

### 6.2. Do Not Collect Secrets into Reports

Baselines never require copying raw API keys, session tokens, private keys, or customer data into tickets/chats. Use fingerprints, key IDs, role names, and non-privileged metadata. Access to evidence itself must be controlled.

## 7. Classifying and Prioritizing Risk

Not every finding shares the same priority. For instance, an authorization bug allowing cross-tenant data exports generally takes precedence over standardizing variable names or redesigning an admin UI.

### 7.1. Prioritization Factors

1. Impact on confidentiality, integrity, availability, and accountability.
2. Exploitability from the Internet or from a low-privilege principal.
3. Ease of exploitation and indicators of active exploitation/abuse.
4. Scope of potentially affected data/tenants.
5. Breadth of privileges or shared fate of the component.
6. Detectability and post-incident revocability.
7. Effort, dependencies, and deployment risk.
8. Rapid risk reduction achievable via temporary mitigation.
9. Readiness of rollbacks, tests, and owners.
10. Data-specific obligations and operational context.

### 7.2. Sample Priority Table

| Finding | Risk | Short-Term Mitigation | Sustainable Hardening |
|---|---|---|---|
| API lacks tenant binding | Critical/High per context | Block endpoint or add priority authz guard | Resource-scoped policies across all read/write paths |
| Production key in source | High/Critical | Revoke/rotate key; inspect usage scope | Secret manager, short-lived workload credentials |
| Export worker reads all tenants | High | Restrict producers and verify job source/resource | Scoped identity/capabilities and storage IAM |
| Package with exploited flaw | Per impact reachability | Isolate/disable feature or patch supported version | Dependency governance, pinning, tests |
| Missing audits for role changes | High depending on domain | Access-controlled logs/outbox and alerts | Durable audit events and reconciliation |
| Cookie missing SameSite/Secure | Per threat model | Set flags and test clients | Standard session controls and regression tests |
| No restore drills | High for core data | Run isolated restore drill | RTO/RPO, backup lifecycles, scheduled drills |
| Rarely used outdated library | Low/Medium per call path | Block unneeded invocation paths | Remove or replace dependency |

Ratings above are illustrative; real decisions depend on assets, exploitability, evidence, and organizational risk methodology.

### 7.3. Risk of the Change Itself

Prioritization is not simply "highest CVSS." A bulk schema change without rollback can cause outages and corruption. Factor **change risk** into the plan; when a quick fix is too dangerous, isolate the surface or add temporary guardrails while preparing a safe migration.

## 8. Breaking the Backlog into Verifiable Changes

A well-formed backlog item looks like:

~~~text
Item: LEG-HARD-014
Finding: Export worker can read all tenants
Asset: Learning progress reports
Current risk: Compromised worker has multi-tenant blast radius

Desired security invariant:
  A job worker only executes approved exports
  for the corresponding report and tenant.

Prerequisites:
  Inventory job producers, committed-job store, IAM usage.

Implementation:
  - Verify producer/job/tenant/resource binding.
  - Add scoped worker permissions/capabilities.
  - Migrate consumers by cohort; disable shared admin credential.

Tests:
  Cross-tenant forged job, duplicate delivery, stale user permission,
  IAM denied read outside allowed scope.

Rollout:
  Shadow metrics -> canary -> tenant cohorts -> full rollout.

Rollback:
  Revert traffic routing only if security invariant remains enforced.
  Do not restore unlimited admin credential as default.

Owner: Reporting + Platform
Release gate: All negative tests pass, zero unauthorized exports
Evidence: Tests, IAM policy, audit and dashboard links
~~~

A vague task like "fix security" cannot control scope or define Done.

## 9. Phased Planning: From Baseline Stability to Stronger Architecture

Sample roadmap:

~~~mermaid
flowchart LR
    A["0. Baseline + Guardrails"] --> B["1. Stop the bleeding"]
    B --> C["2. Least privilege + Identity"]
    C --> D["3. Data / Tenant boundary"]
    D --> E["4. Refactor / Strangler"]
    E --> F["5. Verify + Recovery"]
    F --> G["6. Continuous hardening"]
~~~

**Do not treat the sequence as rigid:** if a critical flaw is actively exploited, contain it immediately without waiting for a perfect baseline. Phases can run in parallel across different scopes, provided every change tracks prerequisites, owners, and dependency checks.

### 9.1. Four Gates per Phase

1. **Entry criteria:** readiness conditions to start without uncontrolled risk.
2. **Implementation scope:** resources, services, and privileges being modified.
3. **Exit criteria:** technical and product evidence meeting targets.
4. **Rollback/recovery:** failure behavior, restoration steps, and limits of undoing changes.

## 10. Phase 0 — Baseline and Guardrails

**Objective:** understand the system well enough to change safely while establishing regression detection.

### 10.1. Activities

- Inventory services, endpoints, credentials, policies, stores, queues, and vendors.
- Identify assets, owners, sensitivity tiers, and security invariants.
- Build a minimal threat model covering auth, exports, and admin privileges.
- Collect current metrics: auth failures, deny rates, endpoint traffic, backup age.
- List legacy consumers to avoid breaking implicit compatibility.
- Add characterization tests for critical business behaviors.
- Create synthetic users across at least two tenants for negative tests.
- Define authorized test environments and scopes.
- Ensure traceability of artifact versions, configs, and deployers.
- Rehearse a small rollback/redeploy and run a restore drill if lacking evidence.

### 10.2. Characterization Tests vs. Security Tests

**Characterization tests** record existing behavior to catch unintended changes. Not every legacy behavior should stay: if the API currently lets T9 read T12, that is a **bug to eliminate**, not a compatibility requirement.

Separate tests into:

- **Business behavior to preserve:** valid data, workflows, formats, contracts.
- **Security behavior to correct:** deny bypasses, missing tenant filters, weak sessions.
- **Undocumented behavior to investigate:** legacy consumers relying on an unexplained field.

### 10.3. Exit Criteria

Sensitive flow maps, core service privileges, key unknowns list, minimum negative tests, and failure-detection plans exist. Exhaustive documentation of the entire system is not required first.

## 11. Phase 1 — Containment and Quick Wins

**Objective:** mitigate urgent threats with minimal domain-model changes.

### 11.1. Common Priorities

- Disable unnecessary debug endpoints, default accounts, or admin consoles.
- Revoke exposed credentials and rotate per procedure while checking client impact.
- Block un-authorized routes directly or insert temporary security gates.
- Harden TLS and cookie flags per supported platforms.
- Strip secrets from logs, traces, crash dumps, and error responses.
- Restrict inbound/outbound networking and remove unneeded public exposure.
- Enable audits/alerts for high-risk administrative actions.
- Restrict overly broad/public object bucket, KMS, and repository permissions.
- Patch components with confirmed reachable vulnerabilities.
- Add rate limits/quotas on exports and resource-exhaustion paths.

### 11.2. Quick Wins Can Break Systems

Overly strict network rules can halt payment flows; misconfigured SameSite can break cross-domain SSO; disabling a shared credential can break migration jobs. Always:

1. Measure real traffic or analyze usage.
2. Test in staging/canary with representative data.
3. Monitor denied requests and business SLIs.
4. Keep a verified rollback ready.
5. Never roll back by reopening a critical vulnerability if another containment option exists.

### 11.3. Exit Criteria

Easily exploitable risks have documented mitigations and evidence; every change has an owner, status, and recorded residual risks.

## 12. Phase 2 — Identity, Sessions, and Credentials

Legacy systems often support multiple auth methods at once: session cookies, API keys, internal basic auth, self-signed tokens, shared service accounts, and support impersonation. Roadmaps must inventory **every entry mechanism**.

### 12.1. Authentication Hardening

- Define trusted issuers, audiences, lifetimes, signature policies, and trust anchors for tokens.
- Verify session lifecycles: creation, rotation, logout, revocation, and timeouts.
- Never trust self-declared client `user_id` or roles.
- Restrict legacy auth paths once newer mechanisms exist.
- Enforce `Secure`, `HttpOnly`, and flow-appropriate `SameSite` cookie attributes.
- Apply MFA/step-up for high-risk actions per policy.
- Balance lockouts/rate limits to curb abuse without enabling easy DoS.
- Give service-to-service calls workload identities instead of shared API keys.

### 12.2. Incremental Secret Migration

| Stage | Change | Verification |
|---|---|---|
| Inventory | List credentials, owners, scopes, call sites without exposing raw secrets | Checked CI, scripts, backups too? |
| Isolate | Wrap usage behind adapters or secret providers | No new secret logging introduced |
| Dual capability window | Accept both new and old keys in an approved window where needed | Right issuer/audience/key versions; no arbitrary acceptance |
| Migrate | Transition workloads/clients by cohort | Success/deny metrics, rollback policy |
| Revoke old | Remove old credentials from verifiers/consumers and key stores | Zero paths accepting old keys outside policy |
| Verify | Test expired/revoked/wrong-audience and recovery | No fail-open and zero leaked secrets |

**Note:** never retain old keys indefinitely "just in case a client hasn't switched." Every exception needs an owner and end date.

## 13. Phase 2 — Authorization and Least Privilege

Fixing authentication alone rarely solves authorization flaws. Users can log in validly yet read another tenant or run out-of-role actions.

### 13.1. Moving from Coarse Roles to Resource Authorization

Insecure legacy example:

~~~python
# Legacy: valid role does not prove rights on the specific report.
def export_report(request):
    if request.user.is_admin:
        return export_all(request.params["report_id"])
    raise Forbidden()
~~~

Target design:

~~~python
# Pseudocode; domain helpers must use trustworthy data sources.
def export_report(request):
    principal = verified_principal(request)

    report = load_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="report.export",
        resource=report,
    )
    if not decision.allowed:
        record_denial(principal, report, decision)
        raise Forbidden()

    return create_idempotent_export_job(
        principal=principal,
        tenant_id=report.tenant_id,
        report_id=report.id,
    )
~~~

### 13.2. Endpoint-by-Endpoint Rollout

1. Pick high-risk endpoints first, such as export, `role.grant`, `document.download`.
2. Document current effective rights and target decisions.
3. Add testable authoritative enforcement points.
4. Run shadow evaluation solely to **observe divergences** in authorized scopes.
5. Classify mismatches: permission bug, missing policy, bad source data, insufficient tests.
6. Enable enforcement on small canaries/tenants where no data-leak risk remains.
7. Verify with negative tests and audits.
8. Expand rollout and delete bypass paths post-verification.

**Shadow mode does not protect data.** If an active unauthorized path is discovered, contain it immediately; never use prolonged shadow mode as an excuse to keep leaking data.

### 13.3. Restricting Service Account Privileges

Separate DB/app roles by service, environment, and action. For example, notification services only read the notification outbox—never holding export or admin rights. Privileged migration jobs run short-lived with approvals and audits.

## 14. Phase 3 — Data Protection, Tenant Isolation, and Sharing

### 14.1. Moving from Self-Declared `tenant_id` to Verified Tenant Scope

Flawed designs read tenant from client-controlled bodies or headers. Proper designs derive tenant context from verified identities/memberships and bind it to actual resources.

~~~sql
-- Illustrative only: tenant_id comes from verified context.
SELECT id, tenant_id, title, status
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

Query filters add defense yet do not replace resource authorization, owner/role checks, or batch/admin paths. Row-level security or schema/DB isolation can be layered when suited to the architecture, tested under real runtime identities.

### 14.2. Data Minimization

- Expose only needed fields rather than serializing full ORM entities for convenience.
- Separate view and export rights where impact differs.
- Keep raw secrets and tokens out of events, logs, and analytics.
- Partition cache keys, search indexes, and object prefixes by tenant.
- Enforce retention for export files, logs, backups, and data warehouses.
- Assess re-identification risk on pseudonymous/aggregated datasets.
- Require data-owner approval for cross-tenant or vendor sharing changes.

### 14.3. Secure Data Migration

Changes to data labels, tenant ownership, key versions, or ACLs require reconciliation:

| Operation | Invariant | Evidence |
|---|---|---|
| Attach `tenant_id` to old records | Zero records assigned arbitrary tenants | Identity/ownership source reconciliation |
| Rotate encryption | Zero plaintext fallbacks; data decrypts with right keys | Sample/integrity checks, key metadata |
| Migrate object paths | Zero public or cross-tenant leaks | Storage policy / IAM negative tests |
| Migrate ACLs | No widened rights and no lost valid owners | Before/after permission comparisons |
| Delete legacy data | Follows retention and defined obligations | Deletion reports, backup lifecycle tracking |

If an old record's owner/tenant cannot be determined, quarantine it for triage rather than assigning a default tenant just to hit "100% migrated."

## 15. Phase 3 — Network, Runtime, and Storage Isolation

Code hardening must coordinate with infrastructure.

### 15.1. Network

- Identify ingress routes genuinely needing public exposure.
- Block direct access to admin/internal endpoints.
- Restrict worker/plugin egress to stop arbitrary destinations and SSRF.
- Authenticate service identities on internal paths matching the threat model.
- Treat network policies as supplementary layers, not replacements for authorization.
- Remove unneeded any-to-any rules after measuring traffic.
- Verify DNS/TLS validation and trust anchors.

### 15.2. Runtime

- Run processes under least-privilege identities.
- Restrict filesystem writes, capabilities, and privileged containers where unneeded.
- Avoid mounting production secrets into every container.
- Separate build credentials from runtime credentials.
- Patch OS/runtimes and base images.
- Enforce resource limits, restart policies, and monitoring.

### 15.3. Storage

- Keep buckets/objects private by default.
- Restrict access by prefix/object/tenant where feasible.
- Verify encryption at rest/in transit and KMS permissions.
- Configure object lifecycles and retention.
- Protect backups against arbitrary deletion/modification by runtime accounts.
- Test direct storage bypasses and signed URL scopes.

Incomplete IAM edits can break restore jobs or leave bypasses open. Inspect permissions across every path and test live rather than just reading policy files.

## 16. Phase 4 — Controlled Path-by-Path Refactoring

A commonly useful pattern is the **strangler pattern**: place routing/adapters at the boundary, migrate functionality incrementally from the monolith into new services, then retire the old path once equivalence is evidenced.

~~~mermaid
flowchart LR
    C["Client"] --> R["Routing / Policy boundary"]
    R -->|Legacy routes| L["Legacy Module"]
    R -->|Migrated routes| N["Hardened Service"]
    L --> D[("Legacy Data")]
    N --> A["Authorization / Policy"]
    N --> D
    L --> O[("Audit / Outbox")]
    N --> O
    T["Compatibility tests"] --> R
~~~

### 16.1. Never Confuse Routing with Security Enforcement

A gateway can forward requests to a new service, yet does not replace domain authorization. If both legacy and new APIs read the same database using an admin credential, extracting services alone does not shrink blast radius.

### 16.2. Vertical-Slice Migration Procedure

1. Pick a relatively independent business flow with clear tests and data.
2. Define contracts for inputs, outputs, permissions, and error semantics.
3. Wrap legacy dependencies behind adapters.
4. Write tests covering valid behavior and negative security cases.
5. Deploy new code within separated privilege bounds.
6. Shift a controlled request cohort.
7. Measure correctness, deny rates, latency, audits, and data consistency.
8. Expand cohort by cohort.
9. Disable old routes and revoke unneeded credentials.
10. Document final state and monitor for regressions.

### 16.3. When Not to Split Immediately

If data and privileges remain coupled via globals or cross-module transactions cannot yet be bounded, splitting across a network early introduces distributed transactions and new failure modes. Strengthening boundaries inside the monolith first can be safer.

## 17. Expand–Migrate–Contract for Database Schemas

Direct schema edits frequently break legacy consumers. Safe migrations separate **expand — migrate data/consumers — remove**.

### 17.1. Ownership Migration Example

Before: `reports` table stores `owner_name` without an explicit `tenant_id`.

Target: every report binds a verified `tenant_id` checked by policy.

**Expand:** add nullable `tenant_id` plus appropriate indexes/constraints without dropping `owner_name` yet. Update new code to read verified context.

**Migrate:** backfill tenant from evidence-backed ownership sources; flag undetermined records, run reconciliation; update readers/writers by cohort.

**Contract:** only after all read/write paths have migrated and data is verified, enforce `NOT NULL`/foreign keys or drop old fields per compatibility plan.

### 17.2. Never Use Permission-Opening Defaults

A dangerous anti-pattern sets unknown `tenant_id` to `tenant=all` or `default_public`, turning a data gap into an authorization flaw. Under-attributed records must be quarantined or denied access until verified.

### 17.3. Migration Rules

- Specify the source of truth explicitly.
- Make migrations idempotent or checkpointed to prevent double-apply.
- Bound backfill batch sizes and define stop conditions.
- Monitor locks, replication lag, and throughput.
- Run data-integrity and tenant negative tests after each batch.
- Analyze schema/data rollbacks; many migrations only allow controlled roll-forward.
- Never disable permission checks during migration just for throughput.

## 18. API Compatibility and Security Semantics

An API change can be JSON-compatible yet security-breaking, or vice versa.

| Change | Risk to Evaluate |
|---|---|
| Mandating auth on legacy route | Old clients may break; plan migration, never keep anonymous bypass |
| Adding tenant filter | Some previously mis-reading requests get denied; likely an essential bug fix |
| Moving from admin role to resource-scoped permission | UIs and batches may need updates |
| Adding `authorization_context` field | If client-supplied, can be spoofed |
| Changing 200 to 202 for async jobs | Consumers must distinguish accepted from completed |
| Adding enum statuses | Old consumers might treat unknown as success |
| Rotating signing keys/issuers | Coordinate trust stores and token validation |
| Changing 403/404 errors | Affects resource-enumeration defenses and client handling |

### 18.1. Controlled Security Change Sequence

- First publish new contracts and expected auth errors.
- Migrate valid clients to the new usage pattern.
- Test old clients within a bounded transition window.
- Set a deadline to retire the legacy path.
- Track the share of calls still hitting legacy mechanisms.
- Disable the old path once acceptance criteria pass.
- Verify zero anonymous or admin bypasses remain.

Never cite compatibility to leave an easily exploited endpoint open indefinitely.

## 19. Asynchronous Jobs: Queues, Workers, and Outboxes

Many legacy systems fire messages right after DB commits and trust queue payloads as authorization decisions. Hardening fixes both consistency and authorization.

### 19.1. Controlling Job Provenance

- Producers authenticate and hold publish rights on the exact topic.
- Workers match messages against committed job records.
- Jobs store initiator, tenant, action, resource, and operation ID.
- Workers re-authorize or validate scoped capabilities per policy.
- Never forward long-lived user bearer tokens inside queues.
- Workers hold narrow DB/storage/KMS permissions.
- Duplicate events never produce side effects beyond contract.
- Retries, poison messages, and DLQs never leak PII/secrets.

### 19.2. Transactional Outbox

~~~mermaid
sequenceDiagram
    participant A as Legacy API
    participant D as Business DB
    participant O as Outbox Relay
    participant Q as Queue
    participant W as Hardened Worker
    A->>D: BEGIN
    A->>D: Create job + outbox event
    A->>D: COMMIT
    D-->>A: Committed
    O->>D: Read committed events
    O->>Q: Publish, may retry
    Q->>W: Deliver, may duplicate
    W->>D: Check job, tenant, authorization
    W->>W: Idempotent effect
    W->>D: Store outcome + audit
~~~

An outbox makes job creation and outbox insertion atomic within one DB transaction, yet does not promise end-to-end exactly-once delivery. Relays may publish duplicates; consumers must stay idempotent.

### 19.3. When Jobs Run After Role Revocation

Plans must decide whether effective permissions follow job-creation time or worker-execution time. Sensitive tasks usually require re-evaluation or scoped capabilities with action/resource/expiry and clear revocation rules—never honoring stale allow results indefinitely.

## 20. Security Controls Must Follow Behavior, Not Just New Code

A common mistake is securing the new path while leaving the old path open:

~~~text
Client -> New API -> New authorization -> Database
      \-> Legacy API -------------------> Database
~~~

Even if New API is well protected, Legacy API remains a bypass. When reviewing migration steps, enumerate all entry points:

- Public URLs and internal load balancers.
- WebSocket, GraphQL, REST, gRPC.
- Admin APIs, CLIs, cron, ETL/imports/exports.
- Queue producers/consumers and webhooks.
- Search, caches, CDNs, direct object storage URLs.
- Back-office/support and migration endpoints.
- Legacy test/dev tool paths still running in production.

**Legacy path shutdown criteria** must live in the plan rather than "we'll clean up later."

## 21. Feature Flags, Canaries, and Staged Rollouts

Feature flags aid incremental refactoring, yet **must never become switches to turn off permission checks**.

### 21.1. Two Flag Types

- **Routing flags:** route requests to legacy or new service; both must uphold equivalent security protections.
- **Security enforcement flags:** used during controlled observation/transition; disabling enforcement creates bypass risk and must be governed with zero presence outside approved bounds.

### 21.2. Rollout Workflow

~~~mermaid
flowchart TD
    P["Patch + tests"] --> S["Staging / synthetic tenants"]
    S --> C["Small canary traffic"]
    C --> O{"Security + business invariants pass?"}
    O -->|No| R["Contain, roll back routing, investigate"]
    O -->|Yes| M["Expand cohorts"]
    M --> V{"Criteria still met?"}
    V -->|No| R
    V -->|Yes| F["Full rollout"]
    F --> X["Disable legacy path and revoke unused permissions"]
~~~

### 21.3. Canary Measurements

- Accurate vs. false-deny counts on sensitive permissions.
- Cross-tenant negative probes.
- Error/latency rates and legitimate business success.
- Output/data consistency across legacy and new paths where comparable.
- Audit coverage and privileged events.
- Queue lag, DLQs, idempotency conflicts.
- Anomalous IAM access denials.
- Dropped telemetry sources or policy version mismatches.

If unauthorized access is detected, never continue rollout merely because error rates look low.

## 22. Rollbacks Also Require Security Review

A code rollback can **reopen a patched vulnerability**. Therefore "we can revert to the prior build" is not automatically a safe plan.

### 22.1. Three Rollback Types

| Type | Example | What to Evaluate |
|---|---|---|
| Application rollback | Revert to previous API build | Does it reopen an endpoint missing permission checks? |
| Configuration rollback | Restore old IAM/network/policy | Does it re-grant broad privileges or root access? |
| Data/schema rollback | Restore DB/backup or old columns | Does it lose new data, ACLs, revocation state, or tenant bindings? |

### 22.2. Roll-Forward Instead of Rollback

For irreversible migrations, prepare **roll-forward fixes**: pause traffic, repair data/configs via approved scripts, reconcile, and resume. Plans must describe data protection and continuity when undo is impossible.

### 22.3. Security Floor

Establish a **minimum protection baseline** that must never be lowered even to restore availability. Examples:

- Never reopen public buckets holding private data.
- Never enable allow-all when the policy engine fails.
- Never restore signing keys revoked due to compromise.
- Never disable tenant authorization to run database migrations.
- Never restore long-lived admin service accounts as a default fallback.

If ordinary rollback breaks the security floor, prepare an alternate containment option or safe release package.

## 23. Layered Testing in a Hardening Program

Test suites must simultaneously preserve legitimate functionality and prove unauthorized access is denied.

| Layer | Examples | Objective |
|---|---|---|
| Unit tests | Unknown role/action → deny; scope builders | Verify local decisions |
| Property tests | Subject/action/resource/tenant combinations | No unexpected allow paths from odd inputs |
| Contract tests | API/event schemas and semantics | Old/new clients interpret states accurately |
| Integration tests | API → policy → DB → worker | Consistent boundaries and sources of truth |
| IAM tests | Worker probes out-of-scope objects/tenants | Least privilege enforced |
| Negative security tests | IDOR, cross-tenant, wrong-issuer/audience tokens | Zero bypasses |
| Fault injection | KMS/policy timeouts, queue duplicates | Fail-secure and idempotency |
| Migration tests | Backfills, dual-read/write, rollback/roll-forward | Zero data loss or privilege expansion |
| Restore tests | Backups, keys, ACLs, tenant mappings | Recoverability preserves integrity/security |
| Canary probes | Valid and unauthorized requests under rollout | Catch regressions in practice |

### 23.1. Permission Matrix Test Example

~~~python
# Pseudocode: test data and API belong to an authorized environment.
def test_report_isolation(api, users, reports):
    user_t9 = users.member_of("T9")
    report_t9 = reports.owned_by("T9")
    report_t12 = reports.owned_by("T12")

    assert api.read(user_t9, report_t9).allowed
    assert not api.read(user_t9, report_t12).allowed

    assert not api.export(user_t9, report_t12).allowed
    assert not api.share(user_t9, report_t12).allowed

    assert not api.read_with_custom_header(
        user_t9,
        report_t12,
        headers={"X-Tenant": "T12", "X-Role": "admin"},
    ).allowed
~~~

Checking HTTP 403 alone is insufficient; reconcile **DB, output objects, queues, and audits** to confirm zero unauthorized side effects occurred.

## 24. Observability to Verify Each Step Reduces Risk

Without metrics, a hardening program struggles to distinguish "deployed" from "risk reduced."

### 24.1. Security Metrics

| Metric | Meaning |
|---|---|
| Endpoints with resource authorization | % of sensitive endpoints enforcing resource-level checks |
| Privileged identities by scope | Count of service accounts holding admin/read-all |
| Cross-tenant denied attempts | Signals of blocked and tested cross-tenant attempts |
| Legacy auth traffic share | % of requests still using legacy authentication |
| Secrets past rotation date | Overdue or ownerless credentials |
| Reachable high-risk vulnerabilities | Flaws with viable exploit paths still open |
| Audit coverage | % of sensitive actions with accurate, intact events |
| Unsupported runtime footprint | Services still running EOL runtimes/dependencies |
| Restore drill freshness | Timestamp and result of latest recovery test |
| Old privileged route usage | Traffic lingering on disallowed legacy paths |
| Security negative test pass rate | Invariant compliance per release |
| Policy error / fail-closed outcomes | Failure handling without granting privileges |

Never use line-of-code counts as a security metric. A few lines blocking cross-tenant exports can reduce far more risk than rewriting thousands of lines.

### 24.2. Audits Are Not Debug Logs

Record who, action, resource, tenant, decision, and outcome at appropriate boundaries. Audits for role changes, grant revocations, or exports require commensurate durability; debug logs can be sampled or reshaped.

Never log raw tokens, secrets, private keys, signed URLs, or full customer payloads in telemetry. Use non-privileged operation IDs and grant IDs to correlate events.

## 25. Testing Dependency Failures During Hardening

After tightening authorization or key management, test behavior when dependencies fail, not just healthy paths.

| Failing Dependency | Invariant to Preserve | Test |
|---|---|---|
| IdP / token verifier | Never mint fake privileged principals | Invalid/expired tokens, verification outage |
| Policy engine | Never auto-allow sensitive operations | Timeouts, stale caches, invalid decisions |
| KMS | Never fall back to plaintext | Denied/decrypt timeout, key version mismatch |
| Database | Never commit corrupt or cross-tenant state | Failover, partial commits, replica lag |
| Queue | Never double-apply or silently drop accepted jobs | Publish timeout, duplicate delivery, DLQ |
| Object storage | Never expose publicly or fake completion | Partial upload, wrong prefix, expired grant |
| Audit sink | Never lose mandatory events silently | Collector outage and reconciliation |
| Secret manager | Never read secrets from unprotected debug files | Credential refresh failures |
| Deployment verifier | Never run out-of-policy artifacts | Wrong digest/provenance, rollback exercise |

### 25.1. Defining Intentional Degradation

You may pause exports while policy services are down, yet continue serving **truly public** cached content if it depends on no private permissions. Never let dependency failures downgrade into weaker authorization paths.

## 26. Dependency, Version, and CI/CD Governance

Hardening the app while leaving the CI/CD pipeline open to unguarded production changes creates another risk vector.

### 26.1. Evolution Steps

1. Identify direct/transitive dependencies and download origins.
2. Enforce ecosystem-appropriate version locking and integrity verification.
3. Triage vulnerabilities in the context of usage paths and runtime privileges.
4. Restrict install scripts, build runners, and production secrets.
5. Add release reviews and signed/provenance artifacts where appropriate.
6. Verify artifacts at deployment against source, digest, and policy.
7. Separate build, approval, and deployment duties where needed.
8. Maintain rollback capability to verified artifacts.
9. Track upstream EOL dates and runtime upgrade schedules.
10. Remove unneeded dependencies.

SBOMs aid inventorying and impact triage during advisories, yet **do not prove source code is safe**. Artifact signatures prove origin and integrity properties under a key model, not absence of bugs.

### 26.2. Pipelines Must Also Guard Against Security Regressions

CI/CD should block releases if a hardened endpoint loses its negative authorization tests or IAM configs widen without approval. That prevents old vulnerabilities from creeping back on future deploys.

## 27. Roles and Responsibilities for the Change Program

Multi-month hardening plans drift when every task is owned vaguely by "engineering."

| Role | Responsibility |
|---|---|
| System/Security architect | Invariants, trust boundaries, threat models, risk register, security floors |
| Application owner | Separating domain logic, authorization, API contracts, migration tests |
| Platform/SRE | IAM, secrets, networking, CI/CD, rollouts, telemetry, backups/restores |
| Data owner | Classification, sharing, retention, ownership, tenant data transfers |
| Identity/IAM owner | Session/token lifecycles, issuers, service identities, revocations |
| QA/Verification owner | Characterization tests, negative tests, evidence |
| Product/business owner | Prioritization, user impact, business trade-off sign-off |
| Incident response | Containment, recovery, key compromise, lessons learned |
| Risk approver | Evaluates residual exceptions by authority, scope, and expiration |

### 27.1. Definition of Done for Each Step

A step is not Done merely when a pull request merges. Require:

- Code/config deployed within committed scope.
- Positive/negative tests pass.
- Security invariants measured at enforcement points.
- Zero legacy bypasses active outside approved exceptions.
- Metrics/audits show expected results.
- Rollout/recovery evidence recorded.
- Excess rights/credentials revoked where appropriate.
- Runbooks and owners updated.
- Remaining residual risks documented.

## 28. Illustrative 90-Day Roadmap

Durations only **illustrate structure**, not guaranteed timelines or suitability for every system.

| Phase | Main Objective | Deliverables | Exit Gate |
|---|---|---|---|
| Weeks 1–2 | Inventory, threat model, and baseline | Asset map, critical flows, IAM inventory, negative test seeds | Critical export/auth/tenant paths understood |
| Weeks 3–4 | Containment and quick wins | Revoke leaked keys, disable unused routes, secret redaction, rate limits | Confirmed in-scope bypasses mitigated |
| Weeks 5–6 | Identity and priority endpoint authz | Verified principals, resource guards, denial audits | BOLA/cross-tenant tests pass on priority APIs |
| Weeks 7–8 | Worker/DB/storage least privilege | Scoped identities, job source checks, tenant filters | IAM deny and forged-job tests pass |
| Weeks 9–10 | Migrate APIs/data by cohort | Routing adapters, expand-migrate-contract, compatibility tests | Canary healthy, zero privilege expansion, data reconciled |
| Week 11 | Recovery & fault tests | Policy/KMS outage tests, restore drill, rollback plan | Fail-secure, RTO/RPO, and recovery evidence |
| Weeks 12–13 | Consolidate and retire legacy | Disable old routes, revoke old secrets, updated runbooks | Zero unowned bypass paths/credentials remain |

### 28.1. Adapting to Real Findings

If an active critical exploit surfaces in Week 1, do not wait until Week 3—contain immediately. If tenant backfill reveals many unowned records, never meet a milestone by assigning arbitrary ownership. Scope and dates adapt to evidence; security floors never drop arbitrarily.

## 29. Case Study: Multi-Tenant Legacy Training Platform

### 29.1. Current State

An 8-year-old enterprise application:

- Users hold `admin`/`teacher`/`learner` roles.
- Backend uses one DB account with read/write across everything.
- Export API reads `report_id` from request and checks `is_admin`.
- Worker emails reports using long-lived signed URLs.
- Production CI/CD runs under personal user accounts.
- Token signing keys are shared across multiple environments.
- Full request bodies logged for debugging.
- Stored procedures use client-declared session `tenant_id`.
- Daily backups exist without restore drills.

A full rewrite would take far too long while cross-tenant and token-leak risks exist right now.

### 29.2. Iterative Risk-Reduction Plan

**Wave A — Block Urgent Risks**

- Stop logging raw `Authorization` headers and signed URLs; audit all sinks.
- Restrict export endpoints or add immediate resource authorization guards.
- Split signing keys by environment and schedule key rotation.
- Lock down private object storage ACLs and revoke overly long-lived links violating policy.
- Alert on anomalous exports and cross-tenant denials.

**Wave B — Shrink Privileges and Data**

- Report API derives principal and tenant from verified authentication context.
- Replace `is_admin` with `report.export` checks on actual reports.
- Workers verify committed job records and read only authorized data.
- Split database roles and constrain stored procedures.
- Separate view/export/share privileges; minimize output fields.
- Issue scoped, short-lived download grants with explicit data lifecycles.

**Wave C — Extract Vertical Slice**

- Build new Report Service behind a routing adapter.
- Maintain initial DB compatibility with tenant-bound access.
- Use outbox for export jobs with idempotent consumers.
- Canary selected tenants with positive and negative tests.
- Disable legacy export endpoints once traffic finishes shifting.
- Revoke unused shared DB/storage privileges.

**Wave D — Harden and Recover**

- Move CI/CD to dedicated identities and provenance-verified artifacts.
- Add restore drills with synthetic tenants.
- Inject policy/KMS timeout faults.
- Measure audit completeness and data consistency.
- Close legacy exceptions with owners and deadlines.

### 29.3. Case Study Test Matrix

| Test | Legacy Risk | Exit Criterion |
|---|---|---|
| U42/T9 exports T12 report | Missing object authorization | Zero files written, proper deny recorded |
| Learner spoofs `role=admin` in body | Trusting client input | Self-declared role grants zero privileges |
| Worker gets forged job from unknown producer | Confused deputy | Publish/consume blocked; no wrong data read |
| Worker accesses another tenant's bucket | Broad IAM | Storage denies per IAM/policy |
| Expired share link | Long-lived bearer token | Denied per TTL and revocation contract |
| Policy engine timeout | Fail-open temptation | Export deferred/denied; zero unauthorized jobs |
| KMS unavailable | Plaintext fallback | Zero plaintext output; explicit failure state |
| Queue duplicate | Retry double export | Single operation with idempotent side effects |
| Database failover | Stale ownership/ACL | Zero wrong-tenant exports; clean reconciliation |
| API rollback | Reopening legacy bypass | Security floor stays enforced |
| Backup restore | Missing tenant/key checks | Restored with accurate privileges and state |
| Old key post-rotation | Stale trust anchor | Verifier enforces approved grace window |

### 29.4. What Not to Do

Never deploy the new Report Service while leaving the legacy export endpoint public "just in case." Never reuse legacy keys indefinitely. Never migrate tenant data by defaulting `unknown owner = public`. Never give a service a "temporary" admin credential lacking an expiration date.

## 30. Architecture Decision Record per Change

~~~text
ADR ID: LEG-HARD-010
Title: Incremental hardening of legacy report export
Status: Proposed / Accepted / Superseded

Context:
  Legacy endpoint checks a coarse role and worker holds broad DB rights.
  Must preserve business workflows throughout migration.

Assets:
  Tenant reports, user identities, audit evidence, storage objects.

Security invariants:
  - No cross-tenant export.
  - No export without resource authorization.
  - No worker arbitrary resource read.
  - No plaintext/key fallback.
  - No silent audit loss.

Decision:
  1. Add verified principal + tenant-bound resource lookup.
  2. Introduce resource-level report.export check.
  3. Use committed job record with scoped worker authority.
  4. Move route by cohort behind controlled adapter.
  5. Disable old route and revoke broad credential.

Alternatives:
  Full rewrite now; gateway-only authz; shared admin role.
  State why alternatives do not satisfy risk/schedule constraints.

Dependencies:
  Policy owner, data ownership mapping, IAM, queue jobs,
  negative tests and recovery plan.

Rollout:
  Shadow observation if safe -> staging -> canary -> cohorts -> full.

Acceptance:
  Authorization test matrix passes, zero unauthorized exports,
  audit coverage, acceptable business SLI and data consistency.

Rollback:
  Re-route only while preserving resource authorization;
  security floor cannot be bypassed for convenience.

Residual risks:
  Stale permissions within approved window,
  downloaded report copies not recallable.

Owners:
  Reporting, Security, Platform, Data Owner.
Review triggers:
  New tenant sharing, new export fields, new identity model,
  policy/data migration or incident.
~~~

ADRs document **rationale and risks**, not replacing live API/config/test artifacts. They keep successors from re-enabling broad rights when a few requests error.

## 31. Risk Register and Blocker Controls

| ID | Finding | Hazard | Owner | Action | Release Gate |
|---|---|---|---|---|---|
| R1 | Cross-tenant report read | Multi-customer data exposure | API/Data | Resource authz + tenant filters | Block until negative tests PASS |
| R2 | Shared storage admin key | Huge blast radius | Platform | Scoped IAM + revoke old key | Zero admin rights for normal workers |
| R3 | Logs hold bearer secrets | Token leakage | Observability | Redact/rotate and audit sinks | Zero new secrets enter logs |
| R4 | Policy timeout => allow | Fail-open | Security/App | Fail secure, retry/defer | Fault tests PASS |
| R5 | Un-rollbackable schema migration | Integrity/availability | Data | Expand–migrate–contract, reconciliation | Tested backup/roll-forward plan |
| R6 | Duplicate export processing | Data leak/cost | Reporting | Idempotency + outbox | Duplicate delivery test PASS |
| R7 | Untested backup restores | Uncertain recoverability | SRE/Data | Isolated restore drill | Complete RTO/RPO/security evidence |
| R8 | Legacy route still public | Bypasses new policy | Platform/App | Route inventory + disable | Zero bypass paths remain |

### 31.1. Exception Governance

Exceptions may only be reviewed by authorized risk owners with explicit scope, deadline, justification, and temporary controls. Never mark a blocker like cross-tenant leakage "accepted" just because a sprint is ending without proper risk-acceptance governance.

## 32. Common Anti-Patterns

**"Wait for the full rewrite to harden."** Urgent vulnerabilities remain exposed for months.

**"Just patch dependencies."** Dependency updates do not fix authorization, IAM, or data sharing.

**"Just add gateway auth."** Legacy internal/worker/direct storage paths still bypass business policies.

**"Admin means the same everywhere."** Tenant admin differs from platform admin; resource checks still matter.

**"Shadow mode means we are protected."** Shadow only observes; it blocks no unauthorized actions.

**"Canary has zero 5xx, so it's safe."** Unauthorized access often returns 200; run negative probes.

**"Disable policy on dependency failure to keep uptime."** Fail-open breaks the security floor.

**"Use root credentials for fast migrations."** Creates broad, hard-to-audit rights; use JIT and scoping where feasible.

**"Rollback means reverting to the old build no matter what."** Old builds may contain patched critical flaws.

**"Make records without clear tenants public."** Turns unknowns into data leaks.

**"Queue says `authorized=true`, so the worker trusts it."** Workers must verify origin and true job scope.

**"Every API has unit tests."** Unit tests do not replace cross-tenant/IAM negative tests.

**"We have backups, so we can restore."** Without testing restore, keys, policies, and integrity, there is zero proof.

**"Encrypting data finishes the job."** Services with overly broad decryption rights can still abuse data.

**"Improve logging by recording full payloads."** Leaks secrets, student data, and signed URLs.

**"Adding more feature flags adds control."** Flags disabling auth or tenant filters become backdoors.

**"Done once the PR merges."** Hardening requires rollout, verification, revocation, and retiring legacy paths.

## 33. Incremental Hardening Planning Checklist

- [ ] Listed critical assets and security invariants.
- [ ] Mapped trust boundaries and data flows including admin, batch, queues, storage, and vendors.
- [ ] Inventoried service accounts, IAM, secrets, tokens, keys, and privileged routes.
- [ ] Prioritized findings by risk, exploitability, blast radius, and change risk.
- [ ] Contained urgent threats that cannot wait for migrations.
- [ ] Every backlog item defines owner, prerequisites, acceptance tests, rollout, and recovery.
- [ ] No client, worker, or admin retains rights broader than required duties.
- [ ] Principals verified; tenant/role never taken from client self-assertions.
- [ ] Authorization checked by action/resource/tenant on every protected path.
- [ ] Controlled roadmap rotates credentials and retires legacy trust anchors on time.
- [ ] Shared/exported data classified with bounded fields, recipients, and retention.
- [ ] Database migrations define data mappings, checkpoints, reconciliation, and unknown-owner handling.
- [ ] API/event compatibility and legacy retirement plans exist.
- [ ] Workers enforce job scopes, origin checks, idempotency, and narrow storage rights.
- [ ] All degraded modes fail secure with zero plaintext/key fallbacks.
- [ ] Every security flag and policy config has an owner, approval, and audit.
- [ ] Canaries measure both business correctness and negative security invariants.
- [ ] Rollbacks never restore vulnerabilities or revoked credentials.
- [ ] Irreversible changes carry tested roll-forward/recovery plans.
- [ ] CI/CD checks dependencies, artifacts, policies, and security regression tests.
- [ ] Monitoring tracks audits, deny rates, IAM denials, missing sources, and legacy traffic.
- [ ] Restore drills provide RTO/RPO, tenant integrity, and post-restore privilege evidence.
- [ ] Release blockers exist for cross-tenant access, auth bypasses, secret leaks, and fail-open.
- [ ] Risk register tracks owners, deadlines, and exception approval workflows.
- [ ] Re-review triggers exist when adding tenant sharing, vendors, or identity changes.
- [ ] Definition of Done requires deleting legacy paths and revoking excess rights where appropriate.

## 34. Practical Exercise

**Context:** A legacy application manages courses, progress, and reports across three tenants: T9, T12, and T15. Admin APIs use `role=admin` for exports, the database account holds `read_all`, tokens are signed with an old key, and queued jobs contain `tenant_id` and `authorized=true`. The UI still uses an old report-download route bypassing the new gateway. Several DB tables lack `tenant_id`, and backups have never been restore-tested.

Business constraints:

- Cannot take the whole platform offline during hardening.
- Must preserve legitimate learner and instructor workflows.
- Must never expose other tenants' data.
- Can deploy via cohorts or feature flags.
- QA and SRE teams are available to support testing.

### 34.1. Questions

1. Identify at least eight security findings grouped by confidentiality, integrity, availability, and accountability.
2. Choose three mandatory invariants to uphold during refactoring.
3. Prioritize backlog items by risk and explain why.
4. Propose quick wins ahead of database migrations.
5. Diagram trust boundaries of the export flow and bypass paths.
6. How do you inventory `read_all` usage without exposing production secrets?
7. Design verified principal/tenant resolution to replace user-controlled role/tenant.
8. Plan separating the export API with compatibility and retirement of the legacy route.
9. Design handling for legacy records lacking tenant attribution.
10. Propose narrowing `export-worker` privileges and verifying job provenance.
11. Define policy when a user's role is revoked while a job sits queued.
12. How do you rotate signing keys while handling legacy clients safely?
13. Design four negative security tests and two failure tests.
14. Which rollbacks are forbidden because they reopen vulnerabilities?
15. Propose SLOs/metrics, rollout steps, and release gates.
16. Draft a risk register with owners, deadlines, and evidence.
17. Without verified tenant backfill evidence, should rollout continue or halt the affected scope?
18. Propose a three- or four-wave roadmap without fabricating real project calendar dates.

### 34.2. Reference Guidance

- Prioritize blocking cross-tenant exports, removing trust in self-asserted tenant/role, and stopping secret leaks.
- Place temporary guards on the legacy route, then build durable resource-scoped policies.
- Use evidence-backed data mapping; quarantine unknown-owner records rather than making them public.
- Separate service identities, tighten storage/DB IAM, and test using live worker privileges.
- Add outbox/idempotent consumers where queues face dual-write and duplicate risks.
- Ensure all rollbacks hold the security floor; old routes must never become backdoors.
- Test policy/KMS timeouts, queue duplicates, and backup restores using synthetic data.
- Measure unauthorized outcomes, valid behaviors, audit coverage, and data integrity.
- Halt rollout for scopes lacking clear ownership until verified with a remediation plan.

## 35. Key Takeaways

Planning incremental hardening in legacy refactoring means **turning security risk into an ordered, evidenced, recoverable sequence of small changes**. You do not need to wait for a flawless full rewrite to shrink privileges, protect credentials, block cross-tenant access, or remove secrets from logs.

Start with assets, invariants, and trust boundaries. Prioritize real risks, isolate urgent exposures, add negative tests, and roll out least privilege and secure defaults. During refactoring, use explicit contracts, expand–migrate–contract, cohort rollouts, outcome monitoring, and legacy path retirement. After each step, prove the system is **harder to exploit or has a smaller blast radius**, not merely that "the code looks cleaner."

Above all, **rollback is a security decision**: never restore a known vulnerability just to chase availability. Ask while planning: **"Which risk does this step reduce, what evidence confirms it, where could it introduce new risk, and on failure how do we recover without dropping below our security floor?"** That is the foundation of a practical, continuous, and verifiable hardening program.
