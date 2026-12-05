# Consul Watch, ZooKeeper Watcher, or Vault Lease Not Working as Expected

When configuration or secrets change yet the application does not update as expected, you must pinpoint which mechanism is responsible. Consul Config Watch detects KV changes using blocking queries and then emits a refresh event. Spring Cloud Zookeeper Config behaves differently across versions: some releases only read at startup or require manual refresh calls, while newer releases support watching the configuration namespace. Spring Cloud Vault manages lease lifecycles for leased secrets; renewing a lease does not mean every bean in the application is reloaded.

Three groups of issues are commonly confused with one another:

1. **Changes are not detected:** watcher is not running, is watching the wrong key/path, lacks permissions, or the version does not support it.
2. **Signal fires yet configuration stays unchanged:** refresh event does not reach the Spring Context, the client reads the wrong context, or property sources retain old values.
3. **Secrets expire or fail to renew:** lease is not renewable, auth token expired, policy forbids renewal, or the lease hit its max TTL.

Diagnose step by step from the backend down to the bean using the value. Do not conclude the watcher is broken merely because a service still displays an old value.

## 1. Distinguish the Three Mechanisms Before Investigating

| Mechanism | What Does It Watch or Manage? | When a Change Occurs |
|---|---|---|
| Consul Config Watch | Config keys/prefixes the application reads from Consul KV | Blocking query detects new data and Spring Cloud Consul emits a refresh event |
| Zookeeper Config watcher | Config namespace loaded by Spring Cloud Zookeeper Config | Behavior depends on release; some versions only load at startup or use manual refresh |
| Vault lease lifecycle | Leases for dynamic secrets and certain managed login tokens | Renews leases before expiration; when non-renewable, new credentials may be needed |

Consul Catalog Watch is a different mechanism from Consul Config Watch. Catalog Watch monitors service and instance lists for service discovery; Config Watch monitors KV data for configuration.

Similarly, Spring Cloud Zookeeper Dependency Watcher monitors UP/DOWN states of service dependencies. It is not the same as a config namespace watcher. Static Vault KV secrets are also not dynamic secrets with renewable leases.

Before changing settings, confirm the application actually uses the corresponding backend. An application fetching configuration through Spring Cloud Config Server/Git will not automatically receive Consul or ZooKeeper events just because those libraries exist in the system.

## 2. General Diagnostic Workflow

~~~mermaid
flowchart TD
    A[Change key or secret in backend] --> B{Did backend save the new value?}
    B -->|No| C[Check write operation, path, and permissions]
    B -->|Yes| D{Is watcher or lease manager active?}
    D -->|No| E[Check version, configuration, connectivity, and ACL]
    D -->|Yes| F{Did Spring receive refresh or lease event?}
    F -->|No| G[Check event pipeline, scheduler, and logs]
    F -->|Yes| H{Did Environment / credential update?}
    H -->|No| I[Check context, property sources, token, and backend response]
    H -->|Yes| J{Are beans or connection pools using the new value?}
    J -->|No| K[Check refresh scope, rebinding, and lifecycle]
    J -->|Yes| L[Monitor stability and confirm completion]
~~~

Follow this order:

1. Read the exact key/path directly from the backend using the CLI or admin API.
2. Verify application name, profile, prefix/root, and context the client reads.
3. Check connectivity, authentication, ACLs/policies, and cluster health.
4. Check logs to see whether the watcher polled/watched and detected changes.
5. Verify whether Spring emitted/received a refresh event or the lease manager processed the lease.
6. Read the value from Environment without printing secrets.
7. Verify beans, connection pools, or actual consumers are using the new value.
8. Measure elapsed time from backend write to application adoption against your refresh SLA.

## 3. Consul Config Watch Not Detecting Changes

Spring Cloud Consul Config Watch uses blocking HTTP queries to check the application's config prefixes. When Consul reports relevant data changed, Spring Cloud Consul emits a refresh event, equivalent to invoking the application's refresh endpoint.

