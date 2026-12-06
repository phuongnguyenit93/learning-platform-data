# Reading, Creating, and Updating Policies in the Vault System API

## 1. Why Is Policy Management a Critical System Operation?

In the **SPRING_VAULT** module, Java applications use `VaultTemplate` to read KV secrets, generate dynamic credentials, invoke Transit encryption, or request PKI certificates. Whether those operations are permitted is determined by **Vault ACL policies**: a policy describes which API paths may be accessed and which actions are allowed on each path.

For example, the `orders-api` service should only **read** secrets under `kv/data/apps/orders/*`, whereas a deployment job needs permission to **update** secrets within the same scope. Operators can build two separate policies and attach them to the appropriate workload authentication methods (Kubernetes auth, AppRole, or another mechanism).

To deploy and adjust permissions in a controlled manner, you must know how to **read, create, and update ACL policies** through the **Vault System API** (`sys/policies/acl/...`). This is a sensitive administrative activity: updating a policy currently in use can change the permissions of associated tokens **as soon as the policy takes effect**, without restarting every application.

This lesson helps you:

1. Distinguish policy content, Vault tokens, and workload authentication roles.
2. List policies, read a policy's contents, and create or update policies via the CLI and HTTP API.
3. Call the corresponding APIs from Java Spring Vault using `VaultOperations`/`VaultTemplate`.
4. Build a safe update workflow that verifies the stored policy and both allowed and denied permissions.
5. Recognize common errors: 403, 404, wrong KV v2 paths, and policies not taking effect as expected.

> Scope: **ACL policies**. Vault Enterprise also has policy types such as RGP/EGP, whose syntax and endpoints differ; do not use the ACL examples in this lesson to manage them.

## 2. Policy, Capability, Token, and Auth Role

An ACL policy typically has a name and HCL or JSON content, consisting of `path` blocks paired with lists of `capabilities`:

~~~hcl
# orders-reader.hcl
path "kv/data/apps/orders/*" {
  capabilities = ["read"]
}
~~~

This is a rule **for Vault API paths**, not direct permissions inside PostgreSQL or inside the Java application. A token must carry this policy and still be valid in order to `read` on the matching path; the underlying secrets engine still enforces its own rules and errors.

| Concept | Example | Function |
|---|---|---|
| ACL policy | `orders-reader` | Collection of `path` / `capabilities` rules |
| API path | `kv/data/apps/orders/order-001` | Resource on which Vault evaluates permissions |
| Capability | `read`, `create`, `update`, `delete`, `list`, `sudo`, `deny` | Action Vault allows or denies on the path |
| Token | Token issued from Kubernetes auth/AppRole | Carries the list of policy names and identity accessing Vault |
| Auth role | Kubernetes/AppRole role for `orders-api` | Binds workload identity and policies assigned upon login |
| Token TTL / renewal | Token with a lifetime | Determines whether the token remains eligible to perform requests |

**Capabilities are not HTTP method names in an absolute sense.** Many APIs follow familiar mappings: `read` is often GET, `list` is often LIST, and `update` is often POST/PUT. Yet a GET request can **generate** dynamic database credentials (`database/creds/<role>`), and the required capability is still `read` for that API path.

### Capabilities to Remember

| Capability | Typical Meaning | Example |
|---|---|---|
| `create` | Create a resource via a supporting API | Create a KV secret at a new path |
| `read` | Read information via an API | GET KV v2 data `kv/data/...` |
| `update` | Modify/write data via an API | Write a secret or update a policy |
| `delete` | Delete a resource | Delete a secret or policy (depending on endpoint) |
| `list` | List names of items | List ACL policy names, KV metadata keys |
| `sudo` | Additional privilege for root-protected API paths | Use only when the endpoint actually requires it; never grant broadly |
| `deny` | Deny permissions on a path | Takes precedence over allowing capabilities |

A policy named `orders-reader` is not automatically attached to every token. After creating it, the operator must bind the policy to an authentication role, token, or entity per the model in use. **Creating/updating a policy** and **assigning a policy to a workload** are two separate operations.

Conversely, when the **contents** of a policy already attached to a token are updated, Vault evaluates permissions using the new policy contents. Do not assume tokens must be re-issued for the change to take effect. Changing the **list of policy names** assigned via an auth role has a different lifecycle; already-issued tokens must be checked against the actual issuance/renewal mechanism.

## 3. Vault System API Endpoints

