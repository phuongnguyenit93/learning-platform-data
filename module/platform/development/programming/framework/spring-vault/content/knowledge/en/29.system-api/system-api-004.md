# Listing and Configuring Secrets Engine Mounts with the System API in Spring Vault

## 1. What Is a Mount and Why Manage It?

HashiCorp Vault provides multiple **secrets engines** such as KV, Transit, PKI, and Database. To use an engine, an administrator **enables/mounts** it at a path in Vault. For example, the same KV engine type can have two mounts, `team-a/` and `team-b/`; secrets, policies, and associated settings are managed per mount.

With **SPRING_VAULT**, Java applications typically access already-configured mounts through `VaultTemplate` or dedicated Spring Vault APIs. When you need to list mounts, enable a new engine, or change a description or default TTL, you use the **Vault System API**, primarily the `sys/mounts` endpoint group. This is Vault infrastructure administration work, separate from application flows that read KV secrets, encrypt with Transit, request PKI certificates, or manage tokens/leases.

After this lesson, you will be able to:

- Distinguish **engine type**, **mount path**, **secret path**, and **namespace**.
- List and read mount configuration using the Vault CLI, System API, or `VaultTemplate`.
- Create a mount, adjust certain parameters via the **tune** operation, and verify the effective configuration.
- Understand the `sudo` capability, how to scope administrative permissions, TTL effects, and the risk of data loss on unmount.
- Design controlled, observable, and testable mount management operations.

## 2. Distinguishing Engine, Mount, and Secret Path

| Concept | Example | Meaning |
| --- | --- | --- |
| **Engine type** | `kv`, `database`, `transit`, `pki` | Kind of capability implemented by Vault |
| **Mount path** | `team-kv/` | Location where an engine instance is attached in Vault |
| **API path inside the mount** | `team-kv/data/app/config` (KV v2) | Business endpoint defined by the engine |
| **Mount management path** | `sys/mounts/team-kv` | System API endpoint to administer the mount |
| **Namespace** | Organization-configured Vault Enterprise namespace | Management scope where mounts and ACLs apply |

For example, `team-kv/` is the **mount path**, whereas `team-kv/data/app/config` is the path to read a KV v2 secret version. Do not use `sys/mounts/team-kv` to read secret contents; that endpoint returns **mount configuration**, not KV values.

An engine can be mounted multiple times, each with its own path and configuration. When listing mounts, response keys usually carry a trailing slash, such as `team-kv/`; when sending create/tune operations, you can specify `team-kv` or `team-kv/` per the respective syntax.

```mermaid
flowchart TD
    Vault[Vault in current namespace]
    Sys[System API sys/mounts]
    MountA["Mount team-kv/  (KV v2)"]
    MountB["Mount payments-transit/ (Transit)"]
    MountC["Mount internal-pki/ (PKI)"]
    Vault --> Sys
    Sys -. List / configure .-> MountA
    Sys -. List / configure .-> MountB
    Sys -. List / configure .-> MountC
    MountA --> KVA["team-kv/data/app/config"]
    MountB --> TR["payments-transit/encrypt/card-key"]
    MountC --> PKI["internal-pki/sign/server-role"]
```

**Do not confuse the System API with secrets engines:** `sys/` is the system path providing Vault administrative operations; secret data and cryptographic operations remain under the engine's API at the enabled mount.

## 3. System API Endpoints for Managing Mounts

The following API group is central:

| HTTP | Endpoint | Purpose | Nature |
| --- | --- | --- | --- |
| GET | `/v1/sys/mounts` | List secrets engine mounts within authorized scope | Read admin info |
| GET | `/v1/sys/mounts/:path` | Read details of a single mount | Read admin info |
| POST | `/v1/sys/mounts/:path` | Enable a new secrets engine at the specified path | Modifies infrastructure; requires high privilege |
| DELETE | `/v1/sys/mounts/:path` | Unmount/disable the engine at the specified path | **Can lose data and revoke resources** |
| GET | `/v1/sys/mounts/:path/tune` | Read tunable mount settings | Read info |
| POST | `/v1/sys/mounts/:path/tune` | Adjust mount settings such as description or TTL | Modifies engine configuration |

