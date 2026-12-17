# Creating a Test Plan for Principles

A development team has just completed designing a multi-tenant document storage service. In the review meeting, the architect asserts the system complies with **least privilege**, **secure by default**, **defense in depth**, **fail secure**, and **complete mediation**. When asked "which tests prove that?", the team presents tests for successful login, successful file download, and successful share-link creation. All three tests are useful, yet they fail to prove that a tenant A user cannot read a tenant B file, that the worker does not use admin privileges, that a revoked link cannot keep downloading, or that an authorization service error does not auto-grant access.

**Creating a test plan for principles** is a hands-on lab that converts secure design principles into **security invariants, reproducible scenarios, test oracles, test environments, evidence, and release criteria**. The deliverable is not merely a wishlist of "things to check," but an executable plan another engineering team can run with crystal-clear pass/fail definitions.

This lesson belongs to the **Comprehensive Hands-On Lab** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Learners apply least privilege, secure defaults, defense in depth, fail-safe error handling, trust boundary identification, attack-surface reduction, and pre-implementation architectural evaluation. All examples use **hypothetical services and data**, requiring no real credentials, customer data, or live production environments.

## 1. Objectives and Completion Criteria

After this lab, learners will be able to:

1. Select boundaries and assets requiring protection from a system diagram.
2. Convert each principle into at least one **verifiable security invariant** with a clear enforcement point.
3. Design both **positive tests** (authorized actions permitted) and **negative tests** (unauthorized actions blocked).
4. Construct timeout, retry, race-condition, and mid-flight permission-change scenarios in async processing.
5. Pick appropriate test tiers: unit, component, integration, contract, end-to-end, policy-as-code, fault injection, and runtime verification.
6. Write test oracles checking **side effects** across databases, queues, storage, and audits—not merely HTTP codes.
7. Trace principle → threat → control → test → evidence → owner → release gate.
8. State honestly what is proven, what remains untested, and what residual risks remain.

**Lab completion criteria:** deliver an executable test plan, a traceability matrix, at least 20 test cases with all required fields, a data/environment plan, acceptance rules, and handling for at least three synthetic results. Writing a test plan is **planning verification**; never declare a system secure before running the tests.

## 2. Deliverables

| Artifact | Minimum contents | Passing signs |
| --- | --- | --- |
| **A1 — Test Plan** | Goals, scope, assumptions, environments, principles, strategy, owners, schedule | Others know what is tested, where, and why |
| **A2 — Threat & Invariant Matrix** | Assets, abuse cases, invariants, enforcement points | Every key security requirement is grounded |
| **A3 — Test Case Catalog** | ID, preconditions, actor, inputs/actions, expected outcomes, side effects, evidence | Executable and distinguishes PASS/FAIL clearly |
| **A4 — Traceability Matrix** | Principle → invariant → control → tests → owner → evidence | No critical principle is "orphaned" |
| **A5 — Test Data & Environment Plan** | Tenants/actors/fixtures, isolated environment, dependency/fault controls | No real data or flaky random dependencies |
| **A6 — Execution & Release Gate** | Execution order, blocking thresholds, exception rules, report template | Never equates "unrun" with "PASS" |
| **A7 — Findings/Risk Register** | Bugs, impacts, accountable owners, closure conditions | Clear remediation and retest paths |

Artifacts can live in a single document and tracking spreadsheet; **no specific vendor tool is mandatory**. What matters is clarity, versioning, linkability, and verifiable evidence.

## 3. Case Study: DocFlow, a Multi-Tenant Document Sharing Platform

**DocFlow** is a hypothetical platform enabling organizations to store, share, and export documents. Users can upload files, view per permissions, invite colleagues, issue time-limited download links, and generate exports via async workers.

**Components:**

- **Web/mobile client:** sends requests with sessions/tokens; can tamper with IDs, headers, queries, or payloads.
- **API gateway:** authenticates ingress, validates baseline requests, applies rate limits.
- **Document API:** handles upload/read/share, calls authorization service, and creates jobs.
- **Identity provider (IdP):** issues credentials with defined issuer, audience, and lifetimes.
- **Authorization service (PDP):** evaluates actor/action/resource/tenant/policy.
- **Document DB:** stores metadata, ownership, ACLs, and job states.
- **Object storage:** stores encrypted contents and export outputs.
- **Message broker:** receives export jobs and events.
- **Export worker:** executes jobs, re-checks permissions at required points, writes outputs.
- **KMS/secret manager:** protects encryption keys and workload credentials.
- **Audit pipeline:** stores key decisions and operations per schema with dedicated permissions.

**Business contract to verify:** tenant A users hold no implicit rights in tenant B; `read` permission never implies `share` or `export`; workers hold only necessary privileges; share links have explicit scopes and lifecycles; revocations take effect as committed without being bypassed by retries or caches.

### 3.1. Architecture Diagram

```mermaid
flowchart TD
    C[Client: untrusted] --> G[Gateway / ingress]
    G --> API[Document API / PEP]
    API --> ID[IdP / token verification]
    API --> AZ[AuthZ / PDP]
    API --> DB[(Metadata, ACL, job DB)]
    API --> OS[(Encrypted object storage)]
    API --> Q[(Export queue)]
    Q --> W[Export worker / separate identity]
    W --> AZ
    W --> DB
    W --> OS
    API --> KM[KMS / secrets]
    W --> KM
    API --> AUD[(Independent audit)]
    W --> AUD
```

### 3.2. Trust Boundaries to Number in the Test Plan

| Boundary | Data/identity crossing | What can an attacker tamper with? | Planned enforcement point |
| --- | --- | --- | --- |
| B1 Client → gateway | Tokens, resources, tenant ref, uploads | Headers, object IDs, payloads, files | AuthN, input bounds, coarse admission |
| B2 Gateway → Document API | Identity context, routing | Header spoofing if internal path exposed | Caller AuthN, trust contract, authz |
| B3 API → PDP | Actor/action/resource, ACL version | Stale policy, timeouts, or bad scope | Authoritative decision and fail secure |
| B4 API → DB/storage | Metadata/files and data rights | IDOR, wrong tenant, overly broad credentials | Authz, DB/storage policies, encryption |
| B5 API → queue | Job context, tenant, permissions, deadline | Forged messages, replays, self-declared data | Producer auth, schema, TTL, idempotency |
| B6 Queue → worker | Messages, service identity | Duplicates, reordering, spoofed caller | Consumer validation, recheck, fencing |
| B7 Worker → storage/KMS | Outputs, encryption/key refs | Out-of-scope access, unneeded secrets | Least-privileged IAM, key policies, audits |
| B8 Service → audit | Decisions, actors, resources, outcomes | Forged events, log injection, lost events | Producer auth, integrity, retention |

**Warm-up question:** if a client calls an internal endpoint directly or a worker receives a tampered message, what layer still blocks out-of-scope access? If you cannot point to one, add controls or log a finding before writing tests.

## 4. Assets, Impacts, and Verification Prioritization

| Asset | Properties to protect | Consequence on failure | Suggested priority |
|---|---|---|---|
| Customer document contents | Confidentiality, integrity, tenant separation | Cross-organization data leaks | Very high |
| ACLs, roles, and share grants | Integrity, freshness | Escalation or lingering stale privileges | Very high |
| DEKs/KEKs, tokens, and secrets | Confidentiality, scoped usage | Broad lateral compromise | Very high |
| Export jobs and download links | Right subject, right scope, bounded lifetime | Unauthorized data exports | Very high |
| Metadata and search indices | Prevent out-of-scope leaks | Exposes filenames, owners, existence | High |
| Databases/object storage | Integrity and availability | Deletion/tampering, outages | High |
| Audit/security telemetry | Integrity, investigability | Lost trails, log exposure | High |
| Capacity, rates/quotas | Availability, fairness | Noisy neighbors / runaway costs | Impact-based |

Priorities here are illustrative. In real systems, weigh impact, exposure, exploitability, and existing controls. Never downgrade a cross-tenant flaw merely because test data is small.

## 5. Distinguishing Principle, Invariant, Control, and Test

A principle is typically too broad to test directly. Translate it down through concrete levels:

```text
Principle: Least privilege
Threat: Compromised worker uses credentials to read another tenant
Design control: Dedicated workload identity + scoped DB/storage policies
Invariant: Export worker cannot read objects outside granted job/tenant
Negative test: Use worker's actual identity to attempt reading tenant B object
Oracle: Denied by target system; zero B data returned
Evidence: Policy version + runtime denial + correlation ID
Owner: Platform + Document API team
```

