# Environment-Specific Security Standards

## Learning objectives

After this lesson, you can:

- Explain what **environment-specific security standards** are; distinguish *policy*, mandatory *standard*, baseline, guideline, and operational procedure.
- Build a **common baseline + risk-based overlay** model for development, test, staging, production, disaster recovery (DR), and ephemeral environments.
- Identify controls that must stay invariant across all environments, controls adjustable with justification, and cases where standards must not be lowered merely because an environment is named `dev` or `test`.
- Translate requirements into **verifiable criteria**, inspecting configurations, identities, networks, data, secrets, logging, testing, backups, and actual deployment flows.
- Build a **security assurance evidence chain** from risk analysis, security controls, and test results to independent assessments, audits, findings, remediation, and retests.
- Manage exceptions, changes, and drift so standards remain satisfied as applications and infrastructure operate.

## 1. Why are environment-specific security standards needed?

A system may exist simultaneously on a developer's laptop, an integration environment, staging, production, and a standby region. Environments differ in data, users, access rights, network exposure, potential impact on live services, and recovery needs. Using **one immutable configuration for every situation** may be unsuitable; yet treating test environments as places where controls can be arbitrarily skipped is also dangerous.

**Environment-specific security standards** are sets of technical and operational requirements **mandatory within a defined scope**, based on security objectives, data classification, asset sensitivity, and the risk level of that environment. For example, production typically requires strict change management, customer data protection, monitoring, and recovery. A development environment might use synthetic data and restrict external ingress, yet must still protect secrets, admin accounts, code, and CI tokens because they can serve as an **entry path into production**.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely writing standards, but establishing an **evidence-backed basis** that security controls are applied and pass criteria in each environment, at the right version and time. This connects risk analysis to requirements, testing, auditing, finding remediation, and continuous security assurance across both development and operations.

### Terms to distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| **Security policy** | Organization-level direction, principles, and governance mandates | Sensitive data must be protected wherever stored and transmitted |
| **Security standard** | Mandatory, measurable/verifiable conditions for in-scope subjects | Production workloads must not expose databases directly to the Internet |
| **Security baseline** | Minimum default requirement set to start deployment/assessment | Disable debug mode, manage secrets, apply least privilege |
| **Environment profile / overlay** | Approved supplemental, enhanced, or tailored requirements for an environment class | Production requires alert monitoring and restore drill evidence |
| **Guideline** | Recommendations or options allowing flexibility | Suggested scanning/configuration-as-code tools |
| **Procedure / runbook** | Operational steps to execute standards and handle exceptions | Secret rotation or rollback procedures |
| **Control implementation** | How technology/processes enforce requirements | IAM roles, Kubernetes policies, CI security gates |
| **Control evidence** | Artifacts showing the control is configured, executed, and evaluated | Config snapshots, logs, test reports, deployment digests |

**A standard is not synonymous with a set of checkboxes.** If a standard specifies "MFA for admin accounts," distinguish evidence of the **rule**, **actual configuration**, **covered accounts**, **test results**, and **open exceptions**. A "compliant" cell in a spreadsheet does not replace this evidence.

## 2. Risk-based environment classification model

Names like `dev`, `qa`, `uat`, `stage`, `preprod`, `prod`, and `dr` are merely **conventional labels**. Not every organization structures tiers the same way; factual properties must be attached to each instance.

| Environment | Primary purpose | Typical risks to watch | Specific evidence |
| --- | --- | --- | --- |
| **Local development** | Development, debugging, quick tests | Secrets committed/saved on personal laptops, overly broad cloud rights, real data copied locally | Dev access rights, secret scanning, test data rules, endpoint configs |
| **Shared development / integration** | Integrating multiple services and developers | Shared accounts, inter-service trust, test configs accidentally exposed publicly | Service inventory, IAM, ingress, and authorization tests |
| **QA / automated test** | Functional, regression, and security testing | Insecure fixtures, real data leaks, test permissions unreflective of production | Test runs, data classification, cleanup, and security test coverage |
| **Staging / preproduction** | Verifying releases and production-like infra | Real snapshots/data, unintended routes, overly broad deploy rights, config drift from prod | Config comparisons, approvals, artifact digests, runtime tests |
| **Production** | Delivering live service and processing real customer data | Unauthorized access, outages, wrong permissions, fraud, data leaks, missed detections | Effective configs, change/audit logs, scans, monitoring, and recovery tests |
| **DR / standby** | Recovery when production is disrupted | Real data copies lightly monitored, stale credentials, insecure failovers | Access rights, config sync, restore/failover drills, RPO/RTO |
| **Ephemeral / preview** | Temporary per-PR or per-branch environments | Public URLs, accounts lingering past need, secrets, leftover data | Environment TTL, network restrictions, cleanup, and owner |

**Core principle: classify by the highest risk level of the data, permissions, and connections present, not merely by label.**

