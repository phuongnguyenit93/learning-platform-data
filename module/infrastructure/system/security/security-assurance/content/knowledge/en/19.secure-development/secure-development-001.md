# Secure SDLC

A development team builds a customer profile management API. Unit tests pass, the source code is reviewed, the CI pipeline is green, and the release runs stably. A few weeks later, the security team discovers that users in organization B can modify the document identifier in the URL to read documents belonging to organization A. The flaw originates from a design decision and incomplete authorization checks; adding a vulnerability scanner at the end of the process might not have detected it.

**Secure Software Development Life Cycle (Secure SDLC)** is the practice of integrating accountable security activities, clear criteria, and verifiable evidence into the **entire software development lifecycle**: planning, requirements definition, design, implementation, testing, release, operations, maintenance, and decommissioning. The goal is not only to find bugs before release day, but also to produce software whose security properties are systematically designed, enforced, verified, and maintained.

Within the **SECURITY_SECURITY_ASSURANCE** module, Secure SDLC is the foundation of *continuous security assurance*: the organization must have grounds to believe that the system meets its defined security objectives, based on risk analysis, requirements, security controls, testing, audits, and finding remediation results.

## 1. What problem does Secure SDLC solve?

In a conventional SDLC, the team aims to meet functional, schedule, quality, performance, and operational requirements. Secure SDLC adds the question **“What conditions must hold for the system to be sufficiently secure in its context of use, and how do we prove it?”** to every significant decision.

If security is only considered at the end of a project, the team is prone to the following issues:

- **Missed requirements:** there is no requirement to check permissions per record, so valid functional tests all pass even though a cross-organization access vulnerability remains.
- **Hard-to-fix designs:** multi-tenant data is mixed in the same query or file export flow, forcing architectural rework after the product has already been deployed.
- **Unfocused verification processes:** only running dependency scans without testing authorization, key design, or business logic.
- **Fragmented evidence:** there are many CI reports, tickets, and logs, but they cannot prove which security requirements were verified for which release.
- **Recurring vulnerabilities:** a bug is fixed once without a regression test, without root-cause verification, and without tracking subsequent changes.
- **Post-release security decay:** dependencies acquire new vulnerabilities, configurations drift, permissions are broadened, or the operating environment no longer matches what was tested.

Secure SDLC creates a traceability chain from **risk → objective → requirement → control → verification → evidence → decision → monitoring and remediation**.

```mermaid
flowchart LR
    R["Risk and context"] --> O["Security objectives / requirements"]
    O --> D["Design and security controls"]
    D --> I["Secure implementation"]
    I --> V["Testing and verification"]
    V --> E["Evidence for release"]
    E --> A{"Sufficient basis to accept?"}
    A -->|Yes| P["Release and monitoring"]
    A -->|No| F["Remediate / adjust scope"]
    F --> V
    P --> M["New findings / changes"]
    M --> R
```

### 1.1. Easily confused concepts

| Concept | Focus | Relationship to Secure SDLC |
| --- | --- | --- |
| **Secure SDLC** | Building and maintaining secure software across the entire lifecycle | Encompasses requirements, design, development, verification, release, and operations |
| **DevSecOps** | Integrating security into DevOps collaboration and automation mechanisms | A way of executing many Secure SDLC activities in frequent delivery cycles |
| **Security testing** | Finding flaws and verifying security behavior using testing methods | Provides part of the evidence; does not replace objective definition and design steps |
| **Security assurance** | Building a justified argument that security objectives are met within a defined scope | Uses evidence and decisions obtained from Secure SDLC |
| **Compliance / audit** | Assessing conformance to defined policy criteria, standards, or obligations | Can provide additional evidence, but compliance results do not by themselves prove all risks are addressed |

“Shift left” means bringing security decisions and verification checks earlier into development; “shift right” continues verifying assumptions while software operates under real conditions. Secure SDLC needs **both**, because some flaws can be prevented right at design time, while risks such as configuration drift or new dependency vulnerabilities only appear after release.

## 2. Principles for building a verifiable Secure SDLC

### 2.1. Start from risk, not from a tool list

A healthcare information management system, a financial transaction portal, and a product brochure website have different assets, impacts, and obligations. The same set of scanning tools does not equate to an appropriate level of assurance.

Before selecting controls, clearly state the assets, actors, data flows, threats, consequences, and acceptable risk thresholds. Security activities can be tiered: a system handling sensitive data or administrative privileges requires independent review and deeper testing than a public content page.

### 2.2. Security is a shared responsibility with clear owners

Product owners define business value and constraints; architects and developers design and implement controls; QA verifies behavior; security champions or the security team guide methodology and review risks; platform/DevOps protect pipelines and environments; operations monitor, respond, and recover.

“Shared responsibility” does not mean nobody is responsible. Every requirement, finding, exception, and decision needs a clear **owner** and **approval authority**.

### 2.3. Verification includes prohibited cases

An API returning the right document to its owner only proves the allowed flow. To verify authorization, you must test an unauthorized account, an account from another tenant, an expired session, recently revoked permissions, and secondary endpoints such as export, search, and file download.

Design **negative tests** and abuse cases alongside happy paths. A “no findings” result is only valid within the scope and capability of the method used.

### 2.4. Prevention, detection, and response go together

