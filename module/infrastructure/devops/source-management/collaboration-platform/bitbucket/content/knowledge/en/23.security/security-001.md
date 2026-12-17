# Setting Up Two-Step Verification and Protecting Atlassian Accounts in Bitbucket Cloud

> **Chapter:** Security  
> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize development collaboration on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and team releases.  
> **Scope:** **Atlassian** accounts used to sign in to **Bitbucket Cloud**; **two-step verification (2SV**, often referred to as MFA/2FA), security keys, authenticator apps, passkeys, recovery, managed accounts/SSO, Git SSH/API tokens, CI/CD, and secure operations. Do not apply Bitbucket Server/Data Center instructions to Bitbucket Cloud. Security changes on real accounts must be performed by the account owner or an authorized administrator.

A team member is invited to review a pull request in the `payment-api` repository. An attacker obtains this person's Atlassian account password through a phishing login page. If the account relies solely on a password, the attacker can access Git source code, create tokens, modify CI, or abuse the user's permissions to affect the release process. If the account has **two-step verification (2SV)** enabled and recovery methods properly managed, the compromised password **is not sufficient on its own** for interactive sign-in.

However, 2SV is not an "absolute shield": an exposed API token, a hijacked session, or a phished verification session can still cause an incident. Therefore, this lesson combines **sign-in protection**, **Git key/credential governance**, **Bitbucket permissions**, **CI protection**, and **recovery procedures**.

**Core message:** Enable 2SV using a strong method, store your **emergency recovery key** safely, protect your email account and devices, use **SSH or appropriately scoped API tokens** for Git/CI, and periodically review permissions/sessions/tokens. Never share passwords, OTP codes, QR codes containing TOTP seeds, recovery keys, passkeys, or private SSH keys with anyone.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain how Atlassian accounts are used to access Bitbucket Cloud, and why 2SV protects interactive sign-in.
2. Distinguish between **passwords**, **authenticator apps (TOTP)**, **SMS**, **security keys as a second step**, **passkeys for passwordless sign-in**, **emergency recovery keys**, and **API tokens**.
3. Identify which verification methods provide stronger phishing resistance and which carry risks from SIM swapping or entering codes into spoofed pages.
4. Navigate to the correct **Atlassian account Security settings**, enable 2SV, set up an authenticator/security key, and save the recovery key.
5. Add backup methods, replace verification devices, and revoke lost or suspected compromised methods.
6. Sign in using 2SV and distinguish between expired codes, time drift, or selecting the wrong account in the authenticator.
7. Understand how recovery for **managed** accounts differs from **unmanaged** accounts.
8. Distinguish between Atlassian organization policies, **SAML SSO/MFA at the identity provider**, and individually configured 2SV.
9. Recognize older Bitbucket Cloud documentation that still mentions **app passwords** and **SSH-only**, and map it to actual changes in 2026.
10. Choose **SSH keys** or **HTTPS with scoped API tokens/Git Credential Manager** for Git clone/fetch/push.
11. Explain why API tokens and SSH keys **do not automatically trigger a 2SV prompt** on every Git/API operation, and must be managed as privileged secrets.
12. Review account sessions, recovery options, token scopes/expiry, Git credentials, and repository permissions.
13. Build an action plan for a lost phone, lost security key, leaked token, malware-infected device, or employee offboarding.
14. Design security checklists for end users, workspace/organization administrators, and pipeline maintainers.

**Prerequisites:** A valid Atlassian account with access to Bitbucket Cloud. Repository Admin permissions are not required to enable 2SV for a **personal account**. Enforcing 2SV for managed accounts requires **organization admin** permissions in Atlassian Administration. This lab only inspects settings or uses your own sandbox devices; do not disable another person's 2SV.

## 2. Atlassian Account, Workspace, and Repository Are Three Distinct Scopes

```text
Atlassian account (identity: human.user@example.test)
     │
     ├── Sign-in: password / 2SV / passkey / SSO
     │
     ├── Git access: SSH key or HTTPS API token
     │
     └── App/API tokens and active sessions
                        │
                        ▼
                 Bitbucket Cloud
                        │
           ┌────────────┴────────────┐
           ▼                         ▼
    Workspace commerce-team     Workspace research-team
           │                         │
      Project/Repository         Other repositories
           │
      Permissions/PR/CI/deploy
```

An **Atlassian account** verifies *who is signing in*. **Workspace/repository permissions** determine *what that person is allowed to do*. **2SV** makes it harder for others to use a leaked password to sign in, but it **does not automatically reduce Write/Admin permissions** on the account once the person has legitimately signed in.

### 2.1. Protection Layers Do Not Replace One Another

| Layer | Question Addressed | Example |
| --- | --- | --- |
| Identity sign-in | Is this the rightful account owner? | Password + security key |
| Recovery | Can access be restored if the primary method is lost? | Emergency recovery key |
| Account/session | Which sessions/tokens are still active? | Token audit, sign out |
| Repository access | Is Read/Write/Admin granted? | Repository permissions |
| Branch protection | Are pushes/merges allowed on critical branches? | Branch restrictions |
| Pull request review | Are sufficient approvals/checks met? | Merge checks |
| CI credentials | Which secrets can the pipeline access? | Scoped API tokens, secured variables |
| Deployment protection | Who can deploy to production? | Deployment permissions and IAM |

A user with 2SV enabled should still not hold repository Admin on every project unless required for their job.

## 3. How Does Two-Step Verification (2SV) Work?

In a typical sign-in flow:

```text
1. Open the genuine Atlassian page
               │
               ▼
2. Enter email + password
               │
               ▼
3. Prompt for second verification factor
   ├── Hardware security key
   ├── Authenticator app / TOTP code
   └── SMS code if this method is allowed
               │
               ▼
4. Valid verification → Create sign-in session
               │
               ▼
5. Access Bitbucket according to account permissions
```

2SV reduces the risk of **a compromised password alone**. An attacker who has the password but lacks the second factor can be blocked at step 3.

### 3.1. "Two-Step" Does Not Mean "Two Passwords"

- **Something you know:** password.
- **Something you have:** security key or device with an authenticator app.
- **Device-bound cryptographic key:** passkey/security key using public/private key cryptography and user presence verification, depending on how it is used.
- **Backup code:** recovery key used to regain access when the second factor is lost; must be guarded extremely tightly.

Merely asking the user to enter a password **twice** does not constitute two-factor verification.

### 3.2. What 2SV Does Not Solve on Its Own

2SV does not automatically prevent:

- Real-time phishing that captures an OTP code for immediate replay.
- An attacker stealing an active session cookie.
- An already exposed API token or SSH private key.
- Malware or malicious browser extensions on the device.
- Abuse of permissions by a legitimately authenticated user.
- Direct pushes to an unprotected branch.
- Secrets leaked in pipeline logs or artifacts.

Therefore, it is still necessary to protect devices, email, tokens, networks, and repository policies.

## 4. Choosing a Verification Method: Practical Comparison

