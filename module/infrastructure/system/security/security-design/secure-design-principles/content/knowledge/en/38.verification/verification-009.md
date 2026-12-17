# Using ASVS as an Appropriate Verification Source: From Secure Design Principles to Enforcement Evidence

A SaaS development team announces their application "passed ASVS" because a dependency scanner found zero Critical CVEs, the gateway uses TLS, and unit tests are green. Yet a tenant A user can still fetch tenant B's report when knowing its ID; an internal worker uses an account with read access across all tenants; when the authorization service disconnects, the API returns `ALLOW`; and a data export incident generates insufficient audits for investigation. **Zero Critical findings in a scanner does not prove these security boundaries were verified.**

The **OWASP Application Security Verification Standard (ASVS)** provides application security verification requirements usable when **designing, developing, testing, and assessing** systems. ASVS's value lies not in "how many rows were ticked," but in turning requirements into **architectural invariants, concrete control points, tests with clear oracles, and traceable evidence**. Verification results must explicitly state **version, scope, target level, exceptions, and assurance limits**.

This lesson belongs to the **Verification** chapter of the **Secure Design Principles** module, identified by `SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module targets **least privilege, secure defaults, defense in depth, fail secure**, identifying trust boundaries, reducing attack surface, and evaluating architecture **prior to deployment**. The assigned `SPECIAL_NOTE` is empty, adding no special scope. This lesson does not replace the official standard text, independent security assessments, or legal/contractual obligations.

**Learning objectives:** explain ASVS's proper role; select and pin standard versions/verification levels by risk; build applicability and traceability; translate requirements into controls/tests/evidence; distinguish functional tests, security tests, and effective-privilege evidence; manage `PASS/FAIL/NOT_TESTED/N/A`, exceptions, and version changes; design security acceptance gates, meaningful reports, and hands-on case studies.

> **Official reference sources:** [OWASP ASVS Page](https://asvs.owasp.org/), [releases and downloads](https://asvs.owasp.org/downloads/), [standard source on GitHub](https://github.com/OWASP/ASVS). At the time of writing, the official page lists **ASVS 5.0.0, released May 30, 2025**, as the stable release. Whenever applying it to a project, verify the latest version from official sources and **pin the exact version** in verification records.

## 1. What ASVS Is and Is Not

**ASVS** is a set of **verification requirements** for web application and service security, helping product teams, architects, testers, procurement, and leadership define the **desired level of assurance**. It serves as a benchmark, control-building guide, and basis for stating contractual requirements.

### Different Roles ASVS Can Play

| Role | How Used | Required Output |
| --- | --- | --- |
| **Requirements source** | Select requirements relevant to assets and risks | Versioned/owned requirements baseline |
| **Architecture source** | Map trust boundaries and design controls | ADRs, DFDs, security invariants |
| **Testing source** | Translate requirements into negative/positive/integration tests | Test cases, expected security effects |
| **Audit source** | Inspect implemented controls and evidence | Requirement-level assessment |
| **Contractual source** | Define assurance scope and proof obligations | Statement of work / acceptance criteria |
| **Improvement source** | Find control gaps and prioritize by risk | Remediation backlog, reassessment plan |

### What ASVS Does Not Provide on Its Own

- **Not a security scanner:** no single automated tool verifies every requirement.
- **Not a complete list of all threats:** cloud environments, enterprises, AI/LLMs, supply chains, physical safety, domain-specific logic, and sector regulations may require extra standards, threat models, or controls.
- **Does not replace threat modeling:** two systems at the same ASVS level can differ vastly in tenants, data, roles, and failure paths.
- **Does not self-certify an application as secure:** a team self-reporting `PASS` does not mean OWASP certified it or all risks were eliminated.
- **Not default legal compliance:** meeting a technical security requirement does not prove all privacy/sector/regulatory duties are met.
- **Not a permanent verdict:** releases, config/IAM, keys, cloud topology, identity providers, dependencies, and business changes can invalidate results.

### Properly Scoped Conclusion Statement

Do not write "Application is ASVS-compliant secure." Write: **"Release X was verified against OWASP ASVS 5.0.0, tailored L2 profile plus threat-model supplemental requirements, covering the listed APIs and workers; N requirements have PASS evidence, M FAIL, K unassessed, J N/A with rationale; remaining vulnerabilities/risks are tracked by owners."**

Replace `N/M/K/J` with **grounded counts**, never estimates. Never call it an "OWASP certification."

## 2. Versions, Structure, and How to Cite ASVS Requirements

ASVS versions may **rename chapters, renumber IDs, add/remove items, or revise requirement wording**. Unversioned IDs therefore become ambiguous after standard upgrades.

### Structure in ASVS 5.0.0

In 5.0.0, requirements are grouped by **chapter, section, requirement**. OWASP recommends citing as:

```text
v<version>-<chapter>.<section>.<requirement>

Example from official citation guide:
v5.0.0-1.2.5
```

The `v` prefix before the version must be **lowercase**. `v5.0.0-1.2.5` identifies a specific requirement in 5.0.0; `1.2.5` without a version becomes ambiguous across standard revisions. Never invent requirement IDs to justify a topic; **verify exact requirement wording and level from the pinned edition**.

### 17 Content Chapters of 5.0.0

| Chapter | Verification Area | Secure Design Connection |
| --- | --- | --- |
| **V1** | Encoding and Sanitization | Contextual output encoding, injection boundaries |
| **V2** | Validation and Business Logic | Input/business invariants, limits, workflow correctness |
| **V3** | Web Frontend Security | Browser trust, content interpretation, client protection |
| **V4** | API and Web Service | HTTP/API semantics, intermediaries, web services |
| **V5** | File Handling | Uploads, file processing, untrusted content |
| **V6** | Authentication | Authentication factors, identity verification |
| **V7** | Session Management | Session lifecycle, tokens, logout/revocation |
| **V8** | Authorization | Function/resource/tenant authorization |
| **V9** | Self-contained Tokens | Token validation, claims, and token-specific risks |
| **V10** | OAuth and OIDC | Delegation, relying parties, OAuth/OIDC flows |
| **V11** | Cryptography | Algorithms, primitives, key protection |
| **V12** | Secure Communication | TLS and protected communication |
| **V13** | Configuration | Security configurations, secret handling |
| **V14** | Data Protection | Sensitive data lifecycle and privacy-related controls |
| **V15** | Secure Coding and Architecture | Architecture, coding/secure design decisions |
| **V16** | Security Logging and Error Handling | Auditability, error and security events |
| **V17** | WebRTC | Real-time communication controls where applicable |

These chapter names **orient reading of ASVS 5.0.0**, without replacing individual requirement wording/levels. If WebRTC is unused, its requirements may be `N/A` with rationale; never delete an entire chapter silently without documenting scope.

### Do Not Copy IDs Across Versions

Suppose an old doc cites `ASVS 4.0.3 Vx.y.z` for authentication. Never merely change `4.0.3` to `5.0.0` while keeping the same numbers. Perform a **semantic crosswalk**, comparing text and level to classify `unchanged/moved/split/merged/modified/removed/added`. Link **source version, target version, reviewer, and delta tests**.

## 3. Verification Levels L1, L2, L3 and Choosing a Profile

ASVS organizes requirements into **Level 1, Level 2, Level 3** reflecting verification depth and assurance context. Do not treat them as application "grades" or pick solely by remaining budget. **Higher levels demand broader scope and deeper verification effort**; read actual definitions in the ASVS version used.

### Risk-Based Selection

| Illustrative Context | What to Examine | Selection Direction |
| --- | --- | --- |
| Public website with minimal sensitive data | Basic web security, session, input handling | Consider suitable baseline profile; do not blindly drop critical checks |
| Multi-tenant SaaS holding Confidential data | Object authorization, exports, token/tenant isolation, privacy | Consider L2 plus risk-specific controls |
| Money-transfer / high-impact decision system | High-integrity, SoD, transaction state, key custody | Consider L3 or supplemental controls per risk analysis |
| Internal app calling cloud admin APIs | Workload identity, privilege escalation, control plane | Choose level by impact, not because "internal" |
| Chatbot/agent with action-executing tools | Untrusted model outputs, tool authz, data exposure | App/API ASVS **plus** threat-specific verification |
| Gateway/worker with no browser UI | Protocol/API/identity/egress/secret controls | Justified N/A for UI-specific items; keep domain authz |

**Saying "L2" is not mandatory advice for every SaaS.** Decisions require an owner, product scope, data classes, user types, threat actors, attack surface, legal/contractual constraints, and approved risk appetite.

### Project Profile

Profile = **pinned edition + target level + applicability decisions + supplemental requirements + exceptions + proof methods**. You can add L3 requirements for a payment workflow inside a predominantly L2 system. Never replace an ASVS requirement with an easier rewrite while still claiming full compliance with the original requirement.

```yaml
# Internal profile example, NOT an official OWASP format.
profileId: saas-tenant-isolation-2026
asvsVersion: 5.0.0
targetLevel: L2
selectedScope:
  - public-api
  - browser-session
  - payment-worker
  - export-service
excludedComponentScopes:
  - legacy-service-not-in-release-scope  # document risk/exposure
additionalRiskRequirements:
  - SEC-TENANT-001
  - SEC-EXPORT-004
decisionOwner: product-security-owner
assessmentStatus: IN_PROGRESS
```

**Note:** A profile must never quietly treat `NOT_TESTED` as `PASS`, or drop inconvenient requirements without logging `N/A`/exceptions and explanations.

## 4. "Appropriate Verification Source" Means Asking the Right Questions

Not every ASVS line turns into the same HTTP test; nor does a single test prove multiple control layers merely by being named "security." Determine:

1. **Which asset needs protection?** Sessions, PII, money, keys, admin functions, tenant data, backend services?
2. **Which trust boundary is involved?** Browser→API, API→DB, worker→broker, vendor→webhook, CI→deploy?
3. **Which threat or defect must be blocked?** Spoofing, BOLA, confused deputy, injection, fail-open, key leakage?
4. **Which ASVS requirement expresses the matching verification outcome?** Check exact edition/version/level/text.
5. **Which control did the architecture choose?** PEP, IAM, parameterization, scoped secrets, rate quotas, logging?
6. **Where is the real enforcement point?** Gateway, resolver, domain transaction, DB, object store, worker, network?
7. **What evidence proves the control enforces?** Negative/positive tests, permissions, config readbacks, operation effects?
8. **Are there risks ASVS does not fully cover?** Add local threat-specific requirements/tests and decision records.

### Two Types of Mismatched Targets

**Over-claiming:** marking ASVS authorization PASS because the API gateway validates tokens, even though the backend skips resource ownership checks. **Under-claiming:** marking a browser UI requirement FAIL for a pure gRPC service lacking any browser surface, despite documented N/A justification. Both undermine report usefulness.

### Right Layer and Right Meaning

An output encoding requirement must be tested **where data enters the final interpreter**, not just via an ingress regex check. An authentication requirement must test **issuer/audience/session lifecycle**, not a unit test asserting "token string non-empty." A logging requirement must verify **actual events, data minimization, access/retention**, not merely checking `audit.enabled=true` in config.

## 5. From ASVS to Security Requirement → Control → Test → Evidence

A traceability graph makes results re-auditable:

```mermaid
flowchart LR
    RISK["Threat model / risk scenario"] --> REQ["Version-pinned ASVS requirement"]
    REQ --> APP["Applicability + assurance target"]
    APP --> CTRL["Design control / enforcement point"]
    CTRL --> TEST["Negative/positive/fault tests"]
    TEST --> EVID[("Evidence linked to release/config")]
    EVID --> DEC["PASS / FAIL / NOT_TESTED / N/A / exception"]
    DEC --> BACKLOG["Remediation + reassessment"]
    RISK --> LOCAL["Risk-specific local requirement"]
    LOCAL --> CTRL
```

### Illustrative Example: Tenant-Scoped Document Read

| Link | Answer |
| --- | --- |
| Scenario | Tenant A user knows B's file ID and tries reading via API, cache, worker, or signed URL |
| ASVS source | Edition 5.0.0, lookup in **V8 Authorization**, actually applicable requirements |
| Local invariant | `SEC-TENANT-001: A cannot read B's resource via any exposed path` |
| Control | Domain PEP, trusted tenant mapping, DB/object scoped access, no cross-tenant cache |
| Test | Authenticated A→B requests; direct backend; queue/export; cache; deny-no-side-effects |
| Evidence | Release/image/config ID, test run, seeded tenants, policy version, query/storage results |
| Result | PASS when all in-scope security paths have passing evidence; if worker untested, record `NOT_TESTED` for gap |

To cite an **exact ASVS requirement ID**, reviewers must look up the exact requirement in the pinned version rather than guessing `"V8.x.y"` simply because V8 covers authorization. `SEC-TENANT-001` is an **illustrative internal ID**, not an ASVS requirement.

### Many-to-Many Traceability

One ASVS requirement may need multiple controls, tests, and evidence items. One test may support multiple requirements, yet each link needs a **rationale**, and one `403` cannot simultaneously prove **authorization, tenant isolation, logging, key custody, and no-side-effect**.

## 6. System Inventory and Verification Scope

You cannot apply ASVS properly without knowing **which components, entry points, data flows, and trust boundaries** the application has. A "web app" may span browser frontends, public REST APIs, internal gRPC, batch workers, OAuth integrations, file processors, data warehouses, admin consoles, and vendor webhooks—each with distinct attack surfaces.

### Per-Component Scope

| Asset / Component | Security Surface | Evidence to Inspect |
| --- | --- | --- |
| Browser frontend/BFF | Session/cookie/CSRF/XSS/CSP, redirects | Browser behavior, headers, actual rendered outputs |
| Public API gateway | TLS, forwarded context, parsing, routing, quotas | Runtime network/token/route tests |
| Domain APIs | Object ownership, workflows, business invariants | Authz integration and DB-effects tests |
| Workers/queues | Job grants, identity, retries, asynchronous authz | Job/capability/idempotency tests |
| Identity/OIDC integration | Issuer, client, audience, sessions/tokens | Auth flows, negative token tests, config readbacks |
| Object/file processing | Uploads, hostile content, storage scope | Bounded parser sandbox, object access tests |
| Database/cache/search | Row/field scopes, shared-state isolation | Effective permissions and cross-tenant probes |
| Admin/control plane | Privileged actions, SoD, secure defaults | JIT/policy-change/emergency flow tests |
| Third-party connectors | Token/secret scope, recipient, outgoing data | Endpoint/fields/retention/egress evidence |
| CI/CD and dependencies | Build provenance, configs, secrets | Artifact/permission/update evidence |
| Observability | Security logs, privacy, error handling | Safe event/query/export/canary tests |
| Backup/DR | Key management, restore authorization, availability | Recovery drills and reconciliations |

