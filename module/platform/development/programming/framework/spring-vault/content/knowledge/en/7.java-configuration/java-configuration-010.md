# Creating Multiple Clients for Distinct Targets or Identities

In the **SPRING_VAULT** module, a Java application typically injects a single `VaultTemplate` to call HashiCorp Vault. However, a service may need to read secrets from **two Vault clusters**, or use **two identities with different policies on the same cluster**. In that case, a single `VaultTemplate` bean is not enough to represent access boundaries.

This lesson in the **Java Configuration** chapter explains how to create **multiple Spring Vault clients** explicitly, managing separate endpoints, authentication, sessions, and permissions for each client. The hands-on example uses two `VaultTemplate` beans with `@Qualifier` to read KV v2 secrets from two Vault dev servers. We then extend this to two workload identities on the same Vault, token/lease operations, TLS, Transit/PKI, and isolation testing.

**Goals:**
- Distinguish **multiple Vault servers** from **multiple identities on the same Vault server**.
- Instantiate two `VaultTemplate` or `VaultOperations` beans without triggering ambiguous bean errors.
- Select the right client in each service with `@Qualifier`, avoiding implicitly reusing one token across every concern.
- Design least-privilege policies, session/token lifecycles, and independent TLS configurations.
- Test that client A cannot accidentally access resources intended only for client B.

## 1. Two Scenarios Requiring Multiple Clients

### Scenario A: Two Independent Vault Targets

Suppose a Java service has two responsibilities:
1. Order processing, fetching configuration from **Vault Orders**.
2. Report generation, fetching configuration from **Vault Reports**.

In this architecture, the two Vault instances may differ in cluster, region, namespace, DNS, CA, or auth backend.

~~~mermaid
flowchart LR
    S["Java Application"] --> O["ordersVaultTemplate"]
    S --> R["reportsVaultTemplate"]
    O --> OA["Orders Endpoint<br/>Orders token/identity"]
    R --> RA["Reports Endpoint<br/>Reports token/identity"]
    OA --> OV["Vault Orders<br/>KV, Transit"]
    RA --> RV["Vault Reports<br/>KV, PKI"]
~~~

Key point: **there are not only two URLs, but also two security contexts**. A token for Vault Orders is usually invalid on Vault Reports. Each client must be configured properly for its own target and identity.

### Scenario B: One Vault with Two Identities

An application can also point to the same endpoint `https://vault.internal:8200` while separating identities:

- **Orders identity:** has `read` permission only on `secret/data/orders/*`.
- **Reports identity:** has `read` permission only on `secret/data/reports/*`.

~~~mermaid
flowchart TD
    A["Single HashiCorp Vault"] --> B["Auth role: orders-reader"]
    A --> C["Auth role: reports-reader"]
    B --> D["ordersVaultTemplate"]
    C --> E["reportsVaultTemplate"]
    D --> F["Read secret/orders/..."]
    E --> G["Read secret/reports/..."]
~~~

Two templates can share the same `VaultEndpoint`, yet must keep **separate `ClientAuthentication` and `SessionManager` instances** if they represent two distinct identities. Never swap the token on a shared client before each request; doing so can introduce race conditions under concurrent requests.

### Architecture Decision Matrix

| Need | Endpoint | Identity/session | Should clients be separated? |
| --- | --- | --- | --- |
| One workload reading multiple secrets with the same permissions | Same | Same | Usually **not needed** |
| Two different Vault clusters | Different | Usually different | **Yes** |
| One Vault cluster, two distinct policies | Same | Different | **Yes** |
| One cluster, two namespaces with different bindings | Possibly same | Possibly different | **Yes** when context separation is needed |
| A service also calling Transit API under the same identity | Same | Same | Usually reuse one `VaultOperations` |
| Each HTTP request carries an arbitrary tenant | Design-dependent | Design-dependent | Needs a controlled registry; never create arbitrarily per request |

Do not create multiple beans solely for different business APIs: `VaultTemplate` supports KV, Transit, PKI, and other operations. Separate clients when you need to isolate **connection targets or identity boundaries**.

## 2. Which Objects Must Be Separated vs. Shared

Each client can be represented by a set of dependencies:

~~~text
Client A = (VaultEndpoint A, ClientAuthentication A, SessionManager A,
            HTTP client/TLS A, Namespace A, VaultTemplate A)

Client B = (VaultEndpoint B, ClientAuthentication B, SessionManager B,
            HTTP client/TLS B, Namespace B, VaultTemplate B)
