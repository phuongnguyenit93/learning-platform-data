# Importing a repository from another Git service into Bitbucket Cloud

> **Chapter:** Repositories  
> **Module:** `COLLABORATION_BITBUCKET` — learn collaborative development management on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security.  
> **Scope:** Moving an **existing Git repository** from GitHub, GitLab, a self-hosted Git server, or another Git service to **Bitbucket Cloud**. For SVN and non-Git version control systems, conversion to Git is required first.

A team developing `payment-api` on GitHub wants to migrate to Bitbucket Cloud to share a workspace, project, review rules, and Bitbucket Pipelines. If they simply download the current code as a ZIP archive and make a new commit, the team will lose commit history and branch relationships. **Importing a Git repository** aims to bring that history to a new Git location, and then reconfigure features specific to the hosting platform.

This lesson explains two approaches: **Importing a repository via the Bitbucket UI** and **cloning/pushing via Git**. Both require data verification and collaboration setup after import.

## 1. Learning outcomes

After this lesson, you can:

1. Distinguish Git data (commits, branches, tags, files) from hosting service data (PRs, issues, permissions, webhooks, pipelines).
2. Prepare the source, workspace, project, access permissions, and authentication credentials before importing.
3. Import a Git repository through the Bitbucket Cloud interface.
4. Use `git clone --mirror` combined with `git push --all` and `git push --tags` when migrating via the command line.
5. Verify branches, tags, history, the default branch, and Git LFS; identify common issues.
6. Plan user cutover to the new repository and reconfigure permissions, branch restrictions, code reviews, and CI/CD without losing changes during transition.

**Practice prerequisites:** An account with read access to the Git source; permission to create repositories in the target project or a repository pre-created by an administrator; Git installed if practicing via CLI. Examples in this lesson use hypothetical workspaces and URLs; substitute real details in your practice environment.

## 2. Understanding exactly what "importing a repository" means

A Git repository stores commit objects and references such as branches/tags. A Git hosting service (GitHub, GitLab, Bitbucket) additionally manages accounts, access permissions, and many objects outside Git history.

```text
GitHub / GitLab / Git server
│
├── Git repository
│   ├── Commits and change history
│   ├── Branches
│   ├── Tags
│   └── Source files (README, code, config, ...)
│          │
│          └── Import Git data ─────────────► Bitbucket Cloud repository
│
└── Platform data (managed separately)
    ├── Pull/Merge Requests + comments and approvals
    ├── Issues, milestones, project boards
    ├── Users/groups, branch protection, secrets
    ├── CI runs/artifacts, pipelines, deployments
    └── Webhooks, integrations, access tokens
                  │
                  └── Inventory and migrate/reconfigure separately if needed
```

| Data type | Standard Git import | Additional action needed |
| --- | --- | --- |
| Commit history and file contents | **Yes**, for transferred Git refs | Cross-check commit IDs and source code |
| Git branches and tags | **Transferable**, requires thorough verification | Verify critical branches/tags |
| Repository default branch | Branch name transfers, but **default branch setting** must be verified | Set the correct default branch in Bitbucket |
| Old Pull/Merge requests, comments, approvals, tasks | **Not transferred by standard Git import** | Archive, close, or migrate separately per plan |
| Platform issues, wikis, discussions, vendor release notes | **Not imported as Git data by default** | Export/import or rebuild by type |
| Pipeline runs, logs, artifacts, and secrets | **No** | Configure Bitbucket Pipelines and store new secrets |
| User permissions, reviewers, branch protection, webhooks | **No** | Recreate according to workspace/project/repo policy |
| **Git LFS** objects | **Not automatically transferred by the web importer** | Transfer LFS objects separately |
| Git submodules | `.gitmodules` file and related commits live in Git | Check URLs and permissions on child repositories |

**Key takeaway:** "Import succeeded" means the Git code arrived as reported by the tool. It does **not** mean the entire GitHub/GitLab ecosystem was migrated. An old pull request does not automatically become a new pull request in Bitbucket just because its commits exist at the destination.

### How import differs from clone, fork, mirror, and version conversion

