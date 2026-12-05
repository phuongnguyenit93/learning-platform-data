# Running Applications vs. Starting Applications When the Configuration Source Is Lost

When Config Server or the configuration repository fails, a newly starting application and a steadily running application behave differently. A new application must fetch configuration during bootstrap. If a mandatory configuration source is unreachable, startup can fail. A running application has already loaded configuration into the Spring Environment and bound values into beans; losing connectivity afterward does not automatically erase the values held in memory.

This difference creates an easily overlooked operational risk: the system continues serving traffic with existing instances, yet cannot replace failed instances or scale out because new replicas cannot retrieve configuration. If a mass restart happens while Config Server or Git is down, available capacity can drop rapidly.

This lesson analyzes those two moments, how Spring Cloud Config Client handles mandatory and optional configuration sources, startup retries, refresh behavior at runtime, stale configuration policies, local fallbacks, readiness/liveness, and recovery once the configuration source comes back online.

After this lesson, you will be able to:

- Explain why running processes can keep using loaded configuration when Config Server loses connectivity.
- Predict the behavior of new instances when Config Server is unreachable.
- Distinguish mandatory Config Data imports from imports with the optional prefix.
- Configure fail-fast and retries suited to the active bootstrap mode.
- Recognize why a failed refresh differs from normal connectivity loss.
- Design last-known-good, local fallback, and configuration age-limit policies.
- Use readiness and liveness to avoid restart loops during configuration source disruptions.
- Recover using a canary and verify configuration on each instance.

## 1. Two Moments, Two Configuration Paths

Applications fetch remote configuration during startup. With the Config Data API, Spring Boot reads <code>spring.config.import</code> and calls Config Server before finishing application context creation. With legacy bootstrap, Config Client loads property sources in the bootstrap context before the main context is created.

After startup, the Environment and beans have received their configuration. When Config Server loses connectivity, the process does not automatically revert to the bootstrap step. It continues using the loaded state until another action—such as a refresh, restart, or custom application logic—changes the configuration.

~~~mermaid
flowchart TD
    A["Config Server / Git loses connectivity"] --> B{"What state is the application in?"}
    B -->|"Starting up"| C["Config Client must fetch remote config"]
    C --> D{"Mandatory import?"}
    D -->|"Yes"| E["Retry per policy then fail startup if still failing"]
    D -->|"No, optional"| F["Continue with local/default configuration"]
    B -->|"Already running"| G["Environment and beans already have a snapshot"]
    G --> H["Continue using in-process values"]
    H --> I["Refresh or restart while source is still down?"]
    I --> J["Refresh may fail; must inspect state"]
    I --> K["Restart must re-fetch; may fail to start"]
~~~

You can picture it as:

- **Existing instance:** already holds configuration in memory and can continue processing requests.
- **New instance:** does not yet have a configuration snapshot and must fetch the required source or use a pre-designed fallback.
- **Refreshed instance:** actively requests new configuration; this is a remote source access distinct from a process simply retaining old configuration.

Losing the configuration source does not necessarily bring down the entire application immediately. The greatest risk typically arises when an instance needs to restart, scale out, or refresh while the source has not yet recovered.

## 2. What Is Retained in a Running Application?

Once Config Client successfully loads the Environment, property sources are added to the in-process Spring Environment. Beans using <code>@ConfigurationProperties</code>, <code>@Value</code>, or constructor injection have already received their values via their respective binding mechanisms.

Example:

~~~yaml
orders:
  reservation:
    endpoint: https://inventory.internal
    timeout: 2s
    max-attempts: 3
~~~

~~~java
@ConfigurationProperties(prefix = "orders.reservation")
public class ReservationProperties {

    private URI endpoint;
    private Duration timeout;
    private int maxAttempts;

    // getters and setters
}
~~~

If Config Server goes down after beans are created:

- The Spring Environment still contains the property sources loaded in-process.
- Bound beans retain the values they received.
- Business method calls do not automatically query Config Server for every property.
- Already-created HTTP clients or connection pools can continue using the old configuration.
- Logs may report errors if a refresh or active health check calls Config Server, even while business requests keep working.

This does not mean every component stays healthy. If the application explicitly calls Config Server at runtime, uses dynamic secret leases, constructs new clients dynamically, or runs a refresh watcher, those parts can still fail. You must also separate a Config Server outage from a business dependency outage: old configuration may remain in memory while the database or downstream service it points to is broken.

### Running configuration is a snapshot, not a durable copy

The snapshot in the Environment lives in process memory. It is not automatically persisted as a durable cache to reuse across restarts.

