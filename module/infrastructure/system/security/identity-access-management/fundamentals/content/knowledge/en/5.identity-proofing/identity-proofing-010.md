# Enrollment — Registering and Establishing Accounts in IAM

## 1. What Problem Does Enrollment Solve?

An organization already holds An's HR record and verified An is the person in that record. However, the IAM system still needs to resolve the next questions:

- Which account will represent An in the system?
- How does the system know the registered authentication method belongs to the exact onboarding process of the real An?
- When is the account permitted to operate?
- Which permissions can be granted, and which need separate approval?
- If the process is interrupted, which results are retained and which must be redone?

**Enrollment is the process of registering a subject into a service's identity domain, establishing a profile or account and the bindings needed for the subject to use the service per policy.** In the context of identity proofing, the focus is turning identity verification results into an account properly bound to the verified person, while establishing authentication methods for subsequent access.

One service may bundle several steps under "registration", while another separates proofing, enrollment, authenticator registration, and activation into distinct flows. What matters is clarifying responsibilities and transition conditions, rather than relying solely on screen or API names.

Enrollment does not mean every service must collect documents or know real-world identities. A forum using pseudonyms can enroll accounts without requiring real-world identity proofing. Conversely, an internal portal or privilege-granting system may require evidence of identity and organizational relationship before activating corresponding permissions.

## 2. Position of Enrollment in the IAM Lifecycle

### 2.1. Distinguishing Related Activities

| Activity | Primary Goal | Typical Outcome |
| --- | --- | --- |
| Registration | Receive participation request and initial data | A registration request or pending account |
| Identity proofing | Establish confidence regarding claimed person and identity evidence | Verification result with scope, source, and timestamp |
| Attribute verification | Verify specific attributes of the right subject | E.g., confirmed link to employee record |
| Enrollment | Establish account and links needed to use service per policy | Account bound to right subject, meeting enrollment conditions |
| Authenticator binding | Link authentication method to the right account | Security key, passkey, or other method validly registered |
| Activation | Transition account or usability from pending to operational | Account permitted to sign in or use defined functions |
| Provisioning | Create or update account, groups, and permissions in target systems | Target application receives required account and permissions |
| Authentication | Verify proof during an access attempt | A successful authentication per requirements |
| Authorization | Decide which actions are allowed on a resource | Allow or deny a specific request |

Steps may be organized differently across architectures. For instance, an enterprise pre-creates pending accounts before a start date, then finishes proofing and authenticator registration later. An account existing in a database does not mean enrollment is complete or that the account holds business access permissions.

### 2.2. What Enrollment Does Not Automatically Guarantee

Completing enrollment does not guarantee that the account stays safe forever, that the user remains employed, or that initial permissions remain appropriate. Post-enrollment still requires authentication, MFA when policy mandates, session protection, permission lifecycle management, and auditing.

Likewise, registering a strong authentication method does not fix a wrong link between an account and a person. If an attacker is allowed to bind their key to the account meant for An, subsequent logins may run very securely using the attacker's own key.

Therefore, the core goal is preserving the exact linkage chain:

```text
Verified person or subject
    → appropriate identity record
    → right account in right organization
    → right registered authentication method
    → access capability per policy
```

## 3. Objects Requiring Separate Management

A clear design should distinguish at least the following objects:

| Object | Role | Illustrative Example ID |
| --- | --- | --- |
| Internal subject | Represents person or entity in IAM domain | `usr_demo_0042` |
| Account | Profile used to participate in and access a system | `acct_demo_018` |
| Enrollment request | Tracks a specific enrollment attempt | `enr_demo_0097` |
| Proofing transaction | Tracks verification attempt and related outcomes | `prf_demo_027` |
| Authentication method | Factor or secret bound to the account | `authn_demo_011` |
| Provisioning request | Tracks pushing account and permissions to target systems | `prov_demo_063` |

The IDs above are dummy data for explanation. Real implementations do not need to use this exact ID structure.

