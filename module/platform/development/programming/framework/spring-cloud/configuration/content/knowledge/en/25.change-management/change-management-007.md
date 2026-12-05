# Changing Multiple Keys Simultaneously and Limits of Distributed Atomicity

A configuration change often involves multiple interrelated keys. For example, changing a payment endpoint may simultaneously require changing the timeout, retry count, credential name, and a flag enabling a new protocol. If only a subset of keys is applied, the application might connect to the new endpoint with old credentials or use an incompatible retry policy.

Git packages multiple configuration files into a single commit, and Config Server can return all property sources for a configuration version in a single Environment response. However, that does not create a distributed transaction spanning every Config Server replica, every Config Client, every bean, and every in-flight request. Each layer has its own update timing and boundaries.

Safe design requires separating three questions:

1. **Are the keys released from the same source version?** This is the responsibility of Git commits, tag/commit labels, and backend management.
2. **Do instances receive the same version?** This is the responsibility of Config Server, refresh triggers, the Bus, and rollout procedures.
3. **Does the application switch to the new value set as a single unit?** This is the responsibility of configuration binding, bean lifecycles, and business logic.

## 1. Example of a change requiring multi-key synchronization

Suppose `order-service` calls an older payment gateway:

```yaml
payment:
  endpoint: https://payments-v1.internal
  connect-timeout: 2s
  read-timeout: 5s
  max-retries: 2
  protocol: legacy
```

The development team migrates to gateway v2. The change must synchronize at least three values: endpoint, protocol, and retry policy. If the new endpoint supports only the new protocol, applying `payment.endpoint` alone before `payment.protocol` changes can cause requests to fail.

A target configuration set might look like:

```yaml
payment:
  endpoint: https://payments-v2.internal
  connect-timeout: 1s
  read-timeout: 4s
  max-retries: 1
  protocol: v2
  config-release: payment-v2-2026-11
```

These keys form a **configuration change set**: they are reviewed, tested, and released as a single unit. `config-release` is operator-defined metadata for observing the logical version; it does not replace the Git commit SHA or Config Server label.

## 2. Git commits provide an atomic boundary at the source layer

When related files live in the same Git repository, update all of them in a single commit. A Git commit references a single tree snapshot; when the branch ref updates, readers see either the old commit or the new commit, never a commit containing only half of the staged files in the change set.

Repository example:

```text
config-repo/
├── application.yml
├── order-service.yml
└── order-service-production.yml
```

A single pull request can update multiple files:

```bash
git add order-service.yml order-service-production.yml
git commit -m "Move order service to payment gateway v2"
git push origin change/payment-gateway-v2
```

After review and merge, the new commit contains all approved changes. For reproducible release workflows, tag or record the specific commit SHA:

```bash
git tag config-release-2026.11.27 <commit-sha>
git push origin config-release-2026.11.27
```

Do not commit key by key. If endpoint, timeout, and retry policy are updated in three separate commits, Config Server or clients may observe intermediate states between fetches/refreshes. A single commit for the whole change set eliminates that risk at the repository layer.

### Boundaries of Git's guarantee

Git only provides a consistent snapshot within the scope of one repository and one commit. If keys live in two independent repositories, no single Git commit spans both. If a composite Config Server reads multiple repositories, each repository may be fetched at different times and sit at different commits.

Therefore, a single commit is a good way to bundle changes within one repo, not a distributed transaction across Git, Vault, Consul, databases, and all applications.

## 3. Using immutable labels to identify configuration versions

Config Server serves configuration by application, profile, and label. With a Git backend, a label can be a branch, tag, or commit ID. A branch like `main` is a movable reference; the same URL can return different contents at two different times.

When controlled rollouts are required, use a specific release tag or commit SHA rather than relying solely on a mutable branch. For example, a client can select a label via:

```yaml
spring:
  cloud:
    config:
      label: config-release-2026.11.27
```

Or set the label via a deployment environment variable:

```text
SPRING_CLOUD_CONFIG_LABEL=config-release-2026.11.27
```

