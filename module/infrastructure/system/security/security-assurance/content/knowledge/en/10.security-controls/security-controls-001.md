# What Is a Control? Foundations of Security Controls in Security Assurance

A customer management system allows employees to export reports containing sensitive data. The development team added an "Export" button, the operations team enabled HTTPS, and Security required that "the system must be secure." One day, an employee account with overly broad permissions managed to export data belonging to another tenant. An incident investigation revealed that the system had login authentication, but **did not check permissions on the specific object**, did not restrict the export scope, and had no alerting when anomalous data downloads occurred.

This incident helps distinguish three things: the **security objective** is to prevent unauthorized parties from obtaining data; the **risk** is that a user or a compromised account could export data without authorization; and **security controls** are the concrete measures designed, implemented, and operated to prevent, detect, or limit the impact of that scenario.

In the `SECURITY_SECURITY_ASSURANCE` module, understanding "what a control is" does not stop at listing MFA, encryption, or firewalls. Learners need to know how to translate **risks, requirements, and security objectives** into **controls with owners, operating criteria, testing/audit methods, evidence, and remediation plans**. This is the foundation for a continuous security assurance program across development and operations.

> **Core takeaway:** A security control is a measure that modifies risk or supports achieving a security objective. **Having a control** does not mean the control is **properly designed**, **properly implemented**, **operating effectively**, or backed by **sufficient evidence** to conclude that risk has been reduced to an acceptable level.

## 1. Definition of a Security Control

A **security control** is a technical, administrative, physical, or combined measure selected and applied by an organization to **prevent, detect, mitigate, respond to, or support recovery from** situations that could affect security objectives.

A control can be:

- **A technical mechanism:** token verification, resource-level authorization checks, data encryption, IAM, rate limiting, log monitoring, or backups.
- **An administrative process:** access approval requirements, periodic access reviews, change management, dependency review, or separation of duties.
- **A physical measure:** server room access control, locked equipment cabinets, physical environmental monitoring, or storage media management.
- **A multi-layered combined measure:** for example, privileged access management comprising policy, strong authentication, an approval workflow, time-bound privilege granting, audit logging, and post-action review.

A control **does not have to be software**. A documented, consistently executed approval process with evidence can also be a control. Conversely, security software that is installed but not configured, not operated, or does not protect the right assets may **fail to provide the required level of assurance**.

### Comparison Examples

| Objective / Risk | Proposed Control | Expected Effect |
|---|---|---|
| Prevent employees from reading orders of another tenant | Object-level authorization and tenant isolation | Blocks unauthorized actions before returning data |
| Limit administrative account takeover | Strong authentication and the least privilege principle | Reduces the likelihood of unauthorized identity/privilege use |
| Detect anomalous data exports | Audit logging and context-aware alerting | Detects and supports investigation; does not automatically block every export |
| Limit damage from ransomware | Protected backups and restore drills | Increases recovery capability and reduces disruption time |
| Reduce vulnerabilities from dependencies | SCA, inventory, and vulnerability handling process | Identifies affected components and drives remediation |
| Prevent unapproved production changes | Branch protection, release approvals, CI/CD permission restrictions | Restricts paths for introducing unauthorized changes into production |

Note: **audit logging is primarily a detective and evidence-providing control**, and cannot replace authorization. Similarly, backups do not prevent data from being stolen; they support recovery from certain forms of loss or disruption.

## 2. Distinguishing Controls from Related Concepts

Teams often confuse the concepts of **risk, threat, vulnerability, requirement, policy, standard, control, and evidence**. Without separating them clearly, it is hard to know who needs to do what and what must be proven.

| Concept | Question to Answer | Customer Data Export Example |
|---|---|---|
| **Asset** | What needs to be protected? | Customer data within each tenant |
| **Security objective** | Which security properties must be preserved? | Data confidentiality and integrity |
| **Threat** | Who or what event could cause harm? | An abusive user or a compromised account |
| **Vulnerability** | What weakness could be exploited? | The export API does not check tenant permissions |
| **Risk** | What adverse event could occur and with what impact? | Unauthorized export of customer data |
| **Policy** | What principles and responsibilities does the organization establish? | Sensitive data may only be exported under approved permissions |
| **Standard / requirement** | What specific conditions must be met? | Every export command must verify tenant, role, and approval status |
| **Security control** | What measure enforces or supports meeting the requirement? | Pre-export policy check, approval workflow, monitoring |
| **Test / audit procedure** | How is it verified that the measure works? | Attempt exporting another tenant's data; reconcile approvals and logs |
| **Evidence** | What basis supports the conclusion? | Test results, code/config reviews, approval records, audit events |
| **Residual risk** | After the controls, what remains unresolved? | A compromised approved account or an unprotected legacy export flow |

**A policy is not an enforcing control.** The rule "every export command must be approved" only has operational meaning when there is a process or system that **actually verifies approval before exporting**.

**A test is not automatically a preventive control.** Integration tests verify that the policy check works; they do not by themselves block a production request if the service bypasses the check. Nevertheless, security testing integrated into the development workflow can be **a detective and quality-assurance control** at the SDLC level. Its role must be defined according to the assessment objective.

**A tool does not equal a complete control.** "Having a SIEM" does not prove an effective detection control without appropriate log data, alerting rules, alert recipients, and a response process.

## 3. What Makes Up a Complete Security Control?

