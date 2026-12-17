# Enforcing Signed Commits According to Entitled Features

## 1. Lesson Objectives

In Bitbucket Cloud, a Git commit records author, committer, timestamp, diff contents, and parent relationships. However, name and email fields can be configured on any machine; **looking at the author name alone cannot prove who created and approved the change**. Cryptographic signatures bind commit contents to a verified signing key so tampering after signing is detected.

This lesson belongs to the **Security** chapter of the `COLLABORATION_BITBUCKET` module, where teams organize Git workspaces/repositories, branch permissions, pull requests (PRs), code reviews, merge checks, and Bitbucket Pipelines. The focus is **signing commits with GPG or SSH**, interpreting the **Verified** badge, and **enforcing required signatures at the scopes entitled by your Bitbucket Cloud plan**.

By the end of this lesson, learners will be able to:

- Distinguish `author`, `committer`, commit signatures, the `Verified` badge, and `git push` authentication.
- Understand how **GPG/OpenPGP** and **SSH** signatures operate on Git objects, distinct from `Signed-off-by`.
- Configure commit signing with GPG or SSH on a developer machine and verify signatures both locally and on Bitbucket.
- Determine whether **Require signed commits** is entitled; know required **repository admin**, **project admin**, or **workspace admin** permissions.
- Configure signature enforcement at the **repository**, **project**, or **workspace** level on Bitbucket Cloud Premium where supported.
- Understand **enforcement at `git push`**: unsigned commits or unverified signatures are rejected; historical commits are not automatically rewritten.
- Enable **signed system commits** for Bitbucket-generated commits to support web edits and merge workflows.
- Integrate the policy with PRs, branch restrictions, CI/CD, developer onboarding, and bot governance.
- Diagnose key/email mismatches, missing public keys, GPG agent issues, SSH signer errors, merge strategy limits, and inherited policies.
- Pilot safely in a lab repository before rolling out across multiple teams.

> **Scope and timing:** Bitbucket **Cloud** as of December 2026. Per Atlassian documentation, **enforcing verified signatures** at repository/project/workspace levels is a **Premium** feature. Atlassian announced project/workspace scope expansion and system commit signing in November 2026; UI visibility still depends on plan, permissions, and feature rollout status. Do not confuse with Bitbucket Data Center or GitHub branch protection. If an option does not appear in your tenant, **never assume you can enforce it via an unrelated checkbox**.

## 2. What Problem Do Commit Signatures Solve?

### 2.1. Commit Name/Email Is Not Cryptographic Proof

A commit carries metadata:

```text
commit <SHA>
Author: Nguyen A <nguyen.a@example.com>
Commit: Nguyen A <nguyen.a@example.com>
Message: API-142 Validate access token
```

Git allows users to set any `user.name` and `user.email`. Someone can therefore craft a commit displaying another person's name/email unless additional verification exists. A Git SHA identifies **object contents**, yet by itself does not prove who held the private key or approved the commit.

A **signed commit** attaches a digital signature over the Git commit contents. Verification checks that commit data was not altered after signing and whether the signing key is trusted/linked to the corresponding identity.

```text
Developer
  |  private signing key (NEVER leaves machine)
  v
Git commit --sign
  |  commit contents + signature
  v
git push --------------------> Bitbucket Cloud
                                  |
                       Verify signature + public key
                                  |
                        +---------+---------+
                        |                   |
                   Verified             Unverified /
                        |               No Signature
                        v                   |
                   Push allowed        If enforcement policy
                   if authorized       active: push rejected
```

**Commit signing does not replace** testing, code review, dependency checks, secret scanning, MFA, branch protections, or push permissions. A commit validly signed by a key holder can still contain bugs or malicious code; a signature proves **association with a key**, not **code quality or approval authority**.

### 2.2. Commonly Confused Concepts

| Concept | Purpose | Not Equivalent To |
| --- | --- | --- |
| `Author` | Recorded creator of the change | Does not automatically mean key holder |
| `Committer` | Creator of the specific commit object; may differ from author | Does not automatically prove identity |
| **GPG/SSH signature** | Cryptographic signature on a commit | Not Bitbucket login authentication |
| **Verified** | Bitbucket validated signature linked to an accepted identity | Not a PR approval |
| **Unverified** | Signature present yet Bitbucket cannot verify/map as expected | Not "No Signature" |
| **No Signature** | Commit lacks a recognized signature | Not a Git connection error |
| `git commit -S` | **Cryptographically sign with GPG/SSH** per Git config | Different from `git commit -s` |
| `git commit -s` | Appends `Signed-off-by: ...` to commit message | **Not a cryptographic signature** |
| SSH key for `git push` | Authenticates SSH transport to Bitbucket | Does not sign commit contents |
| Signed Git tag | Authenticates a release tag | Does not retroactively sign underlying commits |

### 2.3. Why Target **Verified**, Not Merely "Has Signature"?

A commit can carry a signature yet still show **Unverified** on Bitbucket if:

- The signing public key has not been added to the Bitbucket account.
- The commit/key email mismatches the identity recognized by Bitbucket.
- The key was deleted, revoked, expired, or uses an unsupported key type.
- There is a signature format, algorithm, or Git environment verification error.

Therefore, a policy requiring "all commits must be signed" must target **Bitbucket-verified signatures**, not merely the presence of a `gpgsig` header.

## 3. Three Operating Modes: Voluntary, Enforced, and Bitbucket System-Signed

These are three distinct capabilities that can work together:

| Mechanism | Who Enables It? | Scope | Meaning |
| --- | --- | --- | --- |
| **Voluntary developer signing** | Developer configures Git/GPG/SSH | Commits authored locally | Shows `Verified` once Bitbucket trusts the public key; does not require org-wide enforcement to start signing |
| **Require verified signatures** | Authorized admin; **Premium** | Repository, project, or workspace as entitled | Bitbucket rejects `git push` containing new commits that are not verified |
| **Automatically sign commits made through Bitbucket** | Workspace admin, when available | Commits created by Bitbucket itself | Bitbucket uses a **system GPG signing key** to sign web/API/merge commits; **does not** sign developer CLI pushes |

Some teams mistakenly think enabling **signed system commits** signs every developer commit automatically. False: CLI commits must still be signed by the individual or bot using an appropriate key prior to pushing. Conversely, turning on **Require signed commits** without accounting for Bitbucket-generated merge/web-edit commits can disrupt collaboration workflows.

### 3.1. Policy Scope Hierarchy in an Organization

```text
Workspace: product-group
  |
  +-- Project: CORE-SERVICES
  |      +-- Repository: api-service
  |      +-- Repository: auth-service
  |
  +-- Project: FRONTEND
         +-- Repository: web-app
```

- **Repository level:** applies the requirement to one repository.
- **Project level:** applies to repositories within that project.
- **Workspace level:** applies across repositories in the workspace.
- **Premium:** supports enforcement across these tiers when enabled for the tenant.

Atlassian notes that **higher-level policies are inherited** down to projects/repositories and **cannot be disabled at lower levels** to bypass the requirement. Always inspect workspace and project levels before concluding why a repository rejects unsigned pushes.

**Operational impact:** Wider scopes affect more developers, bots, mirrors, Git tools, IDEs, and merge workflows. Pilot in one lab repository before expanding carefully.

## 4. Prerequisites Before Enabling Enforcement

### 4.1. Verifying Plan, Roles, and UI

Before making changes, confirm:

1. The workspace is on **Bitbucket Cloud Premium** for official enforcement.
2. The person editing the policy holds the required role: **repository admin**, **project admin**, or **workspace admin**.
3. The **Signed commits** controls actually appear under **Repository details → Advanced**, **Project details**, or **Workspace settings**.
4. The team has Git signing setup guides for Windows/macOS/Linux; Git and GPG/SSH work properly.
5. Public signing keys are already registered on corresponding Bitbucket accounts.
6. Git commit emails align with account/key emails and internal security rules.
7. Accounted for automation creating commits: dependency update bots, release bots, formatters, CI jobs, or mirrors.
8. Repository merge strategies are compatible with signed system commits and enforcement.
9. On-call support is ready for push rejections, a lab repo is available for testing, and a **config rollback plan** exists without requiring mass history rewrites.

**Never enable enforcement on production before key onboarding.** Otherwise, every push with an unverified new commit may be rejected, stalling urgent hotfixes.

### 4.2. Plan Capability Decision Table

| Workspace Status | What You Can Do | What Not to Claim |
| --- | --- | --- |
| Free/Standard or enforcement UI absent | Developers **can still sign with GPG/SSH**, inspect statuses, and use complementary CI/policies | Do not claim Git pushes are blocked via Premium enforcement |
| Premium, admin of one repository only | Configure requirement at repository level if shown | Do not assume one repo rule covers all repos |
| Premium, project admin | Enable requirement at project level for member repos | Do not assume child repos can disable the rule |
| Premium, workspace admin | Enable workspace-wide enforcement; manage system signing | Do not assume enabling system signing alone blocks unsigned pushes |
| Feature missing despite qualifying plan | Check rollout status, permissions, tenant docs, or contact Atlassian Support | Do not invent checkbox names or undocumented API calls |

**Key point:** Merge checks for approvals/builds and **signed-commit push enforcement** are separate mechanisms. Never substitute one for the other and claim equivalent protection.

## 5. Method 1 — Signing Commits with GPG/OpenPGP

GPG manages public/private key pairs for Git commit signing. On Bitbucket Cloud, users register their **public GPG key** on their personal account; the **private key and passphrase stay strictly on the local machine or protected signing environment**.

### 5.1. Checking Git and GPG

```bash
git --version
gpg --version
git config --get user.name
git config --get user.email
gpg --list-secret-keys --keyid-format LONG
```

If GPG is missing, install from a trusted source: GnuPG, Gpg4win (Windows), GPG Suite/Homebrew (macOS), or the Linux distribution package manager. Never share private keys via chat files or commit them into repos.

### 5.2. Creating a Personal GPG Key

```bash
# Run only on a personal dev machine or approved test environment:
gpg --full-generate-key

# List keys and fingerprints:
gpg --list-secret-keys --keyid-format LONG

# Export ONLY the public key (substitute your real fingerprint):
gpg --armor --export YOUR_GPG_FINGERPRINT
```

Use an email matching your Bitbucket account and choose a strong passphrase. ASCII-armored public keys begin with `BEGIN PGP PUBLIC KEY BLOCK` and end with `END PGP PUBLIC KEY BLOCK`. **Never use `--export-secret-keys`** to upload to Bitbucket: that exports secret material.

### 5.3. Registering the Public GPG Key on Bitbucket

1. Sign in to Bitbucket Cloud with your personal account.
2. Open **Settings → Personal Bitbucket settings → Security → GPG keys**.
3. Select **Add key**.
4. Provide a label distinguishing the machine/key if supported by UI.
5. Paste the exported **public key**.
6. Save and verify the displayed fingerprint or key metadata.

When rotating keys or retiring a laptop, remove the old key per organizational policy. Never share **one private signing key across a developer team**, as that destroys individual attribution.

