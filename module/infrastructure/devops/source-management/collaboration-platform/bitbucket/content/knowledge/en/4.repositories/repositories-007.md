# Renaming a repository and updating remote URLs

In a development team, a repository may need to be renamed when a product is rebranded, a service is split, a typo is fixed, or naming conventions are standardized. For example, `payment-api` is renamed to `checkout-service`. On Bitbucket, the repository name can participate in the **Git path (clone URL)**; therefore, renaming in the admin UI often requires updating the **remote URL** on every cloned Git copy, CI/CD job, and integrated system.

This lesson belongs to the **Repositories** chapter of the **COLLABORATION_BITBUCKET** module. Learners will practice safely on Bitbucket Cloud, recognize differences with Bitbucket Data Center, and keep collaboration via branches, pull requests, code reviews, merge checks, Pipelines, webhooks, and runners working smoothly after a rename.

> **Core principle:** Renaming a repository in Bitbucket and updating the `origin` URL in Git are **two separate operations**. Renaming inside Bitbucket does not automatically update Git configurations on every developer machine or integration tool.

## 1. Learning objectives

After completing this lesson, learners can:

1. Distinguish **repository name**, **repository slug**, **browser URL**, and **Git remote URL**.
2. Rename a repository with appropriate admin permissions on Bitbucket Cloud or Data Center, and identify the exact new URL.
3. Use `git remote -v`, `git remote set-url`, `git ls-remote`, and `git fetch` to update and verify connections.
4. Detect and handle **dedicated push URLs**, HTTPS/SSH configurations, and other URL references.
5. Audit access permissions, Pipelines, webhooks, runners, external CI/CD, submodules, documentation, and PR links after a rename.
6. Plan testing and rollback to the old name if issues arise, avoiding lost commits or broken delivery pipelines.

## 2. Concepts that must not be confused

| Concept | Meaning | Illustrative example |
| --- | --- | --- |
| Repository name | Display name managed on Bitbucket | `Checkout Service` |
| Repository slug | Identifier used in URL paths, derived from the name per Bitbucket rules | `checkout-service` |
| Workspace ID (Cloud) | Workspace identifier preceding the slug in Bitbucket Cloud URLs | `team-payments` |
| Project key (Data Center) | Project identifier appearing in Data Center clone/REST API paths | `PAY` |
| Clone URL | HTTPS or SSH address used to fetch or push Git data | `git@bitbucket.org:team-payments/checkout-service.git` |
| Git remote | Name and configuration connecting a local repository to an external repository | `origin`, `upstream` |
| Local clone directory | Folder name on the machine where Git was cloned | `payment-api/` |
| Branch | Git branch used for development, testing, or releases | `main`, `feature/cart` |

**Display name differs from slug.** In Bitbucket Cloud, the slug is generated from the name using URL rules: uppercase letters may become lowercase and spaces may become hyphens. Slugs must be unique within the **same workspace**; if two different names produce the same slug, both cannot coexist. Always verify the **actual URL after saving**, rather than guessing the slug by joining words manually.

**Renaming a repository differs from renaming a branch.** Renaming `payment-api` to `checkout-service` does not automatically rename `main` to `trunk`, create new commits, or alter file paths in Git history. **Renaming a repository** also differs from **transferring ownership to another workspace** (Cloud) or **moving a repository to another project** (Data Center); move/transfer operations can have deeper impacts on permissions and paths.

### Example before and after renaming

~~~text
Bitbucket Cloud, before:
  Display name: Payment API
  Workspace ID: team-payments
  Repo slug: payment-api
  SSH:   git@bitbucket.org:team-payments/payment-api.git
  HTTPS: https://bitbucket.org/team-payments/payment-api.git

Bitbucket Cloud, after:
  Display name: Checkout Service
  Workspace ID: team-payments
  Repo slug: checkout-service
  SSH:   git@bitbucket.org:team-payments/checkout-service.git
  HTTPS: https://bitbucket.org/team-payments/checkout-service.git
~~~

Names and URLs in the example are for learning only; copy the actual URL from the repository's **Clone** button after renaming.

## 3. Why can a rename affect the whole team?