To be manageable and assessable, a control should be described by its components rather than merely by a technology name.

| Component | Question | Example |
|---|---|---|
| **Control ID / name** | Which control is this? | `CTRL-EXPORT-01: Check authorization before data export` |
| **Risk / objective** | Why is the control needed? | Prevent cross-tenant data reads; protect confidentiality |
| **Scope** | Which assets, processing paths, environments, and timeframe does it apply to? | Export API and workers in production |
| **Owner** | Who is accountable for operating and maintaining the control's effectiveness? | The export-service team |
| **Mechanism** | How does the control act on the risk? | Deny if principal/tenant/permission/approval is invalid |
| **Trigger / frequency** | When does the control run? | Before **every** export command |
| **Inputs / trust assumptions** | Where does decision data come from and is it trustworthy? | Principal from authentication context; approval from trusted workflow |
| **Expected behavior** | What must happen in valid and invalid cases? | Permit when authorized; deny when unauthorized and generate no file |
| **Failure mode** | When data is missing or a dependency fails, how does the system behave? | Fail closed for sensitive export commands |
| **Assessment method** | How are design and effectiveness verified? | Unit/integration tests, code review, config audit |
| **Evidence** | Where is evidence with source, release, and timestamp located? | CI report, release metadata, production logs |
| **Residual risk / limits** | What does the control not cover? | Compromised valid account, abused approval workflow |

This description can be treated as a **control specification** or **control record**. For a manual control, the `trigger` might be "each time access is granted" or "per review cycle"; for an automated control, it might be "every request," "every build," or "every deployment."

**Control boundaries must be defined.** If the gateway checks authentication for HTTP requests, the claim must not automatically extend to a queue consumer or batch job that bypasses the gateway. If a script only scans the default repository, it does not necessarily cover the binary deployed in production.

## 4. Classifying Controls by Function

A security control can be described by **when it acts on an event**.

### 4.1. Preventive

A **preventive control** aims to stop an unwanted action or reduce the likelihood that a damaging event occurs.

Examples: authorization checks before reading data, strong authentication, restricting IAM permissions, parameterized SQL, mechanisms that only accept approved artifacts, and protecting signing keys.

The verification criterion is typically: **unauthorized actions cannot be executed** under the defined conditions. A preventive control may still fail against scenarios outside its design scope.

### 4.2. Detective

A **detective control** aims to identify suspicious events, deviations, or the failure of another control.

Examples: alerts for anomalous privileged logins, audit logs, configuration reconciliation, secret scanning, detecting unapproved changes, and periodic access reviews.

Verification must check not only **whether logs/alerts exist**, but also: whether logs contain the required events, whether alerts reach the right recipients, whether responses happen on time, and whether excessive false positives cause alerts to be ignored.

### 4.3. Corrective / Recovery

A **corrective control** aims to resolve a deviation or limit impact after detection. A **recovery control** supports restoring functionality/data after an incident; many references group these two together, though the classification scheme used should be stated clearly.

Examples: revoking leaked tokens, isolating a service, rolling back a risky release, applying patches, restoring from tested backups.

One must not claim that backups **prevented ransomware**. They can support **recovery capability** in certain situations, but actual restoration capability and timing must be verified.

### 4.4. Deterrent, Compensating, and Directive

Other terms are sometimes used depending on context:

- **Deterrent:** reduces motivation for policy-violating behavior, such as banners warning that access is logged and consequences of violations. Effectiveness is hard to measure directly and does not replace technical controls.
- **Compensating:** an alternative measure that helps reduce risk when the primary control cannot yet be implemented. For example, temporary network restrictions plus enhanced monitoring for a service that cannot yet be patched. Compensating **does not make the vulnerability disappear on its own**.
- **Directive:** issuing requirements, guidelines, training, and procedures to encourage desired behavior. Verification must examine how well they are understood and followed, not merely whether documentation exists.

| Functional Type | Before the Event | At/Around Event Time | After Detection / Incident |
|---|---|---|---|
| **Preventive** | Reduces likelihood of unauthorized action succeeding | Can block right at the decision point | Does not guarantee handling all consequences |
| **Detective** | Can detect signs of preparation | Records/alerts on behavior | Supports investigation and triggers response |
| **Corrective / recovery** | Prepares procedures, backups, recovery mechanisms | Isolates or reduces impact | Fixes root cause, recovers, and re-verifies |

Having multiple layers of controls avoids relying on a single point, but the number of controls **does not equal the level of security** if they all depend on the same flawed assumption.

## 5. Classifying by Nature of Implementation

Another classification dimension is **how the control is implemented**, independent of the functional classification above.

| Nature | Examples | Required Assurance Information |
|---|---|---|
| **Administrative / organizational** | Policies, access approvals, separation of duties, training, risk management | Accountable owner, execution records, coverage, exceptions, and post-action review |
| **Technical / logical** | Authentication, authorization, encryption, network segmentation, logging, SAST | Effective configuration, code logic, version, negative tests, and operational evidence |
| **Physical / environmental** | Server room locks, entry access controls, hardware protection, environmental monitoring | Authorized access list, entry logs, periodic maintenance/inspections |

Because these two dimensions are **orthogonal**, a single control can carry multiple labels:

