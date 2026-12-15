# In-Person Proofing: Direct In-Person Identity Verification

## 1. What Does Being Present in Person Help Verify?

**In-person proofing** is an identity verification process involving the direct physical presence of the person needing verification and personnel entrusted by the organization to execute it. In this lesson, both parties meet at the same physical location; remote video processes must be designed and evaluated separately.

The verifier can inspect evidence using accepted methods, observe the person present, execute necessary checks, and record results. This workflow is useful when resolving applications hard to handle automatically, inspecting evidence directly, or supporting a high-impact scenario.

However, appearing at a counter does not automatically prove identity. Someone can bring invalid documents, use another person's genuine document, or cause staff to link the result to the wrong account. Staff can also make mistakes, be influenced, or abuse privileges.

Therefore, the goal of in-person proofing is to produce a controlled chain of evidence:

```text
Person present
  → evidence checked per policy
  → identity properly resolved and verified
  → result bound to the exact application
  → account and authentication factor linked in a controlled manner
```

In an IAM platform, this chain forms the foundation for account provisioning, MFA registration, access recovery, and privilege management. It must connect to account lifecycles and the principle of least privilege; a good verification result does not mean that person is granted all access permissions.

## 2. Distinguishing Conclusions Within a Verification Session

An in-person appointment typically involves multiple steps. Do not collapse them into a single "verified" button without knowing what staff actually checked.

| Step or Concept | Question to Answer | What Must Not Be Inferred Automatically |
|---|---|---|
| Application intake | Which request is the visitor executing? | Having an appointment or application ID means the subject is proven |
| Identity resolution | Can the claimed identity be distinguished within required scope? | Two people sharing a name or address are the same identity |
| Evidence validation | Does the evidence meet requirements for source, authenticity, integrity, and status? | The person holding the evidence is its subject |
| Identity verification | Does the person present bind to the checked identity via an accepted method? | Being present and conversing automatically satisfies requirements |
| Enrollment and binding | Which account and authentication method is the result bound to? | It can bind to any account the user just recited |
| Authentication | Does the next login prove control over the authentication factor? | All identity attributes are re-checked on every login |
| Authorization | Which actions is the user allowed to perform? | Passing proofing grants administrative permissions |

For instance, a verifier may confirm a document belongs to an accepted type and passed mandatory checks. If the person present has not yet been verified as the right subject, the application remains incomplete. If verified yet bound to the wrong account, the entire IAM chain can still break.

The achieved assurance level depends on the overall policy, evidence, methods, personnel, and system controls. Do not self-assign an assurance level solely from the label "in-person".

## 3. Determining When an In-Person Workflow Is Needed

Situations suited for in-person proofing include:

- Onboarding personnel on-site when organizational policy mandates direct verification.
- Handling an application whose evidence does not suit automated channels yet has an accepted in-person checking method.
- Recovering a high-impact account when authentication factors are lost and policy mandates re-verification.
- Establishing initial identity for someone needing access to sensitive systems or privileges.
- Supporting users encountering barriers when using remote workflows.

The decision to use it must weigh evidence-checking capability, risk, operational cost, and accessibility. An in-person appointment can consume time and create additional data exposure risks at the counter if the organization prepares poorly.

Before opening the service, policy must specify:

1. Verification purpose and which identity or attributes must be proven.
2. Accepted evidence types, issuing sources, and checking methods.
3. How the person present is verified against the checked identity.
4. Conditions for routing to review, pausing, or rejecting.
5. Who may finalize applications, who may approve exceptions, and who grants permissions afterward.
6. How results bind to accounts, register authentication factors, and handle lifecycles.
7. Scope of data to retain, retention periods, and who may view it.

No single document list or evidence count fits every organization. Requirements must follow purpose and assurance models; never let multiple copies from the same source automatically substitute for stronger evidence.

## 4. Roles, Personnel, and Verification Environment

### 4.1. Clear Assignment of Responsibilities

A model can separate responsibilities as follows:

