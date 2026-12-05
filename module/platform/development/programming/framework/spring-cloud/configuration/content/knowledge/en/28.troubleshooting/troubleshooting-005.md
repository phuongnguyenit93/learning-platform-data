# Configuration Not Updating Due to Git Local Copy or `refresh-rate` Interval

When a change has already been merged into Git yet the application still reads the old value, the cause may lie in one of three places: Config Server has not fetched the Git remote yet, Config Server's local Git working copy has not switched to the new revision, or Config Client has not reloaded and reapplied its Environment. Calling the refresh endpoint on the client alone does not guarantee Config Server has pulled the latest commit from the remote.

Spring Cloud Config Server uses a local working copy as a cache for the Git backend. The `spring.cloud.config.server.git.refresh-rate` property controls how often the server checks the remote for updates. If the server is holding an older copy, the Git remote is temporarily unreachable, or the client requests the wrong label, the server can still return stale configuration even when the request succeeds.

This lesson explains how to distinguish those scenarios, inspect revisions at each stage, handle a drifted working copy, configure `refresh-rate`, and set up webhooks for faster updates after commits. You will also learn when to refresh clients, when to refresh the Git repository, and how to avoid losing configuration when Config Server restarts.

After this lesson, you will be able to:

- Trace a commit from the Git remote to Config Server and Config Client.
- Explain local clones, working copies, and the `refresh-rate` cache.
- Distinguish between a `refresh-rate` of `0`, a positive value, and a negative value.
- Recognize when Config Server is serving an old revision during a Git remote outage.
- Check the requested application, profile, label, and branch.
- Safely handle a dirty local working copy using `force-pull`.
- Detect deleted branches that still linger in the local clone.
- Use the `/monitor` webhook to shorten `refresh-rate` wait times.
- Distinguish refresh notifications from Git fetch operations.
- Reconcile revisions across all Config Server replicas and clients.

## 1. Path From Commit to Application Value

A configuration change goes through several steps before appearing in the application:

1. A developer or pipeline commits and pushes the change to the Git remote.
2. Config Server receives a configuration request for an application, profile, and label.
3. The Git backend checks the local working copy and decides whether to fetch from the remote.
4. Config Server reads the matching files, builds an Environment, and returns it to the client.
5. Config Client reloads property sources.
6. Refreshable beans are rebound or recreated according to Spring Cloud's mechanism.

~~~mermaid
sequenceDiagram
    participant Dev as Developer / CI
    participant Git as Git remote
    participant Server as Config Server
    participant Local as Local Git working copy
    participant Client as Config Client
    participant Bean as Application bean

    Dev->>Git: Commit + push revision R2
    Client->>Server: GET /order-service/prod/main
    Server->>Local: Check refresh-rate and working copy
    alt Time to fetch
        Local->>Git: Fetch remote
        Git-->>Local: Revision R2
        Local->>Local: Checkout / update branch
    else Not yet time to fetch
        Note over Local,Git: Continue using revision R1
    end
    Local-->>Server: Property files + revision
    Server-->>Client: Environment
    Client->>Bean: Refresh / rebind
~~~

A common point of confusion is that client refresh and server fetch are two separate operations:

- `POST /actuator/refresh` tells Config Client to re-fetch configuration from Config Server and refresh supported components.
- `POST /actuator/busrefresh` sends a refresh request to clients over Spring Cloud Bus.
- Git fetch is an operation between Config Server and the Git remote, governed by the repository's refresh policy.
- The `/monitor` webhook can expire the `refresh-rate` window for the matching repository, then notify applications to refresh.

If Config Server is still holding revision R1, a successful client refresh will still receive R1. Therefore, verify the revision at the server before investigating beans on the client.

## 2. Config Server Uses a Local Working Copy

With a Git backend, Config Server clones the repository from the remote to the filesystem and reads configuration from that local copy. The local working copy is a cache managed by each Config Server instance; it prevents the server from reading files directly over the Git protocol on every operation.

An exception is a Git URI with the `file:` prefix. With that URI scheme, Config Server operates directly on the local repository and does not create a separate clone. When deploying multiple Config Server replicas, ensure they access the intended shared repository on the filesystem; assumptions about per-instance local clones do not apply to `file:` configurations.

By default, Config Server clones the repository on the first configuration request (lazy clone), rather than cloning at startup. This has two consequences:

- Config Server can start up even if the Git URI is wrong or the Git remote is unreachable. The error only surfaces when the first request needs the repository.
- After a successful clone, the server can keep serving data from the local working copy if the Git remote temporarily loses connectivity.

You can enable `clone-on-start`:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          clone-on-start: true
~~~

When multiple repositories are selected by patterns, you can set `clone-on-start` individually on repositories that require early verification. When enabled, Config Server clones the repository during startup and fails fast if the configuration source is invalid or unreachable.

`clone-on-start` catches errors early; it does not automatically guarantee that every subsequent fetch will succeed or that all replicas hold the same revision.

## 3. Understand `refresh-rate` Properly

`spring.cloud.config.server.git.refresh-rate` is specified in seconds and controls how often Config Server fetches updates from the Git remote.

| Value | Behavior |
|---|---|
| `0` (default) | Fetches updates from Git on every matching configuration request |
| Positive number, e.g. `60` | Fetches only if the minimum interval since the last refresh has elapsed |
| Negative number | Does not refresh the repository from the remote |

Example:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          refresh-rate: 60
~~~

With a value of `60`, if Config Server just fetched the repository, subsequent requests within 60 seconds can continue reading the current local working copy. Once the interval has passed, a subsequent configuration request can trigger a new fetch.

A positive `refresh-rate` reduces Git access frequency when many clients start up together or poll configuration repeatedly. In exchange, new commits may not appear in the local working copy until the next fetch.

A negative value disables refreshing from the remote. Webhooks can still send refresh notifications to clients, but cannot force the repository to fetch while a negative `refresh-rate` keeps fetching disabled. If you want webhooks to shorten the wait window, use `refresh-rate` `0` or an appropriate positive number.

### Example With a 60-Second `refresh-rate`

Suppose Config Server fetches commit R10 at 10:00:00, and the Git remote receives commit R11 at 10:00:15.

- Client calls Config Server at 10:00:20: the server may return R10 because the `refresh-rate` window has not expired.
- Client calls again at 10:00:45: the server may still return R10.
- The first request after the interval expires can trigger a fetch and receive R11.
- Subsequent clients read the updated local working copy.

This is a minimum interval between request-driven refreshes, not a guarantee that a background scheduler fetches every exact second. Observe actual fetch timestamps and revisions rather than looking only at configuration values.

## 4. Why HTTP 200 Can Still Return Stale Configuration

If the Git remote loses connectivity after Config Server has already cloned the repository successfully, the server can still serve files from its local working copy. Clients receive a valid HTTP response, yet the content may belong to the last successfully fetched revision.

With a positive `refresh-rate`, fetch attempts while the remote is unavailable may fail without failing the current request. The local working copy retains the old revision. Only when the Git remote recovers can the next fetch update the copy.

Distinguish between these situations:

| Config Server State | Git Remote | Possible Outcome |
|---|---|---|
| Already cloned | Temporarily unreachable | Server continues serving data from the local working copy |
| No local clone yet | Unreachable | Configuration requests fail because the server cannot clone the repository |
| Cloned, positive `refresh-rate` | Remote has a new commit, next fetch not due yet | Server returns the old revision |
| Cloned, negative `refresh-rate` | Remote has a new commit | Server continues using the old copy until another operational action is taken |
| Cloned, remote recovers | Next request reaches fetch window | Server can update the local working copy |

If Config Server has no local copy and the Git remote is down, the server returns an error. In that situation, Config Client usually keeps its existing configuration because it did not receive a new Environment. Do not delete local clones or restart all Config Server instances simultaneously while the Git remote is failing if applications still need to fetch configuration.

## 5. Check Which Revision the Server Is Serving

When stale configuration is suspected, inspect the Config Server endpoint directly instead of only observing values in the application.

Example:

~~~bash
curl -sS http://localhost:8888/order-service/prod/main
~~~

The Environment response may include:

- `name`: requested application.
- `profiles`: applied profiles.
- `label`: requested label.
- `version`: repository revision when provided by the backend.
- `propertySources`: loaded property sources and values.

Abbreviated example:

~~~json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "main",
  "version": "8f31c42",
  "propertySources": [
    {
      "name": "https://git.example.internal/platform/config-repo.git/order-service-prod.yml",
      "source": {
        "feature.limit": 200
      }
    }
  ]
}
~~~

