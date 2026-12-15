# Enabling MFA or Passkeys with Secure Recovery Paths

Enabling an OTP step or adding a passkey login button is not sufficient to protect accounts. The system must also control initial enrollment, adding or removing credentials, alternative sign-in paths, and the process when a user loses a device. If the recovery path requires only an email or an unverified support call, actual security may be far weaker than the primary login screen suggests.

This hands-on lab belongs to the **Hands-On Projects** chapter of the Keycloak identity management platform. You will build one of two tracks: **password combined with TOTP and recovery codes**, or **passkeys with a backup device and controlled recovery process**. The concepts apply across all application platforms regardless of language or framework.

## 1. Scope and Deliverables

Use a test realm `auth-recovery-lab`, an OIDC application `portal-lab`, and synthetic data. Maintain an administrator account in an independent management scope to fix the test realm if a new flow locks out all accounts; never test first on your sole admin account.

After completing the lab, deliver:

1. A policy stating accepted login methods and corresponding recovery paths.
2. A named authentication flow with a diagram and explicit deny branches.
3. Accounts enrolled with primary credentials, backup credentials, and secure storage for recovery secrets.
4. Test results for success, failure, lost device, code reuse, and re-enrollment.
5. A runbook for verifying recovery requesters, handling sessions, and recording evidence.

Track A is the primary lab because it demonstrates selecting a second factor and recovery codes end-to-end. Track B is an alternative track using passkeys. Do not mix flows haphazardly; each configuration must have its own policy and test suite.

## 2. Selecting Policy Before Editing Flows

### 2.1. These Methods Provide Different Protections

| Method | Usage in Lab | Key Consideration |
| --- | --- | --- |
| Password + TOTP | Normal login in Track A | TOTP alone does not prevent phishing a code on a fake site |
| Password + recovery code | Backup when TOTP device is lost | Codes are copyable secrets that must be stored securely and limited in use |
| Passkey with User Verification | Login in Track B | Requires proper RP config and UV; do not equate a single touch with user verification |
| Second passkey | Backup in Track B | Evaluate whether two credentials depend on the same device or synced account |
| Assisted recovery | When all self-service methods are lost | Must prove account ownership before replacing credentials |

TOTP uses a shared secret and time factor to generate codes. Clock drift and acceptance windows affect both availability and abuse potential; never widen the window arbitrarily to work around a clock-drifted device. The algorithm is specified in [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html).

