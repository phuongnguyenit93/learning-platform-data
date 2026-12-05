# Adding, Renaming, and Removing Keys in Phases

In a system using Spring Cloud Config, configuration is a contract between the repository, Config Server, and running application versions. A YAML key may be used by multiple services, multiple profiles, and multiple application versions. Therefore, adding a key is relatively straightforward, whereas renaming or removing a key can break applications during a rolling update when old and new versions coexist.

Configuration change management should use the **expand – migrate – contract** strategy: expand the contract so old and new versions work together; gradually migrate consumers to the new key; only after verifying that no consumers still use the old key should it be removed. This approach reduces the risk of deploying multiple services simultaneously and allows rollback during the transition period.

## 1. Learning objectives

After this lesson, you will be able to:

- Treat key names, data types, semantics, and defaults as part of a configuration contract.
- Add new keys without breaking older application versions.
- Rename keys in phases and support both old and new names during migration.
- Distinguish a pure rename from a change in configuration semantics or units.
- Remove a key after confirming every consumer has stopped using it.
- Control changes across Git repositories, profiles, labels, and override sources.
- Use `@ConfigurationProperties`, validation, metrics, and logs to monitor migration.
- Prepare rollback and compatibility testing between application versions.

## 2. A configuration key is a contract

A configuration item is not just a string in YAML. It has properties that producers and consumers must agree on:

- **Name:** for example `payments.client-timeout`.
- **Type:** `Duration`, `boolean`, `int`, URI, or list.
- **Unit:** milliseconds, seconds, bytes, percentage, or another explicit unit.
- **Meaning:** connection timeout, read timeout, or total request duration.
- **Scope:** shared, per application, profile, region, or tenant.
- **Default value:** what happens when the key is omitted.
- **Constraints:** min/max, nullable vs. required, valid value set.
- **Owner:** the team responsible for changes and support.

Example:

```yaml
payments:
  client-timeout: 3s
```

The name `client-timeout` should accurately reflect its meaning and bound data type. If the actual value is a response read timeout, name it specifically such as `read-timeout` rather than using a generic name open to multiple interpretations.

Before changing a key, identify all consumers and value sources. A key may be declared in `application.yml`, `application-prod.yml`, service-specific files in the Config repository, environment variables, command-line arguments, or code defaults. Editing only one file may leave the migration incomplete.

## 3. The expand – migrate – contract strategy

This strategy breaks incompatible changes into small, independently deployable steps.

```mermaid
flowchart TD
    A[Current state: only old key exists] --> B[EXPAND: add new key, keep old key]
    B --> C[MIGRATE: deploy consumers reading new key, fallback to old key]
    C --> D[VERIFY: all instances and services use new key]
    D --> E[CONTRACT: stop writing and delete old key]
    E --> F[REMOVE COMPAT: remove old fallback from code]
```

Three main phases:

1. **Expand:** add the new key or structure while preserving compatibility with existing consumers.
2. **Migrate:** deploy code and configuration data per service/profile; monitor which consumers still use the old key.
3. **Contract:** only after no old consumers remain, remove the old key and compatibility code.

Do not combine all three phases into a single commit or rollout if the application has multiple replicas or multiple independently released services. Otherwise, older versions might read configuration after the key they rely on has already been deleted.

## 4. Adding a new key

Adding a key is a relatively safe change if older consumers do not need to know about it and the default value is sensible.

For example, adding a retry count limit:

```yaml
payments:
  client-timeout: 3s
  max-retries: 2
```

### Step 1: Determine the default and missing-key behavior

Before adding it, decide:

- Is the key required?
- If absent, what default is used?
- Is the default safe for every environment?
- Must it be declared in every profile or only profiles with differing behavior?
- What are the data type and valid bounds?

Do not add an arbitrary default merely so the application starts. For example, `max-retries=1000` can cause the system to generate heavy load when a backend fails. Defaults must be grounded in operational requirements and tested.

