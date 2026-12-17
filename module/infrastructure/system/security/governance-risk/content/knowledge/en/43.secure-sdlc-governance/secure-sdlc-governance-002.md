# Security requirements

A software product can satisfy every functional requirement and still be insecure if users can access someone else's data, credentials are exposed, logs are insufficient for investigation, or the service cannot recover after an incident. These problems are typically harder and more expensive to fix when discovered only after the system is in production. Therefore, information security requirements need to be defined early, linked to risks, and tracked throughout the software development lifecycle.

A **security requirement** is a verifiable condition, capability, or constraint that a system, software, service, or development process must satisfy to protect assets, data, and operations against information security risks. A requirement may specify what the system must do, what it must prevent, how it must detect or respond, or which security properties it must maintain.

Within the Secure SDLC governance chapter of the `SECURITY_GOVERNANCE_RISK` module, security requirements serve as a vital input for governing risk during system development and change. Requirements should originate from business objectives, data classification, risk scenarios, applicable obligations, architecture, and the operational environment. They must be clearly written, have an owner, acceptance criteria, verification evidence, and traceability to design, source code, testing, and operations.

## 1. What is a security requirement?

A security requirement describes a protective outcome that a system or process must achieve. Requirements may apply to a feature, a technical component, an entire product, a development process, a supplier, or operational activities.

Examples:

- The system must authenticate users before permitting access to non-public data.
- Users may only view and modify records within their granted scope of permissions.
- Sensitive data must be protected in transit across networks and at rest according to organizational encryption standards.
- All critical administrative actions must be logged to enable tracing the actor, timestamp, and affected target.
- Secrets used by the application must be stored in an approved secrets management mechanism and must not appear in source code or logs.
- Release builds must pass mandatory security checks before deployment to the production environment.

A good requirement describes a testable condition. Saying "the system must be secure" expresses intent but does not state what to build or test. That intent must be translated into concrete requirements covering authentication, authorization, data protection, monitoring, recovery, or vulnerability handling.

## 2. Role of security requirements in the Secure SDLC

The Secure SDLC integrates information security activities across phases from initiation, analysis, design, development, testing, and release to operations and decommissioning.

Security requirements connect these phases:

1. **Initiation and planning:** define protection objectives, scope, data, obligations, and risk level.
2. **Requirements analysis:** gather requirements from business, data owners, information security, legal/compliance, and operations.
3. **Design:** translate requirements into architecture, data flows, trust models, and control selections.
4. **Development:** implement requirements in source code, configurations, libraries, and CI/CD pipelines.
5. **Testing:** verify the system meets security criteria through functional tests, negative tests, code analysis, and appropriate assessments.
6. **Release:** check release conditions, exceptions, evidence, and residual risk approvals.
7. **Operations:** monitor, handle incidents, manage vulnerabilities, review access, and perform periodic checks.
8. **Change or decommissioning:** re-evaluate requirements when scope changes, revoke access, and archive or delete data per policy.

If requirements only emerge during final testing, the development team may have to redesign the architecture or alter business workflows. Early identification helps surface conflicts, estimate costs, and assign accountability before technical dependencies become hard to change.

## 3. Distinguishing security requirements from policies, controls, and design solutions

These concepts are related but serve distinct roles.

| Concept | Role | Example |
|---|---|---|
| Policy | States organization-wide governance principles and mandates | Data access must be based on business need and appropriately authorized |
| Security requirement | Translates principles into a verifiable system or process condition | APIs must verify the caller's permission for each resource before returning data |
| Control | An operational measure implemented to address risk | Access control enforcement at the API gateway and service layer |
| Design decision | The specific approach chosen to satisfy a requirement | Use short-lived tokens and verify scopes inside the service |
| Test case | The method to verify whether a requirement is met | Send user A's token to read a record belonging only to user B and confirm the request is denied |

A single requirement can be satisfied by multiple designs. Requirements should describe the protective outcome to achieve, while design selects an implementation fitting the architecture and context. When a requirement mandates a specific technology without justification, the organization may inadvertently restrict solutions or create unnecessary dependencies.

## 4. Sources of security requirements

Requirements should not come solely from a technical checklist. They need to be synthesized from multiple sources to reflect the system's objectives, risks, and obligations.

### Business objectives and processes

