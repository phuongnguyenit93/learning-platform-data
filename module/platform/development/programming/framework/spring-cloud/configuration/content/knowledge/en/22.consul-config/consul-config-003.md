# prefix, default-context, and profile-separator

Spring Cloud Consul Config reads data from the Consul Key/Value Store and places it into the Spring `Environment` as `PropertySource` instances. So that multiple applications can share configuration while still overriding by service and environment, Spring Cloud Consul organizes data using context paths. Three properties govern how these paths are constructed: **`prefix`**, **`default-context`**, and **`profile-separator`**.

- `prefix` determines the root directory in Consul KV.
- `default-context` determines the shared context across applications.
- `profile-separator` determines the separator string between the context name and the profile when forming profile-specific contexts.

Understanding these three properties helps the team predict where to write keys in Consul, avoid reading the wrong context, and control precedence among shared configuration, application-specific configuration, and profile-specific configuration.

## 1. Consul Contexts and Spring PropertySource

Consul KV stores data as a key path tree. Spring Cloud Consul Config selects a set of context paths based on the application name and active profiles. Each context read contributes a `PropertySource` to the Spring `Environment`.

For example, an application with:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
```

With the default configuration, Spring Cloud Consul Config looks up contexts in order from specific to shared:

```text
config/billing-api,prod/
config/billing-api/
config/application,prod/
config/application/
```

In this example:

- `billing-api,prod` is the specific configuration for the `billing-api` application in the `prod` profile.
- `billing-api` is the application-specific configuration without a profile.
- `application,prod` is the shared configuration for applications in the `prod` profile.
- `application` is the shared configuration without a profile.

More specific contexts come first and have higher precedence. Therefore, a key declared in `config/billing-api,prod/` can override the same key from `config/billing-api/`, `config/application,prod/`, or `config/application/`. A key absent from a higher-precedence context can still be resolved from a lower context.

## 2. prefix: Root Directory of Configuration

`spring.cloud.consul.config.prefix` sets the root directory that Spring Cloud Consul Config uses to search for contexts. The default value is `config` in standard Spring Cloud Consul configuration.

Example changing the root to `configuration`:

```yaml
spring:
  cloud:
    consul:
      config:
        prefix: configuration
```

Then the four contexts in the `billing-api` and `prod` profile example become:

```text
configuration/billing-api,prod/
configuration/billing-api/
configuration/application,prod/
configuration/application/
```

`prefix` helps separate configuration data from other Consul keys such as service metadata, feature flags of other systems, or operational data. If multiple applications share a single Consul cluster, standardize the root by domain or environment, such as `configuration`, `platform/config`, or `production/config`.

Do not confuse `prefix` with the application name or profile. It only changes the root portion of the searched contexts; the application name, default context, and profile are still combined according to their own rules.

## 3. default-context: Shared Context for All Applications

`spring.cloud.consul.config.default-context` determines the default context name shared across applications. The default value is `application`.

Example changing the shared context to `shared`:

```yaml
spring:
  cloud:
    consul:
      config:
        default-context: shared
```

With `prefix: configuration`, the `billing-api` application and `prod` profile will look up the contexts:

```text
configuration/billing-api,prod/
configuration/billing-api/
configuration/shared,prod/
configuration/shared/
```

The `shared` contexts provide base configuration for multiple applications, such as default log levels, shared timeouts, or deployment region names. The `billing-api` contexts provide configuration specific to the billing service.

Example data:

```text
configuration/shared/logging.level.root = INFO
configuration/shared/acme.http.connect-timeout = 2s

configuration/billing-api/acme.billing.retry.max-attempts = 3
configuration/billing-api,prod/acme.http.connect-timeout = 5s
```

In this example, all applications using the `configuration` root can receive the shared log level and timeout from `shared`. Specifically, `billing-api` has its own retry setting; its `prod` profile overrides the timeout to `5s`.

`default-context` is the shared context name, not the default profile name. The default profile and list of active profiles are still determined by Spring Boot/Spring Cloud.

## 4. profile-separator: String Joining Profile to Context

`spring.cloud.consul.config.profile-separator` specifies the separator string between the context name and the profile when Spring Cloud Consul builds profile-specific contexts. The default value is a comma `,`.

Example changing the separator to `::`:

```yaml
spring:
  cloud:
    consul:
      config:
        profile-separator: '::'
