# Performing a Security Requirement Review

## 1. Practice Exercise Objectives

A security requirement review evaluates security requirements before they become formal inputs to design, implementation, and testing. Reviewers determine whether requirements address the right risks, express behaviors clearly, are feasible, and have acceptance evidence.

A requirement set filled with words like "secure", "encrypted", and "authorized" can still miss cross-tenant access, log leakage, or check-skipping behavior when dependencies fail. Reviews add value when such gaps turn into evidenced findings, concrete requirement edits, and owned decisions.

After this integrated practice exercise, you should be able to:

- Prepare review input packages and scope, including security goals, threat models, data flows, and business criteria.
- Distinguish spec-quality defects, missing risk controls, unclear architectural decisions, and lacking execution evidence.
- Detect vague, under-conditioned, conflicting, unverifiable, or overly implementation-bound requirements.
- Write actionable comments and rewrite requirements into measurable specifications.
- Trace from risks to requirements, enforcement locations, test cases, and review decisions.
- Handle exceptions, risk acceptance, and reopening reviews upon changes in the development lifecycle.

This exercise uses a self-contained hypothetical scenario. Thresholds and product choices are assumptions to practice reviewing, not universal standards for every application.

## 2. Distinguishing Review Types and Their Outcomes

| Activity | Primary question | Typical evidence |
| --- | --- | --- |
| Security requirement review | What must the system protect, under which conditions, and how is it verified? | Specs, threat models, acceptance criteria, traceability |
| Design review | Can the proposed architecture fulfill those requirements? | Data flows, trust boundaries, protocols, architectural decisions |
| Source-code review | Does the code implement the design/requirements accurately and safely? | Diffs, code, configs, flow analysis |
| Security testing | How does the running system respond to defined cases? | Requests/responses, test results, trails, and data states |
| Release decision | Have release conditions passed or been accepted under proper authority? | Review results, testing, operations, exceptions, and residual risk |

A requirement can be approved for content before code exists. That states only that the requirement is clear enough to proceed, not that the product satisfies it. Conversely, one lucky passing test cannot fix a spec leaving critical behavior ambiguous.

Review outputs comprise the reviewed requirement version, findings register, per-item decisions, owners, due dates, and verification conditions for subsequent steps. Never apply a single blanket "approved" stamp across all assurance levels.

## 3. Scenario: Customer Support Data Export Feature

A customer support platform serves multiple enterprises. Each enterprise is a tenant. Users can view tickets within granted groups. The product team wants to add data exports so authorized analysts can download a data bundle.

Planned endpoints:

```http
POST /v1/exports
GET /v1/exports/{export_id}
GET /v1/exports/{export_id}/download
```

Export jobs run asynchronously. Workers read tickets, create artifacts in object storage, and update job status. Clients check status then download artifacts. Artifacts contain sensitive data, not links safely exposed merely because they are hard to guess.

### 3.1. Confirmed Business Decisions

- Only authenticated, active principals holding `ticket:export` permission may create jobs.
- Tenant comes from the verified authentication context. Client filters must not expand the caller's tenant or group scope.
- Each job belongs to one tenant and one creator. In this version, only the creator still holding sufficient permissions may view status or download results; there is no default admin download-on-behalf right.
- Row scope is the intersection of business filters and tickets the caller is permitted to export. Sensitive fields such as requester email are included only with additional `ticket:export_sensitive` permission.
- Download format in this version is JSON Lines: each line is a properly serialized JSON object. Never automatically add HTML, CSV, or spreadsheet formats.
- Artifacts remain usable for at most 24 hours from `ready_at`, not extended on re-downloads. The service must delete artifacts from active storage and serving replicas within 1 hour after expiration.
- All requests and long-lived download streams must reflect permission revocation within at most 60 seconds via the specified mechanism; no promise to reclaim bytes already downloaded earlier.
- Each artifact is capped at 100,000 lines and 100 MiB of uncompressed JSONL data. Never silently truncate results and report job success.