| Method | Nature | Advantages | Risks/Limitations |
| --- | --- | --- | --- |
| **Security key** | Hardware key used in the 2SV flow | Strong phishing resistance, requires physical device | Lost/damaged key, requires backup |
| **Authenticator app** | Generates short-lived TOTP codes | Independent of SMS or cellular signal | Codes can be phished; device loss |
| **SMS** | Code sent via phone number | Easy to start when no other tool is available | SIM swap, social engineering, no signal |
| **Passkey** | Passwordless sign-in using device-bound key/credential store | Phishing-resistant, convenient | Not identical to "security key as 2SV"; depends on account type/policy |
| **Emergency recovery key** | Backup recovery code, single-use | Recovers account when 2SV methods are lost | If exposed, can bypass the recovery barrier |
| **API token** | Credential for automated Git/REST | Can be scoped, no OTP needed per API call | If exposed, grants API access within token scope |
| **SSH key** | Key pair for Git SSH authentication | No password needed per Git command | Leaked private key remains dangerous |

**Recommendation:** For accounts with administrative or release privileges, use a **security key** as the primary method if possible, add a separate backup method, and store the recovery key securely. An authenticator app is another common option. SMS should only be a limited option when stronger methods are not yet available.

## 5. Distinguishing Between a Security Key for 2SV and a Passkey

Both mechanisms can use a device like a YubiKey, but their sign-in purposes differ.

### 5.1. Security Key as the Second Verification Step

Typical flow:

```text
Account email + password
        │
        ▼
Security key challenge
        │
        ▼
Touch / verify security key
        │
        ▼
Logged in
```

Here, the security key **replaces the OTP code in the second step**.

### 5.2. Passkey for Passwordless Sign-In

Typical flow:

```text
Open Atlassian login
        │
        ▼
Select Passkey
        │
        ▼
Biometric / device PIN / hardware key confirmation
        │
        ▼
Signed in without typing account password
```

According to Atlassian, passkeys provide a sign-in method **without requiring a password or separate two-factor verification in the same flow**. This does not mean passkeys "skip security"; they rely on public-key cryptography and device verification, which typically reduces phishing and password reuse.

### 5.3. Passkey Availability Depends on Account Type

- For unmanaged accounts, Atlassian Account Security settings may display **Passkeys → Create and manage passkeys**.
- For **managed accounts**, organization admins can allow or block passkeys in the authentication policy per Atlassian Administration documentation; **they are blocked by default** under current guidance.
- If an organization **enforces SSO**, the Atlassian passkey setting may not appear; use the sign-in methods supported by the identity provider.
- Do not assume every Bitbucket user sees the exact same passkey button.

**Important:** Using a passkey to sign in does not turn a Bitbucket SSH key or API token into a passkey.

## 6. Preparation Before Enabling 2SV

### 6.1. Account and Device Checks

- [ ] Confirmed you are using the correct Atlassian account (email and workspace).
- [ ] Recovery email account is protected by its own MFA.
- [ ] Strong, unique password stored in a trusted password manager.
- [ ] Verification device (phone/security key) is under your control.
- [ ] Have a secure location to store the **emergency recovery key**.
- [ ] If using TOTP, phone system clock is set to automatic synchronization.
- [ ] Know whether the account is managed or unmanaged.
- [ ] If needed, have a backup method ready so you are not locked out if one device is lost.

### 6.2. Git/CI Checks Before Changing Sign-In

If the account is currently using:

- HTTPS clone/push with an **account password** in legacy tooling;
- Git Credential Manager;
- Local SSH keys;
- CI/CD cloning source or calling the Bitbucket REST API;
- Atlassian API tokens or organization-issued tokens;

inventory each flow. **2SV protects interactive login**, whereas automated tools require **supported credentials** such as SSH or API tokens/OAuth — they cannot wait for a user to enter an OTP code on every build.

### 6.3. Do Not Blindly Force Every Tool to Switch to SSH

Some longstanding Bitbucket Cloud 2SV pages still state "use SSH only" or mention "app passwords." As of 2026, Bitbucket Cloud supports Git over **HTTPS with scoped API tokens/Git Credential Manager**; legacy app passwords have been retired. For new designs, follow current authentication documentation rather than copying old pages verbatim.

## 7. Enabling 2SV from the Current Atlassian Account Security Page

Atlassian directs users to visit:

```text
https://id.atlassian.com/manage-profile/security
```

### 7.1. Personal User Procedure

1. Open the Security URL by typing it directly or navigating from an official Atlassian page; do not click suspicious links in emails.
2. Sign in to the correct Atlassian account.
3. Select **Manage two-step verification**.
4. When prompted, enter your password on the official page and select **Set up**.
5. Choose a method displayed by the system, prioritizing **Security key** or **Authenticator app**.
6. Follow the prompts to register and confirm the method.
7. Store the **emergency recovery key** in a safe place—never on the desktop or inside a repository.
8. If allowed, add a second backup method.
9. Review settings and confirm 2SV shows as enabled.
10. Test the next sign-in using the new method on a device you control.

Atlassian may keep you signed in on the current device and **may sign you out of other devices** when enabling 2SV. Do not treat an active browser session as proof that 2SV is not enabled.

### 7.2. Why Bitbucket Settings Pages May Differ

The **Bitbucket Personal settings → Two-step verification** page is still described in older Bitbucket Cloud documentation. However, Atlassian Account Security is the modern canonical location for the **sign-in account**. Interfaces may vary by account type/managed policy; if the Bitbucket menu does not match a screenshot, use the account security page and current documentation.

### 7.3. Confirming Completion Without Exposing Secrets

You only need to verify:

```text
Two-step verification: Enabled
Methods: Security key / Authenticator app (depending on type)
Emergency recovery key: Stored securely (do not disclose contents)
```

Never send QR codes, TOTP secret seeds, current OTPs, or recovery keys to instructors, colleagues, or support via chat.

## 8. Setting Up an Authenticator App: TOTP

An authenticator app uses a **secret key** registered during setup to generate time-based one-time passwords. Common apps mentioned by Atlassian include Google Authenticator, Authy, and Duo.

### 8.1. Procedure

1. Install a trusted authenticator app on a protected device.
2. Under **Manage two-step verification**, select **Enable authenticator app**.
3. View the QR code displayed on the official Atlassian page.
4. Scan the QR code using the authenticator; do not take a screenshot and upload it to another service.
5. Select the Atlassian entry in the app.
6. Enter the current code as instructed and verify success.
7. Confirm 2SV is enabled and save the emergency recovery key.
8. When changing devices, prepare backup methods before deleting the old authenticator.

### 8.2. How TOTP Works

```text
Secret seed (shared during setup)
            +
       Current time
            │
            ▼
      Temporary OTP
            │
     User enters code
            │
            ▼
    Atlassian verifies
```

Codes rotate after a short interval. If **the clock on your phone is wrong**, codes may be rejected even when you are viewing the right account.

### 8.3. Common Errors

- Looking at the code for a different Atlassian account in the same app.
- Copying a code with spaces or extra unwanted characters.
- Code expired before submission.
- System clock skew.
- Scanning an old QR code after the setup flow was regenerated.
- Untrusted software syncing or exporting TOTP seeds externally.

**Do not troubleshoot by asking a user to send their OTP code to someone else.** If support is needed, ask only for the error description, never collect codes.

## 9. Setting Up a Hardware Security Key

A hardware security key is a strong 2SV method because its verification mechanism binds to the website and physical device.

### 9.1. Steps

