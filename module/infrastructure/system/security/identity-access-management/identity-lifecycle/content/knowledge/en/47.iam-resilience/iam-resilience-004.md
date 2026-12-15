# Fallback Authentication in IAM: Controlled Backup Sign-In

## 1. What Is Fallback Authentication?

**Fallback authentication** is a set of pre-designed, pre-configured, and pre-tested mechanisms enabling users or workloads to prove their identity via an alternate path when the primary authentication method is unavailable. The objective is to maintain access **within approved permission boundaries**, even when the **Identity Provider (IdP)**, SSO, an MFA factor, a directory, or a network path fails.

In identity lifecycle management (**Identity and Access Management – IAM**), fallback must integrate with the entire **Joiner – Mover – Leaver** cycle. A backup path that lets new hires log in while failing to block departed employees is inadequate. It must also remain compatible with **RBAC/ABAC** group and permission management, **SCIM** synchronization, service accounts, auditing, and limiting **residual access**.

Example: an employee uses SSO via OIDC with a passkey as the primary authentication method. When the device holding the passkey is lost, the organization may allow a second pre-registered security key. This is an **authentication-method fallback**. However, if the entire IdP goes down, switching to a second key on the **same IdP** will not resolve the service outage. In that case, only a genuinely independent, pre-established alternate authentication path can restore access.

Three concepts must be distinguished:

| Concept | Question Addressed | Example |
|---|---|---|
| **Authentication fallback** | How to prove identity when the primary method or service fails? | Backup security key; second pre-linked identity provider |
| **Session continuity** | How long can an already-authenticated user continue a valid session? | Still-valid app session; APIs validating signed JWTs locally |
| **Degraded authorization** | When latest permissions cannot be fetched, which operations can safely proceed? | Allowing a restricted subset of read operations under an approved policy |

**"Skipping password/MFA/token checks" must never be treated as fallback authentication.** That is removing controls. Valid fallback must still authenticate a subject, bound permissions, enforce time limits, and leave an audit trail.

### Target Outcomes After This Lesson

1. Identify failure points and select the right fallback type for IdP, MFA, directory, SSO federation, or device failures.
2. Define identity verification criteria and ensure backup accounts map to the **same canonical identity**.
3. Define permission boundaries, session/token limits, and fail-closed conditions.
4. Design enrollment, activation, monitoring, revocation, and exit from fallback mode.
5. Test Joiner/Mover/Leaver scenarios, emergency administration, and workload identities.

## 2. Why Must You Pinpoint the Exact Failing Component?

An alternate path works only when it **avoids the exact dependency that is broken**.

| Primary Failure | Potentially Helpful Option | Option That Typically Fails to Help |
|---|---|---|
| User loses MFA phone while IdP is healthy | Pre-enrolled backup passkey/security key, policy-compliant alternate MFA method, recovery flow | Disabling MFA organization-wide |
| One SMS/push MFA channel fails | A different MFA factor independent of that channel | Infinite retries through the same provider |
| Complete primary IdP outage | Pre-configured and tested backup IdP/federation route; specific local rescue accounts | Changing MFA method while still hitting the broken IdP |
| Directory unqueryable | Synchronized replica identity store, backup mechanism with sufficiently fresh state; valid sessions may continue | LDAP bind to the same directory via another hostname without an independent backend |
| Connectivity to IdP fails from one region | Alternate trusted network route or endpoint/region | Extending JWT lifetimes indefinitely |
| Broken SAML/OIDC trust or wrong certificate | Restore approved metadata/keys/config, pre-established backup federation path | Disabling signature verification or accepting any issuer |
| Employee device offline | Policy-governed cached device logon, protected offline data | Treating cached device logon as authorization for all network services |
| Token endpoint cannot issue machine tokens | Pre-defined backup issuer/workload trust; allow existing valid tokens until expiry | Hardcoding long-lived shared secrets in code |

Sometimes the best fallback is **keeping already-authenticated functions running** while halting unverified operations. For example, during an IdP outage, an API may continue accepting valid JWT access tokens until expiration if it validates signatures independently and does not require online permission lookups. This capability **cannot create new login sessions** and **does not guarantee immediate revocation of Leaver tokens**.

### Dependency Diagram to Map

