# Practicing Security Responsibly and Respecting Authorized Scope

A student notices that a learning management site has a path resembling an admin panel. Does public Internet reachability mean the student is allowed to test logins, probe other URLs, or inspect user data? **No.** Technical ability to send requests to a system does not equal permission to test that system.

Computer security is both a technical discipline and a professional responsibility. Practitioners must understand how data is represented and stored, how logic conditions are evaluated, where algorithms can fail, what privileges operating systems enforce, which parties networks route requests between, and how databases execute queries. Yet technical skill alone is insufficient: one must know **what one is permitted to do, for what purpose, with which data, during which window, and when to stop**.

This lesson focuses on defensive principles, safe testing workflows, and responsible handling of security findings. Practical examples use synthetic data inside learner-controlled environments.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why security, privacy, operational safety, and user trust are integral to professional responsibility.
2. Distinguish authentication, authorization, system ownership, and **permission to perform security testing**.
3. Determine authorized scope from written mandates or approval workflows: assets, accounts, methods, timing, load limits, data, third parties, and reporting channels.
4. Apply trust-boundary thinking to identify risks across software, operating systems, networks, and databases.
5. Conduct defensive checks using synthetic data inside authorized test environments; stop promptly upon encountering out-of-scope systems or data.
6. Describe how to document, report, remediate, and verify security issues while minimizing additional harm.

## 2. Why Is Security Tied to Professional Responsibility?

Computer systems routinely serve people who cannot directly inspect how the software operates. Learners submit personal details to education platforms; patients trust records reach only authorized staff; businesses rely on databases to manage orders. A single security flaw can expose information, alter outputs, disrupt services, and cause cascading harm across many stakeholders.

The three classic goals of information security are **CIA**:

| Goal | Meaning | Learning Platform Example |
|---|---|---|
| **Confidentiality** | Unauthorized individuals or processes cannot access protected information | Student A cannot view Student B's private grades |
| **Integrity** | Data and operations cannot be altered without authorization or unintentionally | Assessment scores cannot be forged via tampered requests |
| **Availability** | The service remains operable when users need it | Students can submit work during peak hours and receive support during outages |

These three goals complement but do not replace one another. Encryption protects confidentiality, yet does not stop an authenticated account from abusing privileges to alter grades. Backups support recovery after incidents, yet do not protect backup contents from unauthorized access.

Beyond CIA, practitioners must also consider:

- **Privacy:** collecting, using, sharing, and storing personal data strictly for valid purposes with appropriate safeguards.
- **Safety:** limiting risks to health, livelihoods, and rights when systems support essential services.
- **Accountability:** clear owners, decision audit trails, and remediation paths when errors occur.
- **Accessibility:** safeguards must not inadvertently lock out legitimate users, such as people using assistive tools or weak networks.

Sound technical controls must be evaluated in their **impact context**. For instance, rate limiting curbs abuse, yet overly aggressive limits might block students sharing a single school network from submitting assignments.

## 3. Easily Confused Concepts: Access Rights, Testing Rights, and Scope

### 3.1. Authentication Is Not Authorization

- **Authentication:** the system verifies who the requesting user or service is via accounts, sessions, or appropriate credentials.
- **Authorization:** once identity is known, the system decides whether that subject may perform a **specific action on a specific resource**.
- **Access control:** mechanisms enforcing authorization decisions, such as role policies, object permissions, and server-side checks.
- **Authorization for security testing:** the owner or valid authority grants permission for testing activities under explicit scope and conditions.

Successfully logging into a website grants only the features assigned to that account. It **does not grant permission** to probe other accounts, exploit flaws, read others' data, inspect backend hosts behind the service, or scan a provider's infrastructure.

**Being able to observe a system** also differs from **having permission to test it**. A public IP address or responsive API is not an invitation to test.

### 3.2. What Constitutes Authorized Scope?

Scope defines the approved assets, activities, and conditions. In security work, scope should be specified via concrete, verifiable, currently valid documentation.

