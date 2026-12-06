# Configuration Precedence and Component Bean Ownership

## 1. The Spring Vault Integration Problem in Spring Boot

A Java application can receive configuration from `application.yml`, environment variables, command-line arguments, Spring Cloud Vault, and custom `@Bean` definitions. When two sources define the same property or two components define the same bean, the outcome may differ from what the team expects:

- `spring.datasource.password` exists in both a KV secret and a deployment environment variable. Which value does the app actually use?
- `VaultTemplate` is created by Spring Cloud Vault auto-configuration, yet a developer also defines `@Bean VaultTemplate`. Which bean gets injected?
- A service uses `@Value` to capture config at startup, and later the secret changes in Vault. Does the service automatically receive the new value?
- `ClientAuthentication` logs into Vault via Kubernetes workload identity; a custom configuration uses a static token. Which identity is actually used?
- `SecretLeaseContainer` receives new database credentials, yet HikariCP keeps using old connections. Which component is responsible for switching the pool?

The topic **"Configuration Precedence and Component Bean Ownership"** answers these questions systematically. In the **SPRING_VAULT** module, these rules apply not only to KV secrets, but also to tokens/leases, Transit encryption, PKI, dynamic database credentials, error handling, and integration testing.

Three mechanisms must be kept distinct:

1. **Property source precedence:** Spring `Environment` decides which value wins when multiple sources supply the same key.
2. **Bean registration and dependency injection:** Spring `ApplicationContext` decides which beans are created, which bean satisfies a dependency, and which auto-configuration backs off.
3. **Secret/token lifecycle:** Vault and Spring Vault components govern when secrets are read, tokens are renewed/re-authenticated, leases are extended, or credentials are replaced.

A high-precedence property **does not** imply a high-precedence bean. A secret rotated in Vault **does not** mean a running `DataSource` automatically swaps its username/password.

## 2. Responsible Components at Each Layer

| Component | Primary responsibility | Must not be misassigned |
|---|---|---|
| Spring Boot `Environment` / `ConfigData` | Loads and orders property sources; resolves keys by precedence | Does not mint Vault tokens or rotate JDBC pools |
| Spring Cloud Vault Config Data | Connects to Vault to expose configured secrets in `Environment` | Does not turn arbitrary `VaultTemplate.read` calls into properties |
| Spring Cloud Vault auto-configuration | Configures Vault infrastructure and conditional beans per starter/version | Does not guarantee defaults stay intact if the app defines duplicate beans |
| Spring Vault Core | Provides `VaultTemplate`, `VaultOperations`, `ClientAuthentication`, `SessionManager`, and secret-engine ops | Does not dictate `application.yml` vs. CLI precedence |
| `VaultTemplate` / `VaultOperations` | Sends requests to Vault when invoked by code | Does not copy KV read results into property sources |
| `ClientAuthentication` | Obtains a Vault token via the chosen auth method | Does not manage DB passwords or app PKI certificates |
| `SessionManager` | Provides and optionally manages token lifecycle for clients | Does not replace the dynamic database lease manager |
| `SecretLeaseContainer` / lease integration | Tracks secret leases and renews/rotates when wired properly | Does not automatically guarantee business beans or connection pools recreated |
| `@ConfigurationProperties` / `@Value` | Reads/binds a value from `Environment` into a bean | Does not automatically update live beans when Vault secrets change |
| `DataSource` / HikariCP | Manages physical database connections | Does not understand Vault lease lifecycles unless integrated by the app |

Diagram showing the two distinct paths from Vault into the application:

~~~mermaid
flowchart TD
    A["Vault KV / Dynamic secrets / Transit / PKI"] --> B["Spring Cloud Vault Config Data"]
    A --> C["Spring Vault: VaultTemplate / VaultOperations"]
    B --> D["Environment / PropertySources"]
    D --> E["@Value / @ConfigurationProperties"]
    E --> F["Application beans: DataSource, services, clients"]
    C --> G["Runtime Vault requests"]
    G --> H["Response payload / Lease"]
    H --> I["Business code / lease listeners"]
    I --> F
    J["ClientAuthentication + SessionManager"] --> C
    J --> B
~~~

With `VaultTemplate.read("secret/...")`, code receives a `VaultResponse`; without extra binding code, no new key appears in `Environment`. With `spring.config.import=vault://`, Spring Cloud Vault loads enabled secret backends as property sources during configuration assembly.

