# Security Baseline: Establishing, Verifying, and Maintaining Minimum Control Levels

## 1. What is a security baseline?

A **security baseline** is an **approved minimum set** of requirements and control states for a defined type of system, asset, environment, or configuration. It answers two questions: **what must hold true at a minimum** and **what evidence is needed to confirm it holds true**.

In the **Security standard** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a baseline bridges **security objectives**, **risk assessment**, **security controls**, and **security assurance**. A statement like "the service must be securely configured" is insufficient for testing or auditing. A baseline turns it into concrete criteria: "administrative endpoints must not be publicly exposed outside approved scope", "credentials must not reside in source code", "application runtime account permissions follow least privilege", and "all exceptions have an owner and expiration date."

Example: a learning platform written in Java/Spring Boot has `user-service`, `submission-service`, and `grade-service`. Operations needs a common baseline for backend services, while imposing stricter requirements on the grade-modification service because it affects the **integrity** of academic records. A common baseline keeps services from missing foundational conditions; **risk-based profiles** add controls tailored to critical data, permissions, and operations.

**A baseline does not by itself prove a system is secure.** It defines the target standard. Whether it is met must be verified through **config reviews, code reviews, testing, audits, and operational evidence** within a specific scope, version, and point in time.

### Learning outcomes

After this lesson, learners can:

1. Distinguish a security baseline from policies, standards, hardening guides, configuration baselines, and certifications.
2. Build baselines based on **assets, objectives, risks, obligations, and scope** rather than applying mechanical checklists.
3. Write **testable** security criteria with owners, assessment methods, evidence, and exception mechanisms.
4. Design baselines for Java/Spring Boot applications and dependencies across IAM, network, database, CI/CD, cloud, and logging.
5. Assess **compliance, effectiveness, coverage, and evidence freshness**, and handle findings/outstanding risks.
6. Organize versioning, configuration drift handling, automated checks, and continuous assurance in the SDLC.

> **Evidence-backed statement:** "Within the scope of release R and production environment E, controls BSL-01…BSL-12 were assessed using the listed methods and evidence; 10 passed, 1 failed, and 1 is not applicable with justification. Because BSL-07 is a blocking condition, release baseline compliance cannot yet be declared." Do not collapse all statuses into a label like "system is 92% secure."

## 2. Distinguishing policy, standard, baseline, hardening, and control

These concepts are related yet address different layers of the problem.

| Concept | Function | Example | Not synonymous with |
| --- | --- | --- | --- |
| **Security policy** | Establishes principles, objectives, responsibilities, and commitments at the organizational level. | "Student information must be protected against unauthorized access." | A specific configuration value. |
| **Security standard** | Sets mandatory requirements applicable to a defined scope. | "APIs processing sensitive data must authenticate and authorize server-side." | Optional guidance. |
| **Security baseline** | Set of **minimum values/conditions** locked in for a system category or environment. | "Production backend profile must have TLS, appropriate audit logs, no hard-coded secrets, and restricted actuators." | Evidence that configuration is correct. |
| **Hardening guide** | Detailed execution instructions to reduce attack surface. | Steps to disable unnecessary services, configure OS/containers, restrict permissions. | Approval criteria applied verbatim to every system. |
| **Security control** | Measure that prevents, detects, corrects, or limits risk consequences. | Backend object-level authorization; network policy; secret manager. | An audit metric needing no verification. |
| **Configuration baseline** | Established and change-managed configuration state of a component/system. | OS, Kubernetes workload, and Spring profile configuration set at release X. | The organization's entire security policy. |
| **Evidence/assessment** | Result of checking a criterion at a clear scope and time. | IAM policy snapshot, unauthorized-access test, configuration scan result. | The baseline itself. |

A **security baseline** typically includes **configuration settings** but is not limited to settings. It may include technical or procedural requirements such as periodic access reviews, data recovery tests, risk-based CVE remediation, or proof that account recovery flows cannot be bypassed. Meanwhile, a **configuration baseline** is a configuration state management concept; a stable configuration containing a flaw can still be a configuration baseline while **failing the security baseline**.

### A layered example

| Layer | Sample statement |
| --- | --- |
| Policy | "Only authorized persons may modify exam grades." |
| Standard | "Every grade update path must check permissions by record, role, and valid assignment." |
| Baseline for `grade-service` | "Every write route, batch import, and admin override must have an authorization check and corresponding negative test; no unapproved bypass paths." |
| Implementation | `gradeService.updateGrade(...)` invokes a policy checking assignment prior to saving. |
| Assessment | Test of teacher A editing class B's grade is rejected; database unchanged; batch/import paths reviewed. |
| Evidence | Build-linked test report, route inventory, code review, config snapshot, and finding/decision record. |

Key point: a well-defined baseline turns a "pass" conclusion into **a conclusion backed by criteria and evidence**, rather than an operator's intuition.

## 3. What problems does a baseline solve?

Without a shared baseline, each team may choose configurations out of habit. Two services handling the same student data might differ across TLS, logging, database privileges, dependency updates, error responses, actuators, cloud IAM, and data retention. Unexplained differences easily turn into **configuration drift** and assurance gaps.

Baselines help provide:

- **Consistency:** setting minimum conditions across systems of the same type.
- **Measurability:** establishing pass/fail criteria instead of vague requirements like "configured securely enough."
- **Accountability:** each requirement has a control owner, assessor, risk owner, and escalation path.
- **Risk-based prioritization:** choosing controls effective against real assets, data flows, and threat scenarios.
- **Automation:** turning checkable requirements into configuration checks in CI/CD or runtime.
- **Auditing and traceability:** linking policies, standards, baselines, controls, findings, exceptions, and evidence.
- **Change management:** detecting when deployments or providers invalidate initial assumptions.

However, baselines have **limitations**: they cannot anticipate every business-logic vulnerability; a system passing all configuration checks can still harbor BOLA/IDOR in APIs, inconsistent transactions, data loss due to design flaws, or abused privileges. Therefore, a baseline is the **floor**, not the ceiling, of security assurance.

## 4. Choosing the right scope and baseline profiles

Do not apply an identical set of settings to a static website, a public API, an internal app, a privileged control-plane system, and a sensitive transaction workload. Identify **assets, architecture, environment, data, impact, and responsibility model** before selecting a profile.

| Dimension | Questions to resolve | Example |
| --- | --- | --- |
| **Component type** | OS, container image, Kubernetes workload, database, API, CI pipeline, or IAM? | `submission-service` runs in containers on Kubernetes. |
| **Environment** | How do development, test, staging, and production differ in access/data? | Production stores real exams; staging uses synthetic data only. |
| **Data** | How critical are confidentiality, integrity, availability, and privacy? | Submissions, exam grades, and identifying information. |
| **Exposure** | Public Internet, internal VPC, service-to-service, management network? | API is accessible over the Internet via gateway. |
| **Privileges** | What permissions does the service account have on DB, buckets, KMS, and production? | Service reads only authorized submission objects. |
| **Business criticality** | What consequences result from disruption or tampering? | Inability to submit exams before the exam closes. |
| **Third-party/shared responsibility** | What does the provider control vs. what must the organization configure? | Cloud manages infrastructure; organization manages IAM and bucket policies. |
| **Obligations** | Which contracts, internal standards, laws, and audit requirements apply? | Personal data rules, evidence retention, and notifications. |
| **Technology version** | Which Spring Boot, JDK, DB, OS, or cloud versions are valid for the settings? | Settings renamed or deprecated after upgrades. |