These decisions are scenario inputs. If learners wish to change them, record proposals and impacts for product owners to decide—never quietly alter assumptions just to make a requirement easier to satisfy.

### 3.2. Data and Trust Boundaries

| Component | Sensitive data or decisions | Boundary to review |
| --- | --- | --- |
| Client | Filters, job ID, retry requests | Client never proves tenant or permissions itself |
| API | Identity, permissions, job metadata | Authentication differs from object-level permissions |
| Worker | Row/field scope, job status | Queue messages do not replace permission and contract checks |
| Object storage | Multi-ticket artifacts, potentially containing personal data | Knowing an object key does not mean having read permission |
| Download gateway | Current permissions, TTL, artifact scope | Access must pass controls, including retries/range requests |
| Logs/audit | Who exported/downloaded what, errors, decision history | Never put raw export contents or tokens into logs |
| Backup/recovery | Jobs, old permissions, historical artifacts | Restore must not revive expired permissions or artifacts |

### 3.3. Summary Threat Model

| ID | Threat behavior or defect | Consequence |
| --- | --- | --- |
| R-01 | Swapping `tenant_id`, filters, or job ID to point to another tenant | Exporting or reading out-of-tenant data |
| R-02 | User sees group A only yet worker exports whole tenant | Scope escalation during background processing |
| R-03 | Downloading artifact after creator loses permissions or ticket moves groups | Old permissions continue serving data |
| R-04 | Download link is a long-lived bearer token, public bucket, or fallback | Unauthorized users can download |
| R-05 | Logging full payloads, headers, or artifacts | Data leakage via observability systems |
| R-06 | Huge exports or submitting many jobs | Exhausting CPU, storage, queues, and impacting other tenants |
| R-07 | Retries or crashes create duplicate jobs/artifacts and inconsistent states | Duplicate jobs, partial files published |
| R-08 | Backup/restore restores revoked credentials, permissions, and expired artifacts | Stale data served against policy |
| R-09 | Losing authorization service causes system to skip checks for availability | Over-privileged access during outages |
| R-10 | Policies, workers, and tests use different scope versions | Inconsistent controls; obsolete evidence |

## 4. Initial Requirements Package for Learners to Review

This is draft `EXPORT-DRAFT-0.1`, intentionally containing omissions and contradictions. It is exercise material, not a recommended specification.

| Draft ID | Initial text |
| --- | --- |
| D-01 | Export functionality must be secure and follow best practices. |
| D-02 | Logged-in users may export data by filters; requests can send `tenant_id` so the worker knows the enterprise. |
| D-03 | The worker uses a service account with permission to read all tickets for fast processing. |
| D-04 | Anyone knowing a job ID may view status; IDs are UUIDs so they are hard to guess. |
| D-05 | Download links are signed and valid for 7 days; if the authz service fails, direct storage links can be used. |
| D-06 | Artifacts are encrypted and auto-delete after an appropriate duration. |
| D-07 | Log all requests, responses, and headers to investigate errors. |
| D-08 | Jobs must run fast, auto-retry, and not impact the system. |
| D-09 | Daily nightly backups; on restore, just verify files still open. |
| D-10 | QA confirms export succeeds prior to release. |

Do not fix merely by inserting words like "server-side", "zero trust", or "strong encryption". Identify the missing concrete conditions, resulting risks, and edits making requirements enforceable and verifiable.

For example, "worker has permission to read all tickets" may describe infrastructure rights in a design, yet must never become the requester's business permissions. Reviewers must ask which data path preserves user scope, where it is verified, and how permission errors behave.

## 5. Preparation and Review Method

### 5.1. Lock Scope and Baseline

The coordinator documents features, endpoints, data types, roles, environments, requirement versions, and assumptions. The review package needs threat models, data flow diagrams, permission matrices, artifact lifecycles, logging/recovery targets, and open decisions.

