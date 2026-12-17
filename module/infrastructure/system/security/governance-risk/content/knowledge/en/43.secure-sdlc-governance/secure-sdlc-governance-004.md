# Code review policy

Source code is where many decisions regarding security, privacy, reliability, and maintainability are directly expressed. A small change can broaden access permissions, expose credentials, bypass input validation, or alter how the system processes data. If a defect enters a release branch and gets deployed, remediation costs are usually higher and the blast radius can be much larger.

**Code review** is the activity where one or more qualified people examine source code changes before integrating them into a controlled branch or version. Its purpose is to assess correctness, security, readability, architectural fit, and testability of the change; uncover defects and risks; share knowledge; and create an audit trail of the approval process.

A **code review policy** specifies when reviews are required, who can perform and approve them, what must be checked, how findings are handled, conditions for integration, and what evidence must be retained. In Secure SDLC governance, this policy connects security requirements to daily development work, enabling the organization to apply controls consistently according to the change's risk level.

A sound policy does not reduce code review to clicking an approve button. Reviewers must understand the change's intent and context, inspect meaningful code, evaluate impact, and require resolution of critical issues before integration. Automated tools can detect certain defects, but they do not replace reviewing business logic, data flows, trust boundaries, and change impact.

## Learning objectives

After this lesson, learners will be able to:

- Explain the role of code review in the Secure SDLC and governance.
- Define scope, targets, and mandatory triggers for source code review.
- Distinguish responsibilities across authors, reviewers, approvers, code owners, and security teams.
- Design review workflows based on risk, size, and sensitivity of changes.
- Apply criteria for reviewing quality, security, privacy, and operability.
- Classify findings, request remediation, and manage exceptions.
- Integrate reviews with pull requests, CI/CD, automated checks, and branch protection.
- Define evidence, metrics, and mechanisms for improving the policy.

## 1. What is a code review policy?

A code review policy is a set of governance rules defining how an organization inspects and approves source code changes. The policy may apply to applications, services, libraries, scripts, infrastructure-as-code configurations, pipelines, test code, and other software components managed by the organization.

The policy must clarify four questions:

1. **What must be reviewed?** Define repositories, change types, branches, systems, and risk levels.
2. **Who reviews and approves?** Define competence, number of reviewers, independence, and authority.
3. **What is reviewed?** Define technical, security, privacy, architectural, testing, and operational criteria.
4. **When can it be integrated?** Define completion conditions, unresolved findings, exceptions, and evidence.

### Objectives of code review

- Detect logic errors, security flaws, and deviations from requirements.
- Verify changes comply with architecture, standards, and coding conventions.
- Reduce the risk of introducing secrets, sensitive data, or insecure configurations into repositories.
- Ensure changes have appropriate tests and are operable.
- Build shared understanding of the codebase and reduce single-person dependency.
- Record decisions, comments, approvals, and issue resolutions.
- Support traceability when bugs, incidents, or audits occur.

### Code review does not replace other controls

Code review alone does not prove an application is secure. It must be combined with threat modeling, unit testing, integration testing, security testing, static code analysis, dependency scanning, secrets management, build controls, and pre-release testing. Each activity detects a different class of issues.

A reviewer may miss defects due to time constraints or missing context. Analysis tools may miss logic flaws or produce false positives. Therefore, the policy must specify complementary control layers and how to handle situations where a control layer is unavailable.

## 2. Scope of application

Scope must be defined by the assets and development processes for which the organization is accountable.

### In-scope items

- Source code for web, mobile, desktop, and backend applications.
- APIs, services, background jobs, functions, and integrations.
- Shared libraries, SDKs, and internal components.
- Deployment, operational, migration, and data administration scripts.
- Infrastructure as Code, container build files, and platform configurations.
- CI/CD pipelines, automation workflows, and build configurations.
- Test code capable of accessing real data or live environments.
- Changes to permissions, authentication, encryption, logging, and data processing.
- Code developed by suppliers or partners under contract.

### Items that may need separate workflows

Certain auto-generated components, unmodified vendor code, or UI-based configuration changes may require equivalent controls outside standard pull request workflows. The policy must clearly state how verification, evidence storage, and approval work in these cases.

### Repository inventory

The organization should maintain an inventory of repositories with owners, criticality classifications, data types, deployment environments, and review requirements. New repositories must be brought under governance before holding organizational code or secrets.

### External source code

For open-source code, vendor code, or tool-generated code, the organization must establish responsibilities for checking licenses, provenance, integrity, and supply chain risk. Receiving code from outside does not eliminate the need for evaluation before use.