For example, a staging environment using real customer data, connecting to real payment systems, or holding production deploy tokens requires protections commensurate with its potential impact. Never infer "staging should be exempt from data protection rules" purely because its purpose is testing.

### Minimum environment profile

Each environment should have a verifiable record:

- `environment_id`, name, status, parent environment or related service cluster.
- Technical owner, data owner, risk owner, change approver.
- Assets, data classification, presence/absence of real data, sensitivity tier.
- Ingress/egress connections, network, IAM trust, service account rights, and links to production.
- Baseline version, overlay version, exceptions, review date, monitoring scope.
- Running artifact/deployment ID, evidence storage location, and decommission criteria.

The goal is classifying the **actual instance** rather than naming a directory and assuming the environment is protected.

## 3. Designing standards with a common baseline + overlay approach

A governable model is:

\[
\text{Effective requirements}(e)=
\text{Common baseline}
+\text{Environment overlay}(e)
+\text{Risk, data, connectivity conditions}(e)
\]

Here "+" denotes **rule composition**, not numerical point addition. When two rules conflict, there must be precedence rules, resolution accountability, and approval records; overlays must not silently delete the baseline by default.

~~~mermaid
flowchart TD
    P["Organizational security policy"] --> B["Common mandatory baseline"]
    R["Assets, data, threat model, and risks"] --> O["Environment and context overlays"]
    B --> E["Effective requirement set for environment ID"]
    O --> E
    E --> I["Implement IaC, app, IAM, processes"]
    I --> T["Test and reconcile runtime state"]
    T --> V{"Sufficient evidence control passes?"}
    V -- "Yes" --> A["Assess, store evidence, periodic review"]
    V -- "No" --> F["Finding / exception / remediation"]
    F --> I
~~~

### Controls that should not be "turned off because it's non-prod"

In many organizations, these principles form a **common minimum floor**, with details adjusted by risk:

1. No real secrets, private keys, or live tokens in source, artifacts, or unprotected logs.
2. Authentication and authorization for protected functions; never treat "internal network" as justification for unconditional trust.
3. IAM/workload permissions scoped to real need; isolate environments and off-duty access paths.
4. No arbitrary copying of sensitive production data to test; protect real data when justified.
5. Change management and traceability of admin actions at an appropriate level; prohibit shared accounts that break accountability.
6. Vulnerability scanning/assessment per approved rules for source, dependencies, and related infrastructure.
7. Clear owner, inventory, expiration, and incident/finding handling for active assets.
8. Access and temporary-environment lifecycle management, including decommissioning.

Reducing logs, skipping backups, or relaxing a control may fit **a case proven low-risk with no conflicting mandatory obligations**; yet scope, rationale, and approver must be recorded. Do not use a rigid "strict prod, lax dev" rule.

### Example environment overlays

| Control | Common baseline | Isolated non-prod with synthetic data | Staging with real data | Production / DR |
| --- | --- | --- | --- | --- |
| **Identity / IAM** | Distinct identities, least privilege, revoke when unused | Isolated scope, dev/test roles, no production rights | Scope and access controls commensurate with real data | Privileged controls, full reviews, and audits per policy |
| **Data protection** | Classification, transit/rest protection, risk-based copy limits | Synthetic/dummy data preferred | Avoid real data unless needed; if present, match controls | Real data protection, approved keys/secrets, and retention |
| **Network** | Open only needed connections, manage ingress/egress | Restrict cross-project team access | No unintended public exposure; match prod boundaries where needed | Verified segmentation, network/IAM controls |
| **Audit & monitoring** | Log essential security actions, never log secrets | Retain enough to detect/investigate within scope | Coverage commensurate with real data and release testing | Centralized tracking, alerts, verified pipeline, and retention |
| **Change & release** | Versioned code/config, risk-based reviews | Fast deployment allowed yet still traceable | Version control and parity with prod on essentials | Approvals and verification per change workflow |
| **Backup/restore** | Define needs by data and operational value | Reproducible from code/fixtures where acceptable | Recover critical states/data per policy | Backup/restore/failover meeting agreed RTO/RPO |
| **Security tests** | Risk-appropriate tests including negative tests | Continuous unit/integration and scans | End-to-end and rehearsals on near-real configs | Controlled runtime checks, monitoring, finding retests |
| **Lifecycle** | Owner, retention, decommission | Auto-delete resources when no longer needed | Clean up data snapshots/credentials post-rehearsal | Clear retention, recovery, and revocation rules |

This is an **illustrative matrix**, not a universal mandatory industry standard. Formal requirement tables must state **control ID, conditions, evidence, priority, scope, and owner**.

## 4. Determining requirements by assets and connectivity, not just environment name

An environment profile must examine at least five angles.

### 4.1. Data sensitivity and origin

- Do tests use synthetic data or data extracted from production?
- Is there identifying, transaction, financial, health, or confidential data?
- Is data **truly anonymized**, or merely identifier-swapped while still linkable?
- Are copies in logs, caches, message queues, object storage, backups, search, and third parties?
- Who holds permissions to extract, copy, delete, and verify retention of each copy?

