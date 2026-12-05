# Controlling Git History and Responding When a Secret Is Committed

## 1. Why Removing a Secret from the Current File Is Not Enough

A Spring Cloud Config repository often contains internal endpoints, usernames, passwords, tokens, API keys, private keys, or database connection details. If a secret is committed to Git, deleting that line in a new commit only cleans up the current file. The old value can still exist in previous commits, other branches, tags, pull requests, forks, developer clones, mirrors, and Git provider caches.

Git stores history as immutable objects. A new commit does not overwrite an old commit's contents; it creates another commit pointing to a new snapshot. Consequently, anyone with read access to the repository can check out or inspect old history to recover a secret removed from the latest version.

When a committed secret is discovered, address two distinct objectives:

1. **Invalidate the old secret**: revoke or rotate the credential on the issuing system.
2. **Scrub history and copies**: rewrite Git history, update remote refs, and clean up clones, forks, caches, logs, and artifacts that may contain the secret.

Rewriting history reduces ongoing access to the secret from the repository. It does not replace revoking the exposed secret.

## 2. Treat Any Committed Secret as Potentially Compromised

Even when a repository is private, a committed secret may have been read by team members, bots, CI runners, integrations, mirrors, or compromised accounts. You cannot assume a secret is safe just because the commit existed briefly or the repository is not public.

Data types that must be addressed include:

| Data Type | Example | Priority Action |
|---|---|---|
| Passwords and database credentials | `spring.datasource.password` | Change password, revoke old credentials, and check active connections. |
| API keys/tokens | Git tokens, cloud access keys, payment API keys | Revoke the old token and issue a new token with least-privilege scopes. |
| Private keys | SSH deploy keys, TLS private keys, signing keys | Revoke the old key/certificate, replace the key pair, and update trust/authorized keys. |
| Signing/encryption keys | JWT signing keys, encryption keys | Assess dependent data/signatures, roll out new keys, and retain old keys only during the required transition window. |
| Connection strings | URLs containing username/password | Replace credentials, remove sensitive info from URLs, and inspect logs. |
| Test environment secrets | Sandbox tokens or test passwords | Must still be revoked if they grant system access or are reused in other environments. |

If the same secret was reused across multiple environments or services, inspect and replace it everywhere it is used—do not change only the value in the configuration repository.

## 3. Incident Response Workflow: Revoke First, Rewrite History Second

Recommended order of operations:

1. **Confirm secret type and scope**: identify the provider, account, permissions, environment, commit timestamp, and systems currently using the credential.
2. **Revoke or rotate immediately**: invalidate the old secret at the issuing source. If immediate revocation is impossible, restrict permissions or lock the account while responding.
3. **Provision a new secret safely**: create a new credential with minimal scope and appropriate expiration, and supply it via a secret manager or deployment platform.
4. **Verify dependent workloads**: update Config Server, Config Clients, CI/CD, jobs, integrations, and workloads to use the new credential.
5. **Preserve incident evidence**: record commit SHAs, refs, secret type, discovery time, revocation time, and actions taken; never copy plaintext secrets into tickets or logs.
6. **Rewrite Git history**: remove the secret from all affected commits/refs and verify the result.
7. **Update remotes and copies**: coordinate force-pushes, require fresh clones, and clean up forks/mirrors/caches and artifacts.
8. **Rescan and close the incident**: confirm the old secret no longer works, history is clean, and the new credential operates normally.

Do not delay revocation while waiting for history rewriting to finish. A clean history does not invalidate an old token; conversely, a revoked token might linger in history momentarily yet can no longer be used.

## 4. Mapping Where the Secret Appeared

Before rewriting, map the full scope so no refs or copies are missed.

### Inside the Repository

- The commit containing the secret and related parent/child commits.
- All existing branches, including unmerged feature branches.
- Release tags and annotated tags.
- Deleted branches whose commits are still referenced elsewhere.
- Renamed files or files moved across directories.
- Pull requests, merge requests, review diffs, and Git provider-managed refs.

### Outside the Main Repository