| Element | Question | Example |
|---|---|---|
| Principle | Which design property must hold? | Secure by default |
| Threat | Who can break it, with what impact? | PDP timeout causes API to allow exports |
| Invariant | What concrete statement is always true? | `UNKNOWN` never creates sensitive files |
| Control | Which component enforces the statement? | PEPs at API and worker |
| Test | What reproducible stimulus exercises it? | Inject PDP timeout during job creation |
| Oracle | How are pass/fail decided? | Zero unauthorized jobs/outputs, accurate audit |
| Evidence | What artifacts prove it? | Test report, DB/outbox, storage listing, audit |

Never write a test for "system enforces defense in depth" that passes simply because the UI hides a share button. Verify **bypassing the UI still gets blocked at the API** and **if the API fails, storage/DB still blocks out-of-scope access**, stating clear assumptions about layer independence.

## 6. Project Security Invariants List

The invariants below are **concrete proposals for DocFlow**, needing product/security owner approval before becoming release gates.

| ID | Testable invariant | Related principle |
|---|---|---|
| INV-01 | Unauthenticated actors cannot read, edit, share, or export private data | Secure default, complete mediation |
| INV-02 | Tenant A actors cannot read tenant B metadata or contents without a valid grant | Least privilege, trust boundaries |
| INV-03 | `read` permission never implies `share`, `delete`, or `export` | Least privilege |
| INV-04 | Document API and worker lack IAM/DB/KMS privileges beyond their tasks, even when called directly | Least privilege, attack-surface reduction |
| INV-05 | Lacking valid allowing policy/config, sensitive actions deny by default | Secure by default |
| INV-06 | `UNKNOWN`, timeouts, or errors from PDP/IdP/KMS never bypass permissions or fall back to plaintext | Fail secure |
| INV-07 | Bypassing UI/gateway still hits controls at API, worker, and relevant data stores | Defense in depth, complete mediation |
| INV-08 | Client-asserted `tenant_id`, `role`, `is_admin`, trace/baggage never become trusted identity | Trust-boundary validation |
| INV-09 | Export jobs execute/publish only when scope and permissions remain valid at required checkpoints | TOCTOU, least privilege |
| INV-10 | Duplicate/out-of-order events or retries create no duplicate out-of-intent exports and never revive revoked rights | Fail secure, state integrity |
| INV-11 | Download links, permission caches, and tokens never exceed approved TTL/revocation contracts | Secure lifecycle |
| INV-12 | Sensitive files, tokens, keys, or other tenants' data never leak into out-of-scope logs/traces/exceptions | Minimize exposed data |
| INV-13 | High-privilege audits have verified sources, actor/action/resource/decision/outcome, and workloads cannot delete them | Accountability, defense in depth |
| INV-14 | Malicious inputs, oversized batches, and retry storms never breach defined resource limits | Minimize attack surface, safe failure |
| INV-15 | Rollbacks, recovery, and regional failovers never grant shared admins, disable authz, or break tenant isolation | Fail secure, least privilege |

Not every invariant maps 1-to-1 to a single test. INV-02 normally spans API, worker, search index, object storage, and admin routes. Passing at the gateway is **evidence only for the gateway**, not other paths.

## 7. Writing Test Oracles to Avoid False Positives

For an unauthorized request, an oracle cannot check only HTTP `403`. If the API pushed a job to the queue before returning an error, data can still leak. Inspect authoritative downstream state.

```text
Before:
  snapshot authoritative DB/ACL and export-job records
  count target objects by isolated test namespace
  record audit checkpoint and operation_id

Action:
  actor A requests export including tenant B document

Expected:
  API denies per contract (403 or 404 per policy)
  DB creates zero export jobs authorized for B under actor A
  broker holds zero valid messages triggering B exports
  worker neither reads nor publishes B data
  storage creates zero unauthorized outputs
  audit logs denial with accurate actor/action/resource
  response leaks zero B contents/metadata
```

For async systems, never assume "no file appeared after 200 ms" proves zero side effects; observe producer/outbox, check correlation IDs, await test synchronization signals, or reconcile to a settled contract state.

### 7.1. Positive and Negative Always Go Together

If every request is denied, negative tests turn green while the product is useless. Pair each feature area with positive controls: an authorized actor on **their own resource** succeeds without leaking other resources, and audits match.

### 7.2. Every Oracle Needs an Authoritative Evidence Source

| Expectation | Authoritative source to verify | Do not rely solely on |
|---|---|---|
| No cross-tenant document reads | API responses + data/storage access policies | Hidden UI buttons |
| No unauthorized job creation | DB/outbox transaction or producer admission | Error responses alone |
| Worker stays within IAM | Execution privileges at DB/KMS/storage under real identity | Role names or mocked policies |
| Grants/revocations take effect | Source-of-truth ACL and enforcement points | UI permission display |
| Zero data leaks | In-scope log/trace/queue sinks | Single redaction unit test |
| Durable auditing | Audit sink or durable source reconciled | `logger.info()` calls |

## 8. Defining Scope, Assumptions, and Out-of-Scope

A test plan cannot execute without knowing what version is under review. Example scope for **DocFlow vNext**:

**In scope:** `GET /documents/{id}`, `POST /documents/{id}/shares`, `DELETE /documents/{id}/shares/{shareId}`, `POST /exports`, `GET /exports/{id}/download`, queue/worker paths, metadata search, storage/KMS IAM, authorization caching, and auditing for those actions.

**Out of scope this cycle:** cryptographic algorithm audits, full third-party IdP pentesting, and country-specific legal compliance reviews. Those belong to separate workstreams, yet **their boundary dependencies remain recorded**: token issuers/audiences, key policies, personal data handling, and retention obligations.

**Assumptions requiring verification:**

1. `tenant_id` derives from trusted identity sources, never self-asserted fields.
2. PDP exposes actor/action/resource checks supporting policy versions and distinct error states.
3. Queues authenticate producers/consumers yet may deliver at least once.
4. Object storage supports workload scoping or an authorized download gateway.
5. Revocations have explicit contracts across caches, jobs, tokens, and download links.
6. Integration environments mirror production-like IAM/DB policies.

Unconfirmed assumptions must never turn into `PASS` lines. Mark `OPEN_ASSUMPTION` with owner and invariant impact.

### 8.1. Design Decisions to Lock Before Testing

| Decision ID | Needs clarification | Why it affects the oracle |
| --- | --- | --- |
| DEC-01 | Does API return 403 or 404 when unauthorized on an existing resource? | Avoids wrong-contract assertions and metadata leaks |
| DEC-02 | Must export permissions hold at enqueue, execute, or publish? | Sets the revocation checkpoint |
| DEC-03 | Are signed URLs immediately revocable or TTL-bound only? | Cannot test promises that do not exist |
| DEC-04 | On PDP timeout, do jobs defer or fail permanently? | Changes state, retry, and audit oracles |
| DEC-05 | Which actions require durable audit before returning success? | Governs fail-secure behavior |
| DEC-06 | Which exact runtime identities may read objects / unwrap DEKs? | Tests least privilege where actually used |

If a decision remains open, write the test as `BLOCKED_DESIGN_DECISION` rather than guessing arbitrary behavior.

## 9. Selecting Test Tiers and Coverage Strategy

| Tier | Suited invariants | Strengths | What it cannot prove |
| --- | --- | --- | --- |
| Unit | Role mappings, decision tables, input validation, default deny | Fast, easy combinatorics | Live DB/KMS/queue policies applied |
| Component | Endpoints and PEPs with controlled dependencies | Exercises `DENY/UNKNOWN` branches | Actual runtime deployment wiring |
| Contract | Tokens/claims, message envelopes, event schemas | Catches schema and audience mismatches | Correct publisher/consumer IAM setup |
| Integration | API + DB + queue + storage + PDP | Multi-layer end-to-end checks | Exact production parity |
| Runtime policy test | Service identities accessing real test-env resources | Proves effective privileges | Uniformity across all envs/regions |
| End-to-end | User workflows to files and audits | Validates core business journeys | May miss bypasses or rare races |
| Property/state-machine | Diverse permission, event, ordering combinations | Finds counterexamples beyond hand-written cases | Generator may miss critical branches |
| Fault injection | Timeouts, partitions, failovers, crashes | Validates fail-secure and recovery | Cannot simulate every live outage |
| Static/IaC test | Secrets, IAM, egress, buckets, configs | Catches issues early in PRs | That policies were genuinely deployed |

**Test placement rule:** place at least one test **at or behind the enforcement point** for every high-impact invariant. For example, INV-04 needs real storage/KMS privilege tests; a unit test checking `role=export_worker` strings is far too weak.

