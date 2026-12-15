# Test Matrix by Method, Account Type, and Policy

## 1. Why One Successful Login Case Is Not Enough

An application may verify TOTP properly for employees while letting administrators use SMS despite policy mandating phishing-resistant methods; or reject legitimate users while allowing a service account to log in through the user UI. A test matrix must cover **three combined dimensions**: authentication method, account type, and applicable policy. Add session state, device, risk, and lifecycle stage dimensions to test real boundaries.

The objective is not to generate every mathematical permutation at any cost. Prioritize combinations capable of lowering assurance, creating improper exceptions, skipping MFA, or locking out users. The matrix must explain why a request was accepted or denied and verify that decision on the server.

## 2. Standardizing Terms and Input Variables

**Method** does not always equal **factor**. Passwords and PINs generally both belong to the knowledge category; SMS-delivered OTPs have phishing-resistance limitations and SIM-swap risks; user-entered TOTP is also vulnerable to real-time phishing proxies; FIDO2/passkeys with origin/RP ID validation offer phishing resistance that OTPs lack. Biometrics unlocking a local key do not mean the server receives and stores fingerprint templates.

**Account types** must separate at least:
- Standard internal users; guest/partner users; frontline staff.
- Privileged administrators and sensitive transaction approvers.
- Recovery/emergency access accounts governed by dedicated processes.
- Service accounts and workload identities: do not apply interactive human MFA flows.
- Accounts not yet enrolled in MFA, enrolled, locked, under incident investigation, or holding a time-bounded exception.

**Policies** must be stated as testable requirements: permitted methods, minimum assurance level, maximum authentication age, resource groups, trusted devices, risk evaluation, and recovery mechanisms. "MFA enabled" is a configuration flag, not proof that a given session satisfied a specific policy.

## 3. Designing a Prioritized Matrix

An illustrative minimal set:

| Account | Method / state | Policy | Expected result |
| --- | --- | --- | --- |
| Employee | Valid TOTP | Baseline MFA for standard resources | May allow if policy accepts TOTP |
| Employee | Password + PIN | Requires two independent factors | Deny; not two factors |
| Administrator | SMS OTP | Mandatory phishing-resistant | Deny even if OTP is valid |
| Administrator | Compliant passkey, UV met | Mandatory phishing-resistant | Allow when all bindings and session are valid |
| Partner | Unregistered FIDO2 key | Enrollment and login | Reject credential not bound to account |
| Enrolled user | OTP from another session | MFA for current session | Deny |
| User with expired exception | SMS/weak steps | Active strong policy | Deny expired exception |
| Service account | No human interaction | Workload policy | Apply dedicated workload credentials, do not "bypass" human policy |
| User losing device | Valid recovery token | Recovery process | Enforce single use, TTL, and identity evidence |

Add negative cells: missing factor, insufficient token scope, revoked factor, disabled account, wrong tenant, cancelled session, exceeded attempt limits, disabled method, and forged requests modifying only a JSON field.

Each cell must be defined specifically enough to test. The "allow" column must yield appropriate session scope/claims, not just HTTP 200; the "deny" column must confirm no valid post-authentication token or cookie exists.

## 4. Policy Engine and Authoritative Decision Source

In real systems, policy may live in the IdP, application, API gateway, or a combination. Establish an authoritative decision source and prevent "split brain": where the IdP demands a passkey yet an internal API merely trusts `mfa=true` sent by the client. The server must verify assurance/trust from verifiable authentication outputs, sessions, and audiences rather than trusting self-asserted browser claims.

Design a decision function to test against the same rule set:

~~~text
authorize(request, account, session, policy):
    assert account.active
    assert request.tenant == account.tenant
    assert session.valid && session.bound_to(account)
    require policy.allowed_methods.includes(session.auth_method)
    require session.assurance >= policy.required_assurance
    require session.auth_time meets policy.freshness_window
    require transaction_context bound if policy.requires_transaction_binding
    return ALLOW only if every applicable requirement passed
~~~

This is conceptual pseudocode, not production implementation. Comparing assurance levels is not necessarily simple numeric arithmetic: maintain a mapping table of methods and actual outcomes rather than treating a client-sent "AAL2" string as proof.