When the process stops and restarts, the old memory is gone. The new instance must retrieve configuration from Config Server or an explicitly configured fallback source. Do not treat the fact that an existing replica is still running as proof that the system can restart while Config Server is down.

## 3. New Instances Need the Configuration Source During Startup

With the Config Data API, applications typically declare:

~~~yaml
spring:
  config:
    import: "configserver:https://config.internal"
~~~

An import without the <code>optional:</code> prefix is mandatory. If Config Server is unreachable and no recovery mechanism succeeds, startup will fail.

This fits when the application cannot operate safely without remote configuration, for example:

- Mandatory database endpoints or credentials exist only in Config Server.
- Safety limits must be loaded before accepting traffic.
- The application must know the exact tenant, queue, or downstream target to avoid processing wrong data.
- No safe local defaults exist for core properties.

The benefit of startup failure is preventing an under-configured instance from entering the service pool. The drawback is that scaling out or recovering replicas depends on the availability of Config Server and its configuration backend.

### Optional import

If you declare:

~~~yaml
spring:
  config:
    import: "optional:configserver:https://config.internal"
~~~

the application is allowed to continue starting up when configuration cannot be retrieved from Config Server. It falls back to remaining sources such as configuration packaged in the artifact, local files, environment variables, and defaults in code.

Optional does not create a copy of remote configuration. It only permits skipping an unavailable source. If a mandatory property is absent from the remaining sources, the application can still fail during binding, validation, or bean initialization.

Use optional only when the application has a designed and tested degraded mode. Do not use optional to hide connection errors while still assuming a new instance has full production configuration.

## 4. Legacy Bootstrap and Fail-Fast

Projects using legacy bootstrap typically declare the Config Server address in <code>bootstrap.yml</code>:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: https://config.internal
      fail-fast: true
~~~

With <code>fail-fast: true</code>, the client instructs the bootstrap process to fail when remote configuration cannot be retrieved per policy. This prevents new instances from running with missing configuration when remote configuration is mandatory.

If fail-fast is disabled, some legacy setups allow the application to continue starting after a fetch failure, depending on version and configuration. In that case, explicitly verify which fallback values are used and whether the application passes safety validation.

Do not mix Config Data API and legacy bootstrap guidance as if they were a single mechanism. Identify which configuration loading mechanism the project uses, which dependency enables bootstrap, and which properties are actually read at that phase.

## 5. Retrying When the Configuration Source Is Temporarily Unavailable

Config Server may be unavailable for the first few seconds due to DNS, load balancer, Git clone/fetch, TLS, or deployment rollouts. Bounded retries help clients weather brief disruptions.

Common retry configuration example:

~~~yaml
spring:
  cloud:
    config:
      retry:
        max-attempts: 8
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
~~~

Retry properties and activation requirements depend on the Spring Cloud Config version and Config Data vs. legacy bootstrap mode. Many retry setups require the corresponding Spring Retry and AOP dependencies. Check your release train documentation and verify with a startup test.

Retries should include:

- Maximum attempt count.
- Initial wait interval and backoff multiplier.
- Startup duration cap aligned with the startup budget.
- Logs and metrics for attempt count, final error, and wait time.
- Distinction between transient failures and permanent configuration errors such as 401/403 or missing application/profile/label.

Never retry infinitely. If Config Server has wrong credentials or the repository lacks configuration for the application, repeating requests only delays recovery and adds load to a struggling system.

### Retries do not replace high availability

Retries help a request survive brief interruptions. They do not replace multiple Config Server instances, a highly available Git backend, reliable DNS/LB, or a fallback strategy. If all instances remain unable to reach the configuration backend for an extended period, retries will still eventually fail.

## 6. When Config Server Loses Connectivity After Startup

Suppose `orders-service` has started and is using config label <code>release-2026.11</code>. Later, Config Server loses network connectivity or the Git backend becomes unreachable.

Typical behavior:

1. Business requests continue using the current beans and Environment.
2. Config Server's own health checks may report errors.
3. An explicit refresh may fail to retrieve new property sources.
4. A Bus refresh event may reach the application, but re-fetching from Config Server fails.
5. If the process restarts, it must perform the startup fetch again and may fail to start.
6. When the source recovers, the application does not necessarily pick up new configuration automatically; an appropriate refresh/watch mechanism or rollout is required.

Do not infer that Config Client continuously polls Config Server and automatically deletes property sources when the server goes down. Initial configuration fetching and watching/refresh mechanisms are separate parts.

