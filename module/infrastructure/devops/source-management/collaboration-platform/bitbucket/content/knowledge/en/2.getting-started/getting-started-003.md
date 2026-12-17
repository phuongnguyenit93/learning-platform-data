# Joining a Workspace and Verifying Initial Access Permissions

## 1. Lesson Objectives

Bitbucket is a Git-based collaboration platform. Teams work inside a **workspace**, manage source code in **repositories**, organize access permissions, and coordinate via branches, pull requests (PRs), and code reviews. Topics such as merge checks, Bitbucket Pipelines, webhooks, runners, and security become practical once each member is in the right workspace and granted the right permissions.

In this **Getting Started** lesson, you will perform foundational tasks on **Bitbucket Cloud**:

- Identify your workspace, project, repository, and Atlassian account.
- Accept a workspace invitation for the right organization and with the right account.
- Verify repository access permissions following the principle of least privilege.
- Confirm you can view source code, test Git connectivity in read-only mode, and distinguish permission errors from authentication errors.
- Know what information to send to an administrator when permissions are missing.

> **Scope:** This guide applies to Bitbucket Cloud at `https://bitbucket.org`. UI, item labels, and policies may vary by organization or version. Self-managed Bitbucket Data Center follows different procedures; consult internal documentation if your team uses Data Center.

## 2. Understanding the Scope of Access Permissions

A typical Bitbucket Cloud structure:

```text
Atlassian account (personal login account)
└── Workspace: nhom-san-pham
    ├── User groups: Developers, Reviewers, Administrators...
    ├── Project: BACKEND
    │   ├── Repository: api-service
    │   └── Repository: auth-service
    └── Project: FRONTEND
        └── Repository: web-client
```

| Component | Meaning | What to Check |
| --- | --- | --- |
| **Atlassian account** | Identity used to log in to Bitbucket Cloud. | Does the email/account match the invited account? |
| **Workspace** | Collaboration space containing members, projects, repositories, and shared settings. | Do the name and `workspace ID` match the invited team? |
| **Project** | Group of related repositories; can have project-level permissions. | Can you see the project you need to work on? |
| **Repository** | Git store containing source code, commit history, branches, and PRs. | What permission level do you need on the specific repository? |
| **User group** | Role-based group of users granted permissions for easier administration. | Have you been added to the right group, and does that group have permissions on existing repos? |

Illustrative URLs:

- Workspace: `https://bitbucket.org/nhom-san-pham/`
- Repository: `https://bitbucket.org/nhom-san-pham/api-service`
- SSH clone URL: `git@bitbucket.org:nhom-san-pham/api-service.git`

**Joining a workspace does not automatically grant access to every repository.** Administrators may add members to a default group, yet group permissions on each repository or project determine read/write capability. **Public** repositories can also be read even without granted permissions; therefore, use an assigned **private** repository to verify actual permissions.

## 3. Preparing Before Accepting an Invitation

Before starting, you need:

1. **The right identity:** The work email used to receive the invitation, the corresponding Atlassian account, and the login method allowed by the organization (password/SSO).
2. **The right target:** Workspace name, workspace ID, project name, repository to use, and expected role (for example, `Read` for observers; `Write` for developers).
3. **Support contacts:** The person who sent the invitation, workspace administrator, or repository owner to verify if permissions are insufficient.
4. **Appropriate setup:** A browser to check UI permissions; if working with Git, prepare Git and SSH or HTTPS authentication per team policy.

Only open invitations from trusted organizations. Verify the sender, workspace name, and target domain; when in doubt, confirm through a known work channel before clicking links. Do not forward verification codes, personal login links, or API tokens to others.

## 4. Joining a Workspace

### Step 1 — Receive and Verify the Invitation

Administrators typically invite members via email from the workspace's member management area, or grant permissions at the project/repository level. Check that the invited email address and workspace name match the details provided by your team.

If you have not received an invitation, check your spam folder and verify with the administrator that they used the right email. Do not create a similarly named workspace yourself as a substitute.

### Step 2 — Log In with the Invited Account

Open the invitation following the Atlassian workflow, log in or create an Atlassian account when prompted, and complete email verification, SSO, or two-step verification per organizational policy. If your browser is currently logged in to a different personal account, switch to your work account before accepting the invitation.

Once the invitation is accepted, check whether the workspace appears in your account's workspace list. Sometimes you must refresh the page or log back in after your account/SSO session is updated.

### Step 3 — Select the Right Workspace

From your account avatar, choose the workspace from the recent list or open **All workspaces** to see workspaces you belong to. Open the right workspace and cross-check the **workspace ID** in the URL against the details provided to you.

For example, suppose you were invited to `nhom-san-pham` but are currently viewing `demo-ca-nhan`: not seeing the `api-service` repository inside `demo-ca-nhan` does not prove you lack permissions. Switch to the right workspace before investigating.

### Step 4 — Locate the Assigned Project and Repository

Go to **Projects** or **Repositories**, find the project and repository name, and open the **Source** page to confirm you can read the contents. For a newly created, empty repository, the UI may only display Git initialization instructions; this is not necessarily a permission error.

