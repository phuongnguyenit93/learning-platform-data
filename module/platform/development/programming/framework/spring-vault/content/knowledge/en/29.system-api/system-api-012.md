# Determining Required Permissions for Each System Operation in Spring Vault

## 1. Why Must the System API Have Separate Authorization?

A Java application using **SPRING_VAULT** can retrieve KV secrets, issue dynamic credentials, encrypt with Transit, or request PKI certificates through **HashiCorp Vault**. These business requests are typically authorized on secrets engine paths such as `kv/data/app/config`, `transit/encrypt/customer-key`, or `pki/sign/web-server`.

Other capabilities belong to the **System API** under `sys/`: listing and enabling secrets engines, configuring auth methods, managing policies, audit devices, leases, and system status. These operations can affect many workloads or the entire Vault cluster. A token that only reads secrets must not automatically be permitted to enable mounts, delete policies, or disable auditing.

To determine exact permissions, answer **four questions** together:

1. Which **Vault path** and **namespace** will the request target?
2. Which **HTTP method/operation** does that endpoint use, and what base capability does it require?
3. Is the endpoint **root-protected**, requiring the additional `sudo` capability?
4. Which identity should hold that permission: **workload**, **administrative automation**, or **operator**?

Lesson goal: write narrowly scoped HCL policies, inspect capabilities with the Vault CLI/API, read System APIs via `VaultTemplate`, understand the causes of 403 errors, and test authorization boundaries. This forms the foundation for workload authentication, token/lease management, monitoring, and engine operations in Spring Vault.

## 2. Vault Capabilities: Understand Them Before Writing Policies

Vault uses **path-based ACL policies**. Each `path "..."` block grants a specific set of capabilities. Common capabilities include:

| Capability | Purpose | Note When Cross-Checking APIs |
| --- | --- | --- |
| `read` | Read data or configuration | Usually corresponds to HTTP GET |
| `list` | List keys/resources | Maps to Vault **LIST** operation; regular GET does not imply LIST |
| `create` | Create a new resource or value | May map to POST/PUT depending on the endpoint |
| `update` | Modify or perform an action on a resource | Many POST APIs use `update`, including renew, rotate, and tune |
| `patch` | Partial update when the endpoint supports HTTP PATCH | Not supported by every engine or Vault version |
| `delete` | Delete, disable, or revoke a resource | Impact may be irreversible |
| `sudo` | Special privilege for **root-protected** endpoints | Must be paired with the required action capability; `sudo` does not grant everything on its own |
| `deny` | Explicit denial | Overrides allowing capabilities when policies are merged |

One critical rule: **HTTP method is a clue for finding the capability, not an absolute lookup table**. For instance, a POST can map to `create`, `update`, or an endpoint with specific conditions. Always check the documentation for the **exact endpoint and Vault version** to confirm.

### 2.1. Why `sudo` Differs from a Root Token

The `sudo` capability in a policy allows an authorized identity to access **endpoints requiring elevated privilege**, provided that identity also holds the corresponding action capability. It does not turn a regular token into an omnipotent root token.

For example:

```hcl
path "sys/mounts/team-kv/tune" {
  capabilities = ["read", "update", "sudo"]
}
```

Meaning: allows the corresponding read/tune operations on that specific path, even when the endpoint requires `sudo`. This policy **does not** grant `delete` on `sys/mounts/team-kv` and **does not** grant administrative rights over all mounts.

**Never use broad wildcards** such as `path "sys/*"` with multiple capabilities, or hand a root token to a microservice just to get past a 403 error. Doing so can allow altering system-wide state.

### 2.2. Policy Merging and Path Scope

- A token can receive multiple policies through an auth method/role. Vault evaluates all applicable policies to determine effective capabilities.
- An explicit `deny` rule overrides allow grants from other policies.
- Paths inside policies are **logical Vault paths**, without the `/v1/` prefix—for example, `sys/mounts/team-kv`.
- `*` and `+` in policy syntax have specific matching semantics; avoid assuming wildcards behave like standard filesystem globs or regular expressions. For sensitive admin paths, spell out exact paths.
- In Vault Enterprise, **namespace** defines path and token scope. A policy granted in one namespace does not grant equivalent access in another namespace.

To stay in control, inspect effective capabilities on the **actual token used to call the API**, then test the request in an authorized environment.

## 3. Permission Mapping Table by System API Group