Masking display names/columns does not guarantee data is anonymized. If real data is used, define legal/policy basis, scope, protections, access rights, and lifecycle per applicable policy.

### 4.2. Permissions capable of impacting production

A non-prod CI runner might have write access to a shared image registry, modify Kubernetes deployments, or access artifact signing keys. Then **the risk of the privilege path** approaches production, even if the runner lives in a namespace named `test`.

Map out:

- Repository/CI runner → artifact registry → production deployment.
- Staging service account → production cloud account/bucket.
- Admin IAM → other environments via role delegation.
- Secret managers, DNS, webhooks, networks, and shared management systems.

### 4.3. Network exposure

Verify actual inbound and outbound paths: public endpoints, VPNs, private ingress, service meshes, gRPC, queue consumers, webhooks, and outbound Internet. Private ingress is insufficient if every machine on the corporate network can connect using shared credentials.

### 4.4. Criticality and availability

Production is not the only environment requiring recovery. A critical integration environment blocking the entire release pipeline may need backups, reproducible configurations, a recovery plan, and an owner. For DR, **usability during an actual outage** is the core requirement.

### 4.5. Other obligations and dependencies

Organizations may have contractual requirements, regional residency rules, system classifications, industry standards, or change-control mandates tied to specific data/assets. An environment standard **must not create self-granted exemptions from mandatory obligations** purely for deployment speed.

## 5. Security controls requiring measurable criteria

### 5.1. Identity, privileged accounts, and secrets

A vague requirement: "Production accounts must be secure."

An assessable requirement:

> **ENV-IAM-01:** Each workload in production uses a dedicated identity scoped only to resources serving its business function; all out-of-scope bucket reads must be denied in approved verification checks.

Evidence may include **actual** IAM policies, effective permissions, running deployment identities, positive/negative access tests, provisioning/revocation records, and reviewer sign-offs. Reading Terraform source alone does not prove permissions were applied.

For operators, clarify **privileged access, strong authentication, break-glass, time-bound grants, action logs, separation of duties, and reviews**. The same principles may apply to staging if that environment has administrative paths into production.

### 5.2. Network, ingress, and egress

Illustrative requirement:

> **ENV-NET-01:** Production databases have no direct Internet-facing listener; only approved identities/workloads and connection flows are permitted.

Checks must run from **appropriate vantage points**: routes/cloud firewalls, ingress/listeners, network policies, and allowed/disallowed connection tests with test accounts. Never infer from "a port scan from one IP saw nothing" that all paths are blocked.

In preview environments, enforce limits on public URLs, admin accounts, egress to live services, and **resource expiration times**.

### 5.3. Application hardening

Requirements may include restricting management endpoints, omitting stack traces from error responses, issuer/audience token validation, object-level authorization, input validation, injection prevention, and appropriate TLS settings.

A Spring Boot application using a `dev` profile should not automatically disable all authorization. Profiles may adjust **logging verbosity, integration stubs, or resource settings**, yet should not break core tested security assumptions such that production is the first place permission logic turns on.

### 5.4. Logging, detection, and evidence retention

- Define **mandatory events**: admin actions, permission changes, config changes, access denials, special data retrievals, backup/restore events.
- Control **log contents** so passwords, secrets, private keys, or unnecessary personal payloads are never written.
- Assure the **delivery pipeline**: source event → collector → storage → detection rule → alert owner.
- Define retention per log group per approved policy; never default to the same day count for all environments.
- Monitor pipeline failures, latency, lost log sources, and edit/delete rights.

An agent showing "Running" does not prove events reach the collector. Run end-to-end tests checking exact **environment, event type, and time window**.

### 5.5. Backup, recovery, and DR

If an environment holds non-reproducible data or supports critical operations, require approved recovery objectives, backup methods, access controls, retention, and **restore tests**. Two terms:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, expressed as a target time interval.
- **RTO (Recovery Time Objective):** target time to restore the designated service/function.

DR needs evidence of **failover capability, copy integrity, connectivity, access permissions, monitoring, and failback paths**. A "green replica" is insufficient to prove the entire DR system operates securely.

## 6. Structuring a governable environment security standard

A standard record must be versioned and referenced by environment assets, avoiding unowned rules scattered across docs.

### Standard requirement template (illustrative, not a runnable config)

~~~yaml
standard_id: SEC-ENV-001
version: 1
module: SECURITY_SECURITY_ASSURANCE
title: "Environment-based security baseline"
status: approved
owner: "<SECURITY_GOVERNANCE_OWNER>"
approved_by: "<AUTHORIZED_APPROVER>"
effective_at: "<ISO_8601_UTC>"
scope:
  environment_types: [development, qa, staging, production, dr]
  covered_assets: "<SERVICE_AND_PLATFORM_INVENTORY>"
  data_classes: "<CLASSIFICATION_CATALOG>"
