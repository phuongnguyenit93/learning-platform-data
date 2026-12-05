# Keeping Configuration Contracts Compatible While Multiple Versions Run Concurrently

In the **Configuration Design** chapter of the **SPRING_CLOUD_KUBERNETES** module, compatibility must be evaluated during version transitions, not only when a single version runs steadily on its own.

Suppose `checkout-service` is undergoing a rolling update. Some Pods are still running R1, while others are already running R2. If the development team renames a key in the ConfigMap, R2 may start cleanly while a newly recreated R1 Pod can no longer read its configuration. When a rollback is needed, the R1 image still exists, yet the configuration shape it understands has disappeared.

This lesson establishes a configuration release pattern for that scenario: documenting the contract, testing the application–configuration pairs that can meet, using a transition phase, and preserving a viable recovery path.

Names R1, R2, and R3 are illustrative application releases, not Spring major versions. ConfigMap loading references configuration APIs from the Spring Cloud Kubernetes 5.1.0 documentation; in practice, use Spring Boot, Spring Cloud, and starters matching your project's compatible BOM. Deployment steps and results in this lesson are expected examples, not actual cluster execution outputs.

## 1. A Configuration Contract Includes How Values Are Interpreted

A configuration key is an interface between the publisher of configuration and the application code consuming it. Keeping the key name unchanged is not enough to keep that interface stable.

| Contract Element | What Must Be Documented | Example of a Breaking Change |
| --- | --- | --- |
| Key name | Canonical name, legacy names still supported | Removing `timeout-ms` while R1 still reads it |
| Data type | Integer, boolean, Duration, list | Changing a numeric string to a unit-suffixed string |
| Unit | Milliseconds, seconds, bytes | Keeping `1500` while changing interpretation from ms to s |
| Semantics | Which operation is governed | Changing read timeout into total request deadline |
| Value domain | Bounds, accepted enum values | Adding an enum value unrecognized by older versions |
| Requiredness | Fail or fall back to default when missing | R2 requires a new key absent in older configurations |
| Default | Value and where it is defined | Changing default from 1.5 seconds to 15 seconds |
| Cross-key relationships | Keys that must stay consistent or change together | New endpoint paired with old credentials |
| Effective timing | Startup, rollout, or supported refresh | Assuming a client updates automatically after Environment changes |

For example, switching from integer `1500` to Duration `1500ms` may preserve the same business intent. Yet for an older reader expecting an integer, writing `1500ms` directly into the old key is still a breaking change.

Renames and behavioral changes should be treated as two separate changes. If you both rename a key and shorten a timeout, canary failures become hard to attribute between configuration conversion errors and the impact of the tighter timeout.

### Three Levels of Verification

1. **Readable:** the application finds, parses, and binds the data.
2. **Correctly interpreted:** the converted value preserves the intended unit, semantics, and default rules.
3. **Correctly used:** the client, pool, or business flow actually uses the resolved value.

A Pod merely starting up proves only part of the first level. It does not prove the two versions remain behaviorally compatible.

## 2. Inventorying Running Versions and Rollback Targets

