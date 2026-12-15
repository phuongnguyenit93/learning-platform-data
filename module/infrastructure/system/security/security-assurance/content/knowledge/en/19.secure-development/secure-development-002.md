# Security requirement – Defining and verifying security requirements in software development

## Learning objectives

After this lesson, you can:

- Explain a **security requirement** and distinguish it from a security policy, control, implementation task, test case, and acceptance criterion.
- Elicit requirements from assets, security objectives, risk assessments, threat modeling, applicable obligations, architecture, users, and operations.
- Write requirements that are **specific, scoped, verifiable, owned, prioritized, and paired with acceptance criteria**.
- Translate a risk scenario into a traceability chain: **risk → security objective → requirement → control → test → evidence → finding → remediation/retest**.
- Cover critical domains: identity/access, data protection, input/output, APIs, cryptography, secrets, logging, privacy, supply chain, infrastructure, resilience, and incident response.
- Establish traceability across requirements, design, code, configuration, CI/CD, tests, deployment, and runtime evidence.
- Handle conflicting requirements, scope changes, exceptions, ambiguous requirements, and residual risk.
- Organize continuous security assurance to prove requirements remain satisfied as software evolves and operates.

## 1. What is a security requirement?

A **security requirement** is a security condition or behavior that a system, component, development process, or operational activity **must satisfy** to protect assets and achieve security objectives within a defined scope.

Example:

> Users may only view reports belonging to tenants they are authorized to access; any request lacking an identity or unverifiable permissions must be denied.

This requirement describes the **security outcome to achieve**. The development team may implement it using OIDC, Spring Security, service-layer ownership checks, tenant-scoped queries, and database policies. Those mechanisms are controls or design decisions. Cross-tenant tests are the verification method. Test execution results and production configuration are evidence.

Within the **SECURITY_SECURITY_ASSURANCE** module, security requirements bridge risk and evidence. The goal is to prove the system meets its requirements through design, implementation, testing, audit, and remediation. Therefore, a statement like “the system must be secure” is insufficient for development or assessment; the team needs to know **which asset, which actor, which action, under what conditions, in what scope, and with what evidence**.

### Distinguishing key concepts

| Concept | Answers the question | Example |
| --- | --- | --- |
| **Security objective** | What do we want to protect? | Ensure only the rightful customer can view their data |
| **Security policy** | What governance principle/rule must be followed? | Access to sensitive data must be granted under least privilege |
| **Security requirement** | What must the system do or not do? | The API must deny access to reports belonging to another tenant |
| **Security control** | Which mechanism enforces the requirement? | Object-level authorization at the service layer |
| **Design decision** | Which organizational/implementation approach is chosen? | Derive tenant context from the authenticated principal |
| **Implementation task** | What changes must the team make in the product? | Create `ReportAccessPolicy` and apply it to the endpoint |
| **Test case** | How do we test the requirement? | A tenant A user requesting a tenant B report must be denied |
| **Acceptance criterion** | What condition defines passing? | No report content returned, no export job created, appropriate audit event emitted |
| **Evidence** | Which artifact proves the outcome? | Test report, deployment ID, policy snapshot, runtime verification |

These concepts are related but not interchangeable. Having a control on a diagram does not prove the requirement was implemented. Having a test case does not prove the test ran against the right artifact or environment.

## 2. Why are security requirements needed right in secure development?

If security requirements only surface during a final penetration test or audit, the team may already have chosen the wrong architecture, created unsafe API contracts, or stored overly broad data. Remediation costs typically rise because security concerns have spread across multiple components.

Security requirements help to:

- **Guide architecture:** define trust boundaries, identities, data flows, key management, and security dependencies before coding.
- **Prioritize by risk:** focus on high-impact assets and attack paths.
- **Turn principles into behavior:** “least privilege” becomes concrete permission bounds for each principal.
- **Establish acceptance criteria:** developers, testers, assessors, and product owners share a clear definition of done.
- **Reduce late disputes:** requirements and exceptions are agreed upon before release.
- **Maintain traceability:** when an API, role, database, or vendor changes, impacted requirements and tests are immediately known.
- **Produce evidence:** trace directly from requirements to tests, runtime configurations, and findings.
- **Track change:** ensure requirements stay valid as the product and threat landscape evolve.

### A common pitfall scenario

A team builds `GET /customers/{id}`. The product ticket only says “allow support to view customer information.” The developer checks that the user has the `SUPPORT` role and returns the entity. An audit later finds that support agents can view every tenant, including records outside their assigned cases.

The issue stems from ambiguous requirements:
- Which data may support view?
- Is an approved case required?
- Who is the subject of the record?
- Is there a tenant restriction?
- Which fields must be masked?
- Does access require a justification and audit log?
- What happens when the case closes or permissions are revoked?

When these conditions are written as requirements before coding, the team can design properly from the start and write matching tests.

## 3. Sources of security requirements

Do not pull requirements from a single security checklist alone. Requirements should be synthesized from **multiple authoritative sources** and anchored to the system's context.

| Source | What to extract | Example output |
| --- | --- | --- |
| **Business objectives** | Business purpose, criticality, impact of disclosure/tampering/outage | Availability, confidentiality, integrity objectives |
| **Asset/data inventory** | Data, identities, secrets, services, keys, logs, backups | Data classification and owners |
| **Risk assessment** | Likelihood, impact, exposure, residual risk | Risk-driven requirements |
| **Threat modeling** | Actors, entry points, trust boundaries, attack paths | Abuse-case requirements |
| **Architecture/design** | Services, protocols, dependencies, deployment topology | Boundary-specific requirements |
| **Security/privacy policy** | Approved internal principles and rules | Access, retention, logging requirements |
| **Applicable obligations** | Laws, regulations, contracts, industry standards in scope | Requirements with source/reference |
| **Customer/partner contracts** | Integration terms, shared data, SLAs, and audit rights | API, data handling, notification requirements |
| **Operational experience** | Incidents, outages, findings, support tickets, misconfigurations | Corrective/preventive requirements |
| **Development standards** | Secure coding, CI/CD, dependencies, secrets, reviews | Pipeline gates and coding requirements |
| **User/workflow research** | Real-world roles, exceptional paths, delegated access | Role/action/resource requirements |
| **Audit and assessment** | Control gaps, recurring findings, evidence limitations | Remediation and monitoring requirements |

### Distinguishing legal obligations from technical requirements

A legal obligation or contractual clause must be **interpreted by an authorized authority within its applicable scope**. Engineering teams can translate that conclusion into technical requirements, rather than assuming every system shares the same retention period, legal basis, or safeguard.

Each obligation-derived requirement should record:
- Source name/clause/version if applicable.
- Applicable scope and activation conditions.
- Person confirming the obligation.
- Assessment date and next review date.
- Derived technical requirement and proof method.

Avoid writing generic “per law” justifications without citing an approved source and confirmation.

## 4. From assets and security objectives to requirements

Before writing a requirement, you must know **which asset is being protected and what can happen to it**.

### 4.1. Identifying assets

Example multi-tenant reporting platform:

| Asset ID | Asset | Owner | Protection objective |
| --- | --- | --- | --- |
| AST-01 | Customer financial reports | Data Owner | Confidentiality, integrity |
| AST-02 | User sessions and access tokens | Identity Owner | Confidentiality, authenticity |
| AST-03 | Export worker workload identity | Platform Owner | Least privilege, accountability |
| AST-04 | Export files and signed URLs | Service Owner | Confidentiality, retention |
| AST-05 | Audit events | Security/Ops Owner | Integrity, availability, traceability |
| AST-06 | Encryption keys/secrets | Key/Secrets Owner | Confidentiality, integrity, lifecycle |
| AST-07 | CI/CD pipeline and build artifacts | Engineering/Platform Owner | Integrity, provenance, controlled deployment |
| AST-08 | Backups and recovery copies | Operations Owner | Availability, integrity, access isolation |

### 4.2. Defining objectives

Examples:
- Only authorized principals can access reports.
- Prevent one tenant from observing or modifying another tenant's data.
- Sensitive data is never transmitted or stored in violation of policy.
- Privileged actions are traceable.
- Production changes have provenance and approval.
- The system preserves security invariants when dependencies fail.
- When an incident occurs, the organization can isolate and recover.

### 4.3. Translating into requirements

| Objective | Illustrative requirement |
| --- | --- |
| Only rightful subjects read reports | The API must enforce per-report authorization against the verified principal and tenant |
| Restrict exports | Export jobs must store scope, owner, purpose, and expiration; the worker re-validates before generating files |
| Protect credentials | Access tokens and private keys must not be written to application/proxy logs |
| Protect channels | Clients must verify CA and hostname on all in-scope TLS connections |
| Trace actions | Export operations must emit an audit event with actor, resource, outcome, and correlation ID |
| Limit impact of worker compromise | Worker identity holds permissions only for required buckets/prefixes and actions |
| Ensure recovery | Restores must verify permissions, integrity, and revocation status before reopening the service |

One objective may require multiple requirements; one requirement may support multiple objectives. Maintain the mapping to assess impact when a requirement changes.

## 5. Characteristics of a good security requirement

A good requirement tells implementers what to build and assessors what to verify.

### 5.1. Specific and unambiguous

Avoid vague terms such as:
- “Secure”, “strong”, “appropriate”, “adequate”, “fast”.
- “Only authorized users” without defining who, which permission, and on which resource.
- “Encrypt data” without specifying data state, boundary, and baseline.
- “Log adequately” without specifying events, fields, retention, and access.

Replace them by describing the actor, action, resource, condition, boundary, and expected behavior.

### 5.2. Verifiable

A requirement must have a way to confirm pass or fail:
- Automated tests.
- Effective configuration inspection.
- Code/IaC review.
- Runtime sampling.
- Access reviews.
- Restore/failure exercises.
- Vendor or governance system evidence.

If direct measurement is not possible, state the evaluation method, assumptions, and limitations. Do not write “the security team will check” in place of criteria.

### 5.3. Scoped

Explicitly specify:
- Service/API/asset/environment.
- Actor and resource.
- Data class or action.
- Region/tenant/client version if relevant.
- Included and excluded flows.

### 5.4. Owned and sourced

Each requirement should have an owner responsible for maintaining it, a source of origin, required reviewers/approvers, and a status. Without clear decision ownership, requirements are easily ignored or waived without authority.

### 5.5. Feasible and consistent

Requirements must be architecturally feasible and mutually consistent. If one requirement mandates immediate deletion of all data while another obligation requires preserving certain evidence, analyze scope and exceptions rather than arbitrarily picking one side.

### 5.6. Risk-prioritized

Not all requirements carry equal urgency. Prioritization should evaluate:
- Impact of failure.
- Exploitability and exposure.
- Affected population/assets.
- Detection capability and remediation time.
- Obligations/contractual deadlines.
- Dependency of other controls on it.

### 5.7. Traceable

A requirement should link to:
- Risk/objective/source.
- Design/control.
- Code/config/change.
- Test/acceptance criterion.
- Evidence/finding/exception.
- Owner and current status.

### Requirement structure template

| Field | Meaning |
| --- | --- |
| ID | Stable, unique identifier |
| Statement | Security condition that must be met |
| Rationale | Risk/objective addressed |
| Source | Risk, policy, contract, standard, or decision |
| Scope | Asset, service, environment, actor, data |
| Priority | Risk-based priority level |
| Owner | Responsible person/team |
| Acceptance criteria | Inspectable outcome |
| Verification method | Test, inspection, analysis, or operational review |
| Evidence reference | Where artifacts are stored when executed |
| Dependencies | Other required controls/requirements |
| Status | Draft, Approved, Implemented, Verified, Failed, Exception, Retired |
| Version/review date | When and which version was reviewed |

## 6. Writing requirements in an acceptance-ready structure

A helpful template:

> **[System/component] must [security behavior] for [actor/resource/data] when [condition], within [bounds/criteria], verified by [method/evidence].**

Example:

**Vague:**
> The API must protect customer data.

**Verifiable:**
> `report-api` must deny report read requests when the report's tenant does not match the tenant verified from the principal; responses must not contain report data and no export job may be created. Verified via two-tenant integration tests, spoofed tenant-header tests, and runtime verification on the assessed deployment.

This requirement specifies:
- Component: `report-api`.
- Behavior: deny.
- Resource: report.
- Context: trusted principal/tenant.
- Acceptance: no response data and no job created.
- Verification: integration tests and runtime verification.

### Another example: tokens in logs

**Vague:**
> Do not log sensitive information.

**Verifiable:**
> In-scope applications, gateways, and tracing collectors must not write raw access tokens, refresh tokens, or private keys to logs/traces; synthetic marker tests must confirm markers do not appear in inventoried log sources, while minimal security events continue to be emitted and source-health is verified.

### Acceptance criteria must be observable

Do not write “must work properly.” Specify:
- Allowed and prohibited outcomes.
- Test conditions and synthetic data.
- Observation points.
- Coverage level.
- Pass/fail/inconclusive rules.
- Version/environment.
- Limitations to record.

## 7. Common categories of security requirements

### 7.1. Identity and authentication

Requirements may include:
- Accept tokens/sessions only from approved issuers and audiences.
- Validate signature, expiry, and mandatory claims.
- MFA or step-up authentication for high-risk actions per policy.
- Session expiration/revocation per defined rules.
- Workload identities do not share unnecessary credentials.
- Reset/recovery flows are no weaker than primary authentication.
- Do not trust client-supplied identity headers.

Example requirement:

> `report-api` must only accept access tokens with valid signatures, configured issuer/audience, and active validity period; tokens with invalid issuer, invalid audience, expiration, or invalid signature must be rejected before data processing.

### 7.2. Authorization and least privilege

Requirements should specify:
- Actor, role/attribute, and action.
- Resource ownership/tenant scope.
- Purpose/case approval where needed.
- Field-level disclosure.
- Workload/service permissions.
- Admin/break-glass access.
- Revocation and access review.

Example:

> Every `report:read` and `report:export` operation must enforce server-side resource and tenant authorization; client-supplied tenant IDs must not serve as an authority source. Cross-tenant, missing-context, and role-only access attempts must be denied.

### 7.3. Data protection and privacy

