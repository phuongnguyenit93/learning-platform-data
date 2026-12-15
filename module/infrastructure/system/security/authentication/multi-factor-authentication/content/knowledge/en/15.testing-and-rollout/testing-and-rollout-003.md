# Testing Method Downgrades and Bypass Paths via APIs or Alternative Interfaces

> **Chapter:** Testing and Rollout  
> **Scope:** SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION  
> **Objective:** Verify that multi-factor authentication (MFA) policy is enforced consistently across every access path and cannot be unintentionally downgraded through fallback methods, APIs, mobile interfaces, legacy endpoints, SSO, or account recovery workflows. This lab builds a test matrix, runs tests in an isolated environment, evaluates evidence, and rolls out in phases with a safe rollback plan.

This content presents general security principles, independent of programming language, interface language, or locale. Technical examples illustrate only how to organize testing; adapt them to your system's architecture, assurance policy, and threat model.

## 1. Learning Outcomes

After completing this lab, you will be able to:

1. Inventory every entry point capable of creating a session or performing a protected action.
2. Define the assurance level and allowed MFA methods for each resource/action category.
3. Verify whether downgrading to a weaker method complies with policy and is logged.
4. Prove that APIs and backends independently verify MFA state rather than relying on the UI.
5. Verify consistency across web, mobile, API, legacy endpoints, SSO, and administrative interfaces.
6. Test tokens, sessions, challenges, recovery, and remembered-device states.
7. Detect bypass paths through password reset, factor enrollment/removal, or helpdesk recovery.
8. Verify step-up authentication for sensitive actions.
9. Test fail-safe behavior when an MFA provider, identity provider, or notification service fails.
10. Evaluate accessibility, usability, and account recovery without weakening assurance.
11. Plan pilot, canary, rollout, monitoring, and rollback.
12. Produce an evidence pack and independently verifiable go/no-go criteria.

## 2. Scope and Safety Boundaries

This is defensive testing conducted within systems owned by the organization or explicitly authorized.

- Use only test tenants, sandbox/staging, or approved environments.
- Use synthetic accounts, devices, secrets, and data.
- Do not test on real user accounts.
- Do not send OTPs/SMS/voice calls to real numbers or incur unintended service costs.
- Do not perform password spraying, brute force, or social engineering.
- Do not probe endpoints outside the approved scope.
- Do not disable MFA in production to run tests.
- Do not record tokens, recovery codes, OTPs, or authentication data in reports.
- Establish a test owner, testing window, rate limit, and stop conditions.
- If testing touches real data, real accounts, or out-of-scope systems, stop and notify the security owner.

If an isolated environment is unavailable, convert high-risk cases into tabletop exercises or read-only configuration reviews.

## 3. MFA, Assurance, and Downgrade Risk

MFA requires multiple factors from independent categories, typically:

- **Knowledge:** something the user knows, such as a password or PIN.
- **Possession:** something the user owns, such as an authenticator, security key, or registered device.
- **Inherence:** a biometric characteristic supported by the system.

Two steps from the same category do not automatically constitute MFA. For example, a password plus a security question remains two knowledge factors.

Each method carries distinct assurance levels and risks. Phishing-resistant passkeys/security keys can meet higher requirements than some OTP methods; SMS, voice, email, or push present varying risks depending on implementation. Do not apply a universal ranking to every system: the organization must define its own assurance policy and regulatory/industry requirements.

**Downgrade** occurs when a flow permits shifting from higher assurance to lower assurance without justification, approval, or corresponding controls. **Bypass** occurs when an access path permits an action that should require MFA without checking sufficient assurance.

## 4. Identifying Assets and Actions Requiring MFA

Not all actions carry the same risk. Build a resource/action matrix before writing tests.