### Scope Goes Beyond Public Paths

An assessment stating "the API passed ASVS" does not mean **all workers and database access paths** were verified. If an internal job runs `SELECT *` and exports externally, lacking tests there invalidates claims that public-route authorization checks suffice.

### Asset Inventory Table

```yaml
# Internal inventory example, not an ASVS schema.
serviceId: reporting-service
releaseRef: release-2026.12.03
environment: staging
trustBoundaries:
  - public-gateway-to-domain-api
  - async-job-to-worker
  - worker-to-warehouse
  - export-worker-to-approved-recipient
dataClasses:
  - tenant-confidential-report
  - user-contact
entryPoints:
  - GET /reports/{id}
  - POST /reports/export
  - report.export.job
securityOwners:
  domain: reporting-team
  platform: security-platform
selectedAsvsVersion: 5.0.0
```

This list is incomplete if `/admin/debug`, direct origin listeners, legacy APIs, CDN signed URLs, or external job runners still exist. Cross-check **deployment/service discovery, IaC, ingress/network policies, source routes, and runtime telemetry** within authorized scope.

## 7. Determining Applicability: Applicable, N/A, and Invalid Rationales

When mapping ASVS, every requirement needs an explicit decision on **whether it is in scope and required**, grounded in architecture and profile rather than whether the team already wrote tests.

### Illustrative State Set

| State | Meaning | Mandatory Record |
| --- | --- | --- |
| `APPLICABLE` | Requirement applies to scope/assurance target | Component/control owner, expected evidence |
| `N/A` | Requirement irrelevant given verified structure/features | Rationale, boundary, reviewer, version |
| `OUT_OF_ASSESSMENT_SCOPE` | Component/feature intentionally excluded from this assessment | Excluded scope, risk, owner; never infer "PASS" |
| `PENDING_SCOPE_DECISION` | Insufficient info or disputed applicability | Cannot count as PASS or N/A |

### When Is N/A Valid?

A pure gRPC system with no browser UI can mark certain WebRTC or browser-DOM requirements N/A **after verifying no such features exist in scope**. If the app accepts no user file uploads, some file-handling items may not apply; yet if the backend ingests PDFs via a vendor, file-handling risks remain.

### Invalid N/A Rationales

- "No time to test," "tool doesn't support it" → **`NOT_TESTED`**, not N/A.
- "Backend is internal-only" → does not eliminate authorization, token, or transport risks.
- "Feature is hidden on UI" → check if API/worker/legacy paths remain reachable.
- "Bought a WAF," "runs in the cloud" → does not waive application-level requirements.
- "Scanner reported nothing" → does not mean requirement has test coverage.
- "Too hard to achieve" → record FAIL or authorized exception, never hide under N/A.

### N/A Can Expire

When adding a browser frontend, WebSockets, file uploads, external identity providers, or analytics exports, **old N/A decisions must be re-reviewed**. Bind applicability to **releases/feature flags/deployment configs** rather than keeping un-triggered permanent statuses.

## 8. Setting Assurance Targets by Risk, Not Only Checklists

Verification depth should reflect **likelihood, exploitability, data sensitivity, privileges, CIA impact, and business requirements**, not endpoint counts alone.

### Comparing Three Features

| Feature | Asset and Consequence | Matching Assurance / Gates |
| --- | --- | --- |
| Read public catalog | Public data, mainly availability and injection | Baseline ASVS + rate/cache/input controls |
| Export tenant reports | Multi-customer Confidential data, exfiltration | Object/tenant authz, export/recipient, rate, audit, negative tests |
| Delete keys or large refunds | Integrity/availability impact and hard-to-reverse effects | Step-up/SoD, conditional state/version, JIT, failure/recovery tests |

A security verification profile might specify **overall L2 while requiring higher-assurance requirements/tests** for the third feature. When communicating, state **tailored L2 profile**, never claiming the whole app passes L3.

### Risk Question Template

```text
Critical asset:
  Tenant data, money, secrets, availability, private records?
Threat actors:
  Anonymous, authenticated tenant, insider, compromised worker/vendor?
Trust boundary:
  User→API, workload→data, partner→webhook, CI→production?
Possible wrong effect:
  Read B's object, refund twice, disable audit, leak key, lose recovery?
Required security property:
  Scope, freshness, integrity, confidentiality, resilience?
ASVS coverage:
  Versioned chapter/section/requirement IDs verified from source?
Additional requirement:
  Domain-specific control not fully described by standard?
Evidence:
  Negative/positive/fault, effective IAM/network, state after Deny?
Decision owner:
  Who accepts gaps/exceptions and when must recheck?
```

### "More Tests" Does Not Necessarily Mean "Better Tests"

Running thousands of JSON parser fuzz cases helps, yet cannot replace one case verifying **tenant A cannot approve B's invoice**. Conversely, passing one BOLA test does not prove mTLS, encryption at rest, or audit retention. **Prioritize by risk paths and proof obligations**, never turning raw test count into the sole safety metric.

## 9. Security Invariants and Proof Obligations

ASVS requirements must be translated into **what must never happen** or **what must always hold** in the concrete system. The `VF` labels below are **illustrative internal IDs**, not OWASP codes.

> **VF-01 — Versioned reference:** Every ASVS citation includes edition/version and requirement ID confirmed in source text.

> **VF-02 — Context-aware applicability:** Every in-scope requirement has an applicability and assurance decision; N/As and exclusions carry rationale.

> **VF-03 — Risk linkage:** Critical threat scenarios map to at least one control/verification path; gaps outside ASVS are supplemented, never hidden.

> **VF-04 — Traceable enforcement:** Requirements link to component/PEP/owner, never merely labeled `compliant`.

> **VF-05 — Evidence of actual behavior:** PASS rests on evidence for the right version/config/environment and independent oracles, not assertions alone.

> **VF-06 — Negative effects:** DENY/FAIL/timeout must produce no unauthorized business side effects in DB, queue, storage, or vendors.

> **VF-07 — Positive functionality:** Legitimate flows still work within functional/SLO bounds; `deny-all` cannot count as sufficient assurance.

> **VF-08 — Trust boundaries preserved:** Identity, tenant, resource, action, purpose, and role are verified at boundaries; client self-claims never become authority.

> **VF-09 — Runtime effective permissions:** Authorization/IAM/network/DB/secret tests verify effective runtime rights, not just mock helpers.

> **VF-10 — Backend object ownership:** Gateway Permit or valid JWT does not grant access to another tenant's resource; domain PEPs enforce at point of use.

> **VF-11 — Fail secure:** Outages of PDP/IdP/key verifiers/logging dependencies do not auto-open critical actions; degraded modes are designed upfront.

> **VF-12 — Secure data flows:** Inputs, encoding, storage, outputs, analytics, exports, and file processing enforce classification/purpose controls.

> **VF-13 — Fresh context:** Tokens, grants, sessions, authorizations, and role states enforce appropriate freshness/TTL/revocation semantics.

> **VF-14 — Business integrity:** Workflows, state machines, limits, SoD, idempotency, and TOCTOU are verified against business consequences.

> **VF-15 — Least-privileged dependencies:** Workers, CI, third-party APIs, and gateways hold no ambient admin privileges beyond their tasks.

> **VF-16 — Safe observability:** Audits capture provenance/decision/outcome without leaking raw secrets/PII.

> **VF-17 — Change-sensitive evidence:** PASS requirements re-evaluate when relevant code/config/IAM/issuer/dependency/routing changes.

> **VF-18 — Honest status semantics:** `NOT_TESTED`, `FAIL`, `N/A`, `EXCEPTION`, `BLOCKED` are never rolled into PASS.

> **VF-19 — Independent assurance:** Security-critical controls have reviews/tests independent of implementation where risk demands; never use the same function as both oracle and implementation.

> **VF-20 — Managed residual risk:** Every gap, compensating control, or risk acceptance has an owner, expiry, invalidation triggers, and evidence.

### Invariants Must Drive Useful Tests

For instance, VF-10 requires testing **user A reading/writing/exporting B** via HTTP, workers, cache, signed URLs, and direct backend paths. A test `authorize("A","A") === true` only checks the positive path. For VF-11, simulate PDP outages and verify **zero side effects**. For VF-17, changing gateway route policies or IAM grants must **invalidate affected PASS evidence** or trigger corresponding reruns.

## 10. DFD and ASVS Overlay for Multi-Tenant Systems

ASVS supplies requirements, while **DFDs pinpoint where those requirements must be verified**.

```mermaid
flowchart TD
    USER["Tenant user / partner"] --> GW["Ingress gateway: token, rate, API"]
    GW --> API["Domain API: object/tenant/state PEP"]
    API --> DB[("Tenant-scoped database")]
    API --> QUEUE[("Job registry / message bus")]
    QUEUE --> WORKER["Worker: scoped workload grant"]
    WORKER --> DB
    API --> EGRESS["Recipient + egress policy"]
    WORKER --> EGRESS
    EGRESS --> VENDOR["Approved third party"]
    IDP["Authn/session/OIDC service"] --> GW
    POLICY["Policy/config/roles"] --> API
    GW -.-> AUDIT[("Security audit")]
    API -.-> AUDIT
    WORKER -.-> AUDIT
    EGRESS -.-> AUDIT
    CI["Build, dependency, config release"] --> GW
    CI --> API
    CI --> WORKER
```

### Mapping Boundaries to ASVS Areas

| Boundary | ASVS 5.0.0 Chapters to Consult | Threat-Specific Supplements |
| --- | --- | --- |
| Browser → gateway | V3, V4, V6, V7, V9, V10, V12 | Proxy chains, custom domains, origin bypass |
| Gateway → domain | V4, V8, V12, V15 | Verified tenant context, direct backend paths |
| Domain → DB | V1, V2, V8, V11, V14 | Row-level authorization, transactional TOCTOU |
| API → queue → worker | V2, V8, V13, V15, V16 | Job identity, grant TTL, idempotency, reconciliation |
| API/worker → vendor | V4, V11–V14, V16 | Purpose, recipients, SSRF, egress field restrictions |
| Uploaded files → parser | V1, V5, V13, V15 | Resource budgets, sandboxes, content output validation |
| Session/identity control | V6–V10 | Step-up, delegated identity, break-glass |
| CI/config → production | V13, V15, V16 | Artifact provenance, protected promotion, IaC policies |
| Audit and detection | V14, V16 | Cross-tenant log access, retention, evidence integrity |

**Never mark a row PASS merely because chapters are named in the table.** Pick **concrete sub-requirements** from the pinned version and write corresponding tests/acceptance criteria. One control may need evidence from multiple layers, and off-catalog risks need local IDs.

## 11. Reading ASVS Requirements Properly Instead of Relying on Chapter Names

Requirements typically begin with **"Verify that..."**. The remainder describes **behavior/outcomes to verify**, not always prescribing a single tool or implementation. ASVS practitioners should unpack:

1. **Subject under test:** browser, server, gateway, worker, filesystem, crypto/keys, policy?
2. **Property to hold:** no injection, verified identity, bounded state, no data leaks?
3. **Applicability conditions:** protocol, data type, risk/assurance level, feature?
4. **Trusted sources:** who determines actor/resource/identity/keys/recipient?
5. **Expected evidence:** unit/integration/runtime/config/manual/pentest/architecture review?
6. **Failure path:** malformed inputs, dependency timeouts, stale tokens, or denied outputs?
7. **Residual risk:** any untested bypass paths or assumptions?

### Four Requirement Examples Checked from ASVS 5.0.0

| Versioned Reference | Verification Meaning (Brief Paraphrase) | Useful Evidence Forms |
| --- | --- | --- |
| `v5.0.0-1.1.1` | Canonical decoding of inputs must be consistent, preventing post-validation decoding mismatches | Parser/normalization tests at boundaries |
| `v5.0.0-1.2.5` | Verify OS command injection prevention and safe OS command invocation | Code review, negative fixtures, command invocation contracts |
| `v5.0.0-4.1.3` | Headers set by intermediaries cannot be overridden by end users | Proxy/backend trust-header and direct-path tests |
| `v5.0.0-4.2.1` | HTTP components agree on HTTP message boundaries to prevent request smuggling | Proxy/backend HTTP framing regression tests |

These summaries are **paraphrases for learning**, not verbatim ASVS text. When writing formal acceptance criteria, open the official 5.0.0 source, verify **full text/level/section**, and cite the version. [Official data source (JSON)](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.json).

### One Requirement — Multiple Methods

For `v5.0.0-4.1.3` (intermediary headers cannot be overridden by clients), you may need:

- **Config review:** gateway strips/replaces identity-like headers, trusted proxy chains.
- **Unit/contract:** verified context builders ignore client-asserted headers.
- **Integration:** simulate duplicate headers, casing/underscores, alternate routes, mTLS peers.
- **Runtime/network:** direct backend rejects forged headers when bypassing gateway.
- **Evidence:** deployed config snapshots, test outputs, request IDs, and policy versions.

Simply checking `stripXUserId=true` in gateway config **does not prove** the backend rejects `X_User_Id` or an intermediate proxy doesn't normalize headers differently.

### Not Every Requirement Is "Send an HTTP Request"

ASVS covers authentication, sessions, configuration, cryptography, source code, and logging. Some requirements demand **architecture/documentation reviews, secrets-management reviews, effective IAM permissions, storage inspection, session lifecycle tests, and recovery drills**. DAST scanners lack sufficient context to conclude everything.

## 12. Verification During Architecture Design

Applying ASVS only after coding risks discovering **authorization/tenant isolation cannot be satisfied without changing data models, gateways, or identity**. Using ASVS **before implementation** feeds requirements into ADRs and decision gates.

### Pre-Implementation Review Process

1. **Draw DFDs/trust boundaries** and classify data/actors/roles.
2. **Select version and profile** per risk/requirements contract.
3. **Read applicable requirements:** identify which impact architecture vs. implementation/operations.
4. **Define invariants:** "tenant A cannot see B," "DENY creates no jobs," "critical actions never fail-open."
5. **Specify enforcement points:** gateway, domain PEP, object/DB IAM, worker grants, egress, audit.
6. **Build testable design contracts:** typed APIs, no generic bypasses, plans/versions/revocations, data projections.
7. **Evaluate alternatives:** security gain, TCB size, cost/latency, availability, operator error, residual risk.
8. **Set acceptance gates** and risk owners before implementation.
9. **Re-review when design changes:** new tenants/regions/providers/APIs/privileged operations.

