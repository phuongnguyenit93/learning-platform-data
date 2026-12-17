# Sharing Code Snippets and Controlling Privacy

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams often need to share short code fragments, deployment commands, configuration examples, SQL queries, or sample requests for quick collaboration. Not everything needs to become a full repository. **Bitbucket Snippets** provide a place to store and share standalone code fragments or files, backed by Git version history and comment support.

However, a public snippet can be viewed by unauthenticated visitors, while a private snippet owned by a workspace can be viewed by workspace members. Therefore, choosing the right **owner**, **public/private** visibility, and sharing method is a key part of protecting source code.

After this lesson, you will be able to:

1. Distinguish **Snippet**, **Repository**, **Wiki**, and documentation files inside a repository.
2. Create a new snippet, select a personal/workspace owner, add one or more files, and configure privacy.
3. Understand who can view or edit public/private snippets according to Bitbucket Cloud documentation.
4. Clone a snippet locally, edit its contents, commit, and push to the supported branch.
5. Share links, use comments/watching, and inspect revision history.
6. Use the REST API and appropriate scopes to read, create, update, or delete snippets.
7. Handle risks of secret leaks, choosing the wrong owner, accidental public sharing, and stale access permissions.

> **Scope:** This lesson applies to **Bitbucket Cloud** at https://bitbucket.org. Bitbucket Data Center may have different UIs and APIs. Workspace names, filenames, users, and URLs in examples are hypothetical. Never put passwords, API tokens, private keys, customer data, or sensitive production configurations into a snippet for demonstration.

## 1. What Is a Snippet?

### 1.1. Snippets Are for Sharing Small Content

A **Snippet** is an object on Bitbucket Cloud used to share one or more code fragments or files with yourself, workspace members, or anyone on the Internet. Snippets suit small, self-contained content that can be exchanged independently of the main repository, such as:

- Bash/PowerShell commands for environment diagnostics.
- JSON request/response examples for an API.
- Illustrative SQL queries containing no real data.
- Sample YAML configuration snippets stripped of secrets.
- Utility scripts for troubleshooting or repetitive tasks.
- A Markdown file explaining a specific workaround.

Bitbucket Snippets feature:

- Support for **multiple files in a single snippet**, not just one text box.
- Support for both text files and binary files.
- Syntax highlighting matched to the appropriate language.
- Git-backed version history; users can clone and push changes.
- Support for comments, watching, and a REST API.

### 1.2. How Does a Snippet Differ from a Repository and a Wiki?

| Resource type | Best suited for | Access control and collaboration |
| --- | --- | --- |
| **Snippet** | Small code fragments, examples, scripts, or file bundles needing quick sharing | Choose public/private; supports cloning, version history, and comments |
| **Repository** | Product/service source code, multiple branches, commits, PRs, and CI/CD | Read/Write/Admin permissions, branch restrictions, pull requests, merge checks, Pipelines |
| **Wiki** | Project documentation, operational guides, and explanatory content | Organized by pages; permissions depend on wiki/repository |
| **Files in repository** | Docs or configs tied to the source code lifecycle | Reviewed via branches/PRs and stored in repository history |

For example:

- An illustrative SQL query can be shared via a **snippet**.
- Service architecture docs belong in the repository's `docs` directory or Wiki so they have owners, reviews, and project-tied versioning.
- Application source code requiring tests, branches, PRs, merge checks, and Pipelines belongs in a **repository**.

**Never use a snippet as a substitute for a repository for production code.** Snippets do not provide the branch/PR workflow, branch protection, or CI/CD of a full repository.

### 1.3. Snippets Also Have Git History

Whenever snippet content changes, Bitbucket records a revision/commit. This lets you inspect prior changes, though it does not mean snippets share the full Git workflow of a standard repository.

A single snippet can hold multiple files, for example:

~~~text
deployment-example/
├── README.md
├── deploy.sh
└── sample-config.yaml
~~~

Files inside the same snippet are shared as one unit. When updated, viewers can inspect the snippet's revision history and changed contents.

