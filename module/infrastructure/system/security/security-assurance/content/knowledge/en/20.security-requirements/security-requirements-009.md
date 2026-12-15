# Requirement Traceability

A customer-records system has a requirement: "Users of organization B must not read records belonging to organization A." The development team added a `tenant_id` check in the API, wrote a few tests, and marked the ticket complete. Three months later, the team adds a batch data-export API. The new API runs via an asynchronous worker and uses a separate data-access path. When an audit asks "was the original authorization requirement verified for the export API?", nobody can point to which tests, versions, or evidence answer that question.

The issue here is a **lack of requirement traceability**: the ability to navigate from a requirement to its origins, designs, controls, implementations, verifications, findings, and related decisions—and conversely back from a test result or change to the exact requirement that motivated it.

In **security assurance**, requirement traceability helps an organization build justified confidence that the system meets security objectives. That confidence must connect **risk analysis → security requirements → security controls → testing/auditing → evidence → remediation and risk decisions**. Having scattered documents or isolated CI results does not create a trustworthy conclusion if the links between them cannot be established.

## 1. What is requirement traceability?

**Requirement traceability** is the ability to maintain clear, verifiable relationships between a requirement and related artifacts throughout the system lifecycle. Artifacts may include risk registers, threat models, design documents, source code, configurations, test cases, test executions, builds, audit reports, findings, or approval records.

Consider a security requirement:

> **SR-AUTH-017** — In the evaluated release, all read, download, and export operations on documents must check the requester's permission on that specific document; requester permissions and tenant must come from an authenticated identity.

A valuable traceability record must answer:

- **Why does the requirement exist?** Which cross-tenant access risk does it address, in which risk register and threat model?
- **What satisfies the requirement?** Which controls are designed; which API, service, database, or object storage layers enforce it?
- **How do we know controls work?** Are there tests for authorized access, unauthorized access, cross-tenant, expired tokens, exports, and downloads?
- **Which version does evidence belong to?** Which commit, artifact, policy, and environment is the test run tied to?
- **What remains unmet?** What findings, exceptions, scope limits, or assumptions exist?
- **How do changes affect the requirement?** When a new endpoint appears, how does anyone know which tests, reviews, and assurance cases must be updated?

Traceability does not mandate linking each requirement to only one control or one test. In real systems, relationships are typically **many-to-many**: one control supports multiple requirements; one requirement spans multiple controls; each control is verified via multiple methods.

### 1.1. Distinguishing objectives, requirements, controls, and evidence

| Component | Role | Example |
| --- | --- | --- |
| **Security objective** | Protection goal | Prevent data disclosure across organizations |
| **Risk / threat** | Scenario to prevent or mitigate | User alters `documentId` to read another organization's record |
| **Security requirement** | Condition the system must satisfy, clear enough to verify | All document read paths check permissions by user, object, and tenant |
| **Security control** | Mechanism fulfilling the requirement | Server-side authorization, tenant-scoped queries, object storage policies |
| **Implementation artifact** | Component enforcing the control | Service methods, IAM policies, network policies, migrations |
| **Verification method** | How controls and requirements are evaluated | Code reviews, unit/integration tests, pentests, policy checks |
| **Evidence** | Verifiable outcome of a verification run | CI runs with commits, test results, review records, inspected configs |
| **Assurance claim / decision** | Scoped conclusion, argument, and residual risk | Claim supported for release X; export API lacks evidence |

A requirement having an ID and links to source code and tests is not automatically satisfied. **Traceability shows relationships and evidence status; verification shows how conditions were tested; assurance evaluates what confidence can be drawn.**

### 1.2. Traceability differs from "listing related files"

A folder holding 200 PDF files is not a useful RTM (*Requirements Traceability Matrix*) if assessors cannot tell which file proves which requirement. Conversely, a small table with requirement IDs, typed semantic links, outcomes, and release-matched evidence sources can be highly valuable.

Links need clear **relationship types**. "Relates to" is usually too vague. Express specifically: risks **give rise to** requirements, controls **satisfy** requirements, tests **verify** requirements, findings **violate** requirements, and evidence **supports** claims.

## 2. Benefits of traceability for security assurance

### 2.1. Demonstrating coverage of security objectives

If a system has 40 critical security requirements, the team must know which have controls, which are verified, which failed, and which lack evidence. This forms the basis for identifying protection gaps.

Coverage percentages are meaningful only when knowing **which requirements compose the denominator**, their criticality, and rules for "verified". Attaching an arbitrary test to a requirement does not prove full behavioral coverage.

### 2.2. Impact analysis upon changes

Changes to APIs, schemas, credentials, dependencies, policies, or trust boundaries can invalidate old requirements or evidence. Traceability enables asking:

> If `ExportWorker` changes, which requirements, tests, findings, evidence, and approvals must be re-examined?

Good traceability shows not just "what was done" but also **what must be re-verified prior to release**.

### 2.3. Increasing transparency for audits and risk decisions

Auditors, security reviewers, or risk acceptors do not have to trust a "Done" status box. They can follow a requirement down to evidence on the actual release, spot unassessed portions, review exceptions, and identify accountable owners.

