# Managing Submodules and Dependent Repository Access

A team developing the `checkout-api` service on Bitbucket Cloud wants to share API contract code and an authentication library across multiple projects. The team keeps each piece of code in a separate Git repository so owners can review, release, and manage permissions independently. **Git submodules** let the main repository reference a specific commit of a dependent repository without copying its full code history into the main repository.

Submodules help share code and separate permissions, but introduce extra data-fetching and authentication steps. Someone cloning the main repository may lack read access to the dependent repository; Pipelines may successfully clone the main code yet fail to fetch the submodule; changes in the dependent repository do not automatically update the main repository. Without understanding this mechanism, teams risk broken builds missing dependencies, overly broad permissions, or unintentionally deploying unreviewed commits.

This lesson belongs to the **Data and Performance** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches how to organize development collaboration on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls for team code/release management. The technical focus here is **Git submodules on Bitbucket Cloud**, covering private repositories, read permissions, SSH access keys, access tokens, Pipelines, and clone optimization. Workspaces/repositories in examples are hypothetical.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the relationship between a **superproject**, submodule, Gitlink, and the `.gitmodules` file.
2. Add, clone, initialize, update, inspect, and remove a submodule using the Git CLI.
3. Distinguish a commit pinned in the superproject from a tracked branch in the dependent repository.
4. Explain why source changes in a dependent repository do not automatically change the version referenced by the main repository.
5. Design Read/Write/Admin permissions for dependent repositories without making source public or granting unnecessary workspace-wide access.
6. Select an SSH access key, repository/project access token, or personal SSH user key suited for local and CI environments.
7. Configure Bitbucket Pipelines to authenticate and fetch private submodules in the appropriate steps.
8. Understand the difference between superproject clone depth and submodule fetch depth.
9. Optimize clone times using selective initialization, shallow fetches, parallel jobs, and nested submodule management.
10. Troubleshoot URL errors, permission/authentication failures, missing remote commits, detached HEAD, and out-of-sync submodule state.
11. Build a two-repository PR workflow, dependency verification, and reproducible releases.

## 2. What Is a Submodule and Where Is Data Stored?

A **superproject** is the main repository containing application code. A **submodule** is an independent Git repository mounted inside the superproject at a subdirectory. The superproject stores the submodule's **path and commit ID** in its Git tree; it does not store the dependent repository's full contents inside its own commits.

```mermaid
flowchart TD
    A["Superproject: checkout-api"]
    B["Git tree of commit A1"]
    C["Gitlink: deps/shared-contracts"]
    D["Commit S7 in shared-contracts repository"]
    E[".gitmodules<br/>path + URL"]
    F["Dependent repository<br/>shared-contracts"]
    A --> B
    B --> C
    C -->|"pins commit"| D
    A --> E
    E -->|"location to fetch repo"| F
    F --> D
```

A submodule typically has three parts:

| Component | Where Is It Located? | Role |
| --- | --- | --- |
| **Gitlink** | Superproject's Git tree/index. | Stores the commit ID the superproject requires the submodule to check out. Git displays this entry with mode `160000`. |
| **`.gitmodules`** | File committed at the superproject root. | Declares submodule name, path, and URL so others know where to find the dependent repository. |
| **Dependent repository** | A separate Git repository, typically on Bitbucket Cloud. | Contains its own source, commits, branches, tags, access permissions, and history. |

When cloning a superproject without initializing submodules, the submodule directory may exist while its contents are not yet checked out. This does not mean the parent commit is missing; Git simply has not fetched the dependent repository yet.

### 2.1. Gitlink Pins a Commit, Not a Branch

Suppose repository `shared-contracts` has these commits:

```text
shared-contracts

main:  S4 --- S5 --- S6 --- S7 --- S8
                    ^
                    |
        superproject currently pins S6

checkout-api
main:  A1 --- A2 --- A3
              |
              +-- Gitlink deps/shared-contracts = S6
```

If the `main` branch of the dependent repository advances from `S6` to `S7`, the superproject still uses **`S6`** until a new commit in the superproject updates the Gitlink. This property makes older builds reproducible: the superproject commit pinpoints the exact submodule version.

### 2.2. `.gitmodules` Does Not Contain Source Code

Example `.gitmodules` file:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
```

- `shared-contracts` is the logical name of the submodule.
- `deps/shared-contracts` is the checkout path inside the superproject.
- `url` is the Git remote address of the dependent repository.

`.gitmodules` is committed data received by everyone who clones. The URL must be stable and must not contain an individual developer's username/password/token. Git additionally caches initialized URLs locally in the superproject's `.git/config`; users can customize local URLs without modifying the committed file.

### 2.3. Relative URL vs. Absolute URL

A submodule can declare an absolute URL:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
```

Or a relative URL if repositories share a consistent remote layout:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = ../shared-contracts.git
```

Git resolves relative URLs against the superproject's default remote. Note Git's path convention: a sibling repository next to the superproject is referenced as `../repo.git`, not `./repo.git`. Relative URLs are helpful when repositories are moved together across namespaces with identical layouts, though care is needed if the superproject is forked into a different workspace.

**Recommendation:** Use absolute URLs when wanting to fix the exact Bitbucket workspace/namespace explicitly. Use relative URLs only when the team controls the repository layout and has tested cloning from every supported remote/fork.

## 3. When Should Submodules Be Used?

Submodules fit when the team genuinely needs an **independent dependent repository** with its own owner, lifecycle, permissions, and releases.

| Need | Is a Submodule Suitable? | Reason |
| --- | --- | --- |
| Multiple apps share an internal library requiring separate review/release. | **Potentially suitable.** | Each app pins a tested commit of the library. |
| Each project needs to select a different commit version of the same repo. | **Yes.** | Gitlink pins a distinct commit per superproject. |
| Merely organizing a large source folder into multiple directories. | Usually **unnecessary**. | A monorepo can be simpler and avoids extra auth/clone steps. |
| Need SemVer-published libraries, dependency resolution, and binary/package caching. | Consider a package registry. | Package managers handle versioning, checksums, and caching better. |
| Want to copy external source into main repo without frequent update links. | Consider Git subtree or vendoring source. | Avoids multi-repository clone requirements. |
| Want to store non-source large files such as datasets/media. | Consider Git LFS or object storage. | A submodule still creates another Git repository; not a large-file solution. |

### 3.1. Performance and Operational Trade-Offs

Submodules increase:

- Number of Git fetches/clones and network connections locally/in CI.
- Build initialization time, especially with many dependent repos or nested submodules.
- Number of read permissions to grant and credentials to maintain.
- Complexity when reviewing simultaneous changes across the dependent repo and superproject.
- Remote dependency risk: if the dependent repository is moved, deleted, or unavailable, fresh builds may fail to fetch the pinned commit.

In return, teams gain independent history and permissions, commit-level code reuse, and avoid manually copying source across repositories.

## 4. Adding a Submodule to a Superproject

Assume:

- Workspace: `acme-eng`.
- Superproject: `checkout-api`.
- Dependent repository: `shared-contracts`.
- Local path inside superproject: `deps/shared-contracts`.

The person adding the submodule needs **Write** access to the superproject and read access to the dependent repository. Before adding, confirm the URL via the dependent repository's **Clone** button in Bitbucket.

### 4.1. Command to Add a Submodule

```bash
# Inside the cloned checkout-api directory.
git status