```mermaid
flowchart LR
    USER["User"] --> APP["Application / federation broker"]
    APP --> P["Primary IdP"]
    APP -. "pre-configured backup path" .-> B["Backup IdP"]
    P --> D1["Primary directory / identity store"]
    B --> D2["Backup identity store"]
    P --> M1["Primary MFA"]
    B --> M2["Independent MFA"]
    HR["HR / IAM JML"] --> SYNC["Provisioning + revocation"]
    SYNC --> D1
    SYNC --> D2
    SYNC --> APP
    APP --> PDP["RBAC/ABAC policy"]
    APP --> AUD["Audit / SIEM"]
```

The diagram shows just one example of a dual-authentication system. If the backup IdP shares the same directory, MFA gateway, keys, and database with the primary IdP, they may still occupy **one failure domain**. A federation broker can also become a single point of failure unless made redundant.

## 3. Immutable Security Boundaries During Fallback

Whether on the primary or secondary path, the system must preserve several **security invariants**:

1. **Identity must be proven** by an approved method; unverified self-asserted identifiers are never accepted.
2. **Identity links accurately** to one stable internal subject in the right tenant without colliding with someone else.
3. **Account state is respected**: disabled, terminated, or revoked users must never re-enter merely because the backup path holds stale data.
4. **Least privilege**: fallback must never elevate roles, scopes, or administrative rights above the standard account.
5. **Authentication assurance** of the backup path must match action risk; the system must know which method was used.
6. **Sessions are time- and context-bounded**; they can be revoked, reviewed, and required to re-authenticate when the primary path recovers.
7. **Every activation and critical action is audited**. If logging fails, apply the predetermined policy for sensitive operations; never silently skip.

Key point: **authentication success does not equal authorization success**. Fallback can prove "this is employee A" without proving employee A currently holds financial approval rights.

### Risk-Based Permission Matrix

| Condition | Read Low-Sensitivity Data | Modify Business Data | Grant Admin Roles / Payments / Secret Access |
|---|---|---|---|
| Primary healthy, valid authentication | Per normal policy | Per policy + required conditions | Requires full assurance and approvals |
| Primary MFA down, backup factor meets same assurance | Potentially per policy | Potentially per policy | May require independent step-up or pause |
| IdP outage, existing session/JWT valid | May continue within lifetime and policy | Only if mandatory permissions are verifiable | Usually deny or special procedure |
| Backup IdP authenticates, but Leaver/role data stale | Only scope approved for stale data | Restrict or pause | Fail closed |
| Cannot verify signature/token/subject | Deny | Deny | Deny |

This matrix illustrates a classification approach. Real policies must be approved based on asset class, legal obligations, and business objectives. There is no universal rule that all reads are low-sensitivity.

## 4. Implementable Fallback Strategies

### 4.1 Backup MFA Methods for the Same Account

This is the most common scenario when the **IdP is still running** but one authentication factor becomes unusable.

Options, depending on system support and desired assurance:

- **Second pre-registered FIDO2/WebAuthn passkey or security key**.
- **Second TOTP authenticator** enrolled per policy, avoiding reliance on the same lost device.
- **Alternate MFA method** using an independent channel; evaluate phishing resistance and recovery risks.
- **Single-use recovery codes**, securely issued pre-incident, protected like credentials, and revoked/rotated after use.
- **Helpdesk-assisted identity recovery** with multi-step identity proofing, approval separation, and detailed logging when no factors remain.

If using SMS/voice as an alternate method, assess SIM-swap, phishing, and regional delivery risks. Never assume all MFA methods provide equal strength. FIDO2/WebAuthn can support phishing resistance under proper implementation; falling back to a weaker method can lower overall session assurance.

**Note:** A passkey or security key is just a factor/credential. If the IdP backend handling WebAuthn challenges/verification is in outage, switching devices will not allow login; an independent verification path is required to solve an IdP outage.

### 4.2 Secondary IdP or Federation Failover

An organization may prepare a secondary IdP or alternate federation route. This is complex because it requires controlling:

1. **Trust configuration**: applications must already know the alternate path's exact issuer, endpoints, signing keys/metadata, and client registrations.
2. **Account linking**: identities from both IdPs map to the same internal user via a verified process; never rely solely on self-asserted email.
3. **Lifecycle synchronization**: locks/disablements, group removals, risk flags, and revocations must reach both paths.
4. **Assurance**: authentication methods, MFA, and device policies on the backup path meet requirements.
5. **Operational independence**: DNS, directory, MFA, network, certificates, key management, and admin planes do not fail simultaneously from the same fault.
6. **Failover and failback**: define when to switch, when to return, how to invalidate backup-path sessions/tokens, and event reconciliation.