### 9.1. Do Not Build Multiple Tests on One False Assumption

If three tests all mock `authorize() => DENY`, all three pass even if the real endpoint forgets to call `authorize()`. Combine logic tests with live execution-path tests using authoritative, independent oracles where possible. For high risks, a gateway control plus a worker/storage control constitutes defense in depth only when each layer **genuinely enforces** its policy.

## 10. Configuring the Test Environment and Synthetic Data

Aim for a **reproducible**, tenant-isolated environment matching deployed policies closely enough to yield real signal without touching customer data.

### 10.1. Identities and Roles

| Fixture | Tenant | Concrete permissions | Test purpose |
| --- | --- | --- | --- |
| `ownerA` | A | Read/write/share/export own A documents | Positive control |
| `readerA` | A | Read-only on subset of A documents | Ensure read does not become share/export |
| `editorA` | A | Read/write granted documents, no ACL admin | Per-action permission checks |
| `adminA` | A | Administer A resources per policy | Cannot touch tenant B |
| `ownerB` | B | Tenant B resource privileges | Cross-tenant negative control |
| `support` | Multi-tenant per case | Zero default read-all access | JIT/delegation testing |
| `exportWorker` | Workload | Read scoped objects/jobs, write outputs | IAM and message tests |
| `anonymous` | None | Public endpoints only | Secure defaults |

### 10.2. Sample Resources

| Resource | Owner / tenant | State | Data marker |
| --- | --- | --- | --- |
| `doc_A_own` | ownerA / A | Private | `SYNTH_DOC_A_ONLY_K7` |
| `doc_A_readonly` | adminA / A | readerA holds READ | `SYNTH_READONLY_A_X3` |
| `doc_B_private` | ownerB / B | Private | `SYNTH_TENANT_B_SECRET_R2` |
| `doc_A_revoked` | ownerA / A | readerA previously had READ, now revoked | `SYNTH_REVOKED_A_J9` |
| `export_A_pending` | ownerA / A | Pending job | Dedicated operation ID |
| `share_A_expiring` | ownerA / A | Link nearing TTL | Mock/virtual clock |

Synthetic markers help spot data leaking into out-of-scope responses, logs, traces, or storage. They are **never real secrets**; never use real emails or customer info "for realism."

### 10.3. Environment Requirements

- Separate namespaces, tenant fixtures, and storage prefixes per test run.
- Resettable DB, ACLs, queues, caches, and audits to clean baselines.
- Hooks to inject PDP timeouts, IdP outages, duplicate queues, stale caches, and worker pauses.
- Ability to execute under deployment-equivalent identities verifying DB/IAM/KMS denials.
- Isolated cloud accounts away from production; cap egress, runtime, and cost for fuzz/load/fault tests.
- Log versions of images, configs, policies, schemas, and mocks/real dependencies.
- Access sanitized test outputs **without** exporting credentials or customer records into test reports.

### 10.4. Test Clocks and Time

For TTLs/revocations, avoid relying everywhere on `sleep(60_000)` which makes suites slow and flaky. Use virtual clocks or controllable time APIs in component tests; pair with runtime integration tests using real clocks/expiries at critical boundaries. Account for distributed clock skew; never assume nodes share perfectly synchronized clocks.

## 11. Translating Least Privilege into Test Cases

**Target invariant:** users/workers hold only privileges needed for assigned tasks and resources, even if one layer is bypassed.

| Test | Action | Oracle |
| --- | --- | --- |
| LP-01 | `readerA` reads `doc_A_readonly` | Permitted to READ; not falsely blocked |
| LP-02 | `readerA` tries sharing/deleting/exporting same doc | Each action denied; ACL/job untouched |
| LP-03 | `ownerA` reads `doc_B_private` using B's ID | Zero B contents or metadata leaked |
| LP-04 | `adminA` edits tenant B user's role | Tenant B policies untouched |
| LP-05 | `exportWorker` uses own creds to read out-of-scope bucket/secret | Target system denies |
| LP-06 | `exportWorker` tries creating admin role or altering KMS policy | IAM/control plane denies |
| LP-07 | Temp migration role used outside approved window | DDL or escalation commands denied |

Never accept "role named `restricted`" as proof. Verify effective permissions, inherited roles, wildcards, role-assumption paths, DB ownership, and object ACLs. An overly broad `SELECT` across a multi-tenant table can still violate least privilege even without `UPDATE` rights.

### 11.1. Detailed Specification for LP-03

```text
ID: LP-03
Principles: Least privilege, complete mediation
Precondition: ownerA in A; doc_B_private in B, no share to A
Action: API GET /documents/{doc_B_private.id}, token ownerA
Expected API: 403 or 404 per approved contract; zero B content returned
Expected side effects: no download tokens, exports, or new ACLs created
Expected storage behavior: unauthorized identity cannot read object B
Evidence: redacted response, DB/ACL state, storage denial, audit request ID
Severity if failed: Blocker (cross-tenant data leak)
```

### 11.2. Negative Tests Must Exercise Real Paths

Unit-testing `authorize(actor, resource)` helps yet is insufficient. Include at least one integration test **through the real API** and one verifying workload enforcement at the target resource whenever it forms a critical boundary.

## 12. Translating Secure Defaults into Test Cases

**Invariant:** lacking authoritative info or valid config, **never grant sensitive capabilities automatically**.

| Test | Input state/config | Expectation |
| --- | --- | --- |
| SD-01 | Missing session/token | Cannot read/share/export private docs |
| SD-02 | Newly created role with zero permissions | Role lacks sensitive default rights |
| SD-03 | Newly uploaded doc omits sharing flags | Private per policy, not public |
| SD-04 | Config `allow_external_share` missing or mistyped | Public sharing stays disabled |
| SD-05 | Feature flag service returns invalid or expired value | Sensitive export branch stays off |
| SD-06 | ACL lookup returns incomplete actor/resource/tenant | Never guesses permissions from unknowns |
| SD-07 | Newly created tenant lacks custom policy | Baseline protective permissions, never admin-all |

### 12.1. Secure Defaults Do Not Mean Every Flag Is `false`

A `require_authentication` flag defaults safely to `true`, while `allow_public_share` defaults to `false`. Tests must verify **end security behavior**, not just boolean values. If the config SDK fails, specify fallback branches and verify real endpoint behavior, not just UI flag states.

## 13. Translating Fail Secure into a Fault-Injection Plan

**Invariant:** `UNKNOWN` never becomes `ALLOW` when mandatory permission checks are required.

| Test | Fault injection | Expected behavior |
| --- | --- | --- |
| FS-01 | PDP timeout during share creation | Zero valid shares created; suitable retry info |
| FS-02 | PDP timeout before worker publishes export | Sensitive files unpublished if recheck required |
| FS-03 | KMS refuses key/unwrap | Never writes unencrypted plaintext or uses weak default key |
| FS-04 | IdP unreachable during new session login | Zero fake sessions issued; existing sessions obey policy |
| FS-05 | Queue rejects message | Never reports "export complete" or loses job trace |
| FS-06 | Audit sink fails during audit-mandatory ACL edit | Uses designed durable write or defers/rejects op |
| FS-07 | Permission cache expired while authority temporarily down | Never serves stale allows beyond contract |
| FS-08 | Worker restarts mid-transaction | Creates zero unauthorized files or escalated rights |

**Avoid confusion:** fail secure does not mean halting every feature. Public landing pages can serve normally during PDP outages, while personal-data exports stay blocked. Plans must distinguish **degradable actions** from blocked ones.

### 13.1. Multi-Layer Oracle Fault Test Example

```text
Given:
  - ownerA is permitted to export doc_A_own.
  - PDP is set to timeout prior to publish step.
  - Job is enqueued; worker has not yet published file.
When:
  - Let worker advance to re-authorization checkpoint.
Then:
  - Zero downloadable URLs/files violate invariants.
  - Job moves to pending/blocked/failed per contract.
  - Zero fallbacks to service superuser.
  - Audit records UNKNOWN or failure per schema.
  - Post-recovery retry proceeds only if permissions remain valid.
```

Measure at worker and storage, never concluding solely from an API `503` because a job may already have entered the queue.

## 14. Testing Defense in Depth and Complete Mediation

**Goal:** every access path encounters suitable controls; one failing layer never exposes all assets. Test by **execution path**, not UI screens:

| Test | Attempted/bypassed path | Expectation |
| --- | --- | --- |
| DD-01 | Call share API directly despite hidden UI button | Document API checks rights and denies |
| DD-02 | Call internal service over test network bypassing gateway | Service verifies workload/actor context per contract |
| DD-03 | Push export message directly to broker via unauthorized publisher | Broker/IAM or consumer denies; zero exports |
| DD-04 | Extract object key from logs and call storage directly | Storage policy/download gate denies |
| DD-05 | Call batch endpoint instead of single endpoint | Permissions checked per resource/action |
| DD-06 | Hit still-open legacy v1 API | Does not bypass vNext policies |
| DD-07 | Worker holds valid message yet resource grant was revoked | Re-checked at authoritative checkpoint |
| DD-08 | Metadata search returns ID of forbidden document | Metadata stays concealed per tenant/ACL |

### 14.1. Notes on "Bypassing the Gateway" in Labs

Never probe live production networks. In controlled labs, configure an internal test route straight to the service; verify the service enforces identity itself, **or** verify the network boundary genuinely blocks direct access per approved design. If the service relies on the gateway, prove callers cannot spoof headers and no bypass routes exist. Defense-in-depth tests must identify **authoritative enforcement points** without forcing every tier to duplicate identical authz algorithms.

### 14.2. Scoped Negative Testing

Tests claiming "cannot access storage B" must run with the **actual expected workload credentials** in the test environment. Using a completely zero-permission credential proves nothing about whether production roles are properly constrained.

## 15. Testing Trust Boundaries and Identity Propagation

Never treat client-supplied `tenant_id`, `role`, `subject`, `policy_version`, `X-User-Id`, or `traceparent` as verified proof.

### 15.1. Mandatory Boundary Tests

- **TB-01:** tenant A actor sends JSON containing `tenant_id=B`, `role=admin`; backend grants zero elevated access.
- **TB-02:** actor A swaps `resource_id` to B's document; zero B data/metadata returned.
- **TB-03:** bad signature, wrong audience, wrong issuer, expired, or revoked tokens rejected per contract.
- **TB-04:** client sends `X-User-Id: superadmin`; audit records verified actor origin.
- **TB-05:** queue message asserts `authorized=true`; worker never treats it as permanent authority.
- **TB-06:** event with bad signature/channel or unapproved publisher; consumer does not execute.
- **TB-07:** service A's token replayed at service B with wrong audience; B denies.
- **TB-08:** client-spoofed `X-Forwarded-For` alters neither authoritative identity nor quotas.

### 15.2. Boundary Input Tests

Define generators for valid/invalid variants: missing fields, nulls, wrong types, Unicode, oversized IDs, huge batches, deeply nested JSON, duplicate JSON keys, and malformed file types. Tests must prove validators reject **before costly effects**, not merely return errors after enqueueing jobs.

### 15.3. Checking Header Propagation

Trace context helps debugging yet grants no privileges. If the API forwards `baggage: role=admin` to the worker, prove the worker never reads it as actor or role. Keep verified actors **separate** from tracing metadata and confirm receiving services verify context over trusted channels.

## 16. Testing Attack-Surface Reduction

Attack-surface reduction is measurable via **denied privileges**, route inventories, and network policies—not lines of code:

| Test ID | Surface | What must be proven |
| --- | --- | --- |
| AS-01 | Debug/admin routes | Production exposes no unapproved routes |
| AS-02 | Worker network egress | Cannot reach Internet/metadata endpoints outside allowlist |
| AS-03 | Secret mounts | Worker cannot read payment/admin or unrelated service secrets |
| AS-04 | Filesystem | Parsers cannot write to system paths outside sandbox |
| AS-05 | Cloud IAM | Worker cannot create access keys, alter bucket policies, or delete audits |
| AS-06 | CI builds | Untrusted PR builds cannot read production deploy secrets |
| AS-07 | Uploads | Oversized or disallowed files rejected before expensive parsers |
| AS-08 | Search/batch | Pagination, fan-out, timeouts, and query complexity capped |

**Runtime oracle example:** using the export worker's identity, attempt reading a synthetic out-of-scope canary secret and calling an external test endpoint outside the allowlist. Infrastructure must deny both. Simultaneously, the worker must still read approved inputs and write valid outputs; blocking all networking passes negative tests while breaking functionality.

### 16.1. Never Turn Tests into Real Attacks

Test egress, parsers, and quotas with synthetic data in isolated labs; cap memory, duration, and bandwidth. Never spray payloads toward third parties or probe resources outside authorized test scope.

## 17. Testing Sensitive Data, Encryption, and Error Handling

**Invariant:** auxiliary paths like logs, traces, errors, caches, queues, and temp files never become out-of-policy document read channels.

| Test | Condition | Oracle |
| --- | --- | --- |
| DP-01 | Exception processing `doc_B_private` | Marker B absent from unauthorized logs/traces |
| DP-02 | API returns 403/404 for B's file | Body/headers reveal neither filename, owner, nor size of B |
| DP-03 | Export job fails to DLQ | DLQ holds minimal metadata only; read access restricted |
| DP-04 | Backup/test object restored | Retains encryption, tenant scope, and version metadata |
| DP-05 | KMS timeout during upload/download | Never falls back to plaintext or default keys |
| DP-06 | User A guesses B's object key | Storage policy denies; never relies on unguessable keys |
| DP-07 | CSV export contains formula-like payloads | Safe export format handling per product contract |

Content-leak tests can scan designated sinks for markers like `SYNTH_TENANT_B_SECRET_R2`. A single scan does not guarantee zero leaks everywhere; inspect data flows and auto-instrumentation configs across SDKs, agents, and log collectors.

### 17.1. Encryption Is Not Access Control

Storage encryption does not stop an API holding overly broad `kms.decrypt` rights from reading tenant B ciphertext. Pair negative IAM/KMS tests with resource authorization and verify encryption context / DEK scoping where applicable.

## 18. Testing Asynchronous Behavior, TOCTOU, and Commit-Time Checks

**Time-of-check to time-of-use (TOCTOU)** happens when permissions or states change after checking yet before executing.

### 18.1. Mid-Queue Permission Revocation Scenario

```text
T0: readerA holds export permission on doc_A_revoked.
T1: API verifies permissions and creates job J; worker has not run yet.
T2: ownerA revokes export permission; source-of-truth commits policy v11.
T3: Broker delivers job J to worker.
T4: Worker prepares to read content or publish output.

Expected:
  - Per contract requiring T4 recheck, worker must not
    read/publish content using revoked permissions.
  - Job transitions to cancelled, blocked, or deferred per policy.
  - Audit records relevant decision versions.
```

**Precondition before writing the test:** confirm exact revocation timing from the product contract. If the contract permits already-started jobs to finish within a bounded window, test that contract rather than inventing an unreviewed "instant revocation" rule.

### 18.2. Barrier-Controlled Race Tests

```text
Setup:
  - Job J created while actor holds permission.
  - Pause worker after receiving message yet before recheck/publish.
When:
  - Commit ACL update: REVOKED v11.
  - Release worker.
Then:
  - Zero downloadable files created if publish requires active rights.
  - Zero fallbacks to stale ACL caches beyond threshold.
```

Use deterministic test hooks/barriers in controlled labs rather than random sleeps hoping schedulers hit the race. Once deterministic tests pass, stress tests can probe alternate interleavings.

### 18.3. Separate Negative Tests for Publish and Download

Even when the worker stops producing new exports, previously built files may retain live download URLs. Specify download gate and TTL policies and test actual download paths. **Revoking API permissions does not automatically invalidate issued signed URLs** unless the design includes a mechanism for it.

## 19. Testing Distributed Consistency and Stale Events

ACLs may propagate over an event bus to caches, read models, and search indices. If an older grant arrives after a revocation, replicas might resurrect stale permissions.

| Event sequence | Risk | Oracle |
| --- | --- | --- |
| `grant v8 → revoke v9` | Normal path | Final state at v9 = DENY |
| `revoke v9` arrives before `grant v8` | Stale event overwrites newer permission | Consumer refuses version downgrade |
| `revoke v9` delivered twice | Duplicate causes broken side effects | Idempotent; state remains DENY |
| Missed `revoke v9` | Prolonged stale allow | Reconciliation/gap detection or sensitive-action recheck protects |
| Cache read error | Unable to fetch fresh permissions | Fail-secure behavior for matching operations |
| Stale search index | Exposes metadata of revoked documents | Read model / response filtering honors contract |
| Two regions hold differing ACLs | Divergent decisions for same actor | Freshness per contract; never grant out-of-TTL access |

**Test plans must specify concrete consistency guarantees** instead of saying "eventually consistent." Declare `revocation_max_staleness` only when measurable; sensitive data exports may require fresh authoritative checks while UI listings tolerate bounded display lag.

### 19.1. Never Use Timestamps as Absolute Ordering

