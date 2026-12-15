# OWASP ASVS architecture: application security verification standard architecture

## 1. Learning objectives

After this lesson, you can:

- Explain the purpose of the OWASP Application Security Verification Standard (ASVS) and its role in application security architecture.
- Distinguish ASVS from the OWASP Top 10, Web Security Testing Guide, and other security governance frameworks.
- Understand the requirement structure, verification levels, applicability scope, evidence, and versioning of ASVS.
- Select the appropriate verification level based on risk, data, exposure, and business impact.
- Map ASVS requirements onto architecture, trust boundaries, components, data flows, and development workflows.
- Build a testable requirement profile, verification plan, and traceability matrix.
- Combine automated testing, manual reviews, and operational verification to assess compliance.
- Manage exceptions, version upgrades, and acceptance evidence across the product lifecycle.

## 2. What is OWASP ASVS?

The **OWASP Application Security Verification Standard (ASVS)** is a structured set of requirements for verifying application security controls. The standard helps developers, architects, testers, and assessors align on what must be protected, how to verify it, and what evidence proves a requirement has been met.

ASVS provides a shared language for verifiable security requirements. Rather than simply stating an application must be secure, project teams can define concrete requirements for authentication, session management, access control, input handling, data protection, communication, configuration, and related areas.

ASVS can be used to:

- Define security requirements from the design phase.
- Embed controls into architecture and acceptance criteria.
- Guide code reviews, configuration reviews, and testing.
- Assess an existing application against a chosen assurance level.
- Facilitate communication among product, security, operations, and partner teams.
- Track gaps and remediation plans across versions.

ASVS is a standard for verifying application security requirements. It does not by itself produce a complete architecture, replace threat modeling, or replace understanding business context. Project teams must use the standard's requirements to make design decisions suited to actual risks.

### 2.1. ASVS and application security architecture

Security architecture describes how a system is partitioned into components, trust boundaries, data flows, identities, privileges, and protective mechanisms. ASVS provides a requirement set to verify whether those mechanisms are designed and implemented properly.

For example, an architecture might specify:

- Users authenticate via an identity provider.
- The API gateway validates tokens and forwards requests to services.
- Services enforce object-level permissions.
- Databases accept connections only from authorized workloads.
- Audit services record sensitive actions.
- Secrets are issued via a secret manager.

ASVS translates these decisions into testable verification questions: how tokens are validated, how sessions are protected, at which layer permissions are enforced, how sensitive data is protected at rest and in transit, and whether privileged actions are logged.

### 2.2. ASVS is not a list of common flaws

A list of common flaws typically helps identify issue categories or trends. ASVS goes further by providing requirements to verify defensive controls.

| Tool or framework | Primary purpose | How to use with ASVS |
|---|---|---|
| OWASP Top 10 | Communicate common application risk categories | Use to raise awareness and guide threat discovery |
| OWASP ASVS | Define verifiable security requirements | Use as requirement baseline and evaluation criteria |
| OWASP Web Security Testing Guide | Guide web application testing methodology | Use as reference for how to test |
| Threat modeling | Identify assets, threats, trust boundaries, and attack paths | Use to select requirements and prioritize controls |
| Secure SDLC | Integrate security across the development lifecycle | Use to schedule when ASVS requirements are executed |
| Security architecture review | Evaluate architectural decisions and structure | Use to check requirement readiness prior to implementation |

Completing an ASVS checklist must not be treated as sole proof that an application has no vulnerabilities. An application may satisfy many requirements while still harboring custom business logic flaws or unverified deployment configurations.

## 3. Structural architecture of ASVS

When an organization adopts ASVS, it must understand the related layers of information and how they combine.

### 3.1. Standard version

Every requirement set belongs to a specific version. The version dictates requirement content, organization, and identifiers. During assessments, explicitly document the version used to prevent assessors and developers from interpreting requirement IDs differently.

An assessment record should document:

- Standard name and version.
- Baseline lock date or milestone.
- Official documentation source.
- Application and environment scope.
- Selected verification level.
- Organizational profiles or supplemental requirements.
- Handling rules for non-applicable requirements.

Do not use requirement numbers from an older version as if they remain identical in newer versions. When upgrading the standard, compare requirement content and semantics rather than matching IDs alone.

