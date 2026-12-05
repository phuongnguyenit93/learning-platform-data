# Shared Context, Application Context, and Profile Context

Spring Cloud Consul Config uses the Consul Key/Value Store as a configuration source for Spring Boot. Instead of putting every property into a single key, the application reads multiple **contexts** based on the application name and active profiles. This layered approach allows sharing default values across services, overriding them for a specific application, and further overriding them by environment such as `dev`, `test`, or `prod`.

The three concepts to distinguish are the **shared context** (`default-context`), the **application context** (application name), and the **profile context** (context name combined with profile). Spring Cloud Consul creates `PropertySource` instances from these contexts in a deterministic order of precedence. Understanding the exact order prevents placing a value in the wrong layer and avoids assuming that `application,prod` configuration always overrides an application's own configuration.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of prefix, default context, application context, and profile context.
- Predict the Consul KV paths queried from an application name and active profile.
- Organize shared values, application-specific values, and environment-specific values.
- Understand the precedence order among the four automatic contexts.
- Configure `default-context`, `name`, `profile-separator`, and `prefixes`.
- Choose between storing configuration as key-value pairs or YAML/Properties blobs.
- Inspect the property sources and final values received by the Spring `Environment`.

## How Does Consul Config Feed Data into the Spring Environment?

Consul provides a Key/Value Store. Spring Cloud Consul Config reads keys under the specified prefixes, creates multiple `PropertySource` instances, and adds them to the Spring `Environment`. The application continues using `@Value`, `Environment`, or `@ConfigurationProperties` just as when reading configuration from other Spring sources.

Spring Cloud Consul Config is an option for providing configuration directly from Consul KV. It is not a Spring Cloud Config Server backend: the application with Consul Config Client reads from the Consul Agent/KV by context rather than calling Config Server's `/{application}/{profile}/{label}` endpoint.

With Spring Boot 2.4 and later, the default way to connect is Config Data import:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "optional:consul:"
```

Required dependency in the application:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-consul-config</artifactId>
</dependency>
```

`optional:consul:` connects to the default Consul Agent at `localhost:8500` and allows the application to continue if the Consul source is unavailable. Omit `optional:` if Consul is a required source and the application must stop when configuration cannot be loaded. You can specify host/port in the import or use `spring.cloud.consul.host` and `spring.cloud.consul.port`; the address in the import takes higher precedence than the separately declared host/port.

With Config Data import, `bootstrap.yml` is not needed. If the application intentionally uses legacy bootstrap, `spring-cloud-starter-bootstrap`, or `spring.config.use-legacy-processing=true`, Consul Config properties must be placed in `bootstrap.yml` per that version's instructions.

## The Four Automatic Contexts

Spring Cloud Consul Config creates four contexts based on:

- `spring.cloud.consul.config.name`: the name used for configuration lookup; defaults to `spring.application.name`.
- `spring.cloud.consul.config.default-context`: the shared context; defaults to `application`.
- `spring.cloud.consul.config.profile-separator`: the character joining the context name and profile; defaults to a comma `,`.
- The configuration prefix: defaults to `config`.

Suppose the application has:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
```

With the default configuration, Spring Cloud Consul searches contexts in the following order:

```text
config/order-service,prod/
config/order-service/
config/application,prod/
config/application/
```

This is ordered from most specific to most general. Property sources above have higher precedence than property sources below. Properties in `config/application/` are shared across applications; `config/order-service/` applies only to the application named `order-service`.

```mermaid
flowchart TD
    A[Application: order-service] --> B[Profile: prod]
    B --> C[config/order-service,prod]
    C --> D[config/order-service]
    D --> E[config/application,prod]
    E --> F[config/application]
    C --> G[Highest priority PropertySource]
    F --> H[Lowest priority PropertySource]