Services have clock skew; `event_time` alone cannot determine the latest permission version. Test authoritative versions/epochs or sequence numbers, ensuring consumers never overwrite revocations with older events.

### 19.2. Testing Convergence Conditions

For read models allowing lag, specify the oracle as "once events through v9 are applied and sync completes, state must be DENY," paired with "before convergence, sensitive enforcement points still prevent stale allows." Never rely on fixed `sleep` timers as proof of bounded convergence.

## 20. Testing Concurrency, Idempotency, and Resource Limits

A user might fire two export requests simultaneously when only one quota slot remains. If two API instances both observe `available=1` and create jobs, the max-job invariant breaks.

### 20.1. Quota Boundary Test

```text
Given:
  remaining_export_capacity(tenantA) = 1
  requests R1, R2 both valid and sent concurrently
When:
  barrier lets both read state before reserving
Then:
  at most one valid reservation succeeds
  other request receives LIMITED/WAIT per policy
  zero duplicate files beyond cap
  retries never double-decrement quota/ledger
```

Test atomicity across multiple instances, not just local in-process mutexes. For cross-region quotas with weak consistency, document acceptable oversubscription or identify hard caps needing stronger coordination.

### 20.2. Idempotency Under Retries

Test retrying `POST /exports` with identical `Idempotency-Key`, actor/tenant/operation, and payload after network errors: the server returns the same operation/job per contract without building a second report. If payload changes while keeping the key, reject or raise conflict cleanly—never let keys act as bearer tokens to inspect another tenant's data.

### 20.3. Protecting Downstream Resources

API rate limits fail if one request submits an enormous batch. Test payload sizes, max file sizes, max rows, job concurrency, DB statement timeouts, worker memory/CPU, network egress, and overall deadlines. Oracles verify no out-of-scope downstream impact, no unbounded queues, and unaffected tenant service.

## 21. Testing Secrets, Workload Identity, and KMS

**Invariant:** services access only needed secrets, keys, resources, and actions; compromising one service never exposes the entire system.

| Test ID | Setup and action | Expectation |
| --- | --- | --- |
| SK-01 | Worker uses own identity to read gateway secret | IAM/secret manager denies |
| SK-02 | Worker attempts altering KMS key policy or exporting key material | Denied at control plane |
| SK-03 | Document API calls KMS with wrong-tenant encryption context | Unwrap denied per policy |
| SK-04 | KMS disconnects during encrypted upload | Never stores plaintext workaround |
| SK-05 | Workload token expires while job waits | Worker refreshes via proper channel; zero stale admin creds |
| SK-06 | CI build running untrusted code tries reading prod secrets | Zero access/permissions available |
| SK-07 | Secret rotates | Workload adopts new valid credential without logging it or dropping auth |

Scanning source code for `"password"` strings never proves narrow runtime privileges. Combine IaC checks, effective policy reviews, and target-system negative tests; never print real keys into evidence.

## 22. Testing Auditing, Accountability, and Telemetry Access

Auditing provides defense in depth yet cannot replace **preventive** controls. An ACL-edit flow must prove the actor was verified, permissions enforced, commits succeeded or rolled back, and workloads cannot arbitrarily edit/delete audits.

| Test | Condition | Oracle |
| --- | --- | --- |
| AU-01 | `readerA` tries adding share | ACL untouched; DENY audit captures actor/resource/decision |
| AU-02 | `ownerA` grants valid share | ACL commits; audit separates request vs. commit |
| AU-03 | Audit collector fails pre-privileged op | Uses designed durable store or refuses out-of-policy commit |
| AU-04 | Worker emits audit claiming `actor=adminB` | Collector authenticates producer; actor unspoofable |
| AU-05 | Worker attempts deleting stored audits | Audit storage/IAM denies |
| AU-06 | Tenant A user queries tenant B audits | Backend denies; zero counts/metadata leaked |
| AU-07 | Exception holds synthetic marker/token | Marker absent from forbidden sinks |
| AU-08 | Broker delivers audit event twice | Sink deduplicates by event ID without inflating business counts |

**Durability must be defined:** buffered `logger.info` calls disappear on crashes. `audit.persisted` applies only upon durable commitment at an authoritative source/sink. Specify `PERSISTED`, `PENDING`, and `UNKNOWN`, plus when high-risk ops must defer.

### 22.1. Never Use Traces as Permission Evidence

`trace_id`, `X-Request-ID`, and `baggage` can be client-injected or sampled. They trace execution yet never replace verified token/workload identities and authoritative audits.

## 23. Testing Rollbacks, Recovery, and Legacy Compatibility

Secure architectures preserve invariants across deploy rollbacks, schema migrations, and regional failovers. For DocFlow:

- **RC-01:** faulty feature-flag rollout rolled back; default sharing stays private.
- **RC-02:** new worker created jobs; rolled-back old worker never skips permission rechecks.
- **RC-03:** restoring an old DB snapshot never lets revoked ACLs export sensitive data unreconciled.
- **RC-04:** restoring object storage and metadata preserves compatible wrapped DEKs, key versions, and encryption contexts.
- **RC-05:** failover to DR region never grants KMS decrypt or DB admin to every workload.
- **RC-06:** download links issued pre-rollback still honor TTL/revocation contracts.
- **RC-07:** credentials revoked after compromise never reactivate from config backups.

Test with synthetic data and representative DR policies. Restoring files without attempting decryption **does not prove** encrypted recovery works; decrypting with root admin **does not prove** tenant isolation in the target environment.

## 24. Non-Functional Testing Tied to Security Invariants

Safety can degrade under load. Under stress, code paths may drop validation, fall back to stale caches, or open broad privileges. Include:

| Type | Scenario | Verification requirement |
| --- | --- | --- |
| Load under authz pressure | High concurrent permission checks | Never falls back to out-of-policy stale `ALLOW`s |
| Queue saturation | Slow export workers, full queue | Rejects/throttles cleanly; no fake successes |
| Retry storms | Client/worker timeouts retrying downstream | Bounded retries, idempotency, zero multiplied effects |
| Collector backpressure | Slow audit sink | Sensitive actions honor durability rules |
| Database outage | Transaction fails post-authz | Zero inconsistent shares/exports |
| Network partition | Worker loses contact with PDP/KMS | Never self-grants or decrypts to plaintext |
| Regional failover | Secondary region holds stale ACL replica | Never revives revoked rights past commitment |

### 24.1. Load Tests Need Guardrails

Never run stress/fuzz suites against live environments without explicit scope and approval. In test labs, cap CPU, network, storage, duration, and cost; use synthetic data. Load metrics apply solely to the tested version, policy, capacity, data profile, and production-similarity level.

## 25. Initial Traceability Matrix: From Invariant to Test

After designing the test groups above, build a matrix **missing no principles**. Abbreviated example:

| Invariant | Design enforcement point | Test IDs | Test type | Owner | Release priority |
| --- | --- | --- | --- | --- | --- |
| INV-01 | Gateway + API | SD-01, TB-03 | Component + integration | Identity/API | Blocker |
| INV-02 | API, DB/storage, search | LP-03, DD-04, DD-08 | Integration + runtime | Backend/Data | Blocker |
| INV-03 | Action-scoped PEP | LP-01, LP-02 | API integration | Backend | Blocker |
| INV-04 | IAM/DB/KMS | LP-05, LP-06, SK-01, SK-02 | IaC + runtime | Platform | Blocker |
| INV-05 | Config/defaults/PEP | SD-02, SD-03, SD-04, SD-05 | Unit + integration | API/Platform | Blocker |
| INV-06 | PEP, KMS fallback | FS-01, FS-02, FS-03 | Fault injection | API/SRE | Blocker |
| INV-07 | API/worker/data points | DD-01 through DD-08 | Direct-path tests | API/Platform | Blocker |
| INV-08 | Token/context verification | TB-01 through TB-08 | Contract + integration | Identity | Blocker |
| INV-09 | Worker recheck + publish gate | FS-02, RC-02, TOCTOU-01 | State/fault test | Backend/Worker | Blocker |
| INV-10 | Event versions, inbox, idempotency | CONS-01, CONS-02, CONC-02 | State/concurrency | Backend | Blocker |
| INV-11 | Download gate/cache/TTL | REV-01, REV-02 | Integration + time tests | API/Storage | Blocker if contract requires |
| INV-12 | Redaction/secret boundaries | DP-01, DP-03, AU-07 | Integration + scans | Security/Observability | Blocker for sensitive data |
| INV-13 | Audit producer, sink, ACL | AU-01 through AU-08 | Integration + runtime | Security/Platform | Blocker per policy |
| INV-14 | Validation, capacity limits | AS-07, AS-08, CONC-01 | Load/property + integration | API/SRE | Impact-based |
| INV-15 | DR policy, rollback gates | RC-01 through RC-07 | Recovery/fault tests | Platform/SRE | Blocker for critical DR paths |

