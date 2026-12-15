# ASVS Authentication — Verifying Authentication Security with OWASP ASVS

## 1. From Login Features to Verifiable Requirements

The **OWASP Application Security Verification Standard (ASVS)** provides security requirements for designing and verifying web applications and web services. For authentication, the question is not merely "does logging in with the right password succeed?", but also "how does the system prevent unauthorized logins and protect credential-change paths?" [OWASP ASVS — Overview](https://asvs.owasp.org/).

This lesson uses **ASVS 5.0.0** as its baseline. In this version, chapter **V6 — Authentication** is the entry point for authentication requirements. This is a guide to reading and applying part of the standard, not a complete copy or a determination that an application complies with ASVS.

For example, a records management app might support password login, SSO, and recovery codes. If the main login screen requires MFA while a legacy API only checks a password, testing only the main screen misses the weaker access path. ASVS helps turn expectations like "every login path must be controlled" into concrete scope, requirements, and evidence.

## 2. Specify the Version and Understand Levels L1–L3

Requirement IDs can change across versions. OWASP recommends versioned references such as `v5.0.0-6.3.1` so readers know the exact requirement used. Never arbitrarily combine IDs from an old edition with text from a new one. [OWASP ASVS — How To Reference Requirements](https://asvs.owasp.org/#how-to-reference-asvs-requirements).

ASVS uses three progressive verification levels. When assessing L2, applicable L1 and L2 requirements must be evaluated; L3 further includes lower levels, with stricter conditions where stated. L1 does not imply black-box testing only: some requirements still require documentation or internal inspection. [ASVS 5.0.0 — Application Security Verification Levels](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md#application-security-verification-levels).

| Concept | Distinction to Keep Clear |
|---|---|
| ASVS L1, L2, L3 | Scope of application security requirements to verify per level |
| NIST IAL | Assurance of the identity proofing process |
| NIST AAL | Assurance of the authentication process |
| NIST FAL | Assurance of federation |

These evaluation frameworks do not map one-to-one simply because they all use numbers 1, 2, 3. Never conclude "passing ASVS L2 means every session achieves AAL2." Examine the standard, version, scope, and evidence for each conclusion.

In project documentation, separate target levels from actual results. `targetLevel: L2` is a goal; it does not prove requirements passed. If only the authentication chapter was verified, the report must state that exact scope rather than claiming the whole app achieved L2.

## 3. Inventory All Authentication Paths

Before creating test cases, map all ways users can gain or regain access. The table below is an example inventory for a hypothetical application:

| Path | Entry Points to Identify | Questions to Resolve |
|---|---|---|
| Password login | Web, mobile, APIs sharing the function | Do they share the same policy and MFA state? |
| SSO via IdP | Initiation, callback, account mapping | Which subject gets a local session? |
| Registration and activation | Account creation form, activation links | What is an incomplete state permitted to do? |
| Forgot password | Reset request and reset completion | Whom is the proof bound to, and for how long? |
| Lost or changed MFA factor | Self-service page, helpdesk | Who is allowed to bind a new factor? |
| Remember device | Cookie or server-side state | Under what conditions may auth steps be reduced? |
| Fallback login | Legacy APIs, local accounts after SSO | Does it create a bypass around primary controls? |

Do not search only for URLs containing `login`. An endpoint for "account activation," "support confirmation," or "account linking" can also produce a state strong enough to access features.

The inventory must clearly identify control owners. If an IdP handles part of it, the app team still needs to know how the app validates results and handles missing claims. Outsourcing an authentication service does not automatically generate evidence for your own integration settings.

## 4. Reading Requirements Together with Level and Applicability

A few anchor points to start reading V6 in **exact version 5.0.0**:

| ID | Starting Level | Summary Focus |
|---|---|---|
| `v5.0.0-6.1.1` | L1 | Document defenses against password guessing and credential stuffing |
| `v5.0.0-6.3.3` | L2 | MFA; stricter conditions apply at L3 |
| `v5.0.0-6.4.3` | L2 | Password reset does not bypass enabled MFA |
| `v5.0.0-6.5.1` | L2 | Single-use codes or requests cannot succeed more than once |
| `v5.0.0-6.8.1` | L2 | Prevent impersonation across another IdP sharing the same user identifier |

Requirement `6.3.3` contains specific clauses for L3 and conditions for relaxation. Do not read only the level column and skip those clauses. This table is a selective reading guide, not a complete checklist. [ASVS 5.0.0 — V6 Authentication](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md).

For each requirement, record answers to three things: does it apply, where does the control live, and what evidence suffices for assessment? An untested requirement must be marked "not tested," not pass. A "not applicable" status requires an architectural rationale, never used to hide unimplemented parts.

For example, an SSO-only application might not manage end-user passwords directly. However, if fallback local accounts still exist, the entire password path cannot be excluded from scope just because the default UI redirects to an IdP.

## 5. Passwords: Check Both User Experience and Server Handling

In ASVS 5.0.0, `6.2.1` sets a minimum of 8 characters and strongly recommends at least 15; `6.2.9` at L2 requires permitting passwords at least 64 characters long. Distinguish mandatory minimums, recommendations, and long-password acceptance. [ASVS 5.0.0 — V6.2 Password Security](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md#v62-password-security).

OWASP Authentication guidance emphasizes length, blocking common or breached passwords, supporting password managers, avoiding silent truncation, and avoiding rigid character-composition rules. This implementation guidance complements reading the standard without altering the chosen ASVS edition. [OWASP Authentication Cheat Sheet — Password Strength Controls](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#implement-proper-password-strength-controls).

In an illustrative test suite, you can create input pairs identical at the start and differing at the end. If both log into the same account after only one value was set as the password, investigate string truncation or transformation. Do not record real password values in reports to prove results.

Also compare registration, password change, and reset. If the same password is rejected at registration yet accepted through reset, the app may be using inconsistent validators. Rules existing solely in one form's JavaScript do not constrain direct requests either.

Storage must be reviewed separately. OWASP recommends algorithms designed for password hashing with appropriate cost factors; a single fast hash does not offer equivalent offline guessing resistance. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

For instance, a passing UI test cannot prove the database does not store plaintext. Appropriate evidence is required, such as encoder configuration, credential-write paths, and redacted test records. Do not ask verifiers to collect real users' passwords.

## 6. Anti-Automation Must Have Defined Behavior

Credential stuffing uses leaked credential pairs; password spraying tries a few passwords across many accounts. Distributed attacks can make IP-only limits ineffective. OWASP recommends combining multiple signals and context-appropriate controls. [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html).

An illustrative policy must explain how failures are counted, counter scope, behavior when thresholds are exceeded, recovery conditions, and impact on legitimate users. No retry number in an example is an automatic mandatory threshold for every app.

A test suite can verify these scenarios using synthetic accounts and test data:

| Scenario | What to Observe |
|---|---|
| Multiple failures on one account | Controls operate per published policy |
| Multiple accounts from one source | Protection is not limited to a single user |
| One account targeted from many sources | Counters and responses are not easily bypassed |
| Switching from web to another API | Controls do not unexpectedly reset outside design |
| Attacker tries locking out accounts | Does not create an arbitrary denial-of-service vector |
| Legitimate user returns | Clear, controlled recovery path exists |

Generic messages must also be checked alongside status codes and response times; changing UI copy alone does not solve all account-enumeration vectors. When measuring timing, collect multiple samples under controlled conditions rather than concluding from one accidentally slow request.

## 7. MFA Is a Security State, Not Just an OTP Screen

MFA requires distinct factor types; password plus PIN still belong to the same "something you know" category. OWASP also notes that factor lifecycle, factor replacement, and recovery can become bypass paths. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

For an app requiring password and TOTP, an illustrative state model might look like:

```text
Unauthenticated
  → Valid password
  → Pending MFA transaction, limited privileges
  → Valid MFA and active transaction
  → Session has completed authentication requirements
```

This model is not an ASVS schema. It clarifies why "passed password" must not be treated as sufficient permission to call APIs requiring full MFA.

Tests should try calling protected functions right after the password step, using another account's MFA transaction, and replaying an already-accepted code. For concurrency handling, observe committed outcomes or server state; running two sequential requests does not test race conditions.

TOTP has a long-lived seed for computing codes; do not confuse the seed with single-use codes and apply identical storage mechanisms. In implementation, protecting seeds and preventing replay of verification outcomes are distinct problems. [OWASP MFA Cheat Sheet — TOTP Seeds and Validation Window](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#totp-seeds-and-validation-window).

## 8. Password Reset and Recovery Must Stay Scoped

OWASP advises generating reset tokens securely, binding them to the user, setting expiration, storing them securely, and invalidating them upon use. Request flows must also limit account enumeration and notification abuse. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

In a hypothetical application, a token letting An set a new password must not be usable to switch the target account to Binh. Nor should it automatically allow changing email, binding a new authenticator, or removing MFA requirements if those fall outside the designed workflow.

Three test cases should be kept separate:

1. **Changing password while signed in:** verify conditions before replacing the credential.
2. **Forgot password:** verify proof for the exact purpose and account.
3. **Lost MFA factor:** verify the recovery workflow and factor re-binding.

Having a "Continue" button on all three screens does not mean they may share a single piece of evidence for all actions. Helpdesk staff also need scoped permissions and auditing; permission to initiate support does not automatically grant permission to choose credentials on a user's behalf.

## 9. IdP, Sessions, and Authorization Are the Next Boundaries

A multi-IdP example might include `IdP-A/sub-42` and `IdP-B/sub-42`. These are not automatically the same person. The application must distinguish source namespaces when mapping accounts; if active linking is supported, a workflow proving ownership of the link is required rather than matching identical ID strings.

When a feature requires a specific authentication method or recency, there must be a basis from trusted data to evaluate it. Do not interpret "redirected via SSO" as satisfying every desired assurance level. Claims like `acr`, `amr`, or `auth_time` must be interpreted per integration agreements; missing claims are not proof requirements were met.

Session management has its own chapter, V7. For example, `v5.0.0-7.2.4` covers rotating session tokens upon authentication, while `v5.0.0-7.5.1` covers re-authenticating before changing sensitive attributes affecting authentication. Checking V6 does not automatically cover all of session management. [ASVS 5.0.0 — V7 Session Management](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x16-V7-Session-Management.md).

In systems using self-contained tokens, deleting a browser cookie does not prove the backend rejects old tokens. Similarly, logging out of one application does not automatically mean the IdP session and other apps ended. Test suites must specify the exact artifacts and components observed.

Finally, successful authentication still does not permit reading arbitrary resources. After identifying the subject, the backend must still verify tenant, role, and action permissions. Never substitute authentication verification results for authorization.

## 10. Turning Requirements into a Verification Record

A record should connect **requirement → control point → test method → evidence → conclusion**. The example below is a self-designed format for illustration, not an official ASVS schema:

```yaml
standard: OWASP-ASVS
version: 5.0.0
targetLevel: L2
requirement: v5.0.0-6.4.3
scope:
  - local-password-reset
  - customer-accounts-with-totp
testCase: RESET-DOES-NOT-BYPASS-MFA-01
preconditions:
  account: synthetic-customer-a
  mfaState: ENABLED
procedure:
  - Reset password using valid proof for test account
  - Start sign-in with the new password
  - Attempt to access a function requiring completed MFA
expected:
  fullAccessBeforeMfa: false
  existingMfaRequirementPreserved: true
evidence:
  - sanitized-request-response
  - server-side-authentication-state
result: NOT_RUN
```

`NOT_RUN` is used because this is a specification, not a run result. Change to pass only when actual observations match. A screenshot of an OTP page is insufficient: you must know whether the protected API genuinely rejects the incomplete state.

When reporting a failure, describe the concrete trigger, observed behavior, impact, and relevant requirement. For example: "After reset, a request to the profile API succeeded using a session that had not completed TOTP" is far easier to reproduce and fix than "MFA is insecure."

Evidence must redact passwords, seeds, recovery codes, session tokens, and unnecessary personal data. If you lack permission to view configuration or execution paths needed to conclude, record verification limits rather than assuming a pass.

## 11. Self-Check Your Understanding

**If an app has a login page and MFA, does it satisfy the authentication chapter?**

Cannot conclude yet. Must inspect all paths, credential lifecycles, and each applicable requirement.

**Does passing several V6 requirements at L2 mean the whole app achieves ASVS L2?**

No. The report must state the exact scope and status of all remaining requirements.

**If there are no local passwords, can all authentication checks be skipped?**

No. Must check the IdP, subject mapping, authentication outcomes, and real fallback paths.

**What does a mocked test always returning MFA success prove?**

It can test downstream logic given a fixed outcome; it does not prove the validator, authentication factors, or full MFA flow operate securely.

**What should be done first when upgrading ASVS versions?**

Pin the new edition, diff changes, and update mappings, test cases, and evidence. Never just swap the version string in an old report.
