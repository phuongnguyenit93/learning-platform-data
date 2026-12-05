# Separating Shared Configuration and Application-Specific Configuration

In the **Configuration Design** chapter of the **SPRING_CLOUD_KUBERNETES** module, an important decision is determining which values should be shared across multiple applications and which values belong to each individual application's ownership.

If everything is grouped into one large ConfigMap, a small change can impact many services. If every value is copied to each application, updating values and detecting configuration drift become difficult. The design needs to clarify the **meaning, owner, consumer set, and change mechanism** of each configuration group.

This lesson uses `orders-service` and `inventory-service` in the `commerce-prod` namespace. The API integration example references Spring Cloud Kubernetes **5.1.0**, using Config Data and named sources. When applying this in practice, choose Spring Boot, Spring Cloud, and starters according to your project's compatible BOM.

## 1. "Shared" Must Mean a Shared Contract, Not Just a Shared Value

Having two applications both use a `2s` timeout is not enough to conclude that the timeout belongs in shared configuration.

You need to ask further:

- Do the timeouts have the same technical meaning and the same unit?
- Do the two applications share the same latency budget?
- Who is allowed to change the value?
- When changed, should both applications receive that same change?
- Do the two applications need to be deployed and rolled back independently?

For example, `2s` might be the timeout for a lookup query and also the timeout for a report export job. The two identical numbers may simply be a coincidence. Merging them into `global.timeout` creates an unnecessary coupling between two business capabilities.

Conversely, if the platform team provides a Catalog client contract with clear semantics for `connect-timeout` and `read-timeout`, the defaults of that contract can be shared by applications that adopt the contract.

### Four Groups to Distinguish

| Group | Purpose | Example |
| --- | --- | --- |
| Defaults packaged with the application or library | Baseline values tested alongside source code | Formatting defaults or local behavior |
| Configuration shared within a scope | A contract used by multiple consumers with a designated owner | Shared client timeout defaults, observability environment identifier |
| Application-specific configuration | Decisions belonging to the business logic or deployment of one application | Order reservation TTL, sync batch size |
| Secret data | Data requiring separate read permissions and lifecycle management | Passwords, tokens, private keys |

"Application-specific" describes ownership and scope of use. It does not mean the data has to be a Secret. An application-specific batch size can still be non-sensitive configuration.

"Shared" also does not mean it is allowed to be public. A credential needed by multiple components must still be managed as a secret, and you should evaluate whether the credential should truly be shared at all.

## 2. Choosing Boundaries by Consumer and Change Lifecycle

You can use the following questions when classifying a key:

| Question | If the answer differs across applications |
| --- | --- |
| Who is responsible for the meaning and value? | Ownership should be separated |
| Who needs to read the data? | Distribution or access scope should be separated |
| When does it need to be updated? | Change lifecycles should be separated |
| Is overriding allowed? | The contract should be documented explicitly rather than relying on source order |
| Is the data sensitive? | Appropriate source type and protection controls are needed |
| Who is affected when rolling back a change? | Sharing scope should be reduced if the blast radius is too large |

Shared configuration is useful when consumers agree on both its meaning and its change process. It should not become a dumping ground for keys that do not yet have a clear home.

Example classification for the illustrative system:

| Key | Suggested Classification | Reason |
| --- | --- | --- |
| `platform.telemetry.environment` | Shared across the environment | Same observability environment identifier |
| `clients.catalog.connect-timeout` | Default of the shared client contract | Same meaning and unit; documented exceptions allowed |
| `clients.catalog.read-timeout` | Shared default, application-overridable | Wait budgets may differ per call flow |
| `clients.catalog.base-url` | Application declares specific dependency | The application decides which upstream source to call |
| `orders.reservation-ttl` | Specific to orders-service | Tied to order reservation business rules |
| `inventory.sync.batch-size` | Specific to inventory-service | Tied to synchronization algorithm |
| Orders database credentials | Dedicated Secret for the consumer | Separate permission scope and authentication lifecycle |

This is a design option for the example, not a rule that every base URL must always be separate or every timeout should always be shared.

Two applications might declare the same URL today while still retaining the right to choose their dependencies independently. Conversely, an endpoint may be placed in a shared source if the platform contract requires all consumers to use the same endpoint.

## 3. Designing Configuration Layers and Override Rules

An easy-to-explain structure may consist of:

```mermaid
flowchart TD
    A["Defaults packaged with the application"] --> B["Shared source in the environment"]
    B --> C["Application-specific source"]
    C --> D["Permitted deployment overrides"]
    D --> E["Effective value bound and used"]
```