| Operation | Purpose |
| --- | --- |
| **Import repository** | Bitbucket fetches Git code from another service to create a repository on Bitbucket |
| **Clone** | Creates a local Git copy; a regular clone is primarily for development |
| **Mirror clone** (`git clone --mirror`) | Copies Git refs in a mirror configuration, suitable as the source copy for Git migration |
| **Push** | Sends selected commits and refs to a target repository |
| **Fork** | Creates a repository linked to an upstream repository in a fork-based collaboration model |
| **SVN → Git conversion** | Converts another version control system to Git before importing |

If the goal is purely to transfer Git code and history, prefer the importer or the mirror/push approach. If the organization needs to preserve PRs, issues, and review histories, establish a **separate metadata migration project** before choosing tools.

## 3. Preparing before import

Hypothetical example:

| Attribute | Source | Destination |
| --- | --- | --- |
| Platform | GitHub | Bitbucket Cloud |
| Repository | `acme-platform/payment-api` | `payment-api` |
| Git URL | `https://github.com/acme-platform/payment-api.git` | `git@bitbucket.org:commerce-team/payment-api.git` |
| Workspace | Not applicable | `commerce-team` |
| Project | Not applicable | `PAYMENTS` |
| Visibility | Private | Private |
| Desired default branch | `main` | `main` |

### 3.1. Inventorying what must be preserved

Before taking action, record:

- Exact source clone URL (HTTPS or SSH), Git provider, and source read permissions.
- Target workspace/project, repo name/slug, and who has permission to create the repo/configure settings.
- Default branch, important branches (`main`, `release/*`), and release tags.
- Open PRs, critical issues, unfinished reviews, wiki docs, and release artifacts to retain.
- Whether Git LFS, Git submodules, Git hooks, GitHub Actions/GitLab CI, webhooks, or secrets are used.
- Repository size, large files, and whether history contains secrets or data prohibited in the new storage location.

**Do not import directly into a target repository that already holds code to keep** without checking for conflicts and backing up. For the practice exercise, create an empty target repository and set it to private.

### 3.2. Permissions and credentials

**At the source:** public repositories generally allow unauthenticated reading; private repositories require valid clone permissions and credentials supported by the provider, such as a GitHub/GitLab **personal access token (PAT)** or an authorized SSH key.

**At Bitbucket:** you need permission to create a repository in the project, or ask someone with permission to create the target repository. For terminal push methods, the account/credentials must have write permission on the target repository. Branch restriction policies can also block pushes to protected branches.

Use tokens with **minimal read scope**, short expiration, and grant access only to the source being imported. Never write PATs into documentation, commits, issues, screenshots, shared URLs, or saved scripts. For Git over HTTPS, use a credential manager or secure credential prompt; for SSH, verify keys and host keys per organizational procedure.

### 3.3. Choosing a cutover strategy

For teams still pushing code to the old source, decide on an **official cutover window**:

1. **Inventory and back up** the source.
2. **Test-import** into the target repo to uncover permission, size, LFS, branch, and tag issues.
3. **Pause pushes/merges** at the source during the official cutover window.
4. **Run the final import/transfer**, verifying refs and essential files.
5. **Configure permissions and CI/CD at the destination**, and run basic verification tests.
6. **Announce the remote switch**, update integrations, and guide the team onto Bitbucket.

If the source continues receiving commits right after import, **Bitbucket does not automatically stay in continuous sync** with those changes. Allowing writes in two places easily causes history divergence; clearly designate the canonical source of truth after cutover.

## 4. Method A — Importing via the Bitbucket Cloud UI

Use this method when Bitbucket can reach the source URL and the provider supports authentication through the import UI.

### 4.1. Step-by-step procedure

1. Log in to `https://bitbucket.org/` and verify the target workspace.
2. Select **Create → Repository**. On the create repository screen, select **Import repository**.
3. Enter the source Git **URL**, e.g., `https://github.com/acme-platform/payment-api.git`. Some UI variants also offer a **Source/provider** selector.
4. For private repositories, expand **Requires authorization** if displayed; enter the appropriate credentials. GitHub/GitLab typically require a **personal access token** rather than an account password.
5. Select the target **Workspace** `commerce-team` and **Project** `PAYMENTS`.
6. Enter the **Name** for the new repository, e.g., `payment-api`.
7. Confirm the repository is set to **private**; choose public only when code publication is approved.
8. Double-check the source URL, target workspace/project, and permissions; click **Import repository**.
9. When the UI reports completion, open the new repository to inspect **Source**, **Branches**, **Commits**, and **Tags**.