## 3. Choosing the Integration Mode Before Writing Config

Two common paths both use Spring Vault libraries but have **different infrastructure owners**.

| Approach | Dependencies / setup | Who owns core Vault beans? | Key considerations |
|---|---|---|---|
| Direct Spring Vault Core | `spring-vault-core`; Java-configured `VaultTemplate`, auth/session | Application owns them directly | Must configure endpoints, TLS, workload auth, and token lifecycles |
| Spring Cloud Vault with Spring Boot | `spring-cloud-starter-vault-config`, `spring.config.import=vault://` or version-matched bootstrap | Spring Cloud Vault auto-configuration manages most infrastructure | Avoid redefining core beans without clear need and testing auto-config behavior |

**Key decision:** decide whether the app lets Spring Cloud Vault starter configure beans and property sources, or constructs Spring Vault Core manually. If combining both, explicitly document which beans are custom-managed and which auto-configurations are excluded.

Spring Boot resolves `@Bean`, `@Configuration`, `@ConditionalOnMissingBean`, and `@Primary` using bean-registration and autowiring rules. It **does not** inspect `spring.cloud.vault.*` key names to decide that one arbitrary bean "outranks" another via property-source precedence.

## 4. Property Source Precedence in Spring Boot

Spring Boot aggregates multiple `PropertySource` instances into `Environment`. Looking up a key returns the value from the **highest-precedence source in the current `Environment`**.

In a typical Spring Boot Config Data app, the common order from **highest to lowest** when sources define the same property is:

1. Command-line arguments `--app.feature.mode=...` (when command-line property source is enabled).
2. Java system properties and OS environment variables per Spring Boot's defined order.
3. Config Data from `application.yml`, profile-specific files, and imports such as `vault://`, following import/profile rules.
4. Application default properties.

This list covers typical sources only. `@TestPropertySource`, test annotations, `SPRING_APPLICATION_JSON`, servlet/JNDI, custom `EnvironmentPostProcessor`s, and legacy bootstrap each have their own positions. **Never assume every app shares the exact same order** if custom mechanisms are present; inspect `Environment.getPropertySources()` in the running application.

### Configuration Conflict Example

Suppose these sources supply:

| Source | Key | Sample value |
|---|---|---|
| `application.yml` | `orders.retry.max-attempts` | `2` |
| Imported KV secret | `orders.retry.max-attempts` | `4` |
| Env var `ORDERS_RETRY_MAXATTEMPTS` (matching relaxed binding) | `orders.retry.max-attempts` | `6` |
| Launch argument | `--orders.retry.max-attempts=8` | `8` |

In standard Spring Boot Config Data startup, the command-line argument wins and the app receives `8`. Without the CLI argument, the environment variable can win with `6`. Without either, Vault or the local file wins according to **Config Data imports and profile document ordering**.

To avoid ambiguity in environment-variable mapping, verify against the relaxed-binding rules of your Spring Boot version; dotted hierarchical keys, separators, and hyphens follow strict normalization rules.

### Rules for Config Data Imports

When `application.yml` declares `spring.config.import=vault://`, imported Config Data documents enter Spring Boot's ordered resolution. Under Config Data rules, **values from an imported source can override values declared in the file that triggered the import**. With multiple imports or profile documents, resolution order depends on import placement and active profiles.

Never make sweeping claims like "Vault always beats `application.yml`" or "Vault always beats environment variables." Legacy bootstrap can order sources differently from Config Data, and custom property sources can alter outcomes too.

### What to Check When the Property Is a Secret

If `spring.datasource.password` lives in Vault KV while deployment env vars also define it, the app **may pick the env-var password** depending on precedence. Having the right secret in Vault does not prove `DataSource` used it. To diagnose, verify **which source won** rather than logging password values.

## 5. Configuring Spring Cloud Vault Config Data

Example app `orders-api` on Kubernetes with Vault KV v2 mounted at `secret/`. Illustrative YAML:

~~~yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "${VAULT_URI}"
      authentication: KUBERNETES
      kubernetes:
        role: orders-api
      kv:
        enabled: true
        backend: secret
~~~

