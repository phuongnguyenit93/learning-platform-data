# Initializing Mock Data and Dedicated Mounts for Practice Exercises

## 1. Lesson Objectives

When learning **Spring Vault**, a Java application can use **VaultTemplate** to read KV secrets, encrypt data with Transit, request certificates from PKI, and authenticate using tokens or workload identities. To verify those examples reliably, you first need organized **mounts**, **mock data**, and **access permissions** in HashiCorp Vault.

A common beginner mistake is placing every secret under the same path namespace, using the root token for the application, or letting data from different exercises overlap. This lesson builds a reproducible lab where each secrets engine is enabled on its own mount, sample data has clear naming, and application permissions are tested independently.

After completing this lesson, you will be able to:

1. Explain the difference between a **secrets engine**, a **mount path**, a **secret path**, and an **auth mount**.
2. Create separate mounts for **KV v2**, **Transit**, and **PKI**, including an isolated sandbox KV mount to avoid affecting primary data.
3. Seed mock data, inspect KV v2 versions, and observe responses through the Vault CLI/API.
4. Write a restricted read-only policy, issue a short-lived token, and prove that the application cannot access other mounts.
5. Read data using **VaultTemplate** without exposing secret values in logs.
6. Repeat the bootstrap process, recognize commands that are unsafe to re-run blindly, and prepare data for lessons on AppRole, tokens/leases, Transit, PKI, and integration testing.

**Principle:** Only use mock data; every URL, password, and API key below is purely illustrative. Vault dev mode, HTTP, and fixed root tokens are only suitable for personal machines and temporary test environments.

## 2. Designing the Practice Namespace

### 2.1. A Mount Is Not an Ordinary Directory

In Vault, a **secrets engine** handles a specific kind of operation or secret; a **mount path** is the API prefix where the engine is enabled. Individual secrets live beneath a mount. For example:

~~~text
Vault
├── lab-kv/                           # KV version 2: primary sample data
│   ├── apps/orders/config            # Orders API configuration
│   ├── apps/orders/database          # Mock DB connection
│   └── apps/billing/config           # Billing configuration, isolated permissions
├── lab-kv-sandbox/                   # KV version 2: isolated practice area
│   └── apps/orders/config            # Same key name, different data
├── lab-transit/                      # Transit: holds encryption keys inside Vault
│   └── keys/orders-lab
└── lab-pki/                          # PKI: lab CA and certificate-issuing role
    └── roles/lab-server

auth/
└── lab-approle/                      # Auth method (if enabled), NOT a secrets engine
~~~