Input validation, authorization, and dependency control help reduce the likelihood of compromise. Logging, monitoring, and detection help recognize when a control fails. Credential revocation, isolation, patching, and recovery help limit impact. A process with only preventive steps is insufficient to prove that the system maintains protection in operations.

### 2.5. Every conclusion is tied to a version and scope

A SAST report for commit A does not by itself prove an artifact released from commit B. A staging test does not guarantee the production configuration is identical. Evidence must be traceable to its source, timestamp, configuration, scope, and evaluation criteria.

## 3. Secure SDLC phases and required outcomes

| Phase | Security question | Key activities | Artifacts / evidence |
| --- | --- | --- | --- |
| **Planning** | What are the critical assets, consequences, and obligations? | Data classification, criticality assessment, defining owners and policies | Risk register, system scope, roles |
| **Requirements** | What security behavior must be ensured? | Security requirements, abuse cases, acceptance criteria | ID-tracked requirements, acceptance criteria |
| **Design** | Which attack paths and trust boundaries must be addressed? | Threat modeling, architecture review, evaluating options and controls | Data flow diagrams, threat model, design decisions |
| **Implementation** | Do code and dependencies follow the requirements? | Secure coding, change review, secret management, SCA/SAST | Pull requests, review records, scan results |
| **Verification** | Do controls actually work in allowed and prohibited scenarios? | Unit/integration/security testing, DAST, manual testing, risk-based pentest | Test results, finding tickets, retests |
| **Build and release** | Is the artifact trustworthy and approved for deployment? | CI/CD hardening, artifact checks, release gates, provenance | Build ID, artifact digest, approvals, release decision |
| **Operations** | Are new risks or control degradation detected? | Monitoring, vulnerability management, incident response, configuration checks | Logs/alerts, incident records, patch evidence |
| **Change or retirement** | Are remaining assets, data, and privileges handled? | Change review, credential revocation, data deletion/migration, infrastructure teardown | Decommission checklist, deletion/retention evidence |

Phases can repeat within every sprint and every deployment. Secure SDLC does not require teams to wait for a “final testing phase” before doing security work.

## 4. Planning phase: establishing context and protection levels

A useful security plan must be specific enough to drive decisions on resources and assessment scope.

Execution steps:

1. **Inventory assets and data flows:** user identities, sensitive records, secrets, payment systems, configurations, audit logs, and backup data.
2. **Classify data:** public, internal, sensitive, personal data, and objects with special handling obligations.
3. **Identify actors and trust boundaries:** users, administrators, external APIs, third-party services, workloads, tenants, and servers.
4. **Assess impact:** loss of confidentiality, data tampering, service disruption, customer impact, and contractual obligations.
5. **Define acceptance thresholds:** unacceptable outcomes, mandatory requirements, and risks manageable under a plan.
6. **Assign accountability:** who receives findings, who decides prioritization, and who has authority to accept residual risk.

For example, a multi-tenant profile API may treat *cross-tenant access* as an unacceptable risk within release scope. In that case, object-level authorization tests are mandatory, even if dependency scanners report zero findings.

### 4.1. Using a risk register as an anchor

A minimal risk register entry should include: risk ID, asset, scenario, impact, likelihood (or assessment rationale), planned controls, owner, status, residual risk, and review date.

| Risk ID | Scenario | Security objective | Treatment approach |
| --- | --- | --- | --- |
| `R-01` | User B reads tenant A's record via IDOR/BOLA | Confidentiality, privacy | Object-level authorization, tenant scoping, negative tests |
| `R-02` | Dependency package contains malicious code or known vulnerability | Integrity, confidentiality, availability | Dependency review, SCA, version pinning, provenance checks |
| `R-03` | Token is exposed in logs or artifacts | Confidentiality, authentication | Secret scanning, redaction, least-privilege access |
| `R-04` | New release disables audit logging | Traceability | Configuration testing, deployment validation, alerts on log interruption |

The risk register must be updated when features are added, architecture changes, new findings emerge, or incidents occur. It is an input to assurance prioritization, not a document written once and forgotten.

## 5. Requirements phase: writing verifiable security conditions

A statement like “the system must be secure” is not enough for a developer to implement or QA to test. A good security requirement should state the **actor, asset, behavior, condition, scope, and pass criteria**.

Example:

- **Vague requirement:** “The API has authorization.”
- **Specific requirement – `SR-01`:** “Every API that reads, updates, downloads, or exports a document must verify the requester's identity and permission on that document; users outside the owning tenant must not receive content or metadata beyond what policy permits.”
- **Acceptance criteria:** “Authorized access cases succeed; unauthorized, unauthenticated, and cross-tenant access attempts are denied; no content is leaked in error responses; checks apply to all endpoints in the scoped inventory.”

Do not assume `403` is always better than `404` or vice versa; how errors are returned depends on the API contract and policy for preventing resource-existence disclosure. What matters is never returning unauthorized data.

### 5.1. Turning threats into abuse cases

A user story describes what a legitimate user wants to do. An *abuse case* describes how an actor might intentionally misuse functionality.