Depending on the source/UI, you may encounter additional fields such as repository type and advanced settings. Follow the actual field labels shown. Do not paste passwords/tokens into the repository description field.

```text
Source                      Bitbucket Cloud
------------------------    -----------------------------
Git URL (GitHub/GitLab)  -> Workspace: commerce-team
Credentials (if needed)  -> Project: PAYMENTS
                            Repository: payment-api
                            Visibility: Private
                            [Import repository]
```

### 4.2. Public repository example for practice

Use an approved public Git repository as the source. No PAT is needed if the public URL allows anonymous cloning.

- Source URL: copy from the **Code/Clone** button on the source Git service.
- Workspace/project: your practice workspace.
- Repository name: choose a clear name, such as `git-import-practice`.
- Visibility: **Private** to avoid accidentally republishing source data.
- After import: open **Commits**, pick an old commit, and verify its hash against the source; also inspect the branch/tag lists.

Do not use a company repository containing secrets or client data for practice exercises.

### 4.3. When might the importer not be suitable?

- The source server is behind a VPN/firewall or allows only internal access, so **Bitbucket's import service** cannot connect.
- The source's authentication scheme is incompatible with the import UI.
- The repository contains **Git LFS objects**, because the web importer does not automatically transfer them.
- The team needs to cherry-pick exactly which branches/tags are transferred, or inspect Git refs before pushing.
- The source is not Git yet, such as Subversion, requiring a separate conversion step.

In those cases, consider the terminal Git method in the next section.

## 5. Method B — Migrating with Git mirror clone and push

Suitable for GitHub, GitLab, Azure DevOps Git, self-hosted Git servers, or any source that the Git client on your migration machine can clone. Run these steps on a machine with access to **both source and destination**.

### 5.1. Create an empty target repository

In workspace `commerce-team`, project `PAYMENTS`, create a **private** repository named `payment-api`.

- If the UI asks to create a README, choose **not to create a README** to keep the new repository empty.
- Do not add an initial commit, `.gitignore`, or license at the destination.
- Copy the target's **Git clone URL** from the **Clone** button.
- Configure an SSH key/credential manager with write permission so `git push` succeeds.

If the target repo already exists and has commits, do not force-push into it. Analyze the branches and choose a merge strategy or create a fresh empty repo.

### 5.2. Copy Git data from the source

Below is an example with a GitHub source and Bitbucket destination. Replace all identifiers with actual URLs:

```bash
# Step 1: create a mirror copy of the source on the migration machine.
git clone --mirror https://github.com/acme-platform/payment-api.git payment-api.git

# Step 2: enter the bare Git repository.
cd payment-api.git

# Step 3: inspect where it points and list refs.
git remote -v
git show-ref

# Step 4: add the target remote; keep origin pointing to the source.
git remote add bitbucket git@bitbucket.org:commerce-team/payment-api.git

# Step 5: push branches, then tags, to the empty repo.
git push bitbucket --all
git push bitbucket --tags
```

**Command breakdown:**

- `git clone --mirror` creates a bare Git repository containing refs from the source; the `payment-api.git` folder has no working tree like a regular clone.
- `git show-ref` displays the references present in the mirror copy.
- `git remote add bitbucket` defines the destination remote name without altering the source `origin`.
- `git push bitbucket --all` pushes all **local branches**.
- `git push bitbucket --tags` pushes **tags**. Do not assume `--all` automatically includes tags.

This approach deliberately uses `--all` and `--tags` to transfer standard branches/tags while avoiding provider-specific internal refs. In this practice, **do not use `git push --mirror`** on a repository that already contains data, because a mirror push can delete refs at the destination to match the source and push unwanted refs.

> **Warning on developer machines:** If you are not certain that `payment-api.git` is a fresh bare/mirror clone, run `git remote -v` and `git show-ref` before pushing. In particular, never alter the `origin` URL of an active working repository used by teammates without a migration plan.