git submodule add \
  git@bitbucket.org:acme-eng/shared-contracts.git \
  deps/shared-contracts

# Inspect configuration and status.
cat .gitmodules
git status
git diff --cached --submodule
git submodule status
```

`git submodule add` creates/updates:

1. The `.gitmodules` file.
2. The Gitlink for `deps/shared-contracts` in the index.
3. The dependent repository checkout at the specified path.

Commit the change to the superproject:

```bash
git add .gitmodules deps/shared-contracts
git commit -m "Add shared contracts submodule"
git push
```

The superproject commit stores only the **Gitlink to the current commit** of the submodule, not a copy of the library's full commit history inside the main repository.

### 4.2. Verifying the Right Repository and Commit

```bash
# Check submodule configuration.
git config --file .gitmodules --get-regexp '^submodule\.'

# Check currently checked-out commit inside the submodule.
git -C deps/shared-contracts rev-parse HEAD

# View the commit recorded in the superproject index.
git ls-files --stage deps/shared-contracts

# Check status of all submodules.
git submodule status --recursive
```

Compare the SHA from `git -C deps/shared-contracts rev-parse HEAD` with the Gitlink in the superproject. If they differ, Git reports the submodule commit has changed; the person committing the superproject must intentionally review and stage the Gitlink.

## 5. Cloning and Initializing Submodules

### 5.1. Initial Clone

Cloning and initializing in a single step:

```bash
git clone --recurse-submodules \
  git@bitbucket.org:acme-eng/checkout-api.git
```

If the superproject is already cloned:

```bash
cd checkout-api
git submodule update --init --recursive
```

Meaning:

- `--init`: initializes declared submodules not yet registered in `.git/config`.
- `update`: fetches the commit recorded by the superproject and checks it out.
- `--recursive`: recursively initializes/updates nested submodules inside submodules.

Not every project needs `--recursive`; if there are no nested submodules, omit this flag to avoid unnecessary fetches.

### 5.2. Submodule Status

```bash
git submodule status --recursive
```

Important prefixes:

| Indicator | Meaning | Action |
| --- | --- | --- |
| No special prefix | Submodule checkout matches the commit recorded by the superproject. | Safe to continue testing. |
| `-` | Submodule is not yet initialized. | Run `git submodule update --init`. |
| `+` | Currently checked-out commit differs from the superproject Gitlink. | Inspect commit; decide whether to update Gitlink or re-checkout. |
| `U` | Submodule has merge conflicts. | Resolve conflict and stage the right Gitlink commit. |

**Detached HEAD is normal** after `git submodule update`: Git checks out the exact commit pinned by the superproject rather than a development branch. To develop inside the library, switch to a branch inside the dependent repository separately and open a PR there.

### 5.3. Post-Clone Checks

```bash
git submodule status --recursive
git -C deps/shared-contracts status --short
git -C deps/shared-contracts rev-parse HEAD
git diff --submodule
```

If `git submodule status` shows `-`, the build lacks dependency contents. If it shows `+`, check whether local work intentionally checked out another commit or if it is stale data. Never ignore these indicators in CI when builds require exact dependencies.

## 6. Updating Dependent Repository Versions

There are two distinct workflows:

1. **Follow pinned commit:** preserve the dependency version required by the superproject.
2. **Follow upstream branch:** deliberately pull the latest commit from a dependent repository branch and update the Gitlink.

Do not confuse these two behaviors.

### 6.1. Updating to the Superproject's Pinned Commit

```bash
git submodule update --init --recursive
```

This checks out the commit recorded in the superproject. It does not automatically advance the dependent repository's `main` branch to the newest version.

### 6.2. Updating from an Upstream Branch

In `.gitmodules`, a tracked branch can be declared:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
    branch = main
```

Then:

```bash
git submodule update --init --remote deps/shared-contracts

# Inspect the newly checked-out commit.
git -C deps/shared-contracts log -1 --oneline

# The superproject must stage the new Gitlink.
git add deps/shared-contracts
git diff --cached --submodule
```

`--remote` fetches the state of the remote-tracking branch instead of the SHA recorded in the superproject. If no branch is declared, Git defaults to remote `HEAD`. This is an **intentional dependency upgrade**, not standard clone behavior.

**Do not put `git submodule update --remote` in regular build pipelines** if reproducible builds are desired. If pipelines pull the latest commit automatically, two builds of the same superproject commit can consume two different dependency versions.

### 6.3. Recommended Dependency Release Workflow

1. Owner of `shared-contracts` creates a branch and PR.
2. The dependent repository's CI runs tests, security scans, and merge checks.
3. Reviewers approve and merge into the release branch.
4. Dependent repository owner creates a tag/version if the release process requires one.
5. Superproject maintainer runs `git submodule update --remote` or checks out a chosen commit.
6. Review the Gitlink diff and dependency release notes.
7. Superproject CI re-runs integration tests against the new commit.
8. Open a superproject PR; reviewers verify the dependency update, merge, and release.

