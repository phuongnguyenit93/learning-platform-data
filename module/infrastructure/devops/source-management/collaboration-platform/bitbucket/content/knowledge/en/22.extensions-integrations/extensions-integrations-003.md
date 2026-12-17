# Using Sourcetree with a Bitbucket Repository

## 1. Lesson Objectives

**Sourcetree** is a graphical user interface application for working with Git on a personal computer. **Bitbucket Cloud** is where remote repositories are hosted and where access permissions, branches, pull requests (PRs), code reviews, merge checks, and CI/CD integrations are managed. When combining both tools, developers can perform commits, branching, fetches, pulls, pushes, merges, stashes, and history inspection through a visual interface while the team governs collaboration and change control on Bitbucket.

This lesson belongs to the **Extensions and Integrations** chapter of the `COLLABORATION_BITBUCKET` module. After this lesson, learners can:

- Explain the roles of Sourcetree, a local Git repository, a Bitbucket remote repository, and the `origin` remote.
- Install Sourcetree, add a Bitbucket Cloud account, and choose between HTTPS/API token or SSH authentication.
- Clone a Bitbucket repository into a local folder and inspect the remote configuration.
- Create/check out branches, inspect the commit graph, stage changes, write commit messages, and push branches to Bitbucket.
- Distinguish **Fetch**, **Pull**, and **Push**, and understand the effect of each operation.
- Use Sourcetree to view diffs, resolve merge conflicts, temporarily stash changes, and view tags and commit history.
- Combine Sourcetree with the Bitbucket Cloud web interface to create PRs, review code, check build statuses, and merge per team policy.
- Use Git LFS when a repository contains large files and understand its key limitations.
- Troubleshoot authentication errors, SSH keys, remote URLs, non-fast-forward errors, branch restrictions, conflicts, and LFS issues.
- Protect tokens/SSH private keys and avoid confusing local Git actions with permissions granted on Bitbucket.

> **Scope:** Sourcetree on Windows/macOS working with **Bitbucket Cloud Git repositories**. Menu labels may vary slightly by version and operating system. The API token instructions below follow current Atlassian documentation; the minimum versions noted by Atlassian for full API token support are **Sourcetree 3.4.24 on Windows** and **4.2.14 on macOS**. Never commit or send private keys/tokens into repositories, PRs, or chat.

## 2. Understanding the Working Architecture: Sourcetree Does Not Replace Bitbucket

Sourcetree is a desktop **Git client**. It is not the central repository host, does not automatically grant permissions to teammates, and does not replace PR/merge check workflows on Bitbucket.

```text
Developer machine                           Bitbucket Cloud
----------------                            ----------------
Sourcetree                                   Workspace
  |                                            |
  +-- Local Git repository                     +-- Repository
  |     |                                      |     |
  |     +-- working tree                       |     +-- Branches
  |     +-- staging area                       |     +-- Commits
  |     +-- local commits                      |     +-- Tags
  |     +-- local branches                     |     +-- Pull requests
  |     +-- remote-tracking refs               |     +-- Pipelines/build status
  |                                            |
  +-- Fetch / Pull --------------------------->|
  |<-------------------------------------------+
  |
  +-- Commit / Push -------------------------->|
  |                                            |
  +-- Open Bitbucket in browser --------------> PR / Review / Merge
```

Key concepts:

| Component | Where does it live? | Role |
| --- | --- | --- |
| **Working tree** | Developer machine | Files currently being edited in the project folder |
| **Staging area / index** | Local Git | Changes selected to be included in the next commit |
| **Local commit** | Local Git repository | Snapshot of changes already committed |
| **Local branch** | Local Git | Pointer to a commit in the current clone |
| **Remote repository** | Bitbucket Cloud | Central place where the team shares code and history |
| **Remote-tracking branch** | Local Git, e.g., `origin/main` | Local reference to the branch state as of the last fetch |
| **Pull request** | Bitbucket Cloud | Where changes are proposed, reviewed, and merged |
| **Pipelines** | Bitbucket Cloud | Runs builds/tests per CI triggers and configuration |

**Sourcetree does not sync all changes instantaneously.** You must fetch/pull to retrieve updates from Bitbucket, commit to record changes locally, and push to send commits to the remote. Creating a commit on your machine does not mean teammates can see it yet.

## 3. Installing and Preparing Sourcetree

### 3.1. Installing from the Official Source