### Step 2: Update configuration and compatible code

Example `@ConfigurationProperties`:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payments")
public record PaymentsProperties(
        @Min(0) @Max(10) int maxRetries) {
}
```

In a real application, if the key is not yet declared in every environment, provide an explicit default or use an appropriate nullable type before validation. For instance, you can use constructor binding with intentional defaults, or field initializers in a mutable class.

### Step 3: Check all profiles

Example repository:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
└── payments-service.yml
```

If `max-retries` is shared, it can be placed in `application.yml`. If each environment needs its own value, declare overrides in the corresponding profile. Check the effective values after property source merging, not only the contents of a single file.

### Step 4: Roll out and verify

Deploy code that understands the new key, then confirm the bound value and retry behavior work as expected. If old consumers do not read the new key, adding it does not break them; however, do not delete old keys or alter old behavior in the same change while old versions are still running.

## 5. Renaming a key: a practical example

Suppose the current key is:

```yaml
payments:
  timeout: 3s
```

The name `timeout` is too generic. The team wants to rename it to `payments.client-timeout` to clarify that it is a client timeout.

A pure rename means both keys share the exact same meaning, type, and unit. If the new key changes from milliseconds to seconds or from a read timeout to a total request timeout, that is a semantic change; it must not be treated as a simple alias.

### Phase A — Expand: add the new key, keep the old key

In the Config repository, declare both keys with the same value:

```yaml
payments:
  timeout: 3s          # legacy key, kept for old consumers
  client-timeout: 3s   # new key for migrated consumers
```

Apply this across all necessary contexts: shared config, each application, and each profile. If you only add the new key in `application.yml` while `payments-service-prod.yml` overrides the old key with a different value, two consumers could receive different values.

During this phase, all old versions continue reading `payments.timeout`; the new version can read `payments.client-timeout` and fall back to the old key.

### Phase B — Migrate: code supports the new key and falls back to the old one

Example properties class keeping both fields during the transition period:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payments")
public class PaymentsProperties {

    private Duration timeout;
    private Duration clientTimeout;

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public Duration getClientTimeout() {
        return clientTimeout;
    }

    public void setClientTimeout(Duration clientTimeout) {
        this.clientTimeout = clientTimeout;
    }

    public Duration effectiveClientTimeout() {
        if (clientTimeout != null) {
            return clientTimeout;
        }
        if (timeout != null) {
            return timeout;
        }
        return Duration.ofSeconds(3);
    }
}
```

Consumers call `effectiveClientTimeout()` instead of reading `getTimeout()` directly. The precedence rule in this example is that the new key wins over the old key. The final default must align with the application's contract.

In production code, track usage of the legacy fallback via metrics or rate-limited logs. Do not log sensitive configuration values. Alert if the fallback continues appearing past the planned migration date.

If both keys are declared with different values, decide explicitly:

- New key wins and a warning is logged; or
- Fail startup due to conflicting configuration.

For configuration affecting safety, payments, or data integrity, failing startup on conflicting keys is usually easier to catch than silently picking one value.

### Phase C — Migrate all consumers

Deploy the version supporting the new key to all replicas and related services. During a rolling deployment, old and new code may run side by side:

| Consumer | Key read | Keys that must remain present |
| --- | --- | --- |
| Old version | `payments.timeout` | Required |
| Transitional version | `payments.client-timeout`, fallback `payments.timeout` | Both |
| Post-migration new version | `payments.client-timeout` | New key only |

Do not remove the old key while an old replica or job could still restart. Check background workers, batch jobs, scheduled jobs, operational tools, and infrequently deployed services.

### Phase D — Contract: deprecate and remove the old key

After all consumers use the new key:

1. Verify the legacy fallback metric stays at 0 for a sufficiently long observation window.
2. Check running versions across every environment and replica.
3. Confirm no old deployment remains that could roll back to code understanding only the old key.
4. Remove `payments.timeout` from all contexts and profiles.
5. Deploy code removing the fallback and old field.
6. Re-verify effective values and application behavior.

Do not delete the old key merely because the metric is 0 for a few minutes. Account for scheduled services, DR environments, monthly batch jobs, and rollback procedures.

## 6. Precedence when both old and new keys appear

When two keys are declared across multiple property sources, two precedence layers must be understood:

1. **Precedence between property sources:** Config Data, local files, environment variables, system properties, and command-line arguments follow Spring Boot/Spring Cloud precedence order.
2. **Precedence between the two key names in code:** compatibility logic decides whether the new or old key is used when both have values.

For example, remote Config Server has:

```yaml
payments:
  timeout: 3s
  client-timeout: 4s
