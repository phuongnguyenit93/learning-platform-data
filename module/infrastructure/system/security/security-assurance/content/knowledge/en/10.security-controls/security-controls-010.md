# Control Mapping: Mapping Security Controls to Risks, Requirements, and Evidence

An e-commerce platform has an order-read API, a report-export worker, an IAM system, and a CI/CD pipeline. Developers report having permission checks, Security reports selecting controls from a standard catalog, and an auditor asks: **"Which controls satisfy the requirement preventing cross-tenant data reads, across which paths are they enforced, on which release were they tested, and where is the evidence?"**

If the answer is merely a row saying "RBAC present: Yes," we still do not know whether a consumer reading data straight from a queue is protected. If there is only a `PASS` unit test result, we do not know whether production runs that exact code. To answer with basis, we need **control mapping**: connecting each objective and risk scenario to requirements, specific controls, implementations, verification procedures, and matching evidence.

This lesson belongs to the **Security control** chapter of the `SECURITY_SECURITY_ASSURANCE` module, where the focus is **evidence-based evaluation** that systems satisfy security objectives: from risk analysis and security requirements, through control design, testing/auditing, to finding remediation. Control mapping makes this entire chain **traceable, assessable, and maintainable** across development and operations.

> **Core takeaway:** A "Mapped" cell shows only that **a link was created**; it does not by itself prove a requirement is met. Assurance conclusions still require scope, rationale for how the control treats risk, implementation/operating effectiveness, trustworthy evidence, and stated limitations.

## 1. What Is Control Mapping?

**Control mapping** is the activity of establishing and maintaining **explainable relationships** between security controls and the artifacts they support, enforce, or require assessment against.

Common relationships include:

- **Risk → Requirement → Control:** which requirements and controls treat a given risk scenario?
- **Control → Implementation:** by what code, configuration, process, or infrastructure is that measure realized?
- **Control → Test/Assessment → Evidence:** what is tested, with what results, and which evidence sources prove it?
- **Control → Finding → Remediation:** where are unmet items recorded and remediated?
- **External standard → Internal requirement/control:** which internal requirements relate to clauses from an adopted standard or framework?
- **Control → Owner → Scope → Lifecycle:** who is accountable, in which environments, for what timeframe, and when must reassessment occur?

One control can support **multiple risks**; one risk can require **multiple controls**; one external clause can map to **multiple internal requirements**. Thus, mapping is typically a **many-to-many** graph, not a 1:1 list matching one control to one standard item.

### Mapping Is Not Mere Name-Matching

The table distinguishes maturity levels of linkage:

| Level | Example Information | What Can Be Concluded? |
|---|---|---|
| **Name match** | "AC-xxx" ↔ "Authorization" | Two names share a topic; does not prove matching scope/criteria |
| **Semantic mapping** | Requirement mandates tenant checks; control enforces owner/tenant authorization | Rationale exists that the control *can* address the clause |
| **Implementation mapping** | Control lives in `OrderService` and `ExportWorker`, naming specific endpoints/queues | Traceable to actual realizations |
| **Assessment mapping** | Links negative tests, code/config reviews, and audit outcomes | Verification method exists for compliance |
| **Evidence-backed mapping** | Tests/reports bound to build, environment, timestamp; runtime reconciled | Grounds exist for conclusions within scope and period |
| **Continuously maintained mapping** | Has owners, update triggers, findings, and post-fix verifications | Links stay accurate as the system evolves |

**A neat-looking mapping does not equal good assurance.** For example, the same `HTTP 401 for anonymous` test gets linked to both "authenticate users" and "prevent cross-tenant data access." That test may fit the first requirement, yet **does not prove object-level authorization** once the caller is logged in.

## 2. Artifacts to Link

To avoid confusing column meanings, define artifacts before building matrices.

| Artifact | Meaning | Example ID |
|---|---|---|
| **Asset / security objective** | Asset and security property needing protection | `ASSET-ORDERS`; confidentiality |
| **Threat / risk scenario** | Scenario that could cause adverse impact | `RISK-AC-01`: cross-tenant order read |
| **Policy / requirement** | Verifiable principle and conditions | `REQ-AC-01`: object-level authorization check |
| **Control definition** | Measure chosen to reduce risk or meet requirements | `CTRL-AUTHZ-01` |
| **Control implementation** | Actual code/config/workflow running in a specific place | `OrderService.readOrder`, DB policy |
| **Assessment procedure** | How the control is verified, pass criteria, and scope | `TEST-AC-01`: cross-tenant denial |
| **Evidence** | Source record of assessment/operational outcomes | `EVD-IT-AC-01`: release-linked CI report |
| **Finding / gap** | Deviation or missing evidence and impact | `FND-EXP-02`: worker bypass |
| **Risk treatment / exception** | Decision to fix, mitigate, or accept risk | `EXC-AC-01`, with owner and expiry |
| **External reference** | Clause from an adopted standard/framework | `REF-ACCESS-01` + version and source |

Example general relationship diagram:

```mermaid
flowchart LR
    A["Asset / Security objective"] --> R["Risk scenario"]
    R --> Q["Security requirement"]
    Q --> C["Control definition"]
    C --> I["Implementation: code / IAM / workflow"]
    I --> T["Assessment procedure"]
    T --> E["Evidence"]
    E --> X["Assurance conclusion"]
    X --> F["Gap / finding / remediation"]
    F --> I
    S["External standard / framework clause"] -. "explained mapping" .-> Q
    S -. "explained mapping" .-> C
    O["Owner + scope + version"] -. "governance" .-> C
```

**Flowing from risks to evidence explains "why controls exist."** The reverse direction matters equally: an auditor starting from evidence must trace back **what was verified and which claims are permissible to conclude**.

## 3. Which Decisions Does Mapping Support?

Control mapping has value when answering practical questions:

