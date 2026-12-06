# Listing and Configuring Auth Mounts in the Vault System API

In the **System API** chapter, we examine how to inspect and manage enabled *authentication methods* in HashiCorp Vault. A Java application using **Spring Vault** typically authenticates via AppRole, Kubernetes, AWS IAM, or another workload mechanism before reading KV secrets, using Transit encryption, or calling PKI. For those logins to work, **operators** need to know where each auth method is mounted, which type it uses, how token bounds are configured, and which policies authorize changes.

This lesson dives into two task groups:

1. **Listing/inspecting auth mounts**: retrieving the method list, identifying `path`, `type`, `accessor`, and current settings.
2. **Configuring auth mounts**: enabling a method at a desired path, tuning TTL/visibility, verifying the outcome, and handling changes safely.

The running example uses the **AppRole** auth method mounted at `approle-ci/` for CI/CD workload authentication. Other methods such as Kubernetes follow the same `sys/auth` contract while having their own backend configuration APIs. Administrative hands-on steps must be executed using an identity with **administrative privileges separated** from the token used daily by applications.

## 1. Distinguishing Auth Method, Auth Mount, and Secrets Engine

Vault supports many authentication methods: `token`, `approle`, `kubernetes`, `userpass`, `oidc`, and others. An **auth method** is the backend type that verifies identities; an **auth mount** is an instance of that backend enabled at a specific path. All mounts carry the `auth/` prefix when used for login.

For example, suppose an organization separates two environments:

| Backend Type | Mount Path in `sys/auth` Output | Login API (Example) | Purpose |
| --- | --- | --- | --- |
| `approle` | `approle-ci/` | `auth/approle-ci/login` | CI/CD workloads |
| `approle` | `approle-batch/` | `auth/approle-batch/login` | Batch jobs |
| `kubernetes` | `k8s-prod/` | `auth/k8s-prod/login` | Production Pods |
| `token` | `token/` | `auth/token/lookup-self` and token APIs | Foundational token operations |

Two auth mounts sharing `type=approle` **do not automatically share roles, settings, or policies**: `auth/approle-ci/role/orders` and `auth/approle-batch/role/orders` belong to two distinct backends.

Key distinctions:

- `sys/auth` manages **registration and general mount configuration**: listing, enabling, disabling, reading metadata, and tuning.
- `auth/<mount>/...` is the **business API inside the auth method**, such as `auth/approle-ci/role/orders` and `auth/approle-ci/login`.
- `sys/mounts` manages **secrets engines** (KV, Transit, PKI...). Never enable an auth method with `vault secrets enable`.
- `sys/mounts/auth/<mount>` and `sys/mounts/auth/<mount>/tune` are additional system paths to inspect/tune auth mounts in supporting Vault versions; policies on those paths are not automatically shared with `sys/auth/...`.

Do not confuse "enabling AppRole" with "creating an AppRole role". After enabling `approle-ci/`, no `orders` role, token policy, or login credentials exist yet. You must configure the backend and assign policies separately as needed.

## 2. Operational Flow Diagram

~~~mermaid
flowchart TD
    A[Operator retrieves inventory from sys/auth] --> B{Does mount approle-ci exist?}
    B -- No --> C[Enable type approle at path approle-ci]
    B -- Yes --> D{Is type approle?}
    D -- No --> E[Stop: path is occupied by another backend]
    D -- Yes --> F[Read mount config and tune]
    C --> F
    F --> G[Configure TTL and description per policy]
    G --> H[Read back sys/auth and tune]
    H --> I[Configure AppRole role and dedicated policy]
    I --> J[Test login with a test workload]
    J --> K[Verify token TTL and effective permissions]
~~~

Once a system is running, do not automatically invoke `enable` or `tune` during startup of every Spring Boot replica. These are **control plane** changes that can affect many workloads and should be managed through deployment tooling, approval workflows, and a separate operator identity. Business applications simply use the already-provisioned login method.

## 3. `sys/auth` HTTP API Contract Table

The paths below sit under the `/v1/` prefix in the HTTP API:

| Task | HTTP method | Path | Primary ACL Permissions |
| --- | --- | --- | --- |
| List auth mounts | `GET` | `/v1/sys/auth` | `read` on `sys/auth` |
| Enable auth mount | `POST` | `/v1/sys/auth/<path>` | `create/update` and `sudo` on the mount path |
| Read mount metadata | `GET` | `/v1/sys/auth/<path>` | `read` and `sudo` |
| Read tune config | `GET` | `/v1/sys/auth/<path>/tune` | `read` and `sudo` |
| Update tune config | `POST` | `/v1/sys/auth/<path>/tune` | `update` and `sudo` |
| Disable auth mount | `DELETE` | `/v1/sys/auth/<path>` | `delete` and `sudo` |

**`sudo` in Vault ACLs is not the operating system `sudo` command.** It is an additional capability required on *root-protected* endpoints. A token with `update` but without `sudo` will be denied when tuning or enabling an auth mount.

`<path>` is the mount name **without `auth/`**. For example, a mount whose login path is `auth/approle-ci/login` is managed at `sys/auth/approle-ci`. The mount name is not the method type: `approle-ci` is `path`; `approle` is `type`.

### 3.1. Listing Mounts: `GET /sys/auth`

~~~bash
# Run with an operator token authorized to read inventory.
vault auth list

# Includes accessor and mount configuration.
vault auth list -detailed

# Outputs JSON, convenient for automation.
vault auth list -format=json

# Equivalent using the System HTTP API.
curl --fail-with-body --silent --show-error \
  --header "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/sys/auth"
~~~

To avoid recording tokens in shell history, this example assumes `VAULT_TOKEN` is supplied via an appropriate secret environment mechanism; in real environments, prevent header values from being logged. Always use HTTPS/TLS to production Vault.

The response from `GET /v1/sys/auth` has `data` as a map whose keys are **mount paths with a trailing `/`**:

~~~json
{
  "data": {
    "token/": {
      "type": "token",
      "accessor": "auth_token_example",
      "description": "token based credentials",
      "config": { "default_lease_ttl": 0, "max_lease_ttl": 0 }
    },
    "approle-ci/": {
      "type": "approle",
      "accessor": "auth_approle_example",
      "description": "AppRole for CI workloads",
      "config": { "default_lease_ttl": 1800, "max_lease_ttl": 7200 }
    }
  }
}
~~~

This JSON illustrates only key fields, not a full response; `accessor` is dynamically generated by Vault and must not be guessed by name. A real response also includes `request_id`, plugin info, `local`, `seal_wrap`, `options`, and other version-dependent fields.

| Field | Interpretation | How to Use |
| --- | --- | --- |
| Key `approle-ci/` | Active mount path | Used to determine exact login/role endpoints |
| `type` | Backend type (`approle`, `kubernetes`...) | Verify the mount is the expected type |
| `accessor` | Vault-generated mount identifier | Used in identity aliases/audit correlation; do not hardcode |
| `description` | Operational label | Should describe the workload/team using the mount |
| `config.default_lease_ttl` | Default TTL issued by the mount, in seconds in response | Check against token management requirements |
| `config.max_lease_ttl` | Configured max TTL of the mount | Cross-check with cluster and role limits |
| `config.token_type` | Default/enforced service or batch token type | Understand differences between service tokens and batch tokens |
| `local`, `seal_wrap`, `options` | System flags or plugin options | Compare against underlying infrastructure settings |

When a TTL value is `0`, it usually means the mount **inherits** the relevant default configuration; it does not mean tokens live forever. Inspect the TTL of an actually issued token to confirm the effective limit.

Do not use `LIST /sys/auth` just because the task is called "listing". The official inventory API uses **HTTP GET**, corresponding to the `read` capability. `VaultOperations.list(...)` is meant for endpoints that support HTTP LIST, so it is not appropriate here.

### 3.2. Enabling a Mount: `POST /sys/auth/<path>`

Example enabling an additional AppRole mount:

~~~bash
# Execute in a test environment or via an approved admin workflow.
vault auth enable \
  -path=approle-ci \
  -description="AppRole for CI workloads" \
  approle

vault auth list -detailed
~~~

