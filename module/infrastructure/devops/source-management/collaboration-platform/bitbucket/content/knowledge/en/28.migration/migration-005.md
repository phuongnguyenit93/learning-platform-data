# Comparing Migration Support Scope for Pull Requests, Comments, and Collaboration History

An organization wants to move Bitbucket repositories to a new Data Center instance or to Bitbucket Cloud. Source code and Git commit history are usually the easiest parts to verify, yet development teams also rely on pull requests (PRs), review comments, inline/file comments, tasks, reviewers, attachments, and collaboration trails to understand why a change was approved. Checking only repository and commit counts after migration risks missing history that the tool did not transfer.

**Migration support scope** is the list of data a migration method can export/import or recreate at the target. Each data type can follow its own rules: one tool preserves PR metadata while dropping the activity feed; another preserves file comments and attachments while dropping commit comments or build statuses. Therefore, the right question is not simply "are PRs migrated?", but rather "which components of PRs and collaboration history are preserved, re-rendered, and linked to the right users?".

This lesson belongs to the **Migration** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches how to organize development collaboration on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security. This lesson focuses on comparing two Atlassian methods: **Data Center Migration** between Bitbucket Server/Data Center instances and **Bitbucket Cloud Migration Assistant (BCMA)** when moving Server/Data Center to Cloud. Illustrative workspaces, projects, repositories, and figures are fictional.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish Git history, PR metadata, PR comments, file comments, commit comments, tasks, attachments, and activity feeds.
2. Choose the right migration method by destination: Data Center or Cloud.
3. Reconcile what is migrated and not migrated by Data Center Migration.
4. Reconcile what is migrated and not migrated by Bitbucket Cloud Migration Assistant.
5. Understand the difference between comments inside a PR and comments attached to a commit.
6. Recognize flattening of nested comments/tasks when moving to Cloud and the possibility of comments appearing in outdated comments.
7. Understand prerequisites around user directories, usernames, inactive users, groups, and permissions.
8. Use preview endpoints or pre-migration reports to inspect scope before running.
9. Inventory collaboration history and build a test matrix for migration rehearsal.
10. Propose ways to archive or manually transfer data outside tool scope.
11. Reconcile PR counts, statuses, authors, reviewers, comments, and attachments post-migration.
12. Record limits, evidence, and Go/No-Go decisions for cutover.

## 2. First, Distinguish the Types of History

"Collaboration history" is not a single object. A repository can retain complete Git commit history while losing PR discussions; PRs may be recreated without attachments or old activity feeds.

| Data Type | Example | Why Check Separately? |
| --- | --- | --- |
| **Git repository history** | Branches, tags, commits, author/committer, and commit messages. | This is source code history inside the Git object database. |
| **PR metadata** | PR ID/title/description/status, source/target branch, author, and reviewers. | Shows what change was proposed and review outcome. |
| **PR conversation comments** | General comments in the PR Discussion section. | Records team discussions and decisions. |
| **PR file/inline comments** | Comments attached to files, code lines, or diffs. | Preserves specific review context of changes. |
| **PR tasks** | Action items to fix or track inside a PR. | Part of the review workflow, carrying state and assignees. |
| **Commit comments** | Comments attached to commits in the repository. | Distinct from PR comments; may fall outside PR migration scope. |
| **Commit file comments** | Comments attached to files/lines inside a commit. | Must not be confused with PR file comments. |
| **PR attachments** | Images, videos, logs, or files attached to a PR/comment. | Comment text may survive while attached files are not transferred. |
| **PR activity feed** | Approve, update, reopen, reviewer change events, and other actions. | An event stream; not equivalent to the comments list. |
| **Build/review signals** | Build status, likes/reactions, watchers, approvals, merge checks. | Some tools do not transfer these states or configurations. |
| **Identities and permissions** | Users, groups, repo/project rights, and reviewer roles. | History may survive while target users or permissions mismatch. |

### 2.1. One PR Contains Multiple Data Layers

For example, PR `PAY-184: Validate payment callback` has:

- Title, description, source branch, and target branch.
- Status `MERGED`.
- Author Alice and reviewers Bob/Chen.
- Diff across 3 files.
- 7 conversation comments, 4 inline comments, and 2 tasks.
- One image attached inside a comment.
- Approve, update, and merge activities.
- Build status from Jenkins.

Saying "PRs migrated" does not mean all of the above were preserved. Each data type must be checked against the migration method and tool version.

### 2.2. Git Commit History Is Not PR History

Git stores commits, branches, tags, and commit parent/child relationships. PRs, review comments, tasks, reviewers, attachments, and activity feeds are collaboration management data stored by Bitbucket in its application/database. Successfully migrating a Git repository does not automatically prove PR metadata or review history transferred.

A commit may exist at the destination while the PR that originally contained it is gone. Conversely, PR metadata may be recreated while certain attachments or activity events are dropped. Always create two separate check suites: **Git integrity** and **collaboration history**.

## 3. Two Migration Methods Compared

### 3.1. Data Center Migration

Data Center Migration is used to:

- Consolidate multiple Bitbucket instances.
- Move from Bitbucket Server to Bitbucket Data Center.
- Selectively export/import projects and repositories between Bitbucket Data Center instances.

This tool transfers Git data along with pull requests, comments, and attachment history. The feature requires the customer destination to be a **Bitbucket Data Center instance**. Data Center 10.4 documentation describes controlling export/import via REST calls and provides a preview endpoint to inspect scope before execution.

### 3.2. Bitbucket Cloud Migration Assistant (BCMA)

BCMA is developed by Atlassian to move repositories and PRs from Bitbucket Server/Data Center to Bitbucket Cloud. The tool supports selecting projects/repositories, selecting users, and tracking migration plans. Current documentation requires Bitbucket Server/Data Center version **7.0 or higher** to install and use BCMA.

BCMA can transfer Git repository history and partial PR collaboration data. It does not transfer full PR activity, attachments, repository settings, or Marketplace app data. The Cloud destination must be an eligible workspace; certain options for groups, permissions, branch permissions, and branching models exist only in workspaces managed via Atlassian Administration.

### 3.3. Do Not Confuse the Two Methods

| Question | Data Center Migration | Bitbucket Cloud Migration Assistant |
| --- | --- | --- |
| Destination | Bitbucket Data Center. | Bitbucket Cloud workspace. |
| Use cases | Consolidation, Server → Data Center, Data Center → Data Center. | Server/Data Center → Cloud. |
| Git history | Yes. | Yes; includes branches, tags, and commits. |
| PR metadata/comments | Includes PR metadata, PR user info, PR comments, and PR file comments. | Includes PR title/description/status/diff/comments/tasks/authors/reviewers. |
| PR attachments | Yes, with certain limitations on cross-repository links. | Not transferred by BCMA. |
| PR activity feed | Not in supported entities list. | Not transferred. |
| Commit comments | Not transferred. | Not listed as migrated data; do not assume preserved. |
| Third-party app data | Not auto-transferred; plugins may implement migration APIs. | Outside BCMA scope; requires vendor/app-specific migration. |
| Identity | Users not migrated; permissions match by username. | Can select users to migrate; groups/permissions depend on workspace type. |

Neither method equates to "all collaboration history is preserved verbatim." Rely on the detailed tables in the sections below and the report from your exact migration plan.

## 4. PR and Comment Scope of Data Center Migration

Bitbucket Data Center 10.4 documentation explicitly lists exported/imported PR entities:

| Entity | Export | Import | Notes |
| --- | --- | --- | --- |
| Pull request metadata | Yes | Yes | PR metadata. |
| PR user info | Yes | Yes | User info associated with PRs. |
| PR comments | Yes | Yes | Comments attached to pull requests. |
| PR attachments | Yes | Yes | Pull request attachments. |
| PR file comments | Yes | Yes | Comments attached to files/diffs in PRs. |
| Git repository | Yes | Yes | Repository Git data. |

This is the exact scope stated in the entity table of Data Center Migration documentation. Do not extend this conclusion to commit comments, tasks, or every historical event type.

### 4.1. Collaboration Data Not Migrated

Data Center 10.4 documentation lists the following under **Data/settings not migrated**:

- Git LFS objects.
- Access keys and HTTP access tokens.
- Webhooks.
- Default reviewers and default tasks.
- Merge strategies, merge checks, and hooks.
- Branching model and branch permissions.
- Commit comments and commit file comments.
- Tasks.
- Likes/reactions.
- Linked Jira issues.
- Build status.
- Watchers.

Certain other configurations appear in the supported entity table, such as project description/permissions, repository default branch, fork metadata, repository user/group/public permissions, and Git hooks on disk. Nevertheless, rely strictly on the rows marked supported in documentation for your running version; do not infer that all repository settings are exported/imported.

### 4.2. Attachment Limitation in Comments

Data Center Migration can transfer PR attachments and PR file comments. However, if a comment inside a PR references an attachment uploaded in **another repository**, that attachment may fail to import. The remaining comment text is unaffected; only the attachment may be missing.

Example:

1. A user uploads an image into a PR comment in repository `payments-api`.
2. That user copies the image URL into a PR comment in repository `checkout-web`.
3. When migrating both repositories, the comment in `checkout-web` may remain while the attachment referenced from the other repository is not imported.

Therefore, beyond counting attachments, check comments containing links to files from other repositories.

### 4.3. Identity and Permissions in Data Center Migration

Data Center Migration **does not migrate user accounts**. Project/repository permissions can be transferred and matched by **username**. Atlassian recommends connecting source and destination to the same user directory prior to migration.

If the destination lacks the corresponding user, permissions may not transfer and the import job logs a warning. If two different user directories share identical usernames, permissions may be assigned to the wrong person. This is a severe security risk; reconcile usernames against actual identities, not merely username strings.

### 4.4. Plugins and Application Data

Third-party plugins and their data are not automatically transferred by Data Center Migration. Plugins can implement migration via APIs provided by Atlassian. If an app stores review state, policy results, or custom PR metadata, ask the vendor or app owner about a dedicated export/import process.

### 4.5. Preview Before Export

