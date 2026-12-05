# refresh-rate and the Trade-off Between Data Freshness and Fetch Frequency

Spring Cloud Config Server using a Git backend typically maintains a local clone of the configuration repository. When a client requests an Environment, the server reads configuration from this clone and can fetch new changes from the Git remote. The `spring.cloud.config.server.git.refresh-rate` property controls the minimum interval between fetches, helping balance configuration freshness against network and Git server load.

The default value `0` means the server fetches from the remote on every configuration request. When set to a positive value, the server only checks the remote once that duration has elapsed; requests arriving during the waiting window can use the existing clone. This mechanism reduces fetch frequency when Config Clients or operators call the API frequently, though it also means a new commit may not appear immediately in responses.

## Learning objectives

After this lesson, you will be able to:

- Explain how `refresh-rate` controls Git fetching in Config Server.
- Configure `refresh-rate` in seconds and understand the default value.
- Estimate the impact of the refresh interval on update latency and fetch count.
- Choose an interval based on freshness requirements, request traffic, and Git server capacity.
- Distinguish Git fetching on Config Server from Environment refresh on Config Client and Spring Cloud Bus.
- Track revisions, verify changes, and handle stale configuration situations.

## 1. Configuration flow through the Git backend

With a Git backend, Config Server does not necessarily re-clone the repository for each request. The server maintains a local working copy, updates it from the remote, and reads files matching the application, profile, and label.

```mermaid
flowchart LR
    A[Git remote repository] -->|clone / fetch| B[Local clone on Config Server]
    B --> C[EnvironmentRepository]
    D[Config Client or REST caller] -->|application / profile / label| C
    C --> E[Environment response]
    E --> F[Config Client Environment]
```

`refresh-rate` sits at the fetch step from the Git remote to the local clone. It does not determine when Config Clients call Config Server, nor does it broadcast notifications to application instances on its own.

A request to Config Server can use the existing clone if the refresh window has not expired. Once eligible to fetch, the server contacts the remote to pull new commits and reads configuration from the updated working copy. Fetching is request-driven; it is not a periodic background poll that runs even when nobody requests configuration.

## 2. The spring.cloud.config.server.git.refresh-rate property

Declare it in Config Server's own configuration:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          default-label: main
          clone-on-start: true
          refresh-rate: 30
```

`refresh-rate` is the minimum number of seconds between remote fetches by the Git backend. In this example, Config Server can serve subsequent requests from the current clone and only re-fetches once roughly 30 seconds have passed since the previous fetch.

| Value | Behavior | Trade-off |
|---|---|---|
| `0` | Fetch remote on every config request | Remote config is checked constantly; fetch count and network latency can spike sharply. |
| Small positive number, e.g., `5` | Allows re-fetching after a short interval | New configuration surfaces quickly, at the cost of more fetches hitting the Git server. |
| Moderate positive number, e.g., `30` | Throttles fetches to roughly a 30-second window | Reduces load under high request volume; accepts a brief staleness window. |
| Large positive number, e.g., `300` | Re-fetches only after roughly 5 minutes | Better Git load reduction, though config changes arrive more slowly. |

The unit of this property is seconds. Do not confuse `refresh-rate` with `spring.cloud.config.server.git.timeout`: `timeout` controls how long to wait when connecting/communicating with the Git remote per backend settings, whereas `refresh-rate` controls the interval between fetches.

### Default value of 0

When `refresh-rate` is not declared, the Git backend defaults to `0`. This means each request to the Git Environment Repository can trigger a remote fetch to check for updates. This behavior is straightforward and suitable when configuration freshness is prioritized or traffic is low.

In systems with many clients, multiple replicas, or tools continuously polling the Environment API, fetching on every request can generate unnecessary load on the Git remote. In those cases, setting a positive interval groups multiple requests into the same window using the local clone.

## 3. How does the refresh window work?

Suppose `refresh-rate: 30`. Config Server has just fetched Git successfully at 10:00:00. Requests arriving over the next 30 seconds can use that local clone. Only when a request arrives after this window expires does the server have an opportunity to fetch the remote to update the clone.

```text
Time            10:00:00       10:00:10       10:00:25       10:00:32
                  |              |              |              |