**Every Gitlink change is a dependency change** and deserves the same review rigor as upgrading a library version.

### 6.4. Viewing Diffs Between Two Submodule Commits

```bash
git diff --submodule=log
```

Or:

```bash
git submodule summary
```

These commands let reviewers see which commits were added/removed between the old and new versions. To inspect full changes, open the corresponding commits/PRs in the dependent repository.

## 7. Dependent Repository Access Permissions on Bitbucket Cloud

Someone with Read access to `checkout-api` **does not automatically** have Read access to `shared-contracts`. The two repositories may have different owners, projects, workspaces, or permission groups.

### 7.1. Basic Repository Permissions

| Role | Capabilities in Repository | Role with Submodules |
| --- | --- | --- |
| **Read** | View, clone, and fork code; cannot push. | Usually sufficient for developers/builds consuming the dependency only. |
| **Write** | Contribute code, push branches per restrictions. | Grant only to people/teams developing the dependent repository. |
| **Admin** | Manage settings, permissions, delete repository. | Grant only to dependency owners/admins. |

Superproject and dependent repository permissions must be granted separately. If a submodule is private, anyone cloning/building needs an identity with **Read** on the dependent repository, or an access key/token with corresponding read scope.

### 7.2. Role-Based Permission Allocation

Example organization:

| Group | Superproject `checkout-api` | Submodule `shared-contracts` |
| --- | --- | --- |
| Team Checkout | Read/Write per role. | Read. |
| Team Platform | Read or Write per ownership. | Admin/Write per owner role. |
| Checkout CI pipeline | Clone source per Pipelines config. | Read-only to fetch submodule. |
| Release automation | Separately approved permissions. | Read; no push needed if only building. |

Do not grant Write/Admin to a pipeline that only clones a dependency. If a bot must update Gitlinks, it only needs Write on the **superproject** per review/approval workflows; it does not necessarily need Write on the dependent repository.

### 7.3. Public vs. Private?

- **Public submodule:** anyone with the URL can clone; no credentials needed for that repository, but public source exposure must be acceptable.
- **Private submodule:** only authorized users/tokens/keys can read.
- Never make a repository Public just to fix CI 401/403 errors. Check the URL, Read permissions, and credentials first.

## 8. Choosing an Appropriate Authentication Mechanism

Bitbucket Cloud supports multiple Git authentication methods. For private dependencies, pick the **narrowest scope** suitable for the environment.

| Mechanism | Scope | Best Suited For | Notes |
| --- | --- | --- | --- |
| **Personal SSH key** | Follows user permissions. | Daily developer work. | When the user gains access to more repos, the key can access them too. |
| **Repository Access key (SSH)** | Read-only on the attached repository. | Build servers/CI needing to clone one private repo. | Public key can be added to multiple repos; track blast radius. |
| **Project Access key (SSH)** | Read-only across repositories in a project. | Multiple dependencies in the same project. | Broader than repo key; audit all repos in that project. |
| **Repository access token (HTTPS)** | Single repository, limited scopes. | Scripts/CI needing HTTPS Git to one repo. | Not used as a user login; keep token in secret store. |
| **Project access token (HTTPS)** | One project and its repos. | Automation needing multiple repos in a project. | Premium feature; scopes and expiry must be reviewed. |
| **Workspace access token** | Workspace and granted resources. | Automation spanning multiple projects/repos. | Broad scope; avoid if only one submodule is needed. |

### 8.1. Repository Access Key for Read-Only SSH Clones

A Repository Access key lets a user/service authenticate over SSH to clone/pull a public or private repository. The key:

- Grants **read-only** access on the repository where it is added.
- Does not require adding another licensed user to the plan.
- Can be added to multiple repositories.
- Cannot simultaneously be attached to a personal user account.
- Fits automation that only fetches code.

General workflow:

1. Generate a dedicated SSH key pair for automation (never reuse personal keys).
2. Store the private key securely on the client/runner.
3. Open **Repository settings → Access keys** in the dependent repository.
4. Add the public key with a label identifying the owner and purpose.
5. Verify read-only clone/pull; do not test pushing as a way to confirm permissions.
6. Record creation date, owner, allowed repositories, rotation schedule, and revocation procedure.

If only one dependent repository is used, a **repo-level Access key** is usually the narrowest choice. If multiple repos reside in one project and the same pipeline needs to read them, consider a **Project Access key**, but review all repositories in the project before adding it.

### 8.2. Project Access Keys and Workspace Keys

| Level | Scope | When to Consider |
| --- | --- | --- |
| Repository | Single attached repository. | One standalone dependency. |
| Project | Repositories within the project. | A set of libraries in the same project. |
| Workspace | Workspace-wide; carefully inspect permissions of the chosen key/token type. | Only when automation genuinely requires broad access. |

**Do not equate Access keys with Access tokens.** SSH access keys and HTTPS access tokens have different mechanisms/permissions. Read the exact configuration page for repository/project/workspace level and check roles before using.

### 8.3. Access Tokens over HTTPS

A repository access token is a **single-repository** credential for scripting and CI/CD; tokens have limited scopes, optional expiry, and can be revoked. Project access tokens behave similarly but are scoped to a project and are a **Premium** feature.

The Git CLI uses the special username `x-token-auth` for repository/project access tokens:

```bash
# Interactive example; Git prompts for password/token.
git clone \
  https://x-token-auth@bitbucket.org/acme-eng/shared-contracts.git
```

Provide the token when Git asks for the password. In automation, use an approved secret manager or credential helper. **Do not commit tokens into `.gitmodules`, `bitbucket-pipelines.yml`, or shared Git config remote URLs.**

Atlassian replaced **App passwords** with API tokens: new App passwords cannot be created since **09/09/2025**, and existing App passwords were disabled on **09/06/2026**. Consequently, older KB guides mentioning App passwords **are no longer valid solutions today**. Use SSH access keys or current tokens.

### 8.4. Distinguishing Username/Token and Git Permissions