```

### Shared Context: `application`

The default `application` context is where you place values that apply across multiple services, for example:

- Default timezone, locale, or date/time format.
- Default timeout for internal connections.
- Correlation header names or common logging conventions.
- Feature flags with a system-wide policy.

Consul KV example:

```text
config/application/platform.time-zone = Asia/Ho_Chi_Minh
config/application/platform.request-timeout = 3s
config/application/logging.level.root = INFO
```

These keys become default properties for applications using Spring Cloud Consul Config and reading the `config` prefix. Do not place passwords, tokens, or private keys in the shared context; a context read by many applications widens the access scope of sensitive data.

### Profile-Specific Shared Context: `application,prod`

This context holds values shared across applications when running with the `prod` profile. Example:

```text
config/application,prod/platform.request-timeout = 5s
config/application,prod/logging.level.root = WARN
```

Both `order-service` and `inventory-service` running with the `prod` profile can receive these values, unless overridden by a higher-precedence context.

### Application Context: `order-service`

The application context holds values specific to a single service, independent of profile:

```text
config/order-service/orders.max-items = 40
config/order-service/payment.gateway.connect-timeout = 2s
```

Other services do not automatically receive these keys if they use a different application name. This is the right place for `order-service`-specific configuration that remains the same across environments.

### Profile-Specific Application Context: `order-service,prod`

The most specific context combines the application name and the profile:

```text
config/order-service,prod/orders.max-items = 80
config/order-service,prod/payment.gateway.connect-timeout = 4s
```

These values apply only to `order-service` when running with the `prod` profile. If the same key appears in multiple contexts, the more specific context has higher precedence in the order described above.

## Precedence Order When the Same Key Appears in Multiple Places

The ordering of the four property sources is the most important point when designing contexts. For `order-service` and profile `prod`:

| Order | Context | Scope | Precedence |
|---:|---|---|---|
| 1 | `config/order-service,prod/` | One application, one profile | Highest |
| 2 | `config/order-service/` | One application, all profiles | High |
| 3 | `config/application,prod/` | All applications, one profile | Low |
| 4 | `config/application/` | All applications, all profiles | Lowest |

Example where the same key `platform.request-timeout` has these values:

```text
config/application/platform.request-timeout       = 3s
config/application,prod/platform.request-timeout  = 5s
config/order-service/platform.request-timeout     = 4s
config/order-service,prod/platform.request-timeout = 8s
```

For `order-service` running `prod`, the effective value is `8s`. If the key does not exist in `config/order-service,prod/` but exists in `config/order-service/`, the application-specific value wins over the `application,prod` value. This means a profile-independent application-specific configuration can override a profile-specific shared configuration.

When a key does not appear in a higher-precedence context, the Spring `Environment` continues looking up the value from the next property source. If the key is absent from all four contexts, the application may receive a value from `application.yml`, environment variables, system properties, or another Spring source according to Spring Boot's general precedence order.

Do not duplicate the same key into all four contexts without reason. Doing so makes it harder to trace the final value and increases the risk of unexpected behavior across environments.

## Configuring Names and Contexts

The default rules can be customized:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "optional:consul:"
  cloud:
    consul:
      config:
        enabled: true
        name: order-service
        default-context: application
        profile-separator: ','
        prefixes:
          - config
```

Meaning:

- `enabled`: enables or disables Consul Config; defaults to `true`.
- `name`: the application context name; if omitted, taken from `spring.application.name`.
- `default-context`: the shared context name; defaults to `application`.
- `profile-separator`: the character joining context name and profile; defaults to `,`.
- `prefixes`: one or more root folders containing contexts. Defaults to a single prefix `config`.

In the Spring Cloud Consul 5.1 documentation, `prefixes` is the recommended property for declaring one or more base folders; the singular `prefix` is deprecated in favor of `prefixes`. For older release trains, check the appendix for your exact version because property names and support may differ.

Example changing the separator to a hyphen:

```yaml
spring:
  cloud:
    consul:
      config:
        profile-separator: '-'
```

Then the profile contexts for `order-service` and `prod` become:

```text
config/order-service-prod/
config/application-prod/
```

Choose one consistent separator across all environments. If Consul KV already has keys using a comma and the application switches to a hyphen, the client will look up different contexts and may fail to load existing values.

If `spring.application.name` is not declared, the application context may not have the intended name. Keep the application name stable and avoid changing it arbitrarily, since that name affects both configuration and other Consul integrations such as service discovery.

## Multiple Prefixes and Custom Contexts

In versions supporting `prefixes`, data can be split into multiple groups:

```yaml
spring:
  cloud:
    consul:
      config:
        prefixes:
          - config
          - shared-platform
```

Each prefix creates a lookup area for the corresponding contexts. For example, service configurations can be placed in `config` and shared platform values in `shared-platform`. When the same key appears in multiple prefixes, check the actual property source order of the release train in use; do not assume the order solely from the YAML order without verification.

If you want to select specific contexts instead of the four automatic contexts, Config Data import allows specifying paths:

```yaml
spring:
  config:
    import: "optional:consul:consul.internal:8500/shared-platform;/teams/commerce"
```

This example requests reading the contexts specified in the import. When declaring contexts manually, carefully manage the sharing scope and ordering; do not assume the client will still automatically generate the four contexts from `application` and `spring.application.name` as in the automatic configuration.

## Storing Data as Key-Value or YAML

Spring Cloud Consul Config supports multiple ways to represent data in the KV Store. The chosen format determines key locations and content structure.

### `KEY_VALUE`: Each Property Is a Key

This is the default format. Each property is stored as a separate entry under the context. Example:

```text
config/application/platform.time-zone = Asia/Ho_Chi_Minh
config/order-service/orders.max-items = 40
config/order-service,prod/orders.max-items = 80
```

The advantage is that individual properties can be changed and ACLs can be granted per prefix/key. Agree on property naming, hierarchy separators, and key conventions to avoid multiple teams writing the same value under different names.

### `YAML`: One Document Under the `data` Key

If you want to manage multiple properties in a single YAML blob, configure:

```yaml
spring:
  cloud:
    consul:
      config:
        format: YAML
        data-key: data
```

With the `config` prefix, contexts are stored using the final key `data`:

```text
config/application/data
config/application,prod/data
config/order-service/data
config/order-service,prod/data
```

Example content at `config/order-service,prod/data`:

```yaml
orders:
  max-items: 80
payment:
  gateway:
    connect-timeout: 4s
```

Spring Cloud Consul reads the YAML from the `data` key and puts the properties into `Environment`. You can change the final key name with `spring.cloud.consul.config.data-key`.

### `PROPERTIES` and `FILES`

`PROPERTIES` uses a single blob stored in Java properties format, also under `data-key`. `FILES` is intended for setups using a tool like `git2consul` that pushes files from Git into separate Consul keys; the filename becomes the key and `.yml`/`.properties` files are parsed as configuration documents. Only choose `FILES` when a Git-to-Consul synchronization workflow is actually deployed.

Do not mix `YAML` blob storage with `KEY_VALUE` individual-key storage in the same context without a clear design. Choose one consistent format to make permissions, changes, and precedence easy to verify.

## Example Organizing Consul KV for Multiple Services

Suppose a system has `order-service` and `inventory-service`, both running `prod`. One way to organize it:

```text
config/
├── application/
│   ├── platform.time-zone
│   └── platform.request-timeout
├── application,prod/
│   └── logging.level.root
├── order-service/
│   ├── orders.max-items
│   └── payment.gateway.connect-timeout
├── order-service,prod/
│   └── orders.max-items
├── inventory-service/
│   └── inventory.batch-size
└── inventory-service,prod/
    └── inventory.batch-size
```

Shared values reside in `application`; common production adjustments reside in `application,prod`; service-specific properties reside in each application context; and environment-specific exceptions reside in the application-profile context.

A useful rule of thumb is to place a value in the narrowest layer only when it genuinely differs from the more general layer. If `orders.max-items` is always 40 across all environments, keep it in `order-service/`. If production requires 80, add an override in `order-service,prod/`.

## Inspecting Contexts and Final Values

After writing keys to Consul, verify using the exact running application name and profile:

1. Confirm `spring.application.name` and `spring.profiles.active` have the expected values.
2. Confirm `spring.cloud.consul.config.name`, `default-context`, `profile-separator`, and `prefixes` are not overridden by environment/JVM options.
3. Verify the KV paths exist in the Consul UI or API with an appropriate ACL token.
4. Start the application or trigger a reload according to the configured mechanism.
5. Inspect the Consul property sources added to `Environment` and their order.
6. Compare the final values against the expected values for each profile.

Example calling the Consul HTTP API to read keys by prefix (requires a suitable token/ACL if Consul has ACL enabled):