1. **Coverage:** do high-risk objectives/risks/requirements have suitable controls assigned?
2. **Gap analysis:** are there requirements without controls, controls without implementations, or implementations without evidence?
3. **Duplication/overlap:** do multiple tools cover the same function while another layer is missing, or do two teams each assume the other owns it?
4. **Impact analysis:** changing an IdP, policy, service, vendor, or standard affects which controls and evidence?
5. **Audit readiness:** are assessment scope, evidence sources, owners, and exceptions traceable?
6. **Risk treatment:** a failing finding impacts which risk scenarios; are temporary feature limits or risk acceptances needed?
7. **Prioritization:** does a missing control on sensitive data paths outweigh an "unmapped" cell on a low-risk asset?

Mapping **is not** taking an external checklist and coloring every row green. Marking a clause "Not Applicable" requires **scope-valid rationale and authorized confirmation**, not a shortcut to inflate pass rates.

## 4. Five Mapping Dimensions Frequently Conflated

### 4.1. Risk-Based Mapping: Risk-to-Control

Start with loss-inducing scenarios, identify **attack or violation paths**, and document why each control was chosen.

Example: `RISK-AC-01` is a valid user reading another tenant's orders. MFA alone does not directly fix object-level authorization flaws; object-level authorization is needed. MFA helps reduce certain identity-takeover risks, yet must never be logged as the sole control "remediating BOLA."

One risk may require controls across **preventive, detective, and corrective** layers. They complement one another, yet must record **distinct objectives**: block access, detect abuse, revoke privileges, or limit harm.

### 4.2. Requirement-Based Mapping: Requirement-to-Control

Requirements must state testable behaviors. If `REQ-AC-01` says "every order-read path must verify matching principal, tenant, and owner," mapping must reach both synchronous APIs **and** data-reading workers/exports/batches.

If a control covers only `GET /api/orders/{id}`, the link to a requirement covering "all read paths" must be marked **PARTIAL**, never "COVERED" system-wide.

### 4.3. Standard-Based Mapping: Framework-to-Internal-Control

Organizations may use sources like ISO/IEC 27001, ISO/IEC 27002, NIST SP 800-53, NIST CSF, or OWASP ASVS depending on scope and needs. Mapping must store:

- **Source name, version, clause/control ID, and criterion text** from the official version adopted by the organization.
- **Applicability:** does the clause apply to the specific assets, data, environments, and obligations?
- **Semantic equivalence:** does the internal control meet the external criterion **fully, partially, or indirectly as support**?
- **Missing portions:** which parts of the external criterion remain unimplemented or untested?
- **Evidence:** which evidence backs the conclusion; was it assessed in the exact scope?
- **Mapping and exception approval authority:** who owns the interpretation?

**Never assume two frameworks are equivalent merely because descriptions contain "access control."** One source may focus on approvals and periodic reviews, whereas an internal control checks request-time permissions. When standard versions change, re-evaluate content rather than swapping reference IDs.

### 4.4. Realization Mapping: Control-to-Implementation

The control definition "verify authorization before reading orders" can be realized in multiple places:

- `OrderService` checks owner/tenant.
- Worker checks job context and permissions when exporting data.
- Database enforces tenant-scoped queries or row-level security (where design fits).
- Object storage restricts download rights on export files.
- Gateway validates input authentication yet **does not replace** per-object permissions.

Mapping must record **processing paths, versions, and owners**. Linking to a PR without identifying exact files/flows fails to prove the control exists everywhere needed.

### 4.5. Assurance Mapping: Control-to-Test-to-Evidence

This connects to **security assurance**. Every link must state:

- **Claim:** what is to be proven (e.g., "tenant B's orders are not returned to user A").
- **Assessment method:** code review, negative tests, config checks, audit samples, drills, etc.
- **Acceptance criteria:** what counts as pass, fail, or insufficient evidence.
- **Evidence:** original results, timestamps, actor/tool, scope, build/config, generation and protection methods.
- **Limitations:** untested paths/conditions and residual risk.

**Evidence from one layer does not substitute for another:** PR reviews show design/code changed; integration tests show behavior in test environments; deployment records identify what deployed; quarterly operational evidence backs claims of operating effectiveness across the quarter.

## 5. Many-to-Many Nature and Incomplete Mappings

Control mapping is inherently multi-dimensional; rows should never assume 1:1 links.

| Pattern | Example | Risk When Mishandled |
|---|---|---|
| **One risk → many controls** | BOLA needs authorization, storage permissions, and unauthorized-access detection | Assuming MFA or logs alone fully resolved the risk |
| **One control → many requirements** | Workload identity controls support both authentication and least privilege | Auto-marking PASS for all requirements after testing one behavior |
| **One requirement → many implementations** | Cross-tenant read ban spans HTTP, queues, and exports | Missing consumers bypassing the gateway |
| **One test → many claims** | Authorization tests may support multiple matching requirements | Claiming beyond behaviors the test actually observed |
| **One evidence → many mapping links** | Same build report linked across multiple test IDs | Counting multiple links as independent evidence |
| **Many framework clauses → one internal control** | Multiple sources address access management | Confusing topical similarity with meeting full criteria |

Links can be tagged **DIRECT** (control directly meets it), **SUPPORTING** (helps but insufficient alone), or **NOT_RELEVANT**. To report coverage, use dedicated statuses like **FULL, PARTIAL, GAP, UNKNOWN**, rather than collapsing into a single `Y/N` cell.

**A control can satisfy one requirement while merely supporting another.** For instance, audit logs are a direct control for "log privilege-grant events," yet only a supporting control for "prevent unauthorized access." Mapping must make this distinction clear.

## 6. Step-by-Step Control Mapping Methodology

### Step 1 — Establish Scope and Decision Goals

State systems, environments, data, trust boundaries, timeframes, and reporting audience. Example:

- **Systems:** `order-service`, `export-worker`, `order-db`, and export file store.
- **Environment:** production; release `release-2026-11` (hypothetical).
- **Assets:** orders and customer data partitioned by tenant.
- **Assessment period:** design/implementation check at release and operation over a defined window.
- **Goal:** prove data read/export paths enforce object-level authorization.
- **Out of scope:** e.g., an independent billing system, stated explicitly.