| User story | Corresponding abuse case | Security requirement |
| --- | --- | --- |
| Employee views their organization's document | Changes `documentId` to read another organization's document | Object- and tenant-level authorization |
| Administrator invites a member | Unauthorized user sends an invitation with an admin role | Server-side privilege check, role restriction |
| System generates report exports | User abuses export to exfiltrate large volumes of data | Authorization, rate limiting, logging, and risk-based step-up |
| Service calls partner API | Credential is leaked and used outside its valid environment | Secret management, scoping, and credential rotation |

A requirement should be linkable to a risk ID, control ID, test ID, and evidence ID. That linkage makes clear which verification checks must be re-run when an API changes.

### 5.2. Setting a “Definition of Done” for sensitive work

A feature involving sensitive data or privileges should only be considered complete when:

- Relevant security requirements and unauthorized flows are described.
- The threat model or risk assessment is updated if trust boundaries changed.
- Code review has inspected authorization enforcement points, data handling, and secrets.
- Appropriate positive/negative tests have run and their results are retained.
- Findings exceeding the release threshold have been remediated or processed through the exception workflow.
- The owner can point to evidence applicable to the exact version.

For small changes, a short checklist may suffice; for high-risk architectural changes, an in-depth review is needed. The level of process detail must be proportional to risk, avoiding turning Secure SDLC into bureaucracy that slows every change down.

## 6. Design phase: threat modeling and security architecture

Secure design has a lower correction cost when issues are caught before broad implementation. In this phase, identify *trust boundaries*, data flows, sensitive processing points, and control placement.

### 6.1. System-specific threat modeling

A practical workflow includes:

1. **Draw the system:** clients, API gateway, services, databases, object storage, IdP, external APIs, and administrative access points.
2. **Mark trust boundaries:** Internet → gateway; gateway → service; service → database; tenant A ↔ tenant B; workload → secret manager.
3. **Ask “what can go wrong?”** along each flow: spoofing identity, tampering with messages, repudiating actions, information disclosure, denial of service, elevation of privilege.
4. **Assess criticality:** evaluate exploitability, exposure, asset value, and impact.
5. **Propose controls and verification:** define enforcement points, owners, tests, and required evidence.
6. **Record assumptions and revisit:** where tokens are validated, where tenant ID comes from, and which endpoints are not yet covered.

The team can use STRIDE as a prompt to examine threat categories. STRIDE helps structure questions, but does not replace understanding business logic, cloud configuration, or realistic attack scenarios.

```mermaid
flowchart TB
    U["Tenant A/B users"] --> G["API Gateway"]
    G --> S["Document Service"]
    S --> DB[("Multi-tenant Database")]
    S --> OS[("Object Storage")]
    I["Identity Provider"] --> G
    S --> L["Audit Log"]
    G -. "Boundary: client → API" .-> S
    S -. "Boundary: workload → data" .-> DB
    S -. "Boundary: workload → storage" .-> OS
```

From the diagram, the team asks: Is the JWT verified at the gateway or at the service? Is there an internal path bypassing the gateway? Does the service trust a client-supplied `tenantId`? Does object storage have direct download URLs? Could a cache key be shared across tenants? Does the audit log contain document content or secrets?

### 6.2. Designing controls by risk

Key principles include:

- **Least privilege:** users, service accounts, tokens, and CI runners have only the permissions they need.
- **Defense in depth:** controls at distinct boundaries; API authorization does not rely solely on a firewall.
- **Secure defaults:** default behavior must reflect risk; deny sensitive operations when permissions cannot be verified.
- **Separation of duties:** separate privileges for development, release approval, environment administration, and production access.
- **Isolation:** limit blast radius across tenants, workloads, and environments.
- **Fail-safe behavior:** control behavior when a security dependency fails; do not skip checks by default.
- **Recoverability:** backups, reliable restore flows, runbooks, and drills.
- **Observability:** critical events can be recorded and trigger response, with log data appropriately protected.

### 6.3. Recording design decisions

For example, the team chooses not to cache authorization decisions for data export operations, even though doing so increases latency. The design record should state the risk of delayed token/role revocation, performance impact, alternatives, measurement criteria, and review conditions.

A decision stating “use MFA” without context is hard to verify. A decision stating “require step-up authentication before exporting sensitive data above threshold, enforce object-level authorization, and log export events” gives much clearer test criteria.

## 7. Implementation phase: secure coding, review, and dependencies

During implementation, developers translate requirements into code and configuration. Vulnerabilities can arise in input handling, data queries, authorization, file handling, deserialization, business logic, race conditions, secret management, logging, and third-party integrations.

### 7.1. Security-focused code review

Beyond quality and maintainability, reviewers should check:

- Which new or modified APIs check permissions? Are there any paths bypassing authorization?
- Is client-supplied data validated and constrained to the right context?
- Do queries enforce tenant and object-level permissions?
- Is output written to HTML, SQL, or system commands handled appropriately for its context?
- Do multi-step operations require transactions, idempotency, or race-condition protection?
- Do error messages leak data or internal details?
- Are there secrets, tokens, private keys, or personal data in commits, logs, or test fixtures?
- Do new dependencies have appropriate provenance, versions, licenses, and risk posture?
- Does a security-related change have corresponding regression tests?

Checklists should be tailored to the technology stack and assets rather than applying the exact same list to every repository.

### 7.2. Java example: object- and tenant-level authorization