Spring Boot resolves placeholder **`${VAULT_URI}`** from the startup environment; if `VAULT_URI` is missing, the app should fail fast per configuration.

Kubernetes authentication typically uses the pod's service account JWT and a Vault-configured role. This example assumes the Kubernetes auth mount and Vault endpoint/TLS are properly configured; adapt paths, namespaces, and TLS parameters to your real infrastructure.

Sample KV v2 data at logical path `secret/orders-api`:

~~~text
orders.retry.max-attempts = 4
orders.api.base-url = https://orders-internal.example.test
~~~

Spring Cloud Vault loads these keys into `Environment` at startup according to context and KV backend settings. For KV v2, the HTTP API inserts `data`, whereas in Spring Cloud Vault you specify logical backend name `secret` and the matching context—never manually insert `data` into the context name.

Properties to distinguish:

| Property | Role |
|---|---|
| `spring.config.import` | Enables loading Config Data sources, e.g., `vault://` |
| `spring.cloud.vault.uri` | Vault address the client connects to |
| `spring.cloud.vault.authentication` | Workload auth method, e.g., `KUBERNETES` |
| `spring.cloud.vault.kubernetes.role` | Role inside Vault's Kubernetes auth method |
| `spring.cloud.vault.kv.backend` | Logical secrets engine mount providing property sources |
| `spring.application.name` | Application name; can determine default KV property-source contexts |

**Startup dependency warning:** the Vault client needs its URI, auth method, and login details **before** it can fetch secrets from Vault. Never create circular dependencies—such as trying to read `spring.cloud.vault.uri` or initial Kubernetes auth settings from the very Vault property source the client must connect to first.

### When to Use `optional:vault://`

Spring Boot supports optional syntax for Config Data imports, but verify exact behavior on your Spring Cloud Vault version. `optional:vault://` allows startup to proceed when an optional import source is disabled/absent; **never treat it as a way to ignore 403s, TLS errors, missing policies, or auth failures**. For mandatory secrets (database passwords, critical API credentials), prefer fail-fast and explicitly test startup failure paths.

### Do Not Mix Legacy Bootstrap and Config Data Unintentionally

Older Spring Cloud releases used a bootstrap context and `bootstrap.yml`; modern apps use `spring.config.import=vault://`. Enabling both without a migration plan causes:

- The same KV backend registered twice under different property sources.
- Unpredictable precedence, especially with overlapping profile/context keys.
- Multiple auth lifecycles and confusing authentication error origins.

Pick the mechanism matching your Boot/Cloud version, inspect the property-source report, and follow migration guides before toggling bootstrap.

## 6. Reading via Environment vs. Reading Vault via VaultTemplate

These two snippets can both retrieve a value stored in Vault, yet work very differently.

### 6.1. Data Imported into Environment

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.retry")
public record RetryProperties(int maxAttempts) {
}
~~~

When `orders.retry.max-attempts` was loaded via Config Data, Spring Boot binds it into `RetryProperties` at bean creation (given `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`). A service injecting `RetryProperties` reads the value **resolved by `Environment` at binding time**.

This suits **startup configuration**. Changing the secret in Vault at runtime **does not guarantee** bound records/beans automatically receive new values; refreshing requires explicit refresh mechanisms and safety checks.

### 6.2. Querying Vault Directly at Runtime

~~~java
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderSecretReader {

    private final VaultOperations vault;

    public OrderSecretReader(VaultOperations vault) {
        this.vault = Objects.requireNonNull(vault);
    }

    public String readFeatureFlag() {
        VaultResponse response =
            vault.opsForKeyValue(
                    "secret",
                    org.springframework.vault.core
                        .VaultKeyValueOperationsSupport.KeyValueBackend.KV_2)
                 .get("orders-api/features");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Feature secret missing");
        }
        Object raw = response.getData().get("enabled");
        if (!(raw instanceof String value)) {
            throw new IllegalStateException("Unexpected feature flag type");
        }
        return value;
    }
}
~~~

This example actively issues a request when `readFeatureFlag()` runs. It does not alter `RetryProperties` or add keys to `Environment`. In production, instantiate `VaultKeyValueOperations` once for reuse, decide caching explicitly, and validate secret schemas (KV entries might be `Boolean` rather than `String`). Never call Vault on every HTTP request without a latency, timeout, and resilience plan.