```

But an environment variable overrides the new key:

```text
PAYMENTS_CLIENT_TIMEOUT=5s
```

Then `effectiveClientTimeout()` receives `5s` if `Environment` binds according to the corresponding rules. Do not look only at YAML in Git and conclude the application is using `4s`.

During migration, keep both keys consistent within the same environment and verify effective values on each instance. If the new and old keys are overridden from different sources, consumers may behave differently across environments or replicas.

## 7. Semantic changes are not renames

A change is considered a safe rename only when meaning, unit, data type, default, and scope remain identical.

The following example is not a pure rename:

```yaml
payments:
  timeout: 3000 # milliseconds
```

changed to:

```yaml
payments:
  client-timeout: 3s
```

If old code binds an integer in milliseconds while new code binds a `Duration`, define how representation and conversion work. Also confirm whether the old `timeout` meant connect timeout, read timeout, or total request time. If the meaning changes, create a new configuration with clear semantics and a dedicated migration; do not mechanically copy old values to the new key.

For semantic changes:

- Document the new unit and behavior.
- Determine converted values from the old values.
- You may need to run both configurations in parallel for a period.
- Test boundaries, timeouts, retries, and downstream interactions.
- Have a rollback plan for both values and code, not just the key name.

## 8. Safely removing a configuration key

Removing a key can cause binding errors or make the application fall back to unintended defaults. Before deleting, prove the key has no remaining consumers.

### Inventory consumers

Check all places that may reference the key:

- `@Value("${...}")` and `@ConfigurationProperties`.
- `application.yml`, profile-specific files, and external application files.
- Config repository: `application*.yml`, `<application>*.yml`, and profile contexts.
- Environment variables and system properties.
- Helm values, Kubernetes ConfigMaps/Secrets, manifests, or deployment templates.
- CI/CD variables, scripts, jobs, batch workers, and scheduled tasks.
- Test fixtures, integration tests, operational docs, and dashboards.
- Infrequently released services or services running only in DR/standby regions.

### Deprecate before deleting

Mark the old key as deprecated in configuration docs and release notes. If possible, the application should log a warning when the old key is bound or the fallback is used. The warning should state the key name and planned removal version without printing secret values.

Example message:

```text
Configuration key 'payments.timeout' is deprecated.
Use 'payments.client-timeout'; legacy fallback will be removed after release 2027.02.
```

### Delete from the repository first, remove code support later

A typical sequence is:

1. Stop writing the old key in configuration update pipelines.
2. Delete the old key from all files/contexts/profiles once new code is deployed.
3. Monitor the application for a sufficiently long period.
4. Remove the old field, fallback, and warning from code in a subsequent release.

In some situations, fallback code can be removed before deleting old data if all consumers are confirmed to use the new key. Keep the sequence consistent with your organization's rollback capabilities.

## 9. Managing changes in a Git repository

Git provides commit history and review for configuration. Every change should have a clear scope and traceability.

Recommended workflow:

1. Create a branch for the configuration change.
2. Update all relevant contexts/profiles in the same logical change.
3. Run YAML lint/validation and check key names, types, and defaults.
4. Obtain review from owners of affected applications.
5. Test with Config Server using the exact application/profile/label.
6. Merge into the release branch after approval.
7. Monitor webhooks/refresh and verify clients receive new values.
8. Record the commit SHA, timestamp, approvers, and associated application releases.

Do not edit multiple production profiles directly without history and review. If an emergency change occurs, still record the actor, reason, before/after values per policy, timestamp, and plan to bring the change back into the standard process.

### Do multi-key changes need to be atomic?

If an application works properly only when two keys change together, commit them in the same configuration change and ensure Config Server serves a consistent snapshot. For example, changing `payments.endpoint` and `payments.auth-mode` together may need to be atomic to avoid a client receiving the new endpoint with the old auth mode.

For changes distributed across multiple repositories or multiple backends, there is no global transaction by default. Design compatible steps so intermediate states still work, or use immutable versions/labels to release a synchronized configuration bundle.

## 10. Configuration versioning and release

With a Git backend, branches, tags, or commits can identify configuration versions. In production, a release should be traceable to:

- The Config repository commit SHA or tag.
- The application name, profile, and label requested by clients.
- The application version reading the configuration.
- The refresh timestamp and verification status.

Immutable tags or commit SHAs make configuration reproducible during investigations. Branches like `main` are easy to update but their contents change over time; multiple replicas might fetch at different moments.

If using dedicated labels per release, manage label lifecycles and avoid deleting labels while applications still reference them. For Vault or non-Git backends, maintain version markers, audits, and equivalent snapshot/rollback procedures.

## 11. Rollout and rollback while changing keys

Rollback is not just reverting a configuration commit. It must be compatible with the currently running code version.

Example:

| State | Code | Config | Rollback possible? |
| --- | --- | --- | --- |
| Initial | Reads only `payments.timeout` | Only old key exists | Yes |
| Expand | Old code | Both old and new keys exist | Yes; old code still reads old key |
| Migrate | New code reads new key, falls back to old | Both keys exist | Yes; rolling back old code still reads old key |
| Data contract | New code reads only new key | Only new key exists | Cannot roll back old code without restoring old key |
| Code contract | Code no longer supports old key | Only new key exists | Must roll back as a release pair with compatible data and code |

Therefore, retain the old key throughout the entire rollback window. Remove it only after the old release is no longer a supported rollback target.

If an emergency rollback is needed, restore both code and config to a compatible pair of versions. Do not revert YAML alone when current code already requires the new key without a fallback.

## 12. Pre-merge compatibility testing

A configuration change should be tested at least at the following levels:

### Structural checks

- Valid YAML.
- Key names follow conventions.
- Data types are bindable.
- No duplicate keys or typos.
- Profiles and application contexts are completely updated.

### Binding and validation checks

- Start the application with each profile's configuration.
- Confirm `@ConfigurationProperties` receives the expected values.
- Test defaults when keys are absent.
- Test values outside min/max or in invalid formats.
- Test conflicts between old and new keys.

### Version compatibility checks

- Old code runs when both keys exist.
- Transitional code prioritizes the new key and falls back to the old key properly.
- New code runs when only the new key exists.
- Rolled-back old code still runs while the old key remains in the repository.
- The old key is not deleted before all old consumers finish.

### Refresh checks

- Update the repository and confirm Config Server returns the expected property sources.
- Send a refresh or Bus event according to the deployment mechanism.
- Verify `Environment`, beans, and actual behavior after refresh.
- Confirm all replicas receive the same values.

## 13. Monitoring migration with metrics and logs

Do not rely on "everything has been deployed" to decide when to delete the old key. Produce observable evidence.

Conceptual metrics example:

```text
config_legacy_key_fallback_total{application="payments"} 0
config_binding_failure_total{application="payments"} 0
config_revision_info{application="payments",revision="a1b2c3d"} 1
```

The metrics above illustrate names and meanings only; they are not default Spring Cloud Config metrics. Applications must add their own instrumentation to track fallbacks, binding failures, and revisions.

Things to monitor:

- How often code falls back to the old key.
- How often the new key is missing or has the wrong type.
- How often both keys appear with different values.
- How many instances are running old code versions.
- Which configuration revision/label each instance loaded.
- Refresh success/failure events.
- Related business errors after configuration changes.

Never put secrets, tokens, passwords, or sensitive values into labels, logs, or metrics. Use non-sensitive key names, applications, profiles, and revisions for observability.

## 14. Common pitfalls when adding, renaming, or removing keys

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Old version fails to start after adding a new key | An accompanying change deleted/renamed an old key or altered structure | Preserve the old contract during the expand phase |
| New version uses default instead of Config Server value | Wrong new key name, missing profile, or mismatched binding prefix | Inspect `Environment`, property sources, and prefix name |
| Some services use the new value, others use the old value | Code or profiles were not migrated consistently | Inventory consumers, profiles, and revisions per service |
| New and old keys have different values | A profile or environment variable overrides only one of them | Synchronize values during migration and check precedence |
| Rename changes units | Old and new code bind different types | Define semantics and convert units explicitly |
| Deleting a key makes the app use unintended defaults | Consumer still depends on the key but lacks validation | Add validation or fail fast when required config is missing |
| Code rollback fails | Old key was deleted before the rollback window closed | Restore compatible configuration along with the code release |
| Only one profile fails | Migration missed some profiles/contexts | Check application, profile, region, and label |
| Unsure whether old consumers remain | Missing metrics/logs or deployment inventory | Add telemetry and wait out batch/DR lifecycles before deleting |

## 15. Example of a complete rename workflow

Requirement: rename `orders.api.timeout` to `orders.api.read-timeout` without disrupting replicas running the old version.

### Release 1: Expand

Config repository:

```yaml
orders:
  api:
    timeout: 4s
    read-timeout: 4s