Key properties in Spring Cloud Consul 5.1.0:

| Property | Documented Default Value | Meaning |
|---|---:|---|
| `spring.cloud.consul.config.watch.enabled` | `true` | Enable/disable Config Watch |
| `spring.cloud.consul.config.watch.delay` | `1000` ms | Fixed delay between watch calls |
| `spring.cloud.consul.config.watch.wait-time` | `55` seconds | Duration the blocking query waits for changes |
| `spring.cloud.consul.config.acl-token` | No general default | Token with permission to read config KV |

Example:

~~~yaml
spring:
  cloud:
    consul:
      host: consul.internal
      port: 8500
      config:
        enabled: true
        prefix: config
        default-context: application
        name: orders-service
        watch:
          enabled: true
          delay: 1000
          wait-time: 55
~~~

There is no need to redeclare defaults in production unless intentional. The example clarifies the parameters being checked; align property names with your application's release train.

### 3.1. Check Whether Watcher Is Disabled or Using the Wrong Watch Type

Inspect loaded configuration:

- Is `spring.cloud.consul.config.enabled` enabled?
- Is `spring.cloud.consul.config.watch.enabled` set to `false` by an environment variable, profile, or command-line argument?
- Is the application using `spring.cloud.consul.discovery.catalog-services-watch-delay` instead of Config Watch? That property watches the service catalog, not KV config.
- Do multiple Consul clients/config sources coexist, causing the application to read from a different prefix?

Do not read only `application.yml` in the repository. Runtime values can be overridden by environment variables, command-line flags, or other Config Data sources. Inspect effective properties without exposing tokens.

### 3.2. Check That the Key Lies Inside the Watched Prefix/Context

Consul Watch only observes data related to configuration the client queries. If you write to the wrong prefix, application name, profile, or data key, the watcher may run normally without seeing the change you care about.

Check these properties:

- `spring.cloud.consul.config.prefix` or `prefixes`.
- `spring.cloud.consul.config.default-context`.
- `spring.cloud.consul.config.name` vs. `spring.application.name`.
- `spring.cloud.consul.config.profile-separator`.
- `spring.cloud.consul.config.format` and `data-key` when storing YAML/Properties blobs.

Read the key directly:

~~~bash
consul kv get -detailed <consul-kv-key>
~~~

Check whether `ModifyIndex` changed after the write. If the index did not change, the write command may have targeted the wrong key, data was not updated, or you are reading the wrong datacenter/Consul cluster.

### 3.3. Check Blocking Query Timeouts

`watch.wait-time` is the number of seconds Consul holds a blocking query. Spring Cloud Consul 5.1.0 documentation specifies a default of 55 seconds and notes it must be less than the Consul client's default 60-second timeout. If you raise `wait-time` without raising the corresponding HTTP client timeout, requests can time out before Consul responds.

Symptoms:

- Repeated socket timeouts or request timeouts in logs.
- Watch task terminates abnormally without emitting refresh events.
- Changes only appear after a restart or manual refresh.

How to handle:

1. Check the actual HTTP timeout of the Consul client.
2. Keep `wait-time` lower than the client timeout by enough margin for network overhead.
3. If a longer `wait-time` is needed, configure the Consul client/HTTP client timeout accordingly using the API for your release.
4. Do not lower `delay` too aggressively to compensate for timeouts; that increases request rates and unnecessary load.

`delay` is a fixed delay measured from when the previous call finishes to when the next call begins. It is not necessarily equal to the time from when an operator writes a key to when a bean updates its value.

### 3.4. Check ACLs and the Consul Cluster

If the client lacks read permission on the prefix, startup may error or watch cannot read new data. Verify the token used by Config Watch has `read` permission on the exact KV path. Never use a broad admin token just to test watch.

Also check:

- Consul agent/client connects to the right datacenter and cluster.
- Leader/Raft cluster is stable.
- DNS, TLS, proxies, and network policies do not cut off blocking requests.
- Token has not expired or been revoked.
- All application instances use the same prefix and profile.

