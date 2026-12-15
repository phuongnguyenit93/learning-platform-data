# Vulnerabilities in Risk Management and Security Assurance

A scanner reports that a library in a Java system has a critical vulnerability. At the same time, a tester discovers that an API returns customer data without checking record-level permissions, even though the scanner raised no alert for this API. Which issue should the engineering team fix first? And after fixing it, **what evidence is sufficient to conclude that risk has been reduced**?

To answer these questions, we need to understand **vulnerability** accurately and place vulnerability management within the context of **risk, security objectives, security controls, and security assurance**.

In the `SECURITY_SECURITY_ASSURANCE` module, the goal is to establish an **evidence-based assessment** showing that a system meets its security objectives: from risk analysis and requirement definition, through control design and testing/auditing, to finding remediation and continuous reassessment. Therefore, a vulnerability is a starting point for investigation and decision-making; a single alert does not prove the system has been compromised, nor does a "clean" scan prove absolute security.

> **Key point:** A vulnerability is a weakness that can be exploited to adversely affect security. **Risk** further depends on exploitation context, likelihood, assets, and impact. **Assurance** requires evidence for both vulnerability claims and the effectiveness of risk-reduction actions.

## 1. What Is a Vulnerability?

A **vulnerability** is a weakness in design, implementation, configuration, process, or operations that can be exploited by a threat actor, under certain conditions, to degrade security objectives such as confidentiality, integrity, availability, or authenticity.

A vulnerability can stem from:

- **Source code or business logic:** missing authorization checks, SQL injection, improper session handling, flawed transaction limit validation.
- **Software dependencies:** libraries, runtimes, web servers, or container images containing components with known flaws.
- **Configuration:** publicly exposed admin ports, overly broad IAM permissions, disabled certificate validation, storage lacking access controls.
- **Architecture and integrations:** broken trust boundaries, internal APIs callable from untrusted sources, webhook receivers lacking source verification.
- **Processes and operations:** missing access approvals, using leaked secrets, slow key rotation, unprotected backups or untested recovery capabilities.

Not every bug is a security vulnerability. A UI alignment defect is normally a product quality issue; a bug allowing one user to read another's data is a vulnerability because it can break confidentiality. Conversely, severe vulnerabilities can arise from **program behavior that completely follows functional specifications**, if those specifications omitted security requirements.

### Brief Example

An API `GET /api/orders/{orderId}` checks only whether the user is logged in, then loads the order by `orderId`. User A can supply the ID of an order belonging to B and receive B's data. This is a **Broken Object Level Authorization (BOLA)** vulnerability: the weakness lies in **resource-level authorization logic**, not necessarily in cryptography or in a library with a CVE.

If the endpoint exists only in an isolated test environment, real likelihood and impact differ from an Internet-facing production endpoint holding payment data. **The same type of weakness can produce different risk levels** when assets and reachability differ.

## 2. Distinguishing Weakness, Vulnerability, Threat, Exploit, Exposure, and Risk

These terms relate closely yet answer different questions.

| Term | Meaning | Example |
|---|---|---|
| **Weakness** | Flaw or adverse characteristic in design/implementation/process that can lead to a vulnerability | API lacks order owner validation |
| **Vulnerability** | Weakness that can be leveraged under specific conditions to violate security objectives | User A can read B's order via API |
| **Threat** | Actor or event with potential to cause harm | Malicious account attempting to obtain other customers' data |
| **Exploit** | Action, technique, or tool taking advantage of a vulnerability | Sending requests to retrieve unauthorized resources |
| **Exposure** | Degree to which an asset or attack surface is reachable | API publicly accessible over the Internet |
| **Impact** | Damage if the scenario occurs | Data disclosure, transaction alteration, service disruption |
| **Likelihood** | Plausibility of the risk scenario materializing in a defined context | Depends on required access, exploit conditions, adversary interest, and existing controls |
| **Risk** | Possibility of an event adversely affecting objectives, considering both likelihood and consequences | Customer data disclosure risk due to BOLA |
| **Finding** | Observation recorded during scans, tests, audits, or investigations; requires verification and triage | Scanner flags a library version with an associated CVE |

