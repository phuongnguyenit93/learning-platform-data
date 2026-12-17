# Troubleshooting Pushes Rejected by Branch Restrictions

A developer has write permission on a repository, yet running `git push` returns `remote rejected` or `pre-receive hook declined`. This commonly happens when the target branch has a branch restriction, the pusher is not on the allowed list, or Git is authenticating with an SSH key/token not bound to an identity that the restriction can evaluate. Operations can also be blocked because the user is force-pushing, deleting a branch, pushing directly to a branch that accepts changes only via pull requests, or pushing commits lacking a required signature per policy.

A **branch restriction** is a rule controlling operations on a branch, branch pattern, or branch type. It applies alongside project/repository-level permissions and the authenticated identity. Consequently, holding Write permission on the repository does not guarantee permission to push to `main` or `release/2.x`.

This lesson belongs to the **Troubleshooting** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches collaborative development on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security. The content below distinguishes **Bitbucket Cloud** from **Bitbucket Data Center/Server** where behaviors differ. All repository, branch, and account names are fictitious examples.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Recognize push errors rejected by branch restrictions.
2. Distinguish project/repository permissions from branch permissions.
3. Identify the exact user, SSH key, or token Git is using.
4. Inspect rules applied by branch name, pattern, or branching model.
5. Distinguish direct push, force push, delete branch, create branch, and merge pull request.
6. Understand branch restriction differences between Bitbucket Cloud and Data Center.
7. Diagnose `pre-receive hook declined` errors without hastily disabling policies.
8. Handle Cloud scenarios involving workspace/repository SSH keys or access tokens.
9. Configure write access for Bitbucket Pipelines by exact source branch.
10. Distinguish branch restrictions from merge checks and GPG commit-signing policies.
11. Remediate using narrow-scoped, tested, administrator-approved changes.
12. Collect required evidence for escalations to repository/project admins.

## 2. Understanding Push Rejection Errors Correctly

### 2.1. Common Messages

Git may display messages such as:

```text
! [remote rejected] main -> main (pre-receive hook declined)
error: failed to push some refs to '...'

! [remote rejected] feature/ABC-123 -> feature/ABC-123
    (pre-receive hook declined)

remote: You are not allowed to push code to this branch.
remote: The branch is restricted.
```

Exact messages depend on the product, version, and server-side hooks. `pre-receive hook declined` is a remote rejection result; it **does not by itself prove** that a branch restriction is the sole cause. Policies, identity, commit signatures, and custom hooks must all be checked.

### 2.2. Distinguishing from Authentication/Connectivity Errors

| Symptom | Common cause group | First verification path |
| --- | --- | --- |
| `Authentication failed`, `Permission denied (publickey)` | Wrong credential, unregistered SSH key, credential helper using old account. | Identify remote URL and credential/key in use. |
| `Repository not found` or HTTP 404 | Wrong workspace/project/repository slug or identity lacks repo view access. | Check Clone URL and repository permissions. |
| `403 Forbidden` | Valid identity but insufficient project/repository/API permissions. | Check user/token scopes and repository permissions. |
| `remote rejected` / `pre-receive hook declined` | Branch restriction, GPG signature requirement, or server-side hook. | Check target branch, identity, and matching restrictions. |
| Push succeeds but PR cannot merge | Merge checks, approvals, build status, or merge permission. | Inspect PR and merge checks separately. |

If Git cannot connect to the remote or fails authentication, resolve that layer first. Branch restrictions are evaluated only after Bitbucket identifies the credential/principal submitting the operation.

## 3. Permission Model to Inspect

A push is permitted only when all relevant control layers are satisfied simultaneously:

1. **Authentication:** Git connects with the right user, SSH key, or token.
2. **Project/repository permission:** the user or credential has commit/write access to the repository.
3. **Branch restriction:** the specific operation on the target branch is permitted by policy or has an exemption.
4. **Operation policy:** the operation type is allowed, such as regular push, force push, ref deletion, or branch creation.
5. **Server-side checks:** GPG signatures, custom hooks, or additional policies do not reject the commits.

Holding permission at a higher layer does not automatically bypass restrictions at a lower layer. For example, a user with Repository Write can still be blocked when pushing directly to a production branch that accepts changes only through pull requests.

### 3.1. Repository Write Does Not Mean Pushing Any Branch

Repository permissions answer whether a user can read/write the repository. Branch restrictions answer a narrower question: which operations a user may perform on which specific branches.

Example:

| Scope | Permission |
| --- | --- |
| Repository `checkout-api` | Developers group has Write. |
| Branch `feature/*` | Developers may push. |
| Branch `main` | Only Release Managers may push directly. |
| Branch `main` | Members may merge via PR per policy. |

A developer with Write on the repository who is not listed for direct pushes to `main` will be rejected when pushing straight to that branch. The developer can still push their feature branch and open a PR if permissions/branch rules allow.