The current API for managing ACL policies resides under `/v1/sys/policies/acl`. The paths below are relative to `/v1`:

| Purpose | HTTP method | Vault path | CLI Equivalent |
|---|---|---|---|
| List ACL policy names | `LIST` | `sys/policies/acl` | `vault policy list` |
| Read policy content | `GET` | `sys/policies/acl/:name` | `vault policy read <name>` |
| Create a new policy | `POST` | `sys/policies/acl/:name` | `vault policy write <name> <file>` |
| Update an existing policy | `POST` | `sys/policies/acl/:name` | `vault policy write <name> <file>` |
| Delete a policy (outside main lesson flow) | `DELETE` | `sys/policies/acl/:name` | `vault policy delete <name>` |

**Create and update share the same upsert endpoint**: if the policy name does not exist yet, Vault creates it; if it already exists, the contents are replaced with the new document. This endpoint must not be thought of as "appending a few lines to the old policy". Every update must send **the complete desired content**.

Vault documentation also describes the legacy endpoint `sys/policy/:name` (singular) for managing ACL policies. Versions of Spring Vault may use the legacy endpoint in `VaultSysOperations`. When application code calls the API directly, pick **one explicit endpoint** and verify the corresponding response field:

| API | Reading Content from Response | Writing Policy |
|---|---|---|
| `sys/policies/acl/:name` | `policy` field in response data | Body containing `policy` |
| `sys/policy/:name` | Typically `rules` field in legacy response | Body matching legacy endpoint contract |
| `VaultOperations.opsForSys()` | `Policy` object (limited when source is stored as HCL) | `createOrUpdatePolicy(String, Policy)` |

Also distinguish the HTTP request method: the ACL endpoint `sys/policies/acl/:name` uses `POST` per the official HTTP API; Spring's `VaultOperations.write(...)` sends an appropriate POST. Never mix the `rules` and `policy` fields from the two endpoints into a format the server does not understand.

## 4. Writing a Least-Privilege Policy for a Spring Vault Workload

Suppose a KV v2 secrets engine is mounted at `kv/`, and the application only reads secrets under `apps/orders/`. Initial policy:

~~~hcl
# orders-reader.hcl — version 1
path "kv/data/apps/orders/*" {
  capabilities = ["read"]
}
~~~

If the application must list keys under a prefix, add separate permissions on KV v2's **metadata endpoint**:

~~~hcl
# orders-reader.hcl — version 2
path "kv/data/apps/orders/*" {
  capabilities = ["read"]
}

path "kv/metadata/apps/orders" {
  capabilities = ["list"]
}

path "kv/metadata/apps/orders/*" {
  capabilities = ["list"]
}
~~~

Key differences:

- `kv/data/apps/orders/*`: path to read KV v2 secret values.
- `kv/metadata/apps/orders`: `LIST` path to retrieve key names in the folder.
- `kv/metadata/apps/orders/*`: needed when traversing deeper subfolders, depending on client behavior.
- Paths inside policies are **actual API paths**. When using `VaultKeyValueOperations`, Java code typically passes a logical key that Spring Vault maps to `/data/` or `/metadata/`.

If a repository only calls `getById`, `list` permission may be unnecessary. Listing key names can expose information about data layout, and the list returned by Vault is not filtered by per-key `read` permissions; grant `list` only on folders the application genuinely needs to browse.

As another example, if Java calls Transit to encrypt data without reading raw key material:

~~~hcl
path "transit/encrypt/orders-key" {
  capabilities = ["update"]
}

path "transit/decrypt/orders-key" {
  capabilities = ["update"]
}
~~~

Those paths illustrate a policy spanning **multiple secrets engines**. They do not implicitly grant Transit key management or Vault configuration permissions.

## 5. Hands-On Reading, Creating, and Updating Policies with the Vault CLI

In the lab, separate two identities:

- **Operator:** has permissions to manage ACL policies and configure auth roles; used during policy deployment.
- **Workload:** has only the required business permissions; used during verification. Never use an operator/root token to test workload permissions.

Assume `VAULT_ADDR` and a secure login method are configured. The commands below must only be run on an **isolated dev/staging Vault** using policy names dedicated to the exercise.

### 5.1. Listing Policies and Reading an Existing Policy

~~~bash
vault policy list
vault policy read default
~~~

The first command returns the list of policy names; the second displays the contents of the `default` policy. Read `default` to understand how it is used; **do not modify the `default` or `root` policy** in this lab.