The reasoning chain can be represented as:

```mermaid
flowchart LR
    A["Assets & security objectives"] --> R["Risk scenario"]
    T["Threat actor / threat event"] --> R
    V["Weakness / vulnerability"] --> R
    X["Exposure & exploit conditions"] --> R
    C["Existing security controls"] --> R
    R --> I["Likelihood + Impact"]
    I --> P["Remediation priority and residual risk"]
    P --> E["Evidence evaluation and re-verification"]
```

**A finding is not necessarily a verified vulnerability.** A scanner might report a package not actually included in the running artifact or misidentify a version. Conversely, business logic flaws may lack CVEs or go undetected by scanners. Assessment teams must verify reality, scope, and relevance before making decisions.

**A vulnerability is also not synonymous with an incident.** Having a flaw does not guarantee it has been exploited; an active incident may require emergency handling outside standard vulnerability management workflows.

## 3. Vulnerability Identification and Scoring: CVE, CWE, CVSS, EPSS

Several naming and scoring systems help teams speak a common language, though they serve different purposes.

| Concept | Used For | Should Not Be Interpreted As |
|---|---|---|
| **CVE** (Common Vulnerabilities and Exposures) | Public identifier for a documented vulnerability | Every vulnerability has a CVE; having a CVE means a specific system is definitely affected |
| **CWE** (Common Weakness Enumeration) | Categorizing common weakness types in design and code | Identifier for a specific incident or package version |
| **CVSS** (Common Vulnerability Scoring System) | Method representing technical severity based on vulnerability traits and, depending on model, related conditions | Enterprise risk percentage or automatic priority order |
| **EPSS** (Exploit Prediction Scoring System) | Indicator predicting likelihood a CVE will be exploited in the wild within the model's prediction window | Probability one's own system will be breached, impact level, or proof of exploitation |
| **In-the-wild exploitation intel** | Signal that a vulnerability has been actively exploited or targeted | Proof that every system with the same CVE has been compromised |

A **CWE** describes a *class of weakness* (such as improper authorization); a **CVE** identifies *a published vulnerability*. Business authorization bugs in proprietary code may require urgent fixes despite having no CVE.

When using **CVSS**, record the *scoring system version*, vectors/assumptions, and score source; technical scores alone do not fully reflect asset criticality, Internet exposure, compensating controls, and business impact. For instance, a high-scoring library absent from production artifacts differs from a sensitive API exploitable with a standard account.

For **EPSS** or observed exploitation signals, understand the indicator's purpose, update date, and limitations. Never use an EPSS percentage to directly infer financial loss, impact level, or the probability that "our organization specifically will be attacked."

## 4. Categorizing Vulnerabilities by Security Objective

Categorization helps select controls, test cases, and evidence-collection techniques.

| Vulnerability Category | Potential Impact | Example Controls to Evaluate |
|---|---|---|
| **Authentication / session** | Identity spoofing, session hijacking | Verify token issuer/audience, appropriate MFA, session management |
| **Authorization / multi-tenancy** | Reading or modifying data outside granted scope | Object-level permission checks, deny-by-default policies, cross-tenant testing |
| **Injection / input handling** | Unauthorized query/command execution, data tampering | Parameterized queries, validation, least-privilege process permissions |
| **Secrets / cryptography** | Token exposure, data decryption, source spoofing | Secret manager, key lifecycle and rotation, verified TLS |
| **Dependency / supply chain** | Exploiting weaknesses in third-party components or artifacts | Inventory/SBOM, SCA, dependency updates, build provenance |
| **Configuration / cloud / IAM** | Unauthorized access or expanded attack surface | Least privilege, policy-as-code, actual exposure checks |
| **Availability / resource exhaustion** | Service disruption or degradation | Rate limits, quotas, timeouts, circuit breakers, load and resilience testing |
| **Logging / monitoring** | Inability to detect or investigate malicious behavior | Audit logging, alerting, retention, log access controls, and drills |
| **Business logic** | Bypassing limits, manipulating payment/approval workflows | State and business-rule validation, atomic transactions, idempotency |