| Role | Primary Responsibility | Permission Limits |
|---|---|---|
| Intake staff | Guides visitors, identifies applications, and coordinates schedules | Does not conclude on their own that all specialized checks passed |
| Verification agent | Executes assigned steps; records rationale and results | Does not self-grant permissions outside business scope |
| Reviewer or supervisor | Resolves escalated applications; approves per policy | Does not erase audit trails or waive mandatory conditions arbitrarily |
| IAM service | Binds results, manages accounts, and registers factors per flow | Never trusts a client-declared flag instead of valid results |
| Business owner | Approves permissions or work relationships | Does not use business approval to replace missing verification steps |
| Audit or security ops | Reviews events and detects anomalies | Accesses only data matching their duty |

A small organization may assign one person multiple duties. Even then, boundaries, conflicts of interest, and cases requiring a second person must be defined. Staff should not finalize their own applications or self-approve exceptions directly benefiting themselves.

Staff need guidance on permitted evidence types, checking method limits, indicators needing specialist escalation, and how to assist users. Confident communication or a feeling that "this person looks trustworthy" does not replace technical criteria.

### 4.2. Protecting the Counter and Equipment

The verification location must prevent bystanders from seeing screens, overhearing sensitive info, or taking documents. Temporary paper records, printouts, and scans also need handling or destruction procedures.

Workstations used for verification should be managed, use individual staff accounts, enforce appropriate authentication, and restrict software or peripherals per policy. Never use shared accounts causing every conclusion to carry the name "front desk".

Measures to consider include:

- Locking sessions when staff step away and closing an application before serving the next visitor.
- Protecting connections to checking sources and IAM services.
- Never photographing documents with personal phones or sending them over out-of-policy messaging apps.
- Limiting temporary data cached on scanners, printers, and browsers.
- Never letting users operate directly inside staff sessions holding application-processing permissions.
- Logging access, result edits, and exception usage.

A workspace having security cameras does not automatically replace these controls. If recording or collecting supplemental data, the organization must define purpose, scope, protection, and retention periods; do not by default record every document or conversation.

## 5. End-to-End In-Person Verification Flow

```mermaid
flowchart TD
    A[Prepare requirements and policy] --> B[Intake person present]
    B --> C[Cross-check application and capture required evidence]
    C --> D[Resolve identity and check evidence]
    D --> E{Mandatory checks passed?}
    E -- Insufficient data --> F[Hold, supplement, or escalate for review]
    E -- Failed --> G[Reject per policy and record reason]
    E -- Passed --> H[Verify person present against identity]
    H --> I{Verification satisfies requirements?}
    I -- Inconclusive --> F
    I -- No --> G
    I -- Yes --> J[Record result and bind to exact application]
    J --> K[Link account and register authentication factor]
    K --> L[Approve and grant permissions in separate flow]
```

This is a conceptual model. A workflow may reorder certain operations, yet must never skip mandatory steps or treat reaching a later step as proof that an earlier step passed.

### Step 1: Pre-Appointment Preparation

Users receive guidance on purpose, accepted evidence, scheduling, and support options. Collect upfront only necessary data. Appointment codes help locate applications; they are not identity evidence and should not automatically grant privileges to whoever knows the code.

If an application was created from another channel, staff must know its status, policy version, and which evidence awaits inspection. Pre-entered user data still needs cross-checking when required by policy.

### Step 2: Intake and Binding to the Right Application

At the counter, staff identify the active request using proper procedures. Avoid confusing two applications with similar names or using the record of the visitor who just left the counter.

Before viewing or capturing sensitive info, staff explain the steps required and data used per procedure. Companions may assist communication, yet their presence or assertions do not replace evidence about the person needing verification.

### Step 3: Checking Evidence

Staff and systems execute checks designated for that evidence type: issuing source, authenticity, integrity, data fields, and status when required. Never mark passed merely from having glanced at a document.

### Step 4: Verifying the Person Present

