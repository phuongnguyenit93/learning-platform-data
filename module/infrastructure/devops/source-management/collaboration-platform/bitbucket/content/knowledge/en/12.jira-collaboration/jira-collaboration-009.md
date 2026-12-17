# Distinguishing Code Read Permissions from Jira Work Item View Permissions

## 1. Lesson Objectives

In Bitbucket Cloud, development teams store source code in Git repositories, create branches, open pull requests (PRs), conduct code reviews, and run Bitbucket Pipelines for testing. Jira Cloud manages the corresponding work, such as requirement `API-142` to fix an authentication bug. When both products are integrated, Jira can display links to Bitbucket commits, branches, PRs, builds, and deployments. However, **seeing a Jira work item does not grant code access**, and **being able to read a repository does not grant Jira work item access**.

After this lesson in the **Jira and Collaboration** chapter, you will be able to:

- Distinguish **Read/Write/Admin** permissions on a Bitbucket repository from **Browse Projects/Browse spaces**, Jira work item view rights, and **View development tools**.
- Understand why Jira and Bitbucket maintain **two separate permission boundaries**, even when sharing an Atlassian account or connected via app integration.
- Explain all four scenarios: code-only access, Jira-only access, access to both, and access to neither.
- Recognize **work item security** (issue security), project/space permissions, and team-managed project access levels.
- Understand why a user can see the **Development panel** yet get a 404 when clicking a commit/PR link to Bitbucket.
- Diagnose and report exact permission gaps without granting Admin, making repositories public, or exposing source code.
- Recommend least-privilege access for developers, reviewers, product owners, and external collaborators.

> **Scope:** Guidance applies to **Bitbucket Cloud + Jira Cloud** and does not apply verbatim to Bitbucket Data Center or Jira Data Center. In Jira Cloud interfaces, the terms **issue → work item** and **project → space** may appear side by side; when mentioning `Browse Projects` or `Browse spaces`, this lesson refers to the corresponding Jira project/space view permission.

## 2. Access Permissions Reside in Two Independent Systems

Picture two resources tied to the same feature:

```text
BITBUCKET CLOUD                            JIRA CLOUD
───────────────────                        ────────────────────────────
Workspace: nhom-san-pham                    Site: nhom-san-pham.atlassian.net
Repository: api-service                     Project / Space: API
Branch: feature/API-142                     Work item: API-142
Commit: 7a8b9c0                            Status: In Progress
Pull request: #36                          Assignee: Lan

   Bitbucket Permissions                    Jira Permissions
   - Repository Read/Write/Admin            - Product/site access
   - Project permissions                    - Browse Projects / Browse spaces
   - Workspace groups                       - Project/space role, permission scheme
   - Branch restrictions                    - Work item / issue security
                                            - View development tools
                 ╲                        ╱
                  ╲____ INTEGRATION _____╱
                    Issue key in branch,
                    commit, or PR
```

**Connecting** both applications and placing issue keys in branches/commits/PRs establishes **development data links**; it **does not merge permissions** between the two systems. Each application continues authenticating users and enforcing its own authorization when opening resources.

| Question | Decision Point | What Must Not Be Inferred |
| --- | --- | --- |
| Who can view or clone private repository source code? | Repository/project/group permissions in **Bitbucket** | Not inferred from being assignee or reporter in Jira. |
| Who can push or edit branches? | Write access and branch restrictions in **Bitbucket** | Not inferred from Edit work items permission in Jira. |
| Who sees a Jira project/space and work item? | **Jira**: Browse, roles, work item security level | Not inferred from Read/Write access in Bitbucket. |
| Who sees the Development section of a Jira work item? | **Jira**: View development tools permission and integration config | Not inferred from having Git clone access. |
| Who can open private commit/PR details when clicking from Jira? | **Bitbucket** checks target resource permissions | Having a link in Development does not grant Bitbucket access. |
| Who can merge a PR into `main`? | **Bitbucket**: repository/branch permissions and merge checks | A Jira work item marked Done does not grant Merge access. |

**Common pitfall:** Signing in with the same Atlassian email does not mean permissions match across both apps. Permissions are assigned per **resource and native mechanism**: Bitbucket workspace/repository versus Jira site/project/work item.

## 3. Code Read Permissions in Bitbucket Cloud

### 3.1. Public vs. Private Repositories