With **OIDC**, `iss` is part of the trust boundary: tokens issued by the backup IdP must be validated against its registered issuer and keys. Never accept arbitrary `iss` values just because the primary endpoint failed. With **SAML**, the Service Provider must trust the backup IdP's metadata/certificates and verify audience, recipient, validity window, and replay protection.

Not all applications support multiple IdPs or switching issuers on the same login path. A federation broker may be needed, but the broker itself must be highly available and preserve reliable identity bindings.

### 4.3 Localized Login for Permitted Systems

Some operational systems may retain **local emergency accounts** with securely provisioned credentials, MFA, and segregated privileges. Use only for targeted needs with full auditing. Local accounts introduce another identity lifecycle: they require owners, credential rotation policies, departure checks, and revocation capability.

Avoid the approach "if SSO is unreachable, auto-create local passwords for all employees." That expands the attack surface, scatters accounts, and frequently lacks Leaver synchronization.

### 4.4 Preserving Existing Sessions Instead of Forcing Re-Login

If an application holds a valid authenticated session, it can continue operating until expiry per policy. Resource servers validating JWTs locally can likewise avoid per-request IdP calls. This is **session continuity**, not a fallback for establishing new identity.

Never modify `exp` or accept expired tokens to stretch availability. If tokens require IdP refresh, refreshes will still fail. When policies demand real-time data, certain operations may need to halt under fail-closed rules.

### 4.5 Cached Device Logon and Offline Environments

In some workstation environments, previously logged-in users can unlock devices using policy-governed cached credentials. This supports offline work on protected local data, **not proof of network or application access**. For instance, Windows cached interactive logon does not guarantee obtaining fresh Kerberos tickets or accessing revoked resources.

For devices storing offline data, enforce encryption, screen locks, access time limits, sensitive-data protection, post-reconnect sync rules, and handling for devices whose owner became a Leaver. Never treat "device unlocked" as proof that the corporate account remains active.

### 4.6 Break-Glass for System Administration

**Break-glass** is a privileged access path when primary IdP, PAM, or SSO stops working. It is a specialized fallback strictly for defined recovery needs. It must have:

- Minimal accounts, tight permission scope, and clear owners.
- Strong authentication independent of the component being recovered.
- Recorded credential retrieval/authorization workflows, time boxing, session logging, and immediate alerts.
- Permission enforcement at target resources; never assume every admin gets blanket privileges.
- Review of all changes, session revocation, and credential rotation post-incident.

A break-glass account that still depends on the broken MFA provider fails its redundancy goal. Conversely, an admin account with an indefinite shared password and no audit creates a new security weakness.

## 5. Proving Two Login Paths Belong to the Same Person

With multiple authentication paths, a major risk is **account confusion** or **account takeover** through improper identity linking.

Never use email addresses alone to auto-link accounts. Emails can change, be recycled, have aliases, or lack uniqueness across tenants. Instead, establish **identity binding** through a trusted identity source.

Example logical mapping record:

```json
{
  "internalSubjectId": "person-8f24",
  "tenantId": "enterprise-a",
  "authIdentities": [
    { "issuer": "https://id-primary.example.org", "subject": "u-0192" },
    { "issuer": "https://id-backup.example.org", "subject": "b-4318" }
  ],
  "lifecycleState": "ACTIVE",
  "bindingVersion": 17
}
```

This is an **illustrative** structure, not a standard OAuth/OIDC/SCIM schema. The `(issuer, subject)` pair is meaningful only when the issuer is trusted and token claims are verified. Mapping records must be protected from unauthorized edits, maintain change history, and follow merge/split procedures.

### 5.1 Tying Fallback to HR Sources and IAM State

Establish the following invariants:

- **Joiner**: enable fallback paths only after HR verification and subject-verified enrollment. New hires not yet provisioned to the backup IdP should see a clear pending status.
- **Mover**: upon role/department changes, the fallback path must lose old permissions within the mandated deadline rather than caching roles indefinitely.
- **Leaver**: disable/terminate must block the primary path, backup path, local accounts, and all associated credentials.
- **External/third-party identity**: fallback must honor contract expiration dates, sponsors, and external account application scopes.
- **Service accounts**: owners/rotations/expirations and permissions across each issuer must align with machine lifecycle state.

