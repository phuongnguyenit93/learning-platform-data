# Cloning on Startup vs. on First Request

In Spring Cloud Config Server with a Git backend, the server needs a local copy of the Git repository before reading files such as `application.yml`, `billing-api.yml`, or `billing-api-prod.yml`. A key question is **when that copy is obtained**: immediately when Config Server starts up or only when the first configuration read request arrives. The `spring.cloud.config.server.git.clone-on-start` property controls this behavior.

The decision about when to clone directly affects startup time, Git error detection capability, first-request latency, and how you evaluate whether a Config Server instance is genuinely ready to serve other Spring Boot applications.

## 1. Understanding the Git backend clone operation

When Config Server uses a remote Git repository, the Git backend typically maintains a **local working copy** to retrieve content. When the working directory does not yet contain a repository, the server must clone to fetch the data initially. Afterward, subsequent queries can use the existing copy and synchronize changes from the remote according to the configured update policy.

Distinguish three operations:

| Operation | Meaning | When relevant? |
| --- | --- | --- |
| **Clone** | Creates a local Git copy from the remote when no repository exists yet | On first access or during startup, depending on `clone-on-start` |
| **Fetch/refresh** | Checks and downloads new changes from the remote into an existing repository | Subsequent queries, depending on the sync policy |
| **Checkout/label selection** | Reads configuration at the requested branch, tag, or revision | When serving requests by application, profile, and label |

`clone-on-start` only controls when **the Git copy is initialized**. It is not an automatic push/pull switch on every call, nor does it push new configuration to running Config Clients on its own. To understand content updates after cloning, also review the server's fetch policy and client refresh mechanisms.

## 2. Default mode: clone on first request

If `clone-on-start` is not declared, the Git backend typically defaults to `false`. The server starts and sets up API-serving components, yet **does not immediately clone** a repository that lacks a local copy. The first Git access occurs when a configuration request arrives, or when an inspection component such as a health indicator actively accesses the repository.

Configuration example:

```yaml
server:
  port: 8888

spring:
  application:
    name: configuration-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: false
```

With an uncloned repository, the typical flow is:

1. Config Server starts, configuring web endpoints and the repository backend.
2. The server can begin accepting HTTP requests before it accesses Git itself to fetch configuration.
3. When a client calls `/billing-api/prod/main`, the Git backend performs the clone if needed.
4. The server reads the files corresponding to `billing-api`, profile `prod`, and label `main`, and returns an `Environment` with `propertySources`.
5. Subsequent requests use the existing local repository; syncing from the remote follows refresh settings.

The benefit is potentially shorter startup times, and application creation does not necessarily depend immediately on Git connectivity. However, the first request may be slower due to downloading the repository, and network, authentication, URL, or permission errors may only surface when a client actually requests configuration.

This is especially important when Config Clients require Config Server to start up. A Config Server that has just opened its HTTP port has not necessarily verified its ability to retrieve configuration; clients starting immediately afterward can still fail if the Git backend is unreachable.

## 3. Proactive mode: clone immediately on startup

Set `clone-on-start: true` to instruct the Git backend to initialize the repository when Config Server starts running:

```yaml
server:
  port: 8888

spring:
  application:
    name: configuration-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
```

For a repository without a local copy, the server attempts to clone during initialization. If the URI is invalid, credentials are rejected, or Git is unreachable, the problem is typically detected before the application reports startup success. Therefore, `clone-on-start: true` supports the *fail-fast* principle: exposing backend failures early, right when deploying Config Server.

In exchange, startup time depends on the network and repository size. A large Git repository, slow connection, or temporary Git server outage can slow down or fail startup. If many Config Server instances start simultaneously, concurrent clone requests can also create a load spike on the Git server.

A successful clone at startup **does not guarantee all labels, profiles, and application files are valid**. For example, the repository might have branch `main` but lack tag `release-2026`, so requests using that tag can still fail later. You still need to test queries representative of actual workloads separately.

## 4. Comparing the two options

| Criterion | `clone-on-start: false` | `clone-on-start: true` |
| --- | --- | --- |
| When Git copy is created if uncached | When the repository is first accessed | During Config Server startup |
| Startup time | Usually shorter | May increase with clone duration |
| First config request latency | Potentially high due to cloning | Usually lower once clone has finished |
| URI, network, or credential errors | May surface when a request or health check accesses Git | Usually surface immediately at startup |
| Ability to accept HTTP after startup | Does not yet prove Git is readable | Better grounded if the clone succeeded |
| Suitable cases | Quick experiments, config reading not immediately critical | Config Server serving many clients, needing early error detection before rollout |

These are operational tendencies, not absolute guarantees. When the local Git directory already exists, the server does not necessarily have to re-clone. In that case, latency and connection errors also depend on the working copy state, fetch/refresh settings, and the Spring Cloud Config version in use.

