# Using SSH Access Keys for Automated Read-Only Tasks

## 1. Objectives and Context

In Bitbucket Cloud, a build server, runner, test tool, or backup service sometimes only needs to **read source code** from a Git repository: running `git clone`, `git fetch`, or `git pull`. These tasks typically run on a schedule or are triggered by automation, making interactive developer logins unsuitable.

**SSH access keys** address this need by attaching a **public key** to a repository or project in Bitbucket. The automated job holds the corresponding **private key** to prove identity when connecting to Git over SSH. When the right repository/project access key type is used, the system receives **read access** without permission to push code.

This lesson belongs to the **Authentication** chapter of the Bitbucket collaboration module, directly connecting to Git repositories, permissions, branches, pull requests, code reviews, Bitbucket Pipelines, webhooks, runners, and security in team workflows.

After this lesson, you will be able to:

- Distinguish **repository access keys**, **project access keys**, **workspace SSH keys**, **personal SSH keys**, and **access tokens**.
- Choose the smallest read-only scope needed for an automated task.
- Generate a dedicated SSH key pair, protect the private key, and register the public key on Bitbucket Cloud.
- Configure Git tools to select **the right key** in non-interactive environments.
- Verify clone/fetch/pull permissions and understand why a read-only access key cannot push.
- Establish key management, revocation, and rotation procedures as well as troubleshoot authentication errors.

> **Scope:** Steps are tailored to **Bitbucket Cloud** at `https://bitbucket.org`, which differs from Bitbucket Data Center. Main terminal examples use Bash on Linux/macOS or CI environments with OpenSSH. On Windows, you can use Git Bash/OpenSSH with corresponding configuration. Menu labels may vary slightly as Atlassian updates the UI.

## 2. What Is an SSH Access Key and When Is It Used?

An **SSH key pair** consists of:

| Component | Storage Location | Function |
| --- | --- | --- |
| **Public key** (`.pub`) | Registered under **Access keys** of the repository/project in Bitbucket Cloud. | Allows Bitbucket to recognize keys permitted to read code. Can be provided to an administrator for registration. |
| **Private key** (no `.pub` extension) | Only on the job's machine/runner or secret management system. | Authentication proof; **must be kept secret**, never placed in repositories, logs, PR comments, or team messages. |
| **Bitbucket's SSH host key** | Verified against official host information and stored in `known_hosts`. | Lets the client confirm it is connecting to the legitimate server, preventing connections to spoofed servers. |

When a tool runs `git clone`, the high-level flow is:

```mermaid
sequenceDiagram
    participant J as Read job / runner
    participant S as SSH client / Git
    participant B as Bitbucket Cloud
    J->>S: git clone over SSH
    S->>B: Connect and verify SSH host key
    B->>S: Request proof of private key ownership
    S->>B: Authenticate with local private key
    B->>B: Look up public key in Access keys
    B-->>S: Allow reading matching repository / project
    S-->>J: Download Git objects, branches, and commits
```

Real-world examples:

- **External build server** outside Bitbucket automatically fetches the `main` branch to run unit tests.
- **Runner** managed by a team uses a container/job to pull code from another dependency repository in read-only mode.
- **Documentation builder** pulls Markdown from a private repository to build an internal docs site.
- **Backup job** runs `git fetch` or `git clone --mirror` to copy refs from Bitbucket to an authorized storage location; it never needs to push back to Bitbucket.

If automation needs to **push commits/tags**, update pull requests, call the REST API, manage webhooks, or configure Pipelines, an SSH repository/project access key alone **will not suffice**. In those cases, use another approved authentication mechanism with appropriate permissions.

## 3. Distinguishing Key Types and Tokens

Similar names can easily lead to over-privileging. According to Bitbucket Cloud documentation, common options differ as follows:

| Method | Scope | Permissions and Usage |
| --- | --- | --- |
| **Repository Access key (SSH)** | The single repository where the public key is added. | **Read-only** Git over SSH: clone/fetch/pull. One public key can be registered to multiple repositories, though its effective reach grows with each added repo. |
| **Project Access key (SSH)** | Repositories belonging to the project where the public key is added. | **Read-only** Git over SSH for repositories in the project, including repos added to the project later. |
| **Workspace-level SSH key** | Workspace repositories per Atlassian configuration. | **Read and write**, unlike repository/project access keys. **Do not use for read-only requirements** unless that scope is genuinely needed. |
| **Personal SSH key** | Atlassian/Bitbucket user account identity. | Grants Git access per user account permissions, including write if permitted; suited for individual work. |
| **Repository/Project/Workspace access token** | Token for the selected scope. | Used for HTTPS Git or APIs per token scopes; not an SSH key pair and cannot be added under SSH Access keys. |