Requirements may include:
- Use-case data minimization.
- Encryption in transit/at rest per baseline.
- Key lifecycle and separation of duties.
- Masking/pseudonymization where appropriate.
- Retention/deletion across copies.
- Access controls on data exports and signed URLs.
- Controls on vendor data sharing.
- No sensitive data in test fixtures/logs outside policy.

Example:

> `customer-summary` must return only fields approved for the status-viewing use case; schema changes adding sensitive fields must pass review and contract tests before release.

### 7.4. Input validation and output handling

Requirements:
- Validate type, range, length, format, and business invariants on the server.
- Reject malformed/oversized inputs within limits.
- Use parameterized queries or proper ORM bindings.
- Encode output per context.
- Never expose stack traces or internal details to clients.
- File uploads must validate type, size, content, and storage boundaries.
- Do not trust client-declared metadata or MIME types.

Example:

> `report-api` must constrain `pageSize` within approved bounds, reject negative or out-of-bounds values, and apply tenant/resource filters before returning data.

### 7.5. API and service-to-service

Requirements:
- TLS/mTLS and peer validation on in-scope hops.
- API schema/contract, versioning, and deprecation.
- Per-route authentication and authorization.
- Rate limiting/quotas on sensitive endpoints.
- Idempotency for actions with side effects.
- Webhook signature/replay handling.
- No fallback to plaintext or skipping certificate validation.
- Internal APIs are not implicitly trusted merely for residing on a private network.

### 7.6. Cryptography and key management

Requirements should specify:
- Which data/keys require protection and in which states.
- Protocol/algorithm baselines per versioned standards.
- Generation, issuance, storage, usage, and revocation sources for keys.
- Rotation/expiry and monitoring.
- Key access privileges and separation of duties.
- Behavior when KMS/secret manager fails.
- Do not invent algorithms or hardcode keys.

### 7.7. Logging, audit, and accountability

Requirements:
- Which events must be recorded.
- Which fields are recorded and which must be excluded.
- Required principal/action/resource/outcome/time/correlation fields.
- Integrity, access, retention, and source-health.
- Alerts when collectors lose event sources.
- Audit evidence for privileged actions.
- Do not log raw secrets or excessive payloads.

### 7.8. Secure configuration and infrastructure

Requirements:
- Secure defaults and deny-by-default.
- No unauthorized public storage/management endpoints.
- Scoped IAM/network policies.
- Secrets kept out of source/images/logs.
- IaC/config changes reviewed and tested.
- Runtime drift detected.
- Environments segregated and non-production data governed.

### 7.9. Secure development and software supply chain

Requirements:
- Code review and branch protection.
- Scoped SAST/SCA/secret scanning.
- Dependency inventory and risk-based vulnerability handling.
- Artifact provenance/integrity where applicable.
- Separated build/deploy identities.
- Pipelines cannot self-grant production permissions outside approved workflows.
- Release evidence links commit, artifact, and deployment.

A requirement should not merely state “run SAST.” It must specify **scope, rules/version, severity policy, finding handling, exceptions, evidence, and release conditions**. A green tool run that scans the wrong repository or lacks a dependency inventory does not prove the requirement is met.

### 7.10. Availability, resilience, and fail-secure behavior

Requirements:
- Timeouts, retries, backoff, and resource limits.
- Rate limiting/abuse prevention.
- Backups, restore, DR, and required RTO/RPO.
- Idempotency/reconciliation.
- Fail-secure when authN/authZ/KMS/TLS/audit fails.
- Scoped/owned/time-bound degraded mode.
- Recovery must not restore revoked permissions.

## 8. Security requirements and non-functional requirements

Security is often categorized under **quality attributes / non-functional requirements**, though many security requirements also specify concrete functional behaviors.

| Type | Example | Verification approach |
| --- | --- | --- |
| Security functional requirement | Users only read reports of authorized tenants | Authorization tests |
| Security non-functional requirement | In-scope connections must use baseline TLS | Handshake/config/runtime verification |
| Security operational requirement | Certificates must be monitored for expiration | Alert tests, inventory, and owner |
| Security process requirement | Trust-boundary changes must undergo threat review | PR/approval records |
| Security assurance requirement | Claims must link to deployment-bound evidence | Evidence register/reviewer |

For example, performance and security requirements can conflict: evaluating policy on every request increases latency. Do not drop checks simply to hit performance targets. You can optimize via caching, batching, or local policy evaluation, provided you prove freshness, revocation, and isolation still hold.

## 9. From risk scenario to requirement: execution method

### Step 1 – Describe the risk scenario

Example:

> An attacker compromises a tenant A user's session and modifies `reportId` to read a tenant B report. The API only validates the token without checking resource ownership.

Record:
- Asset: reports and financial data.
- Actor: user/attacker with a valid session.
- Entry point: `GET /reports/{reportId}`.
- Weakness: missing object-level authorization.
- Impact: cross-tenant data disclosure.
- Existing controls: OIDC, gateway, TLS.
- Control gap: no resource/tenant check.

### Step 2 – Write the security objective

> Ensure report data is disclosed only to principals authorized on that specific report within the corresponding tenant.

### Step 3 – Decompose into requirements

| ID | Requirement |
| --- | --- |
| **SR-REPORT-01** | The server must verify the principal from a validated token |
| **SR-REPORT-02** | The server must resolve tenant/resource ownership from a trusted data source |
| **SR-REPORT-03** | The API must deny any cross-tenant or missing-context request |
| **SR-REPORT-04** | Responses must contain only fields approved for the use case |
| **SR-REPORT-05** | Denied access must create no export job or side effect |
| **SR-REPORT-06** | Security events must record outcome and correlation without logging raw tokens |
| **SR-REPORT-07** | CI must execute positive/negative tests for the above cases |

### Step 4 – Select controls

- OIDC resource server validation.
- `ReportAccessPolicy` checking actor/resource/tenant.
- Repository query with trusted tenant scope.
- Response DTO allowlist.
- Audit events and log redaction.
- Integration/contract tests in the pipeline.

### Step 5 – Define acceptance criteria

- Tenant A user reads report A: allowed.
- Tenant A user reads report B: denied.
- Spoofed tenant header: does not alter trusted tenant context.
- Missing tenant context: denied.
- No export job created when authorization fails.
- Logs contain no tokens or raw reports.
- Tests execute against the exact artifact/build.

### Step 6 – Retain evidence and handle gaps

Link requirements to test results, commits, artifact digests, deployments, runtime policies, and reviewers. If a test has not run or does not cover legacy endpoints, record `NOT_RUN` or `INCONCLUSIVE`; never infer PASS.

## 10. Classifying and prioritizing requirements

Requirements can be classified by criticality and risk, using **consistent, organization-approved criteria**.

### Priority examples

| Priority | Interpretation | Example |
| --- | --- | --- |
| **Critical** | Failure may cause severe harm or violate release criteria | Preventing cross-tenant disclosure, protecting admin credentials |
| **High** | Significant risk requiring pre-release treatment per policy | TLS peer validation, export authorization |
| **Medium** | Moderate risk or acceptable compensating controls in scope | Hardening a low-sensitivity internal endpoint |
| **Low** | Low-impact improvement still requiring an owner and due date | Improving metadata for auditability |