A release label should be managed as immutable once published. If a tag is moved or a branch continues changing, subsequent refreshes may receive content different from what was tested.

Config Server's Git backend has the property `spring.cloud.config.server.git.refresh-rate`. The default value `0` means the server fetches Git data on every request; positive values throttle fetch frequency in seconds; negative values disable refresh. When caching/fetch intervals are enabled, Config Server may not immediately see new content after a commit is pushed. Check backend settings and actual responses before refreshing clients.

## 4. A single Environment response is not a system-wide transaction

Config Server returns an Environment containing property sources determined by application, profile, and label. If related keys live in the same snapshot of one Git repository and the request reads that exact label, the server can return them in one response.

This is useful because clients can load a configuration set packaged from the same source version. Yet limitations remain:

- Another request might hit a Config Server replica with a different fetch/cache state.
- A composite Environment may span multiple repositories or backends with independent update lifecycles.
- Config Clients do not send refresh requests at the exact same instant.
- Different clients may use different applications, profiles, or labels.
- A successful response does not guarantee every property source contains all business-required keys.

An Environment response is a configuration read result, not a distributed transaction locking all sources and clients.

## 5. Composite repositories do not share a single commit

Suppose Config Server composes three sources:

| Source | Contents | Independent version |
|---|---|---|
| Git platform | Shared endpoints and feature flags | Commit `P42` |
| Git order-service | Payment endpoint, timeout, and retry | Commit `O18` |
| Vault KV | API credentials | KV version `V7` |

A single Environment response can contain property sources from all three sources, yet Git commit `P42`, Git commit `O18`, and Vault version `V7` are not updated in a shared transaction. If one source advances to the new version while another is not ready, Config Server can assemble an incompatible version combination.

To reduce risk:

- Prefer placing keys that must change simultaneously in the same repository or same backend with explicit snapshots/versions.
- When multiple backends are unavoidable, maintain a release manifest specifying the expected version of each source.
- Write new secrets into Vault before releasing configuration that references those secrets.
- Trigger refreshes only after all required backends have been verified.
- Inspect non-sensitive values/metadata from the Environment response; do not print secrets for comparison.

Illustrative logical manifest:

```yaml
config-release: payment-v2-2026-11
required-sources:
  platform-config: P42
  order-config: O18
  payment-secret-version: V7
```

This manifest is meaningful only if the pipeline or application enforces it. Writing metadata into YAML alone does not create a transaction or guarantee backend synchronization.

## 6. Refresh is an independent operation on each Config Client

After Config Server serves the right change set, clients must be asked to refresh. For a single instance, Spring Cloud Context can reload the Environment via `/actuator/refresh`. For multiple instances, Spring Cloud Bus can broadcast an event via the broker using `/actuator/busrefresh`.

Example exposing the Bus refresh endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,busrefresh
```

Sending the refresh request:

```bash
curl --fail --silent --show-error \
  --request POST \
  https://order-service.internal/actuator/busrefresh
```

The endpoint must be secured with authentication, authorization, and administrative network controls. The Bus delivers the refresh signal; clients then query Config Server to fetch the Environment. The Bus does not push a single globally locked configuration snapshot to the entire fleet.

### Why is bulk refresh non-atomic?

- The broker delivers events asynchronously.
- Instances may be offline, disconnected from the broker, or slow to process events.
- Each instance calls Config Server at a slightly different time.
- Instances may receive responses from different Config Server replicas or backend cache states.
- Some beans may refresh cleanly while others do not support refresh or fail during re-initialization.

An HTTP success from `/actuator/busrefresh` only confirms that the endpoint queued event publication per Bus mechanics; it is not proof that every instance has applied the new configuration.

## 7. Environment and beans also have atomicity limits

When a client refreshes, Spring Cloud Context updates the `Environment` and emits change events. Supported `@ConfigurationProperties` beans can be rebound. `@RefreshScope` beans have their target cache cleared so a new target is created on next access.

However, not every singleton is rebuilt. `@Value` fields in ordinary singletons may continue holding values injected at startup. Components that already opened connections or initialized pools may require dedicated recreation logic.

If business logic reads multiple configuration beans while a refresh occurs, do not assume all beans switch to the new snapshot at the exact same instant. For strict consistency requirements, group related keys into an immutable configuration object and swap a single reference atomically after validation.

## 8. Grouping related keys into one configuration object

Instead of having services read scattered individual keys, group related values under one namespace:

```yaml
payment:
  config-release: payment-v2-2026-11
  endpoint: https://payments-v2.internal
  protocol: v2
  connect-timeout: 1s
  read-timeout: 4s
  max-retries: 1
