# Signing Commits with GPG or SSH and Verifying Verification Badges

## 1. Objectives, Scope, and Practical Scenario

In **Bitbucket Cloud**, multiple teammates collaborate on a Git repository: creating branches, committing, opening pull requests (PRs), reviewing code, running Bitbucket Pipelines, and merging to release. A commit showing `Author: Linh <linh@example.com>` does not prove **Linh actually signed off on that content**: Git author names and emails are metadata anyone can configure locally.

**Git commit signing** lets a private-key holder use **GPG/OpenPGP** or **SSH** to generate a cryptographic signature over commit contents. Recipients verify the signature against a **public key** and corresponding trust policy. Bitbucket Cloud can display **Verified**, **Unverified**, or **No Signature** on commits according to the platform's verification rules. This helps detect commits lacking valid signatures, yet it **does not replace** access control, private-key protection, code review, merge checks, or CI tests.

This lesson belongs to the **Security** chapter of the **COLLABORATION_BITBUCKET** module: collaborating across workspaces/repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners, alongside team change and release governance.

After completing this lesson, you will be able to:

1. Explain **what** commit signatures protect and what they cannot prove about who wrote the code.
2. Distinguish **Git author/committer**, **the account that pushed**, **the key used to sign**, and **who approved the PR**.
3. Set up **GPG signing**: generate a key, add the **public key** to Bitbucket, configure Git, sign a commit, and verify it.
4. Set up **SSH signing** with Git **2.34 or newer**: personal key, `gpg.format ssh`, `user.signingkey`, and `allowedSignersFile`.
5. Inspect signatures using `git log --show-signature`, `git verify-commit`, and observe statuses on the Bitbucket commit page.
6. Distinguish **Verified**, **Unverified**, and **No Signature**, understanding why local verification and Bitbucket UI may disagree.
7. Understand the scope limit of signed commits **created via CLI**, the impact of **web edits/merge strategies**, and **signed system commits**.
8. Understand Bitbucket Cloud **Premium**'s **Require verified signature on pushed commits** option at workspace/project/repository levels.
9. Handle signing keys across machine migrations, email changes, branch switches, rebase/cherry-pick, CI/bots, and lost/compromised keys.
10. Practice in a test repository, capturing **commit SHA + signature type + local/UI results** without sharing private keys.

> **Scope:** UI steps apply to **Bitbucket Cloud** per Atlassian documentation and should not be copied verbatim to Bitbucket Data Center. Sample names, emails, and paths are fictional; substitute your own verified account. Never create/push commits to production repositories or modify Premium policies without proper authorization and approval. Exercises can be completed solely in a **local Git repository**—record `NOT RUN` for Bitbucket UI verification if no lab repo is available.

## 2. What Is a Commit Signature Actually?

### 2.1. Path from Commit to Verification Badge

~~~mermaid
flowchart TD
    WORK["Git staged changes"] --> COMMIT["Create Git commit with author, committer, tree, parents, message"]
    KEY["Local private GPG / SSH signing key"] --> SIGN["Sign commit payload"]
    COMMIT --> SIGN
    SIGN --> OBJECT["Commit object containing signature + matching SHA"]
    OBJECT --> PUSH["git push to Bitbucket Cloud"]
    PUB["Public key linked to Bitbucket account"] --> CHECK["Bitbucket verifies signature, key, email, and status"]
    PUSH --> CHECK
    CHECK --> RESULT{"Outcome"}
    RESULT --> VERIFIED["Verified"]
    RESULT --> UNVERIFIED["Unverified"]
    RESULT --> UNSIGNED["No Signature"]
~~~

**Principle:** The private key on the **signer's device** creates the signature; the public key lets others verify it. Altering any signed data—file contents, commit metadata, message, or parents—invalidates the signature; Git must normally **create a new commit object and re-sign it**.

A signature binds to a **specific commit object**, not a blanket claim that "all code on this branch is safe." When a branch advances to a new commit, verify the **exact SHA** and all required commits.

### 2.2. What Signatures Prove vs. Do Not Prove

| Claim | How a Valid Signature Helps | What Must Be Verified Separately |
| --- | --- | --- |
| **Commit integrity** | Confirms signed commit data was not altered relative to the signature. | Repository history and source SHA reviewed/deployed. |
| **Signing key control** | Shows a user/process with access to the private key signed it. | Who controls the key? Was the key stolen or shared? |
| **Bitbucket account linkage** | Platform matches public key, email, and account to show Verified. | Email/account verification, offboarding, and key lifecycle. |
| **True code author** | Cannot conclude solely from signature. | Reviews, Git audit, committers, and team process. |
| **Code has no security flaws** | **Not proven.** | Static/dynamic tests, dependency scanning, reviewers. |
| **Authorized merger approved** | **Not proven.** | PR approvals and merge checks. |
| **Production artifact accuracy** | **Not proven.** | Artifact provenance, build job/SHA, deployment records. |

**Key takeaway:** "Verified" means the signature satisfies platform rules for **that commit**, not that Bitbucket or an AI reviewed the code and found it correct or safe.

### 2.3. Git Commit, Tag, Push, and SSH Authentication Are Four Separate Actions

| Activity | Mechanism | Example |
| --- | --- | --- |
| **Create commit** | Git records author/committer and snapshot. | `git commit -m "..."`. |
| **Sign commit** | Git invokes OpenPGP or SSH signing tool. | `git commit -S -m "..."`. |
| **Authenticate push** | SSH auth key or HTTPS credential proves remote access rights. | `git push origin feature/x`. |
| **Sign tag** | Annotated tag carries its own signature. | `git tag -s v1.2.0 -m "..."`. |

Someone can **push over HTTPS** while **signing commits with an SSH key**. Conversely, pushing over `git@...` **does not mean commits are signed**. A repository **read-only SSH access key for automation** is also not proof of a reviewing developer's identity.