### 5.3. If the source changes after the initial mirror

During dry runs, the source repo may continue receiving commits. **Freeze changes at the source**, then take a fresh mirror or update the mirror, push the required branches/tags, and verify.

Running `git fetch -p origin` inside a **mirror clone** updates refs according to the mirror fetch config. Check the state of both source and destination, and never automatically force-push or delete refs on Bitbucket once people have started working on the destination. For the official cutover, it is best **not to let the team push to the destination until verification finishes**.

### 5.4. If you only have a regular working clone

Inside a standard working Git repository, you can run:

```bash
git remote -v
git remote add bitbucket git@bitbucket.org:commerce-team/payment-api.git

# Push only verified local branches.
git push bitbucket --all
git push bitbucket --tags
```

**Limitation:** a regular working clone may only have a subset of local branches; `git push --all` does not automatically convert every remote-tracking branch into a local branch. Therefore, when the goal is to transfer **complete branch history**, prefer a mirror clone or verify every ref individually.

Never use `git init` + copying folders as a way to migrate Git history: that only creates a brand-new history and discards the original commits.

## 6. Special cases: Git LFS, submodules, and non-Git sources

### 6.1. Git LFS requires transferring objects separately

Git LFS stores **pointers** in Git and large file contents in LFS object storage. According to Atlassian Support documentation, Bitbucket's **Import repository** tool does not automatically carry over LFS objects from the source. Without transferring them separately, users cloning the new repo may see pointer files or encounter errors downloading real file contents.

After Git refs have been transferred, here is an example of handling LFS from an independent working clone with read access to source LFS:

```bash
# Machine with Git LFS installed, using a working clone of the source.
git clone https://github.com/acme-platform/payment-api.git payment-api-lfs
cd payment-api-lfs

# Verify Git LFS is ready and fetch objects across accessible refs.
git lfs version
git lfs fetch --all origin

# Push LFS objects to Bitbucket; does not rewrite Git history.
git remote add bitbucket git@bitbucket.org:commerce-team/payment-api.git
git lfs push --all bitbucket
```

Once finished, **clone the repository from Bitbucket on another machine** and inspect an actual LFS file; seeing only pointers in Git is not enough to prove large file data is complete.

**Distinction:** migrating **existing LFS objects** is not the same as **converting regular Git files to Git LFS**. The latter usually requires rewriting history, changes commit hashes, and carries high risk; do not perform it during a standard import without a separate plan.

### 6.2. Git submodules

If the source repo contains `.gitmodules`, the contents of `.gitmodules` will be transferred with Git. However, URLs may still point to GitHub/GitLab:

```ini
[submodule "shared-config"]
    path = shared-config
    url = https://github.com/acme-platform/shared-config.git
```

After migration, decide whether to keep the old submodule source or migrate the submodule repo to Bitbucket as well and update the URL in a **new reviewed commit**. Verify read permissions for CI runners and developers; importing a parent repo does not automatically import child repos.

### 6.3. If the source is SVN or another system

Subversion sources do not share native Git refs/commits structures. Convert SVN to Git using an appropriate tool first, verify that history and branches/tags mapped accurately, and then import the resulting Git repository into Bitbucket. Do not run `git clone --mirror` directly against an SVN URL as if it were a Git remote.

## 7. Post-import verification: do not stop at "Success"

When the importer reports completion or the push command exits with success, you must prove that the new repository contains the **correct data** and is **ready for the team to continue development**.

### 7.1. Cross-checking Git refs and commits

From a machine with read access to both sides, run:

```bash
# List branches at source and destination.
git ls-remote --heads https://github.com/acme-platform/payment-api.git
git ls-remote --heads git@bitbucket.org:commerce-team/payment-api.git

# List tags at source and destination.
git ls-remote --tags https://github.com/acme-platform/payment-api.git
git ls-remote --tags git@bitbucket.org:commerce-team/payment-api.git
```

Compare **ref names** and **commit hashes**; for annotated tags, `ls-remote --tags` may also print `^{}` lines pointing to the tagged commit. When history has not been rewritten, the corresponding commit/tag hashes must match for all migrated refs.