**Least privilege principle:** A job that only clones `catalog-api` should use a **repository access key** on `catalog-api`. A job legitimately cloning multiple repos in project `BACKEND` may use a **project access key**, provided you accept it can read every repository in that project. If code writes are needed, design a dedicated technical identity or token per team policy rather than expanding a read-only task's privileges for convenience.

**Technical constraint:** A public key used as a repository/project access key cannot simultaneously be attached as a **personal SSH key** on a user account. Even though one access key can be registered across multiple repositories/projects, you should **generate separate keys per task or resource group** for easier revocation and tighter blast-radius limits if a private key leaks.

## 4. Preparing Before Configuration

Running example throughout this lesson:

| Attribute | Illustrative Value |
| --- | --- |
| Workspace | `engineering-demo` |
| Project | `BACKEND` |
| Repository to read | `catalog-api` |
| Job | `ci-catalog-read` |
| Purpose | Clone `main` branch for build and test, no push |
| Git SSH URL | `git@bitbucket.org:engineering-demo/catalog-api.git` |
| Private key | `~/.ssh/bitbucket_ro_catalog` |
| Public key | `~/.ssh/bitbucket_ro_catalog.pub` |

All names in the table above are **examples**, not real repositories. Copy the exact URL from the **Clone** button in your own Bitbucket repository.

Prerequisites for practice:

1. Machine or CI environment has `git`, `ssh`, and `ssh-keygen`:

   ```bash
   git --version
   ssh -V
   ```

2. You hold the necessary admin permissions on the repository/project, or an administrator is available to register the public key for you.
3. The automated system has SSH connectivity to Bitbucket, secure storage for the private key, and a way to verify the SSH host key.
4. The automated task genuinely requires **read-only** access—no pushing, merging, or admin operations.
5. The target repository/project resides in the right workspace, and you know your organization's security rules regarding passphrase-less keys, lifetimes, and revocation.

Never put real private keys into practice submissions, issue trackers, wikis, or tickets. When reporting results, record only **job name, access key label, fingerprint, scope, and check status**.

## 5. Step 1 — Generating a Dedicated SSH Key Pair for the Job

On Linux/macOS or Git Bash, open a terminal under the job's execution account (or generate the key on an authorized admin workstation and transfer the private key to a secure secret store):

```bash
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/bitbucket_ro_catalog" -C "ci-catalog-read"
```

OpenSSH prompts for a passphrase during key generation. For non-interactive jobs, a passphrase-less key may be used **if security policy permits** and the private key is protected via file permissions/secret managers; alternatively, use an agent or organization-designed secret injection mechanism. Never skip passphrases everywhere by default, and never reuse a developer's personal private key.

After generation:

```text
~/.ssh/bitbucket_ro_catalog      ← private key: secret
~/.ssh/bitbucket_ro_catalog.pub  ← public key: register on Bitbucket
```

Set file permissions on POSIX systems:

```bash
chmod 600 "$HOME/.ssh/bitbucket_ro_catalog"
chmod 644 "$HOME/.ssh/bitbucket_ro_catalog.pub"
```

`chmod` applies on Linux/macOS and environments with equivalent permission models; on native Windows, control files with ACLs and OS secret management workflows. Do not force verbatim Unix commands where tools do not support them.

Retrieve the public key:

```bash
cat "$HOME/.ssh/bitbucket_ro_catalog.pub"
```

The content typically begins with `ssh-ed25519`, followed by the encoded key string and label. Copy **only the complete single line** from the `.pub` file. To record the fingerprint in governance records, run:

```bash
ssh-keygen -lf "$HOME/.ssh/bitbucket_ro_catalog.pub"
```

**Do not run `cat` on the private key** to inspect it, never send the private key to stdout/CI logs, and never commit either key file to Git.

## 6. Step 2 — Registering the Public Key at the Right Scope in Bitbucket

### 6.1. Repository Access Key: Single Repository

In Bitbucket Cloud:

1. Open repository `engineering-demo/catalog-api` with an account permitted to administer it.
2. Select **Repository settings** (possibly via **More actions → Settings**, depending on the UI).
3. Under **Security**, select **Access keys**.
4. Select **Add key**.
5. Enter a meaningful **Label**, e.g., `ci-catalog-read / build-agent-01 / owner-platform`. Labels help trace usage and ownership.
6. Paste the **public key** from `bitbucket_ro_catalog.pub` into the key field, then click **Add SSH key**.
7. Confirm the newly created label appears in the Access keys list.

This is the best option for a job that only pulls a single private repository. Never add this key under an employee's **Personal settings → SSH keys** as a substitute for an access key.

### 6.2. Project Access Key: Multiple Repositories in One Project

Use only when the job is permitted to read **all relevant repositories in the project**:

1. In Bitbucket, open **Projects** and select project `BACKEND` in the right workspace.
2. Open **More actions (⋯) → Settings** for the project.
3. Under **Security**, select **Access keys → Add key**.
4. Enter a label, paste the job's public key, and save.
5. Check the project's key list and test cloning an authorized repository in that project.

A project access key has a broader scope than a repository access key: any job holding the corresponding private key can **read other repos in the same project**, including repos added to the project later. When moving a repository to another project, re-evaluate read access inherited from project access keys.

> **Easily confused scope:** Per Atlassian, a **workspace-level SSH key** carries read/write permissions at the workspace level. Therefore, creating a key under **Workspace settings → SSH Keys** is not equivalent to adding a read-only key under **Repository/Project → Access keys**.

## 7. Step 3 — Verifying the SSH Host and Selecting the Right Private Key

### 7.1. Verifying Bitbucket's SSH Host Key

Before the first connection, the SSH client must trust **the Bitbucket server's host key**. Administrators should compare the host key fingerprint against official Atlassian details and place the trusted key into the runtime environment's `known_hosts`. Avoid:

```text
StrictHostKeyChecking=no
UserKnownHostsFile=/dev/null
```

Those options weaken detection of spoofed servers. Also avoid accepting an unknown host key merely because a confirmation prompt appears, if you have not compared it against a trusted source. Reference: [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/).

### 7.2. Specifying the Private Key for the Job

When a machine holds multiple keys (personal keys, keys from other jobs, or multiple repos), SSH may accidentally try another key that Bitbucket accepts yet **lacks read permission for the target repo**. Use `-i` and `IdentitiesOnly=yes` to specify the exact key.

Example connectivity check:

```bash
ssh -i "$HOME/.ssh/bitbucket_ro_catalog" \
    -o IdentitiesOnly=yes \
    -o BatchMode=yes \
    -T git@bitbucket.org
```

When SSH authenticates, Bitbucket may return a message like `authenticated via ssh key` and `Shell access is disabled`. This is **normal**: Bitbucket permits Git over SSH and does not open an interactive shell. The SSH test alone **does not prove the key has read permission on the target repository**, so you must still test `git ls-remote` or `git clone` in the next step.

**Syntax note:** Trailing `\` characters in examples are Bash line continuations; in PowerShell, run as a single line or use PowerShell's own line continuation syntax.

### 7.3. Two Ways to Configure the Key for Git

**Method A — Specify the key per command using `GIT_SSH_COMMAND`** (suitable for CI jobs, avoids altering machine-wide Git config):

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote git@bitbucket.org:engineering-demo/catalog-api.git HEAD
```

**Method B — Create an SSH alias for the job** in `~/.ssh/config`:

```sshconfig
Host bitbucket-catalog-read
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/bitbucket_ro_catalog
    IdentitiesOnly yes
    BatchMode yes
    StrictHostKeyChecking yes
```

Then use the alias as the hostname in the SSH URL:

```bash
git clone git@bitbucket-catalog-read:engineering-demo/catalog-api.git
```

The alias `bitbucket-catalog-read` is a local name on the CI machine; it is **not** a workspace, repo, or Bitbucket account. `HostName bitbucket.org` ensures connection to the real service; manage host keys according to the hostname SSH verifies.

If one machine must read multiple repositories using **different keys**, create a dedicated SSH alias per scope or set `core.sshCommand` per repo. Never declare a shared `IdentityFile` under `Host *` that causes unrelated tasks to pick the wrong key.

## 8. Step 4 — Running the Read Job and Verifying

### 8.1. Listing Repository Refs

