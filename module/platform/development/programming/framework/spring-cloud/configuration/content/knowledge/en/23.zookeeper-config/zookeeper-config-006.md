# Curator Connections, Reconnection, and Configuration Read Errors

Spring Cloud Zookeeper Config uses Apache Curator to connect to ZooKeeper and read configuration values organized as znodes. In distributed environments, connections can be interrupted by network issues, leader elections, server restarts, or session expirations. Applications need to understand the connection lifecycle, retry policies, and how to distinguish transient errors from configuration/permission errors to avoid unintended startup failures or silently continuing with stale data.

Curator provides the connection and retry management layer for ZooKeeper. Spring Cloud Zookeeper integrates Curator into property source loading; therefore, you must examine both Curator's state and how the Spring Config Client handles failures to read znodes.

## 1. Curator's Role in Spring Cloud Zookeeper Config

Apache Curator is a high-level client library for Apache ZooKeeper. Curator manages connections, sessions, retries, and znode read/write operations. Spring Cloud Zookeeper uses Curator to access configuration data in ZooKeeper and inject matching data into the Spring `Environment`.

Basic configuration reading flow:

1. Spring Boot initializes the Spring Cloud Zookeeper Config integration.
2. Curator establishes a connection to one or more ZooKeeper servers in the connect string.
3. The client authenticates and accesses the configured namespace/root path.
4. Spring Cloud Zookeeper looks up shared, application, and profile contexts.
5. Curator reads znodes containing properties.
6. Spring converts the results into `PropertySource` entries and adds them to `Environment`.

Curator handles ZooKeeper connectivity and operations; Spring Cloud Zookeeper Config handles mapping configuration contexts into property sources. Both layers can raise different errors, so logs should help identify whether a failure lies in connectivity, ZooKeeper permissions, paths, or data parsing.

## 2. Dependency and Connection Configuration

Add the Spring Cloud Zookeeper Config starter to the application:

```gradle
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-zookeeper-config'
}
```

Dependency versions should be managed via the Spring Cloud release train compatible with your project's Spring Boot version. The starter pulls in the required Curator components; normally you do not need to create a second Curator client manually just to read configuration.

Example client configuration:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    zookeeper:
      connect-string: zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181
      config:
        enabled: true
        root: config
        default-context: application
        profile-separator: ","
```

`connect-string` lists the ZooKeeper endpoints that the client can connect to. Ensure DNS, network routes, and firewalls permit workloads to reach those hosts/ports. For a ZooKeeper ensemble, provide a stable list of members rather than relying on a single node that could become a single point of failure.

Bootstrap and Config Data import properties can vary by Spring Cloud Zookeeper generation. Use the configuration loading mechanism supported by your project's release train; Curator connectivity and error classification apply to both approaches.

## 3. Connect String, Sessions, and Timeouts

When diagnosing connectivity, distinguish these timing concepts:

| Concept | Meaning | When Exceeded |
|---|---|---|
| Connection timeout | Time the client waits to establish a connection to a ZooKeeper server. | The current connection attempt fails; Curator may retry according to its retry policy. |
| Session timeout | Duration a ZooKeeper session can lose contact before the server considers the session expired. The effective value is negotiated with the server within server-allowed bounds. | The session may transition to `LOST`; ephemeral nodes tied to the old session are deleted. |
| Operation timeout | Time to wait for a ZooKeeper operation to complete under the client/API mechanism in use. | The operation may report a timeout even though server-side state must be checked to know whether it executed. |
| Retry delay | Pause before retrying an operation or connection. | Increases recovery time but prevents aggressive retry bursts. |

A short connection timeout does not mean a short session timeout. If the network blips briefly, the client may drop a connection while the session remains valid. If contact is lost for too long, ZooKeeper may expire the session and the client must establish a new one.

Do not set the session timeout too low solely to detect failures faster. Internal networks can experience latency during rolling restarts or leader elections; overly low timeouts cause frequent session expirations, losing ephemeral nodes and adding initialization load.

## 4. Curator Retry Policies

Curator uses a `RetryPolicy` to decide whether to retry when an operation encounters a transient error. A common choice is `ExponentialBackoffRetry`: the sleep interval grows with each attempt and is bounded by the configured max retries/cap.

Java example illustrating the Curator API:

```java
RetryPolicy retryPolicy = new ExponentialBackoffRetry(
    1_000,  // base sleep time, milliseconds
    5,      // max retries
    10_000  // max sleep time, milliseconds
);