### 3.2. Requirement groups and identifiers

ASVS organizes requirements by security domain. Each requirement carries an identifier within its corresponding version, enabling links across docs, designs, test cases, and reports.

In practice, one requirement can span multiple components. For example, an access control requirement may affect the API gateway, services, repository layer, and administrative interface.

When storing identifiers, retain all of:

- ASVS version.
- Requirement ID.
- Requirement text per that version.
- Applicable verification level.
- Related components or flows.
- Verification method and evidence.

### 3.3. Requirements as verifiable units

An ASVS requirement must be interpreted as an assessable condition. Practitioners need to know:

- Which systems or components are in scope.
- Which condition must hold true.
- What the expected behavior is.
- Which evidence proves the condition is met.
- How to handle requirements that do not apply or fail.

Do not turn requirements into generic assertions like "secured" or "encrypted". Specify algorithms, configurations, enforcement locations, key management practices, and testing methods suited to the context.

### 3.4. Verification levels

ASVS defines verification levels of increasing rigor. Each level targets different application types and risk profiles. The levels are commonly interpreted as:

| Level | Orientation | Typical usage context |
|---|---|---|
| Level 1 | Baseline level suitable for lower-risk applications needing foundational checks | Informational websites, simple apps, low-sensitivity data |
| Level 2 | Common level for most applications handling important data or business functions | Enterprise applications, customer services, data-processing APIs |
| Level 3 | Higher assurance level for very high-risk or high-impact systems | Critical systems, financial systems, sensitive data, or broad privileged functions |

These descriptions guide selection rather than acting as automatic classification rules. Read the requirements of the exact ASVS version and consult official guidance before committing to a compliance level.

Higher levels typically demand deeper testing scope, stricter evidence, and verification of more conditions. Do not choose Level 3 merely to claim a high security label if the project team lacks the capability to meet and sustain the corresponding requirements.

### 3.5. Scope and applicability

A requirement may apply to some components while not applying to others. For example, file upload requirements do not apply to a service that neither accepts nor processes files. However, concluding non-applicability must rely on architectural and data-flow evidence.

Common statuses used in internal profiles:

- Applicable: requirement falls within scope.
- Not applicable: requirement does not fit verified functions or architecture.
- Implemented: control has been deployed.
- Verified: passing test evidence exists.
- Gap: unmet or insufficient evidence.
- Exception: approved risk acceptance or compensating measure exists.

This is a status-management approach for project records; distinguish these from official statuses or terminology used by specific assessment tools.

## 4. Selecting an ASVS level by risk

### 4.1. Assessing application context

Before choosing a level, evaluate:

- Types of data the application processes.
- Number of users and tenants.
- Degree of Internet exposure.
- Financial, administrative, or approval functions.
- Potential to impact other systems.
- Service account and workload privileges.
- Contractual, legal, and customer mandates.
- Complexity and ability to sustain controls.
- Impact if data is disclosed, altered, or rendered unavailable.

Do not rely solely on labels like "internal" or "public". An internal application with access to all customer data or the cloud control plane can carry very high risk.

### 4.2. Analyzing exposure and trust boundaries

Map the trust boundaries:

- Internet to edge, WAF, or API gateway.
- Gateway to services and service mesh.
- Services to databases, caches, and message brokers.
- Workloads to cloud metadata, control plane, and secret manager.
- Application to identity provider and partner systems.
- Privileged users to administrative interfaces.
- CI/CD to source, artifact registry, and production.

For each boundary, identify identities, protocols, data, permissions, and controls. ASVS helps verify that relevant requirements are applied at the right places.

### 4.3. Selecting a level and recording rationale

A level-selection decision should include:

- Chosen level.
- In-scope assets and functions.
- Data and business impact.
- Trust boundaries and exposure.
- Supplemental requirements beyond the baseline.
- Critical requirement groups.
- Approver and review date.

If multiple applications or modules exist, different levels may be used by scope, provided boundaries are clear and shared components are not omitted.

### 4.4. Raising the level when context changes

Re-evaluate the verification level when:

- The application begins processing more sensitive data.
- APIs are opened to partners or the Internet.
- Administrative or payment functions are added.
- Systems are merged with new tenants or identity providers.
- An incident reveals greater-than-expected impact.
- Customer, contractual, or legal mandates change.
- Architecture shifts to multi-service or new cloud models.