| Scope Element | What Must Be Clarified | Example Boundary |
|---|---|---|
| Authorizing party | Who holds authority over the system and approval rights? | Operations lead authorized for the test environment |
| Objective | What is the test trying to verify? | Confirm learners can view only their own notes |
| Assets | Which specific apps, services, domains, environments, and APIs? | Only the designated staging environment |
| Accounts | Which accounts may be used? | Two synthetic test accounts supplied by the team |
| Data | What data types may be viewed, created, or modified? | Synthetic records only; no real people's info |
| Methods | Which test types are permitted? | Authorization logic checks using approved test cases |
| Load and timing | Rate limits, time windows, traffic volume? | Low traffic during agreed test hours |
| Connected components | Are vendor services, integrations, or partners in scope? | Do not directly test third-party services |
| Behavioral limits | Which activities must be avoided? | No service disruption attempts; no accessing real data |
| Finding handling | Who to notify, via which channel, and when to stop? | Report to designated contact; halt if scope is exceeded |

Scope may live in work orders, bug-bounty rules, test plans, or contracts. Whenever conflicts, ambiguities, or mid-test changes arise, verify with the authorizing authority before touching unclear areas.

### 3.3. What Cannot Be Inferred from Existing Access

| Fact | Valid Conclusion | **Invalid** Inference |
|---|---|---|
| Having a student account | May use features intended for that student | May access other students' records |
| Assigned to test one API | May run approved tests on that API within scope | May probe the whole domain, host, or integrated systems |
| Permitted to view a record | May read the record for the authorized purpose | May copy, redistribute, or repurpose it |
| Permitted to test in dev | May operate inside the authorized dev environment | May repeat the same tests against production |
| Seeing public source code or config | May note observed facts lawfully | May use exposed details to log in or access other assets |
| Finding a bug bounty program | May read rules carefully and participate under stated terms | Every asset under that brand is automatically in scope |

**Practical rule:** When unsure about permission, stop impactful actions, note questions needing answers, and seek confirmation. Never invoke "just trying to help" to self-authorize broader scope.

## 4. Decision Process Before Testing

A simple workflow prevents confusing technical curiosity with authorized work:

~~~mermaid
flowchart TD
    A["Want to run a test step"] --> B{"Clear, active authorization?"}
    B -- "No or unclear" --> C["Stop, ask authorizing owner"]
    B -- "Yes" --> D{"Matches assets, data, accounts, methods, timing?"}
    D -- "No or unclear" --> C
    D -- "Yes" --> E{"Risk of disruption, real-data access, or third-party impact?"}
    E -- "Yes, uncontrolled" --> F["Adjust test method or seek extra approval"]
    E -- "No" --> G["Run minimal step, log needed results"]
    G --> H{"Anomaly or out-of-scope encounter?"}
    H -- "Yes" --> I["Halt related actions, preserve minimal proof, notify"]
    H -- "No" --> J["Compare against goal and stay within bounds"]
~~~

Before a testing session, teams should agree on four questions:

1. **What am I testing?** Example: learners cannot read other learners' notes.
2. **Where and with what am I allowed to test?** Example: sample database in staging using two synthetic accounts.
3. **What is the least impactful way to prove the result?** Example: verify that an unauthorized request returns a denial status.
4. **When do I stop and notify?** Example: unexpected response contains real user data, triggers service errors, or requires touching unapproved assets.

Stop expanding tests once enough evidence exists for the assigned goal. Gathering extra data adds privacy risk without adding value to the conclusion.

## 5. From Computational Thinking to Trust-Boundary Analysis

In computer science, a user request passes through multiple transformations: the browser constructs a message, networks transport it, servers authenticate and authorize, algorithms compute, and databases store or retrieve results. Security responsibility begins by identifying **trust boundaries**: points where data or requests cross from one trust level to another.

Consider an online learning platform architecture:

~~~mermaid
flowchart LR
    U["Learner device"] -->|HTTPS| W["Application server"]
    W --> A["Session authentication"]
    A --> P["Resource authorization check"]
    P --> DB[("Learning database")]
    W --> L["Controlled operational logs"]
    W --> X["Integrated third-party services"]
~~~

The diagram highlights key inspection points:

| Boundary | Security Question | Appropriate Defensive Measure |
|---|---|---|
| Device -> network | Can data be read or altered in transit? | Proper HTTPS/TLS config; never put secrets in URLs or logs |
| Request -> application | Does input match expected types, sizes, and business rules? | Server-side validation and sanitization; resource limits |
| Session -> resource | Does this user have permission for the exact requested object? | Check permissions per action and per resource |
| App -> database | Does the query safely isolate user input from commands? | Parameterized queries; least-privilege DB accounts |
| App -> OS | Which files, secrets, and processes can the process touch? | Low-privilege service accounts; process isolation |
| App -> external services | What data leaves to external providers? | Share strictly needed fields; control integration scope and keys |
| App -> logs | Do logs capture sensitive info or risk tampering? | Redact sensitive data; restrict access and retention |

