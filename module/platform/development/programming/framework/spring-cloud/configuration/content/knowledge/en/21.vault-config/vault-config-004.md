# Choosing Explicit Paths and Property Prefixes to Avoid Key Collisions

Spring Cloud Vault places data from Vault into the Spring `Environment` as `PropertySource` instances. When an application reads configuration from multiple Vault contexts, those contexts may contain identical key names such as `username`, `password`, `url`, or `token`. If they are added to the `Environment` without distinguishing their names, values can shadow one another according to precedence order, making it hard for the application to determine the true source of each property.

Two tools help control this: **contextual locations** to choose the exact path to read, and the **`prefix` query parameter** to rename properties when bringing them into the `Environment`. Combining both allows an application to read multiple Vault contexts while keeping clear key-name boundaries.

## 1. From Vault Context to Spring PropertySource

The Vault Key-Value (KV) backend stores data by context path. Each context can contain multiple key-value pairs. For example:

```text
secret/apps/billing/database
  username = billing_db_user
  password = <secret>
  url      = jdbc:postgresql://db.internal:5432/billing

secret/apps/billing/payment
  username = payment_gateway_user
  password = <secret>
  url      = https://payments.internal.example
```

Both contexts share the same key names `username`, `password`, and `url`, yet represent two different purposes. If both are added to the Spring Environment with their original property names, two sources will declare `username`, `password`, and `url`. Resolution depends on property source precedence; one source may mask values from the other.

Spring Cloud Vault creates one `PropertySource` for each mounted location/context. Therefore, the path selecting the context and the property names exposed to the Environment are two separate concerns:

- **Context path** determines where Vault reads the data from.
- **Property prefix** determines what names keys from that context appear under in the Spring Environment.

## 2. Default Location and Contextual Location

Spring Cloud Vault supports two forms of Config Data locations:

| Form | Meaning |
| --- | --- |
| `vault://` | Default location; mounts enabled secret backends and applies default context resolution |
| `vault:///<context-path>` | Contextual location; mounts an explicitly specified context path |

With the default location, the KV backend usually derives contexts from the application name and profile. For example, with backend mount `secret` and application name `billing-api`, common contexts are:

```text
secret/billing-api
secret/billing-api/prod
```

The backend name, application name, default context, and profiles can be configured. The default location is convenient when applications follow a shared path convention. However, when reading specialized contexts or multiple data areas with identical key names, contextual locations let you declare the exact sources to fetch.

Example using two explicit contexts:

```yaml
spring:
  config:
    import:
      - "vault:///apps/billing/database"
      - "vault:///apps/billing/payment"
```

The locations are mounted separately as property sources. The paths in the example are context paths configured for the Vault KV backend; the backend mount path and KV version must be configured appropriately in the application. Do not confuse a contextual location with Vault's full REST URL.

When using contextual locations, the application directly controls which contexts are imported. If you also want to load default contexts, you can combine explicit locations with `vault://`; in that case, you must actively review the import order and property source precedence.

## 3. Using Prefixes to Avoid Property Name Collisions

Spring Cloud Vault allows appending a `prefix` query parameter to each location. The prefix is prepended verbatim to every property name returned by Vault. If you want a dot separator between the prefix and the original key, include the trailing dot at the end of the prefix.

Example:

```yaml
spring:
  config:
    import:
      - "vault:///apps/billing/database?prefix=billing.db."
      - "vault:///apps/billing/payment?prefix=billing.payment."
```

With the Vault data above, the property names added to the Spring Environment will be:

| Vault Context | Original Key | Prefixed Key |
| --- | --- | --- |
| `apps/billing/database` | `username` | `billing.db.username` |
| `apps/billing/database` | `password` | `billing.db.password` |
| `apps/billing/database` | `url` | `billing.db.url` |
| `apps/billing/payment` | `username` | `billing.payment.username` |
| `apps/billing/payment` | `password` | `billing.payment.password` |
| `apps/billing/payment` | `url` | `billing.payment.url` |

This lets both contexts keep simple key names in Vault while avoiding name collisions in the Spring Environment.

### Why Does the Trailing Dot Matter?

The prefix is concatenated directly onto the key without automatically inserting a separator. For example:

| Location prefix | Key in Vault | Resulting property name |
| --- | --- | --- |
| `billing.db.` | `username` | `billing.db.username` |
| `billing.db` | `username` | `billing.dbusername` |
| `billing_` | `username` | `billing_username` |

Therefore, if your property convention uses dots, explicitly include the trailing dot in the prefix. A prefix does not automatically turn keys into nested objects; it simply changes property names via string concatenation.

## 4. Referencing Prefixed Properties

After importing, the application can use the full names to bind configuration:

```yaml
spring:
  datasource:
    username: ${billing.db.username}
    password: ${billing.db.password}
    url: ${billing.db.url}

payments:
  gateway:
    username: ${billing.payment.username}
    password: ${billing.payment.password}
    url: ${billing.payment.url}
```

Or bind directly into two `@ConfigurationProperties` groups:

```java
@ConfigurationProperties(prefix = "billing.db")
public record BillingDatabaseProperties(
        String username,
        String password,
        String url) {
}
```

```java
@ConfigurationProperties(prefix = "billing.payment")
public record PaymentGatewayProperties(
        String username,
        String password,
        URI url) {
}
```

Register the records using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Use validation for required values and avoid logging objects containing passwords or tokens.

## 5. Organizing Vault Paths by Application and Purpose

A manageable path structure typically reflects the environment, application, and purpose. For example:

```text
secret/
└── platform/
    └── billing/
        ├── database/
        ├── payment/
        └── messaging/
```

The application can import each context individually:

```yaml
spring:
  config:
    import:
      - "vault:///platform/billing/database?prefix=billing.db."
      - "vault:///platform/billing/payment?prefix=billing.payment."
      - "vault:///platform/billing/messaging?prefix=billing.messaging."
```

Each context holds keys related to one integration. This organization supports Vault policies granting permissions per path, separates credential lifecycles, and aids access auditing. Path names must align with the actual Vault mount and policies.

Do not lump all organizational secrets into a shared `application` context if applications do not need the same read permissions. Separating paths by application or function limits the blast radius if a token or service account is compromised.

## 6. Combining Profiles with Explicit Paths

The default location can automatically generate contexts by active profile, such as `secret/billing-api/prod`. With a contextual location, the path is specified explicitly; do not assume Spring Cloud Vault automatically appends the profile to that path.

You can place dedicated locations inside profile-specific documents:

```yaml
# application.yml
spring:
  config:
    import:
      - "vault:///platform/billing/common?prefix=billing.common."
```

```yaml
# application-prod.yml
spring:
  config:
    import:
      - "vault:///platform/billing/prod/database?prefix=billing.db."
      - "vault:///platform/billing/prod/payment?prefix=billing.payment."
```

When the `prod` profile is active, the application loads the shared context together with the production-specific locations. For the `dev` profile, different contexts can be declared in `application-dev.yml`. This makes each environment's secret sources explicit instead of relying on implicit path-concatenation rules.

When there are multiple profiles or multiple imports, check the actual Config Data order and property sources. A profile or location loaded later may have different precedence; avoid letting two contexts provide the same property name unless you have clearly defined which source is allowed to win.

## 7. Precedence Between Vault PropertySources

Each contextual location is mounted as a separate `PropertySource`. Multiple Vault locations can be combined with one another or with other configuration systems in `spring.config.import`. Location order and Config Data order affect which source wins if two sources still declare the same property name.

Example without prefixes:

```yaml
spring:
  config:
    import:
      - "vault:///platform/billing/database"
      - "vault:///platform/billing/legacy"
```

If both contexts contain `username`, the application will have to rely on property source precedence to resolve it. This easily causes shadowing and becomes difficult to maintain. Better practices are:

- Use distinct prefixes when two values coexist and have distinct meanings.
- Keep the same name only when intentionally overriding a value by precedence order.
- Use a single authoritative source per property if no override is needed.
- Inspect the actual `Environment` instead of inferring from YAML line order.

Prefixes solve name collisions in the Environment; they do not replace Vault authorization. A client still needs a token with policies allowing reads only on the contexts granted to that application.

## 8. KV v1, KV v2, and API Paths

Vault KV has two common versions:

| Version | Characteristics |
| --- | --- |
| KV v1 | Read/write API directly at the context path, no versioned data layer |
| KV v2 | Has versioning; API uses a `data/` segment and responses wrap data in a nested structure |

Spring Cloud Vault needs to know the backend version to call the right API. For KV v2, the library handles the `data/` API segment based on the backend version configuration. A contextual location represents the context to read; do not manually add `data/` just because you see that segment in Vault's HTTP URL, or you risk creating wrong paths or duplicating the segment.

Example KV backend configuration:

```yaml
spring:
  cloud:
    vault:
      kv:
        enabled: true
        backend: secret
        backend-version: 2
```

Configuration property names may differ between older and newer release trains. Use the configuration properties metadata of the exact Spring Cloud Vault version you deploy and ensure the `secret` mount is actually enabled as KV v2.

## 9. Handling Optional Locations and Non-Existent Contexts

A Vault Config Data location is mandatory by default. You can add `optional:` if you want the application to continue when Vault integration is disabled by configuration:

```yaml
spring:
  config:
    import:
      - "optional:vault:///platform/billing/extra?prefix=billing.extra."
```

Note: a context path that does not exist and returns HTTP 404 may be skipped by the Config Data mechanism even when the location lacks the `optional:` prefix. If you want fail-fast behavior when a required path is missing, review the Vault Client Fail Fast configuration for the version in use.

Do not use optional for an essential secret such as a database password if the application cannot operate safely without it. For mandatory paths, test cases where the path exists, the path name is wrong, the token lacks policy permissions, and Vault is unavailable.

## 10. Verifying Results in the Spring Environment

After configuring imports, verify that property names were prefixed properly. You can check in code:

```java
@Component
public class VaultPropertyCheck {

    private final Environment environment;

    public VaultPropertyCheck(Environment environment) {
        this.environment = environment;
    }

    public void verifyNames() {
        boolean databaseUserPresent = environment.containsProperty(
                "billing.db.username");
        boolean paymentUserPresent = environment.containsProperty(
                "billing.payment.username");

        if (!databaseUserPresent || !paymentUserPresent) {
            throw new IllegalStateException(
                    "Required Vault properties are missing");
        }
    }
}
```

Check key presence without printing secret values. If using Actuator `env` or `configprops`, enable them only in protected administrative environments and verify masking before querying.

During testing, create two contexts with the same key name but different test values. Confirm:

1. Both locations are mounted as property sources.
2. The prefix produces the exact property name, including the trailing dot.
3. Placeholders or `@ConfigurationProperties` read from the intended context.
4. No other property source overrides the values unexpectedly.
5. The token can only read the required paths per the Vault policy.

## 11. Common Mistakes

| Symptom | Causes to Check |
| --- | --- |
| Property does not appear | Wrong context path, wrong mount, token lacks permission, or KV backend not enabled |
| Two secrets with the same name overwrite each other | Missing prefix or identical prefixes |
| Property name runs together without separator | Prefix missing trailing separator, e.g., `billingdb.username` |
| KV v2 returns 404 | Wrong mount/backend version or confusing context path with API path containing `data/` |
| App reads the wrong secret | Import order or another property source is shadowing the key |
| Profile does not load the right path | Contextual location does not auto-append profile; declare profile-specific paths |
| Startup skips a required path | 404 context skipped or location marked optional; configure fail-fast and check logs |

When debugging, verify step by step: does the Vault mount exist, is the context path correct, does the token have read permission, did Spring Cloud Vault create the property source, was the prefix applied properly, and is the final value overridden by another source.

## 12. Security and Prefix/Path Governance

Explicit paths and prefixes prevent property confusion, but they are not a standalone security mechanism. Combine them with these principles:

- Use AppRole, Kubernetes auth, or an appropriate workload identity; avoid root tokens or shared long-lived tokens.
- Grant policies allowing reads only on the paths the application requires.
- Separate paths by application, environment, and purpose.
- Use TLS and verify certificates when connecting to Vault.
- Never log secret values, tokens, or the entire `Environment`.
- Monitor Vault audit devices and token/lease rotation and renewal.
- Review path, prefix, and policy changes together to avoid accidentally broadening read permissions.

Prefix names should reflect the business domain or data source, such as `billing.db.`, `billing.payment.`, or `billing.messaging.`. Avoid overly generic prefixes like `config.` when multiple systems import configuration, as collisions with other property sources can still occur.

## 13. Vault Location Design Checklist

- [ ] Identified the backend mount and KV v1/v2 version.
- [ ] Chosen default `vault://` or contextual locations for each context.
- [ ] Documented context paths by application, profile, and purpose.
- [ ] Used distinct `prefix` values when contexts share key names.
- [ ] Included a trailing dot on prefixes when `prefix.key` property format is desired.
- [ ] Checked import order and property source precedence.
- [ ] Avoided manually adding `data/` to contextual paths when the library handles KV v2 API mapping.
- [ ] Decided which locations are mandatory and which can be optional.
- [ ] Verified Vault policies only grant read permissions on required paths.
- [ ] Verified property names in the Environment without printing secret values.
- [ ] Tested invalid paths, insufficient token permissions, different profiles, and duplicate keys.

## 14. Official Documentation References

- [Spring Cloud Vault — Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html): default/contextual locations, import order, and the `prefix` query parameter.
- [Spring Cloud Vault — Secret Backends](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html): KV backend, application/profile contexts, and KV v1/v2 configuration.
- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html): how Vault properties are exposed to the Spring `Environment`.

Explicit paths tell the application which context to read secrets from; prefixes control how keys from that context are named in the Spring Environment. Using both mechanisms alongside clear import ordering and Vault policies prevents shadowing, keeps every property group stably named, and preserves per-application access boundaries.