- **MFA**: technical and preventive.
- **Periodic access review**: administrative; typically detective, and corrective when excess permissions are found.
- **Automatic revocation of expired permissions**: technical, and preventive/corrective depending on the event to be prevented.
- **Backups and restore drills**: combines technical, administrative, and recovery.
- **Logged server room door access control**: physical and preventive, while also having a detective element.

There is also the distinction among **manual / automated / hybrid**. Automation reduces dependence on human execution but introduces risks around rules, input data, pipeline privileges, and configuration. Manual controls may fit complex decisions, but require an owner, timelines, evidence, and consistency checks.

## 6. How Controls Relate to Risk Treatment

Every control should have a **selection rationale tied to a risk scenario**; tools should not be chosen merely because they are popular.

```mermaid
flowchart TD
    A["Assets, security objectives"] --> B["Threat, vulnerability, risk scenario"]
    B --> C["Assess inherent risk level"]
    C --> D["Define security requirements"]
    D --> E["Select controls using defense-in-depth"]
    E --> F["Implement + operate controls"]
    F --> G["Design / implementation / operating tests"]
    G --> H["Evidence & assurance conclusion"]
    H --> I{"Residual risk & requirements met?"}
    I -- "No or insufficient evidence" --> J["Remediate, replace control, or treat risk"]
    J --> E
    I -- "Met within scope" --> K["Monitor + reassess on change"]
    K --> B
```

Questions for selecting a control:

1. **What is the specific risk scenario?** For example, abusing a valid account to export another tenant's data.
2. **Where does the control act?** Does it reduce likelihood, reduce impact, improve detection, or improve recovery?
3. **What coverage is needed?** APIs, workers, export files, storage, users, admins, and service accounts.
4. **What dependencies and assumptions exist?** Authenticated identity, accurate IAM, clock, trustworthy audit logs, and approval workflow.
5. **What are the costs and operational impacts?** Latency, availability, false positives, rollback capability, and maintenance.
6. **How is effectiveness proven?** Negative testing, configuration review, operational observation, or drills.
7. **Who is accountable for residual risk?** The control operator does not automatically hold authority to accept all remaining risk.

An assurance program may select controls from a control catalog, framework, or baseline adopted by the organization; however, **selecting a control from a catalog does not mean it automatically fits every system**. Selection must be based on actual risks, obligations, and architecture, with documented rationale for any tailoring.

### Inherent Risk and Residual Risk

- **Inherent risk** typically describes the risk of a scenario before considering the effectiveness of the controls under evaluation, according to the chosen methodology.
- **Residual risk** is the remaining risk after accounting for the actual effectiveness and limitations of controls.

Adding a control does not automatically reduce residual risk. If the policy engine can be bypassed via a queue, or MFA does not cover vendor privileged accounts, risk reduction must be evaluated according to **actual scope**.

One must also avoid multiplying assumed "50% risk reduction" rates across individual controls to produce a final number; controls can be **dependent, overlapping, or fail together** when a shared trust anchor is broken.

## 7. End-to-End Example: Controlling Customer Data Exports

Assume there is a `customer-export-service` system. A valid employee can submit a data export request, but only within their own tenant, when they hold the appropriate permission and a valid approval. The data is highly sensitive; export actions must be tracked.

### 7.1. Building the Scenario and Control Objectives

| Component | Illustrative Content |
|---|---|
| **Risk ID** | `RISK-EXP-01` |
| **Asset** | Customer data exported into files |
| **Threat scenario** | A user or workload abuses privileges to export another tenant's data |
| **Weakness** | Relying on client-supplied `tenantId` or skipping approval checks in the worker |
| **Security objective** | Confidentiality, accountability, and privilege limitation |
| **Security requirement** | `REQ-EXP-01`: every export command runs only when subject, tenant, role, and approval are valid |
| **Residual risk** | Valid account takeover, forged/improperly granted approval, or uncovered legacy flows |

### 7.2. Designing Controls in Layers

| Control | Primary Type | Specific Action Required | Suggested Evidence |
|---|---|---|---|
| `CTRL-EXP-01`: export authorization check | Preventive / technical | Verify principal, role, tenant, job, and approval from trusted sources **before** creating a file | Policy code, negative integration tests, request traces |
| `CTRL-EXP-02`: export approval | Preventive / administrative + technical | Authorized approver, separation of duties, and time-bound approval | Workflow config, approval records, access reviews |
| `CTRL-EXP-03`: export audit | Detective / technical | Log subject, tenant, job, outcome, timestamp; avoid logging raw PII/credentials | Audit events, completeness checks, and log protection |
| `CTRL-EXP-04`: anomalous export detection | Detective / technical + operations | Monitor volume/size, context, and frequency; send alerts and triage | Rule version, alert tests, tickets, drills |
| `CTRL-EXP-05`: export file protection | Preventive / technical | Scope by tenant/recipient, download expiry, storage IAM, retention | Config, download authorization tests, lifecycle records |
| `CTRL-EXP-06`: response and revocation | Corrective / organizational + technical | Invalidate links/files, revoke credentials, and investigate abuse | Runbook, incident records, actual revocation checks |

This set is an **illustrative baseline** for one scenario, not a mandatory control list for every product. For example, "every file link must expire after exactly 10 minutes" should only become a requirement when the organization selects that expiry based on actual risk and needs.

### 7.3. Control Interaction Diagram

