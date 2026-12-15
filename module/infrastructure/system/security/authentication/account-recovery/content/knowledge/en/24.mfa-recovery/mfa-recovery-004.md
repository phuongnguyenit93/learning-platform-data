# MFA bypass eligibility

## Objectives and Scope

**MFA bypass eligibility** is determining whether a request qualifies to be handled via an exception to the normal MFA flow. This decision must simultaneously answer: what evidence the requester provided, whether the account and action are permitted to use an exception, what the temporary permissions consist of, and how the exception terminates.

In the **MFA Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson focuses on the decision gate prior to granting recovery authority or temporary access. The context is a user losing a password, MFA, passkey, or authentication device; the goal is to restore access via risk assessment, single-use tokens, identity verification, abuse prevention, and session control while minimizing account takeover risk.

After this lesson, learners should be able to:

- Distinguish using a valid backup method, a bounded MFA exception, and disabling MFA.
- Construct eligibility criteria by account, evidence, action, and security state.
- Design decisions with rationale, scope, duration, approval conditions, and revocation capability.
- Prevent helpdesk, recovery tokens, or temporary sessions from becoming a permanent weak sign-in path.

The states, durations, limits, and policy templates in this lesson are illustrative designs of a hypothetical service. They are not default rules for every product and do not by themselves prove a system satisfies NIST or a specific authentication assurance level.

## 1. Identify Precisely What Is Being Requested

### 1.1. Do Not Lump Every Case Into One "Skip MFA" Button

| Case | Nature | Appropriate Handling |
| --- | --- | --- |
| User uses a registered backup security key meeting policy | Another valid authentication path | Continue normal authentication, no exception needed |
| User uses a policy-accepted backup mechanism | Assurance depends on actual mechanism and evidence combination | Evaluate the exact mechanism; do not assume all recovery codes are the same type |
| User cannot complete current MFA but has sufficient evidence to re-enroll | Recovering authentication method | Grant narrow recovery authority, control binding of new method |
| User requests access to a feature while recovering | Temporary access exception | Evaluate feature, expiration, and residual risk separately |
| Support staff turns off MFA on account so user can sign in | Long-term change to account protection policy | Do not use as default handling for recovery requests |
| Organization must operate during authentication infrastructure outage | Service continuity or emergency access issue | Use pre-designed incident procedure, separate from individual recovery |

For example, a password combined with a properly issued and verified backup secret may belong to a policy-permitted authentication mechanism. Whether MFA exists cannot be concluded merely by the UI displaying two screens. A multi-factor authenticator can also satisfy multiple factors in a single interaction flow.

