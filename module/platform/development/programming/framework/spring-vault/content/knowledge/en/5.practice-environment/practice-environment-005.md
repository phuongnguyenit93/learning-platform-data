# Reading and Writing via the CLI to Cross-Check Paths

## 1. Objectives and Context

With **Spring Vault**, Java applications commonly call **VaultTemplate** to read KV secrets, use Transit encryption, issue PKI certificates, and work with tokens or leases. Before fixing bugs in Java, you need to know the exact path in **HashiCorp Vault** that a request hits. Commands like **vault kv get** appear to take a simple path, yet the HTTP API for KV version 2 (**KV v2**) inserts an extra **data/** or **metadata/** segment. If you omit or miswrite that segment in a policy, the application can receive **403 permission denied** even when the secret exists.

This lesson belongs to the **Practice Environment** chapter and walks through reading and writing mock data from the **Vault CLI**, then mapping CLI commands, HTTP API paths, policies, and Spring Vault calls to one another.

After this lesson, you will be able to:

1. Distinguish between **secrets engine mount**, **logical key**, **CLI path**, **API path**, and **policy path**.
2. Use **vault kv put/get/patch/list/metadata** to create mock data, read versions, and inspect history.
3. Use **vault read** to see the actual KV v2 API path.
4. Write a read-only policy, verify write denial, and determine which capabilities are needed on **data/** versus **metadata/**.
5. Map a **vault kv get** command to **VaultTemplate.opsForVersionedKeyValue**.
6. Recognize when to use KV, Transit, PKI, or AppRole paths, while diagnosing wrong mounts, missing permissions, and expired tokens.

**Scope:** These examples run strictly on local dev-mode Vault over loopback HTTP with mock data. The fixed root token is only for the person setting up lab data; applications and authorization tests must use restricted tokens. Never place real credentials into logged CLIs, source code, or Git.

## 2. Decoding the Path Types

Consider a KV v2 mount named **lab-kv/** containing the key **apps/orders/config**:

~~~text
Vault
└── lab-kv/                       # KV v2 mount path
    └── apps/
        └── orders/
            └── config           # logical key relative to the mount
~~~

| Perspective | Representation | Meaning |
| --- | --- | --- |
| Mount path | **lab-kv/** | Prefix used by Vault to identify the secrets engine |
| Logical key | **apps/orders/config** | Record name inside the mount |
| User-friendly CLI | **vault kv get -mount=lab-kv apps/orders/config** | CLI automatically inserts the proper KV v2 path |
| Read HTTP API | **GET /v1/lab-kv/data/apps/orders/config** | **/v1/** is the API prefix; **data/** is the KV v2 endpoint |
| Write HTTP API | **POST /v1/lab-kv/data/apps/orders/config** | Body contains a **data** object |
| Metadata HTTP API | **GET /v1/lab-kv/metadata/apps/orders/config** | Version info and key state |
| List HTTP API | **LIST /v1/lab-kv/metadata/apps/orders** | Lists key names under a prefix |
| Vault read policy | **path "lab-kv/data/apps/orders/config"** | Omit **/v1/**; keep **data/** |
| Spring Vault | **opsForVersionedKeyValue("lab-kv").get("apps/orders/config")** | Separates mount name and logical key |

~~~mermaid
flowchart LR
    CLI["Vault CLI<br/>kv get -mount=lab-kv"]
    Java["Spring Vault<br/>VaultTemplate"]
    API["GET /v1/lab-kv/data/<br/>apps/orders/config"]
    Policy["Policy: read<br/>lab-kv/data/apps/orders/config"]
    KV["KV v2<br/>lab-kv/"]
    CLI --> API
    Java --> API
    API -->|"check permissions"| Policy
    API --> KV
~~~

**Cross-check rule:** When using **vault kv ...** or **opsForVersionedKeyValue(...)**, pass the logical key **apps/orders/config**—do **not** manually insert **data/**. When using **vault read** with a raw path or writing a Vault policy, you must include **lab-kv/data/apps/orders/config**. The HTTP API prepends **/v1/** to the URL, whereas policy path expressions omit that prefix.

If you pass **apps/orders/data/config** as the key parameter, Vault treats it as a *different* key; manually injecting **data/** does not resolve KV v2 correctly.

## 3. Initializing the Local Environment and Mount

### 3.1. Dev Vault Running in Docker

You need Docker Engine/Docker Desktop, Docker Compose v2, and an available port **8200**. Create **compose.yaml** in a dedicated lab directory:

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

Run from the directory containing **compose.yaml**:

~~~bash
docker compose up -d
docker compose ps
docker compose exec -T vault vault status
docker compose exec -T vault vault secrets list -detailed
~~~

Expected: **Initialized = true**, **Sealed = false**. To stay simple and work across Windows/macOS/Linux, CLI examples run **inside the container** via **docker compose exec -T vault vault ...**. The **VAULT_TOKEN** inside the container is the dev root token for bootstrapping; later we will override it with a restricted token for testing.

### 3.2. Dedicated KV v2 Mount for This Lesson

If **lab-kv/** is not yet in the secrets engines list, create it:

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv kv-v2
docker compose exec -T vault vault secrets list -detailed
~~~

In the output, look for mount **lab-kv/** with type **kv** and version **2**. If the mount already exists, **skip the enable command**; Vault will not let you enable another engine over the same path. Do not run **vault secrets disable lab-kv** to clear a duplicate-path error, because disabling unmounts the engine and destroys all data managed under it.

## 4. Reading and Writing KV v2 Data via CLI

### 4.1. Writing a Mock Secret

On PowerShell or any OS, the following single-line command works in the Compose directory:

~~~bash
docker compose exec -T vault vault kv put -mount=lab-kv apps/orders/config app_name=orders-api env=lab timeout_ms=1500
~~~

The output typically shows **created_time** and **version**. On a clean mount, the first write creates **version 1**. Running **kv put** again creates a **new version** rather than overwriting history as KV v1 does.

**Data type note:** With **key=value** syntax, CLI values are generally treated as strings, such as **timeout_ms=1500**. If Java expects a JSON number, verify the actual type or write explicit typed JSON rather than assuming type conversion from field names.

### 4.2. Reading the Same Key in Three Formats

~~~bash
docker compose exec -T vault vault kv get -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv get -field=app_name -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv get -format=json -mount=lab-kv apps/orders/config
~~~

The first command prints a table of data and metadata; the second prints only the **app_name** value; the third prints JSON so you can observe the KV v2 wrapper. Part of the JSON response (with unrelated fields omitted) looks like:

~~~json
{
  "data": {
    "data": {
      "app_name": "orders-api",
      "env": "lab",
      "timeout_ms": "1500"
    },
    "metadata": {
      "version": 1,
      "created_time": "..."
    }
  }
}
~~~

**data.data** holds the key's values; **data.metadata** describes the version and creation timestamp. This is an illustrative snippet, not a full verbatim response. Never print full JSON responses if an environment contains real secrets.

### 4.3. Creating Another Key and Listing Names

~~~bash
docker compose exec -T vault vault kv put -mount=lab-kv apps/orders/database jdbc_url=jdbc:postgresql://127.0.0.1:5432/orders_lab username=demo password=not-a-real-password
docker compose exec -T vault vault kv list -mount=lab-kv apps/orders
~~~

The **kv list** output should contain **config** and **database**. This command lists **key names** without reading secret contents. For permissions, listing operates on the **metadata/** endpoint and requires a separate **list** capability.

### 4.4. Patching a Field and Comparing Versions

~~~bash
docker compose exec -T vault vault kv patch -mount=lab-kv apps/orders/config timeout_ms=2500
docker compose exec -T vault vault kv get -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv get -version=1 -mount=lab-kv apps/orders/config
docker compose exec -T vault vault kv metadata get -mount=lab-kv apps/orders/config
~~~

If the key only had version 1 before this step, version 1 keeps **timeout_ms=1500** while the latest version has **timeout_ms=2500**. **kv patch** updates selectively, so **app_name** and **env** remain in the new version. By contrast, **kv put** with an incomplete set of fields creates a new version containing only the newly supplied fields.

If you have run **kv put** or **kv patch** multiple times, the latest version may be greater than 2. Always inspect **kv metadata get** instead of assuming a fixed version number.

**Distinction:** A KV v2 version is not a **lease_id** or token TTL. KV v2 stores versioned secrets; reading a static secret does not issue a dynamic lease like secrets engines that generate short-lived credentials.

## 5. Comparing Friendly CLI Commands with Raw APIs

### 5.1. Calling the Exact Endpoint with `vault read`

~~~bash
docker compose exec -T vault vault kv get -format=json -mount=lab-kv apps/orders/config
docker compose exec -T vault vault read -format=json lab-kv/data/apps/orders/config
~~~

The first command takes mount + logical key and resolves the KV v2 endpoint automatically. The second calls the raw API path **lab-kv/data/apps/orders/config**. Both read the exact same data and produce the matching **data.data** structure in the response.

Try omitting **data/** intentionally:

~~~bash
docker compose exec -T vault vault read lab-kv/apps/orders/config
~~~

This command typically fails because that path is not a KV v2 GET endpoint. That failure **does not prove the secret is missing**.

Two equivalent listing commands:

~~~bash
docker compose exec -T vault vault kv list -mount=lab-kv apps/orders
docker compose exec -T vault vault list lab-kv/metadata/apps/orders
~~~

With **vault list**, the caller specifies the metadata endpoint explicitly. Do not list against **lab-kv/data/apps/orders**, because **data/** is not KV v2's listing namespace.

### 5.2. Inspecting HTTP Paths and Bodies

HTTP API read from the host:

~~~http
GET /v1/lab-kv/data/apps/orders/config
X-Vault-Token: <reader-token>
~~~

Sample KV v2 write request:

~~~http
POST /v1/lab-kv/data/apps/orders/config
X-Vault-Token: <writer-token>
Content-Type: application/json

{
  "data": {
    "app_name": "orders-api",
    "env": "lab",
    "timeout_ms": 2500
  }
}
~~~

This illustrates the **HTTP structure**, not a command to execute directly. Here **timeout_ms** in JSON is a number, unlike CLI **key=value** inputs that may be stored as strings.

To test a raw HTTP GET in Bash/zsh after creating the reader token in section 6:

~~~bash
curl -sS -i -H "X-Vault-Token: $LAB_READER_TOKEN" "http://127.0.0.1:8200/v1/lab-kv/data/apps/orders/config"
~~~

PowerShell equivalent:

~~~powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8200/v1/lab-kv/data/apps/orders/config" -Headers @{ "X-Vault-Token" = $env:LAB_READER_TOKEN }
~~~

Never put tokens into query strings or source code; operational environments require **HTTPS** with a trusted CA and hostname verification.

### 5.3. Reference Table of KV v2 Operations

| Operation | Vault CLI | API path after **/v1/** | Typical capability |
| --- | --- | --- | --- |
| Read key | **kv get -mount=lab-kv apps/orders/config** | **lab-kv/data/apps/orders/config** | **read** |
| Create/update | **kv put -mount=lab-kv apps/orders/config ...** | **lab-kv/data/apps/orders/config** | **create/update** depending on key state |
| View metadata | **kv metadata get -mount=lab-kv apps/orders/config** | **lab-kv/metadata/apps/orders/config** | **read** |
| List key names | **kv list -mount=lab-kv apps/orders** | **lab-kv/metadata/apps/orders** | **list** |
| Read older version | **kv get -version=1 -mount=lab-kv apps/orders/config** | **lab-kv/data/apps/orders/config?version=1** | **read** |
| Partial patch | **kv patch -mount=lab-kv apps/orders/config ...** | KV v2 data endpoint; request form depends on patch method | Depends on HTTP PATCH or read-modify-write |

For **kv patch**, the Vault CLI version and patch mode can affect execution and required capabilities. When designing application policies, check the actual HTTP method used rather than assuming it is identical to **kv put**.

## 6. Verifying Paths with a Least-Privilege Token

Experiments in earlier sections used the dev root token so reads and writes worked effortlessly. That does not prove your **policy path** is accurate, because the root token bypasses normal restrictions. Next, we create a token that can read only the key **apps/orders/config**.

### 6.1. KV v2 Data Read Policy

In the Compose directory, create **policies/** and **policies/orders-reader.hcl**:

~~~hcl
path "lab-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

Load the policy from the host into the container, then create a short-TTL token:

~~~bash
docker compose cp policies/orders-reader.hcl vault:/tmp/orders-reader.hcl
docker compose exec -T vault vault policy write orders-reader /tmp/orders-reader.hcl
docker compose exec -T vault vault policy read orders-reader
docker compose exec -T vault vault token create -policy=orders-reader -ttl=15m -field=token
~~~

The last command prints the new token. In **Bash/zsh**, store this token in a terminal session variable:

~~~bash
export LAB_READER_TOKEN="<newly-created-token>"
~~~

On **PowerShell**:

~~~powershell
$env:LAB_READER_TOKEN = "<newly-created-token>"
~~~

Only use mock tokens in the lab; never save credentials in source files, shared commands, screenshots, or logs. The token may also carry the default policy, but the **default policy** does not grant read access to KV data.

### 6.2. Always Override the Container's Root Token

Because the container environment has **VAULT_TOKEN=dev-root-only** from Compose, use **-e** to override the token when calling the Vault CLI:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$LAB_READER_TOKEN" vault vault kv get -mount=lab-kv apps/orders/config
docker compose exec -T -e "VAULT_TOKEN=$LAB_READER_TOKEN" vault vault kv get -mount=lab-kv apps/orders/database
docker compose exec -T -e "VAULT_TOKEN=$LAB_READER_TOKEN" vault vault kv put -mount=lab-kv apps/orders/config env=should-fail
docker compose exec -T -e "VAULT_TOKEN=$LAB_READER_TOKEN" vault vault kv metadata get -mount=lab-kv apps/orders/config
docker compose exec -T -e "VAULT_TOKEN=$LAB_READER_TOKEN" vault vault kv list -mount=lab-kv apps/orders
~~~

In PowerShell, use **-e "VAULT_TOKEN=$env:LAB_READER_TOKEN"** for the token parameter. For example:

~~~powershell
docker compose exec -T -e "VAULT_TOKEN=$env:LAB_READER_TOKEN" vault vault kv get -mount=lab-kv apps/orders/config
~~~

Expected results when the token is valid and unexpired:

| Operation | Result | Reason |
| --- | --- | --- |
| Read **apps/orders/config** | Success | Has **read** capability on the data path |
| Read **apps/orders/database** | **403 permission denied** | No permission for other keys |
| Write **apps/orders/config** | **403 permission denied** | Lacks **create/update** |
| Run **kv metadata get** | **403 permission denied** | Lacks metadata **read** |
| **kv list** keys under **apps/orders** | **403 permission denied** | Lacks metadata **list** |

If the write command succeeds, first check whether the command actually used **LAB_READER_TOKEN** or fell back to the root token, and whether the token inadvertently carries a broader policy. A failed write must not create a new version; verify this by reading metadata with the admin CLI afterward.

### 6.3. Granting Metadata Permissions Only When Needed

If a workflow genuinely needs to inspect metadata/versions or list keys, add **only these two paths** to the reader policy and reload it:

~~~hcl
path "lab-kv/metadata/apps/orders/config" {
  capabilities = ["read"]
}

path "lab-kv/metadata/apps/orders" {
  capabilities = ["list"]
}
~~~

**read** on metadata allows viewing metadata of the specified key, while **list** at a prefix allows viewing child key names underneath. Neither capability automatically grants permission to read the **data values** of child keys. Do not broaden the policy to all of **lab-kv/metadata/** if the application only needs one prefix.

For Java applications, **data read** policy is sufficient to **get** a known key through the data API; metadata list is not mandatory just because you are using KV v2.

### 6.4. Token for a Writer

To test writes without using the root token, create an **orders-writer** policy at **policies/orders-writer.hcl**:

~~~hcl
path "lab-kv/data/apps/orders/config" {
  capabilities = ["create", "read", "update"]
}
~~~

Load the policy and issue a short-lived token:

~~~bash
docker compose cp policies/orders-writer.hcl vault:/tmp/orders-writer.hcl
docker compose exec -T vault vault policy write orders-writer /tmp/orders-writer.hcl
docker compose exec -T vault vault token create -policy=orders-writer -ttl=15m -field=token
~~~

Assign the new token to **LAB_WRITER_TOKEN** and test **kv put** with **-e "VAULT_TOKEN=$LAB_WRITER_TOKEN"** in Bash, or **-e "VAULT_TOKEN=$env:LAB_WRITER_TOKEN"** in PowerShell. **create** covers writing a key that does not exist yet; **update** allows modifying an existing secret. Granting both lets the write exercise work across different initial states while restricting access to **one** exact data path.

Separating reader and writer tokens proves that read and write permissions are independent. When practicing workload authentication, replace manually issued tokens with **AppRole**, Kubernetes, or an appropriate auth method; the token obtained after login remains governed by its policies.

## 7. Translating CLI Results to VaultTemplate

Once the CLI confirms a token can read a secret, a Java application using **Spring Vault** must pass the exact mount and logical key. For KV v2, use **VersionedKeyValueOperations** via **VaultTemplate.opsForVersionedKeyValue(...)**.

A minimal smoke test with the **org.springframework.vault:spring-vault-core** dependency (choose a version compatible with your project's Spring stack):

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class KvPathCheck {
    public static void main(String[] args) {
        String url = System.getenv("VAULT_ADDR");
        String token = System.getenv("VAULT_TOKEN");
        if (url == null || url.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException("Missing Vault connection settings");
        }

        VaultTemplate template = new VaultTemplate(
                VaultEndpoint.from(URI.create(url)),
                new TokenAuthentication(token));

        Versioned<Map<String, Object>> result = template
                .opsForVersionedKeyValue("lab-kv")
                .get("apps/orders/config");

        if (result == null || result.getData() == null) {
            throw new IllegalStateException("KV v2 secret not found");
        }
        // Only print field names; do not print secret values.
        System.out.println("Fields: " + result.getData().keySet());
    }
}
~~~

Set environment variables on the host before running the program:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="$LAB_READER_TOKEN"
~~~

In PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = $env:LAB_READER_TOKEN
~~~

Comparing all four representations:

~~~text
CLI:       vault kv get -mount=lab-kv apps/orders/config
Spring:    template.opsForVersionedKeyValue("lab-kv").get("apps/orders/config")
HTTP:      GET /v1/lab-kv/data/apps/orders/config
Policy:    path "lab-kv/data/apps/orders/config" { capabilities = ["read"] }
~~~

Expected result: the application receives the same key's data that the CLI read and prints only the field names. If you change the key in Java to **apps/orders/database** while keeping the reader token, the request must be denied because the policy does not cover that key.

If you want to test writing with VaultTemplate, use the created writer token and call **put** on the same `VersionedKeyValueOperations`:

~~~java
// Only run with a token granted create/update on the matching data path.
template.opsForVersionedKeyValue("lab-kv").put(
        "apps/orders/config",
        Map.of("app_name", "orders-api", "env", "lab"));
~~~

Just like **vault kv put**, this operation creates a new version containing only the fields you pass. If you omit **timeout_ms**, the new version will not retain it merely because the previous version had it. Never use this write pattern on real secrets without clearly defining replacement/update semantics.

You can also call **template.read("lab-kv/data/apps/orders/config")** to hit the raw endpoint directly, though you must then unpack the KV v2 data wrapper yourself. Using **opsForVersionedKeyValue("lab-kv")** cleanly separates mount/key and works semantically with versions.

**Token lifecycle:** **TokenAuthentication** in this example is only suitable for quick verification. Once the token expires or is revoked, the next Java request will fail. Long-running applications need workload authentication and an appropriate **SessionManager** to handle login/renewal, along with connection error handling, timeouts, and retry policies.

## 8. Distinguishing KV Paths from Transit, PKI, and AppRole

When moving to other secrets engines, do not automatically insert **data/** or **metadata/** as in KV v2.

| Task | Illustrative CLI command | API path after **/v1/** |
| --- | --- | --- |
| Read KV v2 | **vault kv get -mount=lab-kv apps/orders/config** | **lab-kv/data/apps/orders/config** |
| Transit encrypt | **vault write lab-transit/encrypt/orders-lab plaintext=...** | **lab-transit/encrypt/orders-lab** |
| Transit decrypt | **vault write lab-transit/decrypt/orders-lab ciphertext=...** | **lab-transit/decrypt/orders-lab** |
| Issue PKI cert | **vault write lab-pki/issue/lab-server common_name=...** | **lab-pki/issue/lab-server** |
| AppRole login | **vault write auth/lab-approle/login role_id=... secret_id=...** | **auth/lab-approle/login** |

If the Transit mount **lab-transit/** and key **orders-lab** have been created, you can encrypt a mock string via CLI:

~~~bash
docker compose exec -T vault vault write -field=ciphertext lab-transit/encrypt/orders-lab plaintext=cGluZy10ZXN0
~~~

**cGluZy10ZXN0** is Base64 for **ping-test**. The ciphertext result looks like **vault:v1:...**. This path belongs to Transit and cannot be read with **vault kv get -mount=lab-transit ...**. To decrypt, use the exact returned ciphertext with a token authorized on **lab-transit/decrypt/orders-lab**.

For PKI, **lab-pki/issue/lab-server** is the role-based issuance endpoint; the PKI role controls allowed common names and TTLs, while the Vault policy determines who may call the endpoint. When printing issuance results for verification, extract only the **certificate** field to avoid printing **private_key** to the terminal.

For AppRole, **auth/lab-approle/login** belongs to an **auth mount**, not a secrets engine. **role_id/secret_id** are used to log in and obtain a client token; the secret ID is not the token sent on subsequent KV requests after login.

## 9. Diagnosing Errors When Reading, Writing, and Cross-Checking Paths

| Symptom | Possible cause | Check first |
| --- | --- | --- |
| **404**, **No value found**, or **null** | Wrong mount, key doesn't exist, deleted version, or KV v1/v2 mix-up | **vault secrets list -detailed**, **vault kv get** |
| **403 permission denied** | Invalid/expired token, missing capability, or wrong policy endpoint | **vault token lookup**, **vault policy read** |
| **vault read lab-kv/apps/...** fails while **kv get** succeeds | Missing **data/** in raw API path | **vault read lab-kv/data/apps/...** |
| **kv get** succeeds while **kv list** fails | Missing **list** on **metadata/** | Compare policy with list operation path |
| **kv metadata get** fails | Missing **read** on **metadata/** | Inspect specific metadata policy |
| Version increases unexpectedly | Re-ran **kv put/patch** | **vault kv metadata get** |
| Field disappears in new version | Used **kv put** with missing fields instead of patch | Compare previous and latest versions |
| Java reads a different key than CLI | Passed wrong mount, logical key, or manually added **data/** | Four-way path comparison in section 7 |
| **Connection refused**, timeout | Vault not running, wrong host/port, or network issue | **docker compose ps**, **vault status** |
| Data lost after restart | Dev mode uses in-memory storage | Recreate mounts and re-seed mock data |

A **403** does not prove whether a key exists or not: Vault may check permissions before inspecting contents. When a key genuinely does not exist, the CLI/SDK may display 404, null, or different exceptions depending on the API and client version.

When logging in Spring Vault, favor **operation type**, **logical path**, **HTTP status**, **duration**, and correlation IDs; never log tokens, passwords, plaintext, secret IDs, private keys, or raw Vault responses containing data. Bounded retries suit transient network failures; infinite retries will never fix a 403 policy error.

## 10. Self-Check Exercises

### Exercise A — Creating a New Path

Create the key **apps/orders/features** with mock data. Write down the four forms needed to read it: CLI **kv get**, HTTP GET path, policy read path, and **VaultTemplate** call. Point out which layer adds **/v1/** and which adds **data/**.

**Hint:** The logical key is always **apps/orders/features**; the data API path is **lab-kv/data/apps/orders/features**.

### Exercise B — Versions and Field Replacement

Create a three-field secret **a**, **b**, **c**. Use **kv patch** to update **b**, then use **kv put** with only **a**. Read each version using **-version=N**; explain why patch preserves untouched fields whereas put creates a new version with only the supplied data.

### Exercise C — Data Read vs. Metadata List

Create a token with read access only on **lab-kv/data/apps/orders/config**. Verify that **kv get** succeeds while **kv list** and **kv metadata get** are denied. Grant only the necessary **list**/**read** permissions on the metadata path and re-test, without granting data read access to any other key.

