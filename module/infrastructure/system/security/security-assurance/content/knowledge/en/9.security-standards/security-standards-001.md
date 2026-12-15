# Standards and Guidelines in Security Assurance

A development team receives two documents about API security. The first document requires: **"Every API returning customer data must check permissions on the exact object and tenant before returning data."** The second document suggests: **"For Spring Boot applications, permission checks should be implemented in the service layer and integration tests should be added for cross-tenant access cases."**

After a review, the team chooses an authorization library different from the example in the second document. An auditor asks: **"Is this a policy violation?"** The answer depends on whether the organization has clearly distinguished between a **standard** (a mandatory standard within the issued scope) and a **guideline** (recommended implementation guidance). The team can use a solution different from the guideline and still fully satisfy the standard, provided appropriate evidence exists.

In the *Security standard* chapter of the `SECURITY_SECURITY_ASSURANCE` module, the goal is not only to know the names of standard frameworks. Learners need to know how to translate **risks and security objectives** into enforceable rules, implement **security controls**, verify through **testing/auditing**, handle deviations, and maintain **security assurance** across development and operations.

> **Core principle:** A standard defines **what conditions must be met**; a guideline helps explain **possible ways to achieve them**. Actual mandatory force still depends on the issuing document, scope of applicability, contracts, and related obligations. Assurance verifies **behavior and evidence**, not merely whether a document named "Standard" exists.

## 1. What are standards and guidelines?

### 1.1. Security standard

In internal governance, a **security standard** is a set of technical or procedural requirements or criteria that an organization **mandates compliance with** for a defined set of subjects. A standard typically translates high-level policy principles into consistent, measurable requirements.

For example, an organization might mandate:

- APIs processing customer data **must** enforce resource-level authorization checks.
- Tokens used for an API **must** be verified for the correct issuer, audience, and expiration according to the chosen authentication model.
- Production secrets **must not** be stored in repositories or logs.
- Privileged permissions **must** have an owner, justification, scope, duration, and approval according to the authority matrix.
- Every finding exceeding the risk threshold **must** be remediated or handled through an approved exception process before the specified deadline.

These clauses only have practical governance value when **scope**, **applicability level**, **responsibilities**, **verification criteria**, and **exception procedures** are clearly defined. A statement such as "the system must be secure" does not form a sufficiently clear criterion for an auditor to assess.

The term *standard* is also used for **standards published by external organizations**. Not every document titled "standard" is automatically law or mandatory for every system. The organization must determine the basis of applicability: regulations, contracts, customer requirements, certifications, or internal adoption decisions.

### 1.2. Security guideline

A **security guideline** provides **recommendations, design patterns, implementation examples, trade-offs, and practical approaches** to help teams satisfy policies/standards across different technical contexts.

For example:

- Recommending policy enforcement in the service layer or a verifiable centralized authorization mechanism to prevent BOLA.
- Illustrating Spring Security configuration, verifying principal and tenant from a trusted source.
- Suggesting negative tests for cross-user access, cross-tenant access, expired tokens, and queue-based paths.
- Suggesting the use of a secret manager and short-lived workload identities instead of long-lived credentials.
- Providing checklists for reviewing DFDs, trust boundaries, and commonly overlooked bypass paths.

Guidelines help teams **avoid reinventing a secure approach from scratch**, but not every example is mandatory to adopt verbatim. If a system uses a different mechanism that achieves the same objective and has appropriate evidence, not following **a pure recommendation** is not sufficient to conclude a standard violation.

**Important exception:** a guideline may contain parts that a policy or contract has **incorporated by reference as mandatory**, or the document itself may be issued with certain mandatory clauses. Therefore, one must read the **normative language, scope, and issuing decision**, rather than inferring mandatory force solely from the file name.

### 1.3. Comparison table

| Criterion | Standard | Guideline |
|---|---|---|
| **Purpose** | Establishes minimum criteria or mandatory outcomes within scope | Supports choosing implementation approaches to meet criteria |
| **Phrasing** | "Must", "must not", acceptance conditions, exception cases | "Should", "may", reference options, explanations |
| **Flexibility** | Deviations are only allowed via defined mechanisms | Allows choosing alternative approaches if higher-level obligations are still met |
| **Audience / Subject** | Roles, systems, environments, data, and controls within scope | Engineering teams and implementers based on context |
| **Verification method** | Compares criteria against design, configuration, and operational evidence | Reviews application, suitability, and solution quality |
| **When not followed** | May become a finding/exception if requirements are not met | Needs assessment of whether outcomes still satisfy the standard; not automatically a finding |
| **Example** | "Order read permissions must bind to the correct tenant and owner." | "Data queries should include tenant + owner predicates, combined with integration tests." |

## 2. Placing standards and guidelines in the governance documentation system

Standards and guidelines do not exist in isolation. They are typically part of a governance system comprising policies, standards, procedures, architecture, and operating controls.

