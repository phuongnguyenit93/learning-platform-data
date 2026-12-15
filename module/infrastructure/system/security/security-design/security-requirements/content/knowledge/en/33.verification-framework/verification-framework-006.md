# Authentication Requirements — Specifying and Verifying Authentication

## 1. Objective and Scope

Authentication is the process of verifying that a principal controls evidence or an authenticator bound to an identity. A principal may be a user, application, workload, or integrated system.

One successful login screen does not make an authentication mechanism secure. The system must also protect registration, authenticator binding, session issuance, credential updates, access recovery, revocation, and incident handling.

In the **Verification framework** chapter, this lesson turns information security objectives and threat models into concrete, measurable, and verifiable authentication requirements. Requirements link to architecture, authorization, data protection, logging, recovery, and testing criteria across the development lifecycle.

After this lesson, learners will be able to:

- Distinguish identity, authentication, sessions, and authorization.
- Determine the assurance level required for each operation.
- Write requirements for passwords, MFA, federated identity, and machine credentials.
- Specify lifecycles for tokens, sessions, recovery, and revocation.
- Trace requirements to enforcement points, evidence, and residual risk.

Thresholds and attribute names in examples are project assumptions. When applying a verification standard, lock the version and exact references; IDs in this lesson are illustrative internal IDs.

## 2. Defining Identities and Trust Boundaries

### 2.1. Concepts to Separate

| Concept | Question | Example |
| --- | --- | --- |
| Identification | Who does the principal claim to be? | Username, subject, or workload ID |
| Authentication | Is there valid evidence bound to that identity? | Authenticator, assertion, or credential |
| Session | How does the system maintain authenticated state? | Session cookie or token |
| Authorization | What can the principal do to which object? | Read orders, export data of a tenant |
| Identity proofing | Is there basis tying to a real person or organization outside the system? | Separate process per business need |
| Risk control | Is an extra step needed prior to an action? | Require reauthentication or transaction review |

Verifying an email address proves access to that email channel under the mechanism used, not the legal identity of the holder.

Similarly, a valid token does not grant permissions across all tenants. Identity must flow into a trustworthy authorization mechanism.

### 2.2. Distinguishing Users and Workloads

Users interact with MFA, notifications, and recovery flows. Workloads typically need machine identities, automatically provisioned credentials, environment-scoped permissions, and short lifetimes or appropriate revocation capabilities.

Do not use one shared personal account for all services calling one another. Nor apply an interactive user login flow to machines and store long-lived passwords in source code.

### 2.3. End-to-End Example

Suppose a multi-tenant customer platform has:

- Login via an identity provider.
- Several internal accounts needing dedicated authenticators.
- APIs and workers handling data exports.
- Features to change authenticators and revoke sessions.
- Integrations with external systems via workload identities.

Key invariants include:

- No business privileges from client-asserted data alone.
- Disabled accounts receive no new sessions.
- Incomplete mandatory authentication steps grant no full-privilege session.
- Recovery must not become a control-bypass path for accounts.
- Secrets, OTPs, and tokens do not appear in logs or reports.
- Revocation takes effect within specified deadlines across relevant paths.

### 2.4. Boundaries to Describe

```mermaid
flowchart LR
    U["User"] --> A["Login endpoint or callback"]
    A --> I["Identity and authenticator source"]
    A --> P["Assurance level policy"]
    I --> S["Session or token management"]
    P --> S
    S --> V["Verification at API"]
    V --> Z["Authorization by action and object"]
    U --> R["Recovery and authenticator management"]
    R --> I
    R --> S
    W["Workload"] --> M["Machine identity issuance and verification"]
    M --> V
    A --> L["Filtered audit"]
    R --> L
    S --> L
```

The diagram must be made concrete with key storage, trust, credentials, account data, and revocation mechanisms. Every arrow represents a trust relationship requiring verification.

## 3. From Risks to Authentication Contracts

### 3.1. Determining Assurance Levels by Operation

Not all operations need identical evidence. A project can classify:

| Operation | Considerations |
| --- | --- |
| Viewing non-sensitive info | Valid session and appropriate permissions |
| Exporting personal data | Assurance level, current permissions, and revocability |
| Changing authenticators | Recent authentication and preventing hijack persistence |
| Changing recovery address | Protect both current session and recovery channel |
| Admin operations | Higher assurance, scope, and audit |
| Machine-to-machine calls | Workload identity, environment, audience, and least privilege |

