# Code review: Evidence-based source code review in Secure Development

## 1. Learning objectives

After studying this lesson, learners can:

1. Explain what **code review** is, why it supports software quality, and how it functions as an **evidence-evaluatable security control**.
2. Distinguish logic/maintainability reviews from **security-focused code review**, design review, static analysis, dynamic testing, penetration testing, and auditing.
3. Establish a review workflow driven by **risk, change scope, trust boundaries, data, business logic, and sensitivity** rather than line count alone.
4. Read a pull request following the flow **requirements → data flow → attack surface → security invariant → code path → tests → evidence → decision**.
5. Identify common flaws: authentication/authorization, IDOR/BOLA, injection, secret exposure, cryptography misuse, insecure deserialization, business logic, race conditions, logging, and insecure configuration.
6. Formulate review questions and require **positive, negative, abuse-case, and failure tests** capable of proving or refuting a security claim.
7. Conduct reviews for **Java/Spring Boot** applications, covering Spring Security, repositories, REST APIs, async jobs, transactions, KMS, and provider integrations.
8. Distinguish **reviewed, approved, merged, deployed, verified, and assured**; understand why an approval stamp does not equate to a secure system.
9. Define rules for reviewers, separation of duties, branch protection, finding management, exceptions, and evidence provenance.
10. Measure code review effectiveness, evaluate design/operating effectiveness, and integrate reviews into a continuous security assurance program.

This lesson belongs to the **Secure development** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module builds an **evidence-based** approach to assess whether a system satisfies security objectives, from risk analysis and requirements to security controls, testing, auditing, remediation, and continuous security assurance operations. Accordingly, the focus is not “Did someone click Approve?” but **“How were risk-creating assumptions and code paths evaluated; what did the reviewer inspect; how were findings handled; and what evidence binds the review to the running code?”**

## 2. What is code review?

**Code review** is the activity in which one or more qualified people inspect source code changes and related components, before or after a workflow integration point, to detect defects, confirm requirements, and improve understandability, maintainability, testability, and operability.

For security, code review analyzes how code handles **identity, permissions, inputs, state, resources, data, trust boundaries, faults, and failure modes** to determine whether security requirements and controls are properly implemented.

Examples:

- A user logs in validly, yet can they request another tenant's data?
- Does a denied request create a job or write a file before permissions are checked?
- Do service tokens used to call providers appear in exceptions/logs?
- Does retrying the same transfer command execute the transaction twice?
- Does a worker accept forged payloads or process jobs after permissions are revoked?
- Does a default configuration expose administrative endpoints in production?
- Does sensitive data leak through debug logs, queues, caches, exports, or test fixtures?

Code review uncovers flaws scanners cannot infer from business context, such as **“the transaction creator must not self-approve”** or **“tenant A must not export tenant B's records.”**

### 2.1. Review is not the sole evidence

A reviewer confirming that code checks authorization provides **design/implementation evidence**. Concluding that the control operates at runtime also requires within scope:

- Tests exercising valid subjects, resources, actions, and negative cases.
- CI/test reports bound to the commit/build.
- Branch/merge evidence and deployed artifact records.
- Runtime configuration/policy verification.
- Audit logs or independent retesting where risk demands.

Never promote “review approved” to “production security assured.”

### 2.2. Code review is both a preventive and detective control

- **Preventive:** branch protection blocks merging until mandatory approvals exist.
- **Detective:** reviewers or tools detect security gaps.
- **Corrective:** the author fixes the code and adds tests; the reviewer retests or inspects the diff.
- **Assurance:** records who inspected, criteria, findings, actions, code versions, and limitations.

A checkbox-only workflow lacking quality review may exist formally while exhibiting **low operating effectiveness**.

## 3. How code review connects to SDLC and security assurance

```mermaid
flowchart LR
    R["Risk & Threat Model"] --> REQ["Security Requirements"]
    REQ --> DES["Design & Trust Boundaries"]
    DES --> CODE["Code Change / PR"]
    CODE --> REVIEW["Human Code Review"]
    CODE --> TOOLS["Automated Checks"]
    REVIEW --> FIX["Findings & Remediation"]
    TOOLS --> FIX
    FIX --> TEST["Positive / Negative / Failure Tests"]
    TEST --> GATE["Merge / Release Decision"]
    GATE --> DEPLOY["Deploy Identified Artifact"]
    DEPLOY --> VERIFY["Runtime Verification"]
    VERIFY --> ASS["Assurance Evidence & Residual Risk"]
    ASS -. "Feedback" .-> R
```

Across the development lifecycle:

1. **Before coding:** define risks, trust boundaries, security objectives, invariants, and testable requirements.
2. **During implementation:** make small, scoped commits; keep secrets/PII out of the repository.
3. **When opening a PR:** author documents before/after behavior, risk impact, tests/evidence, migrations, and rollback.
4. **During review:** inspect logic, boundaries, bypass paths, and test coverage.
5. **When fixing findings:** record comment context, resolving commit, and verification results.
6. **At merge:** confirm conditions, still-valid approvals, and protected branches/commits.
7. **At release:** bind commit SHA, artifact digest, config, and actual environment.
8. **Post-release:** verify behavior within scope and monitor drift/incidents to refine checklists.

**Security code review** does not replace a full assurance program; it is one link in the chain risk → requirements → controls → verification → evidence → decision.

## 4. Distinguishing review and testing activities

| Activity | Target | Strengths | Limitations |
| --- | --- | --- | --- |
| **General code review** | Diffs, APIs/contracts, logic, readability | Correctness, maintainability, integration | May lack security context |
| **Security-focused review** | Threat scenarios, data flows, authz, trust boundaries, failure paths | Understands business logic and complex exploit paths | Depends on reviewer capability/scope |
| **Architecture/design review** | Models, ADRs, boundaries, control choices | Catches design flaws before coding | Does not prove implementation |
| **SAST** | Source/bytecode | Repeatable, automated scanning of known bug patterns | False positives/negatives; lacks business context |
| **SCA** | Dependencies/SBOMs | Identifies packages, versions, and advisory matches | Does not confirm whether a flaw is exploitable in use case |
| **Secret scanning** | Source/history/artifacts | Finds leaked credentials or secret patterns | Does not replace key management or validity checks |
| **DAST/API testing** | Running system | Verifies API/network runtime behavior | Limited by endpoint/input discovery and auth context |
| **Fuzzing/property testing** | Parsers, inputs, invariants | Discovers unexpected edge cases | Requires oracles and runtime bounds |
| **Penetration testing** | Defined paths in a deployed system | Tests realistic exploit chains | Bounded by time/scope; does not replace continuous review |
| **Audit/assurance assessment** | Control design/operation/evidence | Concludes against requirements, period, and scope | Does not independently generate technical coverage |

Combine activities; never count a passing SAST run, a passing unit test, and one approval as three independent proofs if all three rely on the same flawed assumption.

## 5. Which changes need deep security review?

Not every change needs the same review depth. Apply **risk-based triage**.

A PR generally warrants high-priority security review if it modifies:

- Authentication, MFA, sessions, tokens, or identity federation.
- Authorization, tenant isolation, permission mappings, or access delegation.
- KMS, cryptography, certificates, secrets, or key lifecycles.
- Payments, balances, approvals, idempotency, fraud, or financial accounting.
- Input parsing, deserialization, file uploads, template rendering, or shell execution.
- Public-facing APIs or trust-boundary crossings.
- PII, privacy purposes, data exports, retention, deletion, or analytics.
- External integrations, webhooks, signing, callbacks, or supplier SDKs.
- Brokers/queues, workers, scheduled jobs, or retry/concurrency logic.
- Cloud IAM, networking, IaC, containers, CI/CD pipelines, or deployment configs.
- Admin/debug/support/feature flags/break-glass paths.
- Logging, auditing, monitoring, or incident evidence.
- Dependencies with security advisories or risky versions.
- Migrations altering data schemas, permissions, or encryption.

### 5.1. High risk does not require a large diff

Removing `@PreAuthorize` on a single line, dropping `AND tenant_id = ?` from a query predicate, or setting `permitAll()` on a new route can carry greater risk than a thousand-line refactoring PR.

A simple prioritization mental model:

```text
Review Priority ~
  Impact of misuse
  × Exposure / accessibility
  × Probability of control failure
  × Change complexity and novelty
  × Uncertainty / evidence gaps
```

This is a mental model, **not a formal scoring scale**. Organizations can define Critical/High/Standard tiers with matching reviewer skills and gates, without pretending arbitrary multiplication yields scientific precision.

