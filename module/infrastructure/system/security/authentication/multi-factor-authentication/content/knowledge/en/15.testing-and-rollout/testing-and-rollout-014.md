# Roadmap for Migrating from Weak Methods to Phishing-Resistant MFA

## 1. Purpose of the Transition

TOTP and SMS OTP reduce some risks of compromised passwords yet remain vulnerable to real-time phishing proxies or code forwarding; SMS also carries number-porting/SIM-swap risks. Methods built on FIDO2/WebAuthn—when implemented and verified properly for origin, RP ID, challenge, signature, and user verification as required—elevate phishing resistance. Migrating is not merely adding a "Sign in with passkey" button, but **transforming assurance policies, factor lifecycles, and fallback paths**.

This lesson lays out a roadmap from surveying weak methods, piloting phishing-resistant MFA, cohort-based enforcement, and testing downgrade elimination through post-rollout review. The topic is general security, independent of programming language or specific vendor.

## 2. Current-State Discovery Before Changing Anything

Inventory users, account types, currently used methods, supported devices, enrollment/recovery policies, and dependent applications. Pull metrics from the IdP and apps, distinguishing **enrolled** from **actively using the method** and **sessions meeting assurance**.

Specifically examine:
- Standard logins and step-up for privileged operations.
- SSO apps, VPNs, legacy APIs, CLIs, and mobile apps.
- Users on shared computers, unmanaged personal devices, screen readers, or lacking smartphones.
- Admin and break-glass accounts, plus non-human (service/workload) accounts.
- Email/SMS/help-desk recovery channels that could undermine the new policy.
- Constraints regarding hardware keys, synced passkeys, attestation, user verification, and device management per threat model.

Do not claim all passkeys hold identical assurance properties in every environment. Distinguish synced passkeys, device-bound hardware security keys, and user verification policies, along with risks in platform account recovery or sync ecosystems.

## 3. Defining Target States and Assurance Objectives

Set targets per resource: baseline for regular users, phishing-resistant for admins and critical transaction approvals, authentication freshness windows, allowed factor types, and exception conditions. Targets must be enforced at the resource/API layer, not only in the UI.

Example transition state flow:

~~~text
DISCOVERED -> ELIGIBLE -> ENROLLMENT_PENDING -> PHISHING_RESISTANT_READY
    -> ENFORCED -> WEAK_METHOD_RESTRICTED -> WEAK_METHOD_RETIRED
                       \-> EXCEPTION_TIME_BOUND (approval + audit)
~~~

Every state transition requires evidence: new factor has proven possession, login/step-up paths actually work, recovery is viable, and policy has been verified across every application. Never delete a user's TOTP/SMS before ensuring a risk-appropriate valid access option exists, yet never allow weak fallbacks indefinitely.

## 4. Secure Enrollment Process

Have users enroll strong factors inside a session authenticated at the active policy threshold and risk evaluation. The server issues a fresh WebAuthn challenge, checks origin/RP ID, attestation if required by policy, public key/credential ID, and appropriate user verification. Mark ACTIVE only after registration and readback succeed.

When bootstrapping from an account currently using SMS/TOTP, weigh the risk of phishing session hijacking during enrollment: an attacker could try binding their own passkey. Depending on assurance requirements, apply extra verification steps, out-of-band notifications, monitored waiting periods, or approved assisted processes. Never treat an existing OTP as absolute identity proof.

Enroll a secure backup factor, instruct users on key safekeeping, and test on real devices. Users must know how to recognize phishing, reject unfamiliar prompts, and contact support without ever sharing secret codes.

## 5. Risk-Based Rollout

| Phase | Scope | Exit criteria |
| --- | --- | --- |
| Preparation | App mapping, compatibility, baseline, help-desk runbook | No known dangerous bypasses |
| Pilot | Trial admin group and representative users | Passkeys/keys work across devices, accessibility, recovery |
| High priority | Admins, sensitive privileges, and step-up | Phishing-resistant policy enforced at API/SSO |
| Expansion | Eligible employee and partner cohorts | Completion rates and support capacity met, no assurance downgrade |
| Retire weak methods | Restrict then remove from sensitive paths | No weak paths remaining as bypasses |
| Steady operations | Reviews, training, revocation, incident drills | Metrics and audits have clear owners |