Identify activities needing protection, consequences if functionality is abused or disrupted, users and stakeholders, and required service levels.

### Asset and data classification

Identify public, internal, confidential, personal data, credentials, financial records, and data with special handling requirements. Classification levels drive requirements for access, encryption, storage, transmission, backup, and deletion.

### Risk assessment and threat modeling

Use risk scenarios, attack surfaces, trust boundaries, threat actors, weaknesses, and impacts to determine necessary requirements. Requirements should prioritize risks with significant likelihood and impact.

### Legal, regulatory, and contractual obligations

Identify applicable requirements for data, services, storage, access permissions, incident notification, record retention, and auditing. Legal/compliance should confirm interpretation and applicability; development teams should not infer legal obligations from a generic label alone.

### Architecture and technical dependencies

Examine integrations, APIs, cloud platforms, third-party libraries, identity, networking, deployment environments, suppliers, and shared components.

### Incidents, audits, and past lessons

Audit findings, incidents, near misses, misconfigurations, and recurring vulnerabilities can indicate that requirements are missing, too vague, or unverifiable.

### Supplier and software supply chain requirements

Consider library provenance, open-source components, build processes, artifact signing and distribution, contractor access, and contractual security obligations.

## 5. Categorizing security requirements

Categorization helps ensure critical protection areas are not overlooked and routes requirements to the right owners.

| Category | Scope | Example |
|---|---|---|
| Authentication | Identity verification | Admin accounts must use MFA |
| Authorization | Access control | Services must check permissions per data object |
| Identity lifecycle | Provisioning, modifying, and revoking identities and permissions | Accounts must be disabled when employment or contract ends per process |
| Data protection | Protecting data | Sensitive data must be encrypted in transit and at rest |
| Privacy | Limiting and managing personal data | Collect only data necessary for defined purposes |
| Cryptography and secrets | Cryptography, keys, and secrets | Keys must be managed, rotated, and revoked under control |
| Logging and monitoring | Recording and surveillance | Admin actions and sensitive data access must have appropriate logs |
| Secure configuration | Safe configuration | Production environments must use approved configuration baselines |
| Vulnerability management | Detecting and treating weaknesses | Critical vulnerabilities must be remediated per risk-based SLAs |
| Secure development | Protecting the development process | Source code and pipelines must have access controls and reviews |
| API and interface security | Protecting interfaces and integrations | APIs must authenticate, authorize, rate-limit, and validate inputs |
| Availability and resilience | Availability and recovery | Services must meet approved RTO/RPO targets |
| Incident response | Detection and response | Systems must provide data needed for investigation and containment |
| Supply chain security | Protecting software/supplier dependencies | Release artifacts must be traceable to component source and version |
| Governance and compliance | Accountability, evidence, and obligations | Every critical requirement must have an owner and verification evidence |

A requirement may belong to multiple categories. Maintain a consistent taxonomy and tagging rules for filtering, reporting, and traceability.

## 6. Functional and non-functional security requirements

### Functional security requirements

Describe concrete protective behaviors the system must perform. Examples:

- The system must require authentication before allowing users to access administrative pages.
- The service must deny requests when the caller lacks permission on the requested resource.
- An approver must not simultaneously self-approve their own transaction when the workflow requires separation of duties.
- The system must allow the owner to revoke login sessions when account compromise is detected.

### Non-functional security requirements

Describe security properties or quality levels to achieve, often tied to performance, scalability, reliability, auditability, and operations.

Examples:

- Authorization checks must not exceed agreed latency thresholds under target load conditions.
- Security logs must be shipped to the central repository within the defined timeframe and protected from unauthorized modification.
- Services must recover within the RTO and limit data loss within the RPO approved by the business owner.
- Account lockout mechanisms must constrain password guessing without enabling easy denial-of-service against legitimate users.

Non-functional requirements need measurable conditions, environments, thresholds, and verification methods. Terms like "fast," "strong," "adequate," or "highly secure" must be translated into concrete criteria.

## 7. How to write a good security requirement

A requirement must be clear enough for the business owner, architect, developer, tester, and operator to share the same understanding of the desired outcome.

A reference structure:

> **[ID] [System/component] must [protective behavior or condition] for [target/scope] under [applicable conditions], in order to [objective/risk addressed]. Compliance is verified by [criteria/method/evidence].**

### Characteristics of a good requirement