### 5.2. Assessing impact per object

A seemingly pure performance optimization can break authorization if caches omit tenant/subject keys; a logging tweak can create disclosure; shifting a transaction boundary can break idempotency. Reviewers should ask **“which security assumptions does this change shift?”** rather than merely reading the ticket title.

## 6. Review scope: looking beyond the diff

Reading only red/green diff lines easily misses execution paths.

Areas to examine across **the PR and its surrounding context**:

1. Requirements, tickets, threat models/ADRs, and acceptance criteria.
2. API routes, controllers, middleware/filters.
3. Service methods, policy decisions/enforcement.
4. Repositories/queries and data models.
5. Async brokers, producers, consumers, schedulers, DLQs.
6. Configs, feature flags, IAM, IaC, and environments.
7. Dependencies, generated code, serializers, schemas/migrations.
8. Error handling, logs, metrics, traces, and audits.
9. Tests, fixtures, stubs, and missing negative cases.
10. Callers/consumers of modified functions and alternative entry points.

### 6.1. “Diff view” and “call graph view”

- **Diff view:** where were changes made?
- **Call graph view:** who can invoke that code, and under which credentials/contexts?
- **Data flow view:** from which sources to which sinks does data travel, and across which boundaries?
- **State view:** before/after the action, what can races or retries mutate?
- **Deployment view:** which configuration and build actually run?

Reviewers may use caller-search or call-graph tools within authorized scope, but conclusions must rest on **reachable execution paths**, not mere function-name string matches.

### 6.2. Review scope must state limitations

A review focused on an export endpoint must not imply the entire user-management subsystem was reviewed. Record explicit scope: packages/classes/routes, trust boundaries, data flows, versions, tests, and exclusions. When skipping large generated diffs or out-of-time areas, state that explicitly rather than claiming a comprehensive review.

## 7. Roles and separation of duties

| Role | Responsibility |
| --- | --- |
| **Author** | Explains changes, risks, tests, remediation, and limitations |
| **Peer Reviewer** | Evaluates logic, code quality, maintainability, and tests |
| **Security Reviewer/AppSec** | Threat scenarios, trust boundaries, crypto/authz/data handling, and negative cases |
| **Service/Code Owner** | Confirms domain invariants, design, and operational impact |
| **Data/Privacy Owner** | Verifies purpose, classification, access, retention, and individual rights |
| **Platform/IAM Reviewer** | Cloud permissions, infrastructure, identity, delivery pipelines |
| **QA/Test Engineer** | Reviews test strategy, regressions, and failure cases |
| **Risk Owner** | Decides residual risk/exceptions within authority |
| **Release/Change Authority** | Verifies release gates and evidence prior to deployment |
| **Independent Assessor/Audit** | Evaluates control effectiveness and evidence sufficiency within scope |

Roles may overlap depending on team size, yet high-risk changes require appropriate **independent challenge**. Never let an author self-approve security-critical changes by circumventing process rules.

### 7.1. Qualified reviewers matter more than reviewer count

Two approvals from reviewers who do not understand authorization carry less value than one review by someone with the right expertise alongside trustworthy tests. Code ownership, system familiarity, and training should guide reviewer assignment.

### 7.2. Avoiding “rubber-stamp approvals”

Warning signs: instant approvals on huge PRs, unread diffs, ignored test failures, unresolved threads left unchecked, or reviewers lacking context. Address **review load, PR size, checklists, and reviewer readiness** rather than merely bumping mandatory approval counts.

## 8. Pull request review workflow

```mermaid
flowchart TD
    A["PR ready: scope, context, tests"] --> B{"Risk triage"}
    B -->|"High risk"| C["Domain + security specialist review"]
    B -->|"Standard"| D["Peer / code-owner review"]
    C --> E["Review changes + surrounding paths"]
    D --> E
    E --> F["Threat / invariant / abuse-case review"]
    F --> G["Positive, negative, failure tests"]
    G --> H{"Open blocking finding?"}
    H -->|"Yes"| I["Fix, re-test, re-review"]
    I --> E
    H -->|"No"| J["Approval under branch rules"]
    J --> K["Merge identified commit"]
    K --> L["Deploy + verify, record evidence"]
```

### 8.1. Step 1 — preparing the PR

A PR description may include:

- **Why:** requirement and business objective.
- **What:** behavior and data-flow changes.
- **Risk:** sensitive data, users/tenants, permission/secret/network changes.
- **Security assumptions:** trust boundaries and invariants that must hold.
- **Tests:** commands/results, negative scenarios, and scope.
- **Migration/deployment:** configs, rollout, rollback, and key/schema dependencies.
- **Evidence:** issues/ADRs, test reports, design reviews, and policy revisions.
- **Known limitations:** untested environments, dependencies, or open findings.

Avoid pasting raw tokens, credentials, or real PII into PR descriptions.

### 8.2. Step 2 — ordered review

1. Understand requirements and what defines “correct.”
2. Identify actors and data classifications.
3. Map request/data flows and trust boundaries.
4. State security invariants.
5. Read the diff; inspect surrounding call sites and sinks.
6. Think like a legitimate user attempting to misuse permissions.
7. Inspect inputs, state, side effects, and failure behaviors.
8. Read tests to see what is genuinely proven.
9. Check config/IAM/dependency/delivery changes.
10. Record findings with evidence, severity, remediation, and owners.
11. After fixes, review the **new changes**—never accept a bare “fixed.”
12. Approve strictly within the inspected scope.

### 8.3. Step 3 — post-approval checks

Check whether reviews remain valid after force-pushes/new commits, whether branch protection requires fresh approvals, whether CI ran against the merge result/relevant commit, and whether all required checks bind to the exact SHA.

## 9. Security invariants give reviews clear criteria

An **invariant** is a condition that must hold before, during, and after a flow, including during errors and concurrency.

Example funds-transfer system:

- Users only view transactions belonging to tenants they are authorized for.
- Creators cannot self-approve when policy requires dual control.
- One idempotency key within the same business scope creates at most one logical transfer.
- Transaction balances cannot go negative if forbidden by business rules.
- Tokens/secrets never appear in responses, logs, or events.
- Workers never read another tenant's data via broad service-account permissions.
- Denied APIs create no sensitive side effects.
- Critical audit records accurately reflect actor, action, resource, and outcome.
- Failed operations never automatically fall back to weaker configurations.

### 9.1. Turning invariants into reviewer questions

| Invariant | Review question | Negative/failure test |
| --- | --- | --- |
| Tenant isolation | Are there a trusted tenant source and query predicate? | Valid token A accesses object B |
| Approval separation | Are pre/post states and approver identity verified? | Creator attempts self-approval |
| Idempotency | Are there unique business keys and atomic state? | Retries/concurrent same-key requests |
| Data minimization | Do DTOs contain only allowed fields? | Low-privilege caller receives no PII |
| Fail secure | Do KMS/IdP/policy outages trigger weak fallbacks? | Fault-injection timeout |
| Audit integrity | Do denied operations log cleanly without secrets? | Error/deny log inspection |
| Event authenticity | Do workers verify messages/provenance? | Fake producer/replayed job |

Reviewers must not be satisfied by asserting “HTTP 403” if the token was expired, the request never reached the target code path, or side effects occurred prior to blocking.

## 10. Authentication and session review checklist

Questions:

- Are tokens/cookies/certificates verified via trusted libraries?
- Are issuer, audience, signature, expiry, and allowed algorithms validated?
- Could an access token be misused outside its intended purpose?
- Do session cookies carry appropriate `Secure`/`HttpOnly`/`SameSite` flags?
- Is CSRF protected on endpoints relying on cookie authentication?
- Is MFA/step-up enforced per risk, with bypass/recovery paths protected?
- Are passwords handled with appropriate password hashing/KDFs rather than stored in plaintext?
- Do credential resets/changes revoke/rotate sessions per policy?
- Do login errors cause user enumeration or sensitive info disclosure?
- How long can a disabled account or role-changed user keep using old sessions?
- Do API clients genuinely validate TLS/hostnames without trust-all settings?
- Are brute-force/credential abuse attempts monitored and rate-limited appropriately?

**Note:** Never treat “Spring Security dependency is present” as proof that every route enforces proper authentication/authorization. Filter chains, matchers, method security, WebSockets/internal calls, and path normalization must all be checked in scope.

## 11. Authorization and tenant isolation review checklist

This is a high-risk area in multi-tenant systems.