Use a policy-accepted method to evaluate the link between the person present and the checked identity. Results must be grounded within the method's scope, with a path for handling inconclusive cases.

### Step 5: Traceable Conclusions

Record checks performed, results, assigned staff, timestamps, and applicable policy. If mandatory checks remain unfinished, the application must hold the corresponding status.

### Step 6: Account and Authentication Factor Binding

Results are transferred via trusted mechanisms to enrollment or recovery workflows. The target account, authentication factor, and recipient must be linked accurately; never complete by copying a success code onto an arbitrary record.

### Step 7: Permission Granting and Notification

Permissions are granted per business approvals, roles, attributes, and appropriate time bounds. Notify outcomes or account changes through workflow-defined channels; notifications must not expose full sensitive evidence.

## 6. Checking Evidence During an In-Person Appointment

### 6.1. Originals, Copies, and Electronic Evidence

Staff must know which types policy accepts. A photocopy does not provide the same inspection capabilities as an original document; photos on a phone also do not automatically equate to verifiable electronic evidence.

For electronic evidence, checks may rely on signatures, issuing sources, or trusted data delivery mechanisms. Staff should not merely look at a "verified" checkmark in a screenshot and treat it as their own system's result.

Similarly, readable QR codes or barcodes do not automatically prove a document is real. If content needs signature verification or source cross-checking, execute that step. Do not automatically trust every URL printed on a document as an authoritative source.

### 6.2. Cross-Checking Attributes and Resolving Differences

Accented names, name order, abbreviations, or changed names may differ across sources. Dates and characters on documents can also be misread. Keep source values and apply defined comparison rules.

Do not automatically merge two accounts just because names match. Emails, phone numbers, or addresses can change, be shared, or be reassigned. If needing to locate an old record, use appropriate resolution and account-linking workflows.

When a source finds no record, consider coverage and data quality. When a source fails to respond, that is an unfinished check state—not proof that the application is valid or the user is committing fraud.

### 6.3. Source Independence

A badge, a printout, and an email might all copy the same user self-declared data. Document count does not make them independent confirmations.

Authoritative sources must be designated for the exact attributes. A department's confirmation can prove work relationships within its management scope; it does not automatically attest to all personal details outside that scope.

## 7. Verifying the Person Present and Limits of Observation

When evidence carries a photo and policy allows, staff can compare the person present against the photo using trained procedures. This is an error-prone method needing controls, not absolute proof.

Lighting, photo quality, age of the photo, appearance changes, and verifier skill all affect outcomes. Do not use assumptions about voice, attire, confidence, or demographics as substitutes for identity checks.

When inconclusive, escalate to permitted methods or reviewers instead of pressuring staff to pick "passed" or immediately flag fraud.

### Live Interviews Do Not Replace Evidence

Interviews can help clarify conflicting info or application intent. However, answering full name, birth date, address, or personal history questions correctly does not automatically prove identity; that information may already be known to others.

Staff must never ask users to recite passwords, authenticator PINs, OTPs, or recovery codes to "prove they own the account". If enrollment includes secret actions, users must perform them in an appropriate channel and UI where staff never see those secrets.

### If Using Biometrics

Being present in person does not mean storing biometric templates is mandatory. If the organization uses matching technology, define purpose, capture quality, thresholds, uncertainty handling, alternatives, and data protection measures.

Do not treat a high match score as enough to skip evidence validation or account binding. Biometric data should also not become a login secret copied across many systems.

## 8. Binding: Where an Entire Session's Value Is Easily Lost

Suppose the person present was verified accurately, yet staff pick the wrong account on screen. As a result, a different account receives trusted identity status. This error occurs after domain checks, yet its impact remains severe.

A binding mechanism must protect at least these links:

- The result belongs to the exact proofing request and the exact resolved subject.
- The target account is selected through trustworthy workflows, not solely from a display name or address the user just recited.
- The result carries clear issuing source, expiration, and usage scope.
- Reuse, result tampering, or concurrent application to the wrong record is prevented.
- Authentication factors are registered for the right account and handed off under the exact control chain.

