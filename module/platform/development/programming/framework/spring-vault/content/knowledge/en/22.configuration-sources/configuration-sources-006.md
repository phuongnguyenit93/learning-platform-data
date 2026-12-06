# Property Name Prefixes and Avoiding Key Collisions in Spring Vault

## 1. Problem: multiple configuration sources share the same key name

In the **Spring Vault** module, Java applications use `VaultTemplate` to access HashiCorp Vault with a workload identity and ACL policies. Beyond reading secrets directly, applications can bring Vault values into **Spring `Environment`** as `PropertySource` entries for use with `@Value`, `@ConfigurationProperties`, or other configurable beans.

Suppose the `orders-api` service needs two database connections:

- A **primary** database for write transactions.
- A **reporting** database for reporting queries.

Both secret groups contain the keys `db.username` and `db.password`. If both Vault paths are loaded into Spring `Environment` keeping their original key names, only one `db.username` value is returned when the application calls `environment.getProperty("db.username")`. The value from one source **shadows** the identically named value from the other source.

The topic of the **Configuration Sources** chapter is solving this problem by **adding a property-name prefix** to each source, while understanding how precedence affects configuration outcomes.

After this lesson, you will be able to:

1. Distinguish **Vault secret path**, **key name stored inside the secret**, **loaded Spring property name**, and **prefix**.
2. Use `?prefix=...` with **Spring Cloud Vault ConfigData** or `propertyNamePrefix` with **Spring Vault `@VaultPropertySource`**.
3. Know when a `PropertySource` overrides/shadows a key and when precedence must be managed deliberately.
4. Combine prefixes with `@Value` and `@ConfigurationProperties` for accurate configuration binding.
5. Verify KV v2 ACLs, handle initialization failures, avoid leaking secrets via logs/Actuator, and write integration tests.

## 2. PropertySource, duplicate keys, and shadowing

Spring `Environment` resolves a property through an **ordered list of `PropertySource` instances**. The source appearing earlier in lookup order supplies the value when multiple sources define the same property name.

Example:

| PropertySource | Vault path | Stored key | Loaded property name without prefix |
|---|---|---|---|
| `vault-orders-primary` | `kv-demo/orders/primary` | `db.username=primary_user` | `db.username` |
| `vault-orders-reporting` | `kv-demo/orders/reporting` | `db.username=report_user` | `db.username` |

When calling:

```java
String username = environment.getProperty("db.username");
```

the result **depends on which source has higher precedence**. There is no automatic renaming to return both values, nor any merging of two `db.username` scalars into an object with two properties. If load order changes due to configuration or profiles, the application can pick up the wrong credentials.

With separate prefixes:

| Source | Prefix | Original key name | Spring property name |
|---|---|---|---|
| Primary | `orders.primary.` | `db.username` | `orders.primary.db.username` |
| Reporting | `orders.reporting.` | `db.username` | `orders.reporting.db.username` |
| Primary | `orders.primary.` | `db.password` | `orders.primary.db.password` |
| Reporting | `orders.reporting.` | `db.password` | `orders.reporting.db.password` |

Both configuration groups get **distinct namespaces**, eliminating name contention. This is especially helpful when an application simultaneously needs multiple datasources, multiple AWS accounts, multiple Vault contexts, or multiple credential sets.

> **Remember:** a prefix only changes **the property name published into Spring `Environment`**. It does not alter the secret path in Vault, does not change key names stored in Vault, and does not grant additional ACL permissions.

## 3. Distinguishing three commonly confused "prefixes"

| Concept | Example | Actual effect |
|---|---|---|
| **Vault mount/backend path** | `kv-demo` | Selects the KV secrets engine mounted at `kv-demo/` |
| **Context path in Vault** | `orders/primary` | Selects the key inside the mount; combined as `kv-demo/orders/primary` |
| **Property-name prefix** | `orders.primary.` | When loading key `db.username`, Spring sees `orders.primary.db.username` |

Properties like `spring.cloud.vault.kv.backend`, `spring.cloud.vault.kv.default-context`, and `spring.cloud.vault.kv.application-name` belong to **selecting the secret path/context**. They are **not** settings that automatically prepend a prefix to every key name Vault returns.