- Organizational or personal forks and mirrors.
- Clones on developer machines, build servers, and runners.
- CI logs, job artifacts, test reports, and caches.
- Docker images, packages, binaries, or bundles built from the repository.
- Backups, snapshots, archives, and repository exports.
- Chats, tickets, pastes, documents, or logs that received the secret contents.

Secret scanning and the Git provider's audit logs can help locate commits, viewers, and exposure duration. When searching, avoid printing plaintext secrets to terminal output or sending them to tools not approved for sensitive data.

## 5. Preparing Before Rewriting Git History

Rewriting history changes the commit SHA of every affected commit and every descendant commit depending on them. This is a coordinated change and must not be performed while people continue pushing to old branches.

Before proceeding:

1. Announce a repository maintenance window and pause pushes/merges.
2. Record the list of existing branches, tags, and remote refs.
3. Identify every historical path containing the secret, including previous filenames prior to renames.
4. Take an access-controlled repository backup for investigation/recovery if needed; the backup still holds the secret and must be protected as sensitive data.
5. Work from a fresh clone, never a developer's dirty working tree.
6. Install and verify an approved rewrite tool, typically `git-filter-repo`.
7. Determine how remote refs and special Git provider-managed refs will be updated.

Do not let others push during the rewrite. A push from a stale clone can reintroduce commits containing the secret back to the remote after cleanup.

Rewriting commits also invalidates digital signatures attached to modified commits/tags. If your organization requires signed commits or signed release tags, re-sign with an authorized identity after rewriting and update provenance verification workflows. Never assume an old signature remains valid merely because the tag name stayed the same.

## 6. Using `git-filter-repo` to Remove a File from All History

`git-filter-repo` is a widely used tool for rewriting Git history. It is not bundled with every Git installation; install it following official project instructions using an organization-approved version. It is generally preferred over `git filter-branch` for large rewrites.

If a file dedicated to secrets must be completely removed from every commit, combine `--path` with `--invert-paths`.

Example on a fresh mirror clone:

```bash
git clone --mirror https://git.example.internal/platform/config-repo.git config-repo-clean.git
cd config-repo-clean.git
git filter-repo --path config/secrets-prod.yml --invert-paths
```

`--path` takes paths relative to the repository root. `--invert-paths` retains everything else and strips the specified file from the processed history.

If the file previously lived at multiple paths due to renames or moves, list every historical path:

```bash
git filter-repo \
  --path config/old/secrets.yml \
  --path environments/prod/secrets.yml \
  --invert-paths
```

Delete the whole file only if none of it needs to remain in history. If the file contains both valid configuration and a secret, use the content-replacement approach in the next section to keep non-sensitive lines.

## 7. Replacing a Secret Value Across All History

If the secret sits inside a file that must be kept, `git-filter-repo --replace-text` can replace known strings across commit contents.

Create a temporary replacement rules file, such as `replacements.txt`:

```text
literal:OLD_SECRET_VALUE==>***REMOVED***
```

Then run inside the rewrite clone:

```bash
git filter-repo --replace-text replacements.txt
```

`literal:` requires an exact string match. You can add multiple rules for variants that appeared, but you must accurately identify all values to remove. If the secret was encoded, URL-encoded, or split across lines in files, locate and handle each recoverable form.

The rules file contains the old secret, therefore:

- Never commit this file.
- Restrict read permissions and keep it in a secure temporary directory.
- Never print the file's contents to logs or shared terminals.
- Delete the file per sensitive-data handling policies once done.

If the secret appeared in multiple files or representations, scan the entire history to find every occurrence—do not replace only the first match.

If the secret was written in a commit message or annotated tag message rather than file contents, use `git-filter-repo`'s message replacement mechanism, such as `--replace-message`, with an appropriate rules file. `--replace-text` targets file contents; do not assume it automatically scrubs all commit/tag metadata.

## 8. Verifying History After Rewriting

After running the filter, do not merely open the file on the current branch and declare it clean. Inspect every ref processed by the clone.

Checks to perform:

1. List refs and confirm expected branches/tags still exist.
2. Run an organization-approved secret scanner across all refs/history.
3. Search historical file paths to verify no blobs still contain the removed file.
4. Inspect diffs of rewritten commits to confirm unrelated files and configurations remain intact.
5. Check tags, release branches, maintenance branches, and refs beyond the main branch.
6. Confirm applications still have valid configuration after the secret file was removed or replaced.

Useful Git commands for inventorying refs and paths:

```bash
git for-each-ref --format="%(refname)"
git log --all --full-history -- config/secrets-prod.yml
git rev-list --objects --all
```

These commands assist inventorying but do not by themselves prove every secret is gone. `git log` by path will not catch a secret copied to another file; `git rev-list --objects` lists objects/paths without scanning blob contents. Use a secret scanner capable of scanning history or an approved blob-content inspection process.

Never pass secrets in command-line arguments or search queries if shell history, process listings, or logs might record them. Report results by rule name, file, commit, and detection status; never print plaintext.

## 9. Updating the Remote After Rewriting

After rewriting, commit SHAs have changed. Update the corresponding branches/tags on the Git provider following an approved procedure.

`git-filter-repo` typically removes the `origin` remote after running to prevent accidental pushes of rewritten history. Re-check remotes before pushing:

```bash
git remote -v
git remote add origin https://git.example.internal/platform/config-repo.git
```

Before rewriting, record the current SHA of each remote ref. When pushing, you can use an explicit lease so the remote is overwritten only if it still points to the inventoried SHA:

Example updating one branch:

```bash
git push --force-with-lease=refs/heads/main:OLD_REMOTE_SHA origin refs/heads/main:refs/heads/main
```

Replace `OLD_REMOTE_SHA` with the real SHA recorded prior to rewriting; never leave the literal placeholder. `--force-with-lease` verifies the remote ref has not changed unexpectedly before overwriting. For multiple branches and tags, update each inventoried ref per organizational policy. If the remote changed since inventorying, stop and reconcile changes before attempting to push again.

If a remote branch removed from history must be deleted:

```bash
git push origin :refs/heads/obsolete-feature
```

If tags must be updated to new commits after rewriting, handle them explicitly per release tag policy; protected tags may require admin privileges or a dedicated workflow. Never force-update published release tags without evaluating deployment and auditing systems referencing those tags.

Do not run `git push --mirror` blindly against Git providers that maintain special refs for pull requests, merge requests, or internal systems. Mirror pushing can force-update or delete refs unexpectedly. Only use it when you know every ref that will change and have explicit approval.

Some Git providers retain platform-managed refs or caches that users cannot update with normal pushes. For pull request refs, cached views, or objects retained by the platform, follow the provider's official support procedure.

## 10. Coordinating Developers After History Is Rewritten

After a force-push, old clones still hold pre-rewrite commit SHAs and historical objects. If a developer continues working on an old branch and pushes, they can reintroduce commits containing the secret back to the remote.

For repositories containing sensitive secrets, the safe procedure is typically:

1. Ask developers to stop pushing from old clones.
2. Save unintegrated changes separately if they contain no secrets.
3. Delete or quarantine old clones per sensitive-data handling policies.
4. Re-clone the repository from the cleaned remote.
5. Reapply valid changes via audited patches/cherry-picks from clean commits.
6. Never merge old branches or old tags into the rewritten history.

If an existing clone must be kept, clean old branches, tags, reflogs, and objects via a specialized Git procedure. Running only `git pull` or `git reset --hard origin/main` does not guarantee the secret has vanished from the clone's object database and reflog.

## 11. Cleaning Up Forks, Mirrors, CI, and Artifacts

Rewriting the primary remote does not automatically clean up copies created beforehand.