1. Visit Atlassian's [Sourcetree](https://www.sourcetreeapp.com/) page.
2. Download the installer matching Windows or macOS.
3. Install following the OS prompts and check for updates.
4. Ensure Git is installed/configured according to Sourcetree's options.
5. Open Sourcetree and confirm the version under **Help/About Sourcetree** (Windows) or **Sourcetree → About Sourcetree** (macOS).

For **Bitbucket Cloud API tokens**, Atlassian specifies a minimum of:
- **Windows:** Sourcetree 3.4.24.
- **macOS:** Sourcetree 4.2.14.

Older builds may hit authentication errors with API tokens; update to a supported version before troubleshooting token errors.

### 3.2. Configuring Commit Name and Email

Git records commit authors/committers using a name and email. Sourcetree uses the machine's or repository's Git config. Configure it to match your work identity:

```bash
# Configure for all repositories of the current user:
git config --global user.name "Nguyen Van A"
git config --global user.email "nguyen.a@example.com"

# Verify:
git config --global --get user.name
git config --global --get user.email
```

If a repository requires a different identity, configure it specifically inside that repo directory using `git config user.name` and `git config user.email` (without `--global`). Do not use fake emails or a colleague's email. Commit emails must comply with your organization's security/email visibility policies.

### 3.3. Clone Directory and Team Conventions

Create an easy-to-manage directory structure, for example:

```text
D:\work\bitbucket\
  api-service\
  web-portal\
  platform-infra\
```

Avoid cloning into cloud-synced folders or network drives unsuitable for Git where file locking, permissions, or latency risks exist. Avoid naming multiple different clones with the same bookmark name, which makes it easy to act on the wrong repository.

## 4. Connecting a Bitbucket Cloud Account to Sourcetree

Two methods are commonly used:

| Method | Mechanism | When appropriate |
| --- | --- | --- |
| **HTTPS + API token** | Git over HTTPS; Sourcetree sends the API token per account config | Users wanting token authentication with manageable expiry/scopes |
| **SSH key** | Git uses a public/private key pair, authenticating over SSH | Developers managing SSH keys who prefer cloning/fetching/pushing over SSH |

Choose **one consistent method** for the active remote; if switching between HTTPS and SSH, verify both the remote URL and credentials in Sourcetree.

## 5. HTTPS with an API Token: Secure Account Setup

### 5.1. Creating a Token with Minimum Required Scopes

In Bitbucket Cloud, API tokens are created under **Atlassian Account → Security → Create and manage API tokens → Create API token with scopes**. For Sourcetree working with repositories, Atlassian documentation lists scopes such as:

- `read:user:bitbucket`: read required user info.
- `read:workspace:bitbucket`: view workspaces.
- `read:repository:bitbucket`: read repositories, clone/fetch.
- `write:repository:bitbucket`: push repository changes.
- `read:pullrequest:bitbucket` and `write:pullrequest:bitbucket`: optional if supported PR actions are needed.

**Grant scopes strictly for the job.** If Sourcetree only needs clone/fetch, do not grant write scopes "just in case." To push branches, write scope is needed. API token scopes also cannot exceed the account's repository permissions: a token with Write scope does not allow a user to push to a branch blocked by Bitbucket branch restrictions.

When creating a token:
1. Give it a meaningful name, e.g., `Sourcetree-workstation`.
2. Set an expiration date per organization policy.
3. Select the exact scopes.
4. Create the token and copy it into an approved secret manager.
5. Never commit the token or paste it into remote URLs, screenshots, or logs.

### 5.2. Adding the API Token to Sourcetree

**Windows:**
1. Open **Tools → Options**.
2. Select the **Authentication** tab.
3. Click **Add** or edit the Bitbucket account.
4. Host: **Bitbucket**.
5. Auth Type: **API Token**.
6. User Email: your Atlassian account email.
7. API Token: the newly created token.
8. Save configuration.

**macOS:**
1. Open **Sourcetree → Preferences**.
2. Select the **Accounts** tab.
3. Add/Edit the account.
4. Host: **Bitbucket**; Auth Type: **API Token**.
5. Enter your Atlassian email and token.
6. Save configuration.

After adding the account, test opening the repository list from the **Remote** tab or cloning an authorized repository. When an expiring token expires, generate a new token and update Sourcetree. Do not use legacy app passwords from outdated guides now that Atlassian directs third-party apps to API tokens.

### 5.3. Authentication Does Not Equal Repository Permission

If cloning a private repository fails:
- Verify the email and token are correct.
- Verify the token is unexpired and has `read:repository:bitbucket`.
- Check that the user has Read access on the right repository/workspace.
- Verify the URL matches the exact workspace slug and repository slug.
- Do not add broader scopes when the actual problem is that the user hasn't been invited to the repository.

