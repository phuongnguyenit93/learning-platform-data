# Cleaning Up Deleted Branches and Controlling Stale References

## 1. Why clean up old branches?

Git repositories used as a backend for Spring Cloud Config often have many branches for configuration development, testing, and release. After a branch finishes its work, the team may merge the pull request and delete the branch on the Git server. However, deleting a branch on the remote does not mean every local copy immediately forgets that branch.

Config Server uses JGit and keeps a local working copy of the remote repository. When a client requests a label that is a branch, the server can check out that branch as a local branch in the working copy. If the branch is deleted on the remote, the created local branch may still persist and continue being used to return configuration for subsequent requests. This creates a risk: clients requesting the old label still receive configuration from a deleted branch, even though the operations team thinks that branch no longer exists.

Cleaning up old branches helps:

- Prevent Config Server from serving configuration from branches already deleted on the remote.
- Keep the branch list in the server's working copy synchronized with the source repository.
- Make fallback behavior across multiple labels more predictable.
- Reduce confusion during investigations when an old label still returns configuration.
- Support branch lifecycle governance and controlled configuration releases.

## 2. Distinguishing remote branches, remote-tracking refs, and local branches

To understand cleanup properly, distinguish these Git reference types:

| Reference type | Example | Meaning |
|---|---|---|
| Remote branch | `refs/heads/feature/new-timeout` | A branch that actually exists in the repository on the Git server. |
| Remote-tracking ref | `refs/remotes/origin/feature/new-timeout` | A record in the local clone of the branch's state on the remote as of the most recent fetch. |
| Local branch | `refs/heads/feature/new-timeout` | A local branch in the working copy, which can be checked out and retained after the remote branch is deleted. |
| Tag | `refs/tags/config-v2.1.0` | A named reference to a revision; commonly used to pin release configuration. |

For example, the Git server has branch `feature/new-timeout`. Config Server fetches that branch and creates a local branch to check out when a client requests the corresponding label. Later, the team deletes the branch on the Git server. If the server has not fetched and has not cleaned up the local branch, the working copy may still retain `feature/new-timeout`.

A client might send a fallback label list, such as `feature/new-timeout,main`. If the old local branch still exists, Config Server may pull configuration from the old branch instead of falling through to `main`. Thus, deleting a remote branch without managing local copies can produce configuration results contrary to the operations team's expectations.

## 3. Enabling delete-untracked-branches in Config Server

Spring Cloud Config provides the `spring.cloud.config.server.git.delete-untracked-branches` property to delete local branches when their corresponding branch has been deleted from the remote. The default value in current Spring Cloud Config documentation is `false`, so it must be explicitly enabled if you want the server to clean up these local branches automatically.

Configuration example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          delete-untracked-branches: true
```

When a fetch detects that a remote-tracking ref has been deleted, Config Server deletes the corresponding local branch from the working copy. This local branch deletion is performed forcibly because the server's working copy is a read-serving copy for configuration, not a place where developers store uncommitted work.

Important points:

- This property deletes branches in Config Server's local clone.
- It does not delete branches on the Git server.
- It does not replace the workflow of merging and deleting branches on the remote.
- It is not a command to purge the entire cache directory or delete all Git objects.
- It does not automatically delete old tags.

Enable the property on the actual Git backend in use and verify behavior with your project's Spring Cloud Config version. With multi-repository setups, verify that all targeted repositories apply the desired policy.

## 4. When does Config Server detect that a branch was deleted?

Config Server only learns that a remote branch was deleted after a fetch updates from the remote. The `delete-untracked-branches` property dictates how local branches are handled after a fetch detects deleted refs; it does not trigger an immediate fetch on its own.

Fetch frequency can be controlled via `spring.cloud.config.server.git.refresh-rate`, in seconds:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          delete-untracked-branches: true
          refresh-rate: 0
```

According to Spring Cloud Config documentation:

- `refresh-rate: 0` (default) causes the server to fetch configuration data from Git on every request.
- Positive values throttle fetching by a time interval in seconds; remote changes may only be detected on the next refresh.
- Negative values disable refreshing; in that case the server will not automatically detect newly deleted branches through normal fetching.

For example, if `refresh-rate: 60` is set, a recently deleted remote branch may remain in the local cache until the next fetch. If set to a negative value, do not expect `delete-untracked-branches` to automatically clean up deleted branches that the server has not re-fetched.

When choosing a refresh rate, balance configuration freshness against Git access frequency, latency, and backend resilience. The branch cleanup policy only takes effect after the server observes the remote change.

## 5. Cleaning remote-tracking refs in standard Git clones

Developers also commonly keep their own local clones. In those clones, after a branch is deleted on the Git server, remote-tracking refs such as `origin/feature/old-config` can remain until fetching with prune.