| Document type / component | Question it answers | Example |
|---|---|---|
| **Security policy** | What does the organization commit to protecting, and what are the principles and responsibilities? | Only authorized subjects may access sensitive data |
| **Security standard** | What are the mandatory minimum criteria and how is pass/fail evaluated? | Every order-read path must verify tenant/owner before returning content |
| **Security guideline** | Which designs, libraries, patterns, or tests are recommended? | Guidance on using Spring Security with business-layer authorization |
| **Procedure / runbook** | Who performs which steps, when, and where is evidence stored? | Process for requesting, approving, provisioning, reviewing, and revoking access |
| **Control baseline** | Minimum set of controls selected for a system category | Requirement set for Internet-facing APIs handling customer data |
| **Technical control** | How does the system actually protect data or actions? | IAM rules, policy service, secret manager, message signing |
| **Evidence / assurance case** | What basis proves the control satisfies requirements within scope? | Code reviews, tests, configs, logs, audits, findings, and retests |

```mermaid
flowchart TD
    R["Risks, assets, and security objectives"] --> P["Security policy"]
    P --> S["Standard: mandatory conditions"]
    S --> C["Security controls / baseline"]
    G["Guideline: suggested implementation approaches"] -. "Guides solution selection" .-> C
    PR["Procedure: who does what, when"] --> C
    C --> E["Testing, review, audit & evidence"]
    E --> A["Claim / residual risk assessment"]
    A --> F["Finding, remediation, or exception"]
    F --> C
    A --> R
```

The diagram represents **logical relationships**; organizations may structure documents differently. The essential point is ensuring traceability for **why a requirement exists, who owns it, which control implements it, and what evidence supports the conclusion**.

## 3. Normative language: MUST, SHOULD, and MAY

One way to reduce ambiguity in documentation is to clearly define the meaning of words expressing mandatory levels. Conventions similar to normative terms commonly found in technical specifications can be used:

| Term | Interpretation when **explicitly defined by the document** | Example |
|---|---|---|
| **MUST / SHALL** | Mandatory requirement within the defined scope | "The service must reject requests lacking an authenticated identity." |
| **MUST NOT** | Prohibited behavior within the defined scope | "Raw secrets must not be written to logs." |
| **SHOULD** | Strong recommendation; choosing another approach requires considering consequences | "A unified policy pattern should be used to avoid fragmented authorization logic." |
| **SHOULD NOT** | Practice generally not recommended | "Tokens should not be passed in URLs." |
| **MAY** | Permitted option or reference suggestion | "Row-level security may be used as an additional defense layer." |

**There is no universal rule that every "should" in every company automatically requires an exception approval.** The document must state the obligation attached to `SHOULD` if the organization wants a mechanism to record justification when it is not applied. Avoid copying normative language from an external standard without providing definitions inside the issued document itself.

A well-written mandatory requirement should include:

1. **Subject required to comply:** which team, system, service, or data object.
2. **Behavior/attribute:** what must exist, must not be done, or what criteria must be met.
3. **Applicability conditions:** data classification, risk level, environment, transaction type.
4. **Verification method:** which tests, configuration checks, audits, or operational evidence.
5. **Exception authority:** who approves, under what conditions, and for what duration if immediate compliance is not possible.

**Poor example:** "APIs must be secure."

**Verifiable example:** "For every API reading user order data in production, the service must verify permissions on the object and tenant before returning data; cross-tenant requests must be denied and must not disclose order contents; results are verified by negative integration tests tied to the release."

All requirements must also align with the actual architecture. A specific technology should not be mandated if multiple other secure implementations can satisfy the same criteria and no business or governance reason requires technological uniformity.

## 4. Distinguishing external standards from internal standards

When building a security assurance program, organizations often reference multiple sources. **Document names and versions** must be determined based on actual adoption decisions; one should not assume every system must comply with the latest version of every external source.

| Source group | Common purpose | Careful usage |
|---|---|---|
| **ISO/IEC 27001** | Requirements for an Information Security Management System (ISMS) | Defines ISMS scope, applicable requirements, and governance evidence; does not automatically imply certification for individual applications |
| **ISO/IEC 27002** | Guidance related to information security controls | Used as a reference for selecting/implementing controls in the organization's context |
| **NIST Cybersecurity Framework (CSF)** | Framework describing cybersecurity risk management outcomes | Used to organize target outcomes and assess gaps; do not confuse a framework with an automatic certification |
| **NIST SP 800-53** | Catalog of security and privacy controls | Select and tailor a control baseline suited to the system and obligations |
| **NIST SP 800-53A** | Guidance for assessing controls | Reference for building assessment procedures, evidence sources, and determinations |
| **OWASP ASVS** | Set of application security verification requirements | Select testable requirements appropriate for the application type and desired assurance level |
| **OWASP Cheat Sheet Series** | Technical guidance on application development topics | Reference implementation solutions and code review questions; do not treat every example as a universal requirement |
| **CIS Benchmarks** | Secure configuration recommendations for various platforms | Select an appropriate profile/version and test operational impact before applying |
| **Contracts/industry regulations, e.g., PCI DSS if in scope** | Specific obligations based on legal/contractual context and system scope | Clarify actual obligations, scope, version, and authoritative interpreters |

Some documents contain both **mandatory requirement sections** and **guidance sections**. One cannot rely solely on the words *standard*, *framework*, or *guide* in the title to conclude that all clauses carry the same enforcement level.

### Three questions when selecting a source

- **Is it the right target?** A Linux server benchmark does not replace guidance for verifying API business logic.
- **Is it the right obligation?** Is the document referenced voluntarily, cited in a contract, or part of a mandatory obligation?
- **Is it the right version/scope?** Have the issued edition, applicable items, *tailoring* points, and corresponding internal controls been determined?