Compare `version` with the commit SHA the pipeline just pushed. If the server returns an old revision, the problem lies in the repository/label/fetch or the replica handling the request. If the server returns the new revision while the application still uses the old value, proceed to inspect client refresh and property precedence.

Do not expose config endpoints publicly just for debugging. Responses may contain sensitive data; use authentication, management networks, and mask secrets when saving verification outputs.

## 6. Check Application, Profile, and Label

Configuration in the right commit can still be absent if the client requests the wrong context.

Config Server resolves the repository using three parameters:

- `application`: usually taken from the client's `spring.application.name`.
- `profile`: taken from `spring.profiles.active`.
- `label`: Git label such as branch, tag, or commit ID.

Client example:

~~~yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  cloud:
    config:
      label: main
~~~

Check that the actual request is `order-service/prod/main`. A client still running the `staging` profile will not read `order-service-prod.yml` automatically.

The Git backend defaults to label `main`. If the `main` branch is not found, Config Server may try the `master` branch. You can disable this fallback with `spring.cloud.config.server.git.try-master-branch=false` to prevent the server from silently reading an unexpected branch.

If a branch or tag contains `/`, the label in the URL must encode the slash as `(_)`. For example, branch `release/2026` is represented in the URL as `release(_)2026`.

Also verify:

- Whether the branch/tag/commit exists on the remote.
- Whether the client is pinning an old commit SHA or tag in `spring.cloud.config.label`.
- Whether the Git backend selects a different repository via `repos` and application/profile patterns.
- Whether `search-paths` points to the directory containing the config files.
- Whether files follow expected names such as `application.yml`, `order-service.yml`, `application-prod.yml`, or `order-service-prod.yml`.
- Which profile has higher precedence when multiple profiles are active.

A multi-label request can fail on one label and fail the entire request. If using multiple labels for fallback, verify `continue-on-multiple-label-failure` behavior for the version and backend in use.

## 7. Branch Deleted on Remote but Still Present in Local Clone

Config Server may retain checked-out branches in its local clone. When a branch is deleted on the Git remote, that local branch may still exist and continue to be served if requested by the old label.

By default, `deleteUntrackedBranches` is `false`. Consequently, a branch deleted on the remote can remain in the local repository until the server restarts or branch cleanup is enabled.

If you need local branches synchronized with the remote, you can configure:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          delete-untracked-branches: true
~~~

This property tells Config Server to delete local branches no longer tracked by the remote during fetch. Think carefully before enabling it, especially if release workflows still reference temporary or intentionally deleted branches.

If a client requests a deleted label, check both the remote and the local working copy. Do not conclude the branch still exists on the Git remote merely because Config Server still returns data for that label.

## 8. Local Working Copy Is Dirty or Drifted From Remote

Config Server requires the local working copy to be in a state that can be updated from the remote. If files inside the clone were edited manually, another process modified the directory, or a prior Git operation left conflicts, JGit may fail to pull new content.

`force-pull` can force Config Server to pull the remote state and reset a dirty local working copy:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          force-pull: true
~~~

`force-pull` destructively discards local changes: Config Server throws away local modifications and resets the working copy to match the remote on fetch. Enable it only when the local clone is treated as a disposable cache with no manual data to preserve.

Before enabling it, check:

- Who or which process modified the local clone.
- Whether any untracked or modified files exist in the working tree.
- Whether any operational scripts are using the same directory.
- Whether the local clone is treated as a temporary cache or holds data that must be preserved.
- Which specific repository entry needs `force-pull` when multiple Git repositories are configured.

Do not use `force-pull` to hide Git credential failures, network errors, or wrong labels. This property handles a dirty local copy; it does not make the Git remote any more available.

## 9. Inspect the Local Clone Storage Directory

Git and SVN working copies are stored on the filesystem. By default, Config Server may place them in the system temporary directory with the prefix `config-repo-`. The OS or temp cleanup jobs may delete this directory, causing Config Server to lose its local copy.

You can configure a stable directory:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          basedir: /var/lib/config-server/git
          clone-on-start: true
~~~

The directory must exist or be creatable by the process, and the user running Config Server needs appropriate read/write permissions. Do not place `basedir` inside a temporary directory that may be purged automatically.