The table below shows **common starting paths and capabilities**. `sys/` endpoints vary in requirements by function and version. The administrative requirements column highlights cases needing special review; cross-check the HTTP API docs for your running Vault version before applying in production.

| Operation Group | Typical Path / HTTP Method | Starting Capability | Administrative Requirements |
| --- | --- | --- | --- |
| Check health | GET `sys/health` | Often accessible without a token, depending on network setup | No admin rights needed for liveness |
| Check seal status | GET `sys/seal-status` | Status endpoint can be queried without an ACL token | Restrict network access if metadata is sensitive |
| List secrets engines | GET `sys/mounts` | `read` | Check `sudo` requirement for root-protected endpoints |
| Read a single mount | GET `sys/mounts/:path` | `read` | Typically within operator scope |
| Enable secrets engine | POST `sys/mounts/:path` | `create`/`update` per API | High admin privilege; typically requires `sudo` |
| Tune mount | POST `sys/mounts/:path/tune` | `update` | May require `sudo`; scope per mount |
| Disable/unmount | DELETE `sys/mounts/:path` | `delete` | High privilege; risk of data loss |
| List auth methods | GET `sys/auth` | `read` | Operator/security-admin; review `sudo` |
| Enable auth method | POST `sys/auth/:path` | `create`/`update` per API | Admin privilege; may require `sudo` |
| Disable auth method | DELETE `sys/auth/:path` | `delete` | Can break workload login flows |
| Read ACL policy | GET `sys/policies/acl/:name` | `read` | Handle carefully because policies expose permission layout |
| Write ACL policy | PUT/POST `sys/policies/acl/:name` | `create`/`update` | Security-admin/dedicated automation only |
| Delete ACL policy | DELETE `sys/policies/acl/:name` | `delete` | Can strip permissions from roles |
| List audit devices | GET `sys/audit` | `read` | Security operator; review `sudo` |
| Enable audit device | PUT/POST `sys/audit/:path` | `create`/`update` | Sensitive admin operation |
| Disable audit device | DELETE `sys/audit/:path` | `delete` | Can eliminate event audit trail |
| Lookup lease | PUT/POST `sys/leases/lookup` | `update` | Depends on endpoint, ownership/role, and policy |
| Renew lease | PUT/POST `sys/leases/renew` | `update` | Scoped to manageable leases |
| Revoke lease | PUT/POST `sys/leases/revoke` | `update` | Can sever active credentials/resources |
| List leases by prefix | LIST `sys/leases/lookup/:prefix` | `list` | Privileged endpoint; review `sudo` and scope |
| Check current token permissions | POST `sys/capabilities-self` | `update` per endpoint | Checks current token permissions only; never escalates |

Never copy this table wholesale into a blanket policy. **The decisive step is checking each endpoint's contract**: other maintenance operations like `sys/seal`, `sys/step-down`, or `sys/rotate` have special requirements and operational consequences. Authorize them under dedicated maintenance workflows rather than bundling them into mount/lease inspection roles.

### 3.1. Distinguishing `sys/` from Business Paths

Two similar-looking requests can have very different ACLs:

| Purpose | Path | Who Should Have Access? |
| --- | --- | --- |
| Read KV v2 data | `team-kv/data/app/config` | Workload authorized to read app configuration |
| Manage KV v2 mount | `sys/mounts/team-kv` | Infrastructure administration team |
| Request a certificate | `pki/sign/web-server` | Workload assigned an appropriate PKI role |
| Configure PKI engine | `sys/mounts/pki/tune` and PKI config APIs | Operator/PKI administrator |
| Encrypt with Transit | `transit/encrypt/app-key` | Workload authorized to encrypt |
| Enable or disable Transit mount | `sys/mounts/transit` | Administrator |
| Use existing Vault token | Authorization/Vault token header | Request auth credential; does not imply `sys/*` access |

Permissions on `sys/mounts/pki` **do not automatically permit** `pki/sign/web-server`, and vice versa. Vault evaluates the **exact path** requested. A service that only needs to sign CSRs has no reason to tune the PKI mount's TTL.

## 4. Six-Step Workflow for Exact Permission Determination

When a new feature needs to call the Vault System API, proceed in order:

1. **Define the real operation:** e.g., "read mount list", "tune TTL", "renew lease", "delete auth method"—avoid vague labels like "manage Vault".
2. **Look up the exact API endpoint:** obtain path, HTTP method, body, and `root-protected` notes from docs for your running Vault version.
3. **Determine capabilities:** map GET/POST/PUT/PATCH/DELETE/LIST to exact requirements. If the endpoint is root-protected, place `sudo` on the exact path and only for an admin identity.
4. **Constrain the scope:** specify exact mount, role, policy name, or lease prefix; separate read-only, provisioning, and maintenance roles.
5. **Verify with a real token:** run `vault token capabilities -self <path>` or `sys/capabilities-self`, then run a matching test request in a test environment.
6. **Readback and audit:** verify the result, reconcile expected state, inspect audit logs, and handle permission-change scenarios.

```mermaid
flowchart TD
    A[Define system operation] --> B[Select endpoint and HTTP method]
    B --> C[Check capabilities and root-protected status]
    C --> D[Write policy for exact path]
    D --> E[Authenticate with role-appropriate identity]
    E --> F[Check capabilities-self]
    F --> G{Sufficient permissions?}
    G -->|No| H[Review ACL and namespace]
    H --> C
    G -->|Yes| I[Test request in test environment]
    I --> J[Readback / audit / monitoring]
```

**Note:** `capabilities-self` reflects effective ACL permissions on the path; it does not guarantee a request will succeed if the body is invalid, the mount does not exist, engine config is missing, or business preconditions fail.

## 5. Example: Permissions Needed to List and Tune One Mount

Suppose a KV v2 secrets engine is already mounted at `team-kv/`. An internal operator tool needs to inspect the mount and update its description, while **never** being allowed to disable it or create other mounts.

Business requirements:

- GET `sys/mounts` to inspect the list, if the organization permits operators to view all mounts.
- GET `sys/mounts/team-kv` and GET `sys/mounts/team-kv/tune` to read settings.
- POST `sys/mounts/team-kv/tune` to update description or appropriate TTLs.
- No permission for DELETE `sys/mounts/team-kv` or writes to `sys/mounts/other-mount`.

Example HCL policy for the operator identity, illustrating capabilities commonly needed when endpoints are protected:

```hcl
# Grant only if the operator genuinely needs to view the entire mount list.
path "sys/mounts" {
  capabilities = ["read", "sudo"]
}

# Read metadata only for the assigned mount.
path "sys/mounts/team-kv" {
  capabilities = ["read", "sudo"]
}

# Read and update tune settings for that exact mount.
path "sys/mounts/team-kv/tune" {
  capabilities = ["read", "update", "sudo"]
}
```

When deploying, cross-check Vault docs for `sudo` requirements per endpoint. Avoid adding `create` or `delete` "just in case"; if enabling a new mount is needed, create a separate provisioning role.

### 5.1. Checking Permissions via CLI

Assume the CLI is logged in with the **operator token to test**:

```bash
# Displays only effective capabilities on paths without making changes.
vault token capabilities -self sys/mounts
vault token capabilities -self sys/mounts/team-kv
vault token capabilities -self sys/mounts/team-kv/tune
vault token capabilities -self sys/mounts/other-mount/tune

# Read request (run once policy allows it).
vault read sys/mounts/team-kv/tune
```

Expected: `team-kv`'s tune path shows `read`, `update`, and `sudo` if required by the endpoint; `other-mount/tune` receives no accidental access. If `deny` is returned, inspect policies bound to the role, the active token, namespace, and any other `deny` policies.

**Verification rule:** check against the **exact path** sent by Spring Vault—never test a prefix-missing path or add `/v1/` inside policies. LIST, GET, and POST endpoints in the same API family may require checking different paths.

## 6. Separating Roles Under Least Privilege

A clean way to organize is splitting into clear roles:

| Role | Example Permissions | What to Avoid |
| --- | --- | --- |
| **Java workload** | `read` on `team-kv/data/app/*`, `update` on `transit/encrypt/app-key` | Admin rights on `sys/mounts/*`, `sys/auth/*` |
| **Observer/monitoring** | Read-only access to required and permitted health/metrics endpoints | Enable/unmount, token creation, policy edits |
| **Mount operator** | Read mounts and tune an assigned mount | `delete` mounts or modifying all auth methods |
| **Provisioning automation** | Enable/configure exact mount or auth path per workflow | Long-lived root tokens, Vault-wide wildcard policies |
| **Security administrator** | Manage ACL policies and auditing under dedicated procedures | Sharing admin tokens across applications |
| **Lease operator** | Lookup/renew/revoke leases within an approved scope | Unbounded prefix revocation |