Never apply a single conclusion org-wide if evidence comes from one service. **Scope is part of a claim's meaning**, not an optional footnote.

### Step 2 — Normalize Requirement Sources and Risk Register

Gather requirements from policies, internal standards, relevant obligations, threat models, risk registers, designs, and historical findings. Give each requirement a stable ID, pass criteria, owner, priority, and scope.

For example, distinguish:

- `REQ-AC-01`: order access must check matching user/tenant.
- `REQ-EXP-01`: every export job must be approved and bound to trusted sources.
- `REQ-LOG-01`: every successful/failed export must emit appropriate audit events.

These three requirements differ in nature and must not be merged into "ACCESS-SECURE: Yes."

### Step 3 — Select Controls by Scenario and Mechanism of Impact

For each requirement, analyze **how risk changes** when the control works properly. Example:

| Requirement | Appropriate Control | Expected Effect |
|---|---|---|
| `REQ-AC-01` | `CTRL-AUTHZ-01`: check tenant/owner pre-access | Preventive: blocks unauthorized reads |
| `REQ-EXP-01` | `CTRL-EXPORT-01`: worker validates job/approval | Preventive: blocks forged or over-privileged exports |
| `REQ-LOG-01` | `CTRL-AUDIT-01`: audit events and log protection | Detective/supporting: traceability and detection |
| `REQ-REV-01` | `CTRL-REVIEW-01`: entitlement reviews | Detective/corrective: detects and revokes excess rights |

Do not attach controls based on keyword matches. Record **rationale** in the link: checking owner and tenant prior to returning orders eliminates unauthorized access via `orderId` tampering.

### Step 4 — Document Implementation Locations, Dependencies, and Owners

One control definition can have multiple implementations:

| Control | Implementation / Enforcement Point | Owner | Assumptions to Assess |
|---|---|---|---|
| `CTRL-AUTHZ-01` | Service policy and tenant-bound queries | Order team | Principal comes from trusted auth source |
| `CTRL-EXPORT-01` | Export worker validates job and approval | Export team | Queue IAM and approval store are right; jobs unforgeable |
| `CTRL-AUDIT-01` | API/worker events to log pipeline | Platform + App team | Logs have scope/retention, tamper-protected |
| `CTRL-REVIEW-01` | IAM review campaign and revocation flow | Identity team | Entitlement population complete, including inherited rights |

When multiple groups participate, distinguish **control owner**, **implementation owner**, **evidence producer**, and **assessor**. For shared controls from platforms or vendors, identify **which portion is inherited and which portion the app/customer team must still enforce**.

### Step 5 — Design Verification Procedures and Criteria

Place tests **where the requirement must hold**, not merely where testing is easy. Tests may cover:

- Positive: right principal and tenant permitted.
- Negative: user with same role in another tenant blocked with zero data leaked.
- Missing attribute: absent identity/owner/approval properly denied.
- Bypass: queues, caches, exports, internal endpoints, or direct service calls cannot bypass the control.
- Failure: policy source/IdP/approval service faults fail safely.
- Operational: permissions granted/revoked, logs, or reviews executed within period.

### Step 6 — Link Traceable Evidence

Evidence must bind to **the exact test/assessment**: test name, environment, timestamp, commit/build, actor/tool, outcome, and origin. Never link `EVD-XX` if the file does not exist or what it tested is unclear.

For claims of continuous quarterly operation, **in-period** operational evidence is needed, not just a one-off staging run. Where data is absent, mark **PENDING / INCONCLUSIVE**, never defaulting to `PASS`.

### Step 7 — Assess Coverage, Log Findings, and Residual Risk

Assurance determines whether all requirement conditions are met. Identify:

- **Unmapped requirement:** no matching control assigned.
- **Unimplemented control:** description exists without enforcement mechanism.
- **Unassessed implementation:** code/config exists yet untested.
- **Partial coverage:** covers HTTP API only, missing worker/export.
- **Failed assessment:** tests reveal unauthorized access still succeeds.
- **Stale evidence:** evidence belongs to another release or expired per criteria.
- **Unsupported external claim:** external standard mapping lacks clause, version, or evidence.

Every significant gap needs an owner, risk level, deadline, and treatment decision. **Never use risk acceptance to turn an unmet control into a verified control.**

### Step 8 — Bidirectional Review and Maintenance on Change

Review from **requirements to evidence** to spot missing pieces; from **evidence back to requirements** to prevent out-of-scope claims; from **findings to risks/assets** to prioritize fixes. When endpoints are added, IAM changes, standards update, or incidents occur, links and conclusions require reassessment.

## 7. End-to-End Example: Mapping for Data-Export API and Worker

Suppose an application exposes:

- `GET /api/orders/{id}`: reads a single order.
- `POST /api/exports`: requests data export.
- `export-worker`: pulls jobs from a queue, queries data, and writes files to object storage.
- IAM/IdP: identity and permission source; approval workflow: confirms data-export authority.

In the threat model, authenticated users might guess `orderId`, alter `tenantId` in payloads, or forge jobs in the queue if controls fall short.

### 7.1. Initial Mapping Matrix

**Table data is purely hypothetical for learning**; evidence IDs represent types of records *that should exist*, not claims they were collected in reality.

| Risk | Requirement | Control and Location | Expected Test/Evidence | Illustrative Mapping Status |
|---|---|---|---|---|
| `RISK-AC-01` cross-tenant read | `REQ-AC-01` per-order authorization | `CTRL-AUTHZ-01` at `OrderService` | `TEST-AC-01`: owner/cross-tenant; PR + integration report | **PARTIAL** — main API specified; export path needs separate check |
| `RISK-EXP-01` unauthorized export | `REQ-EXP-01` bind job and approval | `CTRL-EXPORT-01` at worker | `TEST-EXP-01`: forged job/wrong tenant/expired approval | **GAP** — worker does not yet verify job source |
| `RISK-EXP-01` | `REQ-LOG-01` export audit | `CTRL-AUDIT-01` at API/worker | `TEST-LOG-01`: events carry actor, job, outcome, time | **PENDING** — production log pipeline unverified |
| `RISK-PRIV-01` excess rights | `REQ-REV-01` periodic entitlement review | `CTRL-REVIEW-01` at IAM | Population, review decisions, revocation evidence | **PENDING** — audit-period evidence not yet collected |
| `RISK-EXP-01` file exposure | `REQ-DOWNLOAD-01` restrict file downloads | `CTRL-STORAGE-01` at object storage | Cross-tenant tests, expired links, policy reviews | **UNKNOWN** — all download paths not yet inventoried |