- Do all sensitive actions enforce server-side authorization?
- Does policy distinguish **subject–action–resource–context**, not just generic roles?
- Are resource IDs resolved from trusted sources rather than trusting client-supplied owners/tenants?
- Do service/repository queries include tenant/owner predicates?
- Do bulk/search/export/download paths enforce the exact same policies?
- Do admin/debug/legacy endpoints create bypasses?
- Do object storage URLs and cache keys enforce proper scoping?
- Does authorization run **before side effects** (enqueuing, publishing, writing, external calls)?
- Do workers/schedulers enforce matching policies when receiving jobs?
- Do long-lived jobs need re-checks when permissions/revocations change?
- Do service accounts/batch jobs exceed user delegation scope?
- Does permission inheritance/group membership cause privilege creep?
- Are row-level security or application-layer controls tested uniformly?
- Do denied responses leak resource existence or metadata?
- Are there tests with an authenticated subject and a real resource in another tenant?

### 11.1. Spotting IDOR/BOLA

An API receiving `GET /transactions/{id}` may call `findById(id)` and return the entity. Even when authenticated, per-record authorization might not occur. BOLA/IDOR is a **resource-level** risk; fixes must verify subject/tenant/owner/relationship at a trusted boundary and enforce predicates at the data layer.

### 11.2. Different resource types need different rules

Permission to view a transaction does not imply permission to export CSVs, approve refunds, update beneficiaries, or view audit evidence. Reviewers must assess **action-level** permissions and data classifications rather than generalizing one role across all actions.

## 12. Input validation, injection, and output handling

### 12.1. Input validation

Inspect:

- Types, lengths, encodings, schemas, enums, allowed values, and business constraints.
- IDs, URLs, file paths, filenames, headers, content types, and multipart handling.
- Null/empty values, overflows/underflows, timezones, and unexpected Unicode.
- Separating syntax validation from authorization/business invariants.
- Clear normalization for values passed to queries, commands, templates, logs, or external APIs.
- Never relying on client-side validation as the sole security boundary.

### 12.2. Injection

Paths to inspect:

| Area | Risk | How to review |
| --- | --- | --- |
| SQL/JPQL | Query concatenation from input | Parameterized queries, allowlists for dynamic identifiers |
| Shell/process | Command injection | Avoid shells, separate argument arrays, command allowlists |
| HTML/template | XSS/SSTI | Context-aware output encoding, template sandboxes |
| XML | XXE/entity expansion | Secure parser config, external entities disabled as needed |
| JSON/query DSL | Injection into search/filters | Strong schemas and typed query builders |
| LDAP/NoSQL | Injection into filters/queries | Structured binding/query APIs |
| Path/file | Traversal, symlinks | Canonical paths, allowed roots, safe file operations |
| SSRF | Server fetches client-controlled URLs | Endpoint allowlists, DNS/IP checks, egress policies |

**Parameterized SQL** does not handle dynamic table/column names: identifiers need explicit allowlists. Input validation does not replace authorization.

### 12.3. Output and error handling

- APIs return minimal DTOs; avoid serializing raw sensitive entities.
- HTML/JSON/CSV outputs require context-appropriate encoding.
- Exported CSVs can trigger formula injection in spreadsheets; apply appropriate policies/encoding.
- Error messages must never leak SQL, stack traces, tokens, keys, or internal topology.
- Consistent HTTP status/error bodies that preserve monitoring and user experience.
- Logging inputs must not introduce log injection or PII exposure.

## 13. Secret, cryptography, and key-management review

Questions for code handling secrets/crypto:

- Are secrets/keys hardcoded, committed in fixtures, or baked into container images?
- Does the app fetch secrets from approved providers via runtime identity?
- Can tokens/keys appear in exception/debug logs?
- Does encryption use approved algorithms/modes, nonce/IV strategies, and authenticated encryption where needed?
- Are AEAD tags verified before consuming plaintext; does AAD bind appropriate context?
- Are encrypt, hash, HMAC, and digital signatures properly distinguished by goal?
- Do TLS clients strictly preserve certificate/hostname verification (no trust-all)?
- Are key versioning, rotation, revocation, and expiry supported?
- Do KMS roles enforce least privilege without out-of-purpose decryption rights?
- Do error/fallback paths revert to plaintext or weak fallback keys?
- Do backups/exports/logs retain plaintext copies?
- Are crypto libraries maintained and configured against versioned baselines?

### 13.1. Secret scanning has limits

Finding no secrets in a new commit does not prove secrets were never exposed in Git history or runtime. If a real credential is found, **do not merely delete the line of code**: revoke/rotate it, assess prior usage, clean up exposure, and record the incident/evidence per process.

### 13.2. Do not invent crypto

Reviewers should challenge custom encryption/hashing/signing, unmanaged random nonces, ad-hoc string comparisons for signatures, unauthenticated encryption modes, or arbitrary algorithm choices. Request crypto specialist review, test vectors, and threat analysis when warranted.

## 14. Business logic, consistency, and concurrency

Security vulnerabilities frequently reside in business logic rather than obviously dangerous functions.

Examples:

- Staff self-approving transactions they created.
- Modifying the amount after approval while keeping the old approval.
- Late requests executing under revoked tokens/permissions.
- Two concurrent withdrawals both reading the pre-deduction balance.
- Payment retries creating duplicate transfers.
- Idempotency keys unbound to tenant/actor/action.
- Jobs re-running after recovery and bypassing state constraints.
- Workflows allowing unauthorized state transitions.

### 14.1. State-machine review

Reviewers should enumerate:

- Valid states and transitions.
- Who is permitted to execute each transition?
- Preconditions and postconditions?
- Which side effects execute before/after commit?
- What happens on retries, timeouts, exceptions, and rollbacks?
- Is atomicity enforced by the DB, application locks, or a distributed coordinator?
- Are optimistic locking/versions, unique constraints, or outbox patterns needed?
- Are admin/manual override paths audited?

### 14.2. TOCTOU and time-of-check/time-of-use

If code checks permissions or state and acts later, permissions/state can change in between. Assess transaction isolation, reauthorization, concurrency controls, version checks, and business invariants at write time—not solely in the UI.

### 14.3. Async jobs and replay

A signed job or message from a trusted broker can still be a **valid but stale job**, requiring idempotency and TTL/state policies. Reviewers must ask not only “is the message authenticated?” but “is this message still authorized to trigger this side effect?”

## 15. Data protection, privacy, and logging

For personal, financial, or confidential data:

- Are data classification and purpose clear?
- Do APIs/DTOs return minimal fields per role?
- Are identifiers kept out of URLs, errors, analytics, or responses where unnecessary?
- Do databases/logs/caches/queues/exports/backups have matching protection policies?
- Is data access governed by tenant/owner/relationship?
- Do deletion/retention flows cover indexes, copies, and vendors?
- Is encryption aligned with the threat model while keeping decryption rights restricted?
- Do logging/auditing support investigations without copying raw PII?
- Do support/admin elevated accesses have controls and reviews?
- Do data migrations/ETLs alter purpose or trust boundaries?

### 15.1. Reviewing audit trails

An audit event may need actor reference, action, resource, decision/outcome, correlation ID, policy/build version, and timestamp. Never log raw access tokens, passwords, private keys, or sensitive payloads “just to have evidence.”

Never assume “an audit event exists” means **the operation was blocked**: reconcile enforcement outcomes against actual resource side effects.

## 16. Frameworks, dependencies, IaC, and CI/CD

Code review must cover non-application-code changes:

- **Dependencies:** packages/versions, origins, lockfiles, SBOMs, transitive risks, unmaintained libraries.
- **Builds:** plugins, scripts, registries, reproducibility, artifact signing/provenance.
- **CI/CD:** workflow permissions, protected variables, unsafe pull-request triggers, deploy secrets, branch/environment rules.
- **IaC/cloud:** IAM roles, wildcard resources, security groups, storage ACLs, public exposure, backup encryption, network ingress/egress.
- **Containers:** base images, runtime users, capabilities, mounted secrets, read-only filesystems, image provenance.
- **Kubernetes:** service accounts, RBAC, NetworkPolicy, admission policies, secret mounting.
- **Configs:** default credentials, debug flags, public management endpoints, feature flags, and fallbacks.
- **Infrastructure observability:** audit logging enabled, retention, and protection.

### 16.1. Supply-chain evidence

An SCA finding may require inspecting package versions, exploitability, and exposure before deciding. Do not treat “dependency update merged” as proof the fix is running; check build artifacts and deployment mappings.

### 16.2. Reviewing pipeline files is security review

A CI workflow change granting repo write permissions or exposing secrets to fork-controlled events can be critical even with zero application code changes. Enforce **code owners and required reviews for security-critical configuration**.