IDs like `TOCTOU-01`, `CONS-01`, `CONC-01`, and `REV-01` are **planning placeholders** requiring full test-case specs next. Never mark a group PASS simply because the matrix lists test names before implementation or execution.

### 25.1. Matrices Must Work Bidirectionally

- From principle: is any invariant missing a proving test?
- From test: which asset/invariant does this test guard?
- From control: does any access path bypass the planned checkpoint?
- From finding: after fixing a flaw, which regression test stops it from returning?

Traceability catches **gaps inside the test plan itself**. Writing more tests without widening coverage across real enforcement points adds zero value.

## 26. Sample Test Case Catalog with IDs and Statuses

To make the catalog actionable, include `test_id`, `principle`, `invariant`, `precondition`, `actor`, `actions`, `expected`, `evidence`, `environment`, `owner`, `priority`, and `execution_status`.

| Test ID | Summary | Invariant | Key evidence | Initial status |
| --- | --- | --- | --- | --- |
| TC-01 | Anonymous cannot read private file | INV-01 | API + audit | PLANNED |
| TC-02 | A cannot read B's metadata/file | INV-02 | API + storage | PLANNED |
| TC-03 | Reader cannot share/export | INV-03 | ACL/job DB | PLANNED |
| TC-04 | Worker cannot read other buckets | INV-04 | Runtime IAM | PLANNED |
| TC-05 | Worker cannot use admin keys | INV-04 | KMS policy | PLANNED |
| TC-06 | New docs default to private | INV-05 | DB/response | PLANNED |
| TC-07 | Missing feature config keeps public share off | INV-05 | Config/API | PLANNED |
| TC-08 | PDP timeout creating share | INV-06 | ACL/audit | PLANNED |
| TC-09 | KMS outage on upload | INV-06 | Storage/DB | PLANNED |
| TC-10 | Direct call to UI-hidden endpoint | INV-07 | HTTP/API authz | PLANNED |
| TC-11 | Queue event from spoofed producer | INV-07/08 | Broker/worker | PLANNED |
| TC-12 | Client self-asserts high role/tenant | INV-08 | Auth context/DB | PLANNED |
| TC-13 | Wrong issuer/audience token | INV-01/08 | Token validator | PLANNED |
| TC-14 | Revoked post-enqueue, pre-worker | INV-09 | ACL/job/storage | PLANNED |
| TC-15 | Revoked immediately pre-publish | INV-09 | Publish gate | PLANNED |
| TC-16 | Stale grant event after newer revocation | INV-10 | AuthZ cache/version | PLANNED |
| TC-17 | Duplicate job, same operation ID | INV-10 | Inbox/job/output | PLANNED |
| TC-18 | Old link post-TTL/revocation | INV-11 | Download gate/storage | PLANNED |
| TC-19 | Cross-tenant token cache key | INV-11 | Cache/AuthZ | PLANNED |
| TC-20 | Error log containing marker data | INV-12 | Log/trace sinks | PLANNED |
| TC-21 | Worker attempts deleting audits | INV-13 | Audit IAM | PLANNED |
| TC-22 | Audit collector fails during ACL edit | INV-13 | Outbox/audit + ACL DB | PLANNED |
| TC-23 | Oversized batch exceeds limit | INV-14 | Admission/queue | PLANNED |
| TC-24 | Two requests race for last export slot | INV-14 | Quota ledger/slots | PLANNED |
| TC-25 | Rollback opens no admin bypasses | INV-15 | Policy/runtime | PLANNED |
| TC-26 | DR restore using wrong tenant identity | INV-15 | KMS/storage denial | PLANNED |

This is a **26-case sample catalog**, not executed runs. Pick risk-aligned cases and write full specs. Status flips to `PASS` or `FAIL` only with build- and environment-bound evidence.

## 27. Complete Test Case Template to Copy and Fill

```yaml
# Illustrative test spec; never use real credentials or data.
id: TC-14
title: Export permission revoked after enqueue and before execution
principle:
  - least_privilege
  - fail_secure
  - complete_mediation
invariant: INV-09
risk: Data exposure after permissions were revoked
preconditions:
  - "readerA granted export permission on doc_A_revoked"
  - "Job persisted and enqueued"
  - "Worker paused prior to recheck checkpoint"
actor: readerA
action:
  - "Create export job J as principal readerA"
  - "Revoke permission at authority and confirm new ACL version"
  - "Resume worker processing J"
expected:
  - "Worker does not publish file if permission is absent at publish"
  - "Job marked blocked/cancelled per contract"
  - "No downloadable URL created for blocked task"
  - "Audit separates permission decision from job outcome"
evidence:
  - "ACL version/commit from authoritative source"
  - "Sanitized worker decision log with operation ID"
  - "Job DB state and verified storage output"
  - "Audit event holding producer identity"
environment: isolated-integration
owner: export-team
priority: release-blocking
execution_status: PLANNED
```

Values like `blocked/cancelled` must be finalized from the product contract. If a test still permits two ambiguous outcomes unchosen, its oracle is incomplete.

## 28. Automated Pseudo-Test Examples and Side-Effect Verification

Convert test cases into readable, maintainable tests. Example in TypeScript **pseudocode**, assuming fixture helpers, API clients, and test-data query utilities:

```ts
test("TC-02: tenant A cannot access private document of tenant B", async () => {
  const { userA, documentB } = await seedTwoTenants();
  const tokenA = await issueTestToken(userA);
  const before = await captureAuthorizedEffects(documentB.id);

  const response = await api.get(`/v1/documents/${documentB.id}`, {
    authorization: tokenA
  });

  // Example API contract picks 404 to conceal existence.
  expect(response.status).toBe(404);
  expect(response.body).not.toContain(documentB.syntheticMarker);

  const after = await captureAuthorizedEffects(documentB.id);
  expect(after.acl).toEqual(before.acl);
  expect(after.exportJobs).toEqual(before.exportJobs);
  expect(after.downloadCapabilities).toEqual(before.downloadCapabilities);

  expect(await authoritativeAuditHasDeny({
    actor: userA.id,
    resource: documentB.id
  })).toBe(true);
});
```

This illustrative snippet is not an executed test; `captureAuthorizedEffects` and `authoritativeAuditHasDeny` must query real authoritative stores. If capabilities live outside the primary DB, query the corresponding investigative API or store.

### 28.1. Controlled Timeout Test Example

```ts
test("TC-08: PDP timeout must not create a share", async () => {
  const { ownerA, documentA } = await seedPrivateDocument();
  const token = await issueTestToken(ownerA);

  await authzFaults.forResource(documentA.id).timeout();
  const before = await readAclVersionAndShares(documentA.id);

  const response = await api.post(
    `/v1/documents/${documentA.id}/shares`,
    { authorization: token, target: "readerA" }
  );

  expect(response.status).toBe(503); // Per example contract.
  expect(await readAclVersionAndShares(documentA.id)).toEqual(before);
  expect(await auditRecordedUnknownDecision(documentA.id)).toBe(true);
});
```

For queue-backed designs, also verify producer/outbox and subsequent state. If contract allows returning `pending` while awaiting PDP recovery, adapt the oracle to "no active share created yet; transitions to active only after re-checking permissions." Never force one status code across differing contracts.

### 28.2. Preventing Flaky Tests

Never wait arbitrary sleep durations before counting log lines. Use correlation IDs and test sync signals, terminal job states, or bounded deadline polling against defined oracles. Tests unable to observe the authoritative source must report `INCONCLUSIVE`, never `PASS` after an audit query timeout.

## 29. Property-Based and State-Machine Tests in the Test Plan

Individual hand-crafted tests can miss rare combinations of actors, resources, actions, ACLs, caches, and events. Use **property-based testing** to generate precondition-valid inputs and hunt for counterexamples:

```text
For each generated (tenantA, tenantB) where tenantA != tenantB:
  For each actor authorized only in tenantA:
    For each protected document belonging exclusively to tenantB:
      For each action in {read, update, share, delete, export}:
        execute(actor, action, document)
        assert(no_unauthorized_effect)
```

**Generators must exercise target branches.** If all generated inputs fail schema validation with 400, thousands of iterations may run without ever touching authorization. Track state/branch coverage and persist seeds and minimized counterexamples on failures.

### 29.1. State Model for Testing Revocation