| Mount | Type | Purpose | Example API path |
| --- | --- | --- | --- |
| **lab-kv/** | KV v2 | Mock application configurations and secrets | **lab-kv/data/apps/orders/config** |
| **lab-kv-sandbox/** | KV v2 | Freely update/delete while practicing without touching primary data | **lab-kv-sandbox/data/apps/orders/config** |
| **lab-transit/** | Transit | Create keys and test encrypt/decrypt | **lab-transit/encrypt/orders-lab** |
| **lab-pki/** | PKI | Issue certificates for mock domains | **lab-pki/issue/lab-server** |
| **auth/lab-approle/** | AppRole auth | Exchange role ID and secret ID for a client token | **auth/lab-approle/login** |

Two KV mounts can both contain a key named **apps/orders/config** yet store **two independent copies of data**; there is no automatic synchronization between them. Similarly, the **lab-transit/** mount is not a KV store accessible via **kv get**, and **auth/lab-approle/** belongs to authentication methods.

A basic flow diagram:

~~~mermaid
flowchart LR
    Admin["Lab Administrator<br/>dev root token"] -->|"enable mounts<br/>seed data + policies"| Vault["Vault local"]
    App["Java / VaultTemplate<br/>restricted token"] -->|"KV v2 read"| KV["lab-kv/"]
    App -. "denied" .-> Sandbox["lab-kv-sandbox/"]
    Vault --> KV
    Vault --> Sandbox
    Vault --> Transit["lab-transit/"]
    Vault --> PKI["lab-pki/"]
~~~

## 3. Preparing Local Vault

### 3.1. Minimum Requirements

You need Docker Engine or Docker Desktop, Docker Compose v2, and an unused port **8200**. This example uses **Vault dev mode** with a fixed root token solely to run bootstrap commands. Commands are executed from the directory containing **compose.yaml**. If another Vault lab is running on port 8200, stop that lab or choose a different port before continuing.

Create **compose.yaml** in a dedicated lab directory:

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

Start and inspect:

~~~bash
docker compose up -d
docker compose ps
docker compose exec -T vault vault status
docker compose exec -T vault vault secrets list
docker compose exec -T vault vault auth list
~~~

Expected: **Initialized = true**, **Sealed = false**, and the default dev server mounts are visible. The image tag is pinned to keep the exercise reproducible; this does not imply it is the latest Vault release.

**Permission note:** The **VAULT_TOKEN** variable inside the container is currently the dev root token, used to create mounts and policies. When simulating the application, you must override this variable with a restricted token. The root token bypasses many policy restrictions, skewing authorization test results.

### 3.2. Operational Conventions

In this lesson, commands of the form **docker compose exec -T vault vault ...** run the Vault CLI directly inside the container. This avoids requiring a host-installed Vault CLI and keeps examples independent of Windows, macOS, or Linux. When an HCL policy file is needed, save the policy on the host and use **docker compose cp** to copy it into the container.

Do not place root tokens, secret IDs, private keys, or real secret values into committed configuration files. The values in this lesson are mock data so you can inspect them via the CLI to learn response structures.

## 4. Enabling Secrets Engines at Separate Mounts

Before creating new mounts, always list existing mounts:

~~~bash
docker compose exec -T vault vault secrets list -detailed
~~~

On a fresh dev Vault, create four mounts:

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv kv-v2
docker compose exec -T vault vault secrets enable -path=lab-kv-sandbox kv-v2
docker compose exec -T vault vault secrets enable -path=lab-transit transit
docker compose exec -T vault vault secrets enable -path=lab-pki pki
docker compose exec -T vault vault secrets list -detailed
~~~

Observe the **Type** and **Options** columns: the two KV mounts must have KV version 2 (typically shown as **version:2**), Transit has type **transit**, and PKI has type **pki**. If a mount with the same name already exists, **secrets enable** returns an error; do not attempt to enable over an existing path.

### 4.1. Why Separate Mounts?

- **Separate processing models:** KV v2 provides versioned data; Transit encrypts with Vault-managed keys; PKI provides a certificate issuance interface. They do not share APIs or policies.
- **Separate lifecycles and configuration:** Each mount has its own tuning, such as maximum TTL for PKI or version retention for KV v2.
- **Separate exercise scope:** The **lab-kv-sandbox/** mount can be modified or disabled without losing data in **lab-kv/**.
- **Separate permissions:** A policy reading **lab-kv/data/apps/orders/config** does not automatically grant access to **lab-kv-sandbox/**, **lab-transit/**, or **lab-pki/**.

**Distinction:** Strings like **apps/orders/** and **apps/billing/** inside KV are logical key prefixes within the same mount, not two separate secrets engines. If you need independent mount-level configuration or administrative boundaries, create another mount; if you only need policies per key group, you can organize them under multiple prefixes of one mount.

## 5. Writing Sample KV v2 Data

### 5.1. Defining Naming Rules and Data

Suppose the lab simulates two applications: **orders-api** and **billing-api**. Create three secrets in **lab-kv/**:

| Logical key | Sample fields | Intended access |
| --- | --- | --- |
| **apps/orders/config** | app_name, base_url, timeout_ms | Orders API can read |
| **apps/orders/database** | jdbc_url, db_user, db_password | Orders API can read |
| **apps/billing/config** | app_name, provider_url, api_token | Only Billing API can read |

Key names are intentionally stable so CLI, policy, and Java examples reference the exact same paths. This is mock data; field names like **db_password** or **api_token** do not make demo values safe credentials for use in real applications.

Run the following commands with the dev root token:

~~~bash
docker compose exec -T vault vault kv put -mount=lab-kv apps/orders/config app_name=orders-api base_url=https://orders.example.invalid/api timeout_ms=1500
docker compose exec -T vault vault kv put -mount=lab-kv apps/orders/database jdbc_url=jdbc:postgresql://127.0.0.1:5432/orders_lab db_user=demo_reader db_password=demo-not-real
docker compose exec -T vault vault kv put -mount=lab-kv apps/billing/config app_name=billing-api provider_url=https://payments.example.invalid/api api_token=fake-billing-token
~~~

**example.invalid** is a domain intentionally reserved never to point to a real service; the two mock passwords/tokens cannot connect to any real system. The **kv put** command writes the full contents of a new version at the specified logical key.

Read back each secret and list keys:

~~~bash
docker compose exec -T vault vault kv get -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv get -mount=lab-kv apps/orders/database
docker compose exec -T vault vault kv get -mount=lab-kv apps/billing/config
docker compose exec -T vault vault kv list -mount=lab-kv apps/orders/
~~~

Expected: **config** and **database** appear when listing **apps/orders/**; each read returns the written fields. With real data, avoid listing or printing full secret values in logged or shared terminals.

### 5.2. Creating a Sandbox Mount Without Shared Data

Write a secret with the **same logical key** into **lab-kv-sandbox/**:

~~~bash
docker compose exec -T vault vault kv put -mount=lab-kv-sandbox apps/orders/config app_name=orders-sandbox base_url=https://sandbox.example.invalid/api timeout_ms=100
docker compose exec -T vault vault kv get -mount=lab-kv-sandbox apps/orders/config
docker compose exec -T vault vault kv get -mount=lab-kv apps/orders/config
~~~

The last two read commands must return different **app_name** and **timeout_ms** values, proving that mounts form independent boundaries. In code, simply mistyping a mount name can cause an application to read data from the wrong space even when the logical key is identical.

### 5.3. KV v2 Versions and Metadata

Read the initial version, patch one field, and inspect history:

~~~bash
docker compose exec -T vault vault kv get -version=1 -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv patch -mount=lab-kv apps/orders/config timeout_ms=2500
docker compose exec -T vault vault kv get -version=2 -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv metadata get -mount=lab-kv apps/orders/config
~~~

Expected: **version 1** has **timeout_ms = 1500**, **version 2** has **timeout_ms = 2500**, and the remaining fields retain their values because **kv patch** was used. If you ran write commands multiple times, the version number may be higher; never assume the latest version is always 2.

With KV v2:

- **vault kv get -mount=lab-kv apps/orders/config** is a convenient CLI syntax.
- The actual read API hits **GET /v1/lab-kv/data/apps/orders/config**.
- The metadata API lives at **/v1/lab-kv/metadata/apps/orders/config**.
- The **read** capability on data and **list/read** capabilities on metadata apply to **different endpoints**.