In container environments:

- Verify whether the clone directory persists across restarts.
- Check volume mounts and filesystem ownership.
- Ensure every Config Server replica has a working copy consistent with the remote.
- Do not assume replica A fetching successfully means replica B has fetched.
- Track revisions and fetch timestamps per instance.
- If using ephemeral container storage, account for the fact that restarts create a fresh local clone and require Git remote connectivity.

Do not let multiple Config Server replicas write to the same mutable working directory unless a safe sharing design is in place. Each replica needs a copy it can update independently, or a repository architecture tailored to the deployment model.

## 10. Use Webhooks to Update Promptly After Commits

Spring Cloud Config Monitor can receive webhooks from Git providers. When you add the `spring-cloud-config-monitor` dependency and enable Spring Cloud Bus on Config Server, the `/monitor` endpoint is activated.

The webhook can do two things:

1. Identify applications potentially affected by the changed files.
2. If the payload matches a configured Git repository, expire that repository's `refresh-rate` window so the next configuration request fetches the new commit.

Config Server then publishes a `RefreshRemoteApplicationEvent` to the appropriate clients. The event does not carry the full config files; clients call Config Server to retrieve the new Environment.

~~~mermaid
sequenceDiagram
    participant Git as Git provider
    participant Monitor as Config Server /monitor
    participant Repo as Git repository cache
    participant Bus as Spring Cloud Bus
    participant Client as Config Client

    Git->>Monitor: Webhook after push
    Monitor->>Repo: Identify repository URL
    Monitor->>Repo: Expire refresh-rate window
    Monitor->>Bus: Publish refresh event
    Bus-->>Client: RefreshRemoteApplicationEvent
    Client->>Monitor: GET configuration from Config Server
    Monitor->>Repo: Fetch since refresh window expired
    Repo-->>Monitor: New revision
    Monitor-->>Client: New Environment
    Client->>Client: Rebind / refresh beans
~~~

For events to be delivered over the Bus, Spring Cloud Bus must be enabled on both Config Server and client applications. Without Bus, Config Monitor can use an HTTP notifier when a suitable `DiscoveryClient` is on the classpath; the notifier calls each instance's refresh endpoint.

### Webhook Must Match the Exact Repository

When a webhook payload contains a repository URL matching a configured repository, Config Server can expire that repository's `refresh-rate`. Matching is based on host and repository path; protocol, credentials, SSH username, and port are ignored during comparison.

If the webhook lacks a matching repository URL, Config Server can still send refresh notifications to applications without expiring the refresh interval. That means clients may receive the event, call Config Server, and still get the old copy if `refresh-rate` has not expired.

A manual `POST /monitor` with form body `path=order-service` can notify matching applications, but it has no repository URL to expire `refresh-rate`. Do not confuse broadcasting a refresh event with forcing a Git fetch.

### Securing the Webhook

Config Server supports webhook secret verification per provider. If no secret is configured for a provider, webhook requests from that provider are rejected. Configure the secret matching the signature mechanism of GitHub, GitLab, Bitbucket, Gitea, Gogs, or Gitee.

Do not disable webhook validation just to fix HTTP 403. Check the signature header, secret, raw request body, and system clock according to your provider's mechanism. Because `/monitor` can trigger wide-ranging refreshes, it must be secured.

## 11. Path Notifications, `ignored-paths`, and File Limits

By default, Config Monitor identifies affected applications from file paths in the webhook:

- File `order-service.properties` targets the `order-service` application.
- File `application.properties` can affect all applications.
- Path parsing logic can be customized with `PropertyPathNotificationExtractor`.

If the repository contains documentation, scripts, or files unrelated to configuration, ignore them with regex patterns:

~~~yaml
spring:
  cloud:
    config:
      server:
        monitor:
          ignored-paths:
            - "docs/.*"
            - "scripts/.*"
~~~

Each regex is matched against the full file path in the webhook. Ignored paths are not used to identify applications needing a refresh.

By default, Config Server processes at most 20 paths from a single notification. You can increase this limit:

~~~yaml
spring:
  cloud:
    config:
      server:
        monitor:
          max-paths: 50
~~~

If a push modifies more files than the limit, remaining paths are not processed and a warning is logged. When many config files are updated at once, inspect monitor logs and consider an appropriate `max-paths`.