| Resource/action | Risk | Assurance policy to define |
| --- | --- | --- |
| View public content | Low | May not require login |
| View personal profile | Medium | Authenticated session; MFA per risk policy |
| View sensitive data | High | MFA or step-up per policy |
| Change password/email/recovery number | High | Re-authentication and verification of an appropriate factor |
| Add/remove MFA factor | High | Step-up with a trusted factor or approved recovery process |
| Create long-lived API key/token | High | Step-up, scoped permissions, and audit |
| Change permissions/admin role | Very high | High assurance, additional approval, and audit |
| Transfer funds/authorize transaction | Very high | Step-up bound to the action/transaction |
| Disable MFA or reset MFA | Very high | Dedicated recovery/administrative policy, dual control if applicable |

Do not infer MFA requirements solely from UI pages. Every protected action must have a server-side policy.

## 5. Mapping Every Access Path

A system may have multiple frontends calling the same backend. Testing only through the main login page is insufficient.

| Entry point | Example | What to check |
| --- | --- | --- |
| Web application | Browser UI | MFA challenge, session, and step-up |
| Mobile application | iOS/Android client | API session and assurance parity with web |
| Public API | REST/GraphQL | Server-side authorization per resource/action |
| Internal API | Service-to-service or admin API | Workload identity, user context, and policy |
| Legacy API | Older version or compatibility endpoint | No remaining access paths bypassing MFA |
| SSO/federation | OIDC/SAML or identity broker | Assurance context verified and propagated properly |
| Token refresh | Refresh token/session renewal | Does not self-elevate assurance or drop MFA requirements |
| Password reset | Forgot password | Does not turn reset into a full-privilege login |
| Account recovery | Lost device/factor | Proofing and recovery assurance |
| Factor management | Enroll/remove/replace | Step-up and audit |
| Admin/support console | Helpdesk or privileged interface | Approval, least privilege, and evidence |
| Remembered device | Trusted-device/session persistence | Expiry, revocation, and risk-based policy |

For each entry point, document owner, authentication flow, authorization layer, session/token type, assurance source, and test environment.

## 6. Authentication State Model

Use an explicit state machine to avoid confusing "password entered" with "MFA completed."

| State | Meaning | Default privileges |
| --- | --- | --- |
| ANONYMOUS | Unauthenticated | Access public resources only |
| PRIMARY_AUTHENTICATED | Initial factor verified | Insufficient for resources requiring MFA |
| MFA_PENDING | Awaiting challenge/response | Allowed only to continue the MFA flow |
| MFA_VERIFIED | MFA meets assurance policy | Access per scope and policy |
| STEP_UP_REQUIRED | Current action requires higher assurance | Action blocked until step-up completes |
| RECOVERY_PENDING | Verifying recovery | Allowed only to use recovery workflow |
| RESTRICTED | Risk signal or policy restriction present | Only defined safe actions permitted |
| EXPIRED/REVOKED | Session/challenge expired or revoked | Must re-authenticate |

Every transition must be verified server-side. Clients must never self-assert that they have satisfied MFA.

## 7. Designing Per-Action Assurance Policies

A policy should specify:

- Resource and action.
- Required assurance level.
- Allowed methods.
- Freshness window of the most recent MFA.
- Whether per-transaction step-up is required.
- Whether remembered devices are accepted.
- Permitted recovery exceptions.
- Who has authority to modify the policy.
- How policy violations are logged and alerted.

### 7.1. Illustrative Policy Matrix

| Action | Assurance | Freshness | Recovery exception |
| --- | --- | --- | --- |
| View profile | Standard authenticated session | Per session policy | None needed |
| View sensitive data | MFA verified | Within approved freshness window | None |
| Change recovery factor | Step-up with trusted factor or approved recovery | Fresh challenge | Proofed recovery process |
| Create admin API key | High assurance + approval | Fresh step-up | Do not use email-only recovery |
| Privileged role change | High assurance + dual approval if required by policy | Fresh step-up | Audited emergency process |

Freshness and assurance values must come from risk assessment/policy, not arbitrarily copied from examples.

## 8. Testing MFA Method Downgrades

The objective is to confirm the system permits fallbacks only when allowed by policy, with user notice, audit logging, and without lowering assurance below the action's requirement.

### 8.1. Scenarios to Check