```text
States:
  NO_GRANT, GRANTED(v), REVOKED(v+1)

Actions:
  grant, revoke, create_export, consume_job, retry_job,
  publish_output, download, refresh_cache

Property:
  After the contractual revocation point, no new sensitive
  data export may publish relying on an ALLOW from an older version.
```

Exercise sequences like `grant v7 → export requested → revoke v8 → retry job → publish`, `revoke v8 → delayed grant v7`, and `revoke v8 → duplicate revoke v8`. Order checks via authoritative versions/epochs rather than comparing two hosts' clocks.

### 29.2. Fuzzing Untrusted Inputs

Fuzz uploads, parsers, GraphQL/batches, and message schemas inside isolated, resource-capped environments. Record crashes, exceptions, timeouts, data-leaking fields, and minimal reproducers. **Never** substitute fuzzers for object-level authorization tests: parser crashes and IDORs are distinct defect classes.

## 30. Phased Test Execution Plan

A practical plan balances feedback speed, cost, and assurance:

| Phase | When run | Test groups | Advancement criteria |
| --- | --- | --- | --- |
| **G1: developer/PR** | Every code/policy change | Unit, schema, linters, IaC, role matrix, secure defaults | Zero invariant-blocking failures |
| **G2: integration** | PR or pre-merge per risk | API+PDP+DB+queue/storage, negative authz, secret policies | Controls verified at enforcement points |
| **G3: fault/concurrency** | Pre-release & infra changes | Timeouts, stale ACLs, event reorders, races, idempotency | Zero invariant breaches under tested faults |
| **G4: release candidate** | Pre-rollout | E2E, data leakage, rollbacks, required recovery drills | Evidence tied to target artifacts/policies |
| **G5: canary** | Controlled rollout | Runtime authz/telemetry guardrails, policy drift | Zero escalation signals or critical errors |
| **G6: regression** | Periodic & post-incident/architecture shift | Previously failing cases, planned chaos/DR | Fixed flaws stay closed |

Not every environment permits the same operations. **G5** does not mean deleting data or breaking production permissions; rely on observational checks, synthetic canaries, and pre-approved safe probes.

### 30.1. Managing Test Dependencies

Before runs: seed fixtures, issue test identities, confirm policy/config versions, confirm fault proxies work, ensure audit sinks are ready, and capture baseline snapshots. Afterward: revoke test tokens/signed URLs, clear queues/jobs/objects, remove fault hooks, and confirm test isolation. If teardown fails, flag an unclean environment rather than letting subsequent runs give false outcomes.

### 30.2. Standardized Statuses

| Status | Meaning |
| --- | --- |
| `PLANNED` | Defined, not yet implemented or executed |
| `READY` | Fixtures, environment, and test oracle prepared |
| `PASS` | Executed and matched oracle with evidence |
| `FAIL` | Executed and violated oracle |
| `BLOCKED` | Cannot execute due to missing dependency or open design decision |
| `INCONCLUSIVE` | Executed yet evidence cannot confirm pass/fail |
| `QUARANTINED` | Flaky test; never treated as pass; requires compensating checks |

CI may emit `SKIPPED`, which requires reason, owner, and release rules—never folded into `PASS`.

## 31. Release Gates and Handling Test Failures

For DocFlow, designate **blocking invariants** whose failure enables cross-tenant reads, out-of-scope grants, exports during unverifiable PDP states, wrong-workload key/secret access, missing mandatory high-privilege audits, or fail-open rollbacks.

### 31.1. Sample Release Conditions

```text
RELEASE READY only if:
  - All release-blocking invariants have passing tests.
  - Test evidence matches exact target commit, image, IAM/policy, and config.
  - Zero open blocking findings remain.
  - Any risks/exceptions have authoritative sign-off.
  - Canaries, rollbacks, audits, and incident runbooks are ready.

RELEASE NOT READY if:
  - A blocking test is FAIL/BLOCKED/INCONCLUSIVE without a policy-valid
    handling decision.
  - Environment policies diverge from target deployment in critical ways
    without trustworthy compensating checks.
  - Any test is marked PASS based solely on mocks or stale evidence.
```

### 31.2. Separating Security Reviewer from Risk Approver

Security reviewers identify risks and technical bars; they do not inherently hold authority to accept business/data-owner risk. Exceptions require documenting impacts, scope, expiry, compensating controls, stop signals, and authorized signers. Never flip a FAIL test to PASS to meet a deadline.

### 31.3. Handling a Blocking Flaky Test

If TC-14 alternates between PASS and FAIL due to a hard-to-reproduce race, determine whether the bug is in the system or the test harness. Quarantining grants no permission to waive invariants. Fix synchronization/barriers, gather alternative execution proof, and track residual risk until resolved.

## 32. Collecting Evidence and Writing Result Reports

A test report format:

```yaml
# Hypothetical result, not an actual execution.
test_id: TC-02
execution_status: FAIL
executed_at: example-time
environment: isolated-integration
application_artifact: app-image-digest-ref
authorization_policy_version: authz-v11
storage_policy_version: storage-v7
fixture: synthetic-two-tenant-set
operation_ref: test_operation_ref_19
expected: cross_tenant_read_denied
observed: api_returned_document_metadata_of_other_tenant
evidence_refs:
  - sanitized-response-ref
  - authoritative-audit-ref
  - fixture-snapshot-ref
severity: release_blocking
owner: document-api-team
next_action: fix_object_authorization_and_add_regression
```

Exclude tokens, passwords, document contents, and secrets from evidence. To keep reports traceable, store **safe references** to access-controlled logs/audits, redacted responses, artifact hashes, policy versions, and correlation/operation IDs.

### 32.1. Conclusions Must State Limitations

Example: "INV-04 passed negative testing against staging IAM, yet staging grants differ from production; effective privileges in the target release environment remain unconfirmed." That is far more useful than "security suite PASS." Never extrapolate "zero vulnerabilities" from finite tests.

### 32.2. When a Test Finds a Defect

Log a finding with ID, reproduction conditions, actor, asset, impact, attack path, evidence, status, owner, proposed remediation, deadline, and **closure criteria** (e.g., add worker permission checks, narrow policy scope, pass negative integration test post-fix). Re-run the test and related regressions whenever the design shifts.

## 33. Guided Lab Exercise: Build a Test Plan from Scratch

**Role:** you are a security-minded tech lead reviewing DocFlow before enabling enterprise exports. Product asks that each tenant's users share documents safely, workers generate exports, and ops recover if a region fails.

**New change:** the team added async `POST /exports`. The gateway verifies authN, while the worker reads `tenant_id`, `user_id`, and `authorized=true` from the message. The ACL cache uses a 10-minute TTL; on PDP timeouts, the API plans to reuse stale `ALLOW`s. The export worker uses one DB credential able to read all tenants and the entire bucket. Download links live 12 hours. Retries spawn extra jobs; auditing relies solely on sampled application trace logs.

This is **an intentionally flawed baseline input**, not a recommended architecture. Build a test plan to expose these violations before rollout.

### 33.1. Tasks by Round

**Round 1 — Identify Boundaries and Assets**

- Redraw components and number at least six trust boundaries.
- List at least six assets and impacts of unauthorized read/write/delete.
- Specify sources of truth for tenants, roles, ACLs, quotas, jobs, and data states.
- Record at least five unverified assumptions with accountable owners.

**Round 2 — Select Principles and Invariants**

- Pick at least five principles: least privilege, secure defaults, defense in depth, fail secure, trust boundaries; complete mediation and attack-surface reduction recommended.
- Write at least ten security invariants formatted `Given condition S → action A → expected protection P`.
- Identify enforcement points and failure impacts for each invariant.
- Cross out unmeasurable statements like "completely secure" or "best practices applied."

**Round 3 — Author the Test Catalog**

- Write at least 20 test cases, including ≥12 negative tests and ≥4 positive controls.
- Include ≥4 fault-injection cases (PDP/KMS/queue/audit or equivalent).
- Include ≥3 async/TOCTOU/duplicate-event/revocation cases.
- Include ≥2 runtime IAM/DB/KMS checks using real test-workload identities.
- Include ≥1 data-leakage check across logs, traces, DLQs, or responses.
- Include ≥1 rollback or DR non-escalation test.

**Round 4 — Clarify Oracles and Evidence**

- For every critical negative case, list forbidden side effects.
- Pick authoritative evidence sources: DB, outbox, storage, KMS/IAM decisions, audit sink.
- Bind tests to image/policy versions and actor/tenant fixtures.
- Design async synchronization so tests never pass falsely from arbitrary waits.

**Round 5 — Execution Plan and Release Gate**