baseline_controls:
  - control_id: ENV-BASE-01
    requirement: "Accounts and workloads hold permissions scoped to required need"
    evidence: ["<IAM_EFFECTIVE_POLICY>", "<NEGATIVE_ACCESS_TEST>"]
  - control_id: ENV-BASE-02
    requirement: "Secrets must not be stored in source or unprotected logs"
    evidence: ["<SECRET_SCAN>", "<CONFIG_AND_LOG_REVIEW>"]
  - control_id: ENV-BASE-03
    requirement: "Access points are managed and have owners"
    evidence: ["<INGRESS_INVENTORY>", "<RUNTIME_VALIDATION>"]
overlays:
  production:
    - control_id: ENV-PROD-01
      requirement: "Production changes have approvals and runtime verification"
      evidence: ["<CHANGE_ID>", "<DEPLOYMENT_ID>", "<RETEST>"]
    - control_id: ENV-PROD-02
      requirement: "Admin audit events are verified end-to-end"
      evidence: ["<TEST_EVENT>", "<COLLECTOR_RECORD>", "<ALERT_TEST>"]
  dr:
    - control_id: ENV-DR-01
      requirement: "DR is verified for recovery/failover against approved objectives"
      evidence: ["<DR_DRILL_REPORT>", "<RTO_RPO_RESULTS>"]
conditional_rules:
  - when: "Non-production environment contains real sensitive data"
    enforce: "Data controls equivalent to the approved sensitive-data baseline"
  - when: "Environment can deploy or administer production"
    enforce: "Production-path privileged access controls"
exception_policy:
  approval_ref: "<EXCEPTION_PROCEDURE>"
  maximum_validity: "<APPROVED_REVIEW_RULE>"
review_triggers:
  - "New environment or data classification change"
  - "IAM, ingress, CI/CD or trust-boundary change"
  - "Incident, critical finding or failed control validation"
~~~

Fields inside `<...>` are placeholders. `status: approved` only illustrates the standard document's status; it **does not mean** systems pass controls. Separate standard document versions from **control implementation** and **effectiveness evidence**.

### Control matrix requiring owners

| Control ID | Subject | Who implements | Who confirms/assesses | Conclusion to prove |
| --- | --- | --- | --- | --- |
| ENV-DATA-01 | Non-prod data | Service Team + Data Owner | Security/Privacy per mechanism | No unauthorized real data or commensurate protections applied |
| ENV-IAM-01 | Workload identity | Platform/Ops + Developer | IAM/Security reviewer | Effective permissions match least privilege |
| ENV-NET-01 | Network/ingress | Ops/Platform | Security + owner | Disallowed flows are actually blocked |
| ENV-APP-01 | API and Spring Security | Developer | Tech Lead/AppSec | Unauthorized access denied by resource/action |
| ENV-CICD-01 | Pipeline and artifacts | Dev/Platform | Security reviewer | Deployed artifact traces to checked commit/build |
| ENV-DR-01 | DR and recovery | Ops/SRE | Service/Risk Owner | Meets RTO/RPO targets in scoped exercises |

Not every case requires an independent reviewer, yet for **critical risks**, the organizational model must specify when implementers and verifiers must be separated.

## 7. From standard to configuration-as-code and security tests

An approved standard can be concretized via IaC policies, admission policies, CI pipeline tests, configuration scanners, IAM checks, and application tests. Maintain **version links** between standard docs, rule code, and environment states.

~~~mermaid
flowchart LR
    A["Security standard + overlay"] --> B["Control IDs and acceptance criteria"]
    B --> C["IaC / Spring / IAM / CI policies"]
    C --> D["Static checks + tests"]
    D --> E["Verified artifact"]
    E --> F["Deploy to target environment"]
    F --> G["Runtime checks + logs"]
    G --> H["Evidence / audits / findings"]
    H --> B
~~~

**Not every requirement can be automated.** Confirming risk owners, data sensitivity, legal constraints, or approving exceptions often requires human review. Automation should surface drift and gather evidence, not replace authorized risk decision-makers.

### Example: Spring Boot profiles must not lower the baseline

Define secure defaults in `application.yml`:

~~~yaml
# application.yml - common defaults across all profiles
server:
  error:
    include-message: never
    include-stacktrace: never

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
~~~

`application-prod.yml` can add production-specific settings, yet **do not rely on profiles to turn authorization on for the first time**. Permission checks should reside in `SecurityFilterChain` and service layers per business rules, tested in both non-prod and production-equivalent tests.

Example checking the production profile with a conditional test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("prod")
class ProductionProfileBaselineTest {
    @Autowired Environment environment;

    @Test
    void healthDetailsMustNotBePublic() {
        assertEquals("never",
            environment.getProperty("management.endpoint.health.show-details"));
    }

    @Test
    void stacktraceMustNotAppearInErrorResponses() {
        assertEquals("never",
            environment.getProperty("server.error.include-stacktrace"));
    }
}
~~~

