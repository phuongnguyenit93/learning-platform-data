# What Is a Security Requirement

## 1. From the Wish for a “Secure System” to a Concrete Requirement

A development team may agree that “the application must be secure,” yet each person interprets that sentence differently. Developers think of encryption, operators think of monitoring, and business owners think of preventing customers from seeing one another’s data. Without clarification, the team can implement many protective measures and still miss critical risks.

**A security requirement is a statement of a condition or behavior that a system, component, or process must satisfy to protect assets against identified risks.** A requirement usable in software development needs a clear scope and evidence to determine whether it has been met.

For example, “customer data must be safe” is only a wish. A more concrete requirement is:

> For every request to read a profile via the API, the system must verify the authenticated identity and the principal’s read permission for the exact requested profile. When permission is absent, the system must deny the request and must not return profile contents.

The second statement specifies the object to be protected, the enforcement point, the expected behavior, and what must happen when access conditions are not satisfied. The development team can design the mechanism to implement it; testers can create accounts, profiles, and denial scenarios to collect evidence.

This lesson belongs to the security requirements foundations section: translating information security objectives and threat modeling results into concrete, measurable, and verifiable commitments, then linking them to design and testing across the development lifecycle.

## 2. What Does a Security Requirement Protect?

A security requirement must be tied to the **asset to be protected**. An asset can be data, a business function, an account, a secret key, transaction evidence, or the ability to deliver a service. “Having a security mechanism” is not the destination; the destination is protecting the asset at the level the organization has accepted.

Three common properties are:

| Property | Meaning in a system | Example requirement |
| --- | --- | --- |
| Confidentiality | Information is disclosed only to authorized principals | Users must not read another person’s profile without explicitly granted permission. |
| Integrity | Data and behavior are modified only according to valid permissions and rules | Only users with grading permission may modify grades; the system must retain a trail of the modification. |
| Availability | Services and data can be used according to defined needs | Course registration data must be restored within the recovery time approved by the business. |

Depending on the asset and context, authenticity, accountability, privacy, or recoverability may also be needed. They are related, but they do not automatically substitute for one another. A backup helps restore data, yet does not guarantee that someone accessing the backup has permission to read that data. An account that logged in properly is also not necessarily authorized to modify every resource.

**A requirement’s scope is not limited to the main UI or API.** Data can pass through background jobs, caches, export files, logs, backups, and integrated services. If protected assets appear in these places, the team must define how far the requirement applies rather than assuming an API control covers everything.

## 3. Distinguishing Objectives, Risks, Requirements, Design, and Testing

The following concepts often appear in the same discussion, yet answer different questions.

| Concept | Primary question | Example with a gradebook |
| --- | --- | --- |
| Security objective | What do we want to protect? | Protect the confidentiality of individual grades. |
| Threat | What behavior or event could cause harm? | A student alters the profile ID in the URL to read a classmate’s grades. |
| Risk | What scenario can occur, with what impact and likelihood? | An API lacking per-profile authorization checks leads to exposure of many students’ gradebooks. |
| Security requirement | What must the system guarantee? | Every gradebook read must verify the principal’s permission for the exact requested student. |
| Design or control | How do we fulfill the requirement? | Use a server-side authorization layer, obtaining the principal from the authenticated login session. |
| Acceptance criteria and testing | Based on what do we conclude the requirement is met? | Account A calls the API with student B’s ID; the system denies it and returns none of B’s data. |

A **vulnerability** is a weakness that can be exploited—for example, a gradebook export branch that bypasses permission checks. It differs from a requirement: a requirement describes the target state to achieve, whereas a vulnerability describes a weakness in the actual state.

A **policy** sets an organization-wide rule, such as “access to student data must be based on job need.” This policy must be decomposed into requirements for each flow and data type. Writing “comply with internal policy” may identify the source of a constraint, but is not enough for implementers to know exactly what to do.

A **user story** describing a user need can also include security requirements in its acceptance criteria. For example, “As a student, I want to view my grades” needs additional conditions specifying who may view them, when access is denied, and what data is returned. Not every security requirement needs to become a separate user story.

## 4. Characteristics of a Usable Security Requirement

### 4.1. Has Subject, Scope, and Applicability Conditions

“Check access permissions” lacks information about where to check and against what. A better statement must specify the principal, action, resource, and relevant context.