A single vulnerability can affect multiple objectives. For example, administrative takeover can cause data exposure (**confidentiality**), data alteration (**integrity**), and resource deletion causing downtime (**availability**). In assurance, map each finding to the specific objectives actually affected.

## 5. Vulnerability Management Lifecycle: From Detection to Verification

Vulnerability management is a continuous loop. It differs from running a one-off scanner or handing a bug list to developers without tracking remediation.

```mermaid
flowchart TD
    A["Inventory assets & define scope"] --> B["Detection: scans, tests, reviews, reports"]
    B --> C["Verify and deduplicate / filter false positives"]
    C --> D["Assess exposure, exploitability, impact, controls"]
    D --> E["Prioritize and assign owner / SLA"]
    E --> F{"Treatment option?"}
    F -- "Mitigate / fix" --> G["Patch, config change, logic fix, compensating control"]
    F -- "Avoid / transfer / accept per authority" --> H["Record decision, residual risk, review deadline"]
    G --> I["Re-test on target version and environment"]
    I --> J{"Evidence meets criteria?"}
    J -- "No" --> E
    J -- "Yes" --> K["Update finding, risk register, assurance case"]
    H --> K
    K --> L["Monitoring, changes, new detections"]
    L --> A
```

### Step 1 — Maintain an Accurate Inventory

To conclude "no affected packages remain," you must first know **which components are actually running in which environments**. Baseline data should include:

- Asset name, owner, business function, and data sensitivity level.
- Environment (development, staging, production), Internet reachability, and trust boundaries.
- Applications, services, runtimes, images, direct/transitive dependencies, and deployed versions.
- Service account identities and privileges, network configs, and critical dependencies.
- Build, commit, release timestamp, and links to related systems.

An **SBOM** (Software Bill of Materials) helps track software components, but does not automatically indicate whether dependencies are exploitable. Inventories must update upon releases, image changes, or configuration shifts; otherwise, scanning and prioritization will miss assets.

### Step 2 — Detect from Multiple Sources

| Source | Strengths | Limitations to Note |
|---|---|---|
| **SAST** | Identifies risky code patterns without running the application | Produces false positives; struggles with full business logic and runtime configs |
| **SCA / dependency scan** | Detects components and versions tied to known advisories | Must verify whether dependency is in final artifact, reachable, and patchable |
| **DAST / API testing** | Observes live running application behavior | Depends on endpoint scope, permissions, test data, and configuration |
| **Secret scanning** | Finds credentials or secrets committed into code, logs, or artifacts | Does not automatically prove whether a secret was used or revoked |
| **Cloud / container / IaC scanning** | Detects vulnerable images, misconfigurations, overly broad IAM | Results must be reconciled with live environments and usage policies |
| **Threat modeling / architecture review** | Uncovers risks from data flows, trust boundaries, design | Depends on model completeness and reviewer expertise |
| **Penetration testing** | Evaluates exploitability within authorized scope and time | "Nothing found" does not mean the entire system is vulnerability-free |
| **Audits, bug reports, incidents, disclosures** | Adds operational, logic, and edge-case evidence missed by tools | Requires accuracy and impact verification before rating |

Useful detection sources are traceable: raw output, timestamp, tool/rule version, scan scope, parameters, and environment. Scanning is merely the **signal-collection step**; triage and evidence analysis determine which real vulnerabilities require action.

### Step 3 — Triage and Verification

The vulnerability management team should verify:

1. **Right target?** Does the reported component/endpoint/host exist on the system under review?
2. **Right version and configuration?** Does the advisory apply to the current version, usage mode, and platform?
3. **Reachable?** What privileges, network paths, or inputs do exploit conditions require?
4. **Do existing controls reduce risk?** Are authentication, network segmentation, validation, or feature toggles actually operating with evidence?
5. **Which objectives are impacted?** Data, funds, administrative control, reputation, availability?
6. **Is it exploited or showing signs of exploitation?** If so, route through the appropriate incident response process.
7. **Duplicate or tool discrepancy?** Merge records sharing the same root cause; document reasons for false positives or non-applicability with evidence.