## 17. Java/Spring Boot: BOLA example in a report API

### 17.1. Context

A multi-tenant money-transfer platform lets reconciliation staff export reports. Users authenticate via OAuth2/OIDC and hold the `REPORT_EXPORT` role. The API takes a report ID from the path and returns data.

**Requirement:** callers may export only reports belonging to their granted tenant and resource scope; responses must contain only approved fields. Holding the export role must not allow reading reports from other tenants.

### 17.2. Error-prone example

```java
// INSECURE PSEUDOCODE, for defect identification only.
@GetMapping("/reports/{id}/download")
public ReportDto download(@PathVariable UUID id) {
    Report report = reportRepository.findById(id)
        .orElseThrow(NotFoundException::new);
    return ReportDto.from(report);
}
```

If the gateway checks only authentication/generic roles, this code can return another tenant's report whenever a caller knows the ID. Furthermore, `ReportDto.from(report)` risks leaking excess fields if mapping lacks policy constraints.

### 17.3. Questions reviewers must ask

- Is tenant scope taken from the verified token or a request parameter?
- Does the token have valid issuer/audience/scope and an active session?
- Is the report ID checked for owner/tenant and status before returning?
- Does the repository query enforce a tenant predicate?
- Are `VIEW_REPORT` and `EXPORT_REPORT` distinguished?
- Are field-level export policies and rate limiting enforced?
- Can reports be downloaded via presigned URLs? If so, do URLs enforce expiry/owner checks?
- Do audit events capture actor/report/result without leaking contents?
- Do bulk export/search/worker paths enforce equivalent permissions?
- How are permission changes between job creation and download handled?
- Does a denied request enqueue jobs or issue URLs?

### 17.4. Remediation sketch

```java
// Teaching pseudocode: services and DTOs must be implemented separately.
public DownloadTicket issueDownload(
        AuthenticatedPrincipal caller, UUID reportId) {

    ReportMetadata resource = reportMetadata.find(reportId)
        .orElseThrow(NotFoundException::new);

    PolicyResult result = policyService.authorize(
        caller.subjectId(),
        "REPORT_EXPORT",
        resource,
        caller.assuranceContext());

    if (!result.isPermit()) {
        securityAudit.recordDeniedExport(
            caller.subjectId(), reportId, result.reasonCode());
        throw new AccessDeniedException("Not authorized");
    }

    // Data layer also binds tenant/resource, not trusting the gateway alone.
    ReportData data = reportRepository
        .loadExportableByIdAndTenant(
            reportId,
            result.approvedTenantId(),
            result.allowedFields())
        .orElseThrow(NotFoundException::new);

    // Ticket carries scope/expiry; the download path must validate authorization.
    return downloadService.createScopedTicket(
        caller.subjectId(),
        reportId,
        result.approvedTenantId(),
        result.allowedFields(),
        data);
}
```

**What cannot be concluded from pseudocode:** whether policy evaluation and queries execute accurately, whether tickets prevent replay/handle revocation, whether field projection holds, whether object storage can be bypassed, whether logs leak data, and whether the release runs this exact version. All of these require testing.

### 17.5. Proving the fix instead of saying “added an if”

Require positive tests for tenant A authorized to export report A, negative tests with a valid tenant B token accessing report A, view-only role denial tests, unapproved-report denial tests, revoked-URL tests, and tests confirming no files/jobs are created on denial.

## 18. Java/Spring Boot: testing across authorization boundaries

A good review verifies **the exact cause of denial**, not merely the HTTP status.

```gherkin
Feature: Tenant-scoped report export

  Scenario: Authorized exporter downloads own tenant report
    Given user Alice belongs to tenant A with REPORT_EXPORT permission
    And report R1 exists and belongs to tenant A
    When Alice requests export of R1
    Then the request is permitted
    And the file contains only policy-approved fields

  Scenario: Valid user cannot export another tenant report
    Given user Bob has a valid session and REPORT_EXPORT role for tenant B
    And report R1 exists and belongs to tenant A
    When Bob requests export of R1
    Then access is denied
    And no export job or file is created
    And the audit event records a denied decision without customer data

  Scenario: A revoked exporter cannot use a pending ticket
    Given Alice previously had export permission
    And Alice's permission is revoked before download
    When Alice uses the pending download ticket
    Then the policy-defined revocation behavior is enforced
    And the result is recorded for investigation
```

### 18.1. Required test matrix

| Test | Input/Context | Expectation | Evidence |
| --- | --- | --- | --- |
| CR-01 | Valid user/tenant/report/action | Permit, approved fields only | Integration test |
| CR-02 | Valid token, different tenant | Deny, no side effects | Negative test + DB/object check |
| CR-03 | View-only role requesting export | Deny | Policy test |
| CR-04 | Non-existent resource | No metadata leaked | Response/security review |
| CR-05 | Guessable report ID | Denied per resource | BOLA test |
| CR-06 | Expired or revoked export ticket | Blocked per policy | Ticket validation test |
| CR-07 | Out-of-scope direct storage URL | Download blocked | Storage policy test |
| CR-08 | Worker receives forged job from wrong producer | Rejected | Queue identity/auth test |
| CR-09 | Policy service timeout | No allow fallback | Failure injection |
| CR-10 | Auditing/logging on exception | No PII/secrets leaked | Log inspection |
| CR-11 | Retry/concurrent exports | No out-of-policy side effects | Concurrency test |
| CR-12 | Different region deployment | Same policy or explicit exception | Runtime config/region test |

### 18.2. Reviewing test code matters too

If Bob's test uses an invalid token, the test passes due to authentication failure without proving authorization. If report R1 does not exist, a 404 does not prove tenant isolation. Inspect test **preconditions and oracles**, not merely test names.

### 18.3. Avoid unnecessary real data

Use synthetic fixtures distinguishing tenants, roles, owners, and states. Keep real access tokens, private keys, and real customer records out of test outputs, snapshots, and PR comments.

## 19. Summary of the code and test evaluation phase

A justified review decision must answer: **why the change is needed; which resources and trust boundaries are affected; which invariants must hold; which code paths the reviewer inspected; which negative/failure tests support it; which findings remain open; and who accepts remaining limitations.**

This forms the foundation connecting code review to evidence packages, release decisions, and continuous security assurance in the sections below.

## 20. Review comments: writing actionable feedback

Effective security reviews both **pinpoint real flaws** and help authors understand safe criteria. Comments should distinguish:

- **Blocking finding:** evidence of a violated requirement/security invariant or unacceptable risk to merge.
- **Question:** insufficient context to conclude; requires clarifying behavior, trust boundaries, or assumptions.
- **Suggestion:** readability, maintainability, or defense-in-depth improvement, not necessarily blocking.
- **Positive evidence:** a key invariant/test confirmed by the reviewer.
- **Out-of-scope observation:** related issue needing a separate ticket and risk triage.

### 20.1. Example of a strong comment

> **Security finding — Authorization, blocking.** In `downloadReport(id)`, `findById(id)` does not bind the resource to the caller's tenant. A user holding `REPORT_EXPORT` in tenant B can probe tenant A's reports. Please enforce subject/resource/action authorization, scope the query by tenant, check alternative download paths, add a negative test with a valid tenant B token against an existing report A, and verify no file/job is created prior to denial.

This comment specifies:

1. Code location and defect condition.
2. Violated security requirement/boundary.
3. Verifiable abuse scenario.
4. Remediation direction without over-constraining implementation.
5. Evidence/tests needed to close the finding.

### 20.2. Inadequate feedback

- “Security issue, fix it”: lacks location, risk, action.
- “Fix authorization”: omits resource/action.
- “SAST is green”: fails to address business logic.
- “Tested”: omits environment, test cases, or outcomes.
- “Approved due to tight deadline”: lacks a valid residual risk decision.

Maintain respectful tone focused on **code, invariants, and evidence**; never attribute personal motives.

## 21. Findings: recording, assessing, and treating

A finding should contain:

| Field | Content |
| --- | --- |
| Finding ID | Unique ID linked to review/PR |
| Title | Concise summary naming the control |
| Location | Commit SHA, file/line, or call path |
| Requirement/control | Protection objective under assessment |
| Scenario | Preconditions, attacker/caller, action, and outcome |
| Impact | Confidentiality/integrity/availability/privacy/business |
| Likelihood/exposure | Exploitation conditions and exposure scope |
| Severity/priority | Per organizational methodology, with rationale |
| Evidence | Safe code excerpts, tests, configs, redacted logs |
| Owner | Assignee/team fixing and reviewer |
| Status | Open, triaged, fixed, verified, accepted exception, etc. |
| Remediation | Code/config/test changes and rollout plan |
| Retest | Method, commit/build/environment, result |
| Residual risk | Unresolved items and approver |

