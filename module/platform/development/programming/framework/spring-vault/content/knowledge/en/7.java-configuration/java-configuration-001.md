# Minimal Beans Required to Read a Secret

In the **Java Configuration** chapter of **SPRING_VAULT**, the first goal is for a Java application to call HashiCorp Vault, authenticate, and retrieve a secret value. Before implementing advanced topics such as workload-based authentication, token/lease lifecycle, Transit encryption, or PKI, it is necessary to understand three fundamental components: **VaultEndpoint**, **ClientAuthentication**, and **VaultTemplate**.

This lesson uses Java configuration to explicitly create the beans and read a secret from the **KV Secrets Engine**. The example uses a token from an environment variable so it is easy to run on a development machine; the final section explains what must change when moving to a production environment.

## 1. What Does Reading a Secret Require?

Suppose an order management service needs to read database connection details. Instead of storing the password in source code or putting secret values directly into an application configuration file, the operations team stores them in Vault:

| Component | Example value | Meaning |
| --- | --- | --- |
| Vault address | `http://127.0.0.1:8200` | The host and port the application will connect to |
| Secrets engine | `secret` | Mount name of the KV engine |
| Engine version | `KV v2` | Affects the API path and how secrets are read |
| Secret path | `demo/app` | Path inside the `secret` mount |
| Data fields | `username`, `password` | Keys stored in the secret |
| Authentication method | Token (for this exercise only) | Proof for Vault to identify who the application is |
| Minimum policy | `read` at `secret/data/demo/app` | Permission to read the exact data needed |

Execution flow:

~~~mermaid
flowchart LR
    A["DatabaseSecretReader"] --> B["VaultTemplate"]
    B --> C["VaultEndpoint"]
    B --> D["ClientAuthentication"]
    B --> E["Vault KV v2<br/>secret/data/demo/app"]
    D -. "Authenticates request" .-> E
~~~

- **VaultEndpoint** answers the question: *Which Vault instance to connect to?*
- **ClientAuthentication** answers the question: *How does the application prove its identity?*
- **VaultTemplate** provides the Java operations to send authenticated requests to Vault.
- **VaultKeyValueOperations** is the dedicated API for reading/writing KV secrets. We obtain this object from `VaultTemplate`, so initially **there is no need to declare an extra bean**.

Neither a valid connection nor a valid token alone is enough: Vault also checks the **policy** before returning a secret.

## 2. Preparing Vault and a Sample Secret

### 2.1. Dependency

In a Spring Boot application that already has Spring Context, add the core Spring Vault library to `pom.xml`:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This example assumes the project manages compatible dependency versions via Spring Boot/BOM. If the project does not have a version management mechanism for this library, declare a Spring Vault version compatible with the Spring Framework version in use. You do not need to install Spring Cloud Vault just to manually create a `VaultTemplate`.

The Java code below uses Java 17 or later syntax.

### 2.2. Initializing a Local Vault Instance

You can use a Vault dev server for practice. In one terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

In another terminal, specify the endpoint and token:

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token

vault kv put secret/demo/app username=demo_user password=demo_password
vault kv get secret/demo/app
~~~

For PowerShell, the corresponding commands to set environment variables are:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"
~~~

Run `vault kv put` in the same terminal where you set the environment variables. A dev server typically mounts KV v2 at `secret/`; verify with `vault secrets list -detailed` if your practice environment is configured differently. The sample data and root token here are **for development environments only**, never for production.

A KV v2 secret has logical application data equivalent to:

~~~json
{
  "username": "demo_user",
  "password": "demo_password"
}
~~~

This is the *logical content* inside the secret. When calling the KV v2 HTTP API, Vault wraps this content with version information and metadata.

## 3. Declaring Exactly Three Beans in Java

Create the `VaultJavaConfig.java` class in a package scanned by Spring Boot component scanning:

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
public class VaultJavaConfig {

    // 1. Where requests are sent. VAULT_ADDR has a default value for dev.
    @Bean
    VaultEndpoint vaultEndpoint(
            @Value("${VAULT_ADDR:http://127.0.0.1:8200}") String address) {

        URI uri = URI.create(address);
        String scheme = uri.getScheme();

        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(scheme)
                    && !"https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException("VAULT_ADDR must be a valid HTTP(S) URL");
        }

        int port = uri.getPort() >= 0
                ? uri.getPort()
                : ("https".equalsIgnoreCase(scheme) ? 443 : 80);

        VaultEndpoint endpoint = VaultEndpoint.create(uri.getHost(), port);
        endpoint.setScheme(scheme.toLowerCase(Locale.ROOT));
        return endpoint;
    }

    // 2. Application identity: token supplied via the runtime environment.
    @Bean
    ClientAuthentication clientAuthentication(
            @Value("${VAULT_TOKEN}") String token) {
        return new TokenAuthentication(token);
    }

    // 3. Main API for interacting with Vault.
    @Bean
    VaultTemplate vaultTemplate(
            VaultEndpoint vaultEndpoint,
            ClientAuthentication clientAuthentication) {
        return new VaultTemplate(vaultEndpoint, clientAuthentication);
    }
}
~~~

