# Applicant and Subscriber

## Lesson Objectives

In Identity and Access Management (IAM), a person registering an account is not yet necessarily a subject recognized by the system to use the service. Distinguishing between **applicant** and **subscriber** helps properly design identity verification, enrollment, authenticator binding, and subsequent account management.

After this lesson, you will be able to:

- Explain applicant and subscriber in the context of identity proofing.
- Distinguish registration applications, identity records, authenticators, and entitlements.
- Describe the conditions for transitioning from an applicant to an enrolled subscriber.
- Handle pending applications, re-registration, assurance level elevation, and account recovery.
- Identify premature access grants or misbound authenticators during onboarding.

## 1. Two Roles Bound to the Relationship Between a Person and a Service

### 1.1. Applicant Is the Person Requesting Enrollment

An **applicant** is a person undergoing the registration process and, where required by the service, identity proofing in order to be enrolled with an identity service provider. They can be referred to simply as the **registrant** or **enrollment applicant**.

An applicant may have entered a name, confirmed an email address, created a password, or uploaded evidence. These actions represent the progress of the application; they do not by themselves prove that enrollment is complete.

For example, Lan registers for the company's employee portal. Lan opened the link in the email and submitted the requested information. The onboarding team is still checking whether Lan matches the HR record. During that process, Lan is an applicant for this registration attempt.

The system may allow Lan access to a restricted area to supplement her application. Being able to operate in the registration area does not mean Lan already has access to internal employee documents.

### 1.2. Subscriber Is the Person Who Has Been Enrolled

A **subscriber** is a person who has established an enrollment relationship with an identity service provider, commonly called a **Credential Service Provider (CSP)**. It can be understood as an **enrolled user**, having an account record maintained by the provider along with bindings to that person's authenticators.

The term subscriber here does not mean a paying subscription customer. An employee account provided free of charge by a company can still belong to a subscriber.

In flows requiring identity proofing, becoming a subscriber is usually tied to completing verification steps per policy, establishing the record, and registering or binding authenticators. Policy must also define when the account is activated for normal use.

One should not infer that every subscriber has undergone high-assurance real-world identity proofing. A service may allow enrollment based on self-asserted information and control of a contact channel. In that case, the user still has an account relationship with the service, but assurance about their real-world identity remains limited.

**Key conclusion to remember:** subscriber describes an enrollment relationship; the level of trust in the identity must be expressed through separate information and policies.

### 1.3. These Are Not Fixed Labels on a Human Being

Roles must be read within the scope of a specific service or process:

- Lan is already a subscriber of her personal email service while still an applicant for the employee portal.
- Lan may be using a standard account while also having a supplemental application to meet higher verification requirements for a sensitive feature.
- A person may be rejected in one registration attempt yet allowed to reapply through an appropriate handling process.

When modeling data, bind the status to the corresponding application or account relationship. Do not create a global flag like `person.isSubscriber` and use it across all applications, organizations, and privilege levels.

## 2. Four Commonly Confused Concepts

| Concept | Question to Answer | Example | What Cannot Yet Be Concluded |
|---|---|---|---|
| Registration application | How is this person requesting enrollment? | Application still missing evidence or pending review | That a fully usable account already exists |
| Subscriber identity/account record | Which subject is the service maintaining an account relationship with? | Account with a stable subject ID | That all self-declared information has been verified |
| Authenticator | How does a returning person prove control over the account? | Passkey, security key, password combined with another factor | That the person is automatically entitled to view all data |
| Entitlement | What is the subject allowed to do with which resources? | Reading one's own payroll slip | That the subject may view payroll slips for the entire company |

An email address can serve as both contact information and a sign-in username. However, email confirmation primarily demonstrates that the actor controlled the mailbox at the time of the check. It does not automatically prove real name, employment relationship, or authority to represent an organization.

Similarly, a successfully registered passkey shows that the system established an authentication mechanism. If that passkey was bound to the wrong record, the authentication mechanism may work technically while still letting someone else into the victim's account.

## 3. What Does Identity Proofing Clarify?

Identity proofing is the process of collecting and evaluating information to establish confidence that the applicant is indeed the person they claim to be within the scope required by the service.

This process can be broken down into three questions:

1. **Identity resolution:** Is there enough information to distinguish the subject to be enrolled within the relevant population?
2. **Evidence and attribute checking:** To what extent are the information or evidence valid, authentic, and trustworthy?
3. **Verifying the link to the registrant:** Is the applicant the person to whom the evidence refers?

For example, a set of information matching an HR record helps locate the right record, but is not enough to prove the person operating the session is that employee. Conversely, controlling a phone number does not guarantee that number belongs to the person named in the HR record.

Not every service needs to collect government IDs. A forum and an HR portal can have very different requirements. The goal is to collect and check sufficiently for the intended purpose while limiting unnecessary sensitive data.

### Three Independent Decision Layers

| Decision Layer | Question | Example |
|---|---|---|
| Identity proofing | Is there basis to trust the subject is who they claim to be? | Identity verified according to the appropriate process |
| Authentication | Does the accessing party prove control over the authenticator bound to the account? | Signing in with a registered passkey |
| Authorization | Given the subject, resource, and current context, is the action allowed? | Allowed to view personal profile but not export all HR data |

These three layers support one another without replacing one another. An applicant may authenticate into a limited onboarding session. A subscriber may sign in successfully yet have no permission to enter administrative functions. Enabling MFA also does not automatically raise confidence in a user's real name or real-world details.

## 4. From Applicant to Subscriber: A Sample Flow

The diagram below illustrates a service requiring verification before permitting normal account usage. State names are design examples, not mandatory state sets for every system.

```mermaid
flowchart TD
    A[Applicant starts registration] --> B[Create application and limited onboarding session]
    B --> C[Collect required information]
    C --> D[Check evidence and link to applicant]
    D --> E{Evaluation outcome}
    E -->|Needs supplement| C
    E -->|Needs manual handling| F[Review queue]
    F --> E
    E -->|Does not meet requirements| G[Close or reject application]
    E -->|Meets requirements| H[Complete enrollment and bind authenticator to right subject]
    H --> I[Subscriber has account per activation policy]
    I --> J[Evaluate permissions upon resource access]
```

### Step 1: Create the Registration Application and Limit the Initial Session

The system issues a random application ID, records progress, and establishes how the applicant returns to supplement information. The onboarding session is permitted only necessary actions such as viewing progress or supplementing data for that exact application.

If the system pre-created an account record, that record may remain in a pending-activation state. **The existence of a row in the `users` table is not enough to determine that enrollment is complete.**

Do not let this session inherit an `employee` group, data download rights, or business API access simply because the account already has an identifier.

### Step 2: Collect and Evaluate Information

The applicant is clearly informed what information must be provided and for what purpose. The system handles missing information, invalid formats, evidence failing requirements, or accessibility support needs.

A failed check may result from input errors, evidence quality, or an unsuitable process. Do not automatically interpret every failure as fraud. Acceptance, requests for supplementation, manual review routing, or rejection must have recorded reasons.

### Step 3: Bind the Right Applicant to the Record to Be Enrolled

The verification result must be bound to the right application ID, the right subject, and the right organizational scope. If an external verification service is used, the server side must verify the source of the result, correlation with the initiated request, integrity, expiration, and whether the result has already been consumed.

Do not trust a browser-supplied parameter like `verified=true`. Also do not attach a verification result to an account merely because the email address submitted by the browser matches an existing record.

### Step 4: Complete Enrollment and Bind the Authenticator

The exact sequence may differ across services: some register an authentication method early and activate it only after the application passes; others wait for the verification result before allowing registration. Regardless of sequence, the system must ensure:

- The authenticator belongs to the right enrollment process and is bound to the right subject.
- The verification result is accepted only when it satisfies the policy of that registration attempt.
- Critical steps cannot be skipped by the browser sending requests out of order.
- Completion is handled consistently when the user clicks again or requests are retried.

At the end of the flow, a stable internal subject identifier is required. Email addresses, phone numbers, and display names can change; they should not be the sole basis for linking all evidence, authenticators, and entitlements to a person.

### Step 5: Apply Activation and Access-Granting Policies

A new subscriber does not necessarily receive full permissions immediately. An employee portal may still need to confirm an active employment relationship; an administrative system may require an authorized approver for privileged access.