Git fetch         FETCH          no             no             FETCH
                  |              |              |              |
Request           R1             R2             R3             R4
Served from       fresh clone    current clone  current clone  post-fetch clone
```

The diagram illustrates a steady request stream. If no request arrives after the window expires, the server does not necessarily fetch right at the 30th second; the next fetch typically occurs only when a qualifying request reaches the server.

Suppose a new commit is pushed to Git right after the 10:00:00 fetch. With a 30-second interval and steady requests, that commit may not appear in responses before the next fetch. After the window expires, the following request can trigger a fetch and pick up the new commit. Actual visibility time also depends on Git connection time, fetch duration, request processing, and traffic patterns.

## 4. Data freshness and update latency

Configuration freshness is the duration from when a commit is pushed to the remote until Config Server begins returning values from that commit. With a positive refresh interval, this can be estimated as:

\[
T_{visible} \approx T_{wait} + T_{fetch} + T_{process}
\]

Where:

- `T_wait`: waiting time until a request arrives that is eligible to trigger the next fetch.
- `T_fetch`: time for Config Server to connect to the remote and download new data.
- `T_process`: time to process the repository and build the Environment response.

When requests arrive continuously, `T_wait` is roughly bounded by `refresh-rate`. When requests are sparse, it can be longer than the interval because the server does not run background fetches solely to check for changes. If the Git remote is unreachable, the fetch can fail and update behavior also depends on error policies and local clone state.

Therefore, `refresh-rate: 30` is not a guarantee that every commit will appear within exactly 30 seconds. It is the minimum interval between fetches in the Git backend mechanism. Use your actual freshness SLO to choose a value and test under your deployment environment's network conditions.

## 5. Fetch count and load on the Git server

When `refresh-rate` is `0`, the number of fetches can approach the number of configuration requests reaching the Git backend. If 20 clients restart simultaneously or repeatedly fetch the Environment, the server may have to perform many round trips to the Git remote.

With a positive interval, multiple requests within the same window share the local clone. When one Config Server instance receives steady traffic and the interval is `T` seconds, the number of fetches over a long period is roughly capped near one per window `T`, rather than once per request. This is an operational estimate; sparse requests, multiple repositories, multiple instances, fetch failures, and restarts can alter actual numbers.

Comparison example for 600 requests over 10 minutes to one Git repository on a single Config Server instance:

| Configuration | Expected behavior | Implication |
|---|---|---|
| `refresh-rate: 0` | Potentially close to 600 fetches | High freshness, but heavy Git load and connection overhead. |
| `refresh-rate: 30` | Roughly up to 20 fetch windows in 10 minutes if requests hit every window | Significantly reduces fetches under steady traffic. |
| `refresh-rate: 300` | Roughly up to 2 fetch windows in 10 minutes if requests hit every window | Lower load, at the trade-off of longer stale configuration windows. |

These figures are window-based calculations, not benchmarks or exact fetch-count guarantees across all versions. Observe Git backend logs and system metrics to measure actual behavior.

### With multiple Config Server instances

In a multi-replica deployment, each Config Server instance usually maintains its own local clone and refresh state. With four instances, each instance may fetch on its own interval when receiving requests. Thus, total fetches against the Git remote can scale with the number of instances and request distribution timing.

This also means replicas may update their local clones at different times. Right after a commit is pushed, a request hitting instance A might trigger a fetch while instance B is still inside its refresh window. During that transition window, the two instances can return different revisions.

When operational consistency is required:

- Choose an interval suited to freshness requirements and replica count.
- Track the Git revision served by each instance.
- Monitor fetch failures and fetch durations per instance.
- Avoid releasing multiple consecutive changes faster than the backend can update.
- Consider webhooks/monitors or a controlled synchronization workflow if rapid updates across multiple replicas are needed.

## 6. Choosing refresh-rate for operational requirements

There is no single optimal value for every system. First define the configuration propagation delay your applications can tolerate.

| Context | Considerations | Starting guideline |
|---|---|---|
| Local development | Need to see changes quickly, low traffic | Can keep `0` or use a short interval. |
| Integration testing | Need repeatable results without redundant fetches | Use a short interval or pin revision by label in tests. |
| Low-churn production | Prioritize reducing Git load, scheduled changes | Use a longer interval, guided by freshness SLOs. |
| Fast-update production | Frequent config changes needing rapid propagation | Use a short interval paired with controlled notification/refresh mechanisms. |
| Multiple Config Server replicas | Can multiply fetch count and stagger update times | Measure aggregate load and monitor revision per replica. |

For example, a team can start experimenting with `refresh-rate: 30`, measure fetch count, response time, and latency from Git commit to Environment API. Then adjust up to 60 or 120 seconds if Git load is high and the SLO permits; reduce it if config delay affects deployment workflows. This is a baseline for measurement, not a mandatory default.

## 7. Complete Config Server configuration

The following example sets a 60-second interval for the Git backend:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          default-label: main
          clone-on-start: true
          refresh-rate: 60
          timeout: 10
```