**Each approach serves a different need:** Config Data suits app config initialization; `VaultOperations` suits dynamic operations like KV reads/writes, Transit encryption, PKI, and dynamic credentials. Never expect them to stay two-way synchronized automatically.

## 7. Which Beans Does Auto-Configuration Manage?

With the Spring Cloud Vault starter, beans and components are registered **conditionally** depending on Spring Boot / Spring Cloud / Spring Vault versions and user-declared beans.

| Bean / Abstraction | Default owner with starter | When to define your own? |
|---|---|---|
| `VaultEndpoint` and URI/SSL client config | Spring Cloud Vault auto-configuration | When the app truly needs custom endpoints or transports |
| `ClientAuthentication` | Auto-config based on `spring.cloud.vault.authentication` | When integrating a custom auth method; must understand token acquisition |
| `SessionManager` | Vault infrastructure (can manage token lifecycle) | When a tested custom session strategy is required |
| `VaultTemplate` / `VaultOperations` | Auto-configuration when conditions match | When using Core only or needing an intentional independent client |
| `VaultPropertySource` / Config Data loader | Spring Cloud Vault config integration | When changing secret backend selection or precedence |
| `SecretLeaseContainer` | Optionally registered by lifecycle config depending on starter/settings | When explicitly managing dynamic secret leases |
| `VaultKeyValueOperations`, `VaultTransitOperations`, `VaultPkiOperations` | Usually obtained from `VaultTemplate.opsForKeyValue/opsForTransit/opsForPki` | When wrapping business logic with fixed namespace/key/policy |
| `DataSource`, `@ConfigurationProperties`, service beans | Spring Boot or app configuration | When handling credential changes and business bean lifecycles |

Do not treat this table as an immutable bean catalog across all versions. Some components are constructed during **Config Data loading** before the application context finishes; not every object is exposed as a public `@Bean`. Confirm exact ownership using the dependency graph, auto-configuration report, and live bean list in the **running application**.

### Dependency Graph

~~~mermaid
flowchart TD
    CA["ClientAuthentication"] --> SM["SessionManager"]
    END["VaultEndpoint + TLS/HTTP options"] --> VT["VaultTemplate"]
    SM --> VT
    VT --> OPS["KV / Transit / PKI operations"]
    OPS --> APP["Application service"]
    CS["Spring Cloud Vault Config Data"] --> ENV["Environment"]
    ENV --> PROP["ConfigurationProperties beans"]
    PROP --> APP
    VT --> LEASE["SecretLeaseContainer if configured"]
    LEASE --> LIFE["Listeners / credential management"]
    LIFE --> DS["DataSource / Pool"]
~~~

Arrows depict **conceptual relationships**. Actual constructors and Spring's auto-configuration wiring vary by version, especially during bootstrapping.

## 8. Avoiding Duplicate VaultTemplate Beans When Using the Starter

Example application using Spring Cloud Vault auto-configuration and injecting via interface:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;

@Service
public final class PaymentEncryptionGateway {

    private final VaultOperations vault;

    public PaymentEncryptionGateway(VaultOperations vault) {
        this.vault = vault;
    }

    public void submitEncryptedPayload(byte[] rawPayload) {
        // Use vault.opsForTransit() or VaultTemplate per business logic.
        // Concrete encryption belongs to the business service without creating another client.
    }
}
~~~

This service receives the context-managed `VaultOperations` bean. When the starter provides one compatible bean, constructor injection works and reuses configured endpoints and auth/sessions.

A configuration that can introduce conflicts:

~~~java
@Configuration
class UnexpectedVaultConfig {

    @Bean
    VaultTemplate vaultTemplate(
            VaultEndpoint endpoint,
            ClientAuthentication authentication) {
        return new VaultTemplate(endpoint, authentication);
    }
}
~~~

If auto-configuration also defines a `vaultTemplate` bean or `VaultOperations` bean, the effect depends on bean conditions and names:

- A user-defined bean can cause auto-configuration to **back off** via `@ConditionalOnMissingBean`.
- Multiple `VaultOperations` beans can trigger `NoUniqueBeanDefinitionException` when injecting by type.
- Duplicate bean-name collisions can occur when bean definition overriding is disabled.
- If the custom bean uses a different `ClientAuthentication` or `SessionManager`, two clients may run under different identities/tokens.