One subject can hold multiple valid accounts across different scopes. One account may also go through multiple enrollment or additional authenticator registration requests over time. Do not use a single status field to represent the entire lifecycle of all those objects.

For example, an expired initial enrollment request does not necessarily mean the HR record is invalid. Similarly, enrollment completing at IAM while a target app awaits provisioning is a situation needing separate tracking—not hiding under a "everything is ready" message.

## 4. Entry Conditions and How Workflows Start

### 4.1. Three Common Starting Paths

**User self-registration:** the service receives a request from someone without an active account. Depending on purpose, the system verifies contact channels, verifies required attributes, or requires proofing before opening corresponding functions.

**Organization-invited onboarding:** the system creates a request tied to a known HR, partner, or member record. An invitation is a means to bring the recipient into the right flow; merely holding a link does not automatically prove the person is the intended subject.

**Provisioning from a managed source:** an HR source or admin system emits an event creating a pending account. This source can establish organizational affiliation, yet must still solve how to hand off and bind authentication methods to the right person.

### 4.2. Define Policy Before Collecting Data

Each flow must answer:

1. Who is eligible to join this identity domain?
2. Is identity proofing needed, or which attributes must be verified?
3. Results from which sources can be reused, and with what limitations?
4. Which authentication methods are accepted for the intended access capability?
5. When is the account activated, and when are permissions granted?
6. Who handles exceptions, failures, and info correction requests?

If requirements are unclear, implementations easily collect unnecessary data or grant permissions too early. Policy should derive from intended use and consequences of enrolling the wrong person.

## 5. Typical Enrollment Flow

```mermaid
flowchart TD
    A[Self-registration request or invitation] --> B[Create enrollment transaction server-side]
    B --> C[Identify subject, account, and organization]
    C --> D{Does policy require proofing?}
    D -->|Yes| E[Execute or verify suitable proofing result]
    E --> F{Meets requirements?}
    F -->|Insufficient| G[Supplement, review, or close per policy]
    F -->|Passed| H[Bind result to exact transaction and account]
    D -->|No| I[Record enrollment conditions satisfied]
    H --> J[Register and verify authentication method]
    I --> J
    J --> K[Establish suitable recovery capability]
    K --> L[Check completion conditions server-side]
    L --> M[Record completion and activate per policy]
    M --> N[Provision account and permitted entitlements]
    N --> O[Notify status and manage lifecycle]
```

This is an explanatory model, not a mandatory sequence for every product. An authentication method may be registered in a pending state before proofing completes, yet the system must preserve secure bindings and never allow using permissions requiring proofing before conditions pass.

### 5.1. Creating the Enrollment Request Server-Side

The system creates a transaction ID and stores state server-side. Context must specify the intended account or record, organization, applicable policy, and expiration conditions.

Never let the browser decide `subjectId`, `proofingPassed`, or completion status. Data sent by the browser is only input needing verification. If a pending account exists, that account's permissions should suffice to complete the process and be restricted by purpose.

### 5.2. Identifying the Right Subject and Record

The system links requests to appropriate records using explicit identifiers and provenance. Never auto-merge two people simply because they share a name or email.

In multi-tenant environments, every binding must preserve organizational boundaries. The same email address or record ID across two sources does not automatically prove it is the same identity or the same access relationship.

If a potentially existing account is detected, provide a controlled sign-in, recovery, or account-linking path. Creating duplicate accounts and auto-merging later can corrupt identity and permission bindings.

### 5.3. Receiving Identity Proofing Results

Proofing results must come from an accepted source and be reconciled server-side. Verify the result belongs to the exact transaction, exact subject, exact scope, and satisfies the current policy.

A "success" response from a provider is insufficient if the application does not know for whom it succeeded. Similarly, an earlier result may fail new requirements if verification scope differs or related conditions changed.

When results require review, the account retains appropriate status and restrictions. Operators should not bypass conditions through an arbitrary flag edit lacking rationale or audit trails.

