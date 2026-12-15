# Identity activation: activating identities for the right person, conditions, and time

## 1. What is identity activation?

**Identity activation** is the step of transitioning an identity or account from a state that has been prepared—but not yet permitted for full use—to a state permitted to participate in defined activities within the system. This step must be based on conditions required by policy, not merely on the existence of an account record.

For example, the HR system creates a profile for Linh before her start date. IAM can prepare the account and send setup instructions, while not yet letting Linh access business applications. Once the effective time arrives, the HR relationship is confirmed, the recipient has been properly bound to the account, and authentication setup steps are complete, the system then permits use of the account according to policy.

In this lesson, activation is used in the sense of **activation within the identity lifecycle**. Specific state names, sequences, and conditions are design choices of each organization; there is no single state machine used identically by all IAM products.

In an identity and access management (IAM) platform, activation connects identity creation, proofing, authenticator binding, entitlement management, application provisioning, and session establishment. A good design helps legitimate users begin work on time while limiting premature access, activating the wrong person, or bypassing MFA.

After this lesson, learners can:

- Distinguish account activation from email verification, identity proofing, and authenticator activation.
- Identify conditions that must be verified before allowing account use.
- Design scoped invitation and setup session workflows.
- Handle expired invitations, HR changes, duplicate requests, and syncing to multiple applications.
- Explain why an active account does not imply permission to access every resource.

## 2. Concepts that should not be conflated

| Activity | Direct outcome | What cannot be inferred |
| --- | --- | --- |
| Identity creation | A record and internal identifier exist | Subject has received the account or is permitted to use it |
| Identity proofing | Evidence links the applicant to an identity at an assurance level | An employment relationship, business permissions, or suitable authenticator exist |
| Email verification | Proof of control over the receiving address at the time performed | Real-world identity has been fully proofed |
| Authenticator binding | An authenticator is bound to the right account | All activation and authorization conditions are complete |
| Identity/account activation | Policy permits transitioning to account use within a defined scope | All permissions exist or all target applications are ready |
| Provisioning | Account, attributes, or permissions are created/updated in a target system | User has received and completed the activation flow |
| Authentication | Subject proves control of a valid authenticator | Allowed to perform any action after login |
| Authorization | Decision permitting an action on a resource | Decisions for other resources are also permitted |

### 2.1. "Activation" in NIST SP 800-63B has a specific meaning

In NIST SP 800-63B-4 terminology, **activation** is providing an activation factor to enable use of a multi-factor authenticator. For example, a local PIN unlocking use of a key on a device is an activation secret; it is not the operation of transitioning an enterprise account state from pending to active.