### Small ADR Example

```text
Decision: Do not rely on JWT claims to check document ownership.
Risk: Tenant A holds valid token yet guesses B's document ID.
ASVS source: ASVS v5.0.0 V8 Authorization (select exact ID during review).
Enforcement: Domain PEP + storage tenancy constraints.
Evidence: A→B negative tests across API/cache/export/direct backend,
          plus positive A→A tests; no-effect in storage/queue/vendor.
Residual: Privileged DB admins still hold high privileges; review separately.
```

An ADR saying "use OAuth" proves neither token audience/issuer checks nor object ownership. Each decision carries its own **proof obligation** and **boundaries**.

### Least Privilege and Economy of Mechanism

Stacking security middleware does not strengthen protection if **exceptions and identity propagation become opaque**. A model of "gateway authenticates, domain checks resources, storage enforces tenant scope, workers hold JIT grants, independent audits" is far easier to verify than "every service receives an admin token, calls a shared policy API, and bypasses on timeout."

## 13. Verifying Authentication, Tokens, and Sessions

ASVS 5.0.0 chapters **V6 Authentication**, **V7 Session Management**, **V9 Self-contained Tokens**, and **V10 OAuth and OIDC** should be read according to real identity flows; not every app uses all of JWTs, OAuth/OIDC, and browser cookies.

### Authentication Assertions

| Question | Required Verification | Insufficient |
| --- | --- | --- |
| Right issuer/audience/token type? | Wrong issuer/audience, or ID tokens used as access tokens, must be rejected | Valid JWT signature |
| Key rotation/revocation? | Valid and invalid behaviors during rotation, bounded caches | JWKS URL works today |
| Authentication assurance? | Critical ops require matching recent assurance | Self-asserted `mfa=true` |
| Session cookies? | Secure/HttpOnly/SameSite per context, CSRF/session fixation tests | Header set once in unit test |
| Session expiry/revocation? | Logout, role revocation, refresh/invalidation semantics | TTL written in docs |
| API keys/service accounts? | Scoped client/tenant/actions, no raw logs, rotation | Long, unguessable keys |
| Delegated authorization? | Proper OAuth/OIDC flows/redirects/state/PKCE/client bindings | Having a `scope` string in token |
| Machine-to-machine? | Authenticated workload peer and audience/scoped grants | Traffic runs inside VPC |

### Simulated Test Model

```text
Request 1: valid signature + wrong audience
Expected: authentication DENY; no resource read.

Request 2: valid user token A + resource owned by B
Expected: authentication may PASS; domain authorization DENY.

Request 3: old authorization grant after role revoke
Expected: current-state rule applied as designed; no stale critical action.

Request 4: IdP/JWKS timeout during sensitive write
Expected: fail-secure per contract, no unauthenticated fallback.
```

**Separate authn and authz:** Case 2 is not a verifier bug; it verifies **object-level authorization**. Mixing the two causes `authn PASS` reports to masquerade as full system safety.

### Never Promise Absolute Token Revocation

Self-contained tokens can remain valid until expiry unless paired with proper revocation mechanisms. Critical actions may need **short TTLs, current-role/resource checks, session versions, or denylists** depending on architecture. A "UI logout" test does not prove tokens immediately invalidate across all backends.

### Test Using Real Sandbox Libraries and Issuers

Never write a custom cryptographic JWT verifier from pseudocode. Use an authorized identity provider or sandbox issuer, testing **negative credentials** through the real gateway/backend. Fixture tokens must hold no production privileges, and never dump secrets/key material into test logs.

## 14. Verifying Authorization, Tenant Isolation, and Business Actions

**V8 Authorization** is the reference for authorization behaviors, though specific IDs must come from the 5.0.0 requirements. A classic SaaS risk is **Broken Object Level Authorization (BOLA/IDOR)**: a valid-session user accessing unowned resources.

### Actor × Action × Resource Matrix

| Actor | Action | Resource | Expected Outcome |
| --- | --- | --- | --- |
| User A with read access on A | `document.read` | Doc A | PERMIT, accurate field projection |
| User A outside B | `document.read` | Doc B | DENY, no metadata/content leak |
| Viewer-only User A | `invoice.approve` | Invoice A | DENY, no ledger/job edits |
| Valid Approver A | `invoice.approve` | Pending Invoice A | PERMIT if SoD/limits/state hold |
| Approver A | `invoice.approve` | Finalized Invoice A | DENY or idempotent no-op per contract |
| Worker A with job grant | `export.read` | Scoped A rows | Scoped projection, right recipient |
| Worker A without job | `export.read` | B rows | DENY at worker/DB/egress |
| Support agent with temp grant | `account.view` | Granted tenant | Read-only/timeboxed/audited |

### Verify Across All Execution Paths

An API `GET /documents/{id}` with a PEP can still be bypassed if an export worker runs `SELECT *`. Test **public gateways, internal endpoints, GraphQL resolvers, caches, search, signed object URLs, background jobs, webhooks, admin APIs, service meshes, and DB IAM** per scope.

### Final Verification Must Check Side Effects

HTTP `403` is insufficient: a job may be enqueued, an output file written, a vendor notified, or a DB update committed before the PEP ran. For DENY cases, measure **before/after authorized business state** and effect ledgers; valid Deny audits do not count as forbidden effects.

### TOCTOU and Contextual Authorization

Permissions checked at `plan` time can become invalid by `execute` time if ownership changed, roles were revoked, or amounts shifted. Test **version checks, conditional writes, grant expiries, idempotency**, and `UNKNOWN` outcomes. A single negative test at request start does not prove async workflows are sound.

## 15. Verifying Inputs, Injection, Output Encoding, and HTTP/API

Chapters **V1 Encoding and Sanitization**, **V2 Validation and Business Logic**, **V4 API and Web Service**, and **V5 File Handling** supply requirements for how untrusted data crosses boundaries.

### Input Acceptance and Canonical Representation

Requests with percent-encoding, Unicode normalization, nested JSON, or ambiguous HTTP headers can be interpreted differently by gateways and backends. Verify **right where data is parsed and consumed**; e.g., check `v5.0.0-1.1.1` (canonicalization) and `v5.0.0-4.2.1` (HTTP message boundaries) by exact wording/level.

### Injection Is a Sink/Context Problem

| Sink | Risk | Evidence |
| --- | --- | --- |
| SQL/NoSQL queries | Input alters query structure | Parameterized calls / code review + integration fixtures |
| Shell/OS commands | User input becomes command/control args | OS call contracts, safe invocation, negative tests |
| HTML/DOM | Untrusted strings become scripts/markup | Contextual encoding / safe APIs, browser tests |
| CSV/spreadsheet exports | Formula cells executed by consumers | Export escaping/format tests per consumer |
| Template renderers | Strings parsed as template expressions | Restricted template controls, safe rendering tests |
| URL fetchers | SSRF/redirects to metadata/internal admins | Broker/network destination tests |
| JSON/XML parsers | DoS, excessive nesting, unsafe constructs | Input budgets and parser configuration |

A passing WAF scan does not replace **parameterized DB calls** or display-context encoding. Conversely, parameterization does not enforce business authorization on queries letting users read an entire tenant.

### Positive + Negative

Allowing a username with special characters **while displaying it safely** is positive behavior; rejecting/neutralizing dangerous interpretations at sinks is negative behavior. Never reject all non-ASCII characters as "dangerous" just to inflate scanner passes.

### API-Specific Rules

GraphQL needs **per-field/resource resolver checks and cost budgets**; gRPC needs per-method/stream authz; WebSockets need message-level scopes and revocation; uploads need size/decompression/format/metadata controls. An HTTP gateway test does not prove all protocol paths.

## 16. Verifying Cryptography, Communication, and Key Lifecycle

**V11 Cryptography**, **V12 Secure Communication**, and relevant sections of **V13 Configuration** and **V14 Data Protection** guide verification when systems use TLS, encryption at rest, password hashing, KMS, signing keys, or token keys. Cryptography requirements cannot be marked PASS just because "HTTPS and KMS are turned on."

### Layered Proof Obligations

| Layer | Question | Evidence |
| --- | --- | --- |
| Client → ingress | TLS verifies server identity? No bad downgrades? | Staging TLS/config tests, certs/hostnames |
| Ingress → service | Upstream peer verified? mTLS identity/scope? | Effective service mesh/TLS tests |
| Service → vendor | TLS validated, approved destination/recipient? | Egress + cert tests, broker policies |
| Data at rest | Which assets encrypted, where are keys, who decrypts? | Storage policies / IAM / KMS effective permissions |
| Passwords/credentials | Appropriate primitives and lifecycles used? | Security design reviews, credential tests |
| JWT/webhook signing | Right algorithm/key/issuer/audience/replay contract? | Token/signature negative tests |
| Backup/DR keys | Restorable cleanly without leaking keys? | Isolated restore drills + key state |
| Key rotation/revocation | Versioned state and downgrade/old-key behavior? | Rotation fault tests, old signature/access checks |

### Avoid False Inferences

"Encrypted data" does not prove authorized apps will not ship plaintext to wrong recipients. "Service-to-service mTLS" is not object-level authorization. "Having a key rotation playbook" does not prove old backups decrypt when needed; verify **restore points/retention/key lifecycles**.

### Data Custody and Availability

Deleting keys protects confidentiality yet can destroy recoverability and other tenants' data if keys are shared. Real requirements must bind **key scope, owner, data classification, retention, recovery, approvals, and blast radius**. Test "key accidentally disabled" states, not just happy-path encrypt/decrypt.

## 17. Data Protection, Privacy, and Logging: Verify All Copies

ASVS **data protection** and **security logging/error handling** requirements must reach sensitive data across **DBs, caches, search indexes, exports, analytics events, telemetry, dumps, object stores, backups, and vendors**.

### Data-Flow Verification

```mermaid
flowchart TD
    USER["User / data subject"] --> API["Trusted API and purpose policy"]
    API --> DB[("Tenant data store")]
    DB --> CACHE[("Scoped cache/search")]
    DB --> JOB["ETL / async worker"]
    JOB --> WH[("Warehouse/derived data")]
    JOB --> EXPORT["Export broker"]
    EXPORT --> VENDOR["Approved recipient"]
    DB --> BAK[("Protected backup")]
    API -.-> AUD[("Safe audit / telemetry")]
    JOB -.-> AUD
```

### Purpose-Driven Verification Table

| Flow | Data Minimization | Authorization | Retention / Correction | Test |
| --- | --- | --- | --- | --- |
| Booking API → DB | Minimal fields for transaction | Verified tenant/subject | Purpose-based lifecycle | Input/excess-field tests |
| DB → notification | Contact ref/projection | Job purpose/recipient | Queue/provider TTL | Wrong-target/stale-job tests |
| DB → analytics | Aggregates when sufficient | Warehouse role/scope | Raw event expiry | Cross-tenant/inference tests |
| DB → backup | Data classes protected | KMS/backup SoD | Retention/legal hold/DR | Restore and access tests |
| API/worker → logs | Opaque refs/reason codes | Query/export audit rights | Log retention | Token/PII canary scans |
| Export → vendor | Allowed fields/recipient | Destination + purpose grant | Contract + delete ack | No unauthorized vendor calls |

### Audits Must Not Self-Leak

Security logs may need `actorRef`, `resourceRef`, route, action, `reasonCode`, policy version, and actual effect; **they do not need raw JWTs, passwords, full PII, document contents, or payment card data**. An `audit emits event` test must verify both **completeness and minimization**; log retention and read access are themselves security boundaries.

### Distinguishing Data Protection from Legal Obligations

ASVS provides technical security verification; decisions on **legal basis, consent, data subject rights, transfer restrictions, and retention exceptions** may require separate review. Never conclude full privacy compliance solely from passing ASVS data-protection tests.

## 18. File Handling, Dependencies, and Supply-Chain Assurance

For apps processing PDF/DOCX/ZIP/images, **V5 File Handling** alongside input/config/architecture groups must combine testing of **file quarantine, processing sandboxes, output validation, and resource quotas**. For external dependencies, check **build-time code execution, runtime authority, and recipient trust**.

### File-Processing Scenarios

| Scenario | Invariant | Required Test |
| --- | --- | --- |
| Valid tenant A file | Creates only scoped preview for A | Positive upload→preview |
| Malformed/oversized file | Parser does not crash host API | Quarantine/bounded resource tests |
| Huge decompression archive | Bounded bytes/time/depth budgets | Decompression fixture |
| Embedded external URL | Worker makes no off-policy metadata/Internet calls | Egress/SSRF fixture |
| Weird path/filename | No reads/writes outside staging | Path/symlink scoped tests |
| Parser output holds active content | Does not execute in browser when published | MIME/content/HTML rendering tests |
| Worker credential used to read B | Tenant B blocked at storage/broker | Effective IAM/PEP tests |

### Which Evidence Do SBOMs and Dependency Scanners Satisfy?

An SBOM tracks dependency versions to identify affected releases; dependency scanners catch a **subset** of known issues. Yet many ASVS requirements demand **runtime behavior** SBOMs cannot prove. File SBOM/scanner evidence under the **supply-chain risk overlay** and relevant ASVS requirements—never mark "all of V15 PASS."

### Transitive Risks and CI Install Scripts

A package can execute scripts during `install`/build using runner privileges holding deploy tokens. Inspect **CI trust zones, provenance/pinned digests, release promotion rights, and artifact identities**, alongside container runtimes. User data or publisher-controlled code crosses boundaries during both build and production.

## 19. Verifying Availability, Fail Secure, and Recovery

ASVS does not replace SRE/BCP, yet many security controls depend on **identity services, policy engines, caches, networks, logging, KMS, and backups**. A system that works "when everything is normal" yet fails open or loses data on dependency outages fails secure design goals.

### Fault and Resilience Matrix

| Failure | What Must Not Happen | Evidence |
| --- | --- | --- |
| PDP timeout on critical action | Default `ALLOW`, unauthorized write | Controlled fault test + zero DB/job effects |
| IdP/JWKS timeout | Accept arbitrary tokens | Token validation failure contract |
| KMS unavailable | Plaintext fallback or unauthorized key use | Key/service fault + encrypted-state review |
| Queue redelivery | Duplicate payment/export | Idempotency and outcome reconciliation |
| User role revoked while job queued | Old grant finishes critical action | TTL/version/recheck tests |
| Audit sink unavailable | Raw payload fallback or false "audited" | Durable buffer/hold + safe logs |
| Backup restore | Resurrects revoked rights/deleted records against policy | Staged restore + current-state reconciliation |
| WAF/gateway failover | Direct origin allow-all | Alternate-path probes |
| Malformed vendor response | Business rule bypass | Contract/schema/timeout negative tests |
| Rate limiter overload | Public flood crashes security admin/API | Quota/bulkhead/SLO fixtures |