Suppose an application uses Java and Spring to serve documents across multiple tenants. Requirement: an identity from tenant B cannot read tenant A's documents.

**Error-prone pattern:**

```java
// Illustrative example of insecure behavior
public DocumentView getDocument(UUID documentId) {
    Document document = repository.findById(documentId)
            .orElseThrow(DocumentNotFoundException::new);
    return toView(document);
}
```

If the route enforces authentication but the service does not verify object-level authorization, any logged-in user who guesses `documentId` could retrieve out-of-scope documents, depending on other system controls.

**Controlled implementation approach:**

```java
// Illustration: AuthenticatedPrincipal must originate from a trusted authentication mechanism.
public DocumentView getDocument(
        UUID documentId,
        AuthenticatedPrincipal principal) {

    if (!principal.hasPermission("document:read")) {
        throw new AccessDeniedException("Access denied");
    }

    Document document = repository
            .findByIdAndTenantId(documentId, principal.tenantId())
            .orElseThrow(DocumentNotFoundException::new);

    return toView(document);
}
```

The query binds `documentId` with `tenantId` from the authenticated principal rather than trusting a `tenantId` header or query parameter supplied by the client. This pattern addresses only part of the requirement: a real system must also verify per-document permissions, cross-organization sharing state, file download paths, list queries, search, caches, and admin privileges. An isolated code snippet should not be treated as proof that the entire system is secure.

**Meaningful integration tests** must prepare data: `docA` belonging to `tenant-a`, identity A granted permission, and identity B not granted permission. The test verifies that A can read, B cannot read, and neither the content API nor the download URL exposes the document to B. If a mocked repository returns the same result for every tenant, the test may pass even though the tenant predicate was never properly verified.

### 7.3. Secret and configuration management

Do not place passwords, tokens, private keys, or cloud credentials in source code, public test fixtures, Docker images, or committed configuration. Use an appropriate secret management mechanism; restrict workload permissions; define the lifecycle for creation, issuance, rotation, revocation, and leak response.

Secret scanning can detect certain patterns of sensitive values, but is insufficient to prove a repository contains no secrets. It must be combined with reviews, access controls, configuration checks, and a response process when leaks are found.

### 7.4. Dependency and software supply chain management

Software typically relies on open-source libraries, build plugins, container base images, CI services, and package registries. These extend the system's trust chain.

Recommended activities:

1. Manage dependencies and versions using official build tools; avoid downloading arbitrary binaries from unverified sources.
2. Check for known vulnerabilities using Software Composition Analysis (SCA), while evaluating exploitability within the system context.
3. Generate and retain an **SBOM** (*Software Bill of Materials*) when component traceability, supply chain risk, or organizational obligations require it.
4. Define how to handle unmaintained packages, exploitable versions, or unnecessary dependencies.
5. Protect package publishing permissions, CI accounts, and registry access tokens.
6. Bind artifacts to commits, build runs, and trusted sources; consider signing, provenance/attestation, and verification at deployment.
7. Re-scan or re-evaluate when new vulnerability information emerges, even if the code has not changed.

SCA only reports weaknesses that data sources and tools can recognize at execution time. A dependency with a CVE is not necessarily exploitable in the application, but labeling it “not affected” requires analysis and evidence; conversely, finding no CVEs does not mean a dependency is completely safe.

## 8. Verification phase: choosing methods by risk type

Security verification comprises multiple complementary methods. Each method has its own scope and blind spots.

| Method | Typically detects or verifies | Limitations to understand |
| --- | --- | --- |
| **Manual code review** | Business logic, authorization, data flows, control design | Depends on reviewer skill, scope, and time |
| **SAST** | Certain bug patterns in source or bytecode, suspicious data flows | Has false positives/false negatives; lacks full business context |
| **SCA** | Dependencies with known vulnerabilities, component metadata | Does not verify application logic; results depend on advisory data and inventory |
| **Secret scanning** | Certain types of exposed tokens/secrets in commits and artifacts | Does not find all secrets; does not revoke leaked secrets automatically |
| **Unit testing** | Security function logic within a narrow scope | May miss wiring, policies, and runtime configuration |
| **Integration/API testing** | Multi-component behavior, authorization, error paths | Only proves the tested scenarios, data, and configuration |
| **DAST** | Certain vulnerabilities observable from a running application | Depends on configuration, access permissions, and coverage; hard to infer root cause |
| **Fuzz testing** | Failures when processing malformed or unexpected inputs | Needs appropriate targets and oracles; does not replace business logic testing |
| **Pentest/red team** | Exploit chains and attack paths within an approved scope | Bounded by time, assumptions, and skill; does not prove absence of vulnerabilities |
| **Configuration / policy testing** | IAM, network, encryption, audit, container, and cloud policies | Declarative configuration does not prove all runtime behavior |
| **Incident/restore exercise** | Detection, response, containment, recovery | Results only represent the rehearsed scenario and point in time |

### 8.1. Design tests around objectives, not tools

For example, for `SR-01` (no cross-tenant reads), a test plan may include:

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| `T-01` | User A reads authorized document A | Succeeds with accurate data |
| `T-02` | User B requests document A | Denied per policy, no content disclosed |
| `T-03` | Unauthenticated user requests document A | Denied, no data disclosed |
| `T-04` | User A whose access was just revoked | Denied within defined revocation window |
| `T-05` | User B attempts A's export, search, or download URL | Denied across every in-scope access path |
| `T-06` | Request via cache or internal API path | Does not return cross-tenant data or bypass controls |