~~~

| Object | Can it be shared? | Recommendation |
| --- | --- | --- |
| `VaultEndpoint` | Yes, if pointing to the same server | Can be an immutable instance or two equal instances |
| `ClientAuthentication` | Only if truly the same identity | Separate whenever policies/roles/tokens differ |
| `SessionManager` | Usually **no** when identities differ | Each identity maintains its own token session |
| `VaultTemplate` / `VaultOperations` | Yes if sharing target and permission context | Give distinct names when isolation is required |
| HTTP request factory / trust store | Yes if TLS/proxy requirements match | Separate if CA, mTLS, timeouts, or proxies differ |
| `TaskScheduler` | Thread pool infrastructure can be shared | Prevent token/lease renewals of one client from starving the other |
| Vault namespace | Topology-dependent | Configure explicitly; never implicitly switch namespaces via path strings |
| Secret path / KV mount | May share identical names across two clusters | Always pair with the right client and policy |

**Never equate endpoint with identity.** A `VaultEndpoint` only holds the address; Vault enforces policies on the request's token. The same path `secret/orders/app` can return different data on two Vaults or be denied for different tokens.

## 3. Configuring Separate Properties for Two Clients

Example using Spring Boot with two local Vault servers:

- Vault Orders: `http://127.0.0.1:8200`.
- Vault Reports: `http://127.0.0.1:8300`.

These ports are **lab values**; staging/production must use HTTPS endpoints and appropriate network policies.

In `src/main/resources/application.yml`, require environment variables to be present:

~~~yaml
app:
  vault:
    orders:
      uri: ${ORDERS_VAULT_ADDR}
      token: ${ORDERS_VAULT_TOKEN}
    reports:
      uri: ${REPORTS_VAULT_ADDR}
      token: ${REPORTS_VAULT_TOKEN}
~~~

In `src/main/resources/application-local.yml`, configure only **local endpoint fallbacks**:

~~~yaml
app:
  vault:
    orders:
      uri: ${ORDERS_VAULT_ADDR:http://127.0.0.1:8200}
    reports:
      uri: ${REPORTS_VAULT_ADDR:http://127.0.0.1:8300}
~~~

Never put demo root tokens in YAML files. In real environments, separate credential sources and replace `TokenAuthentication` with workload-based auth.

**Note:** `app.vault.orders.*` and `app.vault.reports.*` are keys **defined by this example**. `EnvironmentVaultConfiguration` does not automatically interpret them as two independent Vault configurations. `EnvironmentVaultConfiguration` uses the `vault.*` group for a single standard configuration; this lesson builds beans manually to maintain two non-conflicting dependency sets.

### Distinguishing from Spring Cloud Vault

If the project already uses Spring Cloud Vault Config and `spring.cloud.vault.*`, the starter may register Vault infrastructure automatically. Clearly identify which client belongs to auto-configuration and which is manually created by the application. Do not also import `AbstractVaultConfiguration` or `EnvironmentVaultConfiguration` for the same client while declaring `@Bean VaultTemplate` without checking existing bean definitions. The simplest rule for this lesson is **do not enable another mechanism that auto-creates `VaultTemplate`**.

## 4. Complete Java Configuration: Two Separate VaultTemplate Beans

We use the common `VaultTemplate(VaultEndpoint, ClientAuthentication)` constructor, available across common Spring Vault branches (3.2, 4.0, 4.1), to focus on **multiple targets and multiple identities**.

Maven dependency (the project needs a compatible BOM or `dependencyManagement`):

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

Java 17+ and Spring Boot example. Create `MultiVaultConfiguration.java`:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Locale;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class MultiVaultConfiguration {

    @Bean("ordersVaultTemplate")
    public VaultTemplate ordersVaultTemplate(
            @Value("${app.vault.orders.uri}") String address,
            @Value("${app.vault.orders.token}") String token) {

        return createTemplate(address, token);
    }

    @Bean("reportsVaultTemplate")
    public VaultTemplate reportsVaultTemplate(
            @Value("${app.vault.reports.uri}") String address,
            @Value("${app.vault.reports.token}") String token) {

        return createTemplate(address, token);
    }

    private static VaultTemplate createTemplate(
            String address, String token) {

        if (address == null || address.isBlank()) {
            throw new IllegalArgumentException(
                    "Vault endpoint must not be blank");
        }
        if (token == null || token.isBlank()) {
            throw new IllegalArgumentException(
                    "Vault token must not be blank");
        }

        URI uri = URI.create(address.trim());
        String scheme = uri.getScheme();

        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || (uri.getRawPath() != null
                    && !uri.getRawPath().isEmpty()
                    && !"/".equals(uri.getRawPath()))) {
            throw new IllegalArgumentException(
                    "Vault endpoint must be an http(s)://host[:port] base URL");
        }

        int port = uri.getPort();
        if (port < 0) {
            port = "https".equalsIgnoreCase(scheme) ? 443 : 80;
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "Invalid Vault connection port");
        }

        VaultEndpoint endpoint = VaultEndpoint.create(
                uri.getHost(), port);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));

        ClientAuthentication authentication =
                new TokenAuthentication(token);

        return new VaultTemplate(endpoint, authentication);
    }
}
~~~