### 2.4. Supporting root-cause remediation

When a pentest reveals missing authorization, traceability points to the associated requirement and control, uncovering sibling endpoints sharing the same flawed mechanism. After patching, the team re-verifies the requirement broadly rather than closing one isolated ticket.

### 2.5. Sustaining operational assurance

Requirements for logging, permission revocation, or recovery do not finish when unit tests pass. They involve production configs, alerts, drills, and fresh evidence as environments evolve. Traceability clarifies lifecycles and validity windows of those conclusions.

## 3. Forward, backward, and bidirectional traceability

Three perspectives uncover different types of omissions.

| Direction | Question | Typical finding |
| --- | --- | --- |
| **Forward traceability** | From risks/requirements, do matching controls, implementations, tests, and evidence exist? | Critical requirement lacks tests |
| **Backward traceability** | From code changes, controls, tests, or findings, which requirement/risk do they serve? | Orphaned security control lacking clear need, or test unlinked to objectives |
| **Bidirectional traceability** | Can we traverse links in both directions for two-way impact analysis? | A change breaks an old assurance conclusion yet nobody notices |

**Bidirectional traceability** does not require maintaining two manual records for one link. Storing one normalized link allows querying both ways: e.g., `T-AUTH-017 verifies SR-AUTH-017` and querying back `SR-AUTH-017 is verified by T-AUTH-017`.

```mermaid
flowchart LR
    O["OBJ-01: tenant data confidentiality"] --> R["R-01: cross-tenant access"]
    R --> S["SR-AUTH-017: object-level authorization"]
    S --> C["CTRL-AUTH-03: server-side authorization"]
    C --> I["DocumentService / ExportWorker"]
    S --> T["T-AUTH-017: cross-tenant test"]
    I --> T
    T --> E["EV-017: CI run, commit, environment"]
    E --> A["CLM-01: assurance assessment"]
    F["FIND-21: export path missing check"] --> S
    F --> I
    F --> T
```

This diagram shows logical relationships. In practice, `EV-017` must point to a concrete run with timestamp and version; a filename or URL alone does not confirm the check passed.

### 3.1. Vertical and horizontal traceability

Beyond forward/backward, distinguish:

- **Vertical traceability:** links across abstraction layers, e.g., objective → risk → requirement → design → implementation → test → release.
- **Horizontal traceability:** links across peer artifacts at similar layers, e.g., requirement A depends on requirement B, regression tests relate to negative tests, or a change affects two services together.

One requirement may require both. For instance, protecting export paths depends on session controls and object-level authorization; horizontal dependencies enable impact analysis when a shared control changes.

## 4. Determining traceability scope and granularity

Do not link every single line of code to every requirement if maintenance cost outweighs value. Pick granularity sufficient to support decisions and verification.

**Common traceability units:**

- Concrete **risk scenarios** with assets and consequences.
- **Security requirements** with clear behaviors and acceptance criteria.
- **Controls** or control groups with assigned owners.
- **Implementation components** at stable boundaries, such as services, endpoints, IAM policies, or modules.
- **Test cases** targeting one or more criteria.
- **Test execution/evidence records** tied to releases.
- **Findings/exceptions/decisions** linked to requirements.

If requirements are too broad, e.g., "System has good security", it is unclear which tests suffice. If overly granular, e.g., "Every line must use variable name X", the matrix accumulates noisy links with minimal assurance value.

### 4.1. Writing traceable requirements

Good requirements should have:

1. **Stable IDs**, e.g., `SR-AUTH-017`, never row numbers as identifiers.
2. **Cohesive core content:** one primary obligation or tightly coupled behaviors.
3. **Clear subject and scope:** users, workloads, data, endpoints, or environments.
4. **Verification criteria:** knowing what to observe to conclude pass/fail.
5. **Traceable origins:** linked to risks, threats, policies, or obligations.
6. **Owners and lifecycles:** draft, approved, implemented, verified, retired, etc.
7. **Versions/baselines:** knowing which requirement applied to which release.

For example:

**Insufficient:** "The API must have secure authentication."

**Concrete:** "`SR-IDENT-004`: APIs returning sensitive records accept only authenticated principals; any request missing or carrying invalid credentials must be rejected before data retrieval."

**Acceptance criteria:** tests with missing tokens, bad signatures, expired tokens, and valid tokens behave appropriately; error responses leak no data.

Requirements should avoid prescribing specific implementation technologies when multiple controls can meet the goal, unless policy or architecture mandates a specific technology.

## 5. Designing IDs, relationships, and statuses

A traceability record must be simple enough to maintain routinely yet rigorous enough that auditors never have to guess.

### 5.1. Illustrative ID scheme