Check the `orders-reader` policy before creating it:

~~~bash
vault policy read orders-reader
~~~

If it does not exist yet, this may return a `not found` error. In automated pipelines, distinguish **does not exist** from **missing read permission** or **cannot connect to Vault**. Do not infer "policy does not exist" from every error.

### 5.2. Creating a New Policy from HCL

Create a file `orders-reader.hcl` containing the exact contents of version 1 from the previous section. Validate file syntax with:

~~~bash
vault policy fmt orders-reader.hcl
~~~

The format command validates HCL syntax but does not prove the policy is semantically right for business requirements. Review each path and capability before writing.

Using the operator account:

~~~bash
vault policy write orders-reader orders-reader.hcl
vault policy read orders-reader
vault policy list
~~~

After `write`, read back to confirm the policy name and expected contents were stored by Vault. Do not rely solely on exit code 0 from the write command.

### 5.3. Updating a Policy Under the Same Name

When the application adds `findAll`, replace **the entire file contents** with version 2 containing `read` on `data` and `list` on `metadata`.

~~~bash
# Use the new, reviewed, and formatted file.
vault policy fmt orders-reader.hcl
vault policy write orders-reader orders-reader.hcl
vault policy read orders-reader
~~~

The second `write` command **updates the existing policy**. Tokens already carrying the `orders-reader` policy will be governed by the new rules when Vault evaluates subsequent requests.

This action affects live access permissions. Before expanding permissions, know which workloads use the policy; before narrowing permissions, know which workloads may be denied and how to roll back.

### 5.4. Verifying Capabilities Rather Than Only Reading Text

Using a real workload token, run:

~~~bash
vault token capabilities kv/data/apps/orders/order-001
vault token capabilities kv/metadata/apps/orders
vault token capabilities kv/data/apps/payments/payment-001
vault token capabilities sys/policies/acl/orders-reader
~~~

With `orders-reader` version 2 and **no other policy granting extra permissions**:

| Path | Expected Result |
|---|---|
| `kv/data/apps/orders/order-001` | Has `read` |
| `kv/metadata/apps/orders` | Has `list` |
| `kv/data/apps/payments/payment-001` | Does not have `read` |
| `sys/policies/acl/orders-reader` | No write/modify policy permission |

Verify further with an actual operation via Spring Vault or the CLI, because `vault token capabilities` evaluates capabilities for a path without guaranteeing that the secret exists or the backend is healthy.

For example:

~~~bash
# With a token authorized to read secrets; secret must exist in the test environment.
vault kv get -mount=kv apps/orders/order-001

# Run only after the policy has list and the prefix contains test keys.
vault kv list -mount=kv apps/orders/
~~~

If the secret does not exist, reading may return "not found" even though the `read` capability is correct. Do not treat every HTTP 404 as an ACL error.

## 6. Performing the Same Operations via the HTTP API

When integrating CI/CD or an operations service, you can call the HTTP API directly instead of the CLI. Use a TLS connection with verified server identity; obtain the operator token via a secure credential mechanism rather than hardcoding it in source code.

### 6.1. Listing

~~~http
LIST /v1/sys/policies/acl
X-Vault-Token: <operator-token>
~~~

`curl` example:

~~~bash
curl --fail-with-body --silent --show-error \
  --request LIST \
  --header "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/sys/policies/acl"
~~~

The response may carry the list in `data.keys`; depending on client formatting, a top-level `keys` field may also appear. If an HTTP library or proxy does not support the `LIST` method, follow the exact Vault API documentation for your version on listing alternatives rather than blindly switching to `GET`.

### 6.2. Reading a Policy

~~~http
GET /v1/sys/policies/acl/orders-reader
X-Vault-Token: <operator-token>
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  --header "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/sys/policies/acl/orders-reader"
~~~

The response structure typically looks like:

~~~json
{
  "data": {
    "name": "orders-reader",
    "policy": "path \"kv/data/apps/orders/*\" { capabilities = [\"read\"] }"
  }
}
~~~

This illustrates the core content. Real responses may also include metadata fields such as `request_id` and `warnings`.

### 6.3. Creating or Updating a Policy

~~~http
POST /v1/sys/policies/acl/orders-reader
Content-Type: application/json
X-Vault-Token: <operator-token>

{
  "policy": "path \"kv/data/apps/orders/*\" { capabilities = [\"read\"] }"
}
~~~

