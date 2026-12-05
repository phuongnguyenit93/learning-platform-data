# Loading Configuration from Consul KV Using `spring.config.import`

Spring Cloud Consul Config allows a Spring Boot application to read configuration directly from the Consul Key/Value Store (KV) and place those values into the Spring `Environment`. The application uses `spring.config.import` to declare Consul as a Config Data source; Spring Cloud Consul automatically looks up contexts by application name and profile, creates `PropertySource` instances, and applies them in order of precedence.

This model allows multiple applications to share base configuration in Consul and override it with application/profile-specific configuration. There is no need to deploy a separate Spring Cloud Config Server: each Config Client connects to a Consul Agent/API to read KV. In return, Consul becomes a direct dependency during the startup and configuration update process of each application.

## 1. Consul KV and Spring Cloud Consul Config

Consul KV is a key/value store that can be used for configuration and metadata. Consul stores data on the servers in the cluster; the Consul Agent provides an API for clients to access it. Spring Cloud Consul uses Consul's HTTP API to read keys by prefix and convert them into property sources in Spring. Each datacenter has its own KV store; Consul does not automatically replicate KV across datacenters, so a synchronization plan is required if applications read configuration from multiple DCs.

Main components:

- **Consul Server cluster:** stores KV data and synchronizes state within the same datacenter.
- **Consul Agent:** the endpoint that the Spring Cloud Consul application connects to; defaults to `localhost:8500`.
- **Consul KV:** where configuration keys and values are stored.
- **Spring Cloud Consul Config:** the starter and auto-configuration that reads KV, resolves contexts by application/profile, and adds property sources to the Environment.
- **Spring Boot Config Data:** the mechanism for loading configuration sources via `spring.config.import`.

Spring Cloud Consul Config is a centralized configuration loading approach that replaces the Config Server/Client model. Applications read directly from Consul; Consul does not natively provide all the Git management, labels, Environment API, and configuration distribution features of Spring Cloud Config Server.

## 2. Adding the Dependency

In the Config Client application, add the `spring-cloud-starter-consul-config` starter. Use a Spring Cloud BOM compatible with the project's Spring Boot version to manage versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-consul-config</artifactId>
    </dependency>
</dependencies>
```

Do not manually choose a starter version different from the release train in use. Check the Spring Boot/Spring Cloud compatibility matrix and dependency tree when upgrading.

## 3. Declaring `spring.config.import`

Spring Boot 2.4 and later provide the Config Data API through `spring.config.import`. This is the default approach recommended by Spring Cloud Consul for loading configuration from Consul.

Minimal example in `application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "consul:"
```

If no host/port is specified in the import, the client connects to the Consul Agent at `http://localhost:8500`. You can specify the address in the import:

```yaml
spring:
  config:
    import: "consul:consul-agent.internal:8500"
```

Or configure the host and port separately:

```yaml
spring:
  cloud:
    consul:
      host: consul-agent.internal
      port: 8500
```

When the URI in `spring.config.import` includes a host/port, that value takes precedence over `spring.cloud.consul.host` and `spring.cloud.consul.port`.

### Requiring Connection or Allowing Missing Consul?

The two import forms have different behaviors:

```yaml
spring:
  config:
    import: "consul:"
```

Without the `optional:` prefix, the Consul source is required. If the Config Client cannot connect or fails to load the required source, startup fails.

```yaml
spring:
  config:
    import: "optional:consul:"
```

With `optional:`, the application can continue starting when Consul is unavailable or the optional configuration source does not exist. This suits certain development/test environments that have safe defaults. In production, if database endpoints, security modes, or business limits must be fetched from Consul, use a required import to avoid running silently with missing configuration.

The `spring.cloud.consul.config.fail-fast` property also controls how the Config module handles lookup errors: the default `true` throws an exception; setting `false` logs a warning and allows the application to continue. Explicitly choose an error policy rather than using optional/fail-fast to hide Consul outages.

## 4. No `bootstrap.yml` Needed When Using Config Data Import