Inspect currently known branches:

```bash
git branch -a
git branch -vv
```

Preview which remote-tracking refs would be removed:

```bash
git remote prune --dry-run origin
```

Fetch and prune stale remote-tracking refs:

```bash
git fetch --prune origin
```

Or prune without fetching new changes:

```bash
git remote prune origin
```

`git fetch --prune origin` updates information from the remote and deletes remote-tracking refs that no longer correspond to refs on the remote per the refspec. `git remote prune origin` performs only the prune. These commands run on the clone the developer is operating on; they do not directly clean Config Server's internal working copy.

If you need to delete a merged local branch in a developer's clone, you can use:

```bash
git branch -d feature/old-config
```

`-d` refuses to delete a branch not yet merged into its upstream or appropriate HEAD. `-D` bypasses that check and can discard unintegrated work; use it only after verifying the branch holds no data worth keeping.

## 6. Deleting a branch on the remote and updating Config Server

Deleting a branch on the Git server is typically performed after the pull request has merged and the team confirms no clients still need that label.

You can delete a remote branch with the Git CLI:

```bash
git push origin --delete feature/old-config
```

Or use the Git provider's UI to delete the branch after merging. Afterward:

1. Confirm the branch has disappeared from the remote branches list.
2. Wait for Config Server's next fetch or execute an approved refresh/restart procedure.
3. Inspect logs to confirm the server detected the deleted ref and cleaned up the corresponding local branch when `delete-untracked-branches` is enabled.
4. Call the Config Server endpoint with the old label to verify the server no longer returns configuration from the stale local branch.
5. Identify clients still using that label and migrate them to a supported label.

Do not delete a branch solely because a pull request has merged if the branch is still used by any client as a label or fallback branch. Deleting remote branches and cleaning Config Server local branches should belong to the same change management workflow.

## 7. Old tags need a separate policy

Both tags and branches can serve as labels, yet `delete-untracked-branches` only cleans up local branches whose corresponding remote-tracking branch has been deleted. Do not expect this property to clean up old tags.

Tags are commonly used to pin production configuration or mark releases. Therefore, tag retention policies should be more cautious than temporary branch cleanup policies:

- Retain tags for releases still deployed.
- Retain tags for the duration required by rollback or auditing windows.
- Delete a tag only after confirming no clients or pipelines still reference it.
- Protect release tags from being moved or overwritten.
- Record the corresponding commit SHA so released contents remain traceable.

In developer clones, normal `git fetch --prune` does not automatically delete tags fetched via auto-follow. `--prune-tags` can delete local tags absent from the remote if the refspec permits; use this option carefully because local tags may have been created from another source or for separate purposes.

If you need to delete a tag, first confirm no release still references it. Example:

```bash
git tag -d config-v1.4.0
git push origin :refs/tags/config-v1.4.0
```

The first command deletes the tag in the current clone; the second deletes the tag on the remote. Deleting a remote tag does not mean every Config Server clone or cache immediately deletes its local tag. Verify backend behavior and tag retention workflows against your deployed version.

## 8. Distinguishing delete-untracked-branches from force-pull

These two properties solve two different problems:

| Property | Effect | Not meant for |
|---|---|---|
| `delete-untracked-branches` | Deletes local branches when a fetch detects the corresponding branch has been deleted on the remote. | Deleting remote branches, deleting tags, or resetting all local file modifications. |
| `force-pull` | Forces the local working copy back to the remote state when the local copy is detected as dirty/diverged per Config Server's mechanism. | Replacing branch pruning or tag deletion policies. |

`force-pull` can discard local changes in the working copy. In Config Server, the working copy should be treated as a read-only cache, yet you should still investigate what made it dirty before enabling force mode. Do not enable `force-pull` merely to deal with stale branches; use the dedicated `delete-untracked-branches` property for that purpose.

## 9. Safe branch cleanup workflow

A sound workflow for a configuration repository can include:

1. **Inventory active labels**: identify application, profile, label, and revision of deployed clients.
2. **Check branch consumers**: confirm the branch is no longer referenced by clients, pipelines, staging environments, or rollback procedures.
3. **Merge and review**: ensure content worth keeping has been merged into the main branch or a release tag.
4. **Delete remote branch**: use pull requests or repository admin permissions per team procedure.
5. **Sync Config Server**: ensure the server fetches the remote and enable `delete-untracked-branches` if automatic local branch cleanup is desired.
6. **Verify**: call the endpoint with the old label and the new label; check that the server no longer serves stale configuration.
7. **Track clients**: find clients still sending the old label via logs, metrics, or deployment metadata; update them per plan.
8. **Audit trail**: record the deleted branch, final commit, timestamp, approver, and replacement label.

Before cleaning up a shared branch, confirm all services have migrated to replacement labels. If a service still uses the old branch, its requests may fail after the local branch is cleaned up.