### 21.1. Severity differs from priority

- **Severity:** impact/risk level of the finding in context.
- **Priority:** remediation ordering driven by severity, exposure, exploitability, dependencies, deadlines, and business constraints.

Never rely solely on CVSS for business-logic findings. A “wrong-account money transfer” flaw may carry no CVE or scanner rule match yet still be critical.

### 21.2. Do not treat “resolved comment” as verified finding

Marking a thread resolved may merely mean discussion ended. Verify:

- Did the diff actually fix the right code path?
- Did tests reproduce the bug pre-fix and pass post-fix?
- Do unfixed sibling paths remain?
- Did the merge commit/PR include the fix?
- Do runtime deployment and data migration need extra proof?
- Was finding status updated per evidence and risk owner?

### 21.3. Useful lifecycle states

```text
OPEN
  -> TRIAGED
  -> IN_REMEDIATION
  -> FIX_IMPLEMENTED
  -> RETESTED_PASS / RETESTED_FAIL / PARTIAL
  -> VERIFIED_CLOSED

OPEN / TRIAGED
  -> EXCEPTION_REQUESTED
  -> RISK_ACCEPTED_WITH_SCOPE_AND_EXPIRY
  -> REASSESS_AT_EXPIRY
```

“Accepted risk” is not “control passed.” It is an authorized, conditional, time-bound decision requiring separate monitoring.

## 22. Risk-based review gates and branch protection

Not every PR needs dedicated AppSec review, yet security-critical changes require risk-proportional governance.

| Risk class | Suggested review | Merge conditions |
| --- | --- | --- |
| **Standard** | Peer/code owner familiar with domain | Automated checks and review per policy |
| **Elevated** | Domain reviewer + security-versed reviewer | Security-impact checklist, negative tests, and proper approvals |
| **Critical** | Independent security review and risk/change owner | Special evidence: design, abuse cases, tests, migration/rollback, open-finding decisions |
| **Emergency** | Fast-track per approved process | Bounded scope, audit, owner, post-check, and mandatory follow-up |

This is an **illustrative classification**, not a mandatory threshold for all organizations.

### 22.1. Branch protections to verify

- Required reviewers and code-owner rules.
- No arbitrary self-approval or security-rule bypasses.
- Do approvals persist across new commits or require re-review?
- Required CI checks bound to exact merge/commit SHAs.
- Signed commits or artifact provenance where policy mandates.
- Protected branches/tags and force-push restrictions.
- Workflow permissions and separation across build/deploy/approve.
- Periodic review of merge/release/bypass privileges.
- Can repo admins disable branch rules, and is that audited?

### 22.2. Gates must inspect outcomes, not mere presence

For example, a rule requiring “SAST completed” passes even with untriaged high findings; or “tests passed” passes when the suite lacks relevant negative cases. Gates should check **blocking severity, findings, test relevance, scope, and exceptions**.

### 22.3. Merge ≠ Deploy ≠ Secure

- **Approved:** reviewer agrees within scope.
- **Merged:** commit entered branch per workflow.
- **Built:** artifact produced from specific source and dependencies.
- **Deployed:** artifact/config actively running in environment.
- **Verified:** tests or observations validated the control in scope.
- **Assured:** claim concluded with justification, stated assumptions/limitations, and residual risk.

Reports must never interchange these statuses.

## 23. Evidence: what must code review prove?

For the objective “every high-risk change receives security review prior to release,” demonstrate both **design effectiveness** and **operating effectiveness**.

### 23.1. Design effectiveness

- Policy defines which changes require review.
- Resources/risk classes have owners.
- Reviewer selection, independence, and competencies are appropriate.
- Branch rules/merge gates prevent bypass.
- Scope, checklists, findings, and approvals are defined.
- Negative/failure tests are required when risk warrants.
- Exception and emergency procedures exist.
- Mechanism links commit, PR, build, deployment, and evidence.

### 23.2. Operating effectiveness

Within the assessment period:

- Select an accurate population of PRs/changes (including hotfixes, bot commits, config changes).
- Verify each sample held required reviewers/approvals at merge time.
- Check timestamps and commit SHAs: review preceded merge and remained valid.
- Check CI/test/security findings and waiver rationales.
- Confirm code owners/security reviewers actually examined real risks.
- Reconcile deployment provenance and change tickets.
- Check post-hoc emergency/exception reviews and finding closures.
- Inspect bypass events, admin overrides, and policy drift.

### 23.3. Evidence integrity/provenance

A screenshot of “PR Approved” lacks critical attributes. Stronger evidence includes:

- Immutable/auditable PR ID, repository, and target branch.
- Base/head/merge commit SHAs.
- Reviewer identities/roles and approval timestamps.
- Review comments/threads/finding IDs.
- CI run IDs and SHA-bound test reports.
- Branch protection/ruleset revision.
- Build artifact digest and deployment ID.
- Exception ID, scope, expiry, and risk owner.
- Collector, collection timestamp, retention, and integrity controls.

If repository hosting provides audit/API exports, use them to collect provenance-backed evidence; never copy raw secrets or PII.

## 24. Claim–Argument–Evidence for code review

Example **Claim CR-SEC-001**:

> Changes affecting Transfer API authorization are reviewed prior to merge against tenant isolation, least privilege, and failure-safety criteria, with critical findings remediated or governed by authorized risk decisions.

**Argument:**

1. Security-impact triage identifies authz changes.
2. Code-owner/security reviewers are assigned.
3. Reviewers inspect subject–action–resource policies and query boundaries.
4. Negative cross-tenant tests execute on the reviewed commit.
5. Blocking findings close with retests; exceptions carry owners/expirations.
6. Branch rules block merges missing criteria.
7. Deployment traces merged SHA to artifact/runtime.

**Evidence:** ticket/risk mappings; PR diffs; review comments; approval timelines; CI tests with test case IDs; branch rule exports; build/deploy mappings; finding closures and exception records.

**Assumptions:** repository inventory is complete; review logs are untampered; required checks were not bypassed outside audit; testers use representative fixtures.

**Limitations:** may exclude bypasses via legacy APIs, standalone workers, or third-party providers; those require separate assessment.

**Conclusion:** record “verified within scope” only if evidence supports it; if reviewers or negative tests are absent, record **partial/insufficient evidence**, or failed if controls were violated.

### 24.1. Point-in-time evaluation

If a finding is fixed only after release, the prior period's review **cannot be retroactively flipped to pass**. Separate conclusions by commit/build and before/after remediation.

### 24.2. Sampling and population

A sample of reviewed PRs does not prove every PR was reviewed. Reports should state:

- **Population:** total in-scope changes, including direct commits and hotfixes.
- **Sampling:** selection method, coverage of critical changes, timeframe/repos.
- **Evidence:** per-PR review trails, checks, and exceptions.
- **Limitations:** incomplete sources, missing audit logs, permission changes.
- **Findings:** if bypasses surface, assess impact beyond the sample.

## 25. Sample YAML record for code review assurance

This is an **illustrative template**, not a required module schema, containing no sensitive data or real evidence.