## 2. Understanding Owner and Privacy Before Creating

This is a critical decision because **a snippet's owner cannot be changed after the snippet is saved for the first time**.

### 2.1. Choosing Ownership in "Create in"

When clicking **Create → Snippet**, Bitbucket displays a **Create in** field to choose the owner:

- **Personal account:** the snippet belongs to your personal account.
- **Workspace:** the snippet belongs to your team's or organization's workspace.

Decide on ownership before clicking Create snippet. Atlassian documentation notes that after the initial save, you cannot change the owning workspace of a snippet. Therefore, if a snippet is a shared team asset, choose the right managed workspace from the start rather than creating it under a personal account intending to transfer it later.

Choosing a workspace owner also does not mean every member automatically has identical edit rights in every case. Distinguish between permission to view content and permission to edit content.

### 2.2. Public vs. Private

Bitbucket Cloud offers two visibility modes:

| Mode | Who can view? | Consequence |
| --- | --- | --- |
| **Public** | Anyone on Bitbucket, including unauthenticated visitors | Content can be opened via public link and shared broadly |
| **Private** | Workspace members only | People outside the workspace cannot view private content |

The REST API represents this state via the `is_private` property:

- `is_private = false`: public snippet; everyone including anonymous users can view it.
- `is_private = true`: private snippet; only workspace members can view it.

**Private does not mean visible only to the creator.** For a private snippet owned by a workspace, workspace members can view its contents. If a workspace includes many teams or contractors, the member scope may be wider than your immediate project team.

For public snippets owned by a workspace, Atlassian documentation states that **any workspace member can edit the snippet**. For edit permissions in other owner/visibility combinations, verify actual permissions in the UI or API rather than inferring edit access from view access. API write scope also only modifies snippets the authenticated identity has permission to edit.

### 2.3. Which Mode Should You Choose?

| Scenario | Suggested owner | Suggested privacy |
| --- | --- | --- |
| Personal code example without sensitive info | Personal account | Private if personal-only; Public if intentionally sharing widely |
| Utility script shared across a DevOps team | Team's workspace | Private |
| Public API example approved for release | Workspace or owner aligned with maintenance workflow | Public |
| Config example for internal stakeholders | Project workspace | Private |
| Content containing tokens, passwords, private keys, or customer data | Do not create a snippet with real content | Strip/redact sensitive data before sharing |

**Safety rule:** If unsure whether content may be public, do not choose Public. However, Private also does not replace per-repository/group access control: workspace members can still view workspace-owned private snippets.

### 2.4. Workspace Privacy and Snippet Privacy Are Two Separate Layers

A workspace can be set to **Public** or **Private**, yet a public workspace can still hold private content, and a private workspace can hold public content unless public content is blocked by policy.

With **Bitbucket Cloud Premium**, admins can enable **Do not allow public content inside this workspace** to require all workspace content to stay private. **Access controls** can also require users to enable two-step verification or restrict IP addresses allowed to access private content.

When sharing organizational snippets, check all four:

1. Privacy of the snippet itself.
2. Owner (personal vs. workspace).
3. Workspace membership and policies.
4. Access controls / Privacy enforcement policies if on Premium.

Do not assume setting a workspace to Private automatically converts all existing snippets to Private. Verify each resource's state and active workspace policies.

## 3. Creating a Snippet via the Bitbucket Cloud UI

### 3.1. Preparing Content

Before creating a snippet:

- Clarify the purpose and intended audience.
- Determine whether the owner should be personal or workspace.
- Confirm the content is cleared for the chosen Public or Private scope.
- Remove tokens, passwords, cookies, private keys, URLs with credentials, and customer data.
- Give files clear names and select appropriate languages/syntax.
- If multiple files are involved, group related files into the same snippet.

Safe content example:

~~~bash
# Check sample API service in test environment.
curl --fail --silent --show-error \
  https://api.example.invalid/health
~~~

The domain `example.invalid` is strictly hypothetical; the command contains no tokens or production data.

### 3.2. Steps to Create a Snippet

Per Atlassian's **Snippets overview** guide:

1. Log into Bitbucket Cloud.
2. Click the **Create** button in the navigation bar.
3. Choose **Snippet** from the list.
4. Paste your code into the editor or drag files from your machine onto the page.
5. Choose **Create in** to specify personal or workspace ownership.
6. Select **Public** or **Private**.
7. Enter a title and verify the list of added files.
8. Review content, privacy, and owner.
9. Click **Create snippet**.
10. Open the newly created snippet page to verify its URL, content, and visibility status.

After the first save, the snippet's owner/workspace cannot be changed. If you picked the wrong owner, coordinate with an admin and create a new snippet under the right owner; do not rely on transferring ownership afterward.

### 3.3. Creating a Multi-File Snippet

A single snippet can bundle multiple related files:

~~~text
api-diagnostic/
├── README.md
├── health-check.sh
├── request-example.json
└── expected-response.json
~~~

Example:

**README.md**

~~~markdown
# API diagnostic example

Purpose: illustrate checking a test environment's health endpoint.

- Contains no tokens.
- Uses no real customer data.
- Replace the endpoint with your assigned sandbox address.
~~~

**health-check.sh**

~~~bash
#!/usr/bin/env bash
set -euo pipefail

API_BASE_URL="https://api.example.invalid"
curl --fail --silent --show-error \
  "$API_BASE_URL/health"
~~~

**request-example.json**

~~~json
{
  "requestId": "demo-001",
  "action": "validate"
}
~~~

When dragging multiple files onto the snippet creation page, inspect every filename and file content before saving. Never include `.env` or secret-bearing files just because they sit next to source code in your working directory.

## 4. Sharing Snippets and Controlling Viewers

### 4.1. Sharing Links

After creating a snippet:

1. Open the snippet page.
2. Copy the URL from your browser or share option if available.
3. Send the URL through an organization-approved channel.
4. Explicitly state whether the snippet is Public or Private and which workspace recipients must belong to.
5. Test with a suitable account to confirm recipients can view it.

For Public snippets, recipients can open them without logging into Bitbucket. For Private snippets, recipients must log in with an Atlassian account that is a member of the owning workspace.

**Do not treat an obscure URL as a security boundary.** If content must be restricted, set it to Private and manage workspace membership; never rely on merely sending the link to a few people.

### 4.2. Private Snippets Lack Per-User Repository ACLs

A Bitbucket repository can grant Read/Write/Admin per user/group. Snippets use a simpler sharing model:

- Public: anyone can view.
- Private: workspace members can view.
- Workspace-owned snippet: viewer scope ties to workspace membership.
- Edit permissions depend on owner and actual user rights; API write affects only snippets the user is permitted to edit.

If you need to restrict content to **only a small subgroup** inside a workspace, a private snippet may be too broad because any workspace member falls within view scope. In that case, consider a private repository with specific user/group permissions or a doc platform with finer ACLs.

### 4.3. Never Share Secrets via Snippets

Never put the following into a snippet, even a Private one:

- Passwords, API tokens, app credentials, access tokens, or session cookies.
- SSH private keys, GPG private keys, or certificate private keys.
- Production config files with secrets or connection strings containing passwords.
- Personal/customer data, transaction records, or unauthorized data.
- Source code or docs bound by unapproved NDAs/licenses.

Private snippets remain viewable by workspace members. Anyone able to view can clone the content locally, so changing privacy afterward does not revoke already-downloaded copies.

If a secret was placed into a snippet:

1. Revoke or rotate the secret immediately at the issuing system.
2. Assess who may have viewed, cloned, or downloaded the content.
3. Delete/remediate the snippet content per governance procedure.
4. Inspect revision history and shared copies.
5. Log the incident and update practices to prevent recurrence.

Simply deleting the secret from the current revision **does not prove** it was never exposed in older revisions or external copies.

## 5. Editing, History, and Snippet Comments

### 5.1. Editing Content on Bitbucket

Open an existing snippet and use the UI edit controls:

1. Open the snippet page.
2. Choose **Edit** if your account has edit permission.
3. Update the title or file contents as needed.
4. Inspect content and attached files.
5. Save changes.
6. Reopen the snippet to confirm the new revision and updated content.

View access does not automatically grant edit access. If Edit is unavailable or saving is rejected, verify owner, membership, and logged-in identity permissions.

### 5.2. Tracking Revisions

Snippets are built on Git, so changes are saved as revisions/commits. The snippet page provides history so users can inspect versions and changes.

Use history when you need to:

- Identify what content changed.
- Compare two revisions.
- Check who authored a commit and its change message.
- Reference older content or restore manually.

Revision history does not replace a repository's approval workflow. If content affects production software or release configs, move it into a repository and manage it via branches/PRs.

### 5.3. Comments and Watching

Bitbucket Snippets support comments and watching:

- **Comment:** discuss snippet content, ask questions, or clarify examples.
- **Reply:** reply to existing comment threads.
- **Watch:** follow a snippet to receive activity notifications.
- **Unwatch:** stop following when notifications are no longer needed.
- **Watchers:** list followers via appropriate permissions/API.

Commenting is not editing. If a viewer can comment but cannot edit, those two actions are governed by separate permissions.

## 6. Cloning a Snippet Locally and Updating Safely

### 6.1. Cloning Using the URL Provided by Bitbucket

Per Atlassian guidance:

1. Select **Snippets** in the sidebar.
2. Open the snippet title to clone.
3. Click **Clone** at the top-right corner of the snippet page.
4. Copy the displayed URL or clone command.
5. Open a terminal, change into your working directory, and run the clone command.

Illustrative example:

~~~bash
git clone https://bitbucket.org/snippets/team-platform/abcd12
cd abcd12
git status
git remote -v
~~~

The URL `team-platform/abcd12` is only an example. Use the real URL from your snippet's **Clone** button. For private snippets, authenticate with an account permitted to view/clone and supported Bitbucket credentials.

### 6.2. Editing and Committing Locally

After cloning:

~~~bash
# Check initial status.
git status

# Edit files with your editor.
# Then inspect changes:
git diff

# Stage the updated file.
git add README.md

# Commit with a descriptive message.
git commit -m "docs: clarify diagnostic snippet usage"

# Check local history.
git log --oneline -5
~~~

Commit only necessary files. Run `git status` and `git diff` before committing to avoid accidentally staging temporary files, logs, secrets, or unrelated data.

### 6.3. Snippets Do Not Support Pushing Branches

This is a critical difference from normal repositories:

- You **cannot push branches** of a snippet to Bitbucket Cloud.
- You can create a local branch to work on, but before pushing you must **merge changes back into your local main branch**.
- Attempting to push a branch other than main will fail.

Example:

~~~bash
# Create a local branch to test changes.
git switch -c docs/update-example

# Edit file, then:
git add README.md
git commit -m "docs: update snippet example"

# Return to main and merge the local branch.
git switch main
git merge --ff-only docs/update-example

# Verify status before pushing.
git status
git log --oneline -5

# Push main changes up to the snippet.
git push origin main
~~~

If Git refuses a fast-forward merge, stop and inspect history/branches. Never use hard resets or force pushes to force an update without understanding the impact. If a local snippet clone uses a different default branch name, inspect the cloned status and UI docs instead of guessing.

**Do not run `git push origin docs/update-example`:** Bitbucket Snippets reject separate branch pushes. Merge changes into local main before pushing.

### 6.4. When Multiple People Edit the Same Snippet

Before pushing, fetch remote state:

~~~bash
git fetch origin
git status
git log --oneline --decorate --all -10
~~~

If remote main has new commits while your local copy changed too, integrate changes via proper Git workflow, resolve conflicts, and review the diff before pushing main.

For important snippets edited by multiple people, designate an update owner or migrate content into a repository. Snippets lack the full branch/PR workflow to coordinate parallel reviews cleanly.

## 7. Managing Snippets via REST API

### 7.1. Commonly Used Endpoints

Bitbucket Cloud REST API provides a Snippets endpoint group. Key endpoints include:

| Need | HTTP method and endpoint |
| --- | --- |
| Create snippet under authenticated user | `POST /2.0/snippets` |
| List workspace snippets | `GET /2.0/snippets/{workspace}` |
| Create snippet under workspace | `POST /2.0/snippets/{workspace}` |
| Read a snippet | `GET /2.0/snippets/{workspace}/{encoded_id}` |
| Update a snippet | `PUT /2.0/snippets/{workspace}/{encoded_id}` |
| Delete a snippet | `DELETE /2.0/snippets/{workspace}/{encoded_id}` |
| Read comments | `GET /2.0/snippets/{workspace}/{encoded_id}/comments` |
| Create comment | `POST /2.0/snippets/{workspace}/{encoded_id}/comments` |
| View revisions/commits | `GET /2.0/snippets/{workspace}/{encoded_id}/commits` |
| List watchers | `GET /2.0/snippets/{workspace}/{encoded_id}/watchers` |

In the JSON representation, `is_private` reflects privacy status. When creating a snippet under a workspace, use the endpoint containing `{workspace}`; the endpoint without workspace creates a snippet under the authenticated user's account.

### 7.2. Reading a Snippet via API

Example HTTP request:

~~~http
GET https://api.bitbucket.org/2.0/snippets/team-platform/abcd12
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

The token is only a placeholder. Applications should fetch secrets from a secret manager and pass them in the `Authorization` header; never hardcode tokens in source code, URLs, or logs.

The JSON response may contain metadata such as title, owner, creator, created/updated timestamps, and `is_private`. File contents have separate links. The API also supports `multipart/related` responses to fetch multiple content parts in one response.

### 7.3. API Token Scopes

For **personal Atlassian API tokens** used with Bitbucket Cloud, snippet-related scopes include:

| Operation | Scope |
| --- | --- |
| Read snippet | `read:snippet:bitbucket` |
| Create/update snippet | `write:snippet:bitbucket` plus read scope if endpoint requires it |
| Delete snippet | `delete:snippet:bitbucket` |
| OAuth/Connect app read snippet | `snippet` |
| OAuth/Connect app create/update snippet | `snippet:write` |

**Write does not automatically imply Read.** Creating or updating snippets via API token may require both `read:snippet:bitbucket` and `write:snippet:bitbucket` per endpoint documentation. Deleting snippets uses a dedicated Delete scope. Grant only the scopes your application actually needs.

If automation only needs to list and read snippets, do not grant Write/Delete. If a job only updates managed snippets, verify exact endpoints and permissions before assigning scopes.

### 7.4. Filtering Snippets by Role

The workspace list endpoint supports a `role` parameter:

- `owner`: snippets owned by the current user's personal workspace.
- `contributor`: snippets the user watches or has collaborated on.
- `member`: all snippets in the workspace if the user is a member; if not a member, only public snippets they watch may appear per API documentation.

Results are paginated. If the caller is not a workspace member, the API returns only public snippets of that workspace regardless of the `role` filter. Therefore, do not conclude a workspace has no snippets from an empty response page; verify permissions and caller identity first.

## 8. Governance and Privacy Review Workflow

### 8.1. Pre-Sharing Checklist

| Question | If the answer is "unsure" |
| --- | --- |
| Is the content cleared for the intended audience? | Do not create Public; verify owner and privacy |
| Does it contain secrets or personal data? | Strip them and inspect every file |
| Is the owner the right workspace/account? | Stop and confirm before the first save |
| Is Private narrow enough? | Consider a private repository or finer ACL system |
| Do viewers genuinely need edit access? | Grant write permissions/credentials only where required |
| Does the snippet need multiple branches/PRs/reviews? | Move the content into a repository |
| Which channel will carry the link? | Pick an approved internal channel and state privacy clearly |

### 8.2. Reviewing Shared Snippets

Periodically audit:

1. Snippets owned by the workspace.
2. Which snippets are Public and whether their content remains suitable for public access.
3. Whether private snippets are still needed and owned properly.
4. Whether content holds tokens/secrets or stale instructions.
5. Who is watching or collaborating on snippets if governance requires tracking.
6. Whether unused apps/API tokens still hold Snippet scopes.
7. Whether links referenced in wikis, READMEs, issues, chat, or project docs remain accurate.

Premium workspaces can use Access controls to require two-step verification and restrict IPs accessing private content. If the organization enforces disabling public content, verify existing public snippets are remediated per policy.

### 8.3. Deleting or Replacing a Snippet

Before deleting:

- Confirm with the owner and content custodian.
- Check for references in documentation or automation.
- Archive required revisions per organizational retention policy.
- Notify active users if deletion impacts workflows.
- Revoke related tokens or credentials if any secret leak is suspected.

The API supports `DELETE /2.0/snippets/{workspace}/{encoded_id}` and requires the corresponding delete scope. Deleting a snippet on Bitbucket does not delete cloned copies, downloaded files, logs, or copies saved by others. If a secret was exposed, you must still rotate/revoke it at the source system.

## 9. Practical Scenarios

### Scenario A — Sharing an Internal API Health-Check Script

The DevOps team has a script testing health endpoints. Many developers need it, without creating a dedicated repository.

**Appropriate design:**

- Owner: DevOps workspace.
- Privacy: Private.
- Content: sample script targeting sandbox endpoints, containing no tokens.
- Editing: restricted to users with edit permissions per actual configuration.
- Sharing: send URL to workspace members and document how to clone/run.
- Review: periodically audit content and links.

If the workspace has hundreds of members and only the DevOps team may view the script, a private snippet may be too broad. Consider a private repository with specific group permissions.

### Scenario B — Publishing an Open-Source Example

A team wants to publish sanitized request/response examples for the community.

**Appropriate design:**

1. Confirm publication rights and licensing.
2. Strip customer data, tokens, and internal URLs.
3. Choose an owner responsible for long-term maintenance.
4. Select **Public** once content is approved.
5. Open the link in an unauthenticated browser to verify public visibility.
6. Monitor comments/watchers and update as examples evolve.

Because public snippets are visible to anonymous users, avoid fake data shaped like real customer records if there is risk of confusion.

### Scenario C — Private Snippet Viewed by an Outsider?

A developer sends a snippet URL to a partner, who opens it even though the developer thought it was private.

**How to investigate:**

1. Open the snippet and check its Public/Private status.
2. Check whether the owner is a workspace or personal account.
3. Check whether the recipient is a workspace member or logged into another authorized account.
4. Check workspace privacy and Premium privacy enforcement settings if applicable.
5. If the snippet was actually Public, trigger public-exposure handling; check revision history and shared copies.
6. If secrets were present, revoke/rotate immediately rather than merely toggling privacy.

### Scenario D — Cannot Push a Branch to a Snippet

A developer clones a snippet, creates branch `feature/update-doc`, edits a file, and runs:

~~~bash
git push origin feature/update-doc
~~~

Git rejects the push because Snippets do not support pushing separate branches.

**Resolution:**

~~~bash
git switch main
git merge --ff-only feature/update-doc
git push origin main
~~~

If the local branch cannot fast-forward, inspect history and integrate safely. If the team needs multiple branches, reviews, merge checks, and pipelines, convert the content into a repository instead of simulating PR workflows inside a snippet.

## 10. Hands-On Exercise

### Preparation

- Access to a sandbox workspace.
- An Atlassian account with appropriate permissions.
- Two non-sensitive files: `README.md` and `health-check.sh`.
- Do not use production endpoints, real credentials, or real data.

### Part A — Create a Workspace-Owned Private Snippet

1. Select **Create → Snippet**.
2. Paste the README and health-check contents into the editor or drag both files in.
3. Under **Create in**, select the sandbox workspace.
4. Select **Private**.
5. Review owner, privacy, filenames, and contents.
6. Click **Create snippet**.
7. Open the snippet page and confirm Private status.

### Part B — Verify View Permissions

1. Use a workspace member account to open the snippet.
2. Use an account outside the workspace (if a suitable test environment exists) to attempt opening the URL.
3. Compare results and record access behavior.
4. Do not alter real workspace permissions for the exercise.