- **Public repository:** Public content can be read without granting explicit Read rights. Never use public repositories to store proprietary source code, tokens, or internal data.
- **Private repository:** Users can only view/clone when repository permissions allow it. Seeing a workspace name or holding an Atlassian account does not guarantee repo readability.

Standard repository permission levels:

| Bitbucket Level | Typical Actions | What It Does Not Grant |
| --- | --- | --- |
| **Read** | View Source, Git history, clone private repository; inspect content for review depending on resource type | Does not allow pushing to repo; does not grant Jira work item access. |
| **Write** | Contribute commits/branches within allowed bounds | Does not bypass `main` branch restrictions; does not grant Jira access. |
| **Admin** | Manage repository, settings, and access rights | Does not make user a Jira project administrator just from Bitbucket admin. |
| **No access** | Cannot view private repository content | Does not block Jira access if separate Jira rights exist. |

Permissions can be **assigned directly**, via **workspace user groups**, or **inherited from Bitbucket project permissions**. A Bitbucket project groups repositories together; it is **not** a Jira project, even if both share the same name.

> **Note on API tokens:** When calling REST APIs, beyond user permissions on the repo, a token also needs matching **scopes**. For example, `read:repository:bitbucket` for reading repositories does not automatically include the scope to read the pull request API. Receiving 403/401 from a REST endpoint due to token scopes differs from lacking Jira view rights.

### 3.2. Read Access Does Not Mean Change Access

Someone with Read can clone a private repository to inspect code, yet **cannot push** branches to the upstream repository. Someone with Write must still obey **branch restrictions**, **merge checks**, and review policies. Jira access cannot "compensate" for missing Write or Merge access in Bitbucket.

Example: Lan has permission to edit and transition Jira work item `API-142`, yet only has Read on `api-service`. Lan can read code but cannot push fixes directly to the upstream repo; she needs Write granted through the proper workflow or must collaborate within allowed paths.

## 4. Work Item View Permissions in Jira Cloud

### 4.1. Jira Site Access Does Not Equal Viewing All Projects

Being able to log into Jira Cloud or holding product access does not prove you can view every Jira project/space. In a **company-managed project**, the **Browse Projects** permission (newer UIs may label this **Browse spaces**) within the permission scheme determines who can search and read project work items, subject to further restrictions.

For example, an employee invited to the Jira site who is not yet in a group/role granted Browse Projects for project `API` can log in yet will not see `API-142` in lists or via direct links.

| Jira Scope | Meaning |
| --- | --- |
| **Site/product access** | Permits using Jira features within granted product scope; does not open all projects. |
| **Browse Projects / Browse spaces** | Permits seeing the project and accessible work items. |
| **Project/space roles and permission schemes** | Determines users/groups granted Browse, Edit, Comment, Transition, etc. |
| **Work item security / issue security level** | Further restricts who can view **a specific work item** inside an already accessible project. |
| **View development tools** | Allows viewing the Development panel and linked dev tool info. |

Jira defines many other permissions such as Create work items, Edit work items, Add comments, and Transition work items. **Viewing an issue does not grant editing, commenting, or transitioning**; each action depends on its specific permission.

### 4.2. Work Item Security Restricts Individual Items

In company-managed projects, admins can configure a **work item security scheme** (formerly issue security scheme). A security level like `Security Team Only` can limit sensitive issues strictly to a named group.

Example:

- Minh holds **Browse Projects** on project `API`.
- Work item `API-142` is a routine task with no extra restriction → Minh can view it.
- Work item `API-199` carries security level `Security Team Only` and Minh is not in the authorized group → Minh **cannot** view `API-199`, despite having access to project `API`.

**Project visibility is the baseline; security levels can further narrow per-issue visibility.** Never lower security levels just to "fix an invisible issue error" when data must remain confidential.

### 4.3. Team-Managed Projects/Spaces

For **team-managed projects/spaces**, Jira uses a different access level and role model than company-managed:

- **Open:** Anyone logged into the Jira site has default member permissions per project config.
- **Limited:** Jira site users can view and comment under default Viewer permissions, without creating or editing work items themselves.
- **Private:** Only users explicitly added to the project/space (plus sufficiently privileged admins) can see related work items.

These levels are Jira's native model and do not substitute for Bitbucket permissions. Before checking a specific permission, identify whether the project is **team-managed or company-managed** to avoid following the wrong menu instructions.

## 5. View Development Tools Permission: Another Layer in Jira

