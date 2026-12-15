# Configuring Initial and Temporary Passwords

When an administrator creates a new user, that account does not automatically possess a usable credential to log in. An onboarding workflow must decide who sets the password, how control is handed over to the account owner, and which conditions must be fulfilled before entering applications.

This lesson belongs to the **Users and Profiles** chapter, focusing on initial user passwords, the Temporary flag, and mandatory password update actions. It targets shared identity systems regardless of the language or framework of integrated applications.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish creating a user from issuing credentials and granting permissions.
- Choose between an admin-set password and a user self-set journey.
- Configure initial passwords via the Admin Console or Admin REST API.
- Correctly explain the meaning of Temporary and `UPDATE_PASSWORD`.
- Distinguish changing at next login from time-based expiration.
- Verify that the new password works and the initial password has been replaced.
- Protect secrets during handover, in scripts, in logs, and in test environments.

Examples use the `acme-users-lab` realm and synthetic user `learner-onboarding-lab`. Never reset a real user's password just to complete a lab exercise.

## 2. Three Steps That Should Not Be Collapsed into One

```text
Create user → Issue credential / login method → Grant business permissions
```

| Step | Question | Example |
|---|---|---|
| Create user | Does the account exist and is it enabled? | Has user ID and profile |
| Issue credential | How does the user prove control of the account? | Password, passkey, or IdP per design |
| Grant permissions | What can the account do after authentication? | Learner in authorized group/class |

Creating a user successfully does not prove login works. Being able to log in does not prove the account has roles to access a course.

Do not add administrative permissions to fix password or required action errors. These are separate layers of concern.

## 3. Choose the Right Place to Manage Passwords

Not every user displayed in Keycloak should be given a local password.

| Account Source | What to Determine Before Setting a Password |
|---|---|
| Local user in realm | Password policy and onboarding workflow |
| User from LDAP/federated source | Read/write mode, password store, and update rules |
| User logging in via external IdP | Whether adding a local password path is intentional |
| Service account | Client authentication mechanism, not used like an interactive human user |

For example, employees required to authenticate through a corporate IdP should not casually be given a local password path just because an admin sees a password button. That new path may bypass MFA policies or offboarding lifecycles.

For federated sources, update behavior must match the provider's mode and source permissions. Do not try repeatedly to bypass a read-only configuration; identify where authority resides.

## 4. Initial Passwords Can Be Provisioned in Two Ways

### 4.1. Administrator Sets the Initial Value

An admin sets an individual password for the user, delivers it over a controlled channel, and typically requires the user to change it before completing login.

This approach requires managing the fact that someone else once knew the secret. Credentials must be unique per user—not one shared password for an entire class or onboarding cohort.

### 4.2. User Sets Their Own via a Verified Journey

The system can send a password update action to an appropriately managed address or guide the user through a properly designed registration journey.

Here, the admin does not have to create and transmit a known initial password. However, the action link is sensitive data; it requires an appropriate validity window, recipient, and URL.

The choice must depend on the identity source, email capability, verification policy, and system risk. Never treat an unverified or uncontrolled email as sufficient proof for privileged accounts.

## 5. What Does Temporary Actually Mean?

