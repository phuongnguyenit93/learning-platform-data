# What Is Identity Proofing

## 1. The Problem: The Account Exists, but Who Is Behind It?

A person opens a registration page, enters the name "Nguyễn Minh An", verifies an email address, and sets a password. The system can create an account and let that person sign in. However, those steps are not enough to conclude that the registrant is actually Nguyễn Minh An in real life.

Email verification mainly shows that the person performing it had access to the mailbox at the time of verification. Signing in with a password shows that the person signing in knows the secret bound to the account. Enabling MFA adds evidence of control over authentication methods. Those things do not automatically prove that the name, employee status, or real-world attributes claimed by the account are true.

**Identity proofing is the process of collecting and evaluating evidence to establish a level of confidence that a person is the subject they claim to be.** Depending on the service, the system needs to verify a real-world identity, a specific set of attributes, or the link between the registrant and a known record.

For example, an enterprise wants to provision an account to access internal systems for a new employee. The registrant knowing an employee ID is not enough to grant access. The enterprise needs to check against an authoritative HR record and verify that the person receiving the account is indeed the person in that record.

In an Identity and Access Management (IAM) platform, identity proofing helps determine **which subject an account represents and which attributes can be trusted at what level**. It is an input to account provisioning, entitlement assignment, and access lifecycle management; by itself, it does not determine all of the subject's permissions.

## 2. Concepts to Distinguish

### 2.1. Identity, Attributes, and Evidence

A digital identity is how a system represents a subject, typically consisting of a stable internal identifier and related attributes.

- **Subject:** a person, organization, or entity represented by the system. This lesson focuses on human users; workload identities are addressed in the scope limitations section.
- **Attribute:** information about a subject, such as full name, date of birth, department, or employee relationship.
- **Claim:** information provided by a registrant or another party that has not necessarily been verified.
- **Identity evidence:** data or documents used to support the evaluation of a claim.
- **Authoritative source:** a source entrusted with managing a type of information within a defined scope, such as an HR system for employment status.
- **Proofing result:** the conclusion and confidence scope derived from the evidence, method, and time of verification.

"A name entered by the user" and "a name checked against an accepted source" may contain the exact same string of characters, yet carry different trust semantics. The system must store the provenance and verification status of attributes to avoid treating these two cases as equivalent.

No single source is inherently authoritative for every attribute. An HR system can confirm that a person works at the enterprise, but that does not make it authoritative for confirming that the person owns an arbitrary personal email address.

### 2.2. How Does Identity Proofing Differ from Related IAM Steps?

| Concept | Primary Question | Example | What Does It Not Automatically Prove? |
| --- | --- | --- | --- |
| Declaration or initial identification | By what identifier do you want the system to know you? | Entering a name, email, or employee ID | That the declared information is true |
| Identity proofing | Is there sufficient basis to trust that you are the claimed subject? | Checking records and verifying the person registering | That every subsequent access is valid |
| Authenticator registration | Which authentication method will be bound to the account? | Registering a security key or authenticator app | That the method was bound to the right person if the handoff process was flawed |
| Authentication | Can the accessing party prove control over the authentication method bound to the account? | Signing in with a passkey or password and MFA | That the initial real-world identity was verified accurately |
| Authorization | What is the authenticated subject allowed to do? | Allowing read access to a project's data | That the user is allowed to access all resources |
| Identity federation | What is the identity provider asserting about the subject? | An application receiving sign-in information via SSO/OIDC | That the transmitted attributes underwent appropriate proofing |

A fake account can still sign in successfully and use MFA properly. In that case, authentication is working correctly for the account, but the account may have been bound to a false identity claim from the start.

Conversely, a person who was thoroughly proofed can still have their account compromised if authentication, session management, or account recovery is weak. Proofing and authentication address different risks and must work together.

## 3. What Does Identity Proofing Need to Verify?

An easy-to-follow way to organize this is to separate three questions: whom is the record referring to, is the evidence trustworthy, and is the person participating actually the subject of the evidence? Naming and step divisions may vary across systems, but these three questions help avoid missing a critical link.

### 3.1. Identifying the Subject to Distinguish — Identity Resolution

The system collects enough attributes to distinguish the subject from other people within the service scope and locate a related record if one exists.

For example, using only a full name makes it hard to distinguish two employees with the same name. The system may need an internal HR identifier and additional matching information. Determining which attributes to collect must follow the intended purpose, not the idea that "more data is safer".

Key points to note:

- Do not use full names as account keys because names can collide or change.
- An identifier only has meaning within the scope of the source that issued it; the same character string in two systems may refer to two different people.
- Do not automatically merge two records just because they share the same email or display name.
- Distinguish one person having multiple legitimate accounts from multiple people being mistakenly merged into one account.

The desired outcome is identifying the record to verify and any remaining ambiguities—not yet concluding that the registrant is the subject of that record.

### 3.2. Evidence Validation

This step evaluates whether the evidence is suitable, shows signs of alteration or forgery, and is consistent with an accepted reference source.

For example, with an HR record, the system can check whether the record exists in the HR system, belongs to the organization issuing the account, and has a status allowing the onboarding process to begin. With an identity document, the process may need to verify authenticity features and check against an appropriate source under authorized access conditions.

Typical questions include:

- Does this type of evidence meet the service's purpose?
- Is the issuing source or reference source trusted for the attribute under review?
- Are there signs of forgery, alteration, or reuse of evidence out of context?
- Is the evidence still valid at the time of evaluation?
- Are the attributes consistent, or are there discrepancies that need clarification?

Reading text on an image with OCR is merely data extraction. It does not prove the document is genuine. Similarly, a name in a form matching the name on an image does not prove that the person submitting the image is the subject of the document.

### 3.3. Verifying the Participating Person — Identity Verification

This step establishes a basis to bind the person executing the process to the subject of the validated evidence.

Depending on the context, implementation may include in-person checks, attended remote checks, or verification mechanisms through an established trusted relationship and channel. When using portrait photos or biometrics, both matching quality, spoofing resistance, and how to handle users unable to complete that method must be considered.

A single selfie should not be treated as definitive proof of a real person's presence. Nor does a liveness detection mechanism guarantee absolute protection against every form of attack; effectiveness depends on implementation and context.

In this lesson, "identity proofing" refers to the entire process. "Identity verification" is used for the step of binding the participant to the evidence. Some products use "verification" to refer to the whole process, so during integration you must check exactly which steps the product actually performs.

### 3.4. Recording the Result and Binding It to the Account

After a decision is made, the system must bind the proofing result to the account's exact internal identifier. This is an easily overlooked link: valid evidence and the right person are still insufficient if the result is recorded onto the wrong account.

The handoff to account provisioning and authenticator registration must preserve transaction continuity. A "verified" result is only meaningful when it is known which request it belongs to, which subject, for what purpose, and whether it has already been consumed.

## 4. Typical Processing Flow in an IAM System

```mermaid
flowchart TD
    A[User requests registration or privilege elevation] --> B[Determine purpose and required verification level]
    B --> C[Collect minimal attributes and evidence]
    C --> D[Resolve subject record]
    D --> E[Validate evidence]
    E --> F[Verify participating person]
    F --> G{Sufficient basis for decision?}
    G -->|Needs clarification| H[Controlled review or additional evidence]
    H --> E
    G -->|Failed| I[Reject or allow retry per policy]
    G -->|Passed| J[Record result and bind to account]
    J --> K[Register authentication method]
    K --> L[Grant access per policy and approval]
    L --> M[Monitor changes and access lifecycle]
```

Actual flows may reorder certain steps or pre-create an account in a restricted state for the user to complete the process. Whichever approach is used, it must clearly state which states are permitted to access which resources and at what point permissions are activated.

A simple state model:

| State | Meaning | Suggested Access Handling |
| --- | --- | --- |
| Not started | No verification result yet | Only public or registration functions |
| In progress | Request exists but no decision yet | Allow completing the process; do not activate permissions requiring proofing |
| Needs review | Unclear points or assistance needed | Route to responsible person with wait-time limits |
| Passed | Meets requirements of a specific policy and scope | Proceed to corresponding provisioning or entitlement evaluation |
| Failed | Insufficient basis for acceptance under policy | Do not grant permissions depending on this result; provide appropriate next steps |
| Re-verification needed | Changes or events make the old result insufficient | Apply risk-based restrictions and perform re-evaluation |

"Passed" should not merely be a `verified=true` flag without context. A result confirming only employee status does not mean confirming all personal attributes; a result from a less strict policy does not necessarily meet requirements for a more sensitive operation.

## 5. End-to-End Example: Onboarding an Employee to an Internal Portal

Suppose an enterprise has an internal portal for employees to view project documents. A new employee named An has a record in the HR system. The enterprise needs to bind the login account to the real An before granting permissions.

### Step 1: Identify the Actual Requirement

The goal is to verify whether the person claiming the account is indeed the person in the HR record eligible for onboarding. The enterprise does not automatically need to collect copies of every kind of identity document just for internal document access.