If the backup path lacks recent Leaver records or holds stale permissions, risky actions must be blocked. Successful login at a secondary IdP alone is insufficient to infer current permissions.

### 5.2 Token Permissions Drift Over Time

An issued token may embed stale `groups`, `roles`, or `scope`. Fallback must honor token lifetimes and revocation policies; especially during Movers or Leavers, this may require:

- Risk-appropriate token lifetimes.
- Session invalidation/credential revocation events reaching relevant enforcement points.
- Sufficiently fresh policy sources or bounded-TTL caches for lower-risk resources.
- Independent checks for sensitive operations; deny when required evidence is missing.
- Post-recovery residual permission reconciliation once the primary recovers.

Never increase token TTLs solely to mask authorization server outages if doing so breaches revocation requirements.

## 6. Designing the Fallback Decision Flow

A system should **predetermine** when method switching is allowed rather than flipping an "ignore authentication" switch mid-incident.

```mermaid
flowchart TD
    A["Access request received"] --> B{"Primary auth flow available?"}
    B -- "Yes" --> C["Execute primary authentication"]
    B -- "No" --> D{"Failure classified with pre-approved plan?"}
    D -- "No" --> DENY["Deny / report error / guide user"]
    D -- "Yes" --> E{"Is backup path independent of failing dependency?"}
    E -- "No" --> DENY
    E -- "Yes" --> F["Authenticate via trusted backup path"]
    F --> G{"Subject/tenant proven and linked accurately?"}
    G -- "No" --> DENY
    G -- "Yes" --> H{"Account state and policy requirements met?"}
    H -- "No / insufficient evidence" --> DENY
    H -- "Yes" --> I["Issue short-lived session, permitted scope"]
    I --> J["Audit + alert + monitor"]
    C --> K["Enforce permissions per policy"]
    J --> K
```

Note: the diagram shows decision sequence, not an authorization engine. On post-login requests, APIs must still verify tokens and permissions per policy. Denials due to missing evidence should be logged and handled cleanly rather than reported as wrong passwords.

### Illustrative Policy for Design Teams

```yaml
# Policy documentation example, NOT configuration to load directly into an IdP.
fallbackPolicy:
  id: workforce-fallback-v1
  requirePreEnrolledIdentity: true
  requireTrustedIssuer: true
  requireActiveLifecycleState: true
  requireFreshRevocationDataForPrivilegedActions: true
  sessionMaxMinutes: 30
  allowedOperations:
    - read-approved-operations
  blockedOperations:
    - manage-roles
    - create-api-keys
    - approve-sensitive-payments
  audit:
    signalActivation: true
    recordIssuerAndMethod: true
    alertSecurity: true
```

Keys in this example are lesson-defined for discussing requirements, not standard IAM product properties. Depending on the environment, device posture, network zone, approver, policy version, effective deadline, and risk score may be added.

## 7. MFA Method Fallback: Pre-Incident Design

### 7.1 Verified Enrollment

Users should enroll backup factors while their account and primary factor are in a trusted state—for instance, registering a second security key after strong authentication. Store owner, credential status, required metadata, add/remove timestamps, and audits.

Enrolling a second device provides no real resilience if both keys sit in the same easily lost bag or if the helpdesk can swap keys without verifying identity.

### 7.2 Lost Factor and Recovery Workflow

A reference flow:

1. User requests recovery through an official channel.
2. System evaluates the risk tier of the account and requested actions.
3. Verify identity with independent evidence per approved procedure; never rely solely on an email/phone number just provided by the requester.
4. Require approval or extra checks for privileged accounts.
5. Issue a **purpose-limited** recovery path solely to enroll a new factor or perform approved tasks.
6. Revoke the old factor upon signs of loss/compromise, notify the account owner via a trusted channel, and log.
7. Review sessions/credentials during the suspected window and restore normal assurance levels.

Never treat the recovery flow as a permanent bypass lane. Support processes themselves are targets for social engineering; enforce separation of duties for sensitive accounts.

### 7.3 Protecting Recovery Codes

If recovery codes are implemented, issue them inside a strongly authenticated session, require secure out-of-band storage, enforce single-use, store non-plaintext verifiers where feasible, rate-limit guesses, and revoke upon use or suspected exposure. Using a recovery code can lower session assurance; restrict permissions accordingly and require re-enrolling strong MFA.

## 8. SSO/OIDC/SAML Fallback and Application Sessions

### 8.1 OIDC with Multiple Issuers