If you are already in the right workspace but cannot find the **private** repo, note down the workspace ID and repo slug so an administrator can check permissions. Regular members may not see group administration screens or **Repository settings**; that alone does not prove they lack read access to the source code.

## 5. Distinguishing Workspace Permissions from Repository Permissions

In Bitbucket Cloud, permissions can be granted directly to an account or through groups at the repository, project, or workspace level. The following management screens are typically reserved for users with administrative privileges:

- **Workspace settings → User groups:** Manage member groups, workspace permissions, and default repository permissions.
- **Project settings → Project permissions:** Manage member/group permissions on a project.
- **Repository settings → User and group access** (or equivalent permissions section): View and adjust direct or group-based permissions at the repository level.
- **User directory / View access:** Helps administrators inspect identities, groups, and direct permissions; permissions inherited from groups may need to be checked separately on the group/repository page.

These paths may vary depending on the Atlassian Administration UI and workspace configuration. When you cannot see admin sections, ask an admin to verify rather than guessing.

### Common Repository Permission Levels

| Permission | Main Capabilities | Limitations to Remember |
| --- | --- | --- |
| **None / Not granted** | No access to the corresponding private repository. | You can still be at this level even after being invited to the workspace. |
| **Read** | View and clone source code, read history. | Cannot push changes directly to the repo. |
| **Write** | Allowed to contribute/push to the repo per policy. | Branch restrictions may block pushes to `main`; Write permission does not automatically allow merging every PR. |
| **Admin** | Manage repository settings and repo access permissions. | Sensitive permission; grant only when the work truly requires it. |

**Workspace admin** is an administrative role scoped to the workspace, distinct from regular code contribution permissions. Some teams may allow members to create repositories without allowing them to modify workspace settings. Do not infer permissions from group names like `Developers` or `Administrators`; verify the actual permissions assigned to the specific repo.

Example: Minh is a member of the `Developers` group. The group has `Read` permission on `auth-service` and `Write` permission on `api-service`. Minh can clone both repos, but can only push to permitted branches on `api-service`. A merge check requiring reviews can still prevent Minh from merging a PR alone despite having Write access.

## 6. Checking Permissions in the UI First, Git Second

Check in order from least impact to higher impact. Do not create branches, commits, PRs, or configuration changes just to test permissions without team agreement.

### 6.1. Checking Access via Browser

1. Confirm you are logged in with the right Atlassian account.
2. Select the exact workspace and verify the workspace ID.
3. Open the assigned **private repository** using the official URL.
4. Check whether you can view **Source**, **Commits**, **Branches**, or related repository sections.
5. Note the expected permission level from your lead (`Read`, `Write`, or `Admin`). If you cannot view settings, ask an admin to confirm permissions assigned via group/project/repository.

Being able to read source code in the browser confirms **view access** at the time of checking, but does not prove Git push access. For public repos, viewing/cloning does not even prove workspace membership.

### 6.2. Testing Git Authentication in Read-Only Mode

Git has two common ways to connect to Bitbucket Cloud:

- **SSH:** Uses a public SSH key attached to the right Bitbucket account, with the private key kept on your personal device.
- **HTTPS:** Uses the login mechanism specified by your team, such as Git Credential Manager or a properly scoped API token. **Do not use your Atlassian account password as a Git password**, and do not embed tokens in URLs or save them in shared commands.

Bitbucket Cloud replaced **app passwords** with **API tokens**; existing app passwords were disabled as of **2026-06-09**. Use the currently supported method according to your organization's guidance.

With SSH, after configuring your public key, you can test account recognition:

```bash
ssh -T git@bitbucket.org
```

The SSH connection/authentication message can indicate that the key works, but **does not confirm you have read or write access to a specific repository**. The SSH test command may terminate differently from what you expect because Bitbucket does not provide an interactive shell.

Next, use the SSH clone URL taken directly from the repository page. For example, for the private repository `api-service`:

```bash
# Read-only command; creates no commits, branches, or remote changes.
git ls-remote git@bitbucket.org:nhom-san-pham/api-service.git HEAD
```

If a `HEAD` reference is returned and the command succeeds, Git authentication and reading references from that repo are working. An empty repository may not have `HEAD` yet and therefore return no reference lines; you must also check the exit code and repo status in the UI. When the command fails, read the error message carefully: causes may include a wrong URL, missing SSH key, wrong account, or missing repo permissions.

If your team uses HTTPS, take **Clone → HTTPS** from the repository page and use the approved credential manager. Do not ask teammates to send you their tokens/passwords to test on your machine.

### 6.3. Confirming Write Access Without Modifying the Repository

For those assigned a developer role, ask an administrator or repository maintainer to confirm **Write** permissions (directly or via group/project) and branch rules. Check the team's **branch restrictions** and PR rules.

When an exercise is approved, create a feature branch following team conventions and contribute via a PR. Do not test-push to `main`, change permissions, or create pipelines/webhooks solely to test initial permissions. Push permission and **merge** permission are two separate checks: merge checks may require review approvals or passing builds before merging.

