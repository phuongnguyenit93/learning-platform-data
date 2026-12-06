# Configuring VaultEndpoint by Environment

In the **SPRING_VAULT** module, Java applications connect to HashiCorp Vault via `VaultTemplate` to read KV secrets, perform Transit encryption, work with PKI, and call token/lease APIs. Before any of those operations, the application must know **which Vault instance to send requests to**. In the **Java Configuration** chapter, the `VaultEndpoint` object represents this choice.

This lesson guides you through configuring a Spring Boot application to run across three environments—**local, staging, and production**—without modifying source code when switching Vault addresses. The focus is on externalized configuration, URI validation, TLS, and proper connection topology when deploying with containers or Vault HA. At the end, there is an example using `VaultTemplate` to read a KV v2 secret and a common-errors troubleshooting table.

## 1. What VaultEndpoint Is and Is Not

`VaultEndpoint` belongs to `org.springframework.vault.client` and holds the basic parts of the server address: **scheme**, **host**, and **port**.

~~~text
https://vault.staging.example.internal:8200
  │                 │                 │
scheme            host               port
~~~

Java example creating an endpoint:

~~~java
VaultEndpoint endpoint =
        VaultEndpoint.create("vault.staging.example.internal", 8200);
endpoint.setScheme("https");
~~~

For a Vault dev server running directly on a developer machine:

~~~java
VaultEndpoint endpoint = VaultEndpoint.create("127.0.0.1", 8200);
endpoint.setScheme("http");
~~~

**The endpoint does not contain a token, policy, KV mount, or secret name.** Those details are the responsibility of other components.

~~~mermaid
flowchart LR
    A["VAULT_ADDR<br/>environment config"] --> B["VaultEndpoint"]
    C["ClientAuthentication<br/>application identity"] --> D["VaultTemplate"]
    B --> D
    D --> E["Vault HTTP API"]
    E --> F["KV / Transit / PKI"]
~~~

Specifically, distinguish between:

| Concept | Example | Role |
| --- | --- | --- |
| Vault base URL | `https://vault.example.internal:8200` | Address of `VaultEndpoint` |
| API prefix | `/v1` | HTTP API prefix handled by the client |
| Secrets engine mount | `secret` | KV mount name |
| Secret path | `demo/app` | Secret inside the mount |
| KV v2 HTTP path | `/v1/secret/data/demo/app` | Actual KV v2 read request path |

Do not include `/v1` or `/secret/data/demo/app` in `VAULT_ADDR`. `VaultEndpoint` must point to the **base URL**, while Spring Vault constructs the API path when invoking the corresponding operation.

## 2. Why Endpoints Must Differ by Environment

In practice, the same build artifact often runs in places with different DNS, network policies, and Vault clusters:

| Environment | Illustrative `VAULT_ADDR` | Key requirements |
| --- | --- | --- |
| Local | `http://127.0.0.1:8200` | Dev server or test Vault; HTTP only for local practice |
| Staging | `https://vault.staging.example.internal:8200` | TLS enabled, staging network config and identity |
| Production | `https://vault.prod.example.internal:8200` | Trusted TLS, stable endpoint, least-privilege policies |

Hostnames under `example.internal` are **examples only**, not live Vault addresses you can use out of the box.

Do not hardcode URLs in Java and edit them on every deploy. Externalized configuration enables:
- Using the same Java artifact across environments.
- Avoiding dangerous `localhost` defaults in production.
- Specifying the Vault address independently of tokens, workload identity, and policies.
- Easily switching to a Service DNS name or load balancer when operating Vault HA.

**Changing the endpoint does not mean you have changed the identity or policy.** The application still needs an authentication method, read permissions, and the secret to exist in that environment's Vault.

## 3. Configuring Spring Boot with Profiles and Environment Variables

The example uses Spring Boot, Java 17 or later, and the `spring-vault-core` dependency:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This `pom.xml` snippet assumes the project already manages a compatible Spring Vault version via dependency management/BOM. If not, declare a version compatible with your project's Spring Framework version.

### 3.1. Shared Configuration: Requiring VAULT_ADDR

In `src/main/resources/application.yml`:

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR}
~~~

`app.vault.uri` is a **custom property defined by this exercise**. The `${VAULT_ADDR}` expression reads the environment variable supplied to the Java process; Spring Vault does not inherently require the `app.vault.uri` property.

In staging/production, if `VAULT_ADDR` is absent, resolving `app.vault.uri` will fail. This catches configuration errors early during startup.

### 3.2. Local Profile: A Scoped Fallback

In `src/main/resources/application-local.yml`:

~~~yaml
app:
  vault:
    uri: ${VAULT_ADDR:http://127.0.0.1:8200}
~~~

When the `local` profile is active, the application can fall back to the dev server at `http://127.0.0.1:8200` if `VAULT_ADDR` is not set. When the environment variable is present, it still takes precedence in the placeholder.

Bash example:

~~~bash
export SPRING_PROFILES_ACTIVE=local
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token
~~~

PowerShell example:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
~~~

`VAULT_TOKEN` is only for the static-token authentication code in the next section. This demo token is **never for production**.

### 3.3. Staging and Production: Mandatory Configuration

Sample deployment values for staging:

~~~text
SPRING_PROFILES_ACTIVE=staging
VAULT_ADDR=https://vault.staging.example.internal:8200
~~~

And for production:

~~~text
SPRING_PROFILES_ACTIVE=prod
VAULT_ADDR=https://vault.prod.example.internal:8200
~~~

Provide `VAULT_ADDR` from your Kubernetes Deployment, container runtime, deployment platform, or managed configuration source. Never write tokens, AppRole SecretIDs, or secret credentials into YAML files in Git.

When both `application.yml` and `application-local.yml` exist, the local profile file can override shared properties. Other Spring Boot configuration sources with higher precedence—such as certain command-line properties—can also override the effective value. Therefore, when diagnosing issues, inspect the **effective value received by the Java process**, not just a single YAML file in the repository.

## 4. Explicitly Building VaultEndpoint from a URI

One way to configure Spring Vault is to extend `AbstractVaultConfiguration`. The base class provides the infrastructure, including `VaultTemplate`; the application must implement `vaultEndpoint()` and `clientAuthentication()`.

Create `AppVaultConfiguration.java`:

~~~java
package com.example.vault;

import java.net.URI;
import java.util.Arrays;
import java.util.Locale;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class AppVaultConfiguration extends AbstractVaultConfiguration {

    private final Environment environment;

    public AppVaultConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Override
    public VaultEndpoint vaultEndpoint() {
        String raw = environment.getRequiredProperty("app.vault.uri");
        URI uri = URI.create(raw.trim());

        String scheme = uri.getScheme();
        String host = uri.getHost();

        if (host == null || scheme == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException(
                    "app.vault.uri must be in the form http(s)://host[:port]");
        }

        String path = uri.getRawPath();
        if (uri.getRawUserInfo() != null
                || (path != null && !path.isEmpty() && !"/".equals(path))
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "app.vault.uri must contain only scheme, host, and port");
        }

        boolean local = Arrays.asList(
                environment.getActiveProfiles()).contains("local");

        // Restrict HTTP to the local profile for this exercise.
        if (!local && !"https".equalsIgnoreCase(scheme)) {
            throw new IllegalArgumentException(
                    "Vault endpoint outside local must use HTTPS");
        }

        int port = uri.getPort();
        if (port == -1) {
            port = "https".equalsIgnoreCase(scheme) ? 443 : 80;
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException(
                    "Vault port must be in the range 1..65535");
        }

        VaultEndpoint endpoint = VaultEndpoint.create(host, port);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));
        return endpoint;
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        // Learning-only option; replace with workload auth in production.
        String token = environment.getRequiredProperty("VAULT_TOKEN");
        if (token.isBlank()) {
            throw new IllegalArgumentException(
                    "VAULT_TOKEN must not be blank");
        }
        return new TokenAuthentication(token);
    }
}
~~~

**Key points to note:**

1. `getRequiredProperty("app.vault.uri")` requires a configured value; missing environment variables in staging/prod will fail fast.
2. `URI.create(...)` parses the URL and exposes structural errors. Only `http` or `https` schemes, a valid host, and no userinfo, query, fragment, or API path are accepted.
3. HTTP is only allowed when the active profiles include `local`. This is an additional guard in the example; the runtime environment must still have the right profile configured.
4. If the URL omits a port, the code defaults to standard port `80` for HTTP or `443` for HTTPS. Vault servers typically listen on `8200`, so **explicitly specify `:8200`** if that is the actual port; `443` applies when a reverse proxy/ingress serves that port.
5. `clientAuthentication()` returns `TokenAuthentication` for ease of learning; static tokens do not auto-renew when their TTL expires. When using Kubernetes auth, AppRole, or workload identity, replace the authentication strategy and token/session management accordingly.
6. Because `AbstractVaultConfiguration` already provides the infrastructure configuration, there is no need to register an additional `VaultTemplate` bean in this example.

If the application also enables Spring Cloud Vault or another manual Vault configuration, check for duplicate bean/infrastructure registrations before using this class.

**Distinguishing scope:** URI validation only confirms the address structure; it does not guarantee DNS resolves, TLS is trusted, Vault is running, or the token has sufficient permissions. Those must be verified by making an actual connection.