The request body is JSON with a `policy` field containing **the HCL content as a string**, not a JSON object with a top-level `path` key. When using Java Spring Vault or a JSON serializer, let the serializer escape quotes and newlines; do not build JSON strings via unsafe string concatenation.

Never send an empty payload or omit parts of approved content to "update one small permission". The create/update endpoint is an upsert and can overwrite the live policy.

## 7. Java Spring Vault: Reading and Writing ACL Policies via VaultOperations

`VaultTemplate` implements `VaultOperations` and provides `read`, `write`, and `list`. To work with HCL policies through the **current `sys/policies/acl` API**, you can implement a simple Java adapter.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class VaultAclPolicyAdmin {

    private static final Pattern SAFE_NAME =
        Pattern.compile("[a-z][a-z0-9-]{2,63}");

    private final VaultOperations operatorVault;

    public VaultAclPolicyAdmin(VaultOperations operatorVault) {
        this.operatorVault = Objects.requireNonNull(operatorVault);
    }

    public List<String> listNames() {
        List<String> names = operatorVault.list("sys/policies/acl");
        return names == null ? List.of() : List.copyOf(names);
    }

    public String readHcl(String policyName) {
        String path = policyPath(policyName);
        VaultResponse response = operatorVault.read(path);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                "Policy not found or empty response: " + policyName
            );
        }

        Object value = response.getData().get("policy");
        if (!(value instanceof String hcl)) {
            throw new IllegalStateException(
                "Unexpected policy response for: " + policyName
            );
        }
        return hcl;
    }

    public void createOrUpdate(String policyName, String hcl) {
        if (hcl == null || hcl.isBlank()) {
            throw new IllegalArgumentException("Policy HCL must not be blank");
        }

        // operatorVault.write() sends POST to sys/policies/acl/:name.
        // Review, diffing against current state, and change approval
        // must be completed before calling this method.
        operatorVault.write(
            policyPath(policyName),
            Map.of("policy", hcl)
        );
    }

    private static String policyPath(String policyName) {
        if (policyName == null ||
            !SAFE_NAME.matcher(policyName).matches()) {
            throw new IllegalArgumentException("Invalid policy name");
        }
        return "sys/policies/acl/" + policyName;
    }
}
~~~

Technical notes:

- The adapter uses **operatorVault**, a `VaultOperations` instance logged in with an identity authorized to manage policies—**never** the business application's Vault client.
- `readHcl` reads `response.getData().get("policy")` per the `sys/policies/acl/:name` contract; it does not rely on the legacy endpoint's `rules` field.
- `createOrUpdate` creates **or updates** the named policy. A successful `write` return does not substitute for readback and effective permission checks.
- `operatorVault.list(...)` returns a list of names or `null` when no entries exist per the client contract. An empty list must still be distinguished from auth or endpoint errors via proper observability.
- Validating `policyName` before constructing the URL prevents names containing `/`, unexpected path segments, or injection. Standardize a naming convention appropriate for your organization.
- The API is governed by the Vault namespace and token configured on `operatorVault`. Switching namespaces can make the same policy name point to a different scope.

**Design note:** `readHcl` may throw an exception if the policy does not yet exist or read permission is missing. In a pipeline deciding between create and update, **classify HTTP 404 vs. 403** using your client's exception/response types before choosing the next step. Never treat every exception as "does not exist".

### Example Call from an Operations Service

~~~java
String policyName = "orders-reader";
String desiredHcl = """
    path "kv/data/apps/orders/*" {
      capabilities = ["read"]
    }
    path "kv/metadata/apps/orders" {
      capabilities = ["list"]
    }
    """;

VaultAclPolicyAdmin admin = new VaultAclPolicyAdmin(operatorVault);

// In production tooling: read current state, compute diff, and obtain
// change approval before performing the write.
admin.createOrUpdate(policyName, desiredHcl);

String storedHcl = admin.readHcl(policyName);
if (!storedHcl.contains("kv/data/apps/orders/*")) {
    throw new IllegalStateException("Policy readback incomplete");
}
~~~

The `contains` check only illustrates the readback step; it is **not sufficient** to prove semantic policy equivalence. In deployment tooling, read the full content, compare or parse the corresponding rules, and run capability tests. Vault may return content with formatting differences, so do not rely solely on raw string equality when semantic equivalence is the goal.

## 8. Spring Vault VaultSysOperations: High-Level Administrative API

