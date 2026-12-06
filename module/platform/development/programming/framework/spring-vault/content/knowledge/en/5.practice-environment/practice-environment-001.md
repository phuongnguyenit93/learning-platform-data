# Organizing a Local Vault Environment for Learning

## 1. Objectives and Scope

Spring Vault is a library that helps Java applications interact with HashiCorp Vault through APIs such as **VaultTemplate**: reading and writing secrets, authenticating, using secrets engines, and managing Vault sessions. To study systematically, you need an environment that can be recreated quickly, allows observing access permissions, and lets you intentionally trigger errors without affecting real infrastructure.

After this lesson, you will be able to:

- Run a local Vault instance using Docker Compose and understand the limitations of **dev mode**.
- Organize directories, access addresses, policies, and test data in a reproducible way.
- Create a KV secrets engine version 2, write mock secrets, and grant least-privilege read access to the application.
- Practice authenticating with short-lived tokens and **AppRole** as a simplified simulation of workload authentication.
- Connect a Java application to Vault using **VaultTemplate**, verify KV v2 paths, and distinguish common errors.
- Prepare extensions to practice **Transit encryption**, **PKI**, token/lease lifecycles, observability, and integration testing.

**Safety scope:** This is a lab running on a personal machine using only mock data and trial tokens. The examples intentionally use HTTP, a fixed root token, and Vault dev mode for ease of learning; do not use this configuration for production, shared machines, or Vault instances containing real data.

## 2. Environment Diagram and Conventions

~~~mermaid
flowchart LR
    Java["Java Application<br/>Spring Vault / VaultTemplate"] -->|"HTTP localhost:8200<br/>token or AppRole"| V["Vault dev<br/>Docker container"]
    CLI["Vault CLI / Browser"] --> V
    V --> Auth["auth/token<br/>auth/approle"]
    V --> KV["lab-kv/<br/>KV v2"]
    V --> Transit["lab-transit/<br/>Transit"]
    V --> PKI["lab-pki/<br/>PKI"]
~~~

Conventions used throughout the lesson:

| Component | Lab value | Purpose |
| --- | --- | --- |
| Host address | http://127.0.0.1:8200 | Expose Vault only on the learning machine's loopback |
| Container/service | vault | Run Vault and use the CLI directly inside the container |
| Dev root token | dev-root-only | For the lab administrator only |
| KV v2 mount | lab-kv/ | Static secrets for Java practice exercises |
| Transit mount | lab-transit/ | Encryption/decryption without the application holding keys |
| PKI mount | lab-pki/ | Issue test certificates |
| AppRole | spring-lab | Simulate the application's workload identity |
| Policy | spring-lab | Grant read access to only the required secret |

The permission flow should have two separate roles: **the lab administrator** uses the root token to configure auth, mounts, and policies; **the Java application** uses a token attached to a restricted policy or AppRole. If you use the root token in code, permission-testing exercises lose their purpose.

One way to organize the lab directory independently from the application source code:

~~~text
vault-lab/
├── compose.yaml
├── policies/
│   └── spring-lab.hcl
└── notes/                 # Record commands and expectations, DO NOT store real secrets/tokens
~~~

The files above are suggestions for learners to create on their own while practicing. Do not commit tokens, role secret IDs, private keys, or secret values to Git.

## 3. Starting Vault Dev with Docker Compose

### 3.1. Prerequisites

You need Docker Engine/Docker Desktop and Docker Compose v2 (the **docker compose** command), an available port 8200, Java, and a build tool suitable for a Spring project. You can use a Vault CLI installed on the host, but this lesson prefers invoking the CLI **inside the container** so it does not depend on installation steps on Windows, macOS, or Linux.

In the **vault-lab** directory, create **compose.yaml**:

