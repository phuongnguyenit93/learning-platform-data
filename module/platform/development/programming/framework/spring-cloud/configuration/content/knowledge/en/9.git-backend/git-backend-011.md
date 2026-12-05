# Verifying Behavior When Git Loses Connectivity with an Existing Local Clone

Spring Cloud Config Server with a Git backend typically maintains a copy of the repository on the server host to read configuration files. When the Git remote loses connectivity, the local clone may still remain intact. However, that **does not automatically guarantee Config Server will always return stale configuration**: the outcome depends on when the server needs to fetch, `refresh-rate`, the state of the clone, the requested label, and how your Spring Cloud Config version handles Git errors.

To operate safely, you must explicitly verify what the server does when the remote is unreachable: continue using the current copy, return an error, or mark itself unhealthy. This lesson explains how the mechanism works, how to design controlled experiments, and how to establish policies for allowing or rejecting stale configuration.

## 1. Distinguishing the server's Git copy from client configuration

There are two separate state locations to distinguish:

- **Config Server:** the Git backend holds a local working copy cloned from the remote. This copy lets the server read the repository without downloading all contents on every request.
- **Config Client:** after loading configuration, each application holds property sources in its Spring `Environment` and bound beans. Losing connectivity to the Git remote does not erase values already loaded inside the client process.

Consequently, a running application can continue operating with its current configuration values even when Config Server is unreachable. However, a newly starting application, a refresh operation, or a new configuration request may still require Config Server and the Git backend. Do not confuse a client's ability to keep running with already loaded configuration with Config Server's ability to serve new requests from its Git copy.

## 2. Cloning, fetching, and reading configuration from the working copy

Git operations serve different roles:

| Operation | Role |
| --- | --- |
| `clone` | Creates the local repository initially from the remote |
| `fetch` | Contacts the remote to pull new commit/ref metadata into the local repository |
| Checkout/select revision | Switches to the branch, tag, or commit requested to read config files |
| Read working copy | Reads configuration files already present in the local repository |

Config Server does not need to re-clone the entire repository for every request. Once a working copy exists, the server can read local contents. However, the backend typically needs to check or fetch the remote to update branches and labels per the refresh policy. If the remote is unreachable right when a fetch is required, the request may fail even though the working copy still sits on disk.

A local copy can only provide revisions it already knows about. If a client requests a new branch, tag, or commit that has never been fetched, the current copy lacks the data to fulfill that request.

## 3. The role of refresh-rate

The `spring.cloud.config.server.git.refresh-rate` property specifies the minimum interval between Git updates from the remote, in seconds. The default value is typically `0`, meaning the server attempts to update from the remote on every configuration request. When set to a positive value, the server attempts to fetch only once at least that duration has passed since the previous update.

Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
          refresh-rate: 60