The ASVS level should not be treated as permanent. It is tied to the scope and context of a specific product version.

## 5. Mapping ASVS to application architecture

### 5.1. From requirements to components

A security requirement must be tied to its enforcement point. Examples:

| Control domain | Potentially involved architectural components | Design questions |
|---|---|---|
| Authentication | Identity provider, gateway, application service | Where and how is identity verified? |
| Session management | Web frontend, API, session store | How are sessions created, renewed, revoked, and protected? |
| Access control | Gateway, service, policy engine, repository | Where are permissions checked by subject, action, resource, and context? |
| Input validation | API boundary, parser, business service | How is untrusted data validated before use? |
| Output encoding | Template engine, frontend, API response | How is data encoded accurately for output context? |
| Cryptography | Application, TLS termination, KMS, HSM | How are algorithms, keys, and cryptographic lifecycles managed? |
| Data protection | Database, object storage, cache, backup | How is data classified, minimized, encrypted, and deleted? |
| Logging and monitoring | Application, gateway, SIEM | How are security events logged and protected? |
| File handling | Upload service, scanner, object storage | How are files inspected, stored, and distributed safely? |
| API and service communication | API gateway, service mesh, partner integration | How are service identity, permissions, and data in transit controlled? |

This table illustrates architectural mapping rather than an official list of ASVS requirement IDs.

### 5.2. Creating traceability between requirements and architecture

For each selected requirement, record:

- Requirement ID and version.
- Description of the condition to satisfy.
- Related components or trust boundaries.
- Design control.
- Accountable owner.
- Verification method.
- Evidence to collect.
- Status and gaps.
- Links to related threats or risks.

A requirement may be enforced across multiple layers. For example, authorization may be checked at the gateway to reject invalid requests, yet services still need object-level permission checks because the gateway lacks sufficient business context.

### 5.3. Distinguishing architectural, implementation, and operational controls

**Architectural controls** specify protective mechanisms and placement. For example, every data-modifying operation must pass through an authorization policy at the service layer.

**Implementation controls** realize that mechanism. For example, middleware invokes the policy engine and repositories return only objects within authorized scope.

**Operational controls** sustain effectiveness. For example, policy changes are audited, administrative privileges are restricted, and logs are monitored.

A sound architectural decision can still fail if implemented poorly or left unmaintained operationally.

### 5.4. Designing for testability

From the outset, architecture should provide observability and testability:

- Logs or audit events for sensitive actions.
- Test interfaces or representative test environments.
- Inspectable, version-controlled configurations.
- Test identities across diverse roles and permissions.
- Documentation of data flows and trust boundaries.
- Evidence of TLS, certificates, key management, and policies.
- Reproducible builds linking artifacts to source versions.

If you cannot identify what evidence proves a requirement passes, clarify the requirement and testing method prior to release.

## 6. Security domains to reflect in architecture

### 6.1. Authentication and identity lifecycle

Design must specify:

- Identity sources and federation protocols.
- Authentication policies for users, administrators, and workloads.
- MFA or step-up authentication for sensitive operations.
- Provisioning, deprovisioning, and revocation mechanisms.
- Account recovery workflows.
- Constraints on token audience, issuer, and lifetime.
- Credential protection and brute-force or credential-stuffing defenses.

Never assume successful authentication means the user may access every resource. Authorization must be evaluated separately per business logic.

### 6.2. Session management

Architecture must describe:

- Where sessions are created and stored.
- Cookie attributes and client-side protections.
- Idle and absolute timeout durations.
- Session renewal and session fixation defenses.
- Session revocation on logout, password change, or suspected compromise.
- CSRF protection when using automatically transmitted cookies.
- How session state synchronizes across multiple instances.

### 6.3. Authorization and multi-tenancy

- Enforce default deny and least privilege.
- Check permissions server-side for every action.
- Constrain tenant and ownership in data queries.
- Protect sensitive properties against mass assignment.
- Control administrative functions and approval workflows.
- Audit permission changes and privileged actions.
- Test horizontal, vertical, and cross-tenant access.

### 6.4. Validation, encoding, and injection defense