Separating roles also aids troubleshooting: a Java API receiving 403 on `sys/mounts` may be **correct authorization design**, not a bug to fix. If an application only reads KV, adjust the health check design or rely on pre-configured mounts rather than elevating workload permissions.

### 6.1. Example Policy for a Java Workload Using KV v2

```hcl
# Read secret values strictly within the application's config branch.
path "team-kv/data/app/*" {
  capabilities = ["read"]
}

# Add only if the app genuinely needs to LIST KV v2 metadata.
path "team-kv/metadata/app/*" {
  capabilities = ["list"]
}
```

This policy contains **no** `sys/*`. In KV v2, `data/` and `metadata/` are distinct structures; `read` on `data/` does not imply `list` on `metadata/`.

### 6.2. Example Health-Monitoring-Only Role

`sys/health` provides active/standby/sealed state per the HTTP API contract and is commonly used for readiness/liveness; token use and network controls depend on configuration. Never grant broad `sys/*` to an application that only needs a health check.

Separate Vault **readiness state** from **configuration read rights**: a successful health response does not prove a workload has permission to read KV, call Transit, or invoke administrative System APIs.

## 7. Auth Method and Policy Permissions: Tracing Cascading Effects

The System API also manages auth methods via `sys/auth`. For example:

```bash
# Read command requiring corresponding operator permission.
vault auth list

# Admin configuration example, only in an authorized environment.
vault auth enable -path=service-approle approle
```

Once AppRole is enabled at `service-approle/`, applications log in via `auth/service-approle/login`, a **different path** from `sys/auth/service-approle` used to administer the auth mount.

Similarly:

- `sys/policies/acl/my-policy` manages the **policy definition**.
- `auth/token/create` issues tokens governed by token roles, policies, and auth method constraints.
- `sys/capabilities-self` inspects **effective** permissions of the active token.

A workload allowed to log in via AppRole must not implicitly modify roles, enable new auth methods, or edit policies. Broad permission to edit ACL policies can enable **privilege escalation**; grant it only to independent security identities with logging and change control.

### 7.1. Audit Devices

Audit devices record requests to Vault per configuration. `sys/audit` and `sys/audit/:path` form a sensitive administrative group. Permission to disable an audit device must be controlled far more strictly than permission to list devices, because losing auditing impairs incident investigation.

Never bundle `delete` on `sys/audit/*` into policies for managing mounts, leases, or certificates. Testing audit enable/disable should happen in an isolated environment with observation and recovery plans.

## 8. Distinguishing Lease Operations from Token TTL

Some Java applications hold **dynamic secret leases**, such as database credentials issued from `database/creds/reporting`. Vault returns `lease_id`, `lease_duration`, and `renewable`. Checking, renewing, or revoking leases can go through `sys/leases/*`.

| Task | Typical Endpoint | Risk If Over-Provisioned |
| --- | --- | --- |
| Look up lease status | `sys/leases/lookup` | Discloses credential and infrastructure metadata |
| Renew lease | `sys/leases/renew` | Extends resources beyond intended lifetime |
| Revoke lease | `sys/leases/revoke` | Cuts off active database accounts or resources |
| Revoke by prefix | `sys/leases/revoke-prefix/:prefix` | Revokes batches of leases and causes wide disruption |

For regular flows, prefer lease management mechanisms natively supported by **Spring Vault**. Never grant prefix revocation to every workload; backends, roles, tokens, and associated policies can themselves bound renewal and revocation.

**Token TTL differs from secret lease TTL.** A token used to call the System API has its own lifecycle. Renewing a token does not extend a signed X.509 certificate or automatically renew every database credential; conversely, `sys/leases/renew` permission does not make a token an admin.

### 8.1. Do Not Infer Safety from GET vs. POST

A GET request to a dynamic credential endpoint can **create a brand-new credential** even though it uses `read(...)`. A POST to `sys/leases/revoke` invalidates resources, whereas a POST to `sys/capabilities-self` merely checks ACLs. To design permissions and retries properly, understand **each endpoint's business semantics** rather than assuming every GET is harmless or every POST behaves alike.

## 9. Java Example: Reading the System API with VaultTemplate