**A key logical principle:** Data arriving from browsers or external components must be treated as untrusted input. Hiding a field in the UI does not stop users from sending altered values. The server must independently re-verify validity and permissions.

### 5.1. Security Tied to Information Representation

A string can carry different meanings by context: person name, account ID, SQL query, or filename. If a program mistakes ordinary data for executable instructions, consequences exceed intent. Always distinguish **data**, **commands**, and **privileges**.

For instance, when fetching a record by user-supplied ID, pass that ID as a **query parameter** rather than concatenating it into query text. This lets the engine separate data from syntax. Yet parameterization solves only one layer of risk: the app must still check whether the user is authorized to read that record.

### 5.2. Security Tied to Algorithms and Complexity

Time or space complexity affects load resilience. If an operation's cost grows sharply with input size, unusually large inputs can slow or exhaust service resources. Teams must bound input sizes, enforce timeouts, choose efficient algorithms, and monitor resources under authorized conditions.

Conversely, **load testing** against production can disrupt real users. Even when aiming to verify availability, load tests require dedicated authorization, capacity planning, stop thresholds, and ops coordination. Never generate heavy traffic unannounced thinking it is "just a test."

### 5.3. Security Tied to Databases and Operating Systems

An application might enforce record-level checks in code yet connect to the database with an overly privileged admin role. If one component fails, excessive privileges magnify damage. Similarly, running services as OS root or administrator unnecessarily expands blast radius across files, services, and sibling processes.

The **least privilege** principle mandates granting each user, process, and service only permissions strictly required for its task. Apply this across layers: data access, file permissions, execution rights, service accounts, API scopes, and infrastructure admin roles.

## 6. Defensive Practice in Self-Owned Environments

To learn security safely, use local environments, synthetic data, and self-created test accounts. The objective is **verifying a protective property**, never accessing real accounts or others' data.

### 6.1. Safe Experiment: Verifying Per-Record Authorization

Suppose a notes table stores note ID, owner ID, and content. The security requirement is: each learner can read only notes they own. Python example using an in-memory SQLite database with purely synthetic rows:

~~~python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute(
    """
    CREATE TABLE notes (
        id INTEGER PRIMARY KEY,
        owner_id INTEGER NOT NULL,
        content TEXT NOT NULL
    )
    """
)
db.executemany(
    "INSERT INTO notes (id, owner_id, content) VALUES (?, ?, ?)",
    [
        (101, 1, "Synthetic note for learner 1"),
        (102, 2, "Synthetic note for learner 2"),
    ],
)


def doc_ghi_chu(db, authenticated_user_id, note_id):
    """Read a note when the authenticated user is its owner."""
    row = db.execute(
        """
        SELECT content
        FROM notes
        WHERE id = ? AND owner_id = ?
        """,
        (note_id, authenticated_user_id),
    ).fetchone()
    return None if row is None else row[0]


assert doc_ghi_chu(db, 1, 101) == "Synthetic note for learner 1"
assert doc_ghi_chu(db, 1, 102) is None
assert doc_ghi_chu(db, 2, 102) == "Synthetic note for learner 2"
assert doc_ghi_chu(db, 2, 101) is None

print("Synthetic data check: PASS")
db.close()
~~~

This example illustrates two principles:

1. **Parameterization:** note ID and user ID are bound as data, never concatenated into SQL syntax.
2. **Object-level authorization:** the query checks both resource ID and owner ID.

In real apps, **authenticated_user_id must originate from a server-verified session or credential**. Never trust a user ID submitted in form fields or URL parameters. When sharing, groups, admin roles, or richer policies exist, an appropriate authorization model is needed; this simplified snippet does not cover those cases.

This test verifies one property on synthetic data. It does not prove every feature is secure, nor replace integration tests, server hardening, or operational environment reviews.

### 6.2. Authorization Test Case Table

Before writing test code, specify expected behavior:

| Synthetic Condition | Expected Result | Property Verified |
|---|---|---|
| Learner 1 reads note 101 | Allowed | Owner has access |
| Learner 1 reads note 102 | Denied | Cannot read Learner 2's data |
| Learner 2 reads note 101 | Denied | Authorization enforced consistently |
| Unauthenticated caller requests note | Denied | Authentication required before private reads |
| Nonexistent note ID | No data returned | Missing-resource handling |
| Malformed note ID parameter | Valid error without internal details | Input validation and safe error handling |