## 5. Test Data Generation Strategy

Isolate data by tenant to test account mix-ups. For each account, prepare synthetic/lab factors without real secrets. Seed credentials in states: active, pending confirmation, revoked, expired, lost, compromised. Seed sessions in states: pre-MFA, post-MFA, expired, low-assurance satisfied, high-assurance satisfied, stale step-up, and sessions created on other devices.

Use **pairwise testing** to reduce permutations for regression testing, while mandating retention of every high-risk combination from the threat model: admin + weak method; recovery + method replacement; trusted device + new policy; cross-tenant + SSO; legacy API + mandatory MFA. Never let a pairwise algorithm drop these cases.

Example extensible test manifest:

~~~yaml
- case: ADMIN_SMS_DENIED
  account_type: privileged
  method: sms_otp
  policy: phishing_resistant_required
  expected:
    decision: deny
    issued_session: false
    audit_reason: insufficient_authentication_method
- case: STAFF_TOTP_ALLOWED
  account_type: workforce
  method: totp
  policy: baseline_mfa
  expected:
    decision: allow_if_session_bound
    audit_reason: policy_satisfied
~~~

YAML is an illustrative fixture; system structures may vary. Avoid committing seed secrets or printing them in CI logs.

## 6. Verification Gates Before Marking PASS

For passing cases, verify: right account, right tenant, right policy version, method genuinely verified, challenge unexpired/unconsumed, accurate assurance/claims issued, protected cookies, and audit event containing a correlation ID. For denial cases, check no token is issued, no old session is accidentally elevated, no secondary API returns success, and error messages do not leak secret factors.

Especially test **consistency between UI and API**. The same policy invoked via web, mobile, CLI, GraphQL/REST, and legacy endpoints must produce equivalent outcomes. Hiding the SMS button in the UI is insufficient; attackers can still call the API requesting `method=sms`.

If the organization uses trusted-device or remember-device features, test switching devices, resetting cookies, losing keys, policy changes, expiration, and signing into another account on the same machine. Never turn a browser cookie into an indefinite waiver of all step-up checks.

## 7. State Transitions and Policy Changes

Matrices must examine more than static snapshots. Build transition chains:

1. New account -> enroll factor -> verify enrollment -> first session.
2. Factor reported lost -> revoke -> log in with old factor -> attempt to enroll new factor.
3. User group migrates to stronger policy -> old session still alive -> access resource requiring step-up.
4. User with temporary exception -> exception expires -> attempt using token with old claims.
5. SSO provider changes configuration -> downstream app receives old claims -> require new session with sufficient assurance.

Evidence must show the new policy takes effect at the resource boundary, including session refreshes. Never assume logout or fresh login always occurs immediately after a configuration change.

## 8. Test Permissions and Data Protection

Test fixtures must use dedicated tenants/accounts, never real phones or production users' backup codes. CI runners should only have permission to create test data, never modify production policies. Collect logs without storing raw OTPs, recovery codes, private keys, or biometric data. Synchronize timestamps; record exact application, policy, and provider versions.

When a test fails, reports must specify inputs, preconditions, expected, actual, reproduction steps, assurance impact, and remediation owner. Avoid vague notes like "MFA failed" because they cannot pinpoint what to fix.

## 9. Exercise and Checklist

**Exercise:** Given a company with two tenants, two account groups, three methods (TOTP/SMS/passkey), and three policies (baseline/privileged/step-up), create 12 prioritized test cases including at least four negative cases for bypass or downgrade. Add lost-device state, expired exception, and stale SSO session. Explain how to pick the minimal set while still covering high risks.

**Acceptance checklist:** every account type has a clear policy; methods do not miscount factors; positive/negative tests exist; user/tenant/session bindings verified; API enforcement tested; recovery/enrollment tested; claims/assurance/freshness evidence collected; zero bypasses remain; and failures are documented with enough detail to investigate.

A strong matrix turns the promise "MFA is mandatory" into verifiable assertions: who, using which method, on which resource, in what state and timeframe, with what outcome.
