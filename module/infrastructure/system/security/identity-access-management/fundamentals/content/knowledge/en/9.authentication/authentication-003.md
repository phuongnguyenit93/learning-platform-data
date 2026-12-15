# Multi-factor authentication — Multi-Factor Authentication

## 1. What does MFA protect?

**Multi-factor authentication (MFA)** requires evidence from at least two different authentication factor categories. The goal is to ensure that knowing or stealing a single secret is not enough to complete authentication.

For example, An uses a password to log in to the HR portal. If that password is leaked at another service, an attacker might try it on this portal. When the portal also requires evidence from an authenticator An controls, having only the password is insufficient for access.

OWASP distinguishes three basic factor categories: something you know, something you have, and something you are. Two secrets from the same category do not automatically form MFA. [OWASP Multifactor Authentication Cheat Sheet — Introduction](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#introduction).

MFA reduces the risk of account takeover, but its effectiveness depends on the method and the entire lifecycle. An OTP entry screen does not protect the system if an API allows bypassing it or if a helpdesk can arbitrarily disable MFA requirements.

## 2. Distinguishing factors from steps and devices

| Factor category | Meaning | Examples |
|---|---|---|
| Something you know | A secret the user knows | Password, PIN used in its proper role |
| Something you have | Control of an authenticator or key | TOTP device, security key, medium holding a private key |
| Something you are | Characteristic matched via biometrics | Fingerprint or face within an appropriate mechanism |

Three concepts must be kept distinct:

- **Number of steps:** how many interactions the user performs.
- **Number of devices:** how many physical objects participate.
- **Number of factor types:** which categories of evidence are actually verified.

In an educational example, a password followed by a PIN on the same website is two steps, yet both belong to the “know” category. Two different passwords do not create two factor types either. Conversely, a single authenticator can combine key possession with a PIN or biometric to perform a multi-factor authentication event.

NIST SP 800-63B-4 permits a multi-factor authenticator or a combination of single-factor authenticators according to the requirements of the applicable assurance level. Risk signals such as IP or location do not replace an authentication factor. [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

Do not infer MFA solely from a UI with two input fields. Trace how the evidence is generated, what the verifier checks, and which account the evidence is bound to.

## 3. Common implementation approaches

| Illustrative combination | How the user proves identity | Points to evaluate |
|---|---|---|
| Password + TOTP | Knows password and can generate codes from seed | Seed protection, time sync, attempt limits, and replay prevention |
| Password + SMS code | Knows password and receives code at registered number | SIM swap/number hijacking risk, delivery infrastructure, and alternatives |
| Password + push approval | Knows password and responds from bound device | Request binding, preventing accidental approvals, and push fatigue |
| Password + cryptographic key | Knows password and creates proof with bound key | Protocol, key source, presence or user verification requirements |
| Passkey with appropriate user verification | Uses key unlocked by PIN or biometric | Checking user verification result and profile requirements |

This table guides analysis rather than concluding that every configuration in a row achieves the same assurance level. CISA notes that forms of MFA do not share identical resistance to attacks; phishing, push bombing, and phone number hijacking affect methods differently. [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf).

### 3.1. TOTP is not a server-sent SMS code

TOTP generates codes from a shared secret and a time factor; the code-generating device does not need to receive a new SMS for each login. The verifier has the necessary data to compute and verify codes under the mechanism. [RFC 6238 — Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238.html).

The QR code used during TOTP enrollment typically carries the information needed to set up the seed. If the QR image is exposed, someone else can have the same basis for generating codes. Scanning a QR code does not prove the factor is safely bound; the workflow also needs confirmation and proper state transitions.

### 3.2. Passkeys can unify the experience while still using multiple factors

FIDO explains that passkeys can combine key control with a PIN or biometric when the RP requires user verification. Biometric information in a local verification mechanism does not need to be sent to the website as a fingerprint or face image. [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/).

A touch to confirm user presence does not by itself prove user verification occurred. The server must check the result provided by the protocol according to policy. Likewise, do not infer that “no password entered” equals “only a single factor”.

## 4. Independence and limits of evidence

MFA aims to prevent a single leaked secret from being sufficient for access. However, factors can still be affected together by a single incident.

For instance, if both the password and a copy of the TOTP seed reside in the same vault that an attacker fully compromises, both can be obtained simultaneously. This does not make every shared-device usage non-MFA; it shows the need to assess common compromise points, protection capabilities, and recovery paths.

Biometrics must also be understood within their concrete mechanism. NIST does not treat a biometric characteristic by itself as a standalone authenticator; its use is tied to a physical authenticator and related requirements. [NIST SP 800-63B-4 — AAL2 Permitted Authenticator Types](https://pages.nist.gov/800-63-4/sp800-63b/aal/#aal2).

In design, ask: if one component is compromised, can the attacker obtain both pieces of evidence? If a phone is lost, what path remains for the legitimate user to regain access? If support is socially engineered, can they replace every factor?

## 5. Enrollment and factor binding are security operations

Authenticator binding establishes the link between an authenticator and an account. NIST requires managing records of bound authenticators, their characteristics, and lifecycle events; adding an authenticator requires corresponding authentication conditions and procedural notifications. [NIST SP 800-63B-4 — Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/).

For TOTP, an illustrative flow might include:

1. Identify the correct account and authorization to perform enrollment.
2. Create setup details for the new authenticator in a pending state.
3. The user configures the app and provides a confirmation code.
4. The server verifies the code using an appropriate mechanism.
5. Only after success mark the factor as active.
6. Provide backup instructions and necessary notifications.

This is a design example, not a mandatory algorithm for all authenticator types. For public-key credentials, registration follows a different protocol and requires checking outcomes per that protocol.

Do not assume any arbitrary session is enough to replace all authenticators. If a session is stolen, an attacker can bind their own factor and lock out the real user. Post-enrollment factor addition must be designed differently from bootstrapping a brand-new account that has no factors yet.

An unconfirmed record should not automatically appear as an eligible method to satisfy MFA. Conversely, if a user cancels enrollment, pending setup data must be handled per policy to avoid leaving behind an unintended activation path.

## 6. Backend must distinguish pending and completed states

Consider an application requiring a password plus TOTP for An. An illustrative state sequence is:

```text
ANONYMOUS
  → Valid password
MFA_PENDING
  → Valid TOTP, right subject, right transaction, and unexpired
AUTHENTICATED_FOR_POLICY
```

State names are chosen for the example. The key point is that privileges in `MFA_PENDING` must be restricted. It may allow continuing the challenge or canceling, but must not permit reading profiles that require completed MFA.

Pending transactions must be bound to subject, purpose, expiration, and authentication progress. Clients must not arbitrarily swap `subjectId` or send `mfaComplete=true` to substitute for evidence.

For example, the first request verifies An's password, but the OTP request sends `userId=Binh`. If the server pulls the user from the new field without transaction binding, the two steps can be mismatched. Individually valid proofs do not form valid authentication for the same subject.

In multi-instance architectures, transaction state and one-time proof consumption must be coordinated. Do not merely store flags in one instance's memory and assume the next request always hits that same instance.

## 7. OTP and push require controls beyond matching

NIST specifies requirements per authenticator type, including throttling against guessing, validity limits, and replay resistance where applicable. OTP or out-of-band requirements must be implemented according to the proper mechanism; do not reuse one plain string comparison for every proof type. [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

In a TOTP test suite, test wrong codes, codes outside the allowed window, already-used codes, and two concurrent requests. Client clocks must not arbitrarily dictate the time trusted by the verifier.

With push, approval responses must be linked to the appropriate request. Users need enough context so they do not approve a request initiated by someone else. Unlimited prompt resends can turn fatigue or misclicks into an acceptance.

CISA describes number matching as a mitigation against blind approvals and push fatigue. It does not make every push mechanism phishing-resistant. [CISA — Implementing Number Matching in MFA Applications](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implement-number-matching-in-mfa-applications-508c.pdf).

Do not log OTPs, seeds, private keys, or recovery codes. Operational metrics should use outcomes, method types, and appropriately handled transaction IDs rather than secret values.

## 8. MFA does not mean phishing-resistant in all cases

A short code entered manually by a user can be captured via a fake site and immediately forwarded to the real service. Being “one-time” prevents certain post-use replays, but does not by itself prevent first-time use of the code by an attacker.

CISA distinguishes phishing-resistant methods from conventional OTP or push. Number hijacking risks affect SMS/voice, while push bombing exploits prompt approvals; the threats are not identical. [CISA — Threats to MFA](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf).

For example, a message claiming to be from “IT support” asks An to read a TOTP code over the phone. If An provides the code in time, an attacker who has the password can complete login. This is not a bug in the TOTP generation algorithm; the evidence was relayed to an unauthorized party.

Therefore, user guidance, support channels, and method selection must go together. Do not claim “MFA is enabled so every phishing attack fails”.

## 9. Sessions, step-up, and alternate login paths

After an authentication event, a session maintains interaction without repeating every factor on each request. Session secrets and reauthentication have their own lifecycles. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

An application can require step-up when performing sensitive actions. For instance, An is already logged in to view profiles, but when changing recovery options, policy requires reauthenticating with an appropriate level and freshness.

An internal context record might split fields like this. This is an illustrative schema, not a standard claim set:

```yaml
subjectId: subject-an
authenticationContext:
  policyId: customer-login-v3
  completedMethods:
    - PASSWORD
    - TOTP
  completedAt: 2026-11-26T03:00:00Z
  state: COMPLETE
authorizationContext:
  tenantId: tenant-a
  roles:
    - CUSTOMER
```

Do not infer a specific AAL solely from an array of method names. You must evaluate the complete authenticator, verifier, protocol, and policy under the applicable standard. Timestamps must also carry clear semantics: token issuance time is not always the time the user actively performed MFA again.

If using an IdP, the RP must receive and verify trusted information sufficient for its policy. A successful redirect does not by itself prove the desired method or freshness. Result interpretation must be agreed upon with the IdP; missing data should not be treated as satisfied.

Also inventory web, mobile, legacy APIs, fallback local logins, and recovery paths. An account marked “MFA enabled” does not mean every actual entry path enforces MFA.

## 10. Recovery and revocation must be designed before factor loss

Losing a phone, breaking a key, or replacing a device are normal operational events. NIST distinguishes binding, loss, theft, compromise, and recovery events; recovery methods must meet the conditions of the account and applicable level. [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

In an enterprise example, An has a registered backup authenticator or separately protected recovery codes. When the phone is lost, the system uses an appropriate workflow to recover and bind a new authenticator. Knowing An's name, department, or public employee ID must not automatically suffice to turn off MFA.

Distinguish password reset from recovering a lost factor. If reset is only meant to change the password, it must not automatically delete a required TOTP factor. If a recovery flow allows replacing a factor, define the required evidence, authority, notifications, and post-change state.

When an old authenticator is reported lost or compromised, the system must address its usability per procedure. In an account takeover incident, you must also examine existing sessions and recovery changes created by the attacker; merely setting a new password may not restore full control.

Do not let backup options become an arbitrary weak choice on every login. Support exceptions must be logged and clearly scoped; support staff should not invent an uncontrolled bypass path.

## 11. A complete access decision example

A hypothetical payout management application has three conditions for editing payout recipients: completing the required MFA policy, sufficiently fresh authentication, and permission to edit the target payout account.

An logs in with a password, has not yet entered TOTP, and sends a request to edit a payout recipient. The backend must deny or require completing the missing step, even if the UI already displays An's name.

After An completes MFA, a request targeting an account in a different tenant must still be denied due to lack of authorization. MFA proves authentication, not ownership of all resources.

If An's session is too old under the operation's policy, the application requires an appropriate reauthentication step. This is a documented policy decision, not an ad-hoc OTP prompt on certain screens.

Decisions must trace back to subject, resource, policy, and authentication events. A flag like `mfa=true` without clear provenance or timestamp is hard to use when explaining such decisions.

## 12. Test cases that uncover bypass paths

The cases below are suggestions for a test application, not a certification checklist for a standard:

| Scenario | Outcome to verify |
|---|---|
| Correct password and valid additional factor | Completes the right policy for the right subject |
| Only password correct | Cannot access functionality requiring full MFA |
| Jump straight to completion endpoint | Rejected when prior state and proof are missing |
| OTP from transaction A sent to transaction B | Does not mix proof across scopes |
| Expired or already-used code | No new acceptance violating mechanism |
| Two requests consuming the proof concurrently | Result not repeatedly accepted due to race |
| Changing user or tenant field in later step | Does not switch the subject of the authentication transaction |
| Calling legacy API or mobile app | Enforces requirements of the path properly |
| Adding factor via an ineligible session | Cannot bind factor outside policy |
| Resetting password on an MFA-enabled account | Does not automatically remove still-required factors |
| MFA service timeout or error | Does not automatically downgrade requirements to let through |
| Revoked authenticator | Not reused merely because cryptographic proof still verifies |

Testing must include positive cases so negative tests do not pass merely because the entire MFA setup is broken. Separate validator tests, backend state tests, and end-to-end tests; a mock that always returns success does not prove real MFA mechanisms are checked.

In production operations, monitor factor changes, failures after a valid password, abnormal push volume, and recovery rates. This data must be protected and minimized; never collect secrets to power dashboards.

## 13. Self-check questions

**Does a password plus a PIN on the same website automatically constitute MFA?**

No. They can simply be two steps of the same “something you know” factor category.

**Can a single passkey use satisfy MFA?**

Yes, when the mechanism combines key control with appropriate user verification and the verifier checks the requirement properly. Do not judge from the number of screens.

**Since TOTP is a one-time password, does it resist all phishing?**

No. An attacker can capture and relay the code before the user uses it on the real service.

**Does having MFA enabled on an account mean every session has completed MFA?**

No. Account configuration and the outcome of each authentication event are two different kinds of state.

**Does successful MFA allow skipping permission checks?**

No. Tenant, role, resource, and action still require separate authorization.