OIDC relies on authorization endpoints, token endpoints, client registrations, redirect URIs, public signing keys, and metadata. An application accepting a secondary issuer must:

- Validate tokens against the **specific secondary issuer**, avoiding wildcards or skipping issuer comparison.
- Check `aud`, `exp`, `nbf`, signature, permitted algorithms, and `nonce`/`state` where required.
- Preserve redirect, PKCE, and client authentication constraints in the active OAuth/OIDC flow.
- Never confuse the secondary issuer's `sub` with the primary issuer's `sub` without reliable identity binding.
- Define which API audiences and scopes trust tokens from each issuer; never assume every API supports both.
- Have a strategy to issue and revoke sessions when failing back to the primary issuer.

If using a **federation broker** as a single issuer in front of apps, the broker must route to multiple identity sources, enforce identity mapping, and **have its own HA**. If the broker fails, backup identity sources cannot reach applications.

### 8.2 SAML with a Backup IdP

The Service Provider must be configured to trust the corresponding metadata/certificates and verify signatures, audience/recipient, validity windows, assertion uniqueness, and replay protection. SAML `NameID` may not be stable or unique across two IdPs; map subjects accurately. Never convert `NameID` to an unverified email and treat it as the same account.

### 8.3 Keeping Existing Sessions Alive During IdP Failure

To minimize affected users during an IdP outage, understand:

- Are application session cookies managed locally or checked online against the IdP?
- Do refresh tokens depend on the broken authorization server?
- Do APIs verify JWTs directly via JWKS cache or call introspection?
- Does session logout/revocation propagate to applications?
- Does policy mandate step-up authentication for specific endpoints?

With JWTs, local verification avoids per-request IdP calls but still carries limits on when revocations take effect. With opaque tokens, cached introspection results reduce network failures but need bounded TTLs, usage constraints, and invalidation mechanisms.

## 9. Service Accounts and Workload Identity When Token Issuance Fails

Systems frequently run **machine-to-machine (M2M)** flows using client credentials, workload identity federation, or platform-issued tokens. Fallback must be evaluated separately from employee logins:

- A service holding a valid access token can keep running until `exp`; requests for new tokens may fail while the issuer is down.
- Some workloads can use a pre-registered backup issuer or federation mechanism, ensuring accurate trust, audience/scope, and workload binding.
- Never distribute a static API key across all services to "replace OAuth" during an incident.
- Backup secrets/certificates must have owners, expiry/rotation, auditing, and revocation paths.
- If a workload is compromised, security response may require emergency revocation; **never** keep suspected-compromised credentials alive just for uptime.

For example, in a booking system, a payment service uses client credentials. During a 15-minute token endpoint outage, the service can keep processing validly tokenized requests within TTL, but must never forge tokens, use employee credentials, or grant blanket permissions to a backup secret. If a second issuer is permitted, the resource server must validate that issuer properly and accept only necessary scopes.

## 10. How Fallback Affects Joiner – Mover – Leaver

### 10.1 Joiner

A new hire should use fallback only after identity proofing, account lifecycle state, and enrollment complete. If the primary IdP fails before provisioning to the backup IdP finishes, IAM should enqueue the request durably and report `PENDING_FALLBACK_ENROLLMENT`. Never create "temporary users" disconnected from HR records.

The backup path must receive accurate initial department/roles under least privilege. If permission proof is absent, grant minimal onboarding rights under a dedicated procedure or defer sensitive resource access.

### 10.2 Mover

During role changes, update entitlements on both primary and backup. A common flaw: `finance-approver` is removed at the primary IdP but remains on the backup IdP due to sync lag. The user regains old rights upon failover.

Therefore, record **desired state** and change versions, confirm updates/removals at each system, alert on lag, check policies at access time, and fail closed if the secondary path cannot prove up-to-date permissions for sensitive transactions.

### 10.3 Leaver

Leaver events mandate checking backup paths. A successful disable at the primary IdP may **not** lock the user out of the secondary IdP, local emergency accounts, SaaS sessions, or separate M2M credentials.

Recommended control workflow:

1. Receive termination event with stable subject ID and effective time.
2. Set revocation state in the IAM source of truth; durably persist the event.
3. Dispatch revoke/disable to **all** linked authentication paths, including MFA factors/recovery codes, backup IdP, app sessions, and SCIM targets where applicable.
4. Read back state at each target; assign `CONFIRMED_DISABLED` only after execution evidence arrives.
5. For failing targets, run bounded retries and escalate by deadline; independently block sensitive permissions where possible.
6. After the outage ends, reconcile and measure the actual **residual access window**.