- Define input schemas at every boundary.
- Validate type, length, value range, and data relationships.
- Use parameterized queries for data queries.
- Encode output appropriately for HTML, JavaScript, URL, or CSS contexts.
- Avoid concatenating shell commands from untrusted data.
- Restrict parsers, deserialization, and complex formats.
- Handle redirects, URL fetching, and SSRF at both application and network egress layers.

Validation and encoding serve different goals. Validation determines whether data fits business rules; encoding ensures data is safely interpreted in the output context.

### 6.5. Cryptography and key management

Architecture must specify:

- TLS and mTLS on appropriate connections.
- Organizationally approved algorithms and configurations.
- Where keys are generated, stored, and used.
- Separation of key management privileges from key usage privileges.
- Rotation, revocation, backup, and recovery.
- Encryption of data at rest and in transit.
- Management of workload secrets and credentials.

Never design custom cryptographic algorithms. Use maintained cryptographic libraries and services, configured properly with key management processes.

### 6.6. Data protection and privacy

- Classify data and define processing purposes.
- Minimize collection and cap retention periods.
- Control access privileges and sharing flows.
- Apply appropriate encryption and key management.
- Delete or anonymize data per policy.
- Protect backups, exports, caches, and logs.
- Avoid placing sensitive data in error messages or telemetry.

### 6.7. Error handling, logging, and monitoring

- Return errors useful to clients without disclosing stack traces, secrets, or internal data.
- Log authentication events, authorization decisions, configuration changes, and privileged operations.
- Synchronize clocks and attach correlation IDs.
- Protect logs from tampering and unauthorized access.
- Define retention and role-based log access permissions.
- Trigger alerts for anomalous behavior and repeated security failures.

### 6.8. Files, uploads, and untrusted content

- Verify actual content types and enforce size limits.
- Rename and store files outside the web root where appropriate.
- Scan for malware or inspect content based on risk.
- Prevent execution of uploaded files.
- Check download and sharing permissions.
- Constrain archive extraction and path handling.
- Manage download links and access expiries.

### 6.9. APIs and service-to-service communication

- Authenticate clients and workload identities.
- Enforce authorization by object, function, and property.
- Bound rate, payload size, and resource consumption.
- Control API schemas, versions, and errors.
- Protect webhooks, callbacks, and signature verification.
- Manage CORS and origins per requirements.
- Control egress and third-party endpoints.

### 6.10. Configuration and supply chain

- Manage configurations per environment with change control.
- Disable debug features and unneeded endpoints.
- Scan dependencies, images, and artifacts.
- Generate SBOMs and link them to artifacts.
- Verify package origins, signatures, and provenance where available.
- Protect CI/CD runners, tokens, and deployment identities.
- Restrict registry and production access privileges.

## 7. Building an ASVS requirement profile

### 7.1. What is a profile?

A requirement profile is a selected and organized set of requirements tailored to an application type, product, or system group. A profile can combine the ASVS level baseline, industry or data-specific supplemental requirements, and organizational applicability rules.

Profiles prevent each project from picking requirements arbitrarily. They establish a shared standard while still permitting risk-based control additions.

### 7.2. How to build a profile

1. Lock the ASVS version.
2. Define in-scope systems, components, and environments.
3. Choose the verification level based on risk.
4. Pull requirements for the chosen level from the official standard version.
5. Map requirements to components and trust boundaries.
6. Identify non-applicable requirements along with evidence.
7. Add custom requirements from threat models, contracts, or policies.
8. Assign owners and verification methods.
9. Approve the profile and embed it into the SDLC.
10. Review when architecture or standard versions change.

### 7.3. Do not discard requirements arbitrarily

If a requirement is marked non-applicable, provide justification and evidence. For instance, if a system has no file upload feature, related requirements may be non-applicable within verified scope. However, if a service accepts files via an internal API or message queue, the requirement cannot be dropped merely because the web UI lacks an upload button.

If a requirement is hard to meet, record a gap or exception, identify compensating controls, and assign an approver. Never flip a status to passing just to finish a checklist.

### 7.4. Conceptual profile template