Passkeys use public-key credentials bound to a relying party. **User Presence** typically indicates user interaction, whereas **User Verification** requires the device to verify the user, such as via local PIN or biometrics. These mechanisms and concepts are defined in [WebAuthn](https://www.w3.org/TR/webauthn-3/).

Do not assume every passkey automatically meets every organizational assurance level. You must evaluate enrollment flow, verification requirements, device types, sync capabilities, and recovery paths. This lab requires User Verification for the passkey track.

### 2.2. Security Invariants of the Lab

- Protected accounts cannot enter the application with password alone.
- Unenrolled users must never silently skip the protection step to enter the application.
- Recovery codes must not act as standalone codes bypassing the entire login flow in Track A.
- Consumed codes or replaced code sets cannot produce a new recovery login.
- An attacker cannot add their own credential from a weak session or an unverified support request.
- Following device loss, the lost credential is handled and fresh login is verified.
- Test reports never contain TOTP secrets, enrollment QR codes, recovery codes, or real tokens.

These invariants must be checked across both login and credential management flows. An authentication flow does not by itself guarantee every policy of Account Console, reset credentials, or support processes.

## 3. Preparing the Environment Before Credential Enrollment

### 3.1. Identifying Actual Version and Capabilities

Record the Keycloak version, passkeys/recovery codes feature status, available required action names, and authenticator types in the UI. Defaults and option locations can vary across releases. Check the [Keycloak features list](https://www.keycloak.org/server/features) for your exact deployment version before enabling features or rebuilding.

Do not push an operationally unsuitable feature into production just to complete a task. If your running version lacks recovery codes, choose a supported recovery path or use an appropriate test release, and clearly document the limitation in your write-up.

### 3.2. Using a Stable Access Address

For passkeys, use a stable HTTPS hostname, for example:

```text
https://sso.example.test
```

Replace the example domain with your own test domain having proper DNS and certificates. Never use broken certificates and ask learners to click past warnings. Localhost exceptions do not replace proper HTTPS design in real deployments.

Document the intended RP ID, such as `sso.example.test`. An RP ID is a domain name, not a URL with scheme, port, or path. Changing hostnames or RP IDs after enrollment requires testing continued credential usability and planning migration.

### 3.3. Preparing Accounts and Devices

| Account | Purpose |
| --- | --- |
| `mfa-user` | Has password; will enroll TOTP and recovery codes |
| `not-enrolled` | Has password without second factor; used for negative denial testing |
| `passkey-user` | Has two passkeys in Track B |
| `recovery-subject` | Used to rehearse losing all methods |

Prepare a TOTP app, browser, and WebAuthn authenticators if choosing passkeys. Use a separate browser profile for testing to keep SSO sessions distinct. Never share the same TOTP secret across accounts.

All recovery methods must be prepared **before** simulating device loss. Never delete the last credential first and only then figure out how to log back in.

## 4. Initial Enrollment Is Part of the Trust Boundary

Someone holding a stolen password must not become the legitimate owner simply by being the first to scan a QR code or register a passkey. In this lab, test accounts and bootstrap credentials are provisioned directly in a controlled environment; do not use accounts holding real data.

Before enabling the mandatory flow realm-wide:

1. Enable needed required actions in Authentication → Required Actions.
2. Assign the registration actions to verified test accounts.
3. Have accounts complete enrollment during a controlled bootstrap phase.
4. Verify enrolled credentials and confirm backup methods are stored.
5. Terminate bootstrap sessions before switching to the enforcing flow and running acceptance tests.

Track A uses **Configure OTP** and **Recovery Authentication Codes** if available. Track B uses **WebAuthn Register Passwordless**. A required action being Enabled merely indicates availability; it does not prove every user has enrolled or that the flow enforces the requirement.

For new users joining after the policy takes effect, design an explicit verified onboarding step. Unenrolled accounts must remain unable to access sensitive applications until enrollment completes. Never leave a weak shared login path open for everyone just to handle onboarding.

## 5. Track A: TOTP with Recovery Codes

### 5.1. Configuring the OTP Policy

Under Authentication → Policies → OTP Policy, select TOTP and record applied parameters. A common test configuration uses six digits and a 30-second period; algorithm selection must be compatible with your TOTP app. This is a lab configuration, not a guarantee that every app supports every option.

Keep the acceptance window minimal and synchronize server and phone clocks. When login fails, check clocks, accounts, and credentials before altering realm-wide policies.

Use the Configure OTP required action to enroll `mfa-user`. Scan the QR code on a controlled personal device, enter the verification code, and set a credential label clear enough for users to distinguish devices.

Never include QR codes or secret strings in deliverable screenshots. Enrollment QR codes contain data that can recreate the generator; possessing the QR image is equivalent to possessing a cloned TOTP device.

### 5.2. Generating the Recovery Code Set

Enable the Recovery Authentication Codes required action as supported by your version, and have `mfa-user` generate codes during the controlled enrollment phase.

Keycloak consumes single-use recovery codes in the system-requested order and provides the **Recovery Authentication Code Form** authenticator as a second-factor alternative. Users must store the code set safely before finishing registration. Operation is described in the [Keycloak recovery codes documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/recovery-codes.adoc).

For this lab, choose storage that will not be lost alongside the TOTP phone, such as a printout kept in controlled physical storage or an appropriate personal secret vault. Never paste codes into support chat, place them in issue trackers, or save screenshots to shared folders.

If password, TOTP, and all recovery codes all depend on the same synced cloud account, losing or compromising that account can compromise all three. Evaluate shared dependencies rather than merely counting credentials.

### 5.3. Building an Enforcing Flow with a Deny Branch

Duplicate the Browser flow as `lab-mfa-browser`. The lab requires a fresh interactive authentication per acceptance test, so remove or disable branches in the test flow that could satisfy login via Cookie, Kerberos, or external IdPs. Never edit the default flow of a production realm directly.

In the forms branch, keep Username Password Form required and configure two subflows as follows:

```text
lab-mfa-browser
└── forms
    ├── Username Password Form                     REQUIRED
    ├── lab-second-factor                          CONDITIONAL
    │   ├── Condition - User Configured             REQUIRED
    │   ├── OTP Form                               ALTERNATIVE
    │   └── Recovery Authentication Code Form       ALTERNATIVE
    └── lab-deny-without-second-factor              CONDITIONAL
        ├── Condition - sub-flow executed           REQUIRED
        │   ├── Flow name: lab-second-factor
        │   └── Check result: not-executed
        └── Deny Access                            REQUIRED
```

The diagram focuses on the interactive branch; when building the copy, check requirements of parent flows so no other branch completes ahead of it. The flow name in the condition must match the exact subflow created.

In this track, do not enable passkeys on the password form and do not keep a condition skipping the second factor when a passkey was used. Track A's goal is password plus TOTP or recovery code. To test passkeys, use Track B separately.

A common mistake is using only Condition - User Configured: if a user lacks a second factor, the subflow is skipped. The trailing Deny Access branch blocks that situation. Conditional patterns and denying unenrolled 2FA are documented in [Keycloak conditional flows documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/conditions.adoc).

Do not mark OTP Form as Required and place recovery code beside it as Alternative expecting users to choose freely. Requirements define execution structure; changing one label can turn "either method" into "must complete OTP" or into a skipped branch.

If your version lacks the condition shown in the diagram, do not assume a simplified flow is equivalent. Choose an enforcement pattern supported by your version, prove `not-enrolled` is blocked, and document configuration differences.

### 5.4. Applying the Flow After Enrollment

In Authentication → Bindings, set Browser Flow for the test realm, or use a client flow override if the lab scope is limited to one client. If using an override, list all other clients that can still sign in and manage credentials; protecting one client does not protect the realm.

For a complete lab, interactive paths permitted to manage credentials must also enforce equivalent policy. Check existing overrides, Account Console, reset credentials, and federated IdPs. Retain access to the test realm from an independent administrative scope so you can recover configuration if needed.

Terminate all bootstrap sessions. Fresh logins as `mfa-user` must require a password and a second factor. `not-enrolled` must be blocked before the application receives a valid login session.

## 6. Rehearsing Phone Loss in Track A

Do not delete the TOTP credential right away. Simulate the phone being unavailable while the credential still exists in Keycloak.

1. Start a fresh login transaction and enter the valid password.
2. At the second step, select another method if the screen shows TOTP.
3. Choose recovery code and enter the exact code Keycloak prompts for.
4. Confirm login completes; record only the outcome, not the code value.
5. End the session, start a new transaction, and retry the exact code just used.
6. Confirm that the code cannot produce a second successful login.

After entering the account via the valid backup path:

- Enroll a replacement TOTP device or secret through a protected credential management flow.
- Verify the new device works before removing the unusable credential, unless the old credential must be invalidated immediately due to suspected compromise.
- Delete or disable the lost device's credential per system capabilities.
- Regenerate recovery codes if policy requires and verify the old set no longer works.
- Handle active sessions and notify the account owner based on suspected loss of control.

A lost device and a suspected stolen device are different contexts. When credential compromise is possible, prioritize access containment; temporary account locking during verification and re-enrollment may be warranted.

Never allow someone knowing only a password to jump straight to "register a new OTP" without first completing a recovery code or support verification. That path destroys the value of the second factor.

## 7. Track B: Passkeys and Backup Methods

### 7.1. Choosing Passkey Type and Device Requirements

Track B uses WebAuthn passwordless credentials with User Verification required. Prepare at least two independently usable authenticators, such as a passkey on a primary device and a separate compatible security key.

Two devices displaying the same synced passkey are not necessarily two independent credentials on Keycloak's side. They may depend on the same sync account or same credential. For sensitive accounts, design independence according to organizational policy.

In WebAuthn Passwordless Policy, explicitly configure:

| Option | Lab Choice |
| --- | --- |
| Relying Party ID | Defined stable domain name |
| User Verification Requirement | Required |
| Discoverable Credential | Required for discoverable passkey lab |
| Signature Algorithms | Algorithms supported by target devices and release |
| Authenticator Attachment | Select per need; do not force platform if roaming keys are also needed |
| Attestation | Decided test policy; do not treat arbitrary data as trusted device proof |

Do not broaden the RP ID or relax verification requirements just to make an incompatible device work. Test device and browser capabilities with test accounts before wider rollout.

### 7.2. Enrolling Two Passwordless Credentials

Enable required action WebAuthn Register Passwordless, then have `passkey-user` enroll during verified bootstrap. Assign distinct labels for primary and backup credentials.

Test each credential individually in a fresh transaction. Successful registration on a second device is insufficient; prove the user can sign in with it when the primary device is absent.

Keycloak provides passkey registration and login via WebAuthn passwordless variants; releases with integrated passkey UI also offer browser-aligned presentation options. See [Keycloak passkeys documentation](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/passkeys.adoc).

Do not confuse WebAuthn Register (for second-factor use) with WebAuthn Register Passwordless used in this track. Credentials must match the active authenticator and policy.

### 7.3. Building an Explicit Passwordless Flow

To avoid confusing "UI shows a passkey button" with an enforced policy, Track B uses a test flow containing only the required interactive executions:

```text
lab-passkey-browser
├── Username Form                                  REQUIRED
└── WebAuthn Passwordless Authenticator             REQUIRED
```

This is the username-first variant followed by passkey authentication. There is no Password Form step and no standalone recovery code branch parallel to the whole flow. Do not add Cookie or IdP executions into the lab before verifying they do not undermine the intended guarantees.

Apply this flow after enrolling credentials and securing an independent admin path. A valid password without a passkey must fail to complete login under Policy B.

If using the built-in passkey UI inside the standard Browser flow instead of the minimal flow above, evaluate every fallback branch. Keycloak may skip a 2FA subflow after a passkey login depending on configuration. Decide explicitly where passkeys satisfy policy rather than judging factor sufficiency by counting how many forms appear.

Autofill or conditional UI passkey prompts primarily affect UX. An auto-appearing prompt does not prove users cannot take another weak password route.

### 7.4. Recovering from Losing the Primary Passkey

Sign in with the backup credential, re-verify identity, and register a replacement credential via the protected workflow. Then delete the lost credential in Keycloak and verify that it cannot create a new login session.

Deleting a credential in Keycloak does not automatically remove its local entry on a device or sync provider. A user may still see an old passkey listed, yet the system must reject it. Conversely, deleting a passkey from one device does not prove Keycloak invalidated the corresponding server-side credential.

If all passkeys are lost, fall back to assisted recovery. Never insert a "send email to bypass passkey" button into the same flow. If a product permits password plus recovery code as fallback, that is a policy with a different assurance level and must be disclosed, tested, and bounded appropriately; never label the entire system as strictly phishing-resistant.

## 8. Protecting Credential Addition, Deletion, and Replacement

New credentials determine who can sign in in the future. Therefore, credential management operations must be protected commensurately with login:

- Require recent re-authentication using an accepted method before the change.
- Never allow a weak bootstrap session or stale low-assurance session to enroll a strong credential on someone else's behalf.
- Never silently delete the last factor without a defined state transition workflow.
- Notify changes via registered channels and log required admin or user events.
- Audit Account Console, application-invoked required actions, and relevant Admin API paths.

Verify enforcement in your deployed release. If built-in configuration does not enforce sufficient policy, add controls in the account management portal or a custom workflow; never mark compliant solely because the primary login flow is strong.

In the lab, deliberately create a test case with a session established before MFA was enabled, then attempt to use that session to add a passkey or replace OTP. If the session succeeds without the required verification, log the gap and resolve it before considering the policy complete.

Hiding a "forgot password" link in a theme does not disable the backend endpoint. In a test realm without a secure credential reset design, disable reset credentials appropriately. When enabling it, test the entire reset flow, especially executions capable of removing OTP or replacing credentials solely via email.

## 9. Assisted Recovery When All Factors Are Lost

### 9.1. Do Not Equate Reachability with Account Ownership

Someone knowing an email address, phone number, company name, or profile details may not be the account owner. Easily looked-up details are insufficient to authorize removing MFA.

Depending on account type, design an appropriate verification process: independently authenticated channel, vetted onboarding record, organizational approver, or approved in-person workflow. Admin and high-privilege accounts require stricter criteria than ordinary learning accounts.

Never ask users to read recovery codes or OTPs aloud to support staff. If a user still holds a valid code, they must enter it directly into a trusted authentication UI.

### 9.2. Sample Runbook

```text
1. Create a recovery ticket with a tracking ID.
2. Identify account tier, sensitive privileges, and indicators of compromise.
3. Verify the requester using an approved independent process.
4. If evidence is insufficient: maintain blocked state and escalate.
5. If compromise is suspected: execute appropriate containment steps.
6. Approve credential replacement within the verified scope.
7. Issue a purpose-bound, time-limited re-enrollment path.
8. User registers new credential and backup method.
9. Invalidate old credentials targeted for removal; handle sessions and related secrets.
10. Test fresh login; confirm old factors no longer work.
11. Notify account owner, store redacted evidence, and close the ticket.
```

"Issue a re-enrollment path" does not mean opening password-only login for the whole realm. If using action links, scope recipient, purpose, lifespan, and delivery mechanism to platform capabilities; verify that the path does not inadvertently yield an unauthorized business session.

Some requests require an independent approver or waiting period per organizational policy. Keycloak does not complete human identity verification in support workflows merely because an administrator has a delete-credential button.

### 9.3. Support Staff Permissions

Grant support staff the minimum administrative permissions required for their authorized tasks. Never grant full realm admin rights to everyone handling recovery tickets.

Log who verified, who approved, who executed, which credentials were removed, and test outcomes. Logs must never contain new secrets or full recovery codes. For privileged accounts, separate verification from execution if policy requires.

## 10. Handling Sessions and Tokens After Credential Changes

Deleting an OTP or passkey usually does not terminate all active application sessions immediately. Distinguish:

| Object | What to Verify |
| --- | --- |
| Keycloak SSO session | Was it terminated according to the chosen action? |
| Application session | How does the app receive and process logout or revocation signals? |
| Refresh token | Can it still exchange for fresh tokens? |
| Already-issued access token | Until what timestamp do locally verifying APIs still accept it? |
| Offline sessions if present | Are they handled separately per incident scope? |

For suspected account takeover, plan handling for each category. APIs performing only local JWT verification may continue accepting unexpired access tokens absent additional mechanisms. Never state in a runbook that "deleting a passkey revokes all access immediately" without measuring actual behavior.

In this lab, test at least one pre-change session, one refresh attempt, and one fresh login after the change. Record what is blocked immediately and what remains governed by token lifetime design.

## 11. Mandatory Test Matrix

Use fresh interactive transactions for credential test cases. Ensure prior SSO sessions do not allow a test case to pass without exercising the factor under test.

| ID | Scenario | Required Result |
| --- | --- | --- |
| A01 | Valid password + valid TOTP | Login succeeds in Track A |
| A02 | Valid password + wrong TOTP | Login does not complete |
| A03 | Valid password only, second step incomplete | Cannot enter application |
| A04 | `not-enrolled` with password only | Blocked from protected application |
| A05 | Valid password + valid recovery code | Login succeeds via Track A backup path |
| A06 | Reuse already-consumed recovery code in new transaction | Rejected |
| A07 | Recovery code only, missing valid password | Login does not complete in Track A |
| A08 | Regenerate code set, test old set | Old set cannot recover account |
| A09 | Enroll new TOTP and remove old credential | New credential works; old credential cannot create new login |
| B01 | Primary passkey with valid User Verification | Login succeeds in Track B |
| B02 | Backup passkey when primary device is absent | Login succeeds in Track B |
| B03 | Valid password only in lab passkey flow | Login does not complete |
| B04 | Cancel or fail verification on device | Login does not complete |
| B05 | Passkey credential deleted in Keycloak | Cannot create new login |
| R01 | Support request with insufficient proof | Credential is neither deleted nor replaced |
| R02 | Weak or stale session attempts to add credential | Fails required verification check |
| R03 | Password reset via enabled path | Does not automatically drop remaining protective factors |
| R04 | Multiple invalid attempts within test scope | Rate limiting and monitoring signals behave per policy |
| R05 | After recovery completes | Fresh login works, old credential handled, and sessions checked |

A08 is a critical acceptance criterion for code regeneration. If your release or setup fails this check, do not roll out the workflow to users; adjust or choose a different recovery strategy.

A09 must distinguish credentials if old and new devices accidentally share a cloned secret. In that case, switching phones creates no new secret and fails to invalidate the old copy.

For R04, verify the limits of brute force detection and actual proxy layers. Do not assume a single setting covers every authentication type and endpoint. Avoid using real accounts or generating load that affects others.

## 12. Collecting Evidence and Evaluating Results

Maintain a results table listing test ID, pseudonymized account, version, active flow, timestamp, result, and redacted log references. You may screenshot flow trees or credential labels, but redact QR codes, OTP codes, cookies, and unnecessary device identifiers.

Distinguish three categories of evidence:

- **Configuration:** proves intended flows, policies, and required actions are properly enabled.
- **Behavior:** proves transactions succeed or fail at the intended step.
- **Impact:** proves applications grant no out-of-policy sessions or permissions, and old credentials cannot create new logins.

A screenshot showing "OTP enabled" is solely configuration evidence. A successful login does not prove bypass paths are blocked. Your submission must include both negative cases and recovery cases.

If federated IdPs, other applications, flow overrides, or devices lie outside the test scope, document those boundaries explicitly. Do not extrapolate `portal-lab` results to the entire organization.

## 13. Common Mistakes and Proper Fixes

| Mistake | Impact | Proper Resolution |
| --- | --- | --- |
| Enabling only the Configure OTP required action | Users may remain unenrolled or unchallenged by the flow | Verify both onboarding and enforced flow |
| Keeping only Conditional 2FA | Unenrolled users can skip the second step | Add mandatory or deny branch per policy; test A04 |
| Misplacing Required and Alternative levels | Backup methods fail to trigger or weak paths complete early | Redraw flow tree and inspect each execution |
| Letting email reset wipe second factors | Email becomes a downgrade attack path | Separate password reset from credential recovery with independent verification |
| Storing recovery codes on the sole MFA device | Device loss destroys the backup path simultaneously | Choose storage with independent failure domains |
| Confusing device touch with User Verification | Configuration fails stated assurance policy | Set UV policy and verify device behavior |
| Using two synced passkey copies as full redundancy | Sync account failure disables both | Assess failure domains and prepare diverse authenticators |
| Deleting credentials while forgetting sessions | Existing sessions may retain access | Handle and measure behavior for each session/token type |
| Trusting support requests based on email and name | Impersonators can swap MFA | Enforce independent verification, least privilege, and auditing |

## 14. Lab Completion Criteria

The lab meets its objective when one track is implemented consistently and the entire chain is proven: **controlled enrollment → compliant login → no bypass paths → verified recovery → safe credential replacement → session handling → re-verification**.

In your final report, state clearly whether you chose TOTP or passkeys, which backup paths are accepted, which scenarios escalate to support, and test limitations. If any password-only path, email-only path, or weak session capable of enrolling credentials remains, report it as an unmet requirement rather than claiming the system has secure MFA or passkeys.