### Losing connectivity does not mean configuration expires

Config Server does not automatically impose a global TTL on all property sources loaded into the Spring Environment. If your organization wants to bound configuration age, you must track the last successful fetch timestamp, config revision, or elapsed time since last verification yourself.

An application can keep running on stale configuration for hours as long as the process stays alive. That may be intentional to preserve uptime, yet it can also pose risks if old configuration contains revoked endpoints, expired certificates, or outdated security policies.

## 7. A Failed Refresh Differs from No Refresh at All

Without a refresh event or refresh action, a running process's Environment normally keeps its loaded snapshot. When a refresh request occurs, the application actively enters a flow to reload and apply configuration.

Local endpoint example:

~~~http
POST /actuator/refresh
~~~

Or an event via Spring Cloud Bus:

~~~http
POST /actuator/busrefresh
~~~

If Config Server is unreachable at that moment, the refresh can fail. How the Environment and beans retain state after a failure depends on version, Config Client mode, and where the exception occurs. Never treat an HTTP error response as proof that all beans rolled back to their prior state, nor treat a success response as proof that every resource was safely recreated.

With <code>@RefreshScope</code>, target beans can be evicted from the scope cache on refresh. New targets are normally created on the next call. If configuration or dependencies are invalid, creating the new target can fail at runtime. Therefore, refreshes must be controlled and monitored after dispatch.

### Procedure when a refresh fails

1. Stop broadcasting further wide-scale refresh events.
2. Record the instance, config label, timestamp, and fetch error.
3. Inspect critical beans and active business traffic.
4. Do not perform mass restarts while the configuration source has not recovered.
5. If possible, keep traffic on instances running stably.
6. When the source returns, validate the candidate and refresh one canary.
7. Expand only after the canary has successfully loaded and used the configuration.

If you cannot tell which state instances hold, use a rolling restart against a known label/commit after Config Server is working again.

## 8. Optional Imports and Local Fallbacks Must Be Explicitly Designed

An optional import can help a new instance start when Config Server is unavailable. However, the local fallback must be sufficient for the application to operate in a safe, bounded mode.

Example configuration packaged in the artifact:

~~~yaml
# application.yml in the application
spring:
  config:
    import: "optional:configserver:https://config.internal"

orders:
  reservation:
    enabled: false
    timeout: 1s
    max-attempts: 1
~~~

In this example, if Config Server loses connectivity, the reservation feature is disabled by a safe default. Health endpoints or features independent of reservation can still operate.

This is only an example for a system capable of degraded operation. Not every application can safely use such defaults. For payment processing, tenant routing, or authentication services, running without full configuration can be more dangerous than refusing startup.

### What requirements must a local fallback meet?

- Contain only non-secret values genuinely needed to start.
- Provide safe defaults that are reviewed and tested.
- Never contain outdated production endpoints or expired credentials.
- Define a clear degraded mode so it does not process business logic beyond its capability.
- Emit metrics indicating remote configuration was not loaded.
- Include a procedure to transition from fallback to standard configuration once the source recovers.

Do not place production secrets in local files to turn optional import into a way to bypass Config Server. If secrets are required, fetch them from a secret manager with independent availability or keep startup failing when safe authentication is impossible.

## 9. Last-Known-Good for New Instances

A running process can keep a snapshot in memory, while a new instance lacks that snapshot. If you need new instances to start during a primary Config Server outage, you must have a durably stored and protected last-known-good source.

Some options:

- Another Config Server replica serving the exact same repository/label.
- A controlled Git mirror or repository replica.
- An immutable configuration artifact approved and deployed alongside the release.
- An independent fallback source, such as a secret/config platform with its own SLA.
- A signed configuration snapshot distributed through the release pipeline.

Do not automatically dump the entire running Environment to disk and reuse it without controls. A snapshot could contain decrypted secrets, transient values, invalid properties, or configuration belonging to another instance.

A last-known-good copy needs metadata:

| Metadata | Purpose |
|---|---|
| Application | Identifies the service |
| Profile | Identifies the environment |
| Label/commit | Reproduces the configuration content |
| App version | Confirms schema compatibility |
| Timestamp | Tracks snapshot age |
| Checksum/signature | Detects content tampering |
| Key/secret reference version | Identifies secret dependencies |
| Approval/source | Traces the approver or release pipeline |

Use a snapshot only if it is verified, within the allowed age limit, and compatible with the running application version.

## 10. Config Server and the Git Backend Also Need High Availability

Configuration retrieval depends on at least two layers: the Config Server endpoint and the backend Config Server reads from.

