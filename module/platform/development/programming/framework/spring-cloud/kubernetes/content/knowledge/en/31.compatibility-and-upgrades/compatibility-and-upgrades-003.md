# Migrating From Bootstrap to Config Data When Appropriate

In the **Compatibility and Upgrades** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson presents how to migrate configuration loading from legacy bootstrap to Config Data while keeping control over data sources, profiles, override precedence, and failure behavior.

The goal does not stop at removing `bootstrap.yaml`. After the change, the application must fetch the right ConfigMap or Secret, bind the right properties, start according to the chosen policy, and continue operating with the `DiscoveryClient`, Spring Cloud LoadBalancer, or Configuration Watcher features actually in use.

The API examples in this lesson use **Spring Cloud Kubernetes 3.3.x with Fabric8** as the reference baseline. Dependencies must be managed by a Spring Cloud BOM compatible with the project's Spring Boot version. This is an illustrative scope; before applying to another branch, check the documentation for that exact version, especially properties for API reading, profiles, and retry.

## 1. When Is Migration Appropriate?

Spring Boot introduced Config Data processing along with `spring.config.import` in version 2.4. However, Spring Boot's capabilities and each integration's support are two separate things to verify. Simply seeing that Boot supports `spring.config.import` is not enough to conclude that an older Kubernetes starter understands the `kubernetes:` prefix. [Spring Boot Config Data Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-Config-Data-Migration-Guide)

| Application situation | Reasonable course of action |
| --- | --- |
| Current Boot, Cloud, and Kubernetes set supports Config Data, with no custom bootstrap extensions | You can plan the migration and verify behavior |
| Want explicit control over imported sources per environment or ordering across multiple sources | Config Data is a worthwhile option to consider |
| Using a custom `PropertySourceLocator` or beans created only in the bootstrap context | Evaluate and migrate extensions before removing bootstrap |
| Locked on an older release train that does not support the needed mechanism | Keep the currently supported approach and plan a separate compatibility roadmap |
| Only need to read configuration mounted as files | Consider file import or `configtree:`; Kubernetes API access may be unnecessary |
| No evidence yet of effective values and sources | Record the pre-migration state as a baseline for comparison |

Avoid changing the release train, switching the Kubernetes client family, modifying RBAC permissions, and changing the configuration loading mechanism all at once if they can be separated. Changing one axis at a time helps pinpoint causes when behavior diverges.

If you decide to keep bootstrap temporarily, document the reason, current versions, conditions to resolve, and how to verify a future migration. "The application is running" does not reveal which constraints are blocking migration.

## 2. Understanding Both Mechanisms Before Moving Files

### Legacy Bootstrap

In the Spring Cloud bootstrap model, an early-starting context participates in fetching external `PropertySource`s before the main configuration is fully used. `bootstrap.yaml` supplies information for that phase.

Distinguish the contents of `bootstrap.yaml` itself from properties loaded from remote sources by bootstrap. They do not automatically share the same precedence. Extensions relying on this mechanism's context or locators must be evaluated separately during migration. [Bootstrap and ApplicationContext Hierarchy](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)

### Config Data

With Config Data, the application declares sources via `spring.config.import` in configuration processed by Spring Boot, typically `application.yaml` or environment-activated documents. The corresponding provider resolves the location and loads data into the `Environment`.

```mermaid
flowchart LR
    subgraph OLD["Legacy bootstrap"]
        O1["bootstrap.yaml and activation configuration"] --> O2["Bootstrap context / PropertySourceLocator"]
        O2 --> O3["Environment serving the application"]
    end
    subgraph NEW["Config Data"]
        N1["application.yaml and profile-specific documents"] --> N2["spring.config.import"]
        N2 --> N3["Provider: kubernetes, file, or configtree"]
        N3 --> N4["Environment serving the application"]
    end
```

