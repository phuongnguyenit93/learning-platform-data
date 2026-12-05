# Git, Vault, or Broker Outages and Their Impact on Each Flow

Spring Cloud Config often depends on multiple external systems: Git stores application configuration, Vault supplies secrets, and RabbitMQ or Kafka delivers refresh events over Spring Cloud Bus. When one dependency fails, the impact is not uniform. Git may become unreachable while Config Server still serves from its local clone; a sealed Vault can cause requests containing secrets to fail; a broker outage can disrupt distributed refresh flows while the direct configuration API keeps running.

To design availability properly, you must separate each flow: applications fetching configuration at startup, applications refreshing directly, Config Server publishing refresh events via Bus, and Config Server reading secrets from Vault. You need to know which dependencies sit on each flow's path, what data remains cached, when the system fails fast, and how to verify convergence after a dependency recovers.

## 1. Map of Flows and Dependencies

A typical deployment follows this conceptual architecture:

```text
                         +------------------+
                         | Git repository   |
                         +---------+--------+
                                   |
                                   v
+-------------+        +-----------+------------+       +----------------+
| Config      |------->| Spring Cloud Config   |------>| Vault cluster  |
| Client      | HTTP   | Server                 | HTTPS | secrets        |
+------+------+        +-----------+------------+       +----------------+
       ^                            |
       |                            | publish refresh event
       |                            v
       |                  +---------+----------+
       +------------------| RabbitMQ / Kafka  |
         receive event    | Spring Cloud Bus  |
                          +--------------------+
```

| Flow | Required Components on Path | Dependencies Not Directly Involved |
|---|---|---|
| Startup Config Data | Config Client → Config Server → Environment Repository | Broker is not needed if only fetching configuration over HTTP |
| Direct refresh | Client refresh endpoint → Config Server → repository | Broker is not needed |
| Distributed refresh | Git webhook or operator action → Config Server → broker → clients | Broker is a mandatory hop for Bus fan-out |
| Secret reads | Config Server → Vault, or client reading Vault per separate architecture | Git may be uninvolved if secrets reside entirely in Vault |
| Health/diagnostics | Health indicator, repository probe, broker/Vault/Git metrics | A single overall health check does not replace checking each flow |

Do not collapse every dependency into a single "Config Server UP/DOWN" state. Separately measure the ability to serve cached configuration, fetch new revisions, read secrets, and broadcast events to all clients.

## 2. When the Git Repository Becomes Unreachable

### Git fails before Config Server's initial clone

A Config Server using a Git backend normally clones the repository on the first request (lazy clone). Consequently, Config Server can start up successfully even with an invalid URI, expired credentials, or a downed Git host. The error surfaces only when a client requests configuration from that repository.

If you want to detect errors before accepting traffic, enable `clone-on-start`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          clone-on-start: true
```

When enabled, Config Server clones the repository at startup and can fail fast if Git is unreachable. This increases startup dependence on Git, while ensuring readiness reflects backend configuration errors early.

### Git fails after Config Server has successfully cloned

After cloning, Config Server keeps a local working copy. If the Git server loses connectivity, Config Server can still serve the applications/profiles/labels present in that working copy. This is an important caching mechanism to preserve configuration read availability during a Git outage.

The consequence is that the system may continue operating with stale configuration. A client refresh does not automatically guarantee fetching a new commit: if the remote fetch fails, Config Server may still return the latest clone it holds. Monitor the returned revision/commit and surface stale status, avoiding reporting "latest refresh succeeded" solely because the endpoint returned HTTP 200.

Related properties:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          clone-on-start: true
          refresh-rate: 15
          force-pull: true
```

- `refresh-rate` is measured in seconds. The default `0` means Config Server attempts to fetch from Git on every request; positive values throttle fetch frequency; negative values disable repository refresh.
- `force-pull` defaults to `false`. When enabled, the server discards local changes in the working copy and forces it to match the remote. Only enable when the working copy is not used for manual edits; avoid losing intentional local changes.
- `clone-on-start` helps catch errors early, but does not guarantee the clone stays fresh after Git loses connectivity.

If a Git outage persists, Config Server continues serving the last available revision. Once Git recovers, the next fetch updates the working copy. If `refresh-rate` is set too high, the delay from Git recovery until new configuration becomes visible can also stretch out.