1. Go to **https://id.atlassian.com/manage-profile/security**.
2. Open **Manage two-step verification**.
3. If prompted, enter your password to **Unlock settings**.
4. Select **Enable security key** or **Register new key**.
5. Assign a meaningful name such as `primary-usb-key` (do not include sensitive serial numbers).
6. Select **Register key**.
7. Follow the browser/OS prompts to connect, touch, or confirm the key.
8. Confirm the key name appears in the registered list.
9. If possible, add a backup key **and do not carry it in the same bag as the primary key**.
10. Store the recovery key securely and review your plan if all keys are lost.

### 9.2. When Are Security Keys Especially Useful?

- Repository administrators.
- Workspace/organization admins.
- Release managers with production deployment privileges.
- Users authorized to manage API tokens, OAuth consumers, or CI credentials.
- Accounts with access to sensitive source code, secrets, or data.

### 9.3. Avoid Confusing Three Types of "Keys"

| Name | What Is It Used For? | Are They Interchangeable? |
| --- | --- | --- |
| Hardware security key / FIDO key | Sign-in verification | Not a Git SSH private key |
| SSH private key | Git authentication over SSH | Not used as 2SV for Atlassian login |
| API token | Scoped Git HTTPS / REST authentication | Does not prompt for OTP on every API call |

Never copy hardware key recovery material or an SSH private key into a Bitbucket repository.

## 10. SMS: Limited Option and Risks

According to Atlassian Account documentation, **SMS is only available when setting up your first 2SV method**. To choose it, the UI may show **Limited security option → Get started with SMS**.

### 10.1. Why Is It Weaker?

- **SIM swap:** an attacker takes over your phone number.
- **Phishing:** SMS codes can be entered into a fake login page.
- **No signal/roaming:** unable to receive codes when needed.
- **Number recycling:** changing phone number ownership can impact recovery.
- **Social engineering:** fraudsters call and ask you to read out the OTP.

Therefore, Atlassian recommends using a stronger method and only selecting SMS when no better option is available.

### 10.2. If Currently Using SMS

- Protect your mobile carrier account with a PIN or equivalent policy.
- Upgrade to an authenticator app or security key when possible.
- Never put phone numbers or verification codes into issues/PR comments.
- Configure a supported backup method.
- If control of the phone number is lost, treat it as an account security incident.

## 11. Emergency Recovery Key: The Last-Resort Recovery Key

Atlassian Account guides users to generate an **emergency recovery key** when enabling 2SV. This is the fallback method to regain access if you lose your security key, phone, or authenticator.

### 11.1. A Recovery Key Is Single-Use

Under current Atlassian Account behavior:

1. Reach the second-step verification prompt.
2. Select **Use recovery key**.
3. Enter your saved emergency recovery key.
4. After valid use, the system issues a **new recovery key** because the old key is single-use.
5. **Save the new key**; do not continue relying on the old key.

**Do not confuse this with legacy Bitbucket documentation mentioning a set of "6 recovery codes."** Modern Atlassian accounts/UIs use a single-use emergency recovery key flow that generates a new key; follow the official prompts displayed on your account.

### 11.2. How to Store the Recovery Key

Do:

- Save it in a password manager protected by strong authentication, or an organization-approved secure vault.
- Consider a printed copy stored in a physically secure location if permitted by policy.
- Ensure authorized recovery access is available if the primary device is lost.
- Control copying, syncing, and unauthorized visibility.
- If compromise is suspected, replace the recovery key while still signed in.

Do not:

- Commit it to Git, or put it in `README.md`, `.env`, or `bitbucket-pipelines.yml`.
- Put it in public tickets, PR comments, or screenshots.
- Send it over regular email/chat to others.
- Store it in build artifacts, caches, or Jenkins logs.
- Store it exclusively on the same phone used as the authenticator.

### 11.3. Generating a New Recovery Key While Signed In

Under **Manage two-step verification → Create new emergency recovery key**, follow the instructions and save the new key. Atlassian explicitly notes that generating a new key **replaces the old key**.

## 12. Signing In After Enabling 2SV

### 12.1. With a Security Key

```text
Email + password
     │
     ▼
Browser prompts for registered security key
     │
     ▼
Connect/touch/confirm key
     │
     ▼
Atlassian signs you in
```

Requires a compatible browser and device. If the key is not recognized, try a current supported browser, verify the key is registered to the correct account, and use backup/recovery if needed.

### 12.2. With an Authenticator or SMS

```text
Email + password
     │
     ▼
Enter current code from registered method
     │
     ▼
Valid code → session created
```

Do not treat unexpected OTP requests as legitimate. If a caller asks you to read a code "to assist with sign-in," **refuse**. Only enter OTPs on the official sign-in page you intentionally navigated to.

### 12.3. With a Passkey

A passkey is a **separate sign-in method**, typically not requiring a password beforehand like traditional 2SV. If allowed by your account/organization, select **Passkey** on the Atlassian login page and verify with biometrics/PIN/security key as prompted.

Do not confuse signing in with a passkey with having added a backup authenticator app; check recovery methods separately.

## 13. Managed Accounts vs. Unmanaged Accounts

### 13.1. Unmanaged Account

An account not managed by an organization typically allows the account owner directly to:

- Enable 2SV.
- Register security keys/authenticators.
- Manage the recovery key.
- Check Passkeys if available.
- Recover the account through email and Atlassian Support flows.

The owner bears primary responsibility for the password, recovery email, and backup methods.

### 13.2. Managed Account

An organization admin can verify a domain and manage user identities through **Atlassian Administration**. For managed accounts, several settings are governed by **authentication policies**.

The organization can:

- Require 2SV.
- Define password/session policies.
- Allow or block third-party login/passkeys depending on feature availability.
- Manage API token conditions within supported policy scope.
- Configure SAML SSO if covered by plan/entitlement.
- Assist with 2SV resets through identity verification workflows.

**Managing an account does not grant permission to ask users for their OTPs or recovery keys.** Admins use audited, verified reset workflows rather than collecting user secrets.

### 13.3. Responsibility Matrix

| Task | Account Owner | Organization Admin | Repository Admin |
| --- | --- | --- | --- |
| Set up personal 2SV methods | Yes | Guidance/policy | Not on user's behalf |
| Store emergency recovery key | Account owner | Never request key | Never request key |
| Enforce 2SV for managed users | No | Yes, in policy | No |
| Configure IdP MFA with SSO | Follow IdP guidance | IdP/identity admins | No |
| Reset 2SV for managed user | Request assistance | Authorized workflow | Cannot self-execute |
| Grant Git repo Write/Admin | Per workflow | Depends on org | Yes, if authorized |
| Manage branch restrictions/merge checks | Not by default | Depends on config | Yes, if authorized |
| Rotate CI secrets/tokens | Relevant owner | Assist per permissions | Appropriate repo/CI maintainers |

## 14. Enforcing 2SV via Authentication Policy

Atlassian Support states that an **organization admin** can require 2SV for managed users on Atlassian Cloud; purchasing Guard Standard is not strictly required solely to set **Mandatory 2SV in a single policy**. However, creating **multiple authentication policies** or certain advanced features may require **Atlassian Guard Standard**.

### 14.1. Admin Procedure