On a Jira work item, the **Development** area displays branches, commits, PRs, builds, deployments, and matching integration info when a Jira admin has connected dev tools. To **see the Development area**, a user needs **View development tools** permission in the Jira project/space, in addition to viewing the work item itself.

Verification flow per Atlassian guidance:

```text
Can you open the Jira work item?
              |
       +------+------+
       |             |
       No           Yes
       |             |
  Check Browse    Have View development tools?
  / issue security         |
                    +------+------+
                    |             |
                    No           Yes
                    |             |
               No Development   Jira + Bitbucket connected
               panel            and data present?
                                  |
                             +----+----+
                             |         |
                             No       Yes
                             |         |
                        Check        Displays dev
                        integration  metadata / links
                                         |
                                         v
                                   Click PR/commit:
                                   Bitbucket checks
                                   repo permissions separately
```

**Distinguish metadata display from content access:** You may see counts of PRs or commits, link names, and dev status in Jira yet **cannot open source code or private PR details in Bitbucket**. Atlassian documents that clicking a link from Jira can return **404** due to missing Bitbucket permissions. That is access control in the target system, not necessarily a broken Jira link.

Do not assume every detail inside the Development dialog displays to everyone: Jira also evaluates linked application permissions for individual items.

### 5.1. Issue Keys Create Links, Not Permissions

Suppose the repository is connected to Jira:

```text
Jira work item: API-142
Bitbucket branch: feature/API-142-validate-token
Git commit: API-142 Add tests for expired tokens
Pull request title: API-142 Validate access token expiration
```

Issue key `API-142` in branch/commit/PR helps Jira ingest development info upon sync. Yet that keyword does not "unlock" a private repository for Jira users, nor does it grant Browse Projects to Bitbucket-only users.

**Smart Commits** can also use commit messages to add comments, log work, or transition Jira status. That feature requires connection, identity mapping, and **matching Jira permissions**; it does not run simply because a pusher has Bitbucket Write.

## 6. Four-Case Access Permission Matrix

Suppose Bitbucket holds private repository `nhom-san-pham/api-service` and Jira Cloud holds project `API` with work item `API-142` **having no extra issue security**. All examples below assume the user signed into the right account and the apps linked cleanly.

| User | Bitbucket Repo Read? | Jira: Browse Project and View Issue? | View Private Code? | View Work Item? |
| --- | --- | --- | --- | --- |
| **Lan – Developer** | Yes | Yes | **Yes** | **Yes** |
| **Minh – Code Auditor** | Yes | No | **Yes** | **No** |
| **Hoa – Product Owner** | No | Yes | **No** | **Yes** |
| **Quan – Unprovisioned** | No | No | **No** | **No** |

### 6.1. Lan: Access to Both

Lan can clone `api-service` and open Jira work item `API-142`. If Lan also holds **View development tools**, she can view linked info in the Development panel. Lan still **cannot** push/merge to `main` merely from read permissions; Write, branch restrictions, and merge checks must be verified separately.

### 6.2. Minh: Can View Code, Cannot View Jira Issue

Minh holds Bitbucket Read so he can inspect Source and clone the private repo. Yet Jira reports the issue does not exist or no permission when Minh opens `API-142`. Diagnostic path: project roles/permission schemes, Browse Projects, and issue security in **Jira**—do not ask to upgrade Bitbucket Read to Admin.

### 6.3. Hoa: Can View Jira, Cannot Open Code

Hoa views `API-142` and, if granted **View development tools**, sees links to PR `#36` or related commits. Clicking through to the Bitbucket private repo returns 404 or a missing-permission screen. Inspect **Bitbucket repository permissions**; Jira access grants no source read rights.

If Hoa only needs progress tracking, she may **not need** repo Read access. The team can share development summaries via Jira without widening code access scope.

### 6.4. Quan: Access to Neither

Quan cannot view either the Jira work item or the private repository. Do not conclude the integration is broken merely because neither link opens. Provisioning must match actual job roles; he may need only Jira Browse or only repo Read.

### 6.5. Additional Conditions Altering Outcomes

The matrix above checks **baseline read access** only. Check these cases separately:

1. **Work item has issue security:** Lan/Hoa with Jira Browse can still be blocked from that specific issue.
2. **Missing View development tools:** Lan/Hoa can still read the Jira issue yet see no Development panel.
3. **Public Bitbucket repo:** Users without explicit Read can still view public content; do not apply private-repo reasoning.
4. **API token lacking scopes:** Account holds rights yet scripts fail to call endpoints; that is a token/scope issue, not Jira permissions.
5. **Private team-managed project:** View provisioning differs from company-managed; check access level/roles.

