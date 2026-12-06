# VaultSysOperations and Administrative Operation Scope

## 1. Lesson Objectives and the Role of the System API

**HashiCorp Vault** has two distinct groups of access needs. A typical Java application reads KV secrets, requests dynamic credentials, encrypts data with Transit, or obtains PKI certificates. A Vault operator, on the other hand, needs to know whether the server is **initialized/sealed/standby**, which secrets engines and authentication methods are enabled, which ACL policies are in effect, and occasionally modify system configuration.

In **Spring Vault**, **VaultOperations** (typically implemented by **VaultTemplate**) is the entry point for working with Vault; calling **opsForSys()** returns a **VaultSysOperations** dedicated to *a set of administrative and system status operations*. These calls go to Vault's **System Backend**, primarily under the HTTP prefix **/v1/sys/**.

This lesson helps you:

1. Understand what **VaultSysOperations** does and how it differs from **VaultKeyValueOperations**, **VaultTransitOperations**, **VaultPkiOperations**, and token/lease operations.
2. Categorize observation operations, mount modifications, ACL policy management, and initialization/seal operations.
3. Use Java to read Vault status and the list of mounts in an **internal administrative tool**.
4. Understand the difference between *a Java API having a method* and *a workload identity being authorized to call the endpoint*.
5. Design least-privilege policies, separate admin and application identities, handle errors, configure observability, and write integration tests.