1. Go to **admin.atlassian.com** and select the right organization.
2. Navigate to **Security → User security → Authentication policies**.
3. Select the policy covering the target managed accounts.
4. Select **Edit**.
5. Under Settings, choose **Mandatory for two-step verification**.
6. Save changes.
7. Review **Directory → Managed accounts**.
8. Filter **Two-step verification → Not enabled** to identify users who have not enabled it.
9. Send internal enrollment/recovery instructions to users.
10. Follow up with users who have not completed setup without asking them to forward OTP codes to admins.

### 14.2. Precautions Before Enforcing

- Admins must secure their own accounts first and have a recovery plan.
- Verify managed users have eligible phones or security keys.
- The organization should have a helpdesk workflow for lost devices.
- With multiple policies, pilot on an appropriate small group first.
- Verify access for emergency accounts or administrative identities.
- Assess impact on user sessions and integrated applications.

Atlassian notes that upon enforcement, users **are not necessarily signed out immediately**; 2SV enrollment will be prompted at their next sign-in.

## 15. SSO: Configure MFA at the Identity Provider, Not at the Wrong Layer

### 15.1. SAML SSO Changes Where Verification Is Managed

If the organization enforces **SAML single sign-on**:

```text
User opens Bitbucket
       │
       ▼
Atlassian redirects to organization IdP
       │
       ▼
IdP passwordless / MFA policy
       │
       ▼
Successful identity assertion
       │
       ▼
Atlassian / Bitbucket session
```

According to Atlassian, when **SSO is enforced**, 2SV must be configured at the **identity provider (IdP)** rather than inside the Atlassian authentication policy.

Examples of IdPs include Microsoft Entra ID, Okta, or an equivalent service configured by the organization. You cannot infer which MFA method an IdP enforces solely from the Bitbucket UI.

### 15.2. Questions Admins Must Answer

- Who is in the SSO group? Are users outside the IdP locked out?
- Does the IdP enforce phishing-resistant MFA for admins?
- How are break-glass accounts protected and audited?
- When staff leave, how are Atlassian/IdP sessions and tokens handled?
- Do session timeouts and conditional access match risk levels?
- Are there integration service accounts that should not sign in interactively?

### 15.3. Do Not Enforce SSO on Users Missing from the IdP

Atlassian warns that if SSO is enforced for users who do not yet have corresponding accounts in the IdP, they **will not be able to sign in**. You must verify group memberships, create an appropriate policy for approved exceptions, and maintain a policy rollback plan.

## 16. Passkeys for Managed Users: Current Policy

In Atlassian Administration:

```text
Security → User security → Authentication policies
        → Edit policy → Authentication method → Passkeys
```

According to current administrative documentation:

- Passkeys are **blocked by default** for managed users.
- Organization admins can **Allow passkeys** or **Block passkeys** where applicable.
- When a policy **enforces SSO**, Atlassian passkey settings are not displayed.
- If an admin later blocks passkeys, active sign-in sessions are not automatically terminated; **Reset sessions** may be required following official procedures.

A separate account help page may state that passkeys are only for unmanaged accounts. Because product capabilities and policies have evolved, treat the **actual UI and current authentication policy** as authoritative for managed accounts rather than rigidly assuming every account has or lacks the feature.

## 17. Bitbucket Cloud 2SV and Legacy Docs: Avoid Outdated Guidance

The Bitbucket Cloud **Enable two-step verification** page written for legacy workflows previously stated:

- Use SSH to interact with repositories after enabling 2SV.
- Third-party apps use app passwords.
- Multiple recovery codes are used under the old mechanism.

However, as of **December 15, 2026**:

1. **New app passwords could no longer be created starting September 9, 2025.**
2. **Remaining app passwords were disabled on June 9, 2026.**
3. **Scoped Bitbucket Cloud API tokens** are the replacement for Git HTTPS/REST and integrations.
4. Git via **SSH keys** remains supported.
5. **Git Credential Manager** is another supported option for managing HTTPS authentication.
6. Atlassian accounts now guide users through a **single-use emergency recovery key** on the security page.
7. Passkeys and SSO can alter the interactive login flow.

**Do not follow old documentation instructing users to "create an app password" in 2026.** When Atlassian pages differ in described behavior, prioritize **current guidance matching the exact product and authentication method**, rather than guessing.

## 18. Git Over SSH After Enabling 2SV

SSH is a practical way for a Git client to access Bitbucket Cloud without entering a password and OTP on every fetch/push.

### 18.1. Two Parts of an SSH Key

```text
SSH public key  → Registered on your Bitbucket Cloud account
SSH private key → Kept only on the account owner's machine, can be protected by a passphrase
```

**A public key is not a secret. A private key is a secret.** Never upload a private key to Bitbucket, screenshot it, or put it in CI logs.

### 18.2. Checking Key Pairs on a Personal Machine

The commands below are examples for learners to **run on their own machines if needed**. Do not run them on a shared production runner; do not overwrite existing keys.

```bash
# Inspect existing public keys if the directory exists.
ls -l ~/.ssh/*.pub

# Create a new key with a distinct filename; only run after confirming no collision.
ssh-keygen -t ed25519 -C "bitbucket-personal"
```

When prompted for a file path, choose a new filename and a strong passphrase. Avoid creating passphrase-less keys on a personal laptop unless justified with alternative protections.

### 18.3. Registering in the Right Place

1. Go to Bitbucket Cloud → **Personal settings → SSH keys** or the current equivalent location.
2. Select Add SSH key.
3. Paste the **contents of the `.pub` public key**, not the private key.
4. Add a label identifying which machine uses it.
5. Verify the fingerprint and save per policy.
6. When a laptop is lost or staff depart, **revoke the corresponding key**.

### 18.4. Selecting the SSH Clone URL from the Repo UI

In Repository → Clone, choose SSH and copy the current URL, illustrated as:

```text
git@bitbucket.org:commerce-team/payment-api.git
```

In a local repository:

```bash
git remote -v
git remote set-url origin git@bitbucket.org:commerce-team/payment-api.git
```

`git remote set-url` modifies local configuration; run it only after confirming the correct workspace/repo/remote. Do not paste `git remote -v` output into public tickets/logs if an existing URL contains credentials.

### 18.5. Testing Git SSH Safely

```bash
ssh -T git@bitbucket.org
git ls-remote origin
```

If prompted for a host key on first connection, **verify the fingerprint against official documentation** instead of blindly typing `yes`. Do not disable `StrictHostKeyChecking` just to silence errors.

## 19. Git HTTPS: Using API Tokens or Git Credential Manager

Enabling 2SV does not mean Git over HTTPS is prohibited. Bitbucket Cloud currently supports **scoped API tokens** with HTTPS and **Git Credential Manager (GCM)** per official documentation.

### 19.1. Cloning and Entering the Token at the Prompt

