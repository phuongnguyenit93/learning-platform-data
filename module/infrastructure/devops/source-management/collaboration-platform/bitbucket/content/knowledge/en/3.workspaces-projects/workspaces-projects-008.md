# Changing a Workspace ID and Assessing Link Impacts

## Lesson Objectives

In the **Workspaces and projects** chapter of the **COLLABORATION_BITBUCKET** module, a workspace houses multiple Git repositories and connects a team's members, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and deployment systems. Changing a **workspace ID** in Bitbucket Cloud alters the identity inside the paths of many shared resources, so it must be managed as a planned system change.

After this lesson, you can:

1. Distinguish **workspace name**, **workspace ID**, **workspace UUID**, **repository slug**, and **Bitbucket username**.
2. Analyze URLs affected when changing a workspace ID, including Git HTTPS/SSH URLs and external dependent links.
3. Inventory impacts on developers' Git remotes, documentation, REST APIs, Pipelines, webhooks, packages, and static websites.
4. Plan the change, verify admin permissions, change the ID through the UI, and update related configurations.
5. Verify results and prepare remediation when old links stop working.

> **Scope:** Guidance applies to **Bitbucket Cloud** at https://bitbucket.org. Self-managed Bitbucket Data Center has a different URL/governance mechanism. Workspace names, repositories, and paths in examples are simulated; do not change the ID of a live workspace without coordinating with administrators and integrated parties.

## 1. What Is a Workspace ID and How Does It Differ from Workspace Name?

Bitbucket Cloud organizes code as **workspace → project → repository**. A repository is accessed via a URL containing the **workspace ID** and **repository slug**, for example:

~~~text
https://bitbucket.org/teamlegacy/serviceapi
              └────┬────┘ └───┬───┘
               workspace ID  repo slug
~~~

Distinguish these concepts:

| Attribute | What is it for? | What does changing this attribute affect? |
| --- | --- | --- |
| **Workspace name** | Display name for users, e.g., "Platform Engineering" | Changing the display name **does not automatically change repository URLs**. |
| **Workspace ID / slug** | Workspace identifier string in URLs, e.g., `teamlegacy` | Changing the ID alters paths to repositories and workspace-bound resources. |
| **Workspace UUID** | Identifier distinct from the slug, exposed in the Bitbucket REST API | Integrations may store the UUID; check endpoint docs and response payloads rather than blindly swapping UUIDs with slugs. |
| **Project key** | Logical label grouping repositories, e.g., `PLATFORM` | Not the `workspace ID` segment in Git clone URLs. |
| **Repository slug** | Repository identifier segment in URLs, e.g., `serviceapi` | Changing the repository slug is a separate URL change. |
| **Bitbucket username** | Individual sign-in identity | Not equivalent to workspace ID; changing username has a different workflow and impact. |

According to Atlassian documentation, **only a workspace administrator** can change the workspace ID. The new ID must be valid and unused; the UI enforces character constraints (ID change docs describe lowercase, no spaces/special characters). This lesson uses `teamlegacy` and `teamplatform` to avoid complex naming constraints.

**Decision rule:** If the goal is simply updating branding or the team's display name, consider **changing the workspace name** because there is no need to replace URLs in bulk. Only change the workspace ID when changing the slug is truly required, such as standardizing company identifiers or retiring an old slug.

### A Before-and-After Example

Suppose a workspace has display name "Platform Engineering", workspace ID `teamlegacy`, and repository `serviceapi`. After changing the ID to `teamplatform`:

| Address type | Before | After |
| --- | --- | --- |
| Repository page | `https://bitbucket.org/teamlegacy/serviceapi` | `https://bitbucket.org/teamplatform/serviceapi` |
| Git HTTPS | `https://bitbucket.org/teamlegacy/serviceapi.git` | `https://bitbucket.org/teamplatform/serviceapi.git` |
| Git SSH | `git@bitbucket.org:teamlegacy/serviceapi.git` | `git@bitbucket.org:teamplatform/serviceapi.git` |
| Slug-based REST API | `https://api.bitbucket.org/2.0/repositories/teamlegacy/serviceapi` | `https://api.bitbucket.org/2.0/repositories/teamplatform/serviceapi` |
| Workspace static website (if any) | `https://teamlegacy.bitbucket.io` | `https://teamplatform.bitbucket.io` |