For example:

> When a student requests to download a submission file, the system must verify the student’s download permission for that submission before providing the content or a usable download link.

The condition “before providing the content or a usable download link” avoids a misinterpretation where the API checks permission yet issues a public link that allows bypassing the check afterward.

### 4.2. Verifiable with Evidence

“Measurable” does not mean every requirement must contain a number. The condition “an unauthorized account must not receive profile contents” has a pass or fail outcome. By contrast, “the system must have high security” does not indicate what evidence is sufficient.

Some requirements need quantitative thresholds, such as session expiration time, recovery time, or maximum data loss. These thresholds must be grounded in business needs, risk analysis, architecture, and operational constraints. A number should not be copied from an example and treated as a universal standard.

Verification methods may include behavioral testing, configuration checks, design reviews, or operational drills. A single test does not prove the entire system is secure; it provides evidence for the conditions defined within the test scope.

### 4.3. Clear About Handling Unmet Conditions

A requirement must specify both success behavior and behavior when permission is absent, trusted information is missing, or permission cannot be determined.

For example:

> If profile access permission cannot be determined, the system must deny the request and must not send profile data to the caller.

For sensitive functions, one cannot merely specify “log on success” while ignoring what happens when logging fails. The team must explicitly decide whether the transaction may proceed, where evidence is stored, and how operators are notified. The specific decision depends on business consequences; there is no single handling rule suitable for every event.

### 4.4. Focused Enough to Test and Change

A sentence like “the system must authenticate, authorize, encrypt, log, and back up securely” packs too many commitments together. When a failure occurs, it is hard to tell which part fell short and who is responsible.

It is better to split it into requirements with separate IDs. Requirements can reference a shared rule to avoid contradiction, while each requirement still maintains a clear enough purpose and verification evidence.

### 4.5. Feasible and Traceable

A requirement must be achievable in the chosen context, agreed upon by stakeholders, and linked back to why it exists. An infeasible requirement must be renegotiated along with the residual risk rather than silently ignored during implementation.

Traceability helps answer two directions: “Which requirement addresses this risk?” and “Which asset, risk, or constraint does this requirement exist for?” Without being able to answer both, teams easily miss risks or keep maintaining controls that no longer fit.

## 5. Structure for Describing a Requirement

You can start with a sentence template:

> Within **[scope/condition]**, **[the system or component]** must **[observable behavior]** for **[asset/principal]**, with **[limit or outcome]**.

Then add management and verification information. Not all information needs to fit into a single sentence.

| Element | Content to clarify |
| --- | --- |
| Requirement ID | Stable identifier for referencing in design, tasks, and tests. |
| Statement | What behavior the system must perform or prevent. |
| Scope | Flows, resources, interfaces, and applicability conditions. |
| Source and rationale | Asset, risk, objective, or constraint that led to the requirement. |
| Acceptance criteria | Observable outcomes used to decide pass or fail. |
| Verification method | Testing, configuration inspection, design review, or drill. |
| Links and ownership | Design component, responsible owner, and where evidence is stored. |

Example of a requirement record:

```text
ID: SR-GRADE-READ-01
Title: Restrict student gradebook read access

Statement:
When a principal with the student role reads a gradebook through the student-facing API,
the system must allow reading only the gradebook associated with that principal’s own
student profile. The system must deny requests to read another student’s gradebook
and must not return gradebook contents in the denied response.

Scope:
The JSON gradebook read API and the gradebook file export API for students.
Instructor and administrator access is specified by separate requirements.

Rationale:
Prevent students from swapping object IDs to read another person’s grades.

Acceptance criteria:
- Student A can read A’s gradebook while the account is in a valid state.
- Student A does not receive B’s gradebook when swapping the object ID.
- The above rules apply to both the JSON response and the file export flow.

Verification:
Integration tests across each API in scope, using two students with separate data
and covering both allowed and denied cases.
```

The statement above does not yet decide which Java class or library will be used. However, it establishes a clear design obligation: checks must occur at the server-side trust boundary and cover the stated access paths. Merely hiding a button in the UI does not satisfy this requirement.

## 6. Turning Objectives and Threat Models into Requirements

A practical workflow can start with the following six steps.