- **Specific:** clearly states the component, target, and behavior.
- **Unambiguous:** avoids generic terms such as "adequate," "appropriate," or "strong" unless defined.
- **Testable:** specifies how pass or fail is determined.
- **Traceable:** links to sources, objectives, risks, design, and test cases.
- **Feasible:** fits architecture, resources, and technical constraints; if not yet feasible, states dependencies.
- **Necessary:** addresses a substantiated risk, obligation, or protection goal.
- **Non-redundant:** avoids creating multiple differently worded requirements with the same meaning without reason.
- **Maintainable:** has an owner and an update mechanism when context changes.
- **Implementation-independent where appropriate:** focuses on the protective outcome unless a technology or standard is mandated by the organization.

### Examples of turning vague statements into verifiable requirements

| Poor statement | Problem | Better wording |
|---|---|---|
| The system must have strong security | Does not specify behavior or test method | The system must require MFA for all administrative accounts before granting access to the production environment |
| Data must be protected | Does not state data type, state, or scope | Customer data classified as Confidential must be encrypted in transit over untrusted networks and at rest per the approved cryptographic baseline |
| Logs must be complete | Does not state required events and fields | Every permission change must log actor, target, timestamp, outcome, and request source to the central log repository |
| Vulnerabilities must be fixed quickly | Lacks severity and deadlines | Vulnerabilities classified as Critical must be remediated or mitigated per the approved SLA; any extension requires a risk owner and rationale |
| APIs must be secure | Lacks testable conditions | APIs must authenticate requests and check the principal's permissions per resource before returning data or performing changes |

## 8. Template for a security requirement

A requirement can be stored in a backlog tool, requirements management system, or document repository. Suggested fields:

| Field | Meaning |
|---|---|
| Requirement ID | Unique identifier, stable across versions |
| Title | Short name stating the protection goal |
| Requirement statement | Verifiable requirement text |
| Category | Group such as IAM, data protection, logging, resilience |
| Source | Business, risk, policy, legal, architecture, or incident source |
| Rationale | Why the requirement is needed and which risk it addresses |
| Scope | Applicable systems, components, data, users, and environments |
| Priority | Priority level based on risk and obligations |
| Owner | Person accountable for confirming and maintaining the requirement |
| Acceptance criteria | Conditions to conclude the requirement is met |
| Verification method | How it is verified: test, review, scan, inspection, or evidence review |
| Trace links | Risk ID, policy/control ID, design item, code change, and test case |
| Dependencies | Prerequisite components, suppliers, or decisions |
| Status | Proposed, Approved, Implemented, Verified, Accepted exception, or Retired |
| Version/change history | Version, editor, timestamp, and reason for change |

Not every requirement needs the same level of detail. Critical requirements and those involving sensitive data or mandatory obligations require stricter records and evidence. Mandatory fields should be defined in the organization's process.

## 9. Risk-based requirement prioritization

Development and testing resources are finite. Organizations need to prioritize requirements based on the risk addressed, impact if missing, exploitability, asset scope, and applicable obligations.

Factors to consider:

- Criticality of data and services.
- Likelihood and impact of the risk scenario.
- Internet exposure, public APIs, and external access.
- Privileged permissions, ability to alter data, or execute transactions.
- Number of affected users, customers, or systems.
- Legal, regulatory, contractual obligations, or approved commitments.
- Difficulty of detecting and recovering if an event occurs.
- Dependencies on other components or suppliers.

### Reference priority levels

| Level | Characteristics | Suggested management approach |
|---|---|---|
| P0 – Critical | Addresses severe risk, mandatory requirement, or critical release condition | Must be satisfied before release; if unmet, escalate and decide per authority |
| P1 – High | High risk or broad impact scope | Prioritize in the release; any deferral requires an owner and approved treatment plan |
| P2 – Medium | Manageable risk supported by other controls | Plan by milestone and verify before the set date |
| P3 – Low | Low impact, creates no material gap in current context | Can be placed in the backlog per plan and reviewed when context changes |

This priority scale is an example. Do not use priority scoring to downgrade mandatory obligations. If a requirement involves law, regulation, or contracts, responsible roles must confirm compliance approach and permitted exception limits.

## 10. From risk to requirement: bidirectional traceability

Requirements need a rationale and a link to a risk or protection objective. Bidirectional traceability answers why a requirement exists and which risk remains if the requirement is unmet.