This makes AppRole accessible under `auth/approle-ci/...`. If the mount path already exists, Vault returns an error; never delete an old mount just to re-enable it. Treat path names as stable configuration because clients may actively use them to log in.

The corresponding HTTP body can look like:

~~~http
POST /v1/sys/auth/approle-ci
Content-Type: application/json

{
  "type": "approle",
  "description": "AppRole for CI workloads",
  "config": {
    "default_lease_ttl": "30m",
    "max_lease_ttl": "2h",
    "listing_visibility": "hidden"
  }
}
~~~

`type` identifies the actual auth plugin; `path` is in the URL. `config` is **mount-wide** configuration and does not include AppRole-role-specific fields like `role_id`, `secret_id`, or `token_policies`. To modify TTL after the mount already exists, use the `/tune` endpoint.

### 3.3. Reading and Updating Mount Tuning

~~~bash
# Read current tune parameters.
vault read sys/auth/approle-ci/tune

# Update via CLI with human-readable durations.
vault auth tune \
  -default-lease-ttl=30m \
  -max-lease-ttl=2h \
  -description="AppRole for CI workloads" \
  approle-ci/

# Read back to verify state.
vault read sys/auth/approle-ci/tune
~~~

Equivalent HTTP example setting TTLs in **seconds**:

~~~http
POST /v1/sys/auth/approle-ci/tune
Content-Type: application/json

{
  "default_lease_ttl": 1800,
  "max_lease_ttl": 7200,
  "description": "AppRole for CI workloads"
}
~~~

Common tune parameters:

| Parameter | Meaning | Risk If Misconfigured |
| --- | --- | --- |
| `default_lease_ttl` | Default TTL for tokens issued by the mount | Too long widens exposure of a leaked token; too short causes renewal errors |
| `max_lease_ttl` | Maximum TTL cap of the mount | Long-running workloads may break when tokens exhaust renewal window |
| `token_type` | Default/enforced service or batch token | Batch tokens have a different lifecycle than service tokens; do not pick arbitrarily |
| `description` | Mount description | Mislabeling causes operators to target the wrong mount |
| `listing_visibility` | Mount visibility in UI endpoints, e.g., `hidden`/`unauth` | Mistaking UI visibility for real access control |
| `audit_non_hmac_request_keys` and `audit_non_hmac_response_keys` | Keys allowed to appear un-HMAC'd in audit logs | Can leak sensitive details if misconfigured |
| `passthrough_request_headers`, `allowed_response_headers` | Headers passed to/from the plugin | Risk of header leakage or widening plugin surface if overly broad |

Avoid changing multiple unrelated parameters in a single tune call. `max_lease_ttl` should align with `default_lease_ttl` and individual role policies. Tuning TTL does not "immediately extend" existing tokens: applications must still track `lease_duration`, expiration time, and actual token renewability.

**Vault version note:** starting in **Vault 2.2.0 and later**, both `GET` and `POST` to `sys/mounts/auth/<path>/tune` also require `sudo`. Earlier versions may differ; `sys/auth/<path>/tune` already requires `sudo`. Policies for `sys/auth/...` do not automatically grant permissions on `sys/mounts/auth/...`. When upgrading Vault or Terraform providers, cross-check the exact endpoint called by the client against exact ACLs.

### 3.4. Disabling a Mount: High-Impact Operation

~~~bash
# Syntax illustration ONLY; DO NOT run on a mount serving production.
# vault auth disable approle-ci/
~~~

`DELETE /v1/sys/auth/approle-ci` or `vault auth disable approle-ci/` **removes the entire auth method at that mount**. Tokens issued from that auth method are invalidated per Vault mechanics, causing workloads that need to log in or renew to lose access. Re-enabling with the same name does not restore lost roles, configuration, accessor, or identity aliases.

Before any disable/migrate operation, inventory roles and clients, plan login path transitions, test, monitor login flows, and ensure an operator fallback exists. Never delete a mount to resolve an "already enabled" error.

## 4. Least-Privilege System API Permissions

Suppose the inventory-reading tool and the provisioning tool are separated:

~~~hcl
# Policy for an auth-mount inventory tool.
path "sys/auth" {
  capabilities = ["read"]
}
~~~