**Never slap `@Primary` onto a duplicate bean to "fix" collisions without checking Vault identities.** `@Primary` only affects autowiring choice among same-typed beans; it neither changes property-source precedence nor merges session managers.

Instead of redefining core beans, wrap domain behavior in a separate component:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;

@Component
public final class OrdersVaultClient {

    private final VaultOperations operations;

    public OrdersVaultClient(VaultOperations operations) {
        this.operations = operations;
    }

    public VaultOperations operations() {
        return operations;
    }
}
~~~

This leaves Vault infrastructure owned by auto-configuration while the app owns the wrapper and rules for keys/mounts. When multiple Vault clients are genuinely required, name beans explicitly and inject with `@Qualifier`.

## 9. When the Application Manages Spring Vault Core Directly

If a project **does not use** the Spring Cloud Vault starter and wires `spring-vault-core` directly, it can declare `VaultEndpoint` and `VaultTemplate`. The example below intentionally leaves `ClientAuthentication` as a dependency supplied by dedicated workload-auth config.

~~~java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class ManualVaultCoreConfiguration {

    @Bean
    VaultEndpoint vaultEndpoint(
            @Value("${app.vault.uri}") URI vaultUri) {
        return VaultEndpoint.from(vaultUri);
    }

    @Bean
    VaultOperations vaultOperations(
            VaultEndpoint endpoint,
            ClientAuthentication workloadAuthentication) {
        return new VaultTemplate(endpoint, workloadAuthentication);
    }
}
~~~

Requirements when using this pattern:

1. Another config must supply a `ClientAuthentication` matching the workload auth method (e.g., Kubernetes auth / AppRole). Never use a root token or hard-code tokens in source code.
2. Transport/TLS must match the environment. The minimal constructor above illustrates wiring, not full SSL/mTLS, proxies, timeouts, or session renewal.
3. App-created beans need explicit lifecycle management. For long-running apps, configure token renewal/re-auth and handle in-flight request impact.
4. Ensure auto-configuration isn't unknowingly creating duplicate beans. If using the Cloud Vault starter, configure via starter properties or customize intentionally with condition tests.

In Spring Vault Core you can also extend `AbstractVaultConfiguration` to supply standard beans instead of declaring every piece manually; **choose one infrastructure owner** per context.

## 10. Intentional Multiple VaultTemplate or VaultOperations Beans

An application might need a workload client plus an administrative client in **ops tooling or deployment utilities**, though holding multiple high-privilege identities in one process raises blast radius.

Example when an app genuinely holds two `VaultOperations` beans:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;

@Service
public final class AuditVaultReader {

    private final VaultOperations auditorVault;

    public AuditVaultReader(
            @Qualifier("auditorVaultOperations")
            VaultOperations auditorVault) {
        this.auditorVault = auditorVault;
    }

    public void check() {
        // Access only paths permitted for the auditor token.
    }
}
~~~

`@Qualifier` selects the bean unambiguously by name/qualifier. Whenever multiple `VaultOperations` beans exist, every injection point must specify a qualifier or rely on an explicitly designed default—**never** depend on declaration order in source files.

For sensitive operations like `sys/policies/acl/*`, PKI issuer admin, or database connection config, prefer separate operational tools where architecture allows, since granting admin permissions to a business process expands security impact.

## 11. How Configuration Order Affects Workload Identity

`spring.cloud.vault.uri`, `spring.cloud.vault.authentication`, and `spring.cloud.vault.kubernetes.role` are configuration **inputs for the Vault client**. `ClientAuthentication` reads them to obtain a token. Business secrets like `spring.datasource.password` are **outputs returned after authentication**.

The true dependency cycle looks like this:

~~~mermaid
sequenceDiagram
    participant B as Spring Boot Config Data
    participant C as Spring Cloud Vault
    participant A as Vault Auth
    participant V as Vault KV
    participant X as ApplicationContext

    B->>C: URI + auth method + role from early config sources
    C->>A: Log in with workload identity
    A-->>C: Token with policies, TTL
    C->>V: Read permitted KV contexts
    V-->>C: Config keys
    C-->>B: PropertySources
    B->>X: Resolved Environment
    X->>X: Create VaultOperations, services, DataSource
~~~

This sequence is a **logical model for Config Data integration**; versions may instantiate and share client instances differently internally.

