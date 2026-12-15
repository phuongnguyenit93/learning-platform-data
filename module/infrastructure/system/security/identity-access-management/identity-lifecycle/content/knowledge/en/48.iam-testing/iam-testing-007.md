# Testing Authentication Policy in IAM Identity Lifecycle

## 1. Objectives and Scope

An **authentication policy** is the rule set determining **who may authenticate, by which methods, under what conditions, and when higher assurance verification is required**. These rules are typically enforced by the Identity Provider (IdP), Single Sign-On (SSO) system, VPN gateway, applications, or an access control layer. Authentication policy testing must prove legitimate users can sign in with required mechanisms while cases failing policy are blocked.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, the Joiner–Mover–Leaver lifecycle alters sign-in eligibility: Joiners activate only after verification and effective date; Movers may require stronger MFA or restricted access under new roles; Leavers must be blocked from signing in and have existing sessions handled. Testing must link HRIS/IAM states to the IdP, SSO, SCIM, RBAC/ABAC, service accounts, and audit trails to reduce residual access.

**Distinguish two control layers:**

- **Authentication (AuthN):** proves who the principal is, e.g., password combined with MFA, passkey, or certificate authentication.
- **Authorization (AuthZ):** after authentication, decides whether the principal is permitted to perform an action on a resource.

Successful SSO login does not mean permission to view sensitive data. Conversely, a locked account cannot be evaluated merely by inspecting RBAC groups; new sign-ins and existing access paths must both be tested.

## 2. Translating Rules into a Test Oracle

To construct test cases, the IAM team must obtain an approved **policy baseline** and actual deployment parameters: user groups, device types, access locations, authentication methods, risk levels, effective dates, session policies, and exception handling.

Example hypothetical policy:

| Context | AuthN Requirement | Outcome When Unmet |
|---|---|---|
| Active employee, standard internal app | SSO and MFA per current policy | Block or require additional factor |
| Accessing administrative functions | Phishing-resistant MFA or approved strong mechanism | Do not issue admin session |
| Unmanaged device | Device trust condition prior to sensitive access | Block or restrict per policy |
| High sign-in risk | Step-up, additional verification, or block | Prevent bypassing controls |
| Employee prior to effective date | No operational access granted | Deny even if account is pre-provisioned |
| Suspended/terminated account | Block new sign-ins | Do not issue new sessions |
| Service principal | Workload identity, certificate, or controlled key | Never use human interactive MFA flows |

Examples illustrate only **how to build an oracle**, without mandating every organization use identical MFA methods. For each test case, record policy ID/version and the expected cause for ALLOW, CHALLENGE, or DENY. Never hardcode uniform behavior across all applications when architectures differ in session, token, and policy support.

~~~text
if identity.status not in allowedIdentityStates:
    decision = DENY
elif now < identity.effectiveAt:
    decision = DENY
elif not satisfies(requiredAuthenticationStrength, authenticationContext):
    decision = CHALLENGE_OR_DENY
elif not satisfies(deviceAndRiskConditions):
    decision = CHALLENGE_OR_DENY
else:
    decision = ALLOW_AUTHENTICATION

# Resource decisions are evaluated separately by authorization policy.
~~~

States, assurance levels, and challenge branches must map to the active IdP. When mandatory attributes are missing, tests must verify safe handling against the baseline—typically denying sensitive access when conditions cannot be evaluated.

## 3. End-to-End Testing Flow

~~~mermaid
flowchart TD
    U[User / Workload] --> R[Sign-in Request]
    R --> I[IdP: Resolve Identity and Status]
    I --> C[Evaluate Context: Risk, Device, Location, App]
    C --> P[Authentication Policy]
    P -->|Reject| D[DENY + Audit]
    P -->|Step-up Required| M[MFA / Step-up]
    M -->|Failed| D
    M -->|Passed| S[Issue Session / Token]
    P -->|Eligible| S
    S --> A[Application Validates Token/Session]
    A --> Z[Authorization via RBAC / ABAC]
    Z --> T[Test Action ALLOW / DENY]
    T --> L[Audit, Readback, Measure SLA]
~~~