A common traceability chain:

**Business objective → Asset/data → Risk scenario → Security requirement → Design decision → Implementation component → Test case → Evidence → Residual risk assessment.**

Example:

| Link | Illustrative content |
|---|---|
| Objective | Protect customer records and prevent unauthorized access |
| Asset | Customer database and profile API |
| Scenario | A legitimate user accesses another person's record by changing the ID in the request |
| Risk ID | RISK-API-012 |
| Security requirement | The API must verify per-record authorization for the current principal before returning data |
| Design item | Enforce ownership/authorization checks in the service layer |
| Test case | Use account A's token to request account B's record and confirm no data is returned |
| Evidence | Automated test results, test logs, and design review |
| Residual risk | Re-assess after verifying endpoint coverage and confirming deployment |

Backward traceability is equally important. When a requirement changes or is removed, the team needs to know which risks, designs, code, tests, and documents are affected. Without links, a small change can remove a layer of protection unnoticed.

## 11. Identifying requirements via threat modeling and abuse cases

Threat modeling helps the team understand the system, trust boundaries, assets, data flows, actors, and potential attack paths. Its outputs are a key source for building security requirements.

A simple process:

1. Identify the system, components, users, services, and assets to protect.
2. Map data flows, entry/exit points, and trust boundaries.
3. Identify threats, abuse behaviors, and environmental assumptions.
4. Assess impact and likelihood using the organizational methodology.
5. Select preventive, detective, response, or recovery requirements.
6. Link requirements to risks, design, and test cases.
7. Re-review when architecture or context changes.

### Abuse cases

An abuse case describes how a legitimate feature can be misused. For example, a "reset password" feature can be abused for account takeover if reset tokens do not expire, can be reused multiple times, or are not bound to the right account.

From an abuse case, the team can derive requirements:

- Password reset tokens must be bound to a single account and be single-use only.
- Tokens must expire after the duration defined in the organization's authentication standard.
- The system must rate-limit reset requests to reduce abuse risk.
- Users must be notified when authentication credentials are changed.
- Password reset events must be logged to support anomalous behavior detection.

Threat modeling is not a one-time activity at project start. Changes to APIs, integrations, data, permissions, or suppliers can introduce new attack paths and require re-evaluation.

## 12. Example security requirement groups by domain

The following requirements are illustrative examples. Specific criteria and configurations must be based on data classification, risks, architecture, and internal standards.

### Identity and authentication

- Administrative accounts must use MFA before accessing the production environment.
- The system must lock out or throttle failed authentication attempts per anti-brute-force policy.
- Authenticated sessions must expire after approved inactivity and maximum lifetime limits.
- Service accounts must have an owner, purpose, permission scope, and secret rotation procedure.

### Authorization

- All read, create, update, or delete data operations must check permissions by role and resource scope.
- The system must deny by default when permissions cannot be determined.
- Privileged permissions must be granted based on need, time-bound where appropriate, and revocable.
- Users must not self-approve actions they initiated when the workflow requires separation of duties.

### Data protection and privacy

- Data must be classified and handled according to corresponding rules.
- Sensitive data must be encrypted in transit and at rest per the approved baseline.
- The system must not write credentials or unnecessary sensitive data into logs.
- Personal data may only be collected and used for defined purposes, with restricted access.
- Data deletion or retention processes must follow applicable timeframes and obligations.

### APIs and integrations

- APIs must authenticate callers and check authorization for each resource/action.
- APIs must validate input format and enforce size limits against schemas.
- APIs must implement rate limiting and error handling that does not expose internal details.
- Inter-service communication must verify component identity and protect data integrity.

### Logging and monitoring

- Authentication events, permission changes, configuration changes, and sensitive data access must be logged per logging policy.
- Logs must include timestamp, actor, action, target, and outcome suitable for investigation.
- Security logs must be shipped to a central store and protected from unauthorized modification.
- When a critical log source loses connectivity, the system must alert the owner within the defined timeframe.

### Vulnerability management and release

- Source code must be checked per secure code review procedures and risk-appropriate tools.
- Release artifacts must be traceable to source code version, dependencies, and build pipeline.
- Vulnerabilities must be classified by severity and have remediation deadlines or mitigations.
- Releases must meet approved security conditions; any exception must have a risk owner, expiration, and properly authorized decision.