For example, an organization might use OWASP ASVS as a **source for selecting application verification requirements**, then issue an internal standard with its own IDs, criteria, and scope. That **does not mean the application has been externally certified against ASVS** simply because a mapping table was created.

## 5. Deciding what must be a standard vs. what should be a guideline

An organization should not put every engineering practice into a mandatory standard. An overly detailed and rigid standard quickly becomes obsolete; an overly general standard is hard to verify.

| Scenario | Put in a standard when... | Put in a guideline when... |
|---|---|---|
| **Authorization** | Permissions must be checked for the exact resource, tenant, and action | Choosing Spring Security, policy-as-code, query filters, or additional defense layers |
| **Authentication** | Identity source and token/session state must be verified as required | Specific IdP/SDK configuration examples |
| **Secrets** | Prohibiting committing live secrets; specifying lifecycle and approved storage sources | Guidance on integrating workload identity/secret manager per platform |
| **Logging** | Sensitive events must be logged appropriately without logging raw credentials | Structured log templates, correlation ID usage, and logging libraries |
| **Dependencies** | Components must be managed and vulnerabilities handled by risk level | Guidance on running SCA, generating SBOMs, and safe version upgrades |
| **CI/CD** | Merge/deploy permissions and artifact traceability must be protected | Pipeline templates on GitHub Actions, GitLab CI, or other systems |
| **Backup/restore** | Approved recovery criteria must be met | Guidance on choosing snapshots, restore drills, and automation |
| **Access review** | Ownership and periodic reviews per policy are required | Review campaign templates, how to reconcile inherited entitlements |

**A useful design rule:** a standard describes the *security outcome* and non-negotiable minimum conditions; a guideline describes *implementation options* and how to handle trade-offs. There are cases where the organization **needs to mandate a specific method** (e.g., standardizing on one type of secret store or build process). In such cases, the method should reside in the standard/baseline with clear rationale and scope, rather than "hiding" a mandatory obligation inside a recommendation document.

## 6. End-to-end example: multi-tenant API security standard

Suppose a Java/Spring Boot sales platform serves multiple tenants. Order data carries `tenantId` and `ownerId`. A BOLA finding shows that user A, knowing B's order ID, can read B's data.

### 6.1. From risk to requirements

| Layer | ID or name | Content |
|---|---|---|
| **Risk** | `RISK-ORD-01` | An API-authorized user reads orders they do not own |
| **Security objective** | Confidentiality, integrity, and tenant isolation | Only authorized subjects read/modify data within scope |
| **Policy** | `POL-AC-01` | Every access to customer data must be authorized by need, subject, and scope |
| **Standard** | `STD-API-AC-01` | Sensitive APIs must have object-level authorization and negative tests |
| **Guideline** | `GUI-API-AC-01` | Guidance for implementing tenant/owner authorization in Spring Boot |
| **Control** | `CTRL-ORDER-AUTHZ` | Check permissions before returning/updating orders across all in-scope processing paths |
| **Assessment** | `TEST-ORDER-AC-01..05` | Tests for owner, cross-owner, cross-tenant, missing identity, export path |
| **Evidence** | CI, review, config, release | Evidence tied to commit/environment, scope, and results |
| **Residual risk** | `RISK-ORD-01-RES` | Unverified legacy flows or assumptions lacking sufficient evidence |

An important distinction: **a standard is not a single configuration line**, and a guideline is not a "testing exemption pass." Both help build a verifiable traceability chain.

### 6.2. Sample standard excerpt: `STD-API-AC-01`

This is a **hypothetical internal document example**, not clauses extracted from an external standard:

> **Applicability:** APIs and asynchronous flows reading or modifying customer order data in the production environment.
>
> **AC-01 (MUST):** Before returning or modifying data, the system must establish identity from a trusted source and verify permissions by **resource object, action, and tenant**.
>
> **AC-02 (MUST NOT):** Caller-asserted `tenantId`, `ownerId`, or roles must not be used as the basis for granting access unless verified against an authoritative source.
>
> **AC-03 (MUST):** When identity or attributes required for a decision are missing, the system must deny the privileged operation; no side effects may be produced before completing the check.
>
> **AC-04 (MUST):** In-scope APIs and consumers must have tests covering valid cases, wrong owner, wrong tenant, and corresponding secondary access paths.
>
> **AC-05 (MUST):** Verification results must be linkable to the requirement ID, commit/build, environment, timestamp, and target deployment under evaluation.

To become a real standard, the document needs to be **issued by an authorized owner**, with an effective date, version, scope, glossary of terms, applicability thresholds/exceptions, and detailed assessment methods. If using a complex model with support admins across multiple tenants, those actions require **separate policies and verification criteria**, rather than silently opening access to a generic role.

### 6.3. Sample guideline: `GUI-API-AC-01`

This guideline suggests one way to realize `STD-API-AC-01`:

1. Construct the principal from a verified authentication context; do not take identity and tenant from request bodies or self-asserted headers.
2. Place authorization checks in the authoritative business layer for the object and action; if needed, add checks at the gateway and database.
3. Constrain data queries by both `tenantId` and `ownerId`, or use a policy engine with verified equivalent results.
4. Run negative tests for cross-tenant, cross-owner, under-privileged accounts, wrong-issuer tokens, and queue/export flows.
5. Ensure denials do not return unauthorized data or cause side effects, even with caching or retries.
6. Store test/review/release evidence, documenting test limitations and paths requiring reassessment.