Each property has a distinct role:

| Property | Role |
|---|---|
| `uri` | Address of the Git repository used by the server as its backend. |
| `default-label` | Label chosen when the request does not specify a label. |
| `clone-on-start` | Instructs Config Server to clone the repository at startup to catch access errors early. |
| `refresh-rate` | Minimum interval between remote fetches, in seconds. |
| `timeout` | Wait timeout for connecting/communicating with the Git remote per backend configuration. |

If the repository is private, credentials must be supplied from a secret store or protected environment variables. Never commit Git tokens or passwords into configuration files in the repository.

`clone-on-start` controls cloning at startup. It does not replace `refresh-rate`: once the initial clone completes, subsequent fetches still follow the Git backend's refresh policy.

## 8. refresh-rate is not the Client refresh mechanism

Spring Cloud Configuration has several distinct update steps. Distinguish them clearly:

| Mechanism | Component | Effect |
|---|---|---|
| Git `refresh-rate` | Config Server Git backend | Decides when the server fetches the remote to update its local clone. |
| Config Client fetch | Config Client | Sends requests to fetch the Environment from Config Server, typically at startup or when told to refresh. |
| `@RefreshScope` / refresh endpoint | Client application | Allows supported beans/values to update after the Environment is refreshed. |
| Spring Cloud Bus | Bus-connected clients | Distributes refresh events across multiple applications/instances. |

For example, suppose the Git repository just received a new commit, yet Config Server is still within its 60-second window. If a client receives a Bus event and invokes the refresh flow, the client will request the Environment from Config Server; however, the server may still return data from the old local clone if the next fetch window has not arrived. Bus does not bypass `refresh-rate` and does not fetch the Git remote itself.

A complete update flow might look like:

```mermaid
flowchart TD
    A[Push commit to Git] --> B[Config Server updates local clone when eligible to fetch]
    B --> C[Verify Environment response and revision]
    C --> D[Emit refresh event via endpoint or Bus]
    D --> E[Config Client requests new Environment]
    E --> F[Client refreshes supported beans]
```

The diagram shows the order that must be ensured during rollout: Config Server must see the new revision before clients are instructed to reload their Environment. In practice, a webhook/monitor or pipeline can help trigger updating the local clone; Bus distributes the refresh event after the server already serves the target revision.

## 9. When do you need fast configuration updates?

If business requirements demand config changes appear faster than the refresh interval, you have several options:

1. Lower `refresh-rate` so Config Server checks Git more frequently.
2. Use a webhook or monitor endpoint compatible with your Git provider and Spring Cloud version to notify the system when the repository changes.
3. Have the config release pipeline invoke a controlled refresh workflow once the commit or tag is ready.
4. After confirming Config Server serves the new revision, use the refresh endpoint or Spring Cloud Bus to ask clients to reload their Environment.

Webhooks and Bus solve different pieces. Webhooks/monitors help Config Server learn about Git changes; Bus distributes refresh events to clients. Configure webhook authentication and restrict access to refresh endpoints. Do not expose management endpoints publicly in exchange for update speed.

Without a webhook or dedicated sync mechanism, a simple operational practice is waiting past the interval and sending an Environment request to Config Server to trigger the next fetch. Before refreshing clients in bulk, inspect `version` or `label` in the Environment response to confirm the server already serves the intended revision.

## 10. Handling fetch failures and stale configuration