### Availability and recovery

- Critical services must have RTO/RPO targets approved by the business owner.
- Backups must be protected against unauthorized access or modification.
- Recovery capability must be tested periodically and after major changes.
- Services must have mechanisms to detect degradation and notify per operational procedures.

## 13. Writing acceptance criteria and verifying requirements

Every requirement needs acceptance criteria to determine pass or fail. Criteria may include preconditions, actions, expected outcomes, testing scope, and evidence.

### Given–When–Then structure

- **Given:** initial context or preconditions.
- **When:** action or event performed.
- **Then:** observable outcome.

Example for an API authorization requirement:

```text
Given: User A is logged in and only has permission to read A's profile.
When: User A sends a request to read a profile belonging to User B.
Then: The API denies the request, returns no data belonging to B, and logs the event per logging policy.
```

### Verification methods

| Method | Purpose | Example |
|---|---|---|
| Inspection | Check configurations, documents, or artifacts | Check configuration baselines and access policies |
| Analysis | Analyze design, data flows, or measurements | Analyze authentication flows and trust boundaries |
| Demonstration | Observe system behavior | Revoke a session and confirm it is no longer valid |
| Test | Test with defined inputs and expected outputs | Test cross-tenant or cross-resource access |
| Code review | Review implementation in source code | Check authorization enforcement in the service layer |
| Security testing | Assess weaknesses and attack behaviors | SAST, DAST, API testing, or scoped penetration testing |
| Evidence review | Inspect operational records | Review logs, access review reports, and restore test results |

Not every requirement is verified by a single test type. For instance, accountability and approval requirements need process and record review; encryption requirements need checks of configuration, scope, and key management.

## 14. Distinguishing verification and validation

These two activities complement each other:

- **Verification:** Was the system or product built right according to the documented requirements? For example, a test confirms the API denies access when a user lacks permission.
- **Validation:** Do the requirements and outcome actually satisfy protection needs and business goals? For example, even if the API checks permissions per design, the team must still confirm the design covers all real-world data flows and use cases.

A requirement can be implemented properly while the requirement itself is insufficient. If teams only check pass/fail against documentation without reviewing context and risk, a specification flaw can pass all the way through the pipeline.

## 15. Integrating requirements into SDLC phases

Security requirements must be managed as part of the backlog and release criteria, with corresponding activities in each phase.

| Phase | Activity with requirements | Output/evidence |
|---|---|---|
| Initiation | Define scope, data, objectives, and risk level | Security scope, preliminary risk assessment |
| Requirements | Gather, categorize, prioritize, and approve requirements | Security requirement baseline |
| Architecture/design | Threat modeling, requirement decomposition, and control selection | Architecture decisions, threat model, control mapping |
| Development | Implementation, code review, and dependency management | Pull requests, code reviews, dependency records |
| Build/CI | Automated checks for secrets, dependencies, and artifacts | Pipeline results, SBOM or artifact provenance where applicable |
| Testing | Acceptance criteria testing and security assessments | Test reports, findings, evidence |
| Release | Check gates, exceptions, and residual risk | Release approval, exception records, sign-off |
| Operations | Monitor, remediate vulnerabilities, and review access | Logs, alerts, vulnerability records, access reviews |
| Change/retirement | Assess affected requirements, revoke access, and handle data | Change records, decommission evidence |

### Security gates and release conditions

A security gate is a checkpoint before moving to the next phase or releasing. A gate must clearly state:

- Which requirements are mandatory to pass.
- What evidence is acceptable.
- Who verifies and who approves.
- What conditions block a release.
- How findings, exceptions, and residual risks are handled.
- How decisions are stored and linked to the release version.

Do not rely on a single "zero findings" scan result as sole proof that all security requirements are met. Tools only check the issue types and scope they are configured to detect.

## 16. Managing requirement changes

Requirements can change as business needs, data, architecture, threats, suppliers, or obligations evolve. Every significant change requires an impact assessment.

A change process should include:

1. Recording the rationale and change request.
2. Identifying affected requirements, risks, designs, code, test cases, and documents.
3. Assessing impact on scope, cost, schedule, compatibility, and residual risk.
4. Reviewing with owners and relevant specialist functions.
5. Approving the new version and updating the baseline.
6. Updating traceability, test cases, release criteria, and operational docs.
7. Verifying the change is implemented and does not degrade other controls.