A safer example than embedding a token in the URL:

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/commerce-team/payment-api.git
```

When Git prompts for a password, enter an **API token** issued with the appropriate scope. Do not enter your **Atlassian account password** at the Git HTTPS password prompt when using this API token approach.

Bitbucket documentation allows using your real **Bitbucket username** or the static username `x-bitbucket-api-token-auth` / `x-token-auth` for Git HTTPS API tokens. **Do not confuse this with REST Basic auth**, where the username must be your **Atlassian email** when using a user API token.

### 19.2. Common Scopes

| Task | Typically Required API Token Scopes |
| --- | --- |
| Git clone / fetch / pull | `read:repository:bitbucket` |
| Git clone and push | `read:repository:bitbucket`, `write:repository:bitbucket` |
| Read PR via REST | PR/repository scopes required by the API endpoint |
| Write build status | Scopes required by the Commit statuses endpoint |
| CI publish package | Package-specific read/write scopes and linked repo permissions |

**Do not grant every scope "just to avoid errors."** If a token is only for cloning, do not grant write repository, admin, or package publish.

### 19.3. Using GCM to Manage HTTPS

Git Credential Manager can handle Git HTTPS authentication so you do not have to paste tokens into the command line repeatedly.

```text
Git CLI → HTTPS remote → Git Credential Manager
                                  │
                                  ▼
                           Supported auth flow
                                  │
                                  ▼
                             Bitbucket Cloud
```

GCM does not replace 2SV on interactive Atlassian login. It manages Git credentials via supported methods; you must still secure the device, OS keychain/credential store, and access to the underlying token.

### 19.4. Never Embed an API Token in the Remote URL

Avoid:

```text
https://USERNAME:TOKEN@bitbucket.org/workspace/repo.git
```

because the token can be saved in `.git/config`, shell history, or process arguments and exposed in logs. Use a credential manager, SSH, or secure secret injection provided by your CI platform.

## 20. API Tokens and 2SV: Two Different Control Layers

Atlassian describes API tokens as credentials for scripts/REST or Git, with **scopes**, optional workspace restrictions, and expiration dates.

### 20.1. Why Don't API Tokens Prompt for an OTP?

```text
Interactive browser login:
  Password + second factor (or passkey/SSO)

Git/REST machine access:
  Scoped token or SSH key, no interactive OTP prompt
```

Therefore, **enabling 2SV does not render a leaked API token harmless**. Anyone holding a valid token can still call APIs within the token's permissions without entering an OTP.

### 20.2. API Token Governance Rules

- Create one token **for one specific purpose**; do not share across every tool.
- Grant only necessary scopes.
- Restrict to a workspace if the feature supports it.
- Set a short expiration commensurate with risk.
- Assign an owner/consuming application and rotation schedule.
- Store in a password manager/secret manager; never commit to Git.
- Never share personal tokens over chat/issues.
- When compromise is suspected, **revoke the token** and issue a new one; do not only change your password.
- Separate human account tokens from organization-approved service identities.

### 20.3. Current Token Expiration Rules

According to Atlassian Account Support:

- New tokens default to **one-year** expiration since December 15, 2024.
- When creating one, you can choose between **1 day and 1 year** depending on product/type.
- Atlassian enforced expiration limits on many older tokens with transition milestones in 2026.

Never assume tokens "never expire." CI administrators need rotation plans before expiration dates to prevent broken pipelines.

### 20.4. A Note on Managing Bitbucket Tokens

Atlassian Bitbucket Cloud docs state that certain restrictions on **user API tokens** in Atlassian Administration **do not extend to creating Bitbucket API tokens**; managed users can still create Bitbucket tokens subject to product rules.

Therefore, do not conclude "tokens are blocked in org policy, so all Bitbucket credentials are guaranteed blocked." Verify **Bitbucket-specific policies and actual repo/token permissions**, combined with auditing and rotation.

## 21. Git Credentials Do Not Bypass Permissions and Branch Protections

An SSH key or API token can authenticate successfully yet still be denied when pushing to `main` because:

- Only Read repository access is granted.
- The token lacks the write scope.
- A branch restriction blocks direct pushes.
- The repository enforces merge-via-PR policy.
- Workspace/account permissions were revoked.

This is **correct security behavior**, not a reason to disable 2SV or remove branch restrictions.

### 21.1. Diagnostic Examples

| Situation | Correct Conclusion |
| --- | --- |
| UI login requires 2SV but `git fetch` over SSH does not ask for OTP | SSH is a separate auth mechanism; normal behavior |
| `git push main` denied after SSH authenticates | Check permissions and branch restrictions |
| HTTPS clone returns 401 | Wrong token/username/scope or credential manager issue |
| CI job cannot see repo | Service credential may lack Read or be expired |
| Someone has 2SV enabled but holds workspace-wide Admin | 2SV does not remove Admin privileges |
| Commit build is green | Does not automatically permit production merge/deploy |

## 22. Lost Phone or Security Key: Handle in Order

### 22.1. If a Backup Method Remains

1. Try a secondary security key or a still-working authenticator app.
2. If none is available, use the **emergency recovery key** on the login screen as prompted.
3. Upon using a recovery key, save the **new key** issued by Atlassian.
4. Sign in and review the list of registered methods.
5. Revoke the method tied to the lost device.
6. Register a new method and valid backup.
7. Audit sessions, tokens, and account activity if device theft is suspected.

### 22.2. If Still Signed In on Another Device

If another session remains valid:

- Open Account Security via the official URL.
- Select **Manage two-step verification**.
- If required, authenticate with a still-valid verification mechanism.
- Generate a **new emergency recovery key** if the old key is suspected exposed.
- Register a replacement key/authenticator before disabling the old method.

**Do not assume an open session lets you remove a second factor without re-verifying.** The Security page may prompt for your password or an additional key.

### 22.3. If No Methods Remain

- Stop repeatedly guessing OTPs or recovery keys.
- Verify you are using the right email and account.
- Determine whether the account is managed or unmanaged.
- For unmanaged accounts: use Atlassian's official recovery flow.
- For managed accounts: contact organization IT/helpdesk and follow their identity verification procedure.
- Reject any instruction asking you to "send the recovery key to an admin" or transfer your account via an unfamiliar site.

## 23. Unmanaged Account: Email Recovery and Waiting Period

Atlassian outlines the following when both 2SV methods and the recovery key are lost:

1. Open the official recovery screen.
2. Select **Use recovery key?** if possible.
3. If unavailable, select **Can't find your recovery key?**.
4. Select **Send recovery email**.
5. Receive the first email with process information.
6. After roughly **24 hours**, you may receive a second email containing a **one-time link**.
7. Use the valid link to set up 2SV again, following the prompts.
8. If emails do not arrive, contact Atlassian Support through official channels.

**The 24-hour wait is a security safeguard in the current support flow, not a guaranteed SLA for every situation.** Do not promise immediate recovery or seek unofficial "2FA unlock services."

### 23.1. Protecting the Recovery Email

If an attacker compromises the mailbox, the reset flow becomes an attack vector. Therefore, the email account also needs:

- Strong MFA/passkey.
- Unique password.
- Device security.
- Monitoring of forwarding rules and recovery methods.
- Auditing of anomalous sessions.

**An Atlassian account is only as secure as the protection around its critical recovery channels.**

## 24. Managed Account: Organization-Assisted 2SV Reset

For organization-managed accounts, Atlassian describes an **organization admin** workflow in Atlassian Administration.

### 24.1. Authorized Procedure

1. Helpdesk verifies the requester's identity using organizational procedures.
2. Admin opens **Security → User security → Authentication policies**.
3. When appropriate, temporarily moves the account into a policy where 2SV is **optional** to support reset.
4. Goes to **Directory → Managed accounts** and selects the target account.
5. Uses **Reset two-step verification** per official documentation.
6. Instructs the user to configure a new 2SV method.
7. Moves the account back to the original mandatory 2SV policy.
8. Audits sign-in permissions, sessions, and audit records.
9. Checks whether the incident involves device/credential compromise.

**This is a controlled admin action, not an instruction for users to bypass someone else's 2SV.** Do not switch an entire group to optional just to help one user; verify impact scope and audit trails.

### 24.2. When 2SV Has Not Been Set Up Yet

If a policy is mandatory but a user cannot enroll yet, Atlassian documents **temporarily moving the user to an optional policy** so they can sign in and enroll, then moving them back to the required policy. Do this only with authorization—never leave it as an unjustified permanent exception.

## 25. Replacing a Phone, Switching Devices, or Maintaining Methods

### 25.1. Before Switching Devices

- Check whether authenticator backup/export is permitted by policy.
- Have a backup security key or saved recovery key ready.
- Register the new method before removing the old one if the UI permits.
- Never copy TOTP seeds through untrusted apps.
- Verify the new device's clock is synchronized.
- Once successful, revoke the lost or decommissioned device/key.

### 25.2. Upon Offboarding or Team Transfer

Actions to be taken by the appropriate owners:

| Asset | Action |
| --- | --- |
| Managed Atlassian account | Deprovision/disable per IdP and organization process |
| Repository permissions | Revoke Read/Write/Admin grants no longer needed |
| SSH keys | Delete public keys tied to decommissioned devices/identities |
| API tokens | Revoke/rotate credentials by owner |
| CI/CD secrets | Rotate if previously accessible or managed |
| Deploy permissions | Revoke access to sensitive environments |
| Sessions | Reset/revoke sessions per product capabilities/conditions |
| Recovery method | Never store shared recovery keys for unauthorized groups |

**Changing a password is not a complete offboarding process** if API tokens or SSH keys remain valid under separate mechanisms.

## 26. Defending Against Phishing Targeting Atlassian Login

### 26.1. Example Attack Scenario

```text
Attacker sends fake "Bitbucket PR review requested" email
                │
                ▼