## 3. Governance principles

The policy should rest on the following principles:

### Review before integration

Changes must be reviewed and meet mandatory conditions before merging into protected branches. Post-deployment review is only a supplemental detective activity and does not replace pre-integration control.

### Appropriate separation of roles

Authors must not self-approve their own changes when the policy requires independent review. For critical changes, approvers must hold suitable expertise and authority.

### Proportionate to risk

Changes affecting authentication, authorization, sensitive data, cryptography, trust boundaries, or production infrastructure require deeper scrutiny than low-risk documentation or UI tweaks.

### Focus on changes and context

Reviewers must understand requirements, the problem being solved, system impact, and assumptions. Reading diffs without understanding context can miss design flaws or impacts beyond the changed lines.

### Specific and actionable feedback

Comments should point out the location, issue, rationale, and verification method. Avoid subjective comments or remarks unrelated to review criteria.

### Traceable

Requirements, changes, reviewers, approvals, tests, findings, and resolutions must be linked in a managed tool.

### Continuous improvement

Organizations should analyze escaped defects, recurring findings, review turnaround times, and developer feedback to improve criteria and guidance.

## 4. Classifying changes by risk level

Not every change needs the same number of reviewers or review depth. Risk classification helps use review time effectively and focus on changes capable of causing major consequences.

### Classification factors

- Criticality of the application or service.
- Types of data processed and sensitivity.
- Whether the change affects authentication, authorization, or session management.
- Whether trust boundaries, public APIs, or data flows change.
- Whether cryptography, keys, secrets, or protection mechanisms change.
- Whether data queries, migrations, or database permissions change.
- Whether infrastructure, cloud, network, container, or pipeline configs change.
- Complexity, diff scope, and reversibility.
- Potential blast radius across services or customers.
- Level of automation and reliability of existing tests.

### Illustrative severity matrix

| Level | Example | Reference review requirement |
|---|---|---|
| Low | Documentation edits, static display text updates, proven behavior-preserving refactors | One suitable reviewer or repository-defined checks |
| Medium | Routine business logic changes, internal APIs, or non-sensitive queries | At least one independent reviewer and relevant tests |
| High | Changes to authentication, authorization, personal data, public APIs, payment processing, or third-party integrations | Reviewer with appropriate expertise; security checks and enhanced testing |
| Very high | Changes to cryptography, trust boundaries, privileged access, release pipelines, production infrastructure, or broad protections | Multiple reviewers or designated specialist approvals; additional testing and evidence |

Levels and reviewer counts must be approved by the organization. Do not treat this illustrative table as a legal mandate or universal threshold for all projects.

### Mandatory escalation triggers

A change with few lines can still carry high risk if it modifies access permissions, signature verification, token handling, or input validation. Diff size is not the sole factor determining review level.

### Emergency changes

When urgent fixes are needed, the organization may follow an approved emergency process with compensating controls, documented rationale, and retrospective review within a defined timeframe. The emergency process must not become a routine way to bypass reviews.

## 5. Roles and responsibilities

Defining roles prevents situations where no one is accountable or an author self-validates an entire change.

| Role | Responsibilities |
|---|---|
| Author | Describes the change, links requirements, self-checks, writes tests, and responds to feedback |
| Reviewer | Assesses quality, security, correctness, and criteria compliance |
| Approver | Confirms the change meets integration conditions per authority |
| Code owner | Accountable for quality and scope of assigned source code or components |
| Tech lead / architect | Reviews architectural impact, design, and related dependencies |
| Security champion / AppSec | Assists with risk assessment, threat models, and deep security issues |
| QA / test engineer | Evaluates test strategy, coverage, and test results |
| DevOps / platform | Evaluates pipelines, deployment configs, infrastructure, and operability |
| Product / business owner | Clarifies goals, expected behavior, and business impact |
| Repository administrator | Configures permissions, branch protection, approval rules, and audit trails |

### Author

Authors must provide a concise summary, purpose, scope, risks considered, testing performed, and guidance directing reviewers to critical parts. Authors are responsible for fixing issues and updating tests after receiving feedback.

### Reviewer

Reviewers must possess expertise suited to the change type, review independently, and approve only when sufficient information is available. Reviewers must declare conflicts of interest or expertise limits if unable to evaluate thoroughly.

### Code owner

Code owners are accountable for standards and quality within their code areas. Sensitive areas may require mandatory code owner approval or security team participation.

### Approver