In addition to `VaultOperations.read/write`, Spring Vault provides `VaultSysOperations`:

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.Policy;

VaultSysOperations sys = operatorVault.opsForSys();

// Read policy name list via the Spring Vault abstraction:
java.util.List<String> names = sys.getPolicyNames();

// Build a policy using Spring Vault's Policy model:
Policy policy = Policy.of(
    Policy.Rule.builder()
        .path("kv/data/apps/orders/*")
        .capabilities("read")
        .build()
);
sys.createOrUpdatePolicy("orders-reader", policy);
~~~

`VaultSysOperations` targets administrative operations wrapped by Spring Vault. There is one **important limitation to remember**: `sys.getPolicy(name)` operates on the `Policy` model and, per Spring Vault documentation, **cannot read back a policy stored in HCL**; it may throw `UnsupportedOperationException`. Therefore:

- When you need to read/write **full HCL** documents, choose `vault policy read/write` via CLI or an adapter using `VaultOperations` and the `policy` field of the current API.
- When managing policies via Spring Vault's `Policy` object, you can use `VaultSysOperations.createOrUpdatePolicy` and `getPolicyNames`.
- Do not assume `VaultSysOperations` methods always target `sys/policies/acl`. Some versions use the legacy `sys/policy` API; verify ACL permissions on the **actual path** called by the client.

The existence of both APIs does not mean you should write policies through both. Pick one consistent mechanism per deployment tool, document the exact endpoint, and verify state in Vault.

## 9. Permissions: Who May Read and Who May Modify Policies?

Permission to **manage policies** is distinct from permission to **use policies**. An application that only needs to read secrets must never have `create`/`update` on `sys/policies/acl/*`.

### 9.1. Read-Only Policy for an Auditor

Example for an auditor who only needs to list and read approved policies:

~~~hcl
# acl-policy-auditor.hcl
path "sys/policies/acl" {
  capabilities = ["list"]
}

path "sys/policies/acl/orders-reader" {
  capabilities = ["read"]
}
~~~

If an operator only needs one specific policy, do not grant global `read` on `sys/policies/acl/*`. `LIST` output exposes **policy names within the queried scope**; assess sensitivity before allowing global listing.

### 9.2. Name-Scoped Policy Deployment Permissions

A pipeline authorized to modify **exactly one** policy can be scoped to that named path:

~~~hcl
# acl-policy-deployer.hcl — example using the current ACL endpoint
path "sys/policies/acl/orders-reader" {
  capabilities = ["create", "read", "update"]
}
~~~

This is only a **least-privilege starting point**. Certain root-protected system operations or Vault version settings may require `sudo` on the permitted path; verify with `vault token capabilities` and a controlled test. Never grant `sudo` across all of `sys/*` just because a pipeline hit 403.

This restriction also **does not guarantee** complete pipeline safety: anyone authorized to edit `orders-reader` can expand permissions for **every token carrying that policy**, including their own account if it uses the same policy. Therefore, permission to modify policies is inherently an administrative privilege requiring review and monitoring. If `orders-reader` is widely shared, editing its contents has a broad blast radius even though the deployer can edit only one name.

### 9.3. Workloads Do Not Manage Policies

The Vault token for the `orders-api` service should carry only business permissions:

~~~hcl
# orders-api.hcl
path "kv/data/apps/orders/*" {
  capabilities = ["read"]
}
~~~

Do not grant `sys/policies/acl` or `sys/policy` to business tokens. Once an operator creates `orders-api` and binds it to the appropriate Kubernetes/AppRole role, tokens issued from that role carry permissions per the corresponding auth/policy setup.

**Do not modify `root` or `default` in exercises.** All experiments should use dedicated policy names, Vault mounts, and workload tokens in an isolated environment. With Vault Enterprise namespaces, policy management must target the service's intended namespace.

## 10. Safe Update Workflow in CI/CD

Updating a policy can immediately affect running workloads. A deployment workflow should include these steps:

~~~mermaid
flowchart TD
    A["HCL file in Git, reviewed"] --> B["Check syntax and paths"]
    B --> C["Read current policy from Vault"]
    C --> D{"Does policy name already exist?"}
    D -->|No| E["Create new policy"]
    D -->|Yes| F["Compare diff and assess risk"]
    F --> G{"Change approved?"}
    G -->|No| H["Stop, revise artifact"]
    G -->|Yes| I["Write full new content"]
    E --> J["Read back stored policy"]
    I --> J
    J --> K["Check capabilities with workload token"]
    K --> L{"Positive/negative tests pass?"}
    L -->|Yes| M["Record deploy + monitor"]
    L -->|No| N["Restore approved version per runbook"]