Sources: [Atlassian — Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/), [Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git — git-commit](https://git-scm.com/docs/git-commit).

## 3. Four Distinct Identities to Inspect During an Investigation

### 3.1. Author, Committer, Pusher, Signer

Suppose a commit contains:

~~~text
Author:    Lan <lan@example.com>
Committer: Minh <minh@example.com>
Pushed by: ci-publisher (identity authenticated by Bitbucket on push)
Signed by: Key fingerprint ABCD... (linked to an account)
Reviewed by: Alice (PR approval)
~~~

These fields **do not have to match the same person**:

- **Author:** recorded creator of the change, configurable via Git metadata; not used to authenticate `git push`.
- **Committer:** person/process that created the current commit object; during rebase/cherry-pick, often differs from the original author.
- **Pusher:** identity authenticated by the remote host for the push operation. SSH/HTTPS credentials and branch restrictions act here.
- **Signer:** private key used to generate the signature. May belong to a human, bot, or service.
- **Reviewer:** person permitted to approve/reject the PR after reviewing diffs and tests; cannot be inferred from the commit signature.

Bitbucket can map author emails to displayed user accounts, yet **email metadata is not authentication**. A commit reading "Author = colleague" is not proof that colleague created or approved it. **During audits, capture SHA, signature/key identity, push event, PR approvals, and build records.**

### 3.2. Configuring Matching Identity and Email

In a lab repo, use an **email already verified on your Bitbucket account**:

~~~bash
git config --local user.name "Nguyen Lan"
git config --local user.email "lan@example.com"
git config --local --get user.name
git config --local --get user.email
~~~

`--local` limits configuration to the current repository. When juggling multiple accounts or workspaces, this avoids accidentally signing with Company A's email while committing for Account B.

**Never use fake emails in real environments.** Emails in this lesson are placeholders; use an email actively recognized/verified by Bitbucket under current account rules. Aliases may exist; verify the right account and workspace policy.

### 3.3. Permission Matrix to Avoid Misinterpreting "Verified"

| Situation | Can Signature Be Verified? | Allowed to Merge? |
| --- | --- | --- |
| Developer signs validly yet PR unit tests fail | **Yes.** | Per policy: **no** while required checks fail. |
| Reviewer approves PR yet commit is unsigned | **Not signed.** | Blocked if repo/project/workspace requires verified signatures on push. |
| Bot signs using bot's own signing key | Possible, if key/account matches. | Bot does not automatically become an authorized human reviewer. |
| Attacker steals a valid private key | Can produce an apparently valid signature. | Revoke key, investigate IAM/account and audit logs—do not trust the badge blindly. |
| Commit created by Bitbucket system with system signing enabled | Can be signed by Bitbucket and appear Verified. | Still check PR merge/approval/provenance. |

## 4. Choosing GPG or SSH for Commit Signing?

| Criterion | **GPG/OpenPGP** | **SSH Signing** |
| --- | --- | --- |
| Underlying tools | `gpg`/GnuPG, Git. | `ssh-keygen`/OpenSSH, Git **≥ 2.34**. |
| Signing keys | OpenPGP secret key + public key. | SSH private key + public key (e.g., Ed25519). |
| Git config | `gpg.format openpgp`, `user.signingkey` fingerprint/ID. | `gpg.format ssh`, `user.signingkey` path to public key/agent. |
| Bitbucket public key setup | **Personal Bitbucket settings → GPG keys**. | SSH public key in **Personal settings/SSH keys**, per personal key docs. |
| Local verification | GPG trust/keyring, `git verify-commit`. | `gpg.ssh.allowedSignersFile` and `git verify-commit`/`git log --show-signature`. |
| Key management | GPG expiry, subkeys, agent, passphrase. | SSH agent, `allowed_signers`, optional revocation KRL. |
| Best fit | Teams already using OpenPGP for artifacts/tags. | Teams on modern OpenSSH wanting fewer tools. |
| Does not replace | Does not replace reviewers/merge checks. | Does not replace SSH push rights or reviewers/merge checks. |

**You only need to pick one method** for the lab. Do not set `gpg.format ssh` while expecting Git to use an OpenPGP GPG key ID. Switching methods requires changing **both format and signing key**.

Bitbucket Cloud supports both GPG and SSH commit signing. Per Atlassian guidance, **user signatures on commits created/pushed via the Git CLI** are the direct verification scope of both methods. For commits created via web UI or merge strategies, see the **signed system commits** section; do not assume all web commits are unsigned across all workspaces/configurations.

Sources: [Atlassian — GPG signing](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/), [SSH signing](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git — git-config](https://git-scm.com/docs/git-config).

## 5. Preparing the Environment and Checking Git Config

### 5.1. Prerequisites Before Signing

1. A **Bitbucket Cloud** account with an email verified per account policy.
2. Git CLI and write permission on a **lab repository** if viewing Verified badges remotely.
3. For **SSH signing**, Git **2.34 or newer** and OpenSSH with `ssh-keygen`; for **GPG signing**, `gpg` and an OS-appropriate agent/pinentry.
4. Generate signing keys only on an **authorized, controlled machine or hardware token**.
5. Protect private keys with a passphrase/keychain; never commit key files to Git.
6. Ensure the lab repository does not share production rules where test pushes could disrupt teammates.
7. If **Require verified signature** is enabled, expect unsigned pushes to be rejected.

### 5.2. Inspecting Existing Config Before Making Changes

~~~bash
git --version
git status --short
git config --show-origin --get user.name
git config --show-origin --get user.email
git config --show-origin --get gpg.format
git config --show-origin --get user.signingkey
git config --show-origin --get commit.gpgsign
~~~

Some `git config --get` calls **return exit code 1 when unset**; that is not an error by default. `--show-origin` reveals whether a setting comes from **system/global/local/worktree**. Avoid overwriting global config used across multiple companies/repos when practicing in a lab.

### 5.3. Do Not Confuse Commit Config with Remote Authentication

~~~bash
git remote -v
git config --local user.email "lan@example.com"
~~~

The `https://...` or `git@...` remote controls **push/clone transport**. `user.email` and `user.signingkey` control metadata/keys when **creating commits**. A passing `ssh -T git@bitbucket.org` (for SSH transport) **does not prove commit signing works**.

## 6. Option A — Creating and Using a GPG Signing Key

### 6.1. Checking and Generating an OpenPGP Key

Example run on an **authorized personal/lab machine**:

~~~bash
gpg --version
gpg --list-secret-keys --keyid-format LONG

# Run only if no approved signing key exists yet:
gpg --full-generate-key
~~~

During key generation prompts:

- Choose an algorithm and key length aligned with organizational policy, preferring modern algorithms supported by Bitbucket and GnuPG.
- Use the **name/email matching your Bitbucket account**.
- Set a **strong passphrase**, reasonable expiration, and identify an approved recovery backup location.
- Never reuse another person's private GPG key or share secret subkeys for "convenience."

Afterward:

~~~bash
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint "lan@example.com"
~~~

Sample output (hypothetical):

~~~text
sec   ed25519/1122334455667788 [SC]
      0123456789ABCDEF0123456789ABCDEF11223344
uid   Nguyen Lan <lan@example.com>
~~~

`0123...3344` is a **dummy public-key fingerprint**, not a token or login credential. In real setup, use the **full fingerprint** printed by your own machine rather than strings from this guide.

### 6.2. Export Only the **Public Key** for Bitbucket

~~~bash
gpg --armor --export "0123456789ABCDEF0123456789ABCDEF11223344"
~~~

`--export` (never `--export-secret-keys`) outputs an ASCII-armored **public OpenPGP key**:

~~~text
-----BEGIN PGP PUBLIC KEY BLOCK-----
... public key material ...
-----END PGP PUBLIC KEY BLOCK-----
~~~

In Bitbucket:

1. Open **Settings → Personal Bitbucket settings**.
2. Go to **Security → GPG keys**.
3. Select **Add key** and assign an identifiable label if supported.
4. Paste the **entire public key** exported via `gpg --armor --export`.
5. Save and verify the key appears in the list.
6. Never paste a **private key** or output from `--export-secret-keys` into Bitbucket, PRs, Jira, or docs.

**Remember:** Registering a public key **does not automatically enable local commit signing**. You must still configure Git to select the key and sign commits.

### 6.3. Configuring Git to Sign with GPG

Inside the **target lab repository**:

~~~bash
git config --local user.name "Nguyen Lan"
git config --local user.email "lan@example.com"
git config --local gpg.format openpgp
git config --local user.signingkey "0123456789ABCDEF0123456789ABCDEF11223344"

# Either sign individual commits or enable by default in this repo:
git config --local commit.gpgsign true
git config --local --get user.signingkey
~~~

Replace the dummy fingerprint with your real GPG fingerprint. Setting `commit.gpgsign=true` tells Git to **attempt signing every commit** in that repo. If signing config is broken, commits fail instead of silently creating unsigned commits—a signal to fix the key/agent, not delete the security policy.

If Git reports it cannot find `gpg`, check the install path and `gpg.program` for your OS rather than copying a macOS path to Windows/Linux:

~~~bash
command -v gpg
git config --local gpg.program "$(command -v gpg)"
~~~

The `command -v` example assumes a Bash/zsh-like shell. On Windows PowerShell, locate `gpg.exe` via `Get-Command gpg` or Gpg4win docs; pinentry integration may also be needed. **Never copy Unix commands blindly into PowerShell.**

### 6.4. Signing a Commit and Verifying Locally

On a lab branch created from `main`:

~~~bash
git switch -c feature/LAB-501-gpg-signing
printf 'Learning signed commits\n' > signature-lab.txt
git add signature-lab.txt
git commit -S -m "docs: demonstrate signed commit with GPG"

git log -1 --show-signature
git verify-commit HEAD
git rev-parse HEAD
~~~

`-S` requests signing. For GPG, the agent may prompt for a passphrase. Never put passphrases into shell history, scripts, or `bitbucket-pipelines.yml`. `git verify-commit HEAD` checks the signature against your local GPG keyring/trust store; a local pass **does not guarantee** Bitbucket displays Verified if the public key isn't registered on the account or emails mismatch.

If the repo already has `feature/LAB-501-gpg-signing`, pick another lab branch name. These commands are **illustrative examples for authorized self-practice**; no commits were created while authoring this lesson.

Sources: [Atlassian — Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/) and [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit).

## 7. Option B — Signing Commits with an SSH Key

### 7.1. Version Requirements and Dedicated Keys

Git has supported **SSH commit signatures since Git 2.34**. You need OpenSSH and an SSH private/public key pair on an approved machine. Atlassian notes you can reuse **the SSH key used to authenticate to Bitbucket** for signing; however, teams enforcing separation of duties should use a **dedicated signing key** so rotation/revocation stays independent of Git login.

Check:

~~~bash
git --version
ssh -V
ssh-keygen -h 2>&1 | head -n 2
ls -al ~/.ssh
~~~

`ssh-keygen -h` is not a standardized version command across all OpenSSH builds; help/error output varies by OS. You simply need `ssh-keygen` available and **Git ≥ 2.34**. On Windows, use Git Bash or PowerShell syntax accordingly.

### 7.2. Generating an Ed25519 SSH Signing Key

In a POSIX shell or Git Bash, pick a **non-existent filename**:

~~~bash
ssh-keygen -t ed25519 \
  -C "lan@example.com" \
  -f "$HOME/.ssh/id_ed25519_bitbucket_signing"
~~~

When prompted, set a **strong passphrase**. Resulting files:

~~~text
~/.ssh/id_ed25519_bitbucket_signing      # PRIVATE: never share
~/.ssh/id_ed25519_bitbucket_signing.pub  # PUBLIC: safe to register
~~~

If your SSH client, keychain, or hardware token requires a different algorithm, use the approved configuration. Never downgrade to a policy-banned key type just to bypass an error.

### 7.3. Adding the SSH Public Key to Your Bitbucket Account

1. Inspect the public key:

~~~bash
cat "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
ssh-keygen -lf "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
~~~

2. Under **Personal Bitbucket settings → SSH keys** on the **signer's account**, select **Add key** per the current UI.
3. Paste the **public key** from the `.pub` file; never paste the private key, passphrase, or agent socket details.
4. Save and verify the key/fingerprint or label per policy.
5. If using a **different key** for SSH transport/cloning, maintain a separate `~/.ssh/config` entry. Signing and authentication serve distinct roles.

**Watch out for scope:** Adding a public key to **Repository access keys** or **Workspace SSH keys** for automated read/cloning **does not register it as the user's personal signing key**. For branch restrictions and pushes, Atlassian recommends personal keys for user attribution; distinguish them from non-user access keys.

### 7.4. Configuring Git for SSH Signing

In the lab repository, set:

~~~bash
git config --local user.name "Nguyen Lan"
git config --local user.email "lan@example.com"
git config --local gpg.format ssh
git config --local user.signingkey "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
git config --local commit.gpgsign true
~~~

This configures **`user.signingkey` pointing to the public key** per Git/Atlassian docs. To sign, the **matching private key** must reside on the host and be reachable via OpenSSH/`ssh-agent` as supported. Some setups point `user.signingkey` to the **private key path**, but referencing the `.pub` file + `ssh-agent` is typically cleaner and avoids mixing up public/private paths when inspecting Git config.

### 7.5. Loading the Private Key into `ssh-agent` When Needed

In a Unix/Git Bash environment with an active agent:

~~~bash
ssh-add "$HOME/.ssh/id_ed25519_bitbucket_signing"
ssh-add -l
~~~

If the agent is not running, start it per official OS or key-management docs (Windows OpenSSH agent, macOS Keychain, Git Bash agent). `ssh-add` takes the **private key file**, not `.pub`, for signing. When encrypted with a passphrase, the agent prompts to unlock it; **never print the passphrase**.

### 7.6. Registering `allowed_signers` for **Local** SSH Verification

This step is often overlooked. Local Git needs to know **which public keys are trusted for which principals** to evaluate an SSH signature.

In a POSIX shell:

~~~bash
mkdir -p "$HOME/.ssh"
printf '%s %s\n' \
  "lan@example.com" \
  "$(cat "$HOME/.ssh/id_ed25519_bitbucket_signing.pub")" \
  > "$HOME/.ssh/allowed_signers"

chmod 600 "$HOME/.ssh/allowed_signers"
git config --local gpg.ssh.allowedSignersFile "$HOME/.ssh/allowed_signers"
~~~

Each line follows the format:

~~~text
principal1@example.com ssh-ed25519 AAAAC3Nza... public-key-comment
~~~

**Important:**

- `allowed_signers` holds **public keys**, never private keys or access tokens.
- In the example, `lan@example.com` is the principal matching the trusted signer. Multiple verified principals/public keys can be listed per policy.
- **Adding a key to `allowed_signers` yourself does not prove real-world ownership**; verifiers must confirm fingerprints/owners out-of-band via trusted channels.
- Bitbucket runs **its own platform verification** and does not read your laptop's `allowed_signers` file. Thus local verification passing can still coincide with Bitbucket UI showing Unverified.
- For multi-person repos, admins can distribute a vetted allowed-signers trust store; never blindly trust an unreviewed `allowed_signers` file inside an arbitrary PR.

Git also supports `gpg.ssh.revocationFile` for revoked keys/KRLs and OpenSSH validity options inside `allowed_signers`; avoid creating overly permissive trust files for a simple lab.

### 7.7. Creating and Verifying an SSH-Signed Commit

~~~bash
git switch -c feature/LAB-502-ssh-signing
printf 'Learning SSH signed commits\n' > signature-lab.txt
git add signature-lab.txt
git commit -S -m "docs: demonstrate signed commit with SSH"

git log -1 --show-signature
git verify-commit HEAD
git rev-parse HEAD
~~~

On a machine with a properly configured `allowedSignersFile`, `git log --show-signature` typically displays **Good "git" signature** along with the principal and key. Without an allowed-signers trust mapping, Git may report no principal matched or untrusted signature **even though the commit object genuinely carries an SSH signature**.

If committing fails because the private key cannot be accessed, check `ssh-agent`, `ssh-add -l`, `user.signingkey`, and file permissions before retrying. Never set `commit.gpgsign=false` to bypass errors when policy requires verified signatures.

Sources: [Atlassian — Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git — git-config / allowedSignersFile](https://git-scm.com/docs/git-config), [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit).

## 8. Enabling Default Signing and Managing Multiple Accounts

### 8.1. Signing Individual Commits vs. All Commits

| Choice | Configuration | Best For |
| --- | --- | --- |
| **Sign explicitly when requested** | `git commit -S`. | Labs/teams transitioning. Easy to forget `-S`. |
| **Sign by default in one repo** | `git config --local commit.gpgsign true`. | Projects with clear key policies and CI checks. |
| **Sign by default machine-wide** | `git config --global commit.gpgsign true`. | Only when one identity/key fits all repos and is thoroughly tested. |
| **Sign release tags** | `git tag -s ...`. | Authenticating release milestones alongside commits. |

**Do not enable `--global` blindly:** Developers working across multiple accounts, keys, or employers can accidentally sign personal repos with a corporate key or vice versa. Prefer `--local` during training.

### 8.2. Switching from GPG to SSH or Vice Versa

From GPG to SSH in a repository:

~~~bash
git config --local gpg.format ssh
git config --local user.signingkey "$HOME/.ssh/id_ed25519_bitbucket_signing.pub"
git config --local gpg.ssh.allowedSignersFile "$HOME/.ssh/allowed_signers"
~~~

From SSH back to GPG:

~~~bash
git config --local gpg.format openpgp
git config --local user.signingkey "GPG_FINGERPRINT_FROM_YOUR_KEYRING"
~~~

These two blocks are **mutually exclusive alternatives**—do not run them back-to-back unless intentionally switching methods. `GPG_FINGERPRINT_FROM_YOUR_KEYRING` must be replaced with a real key, not used literally.

### 8.3. Multi-Level Configuration Precedence

~~~bash
git config --show-origin --get-regexp '^(user|gpg|commit)[.]'
git config --local --get gpg.format
git config --local --get user.signingkey
~~~

The first command outputs multiple configuration entries. It generally **does not print private key material**, yet avoid attaching full configs to public tickets if custom paths/settings reveal sensitive metadata. When `includeIf` or worktree config is active, inspect effective origins before concluding Git picked the wrong key.

### 8.4. Signing Release Tags

~~~bash
git tag -s v0.1.0 -m "Signed lab release v0.1.0"
git verify-tag v0.1.0
git show --show-signature --no-patch v0.1.0
~~~

`git tag -s` creates an **annotated signed tag**; **lightweight tags** (e.g., `git tag v0.1.0` without `-s`) carry no tag signature. A **signed tag** does not prove every commit in its history was also signed. If release policy requires both, verify **both the tag signature and the relevant commit range**.

Using `git verify-tag` with SSH signing requires compatible Git and an allowed-signers trust store. If a real release already published `v0.1.0`, **never overwrite or move an existing published tag** to re-run a lab.

Sources: [Git — git-tag](https://git-scm.com/docs/git-tag), [Git — git-verify-tag](https://git-scm.com/docs/git-verify-tag).

## 9. Verifying Signatures Locally: Having a Signature Differs from Being Trusted

### 9.1. Verifying Exact Commits by SHA

Safe **read-only** commands that neither create commits nor alter history:

~~~bash
git log -1 --show-signature
git log --show-signature --oneline -5
git verify-commit HEAD
git show --show-signature --no-patch HEAD
git rev-parse HEAD
~~~

**Never rely on `git log --oneline` alone to assume commits are signed**: that output typically shows only the subject and short SHA. For critical pipelines/reviews, record the **full SHA**, tool version, and verification outcome.

`git verify-commit` validates the signature embedded in the commit object, while **local trust store requirements depend on format**:

| Signing Method | Required for Local Verification | If Missing |
| --- | --- | --- |
| **GPG** | Public key in GPG keyring, with GnuPG trust/expiry/revocation checks. | Reports missing public key or unknown trust, even when signature exists. |
| **SSH** | Git ≥ 2.34 and `gpg.ssh.allowedSignersFile` pointing to trusted public key/principal. | Reports no principal matched or untrusted signature. |

A **PASS** on one laptop reflects only that laptop's trust store. Someone able to edit their own `allowed_signers` or import arbitrary keys into their keyring cannot use their own local check as **sole proof** for releases requiring independent approval.

### 9.2. Checking Whether a Commit Object Carries a Signature

~~~bash
git cat-file -p HEAD
~~~

A commit object may contain a `gpgsig` header (or equivalent structure) storing the signature. Yet **seeing `gpgsig` does not prove the signature is valid**: you must run `git verify-commit` or platform verification. Avoid pasting raw commit objects into public tickets if messages or metadata contain internal details.

Diagnostic examples:

~~~text
Case A: commit has no signature block
  → UNSIGNED; create a new signed commit if policy requires.

Case B: signature present, local public key missing
  → KEY/TRUST CONFIGURATION; do not jump to accusing spoofing.

Case C: signature present, tool reports bad signature
  → INVALID; investigate data/format/key/rewrite; never bypass.

Case D: local verify PASS yet Bitbucket shows Unverified
  → Possible key/account/email mismatch or key revoked on Bitbucket.
~~~

### 9.3. Checking a Commit Range Instead of Only HEAD

If a PR contains 5 commits, `git verify-commit HEAD` alone does not verify the 4 earlier commits. In a fully fetched repo:

~~~bash
git log --format='%H %s' origin/main..HEAD
git log --show-signature origin/main..HEAD
~~~

`origin/main..HEAD` illustrates **source commits absent from the destination branch in local Git history**. It is not guaranteed to capture "every commit to inspect" after rebases, target-branch updates, PR pipeline merge simulations, or unfetched base refs. Reviewers must obtain the **exact base/head SHAs** of the PR under review and refresh Git refs before concluding.

To automate `git verify-commit` across every SHA in a range:

~~~bash
# Use only when local GPG keyring or allowed_signers trust store is provisioned.
for sha in $(git rev-list origin/main..HEAD); do
  git verify-commit "$sha" || exit 1
done
~~~

This snippet is an **algorithmic illustration** for a lab POSIX shell with fetched refs, **not drop-in Bitbucket Pipelines YAML for every PR**. Production CI requires exact SHA ranges, merge-strategy awareness, a vetted trust store, and handling for system commits.

### 9.4. Distinguishing Commit Signatures from Tag Signatures

~~~bash
git verify-commit HEAD
git verify-tag v0.1.0
~~~

These verify **different Git objects**. A release can carry a valid signed tag pointing to an unsigned commit, or vice versa. If policy demands "verified release provenance," specify explicitly whether **signed commits, signed tags, build attestations, artifact checksums/signatures**, and human sign-off are required.

Sources: [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit), [git-verify-tag](https://git-scm.com/docs/git-verify-tag), and [Git — git-rev-list](https://git-scm.com/docs/git-rev-list).

## 10. Checking Verification Status in the Bitbucket Cloud UI

### 10.1. How to Check After Pushing

For a commit **created/signed locally and pushed from the CLI**:

1. Confirm `git verify-commit HEAD` passes on a machine with a proper trust store.
2. Run `git rev-parse HEAD` to record the full SHA.
3. Push the **authorized lab branch**:

~~~bash
git push -u origin feature/LAB-501-gpg-signing
~~~

4. Open the Bitbucket Cloud repository → **Commits** or the PR's **Commits** tab.
5. Locate the commit by **SHA** and open its details view.
6. Observe the **signature badge/status** shown by Bitbucket; if signer/key details appear, cross-check against the account and registered public key.
7. Record the **actual status** rather than only screenshotting the general PR overview. When the UI differs from expectations, review Bitbucket GPG/SSH signing docs and account email/key settings.

For the SSH lab, push `feature/LAB-502-ssh-signing` instead. Do not push the GPG branch name if you just switched the repo to SSH and never created that branch; each example is an **independent option**.

### 10.2. Three Signature Statuses

| Bitbucket Status | Meaning per Atlassian Docs | Action |
| --- | --- | --- |
| **Verified** | Signer/key trusted by platform and signature verified per rules. | Verify exact SHA, key type, PR review, and CI; do not treat as proof code is safe. |
| **Unverified** | Signature present, but Bitbucket could not verify successfully. | Check email/account mismatch, missing public key upload, or unsupported/invalid/revoked key. |
| **No Signature** | Commit has no recognized signature. | Check if created pre-signing, via web UI, or via merge strategy; check signed system commits. |

**For both GPG and SSH**, Atlassian cites common Unverified causes: **email mismatch**, **signing key not added to the Bitbucket account**, or **invalid/unsupported/deleted/revoked key**.

**No Signature does not always mean a developer "turned off signing":** Commits created prior to signing adoption, web UI edits, and certain merge strategies may lack user signatures. If **signed system commits** are enabled, Bitbucket may **apply a system signature** to commits it generates. Always distinguish **user signatures** from **platform system signatures**.

### 10.3. Verified Badge Does Not Replace Source Analysis

Suppose commit `A` is Verified, and the reviewer reads the code and approves. The developer then rebases, creating commit `B` (a new SHA). `A` may remain Verified, yet **does not prove `B` was signed or reviewed**. After a PR force push, verify:

~~~text
PR source SHA at review time: ...
Current PR source SHA: ...
Signer/status of current commits: ...
Required Pipelines build status on latest SHA: ...
Is reviewer approval still valid after changes: ...
Does merge policy actually block when conditions fail: ...
~~~

Teams must never use a Verified screenshot of `A` as evidence for a release built from `B`.

### 10.4. When Local Shows Verified but Bitbucket Shows Unverified

For **GPG**, the local machine may have imported the public key so `git verify-commit` passes, while Bitbucket does not yet associate that public key with an account. For **SSH**, local `allowed_signers` can trust a self-added key while Bitbucket requires its own public key/account/email mapping. Therefore:

1. Compare local and remote SHAs.
2. Check `git config user.email` and author/committer emails.
3. Verify the public key is uploaded to the **right personal Bitbucket account**.
4. Compare local and Bitbucket fingerprints, plus key status/expiry/revocation.
5. Confirm the commit actually carries a signature via `git verify-commit`/`git cat-file -p`.
6. Never "fix" it by granting admin or disabling required signed commits.

Sources: [Atlassian — GPG signature statuses](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/), [SSH signature statuses](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), and [Git commits from unknown users](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud/).

## 11. Signed System Commits: Commits Created by Bitbucket Itself

### 11.1. Why Are There "Bitbucket System" Signatures?

Bitbucket Cloud can create commits directly when:

- Merging a PR using a platform-side merge commit strategy.
- Editing a file directly in the web UI.
- Accepting a code suggestion in a PR comment.

When a workspace admin enables **Automatically sign commits made through Bitbucket**, Bitbucket signs these platform-generated commits using Bitbucket's **system GPG key**, allowing them to appear **Verified**. This **differs** from a developer's personal GPG/SSH key registered on their user account.

**Accurate interpretation:** A system-signed merge commit verifies **the commit was created by Bitbucket** under system rules—it does not prove the original code author signed every commit inside the PR.

### 11.2. Workspace Configuration When Permitted

Per Atlassian:

1. A **Workspace admin** opens **Workspace settings**.
2. Locates the **Signed commits** section.
3. Enables **Automatically sign commits made through Bitbucket** if available and required by team policy.
4. Saves via **Update workspace**.
5. Tests a web edit or merge **in a lab repo**, comparing the signature status against an actual system commit.

Never toggle settings on a company workspace solely for an exercise. If the UI/plan lacks the option, record **NOT RUN** and consult actual tenant entitlements/settings.

### 11.3. Verifying System Signatures Locally

Atlassian publishes an endpoint for the **Bitbucket workspace system GPG public key**:

~~~text
https://api.bitbucket.org/2.0/workspaces/{workspace}/settings/gpg/public-key/
~~~

Verifiers can fetch the public key from the official endpoint, confirm its fingerprint/issuer via trusted channels, and import it into a **managed GPG keyring** to verify system-signed commits locally. Never treat a public key downloaded from an untrusted URL or pasted in a PR comment as legitimate.

**There is no private key at this endpoint.** It serves solely the public key for verification, not a user GPG token.

### 11.4. Merge Strategy Interactions with Signature Policies

Atlassian notes a constraint when enabling **Automatically sign commits made through Bitbucket** alongside **Require verified signature on all commits pushed from outside Bitbucket**: the **Rebase Fast-Forward** and **Rebase merge** strategies are not supported in that documented configuration. Teams relying on rebasing for linear history must test in a lab repo and **align on a compatible merge strategy before enabling enforcement**.

Never alter `main` history or merge strategies silently just to pass a failing gate. Repository owners must decide how history rewrites, merge commits, and compliance requirements interact.

Source: [Atlassian — Signed system commits and requiring signed commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/).

## 12. Requiring Verified Signatures in Bitbucket Cloud Premium

### 12.1. Three Enforcement Scopes

Per current documentation, **Require verified signature for pushed commits** is a **Bitbucket Cloud Premium** feature configured by authorized admins. It can be applied at:

| Level | Admin Principal | Meaning |
| --- | --- | --- |
| **Workspace** | Workspace admin. | Enforces policy on commits pushed from outside Bitbucket across the workspace. |
| **Project** | Project admin. | Requires verified signatures for commits pushed into repos within the project. |
| **Repository** | Repository admin. | Requires verified signatures for commits pushed into a specific repository. |

**Check entitlements and overlapping policies** before making changes. A user may not see the option in the UI due to plan or role limitations. Do not assume Standard/Free workspaces offer the same server-side requirement as Premium.

### 12.2. Repository Configuration Steps

In a **lab repository** with valid Admin rights:

1. Open the repository → **Repository settings**.
2. Go to **General → Repository details → Advanced**.
3. Locate the **Signed commits** section.
4. Enable **Require all commits to have a verified signature** if approved.
5. Save and **test on a lab branch** with a validly GPG/SSH-signed commit.
6. Test a **simulated unsigned commit** on another local branch if permitted by admin; confirm the push is rejected by the remote.
7. Also check PR merges, web edits, bot commits, and signed system commits. Never enable enforcement without accounting for automated commit sources.

**Remember:** This policy checks **at push time**—it does not retroactively sign or delete **historical commits** already on the remote before enforcement was enabled. If a push contains multiple commits, every commit included in that push must comply, not just HEAD. A signed tip commit will not save unsigned commits preceding it in the same pushed history if evaluated by policy.

### 12.3. Example Response When a Push Is Blocked

~~~text
remote: Commit signature verification failed
! [remote rejected] feature/example -> feature/example (pre-receive hook declined)
error: failed to push some refs
~~~

**Interpreting the error accurately:** The branch may contain a commit that is **unsigned or whose signature Bitbucket could not verify**, rather than the pusher lacking Write permission. Always check commit history before blaming Git server/SSH transport issues.

### 12.4. Combining with Other Controls

| Control | What It Blocks | What It Does Not Block |
| --- | --- | --- |
| **Require verified signatures** | Pushed commits lacking a verified signature per policy. | Bugs, secrets, or bad logic inside validly signed commits. |
| **Branch restrictions** | Unauthorized pushes/merges on critical branches. | Authorized users signing poor-quality code. |
| **PR approvals / merge checks** | Merging without required reviews/tests/conditions. | Stolen private signing keys or already-leaked data. |
| **Pipelines CI/security scans** | Issues caught by configured tests/scanners. | Does not prove true authorship if signing identity is misused. |
| **Deployment permissions/IAM** | Unauthorized deployments and environment access. | Does not verify source SHA was signed if workflow skips checks. |

Never reduce commit signing to a **checkbox compliance ritual**. When teams use automated commits, design bot signing identities and compatible merge paths before turning on server-side enforcement.

Sources: [Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits), [Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/), [Signed system commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/).

## 13. Rebase, Amend, Cherry-Pick, and Merge: Which Commit Holds the Signature?

### 13.1. Git Rewrites Produce New Commit SHAs

~~~mermaid
flowchart LR
    B["main commit A"] --> X["Source B — signed"]
    X --> Y["Source C — signed"]
    B --> N["main D — update"]
    N --> BX["Rebase B' — new SHA"]
    BX --> CX["Rebase C' — new SHA"]
    X -. "recreate" .-> BX
    Y -. "recreate" .-> CX
~~~

The following operations can create **new commit objects**:

| Operation | Impact on SHA/Signature | Required Action |
| --- | --- | --- |
| `git commit --amend` | Creates a new commit replacing the old one; old signature cannot carry over to new content. | Re-sign per config/`-S` and verify the new SHA. |
| `git rebase` | Recreates commits, changing parent/committer/timestamp and SHA. | Ensure signing is enabled during rebase; verify every new commit. |
| `git cherry-pick` | Creates a new commit with the changes; author may stay, but committer/SHA change. | Sign the new commit; never assume source signature applies to the new object. |
| **Local merge commit** | Creates a new merge commit when not fast-forwarding. | Sign the merge commit per Git config/`git merge -S` if required by policy. |
| **Bitbucket web merge** | May create a system commit or rewrite depending on merge strategy. | Check signed system commits, workspace policy, and post-merge status. |
| **Squash merge** | Creates one combined commit distinct from individual PR commits. | Do not cite badges on original PR commits as proof the squash commit is signed. |
| **Fast-forward** | Advances the ref pointer to existing commits. | Original signatures remain on exact commit objects; verify each SHA as needed. |

Git provides signing flags across several commands, though behavior/options vary by version; check `git help commit`, `git help merge`, and `git help rebase` in your environment before automating.

### 13.2. Never Blindly Force-Push a Branch Under Review

If a signed-commit policy is enabled after a PR already holds unsigned commits, the developer may need to **recreate signed history**. This is a **history rewrite** carrying risks to review comments, clones, automations, and downstream branches.

Safe workflow:

1. Record PR ID, old source SHA, new target SHA, and impact scope.
2. Notify reviewers and anyone else working on the branch.
3. Create a backup branch/tag per policy; never rewrite production history without approval.
4. Re-sign commits in a **lab repo**/authorized branch under the right identity.
5. Verify **all new SHAs** locally and (if possible) in the Bitbucket UI.
6. If pushing a rewrite, use `--force-with-lease` per policy—never `--force` casually.
7. Re-open review and verify CI on the new SHA; never reuse stale approvals or screenshots.

**There is no standard Git command to "attach a signature to an old commit without changing its SHA."** Creating a newly signed commit produces a new object. Contrast this with **uploading your public key to your Bitbucket account**, which allows the platform to verify an already-existing signature without rewriting the commit.

### 13.3. Valid PR Commit Signatures Alone Do Not Validate a Release

Releases generally require an evidence chain:

~~~text
Developer local signing key
  ↓ Signed source commit SHA
Bitbucket PR + code review
  ↓ Approved merged revision
CI successful build on intended SHA
  ↓ Artifact digest / provenance (if used)
Release tag / deployment record
  ↓ Actual deployed version
~~~

If a branch merged yet CI built from a different SHA, signatures on source commits do not verify the released artifact. Reviewers must reconcile **merged source, build logs, artifact digests, and deployment environments** per team process.

Sources: [Git — git-rebase](https://git-scm.com/docs/git-rebase), [Git — git-cherry-pick](https://git-scm.com/docs/git-cherry-pick), [Atlassian — Signed system commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/).

## 14. CI, Bots, Runners, and Signing Key Governance

### 14.1. Never Share a Developer's Private Key with CI

A dangerous anti-pattern is exporting a maintainer's private GPG/SSH key into `bitbucket-pipelines.yml` or a secured variable accessible to PR steps. If an agent, runner, or script is altered—or a malicious dependency runs—**others can sign under the maintainer's identity** without logging into their Git account.

**Avoid:**

~~~text
- Using an employee's private GPG/SSH key as a shared credential across Pipeline steps.
- Putting private key contents into Git, PR descriptions, Jira, READMEs, or artifacts.
- Sharing one private signing key across CI bots, developers, and release maintainers.
- Printing passphrases, key material, or full environment dumps in CI logs.
- Stripping passphrases and granting workspace-wide repo access just so jobs "don't prompt."
- Running untrusted PR scripts on self-hosted runners holding production keys.
~~~

Marking a variable `Secured` in Pipelines **reduces accidental UI/log leakage**, yet **does not stop** scripts inside that step from misusing the injected secret. When automated signing is required, use a **dedicated service identity/signing key** with least privilege, branch/actor constraints, a secret manager or hardware-backed key, and a rotation/revocation workflow.

### 14.2. Assigning Bot Commits and System Commits

| Scenario | Design to Consider |
| --- | --- |
| Developer creates personal commit | GPG/SSH signing key belongs to **developer**, public key linked to their account. |
| Bot auto-commits docs from pipeline | Dedicated bot/service identity, minimal Git scopes, approved signing mechanism. |
| Bitbucket creates merge/web commit | **Signed system commits** if used by workspace; check strategy/entitlement compatibility. |
| Release tool creates tag | Managed release key, signed tag/verified commit, and approvals. |
| Runner builds PR code | **Verify only** commit signatures and run tests; never needs reviewers' private signing keys. |

Before automating commits from CI, ask: **Which job determines commit contents? Who can edit the YAML/scripts? Where does the key live and who revokes it?** A signed bot commit loses approval integrity if any developer can trigger scripts signing with the bot's key.

### 14.3. Verification in CI Never Needs Private Keys

**Principle:** Verification services check commits using **public keys and a trust store**, never private signing keys. For GPG, import owner-confirmed public keys into CI's GPG keyring; for SSH, use a managed `allowed_signers` file. If CI pulls public keys from **inside the unreviewed PR itself** without an external trust root, an attacker can add their own key and fake a PASS.

Pseudo-workflow:

~~~text
1. Retrieve source tip and base SHAs identified by Pipelines.
2. Fetch exact commits to inspect (default CI clones may be shallow).
3. Load public keys from an approved trust store.
4. Verify all commits within policy scope.
5. Fail if any commit is invalid/unsigned when required by policy.
6. Log inspected SHAs/statuses; never log private credentials.
7. Bind CI status to the exact tested revision.
8. Reviewer inspects Bitbucket UI and CI on the current SHA.
~~~

A pipeline calling only `git verify-commit HEAD` can miss unsigned ancestor commits or inspect a **synthetic merge commit** instead of the source tip during PR merge simulations. Always define the exact **commit set** covered by policy.

### 14.4. Illustrative Custom CI Local Trust-Store Check

Assuming an organization **already provides a CI image**, public-key trust store, and full Git refs:

~~~bash
# POSIX pseudocode: CI provisioned with a secure trust store.
git fetch origin main
BASE="$(git merge-base origin/main HEAD)"

for sha in $(git rev-list "$BASE"..HEAD); do
  echo "Checking commit $sha"
  git verify-commit "$sha" || exit 1
done
~~~

**Warning:** This is **not a complete config ready for all Bitbucket PR Pipelines**:

- Bitbucket PR steps may build a **merge result**, so `HEAD` inside the step is not necessarily the source branch SHA.
- Shallow clone depth/fetch settings may omit commits needed for `merge-base`.
- You must provision an **authentic public-key trust store**, especially for SSH.
- Policy may also cover **merge commits, signed system commits, or tags** beyond that range.
- Always reconcile against the **latest source SHA** and approvals.

If the repo enables Bitbucket Premium's **Require verified signatures**, server-side push enforcement is a separate layer; never treat an unvetted custom CI script as fully equivalent.

### 14.5. Key Lifecycle Protection and Auditing

| Stage | Control |
| --- | --- |
| **Creation** | Use approved algorithms; keep private key on secure device/token with passphrase and expiry. |
| **Registration** | Upload **public key only** to the right Bitbucket account; record fingerprint, owner, and issue date. |
| **Usage** | Limit repos/tools; never mix developer and bot signing identities. |
| **Rotation** | Generate new key, add public key, switch config, test verification, revoke old key on schedule. |
| **Offboarding** | Revoke access rights, keys, and tokens for departing users/bots; audit dependent repos. |
| **Lost/compromised private key** | Open incident, revoke key on Bitbucket/trust store, audit suspicious signing history, rotate key and related secrets. |
| **Expired key** | Renew/replace per policy without disabling enforcement; re-check UI/local status. |
| **Audit** | Record commit SHA, signer fingerprint, key state, PR approvals, build IDs, and accountable owner. |

If an SSH signing key may have been copied, **registering a new public key without revoking the old key** leaves the risk open. For SSH, Git supports `gpg.ssh.revocationFile` to distrust keys during local verification; Bitbucket also manages keys separately at the account level.

**Never claim deleting a key "erases past commits":** Git commit objects and SHAs remain unchanged unless history is explicitly rewritten; what changes is **verification status and trust policy**.

Sources: [Git — SSH revocation/allowedSignersFile](https://git-scm.com/docs/git-config), [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/), [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 15. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `error: cannot run gpg: No such file or directory` | GnuPG not installed or Git cannot locate executable. | Install GPG, check `gpg --version` and `gpg.program`. |
| `gpg failed to sign the data` | Wrong/expired key, gpg-agent/pinentry issue, or passphrase error. | Check `gpg --list-secret-keys`, key expiry, agent/TTY, and tool config. |
| `No Secret Key` | Machine lacks the corresponding GPG private key. | Cannot sign with public key; access real key safely or generate a new one. |
| Git picks the wrong GPG key | `user.signingkey` points to old key ID or overridden by global config. | Check `git config --show-origin --get user.signingkey` and fingerprint. |
| `No signature` after `git commit -m` | Forgot `-S` and `commit.gpgsign` is off. | Create a new signed commit or enable local signing after checking config. |
| SSH signing fails to work | Git older than 2.34 or outdated OpenSSH. | Upgrade Git/OpenSSH per IT policy; verify `gpg.format ssh`. |
| `Couldn't load public key` or SSH signing fails | Wrong `user.signingkey` path or matching private key absent. | Verify `.pub` path and private key/`ssh-agent` access. |
| `sign_and_send_pubkey: signing failed` | SSH agent or keychain cannot access key. | Check SSH agent, passphrase, file permissions; never disable signing policy. |
| SSH `git log --show-signature` says `No principal matched` | Missing `gpg.ssh.allowedSignersFile` or principal/key mismatch. | Build `allowed_signers` from verified public keys/fingerprints. |
| `git verify-commit` sees `gpgsig` yet fails | Invalid signature/key/trust store or revoked key. | Cross-check Git config, key fingerprint, and trust policy. |
| Local GPG verify passes yet Bitbucket shows Unverified | Public GPG key not uploaded to right account or email mismatch. | Check **Personal Bitbucket settings → GPG keys** and email. |
| Local SSH verify passes yet Bitbucket shows Unverified | Key only in local `allowed_signers`, missing from personal Bitbucket SSH keys. | Register **personal public key** properly; verify email. |
| Key added to repo access keys doesn't show Verified | Access keys govern Git transport access, not personal user signing identity. | Add public key to **personal account** per signing docs. |
| Bitbucket shows `No Signature` on web commits | Web edit/merge created system commit with auto-signing off. | Check **signed system commits**, plan, and merge strategy. |
| Signed commit later turns Unverified | Key expired/deleted/revoked or account mapping changed. | Check key lifecycle/owner; never rewrite history without approval. |
| Push blocked with `Commit signature verification failed` | Premium server-side enforcement; one or more commits not Verified. | Inspect **all commits in the push**, emails/keys, and policy. |
| Tip commit signed yet push still rejected | Earlier commit in the same push is unsigned/unverified. | Run `git log --show-signature` over the full commit range and fix per policy. |
| Push succeeds with unsigned commits | Repo lacks enforcement or push outside gate scope. | Verify workspace/project/repo policy; never assume server enforcement is always on. |
| Commit `A` Verified yet PR now shows `B` | Rebase/amend/cherry-pick changed the SHA. | Sign/verify new commits, re-review, and re-run CI on B. |
| Signed tag Verified locally yet commit unsigned | Tag and commit carry **independent** signatures. | Run both `git verify-tag` and `git verify-commit` per policy. |
| CI verify missing public keys | Trust store omitted, shallow clone missing history, or empty SSH `allowed_signers`. | Provision trusted public keys and fetch full refs; never load keys from unreviewed PRs. |
| Bot-signed commit shows unexpected user name | Bot/service signing identity separates author, committer, and pusher. | Reconcile credential/bot owner/commit metadata and audit logs. |
| Rebase merge strategy blocked when requiring signatures | Signed system commits + enforcement restricts certain merge modes. | Check workspace settings/docs and pick an approved merge strategy. |
| Email maps to Unknown user | Commit author email unlinked to a verified Bitbucket account. | Verify author/committer emails and account aliases; do not confuse with push auth. |
| Lost key yet want to preserve historical badge | Key history/revocation policy changed. | Never spoof keys; follow rotation and re-verification processes. |
| Private key leaked | Machine/CI/artifact/secret store compromised. | Revoke, isolate, audit, rotate, and run incident response—not just log deletion. |

### 15.1. Six-Step Diagnostic Flow When Seeing Unverified

1. **Confirm the exact SHA** on Bitbucket and local Git: `git rev-parse HEAD`.
2. **Check whether the commit carries a signature**: `git log -1 --show-signature` and `git cat-file -p HEAD`.
3. **Identify the signing format**: `git config --get gpg.format` (if unset, Git defaults to OpenPGP).
4. **Inspect local key/trust**: GPG public keyring or SSH `allowed_signers`, fingerprint, and status.
5. **Inspect Bitbucket account**: personal key uploaded, matching email/alias, key not revoked.
6. **Inspect policy/UI**: signed system commits, require signed commits, and merge strategy; change settings only in authorized lab repos.

If lacking permission to view the account owner or workspace settings, record **BLOCKED — permissions** rather than falsely concluding the signature is forged.

### 15.2. Workflow When a Push Is Rejected

In a lab branch:

~~~bash
git fetch origin
git log --show-signature --oneline origin/main..HEAD
git config --show-origin --get gpg.format
git config --show-origin --get user.signingkey
~~~

If unsigned commits appear in the range, **never force-push or rewrite shared code** without coordination. On production repos, get approval for signing/rebase and rollback plans; re-sign only in authorized branches. Never punch exceptions into Premium policies solely to bypass an individual misconfiguration.

Sources: [Atlassian — Troubleshoot GPG signing](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-common-bitbucket-cloud-gpg-key-issues-to-use-signed-commits/), [Bitbucket — SSH signing](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/), [Git commits from unknown users](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud/).

## 16. Practical Lab: Signing Commits and Verifying Locally and on Bitbucket

### 16.1. Lab Environment

Learners can use:

~~~text
Hypothetical workspace: training-team
Lab repository: commit-signing-lab
Default branch: main
Sample account email: lan@example.com
Option A: GPG signing
Option B: SSH signing
Optional tag: v0.1.0
Input: Markdown file containing no sensitive data
~~~

**Rule:** Complete at least **one** of Option A or B; if comparing both, use **two separate branches** and verify configuration before each branch. Never register or push private keys, real tokens, or passphrases to Bitbucket. If no authorized remote repo exists, run the lab **locally** and record `NOT RUN — Bitbucket UI unavailable`.

### 16.2. Part A — Inventory and Identity Setup

1. Run `git --version`, `git config --show-origin --get user.email`, `git config --show-origin --get gpg.format`.
2. Verify your Bitbucket account has an appropriate verified email.
3. Choose a key type and explain why SSH transport authentication **differs** from SSH commit signing.
4. Confirm whether you hold **Write** permission on the lab repo if pushing.
5. Check whether the repo/workspace enforces **Require verified signature** or **signed system commits**; do not change policies without authorization.
6. Record the expected signer identity and fingerprint/public-key metadata—never private material.

### 16.3. Part B — Generate Key and Register Public Key

**Option A — GPG:**

1. Confirm GPG is installed; run `gpg --list-secret-keys --keyid-format LONG`.
2. If no authorized key exists, generate one with `gpg --full-generate-key`.
3. Export the **public key** with `gpg --armor --export FINGERPRINT`.
4. Add the public key in **Personal Bitbucket settings → GPG keys**.
5. Set `gpg.format openpgp` and `user.signingkey` to the real fingerprint.

**Option B — SSH:**

1. Confirm **Git ≥ 2.34** and OpenSSH/`ssh-agent`.
2. Generate a **dedicated** Ed25519 lab key with a passphrase.
3. Register the **public SSH key** under **Personal Bitbucket settings → SSH keys**.
4. Set `gpg.format ssh`, point `user.signingkey` to the `.pub` file, and load the private key in the agent.
5. Set `gpg.ssh.allowedSignersFile` with verified public keys/identities for local verification.

**Outputs to record:** Key type, fingerprint, Bitbucket account where the public key was added, and `--local` config scope. Never screenshot a GPG agent passphrase prompt.

### 16.4. Part C — Sign a Commit

In a new lab branch:

~~~bash
git switch -c feature/LAB-503-signature
printf 'This file is only for signing practice.\n' > signature-lab.md
git add signature-lab.md
git commit -S -m "docs: add safe commit signing example"

git rev-parse HEAD
git log -1 --show-signature
git verify-commit HEAD
~~~

If you already used that branch name in an earlier exercise, pick a new one. `git commit -S` must succeed; if it fails, **fix the key/agent** rather than dropping `-S` to create an unsigned commit and falsely claiming PASS.

### 16.5. Part D — Verify in Bitbucket UI

If an authorized remote lab repo is available:

1. Push the new branch with `git push -u origin feature/LAB-503-signature`.
2. Open **Repository → Commits** and locate the SHA recorded in Part C.
3. Inspect Verified/Unverified/No Signature status and signer details if shown by the UI.
4. If Unverified, reconcile account email/key without disabling Premium enforcement.
5. Open a PR to `main` (if permitted by policy) and check **all commits** in the PR.
6. Record CI/test and reviewer statuses separately; never treat Verified as an approval.
7. **No need to merge the PR** to finish the lab, avoiding unintended system commits.

If lacking push permissions, complete the local section and record `REMOTE_UI=NOT RUN`.

### 16.6. Part E — Safely Verifying Different Cases

| Case | Safe Lab Action | Expected |
| --- | --- | --- |
| **Valid GPG signature** | `git verify-commit` on machine with public key. | Signature present and local verification succeeds. |
| **Valid SSH signature** | `git verify-commit` with valid `allowed_signers`. | Trusted local SSH signature. |
| **SSH missing `allowed_signers`** | Explain on paper or test with temp local config in lab repo. | Local verify may fail due to **trust mapping**, not necessarily wrong Bitbucket key. |
| **Email mismatch** | Analyze hypothetical metadata example without spoofing others. | Bitbucket may show Unverified even if signature is cryptographically valid. |
| **Unsigned commit** | Create in a **private local repo** if needed; never push to an enforced repo. | `git verify-commit` does not PASS for unsigned commit. |
| **Amend/rebase commit** | Sketch before/after SHAs or test on an unshared lab branch. | New commit object must be re-signed/re-verified. |
| **Signed tag** | Use `git tag -s` in lab; never push real release tags. | `git verify-tag` independent of commit signature. |
| **System-signed merge commit** | Inspect UI/explain policy; never merge production. | May appear Verified by Bitbucket system if enabled. |

### 16.7. Part F — Security Checks and Handling Discrepancies

1. Lab submission contains **no** private signing keys, passwords, keychain exports, or secret tokens.
2. Public key is registered to the right **user account**, not confused with a repository access key.
3. Bitbucket UI and local results are not conflated; discrepancies are explicitly noted.
4. Signed system commits/Premium policies checked on paper or via authorized UI inspection.
5. If proposing a CI verify step, specify the trust store and commit range; **never put developer private keys in CI**.
6. For a simulated key leak, outline **revoke, rotate, incident response, and auditing**.
7. Reviewers verify **SHA, signature status, and CI** rather than just a Verified screenshot.

### 16.8. Report Template

~~~text
Workspace/repository (lab): ...
Language/module: COLLABORATION_BITBUCKET / vi
User account/email verified: YES / NO / NOT RUN
Signing method: GPG / SSH
Git version / GPG or OpenSSH tool version: ...
Key fingerprint or public key ID: ... (no private key)
Public key added to personal Bitbucket account: YES / NO / NOT RUN
Git config scope: --local / --global (reason)
Commit SHA (full): ...
git commit -S: PASS / FAIL / NOT RUN
git verify-commit: PASS / FAIL / NOT RUN
git log --show-signature: ... (summary only)
Bitbucket signature badge: Verified / Unverified / No Signature / NOT RUN
Reason if local and Bitbucket differ: ...
Source branch / PR ID if applicable: ...
CI/build status on current SHA: PASS / FAIL / NOT RUN
Human review/approval: PASS / FAIL / NOT RUN
Signed system commits setting: Enabled / Disabled / Unknown
Premium Require verified signatures: Enabled / Disabled / Not available / Unknown
Signed tag verification (optional): PASS / FAIL / NOT RUN
Bot/runner private key exposure risk: ...
Blockers and owner: ...
Decision: safe lab completed / needs investigation
~~~

### 16.9. Completion Criteria

| Criterion | Passing Standard |
| --- | --- |
| **Mechanism** | Explains private/public keys and commit integrity. |
| **Identity separation** | Never confuses author/committer/pusher/signer/reviewer. |
| **Setup** | Properly configures either GPG or SSH, public key on right account. |
| **Actual signing** | `git commit -S` creates a signed commit. |
| **Verification** | Runs `git verify-commit` with full SHA and clearly records local result. |
| **Bitbucket status** | Knows all three statuses and honestly marks when UI wasn't run. |
| **Consistency** | Understands SHA rewrites, signed tags, and system commits. |
| **Enforcement** | Understands Premium require verified signatures across levels without enabling on production. |
| **Security** | Exposes no keys/passphrases; never places developer private keys in CI. |
| **Evidence** | Records SHA, key fingerprint, status, PR/CI review, and honest `NOT RUN`. |

## 17. Team Checklist Before Requiring Verified Commits

- [ ] Developers/bots have **verified email/account identities** and clear repo rights.
- [ ] Approved GPG/SSH signing methods chosen; Git/SSH tool versions verified.
- [ ] Public keys registered to exact personal or bot accounts with owner/expiry/rotation.
- [ ] Never share **private signing keys** via CI variables, source code, or artifacts.
- [ ] Git `user.email` and `user.signingkey` accurately configured per repo/identity.
- [ ] Developers actually create **signed commits**, not just SSH Git transport logins.
- [ ] **Local** verification workflow uses an approved public-key trust store.
- [ ] Team knows how to inspect **Verified/Unverified/No Signature** on Bitbucket by SHA.
- [ ] Procedures exist for **email/key mismatches**, expired keys, and lost devices.
- [ ] Evaluated impact of **Git rewrites** (rebase/amend/cherry-pick) and PR reviews.
- [ ] Decided explicitly on **system-signed commits** for web edits/merges per workspace capabilities.
- [ ] Checked compatible merge strategies if combining system signing + enforcement.
- [ ] Confirmed Bitbucket Cloud **Premium** plan and admin authority before enabling require verified signatures.
- [ ] Tested both a signed push and rejected unsigned push **in a lab repo**.
- [ ] Automation bots/CI-generated commits use **dedicated signing identities**.
- [ ] Policy checks all source commits, not only PR HEAD, where required.
- [ ] Branch restrictions, merge checks, and code reviews remain active; never treat signature as approval.
- [ ] Release tag/commit/artifact provenance verified without skipping tests.
- [ ] Incident runbook ready for key compromise, rotation, revocation, and history auditing.
- [ ] Onboarding docs cover new devs, multi-account setups, Windows/GPG agents, and SSH `allowed_signers`.
- [ ] Owner assigned to monitor Unverified/No Signature issues and blocked pipelines during rollout.

## 18. Takeaways

- **Signing commits with GPG or SSH** proves the holder of the private signing key signed a **specific commit object**; it does not prove code is safe, reviewed, or pushed by the author.
- **Git author, committer, pusher, signer, and reviewer are distinct roles** that must be reconciled during audits.
- **GPG:** generate with `gpg --full-generate-key`, add **public key** to **Personal Bitbucket settings → GPG keys**, configure `gpg.format openpgp` and `user.signingkey`.
- **SSH:** requires **Git 2.34+**, personal public SSH key registered on **personal account**, `gpg.format ssh`, `user.signingkey`, and `gpg.ssh.allowedSignersFile` for local checks; SSH push auth alone does not sign commits.
- Use **`git commit -S`**, `git log --show-signature`, and **`git verify-commit SHA`**; capture full SHAs. Signed tags use `git tag -s` and are verified separately via `git verify-tag`.
- **Bitbucket Verified, Unverified, and No Signature** reflect platform evaluation; **a local PASS does not guarantee Verified** if account/email/key mappings do not match.
- **Signed system commits** allow Bitbucket to GPG-sign web/merge commits when enabled at the workspace; never equate this with a developer's personal signature.
- **Require verified signatures** at push on Bitbucket Cloud **Premium** works at workspace/project/repository levels; **it does not retroactively alter historical commits** and requires merge-strategy and bot alignment.
- **Rebase/amend/cherry-pick/merge** can create new commit SHAs that require re-signing and re-checking; never reuse old badges/builds to approve new commits.
- **Protect private keys, passphrases, and tokens**; bots/CI should use dedicated identities, and CI verification only needs a public trust store.
- Commit signing is **one security layer in Git collaboration**, complementing branch restrictions, PR reviews, merge checks, tests, artifact provenance, and incident response.

## Official References

- [Atlassian — Use GPG keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-gpg-keys-to-sign-commits/)
- [Atlassian — Use SSH keys to sign commits](https://support.atlassian.com/bitbucket-cloud/docs/use-ssh-keys-to-sign-commits/)
- [Atlassian — Signed system commits and requiring signed commits](https://support.atlassian.com/bitbucket-cloud/docs/signed-system-commits/)
- [Atlassian — Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits)
- [Atlassian — Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/)
- [Atlassian — Troubleshooting common Bitbucket Cloud GPG signing issues](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-common-bitbucket-cloud-gpg-key-issues-to-use-signed-commits/)
- [Atlassian — Git commits from unknown users](https://support.atlassian.com/bitbucket-cloud/kb/git-commits-from-unknown-users-in-bitbucket-cloud/)
- [Atlassian — Git push rejected with SSH key and branch restrictions](https://support.atlassian.com/bitbucket-cloud/kb/git-push-is-rejected-using-ssh-key-with-branch-restrictions/)
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Atlassian — Branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Suggest or require checks before merging](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Bitbucket Pipelines runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Git — git-commit](https://git-scm.com/docs/git-commit)
- [Git — git-config (gpg.format, user.signingkey, allowedSignersFile)](https://git-scm.com/docs/git-config)
- [Git — git-verify-commit](https://git-scm.com/docs/git-verify-commit)
- [Git — git-verify-tag](https://git-scm.com/docs/git-verify-tag)
- [Git — git-tag](https://git-scm.com/docs/git-tag)
- [Git — git-rebase](https://git-scm.com/docs/git-rebase)
- [Git — git-cherry-pick](https://git-scm.com/docs/git-cherry-pick)