An electronic result can bind to a request ID, internal identifier, policy version, timestamp, and intended receiving service. The IAM service must verify the source and proper bindings before updating accounts. A `proofing_passed=true` string from a browser is insufficient for this decision.

The pseudocode below illustrates enrollment completion conditions, not complete integration code:

```text
complete_enrollment(request, result, target_account, authenticator):
    require trusted_result_source(result)
    require result.request_ref == request.reference
    require result.subject_ref == request.resolved_subject_ref
    require result.outcome == "PASSED"
    require result.is_within_accepted_validity
    require result.policy_satisfies(request.required_policy)
    require request.target_account_ref == target_account.reference
    require target_account.is_eligible_for_enrollment
    require authenticator.registration_belongs_to(request, target_account)

    atomically:
        require result.is_unused_for_this_binding
        bind_proofing_result(target_account, result)
        finalize_authenticator_registration(target_account, authenticator)
        mark_binding_completed(request, result)

    record_audit_event(request, result, target_account)
```

Implementations must handle controlled retries: if the system completed yet the response was lost, a retry must not bind another account or create extra permissions. Atomicity, replay prevention, and state recovery must be designed server-side.

### Authentication Factor Handoff

If issuing hardware security keys or authenticator devices, record the exact device, recipient, and registration status per policy. Handing over a physical device does not prove it was registered to the right account or that the user completed required steps.

If users register factors on personal devices, the process must bind to the exact verified request and valid channel. Prevent staff from accidentally registering a factor under their own control onto a user's account.

Shared counter computers should not become places storing personal authenticators for many people inside the same OS profile. Users need guidance on verifying registration status and reporting lost or revoked factors afterward.

## 9. End-to-End Example: Onboarding a New Employee

A company onboards a new employee named Minh at the office. The company has an HR system, a verification service, and IAM. Policy requires appropriate verification before activating a work account; administrative permissions must go through separate approval.

### Before the Appointment

The HR system creates a pending onboarding record with an internal ID and expected work relationship. Minh receives instructions and an appointment. The invitation letter defines tasks to perform; it is not treated as full proof that whoever carries the letter is Minh.

### At the Counter

Staff use individual accounts to open the right request. They inspect policy-accepted evidence and cross-check required attributes against suitable sources.

The system detects an old record with the same name. Staff do not merge accounts by name, instead routing to necessary resolution checks. The old record might belong to someone else or a prior employment relationship; both cases require handling per procedure.

After evidence passes, staff verify the person present using permitted methods. If a check remains inconclusive, Minh is guided on next steps; work permissions are not activated merely to clear the queue.

### Binding Identity to the Account

Results are sent to IAM, bound to the exact request and internal identifier. IAM verifies the target account remains eligible, then allows registering authentication methods through a controlled flow.

Minh performs her secret-handling steps. Staff do not record passwords or PINs in logs and do not retain Minh's recovery codes in the verification record.

### Granting Permissions

The account is activated per effective dates and work relationship status. Baseline roles are granted from approval workflows and trusted HR data; admin rights appear only when separate conditions are met.

If a manager requests admin rights right at the counter, verification staff must not use Minh's fresh proofing pass to bypass privilege management flows. Strong authentication, approvals, and time-bound grants may be needed later for sensitive operations.

### After the Appointment

Minh receives notification of the account and registered factors through appropriate channels. When Minh switches teams or leaves, permissions update or revoke per the work relationship lifecycle. Having met in person does not keep access permissions alive indefinitely.

## 10. Handling Exceptions and Inconclusive Cases

Counter situations do not always yield immediate conclusions. Distinguish missing data, policy non-compliance, and well-founded fraud indicators.