Full REST paths begin with `/v1/`; when passing paths to `VaultTemplate`, use relative paths such as `sys/mounts` and `sys/mounts/team-kv/tune` without prepending `/v1/`.

Some `sys/mounts` operations are **protected endpoints** and require the `sudo` capability in addition to the corresponding `read/create/update/delete` capability. Even though the System API can be invoked through `VaultTemplate`, enabling, tuning, or disabling mounts must be performed by a least-privilege administrative identity. Do not use a regular secret-reading application token to manage mounts.

### 3.1. Example Entries in a Mount List

The response from GET `sys/mounts` can contain a set of entries like the following (fields and values simplified):

```json
{
  "data": {
    "team-kv/": {
      "type": "kv",
      "description": "Secrets of team applications",
      "options": {
        "version": "2"
      },
      "config": {
        "default_lease_ttl": 0,
        "max_lease_ttl": 0,
        "force_no_cache": false
      }
    },
    "payments-transit/": {
      "type": "transit",
      "description": "Payment encryption keys"
    }
  }
}
```

This is an **illustrative response**, not output from a live Vault instance. Fields vary by Vault version, engine type, Enterprise features, and caller permissions. A TTL value of `0` in mount configuration usually means **inherit the system default**, not that secrets expire immediately or live forever. Some engines do not apply these TTLs per item, such as KV storing static secrets.

The system may also contain built-in mounts such as `sys/`, `identity/`, and `cubbyhole/`. Do not assume every listed entry was created by an operator or can be disabled like a business engine.

## 4. Listing Mounts with the Vault CLI

In an isolated lab environment logged into Vault with appropriate permissions:

```bash
# Display mounted secrets engines.
vault secrets list

# Also display engine type, version, description, TTL, options...
vault secrets list -detailed

# Read a specific mount via the System API.
vault read sys/mounts/team-kv

# Read tunable configuration parameters.
vault read sys/mounts/team-kv/tune
```

Run these read commands only when the mount exists and the token has permissions. If `team-kv/` has not been enabled, targeted read requests will fail.

From the output, observe:

- `path`: where the mount is accessed, e.g., `team-kv/`.
- `type`: secrets engine type; KV v2 still typically reports `type=kv`.
- `options.version`: for KV, the string `"2"` indicates KV v2; do not infer this from the mount name.
- `description`: description of the mount's purpose/ownership.
- `default_lease_ttl` and `max_lease_ttl`: TTL settings applied to leases supported by the engine, bounded by system and backend limits.

**Note:** `vault secrets list -detailed` returns mount configuration metadata, not the secret values stored in KV. Once you know the mount, secret read/write APIs must match the engine type and version.

## 5. Enabling a New Secrets Engine

Suppose the operations team wants to enable **KV v2** at `team-kv/`. Reference CLI command:

```bash
# Run only on a practice Vault or when the change has been approved.
vault secrets enable \
  -path=team-kv \
  -description="Secrets of team applications" \
  -version=2 \
  kv
```

Conceptually, this command corresponds to the request:

```http
POST /v1/sys/mounts/team-kv
X-Vault-Token: <ADMIN_TOKEN>
Content-Type: application/json

{
  "type": "kv",
  "description": "Secrets of team applications",
  "options": {
    "version": "2"
  }
}
```

**This is a request format example**, not a recommendation to put tokens in documentation or source code. Spring Vault's token manager or the Vault CLI supplies authentication securely.

Before enabling, verify the mount path is unused and does not conflict with system paths or other mounts. Re-enabling an already existing path does not simply update its configuration; it may be rejected because the path is already mounted.

After enabling, verify:

```bash
vault secrets list -detailed
vault read sys/mounts/team-kv/tune
```

**Key distinction:** `type=kv` combined with `options.version=2` selects KV v2 from the start. KV v1 and KV v2 have different API contracts, versioning, and metadata; changing the version of a mount that already holds data must follow the engine's supported upgrade/migration procedure rather than editing `options.version` and assuming existing records are compatible.

## 6. Tuning an Active Mount's Configuration

Once a mount exists, some properties can be adjusted via `sys/mounts/:path/tune`. For example:

```bash
# Update a mount's description in an authorized environment.
vault secrets tune \
  -description="KV v2 for team application configuration" \
  team-kv/

# TTL example for a secrets engine that issues dynamic leases.
# Assumes database/ mount already exists and supports lease management.
vault secrets tune \
  -default-lease-ttl=1h \
  -max-lease-ttl=24h \
  database/
```

An equivalent HTTP tune request looks like:

```http
POST /v1/sys/mounts/database/tune
X-Vault-Token: <ADMIN_TOKEN>
Content-Type: application/json

{
  "default_lease_ttl": "1h",
  "max_lease_ttl": "24h"
}
```

Values shown here are illustrative. Check global TTL limits, role/backend settings, and workload requirements before choosing values. Changing a mount's TTL **is not guaranteed to automatically update existing leases**. Effective lease lifetimes may also be capped by a role's own `max_ttl` or other constraints.

### 6.1. Tuning Is Not Engine Business Configuration

| Configuration Group | Example Path | Effect |
| --- | --- | --- |
| **General mount settings** | `sys/mounts/database/tune` | Description, default/max lease TTL, general mount parameters |
| **KV v2-specific settings** | `team-kv/config` | `max_versions`, `cas_required`, `delete_version_after` per KV v2 contract |
| **Database role config** | `database/roles/reporting` | Credential creation privileges, creation/revocation SQL, TTL, backend-specific role policy |
| **PKI role config** | `pki/roles/server` | Allowed domains, max TTL, key usage, certificate issuance constraints |
| **Transit key config** | `transit/keys/card-key` | Key attributes, rotation, encryption/decryption permissions |

For example, `max_versions` is a **KV v2** data version retention policy, not the mount's `max_lease_ttl`. Do not try to tune engine-specific attributes via the System API when the engine defines its own configuration endpoint.

## 7. Reading Mount Info from Java with VaultTemplate

In a Spring Vault application, `VaultTemplate.read("sys/mounts")` can retrieve administrative mount data. The following Java 17+ example only **reads** and maps selected fields to a simple record. It assumes Vault returns `data` as a map from mount path to metadata, matching the typical endpoint shape:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultMountCatalog {

    private final VaultTemplate vaultTemplate;

    public VaultMountCatalog(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public record MountInfo(
            String path,
            String type,
            String description,
            String kvVersion
    ) {}

    public Map<String, MountInfo> listMounts() {
        VaultResponse response = vaultTemplate.read("sys/mounts");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no mount data");
        }

        Map<String, MountInfo> mounts = new LinkedHashMap<>();
        for (Map.Entry<String, Object> row : response.getData().entrySet()) {
            String mountPath = row.getKey();
            if (!(row.getValue() instanceof Map<?, ?> info)) {
                continue; // Skip entries that are not mount metadata.
            }
            Object type = info.get("type");
            if (!(type instanceof String typeName)) {
                continue;
            }

            String description =
                    info.get("description") instanceof String value ? value : "";
            String kvVersion = "";
            if (info.get("options") instanceof Map<?, ?> options) {
                Object version = options.get("version");
                if (version instanceof String str) {
                    kvVersion = str;
                }
            }
            mounts.put(
                    mountPath,
                    new MountInfo(mountPath, typeName, description, kvVersion)
            );
        }
        return Map.copyOf(mounts);
    }
}
```

When reading `sys/mounts`, grant permission only to an **administrative identity**. Avoid exposing the full mount list over a public application HTTP endpoint; the list can disclose secrets engine layout and internal system names.

If a particular Spring Vault release or Vault API version returns a different structure, compare against actual responses and adjust the mapping. Avoid casting to `Map<String, Map<String, String>>` because mount metadata contains nested maps as well as `boolean`, integer, or list values.

### 7.1. Example When an Application Only Needs to Verify One Mount

In many applications, checking a specific mount at startup is more useful than listing all mounts:

```java
VaultResponse response = vaultTemplate.read("sys/mounts/team-kv");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Mount team-kv is unavailable");
}