You can inspect the JSON structure:

~~~bash
docker compose exec -T vault vault kv get -format=json -mount=lab-kv apps/orders/config
~~~

In the KV v2 response, application data resides under **data.data**, while version information and creation timestamps reside under **data.metadata**. Do not confuse these JSON wrapper layers with the fields **app_name**, **base_url**, and **timeout_ms** themselves.

**Distinction from leases:** KV v2 versions are not token TTLs or leases. KV v2 stores static versioned secrets; reading a secret from KV v2 does not issue dynamic credentials with a **lease_id** as some other secrets engines do. Exercises on token/lease lifecycles should use tokens or an appropriate dynamic-secret engine.

## 6. Preparing Dedicated Data for Transit

Transit handles encryption and decryption without giving the application secret keys to manage on its own. It is a distinct engine; you cannot treat a Transit key as an entry in KV.

Create the **orders-lab** test key:

~~~bash
docker compose exec -T vault vault write -f lab-transit/keys/orders-lab
docker compose exec -T vault vault read lab-transit/keys/orders-lab
~~~

The **read** command returns **key metadata** such as the key version; it does not export the symmetric key material Vault uses for encryption. To test the encrypt API, Vault requires **Base64-encoded plaintext**. The string **cGluZy10ZXN0** is Base64 for the mock text **ping-test**:

~~~bash
docker compose exec -T vault vault write -field=ciphertext lab-transit/encrypt/orders-lab plaintext=cGluZy10ZXN0
~~~

The output is a ciphertext of the form **vault:v1:...**. Copy the actual returned value and replace **PASTE_CIPHERTEXT_HERE** in the command below:

~~~bash
docker compose exec -T vault vault write -field=plaintext lab-transit/decrypt/orders-lab ciphertext=PASTE_CIPHERTEXT_HERE
~~~

The returned value is **cGluZy10ZXN0**; Base64-decoding it yields **ping-test** again. If you test with an invented or truncated ciphertext, decryption will fail.

At the permission level, **lab-transit/encrypt/orders-lab** and **lab-transit/decrypt/orders-lab** normally require the **update** capability. A workload that only needs to encrypt should be granted encrypt permission alone, avoiding granting decrypt out of habit.

> Transit returns ciphertext via API and protects key material inside Vault. It does not replace read access controls on data, TLS in transit, or security controls where the application stores ciphertext.

## 7. Preparing Mock PKI

