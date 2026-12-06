# Precedence Between Vault and Other Configuration Sources

## 1. Why can the same key have multiple values?

In **SPRING_VAULT**, a Java application can read configuration from `application.yml`, config files outside the JAR, environment variables, JVM arguments, command-line arguments, and HashiCorp Vault. For instance, `spring.datasource.username` is declared in `application.yml` for local runs, while production loads its value from Vault. If the container also defines the environment variable `SPRING_DATASOURCE_USERNAME`, which value does the application actually receive?

The answer is determined by the **precedence order of `PropertySource` entries in Spring `Environment`**, as well as **how Vault is brought into `Environment`**: Spring Cloud Vault via Config Data, the legacy bootstrap mechanism, `@VaultPropertySource`, or programmatic Java registration. There is no immutable rule saying "Vault data always overrides every other source."

After this lesson, you will be able to:

- Explain duplicate-key lookup across `Environment`, `PropertySource`, `@Value`, and `@ConfigurationProperties`.
- Read Spring Boot's default configuration source order and Vault's position when using `spring.config.import: vault://`.
- Determine the impact of `application-{profile}.yml`, multiple Config Data imports, Vault contexts, and `prefix`.
- Compare Spring Cloud Vault with Spring Vault core's `VaultPropertySource`, and detect unintended configuration overrides.
- Safely diagnose, integration-test, and govern secret lifecycles when accessing KV, database, Transit, or PKI.

> These examples apply to Spring Boot with the **Config Data API** (Boot 2.4+), a compatible Spring Cloud Vault version, and a configured KV secrets engine. Ordering may differ if an application modifies `MutablePropertySources` manually, enables legacy bootstrap, or adds other configuration libraries. Always verify against your exact versions.

## 2. The core rule: ordered `PropertySource` lookup

Spring `Environment` collects configuration sources into an ordered list. When `environment.getProperty("demo.mode")` is requested, Spring searches sources containing that key in precedence order and uses the **first valid value**. For the same key, a higher-priority source shadows lower-priority ones; two sources with disjoint keys both contribute configuration.

```mermaid
flowchart TD
    A[Environment.getProperty demo.mode] --> B{Higher-priority source has key?}
    B -- Yes --> C[Return value from that source]
    B -- No --> D{Next source has key?}
    D -- Yes --> E[Return value from next source]
    D -- No --> F[Continue searching or return null/default]
    C --> G[Bind @Value / @ConfigurationProperties]
    E --> G
```

Suppose an application has:

| Source | Key | Sample value |
| --- | --- | --- |
| `application.yml` | `demo.mode` | `local` |
| Vault KV | `demo.mode` | `vault` |
| Environment variable | `DEMO_MODE` | `environment` |
| Command-line argument | `--demo.mode=cli` | `cli` |

In a typical Spring Boot configuration using **Vault Config Data import**, the final value of `demo.mode` is `cli`; without the command-line argument it is `environment`; without the environment variable as well it is usually `vault`, provided the Vault import takes precedence over the `application.yml` document that declares it. Always check the import location and sources to conclude the exact outcome.

**Distinguish three concepts:** `PropertySource` decides **which source wins**; `PropertyResolver` returns **the value by key**; the `@ConfigurationProperties` binder decides **how it maps to a Java type**. If a value comes from Vault with the wrong type (e.g., `server.port=abc`), the result can be a binding failure; precedence rules do not fix invalid data types.

## 3. Default precedence order in Spring Boot

According to the Spring Boot documentation, the sources in the table below are ordered **from highest to lowest priority** in standard setups without manual intervention. The table focuses on common sources; Spring Boot also includes JNDI, Servlet init parameters, devtools, and test sources.