**Key points to understand:**

1. `@Bean("ordersVaultTemplate")` and `@Bean("reportsVaultTemplate")` create **two differently named beans** of the same `VaultTemplate` type.
2. Both methods read **two separate property sets**. There is no automatic fallback from the Reports token to the Orders token if configuration is missing.
3. `createTemplate(...)` uses a shared helper to avoid code duplication; the helper creates **a new endpoint and authentication per client**.
4. `@Configuration(proxyBeanMethods = false)` is appropriate because the `@Bean` methods here do not cross-call each other.
5. Validation checks the root URL, disallowing paths, userinfo, queries, and fragments. This only validates syntax: TLS, DNS, and policies must still be verified with real requests.
6. `@Primary` is intentionally omitted in this example. Requiring `@Qualifier` catches ambiguous dependency injection early instead of silently picking the wrong client.
7. `TokenAuthentication` is **strictly for labs**. It uses a pre-supplied token and does not automatically re-login when the token expires or is revoked.

**Security note:** the validation above does not yet enforce "HTTPS required outside local." In staging/prod, add scheme checks or enforce deployment configuration, use HTTPS with a proper trust store, and never disable hostname verification.

### Why Not Declare a Single VaultEndpoint Bean?

The two Vault targets have different endpoints. If both `VaultTemplate` beans injected an unnamed `VaultEndpoint` bean, mixing them up would be very easy. This lesson constructs the endpoint inside the helper to avoid ambiguous injection. In larger systems, you can declare separate `ordersVaultEndpoint` and `reportsVaultEndpoint` beans and use `@Qualifier` at every injection point.

**Do not create a new `VaultTemplate` on every HTTP request.** It is an infrastructure client and should be created and managed with the Spring context. Repeatedly creating new instances adds overhead, complicates session/connection management, and risks unnecessary token issuance.

## 5. Consuming the Right Client with @Qualifier

