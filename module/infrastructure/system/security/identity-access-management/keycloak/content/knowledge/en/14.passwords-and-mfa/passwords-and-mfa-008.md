# Recovery codes and protecting recovery paths

Recovery codes provide a fallback authentication path when a user can no longer use their primary OTP or authenticator. They prevent account lockout simply because a phone broke, a security key was lost, or a device is unavailable.

A fallback path is also a path into the account. If codes are stored insecurely, re-issued too easily, or placed improperly in an authentication flow, they can weaken MFA across the whole system. Therefore, recovery codes must be managed as credentials: with clear issuance, storage, usage, consumption, regeneration, and revocation processes.

This lesson uses Keycloak administrative capabilities and general security design, independent of Java, Spring, or application frameworks.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish recovery authentication codes from TOTP, passwords, and reset links.
- Configure recovery codes as a fallback option inside the second-factor group.
- Guide users on storing codes and identifying which code is needed.
- Protect regeneration or deletion of recovery credentials.
- Design post-use actions and suspected-compromise handling for a code set.
- Test single-use behavior, out-of-order entry, regeneration, code exhaustion, and concurrency.

## 2. What are recovery codes in Keycloak?

Keycloak provides **Recovery Authentication Codes**: a system-generated set of single-use codes. Current documentation describes codes being requested and consumed sequentially. When the UI asks for code #1, the user must enter that corresponding code, not an arbitrary unused code.

Conceptual example, not real usable codes:

```text
User's recovery set
#1: [REDACTED SECRET]
#2: [REDACTED SECRET]
#3: [REDACTED SECRET]
...
```

Codes act as a second-factor method via the **Recovery Authentication Code Form** execution. They typically serve as backup for OTP or WebAuthn when that method is unavailable. [Keycloak recovery codes guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_recovery-codes).

### 2.1. Distinguishing secret types

| Type | Characteristics |
|---|---|
| Password | Reusable secret governed by policy lifecycle |
| TOTP | Code computed from a secret and time in an authenticator app |
| Recovery authentication code | Code from an issued set, single-use per Keycloak's mechanism |
| Email reset link | Link/action token with its own context, lifetime, and workflow |
| Passkey | Public-key credential, not a recovery string to copy into a form |

Do not enter a recovery code into password or OTP fields just because all of them are strings. Users must select the right method and use the screen provided by the flow.

### 2.2. Second-factor recovery differs from full account recovery

A recovery code placed after password helps when the user still has the first factor but lost the second method. It does not automatically resolve forgotten passwords, lost email access, loss of all devices, or accounts locked by another policy.