Priority is not a universal risk score. Consider impact, likelihood, exposure, exploitability, control coverage, obligations, and business context. Never lower priority solely because remediation is hard.

### Must/Should/Could

MoSCoW can help manage scope:
- **Must:** mandatory condition for release/operation.
- **Should:** expected to be implemented; exceptions require justification and an owner.
- **Could:** enhancement schedulable later.

Never use **Could** to downgrade a mandatory obligation or unacceptable risk. Clear rules must define who sets priorities and approves exceptions.

## 11. Security requirements must be verifiable in CI/CD

A requirement living only in a backlog is easily forgotten. Where appropriate, automate checks in the pipeline.

### Example pipeline

~~~mermaid
flowchart TD
    PR["Pull request"] --> REVIEW["Code review + requirement impact"]
    REVIEW --> STATIC["SAST / SCA / secret scan"]
    STATIC --> UNIT["Unit tests"]
    UNIT --> CONTRACT["API/schema/authorization contract tests"]
    CONTRACT --> BUILD["Build artifact + digest"]
    BUILD --> DEPLOYTEST["Deploy test environment"]
    DEPLOYTEST --> NEGATIVE["Security integration / negative tests"]
    NEGATIVE --> APPROVAL["Review evidence + release approval"]
    APPROVAL --> PROD["Production deployment"]
    PROD --> RUNTIME["Runtime config / telemetry / drift checks"]
    RUNTIME --> REVIEW2["Continuous assurance and reassessment"]
~~~

### Example quality gates

| Gate | Supported requirement | Condition |
| --- | --- | --- |
| Secret scanning | Keep secrets out of repositories | Real secrets handled per incident/remediation policy |
| SAST | Secure coding requirements | Findings triaged by risk, not merely counted |
| SCA | Dependency/vulnerability requirements | Version, exposure, fix/exception with owner |
| Unit tests | Validation/policy logic | Positive and negative behavior |
| Contract tests | API/event schemas and field allowlists | Consumers/producers cannot silently expand data exposure |
| Integration tests | DB/IAM/TLS/authZ | Correct dependency behavior and error paths |
| IaC policy | Network/storage/IAM baseline | Effective planned config conforms to policy |
| Artifact verification | Provenance/integrity | Digest/signature per process |
| Runtime checks | Deployed control effectiveness | Actual config, routes, roles, and evidence freshness |

Not every requirement can be verified entirely in CI. For instance, access reviews, vendor assurance, and restore exercises require dedicated processes/activities; CI may check triggers or evidence freshness, but cannot replace actual operational evaluations.

## 12. Java/Spring Boot example: turning a requirement into code and tests

### 12.1. Sample requirement

**SR-REPORT-03:** `report-api` must deny report read requests if the principal's verified tenant does not match the report's tenant. Client-supplied tenant IDs must not be used as an authority source.

Acceptance criteria:
- Authorized principal and same-tenant report: allowed.
- Principal from a different tenant: denied.
- Missing tenant context: denied.
- Spoofed `X-Tenant-Id` header does not alter the trusted tenant.
- When denied, no report content is returned and no side effects occur.

### 12.2. Policy logic

~~~java
import java.util.Objects;

public final class ReportAccessPolicy {

    public record Actor(String principalId, String trustedTenantId) {}

    public record Report(String reportId, String tenantId) {}

    public boolean mayRead(Actor actor, Report report) {
        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(report, "report");

        if (actor.principalId() == null
                || actor.trustedTenantId() == null
                || report.tenantId() == null) {
            return false;
        }

        return actor.trustedTenantId().equals(report.tenantId());
    }
}
~~~

This is a minimal illustrative policy. A real application also checks the `REPORT_READ` permission, resource state, classification, delegated/support access, purpose, and business rules. `trustedTenantId` must come from a server-verified authenticated context/relationship, never a request header.

### 12.3. JUnit tests

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ReportAccessPolicyTest {

    private final ReportAccessPolicy policy = new ReportAccessPolicy();

    @Test
    void allowsSameTenant() {
        var actor = new ReportAccessPolicy.Actor("user-01", "tenant-A");
        var report = new ReportAccessPolicy.Report("report-01", "tenant-A");

        assertTrue(policy.mayRead(actor, report));
    }

    @Test
    void deniesCrossTenant() {
        var actor = new ReportAccessPolicy.Actor("user-01", "tenant-A");
        var report = new ReportAccessPolicy.Report("report-02", "tenant-B");

        assertFalse(policy.mayRead(actor, report));
    }

    @Test
    void deniesMissingTenantContext() {
        var actor = new ReportAccessPolicy.Actor("user-01", null);
        var report = new ReportAccessPolicy.Report("report-01", "tenant-A");

        assertFalse(policy.mayRead(actor, report));
    }

    @Test
    void deniesMissingReportTenant() {
        var actor = new ReportAccessPolicy.Actor("user-01", "tenant-A");
        var report = new ReportAccessPolicy.Report("report-01", null);

        assertFalse(policy.mayRead(actor, report));
    }
}
~~~

Unit tests verify policy logic against synthetic inputs. They do not prove the controller extracts identity properly, that the repository never queries out of scope, or that other routes do not bypass policy. Integration tests and runtime evidence are required.

### 12.4. Tenant-scoped repository query

~~~sql
SELECT r.id, r.status, r.updated_at
FROM reports r
WHERE r.id = :reportId
  AND r.tenant_id = :trustedTenantId;
~~~

`trustedTenantId` must come from the authenticated principal and server-side policy. When no record is found, responses can be shaped uniformly to avoid disclosing whether a record exists in another tenant. Never use a `tenantId` from the query string as an authority source.

### 12.5. Controller/service flow

~~~java
public ReportSummary getReport(
        AuthenticatedActor actor,
        String reportId) {

    Report report = repository.findById(reportId)
            .orElseThrow(ReportNotFoundException::new);

    if (!accessPolicy.mayRead(
            new ReportAccessPolicy.Actor(
                    actor.principalId(), actor.trustedTenantId()),
            new ReportAccessPolicy.Report(
                    report.id(), report.tenantId()))) {
        throw new AccessDeniedException("Access denied");
    }

    return new ReportSummary(
            report.id(), report.status(), report.updatedAt());
}
~~~

This illustrates the flow. For sensitive data, use a tenant-filtered query projection directly at the database layer to avoid loading out-of-scope records prior to checking. Check consistency between authorization and data access to prevent TOCTOU when ownership changes.

### 12.6. Additional integration tests needed

| Test | Scenario | Outcome |
| --- | --- | --- |
| INT-01 | Valid token, same tenant | Returns summary matching contract |
| INT-02 | Valid token, different tenant | 403/404 per policy, no body returned |
| INT-03 | Spoofed tenant header | Does not alter trusted tenant context |
| INT-04 | Token with wrong issuer/audience | 401, repository not called |
| INT-05 | Non-existent report | Response discloses no data |
| INT-06 | Authorization denied | No export job created |
| INT-07 | Audit collector outage | Behavior matches audit/degraded-mode requirement |
| INT-08 | Ownership changes mid-flow | Transaction/consistency controlled per design |

## 13. Requirements for APIs, events, and data contracts

An API can enforce authorization and still return excessive data. Therefore, requirements must cover **field-level disclosure, event consumers, and copies**.