Suppose a service needs to verify the existence of both secrets without printing their contents to logs. Create `MultiVaultSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class MultiVaultSecretReader {

    private final VaultOperations ordersVault;
    private final VaultOperations reportsVault;

    public MultiVaultSecretReader(
            @Qualifier("ordersVaultTemplate")
            VaultOperations ordersVault,
            @Qualifier("reportsVaultTemplate")
            VaultOperations reportsVault) {

        this.ordersVault = ordersVault;
        this.reportsVault = reportsVault;
    }

    public boolean ordersSecretPresent() {
        return hasField(ordersVault, "orders/app", "apiKey");
    }

    public boolean reportsSecretPresent() {
        return hasField(reportsVault, "reports/app", "apiKey");
    }

    private boolean hasField(
            VaultOperations vault,
            String secretPath,
            String fieldName) {

        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get(secretPath);

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get(fieldName) instanceof String value
                && !value.isBlank();
    }
}
~~~

`VaultTemplate` implements `VaultOperations`, so the service can declare the interface type. However, because **two beans implement the same interface**, the constructor needs `@Qualifier` so Spring knows which instance serves Orders and which serves Reports.

When calling:

~~~java
reader.ordersSecretPresent();
reader.reportsSecretPresent();
~~~

each operation uses the exact token and endpoint of the client referenced by that field. `secret` is the KV mount, and `orders/app` or `reports/app` is the **relative path inside the mount**. For KV v2, the HTTP read path is `GET /v1/secret/data/orders/app` or `GET /v1/secret/data/reports/app`; do not insert `data/` into `get(...)`.

### Consequence of Omitting @Qualifier

If you write:

~~~java
public MultiVaultSecretReader(VaultOperations vault) {
    // Two VaultOperations beans exist; Spring does not know which to pick.
}
~~~

the application typically throws `NoUniqueBeanDefinitionException` when constructing the service (unless `@Primary` or another disambiguation mechanism is configured). This is a helpful error because it prevents selecting the wrong Vault in a security-sensitive context.

You could mark a default client with `@Primary`, yet in a **strict authorization boundary** problem you should avoid it. With `@Primary`, any unqualified injection can silently point to the same Vault, breaking isolation.

## 6. Testing with Two Vault Dev Servers

### 6.1. Starting Two Independent Servers

Open terminal 1 for Vault Orders:

~~~bash
vault server -dev \
  -dev-listen-address=127.0.0.1:8200 \
  -dev-root-token-id=orders-dev-token
~~~

Open terminal 2 for Vault Reports:

~~~bash
vault server -dev \
  -dev-listen-address=127.0.0.1:8300 \
  -dev-root-token-id=reports-dev-token
~~~

Both servers run in memory for practice and maintain completely separate data. **Never use dev root tokens or localhost HTTP in production.**

### 6.2. Writing Secrets to the Right Server

In Bash, you can scope variables per command:

~~~bash
VAULT_ADDR=http://127.0.0.1:8200 \
VAULT_TOKEN=orders-dev-token \
vault kv put secret/orders/app apiKey=orders-demo-key

VAULT_ADDR=http://127.0.0.1:8300 \
VAULT_TOKEN=reports-dev-token \
vault kv put secret/reports/app apiKey=reports-demo-key
~~~

In PowerShell, set the variables before each group of commands:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "orders-dev-token"
vault kv put secret/orders/app apiKey=orders-demo-key

$env:VAULT_ADDR = "http://127.0.0.1:8300"
$env:VAULT_TOKEN = "reports-dev-token"
vault kv put secret/reports/app apiKey=reports-demo-key
~~~

Vault dev servers normally have KV v2 mounted at `secret`. If configured differently, run `vault secrets list -detailed` on each server to check the engine version. A secret created on one server **does not automatically appear** on the other.

### 6.3. Supplying Configuration to the Java Application

Before running Spring Boot with the `local` profile, set the environment variables:

~~~bash
export SPRING_PROFILES_ACTIVE=local
export ORDERS_VAULT_ADDR=http://127.0.0.1:8200
export ORDERS_VAULT_TOKEN=orders-dev-token
export REPORTS_VAULT_ADDR=http://127.0.0.1:8300
export REPORTS_VAULT_TOKEN=reports-dev-token
~~~

With PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:ORDERS_VAULT_ADDR = "http://127.0.0.1:8200"
$env:ORDERS_VAULT_TOKEN = "orders-dev-token"
$env:REPORTS_VAULT_ADDR = "http://127.0.0.1:8300"
$env:REPORTS_VAULT_TOKEN = "reports-dev-token"
~~~

Environment variables must be provided to the **Java process**. Variables set in another terminal are not inherited by the process launching the application.

### 6.4. Verifying Once the Spring Context Is Ready

In the `@SpringBootApplication` class, add a bean method:

~~~java
@Bean
CommandLineRunner verifyBothVaults(MultiVaultSecretReader reader) {
    return args -> {
        if (!reader.ordersSecretPresent()
                || !reader.reportsSecretPresent()) {
            throw new IllegalStateException(
                    "Unable to read secrets from both Vaults");
        }
        System.out.println("Orders and Reports Vaults: connection OK");
    };
}
~~~

This is a method **placed inside a Spring configuration class**, not a separate Java file. Requires importing `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`.

Expected output:

~~~text
Orders and Reports Vaults: connection OK
~~~

Print only **status**, never `apiKey` values, tokens, `VaultResponse`, or sensitive connection details. In production, requiring both Vaults to be available at startup is an architectural choice: a service may fail fast at startup, or tolerate partial degradation when one target is temporarily unavailable.

## 7. Same Vault, Two Identities and Different Policies

In real systems, you may share a single endpoint while still needing two separate templates to enforce **least privilege**.

Example sharing an endpoint:

~~~yaml
app:
  vault:
    orders:
      uri: ${SHARED_VAULT_ADDR}
      token: ${ORDERS_VAULT_TOKEN}
    reports:
      uri: ${SHARED_VAULT_ADDR}
      token: ${REPORTS_VAULT_TOKEN}
~~~

The Java configuration and service in sections 4–5 remain **unchanged**. What differs is that `ORDERS_VAULT_TOKEN` and `REPORTS_VAULT_TOKEN` must represent **two distinct tokens/identities**, each assigned its own policy by Vault.

Example HCL policy for Orders:

~~~hcl
path "secret/data/orders/*" {
  capabilities = ["read"]
}
~~~

HCL policy for Reports:

~~~hcl
path "secret/data/reports/*" {
  capabilities = ["read"]
}
~~~

In KV v2, the `read` policy uses the API path `secret/data/...`, not KV v1's `secret/orders/...`. Grant only the permissions needed for each role; `list`, `metadata`, or `write` operations must be granted explicitly by path and actual need without arbitrarily widening `*`.

### Negative Tests Are Essential

Do not test only:

- Orders token reads `orders/app` successfully.
- Reports token reads `reports/app` successfully.

Test **cross-access failure**:

- Orders token cannot `read` `secret/data/reports/app`.
- Reports token cannot `read` `secret/data/orders/app`.

Negative tests prove the permission boundary is configured as intended. On a dev server, using a **root token** masks policy mistakes because of its broad privileges. Create tokens bound to real policies to verify.

### Avoid Mixing Identities in Code

Do not write a singleton helper with a mutable `currentToken` field swapped before each request:

~~~java
// Do not design a shared mutable token like this:
sharedVaultClient.setCurrentToken(ordersToken);
callOrders();
sharedVaultClient.setCurrentToken(reportsToken);
callReports();
~~~

This snippet illustrates an **anti-pattern**, not an API of `VaultTemplate`. With two concurrent threads, requests can pick up the wrong token. The right design is **one dedicated provider/session/template per identity** or a controlled immutable registry that never mutates identity between requests.

## 8. Token Lifecycle: Multiple Clients Need Appropriate SessionManagers

In the local examples, `new VaultTemplate(endpoint, authentication)` uses `TokenAuthentication` to supply an existing token, which is **not a complete long-term token management solution**. In production:

- The Orders client might log in using **Kubernetes auth role orders-reader**.
- The Reports client might log in using **AppRole reports-reader** or a matching cloud identity.
- Each client needs its own token and policies.
- Token renewal, re-login, and revocation must be evaluated **per identity**, never sharing a manager across distinct identities.

Responsibility table:

| Concern | Orders client | Reports client |
| --- | --- | --- |
| Auth method | e.g., Kubernetes | e.g., AppRole |
| Source credential | Orders ServiceAccount JWT | Reports workload RoleID/SecretID |
| Vault token | Token issued for Orders | Token issued for Reports |
| `SessionManager` | Separate instance | Separate instance |
| TTL/renew/revoke | Per Orders auth role | Per Reports auth role |
| Policy | Orders KV/Transit as needed | Reports KV/PKI as needed |

`SessionManager` is the abstraction that supplies Vault tokens for requests. `LifecycleAwareSessionManager` can manage refresh/renewal when token and auth method allow; `SimpleSessionManager` is simpler and does not auto-renew tokens. For two identities, keep **separate** managers/renewal states, even if the scheduler thread pool is shared with clear lifecycle management.

### Customizing Constructors When SessionManager Is Needed

In Spring Vault 3.2/4.0, a common overload is:

~~~java
new VaultTemplate(endpoint, requestFactory, sessionManager);
~~~

where `requestFactory` is a `ClientHttpRequestFactory`, and `sessionManager` is built for the specific identity. Starting in Spring Vault 4.1, you can use:

~~~java
VaultClient client = VaultClient.create(endpoint);
VaultTemplate template = new VaultTemplate(client, sessionManager);
~~~

`VaultClient` here belongs to Spring Vault **4.1 or later**. These two snippets illustrate **valid constructors in their respective versions**, not complete code to copy into the same project. Do not use `VaultClient` in an older Spring Vault branch that lacks it.

On Spring Vault 4.1+ with two targets needing different timeouts, trust stores, or proxies, build **two `VaultClient` instances** via the builder and pass each its matching `SessionManager`. On 3.x, create two HTTP request factories whenever TLS configs differ, rather than forcing both templates onto a factory with the wrong CA.

### Tokens and Secret Leases Are Two Separate Lifecycles

- A token carries TTL/policies and determines **what requests are allowed to do**.
- Dynamic database credentials may carry `lease_id` and `lease_duration` and require separate renew/revoke management.
- A **static KV** read normally does not produce its own secret lease.
- `SecretLeaseContainer` or application lease-tracking logic monitors registered dynamic secrets, and does not automatically authorize them based on `VaultTemplate` bean names.

If both Orders and Reports use dynamic secrets, ensure each group's lease container/logic uses the right client, session, and rotation callbacks. Never use one token to renew a lease belonging to a boundary that token is not authorized for.

## 9. TLS, Namespaces, and Vault HA per Target

With multiple Vault servers, not only the addresses but also the HTTP infrastructure can differ:

| Aspect | Orders | Reports | Risk if wrongly shared |
| --- | --- | --- | --- |
| URI | `https://vault-orders.internal:8200` | `https://vault-reports.internal:8200` | Requests sent to the wrong cluster |
| CA/trust store | Orders CA | Reports CA | TLS handshake fails |
| mTLS | Orders client cert if required | Reports client cert if required | Authenticating with wrong certificate |
| Auth mount/role | Orders role | Reports role | Invalid login |
| Namespace | e.g., `orders` | e.g., `reports` | Looking up wrong mount or applying wrong policy |
| Timeout/proxy | Per Orders SLO | Per Reports SLO | Slowdowns or broken failover |
| HA routing | Orders LB/Service | Reports LB/Service | Connection drops on active node switch |