User clicks look-alike login page
                │
                ▼
User types password and TOTP
                │
                ▼
Attacker replays credentials/code immediately
                │
                ▼
Session compromised despite OTP
```

Security keys/passkeys are designed to bind verification to the true origin, so they generally resist this style of phishing far better than TOTP or SMS codes.

### 26.2. Red Flags to Watch For

- Emails demanding urgent login to prevent repository lockout within minutes.
- Domains resembling `atlassian.com` or `bitbucket.org` with extra characters or odd subdomains.
- Pages asking you to send a **recovery key/OTP** to "security support."
- Someone messaging "forward your code to get PR permissions."
- New browser extensions requesting access to all tabs and clipboard.
- Unexpected login prompts appearing when you did not initiate sign-in.
- Notifications containing URL shorteners or unfamiliar executables.

### 26.3. Actions When Phishing Is Suspected

1. Do not enter passwords or OTPs on unfamiliar pages.
2. Open the official Atlassian URL directly from a bookmark or manual entry.
3. Report to Security/IT through a verified channel.
4. If a password or OTP was disclosed, change the password and investigate active sessions.
5. If an API token or SSH private key was exposed, revoke that specific credential separately.
6. Inspect Git history, PRs, webhooks/Pipelines, and unusual changes.
7. If production secrets may be exposed, trigger incident response.

Never direct users to third-party "2FA checker" websites to verify a recovery key.

## 27. Securing Bitbucket Pipelines, Webhooks, and Runners Alongside 2SV

### 27.1. Why 2SV Alone Is Insufficient for CI

Pipelines or external Jenkins/Bamboo instances must operate automatically:

```text
CI job
  ├── Read Git repository via SSH/token
  ├── Call Bitbucket REST API
  ├── Read package registry
  └── Deploy to test/staging/production
```

A job cannot wait for a human holding a phone to enter an OTP on every `git fetch`. CI therefore uses **non-interactive credentials**, which require separate governance.

### 27.2. Essential Practices

- Store credentials in secured variables or a secret manager.
- Issue minimally scoped tokens with short, appropriate expirations.
- Exclude production credentials from PRs originating from forks or untrusted sources.
- Avoid using personal admin account tokens for long-lived pipelines.
- Maintain credential rotation without breaking builds.
- Protect `bitbucket-pipelines.yml` and Jenkinsfiles via PR review and branch restrictions.
- Restrict self-hosted runners that have internal network access.
- Never print secrets into logs or artifacts.
- Verify webhook signatures and event types when supported by the integration.
- Separate CI build status from deployment authorization.

### 27.3. Events to Audit After Account Compromise

| Category | Examples to Review |
| --- | --- |
| Git history | Unexpected commits, force pushes, deleted branches |
| PR activity | Unfamiliar approvals, policy-violating merges |
| Repository settings | Permissions, branch restrictions, merge checks |
| Pipelines | YAML edits to read secrets or trigger deploys |
| Webhooks | New unapproved destination URLs |
| OAuth/Connected apps | Apps granted unusual permissions |
| API tokens | New tokens or stale unneeded ones |
| SSH keys | Unfamiliar public keys |
| Deployment | Unexpected runs targeting staging/production |

Preserve logs and evidence per procedure; do not wipe traces before investigation.

## 28. End-to-End Scenario: Protecting the Payment API Team

The `commerce-team` includes:

- Developers who regularly review PRs.
- A repository admin.
- Jenkins CI on a private network.
- Bitbucket Pipelines for packages/builds.
- A release manager with production privileges.

### 28.1. Separation of Permissions and Methods

| Role | Interactive Verification | Git/CI Credential | Additional Controls |
| --- | --- | --- | --- |
| Developer | Authenticator/security key | Personal SSH or HTTPS scoped API token | Repo-level Read/Write |
| Repository admin | Security key + backup | Personal SSH; avoid shared admin API tokens | Branch/permission audit |
| CI service identity | Non-interactive scoped token/SSH deploy key | Only permissions needed for checkout/status | Secret store, isolation |
| Release manager | Security key/phishing-resistant method | Separate deployment credential | Manual/approval gates and IAM |
| Organization admin | Strong MFA or IdP MFA | Admin tokens minimized | Auth policy, audit, emergency access |

### 28.2. A Day with an Incident

09:00 — A developer receives a spoofed Atlassian email. They enter their password but do not enter the OTP after noticing the wrong domain.  
09:05 — Reports to Security and changes their password on the official page.  
09:10 — Reviews account recovery methods, tokens, and SSH keys.  
09:20 — The team audits Bitbucket PR activity and token scopes.  
10:00 — Security confirms no unauthorized sign-in sessions appear within available logs; monitoring continues.

If the user **had also entered the OTP** or lost a device, the response would need to escalate: audit sessions, revoke tokens, inspect Git/CI, and activate the appropriate incident process. Never assume no incident occurred solely because the password was changed.

### 28.3. Takeaways

- 2SV reduces risk; it is not an absolute guarantee.
- Security keys resist phishing better than OTPs in many scenarios.
- Recovery email and login devices are part of the attack surface.
- API tokens and SSH keys require separate lifecycle governance.
- Repo/branch/PR/deployment permissions determine the blast radius if an account is compromised.

## 29. Controlled Lab Exercises

### Exercise A — Identify Settings Locations

On a sandbox account or your own account:

1. Visit `https://id.atlassian.com/manage-profile/security`.
2. Locate **Manage two-step verification**.
3. List the methods actually permitted in the UI.
4. Check whether a **Passkeys** section appears.
5. Do not enable or disable methods if prohibited by organizational policy.
6. Record **enabled/disabled status** only—never screenshot QR codes or recovery keys.
7. Explain how managed accounts/SSO can change the UI.