1. **Identify assets and business actions.** Who creates, reads, modifies, or deletes data? Which system holds the data? What are the consequences if the asset is exposed, corrupted, or unavailable?
2. **Clarify principals and trust boundaries.** Which data comes from the browser or outside? Which component actually verifies identity and permissions? Which flows cross into another service?
3. **Describe threat scenarios.** Write concrete behaviors—such as a student changing a submission ID, someone with a stolen token continuing to use it after revocation, or an employee exporting excessive data.
4. **Assess and prioritize risks.** Examine impact and likelihood in the actual context. Do not select requirements merely because they are easy to implement or familiar.
5. **Specify mandatory behavior.** For risks chosen for mitigation, write requirements with scope, conditions, and observable outcomes. One scenario may require multiple coordinated requirements.
6. **Link design and evidence.** Identify the responsible component, verification method, and pass conditions. Record assumptions, dependencies, and residual risks.

The chain of links can be represented as follows:

```text
Assets + protection objectives
              |
              v
Threat scenarios + risk assessment
              |
              v
Security requirements
              |
              v
Design + implementation + configuration
              |
              v
Acceptance criteria + verification evidence
```

This is not a strictly one-way chain. When testing uncovers a file download path that was not modeled, the team must update the threat scope and requirements. When architecture moves from local file storage to external storage, permission enforcement points and download link lifecycles must be reviewed.

Not every risk must be resolved with a new technical requirement. An organization may avoid a feature, change a process, transfer part of the responsibility under an agreement, or accept residual risk via an accountable decision. Whichever path is chosen, the decision must be documented; overlooking a risk and accepting a risk are two different things.

## 7. End-to-End Example: Learning Platform

Suppose a platform provides login, gradebook viewing, assignment submission, and class management. The three user groups are students, instructors, and administrators. Notable data includes account information, submissions, gradebooks, and change trails.

The table below illustrates how to move from risk to requirement. These requirements are examples within the described scope, not an exhaustive checklist sufficient to protect every learning platform.

| Risk or protection need | Illustrative requirement | Appropriate evidence |
| --- | --- | --- |
| Unauthenticated actor calls API to read private data | Every API that reads private profiles and gradebooks must require a valid authentication context; requests not meeting this condition must be denied before returning data. | Tests with missing credentials, expired credentials, and valid credentials. |
| Student swaps profile ID to read another person’s grades | Student-facing APIs must verify read permission on the exact requested profile on every access. | Two independent accounts; tests swapping object IDs across both JSON and file export flows. |
| Employee with revoked permission continues modifying grades | After a permission revocation completes, the system must enforce the updated permissions on every grade modification request initiated after that point. | Revoke permission while a session still exists, then send new modification requests through each access path in scope. |
| Login credentials exposed via application logs | Events written to application logs must strip passwords and raw access tokens before sending to log storage. | Use tagged test data; inspect logs for both success and error branches across defined flows. |
| Unable to determine who modified a grade | Every successful grade modification must produce an audit record linked to the actor, target object, timestamp, action, and transaction correlation ID. | Modify a grade then reconcile the audit record; check access permissions and protection against unauthorized tampering. |
| Incident causes loss of course registration data | Course registration data must have recoverable backups meeting the business-approved RPO and RTO for the chosen incident scenario. | Recovery drill, data verification, and measured recovery time against the scenario. |

### 7.1. Authentication and Authorization Are Two Different Obligations

**Authentication** answers “who is this principal, or which credentials has it proven control over?”. **Authorization** answers “is that principal allowed to perform this action on this resource?”.

Testing “login succeeded” is not enough to conclude that an authorization requirement is met. A validly logged-in student must still be denied when requesting to modify a gradebook. Therefore, a requirement should clearly state both valid identity and the permission needed for the specific action and object.

In practice, sessions and tokens also have lifecycles: creation, use, expiration, logout, and revocation. If a risk involves a session remaining usable after permissions are revoked, the specification must clarify when revocation takes effect. In-flight requests started before revocation also need a dedicated decision when they can affect the business process.

### 7.2. Data Protection Requirements Must Follow Data Flows

The phrase “encrypt data” does not specify which data, where, or against whom protection is needed. One must distinguish data in transit, data at rest, backups, and exported data.

For example, for a gradebook download flow over the network, the team may require that data be transmitted only over a channel with encryption and endpoint authentication appropriate to the architecture. If TLS terminates at an intermediary component, subsequent hops must be clarified. For backups, beyond encryption, one must define who has permission to read them and who has permission to use decryption keys.