Risk signals like IP address or device traits can inform decisions, yet do not become strong authentication factors on their own.

If using assurance level names from a standard, apply the exact definition and version. Do not self-assign a high-level label just because the UI adds a code-entry step.

### 3.2. Verifiable Requirement Template

A requirement should state:

1. ID, asset, and risk.
2. Subject, operation, and conditions.
3. Accepted authentication evidence.
4. Rejection cases.
5. Timeouts, limits, or scope.
6. Enforcement points and test evidence.
7. Owner and re-evaluation triggers.

Example:

> **AUTH-STEP-01:** Before adding a new authenticator to a sensitive account, the system must verify recent authentication evidence per policy. Stale sessions or client-asserted states are insufficient. In this project example, recent evidence is capped at 5 minutes and must satisfy the chosen factor set.

The 5-minute threshold is an example decision, not a universal requirement across all standards.

### 3.3. Failure Behavior Must Be Specified

> **AUTH-FAIL-01:** Failure to verify mandatory evidence must not fall back to a default identity, full session, or unauthenticated mode. Dependency faults and unknown outcomes must follow the blocking policy of the associated operation.

Policy may allow continuing an already verified, valid session within clear bounds. That must be designed intentionally, not emerge as an accidental fallback when an identity source fails.

## 4. Registration, Linking, and Account Lifecycle

### 4.1. Identity Linking Must Have Basis

Identify identifier sources and uniqueness guarantees within scope. A username or email string may be insufficient as an identity key across multiple sources.

In federated authentication, consider the combination of issuer and subject per the chosen mechanism. Do not merge accounts simply because two sources return the same email without an explicit linking policy and appropriate evidence.

> **AUTH-BIND-01:** Account creation or linking must verify control of evidence per policy and bind to the exact session, principal, and identity source. Linking must not occur solely from client-asserted attributes.

### 4.2. Account States Must Be Enforced Consistently

Describe states such as pending verification, active, restricted, disabled, and recovering. Specify which states can receive new sessions, perform step-up, or change authenticators.

Disabled accounts must not continue logging in through leftover paths such as mobile APIs, federated flows, or support accounts.

Handling active sessions requires dedicated revocation requirements. Blocking new logins does not automatically invalidate already issued access tokens.

### 4.3. Preventing Account Enumeration

For flows needing to protect account existence, examine response bodies, status codes, processing times, dependency errors, and notification channels.

Generic messages reduce direct leaks yet do not eliminate all side channels. Do not claim enumeration resistance just by changing one error string.

Identifier normalization must be consistent across registration, login, rate limiting, and recovery. Avoid interpreting the same identifier differently across steps.

## 5. Password Requirements and Credential-Guessing Defenses

### 5.1. Password Policy Must Be Measurable

If the system directly manages passwords, policy must define:

- Accepted length and input limits.
- Support for passphrases, characters, and whitespace per design.
- Unicode handling and normalization if applicable.
- Checking common passwords or blocked sources per policy.
- Behavior when passwords fail requirements.
- Conditions requiring change after incidents or risk shifts.

Do not silently truncate passwords. Do not silently alter casing or strip characters without notifying users per contract.

For example, a project might choose a 16-character minimum for a password-only flow and support long passphrases. That is a specification example, not a universal standard threshold.

Character-composition rules or rotation schedules need justification from applicable policy; never use them as sole proof of strength.

### 5.2. Storing Passwords with Appropriate Mechanisms

> **AUTH-PASS-01:** Passwords must be processed with a password-hashing mechanism using unique salts and approved cost parameters, via a trusted library. Never store plaintext, use reversible encryption instead of password hashing, or use a single fast hash for storage.

Cost parameters must be selected from security assessment and operational capacity, with a plan to upgrade upon user authentication or an appropriate process.

If using an extra secret like a pepper, it needs its own source, permissions, and lifecycle; it does not replace salts and hashing cost. Recovery or rotation plans must account for impact on accounts.

Input bounds and rate limits must prevent resource exhaustion on the hashing component without causing silent truncation.

### 5.3. Defending Against Guessing and Credential Stuffing

> **AUTH-RATE-01:** Authentication and recovery endpoints must enforce anti-automation controls across appropriate dimensions, with specified limits, windows, and behaviors. Never rely solely on a single IP address or a single account.