Common scenarios:

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| New commit has not appeared | Refresh interval has not elapsed or no request triggered a fetch | Check `refresh-rate`, timestamp of last fetch, and send a controlled Environment request. |
| Slow fetch | Network, DNS, TLS, Git server, or large repository | Measure connect/fetch time, inspect `timeout`, and check repository size. |
| Fetch fails | Expired token, revoked Git permissions, or remote unavailable | Check server logs, credentials, and repository read permissions. |
| Replicas return different revisions | Each instance's local clone fetched at a different time | Compare `version`, fetch logs, and state of each replica. |
| Client still uses old values | Server has not fetched new revision or client has not refreshed Environment | Check server response first, then refresh client. |

Do not rely solely on commit timestamps or pipeline push success reports. Query the Environment endpoint for the exact application, profile, and label, then inspect `version` and `propertySources`. If the server still returns an old revision, the problem lies in backend updating or label selection; refreshing the client again will not fix that root cause.

If the Git remote is temporarily unavailable, Config Server may be unable to update its clone. Error handling and whether it continues serving the existing clone depend on repository state and deployed version. Clearly define whether applications can tolerate the latest cached configuration or must fail startup/refresh when a required revision cannot be retrieved.

## 11. Observability and measurement

To choose an interval with evidence, track both Git load and update latency:

- Successful and failed fetch counts per Config Server instance.
- Fetch duration and Environment API response time.
- Git revision (`version`) served by each instance.
- Elapsed time from commit release until the Environment API returns the new revision.
- Error rates when clients start up or refresh configuration.
- Environment request counts by application and profile to understand actual traffic.

In logs, record application name, profile, label, and revision at an appropriate level. Avoid logging full `propertySources` contents, as they may contain internal URLs or secrets. Metrics should aggregate operational data without high-cardinality labels or secret values.

A simple experiment to select an interval:

1. Run Config Server with an initial `refresh-rate` value.
2. Send a volume of Environment requests representative of expected traffic.
3. Push a commit modifying a test property.
4. Record push timestamp, next fetch timestamp, and when the response reflects the new revision.
5. Repeat with other intervals and compare fetch count, latency, and freshness.
6. Select a value that satisfies your SLO with headroom for slow Git remotes or multiple replicas.

## 12. Exercise: choosing an interval for catalog-service

Suppose `catalog-service` has 12 client instances and 3 Config Server replicas. Clients mostly fetch configuration at startup, while the operations team also has a dashboard polling the Environment API periodically. The Git repository is updated a few times per day.

Keeping `refresh-rate: 0` could let simultaneous restarts and dashboard polls generate many fetches against the Git remote. Setting a 60-second interval batches nearby requests at each Config Server instance, though the three replicas still have independent fetch schedules and may see a new commit slightly apart for a brief period.

The team can adopt this workflow:

1. Use immutable release labels for production.
2. Set `refresh-rate` to 60 seconds as an initial test baseline.
3. After pushing a commit, query the Environment API on each replica or through observability tools to verify `version`.
4. Only after the servers serve the target revision, emit a Bus event to refresh clients.
5. Monitor client status and roll back the label if the new configuration causes errors.

If freshness requirements are just a few seconds, a 60-second interval will not suffice; lower the interval or implement a suitable webhook/monitor and synchronization setup. If configuration changes only per release and a few minutes of delay is acceptable, a longer interval can reduce load while still meeting operational needs.

## 13. Key takeaways

- `spring.cloud.config.server.git.refresh-rate` is the minimum interval between Git fetches, in seconds.
- The default value `0` causes the Git backend to fetch the remote on every config request.
- Positive values reduce fetch frequency by reusing the local clone within the refresh window.
- Fetches are typically triggered when a request arrives after the interval expires; it is not an exact scheduled background poll.
- With multiple Config Server replicas, each local clone may update at different times.
- Server-side `refresh-rate` differs from client-side Environment refresh and Spring Cloud Bus events.
- Measure freshness, fetch counts, fetch duration, and actual revisions before locking in a production interval.

Choosing `refresh-rate` is an operational decision balancing configuration freshness against Git update overhead. By understanding the local clone, request-triggered fetches, and client-side refresh, teams can pick an appropriate interval, verify revisions intentionally, and distribute configuration more consistently across Spring Boot applications.