**PARTIAL** means related pieces exist without full claim coverage. **GAP** means a concrete defect was found. **PENDING** means procedures/evidence are incomplete. **UNKNOWN** means data is insufficient to tell. Never collapse these statuses into `PASS`.

### 7.2. Analyzing Exact Boundaries and Paths

```mermaid
flowchart LR
    U["User / Browser"] --> GW["API Gateway"]
    GW --> SVC["OrderService"]
    SVC --> DB[("Orders DB")]
    SVC --> Q[("Export queue")]
    Q --> W["Export worker"]
    W --> DB
    W --> OBJ[("Export storage")]
    OBJ --> U
    SVC -. "Authorization evidence" .-> E["Evidence store"]
    W -. "Worker tests, runtime events" .-> E
    Q -. "IAM policy / config" .-> E
    OBJ -. "Storage policy / tests" .-> E
```

The `User → Gateway → OrderService` path can use `CTRL-AUTHZ-01`, yet **the worker does not traverse the gateway**. Consequently, `CTRL-EXPORT-01` must validate **job, tenant, requester, and approval from trusted sources** before reading or writing files. Next, `CTRL-STORAGE-01` must protect **file download rights**. These are separate evaluation points within one business flow.

### 7.3. Valid vs. Invalid Claims

**Overbroad, unfounded claim:** "All data reads and exports are protected because the API uses authentication and green tests."

**Properly bounded claim:** "Within `release-X`, the HTTP order-read path was verified for principal and tenant under stated cases. The asynchronous export flow lacks evidence meeting `REQ-EXP-01`, leaving an open finding/risk needing remediation."

Mapping's goal is not turning tables green, but **surfacing missing pieces before they become incidents** and accurately stating current assurance levels.

## 8. YAML Control Mapping Register Example

A mapping management system should separate **control definitions**, **links**, **evidence**, and **assessment outcomes**. The YAML below illustrates structure for one read path and one export path; placeholders are not existing evidence:

```yaml
mapping_id: "MAP-ORD-2026-01"
revision: "1.0"
module: "SECURITY_SECURITY_ASSURANCE"
scope:
  system: "order-platform"
  environments: ["production"]
  assessed_release: "release-X"
  boundaries: ["HTTP order read", "async export", "download"]
  assessment_period: "<start-and-end-dates>"
source_references:
  - id: "REF-AC-01"
    source: "<adopted-standard-or-internal-policy>"
    version: "<exact-version>"
    clause: "<specific-clause>"
    applicability: "APPLICABLE"
    rationale: "Addresses access to customer data"
risks:
  - id: "RISK-AC-01"
    scenario: "Authenticated caller reads another tenant's order"
  - id: "RISK-EXP-01"
    scenario: "Export job bypasses tenant or approval rules"
requirements:
  - id: "REQ-AC-01"
    text: "Object-level and tenant-aware authorization"
    mandatory: true
  - id: "REQ-EXP-01"
    text: "Trusted job and approval check before export"
    mandatory: true
controls:
  - id: "CTRL-AUTHZ-01"
    type: "preventive"
    owner: "<order-team>"
    implementations: ["OrderService authorization + database query"]
  - id: "CTRL-EXPORT-01"
    type: "preventive"
    owner: "<export-team>"
    implementations: ["ExportWorker job validation"]
links:
  - id: "LINK-AC-01"
    risk_ids: ["RISK-AC-01"]
    requirement_ids: ["REQ-AC-01"]
    control_id: "CTRL-AUTHZ-01"
    relationship: "DIRECT"
    scope: "HTTP order read"
    coverage: "PARTIAL"
    assessment: "PENDING"
    test_ids: ["TEST-AC-01"]
    evidence_refs: ["<release-linked-integration-test>"]
    limitations: ["Async export evaluated separately"]
  - id: "LINK-EXP-01"
    risk_ids: ["RISK-EXP-01"]
    requirement_ids: ["REQ-EXP-01"]
    control_id: "CTRL-EXPORT-01"
    relationship: "DIRECT"
    scope: "Async export worker"
    coverage: "GAP"
    assessment: "FAILED"
    test_ids: ["TEST-EXP-01"]
    evidence_refs: ["<authorized-review-and-test-reference>"]
    finding_ids: ["FND-EXP-02"]
findings:
  - id: "FND-EXP-02"
    description: "Worker trusts unverified tenant data from queue"
    owner: "<export-team>"
    treatment: "Fix and re-test; interim restrictions"
    target_date: "<agreed-date>"
    verification: "NOT_VERIFIED"
residual_risk:
  owner: "<authorized-risk-owner>"
  decision_ref: "<decision-or-pending>"
reassessment_triggers:
  - "New export route or tenant identity mapping"
  - "Release, IAM policy, control or source standard changes"
```

**Meaning of key fields:**

- `source_references` are not compliance evidence; they are **criteria sources** whose versions/clauses require verification.
- `links` carry unique IDs because **the same control** may cover one requirement while merely supporting another.
- `coverage` reflects control scope across design/implementation; `assessment` reflects **evaluation outcomes**. The two are distinct.
- `evidence_refs` must point to real evidence when put into operation. Placeholders do not count as evidence.
- `findings` and `residual_risk` do not vanish across releases without explicit verification and decisions.

When automating, structures can be split into multiple tables/objects, provided **IDs remain stable, relationships consistent, scope versioned, and access to sensitive evidence controlled**.