~~~mermaid
flowchart TD
    A["Config Clients"] --> B["Internal load balancer / DNS"]
    B --> C1["Config Server replica A"]
    B --> C2["Config Server replica B"]
    C1 --> G["Git repository / mirror"]
    C2 --> G
    C1 --> S["Secret/key provider"]
    C2 --> S
~~~

Key principles:

- Run multiple Config Server instances behind an internal load balancer.
- Keep security configuration, encryption key access, and repository policies identical across replicas.
- Use an HA Git service or synchronized mirror.
- Verify Git reachability, credentials, TLS, and labels on each Config Server.
- Do not assume one replica's local clone guarantees other replicas hold the same revision.
- Use health/readiness checks reflecting the ability to serve required configuration, not just process liveness.
- Set sensible timeouts and connection pools for Git/backend calls.

If upstream Git loses connectivity, Config Server may hold a local clone from an earlier fetch, though serving capability and freshness depend on clone state, fetch/pull configuration, and version. Do not treat the local clone as a guaranteed durable cache without testing that scenario.

### Consistency across replicas must be checked

A load balancer can route requests across multiple Config Servers. If replicas sit on different revisions, two instances requesting the same application/profile/label may receive different values.

To prevent this:

- Prefer immutable labels such as commits or released tags.
- Track the revision served by each replica.
- Avoid using continuously moving branches for rollouts requiring exact reproducibility.
- Verify repository clone/fetch after Git recovers.
- Return a replica to the pool only once it serves the expected revision and passes readiness checks.

## 11. Readiness and Liveness When the Configuration Source Is Lost

Readiness decides whether an instance should receive traffic. Liveness determines whether the process is alive and needs a restart. Do not use the same criteria for both.

A commonly appropriate strategy:

| State | Readiness | Liveness |
|---|---|---|
| New instance has not retrieved mandatory config | Not ready or startup fails | Do not restart repeatedly solely because external Config Server is failing |
| Existing instance has valid last-known-good | Can stay ready while reporting degraded | Healthy if the process operates normally |
| Configuration exceeds maximum policy age | Not ready if business logic must not use stale config | Process can still remain live |
| Refresh fails but old snapshot is safe | Can continue serving under degraded policy | Healthy |
| Critical bean failed, process cannot serve | Not ready | Fail liveness only if the process truly cannot recover |
| Config Server recovered and client loaded successfully | Ready after business checks | Healthy |

Do not make liveness directly depend on an external Config Server if doing so triggers continuous restarts across all instances during a Config Server outage. Restart loops destroy working snapshots and can turn a configuration incident into a system-wide outage.

### Tracking configuration age

Applications can record custom metadata upon a successful config fetch:

- <code>config.last-successful-fetch</code>
- <code>config.revision</code>
- <code>config.source</code>
- <code>config.age-seconds</code>
- <code>config.refresh.failure.count</code>

These names are illustrative metric/metadata examples, not default properties provided automatically by Spring Cloud Config. Never store secrets or the entire Environment in metrics.

From these, readiness can enforce a policy such as: continue serving while config age is below a threshold; transition to degraded or not ready once exceeded. Thresholds should reflect configuration type and business risk.

## 12. Scaling Out and Rolling Restarts During an Outage

Suppose a service has four replicas, all running with valid configuration. Config Server suffers an outage.

| Action | Possible Outcome |
|---|---|
| Keep the existing four replicas | They can keep serving using in-memory snapshots |
| Scale from four to six | The two new replicas may fail startup if remote config is mandatory |
| Restart one replica | That replica must re-fetch; it may fail to become Ready |
| Restart all four | Risk of losing all active serving capacity |
| Send busrefresh | Event may be received, but config fetch fails |
| Wait for Config Server recovery then scale | New replicas can start after verifying the source is ready |

During an outage, avoid rolling restarts just to "refresh into sync" unless a verified alternative configuration source exists. Keeping stable replicas running is often the lower-risk choice.

### Decision workflow

1. Determine the number of ready replicas and remaining capacity.
2. Confirm which configuration revision they are currently using.
3. Assess whether continuing with that revision is safe.
4. Pause unnecessary deployments, scale-downs, and restarts.
5. Restore Config Server or the Git backend.
6. Verify Config Server revision and readiness.
7. Start or restart one canary.
8. Verify Environment values, binding, and business flows.
9. Resume rollout in batches.

## 13. Handling Secrets and Credentials When Config Server Loses Its Source