If pushing is rejected, beyond token scopes check **repository Write access**, branch restrictions, branch permissions, and PR policies.

## 6. SSH Keys: Alternative Option for Git Operations

### 6.1. Public Key and Private Key

SSH uses a key pair:

- **Private key:** stays on the developer's machine, protected by a passphrase and an agent/keychain; never sent to Bitbucket.
- **Public key:** added in Bitbucket Account settings → SSH keys.
- On connection, Bitbucket verifies signatures against the registered public key; the private key never leaves your machine.

Never send private key files (`id_ed25519`, `.ppk`, or backups) to teammates. If a key is exposed, remove/revoke it and generate a new pair.

### 6.2. Generating SSH Keys on Windows via Sourcetree

Atlassian documentation describes the Windows flow:

1. In Sourcetree, add a Bitbucket account and choose **SSH** as the Preferred Protocol.
2. Open **Tools → Create or Import SSH Keys**.
3. Use PuTTY Key Generator to generate a key; move the mouse as instructed to generate entropy.
4. Set a strong passphrase.
5. Save the public key as a `.pub` file and the private key in the format provided by the tool.
6. Open **Pageant** (the SSH authentication agent bundled with Sourcetree), click **Add Key**, and load the private key.
7. Open Bitbucket → Account settings → **SSH keys** → **Add key**.
8. Paste the **public key** content, give it a clear label, and save.
9. Use the SSH URL when cloning or updating the remote.

**Only the public key is uploaded to Bitbucket.** If using OpenSSH instead of PuTTY/Pageant, configure the matching agent and key format; do not mix the two toolchains haphazardly.

### 6.3. macOS and OpenSSH

On macOS, you can generate an Ed25519 key with OpenSSH:

```bash
# Generate a new key, replacing the email with your own label:
ssh-keygen -t ed25519 -C "nguyen.a@example.com"

# Start ssh-agent and add the key per macOS configuration:
eval "$(ssh-agent -s)"
ssh-add --apple-use-keychain ~/.ssh/id_ed25519

# Display the public key to copy into Bitbucket:
cat ~/.ssh/id_ed25519.pub
```

Depending on macOS/OpenSSH version, `--apple-use-keychain` may differ; if unsupported, consult OS docs and `ssh-add --help`. Never run `cat ~/.ssh/id_ed25519` to copy a private key to Bitbucket.

### 6.4. Verifying SSH and Remotes

SSH URLs typically look like:

```text
git@bitbucket.org:<workspace>/<repository>.git
```

You can verify SSH connectivity per Bitbucket docs, then inspect remotes in Sourcetree or the terminal:

```bash
git remote -v
git ls-remote origin
```

`git ls-remote` reads refs from the remote without modifying the working tree. If you cloned over HTTPS and want to switch to SSH, update the remote URL using the exact URL copied from the repository's **Clone** button. Do not guess slugs or reuse another repository's URL.

## 7. Cloning a Bitbucket Repository with Sourcetree

### 7.1. Cloning from the Bitbucket Web Interface

1. Log in to Bitbucket Cloud and open the right workspace/repository.
2. Click the **Clone** button.
3. Choose **Clone in Sourcetree**.
4. Sourcetree opens the **Clone this repository** dialog.
5. Verify the remote URL (HTTPS/SSH) matches your configured account.
6. Choose **Destination Path** — the local directory where the clone will live.
7. Choose **Bookmark Name** — the display name in Sourcetree.
8. Click **Clone** and wait for the repository to download.

Cloning creates a local copy containing a working tree and Git metadata. Sourcetree typically shows:

- **Branches list:** local and remote branches.
- **Files list:** files in the repository.
- **Action buttons:** Fetch, Pull, Push, Branch, Merge, Stash, Commit, etc.
- **Commits list:** commit history and details per commit.
- **Diff panel:** differences for the selected file.

### 7.2. Cloning from Sourcetree's Remote Tab

1. Open the **Remote** tab.
2. Select your configured Bitbucket account.
3. Locate the workspace/repository to clone.
4. Click **Clone**.
5. Confirm URL, destination path, and bookmark name.
6. Complete the clone.

If a private repository does not appear, it does not mean the repository was deleted: the account may lack Read permission, the token may lack scopes, the wrong workspace may be selected, or the remote account may not be authenticated.

### 7.3. Verifying the Clone Afterward