### Example API contract

| Field | Status read use case | Approved support use case | Notes |
| --- | --- | --- | --- |
| reportId | Yes | Yes | Reference |
| status | Yes | Yes | Status |
| updatedAt | Yes | Yes | Metadata |
| customerEmail | No | Possibly | Only when needed and permitted |
| bankAccount | No | Not by default | Sensitive data |
| internalRiskScore | No | Not by default | Internal/derived data |
| accessToken | No | No | Never include in response |

Requirement:
> Responses for each API version must contain only fields within the contract approved for the use case and actor; new fields or classification changes must pass review and contract tests prior to release.

### Event contracts

- Producers publish only fields needed for the consumer's purpose.
- New consumers must be reviewed before receiving subscriptions.
- Schema evolution must not automatically expand data disclosure.
- DLQ/replay paths have distinct permissions and retention.
- Events must carry version, source, event ID, and necessary metadata; no secrets/excessive raw payloads.

### Export contracts

- Export scope includes tenant, resource population, columns, purpose, and owner.
- Jobs store required approval/context and expiry.
- Workers validate jobs before running.
- Files have storage policies, TTLs, and download authorization.
- Signed URLs have risk-appropriate scope and lifetime.
- Job retries/replays must not broaden permissions or create uncontrolled copies.

## 14. Security requirements for logging and evidence

Logging is a dedicated security requirement domain because logs both aid investigation and risk becoming a leakage vector.

A good requirement should specify:
- Which events must be logged.
- Which actor/resource/action/outcome fields must be stored.
- Which data is prohibited from logging.
- How logs are protected, accessed, retained, and deleted.
- How disconnected log sources are detected.
- Who has read/modify/delete permissions.
- Which version/deployment audit evidence maps to.

Example:
> Every report export must generate a security audit event containing actor reference, tenant/resource reference, action, outcome, timestamp, and correlation ID; the event must not contain raw access tokens or full report payloads. If the audit store is unavailable, export behavior must follow the approved degraded-mode policy.

Tests can inject synthetic markers and inspect application logs, gateways, APM, queues, and SIEM while verifying source-health to avoid concluding PASS when a collector has dropped data.

## 15. Security requirements for secrets and cryptography

Sample requirements:

| ID | Requirement | Verification method |
| --- | --- | --- |
| **SR-CRYPTO-01** | In-scope connections must use approved baseline TLS and peer validation | Handshake, wrong-CA/hostname tests |
| **SR-CRYPTO-02** | Private keys must not be committed to source, images, or logs | Secret scan, artifact scan, access review |
| **SR-CRYPTO-03** | Keys/certificates have owners, expiry, rotation, and incident processes | Inventory, alert/rotation tests |
| **SR-CRYPTO-04** | On KMS failure, services must not fall back to default keys or plaintext | KMS failure-injection |
| **SR-SECRET-01** | Secrets are issued per workload identity and least-privilege scope | IAM snapshot, unauthorized access tests |
| **SR-SECRET-02** | Revoked credentials cannot be used beyond the policy window | Revoke/rotation integration tests |

Do not hardcode a fixed algorithm or duration without an applicable baseline. Requirements should reference a versioned security standard and specify the verification method.

## 16. Requirements for secure development and supply chain

Security requirements do not live solely in the runtime application. Build/deploy pipelines also hold authority over production.

Examples:
- Pull requests modifying security-sensitive code must receive review per branch policy.
- CI must detect secrets within the inspected repository/artifact scope.
- Dependency vulnerabilities must be triaged by risk with an owner and deadline.
- Build artifacts carry digests/provenance for reconciliation with deployment.
- Build identities cannot self-grant production privileges outside approved workflows.
- IaC changes must pass policy checks before deployment.
- Production config drift must trigger an alert/finding.
- Release evidence must link commit, artifact, and deployment.

A requirement should not merely state “run SAST.” It must specify **scope, rules/version, severity policy, finding handling, exceptions, evidence, and release conditions**. A green tool run that scans the wrong repository or lacks a dependency inventory does not prove the requirement is met.

## 17. Handling conflicting, unclear, and infeasible requirements

Conflicts frequently arise across security, usability, performance, availability, privacy, retention, and contractual obligations.

### Examples

- Product wants support to view all data for fast resolution; privacy requires viewing only fields needed for the case.
- Availability wants the system to continue during an IdP outage; security requires denying access when identity cannot be verified.
- Retention requires early data deletion; an incident/legal hold may require preserving certain evidence within a valid scope.
- Performance wants to cache authorization; revocation requires revoked permissions to take effect promptly.

### How to handle

1. Explicitly document both requirements and each requirement's source.
2. Identify the asset, actor, action, impact, and risk under each option.
3. Evaluate alternative architectures: field-level access, bounded caching, async workflows, durable audit, or degraded modes.
4. Identify the authorized decision-maker and who holds residual risk.
5. Record rationale, scope, expiration, compensating controls, and review triggers.
6. Translate the decision into requirement/design updates and new tests.

Never resolve a conflict by quietly dropping a security requirement or writing a perpetual exception. Until an authorized decision exists, keep the requirement in **BLOCKED/OPEN** state per internal workflow.

## 18. Traceability: connecting requirements to code, tests, and evidence

Traceability answers **where a requirement is implemented, how it is tested, and whether it currently holds**.

### Sample traceability matrix

| Risk | Objective | Requirement | Control | Test | Evidence |
| --- | --- | --- | --- | --- | --- |
| Cross-tenant read | Confidentiality | SR-REPORT-03 | Object-level authZ | INT-02, INT-03 | CI run, deployment, policy snapshot |
| Token leakage | Secret protection | SR-LOG-01 | Redaction at source | LOG-01 | Synthetic marker scan, source-health |
| Plaintext internal hop | Transport confidentiality | SR-CRYPTO-01 | TLS/mTLS | TLS-01, TLS-02 | Handshake/config snapshot |
| Worker overprivilege | Least privilege | SR-IAM-01 | Scoped workload role | IAM-03 | Effective IAM + deny test |
| Duplicate payment | Integrity | SR-ASYNC-01 | Idempotency/outbox | ASYNC-04 | Duplicate delivery test |
| Untrusted release | Supply-chain integrity | SR-SDLC-01 | Artifact provenance/review | CI-06 | Digest, provenance, approval |

### Bidirectional traceability

- **Forward traceability:** from risk/requirement to design, code, tests, and evidence. Helps uncover requirements lacking implementation or tests.
- **Backward traceability:** from code, endpoints, configurations, vendors, or tests back to requirements/risks. Helps spot unreviewed changes or controls that no longer serve a clear purpose.

A requirement lacking tests/evidence is not automatically useless, but it needs a verification plan and an owner. A control tracing back to no risk or objective may be redundant, mis-scoped, or missing rationale.

### When a requirement changes

Changing a requirement calls for evaluating:
- Which APIs/schemas/consumers are affected?
- Which code/configs/tests need updates?
- Which security controls depend on it?
- Is prior evidence still valid?
- Is retesting needed in other environments?
- Do risk/residual risk and approvals change?

Never reuse old reports if artifacts, configs, policies, dependencies, or scope changed in ways affecting the conclusion.