## 7. How to Check Permissions in Each System

### 7.1. Safe Self-Checks by Team Members

**Checking Bitbucket:**

1. Confirm the exact workspace and repository, e.g., `nhom-san-pham/api-service`.
2. Open the **Source** page; for private repos, if content renders, you have appropriate read rights in that session.
3. When working with Git, run a **read-only** command from a configured clone:

```bash
# Lists remote refs only; does not push or modify server repository:
git ls-remote git@bitbucket.org:nhom-san-pham/api-service.git HEAD
```

4. If blocked, note the exact error message and currently signed-in account. Do not try pushing to `main` to "test permissions".

**Checking Jira:**

1. Sign in to the exact Jira site, e.g., `https://nhom-san-pham.atlassian.net`.
2. Open Jira work item `API-142` directly or search inside project/space `API`.
3. If the issue opens, check the **Development** area if Git activity is needed.
4. If Development is missing, ask a Jira admin about **View development tools** and whether Bitbucket is connected.
5. If the issue fails to open, ask a Jira admin about **Browse Projects/Browse spaces**, project roles, and issue security level.

**Never** use login status in one app to assert permissions in the other. When a link fails to open, verify **target URL** and **identity on the target system**.

### 7.2. Bitbucket Admin Checks Repository and Project Permissions

In Bitbucket Cloud:

1. Open repository → **More actions (…) → Settings**.
2. Open **Repository permissions** to see users and groups holding Read/Write/Admin.
3. If the repository belongs to a Bitbucket project with inherited permissions, open **Projects → project → More actions (…) → Settings → Project permissions**.
4. Confirm the user's group memberships and effective permissions on the exact repository.
5. If only code inspection is needed, grant **Read** via the approval process; never grant Write/Admin just to fix a 404 error.

Bitbucket project permissions apply across repositories in that project; changing project-level permissions can affect multiple repositories. Prefer managed groups and least-privilege scope.

### 7.3. Jira Admin Checks Browse and Issue Security

For **company-managed Jira projects**:

1. Open Jira project/space → **Project settings/Space settings → Permissions**.
2. Locate **Browse Projects/Browse spaces** and inspect which users, groups, or roles hold it.
3. Check whether the user belongs to the right group/role and which permission scheme the project uses.
4. If a single issue fails to open, inspect **Work item security/Issue security levels** and who is authorized at that level.
5. If the Development panel is needed, also inspect **View development tools** on the project/space.

For **team-managed Jira projects**:

1. Open **Space/Project settings → Access**.
2. Inspect **Open / Limited / Private** status, roles, and member list.
3. If the project is private, add the right user to the needed role once authorized.

**Note:** A company-managed Jira project's permission scheme can be **shared across multiple projects**. Never alter a production permission scheme just because one person cannot open an issue, as edits can impact other projects.

### 7.4. Jira Admin Checks Development Integration

When a user **can view the Jira issue** yet sees no development data:

- Confirm **View development tools** is granted in the Jira project.
- Confirm the Jira site is connected to the right Bitbucket workspace/repository.
- Verify branches/commits/PRs reference the exact **issue key**.
- Wait for sync if data was recently pushed, then inspect integration status.
- If the panel shows data yet Bitbucket URLs return 404, re-check **private repo permissions** rather than recreating the connection immediately.

## 8. Diagnosing Errors: Permission vs. Integration?

| Symptom | First Possibility to Check | Appropriate Resolution |
| --- | --- | --- |
| Sees Jira issue and PR link, clicking PR to Bitbucket returns **404** | **Private Bitbucket repo**; missing repository access | Ask Bitbucket admin to confirm Read on target repo. |
| Git clone works yet Jira issue says "not found/no permission" | **Jira Browse** or issue security; wrong Jira site/key | Check project/space roles and security level; confirm exact issue. |
| Opens Jira issue yet lacks **Development panel** | Missing **View development tools** or integration off | Check Jira permission first, then dev connection. |
| Has Development panel yet lacks expected commits/PRs | Issue key unreferenced, repo unsynced, wrong site/workspace connection | Inspect branch/commit/PR names and integration status. |
| Jira Development shows PR count yet cannot open some details | Linked app permissions may restrict data | Verify Bitbucket permissions for that specific repository. |
| Sees only certain Jira issues in the same project | **Work item security level** or role-based restrictions | Check each issue's security level; do not widen Browse indiscriminately. |
| Holds Bitbucket Write yet cannot push to `main` | **Branch restrictions** | Use feature branch + PR; change restrictions only via approved request. |
| Jira issue Done yet reviewer cannot merge PR | Bitbucket Merge access or merge checks unmet | Check branch restrictions, approvals, and builds; do not alter Jira rights. |
| Repo REST API returns **401/403** despite Bitbucket UI working | Incompatible token/credential/scope | Inspect API token scopes and auth method; do not assume missing Jira access. |
| Can access public repo yet cannot view Jira issue | Public repo needs no explicit Read; Jira keeps separate permissions | Check Jira Browse and security level. |
| Same Atlassian email yet sees data in only one app | Different product roles/grants | Audit user/group/permission schemes per app independently. |