Do not delete old requirements without keeping history. When a requirement is replaced or retired, record the reason, effective date, approver, and replacement requirement if any.

## 17. Handling unmet requirements and exceptions

If a requirement cannot be met, the team must record the cause, residual risk, and treatment plan. Options may include:

- Redesigning or changing the architecture.
- Adding alternative technical or procedural controls.
- Narrowing scope, restricting data, or limiting access.
- Delaying release until the requirement is satisfied.
- Accepting risk or approving an exception under proper authority and time limits, if permitted by the requirement type.
- Rejecting or discontinuing the feature/relationship if the risk is unacceptable.

Exceptions must record the requirement ID, rationale, scope, risk ID, residual risk level, compensating controls, owner, expiration date, and approver. Do not treat legal or contractual obligations as waivable by internal decision alone.

At release, distinguish among "Implemented," "Verified," "Accepted exception," and "Not met." Having code written does not mean verified; having an approved exception does not mean the requirement was satisfied.

## 18. End-to-end example: security requirements for a customer profile API

An organization develops an API allowing a mobile app to access customer profiles. Profiles contain personal data and transaction information. Threat modeling identifies the risk that an authenticated user could modify the profile ID in a request to view another user's data.

### Context and risk

| Element | Content |
|---|---|
| Business objective | Customers access only profiles within their own permissions |
| Assets | Profile API, customer data, and authentication tokens |
| Scenario | A legitimate user alters the resource ID to access someone else's profile |
| Impact | Personal data exposure, complaints, handling costs, and reputational impact |
| Risk ID | RISK-API-012 |

### Requirements and acceptance criteria

| ID | Requirement | Acceptance criteria |
|---|---|---|
| SEC-API-001 | The API must authenticate requests before processing non-public profile data | Requests without a valid token are rejected and return no profile data |
| SEC-API-002 | The API must verify the principal's permissions for each requested profile | A's token cannot read or modify a profile belonging only to B |
| SEC-API-003 | The API must deny by default when permissions cannot be determined | Errors from the authorization service do not result in granted access |
| SEC-API-004 | Denied access events matching monitoring criteria must be logged | Logs contain actor, resource, timestamp, outcome, and appropriate correlation ID |
| SEC-API-005 | Logs must not contain tokens or unnecessary sensitive profile data | Inspecting logs after success and failure cases finds no prohibited secrets or sensitive payloads |

### Design, testing, and evidence

- Design enforces authorization at the service layer rather than relying solely on hiding UI buttons.
- Test cases cover the rightful owner, another user, expired tokens, missing scopes, and an unavailable authorization service.
- Tests confirm no profile data appears in responses when denied.
- Review logs to confirm required events are recorded without logging tokens or sensitive payloads.
- Link test results to the requirement ID and Risk ID.
- Before release, verify all endpoints capable of accessing profiles and assess residual risk if any endpoint remains uncovered.

This example demonstrates how security requirements translate into design, test cases, and evidence. Writing simply "the API must be secure" would make it hard for the team to know which test cases prove access control is protected.

## 19. Roles and responsibilities

| Role | Responsibility for security requirements |
|---|---|
| Product owner / business owner | Confirms business goals, scope, acceptability levels, and priorities |
| Data owner | Defines data classification, usage purpose, and protection requirements |
| Risk owner | Provides risk scenarios, assesses residual risk, and decides within authority |
| Security architect / AppSec | Advises on requirements, threat modeling, technical standards, and verification methods |
| Solution architect | Translates requirements into architecture and design decisions |
| Developer / engineering | Implements requirements in source code, configuration, and pipelines |
| QA / security tester | Builds test cases, verifies acceptance criteria, and stores evidence |
| DevOps / SRE / operations | Meets deployment, monitoring, recovery, and operational requirements |
| Legal / Compliance / Privacy | Confirms legal, contractual, and privacy obligations where relevant |
| GRC / Secure SDLC governance | Maintains processes, baselines, traceability, gates, and reporting |
| Approver / release authority | Decides on release or exceptions per authority |
| Internal Audit | Independently assesses suitability and effectiveness of governance and controls |

Security requirements do not belong solely to the security team. The product owner is accountable for goals and priorities; engineering is accountable for implementation; security supports and challenges; authorized leaders decide exceptions and residual risk per policy.