The guideline does not force every service to use one library, annotation, or repository style. Teams may use **ABAC, ReBAC, row-level security, or a policy service** if they can prove the mandatory criteria are still satisfied.

### 6.4. Java 17 example implementing part of the guideline

The code below illustrates one implementation approach where the service layer checks **owner and tenant** in the query. This is a conceptually independent pattern; a Spring Data repository or an actual data access adapter can be used.

```java
import java.util.Optional;

record Caller(String userId, String tenantId) {}
record Order(String id, String ownerId, String tenantId) {}

interface OrderRepository {
    Optional<Order> findByIdAndOwnerIdAndTenantId(
            String id, String ownerId, String tenantId);
}

final class OrderReader {
    private final OrderRepository repository;

    OrderReader(OrderRepository repository) {
        this.repository = repository;
    }

    Order readOwnOrder(String orderId, Caller caller) {
        if (orderId == null || orderId.isBlank()
                || caller == null
                || caller.userId() == null || caller.userId().isBlank()
                || caller.tenantId() == null || caller.tenantId().isBlank()) {
            throw new SecurityException("Access denied");
        }

        return repository.findByIdAndOwnerIdAndTenantId(
                orderId, caller.userId(), caller.tenantId())
                .orElseThrow(() -> new SecurityException("Access denied"));
    }
}
```

**Trust condition:** `Caller` must be constructed from authentication data verified by a trusted component (e.g., full verification of JWT signature, issuer, audience, and expiration per policy). If the caller is constructed from client-supplied `X-User-Id` or `X-Tenant-Id` headers, the solution **does not meet the standard** even if the query filters by tenant.

In addition, the policy must be present on **every data read and write path** within scope, not only the `readOwnOrder` method. Depending on the API contract, the service may return `403` or `404` to avoid disclosing resource existence; what matters is **not leaking unauthorized data** and not performing prohibited side effects.

### 6.5. Reading a guideline as a suggestion, not a basis for conclusions

Suppose team A uses queries with `tenantId`/`ownerId` in the repository, while team B uses a policy engine and row-level security. Both can **comply with the standard** if each team proves:

- Principals and attributes originate from a trusted source.
- Only operations within the authorized scope are permitted.
- No processing path or cache/export can bypass the control within the conclusion scope.
- Permitted, denied, and error cases are verified in an appropriate environment.
- Evidence links to the active release and effective policy.

Conversely, a team that copies the guideline code verbatim but **fails to invoke the check on the export endpoint** may still violate the standard. **Copying an example is not equivalent to proving the outcome.**

## 7. How to write a testable and auditable standard

A useful standard must avoid both extremes: **being unverifiable** and **imposing unnecessary technology lock-in**. The following template can be used:

| Field | Purpose |
|---|---|
| **Standard ID / Title** | Consistent identifier and topic |
| **Purpose / Risk** | Why the control is needed and related security objectives |
| **Applicability / Scope** | Which systems, data, risks, environments, and versions must apply |
| **Normative requirements** | Clearly written `MUST`/`MUST NOT` clauses |
| **Acceptance criteria** | What behavior passes, what cases must be denied |
| **Implementation options** | May reference guidelines, without mixing recommendations into the mandatory section |
| **Control owner** | Role responsible for design, implementation, and operation |
| **Evidence / assessment method** | Required evidence types and verification method |
| **Exception / risk handling** | Authority, conditions, and review period |
| **Version / review triggers** | Approver, effective date, version, and events triggering reassessment |

A good clause consists of **subject + condition + mandatory behavior + verifiable outcome**. For example:

**Insufficiently clear:** "Important activities must be logged."

**Clearer:** "In the production environment, granting or revoking administrative privileges must generate an audit event containing subject identity, action type, target, outcome, and timestamp; only authorized personnel may view or modify log storage configuration; raw credentials must not be logged."

The second clause still needs supplemental criteria regarding **retention, integrity, time source, access permissions, data fields, and evaluation of missing events** appropriate to the environment.

### Avoiding misleading metrics

A rule like "100% SAST pass" sounds measurable, but it does not ensure authorization logic is secure. SAST does not detect all vulnerabilities. One should express **target outcomes by risk** (no unresolved findings exceeding thresholds per policy, negative tests exist for critical requirements) and use SAST as **one source of evidence**, not the sole test.

## 8. What should a good guideline contain?

Unlike a standard, a guideline may delve into implementation details and trade-offs, but it must **not blur mandatory obligations**.

A useful guideline may include:

- **When to use:** application types, data, architectures, exclusion conditions.
- **Related objectives and standards:** links to the mandatory clauses the guidance supports.
- **Options:** e.g., in-service policies, policy engines, or data-layer protections.
- **Pros/cons:** performance, complexity, scalability, latency when permissions change, auditability.
- **Secure code/config examples:** avoid real secrets; state illustrative parts and input preconditions.
- **Anti-patterns:** common mistakes, bypass paths, and false assumptions.
- **Test matrix:** both valid and denied cases, error paths, and abnormal data scenarios.
- **Limitations and reassessment:** what is not covered in the examples, conditions under which the guidance becomes outdated.

For example, a **secret management** guideline should distinguish secrets used in local development, CI, and production, explain why secrets must not reside in source code, guide rotation operations upon exposure, and verify old secrets are invalidated. It should not advise copying production credentials onto personal laptops for "quick testing."