**Do not deduce causes from HTTP status alone.** For private resources, applications may return **404** to avoid leaking existence; it could also be a wrong URL, changed slug, or deleted issue. Verify URLs and permissions through authorized admin channels.

## 9. What Does Jira–Bitbucket Linking Mean for Security?

### 9.1. Integration Is Not Automatic Code Sharing

Jira displaying PRs/commits from Bitbucket does not mean the company allows every Jira user to read private code. Apply **least privilege**:

| Role | Typical Bitbucket Permissions Needed | Typical Jira Permissions Needed |
| --- | --- | --- |
| Developer working on code | Write on relevant repos, appropriate branch restrictions | Browse project, view issues; Edit/Transition per duties |
| Code-only reviewer | Read on repos requiring review | Jira Browse only if reading business requirements in issues |
| Product owner tracking work | Possibly **no** repo Read needed | Appropriate project/issue Browse; View development tools if tracking integration progress |
| QA validating requirements | Repo Read only when code/test analysis needed, optional | Browse issues, authorized test/transition permissions |
| External partner | Only approved repo scope or none | Only approved Jira projects/issues; issue security where needed |

This is a **reference model**, not a universal rule. Real permissions must follow organizational security, data, and role policies.

### 9.2. Preventing Information Leaks via Commits and PRs

Even when a Jira issue is restricted by a security level, anyone with Read access on Bitbucket can see **commit messages, branch names, PR titles/descriptions, and code files** in that repo. Therefore:

- Never put secrets, passwords, tokens, customer data, or sensitive Jira issue details inside commit messages/branch names.
- Use only the issue key and appropriate technical summary; evaluate whether ticket titles disclose internal info.
- With public repos, never assume a private Jira issue makes info embedded in source code private as well.
- Never allow Bitbucket Pipelines logs, artifacts, or webhook payloads to expose unshared data.
- Before creating repo clones/forks or granting external Read, evaluate permissions and policies.

**Both protections are independent:** Jira work item security protects task info **inside Jira**; Bitbucket repository permissions protect source code **inside Bitbucket**. Both must be configured properly.

### 9.3. API Tokens and Service Accounts

In automated integrations, Bitbucket tokens require proper Git/REST scopes and operate strictly within their granted permissions. Tokens/API credentials for Jira hold separate Jira scopes and permissions. Never cite a Bitbucket token as proof of Jira work item read access; never share tokens in PRs, issues, or docs. Store secrets in an appropriate secret manager.

## 10. Hands-on Exercise: Cross-Checking Permissions and Development Links

**Context:** A hypothetical team uses private repository `nhom-san-pham/api-service` and Jira issue `API-142`. The repository is integrated with Jira, with branch `feature/API-142-validate-token` and PR `#36`.

### Part A — Complete the Permission Matrix on Paper

For Lan, Minh, Hoa, and Quan per section 6, fill in:

| User | Open Bitbucket Source | Open Jira API-142 | See Jira Development with Separate Permission | Open Private PR Details from Jira |
| --- | --- | --- | --- | --- |
| Lan: Bitbucket Read + Jira Browse | ... | ... | ... | ... |
| Minh: Bitbucket Read only | ... | ... | ... | ... |
| Hoa: Jira Browse only | ... | ... | ... | ... |
| Quan: No permissions | ... | ... | ... | ... |

**Answer guide:**

- Lan reads code and issue; with View development tools she sees the panel; she can open the private PR if authorized on the repo/PR.
- Minh reads code, cannot open the Jira issue; naturally cannot see the panel of an inaccessible issue.
- Hoa opens the issue; with View development tools she sees the panel and link yet **cannot** open the private PR unless Bitbucket grants access.
- Quan cannot view either private/restricted resource.

