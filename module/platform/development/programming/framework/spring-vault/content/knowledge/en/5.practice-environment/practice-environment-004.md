# Preparing Tokens or Roles with Appropriate Permissions for Examples

## 1. Objectives and Learning Scenario

When a Java application uses **Spring Vault** and **VaultTemplate** to access HashiCorp Vault, knowing the right URL and secret path is not enough. Every request requires an identity accepted by Vault and a **policy** permitting the operation on the exact API path. An application can authenticate successfully yet still receive **403 permission denied** if the token lacks the proper permissions.

This lesson belongs to the **Practice Environment** chapter and focuses on **preparing tokens or auth roles** to run controlled examples. The examples use KV v2, Transit encryption, and PKI while laying the groundwork for lessons on token/lease lifecycles, error handling, observability, and integration testing.

After this lesson, you will be able to:

1. Distinguish between a **token**, **Vault policy**, **auth method**, **AppRole role**, and **secrets engine role**.
2. Write least-privilege policies for a workload reading KV v2, a workload encrypting with Transit, and a workload issuing PKI certificates.
3. Create short-lived tokens for smoke tests, verifying one permitted operation and one operation that must be denied.
4. Create an AppRole with **role_id** and **secret_id**, log in to obtain a client token, and explain how the token receives its policies.
5. Use restricted tokens with **VaultTemplate** without embedding a root token or secret ID in source code.
6. Inspect TTLs, test renew/revoke, distinguish token permissions from dynamic secret leases, and diagnose errors by root cause.

**Safety boundary:** Values in this lesson are strictly for a local Vault containing mock data in a lab environment. HTTP, fixed root tokens, and printing tokens to the terminal in illustrative commands are unsuitable for real environments. Do not commit tokens, role secret IDs, unseal keys, private keys, or secret data to Git.

## 2. How Do Tokens, Roles, and Policies Relate?