## 19. Requirement lifecycle and states

A simple lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Reviewed: Clear source / scope / wording
    Reviewed --> Approved: Owner and authority accept
    Reviewed --> Draft: Needs clarification
    Approved --> Implemented: Control implemented
    Implemented --> Verified: Tests and evidence pass
    Implemented --> Failed: Tests fail
    Failed --> Remediating: Owner and plan assigned
    Remediating --> Implemented: Fix deployed
    Verified --> Reassess: Change / trigger
    Reassess --> Reviewed
    Approved --> Exception: Valid risk decision
    Exception --> Reassess: Expired or triggered
    Verified --> Retired: Asset/use case retired under control
~~~

### Suggested states

| State | Meaning |
| --- | --- |
| **DRAFT** | Being gathered/authored, not yet reviewed |
| **REVIEWED** | Checked for clarity, source, and verifiability |
| **APPROVED** | Accepted by owner/authority |
| **IMPLEMENTED** | Control deployed, but verification evidence is insufficient |
| **VERIFIED** | Verified as passing within a defined scope and version |
| **FAILED** | Evidence shows non-conformance |
| **INCONCLUSIVE** | Insufficient data/coverage to conclude |
| **EXCEPTION** | Residual risk accepted per authority and expiration |
| **RETIRED** | Requirement no longer applies after controlled retirement of asset/use case |

Do not equate IMPLEMENTED with VERIFIED; do not equate EXCEPTION with VERIFIED. A requirement may need reassessment on incidents, threat changes, new services, vendor changes, data flow changes, or exception expiration.

## 20. Security assurance: how to verify requirements

### 20.1. Verification methods

| Method | When appropriate | Limitations |
| --- | --- | --- |
| **Test** | Behavior where inputs can be supplied and outputs observed | Only covers tested scenarios |
| **Inspection** | Reviewing code, configs, policies, IaC, architecture | Source may differ from runtime |
| **Analysis** | Threat modeling, static analysis, dependency analysis | Depends on model/rules and coverage |
| **Demonstration** | Executing a workflow under observation | May miss failure/negative paths |
| **Operational review** | Access reviews, key rotation, backups, alerts, vendor evidence | Depends on review cadence and completeness |
| **Runtime verification** | Effective IAM, routes, TLS, deployment/config, log sources | Reflects only the observed scope/time |

### 20.2. Acceptance criteria

For each requirement, define:
- **Preconditions:** identity, role, data, environment, policy version.
- **Action:** operation to test.
- **Expected allowed behavior:** permitted case.
- **Expected denied behavior:** prohibited case.
- **Side effects:** whether jobs, events, files, or database writes occur.
- **Observability:** which events/evidence must appear.
- **Scope/coverage:** endpoints, tenants, regions, versions.
- **Result rule:** PASS, FAIL, INCONCLUSIVE, NOT_RUN.
- **Reviewer:** confirmer and timestamp.

### 20.3. PASS is more than green tests

A requirement can be marked PASS when:
- Appropriate tests ran on the exact version/scope.
- Actual results satisfy acceptance criteria.
- Relevant runtime/config evidence is present if operational aspects apply.
- No unresolved findings invalidate the claim.
- Evidence provenance is complete and reviewed.
- Limitations/residual risk are explicitly documented within acceptance criteria.

If tests did not run, the environment was wrong, a scanner lost its source, or a route is uninventoried, conclude NOT_RUN or INCONCLUSIVE—never infer PASS.

## 21. Evidence register for security requirements

### YAML template

Placeholder values in the template must be replaced with real references; they are not collected evidence.

~~~yaml
requirement_id: SR-REPORT-03
title: "Prevent cross-tenant report access"
service: report-api
requirement_version: "2.1"
status: VERIFIED
source:
  risk_ids: [RISK-REPORT-01]
  objective_ids: [OBJ-CONFIDENTIALITY]
  policy_refs: ["<APPROVED_ACCESS_POLICY_VERSION>"]
scope:
  environments: ["production"]
  endpoints: ["GET /reports/{reportId}"]
  actors: ["authenticated-customer"]
  resources: ["tenant-scoped-report"]
statement: >
  The API denies access when the trusted tenant context of the principal
  does not match the tenant assigned to the requested report.
acceptance_criteria:
  - "Same-tenant authorized read returns only approved fields"
  - "Cross-tenant read is denied without report content"
  - "Client-supplied tenant header cannot change trusted context"
  - "Denied request creates no export job or data side effect"
verification:
  methods: ["integration-test", "runtime-review"]
  test_refs:
    - "<SAME_TENANT_POSITIVE_TEST>"
    - "<CROSS_TENANT_NEGATIVE_TEST>"
    - "<SPOOFED_TENANT_HEADER_TEST>"
  source_commit: "<COMMIT_ID>"
  artifact_digest: "<ARTIFACT_DIGEST>"
  deployment_id: "<DEPLOYMENT_ID>"
  runtime_policy_ref: "<EFFECTIVE_POLICY_VERSION>"
  assessed_at: "<ISO_8601_UTC>"
  reviewer: "<AUTHORIZED_REVIEWER>"
evidence:
  refs:
    - "<CI_TEST_REPORT>"
    - "<RUNTIME_CONFIG_SNAPSHOT>"
    - "<SANITIZED_AUDIT_SAMPLE>"
limitations: "<KNOWN_UNTESTED_PATHS_OR_REGIONS>"
findings: []
exception_ref: null
residual_risk: "<REVIEWED_RISK_STATEMENT>"
reassessment_triggers:
  - "Authorization policy or tenant model changes"
  - "New report endpoint or export path"
  - "Identity provider, database or service boundary changes"
~~~

Do not store raw tokens, passwords, private keys, or real customer records in the register. Evidence requires access control, integrity protection, and retention; `evidence.refs` should point to approved repositories.

### Minimal traceability table template

| Requirement ID | Owner | Priority | Test refs | Evidence ref | Status | Review trigger |
| --- | --- | --- | --- | --- | --- | --- |
| SR-REPORT-03 | API Team | Critical | INT-02/03 | EV-REPORT-03 | Verified | AuthZ/schema change |
| SR-LOG-01 | Platform Team | High | LOG-01 | EV-LOG-01 | Inconclusive | New collector |
| SR-CRYPTO-01 | Platform Team | High | TLS-01/02 | EV-TLS-01 | Implemented | CA/client/route change |
| SR-IAM-01 | Cloud Owner | Critical | IAM-03 | EV-IAM-01 | Failed | Role/policy change |

## 22. Managing exceptions and residual risk

Not every requirement can be satisfied immediately. However, exceptions must be explicitly governed.

An exception record needs:
- Affected requirement/risk.
- Rationale and evidence for why it cannot be met yet.
- Exact scope (asset, endpoint, tenant, environment).
- Impact and residual risk.
- Compensating controls and how they are verified.
- Authorized risk owner approving it.
- Expiration date or review condition.
- Remediation plan and milestones.
- Triggers to revoke the exception if risk rises or compensating controls fail.

**An exception does not make a requirement VERIFIED.** Record EXCEPTION alongside the actual technical control state separately. Never use exceptions to hide findings or prolong an unowned gap.