```mermaid
flowchart LR
    U["Requester"] --> I["Identity verification"]
    I --> A["CTRL-EXP-01: Authorization"]
    W["CTRL-EXP-02: Approval workflow"] --> A
    A -- "DENY" --> D["Do not create export"]
    A -- "PERMIT" --> E["Create job / export data"]
    E --> S["CTRL-EXP-05: Storage + download access"]
    A -. "Decision" .-> L["CTRL-EXP-03: Audit events"]
    E -. "Event" .-> L
    L --> M["CTRL-EXP-04: Monitoring / alerts"]
    M --> R["CTRL-EXP-06: Response / revoke"]
```

In a real design, the asynchronous worker also needs to **check or re-verify the appropriate authorization context**. Allowing an API request initially does not guarantee that a delayed job is still authorized if the approval has expired or the data source has changed.

## 8. Java 17 Example: A Testable Preventive Control

The following example uses plain Java to express a **security decision prior to an export operation**. It illustrates the logic of `CTRL-EXP-01`, and does not by itself provide authentication or an approval workflow.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record Actor(String userId, String tenantId, Set<String> roles) {}

record ApprovedExport(
        String jobId,
        String tenantId,
        String requestedBy,
        String approvedBy,
        Instant validUntil
) {}

final class ExportPolicy {
    private ExportPolicy() {}

    static boolean permits(Actor actor, ApprovedExport job, Instant now) {
        if (actor == null || job == null || now == null) {
            return false;
        }
        if (actor.userId() == null || actor.userId().isBlank()
                || actor.tenantId() == null || actor.tenantId().isBlank()
                || actor.roles() == null) {
            return false;
        }
        if (job.jobId() == null || job.jobId().isBlank()
                || job.tenantId() == null || job.tenantId().isBlank()
                || job.requestedBy() == null || job.requestedBy().isBlank()
                || job.approvedBy() == null || job.approvedBy().isBlank()
                || job.validUntil() == null) {
            return false;
        }

        // The subject must hold a validly granted data export role.
        if (!actor.roles().contains("DATA_EXPORTER")) {
            return false;
        }

        // Only process jobs within the matching tenant and belonging to the requester.
        if (!Objects.equals(actor.tenantId(), job.tenantId())
                || !Objects.equals(actor.userId(), job.requestedBy())) {
            return false;
        }

        // No self-approval; approval must still be valid.
        return !Objects.equals(actor.userId(), job.approvedBy())
                && now.isBefore(job.validUntil());
    }
}
```

**Critical trust boundaries:**

- `Actor` must be constructed from a **verified authentication context**, never taking `userId` or `tenantId` self-reported by the client.
- `ApprovedExport` must be loaded from a **trusted job record and approval workflow**, never accepting an "approved" object sent by the client.
- `approvedBy` differing from `requestedBy` **does not by itself prove** the approver has authority. The approval workflow must verify the approver, approval signature/event, scope, and cancellation state.
- `now` must come from a system-appropriate time source, not from a client-supplied header.
- The logic is only an **illustrative PEP/PDP**. A real application must ensure a `DENY` outcome blocks **all side effects**, including file creation, job enqueuing, caching, or recording export entries.

### JUnit 5 Tests with Allow and Deny Cases

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ExportPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");

    private final Actor exporter =
            new Actor("user-A", "tenant-A", Set.of("DATA_EXPORTER"));

    private final ApprovedExport approved =
            new ApprovedExport("job-42", "tenant-A",
                    "user-A", "reviewer-B", NOW.plusSeconds(3600));

    @Test
    void validApprovalAndTenantAllowExport() {
        assertTrue(ExportPolicy.permits(exporter, approved, NOW));
    }

    @Test
    void crossTenantIsDenied() {
        ApprovedExport otherTenant =
                new ApprovedExport("job-42", "tenant-B",
                        "user-A", "reviewer-B", NOW.plusSeconds(3600));

        assertFalse(ExportPolicy.permits(exporter, otherTenant, NOW));
    }

    @Test
    void selfApprovalIsDenied() {
        ApprovedExport selfApproved =
                new ApprovedExport("job-42", "tenant-A",
                        "user-A", "user-A", NOW.plusSeconds(3600));

        assertFalse(ExportPolicy.permits(exporter, selfApproved, NOW));
    }

    @Test
    void expiredApprovalIsDenied() {
        ApprovedExport expired =
                new ApprovedExport("job-42", "tenant-A",
                        "user-A", "reviewer-B", NOW.minusSeconds(1));

        assertFalse(ExportPolicy.permits(exporter, expired, NOW));
    }

    @Test
    void insufficientRoleIsDenied() {
        Actor viewer = new Actor("user-A", "tenant-A", Set.of("VIEWER"));
        assertFalse(ExportPolicy.permits(viewer, approved, NOW));
    }

    @Test
    void missingInputsAreDenied() {
        assertFalse(ExportPolicy.permits(null, approved, NOW));
        assertFalse(ExportPolicy.permits(exporter, null, NOW));
    }
}
```

These tests verify **part of the control's design and logic**. They **do not prove** that the service has integrated the policy across every export path, that the database actually enforces tenant boundaries, that approvals are authentic, or that production is running the exact version.

For stronger assurance evidence, **integration tests** are needed to verify that requests flow through the gateway/service/worker, data is read from the right tenant, and **no unauthorized file or job** is produced upon denial. Secondary paths must also be reviewed, along with IAM configurations and deployment records tied to commit/build/release.

## 9. A Satisfactory Control Must Be Evaluated at Three Levels