Approvers are responsible for integration decisions per policy. Approval does not imply the reviewer inspected every line or guarantees zero defects; decisions must rest on the scope and available evidence.

### Separation of duties

For critical changes, the author should not be the sole reviewer and merger. Permissions to bypass branch protection or alter review rules must be restricted, logged, and reviewed.

## 6. Readiness conditions for submitting a review

A pull request (PR) or merge request (MR) must contain enough information for reviewers to understand and verify it.

### Required contents

- Descriptive title reflecting the change.
- Description of the problem and objective.
- Links to tickets, requirements, or design decisions.
- Scope of affected files, components, and services.
- Summary of behavioral changes.
- Risk classification or sensitivity labels where applicable.
- Test results and reproduction steps.
- Impacts on data, access permissions, and integration interfaces.
- Configuration, migration, feature flag, or secret changes.
- Screenshots or sample outputs when helpful.
- Rollback or mitigation plan if the change carries risk.
- Point of contact to answer design questions.

### Change size

Small, well-scoped PRs are easier to review. Large changes should be broken into logical steps or preceded by a design document. Avoid splitting changes in ways that obscure dependencies or break context across parts.

### Separating refactors from behavioral changes

Where possible, separate pure refactors from logic changes so reviewers can spot where behavior shifts. If combining them is necessary, clearly distinguish which parts are refactoring and which alter behavior.

### Never submit secrets in a PR

Do not put passwords, tokens, private keys, real customer data, or sensitive information into descriptions, comments, screenshots, or test fixtures. If a secret is found committed, treat it as a secret exposure event: revoke/rotate it, assess scope, and preserve appropriate evidence.

## 7. Standard code review workflow

A workflow can follow these steps:

1. **Preparation:** Author completes the change, self-checks, and runs relevant tests.
2. **PR/MR creation:** Provide description, linked requirements, scope, and risk level.
3. **Automated checks:** CI runs build, tests, linting, code analysis, and mandatory checks.
4. **Reviewer assignment:** Select qualified and sufficiently independent reviewers.
5. **Context understanding:** Reviewers read requirements, design, data flows, and change scope.
6. **Diff inspection:** Examine logic, security, privacy, architecture, and operability.
7. **Recording findings:** Classify comments, state rationale, and request resolution.
8. **Author response:** Modify code, add tests, or explain with evidence.
9. **Re-review:** Reviewers verify fixes and related impacts.
10. **Approval:** Authorized roles confirm mandatory conditions are met.
11. **Integration:** System permits merge only when branch protection rules are satisfied.
12. **Evidence retention:** Preserve review history, check results, approvals, and commit links.

### Review flow

Change request → author prepares PR → automated checks → reviewer assignment → assessment and comments → fixes and re-check → approval → merge to protected branch → retain audit trail.

If a critical issue is discovered, the workflow must halt before approval. Do not merge first with a promise to fix later when security flaws or mandatory conditions remain unmet.

## 8. Code quality review criteria

Reviewers must assess correctness and maintainability of the change.

### Correctness

- Does logic satisfy requirements and handle edge cases properly?
- Are there conditional, loop, state, or asynchronous handling bugs?
- Are errors and timeouts handled properly?
- Could it cause race conditions, deadlocks, or data loss?
- Is behavior consistent with related components?

### Readability and maintainability

- Do variable, function, and module names reflect their responsibilities?
- Are functions overly long or holding too many responsibilities?
- Is logic duplicated or creating unnecessary dependencies?
- Do comments explain why and constraints rather than repeating code?
- Is configuration handled consistently?
- Does the change introduce unnecessary complexity?

### Architecture and design

- Does it respect module boundaries and layering principles?
- Does it introduce circular dependencies or overly tight coupling?
- Does it alter API, schema, or interface compatibility?
- Does it impact scalability and performance?
- Does it alter trust boundaries or data flows?

### Error handling and resilience

- Are errors handled safely and consistently?
- Are there unbounded retries or retries causing duplicate side effects?
- Are appropriate timeouts and circuit breakers in place?
- Are rollbacks or partial states handled?
- Does it avoid exposing sensitive data in error messages?

### Testing

- Do tests reflect requirements and edge cases?
- Are error cases, denied permissions, and invalid inputs tested?
- Are tests stable, independent, and repeatable?
- Are regression tests present for existing behavior?
- Are there tests for migrations, rollbacks, and compatibility?

## 9. Security review criteria

Reviewers must examine how the change interacts with data, users, systems, and trust boundaries.

### Authentication and session management