In Sourcetree:
- Open the newly cloned bookmark.
- Check the current branch and latest commit.
- Expand **Remotes → origin** to see expected branches.
- Open **Repository Settings → Remotes** or run `git remote -v`.

Example:

```text
origin  https://bitbucket.org/nhom-san-pham/api-service.git (fetch)
origin  https://bitbucket.org/nhom-san-pham/api-service.git (push)
```

A remote is usually named `origin`, though the name can be changed. Do not treat `origin` as a mandatory Git keyword; it is simply the common default remote name.

## 8. Branches, Checkout, and Feature-Branch Workflow

### 8.1. Creating a New Branch from an Updated Base Branch

Recommended workflow:

1. Fetch from Bitbucket to update remote-tracking refs.
2. Check out the base branch, usually `main` or `develop` per team convention.
3. Pull to update the local base branch if needed.
4. Click **Branch** in Sourcetree.
5. Enter the branch name, e.g., `feature/API-142-add-token-validation`.
6. Choose the current base branch as the starting point.
7. Create the branch and verify it is checked out.

A branch is a local Git pointer; creating it locally does not mean Bitbucket has that branch yet.

### 8.2. Committing Changes on a Dedicated Branch

Workflow example:

```text
main
  |
  +--- feature/API-142-add-token-validation
             |
             +-- commit A
             +-- commit B
             |
             +-- push to Bitbucket
             |
             +-- Pull request -> review -> merge
```

In Sourcetree:
- Make changes in your editor/IDE.
- Open the **File Status** tab.
- Inspect modified/untracked files.
- Select the files or hunks to stage.
- Review the diff before committing.
- Write a message describing the purpose.
- Click **Commit**; when ready to share with the remote, run Push afterward.

Do not commit generated files, logs, secrets, personal configuration files, or build artifacts unless required by the project. Check `.gitignore` before staging.

### 8.3. Pushing a Branch for the First Time

After creating local commits, click **Push**:
1. Select the `origin` remote.
2. Select the local branch to push.
3. Verify the target remote branch name.
4. Enable **Track** or set upstream tracking if appropriate.
5. Push and verify the branch appears on Bitbucket.

Pushing only sends commits to the remote. It **does not create a PR**, approve anything, or merge into `main`.

## 9. Fetch, Pull, and Push: Know the Difference Before Acting

| Action | Meaning | Modifies working tree? | When to use |
| --- | --- | --- | --- |
| **Fetch** | Downloads new refs/commits from remote and updates remote-tracking refs | Usually does not alter checked-out files | Before inspecting updates or syncing base branches |
| **Pull** | Fetches and then integrates changes into the current branch (merge or rebase per config) | May update files/HEAD | Updating a local branch from upstream |
| **Push** | Sends local commits to a selected remote branch/tag | Does not modify local working tree | Sharing commits with Bitbucket |
| **Checkout** | Switches to another branch/commit | May modify working tree contents | Switching branches to work |
| **Merge** | Combines history of two branches | May create a merge commit or fast-forward | Integrating branches per workflow |
| **Rebase** | Replays commits onto a new base | Rewrites commit IDs of the rebased branch | Keeping feature-branch history linear when policy allows |

### 9.1. Fetch Before Deciding to Pull

Fetch is safe and helpful because it updates remote awareness without mixing changes into your active branch. After fetching, Sourcetree shows how many commits ahead/behind the remote branch is compared to local.

```bash
git fetch origin
git status
git log --oneline --graph --decorate --all -15
```

These commands read/sync metadata. Once you understand the incoming changes, choose Pull, Merge, or Rebase per team convention.

### 9.2. Pull Can Perform a Merge or Rebase

Depending on Git/Sourcetree configuration, Pull integrates remote changes via merge or rebase. Before clicking, verify Pull options and upstream tracking. For unshared feature branches, rebasing can help; for shared branches, avoid rewriting history that forces teammates to reconcile mutated commits.

### 9.3. Rejected Pushes

A `non-fast-forward` error usually means the remote branch contains commits not yet integrated into your local branch. Safe resolution:

1. Fetch the remote.
2. Inspect the commit graph and identify teammates' changes.
3. Pull/merge or rebase according to team policy.
4. Resolve any conflicts.
5. Run tests.
6. Push again.

Do not rush to click **Force Push**. Force pushing can rewrite remote history and overwrite others' commits. Use it only on personal branches when you fully understand the impact and policy allows it.

## 10. Staging, Committing, and Reviewing Diffs in Sourcetree

### 10.1. The Staging Area

Git separates editing files from committing:

```text
Working tree
  file A modified
  file B modified
  file C untracked
        |
        | select A and part of B
        v
Staging area
  file A
  selected hunks of file B
        |
        | Commit
        v
Local commit
  snapshot containing only staged changes
```

This keeps each commit focused on one purpose, even if you are working on multiple tasks in the same working tree.

### 10.2. Reviewing Diffs Before Committing

In Sourcetree, select a file in **File Status** to inspect its diff. Check:
- Do the changes belong to this ticket/PR?
- Did passwords, tokens, build outputs, or personal data slip in accidentally?
- Was unrelated logic deleted or configuration altered out of scope?
- Were filenames or line endings changed unintentionally?
- Have relevant tests been run?

You can stage entire files or individual hunks/lines if your version supports it. When staging partially, the remainder stays in the working tree; recheck File Status so unintended changes aren't left behind or committed wrongly.

### 10.3. Traceable Commit Messages

A clear message:

```text
API-142 Validate access token before creating session

- Reject expired tokens.
- Add tests for missing issuer.
```

Messages should explain **what changed and why**; include the issue key per your team's Jira/Bitbucket convention. Avoid vague messages like `update`, `fix`, or `test`. Never put secrets or customer information into commit messages since commit history persists long term.

## 11. Creating Pull Requests and Code Review on Bitbucket

Sourcetree manages local/remote Git operations; PRs are a collaboration workflow managed inside Bitbucket Cloud. After pushing a branch:

1. Open the repository in Bitbucket.
2. Click **Create pull request** or the PR creation link shown after pushing.
3. Choose the **source branch** just pushed and the right **destination branch** (e.g., `main`).
4. Enter title/description, attach the issue key, and document tests and risks.
5. Add reviewers per team policy.
6. Create the PR.

During the PR:
- Reviewers read diffs, discuss, and leave comments.
- The author edits locally via Sourcetree/IDE, commits, and pushes again to the **same source branch**.
- Bitbucket updates the PR with the new commits.
- Check build statuses/Pipelines, approvals, tasks, merge checks, and branch restrictions.
- Merge only when policy permits.

**Do not confuse:** pushing a branch in Sourcetree does not approve a PR. Having permission to push to a feature branch does not grant permission to merge into a protected branch.

### 11.1. After the PR Is Merged

Once merged:
1. Return to Sourcetree.
2. Fetch to refresh remote refs.
3. Check out the base branch.
4. Pull to bring in the merge commit or updated state per the team's merge strategy.
5. Delete the local feature branch once no longer needed and merge is confirmed.
6. If the remote branch was deleted in the UI, fetch/prune to clean up stale local remote-tracking refs.

Never delete a local branch before verifying its commits are merged, or keep it if team policy requires retaining branches for audit.

## 12. Merge Conflicts: Viewing, Resolving, and Verifying

### 12.1. Why Do Conflicts Happen?

Conflicts occur when two branches edit the same region of a file or Git cannot automatically combine changes. Sourcetree lists conflicted files and can launch your configured merge tool.

Example:

```text
main:
  timeout = 30

feature:
  timeout = 60

Git cannot automatically pick a final value when both branches changed the same line.
```

### 12.2. Resolution Workflow

1. Fetch/pull the base branch or run merge/rebase per team workflow.
2. Sourcetree lists **conflicted files**.
3. Open each file in your merge tool/editor.
4. Read both versions to understand the intent behind each change.
5. Edit the file to valid final content and remove conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
6. Save the file and run relevant tests/formatting/linting.
7. In Sourcetree, select **Mark Resolved** or stage the resolved file.
8. Complete the merge commit or continue the rebase in progress.
9. Verify status and commit graph; push the branch when ready.

**Never merely delete conflict markers so Git shows clean.** Verify that logic from both sides is preserved. If unsure, consult the change author or reviewer.

### 12.3. Aborting When Unsafe

If you do not understand the current merge/rebase state, abort following Sourcetree/Git guidance, such as `git merge --abort` during a merge or `git rebase --abort` during a rebase. Before aborting, ensure any uncommitted work you want to keep has been saved/committed/stashed; check status to avoid losing work.

## 13. Stash: Temporarily Setting Aside Uncommitted Changes

Stashing is useful when you need to switch branches quickly without making a commit yet:

- In Sourcetree, click **Stash** to save working tree/index changes.
- Add a descriptive message to identify the purpose.
- Include **untracked files** if needed and supported by your version.
- Switch branches and perform other work.
- When returning, select the stash and **Apply** or **Pop**.