Some applications or users need transition time; manage exceptions per subject, resource, expiration, and rationale, with compensating controls. An "organization-wide exception" is not a valid solution when the goal is eliminating phishing.

## 6. Testing Against Downgrades

Attackers do not need to break WebAuthn if they can invoke legacy SMS or TOTP via APIs, outdated mobile apps, misconfigured IdP SSO mappings, or weak recovery workflows. Mandatory test matrix:

| ID | Scenario | Expected |
| --- | --- | --- |
| M01 | User enforced on passkeys picks SMS via old UI | Rejected if disallowed by policy |
| M02 | Direct API call submits `method=sms` | Cannot bypass policy |
| M03 | SSO token has `amr` with password/otp only | Does not satisfy phishing-resistant requirement |
| M04 | Old session persists after policy tightened | Stepped up or denied at resource |
| M05 | Lost passkey, triggers email-only recovery | Follows risk-appropriate proofing workflow, no auto-grant |
| M06 | Password-only session tries replacing factor | Rejected if policy mandates strong step-up |
| M07 | Revoked FIDO2 credential | All replicas reject old assertion |
| M08 | Passkey assertion has wrong origin/RP ID | Rejected even if credential ID exists |
| M09 | User verification unmet | Does not elevate to UV-required level |
| M10 | New SSO IdP lacks assurance mapping | Fail closed, never auto-assign strong |
| M11 | Emergency exception expires | Enforcement resumes automatically |
| M12 | Device lacks WebAuthn support | Approved legitimate access path exists without backdoors |

Test login, token issuance, token refresh, admin operations, recovery, and enrollment. Hiding the SMS button in the UI is insufficient; policy must be enforced server-side.

## 7. Transitioning with SSO and Session Assurance in Mind

If a user holds an SSO session predating a policy upgrade, applications must not treat that SSO session as phishing-resistant proof. Map `amr`/`acr`/`auth_time` per specific IdP and verify actual methods exercised; for OIDC, validate issuer/audience/nonce/signature before evaluating assurance. For SAML, validate `AuthnContext`/timestamps and assertion trust.

When policy demands fresh authentication, verify step-up genuinely occurs. Refresh tokens or silent sign-ins must never self-elevate assurance. If an IdP cannot prove a strong method, sensitive applications must reject or invoke an appropriate flow rather than trusting a claim label.

## 8. Do Not Neglect Recovery and Accessibility

Moving to phishing-resistant MFA does not mean forcing everyone to own a specific smartphone. Support suitable options such as hardware keys, backup factors, and verified recovery workflows; assess device costs, traveling users, assistive technologies, and organizations with shared computers.

Recovery must prove identity commensurate with account risk, log audits, enforce approvals, and enforce TTLs; where break-glass is needed, enforce least privilege, time limits, monitoring, and post-review. Never recover with a weak perpetual link, as doing so negates the entire MFA upgrade.

Run lost-device drills before turning off legacy methods, checking revoked factors, old sessions, and owner notifications.

## 9. Effectiveness Metrics and Release Gates

Measure the share of users holding sufficiently strong factors, **the share of actual sessions/operations meeting required assurance**, weak-fallback rates, policy denials due to low assurance, completion rates by device/group, recovery tickets, step-up latency, and phishing/bypass detections. Never cite "passkeys enrolled" rate alone to claim the entire system is phishing-resistant.

A rollout gate requires: zero high-severity bypasses, accurate token/SSO mappings, rehearsed recovery, adequate accessibility and support capacity, owned policies/exceptions, and re-running M01–M12 whenever apps or IdPs change. Upon incidents, pause rollout or revert to an approved scoped configuration; never silently turn off MFA across the organization.

## 10. Practical Exercises

1. Build a migration plan for an organization currently at 60% TOTP, 30% SMS, and 10% passkey; separate admins from general staff.
2. Create a test suite proving legacy API routes cannot invoke SMS once strong methods are enforced.
3. Design recovery for an employee losing their security key abroad—supportive yet not dangerously weaker than policy.
4. Describe how to detect when an IdP's `acr`/`amr` claims lack sufficient proof and trigger step-up.
5. Build a dashboard tracking enrollment, effective enforcement, fallbacks, security bypasses, accessibility, and support.

**Conclusion:** success means strong methods genuinely protect every critical path, weak methods are no longer bypasses, and users still retain safe, verifiable access and recovery options.