### 5.4. Configuring Git to Sign with GPG

Example scoping configuration **only to the lab repository** instead of affecting every repo on the machine:

```bash
# Inside the lab clone, without applying machine-wide:
git config --local user.name "Nguyen Van A"
git config --local user.email "nguyen.a@example.com"
git config --local gpg.format openpgp
git config --local user.signingkey YOUR_GPG_FINGERPRINT

# Automatically sign NEW commits in this repository:
git config --local commit.gpgsign true

# Verify:
git config --local --get user.signingkey
git config --local --get commit.gpgsign
```

You can switch `--local` to `--global` **after** successful testing and alignment with account policy. On shared CI/automation hosts, avoid `--global` if it could unexpectedly force GPG passphrase prompts in unrelated scripts.

### 5.5. Creating and Verifying a GPG-Signed Commit

```bash
# Only on a lab branch after staging authorized changes:
git add README.md

# -S signs cryptographically; optional when commit.gpgsign=true,
# but including -S makes intent explicit.
git commit -S -m "SEC-142 Demonstrate GPG-signed commit"

# Verify locally:
git log -1 --show-signature
git verify-commit HEAD
git cat-file -p HEAD
```

`git verify-commit HEAD` relies on local Git/GPG public keys and trust. It does not guarantee Bitbucket assigns `Verified` if the **email or public key is not registered properly**. `git cat-file -p HEAD` shows the `gpgsig` field on the commit, though seeing that field alone does not verify validity.

### 5.6. Fixing GPG Pinentry or Missing TTY Errors

On Unix/macOS, some shells require:

```bash
export GPG_TTY="$(tty)"
gpg --list-secret-keys
```

If errors persist, inspect `gpg-agent`, pinentry, signing capability flags on the key, `gpg.program`, and shell/IDE environment variables. Never strip the passphrase or dump private keys into CI logs as a "quick fix." On Windows, check Gpg4win configuration and terminal compatibility.

## 6. Method 2 — Signing Commits with an SSH Key

Since **Git 2.34**, Git supports SSH commit signing. Bitbucket Cloud accepts SSH signatures on commits pushed via CLI per current Atlassian documentation. An SSH key used for Git remote authentication **can** be reused for signing, though they remain two distinct operations.

### 6.1. Preparing an SSH Signing Key

If you already have a securely managed personal SSH key, you may consider reusing it. However, **separating the SSH signing key from the SSH authentication key** makes revocation, scoping, and auditing cleaner.

Example creating a dedicated signing key on a user machine:

```bash
ssh-keygen -t ed25519 -C "nguyen.a@example.com" -f ~/.ssh/id_ed25519_git_signing

# Public key used for Bitbucket registration:
cat ~/.ssh/id_ed25519_git_signing.pub

# Confirm Git supports SSH signing:
git --version
```

Protect the private file `~/.ssh/id_ed25519_git_signing` and its passphrase; register only the `.pub` file. Depending on your Bitbucket UI version, add the public SSH key under **SSH keys** or **SSH signing keys**. Check tenant user docs before choosing the field. Never put private keys inside a repository's `.ssh` folder.

### 6.2. Configuring SSH Signing in the Repository

```bash
# Inside the lab repository clone:
git config --local user.name "Nguyen Van A"
git config --local user.email "nguyen.a@example.com"

git config --local gpg.format ssh
git config --local user.signingkey ~/.ssh/id_ed25519_git_signing.pub
git config --local commit.gpgsign true

# Verify config:
git config --local --get gpg.format
git config --local --get user.signingkey
```

Sourcetree and IDEs invoke Git with varying options; if a GUI lacks full SSH signing support, validate with **Git CLI** first. Bitbucket Cloud docs specify GPG/SSH verification limits for commits pushed via CLI; **do not assume web UI commits use that personal key**.

### 6.3. Creating `allowed_signers` for Local SSH Verification

For SSH signatures, Git needs a file mapping trusted public keys to identities for local verification. Example using the **learner's own hypothetical email**:

```bash
mkdir -p ~/.ssh

# Format per line: email SPACE ssh-ed25519...comment
printf 'nguyen.a@example.com %s\n' \
  "$(cat ~/.ssh/id_ed25519_git_signing.pub)" \
  > ~/.ssh/allowed_signers

git config --local gpg.ssh.allowedSignersFile ~/.ssh/allowed_signers
```

`allowed_signers` serves **local Git verification**; it **does not replace** uploading the public key to Bitbucket. This file may be centrally managed under org policy, with write access strictly restricted so attackers cannot inject spoofed keys.

### 6.4. Signing and Verifying an SSH Commit

```bash
# On a lab branch after staging an approved change:
git commit -S -m "SEC-143 Demonstrate SSH-signed commit"

git log -1 --show-signature
git verify-commit HEAD

# Push to the lab repository only when permitted:
git push origin feature/signed-commit-lab
```

If the CLI cannot reach the SSH agent or private key, load the key into `ssh-agent` and inspect file permissions and passphrase prompts. Never load a **public key** as a private key into `ssh-agent`. Keychain and agent mechanisms differ across macOS, Windows, and Linux.

## 7. Comparing GPG and SSH Signing for Team Adoption