| Situation | Appropriate Design Handling | What to Avoid |
|---|---|---|
| Evidence not an accepted type | Explain requirements and offer approved alternatives | Accepting ad hoc because the user traveled far to the counter |
| Sources disagree on info | Check reading errors, legitimate changes, and escalate when needed | Editing origin data sources to force a match |
| Mandatory source unavailable | Hold application pending or use policy-compliant alternative method | Marking passed just to clear the queue |
| Cannot verify person against evidence with sufficient certainty | Switch to permitted methods or reviewers | Flagging fraud solely from intuition or appearance |
| User needs interpreter or accessibility support | Provide suitable assistance; keep verification accountability on exact subject | Letting the assistant become account owner or receive factors improperly |
| User lost all authentication factors | Execute recovery flow with separate verification and controls | Resetting solely based on physical presence or knowing account attributes |
| Suspected coercion or risk at counter | Pause and escalate per organizational safety and ops workflows | Proceeding mechanically just because data fields matched |

An approved exception needs a rationale, decider, and application scope. If an alternative fails mandatory requirements, treat it as a policy exception or incomplete—rather than silently equating it to the same assurance level.

Do not let emergency support become a master key bypassing workflows. If an emergency access mechanism exists, it needs separate scope, expiration, monitoring, and review; proofing status must still accurately reflect what occurred.

## 11. Risks of Fraud, Errors, and Insider Abuse

| Risk | Impact | Design Control |
|---|---|---|
| Using invalid evidence | Establishes false identity foundation | Check per evidence type, trusted sources, and required status |
| Using someone else's genuine document | Binds account to wrong person | Verify person present separately from validation step |
| Choosing wrong target account or swapping intentionally | Good result applies to different account | Bind request, subject, and account; verify server-side |
| Staff skipping steps under queue pressure | Reduces actual assurance level | UI enforcing per-check outputs, training, and proper monitoring |
| Staff account compromised | Creates or alters invalid results | Strong auth, least privilege, workstation protection, and event monitoring |
| Staff collusion or privilege abuse | Approving out-of-policy applications | Separation of duties, risk-based independent reviews, and tamper-evident trails |
| Result reused out of scope | One record unlocks multiple accounts or actions | Limit audience, expiration, scope, and consumption state |
| Data leak at counter | Documents or attributes copied | Protect space, equipment, storage, and channels |

Controls must work together. For example, staff training does not replace server-side account-binding checks; protecting result signatures also fails if staff enter the wrong subject without detection mechanisms.

When a staff member or workstation is discovered compromised, systems must locate affected applications for re-evaluation. Do not automatically conclude all users in that scope committed fraud, yet do not ignore the possibility that verification outcomes were tainted.

## 12. Logs, Operational Evidence, and Privacy

A sufficient record must explain which application was processed, who executed it, under which policy, which checks passed, and what the next step is. The goal is not storing as much personal data as possible.

Example below uses dummy references only:

```json
{
  "proofing_request_ref": "request-example-009",
  "subject_ref": "subject-example-A",
  "channel": "IN_PERSON",
  "site_ref": "site-example-1",
  "agent_ref": "agent-example-7",
  "policy_version": "proofing-policy-example-v1",
  "outcome": "PASSED",
  "checks": {
    "identity_resolution": "PASSED",
    "evidence_validation": "PASSED",
    "holder_verification": "PASSED"
  },
  "evidence_ref": "evidence-example-3",
  "binding_state": "PENDING"
}
```

In real deployments, timestamps, transaction references, and check details aligned with audit requirements are needed. `PASSED` here indicates only that the proofing portion passed; `binding_state` remains `PENDING`, so one must not infer the account is ready for use.

Data management principles include:

- Collect only attributes and copies genuinely needed for the defined purpose.
- Never write passwords, OTPs, PINs, recovery codes, or access tokens into records.
- Separate sensitive evidence from routine application logs; use references when possible.
- Restrict who may view photos, edit results, and approve exceptions.
- Log record access and changes, including overturning conclusions after appeals.
- Define retention periods and data handling across workstations, copies, and connected systems.
- Never unilaterally use collected documents or photos for model training, testing, or sharing outside defined scope.