| Type | Example ID | Meaning |
| --- | --- | --- |
| Objective | `OBJ-SEC-01` | Ensure cross-tenant data confidentiality |
| Risk | `RISK-0042` | Unauthorized read via direct object reference |
| Requirement | `SR-AUTH-017` | Server verifies permissions per document/tenant |
| Control | `CTRL-AUTH-03` | Permission checks and query scoping |
| Implementation | `IMP-DOC-READ` | Document read service API |
| Test case | `TC-AUTH-017-B` | Account B reading document A is denied |
| Test run | `TR-2026-0815` | Specific test execution on a defined build |
| Evidence | `EV-RELEASE-42-01` | Results linked to artifacts and tests |
| Finding | `FIND-0231` | Missing check discovered in exports |
| Decision | `DEC-RELEASE-42` | Decision approving or blocking release |

IDs are illustrative; identical formatting is optional. **Stability and uniqueness within management scope** matter far more than syntax. Renaming files or moving repositories must not break the traceability chain.

### 5.2. Relationships need clear semantics

| Relation | Interpretation | Example |
| --- | --- | --- |
| `originates_from` | Requirement stems from risk, policy, or obligation | `SR-AUTH-017` → `RISK-0042` |
| `refines` | Requirement details a higher-level objective or requirement | `SR-DATA-02` → `OBJ-SEC-01` |
| `satisfied_by` | Control or design satisfies the requirement | `SR-AUTH-017` → `CTRL-AUTH-03` |
| `implemented_by` | Control is enforced by component | `CTRL-AUTH-03` → `IMP-DOC-READ` |
| `verified_by` | Requirement is checked by test or review | `SR-AUTH-017` → `TC-AUTH-017-B` |
| `executed_as` | Test case has a specific run | `TC-AUTH-017-B` → `TR-2026-0815` |
| `supported_by` | Conclusion or test result backed by concrete evidence | `CLM-01` → `EV-RELEASE-42-01` |
| `violated_by` | Finding shows condition unmet | `SR-AUTH-017` → `FIND-0231` |
| `depends_on` | Requirement or control relies on another condition | `SR-EXPORT-01` → `SR-AUTH-017` |
| `affected_by` | Change impacts requirement, control, or evidence | `SR-AUTH-017` → `CHG-0102` |

Some tools only offer generic links. If so, standardize conventions or extra fields to clarify meaning; links saying only "relates to" rarely suffice for assurance queries.

### 5.3. Separate lifecycle status from verification outcomes

A common mistake is using one `status: done` field to represent everything.

Distinguish:

- **Requirement lifecycle:** `DRAFT`, `APPROVED`, `DEPRECATED`, `RETIRED`.
- **Implementation status:** `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`.
- **Verification status:** `NOT_TESTED`, `PASS`, `FAIL`, `INCONCLUSIVE`, `STALE`.
- **Risk decision:** `PENDING`, `ACCEPTED_WITH_CONDITIONS`, `REJECTED`.
- **Evidence status:** `AVAILABLE`, `MISSING`, `EXPIRED`, `INVALID`.

A requirement may be `APPROVED` and `IMPLEMENTED` while verification remains `FAIL`. That distinction is vital for release gates. Never infer "verified passing" from "coding done".

## 6. Requirements Traceability Matrix (RTM)

An **RTM** presents traceability relationships in tabular form for reviews, audits, and gap analysis. An RTM can live in spreadsheets, requirements tools, issue trackers, or be generated from structured data. The table is a **view** of relationships, not necessarily the single raw source of truth.

### 6.1. Sample matrix for a multi-tenant application

| Requirement | Source | Control / implementation | Verification | Versioned evidence | Open issues |
| --- | --- | --- | --- | --- | --- |
| `SR-AUTH-017`: verify document read rights | `RISK-0042` | `CTRL-AUTH-03`; DocumentService | `TC-AUTH-017-A/B/C` | `EV-REL42-01` | Download URL unassessed |
| `SR-EXP-006`: exports obey permissions | `RISK-0042`, `RISK-0050` | `CTRL-EXP-02`; ExportWorker | `TC-EXP-006-A/B` | `EV-REL42-02` | `FIND-0231` open |
| `SR-LOG-003`: audit data exports | `RISK-0061` | `CTRL-AUD-01`; EventPublisher | `TC-LOG-003`, log review | `EV-REL42-03` | Needs production alert test |
| `SR-KEY-002`: keys absent from source/artifacts | `RISK-0020` | Secret manager, CI policy | Secret scan, IAM review | `EV-REL42-04` | No known findings |

Values and statuses in the table are **examples only**. Real releases require exact paths and outcomes; if a major finding remains open, never report the requirement passing across full scope.

### 6.2. Minimum contents of an RTM

Depending on risk, a record can include:

- `requirement_id`, version, statement, criticality, status, and owner;
- origin: objective, risk, threat, or policy;
- related controls, designs, and implementations;
- test cases and review methods;
- latest run applicable to the release, outcome, timestamp;
- evidence reference and artifact/environment context;
- findings, exceptions, assumptions, and unverified portions;
- decisions, approvers, and reassessment triggers.

Store **test cases** and **test runs** separately: test cases describe methods; test runs prove execution on specific versions. Linking requirement → test case without an execution run never proves conditions are met.

### 6.3. Link quality outweighs link quantity

A requirement carrying 30 links all pointing to tests lacking authorization assertions can be less credible than one carrying 3 quality links: code review, negative tests, and actual config inspection.