If there is an HR onboarding process that already verified identity, the IAM team can reuse results from that process once they understand the source, scope, method, and handoff mechanism. Reusing the result must ensure the new account is bound to the exact person who was verified.

### Step 2: Resolve the Record and Validate Information

The system locates the HR record using a stable internal identifier, confirms the onboarding status, and cross-checks necessary information. An email address self-entered by the registrant cannot be treated as a trusted channel merely because the person says it belongs to them.

If an account-claim invitation is sent, the invitation must be bound to the exact record, have an expiration, and include anti-reuse mechanisms. However, a forwarded or stolen invitation code can still be abused; control over the invitation must be combined with an appropriate verification method.

### Step 3: Verify the Recipient and Hand Off the Account

The organization verifies the recipient through a defined process, such as an in-person check on onboarding day. The result is bound to An's record and the active registration request, after which An registers an authentication method for her account.

Without securely binding the transaction, a scenario could occur where An completes verification, yet an attacker's browser receives permission to activate the account. Therefore, the design must control both whether the evidence is valid and to whom the result is transferred.

### Step 4: Grant Permissions and Manage Lifecycle

An's account receives only the permissions needed per project group or confirmed attributes. Access to administrative systems still requires separate conditions and approvals.

When An changes departments or leaves the company, the system updates or revokes permissions according to the HR source and IAM policy. The initial proofing result is no reason to retain permissions indefinitely.

This example illustrates three independent conclusions:

1. **Identity:** this account has been bound to the right An according to the chosen process.
2. **Authentication:** the person signing in proves control over the account's authentication method.
3. **Authorization:** at the time of access, the account is allowed to perform a specific action on a specific resource.

## 6. Choosing the Verification Level by Purpose and Risk

Not every service needs to know the user's real-world identity. A forum allowing pseudonyms may only need abuse prevention and account protection. An infrastructure administration privilege system may require higher confidence in the privilege recipient, their relationship with the organization, and the approver.

When determining proofing requirements, evaluate:

- **Consequences of misidentification:** what data can an impersonator read, what can they change, or what impact can they cause?
- **Attributes needed:** is real-world identity required, employee status, or only a specific attribute?
- **Source quality:** how is the reference source managed and updated?
- **Execution channel:** what are the risks, costs, and limitations of in-person versus remote checks?
- **Accessibility:** how will users lacking devices, having disabilities, or having mismatched data complete the flow?
- **Data risk:** what additional consequences arise if collected and stored evidence is exposed?

| Illustrative Context | What Needs to Be Trusted | Design Direction |
| --- | --- | --- |
| Account to track public lessons | Ability to maintain the account and contact the user | Real-world identity proofing may not be needed |
| Internal employee portal | Relationship between the account recipient and a valid HR record | Based on HR source and a verified onboarding process |
| System administration privileges | Privilege recipient, organizational relationship, and approval | Combine appropriate proofing, MFA, privilege limits, and auditing |
| Service requiring a specific attribute | The attribute necessary for the intended purpose | Verify that attribute; limit transmitting additional personal data |

These examples represent design thinking, not mandatory requirement levels for every organization. If a system uses assurance levels defined by a standard, it must state the standard, version, and satisfied criteria. Do not self-assign an assurance label simply from having collected document photos or enabled MFA.

## 7. Common Risks and Countermeasures

### 7.1. Using Another Person's Data

An attacker may know the victim's name, date of birth, address, or possess a photo of the victim's document. If the process only checks whether those data fields match, it may accept the person holding the data instead of the true subject.

Reliability checks on the evidence must be separated from checks on the person presenting the evidence. Questions based on easily found or breached information should not be regarded as strong evidence merely because there are many questions.

### 7.2. Forged or Altered Documents

A document with a valid layout that is successfully read by OCR can still be forged. The process needs the ability to check appropriate authenticity features of the evidence and cross-check sources when there is basis, access authority, and means to do so.

At the same time, distinguish "unable to verify" from "confirmed forged". An accurate conclusion helps choose the handling path and avoids distorting audit data.

### 7.3. Spoofed Photos, Videos, or Input Streams

In remote processes, content can be replayed, synthetically generated, or injected through a spoofed channel. If face matching or liveness checks are used, both the data capture path and anti-spoofing capability must be evaluated—not just similarity between two images.

A proper review or support path is always needed when legitimate users cannot complete automated checks. Being rejected by the system is not enough to conclude the user is committing fraud.

### 7.4. Binding to the Wrong Account or Reusing Results

A successful response from a proofing service can be replayed or bound to a different request if the system simply accepts a `success` value and updates the account based on a browser parameter.

Common design measures include:

- Generating and managing transaction identifiers server-side.
- Binding the transaction to the appropriate account, purpose, and registration session.
- Verifying the authenticity and integrity of responses from the provider.
- Checking expiration, transaction state, and whether the result has already been used.
- Reconciling server-side; never let the browser decide which account gets marked as passed.

### 7.5. Abusing Support and Exception Paths

Attackers may bypass automated flows to persuade support staff into provisioning accounts or changing states. An unrecorded confirmation, or an arbitrary administrative action, can negate the value of the entire preceding process.

Manual handling paths need clear permission scopes, appropriate evidence, decision rationales, and audit trails. For sensitive cases, organizations may require independent review or approval.

### 7.6. Bypassing Proofing via Account Recovery

If an account is carefully provisioned initially but can later be recovered using easily guessable information, attackers can still take over control. Recovery flows, authenticator changes, and privilege handoffs must match the account's risk level.

Not every recovery requires re-collecting all identity evidence. What matters is defining conditions for using evidence that remains trustworthy, when re-verification is required, and how to maintain the link to the right subject.

## 8. How Should Proofing Results Be Represented?

Applications need to know enough of the result to enforce policy without receiving all source documents. The internal data example below only illustrates design thinking, not a standard format or complete implementation guide:

```json
{
  "subjectId": "usr_demo_0042",
  "transactionId": "prf_demo_0815",
  "decision": "passed",
  "policyId": "employee-onboarding-v1",
  "verifiedAttributes": [
    "employee_record_link"
  ],
  "evidenceReference": "restricted_evidence_demo_009",
  "evaluatedAt": "2026-05-20T08:30:00Z",
  "reviewReasonCode": null
}
```

Key semantics of this model:

- `subjectId` binds the result to a stable internal identifier.
- `transactionId` enables reconciliation of a specific processing event, though by itself it does not replace anti-replay checks.
- `decision` reflects the conclusion under `policyId`, not an absolute guarantee of all user information.
- `verifiedAttributes` explicitly states what was verified; this example only refers to the link with the employee record.
- `evidenceReference` points to access-controlled evidence storage; business applications do not necessarily get to read that evidence.
- `evaluatedAt` records the evaluation timestamp, not an assertion that all attributes remain true forever.

Real implementations also need to manage the executing source, change history, policy versions, and appropriate data protection requirements. Do not put document images, biometric templates, or full identifier numbers into sign-in tokens just so applications know the user has passed proofing.

If using SSO or OIDC, the relying party needs a trust agreement with the issuer: which attributes were verified, under which method and policy, and how current the result remains. Receiving a valid token solves only part of the trust problem; the content and semantics of claims must still be properly understood. OAuth also does not perform user identity proofing on its own.

## 9. Data Protection and Accessibility

Proofing can generate a sensitive dataset: personal information, document photos, facial images, or interaction traces. Collecting more does not mean the system is more trustworthy; it increases the impact scope if data is exposed or misused.

Design principles to consider include:

1. **Purpose and data limitation:** collect only the attributes and evidence necessary for the defined requirement.
2. **Separate results from raw evidence:** many applications only need to know that an attribute was verified, without viewing the document.
3. **Access restriction:** only people or services with an appropriate duty may read evidence; log access to sensitive data.
4. **Protection in transit and at rest:** protect upload channels, storage repositories, and access credentials; prevent data from leaking into logs or unnecessary analytics systems.
5. **Retention management:** define retention periods according to purpose and applicable requirements, along with deletion mechanisms when retention is no longer needed.
6. **Transparency and support:** explain what information is needed, what it is used for, how to get support, and how to request a review of the result.

Do not use real identifying data in examples, test environments, or bug reports unless necessary. The IDs and timestamps in this lesson's examples are for illustration.

Accessibility is part of process quality. Users may lack a suitable camera, encounter character recognition errors, have a name change, or be unable to use a biometric method. Alternative paths must preserve the verification objective under proper controls while helping legitimate users complete the process.

## 10. Operations and Auditing

A proofing process must be evaluated on both fraud resistance and its ability to onboard the right people. Looking only at completion rates can encourage overly permissive acceptance; looking only at rejection counts can obscure false rejections of legitimate users.

Useful indicators include:

- Completion and drop-off rates by step.
- Manual review rate and processing time.
- False acceptances or false rejections confirmed via investigation, reconciliation, or appeals.
- Common discrepancy or error types, aggregated in a way that minimizes personal data.
- Retry rates due to timeouts, device errors, or provider failures.
- Audit results of support paths, recovery paths, and account binding.