This is a **reference address change**, not a `git mv` operation, branch rename, or creation of a new repository. Changing a workspace ID is also **different** from transferring repository ownership to another workspace; transferring repositories can involve migrating permissions, deployment variables, and other settings.

## 2. Why Can Links Break After Changing the ID?

A URL is a specific address string. When a user, Git CLI, or CI/CD tool stores `teamlegacy` in its configuration, that system **does not automatically know** the workspace now uses the `teamplatform` slug.

~~~mermaid
flowchart TD
    A["Workspace ID: teamlegacy"] -->|Change ID| B["Workspace ID: teamplatform"]
    A --> C["Links in docs, Git remotes,<br/>APIs, and automation using old ID"]
    B --> D["New target URLs for repos, snippets,<br/>packages, websites"]
    C --> E["Update configs / reference URLs"]
    E --> F["Verify permissions + functionality with new URLs"]
    D --> F
~~~

Atlassian explicitly notes that changing the ID alters the URLs of associated **repositories, snippets, packages, and static websites**. Links to wikis, pull requests, commits, branches, or builds should also be checked because UI paths may contain the workspace ID.

> **Do not assume Bitbucket maintains permanent redirects from the old ID to the new ID.** Atlassian documentation instructs proactively updating old URLs in Git remotes, builds, and configurations. Even if an old link temporarily redirects in a browser, Git clients, APIs, and integration tools may handle redirects differently.

### 2.1. System-by-System Impact Map

| Dependent target | What may be affected | Required action | Priority |
| --- | --- | --- | --- |
| **Git on member machines** | `origin` or other remotes still point to `teamlegacy`; fetch/push commands may fail | Update remote URL per the **Clone** button on Bitbucket; check both fetch and push URLs | **High** |
| **External CI/CD** (Jenkins, custom build systems, deploy hosts) | Jobs fetch code via old URL; triggers or release steps may fail | Fix source repository URL, related credentials, webhooks/filters, and run a test build | **High** |
| **Bitbucket Pipelines** | Commands/scripts, team-defined variables, templates, or hardcoded image/package URLs | Search for the old ID string, update where needed; test allowed build, test, and deploy runs | **High** |
| **REST API / bots / IaC** | `/2.0/.../teamlegacy/...` endpoints or stored `repository.full_name` become invalid | Update slug paths/inputs, verify API permissions and responses | **High** |
| **Webhooks and integrations** | Receivers filter by old workspace/repository name; links in payloads change | Inspect sender/receiver configs, send a test event, and check processing | **High** |
| **Packages/registries** | Namespace URLs, publish/install paths, or package config parameters change | Verify new URLs for each package/registry; test both publish and install | **High if actively publishing** |
| **Bitbucket static websites** | Hostname based on workspace ID changes; links, custom DNS, or reference docs may break | Verify new website URL; update DNS/links accordingly if in use | **High if public website** |
| **Wiki, PRs, issues, commits, badges, READMEs, technical docs** | Shared links/bookmarks/notification configs contain old ID | Create/update links to new URLs; verify critical paths | Medium–high |
| **Jira, chat, review tools** | Link cards, automation rules, OAuth apps, or connection configs may store old slug | Check each integration and test critical business journeys | Medium–high |
| **Runners, merge checks, branch restrictions, permissions** | Not necessarily altered solely by ID change, though integrations may reference slug | Verify runners/jobs, merge checks, and permissions after change; do not assume lost or preserved | By criticality |

**Precise classification:** URL changes for repositories/snippets/packages/websites are impacts **directly confirmed by Atlassian**; CI/CD, webhooks, Jira, runners, badges, and automation are **dependencies to check based on actual configuration**. Do not claim all integrations break by default.

### 2.2. Bitbucket Paths and External Links

An organization may use multiple links for the same repository:

- **Source** page and **Clone** button: provide Git URLs and repository paths.
- Links to **pull requests**, **commits**, **branches**, **wikis**, **snippets** embedded in Jira tickets, onboarding docs, READMEs, dashboards, and emails.
- **REST API** endpoints using the workspace slug to list repositories, read PRs, or trigger pipelines.
- **Package registry** URLs, Docker images, library install commands, or the **`<workspace>.bitbucket.io`** domain for static websites.
- Default pipeline variables like `BITBUCKET_WORKSPACE` and `BITBUCKET_REPO_FULL_NAME` carry the current workspace/repository values. Scripts using dynamic variables differ from scripts hardcoding the old ID string in source code.