NIST classifies AAL by the strength of the authentication transaction. AAL2 requires proof of control of two distinct factors; AAL3 adds stricter requirements, including phishing resistance and non-exportable authentication keys. Staff approval does not substitute for the technical requirements of an AAL. [NIST SP 800-63B-4 — Introduction](https://pages.nist.gov/800-63-4/sp800-63b/introduction/)

### 1.2. Three Permissions to Evaluate Separately

In application design, three questions should be separated:

1. Is this person eligible to **enter the recovery workflow**?
2. Does the workflow have sufficient basis to **bind a replacement authenticator**?
3. Is this person permitted to **perform a business action** prior to full recovery?

A decision permitting step 1 does not automatically permit step 2 or 3. Similarly, authority to enroll a new TOTP does not automatically include authority to change the primary email, create API keys, or grant administrative privileges.

A permission name like `MFA_BYPASS` is overly broad if interpreted as skipping all MFA checks system-wide. Instead, the decision must specify the purpose, such as `REENROLL_AUTHENTICATOR`, and the set of actions permitted during its validity period.

## 2. Eligibility Is a Set of Mandatory Conditions

A conceptual model can be written as follows:

~~~text
Eligible for exception =
    policy permits this exact case
  AND no mandatory blocking condition
  AND evidence meets requirements for action
  AND current context is acceptable
  AND required approvals completed
  AND exception limits and revocation can be enforced
~~~

This is a conjunction of control gates, not an additive scoring formula. Ten favorable signals cannot offset one failing mandatory condition. For example, a familiar IP cannot offset the account being suspended, and a manager's agreement cannot offset failing to verify the token recipient.

### 2.1. Dimensions That Must Be in the Decision

| Evaluation Dimension | Data Needed | Question to Answer |
| --- | --- | --- |
| Policy | Tenant, app, account class, action, policy version | Is this type of exception permitted in the scope under consideration? |
| Account state | Active, disabled, security hold, open incident | Is recovery permitted via this path? |
| Evidence | Remaining credential checks, recovery code, identity workflow | What evidence was server-verified and sufficient for which authority? |
| Context | Evidence freshness, security churn, device signals, request source | Are there signs of phishing, session hijacking, or recent changes? |
| Privileges | Current role, target resource, action impact | Would the exception open privileges beyond acceptable bounds? |
| Approvals | Approver, authority, independence, deadline | Have all required approvals been obtained properly? |
| Enforcement | Scope, audience, TTL, grant state, session, revocation capability | Can the system actually uphold the promised limits? |

Reasons like "lost phone", "traveling for work", or "urgent task" help select the support workflow. Those claims are not sufficient evidence to grant authority.

### 2.2. Having a Backup Factor Does Not Necessarily Require an Exception

Before evaluating a bypass, the service may offer other registered methods. If the user completes authentication meeting policy, transition back to the normal sign-in path.

However, merely seeing a credential in the database does not prove the user can still use it. Do not design a loop forcing someone who lost both devices to repeatedly select a lost authenticator. A declaration of "unusable" permits considering a recovery path; authority to execute recovery still requires separate evidence.

### 2.3. Missing Data Must Produce an Ineligible Result

If security hold status, account version, or evidence verification results cannot be retrieved, the system must not turn that failure into an allow decision. It can return a result requiring retry or further review, while keeping still-working normal authentication paths intact.

Do not equate "insufficient data to grant exception" with "account is definitely under attack". Those two conclusions have different communications and handling.

## 3. Evidence Quality and Independence

### 3.1. What Evidence Can Be Considered?

| Information Type | Potential Value | Limitations to Understand |
| --- | --- | --- |
| Another registered and successfully verified authenticator | May suffice for normal auth or factor management, per policy | Must consider authenticator type, freshness, and phishing-resistance requirements |
| Previously issued recovery code | Can participate in a designed recovery mechanism | Must verify, rate-limit attempts, control reuse, and combine evidence |
| Identity re-verification workflow | Can restore link to an established identity | Requires sufficiently trustworthy prior identity basis and proper workflow |
| Pre-established recovery contact | Can participate in a policy-accepted recovery flow | Not synonymous with any coworker confirming over chat |
| Pre-verified email or phone number | Proves control of a channel under certain conditions | May be lost or hijacked alongside the lost factor |
| Active session | Supports context identification and navigation | Session may be stolen; insufficient by itself to change MFA |
| Managed device or cryptographically proven device key | A device-control signal of defined quality | Not equivalent to cookies, fingerprints, or client-sent machine names |
| Full name, DOB, employee ID, manager name | Aids record lookup | Often non-secret; insufficient to prove ownership |

For changing factors, OWASP recommends re-authenticating with a registered method rather than relying solely on the current session, combined with risk checks and user notification. When no such method remains, a separate adequately grounded recovery path is needed. [OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

### 3.2. Count Trust Roots, Not Screens

Suppose a user loses control of their underlying email account, and that same account stores passwords, passkeys, and a photo of recovery codes. Three items appear separately in the UI yet reside in the same compromised domain.

Similarly:

- A password just reset via email and a recovery code sent to that same email do not form two independent pieces of evidence.
- Two codes sent to the same mailbox do not become two distinct recovery methods merely because there are two values.
- A manager confirming "I know this employee" does not prove the person receiving the token is that employee.
- Photos of an authenticator or ID document do not by themselves prove the sender controls the factor bound to the account.

Policy must specify which combinations are accepted, how each component is proven, and dependency assumptions between them. Do not use a counter `evidenceCount >= 2` in place of evaluating evidence combinations.

### 3.3. Distinguishing NIST Recovery from Arbitrary Exceptions

For accounts with a maximum assurance level of AAL2, NIST lists three recovery paths: two recovery codes from different methods; one recovery code combined with a single-factor authenticator bound to the account; or identity re-proofing if the account was proofed. Recovery must also generate notifications. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery)

Those requirements do not mean "any password plus email suffices" and do not automatically create full business access. If applying a standard, the system must implement all relevant requirements, rather than merely copying an evidence combination into a condition list.

In particular, for an account never bound to a verified identity, submitting a new ID document cannot automatically be treated as re-verifying an old identity. There must be a basis linking the requester to the right account; if lacking, it may not be eligible for recovery.

## 4. Blocking Conditions and Conditions Requiring Further Review

### 4.1. Cases Where Direct Exception Is Not Granted

In an illustrative policy, the following conditions block granting a direct bypass:

- Account is disabled by administrative decision or no longer has resource access.
- An active security hold or compromise indicator requires incident response.
- The resource's policy does not permit the requested exception type.
- Requester only knows password or personal info, lacking sufficient recovery-path evidence.
- Token destination is a new address provided by the requester without reliable binding basis.
- Operator lacks authority to grant exceptions for the target account or tenant.
- Mandatory approval is missing, expired, or self-approved by the requester.
- Token or evidence is already used, revoked, or belongs to a different request.
- Target service cannot enforce the scope and expiration of the exception session.

"Blocking direct bypass" does not necessarily mean refusing all assistance. The system can route to another verification workflow, incident response, or an authorized person per policy.

### 4.2. Signals Requiring Increased Scrutiny

Some signals do not suffice to conclude an attack, yet must factor into the decision:

| Signal | Applicable Handling |
| --- | --- |
| New access source or device | Require appropriate additional evidence, not just more personal questions |
| Recent recovery channel change or password reset | Evaluate origin of change; do not treat new channel as settled evidence |
| Multiple bypass requests in a short time | Rate-limit and investigate root cause; prevent chaining into permanent exceptions |
| Recent privilege escalation | Apply policy for current privileges, not stale account classification |
| Multiple push rejections or unusual MFA attempts | Consider possible password compromise or MFA fatigue |
| Contact channel and factor reside on the same lost device | Find evidence combination not relying entirely on that device |
| Requester applies time pressure or wants to switch contact channel | Maintain verification procedure; verify via pre-established sources |

Do not publish detection threshold details or all internal reason codes on public screens. Users still need to know possible next steps, without receiving a roadmap to evade controls.

## 5. Distinguishing Decision Outcomes

A boolean `eligible=true` field is insufficient to express actual authority. Return a set of outcomes with clear semantics:

| Illustrative Outcome | Meaning | Granted Authority |
| --- | --- | --- |
| `ROUTE_NORMAL_AUTH` | A normal authentication path meeting requirements exists | Per normal sign-in policy |
| `REQUIRE_MORE_EVIDENCE` | Can continue workflow yet insufficient evidence | Only submit or verify evidence within narrow scope |
| `REQUIRE_APPROVAL` | Evidence and policy allow review; approval missing | No usable grant issued yet |
| `ALLOW_RECOVERY_ONLY` | Eligible for designated recovery steps | Only permitted recovery endpoints |
| `ALLOW_RESTRICTED_ACCESS` | Separate approved business exception exists | Only specific resources and actions within deadline |
| `DENY_EXCEPTION` | Exception not granted | No grant issued; may direct to another support path |

For example, a user eligible to re-enroll TOTP may receive `ALLOW_RECOVERY_ONLY`. If they also request exporting all data, the second request requires a separate decision; it is not inferred from the first.

`REQUIRE_APPROVAL` is not "authorized with the button temporarily hidden". Tokens are only issued after issuance conditions are complete and re-checked.

## 6. Policy Templates Concrete Enough to Enforce

### 6.1. Separating Policy by Account Class and Action

A service can start with the illustrative matrix below. Every combination must still pass the blocking conditions in the previous section.

| Account and Request | Minimum Evidence in Example | Expected Decision |
| --- | --- | --- |
| Standard user lost TOTP, authenticated with another method strong enough for action | Fresh, valid authentication event meeting factor management policy | Use normal factor management path |
| Standard user has no MFA left, has recovery code and suitable remaining credential | Evidence combination accepted by recovery path | Allow recovery with re-enrollment rights, not full business rights |
| User only has password and device with old cookie | Does not meet recovery requirements | Require more evidence |
| User has valid recovery evidence, wants to change both email and MFA | No authority to change email in current decision | Keep recovery narrow; evaluate email change separately |
| Admin account lost all authenticators | Privileged account recovery workflow, strong evidence, and mandatory independent approval | Route to privileged path; do not self-issue bypass from standard helpdesk |
| Account under security hold | Even with recovery code, hold must be resolved via incident workflow | Do not grant direct bypass |
| User requests temporary access to an exception-eligible feature | Sufficient evidence, resource accepts exception, needed approval obtained | Grant exact feature access, do not open full session |
| Service account or automated job | Not covered by human user recovery path | Route to workload credential management workflow |

Do not classify solely by username. Fetch current role, tenant, status, and privileges from authoritative sources. An account just elevated in privilege must not continue enjoying an exception meant for standard users merely because a prior evaluation result remains cached.

### 6.2. Internal Configuration Example

~~~yaml
policyId: mfa-recovery-standard-user
version: 7
appliesTo:
  accountClass: STANDARD_HUMAN
  purpose: REENROLL_AUTHENTICATOR

hardStops:
  - ACCOUNT_DISABLED
  - SECURITY_HOLD
  - RESOURCE_DISALLOWS_EXCEPTION

requiredEvidenceProfile: STANDARD_ACCOUNT_RECOVERY_V3
approvalProfile: AS_REQUIRED_BY_VERIFIED_CASE

grant:
  audience: recovery-service
  exchangeTtlSeconds: 300
  maxExchanges: 1

recoverySession:
  absoluteTtlSeconds: 900
  renewable: false
  allowedActions:
    - recovery:read-own-status
    - recovery:enroll-replacement-factor
    - recovery:confirm-replacement-factor

completion:
  requireReplacementProof: true
  revokeRecoverySession: true
  requireFreshLoginForBusinessAccess: true
~~~

`STANDARD_ACCOUNT_RECOVERY_V3` must be a defined policy specifying evidence combinations, freshness, verification sources, and disqualifying conditions. It is not an arbitrary string a client can pass in a request to choose an easier verification level.

The values 300 and 900 seconds here are respectively the grant exchange window and the absolute lifetime of the recovery session after successful exchange. Once the grant exchange window expires, no new session can be created from that grant; an already-created session has its own lifetime per the decision. If business rules require all access to cease at a common point, both must be capped by a server-determined `exceptionEndsAt`.

If there is a waiting period longer than the TTL, store the pending state on the server and only issue the grant after the waiting period elapses, the evidence remains valid, and current conditions are re-checked. Do not automatically renew short-lived tokens throughout the waiting period.

### 6.3. Decision Contents

An authorization decision needs to contain or reference:

- Server-determined account ID and tenant ID.
- Recovery request ID, purpose, audience, and allowed actions.
- Outcome type, internal reason code, policy version, and account security version.
- Verified evidence, verification timestamp, verification source, and expiration.
- Relevant approvals, approvers, roles at approval time, and expiration.
- Issuance window, TTL, grant exchange count, and session limits.
- Revocation conditions, post-recovery requirements, and handling when a condition ceases to hold.

Do not return all of this data to an unauthenticated party. Decision records are for enforcement and audit; user notifications only need to state status and appropriate next steps.

## 7. Manual Approval and Emergency Access Paths

### 7.1. Approval Does Not Replace Evidence

In an organization, a manager can confirm business need or employment relationship. Support can verify evidence per procedure. Security officers can decide the permitted exception scope. These roles answer different questions.

A sound workflow must specify:

1. Who checks the requester and evidence?
2. Who holds authority for this account class and scope?
3. When is an independent second person required?
4. Who receives alerts and can revoke the exception?
5. If evidence, scope, or privileges change, how must it be re-approved?

For two-person requirements, do not accept the same person acting in two roles to self-approve. Approvals must bind to the request, account, purpose, scope, and reviewed evidence content. If scope shifts from re-enrolling a factor to creating an API key, the old approval no longer covers the new request.

Support staff should use a console with a controlled grant-issuance flow, rather than directly editing `mfaEnabled=false` in the database. All support privileges must also be protected commensurately with their ability to affect many accounts.

### 7.2. Privileged Accounts

Administrator accounts can change policy, grant permissions to others, or create long-lived credentials. Thus, a small exception at the MFA gate can become control over the entire system.

Privileged recovery paths must be designed specifically for risk. For example, requiring stronger independent evidence, approvers with distinct authority, and appropriate access environments. If conditions are not met, do not issue an admin session merely because the requester says there is an incident.

Temporarily stripping an admin role is also insufficient if old sessions, tokens, or grants still carry that privilege. Effective privilege controls must be synchronized across related resources.

### 7.3. MFA Infrastructure Outages Differ from Personal Factor Loss

If an MFA provider goes down, many legitimate users may simultaneously fail to sign in. Automatically disabling MFA for an entire tenant creates a far broader security change than an individual recovery request.

Organizations should pre-prepare policy-compliant backup methods or separately managed emergency access paths with owners, scope, expiration, and monitoring. An emergency account, if used, must follow that design; it does not prove an arbitrary employee is eligible to bypass MFA on a personal account.

Urgency can change processing priority and who holds authority. It does not turn unverified evidence into valid evidence.

## 8. Decision Flow at the Backend

### 8.1. Processing Flowchart

~~~mermaid
flowchart TD
    A[Receive recovery or exception request] --> B[Identify account, tenant, and purpose]
    B --> C{Completed suitable normal authentication?}
    C -->|Yes| D[Take normal path]
    C -->|No| E[Load policy and authoritative state]
    E --> F{Any blocking condition?}
    F -->|Yes| G[Do not grant direct exception]
    F -->|No| H[Check evidence and context]
    H --> I{Sufficient evidence for action?}
    I -->|No| J[Require more evidence or support path]
    I -->|Yes| K{Approvals and waiting conditions met?}
    K -->|No| L[Hold pending state, do not issue grant]
    K -->|Met| M[Re-check current state]
    M --> N{Can limits be enforced?}
    N -->|No| G
    N -->|Yes| O[Issue narrow grant and write audit]
    O --> P[Exchange grant once for restricted session]
    P --> Q[Enroll and confirm replacement factor]
    Q --> R[Evaluate recovery completion]
    R --> S[Revoke exception, require fresh sign-in]
~~~

Temporary business access paths need a separate decision with a separate resource scope. Do not add business privileges to a recovery session merely because the user progressed partway through the flowchart.

### 8.2. Pseudocode for Checking and Issuing Grants

The Java snippet below illustrates orchestration structure, not complete code for cryptography, WebAuthn verification, or identity provider integration.

~~~java
Decision issueRecoveryGrant(VerifiedRecoveryContext context) {
    return transaction.execute(() -> {
        Instant now = clock.instant();
        Account account = accounts.lock(context.accountId());
        RecoveryRequest request = requests.lock(context.requestId());

        requireSameTenantAccountAndPurpose(context, account, request);
        requireRequestAcceptsNewDecision(request, now);

        Policy policy = policies.currentFor(account, request.purpose());
        TrustedSnapshot snapshot =
            facts.currentValidatedSnapshot(account, request, now);

        if (!snapshot.requiredFactsAvailable()) {
            return decisions.needMoreEvidence("REQUIRED_FACTS_UNAVAILABLE");
        }
        if (policy.hasHardStop(account, snapshot)) {
            return decisions.denyException("HARD_STOP");
        }
        if (!evidence.satisfies(policy.evidenceProfile(), snapshot, now)) {
            return decisions.needMoreEvidence("EVIDENCE_NOT_SUFFICIENT");
        }
        if (!approvals.satisfy(policy, request, snapshot, now)) {
            return decisions.requireApproval("APPROVAL_INCOMPLETE");
        }
        if (!policy.waitingConditionsSatisfied(request, snapshot, now)) {
            return decisions.waitForConditions("WAITING_CONDITIONS");
        }

        AllowedScope scope = policy.scopeFor(request, snapshot);
        requireScopeEnforceableByTarget(scope);
        requireSnapshotVersionsStillCurrent(snapshot, account, request);

        Grant grant = grants.issueOpaqueOneUseGrant(
            account.id(), account.securityVersion(), request.id(),
            policy.version(), scope, policy.grantDeadline(now)
        );
        request.recordGranted(grant.id(), scope, now);
        outbox.appendExceptionGranted(account, request, grant);
        return decisions.allowRecoveryOnly(grant);
    });
}
~~~

`VerifiedRecoveryContext` is a backend-verified context, not a DTO mapped directly from client JSON. Attributes like role, evidence results, security hold, approval status, and scope must originate from the server or authenticated trusted sources.

The code pattern returning `allowRecoveryOnly` should only be used for the corresponding recovery purpose. An endpoint granting business exceptions must have its own policy and outcome; do not reuse the function and silently expand scope.

`requireSnapshotVersionsStillCurrent` expresses the requirement against making decisions on stale state. In multi-service systems, a local database transaction cannot lock every external source. Versions, evidence validity, and invalidation mechanisms when critical facts change are required; do not merely call a risk API once and treat the result as valid indefinitely.

Grant issuance must prevent two concurrent requests from creating multiple exceptions beyond quota. Unique constraints per account, purpose, and active status can be used alongside transactional request state management. Retries after issuance must return the current state for a valid context or use a reissuance flow with explicit revocation, without spawning uncontrolled extra tokens.

### 8.3. Re-Checking When Exchanging the Grant

A decision at approval time is not enough at usage time. For example, after approval, the account may be placed on security hold or the approver may revoke approval.

When exchanging the grant for a session, the backend must verify:

- The grant matches the right account, tenant, purpose, audience, and recovery request.
- The grant is unexpired, unrevoked, and unconsumed.
- The decision, evidence, and approval remain valid under policy.
- Security version and policy remain compatible; incompatible changes force re-evaluation.
- No new blocking conditions have appeared.
- The context receiving the session belongs to the protected flow.

Consuming the grant and creating the restricted session must be an atomic operation within the system managing them. If the token-issuing component sits outside the transaction, a protocol guaranteeing single use and failure handling is required, rather than assuming two separate operations cannot be repeated.

## 9. Tokens and Sessions Must Preserve Exception Semantics

### 9.1. A Single-Use Token Is Not Automatically a Safe Session

For example, an opaque grant can be generated with 32 cryptographic random bytes, stored as a digest or HMAC on the server, and exchanged only once over a protected connection. Do not put tokens into logs, analytics, or third-party resources.

If the token is sent via email, the quality of that channel must be accounted for in the evidence policy. A high-entropy token still does not protect against someone controlling the receiving mailbox. Also do not send a grant to a new phone number merely because the requester says they lost the old one.

For cookies, apply appropriate protective attributes and CSRF defenses. For links, control referrers and avoid loading external resources that leak tokens. These transport measures complement eligibility; they do not fix a decision issued to the wrong person.

### 9.2. Do Not Turn "Approved" Into "MFA Completed"

Do not use logic like:

~~~text
if bypassApproved:
    session.mfaCompleted = true
    issueNormalRefreshToken()
~~~

This logic erases the difference between an approved exception and an authentication event meeting normal requirements. Downstream services may mistakenly trust that the session has authority for every action requiring MFA.

RFC 8176 defines `amr` to describe the authentication methods used; the value `mfa` indicates multi-factor authentication. `acr` describes the context class satisfied, not a list of methods. Do not attach these claims merely because helpdesk approved a bypass. [RFC 8176 — Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176.html)

If using federation, the RP must verify tokens/assertions from a trusted issuer and interpret assurance per the contract with the IdP. Do not read a client-supplied claim or infer phishing resistance solely from a generic flag.

### 9.3. Explicitly Represent Restricted Authority

In internal session state, store:

~~~json
{
  "sessionClass": "RECOVERY_ONLY",
  "purpose": "REENROLL_AUTHENTICATOR",
  "allowedActions": [
    "recovery:read-own-status",
    "recovery:enroll-replacement-factor",
    "recovery:confirm-replacement-factor"
  ],
  "exceptionId": "server-generated-reference",
  "accountSecurityVersion": 42,
  "renewable": false
}
~~~

This is an internal data model, not a mandatory standard claim set of OAuth or OpenID Connect. In a real system, include account identifier, tenant, issuance timestamp, expiration timestamp, and appropriate integrity verification.

Resource servers must enforce necessary restrictions on every request. Hiding buttons does not stop direct API calls. A gateway permitting recovery is also insufficient if backend APIs only inspect the account role and allow data export.

Do not issue regular refresh tokens, do not let recovery sessions create API keys, or exchange for tokens with broader scopes. If a component does not understand the restricted session type, do not forward exception sessions to that component.

### 9.4. Revocation and Expiration

An exception must have a revocation path when:

- The user has completed recovery.
- The request is cancelled, evidence is repudiated, or approval is revoked.
- The account changes security state or privileges rendering the old decision unsuitable.
- The grant, session, or exception window expires.

Token expiration does not automatically guarantee all sessions spawned earlier have terminated. If using JWTs checked only for signature and `exp`, immediate revocation requires revocation state, introspection, or a version mechanism actually checked by APIs. Acceptable revocation latency and handling when the state source is unavailable must be defined.

Critical limits must apply to the account or related session-issuance flows as well. If limits are attached only to the recovery session, the user might sign in again with the new factor and inadvertently obtain a session bypassing remaining active conditions.

## 10. Abuse Prevention for the Eligibility Process

### 10.1. Do Not Let Unverified Requests Alter Accounts

A public recovery initiation endpoint should not disclose whether an account exists, how many factors it has, or whether a bypass is allowed. Return a neutral message and reveal more details only after meeting appropriate verification conditions.

Do not disable factors, revoke all sessions, or enable a security hold automatically merely because someone entered a valid email. Impactful changes require corresponding security basis; otherwise, attackers can use recovery flows to cause denial of service.

Rate-limit requests across multiple dimensions such as account, tenant, access source, and overall usage. Control notification sending, token issuance, and active exception counts, rather than only counting wrong code entries.

### 10.2. Prevent Chained Renewals from Becoming Long-Term Access

A 15-minute exception repeatedly reissued can still become a permanent sign-in mechanism. Therefore, eligibility must inspect active and recent exception history:

- Why is reissuance requested, and what evidence remains valid?
- Was the old exception revoked or is it still usable?
- Is the user genuinely progressing toward factor recovery?
- Should this escalate to support or investigation instead of continuing to issue the same authority?

Do not auto-renew merely because the temporary session shows activity. That very activity could be performed by someone who hijacked the grant. Rate limits need an accompanying support path so users facing genuine technical errors are not stranded.

### 10.3. Protecting the Helpdesk Channel

Support staff must verify accounts via official sources, avoiding selecting records solely by matching display names. Requests to change token recipients, skip verification steps, switch to new contact channels, or have someone else receive on their behalf must be evaluated under policy.

Do not require users to read passwords, TOTP seeds, private keys, or backup codes to staff as a default support procedure. If code verification is needed, have the user enter it through a service-controlled secure interface and show only the necessary verification outcome to the agent.

A phone call from someone claiming to be an executive does not grant authority to bypass procedures. Voice familiarity, organizational details, or prior correspondence can be spoofed or gathered.

### 10.4. Notifications and Audit

Notifications should be sent at appropriate milestones: exception granted, authenticator changed, and recovery completed. Use channels established prior to the request when possible, rather than notifying only an address newly entered in the recovery flow.

A "Not me" reporting link must have narrow authority. Reading an email must not suffice to administer the entire account, change token recipients, or delete all factors.

Audit logs must be sufficient to explain:

| Data Group | Content to Record |
| --- | --- |
| Subject | Account, tenant, application, and target resource |
| Decision | Outcome, purpose, scope, internal reason, and policy version |
| Evidence | Verified evidence references, source, timestamp, and validity period |
| Approval | Approver, authority, scope, and timestamp |
| Lifecycle | Grant issuance, grant exchange, session creation, completion, expiration, and revocation |
| Impact | Added or revoked factors, security version, affected sessions |

Do not log raw tokens, recovery codes, TOTP seeds, or full identity documents in operational logs. If verification records must be kept, use appropriate storage and access policies with defined retention periods.

## 11. Product Example: Temporary Access Pass

Microsoft Entra ID provides Temporary Access Pass, a time-limited passcode configurable for single or multiple uses to support setting up authentication methods and recovery. Policy governs who may use it; issuing a TAP does not by itself verify the recipient's identity. [Microsoft Learn — Configure Temporary Access Pass](https://learn.microsoft.com/en-us/entra/identity/authentication/howto-authentication-temporary-access-pass)

The design takeaway is distinguishing product capability from organizational eligibility policy. Having an API to create a passcode does not mean anyone contacting helpdesk may receive one.

TAP should also not be assumed to automatically carry the exact `RECOVERY_ONLY` scope from the application pattern in this lesson. Actual access depends on policies and integrated components. Microsoft documentation notes that TAP expiration does not retroactively revoke established sessions; access duration still requires appropriate session controls. [Microsoft Learn — TAP expiration](https://learn.microsoft.com/en-us/entra/identity/authentication/howto-authentication-temporary-access-pass#expiration)

Therefore, when integrating an existing mechanism, thoroughly verify: who can issue, who can use, expiration, usage count, post-sign-in privileges, revocation behavior, and how replacement factors are registered. Do not infer that every temporary code equals an application-designed narrow grant.

## 12. Completing Recovery and Returning to Normal Authentication

An exception needs clear completion criteria:

1. The new factor is bound to the right account via the authorized recovery context.
2. The user proves they can use the new factor via an appropriate ceremony.
3. Remaining waiting conditions, approvals, or security reviews are resolved.
4. Lost or suspected-compromised factors are revoked per incident scope.
5. The recovery grant and temporary session are consumed or revoked.
6. The user performs a fresh sign-in via a mechanism meeting requirements for business access.

Proving usability of the new factor only proves control of that factor. If an attacker was mistakenly granted enrollment authority, they too can add a valid TOTP or passkey. Therefore, do not use a newly created factor to retroactively substitute for evidence missing at the eligibility gate.

When issuing a normal session post-recovery, account-level restrictions still in effect must be evaluated. Do not drop waiting periods merely because the new factor works.

For TOTP, you do not need and should not give the old seed to the user or helpdesk to "restore". A new seed can be enrolled via an authorized path and the old seed revoked per policy. For passkeys, the RP registers a new public key; the RP does not restore an old private key from a public key record.

Completion must be recorded consistently with factor changes and security state. If sending a notification fails after the transaction commits, the system must retry notifications via a durable mechanism; do not let the UI infer the factor did not change and issue an unintended extra exception.

## 13. Scenarios Applying Criteria

### 13.1. Lost Phone with Pre-Prepared Recovery Plan

Lan knows her password and has a previously issued recovery code stored separately from her phone. The service verifies both via a policy-accepted recovery path, checks the account has no hold, and confirms the subject is not privileged.

The outcome can be `ALLOW_RECOVERY_ONLY`: Lan may enroll and confirm a new factor in a short-lived session. Lan cannot yet change her email or create API keys using that session. Once conditions complete, the exception ends and Lan signs in fresh.

The decision point lies in the evidence combination and granted authority, not the declaration "phone was lost".

### 13.2. Knows Password, Has Old Cookie, Lacks Sufficient Evidence

Minh enters the right password, uses a browser with an old cookie, and submits the right employee ID. Minh asks to skip MFA to sign in immediately.

These facts do not satisfy the service's recovery policy. The outcome is `REQUIRE_MORE_EVIDENCE`, rather than summing familiar-device points and allowing access. If a usable session exists, that session may view guidance or appropriate status, yet does not automatically gain authority to change MFA.

If there are signs of session hijacking, handling must move to the corresponding security workflow. Do not use bypass to resolve an unassessed intrusion suspicion.

### 13.3. Admin Account Requests Exception for Urgent Work

Ha is an administrator, lost his security key, and needs to change configuration urgently. Ha's manager confirms the business need over an internal channel.

This confirmation proves a business need within what the manager knows; it does not prove the person receiving the token is Ha and does not satisfy privileged recovery policy. Standard helpdesk must not issue an admin session solely on that confirmation.

The request is routed to the pre-designed privileged recovery or incident response path. If the organization has a separate emergency access mechanism, using that mechanism follows its own policy and does not make Ha's account automatically eligible for bypass.

### 13.4. Approved Yet Account Receives a Security Hold

A request was approved and is within its TTL. Before the user exchanges the grant, the system detects an incident and places a security hold.

Checking at usage time must reject the grant exchange under the new conditions. If the system only checked token signature and expiration without checking current state, the old approval would override a newer security decision.

This scenario shows eligibility is a decision valid under specified conditions, not an irrevocable license.

## 14. Invariants to Maintain

- No exception is granted solely from urgency, personal info, or a correct password.
- Recovery authority and business privileges are evaluated separately; scope never expands implicitly.
- Mandatory blocking conditions take precedence over favorable risk signals.
- Evidence and approvals must belong to the exact account, tenant, request, and purpose.
- Decisions are re-checked at grant issuance, grant exchange, and impactful actions.
- Single-use tokens do not automatically issue refresh tokens or full sessions.
- Exception states must not be falsely recorded as completed MFA events.
- A new factor does not retroactively prove the recovery requester was the prior account owner.
- Every exception has an expiration, termination condition, revocation path, and audit trail.
- When limits cannot be enforced or evidence is insufficient, the system does not grant that exception.

Safe MFA bypass eligibility is a decision about a specific authority for a specific duration, grounded in verified evidence and re-checkable conditions. Good design preserves recovery continuity without turning exceptions into an account takeover path.