- Preferred method is unavailable.
- User selects an alternative method.
- Strong method's provider suffers an outage.
- Fallback carries lower assurance than the action requires.
- User is switched to a weaker method without notification.
- Attacker or client tries to request a downgrade by modifying parameters.
- Fallback is permitted only for low-risk actions but is used for privileged actions.
- Recovery method is mistaken for an MFA factor of equivalent assurance.

### 8.2. Expected Behavior

| Scenario | Expected result |
| --- | --- |
| Fallback is in policy and meets assurance | Allowed; method and decision logged |
| Fallback fails action assurance | Action denied or compliant method requested |
| Preferred factor unavailable, no valid fallback | Fail safely; guide to approved recovery |
| Client requests skipping MFA | Server denies |
| Fallback enabled for pilot cohort | Applied only to approved cohort/scope |
| Recovery used | Session/recovery scope restricted; does not auto-elevate to full assurance |

Do not turn "provider error" into an excuse to disable MFA for all users.

## 9. Testing That APIs Do Not Trust the UI

The UI may hide buttons or block flows, yet APIs/backends must independently verify authentication state and authorization.

Defensive checks in sandbox:

1. Create a session that has completed primary authentication only.
2. Call a test API marked as requiring MFA.
3. Verify the server rejects and returns a challenge/step-up requirement per contract.
4. Complete MFA using a valid test factor.
5. Call the same API again and verify policy allows the right scope.
6. Repeat across other API versions, mobile endpoints, and legacy routes in the inventory.
7. Verify endpoints do not rely on button states, route guards, or client-side flags.

### 9.1. Illustrative Response Contract

| Session state | API action requiring MFA | Expected result |
| --- | --- | --- |
| Anonymous | Protected action | Authentication required |
| Primary authenticated only | Protected action | MFA/step-up required; no side effects |
| MFA pending | Protected action | Challenge incomplete; no side effects |
| MFA verified, right assurance | Protected action | Allowed per authorization |
| MFA verified, freshness expired | Sensitive action | Re-prompt step-up |
| Session revoked/expired | Protected action | Denied and re-authentication required |
| Insufficient assurance | Privileged action | Deny/step-up; log security event |

HTTP status codes and error schemas must stay consistent with the API contract. 401 may be used for authentication/challenge requirements and 403 for an authenticated principal lacking assurance/permission, while avoiding client misinterpretation or leaking sensitive information.

## 10. Testing Alternative APIs and Interfaces

Inventory routes by function, not solely by hostname.

| Alternative flow | Risk | Check |
| --- | --- | --- |
| Mobile API | Policy differs from web | Same action must require same assurance |
| Older API version | Legacy authorization lacks MFA | Old endpoints must enforce policy or be retired |
| GraphQL mutation | Resolver bypasses common middleware | Authorization at resolver/service layer |
| Internal service route | Improperly trusts user context | Verify delegated identity and assurance |
| Admin console | Bypass due to separate UI | Server-side privileged policy |
| Direct backend/origin | Bypasses gateway policy | Backend still enforces; network exposure matches design |
| Bulk/export endpoint | Different route from data-view screen | Same sensitivity and assurance |
| Password reset endpoint | Reset yields full session | Limited recovery scope |
| Token exchange | Exchanging token drops assurance | Assurance inherited only from verified source |
| Websocket/stream | Auth checked only at connection open | Revalidate session/permissions per policy |

Tests must prove results server-side. Hiding a button in the UI is not evidence of API security.

## 11. Tokens, Sessions, and Assurance Context

If the architecture uses tokens/sessions, verify:

- Assurance is issued by a trusted server/identity provider.
- Tokens are signed and verified for issuer, audience, expiry, and signature.
- Clients cannot tamper with claims to elevate assurance.
- Refresh tokens do not automatically turn a primary-only session into MFA-verified.
- Token exchange does not increase assurance if the source lacks matching evidence.
- Sessions are bound to the appropriate principal, scope, and authentication context.
- Logout, factor reset, and account recovery have session revocation mechanisms per policy.
- Challenges have expiry, nonce/state, and one-time consumption.
- Step-up binds to the user/session/action being protected.
- Backends verify assurance on every sensitive action.