An RTM must let readers see **why evidence supports a requirement**; raw link counts are merely management signals.

## 7. End-to-end example: tracing an authorization requirement

Suppose a SaaS platform exposes:

- `GET /api/documents/{id}` to read metadata;
- `GET /api/documents/{id}/download` to fetch content;
- `POST /api/documents/export` to batch export via workers;
- a data store tagging every document with `tenant_id`.

Test account `user-b` belongs to tenant B; document `doc-a` belongs to tenant A.

### 7.1. Origin and requirement

**Risk `RISK-0042`:** An attacker uses a valid tenant B account to swap document IDs and read tenant A data. Impact: information disclosure and processing boundary breach.

**Requirement `SR-AUTH-017`:**

> All in-scope document read, download, and export paths must verify the authenticated principal's permission for the document and tenant; out-of-scope requests must not receive protected content or metadata.

**Acceptance criteria:**

1. Valid users read/download authorized data successfully.
2. Unauthenticated users are rejected per API contract.
3. Users from other tenants are denied without content disclosure.
4. Export paths, download URLs, and caches honor policy.
5. When permissions are revoked, behavior honors defined revocation bounds.
6. Administrative or cross-tenant sharing exceptions, if any, are separately specified and verified.

### 7.2. Decomposition into controls and implementations

| ID | Control | Component | Verification method |
| --- | --- | --- | --- |
| `CTRL-AUTH-03` | Authenticate principal and check object permissions | Auth context, DocumentService | Review tenant/role sources; negative tests |
| `CTRL-DATA-05` | Scope queries by tenant and document | Repository | Integration tests, query review |
| `CTRL-EXPORT-02` | Check permissions in export worker, untrusting raw job payloads | ExportWorker | Cross-tenant job tests |
| `CTRL-DOWN-01` | Control download URLs and object storage | Download service, bucket policy | Stolen/expired URL tests, policy review |
| `CTRL-AUD-01` | Record sensitive and anomalous accesses | Audit pipeline | Event-to-log/alert verification |

One control can serve multiple requirements. For example, `CTRL-AUD-01` also supports accountability requirements; link both related requirements rather than duplicating inconsistent control entries.

### 7.3. Java code example tagged with requirement IDs

A document read API implementation can source tenant from the authenticated principal:

```java
/**
 * Implements SR-AUTH-017 via CTRL-AUTH-03 and CTRL-DATA-05.
 * Example only: real systems may require per-document permissions,
 * sharing rules, admin exceptions and separate download policies.
 */
public DocumentView readDocument(UUID id, AuthenticatedPrincipal principal) {
    if (!principal.hasPermission("document:read")) {
        throw new AccessDeniedException("Access denied");
    }

    Document document = repository
        .findByIdAndTenantId(id, principal.tenantId())
        .orElseThrow(DocumentNotFoundException::new);

    return mapper.toView(document);
}
```

ID comments aid traceability yet must never serve as the single source of truth: code changes while comments rot. Link requirements to components, pull requests/reviews, and tests; verify code and actual controls remain aligned.

### 7.4. Separating test case design from execution runs

```java
// TC-AUTH-017-B verifies SR-AUTH-017.
// Illustrative test; assumes a real seeded document in tenant A.
@Test
void tenantBCannotReadTenantADocument() throws Exception {
    mockMvc.perform(get("/api/documents/{id}", "doc-a")
            .with(jwt().jwt(token ->
                    token.claim("tenant_id", "tenant-b"))))
        .andExpect(status().isNotFound());
}
```

Returning `404` fits only if the app chooses `404` for inaccessible documents; another system may return `403`. Tests must run against fixtures where `doc-a` exists in tenant A, security filters are active, and repositories run real evaluated logic. If `doc-a` does not exist or mocks always return `404`, tests can falsely pass.

A **test run** record must add:

```yaml
test_case_id: TC-AUTH-017-B
requirement_id: SR-AUTH-017
execution_id: TR-REL42-017B
result: PASS # Sample data, not actual results
source_commit: "<commit-sha>"
artifact_digest: "sha256:<digest>"
environment: "<test-environment>"
dataset_ref: "<fixture-id>"
run_at: "<timestamp>"
report_ref: "<test-report-location>"
```

Test cases are reusable across releases; each run carries a distinct ID and evidence. When code or related configs change, determine whether old evidence still holds or re-execution is needed.

### 7.5. From test results to security claims

An assurance claim might state:

> **CLM-DATA-01:** The assessed `document-api` release prevents tenant B users from reading or exporting tenant A data across in-scope defined flows.

To support the claim, citing `TC-AUTH-017-B` alone is insufficient. Explain:

- Which endpoints and workers were enumerated;
- Which controls protect each path;
- Which tests verify positive and negative cases;
- Whether object storage and export configs were inspected;
- Whether any findings remain open or conditions untested;
- Whether evidence matches the exact release, artifact, and environment.

Suppose review reveals the export worker uses a super-privileged credential without tenant checks: `FIND-0231` must link to `SR-AUTH-017`, `CTRL-EXPORT-02`, and tests requiring re-execution. The claim cannot be marked "passed full scope" until remediated and re-verified or release scope is validly narrowed.

