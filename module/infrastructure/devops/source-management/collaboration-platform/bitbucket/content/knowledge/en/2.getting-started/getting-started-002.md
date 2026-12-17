# Logging In to Bitbucket Cloud and Setting Up Your Personal Profile

## 1. Lesson Objectives

Bitbucket Cloud is Atlassian's collaborative software development platform where teams host Git repositories, manage access permissions, create branches, open pull requests, review source code, and connect CI/CD workflows. Before joining a workspace or contributing to a repository, each member needs to log in with the right account, establish a recognizable identity, and secure their account.

After this lesson, you will be able to:

- Access **Bitbucket Cloud** using an **Atlassian** account, recognize common login methods, and complete verification steps.
- Distinguish between **Atlassian profile**, **Personal Bitbucket settings**, **workspace**, and **Git commit author identity**.
- Update your name, avatar, profile details, and visibility settings appropriately for a team environment.
- Set up two-step verification (2SV), manage recovery keys, and troubleshoot common login issues.
- Self-verify that you are using the right account and accessing the authorized workspace.

> **Scope:** This guide is for **Bitbucket Cloud** at `https://bitbucket.org`. Bitbucket Data Center has different administration screens and login mechanisms. Button labels or menu locations in Cloud may change depending on the UI version and organizational policies.

## 2. Understanding Identity Layers Before Logging In

| Component | Role | Example or Note |
| --- | --- | --- |
| **Atlassian account** | Account used for browser authentication when accessing Bitbucket Cloud and other Atlassian apps. | Typically tied to a work email; can log in with password, identity provider, or SSO. |
| **Atlassian profile** | Name, avatar, personal information, and visibility level. | Name/photo may appear next to pull request comments. |
| **Bitbucket personal settings** | Bitbucket-specific preferences such as username, language, and usage preferences. | Not the workspace administration page. |
| **Workspace** | Collaboration space containing projects/repositories and members; access is decided by the organization or administrators. | One account can belong to multiple workspaces. |
| **Git commit identity** | Name and email that Git writes into commit metadata on your local machine. | Configured in Git; does not automatically update when changing your Atlassian display name. |

Brief workflow diagram:

```text
Browser → bitbucket.org → authenticate with Atlassian account
                                │
                      (SSO/2SV if required)
                                ↓
                     Logged-in Bitbucket Cloud
                                ├── Atlassian profile & security
                                ├── Personal Bitbucket settings
                                └── Accessible workspaces
```

**Important note:** A successful login does not grant access to every repository. Read, write, or admin permissions are granted separately per workspace/project/repository.

## 3. Preparing Your Account

You need a supported browser, an Internet connection, an active email address, and access to your authentication method (password, linked login account, or company SSO system).

### Scenario A: Already Have an Atlassian Account

If you already use Jira Cloud, Confluence Cloud, or Bitbucket Cloud with the same Atlassian account, you can use that account. For organizations using SSO, log in with your **authorized company email**, then follow the redirect screen to your organization's identity provider.

### Scenario B: Do Not Have an Account Yet