Data Center Migration provides a **preview REST endpoint** to inspect export scope prior to running. Preview accounts for fork hierarchies, and fork hierarchies are always migrated in full. Use preview to verify selected repositories/projects, disk space, and fork branches that may be pulled into scope.

Import usually takes longer than export because of indexing and validation. Duration depends on dataset, system load, PR count, and repository count; do not take general benchmarks as commitments for a live instance.

## 5. PR and Comment Scope of Bitbucket Cloud Migration Assistant

### 5.1. Migrated PR Data

Current BCMA documentation lists:

| PR Data | Migrated? | Notes |
| --- | --- | --- |
| Title | Yes | PR title. |
| Description | Yes | PR description body. |
| Status | Yes | Open, merged, or declined. |
| Code diff | Yes | PR diff details. |
| Comments | Yes | Comments within PR migration scope. |
| Tasks | Yes | Tasks attached to PRs. |
| Authors | Yes | User who created the PR. |
| Reviewers | Yes | Users assigned to the PR. |

BCMA also transfers Git repository information, including branches, tags, and commits. User migration allows selecting all users or selecting based on chosen repositories and user access/PR involvement.

### 5.2. Nested Comments and Tasks Are Flattened

BCMA transfers comments and tasks, but Cloud rendering may differ:

- Nested comments and tasks previously displayed in threads may be **flattened**.
- Content may appear in the main PR body and right sidebar.
- Some comments not immediately visible after migration may reside in the PR's **outdated comments** section.

This means "comments migrated" does not necessarily mean "thread structure, placement, and rendering stay identical." If teams rely on reply chains to follow review decisions, inspect sample PRs containing nested comments and document how Cloud displays them.

### 5.3. PR Data Not Migrated by BCMA

BCMA does not migrate:

- **Pull request attachments**, such as attached images or videos.
- **Pull request activity feed**.

Consequently, comment text may survive while attached files and the activity event stream are not preserved. If attachments serve as review or compliance evidence, save them separately before cutover.

### 5.4. Repository and Settings Limitations

BCMA does not preserve certain relationships or repository data:

- Forked repositories can migrate, but lose their link/association with the parent fork and are treated as normal repositories.
- Git LFS content is not automatically moved by BCMA; it can be migrated manually afterward and requires installing/configuring Git LFS on Cloud.
- URL configurations inside `.gitmodules` do not auto-update; owners/partners must fix repository links post-migration.
- Repo settings such as default reviewers, webhook management, merge checks, and build statuses are not migrated by BCMA per the current scope table.
- Marketplace app data is outside BCMA scope; verify app vendors and separate export/import methods.

For open PRs from forks, Atlassian recommends considering merging these PRs before migration to avoid data loss because fork associations are not preserved.

### 5.5. Groups, Permissions, and Branch Permissions

Some BCMA user/group management features are only available with **Atlassian-administered workspaces** belonging to an organization in Atlassian Administration:

- Option to migrate groups.
- Option to migrate permissions for users/groups.
- Option to migrate branch permissions and branching models.
- Option to migrate all users or the subset associated with selected repositories/PRs.

Key caveats:

1. If not migrating groups, groups absent on Cloud may be excluded from permission mapping.
2. If a colliding group name already exists on Cloud, users may be merged into that group; this can grant unintended access.
3. Inactive users may transfer to Cloud, but do not retain permissions or branching model associations.
4. If using a workspace not managed via Atlassian Administration, do not assume group/permission/branch permission options will be available.
5. Some overview docs still list branch permissions among non-migrated repo settings; the current BCMA guide separately describes options to migrate branch permissions/branching models for Atlassian-administered workspaces. Therefore, the **plan's pre-migration report and specific workspace configuration** must be the final source of confirmation.

## 6. Detailed Comparison Table

| Data | Data Center Migration: Server/DC → DC | BCMA: Server/DC → Cloud |
| --- | --- | --- |
| Git commits, branches, tags | Yes | Yes |
| PR metadata | Yes | Yes |
| PR title/description/status | Part of PR metadata | Yes, explicitly listed |
| PR code diff | Part of PR data | Yes |
| PR authors/reviewers | PR user info supported; users mapped by username | Yes; select user migration |
| PR conversation comments | Yes | Yes |
| PR file/inline comments | Yes | Comments supported, though docs do not separate file comments explicitly; check plan and sample PRs |
| PR tasks | Not listed in supported entities; tasks appear under not migrated | Yes; nested tasks may flatten |
| PR attachments | Yes | No |
| PR attachment cross-repo links | Attachment may be missing; comment text remains | Attachments not migrated |
| PR activity feed | Not listed as supported entity | No |
| Commit comments | No | Not listed as migrated |
| Commit file comments | No | Not listed as migrated |
| Standalone/default tasks | Default tasks and Tasks not migrated | BCMA includes PR tasks; does not mean default tasks or non-PR tasks move |
| Likes/reactions | No | Not listed as migrated |
| Linked Jira issues | No | Not listed in migrated PR data; verify link behavior separately |
| Build status | No | No |
| Webhooks | No | No |
| Merge checks | No | No |
| Default reviewers | No | No |
| Branch permissions/model | No per Data Center Migration table | Optional for Atlassian-administered workspaces; verify report |
| User accounts | Not migrated; permissions match by username | Can select users to migrate |
| Groups/permissions | Project/repo permissions supported per entity list; users not migrated | Optional for Atlassian-administered workspaces |
| Third-party app data | Not auto-migrated; plugins can use dedicated API | Outside BCMA; requires vendor-specific path |
| Git LFS objects | No; must migrate separately | Not automatic; migrate manually afterward |
| Fork association | Fork hierarchy previewed and migrated in full | Repository may migrate, but loses fork association |