After completing enrollment, the onboarding session should be terminated or transitioned in a controlled manner. The account usage session must accurately reflect the new state, authentication requirements, and permission scope. Do not merely flip a flag in the browser and preserve all privileges of the previous session.

## 5. Designing States Without Collapsing Everything into `verified`

A single `verified` flag easily becomes ambiguous. It might be used to mean email confirmed, evidence checked, account enrolled, or MFA enabled. These meanings differ.

A more controllable design separates three state groups:

| Group | Example States | Meaning |
|---|---|---|
| Registration application | `DRAFT`, `EVIDENCE_PENDING`, `UNDER_REVIEW`, `ACCEPTED`, `REJECTED`, `CANCELLED` | Progress and outcome of the registration attempt |
| Account | `PENDING_ACTIVATION`, `ACTIVE`, `SUSPENDED`, `CLOSED` | Operational status of the account relationship |
| Authenticator | `PENDING_BINDING`, `ACTIVE`, `REVOKED` | Binding and usage status of the authentication factor |

The proofing result should store policy scope, decision timestamp, and decision reference separately. `ACCEPTED` in a low-requirement workflow does not automatically satisfy a higher-requirement workflow.

For a flow requiring proofing prior to activation, the business condition can be expressed as:

```text
Account can be activated when:
  the registration application has been accepted under the applicable policy
  AND that result belongs to the right application, subject, and organizational scope
  AND mandatory enrollment steps are complete
  AND an authenticator compliant with policy has been bound
  AND there is no suspension or activation block decision
```

This is a condition for a specific flow, not a rule forcing every service to verify real-world identity. For services allowing self-asserted information, enrollment policies and assurance information must accurately reflect that limitation.

### Minimal Data Example

The following example uses dummy data to illustrate relationships between records. This is not a mandatory token format or data model.

```json
{
  "applicationId": "app_demo_41",
  "subjectId": "sub_demo_83",
  "organizationId": "org_demo_7",
  "applicationStatus": "ACCEPTED",
  "proofingDecision": {
    "policyId": "employee-enrollment-v1",
    "decisionReference": "decision_demo_12",
    "decidedAt": "2026-01-15T08:30:00Z"
  },
  "accountStatus": "ACTIVE",
  "authenticatorBindings": [
    {
      "bindingId": "binding_demo_9",
      "type": "passkey",
      "status": "ACTIVE"
    }
  ]
}
```

There is no need to embed document photos, authentication secrets, or all personal details in a summary record like the above. Reference IDs allow linking to separately protected and access-controlled data sources. Even reference IDs must be protected when they can be used to join or look up personal data.

Business permissions are managed under the appropriate authorization model. Having `accountStatus` equal to `ACTIVE` is only one input to an access decision; it does not replace checks on roles, attributes, resource scope, or context.

## 6. End-to-End Example: New Employee Enrollment

Suppose a company has an internal portal for employees to read policies and view personal profiles.

### Initial Situation

HR has Lan's hiring record. The system sends an enrollment invitation to the registered contact address. The invitation has a scope and expiration period per policy.

Lan opens the invitation and confirms her information. At this point:

- The registration application exists.
- Lan is executing steps in the role of applicant.
- The system should not conclude that whoever opened the invitation is definitely the right employee based solely on having the link.

### When Verification Requirements Are Met

The checking process clarifies that the registrant links properly to the HR record needing an account. The system accepts the result, completes enrollment, and binds an authenticator to Lan's account.

Lan becomes a subscriber of the internal identity service. Lan's account has its own internal identifier, and initial permissions are computed based on employee policies and an active employment relationship.

When Lan views a personal profile, the system must still check that the target profile belongs to Lan. Lan completing proofing does not permit Lan to read colleagues' profiles.

### When Administrative Privileges Are Needed

Three months later, Lan is assigned to operate an application. Adding administrative privileges is a separate privilege management process: verifying business need, approval, time bounds if applicable, and authentication requirements for sensitive actions.

There is no need to automatically turn Lan into a new applicant for the entire system. If the new privilege requires a higher identity assurance level, the system can open a clearly scoped supplemental verification workflow. The elevation result and privilege-granting decision must still be managed separately.

### When Lan Leaves the Company

An identity verified in the past does not keep employee permissions alive forever. Permissions, sessions, tokens, and account links must be handled according to employment termination workflows and each system's scope.