Spring Cloud Kubernetes requires **choosing one mechanism**: do not simultaneously enable legacy bootstrap and use `spring.config.import` to load Kubernetes configuration. On the 3.3 branch, legacy bootstrap can be enabled by `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`. [Spring Cloud Kubernetes PropertySource Mechanisms](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html)

Therefore, simply adding an import line while leaving all of bootstrap intact does not constitute a complete migration. Nor can you just rename the file and assume loading timing and override order will stay the same.

## 3. Record the Configuration Contract Before Editing

Build a small table for the running application. This serves as input for post-migration testing:

| Information group | Details to record |
| --- | --- |
| Version set | Java, Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, and client family |
| Bootstrap activation | Direct or transitive dependency, environment variables, system properties, startup arguments |
| Application identity | `spring.application.name`, namespace, selected ConfigMaps and Secrets |
| Extended sources | `sources`, label selectors, prefixes, profile-specific resources, and expected ordering |
| Data ingestion method | API, volume, YAML files, configuration tree, or environment variables |
| Critical properties | Key names, data types, effective sources, and non-sensitive sample values |
| Failure policy | Behavior on missing source, missing key, API error, or slow response |
| Post-startup behavior | Refresh, Watcher, beans needing updates, and resources retaining initial configuration |

Cross-check both deployment artifacts and runtime configuration. A bootstrap dependency may come from an internal starter; a `SPRING_CONFIG_IMPORT` variable may be injected by a Helm chart; a `-Dspring.cloud.bootstrap.enabled=true` flag may live in a startup script.

Do not copy Secret values into the table. For credentials, record key names, expected sources, and evidence of successful authentication. For test properties such as `sample.banner`, you can use distinct values to tell sources apart.

If there are custom `BootstrapConfiguration`, `PropertySourceLocator`, or decryption mechanisms, list the behaviors they provide. They do not automatically convert to Config Data just because configuration files are moved.

## 4. Example: Migrating an Application Reading a ConfigMap via API

The example uses:

- Application `orders-api`, namespace `learning`.
- ConfigMap `orders-api`.
- Profile `k8s` to enable importing when deployed to Kubernetes.
- Three test properties: `sample.banner`, `sample.limit`, `sample.remote-marker`.
- Secret API and `DiscoveryClient` are disabled in this minimal example.

In a real project, keep the discovery or load-balancing features the application needs; do not copy steps that disable them if that is outside the migration scope.

### 4.1. Pre-Migration State

Assume the application currently has legacy bootstrap enabled and has the following `bootstrap.yaml`:

```yaml
spring:
  application:
    name: orders-api
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: orders-api
        namespace: learning
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
```

The example intentionally disables looking up additional profile-specific resources to isolate a single ConfigMap. If your current system relies on those resources, document and preserve the source selection rules instead of applying this value mechanically.

### 4.2. Keep the Exact Starter Providing the Provider

With Fabric8, the configuration starter for this example is:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

The configuration starter provides ConfigMap/Secret integration; the `DiscoveryClient` starter does not replace it. Use only one client family—do not combine Fabric8 and Kubernetes Java Client starters. [Kubernetes Starters](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html)

Remove `spring-cloud-starter-bootstrap` if no component needs it anymore, and check transitive dependencies as well. Remove bootstrap activation flags in the environment and startup scripts. If explicit disabling is needed during the transition, set `SPRING_CLOUD_BOOTSTRAP_ENABLED=false` in early startup configuration; do not rely solely on a value inside a late-loaded file.

### 4.3. Shared Configuration After Migration

Place in `application.yaml`:

```yaml
spring:
  application:
    name: orders-api
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false

sample:
  banner: from-jar
  limit: 5
```

The shared configuration does not declare a Kubernetes import, preventing local environments from accidentally loading sources from a cluster. The two `sample.*` values are illustrative defaults, not safe fallbacks for credentials or mandatory business settings.

### 4.4. Configuration for Kubernetes