Logs must be protected from unauthorized edits or deletion via appropriate mechanisms. When legitimate corrections happen, retain trails of prior conclusions and change rationales rather than pretending the old decision never existed.

## 13. Integrating with Sessions, SSO, and IAM Lifecycle

### Proofing Results and Login Proof Are Two Separate Layers

After in-person proofing, users still need appropriate authentication methods for each access attempt. Past proofing does not replace MFA for sensitive operations today, nor prove the current session has not been hijacked.

In SSO or identity federation, applications can receive proofing-related results or attributes via agreed mechanisms. Applications must know which issuer is trusted, what claims mean, and when checks occurred.

Do not infer "in-person verified" from a verified-email claim or login authentication method. Also do not place document photos or full proofing dossiers into tokens distributed to multiple applications.

### Changes and Revocation Must Still Take Effect

A verified identity may bind to an account that is later suspended, a factor lost, or a work relationship ended. Systems must enforce these states across account, session, token, and permission lifecycles.

If recovering at the counter, evaluate old factors and related sessions per policy. Resetting one authentication factor does not automatically guarantee all old access tokens or application sessions are invalidated immediately; revocation enforcement must be designed at relevant resources.

### Do Not Copy Human Models Verbatim to Workloads

An employee can appear in person to prove identity and hold authority to approve a workload. That does not prove a specific running process is a valid workload.

Workloads still need separate identities, trusted credential sources, environment bindings, and appropriate permission scopes. Approver accounts and service identities must maintain separate lifecycles and accountability.

## 14. Operations and Design Self-Check

### When Systems Fail

If connectivity to checking sources or IAM drops, maintain procedures keeping applications pending, tracking completed steps, and avoiding result mix-ups once service resumes. Never use uncontrolled paper notes as passing results applicable to arbitrary accounts.

If policy permits offline workflows, predefine which evidence can be checked, who decides, how data is protected, and how results sync. An unexecuted mandatory check must never be marked passed simply because staff met the user face-to-face.

When backlogs build up, the solution is resource allocation, rescheduling, or using accepted alternative channels. Time pressure does not automatically alter assurance requirements.

### Measuring Quality

Track handle times, escalation rates, inconclusive causes, binding errors, exception counts, and decisions changed after appeals. When reliable verification data exists, evaluate both legitimate users rejected and invalid applications accepted.

Do not evaluate staff solely on applications completed per hour. That metric can incentivize skipping checks. Also do not treat a counter escalating many applications to specialists as performing poorly if they handle more complex cases.

### Self-Check Scenarios

**1. A user has an appointment, a building badge, and a company email. Can proofing be skipped?**

Not automatically. Those items carry value only within the scope of checked policies and sources. You must know under what process they were issued, whether they depend on the same self-asserted info, and whether they satisfy the current application's requirements.

**2. Staff sees a valid document yet is unsure the visitor is the subject. May it be completed?**

Never mark the whole workflow passed while mandatory subject verification remains inconclusive. Use an alternative method or escalate to authorized reviewers.

**3. The session was sound, yet the user asks to bind the result to a different account. Can staff edit it directly upon verbal request?**

No. Target-account change requests must go through proper linking workflows. Binding is part of the assurance chain, not an arbitrary data-entry tweak after meeting face-to-face.

**4. Checking sources fail, yet a manager demands activating the account on time for work. Can the check be marked passed?**

No. Status must reflect that checking could not finish. If policy permits restricted access or exceptions, execute strictly within scope and record separately without falsifying proofing results.

**5. A user previously proofed in person and just re-registered MFA at the counter. Can permission checks be skipped when accessing sensitive data?**

No. Identity, authentication, and access permissions address different questions. APIs must still enforce RBAC/ABAC, session conditions, required assurance levels, and least privilege.

A well-designed in-person proofing workflow must always explain who was present, which evidence was inspected, which method bound that person to the identity, and how the result was bound to the account. The quality of this chain comes from verifiable, traceable controls—not merely from two people meeting face-to-face.