**Important limitation:** **VaultSysOperations** only covers **a subset** of the System Backend; HashiCorp Vault has many other **sys/** endpoints (audit, leases, capabilities, wrapping, raft, etc.). Do not assume that if a method is absent from the interface, Vault does not support that operation.

## 2. The Big Picture: Business Ops vs. System Ops

~~~mermaid
flowchart LR
    A["Java Application"] --> B["VaultOperations / VaultTemplate"]
    B --> C["opsForKeyValue(...)"]
    B --> D["opsForTransit(...)"]
    B --> E["opsForPki(...)"]
    B --> F["opsForSys()"]
    C --> G["KV secrets engine"]
    D --> H["Transit secrets engine"]
    E --> I["PKI secrets engine"]
    F --> J["System Backend: /v1/sys/*"]
    K["Token + ACL policy"] -. "Checks per endpoint" .-> G
    K -. "Checks per endpoint" .-> H
    K -. "Checks per endpoint" .-> I
    K -. "Checks per endpoint" .-> J
~~~

Calls from the same **VaultTemplate** typically share the same Vault address, TLS configuration, and authentication mechanism provided to the template. When calling **opsForSys()**, the application **does not automatically gain admin privileges**; Vault still checks the token, policy, namespace (if used), and constraints associated with the endpoint.

| Goal | Appropriate Spring Vault API | Example |
| --- | --- | --- |
| Read KV v2 | **opsForKeyValue(...)** or **opsForVersionedKeyValue(...)** | Read service configuration |
| Encrypt/decrypt | **opsForTransit(...)** | Protect values stored in a database |
| Issue certificates | **opsForPki(...)** | Request a certificate for a workload |
| Administer auth, mounts, ACLs, and Vault status | **opsForSys()** | List mounts, enable an auth method, view policies |
| Manage token lifecycle | **opsForToken()** or corresponding authentication/session | Lookup/renew/revoke token |
| Response wrapping | **opsForWrapping()** | Hand off a response via a wrapping token |

**Real-world scenario:** a payment application that needs to read **kv/payment/data/config** should only be granted **read** permission for that path. A Vault provisioning tool allowed to list mounts or create policies should use a **separate administrative identity**, with permissions scoped to specific actions. Do not grant **sys/** permissions in the payment application's policy just because it depends on Spring Vault.

## 3. VaultSysOperations Method Catalog

The following groups summarize the **org.springframework.vault.core.VaultSysOperations** interface. Exact signatures should be verified against the Spring Vault version in your project.

### 3.1 Vault Status and Initialization

| Method | Meaning | Impact Level |
| --- | --- | --- |
| **isInitialized()** | Reports whether Vault has been initialized. | Observation |
| **health()** | Reads **VaultHealth**: initialized, sealed, standby, version, and related status. | Observation; requires understanding HTTP status codes |
| **getUnsealStatus()** | Retrieves **VaultUnsealStatus**: sealed, shares, threshold, progress. | Observation |
| **initialize(VaultInitializationRequest)** | Initializes an **uninitialized** Vault, generating key/recovery material and root token according to the seal procedure. | **Highly sensitive; one-time bootstrap** |
| **unseal(String keyShare)** | Submits an unseal key share in configurations using manual key shares. | **Highly sensitive** |
| **seal()** | Places Vault into the sealed state. | **Can cause service disruption** |

Never call **initialize()**, **seal()**, or **unseal()** as a health check, startup hook, or business retry step. With auto-unseal via KMS/HSM, operational procedures differ from manually entering Shamir key shares; you must follow your actual seal configuration and system recovery plan.

### 3.2 Secrets Engine Mounts

| Method | Effect | Corresponding Vault API |
| --- | --- | --- |
| **getMounts()** | Lists mounted secrets engines | **GET /v1/sys/mounts** |
| **mount(path, VaultMount)** | Enables a secrets engine at a mount path | **POST /v1/sys/mounts/{path}** |
| **unmount(path)** | Disables a secrets engine at a mount path | **DELETE /v1/sys/mounts/{path}** |

**Mount path** is the location in Vault's path tree, such as **kv-app/** or **transit/**; **engine type** can be **kv**, **transit**, **pki**. For KV v2, in addition to type **kv**, you also need the mount option **version=2**; otherwise you may get KV v1 depending on configuration.

**Warning:** **unmount** can result in loss of access to data at the mount and revocation of associated secrets/leases; this is a high-impact operational action. Practice examples only enable new mounts in an isolated lab Vault.

### 3.3 Authentication Method Mounts

| Method | Effect | Vault API |
| --- | --- | --- |
| **getAuthMounts()** | Lists enabled auth methods | **GET /v1/sys/auth** |
| **authMount(path, VaultMount)** | Enables an auth method at a mount path | **POST /v1/sys/auth/{path}** |
| **authUnmount(path)** | Disables an auth method at a mount path | **DELETE /v1/sys/auth/{path}** |

For example, **authMount("approle-lab", VaultMount.create("approle"))** creates an auth method whose login endpoint is at **auth/approle-lab/**, provided the admin token has sufficient permissions and the mount does not already exist. The **path** parameter is the mount name (do not prepend **auth/** when calling the method). Enabling an auth method **does not automatically mean** that roles, mappings, bound service accounts, or policies are already configured for workloads.

Disabling an auth method can break login flows for workloads currently using that method; you must check dependencies and have a rollback plan before executing it.

### 3.4 ACL Policies

| Method | Meaning |
| --- | --- |
| **getPolicyNames()** | Lists ACL policy names |
| **getPolicy(name)** | Reads a **Policy** object when the policy representation is compatible; may return **null** if it does not exist |
| **createOrUpdatePolicy(name, Policy)** | Creates or replaces/updates a named policy |
| **deletePolicy(name)** | Deletes a named ACL policy |

**Compatibility note:** Spring Vault's **Policy** object represents policies as structured JSON data. For policies stored in **HCL** format, **getPolicy(name)** may throw **UnsupportedOperationException** instead of returning a **Policy**. When you need to inspect raw HCL, use the CLI command **vault policy read <name>** or the appropriate policy-reading endpoint for admin tools rather than assuming every policy can be deserialized into Spring Vault's **Policy**.

Modifying a policy can have an **immediate effect** on tokens/identities currently holding that policy. Deleting a policy is not merely a name-cleanup operation; it can strip permissions from running workloads.

## 4. Categorizing Administrative Privilege Levels

A system typically needs multiple identities rather than one token with all permissions:

| Identity | Task | Recommended Permissions |
| --- | --- | --- |
| **Runtime workload** | Read secrets, call Transit/PKI for business logic | Only the engine paths serving that workload |
| **Monitoring/diagnostic agent** | Check health and appropriate status metadata | Minimal observation permissions; no mount/unmount/policy write |
| **Provisioning job** | Enable new mounts, create policies within project resource scope | Only the assigned **sys/** endpoints and actions |
| **Break-glass operator** | Handle init, seal/unseal, severe incidents | Special operational workflow with separate key management and auditing |

In Vault ACLs, permissions such as **read**, **list**, **create**, **update**, and **delete** are **capabilities** attached to paths. Some **sys/** endpoints also require the **sudo** capability alongside regular operation capabilities; this is a **Vault** capability, not the Linux **sudo** command.

Do not infer **list** permission from **read**, or **create** from **update**. Check endpoint documentation, the Vault version, and the identity's actual capabilities.

### Example Policy for a Business Application

This is a **runtime workload** policy using KV v2, **without system admin privileges**:

~~~hcl
# app-runtime.hcl
path "kv-app/data/payment/config" {
  capabilities = ["read"]
}
~~~

An administrator can create the policy via CLI:

~~~bash
vault policy write app-runtime app-runtime.hcl
~~~

Then attach **app-runtime** to the workload identity through the appropriate auth mechanism (Kubernetes, AppRole, etc.). **Do not grant the root policy** or wildcard **path "*"** to an application to fix an HTTP 403 error.

### Example Mount-Observation Policy for an Internal Tool

An illustrative policy granting permission to **read the list of secrets engines** at **/sys/mounts**:

~~~hcl
path "sys/mounts" {
  capabilities = ["read"]
}
~~~

This policy **does not grant permission to create or delete mounts**. For other APIs such as **sys/auth**, **sys/policy/**, or **sys/policies/acl/**, add the exact paths and capabilities corresponding to the endpoints the tool actually calls. Some versions/endpoints require an additional **sudo** capability; test with a real token in a lab environment before deploying.

Verify the capabilities of the currently authenticated identity with:

~~~bash
vault token capabilities sys/mounts
vault token capabilities sys/mounts/transit-lab
vault token capabilities sys/auth/approle-lab
vault token capabilities sys/policy/app-runtime
~~~

A result such as **read** or **deny** only reflects policy permissions on that path; whether a request succeeds also depends on parameter constraints, Vault state, version, exact path, and other control mechanisms.

## 5. Reading Vault Status from Spring Boot

With the **org.springframework.vault:spring-vault-core** dependency and a configured **VaultOperations** bean, you can write an observation-only service.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.VaultHealth;
import org.springframework.vault.support.VaultUnsealStatus;

@Service
public class VaultSystemStatusService {

    private final VaultSysOperations sys;

    public VaultSystemStatusService(VaultOperations operations) {
        this.sys = operations.opsForSys();
    }

    public Status readStatus() {
        VaultHealth health = sys.health();
        return new Status(
                health.isInitialized(),
                health.isSealed(),
                health.isStandby(),
                health.getVersion()
        );
    }

    public boolean initialized() {
        return sys.isInitialized();
    }

    public boolean currentlySealed() {
        VaultUnsealStatus status = sys.getUnsealStatus();
        return status.isSealed();
    }

    public record Status(
            boolean initialized,
            boolean sealed,
            boolean standby,
            String version) {
    }
}
~~~

**opsForSys()** inherits endpoint, TLS, and authentication settings from **VaultOperations**. There is no hidden admin login step in this snippet. In practice, **getUnsealStatus()** and **isInitialized()** are useful for diagnostics, while health reading should be monitored via an appropriately designed endpoint/probe.

**Note on health:** the **/sys/health** endpoint uses **HTTP status codes** with specific meanings. For example, by default **200** when Vault is active and unsealed, **429** when standby, **501** when uninitialized, and **503** when sealed. Depending on the HTTP client, configuration, and how Spring Vault handles responses, calling **health()** may throw **VaultException** in certain states instead of always returning a **VaultHealth** object. Therefore, a health probe must distinguish **server state** from **communication errors**, and not conclude that every non-200 status means a broken system.

You can observe this with the CLI in a lab Vault:

~~~bash
vault status
# Command returns Initialized, Sealed, HA Mode...

# View both HTTP status and response, using HTTPS per the lab Vault configuration:
curl -i "$VAULT_ADDR/v1/sys/health"
~~~

Do not automatically call **initialize()** or **unseal()** when a health check fails. Network issues, token errors, sealed state, standby state, and uninitialized state are distinct conditions; each requires its own handling procedure.

## 6. Listing Secrets Engines and Auth Methods in Java