### Example three-layer profile

1. **Common baseline:** applies to all organization-managed workloads: ownership, dependency inventory, secret handling, appropriate logging, vulnerability triage, data-aligned backups.
2. **Technology baseline:** for Java/Spring Boot, Linux/containers, Kubernetes, PostgreSQL, ingress, cloud IAM; settings must be **version-compatible**.
3. **Risk-based overlay:** adds controls for student-data systems, grade modification, admin accounts, payments, or real-time exams, such as per-object authorization verification and RTO/RPO-compliant restores.

Layers can complement each other. An "advanced" profile should not be seen as permission to drop foundational conditions without rationale and approval.

### Distinguishing applicability from exceptions

- **Applicable:** the control applies because the component is in scope and has a relevant risk path.
- **Not applicable (N/A):** the control **has no applicable subject**, e.g., session cookie rules for a pure machine-to-machine service using bearer tokens and **no session cookies**. Rationale and scoping evidence must be recorded.
- **Exception/waiver:** the control **applies but is not yet met**, granted conditional approval. Must record risk owner, deadline, compensating controls, and plan.

Never relabel a FAILing control as N/A merely to boost pass rates.

## 5. Building a baseline from objectives and risks

A good baseline does not start by copying thousands of items from a benchmark. An effective approach is **selecting and tailoring** based on risks, obligations, technology, and required assurance levels.

### Eight-step process

1. **Define the subject:** specify product scope, components, environments, versions, actors, and data.
2. **Identify security objectives:** e.g., "no exam file exposure", "no unauthorized grade modification", "recover submissions on time."
3. **Build risk scenarios:** threats, weaknesses, impact paths, consequences, and existing controls; use risk assessment and threat modeling.
4. **Gather requirement sources:** policies, mandatory obligations, security requirements, benchmarks/standards, and relevant incident learnings.
5. **Select/tailor controls:** decide applicability conditions, minimum levels, high-risk overlays, and verification approaches.
6. **Write assessable criteria:** each control has an ID, scope, PASS/FAIL conditions, owner, evidence generation method, and escalation thresholds.
7. **Approve the baseline:** standard owner alongside risk/security and system owners confirm the version and exception handling.
8. **Operationalize:** IaC, templates, CI/CD, config assessments, audits, runtime monitoring, and reassessment.

```mermaid
flowchart TD
  A["Business objectives and assets"] --> B["Threat model / risk assessment"]
  B --> C["Policies, obligations, standards, benchmarks"]
  C --> D["Select and tailor baseline by technology/risk"]
  D --> E["Verification criteria + ownership + evidence"]
  E --> F["Approve baseline version"]
  F --> G["Implement via code, IaC, IAM, platform"]
  G --> H["Test, assess, store evidence"]
  H --> I{"Mandatory conditions met?"}
  I -- "No" --> J["Finding / remediation / authorized exception"]
  J --> G
  I -- "Yes" --> K["Scoped release decision"]
  K --> L["Drift detection and continuous monitoring"]
  L --> B
```

### Tailoring is not "dropping inconvenient conditions"

Valid tailoring is **adjusting requirements to match architecture and risk**. Examples:

- System does not manage local passwords and uses an IdP: do not force local password-hashing settings in the app, but enforce **SSO integration, token validation, MFA at the IdP, and shared responsibility**.
- API handles only bearer tokens without cookies: `SameSite` rules for **session cookies** may be N/A, yet token handling, credential-appropriate CSRF defenses, CORS, and authorization still require examination.
- A public health endpoint returning minimal status for monitoring may be permitted by design; that does not mean exposing all management endpoints to the Internet.
- A service runs on a managed database: the provider operates some infrastructure controls; the organization still checks **database roles, encryption settings, network access, backups, and restores** within its own responsibility.

Every tailoring adjustment must have **rationale, scope, evidence, and an approver** so assessors do not misinterpret a gap as compliance.

## 6. How to describe an assessable baseline condition

A sentence like "the system uses strong encryption" is too vague: it fails to state where encryption applies, who manages keys, what passes, and how to test. Write baselines as **verifiable records**:

| Field | Meaning | Example |
| --- | --- | --- |
| **Control ID** | Stable identifier for traceability. | `BSL-API-04` |
| **Requirement/claim** | Condition that must hold true. | "Only approved management routes may be accessed from designated networks." |
| **Applicability** | Workload type, environment, version, component. | Production Spring Boot with Actuator. |
| **Rationale/risk** | Why the control exists; threat scenario. | Administrative info leakage, abuse of sensitive endpoints. |
| **Expected configuration/behavior** | Concrete verification conditions. | Exposure includes only an approved allowlist; remaining endpoints are unreachable without authorization. |
| **Implementation owner** | Who configures and maintains effectiveness. | Backend + platform team. |
| **Assessment method** | Test, inspect, interview, runtime observation, or combination. | Config review + ingress request tests + IAM/network checks. |
| **Evidence** | Artifact, performer/tool, build, timestamp, environment. | `EVD-ACTUATOR-R42` |
| **Severity/gate** | Does FAIL block release or require SLA-bound remediation? | "Block release if sensitive management endpoint is publicly exposed." |
| **Exception/review** | Who approves, duration, what changes invalidate evidence? | Risk owner, bounded expiration, recheck on ingress changes. |

### Pass/fail statement template

**Unverifiable:** "Service must harden Actuator."

**Verifiable:** "For all production Spring Boot workloads with Actuator enabled, only endpoints approved in the inventory may be accessible per network and authorization policies. Testing via ingress and internal paths with authorized and unauthorized principals must confirm sensitive endpoints are unreachable outside scope; results tie to build, configuration, and environment."

This condition measures **more than just** `management.endpoints.web.exposure.include`: firewalls/ingress, proxy routes, security filters, and runtime configuration can make actual behavior differ from the intended config file.

## 7. Control groups commonly found in application baselines

For Java/Spring Boot and backend APIs, a pragmatic baseline usually covers:

| Group | Core requirement | Example evidence |
| --- | --- | --- |
| **Identity & authentication** | Protocol-compliant token/session verification, risk-based MFA for admins, trusted service identities. | Security configs, negative auth tests, IAM reviews. |
| **Authorization** | Server-side **resource/tenant/role** checks on all read/write paths. | Unauthorized-access tests, route inventory, code reviews. |
| **Session/cookie/token** | Cookie flags when cookies exist, token lifecycle, appropriate logout/revocation. | Response headers, session tests, configs. |
| **Input/output handling** | Business validation, injection defenses, output encoding, file upload restrictions. | API tests, SAST/DAST triage, code reviews. |
| **Errors & diagnostics** | Never return stack traces, secrets, or internal configs to clients. | Error-response tests, redacted sample logs. |
| **Actuator/management** | Management endpoints restricted in exposure and permissions. | Ingress tests, route configs, auth tests. |
| **Transport security** | Appropriate TLS and trust chains for connections carrying sensitive data/credentials. | Gateway/TLS configs, end-to-end tests. |
| **Secret management** | No hard-coded secrets; proper access grants and rotation. | Secret scanning, secrets-store access reviews. |
| **Dependencies** | SBOM/inventory maintained, updates and vulnerability triage by risk. | Dependency reports, vulnerability finding decisions. |
| **Audit/observability** | Log required security events; do not log tokens/passwords/unauthorized sensitive data. | Event tests, log redaction, retention policies. |
| **Resilience** | Context-appropriate timeouts/retries/circuit-breaking; recovery per RTO/RPO. | Failure tests, restore exercises, operational dashboards. |