## 10. Sample configuration for environments with many temporary branches

For a remote Git repository, configuration can enable local branch cleanup and choose an appropriate fetch frequency:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: main
          basedir: ${CONFIG_GIT_BASEDIR:/var/cache/config-server}
          delete-untracked-branches: true
          refresh-rate: 0
```

In this example, Config Server fetches on request and deletes local branches when a fetch confirms the corresponding branch was deleted on the remote. If the repository changes infrequently and receives heavy traffic, you can pick a positive `refresh-rate` to reduce fetch frequency; in exchange, detecting deleted branches will also take longer.

With multiple repositories routed by application pattern, test each repository individually. Confirm each repository has appropriate credentials, default label, refresh behavior, and branch cleanup policy. Do not assume setting a property at the root level produces identical behavior across all per-repository overrides if your project version or setup binds them separately.

## 11. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Branch deleted on remote but Config Server still serves config | Local branch still exists in working copy; `delete-untracked-branches` is disabled or server has not fetched. | Enable the property, check `refresh-rate`, and verify a fetch detected the ref deletion. |
| Client uses fallback label list yet still gets old branch | The first label still exists as a stale local branch, so the server does not fall through to the next label. | Clean up the local branch, then retest the request with the full label list. |
| `delete-untracked-branches` enabled but branch persists | No new fetch occurred, refresh is disabled, or Git backend cannot reach remote. | Check refresh rate, fetch logs, network, and Git permissions. |
| Local branch on developer machine still appears after remote deletion | Developer clone has not pruned remote-tracking refs or dedicated local branch remains. | Run `git fetch --prune origin`, then inspect and delete merged local branches. |
| Old tag can still be used as a label | The property only cleans up local branches, not tags. | Apply a separate tag retention/deletion policy and verify clients no longer reference it. |
| Configuration changed after enabling `force-pull` | Working copy had local modifications that were reset to remote. | Enable `force-pull` only when impact is understood and address what made the cache dirty. |
| Client fails to fetch config after branch cleanup | Client still requests the deleted label and has no valid fallback label. | Update client to an existing branch/tag and redeploy per plan. |

When investigating, determine whether the branch still exists on the remote, when Config Server last fetched, whether the local branch still exists, which label clients are sending, and whether replacement tags/revisions are valid.

## 12. Hands-on exercise

### Step 1: Create a test branch

Create branch `feature/temporary-config` in the configuration repository, add an easily recognizable value, and request Config Server to return configuration for this label.

**Expected outcome:** confirm Config Server fetched and checked out the branch as a local branch in its working copy.

### Step 2: Delete the branch on the remote

Merge any content to keep, then delete `feature/temporary-config` from the remote. Leave `delete-untracked-branches` disabled and call the endpoint again using the old label.

**Expected outcome:** observe the risk that the stale local branch can still be served after the remote branch is deleted.

### Step 3: Enable local branch cleanup

Configure `spring.cloud.config.server.git.delete-untracked-branches: true`, ensure Config Server performs a fetch, and call the endpoint again.

**Expected outcome:** verify the corresponding local branch is cleaned up and the deleted label is no longer served from stale cache.

### Step 4: Test refresh rate

Test `refresh-rate: 0`, a positive value, and a negative value in a test environment. Observe when Config Server detects the deleted branch.

**Expected outcome:** explain why the branch cleanup property depends on a fetch occurring.

### Step 5: Distinguish branches and tags

Create a release tag and use the tag as a label. Delete another branch, enable `delete-untracked-branches`, and verify the tag still exists. Establish a separate tag retention policy.

**Expected outcome:** do not confuse local branch cleanup with deleting tags or purging Git objects.

## 13. Self-check

1. Why does deleting a remote branch not necessarily make Config Server stop serving that branch immediately?
2. How do remote branches, remote-tracking refs, and local branches differ?
3. What does `spring.cloud.config.server.git.delete-untracked-branches` do and what is its default value?
4. Why does `delete-untracked-branches` only take effect after Config Server fetches from the remote?
5. How do zero, positive, and negative values of `refresh-rate` affect detecting deleted branches?
6. Why does running `git fetch --prune` on a developer machine not directly clean Config Server's cache?
7. Why do tags require a separate retention policy?
8. How does `force-pull` differ from `delete-untracked-branches`?
9. What must be verified before deleting a configuration branch used as a label?

## References

- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html): `deleteUntrackedBranches`, `refreshRate`, `force-pull`, and Git backend behavior.
- [Git – git-fetch](https://git-scm.com/docs/git-fetch): updating refs and rules for pruning remote-tracking refs/tags.
- [Git – git-remote](https://git-scm.com/docs/git-remote): `git remote prune` command and managing remotes.