If an input is missing, record its impact. Missing the entire permission model may block completeness verdicts; lacking a pretty presentation diagram does not necessarily block review if flows and boundaries are textually clear. Proceed on grounded sections and flag scope that cannot yet be concluded.

Distinguish three statement types:

- **Confirmed fact:** product allows only creators to download artifacts.
- **Assumption to verify:** gateway can stop streams when permissions change.
- **Open decision:** which component manages data-scope versions.

Never turn an assumption into a guarantee merely by rewriting it in assertive prose.

### 5.2. Two-Directional Review

**Top-down from risks:** for each risk, locate requirements preventing/bounding it, enforcement points, and test methods. This direction catches coverage gaps.

**Bottom-up from requirements:** for each requirement, locate the business goal/risk it serves, applicability conditions, behaviors, locations, and evidence. This direction catches redundant, vague, conflicting, or infeasible clauses.

Both directions belong together. Well-written clauses can still omit permissions on the download endpoint; a complete risk list still falls short if requirements merely say "must be secure".

### 5.3. Criteria for Evaluating a Requirement

| Criterion | Review question | Example defect |
| --- | --- | --- |
| Necessary and in scope | Which asset/risk does it protect? | Mandating extra tech without tying to goals |
| Clear actor | Who must enforce: API, worker, gateway, or storage? | Writing only "check permissions" |
| Clear conditions | Applies to which actions, roles, and states? | Covering job creation only, omitting download/retries |
| Unambiguous with thresholds | Do two teams interpret the exact same behavior? | "Delete soon", "run fast", "complete logs" |
| Sufficient failure behavior | What if checks fail or dependencies break? | On lost permissions, serve direct link |
| Consistent | Any conflicts with other requirements or business rules? | 7-day TTL yet 24-hour retention policy |
| Feasible | Can mechanisms, capacity, and dependencies satisfy it? | Instant revocation on uncontrolled links |
| Verifiable | Are there data, actions, and PASS/FAIL expectations? | "QA tests export succeeds" |
| Traceable and change-managed | Are there IDs, sources, owners, and versions? | Unknown which test cases are affected by permission edits |

An overly long requirement should split into independently verifiable clauses. Conversely, splitting too finely while losing relationships between clauses can lose key invariants, e.g., "tenant from server" must pair with "all queries and artifacts preserve that tenant".

## 6. Writing Actionable Review Findings

### 6.1. Structure of a Finding

A good comment pinpoints location, cites baseline grounds, explains consequences, proposes changes, and states how fixes are verified. Avoid comments like "needs more security" or naming only a technology.

Full example:

```text
Finding: F-03
Source: EXPORT-DRAFT-0.1 / D-04
Type: Missing object-level authorization requirement
Observation: D-04 lets anyone knowing a job ID view status,
             without requiring tenant and creator match against current principal.
Risk: Users obtaining another job's ID can view metadata or pivot to artifacts.
Basis: Business decisions allow only creators still holding permissions to view/download;
       unpredictable IDs are not authorization proof.
Recommendation: Specify tenant + owner checks on both status and download endpoints;
                unify public errors for non-existent and unauthorized IDs.
Owner: API Team
Spec-fix verification: Has requirement ID, enforcement point, error behavior, and cross-owner/tenant cases.
Implementation evidence needed later: Request/response and checks proving zero artifact bytes served.
```

This finding identifies a gap in requirements. It does not assert an exploitable vulnerability in running code because the scenario provides no implementation evidence.

### 6.2. Impact, Confidence, and Priority

Never use a single "High" label in place of reasoning. Separate:

- **Risk impact:** consequences if the system implements the flawed/missing spec accurately, considering affected data and blast radius.
- **Confidence:** clear contradiction directly seen in requirements versus a design assumption needing verification.
- **Remediation priority/gate:** must resolve before locking requirements, before design, or before release.

For example, D-05 allowing direct fallback when authorization fails directly contradicts the permission model. Spec-defect confidence is high. Actual exploitability still depends on how links/storage are built. A responsible assessment states both.

