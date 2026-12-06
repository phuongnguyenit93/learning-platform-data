# Mock Data, Externalized Configuration, and Cleanup Scope

## 1. Practice Environment Objectives

When a Java application uses **Spring Vault**, **VaultTemplate** calls can read KV secrets, invoke **Transit encryption**, request certificates from **PKI**, or use time-bound tokens/leases. While convenient to learn with a local HashiCorp Vault, these features introduce two commonly overlooked risks: test data accidentally containing real information, and cleanup commands affecting a broader scope than intended.

This lesson focuses on **creating mock data**, **externalizing configuration**, and **defining exact cleanup scope**. All examples belong to the **Practice Environment** chapter and use a dedicated learning Vault so exercises can be re-run without sharing passwords, tokens, or internal data across learners.

After this lesson, you will be able to:

1. Choose synthetic data that closely resembles business structures without containing real credentials or personal data.
2. Initialize a dedicated KV v2 mount, name logical keys consistently, and observe how re-writing affects versions.
3. Separate endpoints, mounts, logical keys, tokens, and TLS trust settings from Java source code.
4. Read sample data via **VaultTemplate** with a read-only token and verify that policies block writes.
5. Understand practice data lifecycles across KV v2, Transit, PKI, AppRole, client tokens, and dynamic leases.
6. Choose the right cleanup level: stopping the app, revoking a token, deleting a version, deleting a key, disabling a mount, or tearing down the entire lab.
7. Build pre-/post-cleanup checklists so you never affect Vault instances or resources outside the exercise.

**Conventions:** Addresses such as **127.0.0.1**, domains like **example.invalid**, user **demo**, and strings prefixed with **fake-** in this lesson are strictly for the lab. Dev-mode Vault using HTTP and a fixed root token is solely for creating resources; the root token must never go into the Java application. Never run data-deletion commands outside a learning environment that you own and whose scope you have explicitly verified.

## 2. Designing Mock Data: Realistic Enough to Test, Free of Real Secrets

### 2.1. Mock Data Is Not Redacted Production Data

**Mock/synthetic data** is created specifically for exercises, never pulled from real products or accounts. By contrast, changing a few characters of a real password, masking part of an API key, copying a production database, or renaming customers in sensitive records can still leak information.

| Field to illustrate | Suitable mock value | What must not enter the lab |
| --- | --- | --- |
| Application name | **orders-training** | Names tied to sensitive systems or customers unnecessarily |
| API endpoint | **https://orders.example.invalid/api** | Real internal service URLs |
| Database name | **orders_lab** | Production database name with a real host |
| Database account | **demo_reader** | Real accounts or copied credentials |
| Example password | **fake-db-password-001** | Passwords active in any environment |
| Example API token | **fake-token-no-access** | Real tokens, even partially masked ones |
| Test email | **learner@example.invalid** | Real personal/customer emails |
| Business data | **order_id=LAB-ORDER-001**, **amount=125000** | Real transaction records or production extracts |

The **.invalid** domain explicitly denotes a non-existent destination in examples; do not expect HTTP requests to **example.invalid** to succeed. If an exercise needs to call a live service, spin up a local mock server and pass its address through test runtime configuration.

**fake-db-password-001** is an illustrative string, never a "strong enough" password or a credential meant for a real system. A lab may use realistic-looking mock values to test read flows without needing them to authenticate against external services.

### 2.2. Keeping Datasets Small and Traceable

Suppose there are two workloads, **orders-api** and **billing-worker**, each with its own configuration:

~~~text
lab-kv/                            # KV v2 mount dedicated to the lab
└── exercises/
    └── cleanup-008/
        ├── orders/
        │   ├── config              # Mock Orders app configuration
        │   └── db                  # Mock database credentials
        └── billing/
            └── config              # Separate secret to test 403
~~~

