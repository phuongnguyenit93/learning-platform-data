# Handling Existing Data When the API Server Is Temporarily Unreachable

## 1. Objectives and Scenario

In the **Performance and Resilience** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson answers a specific question: once an application has already loaded configuration and service metadata and then loses connectivity to the Kubernetes API server, which data should it continue serving with?

After this lesson, you can:

- Distinguish active configuration, discovery caches, and Kubernetes-projected container data.
- Set staleness bounds per business capability.
- Separate background synchronization failures from request-handling failures.
- Handle recovery without retaining deleted endpoints or applying invalid configuration.
- Design appropriate liveness, readiness, and state observability.

Running example: `order-api` calls `inventory-api`, reads display settings from a ConfigMap, and uses credentials from a Secret. At 10:00, the application is operating normally. At 10:02, only the connection path from the application to the API server is disrupted; networking to business services still works.

This is a control-plane path incident. It is not enough to conclude that target Pods, databases, or the entire cluster network are broken. Conversely, a business request succeeding does not prove discovery and configuration data are fresh.

**Lesson principle:** only continue using previously accepted data if it still satisfies the business contract, staleness limits, and security requirements. Never treat a disconnect as a license to use all stale data indefinitely.

## 2. Where Does "Existing Data" Live?

Identify exactly where data is held before designing fallbacks.

| Data type | Where it typically lives | When the API server is unreachable | What cannot be inferred |
| --- | --- | --- | --- |
| Configuration loaded into Spring | `Environment`, config objects, or active beans | Active values may continue to be used if the app has not replaced or cleared them | Those values are still the administrator's desired version |
| Service catalog | Informer/lister or storage mechanism of the discovery implementation | Results depend on client, sync state, and version | Every `DiscoveryClient` call has a working fallback |
| LoadBalancer instance list | Cache or `ServiceInstanceListSupplier` chain | Previous list may still remain | Addresses in the list are still alive |
| Mounted ConfigMap/Secret | Files in the container, managed by kubelet | Application may still read already-projected contents | Files have received the latest API changes |
| Process environment variables | Environment set at container startup | Existing values do not vanish on API errors | A Spring refresh will update container env vars |
| Application-managed snapshot | Process memory or an explicitly designed separate store | Can be used per application-defined policy | In-memory snapshots survive Pod replacement |

For ConfigMaps, values passed via environment variables do not auto-update; normal volumes update asynchronously with delay, and `subPath` mounts do not receive automatic updates. These delivery paths behave differently. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

For Secret volumes, Kubernetes also uses eventual consistency; a missing required Secret can block container startup. Therefore, do not treat a Pod running with a mounted Secret as proof that a new Pod can start during the same outage. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

### 2.1. Distinguish Business Data from Kubernetes Metadata

A service cache knows only addresses and metadata for target selection. It does not prove inventory counts are accurate, payment authorizations remain valid, or a transaction succeeded.

In our example:

- You may use an already-loaded banner configuration to keep rendering pages.
- You may try calling a known `inventory-api` instance with a short timeout.
- You must not infer from "inventory address is known" that "stock is still available."
- You must not return order-placement success without required business confirmation.

Infrastructure-layer fallbacks must preserve business API semantics.

## 3. Distinguish Fresh Startup from a Running Process

### 3.1. Process Already Holding Valid State

The application has finished starting up and accepted configuration `display-v12`. When the next read times out, an application-designed policy can:

1. Keep the currently active configuration.
2. Record the loss of ability to confirm fresh data.
3. Continue functions permitted to use that configuration.
4. Attempt background resynchronization at a bounded cadence.
5. Block specific functions that exceed safety bounds.

This policy is commonly called using **last-known-good**, meaning the most recent dataset that was validated and accepted. "Most recent" does not mean "still currently accurate."

### 3.2. Process That Has Never Loaded Data

A new Pod or recently restarted process may lack required configuration or a discovery snapshot. In that case, there is no prior good data to fall back to.

Distinguish these deployment choices:

| Data needed at startup | Reasonable handling |
| --- | --- |
| Required config affecting correctness | Do not accept traffic until valid config exists; may fail startup per policy |
| Secondary config with approved defaults | Start with defaults and explicitly expose the config source |
| Unsynced discovery catalog | Follow the implementation's initialization contract; do not fake a synced state |
| Required Secret unavailable | Never substitute empty passwords or fabricated credentials |