Example separate **provisioning operator** policy, scoped strictly to `approle-ci`:

~~~hcl
# Enable and read mount info for exactly one path.
path "sys/auth/approle-ci" {
  capabilities = ["create", "update", "read", "sudo"]
}

# Read/tune the same mount; no delete permission.
path "sys/auth/approle-ci/tune" {
  capabilities = ["read", "update", "sudo"]
}
~~~

Thus the provisioning tool is **not granted disable permission by default**. When using the alternative path in Vault 2.2.0+:

~~~hcl
# Only if the client actually reads/tunes via sys/mounts/auth.
path "sys/mounts/auth/approle-ci/tune" {
  capabilities = ["read", "update", "sudo"]
}
~~~

These paths do not authorize configuring roles inside AppRole. Permissions such as `auth/approle-ci/role/orders-service` must be granted by a separate policy assigned only to the principal responsible for managing roles. The token that the orders app uses to read `secret/data/orders/...` needs no `sys/auth` permissions whatsoever.

**Granting `sudo` in Vault is highly sensitive:** grant it only to controlled administrative principals with minimal scope. An operator able to create auth methods and define role/token policies can become a privilege-escalation vector if uncontrolled; enforce separation of duties, IaC review, auditing, and post-provisioning token verification.

`listing_visibility=hidden` only affects **how a mount appears on UI endpoints**; it does not replace Vault ACLs and does not stop a client that knows the path from attempting login. Real authorization comes from the auth backend, roles, token policies, identity, and other security layers.

## 5. Working with the System API in Spring Vault

Spring Vault provides `VaultOperations.opsForSys()` returning `VaultSysOperations`, which exposes:

- `getAuthMounts()`: lists `Map<String, VaultMount>`.
- `authMount(path, VaultMount)`: enables a mount at the chosen path.
- `authUnmount(path)`: disables a mount (for controlled workflows only).

Specifically for **mount tuning**, you can use `VaultOperations.write("sys/auth/<path>/tune", body)` to invoke the API. `VaultTemplate` handles the `/v1/` prefix based on the Vault endpoint; Java code does not prepend `/v1/`.

### 5.1. Read-Only Inventory in Java

Example Java 17+ service injected with `VaultOperations` (a Spring Vault bean configured with TLS and appropriate workload authentication):

~~~java
import java.util.Map;
import java.util.TreeMap;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultMount;

@Service
public class VaultAuthMountInventory {

    private final VaultOperations vault;

    public VaultAuthMountInventory(VaultOperations vault) {
        this.vault = vault;
    }

    public Map<String, String> getAuthTypesByPath() {
        Map<String, VaultMount> mounts = vault.opsForSys().getAuthMounts();
        Map<String, String> types = new TreeMap<>();

        mounts.forEach((path, mount) ->
                types.put(path, mount.getType()));

        return types;
    }
}
~~~

Example returned data:

~~~text
{
  "approle-ci/" = "approle",
  "k8s-prod/"   = "kubernetes",
  "token/"      = "token"
}
~~~

This is a **read-only** approach, suitable for an inventory tool holding a `read` token on `sys/auth`. Map keys include a trailing `/`. Do not call `getMounts()` to list auth methods: that method lists **secrets engine mounts**.

### 5.2. Provisioning and Tuning with a Separate Operator Identity

The following snippet illustrates an intentional administrative command. It checks whether the mount exists and matches the expected type before creating it; if the path is already taken by a different type, it throws an error instead of overwriting. **Do not call this from `@PostConstruct` or on every Spring Boot startup.**

~~~java
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultMount;

public final class AppRoleMountProvisioner {

    private static final String MOUNT_PATH = "approle-ci";
    private final VaultOperations adminVault;

    // adminVault MUST use an operator token/identity, never the app's.
    public AppRoleMountProvisioner(VaultOperations adminVault) {
        this.adminVault = adminVault;
    }