## 9. Checking Mapping Consistency in Java 17

Beyond reviewing content and control effectiveness, code can catch **mapping data-reference bugs** such as unlinked requirements, nonexistent controls, or evidence from another release.

The example below **does not assess system security**; it checks *partial* relational integrity across `Requirement`, `Control`, `Evidence`, and `Link` in a provided dataset.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ControlMappingValidator {
    private ControlMappingValidator() {}

    public record Requirement(String id, boolean mandatory) {}
    public record Control(String id, String owner) {}
    public record Evidence(
            String id, String controlId,
            String releaseId, boolean passed) {}
    public record Link(
            String requirementId, String controlId, String evidenceId) {}

    public static List<String> check(
            List<Requirement> requirements,
            List<Control> controls,
            List<Evidence> evidences,
            List<Link> links,
            String targetRelease) {

        Map<String, Control> controlsById = new HashMap<>();
        for (Control control : controls) {
            controlsById.put(control.id(), control);
        }

        Map<String, Evidence> evidenceById = new HashMap<>();
        for (Evidence evidence : evidences) {
            evidenceById.put(evidence.id(), evidence);
        }

        Set<String> requirementIds = new HashSet<>();
        Set<String> linkedRequirementIds = new HashSet<>();
        for (Requirement requirement : requirements) {
            requirementIds.add(requirement.id());
        }

        List<String> issues = new ArrayList<>();

        for (Link link : links) {
            if (!requirementIds.contains(link.requirementId())) {
                issues.add("UNKNOWN_REQUIREMENT: " + link.requirementId());
            } else {
                linkedRequirementIds.add(link.requirementId());
            }

            if (!controlsById.containsKey(link.controlId())) {
                issues.add("UNKNOWN_CONTROL: " + link.controlId());
            }

            Evidence evidence = evidenceById.get(link.evidenceId());
            if (evidence == null) {
                issues.add("MISSING_EVIDENCE: " + link.evidenceId());
                continue;
            }
            if (!evidence.controlId().equals(link.controlId())) {
                issues.add("CONTROL_MISMATCH: " + evidence.id());
            }
            if (!evidence.releaseId().equals(targetRelease)) {
                issues.add("RELEASE_MISMATCH: " + evidence.id());
            }
            if (!evidence.passed()) {
                issues.add("FAILED_EVIDENCE: " + evidence.id());
            }
        }

        for (Requirement requirement : requirements) {
            if (requirement.mandatory()
                    && !linkedRequirementIds.contains(requirement.id())) {
                issues.add("UNMAPPED_REQUIREMENT: " + requirement.id());
            }
        }
        return issues;
    }
}
```

This is a Java 17 example on simple data records **assuming lists/IDs are non-null and unique**. Real systems must validate formatting/uniqueness, data sources, evidence-edit permissions, duplicate links, scope, time periods, and freshness before audit use. `evidence.passed() == true` is merely an **input field**, never proving tests actually ran or criteria were sound.

### JUnit 5 Tests for the Validator

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.List;
import org.junit.jupiter.api.Test;

class ControlMappingValidatorTest {
    @Test
    void acceptsConsistentReferencesForSameRelease() {
        var requirements = List.of(
                new ControlMappingValidator.Requirement(
                        "REQ-AC-01", true));
        var controls = List.of(
                new ControlMappingValidator.Control(
                        "CTRL-AUTHZ-01", "order-team"));
        var evidence = List.of(
                new ControlMappingValidator.Evidence(
                        "EVD-AC-01", "CTRL-AUTHZ-01",
                        "release-X", true));
        var links = List.of(
                new ControlMappingValidator.Link(
                        "REQ-AC-01", "CTRL-AUTHZ-01", "EVD-AC-01"));

        var issues = ControlMappingValidator.check(
                requirements, controls, evidence, links, "release-X");

        assertTrue(issues.isEmpty());
    }

    @Test
    void flagsUnmappedRequirementAndOldReleaseEvidence() {
        var requirements = List.of(
                new ControlMappingValidator.Requirement(
                        "REQ-AC-01", true),
                new ControlMappingValidator.Requirement(
                        "REQ-EXP-01", true));
        var controls = List.of(
                new ControlMappingValidator.Control(
                        "CTRL-AUTHZ-01", "order-team"));
        var evidence = List.of(
                new ControlMappingValidator.Evidence(
                        "EVD-AC-01", "CTRL-AUTHZ-01",
                        "release-old", true));
        var links = List.of(
                new ControlMappingValidator.Link(
                        "REQ-AC-01", "CTRL-AUTHZ-01", "EVD-AC-01"));

        var issues = ControlMappingValidator.check(
                requirements, controls, evidence, links, "release-X");

        assertTrue(issues.stream().anyMatch(
                issue -> issue.contains("UNMAPPED_REQUIREMENT")));
        assertTrue(issues.stream().anyMatch(
                issue -> issue.contains("RELEASE_MISMATCH")));
    }
}
```

**Major limitation of the validator:** code can see "evidence matches the release" without knowing whether the test verified the right requirement, executed in production, resisted tampering, or missed unexamined bypass paths. That remains **assessment/assurance** responsibility, un-inferable from ID relations alone.

Validators can be extended to check `scope`, `environment`, `valid_until`, `assessment_result`, owner, and finding states. Yet every rule added needs a **clear business definition** so "zero metadata errors" never gets confused with "security control PASS."

## 10. Mapping External Standards: Crosswalks and Limits

A **crosswalk** maps clauses across multiple frameworks/standards and internal controls. It helps when reporting one system to multiple stakeholders, yet invites errors when overly focused on control names.

A **blank template** reference table, making no claim that real clauses are equivalent:

| Selected Requirement Source | Requirement Goal | Internal Requirement | Internal Control | Mapping Note | Evidence to Evaluate |
|---|---|---|---|---|---|
| `<ISO clause + version>` | Manage access rights | `REQ-AC-01` | `CTRL-AUTHZ-01` | Covers app permission checks only; admin processes assessed separately | Policy review and tests |
| `<NIST control ID + revision>` | Protect resource access | `REQ-AC-01` | `CTRL-AUTHZ-01` | Verify scope/parameters and shared/inherited responsibilities | Tests, IAM, runtime |
| `<OWASP ASVS requirement + version>` | Verify app authorization | `REQ-AC-01` | `CTRL-AUTHZ-01` | Requires negative tests per applicable level | Tests and reviews |
| `<internal policy clause>` | Ensure each export has approval | `REQ-EXP-01` | `CTRL-EXPORT-01` | Beyond object-level reads, verify approval workflow | Approval and worker tests |

Never guess clause numbers from examples in other documents. Each source needs **exact version, authoritative text, scope, and reviewed mapping conclusions**. If a source control requires approvals, logging, and periodic reviews together while an internal control performs only approvals, the matching status must be **PARTIAL**.

### Common Controls, Inherited Controls, and Shared Responsibility

Platforms can provide shared controls like IdP, network segmentation, secrets manager, SIEM, or backups. Such controls can be **inherited** by many apps, yet distinguish:

- **Provider/Platform responsibility:** operating infrastructure and committed layers.
- **Application responsibility:** proper configuration and integration, managing identities/roles, checking business permissions, avoiding trusted-path bypasses.
- **Evidence provider:** who holds evidence on configs, checks, timeframes, and limits of inherited portions?
- **Residual gap:** are parts of the criteria left uncovered by the provider?

For instance, an IdP authenticating users does not replace `order-service` checking whether a user has permission on `order-42`. Mapping must separate **inherited authentication controls** from **application-enforced authorization controls**.

## 11. Calculating Coverage Without Misleading Readers

Mapping coverage helps when **denominators and "covered" criteria** are properly defined.

Suppose a system has **8 mandatory requirements** in scope:

- 6 requirements link to relevant controls.
- Out of those 6, 4 have adequate evidence and a `VERIFIED` conclusion for the chosen scope.
- 2 requirements are mapped yet lack assessment/evidence.
- 2 requirements lack matching controls.

Then:

```text
Mapping coverage = 6 / 8 × 100 = 75%

Verified requirement coverage = 4 / 8 × 100 = 50%
```

**75%** reflects creating links; **50%** reflects requirements backed by passing evidence per example criteria. These two metrics answer different questions.

| Metric | Numerator | Denominator | Limitations |
|---|---|---|---|
| **Requirement mapping coverage** | Applicable requirements with at least one fit mapping | All applicable requirements in scope | Does not prove implementation/operation |
| **Verified requirement coverage** | Applicable requirements evaluated as fully met in scope | All applicable requirements | Depends on evidence quality and freshness |
| **Evidence freshness** | Links with currently valid evidence per criteria | Links requiring evidence | Does not prove evidence tested right requirement |
| **Control assessment completion** | Controls assessed in period per plan | Controls due for assessment in period | "Assessed" does not equal "passed" |
| **Open high-risk gaps** | Unremediated/unaddressed critical gaps/findings | Not necessarily a percentage | Requires examining impact and environment |
| **Mapping change latency** | Time from impactful change until mapping updates | In-scope changes | Measures governance speed only, not security directly |

**Do not count one requirement multiple times** just because it has three controls. **Do not count the same report three times** across three mapping links as three independent assessments. In percentages, handle `NOT_APPLICABLE`, `PARTIAL`, `UNKNOWN`, `FAILED`, `EXCEPTION`, and `STALE` explicitly.

Risk-weighted coverage can aid prioritization, provided **weights, risk scales, aggregation formulas, and meaning** are published. Never report "89% secure" merely because a spreadsheet outputs a precise-looking percentage.

## 12. Design Effectiveness, Implementation, and Operating Effectiveness

Control mapping serves as a "map" to evidence, yet you must know **which claim type** each piece supports.

### Design Effectiveness

Question: **Does the control address the risk scenario if executed as designed?**

For `CTRL-EXPORT-01`, design must cover trusted job origin, requester, tenant, approval, expiry, replay handling, and checking before file creation. DFDs and threat models support this, yet do not prove code matches.

### Implementation Effectiveness

Question: **Is the control implemented accurately and completely in required components?**

Code reviews, integration tests, policy configs, IAM, queue configs, and storage must map to **exact processing paths**. If only the API checks permissions while the worker lacks controls, the full requirement cannot pass.

### Operating Effectiveness

Question: **During an assessment period, did the control operate properly and consistently?**

For example, auditing export approvals across a quarter requires verifying the *population* of all exports, pre-export approvals, authorized approvers, and emergency access cases. An end-of-quarter config screenshot does not prove proper operation throughout the quarter.

| Assessment Level | Fit Evidence | Insufficient to Conclude on Its Own |
|---|---|---|
| **Design** | Threat models, design reviews, control specs | Signed policy ≠ operating effectiveness |
| **Implementation** | Code/configs, integration tests, builds/deployments | Green unit tests ≠ every path enforced |
| **Operating** | Logs, approvals, access reviews, in-period observations | Config today ≠ active throughout period |
| **Remediation verification** | Regression tests, deploy records, old-bug-path checks | Merged PR / `Done` ticket ≠ fixed in production |

Mapping must store **assessment type**, **objective**, **scope**, and **timestamp**. If evidence for one level is absent, mark the limitation explicitly rather than plugging gaps with evidence from another level.

## 13. Claim – Argument – Evidence: Mapping to Support Reasoning

A strong mapping reads like an **assurance case**.

| Component | `RISK-EXP-01` Example |
|---|---|
| **Claim** | Within assessed `release-X` scope, export commands do not execute when caller/job lacks appropriate permission |
| **Argument** | All export paths pass through PEP; principals and approvals derive from trusted sources; worker re-checks context; storage blocks cross-tenant downloads |
| **Controls** | `CTRL-AUTHZ-01`, `CTRL-EXPORT-01`, `CTRL-STORAGE-01`; logs support detection |
| **Assessment procedures** | Negative API/queue tests, code/config reviews, storage download tests, deployment checks |
| **Evidence** | Commit-linked CI results, versioned configs, release records, relevant runtime events |
| **Assumptions** | Tokens validated, queue IAM trustworthy, approval store untampered, accurate clocks |
| **Limitations** | One legacy export path untested or audit logs cover shorter window |
| **Conclusion** | Pass/fail/insufficient evidence **within scope and criteria**; residual risk stated explicitly |