### 3.5. Distinguish Key Deletion From Key Updates

Do not assume deleting a key behaves identically to updating a value. Whether a refresh fires when a key is deleted can vary by release and configuration. If your workflow depends on key deletion, verify properties and behavior for your exact Spring Cloud Consul version; after deletion, confirm the property actually disappeared from the Environment rather than checking only whether an event fired.

## 4. Consul Emits Refresh Yet Beans Keep Old Values

Config Watch emits a refresh signal; it cannot make every Java object update itself. Check each stage:

1. Logs show Config Watch detected a new `ModifyIndex`.
2. The application received the refresh event.
3. `ContextRefresher` reloaded property sources from Consul.
4. `Environment` returns the new value.
5. Beans were rebound or recreated via Spring Cloud Context.

If the Environment updated while a bean remains stale, check whether the bean keeps the value in a field assigned once at startup. For beans that need recreation, use `@RefreshScope`:

~~~java
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class OrderPolicy {

    private final OrderProperties properties;

    public OrderPolicy(OrderProperties properties) {
        this.properties = properties;
    }

    public int maxItems() {
        return properties.getMaxItems();
    }
}
~~~

Ensure `OrderProperties` is bound/rebound using the active mechanism. If another bean retains a copied value or holds a connection pool initialized from old credentials, refreshing one bean will not automatically replace already-created resources.

## 5. ZooKeeper Watcher: Verify Capability by Version

The first thing to check is the Spring Cloud Zookeeper version in the dependency tree. Config watcher behavior differs sharply across releases:

| Documented Spring Release | Config Namespace Behavior |
|---|---|
| Spring Cloud Zookeeper 5.0.2 | Config is read at startup; POST refresh can be called; docs explicitly state config namespace watcher is not implemented |
| Spring Cloud Zookeeper 5.1.0 | Docs state config namespace watcher is available |
| Spring Cloud Zookeeper 4.1.3 | Docs also describe config namespace watcher as available |

Therefore, if you are running 5.0.2, stop hunting for a flag to enable a watcher that release does not implement. Choose one of two paths: upgrade to a release supporting watchers after compatibility checks, or explicitly invoke the refresh endpoint as part of operations.

Do not confuse Spring Cloud Zookeeper Dependency Watcher with Config watcher. `DependencyWatcherListener` receives `CONNECTED`/`DISCONNECTED` state changes for service dependencies; it does not mean config znodes are being watched.

### 5.1. Verify Config Data Import and ZooKeeper Connectivity

With the Spring Boot Config Data API:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import: "zookeeper:zk-1.internal:2181"
  cloud:
    zookeeper:
      config:
        enabled: true
        root: config
        default-context: application
        profile-separator: ","
~~~

If you want to allow the application to start when ZooKeeper is unavailable, use `optional:zookeeper:`. Omitting `optional:` makes Config Data import fail when ZooKeeper cannot be reached. Choose optional only when the application has safe fallbacks.

Verify:

- `spring.cloud.zookeeper.connect-string` and the address in `spring.config.import`.
- Actual root namespace.
- `spring.application.name` or `spring.cloud.zookeeper.config.name`.
- Default context and profile separator.
- Specific contexts if passed directly in the import.

If the application uses legacy bootstrap (`spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`), bootstrap properties may need to reside in `bootstrap.yml`. With modern Config Data import, there is no need to create `bootstrap.yml` just to declare ZooKeeper.

### 5.2. Check Znodes and ACLs

Read the exact property node in ZooKeeper:

~~~bash
zkCli.sh -server zk-1.internal:2181

get /config/orders-service,prod/orders.timeout
stat /config/orders-service,prod/orders.timeout
getAcl /config/orders-service,prod
~~~

Replace example paths with your system's real root, application, profile separator, and key. Verify:

- Does the node exist and contain the new value?
- Did `version`/`mZxid`/`mtime` change after the write?
- Does the client have `read` permission on the context and child nodes?
- Did the writer identity update the right node?
- Is the client connected to the right ensemble, namespace, or chroot?

A change under `/config/application` is not necessarily a change in the specific context `/config/orders-service,prod`. Updating the wrong node leaves the watcher with nothing to notify for the observed context.

### 5.3. Check Sessions, Connection State, and Watchers

When using watchers in a supported release, check Curator/ZooKeeper logs to verify:

- Did the client connect and finish initialization?
- Were there session expirations, authentication failures, or connection losses?
- Did the watcher register on the required context?
- Were node data changed events received?
- After reconnecting, did the watcher re-establish watches per the release's mechanism?

Low-level ZooKeeper watches have one-time trigger semantics; custom code must re-register watches after receiving an event. When using Curator recipes/caches or Spring Cloud's built-in watcher, inspect the exact version's implementation and logs rather than assuming you must add a manual watcher.

Do not attach extra listeners to every znode to work around errors before confirming whether the built-in watcher supports the current release. Overlapping watchers can emit duplicate refresh events and increase load.

### 5.4. Use Manual Refresh When the Release Lacks Watchers

For releases that do not support namespace watching, trigger refreshes via the exposed application endpoint. The path is usually Actuator's refresh endpoint; the base path may vary across projects and releases.

Example when the endpoint is exposed under `/actuator/refresh`:

~~~bash
curl -i -X POST http://orders-service.internal/actuator/refresh
~~~

Expose the endpoint only on management networks protected by authentication/authorization. If the application uses a custom base path or management port, adjust the URL accordingly. After POSTing, verify the response, Environment, and beans; HTTP 200 only proves the request was processed, not that every bean updated.

## 6. Vault Lease Not Renewed

A Vault lease is metadata attached to an issued secret, typically containing `lease_id`, `lease_duration`/TTL, and a `renewable` flag. When the lease expires, Vault can revoke the associated credentials or data. Spring Cloud Vault manages lease lifecycles for supported secrets and schedules renewals before expiration.

Distinguish:

| Data Type | Has a Renewable Lease? | What to Check |
|---|---|---|
| Static KV v1/KV v2 secrets | Typically no per-value dynamic lease | Path, version, policy, and refresh when secret changes |
| Dynamic database credentials | Usually leased; depends on secrets engine and role | `lease_id`, TTL, `renewable`, renew permissions, and max TTL |
| Dynamic cloud credentials | May have a lease or token TTL depending on engine | Lease metadata, auth token, and engine policy |
| Static Vault token | Not auto-renewed/revoked like lifecycle-managed tokens | Token TTL, provisioning, and token rotation flow |
| Login token issued by auth method | Depends on whether token is renewable and session manager | Token lookup, TTL, `renewable`, auth role, and renewal logs |

Do not investigate lease renewal for a static KV value that has no lease. Likewise, do not treat a secret lease and a Vault login token as the same object: the token used to call Vault has a separate lifecycle from the database credentials Vault returns.

### 6.1. Verify Lifecycle Management

Spring Cloud Vault 5.1.0 documents:

- `spring.cloud.vault.config.lifecycle.enabled` defaults to `true`.
- `spring.cloud.vault.config.lifecycle.min-renewal` sets the minimum interval before performing renewal.
- `spring.cloud.vault.config.lifecycle.expiry-threshold` sets how far ahead of expiration a lease is scheduled for renewal.
- `spring.cloud.vault.config.lifecycle.lease-endpoints` selects renew/revoke endpoints matching the Vault version.
- `spring.cloud.vault.config.lifecycle.lease-strategy` controls behavior when renewal fails; introduced in Spring Cloud Vault 4.1.

Configuration example:

~~~yaml
spring:
  cloud:
    vault:
      config:
        lifecycle:
          enabled: true
          min-renewal: 10s
          expiry-threshold: 1m
~~~