    public void ensureMounted() {
        Map<String, VaultMount> mounts =
                adminVault.opsForSys().getAuthMounts();
        VaultMount existing = mounts.get(MOUNT_PATH + "/");

        if (existing == null) {
            adminVault.opsForSys()
                    .authMount(MOUNT_PATH, VaultMount.create("approle"));
        } else if (!"approle".equals(existing.getType())) {
            throw new IllegalStateException(
                    "Mount path already has backend type " + existing.getType());
        }

        VaultMount readback = adminVault.opsForSys()
                .getAuthMounts().get(MOUNT_PATH + "/");

        if (readback == null || !"approle".equals(readback.getType())) {
            throw new IllegalStateException("Auth mount readback failed");
        }
    }

    public void tuneTtl() {
        // HTTP POST /v1/sys/auth/approle-ci/tune.
        // Per sys/auth API: TTLs are passed in seconds.
        adminVault.write(
                "sys/auth/" + MOUNT_PATH + "/tune",
                Map.of(
                        "default_lease_ttl", 1800,
                        "max_lease_ttl", 7200,
                        "description", "AppRole for CI workloads"));
    }
}
~~~

Run both steps under the operator identity, then **read back** the configuration:

~~~bash
vault auth list -detailed
vault read sys/auth/approle-ci/tune
~~~

When `write(...)` calls the tune endpoint and receives a bodyless success response, the Java return value may be `null`; **do not treat `null` as failure** if the call did not throw an exception. Base success on HTTP status/API exceptions and readback of the actual TTL/description. With concurrent operators, `getAuthMounts()` → `authMount()` can still hit a *race*: if another process creates the mount in between, Vault may reject it; manage rollout ownership and re-read after errors instead of blindly retrying creation.

This example omits approval gates, rollbacks, namespace handling, and AppRole's own policies. Those belong to a dedicated provisioning pipeline. If using Vault Enterprise namespaces or HCP Vault, verify requests run in the intended namespace; the client may need to configure the `X-Vault-Namespace` header. Inventory results are meaningful only within the queried namespace.

## 6. Configuring Inside the Auth Method: The Step After Mounting

Only after the `approle-ci/` mount exists do you configure the **AppRole role** and the policies that workload tokens will receive. This is a different API from `sys/auth`:

~~~bash
# Assumes policy "orders-read" was created separately with the needed read rights.
vault write auth/approle-ci/role/orders-service \
  token_policies="orders-read" \
  token_ttl="30m" \
  token_max_ttl="2h" \
  secret_id_ttl="10m" \
  secret_id_num_uses=1

# Read role configuration using an appropriate operational identity.
vault read auth/approle-ci/role/orders-service
~~~

When a workload logs in with AppRole, it calls `POST /v1/auth/approle-ci/login` using a securely distributed `role_id` and `secret_id`. Never commit those two values into example configs in Git or log token responses. In Spring Vault, specify the exact **AppRole mount path** (here `approle-ci`) when configuring `ClientAuthentication`; if code still points to the default `auth/approle/login`, login will fail even though the mount was enabled successfully.

### Multi-Layer TTL Constraints

An issued token depends simultaneously on:

1. Vault-wide/namespace bounds.
2. `default_lease_ttl` and `max_lease_ttl` on the auth mount.
3. Role-specific parameters such as `token_ttl`, `token_max_ttl`, `token_period`, usage limits, or token type (where supported).
4. Renewal behavior, remaining uses, and actual token state.

Therefore, configuring `token_ttl=1h` on a role does not guarantee a 1-hour token if the mount enforces a lower cap. Conversely, tuning the mount to 2 hours does not automatically extend already-issued tokens. Spring Vault's session manager must track and renew/re-authenticate according to actual behavior; tests must verify `auth.lease_duration`, `auth.renewable`, and token behavior.

### End-to-End Flow Example

~~~mermaid
sequenceDiagram
    participant O as Vault operator
    participant V as Vault
    participant A as Spring application
    O->>V: GET /sys/auth
    V-->>O: token/, approle-ci/, ...
    O->>V: POST /sys/auth/approle-ci (if not present)
    O->>V: POST /sys/auth/approle-ci/tune
    O->>V: Configure auth/approle-ci/role/orders-service
    O->>V: GET /sys/auth and /tune to verify
    A->>V: POST /auth/approle-ci/login
    V-->>A: Vault token + policies + TTL
    A->>V: GET /secret/data/orders/config
    V-->>A: Secret (if permitted by token policy)