During a rolling update, old and new ReplicaSets can both hold Pods concurrently. A Deployment creates a new revision only when the Pod template changes; editing the contents of a referenced ConfigMap does not automatically create a new Deployment revision. This behavior is described in [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Therefore, before changing a contract, inventory all of the following:

- Versions currently receiving traffic, including canary instances.
- Versions still finishing in-flight requests or background tasks.
- Images and Pod templates that rollback procedures might restore.
- Jobs, CronJobs, or infrequently run processes that still read the same source.
- Other applications sharing a common ConfigMap.
- Existing overrides present in the deployment environment.

An old ReplicaSet currently scaled to 0 does not eliminate compatibility needs. If a ReplicaSet or recovery procedure can still recreate the old image, configuration for that image remains part of the plan.

### Two Distribution Modes Lead to Two Different Requirements

| Distribution Mode | Version Pairs Requiring Compatibility |
| --- | --- |
| Multiple generations reading one mutable source | Every generation must read every new state published to that source |
| Each Pod pinned to a dedicated named snapshot | The image–snapshot pairs permitted by deployment and rollback |

In the first mode, editing the shared source must satisfy every consumer still capable of reading it.

In the second mode, R1 can keep reading C100 while R3 reads C102. R1 does not have to understand C102 if mechanisms ensure R1 never receives C102. In return, references, data, and read permissions must be preserved accurately per pair.

The release invariant can be stated as:

> Every application version and configuration set pair that can arise from deployment, refresh, restart, or rollback must belong to the approved compatibility set.

## 3. Example: Migrating from Integer Milliseconds to Duration

Suppose R1 currently uses:

```properties
checkout.catalog.timeout-ms=1500
```

R1's contract defines this as the **Catalog client read timeout**, an integer in milliseconds between 1 and 30000. R1 requires this key and ignores properties outside the set it consumes.

The team wants to migrate to a clearer name:

```properties
clients.catalog.read-timeout=1500ms
```

The new key keeps the exact same read timeout meaning. Do not simultaneously change it into a connect timeout or total deadline.

Application version design:

| Application Version | Reading Capability |
| --- | --- |
| R1 | Uses only the legacy key; missing the legacy key violates the contract |
| R2 | Understands both keys; supports transition and consistency checking |
| R3 | Uses only the new key; requires the new key |

Snapshot design:

| Snapshot | Legacy Key | New Key |
| --- | --- | --- |
| C100 | `1500` | Absent |
| C101 | `1500` | `1500ms` |
| C102 | Absent | `1500ms` |

Expected compatibility matrix for the example:

| Application / Config | C100 | C101 | C102 |
| --- | --- | --- | --- |
| R1 | Yes | Yes, provided the new key is ignored as specified | No |
| R2 | Yes, via legacy compatibility branch | Yes, both values must be equivalent | Yes |
| R3 | No | Yes, ignores legacy key | Yes |

This matrix is the contract for the illustrative versions. A real application with strict unknown-key checking might reject C101; never assume adding a key is always safe.

### R2 Resolution Rules

R2 applies the following rules after configuration sources are resolved:

1. If only the legacy key is present, convert milliseconds to a `Duration`.
2. If only the new key is present, use the new `Duration`.
3. If both are present, validate each value and require that they represent the same duration.
4. If both are missing, fail startup.
5. If a key is present with an invalid format or out-of-range value, never silently ignore it.

Examples:

| Legacy Key | New Key | R2 Outcome |
| --- | --- | --- |
| `1500` | Absent | `PT1.5S`, via legacy branch |
| Absent | `1500ms` | `PT1.5S`, via new branch |
| `1500` | `1.5s` in a format unsupported by the binder | Binding error; do not expect a fallback to rescue bad data |
| `1500` | `PT1.5S` | Valid, identical duration |
| `1500` | `2s` | Rejected due to conflict |
| `0` | `1500ms` | Rejected because legacy key is invalid |
| Absent | Absent | Rejected due to missing configuration |

To avoid depending on decimal syntax in unit suffixes, the manifests in this lesson use `1500ms`. Spring Boot supports binding `Duration` in both unit-suffixed and ISO-8601 formats; see [Converting Durations](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.conversion.durations).

Do not pre-define a default for the new key in another source and still expect R2 to recognize the "legacy-key-only" case. A default present in the `Environment` can cause both keys to appear present simultaneously. This example intentionally requires at least one key rather than providing an implicit default.

## 4. Publishing Snapshots Instead of Overwriting Old Data

All three ConfigMaps below belong to the `commerce-prod` namespace. This is non-sensitive data.

### C100: Legacy Contract

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-c100
  namespace: commerce-prod
immutable: true
data:
  platform.config.release: "c100"
  checkout.catalog.timeout-ms: "1500"
```

### C101: Transition Contract

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-c101
  namespace: commerce-prod
immutable: true
data:
  platform.config.release: "c101"
  checkout.catalog.timeout-ms: "1500"
  clients.catalog.read-timeout: "1500ms"
```

### C102: New Contract

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-c102
  namespace: commerce-prod
immutable: true
data:
  platform.config.release: "c102"
  clients.catalog.read-timeout: "1500ms"
```

Kubernetes disallows modifying `data` and `binaryData` on a ConfigMap marked immutable. However, the resource can still be deleted and recreated. The example's release process therefore adds another rule: **never reuse a snapshot name for different content**. See [Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#immutable-configmaps).

`c100`, `c101`, and `c102` are release codes defined by the example. They are not built-in version negotiation mechanisms of Spring or Kubernetes. `platform.config.release` is also a custom property enabling the application to report which snapshot it loaded.

Do not use Kubernetes `resourceVersion` as a business contract version. It tracks API resource changes; how a key is interpreted by the application still requires its own contract.

### Why Keep Both Keys in the Same Snapshot?

If you place the legacy key in one ConfigMap and the new key in another ConfigMap, a single read or refresh could encounter two different generations of data. Independent resources do not form an atomic configuration transaction for the application.

In the example, both representations of the same timeout are published together in C101. Pipelines should generate them from a single canonical value and verify equivalence. Requiring operators to edit both manually increases the risk of value drift.

Key names in manifests do not automatically configure an HTTP client. The application must still bind, validate, and pass the timeout into the Catalog-calling component.

## 5. Implementing the Transition Reader in Spring Boot

Below is an illustrative Java class for R2. You can place the entire code in `CatalogTimeoutConfiguration.java` inside a package registered or component-scanned by the application.

The example uses records and `@EnableConfigurationProperties` to register property types. This mechanism is described by Spring Boot in [Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties).

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties({
        CatalogTimeoutConfiguration.LegacyProperties.class,
        CatalogTimeoutConfiguration.CurrentProperties.class
})
public class CatalogTimeoutConfiguration {

    @ConfigurationProperties(prefix = "checkout.catalog")
    public record LegacyProperties(Long timeoutMs) {
    }

    @ConfigurationProperties(prefix = "clients.catalog")
    public record CurrentProperties(Duration readTimeout) {
    }

    public record CatalogReadPolicy(Duration timeout) {
    }

    @Bean
    CatalogReadPolicy catalogReadPolicy(
            LegacyProperties legacy,
            CurrentProperties current) {

        Duration oldValue = legacy.timeoutMs() == null
                ? null
                : Duration.ofMillis(legacy.timeoutMs());
        Duration newValue = current.readTimeout();

        if (oldValue != null) {
            validate("checkout.catalog.timeout-ms", oldValue);
        }
        if (newValue != null) {
            validate("clients.catalog.read-timeout", newValue);
        }

        if (oldValue == null && newValue == null) {
            throw new IllegalStateException(
                    "Missing Catalog read timeout configuration");
        }

        if (oldValue != null && newValue != null
                && !oldValue.equals(newValue)) {
            throw new IllegalStateException(
                    "Legacy and current Catalog timeouts disagree");
        }

        return new CatalogReadPolicy(
                newValue != null ? newValue : oldValue);
    }

    private static void validate(String key, Duration value) {
        if (value.compareTo(Duration.ofMillis(1)) < 0
                || value.compareTo(Duration.ofSeconds(30)) > 0) {
            throw new IllegalArgumentException(
                    key + " must be between 1ms and 30s");
        }
    }
}
```

The 1 ms and 30 s bounds are illustrative contract limits, not general timeout recommendations for all systems.

Several intentional choices appear in this code:

- `Long` is used instead of `long` to distinguish an absent key from the value `0`.
- Conversion from the legacy key to `Duration` happens in one single place.
- When both keys coexist, discrepancies are detected instead of letting two generations silently run with different timeouts.
- A type-conversion failure during binding causes startup to fail; there is no "fall back to default on parse failure" branch.
- Business components only need `CatalogReadPolicy` rather than looking up legacy keys across multiple layers.

Wire `CatalogReadPolicy.timeout()` into the actual HTTP client's read timeout configuration. A bean holding the right `Duration` does not yet prove the client uses it.

The example constructs one policy at startup and installs no refresh mechanism. Configuration changes in this example roll out via Pods. Do not slap on `@RefreshScope` and assume the entire chain of records, policy, and HTTP client now supports dynamic updates. The [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope) documentation explains refresh limitations, including records annotated with `@ConfigurationProperties`.

When R2 has to use the legacy-key branch, the system should emit an event or metric indicating the legacy contract is still in use. That signal informs support removal decisions; there is no need to log the full `Environment`.

## 6. Pinning the Right ConfigMap to Each Pod

With a compatible Config starter, such as `spring-cloud-starter-kubernetes-fabric8-config`, the application configuration can declare:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: commerce-prod
        name: "${CHECKOUT_CONFIG_NAME}"
        read-type: SINGLE
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false
```

Source-selection configuration must be available before reading the ConfigMap. The `CHECKOUT_CONFIG_NAME` variable is supplied by the Pod template; do not place it solely inside the very source waiting to be located.

`spring.config.import: "kubernetes:"` is the Config Data path guided by [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html). The example does not simultaneously load the same data via legacy bootstrap.

`name` selects a specific resource; profile-specific sources and prefixes are disabled to keep the illustrative scope clear. `read-type: SINGLE` is the named-resource read mode in the referenced documentation version. See [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Spring Cloud Kubernetes properties must be checked against your actual library version. Do not copy `read-type` verbatim into a version branch that does not support it.

The Pod template fragment below illustrates the **R2 + C101** pair; merge it into a complete Deployment:

```yaml
spec:
  template:
    metadata:
      labels:
        app: checkout-service
        app.kubernetes.io/version: r2
        configuration.example/release: c101
    spec:
      serviceAccountName: checkout-service
      containers:
        - name: checkout-service
          image: registry.example/checkout-service:r2
          env:
            - name: CHECKOUT_CONFIG_NAME
              value: checkout-config-c101
```

The registry name is illustrative. In real deployments, the image should be pinned by digest or a reference whose contents cannot change outside the release pipeline.

The image and configuration reference are changed within the same Pod template. This records a release pair; it does not create an atomic transaction across ConfigMap creation and Deployment update. Both the snapshot and read permissions must exist before any Pod needs them.

### Read Permissions Are a Prerequisite for Recoverability

If a Role restricts `resourceNames`, moving from C100 to C101 must allow reading the new name before Pods are created. Retain read permission for the old snapshot for as long as rollback remains supported.

Do not conclude from "only one ConfigMap is used" that the Role only ever needs `get`. Permissions must match read mode, profile lookup, client, and enabled features. This lesson chooses named single reads without a watcher; watchers or discovery have their own API needs.

Secret and DiscoveryClient are disabled in the illustrative configuration because loading the timeout does not need them. Do not enable DiscoveryClient or Spring Cloud LoadBalancer just to rename a configuration key.

### Effective Values Can Differ from Snapshot Contents

For instance, a leftover command-line argument might set:

```text
--clients.catalog.read-timeout=2s
```

With C101 containing legacy key `1500`, R2 detects two non-equivalent values and refuses to start. That is useful conflict detection, not a reason to remove validation.

Higher-precedence sources such as environment variables, system properties, and command-line arguments can still override Config Data; see [Property source precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence). Therefore, verify resolved data inside the application and clean up stale overrides rather than inspecting only the ConfigMap manifest.

## 7. Deploying in Three Phases: Expand, Migrate, Contract

A snapshot-based rollout schedule can look like this:

```mermaid
flowchart TD
    A["R1 + C100 serving"] --> B["Create C101 containing both equivalent keys"]
    B --> C["Canary R2 + C101, keep R1 + C100"]
    C --> D["Scale up R2 + C101 once criteria pass"]
    D --> E["Test R2 + C102 to verify new key path"]
    E --> F["Deploy R3 + C102 and remove legacy reader"]
```

### Expand

1. Document R1's current contract, including how unknown keys are handled.
2. Write R2 to understand both legacy and new data.
3. Create C101 containing both equivalent representations.
4. Test the pairs that can appear during rollout and rollback.
5. Keep the effective timeout unchanged while changing structure.

Do not delete the legacy key in this step. A direct rename skips the overlap window needed for generations to coexist.

### Migrate

Canary R2 uses C101 while R1 stays on C100. Verify R2 loads the right source, receives the right timeout, and exhibits the expected client behavior. Then scale out R2.

Next, test R2 with C102. This step proves R2 genuinely runs using only the new key rather than accidentally depending on the legacy key.

When sources are pinned per Pod, R1 + C100 can remain alive during this phase. The prerequisite is that references stay firmly pinned, with no refresh or pipeline switching R1 onto C102.

### Contract

R3 removes the legacy-key reader once all deployment paths targeting R3 have the new key. Removing the compatibility branch in code and deleting old snapshots are two decisions that can occur at different times.

An R1 image still eligible for rollback still requires C100 or C101. You can keep C100 around for that purpose even after R3 uses C102. Only when R1 support ends and no valid consumer remains should you consider deleting the old source.

If the system uses **one shared mutable ConfigMap**, the rule is stricter: never remove the legacy key from that source while any R1 instance could still read or reload it. If rollback swaps only the image while still pointing to the shared source, rollback targets must also support the new contract before contracting.

## 8. Configuration Watcher Does Not Make Changes Atomic

An immutable snapshot pinned per Pod generally aligns with rollout-based updates. There is no need to add Configuration Watcher to this example merely to switch snapshot references.

If you choose a mutable source with refresh, the design must account for instances receiving and applying changes at different times.

Configuration Watcher provides refresh notifications over HTTP or messaging. It lets you designate target applications for notifications, yet it does not verify per-image business compatibility matrices on your behalf. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

These steps are not identical:

1. The resource is updated in Kubernetes.
2. An instance receives the notification.
3. The configuration source is reloaded.
4. Property objects update via a supported mechanism.
5. The client or pool actually uses the new values.

Never assume all five steps happen simultaneously across all Pods.

### Scenario Causing Divergence Between Two Generations

Suppose a shared source holds two keys both equal to 1500 ms. An operator updates only the new key to `2s`:

- R1 still uses the legacy key and waits 1500 ms.
- R2 detects a conflict under the transition contract.
- A component that does not support refresh may still hold an earlier policy.

That is a contract-breaking change, even though the ConfigMap remains syntactically valid.

To operate refresh more safely, you need a single resolution rule, validation of the entire related configuration set before applying, retention of the last known good value on failure, and proof that clients actually switch. These capabilities must be built into and tested in the application; refresh notifications do not provide them automatically.

Similarly, mounted files changing on the filesystem do not mean Spring beans update automatically. Environment variables from a ConfigMap do not change inside an already running process. Kubernetes documents these consumption modes in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

For structural changes like removing keys or changing units, rolling out explicit image–snapshot pairs is usually easier to control and recover than a broad refresh.

## 9. Testing Compatibility by Pair and Behavior

Do not test only "R2 reads C101 successfully." Release test suites should cover allowed pairs, pairs that must be rejected, and recovery actions.

| Case | What Must Be Proven |
| --- | --- |
| R1 + C100 | Preserves supported behavior |
| R1 + C101 if intended to allow | New key does not break the legacy reader |
| R2 + C100 | Transition branch produces 1500 ms timeout and signals legacy-key usage |
| R2 + C101 | Both equivalent representations are accepted |
| R2 + C102 | No remaining dependency on the legacy key |
| R3 + C102 | Requires only the new contract |
| R1 + C102 | Pipeline blocks the incompatible pair |
| Both keys present with differing durations | R2 rejects at startup under this lesson's model |
| Value negative, zero, or over 30 s | Rejected per contract |
| Unreadable resource, both keys missing | Does not produce an instance considered validly ready |
| Override skews one key | Discrepancy detected in effective values |
| Rollback to older pair | Reads older snapshot and serves verified behavior |

The rows above are scenarios to implement in your test pipeline, not outputs executed inside this lesson.

### Separating Reader Tests from Integration Tests

Reader tests focus on unit conversion, value domains, missing keys, and conflicts. They can use small property sets to make inputs and expected outcomes explicit.

Integration tests must run with the project's actual loading setup: starter, import config, ServiceAccount, RBAC, and accurately named snapshots. A test that merely injects properties directly into a Spring context does not prove the Kubernetes client read the ConfigMap.

Finally, test HTTP client behavior against a slow-responding mock Catalog under controlled conditions. Know which timeout the client measures; do not infer from the name `read-timeout` that it is always the total request deadline.

### Observing During Rollout

A safe diagnostic record might include:

```text
applicationRelease=r2
configRelease=c101
catalogReadTimeout=PT1.5S
legacyTimeoutPresent=true
currentTimeoutPresent=true
```

This is a suggested format emitted intentionally by the application, not default output from Spring Cloud Kubernetes. The sample code in Section 5 does not yet implement this reporting.

Labels on Pods indicate deployment intent only. Reading `configRelease` from effective configuration inside the application verifies what data it actually sees. For tighter control, include a fingerprint of the canonicalized non-sensitive property set.

Readiness should reflect whether the instance completed mandatory initialization before receiving traffic. Liveness may still pass even with an incorrect business timeout. Even when Pods are Ready, monitor error rates, latency, timeouts, and canary behavior per version.

DiscoveryClient or Spring Cloud LoadBalancer can route requests to instances matching discovery and routing criteria. They do not verify those instances' configuration contracts; two probe-healthy Pods can still behave differently due to misconfiguration.

## 10. Rollback Means Restoring a Known Pair

Never write a rollback plan as simply "revert image to R1." Specify explicitly:

- Target image or digest.
- Snapshot ConfigMap name and namespace.
- Secret references, if any.
- Pod template overrides.
- Read permissions of the Pod's runtime identity.
- Infrastructure and external system conditions still supporting that pair.

For the example:

| From Current Pair | To Target Pair | Assessment |
| --- | --- | --- |
| R2 + C101 | R1 + C100 | Feasible if source and operational conditions are preserved |
| R3 + C102 | R2 + C102 | Matrix-compatible; still requires behavioral verification |
| R3 + C102 | R1 + C102 | Invalid because R1 lacks the legacy key |
| R3 + C102 | R1 + C100 | Feasible while within support policy and external dependencies remain compatible |

If using `kubectl rollout undo`, know which snapshot the restored Pod template references. That command does not restore older contents of a mutable ConfigMap edited in place.

Sample observation commands in the example namespace:

```powershell
kubectl rollout history deployment/checkout-service -n commerce-prod
kubectl rollout status deployment/checkout-service -n commerce-prod
kubectl get pods -n commerce-prod -l app=checkout-service -L app.kubernetes.io/version,configuration.example/release
```

These are illustrative observation commands and have not been executed. Rollout completion still needs to be cross-checked against effective values and business behavior.

Even keeping old snapshots is not enough if a pipeline revoked read permissions, the image is no longer pullable, or an external system stopped accepting the old connection method. Recovery must be verified against the full execution preconditions.

## 11. Extending the Principles to Secrets and Shared Configuration

### Secrets Require Additional Credential Acceptance Windows

Renaming a credential key still presents the old-and-new reader problem. In addition, the service provider must still accept credentials used by running Pods.

If credentials must be rotated while two generations run side by side, coordinate issuing the new credential, migrating consumers, and revoking the old credential. Do not delete old data before valid consumers have finished migrating, unless incident response requires immediate revocation and accepts losing that rollback path.

Place secret data in appropriate sources, restrict readers, and exclude credential values from compatibility reports. The timeout example above is never a reason to put credentials into a ConfigMap.

### Shared Configuration Has a Consumer Set Larger Than One Deployment

A shared ConfigMap may be read by `checkout-service`, `inventory-service`, and a sync worker. "Checkout moved to R2" does not prove the legacy key can be removed from the shared source.

Track the contract per consumer:

| Consumer | Supported Contract Version | Snapshot or Source Read | Still Needs Legacy Key? |
| --- | --- | --- | --- |
| Checkout | New | Dedicated snapshot C102 | No |
| Inventory | Transition | Shared source with both keys | Possibly during rollback |
| Sync worker | Legacy | Shared source | Yes |

If consumers need different migration schedules, you can publish snapshots by contract generation or distribute data tailored to each consumer. Do not force every service to upgrade simultaneously solely to clean up a single key.

When a change genuinely alters semantics, create a clear new contract. For example, max retries and total attempts differ by one; do not change the interpretation of the same number and call it a pure rename.

## 12. Criteria for Concluding a Contract Migration

A transition can be concluded once evidence confirms the criteria suited to your chosen distribution strategy:

1. All still-permitted image–configuration pairs have been tested.
2. No deployment or refresh path delivers new data to an incompatible reader.
3. Consuming components apply the right values, not just bind successfully.
4. Overrides outside snapshots have been inventoried.
5. The rollback plan points to a pair that remains available and supported.
6. Cleanup of legacy keys, compatibility code branches, and old snapshots has a clear owner, timeline, and criteria.

The decisive factor is controlling **which pairs can meet**. For shared mutable sources, preserve a contract every active reader still understands. For dedicated snapshots, keep references accurate per generation and protect committed recovery pairs. Either distribution strategy must prove the same outcome: the application not only reads the configuration, but also interprets and uses it with the expected behavior.