### 3.2. Project and Repository Rules Can Apply Together

In Data Center, branch permissions can be set at the project level for all repositories in a project or added at the repository level. Restrictions at both project and repository levels can apply concurrently. In Cloud, project branch restrictions are likewise enforced on all repositories in the project; repository rules can add dedicated restrictions.

When one repository behaves differently from other repositories in the same project, inspect both levels rather than opening only Repository settings.

## 4. Which Operations Do Branch Restrictions Control?

Exact options vary between Cloud and Data Center, yet common control groups include:

| Operation | Related restriction | What to check |
| --- | --- | --- |
| Push new commits to existing branch | Write access / Prevent all changes / Prevent changes without a pull request | Does user have direct write access? Does branch accept merges only via PR? |
| Force push or rebase rewriting remote history | Prevent rewriting history | Does the rule forbid history rewriting? |
| Delete branch or tag | Prevent deletion | Does the user have an exemption for deletion? |
| Create new branch | Prevent branch creation or rule blocking branch creation matching pattern | Does the new branch match a rule? |
| Update tag | Branch permission pattern or restriction applied to refs | Does the rule match tags, especially in Data Center? |
| Merge pull request | Merge access via PR and merge checks | Does user have merge permission? Does PR meet approvals/builds/tasks? |

### 4.1. Prevent Changes Without a Pull Request

This restriction blocks direct pushes to a protected branch. Changes must go through a pull request. If a user runs:

```bash
git push origin HEAD:main
```

the remote rejects it when policy requires changes to enter `main` exclusively via PR. The proper workflow is pushing to an allowed feature branch, opening a PR to `main`, and completing reviews and merge checks.

### 4.2. Prevent Rewriting History

Force pushes, rebasing then re-pushing, or updating refs in a way that rewrites history can be blocked:

```bash
git push --force origin feature/ABC-123
git push --force-with-lease origin feature/ABC-123
```

`--force-with-lease` reduces the risk of overwriting others' recent changes, yet remains a force update. If policy forbids rewriting history, using this flag will still be rejected.

### 4.3. Prevent Deletion

Deleting a remote branch is a separate operation:

```bash
git push origin --delete feature/ABC-123
```

A user permitted to push commits may still lack permission to delete branches/tags. Do not alter deletion restrictions just to troubleshoot regular commit push errors.

### 4.4. Prevent Branch Creation

In Data Center, standard branch permissions are enforced when updating existing branches/tags; they do not automatically prevent every new branch creation. There is a dedicated **Prevent branch creation** restriction to block creating branches matching a rule. **Prevent all changes** can also block pushes and creating branches matching the pattern per Atlassian documentation.

Therefore, when only creating a new branch is rejected, inspect the branch creation restriction and matching pattern. Do not assume every branch permission forbids branch creation.

## 5. Differences Between Bitbucket Cloud and Data Center

### 5.1. Bitbucket Cloud

In Cloud, branch restrictions are typically managed at:

- **Repository:** Repository settings → Branch restrictions.
- **Project:** Project settings → Branch restrictions.

Configuration groups include:

- **Write access:** who can push directly to the branch.
- **Merge access via pull requests:** who can merge changes via PR.
- **Branch type/pattern:** applies to branches by branching model or name/pattern.
- **Pipelines write access:** allows a pipeline running from a specific source branch to write to the target branch per configuration.
- **Merge checks:** review/build/task conditions before merging a PR.

### 5.2. Bitbucket Data Center/Server

In Data Center/Server, branch permissions typically reside at:

- **Project settings → Branch permissions:** applies to repositories in the project.
- **Repository settings → Branch permissions:** adds restrictions for a single repository.

Admins choose a branch name, branch pattern, or branching model; choose the restriction to enforce; and may add users, groups, or access keys as exemptions. Adding no exemptions means the restriction applies to every principal within scope.

### 5.3. Quick Comparison

| Aspect | Bitbucket Cloud | Bitbucket Data Center/Server |
| --- | --- | --- |
| UI name | Branch restrictions / branch permissions | Branch permissions |
| Configuration levels | Project and repository | Project and repository |
| Branch scope | Branch type or branch pattern | Branch name, branch pattern, or branching model |
| Push permission | Write access and user/group restrictions | Commit/write permission combined with branch restrictions |
| Merge via PR | Merge access via PR and merge checks | PR permissions, merge checks, and branch restrictions |
| Force push | History rewrite controls per existing rule | Prevent rewriting history |
| Delete | Branch/tag deletion restriction per rule | Prevent deletion |
| Exceptions | User/group or Pipelines write access per feature | User, group, or access key as exemptions |
| Credential identity | Personal SSH key required for user-based branch restrictions; access tokens have known limits | User SSH key or system access key per configuration and exemptions |

Do not use Cloud menu names or token assumptions to configure Data Center, and vice versa. Consult documentation for the exact product/version before editing policies.