| Action | Result |
| --- | --- |
| **Stash** | Saves changes temporarily and cleans the working tree per selected options |
| **Apply** | Applies the stash while keeping it in the stash list |
| **Pop** | Applies the stash and removes the entry if application succeeds |
| **Drop** | Deletes the stash; can permanently destroy the only remaining copy of changes |

**Stashes are not long-term backups.** Applying a stash onto a different branch can cause conflicts; inspect diff/status after applying. For important work, make a WIP commit on a dedicated branch or store it safely elsewhere.

## 14. Viewing History, Tags, and Comparing Branches

### 14.1. Commit Graph and Blame/Diff

Sourcetree lets you:
- Inspect the commit graph to spot diverged branches, merge commits, and historical relationships.
- Select any commit to view its message, author, changed files, and diff.
- Compare two commits/branches to review differences prior to a PR.
- Search commits by hash/message/author within your version's capabilities.

When investigating regressions, locate the first commit introducing suspicious changes, inspect its diff, and trace it to Bitbucket PRs/issues. The commit graph reflects Git data only; it does not confirm whether pipelines or production deployments succeeded.

### 14.2. Git Tags

Sourcetree can create/view tags at selected commits. Annotated tags include release messages suited for release milestones. Local tags must be **pushed explicitly** (or via the Push tags option in the Push dialog if supported).

Example:

```bash
# Create a local annotated tag at the current commit:
git tag -a v1.4.0 -m "Release v1.4.0"

# Check which commit a tag points to:
git show --no-patch v1.4.0

# Push the tag to Bitbucket when authorized:
git push origin refs/tags/v1.4.0
```

Never force-update a published tag without an approved procedure. Git tags mark source commits; they do not upload JARs or publish packages automatically.

## 15. Git LFS When Repositories Contain Large Files

### 15.1. How Does LFS Work?

Git LFS replaces large file contents in the Git tree with lightweight **pointer files**; the actual binary data resides in LFS storage. This keeps cloning and fetching Git history much lighter than embedding every binary version directly as Git objects.

Bitbucket Cloud supports Git LFS. Capacity and usage limits depend on your plan/storage. If a project stores design assets, media, datasets, or large binaries, evaluate LFS rather than committing repeated binary revisions directly.

### 15.2. Installing and Tracking Files

You need the Git LFS client on the developer machine:

```bash
git --version
git lfs version
git lfs install

# Track file patterns appropriate for the repository:
git lfs track "*.psd"
git lfs track "*.zip"

# Check .gitattributes:
git lfs track
git status
```

`git lfs track` writes rules into `.gitattributes`; this file must be committed so teammates share the patterns. Avoid tracking every binary with overly broad wildcards if the repository has artifacts that belong outside Git/LFS.

### 15.3. Sourcetree and LFS

Sourcetree delegates repository work to local Git; Git LFS is a separate extension. Before committing/pushing:
- Install and run `git lfs install`.
- Ensure `.gitattributes` is committed.
- Confirm large files produce proper pointers rather than embedding raw binaries into Git objects.
- Confirm LFS credentials/access permissions work.
- Use the integrated or system terminal to run `git lfs status`, `git lfs ls-files`, and `git lfs pull` when needed.

Some LFS operations may require the terminal instead of GUI buttons depending on version. Do not assume downloading a ZIP archive from Bitbucket contains full LFS payloads; Atlassian docs note repository archives may contain only pointer files. Cloning/fetching with Git LFS is the proper way to retrieve actual contents.

## 16. Practicing the Bitbucket Collaboration Workflow

### 16.1. Context

The team has a lab repository `nhom-san-pham/api-service-lab`, target branch `main`, and issue `API-142`. You have Read/Write access on the lab repository and may push feature branches. Do not practice force pushes, modifying branch protections, or merging directly into protected branches.

### 16.2. Part A — Connect and Clone

1. Install Sourcetree from the official source and check its version.
2. Add your Bitbucket Cloud account using an API token or SSH key per policy.
3. Open the lab repository on Bitbucket and choose **Clone → Clone in Sourcetree**.
4. Select the local path and bookmark name.
5. Verify clone success, the `origin` remote, and the current branch.

### 16.3. Part B — Branch, Commit, and Push

1. Fetch to update remote refs.
2. Check out `main` and pull per team workflow.
3. Create branch `feature/API-142-sourcetree-lab`.
4. Make an assigned small change, e.g., updating README in the lab repository.
5. Inspect the diff in Sourcetree; stage only the intended file.
6. Write commit message `API-142 Document Sourcetree workflow`.
7. Push the branch to `origin` and confirm it appears on Bitbucket.