## 23. Change management and continuous assurance

Security requirements can become invalid when a system changes.

### Review triggers

| Change | Potentially affected requirements | Action |
| --- | --- | --- |
| Adding endpoint/API version | Authentication, authorization, rate limit, schema | Threat review, contract tests, negative tests |
| Adding field/data class | Data minimization, classification, logging, retention | Data owner/privacy review, field tests |
| Adding tenant or changing ownership model | Tenant isolation, cache, DB policy | Cross-tenant tests and IAM review |
| Adding worker/queue consumer | Workload identity, event scope, replay, audit | Consumer authorization and duplicate tests |
| Changing IdP/issuer/claims | Authentication, session, principal mapping | Token negative tests, rollout verification |
| Changing CA/KMS/keys | TLS, encryption, key lifecycle | Rotation/invalid-key tests |
| Adding vendor/region | Data sharing, trust boundary, residency/contract | Vendor review, DFD, and evidence |
| Changing CI runner/build workflow | Supply-chain integrity, deployment privileges | CI IAM tests, provenance verification |
| Changing logging/APM | Secret redaction, audit, source completeness | Synthetic marker/source-health tests |
| Changing backup/DR | Retention, recovery, access separation | Restore exercises, permission reviews |
| Incident/finding | Related requirements/controls | Reassess, remediate, retest |

### Continuous assurance does not mean testing everything every minute

Cadence and triggers should follow:
- Criticality and risk changes.
- Rate of policy/identity/data-flow change.
- Evidence expiration and audit needs.
- Reliable automation feasibility.
- Cost and impact of tests.
- Immediate triggers such as incidents, key compromise, or privilege changes.

Use CI for code/schema/config, scheduled checks for IAM/certificates/evidence freshness, and periodic exercises for backup/incident response. Keep owners and scopes clear.

## 24. Metrics for governing requirement quality

| Metric | What it measures | Interpretation limits |
| --- | --- | --- |
| % critical assets with requirements/owners | Governance coverage | Does not prove requirements are right |
| % requirements with acceptance criteria | Verifiability | Does not prove tests ran |
| % requirements with risk/source trace | Source quality and rationale | Sources may be outdated |
| % requirements with test/evidence refs | Traceability | Links might point to unsuitable evidence |
| % critical requirements VERIFIED | Verified conformance | Depends on scope/coverage and freshness |
| Count of INCONCLUSIVE/NOT_RUN requirements | Assurance gaps | Should not be forced to 0 by lowering criteria |
| Count of overdue exceptions | Unresolved risk | Does not reflect full residual risk |
| Time from finding to retest | Remediation effectiveness | Closed ticket does not prove fix |
| Count of changes without impact review | Change governance gap | Requires reconciling against complete change inventory |
| Evidence freshness/source health | Artifact reliability | Fresh evidence can still have wrong scope |

Avoid KPIs like “100% requirements Verified” if teams feel pressured to flip INCONCLUSIVE into PASS to meet the target. Good metrics expose gaps and support decisions rather than encouraging concealment.

## 25. Roles and responsibilities

| Role | Responsibility | Output |
| --- | --- | --- |
| **Business/Product Owner** | Business purpose, use cases, acceptance, and priorities | Business objectives, use-case scope |
| **System/Asset Owner** | Asset classification, impact, and ownership | Asset/data inventory |
| **Security Architect/AppSec** | Threat modeling, requirement review, control mapping | Security requirements, threat models |
| **Privacy/Legal/Compliance** | Confirm obligations within applicable scope | Obligation mapping and decisions |
| **Developer/Tech Lead** | Impact analysis, implementation, and unit/integration tests | PRs, implementation, test evidence |
| **QA/Security Tester** | Positive/negative/abuse/failure tests | Test plans, results, defects |
| **Platform/Ops/SRE** | IAM, TLS, KMS, logging, backups, and runtime evidence | Effective configs, operational records |
| **GRC/Control Owner** | Requirement register, review cadence, exceptions | Register, assessments, exception records |
| **Risk Owner** | Approve risk treatment and residual risk within authority | Risk decisions |
| **Assessor/Audit** | Independent review when needed, verify evidence and retests | Assessment reports, findings |

Roles may be combined in smaller organizations, but clearly distinguish **who proposes, who reviews, who approves, who implements, and who accepts residual risk**. Requirement authors do not automatically hold authority to accept all related risks.

## 26. Case study: security requirements for a multi-tenant reporting platform

### Context

A Java/Spring Boot platform includes:
- `report-api` serving customers and support agents.
- OIDC identity provider.
- PostgreSQL storing reports and metadata.
- Kafka distributing export jobs.
- `export-worker` generating CSV files.
- Object storage and signed download URLs.
- API gateway, APM/SIEM, and backup/DR.
- CI/CD deploying to Kubernetes.

Product asks: “Support agents need to view and export reports to assist customers faster.”

### Analysis steps

The team discovers:
1. The support role can view reports of every tenant.
2. The API takes `tenantId` from a client-supplied header.
3. `ReportEntity` is returned directly, including email and internal risk score.
4. The worker uses an IAM role with read access to all buckets.
5. APM logs raw requests/responses of the export endpoint.
6. Jobs can retry after a user's permission is revoked.
7. Signed URLs lack an appropriate expiration.

### Translating into requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| **SR-01** | Support may only view reports belonging to assigned and approved cases; all decisions enforced server-side | Critical |
| **SR-02** | Tenant context is derived from verified identity/relationships; client headers cannot alter context | Critical |
| **SR-03** | Responses contain only fields approved for the customer/support use case | High |
| **SR-04** | Worker only accesses buckets/prefixes required for a verified export job | Critical |
| **SR-05** | Export jobs validate permissions and expiry at execution time per approved workflow | High |
| **SR-06** | APM/gateway/application logs contain no raw tokens or report payloads | High |
| **SR-07** | Signed URLs bound resource, duration, and download authorization per policy | High |
| **SR-08** | API/schema/role/consumer changes trigger relevant reviews and tests | High |
| **SR-09** | Cross-tenant/export findings have owners, remediation, retests, and evidence | High |

### Representative acceptance criteria

**SR-01**
- Support with valid case and matching tenant: views only required fields.
- Support without a case or outside assignment: denied.
- Client-supplied case ID/tenant ID does not elevate permissions.
- Case closed/revoked before execution: job follows updated policy or an approved time-bound snapshot.
- Denied actions create no files or signed URLs.

**SR-04**
- Worker can write files to assigned bucket/prefix.
- Worker reading another bucket is denied.
- `report-api` credentials cannot act as worker admin.
- Runtime IAM policy matches approved scope.

**SR-06**
- Synthetic token/payload markers do not appear in inventoried log sources.
- Minimal security audit events still contain actor/resource/outcome/correlation.
- Source-health confirms collectors are receiving data.
- Log access/retention has an owner and policy.

### Tests and evidence