Place in `application-k8s.yaml`:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: orders-api
        namespace: learning
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
```

In the container configuration, activate the profile:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "k8s"
  - name: SPRING_CLOUD_BOOTSTRAP_ENABLED
    value: "false"
```

This is an `env` snippet inside a Deployment container, not a standalone manifest. The Pod must use a ServiceAccount granted appropriate permissions to read the ConfigMap via the API.

To run locally with the example configuration, you can use:

```bash
java -jar orders-api.jar --spring.profiles.active=local
```

This command only illustrates running the built artifact. The `local` profile does not automatically load `application-k8s.yaml`; ensure the runtime environment has no external Kubernetes import overriding it.

### 4.5. ConfigMap for Verification

Assume the `learning` namespace already exists:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api
  namespace: learning
data:
  sample.banner: "from-configmap"
  sample.limit: "25"
  sample.remote-marker: "orders-config-v1"
```

The `data` values are written as strings. ConfigMaps are not meant to store passwords or tokens. [ConfigMap Characteristics](https://kubernetes.io/docs/concepts/configuration/configmap/)

The source name is chosen via Spring Cloud Kubernetes configuration, such as `config.name` or `config.sources`. Do not invent syntax like `kubernetes:orders-api` or `kubernetes:learning/orders-api` to select resources; the example uses the proper `kubernetes:` import location and declares name and namespace through provider properties.

In the example, `include-profile-specific-sources: false` avoids querying additional profile-specific ConfigMaps. Defaults and other options must be cross-checked by version. [Configuration Properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html)

### 4.6. Finishing the Legacy Configuration Cleanup

Once all required properties have been moved to places loaded at the right time:

1. Remove the unused bootstrap file from application resources and related volume mounts.
2. Verify no legacy bootstrap activation flags remain in the deployment environment.
3. Confirm the new artifact actually contains `application-k8s.yaml`.
4. Inspect the new Pod configuration, not just manifests in source control.

A `bootstrap.yaml` remaining in the JAR does not by itself prove it is loaded, but leaving inactive configuration behind makes future edits prone to targeting the wrong file. Conversely, if that file is explicitly imported as a regular file, it can still participate in Config Data; inspect the actual loading path.

## 5. Verify Precedence Order Rather Than Assuming It Stays Unchanged

This is a primary migration risk: the application starts up, but effective values have changed.

With Config Data, imported data has higher precedence than the document declaring the import. When an import list contains multiple locations, later entries take precedence over earlier ones. Sources such as environment variables, system properties, and command-line arguments can still override imported data. [Kubernetes Config Data PropertySource Precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence)

In the example, with no other sources, the `k8s` profile should receive `sample.banner=from-configmap` and `sample.limit=25`. When adding an environment variable:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "k8s"
  - name: SAMPLE_BANNER
    value: "from-env"
```

The banner value is expected to become `from-env`, while limit remains `25`. If `--sample.banner=from-cli` is added in another test, that argument is expected to win over the environment variable.

| Test condition | Expected `sample.banner` | Expected `sample.limit` |
| --- | --- | --- |
| Local, no external import or override | `from-jar` | `5` |
| Kubernetes, valid ConfigMap | `from-configmap` | `25` |
| Kubernetes and `SAMPLE_BANNER=from-env` | `from-env` | `25` |
| Same as above, plus `--sample.banner=from-cli` | `from-cli` | `25` |

These are expected outcomes for the sample configuration, not proof that they have run in your environment. Compare both the effective values and their sources.

If the application also imports Config Server, files, or configuration trees, document their ordering within the same configuration scope. Do not assume a source always wins just because it lives in a Secret, inside the cluster, or is declared on the last line of a file.

When enabling both ConfigMap and Secret PropertySources simultaneously, there are also precedence rules inside the provider. For the 3.3 branch used in this lesson, the documentation specifies that ConfigMaps win over Secrets when keys collide. Avoid storing a sensitive key in both sources expecting the Secret to take higher priority automatically. [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html)