Never mark Leaver processing complete just because a message was enqueued. Check sessions/tokens issued prior to disablement; unexpired JWTs can still be accepted if APIs lack independent revocation mechanisms.

### 10.4 SCIM Does Not Replace Verification at Each Enforcement Point

SCIM synchronizes accounts and groups to target apps. If a target SCIM endpoint fails or the directory has not synced, requests await retry. For fallback, track separately:

| Hop | State to Know | Evidence |
|---|---|---|
| HR → IAM | Was the JML event recorded? | Event ID, effective time, desired state |
| IAM → primary IdP | Confirmed new account/role? | Appropriate readback or transaction log |
| IAM → backup IdP | Is backup state sufficiently fresh? | Confirmation + version/freshness |
| IAM/SCIM → target app | Account/group/disabled enforced? | Target readback |
| Session/token enforcement | Are old permissions still usable? | API/SSO tests, revocation metrics |

## 11. User Experience When Switching to Fallback

Interfaces must explain clearly and avoid steering users onto a less secure path unintentionally:

1. When primary login fails, show a clear service disruption notice and support guidance.
2. Display only **backup methods actually enrolled and available for the account** per verified system state, while avoiding excessive disclosure about account existence.
3. If using a secondary federation route, verify official domains/apps, defend against phishing, and never ask users to send passwords/OTPs via chat.
4. Communicate scope limitations if fallback sessions permit only selected features.
5. Provide pre-published support contact paths independent of the broken SSO.
6. Upon return to normal, require appropriate re-authentication and announce that fallback mode has ended.

UI messaging should distinguish **authentication service outage** from **invalid credentials** to curb retry storms and account lockouts.

## 12. Fallback Authentication Operational Runbook

### Phase A — Verify the Incident

1. Run synthetic logins across primary IdP, each MFA method, directory, and application SSO paths.
2. Pinpoint the exact failing component: endpoint, region, dependency, method, user cohort.
3. Verify backup path independence; do not activate if it shares the broken dependency.
4. Check for signs of compromise; if key/account intrusion is suspected, prioritize security response over shifting trust automatically.
5. Lock down affected user/workload scope, allowed actions, duration, and approver.

### Phase B — Activate the Backup Path

1. Activate the prepared backup route or method per approved change/runbook.
2. Run synthetic transactions: test authentication, prove subject binding, check tenant, role/scope, and session expiry.
3. Run **negative cases**: Leaver accounts, disabled accounts, wrong issuer/signature tokens, and revoked roles must be denied.
4. Verify auditing, Security alerts, and traceability of fallback activations and sessions.
5. Expand scope incrementally; monitor auth success and safety before widening.

### Phase C — Operate in Degraded Mode

1. Monitor fallback sign-in rate, login errors, account mapping errors, token validation failures, and latency.
2. Track **staleness** of JML revocations, groups/attributes, and SCIM targets; prioritize Leavers.
3. Block privileged actions when required evidence is missing; never elevate rights due to an incident.
4. Rate-limit access and detect credential stuffing/abuse on backup endpoints.
5. Protect and audit support/helpdesk channels, especially MFA reset and recovery requests.

### Phase D — Failback and Incident Closure

1. Verify primary stability with end-to-end transactions, not just health endpoints.
2. Sync and reconcile accounts, roles, groups, sessions, recovery methods, credentials, and SCIM targets across both paths.
3. Return the backup path to standby per policy; revoke or expire temporary sessions/credentials.
4. Review logs of fallback activations, privileged actions, changes, and audit errors.
5. Rotate emergency credentials if policy requires; revoke break-glass access.
6. Document timeline, actual RTO, fallback duration, impact scope, residual access, and remediation actions.

## 13. Telemetry, SLIs/SLOs, and Alerting

### 13.1 Metrics to Measure