If an operator edits an auth role, existing tokens retain old policies until re-issued/rotated via auth and session mechanics. If a Vault policy is updated, ACL effects can apply immediately to the next request using tokens attached to that policy. That is the **Vault authorization lifecycle**, distinct from `@ConfigurationProperties` bean lifecycles.

### Three Questions When Debugging Permissions

1. Which client sent the request: the default `VaultOperations` bean or another `@Qualifier` client?
2. Where did the token come from: Kubernetes auth, AppRole, a test token, or an unintended credential from config?
3. Which exact path was called: `kv/data/...`, `transit/encrypt/...`, `pki/issue/...`, or `database/creds/...`?

Never widen Vault ACLs just because a bean picked up the wrong token or endpoint.

## 12. Secret Updates Do Not Auto-Update Running Beans

Example: an app loads `spring.datasource.password` from Vault Config Data at startup and creates `HikariDataSource`. An hour later, an operator rotates the password in Vault:

- Vault KV contents changed.
- The running `Environment` is **not automatically refreshed**; explicit refresh mechanics are required to re-read sources.
- A `@ConfigurationProperties` bean initialized with old values **does not rebind automatically** unless configured for refresh.
- HikariCP still holds physical connections opened with old credentials. Updating a property or bean field does not make existing connections switch credentials.
- If the password comes from the Database secrets engine, lease TTL, renew/revoke, and `SecretLeaseContainer` also apply.

Design an explicit rotation flow:

~~~mermaid
flowchart TD
    A["Vault has new credentials/secret"] --> B["Listener or refresh mechanism detects change"]
    B --> C["Validate new value and permissions"]
    C --> D["Build/prepare new DataSource or client"]
    D --> E{"Test connection succeeds?"}
    E -->|No| F["Emit safe alert without logging secrets"]
    E -->|Yes| G["Route traffic to new client"]
    G --> H["Drain old connections and transactions"]
    H --> I["Close old pool and revoke lease per workflow"]
~~~

Some secrets can renew without changing credentials, while others rotate by issuing new credentials. `SecretLeaseContainer` surfaces lease events, yet **the secret-consuming service must handle events and transition state safely**.

For Vault tokens, `SessionManager` has its own responsibility. Never treat Vault service-token renewal as proof that JDBC usernames/passwords were renewed.

## 13. Inspecting Winning Sources Without Leaking Secrets

When multiple config sources exist, identify the **winning property source name** instead of logging values. Example using `ConfigurableEnvironment`:

~~~java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class PropertyOriginInspector {

    public static String firstSourceContaining(
            ConfigurableEnvironment environment,
            String key) {
        for (PropertySource<?> source : environment.getPropertySources()) {
            if (source.containsProperty(key)) {
                return source.getName();
            }
        }
        return "<not found>";
    }
}
~~~

`Environment.getPropertySources()` iterates in effective precedence order. The helper returns the name of the first source containing the key **without logging any value**. Some property sources use complex key mapping or composite wrappers; with `@ConfigurationProperties`, relaxed binding and origin tracking may require checking canonical key names.

Usage example:

~~~java
String owner = PropertyOriginInspector.firstSourceContaining(
        environment, "spring.datasource.username");

// Log the source name only if it contains no sensitive details.
logger.info("Datasource username selected from source: {}", owner);
~~~

For passwords or tokens, avoid printing even source names or internal paths if they disclose secret locations or tenants. Inspect source names in test environments or locked-down observability tools.

Spring Boot Actuator exposes endpoints like `/actuator/env`, `/actuator/configprops`, and `/actuator/conditions` depending on configuration. They can reveal system layout and config origins; **restrict exposure, enforce auth, and configure value sanitization**. Never expose diagnostic endpoints to the public internet just to debug config precedence.

### Checking Where Beans Came From

Use `ApplicationContext.getBeanNamesForType(VaultOperations.class)` to list registered compatible beans. When multiple beans appear, check names, `@Primary`, `@Qualifier`, and bean definition sources. When auto-config behaves unexpectedly, inspect the **condition evaluation report** (e.g., `--debug` logs or secured Actuator conditions).

If an expected bean is missing, inspect dependencies, profiles, `@ConditionalOnProperty`, `@ConditionalOnMissingBean`, and config ordering—never work around it by randomly declaring duplicate beans.