### Exercise B — Design a 2SV Rollout Plan

A repository admin currently uses only a password. Draft a plan to:

- Configure a security key or authenticator as the primary method.
- Register a backup method.
- Securely store the emergency recovery key.
- Protect the recovery email.
- Audit SSH/API tokens for Git.
- Perform a controlled sign-in test.
- Audit sessions/tokens and schedule periodic reviews.

### Exercise C — Classify Credentials

| Credential | Appropriate Place of Use |
| --- | --- |
| Atlassian account password | Interactive sign-in when policy uses passwords |
| TOTP code | Second verification step on genuine login |
| Hardware security key | Second factor or passkey depending on flow |
| Emergency recovery key | Recovery when 2SV methods are lost |
| SSH private key | Git SSH client, kept private on the local machine |
| API token | Scoped Git HTTPS/REST |
| Bitbucket branch restriction | Protects push/merge rules, **not** a credential |
| CI secret variable | Stores credentials for automated tools |

### Exercise D — Switching Git from HTTPS to SSH

In a **sandbox repository**, inspect `git remote -v`, use the SSH URL copied from the Clone UI, verify the SSH host fingerprint, and test `git ls-remote origin`.

Never modify a production repo's remote or register a private key on Bitbucket. If you do not yet have an SSH key, generate a distinctly named key with a strong passphrase and register the **public key**.

### Exercise E — HTTPS with an API Token

Suppose an application only needs to clone a private repository:

1. Choose the minimal scope `read:repository:bitbucket`.
2. Do not grant `write:repository:bitbucket` if pushing is unnecessary.
3. Configure Git Credential Manager or the Git password prompt.
4. Do not embed the token in the URL.
5. Set an expiration/rotation date.
6. Explain why an account password is not an API token.

### Exercise F — Recovery Scenario

A developer loses the phone containing their authenticator app but still has their hardware security key.

- Which method should they try to sign in with?
- Do they need to use the recovery key immediately?
- Which method needs to be revoked?
- If a recovery key is used, what must be done with the new key?
- If both methods are lost, how do managed and unmanaged recovery processes differ?

### Exercise G — Organizational Policy

An organization has 200 managed accounts: one group uses standard Atlassian login, while another enforces SAML SSO.

Explain:

- Non-SSO group: where does the admin enforce 2SV?
- SSO group: where is MFA enforced?
- Why might a pilot policy / multiple policies depend on entitlements?
- How can admins locate accounts that have not enabled 2SV?
- Why shouldn't IT ask all users to send their OTPs?
- When a user loses a device, what must the helpdesk verify before resetting?

### Exercise H — Token Leak Response

A scoped API token used by Jenkins appears in a public log. The token owner's account has a security key enabled.

Answer:

1. Does having a security key render the leaked token useless?
2. What must be revoked?
3. Where must credentials be rotated in Jenkins?
4. How do you search for anomalous requests/calls?
5. Why inspect scopes and expiry?
6. How do you prevent tokens from appearing in logs next time?

## 30. Troubleshooting

| Symptom | Possible Cause | Safe Check | Resolution |
| --- | --- | --- | --- |
| **Manage two-step verification** missing | Account uses SSO/managed policy or UI changed | Account Security, org policy | Review org policy / Atlassian docs |
| Passkeys option missing | Account type/policy disallows it | Managed/SSO status | Check auth policy; do not guess |
| Authenticator code rejected | Wrong account, expired, trailing space | Right account in app, device clock | Enter fresh code, sync clock |
| Cannot add SMS as a second method | SMS is only supported during initial enrollment | Account support docs | Choose security key or authenticator |
| Security key not recognized | Key unregistered, incompatible browser/OS | Device, latest browser | Use backup, verify compatibility |
| Lost phone, still have security key | Valid verification method remains | Sign in with key | Remove phone method, add new device |
| Lost both key and authenticator | No 2SV methods available | Recovery key | Use official recovery flow |
| Recovery key already used | Key is single-use | Account Security | Save the newly issued key |
| No recovery key, unmanaged account | Email-based recovery required | Recovery flow | Use official email recovery; expect waiting period |
| Managed user locked out by 2SV | Mandatory policy and lost device | Organization admin/helpdesk | Reset per audited policy |
| Enforced SSO, 2SV config unavailable in Atlassian policy | MFA belongs to IdP | SSO policy | Configure MFA at the IdP |
| `git fetch` via SSH does not ask for OTP | SSH key is non-interactive auth | Remote protocol | Normal behavior; protect private key |
| HTTPS Git returns 401 | Wrong username/token or expired token | Git Credential Manager, scopes | Replace with valid API token |
| HTTPS Git clone fails using Atlassian email as username | Git HTTPS API token uses different username rules | API token Git docs | Use Bitbucket username or static username |
| REST Basic auth fails with 401 using Bitbucket username | REST Basic requires Atlassian email | API token REST docs | Use Atlassian email + scoped token |
| App password stopped working | Disabled as of 09/06/2026 | Tool config | Migrate to API token/OAuth/SSH |
| CI stopped after 2SV | Script used account password | Jenkins/Pipelines auth config | Switch to scoped API token or SSH |
| Token has right scope but Git push denied | Missing repo Write or branch restriction | Repo ACL and branch policy | Do not bypass; request proper access |
| Password changed yet API calls keep running | Tokens/keys have independent lifecycles | Token/SSH inventory | Revoke/rotate relevant credentials |
| Valid OTP entered yet login warning appears | Phishing/session issue or policy | URL, security alerts | Stop, contact Security |
| Account has security key yet suffers takeover | Session/token leak, endpoint compromise | Audit logs, tokens/sessions | Incident response, credential rotation |
| New user cannot sign in when SSO enforced | Missing from IdP | IdP membership | Fix provisioning/policy |
| Browser stays signed in after enforcing 2SV | Sessions are not always reset immediately | Auth policy/status | Verify on next sign-in |
| Account cannot see Bitbucket repo | Repo permissions not granted | Workspace/repository ACL | Fix permissions, not 2SV |
| CI green yet PR merge blocked | Other merge checks/approvals unmet | PR status | Satisfy policy; do not disable security |

### 30.1. Layered Diagnostic Sequence

1. **Account:** is this the right Atlassian account/email?
2. **Model:** managed or unmanaged? Is SSO enforced?
3. **Method:** password+2SV, security key, passkey, or IdP MFA?
4. **Device:** right account in authenticator, system clock synced?
5. **Recovery:** is a backup method or emergency recovery key available?
6. **Git:** using SSH or HTTPS? Correct username/token format?
7. **Token:** unexpired, correct scopes, sufficient account/repo permissions?
8. **CI:** service identity and secrets stored properly?
9. **Repository:** are branch restrictions/merge checks legitimately rejecting?
10. **Incident:** any signs of phishing, session theft, or token leakage?