Object type = response.getData().get("type");
if (!"kv".equals(type)) {
    throw new IllegalStateException("Expected KV engine at team-kv");
}
```

However, System API read access is not a prerequisite for an application to read KV secrets. If a workload only needs KV, test with an authorized data request instead of granting extra `sys/mounts` permissions. Separating infrastructure checks from business logic helps minimize application privileges.

## 8. Creating and Tuning Mounts with VaultTemplate.write()

`VaultTemplate.write(path, body)` sends a POST to Vault with the Java body serialized as JSON. It can invoke the System API when used inside **an administrative tool with an appropriate identity, ACL, and change workflow**.

### 8.1. Enabling KV v2

```java
import java.util.Map;

import org.springframework.vault.core.VaultTemplate;

public class VaultMountAdmin {
    private final VaultTemplate vaultTemplate;

    public VaultMountAdmin(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public void enableTeamKvV2() {
        Map<String, Object> body = Map.of(
                "type", "kv",
                "description", "Secrets of team applications",
                "options", Map.of("version", "2")
        );

        // POST /v1/sys/mounts/team-kv.
        // Use only when the path does not yet exist and the change is approved.
        vaultTemplate.write("sys/mounts/team-kv", body);
    }

    public void tuneDatabaseTtl() {
        Map<String, Object> body = Map.of(
                "default_lease_ttl", "1h",
                "max_lease_ttl", "24h"
        );

        // POST /v1/sys/mounts/database/tune.
        // database/ must exist, and roles/backend must be TTL-compatible.
        vaultTemplate.write("sys/mounts/database/tune", body);
    }
}
```

**Do not repeatedly call enable on every application startup.** Creating a mount is a provisioning operation belonging to infrastructure configuration/administrative automation that checks desired state. Calling `write` against an admin endpoint at every startup easily causes 400/403 errors or hard-to-track mutations.

Responses from enable/tune operations may return no payload; `VaultTemplate.write(...)` can return `null` when Vault responds with an empty body. To verify, **read back** `sys/mounts/:path` or `sys/mounts/:path/tune` and compare the key fields. Never interpret a `null` response from `write` as definitive proof that the operation failed.

### 8.2. When You Need GET, POST, or DELETE Operations

| `VaultTemplate` API | Typical HTTP Method | System API Example |
| --- | --- | --- |
| `read(path)` | GET | `sys/mounts`, `sys/mounts/team-kv/tune` |
| `write(path, body)` | POST | `sys/mounts/team-kv`, `sys/mounts/database/tune` |
| `delete(path)` | DELETE | `sys/mounts/team-kv` |

Never call `delete("sys/mounts/team-kv")` just to test connectivity. Unmounting can **make secrets at that mount inaccessible, delete engine data, and revoke associated resources/leases according to backend behavior**. If you need to move a mount path, look up the **remount** API and its preconditions; never change a path on production data via a disable → enable sequence.

## 9. System API Administrative Permissions

Permissions to read/write business secrets are distinct from engine administration permissions. An application workload reading KV v2 normally only needs permissions on `team-kv/data/...`. It has no reason to use `sys/mounts/*`.

Illustrative HCL policy scoped for an **admin group** authorized to manage the `team-kv` mount (verify exact capabilities per Vault version and real operations):

```hcl
# List mounts: read permission assigned to an admin role.
path "sys/mounts" {
  capabilities = ["read"]
}

# Manage exactly one mount at the permitted path.
# Privileged system operations also require "sudo".
path "sys/mounts/team-kv" {
  capabilities = ["create", "read", "update", "sudo"]
}

path "sys/mounts/team-kv/tune" {
  capabilities = ["read", "update", "sudo"]
}
```

This policy is **illustrative**: grant permissions matching specific administrative requirements, test with a test token, and inspect audit logs and permission error codes. `delete` is omitted here because the sample workflow does not need unmounting. Never grant broad `sys/mounts/*` or root tokens to all microservices.

A business application reading KV v2 gets its own policy:

```hcl
path "team-kv/data/app/*" {
  capabilities = ["read"]
}
```

With KV v2, reading/listing metadata may require permissions on `team-kv/metadata/...` depending on the operation; `read` on `data` does not implicitly allow LIST on `metadata`. Spring Vault does not bypass ACLs even when calling `VaultTemplate`.

**Workload authentication** such as Kubernetes auth or AppRole issues tokens per role/policy. An application token whose TTL expires can be renewed or re-authenticated per configuration, but you must never elevate a workload's privileges just to let it auto-enable mounts. Use a dedicated administrative account/identity with an audit trail for provisioning.

### 9.1. Namespaces in Vault Enterprise

When deploying multiple namespaces, `sys/mounts` operates within the namespace targeted by the request. A `team-kv/` mount in two different namespaces is not necessarily the same engine or shared data. Verify the namespace from client configuration/`X-Vault-Namespace` header; do not assume the mount list in one namespace represents the whole cluster.

## 10. TTL, Leases, and Mount Configuration

`default_lease_ttl` and `max_lease_ttl` are frequently mistaken for data lifetimes across all engines.

- **Dynamic secrets**: database credentials or dynamic secrets can issue leases with a `lease_id` and `lease_duration`. The actual granted TTL is influenced by mount config, role, backend, request, and system max TTL.
- **Vault tokens**: have their own TTL, renewal, and lifecycle via auth/token. Adjusting the database mount's TTL does not extend a workload's token.
- **Transit keys**: Transit keys themselves do not expire solely because of the mount's `default_lease_ttl`. Key rotation and key versions follow a separate lifecycle.
- **PKI certificates**: X.509 certificates carry `notBefore/notAfter` signed by the CA; changing the mount's TTL does not alter `notAfter` on already-issued certificates. Certificates must be reissued before expiry.
- **KV v2 secrets**: are static data with versions and metadata. Mount lease TTLs do not turn KV data into leased dynamic credentials; settings like `delete_version_after` belong to KV v2's own API.

For example, lowering `max_lease_ttl` on `database/` to 12 hours may affect leases **newly issued or renewed in the future**, depending on backend limits and rules; test with actual roles. Do not assume all existing leases are updated instantaneously.

## 11. Safe Mount Modification Workflow

Administrative operations can affect every application using a mount. A practical workflow:

1. **Inspect:** list mounts, check engine type, mount path, KV version, description, TTL, and namespace. Identify which workloads/configs rely on the mount.
2. **Define desired state:** enable a new engine, change description/TTL, or adjust an engine-specific setting. Choose the exact API.
3. **Review permissions:** use an admin identity scoped to the required path; confirm proper audit logging and bounded token lifetime.
4. **Assess impact:** check path conflicts, active leases, ACL policies, backups, and rollback mechanisms. Changing TTL can impact new secret issuance; unmounting risks data loss.
5. **Apply one change:** use the Vault CLI or `VaultTemplate.write(...)` under an approved change workflow, recording the desired version/config.
6. **Readback:** read `sys/mounts/:path` and `sys/mounts/:path/tune` to verify. For KV v2, also inspect engine-specific endpoints if version or data changed.
7. **Business verification:** confirm Java applications can read secrets per ACL, obtain leases, encrypt with Transit, or sign PKI on the target mount; monitor errors after the change.

```mermaid
flowchart TD
    A[List and read current mount] --> B{Mount exists?}
    B -->|No| C[Validate path and enable engine]
    B -->|Yes| D[Compare current configuration]
    D --> E{Change needed?}
    E -->|No| F[Confirm unchanged]
    E -->|Yes| G[Tune parameters or use engine-specific API]
    C --> H[Readback configuration]
    G --> H
    H --> I[Verify business access and monitor]
    F --> I
```

**Never use unmount as a troubleshooting step.** If disabling an engine is strictly required, identify affected data and consumers, backup/restore policies, and recovery plans. If you only need to rename a path, evaluate remount instead of deleting the old mount and recreating it.

## 12. Common Errors and Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `403 permission denied` calling `sys/mounts` | Token lacks `read` or `sudo` required by the endpoint | Check ACL on the exact path and admin identity type; do not use root tokens as a long-term workaround |
| `400/404` when enabling or reading a mount | Path already in use, mount missing, wrong path, unsupported engine type | Check mount list, endpoint syntax, and plugin config |
| Mount created but app fails to read secret | Wrong KV v2 path, missing `data/metadata` permissions, role not configured | Check engine contract, ACL, and which mount the app uses |
| `write(...)` returns `null` | Admin endpoint succeeded with an empty response body | Read back mount config instead of assuming failure |
| TTL tuned yet leases unchanged | Existing lease or role/backend enforces a tighter limit | Check newly issued/renewed leases and TTL precedence |
| Expected mount missing | Different namespace or missing permissions | Verify namespace, token, and administrative scope |
| Secrets lost after disable | Unmount deleted/disabled the engine and its data | Stop further changes; initiate recovery from backup and audit logs |

Pay attention to **timeouts, retries, and idempotency**. Repeating a POST enable when a response is lost can trigger "mount already exists" on the next attempt. The right approach is to **read back actual state** and reconcile configuration rather than retrying blindly. Likewise, never retry a DELETE unmount when the outcome is uncertain.

Monitoring should separate metrics:

- Mount/tune change counts and outcomes by operation type; rely on Vault audit logs.
- System API 4xx/5xx errors and latency; separate permission errors from backend failures.
- Application failures reading KV, creating database credentials, encrypting with Transit, or issuing PKI certs after changes.
- Token health for admin identities and token/lease health for secret-consuming workloads.

Never log tokens, secret payloads, or private keys in request/response logs. Mount lists may contain internal names that should be controlled when exporting metrics or dashboards.

## 13. Integration Testing

On an isolated **test Vault** (using Testcontainers or Vault dev), a meaningful test suite should cover:

1. **List/read mount:** enable KV v2 at `test-team-kv/`, verify `sys/mounts` reports `type=kv` and `options.version="2"`.
2. **Tune/readback:** update `description` via `sys/mounts/test-team-kv/tune` and read back to confirm exact match.
3. **Negative ACL:** an app token with only `test-team-kv/data/*` permissions cannot invoke System API mount management; a dedicated admin identity succeeds per policy.
4. **No duplicate path:** attempt to enable the same mount path again, verifying the app handles the error and reads back state instead of creating another mount.
5. **Version-correct business API:** write/read KV v2 using the proper KV API; verify code using a KV v1 path or missing `data/` is not silently treated as successful.
6. **Dynamic engine TTL:** if a test database backend is available, configure TTL, acquire a lease, and check actual `lease_duration` and renewal limits. Do not use KV as a lease TTL test.
7. **System errors:** simulate expired tokens, unreachable Vault, 403/404, and empty response bodies; verify logging, bounded retries, and readback.

Unmount testing should run **only on dedicated test mounts** with disposable data. Never target production mounts with destructive tests.

## 14. Key Takeaways and Self-Check Questions

- `sys/mounts` is the **System API to list and administer secrets engines**, not an endpoint for reading secret contents.
- The mount path determines where the engine is routed; `type` and `options` determine the engine type and behavior, such as KV v2.
- `read(...)` issues GET to inspect mounts; `write(...)` issues POST to enable or tune when authorized. Always **read back configuration** after a change.
- `sys/mounts/:path/tune` manages common mount attributes; engine-specific KV/Transit/PKI/Database settings have dedicated endpoints.
- Appropriate admin permissions—potentially including `sudo`—are required. Secret-reading application tokens must not have permissions to enable, tune, or disable mounts.
- **Unmounting can destroy data and affect leases.** Every mount change requires state verification, permission checks, impact analysis, and monitoring.

**Scenario 1:** `team-kv/` has `type=kv` and `options.version="2"`. A Java app calls `VaultTemplate.read("team-kv/app/config")` and gets 404. What do you check?

**Hint:** This is KV v2. You must use the data endpoint with `data/` or `opsForKeyValue(..., KV_2)`, while verifying ACLs and that the secret exists.

**Scenario 2:** An administrator increases `default_lease_ttl` on `database/` from 1 hour to 2 hours. Can we conclude that all existing database credentials automatically get extended by 1 hour?

**Answer:** No. Effective TTL depends on the current lease, role, backend, max bounds, and subsequent renew/issue actions.

**Scenario 3:** An application has `read` permission on a KV secret but receives 403 when calling `sys/mounts`. Is this necessarily a deployment bug?

**Answer:** No. That can be proper least-privilege access control: an application consuming secrets does not need permissions to list or configure mounts.