A reliable test suite requires accurate fixtures, strict assertions, and genuinely active authentication and authorization mechanisms. If mocks bypass the control being evaluated, the test cannot serve as evidence for that control.

### 8.2. Finding management and retesting

Each finding should have an ID, source, impact description, affected asset, exploitability, priority, owner, evidence, safe reproduction steps, status, remediation plan, and retest result.

The workflow typically includes: **record → triage → root-cause analysis → remediate or mitigate → regression test → verify → close or track residual risk**.

Do not close a finding simply because a pull request is merged without verifying the fix works across the relevant scope. A business logic flaw may exist in sibling endpoints and requires checking the same root cause.

## 9. Securing CI/CD and releases

CI/CD is both where assurance is automated and an attack target itself. If a pipeline is compromised, attackers can swap artifacts, read secrets, or deploy malicious code. Therefore, the pipeline must be secured before its outputs can serve as trustworthy evidence.

### 9.1. Security boundaries in the pipeline

- **Change source:** branch protection, pull request review, defining who can modify workflows and build files.
- **Build identity:** CI identity with least privilege; use short-lived credentials where possible; never grant production tokens to untrusted builds.
- **Execution environment:** isolate jobs from forks/untrusted code; prevent unapproved jobs from reading secrets or holding deploy permissions.
- **Dependencies and tooling:** control sources, action/plugin versions, images, and runners.
- **Artifacts:** bind to commit and build run, record digest, ensure the deployed artifact is the exact verified artifact.
- **Release permissions:** separate permission to build artifacts from permission to approve production deployment when risk requires.
- **Evidence:** retain test results, scans, reviews, policy checks, exemptions, and approvals per release.
- **Monitoring:** detect anomalous changes to workflows, environment variables, permissions, and deployment processes.

### 9.2. Example release control flow

```mermaid
flowchart TD
    PR["Pull request"] --> R["Code review and source verification"]
    R --> B["Build in restricted runner"]
    B --> S["SAST / SCA / Secret scan"]
    S --> T["Unit / integration / security tests"]
    T --> A["Artifact + digest + provenance"]
    A --> P{"Policy gate"}
    P -->|Pass| D["Approve and deploy"]
    P -->|Fail| F["Remediate or authorized exception"]
    F --> R
    D --> O["Monitor and verify production config"]
```

A conceptual example pipeline:

```yaml
# Pseudocode illustrating sequence; not directly runnable configuration.
stages:
  - review_source_and_build_permissions
  - build_reproducible_artifact
  - run_unit_and_integration_tests
  - run_security_tests_and_scan_dependencies
  - verify_artifact_identity_and_policies
  - evaluate_release_gate
  - approve_production_deployment
  - deploy_same_verified_artifact
  - verify_runtime_controls_and_monitor
evidence:
  - source_commit
  - build_run_id
  - artifact_digest
  - test_results
  - security_findings
  - approvals_or_exceptions
```

In a real pipeline, how forks, pull requests, and secrets are protected depends on the CI/CD platform used. In particular, avoid letting untrusted code access credentials that hold release permissions.

### 9.3. Risk-based release gates

A release gate defines conditions for allowing a release, for example:

- Critical authorization tests must pass against the evaluated artifact or version.
- No unresolved findings exceeding the acceptance threshold outside policy.
- Sensitive architectural changes have a threat model and review.
- The artifact has linked source, commit, configuration, and evidence.
- Mandatory controls in the target environment have been verified.
- Exceptions have an expiration, owner, and approval authority.

Thresholds must match the assets and risks. Do not set a blanket “allow N vulnerabilities” number across all system types without considering exploitability and impact. A high-severity finding with evidence showing it is unexploitable in the current configuration may be handled differently from a finding enabling unauthorized access to exposed sensitive data.

An exception **does not turn a failed control into a passed one**. It is a decision to accept residual risk within a defined scope and timeframe, with mitigating conditions and a scheduled reassessment.

## 10. Operations and maintenance: Secure SDLC continues after deployment

While a system is running, dependencies and threats evolve, data grows, accounts and permissions shift, and configurations can drift from design. Post-release findings must feed back into the development workflow.

### 10.1. Continuous vulnerability management

The process should ingest findings from scanners, bug bounty (if applicable), public research, incidents, vendor advisories, and internal reports. For each finding:

1. Identify affected systems, versions, and assets.
2. Validate real-world exposure and exploit preconditions.
3. Prioritize treatment based on impact, urgency, and risk.
4. Patch, replace, remove the dependency, or apply time-bound mitigations.
5. Re-verify and run regression checks.
6. Update evidence, risk register, SBOM/inventory, and status.
7. Review root cause to prevent recurrence of the same bug class.

Do not triage every CVE solely by a single CVSS score; an easily exploitable vulnerability in an exposed component may demand higher priority than one with a high technical score but no viable exploit path in scope.

### 10.2. Runtime verification and incident response

Periodically check:

- Have IAM and network policies drifted?
- Are TLS, key management, secret rotation, and backups working?
- Are audit logs emitted, stored, protected, and translated into alerts?
- Can anomalous exports, privilege escalation, or configuration changes be detected?
- When account compromise is suspected, can credentials be revoked and workloads isolated?
- Do restore exercises meet RTO/RPO targets and ensure recovered data is trustworthy?

An incident must lead to code/configuration fixes, updated threat models and tests, improved monitoring, and re-verification. “Service restored” does not mean the root cause has been resolved.

### 10.3. Decommissioning and system replacement

Secure SDLC also covers deleting or migrating data per retention policy, revoking keys and credentials, removing endpoints, revoking access permissions, deleting unused cloud resources, and preserving required evidence. A forgotten staging environment or unused service account can still serve as an attack path.

## 11. Security assurance: turning activities into justified conclusions

A checklist stating “ran SAST, SCA, DAST” does not explain whether the system meets its security objectives. You need a **Claim – Argument – Evidence** structure:

- **Claim:** the security property that must hold within a defined scope, version, and environment.
- **Argument:** why the relevant controls and verification methods apply, what assumptions must hold, and what gaps remain.
- **Evidence:** concrete inspectable artifacts: code reviews, threat models, test results, configurations, audit logs, release approvals, remediation records.

Example:

> **Claim `CLM-01`:** In the evaluated release of `document-api`, tenant B users cannot read, download, or export tenant A documents through any flows in the scoped inventory.

Argument: identity and tenant are authenticated; every in-scope API enforces resource-level authorization; queries and file download paths are tenant-scoped; both authorized and unauthorized flows are tested. Required evidence: endpoint inventory, reviews, cross-tenant integration tests, effective policies/configurations, and release artifact verification results.

### 11.1. Sample traceability matrix

| Risk / Requirement | Control | Verification | Evidence | Illustrative status |
| --- | --- | --- | --- | --- |
| `R-01 / SR-01` Cross-tenant access | API authorization, tenant-scoped query | `T-01..T-06`, file-export review | CI run + review + configuration | Pending export check |
| `R-02 / SR-02` Affected dependency | Inventory, SCA, update process | Version scan, exploitability analysis | SBOM + SCA report + ticket | Reviewed |
| `R-03 / SR-03` Exposed secret | Secret manager, CI permissions | Secret scan and pipeline review | Scan result + IAM review | Reviewed |
| `R-04 / SR-04` Lost audit trail | Central logging, monitoring | Event-to-alert test, runtime check | Alert/ticket and config snapshot | Pending drill |

These statuses only illustrate how records are tracked. In real operations, status is updated solely from verified evidence, with clear timestamps and reviewers.

### 11.2. Sample evidence manifest

```yaml
assurance_record:
  claim_id: CLM-01
  release_id: "<release-id>"
  source_commit: "<commit-sha>"
  artifact_digest: "<sha256-digest>"
  environment: "<target-environment>"
  scope:
    services: ["document-api"]
    endpoints: ["<inventory-of-in-scope-endpoints>"]
  linked_risks: ["R-01"]
  requirements: ["SR-01"]
  controls: ["<authz-control-id>", "<tenant-scoping-control-id>"]
  verification:
    - method: "code-review"
      evidence_ref: "<review-id>"
    - method: "authorization-integration-tests"
      evidence_ref: "<ci-run-id>"
    - method: "runtime-policy-review"
      evidence_ref: "<deployment-evidence-id>"
  open_findings: ["<finding-if-any>"]
  exclusions: ["<not-yet-assessed-scope>"]
  assumptions: ["<important-assumptions>"]
  residual_risk: "<description>"
  assessed_by: "<reviewer>"
  assessed_at: "<timestamp>"
  decision: "<pending|accepted|rejected>"
```

A manifest only helps locate and link artifacts; it does not replace original reports, logs, or test results. The evidence repository must enforce access control, integrity protection, data classification, retention periods, and retrieval by release.

### 11.3. What must quality evidence satisfy?

| Criterion | Check question |
| --- | --- |
| **Relevant** | Does the evidence directly support the claim and risk scenario? |
| **Complete enough** | Are critical access paths, roles, environments, and prohibited cases covered? |
| **Traceable** | Are test IDs, commits, builds, artifacts, reviewers, timestamps, and result links present? |
| **Reproducible** | Can conditions be reproduced and results evaluated? |
| **Reliable** | Are tools and tests properly configured, test data meaningful, and independent review applied when needed? |
| **Current** | Does the evidence still apply after code, dependency, policy, and deployment changes? |
| **Transparent** | Are negative results, exceptions, gaps, and residual risks documented? |

“100% test pass” only means the executed checks met their defined assertions. It does not mean the system is 100% secure or that every attack path has been covered.

## 12. End-to-end example: a secure document export feature

Suppose the team adds `POST /api/documents/export` to a multi-tenant SaaS system. Users select multiple documents and receive a short-lived file download link.

### 12.1. Identifying risks

Notable scenarios:

- User B includes document A's ID in an export request to extract unauthorized data.
- The asynchronous export job runs under a service account with overly broad read permissions.
- The generated download URL is not bound to an authorized user or stays valid too long.
- The exported file resides in object storage with public permissions or misconfigured sharing.
- Export job logs contain document contents or download tokens.
- Large jobs exhaust resources and degrade service availability.
- When a user's permissions are revoked, already-queued jobs continue exporting data.