```yaml
code_review_assurance:
  assessment_id: "CR-ASSURANCE-DEMO-006"
  service: "transfer-platform"
  language: "en"
  repo_reference: "<repository-id>"
  change:
    pr_id: "<pull-request-id>"
    base_commit: "<base-sha>"
    reviewed_head_commit: "<head-sha>"
    merge_commit: "<merge-sha-or-pending>"
    build_digest: "<artifact-digest-or-pending>"
    deployment_id: "<deployment-reference-or-pending>"
    risk_class: "elevated"
    scope:
      - "report-export-api"
      - "tenant-authorization"
      - "worker-download-ticket"
    out_of_scope:
      - "<known-legacy-path>"
  requirements:
    - id: "REQ-TENANT-ISOLATION"
      claim: "Export only authorized tenant reports"
      owner: "<security-owner>"
  reviewers:
    - role: "code-owner"
      reviewer_reference: "<opaque-reviewer-id>"
      decision: "<approved-changes-requested-or-pending>"
      reviewed_at: "<UTC-time>"
    - role: "security-reviewer"
      reviewer_reference: "<opaque-reviewer-id>"
      decision: "<approved-changes-requested-or-pending>"
      reviewed_at: "<UTC-time>"
  findings:
    - id: "FIND-CR-001"
      severity: "high"
      scenario: "Authenticated cross-tenant report access"
      status: "fixed-pending-retest"
      code_ref: "<commit-and-path-reference>"
      owner: "<engineering-owner>"
      remediation_ref: "<fix-commit>"
      retest_evidence: "<protected-link-or-pending>"
  tests:
    - id: "TEST-CR-02"
      type: "negative-authorization"
      result: "pending"
      ci_run: "<run-id>"
      build_ref: "<tested-commit>"
      limitations: ["<unverified-storage-path>"]
    - id: "TEST-CR-09"
      type: "policy-outage"
      result: "pending"
      ci_run: "<run-id>"
      build_ref: "<tested-commit>"
  controls:
    branch_rules_version: "<ruleset-revision>"
    required_reviewers_satisfied: false
    required_checks_satisfied: false
    bypass_events: "<audit-reference>"
  evidence:
    provenance:
      source: "<scm-and-ci-audit-export>"
      collected_at: "<UTC-time>"
      collector: "<authorized-collector>"
      integrity_ref: "<hash-signature-or-managed-evidence-id>"
    storage: "<restricted-evidence-link>"
    retention_policy: "<retention-reference>"
  assessment:
    design_effectiveness: "not_assessed"
    operating_effectiveness: "not_assessed"
    conclusion: "insufficient_evidence"
    limitations:
      - "Production configuration not yet verified"
    exception:
      status: "none"
      risk_owner: "<if-required>"
      expires_at: null
    next_trigger:
      - "Changes to authorization policy or data paths"
      - "New bypass finding or critical incident"
```

### 25.1. Why evidence records require commits/builds

A passing test on an older commit may not apply after new code enters the PR. A reviewer approval prior to a force-push may not cover subsequent edits. Binding **reviewed SHA → tested SHA → merged SHA → deployed artifact** prevents invalid conclusions.

### 25.2. Keeping evidence secure

Review artifacts can expose architecture, unpatched flaws, IAM policies, internal endpoints, and PII if stored carelessly. Use access-controlled evidence stores, redaction, access reviews, and retention; never paste secrets/tokens into comments or examples.

## 26. Risk–control–evidence matrix for Secure Development

| Risk | Control objective | Review / control | Evidence |
| --- | --- | --- | --- |
| CR-R01: BOLA/IDOR | Prevent out-of-scope object access | Resource authz review, negative tests | Diff, policy, cross-tenant tests |
| CR-R02: SQL injection | Prevent unsafe input from steering queries | Parameter binding, taint/path review | Code review, SAST, query tests |
| CR-R03: Credential leak | Keep secrets out of code/logs | Secret scans, key-provider review | Scan reports, KMS config, log inspection |
| CR-R04: Crypto misuse | Align primitives/keys with objectives | Crypto specialist review, tamper tests | Algorithm baseline, test vectors |
| CR-R05: Payment double-execution | Enforce idempotency/atomicity on retry | Transaction/locking review | Concurrency tests, DB constraints |
| CR-R06: Approval flow bypass | Enforce state/role/separation | Business invariant review | Approval negative tests |
| CR-R07: Async confused deputy | Keep workers within caller scope | Delegation/job integrity review | Queue policy, replay tests |
| CR-R08: PII logging | Prevent telemetry disclosure | DTO/logging/privacy review | Redaction tests and log samples |
| CR-R09: Public cloud resource | Prevent out-of-policy public deployment | IaC/IAM review | Config diff, policy scan, runtime evidence |
| CR-R10: Supply-chain injection | Verify dependency/build origins | SCA, lockfiles, CI permissions | SBOM, provenance, pipeline review |
| CR-R11: Unsafe emergency change | Ensure hotfixes receive review and post-check | Emergency governance | Change logs, approvals, follow-ups |
| CR-R12: Rubber-stamped finding closures | Ensure fixes are verified | Retest & evidence gates | Before/after tests, PR/build |
| CR-R13: Reviewer bypass | Ensure critical changes hold valid approvals | Branch protection and auditing | Rulesets, review timelines, bypass logs |
| CR-R14: Policy drift | Keep runtime aligned with reviewed code/config | Release provenance/drift checks | Deployment ID, runtime config tests |

The matrix does not imply one evidence item suffices per control. Evaluate **independence, freshness, and coverage** across artifacts; three reports built on the same flawed fixture do not constitute three independent confirmations.

## 27. Case study: approval and idempotency flaws in Java/Spring Boot

### 27.1. Business rules and invariants

A scheduled money-transfer system exposes APIs:

- `POST /transfers`: creates a transfer request.
- `POST /transfers/{id}/approve`: approves it.
- `POST /transfers/{id}/execute`: executes after approval.
- Worker dispatches payment commands to the provider and handles callbacks.

Invariants:

1. Transfers belong to the authorized tenant and permitted subject.
2. Makers cannot self-approve when policy requires dual control.
3. Approved amounts/beneficiaries cannot change without re-approval.
4. One transfer generates **one logical payment** despite retries, timeouts, and concurrent calls.
5. Audits log actor/state transitions and outcomes without leaking excessive accounts/PII.
6. When the provider fails to respond, never assume failure and blindly re-execute.

### 27.2. Dangerous pseudocode

```java
// Insecure pseudocode: never use as production implementation.
public void approveAndExecute(UUID transferId, User caller) {
    Transfer transfer = repository.findById(transferId)
        .orElseThrow(NotFoundException::new);

    if (caller.hasRole("APPROVER")) {
        transfer.setApproved(true);
    }

    if (transfer.isApproved()) {
        paymentProvider.send(
            transfer.getDestination(),
            transfer.getAmount());
    }
    repository.save(transfer);
}
```

Issues to catch in review:

- Does not bind `transferId` to caller's tenant.
- Does not check whether caller is the maker.
- Unauthorized branches can still execute an already-approved transfer.
- No state machine or version checks.
- No idempotency key or unique delivery constraint.
- Calls provider prior to committing DB state; retries can double-send.
- Ignores post-callback status verification, duplicate responses, or failures.
- Audit/approval records lack actor, timestamp, and policy version.
- Could dispatch payment while another thread cancels/modifies the transfer.

### 27.3. Layered remediation design

No single `synchronized` block can guarantee state across multi-instance deployments.

A sound design can include:

1. Authenticated subject/tenant derived from trusted source.
2. Action/resource authorization and SoD checked before mutating state.
3. Explicit transfer state machine (`DRAFT → PENDING_APPROVAL → APPROVED → PROCESSING → COMPLETED/FAILED/UNKNOWN`).
4. Approved snapshot or version binding amount/beneficiary.
5. Atomic state transitions via database transactions and optimistic locking/conditional updates.
6. Unique business idempotency keys and DB/outbox deduplication.
7. Outbox events emitted post-commit; idempotent at-least-once worker execution.
8. Provider idempotency/lookup/reconciliation per contract rather than blind retries.
9. Signed/authenticated callbacks with replay protection and state validation.
10. Audit metadata and positive/negative/failure tests.
11. Distinct `UNKNOWN` state when payment outcomes are indeterminate, pending reconciliation.
12. Migration plan if legacy records lack idempotency/state fields.

### 27.4. Tests to require before approval

| Test | Scenario | Expectation |
| --- | --- | --- |
| PAY-01 | Maker attempts self-approval | Denied, state unchanged |
| PAY-02 | Tenant B approver attempts transfer A | Denied, no events |
| PAY-03 | Valid approver on cancelled transfer | Denied, no payment |
| PAY-04 | Amount modified post-approval | Re-approval required or denied per policy |
| PAY-05 | Two concurrent executes on one transfer | Single logical payment |
| PAY-06 | Provider timeout after receiving request | Reconciled before retry, no double-send |
| PAY-07 | Worker receives same event twice | Idempotent outcome |
| PAY-08 | Replayed or invalid-signature callback | Rejected/ignored per policy |
| PAY-09 | DB commit fails | No out-of-design external side effects |
| PAY-10 | Worker crashes after external send | Proper recovery/reconciliation |
| PAY-11 | Policy service outage | Never self-grants approval |
| PAY-12 | Error logs | No tokens/payment secrets/PII exposed |

These tests must use **stubs/fixtures in controlled environments**; never trigger real financial transfers just for testing.

### 27.5. Illustrative assurance conclusion

If review uncovers missing idempotency even while CI unit tests are green, never conclude “approved for secure release” from CI alone. Record the finding, severity/impact, remediation, test plan, and gate/exception decision. Once fixed, bind evidence to the exact commit and worker/provider paths.

## 28. Reviewing non-pull-request changes