| Where Data May Remain | Action Required |
|---|---|
| Personal/org forks | Identify owners, coordinate rewrites or delete forks per policy. If outside your control, request provider assistance. |
| Mirror repositories | Sync rewritten history, verify refs, and pause mirror jobs during the maintenance window. |
| CI runners/workspaces | Wipe workspaces/caches holding old clones and create clean runner workspaces. |
| Job logs and artifacts | Revoke access, delete logs/artifacts containing secrets per retention and incident response policies. |
| Docker images/packages | Rebuild from clean source, revoke old images/packages, and inspect layers/caches. |
| Backups/snapshots | Tag data containing secrets, restrict access, and apply appropriate retention/secure deletion. |
| Git provider cached views | Use cached-view purge procedures or contact support per provider instructions. |
| Tickets/chats/documents | Delete or restrict access to pasted secrets; replace with an incident reference ID. |

If a secret became public, assume anyone may have copied it. You cannot prove all external copies have been deleted; therefore revoking/rotating credentials remains the primary safeguard.

## 12. Updating Spring Cloud Config Applications After an Incident

With a configuration repository, secrets may be read by Config Server and distributed to many Config Clients. After rotating credentials:

1. Update the new secret in the secret manager or authorized configuration source.
2. Grant access to Config Server/Clients requiring the new secret per your security model.
3. Remove the old value from current configuration files and scrub all Git history.
4. Verify Config Server returns the new value for the right application/profile/label.
5. Refresh clients or restart if beans/resources do not support dynamic updates.
6. Verify live connectivity, authentication error logs, and metrics after the change.
7. Revoke the old credential once you confirm no legitimate workloads still rely on it.

If the secret was encrypted with Spring Cloud Config `{cipher}`, keep the encryption key distinct from application credentials. If the encryption key itself was committed, treat it as an independent secret, assess all dependent ciphertexts, and plan re-encryption before revoking the old key.

## 13. Preventing Future Secret Commits

After resolving the incident, add safeguards across multiple stages:

- **Secret manager**: store credentials in Vault or a cloud/platform secret store; Git holds only reference names or non-sensitive configuration.
- **Least privilege**: tokens hold only required permissions, separated by environment and service.
- **Short-lived credentials**: prefer short-lived tokens or workload identities over long-lived static keys.
- **`.gitignore`**: keep local secret files out of future `git add` commands; remember `.gitignore` does not untrack already-tracked files.
- **Pre-commit hooks**: scan for secrets before committing, treated as an assistive layer since hooks can be bypassed.
- **Server-side scanning/push protection**: enable secret scanning and push protection on your Git provider where supported.
- **CI scanning**: scan diffs and history in pipelines, blocking builds/releases when secrets are detected.
- **Reviews**: require reviews on configuration files and inspect added URLs, headers, credentials, or private keys.
- **Auditing**: track secret access, token issuance, revocations, and repository permission changes.

Example `.gitignore`:

```gitignore
# Local secrets and developer-specific configuration
.env
.env.*
*.local-secrets.yml
config/private/
*.p12
*.jks
```

Adjust patterns to your project layout; do not overly ignore template config files your team needs version-controlled. `.gitignore` only stops Git from suggesting untracked files; if a file was already staged with `git add` or committed, remove it from the index and handle history separately.

## 14. Common Mistakes to Avoid

| Mistake | Why It Is Insufficient or Dangerous | Right Approach |
|---|---|---|
| Deleting only the secret line in a new commit | Old commits still hold the old blob and diff. | Revoke the secret, then rewrite all refs/history. |
| Deleting only the branch containing the secret | The commit may persist via tags, other branches, forks, or reflogs. | Inventory all refs and copies. |
| Renaming only the file | History still holds the old content at the previous path. | Rewrite both old and new paths across all history. |
| Rewriting history without rotating the token | The old secret still works if anyone copied it. | Revoke/rotate first or immediately upon discovery. |
| Force-pushing without notifying the team | Stale clones can push old commits right back. | Pause pushes, coordinate, refresh clones, and verify remote after rewrite. |
| Running `git push --mirror` without checking refs | May delete/overwrite provider-managed refs or out-of-scope refs. | Inventory refs and update per provider procedures. |
| Assuming private repositories cannot leak | Members, bots, CI, and integrations can still read them. | Treat as exposed and inspect audit logs. |
| Adding only `.gitignore` | Does not affect already-tracked files or prior history. | Remove from index, rewrite history, and add scanning. |