## 12. Distinguish Refresh Endpoints

| Endpoint | Where it is called | Effect |
|---|---|---|
| `POST /actuator/refresh` | A Config Client | Reloads configuration from Config Server and refreshes supported components |
| `POST /actuator/busrefresh` | An application with Spring Cloud Bus | Broadcasts a refresh event to clients on the Bus |
| `POST /monitor` | Config Server | Receives change notifications from a Git provider or path notification |
| `GET /{application}/{profile}/{label}` | Config Server | Returns Environment for application/profile/label; Git fetch depends on repository state and `refresh-rate` |

Example refreshing one client:

~~~bash
curl -X POST http://order-service:8080/actuator/refresh
~~~

This command makes the client call Config Server again. If Config Server returns a stale local working copy, the client will still receive old configuration.

Example sending a path notification:

~~~bash
curl -X POST http://config-server:8888/monitor \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "path=order-service"
~~~

Path notifications can tell `order-service` to refresh, but do not expire the Git repository's `refresh-rate` because the request carries no repository URL. To fetch new commits immediately while a positive `refresh-rate` has not expired, prefer a provider webhook with a properly recognized repository URL or design a dedicated operational mechanism to refresh the repository cache.

## 13. Multiple Config Server Replicas Can Drift in Revision

Each Config Server replica may maintain its own local clone. When one replica fetches successfully while another hits a network error or has not reached its `refresh-rate` window, the load balancer may route clients to a server serving an older revision.

Example:

| Config Server | Local revision | Last fetch | Status |
|---|---|---|---|
| config-0 | `a81d201` | 10:05:12 | Up to date |
| config-1 | `9bc120a` | 09:58:41 | Stale |
| config-2 | `a81d201` | 10:05:10 | Up to date |

In this scenario, calling the endpoint multiple times may return different results depending on which replica handles each request. During investigation, call each replica directly or log instance IDs in responses/logs to identify which server served the data.

For each replica, track:

- Current revision of the local working copy.
- Timestamp of the most recent successful fetch.
- Most recent fetch error.
- Effective `refresh-rate`.
- Actual Git remote and label.
- Status of `basedir` and filesystem.
- Whether webhooks reach the right Config Server instance or are handled through a shared mechanism.

If using multiple repositories by application pattern, verify the request routes to the intended repository definition. One replica might be running different server configuration or patterns from the rest.

## 14. Step-by-Step Diagnostic Procedure

When an application has not picked up new configuration, follow this order.

### Step 1: Confirm the Commit on the Git Remote

Check the branch, tag, or commit pushed by the pipeline. Verify the file actually exists in the repository, in the right directory, with the right name and profile.

Do not look only at pipeline green status. Compare the commit SHA and file diff.

### Step 2: Confirm Config Client Requests the Right Context

Check:

- `spring.application.name`.
- `spring.profiles.active`.
- `spring.cloud.config.label`.
- Config Server URI.
- Branch/tag/commit represented by the label.

Call Config Server directly using the exact application/profile/label in use.

### Step 3: Compare Revision in Config Server Response

Read the `version` field if the backend returns it. Compare it against the expected commit SHA.

- If `version` is old: investigate local clone, `refresh-rate`, remote fetch, or label.
- If `version` is new: investigate client refresh and property binding.

### Step 4: Check `refresh-rate`

Inspect the actual running server configuration, not just the YAML file intended for deployment. Determine whether `refresh-rate` is `0`, positive, or negative. If positive, calculate time elapsed since the last refresh and verify whether any request arrived after the interval expired.

### Step 5: Check Git Remote Access

From the Config Server runtime environment, verify DNS, TLS, credentials, SSH host keys, firewalls, and repository read permissions. Inspect JGit/Config Server logs around the request timestamp.

If the remote is down while a local clone remains, the server may serve stale data. If no local clone exists, requests may error out.

### Step 6: Inspect the Local Working Copy

Verify `basedir` exists, the process has write access, the filesystem is not full, and the working tree is clean. Check local branches, remote tracking refs, and the HEAD commit.

If the working copy is dirty, identify why before using `force-pull`. If a branch was deleted remotely yet still exists locally, check `deleteUntrackedBranches`.

On the machine or container running Config Server, you can run these read-only commands once you identify the exact working copy directory:

~~~bash
git -C "<working-copy>" rev-parse HEAD
git -C "<working-copy>" status --short
git -C "<working-copy>" branch -avv
git -C "<working-copy>" remote -v
git ls-remote "<remote-url>" refs/heads/main
~~~

Compare the local commit from `rev-parse HEAD` with the remote commit from `ls-remote`. `status --short` helps reveal modified, untracked, or conflicted files that could block pulls. Use the exact Git identity Config Server uses when querying the remote; never embed tokens in URLs or leave credentials in shell history. The `<working-copy>` path depends on `basedir` and how Config Server creates clones, so determine it from actual runtime configuration.

### Step 7: Check Webhooks or Refresh Events

If using `/monitor`, check:

- `spring-cloud-config-monitor` dependency is present on Config Server.
- Bus is enabled on both Config Server and clients, or HTTP notifier has a `DiscoveryClient`.
- Webhook URL is right.
- Secret/signature is valid.
- Payload includes a repository URL matching the configured remote.
- Paths are not excluded by `ignored-paths`.
- Path count does not exceed `max-paths`.
- Logs confirm events are published and received by clients.

### Step 8: Confirm Client Applied the Update

If Config Server returns the new revision, call client refresh and inspect the response. Verify the new property source entered the Environment, refreshable beans use an appropriate rebind/refresh mechanism, and no higher-precedence local property source overrides the value.

## 15. Symptom and Cause Table

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Git remote has new commit but Config Server returns old `version` | Positive `refresh-rate` window has not elapsed or `refresh-rate` is negative | Check `refresh-rate` and fetch timestamps |
| Webhook sends event yet client still receives old config | Webhook does not match repository URL so `refresh-rate` is not expired | Check payload URL and monitor logs |
| `POST /monitor` succeeds yet no Git fetch occurs | Path notification only broadcasts; it does not expire `refresh-rate` | Use provider webhook with repository URL |
| Config Server returns 200 even though Git remote is down | Local working copy still exists | Compare `version` against expected commit |
| Config requests fail after Config Server restart | Lazy clone needs Git remote but remote is unavailable | Check `clone-on-start`, `basedir`, and Git connectivity |
| Some requests return new config, others return old config | Replicas hold local clones at different revisions | Call each replica directly and compare HEAD |
| Deleted branch still returns configuration | Old local branch remains in clone | Check `deleteUntrackedBranches` |
| No `main` branch exists yet server returns `master` data | Default branch fallback behavior | Check `default-label` and `try-master-branch` |
| Label containing slash is not found | URL did not encode slash with `(_)` rule | Check request label |
| Fetch fails to update working copy | Dirty local working tree or conflicts | Check Git status and `force-pull` |
| Config Server returns new version yet app stays old | Client did not refresh or bean does not support refresh | Check `/actuator/refresh`, property sources, and bean scope |
| Config Monitor does not receive webhooks | Wrong URL, signature, secret, or firewall | Check HTTP status, headers, and monitor logs |

## 16. Production Reference Configuration

The following example sets a 30-second refresh window, clones the repository at startup, and uses a stable `basedir`:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          basedir: /var/lib/config-server/git
          clone-on-start: true
          refresh-rate: 30
          default-label: main
          try-master-branch: false
          delete-untracked-branches: true
          timeout: 5
~~~

Options to weigh:

- `refresh-rate: 30`: reduces fetch frequency while introducing up to one interval of update delay without a valid webhook.
- `clone-on-start: true`: detects repository errors immediately at startup.
- `basedir`: avoids depending on the system temporary directory.
- `default-label`: defines the default branch explicitly.
- `try-master-branch: false`: avoids unintended fallback.
- `delete-untracked-branches: true`: prunes branches deleted from the remote during fetch.
- `timeout`: caps wait time when establishing Git connections.

Do not add `force-pull: true` by default unless you have confirmed the local working copy is purely a disposable cache. When enabled, local changes are discarded on fetch.

For webhooks, configure `spring-cloud-config-monitor`, Bus on both server and clients, and per-provider webhook secrets. Verify actual payloads include the repository URL so the refresh window expires.

## 17. Practice Simulating Stale Configuration Issues

Set up a staging environment with one Git repository, one Config Server, and one Config Client.