## 5. Flow on startup and request handling

```mermaid
flowchart TD
    A[Start Config Server] --> B{clone-on-start?}
    B -->|true| C[Initialize or check Git repository]
    C --> D{Git accessible?}
    D -->|No| E[Startup may fail]
    D -->|Yes| F[Server accepts requests]
    B -->|false| F
    F --> G[Request application/profile/label]
    G --> H{Local repository ready?}
    H -->|No| I[Clone when accessed]
    H -->|Yes| J[Check/sync per policy]
    I --> K[Read config files by label]
    J --> K
    K --> L[Return Environment and propertySources]
```

The diagram shows the general mechanism. A health check or diagnostic action might call the Git backend before a client request arrives, so "first request" should be understood as **the first time the repository is actually accessed**, not necessarily the first HTTP request to the config REST endpoint.

## 6. Hands-on experiment with both modes

Suppose you have a Config Server containing the `spring-cloud-config-server` dependency, `@EnableConfigServer`, and a test Git repository with `billing-api.yml` on the `main` branch:

```yaml
# billing-api.yml in the configuration repository
acme:
  billing:
    connect-timeout: 3s
```

To test both modes without changing code, you can source `clone-on-start` from an environment variable:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_GIT_URI}
          default-label: main
          clone-on-start: ${CONFIG_GIT_CLONE_ON_START:false}
          basedir: ${CONFIG_GIT_BASEDIR}
```

`CONFIG_GIT_URI` points to a test repository that the process has read access to. `CONFIG_GIT_BASEDIR` is a local working copy directory where Config Server has write access. This directory must be a **dedicated directory for the experiment's Git backend**, not a source code directory or other data directory.

Run two independent attempts in sequence:

1. Choose a fresh, empty `CONFIG_GIT_BASEDIR` for the first run and set `CONFIG_GIT_CLONE_ON_START=false`.
2. Start Config Server; note when the server finishes starting and observe Git logs.
3. Send `GET http://localhost:8888/billing-api/default/main`; record HTTP status, response time, and `propertySources` names.
4. Stop the server. Choose a fresh, empty `CONFIG_GIT_BASEDIR` for the second run and set `CONFIG_GIT_CLONE_ON_START=true`.
5. Restart; compare startup duration, when the clone operation appears, and response time of the first config request.
6. Test a controlled failure using an invalid Git URI or invalid test credentials; note whether the error appears at startup or on the first request.

You can measure request response time with `curl`:

```bash
curl -sS -o /dev/null \
  -w 'HTTP %{http_code} | Total %{time_total}s\n' \
  'http://localhost:8888/billing-api/default/main'
```

On PowerShell, you can use `curl.exe` with the same arguments if you want to invoke the actual curl executable. Results will vary based on network speed, repository size, DNS, and system caching; record these conditions before comparing.

For clean testing, create separate Git backend directories rather than deleting a directory in use by another server. If an old directory still contains a valid working copy, results may no longer represent an initial clone.

## 7. `refresh-rate` is a different concern from `clone-on-start`

After the initial clone, the repository may change on the Git remote. Spring Cloud Config's Git backend provides `spring.cloud.config.server.git.refresh-rate` to throttle the minimum interval between Git updates in seconds. Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          clone-on-start: true
          refresh-rate: 30
```

This example does not mean the server automatically updates every 30 seconds. It limits the frequency of checking/syncing the remote **when the repository is accessed**; if there are no requests, do not assume there is an independent periodic fetch task. The default value is typically `0`, meaning no minimum wait interval between refreshes under this mechanism.

Distinguish clearly:

- `clone-on-start`: decides **when to create the initial Git copy**.
- `refresh-rate`: controls **how often to attempt updating an existing Git copy**.
- `spring.cloud.config.label` on the client: selects **which revision/branch/tag** to read.
- Config Client refresh or Spring Cloud Bus: decides **when a running application reloads configuration**.

Therefore, changing `clone-on-start` does not cause Config Clients to automatically update properties when Git receives new commits. A system wanting dynamic updates also needs a refresh mechanism, access restrictions, and control over which beans can receive new values without restarting.

## 8. Clone-on-start and readiness/health checks

When Config Server is a mandatory dependency for many applications, simply checking that the Java process is running or port `8888` is open is insufficient. A server might respond over HTTP yet fail to read the repository due to a Git URI, permission, or network issue.

When using `clone-on-start: true`, initial errors surface more easily before the application is ready to serve. This is a stronger signal, though you still need a **smoke test querying concrete configuration** via `/{application}/{profile}/{label}`. A branch or file may still be missing even if the default clone succeeded.

When using `clone-on-start: false`, Config Server's health indicator, if enabled and accessing `EnvironmentRepository`, may trigger a clone even before a Config Client request arrives. This makes actual latency, errors, and logs differ from an experiment that only observes the config HTTP endpoint. Record Actuator configuration and which probes ran to interpret results accurately.

When operating with Kubernetes or systems with readiness probes, distinguish:

- **Liveness**: whether the process is still healthy or needs a restart.
- **Readiness**: whether the instance is currently eligible to receive configuration traffic.
- **Integration check**: whether a representative application/profile/label query actually returns the expected properties.

Avoid configuring liveness to depend directly on a Git network that can have brief interruptions, as that can trigger unnecessary restart loops. Conversely, readiness and integration checks should reflect Config Server's ability to serve configuration according to operational requirements. Design probes around your backend, caching, and policy for serving stale configuration.

## 9. Multiple Git repositories and `clone-on-start` configuration

Config Server can route applications to multiple different repositories. For example, a default repository serves shared configuration, while a dedicated repository serves the `billing-*` application group:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-shared.git
          clone-on-start: true
          repos:
            billing:
              pattern: billing-*
              uri: https://git.example.com/platform/config-billing.git
              clone-on-start: true
```

