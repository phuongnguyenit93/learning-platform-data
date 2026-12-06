# Programmatic PropertySource Registration

## 1. Goal and Problem Statement

In a Java application using **Spring Vault**, some configuration values are stored in HashiCorp Vault rather than placed in `application.yml` or packaged with the source code. For example, the `payment-api` service needs `payment.gateway-url` and `payment.api-key` to call the payment gateway. Spring provides the `Environment` and `PropertySource` mechanisms: when the application requests a property, Spring searches the registered configuration sources in precedence order.

**Programmatic `PropertySource` registration** means explicitly creating a configuration source from Vault and adding it into `ConfigurableEnvironment.getPropertySources()` in Java code. This approach is useful when you want to:

- Select one or more Vault paths based on the deployment environment.
- Set the exact **precedence order** among Vault, environment variables, system properties, and configuration files.
- Initialize the Vault source **before** beans that depend on `@Value` or `@ConfigurationProperties` are created.
- Separate secret retrieval via `VaultTemplate` from secret consumption via `Environment`.

This lesson belongs to the **Configuration Sources** chapter in the **SPRING_VAULT** module: Java applications accessing Vault with workload authentication and least-privilege policies; related topics include KV secrets, token/lease lifecycle, Transit encryption, PKI, error handling, monitoring, and integration testing.

After this lesson, you will be able to create a `VaultPropertySource`, place it at the right position in `MutablePropertySources`, explain override rules, test startup behavior, and avoid confusing **initial configuration loading** with **runtime secret refreshing**.

## 2. Role of Each Component

| Component | Function |
| --- | --- |
| **Vault KV secrets engine** | Stores and returns key/value pairs at authorized paths |
| `VaultTemplate` / `VaultOperations` | Sends requests to Vault using the workload's Vault token |
| `VaultPropertySource` | Reads a secret from Vault and exposes keys as Spring properties |
| `ConfigurableEnvironment` | Interface for accessing and managing property sources |
| `MutablePropertySources` | Ordered collection of sources: add before/after, replace, or remove |
| `@Value` / `@ConfigurationProperties` | Consumes values resolved by `Environment` |
| **Spring Cloud Vault** | A higher-level integration option that automatically configures Vault sources during bootstrap |

These are two distinct concepts:

1. `VaultTemplate.read(...)` or `opsForKeyValue(...)` is **reading a secret via API**, returning a `VaultResponse` for business code to process.
2. `VaultPropertySource` uses `VaultOperations` to **feed properties into Environment**. Beans can use property placeholders without calling `VaultTemplate` every time they read a property.

A standard `VaultPropertySource` **loads data immediately upon creation**. Therefore, creating the object and placing it into `Environment` is not a pure in-memory operation: it can trigger a request to Vault and is affected by network, TLS, tokens, and ACLs.

## 3. Data in Vault and Property Names in Spring

Suppose there is a KV v2 mount `secret/` with logical key `apps/payment-api`. The operator prepares **dummy values** on a dev/test Vault:

~~~bash
vault kv put -mount=secret apps/payment-api \
  payment.gateway-url="https://gateway.sandbox.example.test" \
  payment.api-key="LAB_FAKE_KEY_ONLY" \
  payment.timeout-seconds="5"
~~~

Spring Vault uses a Vault path such as:

~~~text
secret/apps/payment-api
~~~

**Do not manually insert `data/` into the path passed to `VaultPropertySource` when working with KV v2.** Spring Vault detects the KV mount and handles the internal path accordingly. Meanwhile, the Vault ACL for **reading KV v2 data** must still target the API path containing `data/`:

~~~hcl
path "secret/data/apps/payment-api" {
  capabilities = ["read"]
}
~~~

Common point of confusion:

| Context | Path |
| --- | --- |
| KV CLI | `vault kv get -mount=secret apps/payment-api` |
| Spring `VaultPropertySource` | `secret/apps/payment-api` |
| Vault KV v2 HTTP API | `/v1/secret/data/apps/payment-api` |
| Vault ACL for reading data | `secret/data/apps/payment-api` |

Spring Vault may query the internal endpoint `sys/internal/ui/mounts/...` to determine the mount type; if mount metadata cannot be accessed in the configured environment, creating `VaultPropertySource` may fail even when the secret exists. Check the auth token, required capabilities, and Vault version deployment details—**never** "fix" this by granting a root token to the workload.