Dimensions may include identity, source, device, network, risk score, and distributed patterns. Shared or mobile IPs should not be treated automatically as proof of compromise.

Hard account lockouts can be abused to cause denial of service against victims. Consider controlled backoff, additional challenges, and risk-appropriate recovery paths.

Testing must be restricted to authorized accounts and environments, never using real third-party credential dumps to prove requirements.

## 6. MFA and Authenticator Management

### 6.1. Distinguishing Step Count from Factor Count

Two steps are not necessarily two independent factors. A password and a PIN of the same secret type do not provide assurance equivalent to two independent factors.

Policy must specify accepted combinations, when they are required, and required properties. For operations needing phishing resistance, prove the mechanism binds to the legitimate service; do not treat every OTP as phishing-resistant.

When using service-bound public-key mechanisms, verify challenge, service scope, identity, and user interaction or verification flags per protocol. Do not merely accept a client field claiming authentication succeeded.

### 6.2. Incomplete MFA Must Not Grant Full Privileges

> **AUTH-MFA-01:** States that have only completed an initial step must not access capabilities requiring MFA. Completion evidence must be server-verified and bound to the exact subject, session, or authentication transaction.

Inspect APIs, callbacks, older sessions, mobile paths, and alternate flows. An OTP prompt screen is insufficient if a previously issued token already carries full privileges.

Intermediate states must have tight expirations, narrow scope, and prevent clients from self-upgrading by modifying attributes.

### 6.3. Challenges, OTPs, and Recovery Codes

Depending on the mechanism, define:

- Challenge expiration and scope.
- Attempt limits and replay protection.
- Single-use enforcement where required.
- Binding to principal and purpose.
- Storage, transit, and logged data.
- Behavior under concurrent requests.

For single-use codes, ensure two concurrent requests cannot both succeed beyond rules. Do not check only inside one instance when multiple replicas exist.

Original secrets for OTP mechanisms may be needed to compute or verify codes, so storage differs from password hashes. Protect with appropriate permissions and key management rather than mechanically applying the same method to every secret type.

### 6.4. Adding, Replacing, and Removing Authenticators

Changing authenticators lets session hijackers persist access. Require recent authentication, appropriate notifications, recovery controls, and ability to revoke lost authenticators.

Do not allow an authenticator just added via an untrusted flow to serve as sole proof approving that addition.

Users should view or manage authenticators per permissions without exposing underlying secrets. Sensitive operations must be audited.

## 7. Sessions, Tokens, and Reauthentication

### 7.1. Sessions Need Explicit Lifecycles

> **AUTH-SESSION-01:** Sessions must have unguessable identifiers generated by approved mechanisms, protected in transit and at rest, with defined lifetimes and revocation capabilities. Transitioning from unauthenticated to authenticated or elevating assurance must prevent reusing session identifiers set by another party.

Define:

- Idle timeout and absolute lifetime where applicable.
- Most recent authentication timestamp and assurance level.
- Relationships across sessions on multiple devices.
- Behavior of single-session logout and logout-all.
- Impact of password change, lost authenticator, and account lock.
- Post-recovery state.

Deleting client-side cookies does not invalidate server-side sessions. Similarly, revoking a refresh token does not immediately invalidate already issued access tokens.

### 7.2. Cookies and Browser Applications

Cookies need protection attributes fitting the flow: secure transport, restricting script access where unneeded, and controlling cross-site sending. Domain and path scopes must be chosen with justification.

Do not treat one cookie attribute as full defense:

- `HttpOnly` does not stop actions malicious script within the same origin can trigger.
- Transport security alone does not prevent CSRF.
- Cookie sending policies must be evaluated alongside login flows and related actions.

Client token storage must be selected per threat model. Credentials in URLs, logs, or easily shared content are leak paths to block.

### 7.3. Verifying Tokens Per Contract

> **AUTH-TOKEN-01:** Components receiving tokens must verify token type, issuer, audience, expiration, and integrity per contract. Non-compliant tokens must never establish a valid principal.

For signed tokens, define accepted algorithms and trusted key sources. Decoding payload does not replace verification.

If a token contains a key reference or URL, never fetch keys arbitrarily from sender-controlled sources. Key refresh needs fixed trusted sources, bounds, and clear failure handling.

For opaque tokens, define appropriate verification or introspection plus cache policy. Do not assume all access tokens are JWTs.

Claims like issuer, audience, expiration, and not-before must be checked per protocol. Clock skew is permitted only within justified limits.