The diagram shows the design intent: the specific layer can replace defaults that are permitted to be overridden in the shared layer. The actual `PropertySource` order still must be configured and verified according to the loading mechanism.

Contracts should be documented for each key of importance:

| Contract Attribute | Example |
| --- | --- |
| Name | `clients.catalog.read-timeout` |
| Meaning | Read timeout limit for the system's Catalog client |
| Type and unit | Duration, using `ms` or `s` suffix |
| Default owner | Platform team |
| Permitted overwriter | Application team based on call-flow latency budget |
| Value domain | Must be positive; specific operational bounds defined by the system |
| Application mechanism | Startup/rollout or a supported reload mechanism |
| Evidence | Actual bound value and client behavior |

### Defaults and Mandatory Policies Are Two Different Kinds of Decisions

If an application loads an application-specific source with higher precedence, placing a key in the shared source does not make that value an immutable policy.

For example, a mandatory requirement not to disable TLS verification must be enforced through client design, configuration checks, and appropriate controls. Do not simply place `tls.verify=true` into a shared ConfigMap and assume applications cannot override it.

Similarly, standard RBAC does not restrict writes at the individual key level within `ConfigMap.data`. Someone with permission to edit an application-specific ConfigMap can add a key that collides with a shared key. If you need to restrict which keys may be overridden, the configuration management workflow and tooling must validate that contract.

## 4. Example with One Shared Source and Two Specific Sources

The example uses flat keys in `data` to focus on source separation. Values are written as strings, matching the ConfigMap structure described in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

### Shared ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: commerce-shared-v1
  namespace: commerce-prod
  annotations:
    configuration.example/owner: platform-team
immutable: true
data:
  platform.telemetry.environment: "prod"
  clients.catalog.connect-timeout: "500ms"
  clients.catalog.read-timeout: "2s"
```

`v1` and `immutable: true` represent one release choice: keep a versioned name bound to one dataset, then create a new name when the data changes. This is the strategy used in the example, not a mandatory requirement for splitting shared configuration.

The `configuration.example/owner` annotation is a convention defined by the illustrative system. It does not automatically create RBAC permissions or an approval workflow.

### Specific ConfigMap for orders-service

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service-config
  namespace: commerce-prod
  annotations:
    configuration.example/owner: orders-team
data:
  clients.catalog.base-url: "http://catalog-api:8080"
  clients.catalog.read-timeout: "800ms"
  orders.reservation-ttl: "15m"
```

`orders-service` replaces the default read timeout because the order-creation flow has its own budget. This is an intentionally documented override, not an accidental conflict.

### Specific ConfigMap for inventory-service

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-service-config
  namespace: commerce-prod
  annotations:
    configuration.example/owner: inventory-team
data:
  clients.catalog.base-url: "http://catalog-api:8080"
  inventory.sync.batch-size: "200"
```

`inventory-service` does not redeclare the read timeout, so it uses the default from the shared source.

Service names and values are illustrative data. The `platform.*`, `clients.*`, `orders.*`, and `inventory.*` keys belong to the application/library contract; Spring does not automatically configure business clients just because these keys appear.

## 5. Loading Sources with Spring Cloud Kubernetes

For `orders-service`, the source-loading configuration is packaged with the application or provided early from the deployment environment:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: commerce-prod
        read-type: SINGLE
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        retry:
          enabled: false
        sources:
          - name: commerce-shared-v1
          - name: orders-service-config
      secrets:
        enabled: false
      discovery:
        enabled: false
```

The example requires a compatible Config starter, such as `spring-cloud-starter-kubernetes-fabric8-config`, along with the appropriate authentication path and Kubernetes permissions.

For `inventory-service`, replace the application name and application-specific source:

```yaml
spring:
  application:
    name: inventory-service
  cloud:
    kubernetes:
      config:
        sources:
          - name: commerce-shared-v1
          - name: inventory-service-config
```

The second snippet is the corresponding replacement section within the full configuration above, not a standalone complete source-loading configuration.

How to declare multiple sources and their processing order is described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html). In this example with explicit source ordering, the application-specific source is placed after the shared source to override colliding keys.

### Meaning of the Options