| Metric | Meaning | How It Is Used |
|---|---|---|
| Primary authentication success rate | Share of primary auths succeeding | Detect per-flow outages |
| Fallback eligibility rate | Share of users eligible with fallback prepared | Spot enrollment gaps |
| Fallback authentication success rate | Valid fallback transactions succeeding | Measure real backup availability |
| Fallback sign-in latency p95/p99 | Completion time on backup path | Monitor user experience and load |
| Recovery flow completion and fraud alerts | Valid recovery rate, suspicious requests | Prevent support from becoming an attack vector |
| Identity binding mismatch | Backup login failing to map subject | Prevent wrong-identity or cross-tenant access |
| Revocation propagation delay | Time for disable/role removal to reach backup IdP/apps | Manage Leaver risk |
| Residual access age | Remaining access past revocation time | Evaluate security correctness |
| Break-glass use | Count, activator, scope, duration | Audit privileged access |
| Failback completion | Temp sessions/credentials closed and state converged | Exit criteria for incident closure |

### 13.2 Measuring Failures Accurately

Rejecting forged tokens, wrong passwords, policy-disabled users, or insufficient roles is **not** an availability error. Conversely, IdP timeouts, failed MFA challenge delivery, or unreachable identity stores are availability errors for valid transactions.

Alongside service SLOs, define **safety targets**: for example, `0` Leaver logins via fallback past the revocation deadline, or 100% audit and review for every break-glass activation. Actual numbers and thresholds must align with organizational risk and system capability.

Measure `fallback availability` with realistic synthetic journeys containing at least one **positive case** and **negative cases** (disabled, wrong-tenant, invalid token, privileged action). Returning 200 on every request does not pass.

## 14. Testing and Drilling Fallback Paths

| Scenario | What to Verify | Evidence |
|---|---|---|
| User loses primary MFA method | Registered backup factor works; no unauthorized MFA bypass | Login trace, method, assurance, audit |
| Primary MFA gateway disconnected | Alternate channel is truly independent and policy-compliant | Dependency map, failure injection |
| Primary IdP down | Backup IdP/broker resolves subject accurately; actions stay within scope | Token issuer, subject binding, app access |
| Primary directory unavailable | Permissions are not granted from overly stale secondary account state | Freshness/version, denied privileged action |
| Token from untrusted issuer | Rejected even during primary outage | JWT signature/`iss`/`aud` validation |
| SAML assertion invalid signature or replay | Rejected | SP validation logs |
| Leaver disabled at primary | Cannot sign in via fallback; no leftover roles | Per-identity/target evidence |
| Mover loses privileged role | Backup route does not retain old role past deadline | Policy decisions, replication lag |
| Recovery code reused twice | Second attempt fails; alerts if suspicious | Attempt logs |
| Helpdesk targeted by social engineering for MFA reset | Verification and approval controls prevent takeover | Recovery case logs, approvals |
| Backup IdP shares failed MFA | Detect non-independent fallback; behave safely | Dependency validation |
| Break-glass during SSO/PAM failure | Scoped rescue access works and logs fully | Session logs, post-incident revocation |
| Primary recovers after outage | Failback, session cleanup, identity reconciliation complete | Readback, audit, user journey |

For each test, define **stop conditions** if unauthorized permissions or data exposure are observed. Test within authorized environments and scope using test accounts; avoid real user data where unnecessary.

### An End-to-End Test Scenario

Suppose a company has IdP A (primary), IdP B (backup), and an expense-approval application:

1. Pre-enroll a test employee in both A and B with the same internal subject and approved memberships.
2. Simulate outage of A; sign in via B, confirm issuer B trust is valid and maps to the right user.
3. Verify viewing expense requests works if policy allows, while high-value approvals are blocked without step-up or sufficiently fresh entitlement data.
4. Trigger a Mover event revoking `expense-approver`; intentionally delay sync to B.
5. Confirm approvals are denied rather than honoring the stale role past acceptable limits.
6. Trigger a Leaver event revoking both IdPs and app sessions per app mechanics; verify login at B is denied.
7. Restore A, reconcile B/SCIM/sessions, verify audits, and exit fallback mode.

Success criteria require **correct authentication experience and zero unauthorized permissions**, not merely login success counts.

## 15. Common Anti-Patterns

**"If the IdP fails, disable MFA for a few hours."** This opens an account takeover window. Prepare backup factors or an independent auth path with matching assurance.

**"Accept tokens from any issuer if the primary fails."** Dropping `iss` and key trust invites forged/cross-tenant tokens. Accept only pre-configured, verified issuers.

**"Link two accounts using client-submitted email."** Causes identity confusion or account takeover. Require identity binding from canonical identifiers and trusted evidence.

**"Having a backup IdP in another region is enough."** Both IdPs may share one directory, MFA provider, or DNS. Inspect the actual dependency tree.