### Config Server restarts while Git is still down

This differs from a Git outage occurring after a clone. If the server restarts and the local working copy is gone (such as a new container, new Pod, or cleared temporary directory), lazy clone cannot retrieve the repository. The first request will fail; if `clone-on-start` is enabled, Config Server itself may fail to start.

Therefore, do not assume the Git cache survives across every restart. With containers/Kubernetes, explicitly decide whether the working directory uses a persistent volume. Typically you should treat the local clone as a disposable cache rebuildable from the remote, while keeping Git sufficiently available to rebuild caches. If you must serve stale configuration across a restart while Git is down, implement a persistent working-copy strategy and test its recovery.

### Multiple Config Server instances and divergent working copies

Each Config Server instance may have its own local clone. If Git goes down after instances cloned at different times, instance A may hold a newer commit than instance B. A load balancer can cause the same client to receive two different configuration versions depending on which instance handles the request.

To reduce this risk:

- Configure all instances with the same Git URI, branch/label, and credentials.
- Align fetch intervals and monitor the commit SHA on each instance.
- Use readiness checks to exclude instances lacking the required repository or label.
- Do not manually edit local working copies.
- If using a `file:` URI pointing directly to a local repository, all instances must see the same filesystem; for HA deployments, Spring documentation recommends using a remote Git repository over SSH/HTTPS so each server maintains its own local clone instead of concurrently operating on a single local repository.

## 3. When Vault Becomes Unreachable

Vault typically stores passwords, API keys, certificates, or restricted-access values. Config Server can use Vault as an Environment Repository, or resolve certain properties via `{vault}` syntax. Both approaches share the dependency, though failures manifest differently.

### Vault backend as the configuration source

When Config Server runs with the Vault profile, the server connects to Vault to read paths and keys matching the application/profile. If Vault is unavailable, sealed, the token expires, ACLs deny access, or requests time out, Config Server cannot retrieve those values.

Example Vault backend configuration:

```yaml
spring:
  profiles:
    active: vault
  cloud:
    config:
      server:
        vault:
          host: vault.service.internal
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          kv-version: 2
          authentication: TOKEN
          token: ${VAULT_CONFIG_TOKEN}
          timeout: 5
```

Tokens must be issued via a managed authentication mechanism; never store a token inside the very Vault path it needs to read. Spring Cloud Config supports token auth by default and other methods such as AppRole, LDAP, JWT, and Kubernetes Auth when the appropriate Spring Vault Core support is present.

If a token is revoked, its TTL expires, or a policy changes, errors typically surface as authentication/authorization failures rather than network errors. Retrying cannot fix an invalid token or a policy missing permissions. Distinguish `401/403` from timeouts, `5xx`, sealed status, and path errors.

### Vault HA: active, standby, and load balancers

Vault HA typically has one active node and standby nodes. Standbys can forward requests to active or redirect clients depending on configuration and cluster state. If active fails, an eligible standby can be elected/promoted to active.

The `/v1/sys/health` endpoint returns important default codes:

| HTTP status | Vault State | Operational Meaning |
|---:|---|---|
| `200` | Initialized, unsealed, active | Active node serving traffic |
| `429` | Unsealed standby | Standby node; should not be treated as cluster-wide failure if forwarding works |
| `473` | Performance standby | Can serve some read requests in Vault Enterprise; verify configuration and client/LB capabilities |
| `474` | Standby cannot reach active | Node is no longer operating properly in the HA cluster; alert required |
| `501` | Not initialized | Vault has not been initialized |
| `503` | Sealed | Sealed node cannot serve secrets |

Do not configure a load balancer with a naive rule like "any code other than 200 means dead node." `429` can be a healthy standby; `473` can be a valid performance standby. Conversely, if Config Server or a health checker does not follow redirects/forwarding as expected, it may report Vault DOWN even when the cluster is healthy. Use endpoint/LB policies suited to the active/standby model, and test actual secret read requests along the exact path Config Server uses.

A common option is placing a load balancer in front of Vault that routes requests to the active node. If allowing performance standbys to serve read-only traffic, mark `473` as healthy only after verifying Vault version, license, policy, and client support. Never mark `474` or `503` as healthy just to keep dashboards green.