~~~

Concrete steps:

1. **Version control:** store HCL in Git, clearly identifying owner, paths, consuming workloads, and change intent.
2. **Syntax validation:** run `vault policy fmt` and linters if available; inspect KV v2 `data`/`metadata` paths and avoid overly broad grants.
3. **Read before write:** fetch the current policy, distinguishing "does not exist" from "permission denied"; if it exists, generate a diff before updating.
4. **Approve capabilities:** review `read`, `list`, `create`, `update`, `delete`, and `sudo` per path, including both added and removed permissions.
5. **Controlled write:** use `vault policy write` or `POST sys/policies/acl/:name` for the exact policy name; never submit an HCL document missing rules that must remain.
6. **Read back:** retrieve the stored content and compare against desired content. Parse HCL and verify semantics if the server reformats it.
7. **Verify tokens:** run `vault token capabilities` with the workload identity or an actual test; confirm valid paths are permitted and out-of-scope paths remain blocked.
8. **Monitor and roll back:** retain the prior policy version for recovery, keeping in mind that a rollback is also an immediate permission change and must be managed like a deployment.

In the Vault API, do not assume policy upsert supports KV v2-style compare-and-swap. If multiple pipelines can edit policies concurrently, design **orchestration locking in the deployment system** or clear single ownership to avoid overwriting each other's changes.

To prevent unintended privilege escalation, verify **both real data and external configuration**. For example, a policy for `kv/data/apps/orders/*` must never imply read access to `transit/keys/*` or `database/config/*`.

## 11. Integration Testing and Denial Cases

A test suite should use a dedicated dev/test Vault, an operator token with only the exercise's administrative permissions, and a workload token bound to the `orders-reader` policy.

| Case | Identity | Action | Expected Result |
|---|---|---|---|
| P01 | Operator | Call `GET sys/policies/acl/orders-reader` | Reads exact stored name and policy |
| P02 | Operator | Call `POST sys/policies/acl/orders-reader` with approved content | Creates/updates successfully |
| P03 | Operator | Call `LIST sys/policies/acl` | Includes `orders-reader` in list |
| P04 | Workload | GET KV v2 `kv/data/apps/orders/order-001` | Allowed if secret exists |
| P05 | Workload | LIST KV v2 `kv/metadata/apps/orders` | Succeeds after adding `list` |
| N01 | Workload | Read `kv/data/apps/payments/payment-001` | Denied when no other policy permits it |
| N02 | Workload | POST `sys/policies/acl/orders-reader` | Denied due to lacking policy admin permissions |
| N03 | Auditor | POST `sys/policies/acl/orders-reader` | Denied because auditor only has `read` |
| N04 | Operator token in wrong namespace or expired | Read/update policy | Denied by auth/authz; never interpreted as missing policy |
| N05 | Pipeline | Write policy containing invalid syntax | Vault returns error; active policy verified to remain in expected state |

Important point: when testing N01, if the workload also carries another policy (such as a customized `default`) granting that path, the request may not be blocked. Tests must observe **total effective capabilities**, not just the contents of `orders-reader` alone.

### Java JUnit 5: Reading and Creating/Updating via Operator

The test below focuses on the API flow; running it requires an isolated Vault fixture with policies permitted for integration tests, and operator and workload tokens supplied via separate security configuration:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

// Two clients created by the test fixture or Spring Test context,
// with two different workload identities.
final class VaultAclPolicyIntegrationTest {

    private final VaultOperations operatorVault;
    private final VaultOperations workloadVault;

    VaultAclPolicyIntegrationTest(
        VaultOperations operatorVault,
        VaultOperations workloadVault
    ) {
        this.operatorVault = operatorVault;
        this.workloadVault = workloadVault;
    }

    @Test
    void operatorCanWriteAndReadPolicy() {
        String hcl = """
            path "kv/data/apps/orders/*" {
              capabilities = ["read"]
            }
            """;

        VaultAclPolicyAdmin admin =
            new VaultAclPolicyAdmin(operatorVault);

        admin.createOrUpdate("orders-reader", hcl);
        String stored = admin.readHcl("orders-reader");

        assertTrue(stored.contains("kv/data/apps/orders/*"));
        assertTrue(admin.listNames().contains("orders-reader"));
    }