Distinguish between **false positive** (tool flagged an issue that verification showed does not exist per criteria), **not applicable** (conditions/versions do not apply), **accepted risk** (flaw exists but risk is accepted under proper authority), and **remediated** (flaw fixed, subject to verification). These are fundamentally distinct states.

## 6. Risk Assessment: Why Severity Does Not Equal Priority

A vulnerability can have **high severity** yet **lower organizational risk** if exploit conditions are unreachable in the active configuration; conversely, a logic bug without a CVE can warrant immediate remediation if it exposes data on a production API.

Prioritization should combine:

| Factor | Evaluation Question | Relevant Evidence |
|---|---|---|
| **Technical severity** | If successfully exploited, how badly could security be broken? | Advisories, technical descriptions, CVSS vector if available |
| **Exploitability and exploit signals** | Is there a practical exploit path, known exploit behavior, or public tooling? | Controlled testing, threat intelligence, log indicators |
| **Exposure / reachability** | Can the weakness be reached via the Internet, low-privilege accounts, or only protected zones? | Network diagrams, IAM, reachability analysis, call paths |
| **Asset criticality** | If this asset is impacted, what is the business loss? | Data classification, BIA, service criticality |
| **Existing controls** | Which defense layers are active, reliable, and what are their limits? | Configs, tests, logs, control assessments |
| **Blast radius / spread** | How many services, tenants, environments, or customers are affected? | Asset inventory, SBOM, deployment records |
| **Fixability and change risk** | Is a patch or compensating control available? Could fixing cause downtime? | Patch/test/rollback plans, change assessment |
| **Residual risk** | After planned actions, what gaps remain unresolved? | Retests, impact evaluation, authorized risk acceptance |

A qualitative expression aiding communication:

```text
Scenario risk =
  considering the likelihood of the event occurring in system context
  alongside the impact if the event occurs
  and the actual effectiveness of existing controls
```

This expresses assessment logic, **not a standard quantitative formula**. If an organization uses a risk scoring matrix or monetary model, it must publish the methodology, scales, assumptions, and decision authorities.

### Example: Prioritizing Three Findings

The ratings below are **illustrative only**, not actual assessment results.

| Finding | Technical Severity | Context | Suggested Priority |
|---|---|---|---|
| **F-01: API BOLA** | No CVSS/CVE | Internet-facing production API; standard accounts can retrieve other accounts' order data | **High/urgent** due to direct abuse potential and data impact |
| **F-02: CVE in secondary library** | Rated high by advisory | Component absent from running production artifact; exists only in test build config | **Verify scope**, do not automatically rank highest for production |
| **F-03: Secret in repository** | Not always CVSS-scored | Active secret with write permissions to production infrastructure | **High/urgent**: revoke/rotate secret and investigate impact scope |

Rankings must be updated as new evidence emerges. If F-02 turns out to be packaged and reachable in production, priority shifts immediately. If F-03 is an expired dummy secret, handling also changes.

**Do not use descending CVSS order as the sole work queue.** Ground vulnerabilities in the system's specific security objectives and risks.

## 7. Practical Scenario: BOLA in a Java/Spring Boot Application

Consider an order management service. The business requirement is that users can view orders belonging to their own account; the security requirement is that **users cannot read orders belonging to other accounts, even if they guess or know the ID**.

### 7.1. Analyzing the Finding

An assessment confirms the service queries by `orderId` without binding the owner. This security finding can be structured as:

| Field | Illustrative Value |
|---|---|
| **Asset** | `order-service` of the sales platform |
| **Threat** | Authenticated user lacking permission on another user's order |
| **Vulnerability** | Data query by ID missing owner constraint |
| **Security objective** | Confidentiality and resource-level authorization |
| **Risk scenario** | User A can receive order B's data |
| **Requirement** | `REQ-ORD-01`: every order read request returns data strictly within authorized scope |
| **Control** | Verify authenticated principal; enforce owner query/constraint at service and data layers |
| **Acceptance criteria** | Valid owner allowed; cross-owner/anonymous denied; no leaks via secondary endpoints |
| **Required evidence** | Permission-based tests, code review, deployment records, regression tests, and finding status |