An inventory tool with appropriate permissions can use **getMounts()** and **getAuthMounts()**. For example:

~~~java
import java.util.Map;
import java.util.TreeMap;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.VaultMount;

@Service
public class VaultMountInventory {

    private final VaultSysOperations sys;

    public VaultMountInventory(VaultOperations operations) {
        this.sys = operations.opsForSys();
    }

    public Map<String, String> secretEngineTypes() {
        Map<String, String> result = new TreeMap<>();

        for (Map.Entry<String, VaultMount> entry
                : sys.getMounts().entrySet()) {
            result.put(entry.getKey(), entry.getValue().getType());
        }

        return result;
    }

    public Map<String, String> authMethodTypes() {
        Map<String, String> result = new TreeMap<>();

        for (Map.Entry<String, VaultMount> entry
                : sys.getAuthMounts().entrySet()) {
            result.put(entry.getKey(), entry.getValue().getType());
        }

        return result;
    }
}
~~~

Example inventory output (varies by environment):

~~~text
Secrets engines:
  kv-app/   -> kv
  transit/  -> transit
  pki/      -> pki
Auth methods:
  token/      -> token
  kubernetes/ -> kubernetes
  approle/    -> approle
~~~

This output only shows **engine type/mount path**. It **does not prove** who is allowed to read secrets at a mount, whether the mount is completely and validly configured, or whether an auth method has the right roles configured. If you need to distinguish KV v1/v2, also read **options.version** from **VaultMount**, rather than relying solely on **getType() == "kv"**.

Avoid exposing the entire mount inventory on a public REST endpoint. Lists of mounts/auth methods can reveal internal architecture, engines in use, or the organization's authentication setup.

## 7. Configuration-Mutating Operations: Usage and Boundaries

Only authorized provisioning tools should perform mutating operations. The following Java snippet illustrates **enabling a new mount in a lab Vault** and should not be placed in a **@PostConstruct**, startup hook, or business application request handler.

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.VaultMount;

public final class LabVaultProvisioner {

    private static final String LAB_PATH = "transit-lab";

    private final VaultSysOperations sys;

    public LabVaultProvisioner(VaultOperations adminOperations) {
        this.sys = adminOperations.opsForSys();
    }

    public void enableLabTransit() {
        // Verify existing state before making changes.
        boolean alreadyExists = sys.getMounts().keySet().stream()
                .anyMatch(path -> path.equals(LAB_PATH + "/"));

        if (!alreadyExists) {
            // Run only in a lab Vault with an identity authorized to create mounts.
            sys.mount(LAB_PATH, VaultMount.create("transit"));
        }
    }
}
~~~

The **mount** method can fail if the mount already exists, the token lacks permissions, or the request is invalid. Checking beforehand only reduces redundant changes; it **does not create a transaction**. Another provisioning job could create the mount between the two requests, so you still must handle conflicts/race conditions and reconcile actual state after the call.

To disable an engine or auth method:

~~~java
// API method name examples; DO NOT run automatically:
// sys.unmount("transit-lab");
// sys.authUnmount("approle-lab");
~~~

**Different consequences:** **unmount** can make data in the secrets engine inaccessible and revoke associated leases; **authUnmount** can prevent workloads from continuing to authenticate and disrupt token flows. These are not harmless memory-cleanup operations. Before deleting a mount, you must know what data exists, which applications depend on it, the backup/recovery procedure, and who approved the change.

### Creating Structured Policies in a Provisioning Job

**Policy** is a model supporting structured ACL creation. The following snippet grants read permission to exactly one KV v2 secret:

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.Policy;

public final class LabPolicyProvisioner {

    private final VaultSysOperations sys;

    public LabPolicyProvisioner(VaultOperations adminOperations) {
        this.sys = adminOperations.opsForSys();
    }

    public void createAppReadPolicy() {
        Policy.Rule onlyConfig = Policy.Rule.builder()
                .path("kv-app/data/payment/config")
                .capabilities("read")
                .build();

        Policy policy = Policy.of(onlyConfig);
        sys.createOrUpdatePolicy("app-runtime", policy);
    }
}
~~~