Choosing the **exercises/cleanup-008/** prefix helps learners identify resources created by this lesson. This is a **logical key prefix inside KV**, not an independent security namespace. Access is enforced by policies on **API paths**; prefixes only help with organization, testing, and cleanup scoping.

Sample data and expectations:

| Logical key | Fields in secret | Used to test |
| --- | --- | --- |
| **exercises/cleanup-008/orders/config** | app_name, api_url, timeout_ms | Reading KV v2 with `VaultTemplate` |
| **exercises/cleanup-008/orders/db** | jdbc_url, username, password | Holding mock data structured like credentials |
| **exercises/cleanup-008/billing/config** | app_name, api_token | Verifying Orders cannot read Billing |

Good fixture rules: each key has a clear purpose; a test run knows exactly which keys it creates and modifies; key names never collide with non-lab data. When testing versioning, target a specific key rather than rewriting across the whole mount indiscriminately.

### 2.3. Mock Data Should Still Be Treated Like Secrets in Code

Even when contents are fake, **applications and tests should build the habit of never logging raw responses**. If code containing **System.out.println(secret)** is ever copied toward production, real secrets can end up in logs.

You may log request types, mounts/logical keys (after checking they contain no sensitive info), HTTP status codes, durations, and version numbers. Never log values of **password**, **api_token**, Transit plaintext, PKI private keys, or client tokens. In tests, assertions should validate expected mock values and report outcomes rather than dumping the entire configuration on every failure.

## 3. Running Dev Vault Strictly on a Personal Machine

### 3.1. Docker Compose Configuration

The example below requires Docker Engine/Docker Desktop, Docker Compose v2, and an unused port **8200**. Create a dedicated lab directory and **compose.yaml**:

~~~yaml
services:
  vault:
    image: hashicorp/vault:1.19.0
    cap_add:
      - IPC_LOCK
    command: server -dev -dev-listen-address=0.0.0.0:8200
    environment:
      VAULT_ADDR: http://127.0.0.1:8200
      VAULT_DEV_ROOT_TOKEN_ID: dev-root-only
      VAULT_TOKEN: dev-root-only
    ports:
      - "127.0.0.1:8200:8200"
    restart: "no"
~~~

From the directory containing **compose.yaml**:

~~~bash
docker compose up -d
docker compose ps
docker compose exec -T vault vault status
docker compose exec -T vault vault secrets list -detailed
~~~

Expected state: **Initialized = true**, **Sealed = false**. The host port is bound solely to **127.0.0.1**; inside the container Vault listens on **0.0.0.0:8200** so Docker can forward connections. Pinning the image version makes the lab reproducible, not an indication that it is the latest Vault release.

Examples run the **Vault CLI inside the container** via **docker compose exec -T vault vault**. Bootstrap commands use root privileges from the container environment variable; **always override the token** when testing application roles.

**Dev mode behavior:** State lives in memory and can be lost when the process or container restarts. Data disappearing on restart does not prove production cleanup mechanisms work; it is simply how dev mode operates. In non-dev setups, data may persist on storage after the container stops.

### 3.2. Identifying the Target Vault Before Creating or Deleting Resources

Before acting, verify:

~~~bash
docker compose ps
docker compose exec -T vault vault status
docker compose exec -T vault vault secrets list -detailed
~~~

Scope to confirm includes **Compose project/directory**, **container service**, **VAULT_ADDR**, **Vault namespace if any**, **mount path**, and **active token**. If running the CLI on the host instead of inside the container, the token and Vault URL may differ; typing the right mount name against the wrong server still modifies the wrong system.

Never use the lab root token to run Java. When issuing an application token, supply it in a separate environment variable and verify it holds only the required policies.

## 4. Seeding Mock Data in KV v2

### 4.1. Creating a Dedicated Mount

If **lab-kv/** is not yet listed in **vault secrets list -detailed**:

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv kv-v2
docker compose exec -T vault vault secrets list -detailed
~~~

If the mount already exists, skip **secrets enable**. Because this mount can serve multiple lessons in one lab, cleaning up one lesson should start at that lesson's **logical key prefix**, not automatically disable the entire mount.

### 4.2. Writing Mock Records

These single-line commands work via the container CLI without installing the Vault CLI on the host:

~~~bash
docker compose exec -T vault vault kv put -mount=lab-kv exercises/cleanup-008/orders/config app_name=orders-training api_url=https://orders.example.invalid/api timeout_ms=1500
docker compose exec -T vault vault kv put -mount=lab-kv exercises/cleanup-008/orders/db jdbc_url=jdbc:postgresql://127.0.0.1:5432/orders_lab username=demo_reader password=fake-db-password-001
docker compose exec -T vault vault kv put -mount=lab-kv exercises/cleanup-008/billing/config app_name=billing-training api_token=fake-token-no-access
~~~

Read back via CLI:

~~~bash
docker compose exec -T vault vault kv get -mount=lab-kv exercises/cleanup-008/orders/config
docker compose exec -T vault vault kv get -mount=lab-kv exercises/cleanup-008/orders/db
docker compose exec -T vault vault kv list -mount=lab-kv exercises/cleanup-008/
docker compose exec -T vault vault kv list -mount=lab-kv exercises/cleanup-008/orders/
~~~

**kv list** lists *key names or child prefixes* without printing secret contents. In the lab you can read mock values to verify; on real systems, avoid printing credentials to logged terminals.

### 4.3. Versioning Side Effects When Re-Seeding

Calling **kv put** a second time on the same key creates a new version. Observe in a controlled way:

~~~bash
docker compose exec -T vault vault kv patch -mount=lab-kv exercises/cleanup-008/orders/config timeout_ms=2500
docker compose exec -T vault vault kv get -mount=lab-kv exercises/cleanup-008/orders/config
docker compose exec -T vault vault kv metadata get -mount=lab-kv exercises/cleanup-008/orders/config
~~~

If the mount/key was freshly created with no extra writes, the first **kv put** creates version 1 and **kv patch** creates version 2. Re-running steps continues incrementing version numbers. **kv patch** preserves untouched fields; a new **kv put** can replace the current version's entire field set if fields are omitted.

In KV v2:

- CLI **vault kv get -mount=lab-kv exercises/cleanup-008/orders/config** uses the logical key.
- The HTTP API reads from **/v1/lab-kv/data/exercises/cleanup-008/orders/config**.
- A Vault data policy specifies **path "lab-kv/data/exercises/cleanup-008/orders/config"**.
- Metadata uses **lab-kv/metadata/exercises/cleanup-008/orders/config**; `list` capability is distinct from `read`.