| Concept | Role | Lesson example |
| --- | --- | --- |
| **Vault policy** | Specifies which capabilities apply to which API paths | **orders-reader** allows **read** on KV v2 |
| **Client token** | Credential sent when calling the Vault API; carries policies and lifecycle attributes | Test token with a 15-minute TTL |
| **Auth method** | Authentication mechanism used to obtain a client token | **token/**, **AppRole**, Kubernetes, JWT/OIDC, cloud auth |
| **AppRole role** | Configures how a workload receives tokens, including policies, TTLs, secret ID limits, etc. | **orders-api** in the **lab-approle/** mount |
| **PKI engine role** | Constrains data issued by PKI, such as certificate domains/TTLs | **lab-server** under **lab-pki/roles/** |
| **Transit key** | Key managed by Transit for encryption/decryption | **orders-lab** in the **lab-transit/** mount |

**A role does not replace a policy.** An AppRole role specifies which policies are attached to a token upon login; Vault then evaluates the **token's capabilities on the called path**. A PKI role is a configuration *of the certificate-issuing engine*: callers still need a Vault policy for the corresponding issuance endpoint.

~~~mermaid
flowchart LR
    A["Java workload<br/>orders-api"] -->|"role_id + secret_id"| B["auth/lab-approle/login"]
    B -->|"client token"| C["Vault API"]
    P["Policy orders-reader"] -. "attached to token" .-> C
    C -->|"read lab-kv/data/apps/orders/config"| D["KV v2 secret"]
    C -. "write/billing/transit<br/>denied" .-> E["Paths outside policy"]
~~~

A token carrying the **default** policy may be allowed to inspect its own token metadata or manage its own session depending on Vault configuration, but **default does not grant read access to arbitrary secrets**. Conversely, the **root token** carries broad special privileges and never represents application workloads.

## 3. Preparing the Lab and Sample Data

### 3.1. Prerequisites

This lesson uses Vault dev mode in Docker with a service named **vault** and host port **127.0.0.1:8200**. Minimal Compose configuration:

~~~yaml
services:
  vault:
    image: hashicorp/vault:1.19.0
    command: server -dev -dev-listen-address=0.0.0.0:8200
    cap_add:
      - IPC_LOCK
    environment:
      VAULT_ADDR: http://127.0.0.1:8200
      VAULT_DEV_ROOT_TOKEN_ID: dev-root-only
      VAULT_TOKEN: dev-root-only
    ports:
      - "127.0.0.1:8200:8200"
    restart: "no"
~~~

Run these commands inside the directory containing **compose.yaml**:

~~~bash
docker compose up -d
docker compose exec -T vault vault status
docker compose exec -T vault vault secrets list -detailed
docker compose exec -T vault vault auth list
~~~

Expected: Vault shows **Initialized: true**, **Sealed: false**. Commands of the form **docker compose exec -T vault vault ...** run the Vault CLI **inside the container**, where the dev root token is preset so the administrator can configure the lab. The application-testing steps in later sections **override the default token**; otherwise, permission checks can easily yield misleading results.

The examples below assume the following mounts and resources exist:

| Mount/resource | API path used | Purpose |
| --- | --- | --- |
| KV v2 mount **lab-kv/**, key **apps/orders/config** | **lab-kv/data/apps/orders/config** | Orders API reads configuration |
| KV v2 key **apps/billing/config** | **lab-kv/data/apps/billing/config** | Data used to test unauthorized access |
| Transit mount **lab-transit/**, key **orders-lab** | **lab-transit/encrypt/orders-lab** | Worker performs encryption |
| PKI mount **lab-pki/**, role **lab-server** | **lab-pki/issue/lab-server** | Job requests certificates |

If a mount **does not yet exist**, initialize it in a clean lab Vault with the corresponding commands below. **Do not re-run enable commands** for mounts that already exist; do not regenerate a root CA on an environment containing data you want to keep:

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv kv-v2
docker compose exec -T vault vault kv put -mount=lab-kv apps/orders/config app_name=orders-api timeout_ms=1500
docker compose exec -T vault vault kv put -mount=lab-kv apps/billing/config app_name=billing-api api_token=fake-demo-token

docker compose exec -T vault vault secrets enable -path=lab-transit transit
docker compose exec -T vault vault write -f lab-transit/keys/orders-lab

docker compose exec -T vault vault secrets enable -path=lab-pki pki
docker compose exec -T vault vault secrets tune -max-lease-ttl=8760h lab-pki
docker compose exec -T vault vault write -field=certificate lab-pki/root/generate/internal common_name=lab.internal ttl=8760h
docker compose exec -T vault vault write lab-pki/roles/lab-server allowed_domains=lab.internal allow_subdomains=true max_ttl=24h
~~~

If your lab is already set up, skip the corresponding initialization commands and use **vault secrets list -detailed**, **vault kv get**, and **vault read** to verify state. The examples intentionally use **example data**; the PKI role only issues names under the mock domain **lab.internal**.

## 4. Designing Permissions Before Creating Tokens

Choose three workloads with distinct needs. Scoping permissions to actual operations makes errors much easier to spot than issuing one all-powerful token.

| Workload | Policy | Permitted | Must be denied |
| --- | --- | --- | --- |
| **orders-api** | **orders-reader** | Read **lab-kv/data/apps/orders/config** | Write KV, read Billing, use Transit, issue certificates |
| **orders-worker** | **transit-encryptor** | Update **lab-transit/encrypt/orders-lab** | Transit decrypt, read KV, modify keys |
| **certificate-job** | **pki-issuer** | Update **lab-pki/issue/lab-server** | Modify PKI role, issue via another role, read KV |

In Vault policies, the **update** capability is commonly required for **Transit encrypt/decrypt** and **PKI issue** endpoints, even though conceptually those operations mean encrypting or issuing. Do not guess that every "read-like" operation uses GET; always match the **API method** and **actual path**.

### 4.1. KV v2 Read Policy for Orders

Create **policies/orders-reader.hcl** on the host:

~~~hcl
path "lab-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

The **data/** segment is crucial for **KV v2**. In the CLI, learners may run:

~~~bash
vault kv get -mount=lab-kv apps/orders/config
~~~

but Vault actually handles the API path **GET /v1/lab-kv/data/apps/orders/config**. If a policy specifies only **lab-kv/apps/orders/config**, the token will not have permission to read KV v2 as expected.

**Do not add the `list` capability** merely to read a known key. If an exercise requires listing keys via **vault kv list**, you must grant **list** on the corresponding paths under **lab-kv/metadata/**. Avoid granting broad **lab-kv/metadata/** access just to fix a read command.

### 4.2. Encrypt-Only Policy for Transit

Create **policies/transit-encryptor.hcl**:

~~~hcl
path "lab-transit/encrypt/orders-lab" {
  capabilities = ["update"]
}
~~~

Notice **lab-transit/decrypt/orders-lab** is omitted because in this mock scenario the worker only encrypts and sends ciphertext to another component. There is also no permission on **lab-transit/keys/orders-lab** to create, modify, or delete keys.

### 4.3. Role-Scoped Certificate Issuance Policy

Create **policies/pki-issuer.hcl**:

~~~hcl
path "lab-pki/issue/lab-server" {
  capabilities = ["update"]
}
~~~

The policy only permits calling the **lab-server** role endpoint. The **PKI role** itself enforces domain restrictions, validity limits, and issuance constraints. Therefore, you must inspect **both** the policy and the role; a broad policy does not substitute for strict role configuration.

### 4.4. Loading and Inspecting Policies

After creating the files in **policies/**:

~~~bash
docker compose cp policies/orders-reader.hcl vault:/tmp/orders-reader.hcl
docker compose cp policies/transit-encryptor.hcl vault:/tmp/transit-encryptor.hcl
docker compose cp policies/pki-issuer.hcl vault:/tmp/pki-issuer.hcl

docker compose exec -T vault vault policy write orders-reader /tmp/orders-reader.hcl
docker compose exec -T vault vault policy write transit-encryptor /tmp/transit-encryptor.hcl
docker compose exec -T vault vault policy write pki-issuer /tmp/pki-issuer.hcl

docker compose exec -T vault vault policy read orders-reader
docker compose exec -T vault vault policy read transit-encryptor
docker compose exec -T vault vault policy read pki-issuer
~~~

The **vault policy write** commands create or update named policy definitions; they do not automatically issue tokens to workloads. You do not need explicit **deny** rules for every other path: Vault denies by default any operation not permitted by policy. When testing, verify what other policies may be attached to the token to avoid unintended permission accumulation.

## 5. Option 1: Short-Lived Tokens for Smoke Testing

Directly issued tokens are convenient while learning the API or running manual checks. This is the simplest step to prove policies work before adding the complexity of AppRole.

### 5.1. Issuing a Token per Workload

The commands below run with the root token **only inside the lab administration container**:

~~~bash
docker compose exec -T vault vault token create -policy=orders-reader -ttl=15m -field=token
docker compose exec -T vault vault token create -policy=transit-encryptor -ttl=15m -field=token
docker compose exec -T vault vault token create -policy=pki-issuer -ttl=15m -field=token
~~~

Each command prints **a distinct token**. Tokens usually also receive the **default policy** unless explicitly excluded by the creator; the default policy does not automatically permit reading arbitrary secrets. Requested TTLs may be capped by Vault configuration, auth/token roles, or the parent token, so **check the actual TTL** after creation.

To avoid mixing up the three credentials, assign distinct shell variables. On **bash/zsh**, fill in the tokens you received into the placeholders:

~~~bash
export ORDERS_TOKEN="<orders-reader-token>"
export ENCRYPT_TOKEN="<transit-encryptor-token>"
export PKI_TOKEN="<pki-issuer-token>"
~~~

On **PowerShell**:

~~~powershell
$env:ORDERS_TOKEN = "<orders-reader-token>"
$env:ENCRYPT_TOKEN = "<transit-encryptor-token>"
$env:PKI_TOKEN = "<pki-issuer-token>"
~~~

This is a manual lab operation. For production, never copy tokens through documents, chat, issue trackers, screenshots, or committed configuration files. Prevent command history or CI logs from recording credential values.

### 5.2. Overriding the Default Root Token When Testing Permissions

Because **compose.yaml** sets **VAULT_TOKEN=dev-root-only** in the container, use **-e** to pass the **workload token** when invoking the CLI. With bash/zsh:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$ORDERS_TOKEN" vault vault kv get -mount=lab-kv apps/orders/config
docker compose exec -T -e "VAULT_TOKEN=$ORDERS_TOKEN" vault vault kv get -mount=lab-kv apps/billing/config
docker compose exec -T -e "VAULT_TOKEN=$ORDERS_TOKEN" vault vault kv put -mount=lab-kv apps/orders/config timeout_ms=9999
~~~

In PowerShell, replace **"$ORDERS_TOKEN"** with **"$env:ORDERS_TOKEN"** inside **VAULT_TOKEN=...**. For example:

~~~powershell
docker compose exec -T -e "VAULT_TOKEN=$env:ORDERS_TOKEN" vault vault kv get -mount=lab-kv apps/orders/config
~~~

Expected results:

| Request with Orders token | Result | Why? |
| --- | --- | --- |
| Read **apps/orders/config** | Success | Policy grants **read** on the matching KV v2 path |
| Read **apps/billing/config** | **403 permission denied** | Billing is outside the policy |
| Write **apps/orders/config** | **403 permission denied** | Policy has no write capability |

The **kv put** test is intentionally denied and must not modify the secret. If the write succeeds, check which token is being passed into the container and inspect the token's policies—especially whether the **root token** or another broad policy was used by mistake.

### 5.3. Testing Transit and PKI with Role-Appropriate Tokens

**Transit** accepts Base64-encoded plaintext. The value **cGluZy10ZXN0** is Base64 for the test string **ping-test**:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$ENCRYPT_TOKEN" vault vault write -field=ciphertext lab-transit/encrypt/orders-lab plaintext=cGluZy10ZXN0
~~~

A successful call returns ciphertext shaped like **vault:v1:...**. The **transit-encryptor** token has no decryption permission; even holding valid ciphertext, calling **lab-transit/decrypt/orders-lab** is denied unless **update** is granted on that path.

**PKI** prints only the certificate field (public key) to avoid printing the private key in the terminal:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$PKI_TOKEN" vault vault write -field=certificate lab-pki/issue/lab-server common_name=orders.lab.internal ttl=1h
~~~

If the PKI role and CA are configured, the output is a PEM certificate. The full issuance API response may include the **private key**; never save the raw response to logs. Issuance creates a new certificate and should not be repeated indiscriminately during testing.

**Note:** A PKI error such as **common_name not allowed by role** is not necessarily a policy permission error; distinguish permission to call the API from input data violating engine constraints.

## 6. Option 2: AppRole for Workload Identity

Manual tokens help validate policies. For applications that need to authenticate themselves, **AppRole** lets you define a **role** and use a **role_id + secret_id** pair to obtain a client token carrying the corresponding policies.

### 6.1. Creating an Isolated Auth Mount

Inspect auth mounts:

~~~bash
docker compose exec -T vault vault auth list
~~~

If **lab-approle/** does not exist yet, enable it:

~~~bash
docker compose exec -T vault vault auth enable -path=lab-approle approle
~~~

The mount name **lab-approle/** is an example; the exact login path will be **auth/lab-approle/login**. Do not confuse this mount with the **lab-kv/** secrets engine or the PKI role **lab-pki/roles/lab-server**.

### 6.2. Defining Roles Attached to Policies

Create three separate AppRole roles. Here **secret_id_num_uses=1** helps observe single-use secret ID behavior in the lab:

~~~bash
docker compose exec -T vault vault write auth/lab-approle/role/orders-api bind_secret_id=true token_policies=orders-reader token_ttl=15m token_max_ttl=1h secret_id_ttl=30m secret_id_num_uses=1

docker compose exec -T vault vault write auth/lab-approle/role/orders-worker bind_secret_id=true token_policies=transit-encryptor token_ttl=15m token_max_ttl=1h secret_id_ttl=30m secret_id_num_uses=1

docker compose exec -T vault vault write auth/lab-approle/role/certificate-job bind_secret_id=true token_policies=pki-issuer token_ttl=15m token_max_ttl=1h secret_id_ttl=30m secret_id_num_uses=1
~~~

Each parameter has a specific meaning:

| Parameter | Meaning |
| --- | --- |
| **bind_secret_id=true** | Requires a secret ID during AppRole login |
| **token_policies** | List of policies applied to the issued **client token** |
| **token_ttl=15m** | Initial requested TTL for the token |
| **token_max_ttl=1h** | Upper limit on token lifetime/renewal per role and Vault configuration |
| **secret_id_ttl=30m** | Duration during which the secret ID remains valid for login |
| **secret_id_num_uses=1** | A secret ID can be used for only one successful login |

Changing **token_policies** on a role affects tokens generated by future logins; do not assume the policy set attached to existing tokens changes automatically when the role changes. Conversely, modifying the **contents of a policy** can affect authorization decisions when tokens referencing that policy make subsequent requests.

### 6.3. Retrieving Role ID, Secret ID, and Logging In

The administrator can read **role_id** and generate a fresh **secret_id** for the Orders API:

~~~bash
docker compose exec -T vault vault read -field=role_id auth/lab-approle/role/orders-api/role-id
docker compose exec -T vault vault write -f -field=secret_id auth/lab-approle/role/orders-api/secret-id
~~~

**role_id** identifies the role, while **secret_id** is sensitive material that must be protected like a credential. In the lab, store both values in shell environment variables:

~~~bash
export LAB_ROLE_ID="<read-role-id>"
export LAB_SECRET_ID="<generated-secret-id>"
~~~

On PowerShell:

~~~powershell
$env:LAB_ROLE_ID = "<read-role-id>"
$env:LAB_SECRET_ID = "<generated-secret-id>"
~~~

Call the **login endpoint without a root token**. The bash/zsh example below overrides **VAULT_TOKEN** inside the container with an empty value so it does not rely on the admin token:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=" vault vault write -format=json auth/lab-approle/login role_id="$LAB_ROLE_ID" secret_id="$LAB_SECRET_ID"
~~~

On PowerShell:

~~~powershell
docker compose exec -T -e "VAULT_TOKEN=" vault vault write -format=json auth/lab-approle/login role_id="$env:LAB_ROLE_ID" secret_id="$env:LAB_SECRET_ID"
~~~

In the returned JSON, inspect **auth.client_token**, **auth.policies**, **auth.lease_duration**, and **auth.renewable**. Use the newly received **client token** to test reading KV as in section 5.2; do not use the root token. Do not save the JSON response to a file or log because it contains the token.

**Mandatory test:** Reuse the same **secret_id** to log in a second time. Because the role sets **secret_id_num_uses=1**, the second login must be rejected. This does **not** mean the client token obtained from the first login immediately expires; the token has its own TTL and revocation mechanism. When the application needs to log in again, a new secret ID must be issued through a secure distribution workflow.

### 6.4. Workload Authentication in Operational Environments

AppRole fits certain environments, yet provisioning and protecting **secret_id** remains a separate design responsibility. When services run in Kubernetes or a cloud platform, consider an auth method grounded in real workload identity (such as Kubernetes, JWT/OIDC, or cloud auth methods). Those methods also issue client tokens, and policies must still restrict permissions based on actual need.

In production, you should manage credential rotation, revocation, lifetimes, workload scoping, distribution channels, and audit trails. Never hardcode a secret ID inside a JAR, Docker image, committed YAML, or pipeline output.

## 7. Using Restricted Tokens with VaultTemplate

To verify the permission setup from Java, start with a short-lived **orders-reader** token. This example uses the **Spring Vault Core** library, Maven/Gradle coordinates **org.springframework.vault:spring-vault-core**, at a version compatible with your project's Spring stack.

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class OrdersVaultSmokeTest {
    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("VAULT_TOKEN");
        if (address == null || address.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "Missing VAULT_ADDR or VAULT_TOKEN");
        }

        VaultEndpoint endpoint =
                VaultEndpoint.from(URI.create(address));
        VaultTemplate template =
                new VaultTemplate(endpoint, new TokenAuthentication(token));

        Versioned<Map<String, Object>> secret = template
                .opsForVersionedKeyValue("lab-kv")
                .get("apps/orders/config");
        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Config not found");
        }

        // Log field names, do not print secret values.
        System.out.println("Fields: " + secret.getData().keySet());
    }
}
~~~

Set environment variables on the host running the application:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="$ORDERS_TOKEN"
~~~

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = $env:ORDERS_TOKEN
~~~

If the policy, KV mount, and token are valid, the program prints the field names inside **apps/orders/config**. **VaultTemplate** calls the corresponding KV v2 endpoint **lab-kv/data/apps/orders/config**, matching the written policy.

Try changing the logical key in code to **apps/billing/config**: the request must be denied because the token lacks permission. This is a practical test of least privilege; you do not need a large Spring Boot application to observe policy enforcement errors.

**For AppRole**, use Spring Vault's **AppRoleAuthentication** component with **role_id/secret_id** configuration, the exact auth mount, and an appropriate **SessionManager**. The direct **TokenAuthentication** example is only for smoke tests: an expired or revoked token will cause subsequent requests to fail, and the program will not automatically re-authenticate.

In real environments, addresses typically use HTTPS; the JVM/HTTP client must trust the CA and verify hostnames. Swapping tokens is not a fix for TLS errors.

## 8. Token Lifecycles, Leases, and Revocation

### 8.1. Inspecting an Active Token

With the Orders token in bash/zsh:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$ORDERS_TOKEN" vault vault token lookup
~~~

Inspect fields such as **policies**, **ttl**, **renewable**, and **creation_time** when available. A token can carry multiple policies; effective permissions are the evaluated result of the policies attached to the token along with other Vault controls.

If the token is renewable, you can test:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$ORDERS_TOKEN" vault vault token renew -increment=10m
~~~

Renewal is **not guaranteed to succeed**: a token may be non-renewable, exceed **max_ttl**, already be expired, or have been revoked. The example tokens were created with short TTLs to observe this behavior; never assume every token can stay alive indefinitely via renewal.

To proactively revoke the Orders token in the lab using admin privileges:

~~~bash
docker compose exec -T vault vault token revoke "<orders-reader-token>"
~~~

Replace the placeholder with the real token while practicing. After revocation, try reading KV with the old token and inspect the error. Do not keep reusing a revoked token; if you need to test again, issue a new token. Passing tokens on the command line can expose them via process inspection; use this simple command only in the lab. In operational environments, consider revocation workflows via token accessors and proper secret management tooling.

### 8.2. A Secret ID Is Not a Client Token

| Component | What is it used for? | What happens when expired/revoked? |
| --- | --- | --- |
| **AppRole role_id** | Identifies the AppRole role | Not a token for accessing Vault APIs |
| **AppRole secret_id** | Combined with `role_id` to log in | Expired/exhausted secret ID causes the next login to fail |
| **Client token** | Authenticates each request after login | Expired/revoked token causes requests to be rejected |
| **Dynamic secret lease_id** | Manages lifecycle of dynamic secrets from supported engines | Lease may have its own TTL and renew/revoke behavior |
| **KV v2 version** | Points to a static data version of a key | Not a TTL or lease granted to the client |

If using the **database secrets engine** to issue dynamic usernames/passwords, Vault may return a **lease_id** and **lease_duration**. That is the lifecycle of the issued secret, distinct from the lifecycle of the token used to request it. This lesson has not enabled a database engine, so do not invent leases for KV v2.

### 8.3. Permissions Can Change While a Token Is Still Alive

Two administrative changes have different effects:

- **Modifying the contents of the `orders-reader` policy**: authorization decisions for subsequent requests may change for tokens currently carrying that policy.
- **Modifying the AppRole role to attach a different policy**: tokens issued by future logins receive the new policy set; already issued tokens retain the policy names attached at issuance time unless replaced or revoked.

In practice exercises, prefer creating a new test policy or token rather than editing a policy shared by multiple workloads, so tests do not cause unexpected side effects.

## 9. Diagnosing Authorization and Authentication Errors

| Symptom | What to distinguish | How to check |
| --- | --- | --- |
| **403** when reading KV v2 | Invalid token, missing policy, or wrong **data/** path | Inspect active token, **vault policy read**, API path |
| **403** when writing KV while reading succeeds | Expected if the role only has **read** | Verify capabilities; do not expand permissions unnecessarily |
| **403** on Transit decrypt | Token only has encrypt permission | Check path **lab-transit/decrypt/orders-lab** |
| Second AppRole login fails | **secret_id_num_uses=1** or secret ID TTL expired | Issue new secret ID; inspect role configuration |
| **404** when reading a secret | Mount/key/version does not exist or wrong path | **vault secrets list**, **vault kv get -mount=...** |
| PKI rejects domain name | PKI role disallows the common name | Inspect **lab-pki/roles/lab-server** |
| **connection refused/timeout** | Cannot reach Vault; not a policy error yet | Docker, **VAULT_ADDR**, port, firewall |
| TLS/certificate error | Untrusted CA or invalid hostname | Trust store, certificate SAN, URL |
| Every secret is readable despite narrow policy | Usually using root token or another overly broad token | Check environment variables and token policies |

Do not assume every error is **403**: a valid token reading a non-existent key may receive an empty/404 response depending on the API/client. Conversely, with an unauthorized token, Vault may return 403 before confirming whether the key exists.

Details worth recording in application logs when handling errors: operation type, logical path, HTTP code, request duration, retry attempt, and correlation ID. Never log the full Vault response if it risks containing secrets, tokens, private keys, or sensitive configuration values.

## 10. Integration Testing and Long-Term Permission Organization

With **Testcontainers VaultContainer** or an isolated dev Vault in CI, initialize mounts, policies, and mock data in the proper order, then run tests using each workload's own token. Keep a privileged bootstrap account separate from the accounts used in business-logic tests.

A useful test suite covers:

1. **orders-api** authenticates properly and reads **apps/orders/config** successfully via **VaultTemplate**.
2. The same Orders token cannot write **apps/orders/config** and cannot read **apps/billing/config**.
3. **orders-worker** calls Transit encrypt successfully while decrypt is denied; no permission to view key material is needed.
4. **certificate-job** requests a certificate for **orders.lab.internal** through the proper PKI role; disallowed common names are rejected by PKI constraints.
5. An expired/revoked token yields a clear error response, and the session manager (if configured) responds according to the authentication strategy.
6. A single-use AppRole secret ID cannot log in a second time; the already issued token retains its own lifecycle.
7. Vault connection loss or an untrusted CA is not misreported as a policy error; retries are bounded and do not leak credentials.

Tests must be independent of manually created learner tokens and must never connect to a real Vault instance. In multi-environment systems, separate application identities, mounts/namespaces, or Vault clusters along appropriate administrative boundaries; permissions in dev mode serve only as a model to validate your design, not a replacement for production security reviews.

### 10.1. Checklist Before Issuing Credentials to an Application

- [ ] Clearly identified which workload needs KV read, Transit encrypt/decrypt, or PKI issue.
- [ ] Policy includes the **exact API path** and capabilities, especially **data/** for KV v2.
- [ ] Each workload uses its own token/role; no root token is used in Java.
- [ ] TTL, renewal, and re-login behavior match the workload's lifetime.
- [ ] Secret IDs, tokens, and private keys are distributed and stored securely.
- [ ] Tested at least one **permitted** operation and one **denied** operation.
- [ ] Revocation/rotation plans are in place, logs never expose secrets, and expiration cases are tested.
- [ ] Application verifies TLS/CA when connecting to an operational Vault.

## 11. Self-Assessment Exercises

**Exercise 1 — Fixing KV v2 Permissions.** Create a **billing-reader** policy allowing read access only to **lab-kv/data/apps/billing/config**. Issue a 10-minute TTL token and prove it cannot read Orders and cannot write Billing.

**Exercise 2 — Distinguishing Roles and Policies.** Create an AppRole **billing-api** attached to the **billing-reader** policy. Identify which component holds the workload identity, which grants permissions, and which is actually sent in a secret read request.

**Exercise 3 — One-Way Transit Permission.** Using the **transit-encryptor** policy, encrypt **ping-test** into ciphertext. Attempt to decrypt using the same token and explain why it is denied. Then design an independent **orders-decryptor** role dedicated solely to the service that needs decryption.

**Exercise 4 — Lifecycle.** Create a single-use AppRole secret ID, log in, and record the token's TTL (without recording the token). After consuming the secret ID, try logging in again; distinguish exhausting secret ID uses from client token expiration.

**Exercise 5 — Java.** Run the **VaultTemplate** smoke test with the Orders token and then with the Billing token. Explain why the exact same code and path produce different results when swapping **VAULT_TOKEN**, even though the application does not change API calls.

**Completion criteria:** You can prepare tokens or AppRole roles with just enough policy permissions for each example, accurately explain the flow **workload → auth method → token → policy → API path**, verify blocked operations, and manage token/secret ID lifecycles without using the root token in the application.