~~~mermaid
flowchart TD
    A["Admin renames repository in Bitbucket"] --> B["Name / slug in URL may change"]
    B --> C["Clones on developer machines"]
    B --> D["CI/CD jobs fetching code via fixed URL"]
    B --> E["Webhooks, APIs, bots, and docs containing old URL"]
    C --> F["Update Git remote"]
    D --> G["Update jobs, credentials, and test build"]
    E --> H["Fix endpoints/references and test events"]
    F --> I["Verify clone, fetch, push, PRs, and releases"]
    G --> I
    H --> I
~~~

A change in Bitbucket can impact the following areas:

| Item | Risk if still using old address | What to verify |
| --- | --- | --- |
| Clones on developer machines | `git fetch` / `git push` fails with "repository not found" or hits wrong repo | New fetch/push URLs and HTTPS/SSH auth |
| Git GUI tools / IDEs | IDE still points to old remote or caches browser links | Git remote config and repository links |
| Pull requests and code review | PR bookmarks/links on external systems point to old slug | Open PR via new URL; check comments, reviewers, and merge checks |
| Bitbucket Pipelines (Cloud) | Scripts constructing Git URLs or external integrations use old slug | Build triggers, checkout paths, integration vars, and releases |
| Self-hosted runners | Jobs need to read repo/URL or old credentials | Runner online status, label matching, job success |
| Jenkins/Bamboo or other CI | Job SCM configuration can no longer fetch code | Update repository URL, auth, and run a test build |
| Webhooks/bots | Event receivers filter on old repository slug/`full_name` | Inspect `repo:updated` payload and new push/PR events |
| APIs or admin scripts | Endpoints contain old workspace ID/project key and slug | Update endpoints, configs, secrets, and check responses |
| Submodules / dependencies | `.gitmodules` still references old repo | Fix URL, resync submodule, and run build |
| Docs / badges / links | README, wiki, dashboards, issue trackers link to old URL | Update clone, PR, pipeline links, and badges |

**Do not rely on redirects from the old URL.** Atlassian notes that renaming can prevent Git clones and CI using the old URL from pushing/fetching properly; Data Center likewise notes old paths may stop working when the slug changes. Replace with the verified new URL.

## 4. Before renaming: preparing a verifiable change

### 4.1. Checking permissions, naming rules, and scope

- The operator's account needs **repository administration** or equivalent admin rights per platform/project policy.
- Choose a short, clear name containing no confidential data, sensitive client codes, or URL-unfriendly special characters.
- Confirm the new slug does not collide with another repository in the same Cloud workspace; on Data Center, check slug rules and project scope.
- Confirm whether the goal is strictly **renaming the repository** or also **moving projects/workspaces**. If moving, expand the permission verification plan.
- List active branches/PRs, deployment systems, webhooks, runners, external CI, submodules, and doc links.
- Announce the change window to the team; minimize pushes/deployments while integrations are being updated.

### 4.2. Recording current state

Inside a working local clone, run:

~~~bash
git status --short --branch
git remote -v
git remote get-url origin
git remote get-url --push origin
git branch -vv
~~~

**Explanation:**

- `git status --short --branch` shows the current branch, uncommitted changes, and concise status; renaming a repository does not require deleting or recreating them.
- `git remote -v` displays fetch/push URLs for remotes; not every repo names its remote `origin`.
- `git remote get-url origin` prints the fetch URL; `git remote get-url --push origin` prints the push URL. These two URLs can differ if configured separately.
- `git branch -vv` shows existing upstream branches for post-update verification.

Store old/new URL lists in an internal change ticket **without saving tokens or passwords**. If there are unpushed local commits, keep the existing clone intact: re-cloning from the new URL will not carry over unpushed commits.

## 5. Renaming a repository on Bitbucket Cloud

### 5.1. Procedure in the admin UI

1. Log in to Bitbucket Cloud and open the right **workspace → repository**.
2. Select **Repository settings** (or **More actions (…) → Settings**, depending on UI).
3. In **Repository details**, find the **Name** / **Repository name** field.
4. Enter the new name, e.g., **Checkout Service**. Confirm there is no slug collision under Cloud rules.
5. Select **Save repository details** or the equivalent save button.
6. Reopen the repository page and inspect the name and slug shown in the browser address bar.
7. Select **Clone**, check both HTTPS and SSH, and copy the **exact new URL**.
8. Re-verify permissions, branch list, pull requests, Pipelines status, and webhooks.

Bitbucket Cloud builds repository URLs from **workspace ID + repository slug**. Changing Name can change the slug, updating both the browser URL and clone URL. If the system rejects saving, check for duplicate names/slugs, naming rules, or admin rights. For changes involving only letter casing or characters that normalize to the same slug, **verify empirically** whether the URL changed.