| Tier | Source | Example | Notes |
| --- | --- | --- | --- |
| Highest among listed sources | Test overrides: `@TestPropertySource`, `@DynamicPropertySource`, `@SpringBootTest(properties=...)` | `demo.mode=test` | Used in tests; can shadow Vault and production config. |
| 1 | Command-line arguments | `--demo.mode=cli` | Usually overrides files and environment variables. Can be disabled via `setAddCommandLineProperties(false)`. |
| 2 | `SPRING_APPLICATION_JSON` or `spring.application.json` | JSON containing `demo.mode` | Exposed by Spring Boot as a PropertySource; take care not to leak secrets into logs. |
| 3 | Java system properties | `-Ddemo.mode=system` | Typically takes precedence over OS environment variables. |
| 4 | OS environment variables | `DEMO_MODE=environment` | Typically takes precedence over Config Data, including values loaded from Vault via Config Data. |
| 5 | **Config Data** | `application.yml`, `application-prod.yml`, `vault://`, `configtree:` | Ordering **within** Config Data further depends on imports, profiles, and locations. |
| 6 | `@PropertySource` on Spring configuration | `.properties` file loaded via annotation | Added to `Environment` during context refresh, which can be too late for some bootstrap keys. |
| Lowest | `SpringApplication.setDefaultProperties(...)` | Programmatic default values | Used when no higher-priority source provides the key. |

Tiers 1–6 only serve to **compare order within this table**, not Spring Boot's complete official numbering. Within Config Data, the typical order of configuration files (under default rules) from lowest to highest is: `application.yml` inside the JAR, `application-{profile}.yml` inside the JAR, `application.yml` outside the JAR, then `application-{profile}.yml` outside the JAR. **When `spring.config.import` is present, you must account for where the document is imported**; you cannot judge from filenames alone.

Spring Boot supports *relaxed binding*: environment variable `DEMO_MODE` can map to property `demo.mode`. For keys with hyphens or collection structures, use canonical kebab-case names in annotations and test how the binder actually maps them rather than guessing every underscore transformation.

## 4. Bringing Vault into Config Data with `spring.config.import`

Spring Cloud Vault (3.0+ and newer branches) supports the **Spring Boot Config Data API**. In `application.yml`:

```yaml
spring:
  application:
    name: payments-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: ${VAULT_ADDR}
      authentication: KUBERNETES

demo:
  mode: local
```

`vault://` instructs Spring Cloud Vault to load enabled Vault contexts as `PropertySource` entries. Under the default KV configuration described in the Spring Cloud Vault documentation, an application named `payments-api` can read contexts by application name and profile (such as `secret/payments-api` and `secret/payments-api/prod`, depending on mount/context settings). For KV v2, the library handles the appropriate HTTP API `data` segment; users do not need to write `/v1/.../data/...` HTTP URLs in the import declaration.

Spring Boot rules state that **an imported document can override the document that imported it**. If `demo.mode` is loaded from Vault via `vault://` and no stronger source exists, the Vault value shadows `demo.mode: local` in the `application.yml` that declared the import.

```mermaid
sequenceDiagram
    participant Boot as Spring Boot Config Data
    participant File as application.yml
    participant Cloud as Spring Cloud Vault
    participant Vault as Vault KV
    participant Env as Environment
    Boot->>File: Read startup configuration
    File-->>Boot: spring.config.import = vault://
    Boot->>Cloud: Request loading Vault Config Data
    Cloud->>Vault: Authenticate by workload and read KV contexts
    Vault-->>Cloud: KV properties
    Cloud-->>Env: Register Vault PropertySources
    File-->>Env: Register properties from application.yml
    Note over Env: Resolve duplicate keys by actual precedence order
```

**Why does `${VAULT_ADDR}` work in this configuration?** Environment variables or system properties are already available during Config Data loading. Conversely, never configure Vault login URIs or credentials **only** inside the same KV path that Spring must authenticate to read; that creates a circular bootstrap dependency.

### 4.1. Ordering of multiple imports

Spring Boot allows:

```yaml
spring:
  config:
    import:
      - "vault://"
      - "optional:file:./overrides.properties"
```

Within the same import list, **later items take precedence over earlier items**. Thus `overrides.properties` can override identically named keys provided by `vault://`. Reversing the two imports reverses the override order. Reordering the `demo.mode` line relative to `spring.config.import` **within the same YAML document** does not change this rule.

When using multiple Vault contexts, you can declare **contextual locations** per the Spring Cloud Vault documentation, for example:

```properties
spring.config.import=vault://my/path?prefix=shared.,vault://my/other/path?prefix=team.
```

In this case, a secret key named `password` appears as `shared.password` and `team.password` instead of competing for `password`. `prefix` is prepended **verbatim** to property names; include the trailing `.` if you want namespace separation. Explicit prefixes and distinct key names are usually far more reliable than accidental override ordering.

### 4.2. How do profiles affect precedence?

Spring Boot loads `application-prod.yml` when the `prod` profile is active. With multiple active profiles such as `prod,region-a`, those profile documents can override one another under the **last wins within a location group** rule. Spring Cloud Vault can also load profile-specific Vault contexts. Therefore, the final value of `payments.timeout` simultaneously depends on:

- Active profiles and file locations (classpath vs. external to JAR).
- Whether `spring.config.import` is declared in the shared document or a profile document.
- Order of imports and grouping of locations (`spring.config.location`, `spring.config.additional-location`).
- Which Vault context paths are actually loaded, their property source order, and overlapping keys.
- Environment variables, system properties, command-line arguments, or test overrides sitting **outside** the Config Data group.

If you want a dedicated production Vault context, verify the exact import/profile behavior on your target version and test with `prod` active. Never generalize that `application-prod.yml` **always** overrides Vault or Vault **always** overrides `application-prod.yml` without checking where the import is declared.

### 4.3. `optional:vault://` and startup failures

With Spring Cloud Vault, `optional:vault://` can be declared for an optional location under documented conditions, such as when `spring.cloud.vault.enabled=false`. However, `optional:` **should not be used as a blanket way to ignore authentication failures, Vault 403, TLS errors, or connectivity errors**. Nonexistent keys/contexts have separate handling and can be governed by `spring.cloud.vault.fail-fast` depending on version.

If production strictly requires `spring.datasource.password` from Vault, the application must fail explicitly or degrade readiness when it cannot be loaded, rather than silently picking up a default password from a file and running with wrong credentials.

## 5. Four scenarios comparing the final value

Suppose `application.yml` declares `spring.config.import: vault://` along with `demo.mode: local`, and Vault contains `demo.mode: vault`. Assumptions in this table: Spring Cloud Vault loaded the context successfully, no other custom configuration sources exist, and no separate profile override is involved.

| Scenario | Additional source | `Environment.getProperty("demo.mode")` | Why? |
| --- | --- | --- | --- |
| A | None | `vault` | The Vault import overrides the `application.yml` document that imported it. |
| B | `DEMO_MODE=environment` | `environment` | OS environment variables have higher precedence than Config Data. |
| C | Add `-Ddemo.mode=system` alongside B | `system` | Java system properties take precedence over OS environment variables. |
| D | Add `--demo.mode=cli` to C | `cli` | Command-line arguments typically sit above system/env properties. |

If Vault **lacks** the `demo.mode` key, scenario A falls back to `local`. For security-critical configuration, silently falling back to a file when a Vault key is missing may violate design intent; use validation or required `@ConfigurationProperties` checks and application-specific verification.

Multiple Vault contexts can also collide: `shared.password` and `team.password` using clear prefixes are much easier to govern than two contexts both exporting `password`. When intentional precedence is needed, manage `spring.config.import` order and verify the result at startup rather than relying on how secrets appear in the Vault UI.

## 6. Spring Vault core: registering `VaultPropertySource` directly

Not every project uses Spring Cloud Vault Config Data. **Spring Vault core** provides `VaultPropertySource` and the `@VaultPropertySource` annotation, which bring Vault data into `Environment` as a configuration source.

Programmatic registration example:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.env.VaultPropertySource;

public final class VaultSourceOrder {