## 5. Practice: Reading a KV v2 Secret to Verify the Endpoint

A syntactically valid endpoint can still point to the wrong Vault. Use a controlled secret read to verify the path from the application to Vault.

### 5.1. Preparing Local Dev Vault

First terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

Second terminal (with environment variables set as in section 3):

~~~bash
vault kv put secret/demo/app username=demo_user
vault kv get secret/demo/app
~~~

Assume the dev server has a KV v2 mount at `secret`. You can verify with `vault secrets list -detailed`. The dev server and root token in the example are **for local use only**, never for real deployment.

### 5.2. Injecting VaultTemplate to Read

Create `VaultConnectionCheck.java`:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultConnectionCheck {

    private final VaultTemplate vaultTemplate;

    public VaultConnectionCheck(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public boolean canReadSampleSecret() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get("username") instanceof String name
                && !name.isBlank();
    }
}
~~~

The configuration creates the connection infrastructure, while the service injects `VaultTemplate` to perform business work. In the code above, `"secret"` is the KV mount and `"demo/app"` is the **relative** secret path. Spring Vault handles the KV v2-specific HTTP path automatically, equivalent to `GET /v1/secret/data/demo/app`. Do not prepend `data/` in `get(...)`.

If you want to verify at startup, you can add the following bean method **inside the `@SpringBootApplication` class**:

~~~java
@Bean
CommandLineRunner verifyVault(VaultConnectionCheck check) {
    return args -> {
        if (!check.canReadSampleSecret()) {
            throw new IllegalStateException(
                    "Unable to read sample secret from Vault");
        }
        System.out.println("Connected to Vault and read KV v2 secret successfully");
    };
}
~~~

The snippet requires importing `org.springframework.boot.CommandLineRunner` and `org.springframework.context.annotation.Bean`. Never log tokens, `VaultResponse`, or secret contents. Making a failed read halt startup is a choice for this demo, not a mandatory rule for all production services.

## 6. Switching Environments: Endpoint, Identity, and Policy Are Three Separate Concerns

Suppose a service in production accesses KV v2 mount `secret`, path `demo/app`. The service's token must have an appropriate policy, such as:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

A read on KV v1 uses a different path format. Hence, HTTP 403 can occur even when `VAULT_ADDR` is right, DNS works, and the token has not expired.

| Component | Example | What must be configured |
| --- | --- | --- |
| Endpoint | `https://vault.prod.example.internal:8200` | `VAULT_ADDR`, DNS, network, TLS |
| Authentication | Token or workload login mechanism | `ClientAuthentication`, Vault auth role, session |
| Authorization | `read` at `secret/data/demo/app` | Policy attached to the right identity/token |
| Data | KV v2 at mount `secret` | Secrets engine, path, and data present |
| Token/lease lifecycle | TTL, renew, revoke | Token and dynamic secret lifecycle management if applicable |

A token from staging generally **cannot be used as-is** against a production Vault. Even with the same KV mount name, secrets in each environment may have different contents or not exist. Future Transit encryption and PKI APIs have their own paths/policies while reusing the established endpoint and connection setup.

## 7. TLS, Containers, and Vault HA

### 7.1. HTTPS Requires Valid Certificates

In staging and production, use HTTPS and fully validate the certificate of Vault or the load balancer in front of Vault. Check:
- Whether the certificate chain/CA is trusted by the JVM or HTTP client.
- Whether the hostname in `VAULT_ADDR` matches a Subject Alternative Name (SAN) on the certificate.
- Whether the certificate is still valid and the network permits connections to the chosen port.
- Whether timeouts, proxies, or mTLS are properly configured on the HTTP client.

`VaultEndpoint` does not configure a CA trust store, client certificate, or private key itself. For an internal CA, configure the trust store/JVM or HTTP client according to the library in use. Never disable hostname verification or downgrade to HTTP just to bypass a PKIX error.

### 7.2. localhost Inside Docker/Kubernetes

`127.0.0.1` inside a container usually refers to **that container itself**. If Vault runs in another service, `http://127.0.0.1:8200` will not reach that service.

Example addresses by runtime setup:

| Where Java runs | Address to consider | Condition |
| --- | --- | --- |
| Java and Vault on the same local host | `http://127.0.0.1:8200` | Local Vault dev server is running |
| Docker Compose with service `vault` | `http://vault:8200` | Same Docker network; HTTP only for suitable labs |
| Kubernetes | `https://vault.vault.svc.cluster.local:8200` | Service named `vault` in namespace `vault` with valid certificate |
| Production HA | `https://vault.prod.example.internal:8200` | Managed DNS/load balancer routing to the Vault cluster |

The addresses in this table are illustrative and are not guaranteed to exist in your infrastructure.

