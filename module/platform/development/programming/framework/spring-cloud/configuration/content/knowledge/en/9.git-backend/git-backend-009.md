# Handling Modified Git Clones and the `force-pull` Option

Spring Cloud Config Server uses a local Git clone to read configuration files from a remote repository. When this clone is modified outside of Config Server's normal workflow, the working tree state can become *dirty*. Those modifications can cause updates from the remote to fail or prevent the server from retrieving the desired configuration version.

The `spring.cloud.config.server.git.force-pull` property allows Config Server to force its local clone back into sync with the remote repository when a modified working tree is detected. This option is destructive for changes that exist only inside the server's clone: local edits can be discarded. Therefore, you must understand the primary source of truth, what makes a clone dirty, and the scope of this option before enabling it.

## Learning objectives

After this lesson, you will be able to:

- Explain the role of the local Git clone in Config Server.
- Recognize a dirty working tree state and its common causes.
- Inspect the clone, remote, branch, and local changes to find the root cause.
- Configure `spring.cloud.config.server.git.force-pull` at the Git backend level or for a specific repository.
- Distinguish `force-pull` from fetch, `refresh-rate`, manual pull, and force-push.
- Assess risks, choose a recovery approach, and verify Config Server is serving the expected commit.

## How does Config Server work with the Git clone?

When configured with a Git backend, Config Server clones the remote repository into a local directory. This directory is typically specified by `spring.cloud.config.server.git.basedir`; if not explicitly configured, the server uses a framework-managed default location. From the clone, the server reads files by application, profile, label, and `search-paths` to build responses for clients.

```mermaid
flowchart TD
    R[Git remote repository] -->|clone / fetch| L[Config Server local clone]
    L --> W[Working tree and local branches]
    W --> E[Config Server reads files by application/profile/label]
    E --> C[Config Client receives property sources]
    X[Out-of-band edit in local clone] --> W
    W --> D{Working tree dirty?}
    D -->|No| U[Sync from remote per policy]
    D -->|Yes, force-pull=false| F[Pull may fail]
    D -->|Yes, force-pull=true| H[Force sync, discard local changes]
```

The Git remote is the configuration source managed and reviewed by the team. The clone on Config Server is a working copy/cache for reading the repository. Never edit files directly inside the clone directory to change configuration; changes must be committed to the remote following repository governance workflows.

## What is a dirty working tree?

A working tree is considered dirty when there are uncommitted local changes or file states differing from the checked-out commit. Examples:

- An operator opens a file inside the clone directory and edits a timeout value directly.
- A deployment script writes or generates files inside the repository directory.
- Another process shares the clone directory and alters contents while Config Server is running.
- A previous check or recovery step leaves behind modified, deleted, or untracked files.
- File permissions, line endings, or sync tools alter file contents unexpectedly.

When Config Server needs to update from the remote, local modifications can conflict with new content. JGit may refuse to pull/checkout because the working tree is not clean. In that case, Config Server logs typically indicate that the local repository has changes or cannot update the branch/commit.

A dirty working tree differs from the remote simply having new commits. The remote may be completely healthy, while the local clone is in an unsuitable state to sync. Also distinguish a local branch that no longer exists on the remote from modified local files; these are two distinct scenarios and may require different settings.

## Diagnosing before enabling force-pull

First, identify the exact clone directory Config Server is using. If `basedir` is configured, inspect that exact path; if running in a container, inspect inside the container or volume belonging to the failing instance.

The following read-only Git commands inspect status and help identify the cause:

```bash
git -C /var/lib/config-server/git/platform-config status --short
git -C /var/lib/config-server/git/platform-config status --branch
git -C /var/lib/config-server/git/platform-config diff
git -C /var/lib/config-server/git/platform-config remote -v
git -C /var/lib/config-server/git/platform-config log -5 --oneline --decorate
```

Meaning:

- `status --short` lists modified, deleted, or untracked files.
- `status --branch` shows the current branch and upstream tracking status if set.
- `diff` reveals uncommitted changes in the working tree.
- `remote -v` confirms which remote address the clone points to.
- `log` shows the current commit and recent history.