- A token with Repository Read only can clone/pull, not push.
- A token needs Write only if automation truly must push; do not grant Write just to build.
- Tokens do not alter UI user/team permissions on Bitbucket.
- Revoked tokens fail on new requests; local Git configs/caches may still retain stale strings and must be cleaned safely.
- Project tokens apply only to their project; do not use them to read repositories in another project.

## 9. Configuring Private Submodules in Bitbucket Pipelines

This is the most error-prone step when moving from local to CI:

**Bitbucket Pipelines does not automatically clone/init submodules during a step's Build setup.** You must configure authentication and run `git submodule update --init` in the script of **every step needing the submodule**. One step fetching the submodule does not make it appear in another step's container.

### 9.1. SSH Approach: Superproject Pipelines Key + Access Key on Dependent Repo

Ideal when CI only needs Read access to the dependency.

**Step A — Generate/inspect the Pipelines SSH key in the superproject**

1. Open repository `checkout-api` on Bitbucket.
2. Go to **Repository settings → Pipelines → SSH keys**.
3. Generate a key pair or use an approved dedicated key.
4. Copy the **public key**.
5. The private key is managed by Pipelines within the repository build context.

**Step B — Grant Read-only access on the dependent repository**

1. Open repository `shared-contracts`.
2. Go to **Repository settings → Access keys**.
3. Click **Add key**.
4. Paste the public key from `checkout-api` Pipelines.
5. Give it a label, e.g., `checkout-api-pipelines-read`.
6. Save and verify the key appears under Access keys.

A Pipelines key does not automatically gain access to another private repo merely because both share a workspace. The dependent repository must **trust the pipeline's public key** or use another Read authentication mechanism.

### 9.2. YAML Configuration to Init Submodules

Suppose the superproject has `.gitmodules`:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
```

Pipeline:

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Build with private submodule
        script:
          - git submodule update --init --recursive
          - git submodule status --recursive
          - test -f deps/shared-contracts/README.md
          - ./ci/test.sh
```

**Assumptions:** repository already has `ci/test.sh`; Pipelines key was added to `shared-contracts` Access keys; SSH URL matches the Bitbucket Clone URL. The pipeline only reads the dependent source.

**Do not** modify URLs in `.gitmodules` to embed secrets. Use SSH URLs and keys properly configured in Bitbucket.

### 9.3. Each Step Needing the Submodule Must Fetch It

Example:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Unit tests
          script:
            - git submodule update --init deps/shared-contracts
            - ./ci/unit-test.sh
      - step:
          name: Integration tests
          script:
            - git submodule update --init deps/shared-contracts
            - ./ci/integration-test.sh
```

The two Docker steps have separate filesystems/containers. Unit tests cloning the submodule does not ensure Integration tests have its checkout. If a step does not need the dependency, skip fetching the submodule to save time and data.

### 9.4. SSH Host Verification

Cloud Pipelines automatically populates Bitbucket host fingerprints in the runtime environment. For self-hosted runners or local setups, ensure `known_hosts` is trusted and verifies the proper host key. **Never disable host key checks or SSL verification** just to make a submodule clone pass; doing so exposes pipelines to spoofed servers.

## 10. HTTPS Configuration When SSH Is Unsuitable

When an organization uses HTTPS, a repository access token with Read permission on the submodule can be used. This example describes **how Git receives credentials interactively**, without placing tokens in committed URLs:

```bash
# Initialize URL from .gitmodules into superproject's .git/config.
git submodule init deps/shared-contracts

# If local URL override is needed, edit .git/config only.
git config submodule.shared-contracts.url \
  https://bitbucket.org/acme-eng/shared-contracts.git

# Git uses a credential helper or prompts for password.
# Username for a repository access token is x-token-auth.
git config --get submodule.shared-contracts.url
git submodule update deps/shared-contracts
```

When tokens are needed in CI, configure a credential helper/askpass per runner security policy so Git receives the token from a **secured variable**. Avoid:

- Writing tokens directly into `.gitmodules`.
- Using URLs like `https://x-token-auth:TOKEN@bitbucket.org/...` in committed files.
- Printing tokens or token-bearing URLs to logs.
- Saving tokens in caches/artifacts or shared runner configurations.

SSH Access keys are usually simpler for read-only private submodules. HTTPS access tokens fit when automation platforms already have well-managed credential helpers/secret managers.

## 11. Pipelines and Clone Depth Limits

### 11.1. Superproject Clone Depth

Bitbucket Pipelines supports `clone.depth`. The default is the **latest 50 commits**; it accepts `full` or a positive integer. This setting controls cloning the repository running the pipeline.

```yaml
clone:
  depth: 2

pipelines:
  default:
    - step:
        name: Build
        script:
          - git rev-parse --short HEAD
          - git submodule update --init --recursive
          - ./ci/build.sh
```

Setting a small depth reduces superproject download volume, but can break tasks requiring long history: `git describe`, computing merge bases, release notes, tag-based versioning, or commit analysis. Choose depth based on **build requirements**, not `1` by default for every pipeline.

### 11.2. Shallow Clones for Submodules Are Configured Separately

Pipelines `clone.depth` does not replace the depth flag in `git submodule update`.

```bash
# Shallow fetch for initialized submodules.
git submodule update --init --recursive --depth 1
```

Or in `.gitmodules`:

```ini
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = git@bitbucket.org:acme-eng/shared-contracts.git
    shallow = true
```

`shallow = true` recommends cloning the submodule with depth 1 upon initial Git setup unless non-shallow is requested. Use shallow only when the commit pinned by the superproject can be fetched within that history window. If Git cannot retrieve an older/unreachable commit in shallow history, try a deeper fetch or controlled full history.

### 11.3. Parallel Submodule Downloads

If the superproject has multiple independent submodules:

```bash
git submodule update --init --recursive --jobs 4
```

`--jobs 4` lets Git clone/fetch multiple submodules in parallel. Size jobs to bandwidth, CPU, disk, and remote limits. Setting jobs too high can hit CI rate limits, saturate bandwidth, or cause timeouts instead of speeding up.

### 11.4. Fetching Only Required Submodules

If a pipeline only needs the contracts library:

```bash
git submodule update --init deps/shared-contracts
```

Do not clone all dependencies if a step uses only one subset. For many optional modules, consider structuring scripts/build matrices by component so only needed submodules are fetched.