    // Call while preparing Environment, after VaultOperations is configured.
    public static void registerVaultSource(
            ConfigurableEnvironment environment, VaultOperations vault) {
        MutablePropertySources sources = environment.getPropertySources();
        sources.addFirst(new VaultPropertySource(vault, "secret/payments-api"));
    }
}
```

Here, `addFirst(...)` places `VaultPropertySource` at the **highest priority at insertion time**; other sources added later may alter the effective order. Replacing it with `addLast(...)` puts Vault at the lowest priority in the current list. `addBefore(name, source)` or `addAfter(name, source)` lets you set relative placement.

The snippet above only illustrates **PropertySource insertion rules**, not a production bean setup; real applications need a real `VaultOperations` initialized at the proper phase. Importantly, with `@VaultPropertySource` on `@Configuration` classes, registration order can be unpredictable when component scanning discovers multiple configurations. The Spring Vault documentation recommends using `MutablePropertySources` directly when **override ordering is an important requirement**.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource("secret/payments-api")
class PaymentsSecretConfig {
    // Spring exposes data from the Vault path into Environment.
}
```

How `@VaultPropertySource` supports lease renewal/rotation, profiles, and other options depends on the Spring Vault version and annotation configuration. **Do not casually mix** `@VaultPropertySource` ordering with Spring Cloud Vault's `vault://` ordering: they have different initialization and registration mechanics. If an application enables both, the same context may be loaded multiple times, causing conflicts and hard-to-explain results.

## 7. Differences between Config Data and legacy bootstrap

Before Spring Cloud Vault 3.0, projects commonly used a **bootstrap context** to bring Vault into `Environment` early. Newer versions prefer the **Config Data API**. Legacy bootstrap can be re-enabled via `spring.cloud.bootstrap.enabled=true` or the bootstrap starter for compatibility reasons, but configuration sources are added at a different phase and follow override rules that must be checked against the specific Spring Cloud version.

| Integration approach | Where configured | How to determine ordering |
| --- | --- | --- |
| Spring Cloud Vault **Config Data** | `spring.config.import: vault://` | Consider import position in Config Data, profiles, import order, and higher-tier Boot sources. |
| Legacy **bootstrap context** | `bootstrap.yml` / bootstrap properties and remote property sources | Analyze the bootstrap/remote override mechanics of your version; do not mechanically apply newer import rules. |
| Spring Vault **`@VaultPropertySource`** | Annotation on `@Configuration` class | Annotation/context registration order may be non-deterministic; verify at runtime. |
| Spring Vault **`MutablePropertySources.addFirst/addLast`** | Java configuration | Order is explicitly specified by the developer at registration time. |
| Direct `VaultTemplate.read(...)` | Service or component fetching secrets on demand | Does not automatically add properties to `Environment`; **does not participate in override order** unless code registers it explicitly. |

For new projects, prefer **one consistent configuration integration mechanism** and test that all expected Vault sources actually load. When migrating from legacy bootstrap to Config Data, compare the final resolved value of every critical key before and after migration—especially `spring.datasource.*`, certificates/keys, and profile-specific settings.

## 8. Observing exactly which source provides a key