Using Method A:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote --heads git@bitbucket.org:engineering-demo/catalog-api.git
```

Success shows which remote branches Git can query. To check only one branch:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote --heads git@bitbucket.org:engineering-demo/catalog-api.git main
```

Not seeing `refs/heads/main` may mean the repository uses `master` or another branch; verify the actual default branch rather than guessing.

### 8.2. Cloning with the Read-Only Key

Once the repo and permissions are verified:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git clone --branch main --single-branch \
  git@bitbucket.org:engineering-demo/catalog-api.git
```

Change into the directory:

```bash
cd catalog-api
git status
git log -1 --oneline
git remote -v
```

Expected outcome: source code is downloaded, commits are present, and `origin` points to Bitbucket Cloud. `--single-branch` limits which Git refs/branches are fetched; it **does not** restrict the access key's permissions to one branch. Do not confuse this with authorization policy; the access key can still read all refs in repositories within its granted scope.

### 8.3. Fetching/Pulling in Subsequent Runs

If using Method A without storing key settings in the repo, each network operation must keep passing `GIT_SSH_COMMAND`:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git fetch origin
```

To update the checked-out local branch without creating a new merge commit:

```bash
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git pull --ff-only origin main
```

If using Method B's SSH alias, the remote should point to that alias URL; Git will then read `~/.ssh/config`, removing the need to pass `GIT_SSH_COMMAND` on every invocation.

### 8.4. Proving Read-Only Enforcement

Repository/project access keys **do not grant push permission**, even after a successful clone. This is server-side permission enforcement by Bitbucket, regardless of whether you can edit files locally.

To verify **without attempting remote writes**, inspect status and logs, then check the key type on the Access keys page. Do not attempt write pushes just to prove the restriction: failed push attempts can generate error logs, trigger alerts, or violate team procedures. If strict verification is required, perform it in an administrator-approved test repository on a test branch and record the rejection message.

## 9. Integrating Keys into CI/CD or Runners

Using access keys is especially suitable for **external CI**, build agents, or self-hosted runners that must pull a private repository. Pipelines running inside Bitbucket itself normally have built-in checkout mechanisms; you **do not necessarily** need a new access key just to fetch the pipeline's own repository. Access keys become useful when a job must clone a **different** repository it is authorized to read.

### 9.1. Division of Responsibilities

| Role | Responsibility |
| --- | --- |
| Repo/project owner | Decide which repos a job may read and add the public key at the right scope. |
| DevOps/CI admin | Store the private key in a secret manager, record the public key in governance logs, and configure host verification. |
| Application owner | Specify branches/commits to build and verify the fetched version. |
| Security or assigned admin | Perform periodic reviews, revoke old keys, and respond to suspected exposure. |

### 9.2. Loading a Private Key Safely in a Job

On many CI systems, a private key can be supplied as a **secret file** or a multiline secret variable. Prefer CI-supported secret files. If CI only provides a variable `CI_BITBUCKET_READ_KEY`, this generic Bash example illustrates the pattern:

```bash
# CI_BITBUCKET_READ_KEY must be configured as a secret/masked variable
# managed by the CI platform, never placed in source code.
install -d -m 700 "$HOME/.ssh"
printf '%s\n' "$CI_BITBUCKET_READ_KEY" > "$HOME/.ssh/bitbucket_ro_catalog"
chmod 600 "$HOME/.ssh/bitbucket_ro_catalog"

# Run only after Bitbucket's SSH host key has been verified
# and known_hosts has been securely provisioned by the CI admin.
GIT_SSH_COMMAND="ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git clone --depth 1 --branch main \
  git@bitbucket.org:engineering-demo/catalog-api.git
```

Key caveats:

- Some CI platforms do not mask **multiline** secrets reliably. Prefer **secret file mounts** or built-in key management features.
- Avoid `set -x`, shell debug tracing, `echo`ing key variables, or printing private keys for diagnostics. Restrict file read permissions strictly to the job user.
- Run on isolated runners, prefer ephemeral filesystems, and wipe secrets after job completion; never bake private keys into Docker images, container layers, artifacts, or caches.
- `known_hosts` must be populated from host keys **verified against Atlassian**. Never disable `StrictHostKeyChecking` to bypass errors.
- `--depth 1` only performs a shallow clone for build speed; it does not reduce the access key's read permissions or prevent fetching older commits via other Git calls.