### 12.2. Translating into requirements

| ID | Requirement | Verification |
| --- | --- | --- |
| `SR-EXP-01` | Export only documents the requester is permitted to view at check time per policy | Mixed A/B ID tests; permission-change tests |
| `SR-EXP-02` | Export worker holds least privilege scoped to job or tenant | IAM/service identity review, negative tests |
| `SR-EXP-03` | Export files are stored privately; download URLs are time-bound and scoped | Config tests, expired URL and unauthorized access tests |
| `SR-EXP-04` | Export events are logged sufficiently for investigation without exposing sensitive content | Audit log review, redaction tests |
| `SR-EXP-05` | Job counts and resources are bounded per policy | Load tests, quota/rate-limit tests |
| `SR-EXP-06` | Pending jobs must follow clear policy when permissions are revoked | Revoked-session/permission tests and documented system behavior |

### 12.3. Applying Secure SDLC

**Design:** threat model the request → export job → object storage → download flow; mark trust boundaries; identify which users/workers may read data. Decide explicitly when permissions are evaluated and how permission changes during asynchronous processing are handled.

**Implementation:** authorization at the API and inside the worker per design; tenant-based data partitioning; avoid storing sensitive URLs in logs; scoped and time-limited tokens/URLs; restricted service account privileges.

**Verification:** test permissions of the job creator and the downloader; test expired URLs and cross-tenant downloads; test concurrent operations; test error paths and cleanup; review IAM, object storage policies, and audit logs.

**Release:** evaluate test results against the specific artifact; confirm no findings exceed thresholds and target environment controls are active; record an authorized decision.

**Operations:** monitor export counts, anomalous access, authorization failures, cost, and latency; during incidents, revoke URLs/credentials via designed mechanisms, investigate, and update regression tests.

### 12.4. When one link in the chain fails

Suppose negative test `T-EXP-04` reveals the worker can export documents from another tenant even though the API blocks it properly. In that case, you cannot conclude `SR-EXP-01` passed just because API unit tests passed. You must fix worker authorization checks, verify all access paths, and retest against the relevant release.

If the organization wants to temporarily disable exports and release only other features, it must **narrow the decision scope** explicitly, with evidence that export is genuinely disabled in production. Never mark an entire claim as “passed” while unverified paths remain.

## 13. Roles, decision authority, and accountability

A responsibility model can be tailored to organizational size:

| Role | Primary contribution | Typically owned evidence or decisions |
| --- | --- | --- |
| **Product / Business owner** | Defines assets, impact, business requirements, and priorities | Business impact, requirements, acceptance criteria |
| **Engineering lead / Architect** | Designs controls, trust boundaries, and trade-offs | Threat model, ADRs, architecture reviews |
| **Developer** | Implements secure code and adds tests | Pull requests, secure code reviews, unit/integration tests |
| **QA / Test engineer** | Verifies behavior, negative tests, and regressions | Test plans, test results, bug tickets |
| **Security team / Champion** | Assessment methodology, risk advisory, deep reviews, independent checks | Security reviews, findings, assurance assessments |
| **Platform / DevOps / SRE** | Secures CI/CD, artifacts, deployment, runtime policies, and recovery | Build/deploy evidence, policy validation, restore exercises |
| **Operations / Incident response** | Monitors and handles incidents, responds to new findings | Alerts, incident timelines, remediation evidence |
| **Risk owner / Approver** | Accepts or rejects residual risk within authority | Decisions, exception scopes, review deadlines |

In small teams, one person may hold multiple roles, yet sensitive privileges should still be separated or independently verified commensurate with risk. The person who builds a control should not be the sole person validating that control in high-impact scenarios.

## 14. Organizing practices by maturity level

Secure SDLC can evolve incrementally according to practical capability.

| Practice level | Characteristics | Improvement priorities |
| --- | --- | --- |
| **Initial** | Reactive security on incidents, inconsistent reviews | Define owners, critical requirements, and finding tracking |
| **Structured** | PR checklists, baseline tests, SCA/SAST and threat review for major changes | Link risk → requirement → test, add release gates |
| **Integrated** | Security embedded in sprints, CI/CD, IaC, and finding tracking | Increase coverage of high-risk paths, standardize evidence |
| **Measured and sustained** | Risk policies, telemetry, post-incident reviews, change-triggered retesting | Improve using real data, shorten detection/remediation times |
| **Lifecycle-wide assurance** | Scoped claims, version-bound evidence, and traceable decisions | Automate evidence linkage, reassess on changes/risks |

This is an illustrative scale, not a certification or standardized maturity score. Commonly used reference frameworks for building or assessing a program include the **NIST Secure Software Development Framework (SSDF)** with practice groups covering organizational preparation, software protection, producing well-secured software, and responding to vulnerabilities; and **OWASP SAMM** for self-assessing and planning improvements across software security practices. Refer to the specific standard version when using them in audits or contractual obligations.

### 14.1. Useful metrics

Metrics are only meaningful with a clear denominator, measurement window, and scope:

- Percentage of critical security requirements with valid tests and current evidence.
- Percentage of trust-boundary changes receiving threat review before release.
- Time from vulnerability discovery to remediation **and re-verification**.
- Number of open critical findings, categorized by asset and exploitability.
- Percentage of active security gates on pipelines with production deploy authority.
- Percentage of dependencies with inventory coverage and assigned owners.
- Number of bugs with the same root cause recurring after remediation.
- Time to revoke credentials, detect events, and recover in rehearsal scenarios.

A chart showing “finding count decreasing” may indicate improved security, or it may indicate reduced scan scope or disabled scanners. Examine methodology, coverage, and supporting indicators before drawing conclusions.

## 15. Common mistakes

| Misconception / mistake | Why it falls short | How to improve |
| --- | --- | --- |
| “Green CI means Secure SDLC is achieved” | CI only runs configured steps; may miss business logic | Align gates and tests against risk/threat models |
| Just buying more scanners | Tools do not replace requirements, design, and ownership | Build a risk-driven program first, then select supporting tools |
| Testing security only right before release | Architectural flaws are caught late and post-release changes go unchecked | Early reviews and continuous verification |
| Testing only happy paths | Unauthorized access goes undetected | Write abuse cases and negative tests |
| Fixing one endpoint and closing the finding | Same root cause may remain in other endpoints, exports, or caches | Analyze root cause and inspect all related paths |
| Letting pipelines read production secrets on untrusted PR code | Can leak credentials and compromise the supply chain | Separate privileges and harden runners, jobs, and tokens |
| Saving only scanner dashboard screenshots | Hard to trace commits, artifacts, configurations, and methodology | Store evidence with IDs, versions, timestamps, scope, and results |
| Accepting risk without an expiration date | Exceptions persist indefinitely and lose ownership | Record rationale, approver, compensating controls, expiry, and review triggers |
| Not re-verifying after policy changes | Assurance case may no longer hold | Set review triggers on architecture, IAM, dependency, and environment changes |
| Measuring only bug counts | Ignores coverage, remediation time, and verification quality | Use multiple metrics tied to risk and outcomes |

## 16. Sprint implementation template

For a new sensitive feature, a team can follow this sequence:

1. **Sprint start:** product owner and engineering identify impact; flag sensitive data, permissions, and dependencies.
2. **Before coding:** developers and security champion update a lightweight threat model, defining abuse cases and acceptance criteria.
3. **During coding:** apply secure coding, review permissions, manage secrets and dependencies; write tests for allowed and prohibited behavior.
4. **At pull request:** conduct design review if trust boundaries change; CI runs appropriate tests and scans; record and triage findings.
5. **Before release:** compile change inventory, versions, artifacts, verification results, exceptions, and residual risks; enforce release gate.
6. **After deploy:** verify production configuration, logging, alerts, revocation/rollback capability, and key signals.
7. **On new findings:** feed back into risk-prioritized backlog; patch, retest, update evidence and threat model.

A minimal self-check checklist:

- [ ] Assets, actors, and consequences to protect are identified.
- [ ] Security requirements are specific and linked with tracking IDs.
- [ ] Threat model or risk assessment exists for sensitive changes.
- [ ] Code review and controls cover all relevant access paths.
- [ ] Both key positive and negative cases have been tested.
- [ ] Dependencies, secrets, CI identities, and artifacts are governed.
- [ ] Verification results are tied to commit, build, release, and environment.
- [ ] Findings and exceptions have owners, decisions, expirations, and remediation evidence.
- [ ] Runtime checks, incident response readiness, and reassessment triggers are in place.
- [ ] Approvers can trace from risk to evidence and residual risk.

## 17. Knowledge self-check

**Scenario 1:** An application runs SAST, SCA, and DAST in CI, but has no negative authorization tests. Can we conclude it meets the goal of preventing cross-tenant access?

No. Those tools support certain checks but do not prove object- and tenant-level authorization logic is enforced across all critical access paths. You need a clear claim, endpoint inventory, authorization tests, and evidence from the actual release.

**Scenario 2:** The pipeline verified artifact A, but production deployed artifact B, which was rebuilt afterward. Does the evidence apply directly?

Insufficient basis. You must verify provenance, commit, dependencies, build configuration, and the deployed artifact. If the artifact differs from what was tested, evaluate the differences or re-verify per policy.

**Scenario 3:** A new CVE is disclosed in a dependency even though the software has not changed. Is this part of Secure SDLC?

Yes. Secure SDLC encompasses maintenance and vulnerability response. The team must determine affected scope, assess exploitability, prioritize remediation or mitigation, re-verify, and update risk records.

**Scenario 4:** A vulnerability has been fixed, but regression tests have not yet run. Should the finding be marked closed?

Not yet verified as remediated. You need evidence from re-running the exact scenario, checking sibling paths with the same root cause, and recording the applicable release.

## 18. Conclusion

Secure SDLC embeds security into every decision and activity of the software lifecycle. An effective program starts from risks and measurable requirements, designs controls at the right boundaries, implements and tests purposefully, secures the supply chain and pipeline, and continues monitoring and resolving findings in production.

For **security assurance**, the decisive value lies in **provability**: every security claim must carry a defined scope, argument, version-bound evidence, explicitly stated limitations, and residual risk decisions. Teams must re-verify whenever code, architecture, dependencies, policies, or environments change.

**Secure SDLC does not end when software ships; it is how an organization sustains justified confidence in software security throughout its lifetime.**