### 7.4. Do Not Treat Token Types as Interchangeable

Tokens for client login, API calls, password reset, or challenge completion serve different purposes.

A client authentication assertion is not automatically suitable to call a resource server. Reset tokens must not be accepted as session tokens, and tokens for one service must not work by default for another.

Check token type, purpose, audience, or equivalent bindings. Do not simply read a username field and treat the caller as authenticated.

### 7.5. Revocation Needs Measurable Targets

> **AUTH-REV-01:** For in-scope new operations, authentication decisions must reflect session revocation or account disablement within at most 60 seconds of confirmation by the authoritative source. All related caches and verification paths must meet this bound.

The 60-second target is a project example. Designs may need session state, introspection, revocation lists, or an equivalent mechanism.

Do not merely write "short-lived token" and conclude compliance. Consider remaining max age, caches, clock skew, refresh tokens, and instances missing revocation events.

If offline verification is allowed, state the risk window and behavior when trusted data grows stale. Never claim instant revocation in architectures that do not provide it.

## 8. Federated Authentication and Workload Identities

### 8.1. Federation with Identity Providers

When relying on external identity sources, pick protocols suited to the purpose. OAuth 2.0 is an authorization framework; user authentication flows require appropriate authentication mechanisms, such as a protocol designed for that purpose.

Do not automatically treat any access token or profile data as sufficient login proof.

> **AUTH-FED-01:** Federated flows must bind authentication outcomes to the exact login transaction, client, identity source, and initiating session. Swapped, replayed, or out-of-flow callbacks must be rejected.

Specify per chosen flow:

- Trusted endpoints and issuers.
- Callback and redirect bindings.
- Protections against session swapping, code substitution, or replay.
- Client authentication where needed.
- Assertion verification and subject mapping.
- Impact when users cancel or identity sources fail.

Mechanisms like `state`, `nonce`, or code-exchange protection must be implemented in their protocol roles. Do not disable checks just to get a test callback working.

### 8.2. Tenant Privileges Do Not Come Automatically from Every Claim

Applications need a policy for provider-supplied attributes: which fields are trusted for which purposes and whether internal sources must be reconciled.

An email address, domain, or group name does not automatically suffice to grant admin rights or attach users to arbitrary tenants.

Changing federation or identity sources requires assessing risks of mismatching two accounts. Manual support actions must also have permissions and audit trails.

### 8.3. Machine Identities Need Scope and Lifecycle

> **AUTH-MACHINE-01:** Every workload or integration must have an identity aligned with its function, environment, and scope. Credentials must not be shared broadly, embedded in artifacts, or granted excessive permissions.

Short-lived credentials or appropriately managed machine authentication can be used. With mTLS, verify peer, trust source, and identity mapping; a valid certificate does not grant all permissions.

Verify issuance, rotation, revocation, and behavior when the issuing source is unresponsive. Do not switch to an unmanaged shared secret for quick recovery.

Workload authentication and workload authorization are two steps. A validly identified worker may still access only granted data and actions.

## 9. Recovery and Sensitive Information Changes

### 9.1. Recovery Is an Authentication Flow with Distinct Risks

A strong login mechanism can be bypassed by design if recovery only needs guessable information or an already compromised channel.

Define:

- Who can request and complete recovery.
- Which evidence is accepted.
- Expiration, attempt limits, and replay prevention.
- Notification channels and channel changes.
- Impact on existing authenticators and sessions.
- Handling of sensitive accounts.
- Role of support staff.

Do not treat knowledge-based personal questions as strong evidence without risk assessment. Manual support must never bypass all remaining controls.

### 9.2. Reset Tokens Must Have Limited Purpose and Validity

> **AUTH-REC-01:** Reset evidence must bind to the exact account and purpose, with policy-defined expiration and usage limits. Valid completion must not happen multiple times against rules, even under concurrent requests.

For example, a project might set a 15-minute lifetime for a reset token. Tokens must be unguessable via approved mechanisms and protected in transit, storage, and logs.

If using single-use tokens, enforce consistent consumption and state transitions. Data in the same system may use atomic operations; external providers need supported flows and durable state.

Do not mark a token used before the change succeeds and leave recovery impossible. Nor let one token drive multiple updates due to delayed state writes.

### 9.3. Post-Recovery Impact Must Be Clear

Decide:

- Whether old sessions are invalidated and within what deadline.
- Whether re-login or MFA is required again.
- Which authenticators remain valid.
- Whether sensitive operations face temporary cooldowns.
- Which notifications are sent and what data they may contain.
- How user reports of unauthorized recovery are handled.

A reset flow must not auto-grant a full session if policy requires additional authentication factors. Event notifications should not contain credentials or links creating unintended access.

### 9.4. Changing Contact Channels and Authenticators

Changing email, phone, or recovery methods can transfer account control. Require recent authentication, account state checks, and risk-appropriate measures.

Do not assume holding an old session suffices for every change. If a session is stolen, attackers can use this feature to retain long-term access.

Procedures for lost authenticators need clarity and traceability. Removing an authenticator does not automatically revoke every session created with it; both must be linked by policy.

## 10. Logging, Availability, and Operational Recovery

### 10.1. Auditing Critical Decisions

Events commonly needing consideration:

- Successful and failed authentications at appropriate detail.
- Step-up requested, completed, or failed.
- Adding, replacing, removing authenticators.
- Recovery requested and completed.
- Issuing, rotating, or revoking machine credentials.
- Logout, account disablement, and session revocation.
- Changes to trust or authentication policy.

> **AUTH-OBS-01:** Audits must suffice to link events to logical identity, environment, operation type, outcome, and timestamp, without containing passwords, OTPs, raw secrets, full tokens, or usable credentials.

Correlation IDs or appropriately processed identifiers can replace secret session IDs. Network addresses and device data also need appropriate access controls and retention.

Forwarded headers are trustworthy only from configured proxies. Do not use arbitrary client-sent values as ground truth for investigations.

### 10.2. Alerting and Noise Reduction

Patterns to monitor can include distributed credential guessing, abnormal recovery spikes, unexpected authenticator changes, or elevated key-verification failures.

Thresholds, windows, recipients, and alert deadlines must be specified concretely. A single log line does not prove operators received a signal.

Do not put raw credentials or sensitive payloads in alerts. Nor mass-lock accounts from a single low-confidence signal if that risks self-inflicted disruption.

### 10.3. Authentication System Failures Must Not Open Access

Design availability, timeouts, retries, and degradation modes:

- New logins may be blocked when mandatory evidence cannot be verified.
- Valid existing sessions continue only within approved bounds.
- Sensitive operations may be blocked if step-up cannot execute.
- Key or policy caches may be used only within defined scope and age limits.
- Never drop signature, certificate, or status checks to preserve availability.

Verify these targets when identity sources or secret managers fail. Do not rely on continuous restarts as a solution for all dependency errors.

### 10.4. Recovery Must Not Reopen Old Credentials

Restoring an account database can resurrect revoked authenticators, sessions, or tokens without appropriate design.

> **AUTH-RESTORE-01:** After restore, account, credential, and revocation states must be reconciled so access is not re-granted against current policy. Procedures must identify authoritative state sources and how stale data is handled.

In credential compromise incidents, changing configuration does not revoke exposed secrets. Rotate, revoke, reconcile sessions, and assess impact within scope.

Runbooks must be rehearsed with test data and sufficient evidence confirming final state.

## 11. Traceability Matrix of Requirements and Evidence

| ID | Primary Risk | Enforcement Point | Typical Acceptance Criteria |
| --- | --- | --- | --- |
| AUTH-BIND-01 | Wrong identity or account linking | Registration, callback, and account linking | Outcomes outside valid session or source create no link |
| AUTH-PASS-01 | Password leak or guessing from stored data | Password handler and datastore | No plaintext; salt, cost, and upgrade paths verified |
| AUTH-RATE-01 | Unlimited credential and recovery guessing | Auth endpoints and limiters | Limits apply properly; avoid easy victim DoS |
| AUTH-MFA-01 | Bypassing additional authentication step | Intermediate states and APIs | Insufficient factors grant no MFA-required capabilities |
| AUTH-STEP-01 | Stale session swapping authenticators | Sensitive-operation authorization point | Expired or wrong-level evidence rejected |
| AUTH-SESSION-01 | Session hijacking or unauthorized persistence | Session manager and client | Fixation prevented; lifetimes, logout, and scope enforced |
| AUTH-TOKEN-01 | Wrong-source or wrong-purpose tokens | Resource server and key source | Wrong issuer, audience, expiry, or type tokens rejected |
| AUTH-REV-01 | Credentials remain valid past deadline | Sessions, caches, and verifiers | Revocation reflected on new operations within example deadline |
| AUTH-FED-01 | Swapping callbacks or accounts | Federated flow and assertion verifier | Replayed or mismatched-transaction callbacks create no session |
| AUTH-MACHINE-01 | Machine identities used out of scope | Issuing source and receiving services | Credentials from other environments or audiences rejected |
| AUTH-REC-01 | Recovery becomes control-bypass path | Reset tokens and account updates | Wrong-purpose, expired, or reused tokens fail rule checks |
| AUTH-FAIL-01 | Dependency faults open access | Decision checkpoints | UNKNOWN or timeouts never become default sessions |
| AUTH-OBS-01 | Missing audit or secret leak in logs | Audit and observability pipelines | Events traceable; canary secrets absent outside policy |
| AUTH-RESTORE-01 | Restore revives revoked credentials | Runbooks and state sources | Old credentials are not auto-reaccepted |