Editorial typos can be low priority if meaning stays intact. Missing all tenant-scope bounds blocks the feature's requirement baseline. When classifying, explain conditions and impacts rather than counting missing words.

### 6.3. Sample Findings Register

| ID | Source | Finding and basis | Risk/defect type | Resolution condition |
| --- | --- | --- | --- | --- |
| F-01 | D-01, D-10 | "Secure" and "QA confirms success" lack PASS/FAIL conditions | Lacks acceptability; R-10 coverage unproven | Write IDed requirements, traceability, and negative/boundary cases |
| F-02 | D-02, D-03 | Client-sent tenant and unrestricted worker account lack contract keeping requester scope | High impact: R-01, R-02 | Tenant from trusted context; verify rows/fields at API and worker |
| F-03 | D-04 | UUID used as excuse to skip job permissions | High impact: R-01, R-04 | Check tenant/owner on status and download; unify errors |
| F-04 | D-05 | 7-day TTL conflicts with 24 hours; direct links fail revocation and fallback skips checks | High impact: R-03, R-04, R-09 | Lock controlled download path, TTL, and 60s revocation limit |
| F-05 | D-06 | Missing encryption locations, key permissions, TTL anchors, delete deadlines, backup scope | R-04, R-08; insufficient lifecycle spec | Separate crypto/permissions/lifecycle; define active storage and backups |
| F-06 | D-07 | Logging all headers/bodies leaks tokens and export data | High impact: R-05 | Allowlist metadata; test absence of sensitive data |
| F-07 | D-08 | Missing quotas, deadlines, retry state, and complete-artifact criteria | R-06, R-07 | Add thresholds, atomic arbitration, and crash/retry tests |
| F-08 | D-09 | Opening files does not prove current permissions/TTL post-restore | High impact: R-08 | Isolate restored outputs, current decision sources, anti-revival tests |

Each row in a real register needs owner, open date, due date, status, fixed version, and evidence links. Summary tables do not replace detailed records for complex findings like F-04 or F-08.

## 7. Rewriting Requirements into Verifiable Specifications

Set `EXPORT-SEC-1.0-PROPOSED` below shows revised wording for review discussion. PROPOSED reminds everyone that clear wording does not mean unanimous sign-off or proven implementation mechanisms yet.

### SEC-01 — Authentication and Permission Lifecycle

The API, worker, and gateway must bind every operation to principal/tenant from verified identity sources. Principals losing active status or export permissions must not continue receiving access past 60 seconds from when revocation takes effect at the authoritative source.

The 60-second window includes propagation, caches, check intervals, and timeouts. For active download streams, the target is for the gateway to stop emitting new bytes within this limit; already-sent bytes cannot be reclaimed.

**Acceptance:** revoke account/permissions during job creation, prior to download, and mid-stream; measure from source decision timestamp to last granted access/emitted byte. Do not test browser logout alone.

### SEC-02 — Tenant, Row, and Field Scope

The API must reject client-added properties controlling tenant/owner. Tenant and creator are assigned from authentication context. The worker must apply the intersection of valid filters and the principal's granted scope; service-account infra rights do not expand business permissions.

Export only `ticket_id`, `title`, `status`, and `created_at` in the base version. `requester_email` is exported only with `ticket:export_sensitive`. Never serialize whole entities and rely on the UI to hide fields.

Filters accept only schema-published fields and operators; disallow arbitrary SQL, column names, or expressions. Values must pass through parameterized queries and matching type/domain checks.

**Acceptance:** inject tenant/owner, select unauthorized groups, mix authorized and unauthorized groups in filters, and export lacking sensitive-field rights. Inspect artifact contents, not just HTTP success.

### SEC-03 — Permissions on Jobs and Artifact References

Every status view or download must check job tenant and owner against current principal, plus verify relevant permissions remain valid. UUIDs or object keys never serve as authorization factors.