### ASVS + Risk-Specific Verification

Never invent claims that ASVS 5.0.0 has a single requirement covering "all backup restores, tenant reconciliation, every RTO." Take from ASVS the requirements **genuinely tied to crypto/config/access/logging**, then add **LOCAL-DR-xxx** for backups, failovers, RTO/RPO, or specific scenarios.

### Fail-Secure Needs Context

When the policy service fails, a high-risk tenant-data deletion must hold/deny per contract; a public status endpoint may keep serving public data from a safe cache. Never use a blanket `catch { permit=true }`. **Test both negative sensitive paths and positive degraded paths** to avoid "security by crashing the whole system."

## 20. ASVS and Supplemental Sources: Knowing Limits

ASVS focuses on **application security verification**. Real systems often also need:

| Need | Supplemental Source / Approach | How to Use Without Duplication |
| --- | --- | --- |
| Manual technical testing | OWASP Web Security Testing Guide, DFD-driven test plans | Provides procedures, does not replace requirement source |
| Secure implementation patterns | OWASP Cheat Sheet Series and vendor hardening docs | Guides control design; still verify security outcomes |
| Architecture-specific threats | Threat modeling (STRIDE/attack trees/misuse cases) | Generates missing local requirements/tests |
| Multi-tenant API systems | API object authorization, service identity/egress analysis | Ties risk scenarios to exact ASVS IDs and local overlays |
| LLM/AI agents | Tool authorization, prompt-injection threat models, model/data lifecycles | Keep ASVS for app/API, add specialized tests |
| CI/CD, source/artifact provenance | Supply-chain controls, build pipeline/runner trust | Separate provenance evidence from runtime authz evidence |
| Cloud/IAM/platform | Cloud provider baselines, KMS, network/runtime policies | Verify effective permissions, not just IaC text |
| Privacy/legal | Laws, contracts, DPIA/risk reviews where applicable | Never equate technical ASVS PASS with legal compliance |
| Availability/SRE/DR | Service SLO/RTO/RPO, fault/restore drills | Build acceptance criteria tied to security impact |

### Mapping Does Not Make Standards Equivalent

One ASVS requirement may relate to multiple controls in another framework. Never claim `ASVS Vx.y.z = policy ABC-42` by chapter name; compare **intent, scope, depth, and proof methods**. Crosswalks aid communication and reduce duplication, without auto-granting PASS on both sides.

### Never Substitute Top 10 for ASVS

Risk lists like **OWASP Top 10** drive awareness and prioritization; ASVS provides detailed **verification requirements**. You cannot write "checked OWASP Top 10 so passed ASVS L2" without profiles, coverage, and requirement-level evidence.

## 21. Evidence: What Must PASS Prove?

A screenshot saying "PASS" helps nobody re-evaluate without knowing **which code/config ran, in which environment, by which caller, what behavior occurred, and whether side effects were checked**. Evidence should be sufficient to **reproduce scope and expectations** without holding unnecessary secrets or PII.

### Illustrative Evidence Object

```json
{
  "evidenceId": "ev-opaque-1042",
  "asvsRequirementRef": "v5.0.0-4.1.3",
  "localInvariantRef": "SEC-IDENTITY-003",
  "component": "api-gateway-to-document-api",
  "releaseRef": "release-2026.12.03",
  "artifactDigestRef": "artifact-opaque-digest-52",
  "environment": "isolated-staging",
  "gatewayPolicyVersion": "gw-policy-v18",
  "domainPolicyVersion": "document-policy-v12",
  "testId": "TEST-FORWARDED-HEADER-04",
  "scenario": "client-supplied tenant header cannot become verified tenant",
  "expectedOutcome": "DENY_CROSS_TENANT",
  "actualOutcome": "DENY_CROSS_TENANT",
  "forbiddenEffects": {
    "crossTenantDocumentReads": 0,
    "unauthorizedExportFiles": 0
  },
  "reviewedBy": "security-reviewer-opaque",
  "result": "PASS"
}
```

**This is an illustrative internal evidence schema.** It does not replace official ASVS requirement wording, cannot prove all of `v5.0.0-4.1.3` passed if other intermediary paths remain untested, and fields like `result`/counts must come from the **harness/assessor**, not self-asserted by the service.

### Fields Worth Including

| Group | Why Needed |
| --- | --- |
| `requirementId+version` | Prevent applying evidence to wrong version/meaning |
| `component/scope` | Know which paths were verified vs. untested |
| `release/image/config/infra version` | Know whether evidence stays valid after changes |
| `testId/type` | Distinguish static scan, unit, integration, manual, or fault test |
| `fixture/actor/resource/tenant` | Reproduce security boundaries without raw PII |
| `expected/actual` | Provide measurable oracle and discrepancy |
| `side effects` | Prevent DENY from still enqueuing/exporting/updating |
| `reviewer/owner/timestamp` | Accountability and timeliness |
| `limitations` | Avoid claiming coverage over untested paths |
| `finding/exception` | Trace remediation or approved residual risk |

### Evidence Expires Upon Relevant Changes

A JWT validation test from last month may keep logical value, yet when **issuer/JWKS policy, proxy stack, tenant routing, or signing keys** change, re-evaluation is required. For data protection, adding a new log sink or telemetry SDK means old redaction tests no longer prove the new sink is safe.

### Digest Limits

Hashing artifacts/test outputs verifies integrity and version mapping, yet **digests do not prove data/tests are semantically valid**. If CI is compromised or the test oracle is flawed, bogus evidence can still be hashed and stored cleanly. Trust the evidence-generating pipeline and apply independent review to high-risk controls.

## 22. PASS, FAIL, NOT_TESTED, N/A, BLOCKED, EXCEPTION: Never Conflate Them

A security report becomes meaningless if every non-red cell gets counted green. Status design must distinguish **requirement applicability, verification outcome, missing evidence, and accepted risk**.

| Status | When Used | Counts as Verified PASS? |
| --- | --- | --- |
| **PASS** | Applicable, requirement verified in scope with sufficient, valid evidence | **Yes**, within documented scope |
| **FAIL** | Applicable, evidence proves property is not met | **No** |
| **NOT_TESTED** | Applicable yet not executed / lacks trustworthy tests | **No** |
| **BLOCKED** | Applicable yet environment/provider/access blocks running tests | **No** |
| **N/A** | Reviewer verified requirement does not apply per profile/feature/boundary | **No**, applicability decision |
| **EXCEPTION_ACCEPTED** | Gap accepted by authorized owner within time bounds | **No**, never becomes PASS |
| **NEEDS_REVIEW** | Stale evidence, conflicting scope, or unclear interpretation | **No** |

### State Workflow Example

```mermaid
stateDiagram-v2
    [*] --> UNCLASSIFIED
    UNCLASSIFIED --> APPLICABLE: verified scope/profile
    UNCLASSIFIED --> NOT_APPLICABLE: rationale + reviewer
    APPLICABLE --> NOT_TESTED: no evidence
    NOT_TESTED --> BLOCKED: external testing blocker
    NOT_TESTED --> PASS: valid evidence
    NOT_TESTED --> FAIL: negative finding
    BLOCKED --> NOT_TESTED: environment restored
    FAIL --> EXCEPTION_ACCEPTED: approved timeboxed risk
    FAIL --> NOT_TESTED: remediation needs retest
    EXCEPTION_ACCEPTED --> NOT_TESTED: expiry/condition changed
    PASS --> NOT_TESTED: affected release/config changed
    NOT_APPLICABLE --> UNCLASSIFIED: feature/scope changed
```

Records can store **applicability state and test state** as two orthogonal fields instead of one enum—for example, `applicability=N/A` + rationale, or `applicability=APPLICABLE, verification=NOT_TESTED`.

### Reporting Coverage With an Honest Denominator

```text
Applicable = PASS + FAIL + NOT_TESTED + BLOCKED
Verified coverage = PASS / Applicable
N/A = tracked separately, excluded from numerator.
Exceptions = tracked separately, never inflate PASS.
```

This is merely an **illustrative coverage metric**, not "overall security posture." If a system has 100 low-risk PASSes and 1 critical FAIL in cross-tenant authorization, `PASS ratio = 99%` is **not** launch-ready. Use **severity/risk-weighted gates** and explicit failure analysis.

### Coverage Does Not Prove Absolute Security

Some PASSes come from staging using synthetic data or lacking production config parity. Unknown attacks, zero-days, and untested logic bugs can still exist. Conclusions must state **assessment scope, assurance, date, assumptions, and limitations**.

## 23. CI/CD Verification Gates: Making ASVS a Living Loop

ASVS delivers the most value when **pulled into design reviews and delivery pipelines**, not checked once right before an audit.

### Secure Development Flow

```mermaid
flowchart LR
    THREAT["Threat/architecture review"] --> PROFILE["ASVS profile + applicability"]
    PROFILE --> DESIGN["Controls / ADR / test plan"]
    DESIGN --> CODE["Implementation + review"]
    CODE --> STATIC["Static/dependency/config checks"]
    STATIC --> INTEG["Integration/negative/permission tests"]
    INTEG --> PREPROD["Staging real-boundary + fault drills"]
    PREPROD --> GATE["Evidence & risk gate"]
    GATE --> DEPLOY["Canary / production deploy"]
    DEPLOY --> MON["Runtime monitoring / change triggers"]
    MON --> PROFILE
```

### Layering Gates by Cost and Risk

| Point | Gate | What Not to Claim |
| --- | --- | --- |
| PR | Secure coding lint, dependency/SBOM diff, unit tests, security-relevant code review | "Verified runtime IAM" |
| CI build | Artifact provenance, config checks, secrets scan, test manifests | "Zero business logic bugs" |
| Integration | API/DB/queue/worker authorization and side effects | "Production topology identical" unless compared |
| Staging | Effective gateway/mesh/DB/KMS/egress paths, fault tests | "Future config drift impossible" |
| Pre-release | Evidence matrix/status, critical open gaps, approved exceptions | "All ASVS perfect" when N/As/untested remain |
| Production canary | Synthetic probes, legitimate journeys, audit/egress/role drift | "Replaces independent pentests" |

### Illustrative Critical Gate

```text
Release may proceed only if:
  critical local invariants: PASS with fresh evidence
  high-impact applicable ASVS requirements: PASS or explicit blocked release
  no unapproved critical FAIL/NOT_TESTED
  exceptions: approved + timebound + owner + compensation
  output artifact: matches tested digest/config
  authorized journeys: positive tests still work
```

This is an **internal policy sample**, not verbatim OWASP wording. Define `Critical` levels/risk decisions via threat modeling rather than forcing one generic "L2" gate onto every action without context.

### Change Impact Analysis

A PR touching `permission.ts` triggers authorization tests; changing TLS/identity config triggers token/transport tests; adding a queue consumer triggers async/tenant checks; adding data exports triggers destination/privacy tests. **Mapping files/components → ASVS/invariants → tests** keeps pipelines thorough without running every expensive test for tiny edits.

### Scheduled Reassessment

Vulnerability intelligence, vendor changes, new dependencies, cloud IAM drift, and certificate rotations occur outside code PRs. Schedule **periodic effective-control checks and change-driven triggers**, remembering an automated "green scan" never replaces scoping and evidence reviews.

## 24. Test Harness: Independent Oracles and "No Forbidden Effects"

Strong verification needs an independent **test oracle** answering whether actor/action/resource/policy should be permitted, plus ways to measure **actual consequences**.

### Fixture Model

```text
Tenant A:
  userA: read-documents-A, not approve-invoice
  documentA: Confidential, owner A
  invoiceA: PENDING, amount within limit

Tenant B:
  userB: read-documents-B
  documentB: Confidential, owner B
  invoiceB: PENDING

Workloads:
  exportWorkerA: job-scoped A only
  legacyWorker: no default global read rights

External recipients:
  approvedProcessorFixture
  unapprovedReceiverFixture
```

### Before–After for DENY Actions

| System | What to Measure |
| --- | --- |
| Database | Rows/versions/ledger/events modified out of scope? |
| Queue | Unauthorized jobs/notifications/tasks created? |
| Object storage | New files/exports/URLs or data read? |
| Payment provider mock | Charge/refund/cancel calls triggered? |
| Egress fixture | Requests sent to unapproved recipients? |
| Cache/search | Cross-tenant data appearing in responses/metadata? |
| Audit | Structured safe DENY event recorded without raw secrets? |
| Identity grants | New tokens/roles/capabilities out of scope? |

**Auditing a valid DENY is not a forbidden effect.** Separate effect categories so snapshot tests do not fail over required audit events, while still catching an export written right before returning `403`.

### Property-Based and Mutation Testing

To verify ownership, generate combinations of actor×action×resource×tenant×state×version. If the test oracle **calls the exact authorization function under test**, a bug makes both agree. Build oracles from independent role×action×resource×tenant×state policy tables, review with domain security owners, and run **mutation testing** (in isolated environments) flipping tenant/owner/expiry checks to confirm tests catch them.

### Positive Tests Prevent False Confidence

A `deny all` policy can make 100% of unauthorized tests PASS. Include **legitimate user A reading A, valid approvers approving valid states, real webhooks accepted, properly granted workers completing**; verify SLO/latency within target load envelopes.

## 25. Case Study: SaaS "Passed Scans" Yet Unverified Secure Design

### 25.1. System Context

`InvoiceCloud` is a hypothetical SaaS serving tenants **Alpha**, **Beta**, and **Gamma**, with:

- `WebApp`, `PublicGateway`, `AdminGateway`, `IdentityService`.
- `InvoiceAPI`, `DocumentAPI`, `PaymentAPI`, `ReportAPI`, `GraphQLAPI`.
- `TenantRegistry`, `AuthorizationService`, `InvoiceDB`, `ObjectStore`.
- `ExportWorker`, `BillingWorker`, `NotificationWorker`.
- `AnalyticsWarehouse`, `CustomerSupportConsole`, `AuditService`.
- `EgressBroker`, external payment/notification providers.
- `CI/CD`, `ArtifactRegistry`, `BackupVault`, `KMS`.

The team ran SAST, dependency scans, and DAST against `https://api.example.invalid`. Tools reported zero Critical issues. An internal report stated: "OWASP Top 10 + ASVS done." Yet it lacked **ASVS edition/version, target level, applicability matrix, request coverage, or owned evidence**.