In staging/production, use HTTPS and **never disable hostname/certificate verification**. `VaultEndpoint` does not itself hold CA trust stores, mTLS certificates, or proxies. Those belong in the HTTP client/request factory and deployment config.

With Vault Enterprise namespaces, a namespace is request context, **not a secret path segment appended to the endpoint**. When creating two clients for two namespaces, design each namespace and policy-bound role independently and verify real paths.

In Kubernetes/Docker, `127.0.0.1` usually refers to the container or Pod itself, not another Vault Service. Use a DNS Service/ingress/load balancer matching your infrastructure and TLS certificates. For Vault HA, avoid hardcoding an active node IP; choose a stable access point and well-operated failover handling.

## 10. What About AbstractVaultConfiguration or EnvironmentVaultConfiguration?

`AbstractVaultConfiguration` and `EnvironmentVaultConfiguration` are convenient when creating **one primary Vault infrastructure stack**. With two different clients/identities, creating two `AbstractVaultConfiguration` subclasses without carefully handling default bean names can cause conflicts across `vaultTemplate`, `sessionManager`, schedulers, or other infrastructure beans.

Choices:

| Architecture | Recommended approach |
| --- | --- |
| Single simple target/identity | Use `AbstractVaultConfiguration` or `EnvironmentVaultConfiguration` |
| Two independent targets | Define explicitly named `@Bean VaultTemplate` beans as in the example |
| One target, two identities/policies | Two template beans + separate auth/session, sharing endpoint if desired |
| Separate properties per target | Application-defined prefixes like `app.vault.orders.*`, `app.vault.reports.*` |
| Multiple targets with complex lifecycles | Explicitly manage each infrastructure config, bean names, qualifiers, schedulers/sessions, and teardown |
| Spring Cloud Vault Config present | Inspect existing auto-config to avoid overlapping bean registrations |