When declaring multiple repositories, examine the clone option for **each repository**. Do not assume the default repository's clone setting automatically applies identically to all additional repositories. A repository used by only a few applications can still be configured for proactive cloning if you want to verify access permissions at startup.

The trade-off here is that startup time and the number of connections to Git can increase when many repositories clone at once. For repositories with different access patterns and lifecycles, decide based on criticality: mandatory repositories serving primary traffic should be verified early; rarely used ones can load on demand if late error detection is acceptable.

## 10. Common issues and diagnostics

| Symptom | Possible explanation | Check |
| --- | --- | --- |
| Server fails to start with `clone-on-start: true` | Git remote unreachable, wrong URI, bad credentials, or working directory not writable | Clone logs, Git permissions, DNS/TLS, `basedir` |
| Server starts fine but first request is slow | Performing initial clone or syncing Git data | Clone duration, repo size, network, Git logs |
| Startup succeeds but first request returns an error | Git error only surfaces on lazy clone, or label/profile does not exist | `clone-on-start`, URI, label, API response |
| `clone-on-start: true` is enabled but requests with another tag still fail | Initial clone does not guarantee all branches/tags are valid | Requested label, Git read permissions, Git revision |
| Second test run is unusually fast | Working copy from previous run still exists | `basedir`, cache state, and test isolation |
| Client does not see new Git configuration | Backend has not fetched changes or client has not refreshed | `refresh-rate`, returned Git revision, client-side refresh mechanism |

Troubleshooting should progress from **Config Server's Git backend** to **Config Server's response**, and only then to **Config Client's Spring Environment**. For example, if `version` in the response is still an old commit, check repository updates on the server. If `version` and `propertySources` are already correct but the application still uses old values, check property source precedence or client refresh.

## 11. Choices across environments

A practical guideline:

1. **Personal development environment:** `clone-on-start: false` may be acceptable for fast startup; ensure at least one configuration request is tested before concluding the system works properly.
2. **Integration/CI environment:** `clone-on-start: true` is typically preferred to detect Git URI, credential, and reachability errors early; continue testing actual application/profile/label combinations.
3. **Production environment:** prioritize early backend verification, proper readiness, traceable Git revisions, and a plan for temporary Git unavailability. `clone-on-start: true` is usually advantageous when Config Server is a mandatory dependency for many clients.
4. **Multi-instance deployment:** account for concurrent load on Git, rollout timing, separate working directories per instance, and credential protection; do not share a single Git working directory across processes without a safe synchronization design.

In either mode, protect both the repository and credentials. Use read-only Git credentials, secure TLS/SSH, a secret manager, and minimal write permissions on the local directory. Never store tokens in `application.yml` committed to Git, and do not enable logging containing credentials in shared environments.

## 12. Pre-launch Config Server checklist

- Identify the Git repository, `default-label`, configuration paths, and Config Server's read permissions.
- Explicitly choose `clone-on-start` according to startup, readiness, and acceptable error-detection timing requirements.
- Ensure the local Git directory is writable and managed according to the container/host lifecycle.
- Document `refresh-rate` and how the backend fetches updates after the initial clone.
- Test when Git works normally, when Git is unreachable, and when a label does not exist.
- Call the API for a representative application/profile/label after the server starts.
- Record Config Server's revision `version` and verify Config Client configuration loading.
- Prepare a refresh or restart mechanism to distribute changes to running applications.

**Key takeaway:** `clone-on-start: true` moves Git initialization into Config Server startup; `false` defers that operation until the Git repository is actually accessed. This choice does not change how applications, profiles, or labels are selected, but strongly impacts when errors are detected and the perceived reliability of the centralized configuration service. Decide based on when failures must be caught, first-request serving requirements, and your system's testing workflow.