| Option | Purpose |
| --- | --- |
| Named `sources` list | Specifies the set of sources to read and their order |
| `read-type: SINGLE` | Selects the path that reads each resource individually by name in the illustrative version |
| Disable profile-specific sources | Keeps the example restricted to the listed resources only |
| Disable name prefix | Preserves canonical key names, enabling overrides on the same key |
| `fail-fast: true` | Applies the failure policy when source loading encounters errors handled by that mechanism |
| Disable retry | Keeps the example's startup path easy to observe |
| Disable Secret and discovery | The example only needs to read non-sensitive configuration |

`fail-fast` does not replace validating that all required properties are present. You must verify separately how the system behaves when a resource does not exist versus when the data is missing keys.

Do not place the source-discovery configuration solely inside the very ConfigMap waiting to be discovered. Do not simultaneously load the same data via legacy bootstrap and Config Data import; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

### Expected Results

When no other sources override them:

| Key | orders-service | inventory-service |
| --- | --- | --- |
| `platform.telemetry.environment` | `prod`, from shared source | `prod`, from shared source |
| `clients.catalog.connect-timeout` | `500ms`, from shared source | `500ms`, from shared source |
| `clients.catalog.read-timeout` | `800ms`, from specific source | `2s`, from shared source |
| `clients.catalog.base-url` | From orders source | From inventory source |
| `orders.reservation-ttl` | `15m` | Not provided by the two sources loaded by inventory |
| `inventory.sync.batch-size` | Not provided by the two sources loaded by orders | `200` |

The table describes the sources loaded in the example and does not mean an unloaded property will always be absent: the application can still receive it from another source if the system permits.

There is no automatic recognition from names like `shared` or `common`. Both applications read the shared source solely because of the configured source list.

## 6. Managing Key Names, Prefixes, and Other Override Sources

ConfigMap names and property names solve two different problems:

| Name | Role |
| --- | --- |
| `commerce-shared-v1` | Resource identifier and data version in the example |
| `clients.catalog.read-timeout` | Contract bound by application code |
| `commerce-prod` | Namespace containing the resource |
| `orders-service` | Spring application identifier |

Keep key names aligned with stable business or technical semantics. Do not force application code to know deployment resource names unless there is an explicit need for it.

### Choosing Clearly Between Overriding and Keeping Two Distinct Value Sets

In the example, `clients.catalog.read-timeout` in the orders source intentionally replaces the shared default. Both sides share one contract and one key name, so overriding makes sense.

If two sources contain two different endpoints that are both named `url`, you may need to keep both values. In that case, use two clear business prefixes, such as `clients.catalog.base-url` and `clients.pricing.base-url`, instead of letting one `url` win by accident.

Spring Cloud Kubernetes also supports prefixing by source name or an explicit prefix. Enabling a prefix changes the key names placed into the `Environment`; configuration and bindings must be aligned accordingly. It is not an access-control mechanism for deciding who can read data.

Do not enable `use-name-as-prefix` across all sources and continue expecting the original keys and the override rules in Section 5's table to remain unchanged.

### The Application-Specific Source Does Not Automatically Have the Highest Precedence in All Situations

Config Data sources are still subject to Spring Boot's general precedence order. For example, a command-line property can replace a value loaded from a ConfigMap:

```powershell
java -jar orders-service.jar --clients.catalog.read-timeout=600ms
```

In an environment where source loading succeeds and command-line properties are enabled, the expected value will be `600ms` instead of `800ms`. The ordering of environment sources, system properties, and command-line arguments is described in [Externalized Configuration](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html).

An emergency override should have an owner, a reason, and a removal time. Otherwise, editing a ConfigMap or rolling back to an older shared version may still fail to change a value that is being overridden by a higher-precedence source.

Maintain a table of keys allowed to overlap between shared and application-specific sources. Overlapping keys outside that list should be treated as a signal to investigate, rather than assuming "the application starts up" is sufficient.

## 7. Separating Read Permissions and Modification Permissions

A responsibility model might look like:

| Subject | Read shared source | Read orders source | Read inventory source | Expected modification permissions |
| --- | --- | --- | --- | --- |
| orders-service | Yes | Yes | Not needed | Does not modify configuration sources |
| inventory-service | Yes | Not needed | Yes | Does not modify configuration sources |
| Orders team pipeline | Task-dependent | Task-dependent | Not needed | Orders source within assigned scope |
| Platform team pipeline | Task-dependent | Deployment task-dependent | Deployment task-dependent | Publishes shared source according to process |

This is an intent matrix. It must be implemented using actual identities, Roles, and RoleBindings in the environment, not merely by putting a team name in an annotation.

With the named `SINGLE` path, no profile-specific lookup, and no watcher in the example, orders's read Role can be restricted to two resources:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: commerce-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames:
      - commerce-shared-v1
      - orders-service-config
    verbs: ["get"]