This is the point most often missed when teams say "we have implemented the control."

### 9.1. Design Effectiveness

Question: **If the control operates exactly as designed, can it reduce the selected risk scenario?**

For `CTRL-EXP-01`, we must examine:

- Which attributes govern authorization (user, tenant, role, approval, expiry)?
- Are the sources of those attributes trustworthy and validated before use?
- Do all export creation paths pass through the decision point?
- Are missing principals, expired tokens, or approval-source failures properly denied?
- Does the control need coordination with storage IAM, logging, and worker validation?
- Can someone with permission to create jobs or edit queue payloads bypass the control?

A diagram or design review **can support** design effectiveness, but does not prove the control is configured/deployed properly.

### 9.2. Implementation Effectiveness

Question: **Has the design been translated into actual code, configuration, workflows, and permissions in the system?**

Evidence may include code reviews, IAM configurations, policy rules, integration test results, build artifacts, and verification against the actual production environment. Each trust boundary must be checked: if a worker or legacy API bypasses the authorization check, the control is not sufficiently implemented across the claimed scope.

### 9.3. Operating Effectiveness

Question: **During the assessment period, did the control actually operate properly and consistently?**

For example, to audit a quarter, an auditor may reconcile executed export requests against approvals, permissions, and validity windows; verify log completeness, revoked permissions, exceptions, and alert handling. A configuration screenshot taken today does not by itself prove the control operated throughout the entire quarter.

| Assessment Level | Question | Appropriate Evidence | Reasoning Pitfall to Avoid |
|---|---|---|---|
| **Design** | Does the control logically reduce risk if operated properly? | Threat model, architecture, control specification | "Having design docs means production is definitely secure" |
| **Implementation** | Are code/config/workflows applied accurately and completely? | PRs, policy diffs, tests, artifacts, and deployments | "Unit tests PASS means every flow is protected" |
| **Operating** | Did the control operate consistently across the assessment period? | Access records, logs, alert triage, review history | "Config is right today so the entire past quarter was right" |

When evidence is missing, a reasonable status may be **NOT VERIFIED** or **INCONCLUSIVE** rather than automatically `PASS`. Having a control **does not equal having sufficient assurance** over that control.

## 10. Control Testing and Evidence Design

Testing a security control should not stop at asking "are there logs?" or "is a flag enabled?" **Positive, negative, failure, and bypass scenarios** aligned with the threat model are required.

### 10.1. Export Control Testing Matrix

| Test ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| `TEST-EXP-01` | User has role, matching tenant, valid approval | Permitted to export exact scoped data | Unit/API test, artifact, and data scope |
| `TEST-EXP-02` | Valid role but different tenant | Denied; no job/file created; no data leaked | Cross-tenant integration test |
| `TEST-EXP-03` | Missing export role | Denied before any side effects | Negative test + queue/storage check |
| `TEST-EXP-04` | Expired or canceled approval | Denied; no stale approval state used | Approval-store + integration test |
| `TEST-EXP-05` | Requester self-approves | Denied under separation-of-duties policy | Workflow/policy test |
| `TEST-EXP-06` | Client supplies spoofed `tenantId`, `role`, or fake approval | Attributes do not escalate privileges | Header/body spoofing test |
| `TEST-EXP-07` | Access via worker or queue bypassing HTTP API | Does not bypass authorization and storage policy | Queue/worker integration test |
| `TEST-EXP-08` | Loss of connectivity to approval system | Fails safely per design; no unauthorized export permitted | Failure-mode test |
| `TEST-EXP-09` | Export requests anomalous in volume/frequency | Logs and alerts trigger per criteria | Detection/alert test and triage record |
| `TEST-EXP-10` | Export file expires or permission is revoked | File cannot be downloaded once access ends | Storage/download authorization test |

**Positive tests** confirm authorized users can perform legitimate actions. **Negative tests** are vital because most security objectives are about **disallowing unauthorized behavior**. However, negative tests are only meaningful when checking **actual outcomes**, not just HTTP status codes. An API returning `403` after already creating a file containing sensitive data still fails the requirement.

### 10.2. Controlling Evidence Quality

Evidence should possess the following properties:

1. **Relevance:** tests the right control and required criteria.
2. **Sufficient scope:** explicitly states endpoints/workers/tenants/environments and uncovered paths.
3. **Provenance:** build, commit, rule version, timestamp, and executing person/tool.
4. **Reliability:** cannot be tampered with arbitrarily; the system generating and protecting the evidence is known.
5. **Repeatability:** includes reconciliation guidance or a suitable re-execution procedure.
6. **Freshness / validity:** has not been invalidated after dependency upgrades, policy changes, or new deployments.
7. **Security:** does not expose credentials, PII, or sensitive data in logs and reports.

For instance, a "SAST passed" notice may support an SDLC control, but **does not directly prove** authorization is correct across every API. Stronger evidence for that claim is a suite of API/integration tests tied to the release plus code reviews covering data read/export paths.

### 10.3. Automated Evidence and Independence

CI/CD can automatically record test reports and configuration check results to reduce audit overhead. However, an auditor must still examine:

- Who has permission to alter the pipeline, disable tests, or mark checks as skipped?
- Were there builds where scanners did not run, tests failed yet deployment proceeded, or evidence was deleted?
- Do the check rules align with the control and cover high-risk flows?
- Do the test results belong to the exact commit, environment, and running artifact?
- Are items requiring **operational observation over the period** collected outside CI?