There is no need to rewrite commit history merely to replace URLs in older versions of a README. For links in historical commits, the historical record remains; update actively used documentation/tickets instead of rewriting Git history.

## 3. Pre-Change Assessment: Is Changing the ID Really Necessary?

Changing a workspace ID should be a decision agreed upon by the workspace owner and stakeholders. Answer:

1. **Is the goal changing the display name or the address?** If only a display name is needed, changing the workspace name suffices.
2. **How many repositories and teams use it?** Compile a list of at least active repositories, owners, and release branches.
3. **Do websites, packages, pipelines, or external tools depend on the URL?** Build/deploy systems and packages serving products must be checked beforehand.
4. **Are admin permissions and the new ID ready?** Only a workspace admin can execute it; the new ID must be valid and unclaimed.
5. **Who decides completion or rollback?** Pick a low-commit/deploy window, assign verifiers, and set notification channels.

Suggested pre-change inventory sheet:

| System | Old resource/path | Responsible owner | Acceptance criterion |
| --- | --- | --- | --- |
| Git repository | `teamlegacy/serviceapi` | Backend Team | Clone/fetch succeeds via new URL |
| Jenkins | Job `build-serviceapi` | DevOps | Checkout and tests pass |
| Bitbucket Pipelines | `bitbucket-pipelines.yml` | DevOps | Builds/tests run normally |
| Webhook | Receiver `ci.example.invalid/hooks` | Integrations Team | Receives, identifies repo, and processes event |
| Package | Package under old workspace | Release Team | Publishers/consumers access new namespace |
| Static website | `teamlegacy.bitbucket.io` | Docs Team | New site loads; public links updated |

Names and domains in the table are for practice only. Actual counts must be gathered from admin tools and system owners, not inferred from a single repository.

### 3.1. Finding Old ID Strings in Team-Managed Locations

In a repository you are **authorized** to inspect, use content search to detect hardcoded URLs:

~~~bash
# Run inside an authorized clone of the repository.
git grep -n "teamlegacy"
~~~

If using `rg` (ripgrep), you can search docs/configs not tracked by Git:

~~~bash
rg -n "teamlegacy" .
~~~

Before bulk-replacing, **read the context of every match**. The old ID name might appear in historical content, training examples, tests, or data that should stay intact. Places outside the repository—such as Jenkins jobs, UI-configured environment variables, developer workstations, webhook receivers, DNS, wikis, and Jira—must be inventoried separately; `git grep` cannot find everything.

Also note cases where the old ID string is URL-encoded, constructed from multiple variables, or stored in a secrets manager. When updating secrets, never print secret values into logs.

### 3.2. Preparing Communication and Change Window

- Announce **old ID → new ID**, change window, affected repositories/integrations, and points of contact for issues.
- Ask teams to temporarily pause merges/deployments during the agreed cutover window to avoid inconsistent results.
- Prepare a checklist and before/after evidence: current URLs, Git remotes, latest build, a sample webhook event, and website/package if applicable.
- Prepare incident handling: prioritize **fixing dependent URLs/configs**; do not assume reverting the ID back is always possible, as the old slug might no longer be available or organizational policies may change.

## 4. Changing the Workspace ID in Bitbucket Cloud

**Prerequisites:** You are a workspace administrator, have inventoried impacts, and are authorized to proceed. Only perform these steps on an approved workspace. If learning, stop at viewing the UI or use your own test workspace.

Per Atlassian's **Change a workspace ID** documentation:

1. Sign in to https://bitbucket.org with the right administrative Atlassian account.
2. Select your avatar, switch to the workspace to rename, or choose **All workspaces** and select the workspace.
3. Select **Settings** → **Workspace settings**.
4. Locate the **Workspace ID** field and select **Change** (or equivalent action).
5. Enter the new ID, e.g., `teamplatform`. Check character rules and availability.
6. Review the list of affected repositories displayed by Bitbucket, confirming the right workspace.
7. Follow the prompts to confirm changing the ID.
8. Reopen the workspace using the new ID, check repositories, and copy the new URL from the **Clone** button.

If the **Change** option is not visible, check your role and how the workspace is governed; the workspace may be in Atlassian Administration, where access/settings vary by governance model. Do not transfer resources to another workspace as a substitute for changing the ID.