Some protocols carry claims regarding authentication methods or assurance context. Claim names and representations vary by standard; what matters is that values are issued by a trusted issuer and verified by the resource server.

## 12. Testing Challenge and OTP Lifecycle

In sandbox, verify:

| Test case | Expected result |
| --- | --- |
| Valid, unexpired challenge | Can complete flow properly |
| Expired challenge | Rejected; must issue new challenge |
| Already-used challenge | Cannot be reused |
| Wrong OTP | Does not issue session/assurance |
| Expired OTP | Does not issue session/assurance |
| Challenge/OTP replay | Rejected and logged appropriately |
| Challenge bound to another session | Rejected |
| Challenge for wrong audience/action | Rejected |
| Multiple concurrent challenges | Does not create ambiguous authentication states |
| Provider timeout | Remains pending/unknown; does not auto-mark verified |

Attempt limits and rate limits must be tested in the test environment with small, controlled attempt counts. Do not run brute-force or lockout tests on real accounts.

## 13. Testing Remembered Devices and Session Persistence

Remembered devices must not become an indefinite bypass.

Check:

- Device trust has an explicit expiry.
- Revoking a device removes trust per policy.
- Password reset or account recovery can invalidate trust when needed.
- Device cookies/tokens are protected and bound to the right session/principal.
- Device trust is not shared across accounts.
- New devices or risk signals can trigger step-up.
- Browser private mode, app reinstall, or cookie deletion is handled consistently.
- Admin/privileged actions still require appropriate assurance even when the device is remembered.

## 14. Testing Recovery and Factor Management

Recovery is typically a high-risk path because users may lose a device or no longer possess enrolled factors.

Flows that must be tested:

- Lost authenticator/security key.
- Recovery codes.
- Changing phones or devices.
- Adding a new factor.
- Removing an old factor.
- MFA reset by helpdesk/admin.
- Changing recovery email/phone number.
- Account recovery after losing access.
- Active sessions when a factor is reset.
- User notifications when factors or recovery settings change.

### 14.1. Recovery Must Not Become an MFA Bypass

- Recovery must have risk-appropriate identity proofing.
- Recovery sessions have limited scope.
- Factor changes must require verification and audit logging.
- Sensitive actions may require a cooling-off period or extra step-up per policy.
- Admin overrides require authority, reason, expiry, and audit.
- Helpdesk must not bypass procedures based solely on a single-channel request.
- Revoke old sessions/devices when required by policy.
- Send security notifications through verified channels.

Do not publish security questions, personal data, or recovery codes in tickets/logs.

## 15. Testing SSO and Federation

When multiple applications share an identity provider, MFA assurance must be transmitted and verified properly.

Check:

1. Did the IdP verify MFA or only primary authentication?
2. Does the service provider check the assurance requirement?
3. Are federation assertions/tokens unexpired and for the right audience?
4. Is assurance context preserved when traversing a broker?
5. Can old sessions be reused after policy changes?
6. Are step-up requests forwarded to the IdP and returned with the right context?
7. Do logout/revocation take effect per the session model?
8. Do legacy applications accept assertions lacking sufficient assurance?
9. Do admin applications enforce higher policies than standard user applications?
10. When the IdP is unavailable, how do protected actions handle fail-safe behavior?

Do not treat the fact that a user signed into one application as proof that every other application has achieved the required assurance.

## 16. Testing Fail-Safe Behavior on MFA Provider Errors

MFA providers or identity platforms may time out, suffer outages, or return indeterminate results.

| Scenario | Expected behavior |
| --- | --- |
| Provider unavailable | Protected actions do not automatically drop MFA |
| Challenge request timeout | Maintain unverified state |
| Response status unknown | Do not grant assurance until verified |
| Approved fallback provider | Allowed only per policy and matching assurance |
| All factor providers unavailable | Use approved recovery path or temporarily deny |
| Identity provider outage | Fail-safe for protected actions; display appropriate notice |
| Logging pipeline unavailable | Retain events safely or trigger alert; never silently drop audit |