Non-existent IDs and out-of-scope IDs both return `404 EXPORT_NOT_FOUND` with a uniform public structure. Never return tenant names, owners, filters, or true statuses of unauthorized jobs.

**Acceptance:** use job IDs of another principal in the same tenant, another tenant's IDs, and non-existent IDs across both endpoints. Zero redirects or out-of-scope artifact bytes allowed.

### SEC-04 — Artifacts Valid Only Within Currently Granted Scope

All downloads, including retries/range requests, must pass through the gateway checking principal, tenant, owner, TTL, and data-scope validity. Never issue direct download paths capable of bypassing those checks.

The proposed design uses a monotonically increasing `export_scope_revision` per tenant whenever permissions, group memberships, visibility scope, or relevant field classifications change. Jobs record the revision of the permission/data snapshot used. Before granting download, the gateway compares against current revision; mismatches reject the artifact and require regeneration rather than filtering an already-built file.

Design must specify incrementing revisions alongside permission/scope changes, consistent reads, caches, mid-stream checks, and revision-source failures. Any mechanism failing SEC-01's 60-second total fails requirements despite having a revision column in the database.

**Acceptance:** change user groups, move tickets across groups, revoke sensitive-field permissions, and change policies mid-worker-run or mid-stream. Old artifacts must not serve data past the finalized window.

Per-tenant revisions may invalidate unaffected artifacts too. This trades simplicity for assurance; product owners must accept regeneration costs. Finer-grained mechanisms require proof of equivalence—never skip checks due to high cost.

### SEC-05 — Output Contract and Data Minimization

Artifacts must be JSONL with SEC-02-permitted fields. Each line is produced by a proper serializer rather than string concatenation; newlines inside values are escaped per JSON rules so forged records cannot appear.

The download layer serves as an attachment with server-generated filenames, never embedding user content into HTML or paths. Never use ticket titles as filesystem paths/object keys. New formats require separate review of how consuming apps interpret data.

**Acceptance:** data containing quotes, newlines, Unicode, and markup-like strings parses cleanly into the exact expected record count; zero out-of-allowlist columns or cross-tenant contents appear.

### SEC-06 — TTL and Copy Lifecycle

`expires_at = ready_at + 24 hours` using server UTC time; at `now >= expires_at` the gateway denies downloads without waiting for storage cleanup jobs. Retries/multiple downloads do not extend the same artifact.

Within 1 hour of `expires_at`, delete service-managed objects and active versions/replicas. Serving caches must not keep serving expired artifacts. Backups in this scenario are kept at most 30 days under separate policy, encrypted, access-restricted, and governed by rules preventing old artifacts from returning to service.

**Acceptance:** test before, at, and after TTL boundary via controllable clocks; halt cleanup jobs to prove the gateway still blocks; post cleanup deadline, inspect in-scope versions/replicas. Never equate a delete API call with instant physical disk erasure.

### SEC-07 — Protecting Storage, Keys, and Transport

Artifacts must be encrypted in transit/at rest and read solely by purpose-scoped gateway/worker roles. Buckets are non-public. Clients, regular principals, and unrelated ops roles must never read artifacts or decryption keys directly.

Designs must specify keys/versions, decryption rights, rotation, retention, and recovery access paths. Never place secrets in application URLs, job metadata, logs, or public manifests.

**Acceptance:** attempt storage access with unauthorized identities, public misconfigurations, wrong decryption rights, and during rotation; verify permitted copies remain readable while unauthorized principals read nothing.

### SEC-08 — Errors and Audit Without Data Leakage

Error responses contain no raw queries, stack traces, tokens, sensitive filters, or ticket values. Audit records event code, internal principal/tenant, job ID, policy version, decision outcome, and error code; never log artifacts, auth headers, or secret-bearing URLs.

Operational logs use fixed metadata with length limits; never use arbitrary inputs as metric labels. The exercise locks export audit retention at 90 days, reader-restricted with audited reads; this is an internal scenario decision.