**KV v2 versions are not dynamic leases**. Reading a static KV secret does not generate temporary credentials with a **lease_id** like the database secrets engine. Do not confuse lease revocation with KV v2 version deletion.

## 5. Least-Privilege Permissions for Java to Read Sample Data

### 5.1. Read-Only Policy

Create **policies/cleanup-008-reader.hcl** in the lab directory:

~~~hcl
path "lab-kv/data/exercises/cleanup-008/orders/config" {
  capabilities = ["read"]
}

path "lab-kv/data/exercises/cleanup-008/orders/db" {
  capabilities = ["read"]
}
~~~

This policy grants no access to Billing data, no KV writes, and no operations on Transit, PKI, or admin paths. You do not need **list** on **metadata/** if the app only reads two known keys.

Load the policy:

~~~bash
docker compose cp policies/cleanup-008-reader.hcl vault:/tmp/cleanup-008-reader.hcl
docker compose exec -T vault vault policy write cleanup-008-reader /tmp/cleanup-008-reader.hcl
docker compose exec -T vault vault policy read cleanup-008-reader
~~~

Issue a short-TTL lab-only token:

~~~bash
docker compose exec -T vault vault token create -policy=cleanup-008-reader -ttl=15m -field=token
~~~

Save the generated token in an environment variable in your practice shell—**never embed the token directly in code**. With Bash/zsh:

~~~bash
export LAB_VAULT_TOKEN="<newly-created-reader-token>"
~~~

With PowerShell:

~~~powershell
$env:LAB_VAULT_TOKEN = "<newly-created-reader-token>"
~~~

### 5.2. Verifying Policy with the Application Token

The Vault container currently has **VAULT_TOKEN=dev-root-only**; to avoid accidentally running as root, override this variable per test request. Bash/zsh:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$LAB_VAULT_TOKEN" vault vault kv get -mount=lab-kv exercises/cleanup-008/orders/config
docker compose exec -T -e "VAULT_TOKEN=$LAB_VAULT_TOKEN" vault vault kv get -mount=lab-kv exercises/cleanup-008/billing/config
docker compose exec -T -e "VAULT_TOKEN=$LAB_VAULT_TOKEN" vault vault kv put -mount=lab-kv exercises/cleanup-008/orders/config app_name=unauthorized
~~~

With PowerShell, use **-e "VAULT_TOKEN=$env:LAB_VAULT_TOKEN"** instead of Bash variable syntax. Expected: reading Orders succeeds; reading Billing and writing Orders return **403 permission denied**. If writing succeeds, inspect the token, its attached policies, and whether the root token was used.

**Never grant the root token to fix a 403.** Errors can stem from a missing **data/** segment in policy, missing capabilities, an expired token, the wrong mount, or calling with the wrong workload credential. In deployments, use AppRole, Kubernetes/JWT, or cloud auth aligned with workload identity and manage token TTL/renewal/re-login instead of issuing a long-lived manual token.

## 6. Externalizing Connection Configuration from Source Code

### 6.1. Classifying What Should Be Externalized

| Value | Safe in reviewed config files? | Recommended source |
| --- | --- | --- |
| **Mount name `lab-kv`** | Yes, if non-sensitive | Profile/environment config file |
| **Logical key `exercises/cleanup-008/orders/config`** | Yes, if it leaks no sensitive data | Profile or deployment config |
| **Local Vault URL** | Yes, if mock or loopback URL | Local profile file |
| **Production Vault URL** | Depends on infra policy; usually non-secret config | Deployment/environment config |
| **Root token / client token** | **No** | Workload identity, secret delivery, or protected env vars |
| **AppRole secret ID, private JWT, client private key** | **No** | Platform secure credential issuance |
| **Real DB passwords, real API keys** | **No** | Appropriate Vault KV / dynamic secrets engine |
| **Public CA certificate** | Can be distributed as a verified trust anchor | Truststore, TLS config |
| **CA/PKI/server TLS private keys** | **No** | Dedicated key/secret management with restricted read access |

Simple rule: **secret values must never enter build artifacts**, whereas key names and routing settings can live under version control as long as they expose nothing sensitive. Config files should describe how to **locate** and **gain authorized access to** secrets, never store copies of secrets.

### 6.2. Example Spring Boot Local Profile

Assuming the app uses Spring Boot with **Spring Vault Core**, define custom properties under **training.vault** in **application-local.yml**:

~~~yaml
training:
  vault:
    uri: ${LAB_VAULT_URI:http://127.0.0.1:8200}
    kv-mount: ${LAB_VAULT_KV_MOUNT:lab-kv}
    config-key: exercises/cleanup-008/orders/config
~~~

Properties under **training.vault.*** do **not automatically** configure `VaultTemplate`; Java configuration must read them and construct the client. The local profile allows a loopback default for learning. Staging/production profiles must require deployers to provide real HTTPS URIs, auth methods, and trust configuration, with no fallback to localhost or a root token.

Example **application-prod.yml** showing the difference:

~~~yaml
training:
  vault:
    uri: ${LAB_VAULT_URI}
    kv-mount: ${LAB_VAULT_KV_MOUNT}
    config-key: exercises/cleanup-008/orders/config
~~~

The path **exercises/cleanup-008/orders/config** is used here solely to illustrate parameterization. Never deploy a real production profile pointing to a lab exercise key; in operational apps, use separately governed business keys, policies, and mounts.

**Distinguishing Spring Vault Core and Spring Cloud Vault:** **VaultTemplate** is a runtime API for accessing Vault. **Spring Cloud Vault** adds mechanisms to load properties from Vault into the Spring Environment when configured appropriately for your project version. Never confuse a custom property like **training.vault.kv-mount** with properties automatically recognized by Spring Cloud Vault; a system should clearly designate which secret-loading mechanism is authoritative.

### 6.3. Local-Only Java Configuration for `VaultTemplate`

The example below illustrates reading the URL from a Spring profile and the token from the Java process environment:

~~~java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration
@Profile("local")
public class LocalVaultConfiguration {

    @Bean
    VaultTemplate vaultTemplate(
            @Value("${training.vault.uri}") String vaultUri) {

        String token = System.getenv("LAB_VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "LAB_VAULT_TOKEN is required for the local lab");
        }

        URI uri = URI.create(vaultUri);
        if (!"http".equalsIgnoreCase(uri.getScheme())
                || !"127.0.0.1".equals(uri.getHost())) {
            throw new IllegalStateException(
                    "Local lab expects http://127.0.0.1");
        }

        return new VaultTemplate(
                VaultEndpoint.from(uri),
                new TokenAuthentication(token));
    }
}
~~~

This is an **intentionally local configuration**, not a production configuration. If using **localhost** instead of an IP, adjust the URI validation accordingly; enforcing the IP prevents accidentally connecting to another host. In deployment environments, provide a **separate `VaultTemplate` bean** with HTTPS, CA/truststore, and workload-appropriate **ClientAuthentication/SessionManager**. Never fall back to a root token when the application token is missing.

The secret-reading service also retrieves mount and logical key from configuration:

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

@Component
public class OrdersLabConfigReader {

    private final VaultTemplate template;
    private final String mount;
    private final String logicalKey;

    public OrdersLabConfigReader(
            VaultTemplate template,
            @Value("${training.vault.kv-mount}") String mount,
            @Value("${training.vault.config-key}") String logicalKey) {
        this.template = template;
        this.mount = mount;
        this.logicalKey = logicalKey;
    }

    public Map<String, Object> read() {
        Versioned<Map<String, Object>> version = template
                .opsForVersionedKeyValue(mount)
                .get(logicalKey);

        if (version == null || version.getData() == null) {
            throw new IllegalStateException("Lab KV config not found");
        }
        return version.getData();
    }
}
~~~

The Java call **opsForVersionedKeyValue("lab-kv").get("exercises/cleanup-008/orders/config")** maps to **GET /v1/lab-kv/data/exercises/cleanup-008/orders/config**. Choosing the wrong **mount** cannot be fixed by inserting **data/** into the logical key.

When practicing, use this reader bean in a test or controller that prints only **field names**, never the full data map. If real data ever enters logs, cleaning up KV afterward will not remove copies already stored in log systems.

### 6.4. Running Locally with Environment Variables

On Bash/zsh:

~~~bash
export SPRING_PROFILES_ACTIVE=local
export LAB_VAULT_URI="http://127.0.0.1:8200"
export LAB_VAULT_KV_MOUNT="lab-kv"
# LAB_VAULT_TOKEN must be the read-only token issued in section 5.
~~~

On PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:LAB_VAULT_URI = "http://127.0.0.1:8200"
$env:LAB_VAULT_KV_MOUNT = "lab-kv"
# LAB_VAULT_TOKEN must be the read-only token issued in section 5.
~~~

Select the profile from the runtime environment, such as IDE run configs, launch commands, or the test harness. Never configure production in a way that lets the local profile activate itself or get overridden by a test file.

If teammates need a template file, provide **.env.example** with placeholders only:

~~~dotenv
SPRING_PROFILES_ACTIVE=local
LAB_VAULT_URI=http://127.0.0.1:8200
LAB_VAULT_KV_MOUNT=lab-kv
LAB_VAULT_TOKEN=<obtain-a-read-only-token-locally>
~~~

**.env.example** is reference documentation containing no real credentials. If you use a real **.env** file to run the app, restrict read permissions and ensure it is never committed. Suggested **.gitignore** snippet:

~~~gitignore
.env
.env.*
!.env.example
*.key
*.p12
local-secrets/
~~~

This is a suggestion for an isolated lab folder, not an instruction to automatically overwrite your project's **.gitignore**. **.gitignore does not remove a secret already committed**; if a real credential ever enters Git history, revoke/rotate the credential and scrub history according to your organization's incident procedure.

### 6.5. Using a Secret Manager Does Not Permit Logging Data

In CI tests, systems may pass tokens via environment variables, mounted files, or secret injection. Every method must evaluate job/container read permissions, shell tracing settings, failed-test logs, and credential lifetimes. Avoid printing all environment variables or the Spring Environment during debugging because they may contain tokens.

In production, prefer platform workload identities such as Kubernetes auth/JWT/cloud auth, or AppRole with a managed **secret_id** delivery channel. Never copy lab read tokens into container images or deployment manifests. Externalized configuration is necessary, while least-privilege policies, TLS, and credential lifecycles determine whether the system operates safely.

## 7. Cleanup Scope: Understand Resources Before Deleting

There is no single "clean up lab" command suitable for every case. Vault-managed resources have different scopes and revocation semantics:

| Resource | Impacted scope | Recoverable? | Notes |
| --- | --- | --- | --- |
| Shell environment variable | Only the affected shell/process | Can be re-issued | Does not erase copies in logs, IDEs, CI, or running processes |
| Client token | Specific credential and linked token/lease relationships | Usually requires issuing a new token after revocation | Not equivalent to deleting a KV secret |
| AppRole secret ID | One specific login capability | Issue a new secret ID | Does not automatically revoke previously logged-in tokens |
| KV v2 **delete version** | Version being soft-deleted | Can be undeleted if not destroyed and policy allows | Metadata and other versions may remain |
| KV v2 **destroy version** | Data of the specified version | Cannot be recovered via undelete | Narrower scope than deleting the whole key |
| KV v2 **metadata delete** | **All versions** and metadata of one logical key | Cannot be recovered via KV undelete | Must verify the exact key |
| **secrets disable** on a mount | All data and engine config at that mount | Never use to clean up individual keys | Easily affects multiple lessons and workloads |
| Transit key / PKI CA / PKI role | Encryption/decryption or certificate-issuance capability | Depends on resource type and backups | Can have long-term effects on ciphertexts/certificates |
| Dev Docker container | Dev process and in-memory storage | Mock data can be re-seeded | Does not delete files on the host |
| Non-dev named volume | Persistent Vault data in that volume | Requires external backup/restore | Deleting a volume has major impact |

**Ordering rule:** Start from the narrowest resource created by the exercise; widen scope only when you are certain no other consumers depend on it. A **logical key prefix** is not a mount; never run **secrets disable** just to clear data under a prefix.

### 7.1. Two Easily Confused Types of KV v2 Deletion

Suppose key **exercises/cleanup-008/orders/config** has version 1 and version 2:

- **Soft delete:** marks one or more versions as deleted; metadata and other versions remain, and soft-deleted versions can be undeleted if permitted.
- **Destroy:** permanently destroys data for selected versions; cannot be recovered via undelete.
- **Delete metadata:** removes the metadata record and the entire version history of the logical key; this is the broadest key-level operation.

Inspect metadata before deciding:

~~~bash
docker compose exec -T vault vault kv metadata get -mount=lab-kv exercises/cleanup-008/orders/config
~~~

For **this lesson's own key**, soft-deleting the latest version looks like:

~~~bash
# Execute only on a lab Vault verified to be the right target.
docker compose exec -T vault vault kv delete -mount=lab-kv exercises/cleanup-008/orders/config
~~~

KV v2 **kv delete** soft-deletes the latest version of the key; older versions and metadata can remain. To restore a soft-deleted version, you must know the actual version number and have suitable policy permissions. For example, if version 2 was soft-deleted:

~~~bash
docker compose exec -T vault vault kv undelete -versions=2 -mount=lab-kv exercises/cleanup-008/orders/config
~~~

The number **2** is only an example. If the key was written multiple times, inspect metadata instead of assuming the deleted version was 2. For **destroy** or **metadata delete**, there is no equivalent "undelete" to restore destroyed data.

### 7.2. When You Truly Need to Delete a Key Completely

In a lab wholly dedicated to you, after listing and verifying **the exact mount**, **the exact key**, and **that no other lesson uses it**, you can delete metadata and every version of **one key** as follows:

~~~bash
# Do not run if the key/mount contains data belonging to others or other lessons.
docker compose exec -T vault vault kv metadata delete -mount=lab-kv exercises/cleanup-008/orders/config
~~~

This command **deletes the entire history of the specified key**. Unlike **vault kv delete** which soft-deletes versions, after **metadata delete** you cannot use **kv undelete** to bring older versions back. Run the same command for **orders/db** or **billing/config** only if those keys belong to this exercise and have been inventoried.

Another operation destroys **only specific versions**:

~~~bash
# Example destroying version 1: cannot be recovered via undelete.
docker compose exec -T vault vault kv destroy -versions=1 -mount=lab-kv exercises/cleanup-008/orders/config
~~~

Use this only when an exercise explicitly requires demonstrating the difference between **soft delete** and **destroy**. For the normal goal of removing an exercise's fixtures, deleting metadata of the exact key after checking dependencies is clearer than calling destroy repeatedly per version. When the goal is preserving rollback to prior versions, **do not destroy**.

**Safe sequence:** Stop apps/tests using the key → verify target Vault → record keys owned by the exercise → decide soft vs. permanent delete → execute per key → verify post-cleanup state. Never build a script with broad wildcards and run it blindly against any Vault.

### 7.3. Cleaning Up Tokens, AppRoles, and Leases

Before finishing the lesson, revoke the application token issued for the lesson. When a valid token is still in **LAB_VAULT_TOKEN** and you have confirmed it is **not the root token**, it can self-revoke using its own credential:

~~~bash
# Bash/zsh: use only with this lesson's lab token; variable must not be empty.
docker compose exec -T -e "VAULT_TOKEN=$LAB_VAULT_TOKEN" vault vault token lookup
docker compose exec -T -e "VAULT_TOKEN=$LAB_VAULT_TOKEN" vault vault token revoke -self
~~~

PowerShell uses **-e "VAULT_TOKEN=$env:LAB_VAULT_TOKEN"** instead of Bash variable syntax. If the variable is unset or empty, stop and check rather than falling back to the container's default token. After revocation, that token can no longer read KV; to continue practicing, issue a new token with the right policy.

If another lesson enabled AppRole and generated a test **secret ID**, expiring, exhausting, or revoking that secret ID prevents *new logins* with that secret ID; **previously issued client tokens** keep their own lifecycles. Do not assume deleting an AppRole secret ID revokes all tokens already obtained from AppRole. To clean up a specific client token, use admin revocation or the token's self-revoke mechanism.

For secrets engines producing **dynamic leases** (such as database credentials), inspect the **lease_id**, expiration, and renew/revoke behavior of the issued resource. A lease may correspond to a real account in an external system. Only revoke leases created by your exercise and clearly identified; avoid broad prefix revocations on a shared Vault. Static KV v2 data has no dynamic leases to clean up this way.

### 7.4. Transit and PKI: Do Not Delete Keys Just to Clear Records

A **Transit key** may be needed to decrypt ciphertexts stored elsewhere by the application. Deleting a Transit key can render those ciphertexts permanently unreadable. If an exercise only encrypted a mock string and discarded the ciphertext, you usually **do not need** to delete the key if the mount is shared; in an isolated lab, you can clean up the whole mount once sure no data needs decryption. Avoid auto-deleting keys simply because their name contains **test**.

**PKI** involves even more layers: CA, roles, issued certificates, recipient private keys, CRLs, and TTLs. Deleting a **PKI role** stops new certificates from being issued through that role, yet **does not automatically invalidate already issued certificates**. To revoke an issued certificate, use PKI's revoke/CRL workflow and ensure clients check revocation. Never delete a root CA or an entire PKI mount as routine "temp file cleanup."

**Auth mounts** also have distinct scope: disabling an entire auth method like **approle/** can affect many roles and workloads; cleaning up one secret ID or one specific role has narrower impact. Keep engine config cleanup separate from revoking active credentials.

### 7.5. Stopping Containers and Volumes

For the **dev-mode Vault** Compose setup in section 3:

~~~bash
docker compose down
~~~

This stops and removes the Compose project's container and network. Because the dev server stores Vault state in memory, lab data is cleared when the dev process exits. However, this command does **not automatically delete**:

- Host files such as **compose.yaml**, HCL policies, or **.env** files.
- Tokens/credentials printed to terminals, copied to the clipboard, or captured in logs.
- Truststores, certificates/private keys created by separate TLS exercises.
- Data from **another service** or volumes managed outside this Compose project.

For **non-dev** Vault with named volumes or persistent storage, **docker compose down** normally preserves volumes. Depending on project setup and cleanup flags, **docker compose down -v** deletes project named volumes and destroys persistent data; never use **-v** where data must be kept. To fully wipe a non-dev lab, verify the Compose project name, volume names, and backups before deleting anything.

**Do not run** **vault secrets disable lab-kv** as a routine end-of-lesson step if **lab-kv/** also holds keys from other lessons. That command removes the *entire secrets engine at that mount*, not merely keys under **exercises/cleanup-008/**.

## 8. Verified-Scope Cleanup Procedure

A solid runbook helps learners answer: *Which resources did this exercise create? What will be impacted? What will I verify afterward?*

### 8.1. Resource Ownership Table

Before deleting anything, write down a table for **your current practice session**:

| Resource | Lab owner | Pre-check command | Appropriate action |
| --- | --- | --- | --- |
| **lab-kv/** | Possibly shared across lessons | **vault secrets list -detailed** | Keep mount if other lessons use it |
| **exercises/cleanup-008/orders/config** | This lesson | **vault kv metadata get** | Soft delete or metadata delete exact key |
| **exercises/cleanup-008/orders/db** | This lesson | **vault kv metadata get** | Clean up key individually |
| **exercises/cleanup-008/billing/config** | This lesson | **vault kv metadata get** | Clean up key individually |
| Policy **cleanup-008-reader** | This lesson, if only used by its token | **vault policy read** | Consider deleting after token revocation |
| Token **LAB_VAULT_TOKEN** | This lab session | **vault token lookup** with that token | Revoke token, then unset shell variable |
| Dev Vault container | Lab Compose project | **docker compose ps** | **docker compose down** when finished |
| Host HCL/.env files | Lab directory | List of files you created | Keep as reference or remove per goal |

A mount may be shared, yet this lesson's logical keys sit under a dedicated prefix. **Do not assume broad ownership from a prefix name alone**: if another worker operates on the same keys concurrently, coordinate rather than deleting while active.

### 8.2. Sample Cleanup Sequence

1. **Stop clients/tests** reading or writing the lesson's secrets; otherwise they may recreate versions or fail mid-run.
2. **Verify the exact Vault** via Compose project, server status, address, and mount list. On multi-namespace Vaults, confirm the namespace.
3. **Inspect metadata and versions** of each key in **exercises/cleanup-008/**; choose soft delete or permanent delete according to goal.
4. **Clean up only the lesson's keys**. Never include all of **lab-kv/** or **exercises/** in a broad disable command.
5. **Revoke the test token**. Only delete policies/auth roles once sure no apps depend on them.
6. **Re-read to verify** target keys/versions are gone as expected while out-of-scope keys remain intact.
7. **Stop the container** when Vault is no longer needed; handle environment variables and local files per lab policy.

An exercise needing KV history for comparison should **not** delete metadata right away. When the goal is simply restoring an earlier revision, use versioning/undelete rather than wiping the key.

### 8.3. Verifying Post-Cleanup State

After soft-deleting or metadata-deleting a key, verify with the admin CLI:

~~~bash
docker compose exec -T vault vault kv get -mount=lab-kv exercises/cleanup-008/orders/config
docker compose exec -T vault vault kv list -mount=lab-kv exercises/cleanup-008/orders/
docker compose exec -T vault vault secrets list -detailed
~~~

**Outcomes depend on the operation chosen:** If only the latest version was soft-deleted, metadata and older versions may remain, and `list` may still show the key name. If metadata was completely deleted, the key name disappears and cannot be undeleted. Verify the **expected scope**, rather than expecting every command to return "not found."

To confirm nothing out of scope was touched, before cleanup you can create a dummy key **exercises/keep-me/config** (provided you own it) and verify it stays readable after cleaning up **exercises/cleanup-008/**. Never create or modify someone else's key just to test cleanup.

Finally, clear the token variable from the current shell:

~~~bash
# Bash / zsh
unset LAB_VAULT_TOKEN
~~~

~~~powershell
# PowerShell
Remove-Item Env:LAB_VAULT_TOKEN
~~~

This removes the variable only in the **current shell**. It does not erase credentials copied into files, shell history, logs, the clipboard, or child processes that inherited the variable earlier. If a real token ever entered logs, revoke/rotate the token and handle logs per incident procedure—never treat **unset** as sufficient.

## 9. Integration Testing and Preventing Cross-Environment Accidents

### 9.1. Test Fixtures Must Self-Create and Self-Clean

In CI, prefer an ephemeral dev Vault via **Testcontainers VaultContainer** or a dedicated container per test suite. Each run should execute:

~~~mermaid
flowchart LR
    Start["Suite starts"] --> Vault["Start test Vault<br/>dynamic host/port"]
    Vault --> Seed["Bootstrap ci-kv<br/>mock data"]
    Seed --> Policy["Grant policy + test token"]
    Policy --> Execute["VaultTemplate read<br/>negative permissions"]
    Execute --> Revoke["Revoke token<br/>if needed"]
    Revoke --> Stop["Clean up container<br/>and test fixtures"]
~~~

Never use a fixed Vault URL on a developer's laptop as a test fallback. When a test suite lacks a container-supplied endpoint, it should **fail fast** instead of reaching out to an external Vault. Test data must not depend on keys, mounts, or tokens created manually in a prior study session.

**Least-privilege testing:** an Orders read-only token must read Orders, fail to write Orders, and fail to read Billing. Negative testing with a root token fails to catch policy defects.

### 9.2. Automatable Test Checklist

| Test case | Setup | Expectation |
| --- | --- | --- |
| Independent seed | Initialize **ci-kv/** mount and synthetic keys | Re-running on a fresh Vault produces expected data |
| Reader token | Read policy on exact **data/** API path | `VaultTemplate` reads the key |
| Out-of-scope access | Read Billing, write Orders with reader token | **403** or corresponding permission error; no new version created |
| KV v2 versioning | Put then patch one field | New version created; fields preserved/updated as expected |
| Soft delete | Delete a specific version in fixture | Version marked deleted; metadata remains |
| Metadata delete | Delete one test-created key | Key gone; control key remains untouched |
| Token revoke | Revoke test token | Subsequent requests rejected |
| Connection error | Stop test Vault | Categorized connection error; bounded retry |
| TLS | Run dedicated test with mismatched CA/SAN | Wrong CA or hostname rejected |
| Transit/PKI | Seed dedicated engines and test permissions | Only permitted operations succeed |

For Transit, mock **ciphertext** can test encrypt/decrypt when allowed by role, but tests must not delete keys still required to decrypt other data. For PKI, tests should use isolated CAs/roles, avoiding production CAs or logging private keys.

### 9.3. Preventing the Production Profile from Pointing to the Lab

A valid production profile requires baseline safeguards:

- **HTTPS** with verifiable CA and hostname; no certificate-verification bypass mode.
- Endpoint belongs to the governed list of production Vault addresses.
- Workload identity is provisioned separately, never relying on **LAB_VAULT_TOKEN** or **dev-root-only**.
- Mount/key/role and namespace match the environment; never point to **lab-kv/** or **exercises/cleanup-008/**.
- Missing secrets or unauthorized tokens fail cleanly, **never falling back to local**.

Spring Boot startup validation can verify the configured scheme, host, mount, and auth mode. Even so, profile names are not the sole security boundary: Vault policies, TLS, networking, and workload identity must still be enforced independently.

## 10. Common Troubleshooting Matrix

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| Java **Missing LAB_VAULT_TOKEN** | Token not passed to process, wrong env var name | Check IDE/test runner config without printing token value |
| **403** reading Orders | Expired token, policy missing **data/**, or wrong token | **vault token lookup**, **vault policy read**, API path |
| **403** on Billing | Expected with Orders token | Confirm negative test targets the intended key |
| **404** / null result | Key unseeded, deleted, wrong mount/version | **vault kv metadata get** and **kv get** as lab admin |
| Version increments after re-run | **kv put/patch** invoked again | Metadata versions, seeding order |
| "Deleted" key still appears in `list` | Only version was soft-deleted | Inspect metadata; reconsider cleanup goal |
| **kv undelete** fails to restore | Version was destroyed or metadata was deleted | Identify which deletion command ran |
| Container stopped yet files/tokens remain | **compose down** does not remove host env/files | Check lab folder, CI logs, shell session |
| CI reads unexpected data | Test accidentally hit local/shared Vault | Injected endpoint, Compose project, namespace |
| **PKIX** or hostname mismatch | JVM lacks trusted CA or SAN misses URL | Truststore, chain, hostname, TLS scheme |
| **503** from Vault | Server sealed/unavailable | Vault status/health, unseal mechanism |
| Transit/PKI denied | Missing permission on exact endpoint or role constraint | Encrypt/decrypt policy, PKI issue role |

**Never retry infinitely** on 403s, 404s from missing keys, or truststore misconfigurations. Bounded retries with backoff and observability suit transient network/5xx errors. Operations like issuing PKI certificates, writing KV, or creating tokens are not always safe to auto-retry after a timeout without knowing whether the first attempt succeeded.

## 11. End-of-Lesson Exercises

**Exercise A — Designing Meaningful Synthetic Data.** Design three separate keys for Orders, Billing, and another worker. Use **example.invalid**, demo users, and fake tokens. Write two checks confirming the data has valid structure without requiring services outside the lab.

**Exercise B — Externalizing Configuration.** Create a local profile with URI, mount, and logical key; inject the token into the Java process environment. Use **VaultTemplate** to read a key. Remove the token variable and verify the application reports missing credentials instead of falling back to a root token.

**Exercise C — Least Privilege.** Issue a read-only token for Orders, then attempt to read Billing and write Orders. Expected result is denial. Explain why naming keys **exercises/cleanup-008/** does not establish a permission boundary without a policy targeting the exact API path.

**Exercise D — Three KV v2 Deletion Modes.** On a mock key you completely own, compare soft delete, undelete, and metadata delete. Record their effects on **kv get**, **kv list**, metadata, and recoverability. Never run destructive experiments on shared mounts or keys.

**Exercise E — Cleaning Up Tokens and Clients.** Inspect TTL with the lab token, self-revoke that token, then try reading again. Distinguish revoking a client token from deleting a KV secret; explain why a spent AppRole secret ID still leaves an existing client token valid.

**Exercise F — Docker Boundaries.** Stop dev Vault with **docker compose down**. List what disappears inside dev Vault, what remains on the host, and how behavior differs if Vault uses persistent storage on a named volume.

**Exercise G — Transit/PKI Extension.** Suppose Transit ciphertexts and PKI certificates were issued for a real application. Explain why deleting a Transit key or root CA is not equivalent to deleting a mock KV fixture key.

## 12. Completion Checklist

- [ ] Sample data was **created fresh for the lab**, never copied from real records or credentials.
- [ ] Dedicated KV v2 mount and logical key prefix exist to identify lesson data.
- [ ] Seeded, read, and inspected metadata/versions via Vault CLI; understand re-running **kv put** creates new versions.
- [ ] URI/mount/key settings are externalized from code, and tokens are supplied per runtime environment.
- [ ] Java **VaultTemplate** reads using a least-privilege policy token without logging secret contents.
- [ ] Know how to distinguish **data/** and **metadata/** in KV v2 policies.
- [ ] Understand the distinct scopes of **soft delete**, **destroy version**, **metadata delete**, and **secrets disable**.
- [ ] Before cleanup, verified Compose project, Vault endpoint, namespace, mount, key, and resource ownership.
- [ ] Revoked the lab token upon completion and checked whether any files/env vars/logs still hold credentials.
- [ ] Know how **docker compose down** differs from deleting named volumes or deleting host files.
- [ ] Do not misapply KV cleanup rules to token/lease lifecycles, Transit keys, or PKI CAs.
- [ ] CI/test suites use independent fixtures and never fall back to staging/production Vaults.

**Learning takeaway:** A sound Spring Vault environment needs reproducible mock data, runtime-supplied configuration, and a clearly defined cleanup scope. When every command targets an exact **Vault, mount, key/version, and token**, learners can practice KV, tokens/leases, Transit, and PKI without mixing data or permissions across workloads and environments.