```

A single `@ConfigurationProperties` object centralizes typing and validation:

```java
import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payment")
public class PaymentProperties {

    @NotNull
    private URI endpoint;

    @NotNull
    private String protocol;

    @NotNull
    private Duration connectTimeout;

    @NotNull
    private Duration readTimeout;

    @Min(0)
    private int maxRetries;

    private String configRelease;

    // Getters and setters omitted for brevity.
}
```

Register via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Validation should check cross-field relationships—for example, protocol `v2` is allowed only with v2-capable endpoints and retry count stays within defined bounds.

Grouping keys under one prefix does not automatically guarantee application-wide atomicity, but it clarifies the change set and lets you validate everything thoroughly before business components use the configuration.

## 9. Using immutable snapshots to swap multiple values at once

When a business request must observe a consistent set of payment settings, construct an immutable object and swap a single reference after validation passes.

Illustrative example:

```java
import java.net.URI;
import java.time.Duration;

public record PaymentPolicy(
        String release,
        URI endpoint,
        String protocol,
        Duration connectTimeout,
        Duration readTimeout,
        int maxRetries) {
}
```

```java
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.stereotype.Component;

@Component
public class PaymentPolicySnapshot {

    private final AtomicReference<PaymentPolicy> current =
        new AtomicReference<>(new PaymentPolicy(
            "payment-v1", URI.create("https://payments-v1.internal"),
            "legacy", Duration.ofSeconds(2), Duration.ofSeconds(5), 2));

    public PaymentPolicy current() {
        return current.get();
    }

    public void replace(PaymentPolicy validatedPolicy) {
        current.set(validatedPolicy);
    }
}
```

Update workflow:

1. Read the entire key group from the updated `Environment`.
2. Construct a new `PaymentPolicy`.
3. Validate URL, protocol, timeouts, retry count, and related invariants.
4. If valid, call `replace()` once to switch the reference to the new snapshot.
5. If invalid, retain the current snapshot and surface an error/health status for operator action.

Each business request should read the snapshot once at request start and reuse that exact object throughout processing. Calling `current()` multiple times mid-request could observe two different snapshots if a refresh happens in between.

This is an application-implemented pattern, not default behavior provided automatically by Spring Cloud Config. Integrate it with the application's refresh events and error-handling mechanisms.

## 10. Releasing via staged rollout

Without distributed transactions, the practical control mechanism is shrinking each step's scope and verifying before expanding.

A safe workflow can be:

1. **Prepare:** identify all related keys, backends, applications/profiles, and affected beans.
2. **Validate source:** update the change set in Git, run schema/format checks, and review as one unit.
3. **Publish version:** merge commit, create tag, or record an immutable commit SHA.
4. **Verify Config Server:** call the endpoint with the exact application/profile/label; confirm metadata/version and non-sensitive keys.
5. **Verify backend set:** if using Git + Vault or multiple repositories, verify all versions in the release manifest.
6. **Canary:** refresh a test instance or small cohort.
7. **Validate runtime:** check `Environment`, beans, health, logs, and business transactions.
8. **Expand:** refresh by group/zone or controlled rollout.
9. **Reconcile:** locate instances that have not confirmed the new release ID; retry or restart them.
10. **Close:** close the release only once all target instances are verified or removed from traffic.

Staged rollout does not make a change atomic, but it bounds blast radius and makes it clear which instances have transitioned.

## 11. Building compatibility barriers with expand-contract

When configuration changes tie into code or external schema changes, do not require every application to switch simultaneously. Use expand-contract so old and new versions coexist during rollout.

Example renaming `payment.endpoint` to `payment.base-url`:

**Expand phase:** release code that understands both the old key and the new key; configuration provides both with the same value.

```yaml
payment:
  endpoint: https://payments-v2.internal
  base-url: https://payments-v2.internal