Not all code changes follow a standard PR: emergency hotfixes, vendor updates, cherry-picks, direct branch commits, bot/dependency updates, database migrations, or incident remediations.

Review controls should verify:

- Which changes qualify for fast-tracking and who holds authority?
- Are change IDs and justifications recorded?
- Who approves if pre-release review is skipped?
- Are heightened runtime monitoring, rollback, and post-review deadlines set?
- Are all hotfix commits merged back to mainline and tested?
- Are branch rule/bypass events completely logged?
- Can releases be reconciled against actual commits?
- Do risk owners know how long exceptions remain active?

### 28.1. Emergency does not mean abandoning assurance

Suppose an actively exploited flaw demands an urgent fix. Process can compress review timelines while retaining **minimum safety checks, owners, change scopes, evidence, alerting, and retrospective reviews**. If something was skipped pre-deploy, document the gap explicitly rather than backdating a fabricated approval timestamp.

### 28.2. Bot changes need governance too

Dependency bots can auto-open PRs; auto-merging is safe only when rulesets, tests, provenance, and change-risk tiers are approved. Package updates can alter transitive behavior, licenses, runtimes, or security defaults. “A bot opened the PR” does not absolve code owners of accountability.

## 29. AI-assisted code review: utility and limitations

AI tools can summarize diffs, suggest test cases, spot patterns, and raise attack-surface questions. However, outputs must be verified:

- AI may **miss business invariants** or misread call graphs.
- AI may hallucinate nonexistent methods/endpoints or draw conclusions lacking runtime context.
- “No bugs found” is not proof that all paths are protected.
- Code suggestions may be wrong on versions, frameworks, authorization, or data handling.
- Prompts/contexts sent to external AI systems can leak proprietary code, secrets, PII, or vulnerability details.
- Organizations must evaluate data governance policies, provider terms, and output review mechanisms.

### 29.1. Review AI output like human-written code

- Authors remain accountable for merged code.
- Reviewers must read and verify behaviors and tests; never paste AI sign-offs as review conclusions.
- Tool findings require triage against code evidence.
- Record input scope, models/methods, and limitations if referenced as evidence.
- Never paste real tokens/keys or customer data into prompts.
- Require negative tests for recommendations touching security boundaries.

### 29.2. AI security findings do not set severity autonomously

Severity depends on environment, exposure, assets, and exploit prerequisites; AI or scanners provide only supporting signals.

## 30. Metrics: measuring review quality instead of counting approvals

| Metric | What it reveals | Caveats/warnings |
| --- | --- | --- |
| % changes within review population | Control scope | Denominator missing hotfixes/direct commits is misleading |
| % critical PRs with qualified security reviewer | Expertise coverage | Approval alone does not prove deep reading |
| % blocking findings with retests | Remediation assurance | Retests must reproduce the original failure |
| Authz/permission findings by subsystem | Risk concentrations | Rising findings may reflect stronger detection |
| Review turnaround by risk tier | Operational feasibility | Too fast suggests rubber-stamping; too slow blocks dev |
| Re-review rate after significant updates | Approvals bound to latest commit | Requires revision and timestamp binding |
| Defect escape/incident root causes | Cross-release control effectiveness | Attribution across controls has limits |
| % PRs with negative tests for security requirements | Real coverage | Test names alone do not prove test validity |
| Findings reopened after fix | Remediation/review quality | Weigh severity, root cause, and population |
| Overdue open exceptions | Lingering risk | Accepted risk is not a pass |
| Branch-rule bypass events | Control of emergency/direct commits | Even approved events require post-check |
| Evidence completeness/freshness | Audit readiness | Many artifacts do not imply right scope |
| PR size/risk distribution | Review load and triage | Never equate LOC with severity |

### 30.1. Metrics that distort behavior

- **“100% approved PRs”:** may measure automation settings rather than review capability.
- **“Zero findings”:** can incentivize overlooking defects.
- **“Average review under 2 minutes”:** drives superficial reading.
- **“More comments is better”:** encourages nitpicking over substance.
- **“SAST passed”:** fails to cover business logic, authorization, and runtime policy.

Track **coverage, severity, remediation validity, incident feedback, and reviewer workload** paired with real sample audits.

## 31. Periodic assurance: from individual PRs to a continuous program

A review program can be assessed periodically:

1. Establish the period's change population from authoritative sources.
2. Classify risks and critical changes.
3. Reconcile required approvals/checks against active policy versions at the time.
4. Sample across risk tiers, services, reviewers, teams, releases, and emergency paths.
5. Inspect review comments, tests, findings, and risk acceptances.
6. Audit branch protection/bypass logs and reviewer independence.
7. Reconcile commits/builds/deployments to verify evidence still applies.
8. Summarize gaps: missing scope, missing negative tests, false acceptances, bypasses.
9. Assign owners, priorities, deadlines, and retests.
10. Reassess when architecture, frameworks, suppliers, risks, or incidents shift.

### 31.1. Separate design and operating effectiveness

A ruleset enabling “required code reviews” is design/config evidence. Proving operating effectiveness requires sampling real PRs and verifying commit-bound approvals, required checks, bypass logs, findings, and enforcement.

### 31.2. Lessons learned from incidents

If a production incident arises from BOLA missed during review, the program should:

- Analyze why checklists, reviewers, and tests missed it.
- Identify sibling routes sharing the pattern.
- Add negative tests, coding guidance, and reusable policies.
- Update threat/risk models.
- Coach reviewers on recognizing the pattern and test oracles.
- Track recurring findings with the same root cause after updates.

Never merely append one checklist bullet without verifying tools and review behavior actually changed.

## 32. Quick review runbook for security-impacting PRs

### 32.1. Before reading the diff

- Identify independent reviewers and domain owners.
- Read business/security requirements, data classes, and actors.
- Enumerate trust boundaries and entry points.
- State security invariants and permit/deny criteria.
- Check PR size/scope; split oversized PRs that cannot be reviewed effectively.

### 32.2. During review

- Trace relevant code paths, sinks, and data flows.
- Verify authN/authZ across controllers, services, and repositories.
- Inspect inputs, outputs, state transitions, retries, and failures.
- Inspect secrets, crypto, logs, configs, dependencies, and cloud/IaC.
- Hunt for abuse cases by authenticated users misusing permissions.
- Inspect positive, negative, side-effect, and concurrency tests.
- Record findings with safe reproduction steps/evidence—never expose secrets.
- Separate blockers, questions, suggestions, and out-of-scope items.

### 32.3. Before approving/merging

- Does the fix address the root cause and sibling paths?
- Are test reports bound to the exact commit rather than an earlier one?
- Are there zero unresolved blocking findings or invalid exceptions?
- Did approvals and required checks remain valid after the final commit?
- Do release/rollback/migration needs have owners?
- Does evidence carry provenance, timestamps, scope, and limitations?
- Are additional sign-offs needed from security reviewers, data owners, or risk owners?

### 32.4. Post-release (for critical controls)

- Reconcile the deployed artifact against the reviewed commit.
- Verify runtime authorization/configs/feature flags.
- Execute environment-appropriate smoke/negative/failure tests.
- Monitor audit/incident signals and policy drift.
- Close findings only upon verified remediation, not on PR merge.

## 33. Common mistakes

| Mistake | Why it is dangerous | How to improve |
| --- | --- | --- |
| Reading only changed lines | Misses callers, sinks, and trust boundaries | Review call/data/state paths |
| Reviewing style only | Business/security invariants go unchallenged | Risk-based checklists and domain review |
| Treating authenticated as authorized | Enables BOLA/IDOR and broken object permissions | Subject–action–resource checks |
| Trusting client-supplied tenant IDs | Causes cross-tenant disclosure | Trusted identity + resource predicates |
| Treating 403 as passing test | Could result from invalid tokens, missing IDs, or prior side effects | Valid preconditions and negative oracles |
| Ignoring async/worker paths | Confused deputy, replay, stale authority | Job scope, identity, state, and retests |
| Relying solely on SAST/SCA | Misses business logic, races, and design flaws | Human reviews + tests |
| Oversized PRs | Reviewer fatigue and hidden changes | Split scope, review architecture early |
| Approving right when PR opens | Rubber-stamping | Manage reviewer workload and ownership |
| Not re-reviewing after force-push | Approval reflects an old commit | Enforce fresh-approval rules |
| Fixing only the reported line | Same flaw persists on sibling paths | Root-cause pattern sweeps |
| Closing findings on merge | Fix might not be deployed or tests flawed | Runtime/commit-linked verification |
| Treating crypto libraries as proof | Keys/nonces/modes/configs can still fail | Crypto design + negative tests |
| Skipping CI/IaC reviews | IAM/secrets/pipelines can be opened up | Code-owner rules on config |
| Ignoring migrations | Schema/data/key lifecycles can break invariants | Dry-runs, rollbacks, and restore tests |
| Pasting raw secrets in comments | Creates a new disclosure | References/redaction, secret rotation |
| Setting zero-findings KPIs | Encourages hiding issues and reducing detection | Measure detection + remediation |
| Non-expiring risk acceptances | Exceptions linger forever | Owners, scopes, deadlines, compensating controls |
| Emergency skipping all reviews | Hotfixes introduce new flaws | Minimum checks and post-hoc reviews |
| Treating AI sign-off as approval | Lacks accountable human review | Human verification and evidence |
| Reviewing policies without runtime | Drift and bypasses go unseen | Policy deployment/version evidence |