These durations are illustrative examples, not universal values for every lease. Short TTLs, network latency, and the Vault role's max TTL must be factored in. Never disable lifecycle management just to silence renewal error logs; doing so can let credentials expire before the application reacts.

If you need to set `lease-endpoints`, check both Vault and Spring Cloud Vault versions. Documentation distinguishes legacy endpoints from newer `leases` endpoints; do not copy values from an old system to a new one without checking which API Vault supports.

### 6.2. Check Lease Metadata and Renew Permissions

Use the Vault CLI to look up a lease in a management environment:

~~~bash
vault lease lookup <lease-id>
~~~

Check these fields:

- `lease_duration`: remaining validity or granted duration.
- `renewable`: whether the lease can be renewed.
- `lease_id`: whether it matches the lease the application is actually using.
- Is remaining TTL sufficient for the renewal schedule and error-handling time?

Inspect the token the application uses for authentication:

~~~bash
vault token lookup
~~~

Run using the exact identity/token assigned to the workload or in an authorized management session. Never copy tokens, lease IDs, or secrets into logs, tickets, or chats.

If `renewable=false`, renewal will not succeed as expected. If a lease hit its max TTL or was revoked, request new credentials from the secrets engine instead of retrying renewal on the old lease.

### 6.3. Check Policies and Renew/Revoke Endpoints

A token may be able to read a secret yet lack permission to renew its lease. Reading a secret successfully at startup does not prove the policy grants sufficient permissions for lifecycle management.

Check:

- Does the auth method issue tokens that remain valid across runtime?
- Does the token have required permissions on the renew/revoke endpoints used by your Vault version?
- Was the policy modified after the application started?
- Does `lease-endpoints` match the Vault server API?
- Are Vault cluster leader/standby nodes and network routes stable?
- Is there major clock skew across nodes distorting TTL/expiry calculations?

If using AppRole, Kubernetes auth, or cloud identity, also check the flow for obtaining new tokens. Secret lease renewal cannot succeed if the authentication token itself has expired or been revoked.

### 6.4. Distinguish Renewing From Issuing New Credentials

Renewing extends the lifetime of an existing lease if permitted. It does not necessarily generate a new username/password. When a lease is non-renewable, reaches max TTL, or is revoked, the application must fetch new credentials and switch consumers to them.

Specifically for database connection pools:

1. Verify Vault issued new credentials.
2. Verify the Spring Environment or property source has the new values if the integration updates them.
3. Verify configuration beans and `DataSource`/connection pool are rebound or recreated.
4. Verify new connections work with the new credentials.
5. Gracefully close old connections before Vault revokes old credentials if policy permits.

A successfully renewed lease does not mean the connection pool changed passwords. Conversely, newly issued credentials do not automatically update Java objects holding old values.

## 7. Enable Controlled Diagnostic Logging

In test environments or during brief investigations, you can raise log levels for integration packages:

~~~yaml
logging:
  level:
    org.springframework.cloud.consul: DEBUG
    org.springframework.cloud.zookeeper: DEBUG
    org.springframework.vault: DEBUG
~~~

Logger names and verbosity vary by release. Enable only as long as needed, review logs before sharing, and revert after investigation.

Look for signals:

| Backend | Keywords/Events to Look For |
|---|---|
| Consul | Watch task start/stop, blocking query timeout, ACL/403, refresh event, Consul index |
| ZooKeeper | Connected/reconnected, session expired, `NoAuth`, `NoNode`, node data changed, refresh |
| Vault | Login/authentication, lease acquired, renewal scheduled/succeeded/failed, lease expired/revoked |
| Spring Context | Refresh event, property source reload, binding/rebind, refresh-scoped bean recreation |

Never log secret contents, Vault tokens, Consul ACL tokens, passwords, or full Environments. When identifying which properties changed, record only non-sensitive key names and presence/version status.

## 8. Distinguish Unreceived Events From Unchanged Beans

Use this table to isolate quickly:

| Observation | Likely Conclusion | Next Step |
|---|---|---|
| Backend CLI still returns old value | Wrote to wrong path, write failed, or reading wrong cluster | Fix write operation and verify index/version |
| Backend has new value, no watcher logs | Watch disabled, unsupported in release, wrong path, or task not running | Check version, dependencies, and watch settings |
| Watcher event logged, no refresh event | Event bridge or Spring Context integration issue | Check listeners, scheduler, and event handling errors |
| Refresh event logged, Environment stays old | Config source reload failed or reading wrong context | Check application/profile/root/prefix and backend response |
| Environment updated, bean stays old | Bean not rebound/recreated or retains copied value | Check `ConfigurationProperties`, `RefreshScope`, and bean lifecycle |
| Vault lease renewed yet DB still fails | Credentials rotated/revoked elsewhere, pool holds old connections, or invalid credentials | Check DB user, connection pool, and lease metadata |
| Vault lease renewal fails and token lookup errors | Token/auth lifecycle or network issue | Fix authentication before troubleshooting secret leases |

## 9. Reproduce in a Safe Test Environment

Never test by deleting production credentials or intentionally letting production leases expire. Use a test environment with dummy keys and secrets:

### 9.1. Consul

1. Create a dedicated key for the test app under the configured prefix.
2. Start the client with Config Watch enabled.
3. Write a new value and confirm `ModifyIndex` increments.
4. Observe the blocking query completing and the watch loop continuing.
5. Confirm refresh event, Environment, and bean update.
6. Try changing a key outside the prefix to verify the client does not refresh the wrong context.
7. Test ACL read denial and short timeouts in the test environment.

### 9.2. ZooKeeper

1. Confirm your Spring Cloud Zookeeper release supports config namespace watching.
2. Create a persistent znode in the test context matching application/profile.
3. Start the client and read the initial value.
4. Update the znode, inspect node metadata and watcher logs.
5. Confirm Environment and bean update.
6. For releases without watcher support, test the manual refresh endpoint instead of waiting for automatic events.
7. Test session expiration, ACL read denial, and reconnection in the test environment.

### 9.3. Vault

1. Use a test database secrets engine issuing short-TTL renewable credentials.
2. Confirm `lease_id`, `lease_duration`, and `renewable` immediately after issuance.
3. Let Spring Cloud Vault manage renewal; observe renewal before `expiry-threshold`.
4. Confirm the auth token remains valid and policy allows renewal.
5. Verify database connections keep working after renewal.
6. Use a test role with a short max TTL to test non-renewable exhaustion and new credential issuance.
7. Confirm the connection pool transitions to new credentials before old credentials are revoked.

## 10. Common Errors and Resolutions

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Consul key changed yet client did not refresh | Watch disabled, wrong prefix, or blocking query timeout | Check `watch.enabled`, prefix, `wait-time`, and HTTP timeout |
| Consul detects changes only after a long delay | Large `delay`, long blocking query wait, or blocked scheduler | Measure each stage and tune `delay`/`wait-time` sensibly |
| Consul Catalog changes yet properties stay unchanged | Observing Catalog Watch instead of Config Watch | Enable and monitor `spring.cloud.consul.config.watch` |
| Consul 403 during watch | ACL token lacks read permission on KV prefix | Grant read permission on exact path and inspect runtime token |
| ZooKeeper 5.0.2 does not auto-watch | Release does not implement config namespace watcher | Use manual refresh or upgrade to a supported release |
| ZooKeeper Dependency Watcher emits no config refresh | Using watcher meant for service dependency UP/DOWN state | Use the real config watcher or release refresh mechanism |
| ZooKeeper `NoNode`/`NoAuth` | Wrong znode path or ACL | Check root/context/profile and ACLs |
| ZooKeeper session expired | Network interruption, session timeout, or unstable ensemble | Check connection state, reconnect, and watcher re-registration |
| Vault lease not renewable | Secrets engine/role issued non-renewable lease or hit max TTL | Issue new credentials per role and rotation flow |
| Vault renew gets 403 | Token lacks renew/revoke permissions or wrong lease endpoint | Check policy and `lease-endpoints` |
| Vault token expires before secret lease | Auth token lifecycle unmanaged or static token TTL exhausted | Fix auth method/token renewal independently of secret leases |
| Vault lease renews yet DB still fails | Pool keeps old connections or credentials were revoked | Rebind credentials and recycle connection pool safely |
| Refresh event fires yet bean stays unchanged | Bean not refresh-scoped or not rebound | Check Environment, `ConfigurationProperties`, and lifecycle |