Broader account recovery encompasses options such as stored codes, on-demand codes, recovery contacts, or identity re-proofing. Enabling a backup authenticator does not fulfill all account recovery requirements by itself. [NIST SP 800-63B on account recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#sec4).

## 3. Risk model of recovery codes

A recovery code is a copyable secret. Anyone holding the valid password and an unused recovery code can traverse whichever path policy permits.

Scenarios to examine:

| Scenario | Risk |
|---|---|
| Storing codes in the same place as password | Compromising one store exposes both factors |
| Storing only on the phone running OTP | Losing the phone loses both primary and backup methods |
| Sending codes in support email/chat | Creates multiple copies and extra people who can read them |
| Taking a photo synced to shared cloud albums | Code set can appear on other devices or accounts |
| Regenerating via an untrusted session | Session hijacker can mint a code set they control |
| Placing recovery in a standalone branch | Can defeat baseline authentication requirements |
| Failing to revoke a suspected leaked set | Anyone holding a copy retains usable codes |

Manually typed recovery codes also lack the origin binding of WebAuthn/passkeys. A fake site can trick a user into disclosing codes. Never label this path phishing-resistant merely because it backs up passkeys.

## 4. Defining policy before enabling

A policy must answer:

```text
Who is eligible for recovery codes?
Which methods do codes back up?
Which authentication factors are still required before using a code?
Which actions are permitted after recovery?
Who may regenerate or delete a code set?
What must users do if the set is exposed or running low?
What is the support procedure if all credentials are lost?
```

Example for a learner portal:

```text
Correct password + valid OTP or recovery code
→ can log in under normal policy.

Actions requiring a specific phishing-resistant method
→ recovery code does not automatically count as equivalent.

After losing primary device
→ restore primary method and review related sessions.
```

This is a business policy example, not automatic behavior in every Keycloak realm.

## 5. Feature prerequisites and required action

### 5.1. Check version and feature state

Recovery codes have varying support status and activation across Keycloak versions. Current feature documentation lists `recovery-codes`, though specific environments may disable the feature or run older versions.

Verify actual server configuration and version documentation. Do not enable an entire preview group just to surface one method when your running version already has clear supported behavior. [Keycloak features documentation](https://www.keycloak.org/server/features).

### 5.2. Enable Recovery Authentication Codes required action

In the Admin Console:

```text
Authentication → Required actions → Recovery Authentication Codes
```

Set **Enabled** per deployment scope. **Default Action** applies appropriate requirements to new users; it differs from merely enabling the action for availability.

Distinguish:

- Action enabled so it can be executed.
- Action assigned to a specific user.
- Action applied by default to new users.
- User actually completing generation and saving the codes.

An Enabled action does not prove every existing user already has recovery codes.

### 5.3. Integration with Configure OTP

Keycloak provides an **Add recovery codes** setting on the Configure OTP required action to combine onboarding per version capabilities.

Test both new users and users who already have OTP. Do not assume toggling a switch forces all legacy accounts to save codes on their next login without verifying the trigger mechanism.

### 5.4. Warning Threshold

The recovery required action includes a documented warning threshold for remaining codes. When remaining codes fall below threshold, Account Console can prompt the user to generate a new set.

This is a credential-lifecycle prompt, not proof that the user safely stored the new set.

## 6. Placing recovery in the right authentication flow group

A common logical structure:

```text
Password login
├── Baseline authentication              Required
└── Second-factor group                  Required
    ├── OTP                              Alternative
    └── Recovery Authentication Code     Alternative
```

The goal is preserving the baseline factor, then allowing one of the policy-accepted second factors.

In default Browser flows of applicable Keycloak versions, Recovery Authentication Code Form may already sit inside `Browser - Conditional 2FA` as Disabled. Switch requirements according to documented structure and test the actual flow.

When modifying an active flow, duplicate it with a clear alias, test thoroughly, and then bind/override it properly.

### 6.1. Do not place recovery alongside the entire login

A structure like this may fail to express "backup second factor":

```text
Root
├── Username Password Form              Alternative
└── Recovery Authentication Code Form   Alternative
```

Never assume placing two sibling authenticators as Alternative forms password plus recovery code. Evaluate container requirements, parent elements, and user context at each step.

### 6.2. Conditional 2FA does not force unenrolled users

If a subflow runs only when a user has a configured second factor, users with neither OTP nor recovery codes can skip the branch under that default structure.

If policy mandates MFA, provide explicit enrollment or rejection behavior. Adding recovery into a conditional branch does not automatically make MFA mandatory for every user.

### 6.3. Recovery does not automatically cover every IdP/SSO path

An OTP/recovery group inside a form branch does not automatically execute after Cookie SSO or across every broker path. Determine exact policy scope and effective flows.

Integrating recovery into 2FA groups, Try Another Way selection, and setup steps are covered in [Keycloak's Recovery Authentication Codes guide](https://www.keycloak.org/2025/10/recovery-codes). Prioritize cross-checking current-version documentation during deployment.

## 7. Issuing and storing code sets for users

### 7.1. Issuing within a verified context

Users can be assigned the required action or initiate setup from Account Console when features/flows allow.

Before issuing or regenerating, apply appropriate re-authentication policies. An old open session should not always be allowed to mint fresh backup credentials without required verification.

Basic workflow:

1. Authenticate user per credential-management policy.
2. Start Recovery Authentication Codes setup.
3. Keycloak generates and displays the code set.
4. User saves codes via an appropriate method.
5. User confirms storage and completes setup.
6. Verify created credential state.

### 7.2. A checkbox is not proof of good backup

Keycloak offers print, download, or copy options and a storage confirmation step before completion. Still, users may check the box without actually storing codes somewhere accessible when a device is lost.

Onboarding guidance should explain briefly:

```text
Keep codes private.
Store them somewhere accessible if you lose your primary device.
Never send codes to support staff.
When using them, enter the exact code number requested on screen.
```

Never ask users to submit a real code to "verify they saved it." A controlled test can consume a code on a test realm/account and record only the code index—never the secret.

### 7.3. Do not rely on viewing the full code set later

Treat setup as the moment the user must save the codes. Never build support workflows assuming administrators can read the full set back from the UI or database and send it to the user.

If a user loses their saved copy, resolve it by generating/replacing credentials through a verified procedure—not extracting secrets from the system.

## 8. Secure storage and recoverability

| Storage option | Considerations |
|---|---|
| Printed copy | Guard against shoulder-surfing, shared printers, and misplacement |
| Protected password/secret vault | Check access controls, vault recovery, and single-point-of-failure risk |
| Downloaded file | Plaintext files can linger in Downloads, backups, or synced folders |
| Clipboard | Can persist in other apps, clipboard history, or device sync |
| Screenshot | Can sync to photo libraries, shared folders, or other accounts |

A protected, recoverable location balances security and availability. No option is safe simply because it is labeled "offline" or "cloud."

If the password and entire recovery set live in the same vault, weigh the blast radius if that vault is compromised. If codes live only on the phone running OTP, losing that phone destroys both paths.

Never paste code sets into emails, tickets, team chat, shared internal docs, or tutorial screenshots. Examples and reports should use redacted placeholders only.

## 9. Using codes when the primary method is lost

A normal scenario:

```text
User remembers password
→ logs in with password
→ does not have OTP phone
→ selects Try Another Way
→ selects Recovery Authentication Code
→ enters the numbered code requested by Keycloak
→ proceeds per flow outcome
```

There is no need to delete the user's OTP just to surface the recovery option if the flow is configured properly.

### 9.1. Code must match the requested index

Having a list of codes does not mean any code can be entered in any order. Keycloak documents sequential consumption: once the current code is consumed, the next login requests the next index.

Users should mark off used codes locally without exposing the list. The server UI is the source of truth for which index is expected; an old printed sheet might have outdated checkmarks after an ambiguous attempt.

### 9.2. Single-use codes cannot be reused

Once accepted and consumed, retrying the same code must fail. Test this property explicitly, including two concurrent requests or browser tabs submitting simultaneously.

Never build custom application logic that accepts a code again because a user claims "the app crashed last time." If Keycloak consumed the code before a downstream error occurred, that code may be spent even though the user never reached the application page.

### 9.3. When outcome is uncertain

If network connectivity drops after submitting a code, do not assume the server never processed it. Restart within supported context and inspect which code index is requested next.

Do not brute-try remaining codes sequentially. If the list gets out of sync or the user doubts secret confidentiality, use an appropriate recovery or regeneration procedure.

## 10. What to do after a recovery login

Using a code may only restore temporary login capability. Organizations must define next steps by cause:

| Cause | Actions to consider |
|---|---|
| Phone battery temporarily dead | Not necessary to delete primary authenticator; note code used |
| Lost phone containing OTP | Recover/replace primary credential and inspect related devices/sessions |
| Suspected exposure of recovery set | Replace or revoke set; audit resulting access |
| Suspected account compromise | Handle credentials, sessions, offline access, and recovery contacts per incident |
| Running low on codes | Generate fresh set in verified context; ensure safe storage |

Do not assume Keycloak enforces post-recovery cleanup automatically just because the user went through Recovery Authentication Code Form. If business rules restrict actions after recovery or require restoring a primary credential, build and verify that integration explicitly.

A recovery code does not grant users bypass rights around business checks, scopes, or specific assurance rules at APIs.

## 11. Regenerating and revoking code sets

### 11.1. Regeneration is a credential change

Users can regenerate recovery codes via supported account management or required actions. Protect this operation just like adding or replacing any credential.

Once a new set is completed and active, verify the old set is no longer accepted per replacement behavior. Never treat an old paper printout as a still-valid fallback.

Test specifically:

```text
Start regeneration then cancel
Reload page mid-setup
Complete new set setup
Try an unused code from the old set
Try the expected code from the new set
```

Do not assume state switched the moment the generation screen appeared or stayed unchanged just because the user hasn't returned to the app. Base conclusions on completion actions and observed server behavior.

### 11.2. Exhausting codes

Warning Threshold notifies ahead of exhaustion. Test the final code and how your version prompts for or generates a replacement set.

Organizations should never wait until a user loses all primary methods and runs out of codes before designing recovery.

### 11.3. Administrative credential revocation

Administrators can inspect credential metadata for the exact user:

```http
GET /admin/realms/training/users/USER_ID/credentials HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

After identifying the exact recovery credential to act on, deletion takes the form:

```http
DELETE /admin/realms/training/users/USER_ID/credentials/CREDENTIAL_ID HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

`CREDENTIAL_ID` is the internal credential ID, not a code index like `#1`. Never delete all user credentials just to revoke recovery codes.

Credential endpoints are documented in [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html). Administrative actors must hold proper privileges; metadata is no excuse to copy secrets into logs.

### 11.4. Revoking codes and ending sessions are separate scopes

Deleting or replacing a recovery set does not prove existing sessions created with old codes terminated, nor that access tokens were revoked immediately. If unauthorized code usage is suspected, evaluate existing sessions/tokens and act separately per incident goals.

## 12. Protecting support workflows when users have no codes left

If a user loses both primary authenticators and recovery codes, this is an account recovery case requiring proper verification—not a "turn off MFA for me" request granted merely because someone knows an email address.

A support procedure needs:

1. Precise identification of target realm and user.
2. Evidence collection per policy, avoiding reliance on public facts alone.
3. Distinguishing genuine requesters from email or session hijackers.
4. Scoped support permissions limiting which credentials may be replaced.
5. Authorized re-issuance/recovery action.
6. Appropriate notifications and secret-free audit logging.
7. Verification that the user re-establishes primary methods, backups, and reviews related sessions.

Never ask users to read recovery codes over the phone or paste code sets into tickets. Support staff verify procedures—they must not collect and hold user credentials.

If privileged accounts require waiting periods or extra approvals, design them beforehand and communicate clearly. Never invent an ad hoc emergency exception to skip all verification under urgency.

## 13. Attempt limits, phishing resistance, and assurance level policies

### 13.1. Blocking code guessing

Enable and test appropriate brute-force detection/rate limiting. Recovery codes remain entered secrets; never drop attempt limits just because codes look "long."

Verify which counters actually apply to the recovery execution in your running version, especially across multi-step flow successes and failures.

### 13.2. Do not assign identical properties to every second factor

Password plus recovery code can be an acceptable fallback path. Yet if an operation demands a phishing-resistant or device-bound method, typed codes do not inherently provide those properties.

When using ACR/LoA, level assignment must reflect real policy. Never assign a level meaning "hardware-backed, phishing-resistant" to recovery paths merely so Alternative methods look interchangeable in UI.

### 13.3. Resource-side enforcement

APIs must still validate trusted token/context, business permissions, and level/recency requirements. Never trust a frontend-supplied flag like `usedRecovery=false`.

If business logic needs to know whether recovery was used, design a trusted data source and verify Keycloak/integration support. Do not assume such a custom claim exists automatically in every token.

## 14. Observability and data lifecycle

Useful events include:

```text
Recovery credential generation requested
Setup or replacement completed
Recovery authentication used
Repeated recovery failures
Recovery credential deleted
Support action re-granting access
```

Check actual version and event settings; this list reflects observability needs, not a guarantee of identical built-in event names.

A business audit record could resemble:

```json
{
  "event": "RECOVERY_CREDENTIAL_REPLACED",
  "realm": "training",
  "targetUserId": "USER_ID",
  "performedBy": "SELF_SERVICE",
  "verificationContext": "VERIFIED_CREDENTIAL_MANAGEMENT",
  "result": "COMPLETED"
}
```

Never log code values, code screenshots, passwords, OTP secrets, or tokens. Also restrict session replay, screen recording, and remote support tools on pages displaying secrets.

### 14.1. Change notifications

Notifying users about regeneration or credential changes helps spot unauthorized actions. Never include the recovery codes themselves inside those notifications.

Notification frequency and channels must prevent abuse as spam floods. Likewise, changing notification addresses is a security-sensitive change needing protection.

### 14.2. Backups and system restores

Restoring an old snapshot can revert credential state into the past. Operations must evaluate consequences for codes already consumed or sets revoked after the backup timestamp.

Never manually edit credential data to "resync indices." Recovery requires reviewing secret state and revoking/replacing credentials appropriately.

## 15. Test matrix

| Case | What to verify |
|---|---|
| User with OTP and recovery | Normal OTP and Try Another Way both work |
| User with OTP only | Do not assume recovery exists without setup |
| User with neither | MFA not unintentionally skipped via conditional false |
| Code matching requested index | Accepted by flow and consumed |
| Already-used code | Rejected on retry |
| Unused code out of order | Handled per Keycloak mechanism; codes not treated as interchangeable |
| Two tabs submitting same code | Cannot succeed twice past single-use guarantee |
| Response lost after submitting code | Next expected code determinable without blind replay |
| Flow fails after recovery step | Do not assume code stayed unconsumed |
| Setup canceled or reloaded | No unexpected credential/secret state left behind |
| Replace code set | Old set invalidated per verified behavior; new set works |
| Low remaining codes or last code | Warning and regeneration match deployed version |
| Revoke credential | Old credential unusable in fresh authentication |
| Pre-revocation active sessions | Tracked and handled per separate session/token policy |
| Under-privileged support agent | Cannot delete/re-issue credentials outside scope |
| IdP login or SSO cookie | Actual recovery/MFA scope verified as applied |

Use team-controlled test accounts and codes. Reports should record only masked indices or transaction IDs, never secret values.

## 16. End-to-end lab exercise

In a test realm:

1. Inspect feature state, required action, and effective Browser flow.
2. Prepare password branch plus OTP/recovery group per policy.
3. Enable Recovery Authentication Codes action and needed onboarding options.
4. Generate a code set for a test user and store it in a controlled test location.
5. Log out, then log in using password and the requested recovery code.
6. Retry that code and try an out-of-order code.
7. Regenerate the set; test both old and new sets.
8. Simulate losing the primary method and restoring it after regaining access.
9. Delete the exact recovery credential while observing active sessions.
10. Verify audit logs and notifications contain no real codes.

A trustworthy recovery path helps legitimate users regain access while preserving required authentication conditions. That demands proper flow layout, controlled secret issuance and storage, verified single-use consumption, and replacement/revocation workflows that introduce no weaker entry paths than policy permits.