This is a **Java example with Spring Boot and JUnit** checking part of the resolved configuration when booting the test context. It does not prove production ingress locks management ports, all profiles/instances are properly configured, or replace HTTP tests observing real responses. In a real project, `@SpringBootTest` needs the dependencies/configurations required for the app to start.

**Note:** a profile named `prod` does not create a security boundary. Profiles can be mis-set, overridden by environment variables, or altered externally; effective configuration must be checked **where it actually runs**.

### Valuable tests to include

| Test ID | Subject | Method | Expected result |
| --- | --- | --- | --- |
| ENV-T01 | Production ingress | Reconcile actual routes and probe from permitted network points | Only approved public routes reachable |
| ENV-T02 | Staging IAM | Use test workload and access out-of-scope resources | Denied; no unapproved production permissions |
| ENV-T03 | QA data | Scan inventories/fixtures and review import sources | No unauthorized real data; test data complies with policy |
| ENV-T04 | API authorization | Test roles, tenants, resources, and export paths | Unauthorized requests obtain no data |
| ENV-T05 | Artifact promotion | Compare commit, build artifact digest, and running image | Same checked artifact/source per policy |
| ENV-T06 | Production logging | Trigger synthetic admin event → collector → alert | Event arrives intact and alert reaches recipient per threshold |
| ENV-T07 | DR | Restore/failover rehearsal with test data | Meets RTO/RPO conditions and integrity verification |
| ENV-T08 | Preview cleanup | Inspect expired environments and related resources | No lingering routes/secrets/permissions past approved lifecycle |
| ENV-T09 | Configuration drift | Introduce controlled safe deviation or simulation | Finding/alert raised and handling workflow triggered |

Every test needs **scope, actor, timestamp, build/config revision, method, expected/actual, and reviewer**. A passing test in staging does not prove production passes if versions or controls differ.

## 8. Environment isolation and necessary parity

Two seemingly conflicting goals:

- **Isolation:** prevent a bug, identity, or test activity from accidentally affecting production.
- **Parity:** staging/test must resemble production closely enough on relevant traits so test results accurately predict production behavior.

Good design **isolates data, identities, permissions, and blast radii**, while preserving parity on controls under test: code, authorization configs, API routes, container images, key network topologies, and deployment methods.

### Good promotion model

1. Developers change code and update requirements/tests.
2. Pipeline builds an identified artifact, running security tests and SAST/SCA/config checks per policy.
3. Build deploys to integration/staging with **separate identities, data, and secrets**.
4. Staging verifies security behaviors and configurations relevant to production.
5. Per process, the **verified artifact** is promoted (without unexpected content modifications), with approval and change record.
6. Ops/SRE verify running image digest, effective config, and identity in production.
7. Security/owners review claim-linked evidence; drift or findings trigger reassessment.

Not every company must use the same artifact promotion mechanism; the essence is **traceability between the tested build and the running build**. Uncontrolled rebuilds can pull new dependencies or alter build settings, reducing the value of staging evidence.

### Typical anti-patterns

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Staging and production share secrets | Non-prod compromise grants prod access | Separate secrets/identities, scope limits, and rotation |
| Staging holds real data without matching safeguards | Data leaks via test teams/vendors | Masking or synthetic data; if real data is kept, raise baseline |
| Test CI runner holds uncontrolled production deploy rights | Escalation path from code/tests to production | Segregate permissions, approvals, short-lived credentials |
| Production rebuilt from a different branch | Tests no longer represent the release | Guarantee provenance and verify digests |
| Feature flag enables auth only in prod | Non-prod tests miss permission-logic flaws | Test equivalent configurations for security behavior |
| Shared database across environments | Tests can alter real data; breaks boundaries | Isolate data and permissions; restrict external connections |
| DR replicates real data with minimal monitoring | Weaknesses persist in standby region | Apply data-commensurate protections and periodic control tests |

## 9. Evidence: proving standards are met in the right environment

An assurance conclusion must begin with a **sufficiently specific claim**. Example:

> **CLAIM-ENV-01:** For `report-service` in production at deployment `D-123`, the workload cannot read object storage outside approved buckets; out-of-scope access paths were denied in the test recorded on date.

To verify, assessors need linked links:

| Link | Example |
| --- | --- |
| **Risk** | RISK-ENV-01: overly broad cloud rights expose out-of-scope data |
| **Objective** | OBJ-CONF-01: restrict data access by identity and purpose |
| **Requirement** | REQ-ENV-01: production workload accesses only approved buckets |
| **Control** | CTRL-IAM-01: per-service policies and identities, least privilege |
| **Test** | TEST-IAM-01: positive test on permitted bucket and negative test on another bucket |
| **Evidence** | EV-IAM-01: runtime policy, test results, deployment ID, reviewer |
| **Finding** | FIND-IAM-01: legacy role still permits reading another bucket, if present |
| **Remediation** | Narrow policy, deploy, retest, and assess residual risk |

Having only a Terraform diff intending to restrict permissions while production retains the old role is **insufficient to confirm the claim**. Specifically, security assurance distinguishes three evidence tiers:

1. **Design evidence:** standards, designs, rules, and PRs.
2. **Implementation/test evidence:** code/config revisions, security test reports, pipeline outputs.
3. **Operational evidence:** effective permissions, runtime snapshots, logs, alert tests, deployment proofs, and restore tests.

### Sample assessment record

Values inside `<...>` are placeholders only, **not real audit results**:

~~~yaml
assessment_id: ENV-ASSURANCE-001
standard_id: SEC-ENV-001
standard_version: 1
environment_id: "<ENVIRONMENT_ID>"
environment_type: production
service_id: report-service
asset_scope: "<ACCOUNT_CLUSTER_NAMESPACE_AND_RESOURCES>"
data_classification: "<CLASSIFICATION>"
claim_id: CLAIM-ENV-01
risk_id: RISK-ENV-01
requirement_id: REQ-ENV-01
control_id: CTRL-IAM-01
test_id: TEST-IAM-01
build_commit: "<GIT_COMMIT>"
artifact_digest: "<ARTIFACT_DIGEST>"
deployment_id: "<DEPLOYMENT_ID>"
policy_snapshot: "<ACTUAL_IAM_POLICY_REFERENCE>"
test_run: "<POSITIVE_NEGATIVE_TEST_REPORT>"
observed_at: "<ISO_8601_UTC>"
result: "<PASS_FAIL_INCONCLUSIVE>"
reviewer: "<AUTHORIZED_ASSESSOR>"
limitations: "<UNTESTED_ACCOUNTS_PATHS_OR_PERIODS>"
finding_refs: ["<FINDING_ID_IF_ANY>"]
exception_ref: "<APPROVED_EXCEPTION_IF_APPLICABLE>"
reassessment_trigger: "<CHANGE_OR_REVIEW_DATE>"
~~~

The YAML above is an **evidence index**, not self-verification of the system. Source artifacts must be retrievable with proper permissions, showing source, timestamp, method, environment, version, results, and limitations. Evidence must be protected from unauthorized modification/deletion and governed by retention policies.

### "Compliance" has three key statuses

| Status | Meaning | Reporting rule |
| --- | --- | --- |
| **PASS** | Sufficient evidence exists that the requirement passes within defined scope | State scope, environment, version, time, and checks |
| **FAIL** | Observations indicate the control fails to meet the requirement | Log finding, owner, risk level, remediate, and retest |
| **INCONCLUSIVE** | Insufficient evidence or test scope fails to cover the claim | Never convert missing evidence into PASS; plan verification |

Beyond these three statuses, organizations can use `NOT_APPLICABLE` under clear criteria: e.g., a mobile-device-specific control excluded from asset scope. An approver must sign off on exclusion rationale. **"Not yet tested" does not automatically mean "not applicable."**

## 10. Exceptions, baseline deviations, and decision authority

Not every environment can satisfy all requirements immediately. Clear exception workflows are required:

- Control ID and **exact unmet requirement**; description of observed deviation.
- Environment ID, system, data, resources, and affected users.
- Technical/business rationale and residual risk; whether mandatory obligations are violated.
- Compensating controls, effectiveness evaluation methods, limitations, and evidence.
- Requester, **authorized** approver, timestamp, expiration date, and review conditions.
- Complete remediation plan, owner, deadline, retest check, and closure criteria.

**An approved exception does not change a control from FAIL to PASS.** Keep technical status and risk acceptance decisions in separate fields. Environment creators or config editors do not automatically hold authority to self-approve exceptions.

A cautionary case: "To test quickly, open staging network policy to the Internet for two weeks." If staging holds real data or credentials reaching production, reviewers must assess impact and safer alternatives before approving. Never rubber-stamp simply because it is "not prod."

## 11. Continuous assessment programs and drift detection

Environment-based security standards go stale as assets and permissions evolve. Define **reassessment triggers** and monitoring activities.

| Trigger | What to re-check | Evidence to update |
| --- | --- | --- |
| Creating new or preview environment | Owner, data, ingress, IAM, teardown deadline | Inventory, baseline mapping, cleanup rules |
| Adding real data to non-prod | Classification, basis, protections, retention, and owner | Data inventory, approvals, controls/tests |
| Changing IAM/service accounts | Effective permissions, cross-environment impact, traceability | IAM snapshots, access tests, change logs |
| Changing gateway/ingress/network | External exposure, legacy routes, ports, policies | Runtime route inventory, positive/negative tests |
| Upgrading Spring/dependencies/containers | Control behavior, vulnerabilities, default settings | SCA/SAST, regressions, deployed versions |
| Changing CI runners, registries, artifacts | Trust boundaries, provenance, release/deploy rights | Pipeline reviews, artifact provenance, digests |
| Losing logs or monitoring | Detection capability, scope of missed events | Pipeline health, synthetic event/alert tests |
| Backup/DR failure or rehearsal | RPO/RTO, availability, and integrity | Restore/failover tests, findings, retests |
| Incident, audit finding, or expired exception | Residual risk and validity of prior claims | Incident reports, remediation, approvals, and reviews |