In this foundations lesson, the key point is how to set scope and protection outcomes. Specific algorithms, configurations, and key management methods must be selected and verified in the corresponding design; naming an algorithm alone is not enough to form a complete requirement.

### 7.3. Logging and Audit Also Have Their Own Security Requirements

Diagnostic logs and audit trails for tracing actions can have different needs. A system with abundant logs does not necessarily have the evidence needed to investigate a grade change.

Requirements must specify which event types to record, which fields to include, which data to exclude, who may read logs, who may administer them, retention periods, and how write failures are handled. When events must be correlated across multiple services, correlation IDs need consistent usage rules. Event timestamps also need clear enough semantics for reconciliation.

One should not log entire HTTP request bodies just for “full traceability,” because doing so can put passwords, tokens, or personal data into logs. Conversely, banning all contextual information can destroy investigative capability. Requirements must balance both goals by specifying an appropriate dataset.

### 7.4. Recovery Requires Thresholds and Drills

Two commonly used concepts are:

- **RPO — Recovery Point Objective:** the target limiting how much data may be lost, measured by the time between the recoverable data point and the incident time.
- **RTO — Recovery Time Objective:** the target limiting service recovery time between agreed start and end milestones.

Hypothetical example: the business accepts a maximum RPO of 15 minutes and a maximum RTO of 2 hours for course registration data in a primary database loss scenario. In that case, the requirement must specify the scenario, dataset, measurement milestones, and post-recovery data criteria. These two numbers serve only as examples; they are not universal recommendations.

Having a backup file or a successful backup schedule does not prove the requirement is met. Evidence must come from the ability to restore usable data under specified conditions. If decryption keys or backup access permissions are also lost in the same incident, the recovery plan must account for those dependencies as well.

## 8. Acceptance Criteria: Clarifying What Passing Looks Like

Acceptance criteria concretize a requirement into observable conditions. A requirement may need multiple criteria, covering allowed cases, denied cases, and meaningful boundaries.

For requirement `SR-GRADE-READ-01`, it can be written in Given–When–Then form:

```gherkin
Feature: Restrict student gradebook read access

  Scenario: Student reads their own gradebook
    Given student A has a valid session and has gradebook A
    When A calls the student-facing API to read gradebook A
    Then the system returns gradebook A within the allowed data scope

  Scenario: Student swaps ID to read another person’s gradebook
    Given student A has a valid session
    And gradebook B belongs to another student
    When A calls the student-facing API to read gradebook B
    Then the system denies the request
    And the response does not contain gradebook B contents

  Scenario: Student exports another person’s gradebook to a file
    Given student A has a valid session
    And gradebook B belongs to another student
    When A requests to export gradebook B via the student-facing API
    Then the system denies the request
    And does not provide a file or usable download link for gradebook B
```

This is a behavioral test description, not yet a runnable test suite. During implementation, the team still needs test data, API invocation details, expected protocol outputs, and ways to observe related outputs.

Do not turn acceptance criteria into a mirror of a single implementation. “The `checkPermission` function was called” proves an implementation detail, yet does not prove unauthorized users do not receive data. Internal checks can still be useful, but evidence must target the required protection property.

## 9. Are Security Requirements Only Non-Functional Requirements?

Security requirements are often grouped under quality requirements or non-functional requirements, yet that classification does not cover every case.

- “An administrator can revoke the session of a compromised account” describes a functional capability.
- “Every profile read request must check object-level permissions” is a constraint applying across multiple functions.
- “Passwords must not appear in application logs” is a data-handling constraint.
- “Recover within the agreed RTO” relates to operational quality and resilience.

There is no need to debate classification labels before writing the requirement. What matters more is defining the system’s obligation, scope, and compliance evidence. The “non-functional” label must not be used as an excuse to defer security until the end of the project.

Nor is it true that requirements should only state “what to achieve” and strictly avoid “how to do it.” There are cases where a contract or integration platform mandates a specific protocol, mechanism, or storage region. In such cases, state clearly that this is a mandatory design constraint and note its source, rather than presenting it as an arbitrary preference.

## 10. Linking Requirements to Architecture and the Development Lifecycle

Security requirements must appear before key design decisions are locked in, then continue to be maintained as the system evolves.