The keys in the example (`payment.gateway-url`, `payment.api-key`) appear as properties in `Environment`. `VaultPropertySource` can also flatten nested objects, but to avoid relying on JSON/YAML parsing differences across systems, this lab uses **flat property names** from the start.

## 4. Manual Registration in GenericApplicationContext

Here is the shortest example illustrating precedence order. Suppose `vaultTemplate` is already configured properly with endpoint, TLS, and authentication:

~~~java
import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.env.VaultPropertySource;

public final class PropertySourceExample {

    public static void register(
            GenericApplicationContext context,
            VaultTemplate vaultTemplate) {

        MutablePropertySources sources =
                context.getEnvironment().getPropertySources();

        VaultPropertySource vaultSource = new VaultPropertySource(
                "vault:payment-api",
                vaultTemplate,
                "secret/apps/payment-api"
        );

        sources.addFirst(vaultSource);
    }
}
~~~

**Call `register(context, vaultTemplate)` before `context.refresh()`** if Vault configuration needs to participate in bean initialization. Once registered, the application can call:

~~~java
String gatewayUrl = context.getEnvironment()
        .getProperty("payment.gateway-url");
~~~

Do not print `payment.api-key` to the console or return it from an HTTP endpoint to "verify" registration.

`sources.addFirst(...)` places the Vault source at the front of the **current** lookup chain. If the same key exists in multiple sources, the higher-priority source returns the value first. Using `addFirst` is a **deliberate choice**, not a default policy suitable for every system.

**The goal of programmatic registration** is not just adding another source, but ensuring secrets are fetched at the right time and placed in the intended order.

## 5. Spring Boot: Early Registration with ApplicationContextInitializer

In Spring Boot, adding a property source from a `@Bean` or `ApplicationRunner` **after other beans have been initialized** can be too late: `@Value` constructors or `@ConfigurationProperties` may have already bound different values or failed due to missing properties.

A clear way to demonstrate ordering is using `ApplicationContextInitializer<ConfigurableApplicationContext>`, which runs during context preparation **before `refresh()`**.

### 5.1. The initializer class

~~~java
import java.net.URI;

import org.springframework.context.ApplicationContextInitializer;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.env.VaultPropertySource;

public final class VaultConfigSourceInitializer
        implements ApplicationContextInitializer<ConfigurableApplicationContext> {

    private static final String NAME = "vault:payment-api";

    @Override
    public void initialize(ConfigurableApplicationContext context) {
        String vaultUrl = requiredEnvironment("VAULT_ADDR");
        String token = requiredEnvironment("VAULT_APP_TOKEN");

        VaultTemplate template = new VaultTemplate(
                VaultEndpoint.from(URI.create(vaultUrl)),
                new TokenAuthentication(token)
        );

        // The constructor reads the secret from Vault.
        VaultPropertySource source = new VaultPropertySource(
                NAME,
                template,
                "secret/apps/payment-api"
        );

        MutablePropertySources sources =
                context.getEnvironment().getPropertySources();

        if (sources.contains(NAME)) {
            throw new IllegalStateException(
                    "Vault property source already registered: " + NAME);
        }

        // Preserve typical precedence for CLI/system props and OS env.
        String envSource =
                StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME;

        if (sources.contains(envSource)) {
            sources.addAfter(envSource, source);
        } else {
            // Illustrative fallback if a customized environment
            // has no systemEnvironment source.
            sources.addFirst(source);
        }
    }

    private static String requiredEnvironment(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(key + " is required");
        }
        return value;
    }
}
~~~

The pattern using `TokenAuthentication` with `VAULT_APP_TOKEN` is **only to minimize moving parts in the lab**; it is not a production design for long-running services. Workload tokens must be protected, least-privileged, and properly lifecycled. In Kubernetes/cloud environments, replace this with the appropriate `ClientAuthentication` and a verified session/token renewal strategy. Use **HTTPS with a trusted CA** instead of HTTP once outside an isolated dev server.

The `VaultPropertySource(...)` call happens before adding the source to Spring, so **Vault connection failures, expired tokens, missing policies, or missing required secrets** can prevent the application from starting. For required secrets, *failing fast* is better than silently downgrading to less secure static credentials. If a secret is optional, define clear behavior and configure missing-secret handling rather than silently ignoring `403` or TLS errors.