### 7.2. Enforcing Resource-Level Authorization

Below is a service-layer Java pattern demonstrating **binding data queries to the owner**. The repository may be implemented with Spring Data or another data access mechanism, provided the actual query enforces the owner condition. This sample illustrates a BOLA control in an order-read flow; `authenticatedUserId` must originate from a trusted authentication mechanism—never trust a client-supplied username or owner ID.

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findByIdAndOwnerId(Long id, String ownerId);
}

record Order(Long id, String ownerId, String description) {}

final class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    Order getOwnOrder(Long orderId, String authenticatedUserId) {
        if (orderId == null || authenticatedUserId == null
                || authenticatedUserId.isBlank()) {
            throw new SecurityException("Access denied");
        }

        return orders.findByIdAndOwnerId(orderId, authenticatedUserId)
                .orElseThrow(() -> new SecurityException("Access denied"));
    }
}
```

In a real application, map `authenticatedUserId` from a verified security context, add tenant checks where required, define `403` vs `404` responses aligned with API contracts, and ensure **all read/export/cache/queue paths** enforce equivalent requirements. Filtering by owner in one method does not prove all other APIs are secure.

An example JUnit 5/Mockito unit test verifying the service **queries the repository using the current user**, partially catching missing owner constraints:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    @Test
    void returnsOnlyOrderOwnedByCurrentUser() {
        OrderRepository repo = mock(OrderRepository.class);
        when(repo.findByIdAndOwnerId(42L, "user-A"))
                .thenReturn(Optional.of(new Order(42L, "user-A", "Item")));

        Order result = new OrderService(repo).getOwnOrder(42L, "user-A");

        assertEquals("user-A", result.ownerId());
        verify(repo).findByIdAndOwnerId(42L, "user-A");
    }

    @Test
    void deniesOrderOwnedByAnotherUser() {
        OrderRepository repo = mock(OrderRepository.class);
        when(repo.findByIdAndOwnerId(42L, "user-A"))
                .thenReturn(Optional.empty());

        assertThrows(SecurityException.class,
                () -> new OrderService(repo).getOwnOrder(42L, "user-A"));
    }
}
```

**Scope of the example:** these snippets illustrate policy and unit-level testing only. You still need **integration tests with a real database, HTTP security context, and real permission data**, cross-tenant checks, secondary endpoint reviews, and side-effect checks. Mocked unit tests do not prove real queries or row-level security are properly enforced in production.

### 7.3. From Fix to Assurance Verification

A complete evidence chain for a finding may include:

1. **Original finding:** description of scenario, scope, impact, and safe reproduction steps in an authorized environment.
2. **Security requirement:** defining `REQ-ORD-01`, owner/cross-owner/anonymous criteria, and endpoint scope.
3. **Code change:** PR adding owner constraints, trust-flow review, inspection of related endpoints.
4. **Automated tests:** unit and integration tests for allowed/denied cases, regression test for the fix.
5. **Build/deployment evidence:** commit, build ID, artifact, environment, timestamp, and configuration matching the tested build.
6. **Retest:** assessor or authorized team verifies the original flaw is no longer reproducible within scope.
7. **Residual risk:** if a report export API remains untested, restrict conclusions strictly to verified endpoints.

A finding **must not be considered remediated solely because a PR was merged**. Conclusions must tie to the deployed version and passed test criteria.

## 8. Vulnerability Records and Evidence Matrix

To maintain traceability, every vulnerability should have a unique ID linking to assets, risks, requirements, controls, accountable owners, and evidence.

A sample record usable in a ticketing or risk/vulnerability management system:

```yaml
finding_id: "VULN-ORD-004"
title: "Missing object-level authorization on order read"
source: "Authorized security assessment"
asset: "order-service"
environment: "production"
first_observed_at: "<ISO-8601-datetime>"
affected_revision: "<git-commit-or-release-id>"
risk_id: "RISK-ORD-01"
requirement_id: "REQ-ORD-01"
control_id: "CTRL-ORD-AUTHZ"
evidence:
  original_finding: "<restricted-finding-reference>"
  review: "<pull-request-review-reference>"
  test_result: "<ci-integration-test-reference>"
  deployment: "<release-record-reference>"
likelihood: "<assessed-with-methodology>"
impact: "<assessed-with-business-owner>"
priority: "<priority-per-policy>"
status: "RETEST_PENDING"
owner: "<responsible-team>"
planned_action: "Enforce ownership checks on all affected reads"
verification_criteria:
  - "Owner allowed; cross-owner and anonymous denied"
  - "No unauthorized data returned or side effect"
  - "Fix verified on the affected deployed revision"
residual_risk: "<remaining-risks-and-coverage-gaps>"
reassessment_trigger: "New endpoint, auth policy or tenant mapping change"
```

**Note:** the YAML above is a **structural template**, not real evidence. Do not record secrets, live tokens, raw customer data, or sensitive payloads in widely accessible records. Evidence links require appropriate access controls and retention policies.

### Claim – Argument – Evidence Matrix

| Assurance Component | Example for BOLA Vulnerability |
|---|---|
| **Claim** | Within tested APIs, users cannot read orders belonging to other accounts |
| **Argument** | Identity comes from a trusted source; data queries enforce owner binding; all relevant read paths enforce policy |
| **Control** | Object-level authorization at service and data layers, fail closed |
| **Evidence** | Negative/positive tests, code review, build records, configuration checks, retest in target environment |
| **Assumptions** | Principal verified accurately, owner/tenant mappings accurate, deployment config unbypassed |
| **Limitations** | Asserted only within tested release, endpoints, and scenarios |

Valuable evidence must be **relevant, sufficiently scoped, traceable in provenance, valid in time, repeatable, and data-protected**. A scanner reporting `resolved` can serve as a signal, yet must be reconciled with deployed builds, dependency state, and actual runtime behavior.

## 9. Vulnerability Treatment Options

Not every vulnerability is handled identically. Selection depends on **actual risk level, implementation feasibility, and decision authority**.

| Treatment Option | When Applicable | What Must Be Proven |
|---|---|---|
| **Remediation / fix** | Logic can be fixed, dependency upgraded, config changed, or secret revoked | Root cause addressed; retest passed; change properly deployed |
| **Mitigation / compensating control** | Root fix not immediately possible, but reachability/impact can be reduced | Compensating measure truly works, with clear scope limits and timeframe |
| **Avoidance** | Risky feature/asset or flow can be retired or disabled | Exploit path no longer available, no equivalent new path created |
| **Transfer / share** | Suitable contractual, insurance, or shared-responsibility mechanism exists | Responsibilities defined; remaining risk continues to be managed |
| **Acceptance** | Authorized risk owner accepts within policy limits | Rationale, impact, existing controls, expiration, and review triggers |

**Mitigation does not necessarily remove the vulnerability.** For example, blocking Internet access via network policy reduces exposure while the code bug remains. Records must distinguish **whether the vulnerability persists** and **how risk has changed**.

If a patch carries high disruption risk, create a test/rollback plan; deployment difficulty must not excuse indefinite risk acceptance. When fixing via dependency upgrades, verify **actual dependencies inside the final image/build**, run functional regressions, and confirm production runs the exact tested artifact.

### When No Patch Exists or Zero-Day Is Suspected

When evidence indicates a new vulnerability or active exploitability without an available patch:

- Immediately identify affected scope and entry points; verify existing preventive/limiting controls.
- Apply mitigations aligned with trusted guidance and architecture, such as restricting access paths, disabling risky features, or heightening monitoring.
- Escalate investigation/response priority if exploitation indicators or actual impact appear.
- Track vendor advisories and patches; prepare testing, rollout, and rollback.
- Record time-bound exceptions or risk acceptance and reassess when new evidence emerges.

**Do not equate "no patch available" with "acceptable risk."** Decisions still require authority and commensurate safeguards.

## 10. Verifying the Fix: What Checks Close a Finding?

A ticket marked `FIXED` indicates developers took action; it **does not prove the vulnerability disappeared from production**.