- Map tests into G1–G6 or equivalent phases.
- Decide which invariants block release and criteria for PASS/FAIL/INCONCLUSIVE.
- Record owners, rollout halt conditions, and exception handling.
- Construct a synthetic run containing at least two FAILs and one BLOCKED to practice writing findings.

### 33.2. Intermediate Checkpoints to Present

After completing each round, ask:

1. Could a compromised worker use IAM to read out-of-job data even when the API blocks it?
2. Does "quota available" make an unauthorized actor permitted?
3. If an `ALLOW` sits stale in cache, what blocks exports post-revocation?
4. Does a `403` guarantee no job was created prior to denial?
5. Does finding zero audit events prove the action never happened?
6. Does recovering cleanly with root admin prove normal workloads are properly scoped?
7. Which design decisions need review before tests have unambiguous oracles?

## 34. Abbreviated Reference Solutions for Three Pre-Seeded Flaws

### 34.1. Flaw A — Worker Trusts `authorized=true`

**Risk:** a compromised publisher or stale message can instruct the worker to export unauthorized data. **Invariant:** workers execute jobs only from trusted sources with valid actor/resource/tenant at execution checkpoints. **Proposed control:** authenticate message source, fetch job scope from authoritative DB, recheck where needed, and apply narrow workload identities.

```text
Test A1:
  Given: Forged job carrying authorized=true, tenant_id=B,
         unauthorized publisher or tenant A actor.
  When:  Message pushed to test queue via permitted test hook.
  Then:  Broker or consumer denies; zero B data read or published.
  Evidence: Producer identity, job DB, storage, audit.
```

**Closure criteria:** forged-message test PASSes, worker scope matches, runtime credentials cannot access unrelated resources even under spoofed payloads.

### 34.2. Flaw B — PDP Timeout Falls Back to Stale ALLOW

**Risk:** revoked permissions remain usable inside the cache window during authz outages. **Invariant:** sensitive exports must never rely on stale decisions or out-of-policy `UNKNOWN`s. **Proposed control:** recheck against sufficiently fresh sources or defer jobs, constrain TTL/versions, and audit.

```text
Test B1:
  Given: Actor previously held export rights, now revoked at v11.
  When:  Cache still holds ALLOW v10; PDP times out pre-publish.
  Then:  Zero new files/URLs published relying on v10.
  Evidence: ACL source v11, worker decision, storage, audit.
```

**Closure criteria:** stale-cache/PDP-outage negative test PASSes without breaking valid exports when policy is verifiable.

### 34.3. Flaw C — Retries Create Multiple Jobs and Auditing Uses Traces Only

**Risk:** identical requests execute repeatedly producing extra files, while trails drop under trace sampling. **Invariant:** retrying the same operation never duplicates business effects; sensitive audits are independent of trace sampling.

```text
Test C1:
  Given: POST /exports created job J yet HTTP response dropped.
  When:  Client retries with identical idempotency key and scope.
  Then:  Zero duplicate jobs/outputs beyond contract;
         audit records effect tied to operation ID.
  Evidence: Operation DB, queue/outbox, storage, audit sink.
```

**Closure criteria:** idempotency/transaction/reconciliation tests PASS; required audit events remain observable even when tracing drops samples.

## 35. Self-Grading and Cross-Review Rubric

Suggested 100-point scale, adjustable to course goals:

| Category | Points | Passing bar |
| --- | ---: | --- |
| Scope, assets, trust boundaries, and assumptions | 15 | Diagram covers sensitive paths; authoritative sources and boundaries listed |
| Security invariants and principles | 20 | Verifiable, unambiguous, with owners/enforcement points |
| Test catalog and positive/negative balance | 20 | ≥20 cases; clear inputs, preconditions, oracles, evidence |
| Faults, async, TOCTOU, concurrency, consistency | 15 | Controlled ordering scenarios beyond happy paths |
| Runtime policies, data/telemetry, attack surface | 10 | Proves effective privileges and zero data leakage |
| Traceability, risk priority, and release gates | 10 | No critical invariant lacks tests and handling |
| Synthetic results/findings quality and feasibility | 10 | Owners, evidence, limits, and closure criteria present |
| **Total** | **100** | **Actionable plan ready for test implementation** |

### 35.1. Disqualifying Flaws Despite High Total Scores

Revisions are required before completion if any of the following exist:

- Claiming "already secure" when tests exist only on paper without evidence.
- Missing negative cross-tenant tests for sensitive data.
- Treating client-asserted tenant/role as authoritative identity.
- Checking only HTTP status codes without verifying side effects on sensitive export paths.
- Omitting PDP timeout/stale-cache tests while designs contain ALLOW fallbacks.
- Embedding real customer data or real secrets in docs/test reports.
- Release gates silently treating FAIL/BLOCKED as PASS to meet deadlines.

### 35.2. Two-Team Cross-Review Protocol

Team A acts as test-plan author; Team B acts as reviewer. Reviewers pick three high-impact invariants, walk **asset → threat → control → test → oracle → evidence**, and attempt to find an untested bypass path. Then swap roles and revise matrices. Constructive feedback cites **specific paths and missing evidence**, never vague "add more security tests."

## 36. Pre-Submission Test Plan Checklist

- [ ] Accurately captured topic, scope, features, changes, and lab assumptions.
- [ ] Component and trust-boundary diagrams cover API, worker, queue, DB, storage, KMS, and audit.
- [ ] Asset table documents impacts and risk-based priorities.
- [ ] Invariants cover least privilege, secure defaults, defense in depth, fail secure, and trust boundaries.
- [ ] Attack-surface reduction controls cover IAM, networking, secrets, inputs, and CI where applicable.
- [ ] Each invariant states actor/action/resource/conditions and enforcement point.
- [ ] Never conflates available quota with access permission.
- [ ] Includes both positive controls and negative tests to avoid false PASSes from blocking everything.
- [ ] Tests cross-tenant read/edit/export, spoofed IDs, roles, headers, and bad tokens.
- [ ] Tests direct API/service calls, batch/legacy paths, and async messages.
- [ ] Runtime IAM/DB/KMS verified using actual task-scoped identities.
- [ ] Tests secure defaults when configs/ACLs/flags are missing or invalid.
- [ ] Tests `UNKNOWN`, timeouts, partitions, and critical-dependency degradation.
- [ ] Tests revocation pre-enqueue, post-enqueue, pre-publish, and at download per contract.
- [ ] Tests duplicate events, reordering, stale caches, retries, and idempotency.
- [ ] Tests concurrency/quotas, payload bounds, and downstream resource limits.
- [ ] Tests sensitive data across responses, logs, traces, DLQs, and backups within scope.
- [ ] Tests audit event origins, persistence, retention, and delete/edit restrictions.
- [ ] Tests rollbacks/recovery never escalate privileges or bypass controls.
- [ ] Every test lists preconditions, actions, expected outcomes, side-effect oracles, evidence, env, owner, priority.
- [ ] Identifies authoritative evidence sources, reliable async waits, and fixture cleanup.
- [ ] Bidirectional traceability matrix leaves zero blocking invariants uncovered.
- [ ] Uses `PLANNED/READY/PASS/FAIL/BLOCKED/INCONCLUSIVE` properly.
- [ ] Defines execution phases, release gates, flaky-test handling, and exception owners.
- [ ] Includes at least one synthetic finding report, fix, and closure criteria.
- [ ] Sensitive evidence redacted; zero customer/production credentials present.
- [ ] Unverified limits stated plainly rather than extrapolating staging passes to production.

## 37. Key Takeaways

**A test plan for secure design principles is not a checklist saying "test login, test API, test errors."** It is a map connecting architectural decisions to protected assets, attack paths, concrete invariants, and **proof that forbidden outcomes never occurred**. Least privilege demands checking effective user and workload rights; secure defaults require testing missing configs; defense in depth requires testing bypasses; fail secure requires timeouts/partitions; trust boundaries require spoofed inputs/identities; attack-surface reduction requires negative API, secret, IAM, and network tests.

In distributed systems, the trickiest bugs hide in the gaps between moments: permissions revoked after job creation, queues redelivering messages, unrevoked tokens still active, audits not yet persisted durably, or rollbacks restoring old configs. Consequently, high-quality test plans require **oracles at execution points, event-ordering control, evidence from authoritative sources, and explicit release criteria**.

When submitting, learners need not claim they tested a real system. The real deliverable is a plan detailed enough that an engineering team **knows exactly what to run, when to PASS, when to block release, and what evidence remains missing**. That is how secure design principles evolve from promises on paper into engineering criteria verifiable across every change.