**How to read this table:** "Not listed" means scope documentation does not confirm that data transfers. Do not infer "guaranteed total loss"; inspect reports, APIs, and actual data in staging. Conversely, never promise data retention when the tool does not declare support.

## 7. Choose Method by Destination and History Requirements

### 7.1. If Moving Server/Data Center to Another Data Center Instance

Prioritize evaluating Data Center Migration when PR file comments and attachments must be retained, or when moving projects/repositories between self-managed instances. Before choosing, confirm:

- Both instances meet the tool's version/license requirements.
- Compatible user directories can be connected at source and destination.
- Sufficient disk space exists for Git data, attachment archives, indexing, and database.
- Project/repository name conflicts are resolved.
- Third-party app data has a separate plan.
- Git LFS objects and entities outside the supported table have separate plans.

### 7.2. If Moving Server/Data Center to Cloud

Prioritize evaluating BCMA. Before choosing, confirm:

- Source runs Bitbucket Server/Data Center 7.0 or higher.
- An eligible Cloud workspace exists; if group/permission/branch permission migration is needed, the workspace must belong to an Atlassian Administration organization.
- User emails and identity mappings are prepared.
- PR attachments/activity feeds can be archived outside BCMA.
- Git LFS objects and submodule URLs have post-migration plans.
- Repo settings, webhooks, merge checks, build statuses, and Marketplace app data are reconfigured or migrated separately.

### 7.3. If the Goal Is Preserving Full Audit History

Do not select a tool solely based on a "migrate pull requests" claim. Decompose compliance requirements into individual entities:

1. PR metadata and status.
2. Comment body, author, timestamp, thread, and file/line position.
3. PR tasks and task status.
4. Attachments and reference URLs.
5. Approvals, reviewer assignments, and activity feeds.
6. Commit comments and commit file comments.
7. Build statuses, merge checks, reactions, watchers, and linked Jira issues.
8. User identity, group membership, and permissions at migration time.

If a mandatory entity is unsupported by the tool, have an archival/alternate migration plan before deciding on cutover.

## 8. Data Center Migration Workflow

### 8.1. Prepare Source and Destination

1. Identify projects/repositories to move and operator permissions.
2. Confirm Data Center licenses and version compatibility.
3. Connect source and destination to the same user directory if possible.
4. Compare usernames between both instances; resolve matching usernames belonging to different people.
5. Check project/repository name conflicts on the destination.
6. Measure Git data, attachments, database, and disk space.
7. Inventory app data, Git LFS, webhooks, merge checks, hooks, tasks, and commit comments requiring separate handling.

### 8.2. Preview and Export

Data Center Migration provides a REST API to control export/import. Use the preview endpoint first to check scope; preview accounts for fork hierarchies, and forks within the hierarchy are migrated in full.

Sequence:

1. Select in-scope projects/repositories.
2. Call preview and save the response.
3. Reconcile repository list, fork hierarchy, and data size.
4. Run export per the version-specific API/guide.
5. Save the export archive, logs, warnings, and metadata.
6. Verify the archive was generated cleanly before moving to the destination.

### 8.3. Import and Post-Verification

1. Run import on the destination per the corresponding API/guide.
2. Monitor indexing, validation, and import warnings.
3. Check project/repository names; colliding project names may be renamed on import.
4. Verify permissions matched the right usernames.
5. Verify PR metadata, PR user info, comments, file comments, and attachments.
6. Check comments with attachments referenced from other repositories.
7. Confirm out-of-scope data was archived/extracted separately.

Import generally takes longer than export due to indexing and validation. Duration depends on dataset, system load, PR count, and repository count; do not use general benchmarks as commitments for a live instance.

### 8.4. Control User Mapping

Data Center Migration does not create users on the destination. Project/repository permissions match by username. Therefore:

- Compare source/destination directories before importing.
- Do not let a former employee's username collide with another person's username at the destination.
- Inspect warnings about non-existent users.
- Test a representative group of users: author, reviewer, project admin, repository admin, and inactive/deleted users.
- Verify permissions post-import using real accounts.

## 9. Bitbucket Cloud Migration Assistant Workflow

### 9.1. Prerequisites Before Starting

1. Create/select an appropriate Bitbucket Cloud workspace.
2. Verify the Cloud plan required for migration; BCMA docs instruct using Standard or Premium.
3. Confirm source Server/Data Center version 7.0 or higher.
4. Install the latest supported BCMA version from Atlassian Marketplace.
5. Check network/firewall so source can reach required Atlassian services.
6. Define users, groups, repositories, and projects in scope.

### 9.2. Create Migration Plan