## 15. Incident Closure Checklist

Close the incident only once all applicable items are verified:

- [ ] Old secret revoked/rotated and can no longer authenticate.
- [ ] New credential issued through a secure channel with least-privilege permissions.
- [ ] Inventoried branches, tags, refs, and historical paths containing the secret.
- [ ] Git history rewritten across all controllable refs.
- [ ] Secret scanner detects no old values in the cleaned remote repository.
- [ ] Git provider handled cached views/special refs if applicable.
- [ ] Forks, mirrors, clones, CI workspaces, logs, artifacts, and images addressed.
- [ ] Developers re-cloned or cleaned stale clones per instructions.
- [ ] Config Server and Config Clients use the new credential; live connectivity verified.
- [ ] Audit logs, exposure window, access scope, and response actions documented without storing plaintext secrets.
- [ ] Secret scanning, push protection, and review workflows improved.

## 16. Hands-On Exercise

### Step 1: Create a Test Repository with a Fake Secret

Create a local repository with a `config/secrets.yml` file, commit a dummy string such as `DEMO_TOKEN_DO_NOT_USE`, then edit and commit to delete that string.

**Expected outcome:** confirm the value still appears in prior history even though the current file is clean.

### Step 2: Rewrite with `git-filter-repo`

Create a mirror clone of the test repository. Use `--path ... --invert-paths` to purge the dummy file from every commit; then inspect refs and history.

**Expected outcome:** understand how rewriting history changes commit SHAs and strips file contents from processed history.

### Step 3: Replace a String Instead of Deleting the File

Recreate the test repository with a file containing both valid configuration and a dummy string. Use a `--replace-text` rules file to replace the dummy string with `***REMOVED***`.

**Expected outcome:** retain valid content while removing the sensitive string across commits.

### Step 4: Update Remote and Collaborator Clones

Create a test remote, push initial history, then rewrite and force-update the branch during a maintenance window. Use an old clone to observe the risk of reintroducing old commits; then clone freshly from the cleaned remote.

**Expected outcome:** understand why all contributors must coordinate and never merge old branches.

### Step 5: Rehearse Incident Response

Simulate an accidentally committed test API token. Revoke the token at the issuer, issue a new token, update workloads, rewrite Git history, and rescan the repository.

**Expected outcome:** execute the proper order: revoke/rotate first, rewrite and clean up second.

## 17. Self-Check

1. Why does deleting a secret from the current file fail to remove it from Git history?
2. When a committed secret is discovered, why must you revoke/rotate before rewriting history?
3. How can branches, tags, forks, clones, and reflogs preserve a secret?
4. What does `git-filter-repo --path ... --invert-paths` do?
5. When a file has been renamed, what must you do to erase all historical versions?
6. In which scenario is `--replace-text` appropriate?
7. Why must you scan all refs rather than only the main branch?
8. How does force-pushing after a rewrite affect developer clones?
9. Why must `git push --mirror` be examined carefully on Git providers?
10. Outside the main repository, where else might copies of a secret persist?
11. After rotating a secret in the Git backend, how should you verify Config Server and Config Clients?
12. How do `.gitignore`, pre-commit hooks, and secret scanning play different roles?

Upon completing the exercise, you will be able to handle a committed-secret incident end-to-end: revoking credentials, rewriting Git history, updating remote refs, cleaning copies and CI artifacts, verifying Spring Cloud Config uses the new secret, and reducing recurrence risk.

## References

- [GitHub Docs – Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository): coordinating history rewrites, forks, cached views, and sensitive data handling.
- [git-filter-repo – Documentation](https://github.com/newren/git-filter-repo): path filtering, content replacement, and Git history rewriting.
- [Git – git-push](https://git-scm.com/docs/git-push): force push, force-with-lease, and updating remote refs.
- [Git – gitignore](https://git-scm.com/docs/gitignore): rules for ignoring untracked files.