## 6. Handle Profiles and Namespaces at the Right Time

### 6.1. Profiles Select Configuration Documents Before Import

In the example, `k8s` serves to enable `application-k8s.yaml`. Setting the profile externally such as `SPRING_PROFILES_ACTIVE=k8s` makes this intent clear.

Do not place `spring.profiles.active` inside profile-specific files themselves or documents activated by `spring.config.activate.on-profile`. Spring Boot restricts such declarations. Nor should you expect an as-yet-unlocated ConfigMap to activate the profile the application needs to know how to find it. [Spring Boot Profile Rules](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html)

Another approach is using documents activated by `spring.config.activate.on-cloud-platform: kubernetes`. If choosing that approach, test platform detection in the real runtime environment along with override flags. Avoid combining multiple activation strategies at once just to "be sure," as it makes determining which document is active harder.

### 6.2. Distinguish Three Kinds of Profile-Specific Configuration

The following concepts are related yet distinct:

- Application's `application-k8s.yaml`: selected by Spring Boot based on active profiles.
- Additional ConfigMap, e.g., `orders-api-prod`: determined by Spring Cloud Kubernetes source selection rules.
- Profile-specific YAML documents or keys inside a single ConfigMap: processed by the provider from the source content.

If the system uses profile-specific sources, test the exact resource names, profile sets, and prefixes before and after migration. Do not assume selecting the `prod` profile always has the same effect across all ConfigMap storage layouts. [Selecting and Processing ConfigMaps](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html)

### 6.3. Namespace Must Be Available Before Reading Sources

The example sets `namespace: learning` to reduce variables. In multi-namespace deployments, you can supply the Pod's namespace via the Downward API and bind it to the provider configuration rather than hardcoding per environment.

Whichever approach is used, the namespace selection value must be available before loading sources. Do not place it solely inside the very ConfigMap the client does not yet know where to find. Explicit namespace configuration, the client's namespace, and the ServiceAccount namespace file all play a role in resolution; the namespace currently selected on an administrator's workstation does not determine the namespace of the JVM inside a Pod. [Namespace Resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html)

## 7. API, Mounted Files, and Configuration Trees Are Distinct Options

Migration is an appropriate time to confirm whether the application actually needs to call the API.

| Source type | Import example | Prerequisites |
| --- | --- | --- |
| ConfigMap/Secret via Spring Cloud Kubernetes | `kubernetes:` | Provider with right dependencies, source identity, credentials, and RBAC |
| A mounted YAML file | `file:/etc/orders/application.yaml` | File is mounted and readable by the process |
| Each property in a separate file | `configtree:/etc/orders-secrets/` | Directory and filenames match the property contract |
| Environment variables received by container | No separate import needed for env vars | Variable names map accurately to property names |

With `configtree:`, filenames and directory trees form property names; file contents are values. A file containing an entire YAML document needs to be imported as a YAML file, not automatically turned into multiple keys because it sits inside a configuration tree directory.

Spring Boot's `optional:` prefix allows a supported location to be missing, such as `optional:file:./local-overrides.yaml`. It does not mean authentication, authorization, or invalid data errors are ignored. Only use this option when a missing source is part of the design. [File and Configuration Tree Imports](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html)

If choosing to read Secrets via the API on the 3.3 branch, explicitly enable Secret PropertySource and `spring.cloud.kubernetes.secrets.enable-api=true`, while keeping permissions within the required scope. If Secrets are already mounted, do not enable API reading just to complete the migration. [Secret PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html)

Switching from bootstrap to Config Data does not replace authentication against the API server. Likewise, switching to mounted files does not migrate service routing or load balancing configuration; check each feature the application uses.

## 8. Keep Failure Policies and Startup Timing Intentional

Three questions require separate answers:

1. If a location or source does not exist, is the application allowed to start?
2. If loading a source fails, should the application fail immediately or retry within limits?
3. If the source exists but is missing keys or has wrong types, where does the application detect it?

In the sample, `config.fail-fast=true` and `config.retry.enabled=false` make loading errors directly observable. However, do not assume every missing ConfigMap or missing property throws the exact same exception type. Verify the provider for your exact version and add validation for business contracts.

If the system needs retry, keep retry counts, backoff, and retry dependencies bounded as required by your version branch. Budget startup time including API calls and total wait time; compare against the startup probe and rollout deadline. Do not increase retries indefinitely to mask 403 errors or wrong namespaces.

### Verifying Required Configuration With Test Data

Place the following bean in a Spring-scanned configuration class. It only runs when the `k8s` profile is active:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.util.StringUtils;

@Bean
@Profile("k8s")
ApplicationRunner verifyImportedConfiguration(Environment environment) {
    return args -> {
        String marker = environment.getProperty("sample.remote-marker");
        Integer limit = environment.getProperty("sample.limit", Integer.class);

        if (!StringUtils.hasText(marker)) {
            throw new IllegalStateException(
                "Missing required property: sample.remote-marker"
            );
        }

        if (limit == null || limit <= 0) {
            throw new IllegalStateException(
                "sample.limit must be a positive integer"
            );
        }
    };
}
```

The defaults in the JAR do not contain the marker, so the example catches cases where the application silently falls back entirely to local configuration. The marker is a diagnostic tool, not security proof of origin; another source could still supply the same key. Verify provenance when confirming migration.

In a real application, validate mandatory business keys and ensure error messages do not leak Secrets. Successful bean binding also does not confirm that connection pools or external clients are working.

## 9. Verifying Migration With a Behavior Matrix

The checks below are practical guidelines, not pre-run results.

| Test case | Evidence to collect |
| --- | --- |
| Local without cluster | Application uses local configuration, without attempting unintended Kubernetes loads |
| Pod with valid ConfigMap | Expected banner, limit, marker, and corresponding source |
| Environment variable override | Result matches the approved precedence rules |
| Required source fails to load | Application fails according to policy, not serving with wrong defaults |
| API returns 403 | Identity, verb, and denied resource visible; do not fix by re-enabling bootstrap |
| Mis-typed configuration | Validation or binding detects it before serving traffic |
| Multiple profiles | Effective source set and values match pre/post contract |
| No legacy bootstrap left | Dependencies, runtime flags, and loading path verified |
| Watcher or refresh present | Reads new configuration and updates resources as designed |

You can start collecting evidence in a learning environment with these commands:

```bash
kubectl get configmap orders-api -n learning
kubectl get pods -n learning -l app=orders-api
kubectl logs deployment/orders-api -n learning -c app --tail=100
```

If there are multiple Pods, target specific Pods to avoid looking only at one replica's logs. Verify the actual ServiceAccount and `get`, `list` permissions appropriate for the client. `watch` is needed only when a component actually watches; permissions for `DiscoveryClient` or Watcher must be evaluated based on their functions. [Permissions by Kubernetes Component](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html)

To inspect property sources, use internal diagnostics or secured Actuator endpoints. Keep value sanitization enabled and access restricted; do not expose `env` or `configprops` publicly to verify a migration. [Actuator and Sensitive Data](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.sanitization)

### Reading Configuration at Startup Differs From Runtime Updates

The import line does not automatically enable Kubernetes watching or refresh every bean. If the system includes Configuration Watcher, separately verify its namespace, labels, Watcher permissions, target notification destination, and bean refreshability.

For volume-based configuration, files projected into the Pod have propagation delay; refreshes must coordinate with when files have actually changed. Connection pools or clients holding credentials may require separate replacement procedures. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Do not conclude migration is complete just because initial startup reading works if the operational contract also requires runtime configuration updates.

## 10. Common Post-Migration Errors

| Symptom | Hypothesis to check | Resolution |
| --- | --- | --- |
| Cannot resolve `kubernetes:` location | Missing provider, wrong starter, or incompatible version | Check dependency set and documentation for exact branch |
| Starts but gets only JAR defaults | Profile file not selected, import overridden, or source not loaded | Check active profiles, effective imports, and marker |
| Still reading old configuration | Bootstrap still present, old Pod, or overriding environment settings | Inspect artifact and runtime of the new Pod |
| Behavior differs between local and cluster | Environment variables, credentials, or namespaces differ | Compare input contracts between both environments |
| Same key gets a different value after migration | Precedence rules or source set changed | Identify the winning source and test conflicting values |
| 403 on startup | ServiceAccount lacks permissions for operations the client uses | Fix exact permissions and namespace, keeping scope narrow |
| Invalid profile or misplaced profile config error | Active profile set inside a profile-specific document | Move declaration to a supported input |
| Custom bean no longer created | Extension registered only in the bootstrap context | Move extension to an appropriate mechanism and test separately |
| ConfigMap changes but bean does not update | No refresh flow configured or bean is not refreshable | Verify runtime update or use rollout per design |

The word "bootstrap" in a class name or log line is not enough to prove legacy bootstrap is enabled: other internal mechanisms may use the same term. Rely on dependencies, activation flags, and the actual sources that participated in loading configuration.

## 11. Verifiable Rollout and Rollback

Before rollout, preserve the old artifact alongside its deployment configuration, ConfigMap/Secret names or versions, and corresponding runtime flags. The old version must be capable of running again with the recorded configuration set.

Recommended rollout sequence:

1. Confirm the version set and choose exactly one configuration loading mechanism.
2. Run local and test-environment cases using non-sensitive data.
3. Deploy a canary Pod group with the new artifact and configuration.
4. Check effective configuration, readiness, startup errors, and business behavior.
5. Expand rollout once conditions pass; monitor an additional refresh cycle if the system requires it.

Define explicit stop criteria, such as new Pods missing mandatory configuration, startup time exceeding budget, or rising error rates. Do not use re-enabling bootstrap on an artifact using Kubernetes import as a temporary hotfix.

When rolling back, restore a compatible pair of artifact and configuration. `kubectl rollout undo` restores Deployment revision history; it does not automatically revert ConfigMap or Secret contents modified in place. If using version-named configuration resources, ensure the old Deployment still references an existing version.

A rollback must be verified with the same properties and business operations used to evaluate the rollout. A Pod returning to `Running` status is not enough to confirm configuration is right.

## 12. Hands-On Lab and Completion Criteria

Execute in the learning namespace with the sample ConfigMap:

1. Record banner, limit, marker, and source before migration in the bootstrap configuration.
2. Switch to the `application.yaml` and `application-k8s.yaml` pair, removing bootstrap activation.
3. Test local and Kubernetes runs against the expected-values table.
4. Add and then remove `SAMPLE_BANNER` to confirm override sources.
5. Make the source fail to load and confirm the application does not serve with unintended defaults.
6. If using profile-specific sources or refresh, test an additional case matching the system contract.
7. Restore the old artifact and configuration to verify rollback.

Report the lab using four columns: input conditions, expected result, observed result, and source of evidence. Clearly distinguish checks already performed from checks still planned.

Confirm migration completion only when evidence covers all of the following:

- The Boot, Cloud, Kubernetes, and client set supports the chosen approach.
- The application uses a single configuration loading mechanism, with no legacy flags or files left to cause confusion.
- Application name, namespace, sources, prefixes, and profiles match the contract.
- Critical properties have the right values, types, and effective sources.
- Missing sources, API errors, and invalid configurations are handled according to policy.
- RBAC, Pod availability, and active Kubernetes features still meet requirements.
- Configuration update and rollback procedures have been verified within the required operational scope.