| Criterion | GPG/OpenPGP | SSH Signing |
| --- | --- | --- |
| Tools | GnuPG + Git | SSH key/agent + Git 2.34+ |
| Key type | Public/private GPG | Public/private SSH |
| Git config | `gpg.format openpgp`, `user.signingkey fingerprint` | `gpg.format ssh`, `user.signingkey public-key-path` |
| Sign single commit | `git commit -S` | `git commit -S` |
| Auto-sign new commits | `commit.gpgsign true` | `commit.gpgsign true` |
| Local verification | `git log --show-signature`, `git verify-commit` | Same commands; may require `allowedSignersFile` |
| Register key on Bitbucket | **Public GPG key** | **Public SSH key** |
| Common advantages | Fits orgs with formal GPG/artifact signing PKI | Uses familiar SSH tools; easier setup on modern Git |
| Operational risks | Pinentry, key expiry, email UID mismatches | Key/agent mismatches, Git versions, `allowed_signers` |
| Replaces push/merge permissions? | **No** | **No** |

**Do not choose on gut feel:** Check enterprise PKI/key lifecycles, primary developer OSes/IDEs, Git versions, bot integrations, and Bitbucket support levels. A repository can accept commits verified by either GPG **or** SSH; an enforcement policy requires **Verified status**, not necessarily a single tool for everyone.

## 8. Checking Signed/Verified Status on Bitbucket Cloud

### 8.1. Inspecting in Commit View

After pushing a signed commit to an authorized repository:

1. Open the Bitbucket Cloud repository.
2. Select **Commits** and open the pushed commit by SHA or branch.
3. Locate the signature status inside commit details.
4. Confirm the **Verified** badge along with displayed key/identity metadata.
5. Compare the commit SHA with `git rev-parse HEAD` locally.
6. If **Unverified** or **No Signature** appears, diagnose the cause before enabling broad enforcement.

| Status | Interpretation | Action |
| --- | --- | --- |
| **Verified** | Bitbucket verified the signature and matching identity linkage | Continue PR/CI checks per policy |
| **Unverified** | Signature exists, yet verification or key/email matching failed | Inspect public key, email, key expiry/revocation, format |
| **No Signature** | No supported commit signature detected by Bitbucket | Sign a **new** commit properly; check commit origin |

**Current limitation:** Atlassian states that only commits pushed via CLI can be verified with **personal** GPG/SSH signatures under those features. Commits **created by Bitbucket itself** use a separate **system-signed commits** mechanism if enabled at the workspace; never assume web edits or UI merges carry personal signatures.

### 8.2. Checking Locally with Git

```bash
git log -5 --pretty=fuller --show-signature
git log -1 --format='%H%n%an <%ae>%n%cn <%ce>%n%B'
git verify-commit HEAD
git config --show-origin --get commit.gpgsign
git config --show-origin --get user.signingkey
```

Check `gpg.format` before interpreting verification output:

```bash
git config --show-origin --get gpg.format
```

**Local verification and Bitbucket verification can diverge** if local trust stores, `allowed_signers`, emails, or public keys registered in Bitbucket are out of sync. When checking enforcement compliance, rely on **Bitbucket status** and actual push behavior.

## 9. Enabling Repository-Level Requirement (Premium)

Repository scope suits piloting or guarding an especially sensitive repo. Prerequisites: workspace on Premium, operator is **repository administrator**, and developers/bots have signing configured.

### 9.1. UI Configuration Steps

1. Open the Bitbucket Cloud repository in the target workspace.
2. Select **More actions (…) → Settings** in the sidebar.
3. Select **General → Repository details**.
4. Expand **Advanced** below repository info.
5. Under **Signed commits**, enable **Require all commits to have a verified signature**.
6. Save changes if prompted and verify the checkbox remains enabled.
7. Test with two pushes on a **lab branch**: one Verified commit and one unsigned commit; do this only in an approved lab repo.

If the checkbox is absent, verify **Premium plan, Admin permissions, and feature rollout status**. Never claim it is "enabled" just because a Branch restrictions page exists.

### 9.2. Repository Enforcement Behavior

When enabled:

- **Every new commit pushed to the repository** must carry a Bitbucket-accepted signature; unsigned or invalid signatures cause `git push` to be rejected.
- **Historical commits** already on the remote **are not modified** or deleted when turning on the policy.
- Enforcement fires **at push receipt**, not merely when someone clicks **Merge** on a PR.
- Verified status still depends on public keys and linked emails; commits signed locally yet unrecognized by Bitbucket will still be rejected.
- Do not view this as "preventing people from committing": they can still create unsigned local commits, but will **fail to push** to enforced repos.

A single push may send **multiple commits** on a branch (e.g., C1, C2, C3). If C2 is unverified, the entire push can fail; signing only the **tip commit** C3 is insufficient.

## 10. Enabling Project- or Workspace-Level Requirement (Premium)

### 10.1. Project: Applies to All Repositories in the Project

Prerequisites: **Premium** and **project admin** rights.

1. Open the target Bitbucket project.
2. Next to the project name, select **More actions (…) → Settings**.
3. Go to **General → Project details**.
4. Under **Signed commits**, enable **Require verified signature on all commits pushed from outside Bitbucket**.
5. Click **Save project**.
6. Verify in a lab repository inside the project with controlled signed/unsigned pushes.
7. Notify all project repository owners and update runbooks/bots.

Unlike per-repo setup, individual repos do not need manual toggling once project policy is active. Not seeing the checkbox at the repo level **does not mean the repo is exempt**.

### 10.2. Workspace: Consistent Enforcement Across the Workspace

Prerequisites: **Premium** and **workspace admin** rights.

1. Open the **Settings cog → Workspace settings**.
2. Under **Signed commits**, enable **Require verified signature on all commits pushed from outside Bitbucket**.
3. Click **Update workspace**.
4. Verify the policy takes effect across projects and repositories in the workspace.
5. Check bots, mirrors, and CLI integrations before broad rollout; keep support channels ready for developers who lose keys.
6. Record the change log, operator, and config rollback plan.