> **The UI change is only the first part.** Atlassian instructs updating configuration files, builds, and all references to the old URL afterward. Do not mark the change done just because the new name appears on screen.

## 5. Updating Each Member's Git Remote

### 5.1. For HTTPS

In **each local clone** using the `serviceapi` repository, run:

~~~bash
# Check current remotes.
git remote -v
git remote get-url origin
git remote get-url --push origin

# Example switching from old ID to new ID, keeping HTTPS.
git remote set-url origin https://bitbucket.org/teamplatform/serviceapi.git

# Verify the updated remote.
git remote -v
git ls-remote origin HEAD
~~~

`git remote set-url` only changes the remote address **on the local machine**; it does not rename the workspace on the server, does not delete commit history, and does not push any changes. `git ls-remote origin HEAD` tests connectivity and read access to the remote **without pushing**.

If the repository has a **separate push URL** (`remote.origin.pushurl`), check with `git remote get-url --push origin` and update the push URL config to the new URL if needed. Also inspect other remotes like `upstream`, `fork`, or submodule remotes if they contain the old ID.

### 5.2. For SSH

~~~bash
git remote -v
git remote set-url origin git@bitbucket.org:teamplatform/serviceapi.git
git remote -v
git ls-remote origin HEAD
~~~

`git remote set-url` **does not modify your SSH key**. SSH keys and access permissions are still governed by account/repository configuration. If `git ls-remote` reports `Permission denied (publickey)`, check registered keys and your SSH agent; if it reports `Repository not found`, check the workspace ID/repository slug and permissions.

**Recommendation:** Copy the URL from **Clone → HTTPS/SSH** of the updated repository. Do not guess URLs if the repository slug was also changed or uses custom settings. Never embed passwords/API tokens in URLs.

### 5.3. Easily Overlooked Cases

- **Git submodules:** find and update URLs containing the old ID in `.gitmodules` if present; then sync local config via `git submodule sync --recursive` and verify submodules.
- **Multiple working trees:** check remote configurations for every Git repository clone.
- **Source URLs in IDEs:** some IDEs follow Git remotes, while sync utilities or account connectors may store separate URLs.
- **Read-only CI copies:** build agents or deploy hosts may use cached clones/checkouts with the old URL; re-verify updated jobs before clearing caches.

## 6. Updating REST APIs, Pipelines, and Integrations

### 6.1. REST API and Automation

With the Bitbucket Cloud REST API, many endpoints accept the workspace in the path. Simulated example:

~~~text
GET https://api.bitbucket.org/2.0/workspaces/teamlegacy
GET https://api.bitbucket.org/2.0/repositories/teamlegacy/serviceapi

→ after changing ID:

GET https://api.bitbucket.org/2.0/workspaces/teamplatform
GET https://api.bitbucket.org/2.0/repositories/teamplatform/serviceapi
~~~

Audit bots, webhook receivers, Terraform/providers, reporting tools, deployment scripts, and any variables assembling URLs from slugs. If a system uses **workspace UUID**, check official API docs and responses; the Bitbucket API exposes both `slug` and `uuid` fields, yet not every endpoint or library accepts both parameter formats interchangeably. Do not convert formats in bulk without verification.

Test at least one authenticated API call with **least privilege** and record the response code. `404` may indicate an old URL, wrong slug, or missing access; `401/403` typically requires checking authentication/authorization. Do not expose tokens in terminal logs/shared docs.

### 6.2. Bitbucket Pipelines

Bitbucket Pipelines provides default variables, such as:

- `BITBUCKET_WORKSPACE`: the workspace value in the build context.
- `BITBUCKET_WORKSPACE_UUID`: the workspace's UUID.
- `BITBUCKET_REPO_FULL_NAME`: full name in `workspace/repository` format.
- `BITBUCKET_REPO_SLUG`: the repository slug.

A pipeline snippet hardcoding the old name must be updated:

~~~yaml
# Illustration: previously scripts contained hardcoded URLs.
pipelines:
  custom:
    verify-workspace-url:
      - step:
          name: Print repository context
          script:
            - echo "Current workspace $BITBUCKET_WORKSPACE"
            - echo "Repository $BITBUCKET_REPO_FULL_NAME"
~~~