### 5.2. Do not confuse rename with transfer

| Action in Cloud | What may change | Consequences to verify |
| --- | --- | --- |
| Rename repo | Name, and usually slug/URL | Remote URL, docs, APIs, CI/webhooks depending on slug |
| Move repo to another project in same workspace | Project assigned to repo | Project permissions and related policies; do not assume slug changes |
| Transfer repo to another workspace | Workspace owner and URL prefix | Remote URL, groups/permissions, Pipelines variables, and integrations; requires separate plan |
| Change workspace ID | Paths of multiple repositories in the workspace | All affected clone URLs, CI, webhooks, and docs |

This lesson only practices **renaming within the same workspace**. If you need to change owners or move workspaces, use the dedicated transfer workflow due to broader permission impacts.

## 6. Renaming a repository on Bitbucket Data Center

Bitbucket Data Center is self-managed by an organization using an **instance → project → repository** hierarchy. Clone URLs typically contain **project key** and **repository slug**, unlike Cloud where the project key is absent from the clone URL.

### 6.1. Procedure

1. Open your organization's Bitbucket Data Center instance.
2. Navigate to the right project and repository, and open **Repository settings / Repository details** or the equivalent repository management page for your version.
3. With **Repository Admin** permission, edit the **Name** field per the UI workflow and save.
4. After renaming, open **Clone** to retrieve the new HTTPS/SSH URL; confirm whether the slug changed.
5. Verify project/repository permissions, branch permissions, PRs, merge checks, hooks, and CI integrations.

Atlassian specifies that the Data Center slug is derived from the name; when the name changes, the slug **may** change, altering browser and clone URLs. If the system uses centralized governance or a rename-control plugin, follow the active configuration.

### 6.2. Illustrating URL differences

~~~text
Before:
  Instance: bitbucket.corp.example
  Project key: PAY
  Repo slug: payment-api
  HTTPS: https://bitbucket.corp.example/scm/PAY/payment-api.git
  SSH:   ssh://git@bitbucket.corp.example:7999/PAY/payment-api.git

After renaming to Checkout Service:
  Project key: PAY
  Repo slug: checkout-service
  HTTPS: https://bitbucket.corp.example/scm/PAY/checkout-service.git
  SSH:   ssh://git@bitbucket.corp.example:7999/PAY/checkout-service.git
~~~

The path and port **7999** shown here are merely common example configurations. A Data Center instance may use a different domain, reverse proxy, SSH port, or URL prefix; **never construct URLs manually** without checking the Clone button.

If a repository is **moved** to another project, the project key can also change and Data Center applies the destination project's permissions accordingly. Do not confuse moving with renaming, especially when projects hold sensitive data.

## 7. Updating the remote URL on already cloned Git machines

### 7.1. Full example with Bitbucket Cloud and SSH

Suppose the repo is cloned in directory `payment-api`, with `origin` pointing to the old URL. After an admin renames it on Bitbucket and you copy the new URL:

~~~bash
# Stay inside the cloned Git folder (renaming the local folder is optional)
cd payment-api

# 1. Inspect old remote
git remote -v

# Example output before change:
# origin  git@bitbucket.org:team-payments/payment-api.git (fetch)
# origin  git@bitbucket.org:team-payments/payment-api.git (push)

# 2. Update origin remote URL
git remote set-url origin git@bitbucket.org:team-payments/checkout-service.git

# 3. Verify both fetch and push URLs
git remote -v
git remote get-url origin
git remote get-url --push origin

# 4. Test connectivity and sync branch metadata
git ls-remote --heads origin
git fetch origin
git status --short --branch
~~~

Example URLs after updating:

~~~text
origin  git@bitbucket.org:team-payments/checkout-service.git (fetch)
origin  git@bitbucket.org:team-payments/checkout-service.git (push)
~~~

**Important meaning:** `git remote set-url` edits local configuration in `.git/config`; it **does not move commits to another repository**, open pull requests, switch the current branch, or alter file contents. For a standard clone, this is the lightest way to fix the connection.

**No need to delete the old folder and re-clone.** If you have uncommitted changes or unpushed commits, re-cloning into a new folder may leave them behind. Keep the original clone and update its URL unless there is a clear reason to make a second clone.