| Phase | Role of security requirements |
| --- | --- |
| Discovery and analysis | Clarify assets, impacts, principals, and conditions to protect. |
| Design | Define trust boundaries, enforcement components, and how requirements are met. |
| Implementation | Translate requirements into code, configuration, error handling, and specific procedures. |
| Testing | Produce evidence for each acceptance criterion and access path in scope. |
| Release and operations | Verify actual configuration, monitor control effectiveness, and run required drills. |
| Change and incident response | Update requirements when assets, architecture, threats, or assumptions change. |

Example of a minimal traceability matrix:

| Risk | Requirement | Design enforcement location | Evidence |
| --- | --- | --- | --- |
| R-01: Reading grades by swapping student ID | SR-GRADE-READ-01 | Server-side permission check on gradebook read and export APIs | Cross-account access test results across both flows |
| R-02: Modifying grades after permission revocation | SR-GRADE-WRITE-02 | Mechanism applying permission changes before accepting new modification requests | Permission revocation test results while a session remains active |
| R-03: Loss of course registration data | SR-RECOVERY-01 | Backup flow, permission management, and recovery procedure | Drill report, measured timings, and data reconciliation results |

One requirement may be implemented by multiple components; one component may also serve multiple requirements. A matrix helps uncover gaps without assigned owners, yet filling every cell in a table does not by itself prove requirements are implemented properly.

When changes are needed, one must distinguish **updating a requirement** from **reporting an implementation bug**. If a requirement forbids cross-access yet the API still returns data, that is an implementation bug. If a new type of gradebook sharing is approved by the business, the team must update the permission model and related requirements, then add corresponding evidence.

## 11. Phrasings That Commonly Cause Misunderstanding

| Unclear phrasing | Problem | Direction for clarification |
| --- | --- | --- |
| “The application must be secure.” | Lacks asset, scope, or test outcomes. | State the behavior to protect on a specific resource and condition. |
| “Use JWT to ensure safety.” | Choosing a token format does not define authentication or authorization obligations. | Specify how identity context is accepted, expired, revoked, and used; then evaluate a suitable token design. |
| “Only admin may operate.” | Unclear which operations and admin within which scope. | Specify permission, action, resource type, and limiting conditions. |
| “Encrypt all data.” | Unclear which data and states need protection, and who may decrypt. | Identify the data, transit flow or storage location, key usage permissions, and verification method. |
| “Log everything.” | Can expose secrets while still missing events of investigative value. | Specify events, data fields, excluded data, read permissions, and retention rules. |
| “Back up daily.” | Describes only an activity, not proof of required recovery capability. | Tie the backup schedule to RPO, RTO, datasets, and recovery drills. |
| “Zero vulnerabilities.” | Scope or sufficient evidence for absolute proof cannot be defined. | Write concrete risk-based requirements, define assessment methods, and manage residual findings. |

Short statements like these may appear in initial notes. Problems arise when teams treat them as requirements ready for implementation and sign-off without clarifying what is missing.

## 12. Self-Check for Requirement Readiness

Before moving a requirement into development work, the author can answer the following questions:

1. Which asset or property is being protected?
2. Which risk, objective, or constraint is the reason for the requirement?
3. Are the principal, action, resource, and applicability conditions clear enough?
4. Do implementers know what the system must do when security conditions are not satisfied?
5. Can pass or fail evidence be provided without relying on “looks secure”?
6. Are quantitative thresholds grounded and agreed upon by stakeholders?
7. Have the access paths and responsible components in scope been identified?
8. When architecture or business permissions change, is it clear which requirements and evidence must be revisited?

If any answer is missing, add it to the statement, scope, or acceptance criteria accordingly. The goal is to make the same commitment understood consistently across business, development, testing, and operations.

## 13. Key Takeaways

A security requirement turns a desire for protection into an implementable and verifiable obligation. It connects a specific asset and risk to the behavior a system must guarantee, while defining the conditions for evaluating results.

A good requirement states its scope clearly, has acceptance criteria, and traces back to why it exists. Design chooses how to meet it; testing and other verification methods provide evidence; operations maintains effectiveness in the live environment.

When starting to write, you can use the question: **“Under what situation must the system guarantee what for which asset, and based on what evidence do we know it passed?”** Answering that question fully is the first step toward turning security into a manageable part of the development lifecycle.