With the `spring.config.import` model, declaring the Consul connection and Consul Config options in `application.yml` is sufficient. You do not need to add `spring-cloud-starter-bootstrap` just to read KV.

Complete configuration example for an application:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "consul:consul-agent.internal:8500"
  cloud:
    consul:
      config:
        enabled: true
        prefixes:
          - config
        default-context: application
        profile-separator: ","
        format: KEY_VALUE
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
        watch:
          enabled: true
          delay: 1000
          wait-time: 55
```

In this example, `CONSUL_CONFIG_ACL_TOKEN` must be supplied from the deployment environment or a secret manager. Do not store the token solely inside the Consul KV that the token itself is needed to access.

If the project intentionally enables legacy bootstrap via `spring.cloud.bootstrap.enabled=true`, `spring.config.use-legacy-processing=true`, or adds `spring-cloud-starter-bootstrap`, Consul Config properties must be placed in `bootstrap.yml` according to the legacy mechanism. Do not mix the two configuration loading models without a clear reason.

## 5. Four Consul Contexts Looked Up Automatically

Spring Cloud Consul builds contexts based on:

- `spring.cloud.consul.config.prefixes`: one or more KV prefixes. Defaults to a single prefix `config`.
- `spring.cloud.consul.config.name`: the application name used for lookup; defaults to `spring.application.name`.
- `spring.cloud.consul.config.default-context`: the shared context; defaults to `application`.
- Active profiles of the Spring Environment.
- `spring.cloud.consul.config.profile-separator`: the profile separator character; defaults to a comma `,`.

Suppose the application has:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
```

With prefix `config`, default context `application`, and profile separator `,`, the contexts are generated in specific-to-general order:

```text
config/order-service,prod/
config/order-service/
config/application,prod/
config/application/
```

More specific property sources come first and have higher precedence. Keys in `config/application/` are base configuration that can be shared across applications. Keys in `config/order-service/` apply only to the application named `order-service`.

Example of the same property declared across multiple contexts:

| Context | `orders.timeout` |
|---|---:|
| `config/application/` | `2s` |
| `config/application,prod/` | `4s` |
| `config/order-service/` | `3s` |
| `config/order-service,prod/` | `5s` |

With the property source order above, `order-service` running with the `prod` profile receives `5s`. The value in the most specific context wins. If a key is absent in that context, Spring continues resolving the value from lower-precedence contexts.

When an application has multiple active profiles, inspect the actual property sources in the runtime environment rather than assuming the profile combination order. The profile separator is customizable, but the same convention must be used when creating keys in Consul.

## 6. Organizing Prefixes and Contexts

In Spring Cloud Consul 5.1, you should use `prefixes` to declare one or more root folders:

```yaml
spring:
  cloud:
    consul:
      config:
        prefixes:
          - configuration
          - shared
        default-context: applications
        profile-separator: "::"
```

With the configuration above, Spring Cloud Consul looks up contexts under the `configuration` and `shared` prefixes, uses `applications` as the shared context, and joins profiles with `::`.

Example contexts that may be generated:

```text
configuration/order-service::prod/
configuration/order-service/
configuration/applications::prod/
configuration/applications/
shared/order-service::prod/
shared/order-service/
shared/applications::prod/
shared/applications/
```

`spring.cloud.consul.config.prefix` is the legacy singular property and is marked deprecated in the current documentation; use `prefixes` for new configurations. You can declare the list in YAML or as a comma-separated string in `application.properties`.

If you want to specify contexts manually instead of letting Spring Cloud Consul compute the four default contexts, you can include them in the import URI:

```properties
spring.config.import=optional:consul:consul-agent.internal:8500/contextone;/context/two
```

This example requests optional loading from `/contextone` and `/context/two`. When using a custom context list, verify the key structure and precedence order required by the application.

## 7. Choosing the Data Format in Consul KV

Spring Cloud Consul supports multiple ways to represent configuration in KV. The `spring.cloud.consul.config.format` property determines how it is read:

| Format | Storage layout | Best suited when |
|---|---|---|
| `KEY_VALUE` | Each property is a separate KV entry | You want to update individual keys and organize keys by prefix |
| `YAML` | A YAML document stored in the `data` key (default) of the context | You want to preserve YAML structure and group related properties |
| `PROPERTIES` | Java Properties content in the `data` key | You want to use `.properties` format |
| `FILES` | Each YAML/Properties file is placed into a separate key | Used with `git2consul` to sync files from Git into KV |

### KEY_VALUE: One Key per Property

`KEY_VALUE` is the default format. Example:

```text
config/application/server/port = 8080
config/application/management/endpoints/web/exposure/include = health,info
config/order-service,prod/orders/timeout = 5s
config/order-service,prod/orders/retry-limit = 3
```

Path segments under the context are mapped to dot-separated property names. For example, `config/order-service,prod/orders/timeout` provides the `orders.timeout` property for the corresponding context.

The advantage of this approach is that you can change a single property without rewriting the entire YAML document. When you need to update multiple related keys as a unit, use a controlled write workflow and verify the result to prevent applications from reading a partial configuration state mid-write.

### YAML: One Document in the `data` Key

Set the format:

```yaml
spring:
  cloud:
    consul:
      config:
        format: YAML
        data-key: data
```

With `order-service` and profile `prod`, the keys looked up can be:

```text
config/order-service,prod/data
config/order-service/data
config/application,prod/data
config/application/data
```

The value of the `config/order-service,prod/data` key is YAML content:

```yaml
orders:
  timeout: 5s
  retry-limit: 3

payment:
  gateway-url: https://payments.internal
```

`data-key` defaults to `data`; it can be changed if your organization's storage convention uses a different name. Ensure that the content inside the key is a valid YAML document.

### PROPERTIES: One Java Properties Document

Set `format: PROPERTIES`; the `data` key (or the configured `data-key` name) holds content such as:

```properties
orders.timeout=5s
orders.retry-limit=3
payment.gateway-url=https://payments.internal
```

The contexts and precedence rules are still based on application/profile; only the value parsing changes.

### FILES: Integration with git2consul

`git2consul` is a community tool that synchronizes files from Git into Consul KV. When using the `FILES` format, Spring Cloud Consul reads keys named after files, for example:

```text
config/application.yml
config/order-service.yml
config/order-service-prod.yml
config/inventory-service.yml
```

The value of each key must be valid YAML or Properties content. With profile `prod` and application `order-service`, Spring Cloud Consul can create property sources from files matching the application/profile name and shared files. Choose `FILES` when the pipeline already uses git2consul; if writing key/values directly, `KEY_VALUE`, `YAML`, or `PROPERTIES` is more appropriate.

## 8. Writing and Inspecting Keys with the Consul CLI

In a development environment, you can use the Consul CLI to inspect data:

```bash
consul kv put config/application/server/port 8080
consul kv put config/order-service,prod/orders/timeout 5s
consul kv get config/order-service,prod/orders/timeout
consul kv get -recurse config/order-service,prod/
```

`kv put` writes a key; `kv get` reads a key; `-recurse` lists and reads keys under a prefix. When ACL is enabled, CLI commands must use a token with the corresponding permissions.

For the YAML format, create a context key named `data` and store the entire YAML document in its value. Do not create individual subkeys like `orders/timeout` in the same context if the application is configured with `format: YAML`; the YAML format expects a single blob in `data-key`.

Consul KV treats keys as opaque strings. The `/` character is useful for organizing prefixes and recursive queries, but it is not a real filesystem directory. Consul KV limits each value to a maximum of 512 KB; do not use KV to store large binary files or data that belongs in a dedicated management system.

## 9. Securing Consul KV with an ACL Token

When Consul ACL is enabled, the application needs a valid token with permission to read KV. Spring Cloud Consul Config has its own property:

```yaml
spring:
  cloud:
    consul:
      config:
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
```

This is the token for Config KV. If the application also uses Consul Service Discovery, `spring.cloud.consul.discovery.acl-token` is the token for discovery operations; do not assume that both permission scopes should share the same token.