## 20. Metrics for tracking security requirement quality

Metrics should reflect the quality and effectiveness of requirement management, not merely the count of requirements created.

| Metric | Measurement | Meaning |
|---|---|---|
| Requirement coverage | Requirements mapped to risks/sources and test cases over total in-scope requirements | Measures traceability |
| Test coverage | Requirements with approved tests or verification methods over total requirements needing verification | Measures verification coverage |
| Verification pass rate | Requirements passing verification over requirements tested | Tracks implementation quality |
| Open security requirements | Unfinished requirements by priority | Identifies remaining gaps |
| Overdue requirements | Requirements past milestone due dates | Tracks delays and dependencies |
| Exception rate | Requirements handled via exception over total applicable requirements | Identifies areas frequently failing compliance |
| Rework due to late security requirements | Count or cost of changes caused by late-discovered security requirements | Evaluates effectiveness of shifting security left |
| Escaped security defects | Security defects found post-release tied to missing or unverified requirements | Assesses specification and testing quality |
| Requirement change rate | Percentage of requirements changed after baseline | Signals scope or context instability |

Each metric needs a definition, denominator, data source, frequency, and owner. Do not target 100% test coverage if it incentivizes superficial tests; evaluate coverage by risk and test quality.

## 21. Common pitfalls

- **Writing generic requirements:** lacking scope, conditions, or pass criteria.
- **Relying solely on checklists:** overlooking system-specific context, assets, threat models, and data flows.
- **Writing early but never updating:** requirements no longer reflect new architecture, data, or threats.
- **Prescribing solutions prematurely:** locking design into one technology without stating the protection goal.
- **No owner:** no one confirms meaning, priority, or requirement changes.
- **Unlinked to risk:** failing to explain why a requirement is needed and what its priority is based on.
- **Missing acceptance criteria:** implementation teams interpret independently and QA does not know what to test.
- **Testing only positive paths:** neglecting unauthorized access, invalid data, dependency failures, or abuse behaviors.
- **Equating implemented with verified:** code is written, but proof of proper behavior is missing.
- **Lack of bidirectional traceability:** changes to risks or requirements fail to update related tests and components.
- **Using scans as sole evidence:** omitting process, permission, design, recovery, and operational requirements.
- **Indefinite exceptions:** unmet requirements persist without owners or remediation plans.
- **Skipping post-release checks:** requirements verified only in test environments while production configuration differs.

## 22. Alignment with frameworks and standards

The frameworks and standards below can support building and governing security requirements in the Secure SDLC. Organizations must check applicable versions, scopes, and obligations before adopting them as internal requirements.

- **ISO/IEC 27001** sets requirements for an information security management system, including risk management, accountability, controls, and improvement. Product security requirements should align with ISMS objectives and risks.
- **ISO/IEC 27002** provides guidance on information security controls, supporting requirements for access, data, operations, suppliers, and monitoring.
- **ISO/IEC 27034** focuses on application security and supports integrating requirements, controls, and assurance activities into the application lifecycle.
- **NIST Secure Software Development Framework (SSDF), SP 800-218** provides secure software development practices to help organizations define activities and outcomes integrated into development workflows.
- **NIST Cybersecurity Framework 2.0** helps link requirements to govern, identify, protect, detect, respond, and recover functions in a risk context.
- **OWASP ASVS** offers structured application security verification requirements, useful as a reference to build technical criteria suited to the application type.
- **OWASP SAMM** supports assessing and improving security maturity across the software development lifecycle.

Do not copy a standard's requirement list verbatim without evaluating context. Select, tailor, and trace requirements based on assets, risks, obligations, architecture, and organizational maturity.

## Conclusion

Security requirements translate protection objectives and risk assessment results into concrete conditions that products, systems, and development processes must meet. Quality requirements must be clear, verifiable, sourced, owned, prioritized by risk, traced to design and testing, and managed when context changes.

In the Secure SDLC, security requirements must be considered from initiation and maintained across design, development, testing, release, operations, and decommissioning. Acceptance criteria and verification evidence distinguish implemented requirements from truly effective ones. Where gaps exist, organizations must assess residual risk, remediate or approve exceptions under proper authority, and track until closure. This approach aligns information security risk governance with software development activities and business objectives.