~~~yaml
asvs_profile:
  application: customer-portal
  standard:
    name: OWASP ASVS
    version: pinned-version
    verification_level: 2
  scope:
    components:
      - web-frontend
      - api-gateway
      - customer-service
      - identity-integration
      - data-store
    environments:
      - production
      - staging
  requirement_selection:
    baseline: selected-level-requirements
    additional_controls:
      - tenant-isolation
      - sensitive-export-audit
  evidence:
    owner: application-security
    repository: security-evidence
  review:
    approved_by: security-architecture
    review_on_change: true
~~~

This is an illustrative internal record template, not an official OWASP data format. Field names and statuses must be adapted to the organization's requirement management tool.

## 8. Integrating ASVS into the Secure SDLC

### 8.1. Requirements and initiation phase

- Classify the application and data.
- Define owner, scope, and ASVS level.
- Create the requirement profile.
- Identify legal, contractual, and policy mandates.
- Embed security criteria into Definition of Ready and Definition of Done.
- Plan evidence and testing resources.

### 8.2. Architecture and design phase

- Diagram components and data flows.
- Identify trust boundaries and entry points.
- Conduct threat modeling.
- Map ASVS requirements to components.
- Review authentication, authorization, session, crypto, and data protection.
- Record architectural decisions and trade-offs.
- Design for testability and auditability.

### 8.3. Development phase

- Follow relevant secure coding standards.
- Review code by requirement category.
- Scan secrets, dependencies, and source code.
- Verify schemas, validation, and output encoding.
- Check permissions by object, function, and property.
- Save code review evidence and pipeline results.

### 8.4. Build and testing phase

- Run SAST, SCA, secret scanning, and configuration scans.
- Use unit tests and integration tests for security controls.
- Execute DAST and API testing.
- Review deployment configurations and network policies.
- Run negative tests for permissions and trust boundaries.
- Manually test requirements that cannot be automated.
- Record test version, environment, results, and limitations.

### 8.5. Release and operations phase

- Confirm mandatory requirements are verified.
- Review open findings and exceptions.
- Inspect actual artifacts and configurations.
- Link results to specific releases or build digests.
- Monitor logs, alerts, and architectural changes.
- Re-assess upon major changes or new advisories.

### 8.6. Integration diagram

~~~mermaid
flowchart TD
    A[Classify application and risk] --> B[Select ASVS version and level]
    B --> C[Create requirement profile]
    C --> D[Threat model and architecture]
    D --> E[Map requirements to components]
    E --> F[Design and development]
    F --> G[Automated and manual testing]
    G --> H[Collect evidence]
    H --> I{Meets release criteria?}
    I -->|No| J[Remediate or approve exception]
    J --> G
    I -->|Yes| K[Release and monitor]
    K --> L[Review upon change]
    L --> C
~~~

## 9. Verification methods and evidence

### 9.1. Choosing appropriate methods

| Method | Best suited for verifying | Limitations |
|---|---|---|
| Architecture review | Trust boundaries, data flows, design decisions | Does not prove code executes correctly |
| Code review | Logic, validation, authorization, and error handling | May miss runtime configurations |
| SAST | Selected classes of source code bugs | Has false positives and misses business logic |
| SCA | Dependencies and component vulnerabilities | Does not prove actual exploitability |
| DAST | Behavior of running applications | Struggles to cover all states and business flows |
| API testing | Authentication, authorization, schemas, and API limits | Depends on test data quality and coverage |
| Configuration review | TLS, headers, secrets, access policies, and deployments | Point-in-time and environment-specific |
| Penetration testing | Combined exploitability and attack paths | Snapshot bounded by scope and time |
| Operational evidence | Logs, audits, key lifecycles, and monitoring | Does not replace design and code checks |

No single tool can verify all ASVS requirements. Choose methods based on the nature of the requirement and the risk if the control fails.

### 9.2. Good evidence

Evidence must enable an independent assessor to understand what was tested and what the outcome was.

An evidence package may include:

- Requirement ID and version.
- Component and environment scope.
- Acceptance criteria.
- Test cases or review procedures.
- Timestamp and executor.
- Relevant tools, versions, and configurations.
- Sanitized results, logs, or screenshots.
- Findings, exceptions, and disposition decisions.
- Link to a specific build or release.

Standalone screenshots are rarely sufficient if environment, timestamp, and test conditions cannot be established. Prefer reproducible evidence tied to system artifacts or versions.