When setting a password in Keycloak, the **Temporary** flag controls whether the user is required to replace the password on the next login requiring that action completion. If Temporary is off, the user is allowed to keep the issued value unless other policies require a change. [Setting User Passwords Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

### 5.1. Comparison Table

| Concept | Meaning | Not Equivalent To |
|---|---|---|
| Initial password | Value used to begin taking control of the account | Always being a temporary password |
| Temporary enabled | Requires password change during login journey | Auto-expiring after a default number of minutes |
| Temporary disabled | Does not force change solely due to this flag | Password valid forever regardless of policy |
| `UPDATE_PASSWORD` | Action required to update password | A new password already generated |
| Action link with lifespan | Link has its own validity period | Default TTL of a temporary password |

### 5.2. A Temporary Password Is Not an OTP

If a user enters a temporary password and closes the browser before completing the change, do not assume that value has self-destructed like a one-time code.

Anyone knowing the temporary password could attempt to complete the journey before the rightful owner. Therefore, Temporary does not replace verifying the recipient or protecting the delivery channel.

If business logic requires unaccepted accounts to expire after a period, design an appropriate provisioning policy or time-bound journey. Do not just enable Temporary and conclude you have a time-based expiration mechanism.

### 5.3. Distinct from Temporary Admin Bootstrap Accounts

A temporary admin account used to bootstrap or recover administrative access is an account-lifecycle concept. The Temporary flag on a password governs credential/password-change behavior.

Turning off Temporary on a password does not turn a bootstrap account into a permanent admin account. This lesson covers user passwords; revoking bootstrap accounts must be managed separately.

## 6. Prepare Password Policy Before Issuing Accounts

Configure the realm's password policy before bulk-creating credentials. Rules may include length, forbidden values, relation to username/email, or reuse restrictions per policy.

Do not assume every fresh realm comes preconfigured with a production-ready policy. Inspect actual settings and compare against organizational requirements.

When a policy changes, existing stored passwords do not automatically transform into values meeting the newly added criteria. You need an application plan for existing users and an appropriate update journey. [Password Policies in Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html).

### 6.1. Both Values Must Follow Policy

- The initial password set by the administrator must satisfy current rules applied to that operation.
- The password chosen afterward by the user must be checked at the update step.

Do not disable policies to enter a weak sample password and forget to re-enable them. Likewise, do not reuse the username or predictable profile details just because the credential is meant for short-term use.

### 6.2. Hashes Are Not a Password Handover Mechanism

For local passwords, Keycloak manages credential representations and supported hashing per configuration. Admins do not need to manually compute a hash and paste it into the standard password field.

Never store plaintext passwords in a custom attribute so you can "read it back to the user later." If a user forgets their password, run a verified reset workflow rather than retrieving the old secret.

For external sources, credential storage and handling must follow the authoritative system; do not extrapolate from local users to all providers.

## 7. Setting an Initial Password via the Admin Console

### Step 1: Confirm the Right User

In a lab environment:

1. Sign in as an admin with appropriate credential management permissions.
2. Select the `acme-users-lab` realm.
3. Search for user `learner-onboarding-lab`.
4. Cross-check the user ID, username, and prepared synthetic details.
5. Confirm the account source is one that permits setting passwords per design.

Do not select a user by display name alone; names can collide. Especially when managing multiple realms, verify both realm and resource ID.

### Step 2: Open User Credentials

Open the **Credentials** section. If no password exists yet, the UI offers a set action; if one exists, it may appear as a reset action. Button names and locations can vary by version.

Generate a long, unpredictable, account-specific password using a password manager or suitable secret generator. Do not use a fixed value copied verbatim from study materials.

### Step 3: Set Temporary Intentionally

For user onboarding:

```text
Temporary: enabled
Goal: user must choose a new password on their next completed login
```

Enter and confirm the password in the UI, then save. Check the confirmation message and associated required actions according to version capabilities.

When a user sets their own permanent password directly in their own session, the choice may differ. What matters is explicitly documenting why the Temporary flag is set or unset, rather than relying on the toggle's default position.

### Step 4: Review Account Conditions

Before handover, confirm:

- The user is enabled at the permitted time of use.
- The lab realm and test client work.
- Required actions needed are configured and supported in the flow.
- Username or account login method is clear.
- MFA, email, or required profile fields are not bypassed contrary to policy.

Do not delete all required actions just to clear an "incomplete account" message. Resolve the actual missing step properly.

## 8. Setting Passwords via the Admin REST API

The administrative endpoint accepts a `CredentialRepresentation` to set a password for the target user:

```http
PUT /admin/realms/acme-users-lab/users/<confirmed-user-id>/reset-password HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Content-Type: application/json

{
  "type": "password",
  "value": "<securely-generated-password-value>",
  "temporary": true
}
```

`value` is a structural placeholder, not a sample password. Real tools must generate the payload at runtime using protected values and never write it to logs or shared artifacts.

`{realm}` is the realm name; `{user-id}` is the user's internal ID, not an arbitrary username. The API indicates success with `204`, though you must still verify account state and user journey. [Keycloak Reset Password API](https://www.keycloak.org/docs-api/latest/rest-api/).

### 8.1. What Tools Must Handle

- HTTPS when transmitting credentials over the network.
- Least privilege suited to resetting passwords.
- Avoiding printing request bodies, admin tokens, or secrets into error logs.
- Verifying the exact user immediately before the change.
- Distinguishing policy errors, user-source errors, and permission errors.
- Not blindly retrying a password-set call when unsure whether the previous request completed.

If a request times out, you may need to check state and test the journey per procedure to determine the outcome. Generating another password and resending may unexpectedly invalidate a value already handed over.

### 8.2. Do Not Use Credential Read APIs to Fetch Old Passwords

Credential metadata listings are not mechanisms for returning plaintext passwords. User support tools should not be designed around retrieving old secrets.

Also never pass passwords in query strings for API testing convenience. Query strings can be captured in many log layers and tool histories.

## 9. Handing Over Account Control

When an admin knows the initial password, the handover must answer:

```text
Who is the verified recipient?
Which channel is authorized to transmit the secret?
Which URL must the recipient use?
By when must the password change be completed?
What if it expires or the secret is suspected exposed?
```

Use per-user credentials and policy-controlled secret-sharing mechanisms. Never place usernames and passwords for an entire cohort into a widely shared spreadsheet.

Non-secret instructions may be sent separately from sensitive info per procedure. However, splitting into two messages does not create security if both reside in a place everyone can access.

Users need to know how to verify the right login hostname. Never ask users to share their new password or MFA codes with admins as proof they finished changing it.

### 9.1. After the Change, Admins Need Not Know the New Value

Proof of completion is the action status and a proper login check—not a message containing the new password.

Clean up unneeded copies of the initial password, while recognizing that deleting a file or chat message cannot revoke a secret if it remains valid. If exposure is suspected, replace or revoke it at the authoritative place per procedure.

## 10. First-Login Password Change Journey

```mermaid
sequenceDiagram
    participant U as User
    participant K as Keycloak
    participant A as Application
    U->>A: Open login-protected page
    A-->>U: Redirect to Keycloak auth flow
    U->>K: Username and initial password
    K->>K: Verify credential and account state
    K-->>U: Prompt for Update Password
    U->>K: New password and confirmation
    K->>K: Check policy, store new credential
    K->>K: Continue other required actions if any
    K-->>U: Complete auth flow per protocol
    U->>A: Return to application
```

The diagram illustrates the interaction flow; MFA or other required actions may add steps depending on configuration.

Keycloak supports required actions triggered after credential submission. `UPDATE_PASSWORD` represents the update requirement, though completing login may still depend on other steps. [Keycloak Required Actions](https://www.keycloak.org/docs/latest/server_admin/).

### 10.1. Do Not Use Old Cookies to Prove the New Password

A new tab in the same browser profile may reuse an SSO session and skip asking for a password. To verify a credential, use a private window or an isolated test profile and run the appropriate authentication path.

To test the new password, ensure the attempt actually uses the expected password method rather than silently passing through an IdP or passkey.

### 10.2. Initial Password Is Replaced

After choosing a different new value and completing the update:

- The new password must work on a fresh authentication per policy.
- The initial password must no longer authenticate.
- The password change prompt from this temporary issuance must not repeat needlessly.
- Other requirements such as MFA must still be enforced properly.

Test failure of the old password only as much as needed, avoiding repeated attempts that could trigger brute-force protection and skew results.

## 11. Sending an Action for Users to Self-Set or Change Passwords

When the system has email and an appropriate recipient workflow, an admin can send an `UPDATE_PASSWORD` request instead of directly issuing a known password.

Illustrative API example with a lab-chosen link lifespan:

```http
PUT /admin/realms/acme-users-lab/users/<confirmed-user-id>/execute-actions-email?lifespan=900 HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Content-Type: application/json

["UPDATE_PASSWORD"]
```

`900` is the number of seconds in this example, not a universal default recommendation. The link has its own lifecycle; it does not set a matching TTL on any temporary password.

The API supports emailing action links; `client_id` and `redirect_uri`, when used, must be valid for the target client. The older `reset-password-email` endpoint is documented as deprecated in favor of `execute-actions-email` with `UPDATE_PASSWORD`. [Execute Actions Email API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 11.1. Conditions to Verify

- Email address and recipient verification fit the account's sensitivity.
- SMTP for the right realm is operational.
- Links use the right HTTPS scheme, hostname, realm, and base path in the real network environment.
- Validity window matches the workflow.
- Users can complete the action under active flows and policies.
- Links are not written to logs or shared as ordinary text.

SMTP accepting a message does not prove the user received it and completed the update. Testing must follow through to the final account state.

## 12. Passwords, MFA, and Sessions Are Separate Layers

A new password does not prove an account has MFA. Conversely, having OTP does not fix an initial password handed to the wrong person if the workflow failed to verify the account owner.

When onboarding accounts, define all required steps completely. Do not disable `CONFIGURE_TOTP` or a related action just to skip a screen in the lab and then leave that config in production.

### 12.1. Password Resets and Existing Sessions

Do not assume every way of changing/resetting a password across all versions, providers, and flows has identical session behavior. Clarify requirements: which sessions must end, how refresh/offline sessions are handled, and how external apps react.

If the reset is triggered by suspected compromise, the workflow must also inspect other credentials, sessions, tokens, and signs of anomalous activity. Changing the password alone does not complete an account compromise response.

An API verifying access tokens locally may have a policy accepting already-issued tokens until expiry. Do not promise that setting a new password instantly invalidates all tokens everywhere.

### 12.2. Non-Interactive Flows and Required Actions

A protocol request without UI for the user to update a password may fail when the account still has pending required actions. This is why testing the right flow type in the lab matters.

Do not remove security requirements just to make a token-fetching script succeed. For automation, use client types and credentials appropriate to the task rather than turning an onboarding user into a shared machine account.

## 13. Two-Account Synthetic Lab Exercise

Prepare two separate local users in the lab realm:

```text
learner-temp-lab       → initial password with Temporary enabled
learner-regular-lab    → initial password with Temporary disabled for comparison
```

Do not use the same password for both users. The second value must also be a protected lab credential, not a default handover pattern for real users.

### Part A: Account with a Temporary Password

1. Verify the right realm, user ID, and policy.
2. Set an initial password with Temporary enabled.
3. Log in via the test client using a separate browser profile.
4. Confirm the user is prompted to update the password.
5. Test a value violating one chosen policy to observe rejection within lab scope.
6. Enter a valid, unique new value different from the initial password.
7. Complete any remaining steps.
8. Perform a fresh login to confirm the new password works.
9. Verify once that the initial password no longer authenticates.

### Part B: Account Without Mandatory Change from the Temporary Flag

1. Set a password with Temporary disabled.
2. Check that no `UPDATE_PASSWORD` from another source/policy interferes with the comparison.
3. Log in using an isolated session.
4. Confirm no change prompt is forced solely by the Temporary flag.
5. Note any other required actions if they still appear.

Do not interpret this result as "with Temporary off, the user never has to change their password." Expiration policies or admin-requested actions can still apply.

### Part C: Email Action If Sandbox Is Available

Send an `UPDATE_PASSWORD` email to a synthetic user. Verify the email, link, expiration, and final outcome. Do not upload emails containing active links to public reports.

## 14. Diagnosing Common Failures

| Symptom | What to Check |
|---|---|
| User appears in list but cannot log in | Is credential present, account enabled, and right user source? |
| Setting password rejected | Policy, permissions, federated source state, and request payload |
| Temporary off yet still prompted to change | `UPDATE_PASSWORD`, another policy, or external source status |
| Temporary on yet change screen does not appear | Are you truly using the target user and new password via interactive flow? |
| Still prompted again after changing | Did flow/action, external source policy, and credential update complete? |
| Browser profile logs in without password prompt | Existing SSO session or another auth method is being used |
| Reset API returns `403` | Credential management permissions for the right user/realm |
| Request succeeds yet delivered credential fails | Right user, right realm, subsequent overwrite, or wrong handover channel |
| Email does not arrive | SMTP, recipient, timing, queue, and delivery policy |
| Link opens wrong server | Hostname/proxy/base path and opening device |
| Old and new passwords both rejected | Check brute-force lockout, user enabled status, and method used |

Never hand over a real password to support staff so they can test on your behalf. Providing version, realm, account type, operation, timestamp, and sanitized messages is enough to begin narrowing down the issue.

Do not enable logging of request bodies containing secrets just to debug policy errors. Choose observation mechanisms that do not expose credential values.

## 15. Evidence Management and Lab Cleanup

Evidence should include:

```text
Realm, version, and user ID:
Account source:
Password policy used for the test:
Selected Temporary setting:
Observed required action:
Outcome of change at first login:
Outcome of fresh login:
Outcome of testing initial password:
Extent of MFA/session verification:
Remaining lab artifacts or credentials:
```

Never include passwords, OTPs, MFA QR codes, cookies, access tokens, or live action links in reports.

At lab completion:

- Revoke or delete the test users according to lifecycle decisions.
- Clean up sessions and credentials of dedicated lab admin tools.
- Clean sandbox mailboxes and unneeded secret copies.
- Do not delete shared password policies or other people's users to reset the environment.
- If keeping users for further study, store credentials via controlled mechanisms and document ownership.

## 16. Self-Check Questions

1. What three distinct questions do creating a user, setting a credential, and assigning roles answer?
2. Does enabling Temporary automatically set a minute-based expiration on the password?
3. Why can a temporary password not be treated like an OTP?
4. When should you avoid casually adding a local password for a user authenticating via an external IdP?
5. Where else can a mandatory change prompt come from when Temporary is disabled?
6. Why should you not use a new tab in the same browser profile to prove a new password works?
7. Does changing a policy automatically convert old passwords into policy-compliant values?
8. How do the lifecycles of an `UPDATE_PASSWORD` link and a temporary password differ?
9. After a reset due to suspected compromise, what states besides the password must be inspected?
10. What evidence should an admin rely on instead of asking users to send their new password?

Provisioning an initial password is a handover of account control. A complete workflow requires the right principal, the right credential source, intentional change requirements, and verification via a fresh authentication without exposing secrets.