```

The Role must be bound via a RoleBinding to the actual ServiceAccount of the orders Pod. The namespace must exist, the Pod must use the correct ServiceAccount, and the client must execute the exact named-read path. This is an example Role for the scope above, not a complete deployment manifest set.

When a client or another feature issues additional requests, permissions must be designed separately for those requests. Do not apply a get-only Role verbatim to a batch read path or a watcher.

RBAC is scoped by resource and verb; grants are additive. Another binding can still expand the permissions of the same identity. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Organizationally "Specific" Does Not Guarantee Access Isolation

Putting orders keys in `orders-service-config` separates responsibilities, but does not prevent inventory from reading them if inventory is still granted broad `list configmaps` or read access to that resource from another grant.

Likewise, a key name like `orders.*` creates no security boundary inside a shared ConfigMap. Anyone who can read the resource can obtain the entire resource's data.

The same shared contract can be distributed as corresponding ConfigMaps in each environment namespace or application group. Maintaining one canonical managed source in your pipeline does not require every Pod to read from a central namespace.

## 8. Binding Configuration by Contract and Validating Required Data

When two layers combine to produce a client's property set, the application should validate the resolved result. Do not assume that having all ConfigMaps guarantees all keys and data types are valid.

For a Spring Boot example using Jakarta Validation and a compatible validation starter, place the following record in an appropriate Java file:

```java
import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "clients.catalog")
public record CatalogClientProperties(
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout) {

    @AssertTrue(message = "Catalog client timeouts must be greater than 0")
    public boolean isTimeoutsPositive() {
        return connectTimeout != null
                && !connectTimeout.isNegative()
                && !connectTimeout.isZero()
                && readTimeout != null
                && !readTimeout.isNegative()
                && !readTimeout.isZero();
    }
}
```

Register the record and report only the two non-sensitive demo fields:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(CatalogClientProperties.class)
class CatalogClientConfiguration {

    @Bean
    ApplicationRunner reportCatalogTimeouts(CatalogClientProperties properties) {
        return args -> System.out.printf(
                "catalog.connectTimeout=%s; catalog.readTimeout=%s%n",
                properties.connectTimeout(),
                properties.readTimeout());
    }
}
```