In test environments, you can use `ConfigurableEnvironment` to identify **the winning source name** without printing secret values:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class PropertyOriginInspector {

    public static String firstSourceFor(
            ConfigurableEnvironment env, String propertyName) {
        for (PropertySource<?> source : env.getPropertySources()) {
            if (source.containsProperty(propertyName)) {
                return source.getName();
            }
        }
        return "<not-found>";
    }
}
```

Call `firstSourceFor(env, "demo.mode")` after the application context has loaded to see which source appears first. **Never return full source lists or sensitive keys from public APIs**; some `PropertySource` names can reveal Vault paths, profiles, or internal structural details. For keys using relaxed binding (`DEMO_MODE`), also check binder output, since a direct `containsProperty("demo.mode")` check and binding may not display identical name-transformation details.

If using Spring Boot Actuator, `/actuator/env` can show source and origin metadata, yet access must be restricted and value display safeguarded; never enable raw secret display to debug production. When verifying, compare **property source names, property origins, active profiles, import order, and external override sources**, rather than logging the entire `Environment` or passwords.

### Diagnostic checklist when Vault does not win

1. **Verify the exact key:** do `spring.datasource.password` and `spring.datasource.hikari.password` mean the same thing to the binding component? A wrong key means Vault has the data, but it goes unused.
2. **Verify Vault actually loaded:** are the Spring Cloud Vault dependency, `spring.config.import`, auth method, Vault URI, TLS, and role/policy all right?
3. **Verify the context:** do application name, profiles, mount, `kv.backend`, context path, and `prefix` match the secret written in Vault?
4. **Verify ordering:** check env/system/CLI/test overrides, multiple imports, profile files, Config Data locations, `@VaultPropertySource`, or `addFirst/addLast` code.
5. **Verify binding and consumers:** does `@ConfigurationProperties` bind the right type? When is the bean created? Did any code cache values before the Vault source was added?
6. **Verify with controlled tests** and reduce key duplication or use clear namespaces. Avoid "solving" issues by logging all secrets.

## 9. Which config belongs in Vault vs. other sources?

Precedence is a technical mechanism; **configuration ownership** is what prevents operational mistakes. A common strategy:

| Data category | Recommended source | Rationale |
| --- | --- | --- |
| Vault URI, auth mount, workload identity details | Environment/orchestrator or governed bootstrap file | Must exist before the app can authenticate and read Vault. |
| Service passwords/tokens, API keys | Vault or dedicated secret delivery mechanism | Workload-scoped permissions, auditing, rotation, never committed to repo. |
| Feature flags, timeouts, service names | Config Data files or owned config service | Easy to review, not necessarily secret. |
| Profiles `dev`, `staging`, `prod` | Deployment/CI/CD configuration | Selects Vault and file contexts; never let environments guess. |
| Dynamic database credentials with leases | Spring Vault lease management and consumer callbacks | Requires lifecycle handling; binding a password once at startup is not enough. |

You cannot secure a password merely by "putting it in Vault" if the same key can be overwritten by an arbitrary environment variable or CLI argument. Conversely, allowing overrides in local/test runs may be intentional. Explicitly define which keys may be overridden, enforce least-privilege configuration, and write assertions for critical keys.

## 10. Do not confuse configuration precedence with secret lifecycle

`spring.config.import: vault://` primarily addresses **loading configuration at application startup**. It does not guarantee that beans bound via `@Value` or `@ConfigurationProperties` immediately receive new values when a KV secret is updated, a token is renewed, or a database lease expires.

```mermaid
flowchart LR
    A[Vault KV or dynamic secret] --> B[Vault PropertySource / Config Data]
    B --> C[Spring Environment]
    C --> D[Bean binding at startup]
    E[Vault secret changes after startup] --> F[Refresh or lease/rotation mechanism]
    F --> G[Controlled consumer update]
```

- **KV secrets:** New versions can be written in Vault; the application needs a supported refresh/re-read mechanism. Configuration already bound to a singleton does not mutate merely because Vault has a new version.
- **Vault client token:** `SessionManager` or a reactive session manager handles renewal/re-login. That is the **token** lifecycle, and does not govern `PropertySource` ordering.
- **Dynamic secrets:** Leases have `lease_id`, `lease_duration`, `renewable`, and eventually hit max TTL. Use `SecretLeaseContainer`/`ManagedSecret` and callbacks to update datasources/pools as needed. `@Value("${spring.datasource.password}")` does not rotate a connection pool on its own.
- **Transit encryption/PKI:** APIs produce ciphertexts or certificates; returned data and key/certificate lifecycles follow their own logic and cannot be inferred from string property precedence.

If a bean does not change after rotation even though `Environment` has the new value, check **the binding/initialization point and refresh mechanism** rather than jumping to the conclusion that the Vault source has lower precedence. Conversely, if `Environment` receives the wrong value from the start, fix precedence before adding refresh logic.

## 11. Integration testing: verifying precedence and permissions

Maintain an independent test Vault (KV v2, scoped auth role/policy) and run the application with realistic profiles. For each scenario, assert both the **final value** and the **winning source** using a non-sensitive test key such as `demo.mode`. For real passwords, verify only through authorized connectivity and sanitized status logs.