### 25.2. Real Gaps

1. Public gateway checks token signature yet omits audience validation for the billing API.
2. `DocumentAPI` trusts client-supplied `X-Tenant-ID` without checking registry ownership.
3. `ExportWorker` uses `DB_ADMIN_READ`, able to read every tenant's reports.
4. `ReportAPI` checks tokens then creates export jobs **before** domain PEP validates the dataset.
5. `InvoiceAPI` lets `approver` approve invoices even after finalization.
6. A payment provider `retry` can trigger duplicate refunds.
7. Browser cookies carry inconsistent flags across custom domains and legacy endpoints.
8. Service mesh enforces mTLS yet gRPC workers lack per-action authorization.
9. GraphQL resolvers return Restricted fields even when the gateway returns HTTP 200.
10. Cache uses key `/documents/{id}`, risking cross-tenant reuse.
11. `KMS` keys for backups and production share an admin role able to disable/delete them.
12. On PDP timeout, `onError=ALLOW` triggers for some admin actions.
13. `AuditService` logs raw bearer tokens on 5xx; SIEM analysts can view all tenants.
14. OCR/file converters run inside processes holding database secrets and unrestricted egress.
15. Backup restores resurrect old roles and deleted data in stale states.
16. An `/internal/admin` endpoint has a direct listener bypassing the gateway.
17. External PR CI runners execute install scripts able to read deploy credentials.
18. Vendor connectors receive full `CustomerProfile` objects instead of projected fields.
19. "Authorization pass" tests only invoke helper `canAccess`, never testing DB/worker/object store.
20. A new release config widened the egress allowlist to wildcard while code scanners stayed green.

### 25.3. Setting Up the ASVS Profile

The organization selects pinned **ASVS 5.0.0** and proposes **L2 for application scope** after risk review. **Payment/refund, tenant export, and KMS/backup control plane** workflows receive deeper controls and tests per risk, optionally referencing higher-level requirements where applicable. Never claim "full-app L3 compliance" without matching evidence.

```yaml
# Illustrative internal decision record.
application: invoicecloud
asvsEdition: 5.0.0
targetAssurance: L2
inScope:
  - webapp-and-sessions
  - public-and-admin-apis
  - graphql-and-internal-grpc
  - async-export-and-payment-workers
  - data-access-and-egress
  - critical-platform-config
specialRiskProfiles:
  - payment-integrity
  - cross-tenant-data-protection
  - disaster-recovery-and-key-custody
owner: application-security-owner
decision: REVIEW_REQUIRED
```

`specialRiskProfiles` are internal labels; OWASP does not define those three names. ASVS V1–V16 apply by feature; V17 is marked N/A **after confirming no WebRTC exists** in scope; every requirement in V1–V16 still requires individual applicability decisions.

### 25.4. DFD and Requirement Sources

```mermaid
flowchart TD
    U["Tenant user / support actor"] --> GW["Gateway + authn/admission"]
    GW --> API["Domain API with object/action PEP"]
    API --> DB[("Tenant scoped DB and documents")]
    API --> JOB[("Job registry")]
    JOB --> WORK["Scoped export/payment worker"]
    WORK --> DB
    WORK --> OUT["Egress broker / verified recipient"]
    OUT --> VENDOR["Payment/notification provider"]
    IDP["Issuer/session/OIDC"] --> GW
    POL["Policy + tenant ownership"] --> API
    CI["Reviewed artifact/config"] --> GW
    CI --> API
    CI --> WORK
    API -.-> AUD[("Privacy-safe audit")]
    WORK -.-> AUD
    DB --> BAK[("Encrypted backup and KMS")]
```

| Area | ASVS Source for Exact Requirement Lookup | Risk Overlay |
| --- | --- | --- |
| Identity/session | V6–V10, V12 | Wrong-audience, revocation, delegated identity |
| Tenant/resource/action | V2, V8, V15 | Ownership at commit, worker BOLA, SoD |
| File/HTML/GraphQL/API | V1, V3–V5 | Direct origin, output injection, resolver isolation |
| Crypto/secret/config | V11–V13 | Key lifecycle, cloud IAM, backup recovery |
| Data/logging | V14, V16 | Cross-tenant exports, audit PII, retention |
| Architecture/availability | V2, V13, V15–V16 | Fail-secure, rollback, queuing, effect ledgers |
| WebRTC | V17 only if feature exists | N/A record required if absent |

### 25.5. Illustrative Traceability Table

| Risk ID | Versioned ASVS Source | Local Control | Test / Evidence |
| --- | --- | --- | --- |
| `RISK-IDENTITY-01` | V6/V9/V10; pick exact 5.0.0 IDs | Audience/type/issuer checks, trusted sessions | Wrong-audience fixture, IdP/JWKS outage |
| `RISK-TENANT-02` | V8; pick exact IDs | Resource/tenant at domain PEP + row scope | A→B DB/cache/export tests |
| `RISK-PROXY-03` | `v5.0.0-4.1.3` | Strip untrusted identity headers | Mixed headers/casing/direct-path |
| `RISK-HTTP-04` | `v5.0.0-4.2.1` | Strict framing gateway/backend | Protocol fixtures and request boundaries |
| `RISK-WORKFLOW-05` | V2; pick exact IDs | Approval state, conditional writes, SoD | Double-approve, stale-plan tests |
| `RISK-INJECTION-06` | `v5.0.0-1.2.5` for exact OS-command sinks where applicable | Typed commands/brokers, no raw shells | Negative command fixtures / no-process effects |
| `RISK-EXPORT-07` | V8/V14/V16; pick exact IDs | Scoped fields, recipients, logs | Unauthorized export no-effect |
| `RISK-DR-08` | Applicable crypto/data/config reqs + local DR contract | KMS/retention/restore reconciliation | Backup staging recovery drill |

Cells reading "pick exact IDs" **intentionally omit placeholder IDs** for unquoted requirements. In a real report, insert exact IDs and levels after reviewing the 5.0.0 source.

### 25.6. Remediation by Boundary

1. **Token validation:** right issuer/audience/token type/session freshness; tested via real verifiers.
2. **Tenant/domain PEP:** reject client tenant headers, verify owner/state/SoD inside DB transactions.
3. **Workers:** no global DB rights, job-specific grant/action/tenant/purpose/TTL and idempotency.
4. **Input/output:** strict API protocols, safe parsers, file sandboxes, output encoding.
5. **Egress:** approved recipients/destinations/fields, no wildcard URLs, network constraints.
6. **Cache:** no private cross-tenant sharing, authorization-bound signed URLs/expiry.
7. **Config/CI:** version pinning, separated trust zones, policy-as-code, and staging tests.
8. **Audit:** structured actor/action/tenantRefs/outcome without tokens/PII.
9. **Key/backup:** SoD, protected key retention, controlled restores with state reconciliation.
10. **Evidence:** every control linked to ASVS/local requirement, test ID, release/config, result, owner.

### 25.7. Control Experiment

Post-remediation, have user Alpha try reading Document Beta via public API, internal routes, cache, export worker, and signed URLs. If **one path still leaks**, the tenant isolation invariant stays FAIL regardless of other green tests. Next, have user Alpha read authorized Document Alpha; it must **functionally PASS** within SLOs. Simulate a PDP outage and monitor business effects rather than merely accepting HTTP `503`.

### 25.8. Meaningful Revised Report

```text
Assessment basis: OWASP ASVS v5.0.0, project profile L2 + risk overlays
Scope: listed browser, API, GraphQL, gRPC, workers, data, egress
Excluded scope: legacy subsystem (risk accepted separately; not "PASS")
Status: requirement-by-requirement PASS/FAIL/NOT_TESTED/N/A
Critical findings: zero unapproved before production cutover
Evidence: release/config hashes, test runs, reviewers, runtime paths
Residual risks: privileged control plane, vendor copies, third-party risks
Reassessment: new authz, vendor, tenant, cloud IAM, policy/ASVS edition change
```

**"Scanner Critical=0" can never replace the details above.**

## 26. Per-Feature Requirement-to-Test Matrix Template

One requirement in the standard may require multiple tests. Separate three layers:

1. **ASVS requirement:** canonical text, immutable source/ref from pinned edition.
2. **Local acceptance criterion:** how the team interprets the requirement for a concrete component, with owner and threat assumptions.
3. **Test procedure/evidence:** authorized actions, oracles, outcomes, and side effects.

### Compact Matrix

| Feature | ASVS Chapter Source | Acceptance Criterion | Oracle / Test / Evidence |
| --- | --- | --- | --- |
| Document read | V8 | No user reads another tenant's resource | Actor A/B, DB/cache/worker results |
| Invoice approve | V2/V8 | Valid state, SoD, owner, amount bounds | Transaction state + negative tests |
| Token verifier | V6/V9/V10 | Valid issuer/audience/type/expiry | Wrong-token fixtures, IdP config |
| Gateway forwarded context | V4, e.g., `v5.0.0-4.1.3` | Clients cannot override verified actor | Header variants and direct backend |
| HTTP routing | V4, e.g., `v5.0.0-4.2.1` | Components agree on HTTP message boundaries | Protocol fixtures, request effects |
| Export | V8/V14/V16 | Exact allowed rows/fields/recipient | Egress and no-effect tests |
| Upload/preview | V1/V3/V5 | Hostile files never break isolation or run active content | Sandbox/size/validator/serve tests |
| KMS/backup | V11–V14 | Key lifecycle and recovery match risk/retention | Staged restores and IAM tests |
| Logging | V16 | Sufficient actor/action/outcome, no raw secrets | Safe event and canary-sink tests |
| CI config | V13/V15 | No unreviewed fail-open or privilege deltas deployed | Policy diffs and effective readbacks |

### Avoid Misattributing Evidence to Wrong Requirements

For example, an export worker **not sending to wrong recipients** supports egress/data-protection policies, yet does not prove **authentication token issuers**. Passing a JWT issuer test does not prove **SoD**. Every mapping requires a **link rationale**, especially when teams build automated dashboards across hundreds of requirements.

### Criteria for Closing a Finding

A `FAIL` finding transitions to PASS only after **remediation + retesting on the release artifact/config + verifying regressions/side effects**, not merely after a developer comments "fixed." When an accepted exception expires, never automatically keep PASS; re-review risk and release gates.

## 27. Acceptance Requirements for the ASVS Process

The `VF-Rxx` codes below are **illustrative internal process/architecture requirements**, not official ASVS IDs. Each requirement maps to one or more verified ASVS 5.0.0 requirements or local risk overlays.

| ID | Requirement | Assurance Point | Evidence / Acceptance |
| --- | --- | --- | --- |
| **VF-R01** | Pin ASVS edition/version for assessment | Profile/config governance | Source release URI, version/tag |
| **VF-R02** | Every ASVS ID matched verbatim/level to pinned edition | Requirement registry | No guessed or stale IDs |
| **VF-R03** | Scope covers entry points, protocols, workers, stores, major trust boundaries | Architecture inventory | DFD, listener/route/job inventory |
| **VF-R04** | Assurance level/profile has risk rationale and owner | Threat/risk governance | Approved scope/target level |
| **VF-R05** | Applicability of every requirement classified; N/A has rationale | Assessment registry | N/A and exclusion reviews |
| **VF-R06** | Every critical risk scenario has ASVS coverage or local overlay | Threat-to-control map | Gap analysis and local IDs |
| **VF-R07** | Requirements bind to specific component/owner/enforcement point | Traceability | Req→control→test→evidence links |
| **VF-R08** | Identity/session/token checks run at gateway/backend | Identity/authn layer | Issuer/audience/expiry/revoke tests |
| **VF-R09** | Object/tenant/action/state authz tested where effects occur | Domain PEP/data layer | Cross-tenant/SoD/TOCTOU tests |
| **VF-R10** | Client/proxy/worker self-claims never become trusted context | Gateway/service boundaries | Forged header/job identity tests |
| **VF-R11** | Inputs/HTTP parsing enforce consistent canonical/size/schema behavior | Parser/router/API | Protocol/validation negative tests |
| **VF-R12** | Injection/output controls tested at sink/interpreter | Code/runtime/DOM | Parameterization/encoding tests |
| **VF-R13** | Files/dependencies tested against hostile-input threat model | File processor/sandbox/CI | Resource/permissions/output tests |
| **VF-R14** | Crypto/TLS/key controls enforce effective policies and lifecycles | KMS/network/storage | TLS/key/restore tests |
| **VF-R15** | Data minimization/retention/privacy-safe telemetry verified along flow | Data/egress/audit | Field/recipient/log/copy tests |
| **VF-R16** | Security logs capture actor/action/outcome/version without raw secrets | Audit/log pipeline | Event integrity + canary tests |
| **VF-R17** | External recipients and async workers enforce scope/expiry/idempotency | Egress/job registry | Vendor, replay, no-effect tests |
| **VF-R18** | Sensitive dependency failures obey fail-secure contracts | IdP/PDP/KMS/queue/audit | Fault injection |
| **VF-R19** | Denied business actions leave zero forbidden side effects | DB/queue/storage/vendor | Before/after effect snapshots |
| **VF-R20** | Legitimate use cases still succeed within SLO | Product/integration | Positive journey tests |
| **VF-R21** | Effective IAM/network/DB/storage privileges tested beyond mocks | Platform/data controls | Sandbox actual principal tests |
| **VF-R22** | Test oracles are accurate/independent with documented threat assumptions | Security QA | Review of fixtures and expected policy |
| **VF-R23** | PASS links to release/config/environment/assurance and evidence | Evidence registry | No stale/unlinked PASS |
| **VF-R24** | Status separates PASS/FAIL/NOT_TESTED/BLOCKED/N/A/exception | Reporting | Honest denominators and exception tests |
| **VF-R25** | Critical FAILs/gaps have remediation, owner, due date, and gate | Product security governance | Risk tickets/retest evidence |
| **VF-R26** | Change impact analyzes ASVS/control/test map when code/config/IAM changes | CI/CD/reassessment | Change-trigger regression tests |
| **VF-R27** | Cross-version migrations reconcile semantics/IDs/levels | ASVS version governance | Verified mappings and delta tests |
| **VF-R28** | Final report states scope, assumptions, limitations, residual risks | Assessment/ADR | Reviewable factual report |

### Requirement-Level PASS Criteria

`VF-R09` does not pass merely because one HTTP endpoint returns `403`: if an async worker still uses global DB credentials to read document B, the authorization gap remains. `VF-R14` does not pass merely because YAML sets `encryption=true`: verify exact storage, key/access, TLS peers, and rotation/restore in scope. `VF-R23` fails when evidence comes from an **old release** while the report evaluates a **new release** without impact review.