Using a code-reading key in a pipeline **grants no deployment rights** and **does not replace** tokens needed for webhooks/APIs. Runners and webhooks maintain separate authentication mechanisms when communicating with other systems.

## 10. Operating Multiple Keys and Multiple Repositories

A CI machine may use both `catalog-api` and `shared-library` from two different projects. If a single overly broad key serves all tasks, leaking that private key exposes more source code than necessary.

**Design recommendations:**

1. Give each job or related repo group its own private key and clear label.
2. Use a repository access key for one repo; use a project access key only when the job genuinely needs every repo in that project.
3. Configure separate SSH aliases or per-command `GIT_SSH_COMMAND` to prevent SSH from offering the wrong key.
4. Separate runners and secrets across environments (development, staging, production) if trust levels differ.
5. Maintain a registry tracking **fingerprint, owner, purpose, scope, creation date, and rotation plan**, but never store private keys in that registry.

Example two-alias `~/.ssh/config`:

```sshconfig
Host bitbucket-catalog
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/bitbucket_ro_catalog
    IdentitiesOnly yes

Host bitbucket-library
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/bitbucket_ro_library
    IdentitiesOnly yes
```

Correspondingly:

```bash
git clone git@bitbucket-catalog:engineering-demo/catalog-api.git
git clone git@bitbucket-library:engineering-demo/shared-library.git
```

If already cloned and you want to pin a key **only for that local repository**, configure `core.sshCommand` at local scope:

```bash
cd catalog-api
git config --local core.sshCommand \
  "ssh -i $HOME/.ssh/bitbucket_ro_catalog -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes"
git config --local --get core.sshCommand
```

This stores **the path to the private key**, not its content, in the current clone's Git config. Never set `--global` for a job-specific key, as it affects other repositories. When copying a clone to another machine, the private key path may become invalid and need reconfiguration.

## 11. Revocation, Rotation, and Compromised Key Response

### 11.1. Controlled Key Rotation

To swap keys with minimal disruption:

1. Generate a separate **new SSH key pair**; keep the old key active temporarily.
2. Add the **new public key** under Access keys on the same repository/project with a distinct label.
3. Place the new private key into CI secret management and update the active path/secret.
4. Run a read-only test job using the **new key**, verifying `git ls-remote` or clone succeeds.
5. Remove the **old public key** from Bitbucket's Access keys list.
6. Delete the old private key from the secret store and runner per retention policy; update governance records.

If the same public key was attached across **multiple repos/projects**, check every registration site so no access path is missed.

### 11.2. When Private Key Exposure Is Suspected

**Immediately revoke the access key** on all affected repos/projects and halt jobs using that key per incident procedures. Generate a new key, audit job logs, artifacts, execution hosts, and granted read permissions. While a read-only repository access key cannot push, private source code can still be copied; **read-only does not mean zero security risk**.

Never attach a private key to a support ticket for troubleshooting. When reporting errors, share only the public key fingerprint, label, repo/project, and redacted error messages.

## 12. Troubleshooting Common Errors

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `Permission denied (publickey)` | SSH did not pick the intended key, public key not registered, key revoked, or wrong file permissions. | Check `-i`, `IdentitiesOnly=yes`, public key in the right Access keys page, and file permissions. |
| `The requested repository either does not exist or you do not have access` | Authenticated with another key Bitbucket accepts, but that key lacks access to this repo; or URL/slug is wrong. | Explicitly specify the right key, verify workspace/slug from Clone, and confirm repository/project scope. |
| `Host key verification failed` | Missing `known_hosts` entry or host fingerprint mismatch. | Stop connecting, check official host key, and fix `known_hosts` securely; do not use `StrictHostKeyChecking=no`. |
| `That SSH key is invalid` when adding | Accidentally pasted private key, truncated text, or unsupported format. | Open the `.pub` file and copy the full single public key line; never submit the private key. |
| `Key is already associated with an account` or registration conflict | Public key is already attached to a user account or incompatible key type. | Generate a dedicated new key pair; do not reuse personal SSH keys. |
| Clone succeeds, `git push` rejected | Repository/project access keys are **read-only**. | Expected by design; if writes are needed, use a separate approved auth mechanism with write permission. |
| Manual run works, CI fails | CI runs under a different user, lacks private key, `known_hosts`, or secret variable, or CI uses Git HTTPS. | Verify execution user, `git@...` URL, private key path, and secret/host config. |
| Multiple keys in `ssh-agent`, specific repo fails | SSH tries another key first and Bitbucket matches one lacking target repo access. | Use a dedicated alias, `-i`, and `IdentitiesOnly=yes` for the properly scoped key. |
| `git ls-remote` succeeds, `main` not found | Actual branch name differs from `main`. | Check Branches in Bitbucket or list `git ls-remote --heads`; use the real branch name. |
| Job loses read access after moving repo to another project | Project access key on the old project no longer covers the moved repo. | Re-assess read requirements and register the key on the new project/repository as appropriate. |