~~~yaml
services:
  vault:
    image: hashicorp/vault:1.19.0
    cap_add:
      - IPC_LOCK
    command: server -dev -dev-listen-address=0.0.0.0:8200
    environment:
      VAULT_DEV_ROOT_TOKEN_ID: dev-root-only
      VAULT_ADDR: http://127.0.0.1:8200
      VAULT_TOKEN: dev-root-only
    ports:
      - "127.0.0.1:8200:8200"
    restart: "no"
~~~

The image version is pinned so repeated practice runs use the same baseline. When changing the Vault version, review CLI/API changes and document the new version in the lab notes. **VAULT_TOKEN** set in the container only helps run administrative commands in the examples; the Java application on the host must use its own credentials.

Start the container and verify its status:

~~~bash
docker compose up -d
docker compose ps
docker compose exec -T vault vault status
curl -i http://127.0.0.1:8200/v1/sys/health
~~~

Expected result: Vault has **Initialized = true**, **Sealed = false**; the active node health endpoint returns **HTTP 200**. Visit **http://127.0.0.1:8200/ui** if you want to inspect the Vault admin UI (sign in with the lab's dev root token).

If **curl** is not installed on the host, you can use **vault status** inside the container alone. Check startup errors with the following command:

~~~bash
docker compose logs --tail=100 vault
~~~

**Dev mode is ephemeral:** Vault auto-initializes, auto-unseals, uses in-memory storage, and has a specified root token. Restarting the process or container can wipe all created mounts, policies, tokens, and secrets. This makes it convenient for resetting practice exercises, but unsuitable for learning persistent backup/restore or real-world init/unseal procedures.

## 4. Initializing KV v2 and Test Data