CuratorFramework client = CuratorFrameworkFactory.builder()
    .connectString("zk-1:2181,zk-2:2181,zk-3:2181")
    .connectionTimeoutMs(5_000)
    .sessionTimeoutMs(20_000)
    .retryPolicy(retryPolicy)
    .build();

client.start();
```

This is a standalone Curator API example to explain retry policies and timeouts. In a Spring Cloud Zookeeper Config application, use the Spring-managed Curator client and configure it via the properties supported by your library version; do not create an extra manual client without a clear need.

Retries help with transient errors like `ConnectionLoss` or certain network timeouts. Retries cannot fix `NoAuth` caused by wrong ACLs, `NoNode` caused by missing paths, or invalid YAML/properties data. Retrying indefinitely on deterministic configuration errors only prolongs startup and masks the root cause.

When many instances start simultaneously, synchronized retries can create a thundering herd. Use bounded retries, appropriate backoff, and jitter if supported; avoid having all clients flood a recovering ensemble concurrently.

## 5. Curator Connection States

Curator emits `ConnectionState` events so applications can track connection lifecycle transitions:

| State | Operational Meaning | Action to Consider |
|---|---|---|
| `CONNECTED` | Client has established a connection and session. | Can perform operations within granted permissions. |
| `SUSPENDED` | Connection temporarily interrupted; client does not yet know if the session is still valid. | Treat write operations as uncertain; avoid assuming state is synchronized. |
| `RECONNECTED` | Connection restored; the session may have survived or been re-established depending on what occurred. | Resynchronize required state and verify watchers/configuration reads. |
| `LOST` | Session has expired or can no longer be continued. | Recreate session-bound resources, check ephemeral nodes, and restore registrations/watches. |

You can observe states using a `ConnectionStateListener`:

```java
curatorFramework.getConnectionStateListenable()
    .addListener((client, state) -> {
        switch (state) {
            case CONNECTED -> log.info("ZooKeeper connected");
            case SUSPENDED -> log.warn("ZooKeeper connection suspended");
            case RECONNECTED -> log.info("ZooKeeper reconnected");
            case LOST -> log.error("ZooKeeper session lost");
        }
    });