| Verification Layer | Question to Answer | Evidence |
|---|---|---|
| **Root cause** | Did the change fix the underlying cause or merely mask a symptom? | PR/diff, design review, root-cause analysis |
| **Behavioral retest** | Are previously failing cases now prevented? | Negative tests, regression tests, documented manual test results |
| **Coverage** | Do other paths share the same flaw? | Endpoint inventory, test matrix, code review of related flows |
| **Artifact** | Does the build contain the fix? | Commit SHA, dependency lockfile/SBOM, image digest |
| **Deployment** | Is the affected environment running the fixed version? | Deployment events, runtime inventory, release records |
| **Operational evidence** | Do controls keep operating and are anomalies detected? | Logs, monitoring, access reviews, or drills as needed |
| **Residual risk** | Are testing limits or compensating controls still requiring tracking? | Risk records, exceptions, approver, and review deadline |

Example of a clear status progression:

```text
NEW -> TRIAGED -> CONFIRMED -> FIX_IN_PROGRESS
    -> FIX_DEPLOYED -> RETEST_PENDING -> VERIFIED_CLOSED
                                      -> REOPENED (if failed)

Other branches:
FALSE_POSITIVE / NOT_APPLICABLE: requires rationale and evidence
RISK_ACCEPTED: requires authorized approver, expiration, and review triggers
MITIGATED: vulnerability may persist; continue managing risk
```

Never mark risk acceptance as `VERIFIED_CLOSED` when technical criteria remain unmet. When retesting cannot run or evidence is missing, the appropriate conclusion is `INCONCLUSIVE`/unverified, explicitly stating what is missing.

### Example Scoped Conclusion

> Within the scope of order-read APIs in the evaluated `release-X`, owner-based authorization tests and BOLA fix verification passed; deployed artifacts were reconciled against the tested commit. New data export flows were outside retest scope, so conclusions cannot yet be extended to those flows.

Such a conclusion is far more trustworthy than "all vulnerabilities resolved," because it communicates **what has been proven and what has not**.

## 11. Who Does What in Vulnerability Management?

| Role | Primary Responsibilities |
|---|---|
| **Developer / Tech Lead** | Verifies code/logic, assesses app impact, fixes bugs, writes tests, provides build/retest evidence |
| **AppSec / Security Assurance** | Sets requirements/criteria, supports triage, threat modeling, control reviews, evaluates evidence strength |
| **Platform / Operations** | Updates runtimes/images/configs, manages IAM/network/secrets, deploys, monitors, provides environment evidence |
| **Asset Owner / Product Owner** | Clarifies business impact, determines priorities jointly under authority |
| **Risk Owner / Approver** | Approves treatment plans and accepts residual risk within policy limits |
| **Auditor / Independent Assessor** | Inspects evidence completeness/adequacy, identifies limits, records findings, and evaluates remediation as tasked |
| **Incident Response / SOC** | Handles exploitation signals, contains, investigates, and mitigates active incidents |

If customers or researchers report flaws via disclosure channels, the organization needs processes for **intake, response, verification, coordinated remediation, and policy-aligned disclosure**. Avoid publishing sensitive details before completing impact assessment and remediation planning.

**Developers are not authorized to unilaterally alter organizational risk acceptance.** Likewise, auditors should not operate the very controls they evaluate unless organizational models establish corresponding independent safeguards.

## 12. Continuous Assurance in Development and Operations

Vulnerability management works best when embedded into the SDLC and operations, because new flaws can emerge after every dependency update, config change, or threat-model shift.

| Stage | Activities | Evidence to Maintain |
|---|---|---|
| **Design** | Threat models, abuse-case analysis, security requirements, pass criteria | Diagrams, risk register, requirement IDs |
| **Coding / PR** | Risk-based code review, SAST, secret scanning, negative test cases | PRs, commit-linked reports, test cases |
| **Build / CI** | SCA, dependency inventory, artifact checks, policy gates | SBOM/lockfiles where applicable, build IDs, scan reports |
| **Pre-release** | Finding triage, config checks, release gate decisions, authorized exceptions | Release checklists, finding states, approvals |
| **Production** | Periodic scans and assessments, exploit monitoring, updating emerging risks | Runtime inventory, logs, tickets, incident records |
| **Post-fix / change** | Retests, regressions, deployment verification, updating assurance cases | Fix evidence, retest results, risk register |