## 14. Integration Testing Precedence and Bean Ownership

Testing goals go beyond "the app boots"—tests must prove **config comes from the right source, beans hold the right identity, and secret lifecycles don't break**.

| ID | Scenario | Must prove |
|---|---|---|
| C01 | Same key in `application.yml` and Vault Config Data | Winning source matches the import/profile contract |
| C02 | Add env var or CLI override for non-secret key | Effective value follows test environment precedence |
| C03 | Mandatory config missing in Vault | Startup fails clearly or applies intentional fallback |
| B01 | Starter auto-config only | Properly configured `VaultOperations` bean exists without accidental duplicates |
| B02 | Custom same-type bean added in test context | Test surfaces bean ambiguity or expected auto-config back-off |
| B03 | Two Vault clients using `@Qualifier` | Service injects the intended bean and Vault identity |
| A01 | Workload token lacks access on another mount | Vault denies request even though bean instantiated fine |
| L01 | KV secret updated in Vault | Clarifies which beans refresh vs. retain startup snapshots |
| L02 | Leased DB credentials rotate | New `DataSource` connects and old pool shuts down safely |
| F01 | Vault temporarily unreachable | Clear failure, bounded timeout/retries, zero secret leaks |

### JUnit 5 Example Verifying Single-Vault-Client Wiring

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.vault.core.VaultOperations;

@SpringBootTest
class VaultIntegrationWiringIT {

    @Autowired
    private ApplicationContext context;

    @Autowired
    private ConfigurableEnvironment environment;

    @Test
    void hasExactlyOneVaultOperationsBean() {
        Map<String, VaultOperations> beans =
                context.getBeansOfType(VaultOperations.class);

        assertEquals(1, beans.size(),
                "This application requires exactly one VaultOperations bean");
    }

    @Test
    void showsOriginOfNonSecretConfiguration() {
        String source = PropertyOriginInspector.firstSourceContaining(
                environment, "orders.retry.max-attempts");

        assertNotEquals("<not found>", source);
        // Add source-name assertions matching your specific
        // test fixture without logging secret values.
    }
}
~~~

This is a **test template for a single-Vault-client setup**, not an invariant for apps intentionally using multiple clients. With two beans, replace the count assertion with checks on bean names and consumer `@Qualifier` wiring.

If `spring.config.import=vault://` requires Vault at startup, integration tests need a dev/test Vault fixture with matching workload auth and policies. Never rely on mock beans to claim real Vault APIs, lease renewal, or Config Data vs. env precedence are tested.

### Controlled Property Precedence Tests

In a test profile, place a non-secret key like `orders.retry.max-attempts` in both a local file and Vault KV. To verify CLI or env overrides, launch the app across two test setups and compare both **resolved value** and **origin source**. Avoid using real passwords as test values; use recognizable marker strings when testing precedence.

### Negative Tests for Auth and Beans

- A workload granted policy only for `secret/data/orders-api/*` attempting to read `secret/data/payments/*` must be denied.
- With two `VaultOperations` beans, a service injecting `@Qualifier("auditorVaultOperations")` must actually call Vault under auditor privileges rather than silently using the workload bean.
- Expired tokens or failed auth must fail visibly without silently falling back to root tokens or another environment.
- Changing `spring.cloud.vault.kubernetes.role` must verify the new role's actual permissions rather than merely checking that the app boots.

## 15. Common Pitfalls and Troubleshooting