Each requirement needs an owner, scope, priority, bounds, and evidence storage location. When mapping to ASVS or another standard, add exact references for the chosen version; never use these internal IDs as standard clause numbers.

## 12. Verification Across the Development Lifecycle

### 12.1. Choosing Appropriate Evidence

| Evidence Type | Best for Confirming | Limitations |
| --- | --- | --- |
| Design review | Trust, flows, and responsibilities make sense | Does not prove the running build is right |
| Code review | Verification and state transitions use right components | Must inspect configs, alternate paths, and dependencies |
| Unit testing | Predicates, parsers, and local policy | Does not cover full sessions and networking |
| Integration testing | APIs, identity sources, sessions, and recovery | Depends on environment and test data |
| Deployment check | TLS, trust, credentials, and effective permissions | Applies only to observed scope |
| Exercises | Revocation, outages, incidents, and restore | Needs updates when architecture changes |

A decodable token is not verification proof. A successful connection does not prove least-privilege credentials. Browser logout does not prove server session revocation.

### 12.2. Scenarios to Prioritize

1. Valid credential for a disabled account.
2. Valid signature with wrong issuer, audience, or purpose.
3. Expired token, not-yet-valid token, or unknown key.
4. Client modifying MFA or role state directly.
5. Reusing a pre-login session identifier.
6. Callback outside session, replayed, or linked to wrong source.
7. Two concurrent requests using a single-use proof.
8. Changing authenticators with an expired/stale session.
9. Recovery completed yet old sessions remain accepted out of policy.
10. One replica missing revocation events.
11. Key, policy, or identity source outage.
12. Workload credentials used across environments or services.
13. Error logs receiving test passwords, OTPs, or tokens.
14. Restoring old state after credentials were revoked.

Use authorized test credentials, data, and systems. Rate-limit or concurrency tests need proper budgets, never creating unbounded load.

For rejected operations, check both the response and absence of unauthorized session creation or side effects. For async effects, observe persistent state within defined deadlines.

### 12.3. Post-Release Maintenance

Re-evaluate when changing identity sources, protocols, MFA policies, tokens, caches, tenants, or recovery. Such changes can invalidate old evidence.

Automate stable cases and retest findings by shared root cause. Retain reviews and exercises for areas requiring context and operational checks.

Reports must distinguish pass, fail, not verified, and inconclusive. An approved exception does not convert an unmet technical condition into PASS.

## 13. Applied Exercise

A platform has federated login, a multi-tenant API, admin accounts, and machine-to-machine workers. The development team believes verifying tokens at the gateway and adding an OTP screen is enough.

Build a specification including:

1. Identities, trust sources, and invariants to protect.
2. Lifecycle diagram for login, MFA, sessions, recovery, and revocation.
3. Operation matrix by assurance level with reauthentication deadlines.
4. Eight requirements with IDs, rejection conditions, enforcement points, and acceptance criteria.
5. Token, cache, and measurable revocation policies.
6. Responsibility split across application, identity source, and platform.
7. Scenarios for wrong-purpose tokens, incomplete MFA, and replayed callbacks.
8. Scenarios for concurrent recovery, cross-environment machine credentials, and old-data restore.
9. Audit contract with evidence showing zero secret leakage.

The specification must explain who is authenticated, what the evidence is for, when it stops being accepted, and what prevents it from becoming unintended privileges. When answers tie to risks, architecture, and measurable behavior, authentication becomes a verifiable set of requirements throughout the development lifecycle.