### 5.2. Registering the initializer before running the application

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class PaymentApiApplication {

    public static void main(String[] args) {
        SpringApplication app =
                new SpringApplication(PaymentApiApplication.class);

        app.addInitializers(new VaultConfigSourceInitializer());
        app.run(args);
    }
}
~~~

Beans can then read properties loaded from Vault:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public final class PaymentGatewaySettings {

    private final String gatewayUrl;

    public PaymentGatewaySettings(
            @Value("${payment.gateway-url}") String gatewayUrl) {
        this.gatewayUrl = gatewayUrl;
    }

    public String gatewayUrl() {
        return gatewayUrl;
    }
}
~~~

Similarly, keys can be bound via `@ConfigurationProperties(prefix = "payment")` when property names and Java types match. Only expose **non-sensitive** values in APIs; do not include `payment.api-key` in `toString()`, configuration logs, or diagnostic endpoints.

### 5.3. Why not use ApplicationRunner for registration?

`ApplicationRunner.run(...)` executes after `ApplicationContext` has already finished refreshing. If a bean has a constructor `@Value` requiring `payment.api-key`, adding a `VaultPropertySource` at that point **will not re-run the constructor**. Even if `Environment.getProperty(...)` later sees the new value, the already-instantiated bean still holds the value injected initially.

Likewise, do not create a `VaultPropertySource` as a `@Bean` and assume Spring will automatically register it into `Environment` at the right time: **creating a bean and adding it to `MutablePropertySources` are two different operations**. Furthermore, bean creation order, circular dependencies on `VaultTemplate`, and properties needed from Vault can cause bootstrap issues.

`ApplicationContextInitializer` registers *early relative to bean creation*, yet **not early enough to govern all of Spring Boot's own bootstrap parameters**. Keys used to locate `spring.config.import`, `spring.config.location`, or very early environment setup must come from the appropriate bootstrap sources. When full Spring Boot Config Data API integration is needed, consider **Spring Cloud Vault** instead of writing a custom initializer.

## 6. Position in MutablePropertySources Determines Which Value Wins

For example, `payment.timeout-seconds` appears in Vault, `application.yml`, and environment variables. During lookup, Spring selects the **highest-priority** source in the chain containing the property at that moment.

Key methods to remember:

| Method | Meaning |
| --- | --- |
| `sources.addFirst(source)` | Places source first: can override even CLI and environment variables |
| `sources.addLast(source)` | Places source last: acts only as fallback when other sources lack the property |
| `sources.addBefore("x", source)` | New source has higher priority than source `x` |
| `sources.addAfter("x", source)` | New source has lower priority than source `x` |
| `sources.replace("x", source)` | Replaces source named `x` while preserving its position |
| `sources.remove("x")` | Removes source by name; be cautious with framework sources |
| `sources.contains("x")` | Checks whether a source is already registered before adding |

Do not confuse `addFirst` with "latest value": it controls **source-name precedence**, not which Vault secret version is active. If `Environment` only gets `payment.api-key` from Vault while `payment.timeout-seconds` is overridden by CLI, the two properties can come from **two different sources**.

A commonly useful policy is allowing emergency overrides or bootstrap parameters from environment variables or CLI to override, while Vault takes precedence over packaged config files. That is why the initializer above uses `addAfter("systemEnvironment", ...)` when that source exists. However, **exact ordering depends on the actual `Environment` and Spring Boot version**; do not assume every Spring Boot project has the same source name chain.

To inspect the order without leaking values:

~~~java
MutablePropertySources sources = context.getEnvironment()
        .getPropertySources();

sources.forEach(source ->
        System.out.println("propertySource.name=" + source.getName()));
~~~

This prints **only source names**, without calling `getPropertyNames()` or printing contents. In production, limit logging like this and avoid printing Vault paths if the paths reveal sensitive infrastructure details.

**Key-prefix discipline** is another way to avoid collisions: use `payment.*` for the payment service and `billing.*` for billing, rather than generic `password` or `url` keys.

## 7. Registering Multiple Vault Paths and Controlling Collisions

A real-world application may need two configuration groups: service-specific secrets and environment/shared secrets. Registering two **distinctly named** sources gives explicit control over which wins when a key appears in both:

~~~java
VaultPropertySource serviceSecrets = new VaultPropertySource(
        "vault:payment-service",
        vaultTemplate,
        "secret/apps/payment-api");

VaultPropertySource sharedSecrets = new VaultPropertySource(
        "vault:payment-common",
        vaultTemplate,
        "secret/shared/payment");

// The service source is searched before the shared source.
MutablePropertySources sources =
        context.getEnvironment().getPropertySources();

sources.addFirst(serviceSecrets);
sources.addAfter("vault:payment-service", sharedSecrets);
~~~

With this setup, `payment.timeout-seconds` from the service path takes precedence over the shared path if both define it. However, because `addFirst` places the source at the top, both Vault sources can also override OS env or CLI. **To apply a different policy, change the registration position** rather than editing Vault data directly to work around ordering.

Constructing Vault paths from user-supplied HTTP input is discouraged. Configuration source paths must be governed by deployment configuration or workload identity; accepting arbitrary paths can inadvertently expose secrets across tenants. Never grant wildcard policies on `secret/data/*` just to experiment with multiple paths.

### Missing key cases

A `PropertySource` that does not contain a requested key yields to subsequent sources. This is **different** from the case where **an entire Vault secret path does not exist**, which can cause source initialization to fail depending on the constructor/`ignoreSecretNotFound` setting.

For required configuration like `payment.api-key`, you should:

1. Verify the path is correct and the workload has read permission.
2. Fail fast if the source cannot be read.
3. Fail fast if the key is missing or blank in `Environment`.
4. Never fall back to a default password from `application.yml` without a security review.

Spring Vault provides `VaultPropertySource` constructors accepting `PropertyTransformer` and `ignoreSecretNotFound` to tailor optional behavior. Only enable ignoring missing secrets for data that is **truly optional**; never treat ignoring errors as a workaround for Vault `403`/TLS failures.

### Flattening and value formatting

Vault may return a `Map<String,Object>` with nested structures. `VaultPropertySource` can flatten property names (for example `payment.timeout-seconds`). Do not assume every `Object` type converts cleanly into your intended Java type if the secret contains complex JSON: test with `Environment.getProperty(...)` and `@ConfigurationProperties` on your target version.

If you need to rename, prefix, or transform property pairs, Spring Vault provides `PropertyTransformer` and matching constructors. This is a data-transformation step during source creation; it is not a mechanism for fixing Vault permissions or renewing leases.

## 8. Loading Once vs. Updating at Runtime Are Two Separate Problems

`VaultPropertySource` normally loads values **when the object is constructed**. If an operator updates KV v2 to a new version afterward, do not conclude that a previously created `VaultPropertySource` will automatically fetch the new version every time a bean calls `getProperty()`.

If you only need to refresh the **input in `Environment`**, you can explicitly build a new source and replace it:

~~~java
public static void reloadEnvironmentSource(
        ConfigurableEnvironment env,
        VaultTemplate vaultTemplate) {

    String name = "vault:payment-api";

    // Read and verify the new secret before replacing the active source.
    VaultPropertySource fresh = new VaultPropertySource(
            name,
            vaultTemplate,
            "secret/apps/payment-api"
    );

    MutablePropertySources sources = env.getPropertySources();
    if (!sources.contains(name)) {
        throw new IllegalStateException("Source not registered: " + name);
    }
    sources.replace(name, fresh);
}
~~~

This is **not** a complete rotation solution:

- `Environment.getProperty("payment.gateway-url")` called **after** replacing the source can see the new value, unless overridden by a higher-priority source.
- `@Value` fields already injected into **previously created beans** generally do not update automatically.
- An already-bound `@ConfigurationProperties` bean generally does not rebind merely because `MutablePropertySources.replace(...)` was called.
- Connection pools or HTTP clients already initialized with old credentials **do not automatically recreate themselves** or swap credentials.
- If Vault is unreachable while creating `fresh`, the old source remains active; the application must classify staleness, TTL, and readiness rather than continuing to use old credentials indefinitely.

For **dynamic secrets with leases**, Spring Vault provides `SecretLeaseContainer` and `LeaseAwareVaultPropertySource`: secrets can be renewed or rotated according to `RequestedSecret`, and source contents can be updated by background threads. Still, updating a `PropertySource` remains **separate from applying credentials to already-initialized consumers**. Switching a JDBC pool, TLS client, or other resource requires an appropriate consumer/lifecycle mechanism.