- Are user or service identities properly verified?
- Are expired tokens, invalid signatures, or untrusted issuers rejected?
- Are audience, scope, issuer, and expiration validated where appropriate?
- Are sessions created, renewed, and terminated securely?
- Are tokens or credentials inadvertently written to logs?

### Authorization

- Are permission checks enforced on the trusted server side rather than only in the UI?
- Are permissions checked per object and action?
- Is there any risk of IDOR/BOLA or cross-tenant access?
- Are default permissions inadvertently broadened?
- Do service accounts hold excessive permissions beyond need?
- Are administrative permissions and sensitive actions controlled?

### Input validation and output handling

- Is input validated for type, length, range, and format?
- Is there risk of injection, command execution, or template injection?
- Is output contextually encoded to mitigate XSS?
- Are file paths and filenames validated to prevent path traversal?
- Are request size, count, and rate limits enforced?
- Is untrusted data from external systems handled safely?

### Data access and queries

- Are queries parameterized and permission-scoped?
- Are tenant, owner, and record boundaries verified?
- Does it avoid returning unnecessary sensitive fields?
- Are transactions and data integrity handled properly?
- Do migrations protect existing data and include recovery plans?

### Cryptography and secrets

- Are organization-approved libraries and algorithms used?
- Are custom cryptographic algorithms unnecessarily implemented?
- Are keys stored in an appropriate secrets management system?
- Are secrets, keys, passwords, or tokens hard-coded?
- Is secure randomness used for tokens or nonces?
- Are key lifecycle, rotation, and access permissions handled?

### Logging and monitoring

- Are critical security events logged?
- Do logs avoid containing passwords, tokens, personal data, or secrets?
- Is log data sanitized to prevent log injection?
- Are correlation IDs or details needed for investigation included?
- Can regular users alter or delete logs?

### Communications and APIs

- Are TLS and certificate verification configured properly?
- Do APIs enforce authentication, authorization, schema validation, and rate limiting?
- Are webhook origins and message integrity verified?
- Is replay or duplicate-request protection implemented where needed?
- Are returned data and error details restricted?

### Dependencies and software supply chain

- Do new libraries have clear provenance and approval?
- Do versions have known vulnerabilities or end-of-support status?
- Are licenses compatible?
- Are versions pinned and artifact integrity verified?
- Do dependency changes affect transitive dependency chains?
- Are SBOMs or component records updated when required by process?

### Configuration and infrastructure

- Do configurations unintentionally open public access or broad permissions?
- Are secrets baked into images, repositories, or state files?
- Are security groups, firewalls, storage policies, and IAM appropriately restricted?
- Do containers run with least-privilege permissions?
- Could pipelines be modified to skip checks or extract secrets?

### Privacy

- Does the change collect additional personal data?
- Do processing purpose, retention period, or recipients change?
- Does data leak through logs, telemetry, analytics, or test fixtures?
- Does it affect individual rights to access, correct, delete, or choose?
- Does the privacy impact assessment need updating?

## 10. Criteria by change type

General checklists must be supplemented by component context.

| Change type | Focus areas |
|---|---|
| Authentication / login | Brute-force protection, MFA, session management, tokens, credential resets, and error messages |
| Authorization | Server-side checks, object-level authorization, tenant isolation, and special privileges |
| API | Authentication, authorization, validation, rate limits, CORS, schemas, and error handling |
| Database / migration | Query permissions, transactions, data preservation, rollback, and data classification |
| Upload / download | File types, sizes, storage, filenames, content scanning, and download permissions |
| Cryptography | Algorithms, libraries, key management, nonces, rotation, and error handling |
| Logging / telemetry | Avoiding sensitive data, log protection, retention, and investigability |
| Infrastructure as Code | IAM, network exposure, encryption, public endpoints, secrets, and drift |
| CI/CD | Runner permissions, secrets, artifact integrity, approval gates, and branch protection |
| Container / Kubernetes | User privileges, image sources, capabilities, secrets, network policies, and runtime |
| Third-party integration | Signature verification, timeouts, retries, shared data, permissions, and error handling |
| AI/ML | Data sources, usage rights, data leakage, prompt logging, model artifacts, and output monitoring |

## 11. Classifying comments and findings

Not all comments carry equal severity. Clear classification tells the author which issues must be resolved before merging.

### Reference severity levels