Automation supports continuous assurance, but **does not replace independent assessment of criteria quality and evidence sources**.

## 11. Mapping: Risk – Requirement – Control – Test – Evidence

A control can be managed in a **catalog** with unique IDs, linking requirements and evidence. This helps uncover risks that have requirements without controls, or controls that exist without appropriate tests.

```mermaid
flowchart LR
    R["RISK-EXP-01: Unauthorized data export"] --> Q["REQ-EXP-01: Verify authorization before export"]
    Q --> C1["CTRL-EXP-01: Authorization"]
    Q --> C2["CTRL-EXP-02: Approval"]
    C1 --> T["TEST-EXP-01..08"]
    C2 --> T
    T --> E["CI, code review, and runtime evidence"]
    E --> A["Claim–Argument–Evidence"]
    A --> F{"Sufficient basis for conclusion?"}
    F -- "No" --> G["Finding + action plan + retest"]
    G --> C1
    F -- "Within scope" --> H["Residual risk and reassessment"]
```

### Claim – Argument – Evidence (CAE)

| Component | Export-Service Example |
|---|---|
| **Claim** | Within the tested release and scope, cross-tenant/unauthorized exports cannot be created |
| **Argument** | Subject and approval are verified from trusted sources; all export commands pass through the policy check; workers and storage enforce corresponding permissions |
| **Evidence** | Threat model, code reviews, negative and integration tests, production config, retest results, and operational records |
| **Assumptions** | IdP, approval workflow, tenant mapping, and clock operate within criteria |
| **Limitations** | Legacy export flows or service accounts not yet tested |
| **Conclusion** | Pass, fail, or insufficient evidence within the specific scope and criteria |

An overly broad assurance claim such as "the system is always safe when exporting data" cannot be supported by six unit tests alone. One must state the scope **actually assessed** and avoid treating the absence of discovered vulnerabilities as proof that none exist.

## 12. Example Control Record in YAML

This is an **illustrative control record**. Placeholders and the `PENDING` result are not real test evidence.

```yaml
control_id: CTRL-EXP-01
title: "Validate authorization before customer data export"
module: SECURITY_SECURITY_ASSURANCE
type:
  function: preventive
  nature: technical
  execution: automated
risk_ids: ["RISK-EXP-01"]
requirement_ids: ["REQ-EXP-01"]
owner: "<export-service-team>"
scope:
  system: "customer-export-service"
  environment: "production"
  flows: ["HTTP export", "async export worker"]
objective: "Reject unauthorized cross-tenant data exports"
trigger: "Before every export or creation of export artefact"
mechanism:
  identity_source: "Verified authentication context"
  approval_source: "Trusted approval workflow"
  checks: ["tenant", "role", "requester", "approver", "expiry"]
  failure_behavior: "DENY; no export side effects"
assessment:
  design_review: "<architecture-review-reference>"
  code_review: "<pull-request-review-reference>"
  tests: ["TEST-EXP-01", "TEST-EXP-02", "TEST-EXP-03",
          "TEST-EXP-04", "TEST-EXP-05", "TEST-EXP-06",
          "TEST-EXP-07", "TEST-EXP-08"]
  test_report: "<ci-run-url>"
  release_id: "<build-or-deployment-id>"
  evaluated_at: "<ISO-8601>"
  result: "PENDING"
known_limitations:
  - "Legacy export flow has not been verified"
findings:
  - "<open-finding-id-or-none>"
residual_risk:
  owner: "<authorized-risk-owner>"
  review_due: "<ISO-8601-date>"
reassessment_triggers:
  - "New export route, identity mapping or approval policy"
  - "IAM change, incident or new vulnerability"
```

When managing real records, secrets, tokens, or raw customer data must not be placed into YAML or tickets. Instead, use access-controlled links to original evidence and apply appropriate retention and information protection policies.

**Key detail:** `result: "PENDING"` reflects what has not yet been verified. Do not flip it to `PASS` simply because all design fields have been filled out.

## 13. Control Owner and Division of Responsibilities

A control spans multiple teams; assigning an owner prevents the "we have a tool, but nobody is accountable for the outcome" problem.

| Role | Primary Responsibilities |
|---|---|
| **Control owner** | Define scope, ensure the control is maintained, coordinate weakness remediation, and provide evidence |
| **Developer / Tech Lead** | Design and implement the control in the application, review and test, fix software findings |
| **Platform / Operations** | Operate IAM, network, secrets, CI/CD, backups, logs, deployments, and configuration as assigned |
| **AppSec / Security architect** | Support threat modeling, control selection, design criteria, vulnerability and solution evaluation |
| **Product / Data owner** | Define business requirements, assets, impact levels, and data-appropriate permissions |
| **Risk owner** | Decide on treating or accepting residual risk within granted authority |
| **Auditor / independent assessor** | Objectively evaluate completeness/suitability of evidence, log findings, and assess remediation within scope |

A control owner may be the team operating a service, but **does not automatically hold authority to accept every risk**. For controls affecting high-risk levels, the implementer and the exception approver or independent assessor should be separated according to governance rules.

### From Control to RACI

An example assignment for `CTRL-EXP-01`:

| Activity | Developer | AppSec | Product/Risk owner | Auditor |
|---|:---:|:---:|:---:|:---:|
| Implement/test authorization | **A/R** | C | I | I |
| Define security requirement criteria | R | **A** | C | C |
| Determine business impact / residual risk | C | C | **A/R** | I |
| Independently assess evidence when assigned | C | C | I | **A/R** |
| Decide on accepting exception risk | R | C | **A** | C |

Here **R** is Responsible (executes), **A** is Accountable (ultimately accountable), **C** is Consulted, and **I** is Informed. This is a reference matrix; organizations must identify one clear A role per activity and avoid having the same group both implement and approve significant exceptions without proper checks.

## 14. How Do You Handle a Control Failure?

A control can fail due to flawed design, missing implementation, misconfiguration, bypassed process, or insufficient evidence to confirm effectiveness.

| Situation | Example | Remediation Approach |
|---|---|---|
| **Design gap** | Checks role but does not check tenant | Revisit threat model, revise requirement/control, and add tests |
| **Implementation gap** | Export worker does not call authorization policy | Fix the bypass path, test similar flows |
| **Operating gap** | Control runs, but approval workflow was bypassed in some cases | Triage, verify population, fix workflow, and re-monitor |
| **Coverage gap** | Only API was assessed; queue/legacy paths were not reviewed | Expand scope or narrow claim, document residual risk |
| **Evidence gap** | Test report lacks commit/environment or logs are incomplete | Re-collect evidence, improve sources and testing methods |
| **Control degradation** | Stale policy cache, overly broad permissions, or scanner disabled | Monitor, fix config, update guardrails, and reassess |
| **Incident** | Signs of ongoing unauthorized data export | Escalate to Incident Response, contain, and investigate per process |

### Remediation and Retest

For the finding "worker accepts `tenantId` from the queue and does not check permissions," an appropriate cycle is:

1. **Log the finding:** ID, impact, environment, evidence, failed criteria.
2. **Analyze root cause:** worker lacks policy check; producer IAM may be too broad.
3. **Assign owner and priority:** based on risk level, exposure, and data impact.
4. **Design the fix:** re-verify permissions at the consumer, bind job to trusted approval, and restrict queue IAM.
5. **Implement and review:** traceable code/config alongside a new test suite.
6. **Re-test:** test spoofed jobs, cross-tenant attempts, expired approvals, queue bypass, and verify no unauthorized files are created.
7. **Reconcile deployment:** confirm production runs the fixed build; document residual risk and limitations.
8. **Preventive improvement:** add design review checks, test harnesses, or rules for similar failure classes.

A ticket marked `FIXED` does not prove a vulnerability has been resolved in production. Close a finding as `VERIFIED` only when reassessment evidence matches the criteria and deployed version.

### Compensating Controls and Exceptions

If the worker cannot be fixed immediately, the organization can temporarily restrict producer IAM, disable exports for certain flows, or increase monitoring. These measures can reduce risk, but **do not automatically turn an unmet mandatory requirement into met**.

An exception must describe the unmet requirement, asset/scope, rationale, impact, compensating measures, owner, authorized approver, expiration date, and review triggers. **Risk acceptance is a governance decision, not evidence of control effectiveness.**

## 15. Continuous Control Assurance in SDLC and Operations

Controls can lose effectiveness as architecture, dependencies, permissions, processes, or threat models change. Therefore, security assurance should be treated as a loop rather than a one-off check.

| Stage | Control Activity | Evidence Retained |
|---|---|---|
| **Threat modeling / design** | Select controls per risk scenario; define trust boundaries, scope, and assumptions | DFD, risk/control mapping, decision reviews |
| **Coding / pull request** | Implement policies, secure coding, positive/negative tests, and reviews | Commits, PRs, unit/integration tests |
| **CI / build** | Run appropriate scanners/tests, verify policies/configs, and artifact provenance | Commit-linked reports, rule versions, build metadata |
| **Pre-release** | Verify controls on critical paths; handle findings/exceptions | Release checklists, tests, and risk decisions |
| **Production** | Monitor control operation, alert effectiveness, access management, and incidents | Logs, IAM reviews, alert records, runbooks |
| **Post-change / incident** | Update risks, re-test controls, evaluate fix effectiveness | Retests, incident reviews, updated control records |

### Reassessment Triggers

- Adding an endpoint, worker, queue, cache, pipeline, or data store.
- Changing authentication methods, token claims, tenant mapping, IAM policies, or approval workflows.
- Changes to assets, data classification, business processes, or vendor scope.
- Discovered vulnerabilities, audit findings, incidents, or unhandled alerts.
- New tools/rules, missing logs, disabled controls, or signs of control bypass.
- Changes in ownership, procedures, and applicable standards.

Even a continuously running control tool still needs **assessment of its criteria quality, configuration, scope, and input data**. Continuous monitoring does not automatically produce continuous assurance if evaluators do not know what is being measured and the limits of the measurement.

## 16. Control Metrics: What to Measure and What Not to Overstate

A sound program tracks **coverage**, **operation**, and **remediation effectiveness**.