### 7.2. If using HTTPS

After copying the HTTPS URL from the Clone button:

~~~bash
git remote set-url origin https://bitbucket.org/team-payments/checkout-service.git
git remote -v
git ls-remote --heads origin
git fetch origin
~~~

Git will use the configured HTTPS authentication method. For Bitbucket Cloud, use an Atlassian-supported credential mechanism (e.g., Git Credential Manager and an appropriate token); never add passwords or tokens into URLs stored in docs, screenshots, or command history. If switching between HTTPS and SSH, verify SSH keys/credentials and network policies for the new protocol.

### 7.3. If using Bitbucket Data Center

The Git commands are identical; only the URL changes per environment:

~~~bash
git remote set-url origin ssh://git@bitbucket.corp.example:7999/PAY/checkout-service.git
git remote -v
git ls-remote --heads origin
git fetch origin
~~~

If the host uses HTTPS, the URL may look like `https://bitbucket.corp.example/scm/PAY/checkout-service.git`. Use proper TLS certificates and organizational auth policies; **never disable certificate verification** to bypass TLS errors.

### 7.4. Case where fetch URL and push URL differ

Git allows a remote to have a separate URL for pushing. Example:

~~~bash
git remote -v
# origin  git@bitbucket.org:team-payments/payment-api.git (fetch)
# origin  ssh://git@git-proxy.example/PAY/payment-api.git (push)
~~~

If you only run `git remote set-url origin NEW_FETCH_URL`, an existing `pushurl` setting may **continue pointing to the old URL**. Obtain the valid new push URL from the target system's config, then update and verify both:

~~~bash
git remote set-url origin git@bitbucket.org:team-payments/checkout-service.git
git remote set-url --push origin ssh://git@git-proxy.example/PAY/checkout-service.git
git remote -v
git remote get-url --push origin
~~~

This is an example for organizations using a dedicated proxy; do not use host `git-proxy.example` if your organization has no such system. If multiple `pushurl` entries exist on one remote, inventory and update **every URL** individually to avoid missing one or pushing code to an unintended target.

### 7.5. If the remote is not named origin

`origin` is simply the default name assigned during `git clone`. Some workflows use `upstream` or `company`:

~~~bash
git remote -v
# upstream  git@bitbucket.org:team-payments/payment-api.git (fetch)
# upstream  git@bitbucket.org:team-payments/payment-api.git (push)

git remote set-url upstream git@bitbucket.org:team-payments/checkout-service.git
git ls-remote --heads upstream
~~~

Do not run `git remote add origin ...` if an `origin` remote already exists; adding it will fail with **remote origin already exists**. Identify the right existing remote using `git remote -v`.

## 8. Verifying connectivity, permissions, and PR flow after renaming

### 8.1. Non-destructive verification steps

~~~bash
# Observe Git configuration
git remote -v
git remote get-url origin
git remote get-url --push origin

# Check reachability and list remote branches
git ls-remote --heads origin

# Download branch metadata locally (does not merge into current branch)
git fetch origin

# Check local status and tracking branches
git status --short --branch
git branch -vv
~~~

`git ls-remote --heads origin` is a read check against the remote; it does not prove the account has **push** permission. `git fetch origin` only updates Git metadata/refs via fetch and does not auto-merge into your working branch. If checks fail, determine whether the issue is **URL**, **network**, **authentication**, or **permissions** before making further changes.

### 8.2. Testing push on an authorized branch

In a test environment, you can run:

~~~bash
# Does not send real changes to the server
git push --dry-run origin HEAD:refs/heads/feature/rename-check
~~~

`--dry-run` helps preview what Git intends to send, **but does not guarantee** all server-side hooks, branch policies, or merge rules have been exercised. If you need to prove push capability, run an actual push on an approved test branch following the team's PR workflow; never test with `--force` or push straight to `main` just to verify.

Once reads/writes work, open or inspect an appropriate test PR and verify reviewers, build status, comments, branch restrictions, and merge checks. PR links shared in docs/issue trackers should be updated if they contain the old slug.

## 9. Auditing dependencies: Pipelines, runners, webhooks, APIs, and submodules

### 9.1. Bitbucket Pipelines (Cloud)

For a rename within the **same repository** on Bitbucket Cloud, `bitbucket-pipelines.yml` remains in Git as before; there is no need to recreate the file just because the repo name changed. However:

- Audit pipeline scripts for **hard-coded** clone URLs, repo names, or API endpoints.
- Check manually configured variables/service names; system variables describing the repository such as `BITBUCKET_REPO_SLUG` will reflect the new slug and can alter conditions/scripts based on repo name.
- Check **Repository variables**, **Deployment variables**, deployment permissions, and tokens used in release steps.
- Run a test pipeline on an appropriate branch/PR and verify checkout, build, test, artifacts, and release steps.
- If running on **self-hosted runners**, confirm the runner is online, matched by the right labels, and still reaches dependencies/registries/networks.

Renaming a repository is not a reason to grant extra admin permissions or bypass merge checks. Branch/PR checks and deploy policies must continue operating as before.

### 9.2. External CI: Jenkins, Bamboo, and other tools

A Jenkins job may store the old URL in SCM settings, shared libraries, pipeline code, webhooks, or credential mappings. After renaming:

1. Open the job's repository source config and enter the new URL.
2. Verify the SSH key/token or service account is authorized to read the repository.
3. Update webhook receiver paths or repository slug filters if present.
4. Test checkout/build from an allowed branch and verify build status reports back to Bitbucket.
5. Check merge checks if they require a successful build prior to merge.

On Data Center, the same principle applies to hooks, integrated apps, and CI systems bound to a specific project key/repo slug.

### 9.3. Webhooks and REST API integrations

Bitbucket Cloud emits the **`repo:updated`** event when repository metadata changes, with fields such as `changes.name` and `changes.full_name` reflecting old/new values. Consumers matching strictly on the string `workspace/old-slug` may drop or misprocess events after a rename.

Illustrative example of consumer logic (not a full webhook payload):

~~~json
{
  "event": "repo:updated",
  "old_full_name": "team-payments/payment-api",
  "new_full_name": "team-payments/checkout-service"
}
~~~

In real Bitbucket Cloud payloads, the event key normally comes from the webhook header; the detailed body uses **`repository`** and **`changes`**, not the three illustrative fields above. Therefore, **read the official event schema and observe actual payloads** before editing parsers or filters.

For APIs: Cloud paths normally look like `/2.0/repositories/{workspace}/{repo_slug}`; Data Center uses project/repository resource paths such as `/rest/api/1.0/projects/{projectKey}/repos/{repositorySlug}`. After renaming, update the slug in code and config variables. If an integration can use a **stable ID** instead of name/slug (and the API supports that field), consider it to reduce coupling to display paths.

### 9.4. Submodules, Git LFS, and other references

Repo A may declare Repo B as a submodule in `.gitmodules`. If B is renamed, update the URL in this config file through the normal commit/review workflow. Example:

~~~ini
[submodule "libs/payment-sdk"]
    path = libs/payment-sdk
    url = git@bitbucket.org:team-payments/checkout-sdk.git
~~~

On a clone of the repo containing the submodule, after updating the URL and syncing changes:

~~~bash
git submodule sync --recursive
git submodule update --init --recursive
~~~

Do not edit `.gitmodules` only on your local machine and forget to commit/push via PR; teammates and runners will still read the old config. If using **Git LFS** with a custom URL, verify `lfs.url` and LFS connectivity separately; do not assume the LFS URL always equals the Git remote. Also check Git rewrite rules like `url.*.insteadOf`, mirrors, deploy keys, container build contexts, README badges, wikis, and issue trackers.

## 10. Common errors diagnostic table

| Symptom | Possible cause | Verification and resolution |
| --- | --- | --- |
| `fatal: repository ... not found` | URL contains old slug, wrong workspace/project, or missing permissions | Copy new URL from Clone; check `git remote -v`, permissions, and repo status |
| `remote: Permission denied (publickey)` | SSH key not attached to right account, different host/key | Check SSH keys and auth per Bitbucket docs; never disable protections |
| `Authentication failed` over HTTPS | Stale/wrong credentials, expired token, or missing scope | Verify account, credential manager, and current token/scopes |
| Fetch succeeds but push fails | Read-only access, different push URL, branch restrictions, or hooks | Check `git remote get-url --push origin` and branch policies; do not force-push |
| `remote origin already exists` | Used `git remote add` instead of updating URL | Use `git remote set-url origin NEW_URL` |
| `not a git repository` | Running command outside clone directory or missing `.git` | Change into the right project directory; verify Git location |
| Jenkins fails checkout while personal machine fetches fine | Job SCM still uses old URL or CI build account lacks permission | Update job and test using the CI service account |
| Pipeline runs but fails calling API | Script/token depends on old slug | Fix endpoints, variables, conditions, and API permissions |
| Webhook arrives but bot "does not recognize repo" | Filter compares against old full repo name string | Inspect actual payload, update mapping, and send a test event |
| Submodule fails to download | `.gitmodules` or submodule config cache still has old URL | Update URL, commit change, and run `git submodule sync --recursive` |
| Old PR links fail to open properly | URL changed, link was stored statically | Open PR in current Bitbucket and update links in docs/tickets |
| URL looks right but Git still connects to another server | `insteadOf`/`pushInsteadOf` config, proxy, or DNS | Inspect Git config by scope and network config; do not alter others' global config |