**Why does each bean exist?**

| Bean | Role | What happens if missing/incorrect? |
| --- | --- | --- |
| `VaultEndpoint` | Holds Vault's host, port, and scheme | Cannot route requests to the right server |
| `ClientAuthentication` | Supplies authentication credentials for requests | Requests may be rejected by Vault due to a missing, invalid, expired, or under-privileged token |
| `VaultTemplate` | Encapsulates the HTTP client and Vault operations | Services have no Spring Vault object to perform secret reads |

The three `@Bean` methods have clear dependency relationships. Spring creates `VaultEndpoint` and `ClientAuthentication`, then passes them into `vaultTemplate(...)`. Business classes do not need to create a new connection on every read.

**Note on the token:** `@Value("${VAULT_TOKEN}")` reads from Spring's configuration/environment. When `VAULT_TOKEN` is not set, the application fails during bean creation instead of silently falling back to a default token. This is the desired behavior for authentication credentials. The token here is a static token for demonstration; it has no built-in mechanism to renew upon expiration.

**Note on the address:** The code handles HTTP(S) URLs such as `http://host:port` or `https://host`. A production Vault should use HTTPS, a trusted TLS certificate, and a reachable internal endpoint; configuring a trust store or custom HTTP client is an additional operational topic.

### Why Is `@Bean VaultKeyValueOperations` Not Needed Yet?

`VaultTemplate` already provides `opsForKeyValue(mountPath, backend)`, which returns an operations object for a KV engine. If only one service reads a secret, obtaining the operations object at call time is sufficient. Exposing `VaultKeyValueOperations` as a separate bean is only useful when multiple services share the same mount and engine version, for example:

~~~java
@Bean
VaultKeyValueOperations applicationKv(VaultTemplate template) {
    return template.opsForKeyValue("secret", KeyValueBackend.KV_2);
}
~~~

This extension requires importing `org.springframework.vault.core.VaultKeyValueOperations` and `org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend`. It is **not part of the three minimal beans**.

## 4. Using `VaultTemplate` to Read a KV v2 Secret

Create the service `DatabaseSecretReader.java`:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseSecretReader {

    private final VaultTemplate vaultTemplate;

    public DatabaseSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public DatabaseCredentials read() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Secret not found at secret/demo/app");
        }

        Map<String, Object> values = response.getData();

        String username = requireText(values, "username");
        String password = requireText(values, "password");

        return new DatabaseCredentials(username, password);
    }

    private static String requireText(Map<String, Object> values, String key) {
        Object value = values.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Secret is missing a valid String field: " + key);
        }
        return text;
    }

    public record DatabaseCredentials(String username, String password) {
    }
}
~~~

Distinguish between the two paths:

- `"secret"` is the **mount path** of the KV engine.
- `"demo/app"` is the **relative path** of the secret inside the mount.

Spring Vault automatically translates the KV v2 operation into the corresponding request, conceptually `GET /v1/secret/data/demo/app`. Therefore, do not prepend `data/` to the `get(...)` argument. With the `VaultKeyValueOperations` API, `response.getData()` gives direct access to the logical `username` and `password` fields.

This code reads the secret and validates the returned structure, though it does not yet use the password to connect to a database. A real application can pass `DatabaseCredentials` to a connection-creating component or update configuration according to an appropriate lifecycle; avoid exposing secret values in logs or HTTP responses.

### Running a Minimal Startup Check

Create a `CommandLineRunner` bean in the Spring Boot application class to verify the service reads successfully:

~~~java
package com.example.vault;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class VaultExampleApplication {

    public static void main(String[] args) {
        SpringApplication.run(VaultExampleApplication.class, args);
    }

    @Bean
    CommandLineRunner checkSecret(DatabaseSecretReader reader) {
        return args -> {
            reader.read();
            System.out.println("Successfully read and validated secret structure from Vault.");
        };
    }
}
~~~

If running this example, you need the appropriate Spring Boot application dependency alongside `spring-vault-core`. Expected output:

~~~text
Successfully read and validated secret structure from Vault.
~~~

Print only the success message; **do not print username, password, token, or the entire `VaultResponse`**. When the secret is missing, the token is invalid, or the connection to Vault is lost, the application throws an error instead of pretending the read succeeded.

## 5. KV v1 vs. KV v2: Choosing the Right API

The same mount name `secret` behaves differently between the two KV versions. Confirm the actual version before writing code.

| Criterion | KV v1 | KV v2 |
| --- | --- | --- |
| API in Spring Vault | `KeyValueBackend.KV_1` | `KeyValueBackend.KV_2` |
| Example HTTP GET | `/v1/secret/demo/app` | `/v1/secret/data/demo/app` |
| Stores secret versions | No | Yes, with metadata |
| Read policy | `path "secret/demo/app"` | `path "secret/data/demo/app"` |
| Java code | `opsForKeyValue("secret", KV_1)` | `opsForKeyValue("secret", KV_2)` |