### 11.5. Nested Submodules

If `shared-contracts` itself contains a submodule `schema-definitions`, run:

```bash
git submodule update --init --recursive
git submodule status --recursive
```

Every nested repository needs a valid URL and separate Read access for the pipeline identity. A key with permission on the top-level repo does not automatically grant access to every nested repo. Inspect `.gitmodules` at each level.

## 12. Optimizing Performance and Storage

### 12.1. Measure Before Optimizing

Record timing and size at each stage:

| Metric | Where to Measure? | Used to Decide |
| --- | --- | --- |
| Superproject checkout time | Step logs prior to script. | Adjust `clone.depth`, LFS, and main repo size. |
| Submodule init/update time | Measure explicitly around Git command. | Shallow, jobs, selective paths, auth/network. |
| Submodule count/nested depth | `git submodule status --recursive`. | Can unnecessary dependencies be reduced? |
| Clone disk footprint | Disk usage on runner/local. | Trim history, unneeded files, artifacts, or oversized repos. |
| Auth/fetch failure rate | Secret-redacted CI logs. | Check access keys/tokens, network, host keys, availability. |
| Build stability | Repeated builds on the same commit. | Confirm Gitlink is pinned, not drifting to latest branch. |

Do not optimize by skipping authentication checks or removing `git submodule status`; fast builds pulling the wrong dependency are not valid optimizations.

### 12.2. Priority Measures

1. **Reduce submodule count:** split repositories only when independent ownership, releases, or permissions are required.
2. **Narrow checkout scope:** use pathspecs to init only needed dependencies.
3. **Tested shallow clones:** `--depth 1` or `shallow = true` if pinned commits are always fetchable.
4. **Moderate parallel fetches:** `--jobs N` for multiple independent repos.
5. **Avoid repeated fetches in unused steps:** init submodules only in steps that use them.
6. **Keep dependencies stable:** use Gitlink commits; avoid `--remote` in reproducible builds.
7. **Optimize dependent repositories:** purge large historical binaries if appropriate, use LFS/package registries where suitable, reduce unneeded clone data.
8. **Evaluate controlled caching:** cache identified dependencies with proper keys/versions; never cache private credentials or Git configs containing tokens.

### 12.3. Caution When Caching Git Directories

Caching entire `.git` or `.git/modules` directories can preserve stale refs, remote URLs, local config, and old checkout states. Without commit/URL/toolchain cache keys and integrity verification, builds may use stale or wrong versions. **Never cache credentials/tokens**, and do not share caches across different trust boundaries.

Prefer package manager caches or versioned artifacts if the goal is faster dependency downloads. If caching Git object databases is unavoidable, separate object caches from credentials/config, key on trusted sources, and verify Gitlinks before building.

## 13. Submodule Update Workflow in PRs

A dependency change involves **two PRs/review units**:

1. A PR in the dependent repository to modify source and create a new commit.
2. A PR in the superproject to update the Gitlink to that new commit.

```mermaid
flowchart TD
    A["Developer creates branch in shared-contracts"]
    B["Dependency PR + tests + review"]
    C["Merge commit S8 into dependent repository"]
    D["Checkout/update superproject to S8"]
    E["Stage Gitlink deps/shared-contracts"]
    F["checkout-api PR shows old → new commit"]
    G["Integration tests + review"]
    H["Merge superproject"]
    A --> B --> C --> D --> E --> F --> G --> H
```

### 13.1. Updating the Gitlink After the Dependency Merges

```bash
# In superproject, after the dependency PR is merged.
git submodule update --init --remote deps/shared-contracts

# Confirm selected commit.
git -C deps/shared-contracts log -1 --oneline
git -C deps/shared-contracts status --short

# Record new Gitlink in index.
git add deps/shared-contracts
git diff --cached --submodule

git commit -m "Update shared contracts dependency"
git push -u origin feature/update-shared-contracts
```

Create a Bitbucket PR for the superproject. Reviewers should check:

- Was the new commit merged/reviewed in the dependent repository?
- Do changes impact API/ABI/schemas?
- Did superproject CI test against the new commit?
- Will deployment environments pull the exact reviewed Gitlink?
- Do release notes/lockfiles/other package metadata need updates?

### 13.2. Do Not Let Dependencies Drift with Branches in Production

A submodule's `main` branch can change continuously. If production builds use `--remote`, outputs depend on build time rather than solely the superproject commit. For release builds:

- Pin an exact commit in the superproject.
- Record the submodule SHA in build metadata/provenance.
- Review and merge Gitlinks like dependency upgrades.
- Use tags/release names for human readability, while the Gitlink SHA remains the authoritative content identifier.

## 14. Securing URLs, Credentials, and Submodule Config

### 14.1. Never Store Secrets in `.gitmodules`

**Do not commit URLs containing tokens/passwords**:

```ini
# UNSAFE: token committed into repository.
[submodule "shared-contracts"]
    path = deps/shared-contracts
    url = https://user:secret-token@bitbucket.org/acme-eng/shared-contracts.git
```

If such a URL was committed:

1. Revoke/rotate the token immediately.
2. Check Git history: removing the line in a new commit does not remove the secret from older commits.
3. Follow secret-exposure incident procedures, including caches/forks/clones.
4. Replace the URL with SSH or clean HTTPS.

### 14.2. Reviewing `.gitmodules` Changes

Submodule URLs are source code that controls where CI connects. When a PR changes `.gitmodules`, reviewers must:

- Verify the hostname/namespace belongs to the organization or an approved vendor.
- Check the new repository has proper owner, license, and permissions.
- Ensure it does not downgrade to unencrypted HTTP or embed credentials.
- Check nested submodules and any redirects/URL rewrites.
- Verify pipelines will not send credentials to untrusted hosts.
- Never relax global Git protocol policies to permit arbitrary protocols.

Git allows standard protocols such as HTTPS/SSH by default; others are restricted or require explicit opt-in. Do not set `protocol.allow=always` or `protocol.file.allow=always` globally just to work around submodule errors. If an environment truly needs a special protocol, scope the setting tightly and review the URL source.