Never "fix" an issue by disabling 2SV organization-wide or handing out Admin rights indiscriminately.

## 31. Self-Assessment Questions

1. What risk does 2SV protect Bitbucket Cloud users from?
2. Why does 2SV not replace repository permissions?
3. What is the difference between an Atlassian account and a Bitbucket workspace?
4. How do a security key, authenticator app, and SMS differ?
5. Why do security keys typically resist phishing better than SMS/TOTP?
6. How can SMS be compromised via SIM swapping?
7. Why is a passkey not simply another name for TOTP?
8. How does a passkey differ from a security key used as a second step?
9. What is the official URL for managing Atlassian account 2SV?
10. What must you save immediately after enabling 2SV?
11. Can an emergency recovery key be reused?
12. What must you do after using a recovery key?
13. If you suspect your recovery key was exposed while still signed in, what action should you take?
14. Why should you never send a TOTP QR code over chat?
15. When a TOTP code is rejected, what causes should you check?
16. If you lose your phone but still have a security key, how should you handle it?
17. When both 2SV methods and the recovery key are lost, through what channel does an unmanaged account recover?
18. Whom must a managed user contact when locked out due to 2SV?
19. In which menu does an organization admin enforce 2SV?
20. What entitlement may multiple authentication policies require?
21. When SAML SSO is enforced, where is 2SV/MFA configured?
22. Why can SSO lock out users who lack an account in the IdP?
23. Are passkeys allowed by default for managed users?
24. Why might an active login session remain alive after enforcing 2SV?
25. On what date were Bitbucket app passwords disabled?
26. Why should you stop following legacy app password documentation?
27. How does a Git SSH private key differ from a FIDO security key?
28. Can Git HTTPS use API tokens after enabling 2SV?
29. How does the Git HTTPS API token username differ from the REST Basic API token username?
30. Which API token scope is typically needed for Git clone?
31. If a token only fetches source code, should write repo scope be granted?
32. Why doesn't an API token ask for an OTP on every API call?
33. Does changing your password invalidate all leaked tokens or SSH keys?
34. Why should you never embed an API token in a Git remote URL?
35. Is a denied Git push always related to 2SV?
36. What is the difference between an Account Security policy and branch restrictions?
37. Why should PRs from forks never receive production secrets?
38. When a CI token leaks in logs, what is the first action to take?
39. What measures must be combined with 2SV to defend against phishing?
40. What backup methods should a privileged admin account maintain?

**Passing criteria:** Learners accurately identify the Atlassian account 2SV setup flow, register strong methods and recovery keys per guidance, distinguish passkeys/SSO/managed policies, explain why Git and CI must use SSH/API tokens, and draft plans to handle lost devices or token leaks without indiscriminately disabling protections.

## 32. Security Best-Practice Checklists

### Account Owners

- [ ] Use a unique, strong password managed in a password manager.
- [ ] Enable 2SV or a strong sign-in method aligned with account policy.
- [ ] Prioritize a hardware security key when available.
- [ ] Maintain a backup 2SV method; do not keep all methods in the same bag.
- [ ] Store the emergency recovery key securely and never share it.
- [ ] Protect recovery email with MFA.
- [ ] Keep devices, browsers, and authenticator apps updated.
- [ ] Never enter OTPs or recovery keys via links received in unexpected messages.
- [ ] Periodically review active sessions, tokens, SSH keys, and connected apps.
- [ ] Know the procedure for a lost phone or security key.

### Git and CI Maintainers

- [ ] All HTTPS Git integrations have migrated off legacy app passwords.
- [ ] Git clients use supported SSH or API tokens/GCM.
- [ ] Token scopes are minimal, with clear expiry and ownership.
- [ ] SSH private keys are encrypted/protected by passphrases where appropriate.
- [ ] No secrets in remote URLs, Git history, tracked `.env` files, or logs.
- [ ] CI service identities are separated from human admin accounts where supported.
- [ ] CI credentials are rotated/revoked following incidents.
- [ ] PRs from forks have no access to production credentials.
- [ ] `bitbucket-pipelines.yml` and Jenkinsfiles undergo review.
- [ ] Merge checks, branch restrictions, and deployment permissions remain enforced.

### Organization/Workspace Admins

- [ ] Know which accounts are managed and which policies apply.
- [ ] Enforce 2SV for managed users per requirements and entitlements.
- [ ] With SAML SSO, govern MFA at the IdP.
- [ ] Pilot policy changes and maintain a helpdesk recovery process.
- [ ] Never collect user OTPs or recovery keys.
- [ ] Audit managed accounts that have not enabled 2SV.
- [ ] Protect org admins with phishing-resistant methods where available.
- [ ] Review passkey policies and session reset behavior.
- [ ] Offboarding revokes repo roles, SSH keys, API tokens, and sessions appropriately.
- [ ] Maintain incident runbooks for phishing, lost devices, and token leaks.

## 33. Official References

The following resources cover **Atlassian Account and Bitbucket Cloud**; older Bitbucket 2SV pages may contain outdated authentication instructions and should be read alongside current API token documentation.

- [Manage two-step verification for your Atlassian account — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/manage-two-step-verification-for-your-atlassian-account/)
- [Login issues related to two-step verification — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/login-issues-related-to-two-step-verification/)
- [Access your Atlassian account with a passkey — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/access-your-atlassian-account-with-a-passkey/)
- [Manage API tokens for your Atlassian account — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Enforce two-step verification for managed accounts — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/enforce-two-step-verification/)
- [Understand authentication policies — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/understand-authentication-policies/)
- [Authentication policy settings for your organizations — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/authentication-policy-settings-for-your-organizations/)
- [Manage passkey authentication for managed users — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/manage-passkey-authentication/)
- [Bitbucket Cloud — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Bitbucket Cloud — Using API tokens for Git and APIs](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Bitbucket Cloud — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Bitbucket Cloud — Set up SSH keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/)
- [Bitbucket Cloud — Enable two-step verification (legacy details; verify against newer account docs)](https://support.atlassian.com/bitbucket-cloud/docs/enable-two-step-verification/)
- [Bitbucket Cloud — Revoke an app password (deprecation dates)](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Bitbucket Cloud — REST Basic auth 401 troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/)
- [Bitbucket Cloud — Authentication error in Git HTTPS](https://support.atlassian.com/bitbucket-cloud/kb/authentication-error-remote-invalid-username-or-password/)
- [Bitbucket Cloud — Repository permissions](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Bitbucket Cloud — Branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Bitbucket Cloud — Manage merge checks](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Bitbucket Cloud — Variables and secrets in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)

**Remember:** Protecting Bitbucket Cloud starts with the **Atlassian account**: enable **2SV with a security key or authenticator**, store your emergency recovery key safely, understand passkeys/SSO, and plan for lost devices. Because **Git SSH, HTTPS API tokens, and CI credentials do not prompt for an OTP on every operation**, they must be secured and revoked separately. Never use app passwords disabled in 2026. A secure account still requires least-privilege repository permissions, branch restrictions, PR review, merge checks, secrets hygiene, and incident detection/response capabilities.