```

This snippet illustrates observing a Curator client. If Spring Cloud Zookeeper already creates the client, register listeners via the bean/customizer mechanism supported by your version instead of instantiating another client.

`SUSPENDED` does not prove the session has expired. `LOST` is a more serious signal: ephemeral nodes tied to the previous session no longer exist. If the application uses Curator recipes or watchers, check how the recipe re-registers after a new session is created.

## 6. Watchers and Re-Registration After Reconnect

Traditional ZooKeeper watches are one-shot: after a watch fires, the client must re-register to continue receiving changes. Curator provides recipes and caches such as `NodeCache`, `PathChildrenCache` (legacy APIs), or `CuratorCache` in newer versions to simplify watching and re-registration.

With Spring Cloud Zookeeper Config, the watcher mechanism can monitor configuration contexts and trigger reload/refresh when znodes change. When the connection becomes `SUSPENDED`, the client may temporarily miss events. After `RECONNECTED`, watchers/recipes should resume working; after `LOST`, a new session may require recreating registrations tied to the old session.

Do not automatically assume watchers have recovered solely because logs show `RECONNECTED`. Check the behavior of your running Spring Cloud Zookeeper/Curator version and verify with a test KV change after reconnect.

Refresh also has limits: the watcher detects changes and asks the client to reload property sources, but it does not automatically alter every bean or startup-only resource. For properties requiring a restart, still perform a rollout/restart according to your application lifecycle process.

## 7. Common Categories of Configuration Read Errors

Configuration read errors can be grouped into connection, session, path, permission, and data errors:

| Error/Symptom | Common Cause | Resolution |
|---|---|---|
| `ConnectionLoss` | Connection dropped mid-operation; network issue, server restart, or leader election. | Check ensemble/network, apply bounded retries, and re-read state after reconnect. |
| `OperationTimeout` | Operation did not finish within allowed time; overloaded server or slow network. | Check latency, ensemble health, timeouts, and retry count. |
| `SessionExpired` | Session expired after prolonged disconnect or server no longer accepts old session. | Wait for Curator to re-establish session, restore watchers/ephemeral state, and re-verify data. |
| `NoNode` | Znode path does not exist or context has not been created yet. | Check root, application, profile, and data provisioning workflow. |
| `NoAuth` | ACL denies reading the path or credentials are wrong. | Check auth scheme, identity, and ACLs on each path. |
| `BadVersion` | Operation included a version check but the znode already changed. | Re-read version and resolve conflict rather than blindly retrying writes. |
| Parse/binding error | Data has invalid format or incompatible type. | Inspect znode value and property mapping. |
| Stale values after reconnect | Watcher not re-registered, client not refreshed, or cache not updated. | Verify watches, trigger refresh, and reload property sources. |

Not every ZooKeeper error should be retried. Permission errors and missing-path errors generally require fixing configuration or ACLs; retrying will not make them disappear.

## 8. Distinguishing Startup Errors from Runtime Errors

### Startup Errors

If the Config Client needs ZooKeeper to load mandatory configuration, failing to connect can fail application startup. Decide explicitly:

- Is ZooKeeper configuration required or optional in that environment?
- Are default/local configurations allowed when ZooKeeper is temporarily unavailable?
- Do startup timeouts and retries fit within deployment budgets?
- Do readiness probes mark the instance unready until valid configuration is retrieved?

Do not enable optional mode merely to make deployment pipelines green if the application requires secrets or endpoints from ZooKeeper to operate safely. If fallbacks are allowed, define the exact default values and behavior when configuration is missing.

### Runtime Errors

When connectivity drops after startup, the application can keep running with values already loaded in memory. That does not mean new configuration updates are still arriving. Monitor Curator state, alert on prolonged disconnects, and verify refresh after reconnect.

If the application uses cached values or beans initialized from configuration, successfully re-reading a znode still does not guarantee every consumer switched to the new value. Check bean lifecycles and refresh strategies separately.

## 9. Designing Recovery and Read Error Handling

A recovery workflow can include:

1. Classify the error: connection loss, timeout, session expired, no node, no auth, or parse error.
2. For transient network errors, let Curator apply a bounded retry policy with backoff.
3. Monitor `ConnectionState` to know whether the client is suspended, reconnected, or lost.
4. After reconnect or a new session, verify watchers and caches are active again.
5. Re-read required configuration contexts and confirm current property sources/versions.
6. If data is missing or permissions are wrong, fix paths/ACLs instead of retrying indefinitely.
7. If new configuration is invalid, keep the instance unready or roll back per policy; never silently substitute unsafe defaults.
8. Record outage duration, retry counts, and recovery timestamps for root-cause analysis.

For read operations, retrying is generally safer than for write operations. If a write times out, the client may not know whether the server committed it; re-read the znode/version before resending to avoid duplicate writes or overwriting newer data.

## 10. Connection Security and ACLs

ZooKeeper can protect data using ACLs and authentication mechanisms such as SASL or digest depending on cluster configuration. Clients should only have permission to read the contexts the application requires.

Operational principles:

- Never use a ZooKeeper administrative identity for a runtime Config Client.
- Isolate identities by application and environment when security boundaries require isolation.
- Grant read permissions on required roots/contexts; only configuration pipelines should have write permissions.
- Protect credentials with a secret manager and never commit credentials to Git.
- Use TLS for client-server connections when the ZooKeeper deployment supports and configures it properly.
- Control log read access because exceptions or debug traces can expose paths and configuration data.
- Treat ACL denials as authorization failures rather than broadening `world:anyone` permissions.

If ZooKeeper uses a namespace or `chroot` in the connect string, ensure paths generated by Spring Cloud Zookeeper fall inside the right namespace. `chroot` does not replace ACLs; it only scopes the path space visible to the client.

## 11. Verifying Connectivity and Reading Znodes

Before troubleshooting Spring, verify that the ZooKeeper ensemble is reachable from the application's actual runtime environment. Use `zkCli.sh` or the corresponding admin tool to test the connect string and paths; do not test only from a developer laptop.

Example opening the CLI:

```bash
zkCli.sh -server zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181
```

Inside the CLI, you can inspect paths:

```text
ls /config
ls /config/orders-service
get /config/orders-service/app.payment.timeout
```

The paths above follow the illustrative layout; use your application's actual root/contexts and znode structure. If the CLI cannot connect from the same network environment, resolve DNS, routing, firewall, TLS, or auth before investigating Spring property binding.

Next, check the application side:

1. Verify `spring.cloud.zookeeper.connect-string` is accurate.
2. Verify root, default context, application name, and profile separator.
3. Check Curator connection state and retry logs.
4. Verify ACLs allow reading each path.
5. Check generated property sources and final values in the Spring Environment.
6. Test modifying a non-sensitive znode to verify watcher/reload after reconnect.

## 12. Monitoring and Failure Testing

At minimum, monitor:

- Curator connection states: connected, suspended, reconnected, lost.
- Retry counts and time from disconnect to recovery.
- Read error rates by exception type.
- Znode read latency and property source loading time.
- Session expiration counts and watcher recoveries.
- Age of active configuration compared to the desired version.
- Number of instances that have not yet received updated configuration after a release.

In test environments, simulate these scenarios:

1. Temporarily block connectivity to one ZooKeeper node.
2. Restart a server or perform a rolling ensemble restart per test procedures.
3. Cause a disconnect long enough to test session expiration.
4. Delete a required znode to confirm `NoNode` is handled as a data error.
5. Revoke read ACLs to verify `NoAuth` is not retried indefinitely.
6. Update a znode while the client is reconnecting to verify the watcher receives changes after recovery.

Do not perform fault injection on a production cluster without an approved plan and operational authorization. Tests should run in isolated environments with non-sensitive data.

## 13. Common Errors and Quick Triage

| Symptom | First Things to Check |
|---|---|
| Startup hangs when ZooKeeper is unavailable | Connect string, timeouts, retry count, block-until-connected behavior, and startup budget. |
| Connects briefly then drops | Network instability, server restarts, session timeout, and Curator state transitions. |
| Reconnect succeeds but no config update appears | Watcher/cache re-registration, reload strategy, and property source refresh. |
| `NoNode` on application startup | Do root/context/application/profile paths exist and match conventions? |
| `NoAuth` | ACLs, auth scheme, credentials, and namespace/chroot. |
| Continuous retries spike load | Distinguish transient errors from deterministic ones; cap retries and use backoff. |
| Only one replica fails | Compare connect string, DNS, network policies, identity, and runtime config of that replica. |
| Client uses stale value after successful read | Check property source precedence, refresh events, and beans that captured values at startup. |

## 14. Summary

- Spring Cloud Zookeeper Config uses Apache Curator to connect to ZooKeeper and read znodes into Spring property sources.
- `connect-string` must point to an ensemble reachable from the runtime; distinguish connection timeout, session timeout, operation timeout, and retry delay.
- Curator `RetryPolicy` implementations such as `ExponentialBackoffRetry` handle transient errors with bounded attempts and backoff.
- `SUSPENDED` indicates an interruption with uncertain session state; `RECONNECTED` reports restored connectivity; `LOST` indicates the old session expired.
- After reconnect or a new session, verify watchers, caches, and configuration state have been restored.
- `ConnectionLoss` and timeouts may be transient; `NoNode`, `NoAuth`, and parse errors generally require fixing paths, ACLs, or data rather than retrying indefinitely.
- Startup failures and runtime failures require different policies; fallbacks should only be used when safe operation is possible with missing configuration.
- Monitor Curator states, retries, session expirations, read latency, and configuration versions to detect stale clients.