### 16.4. Part C — PR and Review

1. Open Bitbucket in your browser and create a PR from the lab branch into `main`.
2. Describe the change and tests run.
3. Select a reviewer per lab conventions.
4. Reviewer reads the diff and leaves a comment if needed.
5. Author edits locally, commits, and pushes another commit.
6. Verify the PR updates with the new commit and build status.
7. Merge only if reviewer/policy permits; otherwise keep the PR open and record its state.

### 16.5. Part D — Practice Fetch, Pull, Stash, and Conflicts

- **Fetch:** observe remote branch changes without overwriting local files.
- **Stash:** make uncommitted edits, stash them, switch branches, and apply them back.
- **Conflict:** if a second prepared lab branch exists, merge two edits touching the same line; resolve and run tests.
- **Pull:** after a teammate pushes a commit, fetch and pull using the team's merge/rebase strategy.

Never create deliberate conflicts on production branches; use disposable lab branches.

### 16.6. Results Log

```text
Repository / workspace: [lab repo]
Sourcetree version / OS: [version, Windows/macOS]
Authentication: [HTTPS API token / SSH]
Clone URL type: [HTTPS / SSH]
Local path: [clone path]
Remote: [origin URL with sensitive details redacted]
Feature branch: [branch name]
Commit: [hash + message]
Push: [success/failure]
PR: [ID/link, source -> destination]
Review/build status: [outcome]
Stash/conflict: [tested and outcome]
LFS: [not used / verified]
Security: [no exposed tokens/private keys]
Conclusion: [workflow complete or remaining steps]
```

## 17. Common Errors and Troubleshooting

| Symptom | Possible cause | Troubleshooting steps |
| --- | --- | --- |
| Repository missing from Remote tab | Account not added, wrong workspace, or no Read permission | Check account, token scopes, workspace membership, and repo access |
| HTTPS clone fails authentication | Wrong/expired token, wrong email, outdated Sourcetree | Update Sourcetree; use API token and Atlassian email |
| Valid token yet push rejected | Missing `write:repository:bitbucket` or user lacks Write | Check scopes and repository permissions |
| SSH reports Permission denied (publickey) | Public key unregistered, private key unloaded, wrong key/agent | Check Bitbucket SSH keys and Pageant/ssh-agent |
| Windows Pageant rejects key | Wrong key format or key not added | Use PuTTY Key Generator per docs and load private key in Pageant |
| macOS SSH cannot find key | Agent/keychain missing key or bad file permissions | Check `ssh-add -l`, `~/.ssh/config`, and keychain |
| Remote URL points to wrong workspace/repo | Copied wrong repo URL or stale remote | Check Repository Settings → Remotes and repo Clone button |
| SSH URL yet error mentions HTTPS | Git `url.*.insteadOf` rewriting remote | Inspect `git config --list --show-scope` and rewrite rules |
| Push rejected: non-fast-forward | Remote has newer commits | Fetch, inspect graph, integrate per workflow, then push |
| Push blocked by branch restriction | Target branch protected or pattern mismatch | Push feature branch and open PR; never force push to bypass |
| Conflict during Pull/Merge | Both branches modified same region | Open diff, verify intent, resolve, test, and mark resolved |
| Local edits vanish after checkout | Uncommitted/unstashed working tree conflicted with checkout | Check File Status; commit or stash before checking out |
| Stash apply conflict | Current branch differs from stash context | Inspect conflicted files, resolve/test; keep stash until confirmed |
| LFS pointer instead of actual file | Git LFS not installed/configured or LFS pull failed | Run `git lfs install`, verify attributes/auth and `git lfs pull` |
| LFS push fails quota/permission | Plan storage limit or token/repo permission | Check LFS usage and permissions; never commit binaries straight to Git |
| Commits show wrong name/email | Incorrect local/global Git config | Check `git config user.name`/`user.email` |
| PR missing build status | Pipeline disabled/trigger mismatch or run unfinished | Check `bitbucket-pipelines.yml` and Pipelines tab |
| Sourcetree shows stale branch post-merge | Not fetched/pruned or base branch not checked out/pulled | Fetch, update local base, prune remote-tracking refs as appropriate |

## 18. Safe Working Principles