Actual false acceptance rates cannot be inferred solely from the number of times the system reports success. Appropriate feedback sources and evaluation methods are needed to know whether decisions were right.

Audit trails should be able to answer: which person or service made the decision, at what time, for which subject and transaction, under which policy, and with what conclusion. Audit records must suffice for investigation without becoming a duplicate of the sensitive evidence repository.

Proofing results may also need re-evaluation when fraud is detected, account links change, or the user transitions to a higher-requirement operation. Attributes that change over time, such as employment relationships, must be updated from corresponding sources; do not use the initial verification result as a substitute for lifecycle management.

## 11. Connection to the Rest of IAM

### RBAC, ABAC, and the Principle of Least Privilege

RBAC can assign roles based on confirmed job records. ABAC can use attributes such as department, employment relationship, or workflow status. Authorization decision quality depends partly on the provenance and freshness of this data.

A person who has passed proofing still receives only the permissions needed for their job. For privileged access, the system must also control approvals, time limits, usage conditions, and auditing. "Knowing the right person" does not mean "giving that person all permissions".

### SSO, OAuth/OIDC, and Identity Federation

SSO enables reusing sessions or sign-in results across applications according to the designed architecture. Identity federation allows one party to rely on information issued by another. To rely on proofing results, the parties must agree on the meaning of transmitted information and how subjects are linked.

Do not automatically merge accounts just because email addresses in sign-in responses match. Consider the issuer, subject identifier, trust scope, and account-linking workflow. A successful social media login does not automatically prove a user's real-world identity.

### Workload Identities

Background services, containers, and automated tasks are not humans to whom document or facial checks apply verbatim. For workloads, the corresponding goal is establishing software provenance, execution environment, ownership relationships, and identity issuance conditions through appropriate mechanisms.

The transferable lesson is: before granting permissions, you need to know which entity an identity represents and what evidence supports that link. The verification method must match the subject type.

## 12. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| Having an OTP means real-world identity is verified | An OTP can prove control of a channel or participation in a transaction, depending on implementation; additional basis is needed to conclude about identity |
| Enabling MFA turns an account into a proofed identity | MFA strengthens authentication when properly designed; it cannot fix errors made when initially binding the account to a person |
| Having a photo of a document is enough | You must still evaluate the document and verify the person presenting it |
| Collecting more data is always better | You need sufficient and appropriate data, along with quality controls and data protection |
| Passing proofing grants all permissions | Authorization still depends on policies, job duties, and access conditions |
| Once proofed, attributes remain true forever | Some conclusions can change; organizational relationships and permissions must be managed across the lifecycle |
| Using SSO/OIDC gives the app proofing automatically | The app needs to know what the issuer verified and within what scope it can be trusted |
| Automated rejection means the user is committing fraud | It could be missing evidence, technical error, or method limitations; appropriate conclusions and handling paths are needed |

## 13. Self-Check Scenarios

### Scenario 1: Email Already Verified

A person verifies the email `an@example.com`, sets a password, and enables MFA. Can we conclude they are indeed the employee An in the HR record?

**Suggested answer:** insufficient basis. Those steps demonstrate control over the respective methods, but a verified link to employee An's HR record is still missing.

### Scenario 2: Valid Document, Unclear Submitter

The system determines an identity document has valid features and data consistent with the reference source. Can we skip verifying the participating person?

**Suggested answer:** no—you cannot rely solely on a valid document to conclude that the sender is the subject of the document. An appropriate basis is needed to bind the participant to the evidence.

### Scenario 3: Correct Result Recorded to the Wrong Account

The provider returns a pass result for request A. The application takes an `accountId` from the browser and marks that account as verified. Where is the primary flaw?

**Suggested answer:** the application did not ensure the result belonged to the right account and the right transaction. Reconciliation must occur server-side, accompanied by checks for authenticity, expiration, and consumption status of the result.

### Scenario 4: Former Employee

An was proofed when joining the company, then later left the company, yet the account still retains project access roles. Does initial proofing justify the current permissions?

**Suggested answer:** no. The initial process established the identity link at the time of evaluation. Current employment relationships and access permissions must be updated according to the IAM lifecycle.

## 14. Key Takeaways

Identity proofing establishes confidence in the link between a person, evidence about them, and the digital account provisioned. A complete process must resolve the right subject record, validate evidence, verify the participating person, and securely bind the result to the account.

In IAM, that result must work alongside authentication, MFA, session management, account provisioning, authorization, and auditing. Good design verifies sufficiently for the purpose, collects only necessary data, supports legitimate users, and maintains the principle of least privilege throughout the access lifecycle.