## 34. Code review checklist in Security Assurance

### 34.1. Scope, design, and governance

- [ ] PR states clear requirements, business context, risk tier, and scope?
- [ ] Affected entry points, trust boundaries, and data flows are listed?
- [ ] Security invariants and acceptance criteria are testable?
- [ ] Reviewers understand the domain, match security risk, and avoid self-approval?
- [ ] Related policies/ADRs/threat models are updated as needed?
- [ ] Generated code, dependencies, configs, IaC, CI, and migrations are inspected?
- [ ] Surrounding paths outside the diff are inspected or recorded as limitations?
- [ ] Admin/legacy/bulk/worker/storage bypass paths are checked?

### 34.2. Authentication, authorization, and data

- [ ] Tokens/sessions/certificates validate issuer/audience/validity/trust?
- [ ] Authorization checks subject/resource/action/context rather than roles alone?
- [ ] Tenant/resource scope derives from trusted sources and binds data queries?
- [ ] Export/admin/approve permissions are separated from ordinary view rights?
- [ ] Checked for IDOR/BOLA, replay, privilege escalation, and confused deputy?
- [ ] Input validation, injection defenses, and output encoding match sinks?
- [ ] Sensitive data and PII are constrained across DTOs/logs/exports/caches?
- [ ] Secrets/keys are never hardcoded and kept out of logs/errors?
- [ ] Crypto/certificate/key lifecycles conform to applicable policies?

### 34.3. State, concurrency, integrations, and failures

- [ ] Business state machines and separation of duties are preserved?
- [ ] Idempotency, concurrency/transactions/locking match risk?
- [ ] Retries/timeouts/provider outages create no duplicate side effects?
- [ ] Async jobs verify scope, identity, integrity, and required reauthorization?
- [ ] Denied/failed requests create no out-of-policy side effects?
- [ ] Feature flags, fallbacks, rollbacks, and emergency behavior are checked?
- [ ] Database migrations/backups/restores preserve permission and data safety?
- [ ] Third-party/dependency/CI/IaC edits are reviewed?

### 34.4. Tests, findings, and evidence

- [ ] Positive, negative, abuse-case, and failure tests are relevant?
- [ ] Tests supply valid tokens/resources/states to prove controls?
- [ ] Tests cover cross-tenant, wrong roles, revoked access, and concurrent retries?
- [ ] Tests assert DB/queue/object/audit side effects?
- [ ] Security findings carry severity, evidence, owner, remediation, and retests?
- [ ] Blocking findings are resolved or covered by authorized exceptions?
- [ ] Reviewers inspect post-fix commits rather than just resolved threads?
- [ ] CI checks and approvals bind to the merged commit SHA?
- [ ] PR/build/deployment mappings retain sources and timestamps?
- [ ] Scope, unknowns, exclusions, and residual risk are stated in conclusions?
- [ ] Runtime verification runs post-release when risk requires?
- [ ] Evidence stores contain no raw tokens, keys, secrets, or real customer data?

Checklists bring structure to reviews, yet **never replace contextual judgment and expertise**. A PR with every box ticked can still harbor control gaps if the checklist missed real threat scenarios.

## 35. Applied exercises

**Exercise 1 — Reviewing a small, high-risk PR.** A PR removes a `tenant_id` predicate from a report query to boost performance. Identify the risk class, security invariant, required reviewers, test cases, and merge decision.

**Exercise 2 — Authentication differs from authorization.** An endpoint uses only `@PreAuthorize("isAuthenticated()")` and calls `findById`. Explain what is proven versus unproven; propose data-layer controls and valid tests.

**Exercise 3 — Reviewer comment.** Write a blocking comment for a method allowing `EXPORT` based solely on a generic role without tenant scoping; include code path, scenario, impact, remediation, negative tests, and evidence.

**Exercise 4 — Idempotency.** Two concurrent transfer requests both read `PENDING` status and invoke the provider. Draw the state diagram, identify race windows, propose DB unique/locking/outbox controls, tests, and recovery strategies.

**Exercise 5 — Protecting secrets.** A PR commits an API key in a test fixture and deletes it in the next commit. Explain why deletion is insufficient and list revocation/rotation, history/exposure assessment, and evidence actions.

**Exercise 6 — SSRF.** A service accepts a user-supplied callback URL for webhook testing. Map source–sink paths, URL validation, DNS/IP checks, egress restrictions, redirect behavior, and negative tests.

**Exercise 7 — Privacy.** A new logger dumps raw JSON requests containing customer profiles. Assess threats, retention, access, redaction, and how to prove exceptions leak no data.

**Exercise 8 — CI workflows.** A PR elevates CI workflow permissions and exposes secrets to pull-request jobs. Formulate review questions on trust boundaries, fork permissions, branch rules, and tests.

**Exercise 9 — Risk-based triage.** Classify review tiers for PRs fixing a UI typo, altering JWT validation, raising an external provider timeout, and adding an IAM wildcard; explain why diff size does not determine risk.

**Exercise 10 — Test oracles.** A test “Bob cannot access Alice's report” uses an expired token for Bob. Show why it falsely passes and fix the setup to test authorization rather than authentication.

**Exercise 11 — Review evidence.** An organization holds an “Approved” screenshot without head SHA, ruleset, CI run, or timestamps. Draft an assurance conclusion documenting limitations and missing evidence.

**Exercise 12 — Emergency hotfix.** An active BOLA exploit in production requires disabling an endpoint and shipping a hotfix. Design minimum review gates, containment, rollback, post-release verification, and a retrospective.

**Exercise 13 — SCA finding.** A dependency carries an advisory marked high by SCA. Design a triage covering affected versions, exploit preconditions, reachable paths, mitigations, upgrade tests, and evidence.

**Exercise 14 — Finding closure.** A reviewer spots missing authorization on report exports; the developer adds a check in the controller. Plan bypass checks across workers, bulk APIs, cached URLs, and service accounts before closing the finding.

**Exercise 15 — Multi-repo coverage.** Multiple repositories independently implement authorization policies. Define review populations, sampling strategy, review checklists, metrics, and limitations for a quarterly assurance report.

**Exercise 16 — AI-assisted review.** An AI tool declares a PR safe without seeing the multi-tenant schema or worker code. List unverified assumptions, privacy risks, and human reviewer accountability.

**Exercise 17 — Design versus operating effectiveness.** A repository requires two reviewers via branch rules, yet six hotfixes that month merged using admin bypass. Write findings, scope, evidence, and treatment.

**Exercise 18 — Claim–Argument–Evidence.** Draft an assurance case for the claim “Every change modifying sensitive data access permissions receives qualified review prior to release,” covering owners, risks, tests, audits, exceptions, and sampling limitations.

## 36. Conclusion

**Code review** evaluates code changes and surrounding context to detect bugs, verify behavior, challenge security assumptions, and prevent control gaps before integration or deployment. Reviews deliver the highest value when examining **business requirements, trust boundaries, subject/resource authorization, inputs/outputs, state machines, concurrency, cryptography, supply chains, infrastructure, and failure paths**, while demanding tests with valid oracles and checking bypass paths. An approval stamp never substitutes for proof that a change is genuinely sound.

Within **SECURITY_SECURITY_ASSURANCE**, code review becomes an assurance control when organizations trace **risk → requirements/invariants → code/diffs/call paths → reviewer findings → remediation → positive/negative/failure tests → approved commits → deployed artifacts → runtime evidence → limitations/residual risk**. Conclusions must specify scope, period, reviewers, code revisions, and unverified portions; findings close only through **verification**, never merely by merging PRs or resolving comments. By pairing focused reviews with testing and governance, teams build repeatable evidence and continuously strengthen secure development quality.