**Object-level authorization** is especially important for learning platforms: a teacher with `TEACHER` role is not automatically allowed to modify grades for every class; a student with `STUDENT` role must not download another student's submission. Good HTTP security config **does not replace** per-object policy checks.

### A baseline is not a single library configuration

One cannot simply add the Spring Security dependency and conclude IAM, authorization, TLS, secret handling, and session controls are met. You must assess **what the application actually does**, including batch jobs, message consumers, admin tools, legacy APIs, data migrations, and third-party call paths.

## 8. Infrastructure, container, and cloud baselines

An application with sound code can still leak data if its runtime environment is misconfigured. Thus baselines need profiles for OS, images, container orchestration, networks, databases, cloud IAM, and providers.

### 8.1. OS and container runtime

- Use images and packages from trusted sources with managed versions; avoid unnecessary components that expand attack surface.
- Run processes with **least privilege**, preferring non-root where architecture permits; restrict privileged containers, host namespaces, and mounting sensitive sockets/volumes.
- Configure filesystems, capabilities, resource limits, and runtime protections according to application traits.
- Do not bake long-lived credentials into Docker images, public manifests, or environment variables dumped to unauthorized places.
- Control dependency updates/pinning, SBOMs, and artifact integrity per release workflow.

A rule like "all containers must have a read-only filesystem" may need adjustment if a workload requires a temp directory. Rather than dropping the control entirely, keep the main filesystem read-only and mount a **defined, bounded, owned writable temp directory** if appropriate. Document the decision and verify write paths.

### 8.2. Network and service-to-service

- Open only ports and connection paths needed for business; manage ingress/egress by service and environment.
- Keep management, metrics, and database paths non-public.
- Use TLS/mTLS or transport protections suited to trust boundaries, identities, and threat model.
- Assess risks when service meshes, gateways, proxies, or load balancers perform TLS termination; backend services must not automatically treat downstream paths as unconditionally trusted.
- Verify **effective network access**, not just rules written in IaC files.

### 8.3. Cloud IAM, managed services, and third parties

| Component | Example baseline condition | What to verify |
| --- | --- | --- |
| **Cloud IAM** | Least privilege, per-workload identities, privileged access reviews. | Effective permissions, trust relationships, service-account bindings. |
| **Object storage** | Non-public outside approved use cases; appropriate encryption, retention, and URL scoping. | Bucket policies, ACLs, signed URL tests, provider settings. |
| **Database** | Connections only from required sources, app roles without superuser rights, target-aligned backup/recovery. | DB grants, network controls, restore exercises. |
| **Secrets/KMS** | Key read/write permissions, rotation, auditing, and lifecycle management by risk. | IAM policies, key inventory, key-access logs. |
| **Cloud logging** | Collect and protect critical events; do not expose data/credentials beyond purpose. | Logging coverage, retention, and access reviews. |
| **Managed IdP** | MFA, account lifecycle, logs, and token policies within customer scope. | Tenant configuration, provider assurance, and integration tests. |

**Shared responsibility:** Providers may secure underlying infrastructure within service scope, yet the consuming organization remains responsible for configuring tenants, access rights, secrets, and integrations on its side. A provider's ISO/SOC 2 report **does not prove** every customer-side control is properly enabled.

## 9. Data, backup, logging, and resilience baselines

A learning platform handles submissions, grades, and personal data. These goals cannot be covered purely by Spring Boot settings.

| Objective | Baseline considerations | Evidence |
| --- | --- | --- |
| **Confidentiality** | Data classification, access checks, appropriate encryption at rest/in transit, eliminating redundant copies. | Data flows, access tests, encryption configs, export path reviews. |
| **Integrity** | Controls on modifications, versioning, or appropriate auditing for exam grades/submissions. | Negative tests, data assertions, change/audit logs. |
| **Availability** | Backups, restores, business-driven RTO/RPO, resilience against data corruption. | Restore exercises on dummy/authorized data, measured RTO/RPO pass/fail reports. |
| **Privacy** | Data minimization, retention, purpose-bound access, expiration handling. | Retention rules, access reviews, purge tests and evidence. |
| **Accountability** | Log who performed sensitive actions, on which object, when, and with what outcome. | Audit event tests, log integrity/access reviews. |
| **Investigatability** | Correlation IDs, time synchronization, bounded evidence retention. | Incident tabletops, log coverage, and retention windows. |

**Do not confuse availability with uptime:** Cloud storage with a high uptime SLA does not by itself prove the platform can **recover recorded exams** when metadata, versions, or permissions break. **End-to-end** recovery must be tested against approved RTO/RPO.

**Do not log secrets:** Passwords, reset tokens, API keys, bearer tokens, or privileged signed URLs must not appear in logs, tickets, or telemetry in violation of data protection principles. Audits need sufficient identifiers to investigate while restricting viewing access and handling of personal data.

## 10. Supply chain and CI/CD baselines

In continuous delivery, **a pipeline authorized to ship code or config to production** is part of the attack surface. An application baseline measuring only runtime while ignoring build/release can let unauthorized changes slip through.

| Item | Minimum considerations | Example evidence |
| --- | --- | --- |
| **Source control** | Least-privilege repo rights, reviews on sensitive branches, traceable change history. | Branch protection settings, access reviews. |
| **Build dependencies** | Appropriate version locking/pinning, package source governance, applicable CVE triage. | Lockfiles/manifests, SBOMs, SCA reports and decisions. |
| **Build environment** | Runners/agents do not hold production rights by default; secrets scoped by time/purpose. | Pipeline IAM, runner isolation reviews. |
| **Artifact integrity** | Artifacts identified, stored, and verified for provenance/integrity per policy. | Digests, provenance/attestations where applicable, deploy records. |
| **Secret scanning** | Prohibit live credentials from entering repos or public artifacts. | Scan results, remediation, and rotation records. |
| **Deployment approvals** | Authorized release and emergency procedures; controlled config changes. | Release approvals, change tickets, deployment logs. |
| **Baseline gates** | Mandatory FAILs block or enter an authorized exception workflow. | Policy-as-code reports, exception references, and release decisions. |
| **Post-deploy verification** | Confirm actual runtime/ingress/IAM states match expectations. | Runtime config scans, smoke/security tests. |

Avoid using **CVE counts** as the sole metric. A high-severity CVE unexploitable in a given context requires different evaluation than a reproducible business-permission flaw. Conversely, do not cite "no known exploit" to ignore vulnerabilities when information is lacking or obligations mandate action.

## 11. Sample baseline matrix for a Spring Boot API

This table is an **internal lesson example**, not a verbatim copy of CIS, NIST, ISO, or OWASP. Adoption must reflect service type, threat model, risk criteria, and actual technology version guidance.