If there are many refs, output results to temporary files *outside the repository*, normalize, and diff them; avoid posting sensitive info to public channels.

### 7.2. Test cloning from Bitbucket

Do not just inspect the file list on the web UI. Clone from Bitbucket Cloud into a fresh directory:

```bash
git clone git@bitbucket.org:commerce-team/payment-api.git payment-api-check
cd payment-api-check

git branch -a
git log -5 --oneline
git tag --list
git status
```

Then check out a release tag and a key branch to inspect files; run the build/test commands defined by the repository. If LFS is used, open an actual LFS file to verify its content downloaded properly.

### 7.3. Post-migration verification checklist

| Item | Passing evidence | If failed |
| --- | --- | --- |
| Workspace, project, visibility | Repo is in the right location and private/public matches policy | Fix location/permissions via admin |
| Default branch | UI opens on `main` or designated branch | Set the right **default branch** |
| Branches | All branches to keep exist in Bitbucket | Check mirror refs and push |
| Tags | Critical release tags match names/hashes | `git push bitbucket --tags`, check permissions |
| Commit history | Sample commit SHAs and contents match source | Check for incomplete import or history rewrite |
| LFS | Destination clone downloads real LFS files | Fetch/push LFS objects separately |
| Submodules | URLs and access permissions are valid | Migrate child repos / update `.gitmodules` |
| Build/test | Tests pass on a clone from Bitbucket | Check environment configuration |
| New PRs and reviews | Appropriate default reviewers, merge checks, branch restrictions exist | Configure at project/repository level |
| Pipelines | First build runs and logs are readable | Create Pipelines config, variables, and runners |
| Webhooks/deployments | Integrations receive proper events from the new repo | Update URL, secret, and endpoints |

A matching commit SHA does **not** replace verifying permissions and CI; a green pipeline does **not** prove old PRs were imported. Each category of data requires its own evidence.

## 8. Reconfiguring collaboration and delivery on Bitbucket

The goal of the `COLLABORATION_BITBUCKET` module is to use the newly imported repository so the team can review, control changes, and deliver safely. Hosting settings must be configured separately after Git data is in place.

### 8.1. Workspace, project, and access permissions

- Confirm the repo is in the **right workspace and project**.
- Grant **Read/Write/Admin** by role at the project or repository level; do not blindly copy permissions from the old service without re-evaluating them.
- Set **branch restrictions** on `main` and `release/*` per team policy.
- Configure default reviewers, merge checks, and pre-merge PR rules.
- Verify whether former members or partners actually need access to the new repo; do not grant broad Admin rights just to work around push errors.

If a user has Write permission but cannot push to `main`, that may be an **intended branch restriction**. Ask them to create a feature branch and pull request per workflow.

### 8.2. Pipelines, runners, and secrets

Example: the source used GitHub Actions in `.github/workflows/ci.yml`. This file may be imported because it is a **Git file**, but Bitbucket Pipelines **does not automatically execute** GitHub Actions workflows.

To build in Bitbucket, the team can add the following file via a pull request:

```yaml
# bitbucket-pipelines.yml, example for a Node.js project
image: node:22

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - npm ci
          - npm test
```

Then enable Pipelines if needed, configure repository/workspace/deployment variables, secret access permissions, and self-hosted runners if used by your workflow. **Never** migrate passwords/PATs from the old platform by putting them into Git files or exposing them in logs.

When putting the new CI into operation, compare success criteria against the old system: which test steps are mandatory, which build environments are required, and which container images or package registries require access credentials. Configure appropriate merge checks to prevent merging PRs when builds fail policy requirements.

### 8.3. Webhooks, integrations, and clone URLs

- **Webhooks:** recreate endpoints/events/secrets under Repository settings; GitHub/GitLab webhooks do not automatically transfer to Bitbucket.
- **Jira and work management tools:** verify links and integration accounts; old PR/commit links may still point to the source platform.
- **External CI/CD outside Bitbucket:** update Git URLs and credentials if external build systems pull code.
- **Deploy/SSH keys, tokens, service accounts:** generate and store them per new source policy; revoke obsolete credentials after verification.
- **README, developer docs, deployment scripts, badges:** search for hard-coded URLs pointing to GitHub/GitLab and fix them via PR.
- **Open pull requests:** decide whether to finish them at the source before cutover, or recreate corresponding PRs at the destination from migrated branches; archive old comment/approval histories as required by policy.