Critically, **the argument must explain causal mechanics**: what pre-read/export permission checks prevent; what audit logs detect; what approvals constrain. Without explanation, a matrix full of `X` marks can still miss core risks.

One evidence item may support multiple claims **if its contents genuinely pertain to each claim**, yet the same artifact must not be counted as multiple independent proofs to artificially inflate confidence.

## 14. Mapping Gaps, Findings, Exceptions, and Remediation

When mapping shows unmet requirements, distinguish the issue's nature:

| Status | Example | Right Handling |
|---|---|---|
| **Mapping gap** | Requirement not yet linked to controls | Review design or catalog, assign owner |
| **Design gap** | Checks role only, omits tenant | Revise requirement/control design, update threat model |
| **Implementation gap** | Worker can bypass API policy | Fix worker, write integration tests, verify deployment |
| **Operating gap** | Approval workflow skipped on several exports | Verify events, find root cause, apply corrective actions |
| **Assessment gap** | Control exists yet tests lack negative cases | Improve evaluation procedures; do not self-mark PASS |
| **Evidence gap** | CI report lacks build link or period logs missing | Collect evidence from right sources and state limits |
| **Reference gap** | States "ISO compliant" without clause/version | Clarify source, applicability, and semantic mapping |
| **Accepted residual risk** | Owner temporarily accepts a gap under authority | Document decision, expiry, and measures; never mark finding passed |

### Finding Example `FND-EXP-02`

**Criteria:** `REQ-EXP-01` requires every data-export job to verify permissions and approvals from trusted sources.

**Condition:** `export-worker` uses `tenantId` straight from the queue payload without checking valid jobs/approvals.

**Evidence:** code review, producer IAM inspection, and wrong-tenant payload test in an authorized environment with versioned results stored.

**Risk:** anyone able to enqueue jobs risks triggering exports of another tenant's data.

**Remediation:** bind jobs to approved records in a trusted store; check permissions at consumer; restrict producer IAM; add cross-tenant/replay tests; enforce permissions on export files.

**Verification:** retest failed path on deployed build, confirm zero unauthorized jobs/files created, and update mapping status across related flows.

**Never conclude from PR merge alone:** controls must be verified on the affected release/environment. If post-fix data is incomplete, mark `RETEST_PENDING` or `EFFECTIVENESS_PENDING`, never `VERIFIED`.

When temporary compensating controls are applied, mapping can add a `COMPENSATING` link with limitations. This **does not remove the primary flaw**; update residual risk and obtain the risk owner's decision.

## 15. Mapping Responsibilities and Governance

No single person holds complete knowledge across risks, code, infrastructure, obligations, and evidence. Divide responsibilities clearly.

| Role | Mapping Responsibilities |
|---|---|
| **Risk / asset owner** | Define risk scenarios, scope, impact, and approve residual risk treatment |
| **Security governance / control catalog owner** | Manage IDs/taxonomy, versioning, standard sources, link definitions, and exception workflows |
| **AppSec / Security architect** | Validate risk→requirement→control fit, threat modeling, and remaining gaps |
| **Developer / Tech Lead** | Document implementations, tests, release context; fix logic and supply app evidence |
| **Platform / Operations** | Document shared controls, IAM, logging, pipelines, runtime evidence, inherited duties |
| **Product / Data owner** | Define data classification, business permissions, and finding impact |
| **Auditor / Independent assessor** | Evaluate semantic mapping, evidence completeness/fit, conclusion limits, and remediation effectiveness |
| **Compliance / Legal when relevant** | Interpret external obligations, clause scope, and reporting requirements |

A practical division assigns **one primarily accountable owner per control**, potentially alongside multiple implementation owners. Mapping creators should have **independent review** when linking to high-risk requirements or external compliance claims.

### Minimum Fields for Change Management

- `mapping_id`, `revision`, editor, and timestamp.
- `risk_id`, `requirement_id`, `control_id`, `implementation_id`.
- `relationship` and **rationale**; scope, environment, and assessment period.
- `owner`, assessor, and decision-approval authority.
- `assessment_method`, `evidence_refs`, `assessment_result`, `limitations`.
- `finding_id`, `residual_risk`, `exception_ref`, `next_review`.
- `source_standard_version` and applicability/tailoring logic for external sources.

## 16. Maintaining Mappings in DevSecOps and Operations

A mapping accurate today may break after the next deployment. Control mapping requires a **lifecycle** and change triggers rather than a one-time pre-audit exercise.

```mermaid
flowchart TD
    A["Changes to code, IAM, architecture, standards, or risks"] --> B["Impact analysis on mapping graph"]
    B --> C["Identify affected requirements/controls/implementations"]
    C --> D["Update ownership, scope, tests, and evidence"]
    D --> E["Run risk-based assessment / review"]
    E --> F{"Control compliant and valid evidence?"}
    F -- "No / missing" --> G["Findings, remediation, exceptions"]
    G --> D
    F -- "Yes in scope" --> H["Record conclusion, residual risk, version"]
    H --> I["Monitor next cycle/trigger"]
    I --> A
```

### SDLC Integration

| Stage | Mapping Updates Needed | Evidence Collectible |
|---|---|---|
| **Design** | Risk→requirement→control, trust boundaries, applicability | Threat models, architecture reviews, decision records |
| **PR / Coding** | Control→implementation and negative tests | PR/reviews, test cases, code diffs |
| **CI / Build** | Commit/build-linked evidence, policy and dependency checks | CI reports, scan results, artifact provenance |
| **Pre-release** | Evaluate coverage, findings, exceptions, and release scope | Integration tests, approvals, risk decisions |
| **Production** | Operational evidence, changes, telemetry, access reviews | IAM/monitoring/log records and sample checks |
| **Incident / audit follow-up** | Reassess risks/controls, remediations, and mapping conclusions | Incident reports, root causes, retest evidence |