### 14.3. Keep Tokens Out of Logs and Process Arguments

When using HTTPS tokens:

- Use secured variables or a secret manager.
- Prefer credential helpers/interactive prompts or controlled askpass mechanisms.
- Never enable `set -x` around secret handling.
- Never echo URLs containing tokens.
- Never store `.git/config` containing tokens inside artifacts/caches.
- Revoke tokens once no longer needed or if exposure is suspected.

### 14.4. Separate Dependency Read Access from Write Access

CI normally only needs to clone dependencies. Therefore:

- Use Read-only repo Access keys or Read repo access tokens.
- Never grant repo Write/Admin to build pipelines.
- Grant Write to dependency-update bots only with a clear use case, branch protection, and independent review.
- If a project access key/token covers multiple dependencies, list all repositories that credential can read.

## 15. Updating URLs and Handling Moved Repositories

When a dependent repository moves workspaces or changes its slug:

1. Confirm the new URL from the Bitbucket **Clone** button.
2. Update the URL in `.gitmodules` via a superproject PR.
3. Synchronize local configuration:

```bash
git submodule sync --recursive
git submodule update --init --recursive
```

`git submodule sync` updates URLs inside `.git/config` for initialized submodules to match `.gitmodules`. It does not automatically create Read permissions or credentials for the new URL.

If a URL needs overriding only in a single local environment, edit `submodule.<name>.url` in `.git/config` without modifying `.gitmodules`. However, teammates and CI still use the committed URL; this is not a team-wide official URL change.

## 16. Removing a Submodule Properly

### 16.1. Deleting from the Superproject

To remove a submodule completely:

```bash
# Inside the superproject.
git submodule deinit -f -- deps/shared-contracts
git rm -f deps/shared-contracts

# Inspect .gitmodules and staged changes.
git status
git diff --cached
git commit -m "Remove shared contracts submodule"
```

Git stages removing the Gitlink and updates `.gitmodules` appropriately. After committing, fresh clones will no longer declare this submodule.

### 16.2. Deinit vs. Remove

| Command | Effect |
| --- | --- |
| `git submodule deinit deps/shared-contracts` | Unregisters locally in `.git/config` and deletes submodule working tree; does not remove the Gitlink from the superproject. |
| `git rm deps/shared-contracts` | Removes Gitlink from index/working tree and updates `.gitmodules` when appropriate; requires committing superproject changes. |
| `git submodule update --init` | Re-initializes a declared submodule if needed. |

Use `deinit` alone only to drop a local checkout; use `git rm` and commit to **remove the dependency from the main repository**. Never run `deinit -f` when the submodule has unsaved local edits.

### 16.3. Revoking Permissions After Dropping a Dependency

After removing a submodule from the superproject:

- Check whether other pipelines/repositories still use the key/token.
- Revoke unneeded access keys/tokens.
- Remove related secured variables and runner configuration.
- Do not delete the dependent repository if other consumers remain.
- Update owners and dependency inventories.

## 17. Troubleshooting: Common Submodule Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Superproject clone succeeds but submodule folder is empty. | Submodule not initialized/updated. | Run `git submodule update --init --recursive`. |
| Pipelines lacks submodule even though local works. | Pipelines does not auto-clone/init submodules during Build setup. | Configure auth and run `git submodule update --init` in the step script. |
| `Permission denied (publickey)`. | Pipelines public key missing from dependent repo Access keys, or wrong URL/host. | Check SSH key, host, Clone URL, and Access keys. |
| `Repository not found`/404. | Wrong workspace/repo slug or private repo lacks Read permission. | Verify URL and dependent repository read permissions. |
| `Authentication failed` over HTTPS. | Invalid/expired token, wrong username, or stale credential cache. | Use scoped repo access token, username `x-token-auth`, safely clear stale credentials. |
| Old CI docs ask for an App password. | Guide is outdated post-deprecation. | Use current API/access tokens or SSH Access keys. |
| `Host key verification failed`. | Host key untrusted or changed unexpectedly. | Verify fingerprint/`known_hosts`; never disable verification. |
| `git submodule status` shows `-`. | Not initialized. | `git submodule update --init`. |
| `git submodule status` shows `+`. | Checked-out commit differs from Gitlink. | Re-checkout pinned commit or stage reviewed new Gitlink. |
| `git submodule status` shows `U`. | Submodule merge conflict. | Pick right commit, check out submodule, stage Gitlink after review. |
| CI pulls unexpected newer dependency commit. | Script uses `--remote` or explicitly checks out branch. | Use pinned commits and remove auto remote updates in builds. |
| `not our ref` or unable to fetch SHA. | Gitlink commit unreachable/remote rewritten or missing permission. | Confirm commit exists, remote is right, branch/tag retains commit, and Read permission holds. |
| Nested submodule missing contents. | Missing `--recursive` or nested repo lacks auth. | `git submodule update --init --recursive`, grant access per level. |
| Build too slow with many submodules. | Fetching huge/unneeded history or too many repos. | Use pathspecs, shallow clones, `--jobs N`, trim dependencies. |
| Shallow update fails to retrieve pinned commit. | Commit outside shallow window/remote won't serve at that depth. | Increase depth or use full history as needed. |
| Second pipeline step lacks submodule. | Steps run in isolated containers/filesystems. | Re-init in each step needing it or pass packaged artifacts. |
| Changed URL yet CI still uses old URL. | Local `.git/config` not synced to `.gitmodules`. | `git submodule sync --recursive`, then update. |
| Dependent repo moved workspaces. | Old `.gitmodules` URL and old access keys/tokens. | PR to update URL, grant Read in new repo, update CI. |
| `git submodule update` asks for disallowed protocol. | URL uses protocol blocked by Git defaults. | Check URL/protocol, use HTTPS/SSH; never set global `protocol.allow=always`. |

### 17.1. Six-Step Investigation Sequence

1. **Gitlink:** Does the superproject SHA correspond to an existing commit in the dependent repository?
2. **URL:** Does `.gitmodules` specify the right workspace/repository/path and protocol?
3. **Identity:** Which SSH key, access token, or credential helper is Git using?
4. **Permission:** Does that identity have Read on the dependent repository and all nested repositories?
5. **Pipeline:** Did the step run `git submodule update`, in the right step, with runner network/`known_hosts`?
6. **Performance:** Are clone depth, nested depth, submodule count, and jobs appropriate?