In Spring Vault, `VaultTemplate` uses the configured Vault endpoint, TLS settings, token, and authentication mechanism. Its general API can invoke System APIs without building a separate custom REST client.

The following Java 17+ example implements **mount-list reading** strictly for operators:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultSystemMountReader {

    private final VaultTemplate vaultTemplate;

    public VaultSystemMountReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public record MountInfo(String type, String description) {}

    public Map<String, MountInfo> listMounts() {
        VaultResponse response = vaultTemplate.read("sys/mounts");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("No data from sys/mounts");
        }

        Map<String, MountInfo> result = new LinkedHashMap<>();
        for (Map.Entry<String, Object> entry
                : response.getData().entrySet()) {
            if (!(entry.getValue() instanceof Map<?, ?> fields)) {
                continue;
            }
            if (!(fields.get("type") instanceof String type)) {
                continue;
            }
            String description =
                    fields.get("description") instanceof String text
                            ? text : "";
            result.put(entry.getKey(), new MountInfo(type, description));
        }
        return Collections.unmodifiableMap(result);
    }
}
```

This code **does not grant itself permissions**; the token inside `VaultTemplate`'s session must be authorized by ACLs to perform GET `sys/mounts`. If Vault requires `sudo` on this endpoint, the operator role must also carry that capability on the exact path. Without sufficient permissions, the request fails and the application must handle the error rather than switching to a root token.

### 9.1. Separating Admin Code from Business Applications

If mount tuning is needed, place it inside an **independent administrative service** using a separate Vault identity:

```java
import java.util.Map;