### Practical drift verification

1. Read **desired state**: approved standard, overlays, IaC, policy-as-code, manifests, pipelines.
2. Collect **actual state** at the same time/scope: live IAM policies, ingress, configs, image digests, workloads, log health.
3. Compare by **Control ID**, not mere text; separate approved changes from out-of-process deviations.
4. Classify **FAIL / INCONCLUSIVE / exception**, assign owner and risk-based priority.
5. Remediate through controlled changes; re-verify actual state and related tests.
6. Store before/after evidence, reviewer, timestamp, and next verification trigger.

Do not blindly auto-overwrite all drift: during a production incident, an authorized emergency change may exist before source code is updated. Procedures must specify auto-remediation boundaries, escalation, retrospective reviews, and outage-avoidance criteria.

## 12. Role assignment in applying environment standards

| Role | Responsibility | Should not decide unilaterally |
| --- | --- | --- |
| **Security Governance / GRC** | Define standards, thresholds, and proof criteria; manage versions | Declare an environment compliant without reviewing evidence |
| **Risk Owner / Data Owner** | Define impact, data classification, and decisions within authority | Use the "test" label to waive data protection obligations |
| **Developer / Tech Lead** | Implement app controls, tests, reviews, CI checks, dependency info | Disable authorization/secret protection for convenience without review |
| **Ops / SRE / Platform** | Operate environments, IAM, networks, secrets, backups, logs, deployments, actual-state evidence | Self-accept security exceptions beyond authority |
| **Security / AppSec / SOC** | Support threat modeling, evaluate controls, detection, and response | Rely only on checklists without examining attack paths |
| **Assessor / Audit** | Verify claims, evidence, exceptions, and findings within assigned scope | Accept operator self-attestations where independent review is needed |

A small organization may combine roles in one team; even then, document **who is Responsible, who is Accountable, who reviews, and who holds risk acceptance authority**. Never use a RACI matrix to dodge shared accountability during cross-environment incidents.

## 13. Case study: "lightweight" staging becomes an entry path to production

### Context

A customer management system runs a Java/Spring Boot API on Kubernetes. The dev team maintains staging for final pre-release testing. To reproduce a rare bug, the team loads a snapshot of real customer data into staging. Staging has public ingress for partner testing, and its CI runner service account can push images to a registry shared with production.

An assessment discovers:

- Staging's standard sheet is tagged `LOW` despite holding real data.
- A management endpoint restricts only by IP, with no evidence of effective authentication.
- The CI runner stores a token with write scope across multiple image repos.
- Staging shares several secrets with production.
- Staging security audit logs fail to emit complete IAM change events.
- The security test suite passes green yet uses auth configs different from production; no cross-environment checks exist.

### Assessment against security objectives

| Risk/finding | Why it matters | Controls and evidence to add |
| --- | --- | --- |
| **F-ENV-01: real data in staging** | Customer data could leak from a lightly governed environment | Data owner approval, classification, access tests, retention, copy handling |
| **F-ENV-02: management endpoint** | Could disclose configs or allow privileged actions | Actual ingress/auth, tests from suitable networks, verified responses |
| **F-ENV-03: broad CI token** | Compromising staging/pipeline could affect prod artifacts | Effective token permissions, separated identities, deny tests, review workflow |
| **F-ENV-04: shared secrets** | Secrets leaked in non-prod can be used in production | Secret inventory, rotation/revocation, isolation verification |
| **F-ENV-05: missing IAM audit events** | Insufficient traceability for changes and investigations | Synthetic event → collector → alert, coverage, and owner |
| **F-ENV-06: non-equivalent tests** | Green CI does not prove auth behavior in production | Config comparisons, authorization tests with production-like profile, digest evidence |

### Remediation plan

**Step 1 — Scope:** identify affected environments, namespaces, IAM, secrets, data, and copies. Do not rely on the name "staging."

**Step 2 — Reduce impact:** check and restrict ingress/permissions per workflow; assess potential exposure of data/secrets, coordinating handling or secret rotation as needed. Production changes must follow proper coordination and approvals.

**Step 3 — Design conditional baseline:** while staging holds real data, apply commensurate data protection controls. Where possible, replace with synthetic or appropriately de-identified data; enforce snapshot retention deadlines.

**Step 4 — Segregate permissions:** scope CI runner permissions per service/artifact, separate production and staging secrets, and verify old credentials have no path into production.

**Step 5 — Establish parity:** test Spring Security with relevant profiles; reconcile routes, issuer/audience, role mappings, policies, and artifacts. Staging never needs to share production secrets or databases to achieve behavioral parity.

**Step 6 — Retest:** test unauthorized access to admin endpoints, buckets, and artifacts; emit test IAM events to the collector; verify running configs. Record any unobserved parts.