The initial cases can run in unit tests; the latter two benefit from a simulated app layer to inspect responses and status codes. For private data, craft responses that avoid leaking whether an unauthorized resource exists.

### 6.3. Defense-in-Depth Design

**Defense in depth** means never relying on a single control. In a learning app:

- Verify login sessions server-side.
- Enforce user permissions on every resource and action.
- Use parameterized queries and restrict DB connection privileges.
- Protect network transport and secrets.
- Limit request sizes, resources, and call rates where appropriate.
- Log sensitive actions minimally, monitor anomalies, and configure alerts.
- Maintain secure backups, test restores, and manage patches.

A failure in one layer need not compromise the whole system if remaining layers hold. Still, multiple layers sharing one weak secret or misconfiguration can fail together; layer count alone does not guarantee security.

## 7. Key Practices in Secure Software Development

### 7.1. Identity and Privilege Control

Systems should distinguish regular accounts, content managers, operators, and automated services. Role privileges should match actual duties and be reviewed when people change roles or leave.

For credentials:

- Never store passwords in plaintext or write them to logs.
- Use dedicated salted password hashing algorithms like Argon2id or bcrypt via maintained libraries; avoid inventing custom cryptography.
- Manage keys and secrets with environment-appropriate secret stores, keeping them out of source code, public files, and error messages.
- Consider multi-factor authentication, secure account recovery, and abuse throttling scaled to risk.
- Never treat successful login as a substitute for per-request authorization checks.

For example, an instructor permitted to edit Course A is not automatically permitted to edit Course B. The system must verify both target object and action, not merely that the user holds an "instructor" role.

### 7.2. Input Validation and Error Handling

Servers should validate data types, lengths, numeric bounds, business state, and consistency. Use query parameters for databases, context-aware output encoding for rendered views, and strict type, size, and path restrictions for uploads.

User error messages should be helpful without leaking database queries, internal paths, secret keys, or others' records. Technical diagnostic logs may capture richer context, yet remain access-restricted and data-minimized.

### 7.3. Secure-by-Default Configuration

Disable or withhold unnecessary privileges from the start. Properly isolate development, staging, and production environments. Test accounts must never access production data simply because they are used for testing.

Patching and dependency updates require evaluation, testing, and deployment workflows. Spotting an outdated package version is a **signal to investigate**, not automatic proof of exploitability or exact risk severity. Prioritization depends on exposure, asset sensitivity, and existing mitigations.

### 7.4. Protecting Privacy Within Security Work

Investigating bugs rarely requires copying entire databases. Distinguish:

- **Data for reproduction:** prefer synthetic data crafted specifically for tests.
- **Data for proof:** record only enough to illustrate the issue, redacting or omitting unnecessary identifiers.
- **Data for operations:** retain strictly by purpose, duration, and authorized access.

Even IDs, timestamps, IP addresses, or masked rows can indirectly identify people when combined. Never publish or transfer data without proper authority and purpose.

## 8. When Does a Test Exceed Scope?

Consider common scenarios:

| Situation | Responsible Action | Rationale |
|---|---|---|
| Assigned to test two synthetic accounts, yet a request unexpectedly returns real data | Halt related action, open no further rows, record minimal details, notify contact | Real data lies outside proof goals |
| Testing learning site and spotting a link to a partner payment gateway | Do not test the partner system; identify owner and request separate scope if needed | Integration does not transfer testing permission to third parties |
| Discovering a file containing apparent access keys in a public spot | Never use the key to test access; report privately via proper channel | Seeing a secret grants no permission to use it |
| Authorized on staging, wanting to re-verify on production | Proceed only if production is explicitly authorized with a separate safety plan | Data and operational impact differ |
| Testing error logic causes noticeable service slowdown | Stop or throttle tests, alert operations team | Continuing risks disrupting real users |
| Someone casually says "just scan the whole network" without authority | Clarify assets, scope, methods, and formal approval first | Vague verbal remarks do not replace authorization |
| Accidentally viewing personal info via a discovered bug | Stop browsing or sharing; retain minimal indicators per protocol | Minimize harm and further exposure |
| Participating in a bounded bug bounty program | Read current terms, verify asset list and allowed methods | Terms apply per program, not universally |