For example, if Spring Cloud Vault selects a context from `spring.application.name=orders-api`, a `db.username` key read from that context is still published as `db.username`, rather than automatically becoming `orders-api.db.username`.

For KV v2, distinguish two path forms:

- **Logical path in Spring Cloud Vault or `@VaultPropertySource`:** `kv-demo/orders/primary`.
- **REST API / ACL path for KV v2:** `kv-demo/data/orders/primary`.

The `data/` segment belongs to the KV v2 HTTP API. **Do not manually insert `data/` into `@VaultPropertySource` or a contextual ConfigData import** just because the backend is KV v2; the library detects the version and handles the API path accordingly.

## 4. Preparing two KV v2 contexts for practice

This example uses an **isolated dev/test** Vault, KV v2 mount `kv-demo/`, and dummy data. Only run the enable command if the mount does not exist; never overwrite an active mount.

```bash
# Once on a test Vault that does not yet have the kv-demo mount.
vault secrets enable -path=kv-demo -version=2 kv

# Each context contains identically named keys.
# Passwords here are lab placeholders, not real secrets.
vault kv put -mount=kv-demo orders/primary \
  db.username=primary_user \
  db.password=LAB_PRIMARY_ONLY

vault kv put -mount=kv-demo orders/reporting \
  db.username=report_user \
  db.password=LAB_REPORT_ONLY

# Inspect each key individually in Vault.
vault kv get -mount=kv-demo orders/primary
vault kv get -mount=kv-demo orders/reporting
```

The names `db.username` and `db.password` are **literal keys** written into KV; the dots are part of the key name. In production, avoid passing real passwords directly on the command line, as they can appear in shell history or process listings. Use your organization's provisioning channels and secret-entry tools.

The workload account does not need permission to create KV mounts or write secrets to use these two contexts. Sample read policy:

```hcl
path "kv-demo/data/orders/primary" {
  capabilities = ["read"]
}

path "kv-demo/data/orders/reporting" {
  capabilities = ["read"]
}
```

The workload logs in via Kubernetes Auth, AppRole, or certificate auth and receives a Vault token bound to this policy. Keys in Vault can be read from `VaultTemplate` only when the token is valid, TLS is verified, and `read` permission matches the exact path. If Spring Vault needs to query mount metadata to detect KV v2, ensure mount detection also works under your Vault/policy setup.

## 5. Setting prefixes via Spring Cloud Vault ConfigData

With compatible **Spring Boot 2.4+ and Spring Cloud Vault 3.0+** versions, the **ConfigData API** allows loading Vault contexts with `spring.config.import`. Spring Cloud Vault supports the `prefix` query parameter per **contextual location**.

Example `application.yml`:

```yaml
spring:
  application:
    name: orders-api
  config:
    import:
      - "vault://kv-demo/orders/primary?prefix=orders.primary."
      - "vault://kv-demo/orders/reporting?prefix=orders.reporting."
```

This example assumes the Spring Cloud Vault Config dependency is present and Vault endpoint, TLS, auth method, and token policies are configured via other bootstrap/runtime parameters. Never put `VAULT_TOKEN`, SecretIDs, or real passwords into `application.yml`.

When the application starts, Spring Cloud Vault loads **each contextual location as a `PropertySource`** and prepends the corresponding prefix to the returned key names:

```text
Vault key: kv-demo/orders/primary
  db.username = primary_user
  db.password = [redacted]
       |
       | prefix=orders.primary.
       v
Spring Environment:
  orders.primary.db.username
  orders.primary.db.password

Vault key: kv-demo/orders/reporting
  db.username = report_user
  db.password = [redacted]
       |
       | prefix=orders.reporting.
       v
Spring Environment:
  orders.reporting.db.username
  orders.reporting.db.password
```

### 5.1. Why does the trailing dot on a prefix matter?

**The prefix is concatenated verbatim to the property name.** Spring Cloud Vault **does not automatically add a dot**.

| Prefix in import | Source key | Resulting name |
|---|---|---|
| `orders.primary.` | `db.username` | `orders.primary.db.username` |
| `orders.primary` | `db.username` | `orders.primarydb.username` |
| `orders.primary-` | `db.username` | `orders.primary-db.username` |
| Empty | `db.username` | `db.username` |