### Exercise D — Java and CLI Must Read the Same Secret

Run the Java example with the reader token and compare the returned field names with the CLI output. Intentionally change **lab-kv** to **lab-unknown** or change the logical key to **apps/orders/data/config**, and record the errors. Restore the correct path to recover the test.

### Exercise E — Least-Privilege Write

Write a version using the writer token; attempt to write the same key with the reader token and confirm the request is denied and the version remains unchanged. Then revoke the writer token and retry to observe how token lifecycle affects an operation otherwise permitted by policy.

### Completion Checklist

- [ ] A KV v2 **lab-kv/** mount exists with at least two keys containing mock data.
- [ ] Can read and write with **vault kv put/get**, and understand patch, list, metadata, and versions.
- [ ] Accurately cross-checked CLI path, HTTP API path, policy path, and VaultTemplate.
- [ ] Read-only token cannot write KV and does not gain metadata list permission by default.
- [ ] Can explain why **data/** belongs to the KV v2 endpoint rather than the logical key of **vault kv**.
- [ ] Know how to diagnose wrong mount, missing permission, expired token, and non-existent key errors.
- [ ] Do not store real tokens/secrets in logs and know how to recreate the lab when dev mode restarts.

**Key takeaway:** Whenever a Spring Vault operation fails, use the CLI to verify **mount + logical key**, translate it to the **API path**, and compare against the **Vault policy**. This narrows down permission, path, and data-state issues before modifying Java application code.