The core takeaway is: **identity correctness, ability to sign in, and current permissions have different lifecycles**.

## 7. Cases That Commonly Cause Confusion

### 7.1. Re-Registering or Having Multiple Applications

An applicant may recreate an application due to abandonment, switching devices, or forgetting details. The system needs to detect potential duplicates, but should not automatically merge them just because two people share a name or two applications share contact info.

Linking or merging requires sufficient basis for both identity and account control. At the same time, lookup interfaces or error responses must avoid revealing whether another person is currently registering or already has an account.

### 7.2. Incomplete Application with a Pre-Existing Technical Account

Many products create a `user` record on the very first screen. This is an acceptable implementation choice if the server still properly restricts state and permissions.

Bugs emerge when business APIs only check "is there a user ID in the session" and then allow access. APIs must evaluate session type, account status, and resource policy rather than inferring permissions from record existence.

### 7.3. Subscriber Loses Their Authenticator

Losing a phone or security key does not automatically turn a subscriber back into an applicant for initial registration. This is first and foremost an account control recovery request.

Recovery flows may require re-verification or supplemental evidence, depending on risk level and prepared mechanisms. Recovery needs protection at least commensurate with the account: if an attacker only needs a name and email to bind a new key, all prior checks at enrollment can be effectively nullified.

After recovery, the system must handle old authenticators and related sessions or tokens per policy, and notify via an appropriate channel. Do not bind a new authenticator based solely on the requester providing publicly known information.

### 7.4. Signing In via SSO or Identity Federation

A person who is already a subscriber of an external identity provider does not automatically hold an account and permissions in every application using SSO.

An application receiving sign-in results must know who the provider is, which subject ID was confirmed, what trust level is usable, and what the local enrollment policy is. Automatic account creation on first sign-in is still an enrollment decision by the application.

In an OIDC deployment, the pair of issuer identifier and subject identifier—typically represented as `iss` and `sub`—is an important identity linking basis within the configured trust scope. Email should not be the sole basis for automatically binding an external identity to an existing privileged account. Fields in a token are meaningful only after the token has been validated per the protocol and application configuration.

### 7.5. Workload Identities

In this lesson, applicant and subscriber are used primarily for human enrollment workflows. Services, virtual machines, or automated jobs also require identities and permission lifecycles, but usually go through a workload identity provisioning flow with owners, runtime environments, and appropriate credential issuance mechanisms.

Do not copy verbatim a workflow requiring humans to present evidence onto workloads. The general principle still helps: identify the right subject before binding credentials and grant only permissions sufficient for the task.

## 8. Trust Boundaries and Typical Implementation Bugs

### 8.1. Trusting Browser-Declared Results

**Bug:** the UI sends `applicationStatus=ACCEPTED`, and the server updates the account to `ACTIVE`.

**Consequence:** an applicant can bypass the verification process by modifying the network request.

**Proper design:** the server decides state transitions from verified data and trusted result sources. The browser only requests execution of the next step; it does not decide that step's outcome.

### 8.2. Accepting Results from the Wrong Application or Organization

**Bug:** a valid verification result from application A is applied to application B, or a result from one organization is used to activate an account in another organization.

**Consequence:** the system verifies the right person yet provisions an account or permissions for a different subject.

**Proper design:** bind the result to the initial request, application ID, subject identifier, and organizational scope. When manual handling is required, support staff must also go through access controls and audit logging.

### 8.3. Duplicate Processing Creating Multiple Accounts or Duplicate Permissions

**Bug:** a callback is resent or two completion requests run concurrently, leading to multiple subscribers created for the same application or duplicated entitlement assignments.

**Consequence:** (and fix) — **Proper design:** the completion step must be idempotent within the application scope; data constraints and concurrency controls must prevent duplicate enrollment. Simply checking status and updating in two separate operations may be insufficient under concurrent requests.

### 8.4. Using Old Results to Satisfy New Requirements

**Bug:** a previous acceptance is always treated as sufficient for every subsequent transaction and change.

**Proper design:** store policy, scope, and decision timestamp information. Whether re-verification or supplementation is needed must be based on current requirements and risk events, not just a long-standing `verified=true` flag.

### 8.5. Collecting and Storing Data Beyond Necessity