```

**Migrate phase:** roll out new code to all instances and confirm no instances remain that understand only the old key.

**Contract phase:** once all workloads have switched, remove the old key in a separate change set.

Similarly, when altering a database schema, add new columns/fields first and maintain compatibility with old code; remove the old structure only after every client has migrated. Configuration refresh cannot replace transactional database migrations.

## 12. Handling changes involving secrets or dynamic credentials

If a change set updates both endpoint and credentials, preparation order matters. New secrets must exist with valid read policies before clients receive configuration referencing them.

A typically safe sequence:

1. Create the new credentials on the target system with least-privilege permissions.
2. Store the new secret in Vault/secret manager and confirm Config Server or workload identity can read it.
3. Update configuration referencing the new secret in Git or the authoritative source.
4. Verify `Environment` without printing secret values.
5. Canary refresh and verify connectivity with the new credentials.
6. Expand rollout.
7. Revoke old credentials only after confirming no instances still use them.

Never commit plaintext secrets into Git just to keep a change set atomic. Git commits should hold references or ciphertexts according to the chosen encryption model; secret read permissions and rotation remain managed by the secret management system.

## 13. Rolling back multiple keys

If a change causes failures, rollback should restore a known-good snapshot rather than patching keys back one by one across multiple requests.

With Git:

- Select the previous release tag/commit or revert the offending commit.
- Confirm Config Server serves the rollback version.
- Refresh canary first, then expand to remaining instances.
- Monitor release IDs and runtime status.

Example:

```yaml
spring:
  cloud:
    config:
      label: config-release-2026.11.20