### 8.4. Switching developer machine remotes

Once the Bitbucket repository is verified and the team agrees on the cutover time, each developer can update their local clone:

```bash
# Check current remotes before modifying.
git remote -v

# Switch origin URL to Bitbucket for an existing local clone.
git remote set-url origin git@bitbucket.org:commerce-team/payment-api.git

# Verify remote and fetch latest updates.
git remote -v
git fetch origin
```

Keep the old source URL as a separate remote if the team needs to cross-check:

```bash
# Optional: save the old source name as read-only reference, do not push casually.
git remote add old-github https://github.com/acme-platform/payment-api.git
```

Do not run remote-changing scripts on behalf of others from shared systems. Each developer updates their own local repo once the team confirms the destination is canonical. Also update remotes in build jobs, automation, or deployment systems.

## 9. Common errors and fixes

| Symptom | Common cause | How to check |
| --- | --- | --- |
| **Authentication failed / HTTP 401** | Expired token, wrong scope, or account password used instead of PAT | Test `git ls-remote` with valid credentials; create a PAT with only required read scopes |
| **Repository not found / HTTP 404** | Wrong source URL or account lacks access to private repo | Copy Clone URL from source, verify permissions and workspace/owner |
| **Failed to connect / timeout** | Internal Git server unreachable from importer | Use a machine permitted to reach the source and use mirror/push |
| **Import succeeds but fewer branches appear** | Tool missed desired refs or used a normal clone | Compare `ls-remote --heads`, use a full mirror clone |
| **Tags are missing** | Tags were not pushed or ref/permission issue | Compare `ls-remote --tags`; push tags explicitly |
| **Push rejected / non-fast-forward** | Target repo has commits or branches with differing history | Inspect target repo, avoid force-push; choose an empty repo or merge plan |
| **Push to main rejected** | Branch restrictions or missing Write permission | Check permissions, protected branches, and PR workflow |
| **Clone succeeds but LFS fails to download files** | Importer copied pointers without LFS objects | `git lfs fetch --all` from source, `git lfs push --all` to destination |
| **Submodule checkout fails** | `.gitmodules` still has old URLs or runner lacks access | Check URLs and credentials for every child repo |
| **Old PRs/issues are missing** | Git import does not include hosting metadata | Use a dedicated migration plan or store snapshots per policy |
| **No pipeline runs** | Old CI file is not Bitbucket config, Pipelines not enabled | Create `bitbucket-pipelines.yml`, set variables, runners, and test |
| **Commit author looks unfamiliar** | Author email/account not yet recognized on Bitbucket | Check Git author email and account linkage; do not rewrite commits just to alter display names |

If an import fails, do not keep retrying blindly with overly broad tokens. Read the error message, verify one concrete root cause, and retry on a test repository or ask an administrator for help.

## 10. Real-world scenario: migrating `payment-api` from GitHub to Bitbucket

The team has 3 main branches to keep: `main`, `release/1.8`, and `feature/limit-validation`; two tags `v1.7.0` and `v1.8.0`; one open PR; and a GitHub CI workflow.

### Proposed migration plan

**Before migration**

- Record branch-tip and tag SHAs, open PR numbers, CI workflows, and webhooks.
- Create the `PAYMENTS` project and private repository `payment-api` in the target workspace.
- Test the UI importer, verifying refs and permissions.
- Decide on open PRs: finish at the source or recreate PRs at the destination from corresponding branches.

**During migration**

- Agree on the time to freeze pushes to the source.
- Run the final import, or mirror/push if the importer does not meet requirements.
- Verify `git ls-remote --heads`, `--tags`, clone, and build.
- Migrate LFS data separately if used; migrate or verify submodules.
- Set branch restrictions, reviewers, and merge checks; confirm Pipelines runs on appropriate branches.

**After migration**