### 5.4. Registering Authentication Methods

The system runs an appropriate authenticator registration flow and binds the outcome to the exact account of the exact transaction. A participant passing identity verification does not automatically guarantee the next authentication method is also under their control.

For example, a shared device, swapped session, or faulty handoff could bind someone else's key to An's account. Designs must protect continuity between proofing, the pending account, and the authenticator registration transaction.

Do not treat a UI message saying "MFA added" as sufficient proof. The server needs corresponding registration flow states and check results. For active accounts, adding or replacing authenticators is a sensitive change requiring appropriate authentication or verification per policy.

### 5.5. Completing and Transitioning to Use

Before recording completion, the system re-checks required conditions: transaction status, proofing result when required, account binding, and authentication method.

A temporary registration session should not automatically become a fully privileged session simply because the browser navigated to the final page. If transitioning into an operational session, create or elevate the session through server-side checks, and handle session identifiers properly to avoid preserving a fixed or mispurposed session.

Completing enrollment and granting permissions are related yet separable decisions. An account eligible to sign in may still lack approval to view projects or perform admin operations.

## 6. Protecting Initial Authenticator Setup

### 6.1. The Initial Trust Problem

At initial enrollment, the user may not yet have a trusted authentication method. The system must build the initial link from an invitation, evidence, live interaction, or an already established trust relationship.

This creates an important boundary: a factor freshly declared by an unverified person cannot be used on its own to prove all conditions of that same enrollment process.

For example, someone enters an email, receives a code via email, and registers MFA. That result may suffice for an account needing only mailbox control, yet is insufficient to conclude the person is employee An or eligible for admin rights.

### 6.2. Each Method Has Different Storage and Checking Rules

| Illustrative Method | What Must Be Clarified at Enrollment | System-Side Data to Protect |
| --- | --- | --- |
| Password | How it is set, policy-checked, and bound to exact account | Password hash via appropriate mechanism; never store plaintext passwords |
| Passkey or security key | Registration output verified in right context and bound to intended account | Credential record and associated public key; private key is never sent to server in corresponding registration flow |
| Authenticator app based on shared secret | Secret issued to right person and usable by them | Shared secret protected at rest and in access |
| Recovery codes | Issuance, handoff, storage, and consumption rules per policy | Code verification data and consumed state; avoid logging plaintext codes |

This table lists design points only, not replacing implementation specs for each method. Never apply one storage pattern across all credential types: public keys, password hashes, and shared secrets differ fundamentally.

### 6.3. MFA Must Be Set Up for the Right Person

If policy requires MFA, specify which factors and usage actually meet requirements rather than counting screens or entered codes. Two steps relying entirely on the same secret do not automatically become two independent factors.

MFA registered for the wrong account still protects access to the wrong account. Enrollment quality and authentication quality must be evaluated together.

## 7. States, Expiration, and Invariants That Must Not Break

### 7.1. Illustrative State Model

| Request Status | Meaning | Appropriate Behavior |
| --- | --- | --- |
| `initiated` | Enrollment transaction created | Allow only appropriate initial steps |
| `proofing_pending` | Lacks proofing result meeting requirements | Do not open access depending on proofing |
| `binding_pending` | Lacks authentication method meeting policy | Continue registration within protected context |
| `ready` | Required conditions present, awaiting completion | Server re-checks and records state transition |
| `completed` | Enrollment completed per policy | Activate and provision within permitted scope |
| `expired` | Transaction no longer valid to continue | Restart or recover flow per policy; re-check related data |
| `rejected` | Failed conditions and request terminated | Do not grant permissions depending on this result |
| `cancelled` | Request cancelled | Do not accept late results for activation |

Not every system needs all states above. Where policy does not require proofing, the flow can skip proofing-pending states based on server-side decisions—not user-supplied parameters.

### 7.2. Critical Invariants

A completed enrollment must uphold policy-defined conditions:

1. The account belongs to the right subject and right organization.
2. Required proofing results have proper source, scope, and level.
3. Bound authentication methods belong to the exact transaction and intended account.
4. The transaction is unexpired, uncancelled, and not misused out of purpose.
5. Completion does not automatically grant extra permissions outside policy or approvals.
6. Outcomes can be reconciled via required audit trails.

A user reopening an old page or resending a request must not break these invariants. UI-only checks are insufficient because servers can receive requests directly or out of order.

### 7.3. Retried Requests and Concurrency Handling

Users can click complete twice, networks can retry requests, and proofing services can send duplicate notifications. Systems must allow safe retries without creating duplicate accounts, extra factor bindings, or unintended duplicate privileges.

Within a local data store, state transitions can be guarded by conditional updates or proper transactions. If provisioning to other systems, do not assume a local database transaction covers target systems as well.

One structural pattern writes completion status and an event to publish inside the same local transaction. Event publishers and consumers handle redelivery using stable identifiers. This supports consistency, yet still requires tracking failures, retries, and reconciliation at target systems.

The pseudocode below illustrates only the check points of completion:

```text
completeEnrollment(request):
    context = resolveAuthorizedEnrollmentContextOnServer(request)
    if context is missing:
        return REJECT

    begin local database transaction
    enrollment = loadAndProtectEnrollmentState(context.enrollmentId)

    if enrollment.status == "completed":
        return existingResultForThisAuthorizedContext

    require enrollment is not expired, cancelled or rejected
    require enrollment matches context.subject and context.organization
    require proofingRequirementsSatisfied(enrollment)
    require authenticatorBindingRequirementsSatisfied(enrollment)
    require activationConditionsSatisfied(enrollment)

    set enrollment.status = "completed"
    update local account activation state according to policy
    save completion event in local outbox
    commit local database transaction

    return completionResult
```

The branch returning existing results must still stay within a context authorized to access that transaction. Pseudocode omits error handling, locking, and protocol details; do not copy it as a complete implementation.

## 8. Invitations and Cross-Step Handoffs

### 8.1. Invitations Are Part of the Control Chain

An invitation should be managed with defined purpose and scope. Commonly needed elements include:

- Corresponding request identifier and intended account or record.
- Organizational scope and usage purpose.
- Expiration, consumption status, and revocation mechanism when needed.
- Protection of invite codes from guessing, log leaks, or appearing unnecessarily.
- Retry limits and handling when users receive multiple invitations.

Even a properly issued invitation can be forwarded or read by someone else. When consequences of misidentification are high, require appropriate supplemental verification instead of treating possession of an invite code as full identity proof.

### 8.2. Proofing Results Must Return to the Right Place

Suppose An finishes proofing on a separate service. Returning to IAM, the app must not take a `passed=true` and `accountId` pair from the browser and activate that account.

The server must match the initiated transaction and verify responses per the integration mechanism. Results must belong to the exact request, be unused/unreplayed, and satisfy current policy. A success message arriving after a request is cancelled must not resurrect that request.

### 8.3. QR Codes or Continuation Links Do Not Replace Subject Links

Some flows bridge desktop and phone via QR codes or links. This channel can aid UX yet still needs binding to the right transaction and control over who may continue.

Do not assume the person holding the phone is definitely the person who started on desktop, or that whoever completes one step owns the entire account. Replace such assumptions with explicit checks designed into the flow.

## 9. End-to-End Example: New Employee Enrollment

### 9.1. Context and Requirements

Minh Sơn enterprise onboards An to work on project Phoenix. HR holds a record with a stable identifier. Illustrative policy requires completing verification of the account recipient, registering an org-compliant authentication method, and approving project membership before opening Phoenix documents.

### 9.2. Creating a Pending Account

An event from HR creates a pending account and an enrollment request bound to An's record. This account lacks permission to read project documents yet. If sending an invitation, the system binds it to that exact request.

The HR record existing indicates a recorded relationship, yet does not resolve whether the person claiming the account is truly An.