Therefore, when using dot-delimited namespaces, write `?prefix=orders.primary.` with a **trailing dot**. If two contexts use the same prefix, keys still collide; merely "having a prefix" is not enough—**prefixes must be distinct** for sources that coexist.

### 5.2. Explicit imports vs. default `vault://`

- `vault://` is the default location: Spring Cloud Vault loads contexts from enabled secret backends using application name/profile resolution.
- `vault://kv-demo/orders/primary?prefix=orders.primary.` is a **contextual location specifying an explicit path**, prefixing property names from that path.
- Also including `vault://` in the import list can introduce **additional unprefixed property sources**, so check for duplicate keys.

If a system needs namespace isolation between two sources, prefer listing **contextual locations** explicitly and avoid accidentally re-loading the same keys through defaults. For older Spring Cloud Vault versions using a bootstrap context, do not apply `spring.config.import` syntax verbatim; consult that version's property source mechanism.

## 6. Setting prefixes with Spring Vault Core `@VaultPropertySource`

If a project integrates **Spring Vault Core** directly without Spring Cloud Vault ConfigData, the `@VaultPropertySource` annotation brings secrets into `Environment`. The `propertyNamePrefix` attribute prepends a prefix to **every key** from that property source.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
        value = "kv-demo/orders/primary",
        propertyNamePrefix = "orders.primary.")
@VaultPropertySource(
        value = "kv-demo/orders/reporting",
        propertyNamePrefix = "orders.reporting.")
public class VaultPropertySourcesConfiguration {
    // VaultTemplate / VaultOperations is already configured in the application.
}
```

`@VaultPropertySource` is repeatable on a configuration class. In this example:

- `orders.primary.db.username` comes from `kv-demo/orders/primary`.
- `orders.reporting.db.username` comes from `kv-demo/orders/reporting`.
- `propertyNamePrefix` does not alter secrets in Vault.
- `@VaultPropertySource` with KV v2 uses the **logical path without `data/`**.

Reading them in business code:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class DatabaseUsernames {

    private final Environment environment;

    public DatabaseUsernames(Environment environment) {
        this.environment = environment;
    }

    public String primaryUsername() {
        return environment.getRequiredProperty(
                "orders.primary.db.username");
    }

    public String reportingUsername() {
        return environment.getRequiredProperty(
                "orders.reporting.db.username");
    }
}
```

This example retrieves **dummy usernames**. Never log `db.password` or dump all properties in `Environment`. For production data, a dedicated bean receives the password and builds the appropriate datasource without ever exposing the password in HTTP responses.

### 6.1. Property source initialization timing

`@VaultPropertySource` requires a pre-configured `VaultTemplate` so it can read secrets during bean/configuration initialization. Adding a property source too late can prevent beans already bound via `@ConfigurationProperties` or `@Value` from receiving expected configuration.

**Spring Cloud Vault ConfigData** is designed to participate in Spring Boot's early configuration loading phase; **Spring Vault Core `@VaultPropertySource`** must be wired into the right context initialization phase. Both bring data into `Environment`, yet their integration paths and load timing differ.

## 7. Setting prefixes via Java API and controlling order

When explicit control over `PropertySource` ordering is required, Spring Vault Core supports `VaultPropertySource` together with `PropertyTransformers.propertyNamePrefix(...)`. The following example assumes `ConfigurableEnvironment environment` and `VaultOperations vaultOperations` are already available during configuration setup:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.env.VaultPropertySource;
import org.springframework.vault.core.util.PropertyTransformers;

public final class VaultSourceInstaller {

    private VaultSourceInstaller() {
    }