## 6. Checking Branch Names, Patterns, and Branching Models

A restriction affects a push only if the target branch matches the rule. A common mistake is checking the locally checked-out branch name rather than the destination ref in the push command.

### 6.1. Identify the Exact Destination Branch

The following commands can push commits to different refs:

```bash
# Push current branch to a branch of the same name on origin.
git push origin HEAD

# Push HEAD to main.
git push origin HEAD:refs/heads/main

# Push local branch feature/ABC-123 to remote branch feature/ABC-123.
git push origin feature/ABC-123:refs/heads/feature/ABC-123
```

When a command has the form `local-ref:remote-ref`, restrictions are evaluated on the remote-side ref. Inspect commands, CI scripts, and push URL configurations to know the actual destination.

### 6.2. Branch Names and Branch Patterns

Examples:

| Pattern | Practical meaning |
| --- | --- |
| `main` | Only the branch named `main`. |
| `release/*` | Release branch group per product wildcard rules. |
| `feature/*` | Feature branches per team convention. |
| `*` | Can match very broadly; check product semantics. |

In Cloud, Atlassian illustrates patterns such as `PROJECT-*` matching branches like `PROJECT-1234`, `PROJECT-new`, and `PROJECT-1.1`. A broad wildcard restriction can overlap a specific rule for `main`.

In Data Center 10.1, branch permission patterns use richer wildcard syntax:

- `?` matches one character, excluding path separators.
- `*` matches zero or more characters, excluding path separators.
- `**` matches zero or more path segments.
- Patterns match the suffix of a fully qualified ref.
- Patterns apply to pushed refs, including branches and tags.

Data Center examples:

| Pattern | Example matching refs |
| --- | --- |
| `PROJECT-*` | `refs/heads/PROJECT-1234`, `refs/heads/stable/PROJECT-new` |
| `heads/**/master` | `refs/heads/master`, `refs/heads/stable/master` |
| `tags/` | Tags and branches under a `tags` namespace per pattern semantics. |

Do not copy Data Center syntax to Cloud. If a rule looks right yet fails to match, consult the pattern documentation for your running version and product.

### 6.3. Overlapping Rules

One branch can match multiple restrictions:

- A specific rule for `main`.
- A wildcard rule for `*`.
- A rule by branch type such as release.
- A project-level rule and an additional repository-level rule.

In Cloud, Atlassian confirms that both specific and wildcard rules can apply to the same branch; user/group permissions and overlapping rules follow specific precedence rules. In Data Center, multiple branch permissions can likewise match together; exemptions must be checked on every relevant rule.

Do not edit only the rule named `main` and overlook wildcard or project rules that still apply.

## 7. Identifying the Exact Git Identity in Use

This is a critical step when UI permissions look right yet pushes are still rejected.

### 7.1. Confirm Remote and Target Branch

Run read-only commands:

```bash
git remote -v
git remote get-url --push origin
git branch --show-current
git status -sb
git ls-remote --heads origin main
```

Check:

- Does the remote point to the right workspace/project/repository?
- Does the push URL differ from the fetch URL?
- Does the command/script push to a branch different from the checked-out branch?
- Does the remote branch already exist, or is this creating the branch for the first time?
- Does the repository have separate fork/upstream remotes?

`git ls-remote` tests only ref read access; success does not prove push permission.

### 7.2. If Using HTTPS

Git may be using credentials stored from an earlier login. Check the user account, credential helper, and token configured for the Bitbucket host. Never print tokens to terminals, logs, or tickets.

In Bitbucket Cloud, certain access tokens used for Git can be rejected by branch restrictions; Atlassian documents this in a KB on `pre-receive hook declined` referencing feature request BCLOUD-22400. When user-based branch restriction checks are needed, use a user authentication method supported by Bitbucket for that use case; do not switch tokens arbitrarily or grant broader permissions by trial and error.

In Data Center, check token type, permissions, and version support. A token valid for REST APIs does not automatically mean every Git/branch operation is supported.

### 7.3. If Using SSH on Bitbucket Cloud

Bitbucket Cloud has distinct places to register SSH keys:

- Personal Settings → SSH keys.
- Workspace Settings → SSH keys.
- Repository Settings → Access keys.

When a branch restriction needs to identify the pushing user, an SSH key added at the workspace or repository level may not supply the user identity required by the rule. Atlassian advises for this case: if a user is pushing with a workspace/repository key, check and move the personal public key to **Personal Settings → SSH keys** so pushes are evaluated against the right user.

This is a very easy pitfall: the user's name appears in Write access, yet the key actually represents the workspace/repository rather than that user.

### 7.4. If Using SSH on Data Center

Data Center supports personal SSH user keys for users and system access keys for automation. Branch permissions can grant exemptions to users, groups, or access keys. Check:

1. Is the public key registered to the right user or the right project/repository access key?
2. Does the private key actually sent by the SSH agent match that public key?
3. Was the system access key added as an exemption to the right restriction?
4. Does the access key have Read or Read/Write as needed?
5. Do the SSH base URL/port and remote URL point to the right instance?

Never upload a private key to Bitbucket; register only the public key. If multiple keys are loaded, check the fingerprint and which key the SSH client selects.

### 7.5. Identify Which SSH Key Is Being Offered

These commands list fingerprints or debug key selection:

```bash
ssh-add -l
ssh -vT git@bitbucket.org
```

For Data Center, substitute hostname/port per the instance's SSH clone URL, e.g.:

```bash
ssh -vT -p 7999 git@bitbucket.example.com
```

Verbose output may contain usernames, hostnames, and file paths. Redact unnecessary internal info before sharing; never share private keys or tokens.

## 8. Ordered Diagnostic Procedure

Proceed sequentially to avoid modifying the wrong permission layer:

1. **Record the verbatim error:** rejected branch/ref, protocol, and timestamp.
2. **Confirm the remote:** check fetch/push URLs and target repository.
3. **Confirm the operation:** new branch push, existing branch update, force push, delete, or tag push?
4. **Confirm identity:** which HTTPS user or SSH key is actually used?
5. **Check repository permission:** does the identity have Write/commit permission on the repo?
6. **Check project restrictions:** are project-level rules applying to the repository?
7. **Check repository restrictions:** branch name, pattern, branching model, and overlapping rules.
8. **Check restriction type:** write access, changes via PR, rewrite history, deletion, or branch creation.
9. **Check server-side policy:** GPG signing, custom hooks, or app policies.
10. **Retry on a sandbox branch:** only after the admin confirms the required change.

### 8.1. Diagnostic Diagram

```mermaid
flowchart TD
    A["git push rejected by remote"] --> B["Confirm remote and destination ref"]
    B --> C{"Right repository and branch?"}
    C -- "No" --> D["Fix remote or push refspec"]
    C -- "Yes" --> E["Identify HTTPS/SSH identity"]
    E --> F{"Credential represents right user/service?"}
    F -- "No" --> G["Fix credential or SSH key location"]
    F -- "Yes" --> H["Check repository/project Write"]
    H --> I{"Has repository write access?"}
    I -- "No" --> J["Ask admin to grant right repo/project permission"]
    I -- "Yes" --> K["Check branch rules and patterns"]
    K --> L{"Operation blocked by restriction?"}
    L -- "Yes" --> M["Use PR or request approved narrow exemption"]
    L -- "No" --> N["Check GPG and server-side hooks"]
    N --> O["Re-test on sandbox branch and record result"]
```

## 9. Common Causes and Remediations

| Symptom/cause | How to verify | Appropriate remediation |
| --- | --- | --- |
| User not in Write access list. | Open branch rule and inspect user/group list. | Admin adds the exact required user or group. |
| User has Repository Write, yet branch is protected. | Check branch-specific restrictions. | Use a PR, or add user to write access if business workflow allows. |
| Project restriction is active. | Open Project settings → Branch restrictions/permissions. | Edit rule at the right level; do not edit only repository rules. |
| Wildcard pattern matches unexpectedly. | Match destination branch/ref against every pattern. | Narrow the pattern and test on a sandbox branch. |
| Specific rule overlaps with wildcard. | Check every rule that can match. | Adjust overlapping rules per policy and verify effective access. |
| Direct push to PR-only branch. | Check Prevent changes without a pull request or equivalent policy. | Push a feature branch and open a PR. |
| Force push blocked. | Check if command uses `--force`/`--force-with-lease` or rebase. | Avoid rewriting history; if genuinely required, request an approved exception. |
| Deleting branch/tag blocked. | Check Prevent deletion. | Follow approved branch cleanup process or ask a maintainer. |
| Creating new branch blocked. | Check Prevent branch creation or Prevent all changes rule. | Use an allowed branch name or request rule adjustment. |
| Cloud using workspace/repository SSH key. | Check key location and identity recognized by Bitbucket. | For user actions, move public key to Personal Settings. |
| Cloud pushing with access token. | Check credential helper/CI secret and branch restrictions. | Use an auth method supported for branch restrictions; for Pipelines, configure Pipelines write access. |
| Data Center system access key lacks exemption. | Inspect restriction exemptions and access key fingerprint. | Admin adds the exact access key as an exemption if policy allows. |
| Commit missing GPG signature. | Check repository security settings and commit signature. | Sign commits with a verified key per policy. |
| Custom hook or plugin rejects push. | Inspect server logs, hook logs, and app logs. | Ask admin/app owner to fix the specific hook; never disable hooks wholesale. |
| Remote push URL points to wrong repository. | Compare `git remote -v` with Clone button. | Fix remote URL to point to the right repository. |