    @Test
    void workloadCannotModifyPolicy() {
        VaultAclPolicyAdmin workloadAdmin =
            new VaultAclPolicyAdmin(workloadVault);

        // Test uses a token without sys/policies/acl permissions.
        assertThrows(
            org.springframework.vault.VaultException.class,
            () -> workloadAdmin.createOrUpdate(
                "orders-reader",
                """
                path "kv/data/apps/orders/*" {
                  capabilities = ["read"]
                }
                """
            )
        );
    }
}
~~~

**Example limitations:** this snippet illustrates the assertions rather than a standalone runnable fixture. It requires provisioning two `VaultOperations` beans with separate authentication and cleaning up test policies under control. Use `@SpringBootTest` or a JUnit extension/constructor injection fitting your project version; never put literal tokens in the class. When a denial test throws, inspect the actual HTTP status/error code to distinguish a 403 ACL denial from connection failures or a sealed Vault.

In a complete integration test, beyond reading back the HCL string, verify individual capabilities of the **workload token** after creating and after updating the policy. For example:
- Before update: `read` on data works, `list` on metadata is denied.
- After update: `read` on data continues working and `list` on metadata is permitted.
- In both stages: workload cannot POST `sys/policies/acl/orders-reader`.

## 12. Common Error Analysis

| Symptom | Possible Cause | How to Verify and Resolve |
|---|---|---|
| `403 permission denied` reading policy | Token lacks `read` on `sys/policies/acl/:name`; wrong namespace or expired token | Check exact token, Vault namespace, and capabilities on the system path |
| `403` writing policy | Missing `create`/`update` or `sudo` requirement on a protected path | Compare operator permissions against actual endpoint; avoid overly broad `sys/*` grants |
| `404` reading policy | Policy name does not exist, or wrong namespace/endpoint | Compare `vault policy list` in the exact namespace; distinguish from connectivity errors |
| Write succeeds yet prior permissions vanish | Upsert replaced **the entire** policy content | Read back policy and restore approved rules |
| `VaultSysOperations.getPolicy` fails on HCL | Spring Vault model/parser limitation for HCL policies | Read via `VaultOperations.read("sys/policies/acl/:name")` or CLI |
| API returns `rules` instead of `policy` | Client calls legacy `sys/policy` endpoint | Follow the exact endpoint contract; do not mix response schemas |
| Workload keeps permission after deleting a rule | Token carries other policies granting the same capability | Check effective token capabilities and all attached policies |
| CLI `vault kv get` gets 403 despite `read` policy | Wrong KV v1/v2 API path; missing `kv/data/...` or wrong token/namespace | Verify mount, version, and actual path sent to Vault |
| KV LIST gets 403 while GET succeeds | Missing `list` on `kv/metadata/...` | Grant metadata permission on the required prefix if business logic needs it |
| Token lists policy name after deploy yet cannot read secret | Policy has wrong path, token expired, or another policy has `deny` | Inspect actual request path, effective capabilities, and Vault audit log |
| Policy update causes production outage | Missing diff/consumer/rollback checks | Restore reviewed version and re-verify affected workloads |

### Why You Should Not Guess from Status Codes Alone

A 403 error can come from the **Vault token**, **ACL path**, **namespace**, **root-protected rules**, or additional system restrictions. A 404 error can come from a non-existent policy or secret, wrong endpoint, or even systems hiding unauthorized resources. Accurate diagnosis requires knowing:
- Actual HTTP method and Vault path.
- Token namespace and identity.
- Policy names bound to the token and effective capabilities.
- Response/audit ID after masking sensitive values.
- Policy content read back from Vault.

Never write tokens, secret values, SecretIDs, or private keys to logs, build reports, or tickets.

## 13. Security When Managing Policies from a Java Application

Never let every business application instance call `createOrUpdatePolicy` on startup. That design turns a Java/config mistake into a system-wide permission change.

A more controllable architecture:

~~~mermaid
flowchart LR
    G["Git: HCL policies"] --> C["CI/CD or admin tool"]
    C --> P["Change approval"]
    P --> V["Vault System API: sys/policies/acl"]
    V --> A["Policy names bound to auth roles"]
    A --> T["Workload tokens"]
    T --> S["Spring Vault: KV / Transit / PKI / Database"]
~~~