Calling **createOrUpdatePolicy(...)** modifies the ACL resource in Vault. It does not immediately assign that policy to a workload; an administrator still needs to configure the mapping/binding on the auth method, such as a Kubernetes role or AppRole. On the other hand, if **app-runtime** is already assigned to identities, the updated policy content can affect their permissions immediately. Provisioning must inspect the existing policy, review the diff, and verify permissions after applying.

Spring Vault's **getPolicy(name)** should only be used when the policy is stored/represented in a compatible JSON format. If the policy was created by an operator in HCL, do not treat **UnsupportedOperationException** as proof that the policy does not exist.

### When to Use Raw System APIs?

**VaultSysOperations** does not have dedicated methods for every **/sys/** endpoint. For example, checking token capabilities, configuring audit devices, lease operations, or certain other operational endpoints have their own APIs or require direct HTTP calls. With **VaultOperations.read(...)**, **write(...)**, an HTTP client, or the Vault CLI, always use the exact path and HTTP method documented for the endpoint; **do not** force an endpoint into an unrelated Java method just because it shares the **sys/** prefix.

## 8. Init, Seal, and Unseal: Operational Implications

These three operations have far greater consequences than reading status.

**initialize(VaultInitializationRequest)**

- Only for an **uninitialized** Vault during a fresh deployment workflow.
- The result may contain recovery/unseal material and a privileged token; it must be handled using the organization's secure key-handover mechanism.
- With auto-unseal configurations, generating and managing recovery keys differs from manual Shamir seal.
- Do not regenerate key shares/tokens by calling initialize from a running application.

**seal()**

- Places Vault into the sealed state, causing most regular secret/auth operations to stop working until unsealed.
- Can impact all workloads relying on Vault. Do not invoke automatically when a Java application encounters connection or login errors.
- Only execute within an operational procedure with impact assessment and monitoring.

**unseal(String keyShare)**

- Intended for manual unseal workflows requiring key shares up to the configured threshold.
- **Do not store unseal key shares in code, regular workload environment variables, Git, logs, or unit tests**.
- Do not reuse runtime tokens to impersonate infrastructure recovery agents; systems with auto-unseal must follow that mechanism.

### Practical Decision Matrix

| Situation | Appropriate Check | Should the application call init/seal/unseal? |
| --- | --- | --- |
| Vault returns 403 when reading KV | Workload policy, auth, exact KV v2 path | No |
| Vault is in HA standby | Health/status and request routing to the cluster | No |
| Vault reports sealed | Health, seal status, operator runbook | Not automatically |
| Vault is uninitialized in a new lab environment | Confirm bootstrap plan | Only via a controlled initialization workflow |
| App cannot find Transit mount | Inventory and deployment configuration | A separate provisioning job may create the mount if authorized |
| Worker uses a disabled auth method | Inventory auth mounts, roles/mappings | Investigate before re-enabling; avoid blind actions |

## 9. Common Errors, Observability, and Testing

### 9.1 Errors That Must Be Classified

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **403 permission denied** | Token lacks the right capability or the endpoint additionally requires **sudo**. | Check the policy for the actual path; do not jump straight to root. |
| **404 / unsupported path** | Wrong mount path, confusing **sys/mounts** with engine path, engine not enabled, or visibility restrictions. | Verify the path and Vault version. |
| **400** on mount | Invalid engine type or options, duplicate mount, invalid request. | Inspect configuration and error code; do not retry indefinitely. |
| **getPolicy** throws **UnsupportedOperationException** | Policy is stored in HCL and does not map to JSON **Policy**. | Read HCL via CLI or appropriate endpoint. |
| **health()** fails when Vault is standby/sealed | HTTP health uses special status codes that the client treats as errors. | Distinguish HTTP status from network errors; configure the probe appropriately. |
| **503** or timeout | Vault is sealed, overloaded, under maintenance, or experiencing connectivity issues. | Check health/audit/tracing; throttle retries. |
| Cannot read secrets after **unmount** | Engine was disabled; data/leases may be affected. | Follow recovery runbook; avoid blindly remounting. |

**Observability:** record response time, operation category (read-only/mutation), sanitized endpoint, status code, relevant Vault cluster/namespace, and correlation ID. For admin operations, enable and protect audit devices per organizational policy. Never log token values, unseal keys, root tokens, sensitive responses, or full policy contents containing confidential details.

**Retries:** bounded retries may be used for transient communication failures. Do not automatically retry **initialize**, **seal**, **unmount**, **authUnmount**, or **deletePolicy**, as many have severe consequences or ambiguous outcomes upon timeout. Before any mutation retry, read the real state and reconcile.

### 9.2 Integration Testing in a Test Vault

Tests for **VaultSysOperations** should run against a dedicated test Vault, using authentication granted **read** permissions for the endpoints under test. Do not use a production Vault to unit/integration test configuration-mutating methods.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultSysOperations;
import org.springframework.vault.support.VaultMount;

@SpringBootTest
class VaultSystemInventoryIT {

    @Autowired
    VaultOperations vaultOperations;

    @Test
    void canReadInitializationStateAndSecretEngineInventory() {
        VaultSysOperations sys = vaultOperations.opsForSys();

        // Lab must be initialized and authorized to read the mount list.
        assertThat(sys.isInitialized()).isTrue();

        Map<String, VaultMount> mounts = sys.getMounts();

        assertThat(mounts).isNotEmpty();
        assertThat(mounts.values())
                .allSatisfy(mount -> assertThat(mount.getType()).isNotBlank());
    }
}
~~~

This test verifies the real connection, the **opsForSys()** method, mount-listing permissions, and returned data. The test is only meaningful if the test Vault is running and the test token has sufficient permissions. If the policy only allows reading KV, **getMounts()** may return 403; that is the expected authorization behavior and not a reason to broaden workload permissions.

**Other important tests:**

1. A runtime token with only **kv-app/data/payment/config** must be denied when calling administrative endpoints like **sys/mounts/transit-lab**; verify least privilege.
2. A diagnostics token with inventory-read permissions lacks **mount/unmount** permissions.
3. A provisioning job on the test Vault can create **transit-lab**, read back the state, and clean up per a separate runbook; do not use critical data.
4. An existing HCL policy reads normally via CLI, and **getPolicy(name)** is handled if **UnsupportedOperationException** occurs.
5. The health probe distinguishes **active**, **standby**, **sealed**, **uninitialized**, and network errors according to actual HTTP semantics.

## 10. Controlled Implementation Checklist

- Confirm in advance the exact **sys/** endpoint needed and its corresponding **VaultSysOperations** method.
- Separate administrative beans/identities from **VaultOperations** used for business logic; avoid exposing REST routes that let external clients call every **opsForSys()** method directly.
- Design Vault policies with **path + capabilities + sudo if required by the endpoint**, verifying permissions with **vault token capabilities** and audit logs.
- Use **isInitialized()**, **getUnsealStatus()**, and **health()** only for appropriate observation; understand the special health status codes.
- Invoke **mount/authMount/createOrUpdatePolicy** in provisioning with change review, idempotency, and readback verification.
- Reserve **initialize/seal/unseal/unmount/authUnmount/deletePolicy** for controlled operational workflows with key management, backups, alerting, and impact checks.
- Classify 403/404/409/5xx errors by root cause; do not auto-escalate privileges or retry mutations infinitely.
- Write integration tests against a test Vault covering both success paths and ACL-denied paths.

When using **SPRING_VAULT**, choosing **VaultSysOperations** for administrative operations must go hand in hand with a **clear privilege boundary**: *the Java object lets you construct the call; Vault policies and system state decide which calls are executed*. Separating responsibilities this way lets Java applications leverage KV, Transit, PKI, and tokens/leases for business logic without carrying Vault control privileges.

### Official References

- [Spring Vault — VaultSysOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultSysOperations.html).
- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html).
- [Spring Vault — VaultMount API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultMount.html).
- [Spring Vault — Policy API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Policy.html).
- [HashiCorp Vault — System Backend](https://developer.hashicorp.com/vault/api-docs/system).
- [HashiCorp Vault — Sys Mounts API](https://developer.hashicorp.com/vault/api-docs/system/mounts).
- [HashiCorp Vault — Sys Auth API](https://developer.hashicorp.com/vault/api-docs/system/auth).
- [HashiCorp Vault — Sys Policies API](https://developer.hashicorp.com/vault/api-docs/system/policies).
- [HashiCorp Vault — Sys Health API](https://developer.hashicorp.com/vault/api-docs/system/health).
