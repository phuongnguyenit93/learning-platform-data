# Configuration Compatibility Between Old and New Application Versions

During a rolling deployment, application instances are not replaced all at once. Some instances may still run the old version while the new version has already started receiving traffic. If the Config Repository changes keys, data types, or configuration structure at that moment, the two versions may interpret the same configuration differently and cause hard-to-reproduce errors.

Managing configuration compatibility ensures that old and new versions work together during the transition period. A common approach is expand–migrate–contract: first expand the configuration so both versions understand it; then gradually migrate applications and data to the new convention; finally remove the old key once no instances or releases still need it. Config Server serves configuration by application, profile, and label, but the release process must proactively ensure each version receives a compatible set of keys.

## 1. Why does configuration also need version compatibility?

Applications and configuration are released independently. A change in the Config Repository can be read by multiple running application versions:

~~~mermaid
flowchart TD
    R[Config Repository changes] --> CS[Config Server]
    CS --> O[Old version instances]
    CS --> N[New version instances]
    O --> C{Understands new config?}
    N --> D{Understands old config?}
    C -->|No| E[Binding error or wrong behavior]
    D -->|No| E
    C -->|Yes| F[Safe rolling deployment]
    D -->|Yes| F
~~~

For example, the old version reads the key `orders.timeout-seconds`, while the new version reads `orders.timeout`. If you rename the key in a single commit, old instances may fall back to a default value or have no timeout value; new instances may fail to start if the new key is not yet provided.

Types of changes that commonly affect compatibility:

- Adding a new key unknown to the old version.
- Deleting or renaming a key still used by the old version.
- Changing the data type, unit of measurement, or value format.
- Changing map/list structure or how nested objects are represented.
- Narrowing the valid value set of an enum or feature flag.
- Changing the business meaning of a key even when name and type remain unchanged.
- Changing profiles, labels, or property sources so a version receives a different configuration set.

Not every configuration change is compatible merely because the application can still parse the YAML. A value may bind successfully yet alter business behavior.

## 2. Classifying changes by compatibility level

| Change type | Risk to old version | Safe rollout approach |
|---|---|---|
| Add optional key with default | Usually low if old code ignores unknown keys | Add key first, verify binding and default |
| Add required key | High if old or new version lacks the value | Deploy code with fallback before requiring the key |
| Rename key | High because one version may not read the other name | Maintain both old and new keys during transition |
| Delete key | High if old instances still read that key | Delete only after all old instances have stopped |
| Change data type | High because binding or logic may fail | Add a new key with the new type, migrate code, then remove old key |
| Change unit of measurement | Very high because numeric type matches but meaning differs | Encode the unit in the key name or convert explicitly |
| Extend enum | Can break older code if switch has no default branch | Ensure old code handles unrecognized values |
| Change key meaning | Very high because validation may not detect it | Create a new key and document semantics |

For risky changes, create a new key instead of silently changing the meaning of an old key. Key names should indicate units and scope to prevent different interpretations across versions.

## 3. Using expand–migrate–contract

The process has three phases:

1. **Expand:** add the new configuration while retaining the old configuration. Deploy new code that can read both forms.
2. **Migrate:** gradually transition instances, data, and operational procedures to the new key. Monitor whether any instances still read the old key.
3. **Contract:** only after no old consumers remain, remove the old key and strip the compatibility branch from code.

~~~mermaid
flowchart LR
    A[Expand: add new key, keep old key] --> B[Migrate: deploy new code]
    B --> C[Monitor and confirm no old consumers remain]
    C --> D[Contract: remove old key]
~~~

Each phase should be a change that can be independently reviewed, tested, and rolled back. Do not combine all three phases into a single release if the system has multiple replicas or multiple dependent services.

## 4. Example: renaming a property while still supporting old versions

Suppose the old configuration uses seconds:

~~~yaml
orders:
  timeout-seconds: 3
~~~

The new version wants to use the `Duration` type:

~~~yaml
orders:
  timeout: 3s
~~~