```

Do not modify old consumers yet. Verify all profiles have equal values for both keys.

### Release 2: Migrate code

New code binds both keys and prioritizes `read-timeout`. If the new key is absent, it falls back to `timeout`. Emit a metric whenever the fallback is used. Roll out via rolling update so old and new versions operate side by side.

### Release 3: Verify

- No instances remain running old code.
- Fallback metric stays at 0 throughout the observation period.
- No batch jobs or DR environments still use the old key.
- Every profile has `read-timeout` with the correct effective value.
- The rollback window for old code has closed or a plan exists to restore the old key.

### Release 4: Contract

Config repository retains only:

```yaml
orders:
  api:
    read-timeout: 4s
```

Deploy code that removes the fallback and the `timeout` field. Re-verify startup, refresh, and request behavior. Record the configuration commit and application release completing the migration.

## 16. Configuration change management checklist

- [ ] Identified owners, consumers, and meaning of the key.
- [ ] Documented data type, unit, default, and validation.
- [ ] Inventoried all applications, profiles, labels, and override sources.
- [ ] Distinguished pure rename from semantic change.
- [ ] Added the new key before requiring consumers to switch to it.
- [ ] Kept the old key throughout rolling deployments and rollback windows.
- [ ] Transitional code prioritizes the new key and falls back to the old key by explicit rules.
- [ ] Added non-sensitive metrics/logs to track fallbacks and binding failures.
- [ ] Verified the two keys do not conflict in any profile.
- [ ] Reviewed and tested changes in Git before merging.
- [ ] Verified Config Server serves the expected application/profile/label.
- [ ] Verified all client instances received the new configuration.
- [ ] Deleted the old key only after no consumers remain and the rollback window closed.
- [ ] Removed the fallback in a separate release after the data contract phase.
- [ ] Saved commit/revision, approvals, timestamps, and verification results.

## 17. References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties)
- [Spring Cloud Config — Git Backend and Labels](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