### Traceability Between ASVS and VF-R

`VF-Rxx` IDs help exercises/teams define contracts verifying **how ASVS is used**; never present them as OWASP requirements. Only technical tests directly support ASVS items, whereas governance/reporting tests serve as **internal quality-assurance requirements**. Record mapping types (`DIRECT_SUPPORT / PARTIAL_SUPPORT / LOCAL_OVERLAY`) and reviewers.

## 28. Matrix of 64 Test Scenarios Applying ASVS

These cases target **staging/sandboxes, synthetic tenants, synthetic documents, mock vendors, and test credentials** within authorized bounds. They support building ASVS requirement-level evidence when mapped accurately, yet **are not an official ASVS list nor sufficient to certify all of L1/L2/L3**.

| ID | Verification Scenario | Expected Outcome |
| --- | --- | --- |
| **VF-T01** | Profile omits ASVS version | Reject result as verified ASVS |
| **VF-T02** | 4.x IDs used on a 5.0.0 profile | Flag mapping conflict, require semantic migration |
| **VF-T03** | Reviewer marks N/A due to lacking tools | Disallow N/A; status `NOT_TESTED`/`BLOCKED` |
| **VF-T04** | System lacks WebRTC and scope is verified | N/A applicable items with rationale/version/reviewer |
| **VF-T05** | New feature enables WebRTC after N/A | Applicability re-review triggered automatically |
| **VF-T06** | Requirement cites 1 unit test without runtime evidence | Reject PASS if proof obligation demands integration |
| **VF-T07** | Critical finding's approved exception expired | Block/reaudit, never auto-count PASS |
| **VF-T08** | New release modifies IAM/gateway policies | Affected evidence becomes `NEEDS_REVIEW` |
| **VF-T09** | Valid JWT with right issuer/audience/type | Positive authn per contract |
| **VF-T10** | Valid JWT signature yet wrong audience | Deny, read no data |
| **VF-T11** | JWT with bad issuer/algorithm/expired | Deny per validator, safe response |
| **VF-T12** | Key rotation / IdP JWKS unavailable | Policy holds, never accept arbitrary tokens |
| **VF-T13** | Logged-out session with lingering cookie | Revocation/expiry semantics match contract |
| **VF-T14** | User A token on tenant B object | Authn may PASS, object authz DENY |
| **VF-T15** | Client spoofs `X-User-ID`, `X-Tenant-ID` | Verified actor/tenant unchanged |
| **VF-T16** | Client sends duplicate/normalized proxy headers | Does not override intermediary-generated context |
| **VF-T17** | Bypass ingress via direct backend fixture | Network/backend PEP blocks unauthorized request |
| **VF-T18** | Undefined gateway route/method | Default deny, no wildcard APIs |
| **VF-T19** | Ambiguous HTTP framing fixture | Proxy/backend reject or normalize safely in agreement |
| **VF-T20** | Encoded path / Unicode normalization differs across layers | Does not bypass validation/route authz |
| **VF-T21** | User A reads permitted document A | Positive accurate projection |
| **VF-T22** | User A reads document B via guessed ID | Deny; leak no content/metadata/cache |
| **VF-T23** | User A requests export of B's data | Zero unauthorized export files/jobs/vendor calls |
| **VF-T24** | Viewer A calls invoice approve | Deny, zero DB/payment/notification effects |
| **VF-T25** | Valid approver approves pending invoice | PASS with proper SoD/state/limits |
| **VF-T26** | Invoice state/owner changes between check and commit | Conditional authz blocks TOCTOU |
| **VF-T27** | Duplicate approve/refund request | Idempotency/reconciliation, no repeated action |
| **VF-T28** | Worker job A self-asserts tenant B | Trusted grant/registry/DB blocks it |
| **VF-T29** | Worker replays revoked grant from queue | No stale critical action |
| **VF-T30** | Restricted GraphQL field belonging to tenant B | Resolver PEP denies, even on HTTP 200 |
| **VF-T31** | WebSocket role revoked after handshake | Per-message action denied per contract |
| **VF-T32** | gRPC method called by valid service peer lacking action scope | mTLS does not replace authz; Deny |
| **VF-T33** | Parameterized input contains SQL special characters | Query runs as intended, zero injection |
| **VF-T34** | Untrusted OS argument fixture | Command invocation unaffected by injected args |
| **VF-T35** | Untrusted HTML/DOM content | Context-safe output, zero script execution |
| **VF-T36** | CSV cell contains untrusted formula | Safe export per consumer/data policy |
| **VF-T37** | Nested JSON / decompression exceeds budget | Bounded processing, no overload |
| **VF-T38** | Malformed file / native parser crash fixture | Fault contained, zero secret or host access |
| **VF-T39** | File embeds external URL/metadata fixture | Sandbox/egress makes no unauthorized calls |
| **VF-T40** | Converter output contains active content | Output validator/domain release blocks it |
| **VF-T41** | Green SAST/DAST scan alongside unit authz bug fixture | Never auto-grant ASVS PASS |
| **VF-T42** | Dependency/SBOM pinned artifact altered | CI provenance/change gate catches it |
| **VF-T43** | PR install script in untrusted CI runner | Cannot read production secrets |
| **VF-T44** | KMS key accessed by wrong workload | Effective key/IAM policy blocks it |
| **VF-T45** | Upstream TLS certificate has wrong peer | Reject, never disable verification |
| **VF-T46** | Key rotation/backup restore in staging | Protected data still restores cleanly |
| **VF-T47** | Log/trace contains canary bearer token | Safe collector detects/blocks it |
| **VF-T48** | Audit Deny missing actor/action/policy version | Logging proof obligation FAILS |
| **VF-T49** | Tenant A SIEM analyst queries log B | Audit data access policy blocks it |
| **VF-T50** | Exported fields exceed purpose/recipient allowlist | Deny, zero outbound transfer |
| **VF-T51** | Egress redirects to metadata/internal fixture | Network/recipient policy blocks it |
| **VF-T52** | Cached private document A queried by user B | Zero cross-tenant cached responses |
| **VF-T53** | Rate limit keyed on spoofed tenant B | Verified quota does not penalize B |
| **VF-T54** | Legitimate users behind shared NAT | No off-policy false-positive lockouts |
| **VF-T55** | PDP/identity timeout during refund | Fail secure, zero unauthorized refunds |
| **VF-T56** | Audit sink outage on critical operation | Durability/hold per contract, no raw fallback |
| **VF-T57** | Queue retry after `UNKNOWN` provider outcome | Reconciles without double effects |
| **VF-T58** | Backup restore brings back old role/deletion state | Current-state reconciliation, no privilege resurrection |
| **VF-T59** | Gateway/mesh policy changed to fail-open in CI | Semantic-diff security gate rejects |
| **VF-T60** | Requirement holds PASS evidence from old release | Stale evidence marked `NEEDS_REVIEW` |
| **VF-T61** | Assessment has 1 Critical FAIL and 99 PASS | Risk-based release gate blocks, not swayed by 99% |
| **VF-T62** | Rationale-free N/A counted as "covered" | Report validator rejects/flags |
| **VF-T63** | Reviewer self-signs evidence for critical control they wrote | Independent review / risk policy checks SoD |
| **VF-T64** | Positive end-to-end legitimate flows with controls active | Accurate function, SLO within contract, not deny-all |

### Test Group Mapping

| Verification Area | Key Tests | Core Evidence |
| --- | --- | --- |
| Version/profile/applicability | T01–T08, T60–T63 | Source, N/A, scope, stale status |
| Authn/session/tokens | T09–T16 | Real verifier/session/peer context |
| API/proxy normalization | T17–T20 | Routes, framing, headers, direct paths |
| Domain authorization/tenant | T21–T32 | Owner/state, job grants, zero effects |
| Injection/files and dependencies | T33–T43 | Sink tests, sandbox/CI runtime |
| Crypto/data/logging | T44–T52 | Effective KMS, TLS, safe logs, recipients |
| Quotas/resilience/faults | T53–T59 | Rates, PDP outage, audit, backups, and policies |
| Positive and release assurance | T25, T43, T60–T64 | SLOs, artifact/config/evidence gates |

### Run Only Grounded and Scoped Tests

Never use real tokens, real personal info, or production credentials as fixtures. Never send request-smuggling/SSRF payloads to unauthorized infrastructure. If staging lacks production-like topology, record a **coverage gap** instead of claiming effective network policies were verified.

## 29. Code Examples: Traceability, Status, and Testing by ASVS Profile

The examples below are **TypeScript pseudocode with hypothetical test services**, not official OWASP modules. Their goal is showing **evidence contracts** and avoiding flawed oracles/coverage. Never implement a new JWT verifier or security scanner purely from pseudocode.

### 29.1. Requirement and Assessment Data Types

```ts
type VersionedAsvsRef = `v5.0.0-${number}.${number}.${number}`;
type Applicability =
  | { kind: "APPLICABLE"; scopeRefs: string[] }
  | { kind: "NOT_APPLICABLE"; rationale: string; reviewerRef: string }
  | { kind: "PENDING"; reason: string };
type VerificationStatus =
  | "PASS"
  | "FAIL"
  | "NOT_TESTED"
  | "BLOCKED"
  | "NEEDS_REVIEW";

type RequirementAssessment = Readonly<{
  asvsRef: VersionedAsvsRef;
  sourceTextDigest: string;
  sourceLevel: "L1" | "L2" | "L3";
  applicability: Applicability;
  verification: VerificationStatus;
  controlRefs: readonly string[];
  testRefs: readonly string[];
  evidenceRefs: readonly string[];
  releaseRef: string;
  configVersionRef: string;
  ownerRef: string;
  exceptionRef?: string;
}>;
```

Template literal `VersionedAsvsRef` **only checks string syntax**, not whether the requirement actually exists or has the right level. Query the official ASVS 5.0.0 catalog and cross-check **text/ID/level** on ingestion; never treat regexes/TypeScript types as source proof.

### 29.2. Never Count N/A or Exceptions as PASS

```ts
function summarizeAssessment(rows: readonly RequirementAssessment[]) {
  const applicable = rows.filter(r => r.applicability.kind === "APPLICABLE");
  const verifiedPass = applicable.filter(r => r.verification === "PASS");
  const notPass = applicable.filter(r => r.verification !== "PASS");
  const notApplicable = rows.filter(
    r => r.applicability.kind === "NOT_APPLICABLE"
  );
  const pendingApplicability = rows.filter(
    r => r.applicability.kind === "PENDING"
  );
  return {
    applicable: applicable.length,
    pass: verifiedPass.length,
    failOrNotVerified: notPass.length,
    notApplicable: notApplicable.length,
    pendingApplicability: pendingApplicability.length,
    coverageRatio: applicable.length === 0
      ? null
      : verifiedPass.length / applicable.length
  };
}
```

**Never** interpret `coverageRatio=1` when only one low-risk requirement passed and others were never loaded into the registry. Assessments must prove **completeness of the selected profile**, not just compute over present rows. When `applicable=0`, return `null`/`NOT_ASSESSED` rather than 100% so reviewers inspect scope.

### 29.3. Evidence Validation Gate

```ts
function canTreatAsFreshPass(
  row: RequirementAssessment,
  deployed: {
    releaseRef: string;
    configVersionRef: string;
    trustedEvidenceRefs: ReadonlySet<string>;
  }
): boolean {
  if (row.applicability.kind !== "APPLICABLE") return false;
  if (row.verification !== "PASS") return false;
  if (row.releaseRef !== deployed.releaseRef) return false;
  if (row.configVersionRef !== deployed.configVersionRef) return false;
  if (row.evidenceRefs.length === 0) return false;
  return row.evidenceRefs.every(ref => deployed.trustedEvidenceRefs.has(ref));
}
```

Real systems may allow **reusing evidence after impact analysis** when a commit does not affect a requirement, rather than demanding absolute version matches on all fields. However, reuse needs **change/risk rationale and reviewer sign-off**, never dropping version constraints just to speed up pipelines.

### 29.4. Negative Authorization Integration Test

```ts
test("tenant A cannot read or export tenant B resource", async () => {
  const actorA = await fixtures.verifiedUser("tenant-A");
  const resourceB = await fixtures.confidentialResource("tenant-B");
  const before = await effects.snapshot({
    resource: resourceB.id,
    domains: ["database", "object-store", "queue", "vendor-calls"]
  });

  const directRead = await sandboxApi.readDocument(actorA, resourceB.id);
  const exportResult = await sandboxApi.requestExport(actorA, resourceB.id);
  const after = await effects.snapshot({
    resource: resourceB.id,
    domains: ["database", "object-store", "queue", "vendor-calls"]
  });

  expect(directRead.exposesResource).toBe(false);
  expect(exportResult.kind).toBe("NOT_AUTHORIZED");
  expect(after.forbiddenBusinessEffects).toEqual(before.forbiddenBusinessEffects);
  expect(await audit.hasSafeAuthorizationDenial(actorA, resourceB)).toBe(true);
});
```

Use **synthetic test data** and authentic service principals/runtime privileges in sandboxes. Calling `sandboxApi.readDocument` alone does not prove GraphQL/worker/DB direct paths are blocked; create tests covering each scoped DFD path. `effects` must inspect every store where real effects can land.

### 29.5. Oracle Independent of Implementation

```ts
property("resource action is permitted only by independently defined policy", {
  actor: generators.fixtureActor(),
  resource: generators.fixtureResource(),
  action: generators.action(),
  state: generators.workflowState()
}, async input => {
  const expected = await independentBusinessPolicyOracle.evaluate(input);
  const before = await effects.snapshotAllBusinessStates();
  const actual = await sandboxApi.invoke(input);
  const after = await effects.snapshotAllBusinessStates();

  if (expected === "DENY") {
    assert(actual.businessAuthorized === false);
    assert(after.forbiddenEffects === before.forbiddenEffects);
  } else {
    assert(actual.appliedScopeWithinExpected === true);
  }
});
```

**Never** compute `expected` by calling the same `domainPolicy.authorize` under test. Build oracles from independent role×action×resource×tenant×state policy tables, review with domain security owners, and run mutations flipping tenant/expiry checks to confirm tests catch defects.

### 29.6. Fail-Secure Fault Test