Specifically, actions risking **denial of service, data modification or deletion, brute-force logins, accessing real user info, distributing files, or impacting external services** are high-risk and must never be run without explicit authorization and controls.

Never invoke "proving impact" as an excuse to escalate until gaining full control or extracting bulk data. Often, a small, safe proof confirmed by the system owner suffices to drive remediation.

## 9. Documenting and Reporting Security Findings

Finding anomalous behavior is only step one. A useful report helps owners understand **conditions, impact, finding confidence, and safe verification**.

### 9.1. Recording Minimal Evidence

Within authorized scope, record:

1. **Timestamp and environment:** test environment, version, or relevant config if permitted.
2. **Asset and feature:** business flow, endpoint, or action inside approved scope.
3. **Preconditions:** synthetic account roles, synthetic data state, and test setup.
4. **Expected vs. observed outcome:** e.g., access should deny, yet test version allowed it.
5. **Confidence level:** reproducible within authorized scope; what remains unverified?
6. **Potential impact:** scope of data or features potentially affected, without exaggerating unverified damage.
7. **Interim mitigations and fix ideas:** restrict permissions, fix resource checks, raise monitoring, or adjust config.
8. **Owner and tracking status:** who received it, acknowledgment time, and review date.

Never put real passwords, tokens, private user info, or unnecessary live data in reports. Screenshots should show synthetic data or properly redacted fields.

### 9.2. Hypothetical Report Template

> **Title:** Authorization check on note reading in test environment
>
> **Authorized scope:** Note-reading feature, staging environment, synthetic accounts 1 and 2; no real data.
>
> **Expected:** Account 1 reads only notes owned by Account 1.
>
> **Observed:** One approved test case showed the system returning content of a synthetic note owned by Account 2.
>
> **Potential impact:** If identical logic exists elsewhere, note privacy could be affected; unverified in production.
>
> **Recommendation:** Audit server-side authorization checks per note; add negative tests; review related endpoints per approved plan.
>
> **Evidence:** Test case ID and redacted output stored in internal reporting channel.

This template gives maintainers enough detail to start fixing without publishing exploit recipes or personal data.

### 9.3. Coordinated Vulnerability Disclosure

When spotting issues in another organization's system, use official security contact channels if available, communicate discreetly, and follow legitimate intake workflows. Under bug bounty programs, operate strictly within stated rules and boundaries.

**Coordinated vulnerability disclosure** is a collaborative process allowing maintainers to verify, mitigate, patch, and appropriately notify users. Disclosure timing weighs urgency, abuse risk, legal duties, and stakeholder coordination. Never enforce an arbitrary universal deadline or unilaterally dump exploit instructions.

For out-of-scope findings, halt testing immediately; ask for the right reporting contact rather than probing further for extra evidence.

## 10. Responding to Security Incidents

An **incident** is an event that has harmed or threatens information security or operations—such as unauthorized account use, unexpected data tampering, or service outages. Not every alert is a confirmed incident.

Response typically involves recurring phases:

~~~mermaid
flowchart LR
    A["Detect indicators"] --> B["Verify and triage severity"]
    B --> C["Contain and limit harm"]
    C --> D["Eradicate root cause"]
    D --> E["Recover and verify"]
    E --> F["Post-incident review and improve"]
    F --> A
~~~

During real incidents, actions like isolating servers, disabling accounts, deleting files, or restoring backups can destroy data, disrupt services, or hinder investigation. Only authorized personnel following operational runbooks should execute them while preserving evidence.

A discoverer can fulfill their role responsibly by:

- Reporting via designated channels with timestamps, indicators, affected systems, and observed impact.
- Restricting sensitive details from uninvolved groups.
- Never silently "cleaning up" systems or erasing traces to look like things are resolved.
- Cooperating with ops, security, and owners to reproduce and verify fixes safely.
- Updating documentation and preventive tests once patched.

Notifying customers, regulators, or stakeholders depends on data types, impact severity, applicable laws, and organizational duties. Practitioners should know internal escalation paths before incidents happen.

## 11. Risk Assessment and Remediation Prioritization

Do not prioritize a finding merely because it looks technically clever. Risk depends on likelihood, impact severity, and operational context.

For practice, use a preliminary matrix:

| Level | Likelihood (L) | Impact (I) |
|---|---|---|
| 1 | Unlikely under current conditions | Limited impact, easy recovery |
| 2 | Possible under specific conditions | Affects a group of features or users |
| 3 | Likely or frequently triggered | Major impact on data, rights, or operations |

A reference priority score is **R = L × I**, with L and I from 1–3. This is a learning tool to structure questions, not a precise probability model.

| Hypothetical Risk | L | I | Reference Score | Action Direction |
|---|---:|---:|---:|---|
| Error message reveals non-sensitive internal config name | 2 | 1 | 2 | Review and trim error text |
| Staff account holds overly broad privileges on sample data | 2 | 2 | 4 | Audit roles and drop unneeded permissions |
| Authorization bug could expose private records of many learners | 2 | 3 | 6 | Prioritize restricting access, patching, and regression tests |
| Service lacks viable recovery if critical data corrupts | 2 | 3 | 6 | Build backups, test recovery, assign owner |

These numbers are **illustrative assumptions**. Real risk depends on assets, exposure paths, data sensitivity, existing controls, and organizational tolerance. An extraordinarily severe consequence demands serious attention even at low likelihood.

When assessing security measures, also factor in the **risk of testing itself**: could the test disrupt services, alter data, or leak information? If so, scale down tests, switch to synthetic data, or request a dedicated test plan.

## 12. Comprehensive Practice Scenario

A student team is authorized to test the **staging environment** of an assignment submission platform. The owner provides two synthetic accounts, each with one sample submission. Authorized scope covers verifying read and edit permissions on submissions, with bounded actions, no real data, and no infrastructure probes beyond this environment.

### 12.1. Identifying Assets and Security Properties

| Asset | Risk | Security Requirement |
|---|---|---|
| Submission content | Exposure of others' work | Only owner and authorized graders can read |
| Grades and feedback | Unauthorized alteration | Only authorized roles may modify per workflow |
| Accounts and sessions | Privilege misuse | Proper auth, protected sessions, per-action authorization checks |
| Database | Data loss or corruption | Consistent transactions, backups, restricted service accounts |
| Submission service | Outage near deadlines | Rate limiting, error monitoring, recovery plans, support channels |

### 12.2. Minimal Test Plan

1. Confirm the two accounts, environment, methods, and approved boundaries.
2. Create matching synthetic submissions if permitted, or use supplied sample data.
3. Verify each user can view and edit their own submission per role rules.
4. Verify the app denies requests targeting the other synthetic account's submission per approved cases.
5. Confirm error responses leak neither submission contents nor internal details.
6. Log outcomes by test case ID without copying unrelated data.
7. Report failures to the owner and re-verify after fixes deploy.

This tests **resource-level authorization** within an isolated scope. It does not authorize guessing real accounts, enumerating assets beyond test fixtures, or extending tests to production.

### 12.3. Scope-Change Scenario

While testing, the team notices the staging app links to a file-storage service hosted under a different system name. Even though that link supports submissions, the team is **not authorized** to test that service directly unless included in the agreed scope.

The proper response is noting that service ownership and permission require verification and asking the owner before expanding tests. If signs of accidental real-data access appear, halt related actions immediately and report via the assigned channel.

### 12.4. What Counts as Done?

A testing engagement is complete when:

- **Approved** test cases have run sufficiently to answer the objective.
- Outcomes and minimal evidence exist for each case.
- Findings are clearly categorized as confirmed, needing further check, or out of scope.
- No sensitive test artifacts or temporary accounts remain unhandled without an owner.
- The system owner knows the results and next remediation steps if any.

Report length, action volume, or "depth of intrusion" are not quality metrics of responsible testing.

## 13. Self-Check Exercises

### Exercise 1 — Recognizing Permission

You are asked to test submission viewing correctness on staging using synthetic accounts. A teammate sends the production URL saying: "The UI is probably identical, test there too just to be sure."

**Question:** Can you test production right away? What extra information is needed?

*Hint:* Never self-extend from staging to production. Confirm the authorizing owner, specific assets, test accounts and data, methods, load limits, timing, contingency plans, and reporting channels beforehand.

### Exercise 2 — Authentication vs. Authorization

A user logs in successfully. A request to read a submission carrying another person's ID is rejected by the server.

**Question:** Which goal is the system enforcing? What happens if the app checks only login status?

*Hint:* Authentication establishes which account sends the request; authorization decides whether that account may read the specific submission. Checking login status alone risks cross-user resource access bugs.