```bash
curl -sS \
  -H "X-Consul-Token: $CONSUL_HTTP_TOKEN" \
  "http://localhost:8500/v1/kv/config/order-service,prod?recurse"
```

The KV API returns data Base64-encoded in the `Value` field; use the Consul UI or an organization-approved decoding tool to inspect the content. Do not leave ACL tokens in shell history, logs, or shared examples.

To verify on the Spring side, you can use Actuator's `env` endpoint in a test environment to view property sources and the origin of a key. This endpoint can expose internal configuration, so only enable it temporarily, protect it with authentication/authorization, and disable it after verification. Do not rely solely on a key existing in Consul KV to conclude that the application received the right value; inspect the actual `Environment`.

## Profiles and Multiple Active Profiles

Spring Cloud Consul creates contexts based on Spring's active profiles. If the application activates multiple profiles, each profile can generate corresponding profile-specific contexts; profile ordering can affect property source ordering. For example, an application using `prod` and `region-hcm` can have per-profile contexts alongside the profile-less context.

Check the logs and `Environment` of your exact release train to confirm ordering when multiple profiles are active. Do not combine two profile names into a single context like `order-service,prod,region-hcm` unless your specific version/documentation specifies that behavior. If a property must have a value for a combination of multiple profiles, test the actual resolution behavior or design an explicit composite profile.

## Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Shared configuration cannot be read | Incorrect `prefix`/`prefixes` or `default-context` does not match KV keys | Check the actual prefix and contexts |
| Only shared configuration takes effect; app context is not read | `spring.application.name` or `spring.cloud.consul.config.name` differs from the folder name | Align the application name and key paths |
| Profile-specific config is not applied | Wrong `profile-separator`, profile is not active, or keys are in the wrong context | Check active profiles and separator |
| Application context value overrides `application,prod` value | This is the default order: app context sits above shared profile context | Put the override in `application,prod` only when there is no app-specific key, or put it in the app profile context |
| Changing separator causes all profile config to disappear | Old keys still use comma while client looks up another separator | Synchronize key migration and client update together |
| YAML is not parsed | `format: YAML` selected but content is not in the `data` key (or data-key was changed) | Check `data-key` and YAML structure |
| Config Data import cannot connect to Consul | Incorrect import address, host/port, or ACL token | Check import URI, network, ACL, and logs |
| An application receives the wrong context | Incorrect `name` or custom import context | Check resolved contexts and application name |

## Design and Operational Principles

- Use `application` for truly shared default values.
- Use `application,profile` for environment-specific adjustments that apply to multiple services.
- Use `<application>` for application-specific, profile-independent values.
- Use `<application><separator><profile>` for the narrowest exceptions.
- Keep application names stable and separators consistent across environments.
- Only add multiple prefixes when there are clear governance boundaries; test precedence order.
- Choose `KEY_VALUE` when you want to manage individual properties; choose `YAML`/`PROPERTIES` when you want to manage blobs per context.
- Do not store secrets arbitrarily in shared contexts; use appropriate ACLs and secret backends.
- Changes to Consul KV require review, audit, backup, and rollback procedures just like other configuration changes.
- After changes, confirm the application reloaded and beans actually use the new values; updating KV does not mean every singleton automatically updates.

## Conclusion

Spring Cloud Consul Config builds configuration from contexts based on prefix, application name, default context, and active profiles. By default, the four contexts are `config/{application},{profile}/`, `config/{application}/`, `config/application,{profile}/`, and `config/application/`, ordered from highest to lowest precedence.

A sound layered design makes it possible to share default values while still allowing each application and environment to override as needed. Keep `spring.application.name`, `default-context`, `profile-separator`, and `prefixes` consistent; choose an appropriate KV format; and verify the property sources and effective values in the Spring `Environment` before release.

## References

- [Spring Cloud Consul – Distributed Configuration with Consul](https://docs.spring.io/spring-cloud-consul/reference/config.html)
- [Spring Cloud Consul – Common Application Properties](https://docs.spring.io/spring-cloud-consul/reference/appendix.html)
- [Consul – Key/Value Store HTTP API](https://developer.hashicorp.com/consul/api-docs/kv)