**"Extend JWT lifetime to a month to survive outages."** Expands the residual access window for Leavers/Movers. Availability must balance revocation obligations.

**"Fallback accounts automatically inherit all admin roles."** Never use emergency states to widen permissions. Grant only approved scopes with MFA, TTL, and audit.

**"An account disabled on primary is definitely disabled on backup."** Sync can lag or fail. Confirm at every path and enforcement point.

**"Full recovery via email support is fine."** Email itself may rely on the broken SSO or be compromised; recovery requires multi-step identity verification per policy.

**"Once the primary IdP is back, nothing else needs doing."** Close temporary sessions, revoke emergency credentials, reconcile JML states, and inspect audits.

## 16. Fallback Authentication Implementation Checklist

### Design

- [ ] Defined which failures fallback addresses: MFA factor, IdP, directory, network, or device?
- [ ] Tested that backup paths share no critical dependencies with failing primary paths?
- [ ] Accurate trust configuration for issuer/certificate/metadata, audience/redirect, and identity mapping?
- [ ] Fallback accounts enrolled with verification and clear ownership?
- [ ] Policies defined for assurance, allowed actions, session TTL, step-up, and fail-closed?

### Lifecycle and Permissions

- [ ] Joiners who have not finished proofing/provisioning cannot automatically expand permissions?
- [ ] Movers lose old permissions across primary, backup, and targets within deadlines?
- [ ] Leavers blocked across primary IdP, backup IdP, local accounts, recovery methods, and related sessions?
- [ ] SCIM, roles/attributes, and revocations track per-target status, retries, and readback?
- [ ] Service accounts have suitable backup issuer/credential paths that are revocable?

### Operations

- [ ] Synthetic tests cover both successful logins and tokens/accounts/roles that must be denied?
- [ ] Alerts configured for fallback activation, identity mismatch, stale revocation, and break-glass?
- [ ] Support channels, anti-social-engineering recovery procedures, and drilled runbooks exist?
- [ ] Failback, session/credential cleanup, audit, and reconciliation run before incident closure?
- [ ] Measured RTO, user errors, and residual access window for backup paths?

## 17. Case Studies

### Case A — Backup FIDO2 Key While the IdP Is Down

An employee has two registered security keys. The primary IdP suffers a 20-minute database outage; the user proposes using the second key for SSO login.

**Question:** Why might the second key not help? If the organization has a secondary IdP, what must be prepared beforehand so authentication still guarantees the same subject and permissions?

*Hint:* Separate factor failure from IdP failure, secondary issuer trust, identity binding, lifecycle synchronization, and policy assurance.

### Case B — Mover and Stale Permissions on the Secondary IdP

An employee transfers out of Finance at 09:00. The primary IdP removes `finance-approver`, while the secondary IdP has not received the update. At 09:10, the primary suffers an outage and logins shift to the secondary IdP.

**Question:** What risk arises? Which transactions must be blocked? How do you measure permission convergence to confirm remediation is complete?

*Hint:* Desired state, entitlement version, target confirmation, fail closed for sensitive decisions, and residual access.

### Case C — Helpdesk Tricked into Switching MFA

A caller contacts support claiming to be an administrator who lost both devices. The caller wants MFA switched to a new phone number "to handle an urgent incident."

**Question:** Which verification steps, approvals, permission limits, and alerts are needed? Why should you never trust a new phone number supplied solely by the caller?

*Hint:* Social engineering, recovery assurance, separation of duties, verified contact channels, time limits, and session review.

### Case D — Leaver Still Accessing Existing Sessions

The IdP disabled a departing employee, yet a SaaS app retains an active session cookie and APIs accept JWTs issued by the IdP before disablement.

**Question:** Why is IdP disablement insufficient? What measures shrink the residual window? What must be measured upon entering and exiting fallback?

*Hint:* Session invalidation, access token TTL, SCIM targets, authorization enforcement checks, audit, and reconciliation.

## 18. Key Takeaways

**Fallback authentication** is a **backup authentication mechanism operating within controlled trust boundaries**, not skipping verification when IAM fails. A design delivers value only when it bypasses the actual broken dependency, proves the right subject, binds identities accurately, preserves permission boundaries, and supports revoking resulting accounts or sessions. For IAM serving Joiner–Mover–Leaver, fallback success must be judged simultaneously by **authentication availability** and **access-control correctness**, especially for Movers and Leavers.