**Step 7 — Conclude:** update control statuses, findings, and residual risk. The authorized risk owner decides on exceptions; the assessor verifies results within assigned scope.

**Lesson:** environment-based standards must reflect **actual data and potential impact**. Non-prod can become a doorway to production or a sensitive data store; a "lenient staging" checklist is insufficient.

## 14. Practice exercises

**Scenario:** an organization runs four environments for the same payment service:

- `dev`: synthetic data, no public ingress; developers share a common CI runner.
- `qa`: receives dummy data, yet webhooks point to a real partner endpoint; no separate identity per workload.
- `stage`: near-production architecture holding an identifier-reduced real data snapshot; retains a service account with read access to a production bucket.
- `prod`: real customer data, public ingress; backups succeed yet no restore drill ran during the review period.
- A `dr` region: receives real data replicas, running legacy network and logging policies not yet verified.

Answer:

1. For each environment, identify the **prominent risk** and why it cannot be assessed by label alone.
2. Select **five common baseline controls** and **at least two conditional overlays**; state applicability criteria.
3. Write **four testable security requirements** covering IAM permissions, outbound webhooks, data isolation, and DR restores.
4. Propose at least **six evidence artifacts**, distinguishing design, test, and runtime.
5. If stage's service account must keep reading the production bucket for two weeks, who decides? What must the exception record state and how are compensating controls checked?
6. Identify reassessment triggers when CI runners change, new real data enters, gateways change, or DR replicas change.

### Suggested answer guide

| Finding | Treatment and verification direction |
| --- | --- |
| Shared CI runner | Assess repo/registry/deploy permissions, separate or constrain identities; keep CI audit trail |
| QA webhook to real partner | Restrict egress/endpoints, use sandboxes where fitting; verify requests trigger no unintended live actions |
| QA workloads lack distinct identities | Design scoped service accounts; test denied and granted permissions |
| Stage holds real data snapshot | Data owner review, sensitivity-aligned protection, verify anonymization if claimed, and retention |
| Stage reads production bucket | Prefer separating permissions and using authorized data; if excepted, record risk owner, deadline, and compensating controls |
| Prod lacks restore test | Backup success does not prove recoverability; run restore drill with measured RPO/RTO |
| DR has legacy policies | Compare prod/DR protection requirements against DR state; test logs, IAM, failover, and access rights |

A strong answer **does not** merely list "strict prod, relaxed dev." It identifies **assets, permissions, data, attack paths, controls, verification methods, and accountable owners**.

## 15. Mistakes to avoid

| Mistake | Why dangerous? | Proper approach |
| --- | --- | --- |
| "Dev/test should be allowed to disable auth." | Security can no longer be tested; environments may hold secrets or paths to prod | Keep core controls; use suitable test identities and fixtures |
| "Only production needs data protection." | Non-prod may hold real data/copies and third-party links | Classify by actual data and permissions; apply conditional overlays |
| "Closer staging parity means sharing DB/secrets." | Sharing secrets and data breaks isolation | Maintain behavioral parity while separating identities, secrets, and data |
| "Terraform policy exists, so runtime permissions are right." | Drift, out-of-pipeline edits, or differing deploys can exist | Compare desired/actual state; run controlled permission checks |
| "Same Docker image means same assurance." | Configs, IAM, ingress, data, and trust boundaries can differ | Bind evidence to environment and version |
| "Security just means green scanners." | Scanners miss logic flaws, permissions, and hidden branches | Threat modeling, negative tests, runtime reviews, and audits |
| "No alerts means no risk." | Pipeline may lack sources, drop events, or misconfigure rules | Test logs end-to-end and monitor telemetry health |
| "DR is secondary, so monitor lightly." | Holds real data copies; DR flaws impair recovery and security | Data-commensurate controls, drills, and periodic checks |
| "Approved exception means control PASS." | Risk acceptance decisions differ from technical effectiveness | Keep FAIL/INCONCLUSIVE status and separate exception records |
| "One compliance pass lasts forever." | Deployments, secrets, permissions, data, and networks evolve | Drift detection, review triggers, and retests |

## Key takeaways

- **Environment-specific standards** are sets of verifiable requirements derived from **common baselines and risk-based overlays**, not fixed "lax dev / strict prod" lists.
- Classification must evaluate **real data, permissions, connectivity, criticality, and impact on production**, never relying solely on environment labels.
- **Isolation and parity** must be balanced: isolate data/secrets/permissions while preserving parity for behaviors and security controls needing testing.
- Each control needs an **ID, owner, acceptance criteria, design/test/runtime evidence, reviewer, scope, and version**; missing evidence is never automatically PASS.
- The assurance chain is **risk → objective → requirement → security control → test → evidence → finding → remediation/retest**.
- Time-bound exceptions are **governance decisions on residual risk**, not substitutes for technical evidence or legitimization of failing controls.
- Security standards must be **continuously checked** when applications, data, IAM, ingress, CI/CD, deployments, incidents, or DR environments change.