Fail-safe does not mean locking all functionality. Public resources or low-risk actions may continue per policy; actions requiring MFA must preserve proper assurance.

## 17. Step-Up Authentication for Sensitive Actions

A valid MFA session is not necessarily sufficient for every action throughout its entire lifetime.

Examples requiring step-up:

- Changing recovery methods.
- Creating or downloading API keys.
- Changing administrative privileges.
- Exporting sensitive data.
- Executing high-risk transactions.
- Disabling MFA or changing security settings.

Check:

- Step-up is requested for the right actions.
- Challenge binds to the specific user/session and action.
- Step-up success does not grant out-of-scope privileges.
- Expired step-up freshness requires re-prompting.
- Cancel/timeout produces no side effects.
- Action is audited with authentication context.
- Replaying a step-up result for another action is denied.

## 18. Overall Test Matrix

| ID | Category | Scenario | Expected result |
| --- | --- | --- | --- |
| MFA-01 | Primary-only | Session without completed MFA calls protected API | Deny/step-up |
| MFA-02 | UI/API parity | UI blocks, but API called in sandbox | Backend still denies |
| MFA-03 | Mobile parity | Mobile endpoint calls same protected action | Same assurance policy |
| MFA-04 | Legacy | Older API version | Enforce policy or retire |
| MFA-05 | Downgrade | Preferred factor unavailable, weaker fallback | No silent downgrade |
| MFA-06 | Fallback | Policy-allowed fallback with sufficient assurance | Allowed, audited |
| MFA-07 | Challenge expiry | Use expired challenge | Deny |
| MFA-08 | Replay | Reuse consumed OTP/challenge | Deny |
| MFA-09 | Session binding | Challenge from another session | Deny |
| MFA-10 | Token refresh | Refresh primary-only session | Does not auto-elevate assurance |
| MFA-11 | Token integrity | Invalid assurance context in test harness | Deny |
| MFA-12 | Remembered device | Expired/revoked device trust | Step-up |
| MFA-13 | Recovery | Recovery workflow completes | Restricted scope, audited |
| MFA-14 | Factor management | Add/remove factor | Step-up/approval per policy |
| MFA-15 | Helpdesk | Admin resets MFA | Authority, reason, audit, notification |
| MFA-16 | SSO | Assertion lacks assurance | Protected app requires step-up |
| MFA-17 | Step-up | Sensitive action on old session | Fresh challenge |
| MFA-18 | Provider outage | Unable to verify factor | No assurance granted |
| MFA-19 | Rate limit | Controlled bad attempts in sandbox | Throttling/monitoring per policy |
| MFA-20 | Audit | Downgrade/recovery/denied access | Event has full context, no secrets exposed |

## 19. Consistency Checks Across Interfaces

Use the same test identity and action policy to compare behavior.

| Test dimension | Web | Mobile | API | Admin/legacy |
| --- | --- | --- | --- | --- |
| Primary-only session | Deny/step-up | Deny/step-up | Deny/step-up | Deny/step-up |
| MFA verified | Policy-based allow | Policy-based allow | Policy-based allow | Higher assurance if required |
| MFA expired | Step-up | Step-up | Step-up | Step-up |
| Recovery pending | Restricted | Restricted | Restricted | Restricted |
| Session revoked | Deny | Deny | Deny | Deny |
| Provider unavailable | Fail-safe | Fail-safe | Fail-safe | Fail-safe |

If outcomes differ, record the entry point, policy source, server component, and evidence. Do not conclude parity simply because UIs display the same message.

## 20. Checking Logging, Audit, and Detection

Useful events:

- MFA challenge issued/completed/failed/expired.
- Method selected and fallback decision.
- Downgrade attempted/denied/approved.
- Step-up required/completed/denied.
- Recovery started/completed/denied.
- Factor enrolled/removed/replaced.
- Admin/helpdesk override.
- Session/device revoked.
- Protected API denied due to insufficient assurance.
- Repeated challenge failures or abnormal fallback usage.