Do not share outputs that may contain sensitive details in remote URLs, internal names, or paths. If credentials were ever embedded directly in a remote URL, migrate to a secure authentication mechanism and treat those credentials as potentially compromised.

Once changes are identified, ask: are the local changes legitimate edits that must be kept? If yes, save them and submit the changes to the source repository through the review workflow. If the changes are merely stray artifacts or accidental edits, you can restore the clone to match the remote state. Do not enable `force-pull` just to mask an error you do not yet understand.

## Configuring `spring.cloud.config.server.git.force-pull`

This property is declared in Config Server's configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          basedir: /var/lib/config-server/git/platform-config
          clone-on-start: true
          force-pull: true
```

`force-pull: true` instructs the Git backend to force-sync the clone when local changes are detected that block a pull operation. Local modifications absent from the remote may be discarded so the clone returns to the state fetched from the remote. Therefore, enable it only when the Git remote is genuinely the source of truth and all valid changes are committed there.

The default value of `force-pull` is `false`. Under the default, Config Server does not silently discard local changes; if a dirty working tree blocks updating, the sync operation may fail and require operator intervention.

### Enabling for a specific repository

If Config Server serves multiple repositories, you can set the option per repository under `spring.cloud.config.server.git.repos`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          repos:
            commerce:
              pattern:
                - order-service
                - cart-service
              uri: https://git.example.com/commerce/config.git
              default-label: main
              force-pull: true
            warehouse:
              pattern:
                - inventory-service
              uri: https://git.example.com/warehouse/config.git
              default-label: main
              force-pull: false
```

In this example, the policy is configured per repository. Property structure and precedence between global Git settings and per-repository settings should be verified against your Spring Cloud Config version. After making changes, verify via logs and APIs for each application to confirm the intended repository is selected.

Avoid enabling `force-pull` across all repositories if only one backend has an issue. Scope it to actual need and review write permissions on each instance's clone directory.

## What does force-pull affect?

`force-pull` affects only the local Git clone managed by Config Server. It is not a command sent to the Git server and does not alter remote repository history.

| Action | Does `force-pull` perform it? |
|---|---|
| Force Config Server's clone to sync when the local working tree is dirty | Yes, per the Git backend mechanism of the running version |
| Commit local changes to the remote | No |
| Force-push or rewrite branch history on the remote | No |
| Modify working trees in developer repositories | No |
| Automatically fix configuration files on the Git remote | No |
| Automatically ensure all Config Clients have refreshed configuration | No |

The key point to remember is that changes existing only in Config Server's clone directory are not durable configuration storage. If legitimate edits exist there, move them back to the source repository before enabling a mechanism that can discard local changes.

## Distinguishing force-pull, refresh-rate, and client refresh

The properties and operations below solve different problems:

| Mechanism | Role |
|---|---|
| `force-pull` | Handles a dirty local clone that prevents the Git backend from syncing normally |
| `refresh-rate` | Controls how long Config Server waits between remote update checks; `0` typically means checking on every request, depending on backend/version |
| `clone-on-start` | Instructs Config Server to clone the repository at startup to catch connection errors early |
| Client refresh / restart | Causes running applications to fetch or apply new configuration per client-supported mechanisms |
| Spring Cloud Bus | Broadcasts refresh notifications to multiple instances when Bus and a broker are integrated |

Example configuration you can declare:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          refresh-rate: 0
          force-pull: true