When deeper diagnostics are needed, run SSH in verbose mode within a **secure administrative environment**. Logs may contain hostnames, usernames, paths, and key fingerprints, so control storage and redact sensitive info before sharing. Avoid leaving verbose debug enabled permanently in production pipelines.

## 13. Hands-On Exercise: Build Server Reading a Private Repository

**Scenario:** A team owns private repository `engineering-demo/catalog-api`. Build machine `build-agent-01` needs to clone `main` on every test run, **with no need to push commits or create PRs**.

**Requirements:**

1. Explain why a **repository access key** is chosen over a personal SSH key or workspace-level SSH key.
2. Generate a dedicated Ed25519 key pair for `build-agent-01`, protect the private key, and record the `.pub` file's fingerprint.
3. Have an administrator register the public key under **Repository settings → Security → Access keys**, with a label identifying the job and owner.
4. Verify the SSH host key against official info; configure the job to select the right private key with `IdentitiesOnly=yes` and `BatchMode=yes`.
5. Run `git ls-remote --heads` against the repository, followed by cloning the actual branch. Confirm Git has the expected commits and source code.
6. Review the key's permission description and explain why pushing is disallowed. Do not attempt writes against a live repository.
7. Draft a key rotation plan: add new key, test job, revoke old key, and purge the secret from the runner.

**Report template (secret-free):**

```text
Workspace / repository: ...
Automated task: ...
Key type: Repository Access key / Project Access key
Access key label: ...
Public key fingerprint: ...
Private key stored in: Secret file / CI secret manager / ...
SSH host key verified: Yes / No
Read verification command: git ls-remote ... / git clone ...
Repo read result: Success / Failure
Does task have push permission: No
Owner and revocation process: ...
Issues needing admin support: ...
```

### Evaluation Criteria

| Criterion | Pass Condition |
| --- | --- |
| **Permission scope** | Selected a read-only key for the exact needed repository/project, with no unnecessary write access. |
| **Machine identity** | Dedicated key for the job, tracked by label and fingerprint; private key remains unexposed. |
| **Connectivity** | SSH host verified; Git commands use the right identity and repo URL. |
| **Verification** | `git ls-remote` or `git clone` reads source code; push restriction is clearly understood. |
| **Automation** | Job runs non-interactively; secrets are securely managed and excluded from logs/artifacts. |
| **Operations** | Clear rotation/revocation plan and handling of permission errors or key exposure. |

## 14. Key Takeaways

- **Repository/Project Access keys** in Bitbucket Cloud use SSH to **clone, fetch, and pull source code in read-only mode**. Repository keys apply to one repo; project keys cover repos in that project.
- **Workspace-level SSH keys** are different and can **read/write** across the workspace. Do not confuse them with the read-only access keys covered in this lesson.
- The **public key** lives in Access keys on Bitbucket; the **private key** lives in the runtime environment or secret manager, with restricted access and never exposed in repos or logs.
- Use `IdentitiesOnly=yes`, a dedicated SSH alias, or `GIT_SSH_COMMAND` so CI picks the exact key; verify the SSH host key before connecting.
- **Read-only does not eliminate code-leak risk.** Enforce least privilege, track ownership, rotate keys, and revoke rapidly when an incident is suspected.

## Official References

- [Atlassian — Set up Repository Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/)
- [Atlassian — Set up Repository Access keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-windows/)
- [Atlassian — Set up Project Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-project-access-keys-on-linux/)
- [Atlassian — Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/)
- [Atlassian — Managing multiple Repository Access keys on one device](https://support.atlassian.com/bitbucket-cloud/docs/managing-multiple-repository-access-keys-on-one-device/)
- [Atlassian — Managing multiple Project Access keys on one device](https://support.atlassian.com/bitbucket-cloud/docs/managing-multiple-project-access-keys-on-one-device/)
- [Atlassian — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/)
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