## 7. Handling Missing Permissions

| Symptom | Possibilities to Check | Safe Remediation |
| --- | --- | --- |
| Workspace missing after accepting invitation | Logged into wrong Atlassian account; invitation not yet accepted; SSO flow incomplete. | Verify the invited email, complete login/SSO, and ask an admin to check invitation status. |
| Workspace visible, but private repo missing | Missing project/repo permissions; default group not granted access to older repos; wrong repo slug. | Verify the repo URL with the repo owner; ask an admin to check group, project permissions, and repository access. |
| Can view Source, but `git ls-remote` returns `Permission denied (publickey)` | SSH key not added, key agent has not loaded the key, or SSH is using another identity. | Check personal SSH config and confirm the key is attached to the right Bitbucket account; never send private keys to others. |
| `Repository not found` or 403 error on private repo | Wrong path; repo renamed; Git/web account lacks corresponding permissions. | Cross-check workspace ID/repo slug and ask an admin to confirm access; do not treat a single error message as sole proof. |
| Can clone, but push is rejected | Read-only access, branch rules, repo policy, or insufficient authentication scope. | Check Write permissions and target branch; use an allowed feature branch instead of pushing to a protected branch. |
| Have Write access, but cannot merge PR | Merge checks, reviewer requirements, build/Pipelines status, or branch restrictions. | Check PR status and merge conditions; complete reviews and CI checks per team workflow. |
| Cannot see Pipelines, runners, webhooks, or repo settings | Role lacks configuration permissions or feature is not enabled. | Ask owner/admin about the required role; do not request Admin access just to view source code. |

Some organizational policies (two-step verification, SSO, invitation domain restrictions, service plan status) can also affect access. If permissions appear correct yet actions remain blocked, report to your administrator with the error after stripping all secrets.

### Clear Permission Request Template

```text
Hi team,
I have logged in to Bitbucket with my work account and can see the workspace:
- Workspace ID: nhom-san-pham
- Project: BACKEND
- Private repository: api-service
- Access needed for work: Write on feature/* branches (per team policy)
- Current status: Can view Source, but cannot push feature branches.
- Evidence: Redacted error message, timestamp, and command run.
Could you please check group/project/repository permissions and branch restrictions for me?
```

Do not send passwords, 2FA codes, private SSH keys, or API tokens in support requests. If attaching logs, redact personal emails when unnecessary, URLs containing credentials, tokens, and sensitive internal details.

## 8. Hands-On Scenario

**Context:** Team `nhom-san-pham` manages `api-service` and `auth-service`. Lan recently joined the backend team and needs to read both repos and contribute to `feature/*` branches on `api-service`. The administrator invited Lan via work email.

**Approach:**

1. Lan verifies the invitation origin, logs in with the right Atlassian account, and joins the `nhom-san-pham` workspace.
2. Lan opens `api-service`, reads `Source`, and checks the Git URL from **Clone**.
3. Lan runs `git ls-remote` with the SSH URL of `api-service` to verify read-only Git access.
4. Lan checks `auth-service`: able to read source code, without assuming Write access.
5. Lan asks the administrator to confirm `Write` on `api-service` and rules for `feature/*` branches; if not yet granted, Lan sends a clear request stating the purpose.
6. Only after confirming permissions and team workflow does Lan create a feature branch, open a PR, and join code reviews. All merges must satisfy the corresponding merge checks and Pipelines results.

**Expected outcome:** Lan has evidence of being in the right workspace, identified the target repositories, distinguished read/write permissions, knows the right Git authentication method, and caused no out-of-scope changes.

### Self-Check

1. You see the workspace in your list, yet the private repo remains hidden. Why is a workspace invitation alone insufficient to conclude you have repo permissions?
2. Why does successfully cloning a public repository not prove workspace membership?
3. What is the difference between browser login with an Atlassian account and Git authentication over SSH/HTTPS?
4. If you have Write access but cannot push to `main` or merge a PR, what should you check first?
5. What details should you provide so an administrator can grant the right permissions without exposing secrets?

## 9. Completion Checklist

- [ ] I know my assigned workspace ID, project, and private repository.
- [ ] I have accepted the invitation and logged in with the right organizational Atlassian account.
- [ ] I have verified the workspace in my list and the official URL.
- [ ] I have verified I can view the assigned private repository.
- [ ] If using Git, I have verified read-only connectivity using the official clone URL.
- [ ] I have confirmed my actual Read/Write/Admin permissions and branch/PR restrictions with my lead.
- [ ] I have enabled/complied with two-step verification, SSO, and credential storage per team policy.
- [ ] If permissions are missing, I know how to notify the right person with the right repository, permission type, and redacted error details.

Once the items applicable to your role are complete, you can proceed to learning Git workflows, branches, pull requests, and code reviews in Bitbucket. Properly configured initial permissions also lay the foundation for consistently applying merge checks, Pipelines, webhooks, runners, and security policies.

## Official References

- [Join or create a workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/)
- [Grant access to a workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/)
- [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Configure SSH and two-step verification — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens)
- [Revoke an App password (end-of-support timeline) — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