## 10. Bitbucket Cloud Specific Remediation

### 10.1. Checking Write Access

Repository admin:

1. Open repository → **Repository settings → Branch restrictions**.
2. Find the restriction matching the target branch.
3. Click Edit.
4. Check **Write access**.
5. Verify the user is on the allowed list or belongs to an allowed group.
6. Check whether project-level restrictions also apply.
7. Save approved changes and retry using the right user identity.

If the branch accepts only PRs, users must push to an allowed source branch and open a PR instead of pushing straight to the target branch.

### 10.2. Checking SSH Key Location

If the user is listed in Write access yet SSH push is still rejected:

1. Check whether the public key is in Personal Settings, Workspace Settings, or Repository Access keys.
2. If a key used for individual user actions was registered at workspace/repository level, follow Atlassian instructions to move it to Personal Settings.
3. Verify the SSH agent sends the corresponding private key.
4. Re-test pushing to an allowed sandbox branch.

Do not delete a workspace/repository key used by another automation before identifying its consumers. If the key serves a bot, switch the bot to an appropriate automation mechanism and test separately.

### 10.3. Access Tokens and Branch Restrictions

Atlassian's KB on `pre-receive hook declined` notes that pushing with a repository/workspace access token while branch restrictions are configured is currently unsupported, referencing feature request `BCLOUD-22400`. This is a Bitbucket Cloud product limitation per that KB, not a universal rule across every token type and product.

When encountering this:

- Identify the exact token type and where it was created.
- Do not assume changing token scopes will suffice.
- For individual users, use a supported user-based credential so branch restrictions can identify the principal.
- For Pipelines, check **Pipelines write access** on the restriction and the step's OAuth scopes.
- Monitor current documentation/feature requests as product capabilities may evolve.

### 10.4. Allowing Pipelines to Write to a Target Branch

Bitbucket Cloud provides **Pipelines write access** to trust pipelines running from a specific source branch. For example, a pipeline running from the `release` branch may push changelog or version commits to `main` while feature branches remain restricted.

Procedure:

1. Repository admin opens **Repository settings → Branch restrictions**.
2. Edit the restriction on the target branch.
3. In the **Pipelines write access** field, enter the exact source branch from which the pipeline runs, e.g., `release`.
4. Save the rule.
5. Ensure the pushing step declares `read:git:bitbucket` and `write:git:bitbucket` scopes per Pipelines documentation.
6. Test on a sandbox repository/branch before applying to production branches.

Do not add a bot user to the exemption list just so a pipeline can push if Pipelines write access covers the use case. Limit trusted source branches and verify step YAML/permissions.

### 10.5. Checking Overlapping Project/Repository Rules

Project branch restrictions apply across all repositories in the project. Repository branch restrictions can also exist alongside them. Check:

- Does the project-level rule have a broad pattern?
- Does the repository have its own rule for the same branch?
- Is the user/group present in the exact needed restriction?
- Do specific and wildcard rules produce an unexpected effective outcome?

Do not add a user to one rule without checking whether another rule still blocks the operation.

## 11. Bitbucket Data Center Specific Remediation

### 11.1. Checking Project/Repository Permissions

1. Open Project settings → Permissions.
2. Confirm the user/group has appropriate project permissions.
3. Open Repository settings → Permissions.
4. Confirm the user/group has commit/write access on the repository.
5. Verify the user is using the right user directory account.

Branch permissions are an additional restriction layer checked after project/repository permissions. If a user lacks commit access on the repository, adding an exemption in branch permissions does not grant repository write access.

### 11.2. Checking Branch Permissions

Project admin or repository admin:

1. Open Project settings → Branch permissions or Repository settings → Branch permissions.
2. Review all rules by branch name, branch pattern, and branching model.
3. Check which restrictions are enabled.
4. Check the user/group/access key exemption lists.
5. Determine which rules apply to the target ref.
6. If needed, add a narrowly scoped, approved exemption.

Project-level permissions apply across project repositories; repository-level permissions can add separate restrictions. Do not assume a repository-level rule deletes or overrides every project-level rule.

### 11.3. Checking Restriction Types

Data Center has common restrictions:

- **Prevent all changes:** blocks pushes to matching branches and can block creating branches matching the pattern.
- **Prevent branch creation:** blocks creating new branches matching the rule.
- **Prevent deletion:** blocks deleting branches/tags.
- **Prevent rewriting history:** blocks force pushes/rebases rewriting history.
- **Prevent changes without a pull request:** blocks direct pushes, requiring changes via PR.

Match the rejected operation against its corresponding restriction. Do not remove all branch permissions if only a single operation type requires an exception.

### 11.4. Checking Access Key Exemptions

Data Center allows adding users, groups, or access keys as exemptions in branch permissions. If CI uses a system SSH access key:

1. Determine the public key's fingerprint.
2. Verify the key is attached to the right repository/project.
3. Open the restriction applying to the target branch.
4. Confirm the access key is listed as an exemption if automation requires this permission.
5. Verify the key's Read/Read-Write permission and repository bounds.
6. Test pushing to a sandbox branch and verify the audit trail.

Do not grant project-wide Write to a key that only needs to update one repository.

## 12. Branch Restrictions and Merge Checks Are Not the Same

These two layers are frequently confused:

| Mechanism | Controls | Example |
| --- | --- | --- |
| Branch restriction/permission | Who may push, rewrite, delete, or modify a branch, and how. | Only Release Managers may push directly to `main`. |
| Merge access via PR | Who may merge pull requests into the branch. | Only Maintainers may merge PRs into `release`. |
| Merge checks | Which conditions a PR must satisfy before merging. | Requires 2 approvals and passing builds. |
| Repository/project permission | Who has read/write/admin access to repository/project. | Developers have Write on `checkout-api`. |

Merge checks primarily apply to the PR merge operation. If a production branch still allows direct pushes, someone could push commits directly and bypass PR review/build checks. Therefore, to enforce review on all changes, configure restrictions blocking direct pushes or requiring changes via PR.

In Bitbucket Cloud, the ability to **enforce** certain merge checks depends on the Premium plan. If the plan only warns on unresolved checks, users can still merge. Check your plan and options preventing merge when checks are unmet.

## 13. GPG Commit Signing and Server-Side Hooks

A push can be rejected even when branch restrictions appear correct because the repository requires GPG-signed and verified commits. An Atlassian Cloud KB documents `pre-receive hook declined` occurring when commits lack valid signatures while **Require all commits to have a verified signature** is enabled.

Check:

1. Repository settings → Repository details → Advanced.
2. Verify whether requiring all commits to have a verified signature is enabled.
3. Check whether the latest commit has a valid signature.
4. Verify the public GPG key is registered and the email/identity matches policy.
5. Sign commits with an organization-approved key and retry pushing.

Useful signature inspection commands:

```bash
git log -1 --show-signature
git log -1 --format=%G?
git config --show-origin --get commit.gpgsign
```

Signature values and settings must be evaluated alongside repository policy; do not toggle enforcement off to bypass errors. If branch rules and signatures are verified correct yet pushes remain rejected, ask an admin to inspect custom pre-receive hooks, plugin logs, and server logs in Data Center.

## 14. Scenario-Based Remediation Examples

### Scenario A: Developer Pushes Directly to `main`

**Symptom:** User has Repository Write, yet `git push origin HEAD:main` is rejected.

**Check:** Branch `main` has a restriction accepting changes only via PR.

**Resolution:** Create/push an allowed feature branch, open a PR to `main`, and complete reviews and merge checks. Do not grant direct push permission to `main`.

### Scenario B: Authorized User Still Blocked on Cloud SSH Push

**Symptom:** User is listed in Write access, yet SSH push returns `pre-receive hook declined`.

**Check:** The public SSH key was added to Workspace Settings or Repository Access keys instead of Personal Settings.

**Resolution:** For user actions, register the key in Personal Settings and ensure the SSH client offers the right private key. If the key serves a bot, migrate the bot to an appropriate automation mechanism and test separately.

### Scenario C: Force Push After Rebase Rejected

**Symptom:** Regular pushes work on a feature branch, yet `git push --force-with-lease` is blocked.

**Check:** Branch rule enables Prevent rewriting history.

**Resolution:** Use fast-forward new commits where possible. Request a force-push exemption only when truly necessary, with owner approval; never disable the rule across all release/main branches.

### Scenario D: Pipeline Needs to Update a Version File on `main`

**Symptom:** Build passes, yet pushing version/changelog commits to `main` is rejected.

**Check:** The pipeline runs from the `release` branch, yet the branch restriction does not trust that source or the step lacks Git write scopes.

**Resolution:** Configure Pipelines write access for the approved source branch, declare `read:git:bitbucket` and `write:git:bitbucket`, and test in sandbox.

### Scenario E: Data Center CI Uses a System Access Key

**Symptom:** CI clones the repository, yet pushing to a release branch is rejected.

**Check:** The key has Read-only permission, lacks an exemption on the required restriction, or lacks Read/Write as needed.

**Resolution:** Repository/project admin verifies the fingerprint and adds the right key as an exemption if policy allows; scope the key strictly to needed repositories.

### Scenario F: Push Rejected Even Though No Branch Restriction Is Visible

**Symptom:** Repository admin finds no rule blocking the target branch.

**Check:** GPG commit signing, project-level rules, custom hooks, plugin policies, or remote push URL.

**Resolution:** Follow Section 8 in order, collect server-side logs, and escalate to the admin/app owner if the cause resides in a hook.

## 15. Comprehensive Hands-On Lab

### 15.1. Sandbox Context