import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class VaultMountTuner {

    private static final String TUNE_PATH =
            "sys/mounts/team-kv/tune";

    private final VaultTemplate adminVaultTemplate;

    public VaultMountTuner(VaultTemplate adminVaultTemplate) {
        this.adminVaultTemplate = adminVaultTemplate;
    }

    public void updateDescription(String description) {
        if (description == null || description.isBlank()) {
            throw new IllegalArgumentException("Description is required");
        }

        // POST requires matching update/sudo policy on the path.
        // Assumes team-kv already exists.
        adminVaultTemplate.write(
                TUNE_PATH,
                Map.of("description", description)
        );

        // Some endpoints return an empty body on successful POST;
        // verify via GET instead of relying on write()'s return value.
        VaultResponse after = adminVaultTemplate.read(TUNE_PATH);
        if (after == null || after.getData() == null
                || !description.equals(after.getData().get("description"))) {
            throw new IllegalStateException(
                    "Mount tune verification failed");
        }
    }
}
```

This pattern uses a fixed mount rather than accepting raw paths from HTTP requests. If dynamic mount names are accepted, enforce an **allowlist** from trusted config and check operator authorization at the application layer. Never inject an admin token into every service's bean, never call tune on every application startup, and never let end users drive `sys/*` endpoints directly.

### 9.2. Handle Errors Instead of Auto-Escalating Privileges

| Request Outcome | Initial Diagnosis | Next Step |
| --- | --- | --- |
| HTTP 403 | Token lacks capability, lacks `sudo`, or hits `deny` policy | Check effective token, role/policy, namespace, and path |
| HTTP 404 | Endpoint/mount does not exist or wrong route | Verify mount/path and engine state |
| HTTP 400 | Missing field or invalid request body | Check API contract; do not tweak ACLs by guesswork |
| HTTP 429/5xx | Rate limit or Vault server error | Bounded retries for retry-safe ops; alert |
| POST succeeds yet `VaultResponse` is null | Endpoint returned empty body | Read back to verify the change |
| Capabilities look right yet op fails | Invalid body, config, quota, system state, or additional policy | Read error message safely and compare with actual API |

Never log tokens, private keys, secret contents, or sensitive responses during diagnostics. Attach safe correlation/request IDs to cross-reference audit logs per organizational policy.

## 10. Checking Permissions via sys/capabilities-self

The `sys/capabilities-self` endpoint evaluates ACLs for the **calling token** given a list of candidate paths. It helps verify policies before attempting real changes.

CLI example:

```bash
# Log in with the operator token under test before running.
vault token capabilities -self sys/mounts
vault token capabilities -self sys/mounts/team-kv/tune
vault token capabilities -self sys/auth
vault token capabilities -self sys/audit

# Check an out-of-scope path.
vault token capabilities -self sys/mounts/other-team/tune
```

`vault token capabilities -self ...` does not emit secret values. Using the HTTP API directly, an illustrative request looks like:

```http
POST /v1/sys/capabilities-self
X-Vault-Token: <OPERATOR_TOKEN>
Content-Type: application/json

{
  "paths": [
    "sys/mounts",
    "sys/mounts/team-kv/tune",
    "sys/mounts/other-team/tune"
  ]
}
```

Vault returns effective capabilities per path (JSON shape varies depending on querying one vs. multiple paths). Do not confuse this endpoint with `sys/capabilities` or `sys/capabilities-accessor`: APIs that inspect other tokens have separate admin requirements and constraints.

An illustrative response might indicate:

```json
{
  "data": {
    "sys/mounts": ["read", "sudo"],
    "sys/mounts/team-kv/tune": ["read", "update", "sudo"],
    "sys/mounts/other-team/tune": ["deny"]
  }
}
```

This is an **illustrative sample**, not observed output from a live Vault. Its purpose is verification: paths assigned to the operator must carry the right capabilities, while out-of-scope paths must not accidentally carry `update/sudo/delete`.

### 10.1. Do Not Treat an ACL Check as Proof Every Request Will Succeed

`sys/capabilities-self` confirms **ACL policy** at the moment queried. A subsequent operation can still fail due to token expiry, policy edits, namespace mismatches, missing plugins/roles, rate limits, or malformed request bodies. Therefore, pair capability checks with real endpoint tests and state readback.

## 11. Sample Policies for Three Staff Roles

Instead of one monolithic admin policy, compose narrow policy fragments assigned by role.

### 11.1. Mount Observer

```hcl
path "sys/mounts" {
  capabilities = ["read", "sudo"]
}

path "sys/mounts/team-kv" {
  capabilities = ["read", "sudo"]
}

path "sys/mounts/team-kv/tune" {
  capabilities = ["read", "sudo"]
}
```

Permission to list all mounts can disclose internal metadata; grant `sys/mounts` only if monitoring genuinely requires it. Even with `sudo`, this policy permits neither updates nor deletes.

### 11.2. Automation Permitted Only to Tune One Mount

```hcl
path "sys/mounts/team-kv/tune" {
  capabilities = ["read", "update", "sudo"]
}
```

Automation uses a dedicated identity for configuration changes. It has no right to disable mounts; if enabling is needed, declare separate create permission strictly on the provisioned path under an approved change process.

### 11.3. Secret-Reading-Only Microservice

```hcl
path "team-kv/data/app/config" {
  capabilities = ["read"]
}
```

This microservice **needs no System API permissions**, even though it uses `VaultTemplate`. Authentication via Kubernetes auth or AppRole issues tokens bound to the exact policy. For token TTLs, leases, Transit, or PKI, add only the business permissions genuinely required.

**Scope note:** these HCL examples illustrate authorization design and do not guarantee compatibility across every Vault version/deployment. Always check the *Capabilities* and *sudo/root-protected* sections in endpoint docs and test with the exact target identity.

## 12. Common Mistakes

**Mistake 1: "GET is read, POST is update, so just map by HTTP method."**  
Insufficient. Vault has `list`, `create`, `patch`, `delete`, and `sudo` endpoints. Determine permissions from the API contract, not HTTP method alone.

**Mistake 2: "Having `sudo` lets you do everything."**  
Wrong. `sudo` supplements privileged endpoints; the token still needs the action capability and matching path. Explicit ACL `deny` rules can still block access.

**Mistake 3: "Reading secrets means you can inspect or tune the mount."**  
Wrong. `team-kv/data/...` and `sys/mounts/team-kv/tune` are independent permission branches. A 403 on the System API may be intentional security design.

**Mistake 4: "Grant `sys/*` for operational convenience."**  
Dangerous. It can open access to configure auth, policies, auditing, mounts, and other system controls. Enumerate each path requiring access.

**Mistake 5: "Renewing leases, tokens, and certificates shares the same permission."**  
Wrong. Dynamic secret leases, Vault tokens, and X.509 certificates have distinct lifecycles and APIs. `sys/leases/renew` does not extend `notAfter` on a signed certificate.

**Mistake 6: "Returning 403 means we have to use a root token."**  
Wrong. Inspect path, namespace, operation, effective policies, and `sudo` requirements. Grant only the missing role-appropriate permissions after assessing impact.

## 13. Integration Testing and Monitoring

In a test Vault isolated from production, create distinct test roles and tokens:

1. **Read-only workload:** permission to read one KV v2 secret. Verify reading the secret succeeds, while GET `sys/mounts` and POST `sys/mounts/team-kv/tune` are denied.
2. **Mount observer:** read permission on the right System APIs. Verify GET succeeds while POST tune and DELETE unmount are denied.
3. **Mount tuner:** `read/update/sudo` on `sys/mounts/test-kv/tune`. Update the test mount description and read back successfully; verify tuning an out-of-scope mount is denied.
4. **Missing sudo:** grant `update` intentionally without `sudo` on a root-protected endpoint; verify denial and add the exact capability when required by docs.
5. **Policy deny:** attach a policy containing `deny` to a test path; verify `capabilities-self` and real requests reflect the denial.
6. **Token expiry:** issue a test token with a short TTL; verify the Spring Vault client re-authenticates or reports errors appropriate to the configured auth method.
7. **Namespace and path:** if using Enterprise, test identical mount names under two namespaces to ensure policies and data stay isolated.
8. **Readback and audit:** after a successful mutation, inspect actual configuration, audit logs, and metrics; never treat an empty POST response as failure.

Never run actual disable/unmount operations on production mounts to test permissions. When testing `delete` is required, use only a test mount with disposable data and controlled blast radius.

For monitoring, track Vault 403/429/5xx error rates by endpoint group, System API latency, mount/policy/audit change counts, token expirations, and downstream impact on services reading KV, Transit, PKI, or dynamic secrets. Never log tokens, private keys, or secret values.

## 14. Scenario Exercises

**Scenario A — Policy Missing `sudo`**

An operator is granted:

```hcl
path "sys/mounts/team-kv/tune" {
  capabilities = ["read", "update"]
}
```

The operator calls POST `sys/mounts/team-kv/tune` and receives 403. What should you check?

**Solution:** Check token/namespace, verify in docs whether the endpoint is root-protected, and run `vault token capabilities -self sys/mounts/team-kv/tune`. If the endpoint requires `sudo` and this operator is an authorized tuning identity, grant `sudo` **on that specific path**, retry, and read back; never grant a root token.

**Scenario B — Application Denied When Listing Mounts**

A microservice reads `team-kv/data/app/config` successfully, yet GET `sys/mounts` returns 403. Should extra permissions be granted?

**Solution:** Not necessarily. If the service only reads secrets, that is proper authorization. A separate operator tool can inspect mounts when operationally needed.

**Scenario C — Overly Broad Policy Update Permissions**

An automation job can POST `sys/policies/acl/:name` for any policy name. Even without direct `sys/mounts/*` rights, what risk does this pose?

**Solution:** Permission to edit policies can affect roles and privileges of other identities, potentially creating privilege-escalation paths depending on system setup. Protect it as a security-admin capability by constraining policy names, caller identities, auditing, approval workflows, and execution scope.

**Scenario D — POST Succeeds Yet Program Reports Failure**

Automation tunes a mount via `VaultTemplate.write(...)`; Vault succeeds but returns an empty body. Java code sees `null`, assumes failure, and repeatedly retries POST.

**Solution:** A `null` response does not mean an error for bodyless write endpoints. Read back `sys/mounts/:path/tune` and compare against expected values, retrying with bounds only when genuinely needed.

## 15. Conclusion

To **determine permissions for each system operation**, start from the *exact endpoint*, *HTTP operation*, *base capability*, *`sudo` requirement*, and *calling identity*. Apply path-scoped policies, verify permissions with `vault token capabilities -self` or `sys/capabilities-self`, test requests in an appropriate environment, and read back state after changes.

In Spring Vault, `VaultTemplate` provides an authenticated path to Vault APIs, yet **does not replace Vault ACLs**. Clear separation of privileges among KV/Transit/PKI-consuming applications, monitoring operators, and System API admin tools reduces risk and keeps operations transparent and testable.

### References

- [HashiCorp Vault – ACL policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault – System backend HTTP API](https://developer.hashicorp.com/vault/api-docs/system)
- [HashiCorp Vault – Token capabilities](https://developer.hashicorp.com/vault/docs/commands/token/capabilities)
- [Spring Vault – VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