### 7.3. Stable Endpoint for Vault HA

When running Vault HA, you should generally point `VAULT_ADDR` to a **stable** DNS name, Service, ingress, or load balancer rather than the fixed IP of the active node. Vault handles requests based on node state and topology; load balancers, health-check paths, and HTTP clients must be designed to handle failover.

Do not assume changing `VAULT_ADDR` on the host will update an already-running `VaultTemplate` immediately: this example builds configuration at startup. Applying a new endpoint normally requires a restart/redeploy or building a dedicated refresh/discovery mechanism.

If using Vault Enterprise namespaces, the namespace is also configured independently of the root URL; do not append the namespace name onto the base URL path.

## 8. Troubleshooting Errors from Endpoint to Secret

| Symptom | Where to check | Resolution |
| --- | --- | --- |
| Cannot resolve `VAULT_ADDR` | Spring config sources | Supply variable to the right process; check active profiles |
| URI has `/v1` path or lacks scheme | `app.vault.uri` | Change to base URL `http(s)://host[:port]` |
| HTTP rejected outside local | Guard in `vaultEndpoint()` | Supply an HTTPS URL with a valid CA |
| `UnknownHostException` | DNS | Check name resolution inside the exact container/pod |
| Connection refused or timed out | Port, routing, firewall, Vault listener | Check the service and network path between workload and Vault |
| `SSLHandshakeException` / PKIX | TLS/CA/hostname | Configure proper trust; do not disable TLS verification |
| HTTP 401 or invalid token | Authentication/session | Check login credentials, TTL, and revocation |
| HTTP 403 | Policy | Check permissions on the actual identity, especially `secret/data/...` for KV v2 |
| HTTP 404 or empty response | Mount/path/engine version | Check mount, `KV_1`/`KV_2`, and secret path |
| Vault sealed or unavailable | Vault state | Check health/readiness and cluster operations |
| Starts failing right after deploy | Profile/env/TLS/identity differs from old environment | Compare the new deployment's effective config |

Running `vault status` helps verify that Vault is up, but it does not prove the application's identity is authorized to read secrets. Similarly, reading via CLI with a root token does not replace testing with the service's real token or role.

For transient connection errors, you can design client-layer timeouts and retries with backoff. Infinite retries will not fix a malformed URI or a 403 policy error, and can hang startup unnecessarily.

## 9. Integration Testing and Observability Scenarios

With the configuration class above, recommended scenarios to verify include:

| Scenario | Expected outcome |
| --- | --- |
| `local` profile without `VAULT_ADDR` | Uses fallback `http://127.0.0.1:8200` |
| Local with an explicit `VAULT_ADDR` | Uses the environment variable value |
| Staging missing `VAULT_ADDR` | Reports a configuration error during initialization |
| Staging using HTTP | Guard rejects it before calling Vault |
| URI containing `/v1/secret` or query | Validation rejects it |
| HTTPS with untrusted CA | Fails with accurate TLS error; does not skip certificate checks |
| Right endpoint, wrong KV v2 policy | Fails with 403 permission error; does not return a fake secret |
| Right endpoint, token, policy, and secret | `VaultTemplate` reads KV v2 data successfully |
| Deployed in container with wrong localhost | Network error; fix with proper Service/DNS |
| HA node switch / failover | Evaluate reconnection per network/client design |

Use a real Vault test instance or Testcontainers for integration tests; mocking `VaultTemplate` only tests service logic and does not prove DNS, TLS, authentication, or policies work in practice.

Observability should cover latency, network/TLS errors, HTTP 4xx/5xx breakdowns, client status, and authentication failures. Never put tokens, PKI private keys, KV values, or secret data in logs, traces, or metric labels.

## 10. Practice Questions

1. Does `VaultEndpoint` contain the path `secret/data/demo/app`? Why or why not?
2. When using `application.yml` and `application-local.yml` as in the example, which environment is allowed to use the HTTP fallback?
3. Why might code using HTTPS still encounter a TLS handshake error?
4. Why does `127.0.0.1` work on a laptop yet not necessarily work inside Kubernetes?
5. If `VAULT_ADDR` is right but KV v2 returns 403, what should you inspect next?
6. Why should a Vault HA cluster usually be accessed through a stable endpoint instead of a single node's IP?
7. When a token's TTL expires, will changing `VaultEndpoint` fix the authentication error?

**Expected outcome:** the same Java build can accept endpoints from its deployment environment, restrict HTTP fallback to local labs, validate URIs and HTTPS in staging/production, and read a KV v2 secret via `VaultTemplate` with the proper identity and policy. That is the configuration foundation for practicing workload authentication, token/lease lifecycles, Transit, PKI, error handling, and observability in Spring Vault.