The token must be provisioned before Config Data import accesses Consul. Supply the token via an environment variable, a secret manager, or the platform's secret injection mechanism. Do not place the token only inside the Consul KV that the token itself needs to read; doing so creates a circular dependency.

### Read-Only Policy for an Application

With Consul 1.10 and later, recursively reading a KV prefix requires the `list` permission on the prefix; the `list` permission also allows reading child keys. The `list` policy must be enabled in Consul's ACL configuration (`acl.enable_key_list_policy=true`) if the cluster does not already enable it. Illustrative policy example for `order-service` and the shared `application` context:

```hcl
key_prefix "config/order-service/" {
  policy = "list"
}

key_prefix "config/order-service," {
  policy = "list"
}

key_prefix "config/application/" {
  policy = "list"
}

key_prefix "config/application," {
  policy = "list"
}
```

The two prefixes for the application cover the profile-less context (`order-service/`) and profile-specific contexts (`order-service,prod/`). The two `application` prefixes allow reading the base configuration inherited by the application. If you use a different prefix, a different default context, a different profile separator, or multiple prefixes, adjust the policy to match the actual paths.

The policy above only illustrates recursive read permissions. Do not grant `write` to a Config Client if the application only needs to load configuration. Use management tokens only to create policies/tokens; never use a management token for workloads.

## 10. HTTPS Connections and Token Protection

By default, the Consul Agent is accessed over HTTP on port `8500`. In production, use HTTPS/TLS according to the Consul cluster configuration and verify the agent/server certificate. Do not disable TLS verification as a shortcut to work around certificate errors.

Example scheme declaration:

```yaml
spring:
  cloud:
    consul:
      scheme: https
      host: consul-agent.internal
      port: 8501
      config:
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
```

If Consul uses custom certificates or trust stores, configure Spring Cloud Consul's TLS properties according to your organization's deployment setup. Protect certificate/private key files and keystore passwords like any other secret.

The ACL token is typically sent in the `X-Consul-Token` header when the client calls the Consul HTTP API. Do not log this header into logs, traces, or exception reports. Issue read-only tokens per application or application group, rotate them when permissions change, and revoke old tokens after rollout completes.

## 11. Config Watch and Updates When KV Changes

If Config Watch is enabled (default `true`), Spring Cloud Consul uses Consul's prefix-based blocking query capability to detect changes to keys relevant to the application. When new data is available, a Refresh Event is published in the application; this behavior is equivalent to calling the Actuator `/refresh` endpoint.

Key properties:

| Property | Default | Meaning |
|---|---:|---|
| `spring.cloud.consul.config.watch.enabled` | `true` | Enable/disable Config Watch |
| `spring.cloud.consul.config.watch.delay` | `1000` ms | Pause interval after the previous watch completes before starting the next one |
| `spring.cloud.consul.config.watch.wait-time` | `55` seconds | Duration the blocking query waits for Consul to return a result |

Example of disabling watch:

```yaml
spring:
  cloud:
    consul:
      config:
        watch:
          enabled: false
```

Watch uses a `TaskScheduler`; by default this is a `ThreadPoolTaskScheduler` with one thread. The default `wait-time` of 55 seconds is lower than the Consul client's default 60-second timeout. If you increase `wait-time`, ensure that the HTTP client timeout is greater than the blocking query wait time; otherwise, requests may time out before Consul responds.

Config Watch does not mean every singleton bean is recreated. A Refresh Event updates the Environment and triggers refresh/rebinding mechanisms supported by Spring Cloud. Beans that need target recreation typically must use `@RefreshScope`; beans that hold copied values in fields may continue holding stale values. Check `@ConfigurationProperties`, `@RefreshScope`, and dependency lifecycles before treating a property as runtime-refreshable.

## 12. Fail-Fast and Retry When Consul Is Unavailable

`spring.cloud.consul.config.fail-fast` defaults to `true`. If the Config Client cannot load required configuration, the application stops starting up. You can set it to `false` to log a warning and continue with the remaining configuration sources:

```yaml
spring:
  cloud:
    consul:
      config:
        fail-fast: false
```