    public static void install(
            ConfigurableEnvironment environment,
            VaultOperations vault) {

        VaultPropertySource primary = new VaultPropertySource(
                "vault-orders-primary",
                vault,
                "kv-demo/orders/primary",
                PropertyTransformers.propertyNamePrefix(
                        "orders.primary."));

        VaultPropertySource reporting = new VaultPropertySource(
                "vault-orders-reporting",
                vault,
                "kv-demo/orders/reporting",
                PropertyTransformers.propertyNamePrefix(
                        "orders.reporting."));

        MutablePropertySources sources = environment.getPropertySources();
        sources.addFirst(primary);
        sources.addAfter("vault-orders-primary", reporting);
    }
}
```

**Meaning:** `addFirst(primary)` puts primary at the head of the current lookup chain; `addAfter(..., reporting)` puts reporting immediately after primary. With distinct namespaces, ordering does not cause the two usernames to shadow each other. Managing precedence still matters if sources contain **intentionally overlapping** key names or overrides from other sources.

Do not call `install` arbitrarily after the application has already bound configuration; register before dependent beans are instantiated. If you only need distinct namespaces without custom precedence control, annotations or ConfigData shown earlier are usually easier to maintain.

### 7.1. Illustrating precedence with plain Spring

```java
import java.util.Map;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;

StandardEnvironment env = new StandardEnvironment();

env.getPropertySources().addFirst(
        new MapPropertySource("primary",
                Map.of("db.username", "primary_user")));

env.getPropertySources().addFirst(
        new MapPropertySource("reporting",
                Map.of("db.username", "report_user")));

// reporting precedes primary after two addFirst calls:
String effective = env.getProperty("db.username");
// effective = "report_user"
```

This is **Spring `Environment`** behavior, not a Vault-specific rule. Replacing `db.username` with `orders.primary.db.username` and `orders.reporting.db.username` removes lookup-order dependency between these two values.

## 8. Binding prefixed configuration into the application

### 8.1. Using placeholders

```yaml
# application.yml: illustrative reference; do not put real secret values here.
orders:
  connection-labels:
    primary-user: "${orders.primary.db.username}"
    reporting-user: "${orders.reporting.db.username}"
```

To read values directly from `Environment`:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class AccountNames {

    public AccountNames(
            @Value("${orders.primary.db.username}") String primary,
            @Value("${orders.reporting.db.username}") String reporting) {
        // Use both usernames in appropriate datasource configurations.
    }
}
```

Placeholder names must match the **prefixed property names**. If the application still references `${db.username}`, the value may be missing or come from an unrelated `PropertySource`.

### 8.2. Using `@ConfigurationProperties`

With Spring Boot, group fields sharing a namespace into typed configuration:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.primary.db")
public record PrimaryDbSettings(
        String username,
        String password) {
}
```

For the binder to create the bean, register it with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(PrimaryDbSettings.class)` per your Spring Boot setup. You can create a separate type for `orders.reporting.db` or two separate configurations with proper validation.

Never print `record.toString()` when an object holds a password, because a default Java record `toString()` can log field values. In production, scope passwords to the minimal beans that need them and keep error messages and observability tools from exposing credentials.

**Prefixes are not a security mechanism:** they only separate namespaces at the Spring layer. The Vault token still needs a `read` policy for each exact secret, and sensitive values must never leak through `/actuator/env`, binding errors, debug dumps, or CI artifacts.

## 9. Avoiding collisions across multiple secret backends

Not every secret engine loaded into Spring uses the same prefix mechanism as KV. With **Spring Cloud Vault Database**, users can configure target property names for dynamic credentials via `username-property` and `password-property`. When there are two database backends, pick **different target property names**.

Conceptual example:

```yaml
spring:
  cloud:
    vault:
      databases:
        primary:
          enabled: true
          backend: database
          role: primary-readonly
          username-property: orders.primary.db.username
          password-property: orders.primary.db.password
        reporting:
          enabled: true
          backend: reporting-db
          role: report-readonly
          username-property: orders.reporting.db.username
          password-property: orders.reporting.db.password
```

Exact configuration depends on your Spring Cloud Vault version and the mounts/roles provisioned in your environment. `orders.primary.db.username` and `orders.reporting.db.username` are **target property names in Spring**, while `database`/`reporting-db` are mounts and `primary-readonly`/`report-readonly` are database backend role names.

AWS backends or other credential-generating sources may have their own options for selecting target property names. Do not assume every backend understands `?prefix=` on default config; that syntax is documented for **ConfigData contextual locations**. Check the exact Spring Cloud Vault extension/version before applying.

## 10. Common errors and troubleshooting