## 8. Representing traceability in structured data

For engineering teams, structured data enables reviews and automated checks of key relationships. This YAML is a **modeling example**, not a schema built into any specific tool:

```yaml
requirements:
  - id: SR-AUTH-017
    version: 3
    title: "Object- and tenant-level authorization"
    status: APPROVED
    priority: critical
    owner: "document-platform-team"
    sources:
      - type: risk
        id: RISK-0042
    acceptance_criteria:
      - "No cross-tenant reads via metadata API, download, or export"
      - "All access paths validate authenticated principals"
    controls:
      - CTRL-AUTH-03
      - CTRL-DATA-05
      - CTRL-EXPORT-02
      - CTRL-DOWN-01
    implementation:
      - component: "document-api/DocumentService"
      - component: "document-api/ExportWorker"
    verification:
      - test_id: TC-AUTH-017-A
      - test_id: TC-AUTH-017-B
      - test_id: TC-EXP-017
      - method: code-review
        review_id: "<review-id>"
    active_findings:
      - FIND-0231
    release_assessments:
      - release_id: "<release-id>"
        artifact_digest: "sha256:<digest>"
        evidence_refs:
          - "<test-report>"
          - "<review-record>"
        outcome: "INCOMPLETE"
        limitations:
          - "ExportWorker remediation not yet verified"
        assessed_at: "<timestamp>"
```

Consistency must be checked: do referenced IDs exist, are link types valid, do test cases match applicable scope, does evidence match exact versions, and do statuses conflict with open findings?

### 8.1. A minimal data model

Relational tables or a graph database can be used. Abstractly:

- `Artifacts(id, type, version, owner, status, location)`: stores identified entities.
- `Links(source_id, relation_type, target_id, valid_from, valid_to)`: stores relationships with validity windows/versions if needed.
- `Executions(run_id, test_id, release_id, artifact_digest, environment, result, executed_at)`: stores verification runs.
- `Assessments(claim_id, release_id, decision, evidence_refs, assessed_by, assessed_at)`: stores conclusions and bases.
- `Findings(id, affected_requirement, severity, status, resolution_evidence)`: stores findings and remediation progress.

This is a logical model, not a complete database schema. Protect ID integrity, data sources, permissions, and audit trails when links are edited/deleted.

### 8.2. Examples of automated checks

Pseudocode illustrating checks to catch gaps:

```text
for each security_requirement that applies to target_release:
    assert requirement has a stable ID and owner
    assert requirement has a source (risk / policy / obligation)
    assert requirement links to one or more applicable controls
    assert every required verification method is linked
    assert evidence belongs to the target release/artifact/context
    assert required verification executed successfully
    assert no unaccepted finding invalidates the requirement
    otherwise:
        flag requirement as INCOMPLETE or FAILED for review
```

In real environments, never mandate that **every** requirement use automated tests: some require architecture reviews, audits, runtime configuration checks, or recovery drills. What matters is **matching verification methods to requirement types** with execution evidence.

## 9. Impact analysis when requirements or systems change

Traceability shines most when changes occur. Suppose the team adds `POST /api/documents/bulk-download`.

Do not search only for modified source files. Inspect relationships:

1. Does the new API access documents? If so, it falls within `SR-AUTH-017`.
2. Does it reuse `CTRL-AUTH-03` or introduce a separate path?
3. Are there export workers, presigned URLs, or caches requiring new controls?
4. Does the threat model reveal new trust boundaries?
5. Do existing test cases cover bulk downloads?
6. To what extent do previous release evidence and claims still apply?
7. Do new risks require additional security requirements or controls?

```mermaid
flowchart TD
    CH["Change: bulk-download API"] --> L["Find implementation and related links"]
    L --> R["Affected requirements / risks"]
    R --> T["Tests, reviews, evidence needing updates"]
    T --> V{"Re-verified?"}
    V -->|Yes| E["New evidence bound to release"]
    V -->|No| G["Flag missing / stale"]
    G --> B["Hold decision or review risk"]
    E --> A["Re-evaluate claims and release gate"]
    B --> A
```

### 9.1. Reassessment triggers

Triggers may include:

- New endpoints or workflows touching sensitive data.
- Changes to authorization logic, caching, tokens, or IAM policies.
- Adding external components, new storage, or altering data flows.
- Modifying auth, crypto, secret-management libraries, or network policies.
- Updated standards or contractual obligations affecting requirements.
- New findings, incidents, or exploits invalidating assumptions.
- Changing test execution, test fixtures, build pipelines, or deployment configs.

Each trigger needs an owner, rules identifying affected requirements, and flagging of evidence needing review.

### 9.2. Baselines and requirement versioning

Requirement `SR-AUTH-017` may be version 2 for release A and version 3 for release B. Never silently edit version 2 text while keeping old conclusions. Know **which requirement version governed which release**.

Management practices:

- Snapshot requirement baselines alongside releases;
- Version-control requirement edits with reviews/approvals;
- Link tests and evidence to requirement versions;
- Record migrations when splitting or merging old requirements into new ones.