| Test | Expected result | Evidence |
| --- | --- | --- |
| Same-tenant customer reads report | Returns approved summary only | CI test + runtime response |
| Different-tenant customer reads report | Denied, no content | Negative test |
| Support without a case | Denied | Policy test + audit event |
| Spoofed tenant/case header | Does not change trusted context | Integration test |
| Worker reads out-of-scope bucket | IAM deny | Effective IAM snapshot + access test |
| Job retries after revocation | Creates no unauthorized export | Async integration test |
| APM raw marker scan | No prohibited markers found, source healthy | Sanitized scan report |
| Signed URL after expiry | Download denied | Storage test |
| API/schema change | CI gate requires review/contract tests | PR/change record |

### Assurance claim

> Within the scope of customer/support read and export flows of the assessed production deployment, tenant and case contexts are verified server-side; support reads only reports belonging to assigned cases; responses and exports contain only approved fields; the worker is restricted to required buckets/prefixes; jobs are revalidated against policy at execution time; in-scope inspected logs contain no raw tokens or report payloads. Unverified vendors, legacy routes, and regions are explicitly documented.

The claim is only satisfied when evidence matches the exact commit, artifact, deployment, runtime policy, test coverage, and reviewer. Having a requirement in the backlog or a closed ticket is insufficient.

## 27. Hands-on exercise

**Scenario:** a Spring Boot application handles orders and customer records. The system has a gateway, OIDC, PostgreSQL, Redis, Kafka, an export worker, object storage, SIEM, CI/CD, and backups. The initial Product request is simply:

> “Protect customer data and let support resolve issues quickly.”

During review, the team finds:
- The API returns raw entities.
- Support holds a generic role without checking case/tenant.
- The worker has broad storage permissions.
- Authorization caching does not bind policy versions.
- The gateway logs the Authorization header.
- The broker has a plaintext listener.
- The CI runner holds permission to modify production IAM.
- Backups lack restore evidence.
- Several legacy routes are uninventoried.

### Tasks

1. Identify at least **six assets** and their security objectives.
2. Write **five risk scenarios** specifying actor, entry point, weakness, and impact.
3. Convert the Product request into at least **10 security requirements** with ID, owner, priority, scope, and source.
4. Write acceptance criteria for the three most critical requirements.
5. Map each requirement to controls, tests, and evidence.
6. Design at least **10 positive/negative/integration tests**, covering cross-tenant, case approval, cache revocation, worker IAM, token logging, TLS, CI privileges, backup restore, and legacy routes.
7. Resolve the conflict between support convenience and least privilege.
8. Draft an exception record for a legacy route that cannot be fixed immediately, including risk owner, expiry, compensating controls, and retest.
9. Define review triggers when adding new fields, API versions, vendors, or consumers.
10. Write an assurance claim with scope and limitations; state PASS/FAIL/INCONCLUSIVE conditions.

### Sample solution guide

| Gap | Needed requirement | Verification |
| --- | --- | --- |
| API returns raw entity | Response field allowlist per use case | Contract tests and runtime responses |
| Generic support role | Case/resource/tenant authorization | Negative tests with wrong/missing case |
| Broad worker IAM | Scoped workload permissions | Effective IAM and deny tests |
| Stale cache | Policy version/TTL/revocation behavior | Revocation/cache invalidation tests |
| Tokens in logs | Redaction at source and log source inventory | Synthetic marker tests |
| Plaintext broker | TLS/peer validation for producers/consumers | Handshake and plaintext listener tests |
| Overprivileged CI runner | Separated build/deploy and approvals | IAM denied-change tests |
| Missing backup restore evidence | Restore/integrity/permission requirements | Restore exercises |
| Uninventoried legacy routes | Endpoint discovery and authorization baseline | Route/bypass tests |

### Advanced question

A requirement states: “100% of APIs must require authentication.” Every endpoint requires a valid JWT, yet a tenant A user can change an ID to view tenant B's data.

**Is the requirement satisfied?**

**Guidance:** the authentication requirement may be met within test scope, but the confidentiality/tenant isolation objective is not met due to missing object-level authorization. Separate requirements for resource/action/tenant checks, negative tests, and evidence are needed. Never use one satisfied requirement to infer full security assurance.

## 28. Common mistakes

| Misconception | Why is it wrong? | Appropriate practice |
| --- | --- | --- |
| “A security requirement is a sentence in a policy.” | Policies are typically principle-level without acceptance criteria | Translate into concrete, verifiable requirements |
| “Having a WAF satisfies API security requirements.” | A WAF does not replace object authorization/business logic | Map controls to attack paths |
| “A logged-in user may read data.” | Authentication does not replace authorization | Principal/action/resource/tenant checks |
| “Longer requirements are more complete.” | Bundling many conditions prevents clear testing | Split into atomic requirements and link them |
| “All security requirements are non-functional.” | Some requirements describe concrete functional behavior | Classify by behavior and quality attribute |
| “Green SAST means secure.” | SAST has coverage and scope limits | Combine tests, reviews, and runtime evidence |
| “Having a test ref means verified.” | The test might not have run or ran on the wrong artifact | Check results, version, scope, and reviewer |
| “A deployed control satisfies the requirement.” | The control may be misconfigured or lack coverage | Operating effectiveness verification |
| “One requirement can represent every risk.” | Different risks require different objectives/criteria | Multi-dimensional traceability |
| “Client tenant ID suffices for authorization.” | Clients can spoof values | Trusted server-side identity/context |
| “Approved exception means requirement is satisfied.” | Risk acceptance does not change technical state | Track exceptions and residual risk separately |
| “Ticket Done means finding is closed.” | May not be deployed or retested | Actual-state verification |
| “Zero findings means zero issues.” | Tests/sources/coverage may be missing | Mark INCONCLUSIVE when evidence is lacking |
| “One audit suffices for the lifecycle.” | Code, configs, threats, and vendors change | Continuous assurance and reassessment triggers |
| “Every requirement must be automated in CI.” | Reviews, vendor checks, and restores need other methods | Combine CI, scheduled reviews, and exercises |
| “Setting a 100% PASS KPI improves security.” | Encourages hiding INCONCLUSIVE/FAIL | Measure coverage, freshness, gaps, and remediation |
| “Legal rules can be guessed from field names.” | Obligations depend on jurisdiction and context | Legal/privacy owners confirm sources |
| “Unowned requirements can still be tracked.” | Nobody is accountable for maintenance or decisions | Assign owners and authority |

## Key takeaways

- A **security requirement** specifies a security condition the system must meet; distinguish it from objectives, policies, controls, implementation tasks, tests, and evidence.
- Requirements must stem from **assets, risks, threat models, architecture, obligations, and real workflows**, with clear sources and scope.
- A good requirement has a **stable ID, unambiguous statement, rationale, owner, priority, acceptance criteria, verification method, and traceability**.
- Convert risk into the chain **risk → objective → requirement → control → test → evidence → finding → remediation/retest**; never jump straight from risk to tools.
- Security requirements must cover identity, authorization, data/privacy, APIs, cryptography, secrets, logging, supply chain, infrastructure, resilience, and recovery in context.
- **IMPLEMENTED does not mean VERIFIED**; green tests are insufficient if scope, artifact, or environment are wrong or runtime evidence is absent.
- Exceptions must have authority, scope, residual risk, compensating controls, expiry, and review triggers; they never turn a FAILED requirement into PASS.
- Secure development requires managing requirements across the lifecycle and reassessing on changes to endpoints, data flows, identities, vendors, pipelines, configurations, or incidents.