**Do not assume** importing `@Import(EnvironmentVaultConfiguration.class)` twice with different configs will automatically create two independent templates. That class reads one `vault.*` group from `Environment`; when multiple property sets are needed, explicit bean definitions or a clear factory design is easier to control.

In Spring Boot, a shared module can provide a reusable `VaultTemplate` factory, yet every consumer must declare the identity/target it needs; never add `@Primary` merely to "silence" ambiguous injection without defining permission boundaries.

## 11. Testing Initialization of Two Beans Without a Live Vault

`ApplicationContextRunner` from `spring-boot-test` can verify both beans are created with the right names and are not the same instance. This tests **Spring context configuration**, not actual Vault permissions.

~~~java
package com.example.vault;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.vault.core.VaultTemplate;

import static org.assertj.core.api.Assertions.assertThat;

class MultiVaultConfigurationTest {

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withUserConfiguration(MultiVaultConfiguration.class);

    @Test
    void createsTwoDistinctVaultTemplates() {
        runner.withPropertyValues(
                "app.vault.orders.uri=http://127.0.0.1:8200",
                "app.vault.orders.token=orders-test-token",
                "app.vault.reports.uri=http://127.0.0.1:8300",
                "app.vault.reports.token=reports-test-token")
                .run(context -> {
                    assertThat(context).hasBean("ordersVaultTemplate");
                    assertThat(context).hasBean("reportsVaultTemplate");

                    VaultTemplate orders = context.getBean(
                            "ordersVaultTemplate", VaultTemplate.class);
                    VaultTemplate reports = context.getBean(
                            "reportsVaultTemplate", VaultTemplate.class);

                    assertThat(orders).isNotSameAs(reports);
                });
    }