```

`refresh-rate` does not replace `force-pull`: checking the remote frequently does not resolve a dirty working tree on its own. Conversely, enabling `force-pull` does not force Config Server to fetch the remote on every request. Clients can also continue using previously loaded configuration until refreshed or restarted by design.

## Risks of enabling force-pull

`force-pull` can wipe out uncommitted edits in the clone. This behavior is appropriate when the clone is purely a recreatable cache, yet dangerous if anyone uses this directory as an editing space or to store other data.

Risks to evaluate:

- **Loss of local edits:** uncommitted changes inside the clone can be discarded.
- **Masking broken workflows:** scripts or operators continue modifying the clone; `force-pull` makes the process violation harder to notice.
- **Cross-instance interference:** multiple processes sharing one `basedir` can cause conflicts, locks, or inconsistent states.
- **Harder traceability:** without recording commits/branches and sync logs, it is hard to determine which version an instance read.
- **Does not solve remote errors:** wrong URIs, expired credentials, missing branches, DNS failures, or TLS errors still require separate resolution.

Therefore, treat the local clone as recreatable data, set proper directory permissions, prevent other jobs from writing there, and avoid sharing one working directory across independent Config Server instances.

## Safe recovery procedure

When Config Server reports errors due to a dirty local repository, proceed in order:

1. **Identify the instance and basedir:** collect the logs, `basedir` config, and clone directory of the failing instance.
2. **Inspect state:** use `git status`, `git diff`, `git remote -v`, and `git log` to see which files changed, which branch is checked out, and which remote is configured.
3. **Preserve needed changes:** if valid edits exist, save the diff or move the content into a separate working branch; review and commit/push via the repository workflow. Never rely on the server's clone as sole storage.
4. **Restore the clone:** if changes need not be kept, use operational procedures to recreate the clone or enable `force-pull` within an evaluated scope. When operating manually, stop the instance or isolate the directory to avoid concurrent server access.
5. **Verify the remote:** check the URL, read permissions, branch/label, and network reachability from the exact server runtime environment.
6. **Restart or re-query:** confirm the server syncs cleanly and the API returns the expected commit and property sources.
7. **Follow up on clients:** perform refresh/restart per policy so applications pick up and apply the new configuration.

If manually recreating the clone is needed, operate strictly on Config Server's verified `basedir`. Back up or move the old directory if needed for investigation, then let the server re-clone from the remote. Never accidentally delete the source repository, a developer's working directory, or a shared volume holding other data.

## Testing force-pull in a test environment

Before enabling in production, test using an isolated repository and Config Server:

1. Create a test repository containing one configuration file and a default branch.
2. Start Config Server with a dedicated `basedir` and confirm the API returns the initial content.
3. Modify a file directly inside the local clone to create a dirty working tree; do not edit the remote.
4. Create a new commit on the remote to simulate a legitimate configuration change.
5. With `force-pull: false`, observe logs and sync behavior when the working tree is dirty.
6. Enable `force-pull: true`, restart or trigger a query as supported by the backend, then verify the local clone synced with the remote.
7. Verify the API returns the new content and expected commit/label; confirm the local edit is no longer served.

Do not use a production repository to intentionally induce dirty states during testing. Testing should verify both expected sync behavior and the risk of losing local modifications.

## Monitoring and preventing dirty states

To prevent recurring incidents:

- Grant write permission on `basedir` only to the Config Server service account and authorized administrators.
- Do not run scripts that modify content or generate files inside the clone directory.
- Use a separate `basedir` per instance; avoid having multiple processes operate on one working tree.
- Log repository, branch/label, commit, and fetch timestamp where appropriate.
- Monitor clone/fetch/pull errors, API latency, retry counts, and Git backend status.
- Use a secret manager or secure credential mechanism for HTTPS/SSH; avoid credentials in remote URLs or logs.
- Govern changes through pull requests, reviews, YAML validation, and secret scanning before merge.
- Periodically review storage and clone cleanup policies under controlled procedures.

If the remote has a new commit yet Config Server continues returning old configuration, check the label, `refresh-rate`, commit returned by the API, and client refresh policies. Do not assume every case of stale configuration is caused by a dirty working tree or requires enabling `force-pull`.

## Conclusion

`spring.cloud.config.server.git.force-pull` helps Config Server recover from a dirty local clone by forcing synchronization back to the remote Git repository. This option fits when the remote is the single source of truth and the clone is strictly a recreatable cache. It can discard uncommitted local changes, so diagnose repository state and preserve any needed content before enabling it.

Combine `force-pull` with a dedicated `basedir` per instance, strict directory permissions, Git-based change workflows, and post-sync commit/label verification. Remember to distinguish Config Server updating its clone from Config Clients refreshing running configuration; those are two separate operational steps.