```

With application `billing-api`, profile `prod`, prefix `configuration`, and default context `shared`, the paths will be:

```text
configuration/billing-api::prod/
configuration/billing-api/
configuration/shared::prod/
configuration/shared/
```

Changing the separator only changes how the context name and profile are joined. It does not rename the `prod` profile, does not change `/` directory hierarchy, and does not automatically create new profiles.

### When Should You Change the Separator?

Change the separator when your organization's key path convention needs to avoid commas or when an existing synchronization/context-naming tool requires a different separator. Without a clear need, keeping the default `,` ensures the Consul structure stays compatible with default conventions and easy to cross-reference with documentation.

The separator must be consistent across applications that read the same configuration set. If one application uses `,` and another uses `::`, they can query two different context paths even with the same application and profile.

## 5. Combining All Three Properties in a Complete Configuration

Modern Config Data import example:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
  config:
    import: 'optional:consul:consul.internal:8500'
  cloud:
    consul:
      host: consul.internal
      port: 8500
      config:
        enabled: true
        prefix: configuration
        default-context: shared
        profile-separator: '::'
```

The application will use the Consul Agent at `consul.internal:8500`, look up configuration under the `configuration` root, use `shared` as the shared context, and join profiles with `::`.

Expected contexts for `billing-api`/`prod`:

| Order | Context path | Scope |
| ---: | --- | --- |
| 1 | `configuration/billing-api::prod/` | Application and profile specific |
| 2 | `configuration/billing-api/` | Application specific, all profiles |
| 3 | `configuration/shared::prod/` | Shared for profile |
| 4 | `configuration/shared/` | Shared for all applications |

`optional:` allows the application to continue if the Consul source cannot be loaded, depending on the Config Data policy and fail-fast setting. If Consul configuration is mandatory for safe operation, remove `optional:` and verify the appropriate startup policy.

With Spring Boot 2.4+ Config Data API, the properties above can be placed in `application.yml`. If the application intentionally enables legacy bootstrap processing or uses `spring-cloud-starter-bootstrap`, place the corresponding bootstrap properties in `bootstrap.yml` per the guide for your Spring Cloud version.

## 6. How Data Is Layered and Overridden

Suppose the contexts contain the following data:

```text
configuration/shared/
  acme.http.connect-timeout = 2s
  acme.http.read-timeout = 10s
  logging.level.root = INFO

configuration/shared::prod/
  acme.http.read-timeout = 20s

configuration/billing-api/
  acme.http.connect-timeout = 3s
  acme.billing.retry.max-attempts = 3

configuration/billing-api::prod/
  acme.http.connect-timeout = 5s
```

When `billing-api` runs with the `prod` profile, the expected result is:

| Property | Selected value | Source |
| --- | --- | --- |
| `acme.http.connect-timeout` | `5s` | `billing-api::prod` |
| `acme.http.read-timeout` | `20s` | `shared::prod` |
| `logging.level.root` | `INFO` | `shared` |
| `acme.billing.retry.max-attempts` | `3` | `billing-api` |

The example shows that a profile-specific application context can override the general application configuration, while the profile-specific shared context still supplies values for keys absent from the application-specific context. More specific property sources are evaluated first; keys not found there continue to be searched in less specific sources.

Other sources in the Spring `Environment` such as environment variables, system properties, or command-line arguments can still override Config Data according to Spring Boot's precedence order. Therefore, when a runtime value differs from Consul KV, inspect both Consul property sources and non-Consul sources.

## 7. Multiple Active Profiles

An application can activate multiple profiles, for example:

```yaml
spring:
  profiles:
    active: prod,cloud
```

Spring Cloud Consul creates profile-specific contexts based on the list of active profiles. `profile-separator` is used to join the context name with each profile. For example, with separator `::`, the profile-specific contexts may include:

```text
configuration/billing-api::prod/
configuration/billing-api::cloud/
configuration/shared::prod/
configuration/shared::cloud/
```

Profile-less contexts are still searched to provide base configuration. When multiple profiles declare the same key, active profile ordering and `PropertySource` ordering affect the final value. Inspect the source ordering in the running application rather than inferring it from path names.

When multiple profiles are used, avoid placing the same key in multiple profile-specific contexts unless an override is genuinely needed. Document profile conventions and precedence rules in deployment documentation so teams do not accidentally produce different values across environments.

## 8. Distinguishing prefix from Explicit Contexts in spring.config.import

Normally, Spring Cloud Consul automatically computes contexts from `prefix`, application name, `default-context`, and active profiles. If you want to specify explicit contexts, Config Data import allows writing context paths directly, for example:

```properties
spring.config.import=optional:consul:consul.internal:8500/team-a/billing;/team-a/shared
```

In this case, the application requests the contexts listed in the location instead of relying solely on the four computed contexts. When using explicit paths, verify the exact path against Consul's mount and KV conventions; do not assume automatic contexts from `default-context` or profile separator are still appended to the specified paths.

Do not mix the two organization styles unintentionally. Use computed contexts when you want standardized naming by application/profile; use explicit contexts when you need a fixed set of paths that can be directly reviewed in deployment configuration.

## 9. Key-Value Format vs. YAML/Properties Format

The three path properties still determine which contexts to read, while how data is stored inside each context depends on `spring.cloud.consul.config.format`.

### Key-value format

With the default format, each property can be stored as a separate key under the context:

```text
configuration/billing-api::prod/acme.billing.connect-timeout = 5s
configuration/billing-api::prod/acme.billing.retry.max-attempts = 5
```

### YAML format

If using YAML, the YAML configuration is stored as a single blob in the context's default `data` key:

```text
configuration/billing-api::prod/data
```

Value of the `data` key:

```yaml
acme:
  billing:
    connect-timeout: 5s
    retry:
      max-attempts: 5
```

You can change the key holding the blob via `spring.cloud.consul.config.data-key`. When using YAML or PROPERTIES format, keep track of `data-key` and ensure the blob content is valid. Do not place individual YAML subkeys into the same context in key-value style if the application expects a single blob under the data key.

## 10. Changing Paths Can Cause Applications to Miss Configuration

When changing `prefix`, `default-context`, or `profile-separator`, the application will look up different paths. Consul does not automatically migrate old data to new paths.

Example changing:

```yaml
prefix: config
default-context: application
profile-separator: ','
```

to:

```yaml
prefix: configuration
default-context: shared
profile-separator: '::'
```

The application will search `configuration/billing-api::prod/` instead of `config/billing-api,prod/`. If only the application is updated without copying or migrating the corresponding keys, the Config Client may fail to find expected values.

Safe naming migration process:

1. Record the old contexts and keys currently in use.
2. Create the new contexts following the new root, default context, and separator.
3. Copy data to the new paths and verify the corresponding ACL/policies.
4. Deploy a canary client with the new configuration; inspect `Environment` and bound values.
5. Migrate the remaining applications in batches, monitoring for missing-configuration errors.
6. Only delete old paths after confirming no clients still use them.

During the transition period, both old and new paths can be maintained, but avoid having the two places hold different values without clear ownership rules.

## 11. Verifying Actual Paths in Consul

With the example `prefix=configuration`, `default-context=shared`, `profile-separator=::`, `spring.application.name=billing-api`, and profile `prod`, inspect keys under:

```text
configuration/billing-api::prod/
configuration/billing-api/
configuration/shared::prod/
configuration/shared/
```

You can use the Consul UI or an HTTP API/CLI matching your Consul version to read prefix keys. Example with the Consul CLI in a local environment:

```bash
consul kv get -recurse configuration/billing-api::prod/
consul kv get -recurse configuration/billing-api/
consul kv get -recurse configuration/shared::prod/
consul kv get -recurse configuration/shared/
```