~~~

Operator and workload steps use **two identities and two different permission sets**. Application services do not need to list/tune a mount simply to log in through it.

## 7. Error Handling and Monitoring

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `GET sys/auth` returns 403 | Inventory token lacks `read` capability | Check the exact policy/namespace; do not escalate the app token |
| `POST sys/auth/...` returns 403 | Missing `create/update` or `sudo` | Use an operator identity authorized for the path; inspect effective capabilities |
| `GET/POST .../tune` returns 403 | Missing `sudo`, or client calls `sys/mounts/auth/.../tune` while policy only grants `sys/auth/.../tune` | Match actual URL, Vault version, and corresponding ACL |
| Enable reports path already exists | Duplicate mount name | Read inventory, check `type` and ownership; do not disable to retry |
| `GET .../tune` returns 404 | Wrong path, mount missing, or wrong namespace | Check `sys/auth`, trailing slashes, and mount type |
| `vault auth list` shows AppRole yet login returns 404 | App calls `auth/approle/login` instead of `auth/approle-ci/login` | Synchronize AppRole path config in Spring Vault |
| Issued token has shorter TTL than expected | Mount max TTL, role TTL, or global max TTL caps it | Compare configuration layers and actual token lifetime |
| Workload gets 403 reading KV after mount change | Wrong policies bound to role/token | Check role, identity mapping, token policies; do not blindly grant `sys/auth` |
| Auth method disabled | Operations removed the mount; tokens from it became invalid | Halt rollout, recover via backup workflow, and reconfigure under control |
| 429, timeout, 5xx errors | Overload, Vault unready, leader change, or network issue | Bounded retries with jitter for reads; exercise caution with state-mutating calls |

A `403` error can stem from policy, namespace, or a `sudo` requirement; HTTP status alone is insufficient to diagnose it. Use audit logs/request IDs to pinpoint the cause, while avoiding printing tokens, SecretIDs, RoleIDs, or sensitive auth data in logs.

Operational metrics worth tracking:

- **Count and inventory of auth mounts** by namespace, `type`, `path`, and drift from desired state.
- **Login success/failure rate** per mount and role; spikes in 403/429, auth latency, and tokens nearing expiration.
- **Control-plane config events**: enable, tune, disable, `description`/`token_type` changes, or TTL adjustments; record operator identity and request ID.
- **Config hygiene**: mounts with no valid roles, TTLs exceeding internal policy, roles issuing overly broad tokens, or stale mounts.

If using Micrometer, you can define custom metrics like `vault_auth_mount_inventory_count` or `vault_auth_login_failure_total`. These are **illustrative application/monitoring metric names**, not built-in Spring Vault defaults. Audit log details must follow HMAC settings and sensitive-data protection policies.

## 8. Integration Testing Against the API Contract

In a test Vault instance or isolated lab environment, run the following checks:

| Scenario | Action | Pass Criteria |
| --- | --- | --- |
| List mounts | Call `GET /sys/auth` with an inventory-only token | Returns `data` map; every key has `path/` and valid `type` |
| Missing read permission | Use an app token without `sys/auth` | Receives 403, yet can still log in via its assigned auth method |
| Enable AppRole | Enable a new `approle-ci` mount with operator token | `sys/auth` returns mount with `type=approle` and an `accessor` |
| Duplicate enable | Call enable a second time on the same path | API rejects it; existing backend/roles remain intact |
| Wrong mount type | Path exists with `type=kubernetes` while provisioning code expects `approle` | Code halts and reports type mismatch |
| Tune TTL | Set `1800/7200` seconds then read back `/tune` | Returned values reflect 30 minutes / 2 hours |
| Missing `sudo` | Token with `update` but without `sudo` calls tune | Denied with 403 |
| Tune endpoint difference | Test `sys/auth/.../tune` and `sys/mounts/auth/.../tune` on Vault 2.2+ | Each endpoint enforces its own ACL; both require `sudo` |
| Auth method enabled without roles | Call login with an unprovisioned AppRole | Rejected; no unauthorized token issued |
| Token lifecycle | Create AppRole role, log in, and read token TTL | TTL and policies honor global/mount/role bounds; renewal behaves as expected |
| Namespace isolation | List the same path in a different namespace | Inventories/roles do not bleed across namespaces |