**Bug:** every application retains copies of evidence and writes sensitive data to logs for troubleshooting convenience.

**Consequence:** expands the exposure surface and number of people able to access identity data.

**Proper design:** limit collected data by purpose; separate the evidence store from the account store; control access, retention periods, and deletion per applicable policy. Business applications usually only need sufficient results or attributes instead of raw evidence.

## 9. Auditing Role Transitions

An audit event sequence must be sufficient to answer:

- Which application was opened, accepted, or rejected?
- Which person or service made that decision, and under which policy?
- Which subject and organization did the result apply to?
- Which authenticator was bound or revoked, and at what time?
- When was the account activated, suspended, or closed?
- Were there any manual decisions or exceptions requiring tracing?

Example of an audit event that can be stored:

```json
{
  "eventType": "ENROLLMENT_COMPLETED",
  "applicationId": "app_demo_41",
  "subjectId": "sub_demo_83",
  "organizationId": "org_demo_7",
  "actorType": "SERVICE",
  "actorId": "enrollment-service",
  "policyId": "employee-enrollment-v1",
  "decisionReference": "decision_demo_12",
  "occurredAt": "2026-01-15T08:35:00Z",
  "correlationId": "corr_demo_58"
}
```

This event does not need to contain passwords, OTP codes, secret keys, evidence photos, or raw identifying information. Logs themselves must also have read controls, integrity protection, and appropriate retention periods. Logging alone does not prevent mis-provisioning; logs help detect and investigate when paired with proper enforcement controls.

## 10. Applying the Principle of Least Privilege

The principle of least privilege applies to applicants, subscribers, and process operators alike:

| Subject | Reasonable Permission Scope | Permissions to Avoid Granting by Default |
|---|---|---|
| Applicant | View progress and supplement data in their own exact application | Business APIs belonging to activated accounts |
| New subscriber | Basic functions permitted by policy | Administration, bulk data export, or permissions of other organizations |
| Application reviewer | Applications and data needed for assigned tasks | Modifying business entitlements or impersonating user sessions arbitrarily |
| Enrollment service | Transition states and bind links per allowed workflows | Permission to modify all account data and all roles in the system |

RBAC can express permissions by roles, such as employee or application approver. ABAC can add conditions by attributes such as organization, employment status, assurance level requirements, and access context. Regardless of the model used, subscriber status should not become an "all-access pass" to every resource.

An easy-to-apply design principle is: **enrollment results establish the basis for subject identification; access policies decide which actions are allowed at the current time**.

## 11. Self-Check

### Scenario 1: Email Confirmed

A person creates a password and clicks an email confirmation link. The service still needs to verify the link to an employee record before activation. What role is that person in?

**Suggested answer:** for this workflow, that person is still an applicant. Email control does not by itself complete the verification and enrollment requirements of the employee portal.

### Scenario 2: Enrolled Without Administrative Permissions

A subscriber signs in successfully with MFA but is denied when opening the administration page. Is there a contradiction?

**Suggested answer:** no. Enrollment and authentication do not automatically grant administrative roles. Access permissions must be evaluated independently according to policy.

### Scenario 3: Verification Result Succeeded

The verification service returns success, but the result relates to a different application than the one requesting activation. Should it proceed?

**Suggested answer:** no. The result must be bound to the right request and the right subject. "Success" on another application does not satisfy the conditions of the current application.

### Scenario 4: Subscriber Loses Security Key

A user has used their account for several months and now loses their key. Is simply creating a new registration and auto-merging by email appropriate?

**Suggested answer:** no. They must go through a controlled recovery workflow to prove authority to continue managing the account and bind a new authenticator. Auto-merging by email can create an account takeover path.

## 12. Key Takeaways

- An applicant is a person in the process of applying for enrollment; a subscriber is a person who has an enrollment relationship with an identity service provider.
- A subscriber relationship does not by itself indicate to what level real-world identity was verified.
- Registration applications, account statuses, authenticators, and entitlements must maintain distinct meanings.
- Proofing results must be bound to the right application and subject; the server is responsible for controlling state transitions.
- Completing enrollment does not mean receiving all permissions. Permissions continue to change across the lifecycle and usage needs.
- Account recovery, identity federation, and assurance elevation must all protect continuity between the right person, the right account, and the right authenticator.