The configuration class must lie within the scope registered or scanned by the application. This style of binding and validation is covered by Spring Boot in [Type-safe Configuration Properties](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html#features.external-config.typesafe-configuration-properties).

Expected output with the sources from Section 4 and no other overrides:

```text
# orders-service
catalog.connectTimeout=PT0.5S; catalog.readTimeout=PT0.8S

# inventory-service
catalog.connectTimeout=PT0.5S; catalog.readTimeout=PT2S
```

This is expected output, not output run on a cluster. The `PT...` representation is Java's `Duration` string format, differing from input forms like `500ms` or `2s`.

The example does not create an HTTP client yet. Business components must receive and use the bound properties for the timeouts to actually take effect.

### Keep Different Forms of Evidence Separate

| Evidence | What it confirms |
| --- | --- |
| ConfigMap exists | The resource has been provisioned |
| Matching PropertySource/origin if tooling supports it | The application loaded the source under inspection |
| Binding and validation succeed | The effective dataset satisfies the validated portion of the contract |
| Reporting a few permitted keys | Illustrative values the application is currently seeing |
| Client behavior test | The component using the configuration actually applies the values |
| Permission check | The identity has no extra permissions beyond the intended design |

Successful validation does not prove the shared source was loaded if the required keys all have fallback values from elsewhere. When the shared source must be mandatory, verify the presence of the source itself or release metadata designed for that purpose.

Do not use a dump of the entire `Environment` or entire objects containing credentials as evidence. Configuration reporting should use an allowlist of keys and avoid sensitive data.

## 9. Rolling Out Shared Changes by Consumer Set

A change to `clients.catalog.connect-timeout` in the shared source can affect every application using that value. A change to `read-timeout` only affects consumers that do not have a higher-precedence override for the same key.

Therefore, consumers must be inventoried by both **source** and **effective key**. Knowing that orders reads `commerce-shared-v1` is not enough to conclude that every change in this source alters orders's value.

### Using Versioning to Reduce Simultaneous Changes

With the example's immutable ConfigMap:

1. Prepare `commerce-shared-v2` with the documented contract and changes.
2. Select one group of instances or one application to migrate first.
3. Update that group's source reference to v2 and deploy according to plan.
4. Verify the loaded source, bound values, and behavior.
5. Migrate the remaining consumers in waves.
6. Remove v1 only when no valid consumer still needs it and the retention period has elapsed.

At the same point in time, orders can use v2 while inventory still uses v1 if the contract is compatible for that transition period. This is a coordinated rollout option and must be tracked in inventory.

When changing a source name, also update the `resourceNames` permissions for consumers if access is restricted by name. Do not let a configuration version transition fail simply because the Role still permits only v1.

Rollback must consider both application versions and data versions. Rolling back an older Deployment does not automatically restore the contents of a mutable ConfigMap that was edited in place.

### If Choosing an In-Place Updated Shared Source

This is an alternative to the immutable `commerce-shared-v1` in the main example. When modifying a mutable shared source directly, you must know which applications receive the change, via which mechanism, and at what time.

Spring Cloud Kubernetes Configuration Watcher supports specifying multiple applications to notify via annotations. Example metadata for a specifically designed mutable shared ConfigMap:

```yaml
metadata:
  name: commerce-shared
  namespace: commerce-prod
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-service,inventory-service"
```

This fragment only illustrates notification routing metadata; it does not deploy the watcher or configure the refresh-receiving endpoint. The mechanism is described in [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#_monitoring_configmaps_and_secrets).

Do not assume the watcher automatically infers the full consumer graph solely from each application's `sources` list. The shared ConfigMap's name also does not have to match the names of the applications receiving notifications.

Receiving a notification, reloading a `PropertySource`, and updating a client are distinct steps. If the reload mechanism does not handle a client's or pool's lifecycle, choose a controlled rollout rather than assuming every component updates immediately.

## 10. Designs That Easily Create Unintended Dependencies

| Design | Problem | Adjustment |
| --- | --- | --- |
| One large ConfigMap for all services | Change scope and read permissions are hard to control | Split by contract, consumer set, and lifecycle |
| Putting orders keys in the shared source merely for convenience | Other services receive data outside their responsibility | Move back to an application-specific source |
| Sharing every identical value | Couples different semantics together | Check semantics and change patterns before merging |
| Every application copies all platform defaults | Hard to track versions and drift | Use a shared contract or appropriate library defaults |
| Enabling prefixes without updating bindings | Applications cannot read expected keys | Design the property namespace first |
| Letting arbitrarily chosen source order decide overrides | Results are hard to explain when adding sources | Explicitly specify the source set and override rights |
| Putting credentials in a shared ConfigMap | Expands the read scope of secrets | Separate secret sources and identities that need them |
| Putting config that enables all Kubernetes features in a shared source | Every application may incur extra API and RBAC requirements | Enable features only according to each application's needs |
| Editing a shared source and refreshing everything at once | Hard to limit blast radius or roll back per consumer | Roll out in batches with verification evidence |
| Having temporary overrides with no tracking | Changing the shared source does not produce the expected result | Manage the override lifecycle |

If both a ConfigMap and a Secret contain the same key, do not infer that the Secret automatically takes higher precedence just because it is sensitive. Spring Cloud Kubernetes documentation defines specific precedence rules between the two source types; see [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/order_of_configMaps_and_secrets.html). Good design avoids placing the same credential in both places.

For DiscoveryClient, LoadBalancer, health indicators, or Configuration Watcher, enable features by use case. A shared configuration aimed at standardizing observability should not inadvertently cause every application to start watching resources or reading Secrets.

## 11. Choosing the Right Level of Sharing as the System Grows

You can start with a domain-level shared source such as `commerce`, and then split it when consumer sets or change lifecycles diverge clearly.

For example:

| Group | Appropriate Consumers |
| --- | --- |
| Environment observability contract | Applications that adopt the same observability tagging approach |
| Catalog client contract | Applications using the exact client with the same property semantics |
| Orders business configuration | orders-service and components assigned the same responsibility |
| Inventory business configuration | inventory-service and components assigned the same responsibility |

There is no need to create one ConfigMap per key. If multiple keys must change together, share the same owner, and share the same consumer set, keeping them in one release unit can be easier to govern.

Nor is there a need to turn every constant into runtime configuration. Defaults tightly coupled to a library version may be better shipped with the library, so applications actively upgrade versions and test compatibility.

An explainable partitioning scheme must state **who owns it, who reads it, who may override it, how changes are applied, and who is affected by a rollback**. ConfigMaps and source lists are how those decisions are implemented; design quality lies in keeping those decisions clear as applications and environments evolve.