### Part B — Checking Permissions with Administrator Approval

1. Choose a repository and Jira project/issue **authorized for practice**.
2. With a test account holding repo Read, open **Bitbucket Source** and record the result without pushing.
3. With a test account holding Jira Browse, open the Jira issue and record the result.
4. If granted View development tools, open the panel, observe branch/PR links, try opening the Bitbucket link, and note whether private repo access blocks it.
5. If an admin simulates missing Browse or missing Read, record sanitized errors and identify **which permission-owning system needs updating**.
6. Revert all temporary permissions per procedure; never alter production settings.

### Part C — Verification Record

```text
Jira site / project / work item: [site] / [project] / [key]
Bitbucket workspace / repository: [workspace] / [repo]
Test account: [authorized recorded identity]
Bitbucket Source: readable / unreadable
Jira work item: viewable / unviewable
Jira Development panel: present / absent
Link from Jira to PR/commit: opens / 404 / 403 / other
Confirmed Bitbucket permissions: [Read/Write/None, group/project source]
Confirmed Jira permissions: [Browse, issue security, View development tools]
Diagnosis: [which system lacks permission / integration error / unclear]
Recommendation: [least-privilege access or specific check]
```

The record must contain no access tokens, passwords, private keys, sensitive source code, or unnecessary personal data.

## 11. Self-Check Questions

1. Does holding Bitbucket Read on `api-service` automatically open Jira issue `API-142`? Why?
2. Does permission to view a Jira work item automatically open linked commits/PRs in a private repository?
3. How does the **View development tools** permission differ from **Browse Projects**?
4. In company-managed Jira, why might someone with Browse Projects still not see an issue carrying a restricted security level?
5. Distinguish company-managed and team-managed projects when checking view permissions.
6. Why might clicking from the Development panel to Bitbucket return 404 even though Jira displays the PR?
7. If a reviewer only needs to read code and discuss PRs, why should Admin not be granted?
8. If a developer cannot push to `main` yet can read code, does this error belong to Jira or Bitbucket? What should be checked?
9. Why is an issue key in a commit message not an authorization mechanism?
10. If a sensitive Jira issue is referenced in a public repo via branch names/commit messages, what must be watched?

## 12. Completion Checklist

- [ ] I can distinguish Bitbucket repository permissions from Jira project/space and work item permissions.
- [ ] I know Bitbucket Read/Write/Admin levels do not grant Jira permissions.
- [ ] I know Jira Browse Projects/Browse spaces, project roles, and issue security govern work item visibility.
- [ ] I understand team-managed projects use an Open/Limited/Private model distinct from company-managed.
- [ ] I know **View development tools** is an additional permission required to display the Development panel.
- [ ] I understand seeing linked PRs/commits in Jira does not grant read access to private Bitbucket repos.
- [ ] I can apply the four-case matrix to diagnose a user's permission gaps.
- [ ] I know how to inspect Repository permissions, Bitbucket Project permissions, and Jira Project permissions in the right system.
- [ ] I can separate permission errors, token/scope issues, branch restrictions, and integration bugs.
- [ ] I recommend least-privilege access, preserving private repositories and proper issue security.
- [ ] I never place sensitive data into Git, PRs, Jira issues, or support records.

Combining Jira and Bitbucket brings work traceability across branches, commits, PRs, and Pipelines, yet **integration does not trade access rights between the two systems**. Checking **Bitbucket code read rights**, **Jira work item view rights**, **View development tools**, and **per-issue security** independently keeps team collaboration effective without over-provisioning access.

## Official Reference Documentation

- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [View development information for a work item — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/)
- [Why can I not see the Bitbucket repository while I can see commit and pull request information in Jira? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/why-can-i-not-see-the-bitbucket-repository-while-i-can-see-commit-and-pull-request-information-in-jira/)
- [Space access and configuration permissions — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/permissions-for-company-managed-projects/)
- [What are work item security schemes? — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/what-are-work-item-security-schemes/)
- [Team-managed space permissions — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/next-gen-permissions/)
- [Reference work items in your development spaces — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/)
- [Users with Jira access can't view any projects or work items — Atlassian Support](https://support.atlassian.com/jira/kb/new-users-in-the-developers-group-do-not-have-access-to-any-projects-in-jira/)