- Announce the Bitbucket Git URL and instructions to update `origin`.
- Update webhooks, external CI, deployment secrets, package registries, and documentation links.
- Run a small test PR through the full review/test/merge workflow.
- Keep the source repo archived/read-only per policy for a transition period, then decide on decommissioning per organizational policy.

### Verification record template

```text
Repository: payment-api
Source: GitHub acme-platform/payment-api
Destination: Bitbucket commerce-team/PAYMENTS/payment-api
Method: Import UI / Git mirror + push
Default branch: main
Required branches: main, release/1.8, feature/limit-validation
Tags: v1.7.0, v1.8.0

Checks:
[ ] SHAs of key branches match
[ ] Key tags are present
[ ] Clone from Bitbucket and build/test succeed
[ ] LFS files (if any) download properly
[ ] Child repos/submodules work
[ ] Access permissions, reviewers, branch restrictions are accurate
[ ] Pipelines, variables, runners, and webhooks are configured
[ ] Old PRs/issues have a separate archival/migration plan
[ ] Team switched remotes and confirmed new canonical source
```

This template is a checklist for recording **evidence**; simply checking the boxes does not automatically certify success.

## 11. Hands-on lab

### Lab A — Import a public Git repository into a test workspace

1. Choose a small, permitted public Git repository; record its URL, names of two branches/tags (if available), and one commit SHA.
2. In Bitbucket Cloud, select **Create → Repository → Import repository** and enter the source URL.
3. Choose your test workspace/project, set the repo to private, and import.
4. Open `Source`, `Branches`, `Commits`, and `Tags`; record the branch/tag counts at source and destination.
5. Clone the Bitbucket repo into a new directory and run `git log -5 --oneline`.
6. State at least **two types of data** that transferred and **two types of metadata** that did not automatically transfer.

### Lab B — Choosing a strategy when import faces constraints

Review these scenarios and explain the choice:

| Scenario | Expected resolution |
| --- | --- |
| Private GitLab repo, read-only PAT available, Bitbucket importer can connect | UI import, keep private, and verify refs |
| Internal Git repo accessible only over VPN | Mirror clone/push from a machine with access to both source and destination |
| Repo has hundreds of Git LFS objects | Import Git refs and fetch/push LFS objects separately, then test-clone |
| Repo has 15 open PRs and comments must be retained | Plan metadata export/archival; import Git separately |
| Source repo is SVN | Convert SVN to Git first, then import Git |
| Target Bitbucket repo already has many production commits | Do not use mirror push that deletes refs; analyze integration options or create a new repo |

### Self-check questions

1. Why does downloading a ZIP and running `git init` in Bitbucket fail to preserve history?
2. Does a Git import automatically migrate GitHub/GitLab pull requests and reviewers?
3. Does `git push bitbucket --all` push tags too, or is an additional command needed?
4. Why might **Git LFS** files be missing even though a Bitbucket clone still shows pointer files?
5. After import, what evidence proves the `release/1.8` branch points to the right commit?
6. If the source keeps receiving new pushes after import, what risk arises?
7. What must be changed so CI/CD, webhooks, and merge checks work at the destination?

**Completion criteria:** You can import a sample Git repository, verify branches/tags/commits, identify import limitations, and describe a plan to reconfigure team collaboration after cutover.

## 12. References

Official Atlassian documentation for **Bitbucket Cloud**:

- [Import a repository from GitHub or GitLab](https://support.atlassian.com/bitbucket-cloud/docs/import-a-repository-from-github-or-gitlab/)
- [Import or convert code from an existing tool](https://support.atlassian.com/bitbucket-cloud/docs/import-or-convert-code-from-an-existing-tool/)
- [How to git push an existing repository/project to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/how-to-git-push-an-existing-repository-project-to-bitbucket-cloud/)
- [Resolve repository import errors (exit code 128)](https://support.atlassian.com/bitbucket-cloud/kb/repository-import-failed-with-the-remote-git-clone-failed-error-message/)
- [Create a repository](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository/)
- [Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Git LFS import wizard omits LFS files](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-import-existing-code-using-import-wizard-is-omitting-lfs-files/)
- [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)

In an enterprise environment, re-verify current provider requirements, permissions, and plan policies before migrating production repositories.