The property `spring.cloud.kubernetes.discovery.cache-loading-timeout-seconds` is documented as the discovery cache initialization timeout, which can fail startup when exceeded. It is not a grace period allowing stale endpoints once the application is running. See [Spring Cloud Kubernetes properties appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

A Pod surviving on in-RAM data and a new Pod lacking that RAM can behave very differently. Consequently, mass restarts during an API outage can further shrink serving capacity.

## 4. Designing Staleness Policies by Data Scope

### 4.1. Three Questions to Answer

For each data group, determine:

1. **Has the data been accepted?** A response with a successful HTTP code but invalid content is not usable data.
2. **What evidence establishes age?** Re-reading your own cache creates no evidence of API state.
3. **What is the consequence of using wrong data?** A wrong UI color differs from wrong access permissions or using revoked credentials.

The table below is an **illustrative application-defined policy**, not a Spring Cloud Kubernetes default.

| Data group | When a new version cannot be confirmed | Illustrative limit | When limit is exceeded |
| --- | --- | --- | --- |
| Non-sensitive display config | Retain last known valid copy | 30 minutes | Fall back to approved default UI |
| Data-reading service instances | Allow trying known endpoints | 60 seconds | Reject operations depending on this discovery or use designed fallback path |
| Config governing a sensitive operation | Continue only if contract permits lag | Can be 0 | Block the affected operation |
| Loaded credentials | Use only while lifetime and policy remain valid | Never exceed credential expiry; may be shorter | Stop operations requiring those credentials |

Numbers must derive from system characteristics. A service replacing Pods frequently needs different endpoint handling than one with relatively static addresses.

### 4.2. Distinguish Different Kinds of Time

- **Data change time:** the last time the resource's contents changed.
- **Sync confirmation time:** the last time the adapter successfully confirmed state for that exact data scope.
- **Usage time:** the last time a request read local data.
- **Error detection time:** when the application first observed a problem.

A ConfigMap unchanged for days can still be completely fresh if its state was just confirmed. Conversely, a cache read continuously by requests may have lost synchronization long ago.

You can compute a data usage budget as:

~~~text
confirmation_age = current_monotonic_time - last_confirmed_timestamp
allowed_to_use   = has_valid_snapshot
                   and confirmation_age <= business_budget
                   and no_security_condition_violated
~~~

A monotonic clock suits measuring durations within the same process. UTC timestamps suit logs and operational correlation. If snapshots are persisted across restarts, redesign age tracking; never persist `System.nanoTime()` values for use in another process.

### 4.3. Do Not Use Silence as Proof of Failure

A watch receiving no events may simply mean resources have not changed. Silence alone neither proves a watch is broken nor proves it is healthy.

If no sufficiently reliable confirmation signal exists, apply conservative bounds measured from the last full sync and accept earlier rejection. If periodic confirmation is needed, run it in the background within a narrow scope and budget; never call the API server per incoming request.

## 5. State Model for Data Usability

The model below is an application-layer design, not a built-in Spring Cloud Kubernetes state enum.

~~~mermaid
stateDiagram-v2
    [*] --> NO_SNAPSHOT
    NO_SNAPSHOT --> CONFIRMED: Loaded and validated successfully
    CONFIRMED --> DEGRADED: Lost sync confirmation ability
    DEGRADED --> EXPIRED: Budget exceeded or policy violated
    DEGRADED --> RECOVERING: Reconnected
    EXPIRED --> RECOVERING: Reconnected
    RECOVERING --> CONFIRMED: Fully synced and new copy accepted
    RECOVERING --> DEGRADED: Sync failed, old copy still usable
    RECOVERING --> EXPIRED: No copy permitted for use
~~~

| State | Data behavior | Serving behavior |
| --- | --- | --- |
| `NO_SNAPSHOT` | No valid copy yet | Do not accept operations requiring this data |
| `CONFIRMED` | Confirmed within scope and time bounds | Serve according to advertised capabilities |
| `DEGRADED` | Old copy still permitted | Serve with limits and record degraded mode |
| `EXPIRED` | Copy still in memory but no longer permitted | Reject or switch to approved business fallback |
| `RECOVERING` | Rebuilding evidence of current state | Do not declare data fresh merely because TCP connected |

Maintain separate state per scope, such as the `inventory-api` catalog in `shop` vs. `order-api` banner settings. A banner update error should not automatically invalidate every dataset in the application.

You do not necessarily need to delete data from RAM when the budget expires. You may retain it for diagnostics while blocking usage. Conversely, if secret deletion or credential revocation is required, enforce that policy immediately upon receiving corresponding evidence.

## 6. ConfigMap, Secret, and Configuration Watcher

### 6.1. Active Config and Errors Reading a New Version

Suppose `order-api` is using:

~~~yaml
app:
  display:
    version: display-v12
    show-recommendations: true
~~~

The version `display-v12` is an illustrative business label for observing applied config. It is not an automatic versioning property supplied by Spring Cloud Kubernetes.

An application-designed update mechanism should separate three steps:

~~~text
read candidate -> validate entire candidate -> publish accepted copy
~~~

If reading times out, keep the active copy per policy. If the candidate contains invalid values, never publish half a configuration. For multiple fields that must change together, bind them into an immutable object, validate constraints, and swap references atomically.

This is an application design requirement. Never assume every bean, every Spring refresh, or every binding failure automatically rolls back cleanly to the prior copy. If relying on built-in refresh, verify exactly which beans update and how failures behave in your version.

### 6.2. Fail-Fast Addresses the Config Loading Phase

Spring Cloud Kubernetes provides `spring.cloud.kubernetes.config.fail-fast` for ConfigMap loading errors at startup along with `spring.cloud.kubernetes.config.retry.*` properties. Retries require the dependency matching the release branch. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Example for loading ConfigMaps via the API when the project includes the appropriate retry dependency:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        fail-fast: true
        retry:
          enabled: true
          max-attempts: 4
          initial-interval: 1000
          multiplier: 2.0
          max-interval: 5000
~~~

These values are illustrative choices. They bound attempts and wait intervals for that loading path, without guaranteeing total startup duration because each attempt has its own timeout.

`fail-fast: false` does not create a durable offline config store. Startup retries also do not preserve stale endpoints, extend credentials, or guarantee a failed refresh leaves all beans intact.

Property names and dependencies must match your project's Spring Cloud BOM. Examples reference the 5.1 branch documentation; do not copy dependencies from that branch into a 3.x project without checking compatibility.

### 6.3. Watcher Notifies Changes, Not Guaranteed Application

Configuration Watcher can send refresh notifications via HTTP or Spring Cloud Bus. With HTTP, the default path is `/actuator/refresh`; for volume-mounted config, file propagation delay also applies. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

During a disconnect, distinguish:

- Watcher has not seen the change.
- Watcher saw the change but could not notify.
- Application received notification but could not read the config source.
- Application read it but failed to apply it.
- Replicas have applied different versions.

These are distinct failure points along the pipeline. A "refresh sent" log is insufficient to confirm the final state of all replicas.

Upon recovery, operational procedures should read the configuration version **actually active** in each replica. If drift remains, reconcile and perform controlled refreshes or rollouts. Never build business logic assuming all intermediate events are replayed, exactly once and in order, after a disconnect.

### 6.4. Secrets Require a Dedicated Policy

Secrets PropertySource integration can use mounted sources or the API; reading Secrets via the API must be explicitly enabled and authorized. Documentation recommends limiting read permissions and considering volume mounts. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

In `order-api`'s policy:

- Never write Secret values to logs, responses, metric labels, or diagnostic snapshots.
- Never extend credential lifetimes just because the API server is failing.
- If a backend rejects credentials, do not misinterpret that as a discovery error and retry infinitely.
- If an operation requires fresh authorization verification and cannot obtain it, reject the operation.
- Never write Secrets to disk on your own to survive restarts; durable secret storage needs dedicated protection, lifecycle, and revocation design.

## 7. DiscoveryClient and Spring Cloud LoadBalancer

### 7.1. Discovery Caching Depends on Implementation

Spring Cloud Kubernetes supports Fabric8, Kubernetes Java Client, and HTTP DiscoveryClient. Documentation describes asynchronously populated listers/caches; the HTTP client also depends on DiscoveryServer. Identify the exact execution path before concluding how an API outage affects behavior. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

For your specific version and client, observe four scenarios:

1. Initializing when no data has ever been loaded.
2. Reading instances when data exists and the watch is disconnected.
3. Resynchronizing when the API returns.
4. Receiving a valid list with zero instances remaining.

Never wrap every exception into an empty list. An exception means state could not be read; a successful empty list means no matching target exists in the queried scope. Both cases require different policies.

If the adapter just confirmed a valid empty list, it must replace the corresponding old list. Never restore previous IPs just because "the old list had entries so it looks better."

### 7.2. LoadBalancer Cache Does Not Replace a Staleness Policy

Spring Cloud LoadBalancer can cache instance lists with a configurable TTL; multiple cache layers mean data can persist longer than expected. See [LoadBalancer caching](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html#loadbalancer-caching).

~~~text
request
  -> LoadBalancer cache
  -> DiscoveryClient
  -> informer/lister or DiscoveryServer
  -> Kubernetes API
~~~

Reasoning example: LoadBalancer cache expires its TTL and re-reads from a disconnected informer. The returned list can still be stale data. The outer cache TTL only bounds entry age within that layer, not data age relative to the API.

Likewise, raising TTL to reduce discovery calls does not create a "serve stale on error" mechanism. Achieving that behavior requires an explicit contract and integration point.

### 7.3. Stale Endpoints Must Still Be Controlled on the Call Path

Suppose the snapshot still contains `10.42.1.8:8080`, yet that Pod has terminated:

- Set appropriate connect timeouts, response timeouts, and overall deadlines.
- Bound retries; HTTP client, LoadBalancer, and business layers must not stack retries unexpectedly.
- Temporarily eject failing targets at the instance-selection layer if the architecture supports it.
- Retry writes only when idempotency or business deduplication keys are guaranteed.
- Never block requests waiting for the API server to recover before returning a controlled error.

An old address still responding also does not prove service identity: IPs can be reused. Call paths requiring identity assurance must rely on proper authentication such as TLS verification and service identity checks.

### 7.4. Choose the Level of Kubernetes Dependency Actually Needed

If the application only needs to call a known Kubernetes Service, evaluate using a stable DNS URL such as `http://inventory-api.shop.svc.cluster.local:8080` with a plain HTTP client. A Service provides a stable access point across a Pod set. See [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

In that model, business requests do not query the Kubernetes API themselves. This reduces direct application dependency; it still requires cluster DNS, networking, and routing state to work.

Spring Cloud Kubernetes LoadBalancer distinguishes `POD` and `SERVICE`. Switching to `SERVICE` does not mean every Kubernetes Service lookup is eliminated. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

From this we can infer: a temporary API outage may not break existing connections, yet receiving new endpoint or routing updates can be impacted. Do not use one successful test request to guarantee the entire data plane stays accurate as the cluster changes.

## 8. Java Example: Holding a Snapshot with a Usage Budget

The Java 17 snippet below illustrates an **application policy**, not a built-in Spring Cloud Kubernetes class. It also does not attach itself automatically to DiscoveryClient, PropertySource, or Configuration Watcher.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

public final class LastKnownGood<T> {

    public record Snapshot<T>(
            T value,
            String version,
            long confirmedAtNanos) {
    }

    private final AtomicReference<Snapshot<T>> current =
            new AtomicReference<>();

    // Call only after the adapter has confirmed the exact data scope
    // and the application has validated the entire candidate.
    public void acceptConfirmed(T candidate, String version) {
        Objects.requireNonNull(candidate, "candidate");
        Objects.requireNonNull(version, "version");

        current.set(new Snapshot<>(
                candidate,
                version,
                System.nanoTime()));
    }

    // Reading the snapshot does not refresh confirmedAtNanos.
    public Optional<Snapshot<T>> readWithin(Duration maxAge) {
        Objects.requireNonNull(maxAge, "maxAge");
        if (maxAge.isNegative()) {
            throw new IllegalArgumentException("maxAge must not be negative");
        }

        Snapshot<T> snapshot = current.get();
        if (snapshot == null) {
            return Optional.empty();
        }

        long ageNanos =
                System.nanoTime() - snapshot.confirmedAtNanos();

        if (ageNanos > maxAge.toNanos()) {
            return Optional.empty();
        }

        return Optional.of(snapshot);
    }

    // Use when policy requires immediate invalidation,
    // such as receiving revocation evidence.
    public void invalidate() {
        current.set(null);
    }
}
~~~

To use this class meaningfully:

1. The adapter must publish immutable snapshots. For lists, copy with `List.copyOf` before accepting.
2. The adapter must serialize accept/invalidate operations or prevent late async results from overwriting newer state. `AtomicReference` guarantees only atomic reference swaps, not business ordering.
3. Call `acceptConfirmed` only with genuine source evidence. A `DiscoveryClient.getInstances()` call succeeding from cache is insufficient to stamp "API just confirmed."
4. Timeouts or network errors neither call `acceptConfirmed` nor wipe the old snapshot automatically.
5. A confirmed empty list is a valid candidate; when zero endpoints remain, the service call layer must still reject because no target exists.
6. Conditions like credential expiry and permission revocation must be checked separately. Age limits here cover only part of the policy.
7. Never treat `version` as an incrementing number if it is a Kubernetes `resourceVersion`. Treat it as a correlation token; ordering acceptance belongs to the adapter.

This class does not provide watch health signals. If your implementation does not expose required sync evidence, add an appropriate observation adapter or apply conservative policies. Never fabricate a freshness-check API just to complete an integration snippet.

Interpretation table when the budget is 60 seconds:

| Situation | Policy outcome |
| --- | --- |
| No accepted snapshot yet | No usable snapshot |
| Snapshot confirmed 20 seconds ago, new read times out | Snapshot may be used if other conditions still hold |
| Requests read snapshot continuously for 90 seconds with no fresh confirmation | Snapshot is not automatically extended |
| Confirmed empty result received after having two endpoints | Active snapshot becomes empty |
| Config candidate fails validation | Do not call `acceptConfirmed`; decide whether to use prior copy within remaining budget |
| Forced invalidation evidence received | Invoke invalidation immediately; do not wait for TTL expiry |

## 9. Liveness, Readiness, and Pod Health

Liveness answers whether the process needs restarting. Readiness answers whether the instance is ready to accept traffic per the defined contract.

Spring Boot recommends keeping liveness independent of external systems; additional dependencies in readiness should be chosen based on actual roles. See [Kubernetes probes in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Example enabling the two basic probe groups:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
  endpoints:
    web:
      exposure:
        include: health,info
~~~

In the container spec, assuming the application and Actuator serve on port 8080:

~~~yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
~~~

These probe values are examples. If the application has a long startup phase, design a startup probe and appropriate timeouts as well.

The configuration above **does not automatically inspect snapshots**. The application needs a coordinator tracking required data, then updating `ReadinessState` via Spring Boot's availability mechanism or providing a custom health contributor included in the readiness group. The coordinator must evaluate all conditions required to accept traffic before publishing readiness.

Illustrative policy:

| Situation | Liveness | Readiness or endpoint behavior |
| --- | --- | --- |
| API error, stale secondary config still valid | Keep based on internal health | May continue accepting traffic |
| API error, never obtained required config | Do not treat API error as a direct reason to restart | Do not accept traffic yet |
| Snapshot for a secondary feature expired | Do not restart solely for this | Can reject that specific feature alone |
| Required data for all requests unusable | Do not restart solely for losing sync | Reject traffic per contract |
| Deadlock or internal failure stops process serving | Evaluate via internal checks | Typically not ready |

Readiness is a signal, not the sole barrier. If endpoint status updates through the control plane are disrupted, removing the Pod from routing can be delayed. The application must still block unsafe operations directly inside the request-handling path.

Do not point probes at the full `/actuator/health` endpoint and accidentally pull discovery or API server health into liveness. Restart decisions must rest on the internal state of the process.

## 10. Resynchronizing After Connectivity Recovers

"Able to call the API" and "holding current data" are two distinct milestones.

The recovery sequence should be designed as follows:

1. Reconnect with appropriate timeouts and backoff; avoid all replicas retrying simultaneously.
2. Complete the client's resynchronization mechanism for the right namespace, selector, and resource types.
3. Process both deleted resources and empty results.
4. Validate data before accepting it.
5. Publish new state in the application's unit of consistency.
6. Reconcile dependent caches and active configuration versions.
7. Restore full functionality only after business conditions are satisfied.

With Kubernetes watches, history may no longer contain the `resourceVersion` requested by the client. Upon receiving `410 Gone`, the client must discard invalid watch/cache state, re-fetch state via appropriate GET/LIST, and start a watch from the new version. Never ignore the error and assume all changes were received. See [Kubernetes API concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

If the application maintains a separate last-known-good copy to serve while rebuilding caches, keep the two layers strictly separate:

~~~text
API-synced cache:
    may need rebuilding to obtain accurate state

accepted business snapshot:
    only served within permitted budget and policy
~~~

Never inject the old snapshot back into the synced cache to make it look like a relist succeeded. Keeping a stale serving copy must also never block security-mandated invalidation.

A single stream of events is not necessarily enough to confirm an entire snapshot. For example, receiving a change for Service A does not automatically refresh evidence for Service B. `BOOKMARK` marks watch progress up to a `resourceVersion`, yet Kubernetes does not guarantee sending bookmarks on a fixed schedule. Do not base alive/dead timeouts solely on the gap between two bookmarks.

When using a library-managed informer, prefer the library's reconnect and relist mechanisms. Do not build a parallel manual watch loop just to handle the same failure. What the application should add are serving policies, observability, and data acceptance rules.

## 11. Classify Errors Before Retrying

| Symptom | Analysis direction | Action |
| --- | --- | --- |
| Connect timeout, connection refused, disconnect | Network or API target issue | Retry with backoff; use snapshot within budget |
| `401 Unauthorized` | Credentials not accepted | Check tokens and credential refresh flow |
| `403 Forbidden` | Missing permissions for resource or scope | Fix RBAC as required; do not increase retries instead of permissions |
| Certificate/TLS error | CA, hostname, or trust chain | Fix configuration; never disable TLS verification |
| `410 Gone` on watch | History version no longer usable | Let client rebuild sync per protocol |
| Successful empty list | May have no matching targets or wrong scope queried | Check namespace/selector; do not turn into a network error |
| Readable data fails validation | Config source has invalid content | Reject candidate and report error clearly |

These signs guide investigation; they do not replace reading detailed errors and identifying which component returned the response.

For RBAC, grant permissions matching the active access path:

- Discovery may need `get/list/watch` for `services` and the corresponding endpoint resource.
- If using EndpointSlice, the resource belongs to the `discovery.k8s.io` API group; do not mistakenly place it in the core group.
- Add Pod read permissions only when metadata features or the actual execution path require them.
- ConfigMap and Secret reads have separate permission scopes. Never grant Secret permissions just to fix a Service read error.
- Test permissions with the exact ServiceAccount, namespace, and verbs used by the client.

Diagnostic example, run from an admin account with impersonation permissions in a lab environment:

~~~powershell
kubectl auth can-i list services --as=system:serviceaccount:resilience-lab:catalog-reader -n resilience-lab
kubectl auth can-i watch services --as=system:serviceaccount:resilience-lab:catalog-reader -n resilience-lab
kubectl auth can-i list endpointslices.discovery.k8s.io --as=system:serviceaccount:resilience-lab:catalog-reader -n resilience-lab
~~~

These commands check permissions; they do not simulate network outages and do not prove a watch is active.

## 12. Observing Ability to Serve Using Stale Data

Counting API errors alone is insufficient. You must know which data the application is still using and for how long it remains permitted.

The names below are **proposed application metrics**, not default Spring Cloud Kubernetes metric names.

| Proposed metric | Meaning |
| --- | --- |
| `k8s_snapshot_initialized` | Whether the data scope has ever received a valid copy |
| `k8s_snapshot_confirmation_age_seconds` | Age since successful confirmation per adapter contract |
| `k8s_snapshot_reconcile_failures_total` | Failed sync count, categorized by bounded error type |
| `k8s_snapshot_stale_served_total` | Requests served using snapshot in degraded mode |
| `k8s_snapshot_rejected_total` | Rejections due to budget exhaustion or policy violation |
| `k8s_snapshot_recovery_duration_seconds` | Time from outage detection until data is accepted again |

Before initialization, never export age as 0 and mislead viewers into thinking data is brand new; use a separate initialized signal or omit age samples.

Label by stable scope, such as source kind and service name from a bounded list. Avoid using `resourceVersion`, constantly changing IPs, or Secret values as labels.

Logs should reflect state transitions, for example:

~~~text
scope=inventory state=DEGRADED reason=api_timeout confirmationAgeSeconds=18
scope=inventory state=EXPIRED reason=age_budget_exceeded confirmationAgeSeconds=61
scope=inventory state=CONFIRMED reason=reconcile_completed instanceCount=1
~~~

Rate-limit repeated error logs. Important alerts include exhausting required data budgets or prolonged config skew across replicas; paging severely on every brief watch reconnect is usually unnecessary.

## 13. Practicing Disruption and Recovery in the Lab

The goal is observing real behavior of the **exact version, client, and cache chain** you will deploy. Steps below are lab instructions; do not assume this article ran them against a live cluster.

### 13.1. Prepare a Controllable Test Path

In a dedicated lab namespace:

1. Run `order-api` and at least two `inventory-api` instances.
2. Record Spring Cloud Kubernetes version, client in use, endpoint resource type, and cache layers.
3. Place a secondary ConfigMap with an observable application version field.
4. Observe the application's instance list, active config, restart count, and staleness metrics.
5. Prepare a fault injector or dedicated proxy for the application's Kubernetes client connection; if testing Watcher, control Watcher's connection path separately.

The fault mechanism must block the exact API path, including active watch streams, while preserving DNS, business traffic, and admin recovery access. Implementation depends on CNI and the Kubernetes client; do not assume a NetworkPolicy blocking `kubernetes.default.svc` covers every path to the API.

Never stop a shared cluster's API server. Before triggering faults, confirm you have a way to remove the fault independently of the connection path about to be blocked.

### 13.2. Observe Before, During, and After the Incident

You can run these read commands from an admin workstation that still has cluster access:

~~~powershell
kubectl -n resilience-lab get pods -l app=order-api
kubectl -n resilience-lab get endpointslices -l kubernetes.io/service-name=inventory-api
kubectl -n resilience-lab logs deployment/order-api --since=5m
~~~

At the same time, from the prepared application access channel, call business endpoints and both probe endpoints. Do not use the admin EndpointSlice listing alone to conclude the application has already seen the new copy.

Proceed according to the table:

| Phase | Lab action | What to record |
| --- | --- | --- |
| Normal | Confirm config and two instances | Confirmation timestamp, applied version, successful requests |
| API lost from app | Activate fault on the exact connection path | Background errors appear; process does not restart solely due to API errors |
| Within budget | Call functions permitted to use stale data | Degraded serving succeeds; confirmation timestamp does not advance from requests alone |
| Over budget | Hold fault past the configured limit | Affected operations blocked per policy |
| Cluster changes | From admin channel, update secondary ConfigMap and replace one target Pod | Distinguish true cluster state from state still known by the app |
| Recovery | Remove fault injector | Resync occurs, stale endpoint is evicted, and active config is confirmed |
| Cold start | Repeat fault with a test instance lacking any snapshot | Behavior without initial data differs from an already-running process |

If configuration updates flow through Watcher, run a separate test isolating Watcher while the application still reaches the API, and vice versa. Those two faults do not affect the same path.

After testing, remove all fault injection and reconcile state across every replica. Do not declare recovery merely because new errors stopped appearing.

### 13.3. Satisfactory Observation Criteria

- Requests have finite deadlines and never hang waiting for API recovery.
- No restart loop occurs solely from losing the API.
- Error states are never turned into fake empty lists.
- Stale data does not have its lifetime extended by cache reads.
- Confirmed empty lists replace lists that previously held endpoints.
- Sensitive functions are blocked per their policy.
- After recovery, the application does not keep deleted endpoints forever.
- Active config version is verified in every replica.
- Secrets never appear in observability data.

## 14. Decisions to Bring Into Deployment Design

Before relying on existing data, the deployment team must lock down:

1. Which sources are mandatory at startup and which have approved defaults?
2. Who confirms freshness for each snapshot, and does that evidence truly reach the source rather than just reading a cache?
3. What is the stale-data budget for each capability?
4. Under what conditions must data be invalidated immediately even if the snapshot is very recent?
5. When the budget expires, do you reject individual operations or pull the entire instance out of service?
6. How does the client handle reconnect/relist, and how does the application observe it?
7. After recovery, who verifies current state and applied configuration across all replicas?
8. Are DiscoveryClient and LoadBalancer genuinely needed in the application, or do Kubernetes Services and DNS already satisfy the need?

The ability to keep serving during an API outage comes from clear data boundaries and usage contracts. An active configuration, a stale instance list, and a still-valid credential are three distinct kinds of evidence; each needs its own usage and recovery policy.