**Acceptance:** place synthetic sensitive data in headers/bodies/tickets and trigger errors; inspect responses, logs, audit, and metrics. CR/LF strings forge no log records; data appears nowhere outside allowed lists.

### SEC-09 — Resource Limits and Complete Results

Each tenant allows at most 2 running jobs and 20 queued jobs; threshold arbitration applies cluster-wide rather than scaling with replica count. Exhausted capacity returns `429 EXPORT_CAPACITY_EXCEEDED`.

Queued jobs wait at most 15 minutes from acceptance; running jobs execute at most 5 minutes from worker lease acquisition. Timeouts transition to failure with dedicated codes. Artifacts cap at 100,000 lines and `100 * 1024 * 1024` uncompressed JSONL bytes, counting line delimiters.

Hitting a threshold must halt without publishing partial artifacts or falsely reporting success on truncated data. Failed temporary objects delete within 1 hour of job termination/failure.

**Acceptance:** test exact boundaries and +1 unit for lines/bytes, contention across multiple workers/instances, stale queued jobs, and hung executions. Reconcile actual job counts and downloadable artifacts.

### SEC-10 — Retries, Idempotency, and Atomic Artifact Publication

Job creation requires an idempotency key per defined contract. Keys scope to tenant–principal–endpoint and retain for 24 hours from committed creation. Same key/normalized data returns same job; different data returns `409 IDEMPOTENCY_CONFLICT`. Current permissions are still checked when returning old results.

Workers use ownership/leases to prevent multiple runs publishing one result concurrently. Transition to `READY` only after complete object, valid manifest, and accepted scope snapshot. Failed/crashed jobs leave no downloadable artifacts merely because temp objects existed.

**Acceptance:** send concurrent identical-key requests, change payload with same key, crash before/after object write and before/after state commit. Retries create neither duplicate jobs nor incomplete published results.

Detailed API contracts must lock key format, filter normalization, missing-key errors, and in-progress reservation handling. If open, log concrete actions instead of assuming frameworks solve them.

### SEC-11 — Dependency Failures Must Not Bypass Authorization

When unable to verify identity, current permissions, scope revision, or required decryption capability, the system must not serve artifacts or public links to preserve availability.

If verified the caller lacks permission, return contracted permission errors. If unverifiable due to dependency outages, return availability errors like `503 AUTHORIZATION_UNAVAILABLE` or halt streams per published contract; never misclassify dependency outages as bad input.

**Acceptance:** sever dependencies pre-download and mid-stream; trigger timeouts/error responses/stale cached decisions. Zero redirects to storage; zero new bytes emitted past the allowed revocation window.

### SEC-12 — Restore Does Not Revive Permissions or Artifacts

Post-restore, old jobs/artifacts must stay quarantined and undownloadable until current identity/revocation decisions and lifecycle policies apply. Backup-sourced revisions do not automatically count as latest permission states.

In this exercise's approach, restored artifacts are not re-served; public status for valid owners is `410 EXPORT_REGENERATION_REQUIRED`. Users needing re-exports must create new jobs under current rights. Never alter `ready_at` to extend old artifacts.

**Acceptance:** restore a point predating expiration/revocation while keeping current decision sources newer; old artifacts stay undownloadable without leaking job existence to unauthorized callers. Also test unreachable current sources: affected scope stays blocked.

### SEC-13 — Versioning, Observability, and Evidence

Requirements, filter schemas, permission policies, APIs, workers, and test suites must trace to baseline versions. Monitor failed jobs by code, quotas, overdue artifact cleanup, permission/dependency errors, and revocation lag.

Changes to roles, export fields, download paths, caches, storage, TTLs, restore methods, or worker scope trigger impact analysis and re-running related cases before release verdicts.

**Acceptance:** records identify deployed versions and executed runs; simulate a permission change to observe matching alerts/metrics. Never treat old-version test reports as evidence for altered behaviors.