This is why you should use `opsForKeyValue` rather than calling `vaultTemplate.read("secret/data/demo/app")` directly in the first example. With the lower-level API, the caller must understand the outer wrapper structure of a KV v2 response and can easily confuse `data` with the application data.

KV read operations can return an empty result when the path does not exist, or raise exceptions on communication, permission, or protocol errors. Check for `null` **and** have an appropriate exception-handling strategy at the application boundary.

## 6. Policy: Having a Token Still Requires the Right Permissions

To allow **read-only** access to the KV v2 secret `demo/app`, a minimal HCL policy can look like:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

This policy must be attached to the token or identity used by the application. A service-specific token should only receive minimal permissions; for instance, reading a secret does not require `create`, `update`, `delete`, or `list`.

If using KV v1, the path in the policy changes to `secret/demo/app`. With KV v2, operations such as reading metadata, listing, or viewing version history use different policy paths; this exercise only requires reading the latest value of a single secret, so there is no need to grant permissions for those operations.

## 7. Common Errors and How to Isolate Them

| Symptom | Common cause | Check / resolution |
| --- | --- | --- |
| Spring fails to create bean, missing `VAULT_TOKEN` | Environment variable not provided | Set `VAULT_TOKEN` in the application runtime process; do not hardcode tokens in Git |
| Connection refused or timed out | Wrong address/port, Vault not running, network blocked | Check `VAULT_ADDR`, Vault status, and connectivity from the workload itself |
| TLS handshake / certificate error | Using HTTPS with an untrusted CA chain | Configure certificates and trust store properly; do not disable TLS verification to work around the error |
| Vault returns 403 | Policy missing `read` or wrong KV v2 path | Review the policy attached to the application's identity, especially the `/data/` segment |
| Vault returns 401 / token error | Token invalid, expired, or revoked | Check the login method and token lifecycle; re-issue via the proper process |
| Secret does not exist, returns null or 404 | Wrong mount, path, or KV version | Verify `secret`, `demo/app`, `KV_1`/`KV_2`, and the written data |
| Response received but field missing | Secret data structure changed | Check schema and `username`/`password` key names; handle errors clearly |
| Reads succeed initially but fail later | Static token reached TTL or was revoked | Replace static token with workload authentication and lifecycle-managed session/token |

For example, if running `vault kv get secret/demo/app` succeeds with a root token on a personal machine but the application gets a 403 in the cluster, that does **not** prove the application has permission. You must check the identity and policy matching the application's token or auth role in the cluster.

Avoid printing secret contents in custom stack traces, application audit events, logs, or dashboards. You may record the logical path, error type, and access timestamp at an appropriate level, but never log tokens or passwords.

## 8. From Local Example to Production Application

The three-bean setup above works well for seeing the building blocks of Spring Vault clearly, but a static token is only an exercise choice. When deploying the service to a real workload:

1. **Workload-based authentication.** Choose a mechanism such as Kubernetes auth, AppRole, or your deployment platform's identity so Vault grants permissions based on the actual running identity. Replace `TokenAuthentication` with the appropriate `ClientAuthentication` implementation and configure session/token management.
2. **Least privilege.** Allow only the secrets and APIs actually needed; consider separating roles and policies per application, environment, and namespace.
3. **Protect the transport.** Use HTTPS/TLS, a trusted CA, and appropriate network and timeout settings. Never use a root token, dev token, plaintext HTTP, or demo defaults.
4. **Design the secret lifecycle.** Define when secrets are read, sensible caching, refresh mechanisms when secrets change, and how to react if Vault is temporarily unavailable. Do not assume a single read at startup will automatically pick up future changes.
5. **Monitoring and integration testing.** Test successful reads, 403 policy denials, missing secrets, Vault unavailability, and expired tokens in a test environment with a real Vault or test container. Measure only latency, error rates, and system health; never expose secret data.

**Distinguish two lifecycles:** Static KV secrets usually do not create a new lease per read; whereas the *token used to call Vault* has a TTL and can be revoked. Dynamic secrets, PKI certificates, or Transit operations have their own semantics and APIs. Once you master `VaultTemplate` and basic authentication, you can expand to token/lease management, Transit, and PKI without conflating them with the KV read flow.

## 9. Self-Check After the Lesson

Make sure you can answer the following questions before moving to the next lesson:

- Why does a service only need `VaultTemplate` injected, while `VaultEndpoint` and `ClientAuthentication` are managed by Spring in the configuration class?
- With a KV v2 mount named `secret` and secret path `demo/app`, what value does the Java code pass to `get(...)`? What path must the `read` policy point to?
- If the CLI can read using a root token but the application receives a 403, whose permissions and identity should you inspect?
- Why should you not hardcode a static token in source code, and why might a token that is valid today become invalid after its TTL expires?

Completing this exercise means your application creates the three beans, correctly reads `username` and `password` from KV v2, and reports success without leaking secrets. That is the direct foundation for the upcoming Spring Vault lessons on authentication, authorization, credential lifecycles, and integrating Vault into Java applications.