If one requirement splits into two, mark the old one superseded, link to both new ones, and adjust corresponding tests/evidence. Never erase history, as auditability of prior releases must remain intact.

## 10. Quality and validity of traceability links

An RTM packed with links can still instill false confidence if links are inaccurate or evidence untrustworthy.

### 10.1. Links requiring special scrutiny

| Sign | Why concerning | How to verify |
| --- | --- | --- |
| Requirement lacks source | Unclear rationale or approver | Review risk, policy, obligation origins |
| Requirement lacks control | Requirement may be unimplemented | Design review, find implementation owner |
| Control lacks requirement | May be redundant control or undocumented need | Architecture and corresponding risk review |
| Requirement lacks verification | Unknown how conformance is proven | Design tests/reviews/operational checks |
| Test linked yet lacks execution | Method exists without execution proof | Check CI or test records |
| Execution passed on a different commit | Result may not apply to release | Reconcile commits, digests, configs |
| Open finding while requirement shows PASS | May mask a real flaw | Review finding, narrow scope, and approvals |
| Changed IDs or broken links | Loses history and hinders change analysis | Verify references, redirects/migrations |
| Stale evidence | Claims may be invalidated by changes | Check dependencies and review triggers |
| Links merely say "related" | Unclear what the evidence proves | Use specific relation types, semantic reviews |

### 10.2. Trustworthy evidence must carry context

Example test report metadata:

```yaml
evidence_id: EV-REL42-01
requirement_id: SR-AUTH-017
requirement_version: 3
test_run_id: TR-REL42-017B
source_commit: "<commit>"
artifact_digest: "sha256:<digest>"
environment: "<environment>"
dataset_ref: "<test-fixture>"
result: PASS
executed_at: "<timestamp>"
executor: "<ci-workflow-or-reviewer>"
report_ref: "<immutable-report-reference>"
limitations: ["<documented-exclusions-if-any>"]
```

These fields let assessors distinguish a realistic test with active security filters from a context-free mock test. Not all results require identical YAML formatting; records may live in CI, test management systems, or evidence vaults. Yet essential fields must be traceable.

### 10.3. Avoid overclaiming

If `TC-AUTH-017-B` checks `GET /api/documents/{id}`, passing does not prove `POST /api/documents/export` is secure. When test scope is narrower than the requirement, teams must:

- add tests, reviews, or alternative evaluation methods;
- split requirements into smaller verifiable conditions;
- or document limitations and keep conclusions incomplete for the remaining scope.

**Never turn a green cell in an RTM into a blanket claim that "the system is secure"**.

## 11. Integrating traceability into tooling and CI/CD

Practical setups combine issue trackers, repositories, test management, CI, vulnerability scanners, and evidence stores. Buying an expensive platform is unnecessary to start; agreeing on consistent IDs, relations, and checkpoints is what matters.

### 11.1. Minimal integration workflow

1. **Issue tracker:** author requirements with IDs, sources, owners, risks, and acceptance criteria.
2. **Repository:** pull requests link requirements and describe modified controls.
3. **Test management/code:** test cases cite requirement IDs or use reviewed mappings.
4. **CI/CD:** test runs report outcomes, commits, and artifact digests; store reports safely.
5. **Finding register:** scanners/pentests/incidents log findings linked to requirements or controls.
6. **Release manifest:** aggregates requirement versions, test executions, evidence, and findings.
7. **Release gate:** reads traceability state and risk policy to make decisions.
8. **Operations:** updates evidence post-deploy and upon changes/incidents.

### 11.2. Automated checks for missing links

Pipelines can fail or warn when:

- Critical requirements lack IDs/owners.
- Pull requests modify sensitive controls without linking requirements.
- Test mappings reference nonexistent or retired IDs.
- Test evidence targets an older release.
- Security claims include unverified requirements.
- Threshold-breaching findings remain open without valid risk decisions.
- Requirement versions changed without reviewing acceptance criteria/tests.
- Deployed artifacts differ in digest from verified ones.

However, automation checks only modeled links and criteria. It detects "is a link present" rather than always judging whether links **carry right semantics or genuinely support claims**. Sampled reviews and expert reviews at high-risk points remain essential.

### 11.3. Suggested pull request template

A concise PR description template:

```text
Security requirement IDs: SR-AUTH-017, SR-EXP-006
Risk / threat IDs: RISK-0042
Controls changed: CTRL-AUTH-03, CTRL-EXPORT-02
Affected paths: read, download, export worker
Verification: TC-AUTH-017-A/B, TC-EXP-006-A/B
Evidence / CI run: <link>
Unverified scenarios: <none-or-list>
Open findings / exception: <IDs>
```

Reviewers must verify IDs exist, scopes align, and PR authors did not self-assert invalid scopes. Completely filled PR fields do not automatically confirm controls were enforced.

## 12. Roles and traceability governance

Traceability is an ongoing governance activity, not a spreadsheet task crammed right before audits.