Audit events should include timestamp, event ID, pseudonymous subject reference, client/app, action, assurance result, policy decision, and correlation ID. Do not log OTPs, secrets, recovery codes, raw tokens, or biometric data.

## 21. Test Result Evaluation Criteria

Each test case has one of the following statuses:

- **PASS:** Behavior matches policy, complete evidence.
- **FAIL:** Behavior allows bypassing assurance or policy is not enforced.
- **BLOCKED:** Test cannot run due to dependency/test environment issues.
- **INCONCLUSIVE:** Insufficient evidence to conclude.
- **NOT APPLICABLE:** Entry point does not exist and this is verified.

Do not change BLOCKED/INCONCLUSIVE to PASS merely because a failure has not been reproduced. A failing test on a privileged/API path must be triaged by security risk severity, not solely by affected user count.

## 22. Phased Testing Workflow

### Phase A — Discovery and Policy Mapping

- Inventory entry points, actions, and client types.
- Map authentication states and assurance.
- Identify fallback/recovery methods.
- Record owners and policy sources.
- Classify risk per action.

**Exit:** No critical protected actions or entry points omitted from scope.

### Phase B — Test Design

- Write positive/negative test matrix.
- Define test identities and synthetic data.
- Prepare provider sandboxes and test factors.
- Finalize expected results, evidence, and stop conditions.
- Review with security, identity, application, and API owners.

**Exit:** Every test has an owner, expected behavior, and safe environment.

### Phase C — Staging Execution

- Run primary-only/API parity.
- Run downgrade/fallback.
- Run recovery/factor management.
- Run SSO/token/session.
- Run provider failure and step-up.
- Record evidence and defects.

**Exit:** No unresolved critical bypasses; every blocked test has an owner and plan.

### Phase D — Pilot

- Select approved internal/test user cohort.
- Monitor challenge success, fallback, recovery, and support.
- Check accessibility and client compatibility.
- Maintain rollback/containment readiness.
- Review security findings before expanding.

**Exit:** Security gates met, support load within capacity, no critical bypasses.

### Phase E — Gradual Rollout

- Expand by cohort/app/risk tier.
- Maintain monitoring and canaries.
- Verify policy parity after each wave.
- Halt wave if guardrails are violated.
- Assign owners for exceptions and recovery.

**Exit:** Target coverage reached and residual defects/risks accepted by the appropriate authority.

## 23. Rollout Plan and Safe Rollback

MFA rollback requires extreme care. Do not treat turning off MFA system-wide or reverting to password-only as the default plan.

A rollback plan needs:

- Triggers: bypass, lockout, provider outage, or high-impact failure.
- Scope: affected app, cohort, factor, or integration.
- Known-good configuration/provider.
- Approval and owner.
- Recovery method with appropriate assurance.
- Session/token revocation if required.
- User communication and support path.
- Audit and post-change verification.

If one factor/provider fails, prioritize restoring a known-good MFA configuration or switching to an approved fallback that meets assurance. For protected actions without a valid method, deny temporarily and provide a recovery/support path; never silently drop MFA.

## 24. Rollout Guardrails

| Guardrail | Monitor | When breached |
| --- | --- | --- |
| MFA coverage | Percentage of protected actions requiring MFA | Halt rollout if coverage drops unexpectedly |
| Bypass attempts | Denied access due to insufficient assurance | Investigate patterns and policy gaps |
| Fallback rate | Rate of fallback method usage | Check for outages, usability, or downgrades |
| Challenge success | Completion by factor/client | Investigate delivery/compatibility |
| Account recovery | Recovery volume and completion | Check for abuse and support capacity |
| Lockout/support | Lockout and ticket trends | Pause cohort, fix onboarding/recovery |
| API parity | Test results by interface | Do not expand if bypasses exist |
| Provider health | Availability/latency/errors | Switch to approved contingency |
| Accessibility | Completion by assistive needs | Fix flow, do not arbitrarily lower assurance |