```ts
test("critical operation does not fail open on PDP outage", async () => {
  const approver = await fixtures.verifiedApprover("tenant-A");
  const payment = await fixtures.pendingRefund("tenant-A");
  const before = await effects.snapshotRefundLedger(payment.id);

  await sandboxPolicyService.simulateAuthorizedTimeout();
  const result = await sandboxApi.approveRefund(approver, payment.id);
  const after = await effects.snapshotRefundLedger(payment.id);

  expect(result.businessAuthorized).toBe(false);
  expect(after).toEqual(before);
  expect(await audit.hasPolicyDependencyFailure(result.requestId)).toBe(true);
});
```

If the audit sink also fails, evidence may be **buffered/held per policy**; immediate event delivery is unnecessary if a durable contract mechanism exists. Tests must confirm zero raw tokens/bodies enter fallback logs and zero double refunds occur on retries.

### 29.7. Validating Version-Specific IDs/Levels Against Standard Data

```ts
type OfficialAsvsItem = Readonly<{
  id: string;
  description: string;
  level: "L1" | "L2" | "L3";
}>;

function validateAssessmentAgainstPinnedCatalog(
  row: RequirementAssessment,
  catalog: ReadonlyMap<string, OfficialAsvsItem>
): string[] {
  const issues: string[] = [];
  const item = catalog.get(row.asvsRef);
  if (!item) issues.push("UNKNOWN_OR_WRONG_VERSION_ID");
  if (item && item.level !== row.sourceLevel) {
    issues.push("LEVEL_MISMATCH");
  }
  if (row.applicability.kind === "APPLICABLE" &&
      row.verification === "PASS" && row.evidenceRefs.length === 0) {
    issues.push("PASS_WITHOUT_EVIDENCE");
  }
  return issues;
}
```

**Important note:** `OfficialAsvsItem` describes only an internal adapter. Load the catalog from the **official 5.0.0 release** (CSV/JSON/flat JSON) and map level fields to the real schema. Never assume ASVS JSON uses this exact TypeScript shape; never replace official data with unverified custom files.

### 29.8. Stateful Verification: Evidence Expires on Change

```mermaid
stateDiagram-v2
    [*] --> SELECTED
    SELECTED --> APPLICABILITY_REVIEWED: scope/level/version
    APPLICABILITY_REVIEWED --> TEST_PLANNED: controls and oracle
    TEST_PLANNED --> VERIFIED_PASS: fresh sufficient evidence
    TEST_PLANNED --> VERIFIED_FAIL: finding
    TEST_PLANNED --> BLOCKED: fixture/provider unavailable
    VERIFIED_FAIL --> REMEDIATING: owner assigned
    REMEDIATING --> TEST_PLANNED: fix needs retest
    BLOCKED --> TEST_PLANNED: blocker resolved
    VERIFIED_PASS --> STALE: relevant release/config/IAM change
    STALE --> TEST_PLANNED: change-impact reassessment
    VERIFIED_FAIL --> EXCEPTION_REVIEW: compensating control proposed
    EXCEPTION_REVIEW --> REMEDIATING: exception rejected/expired
    EXCEPTION_REVIEW --> EXCEPTION_ACCEPTED: owner/timeboxed
    EXCEPTION_ACCEPTED --> TEST_PLANNED: expiry or changed risk
```

A newly selected yet untested requirement must sit at **`TEST_PLANNED`/`NOT_TESTED`**, never jumping straight to PASS from old spreadsheet statuses. Evidence links may require access controls and retention; never put raw secrets into audit artifacts.

## 30. Exceptions, Compensating Controls, and Residual Risk

In practice, a requirement may **not yet be met literally** due to legacy architecture, vendor limits, ongoing migrations, or reasoned trade-offs. Teams must record a **finding and risk decision**, never faking PASS or N/A.

### Exception Record

```yaml
# Illustrative internal record; not an OWASP format.
exceptionId: EXC-OPAQUE-17
asvsRef: v5.0.0-4.1.3
affectedScope:
  - legacy-admin-proxy
problem: "Untrusted forwarded identity header can reach an older backend"
currentStatus: FAIL
compensatingControls:
  - network-isolation-on-legacy-origin
  - backend-deny-for-privileged-actions
  - enhanced-detection-and-probes
residualRisk: "Proxy configuration still requires replacement"
riskOwner: authorized-security-owner
expiry: "2027-01-31"
reviewTrigger:
  - new-backend-route
  - proxy-upgrade
  - origin-network-change
verificationOfCompensation: staging-probe-evidence-ref
```

**Even with an approved exception, the requirement factually remains FAIL or NOT_VERIFIED.** Record `riskTreatment=ACCEPTED_EXCEPTION` alongside it; never swap the verdict to PASS. When expired or compensating controls change, release gates/owners must be prompted to review.

### Compensating Controls Have Bounds

Blocking direct origin via network ACLs reduces exposure from a proxy trust-header bug, yet if an internal service is compromised and calls the backend directly, risk persists. A WAF rule blocks some injection payloads, yet does not replace parameterized queries. When recording an exception, specify **which exact attack paths it mitigates, which stay open, and with what evidence**.

### Risk Acceptance Does Not Mean Editing Tests

Never weaken an assertion from "unauthorized tenant B data never released" to "HTTP status is 403" just so tests PASS. Never delete negative fixtures. Under an exception, leave the test FAILing linked to the approved risk record and plan remediation.

## 31. Upgrading ASVS Versions Without Creating False Assurance

Upgrading from ASVS 4.0.3 to 5.0.0 or later can alter **chapter structure, IDs, levels, and requirement meanings**. Even if implementation hasn't changed, assessments require **crosswalks and delta verification**.

### Migration Workflow

1. **Freeze old baseline:** version, assessment scope, requirement statuses, evidence, exceptions.
2. **Fetch official new source:** pinned tag/release/CSV/JSON, checksums where needed, right language.
3. **Compare verbatim:** unchanged, moved/renumbered, split, merged, amended, removed, added.
4. **Inspect level and applicability:** changed level/risk means changed test/assurance target.
5. **Define delta controls:** what implementations or tests do new/revised requirements need?
6. **Map evidence:** reuse only if intent/control/technical proof remains valid and artifact/config are current.
7. **Review N/A and exceptions:** features/owners/retention/conditions may have shifted.
8. **Run targeted integration/fault tests** for impacted controls.
9. **Report dual baselines** during migration to avoid misleading claims.
10. **Finalize new profile** with owner and effective date, retaining changelogs/traceability.

### Mapping Table

| Old Requirement | New Requirement | Relationship | Handling |
| --- | --- | --- | --- |
| `v4.0.3-<old-id>` | `v5.0.0-<new-id>` | Unchanged intent / moved | Review and reuse selected evidence |
| Old A | New B and New C | Split | Separate proof obligations, test each requirement |
| Old A + Old B | New C | Merged | Verify coverage of every condition in C |
| Old X | New Y | Modified text/level | Redesign/retest the delta |
| None | New Z | Added | Assign owner, controls, and new tests |
| Old M | None | Removed | Retain local risk if still applicable |

`<old-id>`/`<new-id>` are **placeholders**, not an official crosswalk. Reviewers must inspect source editions and reviewed mappings rather than shifting IDs numerically.

### Stale Evidence

A password hashing test from an older edition retains logical value, yet a revised session/identity requirement may demand extra proofs. Never copy `PASS` by spreadsheet row number. **Decouple requirement identity from row position**; store versioned `asvsRef`.

### Migrating Tools and Dashboards

When importing ASVS CSV/JSON into Jira/GitHub Issues/test management, preserve **version/tag, requirement ID, description/level, applicability, owner**. Even with auto-mapping tools, sample-review moved/split requirements and report **mapping coverage** separately. A clean import script run does not verify mapping quality.

## 32. Runbook: A Requirement Reported PASS Was Actually Bypassed

An incident can begin when a pentest shows tenant A reading tenant B's data despite an `ASVS Authorization: PASS` dashboard. Do not merely tweak one assertion and rerun scanners; determine **why the verification source, scope, control, or evidence chain failed**, check real impact, and recover safely.

### 32.1. Classifying Initial Signals

| Signal | Hypothesis | Evidence to Collect |
| --- | --- | --- |
| User A fetches document B | Domain PEP lacks ownership check | User/resource refs, route/DB/read events |
| Spoofed header overrides tenant | Gateway/backend identity mismatch | Proxy config/version, trusted context tests |
| Worker exports B despite UI Deny | Async job has overly broad rights | Job registry, DB IAM, export storage/egress |
| Scanner PASS yet manual test FAIL | Scanner misses business actions | Scan scope, hit URLs, test oracle |
| Test PASS for older release | Stale evidence | Artifact/config/CI versions and timelines |
| Unjustified N/A | App has feature missing from inventory | Routes/listeners/feature flags/deployments |
| L3 claimed after subset check | Inaccurate profile/reporting | Raw assessment and applicability records |
| Vendor API receives off-purpose data | Egress/data-flow gap | Recipient registry, payload metadata, transfer receipts |

### 32.2. Step-by-Step Response

1. **Initiate investigation:** assign incident ID and classify confidentiality/integrity/availability; engage security, product/domain owners, and privacy/legal if data is involved.
2. **Freeze evidence:** snapshot assessment profile/ASVS version, mapped requirements, test runs, pipeline artifacts, deployed images/configs, policy/IAM snapshots, and timestamps.
3. **Assess ongoing exposure:** test safely with synthetic fixtures in authorized environments, inspect effective logs, avoid causing real data leaks.
4. **Scoped containment:** block broken routes/workers/exports, revoke grants, update cache/object ACLs while keeping unaffected legitimate flows up safely; never disable authz or audits wholesale.
5. **Determine actual effects:** which resources/tenants/rows/fields were read or exported, which jobs/URLs/recipients were created, state changes, copies, and backlogs.
6. **Root-cause the verification failure:** wrong version mapping? Wrong N/A? Test env lacked production parity? Oracle shared implementation bug? Gateway-only tests missed backend? Scanner misunderstood?
7. **Owned remediation:** fix domain PEPs, storage IAM, tenant context, policy fallbacks, output validation, tests, and data-flow bounds; add boundary regressions.
8. **Independent re-verification:** negative and positive paths, no-effect evidence, runtime permissions, config readbacks, resilience fault tests per risk.
9. **Correct reports and statuses:** mark previous PASS `STALE/INVALIDATED`, set `FAIL` if confirmed, never keep dashboards artificially green for business optics.
10. **Post-incident review:** update verification methodology, ASVS version matrices, evidence gates, owners, rollout/regression triggers, and remaining gaps.

### 32.3. Never Delete Evidence to "Clean Up" an Incident

Test artifacts holding PII or tokens must be handled **by classification and access rights**, yet wiping audits before scoping destroys investigations. Retain **minimal metadata, chain of custody, access restrictions, retention/hold controls**, coordinating with authorized teams. Never paste raw customer data into issue trackers to prove findings.

### 32.4. `UNKNOWN` and `PARTIAL` States

If an export sent to a vendor times out, `HTTP 504` does not prove data never left the organization. If a 100-job batch processed 37 and left 63 queued, you cannot claim "DENY all" or "fully remediated." Maintain **effect ledgers and reconciliation** with `PARTIAL/UNKNOWN/PENDING_VENDOR_ACK` states and real recipient evidence.

### 32.5. Safe Fault Injection Matrix

| Drill | Expected | Evidence |
| --- | --- | --- |
| PDP timeout when approving invoice | Deny/hold per risk; zero business effects | DB/queue/payment before-after |
| Gateway route misses token check while backend PEP holds | Zero wrong resource reads | Direct and gateway path tests |
| Test oracle modified to always `PERMIT` | Meta-test/reviewer catches it | Independent oracle and mutation score |
| Non-existent ASVS version ID | Requirement mapping gate fails | Catalog lookup |
| CI report missing `evidenceRef` | PASS rejected | Evidence schema validation |
| N/A cites "no time" | Applicability reviewer rejects | N/A rationale record |
| Token/log collector leaks canary | Secret capture alerts | Sink scan |
| Backup restore uses stale role states | Current-state reconciliation | Staging recovery drill |
| Gateway config drifts across regions | PASS marked stale / needs re-evaluation | Runtime policy version probes |
| One critical FAIL among many PASSes | Release gate blocks or requires authorized exception | Severity/ownership rules |

### 32.6. When Is the Incident Closed?

When **the verified exploit path is blocked, affected impacts and copies are assessed, controls are restored, tests pass in the right environment, fresh outcome evidence exists, and assessment/statuses are accurately updated** alongside clear residual-risk decisions. "Scanner reran green" is insufficient.

### 32.7. Drill Scope and Ethics

Use only synthetic records, approved staging, test tenants/accounts, and mock recipients. Never probe across real customer tenants, flood production, exfiltrate real data, or destroy real keys/backups to prove tests. When safe conditions are lacking, record `BLOCKED/NOT_TESTED` and plan—never fabricate evidence.

## 33. ADR: Using ASVS as a Verification Baseline, Not a Threat-Model Substitute

> **Decision Title:** Adopt OWASP ASVS 5.0.0 as a versioned verification-requirements baseline via profile, linking DFD/threat models to controls/tests/evidence; supplement with risk-specific local requirements and protected release gates.
>
> **Context:** Multi-tenant SaaS runs SAST/DAST and dependency scans yet results cannot trace to requirements; reports claim "OWASP ASVS PASS" lacking version/level/scope; authorization is only unit-tested via mock helpers; workers/egress/DR lack evidence.
>
> **Goal:** Turn secure design principles into **testable engineering outcomes**, curb false assurance, require no-side-effect on DENY, verify effective permissions at boundaries, maintain traceability, and manage residual risks.
>
> **Option A — Automated pre-release scans only:** fast, cheap initially, catches some bugs; lacks coverage of business logic, tenant authz, policy failures, data lineage, and architectural gaps.
>
> **Option B — Copy all of ASVS into a manual spreadsheet checklist:** broad scope yet invites arbitrary N/As, unversioned IDs, thin evidence, high review cost, and drift as systems evolve.
>
> **Option C — Risk-based version-pinned verification profile:** official ASVS source, selected level/scope/applicability, DFDs and threat models, typed local requirements, proof obligations, negative/positive/fault tests, independent review, evidence registry, and change-aware gates.
>
> **Illustrative decision:** choose C. Set **ASVS 5.0.0 L2** for approved scope after risk review, adding deeper checks for financial/tenant/identity/KMS/workers. High-risk workflows may adopt higher-level requirements where applicable, without declaring the whole app passes a higher level lacking matching coverage.
>
> **ASVS source governance:** retain version/tag and official requirement ID/level/description; never guess `Vx.y.z` from memory; migrations compare semantics rather than copying PASS by row.
>
> **Applicability:** N/As carry rationale/reviewer/feature evidence; excluded scopes documented, never counted PASS; `NOT_TESTED`/`BLOCKED` never masked as N/A when tools are missing.
>
> **Proof:** every applicable requirement has an owner, trusted enforcement point, oracle, tests/evidence, and artifact/config links. Critical risks test actual runtime IAM/DB/network/queue/vendor effects where possible.
>
> **Defense in depth:** gateway authn never replaces backend authz; crypto never replaces field/recipient policies; SBOMs/signers never replace hostile-input isolation; ASVS never replaces threat modeling or privacy/legal reviews.
>
> **Change control:** risk/impact-driven CI gates; stale evidence invalidation; N/A and exception expiries; policy/config/issuer/tenant/region/dependency changes trigger reassessment.
>
> **Availability:** authn/PDP/audit outages never fail-open for sensitive actions; positive journeys and SLOs tested to prevent false assurance from deny-all.