| ID | Baseline condition | Scope/applicability | Verification method | Evidence and owner |
| --- | --- | --- | --- | --- |
| **BSL-01** | Has owner, data classification, architecture, and dependency inventory. | All production services. | Inspect inventory and reconcile with implementation. | CMDB/data-flow/asset records; service owner. |
| **BSL-02** | Sensitive endpoints authenticated; service verifies token/session per protocol. | APIs receiving requests from users/other services. | Negative auth tests; review token config. | Test reports/IAM reviews; app + IAM owner. |
| **BSL-03** | Authorization checked by object/tenant/role on relevant data paths. | Services holding permissioned data. | Unauthorized API tests + DB invariants + route reviews. | Security test matrix; app owner. |
| **BSL-04** | Management endpoints restricted in exposure/authorization/network. | Spring Boot with Actuator. | Inspect config and probe paths via ingress. | Endpoint access report; platform owner. |
| **BSL-05** | Secrets/credentials not hard-coded or leaked in logs; least-privilege secrets-store access. | All workloads with secrets. | Secret scans, IAM/config reviews, log tests. | Scans + access reviews; platform/SRE. |
| **BSL-06** | Network/TLS aligned with trust boundaries and approved protocol baseline. | Channels carrying sensitive credentials/data. | TLS endpoint tests, path/ingress reviews. | Config/protocol evidence; network owner. |
| **BSL-07** | Runtime workload holds no excessive privileges; image/host/container security applied. | Container/VM workloads. | Config scans, effective permission checks. | IaC and runtime scans; platform owner. |
| **BSL-08** | Database and storage restrict access, with target-aligned backup/restore. | Workloads storing critical data. | Permission reviews + restore exercises. | DB grants, restore reports; data/platform owner. |
| **BSL-09** | No stack traces/secrets returned; sensitive data logging controlled. | Public/internal APIs with critical info. | Error-path tests + log reviews. | HTTP/test reports, log evidence; app/SRE. |
| **BSL-10** | Dependency/vulnerability inventory reviewed; findings have risk treatment. | Workloads with packages/dependencies. | SBOM/SCA reviews and remediation status. | SCA output + risk decisions; app/sec owner. |
| **BSL-11** | Build/release protects source, artifacts, and deployment credentials. | All production deployments. | CI policy reviews, artifact/release traces. | Pipeline evidence; DevSecOps owner. |
| **BSL-12** | Auditing of sensitive actions has owner, retention, and response process. | Flows requiring accountability. | Audit event tests, log-access reviews. | Tests + runtime samples; app/SOC owner. |
| **BSL-13** | Reassessment strategy exists when configs, APIs, dependencies, or risks change. | All production services. | Review change workflows/drift alerts. | Change assessment records; service owner. |

### Assigning severity rather than scoring everything equally

For `grade-service`, `BSL-03` must be a **blocking control** if evidence shows a teacher in class A can edit class B's grades. A documentation tag flaw on `BSL-01` may need completion without necessarily carrying the same consequence. Remediation priority and release gates must rely on **risk, mandatory status, and approved thresholds**, rather than letting scanner-assigned weights dictate governance decisions.

### Requirement vs. implementation detail

A control like `BSL-06` requires **channels protected across trust boundaries**. If TLS terminates at ingress rather than inside Spring Boot, one cannot conclude FAIL solely because `server.ssl.*` is absent in `application.yml`. You must evaluate the **HTTPS flow to ingress, ingress-to-service path, network trust, and encryption policy** within architectural scope.

Similarly, `server.servlet.session.cookie.secure` matters when the app **uses session cookies**. A pure bearer-token API may be N/A for that setting while still requiring token protection on the client and in transit.

## 12. Example configuration baseline in Spring Boot

Suppose `submission-service` runs behind an approved TLS-terminating ingress, uses Spring Boot Actuator for monitoring, and **uses session cookies** for certain UI flows. Part of the configuration baseline might look like:

```yaml
# application-prod.yml (illustrative; verify against actual Spring Boot version)
server:
  error:
    include-message: never
    include-stacktrace: never
    include-exception: false
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax  # Policy requires reviewing threat model / login flows

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never

spring:
  jpa:
    open-in-view: false
```

### What this YAML achieves and what it does not

- `server.error.*` aims to reduce detailed error info returned to clients; you still must **test custom exception handlers**, API error formats, logging, and error pages to verify no secrets leak.
- Session cookie attributes apply only to **cookies managed by the app/server** under the corresponding config and framework. If the system uses bearer tokens or proxy-set cookies, check the right place.
- `same-site: lax` is a **configuration example**, not a universal answer for every OAuth flow, cross-site integration, or CSRF threat model. Some systems require a different policy or extra measures; `SameSite` does not fully replace CSRF protection.
- `management.endpoints.web.exposure.include` narrows Actuator HTTP endpoints exposed by config, yet **does not restrict network access or authentication**. Ingress, Spring Security, and internal paths must be protected per scope; even `info`/`health` must not publish sensitive data.
- `show-details: never` reduces detailed health output, yet actual responses and custom health contributors/endpoints still need inspection.
- `spring.jpa.open-in-view: false` is an architectural choice reducing persistence-context coupling in web requests, **not a security control replacing authorization**; include it in a baseline only after assessing application impact.
- The configuration above **cannot** prove TLS, secret storage, object-level authorization, least-privilege IAM, backups, or scanning are satisfied. Those controls reside in service code, proxies, platforms, or providers.

### Example behavioral assessment beyond reading files

Suppose an app uses cookie sessions. To prove `BSL-09` and session-related items:

1. Send controlled error-triggering requests through the **actual ingress path**, verifying responses return no exception classes, stack traces, or secrets.
2. Log in via the session flow, read `Set-Cookie` headers, and verify `Secure`, `HttpOnly`, and approved `SameSite` policies; evaluate CORS/CSRF where relevant.
3. Call `/actuator/health` and management endpoints **inside and outside allowed zones**; verify no info leaks and unauthorized access to sensitive endpoints fails.
4. Inspect runtime deployment settings to detect profiles, environment variables, command-line args, or config servers **overriding** file values.
5. Record build/version, environment, URL paths, tools, timestamps, and reproducible results; do not store real session cookies in public evidence.

**Warning:** An integration test using only `MockMvc` can verify behavior at the application layer, yet **does not replace** verifying TLS/ingress/network policies in the deployed environment.

## 13. Baseline as Code: turning rules into automated checks

**Baseline as Code / Policy as Code** represents checkable requirements as machine-readable configurations or rules. The goal is early violation detection, reproducible assessment, and consistent evidence generation.

### 13.1. Describing baselines with ID-tagged metadata

Example internal record not bound to any specific inspection tool:

```yaml
baseline:
  id: BASE-SPRING-PROD
  version: "2026.1-example"
  ownerRole: application-security-standard-owner
  scope:
    runtime: spring-boot
    environment: production
    technologyVersion: "<approved-version-range>"
  controls:
    - id: BSL-04
      title: "Restrict management endpoints"
      applicability: "Spring Boot with Actuator enabled"
      requirement: >-
        Only approved management endpoints may be accessed
        through approved network paths and identities.
      assessmentMethods:
        - inspect-effective-configuration
        - probe-allowed-and-denied-network-paths
      mandatoryGate: true
      controlOwnerRole: platform-owner
      evidenceRequired:
        - "actuator-route-inventory"
        - "management-access-test-report"
    - id: BSL-09
      title: "Do not expose sensitive diagnostics"
      applicability: "HTTP API"
      requirement: "Error responses must not contain stack traces or secrets."
      assessmentMethods:
        - api-error-negative-tests
        - application-log-redaction-review
      mandatoryGate: true
      controlOwnerRole: backend-owner
      evidenceRequired:
        - "error-response-test-report"
        - "log-redaction-assessment"
```