The **operator account** used to deploy policies should be separate from **application accounts** that only read/write secrets. Audit logs must enable tracing who changed which policy, when, and via which workflow. Where you need to prevent a pipeline from escalating its own privileges via a policy it owns, implement separation of duties, approvals, and additional constraints supported by Vault Enterprise/namespaces.

In multi-environment products (`dev`/`staging`/`prod`), policy names may collide while contents and mounts differ. Never push a dev policy to prod based on name alone; verify Vault address, namespace, mount, and owner before writing.

### Pre-Update Checklist

- [ ] Confirmed exact Vault cluster, namespace, and policy name.
- [ ] Read current policy and saved a copy for review/rollback.
- [ ] Checked HCL syntax and diff of paths/capabilities.
- [ ] Identified which workloads currently carry that policy name.
- [ ] Checked KV v2 `data`/`metadata`, Transit, Database, and PKI scopes if applicable.
- [ ] Used a scoped operator identity rather than a permanent root token.
- [ ] Written via one consistent endpoint/API and read back the full result.
- [ ] Verified real token permissions for both allowed and denied cases.
- [ ] Monitored audit logs and permission errors after deployment.
- [ ] Kept a reviewed policy backup ready to restore if the change causes an incident.

## 14. Practice Exercises

**Exercise A — Create an ACL policy and verify read-only access.** Spin up a test Vault with KV v2 mounted at `kv`, and create a secret at `apps/orders/order-001` as an operator. Create policy `orders-reader` with only `read` on `kv/data/apps/orders/*`. Issue a workload token through an auth role using this policy. Verify reading the secret succeeds, while writing secrets and reading `apps/payments/*` are denied.

**Exercise B — Update the policy to add list permission.** Keep the name `orders-reader`. Add `list` on `kv/metadata/apps/orders` and `kv/metadata/apps/orders/*`; write it again via CLI or Java. Verify `vault kv list -mount=kv apps/orders/` works while the token still cannot write values or modify `sys/policies/acl/orders-reader`.

**Exercise C — Test overwrite risk.** In a test environment, create a policy with two rules. Then feed a pipeline an HCL version missing one rule and inspect the diff **before writing**. Discuss why upsert replaces the entire document and how to enforce approval whenever permissions are dropped or widened.

**Exercise D — Compare Spring Vault abstractions.** Read an HCL policy using `VaultOperations.read("sys/policies/acl/:name")`, then try `VaultSysOperations.getPolicy(name)` in your project's Spring Vault version. Note differences in data representation and exception handling.

### Self-Check Questions

1. Why is merely creating the `orders-reader` policy insufficient for the `orders-api` app to gain permissions automatically?
2. Why can updating a policy already assigned to a token affect running applications immediately?
3. If an application needs to `LIST` KV v2 keys, should the capability be granted on `data` or `metadata`?
4. Why can `POST sys/policies/acl/orders-reader` with one new rule drop an existing rule?
5. When Spring Vault cannot parse an HCL-written policy via `VaultSysOperations.getPolicy`, which API should you use?
6. A token has `read` on `kv/data/apps/orders/*` but also carries another policy granting broader access. Why might a negative test fail to be denied?
7. Why can permission to edit **even a single policy name** still create a privilege-escalation risk?

## 15. Summary

**Reading, creating, and updating ACL policies** are administrative functions of the Vault System API, typically performed via `LIST sys/policies/acl`, `GET sys/policies/acl/:name`, and `POST sys/policies/acl/:name`. Create and update share a single endpoint, and updates **replace the existing policy content**. Because policies govern the permissions of associated tokens, deployment workflows must read before writing, review diffs, read back results, and verify effective capabilities.

In Java, `VaultTemplate`/`VaultOperations` can call those endpoints directly; `VaultSysOperations` provides an administrative abstraction, though you must mind its limitations when reading HCL policies and differences between new and legacy endpoints. To uphold least privilege, let workloads consume policies through auth roles while a separate operational component manages policies with auditing and integration testing.

### References

- [HashiCorp Vault — System API: /sys/policies/](https://developer.hashicorp.com/vault/api-docs/system/policies)
- [HashiCorp Vault — Legacy System API: /sys/policy](https://developer.hashicorp.com/vault/api-docs/system/policy)
- [HashiCorp Vault — Policies: concepts](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Access controls with policies](https://developer.hashicorp.com/vault/tutorials/policies/policies)
- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — VaultSysOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html)
- [Spring Vault — Policy type](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Policy.html)