Observe four checkpoints: **identity source** (HRIS/IAM status), **IdP decision** (how policy evaluates), **session/token state** (whether actually issued), and **application enforcement point** (whether requests are accepted). When policy conditions change during Mover/Leaver, test existing sessions too.

## 4. Test Fixtures and Environment

Create synthetic identities for categories: Joiner before start date, active employee, privileged administrator, transferring employee, expired contractor, suspended, Leaver, user with temporary exception, and workload identity. Prepare at least one standard resource and one sensitive resource to measure policy impact.

For devices/context, prepare managed, unmanaged, compliant, non-compliant, low/high risk, and varied network origins as supported by the test tenant. Geographic risk or device posture conditions should be simulated solely via supported test hooks; production networks or accounts should never be used.

Each test case includes:

| Field | Purpose |
|---|---|
| `caseId`, `identityId` | Trace test case and synthetic identity |
| `policyId`, `policyVersion` | Bind outcome to policy version |
| `lifecycleState`, `effectiveAt` | Joiner/Mover/Leaver status |
| `appId`, `resource` | Protected target |
| `authMethod`, `mfaContext` | Authentication method and assurance evidence |
| `deviceContext`, `riskContext` | Device and risk attributes |
| `expectedDecision` | ALLOW, CHALLENGE, or DENY |
| `actualDecision`, `observedAt` | Observed outcome and timestamp |
| `evidence`, `correlationId` | Verification logs and evidence |

Never include plaintext passwords, OTPs, private keys, refresh tokens, or access tokens in reports. If test credentials are needed, store them in a secret manager and use tightly scoped accounts.

## 5. Policy Testing Across the JML Lifecycle

### Joiner

New hires may have accounts provisioned before their start date to prepare work tools. Tests must verify **separation between account existence and sign-in capability**. Before `effectiveAt`, login is blocked per policy. Only after HR verification, reaching the effective date, and completing mandatory prerequisites may the user start an appropriate session.

Test missing verification, missing approval, expired activation invites, accounts lacking MFA enrollment, and duplicate emails. Never skip verification merely because SCIM created the user successfully.

### Mover

When transferring from a standard role to an administrative role, authentication strength may need to increase. Tests confirm **step-up** genuinely occurs before sensitive actions, even if the user already holds a low-assurance SSO session. When losing privileges, verify sessions holding stale claims no longer permit out-of-scope actions.

Changes to `department`, `region`, `deviceTrust`, or policy groups can alter login requirements. Verify out-of-order events do not restore legacy policy after newer states apply.

### Leaver

After a valid, effective Leaver event, all new interactive logins are denied. Test separately with password, passkey, MFA, and SSO from linked applications. Attempt using sessions, refresh tokens, and access tokens issued before Leaver; verify they are handled per revocation architecture and SLA, without assuming IdP disablement instantly invalidates every JWT.

If a Leaver occurs before an outdated Joiner/Mover event is processed, the system must not re-grant permissions or issue sessions for the terminated identity.

## 6. Testing Authentication Methods and MFA

Test suites must evaluate factor ordering and failure outcomes accurately:

| ID | Scenario | Expected |
|---|---|---|
| A01 | Sign in with permitted method | ALLOW when all conditions are met |
| A02 | Wrong password or auth proof | DENY, no session created |
| A03 | MFA required but unenrolled | Block or guide safe enrollment per policy |
| A04 | Wrong, expired, or repeated failed MFA | No token issued; attempts throttled per policy |
| A05 | MFA passes but risk/device fails | Other conditions not bypassed |
| A06 | Admin uses low-assurance method | Require step-up or DENY |
| A07 | Temporary MFA exception expired | Exception no longer usable |
| A08 | MFA recovery/reset | Ensure subject verification and matching audit |
| A09 | MFA satisfied in older session | Step-up if resource requires higher assurance |
| A10 | Account suspended post-login | Session restricted or revoked within SLA |

**Phishing-resistant** and **standard MFA** represent distinct assurance levels. If policy mandates strong methods like security keys or compliant passkeys, SMS OTP must not be treated as equivalent by default. Specific enforcement depends on the IdP and approved policy set.