Never make a dependent repository Public or grant Admin solely to work around 401/403 errors.

## 18. Comprehensive Lab Exercise

### 18.1. Sandbox Context

Create two hypothetical repositories in a test workspace:

- Superproject: `checkout-demo`.
- Submodule: `shared-contracts-demo`.

The submodule contains only a single file `contracts/version.txt` with value `v1`. Do not use real company source code, tokens, or data.

### 18.2. Create the Dependent Repository

In `shared-contracts-demo`:

1. Create `contracts/version.txt` containing `v1`.
2. Commit and push to `main`.
3. Confirm the repository is Private and the practitioner has Read access.

### 18.3. Add Submodule to Superproject

In `checkout-demo`:

```bash
git clone git@bitbucket.org:acme-lab/checkout-demo.git
cd checkout-demo

git submodule add \
  git@bitbucket.org:acme-lab/shared-contracts-demo.git \
  deps/shared-contracts

git add .gitmodules deps/shared-contracts
git commit -m "Add shared contracts demo submodule"
git push
```

### 18.4. Verify Clone and Pinned Commit

```bash
git clone --recurse-submodules \
  git@bitbucket.org:acme-lab/checkout-demo.git \
  checkout-demo-check

cd checkout-demo-check
git submodule status --recursive
cat deps/shared-contracts/contracts/version.txt
git -C deps/shared-contracts rev-parse HEAD
```

Record the submodule's SHA. This is the dependency version pinned by the superproject commit.

### 18.5. Test Modifying the Dependent Repository

1. Open a PR in `shared-contracts-demo` changing `version.txt` to `v2`.
2. Review, merge, and note the new SHA.
3. Return to the superproject and run:

```bash
git submodule update --init --remote deps/shared-contracts
git -C deps/shared-contracts rev-parse HEAD
git add deps/shared-contracts
git diff --cached --submodule
```

4. Open a PR in `checkout-demo` updating the Gitlink.
5. Verify CI/integration tests and review the new dependency commit before merging.

### 18.6. Granting Permissions to Pipelines

1. In `checkout-demo`, open **Repository settings → Pipelines → SSH keys** and generate a key.
2. Copy the public key.
3. In `shared-contracts-demo`, open **Repository settings → Access keys** and add the public key.
4. In the pipeline step needing the dependency, run:

```yaml
image: atlassian/default-image:5

pipelines:
  default:
    - step:
        name: Verify private submodule
        script:
          - git submodule update --init --recursive
          - test -f deps/shared-contracts/contracts/version.txt
          - cat deps/shared-contracts/contracts/version.txt
```

5. Run the pipeline and verify checkout succeeds.
6. In the sandbox, test removing the public key from the dependent repository's Access keys and re-run. The pipeline must fail to clone the private submodule; restore the key after testing.

### 18.7. Performance Testing

Run twice:

```bash
# Baseline configuration.
time git submodule update --init --recursive

# When there are multiple submodules and commits permit shallow fetches.
time git submodule update --init --recursive --depth 1 --jobs 2
```

Record timings, submodule count, and results. If the dependent repository has only one small commit, the difference may be negligible; the lesson is **measuring real data**, not optimizing by guesswork.

### 18.8. Results Matrix

| Case | Action | Expected Result |
| --- | --- | --- |
| S01 | Clone superproject without recurse. | Gitlink present, but submodule working tree uninitialized. |
| S02 | Run `git submodule update --init`. | Checks out exact pinned commit. |
| S03 | Compare submodule SHA and Gitlink. | SHAs match. |
| S04 | Merge new commit in dependent repo without updating superproject. | Superproject still uses old SHA. |
| S05 | Use `--remote`, stage Gitlink, inspect diff. | Gitlink updates to new commit, requiring a superproject PR. |
| S06 | Pipeline key present in dependent repo Access keys. | CI clones private submodule successfully. |
| S07 | Remove key from dependent repo in sandbox. | CI cannot read private submodule. |
| S08 | Add nested submodule. | `--recursive` needs auth for each nested repository. |
| S09 | Shallow fetch lacks enough history. | Increase depth/full history as needed. |
| S10 | Run `git submodule status --recursive`. | Distinguishes uninitialized, mismatched SHA, and conflict states. |

**Passing criteria:** Learner explains commit pinning, proves read access to the dependent repository is granted separately, configures CI to clone dependencies with read-only credentials, and identifies impacts of shallow/recursive/parallel fetches.

## 19. Team Submodule Management Checklist

**Dependency Design**

- [ ] Justified need for independent repository; compared against monorepo/package registry/subtree.
- [ ] Each submodule has an owner, description, license, and release cadence.
- [ ] Paths and URLs in `.gitmodules` are clear and contain no credentials.
- [ ] Gitlink commits are reviewed and explicitly pinned.
- [ ] Nested submodules declared/inventoried, avoiding unnecessary dependency trees.

**Access Permissions**

- [ ] Users/CI have Read on every needed dependent repository.
- [ ] Private repositories are never made Public to fix CI failures.
- [ ] Repo Access keys or repo tokens used when only one repository is needed.
- [ ] Project keys/tokens used only when multiple repos in the same project are needed.
- [ ] Workspace credentials are not overly broad.
- [ ] Credentials have owners, expiry/rotation, and a revoke playbook.
- [ ] Legacy App passwords not used; migrated to current token/key mechanisms.

**Pipelines and Performance**

- [ ] Pipeline steps needing submodules explicitly run `git submodule update --init`.
- [ ] Pipeline SSH public key added to dependent repo Access keys.
- [ ] All nested repos have appropriate read access.
- [ ] `clone.depth` and submodule `--depth` distinguished.
- [ ] Only required dependencies initialized; `--jobs` tuned moderately.
- [ ] Caches contain no credentials or sensitive Git configs.
- [ ] CI verifies `git submodule status --recursive` and Gitlink SHAs.

**Review and Operations**