| Symptom | Common cause | How to check |
|---|---|---|
| `db.username` shows only one of two Vault values | Two property sources share the same key; one shadows the other | Use separate namespaces or design precedence explicitly |
| Getting `orders.primarydb.username` | Prefix is missing its trailing dot | Change to `prefix=orders.primary.` or `propertyNamePrefix="orders.primary."` |
| Placeholder `${orders.reporting.db.username}` fails to resolve | Wrong path, wrong prefix, missing key in secret, or property source not loaded | Check logical path, actual key name, and load order |
| KV v2 returns 404 when using `kv-demo/data/orders/primary` as contextual path | Added `data/` to the integration's logical path | Use `kv-demo/orders/primary`; the library handles the KV v2 HTTP API |
| Vault returns 403 at application startup | Token lacks `read` on KV path or mount inspection lacks permissions | Check auth, ACLs, KV mount discovery, and exact namespace |
| Added prefix but bean still has old value | Bean bound before property source appeared or configuration is cached | Load property source during proper bootstrap phase; check lifecycle |
| Different prefixes yet duplicate names still appear | Also using unprefixed default `vault://`, or multiple sources publish same namespace | Inventory all property sources and import locations |
| Test environment differs from production | Active profiles, env vars, command-line args, or import order differ | Test with the exact profiles/imports/precedence of the target environment |
| Username is right but password leaked | Logging full `Environment`/config beans or exposing unrestricted observability endpoints | Hide/restrict logs and Actuator; enforce access control |
| Secret changed in Vault but app still reads old value | ConfigData typically loads at startup; missing refresh/rotation mechanism | Check supported update mechanisms, recreation, or appropriate refresh |

Note: **precedence order alone does not guarantee security**. Environment variables or command-line arguments can override a Vault property name depending on Spring Boot rules and actual configuration. When a property must originate exclusively from a trusted source, verify provenance and override policies rather than assuming "Vault always wins."

## 11. Valid testing without printing secrets

Testing should separate two goals: **Spring Environment behavior with key names** and **real data loading from Vault**.

### 11.1. Unit tests for shadowing

JUnit 5 example testing two sources with overlapping keys:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;

class PropertySourceCollisionTest {

    @Test
    void firstPropertySourceShadowsSameNamedKey() {
        StandardEnvironment env = new StandardEnvironment();
        env.getPropertySources().addFirst(
                new MapPropertySource("primary",
                        Map.of("db.username", "primary_user")));
        env.getPropertySources().addFirst(
                new MapPropertySource("reporting",
                        Map.of("db.username", "report_user")));

        assertEquals("report_user", env.getProperty("db.username"));
    }

    @Test
    void uniquePrefixesKeepBothValues() {
        StandardEnvironment env = new StandardEnvironment();
        env.getPropertySources().addFirst(
                new MapPropertySource("primary",
                        Map.of("orders.primary.db.username", "primary_user")));
        env.getPropertySources().addFirst(
                new MapPropertySource("reporting",
                        Map.of("orders.reporting.db.username", "report_user")));

        assertEquals("primary_user",
                env.getProperty("orders.primary.db.username"));
        assertEquals("report_user",
                env.getProperty("orders.reporting.db.username"));
    }
}
```

Both tests only prove Spring's **key-name precedence semantics**; they do not prove ConfigData fetched secrets from Vault.

### 11.2. Integration test with a test Vault

Use a dedicated dev/test Vault, KV v2 mount `kv-demo`, and the keys and policy from Section 4. With a Spring Boot test context using the imports from Section 5, a test can check:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

@SpringBootTest
class VaultPrefixIntegrationTest {

    @Autowired
    Environment environment;

    @Test
    void loadsTwoDistinctVaultContexts() {
        assertEquals("primary_user",
                environment.getProperty("orders.primary.db.username"));
        assertEquals("report_user",
                environment.getProperty("orders.reporting.db.username"));
    }
}
```

This test requires the Spring context to have proper Vault endpoint/TLS/workload auth configured and both lab keys present. Avoid testing real password values by printing them in assertions; if presence must be checked, only assert that the property is bound and non-blank in a secure test channel.

Useful acceptance matrix:

| Case | Action | Expected result |
|---|---|---|
| P1 | Two contexts both define `db.username`, no prefix | One value shadows the other according to precedence |
| P2 | Two distinct prefixes both ending in a dot | Both properties exist independently |
| P3 | Omit trailing dot on prefix | Property names concatenate unexpectedly; test catches it |
| P4 | Two contexts share the same prefix and key | Shadowing still occurs |
| P5 | Valid KV v2 path loaded | Both contexts read cleanly via logical names without `data/` |
| P6 | Token lacks `read` for reporting | That source fails to load; permission errors are not ignored |
| P7 | Add default `vault://` alongside contextual imports | Check whether unprefixed keys appear or collide |
| P8 | Bind `@ConfigurationProperties` for both prefixes | Values for each datasource match with no credential mix-up |
| P9 | Change active profile/precedence | No username/password mix-up between the two sources |
| P10 | Enable logs/Actuator in test | No passwords, tokens, SecretIDs, or Vault responses leaked |

For multi-environment applications, run separate tests for `dev`/`test`/`prod` profiles or at minimum verify each deployment's `PropertySource` list by **source name**. You never need to print secret values to check source ordering.

## 12. Long-term namespace design rules

A maintainable convention should have these properties:

- **Consistent:** use a structure like `<application>.<purpose>.<property-type>.`, such as `orders.primary.db.` and `orders.reporting.db.`.
- **Stable:** do not change prefixes on arbitrary deployments, because binding code and user configuration depend on these names.
- **Clearly authorized:** each context has its own KV v2 path and read policy. Property-name prefixes in Spring do not replace ACLs.
- **Disjoint across coexisting sources:** if two datasources must coexist, never publish both to `spring.datasource.username`.
- **Tested:** verify loaded results under realistic profiles, especially when migrating from default `vault://` to explicit imports.
- **Controlled overrides:** use explicit precedence for settings meant to be overridden instead of relying on accidental key collisions.
- **Protected values:** credentials may live in `Environment` and property bindings; restrict operational endpoints and config-printing logs.

A special case is **intentional override**: for instance, shared defaults define `feature.timeout` while an environment-specific context also defines `feature.timeout`. In that case, sharing the same key name works **if precedence is explicitly designed and tested**. Prefixes solve the need to **retain multiple values simultaneously**, and are not mandatory for every intentional override.

## 13. Reference docs and self-check questions

Official technical documentation:

- [Spring Cloud Vault – ConfigData API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault – Secret Backends (KV, Database)](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [Spring Vault – Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault – `@VaultPropertySource` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html)
- [Spring Vault – `PropertyTransformers` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/util/PropertyTransformers.html)

**Question 1:** Two Vault keys are both named `db.username`. If loaded simultaneously without prefixes, does Spring return both via `getProperty("db.username")`?

**Answer:** No. Spring returns the value from the highest-precedence `PropertySource` containing that name; the other source is shadowed for that key lookup.

**Question 2:** When importing `vault://kv-demo/orders/primary?prefix=orders.primary`, under what name is key `db.password` published?

**Answer:** `orders.primarydb.password`, because the prefix is concatenated **verbatim**. To get `orders.primary.db.password`, use `prefix=orders.primary.`.

**Question 3:** Does setting `spring.cloud.vault.kv.backend=kv-demo` automatically turn every key into `kv-demo.db.username`?

**Answer:** No. `backend` selects the KV mount/path and does not automatically namespace property names.

**Question 4:** Why is `@VaultPropertySource("kv-demo/data/orders/primary")` prone to errors with KV v2?

**Answer:** The annotation expects the logical path `kv-demo/orders/primary`; the REST `data/` segment is handled by Spring Vault when accessing a KV v2 engine.

**Question 5:** Should you print `Environment` to verify that both passwords were bound?

**Answer:** No. Inspect only source/key names, presence, or non-sensitive test properties in an isolated environment.

**Core takeaway:** in Spring Vault, **a prefix is a naming tool applied when data enters Spring `Environment`**. Use `?prefix=...` for Spring Cloud Vault ConfigData or `propertyNamePrefix` for Spring Vault Core, include a trailing dot for dot-delimited hierarchies, verify `PropertySource` ordering, and continue enforcing ACLs and TLS as usual.