**Note for first-time SSH:** if Git/SSH warns about an untrusted host, verify the fingerprint against official documentation or internal admin policy **before accepting**. Never treat a host key warning as a step to skip blindly just to finish a rename.

## 11. Implementation checklist for the development team

**Before the change**

- [ ] Confirm admin rights and reason for renaming.
- [ ] Check slug rules, avoid name collisions, and verify workspace/project.
- [ ] Inventory clones, CI jobs, Pipelines, runners, webhooks, bots, APIs, submodules, docs, and active PRs.
- [ ] Record old URLs (without secrets) and announce the rename schedule to the team.
- [ ] Keep clones with unpushed commits or uncommitted changes intact.

**Execution**

- [ ] Edit the name in repository settings and save successfully.
- [ ] Copy the new clone URL from Bitbucket; verify the actual slug.
- [ ] Update `remote` on every active clone, verifying both fetch and push URLs.
- [ ] Update CI/CD configs, webhooks, API consumers, submodules, and doc links.
- [ ] Verify Read/Write/Admin permissions, branch restrictions, and merge checks were not overlooked.

**After the change**

- [ ] `git ls-remote` and `git fetch` succeed against the new URL.
- [ ] Push on an authorized branch and open a test PR if workflow requires.
- [ ] Pipelines/CI check out, test, and report build status successfully.
- [ ] Webhooks, runners, deployments, and integrated bots recognize the new repository.
- [ ] Team updates URLs in IDEs, wikis, READMEs, tickets, and automation.
- [ ] Owner records verification results and closes the change.

## 12. Troubleshooting and rollback plan

If Git fetch/push fails immediately after a rename:

1. **Do not delete clones, delete branches, or force-push.** First record the error, current URL, and scope of impact.
2. Verify the rename actually saved on Bitbucket, re-copy the URL from **Clone**, and compare with `git remote -v`.
3. Check SSH/HTTPS, repository permissions, `pushurl` config, and branch restrictions.
4. Update CI/webhook/runner jobs relying on the URL; test read operations first before testing a push on a safe branch.
5. If rolling back to the old name is needed, a **repository admin** may consider renaming it back on Bitbucket after verifying the old name/slug is still available and coordinating with the team. Remotes, jobs, and links must still be updated afterward; there is no guarantee external configs automatically "revert".

**Restoring the URL on a local machine does not revert the server rename.** For example, `git remote set-url origin git@bitbucket.org:team-payments/payment-api.git` only changes local config; it will not rename the repository on Bitbucket and will keep failing if the server no longer serves the old path.

## 13. Worked practice scenario

**Context:** The Checkout team has a Bitbucket Cloud repository:

~~~text
Workspace ID : shop-platform
Old name     : Cart Backend
Old slug     : cart-backend
New name     : Checkout API
Expected slug: checkout-api
Main branch  : main
CI           : Bitbucket Pipelines + one Jenkins job deploying to staging
Integrations : PR notification webhook, submodule of smoke-tests repo
~~~

You are the repository admin and have a local clone. Complete the rename within the same workspace without losing commits, relaxing the two-reviewer PR policy, or breaking builds.

### Tasks

1. Write the sequence for performing the rename, notifying the team, and getting the new URL.
2. Show the Git commands to update `origin` from the old SSH URL to the new URL.
3. Explain how to verify Git connectivity **without actually pushing**.
4. List at least four places outside Bitbucket repository settings that must be checked.
5. Explain why errors must not be fixed by deleting the old clone and running `git push --force`.

### Reference solution