Do not delete `timeout-seconds` immediately when deploying the new version. The expand phase provides both keys:

~~~yaml
orders:
  timeout-seconds: 3
  timeout: 3s
~~~

The old version continues reading `timeout-seconds`; the new version reads `timeout`. During this phase, configuration change processes must update both values so they represent the exact same duration. If the two keys diverge, two groups of instances can behave differently even while running the same configuration release.

New code can read the new key and fall back to the old key during the transition period:

~~~java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public class OrderProperties {

    private Duration timeout;
    private Integer timeoutSeconds;

    public Duration effectiveTimeout() {
        if (timeout != null) {
            return timeout;
        }
        if (timeoutSeconds != null) {
            return Duration.ofSeconds(timeoutSeconds);
        }
        return Duration.ofSeconds(3);
    }

    // getters and setters
}
~~~

Once deployment is complete and you have confirmed no old versions remain, `timeout-seconds` can be removed in a separate change. Afterward, a subsequent code release can remove the fallback and the old field.

If using constructor binding or immutable records, design the constructor/mapper to handle both keys during the transition period. Do not assume two coexisting properties will automatically merge into one field.

## 5. Do not change type or unit on the same key

A hard-to-spot mistake is keeping the same key name while changing its meaning. For example:

~~~yaml
# Old version: value in seconds
http:
  connect-timeout: 5
~~~

~~~yaml
# New version: value in milliseconds
http:
  connect-timeout: 5
~~~

YAML still parses and Java can still bind to an integer, but the duration changes from 5 seconds to 5 milliseconds. This is a semantic breaking change.

You should express the unit in the key name or use a unit-aware type:

~~~yaml
http:
  connect-timeout: 5s
~~~

or:

~~~yaml
http:
  connect-timeout-millis: 5000
~~~

When migrating from a numeric key to `Duration`, keep the old key during the transition and verify equivalent conversion. Add validation to reject negative values, zero if invalid, or values exceeding operational limits.

## 6. Adding new keys without breaking old versions

Adding a property is usually compatible if old versions ignore unknown keys and the new key has a sensible default. However, edge cases arise when code uses strict binding, validation requires every field, or the new configuration modifies a shared component.

Example adding an item count limit:

~~~yaml
orders:
  max-items: 100
~~~

The new version declares:

~~~java
import jakarta.validation.constraints.Min;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "orders")
@Validated
public class OrderProperties {

    @Min(1)
    private int maxItems = 50;

    public int getMaxItems() {
        return maxItems;
    }

    public void setMaxItems(int maxItems) {
        this.maxItems = maxItems;
    }
}
~~~

If the key is not yet in Config Server, the default `50` still allows the new version to start. Before release, align defaults between code and remote config to avoid discrepancies across local, staging, and production environments.

## 7. Profiles and labels during version transitions

Config Server accepts requests by application, profile, and label:

~~~text
/{application}/{profile}/{label}
~~~

These three dimensions can support compatible deployments:

- Application identifies the service's configuration set.
- Profile identifies the environment or behavior group.
- Label identifies the configuration version in the backend, typically a Git branch, tag, or ref.

For example, old and new client versions can temporarily use two separate labels:

~~~yaml
# Deployment config for old version
spring:
  cloud:
    config:
      label: app-v1-compatible
~~~

~~~yaml
# Deployment config for new version
spring:
  cloud:
    config:
      label: app-v2
~~~

This is one strategy for splitting configuration by version; it increases the number of labels to manage and requires ensuring security fixes or shared configuration are applied to both branches while still supported. Labels are not automatically inferred from artifact versions. Deployments must pass the right label to each instance group.

Usually, keeping one shared label with a compatible key set is simpler. Only split labels when there is a clear reason—for example, two versions require mutually incompatible values or need independent canary testing.

Do not use profiles as a substitute for version compatibility. Profiles describe environments/behaviors; application version and config label are separate management dimensions.

## 8. Pre-release compatibility matrix