### Metrics to Track

Useful management metrics:

- **Time to triage:** time from detection to verification and owner assignment.
- **Time to verified remediation:** from vulnerability confirmation to verified fix evidence in the target environment.
- **Overdue findings by risk level:** measures backlog handling against policy.
- **Percentage of production assets with valid inventory:** measures manageable and scannable coverage.
- **Percentage of findings with evidence and clear owners:** measures traceability.
- **Percentage of overdue unreviewed exceptions:** surfaces forgotten lingering risks.
- **Vulnerability recurrence rate after fixes:** suggests missing root-cause analysis or regression tests.

Example coverage calculation:

```text
Verified remediation rate for high-risk findings (%) =
  High-risk findings reaching VERIFIED_CLOSED in period per criteria
  -------------------------------------------------------------------- x 100
  Total high-risk findings brought into assessment during the period
```

Explicitly publish **how the denominator is defined**, the measurement period, and the definition of `VERIFIED_CLOSED`. Avoid using this ratio as a measure of "how secure the system is in percentage terms"; if many assets go unscanned, a high figure can mislead.

A mature program uses finding data to **improve requirements and controls**. For instance, recurring BOLA bugs signal a need to standardize authorization policies, add negative tests, and review trust boundaries rather than patching individual endpoints one by one.

## 13. Common Misconceptions

| Misconception | Proper Understanding |
|---|---|
| "The scanner reported no errors, so the system has no vulnerabilities." | Scanners cover only configured flaw types, versions, and scopes; logic bugs can be missed |
| "Having a CVE means my system is definitely exploitable." | Must verify affected component, version, usage, exposure, and controls |
| "High CVSS always gets top priority." | Priority also depends on asset value, exploit path, impact, exploit signals, and environment |
| "Patch merged means the vulnerability is gone." | Must verify deployment, retest, and check related processing paths |
| "Having a WAF fixes the code flaw." | A WAF may reduce risk within rule scope, without necessarily removing the root cause |
| "Every vulnerability needs a CVE." | Many internal logic flaws, misconfigurations, and missing access controls have no CVE |
| "No incidents means the vulnerability is low risk." | Unobserved exploitation does not prove unexploitability or lack of impact |
| "False positives just get deleted in the tool." | Must record verification rationale, evidence, and reassessment conditions if context changes |
| "Accepted risk means the finding is fixed." | Risk acceptance is a governance decision, not evidence a control passed |
| "Only the Security team is responsible." | Technical owners, asset/risk owners, AppSec, Operations, and auditors all have clear roles |

## 14. Practical Checklist for a New Finding

When receiving a vulnerability report, process it using this checklist:

1. **Identify:** detection source, date, asset, environment, version, and finding ID.
2. **Verify:** does the weakness genuinely exist; is there reproduction evidence within authorized scope; is it a duplicate alert?
3. **Scope:** affected access paths, dependencies, hosts/services, tenants, data, and operations.
4. **Map to security objectives:** how are confidentiality/integrity/availability/authenticity or other requirements threatened?
5. **Grounded risk assessment:** examine severity, exploitability, exposure, impact, and controls; update upon new info.
6. **Assign owner and treatment:** fix, mitigate, avoid, transfer, or accept under authority; set deadlines.
7. **Require evidence upfront:** test cases, PRs, CI, artifacts, configs, releases, and target environment.
8. **Re-verify:** test the original scenario and related paths, run regressions, confirm deployment.
9. **Record residual risk:** assumptions, testing limitations, exceptions, owner, and review triggers.
10. **Maintain the loop:** monitor, review dependencies, track config changes, and feed lessons back to prevent recurrence.

**Key takeaway:** A **vulnerability** is a weakness that can be exploited; **risk** asks about the likelihood and impact of that situation on a real system; **security assurance** is the process of reasoning and gathering evidence to evaluate how much controls have reduced risk. Only by connecting **detection → verification → risk assessment → treatment → retest → evidence → residual risk** does an organization have solid grounds to claim a vulnerability is reliably managed.