Create a test repository `branch-policy-lab` with branches:

- `main`: protected branch.
- `develop`: integration branch.
- `feature/lab-001`: working branch.
- `release/1.0`: release branch.

Create fictional roles:

- Alice: Developer, has Repository Write.
- Bob: Release Manager.
- CI service: automation allowed to push only from an approved source branch.

Practice exclusively in a sandbox repository. Never temporarily disable restrictions on production branches.

### 15.2. Policy Configuration

1. Give Alice Repository Write.
2. Configure `main` to accept changes only via PR.
3. Restrict direct write on `main` to Release Managers.
4. Enable Prevent rewriting history on `main` and `feature/lab-001` to test force push specifically.
5. Enable Prevent deletion on `main`/`release`; pre-create `release/1.0` in sandbox before testing deletion.
6. Allow Developers to push to feature branches.
7. If using Cloud Pipelines, configure write access for the `release` source branch per documentation.
8. If using Data Center CI, test an access key exemption in a test repository.

### 15.3. Execute Tests

```bash
# Create and switch to feature branch.
git switch -c feature/lab-001
git add .
git commit -m "Add branch policy lab"

# Push feature branch.
git push -u origin feature/lab-001

# Attempt direct push to main in sandbox.
git push origin HEAD:main

# Attempt force push to protected branch.
git push --force-with-lease origin feature/lab-001

# Attempt deleting protected branch.
git push origin --delete release/1.0
```

Record which commands are allowed and which are rejected. Never treat one successful push as proof that all restriction types are inactive.

### 15.4. Result Matrix

| ID | Test | Expected result |
| --- | --- | --- |
| B01 | Alice pushes `feature/lab-001`. | Succeeds if branch rule allows. |
| B02 | Alice direct pushes `main`. | Blocked if `main` accepts only PRs. |
| B03 | Alice opens a PR to `main`. | PR created if permissions and source branch are valid. |
| B04 | Alice merges PR without merge permission. | Blocked. |
| B05 | Alice force pushes to branch forbidding history rewrite. | Rejected. |
| B06 | Alice deletes branch/tag with Prevent deletion. | Rejected. |
| B07 | User without Repository Write pushes to repo. | Rejected at repository permission layer. |
| B08 | Cloud SSH key placed in Workspace Access Keys while branch rule needs user identity. | User-based push may be rejected; move personal key per KB. |
| B09 | Cloud pipeline runs from `release` with Pipelines write access and right scopes. | Can push to configured target branch. |
| B10 | Commit lacks signature when repo requires verified GPG signatures. | Push rejected by signing policy. |

### 15.5. Passing Criteria

Learners pass when they:

- Identify the rejected branch/ref.
- Identify the actual credential and principal.
- Locate the matching restriction and configuration level.
- Distinguish direct push, PR merge, force push, delete, and branch creation.
- Remediate via narrowly scoped permissions/exemptions or via PR.
- Record evidence and verify policies still protect critical branches.

## 16. Troubleshooting Checklist

**Git Information**

- [ ] Saved verbatim error message and timestamp.
- [ ] Confirmed remote fetch URL and push URL.
- [ ] Identified destination branch/ref, not just local branch.
- [ ] Classified operation: new push, update, force push, delete, or tag.
- [ ] Identified HTTPS/SSH protocol.

**Identity and Permissions**

- [ ] Identified the exact user/token/SSH key actually used.
- [ ] Cloud: checked whether key is in Personal, Workspace, or Repository settings.
- [ ] Cloud: checked whether an access token is used alongside branch restrictions.
- [ ] Data Center: checked SSH user key or system access key.
- [ ] Confirmed project/repository Write permission.
- [ ] Checked group membership and user directory.

**Branch Restrictions**

- [ ] Checked project-level and repository-level rules.
- [ ] Checked branch name, pattern, and branching model.
- [ ] Checked overlapping wildcard rules.
- [ ] Checked Write access and Merge access via PR.
- [ ] Checked Prevent changes without PR.
- [ ] Checked Prevent rewriting history.
- [ ] Checked Prevent deletion/branch creation.
- [ ] Checked user/group/access-key exemptions.

**Other Policies**

- [ ] Checked GPG commit signing if enabled.
- [ ] Checked merge checks separately from push permissions.
- [ ] Checked custom hooks/plugins/server logs if branch rules do not explain the error.
- [ ] Retried on a sandbox branch.
- [ ] Permission changes have an owner, rationale, and approval.
- [ ] Did not disable branch protection more broadly than needed.

## 17. Self-Check Questions

**Question 1.** Does having Repository Write mean you can always push to `main`?  
**Answer:** No. Branch restrictions can limit who may push directly to `main`.

**Question 2.** Does `pre-receive hook declined` always mean a branch restriction?  
**Answer:** No. GPG signing requirements, custom hooks, or other policies can also reject pushes.