| Metric | Interpretation | Limitations |
|---|---|---|
| **Control coverage** | Proportion of in-scope requirements/risk scenarios with assigned controls | Controls on paper do not mean operational execution |
| **Evidence coverage** | Proportion of critical controls with valid, current evidence | Must examine test quality and evidence scope |
| **Test pass rate** | Proportion of control tests passing within the selected suite | Tests may fail to cover critical abuse paths |
| **Control exception count** | Number of unmet requirements or granted exceptions | Does not reflect risk level without severity context |
| **Time to verified remediation** | Time from confirmed finding to verified remediation evidence | Fast fixes may fail to address root causes |
| **False-positive / alert triage rate** | Practical usability of detective controls | Few alerts do not mean sufficient detection |
| **Access / approval completeness** | Completeness of review records, approvals, and actual permissions | Must verify population and systems outside inventory |
| **Restore test success / RTO performance** | Restoration capability under test conditions | Does not prove every real incident will recover on time |

Example formula:

```text
Evidence coverage (%) =
    Number of critical controls with valid, current evidence
    -------------------------------------------------------- × 100
             Total critical controls in scope
```

When reporting, define **critical controls**, criteria for valid evidence, measurement period, and out-of-scope systems. A 100% evidence coverage figure does not prove **100% security**; it indicates that controls have evidence coverage as defined.

For a critical preventive control, one metric may be **unauthorized access denials in testing or operations**. However, a high denial count does not by itself show whether a control is good or bad, since it also depends on traffic and behavior. Effectiveness must be viewed **against the specific threat scenario**, not merely by counting events.

## 17. Common Misconceptions

| Misconception | Proper Understanding |
|---|---|
| "We bought a tool, so we have an effective security control." | Requires configuration, scope, owner, operation, and verification evidence |
| "Controls are only technical mechanisms." | Controls can be administrative, physical, or a combination of measures |
| "MFA alone solves all unauthorized access." | MFA reduces certain authentication risks, not authorization and least privilege |
| "Having audit logs prevents attacks." | Logs primarily support detection, traceability, and response; they do not block by default |
| "More controls automatically means safer." | Controls can overlap and fail together due to one flawed assumption |
| "Green unit tests prove the control is running in production." | Requires integration, deployment/config evidence, and runtime verification |
| "A designed control is an operating control." | Design, implementation, and operating effectiveness are separate questions |
| "Having backups prevents all ransomware." | Backups support recovery under specific conditions and require restore tests |
| "An approved exception means the control passed." | An exception is a risk acceptance decision; it does not turn a fail into a PASS |
| "The scanner found nothing, so all controls are working." | Scanners have limited scope, especially for business logic and manual controls |
| "Just adopting framework controls is enough." | Must tie to the real system, threat model, obligations, and actual evidence |
| "Whoever writes the code can approve residual risk." | Authority to decide residual risk belongs to authorized roles per policy |

## 18. Case Exercise for Self-Assessment

A financial application has the following mechanism: an operator enters a transfer order; a manager must approve it; all changes are written to an audit log; the system backs up data at the end of the day. During a review, an auditor discovers that the same account can both create and approve an order via a legacy API.

**Questions:**

1. What are the **security objectives**, **risk scenario**, and **vulnerability**?
2. Identify which control is **preventive**, which is **detective**, and which supports **recovery**.
3. Is "the procedure requiring two people to approve" a **policy/requirement** or an **enforcing control** in the context of the legacy API?
4. What minimum **negative tests** and evidence are needed to prove the separation-of-duties control has been fixed?
5. If there is only a screenshot of the UI blocking self-approval, should the auditor conclude that all API call paths pass?

**Self-check hints:** the objective is transaction integrity and accountability; the risk scenario is one subject creating and approving a transaction; the vulnerability is that the legacy API lacks separation of duties. Authorized approval is a preventive control **when enforced across all transaction paths**; logs are detective/supporting evidence; backups may aid recovery depending on the situation, but do not fix unauthorized transactions. Testing must cover the legacy API, new API, roles, identities, direct backend operations, logs, and actual deployment. Looking only at the UI is insufficient because the UI is not the sole enforcement boundary.

## 19. Checklist for Designing or Evaluating a Security Control

- [ ] Identify the **risk scenario**, asset, security objective, and requirement to satisfy.
- [ ] Document **control ID, owner, scope, trigger, and mechanism acting on risk**.
- [ ] Classify function accurately: preventive, detective, corrective, recovery, or compensating.
- [ ] Distinguish technical, administrative, physical elements and how they support each other.
- [ ] Understand **trust assumptions**, identity/data sources, and enforcement points; never trust client-asserted data.
- [ ] Place the control before actions with consequences, with appropriate fail-safe error handling.
- [ ] Define **acceptance criteria** and verification methods for design, implementation, and operation.
- [ ] Test **success, denial, dependency failure, bypass, and secondary paths** within scope.
- [ ] Collect evidence tied to requirement ID, commit/build, environment, timestamp, and config version.
- [ ] Enforce access control on evidence records; avoid logging secrets or excessive sensitive data.
- [ ] Distinguish findings that are **unremediated**, **fix deployed**, and **remediation verified**.
- [ ] When a control is not met, record compensating measures, residual risk, exception authority, and review expiry.
- [ ] Maintain monitoring, appropriate metrics, and reassessment triggers when the system or risk changes.

**Remember:** A **security control** is a specific measure that reduces risk or helps a system meet security objectives. To serve **security assurance**, a control must be defined with **rationale, scope, owner, verifiable behavior, and valid current evidence**. The chain **risk → requirement → control → testing/audit → evidence → finding → remediation → reassessment** turns a list of tools into a security program that can be explained, assessed, and continuously improved.