Only use this when the application has safe defaults and the team accepts running without part of the Consul configuration. Do not use it for mandatory values such as database credentials, security policies, or payment endpoints where missing configuration would cause the application to behave incorrectly.

Spring Cloud Consul also supports retry when the agent is temporarily unavailable. Commonly used properties:

```yaml
spring:
  cloud:
    consul:
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1000
        max-interval: 2000
        multiplier: 1.1
```

According to the Spring Cloud Consul 5.0.x documentation, retry requires `spring-retry` and `spring-boot-starter-aspectj` on the classpath; dependency names may vary depending on the release train in use. The documented defaults are six attempts, an initial backoff of one second, and a multiplier of 1.1; `max-interval` caps the maximum sleep interval. Check the dependency tree and documentation for your exact version before relying on retry in production.

Retry only helps handle transient interruptions. If the token has expired, ACL permissions are missing, the prefix is wrong, or the YAML is invalid, increasing retry attempts will not fix the root cause.

## 13. Verifying That the Application Received the Right Configuration

After writing KV and starting the client, check in the following order:

1. **Consul Agent connectivity:** host/port/scheme are correct; the agent is reachable from the container or machine running the application.
2. **ACL:** the token is provisioned properly and has `list`/`read` permissions on every prefix the application needs.
3. **Application/profile:** `spring.application.name`, active profiles, and `spring.cloud.consul.config.name` match the stored contexts.
4. **Prefix/context:** `prefixes`, `default-context`, and `profile-separator` match the actual keys.
5. **Format:** `KEY_VALUE`, `YAML`, `PROPERTIES`, or `FILES` matches how the data was written.
6. **Environment:** inspect the property sources and resolved values in Spring.
7. **Beans:** confirm that `@ConfigurationProperties` or `@RefreshScope` beans actually receive new values after refresh.

In applications with Actuator, the `env` endpoint helps inspect property sources and current values; `configprops` helps verify values bound into beans. Only expose diagnostic endpoints on an administrative network, enable authentication/authorization, and keep sanitization enabled for passwords/tokens.

## 14. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Application fails to start and reports Consul Config Data resource does not exist | Consul is unreachable, wrong host/port, or required import | Check agent, network, URI, and decide between optional/required |
| Consul returns `403` | ACL token lacks permissions or is invalid | Check `spring.cloud.consul.config.acl-token`, policy, and `list` permission on prefixes |
| Discovery works but Config cannot read KV | `discovery.acl-token` is set without a separate config token, or policy only grants service permissions | Configure `config.acl-token` and appropriate KV permissions |
| Keys not found even though data appears in Consul UI | Wrong prefix, default context, application name, or profile separator | Compare the context paths computed by the client with the keys in KV |
| YAML is not bound | `KEY_VALUE` selected while storing a YAML blob, or missing `data` key | Select `format: YAML`, check `data-key` and YAML content |
| Some properties are missing | Wrong key structure, wrong format, or keys outside the read contexts | Use `consul kv get -recurse` to inspect prefixes and key paths |
| Value from shared context wins unexpectedly | Incorrect assumption about property source precedence | Check the order of the four contexts; application-specific contexts precede shared contexts |
| KV changes but bean still uses old value | Watch disabled, refresh event not arriving, or bean does not support refresh | Check watch logs, Environment, `@ConfigurationProperties`, and `@RefreshScope` |
| Watch frequently times out | `wait-time` is larger than HTTP client timeout or unstable network to agent | Keep wait-time lower than client timeout, check TLS/network |
| App still starts despite missing configuration | Import has `optional:` or `fail-fast=false` | Review error policy and safe defaults |

## 15. Change Management and Operating Consul KV

Consul KV is a configuration store; it does not natively provide a review workflow and pull request history like Git. To manage changes consistently, you should:

- Define conventions for prefixes, applications, profiles, and formats before multiple teams write data together.
- Reserve the `application` context for truly shared values; place service-specific values under the application's context.
- Use dedicated ACL tokens for writers/pipelines and read-only tokens for workloads reading configuration.
- Perform change reviews in Git or a pipeline before writing to KV.
- Record who made the change, timestamp, key path, and before/after values in an audit log; do not log secrets in plaintext.
- Maintain backups and a recovery plan. Consul supports snapshots for backing up state; test the restore procedure periodically.
- Avoid writing multiple related keys into inconsistent intermediate states; if atomic updates across multiple KV pairs are needed, consider the Consul transaction API and its limitations.
- Monitor Config Watch, ACL errors, configuration fetch latency, and application refresh status.
- Consider separating prefixes or Consul clusters/trust zones when teams have different secret and access-control requirements.

## 16. Deployment Checklist

| Item | Acceptance criteria |
|---|---|
| Dependency | Has `spring-cloud-starter-consul-config` and a compatible Spring Cloud BOM |
| Config Data | Has `spring.config.import=consul:` or the exact Consul URI |
| Agent | Consul Agent is reachable from the application's runtime environment |
| Application/profile | Application name and profile match KV contexts |
| Prefixes | Prefixes and default context align with key storage conventions |
| Format | KV structure matches `KEY_VALUE`, `YAML`, `PROPERTIES`, or `FILES` |
| ACL | Dedicated token, recursive read permissions on exact prefixes, no management token used |
| TLS | HTTPS/certificates verified in production |
| Watch | Enabled/disabled as needed; wait-time smaller than HTTP client timeout |
| Fail-fast | Clear decision made for when Consul is unavailable |
| Retry | Supporting dependencies present and finite backoff configured appropriately |
| Refresh | Beans designed for rebinding or refresh scope when needed |
| Observability | Logging, metrics, Environment/configprops checks, and ACL alerting in place |
| Backup | Snapshots and recovery procedures tested |

## 17. Key Principles to Remember

- Use `spring-cloud-starter-consul-config` and `spring.config.import=consul:` to load KV into Spring Boot Config Data.
- `optional:consul:` allows startup when Consul is unavailable; a required import fails startup when the source cannot be loaded.
- Consul Agent defaults to `localhost:8500`; a host/port in the import URI takes precedence over `spring.cloud.consul.host/port`.
- Default contexts use prefix `config`, application from `spring.application.name`, default context `application`, and a comma as profile separator.
- Specific application/profile contexts have higher precedence than general contexts; `application` holds shared base configuration.
- Use `prefixes` for new configurations; the singular `prefix` is deprecated.
- `KEY_VALUE` stores each property as a separate key; `YAML` and `PROPERTIES` store content under `data-key` defaulting to `data`; `FILES` is for git2consul workflows.
- Provision `spring.cloud.consul.config.acl-token` with least-privilege KV permissions; discovery permissions are a separate scope.
- Config Watch uses blocking queries to publish a Refresh Event; not every singleton bean is automatically recreated.
- Set `wait-time` smaller than the HTTP client timeout; handle transient errors with bounded retry.
- Protect tokens, use TLS, back up Consul KV, and govern changes via review/audit.

`spring.config.import` connects Spring Boot with Consul KV right during the Config Data loading phase. When prefix, application/profile, format, and ACL conventions are clearly designed, multiple applications can share base configuration and override it with their own contexts. Config Watch helps detect changes in KV, while applying values to beans depends on the refresh mechanism the application chooses.

## References

- [Spring Cloud Consul 5.1 — Distributed Configuration with Consul](https://docs.spring.io/spring-cloud-consul/reference/config.html)
- [Spring Cloud Consul — Common Application Properties](https://docs.spring.io/spring-cloud-consul/reference/appendix.html)
- [Spring Cloud Consul — Consul Retry](https://docs.spring.io/spring-cloud-consul/reference/retry.html)
- [Consul — Key/Value Store overview](https://developer.hashicorp.com/consul/docs/automate/kv)
- [Consul — ACL rules for Key/Value](https://developer.hashicorp.com/consul/docs/reference/acl/rule)
- [Consul — KV HTTP API](https://developer.hashicorp.com/consul/api-docs/kv)