For disable testing, run **only on a lab-dedicated mount** with no credentials from live systems. Afterward, observe the impact on logins/tokens and reset the lab per procedure; never include mount deletion in automated tests running on shared environments.

Java tests can run against a pre-provisioned test Vault instance and assert the output of `VaultSysOperations.getAuthMounts()`, rather than mocking the very method under test. Create/tune tests require a dedicated operator token; read-only tests use a lower-privilege token to verify boundaries.

## 9. Common Design Mistakes

1. **Confusing `type` with `path`:** enabling `approle` at `approle-ci/` while clients still log in at `auth/approle/login`.
2. **Using `sys/mounts` for auth:** that API manages secrets engines; auth uses `sys/auth` or `VaultSysOperations.getAuthMounts()`.
3. **Granting `sudo` to applications:** mount management permissions do not serve normal secrets/Transit/PKI reads.
4. **Treating `listing_visibility=hidden` as login blocking:** this only affects UI visibility; login permissions remain enforced by the backend and policies.
5. **Reading `default_lease_ttl=0` as infinite token lifetime:** understand inheritance and verify against actual issued tokens.
6. **Automatically disabling and re-enabling on "already mounted":** can revoke tokens, wipe roles/config, and disrupt systems.
7. **Treating `vault.write(.../tune) == null` as failure:** many system endpoints return an empty body on success; verify via readback.
8. **Ignoring Vault version and actual endpoints:** `sudo` requirements for `sys/mounts/auth/<path>/tune` changed in Vault 2.2+; policies must match the path used by the client.

### Self-Check Questions

1. How does `GET /v1/sys/auth` differ from `GET /v1/sys/mounts` in what it lists?
2. When the list output contains key `approle-ci/` with `type=approle`, what is the client's AppRole login URL?
3. Why can a policy granting `update` on `sys/auth/approle-ci/tune` still receive 403?
4. Does configuring `default_lease_ttl=30m` on a mount automatically extend currently active tokens to 30 minutes?
5. Why must the operator token managing auth mounts be separated from the Spring application token reading KV?
6. When `VaultSysOperations.getAuthMounts()` shows a mount already exists with `type=kubernetes` while automation wants to enable `approle` at the same path, what should you do?
7. Which readback steps confirm that a mount was enabled properly and an application can actually log in?

## 10. Takeaways

**An auth mount is an authentication method instance located under `auth/<mount>/`.** `sys/auth` lets operators list, enable, and tune mounts; role/identity configuration lives in each auth method's dedicated API. In Spring Vault, `opsForSys().getAuthMounts()` and `authMount(...)` provide high-level system operations, while `VaultOperations.write("sys/auth/.../tune", ...)` handles tuning requests.

Every change must be governed by **exact paths, proper ACLs and `sudo`**, configuration readback after writes, and verification of **token TTL, policies, and real logins**. Applications that only read secrets or use Transit/PKI should authenticate through pre-provisioned auth mounts without carrying mount-management privileges at runtime.

### References

- [HashiCorp Vault — System API `/sys/auth`](https://developer.hashicorp.com/vault/api-docs/system/auth)
- [HashiCorp Vault — Authentication methods](https://developer.hashicorp.com/vault/docs/auth)
- [HashiCorp Vault — `vault auth enable`](https://developer.hashicorp.com/vault/docs/commands/auth/enable)
- [HashiCorp Vault — `vault auth tune`](https://developer.hashicorp.com/vault/docs/commands/auth/tune)
- [HashiCorp Vault — ACL policies and `sudo` capability](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Important changes, `sys/mounts/auth/.../tune` in Vault 2.2.0+](https://developer.hashicorp.com/vault/docs/updates/important-changes)
- [Spring Vault — `VaultSysOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html)
- [Spring Vault — `VaultMount`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultMount.html)
- [Spring Vault — `VaultOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