1. **Clone the right repository:** verify workspace, slug, and remote URL before editing.
2. **Use dedicated branches:** avoid committing/pushing directly to protected branches.
3. **Fetch before integrating:** inspect remote history to minimize conflicts and non-fast-forward errors.
4. **Review diffs before committing:** avoid accidentally adding secrets, build outputs, or unrelated changes.
5. **Make meaningful commits:** one focused purpose per commit, with issue keys per convention.
6. **Never force push recklessly:** especially on shared branches.
7. **Protect credentials:** expiring, least-privilege tokens; passphrase-protected private SSH keys never shared.
8. **Let Bitbucket enforce policies:** branch restrictions, PR approvals, merge checks, and build statuses live on the remote; Sourcetree does not bypass them.
9. **Verify the exact commit:** PRs and build statuses must match the latest source commit.
10. **Confirm merge before deleting branches:** avoid losing unmerged work.
11. **Manage LFS properly:** install the client, commit `.gitattributes`, and monitor storage.
12. **Keep software current:** update Sourcetree/Git and revoke unused tokens/keys.

## 19. Self-Check Questions

1. Is Sourcetree a Git server or a Git client?
2. How does a local Git repository differ from a Bitbucket remote repository?
3. Why does cloning a private repository require both authentication and Read permission?
4. Which scopes does an API token for Sourcetree need for clone/pull and push?
5. What minimum Sourcetree versions does Atlassian document for API token support on Windows/macOS?
6. Should a private SSH key ever be uploaded to Bitbucket?
7. How does Fetch differ from Pull?
8. Why does creating a local commit not mean teammates can see the change?
9. Does pushing a branch automatically create a PR and merge it?
10. When a push fails with non-fast-forward, why fetch and inspect the graph first?
11. How does a stash differ from a commit? Why is a stash not a backup?
12. When resolving conflicts, is removing conflict markers enough?
13. Where are branch restrictions and merge checks enforced?
14. Can Sourcetree replace Bitbucket PR review?
15. How does Git LFS store large file contents?
16. Why might an archive downloaded from Bitbucket lack LFS payloads?
17. If an SSH URL gets rewritten to HTTPS, which Git configuration should you check?
18. After a PR merges, what actions keep your local base branch up to date?

## 20. Completion Checklist

- [ ] I can explain that Sourcetree is a Git GUI and Bitbucket Cloud is a remote collaboration platform.
- [ ] I installed the supported Sourcetree version and configured commit name/email.
- [ ] I connected Bitbucket using an API token or SSH per policy.
- [ ] I understand token scopes, expiry, and keeping credentials out of URLs/logs/Git.
- [ ] I know how to clone via **Clone in Sourcetree** and verify local path/remote.
- [ ] I create and check out feature branches from an updated base branch.
- [ ] I inspect diffs, stage exact files/hunks, and write clear commit messages.
- [ ] I distinguish Fetch/Pull/Push and know when to integrate remote changes.
- [ ] I push branches and verify commits on Bitbucket.
- [ ] I create PRs, conduct reviews, address comments, and inspect build statuses.
- [ ] I resolve merge conflicts while checking logic and running tests.
- [ ] I use stashes deliberately and understand the risks of Apply/Pop/Drop.
- [ ] I understand tags, commit graphs, and Git LFS at a practical level.
- [ ] I never force push shared branches or attempt to bypass branch restrictions.
- [ ] I know Bitbucket merge checks and PR approvals are managed on the remote.
- [ ] I completed the lab on a lab repository without exposing credentials.

**Conclusion:** Sourcetree helps developers perform Git operations visually on their local machine; Bitbucket Cloud provides the remote repository, access controls, PRs, code reviews, merge checks, and Pipelines. An effective workflow is **clone the right repo → create a dedicated branch → inspect diff/stage/commit → fetch/pull as needed → push → create PR on Bitbucket → review/build checks → merge per policy**. Proper authentication, protecting SSH private keys/API tokens, and respecting branch restrictions keep GUI clients a safe part of team collaboration.

## Official References

- [Sourcetree — Atlassian](https://www.sourcetreeapp.com/)
- [Clone a Git repository — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Clone a repository into Sourcetree — Atlassian Support](https://support.atlassian.com/sourcetree/kb/clone-a-repository-into-sourcetree/)
- [Add an API token to Sourcetree or another application — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-an-api-token-to-sourcetree-or-another-application/)
- [Set up SSH with Sourcetree — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-ssh-with-sourcetree/)
- [Configure SSH and two-step verification — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Change the remote URL to your repository — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
- [Create and push a branch — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Create a pull request for review — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Review code in a pull request — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Use Git LFS with Bitbucket — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Current limitations for Git LFS with Bitbucket — Bitbucket Cloud Support](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Troubleshooting Bitbucket Git issues — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-git-issues/)