```

With this configuration, the server can use its existing working copy between remote updates and only re-checks the remote once the minimum duration has elapsed, per the running version's behavior. This is not a background fetch schedule running periodically every 60 seconds; updates are typically triggered when the repository is accessed.

| Configuration | Expected behavior when a request arrives |
| --- | --- |
| `refresh-rate: 0` | Attempts to fetch the remote on every request |
| `refresh-rate: 60` | Fetches only after at least 60 seconds have passed since the previous update; inside that window it can use the current working copy |

A positive interval reduces Git calls and allows serving local data during the window between fetches. In exchange, when the remote receives a new commit, the server may not see that commit until the next fetch. This value is a trade-off between data freshness and Git server load, not a mechanism guaranteeing high availability when the remote fails.

`clone-on-start` and `refresh-rate` address two separate concerns:

- `clone-on-start` decides whether to initialize the repository when Config Server starts or wait until the backend is first accessed.
- `refresh-rate` controls the minimum interval between fetches updating an existing repository.

## 4. What happens when the Git remote loses connectivity?

There is no single outcome across all situations. Distinguish the timing of the failure and the state of the clone:

| Scenario | What can happen | What to verify |
| --- | --- | --- |
| No working copy yet, remote unreachable | Clone fails; Config Server cannot read that repository | Startup logs or error on first request |
| Working copy exists, request arrives inside window not yet needing fetch | Server may read local data without contacting the remote | HTTP response, `version`, Git logs, and time since previous refresh |
| Working copy exists, request triggers fetch but remote fails | Request may fail or backend may continue with local revision depending on version and error handling path | HTTP status, exception, logs, and response content of the exact version |
| Client requests a label not present in the local copy | Server cannot read that revision without fetching from remote | Label, existing refs, and checkout/fetch error |
| Client already loaded configuration before Git lost connectivity | Running application typically continues retaining loaded values | Bean behavior, refresh behavior, and fresh startup |

The crucial point is **never assume Config Server always falls back to the stale copy when a fetch fails**. Behavior can vary across versions, types of Git errors, how the backend manages its working copy, and related settings. Production designs must test against the exact deployed version and set an explicit policy: up to what limit stale data is permitted, or whether to reject requests when the latest revision cannot be confirmed.

## 5. How to tell if the server is returning stale configuration

While the Git remote is healthy, call the endpoint and save metadata from the response:

```bash
curl -sS "http://localhost:8888/billing-api/prod/main"
```

Record at minimum:

- `name`: the application processed by Config Server.
- `profiles`: profiles applied.
- `label`: label requested or resolved.
- `version`: for the Git backend, typically the commit revision read.
- `propertySources`: configuration sources and keys returned.

Next, simulate losing connectivity to the Git remote and call the exact same endpoint again. If the server returns a response, compare `version` and `propertySources` with the first call. If `version` is still the old commit, the server may be serving from the stale working copy. If the request returns an error, record the HTTP status, exception, and logs to determine whether the error occurred during fetch, checkout, or file reading.

`state` may appear in `Environment` metadata depending on the backend, yet it should not be treated as a commit SHA or a guarantee that the latest data was retrieved. For Git, `version` is generally more useful for recording the commit; you still need to check content and logs when verifying an outage.

A successful response also does not prove the Git remote is healthy. If the request was served from the working copy without fetching, the server can return data while the remote remains unreachable. Combine API results with logs, health indicators, and independent Git connectivity checks.

## 6. Designing a controlled outage experiment

Perform experiments strictly in a development or staging environment with a dedicated repository and Config Server. Never disconnect Git in a production system to test this behavior.

### Preparation

1. Create a test Git repository accessible by Config Server.
2. Place an easily recognizable property, such as `demo.outage.marker: revision-a`, in `billing-api-prod.yml`.
3. Start Config Server with a Git backend and a dedicated `basedir` for the experiment.
4. Call `/billing-api/prod/main` to force cloning and confirm the response contains `revision-a`.
5. Save `version`, `label`, `profiles`, `propertySources`, HTTP status, and server logs.

### Testing when the remote loses connectivity

1. Sever access to the Git remote by stopping the test Git service or blocking Config Server's egress in an isolated environment.
2. Call the same endpoint again within the `refresh-rate` window if using a positive value.
3. Call again after the refresh window has elapsed, or use `refresh-rate: 0` to test the fetch path on every request.
4. Record HTTP status, response time, `version`, marker value, and Git logs.
5. Restore the Git remote, add a commit changing the marker to `revision-b`, and call the endpoint again to observe when the server sees the new revision.
6. Start a new Config Client and try refreshing a running client to distinguish server serving behavior from configuration previously loaded by the client.

Measure request latency with `curl`:

```bash
curl -sS -o response.json \
  -w 'HTTP %{http_code} | Total %{time_total}s\n' \
  'http://localhost:8888/billing-api/prod/main'
```

Do not write responses containing secrets into shared files. For experiments, use only non-sensitive markers and save files to a dedicated temporary directory.

### Result matrix to record

| Remote state | Refresh due? | Result to observe |
| --- | --- | --- |
| Online | Yes | Server fetches the new revision and returns matching metadata |
| Online | Not yet due | Server may return the revision in the current working copy |
| Offline | Not yet due | Verify whether server serves the stale working copy without contacting remote |
| Offline | Due | Record whether the request returns an error or stale data on the actual version |
| Offline, working copy does not exist yet | No local copy | Clone cannot complete; identify error at startup or first request |
| Back online | Subsequent request arrives | Confirm server fetches the new commit and response updates `version`/marker |

Repeat the experiment with `clone-on-start: true` and `false` if you also need to verify when initial errors surface. For each attempt, use an empty `basedir` or one in a known state; if reusing an old working copy, record its commit and refs to avoid false conclusions.

## 7. Impact of basedir and deployment lifecycle

Config Server needs a local directory to hold the Git working copy. The `spring.cloud.config.server.git.basedir` property specifies this directory:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          basedir: /var/lib/config-server/repositories/config-main
```