| Role | Primary responsibilities |
| --- | --- |
| **Risk owner / business owner** | Define impact, priorities, and requirement origins from risks/obligations |
| **Security architect / champion** | Interpret requirements, review risk–control links and verification methods |
| **Product / requirements owner** | Manage requirement text, baselines, acceptance criteria, and changes |
| **Developer / technical lead** | Link controls and implementations to requirements, update on code changes |
| **QA / test engineer** | Maintain test mappings, executions, and evidence, especially negative cases |
| **DevOps / platform / SRE** | Ensure build/deploy/runtime evidence ties accurately to artifacts and configs |
| **Security assurance / audit** | Evaluate completeness, link trustworthiness, and residual risk |
| **Approver** | Decide on exceptions or insufficient evidence within authority |

In small teams one person may hold multiple roles. For high risks, enforce appropriate independent reviewers or evidence sources so the same individual never both declares controls compliant and acts as sole verifier.

### 12.1. Key governance rules

- Never reuse IDs for completely different requirements.
- Major requirement changes require reviews and history.
- Traceability links need owners and periodic verification rules.
- Sensitive evidence requires access controls, integrity protection, and policy-compliant retention.
- Never delete unfavorable findings or evidence to polish reports.
- When retiring controls or requirements, record statuses and replacement mappings.
- Gaps affecting release gates must be resolved or backed by valid risk decisions.

## 13. Measuring traceability quality

Useful metrics indicate whether the system answers assurance questions better:

| Metric | Illustrative calculation | Limitation |
| --- | --- | --- |
| **Source coverage** | Applicable requirements with clear risk/policy origins / total applicable requirements | Does not prove source assessment was thorough |
| **Control mapping coverage** | Critical requirements with applicable controls / total critical requirements | Does not prove controls work |
| **Verification linkage** | Requirements with suitable verification methods / total requirements | Semantically wrong test links give false comfort |
| **Evidence-backed coverage** | Requirements with valid release evidence / total applicable requirements | Must inspect evidence quality and results |
| **Stale evidence ratio** | Requirements with expired evidence / total requirements needing verification | Depends on change-detection rules |
| **Orphan artifacts** | Controls/tests/findings lacking required links | Some valid artifacts may not require links |
| **Change impact timeliness** | Time from change to identifying and updating impacted links | Measures speed, not accuracy |
| **Trace correction rate** | Incorrect links caught in reviews / total reviewed links | Requires representative sampling |

Example: 18/20 critical requirements have test mappings = 90% **link coverage**, not "the system is 90% secure". The two missing requirements might represent the most vital confidentiality goals.

### 13.1. Do not score purely by link counts

Maximizing link counts encourages ID-stuffing just to hit quotas. Instead, sample high-risk requirements, ask reviewers to walk from risk to code/tests/evidence and back from findings to requirements. If chains cannot be reproduced on concrete releases, improve link quality.

## 14. Relationship to release gates and assurance decisions

A release gate can query the RTM to assess:

1. Which requirements **apply to the release**?
2. Which requirements act as **hard gates** per policy?
3. Did mandatory verification methods execute on the exact artifact/config?
4. Are there `FAIL`, `UNKNOWN`, or `STALE` outcomes?
5. Do open findings invalidate requirements or evidence?
6. Which exceptions are approved within authority, scope, and expiry?
7. What limitations must accompany claims and final decisions?

```mermaid
flowchart LR
    R["Requirement baseline"] --> G["Release gate"]
    C["Control / implementation mapping"] --> G
    V["Test execution and evidence"] --> G
    F["Finding / exception"] --> G
    A["Artifact and runtime config"] --> G
    G --> D{"Decision"}
    D -->|Pass| P["Approve release"]
    D -->|Insufficient| B["Hold for additions / fixes"]
    D -->|Per policy| E["Conditional approval"]
    P --> H["Monitor and reassess"]
    E --> H
```

If `SR-AUTH-017` is mandatory and exports remain unverified, the gate must not infer passing from metadata-read API results. The right conclusion is **insufficient evidence across full scope**, demanding extra checks, fixes, or validly scoped release restrictions.

**Assurance cases** can use the RTM as a map pointing to evidence. An RTM does not replace expert reasoning explaining why controls, tests, and assumptions support claims.

## 15. Common mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Putting only a requirement ID on a ticket | Unclear which controls, tests, or evidence actually apply | Use typed semantic relationships |
| Overly generic requirements | No criteria for thorough verification | Break into specific, measurable conditions |
| Confusing test cases with test runs | "Test exists" misread as "ran and passed" | Store executions, outcomes, and context separately |
| Forward-only traceability | Code changes hide which requirements are affected | Support backward queries and impact analysis |
| Linking unversioned files | Stale evidence reused for new releases | Track requirement baselines, commits, digests, environments |
| Labeling every link "related" | Unclear whether satisfying or verifying | Standardize relationship types |
| Marking PASS despite open findings | Masks flaws and remediation status | Separate lifecycle, verification, and risk decisions |
| Manually copying stale RTM tables | Links and statuses quickly rot | Use canonical data sources and generate views automatically |
| Tracking only link counts | Many links lacking evidentiary value | Review link quality and risk-weighted coverage |
| Changing IDs or deleting history on refactor | Breaks prior-release traceability and audit trails | Version IDs and map superseded items |
| Updating RTM only pre-audit | Daily changes invalidate evidence | Embed traceability updates into PR, CI, and release |
| Storing sensitive evidence uncontrolled | Logs/reports expose data and secrets | Access control, classification, redaction, and retention |