### When a guideline diverges from the actual system

A guide might reference an older framework/library version or deprecated infrastructure. Implementers should:

1. Identify the standard requirements that must still be met.
2. Check whether the guideline's technology assumptions still hold.
3. Propose an approach better aligned with the threat model.
4. Collect corresponding evidence via tests/reviews.
5. Submit feedback to update the guideline, rather than forcing an outdated example.

A good guideline should easily accommodate equivalent implementation approaches, provided **mandatory security requirements are not weakened**.

## 9. Baselines, tailoring, and risk-based differentiation

Not every system needs the exact same set of detailed controls. An internal API handling non-sensitive data, an Internet-facing payment service, and a production secrets management system have **different risks and obligations**.

A **control baseline** is a selected set of requirements serving as a starting point for a class of systems. The organization can:

- Apply a common baseline to all services.
- Add requirements for systems handling sensitive data, privileged accounts, or financial transactions.
- Adjust (*tailor*) non-applicable requirements, with clear justification and authority.
- Apply compensating/alternative controls when the original method is unsuitable, accompanied by evidence achieving an equivalent objective or addressing the risk per an approved decision.

| Hypothetical system type | Baseline requirements | Potential enhanced requirements |
|---|---|---|
| Public informational site | Update management, content edit protection, appropriate logging | Monitoring against unauthorized content modification |
| Internal API with business data | Authentication, authorization, secrets, and dependency management | Workload identity, data-level authorization |
| Multi-tenant customer API | Baseline requirements | Object-level authorization, cross-tenant testing, export monitoring |
| Service handling highly sensitive data | Baseline requirements and least privilege | Special approvals, data protection, independent audit, and deep testing |
| Control plane / production CI | Baseline requirements | Segregation of duties, JIT/PAM, provenance, and pipeline protection |

**The table is a baseline design example**, not a mandatory hierarchy from an external standard. Assessment steps must be based on asset classification, threat model, impact, and specific obligations.

Tailoring does not mean dropping controls at will. Every change in scope or requirement level requires **rationale, an approver, evidence, and a review period** aligned with governance mechanisms.

## 10. Translating standards into security controls and tests

A standard clause should not end at a `COMPLIANT` cell in a spreadsheet. It needs to connect to **control implementation** and **assessment procedures**.

```mermaid
flowchart LR
    R["RISK-ORD-01: BOLA"] --> P["Policy: only authorized subjects view orders"]
    P --> S["STD-API-AC-01: mandatory requirements"]
    S --> C["CTRL-ORDER-AUTHZ: object-level authorization"]
    G["GUI-API-AC-01: guideline"] -. "Implementation options" .-> C
    C --> T["Review + negative integration tests"]
    T --> E["Evidence per commit/build/release"]
    E --> A["Assurance claim & residual risk"]
    A --> F["Finding if failed or lacking evidence"]
    F --> C
```

### Requirement verification matrix

| Clause | Assessment technique | Pass criteria | Evidence |
|---|---|---|---|
| `AC-01` | Review identity flow; test resource access by subject | No reading/modifying data outside permission scope | DFD, policy code, API tests |
| `AC-02` | Send spoofed `tenantId` header/body; test cross-tenant | Client-supplied attributes grant no extra privileges | Negative integration test |
| `AC-03` | Missing principal, unavailable policy data; test failure modes | No data returned or unauthorized side effects created | Error path tests, DB/queue assertions |
| `AC-04` | Inventory endpoints, consumers, and test cases | All in-scope flows have appropriate verification | Inventory, coverage matrix, test report |
| `AC-05` | Reconcile build/tests with deployed release | Evidence has trusted source, timestamp, and version | CI run, release record, config review |

A unit test can prove that an authorization function returns `DENY` for the wrong tenant, but **it does not prove that every controller/worker actually calls that function**. Code review, integration testing, and configuration/runtime checks must be combined, especially when data passes through API gateways, caches, queues, exports, or storage.

### Assurance argument: Claim – Argument – Evidence

In security assurance, each standard clause can support an **assurance case** with three components:

| Component | Example tied to `STD-API-AC-01` |
|---|---|
| **Claim (what must be proven)** | All in-scope order read paths for the tested release deny cross-user/tenant access |
| **Argument (reasoning)** | The receiver obtains identity from a trusted source, enforces object-level authorization before returning data, and API/queue/export paths have all been reviewed |
| **Evidence (proof)** | Threat model, code/config reviews, negative integration tests, deployment records, and version-linked retest results |

If only a unit test of one function exists or the export flow has not been assessed, **the claim must be narrowed or concluded as lacking sufficient evidence**. Meeting a single standard criterion and having sufficient evidence for a broader claim are related but not identical questions.

**Sufficiency and appropriateness of evidence** are part of assurance: do tests match the requirement, cover negative cases, tie to the exact release, and identify any untested paths?

## 11. Sample manifest for managing standards and evidence

Some teams manage standard metadata in structured form for easier traceability. The example below is an **illustrative data template**, not a mandatory format of any specific CI tool or standard set:

```yaml
standard_id: "STD-API-AC-01"
title: "Object-level and tenant-aware authorization"
version: "1.0"
status: "APPROVED"
owner: "<security-governance-owner>"
approved_by: "<authorized-approver>"
effective_at: "<ISO-8601-date>"
scope:
  application_classes: ["customer-data-api"]
  environments: ["production"]
  requirements:
    - "AC-01: Verify identity and object/tenant rights"
    - "AC-02: Do not trust caller-provided tenant or owner claims"
    - "AC-03: Deny safely when required attributes are missing"
    - "AC-04: Maintain positive and negative security tests"
evidence_expectations:
  - "Threat model / resource access design"
  - "Code or policy review"
  - "Integration test report linked to release"
  - "Production configuration where applicable"
guideline_refs: ["GUI-API-AC-01"]
control_owner: "<application-team>"
assessment:
  method: "control review + API tests"
  evaluated_revision: "<release-or-commit-id>"
  result: "<PASS-FAIL-INCONCLUSIVE>"
  evidence_refs: ["<review-url>", "<ci-run-url>"]
  known_limitations:
    - "Legacy export consumer not yet assessed"
exception:
  reference: "<approved-exception-or-none>"
  risk_owner: "<authorized-risk-owner>"
  expires_at: "<date-if-applicable>"
reassessment_triggers:
  - "New endpoint, tenant model, policy or identity-provider change"
```

**Do not store secrets** (tokens, private keys, passwords) in manifests, tickets, PRs, or CI reports. Evidence links must have access control and be stored according to data protection policies. Structured metadata helps management, but manually populated `PASS` fields still require verification of underlying source evidence.

### How do "standards as code" and "policy as code" differ?

- **Standards as code:** representing part of requirements/criteria in structured form for automated checking and traceability.
- **Policy as code:** representing technical rules that can be machine-evaluated and enforced/checked, such as IAM policies or policy engines.
- **Compliance/assurance evidence automation:** automatically collecting test results, configuration checks, build metadata, and finding statuses.

These three concepts can be linked, but they are **not identical**. A rule checking "bucket is not public" does not prove data in the bucket is properly classified, IAM only contains authorized identities, or access reviews occurred during the period.

## 12. Exception management: what to do when a standard cannot be met?

If a system cannot yet satisfy a mandatory requirement, the organization needs a **controlled exception mechanism**, rather than quietly changing `MUST` to `SHOULD` in a PR.

An appropriate exception typically records:

1. **Affected clause**, system/tenant/environment, related assets, and business flows.
2. **Reason compliance cannot be met**, technical constraints, and target remediation timeline.
3. **Risk scenario**, likelihood, impact, exposure scope, and compensating controls.
4. **Authorized risk acceptor**, distinct from the implementer.
5. **Validity period**, review triggers, and revocation conditions.
6. **Action plan** with owner, verification milestones, and required evidence.
7. **Assurance status** accurately reflecting an unmet control or insufficient evidence.

Example: a legacy consumer does not yet support tenant-level authorization and cannot be changed before release. The team proposes temporarily restricting publish/consume permissions, blocking Internet-facing calls, and increasing monitoring while planning the fix. These measures **may reduce risk**, but if the standard mandates tenant checks on all flows, the control **still fails to meet the standard** until an approved path exists or the requirement is fulfilled. Do not use `PASS` to hide a finding.

**Distinguishing three cases:**

| Case | Interpretation |
|---|---|
| Not following a **non-mandatory guideline**, but fully meeting the standard via another approach | May be valid; rationale and evidence should be recorded if risk is significant |
| Not yet meeting a **mandatory standard**, with an exception approved by the risk owner | Is an **exception/accepted risk**, not evidence that the criterion passed |
| Unclear whether the standard is met due to missing tests/evidence | **Inconclusive/unverified**; do not mark `PASS` or `FALSE POSITIVE` |

If a mandatory clause originates from legal or contractual obligations, an internal exception decision **does not automatically waive** external obligations. It must be escalated to legal, compliance, or contract owners as appropriate.

## 13. Auditing standards vs. reviewing guidelines

Auditors and assurance assessors must start from **effective criteria**, then evaluate actual evidence.

### 13.1. Checking design, implementation, and operating effectiveness

| Assessment level | Question | Example evidence |
|---|---|---|
| **Design effectiveness** | If implemented as designed, does the control meet the criteria? | Architecture, requirements, policy decisions, DFD reviews |
| **Implementation effectiveness** | Is the rule correctly implemented on the system under review? | Source code, policy configs, IAM mappings, CI/deployment reviews |
| **Operating effectiveness** | During the assessment period, did the control operate properly and consistently? | Logs, access reviews, tests and release records in period, actual approvals |
| **Remediation verification** | Has the deviation been resolved in the target build/environment? | PRs, regression tests, deployment records, and post-fix retests |

A permission snapshot taken today **does not prove** permissions were controlled across the entire quarter. A unit test on staging **does not prove** production configuration uses the right policy. A guideline copied verbatim **does not prove** the control was applied.

### 13.2. Finding template with clear criteria

Suppose an auditor checks `STD-API-AC-01/AC-04` and discovers `order-export-worker` accepts `tenantId` from a queue without checking permissions or trust source:

| Component | Illustrative content |
|---|---|
| **Criteria** | `AC-01`, `AC-02`, `AC-04`: all in-scope data read flows must verify permissions and have tests |
| **Condition** | Consumer uses `tenantId` from job payload as query filter without verifying against trusted information |
| **Evidence** | Code review, queue IAM policy, cross-tenant test within authorized scope |
| **Risk** | Cross-tenant data exposure via the export flow |
| **Cause** | Assumed internal queue is trusted; root cause to be confirmed with owner |
| **Recommendation** | Bind job to requester/tenant from a trusted source, enforce permissions in consumer, add tests |
| **Owner** | Team owning `export-worker`, coordinating with Platform/IAM |
| **Verification** | Retest forged job, cross-tenant access, and check actual deployed build |
| **Residual risk** | Other export paths have not yet been assessed and require separate review |

This is a **standard non-compliance finding**, not merely because the team "did not use the library recommended by the guideline." If an implementation differs from the guideline yet demonstrates the required behavior, the auditor should record the evidence rather than enforcing a specific library when the standard does not require it.

### 13.3. Reporting conclusions with limitations

Appropriate phrasing:

> For `GET /api/orders/{id}` of the evaluated version, identity verification and tenant/owner permission checks were verified via code review and integration tests. However, the `order-export-worker` flow lacks evidence satisfying `AC-01` and `AC-04`, so there is insufficient basis to conclude that all order read flows comply with `STD-API-AC-01`.

The conclusion states **what was proven, what was not proven, and which requirements are affected**. "The system is 90% compliant" can be misleading if the remaining 10% is the path accessing the most sensitive data.

## 14. Managing the lifecycle of standards and guidelines

A good standard can become a risk if neglected when technology, organization, or obligations change. Organizations need to manage **versioning, issuance, communication, transition, review, and retirement**.

```mermaid
flowchart TD
    A["Risk, finding, or new requirement"] --> B["Propose standard/guideline"]
    B --> C["Consult owners, engineering, Security, and Risk"]
    C --> D["Draft criteria + scope + evidence"]
    D --> E{"Reviewed / approved per authority?"}
    E -- "No" --> D
    E -- "Passed" --> F["Issue version and effective date"]
    F --> G["Implement controls, communicate, support"]
    G --> H["Assessment, monitoring, audit, and findings"]
    H --> I["System / risk / technology changes"]
    I --> B
```

### Minimum metadata

| Attribute | Why needed |
|---|---|
| **ID and title** | Avoid confusion across multiple standards/guidelines |
| **Owner and approver** | Identify who has authority to issue and responsibility for content |
| **Version / effective date** | Know which document was in effect when a release was assessed |
| **Scope / applicability** | Avoid out-of-scope application and missed assets |
| **Dependencies / references** | Know which other policies and standards are referenced |
| **Normative vs informative** | Distinguish mandatory clauses from explanatory content |
| **Exception policy** | How to handle inability to comply on time |
| **Transition / review trigger** | How to migrate versions, handle legacy systems, and when to reassess |
| **Change history** | Why criteria changed and impact on prior evidence |

**Versioning and transition** are crucial. If a new standard takes effect on 01/12 and requires additional cross-tenant tests, applicability must be defined for **new services, major changes, and legacy systems**. Do not assume a release prior to the effective date violated an unissued standard; simultaneously, do not indefinitely exempt legacy systems when risk is high.

### Resolving conflicts and overlapping criteria

When two documents state different requirements, teams need to:

1. Identify the **scope and version** of each document.
2. Determine **issuing authority, policy hierarchy, and external obligations**.
3. Clarify which criterion is stricter or differs in nature; do not automatically pick the easiest rule.
4. Record the interpretation decision with the authorized owner.
5. Update mappings, guidelines, and tests to avoid each team implementing differently.

A guideline must never silently **relax** the standard it was written to guide. When an example conflicts with mandatory criteria, prioritize resolving the conflict through governance.

## 15. Roles and responsibilities in a standards program

| Role | Responsibilities |
|---|---|
| **Security governance / policy owner** | Manage document structure, standardize language, scope, versioning, and approval workflow |
| **Risk owner / Business owner** | Provide impact context, prioritization, and residual risk decisions within authority |
| **AppSec / Security architect** | Propose justified technical requirements, guide implementation, support threat modeling and testing |
| **Developer / Tech Lead** | Implement controls meeting standards, choose implementation approaches, create tests/evidence, fix findings |
| **Platform / Operations** | Apply IAM, network, container, secrets, CI/CD, and monitoring baselines; provide operational evidence |
| **Product / Data owner** | Identify assets and data protection scope; approve business needs and access within assigned domain |
| **Auditor / Independent assessor** | Assess compliance and evidence quality, record limitations/findings, and verify remediation |
| **Compliance / Legal when relevant** | Clarify legal/contractual obligations and applicability basis of external documents |

In small organizations, one person may hold multiple roles, yet it remains necessary to **separate the implementer from the authority accepting risk**, and apply independent review when risk demands.

## 16. Maintaining standards and guidelines in DevSecOps

Security assurance only becomes truly continuous when criteria do not remain on paper but influence **code changes, configuration, pipelines, releases, and operations**.