Atlassian notes that higher-level enforcement is **inherited** downward and **cannot be disabled in a child repository** to bypass policy. Rollbacks must therefore be handled by an admin at the level where the policy was enabled, not by developers in repo settings.

### 10.3. Scope and Permission Matrix

| Level | Who Enables | Affected Targets | Primary Option Name |
| --- | --- | --- | --- |
| Repository | Repository admin, **Premium** | Single repo | `Require all commits to have a verified signature` |
| Project | Project admin, **Premium** | Repos inside project | `Require verified signature on all commits pushed from outside Bitbucket` |
| Workspace | Workspace admin, **Premium** | Repos in workspace | `Require verified signature on all commits pushed from outside Bitbucket` |

**Note:** This is a **push** policy and Premium capability introduced/expanded by Atlassian in 2026. If your UI/plan lacks it, do not instruct learners to hunt for a nonexistent checkbox. Inspect the actual tenant and apply voluntary signing, PR/CI checks, or consult Atlassian Support.

## 11. Signed System Commits: For Commits Created by Bitbucket

### 11.1. Why Are They Needed?

Even when developers sign every CLI commit, Bitbucket Cloud still generates commits during:

- PR merges that create a merge commit.
- Direct web UI file edits.
- Accepting code suggestions in PR comments.
- Other supported Bitbucket UI/API actions that generate commits.

Such commits **are not signed with a developer's personal private key**. To maintain a signed commit chain, Bitbucket provides **Automatically sign commits made through Bitbucket**: the platform signs using a **system public GPG identity** while author metadata continues reflecting the actor.

### 11.2. Enabling Auto-Signing at the Workspace

1. Sign in with **workspace admin** permissions.
2. Go to **Settings cog → Workspace settings**.
3. Under **Signed commits**, enable **Automatically sign commits made through Bitbucket**.
4. Click **Update workspace**.
5. In a **lab** repository, perform an authorized UI edit or merge to verify the new commit carries the system signature.
6. Document in runbooks: **system-signed ≠ personally signed**. Bitbucket's system key confirms creation via the platform, not that the developer signed with their personal key.

Atlassian notes that system signing is **disabled by default** and **independent** of requiring signatures on external pushes. Confirm availability and plan eligibility on your workspace at implementation time.

### 11.3. Verifying the System Public GPG Key

Atlassian publishes the workspace system public key endpoint:

```text
https://api.bitbucket.org/2.0/workspaces/{workspace}/settings/gpg/public-key/
```

Admins or authorized verifiers can download the **public key** from the official source to verify Bitbucket-signed commits locally. **Public keys are not secrets**; do not confuse with system private keys.

### 11.4. An Easily Overlooked Merge Strategy Restriction

Per Signed system commits documentation, when enabling both:

- **Automatically sign commits made through Bitbucket**, and
- **Require verified signature on all commits pushed from outside Bitbucket**

the **`Rebase Fast-Forward`** and **`Rebase merge`** strategies **are not supported**.

Before workspace-wide rollout, inspect **Repository settings → Pull request/merge settings** and agree on a supported merge strategy rather than silently changing how teams manage history. With squash/rebase/merge commits, always verify whether the resulting destination commit carries a signature and avoid conflating commit author with system signer.

## 12. Impact on Pushes, PRs, Merges, and Releases

### 12.1. Enforced at Push, Not Just at PR Merge

Suppose a feature branch has this history:

```text
main:     A---B
               \
feature:        C1(signed)---C2(unsigned)---C3(signed)
```

When Verified enforcement is active at repo/project/workspace level, pushing the feature branch containing unsigned C2 will **fail**; signing only C3 does not pass.

**You cannot "mark C2 as signed" without changing the Git object:** signatures are part of commit data, so signing an unsigned commit creates a **new commit object**, changing its SHA and all descendant SHAs. If the branch is shared, coordinate with teammates before rewriting history.

### 12.2. Historical Commits Are Not Retroactively Resigned or Rewritten

Enabling enforcement on an existing repo leaves **pre-existing commits** untouched in Git history. That **does not prove every historical commit is signed**. The policy evaluates new commits arriving on subsequent pushes within Bitbucket's enforcement scope.

Never run scripts rewriting a repository's **entire history** just to turn old commits into signed ones: it changes all commit hashes, breaking tags/releases, PR links, and teammates' local clones. Standardizing old history requires a dedicated maintenance project, risk review, and special approval.

### 12.3. Git Signed Tags Do Not Replace Commit Signing

```bash
# Sign a release tag with GPG:
git tag -s v1.4.0 -m "Release v1.4.0"

# Verify tag:
git tag -v v1.4.0
```

A signed tag authenticates the **tag object**, not preceding commits. Enforcing "commits must have a verified signature" cannot be satisfied merely by signing `v1.4.0`. Signed container image tags likewise belong to a separate layer in the software supply chain.

### 12.4. PRs, Branch Permissions, Merge Checks, and CI/CD Remain Essential

- **Branch restrictions** govern who can push/merge into target branches.
- **PR code reviews** evaluate correctness, scope, and quality.
- **Merge checks** verify approvals, tasks, and build status; merge enforcement varies by plan.
- **Pipelines** execute unit tests, security scans, dependency checks, and release steps.
- **Signed-commit enforcement** verifies approved signature provenance **at push receipt**.
- **Deployment permissions** govern who deploys to staging/production.

These layers complement one another. A Verified commit **does not grant merge permission**; a PR with two approvals **does not make an unsigned commit signed**.

## 13. Impact on Bots, CI, and Git Clients

### 13.1. Identifying Which Automation Actually Creates Commits