Before an impactful change, build a matrix mapping application versions against configuration versions:

| Application | Expand config | New config after migrate | Contract config |
|---|---|---|---|
| App v1 | Reads old key | Reads old key | Incompatible if old key was deleted |
| App v2 with fallback | Reads new key or falls back to old | Reads new key | Reads new key |
| App v2 without fallback | May fail if new key is missing | Reads new key | Reads new key |

Release the contract configuration only when no App v1 instances remain and no jobs, workers, batch processes, or rollback targets still need the old key. A deployment may still have legacy consumers outside the main HTTP cluster.

The matrix should also account for profiles and labels:

| Dimension | Question to answer |
|---|---|
| Application | Which services read the property? |
| App version | Which code versions are running or eligible for rollback? |
| Profile | Which environments use the property? |
| Label | Which Git refs/config revisions are still deployed? |
| Instance | Are any old replicas or workers not yet replaced? |
| Consumer | Do any batch jobs, schedulers, or integrations use this key? |

## 9. Managing shared configuration when services upgrade at different times

`application.yml` and `application-{profile}.yml` files can affect multiple services. A change in shared configuration might be safe for service A yet break service B because they run different code versions.

For shared keys:

- Maintain stable semantics while services upgrade on different schedules.
- When incompatible changes are required, add a new clearly namespaced key or migrate one application at a time.
- Do not delete a shared key while any supported service still uses it.
- Track consumers by application, not only by repository commit.
- If one service needs new semantics earlier, consider application-specific configuration instead of immediately changing the shared key.

Example shared configuration retaining both keys:

~~~yaml
application:
  retry:
    max-attempts: 3
    max-retries: 3
~~~

In this example, the two keys simply illustrate a renaming transition period. Make sure it is clear whether they share the exact same meaning and calculation. Do not keep two keys in parallel if their semantics differ without documented precedence rules.

## 10. Validation and configuration contract testing

Treat the property schema as a contract between configuration maintainers and application developers. The contract can record:

- Key name and namespace.
- Data type, unit, and value domain.
- Whether it is required.
- Default value.
- First version supporting the key.
- Planned deprecation/removal version.
- Owner and business purpose.

Test configuration across multiple layers:

1. Parse YAML/properties to catch syntax errors.
2. Bind to the `@ConfigurationProperties` of the corresponding application version.
3. Run validation to catch out-of-range values.
4. Verify duplicate keys or old/new aliases share the same effective value.
5. Query Config Server with the exact application/profile/label.
6. Run smoke tests on both old and new builds against the same expand configuration set.
7. Test refresh if the application supports runtime updates.

A contract test can run both artifact versions in CI or staging against the same configuration fixture. This detects whether the new version removed an old field too early or whether the old version rejects a new value.

## 11. Canary rollouts and rolling deployments

When a configuration change affects behavior, roll it out in a small scope:

1. Commit the expand configuration, review the diff, and verify binding.
2. Deploy the new application version to a canary group.
3. Verify the canary reads the right keys and behaves properly with the active configuration.
4. Gradually increase the percentage of new instances while monitoring error rates, latency, and business metrics.
5. Wait until all instances, workers, and jobs have transitioned versions.
6. Only then release the contract configuration removing the old key.

If using Spring Cloud Bus or refresh endpoints, account for the fact that instances running older code can receive changes as soon as an event is broadcast. A configuration compatible only with new code must not be broadcast while old code is still running.

For keys controlling critical behavior, feature flags can decouple code deployment from behavior activation. Flags also need safe defaults and compatibility with all running versions.

## 12. Rolling back configuration and applications

Rollback must consider both artifacts and config labels. You might roll back code while keeping the new configuration if it is backward-compatible, or you might have to roll back both if semantics changed.

Before release, determine:

- Which code version can be rolled back to.
- Which configuration label/commit corresponds to each version.
- Which keys must remain for the old version to start.
- Which changes have produced irreversible side effects.
- Whether a refresh event must be emitted after reverting to the previous label.