### Integration approach comparison

| Need | Approach |
| --- | --- |
| Static KV config at startup with explicit ordering | `VaultPropertySource` + `MutablePropertySources` |
| Configuration mainly from Vault following Spring Boot/Config Data conventions | Spring Cloud Vault |
| Multiple sources with custom priority and controlled load timing | Programmatic registration before refresh |
| Dynamic database credentials needing renewal/rotation | `SecretLeaseContainer`, `LeaseAwareVaultPropertySource`, or suitable consumer rotation |
| Using a secret on demand for business API calls | `VaultTemplate` / `VaultOperations` directly |
| Reading a new KV version and updating running beans | Reloading + a specifically designed rebinding/consumer update strategy |

Do not simultaneously enable automatic registration of the same KV path in Spring Cloud Vault and manually add a `VaultPropertySource` elsewhere **without controlling duplicate names/keys**. Doing so can shadow sources, complicate ordering diagnostics, and generate extra Vault requests.

## 9. Security, Workload Authentication, and Startup Resilience

The property source layer does not solve authentication on its own. `VaultTemplate` still needs a **Vault token representing the workload**; Vault enforces ACLs on the API path when `VaultPropertySource` is created.

For production applications:

- Choose Kubernetes/AppRole/cloud auth per environment, and scope Vault roles and policies to exact paths/capabilities; never use a root token.
- Supply **Vault address, authentication method, CA/truststore, and required bootstrap details** through a trusted startup source. Avoid the circular dependency of "creating the Vault client requires reading a property that lives in Vault".
- Use trusted TLS only. Never use options that disable CA or hostname verification.
- Limit Vault secrets placed into `Environment` to what is necessary. Many libraries can read `Environment`; do not treat it as an isolated secret vault.
- Restrict public access to Spring Boot Actuator `/actuator/env`, `/actuator/configprops`, and diagnostic endpoints. Do not rely solely on default masking.
- Never print `getPropertyNames()`, the full `Environment`, `VaultResponse`, or api-key values into logs; even property keys can sometimes reveal architecture.
- Manage token TTL, renewal, and secret leases independently. Correct property source ordering does not guarantee the token stays valid on reload.

**Boundary of responsibility:** property sources supply values to Spring's configuration system; they do not replace Spring Security, do not authorize end users, and do not turn configuration variables into a public secret-reading API.

## 10. Testing Precedence and Ensuring No Data Leaks

Testing should separate two layers: **Spring Environment ordering** and **reading real secrets from Vault**.

### 10.1. Testing ordering rules with dummy sources

You do not need a running Vault to verify front/back source selection:

~~~java
import java.util.Map;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MapPropertySource;
import org.springframework.mock.env.MockEnvironment;

public class PropertySourceOrderCheck {

    public static void main(String[] args) {
        ConfigurableEnvironment env = new MockEnvironment();

        env.getPropertySources().addFirst(new MapPropertySource(
                "lab-vault",
                Map.of("payment.timeout-seconds", "5")
        ));

        env.getPropertySources().addFirst(new MapPropertySource(
                "lab-commandline",
                Map.of("payment.timeout-seconds", "2")
        ));

        String result = env.getProperty("payment.timeout-seconds");
        if (!"2".equals(result)) {
            throw new AssertionError("Wrong property precedence");
        }

        // Change order so Vault wins.
        env.getPropertySources().remove("lab-vault");
        env.getPropertySources().addFirst(new MapPropertySource(
                "lab-vault",
                Map.of("payment.timeout-seconds", "5")
        ));

        if (!"5".equals(env.getProperty("payment.timeout-seconds"))) {
            throw new AssertionError("Priority change not reflected");
        }

        System.out.println("PASS property-source precedence");
    }
}
~~~

`MockEnvironment` comes from the **spring-test** dependency; the example can run in the application's test sources. Expected output:

~~~text
PASS property-source precedence
~~~

This test only verifies `MutablePropertySources` rules; **it does not prove Vault was read**.

### 10.2. Integration testing with dev/test Vault

Run a sandbox Vault, create the proper KV v2 data and read-only token, and invoke the Spring Boot initializer before beans are created. Observe:

1. Before `context.refresh()`, `Environment` already contains a source named `vault:payment-api`.
2. `payment.gateway-url` resolves to the expected test value (assert equality without printing secrets).
3. CLI/OS env values with matching keys win when the Vault source is placed after `systemEnvironment`.
4. Removing `read` capability on KV v2: creating `VaultPropertySource` must fail per Vault's response rather than falling back to a root token.
5. Changing the Vault path to a nonexistent one: the application fails fast or handles optionality per contract.
6. Updating the KV version after startup: already-bound beans must not be assumed to update immediately; if reloaded, verify both `Environment` and consumers separately.
7. No logs/tokens/secrets appear in stdout, HTTP responses, test heap dumps, or publicly exposed Actuator endpoints.

**A good test must observe actual effects:** whether properties have the values the caller is permitted to use, whether source precedence matches policy, and whether Vault failures do not degrade into serving stale credentials unchecked.

## 11. Step-by-Step Lab in a Vault Dev Server

This lab uses dummy secrets and short-lived tokens. Do not run against production Vault, do not commit real secrets, and do not reuse root tokens in Java applications.

### Step 1 — Initialize Vault and KV v2 data

In the first terminal:

~~~bash
vault server -dev -dev-root-token-id=root
~~~

In the second terminal, use the admin token **only during setup**:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="root"

vault status
vault secrets list -detailed
~~~

Vault dev mode typically enables `secret/` as KV v2. If the mount does not exist, create it with `vault secrets enable -path=secret -version=2 kv`; if it already exists, **do not recreate over it**, just confirm the version. Write the data:

~~~bash
vault kv put -mount=secret apps/payment-api \
  payment.gateway-url="https://gateway.sandbox.example.test" \
  payment.api-key="LAB_FAKE_KEY_ONLY" \
  payment.timeout-seconds="5"
~~~

### Step 2 — Simulated workload policy and token

~~~bash
vault policy write payment-config-read - <<'HCL'
path "secret/data/apps/payment-api" {
  capabilities = ["read"]
}
HCL

APP_TOKEN="$(vault token create \
  -policy=payment-config-read \
  -ttl=15m \
  -field=token)"
~~~

For Spring Vault `PropertySource`, a mount-detection request to `sys/internal/ui/mounts/...` may occur. If the environment prevents the application token from reading mount metadata, check how Vault determines KV type, any specifically required capabilities, and auth configuration; **do not grant broad `sys/*` access arbitrarily**.

### Step 3 — Start Java with the application token, not root

Configure the Java process environment (IDE or another terminal) as follows:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_APP_TOKEN="$APP_TOKEN"

# Example once the project is built:
# java -jar target/payment-api.jar
~~~

These are demo environment variables. For production, choose an appropriate workload auth method and secure secret delivery/rotation instead of keeping a static long-lived token. If Java runs in another shell, pass the token via a secure test channel; never copy tokens into source code, screenshots, or logs.

Place `VaultConfigSourceInitializer` before `SpringApplication.run`. In `PaymentGatewaySettings`, `gatewayUrl()` is expected to equal the sandbox URL. To verify `payment.api-key`, only assert that the property **has a value** in an authorized test; do not print it to the console or responses.

### Step 4 — Verify precedence

Run the application with a dummy argument:

~~~bash
# Example when the app has a main class and executable JAR:
# java -jar target/payment-api.jar \
#   --payment.gateway-url=https://override.sandbox.example.test
~~~

With `addAfter("systemEnvironment",...)` in the initializer and `commandLineArgs` remaining at its usual high priority in Spring Boot, the command-line URL is allowed to override the Vault value. Replacing `addAfter` with `addFirst` lets Vault win over the CLI value. **Inspect the actual source chain**, rather than inferring behavior from code comments alone.

### Step 5 — Test the denied case

Use a token without the policy to confirm Vault actually enforces access control:

~~~bash
DENIED_TOKEN="$(vault token create \
  -policy=default \
  -ttl=5m \
  -field=token)"

curl -sS -o /dev/null -w "status=%{http_code}\n" \
  -H "X-Vault-Token: $DENIED_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/apps/payment-api"
~~~

The expected result is typically **HTTP 403** since the `default` token lacks permission to read that path. On the Java side, putting the denied token in `VAULT_APP_TOKEN` and restarting causes a source-loading failure: distinguish missing-policy errors from nonexistent-secret errors. Never disable Vault TLS verification or ignore errors and fall back to higher-privilege credentials.