| Symptom | Common cause | Where to check |
|---|---|---|
| `spring.datasource.password` doesn't match Vault KV | Overridden by env var/CLI/profile config, or wrong context imported | Check winning source, key name, and Config Data order |
| No properties loaded from Vault | Missing `spring.config.import`, wrong KV backend/context, missing ACL, or bootstrap mismatch | Inspect config mode, auth, path, and property sources |
| `NoSuchBeanDefinitionException: VaultOperations` | Missing starter or Core config; auto-config not triggered | Check dependencies, condition report, and bean creation |
| `NoUniqueBeanDefinitionException` | Multiple `VaultOperations`/`VaultTemplate` beans | Find duplicate definitions; apply `@Qualifier` intentionally |
| `BeanDefinitionOverrideException` | Same bean name declared multiple times | Pick one owner and rename explicitly; do not enable global override to hide bugs |
| App uses unexpected token or namespace | Custom `ClientAuthentication`, `SessionManager`, or wrong second client injected | Inspect bean graph and per-client auth configuration |
| `403 permission denied` despite valid URI | Workload policy lacks path access, or token expired/wrong namespace | Check auth role, token capabilities, and exact API path |
| Vault Config Data works but `VaultTemplate` fails | Two clients have different endpoint/auth/TLS config | Compare Config Data vs. runtime client infrastructure |
| Credentials rotated yet new JDBC logins fail | `DataSource` bean kept old credentials; missing lease listener/pool swap | Check rotation events, username/password source, and pool |
| Secret changed yet `@ConfigurationProperties` unchanged | Bean bound a startup snapshot without refresh | Define refresh/rebinding mechanics and update limits |
| Tests pass locally but fail on Kubernetes | Different config source order, service account, DNS/TLS, or profile | Run integration tests with deployment-equivalent workload config |

Concise troubleshooting workflow:

1. Identify **which key** is wrong without printing secret values.
2. Identify **which property source won** and during which phase it loaded.
3. Identify **which bean owns** the failing client or dependency.
4. Verify **workload identity**, Vault namespace, mount, and actual request path.
5. Separate **startup configuration**, **runtime Vault request**, **token lease**, and **credential rotation** failures.
6. After fixing, re-run both positive and negative test cases.

## 16. Design Principles to Prevent Conflicts

**One clear owner per component category.** If adopting the Spring Cloud Vault starter, configure via starter properties before writing custom infrastructure beans. If using Spring Vault Core directly, own client creation, auth/sessions, and timeouts/TLS completely.

**One approved authoritative source per secret.** Even though Spring Boot supports overrides, never let critical credentials accidentally overlap between Vault and multi-environment env vars. Define the owner and protect precedence with tests.

**Separate lifecycle from initial values.** Successfully loading secrets at startup does not handle dynamic database credentials, token renewal, or PKI certificate rotation. Each secret type needs its own update and verification mechanism.

**Separate operators from workloads.** Application Vault beans should hold least-privilege policies. Administrative actions—editing ACL policies, managing PKI issuers, or configuring database roles—belong to separate operational pipelines with distinct identities.

**Observability without leaking secrets.** Inspect bean graphs, property-source names, condition reports, Vault request IDs, and renewal/rotation metrics—never raw responses, tokens, private keys, SecretIDs, or DB passwords.

## 17. Self-Check Questions

1. If the same key appears in `application.yml`, Vault Config Data, and a command-line argument, what decides the final value? Does `@Primary` on a bean change that?
2. If a project already uses `spring-cloud-starter-vault-config`, what can adding `@Bean VaultTemplate` change?
3. What is the difference between calling `VaultTemplate.read(...)` at runtime and importing a property into `Environment` via `vault://`?
4. Why shouldn't you try to fetch the Vault URI or initial login settings from Vault Config Data itself?
5. Why is updating `spring.datasource.password` insufficient to ensure all HikariCP connections use the new password?
6. When two `VaultOperations` beans exist, how do you reliably select the workload bean rather than depending on declaration order?
7. What evidence proves a 403 error stems from an ACL gap rather than a bean picking the wrong token or namespace?
8. Can `/actuator/env` be used for diagnostics, and what protections does it require?

## 18. Summary

In Spring Boot and Spring Vault, **configuration precedence**, **bean ownership**, and **secret/token lifecycles** are three distinct mechanisms. `Environment` decides which key wins; Spring `ApplicationContext` and auto-configuration decide which beans are created and injected; Spring Vault and the Vault server govern authentication, tokens, secrets, and leases. All three must be coordinated deliberately.

For **SPRING_VAULT** applications, the reliable pattern is choosing one clear Vault initialization model, understanding where `vault://` sits in Config Data, avoiding duplicate `VaultTemplate` beans, using `@Qualifier` when multiple clients truly exist, and designing explicit refresh/rotation for stateful beans like `DataSource`. Integration tests must verify the winning property source, the wired bean, the workload identity, and policy denials.

### References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Config Data](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.importing)
- [Spring Cloud Vault — Reference Documentation](https://docs.spring.io/spring-cloud-vault/reference/)
- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault — SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