For example: App v2 reads `orders.timeout`, while App v1 only reads `orders.timeout-seconds`. When rolling back to App v1, the configuration must still contain the old key or the deployment must switch to a label containing it. Rolling back only the image without checking Config Server can leave the old application starting without a timeout.

Rollback also does not automatically undo business data written under a new schema. If configuration controls message formats or database schemas, a separate data compatibility plan is required.

## 13. Change review and approval process

Every configuration change should include enough information for reviewers to assess impact:

| Change request section | What to document |
|---|---|
| Purpose | Why the change is needed and expected behavior |
| Scope | Affected applications, profiles, labels, and environments |
| Keys | Added, modified, or deleted keys; data types and units |
| Compatibility | Which old/new code versions can read the configuration |
| Validation | Binding tests, boundary checks, and smoke tests |
| Rollout | Canary order, rolling deployment, and refresh plan |
| Rollback | Previous commit/label, trigger conditions, and responsible owner |
| Audit | Proposer, reviewers, approvers, and deployment timestamp |

Separate the change author from the approver for critical production configuration. Do not put plaintext secrets into pull requests; review only key names, secret sources, and access permission changes. Policy or secret path changes also require review because they can revoke client read access even when configuration content has not changed.

## 14. Monitoring old consumers before contracting

Do not rely on intuition that a rollout is finished. Gather evidence:

- Metrics or inventory showing currently running application versions.
- List of active replicas, workers, schedulers, and batch jobs.
- Logs or telemetry indicating whether the old key is still read, if the application has appropriate instrumentation.
- Deployment history and rollback windows.
- Confirmation that staging, production, and disaster recovery environments have switched over.
- Supported older releases that could still be restored.

If consumers remain uncertain, keep the old key for one more release cycle or add instrumentation before deleting it. The cost of keeping a configuration alias is usually far lower than an outage caused by deleting a key prematurely.

## 15. Common incidents

| Symptom | Possible cause | Resolution |
|---|---|---|
| Old instances use default instead of expected value | Old key was deleted or renamed | Restore the old key and follow expand–migrate–contract |
| New app fails to bind property | New key missing, wrong type, or overly strict validation | Add compatible values and verify `ConfigurationProperties` |
| Two instance groups behave differently | Old/new aliases have diverging values or inconsistent semantics | Compare remote property sources and effective values |
| Rolling deployment fails | Contract configuration released while old instances remained | Restore old key or compatible label |
| Code rolled back but app fails to start | Current configuration only supports the new version | Restore corresponding config label or keep old alias |
| One profile fails while another runs | Missing key in an application-profile context | Check all deployed profiles/labels |
| Clients receive new config mid-rollout | Bus refresh broadcast while old code still running | Broadcast events only when config is compatible with all instances |
| Value parses but behavior is wrong | Changed unit or meaning without changing key name | Create a new key, convert explicitly, and test business logic |

## 16. Pre-release compatibility checklist

- [ ] Classified added, modified, renamed, retyped, and deleted keys.
- [ ] Documented units and semantics of every property.
- [ ] Expand configuration still supports older application versions.
- [ ] New version has fallbacks or defaults during the transition period.
- [ ] Coexisting old/new keys have equivalent values.
- [ ] Tested binding against both old and new artifacts.
- [ ] Verified relevant applications, profiles, and labels.
- [ ] Executed canary rollout and monitored behavior.
- [ ] Did not broadcast breaking configuration refresh while old instances remained.
- [ ] Confirmed no legacy workers/jobs/consumers remain before deleting keys.
- [ ] Prepared corresponding rollback config label/commit and artifact.
- [ ] Recorded reviewers, approvers, audit trail, and rollback plan.

Configuration compatibility is a contract between the Config Repository and every application version still deployed or eligible for rollback. Use expand–migrate–contract, retain old keys during transitions, test the same configuration set across multiple artifacts, and contract only after confirming no old consumers remain. This enables Config Server to distribute configuration throughout rolling deployments without forcing all applications to upgrade simultaneously.