### 9.3. Verifying and Binding Authentication Methods

An completes verification per the organization's onboarding workflow. IAM receives results from an accepted source, reconciling against the active account and request. An then registers an authentication method on her device through a protected flow.

The server records registration results and allows transitioning to completion only when conditions satisfy policy. If An pauses midway, the system preserves appropriate status without opening permissions for partial completion.

### 9.4. Activation and Least-Privilege Provisioning

Enrollment finishes and the account activates per policy. The system emits a provisioning request to the internal portal. Permission to view Phoenix is granted only after membership or corresponding approval exists.

An's account does not automatically become an administrator for passing proofing or registering MFA. Special privileges require separate approval workflows and conditions.

### 9.5. Handling a Failed Provisioning Attempt

Suppose IAM completed enrollment yet the internal portal temporarily fails to receive the provisioning request. The system should show the account enrolled while the target app remains pending, and retry in a controlled manner.

Do not force An to repeat all proofing merely because delivering a provisioning request failed. Also do not report permissions ready before the target system successfully creates or updates the account. Separating states helps handle the exact root cause.

### 9.6. After Day One

When An switches projects, permissions update from new relationships and policies. When An leaves, the system revokes access across account lifecycles and target systems.

Enrollment outcomes are a historical milestone, not grounds for retaining permissions forever. If needing to register extra authentication methods or recover the account, those flows must preserve linkage to the right An.

## 10. SSO, Identity Federation, and Just-in-Time Provisioning

An application can create internal accounts on a user's first SSO sign-in. This pattern is often called just-in-time provisioning. It can be part of an enrollment flow, yet is safe only when intake conditions are clearly defined.

Applications must check whether the issuer is accepted, how external subjects map, which organization is being joined, and which attributes may grant permissions. Do not treat everyone signing in successfully from any source as eligible for organizational membership.

In OIDC, subject identifiers must be interpreted within issuer context. Never link an old account to a new one solely on matching emails. Linking requires proper workflows to avoid handing an old account's permissions to the wrong person.

Validated tokens support protocol trust in the response, yet do not indicate what level of real-world proofing the user underwent. OAuth/OIDC and SSO do not replace an application's enrollment policies, attribute verification, or permission approvals.

Where IAM and applications hold separate states, assign responsibility for activating, disabling, and updating relationships. Creating an account on first login does not ensure that account gets revoked on time later.

## 11. Recovery, Cancellation, and Exception Paths

### 11.1. Recovery Must Not Break Established Links

Enrollment can establish an account bound to the right person, yet weak recovery paths can still let others seize the account. Define handoff and protection of recovery info in the initial design.

Not every recovery requires redoing full proofing. Systems need to know which evidence or methods remain trustworthy, when re-verification is needed, and who holds authority to handle it. Changing authentication methods via support should not rely solely on easily found info or an unchecked request.

### 11.2. Cancelling Incomplete Requests

Users may abandon flows, organizations may cancel onboarding, or mis-linked records may be discovered. Upon cancellation, handle invitations, pending transactions, temporary authentication methods, and related limited permissions per policy.

Late-arriving results must not reactivate cancelled requests. Data collected in incomplete requests also needs retention periods and policy-compliant deletion, never held forever merely because the user stopped short of the final step.

### 11.3. Supporting Legitimate Users

Users may lack suitable devices, hit document processing errors, or be unable to use a given registration method. Support paths should help them finish using accepted, controlled alternatives.

Exceptions must record deciders, reasons, scope, and conditions. Sensitive cases may require independent approval. Never turn support UIs into places for arbitrarily flipping "proofed" or "MFA registered" flags.

## 12. Common Risks and Control Points