### 9.3. Requirement traceability matrix

| Field | Example content |
|---|---|
| Standard version | Locked ASVS version |
| Requirement ID | Requirement code in that version |
| Requirement summary | Condition to verify |
| Component | API, frontend, identity, or database |
| Design control | Protective decision or mechanism |
| Owner | Accountable team |
| Verification method | Review, test, scan, or inspection |
| Evidence reference | Test run, report, commit, or config |
| Status | Verified, gap, N/A, or exception per internal convention |
| Review date | Most recent evaluation date |

Every requirement must trace from the standard to design, implementation, testing, and evidence. When a requirement spans multiple components, preserve each link rather than listing a single generic owner.

### 9.4. Conclusion criteria

The conclusion for each requirement should be one of clearly defined internal statuses:

- Passed: evidence confirms the requirement's conditions are satisfied.
- Failed: evidence shows the control is missing or flawed.
- Unverified: insufficient evidence exists.
- Not applicable: justified and backed by scope evidence.
- Exception: residual risk accepted by proper authority within a time bound.

Never change an unverified status to passed simply because a single scan found no issues.

## 10. Managing exceptions and standard changes

### 10.1. Controlled exceptions

Every exception should record:

- Requirement ID and version.
- Component and environment.
- Reason unmet.
- Risk and impact.
- Compensating controls.
- Owner and approver.
- Expiration date and review schedule.
- Closure criteria or transition to remediation.

Exceptions must not hide gaps. If a requirement involves severe risk, evaluate whether release is permissible under organizational policy.

### 10.2. Upgrading ASVS versions

When a new version of the standard is released:

1. Identify versions currently used across profiles.
2. Read official changelogs between versions.
3. Map added, modified, removed, or renumbered requirements.
4. Determine whether legacy requirements remain valid or need replacement.
5. Assess impact on architectures and test suites.
6. Update requirement profiles and traceability matrices.
7. Run a gap assessment and create a migration plan.
8. Record the effective date and completion deadline.

Do not update requirement IDs automatically without inspecting content. Identical IDs across two versions do not guarantee identical meaning.

### 10.3. Architectural changes

Trigger an ASVS review when:

- Adding new APIs or features.
- Changing identity providers or session models.
- Splitting or merging services.
- Adding tenants or changing data classifications.
- Moving services to cloud or altering network boundaries.
- Changing payment, upload, or export systems.
- Onboarding new vendors or integrations.
- Altering cryptography, secret management, or logging mechanisms.

## 11. Practical example: applying ASVS to a customer portal

A customer portal supports login, viewing invoices, updating personal details, and downloading reports. The architecture comprises a web frontend, API gateway, customer service, identity provider, database, and object storage.

### 11.1. Establishing context

- Data includes personal information and invoices.
- APIs are reachable from the Internet.
- Multiple enterprise tenants exist.
- Regular users and administrators hold different privileges.
- Reports are stored as files.
- Identity provider supports MFA and federation.

The architecture team selects the verification level based on risk and product requirements, then locks the ASVS version used as baseline.

### 11.2. Mapping requirements to components

| Component | Risks to control | Design and verification direction |
|---|---|---|
| Web frontend | Session theft, CSRF, XSS | Proper cookies, CSRF defense, output encoding, and browser tests |
| Identity provider | Account takeover, token misuse | MFA, token validation, session revocation, and auditing |
| API gateway | Malformed requests, rate abuse | TLS, authentication, request limits, and logging |
| Customer service | IDOR, cross-tenant access | Server-side object and tenant authorization |
| Database | Data exposure, privilege misuse | Least privilege, parameterized queries, and auditing |
| Object storage | File exposure and link sharing | Private access, time-limited signed URLs, and permission checks |
| Monitoring | Lack of incident trail | Audit events, correlation IDs, and alerts |

### 11.3. Creating tests and evidence

- User A cannot read user B's invoices.
- Tenant A users cannot access tenant B resources.
- Expired or wrong-audience tokens are rejected.
- Logout and session revocation invalidate sessions as designed.
- Uploads or downloads validate permissions and content types properly.
- APIs do not return out-of-scope administrative fields.
- Logs capture sensitive actions without storing tokens or secret data.
- Production artifacts and configurations tie back to test results.