In recovery testing, avoid exposing identity existence via overly detailed error messages; also assess rate limiting, temporary lockouts, and auditing. Never write automated tests that lock out real accounts en masse.

## 7. Conditional Access: Device, Network, and Risk

Conditional access commonly combines identity state, device posture, network origin, application, resource type, and risk signals. Build a decision table to test individual conditions and combinations:

| Identity | Device | Risk | Application | Illustrative Expectation |
|---|---|---|---|---|
| Active | Compliant | Low | Standard app | ALLOW with sufficient AuthN |
| Active | Unmanaged | Low | Sensitive app | DENY or restricted access |
| Active | Compliant | High | Sensitive app | Step-up or DENY |
| Admin | Compliant | Low | Admin console | Strong assurance required |
| Suspended | Compliant | Low | Any | DENY |
| Terminated | Compliant | Low | Any | DENY |

This is an example matrix for policy testing, not a universal rule across organizations. When risk data is missing or changes mid-login, verify the IdP handles it consistently without accidentally failing open for sensitive resources.

Also test SSO sessions created before a device became non-compliant. If the architecture re-evaluates only at session creation or refresh, verify convergence deadlines and supplemental restrictions per policy.

## 8. SSO, Token, and Session Policies

For SSO, test ID tokens/access tokens or assertions according to the protocol used by the application. For OIDC, baseline checks at appropriate resources/clients include issuer, audience, signature, `exp` lifetime, `nbf` timestamp if present, nonce/state in applicable flows, and policy claims. For SAML, verify signature, audience, recipient, time windows, and replay protection per the active profile.

Key tests:

1. Valid tokens from the right issuer/audience are accepted within their validity window.
2. Expired, not-yet-valid, wrong-audience, or wrong-issuer tokens are rejected.
3. Sessions are bounded by idle timeouts and absolute timeouts per policy.
4. Refresh token rotation/revocation prevents unauthorized session extension.
5. Logout and back-channel/front-channel logout (if supported) invalidate corresponding session usability.
6. After JML state transitions, old sessions/tokens are restricted within SLA; use real tokens against APIs to verify.
7. During IdP outages, failover must never bypass critical security conditions.

**Technical warning:** Self-contained JWTs may still be accepted by resource servers until expiry when servers validate only signatures and claims. If early revocation is required, the architecture must support live state checks or appropriate TTLs. Tests must reflect this characteristic rather than drawing conclusions solely from `account.disabled=true`.

## 9. Testing Special Subjects and Service Accounts

Service accounts, workload identities, and machine-to-machine flows generally **lack human interactive MFA**. Test their authentication policies via certificates, client credentials, workload federation, key usage rights, token lifetimes, and secret rotation.

Cases to include: expired secrets, invalid or revoked certificates, wrong workload audience, requests from untrusted environments, ownerless service principals, or revoked invocation rights. When an owner undergoes Mover/Leaver, tests must verify that person's secret management access is removed and a new owner is approved; never shut down live applications blindly without a plan.

For break-glass accounts, verify exception policies per approved design: logging, monitoring, recovery procedures, and scope of use. Never treat exceptions as a way to bypass the entire authentication policy.

## 10. Comprehensive Test Matrix

| Case | Event / Condition | Expected | Priority |
|---|---|---|---|
| T01 | Joiner before effective date | Cannot sign in | Very High |
| T02 | Eligible Joiner, valid MFA setup | Appropriate session issued | High |
| T03 | Mover to admin, low-assurance session | Step-up before sensitive privileges | Very High |
| T04 | Mover demoted, token holds stale claims | No out-of-scope actions past SLA | Very High |
| T05 | Leaver: password and new SSO | No new session issued | Very High |
| T06 | Leaver: old refresh/access tokens | No access past approved deadline | Very High |
| T07 | Suspended account | AuthN blocked per policy | Very High |
| T08 | MFA failed/expired | No session/token issued | High |
| T09 | Phishing-resistant MFA required | Weak method fails requirement | Very High |
| T10 | Non-compliant device | Decided per conditional policy | High |
| T11 | High risk and missing attributes | Never fail-open past baseline | Very High |
| T12 | Stale Mover event after Leaver | Account not reactivated | Very High |
| T13 | Break-glass per approved exception | Scoped properly, full audit | High |
| T14 | Wrong/expired workload credential | No M2M token issued | High |
| T15 | IdP policy changes mid-session | Enforced and timed out within SLA | High |