High-level workflow:

1. Open BCMA and choose to create a migration plan.
2. Connect the destination Cloud workspace.
3. Enter the source Bitbucket base URL.
4. Select users to migrate.
5. Select projects/repositories to move.
6. Inspect the pre-migration report in Review and Migrate.
7. Read all errors and warnings; fix data or log exceptions.
8. Confirm group/permission/branch permission choices if workspace is eligible.
9. Run migration and monitor progress.
10. Verify results in Cloud and execute post-migration tasks.

BCMA adds data to the Cloud workspace without overwriting existing data. Therefore, before running, verify project/repository names and existing target data to avoid collisions or unwanted merges.

### 9.3. One Migration at a Time

Atlassian recommends running only **one migration at a time**. There is a known issue where running multiple migrations concurrently can cause migration failure. If splitting into waves, run each plan sequentially, save the report, and verify wave completion before starting the next wave.

### 9.4. Check Comments After Migration

Once BCMA finishes:

- Open sample PRs with regular comments and nested replies.
- Check whether comments/tasks were flattened.
- Check the main body and right sidebar.
- Check outdated comments if a comment appears missing.
- Verify authors/reviewers mapped to the right Cloud users.
- Verify PR attachments and activity feeds were archived separately since BCMA does not transfer them.

Do not use the count of succeeded PRs as sole proof that review conversations were preserved.

## 10. Inventory Collaboration History Before Migration

### 10.1. Minimum Inventory Matrix

| Field | Purpose |
| --- | --- |
| Project/repository key | Define migration scope. |
| Repository size and Git object size | Estimate export/import and check limits. |
| Branch/tag/commit count | Reconcile Git history. |
| Open/merged/declined PR count | Reconcile PR statuses. |
| PR author/reviewer list | Reconcile identity mapping. |
| Conversation comment count | Measure PR discussion volume. |
| Inline/file comment count | Verify line-level review context. |
| Task count/open task count | Verify review tasks. |
| Attachment count/size | Prepare out-of-scope archive if needed. |
| PR activity events | Identify event history to save separately. |
| Commit comments/file comments | Separate from PR comments so nothing is missed. |
| Build statuses/reactions/watchers | Identify signals not transferred. |
| Webhooks/merge checks/default reviewers | Prepare target reconfiguration. |
| User/group/permission mapping | Ensure accurate identities and permissions. |
| App-specific data | Assign to app owner/vendor. |

### 10.2. Select Sample PRs by Risk

Do not grab only the most recent PRs. Pick representative PRs:

- Open, merged, and declined PRs.
- PRs with many comments, nested replies, and outdated comments.
- PRs with inline/file comments across multiple files.
- PRs with open, completed, and unresolved tasks.
- PRs with attachments in comments and attachments referenced from other repositories.
- PRs with multiple reviewers, inactive authors, or users who left the organization.
- PRs from forks and PRs linked to Jira.
- Old PRs with complex diffs or deleted branches.

For each sample PR, save source URL/ID, status, author, reviewers, comment count, file comment count, tasks, and attachments to compare post-migration.

### 10.3. Classify Data by Handling Method

| Category | Example | Action |
| --- | --- | --- |
| Native migration | Tool-supported PR metadata/comments. | Verify in report and target sample. |
| Native with display transformation | BCMA nested comments/tasks. | Check flattening, outdated comments, and display location. |
| Native with conditions | BCMA groups/permissions/branch permissions. | Verify workspace administration and plan options. |
| Manual migration | Git LFS objects, PR attachments on Cloud. | Use separate manual procedure, verify checksums/links. |
| Reconfiguration | Webhooks, merge checks, build statuses, default reviewers. | Rebuild from inventory and retest. |
| Archive-only/unsupported | PR activity feed, commit comments, or reactions depending on method. | Save searchable export/report; do not promise exact UI restoration. |
| Vendor-specific | Marketplace app data. | Work with app vendor/owner. |

## 11. Verify Data After Migration

### 11.1. Reconcile Git History

For each sample repository:

1. Confirm repository exists at target under the right project.
2. Reconcile default branch.
3. Compare branch and tag lists.
4. Compare commit counts or verify representative commit SHAs.
5. Check fork relationships if supported by target method.
6. Verify Git LFS objects and submodule URLs separately.

Passing Git history does not mean PR history passed. Record Git and collaboration outcomes in two separate sections of the report.

### 11.2. Reconcile PR Metadata

For each sample PR:

- Locate PR by source ID/title or migration mapping if available.
- Compare title, description, and source/target branches.
- Compare open/merged/declined status.
- Compare code diff and commit range.
- Check whether authors/reviewers mapped to the right people.
- Check Jira links or build statuses if workflows depend on them.

If PR status or author/reviewer differs from expected, document source identity, destination identity, and warnings from the migration plan/import job.

### 11.3. Reconcile Comments and Tasks

Do not just count total comments. Check:

| Check | Data Center Migration | BCMA |
| --- | --- | --- |
| PR conversation comment | Check comment body, author, and PR association. | Check body, author, and placement after potential thread flattening. |
| PR file/inline comment | Listed as supported; check file path/diff context. | Not explicitly separated in docs; verify on sample PRs and report. |
| Nested replies | Check thread structure at destination. | Confirm flattening and outdated comments. |
| PR tasks | Not listed as supported. | Migrated; check task state and display. |
| Commit comments | Not migrated. | Not listed as supported. |
| Attachments | Supported, except cross-repository links may be missing. | Not migrated. |

A comment may keep its text while losing an attachment or inline position. A task may transfer while losing its original thread display. Record every discrepancy instead of marking a generic "comments pass."

### 11.4. Reconcile Identities and Permissions

- Check PR authors/reviewers on several old and new PRs.
- Check inactive/deleted users.
- Check colliding usernames across directories.
- Test project/repository permissions with test accounts.
- On Cloud, verify users with invalid emails became inactive.
- For Cloud groups, check group name collisions and merged members.
- For branch permissions, verify migration options and actual outcomes.

Do not check only the PR page displaying usernames. Sign in with corresponding users and confirm repository/branch rights.

### 11.5. Reconcile Attachments and Activity

With Data Center Migration:

- Open attachments inside PRs/comments.
- Check attachment links pointing to other repositories.
- Check PR file comments and image/video content.

With BCMA:

- Do not expect PR attachments to appear via the migration assistant.
- Verify the saved manual archive.
- Do not expect old PR activity feeds to be recreated.
- Verify whether critical events were captured in an audit archive or separate compliance report.

## 12. Handle Data Outside Migration Scope

### 12.1. Build a Searchable Archive

If data is not migrated but must be kept for audit or lookup:

1. Identify data and retention period per policy.
2. Use supported APIs/exports/reports or request vendor exports.
3. Save content, author, timestamp, repository key, PR ID/URL, and commit SHA where available.
4. For attachments, save original files, checksums, filenames, and comment associations.
5. Store in an access-controlled and backed-up repository/vault.
6. Record source ID → destination ID mapping if objects have counterparts.
7. Test search/lookup capability from the archive prior to cutover.

An archive is not equivalent to native data inside the Bitbucket UI. Label clearly what is a native object versus an audit archive copy.

### 12.2. PR Attachments

If moving to Cloud, BCMA does not transfer PR attachments. Before cutover:

- Inventory attachments by repository/PR/comment.
- Export original files via supported means.
- Record author, timestamp, filename, and source URL.
- Save checksums to verify files are unaltered.
- Include archive links in migration documentation or approved storage systems.

Do not bulk re-upload attachments onto new PRs without checking permissions, retention, and links to original comments.

### 12.3. Git LFS and Submodules

Git LFS objects are not automatically moved by either tool in the scope table:

- Data Center Migration requires migrating LFS objects separately.
- BCMA requires manual migration afterward and installing/configuring Git LFS on Cloud.

Submodules can still appear in Git history, but URLs in the submodule config file do not automatically update for the destination. Post-migration, inspect each URL and read permissions on secondary repositories.

### 12.4. Reconfigure Target Workflows

Inventory and reconfigure items such as:

- Webhooks and shared secrets.
- Merge checks and merge strategies.
- Default reviewers and default tasks.
- Branching models and branch permissions if not migrated.
- Build status integration.
- Access keys, HTTP tokens, and CI credentials.
- Repository hooks and app settings.
- Marketplace app data or custom app state.

Run positive/negative tests after reconfiguration. For example, a PR with sufficient approvals/builds must be allowed to merge; a PR lacking approvals or with failed builds must be blocked per policy.

## 13. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Checking only commit counts. | Misses PR comments, attachments, and activity feeds. | Inventory Git and collaboration history separately. |
| Assuming all comments are alike. | Confuses PR comments with commit comments/file comments. | Classify by object type and comment location. |
| Assuming Data Center Migration moves all PR-related data. | Loses tasks, commit comments, reactions, build statuses, or webhooks. | Read supported and not-migrated entity lists. |
| Assuming BCMA preserves threaded comments verbatim. | Nested comments/tasks may flatten. | Test PRs with nested replies and outdated comments. |
| Assuming BCMA preserves attachments/activity feeds. | Loses attached files and activity event streams. | Archive separately before cutover. |
| Skipping user directory verification. | Permissions fail to transfer or map to wrong person sharing username. | Sync directories and verify identities. |
| Ignoring inactive users. | Inactive users on Cloud have no permissions/branch models. | Review user lists and decide handling. |
| Ignoring Cloud workspace type. | Group/permission/branch permission options unavailable. | Use an Atlassian-administered workspace if those options are needed. |
| Running multiple BCMA plans simultaneously. | Migration may fail due to known issue. | Run one migration at a time. |
| Assuming app data auto-migrates. | Loses custom fields, review states, or report history. | Plan separately with app vendors. |
| Skipping fork relationship checks. | PRs from forks may lose associations. | Handle open PRs from forks before migration. |
| Not saving pre-migration reports/import warnings. | No evidence of scope and exceptions. | Save reports, archives, and logs in change records. |

## 14. Comprehensive Hands-On Exercise

### 14.1. Fictional Context

The Platform team has a source Bitbucket Data Center with two projects:

- Project `PAY`: repositories `payments-api` and `checkout-web`.
- Project `PLATFORM`: repository `shared-pipelines`.

The team is evaluating two options: moving to a new Data Center instance or moving to Bitbucket Cloud. Repository `payments-api` contains open/merged PRs, inline comments, nested replies, tasks, attachments, build statuses, and Jira links.

### 14.2. Sample PR Inventory

| PR | Status | Conversation Comments | File Comments | Tasks | Attachments | Reviewers |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| PAY-184 | Merged | 7 | 4 | 2 | 1 | Bob, Chen |
| PAY-201 | Open | 12 | 8 | 3 | 2 | Alice, Minh |
| PAY-219 | Declined | 3 | 1 | 0 | 0 | Chen |
| WEB-052 | Merged | 5 | 6 | 1 | 1 | Bob |

Numbers above are for practice only. In real exercises, pull counts from the source instance and pre-migration report/export.

### 14.3. Choose Method

1. If target is Data Center, choose Data Center Migration and inspect PR metadata/comments/file comments/attachments.
2. If target is Cloud, choose BCMA and inspect PR title/status/diff/comments/tasks/authors/reviewers.
3. Note that PR attachments/activity feeds are not transferred by BCMA.
4. Note that commit comments/tasks/build statuses/webhooks/merge checks fall outside Data Center Migration scope.
5. Select archive/manual migration for remaining mandatory data.

### 14.4. Staging Verification

Run a migration rehearsal with representative PRs:

1. `PAY-184` to verify merged PRs, attachments, and comments.
2. `PAY-201` to verify open PRs, nested replies, tasks, and reviewer mapping.
3. `PAY-219` to verify declined status.
4. `WEB-052` to verify inline comments and cross-repository attachment links.
5. One PR with an inactive author/reviewer or special username mapping.

After migration, compare:

- PR status, title, description, and diff.
- Author/reviewer identities.
- Comment bodies, authors, and thread display.
- File comment positions and outdated comments.
- Task counts/states.
- Attachment open/download and checksums.
- Activity feeds, build statuses, and linked Jira issues.

### 14.5. Test Matrix

| ID | Test | Data Center Migration | BCMA |
| --- | --- | --- | --- |
| M01 | Git branches/tags/commits. | Pass if source/target Git data matches. | Pass if Git data matches. |
| M02 | PR title/description/status. | Check PR metadata. | Check listed fields. |
| M03 | PR conversation comments. | Check body/author/PR link. | Check body/author and flattening. |
| M04 | PR file comments. | Check file comments. | Verify sample since docs do not explicitly separate this type. |
| M05 | Nested comments/tasks. | Check imported structure. | Confirm flattening/outdated comments. |
| M06 | PR tasks. | Do not expect native migration. | Check task count/state. |
| M07 | PR attachments. | Check files and cross-repository links. | Do not expect BCMA transfer. |
| M08 | PR activity feed. | Not in entity support list. | Not migrated. |
| M09 | Commit comments/file comments. | Not migrated. | Not listed as supported. |
| M10 | User/reviewer mapping. | Check shared directory and usernames. | Check user selection and inactive users. |
| M11 | Permissions/groups. | Check permission matching by username. | Check Atlassian-administered workspace and group mapping. |
| M12 | Webhooks/merge checks/build status. | Reconfigure. | Reconfigure. |
| M13 | Git LFS. | Migrate separately. | Migrate manually. |
| M14 | Fork association. | Preview fork hierarchy. | Check lost association and handle PRs from forks. |

### 14.6. Passing Criteria

Learners meet expectations when they can:

- Explain why PR metadata is not synonymous with full PR activity.
- Choose the right migration path by destination.
- Accurately distinguish PR comments/file comments/commit comments/tasks/attachments.
- Read a pre-migration report or preview.
- Identify data needing archival or reconfiguration.
- Reconcile identities and permissions after migration.
- Record exceptions and base Go/No-Go conclusions on evidence.

## 15. Pre-Cutover Checklist

**Scope and Data Sources**

- [ ] Confirmed whether migration destination is Data Center or Cloud.
- [ ] Selected the right tool: Data Center Migration or BCMA.
- [ ] Inventoried Git repositories, branches, tags, and commits.
- [ ] Inventoried PR metadata and statuses.
- [ ] Separated PR conversation comments from file comments and commit comments.
- [ ] Inventoried PR tasks, default tasks, attachments, and activity feeds.
- [ ] Inventoried build statuses, reactions, watchers, Jira links, and app data.

**Identity and Permissions**

- [ ] Data Center: reconciled source/destination directories and usernames.
- [ ] Data Center: resolved missing destination users and username collisions.
- [ ] Cloud: selected user migration and fixed invalid emails.
- [ ] Cloud: confirmed workspace administration type.
- [ ] Cloud: checked group name collisions and permission merges.
- [ ] Assessed inactive users and branch permission associations.

**Migration Rehearsal**