The example above only **prints non-secret info** to verify values, without deploying or calling APIs. Prefer appropriate system variables instead of hardcoding `teamlegacy` in scripts; still verify whether any downstream consumer expects a fixed value. Also audit:

- `bitbucket-pipelines.yml`, pipeline imports, and workspace/repository/deployment custom variables.
- Source URLs in steps cloning additional repositories or pulling external dependencies/packages outside the current repo.
- Image/package publish commands, build status badges/links, and URLs triggering pipelines via REST API.
- Preconfigured runners and build hosts: verify jobs run successfully and check integrations using the old ID if any.

Default variables do not replace updating URLs hardcoded inside scripts or external tools.

### 6.3. Webhooks, Code Review, and Merge Checks

Changing the workspace ID **does not mean external webhook receiver URLs must change**. However, webhook receivers may filter events by `repository.full_name`, compare clone URLs, or build commit/PR links using the old value.

Proper verification workflow:

1. Review the repository's webhook configuration and receiver list; check whether the receiver references `teamlegacy/serviceapi`.
2. After changing the ID, send a test event in an authorized environment and inspect receiver event logs and processing status.
3. Open an existing PR via the new URL and confirm reviews/merge checks still display and evaluate per policy.
4. If Jira, chat, status pages, or bots generate links automatically, confirm newly generated links contain the new workspace ID.

Do not assume **permissions, branch restrictions, merge checks, or runners are deleted** by changing the slug of the same workspace; **actively verify** critical safeguards after the change.

## 7. Post-ID-Change Acceptance Testing

Record results in order from Git access through release workflows.

| Test group | How to execute | Passes when |
| --- | --- | --- |
| **Workspace/repository** | Open new URL in browser; inspect Source/PRs | Right workspace, right repo, proper permissions |
| **Git** | `git remote -v`, `git ls-remote origin HEAD` | New URL, remote read succeeds |
| **Write flow** | On an allowed test branch, push and open a PR per team workflow | Push/PR works; branch restrictions still apply |
| **Pipelines** | Run appropriate build/tests and inspect variables/URLs | Checkout, build, and integration steps succeed |
| **Webhooks/API** | Send test event or authorized API request | Receiver identifies the right repo and processes normally |
| **Packages/website** | Attempt to install or read package; open new website | New paths and consumers work |
| **Documentation links** | Open key READMEs/badges/tickets/docs | Active links lead to the right resources |
| **Permissions and protections** | Check groups, branch policies, merge checks, runners | Team policies apply as expected |

### Diagnosing Failed Tests

| Symptom | Investigation path |
| --- | --- |
| `fatal: repository ... not found` | Check cached old URL, repository slug, account, and read permission |
| HTTPS returns 401/403 | Check credential/token validity and scope; do not immediately blame the ID change |
| SSH returns `Permission denied (publickey)` | Check key/agent/permissions; SSH URI must match the new clone URL |
| Clone succeeds, push fails | Check separate push URL, write permission, branch restrictions, and PR requirements |
| CI checkout fails | Search for old URL in job config, variables, credential store, caches, or submodules |
| API 404 | Check path with new slug, app permissions, and endpoint used |
| Webhook arrives but bot ignores it | Check old `workspace/repo` filters or payload URLs |
| Website/package not found | Check new hostname/namespace and consumer config |

When an issue occurs, **do not hastily revert the workspace ID**. First identify un-updated dependencies; reverting the ID could break integrations that already switched to the new URL. Administrators must weigh old name availability, access permissions, and completed changes before choosing a recovery path.

## 8. Safe Hands-On Exercise: Simulating a Git Remote Update

This exercise practices **evaluating and updating local URLs** **without changing a real workspace ID** and **without needing Bitbucket access**. Use Git Bash/macOS/Linux in a practice directory:

~~~bash
mkdir bitbucket-workspace-rename-lab
cd bitbucket-workspace-rename-lab
git init

# Add an example remote; this repository does not need to exist.
git remote add origin https://bitbucket.org/teamlegacy/serviceapi.git

# Inspect URL before change.
git remote -v

# Simulate after administrator changes the ID.
git remote set-url origin https://bitbucket.org/teamplatform/serviceapi.git

# Inspect local config after change.
git remote -v
git remote get-url origin
~~~

Expected `git remote -v` output after updating looks like:

~~~text
origin  https://bitbucket.org/teamplatform/serviceapi.git (fetch)
origin  https://bitbucket.org/teamplatform/serviceapi.git (push)
~~~