This is an **illustrative schema** for baseline management logic, not a file directly accepted by Spring Boot, CIS, NIST, or a specific policy engine. When implementing, engineering teams must build a **rule mapping** from these conditions to suitable tools (tests, IaC scanners, posture management, OPA/Gatekeeper/Kyverno, or managed assessment scripts).

### 13.2. Checking Spring Boot properties in tests

An application-context test can catch **certain property values**:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

@SpringBootTest(properties = "spring.profiles.active=prod")
class SecurityBaselinePropertiesTest {

    @Autowired
    Environment environment;

    @Test
    void diagnosticsAreNotConfiguredForVerboseResponses() {
        assertThat(environment.getProperty("server.error.include-stacktrace"))
            .isEqualTo("never");
        assertThat(environment.getProperty("server.error.include-message"))
            .isEqualTo("never");
    }

    @Test
    void healthDetailsAreNotConfiguredForPublicDisclosure() {
        assertThat(environment.getProperty("management.endpoint.health.show-details"))
            .isEqualTo("never");
    }
}
```

**Important limitation:** This test checks only **property values in the test application context**. It does not guarantee all error responses omit stack traces, all management endpoints are protected, or production uses the exact same configuration. You must add **behavior tests**, verify security filter effectiveness, and inspect **effective deployment configuration**. Also, do not blindly run the `prod` profile in tests with real data or secrets; use safe test configurations and data capable of verifying equivalent parameters.

### 13.3. Checking policies at multiple points

| Layer | Automated check point | Note |
| --- | --- | --- |
| **Repository/PR** | Secret scanning, IaC static analysis, baseline config files, code tests. | Shows declared state only; runtime may differ. |
| **Build** | SCA/SBOM, artifact validation, unit/integration tests. | Misses actual network and IAM errors without suitable tests. |
| **Deploy/admission** | Policy engine checks manifests/containers/namespaces before admitting workloads. | Distinguish policy versions, exceptions, and bypass potential. |
| **Post-deploy** | Config posture scans, endpoint probing, effective IAM/network tests. | Must use safe permissions/limits to avoid impacting production. |
| **Operations** | Drift detectors, vulnerability advisories, access reviews, backup restore exercises. | Events/logs only matter when coverage and response processes suffice. |

The principle is **shift-left without abandoning shift-right**: catch errors early in PR/CI and verify real state post-deployment.

## 14. Baseline assessment methods and evidence quality

A baseline can be assessed using three common method groups:

| Method | Purpose | Example |
| --- | --- | --- |
| **Examine/Inspect** | Review records, configs, code, policies, permissions, and docs. | Inspect IAM policies, Actuator config, dependency inventory. |
| **Test** | Controlled interaction to observe whether a control operates per criteria. | Call unauthorized endpoint; verify DB unchanged; probe management port. |
| **Interview/Observe** | Understand processes, responsibilities, and operational effectiveness; verify reality. | Interview SREs on restores; observe secret rotation procedures. |

No single method always suffices alone. **Examine** shows an intended configuration; **test** can uncover bypasses; **observe** helps assess whether controls are sustained.

### What makes good evidence?

| Evidence attribute | Check question |
| --- | --- |
| **Relevance** | Does the artifact map directly to the requirement, control, workload, and risk being proven? |
| **Scope** | Does the result belong to production or staging, which service, region/tenant, build/config? |
| **Authenticity** | How are evidence source, creator/tool, trustworthiness, and integrity assured? |
| **Completeness/coverage** | Do tests include critical API paths, identities, and high-risk scenarios? |
| **Repeatability** | Can another party re-run the check using managed methods and test data? |
| **Freshness** | Does evidence still match the current release, configuration, and threat model? |
| **Independence** | For critical controls, is independent review or assessment required? |
| **Limitations** | Are N/A items, assumptions, untested bypasses, scope exclusions, and uncertainties stated? |

A report saying only "95% hardening passed" while omitting conditions, scope, evidence, and blocking findings is **insufficient** to conclude the system meets the required security baseline.

### Depth and breadth of coverage

Baseline assessments may need to verify:

- **Coverage breadth:** enough components, accounts, endpoints, environments, inbound/outbound paths?
- **Depth:** merely reading configs, or testing behavior, inspecting logs, querying permissions, and verifying runtime?
- **Reliability:** does the tool support the exact version, do rules suffer false positives/negatives, was output triaged by someone who knows the system?
- **Independence:** do high-risk controls require review by someone outside the implementing team?

Especially for authorization and recovery, configuration scans cannot replace **negative business-scenario testing**.

## 15. Handling PASS, FAIL, N/A, EXCEPTION, and NOT VERIFIED

A baseline sheet should not be just an on/off checkbox. At minimum, distinguish:

| Status | Meaning | Action |
| --- | --- | --- |
| **PASS** | Current evidence satisfies **criteria** within the declared scope. | Record evidence, timestamp, limitations, and reassessment triggers. |
| **FAIL** | Evidence shows a mandatory condition is unmet. | Open finding, assess risk, and plan remediation. |
| **NOT VERIFIED** | Insufficient or unsuitable evidence. | Gather further assessment; do not self-mark PASS. |
| **N/A** | Condition does not apply per scope criteria with verifiable justification. | Record justification and reviewer; revisit when technology/scope changes. |
| **EXCEPTION / ACCEPTED GAP** | Condition applies yet is unmet, with an appropriate exception decision. | Keep gap status; record owner, risk, expiry, compensating controls, and monitoring. |

**A valid exception does not turn FAIL into PASS.** If a control is mandatory by law, contract, or a non-waivable policy, follow the corresponding handling/escalation workflow; a risk owner cannot waive that obligation merely by signing off.

### Why average scores must not drive conclusions

Suppose 12 controls are evaluated: 11 PASS, 1 FAIL. If the FAILing control is `BSL-03` and students can read each other's submissions, claiming "baseline passed 91.7%, approved for release" can violate security thresholds. Pass rates describe only partial **coverage/compliance**, not residual risk.

If metrics are reported, state clearly:

\[
\text{Pass rate} = \frac{\text{number of PASS controls}}{\text{number of assessed and applicable controls}}
\]

The denominator **excludes** verified N/A items; NOT VERIFIED and EXCEPTION may be reported separately per policy to avoid inflating numbers. Never treat this percentage as proof of "X% security." Release conclusions must rely on **mandatory gates, actual risk, and approval authority**.

## 16. End-to-end example: baseline for `grade-service`

### 16.1. Context and claim

Suppose the learning platform runs `grade-service` on Spring Boot. Assigned teachers may edit grades; students view only their own grades; grade updates must be traceable.

**Objective – OBJ-GRADE-01:** Exam grades are protected against unauthorized modification and all valid changes are traceable.

**Claim – CLAIM-GRADE-BASELINE:** Release X of `grade-service` in production meets the backend baseline and required permission, audit, and operational overlays supporting the objective above.

This is a **claim to be proven**, not an already-established conclusion.

### 16.2. Risk analysis and baseline selection

| Risk ID | Scenario | Priority baseline/control |
| --- | --- | --- |
| `RISK-GRADE-01` | Teacher A edits grades for class B because only role is checked, not class assignment. | `BSL-03` + object-level negative authorization tests. |
| `RISK-GRADE-02` | Sensitive Actuator endpoint exposed via ingress. | `BSL-04` + route/network testing. |
| `RISK-GRADE-03` | DB credentials or deploy keys reside in repo/logs. | `BSL-05/11` + secret scans/access reviews/rotation. |
| `RISK-GRADE-04` | Users reach production API over inadequately protected channels. | `BSL-06` + TLS and ingress assessments. |
| `RISK-GRADE-05` | Grades are modified without reliable auditing. | `BSL-12` + audit event tests, log permissions, and retention. |
| `RISK-GRADE-06` | Backups fail to restore grade tables or critical configs. | `BSL-08` + restore exercises and RTO/RPO checks. |

The scenario for `RISK-GRADE-01` can be stated as: *"When teacher A submits a grade ID belonging to class B via the update API, the backend checks `ROLE_TEACHER` but skips class assignment verification, modifying unauthorized data."* If reproducible via test, this is a **control finding**; if only a hypothesis, assessment is still required before concluding.

### 16.3. Testing critical control verification

Illustrative service logic:

```java
@Transactional
public void updateGrade(
        UUID submissionId,
        BigDecimal newScore,
        UUID authenticatedTeacherId) {
    Submission submission = submissionRepository.findById(submissionId)
        .orElseThrow(() -> new NotFoundException("Submission not found"));

    if (!teacherAssignmentPolicy.canEdit(
            authenticatedTeacherId, submission.getClassId())) {
        throw new AccessDeniedException("Not allowed to update grade");
    }

    gradePolicy.validateNewScore(submission, newScore);
    BigDecimal before = submission.getScore();
    submission.setScore(newScore);
    submissionRepository.save(submission);
    auditService.recordGradeChange(
        authenticatedTeacherId, submissionId, before, newScore);
}
```

**Assumptions:** The principal must come from server-side authentication; `teacherAssignmentPolicy` properly handles roles/tenants/delegation and business states; auditing ensures transaction-appropriate reliability; concurrent updates and batch/import flows require separate assessment. The code above is **not** a complete implementation or proof the control meets the baseline.

### 16.4. Assessment matrix for release X

| Control | Verification check | PASS criteria | Artifacts to retain |
| --- | --- | --- | --- |
| `BSL-03` | Teacher A edits class B grade; student calls write API; review batch/import. | Denied; **DB data unchanged**; all write paths check permissions. | Test matrix, route inventory, code review, build X. |
| `BSL-04` | Call sensitive Actuator over Internet and unauthorized internal paths. | Inaccessible without authorization; exposure matches allowlist. | Endpoint tests + ingress config. |
| `BSL-05` | Scan repo and check effective service account permissions. | No live credentials in source/logs; scope accurate. | Scan results + IAM review. |
| `BSL-06` | Test TLS at ingress and protected trust boundaries. | Meets protocol/identity policy; weak non-standard paths rejected. | TLS tests + network diagram/configs. |
| `BSL-08` | Restore submission/grade data via approved procedure. | Accurate data restored within target times. | Restore exercise record. |
| `BSL-12` | Test valid and unauthorized grade updates. | Audit logs actor, object, action, outcome, timestamp; no secrets leaked. | Audit tests/reports and retention evidence. |

**Example outcome:** suppose 5 controls PASS, while `BSL-03` FAILs because batch update allows editing grades outside the assigned class. The baseline **fails mandatory conditions** even though infrastructure settings pass. The team must apply the same authorization policy to batch, retest on the fixed build, assess any production impact, and update residual risk and the release decision. Never let pass percentages override a grade-integrity finding.

### 16.5. Traceability from risk to decision

```text
OBJ-GRADE-01  Exam grade integrity objective
  -> RISK-GRADE-01  Teacher edits grades outside assigned class
  -> REQ-GRADE-AUTHZ  Backend checks permissions by record/class
  -> BSL-03  Authorization baseline
  -> TC-GRADE-NEG-02 + TC-GRADE-BATCH-07  Assessment
  -> EVD-GRADE-BUILD-X  Evidence
  -> FIND-GRADE-04  Finding if verification fails
  -> REM-GRADE-04 + EVD-RETEST-X2  Remediation and retest
  -> DEC-GRADE-RELEASE  Decision by authorized authority