1. Create branch `main`, add `order-service-prod.yml` with `feature.limit: 100`, and push.
2. Start Config Server with `clone-on-start: true`, `refresh-rate: 60`, and a stable `basedir`.
3. Call `/order-service/prod/main`; record `version` and `feature.limit`.
4. Change the value to `200`, commit, and push to the Git remote.
5. Call Config Server immediately after committing. Inspect the local working copy and verify whether the response is still R1 or already R2.
6. Call again after the `refresh-rate` interval expires; verify the revision updates.
7. Try `POST /actuator/refresh` on the client before the server fetches the new commit; verify the client still receives the old value.
8. Configure a Git provider webhook, enable monitor and Bus on both server and client. Push R3 and verify the webhook expires `refresh-rate` and the client receives the refresh event.
9. Send a path-only notification to `/monitor`; observe that an event may be published without expiring the repository's refresh window.
10. Disconnect the Git remote after the local clone exists; verify the server continues returning the last revision.
11. Restart Config Server while the remote is still down; observe lazy clone behavior and request failures.
12. Introduce a manual change in the test local working copy; try fetching while dirty, then observe the effect of `force-pull`.
13. Delete a branch on the remote while still requesting that label; verify the local branch persists and test `delete-untracked-branches`.
14. Run two Config Server replicas; create a scenario where one replica fetches successfully and the other fails to fetch. Compare revisions per replica.

Record commit SHAs, local revisions, Config Server instances, `refresh-rate`, fetch timestamps, webhook status, event IDs, and client values. Mark each experiment complete only when you know exactly which stage produced the old or new value.

## 18. Production Checklist

- Confirm the Git remote has the expected commit and the branch/tag exists.
- Verify the client requests the exact application, profile, and label.
- Compare `version` in the Config Server response against the expected commit SHA.
- Know explicitly whether `refresh-rate` is `0`, positive, or negative.
- Monitor the local working copy of every Config Server replica.
- Use a stable `basedir` instead of relying on the system temporary directory.
- Enable `clone-on-start` for repositories requiring fail-fast behavior.
- Verify Git credentials, TLS/SSH host verification, and read permissions.
- Use `force-pull` only when the local clone is a disposable cache.
- Consider `delete-untracked-branches` if deleted remote branches linger in clones.
- Verify `default-label` and `main`/`master` fallback behavior.
- If using webhooks, verify repository URLs are matched and `refresh-rate` windows expire.
- Secure `/monitor` with webhook secrets.
- Verify `ignored-paths`, `max-paths`, and Bus/HTTP notifiers.
- Distinguish `POST` client refresh from server-side Git fetch.
- After the server returns the new revision, confirm the client loaded it and beans applied it.
- Do not delete local clones or restart all servers while the Git remote is down without a recovery plan.

## 19. Self-Check

1. Why can Config Server return HTTP 200 while the configuration still belongs to an older commit?
2. How do `refresh-rate` values of `0`, positive, and negative behave differently?
3. Why does `POST /actuator/refresh` not guarantee the Git remote has been fetched?
4. When the Git remote goes down after a successful clone, what data can Config Server continue serving?
5. What happens when Config Server restarts while the Git remote is down and the local clone is gone?
6. Which scenario does `force-pull` address and what data can it discard?
7. Why can a branch already deleted on the remote still be served when requested by its old label?
8. Which situation does `delete-untracked-branches` help resolve?
9. How does a webhook with a repository URL differ from a path-only notification with respect to `refresh-rate`?
10. Why can different Config Server replicas return different revisions?
11. How do you determine whether an application is requesting the wrong profile or label?
12. When Config Server returns the new revision yet the client still uses the old value, what should you check?

Run through the staging lab and record the outcome for each scenario. In particular, compare three states: the Git remote having the new commit, Config Server's local working copy being updated, and Config Client applying the new property. When these three checkpoints are verified independently, you can pinpoint exactly where configuration updates are stalling and pick the right remediation.

## References

- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Push Notifications and Spring Cloud Bus](https://docs.spring.io/spring-cloud-config/reference/server/push-notifications-and-bus.html)
- [Spring Cloud Config — Version Control Backend Filesystem Use](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/version-control-backend-filesystem-use.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Config — Health Indicator](https://docs.spring.io/spring-cloud-config/reference/server/health-indicator.html)
- [Spring Cloud Config — Client Refresh and Config Data](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