Do not run `git fetch` or `git push` against this simulated address; it is not an authorized repository. This exercise demonstrates:

- `git remote add` and `git remote set-url` operate on **local** Git configuration.
- A real ID change on Bitbucket must be performed by an administrator via the UI with an impact plan.
- Every workstation/integration storing the old URL must be checked; fixing one machine **does not fix** anyone else's machine.

### Team Scenario: Company Workspace Rebrand

A team manages 12 repositories in workspace `teamlegacy`. Marketing proposes the brand name "Platform Engineering", while security requires the new ID `teamplatform`. DevOps discovers:

- 12 repository remotes used by developers;
- 3 Jenkins jobs checking out via HTTPS with the old slug;
- 2 packages installed by other build systems from the registry;
- 1 documentation website using the workspace ID;
- 1 webhook receiver identifying repositories via `repository.full_name`;
- 1 Jira automation posting PR links to tickets.

**Problem:** Changing only the display name preserves URLs; changing the workspace ID requires planning updates to all references. The change owner must specify owners, execution time, test steps, and change closure criteria. A sound minimal plan:

1. Separate the **workspace name** vs. **workspace ID** requests, confirming the mandatory reason for changing the ID.
2. Tabulate the 12 repos and 8 key dependencies, identifying owners and update plans.
3. Choose a low-build/deploy window; notify developers and package/website consumers.
4. Workspace admin changes the ID via **Workspace settings**, confirming the affected repository list.
5. Each owner updates URLs in Git, Jenkins, packages, website, receiver, and Jira; tests read/write, API/webhook, and pipelines.
6. Publish the new canonical paths, clean up remaining old references in configs/docs; log any errors and owners for follow-up.

**Do not use `git push --mirror` or repository ownership transfer** to solve a workspace ID change: those are different operations with different risks and purposes.

## 9. Completion Checklist and Self-Check Questions

### Pre-Approval Checklist

- [ ] Distinguished between changing **workspace name** and **workspace ID**.
- [ ] Confirmed workspace administrator and validity/availability of the new ID.
- [ ] Listed repositories, owners, HTTPS/SSH paths, and dependencies on the old slug.
- [ ] Inventoried CI/CD, APIs, webhooks, packages, static websites, Jira, doc links, and runners if any.
- [ ] Agreed on timing, notifications, test cases, and incident response.

### Post-Change Checklist

- [ ] Workspace/repositories accessible via new URLs; **Clone** button shows appropriate URLs.
- [ ] Developers and CI/CD have updated `origin`/push URLs/submodules/job configs as needed.
- [ ] Pipelines and API/webhook/package/website dependencies use the new ID.
- [ ] Key PR, wiki, README, badge, and documentation links checked.
- [ ] Permissions, branch restrictions, merge checks, code reviews, and runners accepted.
- [ ] Announced new addresses and logged status of any remaining integrations to address.

### Self-Check

1. Why does changing **workspace name** usually have far less impact than changing **workspace ID**?
2. If `git remote -v` still shows `teamlegacy` after the admin changed it to `teamplatform`, which command updates local Git?
3. A webhook receiver only accepts `repository.full_name == "teamlegacy/serviceapi"`. After an ID change, what needs checking?
4. Why test both **Git clone/fetch** and **pushing via PR workflow**, rather than merely opening the repository in a browser?
5. Why should you not assume old links redirect or immediately revert the ID if one CI job fails?

## Official References

- [Atlassian Support — Change a workspace ID](https://support.atlassian.com/bitbucket-cloud/docs/change-a-workspace-id/): Admin workflow and URL change warnings.
- [Atlassian Support — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): How workspace ID appears in URLs; distinguishing ID from display name.
- [Atlassian Support — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/): Git HTTPS/SSH URLs and the `git remote set-url` command.
- [Atlassian Developer — Bitbucket Cloud REST API, Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/): Endpoints, `slug` and `uuid` properties.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): Default Pipelines environment variables.
- [Atlassian Support — Transfer repositories and groups to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repositories-and-groups-to-a-workspace/): Repository transfer workflow, distinguished from changing workspace ID.

> **Key takeaway:** Changing a workspace ID changes every URL that depends on the slug. The UI operation is only part of the work; inventorying, updating references, and testing related systems determine whether the change succeeds in practice.