### Vault failure when Config Server uses a composite repository

If the Environment Repository is a composite combining Git and Vault, by default any error fetching data from one repository fails the entire composite request. This is fail-closed behavior: Config Client does not receive an Environment missing an expected source.

You can set:

```yaml
spring:
  cloud:
    config:
      server:
        fail-on-composite-error: false
```

When `fail-on-composite-error` is disabled, the composite can continue returning working repositories. This helps if one source is truly optional, yet is especially dangerous when Vault holds mandatory passwords or tokens. Applications could start with missing secrets, fall back to defaults, or receive an inconsistent partial configuration.

Do not set `false` simply to keep HTTP endpoints returning responses. If using partial responses, identify which repositories are optional, which properties depend on them, what validation prevents applications from running without secrets, and what alerts flag the degraded state. For critical secrets, prefer failing explicitly.

### `{vault}` placeholders and secret resolution failures

Config Server can also resolve a property using the `{vault}:path/to/secret#key` placeholder. If the path does not exist, permissions are missing, or Vault is unreachable, Spring Cloud Config documentation notes the property is marked `invalid.` with value `<n/a>`. Applications need validation to catch this immediately during configuration binding; never let the `<n/a>` string slip into database connections or authorization headers.

### KV secrets and dynamic leases are not the same

Vault KV typically returns a static value by version; re-reading fetches the current value at that path. Dynamic secrets such as database credentials have a TTL/lease and can be revoked upon expiration. The Spring Cloud Config Vault backend is primarily a backend for reading configuration/secrets; do not assume it provides full renewal/rotation lifecycle management for dynamic credentials already returned to applications.

If applications must renew leases themselves and swap credentials when Vault issues new secrets, use Spring Vault/Spring Cloud Vault lease lifecycle mechanisms or Vault Agent as suited to your architecture. Independently verify token expiration times, secret leases, configuration refresh intervals, and connection pool/database credential rotation capability. A single Config refresh does not prove an old lease was renewed or that a connection pool rotated its credentials.

## 4. When the RabbitMQ or Kafka Broker Fails

Spring Cloud Bus uses Spring Cloud Stream to publish events such as `RefreshRemoteApplicationEvent` through a broker. Config Server and participating Config Clients need the binder configured and connectivity to the appropriate broker.

### Broker fails at application startup

Config Client fetching configuration directly over HTTP and Bus connecting to the broker are two separate steps. A client can retrieve Config Data from Config Server successfully and still encounter an error when the Bus binder tries to create bindings.

Startup behavior depends on the binder and retry/late-binding configuration. Spring Cloud Stream provides `spring.cloud.stream.bindingRetryInterval`, defaulting to 30 seconds; setting it to `0` can cause the application to fail if the binder does not support late binding and the broker is not ready. Do not assume all Rabbit/Kafka binders handle startup identically. Inspect binding logs and documentation for the binder in use.

If Bus is not a mandatory dependency for serving business requests, consider separating Bus readiness from core API readiness. If policy requires every instance to receive distributed refreshes before accepting traffic, keep startup/readiness unready until binding succeeds.

### Broker fails after applications are running

When the broker loses connectivity:

- The Config Server API can still return Environments over HTTP if Git/Vault backends remain healthy.
- A client can still refresh directly via `/actuator/refresh` if it can call Config Server.
- `/actuator/busrefresh` needs to publish events through the broker; fan-out may fail or be delayed.
- A Git webhook calling Config Server `/monitor` may be received, while the Bus event publish step fails to complete. Check responses and logs, then redeliver or re-trigger refresh once the broker recovers.
- Clients that have not received the event keep using values currently in their Environment/beans; new configuration in Git/Vault does not appear in beans merely because the backend was updated.

Do not treat the broker as a configuration data source. Git/Vault is the source of truth; Bus merely delivers signals for clients to re-read that source. After broker recovery, perform controlled event replay or direct refreshes and verify every instance has converged. Never assume all events lost during a broker outage will automatically replay.

### Designing broker HA

The broker itself must also be deployed in its own HA topology:

- For RabbitMQ, use a cluster with quorum queues/replication and configure publisher confirms, consumer acknowledgements, TLS, and credentials per RabbitMQ binder guidance.
- For Kafka, configure replication factor, `min.insync.replicas`, producer acknowledgements, and enough brokers to tolerate failures per topology; use a compatible Kafka binder.
- Place brokers close to workloads, manage DNS/load balancers, and enforce connection limits.
- Monitor queue depth/lag, consumers, connection churn, publish failures, and event delivery latency to clients.
- Test single-node loss, leader loss, network partitions, and broker recovery in staging.

These are middleware/binder configurations; merely adding `spring-cloud-starter-bus-amqp` or `spring-cloud-starter-bus-kafka` does not create an HA broker cluster.

## 5. Impact Table When Each Dependency Fails

| Outage | Config Client Startup | Direct Refresh | Refresh via Bus | Data Still Usable |
|---|---|---|---|---|
| Git down after Config Server already cloned | Can start using local clone | May return stale configuration from clone | Event may still publish; clients re-read stale copy | Last Git revision in working copy |
| Git down before initial clone | Configuration request fails; fail-fast may halt client | Cannot fetch configuration | Bus cannot fix Git failure | Only default/local config if policy allows |
| Git down and Config Server restarts losing clone | Backend cannot be rebuilt; requests fail | No local copy available to serve | Events cannot fetch new configuration | No cache if cache was lost |
| Vault down or sealed | Requests needing Vault fail | Secret refresh fails | Bus may publish event but clients cannot retrieve new secrets | Secrets/beans already in process may keep working temporarily; not guaranteed across restarts |
| Vault token expired or ACL revoked | Authentication/authorization error | Secret read error | Events do not fix credentials | Avoid infinite retries; issue valid token/policy |
| Composite Git + Vault, Vault down | Entire request fails by default | Refresh fails | Event may arrive but fetch fails | Client keeps old configuration while process stays alive |
| Broker down before startup | Config HTTP may succeed; Bus binding may retry or fail startup depending on binder | Direct refresh can still work | Cannot fan out via Bus | Existing Environment and HTTP backend |
| Broker down at runtime | Does not affect HTTP Config reads if broker is not in startup gate | Can still refresh each client directly | Cannot distribute events | Clients retain current values until refreshed |
| Config Server instance down | Client needs another instance or fails startup | Client needs a living server | Bus may still deliver events but client cannot reach Config Server | Config Data held in process |
| One Config Server replica has stale Git clone | Clients may get different config depending on instance | Refresh may produce inconsistent results | Bus broadcasts to all, yet each client may fetch from a different replica | Each replica's local clone |

This table describes typical behavior, not a guarantee for every setup. Actual results depend on `fail-fast`, `optional`, retries, local clones, composite policy, Vault auth, binder, and topology.

## 6. Designing Fail-Fast, Retries, and Fallback

### Config Client cannot connect to Config Server

With Config Data import, omit the `optional:` prefix to treat Config Server as a mandatory dependency. If missing configuration is acceptable, use `optional:configserver:` and ensure safe defaults. Retries can be enabled when the server is intermittently unavailable:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
```

With Config Data import, retry parameters can also be passed on the import URI per your version's syntax, especially when imports reside in profile-specific files. Check your release train's Config Client documentation; do not copy legacy bootstrap syntax blindly.

### Multiple Config Server URLs

Config Client can use multiple URLs for Config Server instance redundancy:

```yaml
spring:
  cloud:
    config:
      uri: https://config-a.internal,https://config-b.internal
      multiple-uri-strategy: always