| Level | Meaning | Handling |
|---|---|---|
| Blocker / Critical | Defect that could cause severe compromise, authorization bypass, data exposure, or loss of critical controls | Do not approve; fix and re-review |
| High | Security or correctness defect with significant real-world impact | Must be fixed before merge unless a valid, properly authorized exception exists |
| Medium | Issue that could create risk or bugs under certain conditions | Address before merge or log as an owned action item per policy |
| Low | Quality, readability, or maintainability improvement | Can be addressed in the current change or backlog |
| Informational | Question, suggestion, or note that does not block integration | Discuss and record where helpful |

### Distinguishing defects from personal preference

Feedback should tie back to requirements, standards, maintainability, or risk. Do not block a change solely because the reviewer prefers a different style if the current approach meets standards and creates no real issue.

### When a reviewer is uncertain

Reviewers may request additional tests, documentation, specialist input, or supplemental checks. If lacking expertise to conclude on cryptography, privacy, or critical architecture, escalate to a qualified specialist rather than approving on assumptions.

## 12. Responding to and resolving comments

Review is a technical exchange. Communication should be clear and respectful.

### Good feedback

Good feedback:

- Points out the exact location or behavior.
- Explains the reason and impact.
- Relates to criteria or risk.
- Proposes a fix direction or verification method where appropriate.
- Distinguishes mandatory requirements from suggestions.

### Author response

Authors must reply to each comment, update code, or explain the rationale. When fixing, update tests and describe related changes. Do not simply mark comments resolved without action or explanation.

### Reviewer re-verification

Reviewers inspect new commits, evaluate side effects, and confirm the issue is resolved. If fixes significantly alter scope, re-review related areas.

### Technical disagreements

If disagreements arise, both sides should reference requirements, evidence, standards, and risks. A tech lead, code owner, or security champion can mediate. Material disagreements should be logged alongside the decision and accountable party.

## 13. Conditions for approval and integration

A change may only merge when mandatory conditions are met.

### Minimum conditions

- Description and requirement links are present.
- Qualified, independent reviewers matching the risk level are assigned.
- Required number of approvals per repository rules is met.
- Code owner has approved if the code area requires it.
- Mandatory CI checks have passed.
- Zero unresolved Blocker/Critical findings remain.
- High findings are fixed or have properly authorized exceptions.
- Appropriate tests have run with traceable results.
- No secrets or sensitive data are introduced in the change.
- Related documentation, migrations, and configurations are updated.

### Branch protection

Repositories must configure branch protection or equivalent controls to:

- Require PRs/MRs instead of direct pushes to protected branches.
- Enforce minimum approval counts.
- Require code owner approval where applicable.
- Require CI status checks to succeed.
- Dismiss stale approvals when new commits are pushed if risk warrants it.
- Restrict bypass permissions.
- Log administrative actions.

### No self-approval

Authors must not count as independent reviewers for their own changes when policy requires independent approval. If tooling permits self-approval, configure blocks or approved compensating controls.

### Merge queues and continuous integration

For repositories with high concurrent changes, merge queues help validate integration state against the latest codebase. Organizations must ensure tests and reviews apply to the exact commit being merged, avoiding approving one version while integrating another.

## 14. Integrating with CI/CD and automated checks

Automation enforces consistent checks and reduces repetitive manual work.

### Automatable checks

- Build and unit tests.
- Linting and formatting.
- Static Application Security Testing (SAST).
- Software Composition Analysis (SCA).
- Secret scanning.
- Infrastructure as Code scanning.
- Container image scanning.
- License policy checks.
- Test coverage or quality gate checks.
- Policy-as-code checks.

### Principles for handling automated results

Results need thresholds, owners, and a false-positive handling workflow. Do not disable an entire check because of a few false alerts. Exceptions need rationale, scope, approver, and expiration date.

### Tools do not replace reviewers

SAST can flag dangerous code patterns but struggles to grasp full business intent. SCA can identify vulnerable dependencies but cannot determine on its own whether usage makes the vulnerability exploitable. Secret scanning flags secret-like strings that still need verification and handling. Reviewers must evaluate tool outputs in context.

### Protecting the pipeline

Pipelines and workflows are also code requiring review. Check runner permissions, action/plugin provenance, secret passing, release permissions, artifact protection, and whether untrusted PRs can access credentials.

## 15. Reviews for sensitive code and critical changes

Certain code areas require enhanced or specialist review.

### Sensitive areas

- Authentication, authorization, and identity management.
- Cryptography, key management, and signing.
- Personal data or sensitive data processing.
- Payments, transactions, and financial data.
- Public APIs and inter-system communications.
- Multi-tenant isolation.
- Cloud, network, firewall, and IAM administration.
- Release pipelines and artifact signing mechanisms.
- Logging, audit trails, and detection mechanisms.
- Incident handling and recovery functions.