1. Visit [Atlassian account](https://id.atlassian.com/) or start from [Bitbucket Cloud](https://bitbucket.org/).
2. Select the option to create an account/sign up following the on-screen instructions.
3. Enter the email you will use in the team. For enterprise work, confirm with your administrator beforehand which email to use.
4. Open the verification email from Atlassian and follow the link or confirmation code sent to your inbox.
5. Return to the login page once the account is activated.

**Organization-managed accounts:** Administrators may provision accounts and enforce SSO. You might not be allowed to change your email, password, or certain profile fields yourself. In that case, follow your organization's guidelines and contact your administrator rather than creating a duplicate account with a different email.

## 4. Logging In to Bitbucket Cloud in a Browser

1. Open `https://bitbucket.org` in your browser; select **Log in** if not already redirected to the login screen.
2. Enter your Atlassian account email and select **Continue** (if prompted by the UI).
3. Complete an available login method:
   - **Email and password:** enter your Atlassian password; an additional email identity verification step may appear.
   - **Linked account:** choose a supported provider such as Google or Microsoft if already linked and allowed by your organization.
   - **SSO:** follow your organization-managed login page; some other login options may be restricted.
4. If prompted for **two-step verification (2SV)**, enter the code from your authenticator app, use a security key, or use an allowed method.
5. After entering Bitbucket, check your avatar or account menu to confirm you are logged in with the **right email/account**.

You can also start from `https://id.atlassian.com/login`; once authenticated, return to Bitbucket Cloud. On shared machines, do not save login sessions or select account-remembering features unnecessarily.

### Checking Workspaces After Logging In

Select your **avatar** in the top navigation bar to view recent workspaces, or select **All workspaces** to open the list of workspaces your current account belongs to. Choose the workspace assigned by your team, then locate the corresponding project/repository.

If you do not see the expected workspace, check your login email first. Then contact your administrator to check the invitation and membership permissions. **Not seeing a private repository** is usually an access permission issue, not necessarily a password or profile issue.

## 5. Updating Your Atlassian Profile

Profile details help colleagues recognize who is commenting, reviewing pull requests, or discussing code changes.

### 5.1. Opening the Profile Management Page

From Bitbucket Cloud, open the **Settings (gear)** icon and select **Personal Bitbucket settings**. In the account settings section, open the link to **Atlassian account**. The direct link is:

**[Atlassian — Profile and visibility](https://id.atlassian.com/manage-profile/profile-and-visibility)**

This page is where you manage personal information and the visibility level of each field. If a field is locked, your organization may be managing that field.

### 5.2. Setting Up Identifying Information

| Field | Recommended Practice |
| --- | --- |
| **Full name** | Use your real name or the naming format agreed upon by the team so colleagues can easily identify you. |
| **Public name** | Choose a name suitable for public display; this field has no completely hidden mode. |
| **Profile photo / Avatar** | Choose a work-appropriate photo or recognizable icon; avoid exposing confidential information in the image. |
| **Job title / Organization / Location** | Provide only information necessary for collaboration; check visibility before saving. |

Practice steps:

1. Open **Profile and visibility**.
2. Select the name field to edit, enter your desired name, and save following the on-screen instructions.
3. Click the current avatar to upload/select another image, if allowed; inspect how the photo appears in the preview.
4. Check each **visibility** option (who can see it), especially for your avatar and email.
5. Return to Bitbucket and open your profile menu or a comment you created (if any) to confirm the name and photo updated. Changes may take a brief moment to appear consistently across Atlassian products.

### 5.3. Choosing Visibility Deliberately

Common options may include **Anyone** (anyone who can view your content), **Only you**, and, for managed accounts, **your organization's name**. Not all fields support every option. For instance, **Public name** is always displayed publicly; on accounts not managed by an organization, some fields like Full name also cannot be arbitrarily hidden.

Example: An employee reviewing a public repository may want colleagues to see their professional name, while keeping their personal email address visible only to themselves if that option is supported. When discussing publicly, understand that profile visibility **does not alter the public visibility of comment content**.

## 6. Configuring Personal Bitbucket Preferences

Under **Settings → Personal Bitbucket settings**, locate the Bitbucket-specific settings group. Section names may vary, but typically include:

| Setting | Purpose | Guidance |
| --- | --- | --- |
| **Username** | Unique identifier of your Bitbucket account, distinct from display name and workspace ID. | Note the current value; change only when truly necessary and after checking its impact on profile URLs and related authentication/tools. |
| **Language** | Bitbucket interface language. | Choose a suitable language; some parts of the UI may not be fully translated. |
| **Website** | Personal site URL if you wish to share it publicly. | Add only trusted addresses containing no internal information. |
| **Preferences** | Options such as keyboard shortcuts or non-urgent UI notifications. | Toggle as needed, then select **Update** to save. |

**Distinguishing Username from Display Name:** Changing **Full name** or **Public name** does not change your **Bitbucket username**. Nor does it change the **workspace ID** or the URLs of your team's repositories. Do not rename your username just to make your name look nicer in a pull request.

### Git Identity Is a Separate Layer

When working with Git on your computer, Git stores the author's name and email in each commit based on your machine or repository configuration. Changing your Atlassian avatar or name **does not retroactively modify** metadata in existing commits and **does not automatically configure** the commit author on your machine.

Example commands to check Git on your workstation:

```bash
git config --global user.name
git config --global user.email
```

If you need to configure this for new commits, use the name and email address per team policy; this email should be associated with your Bitbucket account or a supported alias so the system can link the author accurately:

```bash
git config --global user.name "Nguyen Van An"
git config --global user.email "an@example.com"
```

These commands are **examples** for the Git CLI, not mandatory steps to log in to the Bitbucket website. Do not guess and use your Git username or Atlassian account password as a substitute for Git authentication via SSH/HTTPS.

## 7. Securing Your Account Before Collaborating

A Bitbucket account can read private source code, participate in reviews, and hold permissions to modify repositories. Therefore, complete baseline security steps as soon as you start using the account.

### 7.1. Enabling Two-Step Verification (2SV)

1. Open [Atlassian — Security](https://id.atlassian.com/manage-profile/security).
2. Select **Manage two-step verification**.
3. Confirm your password/account if prompted and begin setup.
4. Choose an allowed method, preferring a **security key** or **authenticator app** whenever possible. Follow the on-screen steps to finish.
5. **Store emergency recovery keys** in a safe place separate from your primary authentication device. Recovery keys are typically single-use; after using one, save new keys.
6. If supported, add a backup authentication method to avoid losing access if you switch or lose your phone.

Organizational policy may enforce 2SV/SSO or restrict which methods you can use. Do not disable 2SV to troubleshoot login difficulties when the account is under an enforced policy; ask your administrator for assistance.

### 7.2. Security Habits to Maintain

- Use a strong, unique password and never share passwords, verification codes, or recovery keys.
- Enter credentials only on pages with valid Atlassian/SSO provider domains; stay alert for spoofed links in repository invitation emails.
- Do not take screenshots of or put 2SV codes, recovery keys, tokens, or login sessions into team documentation.
- Verify you are using your authorized personal account; avoid sharing accounts for reviews or change approvals.
- When using a public machine, **log out** of your account, close the browser session, and do not save credentials.

> **Web login differs from Git authentication:** Bitbucket Cloud uses your Atlassian account for browser login. When running `git clone`, `git pull`, or `git push` locally, Git authentication (such as an SSH key or token-based HTTPS mechanism depending on current configuration) is configured separately. Do not mechanically enter your web account password into every Git authentication prompt.

## 8. Troubleshooting Common Issues

| Symptom | Checks and Remediation |
| --- | --- |
| Cannot log in despite knowing password | Verify the exact email; confirm whether SSO or a linked login provider is required. Use **Can't log in?** to start recovery if appropriate. |
| Did not receive verification email or one-time code | Check Spam/Junk, the email address entered, and company mail filters; request a resend from the official login flow. |
| SSO page reports no permission | Use the right organizational account and contact your identity administrator; do not create another account to bypass policy. |
| Authenticator app code rejected | Verify the right account entry in the app, sync device time, enter a non-expired code; use a recovery key if the authentication method is lost. |
| Logged in, but team workspace/repository is missing | Check the email and account in use, the **All workspaces** list, member invitations, and repository access permissions. |
| Profile edited, but Bitbucket still shows old info | Confirm changes were saved, check again after a few minutes, reload the page, and verify you are viewing the right account. |
| Login loop or page fails to load completely | Try a supported browser and check cookie/blocker settings per Atlassian guidance; if it persists, send non-sensitive error details to support. |

When requesting support, share only **the timestamp of the error, browser, page URL (containing no tokens), error message, and account email through an appropriate internal channel**. Never send passwords or recovery codes.

## 9. Hands-On Exercise: Preparing an Account to Join a Team

**Scenario:** An has been invited to join the company's application development workspace. Before taking on pull request review tasks, An needs to ensure everyone can recognize them and the account has secure authentication.

**Tasks:**

1. Log in to `https://bitbucket.org` using the Atlassian account designated by the company.
2. Open **Profile and visibility**; review Full name, Public name, avatar, and visibility settings.
3. Open **Personal Bitbucket settings**; note your username and select your preferred language. Do not change your username unless instructed by the exercise.
4. Go to **Security**; confirm 2SV is enabled per policy and recovery keys are stored safely. Do not include keys/codes in your submission.
5. Open the **All workspaces** list; confirm the team workspace appears in the list. If not, briefly describe the steps needed to contact an administrator.
6. Record your check results using the template below, **with no secrets included**:

```text
Logged in to Bitbucket Cloud: Yes/No
Correct team-authorized account: Yes/No
Appropriate display name and avatar: Yes/No
Checked profile visibility settings: Yes/No
Confirmed 2SV status: Yes/No
Target workspace visible: Yes/No
Blockers or items needing admin support: ...
```

**Completion criteria:** Able to log in reliably, identify the right personal account, locate both Atlassian and Bitbucket settings groups, recognize the authorized workspace, and understand how to keep credentials secure.

## 10. Key Takeaways

- **Atlassian account** is used to log in to Bitbucket Cloud in a browser; **Atlassian profile** determines much of the information collaborators see.
- **Personal Bitbucket settings** are for Bitbucket-specific preferences; they differ from **Workspace settings**, which depend on administrative permissions.
- **Display name**, **Bitbucket username**, **workspace ID**, and **Git commit author** are distinct concepts.
- Protect your account with **2SV**, keep recovery keys safe, and coordinate workspace permissions with designated administrators.

## Official References

- [Atlassian — Log in to your Atlassian account](https://support.atlassian.com/atlassian-account/docs/log-in-to-your-atlassian-account/)
- [Atlassian — Create an Atlassian account](https://support.atlassian.com/atlassian-account/docs/create-an-atlassian-account/)
- [Bitbucket Cloud — Access your personal settings](https://support.atlassian.com/bitbucket-cloud/docs/access-your-personal-settings/)
- [Atlassian — Update your profile and visibility settings](https://support.atlassian.com/atlassian-account/docs/update-your-profile-and-visibility-settings/)
- [Atlassian — Manage two-step verification](https://support.atlassian.com/atlassian-account/docs/manage-two-step-verification-for-your-atlassian-account/)
- [Bitbucket Cloud — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/)
- [Bitbucket Cloud — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/)