### 11.4. Evaluating results

If the API gateway validates tokens yet customer service fails to verify ownership, the authorization requirement remains unmet. If a test checks only that the UI hides the invoice download button, it does not prove the download API is protected. Evidence must verify actual server-side execution paths.

## 12. Common mistakes when applying ASVS

- Choosing the verification level solely from the application category name.
- Using a checklist without defining component scope.
- Using requirement IDs from an old version without recording the version.
- Treating SAST or DAST reports as proof for the entire standard.
- Marking N/A without rationale and evidence.
- Testing only the UI while ignoring APIs and background jobs.
- Failing to link requirements to owners and architectural components.
- Failing to inspect actual deployment configurations.
- Assessing once pre-release and failing to review when architecture changes.
- Using open-ended exceptions without expiry.
- Bundling distinct requirements into one test lacking separate criteria.
- Treating certifications or assessment reports as guarantees of zero vulnerabilities.

To avoid these pitfalls, maintain clear traceability, choose appropriate verification methods, and update profiles across the product lifecycle.

## 13. ASVS governance metrics

| Metric | Meaning |
|---|---|
| Requirement coverage | Percentage of profile requirements classified and assigned an owner |
| Verification coverage | Percentage of requirements with defined testing methods and evidence |
| Verified pass rate | Percentage of requirements verified as passing |
| Open gap count | Number of unmet requirements or missing evidence |
| Exception age | Duration exceptions have remained active |
| Evidence freshness | Recency of evidence relative to the current release |
| Architecture mapping coverage | Percentage of requirements linked to components and trust boundaries |
| Change review coverage | Percentage of architectural changes evaluated for ASVS impact |
| Remediation lead time | Time to close gaps from detection to verified closure |

Do not optimize a single metric in isolation. A high pass rate can mislead if scope is too narrow or many requirements are marked non-applicable. Reports must accompany coverage, exceptions, evidence quality, and product version.

## 14. ASVS architecture and implementation checklist

- [ ] ASVS version and standard source are locked.
- [ ] Scope of applications, APIs, services, and environments is defined.
- [ ] Verification level is chosen based on risk with rationale.
- [ ] Requirement profile and N/A handling rules are established.
- [ ] Component, data flow, and trust boundary diagrams are created.
- [ ] Requirements are mapped to components, owners, and design controls.
- [ ] Verification methods are defined for each requirement.
- [ ] Requirements are integrated into SDLC and release criteria.
- [ ] Automated testing, reviews, and manual verification are combined.
- [ ] Evidence is tied to specific versions, environments, and artifacts.
- [ ] Gaps and exceptions have owners, remediation actions, and deadlines.
- [ ] A process exists to upgrade ASVS versions and re-evaluate profiles.
- [ ] Architectural changes trigger reviews of affected requirements.
- [ ] Coverage, verification, exception, and remediation metrics are tracked.

## 15. Self-check exercises

**Exercise 1 — Selecting a verification level**

An internal application is newly opened to partners and begins processing personal data. Identify the factors to evaluate before choosing an ASVS level.

**Hint:** consider exposure, data, tenants, functions, privileges, trust boundaries, business impact, and contractual mandates. Document rationale for the selected level and scope.

**Exercise 2 — Mapping requirements to architecture**

An API gateway validates tokens, yet the data-processing service fails to verify object ownership. Analyze the gap and propose how to map authorization requirements across components.

**Hint:** distinguish gateway authentication from business authorization in the service; check object, action, tenant, and property; add negative tests and server-side evidence.

**Exercise 3 — Evaluating evidence**

A project has a clean DAST report and marks all ASVS requirements as passed. Explain why this evidence is insufficient and propose additional verification types.

**Hint:** DAST does not cover every requirement or business flow. Combine architecture review, code review, SAST, SCA, API testing, configuration review, manual verification, and operational evidence.

## 16. Conclusion

OWASP ASVS provides a structured set of requirements to verify application security controls at an appropriate assurance level. When embedding ASVS into architecture, project teams must lock the version and scope, select levels by risk, map requirements to components and trust boundaries, define testing methods, store evidence, and manage exceptions. Integrating these steps into the Secure SDLC makes security requirements traceable from design through implementation, testing, and operations while sustaining effectiveness as applications evolve.