In Vault, a **mount path** is the name where a secrets engine is mounted; the **secret path** is the path inside that engine. Create a dedicated mount for the lab to avoid confusion with the **secret/** mount that may already exist in dev mode.

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv kv-v2
docker compose exec -T vault vault secrets list -detailed
docker compose exec -T vault vault kv put -mount=lab-kv app/config username=student password=demo-only
docker compose exec -T vault vault kv get -mount=lab-kv app/config
docker compose exec -T vault vault kv metadata get -mount=lab-kv app/config
~~~

With KV v2, the CLI command **vault kv get -mount=lab-kv app/config** corresponds to the read API **GET /v1/lab-kv/data/app/config**. Distinguishing these two paths is critical when writing a Vault policy: a policy for KV v2 data must include the **data/** segment, whereas metadata listing operations use **metadata/**.

Try updating the secret to observe versioning:

~~~bash
docker compose exec -T vault vault kv put -mount=lab-kv app/config username=student password=demo-changed
docker compose exec -T vault vault kv get -mount=lab-kv -version=1 app/config
docker compose exec -T vault vault kv get -mount=lab-kv -version=2 app/config
~~~

**Verification:** The two versions have different **password** values; each **kv put** in KV v2 creates a new version. This secret is static configuration and **does not have a dynamic lease** issued automatically upon reading. TTLs/leases are commonly seen on tokens, dynamic secrets, and certain certificate-issuing APIs, and should not be conflated with KV v2 versions.

### 4.1. Least-Privilege Policy for the Application

Create **policies/spring-lab.hcl**:

~~~hcl
path "lab-kv/data/app/config" {
  capabilities = ["read"]
}
~~~

Load the policy from the **vault-lab** directory:

~~~bash
docker compose cp policies/spring-lab.hcl vault:/tmp/spring-lab.hcl
docker compose exec -T vault vault policy write spring-lab /tmp/spring-lab.hcl
docker compose exec -T vault vault policy read spring-lab
~~~

The policy above does **not** allow the application to update, delete, or list all secrets. If an exercise requires listing names under **app/**, consider adding **list** on **lab-kv/metadata/app/**; the **list** capability is different from **read**, and should not be granted when only reading a specific configuration is needed.

### 4.2. Trying a Short-Lived Token Before Using AppRole

Create a token with the **spring-lab** policy, set to expire after 30 minutes:

~~~bash
docker compose exec -T vault vault token create -policy=spring-lab -ttl=30m -field=token
~~~

The command prints the new token. Only use this token in the application's shell or test runner; do not copy it into source files, screenshots, or logs. On **PowerShell**:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "<newly-created-app-token>"
~~~

On **bash/zsh**:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="<newly-created-app-token>"
~~~

If the Vault CLI is installed on the host, with the application token in environment variables, you can test:

~~~bash
vault kv get -mount=lab-kv app/config
vault kv put -mount=lab-kv app/config username=forbidden
~~~

The read command should succeed, while the write command must be denied (**403 permission denied**). If the write command still succeeds, you are usually using the root token by mistake or have assigned an overly broad policy.

## 5. Simulating Workload Authentication with AppRole

In real deployment environments, a workload's identity can be authenticated via Kubernetes, IAM, or an infrastructure-appropriate mechanism. On a personal machine, **AppRole** helps demonstrate the concept: the application provides a **role_id** and **secret_id** to obtain a short-lived **client token**; actual access permissions are still governed by the policies attached to the token.

Create the auth method and role using the admin CLI inside the container:

~~~bash
docker compose exec -T vault vault auth enable approle
docker compose exec -T vault vault write auth/approle/role/spring-lab token_policies=spring-lab token_ttl=15m token_max_ttl=1h secret_id_ttl=30m secret_id_num_uses=1
docker compose exec -T vault vault read -field=role_id auth/approle/role/spring-lab/role-id
docker compose exec -T vault vault write -f -field=secret_id auth/approle/role/spring-lab/secret-id
~~~

The last two commands output **role_id** and **secret_id** to pass into the application runtime environment; do not store those values alongside source code. The secret ID in this example can only be used **once** and expires after at most 30 minutes. When you need to log in again, generate a new secret ID; to learn real secret rotation and distribution mechanisms, a separate issuance workflow is needed instead of hardcoding a secret ID in configuration.

A flow to understand:

1. The administrator delivers `role_id` and `secret_id` through an appropriate channel.
2. The application calls **auth/approle/login** to obtain a client token.
3. Vault attaches the **spring-lab** policy to the token; the application reads **lab-kv/data/app/config**.
4. When the token expires, is revoked, or exceeds **max_ttl**, the session is no longer valid; the client must log in/obtain a new token according to client configuration.

The values **token_ttl**, **token_max_ttl**, **secret_id_ttl**, and **secret_id_num_uses** control different lifecycles. A token can be renewed **only when issued as renewable, within its time limits, and permitted by policy**; a secret ID is not a token and is not renewed in the same way.

## 6. Connecting Java with VaultTemplate

For Spring projects managing versions through a BOM, declare the **org.springframework.vault:spring-vault-core** dependency with a compatible version; projects without a BOM must specify the version explicitly. Gradle example when the version is already managed:

~~~kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
}
~~~

Here is a standalone smoke-test program using the restricted token from section 4.2:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class VaultSmokeTest {
    public static void main(String[] args) {
        String token = System.getenv("VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("VAULT_TOKEN is not configured");
        }

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create("http://127.0.0.1:8200"));
        VaultTemplate vault = new VaultTemplate(
                endpoint, new TokenAuthentication(token));

        Versioned<Map<String, Object>> result = vault
                .opsForVersionedKeyValue("lab-kv")
                .get("app/config");

        if (result == null || result.getData() == null) {
            throw new IllegalStateException("app/config not found");
        }
        // Only print field names, do not print secret values.
        System.out.println("Successfully read KV v2: " + result.getData().keySet());
    }
}
~~~

**Expected result:** The program prints the field names **username** and **password**, without outputting their values. If you receive **403**, check the token/policy; if **404** or **null**, check the mount, path, secret version, and whether the correct KV v2 operation is being used.

When switching to AppRole, replace **TokenAuthentication** with **AppRoleAuthentication** or the corresponding Spring Vault configuration, and provide `role_id`/`secret_id` from the runtime environment. For long-running applications, consider a **SessionManager** that supports renewal/re-login and handles revoked tokens; the direct token example above only verifies connectivity and does not handle the full authentication lifecycle on its own.

Do not confuse **VaultTemplate** (runtime API access) with **Spring Cloud Vault**'s mechanism for loading properties into the Spring Environment. They can complement each other, but they are two integration approaches with different lifecycles and configuration points.

## 7. Extending the Lab for Transit and PKI

Subsequent exercises can reuse the same Vault instance while separating mounts, policies, and data names so permissions remain clear to observe.

### 7.1. Transit: Encryption Without the Application Holding Keys

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-transit transit
docker compose exec -T vault vault write -f lab-transit/keys/orders
docker compose exec -T vault vault write lab-transit/encrypt/orders plaintext=c2VjcmV0
~~~

The string **c2VjcmV0** is the Base64 encoding of the test word **secret**. The last command returns a **ciphertext** formatted roughly like **vault:v1:...**; pass that ciphertext to **lab-transit/decrypt/orders**, then Base64-decode the result to verify the plaintext. Encryption/decryption uses the Transit API; keys are managed inside Vault and never exported to the application.

The workload policy must be **intentionally** extended if you want to use Transit:

~~~hcl
path "lab-transit/encrypt/orders" {
  capabilities = ["update"]
}

path "lab-transit/decrypt/orders" {
  capabilities = ["update"]
}
~~~

Only grant **encrypt** to jobs that need to write protected data, and only grant **decrypt** to jobs that genuinely need to read data back. Do not grant both to every workload by default. This HCL snippet is a **supplementary example** for exercise-specific policies; it does not take effect automatically just by reading the documentation.

### 7.2. PKI: Issuing Test Certificates

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-pki pki
docker compose exec -T vault vault secrets tune -max-lease-ttl=8760h lab-pki
docker compose exec -T vault vault write -field=certificate lab-pki/root/generate/internal common_name=lab.internal ttl=8760h
docker compose exec -T vault vault write lab-pki/roles/lab-server allowed_domains=lab.internal allow_subdomains=true max_ttl=72h
docker compose exec -T vault vault write lab-pki/issue/lab-server common_name=api.lab.internal ttl=1h
~~~

Vault returns the certificate, private key, and related metadata for the issuance request. **Do not log the private key or commit it to a repository**. This is a self-signed CA dedicated to the lab; clients will not trust this CA unless the trust store is configured. The issuing role needs a policy on **lab-pki/issue/lab-server** with the **update** capability and should not be indiscriminately granted to a KV-read-only role.

Lifecycle note: **A certificate's TTL does not mean you can renew an already issued certificate with `vault lease renew`**. Usually a new certificate must be issued and a replacement mechanism deployed before the old certificate expires. Study revocation/CRL and CA administration separately when diving deeper into PKI.

## 8. Observing Lifecycles, Errors, and Testing

### 8.1. Practicing Token and Lease Observation

In a shell using the **application token**, if the Vault CLI is installed on the host:

~~~bash
vault token lookup
vault token renew
~~~

**vault token lookup** lets you inspect TTL, renewability, policies, and token creation time. **vault token renew** may fail if the token is non-renewable, exceeds its renewal limit, or has already expired; that is a meaningful result to analyze. An administrator can revoke a token using **vault token revoke** for the target token. For secrets engines that issue **dynamic secrets with a `lease_id`**, use **vault lease lookup** and **vault lease revoke** to study lease lifecycles; static KV v2 secrets do not create such a `lease_id`.

In Spring Vault, log/record metrics for **operation type**, **logical path**, **HTTP status code**, **processing duration**, and **correlation ID**; do not log tokens, secret IDs, plaintext, sensitive ciphertext, or private keys. On the Vault server side, you can use the health API, telemetry, and audit devices in a deeper lab; audit logs also require access protection and retention management.

### 8.2. Fault Matrix to Intentionally Trigger

| Experiment | How to trigger the fault | Expected symptom | Investigation direction |
| --- | --- | --- | --- |
| Unable to connect | Stop the container then run the app | Connection refused/timeout | Docker, port 8200, host address |
| Invalid token | Configure an invalid or revoked token | Usually HTTP 403 | Auth method, TTL, active token |
| Missing policy | Use a read-only token to write KV | HTTP 403 permission denied | Capabilities and exact API path with **data/** |
| KV v1/v2 mismatch | Call an endpoint without **data/** | Possibly HTTP 404/405 or empty data | Mount type and client API |
| Secret does not exist | Read a path that has not been created | HTTP 404 or empty result depending on API/client | Mount, key, version, deletion state |
| AppRole secret ID already used | Log in again with a single-use secret ID | Login denied | **secret_id_num_uses**, TTL, and rotation workflow |
| Vault sealed/uninitialized | Can only be tested in non-dev mode | Health does not return 200, operations fail | **vault status**, init/unseal procedure |

The codes/exceptions thrown by the client may vary by Spring Vault version, Vault version, and scenario; rely on the HTTP status and actual error message rather than hardcoding a single exception class name for every case.

### 8.3. Integration Testing Checklist

When automation is possible, use **Testcontainers VaultContainer** (or a dedicated dev Vault container for tests) to create a **fresh environment per suite**, then bootstrap mounts/policies/secrets before constructing **VaultTemplate**. Test cases should verify:

1. Logging in with a valid token or AppRole and reading KV v2 properly, including version metadata.
2. A read-only token receives **403** when attempting to write or access paths outside its policy.
3. Missing secret paths are handled intentionally without leaking data into logs.
4. When a token expires or is revoked, the application reports a reasonable error or re-authenticates according to its configured strategy.
5. Transit encrypts and decrypts the input string accurately with proper permissions; an identity without decrypt permission is denied.
6. PKI only issues certificates within allowed domains and with TTLs within the role's limits.

Keep tests **independent**: do not rely on manually created tokens/secrets on a personal machine, do not depend on test execution order, and do not connect to a real Vault instance. This lesson provides the environment layout; concrete test code depends on your project's Spring Boot/Spring Vault/Testcontainers versions.

## 9. State Recovery and Cleanup

Commands that create engines, auth methods, and policies are generally **not idempotent**: re-running **vault secrets enable** on an existing mount reports that the path is already in use. For short exercises, the simplest way to get a clean state is to stop and recreate dev Vault:

~~~bash
docker compose down
docker compose up -d
docker compose exec -T vault vault status
~~~

After recreating the container, you must re-run the KV, policy, and AppRole initialization steps; old tokens/secret IDs may no longer work. Save **bootstrap commands that contain no secrets** to re-run in order, and issue a fresh secret ID whenever the application starts an exercise.

If you need to learn **init/unseal**, **persistence**, backup, or recovery, create a **separate** non-dev environment using dedicated storage and listener configuration, initialize with **vault operator init**, and practice **vault operator unseal**. In that setup, protect the unseal keys and initial root token. Do not treat dev mode as an accurate drill for production Vault operations.

## 10. Self-Assessment Exercises

**Exercise 1 — Least Privilege.** Add **app/feature-flags** in **lab-kv**. Keep the policy read-only for **app/config** and verify that the application cannot read **app/feature-flags**. Then add the exact required path, reload the policy, and re-test with an appropriate token.

**Exercise 2 — Authentication Lifecycle.** Create an AppRole with a single-use secret ID. Try logging in twice using the same secret ID, and explain the difference between exhausting secret ID uses and client token expiration.

**Exercise 3 — Environment Reproducibility.** Remove the dev container, start it again, reload mounts, policies, and mock data, and run the Java smoke test. Verify that someone else can follow your documentation to get the same result without needing tokens or secret data from your machine.

**Completion criteria:** Local Vault listens only on loopback; KV v2 is readable via VaultTemplate; the application does not use the root token; an unauthorized operation returns 403; you can explain when tokens, AppRole secret IDs, and leases expire; and the clean lab can be recreated through clear steps.