Therefore, architectural documentation should state clearly whether it refers to account activation or authenticator activation. Entering a correct PIN once cannot replace the decision of whether an account is still permitted to operate. [Source: NIST SP 800-63B-4, Glossary](https://pages.nist.gov/800-63-4/sp800-63b/glossary/).

### 2.2. A valid email is not an entire identity

A syntactically valid address does not prove messages are received. Completing a verification link once can prove ability to access a mailbox, but does not by itself prove an employment relationship or real-world identity. For high-risk accounts, policy must define the required additional evidence and authentication.

OWASP recommends verifying email control before permitting account use in email-based flows, using cryptographically random, single-use, time-limited tokens. This is a control for the email relationship; it should not automatically be elevated to a higher IAL or AAL level. [Source: OWASP Email Validation and Verification Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html#email-ownership-verification).

## 3. What does activating an account permit?

Before designing an "Activate" button, define the scope of the decision:

- Does it permit starting authenticator setup or logging into applications?
- Does it allow entering the employee portal or production systems as well?
- Does it activate the root account at the IdP or a local account at an RP?
- Is it effective immediately or at an approved business timestamp?
- Which permissions are granted by default and which require separate requests?

Failing to clarify scope easily leads to an `active` flag having to represent too many things. For instance, Linh may be eligible to use the IdP while her account in a SaaS app is still pending creation. If the system stores only a single generic boolean, the screen might report success while the application still rejects access or lacks proper controls.

A clearer representation separates state dimensions. This is an illustrative model, not a standard schema:

| State dimension | Examples of needed data |
| --- | --- |
| Business condition | Contract or source record still valid, past start date |
| Subject binding confidence | Required proofing, verification, or identity linking steps completed |
| Authentication capability | Suitable authenticator bound, MFA requirements fulfilled |
| Lifecycle state | Pending, active, suspended, or terminated per internal model |
| Target application state | Not created, syncing, ready, or failed |
| Permissions and scope | Roles, groups, tenant, duration, and allowed resources |

During login or resource access, these dimensions work together. Success in one dimension should not be treated as proof that the remaining dimensions are satisfied.

## 4. Authoritative sources and binding the right subject

### 4.1. Where do business conditions come from?

For employees, data may come from the HR system. For contractors, it may be a contract record and sponsor. For self-registered customers, it may be a registration request verified according to service policy.

Each condition field must identify its accountable source. For instance, the frontend must not decide `employmentStatus = active` simply because a user checked a box. A mail service succeeding in delivery also holds no authority to confirm that the person is eligible for enterprise access.

### 4.2. Use stable identifiers to bind requests

Invitations must be bound to the exact internal account, tenant, and purpose. An email address is a contact channel or attribute; it can change, be mistyped, or be reassigned. Do not simply look up accounts by email and activate whichever record matches when the link is clicked.

In NIST's subscriber account model, the CSP maintains a unique identifier and a record of authenticators bound to the account. This provides a useful basis to avoid relying on contact attributes as the subject's entire identifier. [Source: NIST SP 800-63A-4, Section 5](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

If the user already has an identity at an external IdP, linking must be handled according to verified issuer and subject alongside organizational rules. Do not auto-merge accounts merely because an assertion's email matches an invitation. Activating the wrong link could hand the invitee's permissions to a different identity.

### 4.3. Effective timing must be expressed precisely

"Start date" must be translated into an explicit time condition: which source provides it, which timezone applies, and the exact instant access becomes permitted. If the user changes their browser timezone, the business condition must not shift accordingly.

An invitation may be sent before the start date for preparation, but policy must define what the user is allowed to do beforehand. Token expiration and permitted operational start time are two distinct conditions: an unexpired token does not mean the business relationship remains valid.

## 5. Activation completion conditions

A sample policy may require the following groups of conditions. The actual combination must match the subject type and service risk.

| Condition group | Example checks |
| --- | --- |
| Source and authority | Request from a trusted source; approver holds authority in the relevant tenant |
| Account binding | Right subject, right tenant, not duplicated or mis-bound |
| Current state | Onboarding not cancelled, suspended, or terminated |
| Business effectiveness | Permitted timestamp reached and relevant expiration not exceeded |
| Identity assurance | Proofing or required linking steps completed; accurate achieved level recorded |
| Authentication | Authenticator properly bound, meeting AAL/MFA policy |
| Recovery setup | Appropriate recovery option in place if required by policy |
| Initial permissions | Minimum permission set determined and approved per workflow |
| Application conditions | Mandatory dependencies ready or access properly restricted |

MFA does not automatically mean two devices or a password plus any type of code. Authenticator characteristics must be evaluated against policy. If an application requires strong authentication, it must not permit that function merely because an activation email was sent.

Per NIST, authenticator binding establishes the association between an authenticator and a subscriber account; the system needs to know authenticator characteristics to determine AAL compliance. Simply storing a UI-submitted `mfaEnabled = true` label does not prove that binding occurred. [Source: NIST SP 800-63B-4, Section 4.1](https://pages.nist.gov/800-63-4/sp800-63b/events/#authenticator-binding).

## 6. States and scoped setup sessions

### 6.1. Reference state machine

```mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Invited: Conditions allow sending invitation
    Invited --> Enrolling: Verify request and open setup session
    Enrolling --> Ready: Complete user steps
    Ready --> Active: Re-verify conditions and effectiveness
    Invited --> Cancelled: Cancel onboarding
    Enrolling --> Cancelled: No longer eligible
    Ready --> Cancelled: Request revoked
    Active --> Suspended: Temporarily suspend per policy
    Suspended --> Active: Separate reactivation workflow
    Active --> Terminated: End lifecycle
    Cancelled --> [*]
    Terminated --> [*]
```

State names above are illustrative only. Invitation expiration may be a state of the invitation itself while the identity record remains pending. An identity should not automatically terminate or open just because a token transitions to another state.

### 6.2. Solving the "not active yet so cannot set up MFA" loop

An activation flow may need to let a user register an authenticator before being permitted to use applications. The solution is to issue a **scoped onboarding session**, bound to a verified request and authorized solely to perform setup steps.

This session may allow viewing instructions, providing permitted details, or executing an authenticator registration protocol. It must not serve as a full access session, carry administrative roles, or become an access token for business APIs.

The scope of the session and initial evidence must be sufficient for the chosen authenticator binding process. For high-assurance accounts, a single email link is not a universal solution for proving the right subject.

### 6.3. Distinguish configuration display from proof of usability

Displaying a TOTP QR code or a registration screen does not mean the user has finished. If using TOTP, a step verifying a valid output per workflow is needed before considering the binding ready. If using WebAuthn, fully verify the registration result and protocol bindings rather than merely saving a client-submitted public key.

Depending on policy and authenticator type, the system may also require an appropriate authentication test to confirm the user can operate the newly bound factor. This lesson does not assume every account must have a password; passwordless flows still require proper authenticator binding and verification.

## 7. Invitations and activation tokens

### 7.1. Tokens must have purpose and scope

An activation token should be bound server-side to the account, tenant, purpose, expiration, and usage state. Do not reuse the same token type for password reset, email change, and receiving administrative rights without distinguishing purpose.

OWASP guides protecting tokens for reset flows with cryptographically random, sufficiently unpredictable, single-use, time-limited, and securely stored values. These principles are useful when designing onboarding tokens, though they do not make activation the same business operation as password reset. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

An illustrative implementation option is an opaque token of 32 random bytes from a CSPRNG, encoded in base64url, storing only an appropriate hash for verification. This is a design choice for high-entropy tokens, not a blanket NIST length rule for all confirmation codes or activation flows.

Token length does not replace attempt limits, expiration checks, or recipient protection. If using short manually entered codes, design appropriate rate limits and assurance controls rather than copying long-token handling verbatim.

### 7.2. Tokens are not application access tokens

An invitation grants authority to perform a specific onboarding action, not login authority across the entire system. The backend must verify session or token scope at every endpoint; do not rely solely on the frontend routing to the right screen.

Do not treat browser-asserted role, subject, or tenant values as decision bases. If an invitation is for account A, a user must not be able to swap a parameter to account B and use the same token to activate B.

### 7.3. Protect the link's path

When using token-bearing links, use HTTPS URLs on a trusted configured domain; avoid constructing the target domain directly from unvalidated headers. Processing pages should limit token leakage via referrer, logs, and third-party integrations. [Source: OWASP Forgot Password Cheat Sheet, URL Tokens section](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

Mail systems, proxies, error reporting tools, and session tracking tools must all be considered when deciding where tokens might appear. Redacting tokens only in controller logs is insufficient if an upstream access log still records full URLs.

### 7.4. Opening a page should not automatically transition an account to active

HTTP GET has safe semantics, primarily for retrieval. Significant state changes like completing activation require an appropriate verified action step; do not execute them merely because a URL was opened. This aligns with method semantics in RFC 9110. [Source: RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

In deployment scenarios, link scanners may open URLs ahead of the user. If GET automatically consumes the token and grants permissions, an automated fetch can break the workflow. Designs can display a confirmation page and require explicit action while keeping all necessary verification checks intact.

Switching to POST alone does not solve authentication or CSRF. Verify the token, session context, business conditions, and CSRF controls appropriate to the session type used.

## 8. End-to-end activation flow

The following diagram illustrates employee onboarding. Specific proofing and verification steps depend on policy; they must not be skipped by default simply because an invitation email exists.

```mermaid
sequenceDiagram
    participant S as HR Source
    participant IAM as IAM Lifecycle Service
    participant N as Notification Channel
    actor U as Invitee
    participant E as Auth Setup Service
    participant P as Provisioning Service
    S->>IAM: Approved request, subject, and effective time
    IAM->>IAM: Create pending identity and onboarding policy
    IAM->>N: Send scoped invitation
    N-->>U: Receive instructions
    U->>IAM: Start activation flow
    IAM->>IAM: Verify request, token, and subject
    IAM-->>U: Open scoped setup session
    U->>E: Complete required authenticator steps
    E-->>IAM: Verified binding result
    IAM->>IAM: Re-verify source, effective time, state, and policy
    alt Eligible
        IAM->>IAM: Record active state and events in transaction
        IAM->>P: Request sync of state and approved permissions
        P-->>IAM: Record per-application status
        IAM-->>U: Notify result and login steps
    else Not eligible
        IAM-->>U: Stop or guide next steps
    end
```

If a mandatory application must be ready before activation takes effect, the ready state should await confirmation of that dependency. If the system allows central activation first and provisioning afterward, it must restrict access in unready applications and display accurate status. No single ordering fits every architecture.

## 9. Safe state recording under duplicate and concurrent requests

### 9.1. Re-check immediately before taking effect

Conditions may be true when sending the email yet no longer true when the recipient completes setup. For example, an invitation is sent Monday, onboarding is cancelled Tuesday, and the token is still unexpired on Wednesday.

Therefore, the completion operation must check the current state and version of condition data. If the system reads an asynchronous replica, define acceptable staleness and how to handle failure to confirm conditions. Do not claim to check the "latest source" if in reality only an unknown-lag cache is read.

### 9.2. Token consumption and activation must be consistent

A common flaw is checking that a token is unused, flipping the account to active, and only then marking the token used in a separate transaction. Two concurrent requests can both pass the initial check.

The following pseudocode describes one way to organize the logic; this is not runnable code or a standard protocol:

```text
When completing activation:
    verify request and onboarding session
    retrieve verification results from server-side sources
    read current business conditions via designed trust mechanism

    begin state update transaction:
        lock or check version of identity record and activation request
        confirm token matches account, tenant, purpose, and is valid
        confirm request has not been used, revoked, or superseded
        confirm state allows transition and business conditions remain valid
        confirm authenticator and mandatory steps are complete
        if condition data changed: stop and re-evaluate
        consume token and complete onboarding session
        write active state, timestamp, and policy version
        write sync events to outbox
        commit

    background worker delivers events to target systems
    return appropriate result, do not reuse token to open additional sessions
```

A local transaction cannot lock a remote HR system. If concurrent external changes occur, the architecture needs versioning, event ordering, reconciliation, and revocation to narrow or handle the lag window. Those consistency limits must be explicitly stated.

### 9.3. Idempotency differs from accepting token replay

A user may resend a request due to network loss after the server has already completed it. The system should recognize the same operation so it does not create duplicate accounts, invitations, or permissions. However, that does not mean an already-used token is permitted to continue setting up authenticators or creating new login sessions.

A safe idempotent response can report the completed status and guide normal login. Any issuance of an operational session must still go through the appropriate authentication workflow.

### 9.4. Replacing invitations requires clear rules

A policy may invalidate old tokens upon reissue, or manage a bounded number of valid invitations for specific needs. Whichever approach is chosen, clearly define which tokens remain valid and how completing one request affects others.

Do not leave pending invitations open indefinitely. Cancelled requests, changed recipient addresses, or ended onboarding must be handled so an activation path does not persist longer than needed.

## 10. Syncing to applications and the meaning of SCIM active

SCIM defines `active` as a User's administrative status. The final meaning is defined by the service provider; a typical example is `true` allowing login and `false` indicating suspension. This is not proof of having completed MFA, proofing, or all onboarding steps. [Source: RFC 7643, Section 4.1.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

When mapping to SCIM, confirm how the target application enforces the status. The IAM system also needs to know whether the application has applied the change or merely received the request. Applications with local accounts or sessions must be controlled according to their actual behavior.

### 10.1. Desired state and observed state

An internal model can separate:

- **Desired state:** what state IAM wants the target account in per current policy.
- **Observed state:** the state read back or reliably confirmed from the target system.
- **Sync state:** request pending, completed, or failed.

For example, central activation completed, but SaaS A returned a transient error creating the account. The system needs to retry and report accurate status, rather than granting broader permissions for "temporary login."

### 10.2. Stale events must not reopen terminated accounts

If an old activation event arrives after a termination event, a consumer looking only at the event name might wrongly set `active = true`. Implementation options include monotonically increasing versions per identity, current desired state checks, and reconciliation so outdated requests are not applied.

A transactional outbox reduces cases where state committed but the event was never published. It does not automatically guarantee ordering across all systems, provide exactly-once delivery, or replace deduplication on the receiving side. These are engineering choices that must be specified per deployment platform.

## 11. Activation does not replace login and authorization

An account can be active while the current authentication does not meet a resource's requirements. A user can also log in successfully yet lack permissions for a specific project.

An illustrative decision model:

```text
Allow action when:
    identity/account remains eligible for use
    AND session or credentials satisfy policy
    AND target account is in an allowed state
    AND RBAC/ABAC permissions permit action on resource
    AND additional resource conditions are satisfied
```

Marking active should not automatically add all available groups to an account. Initial permissions must rely on approved roles and scopes. Privileged, production, or temporary permissions may require separate workflows.

After completing onboarding, the system may require logging in with the bound authenticator. If the design continues an existing session, ensure the new session actually holds a policy-compliant authentication context, rotate session identifiers as appropriate, and never elevate a low-assurance invitation session into a privileged session by flipping a flag.

In SSO/OIDC/SAML, a valid assertion also does not override local account lifecycle decisions. The RP must enforce its own state and policies; in particular, never allow a just-in-time provisioning flow to bypass a cancelled account or mis-link a person.

## 12. Errors, exceptions, and operational scenarios

| Scenario | Handling approach |
| --- | --- |
| User did not receive email | Check delivery channel and bounded resend workflow; do not arbitrarily switch to another address |
| Invitation expired | Re-evaluate conditions before issuing a new request per policy |
| Email entered incorrectly | Correct via authoritative source or party, handle old request, and verify new binding |
| Two completion requests run concurrently | Ensure a single effective state transition, without binding extra authenticators or granting duplicate permissions |
| Contract cancelled while user is setting up | Re-check conditions at the final step and block usage; handle setup data per appropriate lifecycle |
| Authenticator bound before start date | Maintain restricted scope if policy allows pre-setup; do not open business apps yet |
| An application has not finished provisioning | Record per-application error, retry/reconcile, and restrict access to actual status |
| User reports never requesting activation | Revoke suspicious request, investigate bindings, and handle resulting authenticators or sessions if any |
| Account was previously suspended | Run reactivation workflow with current conditions; do not use old invitations to bypass suspension |

### 12.1. Reactivation requires fresh evaluation

Suspension may stem from suspected compromise, unmet conditions, or business needs. Lifting suspension requires knowing whether the cause is resolved, which authenticators remain trustworthy, and which permissions remain appropriate. Do not restore all old permissions merely because the user returned.

For terminated accounts, the organization must decide whether to create a new record or reconnect the profile per permitted workflow. Rehiring does not automatically validate old sessions, old keys, or privileges from the prior tenure.

### 12.2. Recovery and activation are distinct operations

Recovery regains control over an existing account. Activation establishes usability according to lifecycle conditions. Using an activation path to reset MFA on an active account can create a bypass around designed recovery controls.

NIST distinguishes account recovery and authenticator binding in authenticator lifecycle management. When implementing, route to the proper workflow and log the exact event type rather than using an "all-purpose" token. [Source: NIST SP 800-63B-4, Section 4](https://pages.nist.gov/800-63-4/sp800-63b/events/).

## 13. Activation for workloads and privileged accounts

### 13.1. Workloads do not need a human invitation email

A service account or workload identity must be permitted to operate based on deployment declarations, owner, environment, and corresponding identity issuance policies. Evidence can bind to the deployment system or workload runtime platform, rather than having an employee click an email on behalf of a service.

The questions remain similar at the lifecycle level:

- Which workload is permitted to receive the identity, and in which environment?
- Who is accountable and approved which permission scope?
- Are credentials or federation bindings issued to the right workload?
- When undeployed or moved between environments, are permissions revoked?

Do not turn a user invitation into a shared API key for automation. The operator activating configuration is not the subject that should be used in every API call made by the workload.

### 13.2. Identity activation differs from temporary privilege activation

A regular account may stay active throughout employment, while administrative rights are activated only for short periods on request. These are two independent decisions: account lifecycle and privilege lifecycle.

If using just-in-time privilege activation, define the resource, duration, approval, and authentication level. Never use a "privilege activated" state to bypass a suspended underlying account.

## 14. Auditing, privacy, and operational observability

### 14.1. Trails must explain the decision

A useful activation event can record the internal identity ID, source request, actor, tenant, timestamp, policy, state version, result, and required authenticator or approval references. It must answer: who or what service permitted the transition, based on which conditions, and which applications applied the result.

Do not log invitation tokens, passwords, TOTP secrets, private keys, recovery codes, or full token-bearing URLs. Raw proofing data should not be copied into activation logs when references and outcomes suffice for the task.

Internal event example, not a standard schema:

```json
{
  "event": "identity.activation.completed",
  "subject_ref": "subject_demo_003",
  "tenant_ref": "tenant_demo_a",
  "request_ref": "onboarding_demo_91",
  "policy_version": "activation-policy-v2",
  "lifecycle_version": 7,
  "result": "active",
  "provisioning_state": "pending"
}
```

An event with `provisioning_state = pending` indicates this system allows central activation to complete before application sync. Do not use that same meaning in an architecture that requires applications to be ready before activation completes without modifying the model.

### 14.2. Metrics should distinguish steps

| Metric | Issue it can surface |
| --- | --- |
| Time from approval to ready-to-invite | Identity preparation latency |
| Invitation expiration rate | Delivery, guidance, or invitation timing issues |
| Drop-off rate at authenticator step | Usability and setup support gaps |
| Time from eligible to active | Activation workflow efficiency |
| Provisioning lag per application | Gap between central state and target systems |
| Requests cancelled before active | Input data quality and volatility |
| Anomalous or disputed activations | Risk of wrong subject, invitation abuse, or privilege misuse |

A high activation rate does not prove a good workflow if achieved by skipping checks or granting permissions early. Examine it alongside data on mis-bindings, revoked requests, sync failures, and exception resolution time.

## 15. Complete example: new employee starting Monday

The enterprise permits Linh to set up authentication before her start date, while restricting business application access until the effective timestamp defined by HR. Baseline permissions include the employee portal and team document repository; production access requires a separate approval.

1. The HR source creates an approved request. IAM creates a stable internal subject, recording the effective date-time and prepared state.
2. An invitation is sent to the designated channel for the right person. The request binds to the subject, tenant, purpose, and expiration; it contains no client-chosen administrative permissions.
3. Linh opens the link and begins a scoped setup flow. Required verification steps are completed before the system accepts authenticator binding.
4. Linh registers an accepted authentication method and completes a usage verification check per policy. The account is still not permitted business access before the effective time.
5. At the effective time, IAM re-checks HR status and conditions. If still valid, a state transition is recorded alongside sync events.
6. Target applications receive the change and are tracked individually. Linh logs in with the bound factor; applications check both account state and specific permissions.
7. When Linh requests production permissions, a separate authorization and step-up authentication workflow applies. Active state does not automatically grant that permission.

If onboarding is cancelled between step 3 and step 5, the account must not open on the old schedule. If a slow application receives an outdated activation event after receiving a cancellation event, it must use current state or version to prevent reopening access.

The example shows that activation is both a business decision and a state transition requiring technical protection. Email is only one channel in the flow, while effective conditions and usage rights must be controlled by authoritative systems.

## 16. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "Creating a user means the user is activated." | Record existence and permission to use are two different things. |
| "Clicking an email proves full identity." | Valid only within the evidentiary scope of the channel and flow; does not replace proofing or business relationships. |
| "Setting active suffices for all applications." | Sync state, local accounts, sessions, and policies at each location still apply. |
| "Displaying the MFA QR means it is done." | Proper authenticator binding protocol must be completed and verified. |
| "If the token hasn't expired, the account can still be opened." | Business conditions or the request may have been revoked. |
| "One token can work for activation and recovery." | Each purpose has distinct conditions and scope, requiring explicit binding. |
| "Safe retry means accepting token reuse." | An idempotent result can be returned without allowing the token to create new security actions. |
| "SCIM active proves the user completed onboarding." | It is an administrative status whose semantics are defined by the service provider. |
| "Successful SSO bypasses account state." | The RP must still enforce its lifecycle conditions and authorization. |
| "Rehired employees get all their old permissions back." | Reactivation requires current conditions and re-evaluated permission sets. |

Identity activation must establish a clear boundary: before that boundary, the identity may only perform permitted preparation steps; beyond it, the account is used within policy scope. The decision must be tied to the right subject, suitable authentication evidence, effective timestamp, and current state across the entire workflow.

## References

- [NIST SP 800-63A-4 — Subscriber Accounts: unique identifiers, authenticator records, and account lifecycle](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).
- [NIST SP 800-63B-4 — Authenticator Event Management: binding, recovery, and authenticator events](https://pages.nist.gov/800-63-4/sp800-63b/events/).
- [NIST SP 800-63B-4 — Glossary: activation, activation factor, and activation secret](https://pages.nist.gov/800-63-4/sp800-63b/glossary/).
- [RFC 7643 — SCIM Core Schema, Section 4.1.1: active attribute](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).
- [RFC 9110 — HTTP Semantics, Section 9.2.1: safe methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).
- [OWASP Email Validation and Verification Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html).
- [OWASP Forgot Password Cheat Sheet — token protection principles for scoped privileged flows](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).