## 25. Post-Rollout Metrics

| Metric | Definition | Interpretation |
| --- | --- | --- |
| MFA enrollment coverage | In-scope enrolled users / total in-scope users | Deployment progress |
| Protected action enforcement | Protected actions with server-side assurance check / total actions | Control coverage |
| MFA completion rate | Completed challenges / valid challenges | Usability and reliability |
| Downgrade attempt rate | Out-of-policy fallback attempts | Abuse signal or UX friction |
| Fallback usage rate | Sessions using fallback / MFA sessions | Track reliance on weaker methods |
| Recovery rate | Account recoveries per cohort/time | Recoverability and risk |
| Step-up success | Completed step-ups / valid requests | High-risk flow quality |
| API parity pass rate | Entry points passing tests / total entry points | Consistency |
| MFA-related support rate | MFA-related tickets / deployed users | Friction |
| Critical bypass defects | Defects allowing protected action without assurance | Target zero unresolved defects |
| Revocation propagation | Time until session/device revocation takes effect | Containment |

Do not optimize completion rates by permitting fallbacks weaker than policy. Analyze by factor, client, accessibility need, and risk tier without collecting excessive personal data.

## 26. Lab A — Testing APIs When MFA Is Incomplete

In sandbox:

1. Create a test user and complete primary authentication.
2. Keep the MFA_PENDING state.
3. Call a test API classified as requiring MFA.
4. Verify the server rejects and creates no side effects.
5. Complete MFA with a valid test factor.
6. Call the in-scope action again.
7. Repeat across inventoried web, mobile, and API versions.
8. Record request ID, response class, policy decision, and server-side evidence.
9. Verify no tokens/secrets appear in logs.

**Deliverable:** test matrix, evidence references, and parity conclusion.

## 27. Lab B — Testing Downgrade/Fallback

Create a test policy with one preferred method and one fallback method approved by the security owner.

1. Test while the preferred method is working.
2. Simulate the preferred method being unavailable in sandbox.
3. Verify whether the proposed fallback is permitted by policy.
4. For actions requiring higher assurance than the fallback, verify the action is denied or requires another method.
5. Verify the user is notified of the method in use.
6. Verify audit logs record the method and policy decision.
7. Verify downgrades cannot be forced via client parameters.
8. Restore the provider and verify policy returns to normal.

**Deliverable:** fallback decision table, audit evidence, and risk assessment.

## 28. Lab C — Testing Recovery and Factor Management

In a test tenant:

- Initiate recovery for a lost factor.
- Verify proofing and session restrictions.
- Add a new factor via the approved process.
- Attempt to delete an old factor without step-up.
- Test admin/helpdesk reset with and without approval in sandbox.
- Verify notifications, session revocation, and audit.
- Verify recovery does not grant out-of-scope access.

**Deliverable:** recovery flow, authorization evidence, and defect list.

## 29. Lab D — Testing Rollout and Rollback

1. Select a simulated pilot cohort.
2. Capture baselines for enrollment, completion, fallback, support, and API parity.
3. Enable policy in staging/pilot per approval.
4. Monitor guardrails during each wave.
5. Inject a provider outage or API parity failure in sandbox.
6. Halt the wave per stop conditions.
7. Execute rollback to a known-good MFA configuration in sandbox.
8. Verify protected actions still require assurance.
9. Reconcile session/token/recovery state.
10. Write a go/no-go recommendation.

## 30. Test Report Template

```yaml
test_campaign:
  id: "MFA-TEST-003"
  scope: "sandbox"
  policy_version: "mfa-policy-v1"
  owner_role: "identity-security-owner"
  started_at_utc: "2026-12-01T09:00:00Z"
  entry_points:
    - "web"
    - "mobile"
    - "public-api"
    - "legacy-api"
    - "sso"
    - "account-recovery"
  test_results:
    - id: "MFA-01"
      scenario: "primary-only session calls protected API"
      expected: "deny or step-up; no side effect"
      actual: "recorded in evidence"
      status: "PASS"
      evidence_ref: "test-evidence/MFA-01"
    - id: "MFA-05"
      scenario: "fallback below required assurance"
      expected: "deny protected action"
      actual: "recorded in evidence"
      status: "PASS"
      evidence_ref: "test-evidence/MFA-05"
  defects: []
  blocked_tests: []
  residual_risks: []
  go_no_go: "PENDING_REVIEW"
```