### Code owner rules

Organizations can assign code owners to sensitive directories or components. Changes in these areas must have approval from the code owner or delegated specialist group.

### Deep review

Changes to cryptography, trust boundaries, admin privileges, or large-scale data handling require reviewing threat models, design, security testing, and operational impact. If risks exceed the development team's capability, consult AppSec or suitable specialists.

### Controlling wide-impact changes

Changes spanning multiple repositories or services must define rollout order, compatibility, rollback capability, and post-deployment verification. A design review may be required prior to reviewing individual PRs.

## 16. Exceptions and emergency reviews

Standard processes cannot always be completed in full, but exceptions must remain controlled.

### Cases eligible for exceptions

- Emergency production fixes to stop ongoing harm.
- Restoring critical services when full review is unfeasible within required timeframes.
- Limited, low-risk changes in isolated environments.
- Review tooling or CI outages requiring temporary procedures.

### Exception conditions

- Clear rationale and scope.
- Assessed risk.
- Authorized approver.
- Defined compensating controls.
- Retained change and test evidence.
- Time-bound retrospective review.
- Exception expiration date and owner.

### Retrospective review

Following emergency actions, review the change, check logs, tests, configurations, and impact. If issues are found, create remediation actions and evaluate whether rollback or incident notification is needed.

### Do not use exceptions to legitimize violations

Exceptions must not be used to bypass legal obligations, contractual commitments, or mandatory controls. If conditions do not permit an exception, halt the change or escalate to the appropriate authority.

## 17. Review evidence and records

Evidence proves the process was followed and aids investigation when defects or incidents occur.

### Records to retain

- PR/MR ID and repository.
- Commit hash and source/target branches.
- Related tickets, requirements, and design decisions.
- Author and reviewers.
- Review and approval timestamps.
- Comments, responses, and resolution status.
- CI, test, and security tool results.
- Code owner or specialist approvals.
- Exceptions, rationale, and approvers.
- Merge outcome and integrated version.

### Evidence quality

Evidence must establish source, timestamp, completeness, and traceability. A standalone screenshot may be insufficient if the commit, repository, or approver cannot be verified. Prefer data stored in access-controlled version control and CI systems.

### Retention and protection

Retention periods must match record policies, contractual requirements, and applicable obligations. Permissions to edit or delete review history must be restricted. Sensitive repositories require audit logs and integrity protection.

### Linking to incidents

When a vulnerability is found in released code, the organization should trace back to the PR, reviewers, check results, deployed version, and exception decisions. The aim is finding systemic root causes and improving controls, not merely blaming individuals.

## 18. Metrics for measuring effectiveness

Metrics help evaluate whether code reviews are performed properly, catching issues, and supporting development quality.

| Metric | Meaning | Note |
|---|---|---|
| Percentage of in-scope changes reviewed | Policy compliance rate | Must accurately define total change population |
| Percentage of PRs with independent reviewers | Role separation level | Do not merely count approvals |
| Review wait time | Development flow responsiveness | Do not incentivize rushed approvals |
| Time from comment to resolution | Issue resolution speed | Segment by severity |
| Security findings by severity | Signal of detected issues | Higher counts may reflect better detection |
| Recurring finding rate | Improvement effectiveness | Requires standardized taxonomy |
| Post-review escaped defect rate | Pre-integration detection ability | Must link to incidents/defects |
| CI/security gate pass rate | Automated check status | Track false positives and bypasses |
| Exception and overdue exception counts | Reliance on exception paths | Track rationale and owners |
| Percentage of sensitive reviews with specialists | Enhanced review coverage | Must define sensitive areas |

Do not use comment count or review duration as sole metrics. Fast reviews that miss defects are not effective; high counts of formatting comments do not mean high security quality. Combine process metrics with defect, incident, and team feedback data.

## 19. Example: reviewing an API authorization change

A development team adds an endpoint allowing managers to download transaction reports. The endpoint accepts a `report ID` and returns corresponding data. Reports may contain customer information and financial data.

### Context and risk

The change involves sensitive data and an API. Key risks are that users might alter the `report ID` to download someone else's report, or authorization is checked only in the UI without server-side enforcement.

### Author preparation

The author links requirements, describes scope, identifies authorized roles, and provides tests for allowed, denied, and cross-tenant access cases.

### Reviewer checks