Not every pipeline needs a signing key. If Pipelines only **checks out, tests, and builds**, no new commits are created. However, these automations can generate and push commits:

- Dependency update bots or automated version bumps.
- Release/version plugins creating commits/tags.
- Auto-formatters committing directly to branches.
- Synchronization/mirroring jobs creating commits.
- CI jobs updating config files, lockfiles, or docs.

Once enforcement is enabled, **commits pushed by bots must also be Verified**. Bots need dedicated managed signing keys, public keys registered to valid bot identities, and consistent `user.email` values.

### 13.2. Never Put Private Signing Keys into YAML

For bots that legitimately create commits:

1. Use a **service identity** separate from human accounts.
2. Create a **dedicated bot signing key**, never reusing a developer's personal key.
3. Store the private key in a secret manager/KMS or approved provisioning mechanism; never commit to Git.
4. Restrict bot permissions to minimal repos/branches and prevent self-escalation.
5. Design key lifecycle: generation, rotation, revocation, monitoring, and fingerprint logging.
6. Verify the signed commit after the bot pushes; do not check only the exit code.
7. Prevent untrusted PR code from reading commit-signing or deployment secrets.

**Never** print private keys to logs, upload them as artifacts, or paste `GPG_PRIVATE_KEY` directly in `bitbucket-pipelines.yml`. A bot's signing key is a sensitive asset; if leaked, an attacker can forge bot commits wherever policy trusts that key.

### 13.3. GUI Clients and IDEs

Sourcetree, IntelliJ IDEA, VS Code, and other Git GUIs vary in signing support by version and how they invoke Git. When enabling policy:

- Verify the GUI uses the exact same **Git executable, signing key, and agent** tested in the terminal.
- Inspect a test commit with `git log --show-signature`, push to the lab, and confirm Verified.
- If a GUI creates unsigned commits, enable signing in GUI/Git settings or use the CLI for policy-governed commits.
- Never turn off enforcement just to "keep the GUI convenient" without admin discussion.

Atlassian specifies GPG/SSH signature verification bounds for CLI-pushed commits. With GUI clients, verify **actual results on Bitbucket** rather than assuming full support from a "Sign commit" checkbox.

## 14. Phased Policy Rollout Across an Organization

### 14.1. Phase 1 — Discovery and Readiness Assessment

Build an inventory covering:

| Subject | Information to Verify |
| --- | --- |
| Developers | OS/Git/GPG/SSH versions, signing method, public keys, emails |
| Repositories | Owners, branch restrictions, merge strategies, fork/PR flows |
| Workspace/projects | Premium plan, feature rollout, admins, and inherited policies |
| Bots | Service accounts, Write-access repos, jobs creating commits |
| CI runners | Secrets/keys, script origins, and who can edit YAML |
| Support | Key onboarding, push-rejection triage, rotate/revoke runbooks |
| Audit | Config change logs, reviewers, PRs, and Verified evidence |

Help developers lacking valid keys **before** turning on enforcement. Also plan for new laptops, lost keys, revoked keys, and email changes after account renames.

### 14.2. Phase 2 — Voluntary Signing and Verification

1. Pick a lab repository.
2. Each developer configures Git/GPG or Git/SSH.
3. Create signed commits on a lab branch and push.
4. Confirm **Verified** in the Bitbucket UI.
5. Run builds/tests and open a PR following current workflow.
6. Test bots in sandbox; track signer/agent/email errors.
7. Document OS or IDE incompatibilities.

Only after key workflows run cleanly should you move to enforcement.

### 14.3. Phase 3 — Pilot Enforcement at Narrow Scope

1. Admin enables the requirement on the **lab repository** (Premium).
2. Push a validly signed commit; confirm acceptance.
3. Attempt pushing an unsigned commit to an authorized lab branch; confirm push **rejection**.
4. Record error responses and remediation steps.
5. Test web merges, web file edits, and system-signed commits if applicable.
6. Check whether bots or release automations need adjustments.
7. Expand to project/workspace scope only with solid evidence and an accountable owner.

### 14.4. Phase 4 — Expansion and Monitoring

- Announce effective dates, scope, and signing instructions.
- Enable project/workspace policies after confirming Premium plan and UI support.
- Monitor push rejection rates, key rotations, Unverified commits, and release incidents.
- Maintain onboarding runbooks for new developers and bots.
- Audit higher-level policies periodically to catch unintended changes.
- In a severe outage, admins assess rolling back the **setting at the level applied**. Never delete policies hastily or force-push shared history merely to restore velocity.