If using a temporary directory or container filesystem, the working copy can be lost when the container is replaced. When restarting while Git is still offline, the server may no longer have a copy to serve. If you need to retain the working copy across restarts, use persistent storage, proper access permissions, and explicit backup/cleanup policies.

Do not let multiple Config Server instances simultaneously share a single Git working directory without a safe locking and synchronization design. Typically, each instance should have its own working copy or an explicitly supported storage model. Note that retaining the local copy across restarts improves the ability to read already-cached data, yet does not resolve requests for labels never fetched or guarantee the data is always up to date.

## 8. Health, readiness, and ability to serve stale data

A Config Server instance can have a healthy HTTP process while its Git backend cannot update. Conversely, a health indicator might mark the repository unhealthy because the remote is unreachable, even though the local working copy still holds readable data. How this is evaluated depends on health contributors, version, and application configuration.

Check separately:

- **Liveness:** is the Config Server process still alive?
- **Readiness:** is the instance permitted to receive new configuration requests?
- **Git connectivity:** can the server reach the remote and fetch the desired revision?
- **Configuration serving:** does the actual application/profile/label endpoint return the required configuration sources?

Do not automatically restart Config Server merely because Git is temporarily unreachable if restarting would wipe the only usable working copy. Equally, do not mark readiness healthy solely because the HTTP port is open. Probe policies must match your tolerance for stale configuration and clients' ability to keep starting or refreshing.

If the system accepts serving stale configuration during an outage, explicitly define maximum stale age limits, how served revisions are observed, alerts when fetches fail, and how to prevent stale data from persisting indefinitely. If stale configuration can pose business or security risks, reject new requests when the required revision cannot be verified and execute Git recovery procedures.

## 9. Factors that change outage outcomes

| Factor | Impact to consider |
| --- | --- |
| `refresh-rate` | Determines when a request triggers the next fetch |
| `clone-on-start` | Determines when the initial copy is created and when clone errors may surface |
| `basedir` | Specifies where the working copy lives and whether it survives restarts |
| Requested label | Whether the revision can be read from the local clone or must be fetched from remote |
| Credentials and TLS/SSH | Remote access may be lost solely due to expired tokens or changed certificates |
| Health indicator | May affect readiness even when local data remains readable |
| Spring Cloud Config version | May affect how the backend handles fetch failures and responses |
| Instance count | Each instance may have different caches, fetch timestamps, and revisions |

In particular, Git authentication errors differ from network errors: the server may resolve the host yet be rejected due to an expired token, revoked permissions, or changed host key/certificate. Logs must be protected and never print credentials; log only error codes and safe diagnostic details.

## 10. Operational policy when Git is unavailable

Before moving Config Server into production, the team must clearly decide:

1. Is returning configuration from a stale working copy allowed? If yes, what is the maximum allowable age?
2. When a fetch fails, must new configuration requests fail or may they continue with a known revision?
3. Which applications can continue running with already-loaded configuration, and which must halt startup or refresh?
4. Should `basedir` be ephemeral or persistent storage? During rollouts, is the old copy preserved?
5. Does readiness reflect HTTP status, Git remote health, or the ability to serve a representative set of configuration queries?
6. Who handles expired credentials, network outages, force-pushed repositories, or deleted labels?

Record metadata for `application`, `profiles`, `label`, `version`, and the timestamp of the last successful fetch. Configure alerts when Git fetches fail, when served revisions grow too old, or when instances unexpectedly return differing versions. Never record secret configuration values in metrics, logs, or alerts.

## 11. Verification checklist

- [ ] Successfully cloned the repository and recorded the initial Git revision.
- [ ] Identified `refresh-rate`, `clone-on-start`, and `basedir` for each instance.
- [ ] Tested requests when the remote is online, offline inside the refresh window, and offline after refresh is due.
- [ ] Verified whether requests return errors or stale configuration on the exact Spring Cloud Config version.
- [ ] Tested both a label already in the local clone and a label existing only on the remote.
- [ ] Tested restarting while the remote is offline with ephemeral vs. persistent working copies.
- [ ] Verified health, readiness, and Config Client behavior on startup/refresh.
- [ ] Defined maximum stale configuration age limits, alerts, and Git recovery procedures.
- [ ] Protected credentials, logs, and responses that might contain sensitive data.

When a Git remote loses connectivity, the local working copy is a helpful data source, yet how usable it is depends on fetch timing and revision state. Only after running controlled outage tests on your exact version can a team set appropriate stale-configuration, readiness, and recovery policies for a Spring Cloud Config system.