- Endpoint authenticates identity and validates appropriate scopes.
- Server verifies user permission for the specific `report ID`.
- Data is scoped by tenant and business role.
- IDs are not treated as secrets or authorization mechanisms.
- Errors do not reveal the existence of another person's report.
- Logs record sensitive access without capturing full data payloads.
- Tests cover valid access, invalid access, and ID tampering.

### Findings and resolution

If the reviewer discovers the endpoint only checks that a user is logged in without checking object-level ownership, this is a severe security finding. The PR must not be approved until the author adds server-side authorization checks and regression tests.

### Evidence

Records include the PR, requirement links, review comments, fix commits, test results, approvals, and CI status.

## 20. Example: reviewing a release pipeline change

A team modifies a CI/CD workflow to automatically deploy containers to the production environment. This change can impact release permissions and system secrets.

Reviewers must check:

- Does the workflow trigger only from allowed branches and events?
- Can untrusted pull requests access production secrets?
- Does the runner have permissions beyond what is needed?
- Are artifacts identified by digest or appropriate integrity mechanisms?
- Are deployment approvals and separation of duties enforced?
- Are secrets printed to logs or passed via insecure parameters?
- Are action sources and dependency versions controlled?
- Are deployed versions and rollback capabilities recorded?

If a workflow lets forked PRs access deployment credentials, block integration and fix pipeline permissions before approval. Reviews must inspect both workflow definitions and actual runner privileges.

## 21. Managing conflicts of interest and review quality

Reviews need sufficient independence to catch issues. Workplace relationships or schedule pressure can degrade judgment quality.

### Conflicts of interest

Reviewers must disclose if they are the author, a directly involved requirement approver, or have an interest compromising objectivity. The organization may assign another reviewer or add independent checks.

### Group reviews

For complex changes, split roles: one person reviews business logic, one reviews security, and one reviews architecture or operations. Designate someone to consolidate conclusions and ensure no responsibility falls through the cracks.

### Avoiding rubber-stamp reviews

Do not rely solely on approval counts. Reviewers need time, information, and competence. Oversized PRs, missing descriptions, or repeated urgent review requests indicate review quality may be eroding.

### Learning from defects

When defects escape to production, examine why review missed them: missing criteria, missing tests, insufficient reviewer expertise, time pressure, oversized changes, or silent tools. Feed findings into updated checklists and training.

## 22. Managing repository policies and standards

Organization-level policies must translate into concrete rules at the repository and team level.

### Repository configuration items

- Owners and maintaining teams.
- Risk level and sensitive code areas.
- Protected branches.
- Minimum required approvals.
- Mandatory code owners.
- Mandatory CI checks.
- Stale approval dismissal rules on new commits.
- Merge and bypass permissions.
- Commit or artifact signing requirements where applicable.
- Record retention and audit logging.

### PR templates

Templates can prompt authors to document:

- Problem and objective.
- Key changes.
- Linked requirements.
- Risk classification.
- Affected data and permissions.
- Tests executed.
- Security checks performed.
- Migrations, configurations, and rollback.
- Areas needing reviewer focus.

### Contextual checklists

Repositories can maintain tailored checklists for APIs, data, infrastructure, authentication, or pipelines. Keep checklists concise, current, and linked to internal standards; avoid bloated lists that cause reviewers to check boxes mechanically.

### Managing policy changes

Policies need an owner, version, effective date, approver, and review schedule. When criteria or tools change, notify and train development teams.

## 23. Reviewer training and competence

Review competence must match system types and risks.

### Baseline competencies

- Proficiency in project languages and frameworks.
- Understanding of architecture and development workflows.
- Ability to check logic, tests, and error handling.
- Familiarity with common security flaws.
- Proficiency with version control and review tools.
- Delivering clear, respectful feedback.

### Specialized competencies

Reviewers for sensitive areas may need expertise in authentication, authorization, cryptography, data protection, cloud security, secure coding, threat modeling, or supply chain security.

### Training and qualification

Organizations can use courses, workshops, sample reviews, tabletop drills, and mentoring. Designating code owners or security reviewers should be based on demonstrated skill and experience, not title alone.

### Knowledge sharing

Systemic findings should become guidelines, secure coding patterns, sample tests, or automated rules. Do not leave valuable insights trapped in a single PR comment for other teams to repeat.

## 24. Periodic review and improvement

Policies must be reviewed when systems, threats, or development practices change.

### Review triggers