```

This shows a client pinning back to an older tag. If using a mutable branch, reverting creates a new commit; avoid force-pushing production history unless repository policy explicitly permits it and all consumers have been assessed.

Configuration rollback restores only configuration values. It does not automatically roll back database migrations, already-written data, in-flight requests, or side effects at payment gateways. Those changes require separate compatibility/compensation plans.

## 14. Tracking synchronization across instances

To see how far a multi-key change has propagated, each application should expose non-sensitive metadata:

- `config-release` or release ID.
- Git commit SHA/label served by Config Server, if available.
- Application name and active profiles.
- Timestamp of the last successful refresh.
- Validation status of the configuration snapshot.
- Health status after recreating beans/resources.

There is no need to expose the full `Environment`. Create a health indicator or metric returning only the release ID and validation status. Sensitive Actuator endpoints must remain secured.

A rollout tracking table might record:

| Instance | Expected release | Active release | Status |
|---|---|---|---|
| `order-0` | `payment-v2-2026-11` | `payment-v2-2026-11` | Verified |
| `order-1` | `payment-v2-2026-11` | `payment-v1` | Not yet refreshed |
| `order-2` | `payment-v2-2026-11` | `payment-v2-2026-11` | Verified |

In this example, do not close the release merely because the Bus endpoint returned success. `order-1` still needs to be refreshed or restarted and verified before finishing the rollout.

## 15. Boundaries to keep in mind

| Layer | What can it guarantee? | What does it NOT guarantee automatically? |
|---|---|---|
| Single Git commit | Committed files belong to one tree snapshot | Multiple Git repos, Vault, and external systems changing in one transaction |
| Git label/commit SHA | Identifies a reproducible source version | That Config Server replicas fetched simultaneously or clients already use it |
| Single Config Server Environment response | Returns property sources aggregated by the server for one request | That independent backends share a release transaction or all future requests match |
| Single client refresh | Updates the process's `Environment` via refresh mechanics | That all beans and in-flight requests switch versions simultaneously |
| `@RefreshScope` | Recreates targets when scope cache is cleared and bean is accessed | Safely recreating every resource or transaction across the entire `ApplicationContext` |
| Spring Cloud Bus | Distributes signals to Bus-connected nodes | That all nodes received it, refreshed cleanly, and use the same snapshot at once |
| Staged rollout | Limits blast radius and verifies cohort by cohort | That no window exists where multiple releases run concurrently |

If business rules forbid two configuration versions from ever running concurrently, application-layer coordination is needed: stop accepting traffic, drain requests, move all instances across a barrier/version gate, and then reopen traffic. This can reduce availability during transition; weigh against SLOs and rollback capability.

## 16. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Client sees new endpoint but old protocol | Keys released in different commits or differing property source precedence | Bundle change set in one commit and inspect the full Environment response |
| Some replicas use new keys, others use old keys | Missed Bus event, failed refresh, or Config Server replica version skew | Track per-instance release IDs, run catch-up refresh/restart, and check backend versions |
| Config Server serves stale data after Git merge | Git fetch/cache not updated or client requests old label | Check `refreshRate`, labels, and direct responses from every Config Server replica |
| Git synced but Vault secret missing | Multiple backends lack a shared transaction | Create/verify secrets first before releasing configuration referencing them |
| Refresh succeeds but bean keeps old value | Bean does not support rebinding or holds initialized state | Use configuration snapshots, appropriate `@RefreshScope`, or restart |
| Rolled back endpoint but old credentials were revoked | Configuration rollback does not roll back secret/target systems | Keep old credentials during transition or issue controlled compensation |
| Key deleted yet old value persists in app | Another property source or bean did not reset as expected | Check `Environment`, defaults, and rebinding rules of the active version |
| Bus endpoint succeeded yet rollout incomplete | Event publication is not per-client confirmation | Check release ID/health on each instance and remediate non-converged nodes |

## 17. Checklist for releasing a multi-key change set

- [ ] Listed all related keys and affected applications/profiles.
- [ ] Files in the same repository updated in a single Git commit.
- [ ] Reviewed the full diff and ran schema/format checks.
- [ ] Tagged or recorded an immutable commit SHA for the release.
- [ ] If using multiple backends, recorded the expected version of each source in a manifest.
- [ ] New secrets exist with proper policies and were verified before client reference.
- [ ] All Config Server replicas serve the right application/profile/label/release.
- [ ] Determined refresh vs. restart for every affected bean/resource.
- [ ] Tested both new configuration and rollback in staging.
- [ ] Canaried a single instance/small group before expanding.
- [ ] Metrics/health indicators expose the active release ID per instance.
- [ ] Catch-up refresh/restart process exists for instances that miss Bus events.
- [ ] Rollback snapshot and plan for non-configuration side effects are ready.
- [ ] Close the release only when all target instances are verified or drained from traffic.

## 18. Learning outcomes

After this lesson, you should be able to:

- Explain why related keys should be released together in a single change set.
- Distinguish Git commit atomicity from Config Server, client refresh, and fleet-wide atomicity.
- Use immutable tag/commit labels to identify configuration versions.
- Analyze risks when composite repositories combine multiple independently versioned backends.
- Explain why Spring Cloud Bus is not a distributed transaction or barrier.
- Group related keys into one configuration object and validate before applying.
- Use immutable snapshots to swap a configuration bundle atomically at the application layer.
- Design canary, staged rollout, expand-contract, and rollback strategies.
- Track release IDs to detect unconverged instances.

**Self-check:** A change updates `payment.endpoint`, `payment.protocol`, and `payment.max-retries` in Git plus a credential in Vault. Two of five replicas refreshed successfully, one lost Bus connectivity, and the remaining two have not yet processed the event. Explain why the Git commit does not form a transaction with Vault or the five clients, propose a safe release ordering, explain how to use release manifests/canary/health verification, and define the completion criteria for the rollout.

## References

- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Context — Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Bus — Bus Refresh Endpoint](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/bus-endpoints.html)