## 11. Incident Response Runbook

When receiving a watcher or lease alert:

1. Record the timestamp of the backend change and when the application started failing.
2. Identify backend, application, profile, context, and library versions.
3. Read the key or lease metadata directly; never print secrets.
4. Check access permissions and connectivity from the workload itself.
5. Check whether the watcher/lease manager is running and whether it logged errors.
6. Check whether the Spring Environment updated.
7. Check whether beans, `DataSource`, pools, or consumers use the new values.
8. If manual refresh is needed, invoke it via the secured internal endpoint and monitor outcomes.
9. If a lease cannot renew, issue new credentials per rotation procedures and migrate consumers before revoking old credentials.
10. Document root cause, detection time, recovery time, and preventive changes.

Do not mass-restart instances as a first step. Restarting can reload configuration or request fresh credentials, but it also hides watcher bugs, spikes backend load, and causes simultaneous disruption. Use restarts only after confirming they are the right recovery action.

## 12. Preventive Checklist

- [ ] Confirm whether the application reads config from Consul, ZooKeeper, or Vault.
- [ ] Record Spring Cloud version and verify watcher capabilities for that release.
- [ ] Consul Config Watch is enabled and watching the right prefix/application/profile.
- [ ] Consul `wait-time` is lower than the HTTP client timeout.
- [ ] Consul ACL token has `read` permission on the exact KV path.
- [ ] Consul Config Watch is distinguished from Catalog Watch.
- [ ] ZooKeeper Config watcher is distinguished from Dependency Watcher.
- [ ] ZooKeeper root, context, profile separator, and ACLs match stored data.
- [ ] If the release lacks watchers, a safe manual refresh procedure is in place.
- [ ] Confirmed the Vault secret actually carries a lease before investigating renewal.
- [ ] Vault token lifecycle and secret lease lifecycle are checked separately.
- [ ] `renewable`, TTL, max TTL, and renew policies are verified.
- [ ] Procedures exist to issue new credentials and cycle connection pools.
- [ ] Updatable beans are designed for refresh/rebinding.
- [ ] Logs contain no secrets, tokens, or full Environments.
- [ ] Updates, deletions, timeouts, reconnects, and lease expirations are tested in staging.

## Official Version-Specific Documentation

- [Spring Cloud Consul — Config Watch and watch properties](https://docs.spring.io/spring-cloud-consul/reference/index.html)
- [Spring Cloud Consul — Common application properties](https://docs.spring.io/spring-cloud-consul/reference/appendix.html)
- [Spring Cloud Zookeeper 5.0.2 — Distributed Configuration](https://docs.spring.io/spring-cloud-zookeeper/reference/config.html)
- [Spring Cloud Zookeeper 5.1.0 — Distributed Configuration](https://docs.spring.io/spring-cloud-zookeeper/reference/5.1/config.html)
- [Spring Cloud Vault — Lease lifecycle management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
- [Spring Cloud Vault — Common application properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html)

When watchers or leases fail to behave as expected, it is critical to separate change detection from change application. Consul requires properly tuned blocking queries; ZooKeeper requires a release supporting config watchers or a matching refresh workflow; Vault requires renewable leases, valid tokens, and valid policies. Ultimately, always verify both the Environment and beans/connection pools to be sure the application has actually switched to the new configuration or credentials.