- Architectural or technology changes.
- Adding new languages, frameworks, or platforms.
- Severe vulnerabilities or defects escaping review.
- Changes in legal, contractual, or standard requirements.
- Shifts in operating models, teams, or suppliers.
- Changes in CI/CD or review tooling.
- Rising rates of exceptions, bypasses, or recurring findings.

### Effectiveness evaluation

Sample PRs, verify branch protection compliance, inspect comment quality, finding resolution, evidence, and post-deployment outcomes. Also examine changes merged via emergency paths or bypasses.

### Improvement actions

Actions may include updating checklists, adding tests, adjusting repository permissions, training reviewers, tuning approval counts, or enhancing automation. Each action needs an owner and a way to verify effectiveness.

## 25. Common mistakes

**Treating one approval as sufficient proof.** An approval means little if the reviewer lacked competence, time, or context.

**Reviewing solely by lines changed.** A single-line fix to permissions or authentication can pose greater risk than hundreds of documentation lines.

**Providing no context.** Reviewers struggle to assess changes without requirements, designs, data flows, and testing details.

**Allowing authors to self-approve critical changes.** This undermines independence and defect detection.

**Checking only style.** Formatting and naming help, but do not replace checking logic, permissions, data, and trust boundaries.

**Relying wholly on automated tools.** Tools miss logic flaws and produce false positives; humans must review results in context.

**Merging with unresolved severe findings.** This shifts untreated risk into integration or production environments.

**Skipping re-review after fixes.** Prior approvals may no longer apply to new commits.

**Allowing uncontrolled bypasses.** Overly broad review-bypass permissions nullify the policy.

**Mismanaging secrets in reviews.** Secrets can leak in diffs, comments, tests, or logs.

**Failing to retain evidence.** Organizations struggle to trace decisions and investigate defects.

**Evaluating reviewers by speed.** Time pressure encourages superficial reviews.

## 26. Code review checklist

Reviewers can use this checklist and tailor it by change type:

1. Do I understand the change's purpose and requirements?
2. Are scope and risk level defined?
3. Is the logic correct and are edge cases handled?
4. Does the change fit architecture and conventions?
5. Are authentication and authorization enforced on the trusted side?
6. Are inputs, outputs, and queries handled safely?
7. Are any secrets, tokens, or sensitive data present in diffs/tests/logs?
8. Do cryptography and key management follow standards?
9. Do APIs, integrations, and dependencies introduce new risks?
10. Are logs and error messages safe and useful?
11. Does the change affect privacy or data retention periods?
12. Do tests cover valid, error, and denied-access cases?
13. Have migrations, rollback, and operability been considered?
14. Have CI and security tool checks passed?
15. Are findings resolved or covered by valid exceptions?
16. Are reviewers and approvers independent and qualified?
17. Are evidence and commit links traceable?

## Self-check

**Scenario:** A PR modifies an endpoint that updates customer profiles. The author adds a `role` field to the request and uses its value to decide which profiles the caller may edit. The PR already has one approval and existing unit tests pass, yet cross-user access tests are missing. In the same PR, the author also modifies the pipeline to skip a security scan step when the branch has a `hotfix` prefix.

Identify:

- Which security and governance risks need review?
- Why are existing unit tests and one approval insufficient?
- Which tests or evidence should the reviewer request?
- Does the pipeline change require a separate specialist reviewer?
- When may the PR be merged, and what conditions apply to an emergency exception?

**Suggested answer:** A client-supplied `role` field cannot be trusted for authorization; the server must determine identity and permissions from trusted sources and check permissions per profile and tenant. Tests are needed for valid access, invalid access, cross-user/tenant access, and forged role modification. Existing unit tests do not prove access control works if they omit those scenarios. A single approval is sufficient only when policy requirements, reviewer independence, and appropriate competence are met. The pipeline change could disable a security control layer and requires review by a code owner or CI/CD owner, checking bypass rights, logs, applicable branches, and how scans are restored. The PR must not merge while authorization flaws or unassessed security-scan bypasses remain. If this is an urgent hotfix, it requires authorized approval, minimal scope, compensating controls, evidence, and a retrospective review within a clear deadline.

## Conclusion

A code review policy embeds quality and security controls into every source code change. The policy must define scope, risk classification, independent roles, review workflows, technical and security criteria, finding resolution, integration conditions, and evidence. Reviews must align with requirements and context, be backed by testing and automation, and maintain clear exception mechanisms for emergencies. Organizations should track review quality, analyze escaped defects, and update guidance so controls keep pace with systems and threats. When reviews are conducted responsibly and traceably, they become a practical control within Secure SDLC governance.