Each test records actual outcomes alongside policy ID/version and correlation ID; distinguish AuthN failures from AuthZ DENY outcomes to pinpoint the layer needing remediation.

## 11. Test Automation Example

Python pseudocode example for JML state and MFA test cases. Clients, time controller, and `eventually` are implemented by the test harness:

~~~python
def test_authentication_policy_jml(hris, idp, app, policy):
    user_id = "test-person-808"
    hris.set_status(user_id, "ACTIVE")
    idp.set_test_context(user_id, device="COMPLIANT", risk="LOW")

    # Sign-in with sufficient MFA is permitted.
    session = idp.test_sign_in(user_id, auth_method="APPROVED_MFA")
    assert session.allowed
    assert app.call_with_session(session, "profile.read").allowed

    # Step-up for sensitive actions.
    admin_attempt = idp.test_sign_in(
        user_id, auth_method="PASSWORD_ONLY", resource="admin.console"
    )
    assert admin_attempt.challenge_required or admin_attempt.denied

    # Relationship terminated: new sign-ins blocked.
    hris.publish({
        "eventId": "leave-808-v9", "version": 9,
        "personId": user_id, "type": "LEAVER",
        "effectiveAt": policy.test_effective_at,
    })
    eventually(
        lambda: idp.is_disabled(user_id),
        timeout_seconds=policy.disable_sla_seconds,
    )
    assert idp.test_sign_in(user_id, auth_method="APPROVED_MFA").denied
    eventually(
        lambda: app.call_with_session(session, "profile.read").denied,
        timeout_seconds=policy.session_revoke_sla_seconds,
    )
~~~

This is pseudocode; the test harness must ensure `effectiveAt` has elapsed, honor policy, avoid relying purely on mocks, and use synthetic data. When step-up requires selecting a specific method, assertions must match the organization's IdP responses rather than using generic statuses.

## 12. Auditing, Operations, and PASS Criteria

An authentication policy test case passes when **the AuthN decision matches the rule**, MFA/assurance proof is valid, sessions/tokens are issued or rejected properly, application outcomes reflect policy, and JML changes take effect within SLA.

Logs should include: synthetic subject ID, policy ID/version, correlation ID, timestamp, method (without secrets), essential risk/device context, allow/challenge/deny decision, lifecycle event source, and related errors. Avoid logging personal data or overly granular device signals unnecessarily.

When the policy engine returns DENY yet the application still accepts an old session, report an **enforcement** or **session revocation** failure rather than declaring the entire authentication policy passed. When an HRIS event updates while the IdP still treats the account as active, report a lifecycle sync failure. Reconciliation, retries, and alerts must pinpoint gaps between desired policy and observed state.

## 13. Hands-on Exercise

Simulate employee `test-person-808` holding an IdP account, accessing a standard app and an admin console via SSO. Initially an active employee with enrolled MFA; later promoted to an administrative role, and finally offboarded.

1. Design policies for the standard app, admin console, compliant/non-compliant devices, and high/low risk levels.
2. Attempt sign-in with an approved method and a low-assurance method; verify step-up prompts at the admin console.
3. Promote the user to an admin role; try using a low-assurance session created prior to the Mover event.
4. Mark the device non-compliant while a session is active and measure when policy conditions take effect.
5. Issue a test session/token before Leaver; post-Leaver, check new sign-ins, refresh tokens, and existing sessions against SLA.
6. Send an old Mover event after Leaver; prove no session is issued for the terminated identity.
7. Summarize `caseId, policyVersion, identityState, authContext, expected, actual, observedAt, deadline, evidence, outcome`.

Separate failures across HRIS/IAM, IdP policy decisions, token issuance, and application enforcement in the report. Authentication policy testing succeeds when the right identity authenticates at the right assurance level at the right time, while invalid identities or contexts are provably and auditably blocked.