| Stage | Standard requires | Guideline supports | Evidence |
|---|---|---|---|
| **Design** | Identify security requirements for risky data/functions | DFD, threat model, trust boundary templates | Risk register, requirement/control mapping |
| **PR / Coding** | Code must meet applicable security rules | Secure coding patterns, review checklists, recommended libraries | PRs, reviews, unit/negative tests |
| **CI / Build** | Security gates and artifact provenance meet baseline | Pipeline templates for SAST/SCA/secret scan/tests | Scan reports, build/commit, exception records |
| **Pre-release** | Findings exceeding thresholds handled per policy | Readiness checklist, retest/rollback plans | Release approval, risk treatment, test reports |
| **Production** | IAM, logs, secrets, patching, and access reviews comply with applicable level | Runbooks, reference configs, monitoring patterns | Runtime configs, audit trails, review records |
| **Post-incident/change** | New risks and affected controls must be reassessed | RCA guidance, regression tests, and standard updates | Findings, corrective actions, new evidence |

Certain **triggers** requiring review:

- Major changes to Java/Spring Boot, IdP, or security libraries.
- Adding tenants, endpoints, data export APIs, service accounts, or queue flows.
- Evidence of new attack patterns or recurring deviations.
- Migrating infrastructure, CI/CD models, cloud providers, or logging systems.
- Updates to external obligations, contracts, or data classifications.
- Multiple teams using different guidelines resulting in security inconsistencies.

### Program metrics

| Metric | Useful for measuring | Does not automatically prove |
|---|---|---|
| % of standards with clear owner, version, and scope | Document governance quality | All requirements are being enforced |
| % of high-risk requirements with traceable controls/evidence | Assurance coverage | Controls always operate properly |
| Number of overdue standard-violation findings | Ability to remediate deviations per policy | Magnitude of risk without reviewing impact |
| % of exceptions with expiry and reassessment | Control over outstanding risks | Exceptions equal security |
| % of changes checked against applicable standards | SDLC integration level | Tests/scans are of sufficient quality |
| Number of guidelines updated after incidents/findings | Learning and improvement capability | More updates automatically mean safer systems |

**Denominators, time periods, valid evidence states, and exclusion conditions** must be defined. Do not use `100% documents published` or `100% tests green` as synonymous with "100% of risks controlled."

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Naming a document full of advice "standard"** | No clear audit criteria | Separate mandatory sections from guidance, state scope |
| **Putting mandatory wording in a guideline without stating obligation** | Teams do not know whether compliance is required or alternatives are allowed | Issue inside a standard or explicitly incorporate clauses by reference |
| **Merely copying ISO/NIST/OWASP names into docs** | Unclear which items actually apply | Select specific versions, clauses, scope, and mappings |
| **Standard only states "good security"** | Unverifiable | Write behaviors, context, and acceptance criteria |
| **Mandating a single library without justification** | Hard to change technology, creates formalistic exceptions | Standardize outcomes; specify mandatory methods only when truly needed |
| **Copying guideline code and assuming compliance** | Logic flaws/bypass paths still exist | Test real paths and evaluate release-tied evidence |
| **Ignoring exception authority and accountability** | Risk owner unaware of outstanding risks | Require proper-level approvals, expiry, mitigations, and retests |
| **Keeping outdated guidelines after technology changes** | Teams apply insecure legacy configs | Review on framework changes, incidents, or new findings |
| **Equating scan PASS with assurance** | Risks outside scanner capability are missed | Combine threat modeling, negative tests, reviews, and audits |
| **Marking all systems compliant with the same baseline** | Fails to reflect asset, obligation, and impact differences | Tier by risk, controlled tailoring, and evidence |
| **Treating non-use of a guideline as an automatic finding** | Confuses valid alternatives with violations | Evaluate standard criteria and actual evidence |
| **Closing findings immediately on PR merge** | Unverified whether control runs in target environment | Retest and reconcile against release/deployment |

## 18. Checklist for applying a standard and guideline

When creating or evaluating documents in a security assurance program, self-check:

- [ ] **Objective:** assets, risk scenarios, and security objectives are clearly stated.
- [ ] **Classification:** clear distinction between policy, mandatory standard, recommended guideline, procedure, and control.
- [ ] **Scope:** systems, data, environments, applicable groups, exceptions, and effective dates are clear.
- [ ] **External sources:** versions/clauses of ISO, NIST, OWASP, CIS, or other obligations are accurately identified when referenced.
- [ ] **Language:** `MUST`/`SHOULD`/`MAY` are defined within the document context.
- [ ] **Verification:** every mandatory requirement has acceptance criteria and an assessment method.
- [ ] **Layering:** guidelines provide implementation options, trade-offs, anti-patterns, and suggested tests without weakening standards.
- [ ] **Ownership:** appropriate approver, control owner, assessor, and risk owner exist.
- [ ] **Traceability:** risk/requirement/control/test/evidence/finding are linked by ID and version.
- [ ] **Evidence:** test/review/audit results tie to commit, build, environment, and timestamp.
- [ ] **Exceptions:** approved with proper authority, mitigations, expiration, and review triggers.
- [ ] **Remediation:** findings have criteria, root cause, owner, actions, and retest evidence.
- [ ] **Lifecycle:** standards/guidelines have versions, effective dates, review schedules, and change processes.
- [ ] **Continuity:** changes in risks, systems, and technology trigger reassessment of controls and evidence.

**Remember:** A **standard** helps an organization define **mandatory security outcomes and conditions that must be met**; a **guideline** helps teams choose **appropriate and secure implementation approaches**. In security assurance, both only hold real value when tied to **risks, security controls, verification methods, valid evidence, finding remediation, and post-change reassessment**. A system does not become trustworthy merely by having documentation; what must be proven is that **mandatory criteria have been realized and operate within the concluded scope**.