### Critical Triggers

1. Adding an API, worker, queue, storage, or data-export flow.
2. Modifying `tenantId`, roles, identity provider, trust anchors, or IAM policies.
3. Adding vendors that alter inherited/shared controls.
4. Updating security requirements, internal standards, or external source versions.
5. New findings, incidents, or evidence showing control degradation.
6. Changing releases, environments, owners, or audit scope.
7. Disabled tests, pipeline edits, or untrusted evidence sources.

Not every build needs a full from-scratch audit. Use **mapping-based impact analysis** to pinpoint which links and evidence must be refreshed according to risk.

## 17. Common Mapping Misconceptions

| Misconception | Why Wrong | Fix |
|---|---|---|
| "An `X` cell means the criterion passes." | Shows only a declared link | Add rationale, scope, procedures, evidence, and conclusions |
| "One control solves every requirement with a similar name." | Criteria differ in behavior and scope | Map per verifiable condition; record FULL/PARTIAL |
| "Framework A equals framework B." | Goals, wording, versions, and applicability differ | Crosswalk with semantic reviews and gap notes |
| "IdP authenticates, so the app needs no authorization." | Authentication does not replace resource-level permission checks | Separate inherited controls from application controls |
| "More mapping links mean stronger defense." | Links may point to the same non-independent control/test | Count by requirement/control and examine actual mechanics |
| "One `PASS` unit test supports every claim." | May test one function only without runtime coverage | Bind evidence to exact criterion, path, and release |
| "Deployed code equals operating effectiveness passing." | Lacks in-period operational evidence | Assess design/implementation/operating separately |
| "Approved exception means compliance PASS." | Risk acceptance does not turn unmet clauses into met | Record exceptions and findings/limitations clearly |
| "`NOT_APPLICABLE` can be picked to boost coverage." | Distorts scope and conclusions | Mandate justification and approval |
| "Old release evidence stays valid forever." | Systems, policies, identities, and data flows change | Record versions, expiry/reassessment triggers, and refresh |
| "Mapping once before audit is enough." | Mapping drifts as systems or standards evolve | Embed updates into PRs, releases, incidents, and reviews |
| "Reporting 100% coverage means 100% secure." | Coverage reflects only in-scope criteria and evidence | Report mapping/verified coverage and residual risk separately |

## 18. Quick Applied Exercise

A financial system has three transaction-creation paths: REST API, batch job, and service-to-service requests. Policy requires that **transaction creators cannot self-approve sensitive transactions**. Developers have unit tests for the REST API; batch jobs and service-to-service paths are unassessed. Governance mapped this requirement to "Workflow Approval Control" and marked `COVERED`.

Tasks:

1. Write a **risk scenario** and a **requirement with acceptance criteria**.
2. Split out **control implementations** needed across all three creation/approval paths.
3. Propose at least three **negative tests**: self-approval, role/tenant mismatch, and bypass via batch/service.
4. Choose **evidence** types proving design, implementation, and periodic operating effectiveness.
5. Determine current **coverage/assessment status** for the requirement and log findings/gaps if needed.
6. Explain why a `PASS` REST unit test **cannot conclude all transaction paths are controlled**.

**Check hints:** risk is one subject creating and approving a transaction by abusing batch/service paths. Requirement applies to **every path capable of approving**. Control mapping must list PEPs at REST, batch, and service-to-service; approval identity/roles come from trusted sources; negative tests check **no unauthorized transaction is approved**. With only REST tests, status should be `PARTIAL` or `INCONCLUSIVE` depending on status definitions—not `VERIFIED` system-wide.

## 19. Control Mapping Creation and Review Checklist

- [ ] **Clear scope:** system, assets, environments, data flows, release, and assessment period defined.
- [ ] **Clear standard sources:** only confirmed versions and applicable clauses used; rationale exists for `NOT_APPLICABLE`.
- [ ] **Clear risks/requirements:** every scenario and clause has IDs, owners, and verifiable criteria.
- [ ] **Fit controls:** explains why each control lowers risk / meets requirements; separates DIRECT and SUPPORTING.
- [ ] **Bidirectional mapping:** from requirements to controls/evidence and from evidence back to claims.
- [ ] **Accurate many-to-many:** never assumes one test/control covers all related criteria.
- [ ] **Complete implementations:** all in-scope APIs, workers, queues, admin paths, storage, and inherited controls reviewed.
- [ ] **Clear owners:** control, implementation, assessment, and risk decisions remain unblurred.
- [ ] **Valid evidence:** test types, sources, builds/configs, environments, timestamps, and limits retained.
- [ ] **Separated assessments:** design, implementation, and operating effectiveness never inferred interchangeably.
- [ ] **Meaningful statuses:** FULL/PARTIAL/GAP/UNKNOWN and VERIFIED/FAILED/INCONCLUSIVE/STALE defined separately.
- [ ] **Transparent metrics:** denominators, formulas, `NOT_APPLICABLE`, duplicate evidence, and high-risk items handled clearly.
- [ ] **Unmasked findings/exceptions:** gaps have owners, risk treatments, deadlines, and re-verifications.
- [ ] **Review on change:** code, IAM, data, services, standards, incidents, or owner changes trigger updates.
- [ ] **Bounded claims:** conclusions cover only assets, timeframes, and paths backed by fit evidence.

**Remember:** **Control mapping** is not an exercise in matching control names to a checklist. It is an **auditable map** connecting **risk → requirement → security controls → implementation → testing/auditing → evidence → finding → remediation → reassessment**. Good mapping reveals **why controls exist, where they protect, what was verified, what remains missing, and who is accountable**. As a result, security assurance becomes an evidence-driven, continuously improving process rather than a set of "compliant" checkboxes.