- [ ] Data Center: saved preview REST endpoint output and export scope.
- [ ] Cloud: saved pre-migration report and warnings.
- [ ] Included open/merged/declined sample PRs and varied comment/task types.
- [ ] Inspected nested comments, outdated comments, and inline comments.
- [ ] Verified or archived attachments.
- [ ] Planned fork relationships, LFS, and submodules.
- [ ] Assigned vendors/owners and separate plans for third-party app data.
- [ ] Ran only one BCMA migration at a time.

**Post-Migration**

- [ ] Verified Git history and PR history separately.
- [ ] Verified accurate PR author/reviewer mapping.
- [ ] Reconciled comment/task counts and rendering.
- [ ] Verified attachment archives/links.
- [ ] Reconfigured webhooks, merge checks, build statuses, default reviewers, and hooks.
- [ ] Tested permissions and branch restrictions positively and negatively.
- [ ] Recorded exceptions in migration report and change record.

## 16. Self-Check Questions

**Q1.** Why must Git history and PR history be verified separately?  
**Answer:** Git stores commits/branches/tags; PRs, comments, tasks, attachments, and activity feeds are Bitbucket-specific collaboration data.

**Q2.** Which destinations does Data Center Migration fit?  
**Answer:** Instance consolidation, Server to Data Center, or moving projects/repositories between Data Center instances.

**Q3.** Which destination does BCMA fit?  
**Answer:** Moving Bitbucket Server/Data Center to Bitbucket Cloud.

**Q4.** Does Data Center Migration transfer PR file comments?  
**Answer:** Yes, the `PR File comments` entity is listed in the export/import table.

**Q5.** Does Data Center Migration transfer commit comments?  
**Answer:** No; commit comments and commit file comments appear on the non-migrated list.

**Q6.** Does Data Center Migration transfer PR attachments?  
**Answer:** Yes, though attachments referenced from another repository may fail to import.

**Q7.** Does Data Center Migration transfer tasks?  
**Answer:** No; tasks and default tasks appear on the non-migrated list.

**Q8.** Does Data Center Migration create users at the destination?  
**Answer:** No. Permissions match by username; sharing the same user directory is recommended.

**Q9.** Which PR fields does BCMA transfer?  
**Answer:** Title, description, status, code diff, comments, tasks, authors, and reviewers.

**Q10.** How do nested comments/tasks display after BCMA?  
**Answer:** They may be flattened and displayed inside the PR body/right sidebar.

**Q11.** If comments appear missing after BCMA, where should you check?  
**Answer:** The outdated comments section of the PR.

**Q12.** Does BCMA transfer PR attachments and activity feeds?  
**Answer:** No.

**Q13.** Does BCMA transfer Git LFS objects automatically?  
**Answer:** No; manual migration and Git LFS setup in Cloud are required.

**Q14.** What happens to fork associations when migrating with BCMA?  
**Answer:** Repositories may migrate, but lose their link/association with the parent fork.

**Q15.** Can BCMA migrate groups/permissions on every workspace?  
**Answer:** No. These options are only available for Atlassian-administered workspaces.

**Q16.** Do inactive users retain permission/branch model associations when moving to Cloud?  
**Answer:** No; inactive users may be transferred, but do not keep those associations.

**Q17.** What is the Data Center Migration preview endpoint used for?  
**Answer:** Inspecting export scope prior to migration; preview accounts for fork hierarchies.

**Q18.** Why should multiple BCMA migrations not run concurrently?  
**Answer:** Atlassian notes a known issue that can cause concurrent migrations to fail.

**Q19.** When must you work with a Marketplace app vendor?  
**Answer:** When an app stores dedicated data or has review/policy metadata requiring export/import outside migration tool scope.

**Q20.** What is the minimum evidence to conclude PR history migrated properly?  
**Answer:** Reconciling PR metadata/statuses, authors/reviewers, comments/file comments, tasks, attachments, and exceptions against reports and sample PRs; not merely counting PRs.

## 17. Key Takeaways

Bitbucket migration scope depends on destination and tool. **Data Center Migration** between self-managed instances supports PR metadata, PR user info, PR comments, PR attachments, and PR file comments; however, it does not migrate commit comments, tasks, reactions, build statuses, webhooks, merge checks, or third-party app data per current support tables. **Bitbucket Cloud Migration Assistant** transfers PR title/description/status/diff/comments/tasks/authors/reviewers, though nested comments/tasks may flatten and PR attachments/activity feeds are not migrated. Identities differ as well: Data Center migration matches permissions by username without creating users; BCMA provides user/group/permission migration options given eligible workspaces. Before cutover, read previews/pre-migration reports, test sample PRs, archive out-of-scope data, and reconfigure target workflows.

### Official References

- [Atlassian — Export and import projects and repositories, Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/export-and-import-projects-and-repositories-1822591900.html): Data Center Migration scope, PR entities, attachments, comments, permissions, preview, and non-migrated data.
- [Atlassian — What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/): Git history, PR metadata, comments/tasks, exclusions, and repository settings.
- [Atlassian — Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/): version prerequisites, selecting users/repositories, comment flattening, branch permissions, groups, and permissions.
- [Atlassian — Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/): preparing source, supported data, user/group strategy, and Marketplace apps.
- [Atlassian — Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/): comparing Bitbucket migration methods.