```

With `spring.cloud.config.uri`, URLs are tried in order. `multiple-uri-strategy: always` allows trying the next URL when the prior call fails; `connection-timeout-only` restricts fallback to cases where the server is down or connection timeouts occur. For instance, 401/500 errors normally do not trigger trying another server under `connection-timeout-only`.

With the Config Data API, multiple `configserver:` import locations can be declared. Handling differs from `spring.cloud.config.uri`: imports are processed in order and later imports can take higher precedence; `spring.cloud.config.multiple-uri-strategy` does not apply to the `spring.config.import` list. Per current documentation, `fail-fast=true` may cause the client to fail immediately when the first location fails; when `false`, the client may continue trying URLs. Test exact behavior on your project's Spring Cloud Config version.

### Retry does not replace circuit breakers and validation

Retries fit transient network failures. Retries cannot fix:

- Invalid Git credentials or non-existent branch/label.
- Expired Vault token, policy missing permissions, or deleted secret path.
- Invalid broker credentials or mismatched TLS configuration.
- YAML/properties syntax errors or values failing validation.
- A backend returning data incompatible with the application's schema.

Set finite timeouts, exponential backoff, and attempt caps. Avoid synchronized retries without jitter when many clients start simultaneously, as this can create a retry storm against Git, Vault, or the broker.

## 7. Health Checks Must Validate the Right Flow

Config Server provides a Health Indicator that checks `EnvironmentRepository`. By default, the indicator queries application `app`, profile `default`, and the repository's default label. This may be insufficient if production uses only specific applications/profiles/labels.

You can explicitly declare repositories to check:

```yaml
spring:
  cloud:
    config:
      server:
        health:
          repositories:
            order-prod:
              name: order-service
              profiles: prod
              label: main
            payment-prod:
              name: payment-service
              profiles: prod
              label: release
```

Health checks should verify representative, critical combinations rather than scanning every repository on every probe. With a composite repository, health can go DOWN if one backend fails under `fail-on-composite-error`. If partial responses are allowed, expose dedicated metrics showing which backend is missing.

On the Config Client side, the Config Health Indicator attempts to load configuration from Config Server and caches the result for a default TTL; do not treat a cached health result as proof that the dependency is healthy right now. Tune the TTL according to monitoring needs and server call overhead.

Do not use a single health endpoint to answer every question. Separate:

- **Liveness:** whether the process is alive and can self-recover; do not restart all Pods merely because Git/Vault is temporarily down.
- **Readiness:** whether the instance can serve business traffic with its current configuration and required dependencies.
- **Dependency health:** whether Git fetch succeeds, Vault reads secrets, broker publishes/consumes, and Config Server returns the expected revision.

If liveness depends directly on Git/Vault, an external outage can trigger mass Pod restarts, wiping local caches and amplifying the incident.

## 8. Tracking Stale State and Post-Recovery Convergence

During a dependency outage, what matters is not only whether endpoints respond, but also which configuration version is actively in use.

Track these signals:

| Signal | Meaning |
|---|---|
| Git commit SHA / label being served | Identifies the actual revision Config Server returns |
| Timestamp of last successful Git fetch | Detects how stale the local clone has become |
| Vault `/sys/health` status | Distinguishes active, standby, performance standby, sealed, and detached nodes |
| Vault authentication/permission errors | Detects expired tokens, revoked access, or broken policies |
| Broker connection and publish failures | Shows whether refresh events can be dispatched |
| Bus event trace and acknowledgement | Confirms events were sent and which instances responded |
| Per-instance refresh timestamp | Identifies clients that have not converged |
| Config Environment version on clients | Compares active configuration against the target revision |

Spring Cloud Bus can enable tracing:

```yaml
spring:
  cloud:
    bus:
      trace:
        enabled: true