### Step 6 — Clean up the lab

~~~bash
vault token revoke "$APP_TOKEN"
vault token revoke "$DENIED_TOKEN"

vault kv metadata delete -mount=secret apps/payment-api
vault policy delete payment-config-read
~~~

`vault kv metadata delete` removes all secret versions for that key. Only run this on a sandbox after verifying the mount/path; if a token has already expired, revocation may report that the object no longer exists.

## 12. Diagnosing Common Failures

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| `@Value` fails to resolve property | Source registered too late, wrong path, or missing key | Check initializer lifecycle, source name, and key name; do not print values |
| `Environment` sees the value but bean does not change | Bean was created/bound before replacing the source | Configure source before refresh or implement dedicated rebinding |
| Vault 403 when creating `VaultPropertySource` | Workload token lacks capability, token expired, or mount path issue | Check token policy, KV v2 `data/`, and mount discovery |
| Vault 404 / secret not found | Wrong mount, key, Vault namespace, or uncreated secret | Check logical path and KV version |
| Value remains the OS env value | OS env source has higher priority | Inspect `MutablePropertySources` by name/order |
| Type mismatch during binding | `@ConfigurationProperties` cannot convert the value | Check data type, key syntax, and validators |
| Secret works via CLI root but fails in Java | CLI uses root token while Java uses a scoped token | Compare capabilities with the workload token and auth source |
| App fails to boot when Vault is unreachable | Source constructor reads Vault early | Choose an appropriate availability/fail-fast strategy, metrics, and bounded retries |
| KV updated but bean uses old value | PropertySource not reloaded or bean not rebound | Design reload + verified consumer updates |
| Two Vault sources share a key unpredictably | Duplicate paths or unclear registration order | Use distinct names and explicit precedence |

**Note on Spring Cloud Vault:** if you already configured `spring.config.import=vault://` and it automatically loads application properties, you generally do not need to register `VaultPropertySource` manually in Java. Choose one integration model to avoid reading the same path multiple times or creating circular dependencies between obtaining Vault credentials and the property source that requires them.

## 13. Review Questions and Completion Criteria

1. Why can creating a `VaultPropertySource` trigger a network request right before `context.refresh()`?
2. If the same key appears in both Vault and environment variables, how does `addFirst` differ from `addAfter("systemEnvironment", ...)`?
3. What is the right path when calling `new VaultPropertySource(...)` for KV v2 key `apps/payment-api` under mount `secret`? How does the read ACL path differ?
4. Why is registering via `ApplicationRunner` unsuitable if a bean needs `@Value` at instantiation time?
5. If `sources.replace(...)` updates a stored secret, does an existing connection pool automatically pick up the new password?
6. How can you distinguish a missing-policy error from a nonexistent Vault path error?
7. When should you use `SecretLeaseContainer` or Spring Cloud Vault instead of manually managing `VaultPropertySource`?

**Answer hints:** (1) the source loads secrets in its constructor; (2) it changes precedence order; (3) Spring uses `secret/apps/payment-api`, while KV v2 Vault ACL uses `secret/data/apps/payment-api`; (4) too late for already-bound beans; (5) no; (6) inspect status codes, Vault token, and capabilities/paths; (7) when secret lifecycle management or broader config integration is needed.

**Completion criteria:** perform a programmatic registration **before bean initialization**, verify a property reads properly, test two precedence orders, verify a denied token fails, separate config loading from updating runtime consumers, and avoid leaking tokens/secrets in logs.

### References

- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault — VaultPropertySource API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html)
- [Spring Vault — LeaseAwareVaultPropertySource API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html)
- [Spring Vault — VaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Framework — MutablePropertySources](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/MutablePropertySources.html)
- [Spring Framework — ApplicationContextInitializer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationContextInitializer.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Cloud Vault — Configuration Integration](https://docs.spring.io/spring-cloud-vault/reference/)

**Conclusion:** Programmatic `VaultPropertySource` registration lets an application **choose the timing and precedence** for bringing Vault configuration into Spring `Environment`. It is a startup configuration mechanism; runtime reloading, token/lease renewal, and updating running secret consumers are **separate responsibilities** that must be designed and tested independently.