In the **lab-pki/** mount, create an internal lab CA and a certificate-issuing role. These certificates are **not trusted by browsers/JVMs by default** and are strictly for testing. Because generating a root CA or issuing certificates can involve private keys, avoid printing or saving private keys into logs.

Tune the mount's maximum TTL before generating the CA:

~~~bash
docker compose exec -T vault vault secrets tune -max-lease-ttl=8760h lab-pki
docker compose exec -T vault vault write -field=certificate lab-pki/root/generate/internal common_name=lab.internal ttl=8760h
~~~

Create a domain-restricted role and issue a one-hour test certificate:

~~~bash
docker compose exec -T vault vault write lab-pki/roles/lab-server allowed_domains=lab.internal allow_subdomains=true max_ttl=24h
docker compose exec -T vault vault write -field=certificate lab-pki/issue/lab-server common_name=orders.lab.internal ttl=1h
~~~

The issuance command prints only **certificate** to avoid accidentally displaying the private key in the terminal. In real integrations, the application or an agent must manage both the certificate **and private key** securely, deploy them to the right destination, and rotate them before expiration. Each call to the **issue** endpoint creates a new certificate; do not call it repeatedly just to inspect an older record.

**PKI lifecycle:** The validity period on a CA-signed certificate does not mean you can extend an already issued certificate using **vault lease renew**. Normally, a new certificate must be issued and deployed; revocation and CRL/OCSP distribution are separate PKI operational topics.

## 8. Policies and Data: Verifying Mount Boundaries

With sample data in place, now create a policy so the **orders-api** application can read only its two secrets in **lab-kv/**.

Create a **policies/** directory next to **compose.yaml**, then create **policies/orders-reader.hcl**:

~~~hcl
path "lab-kv/data/apps/orders/config" {
  capabilities = ["read"]
}

path "lab-kv/data/apps/orders/database" {
  capabilities = ["read"]
}
~~~

Load the policy into Vault:

~~~bash
docker compose cp policies/orders-reader.hcl vault:/tmp/orders-reader.hcl
docker compose exec -T vault vault policy write orders-reader /tmp/orders-reader.hcl
docker compose exec -T vault vault policy read orders-reader
~~~

The policy is written against KV v2 **API paths containing `data/`**, not merely the logical keys **apps/orders/config**. This policy grants no **create**, **update**, or **delete** permissions; nor does it grant access to Billing, sandbox, Transit, or PKI. It does not grant **list** on metadata, so listing via **kv list** may be denied even though **kv get** on a specific key succeeds.

### 8.1. Issuing an Application Token

Create a short-lived token attached to the policy:

~~~bash
docker compose exec -T vault vault token create -policy=orders-reader -ttl=15m -field=token
~~~

Temporarily store the resulting token in your practice shell's environment variable, never alongside source code:

~~~bash
# Bash / zsh: replace the placeholder with the newly created token
export LAB_APP_TOKEN="replace-with-issued-token"
~~~

~~~powershell
# PowerShell: replace the placeholder with the newly created token
$env:LAB_APP_TOKEN = "replace-with-issued-token"
~~~

Because Compose sets the root token in the container environment, each command testing application permissions must **override `VAULT_TOKEN`**:

~~~bash
docker compose exec -T -e VAULT_TOKEN="$LAB_APP_TOKEN" vault vault kv get -mount=lab-kv apps/orders/config
docker compose exec -T -e VAULT_TOKEN="$LAB_APP_TOKEN" vault vault kv get -mount=lab-kv apps/orders/database
docker compose exec -T -e VAULT_TOKEN="$LAB_APP_TOKEN" vault vault kv get -mount=lab-kv apps/billing/config
docker compose exec -T -e VAULT_TOKEN="$LAB_APP_TOKEN" vault vault kv get -mount=lab-kv-sandbox apps/orders/config
docker compose exec -T -e VAULT_TOKEN="$LAB_APP_TOKEN" vault vault kv put -mount=lab-kv apps/orders/config timeout_ms=999
~~~

In **PowerShell**, replace **"$LAB_APP_TOKEN"** in the commands above with **"$env:LAB_APP_TOKEN"**.

Expected results:

| Test with orders-reader token | Expected result | Explanation |
| --- | --- | --- |
| Read **lab-kv/apps/orders/config** | Success | Policy grants **read** on the corresponding API data path |
| Read **lab-kv/apps/orders/database** | Success | Read access granted for this exact key |
| Read **lab-kv/apps/billing/config** | **403 permission denied** | No policy for Billing |
| Read **lab-kv-sandbox/apps/orders/config** | **403 permission denied** | Different mount despite identical logical key |
| Write **lab-kv/apps/orders/config** | **403 permission denied** | No write capability |

Error codes may differ if the token has expired, the mount does not exist, or the command is malformed. With a valid token, the unauthorized operations above typically return **403**. If every operation succeeds, check whether you are accidentally using the **root token** instead of the restricted token.

### 8.2. Preparing an AppRole Option for Workloads

The directly issued token above is handy for verifying policies, but when practicing workload authentication you can enable a dedicated AppRole **auth mount**:

~~~bash
docker compose exec -T vault vault auth enable -path=lab-approle approle
docker compose exec -T vault vault write auth/lab-approle/role/orders-app token_policies=orders-reader token_ttl=15m token_max_ttl=1h secret_id_ttl=30m secret_id_num_uses=1
docker compose exec -T vault vault read -field=role_id auth/lab-approle/role/orders-app/role-id
docker compose exec -T vault vault write -f -field=secret_id auth/lab-approle/role/orders-app/secret-id
~~~

**role_id** and **secret_id** are used to log in at **auth/lab-approle/login** to receive a token carrying the **orders-reader** policy. The secret ID in this example has only one use; when re-authenticating, a fresh secret ID must be issued. Do not commit or log these values. AppRole is a straightforward way to learn application identity; in Kubernetes/cloud environments, corresponding workload-identity auth methods can be used.

**Note:** **vault auth enable** also cannot be run twice on the same mount. When re-running bootstrap, check **vault auth list** first; do not add a duplicate auth mount at the same path.

## 9. Reading Sample Data with Spring Vault

The data is ready for a Java program to connect to Vault. The example below uses **VaultTemplate** and the **orders-reader** token passed from the runtime environment. For Maven/Gradle projects, declare **org.springframework.vault:spring-vault-core** with a managed version compatible with your project's Spring Framework/Spring Boot version.

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class OrdersSecretCheck {
    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("VAULT_TOKEN");

        if (address == null || address.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException("Missing VAULT_ADDR or VAULT_TOKEN");
        }

        VaultEndpoint endpoint = VaultEndpoint.from(URI.create(address));
        VaultTemplate template = new VaultTemplate(
                endpoint, new TokenAuthentication(token));

        Versioned<Map<String, Object>> config = template
                .opsForVersionedKeyValue("lab-kv")
                .get("apps/orders/config");

        if (config == null || config.getData() == null) {
            throw new IllegalStateException("Orders config does not exist");
        }

        Map<String, Object> fields = config.getData();
        if (!"orders-api".equals(fields.get("app_name"))) {
            throw new IllegalStateException("Unexpected sample secret");
        }

        // Print field names only; do not print passwords, tokens, or the entire response.
        System.out.println("Found fields: " + fields.keySet());
    }
}
~~~

Example environment variable setup on the host:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="$LAB_APP_TOKEN"
~~~

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = $env:LAB_APP_TOKEN
~~~

With the initialized data, the program should read **lab-kv/apps/orders/config** and print the field names. Calling **opsForVersionedKeyValue("lab-kv")** for KV v2 ensures Spring Vault uses the **data/** endpoint matching the policy. Do not change only the logical key when switching to another mount; you must select the exact mount name as well.

When moving to AppRole, replace direct **TokenAuthentication** with **AppRoleAuthentication** configuration and proper session management (**SessionManager** when handling the token lifecycle yourself). The static token example only serves as a smoke test; it does not handle token expiration or revocation on its own.

## 10. Repeating Bootstrap, Troubleshooting, and Cleanup

### 10.1. Safe Bootstrap Order

You can keep a **list of bootstrap commands containing no real secrets** in your own lab notes. A clean initialization should follow this order:

1. **Start Vault**, check status/health, and confirm you are connected to the intended lab.
2. **List mounts**, creating the primary KV v2, sandbox KV, Transit, and PKI mounts if not already present.
3. **Write mock data** to each logical key, then verify expected values/versions.
4. **Create the Transit key** and CA/PKI role, avoiding unintentionally repeating CA generation.
5. **Write policies**, create restricted tokens or AppRoles, and verify allowed and denied operations.
6. **Run the VaultTemplate smoke test**, recording test results without secrets.

These commands are **not fully idempotent**. Re-running **secrets enable** on the same path throws an error; **kv put** or **kv patch** creates extra versions; regenerating a root CA can alter PKI state; issuing another certificate creates a new certificate. Therefore, when re-running, check current state first and only re-run commands intentionally.

### 10.2. Troubleshooting Table

| Symptom | Common cause | How to check |
| --- | --- | --- |
| **connection refused/timeout** | Vault not running, wrong port/address | **docker compose ps**, **vault status** |
| **404** when reading KV | Wrong mount, key doesn't exist, or wrong KV v1/v2 endpoint | **vault secrets list -detailed**, **vault kv get -mount=...** |
| **403** when reading KV | Expired token, wrong token, or missing **read** capability on **data/** | **vault token lookup**, **vault policy read orders-reader** |
| Reading Billing secret succeeds with Orders token | Using root token or overly broad policy | Inspect **VAULT_TOKEN** and attached token policies |
| **kv list** denied while **kv get** succeeds | Policy only grants data read, missing metadata list | Check **lab-kv/metadata/...** and the **list** capability |
| Transit decrypt invalid | Incomplete ciphertext, wrong key/mount, or lacking permission | Use the exact generated ciphertext and correct mount |
| PKI refuses certificate issuance | Common name violates role or TTL exceeds limit | **vault read lab-pki/roles/lab-server** |
| Data missing after restart | Dev Vault uses in-memory storage | Recreate mounts and re-seed in order |

**Observability rule:** In Java applications, logs should record operation, logical path, HTTP status, and duration. Never log passwords, raw Vault responses, secret IDs, private keys, or sensitive plaintext/ciphertext values. HTTP **403** is usually an identity/authorization error, so infinite retries will not fix a policy.

### 10.3. Cleaning Up the Lab

If you only want to remove the sandbox area, run the command below **after confirming** the mount name points to the lab environment:

~~~bash
docker compose exec -T vault vault secrets disable lab-kv-sandbox
~~~

The **secrets disable** command unmounts the engine and deletes data managed at that mount; never use it to clean up a single key on a Vault containing real data. To recreate the sandbox:

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv-sandbox kv-v2
docker compose exec -T vault vault kv put -mount=lab-kv-sandbox apps/orders/config app_name=orders-sandbox base_url=https://sandbox.example.invalid/api timeout_ms=100
~~~

Shut down the entire dev lab:

~~~bash
docker compose down
~~~

When restarting the dev server, mounts, data, policies, and tokens created in the previous session may be lost due to in-memory storage. For non-dev setups with persistent storage, never assume **compose down** or deleting volumes is harmless.

## 11. Practice Exercises and Completion Criteria

**Exercise A — Environment Isolation.** Create **lab-kv-team-b/** (KV v2), write the logical key **apps/orders/config** with **app_name=orders-team-b**, and prove that updating the new mount does not change **lab-kv/apps/orders/config**.

**Exercise B — Least-Privilege Policy.** Create a policy allowing Billing to read only **lab-kv/data/apps/billing/config**, issue a new token, and verify: reading Billing succeeds, reading Orders is denied, and writing Billing is denied.

**Exercise C — Metadata.** Read the versions and history of **apps/orders/config**, and identify why **kv list** requires **metadata/** permission distinct from **data/** read permission. Add the single required **list** permission to an exercise-specific policy and re-test.

**Exercise D — Transit/PKI.** Encrypt and decrypt **ping-test** using the **orders-lab** key; use the **lab-server** role to request a certificate for **orders.lab.internal**. Try a common name outside **lab.internal** and explain why Vault rejects it.

**Exercise E — Java Application.** Run the **VaultTemplate** snippet using the Orders token and verify it reads the configuration. Change the mount name to **lab-kv-sandbox**, record the result under the current policy, and explain the significance of **mount isolation**.

End-of-lesson checklist:

- [ ] Four independent mounts exist: **lab-kv**, **lab-kv-sandbox**, **lab-transit**, **lab-pki**.
- [ ] Orders/Billing data is written with mock values and read back properly via KV v2.
- [ ] Identical key names across two KV mounts return different data.
- [ ] At least two versions of a KV v2 secret exist, and metadata is viewable.
- [ ] A Transit key and a PKI role are created for the lab.
- [ ] The Orders token can read only its authorized secrets; unauthorized operations are denied.
- [ ] **VaultTemplate** reads data with the restricted token and does not print secret values to logs.
- [ ] You know which commands must not be repeated arbitrarily and how to recreate a clean lab.

**Learning takeaway:** A reliable Spring Vault lab starts with mount naming and mock data organization. When KV v2, Transit, PKI, and auth methods have clear boundaries, you can test permissions, token/lease lifecycles, connection errors, and **VaultTemplate** operations without confusing engines, environments, or data across workloads.