| Risk or Mistake | Consequence | Control Point |
| --- | --- | --- |
| Treating invitations as sole identity proof in all cases | Anyone holding the invitation may claim the wrong account | Define supplemental evidence and checks per risk |
| Accepting completion status directly from browser | Bypassing steps or tampering with results | Manage state and check conditions server-side |
| Binding proofing results by caller-selected `accountId` | One person's result gets used for another's account | Reconcile stored transaction, subject, and scope |
| Focusing only on proofing while neglecting authenticator registration | Someone else's key or secret binds to the account | Protect continuity and outcomes of the binding flow |
| Skipping organization checks in multi-tenant systems | Accounts or permissions attach to wrong organization | Enforce tenant boundaries in all linking steps |
| Activating business permissions too early | Pending accounts access unauthorized data | Restrict pending-state permissions and enforce at access points |
| Ignoring duplicate or concurrent requests | Unintended account creation, linking, or duplicate privileges | Controlled state transitions and safe retries |
| Preserving temporary sessions unchanged upon elevation | Unsuitable sessions become privileged operational sessions | Check session transitions and protect session IDs |
| Failing to track target-system failures | Reports complete while account or access is unready | Separate enrollment and provisioning states; reconcile results |
| Support paths weaker than required conditions | Impersonators bypass entire primary flow | Control exceptions and audit decisions |

Control points must work together. Shortening invite lifetimes alone cannot fix wrong-account binding; enabling MFA alone cannot fix premature permission grants.

## 13. Data, Auditing, and Operational Quality

### 13.1. Retain Only Necessary Data

Enrollment needs enough info to operate and reconcile, yet need not copy all evidence into every system. Target applications may need only subject IDs, operational status, and policy-relevant attributes.

Never log passwords, invite codes, OTPs, recovery codes, or authenticator registration secrets. For identity documents and sensitive data, separate evidence access permissions from workflow-status viewing permissions.

Users should understand what info is needed, each step's purpose, and how to obtain support. When errors occur, notices should suffice to proceed without disclosing others' records or account statuses.

### 13.2. What Needs Reconciliation

Audit trails should enable determining:

- Which enrollment request belongs to which subject, account, and organization.
- Which policy and proofing results were used.
- Which authentication methods were registered, changed, or revoked, and when.
- Who or which service transitioned states, approved exceptions, or activated the account.
- Which permissions and provisioning requests resulted from completion.
- Whether target systems applied changes successfully or still failed.

References and transaction IDs support investigation, yet audit records should not contain secrets or become full copies of personal files.

### 13.3. Operational Indicators

Useful indicators include step-by-step completion rates, drop-off rates, review wait times, expired request counts, authenticator binding errors, confirmed mis-bindings, and provisioning latency to target apps.

High completion rates alone do not prove the flow is secure. They may reflect great UX or conditions easily bypassed. Conversely, many legitimate users getting stuck signals needing to review accessibility, integration quality, and support flows.

## 14. Design Review Questions

When reviewing or building an enrollment flow, try answering these questions:

1. When is the account created and what permissions does the pending state hold?
2. By what mechanism do proofing results bind to the account and organization?
3. What prevents someone else's authenticator from binding to a verified account?
4. What conditions does the server rely on to mark completion?
5. How are duplicate requests, late results, or expired transactions handled?
6. Is account activation separated from entitlement approval and target-app provisioning?
7. When a step fails, what status does the user see and how can they proceed?
8. Who may handle exceptions, and where is decision evidence recorded?
9. Which data and secrets are retained, who may read them, and when are they deleted?
10. Do organizational affiliation changes and account recovery preserve the initial identity binding?

These questions target the bindings and conditions that a "registration successful" screen cannot prove on its own.

## 15. Key Takeaways

Enrollment brings a subject into a service's identity domain by establishing an account and the bindings needed for policy-compliant usage. In identity proofing contexts, the top priority is maintaining the exact link between the verified person, the account, and registered authentication methods.

A trustworthy flow requires server-side state, handoff controls, clear retry and failure handling, plus least-privilege activation and provisioning. Post-enrollment, systems must continue managing authentication, MFA, sessions, recovery, attribute changes, privilege revocation, and auditing across the identity lifecycle.