### Part C — Clone and Update

1. Open the snippet and click **Clone**.
2. Clone into a practice directory.
3. Edit `README.md`, inspect `git status` and `git diff`.
4. Commit with message `docs: clarify health check usage`.
5. Push the commit to the snippet's `main` branch.
6. If testing a local branch, merge into `main` before pushing; never push a separate branch.

### Part D — Test Read-Level API Access (Optional)

If you hold a validly issued API token with Snippet read scope, call the GET endpoint on the sandbox snippet. Never create live tokens solely for an exercise if you lack credential governance rights.

~~~http
GET https://api.bitbucket.org/2.0/snippets/WORKSPACE/ENCODED_ID
Authorization: Bearer <TOKEN_FROM_SECRET_MANAGER>
Accept: application/json
~~~

Verify the `is_private` metadata and file link list. Never put tokens into docs, shell history, or screenshots.

### Verification Outcomes

| Item | Pass criteria |
| --- | --- |
| Owner | Snippet belongs to the sandbox workspace chosen upfront |
| Privacy | Snippet set to Private |
| Content | Two sample files contain zero secrets |
| Access | Workspace members can view; non-workspace accounts cannot view private snippet |
| Clone | Cloned successfully via the Bitbucket-provided URL |
| Commit | Edits recorded as a revision/commit |
| Push | Pushed to `main` successfully; no separate branch pushed |
| API (if practiced) | GET returns accurate metadata and `is_private` status |
| Workflow | Knows when to use a snippet vs. when a repository is required |

### Self-Check Questions

1. How does a snippet differ from a repository regarding branches, PRs, merge checks, and CI/CD?
2. Can a public snippet be viewed by an unauthenticated visitor?
3. Who can view a private snippet owned by a workspace?
4. Why must you choose the right owner before the first save?
5. Why might a private snippet still be too broad if a workspace has many members?
6. Do snippets support multiple files and binary files?
7. Why can't you push a separate branch to a snippet?
8. When working on a local branch, what must you do before pushing snippet updates?
9. Which scopes read, create/update, and delete snippets via API token?
10. If a secret was put into a snippet, why is deleting current content insufficient?

### Completion Checklist

- [ ] I can distinguish Snippet, Repository, and Wiki.
- [ ] I know how to select personal or workspace owner under Create in.
- [ ] I understand public allows anonymous viewing while private restricts viewing to workspace members.
- [ ] I know view permission and edit permission are separate concerns.
- [ ] I know owner/workspace cannot be changed after the first save.
- [ ] I can create multi-file snippets, clone, commit, and push.
- [ ] I know snippets do not support pushing separate branches.
- [ ] I know how to use comments, watching, and revision history.
- [ ] I understand API scopes for reading, writing, and deleting snippets.
- [ ] I know never to store secrets or sensitive data in snippets, even Private ones.
- [ ] I know to consider a private repository when narrow ACLs, PRs, branches, and CI/CD are needed.

## Official References

- [Atlassian Support — Snippets overview](https://support.atlassian.com/bitbucket-cloud/docs/snippets-overview/): creating snippets, ownership, public/private, cloning, and branch push limits.
- [Atlassian Developer — Bitbucket Cloud REST API: Snippets](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-snippets/): endpoints to create, read, update, delete, comment, revisions, watchers, and the `is_private` field.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): Read/Write/Delete permissions for Snippets and corresponding scopes.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): app read/write Snippets scopes.
- [Atlassian Support — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Access controls, two-step verification, IP allowlists, and workspace privacy enforcement.
- [Atlassian Support — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): managing workspace members and access scope.
- [Atlassian Support — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): comparing repository permissions against snippet sharing.

> **Key Takeaway:** Snippets are a convenient way to share small code fragments/files with Git version history. Public allows everyone to view; Private allows workspace members to view. Choose the right owner upfront, verify viewer scope, never store secrets, and use a repository whenever granular permissions and branch/PR/CI workflows are required.