| Scenario | Setup | Expected verification |
| --- | --- | --- |
| Default Vault import | `application.yml` has `demo.mode=local`, Vault has `demo.mode=vault`. | Value is `vault` if the import overrides its declaring document. |
| Environment override | Add `DEMO_MODE=environment`. | Value is `environment`. |
| JVM override | Add `-Ddemo.mode=system` alongside environment. | Value is `system`. |
| CLI override | Add `--demo.mode=cli`. | Value is `cli`. |
| Two imports | One Vault import and one file import with the same key; swap their order. | The later import wins per Config Data order. |
| Profiles | Run `dev` and `prod` with dedicated Vault/file contexts. | Result matches the active profile and defined import location. |
| Vault prefix | Two contexts both define `password`, each with a distinct prefix. | Receives `shared.password` and `team.password` without shadowing each other. |
| Custom PropertySource | Register `VaultPropertySource` with `addFirst` or `addLast`. | Value reflects insertion position in `Environment`'s actual order. |
| Vault auth/TLS error | Supply wrong role or unreachable Vault in test. | App fails explicitly per fail policy rather than silently using insecure defaults. |
| Post-startup rotation | Change KV or dynamic database secret. | Verify refresh/consumer and new datasource separately from initial binding. |

Simple test verifying the final value in a Spring Boot test with test Vault configuration:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

@SpringBootTest(properties = "demo.mode=test-override")
class PropertyPrecedenceTest {

    @Autowired Environment environment;

    @Test
    void testPropertyOverridesConfigData() {
        assertThat(environment.getProperty("demo.mode"))
            .isEqualTo("test-override");
    }
}
```

This test proves **test properties can shadow Config Data sources**, not that Vault itself loaded properly. A real-Vault integration test must include a case **without test overrides** and assert the corresponding `PropertySource`/origin name; never conflate the two kinds of tests.

### Self-check exercise

**Scenario:** `application.yml` declares `spring.config.import: vault://` and `demo.mode=local`; Vault stores `demo.mode=vault`. At deployment, the container sets `DEMO_MODE=staging`, and the command line passes `--demo.mode=debug`.

1. What is the effective value? **`debug`**, because command-line properties have higher precedence than environment variables and Vault Config Data in standard Boot configurations.
2. What if the command-line argument is removed? **`staging`**, because environment variables still shadow Config Data sources.
3. What if both are removed? **`vault`**, assuming the Vault import succeeds and overrides the `application.yml` document that imported it.
4. Does swapping the line order of `demo.mode` and `spring.config.import` inside the same `application.yml` have any effect? **No.** It is the import order of locations and documents that matters.
5. What if `VaultTemplate` can read `secret/payments-api` yet `@Value` still receives `local`? Check **whether a Vault PropertySource is registered in `Environment`**, keys/prefixes, import setup, profiles, source ordering, and when the bean was bound. `VaultTemplate` successfully reading a secret does not automatically create config properties.

## 12. Implementation principles and references

- **Never assume Vault always has the highest priority.** With Config Data, OS env/system properties/CLI usually override Vault; with programmatic registration, `PropertySource` placement is decided by code.
- **Explicitly manage imports, contexts, and profiles.** When keys overlap, define an override policy and use prefixes to reduce collisions.
- **Separate bootstrap credentials from application secrets.** The application must be able to authenticate to Vault before it can load values stored inside Vault.
- **Monitor safely.** Diagnose via source names, origins, and non-sensitive keys; never expose tokens/passwords in logs or public Actuator endpoints.
- **Test precedence and rotation separately.** Knowing which source wins at startup says nothing about refresh behavior or updating connection pools when leases expire.

Useful official documentation for verifying exact version details:

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `PropertySource` ordering, Config Data imports, profiles, external files outside the JAR, and environment variables.
- [Spring Cloud Vault — ConfigData API](https://docs.spring.io/spring-cloud-vault/docs/current/reference/html/config-data.html): `vault://`, contextual imports, prefixes, and optional locations.
- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html): `VaultPropertySource`, `@VaultPropertySource`, `MutablePropertySources`, and registration-order notes.
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): dynamic secret lifecycle and consumer updates.

In **SPRING_VAULT**, the reliable method is tracing **target key → loaded sources → highest-priority source → when the value binds into Java → whether data needs refresh/rotation**. Checking along this chain prevents unintended secret overrides and keeps workload auth, ACLs, tokens/leases, KV, Transit, and PKI aligned with operational design.