**Question 3.** Do branch restrictions check the local branch or the remote branch?  
**Answer:** The remote target ref/branch being updated by the push command.

**Question 4.** What does `Prevent changes without a pull request` do?  
**Answer:** Blocks direct pushes to the protected branch; changes must go through a PR.

**Question 5.** Does `--force-with-lease` bypass Prevent rewriting history?  
**Answer:** No. It is still a force update/history rewrite.

**Question 6.** Are commit push permission and branch deletion permission the same?  
**Answer:** No. Prevent deletion is a separate restriction.

**Question 7.** In Data Center, do branch permissions always prevent creating new branches?  
**Answer:** No. There is a separate Prevent branch creation restriction; regular branch permissions are enforced when updating existing branches/tags.

**Question 8.** Can project branch restrictions affect multiple repositories?  
**Answer:** Yes. Project rules apply to repositories inside the project.

**Question 9.** Can Data Center add access keys as exemptions?  
**Answer:** Yes. Branch permissions can grant exemptions to users, groups, or access keys.

**Question 10.** Why can a Cloud SSH key in Workspace Settings cause a user push to be rejected?  
**Answer:** Branch restrictions require user identity; workspace keys may not supply the user identity needed for evaluation.

**Question 11.** When pushing through Cloud branch restrictions, where should a personal SSH key be registered?  
**Answer:** Personal Settings → SSH keys.

**Question 12.** Do Cloud access tokens always work with branch restrictions?  
**Answer:** Atlassian KB currently documents that repository/workspace access tokens are not supported when branch restrictions are configured; verify against current documentation.

**Question 13.** Does Cloud Pipelines have a dedicated mechanism to push to protected branches?  
**Answer:** Yes. Pipelines write access can trust pipelines from a specific source branch, and the step needs matching Git read/write scopes.

**Question 14.** Do merge checks prevent direct pushes?  
**Answer:** No. Merge checks validate PR merge conditions; branch restrictions are needed to block direct pushes if review must be enforced.

**Question 15.** Why check both project rules and repository rules?  
**Answer:** Both levels can apply to the same repository/branch.

**Question 16.** Do Data Center branch patterns support `**`?  
**Answer:** Yes. `**` matches zero or more path segments per Data Center 10.1 documentation.

**Question 17.** If a user has Write permission yet pushing to a release branch is blocked, what should be done first?  
**Answer:** Identify the exact identity, branch ref, pattern, and matching restriction.

**Question 18.** If branch restrictions look right yet push is still rejected, what should be checked?  
**Answer:** GPG signature enforcement, custom hooks, plugin policies, and server logs.

**Question 19.** Should all branch restrictions be temporarily disabled to fix an error?  
**Answer:** No. Use narrowly scoped, approved, and tested exemptions or adjustments.

**Question 20.** What evidence helps an admin quickly resolve a rejected push?  
**Answer:** Verbatim error, repository URL, target ref, protocol, identity/fingerprint, push operation, and applicable restrictions/patterns.

## 18. Key Takeaways

A push rejected by a branch restriction is usually not a local Git error; the remote identified the credential and rejected the operation on the target ref. Identify the remote, branch, operation, and identity first, then inspect repository/project permissions, branch patterns, restriction types, and overlapping rules. On Cloud, pay special attention to SSH key location: user actions require keys in Personal Settings; workspace/repository keys may not provide user identity to branch restrictions. Cloud access tokens also have limits documented by Atlassian; Pipelines have a separate write access mechanism. On Data Center, project/repository branch permissions can overlap, and access keys can be added as exemptions. Distinguish direct pushes from PR merge checks, force pushes from regular pushes, and branch deletion from commit updates. Remediate with least privilege, via PRs, or via narrowly scoped exemptions; never disable broad policies just to bypass a single failure.

### Official References

- [Atlassian — Git push is rejected using SSH key with branch restrictions, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/git-push-is-rejected-using-ssh-key-with-branch-restrictions/): identifying branch restrictions and personal/workspace/repository SSH key placement.
- [Atlassian — Unable to push to repository: pre-receive hook declined, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/unable-to-push-to-repository-pre-receive-hook-declined-error/): access token limitation, SSH key identity, Write access, force push, and GPG signing enforcement.
- [Atlassian — Use branch permissions, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): write access, merge access via PR, branch types/patterns, and rule overlap.
- [Atlassian — Configure a project's branch restrictions, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): project restrictions, Pipelines write access, scopes, and merge checks.
- [Atlassian — Using branch permissions, Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/using-branch-permissions-1721010690.html): project/repository branch permissions, restriction types, and exemptions.
- [Atlassian — Branch permission patterns, Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/branch-permission-patterns-1721010709.html): wildcard syntax, refs, branches, and tags.
- [Atlassian — Suggest or require checks before a merge, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks, approvals, build status, tasks, and Premium enforcement.