    @Test
    void missingReportsTokenFailsFast() {
        runner.withPropertyValues(
                "app.vault.orders.uri=http://127.0.0.1:8200",
                "app.vault.orders.token=orders-test-token",
                "app.vault.reports.uri=http://127.0.0.1:8300")
                .run(context -> assertThat(context).hasFailed());
    }
}
~~~

Here `ApplicationContextRunner` loads the configuration with dummy tokens. Because the test makes no network calls, it verifies **bean count, names, and initialization lifecycle**, not that endpoints are listening, TLS works, or policies are valid.

### Testing Service Qualifiers

Another context test should also register `MultiVaultSecretReader` and confirm the service starts with both dependencies. If `@Qualifier` is removed from the constructor, observe that the context fails with an ambiguous bean error when no `@Primary` is present. With live requests, verify each method reads from its intended Vault.

## 12. Integration Testing: Success and Failure Isolation

With two Vault test instances or Testcontainers, design a verification matrix:

| Scenario | What to observe |
| --- | --- |
| Orders client -> Orders Vault -> `secret/orders/app` | Read succeeds using Orders identity |
| Reports client -> Reports Vault -> `secret/reports/app` | Read succeeds using Reports identity |
| Invalid endpoint in Orders property | Startup/request fails clearly; does not fall back to Reports |
| Invalid Reports token | Only Reports path fails; Orders token stays unaffected |
| Reports server temporarily down | Evaluate degraded mode, timeouts, and bounded retries |
| URI contains `/v1/secret` | Bean validation rejects it |
| Missing `ORDERS_VAULT_TOKEN` or `REPORTS_VAULT_TOKEN` | Config fails early; does not create a default root token |
| Same Vault, Orders identity reads Reports secret | **403/permission denied**, proving policy isolation |
| Same Vault, Reports identity reads Orders secret | **403/permission denied** |
| KV v1/v2 mismatch | Path/404/null error; not treated as a valid empty secret |
| Token hits TTL / revoked | Manager handles per auth method/lifecycle without swapping the other client's token |
| HTTPS with wrong CA on one Vault | Only the corresponding client fails TLS; never downgrade to HTTP |
| Two clients with separate sessions/leases | Renew/revoke/rotation never mixes state or credentials |
| App shutdown | Schedulers/sessions/HTTP resources for both clients close cleanly |

To verify policies, **never use a root token**: root tokens typically have broad privileges and invalidate "cross-access must be denied" tests. Create tokens with scoped policies or use each group's workload auth role.

### Subtle Case: Same Secret Name on Different Vaults

If both servers store `secret/config/app` with **different values**, confirm client A receives value A and client B receives value B. Merely checking "non-empty" does not prove endpoints were not swapped. Integration tests should use **distinct, non-sensitive** sample values and assert the exact value from each target.