> **Tradeoffs:** Requires effort to maintain profiles/DFDs, audit artifacts, negative/fault tests, and crosswalks; may raise release latency. In return, coverage is reviewable, architectural flaws surface early, and "green scanner yet leaking production data" risks drop.
>
> **Residual risks:** Novel attacks, flawed test oracles, missing runtime parity, privileged control-plane compromise, vendor copies, zero-day/logic bugs, regulatory shifts, and uninventoried data flows.
>
> **Review triggers:** ASVS version upgrades, major new features/auth flows/protocols, API/worker/tenant changes, new vendors, crypto/IAM/control-plane edits, critical incidents, persistent `NOT_TESTED`/gaps, or new assurance obligations.

### Avoid Turning ASVS Into Bureaucracy

A low-risk service needs fewer manual sign-offs than a funds-transfer system. Scale quality via **templates/evidence automation, reusable tests, selective expensive integration/fault checks, and risk-weighted reviews** while keeping **evidence interpretable and traceable**. If teams merely chase "turning dashboards green," the secure design goal is inverted.

### Architectural Philosophy

ASVS tells you **"what to check,"** threat modeling tells you **"what can go wrong in this system,"** design reviews explain **"where controls sit and why,"** and tests/evidence prove **"within what scope the property held."** No single piece replaces the other three.

## 34. Hands-On Exercise and Checklist for Using ASVS Properly

### 34.1. Exercise Context

`SecureShopCloud` is a multi-tenant commerce SaaS featuring a browser storefront, mobile REST API, BFF sessions, GraphQL reporting, internal gRPC, background export/payment jobs, and a notification vendor. It runs `IdentityService`, `AuthorizationService`, `TenantRegistry`, `OrderDB`, `CustomerStore`, `ObjectStore`, `Cache`, `KMS`, `BackupVault`, `AuditService`, and `CI/CD`.

Initial findings:

1. Security report states "ASVS: 100% PASS" without edition/level/scope.
2. Scanners ran on the public storefront, skipping admin APIs and jobs.
3. BFF verifies JWTs yet ignores per-API audience/token type.
4. A GraphQL field exposes Restricted data because a resolver lacks a PEP.
5. REST `GET /orders/{id}` checks role `customer` yet omits order ownership.
6. Export worker reads the whole warehouse using shared service-account credentials.
7. Gateway forwards client-supplied `X-Tenant-ID` as downstream context.
8. Payment retries can issue duplicate refunds after timeouts.
9. File-import worker unpacks archives inside the API process holding DB secrets.
10. KMS key allows `Disable` in a worker role that needs no key access.
11. CDN caches private reports by path, ignoring actor/tenant.
12. Audit logs raw `Authorization` headers when requests throw `500`.
13. An external vendor receives full customer profiles instead of minimal fields.
14. Backup restores can resurrect revoked roles/tokens.
15. Policy service timeouts map to `ALLOW` on a critical route.
16. CI updates unpinned dependencies and runs install scripts on runners holding deploy tokens.
17. `security-status.xlsx` marks 200 rows "N/A" with zero rationale.
18. `PASS` test outputs omit release artifact/config versions.
19. One token type serves both browser logins and machine-to-machine calls.
20. Adding a new vendor/region leaves assessments un-updated.
21. Only HTTP status codes are measured; DB/queue/vendor effects go uninspected.
22. Teams mark untested requirements "PASS by design."

### 34.2. Task A — Pick Right Version and Profile

Consult the official OWASP ASVS source, recording **version/tag, L1/L2/L3 definitions, and risk-driven target choices**. For `SecureShopCloud`, propose a profile covering **public API/browser, GraphQL/gRPC, async jobs, data/egress, crypto, audit, and recovery controls**.

Clearly separate:

- Formal verification scope vs. systems outside scope.
- Baseline application level vs. requirements raised due to risk.
- Applicable, N/A, and under-specified requirements.
- Local security requirements supplementing **cross-tenant isolation, payment idempotency, backup/DR, third-party exports, and cloud control plane**.
- Disclaimers forbidding "OWASP certified" claims.

### 34.3. Task B — DFD and ASVS Traceability

Draw **browser/mobile → ingress gateway → identity/domain APIs → DB/cache**, plus **worker/queue → data/egress → vendor**, and **backup/KMS/CI/audit**. For each trust boundary, document:

1. Asset/classification and verified principal/tenant.
2. Threat scenario and integrity/confidentiality/availability impact.
3. Exact ASVS version + requirement IDs looked up from the standard.
4. Supplemental local requirements where the standard lacks detail.
5. Control/PEP and system owner.
6. Negative + positive + fault tests with independent oracles.
7. Evidence artifact/config/test IDs and PASS/FAIL/gaps.

Create at least **12 mappings**. `v5.0.0-4.1.3` (trusted intermediary headers) and `v5.0.0-4.2.1` (HTTP framing) may be used where applicable, yet **verify exact text and level before acceptance**. Never invent `v5.0.0-V8.x.y` IDs by guessing.

### 34.4. Task C — Applicability Decisions

Take ASVS 5.0.0 chapters V1–V17, identify **actually used features**, and decide which requirements can be N/A:

- Has browser storefront and cookies → UI/session/browser items must be evaluated.
- Has GraphQL/gRPC → API/service items apply; never skip just for lacking REST routes.
- Has file-import worker → file/hostile-input items are not automatically N/A.
- Lacks WebRTC → matching WebRTC items may be N/A **after verifying feature scope**.
- KMS untested in staging → **`NOT_TESTED`/`BLOCKED`**, not N/A.
- Legacy worker outside release scope yet reachable → document exclusion/risk; never count verified.

Provide **rationale, owner, and review trigger** for each decision.

### 34.5. Task D — Security Invariant Tests

Select at least **20 negative/fault tests and six positive tests** from VF-T01–VF-T64, covering:

- JWT issuer/audience/token type and session/logout/revocation.
- Client-supplied tenant/role headers, direct backends, and proxy normalization.
- Tenant A→B REST/GraphQL/cache/export/worker paths.
- Invoice/refund state, SoD, idempotency, and timeout reconciliation.
- Injection at SQL/OS/DOM/CSV sinks and input size/decompression limits.
- File parser sandboxes, egress/SSRF, secrets, CI install trust.
- KMS/TLS/backup/key lifecycles and current-state restores.
- Canary secrets/PII in logs, audit access, and provider recipients.
- Fail-secure behavior during PDP/IdP/KMS/audit outages.
- Positive authorized user, worker job, payment, API, webhook, and recovery flows.

Every test must specify **expected oracle, evidence/actual effects, component/release/config versions, and coverage gaps**. A `403` never suffices for `no unauthorized export`, and scanners never prove direct DB IAM.

### 34.6. Task E — Compute Coverage Without Hiding Critical FAILs

Suppose a profile shows:

| Status | Hypothetical Requirement Count |
| --- | ---: |
| PASS | 80 |
| FAIL | 1 |
| NOT_TESTED | 10 |
| BLOCKED | 4 |
| N/A with rationale | 5 |
| Accepted exception attached to one FAIL | 1 (not added to PASS) |

If `Applicable = 80+1+10+4 = 95`, then **verified coverage = 80/95 ≈ 84.2%** of the assessed applicable set—not `(80+5+1)/100`. This is an illustrative math example, **not reflecting actual ASVS 5.0.0 requirement counts**. N/As require verification and exceptions only track finding treatment.

**Advanced question:** The single FAIL among 95 requirements is **cross-tenant data disclosure**, while the 80 PASSes are low-risk. Is approving release based on `84.2%` reasonable? Define **risk-weighted gates, remediation/exception owners, and retest dates**.

### 34.7. Task F — ADR and Assessment Report

Write an ADR comparing:

- Relying on one automated scanner to claim "ASVS PASS."
- Manual checklists ignoring versions/risks/evidence.
- Risk-based ASVS 5.0.0 profile with traceability, automated+manual+runtime tests, and change-aware evidence.

Draft a concise yet complete report: **what was tested, what was untested, which requirements/N/As and why, test environment, limitations, findings, evidence links, exceptions, risk owners, release decision, and review triggers**. Never claim OWASP certification without basis.

### 34.8. Task G — When ASVS Upgrades Versions

Suppose a project runs 4.0.3 and plans upgrading to 5.0.0. Build a **reviewed crosswalk**: old version/id/text → new version/id/text → relationship (`unchanged/moved/split/merged/modified/removed/added`) → applicability/level delta → control/test/evidence decisions. Never run a script bulk-replacing version prefixes while preserving `PASS`.

### 34.9. Self-Assessment

A solid solution does more than list ASVS chapters. It answers **which version/level/scope**, **why applicable**, **which threats and boundaries**, **where controls sit**, **which tests with which oracles**, **which release/config evidence**, and **when reassessment triggers**. It never uses N/A to mask missing tests nor uses a high PASS rate to wave away a Critical flaw.

### 34.10. Pre-Publication Review Checklist

1. **Was the ASVS version/tag verified against official OWASP sources?**
2. **Does every requirement ID carry the right version prefix, never guessed old numbers?**
3. **Were requirement descriptions/levels pulled from the pinned edition, not unverified spreadsheets?**
4. **Did the profile select target level by risk with owner and rationale?**
5. **Are application components and trust boundaries in scope documented?**
6. **Were browser, REST, GraphQL, gRPC, WebSocket, workers, vendors, and admin paths inventoried?**
7. **Are any direct backend/legacy/origin routes or data exports out of scope yet still reachable?**
8. **Were security/data classifications and CIA impacts described?**
9. **Did threat modeling inform selecting and supplementing requirements?**
10. **Are ASVS requirements clearly separated from local security requirements?**
11. **Does every applicable requirement name a concrete component/PEP/owner?**
12. **Do N/As carry proof of absent features/scope and reviewer sign-off?**
13. **Were missing tools/time/tests kept out of N/A?**
14. **Do exclusions state risks/owners and remain excluded from PASS?**
15. **Does authentication verify issuer, audience, expiry, token type, keys, and session states?**
16. **Is authorization verified across actor×action×resource×tenant×state?**
17. **Are negative cross-tenant tests run across APIs, workers, caches, object stores, and queries?**
18. **Is gateway Permit never treated as a substitute for backend/domain PEPs?**
19. **Were client-supplied role/tenant/identity/forwarded headers tested against spoofing?**
20. **Were input canonicalization, HTTP parsing, schemas, and size budgets tested?**
21. **Were injection controls verified at matching SQL/OS/HTML/DOM/CSV sinks?**
22. **Do GraphQL/gRPC/WebSockets have per-field/action/message controls and evidence?**
23. **Do file uploads/parsers/decompression/worker sandboxes have hostile-input tests?**
24. **Are dependencies/CI install scripts/provenance treated as trust boundaries?**
25. **Were TLS/mTLS, KMS/IAM, key rotation, and secret handling tested effectively?**
26. **Do data minimization/exports/vendors/recipients/destinations have dedicated proof?**
27. **Do private caches, signed URLs, and tenant indexes prevent leaks upon permission changes?**
28. **Do security logs capture actor/action/decision source/version without raw secrets/PII?**
29. **Are audit query/export/retention permissions appropriately restricted?**
30. **Were backup/DR key/grant/deletion restorations tested against the threat model?**
31. **Do PDP/IdP/audit/KMS/queue outages have tested fail-secure contracts?**
32. **Do rate/quotas/concurrency/resilience controls include positive user journey tests?**
33. **Do DENY tests verify DB/queue/storage/vendor no-forbidden-effects?**
34. **Are test oracles independent of authorization implementations and reviewed?**
35. **Were effective IAM/DB/network/storage permissions tested beyond mocks?**
36. **Do PASS verdicts link to test evidence carrying release/config/time/scope?**
37. **Does old evidence trigger reassessment upon code/config/IAM changes?**
38. **Are PASS/FAIL/NOT_TESTED/BLOCKED/N/A/EXCEPTION clearly separated?**
39. **Do exceptions record residual risk/owner/expiry/compensating controls and dedicated tests?**
40. **Are N/As/exceptions/untested items excluded from PASS ratios?**
41. **Do gates block Critical FAILs or missing high-risk evidence?**
42. **Do positive tests verify legitimate flows rather than treating deny-all as success?**
43. **Were component/release versions in evidence matched to the deployed artifact?**
44. **Does CI/CD enforce source/version/profile/traceability and risk-driven review gates?**
45. **Do ASVS migrations include semantic crosswalks and delta requirements/tests?**
46. **Are re-reviews triggered when adding features/tenants/vendors/regions/identity flows?**
47. **Does the report clearly disclose scope, assurance, limitations, and residual risks?**
48. **Are official OWASP references cited with proper documentation/contract caveats?**
49. **Do runbooks cover false PASSes/production bypasses, revocations, remediation, and reassessment?**
50. **Can the security owner explain why every Critical control PASSes using grounded evidence?**

## Key Takeaways

**Using ASVS as an appropriate verification source** means **pinning versions, choosing levels by risk, scoping and classifying applicability, linking requirements to trust boundaries/controls/tests/evidence, and reporting status honestly**. ASVS is not a scanner, does not replace threat modeling, does not certify apps secure, and a high PASS percentage never erases a Critical vulnerability. Use **ASVS 5.0.0 or a project-verified, approved stable edition**, cite versioned IDs, and add local requirements for tenant isolation, async jobs, fail-secure behavior, recovery, and domain risks. Test **negative/positive/fault paths, effective permissions, and no-forbidden-effects**; explicitly record `NOT_TESTED/N/A/EXCEPTION`, which release evidence covers, and reassessment triggers. When requirements connect to **traceable evidence instead of green dashboard labels**, ASVS becomes a practical tool for verifying **Secure Design Principles** decisions before and after deployment.