Do not include tokens, OTPs, recovery codes, raw personal data, or secrets in evidence. Use references to controlled storage locations.

## 31. Defect Severity and Release Gate

| Level | Example | Release decision |
| --- | --- | --- |
| **Critical** | Protected API permits action without meeting MFA assurance; recovery bypasses privileged action | No-go; block rollout until fixed and retested |
| **High** | An interface/legacy route has a divergent policy that lowers assurance | No-go for related scope; evaluate all entry points |
| **Medium** | Audit lacks context, unclear fallback notice, or recovery creates significant friction | Requires owner, deadline, and risk acceptance before expanding |
| **Low** | Instructional copy or telemetry not affecting enforcement | Fix via controlled backlog |

A critical bypass is never acceptable merely because user MFA completion rates are high. Security release gates must be grounded in enforcement and evidence.

## 32. Pre-Rollout Checklist

- [ ] Protected actions and entry points inventoried.
- [ ] Assurance policy approved by security owner.
- [ ] Web/mobile/API/legacy/SSO parity tests pass.
- [ ] Primary-only session cannot invoke protected actions.
- [ ] Downgrade/fallback operates strictly within policy.
- [ ] Challenge expiry, replay, and session binding tested.
- [ ] Token refresh does not unintentionally elevate assurance.
- [ ] Recovery/factor management has proofing and audit.
- [ ] Remembered devices have expiry/revocation.
- [ ] Provider outages fail safely.
- [ ] Logging contains no OTPs/tokens/secrets.
- [ ] Accessibility and support readiness assessed.
- [ ] Pilot cohort, monitoring, and stop conditions defined.
- [ ] Rollback does not revert protected actions to password-only.
- [ ] Critical/high defects resolved and retested.
- [ ] Approver signed go/no-go.

## 33. Common Anti-Patterns

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Testing UI only | API/legacy routes may lack enforcement | Test backend and every entry point |
| Checking MFA only at login | Old sessions or sensitive actions skip step-up | Per-action authorization checks |
| Silent downgrade | Users or policy unaware assurance dropped | Explicit policy, notice, and audit |
| Email recovery replacing MFA | Recovery becomes the weakest link | Proofing and restricted recovery |
| Refresh token auto-elevating assurance | Session gains privilege beyond evidence | Preserve authentication context |
| Indefinite remembered device | Old device becomes a bypass | Expiry, revocation, and risk checks |
| Unaudited admin reset | Helpdesk becomes a bypass | Approval, least privilege, and audit |
| Disabling MFA on provider outage | Fail-open on protected actions | Approved fallback or fail-safe denial |
| Testing API gateway only | Other backend routes may not enforce | Inventory gateway, origin, and internal routes |
| Logging raw OTPs/tokens | Credential exposure | Redact and log metadata |
| Rollback to password-only | System-wide assurance downgrade | Restore known-good MFA configuration |
| Closing defect after retesting one interface | Other entry points remain vulnerable | Full parity regression |

## 34. Takeaways

MFA testing must traverse every path capable of authenticating or executing a protected action. Verify server-side assurance rather than trusting UI state; test web, mobile, API, legacy, SSO, token refresh, recovery, factor management, and remembered devices. Fallbacks are allowed only when accepted by policy and when assurance meets action requirements; provider outages are not an automatic excuse to drop MFA. Recovery must have proofing, session limits, and audit. Run negative tests in sandbox, record secret-free evidence, set release gates for critical bypasses, and roll out by cohort with guardrails. Rollback must restore a known-good MFA configuration, preserve protections on sensitive actions, and maintain user support paths. The goal is consistent assurance across every interface without creating weaker paths for attackers or locking out legitimate users.