## 13. Common Errors with Multiple VaultTemplates

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` for `VaultTemplate`/`VaultOperations` | Two beans of the same type; injection lacks qualifier | Add matching `@Qualifier` or design separate wrapper interfaces |
| Service reads the wrong Vault | Wrong qualifier or code fell back to a default bean | Check bean names and test data isolation |
| Reports uses the Orders token | Shared auth/session or miswired property | Keep credentials/sessions independent per identity |
| Missing property error at startup | One of `ORDERS_*`/`REPORTS_*` not supplied | Check process env vars and active profiles |
| HTTP 401/403 | Wrong/expired token or insufficient policy | Verify actual identity and path policies |
| HTTP 404/null | Wrong mount, KV version, secret path, or namespace | Check each target and engine explicitly |
| `SSLHandshakeException` on only one client | That target has a different CA/trust store or hostname | Configure separate TLS settings; never disable validation |
| Timeouts on only one target | That target's network/proxy/Vault node is unhealthy | Monitor per-client SLOs and timeouts |
| Failover breaks one client | Static node endpoint or improper LB/HTTP stack | Use stable DNS/LB and verify HA |
| Revoking Orders token breaks both clients | Likely sharing the wrong token/session | Separate identities and test independent revocation |
| Too many beans/schedulers created at runtime | Unbounded client creation per request/tenant | Use a bounded registry with clear lifecycle |
| Duplicate `vaultTemplate` bean | Mixing manual config with uncontrolled auto-config | Pick one infrastructure source or explicit qualifiers |
| Token rotation has no effect | `TokenAuthentication` holds a stale static token | Use auth/session lifecycle or controlled redeploy |

**Isolate metrics and logs per client.** A Reports-side outage does not imply Orders' endpoint is wrong; logs, metrics, and traces should include a **non-sensitive** client label (such as `orders` or `reports`), while never exposing tokens, SecretIDs, JWTs, or secret contents.

## 14. Operations, Observability, and Safety with Multiple Clients

In production, maintain an ownership and configuration checklist for each client:

| Item | What to decide |
| --- | --- |
| Config source | Where are each target's URI and auth method supplied from? |
| Workload identity | Which Kubernetes/AppRole/cloud identity performs login? |
| Vault policy | Which APIs/paths get `read`, `write`, Transit, or PKI permissions? |
| Token lifecycle | What renews/re-logins, what is max TTL, and when is it revoked? |
| Lease lifecycle | Which dynamic secrets need tracking, and where are credentials updated? |
| HTTP & TLS | Trust store, mTLS, proxy, timeout, and retry settings per client |
| Failure isolation | Should one Vault outage bring down the entire service? |
| Observability | Latency, 4xx/5xx error rates, auth failures, token renewal errors |
| Security logging | Could secrets, tokens, or sensitive details leak accidentally? |

Observe each target independently: request success counts, network/TLS errors, 401/403 counts, login/renewal duration, and failover events. For monitoring, labels like `target=orders` or `target=reports` are useful, but avoid attaching full secret paths if sensitive; never put Vault tokens, PKI private keys, Transit key material, or KV data into metric labels or logs.

**Never create one "super-privileged" identity just to avoid configuring two clients.** A properly isolated two-client design limits blast radius if one workload token is compromised or one subsystem fails.

### Multi-Tenant Apps: Should You Create a VaultTemplate per Request?

Not by default. For dynamic tenants, use a registry keyed by allowlisted/authorized tenant identifiers, cap active client counts, enforce timeouts, and manage resource teardown. User input must never directly supply arbitrary Vault URLs, namespaces, or tokens to open connections. If per-tenant clients are required, explicitly govern **cache keys, lifecycle, policies, and isolation** to prevent cross-tenant token leaks or SSRF from arbitrary endpoints.

## 15. Summary and Practice Questions

A Spring Vault application can maintain **multiple `VaultTemplate` beans**, provided each bean represents a clearly named target or identity. Use `@Qualifier` at injection sites so contexts never mix. With workload authentication and TTL-bound tokens, each identity also needs appropriate session/renewal logic; adding more beans alone does not solve token lifecycle.

Try answering:

1. When should you have two `VaultTemplate` beans, and when is one template sufficient across KV, Transit, and PKI?
2. What happens if two `VaultOperations` beans exist without `@Qualifier`?
3. Why is `@Primary` not always safe in a multi-identity architecture?
4. Do two different policies on the same Vault endpoint still require two separate `ClientAuthentication` instances?
5. If the Reports token is revoked, why should the Orders client's token remain unaffected?
6. For KV v2, should the Orders policy be granted on `secret/orders/*` or `secret/data/orders/*`?
7. Why is testing with a root token insufficient to verify policy isolation?
8. In Spring Vault 4.1, how can `VaultClient` help customize the HTTP client per target?
9. Which two distinct lifecycles do `SessionManager` and `SecretLeaseContainer` manage?
10. Should you instantiate a new `VaultTemplate` on every HTTP request based on a user-supplied URL? Why or why not?
11. Which metrics tell you only Vault Reports is timing out while Vault Orders remains healthy?
12. Why should the same secret name across two Vaults hold different test data to catch swapped endpoints?

**Expected outcome:** you can create **two independent `VaultTemplate` beans**, inject them via `@Qualifier`, verify KV v2 reads against the right targets, and prove cross-access is denied when two identities share a Vault. From this foundation, you can establish proper auth and policy boundaries for Transit encryption, PKI, token/lease management, error handling, observability, and integration testing in **SPRING_VAULT**.

### References

- [Spring Vault Reference: VaultTemplate and VaultOperations](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault Reference: Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault Javadoc: VaultTemplate](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultTemplate.html)
- [Spring Framework: Using @Qualifier](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-qualifiers.html)
- [HashiCorp Vault: KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