- [ ] Dependency PRs reviewed in the dependent repository.
- [ ] Superproject PRs review Gitlink updates and integration tests.
- [ ] `--remote` not used automatically in reproducible release builds.
- [ ] URL changes updated via PR and `git submodule sync`.
- [ ] Process exists to remove/deinit, revoke keys/tokens, and update inventories.

## 20. Self-Check Questions

**Question 1.** What is a Git submodule?  
**Answer:** An independent Git repository referenced by a superproject via path and commit ID, rather than copying its entire code history into the main repository.

**Question 2.** Does a Gitlink store source content or a commit ID?  
**Answer:** The submodule commit ID that the superproject requires checking out.

**Question 3.** Which file stores submodule paths and URLs?  
**Answer:** `.gitmodules` at the root of the superproject.

**Question 4.** When a submodule's `main` branch advances from S6 to S7, does the superproject automatically use S7?  
**Answer:** No. The superproject continues pinning S6 until its Gitlink is updated and committed.

**Question 5.** Which command initializes and updates submodules?  
**Answer:** `git submodule update --init --recursive`.

**Question 6.** Why is a submodule usually in detached HEAD after an update?  
**Answer:** Git checks out the exact commit recorded by the superproject rather than necessarily checking out a branch.

**Question 7.** How does `git submodule update --remote` differ from a regular update?  
**Answer:** `--remote` follows the remote-tracking branch instead of the commit SHA pinned by the superproject; used for deliberate dependency upgrades.

**Question 8.** Should `--remote` run in every production build?  
**Answer:** Not if reproducible builds are needed; use a reviewed pinned Gitlink commit.

**Question 9.** Does Read access on the superproject automatically grant Read on a private submodule?  
**Answer:** No. The dependent repository has separate permissions.

**Question 10.** What permission does a Bitbucket Cloud Repository Access key grant?  
**Answer:** Read-only access on the repository where the key is attached.

**Question 11.** Can a superproject's Pipelines SSH key automatically read every repo in the same workspace?  
**Answer:** No. Its public key must be added to the dependent repository's Access keys or use another Read mechanism.

**Question 12.** Why must Pipelines run `git submodule update` inside scripts?  
**Answer:** Bitbucket Pipelines does not automatically clone/init submodules during step Build setup.

**Question 13.** If Step A cloned the submodule, is it guaranteed available in Step B?  
**Answer:** No. Steps have separate environments/containers; each step needing the dependency must fetch it or receive an appropriate artifact.

**Question 14.** Can tokens be committed into `.gitmodules` URLs?  
**Answer:** No. Tokens will leak in Git history, logs, and clones; use SSH keys or secret/credential helpers.

**Question 15.** Are App passwords still usable after 09/06/2026?  
**Answer:** No. Atlassian stopped new creation on 09/09/2025 and disabled old App passwords on 09/06/2026.

**Question 16.** Does Pipelines `clone.depth` replace `git submodule update --depth`?  
**Answer:** No. One controls superproject cloning, while the other controls submodule fetching/cloning.

**Question 17.** Is `--jobs 4` always faster?  
**Answer:** No. Higher concurrency can cause network, CPU, disk, or rate-limit bottlenecks.

**Question 18.** What does `+` mean in `git submodule status`?  
**Answer:** The currently checked-out submodule commit differs from the commit recorded by the superproject.

**Question 19.** When changing a submodule URL, which command syncs local configuration?  
**Answer:** `git submodule sync --recursive`, followed by updating the submodule.

**Question 20.** To completely remove a submodule from a superproject, is running `git submodule deinit` enough?  
**Answer:** No. `deinit` only unregisters/removes the local working tree; you must `git rm` the Gitlink, update `.gitmodules`, and commit the superproject.

## 21. Key Takeaways

A Git submodule is a **commit-pinned Git dependency**, not an auto-updating branch. The superproject maintains Gitlinks and `.gitmodules`; when the dependency changes, the dependent repository gets its own PR/review, and the superproject updates the Gitlink in a separate PR. On Bitbucket Cloud, Read on the main repository does not grant Read on dependent repositories. **Read-only SSH Repository Access keys** are a narrow option for CI clones; project-level keys/tokens should only be used when multiple repos in the same project are genuinely needed. Bitbucket Pipelines does not auto-init submodules in Build setup: configure auth and run `git submodule update --init --recursive` in every step needing the dependency. Optimize using selective fetches, shallow history when suitable, and moderate jobs; never trade away authentication, Gitlink pinning, or reproducibility for speed.

### Official References

- [Git — git-submodule](https://git-scm.com/docs/git-submodule): add/init/update/status/sync/deinit, detached HEAD, `--remote`, recursive, and depth/jobs.
- [Git — gitmodules](https://git-scm.com/docs/gitmodules): `.gitmodules` structure, paths, absolute/relative URLs, branch, and shallow settings.
- [Git — gitsubmodules](https://git-scm.com/docs/gitsubmodules): superproject, Gitlink, and submodule repository model.
- [Atlassian — Git Submodule not being cloned in Bitbucket Pipeline build](https://support.atlassian.com/bitbucket-cloud/kb/git-submodule-not-being-cloned-in-the-pipeline-build/): Pipelines does not auto-clone submodules; configure SSH keys/Access keys and init in scripts.
- [Atlassian — Set up Repository Access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): read-only SSH keys for private repositories and build automation.
- [Atlassian — Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/): scope differences across access key tiers.
- [Atlassian — Use multiple SSH keys in your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/use-multiple-ssh-keys-in-your-pipeline/): adding a pipeline's public key to another Bitbucket repository and managing multiple keys.
- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): repository/project/workspace tokens, scopes, expiry, revocation, and limits.
- [Atlassian — Access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/): repository-scoped tokens and Git HTTPS.
- [Atlassian — Access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/): project tokens, Premium tier, and project repository scope.
- [Atlassian — Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/): Git CLI, username `x-token-auth`, and passing tokens via prompt/credential.
- [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): clone depth, default 50 commits, and Pipelines clone options.
- [Atlassian — Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): App passwords stopped creation 09/09/2025 and disabled 09/06/2026.
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): HTTPS/SSH URLs and Git authentication in Bitbucket Cloud.