If using ACL, commands require a token with read permissions on the corresponding prefixes. Do not put real tokens into shell history or CI logs. You can use `CONSUL_HTTP_TOKEN` from a secret manager or a protected runtime environment.

On the Spring Boot side, check Config Data logs and `Environment`. If Actuator `env` is enabled, only expose it on an authenticated administrative network with masking enabled; this endpoint can reveal configuration structure or values.

## 12. Common Errors

| Symptom | Causes to check |
| --- | --- |
| No keys found | Wrong `prefix`, wrong Consul host/port, wrong mount, or token lacks permissions |
| Only shared configuration is received | `spring.application.name`/`spring.cloud.consul.config.name` does not match the dedicated context |
| Profile configuration is not received | `spring.profiles.active` is not as expected or `profile-separator` differs from written paths |
| Application uses shared value instead of app-specific value | Wrong application path, missing key in specific context, or property source not loaded |
| Two environments mistakenly read the same configuration | `default-context`/profile naming is not clearly separated or profile is not activated |
| Configuration disappears after changing separator | Data still resides at old paths using commas |
| YAML blob is not parsed | `format` is not YAML, missing `data-key`, or invalid blob content |
| Client reports ACL error | Token lacks `read` permission on the exact prefix/context |

Debug in order: Consul connectivity, root prefix, application name, default context, active profiles, profile separator, key paths, and finally property source precedence. Verify actual paths before changing multiple properties at once.

## 13. Security and Naming Convention Governance

`prefix`, `default-context`, and `profile-separator` are data-routing conventions, not security boundaries. Consul ACLs are what govern which token can read or write which key paths.

- Issue tokens scoped to the exact prefixes and contexts an application needs to read.
- Separate pipeline write permissions from runtime client read permissions.
- Do not issue cluster-wide management tokens to applications that only need to read configuration.
- Use TLS to the Consul Agent and protect tokens with a secret manager.
- Review path changes alongside ACL changes; moving paths while forgetting ACL updates will cause clients to lose read access.
- Do not store plaintext secrets if policy requires Vault or a dedicated secret manager.
- Standardize naming conventions across teams to avoid creating unnecessary roots or separators.

An easy-to-maintain convention is one `prefix` per domain, `default-context` for shared configuration, application names consistent with service names, and keeping the default separator unless there is a naming conflict. Customize only when there is a specific reason and a migration plan.

## 14. Pre-Deployment Checklist

- [ ] Confirm `spring.application.name` or `spring.cloud.consul.config.name`.
- [ ] Choose `prefix` and verify the corresponding root exists in Consul KV.
- [ ] Choose `default-context` for shared configuration.
- [ ] Choose `profile-separator` and align it with written paths.
- [ ] List the four contexts by application/profile and verify precedence order.
- [ ] Test with the default profile and production profile.
- [ ] If multiple active profiles exist, check the actual PropertySource order.
- [ ] Decide between key-value, YAML, or PROPERTIES format and configure `data-key` if needed.
- [ ] If using explicit contexts, verify the paths replacing computed contexts.
- [ ] Provision a read-only Consul ACL token for only the required paths.
- [ ] When changing naming conventions, copy data and update ACLs before switching clients.
- [ ] Verify Config Data import, fail-fast/optional, and readiness when Consul is unavailable.

## 15. References

- [Spring Cloud Consul — Distributed Configuration](https://docs.spring.io/spring-cloud-consul/docs/current/reference/html/index.html#spring-cloud-consul-config): context rules, Config Data import, customizing prefix/default context/profile separator, and YAML/Properties formats.
- [Spring Cloud Consul — Configuration Properties](https://docs.spring.io/spring-cloud-consul/reference/appendix.html): configuration property names and default values for the current release.
- [Consul KV HTTP API](https://developer.hashicorp.com/consul/api-docs/kv): how to read, write, and list key/values by prefix.

`prefix` determines the root of the configuration tree; `default-context` defines the shared source; `profile-separator` defines how profiles are joined to contexts. When these three values are aligned across the application, Consul KV, and ACL policies, teams can layer configuration into shared, application, and environment scopes while maintaining full control over the source and precedence of every property.