Secrets may come from Config Server decryption, Vault, a cloud secret manager, or a separate credential system. Do not lump all cases under "configuration is still in memory."

For static secrets bound into beans, the process can retain in-memory values after Config Server loses connectivity. For dynamic secrets with leases, credentials can expire even while the Environment still holds the old string. Databases or brokers may reject expired/revoked credentials.

Distinguish clearly:

- **Config Server outage:** unable to fetch new property sources.
- **Secret provider outage:** unable to fetch new secrets or renew leases.
- **Credential expiry/revocation:** held values are no longer accepted by dependencies.
- **Certificate expiry:** TLS handshakes can fail even while the application retains old configuration.

For dynamic secrets, track lease TTL and renewal status separately. If renewal fails before a safe threshold, transition the instance to degraded/not-ready per policy; do not assume old snapshots work indefinitely.

## 14. Recovery After the Configuration Source Returns

Once Config Server and Git are operational again, do not immediately issue a system-wide refresh without verifying the source is stable.

Recovery procedure:

1. Check health/readiness of all Config Server replicas.
2. Check Git backend, credentials, TLS, and label/commit.
3. Confirm replicas serve the expected revision.
4. Test an Environment request using a representative application/profile.
5. Validate candidate configuration with the exact application version.
6. Refresh or restart one canary.
7. Verify Environment, config properties, secret access, and business flows.
8. Expand batch by batch while monitoring errors and latency.
9. Resume paused scaling/deployments.
10. Record any instances still running an old revision or local fallback.

If the new configuration introduces schema changes, do not run a broad refresh before confirming all running application versions are compatible. A recovered configuration source does not mean every new value is immediately safe to apply.

## 15. Illustrative Scenario: Config Server Down for 20 Minutes

Suppose `orders-service` is running four replicas on label <code>release-2026.11.20</code>. Config Server loses connectivity to Git and the load balancer for 20 minutes.

- The four existing replicas keep handling requests using their loaded Environment.
- One Pod crashes and is recreated by the orchestrator. The new Pod cannot fetch remote config; if the import is mandatory, startup fails after retries.
- Three replicas remain. Do not restart the remaining three just to retry.
- The autoscaler tries to scale up to six replicas, but the two new replicas also cannot become Ready.
- The operator checks the active revision and confirms the old configuration remains safe for the duration of the outage.
- Config Server recovers and all replicas serve the same label/commit.
- One canary is started and verified first.
- Once the canary is Ready and smoke tests pass, scale out in batches.
- Finally, allow rolling out new configuration if a validated candidate exists.

If the old configuration is no longer safe—for example, credentials were revoked—keeping old processes alive does not guarantee service either. In that case, prioritize business safety policy: transition to not-ready, halt sensitive operations, or switch to a verified independent secret source.

## 16. Configuration Source Fault-Tolerance Checklist

- [ ] Identified whether clients use Config Data API or legacy bootstrap.
- [ ] Mandatory vs. optional imports chosen per business requirements.
- [ ] Mandatory properties validated before instances accept traffic.
- [ ] Bounded retries, backoff, and timeouts configured appropriately.
- [ ] No infinite retries on invalid credentials or non-existent paths.
- [ ] Understood that running processes hold an in-memory snapshot lost on restart.
- [ ] Do not assume Config Client automatically persists last-known-good to disk.
- [ ] Optional imports have a safe local fallback and a clear degraded mode.
- [ ] Immutable revisions/labels and metadata exist to trace running configuration.
- [ ] Refresh failures are monitored separately from Config Server connectivity.
- [ ] Canary validation precedes wide refreshes or rollouts.
- [ ] Config Server runs multiple replicas with an appropriate Git backend/mirror.
- [ ] Revision consistency verified across Config Server replicas.
- [ ] Readiness reflects business serving capability and configuration age.
- [ ] Liveness does not cause restart loops solely due to an external configuration service outage.
- [ ] Dynamic secret leases and credential expirations monitored separately.
- [ ] Plan exists to pause scaling/restarts during outages.
- [ ] Practiced recovery, canary, rolling restart, and fallback drills.

Running applications can usually continue using configuration already loaded in the Environment when Config Server loses connectivity, whereas new instances must fetch configuration fresh or use a pre-designed fallback. Resilience therefore goes beyond Config Server replica count: it requires explicitly defining mandatory/optional imports, retries, last-known-good, readiness, configuration age limits, and recovery procedures. By keeping healthy running instances stable, avoiding restart loops, and scaling only after a canary verifies source recovery, teams can minimize outage impact while preserving business safety.