## 15. Troubleshooting Signing or Pushing Failures

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Bitbucket displays **No Signature** | Commit created with `commit.gpgsign` off and without `-S` | Create a new signed commit on lab branch; cannot label manually |
| Signed yet **Unverified** | Public key not added to Bitbucket | Register public GPG/SSH key on the right account |
| Local verify passes yet Bitbucket Unverified | Key/commit email mismatches Bitbucket account or differing trust | Check `user.email`, UID, and registered public key |
| `gpg: command not found` | GPG not installed or wrong `gpg.program` | Install GnuPG from trusted source, verify PATH |
| `gpg failed to sign the data` | Pinentry/agent/TTY issue, missing private key, expired key | Inspect `gpg --list-secret-keys`, passphrase, `GPG_TTY` |
| SSH `error: gpg.ssh.allowedSignersFile needs to be configured` | Local `allowed_signers` missing | Create file with trusted public keys/emails; set `gpg.ssh.allowedSignersFile` |
| SSH signing fails on older Git | Git older than supported version or wrong format | Use Git 2.34+, `gpg.format ssh`, check SSH agent |
| `No private key found` | Wrong `user.signingkey` or agent lacks key | Check key pair and agent; never paste private keys into logs |
| `git commit -s` yet push still rejected | `-s` only adds `Signed-off-by` | Use `git commit -S` with configured signing key |
| Only tip commit signed; multi-commit push rejected | An earlier new parent commit is not Verified | Inspect full commit range pushed; update branch carefully |
| Created signed tag yet unsigned commit rejected | Tag signature does not replace commit signature | Sign the **commits** being pushed |
| Policy enabled, bot commits rejected | Bot lacks valid signing key/identity | Provision dedicated bot signing identity; protect private key |
| Repo lacks enforcement checkbox | Not on Premium, lacks Admin, or rollout incomplete | Check plan, permissions, and contact Atlassian if needed |
| Cannot disable requirement at repo level | Rule inherited from project/workspace | Inspect parent policies; contact appropriate admin |
| Browser merge commit blocked | System signing off or unsupported merge strategy | Check workspace signed system commits and merge settings |
| `Rebase Fast-Forward`/`Rebase merge` unavailable | Combination of system signing + external signed enforcement | Choose a compatible merge strategy per docs |
| CI check passes yet unsigned push still rejected | CI does not replace server-side verified-signature enforcement | Fix signing before pushing; do not edit YAML tests to dodge policy |
| User with Write gets push rejected | Write permission does not override signature policy | Verify commits and signing key; do not grant Admin |
| Suspected compromised signing key | Private key compromise | Revoke key per procedure, rotate key, audit related commits |

**Effective triage workflow:** (1) At what level is enforcement active? → (2) Which SHAs are in the push? → (3) Does `gpgsig` exist? → (4) What does local verification report? → (5) What is the Bitbucket status (Verified/Unverified)? → (6) Do public key/email/agent match? → (7) Are bot/merge/system-generated commits involved?

### 15.1. Fixing an Existing Local Unsigned Commit

If you only created **one last unpushed commit**, you can re-sign it via:

```bash
# ONLY on a personal unshared branch after checking status:
git status
git commit --amend -S --no-edit
git verify-commit HEAD
```

**Note:** `--amend` creates a **new commit SHA**. For multiple commits or shared branches, do not blindly run mass `rebase --exec` or `filter-repo`. Plan per-commit fixes, notify teammates, verify signed results, re-run tests, and use `--force-with-lease` **only when policy permits**. Never rewrite `main` or published release tags.

## 16. Safe Practical Lab: Discovering and Testing Policy on a Lab Repo

### 16.1. Context and Requirements

The team has a sandbox repository `nhom-san-pham/signed-commits-lab`, branch `feature/signed-commit-lab`. You hold Write on the lab branch; an admin enables repository-level enforcement only if **the Premium plan and organization allow it**. Never alter production workspaces or projects to practice.

### 16.2. Part A — Survey Existing Configuration (Read-Only)

1. Check `git --version`; if using SSH signing, Git 2.34+ is required.
2. Check `git config --get user.email` and `git config --get commit.gpgsign`.
3. View your account's public GPG/SSH keys in Bitbucket.
4. Ask an admin about the plan and whether signed-commit policy applies at repository, project, or workspace level.
5. Inspect the lab repo's merge strategy and the status of `Automatically sign commits made through Bitbucket`.
6. Record findings **without** printing private keys, passphrases, or tokens.

### 16.3. Part B — Create a New Signed Commit

1. Choose **GPG or SSH** based on organizationally approved tools.
2. Register your own public key on Bitbucket.
3. Configure `user.signingkey`, `gpg.format`, and `commit.gpgsign` solely for the lab repo.
4. Make a small edit to README on the lab branch.
5. Stage and commit via `git commit -S -m "SEC-142 Verify signed commit"`.
6. Run `git log -1 --show-signature` and `git verify-commit HEAD`.
7. When authorized to push, push to the lab branch; open the Bitbucket commit view and confirm **Verified**.
8. Open a lab PR so a reviewer confirms build/PR status; do not merge into protected `main` without authorization.

### 16.4. Part C — Test Unsigned Push Rejection (Only When Approved)

**Only an admin with Premium rights may modify enforcement.** Learners must not enable it on production.

1. Admin enables **Require all commits to have a verified signature** on the lab repo.
2. On a separate lab branch, intentionally create a **test unsigned commit** and record its SHA; include no secrets or real work code.
3. Attempt to push with lab rights; expect the server to **reject** it because the commit lacks a verified signature.
4. Do not use `--force` or disable the policy to "get through."
5. On the unshared lab branch, run `git commit --amend -S --no-edit` to produce a new signed commit; verify locally and push again.
6. View Bitbucket commit details; confirm the new SHA shows Verified and signature policy is enforced at push time.
7. Restore lab settings per admin decision and file the report; do not touch policies at higher levels.

To create an unsigned commit **locally** in the lab without changing machine-wide `commit.gpgsign`, you can run:

```bash
# ONLY on a new lab branch with a staged lab change:
git -c commit.gpgsign=false commit -m "SEC-142 Intentionally unsigned lab commit"

# Inspect, and push ONLY if admin confirms this is a policy test:
git log -1 --show-signature
```

### 16.5. Part D — Test Bitbucket-Generated Commits

If the workspace admin enabled **Automatically sign commits made through Bitbucket**, in the lab repo:

- Try editing a lab file via the Bitbucket web UI (if policy permits).
- Or merge a lab PR using a supported merge strategy.
- Verify the resulting commit carries a verified **Bitbucket system** signature.
- Compare the commit `author` with the system key signer; never confuse system signatures with personal signatures.
- If the repo relies on restricted rebase strategies, stop and consult the admin instead of changing production settings.