```

When adding a new endpoint `POST /grades/bulk-update`, traceability reveals that `RISK-GRADE-01`, the scope of `BSL-03`, and related tests/evidence must all be reassessed.

## 17. Configuration drift and continuous compliance

**Configuration drift** is divergence arising over time between **actual state** and the **approved baseline state**. Causes include manual edits, provider updates, deployments differing from manifests, added routes, broadened IAM policies, or library/OS version changes.

| Drift | Example | Potential security consequence |
| --- | --- | --- |
| **Application config** | Production enables verbose errors after a hotfix. | Exposes internal info / stack traces. |
| **Management exposure** | Actuator mapping broadened at ingress. | Out-of-scope access to operational endpoints. |
| **IAM** | Workload granted read access to entire bucket instead of one prefix. | Expands blast radius if credentials leak. |
| **Network** | Temporary rule opening DB port to all sources left behind. | Increases attack surface. |
| **Container** | New workload runs privileged or mounts host socket. | Increases container-escape risk. |
| **CI/CD** | Runner uses deploy token with overly broad scope. | Unauthorized production changes / incident propagation. |
| **Dependency** | New package pulled into build unreviewed. | Introduces unassessed CVEs and supply-chain risks. |

### Drift handling workflow

1. **Discover:** scan/observe runtime and collect effective configurations, not just Git.
2. **Compare:** reconcile against the baseline of the **exact version and scope**.
3. **Classify:** is the difference an approved change, N/A, deviation, false positive, or unknown finding?
4. **Assess risk:** assets, likelihood, impact, remaining controls, and urgency.
5. **Remediate or authorize exception:** roll back, fix IaC/code, adjust permissions, add controls, approve within authority.
6. **Retest:** verify actual configuration and behavior pass, not merely that a ticket was closed.
7. **Record:** attach evidence, owner, date, build/config, residual risk, and review triggers.

```mermaid
flowchart LR
  A["Approved baseline version"] --> C["Compare"]
  B["Observed effective state"] --> C
  C --> D{"Compliant / applicable?"}
  D -- "Yes" --> E["Evidence + monitoring"]
  D -- "No / unknown" --> F["Triage, risk and finding"]
  F --> G["Remediate or authorized exception"]
  G --> H["Retest observed state"]
  H --> C
  E --> B