**Step 1:** Confirm `Checkout API` is valid and slug `checkout-api` is unused in the workspace. Check active commits/PRs, notify the team, and record the old URL.

**Step 2:** Go to Bitbucket Cloud → repository → **Repository settings → Repository details** → change **Name** to **Checkout API** → save. Open **Clone** to verify the new URL; do not rely solely on the expected slug.

**Step 3:** On the local clone, run:

~~~bash
git status --short --branch
git remote -v
git remote set-url origin git@bitbucket.org:shop-platform/checkout-api.git
git remote -v
git remote get-url --push origin
git ls-remote --heads origin
git fetch origin
~~~

If `pushurl` differs from `fetch URL`, update it per section **7.4**; if using HTTPS, substitute the HTTPS URL from Clone.

**Step 4:** Audit the Jenkins SCM URL, the webhook consumer filtering on `shop-platform/cart-backend`, `.gitmodules` in `smoke-tests`, documentation links, and Pipeline configs. Then run a test build, check runners if used, and confirm build status attaches to PRs.

**Step 5:** Confirm PRs and merge checks still require two reviewers/green builds. Renaming never requires rewriting Git history, so **do not force-push**. Deleting a clone risks losing convenient access to unpushed commits/files, increasing the chance of lost work.

## 14. Self-check questions

1. A repo was renamed on Bitbucket, but `git remote -v` still points to the old URL. Why must it be fixed and what is the right command?
2. Does `git remote set-url` alter the local folder name, branches, or commit history?
3. A Cloud workspace has projects A and B. Can two repositories in different projects share the same slug in one workspace?
4. Which command prints only the URL used for **pushing** instead of just fetching?
5. Does a successful `git ls-remote` prove an account can push to the `main` branch?
6. Is moving a Cloud repository to another workspace the same as renaming a repository within the same workspace?
7. When a webhook integration fails after a rename, which two fields or values should be checked first?

**Short answers:** (1) Because local Git stores its own URL; use `git remote set-url origin NEW_URL`; (2) no; (3) no, slugs must be unique within the same Cloud workspace; (4) `git remote get-url --push origin`; (5) no; (6) no, transfers also affect permissions/groups/ownership; (7) old/new repository slug or full name in the payload and consumer filters.

## 15. Takeaways and references

- **Repository name** can affect the **slug**, changing both Git and browser URLs. Always copy the new URL from the **Clone** button.
- **Bitbucket Cloud** uses **workspace ID + repo slug**; **Bitbucket Data Center** typically uses **project key + repo slug** with an enterprise-deployed host/port.
- **`git remote set-url`** updates the remote address in your current clone while preserving commit history and working files.
- After renaming, check both **fetch** and **push** URLs, then verify **access permissions, PRs/merge checks, Pipelines/runners, webhooks, CI, and submodules**.
- Renaming within the same repository **differs** from transferring to another workspace/project; do not assume permissions and integrations remain intact across different change types.

Official references to consult during practice:

1. [Atlassian — Change the remote URL to your repository (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/): `git remote -v`, `git remote set-url`, and SSH/HTTPS URL formats.
2. [Atlassian — Consequences and considerations of renaming a Repository](https://support.atlassian.com/bitbucket-cloud/kb/consequences-and-considerations-of-renaming-a-repository/): impacts on clones, CI/CD, URLs, and webhooks.
3. [Atlassian — What is a repository slug?](https://support.atlassian.com/bitbucket-cloud/kb/what-is-a-repository-slug/): slug rules, limits, and uniqueness.
4. [Atlassian — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): updating repository name can change slug/URL.
5. [Atlassian — Event payloads (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): `repo:updated` event and `changes` fields.
6. [Atlassian — Advanced repository management (Bitbucket Data Center)](https://confluence.atlassian.com/display/BitbucketServer/Advanced%20repository%20management): managing and moving repositories in Data Center.
7. [Atlassian — Bitbucket Data Center REST API](https://developer.atlassian.com/server/bitbucket/rest/): updating repository name/slug and project identifiers.
8. [Git — git-remote documentation](https://git-scm.com/docs/git-remote): `set-url`, `get-url`, `pushurl`, and managing remotes.

*Timeliness note:* Content was compiled based on Atlassian/Git documentation referenced in **December 2026**. Admin screens, authentication mechanisms, permission policies, and API endpoints may change across products/versions; before production rollout, rely on the documentation and URLs from your live system.