### 16.6. Result Table to Collect

| Field | What to Record |
| --- | --- |
| Lab workspace/project/repo | Authorized resource names |
| Plan/features | Premium? Are repository/project/workspace enforcement options visible? |
| Policy editor | Admin role and approver |
| Signing method | GPG or SSH, Git/GPG versions |
| Public key | Fingerprint/non-sensitive identifier; **never record private key** |
| Commit | Full SHA, author/committer email, status |
| Verified in Bitbucket | Verified/Unverified/No Signature |
| Unsigned push test | Rejected or not applicable, reason |
| Signed push test | Result and commit SHA |
| System signing test | Unused/tested, commit origin |
| PR/build policy | Approvals, merge checks, CI |
| Security/rollback | Key lifecycle, recovery steps if signer breaks |
| Conclusion | Policy behavior, actual limits, gaps to address |

## 17. Self-Assessment Questions

1. Why is a Git commit's author name/email insufficient to prove identity?
2. What does a `Verified` signature prove, and what does it not prove?
3. How does `git commit -S` differ from `git commit -s`?
4. Does a signed Git tag automatically make all tagged commits signed?
5. Where must public signing keys and private signing keys be stored?
6. Why can local `git verify-commit` succeed while Bitbucket still displays Unverified?
7. What is the minimum Git version supporting SSH signing?
8. What is `gpg.ssh.allowedSignersFile` used for?
9. What plan and permission are needed for repository-level Require signed commits?
10. How do project-level and workspace-level enforcement affect child repos?
11. When does Bitbucket reject an unsigned commit: at `git commit`, `git push`, or only at PR merge?
12. Are historical commits modified or deleted when enabling a signing requirement?
13. Why isn't signing only the tip commit sufficient if a push contains multiple new commits?
14. What are **signed system commits** and how do they differ from developer signatures?
15. Why can enabling system signing alongside external signed-commit requirements affect `Rebase merge`?
16. If CI does not create new commits, does it need a private signing key?
17. Why do bots need dedicated signing identities instead of reusing a developer's key?
18. If a workspace lacks Premium, which steps can still be practiced safely?
19. If a developer loses their key, how should it be handled instead of disabling enforcement broadly?
20. How do signed commits, branch restrictions, merge checks, and deployment permissions protect different layers?

## 18. Completion Checklist

- [ ] I distinguish commit metadata, GPG/SSH signatures, and Bitbucket access permissions.
- [ ] I understand the difference between Verified, Unverified, and No Signature.
- [ ] I do not confuse `-S` with `-s` or Git tag signatures with commit signatures.
- [ ] I can install/configure GPG or SSH signing appropriate for my Git/OS.
- [ ] I manage public/private keys in the right places and never expose private keys.
- [ ] I can enable `commit.gpgsign` for a lab repository and sign new commits.
- [ ] I know how to inspect `git log --show-signature` and check status on Bitbucket.
- [ ] I understand required-signature enforcement is provided on Bitbucket Cloud Premium.
- [ ] I know where repository, project, and workspace settings live for authorized admins.
- [ ] I understand project/workspace policies inherit downward to child repositories.
- [ ] I know enforcement occurs at **push**, not as a replacement for PR merge checks.
- [ ] I know historical commits are not automatically altered when enabling the rule.
- [ ] I know signed system commits is a separate setting and how to recognize system signers.
- [ ] I remember the `Rebase Fast-Forward`/`Rebase merge` restriction when combining options.
- [ ] I know how to govern commit-creating bots/CI, signing key lifecycles, and least privilege.
- [ ] I can diagnose GPG agent, SSH `allowed_signers`, and email/key mismatch errors.
- [ ] I will not rewrite shared branches or force-push just to fix signatures without approval.
- [ ] I tested signed/unsigned commits in a lab repository where plan/permissions permitted.
- [ ] I still combine code review, build checks, secret scanning, and branch permissions with commit signing.
- [ ] I can record audit evidence: Git SHA, key fingerprint, Bitbucket Verified status, and who changed policies.

**Conclusion:** Git signatures bind **a specific commit** to a Bitbucket-verified key. However, **voluntary signing**, **requiring Verified at push**, and **Bitbucket signing system-generated commits** are **three separate mechanisms**. To enforce strict requirements as entitled, teams need **Premium**, proper admin rights, GPG/SSH key onboarding, and controlled rollouts across repositories/projects/workspaces. Combined with branch restrictions, PR reviews, merge checks, and CI/CD, signed-commit policies strengthen traceability without replacing other security layers.

## Official References

- [Require signed commits for a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits)
- [Require signed commits for a project — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/)
- [Signed system commits and requiring signed commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/)
- [Use GPG keys to sign commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/)
- [Use SSH keys to sign commits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/)
- [Troubleshooting common Bitbucket Cloud GPG issues — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-common-bitbucket-cloud-gpg-key-issues-to-use-signed-commits/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Set up and use custom merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Secure code at scale: system signed commits and project/workspace enforcement — Atlassian Blog, 19/11/2026](https://www.atlassian.com/blog/bitbucket/secure-code-at-scale-with-system-signed-commits-and-project-workspace-level-enforcement)
- [Git configuration: commit.gpgSign and signing keys — Git Documentation](https://git-scm.com/docs/git-config)
- [Git commit: signing a commit — Git Documentation](https://git-scm.com/docs/git-commit)
- [Git verify-commit — Git Documentation](https://git-scm.com/docs/git-verify-commit)