```

Then inspect `/actuator/bustrace` if the endpoint is exposed and secured. Default tracing may use an in-memory repository; for long-term auditing, integrate a persistent TraceRepository or ship events to centralized observability. Never expose trace endpoints publicly, as they can leak topology and instance identities.

After Git/Vault/broker recovers:

1. Confirm the dependency is genuinely healthy via a test read request using the same identity/policy as the application.
2. Confirm Config Server is reading the expected commit/secret version.
3. Re-send webhooks or refresh events if prior notifications may have failed.
4. Check Bus publish and acknowledgements, or trigger direct refreshes on individual instances.
5. Verify Environment and configuration beans on clients.
6. Close the incident only once all critical instances have converged or been restarted/rolled out as planned.

## 9. Incident Response Runbooks by Dependency

### Git repository

1. Check DNS, network, TLS certificates, SSH host keys, and credentials directly from the Config Server Pod/host.
2. Check Git URI, branch/label, read permissions, and remote status.
3. Inspect fetch/clone logs, commit SHA, and working directory on each Config Server instance.
4. If local clones remain valid, decide whether serving stale configuration is acceptable within the allowed window.
5. If clones are missing or corrupted, restore Git before restarting dependent instances.
6. Once Git is back up, fetch/reload and verify identical revisions across all replicas.

### Vault

1. Call `/v1/sys/health` and distinguish standby codes from sealed/unhealthy HA states.
2. Check active node, forwarding/redirects, load balancer, and cluster address.
3. Check token, auth method, TTL, namespace, KV engine version, path, and policy.
4. Perform a test read of a controlled secret using the exact credentials Config Server uses.
5. If using composite repositories, check `fail-on-composite-error` and decide whether partial responses are permitted.
6. After recovery, re-read secret versions and verify applications are no longer using expired credentials.

### RabbitMQ/Kafka broker

1. Check DNS, TLS, credentials, network routes, and broker cluster quorum/leader status.
2. Check whether the Spring Cloud Stream binder created bindings; inspect `bindingRetryInterval` and reconnect logs.
3. Check publish failures, queue/consumer lag, partition ISR, or RabbitMQ quorum health.
4. Confirm Config Server and every client share the same destination/topic and valid Bus IDs.
5. When the broker recovers, replay refresh events or use direct refresh endpoints.
6. Inspect traces/acks and revisions on every instance; do not rely solely on the HTTP response of the event-triggering endpoint.

## 10. Fault-Tolerance Testing Scenarios

Do not wait until production to learn how Git caching or Bus behaves. Create fault-injection tests in staging:

| Scenario | How to Inject Fault | Outcome to Observe |
|---|---|---|
| Git down after clone | Block outbound traffic to Git host | Config Server keeps serving local clone; revision does not advance |
| Git down before clone | Clear test clone and block Git | `clone-on-start` fails at startup or lazy clone fails on first request |
| Restart Config Server while Git down | Delete Pod/cache then restart | Verify server without a clone cannot serve the repository |
| Divergent replica Git caches | Temporarily block fetch on one replica | Health/metrics detect revision skew; LB does not mask divergence |
| Vault standby | Route request through standby | Verify forwarding/redirect or LB routes correctly |
| Vault sealed | Seal node in test environment | Secret requests fail explicitly; no unsafe dummy/default secrets returned |
| Vault token revoked | Revoke test token | Config Server reports auth error; alerts and token re-issuance workflow work |
| Broker down at startup | Stop broker before starting client | Verify binding retry/fatal behavior per binder and readiness policy |
| Broker down at runtime | Block broker connectivity | HTTP Config fetch/direct refresh keep working; Bus fan-out fails or delays |
| Broker leader/node failover | Stop one broker node | Cluster recovers within RTO; post-recovery Bus events reach all clients |
| Composite Vault failure | Block Vault while Git stays up | By default entire composite request fails; if partial is enabled, verify validation blocks missing secrets |

For each scenario, record RTO (recovery time), RPO (acceptable data loss/staleness), active revision, required manual actions, and incident exit criteria.

## 11. Common Design Pitfalls

| Design | Risk | Adjustment |
|---|---|---|
| Checking only that Config Server process is alive | Server may be unable to read Git/Vault | Probe critical application/profile/label combos and dependency metrics |
| Enabling `clone-on-start` without a Git HA strategy | Git outage prevents Config Server from starting | Consider persistent local clones, HA Git remotes, and appropriate readiness |
| Treating local clones as source of truth | Replicas serve differing revisions or lose cache on Pod replacement | Remote Git is source of truth; track commits and rebuild clones cleanly |
| Letting composite continue when Vault is down without validation | Clients receive Environments missing secrets | Keep fail-closed for mandatory secrets or validate to block startup |
| Treating Vault standby `429` as cluster DOWN | LB evicts all nodes even when forwarding works | Use Vault health semantics and test active/standby routing |
| Sharing one long-lived Vault token across all clients | Large blast radius, hard to rotate and audit | Per-service tokens, least-privilege policies, auth methods, and rotation |
| Adding only the Bus starter and assuming HA | A single broker remains a single point of failure | Design RabbitMQ or Kafka clustering/replication |
| Treating `/busrefresh` 200 as proof all clients updated | Events may not arrive or client fetches may fail | Verify traces/acks and per-instance revisions |
| Using infinite retries | Retry storms and prolonged outages | Timeouts, backoff, attempt limits, jitter, and alerts |
| Liveness depending on Git/Vault/Broker | Outage triggers mass Pod restarts, wiping caches | Separate liveness, readiness, and dependency health |

## 12. Production Readiness Checklist

| Item | Pass Criteria |
|---|---|
| Git backend | Remote HA, read-only credentials, deliberate `clone-on-start` choice, understood cache and `refreshRate` |
| Git consistency | Revision observed on every Config Server replica; no manual working copy edits |
| Vault HA | Active/standby, storage/quorum, unsealing, forwarding, and load balancer tested |
| Vault auth | Tokens/roles have explicit TTL and policies; rotation/revocation runbooks exist |
| Secret failure | Composite policy and validation prevent applications from running without required secrets |
| Broker HA | RabbitMQ/Kafka cluster has replication/quorum and binder reconnection tested |
| Bus fan-out | Trace/ack or equivalent observability in place; replay process exists after outages |
| Config Server HA | Multiple replicas with uniform configuration, backend access, and encryption keys |
| Client failover | Multiple Config Server URIs/discovery or LB; version fallback semantics verified |
| Startup policy | Fail-fast/optional/retry tailored to mandatory vs. optional configuration |
| Health | Liveness, readiness, backend health, and freshness/revision separated |
| Observability | Git fetch age, Vault status/auth errors, broker publish/lag, per-instance refresh age |
| Recovery | Runbooks for Git, Vault, and broker plus post-recovery convergence checks |
| Fault testing | Tested Git outage, Vault standby/seal, broker outage, and replica failover in staging |

## 13. Principles to Remember

- A Git outage after cloning does not necessarily stop Config Server from serving; the server may return its stale clone. A Git outage before cloning or after losing the local cache causes configuration requests to fail.
- `clone-on-start` detects Git errors early; `refresh-rate` controls fetch frequency; working copies across multiple replicas can diverge in revision.
- A Vault outage directly impacts secret retrieval flows. Expired tokens, wrong ACLs, sealed nodes, and missing paths are distinct failure types that cannot all be solved by the same retry logic.
- Vault standby `429` does not necessarily mean a broken cluster; `473` can be a performance standby; `474` and `503` must be treated as serious signals.
- Composite repositories fail by default when one backend fails; disabling `fail-on-composite-error` can produce Environments missing secrets and requires validation and monitoring.
- Spring Cloud Bus requires a broker to fan out refresh events; a downed broker does not by itself break the Config Server HTTP API or direct per-client refreshes.
- Bus events are signals while Git/Vault remain the data sources; after an outage you must replay/refresh and verify convergence on every instance.
- Broker HA must be engineered at the RabbitMQ/Kafka layer; the Bus starter does not create replication or quorum on its own.
- Health checks must test the right application/profile/label and critical dependencies; liveness should not depend on all external backends.
- Track revisions, secret versions, Bus acknowledgements, and refresh timestamps to distinguish "serving traffic" from "serving the latest data."

Git, Vault, and broker outages affect different segments of the configuration pipeline. Git generally governs configuration freshness and can be cushioned by local clones; Vault governs secret availability and must fail closed when sensitive data is missing; the broker governs refresh event distribution without replacing the direct configuration API. By separating flows clearly, engineering HA per dependency, and verifying post-recovery convergence, teams can keep services operating safely while knowing exactly which revision and secrets every application is running.

## References

- [Spring Cloud Config — Git Backend and Local Working Copy](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Vault Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/vault-backend.html)
- [Spring Cloud Config — Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html)
- [Spring Cloud Config — Health Indicator](https://docs.spring.io/spring-cloud-config/reference/server/health-indicator.html)
- [Spring Cloud Config Client — Fail Fast, Retry and Multiple URLs](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Bus — Quickstart](https://docs.spring.io/spring-cloud-bus/reference/quickstart.html)
- [Spring Cloud Bus — Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
- [Spring Cloud Stream — Binding Retry Interval](https://docs.spring.io/spring-cloud-stream/reference/spring-cloud-stream/binding-service-properties.html)
- [HashiCorp Vault — High Availability](https://developer.hashicorp.com/vault/docs/concepts/ha)
- [HashiCorp Vault — `/sys/health` API](https://developer.hashicorp.com/vault/api-docs/system/health)
- [Spring Vault — Credential Rotation and Lease Lifecycle](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