### Exercise 3 — Examining the CIA Triad

A system transmits submissions over encrypted connections, yet instructors can accidentally overwrite each other's grades and no incident recovery process exists.

**Question:** Which issues remain?

*Hint:* Transport encryption does not automatically protect write integrity or availability after data loss. Write permissions, consistent transactions, audit trails, backups, and recovery drills are still needed.

### Exercise 4 — Trust Boundaries

An app reads a learner ID field from a form and uses it to decide which profile to display. Users can edit that ID inside their browser.

**Question:** Where must the design change?

*Hint:* The server must derive identity from the authenticated session, verify resource permissions, and parameterize queries. Never rely on browser-supplied user IDs to establish authorized identity.

### Exercise 5 — Minimal Finding Report

Inside an authorized environment, a test case between two synthetic accounts fails to deny access as expected.

**Question:** Write a summary listing six details the maintainer needs to fix it while avoiding real personal data.

*Hint:* Asset and environment, authorized scope, test preconditions, expected outcome, observed outcome, potential impact, and fix/retest recommendations. No extra out-of-goal data collection needed.

### Exercise 6 — Assessing Testing Risk

A team wants to verify whether a system handles high request volume and plans to send heavy traffic during live online class hours.

**Question:** What is the professional responsibility issue? Propose a safer evaluation approach.

*Hint:* Testing can disrupt services and harm learners. Obtain explicit load-testing approval, appropriate environments and schedules, coordinate with ops, set monitoring and kill switches; prefer simulations or representative staging environments when feasible.

### Exercise 7 — Encountering an Out-of-Scope Secret

During an assigned task, you spot an apparently active access key inside an accidentally public config file.

**Question:** Should you use the key to verify whether it still works?

*Hint:* No. Seeing a key does not authorize using it. Do not copy or spread it; report discreetly to the owner with minimal info and avoid out-of-scope checks.

### Exercise 8 — Practitioner Decision

A project team wants to disable all logging to protect privacy and save storage, while ops worries they cannot investigate incidents.

**Question:** Propose a balanced approach.

*Hint:* Define purpose for each log event, capture only needed fields, exclude secrets and sensitive payloads, set retention limits, restrict access, protect log integrity, and define investigation access workflows. Both logging everything and deleting all trails carry risks.

## 14. Pre-Practice Quick Reference Table

| Before | During | After |
|---|---|---|
| Verify authorizing party and validity period | Touch only designated assets, accounts, and data | Summarize results aligned with goals |
| Read explicit scope and prohibitions | Keep load and methods within allowed limits | Redact sensitive info from reports |
| Build test cases with synthetic data | Stop if real data, risk, or out-of-scope targets appear | Deliver findings via approved channel |
| Prepare contacts and stop rules | Log minimal verifiable evidence | Track fixes and retest when assigned |
| Assess test impact on users and partners | Never use accidentally exposed secrets or privileges | Clean up test accounts, data, and evidence per rules |

## 15. Key Terms to Remember

| Term | Meaning |
|---|---|
| Asset | System, data, account, or service needing protection |
| Threat | Actor or event capable of causing harm |
| Vulnerability | Weakness that can expose an asset to security risk |
| Risk | Likelihood of an adverse event combined with its severity |
| Authentication | Verifying the identity of a requesting subject |
| Authorization | Deciding what a subject may do to which resource |
| Scope | Specific assets, activities, and conditions permitted |
| Least privilege | Granting only minimal rights needed for a task |
| Trust boundary | Boundary crossed when data or actions move between trust levels |
| Defense in depth | Protecting via multiple complementary control layers |
| Data minimization | Collecting and using only data needed for valid purposes |
| Responsible disclosure | Reporting and coordinating security findings to minimize harm |
| Incident response | Process to detect, contain, eradicate, recover, and learn from incidents |

## Conclusion

Practicing security responsibly requires two paired capabilities: **understanding systems deeply enough to protect them** and **respecting rights, scope, and human impact**. Computational thinking breaks down problems; logic and algorithms verify permission checks; data structures, databases, operating systems, and networks reveal trust boundaries and operational hazards. Yet a test is truly sound only with clear authorization, proportionate methods, timely stops, minimal evidence, and responsible reporting. Ultimately, security aims to reduce harm, safeguard users' interests, and strengthen system trustworthiness.