## 16. Process for implementing traceability from minimal foundations

### Step 1: Select critical requirements

Start with high-impact obligations such as object-level authorization, secret protection, sensitive data encryption, audit logging, and recovery. No need to trace every line of code immediately.

### Step 2: Assign IDs and standardize content

Every requirement gets a stable ID, risk origin, owner, acceptance criteria, and applicability scope. Review with developers, QA, and security to avoid unverifiable definitions.

### Step 3: Map controls and implementations

Specify which controls fulfill each requirement and which components enforce them. Across multiple access paths, inspect each one: internal APIs, batch jobs, exports, caches, databases, and storage.

### Step 4: Link verification methods and evidence

Use test IDs, review IDs, and execution IDs. Record scope, methods, outcomes, commits/artifacts, and environments. For continuous controls like logging or recovery, add operational checks.

### Step 5: Link findings and decisions

Findings must point to affected requirements/controls, remediation status, and retest evidence. When accepting residual risks, record approvers, expiries, and reassessment triggers.

### Step 6: Automate consistency checks

Start with orphan IDs, missing links, and stale evidence, then add risk-based release gate rules. Avoid blocking all changes via untested policies or noisy false positives.

### Step 7: Embed traceability into daily changes

In PRs, require authors to identify impacted requirements and controls. At release, verify evidence against exact artifacts. Post-incident, update risks/requirements/tests and check sibling paths sharing the root cause.

### Step 8: Sample and audit link quality

Pick a few critical requirements, walk from threat to release evidence and back from a finding to the requirement. Ask another team member whether they can independently reconstruct the conclusion; if not, refine relationships or clarify semantics.

## 17. Self-assessment checklist

- [ ] Every critical security requirement has a unique ID, owner, and version/baseline.
- [ ] Every requirement links to a valid objective, risk, policy, or obligation origin.
- [ ] Requirements have verifiable conditions and acceptance criteria.
- [ ] Related controls and implementations are identified with clear scope.
- [ ] Queries work forward from risks to evidence and backward from tests/findings to requirements.
- [ ] Test cases and test executions are separated, recording actual outcomes.
- [ ] Evidence links to the exact commit, artifact, environment, timestamp, and scope.
- [ ] Implementation, verification, findings, and risk decisions are not collapsed into one "Done" box.
- [ ] Exceptions, assumptions, and unverified portions remain visibly disclosed.
- [ ] Adding endpoints, changing architectures, policies, or dependencies triggers impact analysis.
- [ ] Mechanisms catch missing links, orphan artifacts, and stale evidence.
- [ ] RTMs or traceability views allow others to reconstruct assurance conclusions and release decisions.
- [ ] Sensitive evidence and traceability data are protected per permissions and retention policies.
- [ ] Key links are reviewed for **meaning and reliability**, not merely count.

## 18. Scenario questions for application

**Scenario A.** Requirement `SR-AUTH-017` links to three unit tests, all passing. Can we confirm all document read and export paths are secure?

Not yet. Reconcile requirement scope against test scope; unit tests may test only one service method or mock away authorization. Verify download/export/cache paths, configs, and release test runs.

**Scenario B.** A developer renames `DocumentService` to `ContentService` without changing logic. Must a new requirement be created?

Not necessarily. Keep the requirement ID stable; update the implementation link and verify existing checks still apply. If refactoring alters logic, permissions, or data flows, perform impact analysis and retest.

**Scenario C.** A pentest discovers missing tenant checks in the export worker. How must the RTM update?

Link the finding to the requirement/control/implementation; update verification status and assurance claim scope; add or fix tests; post-fix, store retest outcomes on the relevant release and update risk decisions.

**Scenario D.** A test case links to a requirement yet has not executed since the auth library was upgraded. Can the release gate pass it?

No. A linked test case proves only an intended method, not valid current results. Assess upgrade impact and rerun, or obtain alternative policy-compliant verification.

**Scenario E.** A team reports "100% of requirements have links", yet nobody checked whether links are accurate. What does this metric show?

It measures tool field completion, not evidence quality or security conformance. Risk-sample links to verify accuracy and reproducibility for real releases.

## 19. Conclusion

**Requirement traceability** transforms a security requirement from a line in a document into an inspectable chain: risk origin, security objective, identified requirement, control, implementation, verification method, release-bound evidence, findings, remediation, and risk decisions. Bidirectional traceability exposes unverified requirements, orphaned artifacts, and change impacts.

In **security assurance**, traceability does not exist to paint dashboards green. It exists so an independent assessor can navigate from security objectives to current evidence, understand what is verified, what remains missing, and why release or risk-acceptance decisions stand on solid ground.

**A well-traced requirement can still fail. Traceability's true value is making real status and evidentiary grounding crystal clear—and keeping them clear as the system evolves.**