```

**Automated drift remediation** can be helpful yet carries operational risk. For instance, an auto-remediation controller closing network access on a service hosting a live exam could cause an outage. Policy must decide which controls auto-remediate versus require approval and a rollback plan, plus impact monitoring.

## 18. Baseline versioning and change management

A baseline must be **an artifact managed like code or a controlled document**: with identifier, version, owner, approver, effective date, change log, and inter-version migration path.

### Situations requiring baseline updates

- Upgrades to Spring Boot/JDK, container runtimes, Kubernetes, databases, or cloud services altering configs and risks.
- Security incidents, pentest/audit findings, or threat modeling revealing baseline gaps.
- Updates to referenced standards/benchmarks or organizational obligations.
- Expansion of data types, privileged roles, tenants, regions, or providers.
- Discovery that baseline checks cause **false positives** or no longer fit the architecture.
- Introducing new controls with operational, cost, or user-experience impacts.

### Sample baseline lifecycle

| Stage | Activities | Evidence |
| --- | --- | --- |
| **Draft** | State objectives, scope, risk rationale, criteria sources, assessment plan. | Baseline proposal, stakeholder reviews. |
| **Review/tailor** | Assess technology impact, obligations, and feasibility. | Gap analysis, threat/risk reviews. |
| **Approve** | Lock version/owner/effective date/exception authority. | Approval record. |
| **Rollout** | Deploy templates, IaC, tests, IAM, and migration plans. | PRs, pipelines, deployment plans. |
| **Assess** | Measure pass criteria on in-scope systems and store evidence. | Compliance/assurance reports. |
| **Monitor** | Monitor drift, exceptions, vulnerabilities, and control failures. | Runtime reports, findings, KRIs. |
| **Revise/retire** | Update baseline with transition process and review old evidence. | Version diffs, migration decisions, review schedules. |

**Backward compatibility of evidence:** Passing baseline v1 does not automatically prove v2 if v2 adds controls or changes criteria. Conversely, wording-only edits with no technical impact may not require full retesting; base decisions on an **impact assessment**.

## 19. Exceptions, risk acceptance, and approval authority

Not every workload can satisfy all controls immediately when a baseline changes. However, **an exception is a bounded, accountable risk-governance decision**, not a way to rename FAIL to PASS.

### Required exception record fields

| Field | Content |
| --- | --- |
| **Exception ID / baseline version** | Exact unmet condition and baseline version. |
| **Scope** | System, workload, environment, tenant, data, owner, and timeframe. |
| **Gap/evidence** | Exact unmet requirement; config/test evidence; limitations. |
| **Risk scenario** | Threat actor/scenario, likelihood, impact, and residual risk. |
| **Compensating controls** | Temporary safeguards, effectiveness evidence, and limitations. |
| **Remediation** | Action, assignee, deadline, retest criteria. |
| **Approver/authority** | Risk owner or policy-designated authority. |
| **Effective/expiry** | Decision date, expiration date, revocation conditions. |
| **Monitoring/triggers** | KRIs and changes forcing reassessment. |

For example, a legacy service unable to run with a read-only root filesystem may receive temporary approval with a writable mount restricted to a defined path, sandboxing, and a time-bound refactoring plan. Yet **evidence of exploited unauthorized grade tampering** cannot be legitimized by an under-documented exception lacking accountability or violating non-waivable obligations.

### Accountability is not transferred by an "accepted" label

Third-party owners may coordinate vendor evidence. Engineering implements fixes. Security assessors verify. The **Risk owner** decides risk acceptance within authority. Product/release owners apply approved release gates. Independent audit may re-evaluate processes and results. Concentrating all powers in one person without cross-review weakens assurance.

## 20. Roles and RACI in baseline governance

RACI expresses who is **Responsible (R)** – executes, **Accountable (A)** – holds ultimate accountability under authority, **Consulted (C)**, and **Informed (I)**. This is an **illustrative matrix for software organizations**, not a legally binding authority chart.

| Activity | Security standard owner | Risk owner | Service owner | Platform/Engineering | Security assessor |
| --- | :---: | :---: | :---: | :---: | :---: |
| Author/maintain common baseline profiles | **A/R** | C | C | R | C |
| Define scope, apply/tailor for service | C | **A** | **R** | R | C |
| Implement configs and controls | C | I | **A** | **R** | C |
| Design verification methods | C | I | C | C | **A/R** |
| Execute assessments and log findings | I | I | C | C | **A/R** |
| Decide risk acceptance within authority | C | **A/R** | C | C | C |
| Execute remediation, supply retest evidence | C | I | **A** | **R** | C |
| Monitor drift and operate continuous controls | C | C | **A** | **R** | R |
| Approve common baseline versions | **A/R** | C | C | C | C |

In the **apply/tailor** row, the risk owner is ultimately accountable for risk choices, while the service owner/engineering performs the applicability analysis; if the organization wants the security standard owner to finalize all tailoring, **adjust the matrix to reflect delegated authority**. Release decisions may also involve product/release owners and compliance; do not treat this table as the complete workflow.

## 21. Tracking metrics and interpretation limits

KPIs/KRIs help track a baseline program but do not replace assessing actual security posture.

| Metric | Purpose | Cautions |
| --- | --- | --- |
| **% of workloads assigned an appropriate baseline/profile** | Spot "ungoverned" systems. | Having a profile does not mean assessed. |
| **Control coverage** by risk group | Know which controls have suitable assessments. | "Having tests" does not mean testing the right risk paths. |
| **PASS rate on applicable controls** | Observe compliance posture. | Do not merge NOT VERIFIED or EXCEPTION into PASS; never equate with % security. |
| **Unresolved critical/mandatory baseline failures** | Track blocking conditions and major exposures. | Consider impact, exposure, and obligations; small counts are not automatically safe. |
| **Mean time to remediate/retest** | Measure finding resolution efficiency. | A "fixed" ticket differs from "successfully retested." |
| **Exception count/age/expiry** | Prevent overdue waivers lacking owners. | Having an exception does not mean risk decreased. |
| **Configuration drift detection/closure** | Detect real state diverging from baseline. | Incomplete monitor coverage can report false "0 drift." |
| **Evidence freshness** | Check whether decisions rely on current builds/configs. | Being recent does not guarantee scope/quality. |
| **Post-deploy validation coverage** | Prove pipelines check more than declared files. | Must verify permissions, ingress, dependencies, and runtime properly. |

A clean dashboard can conceal a **batch route lacking authorization**. Reporting should pair metrics with **critical risk scenarios, open findings, and evidence uncertainties**.

## 22. Common mistakes

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| "Applying 100% of CIS benchmarks makes every system secure." | Some controls mismatch scope; business-logic flaws remain. | Tailor by risk and application; verify attack paths outside benchmarks. |
| "Having a compliant `application-prod.yml` means production passes." | Env vars, helm values, config servers, or runtime overrides differ. | Verify **effective config and behavior** post-deploy. |
| "Every service must use the exact same baseline." | Fails to address distinct risks; misapplies rules to different workloads. | Common + technology + risk overlays. |
| "System doesn't use cookies but lacks `SameSite`, so FAIL." | Misjudges applicability. | Justified N/A; assess tokens/sessions per real model. |
| "Spring Security is installed, so no IDOR exists." | Authentication does not replace object-level authorization. | Test role/tenant/object checks across all business paths. |
| "Actuator only exposes health/info, so no further review needed." | Metadata or management routes may leak via another proxy. | Review each endpoint, network, auth, and response. |
| "Non-root container is enough hardening." | Excess capabilities, secrets, volume mounts, and network reachability remain. | Check complete container profile and runtime permissions. |
| "Dependency scan shows zero CVEs, so baseline is fully met." | Misses IaC, authorization, incident/backup, and app logic. | Combine multiple assessment methods per control. |
| "N/A, exception, and PASS are the same status." | Distorts compliance reports, hides gaps. | Separate statuses and record rationale/approvals. |
| "11/12 controls PASS, so release is approved." | The lone FAILing control may be mandatory/critical. | Use gates and risk criteria, not mechanical averages. |
| "Provider certification covers all tenant configurations." | Misses customer-side IAM, data, and network responsibilities. | Shared responsibility and effective customer config. |
| "No drift alerts means no drift." | Detection coverage or logic may be missing. | Verify inventory, drift detectors, and independent validation samples. |

## 23. Case scenarios and guided answers

### Scenario 1 – Baseline requires TLS in app while TLS terminates at ingress

A Spring Boot service receives only internal HTTP behind a load balancer performing TLS termination. A static scanner marks FAIL because `server.ssl.enabled=true` is missing.

**Question:** Has the TLS control definitely failed?

**Guidance:** Cannot conclude yet. Read the **data-flow protection** requirement and trust boundaries: client → ingress, ingress → backend, inter-service identity, and internal threat model. If the standard requires end-to-end encryption, the internal hop must be addressed; if ingress TLS termination is approved, evaluate the effective architecture and tune the rule to avoid false positives. Do not mark PASS simply assuming "internal is safe."

### Scenario 2 – One critical item FAILs while many others PASS

`grade-service` passes image, secrets, network, and logging checks. Negative testing shows a teacher can edit another class's grades via a batch endpoint.

**Question:** Can we conclude "baseline passed" because over 90% of tests are green?

**Guidance:** No. This is a critical authorization control with verified violation evidence. Open a finding, assess risk, fix/restrict the feature, and retest on the fixed build. Release decisions follow gates and authority, not average percentages.

### Scenario 3 – Stale evidence

Last month's assessment passed. This week the team modified ingress rules and added a student export API, yet attached the old report to the release.

**Question:** What evidence needs updating?

**Guidance:** Perform an impact assessment: ingress/management/TLS, route inventory, object-level authentication/authorization, data flows, logging, and export controls. Previous evidence holds only within the old scope. Unaffected tests may be reused with justification, but changed areas must be re-verified.

### Scenario 4 – Non-root / read-only container profile breaks the app

A legacy app needs to write temp files; enabling a read-only root filesystem breaks file uploads.

**Question:** Should we delete the hardening requirement from the baseline?

**Guidance:** Do not rush to delete it. Check whether mounting a minimal temporary volume with proper permissions and bounds works, or refactor the write path and retest business flows. If not immediately achievable, open an exception with owner, compensating controls, expiration, and proper-authority approval.

### Scenario 5 – Provider ISO-certified while tenant IAM is overly broad

A SaaS provider holds a certification within its stated scope, yet internal support accounts hold full-tenant admin rights.

**Question:** Does the customer's cloud/IAM baseline pass?

**Guidance:** Insufficient basis; signs of excessive privilege exist. Inspect actual roles/scopes, permission sources, user access reviews, MFA, privilege changes, audits, and customer responsibilities. Provider certification does not replace evidence of tenant-level controls.

### Scenario 6 – Expired exception and a newly published vulnerability

A workload has a temporary exception for an older base image. Its expiration date has passed, and a new advisory affects a critical package inside it.

**Question:** Can we keep relying on the original approval?

**Guidance:** No. Reassess scenarios/likelihood/impact and current controls, triage the advisory, decide on restricting/releasing/remediating, and escalate per thresholds. Expired exceptions must be resolved, never silently extended.

### Scenario 7 – Policy is fixed in Git while production stays wrong

IaC defines a service account reading only bucket A. The running workload uses a shared role with write permissions across multiple buckets due to an old binding.

**Question:** Trust Git or runtime?

**Guidance:** The baseline represents the required state; **effective permissions** evidence must be evaluated. Log drift/finding, trace the binding source, fix or safely revoke permissions, retest permissions, and update rollout/monitoring. A version in Git does not prove production state.

## 24. Checklist for establishing and verifying a security baseline

1. **Scope:** Have service, technology versions, environment, asset/data classification, actors, and trust boundaries been defined?
2. **Policy link:** Does the baseline link to security objectives, standards, obligations, and relevant risk scenarios?
3. **Profile:** Were suitable common, technology, and risk overlays chosen, avoiding "one size fits all"?
4. **Control IDs:** Does each condition have an ID, scope, PASS/FAIL criteria, owner, priority, and gate?
5. **Applicability:** Are N/A items justified with evidence; are exceptions tracked separately rather than hiding FAILs?
6. **Implementation:** Are requirements implemented in code, IdP/IAM, IaC, ingress, containers, data controls, and pipelines at the right layers?
7. **Testability:** Do appropriate examine/test/observe methods verify behavior rather than just config files?
8. **Evidence:** Does it include build/config/env/time, scope, source, results, limitations, and reproducibility?
9. **Risk treatment:** Do findings have owners, business-aligned severity, remediation, retests, residual risk, and decision-makers?
10. **Supply chain:** Are repos, dependencies, images, artifacts, pipeline credentials, and deployment approvals within necessary scope?
11. **Recovery:** Are backup/restore controls verified against RTO/RPO instead of relying solely on uptime SLAs?
12. **Drift:** Are effective runtime checks, drift detection, and controlled handling active in production?
13. **Versioning:** Does the baseline have an owner, version, approval, effective date, change log, and migration plan?
14. **Continuous assurance:** Are checks triggered when code, configs, IAM, providers, technologies, data, or risks change?
15. **Reporting:** Are PASS/FAIL/N/A/NOT VERIFIED/EXCEPTION reported transparently without using averages to mask critical controls?

**Remember:** A security baseline is a **contextually selected, tailored, and approved floor**, not an immutable settings list for every system. A baseline holds value when every control traces **objective → risk → requirement → implementation → assessment → evidence → decision and monitoring**. Baseline fulfillment must be proven on the **actual deployed state**, sustained through CI/CD, audits, finding remediation, and change control.

### Reference orientation documents

- **NIST SP 800-53:** security and privacy control catalog; includes configuration and change families such as **CM-2 (Baseline Configuration)**, **CM-6 (Configuration Settings)**, and **CM-7 (Least Functionality)** per applicable edition.
- **NIST SP 800-53A:** control assessment procedures helping define examine/test/interview methods and evidence collection.
- **NIST SP 800-128:** guidance on security-focused configuration management of information systems.
- **NIST Cybersecurity Framework (CSF):** risk management outcome framework; a CSF **profile** is not synonymous with a hardening settings file.
- **CIS Benchmarks and CIS Controls:** technology/version/scope-specific configuration and risk-reduction references; applicability conditions must be evaluated.
- **OWASP Application Security Verification Standard (ASVS):** application verification requirements, especially helpful for APIs, authentication, authorization, and data.
- **OWASP Secure Configuration / Java / Spring Security guidance:** application configuration control and framework security verification guidance.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security management and controls supporting governance, risk treatment, and auditing.
- **NIST Secure Software Development Framework (SSDF):** reference for secure software development and supply-chain practices.

When adopting these frameworks in an organization, verify **accepted editions, scope, clauses, ownership, and requirement-level mappings**. All IDs, profiles, ratios, code snippets, and configuration values in this lesson are **illustrative examples**, not proof that any specific production service meets standards or holds certification.
